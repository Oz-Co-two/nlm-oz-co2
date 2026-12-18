"""3Dビューのズーム（Ctrl+ホイール・2026-12-17）: 中心は環境設定の「ズームの中心」（bsnm_zoomAt）＝マウスの指す床（初めの値）／再生ヘッドの枠の真ん中。
どちらでも見る向きは変わらず、可動範囲の端では越えない所で止まる（以前は位置と注視点が別々に止まり、見下ろす角度が変わった）。
設定の切り替え・保存は tests/e2e_misc/test_view_prefs.py。"""
import math

from e2e_helpers import state, wait_until
from edit_helpers import canvas_rect, frames, hover_off_grid, open_ed, to_edit_cam, wheel

LIMIT = {'px': 20, 'py': (0.3, 18), 'tx': 14, 'ty': (-4, 10)}   # editor-app.js の CAM_LIMIT

# ワールド座標 → 画面の座標（カメラの行列から計算）
PROJ = """(p=>{window._cam.updateMatrixWorld(); const m=(M,v)=>{const e=M.elements,[x,y,z,w]=v;return [0,1,2,3].map(i=>e[i]*x+e[i+4]*y+e[i+8]*z+e[i+12]*w)};
  const c=m(window._cam.projectionMatrix,m(window._cam.matrixWorldInverse,[...p,1])), r=document.getElementById('cv').getBoundingClientRect();
  return {x:r.left+(c[0]/c[3]+1)/2*r.width,y:r.top+(1-c[1]/c[3])/2*r.height};})"""


def _cam(ed):
    frames(ed)
    return ed.js("window._dbgApp.cam()")


def _dir(c):
    """見る向き（長さ1）"""
    d = [b - a for a, b in zip(c['pos'], c['tgt'])]
    n = math.sqrt(sum(v * v for v in d))
    return [v / n for v in d]


def _same_dir(t, c0, c1, what):
    dot = sum(a * b for a, b in zip(_dir(c0), _dir(c1)))
    deg = math.degrees(math.acos(max(-1, min(1, dot))))
    t.ok(deg < 0.01, f'{what}: 見る向きが変わらない（差 {deg:.4f}°）')


def _in_range(t, c, what):
    p, g = c['pos'], c['tgt']
    e = 1e-6
    t.ok(abs(p[0]) <= LIMIT['px'] + e and LIMIT['py'][0] - e <= p[1] <= LIMIT['py'][1] + e and abs(g[0]) <= LIMIT['tx'] + e and LIMIT['ty'][0] - e <= g[1] <= LIMIT['ty'][1] + e,
         f'{what}: 位置・注視点が可動範囲の中（{[round(v, 2) for v in p]} / {[round(v, 2) for v in g]}）')


def _zoom(ed, x, y, n, dy):
    for _ in range(n):
        wheel(ed, x, y, dy, ctrl=True)


def _at(ed, fx, fy):
    r = canvas_rect(ed)
    return round(r['x'] + r['w'] * fx), round(r['y'] + r['h'] * fy)   # ホイールの位置は整数の px で届く


def _head(ed):
    """再生ヘッドの枠の真ん中（NOTES＝3段の真ん中）の画面の座標"""
    z = ed.js("window._dbgApp.state().cur") - ed.js("window._dbg.rt.viewBeat()")
    wx, wy = ed.js("(()=>{const r=window._dbg.rt,a=r.cellPos(1,1),b=r.cellPos(2,1);return [(a[0]+b[0])/2,a[1]]})()")
    p = ed.js(f"{PROJ}([{wx},{wy},{z * 2.52}])")
    return p['x'], p['y']


def _set(ed, v):
    ed.js(f"(s=>{{s.value='{v}'; s.dispatchEvent(new Event('change'));}})(document.getElementById('zoomAtSel'))")


def _reset_view(ed):
    """Q を2回＝配置モードの定位置の視点へ戻す"""
    hover_off_grid(ed)
    ed.key('q'); ed.key('q')
    wait_until(ed, "window._dbgApp.state().camMode==='place'", label='配置モード')


def test_zoom_mouse(t):
    '''マウスの位置（初めの値）: 今までどおり、マウスの指す床の点へ 0.89 倍ずつ寄る（その点は画面の同じ所に残る）。引くと 1.12 倍。見る向きは変わらない'''
    ed = open_ed(t)
    c0 = _cam(ed)
    x, y = _at(ed, 0.72, 0.25)
    floor = f"""(()=>{{const c=window._cam; c.updateMatrixWorld(); const r=document.getElementById('cv').getBoundingClientRect();
      const V=c.position.constructor, v=new V(({x}-r.left)/r.width*2-1,1-({y}-r.top)/r.height*2,0.5).unproject(c).sub(c.position).normalize();
      const k=-c.position.y/v.y; return [c.position.x+v.x*k,c.position.z+v.z*k]}})()"""   # マウスの指す床
    for i, (dy, k) in enumerate(((-100, 0.89), (-100, 0.89), (-100, 0.89), (100, 1.12), (100, 1.12))):
        c = _cam(ed)
        fx, fz = ed.js(floor)
        f = [max(-12, min(12, fx)), 0.4, max(-36, min(36, fz))]   # 中心の高さは 0.4・遠すぎる所は範囲の中へ（前からの決まり）
        _zoom(ed, x, y, 1, dy)
        c1 = _cam(ed)
        for key in ('pos', 'tgt'):
            want = [g + (p - g) * k for p, g in zip(c[key], f)]
            t.ok(max(abs(a - b) for a, b in zip(c1[key], want)) < 0.002, f'{i + 1}刻み目（{"寄る" if dy < 0 else "引く"}）: {key} は前と同じ式（{[round(v, 3) for v in c1[key]]} / {[round(v, 3) for v in want]}）')
        _same_dir(t, c0, c1, 'マウスの位置')
    t.no_errors()


def test_zoom_limit_keeps_angle(t):
    '''可動範囲の端まで引いても、見下ろす角度が変わらない（マウスの位置・再生ヘッドの両方・カメラ固定モードも）。端で止まった後も寄れば戻る'''
    ed = open_ed(t)
    x, y = _at(ed, 0.6, 0.6)
    for mode in ('mouse', 'head'):
        _set(ed, mode)
        _reset_view(ed)
        c0 = _cam(ed)
        _zoom(ed, x, y, 24, 100)
        c1 = _cam(ed)
        _same_dir(t, c0, c1, f'{mode}: 端まで引く')
        _in_range(t, c1, mode)
        t.ok(math.dist(c1['pos'], c0['pos']) > 10, f'{mode}: 十分に引けている（{math.dist(c1["pos"], c0["pos"]):.1f}）')
        _zoom(ed, x, y, 3, 100)
        c2 = _cam(ed)
        t.ok(math.dist(c1['pos'], c2['pos']) < 1e-6 and math.dist(c1['tgt'], c2['tgt']) < 1e-6, f'{mode}: 端ではもう動かない')
        _zoom(ed, x, y, 3, -100)
        c3 = _cam(ed)
        t.ok(math.dist(c3['pos'], c2['pos']) > 1, f'{mode}: 端からでも寄れる')
        _same_dir(t, c0, c3, f'{mode}: 端から寄る')
        to_edit_cam(ed)
        c0 = _cam(ed)
        _zoom(ed, x, y, 12, 100)
        c1 = _cam(ed)
        _same_dir(t, c0, c1, f'{mode}/カメラ固定: 端まで引く')
        _in_range(t, c1, f'{mode}/カメラ固定')
        hover_off_grid(ed); ed.key('q')
        wait_until(ed, "window._dbgApp.state().camMode==='place'", label='配置モードへ戻す')
    t.no_errors()


def test_zoom_head(t):
    '''再生ヘッド: マウスがどこにあっても、枠の真ん中が画面の同じ所に残ったまま寄る・引く。寄りすぎても枠を突き抜けない。寄った後に曲末・先頭へ飛んでもずれない'''
    ed = open_ed(t)
    _set(ed, 'head')
    c0, h0 = _cam(ed), _head(ed)
    for fx, fy in ((0.72, 0.25), (0.5, 0.6), (0.1, 0.95)):
        x, y = _at(ed, fx, fy)
        _zoom(ed, x, y, 4, -100)
        h = _head(ed)
        t.ok(math.dist(h, h0) < 1, f'({fx},{fy}) で4回寄る: 枠の真ん中は画面の同じ所（ずれ {math.dist(h, h0):.2f}px）')
        _same_dir(t, c0, _cam(ed), '寄る')
        _zoom(ed, x, y, 4, 100)
    _zoom(ed, x, y, 4, -100)
    c1 = _cam(ed)
    hover_off_grid(ed)
    for key in ('ArrowRight', 'ArrowLeft'):
        ed.key(key, ctrl=True)
        ed.wait(0.1)
        wait_until(ed, "!window._dbgApp.cam().anim", label='曲末・先頭への移動')
        c = _cam(ed)
        t.ok(math.dist(c['pos'], c1['pos']) < 1e-6, f'Ctrl+{key}: 寄った視点のまま（ずれ {math.dist(c["pos"], c1["pos"]):.4f}）')
    _zoom(ed, x, y, 30, -100)
    c2, h = _cam(ed), _head(ed)
    wx, wy = ed.js("(()=>{const r=window._dbg.rt,a=r.cellPos(1,1),b=r.cellPos(2,1);return [(a[0]+b[0])/2,a[1]]})()")
    d = math.dist(c2['pos'], (wx, wy, 0))
    t.ok(1.1 < d < 1.3 and math.dist(h, h0) < 1, f'寄りすぎない（枠の真ん中まで {d:.2f}）・枠の位置はそのまま')
    # LIGHTING でも、赤い枠（1段）の真ん中が残る
    _reset_view(ed)
    hover_off_grid(ed); ed.key('Tab')
    wait_until(ed, "window._dbgApp.state().lightMode", label='LIGHTING')
    frames(ed)
    lh = "(()=>{const a=window._dbgApp.lightLaneScreen(0,0), b=window._dbgApp.lightLaneScreen(8,0);return [(a.x+b.x)/2,(a.y+b.y)/2]})()"
    c0 = _cam(ed)
    x, y = _at(ed, 0.72, 0.25)
    _zoom(ed, x, y, 4, -100)
    _same_dir(t, c0, _cam(ed), 'LIGHTING')
    a, b = _cam(ed)['pos'], c0['pos']
    t.ok(a[2] > b[2] + 1 and a[1] < b[1], 'LIGHTING でも枠へ寄る')
    p = ed.js(lh)
    r = canvas_rect(ed)
    t.ok(r['x'] < p[0] < r['x'] + r['w'] and r['y'] < p[1] < r['y'] + r['h'], f'LIGHTING: 今の拍のレーンが画面に残る（{p}）')
    t.no_errors()


def test_zoom_head_edit_cam(t):
    '''カメラ固定モード・再生ヘッド: 枠が画面に見えていれば枠の真ん中が残る。見えていなければ（離れた所を見ている時）画面の真ん中が指す床の点へ寄る'''
    ed = open_ed(t)
    _set(ed, 'head')
    to_edit_cam(ed)
    x, y = _at(ed, 0.8, 0.6)
    h0, c0 = _head(ed), _cam(ed)
    _zoom(ed, x, y, 4, -100)
    t.ok(math.dist(_head(ed), h0) < 1, f'枠が見えている: 枠の真ん中は画面の同じ所（ずれ {math.dist(_head(ed), h0):.2f}px）')
    _same_dir(t, c0, _cam(ed), 'カメラ固定')
    _zoom(ed, x, y, 4, 100)
    # 再生位置を曲末へ（カメラは動かない）→ 枠は画面の外
    ed.js("(()=>{window._ctl.target.z+=40; window._cam.position.z+=40;})()")   # 曲の先の方を見る（パンと同じ＝向きは変えない）
    frames(ed)
    r, h = canvas_rect(ed), _head(ed)
    t.ok(not (r['x'] < h[0] < r['x'] + r['w']), f'前提: 枠は画面の外（{h}）')
    c0 = _cam(ed)
    mid = [c0['pos'][i] + (c0['tgt'][i] - c0['pos'][i]) * (c0['pos'][1] / (c0['pos'][1] - c0['tgt'][1])) for i in range(3)]   # 画面の真ん中が指す床の点
    p0 = ed.js(f"{PROJ}([{mid[0]},0,{mid[2]}])")
    _zoom(ed, x, y, 4, -100)
    p1 = ed.js(f"{PROJ}([{mid[0]},0,{mid[2]}])")
    t.ok(math.hypot(p1['x'] - p0['x'], p1['y'] - p0['y']) < 1.5, f'画面の真ん中の床の点が残る（{p0} → {p1}）')
    t.ok(math.dist(_cam(ed)['pos'], c0['pos']) > 1, '寄っている')
    _same_dir(t, c0, _cam(ed), '枠が画面の外')
    t.eq(state(ed)['camMode'], 'edit', 'カメラ固定モードのまま')
    t.no_errors()
