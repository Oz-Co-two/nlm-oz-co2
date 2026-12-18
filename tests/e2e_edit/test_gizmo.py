"""3Dビュー（NOTES）のギズモ（移動のつまみ）: 配置済みをクリックで選ぶと矢印のつまみが出て、引いた向きへマス単位で動く"""
from e2e_helpers import counts, state, wait_until, cell, place_at
from edit_helpers import (open_ed, notes, note_keys, click_obj, edit, undo, redo, drag_handle, hover_off_grid, frames, mv, pixel_near, render_3d, to_edit_cam)


def _delta(ed, a, b):
    """マス a→b の画面上の移動量（拍0＝配置グリッドの深さ）"""
    pa, pb = cell(ed, *a), cell(ed, *b)
    return pb['x'] - pa['x'], pb['y'] - pa['y']


def _drag_by(ed, axis, sign, d):
    frames(ed)
    g = ed.js("window._dbgApp.gizmoScreen()")
    h = [h for h in g['handles'] if h['axis'] == axis and h['sign'] == sign][0]
    drag_handle(ed, axis, sign, to={'x': h['x'] + d[0], 'y': h['y'] + d[1]})


def test_gizmo_move_note(t):
    '''拍0に置いたノーツをクリックで選ぶ→横のつまみを1マス分引くと1列、縦のつまみで1段動く→Undoで1つずつ戻る→大きく引いても盤の端で止まる'''
    ed = open_ed(t)
    place_at(ed, 1, 1)   # 再生ヘッド（拍0）＝配置グリッドと同じ深さ＝マスの間隔がそのままつまみの1段
    hover_off_grid(ed)
    t.eq(edit(ed)['gizmo'], None, '置いた直後はつまみを出さない（連続配置の邪魔をしない）')
    click_obj(ed, beat=0, x=1, y=1)
    wait_until(ed, "window._dbgApp.edit().gizmo==='move'&&window._dbgApp.gizmoScreen().handles.length>0", label='選択で移動のつまみ')
    hs = ed.js("window._dbgApp.gizmoScreen()")['handles']
    t.ok(all(not h['size'] for h in hs), '移動のつまみ（円錐）')
    t.eq(sorted({h['axis'] for h in hs}), ['x', 'y', 'z'], '列・段・拍の3方向のつまみ')
    # x の sign=+1 ＝列番号が増える向き
    _drag_by(ed, 'x', 1, _delta(ed, (1, 1), (2, 1)))
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===2&&n.y===1)", label='1列移動')
    _drag_by(ed, 'y', 1, _delta(ed, (2, 1), (2, 2)))
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===2&&n.y===2)", label='1段移動')
    t.eq(sorted(k[1:3] for k in note_keys(ed) if k[0] == 0), [(2, 2)], '拍0のノーツは1個のまま (2,2) へ')
    t.eq(counts(ed)['notes'], 9, '移動で数は変わらない')
    undo(ed)
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===2&&n.y===1)", label='段の移動のUndo')
    undo(ed)
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===1&&n.y===1)", label='列の移動のUndo')
    # 盤の端（4列目＝x 3）を越える量を引いても端で止まる
    dx, dy = _delta(ed, (0, 1), (3, 1))   # 3列分（1列目から引くと盤の外まで）
    _drag_by(ed, 'x', 1, (dx * 1.5, dy * 1.5))
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===3&&n.y===1)", label='端（3）で止まる')
    t.eq(sorted(k[1:3] for k in note_keys(ed) if k[0] == 0), [(3, 1)], '盤の外へは出ない')
    t.no_errors()


def _handles(ed):
    frames(ed)
    g = ed.js("window._dbgApp.gizmoScreen()")
    return {(h['axis'], h['sign']): h for h in g['handles']}, g['center']


def _at0(ed):
    """拍0のノーツの (x, y)"""
    return sorted(k[1:3] for k in note_keys(ed) if k[0] == 0)


def _off(h, c, px):
    """つまみ h の円錐から、矢印と直角の向きへ px だけ外した所"""
    dx, dy = h['x'] - c['x'], h['y'] - c['y']
    n = (dx * dx + dy * dy) ** 0.5
    return h['x'] - dy / n * px, h['y'] + dx / n * px


def test_gizmo_neighbor(t):
    '''右と上の隣にノーツがある時も、その向きの矢印が手前に見えて（画素の色）、引くと動く（以前は隣のノーツに埋もれ、押すと隣が選ばれて動かせなかった）'''
    ed = open_ed(t)
    for x, y in ((1, 0), (2, 0), (1, 1)):
        place_at(ed, x, y)
    click_obj(ed, beat=0, x=1, y=0)
    wait_until(ed, "window._dbgApp.gizmoScreen().handles.length>0", label='つまみ')
    hover_off_grid(ed)
    render_3d(ed)
    hs, c = _handles(ed)
    for (axis, sign), want in ((('x', 1), (0xff, 0x55, 0x66)), (('y', 1), (0x55, 0xdd, 0x66))):
        h = hs[(axis, sign)]
        ok, got = pixel_near(ed, h['x'], h['y'], want)
        t.ok(ok, f'{axis} の矢印が隣のノーツの手前に見える（色 {got} ≒ {want}）')
    t.ok(all(abs(h['scale'] - 0.58) < 1e-6 for h in hs.values()), '矢印の大きさは小さいまま')
    _drag_by(ed, 'x', 1, _delta(ed, (1, 0), (3, 0)))
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===3&&n.y===0)", label='隣（2,0）を越えて2列動く')
    t.eq(_at0(ed), [(1, 1), (2, 0), (3, 0)], '選んだノーツだけが動く')
    undo(ed)
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===1&&n.y===0)", label='Undo')
    ed.key('a')
    click_obj(ed, beat=0, x=1, y=0)
    _drag_by(ed, 'y', 1, _delta(ed, (1, 0), (1, 2)))
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===1&&n.y===2)", label='隣（1,1）を越えて2段動く')
    t.eq(_at0(ed), [(1, 1), (1, 2), (2, 0)], '選んだノーツだけが動く')
    t.no_errors()


def test_gizmo_near_miss(t):
    '''矢印を少し（8px）外して引いても動く。押すだけ（動かさない）でも新しいノーツは置かれず、選択も残る。置く予告も出さず、つかむ矢印が明るくなる。
    隣の空きのマスの真ん中には今までどおり置ける'''
    ed = open_ed(t)
    place_at(ed, 1, 1)
    click_obj(ed, beat=0, x=1, y=1)
    wait_until(ed, "window._dbgApp.gizmoScreen().handles.length>0", label='つまみ')
    n0, u0 = counts(ed)['notes'], state(ed)['undo']
    for axis, sign in (('x', 1), ('x', -1), ('y', 1), ('y', -1)):
        for px in (8, -8):
            hs, c = _handles(ed)
            x, y = _off(hs[(axis, sign)], c, px)
            mv(ed, x, y)
            hs, c = _handles(ed)
            t.eq(([k for k, h in hs.items() if h['hot']], ed.js("window._dbgApp.place().ghost")), ([(axis, sign)], None), f'{axis}{sign:+d} の矢印から {px}px: その矢印が明るくなり、置く予告は出ない')
            ed.click(x, y); frames(ed)
            t.eq((counts(ed)['notes'], state(ed)['sel'], state(ed)['undo'], _at0(ed)), (n0, 1, u0, [(1, 1)]), f'{axis}{sign:+d} から {px}px を押しただけ: 置かれない・選択は残る・履歴も増えない')
    hs, c = _handles(ed)
    x, y = _off(hs[('x', 1)], c, 8)
    d = _delta(ed, (1, 1), (2, 1))
    mv(ed, x, y)
    ed.drag(x, y, x + d[0], y + d[1], steps=8)
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===2&&n.y===1)", label='外して引いても1列動く')
    t.eq((counts(ed)['notes'], _at0(ed)), (n0, [(2, 1)]), '新しいノーツは置かれない')
    # 隣の空きのマスの真ん中は、矢印が出ていても置ける
    p = cell(ed, 3, 1)
    mv(ed, p['x'], p['y']); frames(ed)
    t.eq(ed.js("window._dbgApp.place().ghost"), {'x': 3, 'y': 1}, '隣のマスの真ん中は置く予告')
    ed.click(p['x'], p['y'])
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n0 + 1}", label='隣のマスの真ん中に置く')
    t.no_errors()


def test_gizmo_click_through(t):
    '''矢印が隣のノーツに重なっている所: 動かさずに押すと隣のノーツを選ぶ・Shift+クリックは選択に足す（つかまない）・手で変えたブラシなら、選んだノーツの真ん中（前後の矢印の上）を押しても上書き'''
    ed = open_ed(t)
    place_at(ed, 1, 0)
    place_at(ed, 2, 0)
    click_obj(ed, beat=0, x=1, y=0)
    wait_until(ed, "window._dbgApp.gizmoScreen().handles.length>0", label='つまみ')
    sel = "window._dbgApp.objScreen().filter(o=>o.sel).map(o=>[o.beat,o.x,o.y])"
    hs, c = _handles(ed)
    h = hs[('x', 1)]
    mv(ed, h['x'], h['y'])
    ed.click(h['x'], h['y'], shift=True); frames(ed)
    t.eq(sorted(ed.js(sel)), [[0, 1, 0], [0, 2, 0]], 'Shift+クリック＝隣のノーツを足す')
    ed.key('a')
    click_obj(ed, beat=0, x=1, y=0)
    hs, c = _handles(ed)
    h = hs[('x', 1)]
    mv(ed, h['x'], h['y'])
    ed.click(h['x'], h['y']); frames(ed)
    t.eq((ed.js(sel), _at0(ed)), ([[0, 2, 0]], [(1, 0), (2, 0)]), '押すだけ＝矢印の下の隣のノーツを選ぶ（動かない）')
    # 選んだノーツの真ん中（前後の矢印が重なる所）を、手で変えたブラシで押す
    hover_off_grid(ed)
    ed.key('b')   # ↓→←（ブラシだけ）
    _, c = _handles(ed)
    mv(ed, c['x'], c['y']); frames(ed)
    t.eq(ed.js("window._dbgApp.place().act"), 'over', '上書きの予告')
    ed.click(c['x'], c['y']); frames(ed)
    t.eq([k[4] for k in note_keys(ed) if k[0] == 0 and k[1] == 2], [2], '上書きされる')
    t.no_errors()


def test_gizmo_edit_cam(t):
    '''カメラ固定モード（引いた視点）: 隣にノーツがある向きも動かせる。隣の空きのマスの真ん中は矢印に塞がれない'''
    ed = open_ed(t)
    place_at(ed, 1, 0)
    place_at(ed, 2, 0)
    to_edit_cam(ed)
    click_obj(ed, beat=0, x=1, y=0)
    wait_until(ed, "window._dbgApp.gizmoScreen().handles.length>0", label='つまみ')
    p = cell(ed, 1, 1)
    mv(ed, p['x'], p['y'])
    hs, c = _handles(ed)
    t.eq([k for k, h in hs.items() if h['hot']], [], '上の空きのマスの真ん中では、どの矢印もつかまない')
    _drag_by(ed, 'x', 1, _delta(ed, (1, 0), (3, 0)))
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===0&&n.x===3&&n.y===0)", label='隣（2,0）を越えて2列動く')
    t.eq(_at0(ed), [(2, 0), (3, 0)], '選んだノーツだけが動く')
    t.no_errors()
