"""訳の PR の確かめ（tools/i18n/packcheck.py・CONTRIBUTING.md・.github/）: アプリの読み方（langpack.py）と同じ答え＝通したパックはアプリが 1 つも捨てない・
決まりごとに 1 つずつ落ちる・新しい言語の割合の境目・--base の「更新」・--changed の変えてよいファイル（一時の git のリポジトリで）・TRANSLATORS.md の表・
文書（日本語と English）のそろい・GitHub の設定ファイルの守り。素材は en.json から作った作り物の言語 xx（他人の訳・実在の言語の訳は使わない）。"""
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import git_helpers as G
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT))
import langpack as LP   # noqa: E402

ROOT = H.ROOT


def _tool():
    spec = importlib.util.spec_from_file_location("nlm_test_packcheck", ROOT / "tools" / "i18n" / "packcheck.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PC = _tool()
JA, EN = PC.read_src(ROOT)


def _doc(**over):
    """作り物の言語 xx のパック（全部のキーを「[xx] 英語」で＝穴は英語と同じ）。over のキーの __ は . に（None は消す）"""
    d = {"lang.name": "XX", "lang.author": "Tester", "lang.for": "v2.3.0-oz"}
    d.update({k: "[xx] " + EN[k] for k in sorted(JA)})
    for k, v in over.items():
        k = k.replace("__", ".")
        if v is None:
            d.pop(k, None)
        else:
            d[k] = v
    return d


def _raw(d):
    return json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8")


def _check(raw, name="xx.json", mode="new", known=()):
    return PC.check_pack(name, raw, JA, EN, mode, known=known)


def _app_drops(raw):
    """アプリ（langpack.parse）が捨てる・読まない物があるか"""
    pk = LP.parse(raw)
    return bool(pk["error"] or pk["problems"])


def _key(pred):
    return next(k for k in sorted(JA) if pred(JA[k], EN[k]))


K_PLAIN = _key(lambda j, e: not PC.LC.holes(j) and not PC.urls(j) and not PC.urls(e))
K_HOLE = _key(lambda j, e: PC.LC.holes(j) and PC.LC.holes(j) == PC.LC.holes(e))


def _with(key, value):
    d = _doc()
    d[key] = value
    return _raw(d)


# ---- アプリと同じ決まり ----

def test_rules_come_from_app(t):
    '''決まりはアプリの langpack.py を読んで使う（同じ物）・ファイルの名前の決まりもアプリの check_name と同じ答え'''
    t.eq(Path(PC.LP.__file__).resolve(), (ROOT / "langpack.py").resolve(), "packcheck が読む langpack.py")
    for name in ["ko.json", "zh-Hant.json", "pt_BR.json", "KO.JSON", "template.ko.json", "ko.txt", "ko", ".json",
                 "a b.json", "x" * 33 + ".json", "x" * 32 + ".json", "ko.json.json", "é.json"]:
        t.eq(PC.code_of(name), LP.check_name(name), name)


def test_good_pack_passes_and_app_drops_nothing(t):
    '''作り物の言語の全部を訳したパックは通り、アプリも 1 つも捨てない'''
    raw = _raw(_doc())
    r = _check(raw)
    t.ok(r.ok, r.errors)
    t.eq((r.translated, r.total), (len(JA), len(JA)), "訳した数／全部")
    t.ok(not _app_drops(raw), "アプリが捨てない")


def test_repo_english_passes(t):
    '''同梱の英語（lang/en.json）は全部のキーがそろって通る（en.json の直しの PR と同じ見方）'''
    r = _check((ROOT / "lang" / "en.json").read_bytes(), name="en.json")
    t.eq(r.mode, "en", "英語の見方")
    t.ok(r.ok, r.errors)


def test_english_needs_every_key_and_no_extra(t):
    '''en.json は全部のキーが要り、アプリに無いキーも不可'''
    d = json.loads((ROOT / "lang" / "en.json").read_text(encoding="utf-8"))
    d.pop(K_PLAIN)
    t.ok(not _check(_raw(d), name="en.json").ok, "キーが足りない")
    d = json.loads((ROOT / "lang" / "en.json").read_text(encoding="utf-8"))
    d["no.such.key"] = "x"
    t.ok(not _check(_raw(d), name="en.json").ok, "アプリに無いキー")


# 決まりごとに 1 つずつ落ちる（アプリも捨てる物は app=True）
CASES = [
    ("lt", lambda: _with(K_PLAIN, "a <b> c"), True),
    ("long", lambda: _with(K_PLAIN, "x" * (LP.MAX_VALUE + 1)), True),
    ("type", lambda: _with(K_PLAIN, 3), True),
    ("char", lambda: _with(K_PLAIN, "a\x07b"), True),
    ("key-control", lambda: _raw(dict(_doc(), **{"bad\x01key": "x"})), True),
    ("key-long", lambda: _raw(dict(_doc(), **{"k" * (LP.MAX_KEY + 1): "x"})), True),
    ("not-json", lambda: b'{"lang.name": "XX",', True),
    ("not-object", lambda: b'["x"]', True),
    ("not-utf8", lambda: '{"lang.name": "é"}'.encode("latin-1"), True),
    ("deep", lambda: b"[" * 100000, True),
    ("too-big", lambda: _raw(dict(_doc(), **{"//pad": "x" * LP.MAX_FILE})), True),
    ("hole-missing", lambda: _with(K_HOLE, "no hole"), False),
    ("hole-unknown", lambda: _with(K_HOLE, "[xx] " + EN[K_HOLE] + " {zzz}"), False),
    ("url", lambda: _with(K_PLAIN, "see https://example.com/x"), False),
    ("www", lambda: _with(K_PLAIN, "see www.example.com"), False),
    ("author-url", lambda: _raw(_doc(lang__author="Me https://example.com")), False),
    ("no-name", lambda: _raw(_doc(lang__name=None)), False),
    ("no-author", lambda: _raw(_doc(lang__author=None)), False),
    ("no-for", lambda: _raw(_doc(lang__for=None)), False),
    ("dup", lambda: _raw(_doc()).replace(b'"lang.name": "XX",', b'"lang.name": "XX", "lang.name": "YY",'), False),
]


def test_each_rule_fails(t):
    '''決まりごとに 1 つずつ落ちる（アプリが捨てる物と、アプリは読むが受け付けない物）'''
    for why, make, app in CASES:
        raw = make()
        r = _check(raw)
        t.ok(not r.ok, f"{why}: 落ちる")
        t.eq(_app_drops(raw), app, f"{why}: アプリが捨てるか")
        for key, e, j in r.errors:
            t.ok("\n" not in e and j, f"{why}: 理由は 1 行で日本語も添える")


def test_passing_means_app_drops_nothing(t):
    '''通した物はアプリが 1 つも捨てない（アプリが捨てる物は必ず落とす）'''
    variants = [make() for _, make, _ in CASES] + [_raw(_doc()), _with(K_PLAIN, "")]
    for raw in variants:
        if _check(raw).ok:
            t.ok(not _app_drops(raw), "通した物をアプリが捨てた")
        if _app_drops(raw):
            t.ok(not _check(raw).ok, "アプリが捨てる物を通した")


def test_names_and_codes(t):
    '''ja・template.*・形の違う名前は落ちる。大文字小文字だけ違う記号は、もうある言語があれば落ちる'''
    for name in ["ja.json", "JA.json", "template.ko.json", "ko.txt", "a b.json"]:
        t.ok(not _check(_raw(_doc()), name=name).ok, name)
    t.ok(not _check(_raw(_doc()), name="XX.json", known=["xx"]).ok, "大文字小文字だけ違う")
    t.ok(_check(_raw(_doc()), name="xx.json", known=["xx"]).ok, "同じ記号（更新）")


def test_notes_and_allowances(t):
    '''アプリに無いキーは注意だけ・元の文にある URL はよい・日本語のキー（m: 等）もそのまま通る・穴は英語に合わせてもよい（英語でわざと減らした文）'''
    r = _check(_raw(dict(_doc(), **{"no.such.key": "x"})))
    t.ok(r.ok and r.notes, "アプリに無いキーは注意")
    ku = next((k for k in sorted(JA) if PC.urls(EN[k])), None)
    if ku:
        t.ok(_check(_with(ku, "xx " + EN[ku])).ok, "元の文の URL")
    km = next(k for k in sorted(JA) if k.startswith("m:"))
    t.ok(_check(_with(km, "[xx] " + EN[km])).ok and km in LP.parse(_raw(_doc()))["values"], "日本語のキー")
    kf = next((k for k in sorted(JA) if PC.LC.holes(JA[k]) != PC.LC.holes(EN[k])), None)
    if kf:
        t.ok(_check(_with(kf, "[xx] " + EN[kf])).ok and _check(_with(kf, "[xx] " + JA[kf])).ok, f"穴は日本語か英語のどちらかと同じ（{kf}）")


def test_new_language_minimum(t):
    '''新しい言語は NEW_MIN% 以上（境目）・更新は割合を問わない'''
    keys = sorted(JA)
    need = -(-PC.NEW_MIN * len(keys) // 100)    # 切り上げ
    ok = _doc()
    for k in keys[need:]:
        ok[k] = ""
    t.ok(_check(_raw(ok)).ok, f"{need}/{len(keys)} で通る")
    ng = dict(ok)
    ng[keys[need - 1]] = ""
    r = _check(_raw(ng))
    t.ok(not r.ok and r.translated == need - 1, "1 つ足りないと落ちる")
    t.ok(_check(_raw(ng), mode="update").ok, "更新は割合を問わない")


# ---- git（--base・--changed） ----

TR = (ROOT / "TRANSLATORS.md").read_text(encoding="utf-8").replace("\r\n", "\n")    # 今の TRANSLATORS.md
ROW_XX = "| XX | `xx` | Tester |\n"


def _repo(r):
    r.write("README.md", "x\n")
    r.write("TRANSLATORS.md", TR)
    r.write("lang/history/released.json", '{"files": {}}\n')
    r.commit("a")
    r.chdir()


def _main(*args):
    return G.quiet(PC.main, ["--src", str(ROOT), *args])


def _low():
    d = _doc()
    for k in sorted(JA)[len(JA) // 2:]:
        d[k] = ""
    return _raw(d)


def test_base_decides_update(t):
    '''--base: その版に同じパックがあれば更新（割合を問わない）・無ければ新しい言語'''
    with G.TmpRepo() as r:
        _repo(r)
        r.write("lang/xx.json", _low())
        t.eq(_main("--base", "HEAD", "lang/xx.json")[0], 1, "新しい言語＝割合が足りない")
        r.commit("b")
        t.eq(_main("--base", "HEAD", "lang/xx.json")[0], 0, "もうある言語の更新")
        t.eq(_main("--update", "lang/xx.json")[0], 0, "--update")
        t.eq(_main("lang/xx.json")[0], 1, "既定は新しい言語")


def test_changed_only_allowed_files(t):
    '''--changed: 変えてよいのは lang/<記号>.json と TRANSLATORS.md だけ（lang/ の下のフォルダ・ほかのファイル・消すのは不可）・変わったパックも確かめる'''
    with G.TmpRepo() as r:
        _repo(r)
        r.write("lang/xx.json", _raw(_doc()))
        r.write("TRANSLATORS.md", TR + ROW_XX)
        r.commit("b")
        rc, out = _main("--changed", "HEAD~1", "--base", "HEAD~1")
        t.eq(rc, 0, out)
        t.ok("OK" in out, "通った")
        for bad in ("README.md", "lang/history/released.json", "lang/checked/en.json", "lang/template.xx.json", "langpack.py"):
            r.write(bad, "y\n")
            r.commit("c")
            rc, out = _main("--changed", "HEAD~1")
            t.eq(rc, 1, f"{bad} を変えた")
            t.ok(bad in out, f"{bad} の名前を出す")
        r.git("rm", "-q", "README.md")
        r.commit("d")
        t.eq(_main("--changed", "HEAD~1")[0], 1, "消すのは不可")
        r.write("lang/ko.json", b'["x"]')
        r.commit("e")
        t.eq(_main("--changed", "HEAD~1")[0], 1, "変わったパックも確かめる")


def test_changed_refuses_symlink_and_submodule(t):
    '''変わったファイルがシンボリックリンク・サブモジュールなら、中身を読まずに断る（作業フォルダに良いパックがあっても）'''
    with G.TmpRepo() as r:
        _repo(r)
        r.write("lang/xx.json", _raw(_doc()))           # 作業フォルダには良いパック（リンクの先を読んだ時の代わり）
        target = r.git("hash-object", "-w", "--stdin", input=b"../base/lang/en.json")
        r.entry("lang/xx.json", "120000", target)
        rc, out = _main("--changed", "HEAD~1", "--base", "HEAD~1")
        t.eq(rc, 1, "シンボリックリンク")
        t.ok("regular file" in out and "translated" not in out, "中身を読まない")
        r.entry("lang/yy.json", "160000", r.git("rev-parse", "HEAD"))
        rc, out = _main("--changed", "HEAD~1")
        t.ok(rc == 1 and "regular file" in out, "サブモジュール")
        r.entry("TRANSLATORS.md", "120000", target)
        t.eq(_main("--changed", "HEAD~1")[0], 1, "TRANSLATORS.md のリンク")


def test_changed_reads_pack_from_git_tree(t):
    '''--changed のパックは作業フォルダでなく HEAD の木から読む（実行の権限 100755 のふつうのファイルはよい）'''
    with G.TmpRepo() as r:
        _repo(r)
        good = r.git("hash-object", "-w", "--stdin", input=_raw(_doc()))
        r.entry("lang/xx.json", "100755", good)
        r.write("lang/xx.json", b'["broken"]')          # 作業フォルダの物は読まない
        rc, out = _main("--changed", "HEAD~1", "--base", "HEAD~1")
        t.eq(rc, 0, out)


# TRANSLATORS.md: 表の行を足す・直すだけ
EN_ROW = next(x for x in TR.splitlines() if x.startswith("|") and "`en`" in x)
TR_OK = [
    ("add-row", lambda: TR + ROW_XX),
    ("add-name", lambda: TR.replace(EN_ROW, EN_ROW.rstrip(" |") + ", Alice |")),
    ("link", lambda: TR + "| XX | `xx` | [Alice](https://example.com/alice), Bob |\n"),
    ("crlf", lambda: (TR + ROW_XX).replace("\n", "\r\n")),
    ("no-final-newline", lambda: (TR + ROW_XX).rstrip("\n")),
    ("any-order", lambda: TR.replace(EN_ROW, ROW_XX.rstrip("\n") + "\n" + EN_ROW)),
]
TR_NG = [
    ("text", lambda: TR.replace("Pull Request で足してください", "Pull Request で足してください。宣伝 https://example.com")),
    ("text-below", lambda: TR + ROW_XX + "\nsee https://example.com\n"),
    ("blank-in-table", lambda: TR + "\n" + ROW_XX),
    ("remove-row", lambda: TR.replace(EN_ROW + "\n", "")),
    ("columns", lambda: TR + "| XX | `xx` |\n"),
    ("lt", lambda: TR + "| XX | `xx` | <b>Alice</b> |\n"),
    ("image", lambda: TR + "| XX | `xx` | ![x](https://example.com/x.png) |\n"),
    ("dup-code", lambda: TR + "| English 2 | `en` | Alice |\n"),
    ("header", lambda: TR.replace("| 言語 Language |", "| Language |")),
]


def test_translators_rows(t):
    '''TRANSLATORS.md: 表の行を足す・直すだけ通る（表の外の文・頭の 2 行・列の数・< と画像・行を消す・同じ記号の 2 行は落ちる）'''
    for why, make in TR_OK:
        t.eq(PC.check_translators(TR, make()), [], why)
    for why, make in TR_NG:
        new = make()
        t.ok(new != TR, f"{why}: 素材が変わっている")
        errs = PC.check_translators(TR, new)
        t.ok(errs, f"{why}: 落ちる")
        for e, j in errs:
            t.ok("\n" not in e and j, f"{why}: 理由は 1 行")


def test_translators_through_changed(t):
    '''--changed で TRANSLATORS.md の表の外を変えた PR は落ちる・取り込む先に無ければ見ない'''
    with G.TmpRepo() as r:
        _repo(r)
        r.write("TRANSLATORS.md", TR.replace("リンクは任意です。", "リンクは任意です。宣伝"))
        r.commit("b")
        rc, out = _main("--changed", "HEAD~1")
        t.ok(rc == 1 and "only table rows" in out, out)
        r.git("rm", "-q", "TRANSLATORS.md")
        r.commit("c")
        r.write("TRANSLATORS.md", "anything\n")
        r.commit("d")
        t.eq(_main("--changed", "HEAD~1")[0], 0, "初めて足す PR は見ない")


def test_output_is_safe_for_ci_logs(t):
    '''外から来た字（キー）は 1 行で出す（改行で GitHub Actions の記録の命令を作らせない）'''
    raw = _raw(dict(_doc(), **{"x\n::error::boom": "v"}))
    r = _check(raw)
    t.ok(not r.ok, "改行を含むキーは落ちる")
    for bad in ("x\n::error::boom", "x\r::error::boom", "x ::error::boom", "x\x85::error::boom"):
        s = PC.show(bad)
        t.ok(all(c.isprintable() for c in s) and "\n" not in s and "\r" not in s, repr(bad))
    t.eq(PC.show("한국어 訳"), '"한국어 訳"', "ほかの言語の字は読めるまま")


# ---- 文書と GitHub の設定 ----

def _split(md):
    """CONTRIBUTING.md → (日本語の節, English の節)"""
    ja, _, en = md.partition("\n# English")
    return ja, en


def _shape(text):
    heads = re.findall(r"^##+ ", text, re.M)
    bullets = re.findall(r"^\s*(?:-|\d+\.) ", text, re.M)
    return len(heads), len(bullets)


def test_contributing_ja_en_match(t):
    '''CONTRIBUTING.md の日本語と English の節がそろっている（見出し・箇条書きの数・割合の数・変えてよいファイル・道具の名前）'''
    ja, en = _split((ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8"))
    t.ok(en, "English の節（# English）がある")
    t.eq(_shape(ja), _shape(en), "見出し・箇条書きの数")
    for part in (ja, en):
        t.ok(f"{PC.NEW_MIN}%" in part, "割合の数＝packcheck の NEW_MIN")
        t.ok("TRANSLATORS.md" in part and "lang/<" in part and "packcheck.py" in part, "変えてよいファイル・道具")
        t.ok(f"{LP.MAX_VALUE}" in part and f"{LP.MAX_FILE // (1024 * 1024)}" in part, "上限の数＝langpack.py")
    tpl = (ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
    t.ok(f"{PC.NEW_MIN}%" in tpl and "CONTRIBUTING.md" in tpl, "PR のひな形")


def test_docs_point_to_contributing(t):
    '''訳す人向けの説明書（日英）と README（日英）から CONTRIBUTING.md・TRANSLATORS.md へ案内する・説明書の日英の見出しの数が同じ'''
    for f in ("docs/language-packs.md", "docs/language-packs.en.md", "README.md", "README.en.md"):
        s = (ROOT / f).read_text(encoding="utf-8")
        t.ok("CONTRIBUTING.md" in s, f)
    for f in ("README.md", "README.en.md"):
        s = (ROOT / f).read_text(encoding="utf-8")
        t.ok("TRANSLATORS.md" in s and "language-packs" in s, f)
    a, b = ((ROOT / f).read_text(encoding="utf-8") for f in ("docs/language-packs.md", "docs/language-packs.en.md"))
    t.eq(_shape(a)[0], _shape(b)[0], "説明書の見出しの数")
    for s in (a, b):
        t.ok(f"{PC.NEW_MIN}%" in s and f"{LP.MAX_VALUE}" in s, "説明書の数")


def test_translators_lists_bundled_languages(t):
    '''TRANSLATORS.md に同梱の言語の行（記号）があり、English の訳した人は lang/en.json の lang.author と同じ'''
    s = (ROOT / "TRANSLATORS.md").read_text(encoding="utf-8")
    rows = [r for r in s.splitlines() if r.startswith("|") and "`" in r]
    codes = {re.search(r"`([^`]+)`", r).group(1): r for r in rows}
    for f in (ROOT / "lang").glob("*.json"):
        c = PC.code_of(f.name)
        t.ok(c in codes, f"TRANSLATORS.md に {c} の行がある")
    author = LP.parse((ROOT / "lang" / "en.json").read_bytes())["meta"]["lang.author"]
    t.ok(author in codes["en"], "English の行と lang.author")


def test_workflow_is_locked_down(t):
    '''GitHub Actions: pull_request だけ・読むだけの権限・外の Action を使わない・外から来た字を ${{ }} でシェルに埋め込まない・取り込む先の道具を使う'''
    s = (ROOT / ".github" / "workflows" / "langpack.yml").read_text(encoding="utf-8")
    s = "\n".join(x for x in s.splitlines() if not x.lstrip().startswith("#"))    # 注釈の外だけ
    t.ok("pull_request_target" not in s, "pull_request_target を使わない")
    t.ok(re.search(r"^\s+pull_request:", s, re.M), "pull_request")
    t.ok(re.search(r"^permissions:\s*\n\s+contents: read\s*$", s, re.M), "contents: read だけ")
    t.ok("uses:" not in s and "secrets." not in s and "${{" not in s, "外の Action・秘密・式の展開を使わない")
    t.ok("../base/tools/i18n/packcheck.py --changed HEAD^1" in s, "取り込む先（base）の道具で確かめる")
