"""ChroMapper モードのマウス・ホイール・飛ぶカメラ（js/input/cm-input.js と editor-app.js の「ChroMapper モード」の塊）を、本物の入力で確かめる。
キーは test_cm_keys.py、レーン・ロック・リンクの決まりは tests/e2e_nle/test_cm_lanes.py、モードの切り替えは tests/e2e_misc/test_op_mode.py。"""
import json
import time

from cm_helpers import cell_xy, kd, ku, m_click, m_down, m_drag, m_move, m_up, m_wheel, op, open_cm, point_on, press, set_mode
from e2e_helpers import counts, export_files, notes_at, state, wait_until
from edit_helpers import chains, frames, light_at, lights, mv, note_keys, notes, objs, off_grid, to_light_mode
from test_cm_keys import _brush, _goto, _hide_toast, _on3d, _place, _stat

B0 = 6


def _cam(ed):
    """3D の視点。小数 6 桁まで（OrbitControls は毎フレーム位置を作り直すので、止まっていても最後の桁が動く）"""
    c = ed.js("window._dbgApp.cam()")
    return {**c, "pos": [round(v, 6) + 0.0 for v in c["pos"]], "tgt": [round(v, 6) + 0.0 for v in c["tgt"]]}


def _undo(ed, want, label):
    press(ed, "Ctrl + Z")
    t0 = time.time()
    while time.time() - t0 < 2 and want() is not True:
        ed.wait(0.05)
    assert want() is True, f"Undo 1 回で戻らない: {label}"


def _sel_beats(ed):
    return sorted(o["beat"] for o in ed.js("window._dbgApp.objScreen()") if o["sel"])


# ---------------------------------------------------------------- 置く・選ぶ
def test_cm_click_place_replace(t):
    '''左クリック＝置く・置いてある物の上なら今のブラシで置き換え（変えていないブラシでも）・同じ中身なら何も起きない・ノーツ⇔ボム。選択はしない。奥のノーツが重なって見えていてもマスに置く。右クリックは消さない'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 1, 1, "1 W")
    t.eq(notes_at(ed, B0), [{"x": 1, "y": 1, "c": 0, "d": 0}], "置く")
    u = state(ed)["undo"]
    _place(ed, 1, 1)
    t.eq((len(notes_at(ed, B0)), state(ed)["undo"] - u, state(ed)["sel"]), (1, 0, 0), "同じ中身＝何も起きない（履歴も選択も無し）")
    _place(ed, 1, 1, "2 D")
    t.eq((notes_at(ed, B0), state(ed)["undo"] - u), ([{"x": 1, "y": 1, "c": 1, "d": 3}], 1), "置き換え")
    _place(ed, 1, 1, "3")
    t.eq((notes_at(ed, B0), [b["beat"] for b in objs(ed)["bombs"]]), ([], [B0]), "ノーツ→ボム")
    _place(ed, 1, 1, "1 S")
    t.eq((notes_at(ed, B0), objs(ed)["bombs"]), ([{"x": 1, "y": 1, "c": 0, "d": 1}], []), "ボム→ノーツ")
    _undo(ed, lambda: len(objs(ed)["bombs"]) == 1, "ボムへ戻る")
    # 素材の拍 1〜3 のノーツが奥に見える拍 0 で、その上を押す＝選ばずにマスへ置く
    _goto(ed, 0)
    far = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["beat"] == 1][0]
    n = counts(ed)["notes"]
    m_click(ed, far["sx"], far["sy"])
    t.eq((counts(ed)["notes"] - n, state(ed)["sel"], len(notes_at(ed, 0))), (1, 0, 1), "奥のノーツの上でも置く")
    before = note_keys(ed)
    m_click(ed, *cell_xy(ed, 1, 1), button="right")
    m_click(ed, far["sx"], far["sy"], button="right")
    t.eq(note_keys(ed), before, "右クリックでは消えない")
    # 壁: 段階式（今までと同じ）
    press(ed, "4")
    _goto(ed, 10)
    x, y = cell_xy(ed, 1, 0)
    for _ in range(4):
        m_click(ed, x, y)
    t.eq([(w["beat"], w["x"]) for w in objs(ed)["walls"]], [(10, 1)], "4＝壁を置く")
    t.no_errors()


def test_cm_select(t):
    '''Shift+クリック＝選ぶ・外す。Ctrl+Shift+クリック＝間を全部。Ctrl+ドラッグ＝範囲選択（足していく）。Ctrl+クリック→動かす→クリックでも範囲選択・Esc でやめる。素のクリックは範囲選択を始めない'''
    ed = open_cm(t)
    _goto(ed, 0)
    ns = sorted([o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note"], key=lambda o: o["beat"])
    a, b = ns[0], [o for o in ns if o["beat"] == 3][0]
    m_click(ed, a["sx"], a["sy"], mods=["Shift"])
    t.eq(_sel_beats(ed), [a["beat"]], "Shift+クリック＝選ぶ")
    m_click(ed, a["sx"], a["sy"], mods=["Shift"])
    t.eq(_sel_beats(ed), [], "もう一度＝外す")
    m_click(ed, a["sx"], a["sy"], mods=["Shift"])
    m_click(ed, b["sx"], b["sy"], mods=["Ctrl", "Shift"])
    t.eq(_sel_beats(ed), sorted(n["beat"] for n in notes(ed) if a["beat"] <= n["beat"] <= 3), "間を全部")
    press(ed, "Ctrl + Z")
    t.eq(_sel_beats(ed), [a["beat"]], "選択も Undo できる")
    n0, want = counts(ed)["notes"], sorted([a["beat"], b["beat"]])
    pad = 10
    m_drag(ed, b["sx"] - pad, b["sy"] - pad, b["sx"] + pad, b["sy"] + pad, mods=["Ctrl"])
    t.ok(set(want) <= set(_sel_beats(ed)), f"Ctrl+ドラッグ＝前の選択に足す: {_sel_beats(ed)}")
    press(ed, "Ctrl + A")
    m_click(ed, b["sx"] - pad, b["sy"] - pad, mods=["Ctrl"])
    t.eq(op(ed)["box"], {"sticky": True}, "Ctrl+クリック＝範囲選択の始まり")
    m_move(ed, b["sx"], b["sy"])
    m_move(ed, b["sx"] + pad, b["sy"] + pad)
    m_click(ed, b["sx"] + pad, b["sy"] + pad)
    t.eq((op(ed)["box"], 3 in _sel_beats(ed)), (None, True), "次のクリックで決まる")
    press(ed, "Ctrl + A")
    m_click(ed, b["sx"] - pad, b["sy"] - pad, mods=["Ctrl"])
    press(ed, "Escape")
    t.eq((op(ed)["box"], state(ed)["sel"], ed.js("document.getElementById('selrect').style.display")), (None, 0, "none"), "Esc でやめる")
    t.eq(counts(ed)["notes"], n0, "どれも置かない")
    t.no_errors()


def test_cm_delete_tool(t):
    '''消す道具（5）: 左クリックで消す（アーク・チェーン・壁も）・置かない・置く予告を出さず赤い枠・空きを押しても何も起きない・Undo 1 回'''
    ed = open_cm(t, "rich")
    _hide_toast(ed)
    _on3d(ed)
    press(ed, "Ctrl + 4")
    wait_until(ed, "window._dbgApp.state().diff==='ExpertStandard.dat'", label="Expert")
    press(ed, "5")
    for kind, beat, at in (("arc", 14, 13), ("chain", 10, 9), ("wall", 9, 9)):
        _goto(ed, at)
        n = counts(ed)
        x, y = point_on(ed, kind, beat)
        mv(ed, x, y)
        frames(ed, 3)
        t.eq((ed.js("window._dbgApp.place()")["ghost"], ed.js("window._dbgApp.place()")["hover"]), (None, True), f"{kind}: 予告は無し・枠")
        m_click(ed, x, y)
        t.eq({k: n[k] - v for k, v in counts(ed).items() if n[k] != v}, {kind + "s": 1}, f"{kind} を消す")
        _undo(ed, lambda: counts(ed) == n, kind)
        t.eq(op(ed)["delTool"], True, "持ったまま")
    _goto(ed, 30)
    n, u = counts(ed), state(ed)["undo"]
    m_click(ed, *cell_xy(ed, 1, 1))
    t.eq((counts(ed), state(ed)["undo"]), (n, u), "空き＝何も起きない")
    t.no_errors()


# ---------------------------------------------------------------- 中クリック
def test_cm_middle_click(t):
    '''中クリック＝色の反転（ノーツ・アーク・チェーン。つながったアークの色も合う）・Shift+中クリック＝消す。4px より動かせばカメラの回転（反転しない）。ブラシ・選択は変わらない'''
    ed = open_cm(t, "rich")
    _hide_toast(ed)
    _on3d(ed)
    press(ed, "Ctrl + 4")
    wait_until(ed, "window._dbgApp.state().diff==='ExpertStandard.dat'", label="Expert")
    cam0 = _cam(ed)["pos"]
    for kind, beat, at, get in (("arc", 14, 13, lambda: [a["c"] for a in objs(ed)["arcs"] if a["b"] == 14]), ("chain", 10, 9, lambda: [c["c"] for c in chains(ed) if c["b"] == 10])):
        _goto(ed, at)
        x, y = point_on(ed, kind, beat)
        c = get()
        m_click(ed, x, y, "middle")
        t.eq(get(), [1 - c[0]], f"{kind} の色の反転")
        m_click(ed, x, y, "middle")
        t.eq(get(), c, "もう一度で戻る")
    _goto(ed, 40)
    _place(ed, 1, 1, "1 W")
    xy = cell_xy(ed, 1, 1)
    m_click(ed, *xy, button="middle")
    t.eq(notes_at(ed, 40), [{"x": 1, "y": 1, "c": 1, "d": 0}], "ノーツの色の反転")
    _undo(ed, lambda: notes_at(ed, 40)[0]["c"] == 0, "色")
    t.eq(_cam(ed)["pos"], cam0, "クリックではカメラは動かない")
    m_down(ed, *xy, "middle")
    for i in range(1, 8):
        m_move(ed, xy[0] + i * 6, xy[1], "middle")
    m_up(ed, xy[0] + 42, xy[1], "middle")
    t.ok(_cam(ed)["pos"] != cam0 and notes_at(ed, 40)[0]["c"] == 0, "中ドラッグ＝カメラの回転（色は変わらない）")
    press(ed, "Shift + J")
    xy = cell_xy(ed, 1, 1)
    m_click(ed, *xy, button="middle", mods=["Shift"])
    t.eq(notes_at(ed, 40), [], "Shift+中クリック＝消す")
    _undo(ed, lambda: len(notes_at(ed, 40)) == 1, "消した物")
    t.eq((_brush(ed)[1:], state(ed)["sel"]), ((0, 0), 0), "ブラシ・選択はそのまま")
    _place(ed, 2, 0, "3")
    m_click(ed, *cell_xy(ed, 2, 0), button="middle")
    t.ok("反転できません" in _stat(ed), "ボムには色が無い")
    t.no_errors()


# ---------------------------------------------------------------- ホイール
def test_cm_wheel_note(t):
    '''Alt+ホイール＝マウスの下のノーツの向き 45°（選んでいなくてもよい・ブラシは変わらない・続けて回した分は Undo 1 回）。Shift+Alt＝角度 5°（3D の傾き・書き出しの a）。何も無い所の Alt＝ブラシ。Alt+W/A/S/D＝その場の向き'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 1, 1, "1 W")
    press(ed, "S")
    x, y = cell_xy(ed, 1, 1)
    d = lambda: notes_at(ed, B0)[0]["d"]
    m_wheel(ed, x, y, True, ["Alt"])
    t.eq((d(), _brush(ed)[2]), (4, 1), "奥へ＝反時計回り（↖）・ブラシはそのまま")
    for _ in range(3):
        m_wheel(ed, x, y, False, ["Alt"])
    t.eq(d(), 3, "手前へ 3 刻み＝→")
    _undo(ed, lambda: d() == 0, "続けて回した分")
    ed.wait(0.6)
    for _ in range(3):
        m_wheel(ed, x, y, True, ["Alt", "Shift"])
    ang = lambda: [a for a in ed.js("window._dbgApp.angles()") if a["beat"] == B0][0]
    t.eq((ang()["a"], ang()["rot"], d()), (15, -15, 0), "角度の微調整 15°（＋＝反時計回り）")
    ed.js("window._dbg.rt.flushFlatEdits&&window._dbg.rt.flushFlatEdits(); true")
    dat = json.loads(export_files(ed)["HardStandard.dat"])
    t.eq([(n["b"], n.get("a")) for n in dat["colorNotes"] if n["b"] == B0], [(B0, 15)], "書き出しの a")
    _undo(ed, lambda: ang()["a"] == 0 and ang()["rot"] == 0, "角度")
    # 何も無い所＝ブラシ
    off = off_grid(ed)
    m_wheel(ed, off["x"], off["y"], True, ["Alt"])
    t.eq((_brush(ed)[2], d()), (7, 0), "何も無い所＝ブラシの向き（↓→↘）")
    # Alt+向きのキー
    mv(ed, x, y)
    ed.wait(0.6)
    u = state(ed)["undo"]
    kd(ed, "Alt")
    kd(ed, "S", ["Alt"])
    kd(ed, "D", ["Alt"])
    t.eq((d(), _brush(ed)[2]), (7, 7), "Alt+S+D＝↘")
    ku(ed, "D", ["Alt"])
    ku(ed, "S", ["Alt"])
    ku(ed, "Alt")
    t.eq(state(ed)["undo"] - u, 1, "同時押しは履歴 1 つ")
    _undo(ed, lambda: d() == 0, "Alt+向き")
    press(ed, "Alt + F")
    t.eq(d(), 8, "Alt+F＝ドット")
    t.no_errors()


def test_cm_wheel_arc_chain_wall(t):
    '''その上で: アーク＝Alt mu・Shift tmu、チェーン＝Alt 数・Shift 詰め、壁＝Alt 長さ・Shift 上端・Alt+Shift 下端（盤の端・1 段で止まる）。選んでいなくてもよい・Undo で戻る'''
    ed = open_cm(t, "rich")
    _hide_toast(ed)
    _on3d(ed)
    press(ed, "Ctrl + 4")
    wait_until(ed, "window._dbgApp.state().diff==='ExpertStandard.dat'", label="Expert")
    arc = lambda: [a for a in objs(ed)["arcs"] if a["b"] == 14][0]
    chain = lambda: [c for c in chains(ed) if c["b"] == 10][0]
    _goto(ed, 13)
    x, y = point_on(ed, "arc", 14)
    a0 = arc()
    m_wheel(ed, x, y, True, ["Alt"])
    t.eq(round(arc()["mu"] - a0["mu"], 3), 0.1, "mu")
    _undo(ed, lambda: arc()["mu"] == a0["mu"], "mu")
    ed.wait(0.6)
    x, y = point_on(ed, "arc", 14)
    c0 = state(ed)["cur"]
    m_wheel(ed, x, y, False, ["Shift"])
    t.eq((round(arc()["tmu"] - a0["tmu"], 3), state(ed)["cur"]), (-0.1, c0), "tmu（拍送りはしない）")
    _goto(ed, 9)
    x, y = point_on(ed, "chain", 10)
    k0 = chain()
    m_wheel(ed, x, y, True, ["Alt"])
    t.eq(chain()["sc"] - k0["sc"], 1, "チェーンの数")
    ed.wait(0.6)
    x, y = point_on(ed, "chain", 10)
    m_wheel(ed, x, y, True, ["Shift"])
    t.eq(round(chain()["s"] - k0["s"], 3), 0.1, "詰め")
    # 壁は自分で置く（段の操作ができる普通の高さ）
    _goto(ed, 44)
    press(ed, "4")
    cx, cy = cell_xy(ed, 1, 0)
    for _ in range(4):
        m_click(ed, cx, cy)
    wall = lambda: [(w["y"], w["h"], round(w["dur"], 3)) for w in objs(ed)["walls"] if w["beat"] == 44][0]
    _goto(ed, 43)
    on = lambda: point_on(ed, "wall", 44)
    t.eq(wall()[:2], (0, 1), "置いた壁")
    for up, mods, want in ((True, ["Shift"], (0, 2)), (True, ["Shift"], (0, 3)), (True, ["Shift"], (0, 3)), (True, ["Alt", "Shift"], (1, 2)), (False, ["Shift"], (1, 1)), (False, ["Shift"], (1, 1)),
                           (False, ["Alt", "Shift"], (0, 2))):
        m_wheel(ed, *on(), up, mods)
        t.eq(wall()[:2], want, f"壁 {'+'.join(mods)} {'奥' if up else '手前'}")
    m_wheel(ed, *on(), True, ["Alt"])
    t.eq(wall()[2], 1, "壁の長さ（1 刻み＝1 拍）")
    m_wheel(ed, *on(), True, ["Alt"])
    t.eq(wall()[2], 2, "壁の長さ")
    for _ in range(4):
        m_wheel(ed, *on(), False, ["Alt"])
    t.ok(0 < wall()[2] < 0.5, f"短くしても 0 にはならない: {wall()[2]}")
    t.no_errors()


def test_cm_wheel_snap_zoom(t):
    '''素のホイール＝拍送り・Shift+ホイール（物の無い所）も拍送り・Ctrl＝分割を 2 倍/半分（1/1〜1/64 で止まる）・Ctrl+Shift＝1 つずつ・右ボタン＋ホイール＝ズーム（再生ヘッドが中心）。NLE の上のホイールは NLM と同じ'''
    ed = open_cm(t)
    x, y = (lambda p: (p["x"], p["y"]))(off_grid(ed))
    m_wheel(ed, x, y, True)
    m_wheel(ed, x, y, True, ["Shift"])
    t.eq(state(ed)["cur"], 2, "拍送り")
    for _ in range(8):
        m_wheel(ed, x, y, True, ["Ctrl"])
    t.eq(op(ed)["snap"], 64, "2 倍ずつ・1/64 で止まる")
    t.eq(ed.js("document.getElementById('tbSnapLabel').textContent"), "1/64", "道具の表示")
    m_wheel(ed, x, y, True)
    t.eq(state(ed)["cur"], 2 + 1 / 64, "細かい分割で 1 刻み")
    for _ in range(8):
        m_wheel(ed, x, y, False, ["Ctrl"])
    t.eq(op(ed)["snap"], 1, "半分ずつ・1/1 で止まる")
    got = []
    for _ in range(5):
        m_wheel(ed, x, y, True, ["Ctrl", "Shift"])
        got.append(op(ed)["snap"])
    t.eq(got, [2, 3, 4, 6, 8], "1 つずつ")
    c0, cur = _cam(ed), state(ed)["cur"]
    m_wheel(ed, x, y, True, held="right")
    c1 = _cam(ed)
    t.ok(c1["pos"] != c0["pos"] and state(ed)["cur"] == cur and op(ed)["snap"] == 8, "右ボタン＋ホイール＝ズームだけ")
    d = lambda c: sum((a - b) ** 2 for a, b in zip(c["pos"], (-3.34, 0.98, 0))) ** 0.5   # 再生ヘッドの枠の真ん中のあたり
    t.ok(d(c1) < d(c0), "奥へ回す＝再生ヘッドへ寄る")
    span = ed.js("window._dbgApp.tl().span")
    p = ed.js("(r=>({x:r.left+r.width*0.6,y:r.top+r.height*0.5}))(document.getElementById('ndcv').getBoundingClientRect())")
    mv(ed, p["x"], p["y"])
    m_wheel(ed, p["x"], p["y"], True, ["Ctrl"])
    t.ok(ed.js("window._dbgApp.tl().span") < span and op(ed)["snap"] == 8, "NLE の上の Ctrl+ホイール＝拡大（分割は変わらない）")
    t.no_errors()


# ---------------------------------------------------------------- Alt+ドラッグ
def test_cm_alt_drag(t):
    '''Alt+左ドラッグ＝マス（盤の端で止まる・枠の外の床＝その時間）・引きながらホイール＝時間。Alt+右ドラッグ＝時間だけ。選択は変わらず、選んだ物をつかめば全部。つながったアークの端も付いてくる。Undo 1 回'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 1, 1, "1 W")
    at = lambda: sorted((n["beat"], n["x"], n["y"]) for n in notes(ed) if n["beat"] >= 5)
    a, b = cell_xy(ed, 1, 1), cell_xy(ed, 3, 0)
    u = state(ed)["undo"]
    m_drag(ed, *a, *b, mods=["Alt"])
    t.eq((at(), state(ed)["sel"], state(ed)["undo"] - u), ([(6, 3, 0)], 0, 1), "マスの移動")
    _undo(ed, lambda: at() == [(6, 1, 1)], "マス")
    m_down(ed, *a, mods=["Alt"])
    m_move(ed, a[0] + 2, a[1], "left", ["Alt"])
    m_wheel(ed, a[0] + 2, a[1], True, ["Alt"], held="left")
    m_wheel(ed, a[0] + 2, a[1], True, ["Alt"], held="left")
    t.eq((at(), state(ed)["cur"]), ([(8, 1, 1)], B0), "引きながらホイール＝時間 2 刻み（再生位置は動かない）")
    m_up(ed, a[0] + 2, a[1], mods=["Alt"])
    _undo(ed, lambda: at() == [(6, 1, 1)], "ホイール")
    m_drag(ed, *a, a[0] + 300, a[1] - 120, "right", ["Alt"])
    t.ok(at()[0][0] > 6 and at()[0][1:] == (1, 1), f"Alt+右ドラッグ＝時間だけ: {at()}")
    _undo(ed, lambda: at() == [(6, 1, 1)], "時間")
    c0 = _cam(ed)["pos"]
    m_click(ed, *a, button="right", mods=["Alt"])
    t.eq((at(), _cam(ed)["pos"], op(ed)["camFree"]), ([(6, 1, 1)], c0, False), "物の上の Alt+右クリックは、飛ぶカメラにならず、動かさなければ何も変わらない")
    # 2 つ選んで片方をつかむ＝両方・端で止まる
    _place(ed, 0, 0, "2")
    for c in ((1, 1), (0, 0)):
        m_click(ed, *cell_xy(ed, *c), mods=["Shift"])
    m_drag(ed, *a, *cell_xy(ed, 0, 2), mods=["Alt"])
    t.eq(at(), [(6, 0, 1), (6, 1, 2)], "選んだ物は一緒に（左端で止まる・上へ 1 段）")
    _undo(ed, lambda: at() == [(6, 0, 0), (6, 1, 1)], "2 つ")
    press(ed, "Ctrl + A")
    # つながったアーク
    _place(ed, 1, 1, "1 W")
    _goto(ed, 7)
    _place(ed, 2, 2, "W")
    _goto(ed, B0)
    m_click(ed, *cell_xy(ed, 1, 1), mods=["Shift"])
    far = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["beat"] == 7][0]
    m_click(ed, far["sx"], far["sy"], mods=["Shift"])
    press(ed, "V")
    press(ed, "Ctrl + A")
    m_drag(ed, *cell_xy(ed, 1, 1), *cell_xy(ed, 3, 0), mods=["Alt"])
    arc = objs(ed)["arcs"][0]
    t.eq((arc["b"], arc["x"], arc["y"], arc["tb"], arc["tx"], arc["ty"]), (6, 3, 0, 7, 2, 2), "アークの頭が付いてくる")
    t.no_errors()


def test_cm_alt_drag_floor(t):
    '''Alt+左ドラッグで枠の外の床へ出ると、その床の時間（横は列）へ動く。枠の中へ戻せば元の拍のマス。何も無い所の Alt+ドラッグは何も置かない・選ばない'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 0, 0, "1 W")
    at = lambda: sorted((n["beat"], n["x"], n["y"]) for n in notes(ed) if n["beat"] >= 4)
    a = cell_xy(ed, 0, 0)
    # 枠の右の外（拍番号の帯と反対側）の奥の床＝拍 9 のあたり。ライトのレーンの床の点を借りる（同じ床）
    f = ed.js("window._dbgApp.lightLaneScreen(0,9)")
    m_down(ed, *a, mods=["Alt"])
    m_move(ed, (a[0] + f["x"]) / 2, (a[1] + f["y"]) / 2, "left", ["Alt"])
    m_move(ed, f["x"], f["y"], "left", ["Alt"])
    got = at()
    back = cell_xy(ed, 0, 1)
    m_move(ed, *back, "left", ["Alt"])
    t.eq(at(), [(6, 0, 1)], "枠の中へ戻す＝元の拍")
    m_up(ed, *back, mods=["Alt"])
    inside = got == [(6, got[0][1], got[0][2])]
    t.ok(inside or got[0][0] == 9, f"床の時間へ: {got}")
    n = counts(ed)["notes"]
    o = off_grid(ed)
    m_drag(ed, o["x"], o["y"], o["x"] + 60, o["y"] - 20, mods=["Alt"])
    t.eq((counts(ed)["notes"], state(ed)["sel"]), (n, 0), "何も無い所")
    t.no_errors()


def test_cm_alt_shift_click(t):
    '''Alt+Shift+左クリック＝その物の時刻へ再生位置を動かす（選ばない・置かない）'''
    ed = open_cm(t)
    _goto(ed, 0)
    o = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["beat"] == 3][0]
    n = counts(ed)["notes"]
    m_click(ed, o["sx"], o["sy"], mods=["Alt", "Shift"])
    wait_until(ed, "window._dbgApp.state().cur===3", label="拍 3 へ")
    t.eq((counts(ed)["notes"], state(ed)["sel"]), (n, 0), "選ばない・置かない")
    t.no_errors()


# ---------------------------------------------------------------- 飛ぶカメラ
def test_cm_fly_camera(t):
    '''右ボタンを押している間だけ: マウス＝見回す・W/A/S/D＝移動・Space 上・Ctrl 下。その間はブラシ・再生・ほかのキーが動かない・何も消えない・ポインターロックは使わない。離せば元のキーに戻る'''
    ed = open_cm(t)
    _goto(ed, B0)
    _place(ed, 1, 1, "1 W")
    ed.js("window.__lock=0; const _r=Element.prototype.requestPointerLock; Element.prototype.requestPointerLock=function(){ window.__lock++; return _r&&_r.apply(this,arguments); }; true")
    snap0, keys0, b0, u0 = op(ed)["snap"], note_keys(ed), _brush(ed), state(ed)["undo"]
    x, y = cell_xy(ed, 1, 1)
    look = lambda c: [c["tgt"][i] - c["pos"][i] for i in range(3)]
    still = lambda a, b: all(abs(p - q) < 5e-6 for p, q in zip(a["pos"], b["pos"]))   # 位置が同じか
    c0 = _cam(ed)
    m_down(ed, x, y, "right")
    t.ok(op(ed)["input"]["fly"] is not None, "飛ぶカメラ")
    m_move(ed, x + 60, y, "right")
    c1 = _cam(ed)
    t.ok(still(c1, c0) and look(c1)[0] / look(c1)[2] < look(c0)[0] / look(c0)[2], "右へ動かす＝右を向く（位置はそのまま）")
    m_move(ed, x + 60, y + 60, "right")
    c2 = _cam(ed)
    t.ok(still(c2, c0) and look(c2)[1] / abs(look(c2)[2]) < look(c1)[1] / abs(look(c1)[2]), "下へ＝下を向く")
    m_move(ed, x, y, "right")
    for k, i, sg in (("W", 2, 1), ("S", 2, -1), ("Space", 1, 1), ("Ctrl", 1, -1)):
        p = _cam(ed)["pos"][i]
        kd(ed, k)
        wait_until(ed, f"({sg})*(window._dbgApp.cam().pos[{i}]-({p}))>0.05", timeout=4, label=f"{k} で動く")
        ku(ed, k)
        frames(ed, 2)
        q = _cam(ed)["pos"]
        ed.wait(0.1)
        t.eq(_cam(ed)["pos"], q, f"{k} を離すと止まる")
    p = _cam(ed)["pos"][0]
    kd(ed, "D")
    wait_until(ed, f"window._dbgApp.cam().pos[0]<{p}-0.05", timeout=4, label="D＝右へ（x は減る）")
    ku(ed, "D")
    for k in ("X", "M", "5", "2", "Delete", "G", "B", "F"):
        press(ed, k)
    kd(ed, "W")   # 押したまま右ボタンを離す
    m_up(ed, x, y, "right")
    frames(ed, 2)
    q = _cam(ed)["pos"]
    ed.wait(0.15)
    t.eq(_cam(ed)["pos"], q, "右ボタンを離すと止まる")
    ku(ed, "W")
    t.eq((op(ed)["snap"], note_keys(ed), _brush(ed), state(ed)["undo"], state(ed)["playing"], op(ed)["delTool"], ed.js("!!document.querySelector('#dirtyDlg')"), ed.js("window._dbgApp.nle().markers.length")),
         (snap0, keys0, b0, u0, False, False, False, 0), "飛んでいる間は、ほかに何も起きない")
    t.eq(ed.js("window.__lock"), 0, "ポインターロックは使わない")
    press(ed, "A")
    t.eq(_brush(ed)[2], 2, "離した後の A＝向き")
    t.no_errors()


def test_cm_fly_release_and_reset(t):
    '''窓を離れた・フォーカスを失った時は飛ぶのをやめる。飛んだ後の視点は、先頭・マーカーへ飛んでも変わらない。範囲の端で止まり、見ている向きは曲がらない。Shift+J で定位置・NLM へ戻すと定位置'''
    ed = open_cm(t)
    _on3d(ed)
    home = _cam(ed)
    o = off_grid(ed)
    for how in ("dispatchEvent(new Event('blur'))", "document.getElementById('cv').dispatchEvent(new PointerEvent('pointercancel',{bubbles:true,pointerId:1}))"):
        m_down(ed, o["x"], o["y"], "right")
        kd(ed, "W")
        ed.js(how + "; true")
        t.eq(op(ed)["input"]["fly"], None, f"やめる: {how[:24]}")
        ku(ed, "W")
        m_up(ed, o["x"], o["y"], "right")
    # 端まで上へ・右を向く
    m_down(ed, o["x"], o["y"], "right")
    m_move(ed, o["x"] + 100, o["y"] - 40, "right")
    ang = lambda c: [round((c["tgt"][i] - c["pos"][i]) / (sum((c["tgt"][k] - c["pos"][k]) ** 2 for k in range(3)) ** 0.5), 4) for i in range(3)]
    a0 = ang(_cam(ed))
    kd(ed, "Space")
    wait_until(ed, "window._dbgApp.cam().pos[1]>17.99", timeout=8, label="高さの端")
    ku(ed, "Space")
    m_up(ed, o["x"] + 100, o["y"] - 40, "right")
    frames(ed, 3)
    t.eq((ang(_cam(ed)), round(_cam(ed)["pos"][1], 6)), (a0, 18), "端で止まっても見ている向きは同じ")
    c = _cam(ed)
    _goto(ed, 12)
    press(ed, ";")
    wait_until(ed, "window._dbgApp.state().cur===0&&!window._dbgApp.cam().anim", label="先頭")
    t.eq((_cam(ed)["pos"], _cam(ed)["tgt"]), (c["pos"], c["tgt"]), "飛んでも視点はそのまま（ヘッドに付いてくる）")
    press(ed, "Shift + J")
    near = lambda a, b: all(abs(x - y) < 5e-6 for x, y in zip(a["pos"] + a["tgt"], b["pos"] + b["tgt"]))
    t.ok(near(_cam(ed), home) and not op(ed)["camFree"], "Shift+J＝定位置")
    m_drag(ed, o["x"], o["y"], o["x"] + 200, o["y"] - 80, "right")
    t.ok(not near(_cam(ed), home), "また動かす")
    set_mode(ed, "nlm")
    t.ok(near(_cam(ed), home), "NLM へ戻すと定位置")
    t.no_errors()


def test_cm_right_drag_out(t):
    '''3D の上で押した右ボタンを NLE の上で離しても、右クリックのメニューは出ない。NLE の上で押した右クリックは今までどおりメニュー'''
    ed = open_cm(t, "rich")
    o = off_grid(ed)
    s = ed.js("window._dbgApp.nleScreen(8)")
    x, y = s["x"], s["notes"][0] + s["laneH"] * 0.7
    ed.js("window.__cm=[]; addEventListener('contextmenu',e=>__cm.push(e.target.id)); true")   # 止めた分はここまで届かない
    m_drag(ed, o["x"], o["y"], x, y, "right")
    ed.wait(0.1)
    t.eq(ed.js("__cm"), [], "右クリックのメニューの合図は届かない")
    t.ok(ed.js("getComputedStyle(document.getElementById('ctxmenu')).display") == "none", "メニューは出ない")
    t.eq(op(ed)["input"]["fly"], None, "飛ぶカメラは終わっている")
    m_click(ed, x, y, "right")
    t.ok(ed.js("getComputedStyle(document.getElementById('ctxmenu')).display") != "none", "NLE の右クリックは今までどおり")
    press(ed, "Escape")
    t.no_errors()


def test_cm_edit_cam(t):
    '''カメラ固定モード（Q）でも同じ: 枠の中のクリック＝置く・置き換え、枠の外の物の上＝何もしない、Shift+クリック・中クリック・Alt+ドラッグ・貼り付け。飛ぶカメラも使える'''
    ed = open_cm(t)
    _on3d(ed)
    press(ed, "Q")
    t.eq(state(ed)["camMode"], "edit", "カメラ固定モード")
    frames(ed, 3)
    # 床の拍 5.5 のあたり（3D の真ん中より下で、早見表の外）へマウスを置く＝枠がその拍へ
    q = ed.js("""(r=>{ for(const b of [5.5,5,6,6.5,4.5,7]) for(let li=0;li<9;li++){ const p=window._dbgApp.lightLaneScreen(li,b);
      if(p.inView&&p.x>r.left+450&&p.x<r.right-360&&p.y>r.top+120&&p.y<r.bottom-70) return p; } return null; })(document.getElementById('cv').getBoundingClientRect())""")
    t.ok(q, "床の点")
    mv(ed, q["x"], q["y"])
    frames(ed, 4)
    b = ed.js("window._dbgApp.place().beat")
    _place(ed, 1, 1, "1 W")
    t.eq(notes_at(ed, b), [{"x": 1, "y": 1, "c": 0, "d": 0}], "枠の中＝置く")
    press(ed, "Ctrl + A")
    _place(ed, 1, 1, "2 D")
    t.eq(notes_at(ed, b), [{"x": 1, "y": 1, "c": 1, "d": 3}], "置き換え")
    press(ed, "Ctrl + A")
    n = counts(ed)["notes"]
    o = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["beat"] == 1][0]
    mv(ed, o["sx"], o["sy"])
    frames(ed, 3)
    m_click(ed, o["sx"], o["sy"], "middle")
    t.eq(notes_at(ed, 1)[0]["c"], 1 - o["c"], "中クリック")
    m_click(ed, o["sx"], o["sy"], mods=["Shift"])
    t.eq(_sel_beats(ed), [1], "Shift+クリック")
    press(ed, "Shift + ↑")
    t.eq(len(notes_at(ed, 1)), 0, "Shift+↑")
    press(ed, "Ctrl + Z")
    t.eq((len(notes_at(ed, 1)), counts(ed)["notes"]), (1, n), "Undo")
    c0 = _cam(ed)["pos"]
    p = off_grid(ed)
    m_drag(ed, p["x"], p["y"], p["x"] + 80, p["y"] - 30, "right")
    t.ok(_cam(ed)["tgt"] != c0 and op(ed)["camFree"] and counts(ed)["notes"] == n, "飛ぶカメラ（何も消えない）")
    press(ed, "Shift + J")
    t.ok(all(abs(a - b) < 5e-6 for a, b in zip(_cam(ed)["pos"], c0)), "定位置へ")
    t.no_errors()


# ---------------------------------------------------------------- LIGHTING
def test_cm_light_mouse(t):
    '''LIGHTING: クリック＝置く・置き換え（選ばない）・Shift+クリック＝選ぶ・中クリック＝赤⇄青（白は変えない）・Shift+中クリック＝消す・その上で Alt+ホイール＝値 ±10・Alt+Shift＝±1・Alt+ドラッグ＝時間・消す道具・右クリックは消さない'''
    ed = open_cm(t, "rich")
    _hide_toast(ed)
    to_light_mode(ed)
    _goto(ed, 5)
    q = ed.js("window._dbgApp.lightLaneScreen(4,5)")
    x, y = q["x"], q["y"]
    L = lambda: (lambda e: e and (e["i"], round(e["f"], 2)))(light_at(ed, 4, 5))
    press(ed, "W")
    press(ed, "1")
    n = counts(ed)["lights"]
    m_click(ed, x, y)
    t.eq((L(), counts(ed)["lights"] - n), ((5, 1), 1), "置く")
    press(ed, "A")
    m_click(ed, x, y)
    t.eq((L(), counts(ed)["lights"] - n, len(ed.js("window._dbgApp.edit().lightSel"))), ((6, 1), 1, 0), "置き換え（フラッシュ）・選ばない")
    m_click(ed, x, y, "middle")
    t.eq(L(), (2, 1), "中クリック＝青")
    _undo(ed, lambda: L() == (6, 1), "色")
    m_wheel(ed, x, y, False, ["Alt"])
    m_wheel(ed, x, y, False, ["Alt", "Shift"])
    t.eq(L(), (6, 0.89), "値 −10・−1")
    ed.wait(0.6)
    m_click(ed, x, y, mods=["Shift"])
    t.eq(len(ed.js("window._dbgApp.edit().lightSel")), 1, "Shift+クリック＝選ぶ")
    press(ed, "Ctrl + A")
    f = ed.js("window._dbgApp.lightLaneScreen(4,7)")
    m_drag(ed, x, y, f["x"], f["y"], mods=["Alt"])
    t.eq([(e["beat"], e["et"]) for e in lights(ed) if e["beat"] in (5, 6, 7)], [(7, 3)], "Alt+ドラッグ＝時間だけ（レーンは変えない）")
    _undo(ed, lambda: L() == (6, 0.89), "時間")
    m_click(ed, x, y, "right")
    t.eq(L(), (6, 0.89), "右クリックでは消えない")
    m_click(ed, x, y, "middle", ["Shift"])
    t.eq(L(), None, "Shift+中クリック＝消す")
    _undo(ed, lambda: L() == (6, 0.89), "消した物")
    press(ed, "5")
    m_click(ed, x, y)
    t.eq((L(), op(ed)["delTool"]), (None, True), "消す道具")
    press(ed, "3")
    press(ed, "5")
    press(ed, "3")
    press(ed, "W")
    t.eq(op(ed)["delTool"], False, "動作を選ぶとやめる")
    m_click(ed, x, y)
    m_click(ed, x, y, "middle")
    t.eq((L()[0], "反転できません" in _stat(ed)), (9, True), "白は反転しない")
    t.no_errors()


def test_cm_light_chroma_flip(t):
    '''LIGHTING の Chroma（自由色）: 左右のノーツの色のライトは中クリックで入れ替わる（見える色が変わる）'''
    ed = open_cm(t, "rich")
    _hide_toast(ed)
    ed.js("(c=>{ if(!c.checked) c.click(); })(document.getElementById('chromaMode')); true")
    to_light_mode(ed)
    _goto(ed, 5)
    q = ed.js("window._dbgApp.lightLaneScreen(4,5)")
    press(ed, "1")
    press(ed, "W")
    m_click(ed, q["x"], q["y"])
    ev = lambda: ed.js("window._dbgApp.lights().events.find(e=>e.beat===5&&e.et===3)")
    col = lambda: ed.js("""(p=>{ for(const d of Object.values(p.difficulties)) for(const s of d.sections||[]) for(const l of (s.content||{}).lights||[]){
      const b=Array.isArray(l)?l[0]:l.beat; if((s.beat||0)+b===5) return JSON.stringify(l).match(/"color":\\[[^\\]]*\\]/)?.[0]||'無し'; } return null; })(JSON.parse(window._dbg.rt.buildProjectText()))""")
    a, i0 = col(), ev()["i"]
    t.ok(a and a != "無し", f"自由色で置かれる: {a}")
    m_click(ed, q["x"], q["y"], "middle")
    b = col()
    t.ok(b != a and ev()["i"] == (i0 - 4 if i0 > 4 else i0 + 4), f"自由色も基本の色も入れ替わる: {a} → {b}")
    m_click(ed, q["x"], q["y"], "middle")
    t.eq((col(), ev()["i"]), (a, i0), "もう一度で戻る")
    t.no_errors()
