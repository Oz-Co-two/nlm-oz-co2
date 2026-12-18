"""環境設定のうち、3Dビューの見え方・操作の選び（2026-12-17）: 床の拍の線（bsnm_beatLine）・
ズームの中心（bsnm_zoomAt・動きは tests/e2e_edit/test_zoom.py）。一度も選んでいない時はキーを持たず、初めの値（editor-app.js の viewDefault）で動く。自分で選んだ時だけ保存する。すぐ効く。"""
from e2e_helpers import hover_3d, wait_until
from misc_helpers import close_prefs, ls, open_prefs, prefs_page, prefs_tab, reload_keep, wait_mirrored

LINES = "window._dbgApp.beatLines()"


def _lum(c):
    return (c >> 16 & 255) + (c >> 8 & 255) + (c & 255)


def _pick(ed, sel, key):
    """環境設定の選択欄を、フォーカスしてキー（↑↓）で切り替える"""
    ed.js(f"(e=>{{e.scrollIntoView({{block:'center'}}); e.focus();}})(document.getElementById('{sel}'))")
    ed.key(key)


def _check(t, ed, mode):
    """描いている線の濃さ・太さが設定どおりか（NOTES・LIGHTING の両方）"""
    wait_until(ed, f"{LINES}.mode==='{mode}'&&{LINES}.beats.length>8", label=f'拍の線 {mode}')
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")
    r = ed.js(LINES)
    floor = _lum(0x141414)
    for side in ('notes', 'light'):
        bar = {tuple(b[side]) for b in r['beats'] if b['beat'] % 4 == 0}
        beat = {tuple(b[side]) for b in r['beats'] if b['beat'] % 4 != 0}
        t.eq((len(bar), len(beat)), (1, 1), f'{mode}/{side}: 4拍ごとの線・ほかの拍の線はそれぞれ同じ濃さ')
        (bc, bw), (c, w) = bar.pop(), beat.pop()
        sub = r['sub'][0 if side == 'notes' else 1]
        t.ok(_lum(bc) > _lum(c) > _lum(sub) > floor, f'{mode}/{side}: 明るさは 4拍ごと > 1拍ごと > 分割の線 > 床（{bc:06x} {c:06x} {sub:06x}）')
        if mode == 'beat':
            t.ok(_lum(c) - floor > 200 and w > 0.06, f'{side}: 1拍ごとの線がはっきり見える（{c:06x}・太さ {w}）')
            t.ok(_lum(bc) < _lum(c) * 1.4 and bw < w * 1.6, f'{side}: 4拍ごとの強調は少しだけ（{bc:06x}・太さ {bw}）')
        else:
            t.ok(_lum(c) - floor < 80, f'{side}: 1拍の線はごく薄い（{c:06x}）')


def test_beat_line_pref(t):
    '''床の拍の線: 選んでいない時は「1拍ごとを濃く」（キーは持たない）。「4拍ごと」を選ぶとすぐ変わって保存され、開き直しても残る・戻せる。LIGHTING の線も同じ決まり'''
    with prefs_page(t) as ed:
        t.eq(ls(ed, 'bsnm_beatLine'), None, '最初はキーが無い')
        _check(t, ed, 'beat')
        open_prefs(ed)
        t.eq(ed.js("[document.getElementById('beatLineSel').value,document.getElementById('beatLineSel').selectedOptions[0].textContent]"), ['beat', '1 拍ごとを濃く'], '選択欄の初めの値')
        _pick(ed, 'beatLineSel', 'ArrowDown')
        _check(t, ed, 'bar')   # 画面を閉じなくてもすぐ効く
        t.eq(ls(ed, 'bsnm_beatLine'), 'bar', '選んだ値を保存')
        close_prefs(ed)
        hover_3d(ed)
        ed.key('Tab')
        wait_until(ed, "window._dbgApp.state().lightMode", label='LIGHTING')
        _check(t, ed, 'bar')
        wait_mirrored(ed, 'bsnm_beatLine')
        reload_keep(ed)
        _check(t, ed, 'bar')
        open_prefs(ed)
        t.eq(ed.js("document.getElementById('beatLineSel').value"), 'bar', '開き直しても残る')
        _pick(ed, 'beatLineSel', 'ArrowUp')
        _check(t, ed, 'beat')
        t.eq(ls(ed, 'bsnm_beatLine'), 'beat', '戻した値も保存（初めの値が変わっても選んだ物のまま）')
        t.no_errors()


def test_beat_line_bad_value(t):
    '''保存された値が知らない物（壊れた設定・後の版の値）なら、初めの値で動く'''
    with prefs_page(t) as ed:
        ed.js("localStorage.setItem('bsnm_beatLine','xx')")
        wait_mirrored(ed, 'bsnm_beatLine')
        reload_keep(ed)
        _check(t, ed, 'beat')
        t.no_errors()


def test_zoom_at_pref(t):
    '''ズームの中心: 選んでいない時は「マウスの位置」（キーは持たない）。「再生ヘッド」を選ぶとすぐ効いて保存され、開き直しても残る'''
    def zoom_x(ed):
        """画面の右の方で1刻み寄った時の、カメラの横の動き（マウスの位置なら右の床へ＝再生ヘッドの時と違う）"""
        hover_3d(ed)
        r = ed.js("(r=>({x:r.left+r.width*0.72,y:r.top+r.height*0.25}))(document.getElementById('cv').getBoundingClientRect())")
        ed.move(r['x'], r['y']); ed.wait(0.1)
        a = ed.js("window._dbgApp.cam()")['pos']
        ed.wheel(r['x'], r['y'], -100, ctrl=True)
        wait_until(ed, f"window._dbgApp.cam().pos[2]!=={a[2]}", label='寄る')
        b = ed.js("window._dbgApp.cam()")['pos']
        ed.key('q'); ed.key('q')
        wait_until(ed, "window._dbgApp.state().camMode==='place'", label='視点を戻す')
        return round(b[2] - a[2], 2)
    with prefs_page(t) as ed:
        t.eq(ls(ed, 'bsnm_zoomAt'), None, '最初はキーが無い')
        m = zoom_x(ed)
        open_prefs(ed)
        prefs_tab(ed, 'cam')
        t.eq(ed.js("[document.getElementById('zoomAtSel').value,document.getElementById('zoomAtSel').selectedOptions[0].textContent]"), ['mouse', 'マウスの位置'], '選択欄の初めの値')
        _pick(ed, 'zoomAtSel', 'ArrowDown')
        wait_until(ed, "localStorage.getItem('bsnm_zoomAt')==='head'", label='再生ヘッドを選ぶ')
        close_prefs(ed)
        h = zoom_x(ed)
        t.ok(m > h + 0.5, f'すぐ効く: 前へ寄る量が違う（マウスの位置 {m}・再生ヘッド {h}）')
        wait_mirrored(ed, 'bsnm_zoomAt')
        reload_keep(ed)
        t.eq(zoom_x(ed), h, '開き直しても再生ヘッド')
        open_prefs(ed)
        prefs_tab(ed, 'cam')
        t.eq(ed.js("document.getElementById('zoomAtSel').value"), 'head', '選択欄も残る')
        t.no_errors()
