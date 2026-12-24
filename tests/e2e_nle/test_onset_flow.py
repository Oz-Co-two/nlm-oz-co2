"""曲の取り込みから打点の解析までの流れ（2026-12-13・利用者と決めた形・docs/開発メモ/打点.md「曲の取り込みから打点の解析までの流れ」）。
1＝「打点も解析する」の既定（キーが無い＝曲をパートに分ける部品が使えればオン・自分で選んだ値が勝つ・部品を入れたら既定が変わる・環境設定の行）・
3＝打点のデータが無い打点モードの中身（説明と大きなボタン: 部品がある＝［打点を解析］・無い＝［部品を入れる］・入れている途中・曲が無い・解析中）・
4＝打点が届いた時の帯の上の知らせ［打点モードを開く］・部品を入れ終わった時の「今の曲の打点の解析を始めますか？」。
2（「曲を解析しますか？」のチェック）は tests/e2e_nle/test_analysis_ask.py。部品の状態（/__separator/*）・解析の応答は偽物（sepui_helpers・analysis_helpers）。
テストの環境は「打点も解析する」を '0' に決めてある（tools/cdp.py の Editor.TEST_SETTINGS）＝既定を確かめる所はキーを消す"""
from analysis_helpers import TEMPO_SAME, ana, ana_calls, ana_go, ana_mock, click_sel, start_from_menu
from e2e_helpers import wait_until
from nle_helpers import open_nle
from onset_helpers import line_y, onset_mock, onset_on, onset_status, ons, oscr, sample_onsets, sample_snap, to_nle, to_onset, to_view
from sepui_helpers import DLG, GPU_NONE, sep_click, sep_go, sep_job, sep_mock, sep_pack_info, sep_status, wait_closed, wait_phase

OA = "#dirtyDlg[data-ana=onsetAsk]"   # 部品を入れ終わった時の「今の曲の打点の解析を始めますか？」
PACK_NO = {"installed": False, "gpu": False, "installing": False}
NOTE_ON = "自動: 曲をパートに分ける部品が入っているので、オン"
NOTE_OFF = "自動: 曲をパートに分ける部品が入っていないので、オフ（部品を入れると自動でオンになります）"
NOTE_MINE = "自分で選んだ設定です（部品の有無では変わりません）"
DONE_INSTALLED = sep_status(installed=True, pack=sep_pack_info("cpu"), gpu=GPU_NONE, job=sep_job("done", stage="done", progress=1.0))


def _open(t, fx="basic"):
    ed = open_nle(t, fx)
    wait_until(ed, "!document.getElementById('bootCover')&&window._dbgApp.analysis().startBtn", label="［曲を解析］が出る")
    wait_until(ed, "!!window._dbgApp.onsets().pack", label="起動時に部品の状態を読む")
    click_sel(ed, "#nodeKeys .mkFold")   # 右上の早見表をたたむ（打点モードの中身に重なる）
    return ed


def _key(ed):
    return ed.js("localStorage.getItem('bsnm_onsetAna')")


def _row(ed):
    """環境設定の「打点も解析する」の行（チェック・右の文・［自動に戻す］が出ているか）"""
    return ed.js("({checked:document.getElementById('onsetAnaOn').checked, note:document.getElementById('onsetAnaNote').textContent,"
                 " reset:getComputedStyle(document.getElementById('onsetAnaAuto')).display!=='none'})")


def _prefs(ed):
    """メニュー「環境設定」→「環境設定…」（開くと部品の状態を読み直す）→ 行を見える所へ"""
    click_sel(ed, "#mbSettings"); click_sel(ed, ".mbMenu button[data-act=settings]")
    wait_until(ed, "!!document.getElementById('onsetAnaOn').checkVisibility()", label="環境設定のアプリケーション設定")
    ed.js("document.getElementById('onsetAnaOn').scrollIntoView({block:'center'});true")
    ed.wait(0.15)


def _close_prefs(ed):
    click_sel(ed, "#settingsClose")
    wait_until(ed, "document.getElementById('settingsBg').style.display==='none'", label="環境設定が閉じる")


def _empty(ed):
    o = ons(ed)
    return {"kind": o["empty"], "start": o["startBtn"], "sep": o["sepBtn"], "text": o["emptyText"], "sub": o["emptySub"]}


def _install_from_dialog(ed, flag, close_first=True):
    """開いている部品を入れる画面で［インストール］→ 入れている → （閉じて）→ sep_go(flag) で済む。状態の偽物は呼ぶ前に並べておく"""
    wait_phase(ed, "choose")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    if close_first:
        sep_click(ed, "#siClose"); wait_closed(ed)
    sep_go(ed, flag)


def _toast(ed):
    return ed.js("(e=>e.style.display==='none'?'':e.textContent)(document.getElementById('errToast'))")


def test_flow_default_by_parts(t):
    '''1: 「打点も解析する」の既定（キーが無い＝自分で選んでいない）は、曲をパートに分ける部品が入っていればオン・無ければオフ（起動時に部品の状態を読んで控える）。
    環境設定の行は今の値と「自動: …」の文。自分で選ぶ（チェック）と '1'／'0' を保存して部品の有無より勝ち、［自動に戻す］でキーを消す。
    部品を入れる画面で入れ終わっただけで既定がオンになる（環境設定を開かなくても）'''
    ed = _open(t)
    ed.js("localStorage.removeItem('bsnm_onsetAna');true")
    t.eq(ons(ed)["pack"], PACK_NO, "起動時に部品の状態を控えた（本物のテストのサーバー＝入っていない）")
    t.eq((ons(ed)["autoOn"], ons(ed)["autoMine"]), (False, False), "キーが無い・部品が無い＝オフ")
    _prefs(ed)
    t.eq(_row(ed), {"checked": False, "note": NOTE_OFF, "reset": False}, "環境設定の行: 自動でオフ")
    _close_prefs(ed)
    # 部品がある → 環境設定を開くと読み直して、既定はオン
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128")))
    _prefs(ed)
    wait_until(ed, "window._dbgApp.onsets().pack.installed", label="部品の状態を読み直す")
    t.eq(ons(ed)["pack"], {"installed": True, "gpu": True, "installing": False}, "控え（真偽値だけ）")
    t.eq((ons(ed)["autoOn"], _key(ed)), (True, None), "部品がある＝オン・キーは無いまま")
    wait_until(ed, f"document.getElementById('onsetAnaNote').textContent==={NOTE_ON!r}", label="環境設定の行: 自動でオン")
    t.eq(_row(ed), {"checked": True, "note": NOTE_ON, "reset": False}, "環境設定の行: 自動でオン")
    # 自分で選ぶ（チェックを外す）→ 部品があってもオフ
    click_sel(ed, "#onsetAnaOn")
    t.eq((_key(ed), ons(ed)["autoOn"], ons(ed)["autoMine"]), ("0", False, True), "自分で選んだ '0' が部品より勝つ")
    t.eq(_row(ed), {"checked": False, "note": NOTE_MINE, "reset": True}, "環境設定の行: 自分で選んだ・［自動に戻す］")
    click_sel(ed, "#onsetAnaAuto")
    t.eq((_key(ed), ons(ed)["autoOn"]), (None, True), "［自動に戻す］＝キーを消す（部品があるのでオン）")
    t.eq(_row(ed), {"checked": True, "note": NOTE_ON, "reset": False}, "環境設定の行: 自動に戻った")
    _close_prefs(ed)
    # 部品が無い時に自分で '1' を選ぶ → オン
    sep_mock(ed, status=sep_status())
    _prefs(ed)
    wait_until(ed, "!window._dbgApp.onsets().pack.installed", label="部品が無い")
    click_sel(ed, "#onsetAnaOn")
    t.eq((_key(ed), ons(ed)["autoOn"], _row(ed)), ("1", True, {"checked": True, "note": NOTE_MINE, "reset": True}), "自分で選んだ '1' は部品が無くてもオン")
    click_sel(ed, "#onsetAnaAuto")
    t.eq((_key(ed), ons(ed)["autoOn"], _row(ed)["note"]), (None, False, NOTE_OFF), "自動に戻すとオフ")
    _close_prefs(ed)
    # 部品を入れる画面で入れ終わった → 環境設定を開かなくても既定がオンに
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), {"waitFor": "a", "then": sep_status(gpu=GPU_NONE, job=sep_job())}, DONE_INSTALLED],
             install=sep_status(gpu=GPU_NONE, job=sep_job()))
    ed.js("document.querySelector('.mbMenu button[data-act=sepinstall]').click();true")
    _install_from_dialog(ed, "a")
    wait_until(ed, "window._dbgApp.onsets().autoOn", label="入れ終わったら既定がオン")
    t.eq((ons(ed)["pack"], _key(ed)), ({"installed": True, "gpu": False, "installing": False}, None), "控えが入っている（CPU）に・キーは無いまま")
    wait_until(ed, f"!!document.querySelector('{OA}')", label="今の曲の打点の解析を始めますか")   # 曲があって打点のデータが無い＝聞く（下の test_flow_ask_after_install）
    click_sel(ed, f"{OA} .ddBtns button[data-v=later]")
    t.no_errors()


def test_flow_analysis_uses_default(t):
    '''1: どの入口（溝の［曲を解析］・譜面作りのメニュー）も「打点も解析する」の今の値で、構成の後に打点まで行うかを決める: キーが無く部品がある＝打点まで・
    自分で選んだ '0' ＝構成まで'''
    ed = _open(t)
    ed.js("localStorage.removeItem('bsnm_onsetAna');true")
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128")))
    _prefs(ed); wait_until(ed, "window._dbgApp.onsets().autoOn", label="既定がオン"); _close_prefs(ed)
    onset_mock(ed)
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点まで解析した")
    wait_until(ed, "!window._dbgApp.analysis().running", label="解析の終わり")
    t.eq(len(ana_calls(ed, "onsets")), 1, "溝の［曲を解析］: キーが無く部品がある＝構成の後に打点の仕事")
    ed.js("localStorage.setItem('bsnm_onsetAna','0');true")
    onset_mock(ed)
    start_from_menu(ed)
    wait_until(ed, "(a=>!a.running&&a.labels.length===4)(window._dbgApp.analysis())", label="解析し直した")
    ed.wait(0.3)
    t.eq((len(ana_calls(ed, "structure")), len(ana_calls(ed, "onsets"))), (1, 0), "メニュー: 自分で選んだ '0' ＝構成まで（打点の仕事は頼まない）")
    t.no_errors()


def test_flow_empty_onset_mode(t):
    '''3: 打点のデータが無い打点モードの中身（一言の説明と大きなボタン）: 部品が無い＝［🧩 部品を入れる…］（部品を入れる画面・頭に「まだ使えません」・音源は送らない）・
    部品がある＝［🎯 打点を解析］と時間の目安（GPU／CPU）→ 打点の段だけを解析（テンポ・構成はやり直さない・解析中はその旨）・入れている途中＝
    ［🧩 インストールの進み具合…］・曲が無い＝その旨だけ。モードに入るたびに部品の状態を読み直す'''
    ed = _open(t)
    to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().empty==='noSep'", label="部品が無い時の中身")
    e = _empty(ed)
    t.eq((e["start"], e["sep"], e["sub"]), (False, True, ""), "［部品を入れる］だけ")
    t.eq(e["text"], "打点を拾うには、曲をパートに分ける部品（CPU 版で約 1 GB・GPU 版で約 5 GB）のインストールが要ります。", "部品が要る旨")
    t.eq(ed.js("[document.querySelector('#onsetEmpty .oeTitle').textContent, document.querySelector('#onsetSepBtn').textContent]"),
         ["打点＝ノーツを置くタイミングの候補", "🧩 部品を入れる…"], "一言の説明・ボタン")
    ana_mock(ed)
    sep_mock(ed, status=sep_status())
    click_sel(ed, "#onsetSepBtn")
    wait_phase(ed, "choose")
    t.ok(ed.js(f"!!document.querySelector('{DLG} .siLead')"), "部品を入れる画面（頭に「まだ使えません」の文）")
    t.eq(ana_calls(ed), [], "音源は送らない")
    ed.key("Escape"); wait_closed(ed)
    # 部品がある（GPU）→ 入り直すと読み直して［打点を解析］
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128")))
    to_view(ed, "info"); to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().empty==='readyGpu'", label="部品がある時の中身（GPU）")
    e = _empty(ed)
    t.eq((e["start"], e["sep"]), (True, False), "［打点を解析］だけ")
    t.eq((e["text"], e["sub"]), ("打点だけを解析します（テンポ・構成はやり直しません。解析中も編集できます）。", "時間の目安: 3分の曲で30秒ほど（この PC の部品は GPU で動きます）"),
         "打点の段だけ・時間の目安（GPU）")
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cpu")))
    to_view(ed, "info"); to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().empty==='readyCpu'", label="部品がある時の中身（CPU）")
    t.eq(_empty(ed)["sub"], "時間の目安: 4分の曲で5〜10分ほど（この PC の部品は CPU で動きます）", "時間の目安（CPU）")
    # ［打点を解析］＝打点の段だけ（音源を送って打点の仕事・テンポ・構成は頼まない）・解析中はその旨
    onset_mock(ed, status_o1=[{"waitFor": "o", "then": onset_status({"onsets": sample_onsets(), "snap": sample_snap(sample_onsets())})[0]}]
                     + onset_status({"onsets": sample_onsets(), "snap": sample_snap(sample_onsets())})[1:])
    click_sel(ed, "#onsetStartBtn")
    wait_until(ed, "window._dbgApp.onsets().empty==='running'", label="解析中の中身")
    t.eq((_empty(ed)["text"], _empty(ed)["start"]), ("打点を解析しています…（下の帯に進み具合）", False), "解析中はその旨だけ")
    ana_go(ed, "o")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点が届く")
    wait_until(ed, "window._dbgApp.onsets().empty===''", label="中身が消える（次の描画で）")
    t.eq((ons(ed)["empty"], len(ana_calls(ed, "tempo")), len(ana_calls(ed, "structure")), len(ana_calls(ed, "onsets"))), ("", 0, 0, 1),
         "データが届くと中身は消える・打点の仕事だけ")
    t.eq(ana(ed)["done"], False, "打点モードにいる時は［打点モードを開く］の知らせを出さない")
    # 入れている途中（右クリックで打点のデータを消してから入り直す）
    s = oscr(ed, 2)
    ed.click(s["x"], line_y(ed, "bass"), button="right"); ed.wait(0.4)
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent==='打点のデータを消す').click();true")
    wait_until(ed, "!window._dbgApp.onsets().has", label="打点のデータを消す")
    sep_mock(ed, status=sep_status(job=sep_job()))
    to_view(ed, "info"); to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().empty==='installing'", label="入れている途中の中身")
    t.eq((_empty(ed)["sep"], ed.js("document.querySelector('#onsetSepBtn').textContent")), (True, "🧩 インストールの進み具合…"), "進み具合のボタン")
    click_sel(ed, "#onsetSepBtn")
    wait_phase(ed, "installing")
    ed.key("Escape"); wait_closed(ed)
    # 曲が無い
    ed.js("(async()=>{ await window._dbg.rt.applyProject(null); return 1; })()")
    wait_until(ed, "!window._dbgApp.nle().music.audio", label="新規（音源なし）")
    to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().empty==='noSong'", label="曲が無い時の中身")
    e = _empty(ed)
    t.eq((e["start"], e["sep"], e["text"]), (False, False, "曲がまだありません。先に曲を読み込んでください（MEDIA から Music へ入れるか、譜面作りのメニューの「音楽ファイルを読み込む…」）。"),
         "曲が無い旨だけ")
    t.no_errors()


def test_flow_done_notice(t):
    '''4: 打点の解析が終わった時、打点モードにいなければ帯の上の知らせ（右寄せ）に［打点モードを開く］［×］。押すと打点モードへ（知らせは消える）・×で閉じる。
    （打点だけを解析して構成の結果が無い時も知らせの間は帯を出す＝test_flow_ask_after_install）'''
    ed = _open(t)
    onset_on(ed)
    onset_mock(ed)
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点が届く")
    wait_until(ed, "window._dbgApp.analysis().done", label="届いた知らせ")
    a = ana(ed)
    t.eq((a["running"], a["msg"]), (None, "✅ 打点を拾いました。打点モードで、区間ごとに使うパートと量を選べます打点モードを開く×"), "知らせの文とボタン")
    t.eq(ed.js("(m=>[m.className, getComputedStyle(m).right, getComputedStyle(m).left==='auto'||parseFloat(getComputedStyle(m).left)>200])(document.getElementById('anaMsg'))"),
         ["done", "8px", True], "右寄せ（解析中の知らせの左寄せとは別）")
    t.eq(ed.js("window._dbgApp.view()"), "nle", "まだ NLE")
    click_sel(ed, "#anaMsg .amGo")
    wait_until(ed, "window._dbgApp.view()==='onset'", label="打点モードへ")
    t.eq(ana(ed)["done"], False, "押したら知らせは消える")
    # ×で閉じる（もう一度・メニューから解析）
    to_nle(ed)
    onset_mock(ed)
    start_from_menu(ed)
    wait_until(ed, "window._dbgApp.analysis().done", label="2 回目の知らせ")
    click_sel(ed, "#anaMsg .amX")
    wait_until(ed, "!window._dbgApp.analysis().done", label="×で閉じる")
    t.eq(ed.js("window._dbgApp.view()"), "nle", "×は打点モードへ行かない")
    t.no_errors()


def test_flow_ask_after_install(t):
    '''2・4: 入っていなかった部品を入れ終わった時、曲があって打点のデータが無ければ「今の曲の打点の解析を始めますか？」（他の画面＝部品を入れる画面が閉じるのを待つ・
    Enter では押さない・Esc＝今はしない）。入っている部品の更新・入れ替えでは聞かない。［打点を解析する］＝打点の段だけ（NLE にいれば届いた知らせも出る・
    構成の結果が無くても知らせの間は帯を出す）。打点のデータがある時・曲が無い時は聞かない'''
    ed = _open(t)

    def install(flag, first=None, close_first=True):
        sep_mock(ed, status=[first or sep_status(gpu=GPU_NONE), {"waitFor": flag, "then": sep_status(gpu=GPU_NONE, job=sep_job())}, DONE_INSTALLED],
                 install=sep_status(gpu=GPU_NONE, job=sep_job()))
        ed.js("document.querySelector('.mbMenu button[data-act=sepinstall]').click();true")
        _install_from_dialog(ed, flag, close_first)

    install("a", close_first=False)
    wait_phase(ed, "installed", "入れ終わった")
    ed.wait(0.6)
    t.ok(ed.js(f"!document.querySelector('{OA}')") and ana(ed)["onsetAskWait"], "部品の画面が出ている間は聞かずに待つ")
    sep_click(ed, "#siClose"); wait_closed(ed)
    wait_until(ed, f"!!document.querySelector('{OA}')", label="今の曲の打点の解析を始めますか")
    d = ed.js(f"(d=>({{title:d.querySelector('.aaHead').textContent, items:[...d.querySelectorAll('.aaList li')].map(e=>e.textContent), kind:d.dataset.onset,"
              f" btns:[...d.querySelectorAll('.ddBtns button')].map(b=>b.dataset.v+':'+b.textContent+(b.classList.contains('pri')?'*':''))}}))(document.querySelector('{OA}'))")
    t.eq((d["title"], d["kind"]), ("今の曲の打点の解析を始めますか？", "cpu"), "題・目安の種類（CPU）")
    t.eq(d["items"], ["打点だけを解析します（テンポ・構成はやり直しません。解析中も編集できます）。", "時間の目安: 4分の曲で5〜10分ほど（この PC の部品は CPU で動きます）"], "打点の段だけ・時間の目安")
    t.eq(d["btns"], ["go:打点を解析する*", "later:今はしない"], "ボタン")
    ana_mock(ed)
    for k in ("Enter", " "):
        ed.key(k); ed.wait(0.3)
        t.ok(ed.js(f"!!document.querySelector('{OA}')"), f"{k!r} では押さない")
    ed.key("Escape")
    wait_until(ed, f"!document.querySelector('{OA}')", label="Esc＝今はしない")
    t.eq(ana_calls(ed), [], "何も送らない")
    # 入っている部品の更新（おすすめの更新）では聞かない
    upd = sep_status(installed=True, stage="recommended", pack=sep_pack_info("cpu"), gpu=GPU_NONE, update_bytes=2 * 10 ** 6,
                     changes=[{"name": "numpy", "have": "2.5.3", "want": "2.5.4", "why": "diff", "required": False, "size": 2 * 10 ** 6}])
    sep_mock(ed, status=[upd, {"waitFor": "u", "then": sep_status(installed=True, pack=sep_pack_info("cpu"), gpu=GPU_NONE, job=sep_job())}, DONE_INSTALLED],
             install=sep_status(installed=True, pack=sep_pack_info("cpu"), gpu=GPU_NONE, job=sep_job()))
    ed.js("document.querySelector('.mbMenu button[data-act=sepinstall]').click();true")
    wait_phase(ed, "installed")
    sep_click(ed, "#siUpdate")
    wait_phase(ed, "installing")
    sep_click(ed, "#siClose"); wait_closed(ed)
    sep_go(ed, "u")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('インストールしました')", label="更新の済んだ知らせ")
    ed.wait(0.8)
    t.eq((ed.js(f"!!document.querySelector('{OA}')"), ana(ed)["onsetAskWait"]), (False, False), "更新では聞かない")
    # もう一度入れた（入っていない所へ）: ［打点を解析する］＝打点の段だけ → NLE なので届いた知らせ（構成の結果が無くても帯に出す）
    install("b")
    wait_until(ed, f"!!document.querySelector('{OA}')", label="2 回目")
    onset_mock(ed)
    click_sel(ed, f"{OA} .ddBtns button[data-v=go]")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点が届く")
    t.eq((len(ana_calls(ed, "upload")), len(ana_calls(ed, "tempo")), len(ana_calls(ed, "structure")), len(ana_calls(ed, "onsets"))), (1, 0, 0, 1),
         "音源を送って打点の仕事だけ")
    wait_until(ed, "window._dbgApp.analysis().done", label="届いた知らせ")
    a = ana(ed)
    t.eq((a["shown"], a["labels"]), (True, []), "構成の結果が無くても、知らせの間は帯を出す")
    click_sel(ed, "#anaMsg .amX")
    wait_until(ed, "!window._dbgApp.analysis().shown", label="知らせを閉じると帯も消える")
    # 打点のデータがある時は聞かない
    install("c")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('インストールしました')", label="済んだ知らせ")
    ed.wait(0.8)
    t.eq((ed.js(f"!!document.querySelector('{OA}')"), ana(ed)["onsetAskWait"]), (False, False), "打点のデータがある＝聞かない")
    # 曲が無い時は聞かない
    ed.js("(async()=>{ await window._dbg.rt.applyProject(null); return 1; })()")
    wait_until(ed, "!window._dbgApp.nle().music.audio", label="新規（音源なし）")
    install("d")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('インストールしました')", label="済んだ知らせ（曲なし）")
    ed.wait(0.8)
    t.eq((ed.js(f"!!document.querySelector('{OA}')"), ana(ed)["onsetAskWait"]), (False, False), "曲が無い＝聞かない")
    t.no_errors()
