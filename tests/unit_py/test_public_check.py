"""公開の検査（tools/public_check.py）: 一時フォルダに小さな git のリポジトリを作り、作り物の値で探す所を確かめる。ブラウザは使わない。
本物の値（ユーザー名・PC の名前・サーバーの場所等）はこのファイルに書かない（このファイルも公開される）。偽の値は zz-fake-… の作り物、
IP・UNC・鍵の形の例は、このファイル自身が当たらないように動かした時に字をつなげて作る。
make_release.py が止まること（公開する物を作る前・作った物）もここで確かめる（本物の値は動かした時に PC から読んで一時ファイルにだけ書く）"""
import contextlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT / "tools"))
import public_check as pc  # noqa: E402

NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FAKE_USER = "zz-fake-user-zz"
FAKE_HOST = "zz-fake-host-zz"
FAKE_WORD = "zz-fake-word-zz"
VALUES = [("user-name", FAKE_USER), ("pc-name", FAKE_HOST)]
BS = "\\"
IP_A = "192.168." + "12.34"
IP_B = "10.20." + "30.40"
KEY = "gh" + "p_" + "A" * 36


def _rm(path):
    def onexc(fn, p, ex):   # git の objects は読むだけの印が付いている
        os.chmod(p, stat.S_IWRITE)
        fn(p)
    shutil.rmtree(path, onexc=onexc)


class Repo:
    """一時の git のリポジトリ。中では git の全体・システムの設定と全体の除外（~/.config/git/ignore）を読まない
    （手元の設定で結果が変わらないように。全体の除外は core.excludesFile が無くても読まれる）"""

    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="nlm_pubchk_"))
        self.dir = self.base / "repo"
        self.dir.mkdir()
        cfg = self.base / "empty.gitconfig"
        cfg.write_bytes(b"")
        self._old = {k: os.environ.get(k) for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "XDG_CONFIG_HOME")}
        os.environ["GIT_CONFIG_GLOBAL"] = str(cfg)
        os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
        os.environ["XDG_CONFIG_HOME"] = str(self.base / "xdg")
        self.git("init", "-q", "-b", "master")
        self.git("config", "user.name", "zz-tester")
        self.git("config", "user.email", "zz-tester@zz-fake.invalid")
        self.git("config", "core.autocrlf", "false")
        return self

    def __exit__(self, *a):
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _rm(self.base)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.dir), *args], check=True, capture_output=True, creationflags=NO_WIN)

    def write(self, rel, data):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))

    def commit(self, msg="x"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)

    def run(self, **kw):
        kw.setdefault("values", VALUES)
        kw.setdefault("words", [])
        kw.setdefault("compare", None)
        kw.setdefault("allow_path", self.dir / pc.ALLOW_REL)
        return pc.run(repo=self.dir, **kw)


def _kinds(hits):
    return sorted(h.kind for h in hits)


def _quiet(fn, *a, **kw):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = fn(*a, **kw)
        except SystemExit as ex:
            rc = ex.code
    return rc, out.getvalue() + err.getvalue()


def test_head_and_worktree(t):
    '''コミット済みの値は既定（HEAD）で見つかり、コミットしていない値は既定では見つからず --worktree で見つかる。画面には値を出さない'''
    with Repo() as r:
        r.write("a.txt", f"作業の場所: ({FAKE_USER})\n")
        r.commit()
        r.write("b.txt", f"name={FAKE_HOST}\n")
        head = r.run()
        t.eq([(h.kind, h.path, h.line) for h in head.stops], [("user-name", "a.txt", 1)], "HEAD: コミット済みの値だけ")
        t.eq(head.rc, 1, "HEAD: 止める当たりがあれば終了コード 1")
        wt = r.run(mode="worktree")
        t.eq(sorted((h.kind, h.path) for h in wt.stops), [("pc-name", "b.txt"), ("user-name", "a.txt")], "--worktree: まだ足していない物も")
        text = pc.report(wt, limit=None)
        t.ok(FAKE_USER not in text and FAKE_HOST not in text, "画面・--out に値を出さない（[種類] に置き換える）")
        t.ok("[ユーザー名]" in text and "直し方:" in text, "当たりの所は [種類]・直し方を出す")


def test_binary_names_encodings(t):
    '''UTF-16LE で入ったバイナリの中の値・ファイルの名前（パス）に入った値・Shift_JIS の言葉も見つかる。前後が英数字の所は当たらない'''
    with Repo() as r:
        r.write("bin.dat", b"\x00\x01\xfe" + f"home=C:{BS}Users{BS}{FAKE_USER}".encode("utf-16-le") + b"\x00\xff")
        r.write(f"docs/{FAKE_HOST}-notes.txt", "ふつうの文\n")
        r.write("sjis.txt", "メモ: ぞぞ偽名ぞぞ です\n".encode("cp932"))
        r.write("edge.txt", f"x{FAKE_USER}y artzz-fake-user-zzs\n")
        r.commit()
        res = r.run(words=[(1, "ぞぞ偽名ぞぞ")])
        got = {(h.kind, h.path, h.where) for h in res.stops}
        t.ok(("user-name", "bin.dat", "content") in got, f"UTF-16LE のバイナリ: {got}")
        b = next(h for h in res.stops if h.path == "bin.dat")
        t.ok(b.offset is not None and b.line is None and "utf-16-le" in b.ctx, f"バイナリはバイト目と文字コードを出す: {b.offset} {b.ctx}")
        t.ok(("pc-name", f"docs/{FAKE_HOST}-notes.txt", "name") in got, "ファイルの名前の値")
        t.ok(("word", "sjis.txt", "content") in got, "Shift_JIS で書いた利用者の言葉")
        t.ok(not any(h.path == "edge.txt" for h in res.stops), "前後が英数字の所（別の語の一部）は当たらない")
        t.ok(FAKE_HOST not in pc.report(res, limit=None), "ファイルの名前の値も画面に出さない")


def test_shapes(t):
    '''家の中の IP・Users\\<名前>・UNC・鍵は止め、置き字や例は止めない。ドライブの場所とメールは見るだけ。A のユーザー名の場所は A にまとめる'''
    lines = [
        f"addr {IP_A} / {IP_B}",
        "ver v" + "10.1." + "2.3" + " and 10.0." + "19041.0",               # 版の番号は IP ではない
        f"C:{BS}Users{BS}zzsomeone{BS}Documents",                            # 止める
        f"C:{BS}Users{BS}<name>{BS}x  C:{BS}Users{BS}YourName{BS}x  C:{BS}Users{BS}Public{BS}x  /Users/you/x  %USERPROFILE%",
        "https://zz-fake.invalid/api/" + "users/zzsomebody",                 # URL の中の /users/ は場所ではない
        BS * 2 + "zzbox" + BS + "share" + BS + "a.txt",                      # 止める
        BS * 2 + "server" + BS + "share  " + BS * 2 + "?" + BS + "C:" + BS + "x  " + BS * 2 + "." + BS + "pipe" + BS + "x",
        "code: \"" + BS * 2 + "gain" + BS * 2 + ".nlm\"  \"" + BS * 2 + "nExpert" + BS * 2 + "n\"",   # 文字列の中の区切り・改行
        "code: \"" + BS * 4 + "zzbox2" + BS * 2 + "share\"",               # 止める（コードの中の UNC）
        f"D:{BS}music{BS}zz.ogg",                                            # 見るだけ
        "mail " + "someone" + "@" + "zz-fake.org" + "  x" + "@" + "zz.example  icon" + "@" + "2x.png",
        "token " + KEY,                                                      # 止める
        f"C:{BS}Users{BS}{FAKE_USER}{BS}AppData",                            # A（Users の形にはしない）
    ]
    with Repo() as r:
        r.write("doc.md", "\n".join(lines) + "\n")
        r.commit()
        res = r.run()
        t.eq(_kinds(res.stops), ["ip", "ip", "key", "unc", "unc", "user-name", "users"], "止める当たりの種類")
        users = [h for h in res.stops if h.kind == "users"]
        t.ok(users and "zzsomeone" in users[0].text and users[0].line == 3, f"Users の行: {[(h.line, h.text) for h in users]}")
        t.ok({h.line for h in res.stops if h.kind == "unc"} == {6, 9}, "UNC は文書の形とコードの中の形（例の名前・区切りの書き方は除く）")
        t.eq(_kinds(res.views), ["drive", "drive", "drive", "drive", "drive", "email"], "見るだけ（ドライブ・メール）")
        t.ok(all(h.line != 13 for h in res.hits if h.kind in ("users", "drive")), "A のユーザー名の場所は A の当たりにまとめる")
        t.ok(not any(h.kind == "email" and "example" in h.text for h in res.hits), "例に取っておかれた名前のメールは出さない")


def test_allow_list(t):
    '''許す一覧で形の当たり（C）は消え、PC から読む値（A）は消えない。使われなかった行・why の無い行・A の行は注意に出る'''
    with Repo() as r:
        r.write("a.txt", f"{IP_A}\n{FAKE_USER}\n")
        r.write(pc.ALLOW_REL, '{"allow": ['
                '{"path": "a.txt", "kind": "ip", "text": "192.168.", "why": "例の値"},'
                '{"path": "a.txt", "kind": "user-name", "why": "消せないはず"},'
                '{"path": "nothing/*.txt", "kind": "unc", "why": "使われない"},'
                '{"path": "a.txt", "kind": "email"}]}')
        r.commit()
        res = r.run()
        t.eq(_kinds(res.stops), ["user-name"], "A は残る")
        t.eq([(h.kind, h.allowed) for h in res.allowed], [("ip", "例の値")], "C は許した")
        w = "\n".join(res.warnings)
        t.ok("許す一覧では消せません" in w, "A の行は注意: " + w)
        t.ok("nothing/*.txt" in w and "使われませんでした" in w, "使われなかった行は注意")
        t.ok("why" in w and "a.txt の email" in w, "why の無い行は注意")
        r.write(pc.ALLOW_REL, "{ 壊れた")
        rc, out = _quiet(pc.main, ["--repo", str(r.dir), "--worktree", "--no-compare"], values=VALUES)
        t.eq(rc, 2, "許す一覧が読めなければ終了コード 2: " + out[-200:])


def test_copies(t):
    '''写しのフォルダ（許す一覧の copies）は形の検査をしないが、PC から読む値と鍵は見る'''
    with Repo() as r:
        r.write("vendor/lib/x.js", f"// {IP_A} {FAKE_USER}\n")
        r.write("vendor/lib/y.js", f"var k = '{KEY}';\n")
        r.write("src/a.js", f"// {IP_B}\n")
        r.write(pc.ALLOW_REL, '{"copies": [{"path": "vendor/**", "why": "他人の部品の写し"}, {"path": "gone/**", "why": "無い"}]}')
        r.commit()
        res = r.run()
        got = sorted((h.kind, h.path) for h in res.stops)
        t.eq(got, [("ip", "src/a.js"), ("key", "vendor/lib/y.js"), ("user-name", "vendor/lib/x.js")], "写しは A と鍵だけ")
        t.ok(any("gone/**" in w for w in res.warnings), "当たるファイルの無い copies は注意")


def test_bad_files(t):
    '''.gitignore に当たるのに管理されている物・.claude/ の rules 以外・CLAUDE.local.md・鍵のファイルは止まる。.claude/rules/*.md は止まらない'''
    with Repo() as r:
        r.write(".gitignore", "*.log\n")
        for p in ("x.log", ".claude/settings.local.json", ".claude/rules/style.md", "CLAUDE.local.md", "sub/CLAUDE.local.notes.md",
                  "keys/id_ed25519", ".env", "ok.md"):
            r.write(p, "x\n")
        r.git("add", "-A")
        r.git("add", "-f", "x.log")
        r.commit()
        res = r.run()
        got = sorted((h.kind, h.path) for h in res.stops)
        t.eq(got, [("file", ".claude/settings.local.json"), ("file", ".env"), ("file", "CLAUDE.local.md"),
                   ("file", "keys/id_ed25519"), ("file", "sub/CLAUDE.local.notes.md"), ("ignored", "x.log")], "止まる物")
        r.write(pc.ALLOW_REL, '{"allow": [{"path": "x.log", "kind": "ignored", "why": "わざと入れたログの見本"}]}')
        res = r.run(mode="worktree")
        t.ok(not any(h.path == "x.log" for h in res.stops) and any(h.path == "x.log" for h in res.allowed), "D も許す一覧で許せる")


def test_words_file(t):
    '''利用者の言葉の一覧（git の管理外）の言葉を探す・「-値」の行の値は単独の語では探さない。一覧が管理に入っていたら何も調べずに終了コード 2'''
    with Repo() as r:
        r.write(".gitignore", "/tools/public_check.local.txt\n")
        r.write(pc.WORDS_REL, f"# 注釈の行\n\n{FAKE_WORD}   # 実在の名前の代わり\n-{FAKE_USER}\n")
        r.write("a.txt", f"{FAKE_WORD} と {FAKE_USER}\n")
        r.write("b.txt", f"C:{BS}Users{BS}{FAKE_USER}{BS}x\n")
        r.commit()
        res = r.run(words=None)
        t.eq(res.words_state, "あり", "一覧を読んだ")
        t.eq(sorted((h.kind, h.path) for h in res.stops), [("users", "b.txt"), ("word", "a.txt")],
             "言葉は見つかり、-値 の値は単独では探さない（Users\\<名前> の形は探す）")
        t.ok(res.stops[0].kind in ("word", "users") and "3 行目" in pc.report(res), "どの行の言葉かを出す")
        t.eq(res.removed, 1, "-値 で外した数")
        t.ok(FAKE_WORD not in pc.report(res, limit=None), "言葉も画面に出さない")
        r.git("add", "-f", pc.WORDS_REL)
        res = r.run(words=None)
        t.ok(res.guard and res.rc == 2 and not res.hits and res.files == 0, f"管理に入ったら何も調べずに止まる: {res.guard}")
        rc, out = _quiet(pc.main, ["--repo", str(r.dir), "--worktree"])
        t.ok(rc == 2 and "止めました" in out, "main も終了コード 2: " + out[-200:])
        r.git("rm", "-q", "--cached", pc.WORDS_REL)
        r.write(".gitignore", "")
        res = r.run(words=None, mode="worktree")
        t.ok(res.guard and ".gitignore" in res.guard, f".gitignore で外されていなければ止まる: {res.guard}")


def test_dir_and_containers(t):
    '''--dir: zip の中（入れ子も）・tar.gz の中の値も見つかる。PyInstaller の exe は「中を見ていない物」に出る。形の検査はしない'''
    with Repo() as r, tempfile.TemporaryDirectory(prefix="nlm_pubchk_dir_") as td:
        d = Path(td)
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("x.txt", f"user={FAKE_USER}")
        with zipfile.ZipFile(d / "pkg.zip", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("inner/conf.txt", f"home={FAKE_USER}\n")
            z.writestr("inner/n.zip", inner.getvalue())
        tb = io.BytesIO()
        with tarfile.open(fileobj=tb, mode="w:gz") as tf:
            data = f"host {FAKE_HOST}\n".encode()
            ti = tarfile.TarInfo("src/readme.txt")
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        (d / "src.tar.gz").write_bytes(tb.getvalue())
        (d / "app.exe").write_bytes(b"MZ" + b"\0" * 64 + pc.PYI_COOKIE + b"\0" * 32)
        (d / "plain.txt").write_text(f"addr {IP_A}\n", encoding="utf-8")
        res = r.run(mode="dir", dirs=[d])
        got = sorted((h.kind, h.path) for h in res.stops)
        t.eq(got, [("pc-name", "src.tar.gz!src/readme.txt"), ("user-name", "pkg.zip!inner/conf.txt"),
                   ("user-name", "pkg.zip!inner/n.zip!x.txt")], "入れ物の中の値")
        t.ok(any(p == "app.exe" and "PyInstaller" in w for p, w in res.unread), f"中を見ていない物: {res.unread}")
        t.ok("中を見ていない物" in pc.report(res), "画面にも出す")
        res = r.run(mode="dir", dirs=[d / "pkg.zip"])
        t.eq(len(res.stops), 2, "--dir はファイル 1 つも受ける")


def test_compare_marks(t):
    '''--compare: 比べる版（既定は public）にも同じ当たりがある物は「公開済み」、無い物は「新しい」'''
    with Repo() as r:
        r.write("a.txt", f"{FAKE_USER}\n")
        r.commit("1")
        r.git("branch", "public")
        r.write("a.txt", f"{FAKE_USER}\n{FAKE_USER}\n")
        r.write(f"{FAKE_HOST}.txt", "x\n")
        r.write("b.txt", f"{FAKE_USER}\n")
        r.commit("2")
        res = r.run(compare="auto")
        t.ok(res.compare and res.compare.startswith("public"), f"比べた版: {res.compare}")
        marks = sorted((h.path, h.where, h.mark) for h in res.stops)
        t.eq(marks, [("a.txt", "content", "公開済み"), ("a.txt", "content", "新しい"), ("b.txt", "content", "新しい"),
                     (f"{FAKE_HOST}.txt", "name", "新しい")], "印")
        t.ok("［新しい］" in pc.report(res), "画面に印")
        t.ok(all(h.mark is None for h in r.run(compare=None).stops), "比べない時は印なし")


def test_exit_codes(t):
    '''終了コード: 当たり無し 0・止める当たり 1・使い方の誤り 2。日本語を表せない出力先でも落ちない'''
    with Repo() as r:
        r.write("ok.txt", "ふつうの文\n")
        r.commit()
        rc, out = _quiet(pc.main, ["--repo", str(r.dir), "--no-compare"], values=VALUES)
        t.eq(rc, 0, "当たり無し: " + out[-200:])
        r.write("bad.txt", f"{FAKE_USER}\n")
        out_file = r.base / "all.txt"
        rc, out = _quiet(pc.main, ["--repo", str(r.dir), "--worktree", "--out", str(out_file)], values=VALUES)
        t.eq(rc, 1, "止める当たり")
        full = out_file.read_text(encoding="utf-8")
        t.ok("bad.txt" in full and FAKE_USER not in full, "--out に全部（値は [種類]）")
        for argv in (["--bogus"], ["--repo", str(r.dir), "--rev", "no-such-rev"], ["--repo", str(r.dir), "--dir", str(r.base / "none")],
                     ["--repo", str(r.dir), "--dir", "x", "--rev", "HEAD"]):
            rc, out = _quiet(pc.main, argv, values=VALUES)
            t.eq(rc, 2, f"使い方の誤り {argv[-2:]}: {out.strip()[-120:]}")
        # 本物の値で別のプロセスとして流す（一時のリポジトリには本物の値は無い）。出力先の文字コードが ascii でも落ちない
        env = dict(os.environ, PYTHONIOENCODING="ascii")
        p = subprocess.run([sys.executable, str(H.ROOT / "tools" / "public_check.py"), "--repo", str(r.dir), "--no-compare"],
                           capture_output=True, env=env, creationflags=NO_WIN, timeout=120)
        txt = p.stdout.decode("utf-8", "replace")
        t.eq(p.returncode, 0, "別のプロセス: " + (txt + p.stderr.decode("utf-8", "replace"))[-300:])
        t.ok("公開の検査" in txt and "この道具では見つからない物" in txt, "日本語は UTF-8 で出す・最後に見つからない物の一覧")


def _real_needles():
    words, _ = pc.load_words(H.ROOT)
    return pc.make_needles(pc.pc_values(H.ROOT), words)[0]


def test_no_real_values_in_tool(t):
    '''道具・許す一覧・このテストに、動かした PC の本物の値（ユーザー名・PC の名前・場所・サーバー・メール）が入っていない'''
    needles = _real_needles()
    t.info("この PC で探した値: " + "・".join(sorted({n.label for n in needles})) + f"（{len(needles)} 個）")
    t.ok(any(n.kind == "repo-dir" for n in needles), "リポジトリの場所は必ず探す")
    for rel in ("tools/public_check.py", pc.ALLOW_REL, "tests/unit_py/test_public_check.py"):
        hits = pc.scan_values((H.ROOT / rel).read_bytes(), needles)
        t.eq([n.label for _, _, n, _ in hits], [], f"{rel} に本物の値が無い")
        hits = pc.scan_values(rel.encode(), needles)
        t.eq(hits, [], f"{rel} の名前に本物の値が無い")


def test_make_release_stops(t):
    '''make_release.py は公開の検査で止める当たりがあれば止まり（作った物は消す）、無ければ進む'''
    import make_release
    needles = _real_needles()
    if not needles:
        t.skip("この PC で探す値がありません")
    with tempfile.TemporaryDirectory(prefix="nlm_pubchk_rel_") as td:
        d = Path(td)
        (d / "ok.txt").write_text("ふつうの文\n", encoding="utf-8")
        rc, out = _quiet(make_release.check_public, "テストのフォルダ", mode="dir", dirs=[d])
        t.ok(rc is None and "止める当たり 0" in out, "当たり無しは進む: " + out[-200:])
        made = d / "made.zip"
        made.write_bytes(b"PK")
        (d / "bad.txt").write_text("値: " + needles[0].value + "\n", encoding="utf-8")   # 本物の値は一時ファイルにだけ書く
        rc, out = _quiet(make_release.check_public, "テストのフォルダ", cleanup=[made], mode="dir", dirs=[d])
        t.eq(rc, 1, "止める当たりで止まる（fail）")
        t.ok(not made.exists(), "作った物は消す")
        t.ok(needles[0].value.lower() not in out.lower(), "画面に値を出さない")
