"""ChroMapper モードでも、同じ向きの連続の警告（赤枠・ランプ）が出る（2026-12-18 利用者の「cm モードで向きの警告が出なかった気がする」の確かめ）。
向きが変わる道（置く・置き換え・Alt＋向きのキー・Alt＋ホイール・中クリックの色の反転・M の左右反転）を全部通す"""
import time

from cm_helpers import cell_xy, kd, ku, m_click, m_wheel, open_cm, press
from e2e_helpers import state, wait_until
from edit_helpers import frames, mv
from test_cm_keys import _goto, _on3d


B0 = [0]   # この拍より後だけを数える（見本の譜面に最初からある同じ向きの続きは、開いた時に赤枠が付く＝数えない）


def _warned(ed):
    return [(round(n["beat"], 3), n["x"], n["y"], n["c"], n["d"]) for n in ed.js("window._dbgApp.swing().warned") if n["beat"] >= B0[0]]


def _lamp(ed):
    return ed.js("document.getElementById('swingLamp').classList.contains('on')")


def _put(ed, x, y, keys):
    """今の拍のマス (x,y) に、keys（例 '1 S'）を押してから置く"""
    mv(ed, *cell_xy(ed, x, y))
    for k in keys.split():
        press(ed, k)
    m_click(ed, *cell_xy(ed, x, y))
    frames(ed, 2)


def _next(ed):
    press(ed, ".")
    frames(ed, 3)


def test_cm_swing_all_paths(t):
    '''赤の下・1 拍あけて赤の下＝2 つ目に赤枠とランプ。置き換え（上へ）で消え、Alt＋S（下へ）・Alt＋ホイール・中クリック（青→赤）・M で同じ向きになった時も出る'''
    ed = open_cm(t)
    _on3d(ed)
    t.ok(ed.js("window._dbgApp.swing().on"), "警告の設定はオン（初めの値）")
    end = ed.js("Math.ceil(Math.max(0,...window._dbgApp.notes().notes.map(n=>n.beat)))")
    _goto(ed, end + 8)   # 見本の譜面のノーツから離れた、空いている所で試す
    B0[0] = end + 8
    _on3d(ed)
    # 見本の最後の赤ノーツ（前の赤）と同じ向きにならない向き K で始める（前の赤と同じなら、1 つ目にも正しく赤枠が出る）。F＝直す向き
    prev = ed.js("(a=>a.length?a.sort((p,q)=>p.beat-q.beat).pop().d:8)(window._dbgApp.notes().notes.filter(n=>n.c===0))")
    K, F = ("W", "S") if prev in (1, 6, 7) else ("S", "W")
    KD = {"W": 0, "S": 1}[K]
    _put(ed, 1, 0, "1 " + K)                                # 1 つ目: 赤・K
    t.eq(_warned(ed), [], "1 つ目だけでは出ない")
    _next(ed)
    _put(ed, 1, 0, K)                                       # 1 拍後: 赤・K（同じ向き）
    b1 = round(state(ed)["cur"], 3)
    t.eq(_warned(ed), [(b1, 1, 0, 0, KD)], "① 置く: 2 つ目に赤枠")
    t.ok(_lamp(ed), "① ランプが点く")
    _put(ed, 1, 0, F)                                       # 置き換え: 逆の向きへ
    wait_until(ed, "window._dbgApp.swing().warned.filter(w=>w.beat>="+str(B0[0])+").length===0", timeout=3, label="② 置き換えで直すと消える")
    x, y = cell_xy(ed, 1, 0)
    mv(ed, x, y)
    kd(ed, "Alt"); kd(ed, K, ("Alt",)); ku(ed, K, ("Alt",)); ku(ed, "Alt")   # Alt＋K＝マウスの下のノーツを K の向きへ
    wait_until(ed, "window._dbgApp.swing().warned.filter(w=>w.beat>="+str(B0[0])+").length===1", timeout=3, label="③ Alt＋向きのキーで同じ向きにすると出る")
    _put(ed, 1, 0, F)
    wait_until(ed, "window._dbgApp.swing().warned.filter(w=>w.beat>="+str(B0[0])+").length===0", timeout=3, label="直す")
    for _ in range(4):                                      # Alt＋ホイール 45°×4＝F→K（逆向き）
        m_wheel(ed, x, y, up=True, mods=("Alt",))
    time.sleep(0.9)                                         # 回し終わって 0.6 秒後に見る
    t.eq(len(_warned(ed)), 1, f"④ Alt＋ホイールで同じ向きにすると出る: {_warned(ed)} 向き={[n['d'] for n in ed.js('window._dbgApp.notes().notes')]}")
    _put(ed, 1, 0, "2 " + K)                                # 青・K に置き換え（色が違う＝出ない）
    wait_until(ed, "window._dbgApp.swing().warned.filter(w=>w.beat>="+str(B0[0])+").length===0", timeout=3, label="青なら出ない")
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="middle", buttons=4, clickCount=1)
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="middle", buttons=0, clickCount=1)
    time.sleep(0.9)
    t.eq(len(_warned(ed)), 1, f"⑤ 中クリックで赤にすると出る: {_warned(ed)}")
    _put(ed, 1, 0, "2 " + K)
    wait_until(ed, "window._dbgApp.swing().warned.filter(w=>w.beat>="+str(B0[0])+").length===0", timeout=3, label="青に戻す")
    _put(ed, 2, 0, "")                                      # 同じ拍の右にも青・K を置き、両方を選んで M＝左右反転＝どちらも赤・K になる
    m_click(ed, x, y, mods=("Shift",)); m_click(ed, *cell_xy(ed, 2, 0), mods=("Shift",))
    press(ed, "M")
    time.sleep(0.9)
    t.ok(len(_warned(ed)) >= 1, f"⑥ M（左右反転）で赤の下が並ぶと出る: {_warned(ed)}")
    t.no_errors()
