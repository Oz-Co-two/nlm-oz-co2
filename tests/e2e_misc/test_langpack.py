"""言語パック（環境設定の「言語 / Language」の選び・［言語パック…］の窓・起動の頭の訳）。サーバーは langpack.py・serve.py の /__lang/*。
テストのサーバーは「自動」＝日本語（tools/cdp.py の NLM_OS_LANG=ja）。入れたパックはテストのデータフォルダの lang/ に書かれる＝終わりに消す。
ファイルの選択（showOpenFilePicker）はページ内で偽物にする（中身は JS で作る）"""
import json
from contextlib import contextmanager
from pathlib import Path

from misc_helpers import click_sel, close_prefs, fresh_page, open_prefs, prefs_tab, reload_keep, wait_mirrored, wait_until, clean_prefs

PICK_JS = r"""((name, text)=>{ window.__lpPick=new File([text],name,{type:'application/json'});
  window.showOpenFilePicker=async()=>{ const f=window.__lpPick; if(!f) throw new DOMException('cancel','AbortError'); return [{kind:'file',name:f.name,getFile:async()=>f}]; };
  return true; })"""


@contextmanager
def lang_page(t):
    """新しいページ（自動＝日本語）。終わったら（失敗しても）入れたパックを消し、設定を初回起動時の状態へ戻す"""
    ed = fresh_page(t)
    try:
        yield ed
    finally:
        for p in (Path(ed.data_dir) / "lang").glob("*.json"):
            try:
                p.unlink()
            except OSError:
                pass
        try:
            clean_prefs(ed)
        except Exception:
            pass


def _pick(ed, name, obj):
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    ed.js(f"{PICK_JS}({json.dumps(name)},{json.dumps(text, ensure_ascii=False)})")


def _open_dlg(ed):
    open_prefs(ed)
    prefs_tab(ed, "app")
    click_sel(ed, "#langPackBtn", "言語パック…")
    wait_until(ed, "(window._dbgApp.lang().dlg||{}).list", label="言語パックの窓と一覧")


def _rows(ed):
    return ed.js("[...document.querySelectorAll('#dirtyDlg[data-dlg=langpack] .lpList tr[data-code]')].map(r=>[...r.cells].map(c=>c.textContent))")


def test_langpack_auto_and_select(t):
    '''設定に言語が無い＝自動（Windows の表示言語。テストは日本語）。選びは 自動（Windows の表示言語: 日本語）・日本語・English。
    English を選ぶと読み込み直さずに英語・自動に戻すと日本語（bsnm_lang='auto'）。exe のダイアログと同じ決め方（サーバーが決める）'''
    with lang_page(t) as ed:
        L = ed.js("window._dbgApp.lang()")
        t.eq((L["code"], L["setting"], L["os"], L["boot"]), ("ja", "auto", "ja", True), "自動＝日本語・起動の頭で辞書を読めた")
        t.eq(ed.js("localStorage.getItem('bsnm_lang')"), None, "初期値に言語は無い（settings.default.json）")
        opts = ed.js("[...document.getElementById('langSel').options].map(o=>[o.value,o.textContent])")
        t.eq(opts, [["auto", "自動（Windows の表示言語: 日本語）"], ["ja", "日本語"], ["en", "English"]], "選び")
        t.eq(ed.js("document.getElementById('langSel').value"), "auto", "自動を選んでいる")
        open_prefs(ed)
        ed.js("(()=>{const s=document.getElementById('langSel'); s.value='en'; s.dispatchEvent(new Event('change')); return 1})()")
        wait_until(ed, "document.getElementById('mbSettings').textContent==='Preferences'", label="英語に切り替わる")
        t.eq(ed.js("localStorage.getItem('bsnm_lang')"), "en", "保存")
        t.eq(ed.js("document.getElementById('langSel').options[0].textContent"), "Auto (Windows display language: 日本語)", "自動の選びも英語（言語の名前はその言語の字）")
        ed.js("(()=>{const s=document.getElementById('langSel'); s.value='auto'; s.dispatchEvent(new Event('change')); return 1})()")
        wait_until(ed, "document.getElementById('mbSettings').textContent==='環境設定'", label="自動（日本語）に戻る")
        t.eq(ed.js("localStorage.getItem('bsnm_lang')"), "auto", "自動は 'auto' で保存")
        t.no_errors()


def test_langpack_first_paint_translated(t):
    '''最初の画面の前に訳を読む: English を選んで開き直すと、モジュールが動き終わった時（DOMContentLoaded・起動中の覆いを外す前）には
    もうメニュー・環境設定の文が英語（js/i18n-boot.js が同期で読んだ辞書を editor-app.js がすぐ当てる＝日本語が一瞬出てから英語に変わらない）'''
    with lang_page(t) as ed:
        ed.js("localStorage.setItem('bsnm_lang','en');true")
        wait_mirrored(ed, "bsnm_lang")
        sid = ed.call("Page.addScriptToEvaluateOnNewDocument", source="""document.addEventListener('DOMContentLoaded',()=>{
          window.__dcl={menu:(document.getElementById('mbSettings')||{}).textContent, h2:(document.querySelector('#settingsBox h2')||{}).textContent,
            cover:!!document.getElementById('bootCover'), boot:!!(window.__nlmI18n&&window.__nlmI18n.ok), lang:window.__nlmI18n&&window.__nlmI18n.lang}; },{once:true});""")
        try:
            reload_keep(ed)
            dcl = ed.js("window.__dcl")
            t.eq(dcl, {"menu": "Preferences", "h2": "Preferences", "cover": True, "boot": True, "lang": "en"}, "覆いを外す前に英語")
        finally:
            ed.call("Page.removeScriptToEvaluateOnNewDocument", identifier=sid["identifier"])
        t.no_errors()


def test_langpack_install_third_language(t):
    '''言語パックをインストール→「「名前」（記号）をインストールしました（訳した数 n／全部 m）。この言語に切り替えますか？」→［切り替える］で
    パックの言語になる（足りない訳は英語・'<' を含む訳は捨てる）。一覧の名前・作者（パック由来の字）は文字のまま出す（HTML として読まない）。
    選びにパックが「名前（n／m）」で出る・開き直しても残る'''
    with lang_page(t) as ed:
        evil = "&lt;img src=x onerror=window.__pwn=1&gt; Testish"
        pack = {"lang.name": evil, "lang.author": "Tester \"&' x", "lang.for": "v9.9.9-oz",
                "menu.settings": "Einstellungen-xx", "lp.title": "Sprachpakete-xx", "set.lang": "Sprache-xx", "bad": "<i>x</i>", "ui.close": "<b>x</b>"}
        _open_dlg(ed)
        rows = _rows(ed)
        t.eq([r[:2] for r in rows], [["日本語", "ja"], ["English", "en"]], "最初は日本語と English")
        t.eq(rows[1][2], rows[0][2], "English は全部を訳している")
        _pick(ed, "xx-test.json", pack)
        click_sel(ed, "#lpInstall", "言語パックをインストール…")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=langpack] .lpAsk')", label="切り替えるか聞く")
        ask = ed.js("document.querySelector('#dirtyDlg[data-dlg=langpack] .lpAsk').textContent")
        total = ed.js("window._dbgApp.lang().dlg.list[0].total")
        t.ok(f"「{evil}」（xx-test）をインストールしました（訳した数 3／全部 {total}）。" in ask and "使えない訳 2 個は読み飛ばします" in ask
             and "この言語に切り替えますか？" in ask, f"聞く文: {ask}")
        row = next(r for r in _rows(ed) if r[1] == "xx-test")
        t.eq((row[0], row[2], row[3], row[4]), (evil, f"3 / {total}", "Tester \"&' x", "v9.9.9-oz"), "一覧の名前・作者は文字のまま")
        t.ok("使えない訳 2 個を読み飛ばし" in row[5] and "入れた物" in row[5], f"場所と捨てた数: {row[5]}")
        t.eq(ed.js("!!window.__pwn||!!document.querySelector('#dirtyDlg img')"), False, "パックの字が HTML として動かない")
        t.ok(ed.js("[...document.getElementById('langSel').options].some(o=>o.value==='xx-test'&&o.textContent.endsWith('（3／'+%d+'）'))" % total),
             "選びに「名前（3／全部）」")
        click_sel(ed, "#lpAskYes", "切り替える")
        wait_until(ed, "document.getElementById('mbSettings').textContent==='Einstellungen-xx'", label="パックの言語に切り替わる")
        t.eq(ed.js("[window._dbgApp.lang().code, localStorage.getItem('bsnm_lang'), document.getElementById('langSel').value]"),
             ["xx-test", "xx-test", "xx-test"], "今の言語・設定・選び")
        t.eq(ed.js("document.getElementById('mFileBtn').textContent"), "File", "パックに無い訳は英語")
        wait_until(ed, "document.querySelector('#dirtyDlg[data-dlg=langpack] .lpTitle').textContent==='Sprachpakete-xx'", label="窓も今の言語で作り直す")
        wait_until(ed, "document.querySelector('#dirtyDlg[data-dlg=langpack] .lpList tr.on')?.dataset.code==='xx-test'", label="一覧の今の言語の印")
        t.eq(ed.js("document.getElementById('lpClose').textContent"), "Close", "'<' を含む訳は捨てて英語")
        ed.key("Escape")
        wait_until(ed, "!document.querySelector('#dirtyDlg[data-dlg=langpack]')", label="窓を閉じる")
        t.eq(ed.js("document.getElementById('settingsBg').style.display"), "flex", "Esc は言語パックの窓だけを閉じる")
        close_prefs(ed)
        wait_mirrored(ed, "bsnm_lang")
        reload_keep(ed)
        t.eq(ed.js("[window._dbgApp.lang().code, document.getElementById('mbSettings').textContent]"), ["xx-test", "Einstellungen-xx"], "開き直しても残る")
        (Path(ed.data_dir) / "lang" / "xx-test.json").unlink()
        reload_keep(ed)
        t.eq(ed.js("[window._dbgApp.lang().code, document.getElementById('langSel').value, document.getElementById('mbSettings').textContent]"),
             ["ja", "auto", "環境設定"], "パックが無くなったら自動へ（設定はそのまま）")
        t.eq(ed.js("localStorage.getItem('bsnm_lang')"), "xx-test", "設定は書き換えない（パックを戻せば使われる）")
        t.no_errors()


def test_langpack_reword_and_errors(t):
    '''ja.json を入れると日本語の文を言い換えられる（今の言語なので聞かずに訳し直す）。名前の形・中身が違うファイルは断って理由を出す。
    ひな形を書き出す（template.<今の言語>.json）・パックのフォルダを開く（テストでは開かずに応答だけ）'''
    with lang_page(t) as ed:
        _open_dlg(ed)
        _pick(ed, "ja.json", {"menu.settings": "せってい（言い換え）"})
        click_sel(ed, "#lpInstall", "言語パックをインストール…")
        wait_until(ed, "document.getElementById('mbSettings').textContent==='せってい（言い換え）'", label="日本語の言い換え")
        t.ok("今の言語のパックなので、訳し直しました。" in ed.js("document.querySelector('#dirtyDlg .lpAsk').textContent"), "聞かずに訳し直す")
        t.eq(ed.js("localStorage.getItem('bsnm_lang')"), None, "設定は自動のまま")
        row = next(r for r in _rows(ed) if r[1] == "ja")
        t.ok("同梱＋入れた物" in row[5], f"日本語は同梱＋入れた物: {row[5]}")
        for name, text, want in (("template.ja.json", "{}", "ファイルの名前は、言語を表す英数字の名前にしてください"),
                                 ("fr.json", "{not json", "中身が JSON の形ではありません"),
                                 ("fr.json", json.dumps({"zz.none": "x"}), "このアプリの訳が 1 つも入っていません")):
            _pick(ed, name, text)
            click_sel(ed, "#lpInstall", "言語パックをインストール…")
            wait_until(ed, f"(document.querySelector('#dirtyDlg .lpMsg.bad')||{{}}).textContent?.startsWith({json.dumps(want)})", label=f"断る: {name}")
        t.ok(not (Path(ed.data_dir) / "lang" / "fr.json").exists(), "断った物は書かない")
        click_sel(ed, "#lpTpl", "ひな形を書き出す")
        wait_until(ed, "(document.querySelector('#dirtyDlg .lpMsg')||{}).textContent?.includes('template.ja.json')", label="ひな形")
        doc = json.loads((Path(ed.data_dir) / "lang" / "template.ja.json").read_text(encoding="utf-8"))
        t.eq((doc["//menu.settings"], doc["menu.settings"]), ("ja: 環境設定 ｜ en: Preferences", "せってい（言い換え）"), "日本語のひな形（言い換えた文）")
        click_sel(ed, "#lpOpen", "パックのフォルダを開く")
        wait_until(ed, "(document.querySelector('#dirtyDlg .lpMsg')||{}).textContent==='パックのフォルダを開きました'", label="フォルダを開く")
        click_sel(ed, "#lpClose", "閉じる")
        wait_until(ed, "!document.querySelector('#dirtyDlg[data-dlg=langpack]')", label="窓を閉じる")
        t.no_errors()
