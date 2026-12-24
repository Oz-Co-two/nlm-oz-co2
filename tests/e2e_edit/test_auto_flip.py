"""置いたら向きを反転（手ごとの次の向き）と、向きの ±90° 回転（2026-12-13）。

オンの時、手（色）ごとの次の向き＝その手の、置く位置より前にある最後のノーツの逆向き（ボムは数えない・ドットはさかのぼる）をブラシへ入れる。
求めるのは 置いた直後・ブラシの色を切り替えた時・オンにした時、と、ブラシが自動で決めた向きのままの間に置く位置が動いた時。
手で向きを変えたら次に置くまで求め直さない。既定はオン（2026-12-13 利用者の決定・キーが無い＝オン・'0' を保存した人はオフ）。
テストの環境は bsnm_autoFlip='0'（tools/cdp.py の Editor.TEST_SETTINGS＝ほかのテストの向きが前のまま）＝既定を確かめる時は設定のキーを消して開き直す（_reopen）。
素材 basic: BPM120・スナップ1/2・ノーツは全部↓（赤: 拍1(1,0)・拍3(0,1)(1,0)(1,2) / 青: 拍2(2,0)・拍3(3,1)(2,0)(2,2)）。ブラシの既定は赤の↓。
向き（cutDirection）: 0↑ 1↓ 2← 3→ 4↖ 5↗ 6↙ 7↘ 8ドット。"""
import json
from pathlib import Path

from e2e_helpers import notes_at, place_at, state, switch_diff, wait_until
from edit_helpers import click_obj, hover_obj, hover_off_grid, open_ed, undo, wait_cells_on_screen, wheel
from nlmtest import LIGHT_RENDER_JS

CUR = "window._dbgApp.state().cur"


def _af(ed):
    return ed.js("window._dbgApp.autoFlip()")


def _brush_is(ed, d, c=None, label=''):
    js = f"window._dbgApp.state().brush.d==={d}" + (f"&&window._dbgApp.state().brush.c==={c}" if c is not None else '')
    wait_until(ed, js, label=label or f'ブラシの向き {d}')


def _goto(ed, beat):
    """←→ でスナップ（1/2 拍）ずつ再生位置を動かす（配置モード＝置く位置が再生位置）"""
    hover_off_grid(ed)
    n = round((beat - state(ed)['cur']) * 2)
    for _ in range(abs(n)):
        ed.key('ArrowRight' if n > 0 else 'ArrowLeft')
    wait_until(ed, f"Math.abs({CUR}-({beat}))<1e-9", label=f'拍{beat}へ')
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")   # 置く位置が動いた時の求め直しは描画のたび


def _key(ed, k, **mods):
    hover_off_grid(ed)
    ed.key(k, **mods)


def _toggle(ed, on):
    _key(ed, 'g')
    wait_until(ed, f"window._dbgApp.autoFlip().on==={'true' if on else 'false'}", label=f"G で{'オン' if on else 'オフ'}")


def _reopen(ed, val):
    """設定 bsnm_autoFlip を val（None＝キー無し＝一度も切り替えていない人）にして開き直し、素材 basic を読む（open_ed と同じ待ち）"""
    p = Path(ed.data_dir) / "config" / "settings.json"
    with ed._serve._settings_lock:
        o = json.loads(p.read_text(encoding="utf-8"))
        if val is None:
            o.pop("bsnm_autoFlip", None)
        else:
            o["bsnm_autoFlip"] = val
        ed._serve._write_text_atomic(str(p), json.dumps(o, ensure_ascii=False, indent=1))
    ed.reload()   # localStorage も消す＝settings.json から読み直す
    ed.js(LIGHT_RENDER_JS)
    ed.load_fixture("basic", settle=0.3)
    wait_until(ed, "window._dbgApp.state().camMode==='place'&&!!document.getElementById('pvVisStruct')?.innerHTML", timeout=10.0, label="起動処理の完了")
    wait_cells_on_screen(ed)
    return ed


def test_auto_flip_default_on(t):
    '''既定はオン（設定のキーが無い＝一度も切り替えていない人）: 置いたらその手の次の向きを逆向きに。'0' を保存した人はオフのまま（置いても向きは変わらない）'''
    ed = open_ed(t)
    t.eq((ed.js("localStorage.getItem('bsnm_autoFlip')"), _af(ed)['on']), ('0', False), "テストの環境は '0'＝オフ")
    _reopen(ed, None)
    a = _af(ed)
    t.eq((ed.js("localStorage.getItem('bsnm_autoFlip')"), a['on']), (None, True), '設定のキーが無い＝オン（キーは書かない）')
    t.eq(ed.js("document.getElementById('autoFlipChk').checked"), True, '環境設定の行もオン')
    _goto(ed, 4)
    _brush_is(ed, 0, 0, '拍4: 赤の前のノーツ（拍3の↓）の逆＝↑')
    place_at(ed, 0, 0)
    t.eq(notes_at(ed, 4), [{'x': 0, 'y': 0, 'c': 0, 'd': 0}], '↑を置く')
    _brush_is(ed, 1, 0, '置いたら逆向き（↓）')
    # '0'（自分でオフにした人）はオフのまま
    _reopen(ed, '0')
    a = _af(ed)
    t.eq((a['on'], a['ui']), (False, False), "'0' はオフ")
    t.eq(ed.js("document.getElementById('autoFlipChk').checked"), False, '環境設定の行もオフ')
    _goto(ed, 4)
    place_at(ed, 0, 0)
    t.eq(notes_at(ed, 4), [{'x': 0, 'y': 0, 'c': 0, 'd': 1}], 'ブラシのまま↓を置く')
    _goto(ed, 5)
    t.eq(state(ed)['brush'], {'c': 0, 'd': 1, 'type': 'note'}, '置いても動かしても向きは変わらない')
    t.no_errors()


def test_auto_flip_prefs_row(t):
    '''環境設定（アプリケーション設定）の「置いたら向きを反転」の行: 押すと入/切し、G・ツールバーの向きの一覧の行と互いに追従する（設定は bsnm_autoFlip に残す）'''
    ed = open_ed(t)
    ed.js("document.querySelector('.mbMenu button[data-act=settings]').click();true")   # 環境設定（開いた時はアプリケーション設定のタブ）
    wait_until(ed, "document.getElementById('settingsBg').style.display==='flex'", label="環境設定が開く")
    ed.js("document.getElementById('autoFlipChk').scrollIntoView({block:'center'});true")
    ck = "document.getElementById('autoFlipChk')"
    t.eq(ed.js(f"{ck}.checked"), False, '最初はオフ（テストの環境）')
    r = ed.js(f"(b=>({{x:b.left+8,y:b.top+b.height/2}}))({ck}.getBoundingClientRect())")
    ed.click(r['x'], r['y'])
    wait_until(ed, "window._dbgApp.autoFlip().on===true", label='環境設定の行でオン')
    t.eq((ed.js("localStorage.getItem('bsnm_autoFlip')"), _af(ed)['ui']), ('1', True), '設定に残し、ツールバーの行も点く')
    ed.click(r['x'], r['y'])
    wait_until(ed, "window._dbgApp.autoFlip().on===false", label='もう一度でオフ')
    t.eq((ed.js("localStorage.getItem('bsnm_autoFlip')"), _af(ed)['ui']), ('0', False), 'オフも残す（キーを消さない＝既定のオンに戻らない）')
    ed.js("document.getElementById('settingsClose').click();true")
    _toggle(ed, True)
    t.eq(ed.js(f"{ck}.checked"), True, 'G でオン＝環境設定の行も追従')
    ed.js("document.getElementById('tbModeNote').click()")
    wait_until(ed, "getComputedStyle(document.getElementById('tbDirPanel')).display==='block'", label='向きの一覧が開く')
    ed.js("document.getElementById('tbAutoFlip').click();true")
    wait_until(ed, "window._dbgApp.autoFlip().on===false", label='ツールバーの行でオフ')
    t.eq(ed.js(f"{ck}.checked"), False, 'ツールバーでオフ＝環境設定の行も追従')
    t.no_errors()


def test_auto_flip_hands(t):
    '''オン: 置いたらその手の次の向きを逆向きに・位置を動かすと求め直す・F で手を替えるとその手の次の向き・両手を同じ拍に置いても手ごと'''
    ed = open_ed(t)
    _toggle(ed, True)
    a = _af(ed)
    t.eq((a['on'], a['ui']), (True, True), 'オンになる（向きの一覧の印も点く）')
    t.eq(ed.js("localStorage.getItem('bsnm_autoFlip')"), '1', '設定に残す（bsnm_autoFlip）')
    t.eq(state(ed)['brush']['d'], 1, '拍0より前に赤のノーツは無い＝今のブラシのまま')
    _goto(ed, 4)
    _brush_is(ed, 0, 0, '拍4: 赤の前のノーツ（拍3の↓）の逆＝↑')
    place_at(ed, 0, 0)
    t.eq(notes_at(ed, 4), [{'x': 0, 'y': 0, 'c': 0, 'd': 0}], '↑を置く')
    _brush_is(ed, 1, 0, '置いたら逆向き（↓）')
    _goto(ed, 3.5)
    _brush_is(ed, 0, 0, '拍3.5へ戻す: その位置より前のノーツ（拍3の↓）で求め直す＝↑')
    _goto(ed, 4.5)
    _brush_is(ed, 1, 0, '拍4.5: 前のノーツ（拍4の↑）の逆＝↓')
    _key(ed, 'f')
    _brush_is(ed, 0, 1, 'F で青へ: 青の前のノーツ（拍3の↓）の逆＝↑')
    place_at(ed, 3, 0)
    _brush_is(ed, 1, 1, '青を置いたら逆向き（↓）')
    _key(ed, 'f')
    _brush_is(ed, 1, 0, 'F で赤へ: 赤の前のノーツ（拍4の↑）の逆＝↓')
    # 両手を同じ拍（5）に置く
    _goto(ed, 5)
    place_at(ed, 0, 0)
    _brush_is(ed, 0, 0, '赤↓を置いたら↑')
    _key(ed, 'f')
    _brush_is(ed, 1, 1, '同じ拍で青へ: 青の前のノーツ（拍4.5の↑）の逆＝↓')
    place_at(ed, 3, 0)
    t.eq(sorted((n['c'], n['d']) for n in notes_at(ed, 5)), [(0, 1), (1, 1)], '拍5に赤↓・青↓（手ごとに求めた向き）')
    _brush_is(ed, 0, 1, '青↓を置いたら↑')
    _toggle(ed, False)
    t.eq(ed.js("localStorage.getItem('bsnm_autoFlip')"), '0', 'オフも設定に残す')
    _key(ed, 'f')
    _brush_is(ed, 0, 0, 'オフでは F で手を替えても求め直さない（赤なら拍4の↑の逆＝↓になるところ）')
    _goto(ed, 4.5)
    t.eq(state(ed)['brush']['d'], 0, 'オフでは位置を動かしても求め直さない（拍4.5なら拍4の↑の逆＝↓になるところ）')
    t.no_errors()


def _new_project(ed):
    """ファイル→新規（未保存の確認が出たら「保存せずに続行」）"""
    ed.js("window._dbg.rt.newProject();true")
    btn = "document.querySelector('#dirtyDlg .ddBtns button:nth-child(2)')"
    wait_until(ed, f"!!{btn}||window._dbgApp.nle().clips.length===0", label='新規（または未保存の確認）')
    ed.js(f"(b=>{{ if(b) b.click(); return true; }})({btn})")
    wait_until(ed, "window._dbgApp.state().counts.notes===0", label='新規の空のプロジェクト')
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")


def test_auto_flip_starts_down(t):
    '''ノーツの無い所からは、どちらの手も↓から始まる（2026-12-21 利用者の決定）: 赤と青を交互に置く・前の譜面で反転した向きも手で変えた向きも新規に持ち越さない・空の難易度へ替えた時も↓'''
    ed = open_ed(t)
    _toggle(ed, True)
    _goto(ed, 4)
    place_at(ed, 0, 0)
    _key(ed, 'f')
    _brush_is(ed, 0, 1, '前の譜面: 青の次の向きは↑')
    _new_project(ed)
    _brush_is(ed, 1, None, '新規: ↓から（前の譜面の↑を持ち越さない）')
    if state(ed)['brush']['c'] != 0:
        _key(ed, 'f')
    _brush_is(ed, 1, 0, '赤も↓')
    _goto(ed, 1)
    want, d = [], {0: 1, 1: 1}
    for i in range(4):   # 赤→青→赤→青（半拍ずつ）
        c, b = i % 2, 1 + i * 0.5
        _brush_is(ed, d[c], c, f'拍{b}: {"赤青"[c]}の次の向き（{i // 2 + 1}個目）')
        place_at(ed, 0 if c == 0 else 3, 0)
        want.append((b, c, d[c]))
        d[c] = 1 - d[c]   # ↓⇔↑
        _brush_is(ed, d[c], c, '置いたら逆向き')
        _key(ed, 'f')
        _brush_is(ed, d[1 - c], 1 - c, f'F で{"赤青"[1 - c]}へ: その手の次の向き（無ければ↓）')
        _goto(ed, b + 0.5)
    t.eq([(b, n['c'], n['d']) for b, _, _ in want for n in notes_at(ed, b)], want, '赤↓・青↓・赤↑・青↑')
    # 置いた後（赤の次は↓・青の次は↓）に赤を1つ足して次を↑にしてから、空の難易度へ
    place_at(ed, 0, 0)
    _brush_is(ed, 0, 0, '赤↓を置いたら↑')
    switch_diff(ed, 'Expert')
    _brush_is(ed, 1, 0, '空の難易度: ↓から')
    # 手で変えた向きも新規には持ち越さない
    _key(ed, 'b')
    wait_until(ed, "window._dbgApp.state().brush.d!==1", label='±90° で変えた')
    _new_project(ed)
    _brush_is(ed, 1, None, '新規: 手で変えた向きも持ち越さず↓から')
    t.no_errors()


def test_auto_flip_color_panel(t):
    '''ツールバーの色の箱→色の画面のノーツの帯（赤・青）で手を替えても、その手の次の向きになる。今の手の帯を押しただけでは、手で決めた向きを変えない'''
    ed = open_ed(t)
    _toggle(ed, True)
    _goto(ed, 4)
    place_at(ed, 0, 0)   # 赤: 拍3の↓の逆＝↑を置く→次は↓
    _brush_is(ed, 1, 0, '赤↑を置いたら↓')
    _goto(ed, 4.5)
    ed.js("document.getElementById('tbColSw').click();true")
    bar = lambda i: f"document.querySelectorAll('.cpCols[data-cols=note] .cpNoteBar')[{i}]"
    wait_until(ed, f"!!{bar(1)}", label='色の画面のノーツの帯')
    ed.js(f"{bar(1)}.click();true")
    _brush_is(ed, 0, 1, '青の帯: 青の前のノーツ（拍3の↓）の逆＝↑')
    ed.js(f"{bar(0)}.click();true")
    _brush_is(ed, 1, 0, '赤の帯: 赤の前のノーツ（拍4の↑）の逆＝↓')
    ed.js("document.getElementById('cpanel')?.remove();true")
    _key(ed, 'b')   # 手で向きを変える（↓→←）
    wait_until(ed, "window._dbgApp.state().brush.d!==1", label='±90° で変えた')
    d = state(ed)['brush']['d']
    ed.js("document.getElementById('tbColSw').click();true")
    wait_until(ed, f"!!{bar(0)}", label='色の画面')
    ed.js(f"{bar(0)}.click();true")
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")
    t.eq((state(ed)['brush']['c'], state(ed)['brush']['d']), (0, d), '今の手の帯を押しただけ＝手で決めた向きのまま')
    ed.js("document.getElementById('cpanel')?.remove();true")
    t.no_errors()


def test_auto_flip_manual_and_dot(t):
    '''手で変えた向き（Alt+ホイール・D・±90°）は次に置くまで上書きしない・ドットを置いたら前のドットでない向きの逆・ボムは数えない'''
    ed = open_ed(t)
    _toggle(ed, True)
    _goto(ed, 4)
    _brush_is(ed, 0, 0, '拍4: ↑（自動）')
    p = hover_off_grid(ed)
    wheel(ed, p['x'], p['y'], 100, alt=True)   # 空き地の Alt+ホイール＝ブラシだけ 45° 回す（↑→↗）
    _brush_is(ed, 5, 0, 'Alt+ホイールで↗')
    t.eq(_af(ed)['auto'], False, '手で変えた＝自動ではない')
    _goto(ed, 4.5)
    t.eq(state(ed)['brush']['d'], 5, '位置を動かしても手で決めた向き（↗）のまま')
    place_at(ed, 0, 0)
    _brush_is(ed, 6, 0, '置いたら逆向き（↗の逆＝↙）・また自動になる')
    t.eq(_af(ed)['auto'], True, '置いたら自動に戻る')
    _goto(ed, 5)
    _brush_is(ed, 6, 0, '拍5: 前のノーツ（拍4.5の↗）の逆＝↙')
    # ドット: D でブラシをドットにして置く→前のドットでない向き（拍4.5の↗）の逆＝↙
    _key(ed, 'd')
    _brush_is(ed, 8, 0, 'D でドット（手で変えた）')
    place_at(ed, 1, 0)
    t.eq(notes_at(ed, 5), [{'x': 1, 'y': 0, 'c': 0, 'd': 8}], 'ドットを置く')
    _brush_is(ed, 6, 0, 'ドットを置いたら、その前のドットでない向き（拍4.5の↗）の逆＝↙')
    _goto(ed, 6)
    _brush_is(ed, 6, 0, '拍6: 前の最後はドット（拍5）＝さかのぼって拍4.5の↗の逆＝↙')
    _key(ed, 'b')
    _brush_is(ed, 4, 0, 'B で時計回りに 90°（↙→↖）')
    t.eq(_af(ed)['auto'], False, '±90° も手で変えた扱い')
    _goto(ed, 6.5)
    t.eq(state(ed)['brush']['d'], 4, '位置を動かしても上書きしない')
    t.no_errors()


def test_auto_flip_bombs_ignored(t):
    '''ボムは数えない: 赤の前のノーツの後にボムを置いても、次の向きは前のノーツの逆のまま'''
    ed = open_ed(t)
    _goto(ed, 4)
    ed.js("window._dbg.rt.setBrushType('bomb')")
    hover_off_grid(ed)
    n0 = ed.js("window._dbgApp.state().counts.bombs")
    pc = ed.js("window._dbgApp.cellScreen(0,0)")
    ed.move(pc['x'], pc['y']); ed.wait(0.15)
    ed.click(pc['x'], pc['y'])
    wait_until(ed, f"window._dbgApp.state().counts.bombs==={n0 + 1}", label='拍4にボム')
    ed.js("window._dbg.rt.setBrushType('note')")
    _goto(ed, 4.5)
    _toggle(ed, True)
    _brush_is(ed, 0, 0, 'オンにした時: 拍4のボムは数えず、拍3の↓の逆＝↑')
    t.no_errors()


def test_auto_flip_toolbar_row(t):
    '''ツールバーの向きの一覧の下の「置いたら向きを反転」で入/切できる（押しても一覧は閉じない・キーの表示は今の割り当て）'''
    ed = open_ed(t)
    ed.js("document.getElementById('tbModeNote').click()")
    wait_until(ed, "getComputedStyle(document.getElementById('tbDirPanel')).display==='block'", label='向きの一覧が開く')
    t.eq(ed.js("document.querySelector('#tbAutoFlip .afKey').textContent"), 'G', 'キーの表示')
    r = ed.js("(()=>{const b=document.getElementById('tbAutoFlip').getBoundingClientRect();return {x:b.left+b.width/2,y:b.top+b.height/2}})()")
    ed.move(r['x'], r['y'])
    ed.click(r['x'], r['y'])
    wait_until(ed, "window._dbgApp.autoFlip().on===true&&window._dbgApp.autoFlip().ui===true", label='押すとオン')
    t.eq(ed.js("getComputedStyle(document.getElementById('tbDirPanel')).display"), 'block', '押しても一覧は閉じない')
    ed.click(r['x'], r['y'])
    wait_until(ed, "window._dbgApp.autoFlip().on===false&&window._dbgApp.autoFlip().ui===false", label='もう一度押すとオフ')
    t.no_errors()


def test_rotate_90(t):
    '''B＝時計回りに 90°・V＝反時計回りに 90°（ブラシ）。カーソルの下が選択中のノーツなら選んだノーツを回し、Undo で戻る（Alt+ホイールと同じ対象）'''
    ed = open_ed(t)
    for k, d, lb in (('b', 2, '↓→←'), ('b', 0, '←→↑'), ('v', 2, '↑→←'), ('v', 1, '←→↓'), ('v', 3, '↓→→')):
        _key(ed, k)
        _brush_is(ed, d, label=f'{k.upper()}: {lb}')
    _key(ed, 'd')
    _brush_is(ed, 8, label='D でドット')
    _key(ed, 'b')
    _brush_is(ed, 1, label='ドットから回すと矢印へ戻す（Alt+ホイールと同じ・↓）')
    t.eq(state(ed)['brush']['c'], 0, 'ブラシの色は変わらない')
    click_obj(ed, beat=1, x=1, y=0)
    wait_until(ed, "window._dbgApp.state().sel===1", label='拍1のノーツを選ぶ')
    hover_obj(ed, beat=1, x=1, y=0)
    ed.key('b')
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===1&&n.x===1&&n.y===0&&n.d===2)", label='選んだノーツが↓→←')
    t.eq(state(ed)['brush']['d'], 2, 'ブラシも回した向き')
    hover_off_grid(ed)
    undo(ed)
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===1&&n.x===1&&n.y===0&&n.d===1)", label='Undo で元の↓')
    click_obj(ed, beat=1, x=1, y=0)
    wait_until(ed, "window._dbgApp.state().sel===1", label='もう一度選ぶ')
    hover_obj(ed, beat=1, x=1, y=0)
    ed.key('v')
    wait_until(ed, "window._dbgApp.notes().notes.some(n=>n.beat===1&&n.x===1&&n.y===0&&n.d===3)", label='V で選んだノーツが↓→→')
    t.eq(sorted({n['d'] for n in notes_at(ed, 3)}), [1], '選んでいないノーツ（拍3）は回らない')
    t.no_errors()
