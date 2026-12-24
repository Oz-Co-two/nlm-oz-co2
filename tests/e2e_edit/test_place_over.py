"""同じ拍の同じマスの上書き（2026-12-17）。

置く拍にもうあるノーツ・ボムを、手で変えたブラシ（色・向き・種類）で左クリックすると上書き。変えていない時のクリックは選択のまま
＝置いたばかりの物を押しても書き換わらない（「置いたら向きを反転」がオンの時も）。マスの面でも縁でも同じ。決まりは js/notes/place-over.js。
素材 basic: ノーツは全部↓（赤: 拍1・3 / 青: 拍2・3）。拍5より後は空き。ブラシの既定は赤の↓。
向き（cutDirection）: 0↑ 1↓ 2← 3→ 4↖ 5↗ 6↙ 7↘ 8ドット。"""
from e2e_helpers import counts, notes_at, place_at, state, wait_until
from edit_helpers import (click_obj, find_obj, frames, hover_off_grid, mv, objs, open_ed, pie_pick, redo, to_edit_cam, undo, wheel)

B0 = 6   # 置く拍（素材のノーツより後）


def _goto(ed, beat):
    """→ でスナップ（1/2 拍）ずつ再生位置を動かす（配置モード＝置く拍が再生位置）"""
    hover_off_grid(ed)
    n = round((beat - state(ed)['cur']) * 2)
    for _ in range(abs(n)):
        ed.key('ArrowRight' if n > 0 else 'ArrowLeft')
    wait_until(ed, f"Math.abs(window._dbgApp.state().cur-({beat}))<1e-9", label=f'拍{beat}へ')
    frames(ed)


def _plan(ed):
    frames(ed)
    return ed.js("window._dbgApp.place()")


def _cell_xy(ed, x, y, edge=False):
    """マス (x,y) の真ん中（edge=True＝隣のマスとの境の近く＝ノーツの面の外の縁）"""
    a = ed.js(f"window._dbgApp.cellScreen({x},{y})")
    if not edge:
        return a['x'], a['y']
    nx = x + 1 if x < 3 else x - 1
    b = ed.js(f"window._dbgApp.cellScreen({nx},{y})")
    return a['x'] + (b['x'] - a['x']) * 0.45, a['y'] + (b['y'] - a['y']) * 0.45


def _hover(ed, x, y, edge=False):
    mv(ed, *_cell_xy(ed, x, y, edge))
    return _plan(ed)


def _click(ed, x, y, edge=False):
    """マス (x,y) を左クリックする。押す直前の予告（place()）を返す"""
    p = _hover(ed, x, y, edge)
    ed.click(*_cell_xy(ed, x, y, edge))
    frames(ed)
    return p


def _at(ed, beat=B0):
    """拍 beat のノーツ [(x,y,c,d)] とボム [(x,y)]"""
    return (sorted((n['x'], n['y'], n['c'], n['d']) for n in notes_at(ed, beat)),
            sorted((b['x'], b['y']) for b in objs(ed)['bombs'] if abs(b['beat'] - beat) < 1e-6))


def _start(t, beat=B0, flip=False):
    ed = open_ed(t)
    if flip:
        hover_off_grid(ed)
        ed.key('g')
        wait_until(ed, "window._dbgApp.autoFlip().on===true", label='G で「置いたら向きを反転」をオン')
    _goto(ed, beat)
    return ed


def _wheel_brush(ed, n=1, dy=100):
    """空き地の Alt+ホイールでブラシを 45°×n 回す（dy>0＝↓→↙→←…）"""
    p = hover_off_grid(ed)
    for _ in range(n):
        wheel(ed, p['x'], p['y'], dy, alt=True)


def test_place_over_unchanged_selects(t):
    '''手で変えていないブラシ: 置いた物の面も縁も、押すと選択（書き換わらない・置く履歴も増えない）。違う物でも選んで、色と向きをブラシへ写す'''
    ed = _start(t)
    place_at(ed, 1, 0)
    t.eq(_at(ed), ([(1, 0, 0, 1)], []), '赤↓を置いた')
    for edge in (False, True):
        hover_off_grid(ed)
        ed.key('a')   # 選択を外す
        wait_until(ed, "window._dbgApp.state().sel===0", label='選択を外す')
        p = _click(ed, 1, 0, edge)
        lb = '縁' if edge else '面'
        t.eq((p['act'], p['ghost'], p['hover']), ('select', None, True), f'{lb}: 予告は出さず、選ばれる物を枠で囲む')
        t.eq((state(ed)['sel'], _at(ed)), (1, ([(1, 0, 0, 1)], [])), f'{lb}: 選択になり、ノーツは変わらない')
    # 違う物（青↗）を置いてから、手で変えていない赤のブラシで押す
    hover_off_grid(ed)
    ed.key('f')
    _wheel_brush(ed, 1, -100)   # ↓→↘
    place_at(ed, 2, 0)
    _click(ed, 1, 0)
    t.eq(state(ed)['brush'], {'c': 0, 'd': 1, 'type': 'note'}, '赤↓を押すと、その色と向きをブラシへ写す')
    for edge in (False, True):
        p = _click(ed, 2, 0, edge)
        t.eq(p['act'], 'select', '写したブラシは手で変えた物ではない＝違う物も選択')
        t.eq(state(ed)['brush'], {'c': 1, 'd': 7, 'type': 'note'}, '押した物の色と向きを写す')
        _click(ed, 1, 0)
    t.eq(_at(ed), ([(1, 0, 0, 1), (2, 0, 1, 7)], []), 'どれも書き換わらない')
    t.no_errors()


def test_place_over_hand_ways(t):
    '''手で変えたブラシで押すと上書き: Alt+ホイール・V/B・F・D・ツールバーの向き。予告は置き換わった後の形（前の物は描かない）。Undo1回で戻る・次のクリックは選択'''
    ed = _start(t)
    place_at(ed, 1, 0)

    def wheel_(): _wheel_brush(ed, 1, 100)          # ↓→↙
    def key_(k):
        hover_off_grid(ed)
        ed.key(k)
    def toolbar():
        ed.js("document.getElementById('tbModeNote').click()")
        wait_until(ed, "getComputedStyle(document.getElementById('tbDirPanel')).display==='block'", label='向きの一覧が開く')
        ed.js("document.querySelector('#tbDirPanel .dirRow[data-d=\"3\"]').click()")
        wait_until(ed, "getComputedStyle(document.getElementById('tbDirPanel')).display==='none'", label='一覧が閉じる')

    for label, change, want in (('Alt+ホイール', wheel_, (0, 6)), ('V（反時計回りに90°）', lambda: key_('v'), (0, 3)), ('B（時計回りに90°）', lambda: key_('b'), (0, 2)),
                                ('D（ドット）', lambda: key_('d'), (0, 8)), ('F（色）', lambda: key_('f'), (1, 1)), ('ツールバーの向き', toolbar, (0, 3))):
        t.eq(_at(ed), ([(1, 0, 0, 1)], []), f'{label}: 前提＝赤↓')
        change()
        b = state(ed)['brush']
        t.eq((b['c'], b['d']), want, f'{label}: ブラシが変わった')
        u0 = state(ed)['undo']
        p = _click(ed, 1, 0)
        t.eq((p['act'], p['ghost'], p['hidden'], p['hover']), ('over', {'x': 1, 'y': 0}, {'kind': 'note', 'beat': B0, 'x': 1, 'y': 0}, False),
             f'{label}: 押す前の予告＝そのマスに新しい形・前のノーツは描かない・選択の枠は出さない')
        t.eq(_at(ed), ([(1, 0, *want)], []), f'{label}: 上書きされる（1個のまま）')
        t.eq(state(ed)['undo'] - u0, 1, f'{label}: 履歴は1つ')
        p = _click(ed, 1, 0)
        t.eq((p['act'], p['hidden'], p['shown'], _at(ed)), ('select', None, 0, ([(1, 0, *want)], [])), f'{label}: もう一度押すと選択（隠した物は残っていない）')
        hover_off_grid(ed)
        ed.key('a')
        # 選択の履歴も1つずつ積まれる＝上書きの前の数まで戻す
        while state(ed)['undo'] > u0 + 1:
            undo(ed); frames(ed)
        t.eq(_at(ed), ([(1, 0, *want)], []), f'{label}: 選択の履歴だけを戻した所では、まだ上書きした後')
        undo(ed)
        wait_until(ed, f"window._dbgApp.state().undo==={u0}", label=f'{label}: Undo')
        t.eq(_at(ed), ([(1, 0, 0, 1)], []), f'{label}: Undo 1回で元の赤↓')
        _click(ed, 1, 0)   # 元のノーツを押してブラシを赤↓へ戻す（写す）
        t.eq(state(ed)['brush'], {'c': 0, 'd': 1, 'type': 'note'}, f'{label}: 後始末')
    t.no_errors()


def test_place_over_bomb_swap(t):
    '''ノーツ⇔ボムの入れ替え（W のパイ）: 前の物は残らない・面でも縁でも・Undo 1回で戻る・Redo でまた入れ替わる。ボムの上のボムは変化なし'''
    ed = _start(t)
    place_at(ed, 1, 0)
    for edge in (False, True):
        lb = '縁' if edge else '面'
        hover_off_grid(ed)
        pie_pick(ed, 'w', 120)   # ボム
        t.eq(state(ed)['brush']['type'], 'bomb', 'ボムのブラシ')
        u0, n0 = state(ed)['undo'], counts(ed)
        p = _click(ed, 1, 0, edge)
        t.eq(p['act'], 'over', f'{lb}: 予告＝上書き')
        t.eq(_at(ed), ([], [(1, 0)]), f'{lb}: ノーツがボムに置き換わる（重ならない）')
        c = counts(ed)
        t.eq((c['notes'], c['bombs'], state(ed)['undo'] - u0), (n0['notes'] - 1, n0['bombs'] + 1, 1), f'{lb}: 数と履歴1つ')
        hover_off_grid(ed)
        undo(ed)
        wait_until(ed, f"window._dbgApp.state().counts.notes==={n0['notes']}", label='Undo')
        t.eq(_at(ed), ([(1, 0, 0, 1)], []), f'{lb}: Undo 1回で元のノーツ')
        redo(ed)
        wait_until(ed, f"window._dbgApp.state().counts.bombs==={n0['bombs'] + 1}", label='Redo')
        t.eq(_at(ed), ([], [(1, 0)]), f'{lb}: Redo でまたボム')
        u1 = state(ed)['undo']
        p = _click(ed, 1, 0, edge)
        t.eq((p['act'], _at(ed)), ('select', ([], [(1, 0)])), f'{lb}: 同じボムを押すと選択')
        hover_off_grid(ed)
        ed.key('a')
        pie_pick(ed, 'w', 0)   # ノーツ
        p = _click(ed, 1, 0, edge)
        t.eq((p['act'], _at(ed)), ('over', ([(1, 0, 0, 1)], [])), f'{lb}: ボムがノーツに置き換わる')
        t.ok(state(ed)['undo'] > u1, f'{lb}: 履歴が積まれる')
        # 保存・書き出しの元（クリップの中身）も入れ替わっている
        wait_until(ed, "(c=>c.reduce((s,x)=>s+x.n.notes,0)===9&&c.reduce((s,x)=>s+x.n.bombs,0)===0)(window._dbgApp.nle().clips)", label='クリップの中身')
    t.no_errors()


def test_place_over_auto_flip(t):
    '''「置いたら向きを反転」がオンの時: 置いたばかりのノーツの面・縁を押しても逆向きに書き換わらない（選択）。F で手を替えて戻した時・位置を動かして戻した時も。
    手で向きを変えた時・違う色へ替えた時だけ上書きし、上書きの後もまた逆向きになる'''
    ed = _start(t, flip=True)
    t.eq(state(ed)['brush'], {'c': 0, 'd': 0, 'type': 'note'}, '赤の前のノーツ（拍3の↓）の逆＝↑')
    _wheel_brush(ed, 1, 100)   # ↑→↗（手で決めた向き）
    t.eq(state(ed)['brush']['d'], 5, '↗')
    place_at(ed, 1, 0)
    t.eq((_at(ed)[0], state(ed)['brush']['d']), ([(1, 0, 0, 5)], 6), '↗を置いた。ブラシは自動で逆の↙')
    for edge in (False, True):
        p = _click(ed, 1, 0, edge)
        t.eq((p['act'], _at(ed)[0]), ('select', [(1, 0, 0, 5)]), ('縁' if edge else '面') + 'を押しても書き換わらない（選択）')
    t.eq(state(ed)['brush']['d'], 5, '選んだノーツの向き（↗）を写す')
    # 置いてすぐ2回続けて押す（ダブルクリック）
    hover_off_grid(ed); ed.key('a')
    for x, edge in ((2, False), (0, True)):
        xy = _cell_xy(ed, x, 2, edge)
        mv(ed, *xy); frames(ed)
        d = state(ed)['brush']['d']
        ed.click(*xy); ed.click(*xy)
        frames(ed)
        t.eq([n for n in _at(ed)[0] if n[0] == x], [(x, 2, 0, d)], f'ダブルクリックでも置いた向き（{d}）のまま')
        hover_off_grid(ed); ed.key('a')
    # F で青へ→青を置く→F で赤へ戻す: 赤のノーツの向きだけが違う（自動の向き）＝選択
    ed.key('f')
    place_at(ed, 3, 0)
    hover_off_grid(ed)
    ed.key('f')
    b = state(ed)['brush']
    t.ok(b['c'] == 0 and b['d'] != 5, f'赤へ戻した自動の向き（{b["d"]}）は、置いてある赤（↗）と違う')
    p = _click(ed, 1, 0)
    t.eq((p['act'], [n for n in _at(ed)[0] if n[0] == 1]), ('select', [(1, 0, 0, 5)]), 'F で手を戻しただけでは、向きは書き換わらない')
    # 位置を動かして戻す（自動の向きを求め直す）
    _goto(ed, B0 + 1); _goto(ed, B0)
    t.eq(_click(ed, 1, 0)['act'], 'select', '位置を動かして戻しても選択')
    # 違う色（F）＝上書き。向きは自動の物
    hover_off_grid(ed)
    ed.key('f')
    b = state(ed)['brush']
    p = _click(ed, 1, 0)
    t.eq((p['act'], [n for n in _at(ed)[0] if n[0] == 1]), ('over', [(1, 0, 1, b['d'])]), 'F で青にして赤を押すと、青に置き換わる')
    t.eq(_click(ed, 1, 0)['act'], 'select', '上書きした後はまた選択')
    # 手で向きを変える（V・Alt+ホイール・D）＝上書き
    for key, lb in (('v', 'V'), ('d', 'D')):
        hover_off_grid(ed)
        ed.key(key)
        b = state(ed)['brush']
        p = _click(ed, 1, 0)
        t.eq((p['act'], [n for n in _at(ed)[0] if n[0] == 1]), ('over', [(1, 0, 1, b['d'])]), f'{lb} で変えた向きに置き換わる')
        t.eq((_click(ed, 1, 0)['act'], [n for n in _at(ed)[0] if n[0] == 1]), ('select', [(1, 0, 1, b['d'])]), f'{lb}: もう一度押しても書き換わらない')
    t.no_errors()


def test_place_over_after_editing_selection(t):
    '''選んだノーツを Alt+ホイール・F・D・V で直した時にブラシがついていっても、手で変えた扱いにしない＝次に別のノーツを押すと選択。物の上の Alt+ホイールでブラシだけ回した時は上書き'''
    ed = _start(t)
    place_at(ed, 0, 0)
    place_at(ed, 2, 0)
    for label, act in (('Alt+ホイール', lambda p: wheel(ed, *p, 100, alt=True)), ('V', lambda p: ed.key('v')), ('F', lambda p: ed.key('f')), ('D', lambda p: ed.key('d'))):
        _click(ed, 0, 0)
        t.eq(state(ed)['sel'], 1, f'{label}: 選んだ')
        p = _cell_xy(ed, 0, 0)
        act(p)
        frames(ed)
        mine = [n for n in _at(ed)[0] if n[0] == 0][0]
        other = [n for n in _at(ed)[0] if n[0] == 2][0]
        t.ok(mine[2:] != other[2:], f'{label}: 選んだノーツだけが変わった（{mine} / {other}）')
        t.eq(state(ed)['brush'], {'c': mine[2], 'd': mine[3], 'type': 'note'}, f'{label}: ブラシもついていく')
        p = _click(ed, 2, 0)
        t.eq((p['act'], [n for n in _at(ed)[0] if n[0] == 2]), ('select', [other]), f'{label}: 別のノーツを押すと選択（書き換わらない）')
    # 選んでいないノーツの上で回す＝ブラシだけ＝上書き
    hover_off_grid(ed); ed.key('a')
    p = _hover(ed, 0, 0)
    t.eq(p['act'], 'select', '変える前は選択')
    wheel(ed, *_cell_xy(ed, 0, 0), 100, alt=True)
    b = state(ed)['brush']
    p = _plan(ed)
    t.eq(p['act'], 'over', 'マウスを動かさなくても予告が上書きに変わる')
    ed.click(*_cell_xy(ed, 0, 0)); frames(ed)
    t.eq([n[3] for n in _at(ed)[0] if n[0] == 0], [b['d']], 'その向きに置き換わる')
    t.no_errors()


def test_place_over_shift_and_other_beat(t):
    '''Shift+クリックはいつでも選択（予告も出さない）・違う拍の物はブラシを変えていても選択・壁のブラシの時も選択'''
    ed = _start(t)
    place_at(ed, 1, 0)
    _wheel_brush(ed, 1, 100)
    x, y = _cell_xy(ed, 1, 0)
    t.eq(_hover(ed, 1, 0)['act'], 'over', '前提: 上書きの予告')
    mv(ed, x, y, shift=True)
    p = _plan(ed)
    t.eq((p['act'], p['ghost'], p['hidden'], p['hover']), ('select', None, None, True), 'Shift を押している間は選択の枠')
    ed.click(x, y, shift=True); frames(ed)
    t.eq((state(ed)['sel'], _at(ed)[0]), (1, [(1, 0, 0, 1)]), 'Shift+クリック＝選択に足すだけ')
    mv(ed, *_cell_xy(ed, 2, 0), shift=True)
    t.eq(_plan(ed)['ghost'], None, '空きのマスも、Shift の間は置く予告を出さない（範囲選択になる）')
    # 違う拍（1拍先）のノーツ
    hover_off_grid(ed); ed.key('a')
    _goto(ed, B0 - 1)
    o = find_obj(ed, beat=B0, x=1, y=0)
    mv(ed, o['sx'], o['sy'])
    p = _plan(ed)
    t.eq((p['act'], p['ghost']), ('select', None), '違う拍の物の上は選択')
    ed.click(o['sx'], o['sy']); frames(ed)
    t.eq((state(ed)['sel'], _at(ed)[0], _at(ed, B0 - 1)[0]), (1, [(1, 0, 0, 1)], []), '選ぶだけ（置かない・書き換えない）')
    # 壁のブラシ
    hover_off_grid(ed); ed.key('a')
    _goto(ed, B0)
    pie_pick(ed, 'w', 240)
    p = _click(ed, 1, 0)
    t.eq((state(ed)['sel'], _at(ed)[0], counts(ed)['walls']), (1, [(1, 0, 0, 1)], 0), '壁のブラシでノーツの面を押すと選択')
    t.no_errors()


def test_place_over_edit_cam(t):
    '''カメラ固定モードでも同じ: 置く拍（黄色の枠）の物の上＝手で変えたブラシなら上書き・変えていなければ選択'''
    ed = open_ed(t)
    to_edit_cam(ed)
    o = find_obj(ed, beat=1, x=1, y=0)

    def aim():
        """拍1の赤ノーツの面の上へ。置く拍（黄色の枠）がその拍になるまで、床の拍の線から枠の中へ入れる"""
        for dy in range(90, 10, -6):
            mv(ed, o['sx'], o['sy'] + dy)
            if _plan(ed)['beat'] == 1:
                break
        mv(ed, o['sx'], o['sy'])
        return _plan(ed)
    p = aim()
    t.eq((p['beat'], p['act']), (1, 'select'), '置く拍が拍1・変えていない＝選択')
    ed.key('b')   # 選んでいないノーツの上＝ブラシだけ（↓→←）
    p = _plan(ed)
    t.eq((p['act'], p['ghost'], p['hidden']), ('over', {'x': 1, 'y': 0}, {'kind': 'note', 'beat': 1, 'x': 1, 'y': 0}), 'マウスを止めたままでも予告が変わる')
    ed.click(o['sx'], o['sy']); frames(ed)
    t.eq([(n['x'], n['y'], n['c'], n['d']) for n in notes_at(ed, 1)], [(1, 0, 0, 2)], '上書き')
    p = _plan(ed)
    t.eq((p['act'], p['hidden']), ('select', None), '上書きの後は選択に戻る')
    ed.click(o['sx'], o['sy']); frames(ed)
    t.eq((state(ed)['sel'], ed.js("window._dbgApp.edit().gizmo")), (1, 'move'), '押すと選択（つまみが出る）')
    hover_off_grid(ed)
    for _ in range(4):
        if notes_at(ed, 1)[0]['d'] == 1:
            break
        undo(ed); frames(ed)
    t.eq([(n['x'], n['y'], n['c'], n['d']) for n in notes_at(ed, 1)], [(1, 0, 0, 1)], 'Undo で元の↓')
    t.no_errors()


def test_place_over_arc_linked(t):
    '''アークの端のノーツを上書きすると、つながったアークの色・端の向きもついてくる'''
    ed = open_ed(t)
    click_obj(ed, beat=1, x=1, y=0)
    click_obj(ed, beat=3, x=1, y=2, shift=True)
    t.eq(state(ed)['sel'], 2, '赤2つを選んだ')
    hover_off_grid(ed)
    ed.key('r', ctrl=True)
    wait_until(ed, "window._dbgApp.state().counts.arcs===1", label='アークを作る')
    ed.key('a')
    _goto(ed, 1)
    a = objs(ed)['arcs'][0]
    t.eq((a['c'], a['d'], a['tc']), (0, 1, 1), 'アーク: 赤・頭も尾も↓')
    ed.key('b')   # ↓→←
    p = _click(ed, 1, 0)
    t.eq((p['act'], _at(ed, 1)[0]), ('over', [(1, 0, 0, 2)]), '頭のノーツを上書き')
    a = objs(ed)['arcs'][0]
    t.eq((a['c'], a['d'], a['tc']), (0, 2, 1), 'アークの頭の向きがついてくる（尾はそのまま）')
    hover_off_grid(ed)
    ed.key('f')
    _click(ed, 1, 0)
    a = objs(ed)['arcs'][0]
    t.eq((_at(ed, 1)[0], a['c'], a['d']), ([(1, 0, 1, 2)], 1, 2), '色を変えて上書き＝アークの色もついてくる')
    t.no_errors()


def test_place_over_onset_snap(t):
    '''分割「打点」（打点で置く補助・master の作業）でも、上書きの相手を探す拍は置く拍と同じ（placePlan・placeCellObj は autoFlipBeat＝placeSnap・
    note-feedback を取り込んだ時に足した確かめ・2026-12-18）: 3 連符の打点 8⅓ に置いたノーツを、変えていないブラシで押すと選択・
    手で向きを変えたブラシで押すと同じ拍のまま上書き（1/4 に丸めた拍に新しく置かない）'''
    from analysis_helpers import ana_mock
    from onset_helpers import open_with_onsets, sample_onsets, wait_fresh
    amt = {"vocal": 0.5, "drums": 0.5, "bass": 0.5, "other": 0.5}
    pick = {"v": 1, "regions": [{"beat": 0, "key": "A", "on": ["drums"], "amt": amt, "drum": ["kick", "snare"]},
                                {"beat": 8, "key": "B", "on": ["other"], "amt": {**amt, "other": 1}, "drum": ["kick", "snare"]}]}
    b13 = 100 / 12   # 8⅓（打点の区間 B は 1/3 拍ずつ）
    ed = open_ed(t)
    ana_mock(ed)   # 寄せ直し（onsetSnap）は本物のテストのサーバー
    open_with_onsets(ed, sample_onsets(), pick)
    wait_fresh(ed)
    wait_until(ed, "window._dbgApp.state().camMode==='place'", label="配置モード")
    ed.js("window._dbg.rt.setSnap(0.25);window._dbg.rt.setSnap('onset');true")
    wait_until(ed, "window._dbgApp.onsetSnap().on&&window._dbgApp.onsetSnap().active", label="分割「打点」")
    hover_off_grid(ed)
    for _ in range(20):
        if abs(state(ed)['cur'] - b13) < 1e-9:
            break
        b0 = state(ed)['cur']
        ed.key('ArrowRight')
        wait_until(ed, f"window._dbgApp.state().cur!=={b0!r}", timeout=5, label=f"→ で次の打点へ（{b0} から）")
    t.eq(state(ed)['cur'], b13, "8⅓ へ（打点のまま）")
    frames(ed)
    n0 = len(ed.js("window._dbgApp.notes().notes"))
    place_at(ed, 1, 0)
    t.eq(notes_at(ed, b13), [{"x": 1, "y": 0, "c": 0, "d": 1}], "8⅓ に置いた（赤の↓）")
    p = _click(ed, 1, 0)
    t.eq((p['act'], notes_at(ed, b13)), ('select', [{"x": 1, "y": 0, "c": 0, "d": 1}]), "変えていないブラシで押す＝選択（書き換えない）")
    _wheel_brush(ed, 1, 100)   # ↓→↙（手で決めた向き）
    d = state(ed)['brush']['d']
    t.ok(d != 1, f"ブラシの向きを手で変えた: {d}")
    p = _click(ed, 1, 0)
    t.eq((p['act'], notes_at(ed, b13)), ('over', [{"x": 1, "y": 0, "c": 0, "d": d}]), "手で変えたブラシで押す＝同じ拍のまま上書き")
    t.eq(len(ed.js("window._dbgApp.notes().notes")), n0 + 1, "新しいノーツは増えない（1/4 に丸めた拍などに置かない）")
    t.no_errors()
