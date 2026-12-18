"""言語パック（langpack.py・serve.py の /__lang/*・app.py の訳を写さない）。仕組みは docs/開発メモ/メニューと表示言語.md の「言語パック」。
同梱と利用者の置き場は一時フォルダに作る（本物の同梱 lang/ を使う確かめは名前に「同梱」と書いた物だけ）"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT))
import langpack as LP   # noqa: E402


def _w(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return p


def _dirs(ja=None, en=None, released=None):
    """一時の (base, data) と LangPacks。base/lang に同梱の ja.json・en.json（と released.json）"""
    root = Path(tempfile.mkdtemp(prefix="nlm_unitpy_lp_"))
    base, data = root / "app", root / "exe"
    _w(base / "lang" / "ja.json", ja if ja is not None else {"a": "あ", "b": "い", "c": "う", "m:曲を読み込みました": "曲を読み込みました", "e": ""})
    _w(base / "lang" / "en.json", en if en is not None else {"a": "A", "b": "B", "c": "C", "m:曲を読み込みました": "Song loaded", "e": ""})
    if released is not None:
        _w(base / "lang" / "history" / "released.json", {"files": released})
    _w(base / "js" / "constants.js", "export const APP_VERSION = 'v9.9.9-oz';\n")
    data.mkdir(parents=True)
    return base, data, LP.LangPacks(str(base), str(data))


class _Env:
    """環境変数を一時的に変える（with の後で戻す）"""
    def __init__(self, **kv):
        self.kv, self.saved = kv, {}

    def __enter__(self):
        for k, v in self.kv.items():
            self.saved[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return self

    def __exit__(self, *a):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ---------------------------------------------------------------- パックを読む決まり
def test_parse_rules(t):
    '''パックを読む決まり: 値は文字列だけ・'<'・長すぎる値・制御文字・形の違うキーは捨てて数える。// は注釈・空の値は訳していない・予約のキーは数に入れない。
    キーは日本語の文（m: のキー）・空白・記号もよい（NLM の今のキー）'''
    d = {"//note": "注釈", "ui.close": "Close", "m:曲を読み込みました": "Song loaded", "sk:回転": "Orbit", "skk:2個以上 {noteArc} ／ x": "2+ {noteArc}",
         "empty": "", "lt": "<b>x</b>", "num": 3, "arr": ["x"], "long": "x" * (LP.MAX_VALUE + 1), "ctrl": "a\x00b", "nl": "a\nb\tc",
         "k" * (LP.MAX_KEY + 1): "too long key", "bad\x01key": "x", "lang.name": "Testish", "lang.author": "someone", "lang.for": "v2.2.0-oz",
         "sur": "x\ud800"}
    raw = json.dumps(d, ensure_ascii=True).encode("utf-8")   # \ud800 は ASCII の書き方でしか JSON に入らない
    pk = LP.parse(raw)
    t.eq(pk["error"], None, "読める")
    t.eq(sorted(pk["values"]), sorted(["ui.close", "m:曲を読み込みました", "sk:回転", "skk:2個以上 {noteArc} ／ x", "nl"]), "使う訳")
    t.eq(pk["values"]["nl"], "a\nb\tc", "改行・タブはよい")
    t.eq(pk["meta"], {"lang.name": "Testish", "lang.author": "someone", "lang.for": "v2.2.0-oz"}, "予約のキー")
    kinds = sorted(k for _, k in pk["problems"])
    t.eq(kinds, sorted(["lt", "type", "type", "long", "char", "key", "key", "char"]), "捨てた訳の種類")
    t.eq(LP.parse(b"\xef\xbb\xbf" + json.dumps({"a": "b"}).encode())["values"], {"a": "b"}, "BOM 付きでも読む")
    t.eq(LP.parse(b"{not json")["error"], "not-json", "JSON でない")
    t.eq(LP.parse(b"[1,2]")["error"], "not-object", "頭がオブジェクトでない")
    t.eq(LP.parse(b"\xff\xfe")["error"], "not-json", "UTF-8 でない")
    t.eq(LP.parse(b"[" * 200000)["error"], "not-json", "深すぎる入れ子も読めないだけ（落ちない）")
    t.eq(LP.parse(b" " * (LP.MAX_FILE + 1))["error"], "too-big", "大きすぎる")


def test_check_name_and_key(t):
    '''言語の記号＝ファイルの名前（英数字と - _ の 1〜32 字）。ひな形 template.<記号>.json・パス・空白はパックとしては読まない'''
    t.eq([LP.check_name(n) for n in ("ko.json", "zh-Hant.json", "pt_BR.JSON", "template.ko.json", "a b.json", "../ko.json", "ko.txt",
                                     "x" * 33 + ".json", ".json", None)],
         ["ko", "zh-Hant", "pt_BR", None, None, None, None, None, None, None], "記号")
    t.ok(LP.key_ok("m:書き出しました: 「{folder}」に {list}{warn}"), "日本語・記号のキー")
    t.ok(not LP.key_ok("") and not LP.key_ok("a\nb") and not LP.key_ok("k" * (LP.MAX_KEY + 1)) and not LP.key_ok(3), "空・制御文字・長すぎ・文字列でない")


def test_bundled_keys_pass_the_rules(t):
    '''同梱の ja.json・en.json は全部のキーが決まりを通り、捨てる訳が無い（キーの形の決まりが NLM の今のキーに合っている）。
    英語は日本語の土台のキーを全部訳している（一覧で 全部／全部）'''
    for n in ("ja", "en"):
        pk = LP.parse((H.ROOT / "lang" / f"{n}.json").read_bytes())
        t.eq((pk["error"], pk["problems"][:5]), (None, []), f"同梱の {n}.json")
    lp = LP.LangPacks(str(H.ROOT), tempfile.mkdtemp(prefix="nlm_unitpy_lp_"))
    lst = {x["code"]: x for x in lp.listing()}
    t.eq(sorted(lst), ["en", "ja"], "同梱の言語")
    t.ok(lst["ja"]["total"] > 2000, f"全部の数 {lst['ja']['total']}")
    t.eq(lst["en"]["translated"], lst["en"]["total"], "英語は全部を訳している")
    t.eq((lst["ja"]["name"], lst["en"]["name"], lst["en"]["bundled"], lst["en"]["user"]), ("日本語", "English", True, False), "名前・同梱")


# ---------------------------------------------------------------- 重ね方
def test_layers(t):
    '''重ね方: 選んだ X の利用者 → 同梱の X →（ja でなければ）利用者の en → 同梱の en → 同梱の ja。日本語は 利用者の ja → 同梱の ja だけ（英語へ落ちない）。
    利用者の ja.json はほかの言語の時の土台に入らない'''
    base, data, lp = _dirs()
    _w(base / "lang" / "xx.json", {"lang.name": "Xish", "a": "XA-bundled", "b": "XB-bundled"})
    _w(data / "lang" / "xx.json", {"a": "XA-user"})
    _w(data / "lang" / "en.json", {"b": "B-user", "c": "C-user"})
    _w(data / "lang" / "ja.json", {"a": "あ（言い換え）", "zz": "利用者だけ"})
    _w(base / "lang" / "ja.json", {"a": "あ", "b": "い", "c": "う", "d": "え"})
    d = lp.dict_for("xx")
    t.eq((d["a"], d["b"], d["c"], d["d"]), ("XA-user", "XB-bundled", "C-user", "え"), "X の利用者 > 同梱の X > 利用者の en > 同梱の ja")
    t.ok("zz" not in d, "利用者の ja はほかの言語の土台に入らない")
    d = lp.dict_for("en")
    t.eq((d["a"], d["b"], d["c"], d["d"]), ("A", "B-user", "C-user", "え"), "英語: 利用者の en > 同梱の en > 同梱の ja")
    d = lp.dict_for("ja")
    t.eq((d["a"], d["b"], d["zz"]), ("あ（言い換え）", "い", "利用者だけ"), "日本語: 利用者の ja > 同梱の ja")
    t.ok("XA-user" not in d.values() and "B" not in d.values(), "日本語は英語・ほかの言語へ落ちない")
    t.eq(lp.file_dict("xx.json"), {"a": "XA-user", "b": "XB-bundled"}, "/lang/xx.json はその言語だけ")
    t.eq(lp.file_dict("zz.json"), None, "無い言語")
    t.eq(lp.file_dict("template.xx.json"), None, "ひな形の名前")


def test_legacy_copies_filtered(t):
    '''前の版が exe の隣へ写した ja.json・en.json の文のうち、公開した版の同梱の文そのまま（released.json）で今の同梱と違う物は使わない。
    利用者が書き換えた文・今の同梱と同じ文はそのまま。ほかの言語（ko.json）には当てない'''
    base, data, lp = _dirs(released={"ja.json": {"a": ["あ（古い）"]}, "en.json": {"a": ["A-old"]}, "ko.json": {"a": ["KO-old"]}})
    _w(data / "lang" / "ja.json", {"a": "あ（古い）", "b": "い（書き換え）"})
    _w(data / "lang" / "en.json", {"a": "A-old"})
    _w(data / "lang" / "ko.json", {"a": "KO-old"})
    t.eq((lp.dict_for("ja")["a"], lp.dict_for("ja")["b"]), ("あ", "い（書き換え）"), "古い写しの文は今の同梱・書き換えた文は利用者")
    t.eq(lp.dict_for("en")["a"], "A", "英語の古い写し")
    t.eq(lp.dict_for("ko")["a"], "KO-old", "ほかの言語のパックは表を見ない")


def test_legacy_copies_not_listed(t):
    '''前の版が写したまま何も変えない ja.json・en.json（古い文を除くと全部が今の同梱と同じ・今の同梱に無い古いキーは見ない）は「入れた物」に数えない
    （一覧は同梱だけ・日本語のひな形に写さない・ファイルは消さない）。1 つでも書き換えた・名前や作者を入れた・捨てる訳がある物は入れた物'''
    base, data, lp = _dirs(released={"ja.json": {"a": ["あ（古い）"]}, "en.json": {"a": ["A-old"]}})
    ja = _w(data / "lang" / "ja.json", {"a": "あ（古い）", "b": "い", "c": "う", "m:曲を読み込みました": "曲を読み込みました", "gone": "消したキー"})
    en = _w(data / "lang" / "en.json", {"a": "A", "b": "B", "c": "C", "m:曲を読み込みました": "Song loaded", "e": ""})
    by = {x["code"]: x for x in lp.listing()}
    t.eq((by["ja"]["user"], by["en"]["user"], by["en"]["bundled"]), (False, False, True), "何も変えない写しは入れた物に数えない")
    t.ok(ja.is_file() and en.is_file(), "ファイルは消さない")
    t.eq(lp.dict_for("ja")["a"], "あ", "使う文は今の同梱")
    lp.template("ja")
    tpl = json.loads((data / "lang" / "template.ja.json").read_text(encoding="utf-8"))
    t.eq((tpl["a"], tpl["b"]), ("", ""), "日本語のひな形に写しの文を入れない")
    cases = [({"a": "あ（古い）", "b": "い（書き換え）"}, "書き換えた文がある"),
             ({"lang.author": "Me", "a": "あ"}, "作者を入れた"),
             ({"a": "あ", "b": "<i>い</i>"}, "捨てる訳がある")]
    for i, (doc, why) in enumerate(cases):
        _w(data / "lang" / "ja.json", doc)
        os.utime(data / "lang" / "ja.json", ns=(10 ** 18 + i, 10 ** 18 + i))   # 読み直させる（時刻と大きさで覚えている）
        t.eq(next(x for x in lp.listing() if x["code"] == "ja")["user"], True, why)


def test_real_released_table(t):
    '''同梱: 本物の lang/history/released.json を読める（serve.LANGS.released）。前の版の写しの古い文は使わない'''
    s = H.server()
    old = s.serve.LANGS.released().get("ja.json") or {}
    t.ok("rt.foot" in old, "表に v2.1.1-oz で直した注記がある")


# ---------------------------------------------------------------- 言語を決める
def test_resolve_order(t):
    '''言語の決め方: NLM_LANG（auto＝設定を見ずに OS）→ 設定 bsnm_lang（無い・auto・形が違う＝自動）→ OS。選んだパックが無ければ自動に落ちる'''
    base, data, lp = _dirs()
    _w(data / "lang" / "ko.json", {"a": "가"})
    with _Env(NLM_LANG=None, NLM_OS_LANG="en"):
        t.eq([lp.resolve(s) for s in (None, "auto", "ja", "en", "ko", "fr", "../x", 3)], ["en", "en", "ja", "en", "ko", "en", "en", "en"], "設定")
    with _Env(NLM_LANG="ko", NLM_OS_LANG="ja"):
        t.eq(lp.resolve("en"), "ko", "NLM_LANG が設定より先")
    with _Env(NLM_LANG="fr", NLM_OS_LANG="ja"):
        t.eq(lp.resolve("en"), "en", "パックの無い NLM_LANG は見ない")
    with _Env(NLM_LANG="auto", NLM_OS_LANG="ja"):
        t.eq(lp.resolve("en"), "ja", "NLM_LANG=auto は設定を見ずに OS")


def test_os_lang(t):
    '''OS の表示言語: GetUserDefaultUILanguage の主言語が日本語（0x11）なら ja・ほかは en。NLM_OS_LANG（ja・en）で差し替える（テスト用）'''
    saved = LP._ui_langid
    try:
        with _Env(NLM_OS_LANG=None):
            for lid, want in ((0x0411, "ja"), (0x0409, "en"), (0x0804, "en"), (0x0412, "en"), (0x0011, "ja")):
                LP._ui_langid = lambda lid=lid: lid
                t.eq(LP.os_lang(), want, f"LANGID {lid:#06x}")
        LP._ui_langid = lambda: 0x0411
        with _Env(NLM_OS_LANG="en"):
            t.eq(LP.os_lang(), "en", "NLM_OS_LANG=en")
        with _Env(NLM_OS_LANG="ko"):
            t.eq(LP.os_lang(), "ja", "ja・en 以外の NLM_OS_LANG は見ない（自動で選ぶのは ja・en だけ）")
    finally:
        LP._ui_langid = saved


def test_user_dir(t):
    '''利用者のパックの置き場: exe の隣の lang/。データの場所の lang/ が同梱（python serve.py＝リポジトリ）なら lang.local/'''
    t.eq(os.path.normcase(LP.user_dir(r"C:\app\_internal", r"C:\app")), os.path.normcase(r"C:\app\lang"), "exe 版")
    t.eq(os.path.normcase(LP.user_dir(r"C:\repo", r"C:\repo")), os.path.normcase(r"C:\repo\lang.local"), "開発")


# ---------------------------------------------------------------- 一覧・インストール・ひな形
def test_listing(t):
    '''一覧: 日本語・English・ほかは記号の順。名前（lang.name・無ければ記号）・作者・版・訳した数（日本語の土台にあるキーだけ）／全部（空の値を除く同梱の ja のキーの数）・
    同梱か入れた物か・捨てた訳の数・読めないファイル。ひな形・形の違う名前は出さない'''
    base, data, lp = _dirs()
    _w(data / "lang" / "ko.json", {"lang.name": "한국어", "lang.author": "A" * 300, "lang.for": "v2.3.0-oz", "a": "가", "zz": "키가 없음", "b": "<b>"})
    _w(data / "lang" / "Bad Name.json", {"a": "x"})
    _w(data / "lang" / "template.ko.json", {"a": "x"})
    _w(data / "lang" / "br.json", "{broken")
    _w(data / "lang" / "ja.json", {"a": "あ2"})
    lst = lp.listing()
    t.eq([x["code"] for x in lst], ["ja", "en", "br", "ko"], "並び")
    by = {x["code"]: x for x in lst}
    t.eq((by["ja"]["translated"], by["ja"]["total"], by["ja"]["user"], by["ja"]["bundled"]), (4, 4, True, True), "日本語＝全部（空の値 e は数えない）")
    t.eq((by["en"]["translated"], by["en"]["total"]), (4, 4), "英語")
    k = by["ko"]
    t.eq((k["name"], len(k["author"]), k["for"], k["translated"], k["problems"], k["bundled"], k["user"]), ("한국어", LP.META_SHOW, "v2.3.0-oz", 1, 1, False, True),
         "入れた物（訳した数は土台にあるキーだけ・長い作者は切る・< の訳は捨てた数）")
    t.eq((by["br"]["error"], by["br"]["translated"], by["br"]["name"]), ("not-json", 0, "br"), "読めないファイル")
    st = lp.status("ko")
    t.eq((st["lang"], st["setting"], st["total"], st["maxFile"]), ("ko", "ko", 4, LP.MAX_FILE), "status")


def test_install(t):
    '''インストール: 名前は記号（ko.json）・中身は parse と同じ決まりで確かめてから利用者の置き場の <記号>.json へ（中身はそのまま）。
    同じ記号は置き換える・大文字小文字だけ違う記号は今ある物にそろえる・ja.json・en.json も置ける（言い換え）。名前の形・大きさ・中身が違えば断る'''
    base, data, lp = _dirs()
    raw = json.dumps({"lang.name": "한국어", "a": "가", "b": "<x>", "zz": "없음"}, ensure_ascii=False).encode("utf-8")
    r = lp.install("ko.json", raw)
    t.eq({k: r[k] for k in ("ok", "code", "name", "translated", "total", "problems", "replaced")},
         {"ok": True, "code": "ko", "name": "한국어", "translated": 1, "total": 4, "problems": 1, "replaced": False}, "入れた")
    t.eq((data / "lang" / "ko.json").read_bytes(), raw, "中身はそのまま")
    r = lp.install("KO.json", raw)
    t.eq((r["code"], r["replaced"], sorted(p.name for p in (data / "lang").iterdir())), ("ko", True, ["ko.json"]), "大文字だけ違う＝同じ言語を置き換え")
    r = lp.install("ja.json", json.dumps({"a": "あ（言い換え）"}, ensure_ascii=False).encode())
    t.eq((r["code"], r["name"], lp.dict_for("ja")["a"]), ("ja", "日本語", "あ（言い換え）"), "ja.json＝日本語の言い換え")
    for name, body, err in (("template.ko.json", raw, "bad-name"), (r"..\ko.json", raw, "bad-name"), ("ko.txt", raw, "bad-name"), (None, raw, "bad-name"),
                            ("x" * 300 + ".json", raw, "bad-name"), ("fr.json", b"{bad", "not-json"), ("fr.json", b"[]", "not-object"),
                            ("fr.json", json.dumps({"zz": "x"}).encode(), "empty"), ("fr.json", b" " * (LP.MAX_FILE + 1), "too-big")):
        try:
            lp.install(name, body)
            t.ok(False, f"断る: {name}")
        except LP.LangError as e:
            t.eq(e.code, err, f"断る: {name!r}")
    t.ok(not (data / "lang" / "fr.json").exists() and not list((data / "lang").glob("*.tmp")), "断った物は書かない・一時ファイルは残らない")
    t.ok(not (data / "ko.json").exists(), "置き場の外に書かない")


def test_template(t):
    '''ひな形: template.<記号>.json（パックとしては読まない）・キーごとに直前に注釈 "//<キー>": "ja: … ｜ en: …"・値はその言語の今の訳か空・
    lang.for は今の版。名前を <記号>.json に変えればそのまま読める（日本語のひな形の値は利用者の ja.json の訳だけ＝ふつうは空）'''
    base, data, lp = _dirs()
    _w(data / "lang" / "ko.json", {"lang.name": "한국어", "lang.author": "someone", "a": "가"})
    r = lp.template("ko")
    t.eq((r["ok"], r["name"], r["keys"]), (True, "template.ko.json", 4), "書いた")
    p = data / "lang" / "template.ko.json"
    raw = p.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    keys = list(doc)
    i = keys.index("a")
    t.eq((keys[i - 1], doc["//a"], doc["a"], doc["b"]), ("//a", "ja: あ ｜ en: A", "가", ""), "注釈・今の訳・空")
    t.eq((doc["lang.name"], doc["lang.author"], doc["lang.for"]), ("한국어", "someone", "v9.9.9-oz"), "予約のキー")
    t.ok("//m:曲を読み込みました" in doc and doc["m:曲を読み込みました"] == "", "m: のキーも注釈つき")
    t.eq([x["code"] for x in lp.listing()], ["ja", "en", "ko"], "ひな形は一覧に出ない")
    pk = LP.parse(raw)
    t.eq((pk["error"], pk["problems"], pk["values"]), (None, [], {"a": "가"}), "そのままパックとして読める（注釈と空は読み飛ばす）")
    doc_ja = json.loads(Path(data / "lang" / lp.template("ja")["name"]).read_text(encoding="utf-8"))
    t.eq((doc_ja["a"], doc_ja["lang.name"]), ("", ""), "日本語のひな形は空（新しい言語を作る人向け）")
    doc_en = json.loads(Path(data / "lang" / lp.template("en")["name"]).read_text(encoding="utf-8"))
    t.eq((doc_en["a"], doc_en["lang.name"]), ("A", "English"), "英語のひな形は英語の訳")
    for bad in ("../x", "", None, "a.b"):
        try:
            lp.template(bad)
            t.ok(False, f"断る: {bad!r}")
        except LP.LangError as e:
            t.eq(e.code, "bad-code", f"断る: {bad!r}")


# ---------------------------------------------------------------- 受け口（serve.py）
def _raw_post(path, body, **hd):
    h = {"X-NLM-Request": "1", "Content-Type": "application/octet-stream"}
    h.update(hd)
    st, _, b = H.req("POST", path, headers=h, body=body)
    try:
        return st, json.loads(b.decode("utf-8"))
    except ValueError:
        return st, None


def test_api_dict_status(t):
    '''GET /__lang/dict?lang=<設定>: 今の言語と重ねた辞書・一覧（自動はテストでは日本語＝NLM_OS_LANG）。POST /__lang/status。合言葉・X-NLM-Request が無ければ 403'''
    s = H.server()
    st, _, b = H.req("GET", "/__lang/dict?lang=en")
    j = json.loads(b)
    t.eq((st, j["ok"], j["lang"], j["setting"], j["os"]), (200, True, "en", "en", "ja"), "English")
    t.eq((j["dict"]["menu.settings"], [x["code"] for x in j["list"]][:2]), ("Preferences", ["ja", "en"]), "英語の辞書と一覧")
    st, _, b = H.req("GET", "/__lang/dict")
    j = json.loads(b)
    t.eq((j["lang"], j["setting"], j["dict"]["menu.settings"]), ("ja", "auto", "環境設定"), "設定が無い＝自動（日本語）")
    st, _, b = H.req("GET", "/__lang/dict?lang=zz-none")
    t.eq(json.loads(b)["lang"], "ja", "パックの無い言語は自動")
    st, _, _ = H.req("GET", "/__lang/dict?lang=en", token=False)
    t.eq(st, 403, "合言葉が無い")
    st, obj = H.post_json("/__lang/status", {"lang": "en"})
    t.eq((st, obj["ok"], obj["lang"], obj["total"] > 2000), (200, True, "en", True), "status")
    st, _, _ = H.req("POST", "/__lang/status", headers={"Content-Type": "application/json"}, body=b"{}")
    t.eq(st, 403, "X-NLM-Request が無い")
    st, obj = H.post_json("/__lang/nothing", {})
    t.eq((st, obj["ok"]), (404, False), "知らない窓口")
    t.ok(s.serve.LANGS.user_dir.startswith(s.data_dir), "利用者の置き場はデータの場所（exe の隣）")


def test_api_install_template_open(t):
    '''POST /__lang/install?name=<ファイル名>（本体＝中身）→ 利用者の置き場（データの場所の lang/）へ。入れた言語は dict で選べ、足りない訳は英語。
    /__lang/template はひな形を同じ置き場へ。/__lang/open はフォルダを作って開く（テストは NLM_NO_OPEN で開かず、応答の opened）。大きすぎる本体は読まずに断る'''
    s = H.server()
    d = Path(s.data_dir) / "lang"
    pack = {"lang.name": "Testish", "menu.settings": "Einstellungen-xx", "zz.unknown": "x", "bad": "<i>x</i>"}
    try:
        st, obj = _raw_post("/__lang/install?name=xx-test.json&lang=xx-test", json.dumps(pack).encode())
        t.eq((st, obj["ok"], obj["code"], obj["name"], obj["translated"], obj["problems"], obj["replaced"]),
             (200, True, "xx-test", "Testish", 1, 1, False), "入れた")
        t.eq(obj["status"]["lang"], "xx-test", "入れた後の様子（設定 xx-test）")
        t.ok((d / "xx-test.json").is_file(), "データの場所の lang/ に書く")
        st, _, b = H.req("GET", "/__lang/dict?lang=xx-test")
        j = json.loads(b)
        t.eq((j["lang"], j["dict"]["menu.settings"], j["dict"]["menu.help"], "bad" in j["dict"]), ("xx-test", "Einstellungen-xx", "Help", False),
             "パックの訳・足りない訳は英語・< の訳は捨てる")
        st, obj = _raw_post("/__lang/install?name=template.xx.json", b"{}")
        t.eq((st, obj), (200, {"ok": False, "error": "bad-name"}), "名前の形が違う")
        st, obj = _raw_post("/__lang/install?name=yy.json", b" " * (s.serve.LANG_MAX_FILE + 1))
        t.eq((st, obj), (200, {"ok": False, "error": "too-big"}), "大きすぎる")
        st, _, _ = H.req("POST", "/__lang/install?name=yy.json", headers={"Content-Type": "application/octet-stream"}, body=b"{}")
        t.eq(st, 403, "X-NLM-Request が無い")
        st, obj = H.post_json("/__lang/template", {"code": "xx-test"})
        t.eq((st, obj["ok"], obj["name"]), (200, True, "template.xx-test.json"), "ひな形")
        doc = json.loads((d / "template.xx-test.json").read_text(encoding="utf-8"))
        t.eq((doc["menu.settings"], doc["//menu.settings"]), ("Einstellungen-xx", "ja: 環境設定 ｜ en: Preferences"), "ひな形の中身")
        st, obj = H.post_json("/__lang/template", {"code": "../x"})
        t.eq(obj, {"ok": False, "error": "bad-code"}, "記号の形が違う")
        st, obj = H.post_json("/__lang/open", {})
        t.eq((st, obj["ok"], os.path.normcase(obj["opened"])), (200, True, os.path.normcase(str(d))), "フォルダ（NLM_NO_OPEN で開かない）")
    finally:
        for p in d.glob("*xx-test*"):
            p.unlink()


# ---------------------------------------------------------------- app.py・自動更新
def test_app_does_not_copy_lang(t):
    '''exe 版の初回の起動（_data_root）は同梱の訳を exe の隣へ写さない（lang/ も作らない）。見本のクリップは今までどおり写す'''
    sys.path.insert(0, str(H.ROOT))
    import app
    root = Path(tempfile.mkdtemp(prefix="nlm_unitpy_lpapp_"))
    internal, exe_dir = root / "dist" / "_internal", root / "dist"
    _w(internal / "lang" / "ja.json", {"a": "あ"})
    _w(internal / "asset" / "見本.nlmclip", "{}")
    saved = (getattr(sys, "frozen", None), sys.executable)
    sys.frozen, sys.executable = True, str(exe_dir / "NonLinearMapper.exe")
    try:
        d = app._data_root(str(internal))
    finally:
        if saved[0] is None:
            del sys.frozen
        else:
            sys.frozen = saved[0]
        sys.executable = saved[1]
    t.eq(os.path.normcase(d), os.path.normcase(str(exe_dir)), "データの場所＝exe の隣")
    t.ok((exe_dir / "asset" / "見本.nlmclip").is_file(), "見本のクリップは写す")
    t.ok(not (exe_dir / "lang").exists(), "訳は写さない（lang/ も作らない）")


def test_user_packs_survive_update(t):
    '''自動更新が入れ替えるのは REPLACE_ITEMS（exe・_internal・案内文・ライセンス）だけ＝exe の隣の lang/（利用者の言語パック）は消えない
    （通しの確かめは tools/update_test.py の「利用者のデータ（言語パックも）はそのまま」）'''
    import app_update
    t.ok("lang" not in app_update.REPLACE_ITEMS and "_internal" in app_update.REPLACE_ITEMS, "lang/ は入れ替えない")
    t.eq(os.path.normcase(LP.user_dir(r"C:\NLM\_internal", r"C:\NLM")), os.path.normcase(r"C:\NLM\lang"), "利用者の置き場は _internal の外")
    t.eq([app_update._ja_en(x) for x in ("ja", None, "", "en", "ko")], ["ja", "ja", "ja", "en", "en"], "変更履歴・差し替えの知らせは日英だけ（ほかは英語）")
