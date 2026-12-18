"""ChroMapper モードのマウス・キーが、レーンのロック・単独編集・リンクしたクリップの決まりを壊さないこと（2026-12-17）。操作そのものは
tests/e2e_edit/test_cm_mouse.py・test_cm_keys.py。素材 rich（Hard）: Notes 3（段0）の拍0〜16に1つのクリップ（拍4に赤←(0,1)・拍8〜10にアーク ほか）。"""
from cm_helpers import cell_xy, m_click, m_drag, m_wheel, op, press, set_mode
from e2e_helpers import notes_at, state, wait_until
from nle_helpers import clips, hover, open_nle
from test_clip_link import _by_id, _dup, _link_two, _notes, _seek
from test_edit_only import _copy_clip_to_notes2, _set


def _all(ed):
    """譜面の中身（ノーツ系）と履歴の数"""
    return ed.js("[window._dbgApp.notes(),window._dbgApp.objs()]"), state(ed)["undo"]


def _frames(ed):
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")


def _touch_all(t, ed, x, y, label, click=True):
    """マス (x,y) の物に、マウスの操作を全部試して、何も変わらないことを確かめる"""
    p, base = cell_xy(ed, x, y), _all(ed)
    to = cell_xy(ed, 3 if x < 2 else 0, 0)
    ops = [("中クリック", lambda: m_click(ed, *p, button="middle")), ("Shift+中クリック", lambda: m_click(ed, *p, button="middle", mods=["Shift"])),
           ("Alt+ホイール", lambda: m_wheel(ed, *p, True, ["Alt"])), ("Alt+Shift+ホイール", lambda: m_wheel(ed, *p, True, ["Alt", "Shift"])),
           ("Alt+ドラッグ", lambda: m_drag(ed, *p, *to, mods=["Alt"])), ("Alt+右ドラッグ", lambda: m_drag(ed, *p, p[0] + 200, p[1] - 80, button="right", mods=["Alt"])),
           ("Alt+向き", lambda: press(ed, "Alt + S"))]
    if click:
        ops += [("クリック", lambda: m_click(ed, *p)), ("消す道具", lambda: (press(ed, "5"), m_click(ed, *p), press(ed, "5"))), ("Shift+クリック", lambda: m_click(ed, *p, mods=["Shift"]))]
    for name, f in ops:
        m_move_to(ed, p)
        f()
        _frames(ed)
        t.eq(_all(ed), base, f"{label}: {name} で変わらない")
        t.eq(state(ed)["sel"], 0, f"{label}: {name} で選ばれない")
        press(ed, "Shift + J")   # Alt+右ドラッグが飛ぶカメラになった時のため


def m_move_to(ed, p):
    ed.move(*p)
    _frames(ed)


def test_cm_locked_lane(t):
    '''ロックしたレーンの物: 置き換え・色の反転・消す・向き・角度・移動・消す道具・選択のどれも効かない。上書き貼り付けでも消えない。ロックを外せば効く'''
    ed = open_nle(t, "rich")
    set_mode(ed, "cm")
    _seek(ed, 4)
    m_move_to(ed, cell_xy(ed, 3, 2))   # 数字は 3D の上だけブラシ（NLE の上では難易度）
    press(ed, "2")
    t.eq(len([n for n in notes_at(ed, 4) if (n["x"], n["y"]) == (0, 1)]), 1, "前提: 拍 4 の (0,1)")
    m_click(ed, *cell_xy(ed, 0, 1), mods=["Shift"])
    press(ed, "Ctrl + C")
    press(ed, "Ctrl + A")
    hover(ed, 8, "n", 0)
    ed.key("l")
    wait_until(ed, "window._dbgApp.nle().lock.length===1", label="Notes 3 をロック")
    _seek(ed, 4)
    m_move_to(ed, cell_xy(ed, 0, 1))
    _touch_all(t, ed, 0, 1, "ロック")
    n0 = notes_at(ed, 4)
    m_move_to(ed, cell_xy(ed, 2, 2))
    press(ed, "Ctrl + Shift + V")   # 行き先は別のレーンの新しいクリップ
    t.ok(len(notes_at(ed, 4)) == len(n0) + 1, "上書き貼り付け: ロックしたレーンの物は消えず、別のレーンへ貼る")
    press(ed, "Ctrl + Z")
    hover(ed, 8, "n", 0)
    ed.key("l")
    wait_until(ed, "window._dbgApp.nle().lock.length===0", label="ロックを外す")
    _seek(ed, 4)
    m_click(ed, *cell_xy(ed, 0, 1), button="middle")
    t.eq([n["c"] for n in notes_at(ed, 4) if (n["x"], n["y"]) == (0, 1)], [1], "外せば効く")
    t.no_errors()


def test_cm_edit_only(t):
    '''単独編集中: 重なった所では単独編集のレーンの物だけが変わる。他のレーンの物だけの所は、何も変えずに帯'''
    ed = open_nle(t, "rich")
    _copy_clip_to_notes2(ed)
    _set(ed, 1)
    set_mode(ed, "cm")
    _seek(ed, 4)
    at = lambda: sorted((n["_tr"] if "_tr" in n else 0, n["c"], n["d"]) for n in ed.js("window._dbgApp.notes().notes") if n["beat"] == 4 and n["x"] == 0 and n["y"] == 1)
    t.eq([r[0] for r in at()], [0, 1], "前提: 同じマスに 2 つのレーンの物")
    p = cell_xy(ed, 0, 1)
    m_click(ed, *p, button="middle")
    t.eq([r[1] for r in at()], [0, 1], "Notes 2 の物だけ色が変わる")
    m_click(ed, *p, button="middle", mods=["Shift"])
    t.eq([r[0] for r in at()], [0], "Notes 2 の物だけ消える")
    _touch_all(t, ed, 0, 1, "他のレーンの物", click=False)
    m_click(ed, *p, button="middle")
    wait_until(ed, "document.getElementById('eoBand').classList.contains('on')", label="他のレーンの帯")
    t.no_errors()


def test_cm_linked_clips(t):
    '''リンク: 親の物を変えると子も変わる（中クリック・M・Alt+ドラッグ）。子の物は変えられず帯。子の範囲へは、Shift+↑ でも Alt+M でも入れない・上書き貼り付けは断って元のまま'''
    ed = open_nle(t, "rich")
    a = clips(ed, "n")[0]
    b = _dup(ed, a, 20)
    _link_two(ed, a, b)   # a が親・b（拍20〜36）が子
    set_mode(ed, "cm")
    same = lambda: _notes(_by_id(ed, b["id"])) == _notes(_by_id(ed, a["id"]))
    _seek(ed, 4)
    p = cell_xy(ed, 0, 1)
    m_click(ed, *p, button="middle")
    wait_until(ed, "(n=>!!n&&n.c===1)(window._dbgApp.notes().notes.find(n=>n.beat===24&&n.x===0&&n.y===1))", label="子の色も変わる")
    m_drag(ed, *p, *cell_xy(ed, 1, 1), mods=["Alt"])
    wait_until(ed, "!!window._dbgApp.notes().notes.find(n=>n.beat===24&&n.x===1&&n.y===1)", label="子も動く")
    m_click(ed, *cell_xy(ed, 1, 1), mods=["Shift"])
    press(ed, "M")
    wait_until(ed, "!!window._dbgApp.notes().notes.find(n=>n.beat===24&&n.x===2&&n.y===1&&n.c===0)", label="子も左右反転")
    t.ok(same(), "子の中身＝親の中身")
    press(ed, "Ctrl + C")
    press(ed, "Ctrl + A")
    _seek(ed, 24)
    m_move_to(ed, cell_xy(ed, 2, 1))
    _touch_all(t, ed, 2, 1, "子の物")
    m_click(ed, *cell_xy(ed, 2, 1), button="middle")
    wait_until(ed, "!!document.querySelector('#lkBand')&&/リンクの子/.test(document.getElementById('lkBand').textContent)", label="子の帯")
    base = _all(ed)
    press(ed, "Ctrl + Shift + V")
    t.eq(_all(ed), base, "子の範囲への上書き貼り付けは断る（消した物も残らない）")
    # 親のクリップの端（拍 15）の物を後ろへ: 子（拍 20〜）の手前で止まる
    _seek(ed, 15)
    m_move_to(ed, cell_xy(ed, 0, 2))
    press(ed, "1")
    m_click(ed, *cell_xy(ed, 0, 2))
    m_click(ed, *cell_xy(ed, 0, 2), mods=["Shift"])
    for _ in range(8):
        press(ed, "Shift + ↑")
    beats = [n["beat"] for n in ed.js("window._dbgApp.notes().notes") if n["x"] == 0 and n["y"] == 2 and 14 < n["beat"] < 20]
    t.ok(len(beats) == 1 and beats[0] <= 19, f"子の手前で止まる: {beats}")
    t.ok(same(), "子の中身＝親の中身")
    t.eq(op(ed)["mode"], "cm", "モード")
    t.no_errors()


def test_cm_time_mirror_clips(t):
    '''時間の反転（Alt+M）で、物はクリップの中に残る（書き出しから消えない）。2 回で元どおり'''
    ed = open_nle(t, "rich")
    set_mode(ed, "cm")
    _seek(ed, 4)
    n0 = ed.js("window._dbgApp.notes().notes.map(n=>[n.beat,n.x,n.y,n.c,n.d]).sort()")
    o = ed.js("window._dbgApp.objScreen().filter(o=>o.kind==='note').sort((a,b)=>a.beat-b.beat)")
    first = [q for q in o if q["beat"] == 4][0]
    last = [q for q in o if q["beat"] > 4][0]
    m_click(ed, first["sx"], first["sy"], mods=["Shift"])
    m_click(ed, last["sx"], last["sy"], mods=["Ctrl", "Shift"])
    press(ed, "Alt + M")
    _frames(ed)
    n1 = ed.js("window._dbgApp.notes().notes.map(n=>[n.beat,n.x,n.y,n.c,n.d]).sort()")
    t.ok(n1 != n0 and len(n1) == len(n0), "入れ替わった")
    t.eq(sum(c["n"]["notes"] for c in clips(ed, "n")), len(n0), "クリップの中身の数")
    press(ed, "Alt + M")
    _frames(ed)
    t.eq(ed.js("window._dbgApp.notes().notes.map(n=>[n.beat,n.x,n.y,n.c,n.d]).sort()"), n0, "2 回で元どおり")
    t.no_errors()
