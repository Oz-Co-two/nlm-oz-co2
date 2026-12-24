"""曲をパートに分ける部品を入れる画面（js/onsets/sep-install-dialog.js・2026-12-13）。裏側（/__separator/*）の応答は偽物（tests/_lib/sepui_helpers.py）、
最後の 1 つだけ本物のテストのサーバー（入っていない・NLM_NO_NET＝入れると net）。
入口（メニュー・環境設定のボタン・部品が無い時は test_onsets.py）・入れる前（何に使うか・種類と大きさ・GPU の見分けとおすすめ・空き・置き場・ライセンス）・
入れる → 進み具合 → 済み・閉じても知らせる・止める → 続きから・エラーの種類の文・入っている時（消す・種類を変える・おすすめの更新）・
入れている間は打点の仕事を始めない・PC から読んだ字は textContent・ANP と共通の部品（ANP の場所の部品・消す／入れ替えの注意・ほかのアプリが使用中・
同じ部品がほかの場所にも・打点の仕事がほかのアプリを待つ段）。docs/開発メモ/打点.md「部品を入れる画面」「ANP と共通の部品」"""
import json
import os

from analysis_helpers import TEMPO_SAME, ana, ana_calls, ana_mock, click_sel
from e2e_helpers import wait_until
from nle_helpers import open_nle, take_errors
from onset_helpers import onset_on, to_onset
from sepui_helpers import (ANP_DIR, DIR, DLG, GPU_LOWMEM, GPU_NONE, open_from_menu, open_from_prefs, sep_calls, sep_click, sep_go, sep_job, sep_mock,
                           sep_pack_info, sep_phase, sep_status, sep_text, wait_closed, wait_phase, _sizes)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JA = json.load(open(os.path.join(ROOT, "lang", "ja.json"), encoding="utf-8"))


def _fmt(n):
    """sep-install-dialog.js の fmtBytes と同じ"""
    if n >= 1e9:
        return f"{n / 1e9:.1f} GB"
    if n >= 1e6:
        return f"{int(n / 1e6 + 0.5)} MB"
    return f"{int(n / 1e3 + 0.5)} KB"


def _rows(ed):
    """項目名 → 値（.siRow）"""
    return ed.js(f"Object.fromEntries([...document.querySelectorAll('{DLG} .siRow')].map(r=>[r.querySelector('.siK').textContent,r.querySelector('.siV').textContent]))")


def _btns(ed):
    return ed.js(f"[...document.querySelectorAll('{DLG} .siBtns button')].map(b=>b.id+(b.disabled?'(x)':'')+':'+b.textContent)")


def _toast(ed):
    return ed.js("(e=>e.style.display==='none'?'':e.textContent)(document.getElementById('errToast'))")


def _open(t):
    ed = open_nle(t, "basic")
    wait_until(ed, "!document.getElementById('bootCover')&&window._dbgApp.analysis().startBtn", label="起動")
    return ed


def _open_js(ed):
    """メニューの項目を JS で押して開く（同じ画面を何度も開き直す時用。本物のクリックは test_sep_before_install_menu）"""
    ed.js("document.querySelector('.mbMenu button[data-act=sepinstall]').click();true")
    wait_until(ed, f"!!document.querySelector('{DLG}')", label="部品を入れる画面")


def test_sep_before_install_menu(t):
    '''メニュー「環境設定」→「打点の解析の部品…」で開く。入れる前: 何に使うか・種類（GPU 版＝おすすめで既定・CPU 版）とダウンロード／入れた後の大きさ・
    GPU の見分けの理由・空き（要る量は選んだ種類）・置き場・取る物とライセンス（第三者のライセンスを開く）。CPU 版を選んで［インストール］→ 送るのは種類だけ・
    空きが足りない（disk-full）の文。Esc で閉じる'''
    ed = _open(t)
    sep_mock(ed, status=sep_status(), install={"ok": False, "error": "disk-full"})
    ed.js("window.__helpCalls=[];(of=>{window.fetch=async(u,o)=>{ if(String(u).includes('__help/')) window.__helpCalls.push({u:String(u),b:JSON.parse(o.body)}); return of(u,o); };})(window.fetch.bind(window));true")
    open_from_menu(ed)
    wait_phase(ed, "choose")
    t.eq(ed.js(f"document.querySelector('{DLG}').dataset.sel"), "gpu", "GPU のある PC の既定は GPU 版（おすすめ）")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siLead')"), False, "メニューから開いた時は「まだ使えません」の頭の文を出さない")
    sz = _sizes()
    heads = ed.js(f"[...document.querySelectorAll('{DLG} .siVarHead')].map(e=>e.textContent)")
    t.eq(heads, ["GPU 版（NVIDIA・CUDA 12.8）おすすめ", "CPU 版"], "種類（GPU 版におすすめの印）")
    t.eq(ed.js(f"[...document.querySelectorAll('{DLG} .siVarSz')].map(e=>e.textContent)"),
         [f"ダウンロード 約 {_fmt(sz['cu128']['download'])}・インストールした後 約 {_fmt(sz['cu128']['install'])}",
          f"ダウンロード 約 {_fmt(sz['cpu']['download'])}・インストールした後 約 {_fmt(sz['cpu']['install'])}"], "種類ごとの大きさ")
    rows = _rows(ed)
    t.eq(rows["この PC の GPU"], "NVIDIA GeForce RTX 4070 で分けます（4 分の曲で 1 分ほど）", "GPU の見分けの理由")
    t.eq(rows["置き場の空き"], f"50.0 GB（要る量 約 {_fmt(sz['cu128']['need'])}）", "空きと要る量（GPU 版）")
    t.eq(rows["置き場"], DIR, "置き場")
    txt = sep_text(ed)
    for w in ("PyTorch と Demucs", "入れなくても、NLM はこれまでどおり使えます", "NLM が配る物ではありません", "ライセンスははっきりしません"):
        t.ok(w in txt, f"説明: {w}")
    sep_click(ed, "#siNotices")
    wait_until(ed, "window.__helpCalls.length===1", label="第三者のライセンスを開く")
    t.eq(ed.js("window.__helpCalls[0].b"), {"name": "notices"}, "送るのは文書の名前だけ")
    # CPU 版を選ぶ → 要る量が変わる → インストール
    sep_click(ed, ".siVar:nth-child(2)")
    t.eq(ed.js(f"document.querySelector('{DLG}').dataset.sel"), "cpu", "CPU 版を選んだ")
    t.eq(_rows(ed)["置き場の空き"], f"50.0 GB（要る量 約 {_fmt(sz['cpu']['need'])}）", "要る量は選んだ種類")
    t.eq(_btns(ed)[-1], "siInstall:インストール", "［インストール］")
    sep_click(ed, "#siInstall")
    wait_until(ed, f"!!document.querySelector('{DLG} .siErr')", label="失敗の文")
    t.eq([c["body"] for c in sep_calls(ed, "install")], [{"variant": "cpu"}], "送るのは種類だけ")
    t.eq(sep_text(ed, ".siErr"), f"空き容量が足りません（要る量 {_fmt(sz['cpu']['need'])}・空き 50.0 GB）。空きを作ってから、もう一度押してください", "空きが足りない")
    ed.key("Enter"); ed.wait(0.2)
    t.eq(len(sep_calls(ed, "install")), 1, "Enter ではボタンを押さない")
    ed.key("Escape")
    wait_closed(ed)
    t.no_errors()


def test_sep_no_gpu_and_pc_strings(t):
    '''GPU 版が使えない PC（メモリが少ない）: GPU 版は選べず理由を出し、既定は CPU 版。GPU の名前・置き場（PC から読んだ字）は textContent で出す
    （<img>・<b> を作らない）。GPU が無い PC は「NVIDIA の GPU が見つかりません」'''
    ed = _open(t)
    g = dict(GPU_LOWMEM, name='GT<img src=x onerror="window.__inj=1">')
    sep_mock(ed, status=sep_status(gpu=g, dir='C:\\x\\<b class="inj">y</b>'))
    _open_js(ed)
    wait_phase(ed, "choose")
    t.eq(ed.js(f"document.querySelector('{DLG}').dataset.sel"), "cpu", "既定は CPU 版")
    t.eq(ed.js(f"[...document.querySelectorAll('{DLG} input[name=siVar]')].map(r=>r.value+(r.disabled?'(x)':'')+(r.checked?'*':''))"), ["gpu(x)", "cpu*"],
         "GPU 版は選べない")
    no = sep_text(ed, ".siVarNo")
    t.eq(no, 'この PC では使えません: GT<img src=x onerror="window.__inj=1"> は GPU のメモリが少ない（2.0 GB・3 GB 以上が要る）→ CPU 版', "理由（字のまま）")
    t.eq(ed.js(f"[document.querySelectorAll('{DLG} img').length, document.querySelectorAll('{DLG} b.inj').length, window.__inj||0]"), [0, 0, 0],
         "PC から読んだ字は要素にならない")
    t.eq(_rows(ed)["置き場"], 'C:\\x\\<b class="inj">y</b>', "置き場も字のまま")
    ed.key("Escape"); wait_closed(ed)
    sep_mock(ed, status=sep_status(gpu=GPU_NONE))
    _open_js(ed)
    wait_phase(ed, "choose")
    t.eq(_rows(ed)["この PC の GPU"], "NVIDIA の GPU が見つかりません → CPU 版（4 分の曲で 5〜10 分ほどかかります）", "GPU が無い")
    t.no_errors()


def test_sep_install_progress_done(t):
    '''［インストール］→ 入れている間は段（n / 6 と段の名前）・進み具合のバー（全体の %）・その段の量・取っているファイルの名前を読み直すたびに書き換える →
    済んだら「入っています」と種類・動く所・版・大きさ・日時・置き場'''
    ed = _open(t)
    j1 = sep_job(stage="python", step=1, done=0, total=0, progress=0.05)
    j2 = sep_job(stage="download", step=2, progress=0.4, file="torch-2.11.0+cpu-cp314-cp314-win_amd64.whl")
    j3 = sep_job(stage="verify", step=6, done=0, total=0, progress=0.95)
    done = sep_status(installed=True, pack=sep_pack_info("cpu"), job=sep_job("done", stage="done", step=6, progress=1.0))
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), {"waitFor": "a", "then": sep_status(gpu=GPU_NONE, job=j2)},
                         {"waitFor": "b", "then": sep_status(gpu=GPU_NONE, job=j3)}, done],
             install=sep_status(gpu=GPU_NONE, job=j1))
    _open_js(ed)
    wait_phase(ed, "choose")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    t.eq(sep_text(ed, ".siStage"), "段 1 / 6: Python を準備しています", "段 1")
    t.eq(sep_text(ed, ".siNums"), "全体 5%", "量の無い段は全体の % だけ")
    t.eq(_btns(ed), ["siCancel:止める", "siClose:閉じる"], "［止める］［閉じる］")
    sep_go(ed, "a")
    wait_until(ed, f"document.querySelector('{DLG}').dataset.stage==='download'", label="段 2")
    t.eq(sep_text(ed, ".siStage"), "段 2 / 6: 部品をダウンロードしています（PyTorch・Demucs ほか）", "段 2")
    t.eq(sep_text(ed, ".siNums"), "全体 40%・この段 120 MB / 480 MB", "全体の % とその段の量")
    t.eq(sep_text(ed, ".siFile"), "torch-2.11.0+cpu-cp314-cp314-win_amd64.whl", "取っているファイル")
    t.eq(ed.js(f"document.querySelector('{DLG} .siBar i').style.width"), "40%", "バー")
    sep_go(ed, "b")
    wait_phase(ed, "installed", "済んだ")
    rows = _rows(ed)
    t.eq((rows["種類"], rows["動く所"], rows["版"], rows["大きさ"], rows["インストールした日時"], rows["置き場"]),
         ("CPU 版", "CPU（GPU は使いません）", "PyTorch 2.11.0+cpu・Demucs 4.1.0・重み htdemucs_ft・Python 3.14.11", "1.0 GB", "2026-12-13 12:00", DIR), "入っている部品")
    t.eq(_btns(ed), ["siRemove:消す", "siChange:種類を変える", "siClose:閉じる"], "おすすめの更新が無ければ［更新する］は無い")
    t.ok("インストールしました" not in _toast(ed), "開いている間は知らせを出さない（画面に出ている）")
    t.no_errors()


def test_sep_close_while_installing_notifies(t):
    '''入れている間に閉じても裏で続き、済んだら知らせる。失敗した時も知らせる（種類の文）'''
    ed = _open(t)
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), {"waitFor": "a", "then": sep_status(gpu=GPU_NONE, job=sep_job())},
                         sep_status(installed=True, pack=sep_pack_info("cpu"), job=sep_job("done", stage="done", progress=1.0))],
             install=sep_status(gpu=GPU_NONE, job=sep_job()))
    _open_js(ed)
    wait_phase(ed, "choose")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    sep_click(ed, "#siClose")
    wait_closed(ed)
    sep_go(ed, "a")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('曲をパートに分ける部品をインストールしました')", label="済んだ知らせ")
    # 入れ終わった＝曲があって打点のデータが無いので「今の曲の打点の解析を始めますか？」（2026-12-13・tests/e2e_nle/test_onset_flow.py）→ 今はしない
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-ana=onsetAsk]')", label="今の曲の打点の解析を始めますか")
    click_sel(ed, "#dirtyDlg[data-ana=onsetAsk] .ddBtns button[data-v=later]")
    wait_until(ed, "!document.querySelector('#dirtyDlg[data-ana=onsetAsk]')", label="閉じる")
    # 失敗
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), sep_status(gpu=GPU_NONE, job=sep_job()),
                         sep_status(gpu=GPU_NONE, job=sep_job("error", error="net.proxy"))], install=sep_status(gpu=GPU_NONE, job=sep_job()))
    _open_js(ed)
    wait_phase(ed, "choose")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    sep_click(ed, "#siClose")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('インストールできませんでした: プロキシの認証が要ります（407）')", label="失敗の知らせ")
    take_errors(ed, "インストールできませんでした")
    t.no_errors()


def test_sep_cancel_resume(t):
    '''入れている間に［止める］→ 止めた後は「止めました」の案内と取った量・［続きからインストール］（同じ種類で頼み直す＝済んだ所から続く）'''
    ed = _open(t)
    resume = {"variant": "cpu", "stage": "download", "downloaded": 2 * 10 ** 8, "total": 5 * 10 ** 8}
    stopped = sep_status(gpu=GPU_NONE, resume=resume, job=sep_job("error", error="cancelled"))
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), sep_status(gpu=GPU_NONE, job=sep_job()), {"waitFor": "c", "then": stopped}],
             install=sep_status(gpu=GPU_NONE, job=sep_job()), cancel={"ok": True})
    _open_js(ed)
    wait_phase(ed, "choose")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    sep_click(ed, "#siCancel")
    wait_until(ed, "window.__sep.calls.some(c=>c.act==='cancel')", label="止める")
    t.eq(_btns(ed)[0], "siCancel(x):止めています…", "押した後は［止めています…］")
    sep_go(ed, "c")
    wait_phase(ed, "choose", "止めた後")
    t.eq(sep_text(ed, ".siNoteBox"), "インストールを止めました。［続きからインストール］で、済んだ所から続けます", "止めた案内（失敗の赤ではない）")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siErr')"), False, "赤い失敗は出さない")
    t.eq(sep_text(ed, ".siResume"), "途中までインストールしてあります（CPU 版・ダウンロード 200 MB / 500 MB）。［続きからインストール］で、済んだ所から続けます。", "取った量")
    t.eq(_btns(ed), ["siRemove:取ってある物を消す", "siClose:閉じる", "siInstall:続きからインストール"], "［続きからインストール］")
    sep_mock(ed, status=sep_status(gpu=GPU_NONE, job=sep_job()), install=sep_status(gpu=GPU_NONE, job=sep_job()))
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    t.eq([c["body"] for c in sep_calls(ed, "install")], [{"variant": "cpu"}], "同じ種類で頼み直す")
    t.no_errors()


# 失敗の種類 → 文（ja.json のキー）。disk-full・no-gpu は差し込みあり
ERR_KEYS = {"net": "sep.err.net", "net.cert": "sep.err.net.cert", "net.proxy": "sep.err.net.proxy", "net.gone": "sep.err.net.gone",
            "path-too-long": "sep.err.pathLong", "hash-mismatch": "sep.err.hash", "busy": "sep.err.busy", "bad-variant": "sep.err.badVariant",
            "python-failed": "sep.err.python", "pip-failed": "sep.err.pip", "remove-failed": "sep.err.remove", "bad-request": "sep.err.badRequest",
            "unavailable": "sep.err.unavailable"}


def test_sep_error_texts(t):
    '''入れる仕事の失敗（job.error）は種類ごとに訳した文（開発メモの一覧すべて）。verify-failed の vcredist の手がかり・空き（要る量と空き）・
    GPU 版が使えない（理由）・知らない種類（種類のまま）・記録用の詳しい文（英語・textContent）。頼んだ時の失敗（{ok:false}）も同じ文'''
    ed = _open(t)

    def err_of(job=None, **kw):
        sep_mock(ed, status=sep_status(gpu=GPU_NONE, job=job, **kw))
        _open_js(ed)
        wait_phase(ed, "choose")
        s = ed.js(f"(e=>e?e.firstChild.textContent:null)(document.querySelector('{DLG} .siErr'))")
        ed.key("Escape"); wait_closed(ed)
        return s

    for code, key in ERR_KEYS.items():
        t.eq(err_of(sep_job("error", error=code)), JA[key], f"{code}")
    t.ok(JA["sep.err.net.cert"].find("証明書") > 0 and "Windows の証明書の置き場" in JA["sep.err.net.cert"], "証明書は中継ソフトの案内")
    t.eq(err_of(sep_job("error", error="verify-failed", hint="vcredist")), JA["sep.err.verify"] + JA["sep.err.vcredist"], "verify-failed＋Visual C++ の手がかり")
    t.eq(err_of(sep_job("error", error="verify-failed")), JA["sep.err.verify"], "手がかりが無ければ付けない")
    need = _sizes()["cpu"]["need"]
    t.eq(err_of(sep_job("error", error="disk-full"), free=3 * 10 ** 8),
         JA["sep.err.diskFull"].replace("{need}", _fmt(need)).replace("{free}", "300 MB"), "空き")
    t.eq(err_of(sep_job("error", error="failed")), JA["sep.err.other"].replace("{code}", "failed"), "思わぬ失敗")
    t.eq(err_of(sep_job("error", error="weird-kind")), JA["sep.err.other"].replace("{code}", "weird-kind"), "知らない種類は種類のまま")
    # 記録用の詳しい文（英語）は字のまま
    sep_mock(ed, status=sep_status(gpu=GPU_NONE, job=sep_job("error", error="pip-failed", detail="pip exit 1 <script>x</script>")))
    _open_js(ed); wait_phase(ed, "choose")
    t.eq(ed.js(f"[document.querySelector('{DLG} .siDetail summary').textContent, document.querySelector('{DLG} .siDetail pre').textContent,"
               f" document.querySelectorAll('{DLG} script').length]"), ["記録用の詳しい文（英語）", "pip exit 1 <script>x</script>", 0], "詳しい文")
    ed.key("Escape"); wait_closed(ed)
    # 頼んだ時の失敗: GPU 版が使えない（no-gpu＝理由つき）・通信の失敗・口が無い（古いサーバー）
    # （画面は GPU 版が使えない PC では GPU 版を選ばせない＝ここは見分けた後に答えが変わった時の形: おすすめは GPU 版・理由はメモリが少ない）
    sep_mock(ed, status=sep_status(gpu=dict(GPU_LOWMEM, recommend="cu128")), install={"ok": False, "error": "no-gpu"})
    _open_js(ed); wait_phase(ed, "choose")
    t.eq(ed.js(f"document.querySelector('{DLG}').dataset.sel"), "gpu", "GPU 版を選んでいる")
    sep_click(ed, "#siInstall")
    wait_until(ed, f"!!document.querySelector('{DLG} .siErr')", label="no-gpu")
    t.eq(sep_text(ed, ".siErr"), "この PC では GPU 版を使えません（NVIDIA GeForce GT 1030 は GPU のメモリが少ない（2.0 GB・3 GB 以上が要る）→ CPU 版）。CPU 版を選んでください",
         "no-gpu は理由つき")
    ed.key("Escape"); wait_closed(ed)
    sep_mock(ed, status={"netErr": True})
    _open_js(ed); wait_phase(ed, "fail")
    t.eq(sep_text(ed, ".siErr"), "部品の状態を読めませんでした: NLM の中のサーバーとつながりませんでした", "状態を読めない")
    ed.key("Escape"); wait_closed(ed)
    sep_mock(ed, status={"http": 404, "body": {"ok": False, "error": "unknown endpoint"}})
    _open_js(ed); wait_phase(ed, "fail")
    t.eq(sep_text(ed, ".siErr"), "部品の状態を読めませんでした: " + JA["sep.err.noApi"], "口が無い")
    ed.key("Escape"); wait_closed(ed)
    t.no_errors()


def test_sep_installed_update_change_remove(t):
    '''入っている時: GPU で動く（GPU の名前）・GPU を使えない警告・おすすめの更新（変わる部品と量・［更新する］＝同じ種類で頼む）・［種類を変える］（今の種類は
    選べない・［この種類に入れ替える］・［戻る］）・［消す］（確かめ・Esc は確かめだけ閉じる・消し終わるまで待つ間の表示・消した後は入れる前の画面）'''
    ed = _open(t)
    st = sep_status(installed=True, stage="recommended", pack=sep_pack_info("cu128", gpu_name="NVIDIA GeForce RTX 4070", size=5 * 10 ** 9),
                    update_bytes=3 * 10 ** 6, warnings=["torchVer"],
                    changes=[{"name": "numpy", "have": "2.5.3", "want": "2.5.4", "why": "diff", "required": False, "size": 3 * 10 ** 6}])
    sep_mock(ed, status=st, install=sep_status(job=sep_job(variant="cu128")))
    _open_js(ed)
    wait_phase(ed, "installed")
    rows = _rows(ed)
    t.eq((rows["種類"], rows["動く所"], rows["大きさ"]), ("GPU 版（NVIDIA・CUDA 12.8）", "GPU（NVIDIA GeForce RTX 4070）", "5.0 GB"), "GPU で動く")
    t.eq(sep_text(ed, ".siWarn"), JA["sep.w.torchVer"], "警告")
    t.eq(sep_text(ed, ".siUpd"), "おすすめの更新があります（今のままでも使えます・ダウンロード 約 3 MB）\nnumpy: 2.5.3 → 2.5.4", "おすすめの更新")
    t.eq(_btns(ed), ["siRemove:消す", "siChange:種類を変える", "siClose:閉じる", "siUpdate:更新する"], "ボタン")
    sep_click(ed, "#siUpdate")
    wait_phase(ed, "installing")
    t.eq([c["body"] for c in sep_calls(ed, "install")], [{"variant": "gpu"}], "更新は同じ種類（GPU 版）で頼む")
    sep_click(ed, "#siClose"); wait_closed(ed)
    # 種類を変える
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128", gpu_name="X")), install=sep_status(job=sep_job()))
    _open_js(ed); wait_phase(ed, "installed")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siWarn')"), False, "警告が無ければ出さない")
    sep_click(ed, "#siChange")
    wait_phase(ed, "choose")
    t.eq(sep_text(ed, ".siTitle"), "曲をパートに分ける部品の種類を変える", "題")
    t.eq(ed.js(f"[...document.querySelectorAll('{DLG} input[name=siVar]')].map(r=>r.value+(r.disabled?'(x)':'')+(r.checked?'*':''))"), ["gpu(x)", "cpu*"],
         "今の種類（GPU 版）は選べない・CPU 版を選ぶ")
    t.ok("今の種類" in sep_text(ed, ".siVar"), "今の種類の印")
    t.eq(_btns(ed), ["siBack:戻る", "siClose:閉じる", "siInstall:この種類に入れ替える"], "ボタン")
    sep_click(ed, "#siBack")
    wait_phase(ed, "installed", "［戻る］")
    sep_click(ed, "#siChange"); wait_phase(ed, "choose")
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    t.eq([c["body"] for c in sep_calls(ed, "install")], [{"variant": "cpu"}], "CPU 版へ入れ替え")
    sep_click(ed, "#siClose"); wait_closed(ed)
    # 消す
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cpu")), remove={"waitFor": "rm", "then": sep_status()})
    _open_js(ed); wait_phase(ed, "installed")
    sep_click(ed, "#siRemove")
    t.eq(sep_text(ed, ".siAsk").split("\n")[0], "部品を消しますか？（約 1.0 GB。消した後は打点の解析を使えません。もう一度使う時はダウンロードし直します。分けた音・拾った打点の控えは消しません）",
         "消す前の確かめ")
    ed.key("Escape"); ed.wait(0.2)
    t.eq((sep_phase(ed), ed.js(f"!!document.querySelector('{DLG} .siAsk')")), ("installed", False), "Esc は確かめだけ閉じる")
    sep_click(ed, "#siRemove"); sep_click(ed, "#siRemoveYes")
    wait_phase(ed, "removing")
    t.ok(ed.js(f"!!document.querySelector('{DLG} .siBar.busy')"), "消している間の表示（往復する帯）")
    t.ok("消し終わるまで数十秒" in sep_text(ed), "時間がかかる旨")
    sep_go(ed, "rm")
    wait_phase(ed, "choose", "消した後")
    t.eq(sep_text(ed, ".siNoteBox"), "部品を消しました。", "消した知らせ")
    t.eq(len(sep_calls(ed, "remove")), 1, "消すのは 1 回")
    t.no_errors()


def test_sep_busy_blocks_onsets(t):
    '''部品をインストールしている間（busy.installing）は打点の仕事を始めない: 打点モードの中身は［🧩 インストールの進み具合…］（［打点を解析］は出さない）・
    右クリックの「打点を解析」・曲の解析の続きのどちらも短い知らせだけ（打点の仕事を頼まない・構成の結果はそのまま）'''
    from onset_helpers import ons, oscr
    ed = _open(t)
    click_sel(ed, "#nodeKeys .mkFold")
    onset_on(ed)
    sep_mock(ed, status=sep_status(job=sep_job()))
    ana_mock(ed, tempo=TEMPO_SAME, req_onsets={"ok": True, "job": "o1"})
    to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().empty==='installing'", label="入れている途中の中身")
    t.eq((ons(ed)["startBtn"], ons(ed)["sepBtn"]), (False, True), "［打点を解析］は出さず、進み具合のボタン")
    s = oscr(ed)   # 中身の箱（左寄せ）にも、右上にたたんだ早見表にも当たらない所（区間の行の高さ）
    ed.click(s["left"] + s["w"] * 0.75, s["reg"], button="right")
    wait_until(ed, "[...document.querySelectorAll('#ctxmenu > button')].some(b=>b.textContent==='打点を解析')", label="右クリックのメニュー")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent==='打点を解析').click();true")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('インストールしている間は、打点を解析できません')", label="短い知らせ")
    t.eq(len(ana_calls(ed, "onsets")), 0, "打点の仕事を頼まない")
    t.eq(ed.js(f"!!document.querySelector('{DLG}')"), False, "部品を入れる画面は出さない")
    ed.js("(e=>{e.style.display='none';e.textContent='';})(document.getElementById('errToast'));true")
    from onset_helpers import to_nle
    to_nle(ed)
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, "(a=>!a.running&&a.labels.length===4)(window._dbgApp.analysis())&&document.getElementById('errToast').textContent.includes('インストールしている間は')",
               label="解析の続きも短い知らせ")
    t.eq(len(ana_calls(ed, "onsets")), 0, "解析の続きでも頼まない")
    take_errors(ed, "インストールしている間は")
    t.no_errors()


def test_sep_settings_button_real_server(t):
    '''環境設定の［打点の解析の部品…］で、環境設定の上に開く。応答は本物のテストのサーバー（入っていない・置き場はテストのデータフォルダの
    plugins/separator・NLM_NO_NET＝CPU 版を入れると net の文）。Esc で閉じると環境設定に戻る'''
    ed = _open(t)
    click_sel(ed, "#mbSettings")
    click_sel(ed, ".mbMenu button[data-act=settings]")
    wait_until(ed, "document.getElementById('settingsBg').style.display==='flex'", label="環境設定")
    click_sel(ed, "#settingsBox .setTab[data-tab=app]")
    open_from_prefs(ed)
    wait_phase(ed, "choose")
    t.ok(ed.js(f"(d=>{{const r=d.getBoundingClientRect(); return d.contains(document.elementFromPoint(r.left+r.width/2,r.top+20));}})(document.querySelector('{DLG}'))"),
         "環境設定の上に出る")
    want = os.path.normcase(os.path.abspath(os.path.join(ed.data_dir, "plugins", "separator")))
    t.eq(os.path.normcase(_rows(ed)["置き場"]), want, "置き場（テストのデータフォルダ）")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siLead')"), False, "環境設定から開いた時は頭の文を出さない")
    sep_click(ed, ".siVar:nth-child(2)")
    sep_click(ed, "#siInstall")
    wait_until(ed, f"!!document.querySelector('{DLG} .siErr')", label="入れられない")
    t.eq(sep_text(ed, ".siErr"), JA["sep.err.net"], "NLM_NO_NET＝net")
    ed.key("Escape"); wait_closed(ed)
    t.eq(ed.js("document.getElementById('settingsBg').style.display"), "flex", "環境設定はそのまま")
    click_sel(ed, "#settingsClose")
    t.no_errors()


# ---- ANP と共通の部品（2026-12-13・docs/開発メモ/打点.md「ANP と共通の部品」） ----

def test_sep_shared_anp(t):
    '''ANP の場所の部品を使っている時: 「ANP（Auto Note Plotter）で入れた部品を使っています」・ANP と共通の注意・置き場は ANP の場所。消す前の確かめに
    「ANP でも使えなくなります」・種類を変える時に「ANP の部品も入れ替わります」。ほかのアプリが使っている間（busy.other）はその旨と、頼んだ時の pack-busy の文
    （どのアプリか）'''
    ed = _open(t)
    shared = {"app": "anp", "via": "anp"}
    st = sep_status(installed=True, pack=sep_pack_info("cpu"), dir=ANP_DIR, shared=shared, anp_uses=True)
    sep_mock(ed, status=st, install=sep_status(job=sep_job()))
    _open_js(ed)
    wait_phase(ed, "installed")
    t.eq(sep_text(ed, ".siShared"), JA["sep.sharedIn"].replace("{app}", JA["sep.app.anp"]), "ANP で入れた部品を使っている")
    t.eq(sep_text(ed, ".siShareNote"), JA["sep.shareNote"], "ANP と共通の注意")
    t.eq(_rows(ed)["置き場"], ANP_DIR, "置き場は ANP の場所")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siOther')||!!document.querySelector('{DLG} .siDup')"), False, "使用中・ほかの場所の部品は無い")
    sep_click(ed, "#siRemove")
    t.eq(sep_text(ed, ".siAskShare"), JA["sep.askShare"], "消す前の確かめに ANP の注意")
    ed.key("Escape"); ed.wait(0.2)
    sep_click(ed, "#siChange")
    wait_phase(ed, "choose")
    t.eq(sep_text(ed, ".siShareNote"), JA["sep.changeShare"], "種類を変える時の ANP の注意")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siShared')"), False, "種類を変える画面には ANP で入れた旨を重ねない")
    sep_click(ed, "#siClose"); wait_closed(ed)
    # ほかのアプリが使っている（busy.other）→ その旨・頼むと pack-busy
    busy = sep_status(installed=True, pack=sep_pack_info("cpu"), dir=ANP_DIR, shared=shared, anp_uses=True, other={"app": "anp", "what": "separate"})
    sep_mock(ed, status=busy, remove={"ok": False, "error": "pack-busy"})
    _open_js(ed)
    wait_phase(ed, "installed")
    t.eq(sep_text(ed, ".siOther"), JA["sep.otherBusy"].replace("{app}", JA["sep.app.anp"]).replace("{what}", JA["sep.what.separate"]),
         "ほかのアプリが使っている")
    sep_click(ed, "#siRemove"); sep_click(ed, "#siRemoveYes")
    wait_until(ed, f"!!document.querySelector('{DLG} .siErr')", label="消せない")
    t.eq(sep_text(ed, ".siErr"), JA["sep.err.packBusy"].replace("{app}", JA["sep.app.anp"]), "pack-busy の文（どのアプリか）")
    t.eq(sep_phase(ed), "installed", "部品はそのまま")
    sep_click(ed, "#siClose"); wait_closed(ed)
    # 知らないアプリ・別の場所の NLM
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cpu"), shared={"app": "other", "via": "pointer"},
                                   other={"app": "other", "what": "install"}))
    _open_js(ed)
    wait_phase(ed, "installed")
    t.eq((sep_text(ed, ".siShared"), ed.js(f"!!document.querySelector('{DLG} .siShareNote')")),
         (JA["sep.sharedIn"].replace("{app}", JA["sep.app.other"]), False), "知らないアプリ（ANP と共通の注意は出さない）")
    t.ok(JA["sep.what.install"] in sep_text(ed, ".siOther"), "何をしているか")
    sep_click(ed, "#siClose"); wait_closed(ed)
    t.no_errors()


def test_sep_shared_duplicates(t):
    '''同じ部品がほかの場所にもある（others）: 入っている時は場所と大きさの一覧と「この NLM の部品を消すと、NLM はほかの場所の部品を使います」・消す前の確かめは
    「消した後は ANP の部品を使います」。NLM の入れかけ＋ANP の部品は［取ってある物を消す］の案内。場所（PC の字）は textContent'''
    ed = _open(t)
    others = [{"app": "anp", "mine": False, "dir": ANP_DIR, "size": 1_038_005_417}]
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cpu"), others=others))
    _open_js(ed)
    wait_phase(ed, "installed")
    dup = sep_text(ed, ".siDup").split("\n")
    t.eq(dup, [JA["sep.dupHead"], JA["sep.dupItem"].replace("{app}", JA["sep.app.anp"]).replace("{size}", "1.0 GB").replace("{dir}", ANP_DIR),
               JA["sep.dupHintOwn"]], "ほかの場所の部品（場所・大きさ・案内）")
    sep_click(ed, "#siRemove")
    t.eq(sep_text(ed, ".siAsk").split("\n")[0], JA["sep.askRemoveFb"].replace("{size}", "1.0 GB").replace("{app}", JA["sep.app.anp"]),
         "消した後は ANP の部品を使う")
    t.eq(ed.js(f"!!document.querySelector('{DLG} .siAskShare')"), False, "ANP はこの部品を使っていない（注意は出さない）")
    ed.key("Escape"); ed.wait(0.2)
    sep_click(ed, "#siClose"); wait_closed(ed)
    # NLM の入れかけ＋ANP の部品・PC の字は textContent
    bad = "D:\\x<img src=x onerror=\"window.__sepXss=1\"><b>B</b>"
    sep_mock(ed, status=sep_status(resume={"variant": "cpu", "stage": "download", "downloaded": 10 ** 8, "total": 5 * 10 ** 8},
                                   others=[{"app": "anp", "mine": False, "dir": bad, "size": None},
                                           {"app": "nlm", "mine": False, "dir": "E:\\NLM2\\plugins\\separator", "size": 2 * 10 ** 9}]))
    _open_js(ed)
    wait_phase(ed, "choose")
    dup = sep_text(ed, ".siDup").split("\n")
    t.eq(dup[1:], [JA["sep.dupItem"].replace("{app}", JA["sep.app.anp"]).replace("{size}", "?").replace("{dir}", bad),
                   JA["sep.dupItem"].replace("{app}", JA["sep.app.nlm"]).replace("{size}", "2.0 GB").replace("{dir}", "E:\\NLM2\\plugins\\separator"),
                   JA["sep.dupHintHalf"]], "入れかけの時の案内・別の場所の NLM")
    t.eq(ed.js(f"[...document.querySelectorAll('{DLG} .siDup img, {DLG} .siDup b')].length + (window.__sepXss?1:0)"), 0, "PC の字は要素にならない")
    t.ok("siRemove:" + JA["sep.removeHalf"] in _btns(ed), "［取ってある物を消す］がある")
    sep_click(ed, "#siClose"); wait_closed(ed)
    t.no_errors()


def test_sep_onsets_wait_other_app(t):
    '''打点の仕事が、ほかのアプリが部品を使い終わるのを待っている（step wait）: 帯の知らせは「ほかのアプリを待っています」・［やめる］で取り消せる'''
    ed = _open(t)
    onset_on(ed)
    wait = {"ok": True, "state": "running", "stage": "onsets", "progress": 0.02, "step": "wait", "result": None, "error": None}
    ana_mock(ed, tempo=TEMPO_SAME, req_onsets={"ok": True, "job": "o1"}, status_o1=[wait])
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, "(a=>a.running&&a.running.step==='wait'&&a.msg.includes(%s))(window._dbgApp.analysis())" % json.dumps(JA["ana.st.sepWait"]),
               label="待っている段")
    t.eq(ana(ed)["msg"], JA["ana.runOn"] + " " + JA["ana.st.sepWait"] + JA["ana.cancelBtn"], "帯の知らせ")
    click_sel(ed, "#anaMsg .amBtn")
    wait_until(ed, "!window._dbgApp.analysis().running", label="取り消し")
    t.eq(len(ana_calls(ed, "cancel")), 1, "打点の仕事を取り消す")
    t.no_errors()
