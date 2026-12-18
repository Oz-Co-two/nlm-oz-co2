"""公開のコミットの道具（tools/make_public.py）: 中身は master の木そのまま・GitHub の master が手元の public より先に進んでいる時（訳の PR を
マージした後）は取り込み忘れを確かめてから GitHub の master の上に作る・食い違い・出した版の作り直しは止まる・GitHub が進んでいない時の動きは前と同じ・
公開の検査で止まる・CHANGELOG の版。一時の git のリポジトリで確かめる（ネットワークに触らない・公開の検査は作り物の答えで差し替える）。"""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import git_helpers as G
import unitpy_helpers as H


def _tool():
    spec = importlib.util.spec_from_file_location("nlm_test_make_public", H.ROOT / "tools" / "make_public.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MP = _tool()
TR1 = "| Language | Code |\n|---|---|\n| English | `en` |\n"
TR2 = TR1 + "| XX | `xx` |\n"


def _make(r, ver, **kw):
    kw.setdefault("check", None)          # 公開の検査は test_public_check.py が見る（ここでは差し替える）
    return MP.make(r.dir, ver, **kw)


def _start(r):
    r.write("README.md", "readme\n")
    r.write("TRANSLATORS.md", TR1)
    r.write("lang/en.json", '{"a": "A"}\n')
    r.commit("first")
    new, made = _make(r, "v1.0.0-oz")
    assert made
    return new


def _github_merge(r, files, msg="Merge pull request #1"):
    """GitHub で PR をマージした事にする: public の先頭の上にコミットを作り、refs/remotes/github/master に置く（手元の master・public は動かさない）"""
    pub = r.git("rev-parse", MP.BRANCH)
    wt = r.base / ("gh-" + str(abs(hash(msg)) % 10000))
    r.git("worktree", "add", "-q", "--detach", str(wt), pub)
    for rel, text in files.items():
        r.write(rel, text, cwd=wt)
    c = r.commit(msg, cwd=wt)
    r.git("update-ref", MP.UPSTREAM, c)
    r.git("worktree", "remove", "--force", str(wt))
    return c


def _parent(r, c):
    return r.git("rev-parse", c + "^")


def test_first_and_tag(t):
    '''初めての公開: 親の無い「<版> 公開」のコミットと注釈つきのタグ・中身は master の木・作者は noreply・文の 2 行目からは --body-file の中身'''
    with G.TmpRepo() as r:
        r.write("README.md", "readme\n")
        r.commit("first")
        new, made = _make(r, "v1.0.0-oz", body="説明の文\n\nCo-Authored-By: x <x@example.invalid>\n")
        t.ok(made, "作った")
        t.eq(r.git("rev-parse", new + "^{tree}"), r.git("rev-parse", "master^{tree}"), "中身は master の木")
        t.eq(r.git("log", "-1", "--format=%s|%an|%ae|%P", new), f"v1.0.0-oz 公開|{MP.AUTHOR[0]}|{MP.AUTHOR[1]}|", "文・作者・親なし")
        t.ok("説明の文" in r.git("log", "-1", "--format=%b", new), "本文")
        t.eq(r.git("cat-file", "-t", "v1.0.0-oz"), "tag", "注釈つきのタグ")
        t.eq(r.git("rev-parse", "v1.0.0-oz^{commit}"), new, "タグは新しいコミット")
        t.eq(r.git("rev-parse", "--abbrev-ref", "HEAD"), "master", "作業中のブランチは動かさない")


def test_no_github_ref_same_as_before(t):
    '''GitHub の ref が無い・public と同じ・public より後ろ: 前と同じ（親は手元の public・まだ push していない同じ版は作り直す）'''
    with G.TmpRepo() as r:
        old = _start(r)
        r.write("README.md", "v2\n")
        r.commit("two")
        new, made = _make(r, "v1.0.1-oz")
        t.ok(made and _parent(r, new) == old, "親は前の公開")
        r.git("update-ref", MP.UPSTREAM, old)              # GitHub は 1 つ前（まだ push していない）
        r.write("README.md", "v3\n")
        r.commit("three")
        new2, _ = _make(r, "v1.0.1-oz")                    # まだ push していない同じ版を作り直す＝親は前の公開
        t.eq(_parent(r, new2), old, "作り直し")
        r.git("update-ref", MP.UPSTREAM, new2)             # GitHub と同じ
        r.write("README.md", "v4\n")
        r.commit("four")
        new3, _ = _make(r, "v1.0.2-oz")
        t.eq(_parent(r, new3), new2, "GitHub と同じ時")


def test_same_tree_stops(t):
    '''中身が前の公開と同じなら止まる（版を上げずに作らない）'''
    with G.TmpRepo() as r:
        _start(r)
        try:
            _make(r, "v1.0.1-oz")
            t.ok(False, "止まるはず")
        except MP.PublicError as e:
            t.ok("同じです" in str(e), str(e))


def test_github_ahead_not_imported_stops(t):
    '''GitHub でマージした訳が開発の master に無い（取り込み忘れ）は止まって場所を出す（検査だけでも）'''
    with G.TmpRepo() as r:
        _start(r)
        _github_merge(r, {"lang/xx.json": '{"a": "X"}\n', "TRANSLATORS.md": TR2})
        r.write("README.md", "v2\n")
        r.commit("two")
        for kw in ({}, {"check_only": True}):
            try:
                _make(r, "v1.0.1-oz", **kw)
                t.ok(False, f"止まるはず {kw}")
            except MP.PublicError as e:
                t.ok("lang/xx.json" in str(e) and "TRANSLATORS.md" in str(e), str(e))


def test_github_ahead_imported_builds_on_github(t):
    '''取り込んでいれば GitHub の master の上に作る（push は先へ進むだけ）'''
    with G.TmpRepo() as r:
        _start(r)
        up = _github_merge(r, {"lang/xx.json": '{"a": "X"}\n', "TRANSLATORS.md": TR2})
        r.write("lang/xx.json", '{"a": "X"}\n')
        r.write("TRANSLATORS.md", TR2)
        r.write("README.md", "v2\n")
        r.commit("import")
        old = r.git("rev-parse", MP.BRANCH)
        new, made = _make(r, "v1.0.1-oz")
        t.ok(made and _parent(r, new) == up, "親は GitHub の master")
        t.ok(MP.is_ancestor(r.dir, old, new), "前の public の先")
        t.eq(r.git("rev-parse", new + "^{tree}"), r.git("rev-parse", "master^{tree}"), "中身は master の木")


def test_imported_then_edited_elsewhere_is_ok(t):
    '''取り込んだ後に開発の側で別の所を直した（3 方向で GitHub の変更を含む）ならよい'''
    with G.TmpRepo() as r:
        _start(r)
        up = _github_merge(r, {"TRANSLATORS.md": TR2})
        r.write("TRANSLATORS.md", "# Translators\n\n" + TR2)
        r.commit("import and edit")
        new, _ = _make(r, "v1.0.1-oz")
        t.eq(_parent(r, new), up, "親は GitHub の master")


def test_conflicting_edit_needs_keep_dev(t):
    '''GitHub で足した行を開発の側で書き換えた物は止まる・--keep-dev で開発の物を使う'''
    with G.TmpRepo() as r:
        _start(r)
        up = _github_merge(r, {"TRANSLATORS.md": TR1 + "| XX | `xx` |  |\n"})
        r.write("TRANSLATORS.md", TR1 + "| XX | `xx` | v1.0.1 |\n")
        r.commit("import with version")
        try:
            _make(r, "v1.0.1-oz")
            t.ok(False, "止まるはず")
        except MP.PublicError:
            pass
        new, _ = _make(r, "v1.0.1-oz", keep_dev=("TRANSLATORS.md",))
        t.eq(_parent(r, new), up, "--keep-dev")


def test_diverged_stops(t):
    '''GitHub の master が手元の public と関係の無い履歴なら止まる'''
    with G.TmpRepo() as r:
        _start(r)
        other = r.git("commit-tree", r.git("rev-parse", "master^{tree}"), "-m", "elsewhere")
        r.git("update-ref", MP.UPSTREAM, other)
        r.write("README.md", "v2\n")
        r.commit("two")
        try:
            _make(r, "v1.0.1-oz")
            t.ok(False, "止まるはず")
        except MP.PublicError as e:
            t.ok("食い違って" in str(e), str(e))


def test_same_version_already_on_github_stops(t):
    '''出した版の上で GitHub が進んだのに版を上げていない（同じ版を作り直すと GitHub と食い違う）は止まる'''
    with G.TmpRepo() as r:
        _start(r)
        _github_merge(r, {"lang/xx.json": '{"a": "X"}\n'})
        r.write("lang/xx.json", '{"a": "X"}\n')
        r.commit("import")
        try:
            _make(r, "v1.0.0-oz")
            t.ok(False, "止まるはず")
        except MP.PublicError as e:
            t.ok("もう GitHub に出しています" in str(e), str(e))


def test_unpushed_version_rebuilt_after_fetch(t):
    '''先に作った版の push が弾かれ（GitHub が進んでいた）、fetch して作り直す時は GitHub の上に作る'''
    with G.TmpRepo() as r:
        _start(r)
        r.write("README.md", "v2\n")
        r.commit("two")
        _make(r, "v1.0.1-oz")                               # まだ push していない
        pub0 = _parent(r, MP.BRANCH)
        r.git("branch", "-f", "tmp-pub", MP.BRANCH)
        r.git("update-ref", "refs/heads/" + MP.BRANCH, pub0)
        up = _github_merge(r, {"lang/xx.json": '{"a": "X"}\n'})
        r.git("update-ref", "refs/heads/" + MP.BRANCH, r.git("rev-parse", "tmp-pub"))
        r.write("lang/xx.json", '{"a": "X"}\n')
        r.commit("import")
        new, _ = _make(r, "v1.0.1-oz")
        t.eq(_parent(r, new), up, "GitHub の上に作り直す")


def test_public_check_stops(t):
    '''公開の検査が止めたら、コミットもタグも作らない'''
    def bad(repo, rev):
        raise MP.PublicError("公開の検査で止める当たりがあります（作り物）")
    with G.TmpRepo() as r:
        old = _start(r)
        r.write("README.md", "v2\n")
        r.commit("two")
        try:
            _make(r, "v1.0.1-oz", check=bad)
            t.ok(False, "止まるはず")
        except MP.PublicError:
            pass
        t.eq(r.git("rev-parse", MP.BRANCH), old, "public は動かない")
        t.eq(r.git("tag", "--list", "v1.0.1-oz"), "", "タグも作らない")


def test_source_branch(t):
    '''--source: master でなく指定した枝の木から作る（master にまだ公開しない作業がある時）・検査もその枝に流す・無い枝は止まる'''
    seen = []
    with G.TmpRepo() as r:
        old = _start(r)
        r.git("branch", "side")
        r.write("README.md", "まだ出さない物\n")
        r.commit("wip")
        wt = r.base / "side"
        r.git("worktree", "add", "-q", str(wt), "side")
        r.write("README.md", "先に出す物\n", cwd=wt)
        r.commit("side work", cwd=wt)
        new, made = _make(r, "v1.1.0-oz", source="side", check=lambda repo, rev: seen.append(rev))
        t.ok(made, "作った")
        t.eq(r.git("rev-parse", new + "^{tree}"), r.git("rev-parse", "side^{tree}"), "中身は side の木")
        t.eq(_parent(r, new), old, "親は前の公開")
        t.eq(seen, ["side"], "公開の検査も side に流す")
        r.git("worktree", "remove", "--force", str(wt))
        try:
            _make(r, "v1.2.0-oz", source="nai")
            t.ok(False, "止まるはず")
        except MP.PublicError as e:
            t.ok("nai" in str(e), "無い枝の名前を出す")


def test_changelog_head_and_repo_check(t):
    '''CHANGELOG の先頭の版を読む（make_public.py は APP_VERSION と違えば止まる）・本物のリポジトリで --check が通る形'''
    with G.TmpRepo() as r:
        r.write("CHANGELOG.md", "# 変更履歴\n\n## v2.3.0-oz\n\n- **a**\n\n## v2.2.0-oz\n")
        t.eq(MP.changelog_head(r.dir, "CHANGELOG.md"), "v2.3.0-oz", "先頭の版")
        t.eq(MP.changelog_head(r.dir, "CHANGELOG.en.md"), None, "無いファイル")
    for name in ("CHANGELOG.md", "CHANGELOG.en.md"):
        t.ok(MP.changelog_head(H.ROOT, name), f"本物の {name} の先頭の版が読める")
