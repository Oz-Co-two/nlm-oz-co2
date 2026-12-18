"""画面の崩れ確認で撮る画面の一覧（tests/visual）。

■ 画面の足し方
  SCENES のどれかの screens に Screen(...) を1つ足すだけ。名前(name)は基準画像のファイル名になる（英数字と_）。
  場面(Scene)は「ページを開き直して素材を読む」単位で、その中の画面は上から順に steps を実行しながら撮る
  （前の画面の leave → 次の画面の steps）。開き直しは場面ごとに1回なので、同じ準備から行ける画面は同じ場面にまとめると速い。
  1つの画面だけ -k で選んでも、同じ場面の前の画面の steps/leave は実行される（状態は全部流しと同じになる）。
  足したら一度 `tools/run_tests.py visual -k <題名>` で基準画像を作り（自動で作られる）、test-out/visual/current/<名前>.png を見て
  目的の画面が写っているか確かめる。

■ 手順の部品（steps / leave に並べる）
  click(sel) / rclick(sel or (x,y)) / key(k, at=sel or (x,y), ctrl=, shift=) / tab(pane) / wait(秒) / js(式) / until(式)
  pane は 'nle'（右上: NLE⇄INFO）/ 'main'（下: NOTES⇄LIGHTING）/ 'pv'（左上: MEDIA→PREVIEW→REPLAY→MEDIA）。

■ 比較から除く所
  hide: 撮影の間だけ visibility:hidden にする（上に重なる操作部品は写る）。3Dビューの canvas のように中身が揺れる所。
  mask: 位置だけを比較から除く（写りはする）。時刻表示など、変わってよい小さな所。
  どちらも COMMON_* に共通分、Scene / Screen に個別分を書く。
"""

# テスト素材（tools/fixtures/<名前>.nlmf）。rich＝2難易度・ノーツ・ボム・壁・アーク・チェーン・ライト・BPM変化を含む。変えたら --accept で基準画像を作り直す
FIXTURE = 'rich'

SIZE = (1600, 980)          # 既定の画面の大きさ（Scene.size で場面ごとに変えられる）
MOUSE = (2, 978)            # 撮影時のマウス位置（どの操作部品にも乗らない左下の隅）

# 全画面で撮影の間だけ隠すもの
COMMON_HIDE = [
    '#cv',          # 下の3Dビュー（WebGL）。描画が毎回わずかに揺れる。上に重なるツールバー等は写る
    '#pv4host',     # 左上の PREVIEW の3D（WebGL）
    '#perf',        # 描画速度の表示
    '#errToast',    # 「音源を配置しました」等の通知（数秒で消える＝撮る時刻で写ったり写らなかったりする）
]
# 全画面で比較から除く所（写るが比較しない）
COMMON_MASK = [
    '#vmcol',            # 右端の音量メーター。ヘッドレスEdgeが目盛りの所に時々ページ外の丸いアイコンを描く（make_tutorial_shots.py 参照）
    (-20, 0, 20, 4000),  # そのアイコンは右端20pxにはみ出して描かれることもある（x が負＝右端から）
]
# 浮いている層（メニュー・パネル）。この中の部品と外の部品の重なりは「上に出している」とみなす。position:fixed の要素は自動で入る
COMMON_POPUPS = ['.mbMenu', '#ctxmenu', '.tbpanel', '.ctxsub', '#pie']
# 崩れ検出の対象にしない所
COMMON_IGNORE = ['.__visMark']


class Screen:
    def __init__(self, name, title, steps=(), leave=(), hide=(), mask=(), popups=(), ignore=(), mouse=None, settle=0.3):
        self.name, self.title = name, title
        self.steps, self.leave = list(steps), list(leave)
        self.hide, self.mask, self.popups, self.ignore = list(hide), list(mask), list(popups), list(ignore)
        self.mouse, self.settle = mouse, settle


class Scene:
    def __init__(self, title, fixture, screens, setup=(), size=None, hide=(), mask=()):
        self.title, self.fixture, self.screens = title, fixture, screens
        self.setup, self.size = list(setup), size or SIZE
        self.hide, self.mask = list(hide), list(mask)


# ---- 手順の部品 ----
def _center(ed, sel):
    r = ed.js(f"""(()=>{{const e=[...document.querySelectorAll({sel!r})].find(e=>e.checkVisibility());
        if(!e) return null; const r=e.getBoundingClientRect(); return {{x:r.left+r.width/2,y:r.top+r.height/2}}}})()""")
    if not r:
        raise AssertionError(f"準備の手順: 要素が見つからないか見えていません: {sel}")
    return r['x'], r['y']


def _pos(ed, at):
    return at if isinstance(at, (tuple, list)) else _center(ed, at)


def click(sel, wait_s=0.3):
    def f(ed):
        x, y = _pos(ed, sel)
        ed.click(x, y)
        ed.wait(wait_s)
    f.__name__ = f'click({sel})'
    return f


def rclick(at, wait_s=0.4):
    def f(ed):
        x, y = _pos(ed, at(ed) if callable(at) else at)
        ed.click(x, y, button='right')
        ed.wait(wait_s)
    f.__name__ = f'rclick({getattr(at, "__name__", at)})'
    return f


def key(k, at=None, wait_s=0.25, **mods):
    def f(ed):
        if at is not None:
            x, y = _pos(ed, at)
            ed.move(x, y)
            ed.wait(0.15)
        ed.key(k, **mods)
        ed.wait(wait_s)
    f.__name__ = f'key({k!r}' + (f', at={at}' if at is not None else '') + ''.join(f', {m}' for m, v in mods.items() if v) + ')'
    return f


_PANE = {'nle': '#nodeColBar', 'main': '#mainModeLabel', 'pv': '#pvModeLabel'}


def tab(pane, wait_s=1.0):
    """そのペインの上にマウスを置いて Tab（モード切替）"""
    def f(ed):
        x, y = _center(ed, _PANE[pane]) if pane != 'pv' else _pos(ed, '#pvpane')
        ed.move(x, y)
        ed.wait(0.2)
        ed.key('Tab')
        ed.wait(wait_s)
    f.__name__ = f'tab({pane})'
    return f


def wait(s):
    def f(ed):
        ed.wait(s)
    f.__name__ = f'wait({s})'
    return f


def js(expr, wait_s=0.2, name=None):
    def f(ed):
        ed.js(expr)
        ed.wait(wait_s)
    f.__name__ = name or f'js({" ".join(expr.split())[:70]})'
    return f


def until(expr, timeout=15, what=None):
    def f(ed):
        for _ in range(int(timeout / 0.25)):
            if ed.js(expr):
                ed.wait(0.2)
                return
            ed.wait(0.25)
        raise AssertionError(f"準備の手順: {what or expr} が {timeout} 秒以内に満たされません")
    f.__name__ = f'until({what or expr})'
    return f


def nle_clip_point(ed):
    """NLEのノーツのクリップ（拍1付近・クリップのあるレーン）の位置。レーンがノーツの表示窓の下に隠れていれば見えている所
    （既定の画面では素材 basic のクリップのある一番下の Notes 1 は上の数pxしか見えない）"""
    g = ed.js("window._dbgApp.nleScreen(1)")
    n = ed.js("window._dbgApp.nle()")
    tr = next((c['track'] for c in n['clips'] if c['lk'] == 'n'), len(g['notes']) - 1)
    top, (v0, v1) = g['notes'][tr], n['vp']['n']
    return g['x'], min(max(top + g['laneH'] / 2, max(top + 5, v0 + 2)), min(top + g['laneH'] - 5, v1 - 3))


def bulk_load_start_js():
    """rich_map の「曲データを読み込む」を始める式（終わりを待たない＝途中で確認が出る場面を撮るため）"""
    import importlib.util
    from pathlib import Path
    f = Path(__file__).resolve().parents[2] / "tools" / "fixtures" / "make_fixtures.py"
    spec = importlib.util.spec_from_file_location("nlm_make_fixtures", f)
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    js = mf.bulk_load_js("tools/fixtures/rich_map/", list(mf.rich_map_files()), "tools/fixtures/basic.wav")
    return f"window.__bulkP={js};true"


def start_bulk_load(ed):
    """「曲データを読み込む」を始める（終わりを待たない）"""
    ed.js(bulk_load_start_js())


AUDIO_ONLY_JS = """(async()=>{ const blob=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
  const file=new File([blob],'basic.wav',{type:'audio/wav'});
  await window._dbg.rt.loadSongFromItem({isMusic:true,name:'basic',songFh:{getFile:async()=>file},info:{_beatsPerMinute:120}},0);
  return true; })()"""


def _e2e_helpers():
    import sys
    from pathlib import Path
    lib = str(Path(__file__).resolve().parents[1] / "_lib")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import e2e_helpers
    return e2e_helpers


def media_lib_setup(ed):
    """MEDIA の記録したライブラリにテスト素材（tools/fixtures/media_lib）を出し、ネット・NLM推定の値（見本）と取得済みの全曲データ（見本の時点）も入れる。
    カバー2枚の読み込みまで待つ"""
    h = _e2e_helpers()
    h.media_lib_load(ed, extra=h.media_lib_sample_extra(), covers=2, details=h.SAMPLE_DETAILS)


def am_mock_installed(ed):
    """AutoModder のタブ: 「GitHub から取り込む」の応答を取り込み済み、確かめの応答を素材 rich の偽の結果にする（tests/_lib/automodder_helpers.py。通信・取り込みはしない）"""
    import automodder_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    automodder_helpers.am_spy(ed, {"install": automodder_helpers.AM_INSTALLED, "run": automodder_helpers.am_result()})


def plugin_update_mock(ed):
    """プラグインの更新の知らせ: メニューの「更新を確認…」の応答を偽物にする（本体は最新・難易度を測るに v0.2.0・AutoModder は未導入。
    tests/_lib/plugin_update_helpers.py。通信・取り込みはしない）"""
    import plugin_update_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    plugin_update_helpers.mock_manual_rating_newer(ed)


def replay_setup(ed):
    """REPLAY の窓: /__replay/* の応答を見本にし（tests/_lib/replay_helpers.py の rp_mock・一覧5件・場所は自動）、リプレイの窓は偽の窓（http://localhost の小さなページ）"""
    import replay_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    replay_helpers.rp_mock(ed)
    replay_helpers.rp_watch(ed)


def replay_marks_mock(ed):
    """REPLAY の点を重ねる: /__replay/events の応答を素材 rich の Expert に合わせた見本にする（tests/_lib/replay_helpers.py の RICH_EVENTS）"""
    import replay_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    replay_helpers.rp_mock(ed, events=replay_helpers.RICH_EVENTS)


def mock_song_details(ed):
    """全曲データの状態の応答を見本（2026-10-12 06:30 時点のデータ）に差し替える（環境設定の MEDIA タブの状態の表示を毎回同じにする）"""
    h = _e2e_helpers()
    h.media_lib_mock(ed, details=h.SAMPLE_DETAILS)


def lib_scroll_to_uploaded(ed):
    """詳細表示の表を横にスクロールして、アップロード日（全曲データに無い曲の「未照合 🔍」）の列を見せる"""
    ed.js("(t=>{ t.scrollLeft=t.querySelector('.ltH[data-col=uploaded]').offsetLeft-150; return 1; })(document.getElementById('libTable'))")
    ed.wait(0.3)


def lib_rate_start(ed):
    """★のまとめての計算を始める（応答は差し替え・window.__rateGo を立てるまで終わらない）: 1行目の右クリック→「絞り込んだ行の★を計算」"""
    h = _e2e_helpers()
    h.media_lib_mock(ed, rate="async b=>{ while(!window.__rateGo) await new Promise(r=>setTimeout(r,50)); return {ok:false,error:'run'}; }")
    r = ed.js("(()=>{ const e=[...document.querySelectorAll('#libTable .ltRow')].find(e=>e._i===0), r=e.getBoundingClientRect(), t=document.getElementById('libTable').getBoundingClientRect();"
              " return {x:t.left+60,y:r.top+r.height/2}; })()")
    ed.click(r['x'], r['y'], button='right')
    ed.wait(0.3)
    p = ed.js("(b=>{ if(!b) return null; const r=b.getBoundingClientRect(); return {x:r.left+r.width/2,y:r.top+r.height/2}; })"
              "([...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent.includes('絞り込んだ行の★を計算')))")
    if not p:
        raise AssertionError("準備の手順: 右クリックのメニューに「絞り込んだ行の★を計算」がありません")
    ed.click(p['x'], p['y'])
    ed.wait(0.3)


def lib_head_rclick(ed):
    """詳細表示の見出し（★の列）の位置（右クリックで列のメニュー）"""
    return _center(ed, '#libTable .ltH[data-col=stars]')


def edit_only_on(ed):
    """単独編集: NLE の Notes 2（ノーツの段1）の溝の2段目の帯のスイッチを押す（素材 rich の中身は Notes 3 にある）"""
    b = next(b for b in ed.js("window._dbgApp.nleScreen(0)")['eo'] if b['t'] == 1)
    ed.click(b['x'] + 14, b['y'] + b['h'] / 2)
    ed.wait(0.3)
    if ed.js("window._dbgApp.nle().editOnly") != 1:
        raise AssertionError("準備の手順: 単独編集のスイッチ（Notes 2）が入りません")


def edit_only_click_other(ed):
    """単独編集: 他のレーン（Notes 3）のノーツのうち手前のものをクリックして帯を出す"""
    os_ = [o for o in ed.js("window._dbgApp.objScreen()") if o['kind'] == 'note' and o['inView'] and o['tr'] == 0]
    if not os_:
        raise AssertionError("準備の手順: Notes 3 のノーツが3Dビューに見えていません")
    o = max(os_, key=lambda o: o['sy'])
    ed.move(o['sx'], o['sy'])
    ed.wait(0.15)
    ed.click(o['sx'], o['sy'])
    ed.wait(0.3)


def _link_clip_xy(ed, beat, track=0):
    g = ed.js(f"window._dbgApp.nleScreen({beat})")
    return g['x'], g['notes'][track] + g['laneH'] * 0.7


def link_dup(ed):
    """リンクしたクリップ: Hard のノーツのクリップ（拍0〜16）をコピーして拍20（同じレーン）へ貼り付け、2つを選ぶ"""
    ed.click(*_link_clip_xy(ed, 8)); ed.wait(0.2)
    ed.key('c', ctrl=True); ed.key('v', ctrl=True); ed.wait(0.2)
    x, y = _link_clip_xy(ed, 20)
    ed.move(x, y); ed.wait(0.3); ed.click(x, y); ed.wait(0.4)
    if len([c for c in ed.js("window._dbgApp.nle().clips") if c['lk'] == 'n']) != 2:
        raise AssertionError("準備の手順: クリップの貼り付けができません")
    ed.click(*_link_clip_xy(ed, 8)); ed.wait(0.1)
    ed.click(*_link_clip_xy(ed, 28), shift=True); ed.wait(0.2)


def link_press_k(ed):
    """NLE の上で K（リンクする）"""
    g = ed.js("window._dbgApp.nleScreen(0)")
    ed.move(g['left'] + g['gut'] + 4, g['marker'] - 4); ed.wait(0.15)
    ed.key('k'); ed.wait(0.4)


def link_trim_parent(ed):
    """親（拍0〜16）の右端を拍8へ縮める＝子（拍20〜36）の後ろ8拍が「親より長い空白」（斜線・拍28〜）になる"""
    x0, y = _link_clip_xy(ed, 16)
    x1, _ = _link_clip_xy(ed, 8)
    ed.drag(x0, y, x1, y); ed.wait(0.3)
    ed.click(*_link_clip_xy(ed, 30, 2)); ed.wait(0.2)   # 選択を外す（空いているレーン）


def link_click_kid(ed):
    """3D で子（拍20〜）のノーツをクリックして帯を出す（再生ヘッドを拍20へ）。
    撮影の間は3Dの描画を止めている（vis_page.js の freeze）＝ノーツの位置の行列が古いままでクリックが別の物に当たるので、その間だけ描画を戻す"""
    ed.js("(r=>{ if(r&&r.__visOrigRender&&!r.__visTmp){ r.__visTmp=r.render; r.render=r.__visOrigRender; } return 1; })(window._dbg.rt.renderer)")
    try:
        g = ed.js("window._dbgApp.nleScreen(20)")
        ed.click(g['x'], g['ruler'] + 6); ed.wait(0.8)
        os_ = [o for o in ed.js("window._dbgApp.objScreen()") if o['kind'] == 'note' and o['inView'] and 20 <= o['beat'] < 32]
        if not os_:
            raise AssertionError("準備の手順: 子のノーツが3Dビューに見えていません")
        o = max(os_, key=lambda o: o['sy'])
        ed.move(o['sx'], o['sy']); ed.wait(0.15)
        ed.click(o['sx'], o['sy']); ed.wait(0.3)
    finally:
        ed.js("(r=>{ if(r&&r.__visTmp){ r.render=r.__visTmp; delete r.__visTmp; } return 1; })(window._dbg.rt.renderer)")


def lib_scroll_to_stars(ed):
    """詳細表示の表を横にスクロールして、難易度・★・NJS の列を見せる（MEDIA は既定の幅では曲名とアーティストまでしか見えない。
    MEDIA を広げると NLE の上の帯が狭くなって崩れるので、広げずに表のほうを動かす）"""
    ed.js("(t=>{ t.scrollLeft=t.querySelector('.ltH[data-col=diff]').offsetLeft-60; return 1; })(document.getElementById('libTable'))")
    ed.wait(0.3)


# ---- 画面の一覧 ----
SCENES = [
    Scene('起動直後', None, [
        Screen('boot', '起動直後の画面（素材なし）'),
        Screen('boot_file_menu', 'ファイルメニュー（素材なし）', steps=[click('#mFileBtn')]),
    ]),
    Scene('通常画面', FIXTURE, [
        Screen('main', '素材を読み込んだ通常画面（MEDIA・NLE・NOTES）'),
        Screen('file_menu', 'ファイルメニュー', steps=[click('#mFileBtn')], leave=[click('#mFileBtn')]),
        Screen('map_menu', '譜面作りのメニュー（解析の結果が無い＝下の2つは灰色）', steps=[click('#mMapBtn')], leave=[click('#mMapBtn')]),
        Screen('check_menu', '確かめるのメニュー', steps=[click('#mCheckBtn')], leave=[click('#mCheckBtn')]),
        Screen('review_menu', '審査のメニュー', steps=[click('#mReviewBtn')], leave=[click('#mReviewBtn')]),
        Screen('prefs_menu', '環境設定のメニュー（「環境設定…」の1行）', steps=[click('#mbSettings')], leave=[click('#mbSettings')]),
        Screen('help_menu', 'ヘルプのメニュー', steps=[click('#mHelpBtn')], leave=[click('#mHelpBtn')]),
        Screen('about', '「NLM について」（ヘルプのメニュー。プラグインは未導入）',
               steps=[click('#mHelpBtn'), click('.mbMenu button[data-act=about]'),
                      until("[...document.querySelectorAll('#dirtyDlg[data-dlg=about] .abPlVer')].every(e=>e.textContent!=='…')", what='プラグインの版')],
               leave=[key('Escape'), until("!document.querySelector('#dirtyDlg[data-dlg=about]')", what='閉じる')]),
        Screen('diff_menu', '難易度のメニュー（選択中の難易度をもう一度クリック）',
               steps=[click('#diffBar .dfSeg.on')], leave=[key('Escape'), js("document.getElementById('ctxmenu').style.display='none'")]),
        Screen('snap_panel', 'スナップの一覧（ツールバー）', steps=[click('#tbSnapBtn')], leave=[click('#tbSnapBtn')]),
        Screen('dir_panel', 'ノーツの向きの一覧（ツールバー）', steps=[click('#tbModeNote')], leave=[click('#tbModeNote')]),
        Screen('env_panel', '環境（ステージ）の一覧', steps=[click('#sqEnvBtn')], leave=[click('#sqEnvBtn')]),
        Screen('vol_panel', '個別の音量（右のフェーダーの上のボタン）: マスター・ミュージック・ノーツ音・メトロノームの縦のスライダーと、書き出す曲の音量は変わらない旨', steps=[click('#volPanelBtn')], leave=[click('#volPanelBtn')]),
        Screen('color_panel', 'ノーツ色のカラーパレット', steps=[click('#tbColSw')], leave=[key('Escape'), js("document.getElementById('cpanel')?.remove()")]),
        Screen('clip_menu', 'NLEのクリップの右クリックメニュー', steps=[rclick(nle_clip_point)],
               leave=[js("document.getElementById('ctxmenu').style.display='none'")]),
    ]),
    Scene('LIGHTING', FIXTURE, [
        Screen('lighting', 'LIGHTING（下の3DビューでTab）', steps=[tab('main')]),
        Screen('auto_light_dialog', '自動ライティングの確認画面', steps=[click('#tbAutoLight'), until("!!document.getElementById('dirtyDlg')")]),
    ]),
    Scene('INFO', FIXTURE, [
        Screen('info', 'INFO（曲情報・難易度・カバー・試聴・書き出しノード）', steps=[tab('nle', 1.5)]),
    ]),
    Scene('PREVIEW', FIXTURE, [
        Screen('preview', 'PREVIEW（左上でTab）', steps=[tab('pv', 1.5)]),
    ]),
    Scene('REPLAY', FIXTURE, [
        Screen('replay_play', 'REPLAY: 再生（一番新しいリプレイを自動で開いた・要点・同期は緑・右上のズームの案内。窓は偽物）',
               steps=[tab('pv', 0.8), tab('pv', 0.8), until("window._dbgApp.replay().state==='linked'", what='リプレイの窓とつながる')]),
        Screen('replay_list', 'REPLAY: 一覧（新しい順・難易度・精度・ミス・札・版・灰色＝譜面の控えが無い・下の端にリプレイの場所）',
               steps=[click('#rpBack', 0.5), until("window._dbgApp.replay().view==='list'", what='一覧')]),
        Screen('replay_old', 'REPLAY: 以前の書き出しの版・途中でやめたプレイの知らせ',
               steps=[click('#rpList .rpRow[data-id=r2]', 0.5), until("window._dbgApp.replay().state==='linked'&&window._dbgApp.replay().stopEnd===6", what='やめたプレイ')]),
        Screen('replay_marks', 'REPLAY: 点を重ねる（NLE の拍番号の帯にミス✕赤・バッド◆橙・ボム●マゼンタ・壁▬灰色・合わない物は薄く・凡例＝BL のアプリの点数の色の6段と合わない数。3D の輪は #cv を隠すので写らない）',
               steps=[replay_marks_mock, click('#rpBack', 0.4), click('#rpList .rpRow[data-id=r1]', 0.5),
                      until("window._dbgApp.replay().state==='linked'&&window._dbgApp.rpMarks().marks.length===10&&window._dbgApp.replay().mkChips.length===10", what='点の印と凡例')]),
    ], setup=[replay_setup]),
    Scene('環境設定', FIXTURE, [
        Screen('settings_app', '環境設定: アプリケーション設定', steps=[click('#mbSettings'), click('.mbMenu button[data-act=settings]', 0.6)]),
        Screen('settings_app_view', '環境設定: アプリケーション設定（下へ送った所・直前ノーツ表示・床の拍の線・置いたら向きを反転）',
               steps=[js("document.getElementById('auxPrevShow').closest('.row').scrollIntoView({block:'start'}); document.querySelector('#settingsBox .setPanel[data-panel=app]').scrollTop-=8")],   # 行の境目に合わせる（途中だと端の行の文字が切れて崩れになる）
               leave=[js("document.querySelector('#settingsBox .setPanel[data-panel=app]').scrollTop=0")]),   # 一番上（操作モードの行）へ戻す
        Screen('settings_vol', '環境設定: 音量設定', steps=[click('#settingsBox .setTab[data-tab=vol]')]),
        Screen('settings_preview', '環境設定: Preview設定', steps=[click('#settingsBox .setTab[data-tab=preview]')]),
        Screen('settings_cam', '環境設定: カメラ設定', steps=[click('#settingsBox .setTab[data-tab=cam]')]),
        Screen('settings_keys', '環境設定: ショートカット編集', steps=[click('#settingsBox .setTab[data-tab=keys]')]),
        Screen('settings_media', '環境設定: MEDIA（全曲データ・★の計算の同時の数・ゲームのプレイ記録）',
               steps=[mock_song_details, click('#settingsBox .setTab[data-tab=media]', 0.6),
                      until("window._dbgApp.libOnline().prefs.netState.includes('時点')", what='全曲データの状態')],
               mask=['#libPlayPath']),   # プレイ記録の既定の場所＝テストの一時のデータフォルダ（毎回違う）
        Screen('settings_langpack', '環境設定: 言語パックの窓（［言語パック…］・同梱の日本語と English の一覧・インストール・フォルダ・ひな形のボタン）',
               steps=[click('#settingsBox .setTab[data-tab=app]'), click('#langPackBtn', 0.5),
                      until("!!(window._dbgApp.lang().dlg||{}).list", what='言語パックの一覧')],
               leave=[key('Escape'), until("!document.querySelector('#dirtyDlg[data-dlg=langpack]')", what='閉じる')],
               mask=['#dirtyDlg .lpN']),   # 訳した数／全部（訳のキーを足すたびに変わる）
    ]),
    Scene('譜面チェック', FIXTURE, [
        Screen('mapcheck', '譜面チェックのパネル（BS Map Check）',
               steps=[click('#mCheckBtn'), click('.mbMenu button[data-act=mapcheck]'), until("!!document.querySelector('#mcPanel .mcSum')")]),
        Screen('mapcheck_bl', '譜面チェックのパネル（NLM版 BL評価リスト）', steps=[click('#mcPanel .mcTab[data-tab=bl]', 1.0)]),
        Screen('mapcheck_bl_stars', 'BL評価リスト: R5.A の★/Tech の欄（プラグイン未導入・取り込みの説明）',
               steps=[until("!!document.querySelector('#mcPanel .blRtOpen')"),
                      js("(()=>{document.querySelector('#mcPanel .blStarsBox').scrollIntoView({block:'center'});return 1})()", 0.3, name='R5.A の欄までスクロール'),
                      click('#mcPanel .blRtOpen'),
                      js("(()=>{document.querySelector('#mcPanel .blStarsBox').scrollIntoView({block:'center'});return 1})()", 0.3, name='説明が見える位置へ')]),
        Screen('mapcheck_am', 'AutoModder のタブ（プラグイン未導入・断り書き・取り込みの説明）',
               steps=[click('#mcPanel .mcTab[data-tab=am]', 0.6), until("!!document.querySelector('#mcPanel .amOpen')", what='取り込みのボタン'),
                      click('#mcPanel .amOpen')]),
        Screen('mapcheck_am_result', 'AutoModder のタブ（取り込んだ後の結果: 曲の情報・ノーツ20個未満の Hard・Expert の項目と拍。応答は偽物）',
               steps=[am_mock_installed, click('#mcPanel .amInstall'), until("!!document.querySelector('#mcPanel .amMeta')", what='AutoModder の結果')],
               leave=[click('#mcPanel .mcTab[data-tab=mc]')]),   # 開いているタブは覚えるので BS Map Check へ戻す
    ]),
    Scene('曲データの読込', None, [
        Screen('tempo_import_dialog', '曲データを読み込む: BPM変化の取り込みの確認（音源が既にある時）',
               steps=[js(AUDIO_ONLY_JS, 0.5, name='音源だけを読む(AUDIO_ONLY_JS)'), start_bulk_load, until("!!document.getElementById('dirtyDlg')")]),
    ]),
    Scene('MEDIAライブラリ', None, [
        Screen('media_lib_grid', 'MEDIA: 記録したライブラリ（グリッド・件数）'),
        Screen('media_lib_detail', 'MEDIA: 詳細表示（1行＝1難易度・★の BL／NLM推定。表を横にスクロール）',
               steps=[click('#libViewSeg button[data-view=detail]', 0.5), lib_scroll_to_stars]),
        Screen('media_lib_cols', 'MEDIA: 詳細表示の列のメニュー（見出しの右クリック）', steps=[rclick(lib_head_rclick)],
               leave=[key('Escape'), js("document.getElementById('libColMenu')?.remove();true")]),
        Screen('media_lib_net', 'MEDIA: 全曲データに無い曲の「未照合 🔍」・全曲データの出どころ（左下）', steps=[lib_scroll_to_uploaded]),
        Screen('media_lib_look', 'MEDIA: 🔍 の確認（BeatSaver へ送る前）',
               steps=[click('#libTable .ltLook', 0.4), until("!!document.getElementById('dirtyDlg')", what='🔍 の確認')],
               leave=[click('#dirtyDlg button:not(.pri)')]),
        Screen('media_lib_rate', 'MEDIA: ★のまとめての計算の途中（「★を計算中」の帯と［中止］・行の「計算中…」）',
               steps=[lib_scroll_to_stars, lib_rate_start, until("!!window._dbgApp.libOnline().rate.bar", what='★の計算中の帯')],
               leave=[js("window.__rateGo=true;true"), until("!window._dbgApp.libOnline().rate.running", what='★の計算の終わり')]),
        Screen('media_lib_filter', 'MEDIA: 絞り込みのパネル（★5以上・Standard）',
               steps=[click('#libFiltBtn', 0.4),
                      js("(i=>{ i.value='5'; i.dispatchEvent(new Event('input')); return 1; })(document.querySelector('#libFiltPanel .lfRow[data-k=stars] .lfLo'))", 0.4,
                         name='★の下限に5')]),
        Screen('media_lib_font', 'MEDIA: 詳細表示の文字を大きく（大きさのスライダー＝16px）・フィルターの条件の数の丸（★5以上＝1）',
               steps=[click('#libFiltPanel .lfClose', 0.2),
                      js("(s=>{ s.value=16; s.dispatchEvent(new Event('input')); return 1; })(document.getElementById('libSize'))", 0.4, name='文字の大きさを16px'),
                      lib_scroll_to_stars]),
    ], setup=[media_lib_setup]),
    Scene('単独編集', FIXTURE, [
        Screen('edit_only', '単独編集: Notes 2 をオン（溝の2段目の帯＝オンは深緑・オフは灰色・レーンのうっすらした色・3Dの左下の「✎ 単独編集: Notes 2」）',
               steps=[edit_only_on]),
        Screen('edit_only_band', '単独編集: 他のレーンのノーツをクリックした時の帯（3Dの上・ツールバーの下）',
               steps=[edit_only_click_other, until("document.getElementById('eoBand').classList.contains('on')", what='単独編集の帯')],
               popups=['#eoBand']),   # 帯は3Dの上に浮かぶ層（早見表の上に重なってよい・少しで消える）
    ]),
    Scene('リンクしたクリップ', FIXTURE, [
        Screen('link_parent_dialog', 'リンク: 2つを選んで K → 親を選ぶ画面（名前・拍・曲の時刻・レーン・難易度・ノーツ数・消えるノーツの数）',
               steps=[link_dup, link_press_k, until("!!document.querySelector('#dirtyDlg[data-lk=parent-link]')", what='親を選ぶ画面')],
               leave=[click('#dirtyDlg .ddBtns button.pri', 0.5), until("window._dbgApp.nle().clips.filter(c=>c.link).length===2", what='リンク')]),
        Screen('link_nle', 'リンク: NLE の 🔗 と数・子の点線の枠・親より長い所の斜線（親の右端を縮めた。NLE の早見表はたたむ＝子が隠れないように）',
               steps=[link_trim_parent, click('#nodeKeys .mkFold')]),
        Screen('link_band', 'リンク: 3Dで子のノーツをクリックした時の帯（［親へジャンプ］［リンクを解除］［そのまま］）',
               steps=[link_click_kid, until("(e=>!!e&&e.classList.contains('on'))(document.getElementById('lkBand'))", what='子の帯')],
               popups=['#lkBand']),   # 帯は3Dの上に浮かぶ層（少しで消える）
        Screen('link_copy_dialog', 'リンク: 難易度間コピーの確認の画面（上書きの注意・「親の難易度に繋ぐ」・繋いだ時の注意）',
               steps=[js("(e=>{ if(e) e.classList.remove('on'); return true; })(document.getElementById('lkBand'))", 0.1, name='帯を消す'),
                      click('#diffBar .dfSeg.on'), click("#ctxmenu button:nth-child(1)", 0.4),
                      js("(b=>{ b.dispatchEvent(new MouseEvent('click',{bubbles:true})); return 1; })([...document.querySelectorAll('#ctxmenu .ctxsub button')].find(b=>b.textContent.includes('Expert')))", 0.4, name='→ Expert'),
                      until("!!document.querySelector('#dirtyDlg[data-lk=copy]')", what='コピーの確認の画面')]),
    ]),
    Scene('難易度を測る', FIXTURE, [
        Screen('rating', '難易度を測るのパネル（プラグイン未導入）',
               steps=[click('#mCheckBtn'), click('.mbMenu button[data-act=rating]'),
                      until("!!document.querySelector('#rtPanel .rtTable, #rtPanel .rtIntro, #rtPanel .rtErr')")]),
        Screen('plugin_update', 'プラグインの更新の知らせ（メニューの「更新を確認…」・難易度を測るに v0.2.0。応答は偽物）',
               steps=[plugin_update_mock, click('#mHelpBtn'), click('.mbMenu button[data-act=update]'),
                      until("!!document.querySelector('#updDlg .udNotes li')", what='プラグインの更新の知らせ')],
               leave=[click('#updDlg .udBtns button:not(.pri)'), until("!document.getElementById('updDlgBg')", what='知らせを閉じる'),
                      js("(()=>{if(window.__puOrig){window.fetch=window.__puOrig;delete window.__puOrig;} return 1})()", 0.2, name='偽物を外す')]),
    ]),
]


# ---- 曲の解析（2026-10-19・js/analysis/song-analysis.js）: 応答は偽物（tests/_lib/analysis_helpers.py）。帯はスペクトログラムの箱の上の段 ----
def _ana():
    import analysis_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    return analysis_helpers


def analysis_mock_hold(ed):
    """解析の応答を偽物にする。テンポの進み具合は 40% の所で止める（window.__ana.go.t で続き）"""
    A = _ana()
    A.ana_mock(ed, status_t1=[{"ok": True, "state": "running", "stage": "tempo", "progress": 0.4},
                              {"waitFor": "t", "then": A.status_seq("tempo", A.TEMPO)[-1]}])


def analysis_band_rclick(ed):
    """帯のセクション S2（拍10）の位置（右クリックでメニュー）"""
    g = ed.js("window._dbgApp.anaScreen(10)")
    return g['x'], g['sec']


def analysis_open_clips(ed):
    """帯のセクションの右クリック→「クリップを作る…」"""
    _ana().open_clips(ed, via='band')


SCENES.append(Scene('曲の解析', FIXTURE, [
    Screen('analysis_running', '曲の解析: 解析中（帯に進み具合と［やめる］・スペクトログラムは帯の下へ詰める）',
           steps=[analysis_mock_hold, click('#anaStartBtn'),
                  until("window._dbgApp.analysis().msg.includes('40%')", what='解析中の帯')]),
    Screen('analysis_tempo', '曲の解析: テンポの推定の画面（提案・今の設定・無音追加の内わけ・段差・揺れ・裏拍と候補B・注意書き・2倍/半分・2番目の候補）',
           steps=[js("window.__ana.go.t=true;true", name='テンポの続き'), until("!!document.querySelector('#dirtyDlg.anaTempo')", what='テンポの画面')]),
    Screen('analysis_tempo_lead', '曲の解析: テンポの推定の画面の無音追加の内わけで「さらに無音を足す」を付けた所（自分で決める 5 秒・候補B・合計・譜面とずれる知らせ）',
           steps=[click('#anaLeadOn'), js("(e=>{e.focus();e.value='5';e.dispatchEvent(new Event('input'));e.blur();return true})(document.getElementById('anaLeadOwn'))", name='自分で決める 5 秒'),
                  until("document.querySelector('#dirtyDlg .atSum').textContent.includes('5422 ms')", what='足した後の値')]),
    Screen('analysis_band', '曲の解析: 解析の帯（上＝セクション「名前＋番号」・★＝サビの候補／下＝細かい区切り）',
           steps=[click('#dirtyDlg.anaTempo button[data-v=none]'),
                  # 解析の結果が入ったので未保存＝ランプが点くのは次の 4 秒ごとの判定。点くまで待つ（撮る時刻で写ったり写らなかったりした）
                  until("(a=>a.shown&&!a.running&&a.msg==='')(window._dbgApp.analysis())&&window._dbgApp.dirty().lamp", what='解析の帯・未保存のランプ')]),
    Screen('analysis_menu', '曲の解析: 帯の右クリックのメニュー（名前の付け直し・クリップを作る・マーカーへ書き出す・テンポの推定結果・解析し直す・結果を消す）',
           steps=[rclick(analysis_band_rclick)], leave=[js("document.getElementById('ctxmenu').style.display='none'")]),
    Screen('analysis_stale', '曲の解析: 目盛りが変わった時の知らせ（BPM を変えた・帯は薄く）',
           steps=[click('#bpmField .bfA[data-k=up]'), until("window._dbgApp.analysis().stale", what='目盛りが変わった知らせ')]),
    # 解析からクリップを作る（2026-10-19・js/analysis/ana-clips.js）: 目盛りを戻してから
    Screen('analysis_clips_dialog', '曲の解析: 解析からクリップを作る画面（単位＝両方・単独編集にするレーン・作る難易度に Expert・自動リンク・親の編集の注意・まとめ）',
           steps=[click('#bpmField .bfA[data-k=dn]'), until("!window._dbgApp.analysis().stale", what='目盛りを戻す'),
                  analysis_open_clips, until("!!document.querySelector('#dirtyDlg[data-ana=clips]')", what='クリップを作る画面'),
                  click('#dirtyDlg input[name=acUnit][value=both]', 0.2), click("#dirtyDlg .acDiffChk[data-dk='expertstandard.dat']", 0.2)]),
    Screen('analysis_clips_nle', '曲の解析: 作った後の NLE（一番上の2本＝セクション・細かい区切りのクリップ・🔗の数・Notes 5 の単独編集のスイッチ。NLE の早見表はたたむ）',
           steps=[click('#dirtyDlg .ddBtns button.pri', 0.6), until("window._dbgApp.nle().editOnly===0", what='作った'), click('#nodeKeys .mkFold')]),
]))


def analysis_ask_load(ed):
    """曲を取り込んだ時の「曲を解析しますか？」を出す: テストの環境は既定で聞かない（cdp.Editor.TEST_SETTINGS）ので聞く設定にして、別の名前の曲を MEDIA の経路で取り込む"""
    A = _ana()
    A.ask_on(ed)
    A.load_song_media(ed, 'song2.wav')


def analysis_guide_run(ed):
    """解析が終わった時の「次にやること」の案内を出す: テストの環境は既定で出さない（cdp.Editor.TEST_SETTINGS）ので出す設定にして、偽の応答で解析する
    （テンポの確認の画面が出たら「適用しない」）"""
    A = _ana()
    A.guide_on(ed)
    A.ana_mock(ed, tempo=A.TEMPO_SAME)
    A.start_from_menu(ed)
    for _ in range(80):
        if ed.js("!!document.querySelector('#dirtyDlg.anaTempo')"):
            A.dialog_choose(ed, 'none')
        if ed.js("!!document.querySelector('#dirtyDlg[data-ana=guide]')"):
            return
        ed.wait(0.25)
    raise AssertionError("準備の手順: 解析が終わった時の案内が出ません")


# 解析が終わった時の「次にやること」の案内と、溝の［🧩 クリップを作る］（2026-10-20）
SCENES.append(Scene('曲の解析の案内', FIXTURE, [
    Screen('analysis_guide', '曲の解析: 解析が終わった時の「次にやること」の案内（確かめ方の3つの手順・ボタンの場所の画像（赤枠）・次から出さない・［わかった］）',
           steps=[analysis_guide_run, until("(i=>!i||i.complete)(document.querySelector('#dirtyDlg[data-ana=guide] img'))", what='案内の画像')]),
    Screen('analysis_band_clips_btn', '曲の解析: 帯の溝の［🧩 クリップを作る］（案内を閉じた後・光り終わってから。帯の溝だけが下へ延び、スペクトログラムは詰めない）',
           steps=[click('#dirtyDlg[data-ana=guide] .ddBtns button.pri', 0.3), until("!window._dbgApp.analysis().clipsBtn.glow", what='光り終わる')]),
    # 2026-10-20: 一度クリップを作った後は彩度を落とした暗い紫（もう一度押せる）
    Screen('analysis_band_clips_btn_made', '曲の解析: クリップを作った後の溝の［🧩 クリップを作る］（彩度を落とした暗い紫・枠と文字は残す。一番上に作ったレーン）',
           steps=[click('#anaClipsBtn', 0.4), until("!!document.querySelector('#dirtyDlg[data-ana=clips] .ddBtns button')", what='クリップを作る画面'),
                  click('#dirtyDlg .ddBtns button.pri', 0.6), until("window._dbgApp.analysis().clipsBtn.made", what='作った後の印')]),
]))


# 曲を取り込んだ時の「曲を解析しますか？」（2026-10-20）。溝の［🎼 曲を解析］（紫の塗り）は 'main' 等の画面にも写る
SCENES.append(Scene('曲の解析の確認', FIXTURE, [
    Screen('analysis_ask', '曲の解析: 曲を取り込んだ時の「曲を解析しますか？」（解析すると何ができるか・後で解析する入口・次から聞かない・［解析する］［今はしない］）',
           steps=[analysis_ask_load, until("!!document.querySelector('#dirtyDlg[data-ana=ask]')", what='曲を解析しますか')]),
]))


def heavy_load_start(ed):
    """合成の重い譜面（ライト合計15万・2難易度・ライトボックス・Standard 以外のモード・プレビューに無い環境 Weave）の「曲データを読み込む」を始める。
    難易度の .dat を読む所で止める（window.__gateOpen() で続く）＝読み込み中の画面を撮るため（2026-10-27）"""
    h = _e2e_helpers()
    ed.js(h.synth_load_js(lights=150000, diffs=("Hard", "Expert"), env="WeaveEnvironment", modes=[("OneSaber", ["Expert"])], boxes=3, gate=True))


# 曲データを読み込む: 読み込み中の画面と、ライトがとても多い時の警告（2026-10-27）。警告の画面ではトップバーの環境に
# 「プレビューに無い環境」の印（⚠・Weave）も写る
SCENES.append(Scene('曲データの読込（重い譜面）', None, [
    Screen('bulk_busy_dialog', '曲データを読み込む: 読み込み中の画面（題名・今していること「譜面を読み込み中… Hard（1/2）」・進み具合のバー）',
           steps=[heavy_load_start, until("(b=>!!b&&b.classList.contains('on'))(document.getElementById('busyDlgBg'))", what='読み込み中の画面'),
                  wait(0.3)],
           leave=[js("window.__gateOpen()", 0.2, name='読み込みを続ける')]),
    Screen('light_heavy_dialog', 'ライトがとても多い時の警告（ライトが合計 150,000 個・未保存の確認のため一瞬止まる・［OK］）。トップバーの環境は Weave＋プレビューに無い印',
           steps=[until("window.__bulkDone&&!!document.querySelector('#dirtyDlg[data-dlg=lightHeavy]')", timeout=60, what='警告')]),
]))


# ---- 審査の指摘（2026-10-27・js/review/review-panel.js）: 見本の文は作り物（tests/_lib/review_helpers.py） ----
def _rvh():
    import review_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    return review_helpers


def review_import_open(ed):
    """読み込みの確認の画面（.txt＝Mod.txt・貼り付けた文＝見出しの無い指摘）を出し、読み方の注意を開く"""
    h = _rvh()
    h.rv_open_import(ed, [("Mod.txt", h.SAMPLE), (None, h.NO_HEAD)])
    ed.js("(()=>{ const d=document.querySelector('#dirtyDlg .rvWarns'); if(d) d.open=true; return 1; })()")


def review_import_ok_and_jump(ed):
    """［読み込む］→ 一覧の「first note」の行をクリック（Expert の拍4へ移動・その行に返事の欄）"""
    h = _rvh()
    ed.js("document.querySelector('#dirtyDlg[data-rv=rvImport] .ddBtns button.pri').click(); true")
    h.wait_until(ed, "window._dbgApp.review().open", label="一覧")
    h.rv_click_row(ed, "first note")
    h.wait_until(ed, "Math.abs(window._dbgApp.state().cur-4)<1e-6", label="拍4へ")


def review_export_check(ed):
    """一覧の［書き出す…］→「NLM の確かめの結果」"""
    h = _rvh()
    ed.js("document.querySelector('#rvPanel .rvExport').click(); true")
    h.wait_until(ed, "!!document.querySelector('#dirtyDlg[data-rv=rvExportDlg]')", label="書き出しの画面")
    ed.js("(()=>{ const i=document.querySelector('#dirtyDlg input[name=rvXKind][value=check]'); i.checked=true; i.dispatchEvent(new Event('change',{bubbles:true})); return 1; })()")
    h.wait_until(ed, "document.querySelector('#dirtyDlg .rvXPre').value.length>0", timeout=30, label="確かめの結果")


SCENES.append(Scene('審査の指摘', FIXTURE, [
    Screen('review_import', '審査の指摘: 読み込みの確認（ファイルごとの数・読み方の注意・見出しの無い指摘の難易度を選ぶ・読み込む数）',
           steps=[review_import_open]),
    Screen('review_panel', '審査の指摘: 一覧（難易度ごと・済みの印・拍・文・続きの行・選んだ行に返事の欄・飛んだ知らせ）と NLE の数字の帯の印（黄色の▼・範囲は帯・選んだ指摘は点線）',
           steps=[review_import_ok_and_jump]),
    Screen('review_export', '審査の指摘: 書き出しの画面（NLM の確かめの結果・英語・前書きに数を入れない・見本の欄・コピー／出力フォルダへ保存）',
           steps=[review_export_check], leave=[click('#dirtyDlg .ddBtns button[data-v=cancel]')]),
    Screen('review_paste', '審査の指摘: 貼り付けて読む画面（Discord の本文を貼る欄）',
           steps=[click('#rvPanel .rvPaste', 0.4)], leave=[click('#dirtyDlg .ddBtns button[data-v=cancel]')]),
    Screen('review_clear', '審査の指摘: 「指摘を消す」の確認（件数・Ctrl+Z で戻せる）',
           steps=[click('#rvPanel .rvClear', 0.4), until("!!document.querySelector('#dirtyDlg[data-rv=rvClearDlg]')", what='消すの確認')],
           leave=[click('#dirtyDlg .ddBtns button[data-v=cancel]')]),
]))


# ---- 未保存の時の3択・カバー画像の補正（2026-10-30。どちらも状態を変えるので、他の画面に写らないよう場面を分ける） ----
def _info_helpers():
    """tests/e2e_info の部品（画像を選ぶ偽物のファイル選択）。visual のプロセスでは読み込み先に無いので足す"""
    import sys
    from pathlib import Path
    for d in ("_lib", "e2e_info"):
        p = str(Path(__file__).resolve().parents[1] / d)
        if p not in sys.path:
            sys.path.insert(0, p)
    import info_helpers
    return info_helpers


def cover_pick_wide(ed):
    """INFO のカバー画像ノード（c1）で、横長の 400×300 の PNG を選ぶ（ファイル選択は偽物・tests/e2e_info/test_cover_fit.py と同じ）"""
    h = _info_helpers()
    h.install_pickers(ed)
    h.set_pick_image(ed, 400, 300, "image/png", "art.png")
    h.click_sel(ed, '#infoWorld .iGrp[data-node=c1] .nPick', 'カバーの「画像を選択」')
    h.wait_until(ed, "window._dbgApp.infoGraph().nodes.c1.data.name==='art.png'", label='カバーの名前')


SCENES.append(Scene('未保存の確認', FIXTURE, [
    Screen('dirty_dialog', '未保存の時の3択（NLE でマーカーを足して未保存 → ファイル→新規。保存して続行／保存せずに続行／キャンセル）',
           steps=[key('e', at='#ndcv', ctrl=True), until("window._dbgApp.dirty().lamp===true", what='未保存のランプ'),
                  click('#mFileBtn'), click('.mbMenu button[data-act=new]'), until("!!document.getElementById('dirtyDlg')", what='3択')],
           leave=[key('Escape')]),
]))


def bak_mock(ed):
    """控えの一覧・合計を決まった中身にする（日時・大きさが毎回同じ）"""
    import backup_helpers   # tests/_lib（nlmtest が読み込み先に足している）
    backup_helpers.bak_mock(ed)


def bak_recover(ed):
    import backup_helpers
    backup_helpers.bak_recover(ed)


def place_dialog(ed):
    import backup_helpers
    backup_helpers.place_dialog(ed)


# 控えの行が見える所へ（行の境目に合わせる＝途中だと端の行の文字が切れて崩れになる）
bak_row = js("document.getElementById('anaAskOn').closest('.row').scrollIntoView({block:'start'}); document.querySelector('#settingsBox .setPanel[data-panel=app]').scrollTop-=8")


SCENES.append(Scene('プロジェクトの控え', FIXTURE, [
    Screen('backup_open', '「バックアップから開く…」（ファイルのメニュー。プロジェクトごとの一覧・日時・種類・曲名・大きさ）',
           steps=[bak_mock, click('#mFileBtn'), click('.mbMenu button[data-act=openbackup]'), until("!!document.querySelector('.bkList tr.on')", what='控えの一覧')],
           leave=[key('Escape')]),
    Screen('backup_recover', '落ちた後の「バックアップから戻しますか」（起動の直後に出る・日時とプロジェクトと曲名・戻さなくても消えない旨）',
           steps=[bak_recover, until("!!document.querySelector('#dirtyDlg[data-dlg=bakRecover]')", what='控えの問い合わせ')], leave=[key('Escape')]),
    Screen('save_place', '置き場所の注意: 保存先が書き出した譜面のフォルダの中（別の場所に保存／このまま保存）',
           steps=[place_dialog, until("!!document.querySelector('#dirtyDlg[data-dlg=savePlace]')", what='置き場所の注意')], leave=[key('Escape')]),
    Screen('settings_backup_off', '環境設定: プロジェクトの控えで、自動の控えをオフにした時（戻せるのは最後に保存した所まで、の注意）',
           steps=[bak_mock, click('#mbSettings'), click('.mbMenu button[data-act=settings]', 0.6), bak_row,
                  js("(e=>{e.value='0';e.dispatchEvent(new Event('change'));})(document.getElementById('bakAuto'))"),
                  until("document.getElementById('bakTotal').textContent.includes('128')", what='今の合計')],
           leave=[js("(e=>{e.value='2';e.dispatchEvent(new Event('change'));localStorage.removeItem('bsnm_bakAuto');})(document.getElementById('bakAuto'))"), click('#settingsClose')]),
    Screen('settings_backup', '環境設定: プロジェクトの控え（自動の控えの間隔・残す期間・今の合計・フォルダを開く）',
           steps=[bak_mock, click('#mbSettings'), click('.mbMenu button[data-act=settings]', 0.6), bak_row,
                  until("document.getElementById('bakTotal').textContent.includes('128')", what='今の合計')]),
]))
def cm_mode(ed):
    import cm_helpers
    cm_helpers.set_mode(ed, 'cm')


def cm_ask(first):
    def f(ed):
        import cm_helpers
        cm_helpers.op_ask(ed, first)
    return f


# 操作のモード（ChroMapper モード・2026-12-17）。既定の NLM オリジナルモードの画面は、ほかの場面が撮っている
SCENES.append(Scene('ChroMapper モード', FIXTURE, [
    Screen('op_ask', '起動の時の「どちらで操作しますか」（前からの人: 「入れました」・今までと同じ操作です）', steps=[cm_ask(False)], leave=[key('Escape')]),
    Screen('op_ask_first', '起動の時の「どちらで操作しますか」（初めての人）', steps=[cm_ask(True)], leave=[key('Escape')]),
    Screen('cm_notes', 'ChroMapper モードの早見表（標準操作・NOTES）。分割は 1/1', steps=[cm_mode]),
    Screen('cm_del_tool', '消す道具の印（5）', steps=[key('5', at=(1100, 900))], leave=[key('5', at=(1100, 900))]),
    Screen('cm_go_beat', '拍の数字を入れて移動（G）', steps=[key('g', at=(1100, 900)), until("!!document.querySelector('#dirtyDlg[data-dlg=goBeat]')", what='拍の入力')], leave=[key('Escape')]),
    Screen('cm_lighting', 'ChroMapper モードの早見表（LIGHTING）', steps=[tab('main')], leave=[tab('main')]),
    Screen('cm_settings_app', '環境設定の「操作モード」の行（ChroMapper モードを選んでいる）', steps=[click('#mbSettings'), click('.mbMenu button[data-act=settings]', 0.6)]),
    Screen('cm_settings_keys', '環境設定: ショートカット編集（ChroMapper モードの割り当て・2 つ目のキー「…でも」）', steps=[click('#settingsBox .setTab[data-tab=keys]')]),
    Screen('cm_settings_keys2', '環境設定: ショートカット編集（下へ送った所・3D ビューと NOTES の区分）',
           steps=[js("document.querySelector('#keyEditBody kbd[data-act=mirrorTime]').scrollIntoView({block:'center'})")]),
]))
SCENES.append(Scene('カバー画像の補正', FIXTURE, [
    Screen('cover_fit_dialog', 'カバー画像の補正の確認（400×300 の横長の画像 → 譜面チェックの「🖼 カバー画像を補正…」。中央を切り抜く・見本）',
           steps=[tab('nle', 1.5), cover_pick_wide, click('#iMapCheck'), until("!!document.querySelector('#mcPanel .mcSum')", what='譜面チェックの結果'),
                  click('#mcPanel .mcFix[data-fix=cover]'), until("!!document.getElementById('dirtyDlg')", what='補正の確認')],
           leave=[key('Escape')]),
]))


def asset_setup(ed):
    """MEDIA のアセットに見本（tests/_lib/asset_helpers.py・9個）を出し、カタログの「アセット」を選ぶ"""
    import asset_helpers as A
    A.asset_load(ed, A.asset_samples())
    ed.js("document.querySelectorAll('#libList .libCat')[1].click();true")
    ed.wait(0.4)


def asset_drop_ghost(ed):
    """アセットを、埋まっているレーン（Notes 3 の拍4）の上へ持っていく＝一番上に新しいレーンを足して入る"""
    import asset_helpers as A
    A.asset_hold(ed, '交互の縦振り', 4, 'n', 0)


def asset_drop_release(ed):
    import asset_helpers as A
    A.asset_release(ed)


def asset_none(ed):
    import asset_helpers as A
    A.asset_load(ed, [])


SCENES.append(Scene('アセット', FIXTURE, [
    Screen('asset_grid', 'アセット: 一覧（小さな絵・名前は2行まで・個数と長さ・ノーツは紫／ライトは黄色の枠）'),
    Screen('asset_drop', 'アセット: NLE へ持っていった時の置く前の絵（埋まっているレーンの上＝「＋ 新しいレーン」）', steps=[asset_drop_ghost], leave=[asset_drop_release]),
    Screen('asset_menu', 'アセット: カタログの右クリック（フォルダを開く・読み直す）', steps=[rclick('#libList .libCat:nth-child(2)')], leave=[click('#libHeadGap', 0.2)]),
    Screen('asset_delete', 'アセット: 削除の確認（既定は［キャンセル］）', steps=[rclick('#libGrid .libItem.clip'), click('#ctxmenu button:last-child', 0.4), until("!!document.getElementById('dirtyDlg')", what='削除の確認')],
           leave=[key('Escape')]),
    Screen('asset_detail', 'アセット: 詳細表示（小さな絵・種類・個数・長さ）', steps=[click('#libViewSeg button[data-view=detail]', 0.5)]),
    Screen('asset_hidden', 'アセット: フィルターの条件で隠れている時の案内と［条件を解除する］（★5以上）',
           steps=[click('#libViewSeg button[data-view=grid]', 0.3), click('#libFiltBtn', 0.4),
                  js("(i=>{ i.value='5'; i.dispatchEvent(new Event('input')); return 1; })(document.querySelector('#libFiltPanel .lfRow[data-k=stars] .lfLo'))", 0.4, name='★の下限に5'),
                  click('#libFiltPanel .lfClose', 0.3), until("window._dbgApp.assets().empty.includes('隠れています')", what='隠れている時の案内')],
           leave=[click('#libEmpty .leBtn', 0.3)]),
    Screen('asset_empty', 'アセット: 1つも無い時の案内（入れ方・使い方・もらった物の入れ方）', steps=[asset_none, until("window._dbgApp.assets().empty.includes('まだありません')", what='0個の案内')]),
], setup=[asset_setup]))
