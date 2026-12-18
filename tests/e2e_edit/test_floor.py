"""3Dビューの床: 置く枠が床に着いている事（2026-12-17）・再生ヘッドの赤い線／マウスの拍の黄色い線が拍の白い線の真ん中に乗り、手前と奥の両方に白が見える事・
下段から床の下へ出る物が隠れない事・空きのマスに奥（先の拍）のノーツが重なって見える時の置き方。
素材 basic: 拍3に 赤(0,1)(1,0)(1,2)・青(3,1)(2,0)(2,2)（全部↓）。配置モードの既定のカメラで拍2.5に立つと、拍3の青(2,0)がマス (3,1) の真ん中に重なって見える。"""
from e2e_helpers import counts, notes_at, place_at, state, wait_until
from edit_helpers import (click_obj, find_obj, frames, hover_off_grid, mv, objs, open_ed, pie_pick, pixel, pixel_near, render_3d, to_edit_cam)

# ワールド座標 (x,y,z) → 画面の座標（開発用の窓口のカメラで計算）
PROJ = """(p=>{const m=(M,v)=>{const e=M.elements,[x,y,z,w]=v;return [0,1,2,3].map(i=>e[i]*x+e[i+4]*y+e[i+8]*z+e[i+12]*w)};
  const c=m(window._cam.projectionMatrix,m(window._cam.matrixWorldInverse,[...p,1])), r=document.getElementById('cv').getBoundingClientRect();
  return {x:r.left+(c[0]/c[3]+1)/2*r.width,y:r.top+(1-c[1]/c[3])/2*r.height};})"""


def _xy(ed, x, y, z):
    p = ed.js(f"{PROJ}([{x},{y},{z}])")
    return p['x'], p['y']


def _goto(ed, beat):
    hover_off_grid(ed)
    n = round((beat - state(ed)['cur']) * 2)
    for _ in range(abs(n)):
        ed.key('ArrowRight' if n > 0 else 'ArrowLeft')
    wait_until(ed, f"Math.abs(window._dbgApp.state().cur-({beat}))<1e-9", label=f'拍{beat}へ')
    frames(ed)


def test_frame_on_floor(t):
    '''置く枠（赤い枠・マス）の下の端が床（高さ0）にある: 一番下のマスの中心の高さ＝枠の余白 0.05＋半マス。画面でも、枠の下の端が今の拍の床の線に重なる'''
    ed = open_ed(t)
    by, lay = ed.js("[window._dbg.rt.BASE_Y,window._dbg.rt.LAYER]")
    t.ok(abs(by - lay / 2 - 0.05) < 1e-9, f'一番下のマスの中心の高さ {by}＝半マス {lay / 2}＋枠の余白 0.05')
    for x in range(4):
        wx = ed.js(f"window._dbg.rt.cellPos({x},0)[0]")
        c, c1 = (ed.js(f"window._dbgApp.cellScreen({x},{y})") for y in (0, 1))
        fx, fy = _xy(ed, wx, 0, 0)   # 床の、今の拍の線の上
        pitch = c['y'] - c1['y']
        t.ok(abs((fy - c['y']) / pitch - (0.5 + 0.05 / lay)) < 0.05, f'列{x}: マスの中心から床の線まで半マス（＋余白）分（{(fy - c["y"]) / pitch:.3f}）')
    t.no_errors()


def _look(ed, pos, tgt):
    """カメラを置く（見え方の確かめだけ。操作はしない）"""
    ed.js(f"(()=>{{const c=window._cam,k=window._ctl;c.position.set({pos[0]},{pos[1]},{pos[2]});k.target.set({tgt[0]},{tgt[1]},{tgt[2]});k.update();return 0;}})()")
    frames(ed)


def _floor_lines(ed, beat):
    frames(ed)
    r = ed.js("window._dbgApp.floorLines()")
    w = [b for b in r['beat'] if b['beat'] == beat]
    assert len(w) == 1, f'拍{beat}の線が1本に決まりません: {w}'
    return r, w[0]


def _bands(ed, white, line, cx):
    """画面での見える白の太さ（線に直角の px）: (手前, 奥)。line＝上に乗る線（赤・黄）"""
    def p(y, z, x=cx):
        return _xy(ed, x, y, z)
    (ax, ay), (bx, by) = p(line['y'][0], 0, cx - 0.1), p(line['y'][0], 0, cx + 0.1)
    n = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    nx, ny = -(by - ay) / n, (bx - ax) / n   # 線に直角の向き
    q = [(lambda s: s[0] * nx + s[1] * ny)(p(y, z)) for y, z in ((white['y'][1], white['z'][0]), (line['y'][0], line['z'][0]), (line['y'][1], line['z'][1]), (white['y'][1], white['z'][1]))]
    sgn = 1 if q[3] > q[0] else -1
    return (q[1] - q[0]) * sgn, (q[3] - q[2]) * sgn


VIEWS = {   # 見る向き: 枠の真ん中からのカメラの位置・注視点の高さ（既定の視点は別に見る）
    '寄せる': (-1.6, 1.6, -1.9), '引く': (-9, 7, -10), '低い角度': (-2, 0.6, -5), '横の斜め': (-6, 3, -2), '後ろから': (-4, 2.6, 4.2), '正面の上': (0, 5, -3)}


def test_beat_line_both_sides(t):
    '''再生ヘッドが拍の上にある時、拍の白い線が赤い線の手前と奥の両方に、ほぼ同じ太さで見える（高さをそろえた形の値と、画面に写した太さ）。
    NOTES・LIGHTING、1拍ごと／小節の頭、床の拍の線の設定の両方、既定・寄せる・引く・低い角度・斜め・後ろの視点で同じ'''
    ed = open_ed(t)
    cx = ed.js("(window._dbg.rt.cellPos(1,0)[0]+window._dbg.rt.cellPos(2,0)[0])/2")
    c0 = ed.js("window._dbgApp.cam()")
    for light in (False, True):
        if light:
            hover_off_grid(ed); ed.key('Tab')
            wait_until(ed, "window._dbgApp.state().lightMode", label='LIGHTING')
        for mode in ('beat', 'bar'):
            ed.js(f"(e=>{{e.value='{mode}';e.dispatchEvent(new Event('change'))}})(document.getElementById('beatLineSel'))")
            for beat in (4, 5):
                name = f"{'LIGHTING' if light else 'NOTES'}/{mode}/拍{beat}"
                _goto(ed, beat)
                r, w = _floor_lines(ed, beat)
                h, f = r['head'], r['frame']
                ys = w['y'] + h['y'] + [f['y'][0]]
                t.ok(max(ys) - min(ys) < 1e-6, f'{name}: 白い線・赤い線・枠の下の端は同じ高さ（厚み無し）{[round(y, 4) for y in ys]}')
                t.ok(abs(sum(w['z']) - sum(h['z'])) < 1e-6 and abs(sum(w['z']) - sum(f['z'])) < 1e-6, f'{name}: 奥行きの真ん中も同じ')
                side = h['z'][0] - w['z'][0]
                t.ok(side > 0.8 * (h['z'][1] - h['z'][0]), f'{name}: 片側に見える白（{side:.3f}）は赤い線と同じくらいの太さ')
                t.ok(w['z'][1] - w['z'][0] < 0.12, f'{name}: 太すぎない（分割 1/16 の間隔 0.16 より細い）')
                for vn, v in (('既定', None), *VIEWS.items()):
                    if v:
                        _look(ed, (cx + v[0], v[1], v[2]), (cx, 0.3, 0))
                    a, b = _bands(ed, w, h, cx)
                    t.ok(a > 0 and b > 0 and min(a, b) / max(a, b) > 0.8, f'{name}/{vn}: 手前 {a:.2f}px・奥 {b:.2f}px')
                _look(ed, c0['pos'], c0['tgt'])
    t.no_errors()


def test_beat_line_pixels(t):
    '''画素でも: 赤い線の手前と奥が白っぽい灰色・真ん中が赤（重なる順が正しい）。NOTES・LIGHTING'''
    ed = open_ed(t)
    render_3d(ed)
    cx = ed.js("(window._dbg.rt.cellPos(1,0)[0]+window._dbg.rt.cellPos(2,0)[0])/2+0.2")
    for light, want in ((False, 0x86), (True, 0x6e)):
        if light:
            hover_off_grid(ed); ed.key('Tab')
            wait_until(ed, "window._dbgApp.state().lightMode", label='LIGHTING')
        _goto(ed, 5)
        c0 = ed.js("window._dbgApp.cam()")
        _look(ed, (cx - 0.8, 1.3, -1.5), (cx, 0, 0))
        r, w = _floor_lines(ed, 5)
        hz = r['head']['z']
        for side, z in (('手前', (w['z'][0] + hz[0]) / 2), ('奥', (w['z'][1] + hz[1]) / 2)):
            ok, got = pixel_near(ed, *_xy(ed, cx, w['y'][0], z), (want, want, want), tol=45)
            t.ok(ok and max(got) - min(got) < 45, f"{'LIGHTING' if light else 'NOTES'}/{side}: 白い線が見える（{got}）")
        ok, got = pixel_near(ed, *_xy(ed, cx, w['y'][0], 0), (0xff, 0x33, 0x44), tol=60)
        t.ok(ok, f"{'LIGHTING' if light else 'NOTES'}/真ん中: 赤い線（{got}）")
        _look(ed, c0['pos'], c0['tgt'])
    t.no_errors()


def test_mouse_line_centered(t):
    '''マウスの拍の黄色い線も同じ: 拍の白い線と同じ高さで真ん中に乗り、手前と奥の白が同じ（カメラ固定モード・斜めから見た時も）'''
    ed = open_ed(t)
    cx = ed.js("(window._dbg.rt.cellPos(1,0)[0]+window._dbg.rt.cellPos(2,0)[0])/2")
    to_edit_cam(ed)
    _look(ed, (cx - 3.2, 3.1, -3.7), (cx, 0, 2))
    beat = round(state(ed)['cur']) + 1
    r, w = _floor_lines(ed, beat)
    mv(ed, *_xy(ed, r['head']['x'][0] + 0.02, 0, sum(w['z']) / 2))   # 床の線の外の端（マスの外）
    wait_until(ed, "!!window._dbgApp.floorLines().mouse", label='黄色い線')
    r, w = _floor_lines(ed, beat)
    m = r['mouse']
    ys = w['y'] + m['y']
    t.ok(max(ys) - min(ys) < 1e-6 and abs(sum(m['z']) - sum(w['z'])) < 1e-6, f'拍{beat}の白い線と同じ高さ・真ん中（{m} / {w}）')
    a, b = _bands(ed, w, m, cx)
    t.ok(a > 0 and b > 0 and min(a, b) / max(a, b) > 0.8, f'手前 {a:.2f}px・奥 {b:.2f}px')
    t.no_errors()


def test_below_floor_not_hidden(t):
    '''一番下の段の↓→↑のアーク（下へふくらみ、既定の曲がりで床の下へ出る）が床に隠れず見える（画素）'''
    ed = open_ed(t)
    _goto(ed, 6)
    place_at(ed, 1, 0)
    _goto(ed, 8)
    ed.key('b')
    ed.key('b')   # ↓→↑
    place_at(ed, 1, 0)
    click_obj(ed, beat=8, x=1, y=0)
    _goto(ed, 6)
    click_obj(ed, beat=6, x=1, y=0, shift=True)
    hover_off_grid(ed)
    ed.key('r', ctrl=True)
    wait_until(ed, "window._dbgApp.state().counts.arcs===1", label='アークを作る')
    a = objs(ed)['arcs'][0]
    t.eq((a['d'], a['tc'], a['mu'], a['tmu']), (1, 0, 1, 1), '頭は↓・尾は↑・既定の曲がり')
    ed.key('a')
    render_3d(ed)
    wx, wy = ed.js("window._dbg.rt.cellPos(1,0)")
    low = wy - 0.55 * 0.75   # 曲線の真ん中（buildArc の制御点）
    t.ok(low < 0, f'アークの一番低い所（{low:.3f}）は床より下')
    x, y = _xy(ed, wx, low, 2.52)   # 真ん中＝1拍先（1拍＝2.52）
    ok, got = pixel_near(ed, x, y, (0xb0, 0x20, 0x40), tol=90)
    t.ok(ok and got[0] > got[1] + 60, f'床の下の所もアークの赤が見える（{got}）')
    t.no_errors()


def test_empty_cell_over_ahead_note(t):
    '''配置モードで、空きのマスの真ん中に奥（先の拍）のノーツが重なって見える時: マスの真ん中を押すと置ける（予告も出る・右クリックでも奥のノーツは消えない）。
    奥のノーツの真ん中を押すと今までどおりそのノーツを選ぶ。壁のブラシも同じ'''
    ed = open_ed(t)
    _goto(ed, 2.5)
    c = ed.js("window._dbgApp.cellScreen(3,1)")
    o = find_obj(ed, beat=3, x=2, y=0)
    t.ok(abs(c['x'] - o['sx']) < 22 and abs(c['y'] - o['sy']) < 22, f"前提: マス (3,1) の真ん中に拍3の青(2,0) が重なって見える（{c['x']:.0f},{c['y']:.0f} / {o['sx']:.0f},{o['sy']:.0f}）")
    n0 = counts(ed)['notes']
    mv(ed, c['x'], c['y']); frames(ed)
    p = ed.js("window._dbgApp.place()")
    t.eq((p['act'], p['ghost'], p['hover']), ('place', {'x': 3, 'y': 1}, False), 'マスの真ん中: 置く予告（奥のノーツの枠は出ない）')
    ed.click(c['x'], c['y'], button='right'); frames(ed)
    t.eq(counts(ed)['notes'], n0, '右クリックでも奥のノーツは消えない')
    ed.click(c['x'], c['y']); frames(ed)
    t.eq([(n['x'], n['y']) for n in notes_at(ed, 2.5)], [(3, 1)], 'マスに置ける')
    hover_off_grid(ed)
    ed.key('z', ctrl=True)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n0}", label='Undo')
    mv(ed, o['sx'], o['sy']); frames(ed)
    p = ed.js("window._dbgApp.place()")
    t.eq((p['act'], p['obj'], p['ghost'], p['hover']), ('select', {'kind': 'note', 'beat': 3, 'x': 2, 'y': 0}, None, True), '奥のノーツの真ん中: 選ぶ予告')
    ed.click(o['sx'], o['sy']); frames(ed)
    t.eq((state(ed)['sel'], counts(ed)['notes'], notes_at(ed, 2.5)), (1, n0, []), '奥のノーツを選ぶ（置かない）')
    hover_off_grid(ed)
    ed.key('a')
    pie_pick(ed, 'w', 240)   # 壁
    mv(ed, c['x'], c['y']); ed.click(c['x'], c['y']); frames(ed)
    t.eq(ed.js("window._dbgApp.edit().wallStage"), 'width', '壁のブラシでもマスの真ん中なら仮配置が始まる')
    t.no_errors()
