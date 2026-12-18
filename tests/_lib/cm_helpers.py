"""操作のモード（ChroMapper モード・js/input/）のテストの部品。e2e_edit・e2e_misc の両方と画面テストから使う。

- open_cm(t, 素材): 開き直して素材を読み、ChroMapper モードにする / set_mode(ed, 'cm'|'nlm'): 環境設定の行のラジオで切り替える
- op(ed): 今のモードの様子（_dbgApp.op()）
- press(ed, 'Ctrl + Shift + Z', hold=秒): 割り当ての字（comboStr の形）のとおりに、修飾キーも含めて本物のキー入力で押して離す
- kd / ku: 押す・離すを別々に（同時押し・押し続け）。名前は press と同じ字（'W'・'Alt'・'Num7'・'Space'・'←' など）
- m_down / m_move / m_up / m_wheel: ボタンと修飾キーを選べる本物のマウス入力
"""
import time

from e2e_helpers import open_fixture, wait_until

# 字 → (KeyboardEvent.key, code, 仮想キーコード)
KEYS = {
    "Space": (" ", "Space", 32), "←": ("ArrowLeft", "ArrowLeft", 37), "↑": ("ArrowUp", "ArrowUp", 38), "→": ("ArrowRight", "ArrowRight", 39),
    "↓": ("ArrowDown", "ArrowDown", 40), "Home": ("Home", "Home", 36), "End": ("End", "End", 35), "Backspace": ("Backspace", "Backspace", 8),
    "Delete": ("Delete", "Delete", 46), "Tab": ("Tab", "Tab", 9), "Escape": ("Escape", "Escape", 27), "Enter": ("Enter", "Enter", 13),
    ".": (".", "Period", 190), ",": (",", "Comma", 188), ";": (";", "Semicolon", 186), "[": ("[", "BracketLeft", 219), "]": ("]", "BracketRight", 221),
    "Ctrl": ("Control", "ControlLeft", 17), "Alt": ("Alt", "AltLeft", 18), "Shift": ("Shift", "ShiftLeft", 16),
}
for _i in range(10):
    KEYS[f"Num{_i}"] = (str(_i), f"Numpad{_i}", 96 + _i)
    KEYS[str(_i)] = (str(_i), f"Digit{_i}", 48 + _i)
for _i in range(1, 13):
    KEYS[f"F{_i}"] = (f"F{_i}", f"F{_i}", 111 + _i)
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    KEYS[_c] = (_c.lower(), "Key" + _c, ord(_c))
MOD = {"Ctrl": 2, "Alt": 1, "Shift": 8}
BTN = {"left": 1, "right": 2, "middle": 4}


def _mods(names):
    return sum(MOD[n] for n in names)


def kd(ed, name, mods=(), repeat=False):
    """キーを押す（離さない）。mods＝今押している修飾キーの名前"""
    key, code, vk = KEYS[name]
    if "Shift" in mods and len(key) == 1 and key.isalpha():
        key = key.upper()
    ed._frame()
    m = _mods(set(mods) | ({name} if name in MOD else set()))
    text = key if len(key) == 1 and not ({"Ctrl", "Alt"} & set(mods)) else ""
    ed.call("Input.dispatchKeyEvent", type="keyDown" if text else "rawKeyDown", text=text, key=key, code=code, windowsVirtualKeyCode=vk,
            nativeVirtualKeyCode=vk, modifiers=m, autoRepeat=repeat, isKeypad=code.startswith("Numpad"))


def ku(ed, name, mods=()):
    key, code, vk = KEYS[name]
    ed.call("Input.dispatchKeyEvent", type="keyUp", key=key, code=code, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk, modifiers=_mods(set(mods) - {name}))


def press(ed, combo, hold=0.0):
    """割り当ての字のとおりに押して離す（修飾キーは先に押して、後に離す）"""
    parts = combo.split(" + ")
    mods, held = parts[:-1], []
    for m in mods:
        kd(ed, m, held)
        held.append(m)
    kd(ed, parts[-1], held)
    if hold:
        time.sleep(hold)
    ku(ed, parts[-1], held)
    for m in reversed(mods):
        held.remove(m)
        ku(ed, m, held)


def _mouse(ed, kind, x, y, button="none", buttons=0, mods=(), **kw):
    ed.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, buttons=buttons, modifiers=_mods(mods), **kw)


def m_move(ed, x, y, button=None, mods=()):
    """マウスを動かす（button＝押したままのボタン）"""
    _mouse(ed, "mouseMoved", x, y, button or "none", BTN.get(button, 0), mods)


def m_down(ed, x, y, button="left", mods=()):
    m_move(ed, x, y, mods=mods)
    ed._frame()
    _mouse(ed, "mousePressed", x, y, button, BTN[button], mods, clickCount=1)


def m_up(ed, x, y, button="left", mods=()):
    ed._frame()
    _mouse(ed, "mouseReleased", x, y, button, 0, mods, clickCount=1)


def m_click(ed, x, y, button="left", mods=()):
    m_down(ed, x, y, button, mods)
    m_up(ed, x, y, button, mods)
    ed._frame()


def m_drag(ed, x0, y0, x1, y1, button="left", mods=(), steps=8):
    m_down(ed, x0, y0, button, mods)
    for i in range(1, steps + 1):
        m_move(ed, x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps, button, mods)
    m_up(ed, x1, y1, button, mods)
    ed._frame()


def m_wheel(ed, x, y, up=True, mods=(), held=None):
    """ホイール 1 刻み（up＝奥へ回す）。held＝押したままのボタン"""
    ed._frame()
    ed.call("Input.dispatchMouseEvent", type="mouseWheel", x=x, y=y, deltaX=0, deltaY=-100 if up else 100, modifiers=_mods(mods), buttons=BTN.get(held, 0))
    ed._frame()


def op(ed):
    return ed.js("window._dbgApp.op()")


def set_mode(ed, mode):
    ed.js(f"document.querySelector('input[name=opModeSel][value={mode}]').click(); true")
    wait_until(ed, f"window._dbgApp.op().mode==='{mode}'", label=f"操作のモード {mode}")


def op_ask(ed, first=False):
    """起動の時の「どちらで操作しますか」を出す（まだ選んでいない状態にして、起動の時の入口を呼ぶ）。first＝初めての人の文"""
    ed._serve.FIRST_RUN = first
    ed.js("(()=>{ Storage.prototype.removeItem.call(localStorage,'bsnm_opMode'); window._dbg.rt.opDialogs.askAtStart(); return true; })()")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=opMode]')", label="「どちらで操作しますか」")


def open_cm(t, fx="basic"):
    ed = open_fixture(t, fx)
    wait_until(ed, "window._dbgApp.state().camMode==='place'&&!!document.getElementById('pvVisStruct')?.innerHTML", timeout=10.0, label="起動処理の完了（配置モード）")
    set_mode(ed, "cm")
    return ed


def point_on(ed, kind, beat, step=9):
    """3D に見えている物（種類・始まりの拍）の上の画面の点。周りも同じ物の所を選ぶ（アーク・チェーン・壁は、真ん中に別の物が重なっていることがある）"""
    ed._frame()
    p = ed.js(f"""(()=>{{ const A=window._dbgApp, r=document.getElementById('cv').getBoundingClientRect(), hit=(x,y)=>{{ const o=A.under(x,y); return !!o&&o.kind==='{kind}'&&Math.abs(o.beat-({beat}))<1e-6; }};
      let best=null; for(let y=r.top+70;y<r.bottom-60;y+={step}) for(let x=r.left+30;x<r.right-30;x+={step}){{ if(!hit(x,y)) continue;
        const n=[[-4,0],[4,0],[0,-4],[0,4],[-2,-2],[2,2]].filter(([a,b])=>hit(x+a,y+b)).length; if(!best||n>best.n) best={{x,y,n}}; if(n===6) return best; }}
      return best; }})()""")
    assert p, f"{kind}（拍 {beat}）が画面に見えていません"
    return p["x"], p["y"]


def cell_xy(ed, x, y):
    """3D のマス (x,y) の真ん中の画面座標（置く拍の枠）。視点を変えた直後は、次の描画まで前の視点の位置が返るので 1 回待つ"""
    ed._frame()
    p = ed.js(f"window._dbgApp.cellScreen({x},{y})")
    assert p and p["onScreen"], f"マス({x},{y})が画面に出ていません: {p}"
    return p["x"], p["y"]
