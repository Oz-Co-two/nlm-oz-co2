"""同梱の訳の確かめの道具（tools/i18n/langcheck.py）: 落とす物を見つける・英語の見直しの控え（--review・--mark-checked）・コードの既定の文を拾う
（注釈の中の例は拾わない）・本物の JS を全部字句に分けられる・公開した版の表（lang/history/released.json）。今の同梱の訳が通ることは rules の
test_langcheck が見る。作り物の訳は一時のフォルダに作る（langpack.py は本物を写す）。"""
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import git_helpers as G
import unitpy_helpers as H


def _tool():
    spec = importlib.util.spec_from_file_location("nlm_test_langcheck", H.ROOT / "tools" / "i18n" / "langcheck.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LC = _tool()


def _w(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


class _Root:
    """一時のリポジトリの形（langpack.py・lang/ja.json・lang/en.json・js/・editor.html）"""

    def __init__(self, ja, en, js=None, html=None):
        self.ja, self.en, self.js, self.html = ja, en, js, html

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="nlm_unitpy_lc_"))
        shutil.copy(H.ROOT / "langpack.py", self.dir / "langpack.py")
        _w(self.dir / "lang" / "ja.json", self.ja)
        _w(self.dir / "lang" / "en.json", self.en)
        for rel, text in (self.js or {}).items():
            _w(self.dir / "js" / rel, text)
        if self.html is not None:
            _w(self.dir / "editor.html", self.html)
        return self.dir

    def __exit__(self, *a):
        shutil.rmtree(self.dir, ignore_errors=True)


EN_META = {"lang.name": "English", "lang.author": "Tester"}


def _has(bad, *words):
    return any(all(w in b for w in words) for b in bad)


def test_finds_problems(t):
    '''落とす物: 英語に無いキー・英語だけのキー・英語が空・穴の食い違い・m: のキーと文の違い・アプリが捨てる訳・同じキーが 2 回・en.json の名前と作者・見直しが要る'''
    ja = {"a": "あ{n}", "b": "い", "c": "う", "m:曲を読み込みました": "曲を読み込みました", "m:違う": "ちがう", "d": "<b>え</b>", "lib.rate.doneFail1": "{n}"}
    en = {"a": "A", "b": "", "m:曲を読み込みました": "Song loaded", "m:違う": "Diff", "d": "D", "x": "only en", "lib.rate.doneFail1": "x"}
    with _Root(ja, en) as root:
        _w(root / "lang" / "en.json", json.dumps(en)[:-1] + ', "x": "again"}')     # 同じキーが 2 回
        bad, _ = LC.check(root, code=False, history=False)
        for words, why in [(("ja.json にだけ", "'c'"), "英語に無いキー"), (("en.json にだけ", "'x'"), "英語だけのキー"),
                           (("英語が空", "'b'"), "英語が空"), (("穴", "'a'"), "穴の食い違い"), (("キーの文と違う", "m:違う"), "m: のキーと文"),
                           (("ja.json の訳をアプリが", "lt"), "'<' の訳"), (("en.json に同じキーが 2 回",), "2 回"),
                           (("lang.name が無い",), "名前"), (("lang.author が無い",), "作者"), (("見直しが要る",), "見直し")]:
            t.ok(_has(bad, *words), f"{why}: {bad}")
        t.ok(not _has(bad, "穴", "lib.rate.doneFail1"), "HOLE_FREE のキーは穴の違いを落とさない")
    ok_ja = {"a": "あ{n}", "lib.rate.doneFail1": "{n}"}
    with _Root(ok_ja, dict(EN_META, a="A{n}", **{"lib.rate.doneFail1": "{n}"})) as root:
        LC.mark_checked(root)
        bad, _ = LC.check(root, code=False, history=False)
        t.ok(_has(bad, "HOLE_FREE", "もう当てはまらない"), "使われなくなった HOLE_FREE の行")



def test_other_bundled_packs(t):
    '''PR で入って同梱になったほかの言語: アプリが捨てる訳があれば落とす・穴が今の元の文と違うのは注意だけ（訳の中身は見ない）'''
    ja, en = {"a": "あ{n}", "b": "い"}, dict(EN_META, a="A{n}", b="B")
    with _Root(ja, en) as root:
        LC.mark_checked(root)
        _w(root / "lang" / "ko.json", {"lang.name": "KO", "a": "가", "b": "나"})
        bad, notes = LC.check(root, code=False, history=False, hole_free={})
        t.eq(bad, [], "穴の違いは落とさない")
        t.ok(_has(notes, "ko.json", "穴", "'a'"), f"注意: {notes}")
        _w(root / "lang" / "ko.json", {"lang.name": "KO", "a": "<b>{n}</b>"})
        bad, _ = LC.check(root, code=False, history=False, hole_free={})
        t.ok(_has(bad, "ko.json", "packcheck.py --update"), f"捨てる訳: {bad}")
        _w(root / "lang" / "template.ko.json", "{broken")
        bad, _ = LC.check(root, code=False, history=False, hole_free={})
        t.ok(not _has(bad, "template.ko.json"), "ひな形の名前は見ない")


def test_review_and_mark_checked(t):
    '''英語の見直し: 控えが無い・日本語を直した・キーを足した時に挙げる。--mark-checked で控えを今の日本語に（英語の無いキー・日本語に無いキーは断る）'''
    ja = {"a": "あ", "b": "い"}
    en = dict(EN_META, a="A", b="B")
    with _Root(ja, en) as root:
        t.eq([k for k, _, _ in LC.review(root)], ["a", "b"], "控えが無い＝全部")
        t.eq(LC.mark_checked(root), 2, "英語のある全部に印")
        t.eq(LC.review(root), [], "見直しは無い")
        t.eq(LC.check(root, code=False, history=False, hole_free={})[0], [], "問題なし")
        _w(root / "lang" / "ja.json", {"a": "あ（直した）", "b": "い", "c": "う"})
        _w(root / "lang" / "en.json", dict(EN_META, a="A", b="B", c="C"))
        t.eq(LC.review(root), [("a", "あ", "あ（直した）"), ("c", None, "う")], "直した文・足したキー（確かめた時の日本語・今の日本語）")
        rc, out = G.quiet(LC.main, ["--root", str(root), "--review"])
        t.ok(rc == 0 and "あ（直した）" in out and "'A'" in out, out)
        t.eq(LC.mark_checked(root, ["a"]), 1, "キーを選んで印")
        t.eq([k for k, _, _ in LC.review(root)], ["c"], "残り")
        for bad in (["zz"], ["lang.name"]):
            rc, _ = G.quiet(LC.mark_checked, root, bad)
            t.ok(rc, f"{bad} は断る")
        _w(root / "lang" / "en.json", dict(EN_META, a="A", b="B", c=""))
        rc, _ = G.quiet(LC.mark_checked, root, ["c"])
        t.ok(rc, "英語の無いキーは断る")
        _w(root / "lang" / "ja.json", {"a": "あ（直した）"})
        _w(root / "lang" / "en.json", dict(EN_META, a="A"))
        LC.mark_checked(root)
        t.eq(sorted(json.loads((root / LC.CHECKED).read_text(encoding="utf-8"))), ["a"], "日本語に無いキーは控えから消す")


def test_code_scan(t):
    '''コードの t・tf・TL（api.t も）の文字で書いたキーと既定の文・HTML の data-i18n 系を拾う。注釈・変数・足し算は拾わない。
    既定の文が ja.json と違う・同じキーで違う既定の文・文がコードに無い m: のキーは落とす（2026-12-09 に 0 件へ片付けた後から）。
    ja.json に無いキーは注意だけ（落とすのは rules の test_lang_keys）'''
    js = {"a.js": "// t('cmt','注釈の中')\nconst x = t('k1','既定A') + tf(\"k2\", `既定B`, {n:1});\n"
                  "api.t('k3', 'ちがう'); t('k4', `x${y}`); t('k5', a); TL('k1', '別の既定');\n"
                  "const re = /t\\('re','x'\\)/; stat('曲を読み込みました');\n/* t('cmt2','x') */\n"}
    html = '<div><span data-i18n="h1">  見出し\n  の字 </span><b data-i18n-t="h2" title="説明">x</b><input data-i18n-ph="h3" placeholder="入力"></div>'
    ja = {"k1": "既定A", "k2": "既定B", "k3": "三", "h1": "見出し の字", "h2": "説明", "h3": "入力",
          "m:曲を読み込みました": "曲を読み込みました", "m:使っていない": "使っていない"}
    en = dict(EN_META, **{k: "E" for k in ja})
    with _Root(ja, en, js=js, html=html) as root:
        uses, strs, unread = LC.scan_code(root)
        t.eq(unread, [], "読めた")
        t.eq(sorted(uses), ["h1", "h2", "h3", "k1", "k2", "k3", "k4", "k5"], "拾ったキー（注釈・正規表現の中は拾わない）")
        t.eq([d for d, _ in uses["k1"]], ["既定A", "別の既定"], "既定の文")
        t.eq([d for d, _ in uses["k4"]] + [d for d, _ in uses["k5"]], [None, None], "${} のテンプレート・変数は既定の文なし")
        t.eq(uses["h1"][0][0], "見出し の字", "HTML の字は空白をまとめる")
        LC.mark_checked(root)
        bad, notes = LC.check(root, history=False, hole_free={})
        for words in (("既定の文が ja.json の文と違う", "'k3'"), ("同じキーで違う既定の文", "'k1'"), ("見つからない m:", "1 個")):
            t.ok(_has(bad, *words), f"落とす {words}: {bad}")
        t.eq(len(bad), 3, f"落とすのはこの 3 つだけ: {bad}")
        t.ok(_has(notes, "ja.json に無いキー", "'k4'"), f"ja.json に無いキーは注意だけ: {notes}")
        t.eq(LC.unused({k: v for k, v in ja.items()}, strs), ["m:使っていない"], "文がコードに無い m: のキー")


def test_real_code_is_readable(t):
    '''本物の js/（js/vendor/ を除く）を全部字句に分けられ、訳の呼び出しを拾える（拾えた数が少なすぎたら拾い方が古い）'''
    uses, strs, unread = LC.scan_code(H.ROOT)
    t.eq(unread, [], "字句に分けられないファイル")
    t.ok(len(uses) >= 1000, f"拾えたキーの数 {len(uses)}")


def test_history_table(t):
    '''lang/history/released.json は、公開した全部の版（git のタグ v*-oz と原作 0.8 beta）の訳のうち今の同梱と違う文を全部含む
    （足りなければ python tools/lang_history.py で作り直す。rules の test_langcheck・make_release もビルド結果で同じことを確かめる）'''
    if not shutil.which("git") or not (H.ROOT / ".git").exists():
        t.skip("git の履歴が無い")
        return
    sys.path.insert(0, str(H.ROOT / "tools"))
    import lang_history
    t.ok(len(lang_history.released_refs()) >= 13, "原作と公開した版のタグ（v1.0.0-oz〜）を見ている")
    t.eq(LC.history_missing(H.ROOT), [], "表に無い、公開した版の文")
