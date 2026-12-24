"""曲を取り込んだ時の「曲を解析しますか？」（2026-10-20・js/analysis/song-analysis.js の songLoaded・editor-app.js の anaAfterLoad）。
テストの環境は既定で聞かない（tools/cdp.py の Editor.TEST_SETTINGS＝bsnm_anaAsk '0'）ので、ここでは localStorage の bsnm_anaAsk を消して
（キーが無い＝聞く）確かめる。解析の応答は偽物（tests/_lib/analysis_helpers.py）。素材 basic は BPM 120・音源 basic.wav（16秒）"""
import json
import re

from analysis_helpers import (ASK, TEMPO_SAME, ana, ana_calls, ana_go, ana_mock, ask_on, click_sel, load_song_media, run_analysis, status_seq,
                              wait_band)
from e2e_helpers import wait_until
from nle_helpers import open_nle, take_errors

# exe 版の音源の読み込み（pywebview の pick_song_file / read_song_file）だけの偽物。pick はキューの先頭を返す（空＝キャンセル）
_NATIVE_JS = r"""(async()=>{ const buf=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).arrayBuffer();
  let s=''; const u=new Uint8Array(buf); for(let i=0;i<u.length;i+=0x8000) s+=String.fromCharCode.apply(null,u.subarray(i,i+0x8000));
  const b64=btoa(s), N=window.__natAsk={calls:[],queue:[]};
  window.pywebview={api:{ async pick_song_file(){ N.calls.push('pick'); return N.queue.shift()||null; },
    async read_song_file(p){ N.calls.push('read:'+p); return {ok:true,name:String(p).split(/[\\/]/).pop(),data:b64}; } }};
  return true; })()"""


def _open(t, fx="basic"):
    ed = open_nle(t, fx)
    wait_until(ed, "!document.getElementById('bootCover')&&window._dbgApp.analysis().startBtn", label="［曲を解析］が出る")
    return ed


_ask_on = ask_on
_load_media = load_song_media   # MEDIA から Music へ入れるのと同じ経路（loadSongFromItem）。中身は basic.wav


def _asking(ed):
    return ed.js(f"!!document.querySelector('{ASK}')")


def _wait_ask(ed):
    wait_until(ed, f"!!document.querySelector('{ASK}')", label="「曲を解析しますか？」")


def _no_ask(ed, label):
    """しばらく待っても出ない（待ちの状態にもなっていない）"""
    ed.wait(0.8)
    a = ana(ed)
    if _asking(ed) or a["ask"] or a["askWait"]:
        raise AssertionError(f"{label}: 「曲を解析しますか？」が出た（または出す待ちになった）")


def _dialog(ed):
    return ed.js(f"""(d=>d&&({{title:d.querySelector('.aaHead').textContent, lead:d.querySelector('.aaLead').textContent,
      points:[...d.querySelectorAll('.aaList li')].map(e=>e.textContent), note:d.querySelector('.aaNote').textContent,
      never:d.querySelector('.aaChk').textContent, neverOn:d.querySelector('#anaAskNever').checked,
      btns:[...d.querySelectorAll('.ddBtns button')].map(b=>({{v:b.dataset.v,text:b.textContent,pri:b.classList.contains('pri')}})),
      text:d.innerText}}))(document.querySelector('{ASK}'))""")


def _press(ed, v):
    click_sel(ed, f"{ASK} .ddBtns button[data-v={v}]")
    wait_until(ed, f"!document.querySelector('{ASK}')", label="「曲を解析しますか？」が閉じる")


def _stat(ed):
    return ed.js("document.getElementById('stat').textContent")


def test_ask_after_media_load_and_buttons(t):
    '''MEDIA から Music へ（loadSongFromItem）新しく曲を取り込むと「曲を解析しますか？」が出る（題・解析すると何ができるかの箇条・後で解析する入口・
    「次から聞かない」・［解析する］［今はしない］）。Enter・Space では押されない（急に出るため）・Esc＝今はしない・［今はしない］＝何も送らない'''
    ed = _open(t)
    t.eq(ana(ed)["askOn"], False, "テストの環境は既定で聞かない（cdp.Editor.TEST_SETTINGS）")
    _load_media(ed)
    _no_ask(ed, "聞かない設定では出ない")
    _ask_on(ed)
    t.eq(_load_media(ed), True, "新しく取り込んだ")
    _wait_ask(ed)
    d = _dialog(ed)
    t.eq((d["title"], d["lead"]), ("曲を解析しますか？", "曲を解析すると、次のことができます。"), "題と前置き")
    t.eq(d["points"], [
        "BPM と無音追加（曲の頭のずれ）を推定して提案します（今の設定と違う時だけ確認が出ます。自動では変えません）",
        "曲の構成（イントロ・Aメロ・サビ…と細かい区切り）を NLE の帯で表示します（クリックでその位置へ・名前の付け直し・マーカーへ書き出し）",
        "構成から空のクリップをまとめて作れます（同じくり返しは自動でリンク＝1回目のサビを打てば2回目以降にも入ります）",
        "1曲 15〜30秒ほど。解析中も編集できます。解析は PC の中で行い、曲をネットへ送りません"], "解析すると何ができるか")
    t.eq(d["note"], "後で解析する時は、スペクトログラムの左の［🎼 曲を解析］か、譜面作りのメニューの「曲を解析（テンポ・構成）…」から。", "後で解析する入口")
    t.eq((d["never"], d["neverOn"]), ("次から聞かない（環境設定で戻せます）", False), "「次から聞かない」（既定は外れている）")
    t.eq([(b["v"], b["text"], b["pri"]) for b in d["btns"]], [("go", "解析する", True), ("later", "今はしない", False)], "ボタン")
    t.eq(ed.js("getComputedStyle(document.getElementById('anaStartBtn')).backgroundColor"), "rgb(129, 96, 227)", "［曲を解析］は配置モードと同じ紫（--accent）")
    ana_mock(ed, tempo=TEMPO_SAME)
    for k in ("Enter", " "):
        ed.key(k); ed.wait(0.3)
        t.ok(_asking(ed), f"{k!r} では何も押さない")
    t.eq(ana_calls(ed), [], "まだ何も送らない")
    ed.key("Escape")
    wait_until(ed, f"!document.querySelector('{ASK}')", label="Esc で閉じる")
    ed.wait(0.3)
    t.eq((ana_calls(ed), ana(ed)["running"], ana(ed)["askOn"]), ([], None, True), "Esc＝今はしない（何も送らない・設定はそのまま）")
    # もう一度（別の曲）→［今はしない］
    _load_media(ed, "song3.wav")
    _wait_ask(ed)
    _press(ed, "later")
    ed.wait(0.3)
    t.eq((ana_calls(ed), ana(ed)["running"], ana(ed)["startBtn"]), ([], None, True), "［今はしない］＝何も送らない・溝の［曲を解析］はそのまま")
    t.no_errors()


def test_ask_analyze_starts(t):
    '''［解析する］＝［曲を解析］と同じ処理（音源を送る→テンポ→構成→帯）。取り込んだ曲（song2.wav）を送る'''
    ed = _open(t)
    _ask_on(ed)
    _load_media(ed)
    _wait_ask(ed)
    ana_mock(ed, tempo=TEMPO_SAME)
    _press(ed, "go")
    wait_band(ed)
    t.eq(len(ana_calls(ed, "upload")), 1, "音源を1回送った")
    t.eq(ana(ed)["data"]["grid"]["song"], "song2.wav", "取り込んだ曲で解析した")
    t.no_errors()


def test_ask_file_paths(t):
    '''「音楽ファイルを読み込む…」（ブラウザのファイル選択・exe 版のネイティブのダイアログ）でも出る。曲データを読み込む（一括読込）は全部読み込んだ後に1回だけ出る'''
    ed = _open(t)
    _ask_on(ed)
    # ブラウザのファイル選択（showOpenFilePicker を偽物に）
    ed.js("""(async()=>{ const blob=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
      const f=new File([blob],'picked.wav',{type:'audio/wav'});
      window.showOpenFilePicker=async()=>[{name:f.name,kind:'file',getFile:async()=>f}]; return true; })()""")
    click_sel(ed, "#mMapBtn"); click_sel(ed, ".mbMenu button[data-act=loadsong]")
    wait_until(ed, "JSON.parse(window._dbg.rt.buildProjectText()).graph.song.name==='picked.wav'", label="ファイル選択で読み込む")
    _wait_ask(ed)
    _press(ed, "later")
    # exe 版（pywebview のダイアログ）
    ed.js(_NATIVE_JS)
    ed.js("window.__natAsk.queue.push('C:\\\\NLMTest\\\\Music\\\\native.wav');true")
    click_sel(ed, "#mMapBtn"); click_sel(ed, ".mbMenu button[data-act=loadsong]")
    wait_until(ed, "JSON.parse(window._dbg.rt.buildProjectText()).graph.song.name==='native.wav'", label="ネイティブのダイアログで読み込む")
    _wait_ask(ed)
    _press(ed, "later")
    t.eq(ed.js("window.__natAsk.calls"), ["pick", "read:C:\\NLMTest\\Music\\native.wav"], "ネイティブのダイアログから読んだ")
    ed.js("delete window.pywebview; true")
    # 曲データを読み込む（音源の無い新規から）: 音源・譜面・テンポパートを全部読んだ後に出る
    ed.js("(async()=>{ await window._dbg.rt.applyProject(null); return 1; })()")
    wait_until(ed, "!window._dbgApp.nle().music.audio", label="新規（音源なし）")
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[2] / "tools" / "fixtures" / "make_fixtures.py"
    spec = importlib.util.spec_from_file_location("nlm_make_fixtures", p)
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    js = mf.bulk_load_js("tools/fixtures/rich_map/", list(mf.rich_map_files()), "tools/fixtures/basic.wav")
    ed.js(f"window.__bulkDone=false; window.__bulkAskEarly=null; ({js}).then(()=>{{ window.__bulkDone=true; }}); true", await_promise=False)
    # 一括読込の途中では出さない（loadSongFromItem の直後ではなく、最後に聞く）
    wait_until(ed, "window.__bulkDone", label="一括読込の終わり")
    _wait_ask(ed)
    t.ok(ed.js("window._dbgApp.state().counts.notes>0&&JSON.parse(window._dbg.rt.buildProjectText()).tempoParts.length>0"),
         "聞いた時には譜面とテンポパートも読み込み済み")
    _press(ed, "later")
    _no_ask(ed, "一括読込では1回だけ")
    t.no_errors()


def test_ask_not_on_project_open_or_reconnect(t):
    '''プロジェクトを開いた時の自動読込（exe 版の保存済みの実パス・keep=true）では出ない。音源が読めていないプロジェクトへ同じ名前の音源を選び直す（再接続）でも出ない。
    別の名前の音源なら出る'''
    ed = _open(t)
    _ask_on(ed)
    pj = json.loads(ed.js("window._dbg.rt.buildProjectText()"))
    pj["graph"]["song"]["nativePath"] = "C:\\NLMTest\\Music\\basic.wav"
    ed.js(_NATIVE_JS)
    ed.js(f"(async()=>{{ await window._dbg.rt.applyOpenedProject({json.dumps(pj)},{{name:'t.nlmf'}}); return 1; }})()")
    wait_until(ed, "window._dbgApp.nle().music.audio", label="開いた時の音源の自動読込")
    t.eq(ed.js("window.__natAsk.calls"), ["read:C:\\NLMTest\\Music\\basic.wav"], "保存済みの実パスから自動で読んだ")
    _no_ask(ed, "プロジェクトを開いた時")
    ed.js("delete window.pywebview; true")
    # 音源が読めないまま開いた（ブラウザ版）→ 同じ名前の音源を選び直す＝再接続
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(pj)}); return 1; }})()")
    wait_until(ed, "!window._dbgApp.nle().music.audio", label="音源なしで開いた")
    t.eq(_load_media(ed, "basic.wav"), False, "同じ名前＝再接続（新しく取り込んだことにしない）")
    _no_ask(ed, "再接続")
    t.eq(_load_media(ed, "other.wav"), True, "別の名前＝新しく取り込んだ")
    _wait_ask(ed)
    _press(ed, "later")
    t.no_errors()


def test_ask_not_when_result_or_running_or_no_api(t):
    '''この曲の解析の結果がある（目盛りが同じ）時・解析中・この起動で解析を使えないと分かった（API が無い）時は出ない。
    結果があっても、別の曲を取り込めば（目盛りの曲が変わる）出る'''
    ed = _open(t)
    run_analysis(ed, None, tempo=TEMPO_SAME)
    _ask_on(ed)
    _load_media(ed, "basic.wav")
    t.eq(ana(ed)["stale"], False, "同じ曲を入れ直した＝目盛りは解析した時と同じ")
    _no_ask(ed, "結果がある")
    _load_media(ed, "song2.wav")
    _wait_ask(ed)
    _press(ed, "later")
    # 解析中
    ana_mock(ed, tempo=TEMPO_SAME, status_t1=[{"waitFor": "t", "then": status_seq("tempo", TEMPO_SAME)[-1]}])
    click_sel(ed, "#anaMsg .amBtn")   # 帯の［解析し直す］
    wait_until(ed, "!!window._dbgApp.analysis().running", label="解析中")
    _load_media(ed, "song3.wav")
    _no_ask(ed, "解析中")
    click_sel(ed, "#anaMsg .amBtn")   # やめる
    wait_until(ed, "!window._dbgApp.analysis().running", label="やめた")
    ana_go(ed, "t")
    # API が無い（404）と分かった後
    ed = _open(t)
    _ask_on(ed)
    ana_mock(ed, upload={"http": 404, "body": {"ok": False, "error": "unknown endpoint"}})
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, "window._dbgApp.analysis().apiOff", label="解析を使えないと分かる")
    take_errors(ed, "この版では解析を使えません")
    _load_media(ed, "song2.wav")
    _no_ask(ed, "API が無い")
    t.no_errors()


def test_ask_waits_for_other_dialog(t):
    '''他の画面（環境設定）が出ている間は重ねずに待ち、閉じたら出す'''
    ed = _open(t)
    _ask_on(ed)
    click_sel(ed, "#mbSettings"); click_sel(ed, ".mbMenu button[data-act=settings]")
    wait_until(ed, "document.getElementById('settingsBg').style.display!=='none'&&document.getElementById('settingsBg').style.display!==''", label="環境設定")
    _load_media(ed)
    ed.wait(0.8)
    t.eq((_asking(ed), ana(ed)["askWait"]), (False, True), "環境設定が出ている間は出さずに待つ")
    click_sel(ed, "#settingsClose")
    _wait_ask(ed)
    _press(ed, "later")
    t.no_errors()


def test_ask_never_and_prefs(t):
    '''「次から聞かない」で bsnm_anaAsk='0'（環境設定のチェックも外れる・下に知らせ）→ 次から出ない。環境設定「曲を読み込んだ時に、解析するか聞く」で戻すと
    bsnm_anaAsk='1' になり、また出る。［解析する］と一緒に付けても効く'''
    ed = _open(t)
    _ask_on(ed)
    _load_media(ed)
    _wait_ask(ed)
    click_sel(ed, "#anaAskNever")
    t.ok(ed.js("document.getElementById('anaAskNever').checked"), "チェックが入る")
    _press(ed, "later")
    t.eq(ed.js("localStorage.getItem('bsnm_anaAsk')"), "0", "聞かない設定を保存")
    t.eq(_stat(ed), "曲を読み込んだ時に解析するかを聞かないようにしました（環境設定の「アプリケーション設定」で戻せます）", "下の知らせ")
    t.eq(ed.js("document.getElementById('anaAskOn').checked"), False, "環境設定のチェックも外れる")
    _load_media(ed, "song3.wav")
    _no_ask(ed, "次から聞かない")
    # 環境設定で戻す
    click_sel(ed, "#mbSettings"); click_sel(ed, ".mbMenu button[data-act=settings]")
    wait_until(ed, "!!document.getElementById('anaAskOn').checkVisibility()", label="環境設定のアプリケーション設定")
    t.eq(ed.js("document.querySelector('[data-i18n=\"set.anaAsk\"]').textContent"), "曲の解析", "項目の見出し")
    t.eq(ed.js("document.querySelector('[data-i18n=\"set.anaAskOn\"]').textContent"), "曲を読み込んだ時に、解析するか聞く", "チェックの文")
    ed.js("document.getElementById('anaAskOn').scrollIntoView({block:'center'});true")   # 環境設定の箱の中でスクロールの先にあることがある
    ed.wait(0.1)
    click_sel(ed, "#anaAskOn")
    t.eq((ed.js("localStorage.getItem('bsnm_anaAsk')"), ana(ed)["askOn"]), ("1", True), "戻した")
    click_sel(ed, "#settingsClose")
    _load_media(ed, "song4.wav")
    _wait_ask(ed)
    # ［解析する］と一緒に「次から聞かない」
    ana_mock(ed, tempo=TEMPO_SAME)
    click_sel(ed, "#anaAskNever")
    _press(ed, "go")
    wait_band(ed)
    t.eq(ed.js("localStorage.getItem('bsnm_anaAsk')"), "0", "［解析する］でも「次から聞かない」が効く")
    t.no_errors()


def test_ask_english(t):
    '''英語表示: 題・箇条・後で解析する入口（溝のボタン・ファイルメニューの名前）・「次から聞かない」・ボタン・環境設定の項目。日本語が残らない'''
    from nlmtest import LIGHT_RENDER_JS
    ed = t.fresh()
    ed.js("localStorage.setItem('bsnm_lang','en');true")
    ed.wait(0.6)
    ed.reload(clear_storage=False)
    ed.js(LIGHT_RENDER_JS)
    wait_until(ed, "!document.getElementById('bootCover')&&document.getElementById('mFileBtn').textContent.trim()==='File'", label="英語で起動")
    ed.load_fixture("basic", settle=0.3)
    _ask_on(ed)
    _load_media(ed)
    _wait_ask(ed)
    d = _dialog(ed)
    t.eq((d["title"], d["lead"]), ("Analyze this song?", "Analyzing the song lets you:"), "題と前置き")
    t.eq(len(d["points"]), 4, "箇条は4つ")
    t.ok(d["points"][1].startswith("See the song's structure (intro, verse, chorus… and segments)"), f"構成の箇条: {d['points'][1]}")
    t.eq(d["note"], "To analyze later, use [🎼 Analyze song] at the left of the spectrogram or \"Analyze song (tempo & structure)…\" in the Mapping menu.", "後で解析する入口")
    t.eq(d["never"], "Don't ask again (you can turn it back on in Preferences)", "次から聞かない")
    t.eq([b["text"] for b in d["btns"]], ["Analyze", "Not now"], "ボタン")
    t.ok(not re.search(r"[぀-ゟ゠-ヺー-ヿ㐀-䶿一-鿿]", d["text"]), f"日本語が残らない: {d['text']}")
    click_sel(ed, "#anaAskNever")
    _press(ed, "later")
    t.eq(_stat(ed), "You won't be asked to analyze when loading a song (turn it back on in Preferences > Application)", "下の知らせ")
    t.eq(ed.js("document.querySelector('[data-i18n=\"set.anaAskOn\"]').textContent"), "Ask whether to analyze when a song is loaded", "環境設定の項目")
    t.no_errors()


# ---- 「打点も解析する」（2026-12-13・利用者の決定）: チェック（切り替えると次からの既定にも）・打点の箇条と、曲をパートに分ける部品の状態に合わせた時間の目安・
#      部品が無い時の「部品のインストールが要ります［部品について…］」 ----
P123_JA = [
    "BPM と無音追加（曲の頭のずれ）を推定して提案します（今の設定と違う時だけ確認が出ます。自動では変えません）",
    "曲の構成（イントロ・Aメロ・サビ…と細かい区切り）を NLE の帯で表示します（クリックでその位置へ・名前の付け直し・マーカーへ書き出し）",
    "構成から空のクリップをまとめて作れます（同じくり返しは自動でリンク＝1回目のサビを打てば2回目以降にも入ります）",
]
P4_JA = "1曲 15〜30秒ほど。解析中も編集できます。解析は PC の中で行い、曲をネットへ送りません"
ONSET_JA = "曲を歌・ドラム・ベース・その他に分けて、パートごとに打点（ノーツを置くタイミングの候補）を拾います（打点モードで区間ごとに使うパートを選び、分割「打点」で 3D ビューのホイール・←→ が打点へ飛びます）"
NEED_JA = "⚠ 打点の解析には、曲をパートに分ける部品のインストールが要ります（構成の解析の後に、部品を入れる画面が出ます。入れなくても、テンポ・構成は解析できます）"
NEED_OFF_JA = "⚠ 打点の解析には、曲をパートに分ける部品のインストールが要ります"
GPU_JA = "時間の目安: 3分の曲で、テンポ・構成・打点まで約1分（この PC の部品は GPU で動きます。曲をパートに分けるのは30秒ほど）"
CPU_JA = "時間の目安: テンポ・構成は 15〜30秒ほど。打点は曲をパートに分けるのに時間がかかります（この PC の部品は CPU で動くため、4分の曲で分けるだけで5〜10分ほど）"
ANY_JA = "時間の目安: テンポ・構成は 15〜30秒ほど。打点は、部品が GPU で動けば3分の曲で全部で約1分・CPU で動く時は4分の曲を分けるだけで5〜10分ほど"
LOCAL_JA = "解析中も編集できます。解析は PC の中で行い、曲をネットへ送りません"
CHK_JA = "打点も解析する（切り替えると、次からもこの設定になります）"


def _onset_kind(ed):
    return ed.js(f"(d=>d&&(d.dataset.onset||''))(document.querySelector('{ASK}'))")


def _onset_row(ed):
    """「打点も解析する」の行: チェック・文・部品が使えない時の注意（出ていなければ None）・［部品について…］"""
    return ed.js(f"""(d=>d&&({{on:d.querySelector('#anaAskOnset').checked, label:d.querySelector('.aaOnChk').textContent, onAttr:d.dataset.onsetOn,
      sep:getComputedStyle(d.querySelector('.aaSep')).display==='none'?null:d.querySelector('.aaSepTx').textContent,
      btn:d.querySelector('#anaAskSep').textContent}}))(document.querySelector('{ASK}'))""")


def test_ask_onsets_points(t):
    '''「打点も解析する」がオンなら、15〜30秒の箇条の代わりに 打点の箇条・時間の目安・解析中も編集できる旨。時間の目安は曲をパートに分ける部品の状態で選ぶ:
    GPU で動く（3分の曲で全部で約1分）／CPU で動く（GPU 版でも CUDA が使えない時も・4分の曲で分けるだけで5〜10分ほど）／使えない（インストールが要る＝
    チェックの行に注意と［部品について…］・両方の目安）／状態が読めない（両方の目安）。オフの時は今までどおり4つ。部品の状態はどちらでも出す前に1回読む
    （チェックの行の注意に使う）。Enter では押さない'''
    from onset_helpers import onset_on
    from sepui_helpers import sep_calls, sep_mock, sep_pack_info, sep_status
    ed = _open(t)
    _ask_on(ed)
    sep_mock(ed, status=sep_status())
    _load_media(ed, "off.wav")
    _wait_ask(ed)
    t.eq((_dialog(ed)["points"], _onset_kind(ed)), (P123_JA + [P4_JA], "noSep"), "オフ: 今までの4つ（目安の種類は部品が使えない）")
    t.eq(_onset_row(ed), {"on": False, "label": CHK_JA, "onAttr": "0", "sep": NEED_OFF_JA, "btn": "部品について…"},
         "チェックは外れている（テストの環境は '0'）・部品が要る旨と［部品について…］")
    t.eq(len(sep_calls(ed, "status")), 1, "オフでも部品の状態を1回読む（チェックの行の注意）")
    _press(ed, "later")
    onset_on(ed)
    cases = [
        ("none", sep_status(), "noSep", [ONSET_JA, ANY_JA, LOCAL_JA]),
        ("gpu", sep_status(installed=True, pack=sep_pack_info("cu128")), "gpu", [ONSET_JA, GPU_JA, LOCAL_JA]),
        ("cpu", sep_status(installed=True, pack=sep_pack_info("cpu")), "cpu", [ONSET_JA, CPU_JA, LOCAL_JA]),
        ("gpuNoCuda", sep_status(installed=True, pack=sep_pack_info("cu128", device="cpu"), warnings=["noGpu"]), "cpu", [ONSET_JA, CPU_JA, LOCAL_JA]),
        ("update", sep_status(installed=False, stage="required", missing=["older"], pack=sep_pack_info("cu128")), "noSep", [ONSET_JA, ANY_JA, LOCAL_JA]),
        ("netErr", {"netErr": True}, "any", [ONSET_JA, ANY_JA, LOCAL_JA]),
    ]
    for name, st, kind, extra in cases:
        sep_mock(ed, status=st)
        _load_media(ed, f"song_{name}.wav")
        _wait_ask(ed)
        d = _dialog(ed)
        t.eq(d["points"], P123_JA + extra, f"{name}: 箇条")
        t.eq(_onset_kind(ed), kind, f"{name}: 目安の種類")
        r = _onset_row(ed)
        t.eq((r["on"], r["sep"]), (True, NEED_JA if kind == "noSep" else None), f"{name}: チェックはオン・部品が使えない時だけ注意（解析の流れまで）")
        t.eq(len(sep_calls(ed, "status")), 1, f"{name}: 部品の状態を1回読んだ")
        if name == "none":
            ed.key("Enter"); ed.wait(0.3)
            t.ok(_asking(ed), "Enter では何も押さない")
        _press(ed, "later")
    t.no_errors()


def test_ask_onset_check(t):
    '''「打点も解析する」のチェックはその場で切り替えられ、箇条（打点・時間の目安 ⇔ 15〜30秒）がすぐ変わり、次からの既定（bsnm_onsetAna）にもなる
    （環境設定のチェックも合う）。Space はチェックを切り替える（ボタンは押さない）。［解析する］はチェックの値で打点まで行うかを決める'''
    from onset_helpers import onset_mock, ons
    from sepui_helpers import sep_mock, sep_pack_info, sep_status
    ed = _open(t)
    _ask_on(ed)
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128")))
    _load_media(ed, "chk1.wav")
    _wait_ask(ed)
    t.eq((_onset_row(ed)["on"], _dialog(ed)["points"]), (False, P123_JA + [P4_JA]), "テストの環境は '0'＝外れている・4つ")
    click_sel(ed, "#anaAskOnset")
    t.eq((_onset_row(ed)["on"], _onset_row(ed)["onAttr"], _dialog(ed)["points"]), (True, "1", P123_JA + [ONSET_JA, GPU_JA, LOCAL_JA]), "入れると打点の箇条と目安（GPU）")
    t.eq((ed.js("localStorage.getItem('bsnm_onsetAna')"), ons(ed)["autoOn"], ed.js("document.getElementById('onsetAnaOn').checked")), ("1", True, True),
         "次からの既定にも（環境設定のチェックも）")
    ed.key(" "); ed.wait(0.2)
    t.eq((_onset_row(ed)["on"], ed.js("localStorage.getItem('bsnm_onsetAna')"), _asking(ed)), (False, "0", True), "Space はチェックだけ（ボタンは押さない）")
    # 外したまま［解析する］→ 構成まで
    ana_mock(ed, tempo=TEMPO_SAME)
    _press(ed, "go")
    wait_band(ed)
    ed.wait(0.3)
    t.eq(len(ana_calls(ed, "onsets")), 0, "外した＝打点の仕事は頼まない")
    # 次の曲: 前に外した値が既定 → 入れて［解析する］→ 打点まで
    _load_media(ed, "chk2.wav")
    _wait_ask(ed)
    t.eq(_onset_row(ed)["on"], False, "前に外した値が次の既定")
    click_sel(ed, "#anaAskOnset")
    onset_mock(ed)
    _press(ed, "go")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点まで解析した")
    t.eq(len(ana_calls(ed, "onsets")), 1, "入れた＝構成の後に打点の仕事")
    t.no_errors()


def test_ask_onset_sep_link(t):
    '''部品が無い時の［部品について…］: 部品を入れる画面を「曲を解析しますか？」の上に重ねる（Esc は上の画面だけを閉じる・Enter では押さない）。
    そこで入れ終わると、閉じた後の「曲を解析しますか？」は注意が消え、目安が入れた部品（CPU）に・チェックは既定（キーが無い＝部品があるのでオン）。
    「今の曲の打点の解析を始めますか？」は重ねて聞かない（このチェックで打点まで行く）。［解析する］で打点まで'''
    from onset_helpers import onset_mock, ons
    from sepui_helpers import DLG, GPU_NONE, sep_click, sep_go, sep_job, sep_mock, sep_pack_info, sep_status, wait_closed, wait_phase
    ed = _open(t)
    _ask_on(ed)
    ed.js("localStorage.removeItem('bsnm_onsetAna');true")   # 自分で選んでいない（既定）
    done = sep_status(installed=True, pack=sep_pack_info("cpu"), gpu=GPU_NONE, job=sep_job("done", stage="done", progress=1.0))
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), sep_status(gpu=GPU_NONE), sep_status(gpu=GPU_NONE),
                         {"waitFor": "a", "then": sep_status(gpu=GPU_NONE, job=sep_job())}, done], install=sep_status(gpu=GPU_NONE, job=sep_job()))
    _load_media(ed, "link.wav")
    _wait_ask(ed)
    t.eq((_onset_row(ed)["on"], _onset_kind(ed), _onset_row(ed)["sep"]), (False, "noSep", NEED_OFF_JA), "既定＝部品が無いのでオフ・注意")
    click_sel(ed, "#anaAskSep")
    wait_phase(ed, "choose")
    t.ok(ed.js(f"!!document.querySelector('{DLG} .siLead')") and _asking(ed), "部品を入れる画面を重ねる（下に「曲を解析しますか？」）")
    ed.key("Escape")
    wait_closed(ed)
    t.ok(_asking(ed), "Esc は上の画面だけ閉じる")
    click_sel(ed, "#anaAskSep")
    wait_phase(ed, "choose")
    ed.key("Enter"); ed.wait(0.3)
    t.eq((_asking(ed), ed.js(f"document.querySelector('{DLG}').dataset.phase")), (True, "choose"), "Enter ではどちらも押さない")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    sep_go(ed, "a")
    wait_phase(ed, "installed")
    sep_click(ed, "#siClose"); wait_closed(ed)
    wait_until(ed, f"(d=>!!d&&d.dataset.onset==='cpu')(document.querySelector('{ASK}'))", label="「曲を解析しますか？」を書き直す")
    r = _onset_row(ed)
    t.eq((r["on"], r["sep"], _dialog(ed)["points"]), (True, None, P123_JA + [ONSET_JA, CPU_JA, LOCAL_JA]),
         "注意が消え、チェックは既定（部品があるのでオン）・目安は CPU")
    t.eq(ed.js("localStorage.getItem('bsnm_onsetAna')"), None, "自分で選んでいないまま")
    ed.wait(0.8)
    t.eq((ed.js("!!document.querySelector('#dirtyDlg[data-ana=onsetAsk]')"), ana(ed)["onsetAskWait"]), (False, False), "「今の曲の打点の解析を始めますか？」は重ねない")
    onset_mock(ed)
    _press(ed, "go")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点まで解析した")
    t.eq((len(ana_calls(ed, "structure")), len(ana_calls(ed, "onsets"))), (1, 1), "テンポ・構成の後に打点")
    t.eq(ons(ed)["autoOn"], True, "既定のまま（部品が入ったのでオン）")
    t.no_errors()


def test_ask_onsets_slow_status(t):
    '''部品の状態がなかなか返らない時も待ち続けない（約2秒で両方の目安を出す）。状態を読んでいる間に新規にした時は、読み終わっても出さない'''
    import time
    from onset_helpers import onset_on
    from sepui_helpers import sep_go, sep_mock, sep_status
    ed = _open(t)
    _ask_on(ed)
    onset_on(ed)
    sep_mock(ed, status={"waitFor": "slow", "then": sep_status(installed=True)})
    t0 = time.time()
    _load_media(ed, "slow.wav")
    wait_until(ed, "window._dbgApp.analysis().askWait", label="部品の状態を読んでいる")
    t.ok(not _asking(ed), "読んでいる間はまだ出さない")
    _wait_ask(ed)
    el = time.time() - t0
    t.ok(el < 6, f"待ち続けない（{el:.1f} 秒）")
    t.eq((_onset_kind(ed), _dialog(ed)["points"][-2]), ("any", ANY_JA), "読めなかった時と同じ＝両方の目安")
    _press(ed, "later")
    # 読んでいる間に新規 → 出さない
    _load_media(ed, "slow2.wav")
    wait_until(ed, "window._dbgApp.analysis().askWait", label="部品の状態を読んでいる（2回目）")
    ed.js("(async()=>{ await window._dbg.rt.applyProject(null); return 1; })()")
    ed.wait(2.6)
    _no_ask(ed, "読んでいる間に新規にした")
    sep_go(ed, "slow")
    t.no_errors()


def test_ask_onsets_english(t):
    '''英語表示: 打点の箇条・時間の目安（GPU・CPU・両方）・解析中も編集できる旨・「打点も解析する」のチェックと部品が要る旨・［部品について…］。日本語が残らない'''
    from nlmtest import LIGHT_RENDER_JS
    from onset_helpers import onset_on
    from sepui_helpers import sep_mock, sep_pack_info, sep_status
    ed = t.fresh()
    ed.js("localStorage.setItem('bsnm_lang','en');true")
    ed.wait(0.6)
    ed.reload(clear_storage=False)
    ed.js(LIGHT_RENDER_JS)
    wait_until(ed, "!document.getElementById('bootCover')&&document.getElementById('mFileBtn').textContent.trim()==='File'", label="英語で起動")
    ed.load_fixture("basic", settle=0.3)
    _ask_on(ed)
    onset_on(ed)
    onset_en = ("Split the song into vocals, drums, bass and other, and pick up the onsets of each part (candidate timings for notes). "
                "Choose the parts for each section in the Onsets mode; with the \"Onsets\" snap, the wheel over the 3D view and ←/→ jump to the onsets")
    local_en = "You can keep editing during the analysis. It runs on this PC; the song is never sent over the internet"
    for name, st, time_en in [
        ("none", sep_status(), "Time: 15 to 30 seconds for tempo and structure. With onsets, about 1 minute in total for a 3-minute song if the component runs on the GPU, "
                               "or about 5–10 minutes just to split a 4-minute song on the CPU"),
        ("gpu", sep_status(installed=True, pack=sep_pack_info("cu128")),
         "Time: about 1 minute for a 3-minute song, through tempo, structure and onsets (the component on this PC runs on the GPU; splitting the song takes about 30 seconds)"),
        ("cpu", sep_status(installed=True, pack=sep_pack_info("cpu")),
         "Time: 15 to 30 seconds for tempo and structure. Onsets take longer, as splitting the song is slow (the component on this PC runs on the CPU: "
         "about 5–10 minutes just to split a 4-minute song)"),
    ]:
        sep_mock(ed, status=st)
        _load_media(ed, f"en_{name}.wav")
        _wait_ask(ed)
        d = _dialog(ed)
        t.eq(len(d["points"]), 6, f"{name}: 箇条の数")
        t.eq((d["points"][3], d["points"][-2], d["points"][-1]), (onset_en, time_en, local_en), f"{name}: 打点・時間の目安・編集できる旨")
        r = _onset_row(ed)
        t.eq((r["label"], r["btn"]), ("Also analyze onsets (your choice is kept for next time)", "About the component…"), f"{name}: チェック")
        if name == "none":
            t.eq(r["sep"], "⚠ Onset analysis needs the stem separation component. A window to install it appears after the structure analysis "
                           "(tempo and structure are analyzed even without it)", "インストールが要る旨（チェックの行）")
            click_sel(ed, "#anaAskOnset")
            t.eq(_onset_row(ed)["sep"], "⚠ Onset analysis needs the stem separation component to be installed", "外した時の注意")
            click_sel(ed, "#anaAskOnset")
        t.ok(not re.search(r"[぀-ゟ゠-ヺー-ヿ㐀-䶿一-鿿]", d["text"]), f"{name}: 日本語が残らない: {d['text']}")
        _press(ed, "later")
    t.no_errors()
