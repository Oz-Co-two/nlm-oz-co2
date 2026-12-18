"""サーバーが書く .nlmf への上書き（serve.py の /__project/save・PROJECTS.save・_write_project・2026-12-17。ダブルクリックで開いたファイルで確かめる）。
以前は、空にしてから書いていた＝書いている途中で落ちる・空き容量が足りない・NAS が切れると 0 バイトになった（exe で再現した）。
今は同じフォルダの一時ファイルに書き終えてから置き換える。途中で落ちた所は本物の子プロセスを止めて作り、ほかの失敗は serve の中の open・os の差し替えか、本物の権限で起こす。"""
import errno
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import types
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

OLD, NEW = '{"format":"nlmf","n":1}', '{"format":"nlmf","n":2,"title":"あたらしい中身"}'
EVERYONE, GUESTS = "*S-1-1-0", "*S-1-5-32-546"


def _quiet(*cmd):
    return subprocess.run(list(cmd), capture_output=True, text=True, errors="replace")


@contextmanager
def _file(text=OLD, name="歌.nlmf"):
    """一時フォルダの .nlmf を「ダブルクリックで開いたファイル」にする → (serve, パス)"""
    s = H.server().serve
    d = Path(tempfile.mkdtemp(prefix="nlm_unitpy_save_"))
    p = d / name
    if text is not None:
        p.write_text(text, encoding="utf-8")
    old, s.OPEN_FILE = s.OPEN_FILE, str(p)
    try:
        yield s, p
    finally:
        s.OPEN_FILE = old


def _save(text=NEW):
    s = H.server().serve
    return H.post_json("/__project/save", {"target": s.PROJECTS.add(s.OPEN_FILE), "text": text, "song": "曲"})


def _names(p):
    return sorted(x.name for x in p.parent.iterdir())


def _full(*a, **k):
    raise OSError(errno.ENOSPC, "No space left on device")


@contextmanager
def _patched(mod, name, value):
    """モジュールの名前を一時だけ差し替える（open は serve.py の中の名前として足す）"""
    had, old = name in vars(mod), getattr(mod, name, None)
    setattr(mod, name, value)
    try:
        yield
    finally:
        setattr(mod, name, old) if had else delattr(mod, name)


def _open_with(write=None, deny=None):
    """open の代わり: write＝書き込む時に呼ぶ物（失敗を起こす）・deny(path, mode)＝開くのを拒む"""
    import builtins

    def fake(path, mode="r", *a, **k):
        if deny and deny(str(path), mode):
            raise PermissionError(errno.EACCES, "Permission denied")
        f = builtins.open(path, mode, *a, **k)
        if write and set(mode) & set("wx+"):
            class W:   # 書き込みだけを差し替えて、ほかは本物へ
                def __enter__(self):
                    return self

                def __exit__(self, *e):
                    f.close()

                def __getattr__(self, n):
                    return getattr(f, n)

                def write(self, b):
                    f.write(b[:5])
                    f.flush()
                    return write()
            return W()
        return f
    return fake


def test_save_writes_same_bytes(t):
    '''書いた中身・改行は今までの open(…, 'w') と同じ。一時ファイルは残らない。消されていたら作り直す'''
    with _file() as (s, p):
        for text in (NEW, '{\n "a": "改\\n行\u2028"\r\n}', '{"a":1}'):
            q = p.parent / "比べる"
            with open(q, "w", encoding="utf-8") as f:
                f.write(text)
            want = q.read_bytes()
            q.unlink()
            t.eq(_save(text), (200, {"ok": True, "name": "歌.nlmf", "mapDir": False}), "保存")
            t.eq((p.read_bytes(), _names(p)), (want, ["歌.nlmf"]), "中身・フォルダの中")
        p.unlink()
        t.eq((_save()[1]["ok"], p.read_text(encoding="utf-8"), _names(p)), (True, NEW, ["歌.nlmf"]), "開いた後に消されたファイルは作り直す")


def test_save_refuses_bad_body(t):
    '''本文が無い・空・文字でない・JSON の物でない要求は、書かずに失敗を返す（前は、本文が無いと空で上書きした）'''
    with _file() as (s, p):
        for b in ({}, {"text": ""}, {"text": None}, {"text": 5}, {"text": {"a": 1}}, {"text": "abc"}, {"text": "{abc}"}, {"text": "[]"}, {"text": "{}"}, {"text": '{"a":1'}, [], "x", None):
            body = {**b, "target": s.PROJECTS.add(str(p))} if isinstance(b, dict) else b   # 保存先は正しい＝中身の確かめだけで断る
            t.eq((H.post_json("/__project/save", body), p.read_text(encoding="utf-8")), ((400, {"ok": False, "error": "bad-request"}), OLD), f"本文 {json.dumps(b)}")
        for raw in (b"", b"{", b"\xff\xfe"):
            st, _, body = H.req("POST", "/__project/save", headers={"X-NLM-Request": "1"}, body=raw)
            t.eq((st, json.loads(body)["ok"], p.read_text(encoding="utf-8")), (400, False, OLD), f"生の本文 {raw!r}")
        big = '{"a":"' + "x" * (s._SAVE_PARSE_MAX + 10)
        t.eq((_save(big)[1], p.read_text(encoding="utf-8")), ({"ok": False, "error": "bad-request"}, OLD), "大きい物も、終わりが欠けていれば書かない")
        t.eq((_save(big + '"}')[1]["ok"], p.stat().st_size), (True, len(big) + 2), "大きい物")
        t.eq(_names(p), ["歌.nlmf"], "一時ファイルは残らない")


def test_save_survives_crash_while_writing(t):
    '''書いている途中でアプリが落ちても、元のファイルは元の中身のまま（本物の子プロセスを、書いた直後・置き換える前に止める）。残った一時ファイルは後の保存で片付ける'''
    with _file() as (s, p):
        code = ("import os,sys; sys.path.insert(0,sys.argv[1]); import serve,builtins\n"
                "class F:\n"
                "  def __init__(self,f): self.f=f\n"
                "  def __enter__(self): return self\n"
                "  def __exit__(self,*e): self.f.close()\n"
                "  def __getattr__(self,n): return getattr(self.f,n)\n"
                "  def write(self,b): self.f.write(b[:9]); self.f.flush(); os._exit(7)\n"
                "serve.open=lambda p,m='r',*a,**k: F(builtins.open(p,m,*a,**k)) if set(m)&set('wx') else builtins.open(p,m,*a,**k)\n"
                "h=object.__new__(serve.NoCacheHandler); h.path='/__project/save'; h._access_ok=lambda write=False: True; h._raw=None; h.command='POST'\n"
                "import json; body=json.loads(sys.argv[2]); body['target']=serve.PROJECTS.add(serve.OPEN_FILE)\n"
                "h._raw_body=lambda: json.dumps(body).encode('utf-8'); h._reply=lambda *a: print(a)\n"
                "h.do_POST()\n")
        env = {**os.environ, "NLM_OPEN_FILE": str(p), "NLM_DATA_DIR": tempfile.mkdtemp(prefix="nlm_unitpy_crash_"), "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run([sys.executable, "-c", code, str(H.ROOT), json.dumps({"text": NEW})], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        t.eq(r.returncode, 7, f"書いている途中で落ちた: {r.stdout} {r.stderr[-400:]}")
        t.eq(p.read_text(encoding="utf-8"), OLD, "元の中身のまま")
        left = [n for n in _names(p) if n != "歌.nlmf"]
        t.ok(len(left) == 1 and s._SAVE_TMP_RE.fullmatch(left[0]), f"残った一時ファイル: {left}")
        mine = {"~nlm-メモ.tmp": "利用者", "~nlm-0123456789abcdef.tmp.txt": "利用者"}
        for n, x in mine.items():
            (p.parent / n).write_text(x, encoding="utf-8")
            os.utime(p.parent / n, (1, 1))
        t.eq((_save()[1]["ok"], left[0] in _names(p)), (True, True), "新しい物（ほかの NLM が書いている途中かもしれない）は消さない")
        os.utime(p.parent / left[0], (time.time() - 3600,) * 2)
        t.eq((_save()[1]["ok"], _names(p)), (True, sorted(["歌.nlmf", *mine])), "古い物は次の保存で片付ける。形の違う名前の物には触らない")


def test_save_disk_full(t):
    '''空き容量が足りない: 元の中身を残したまま失敗を返す（種類 no-space）・一時ファイルは残さない・その場での上書きもしない'''
    with _file() as (s, p):
        with _patched(s, "open", _open_with(write=_full)):
            t.eq(_save(), (200, {"ok": False, "error": "no-space"}), "失敗の種類")
        t.eq((p.read_text(encoding="utf-8"), _names(p)), (OLD, ["歌.nlmf"]), "元の中身のまま")
        real = s.os.fsync
        with _patched(s.os, "fsync", _full):
            t.eq((_save()[1], p.read_text(encoding="utf-8"), _names(p)), ({"ok": False, "error": "no-space"}, OLD, ["歌.nlmf"]), "書き終わりの確かめで足りない時")
        t.ok(s.os.fsync is real, "差し替えを戻した")
        t.eq((_save()[1]["ok"], p.read_text(encoding="utf-8")), (True, NEW), "空けば保存できる")


def test_save_network_lost(t):
    '''書いている途中で保存先が切れた（NAS など）: 元の中身のまま write-failed'''
    def lost():
        raise OSError(errno.EINVAL, "Invalid argument")
    with _file() as (s, p):
        with _patched(s, "open", _open_with(write=lost)):
            t.eq(_save()[1], {"ok": False, "error": "write-failed"}, "失敗の種類")
        t.eq((p.read_text(encoding="utf-8"), _names(p)), (OLD, ["歌.nlmf"]), "元の中身のまま")


def test_save_replace_refused(t):
    '''ほかのソフトが開いていて置き換えを拒む（本物の開きっぱなし）: 控えが取れていれば、その場で上書きする。少しの間だけなら待って置き換える。控えが取れなければ書かない'''
    s0 = H.server().serve
    with _file() as (s, p):
        ino = os.stat(p).st_ino
        with open(p, "rb"):   # 読み書きは許すが、消す・置き換えるのは許さない開き方
            t0 = time.monotonic()
            t.eq(_save()[1]["ok"], True, "開かれたままでも保存できる")
            t.ok(time.monotonic() - t0 > 0.5, "すぐには諦めず、やり直してから")
            t.eq((p.read_text(encoding="utf-8"), os.stat(p).st_ino == ino, _names(p)), (NEW, True, ["歌.nlmf"]), "その場で上書き（同じファイルのまま）・一時ファイルは残らない")
            t.ok(any(x["name"] == "歌.nlmf" and any(i["kind"] == "before" for i in x["items"]) for x in s.BACKUPS.list()["projects"]), "上書きする前の控えがある")
            t.eq((_save(OLD)[1]["ok"], p.read_text(encoding="utf-8")), (True, OLD), "短くなっても、後ろに前の中身が残らない")

            def no_backup(*a, **k):
                raise s0.BackupError("write-failed")
            with _patched(s.BACKUPS, "put", no_backup):
                t.eq((_save()[1], p.read_text(encoding="utf-8"), _names(p)), ({"ok": False, "error": "write-failed"}, OLD, ["歌.nlmf"]), "控えが取れない時は、その場では書かない")
        real, n = os.replace, [0]

        def busy(a, b):
            if str(b) == str(p):
                n[0] += 1
                if n[0] <= 3:
                    raise PermissionError(errno.EACCES, "Permission denied")
            return real(a, b)
        with _patched(s.os, "replace", busy):
            t.eq((_save()[1]["ok"], p.read_text(encoding="utf-8"), n[0], os.stat(p).st_ino == ino), (True, NEW, 4, False), "少しの間だけ拒まれた時は、待って置き換える")
        with _patched(s.BACKUPS, "put", no_backup):
            t.eq((_save(OLD)[1]["ok"], p.read_text(encoding="utf-8")), (True, OLD), "置き換えられる時は、控えが取れなくても保存する（元の中身が失われる時が無い）")


def test_save_folder_without_create(t):
    '''フォルダに新しいファイルを作れない（本物の権限で禁じる）: その場で上書きする。その時に空きが足りなければ、元の中身のまま'''
    if os.name != "nt":
        return
    with _file() as (s, p):
        _quiet("icacls", str(p.parent), "/deny", EVERYONE + ":(WD)")
        try:
            try:
                (p.parent / "x.tmp").write_text("x")
                t.ok(False, "準備: フォルダに新しいファイルを作れないはず")
            except PermissionError:
                pass
            t.eq((_save()[1]["ok"], p.read_text(encoding="utf-8")), (True, NEW), "その場で上書き")
            with _patched(s, "open", _open_with(write=_full)):
                t.eq(_save(OLD)[1], {"ok": False, "error": "half"}, "その場で書く途中の失敗は half")
        finally:
            _quiet("icacls", str(p.parent), "/remove:d", EVERYONE)
        p.write_text(OLD, encoding="utf-8")

        class Full:   # 長さを伸ばせない（空きが無い）ファイル
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *e):
                self.f.close()

            def __getattr__(self, n):
                return getattr(self.f, n)

            def truncate(self, n=None):
                if n is not None and n > len(OLD):
                    self.f.truncate(n - 3)   # 途中まで伸びてから失敗
                    _full()
                return self.f.truncate(n) if n is not None else self.f.truncate()
        import builtins
        with _patched(s, "open", lambda *a, **k: Full(builtins.open(*a, **k))):
            try:
                s._overwrite(str(p), NEW.encode("utf-8"))
                t.ok(False, "空きが足りなければ失敗するはず")
            except OSError as e:
                t.ok(s._disk_full(e), "空き容量の失敗")
        t.eq(p.read_text(encoding="utf-8"), OLD, "その場での上書きも、空きが足りなければ元の中身に触らない")


def test_save_readonly_and_locked(t):
    '''読み取り専用・ほかのソフトが書き込みを禁じて開いているファイルは書き替えず、種類 denied を返す（読み取り専用の印も外さない）'''
    with _file() as (s, p):
        os.chmod(p, stat.S_IREAD)
        try:
            t.eq((_save()[1], p.read_text(encoding="utf-8"), _names(p)), ({"ok": False, "error": "denied"}, OLD, ["歌.nlmf"]), "読み取り専用")
            t.ok(not os.stat(p).st_mode & stat.S_IWRITE, "印はそのまま")
        finally:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
        if os.name != "nt":
            return
        _quiet("icacls", str(p), "/deny", EVERYONE + ":(WD)")
        try:
            t.eq((_save()[1], p.read_text(encoding="utf-8"), _names(p)), ({"ok": False, "error": "denied"}, OLD, ["歌.nlmf"]), "権限で書き込みを禁じたファイルも、置き換えない")
        finally:
            _quiet("icacls", str(p), "/remove:d", EVERYONE)
        t.eq(_save()[1]["ok"], True, "外せば保存できる")


def _acl(p):
    """権限の一覧（ファイル名を除いた icacls の行。(I)＝フォルダから受け継いだ物）"""
    return sorted(x.replace(str(p), "").strip() for x in _quiet("icacls", str(p)).stdout.splitlines()[:-1] if x.strip())


def test_save_keeps_file_properties(t):
    '''置き換えても変わらない物: 隠し属性・そのファイルだけに付けた権限・作った日時。ふつうのファイルの権限は、フォルダから受け継いだ物のまま'''
    if os.name != "nt":
        return
    with _file() as (s, p):
        plain, made = _acl(p), os.stat(p).st_birthtime
        t.eq((_save()[1]["ok"], _acl(p), os.stat(p).st_birthtime), (True, plain, made), "ふつうのファイル")
        _quiet("attrib", "+h", str(p))
        _quiet("icacls", str(p), "/grant", GUESTS + ":(R)")
        mine, ino = _acl(p), os.stat(p).st_ino
        t.ok(mine != plain and any("(I)" in x for x in mine), f"準備: このファイルだけの権限と、受け継いだ権限: {mine}")
        t.eq((_save(OLD)[1]["ok"], p.read_text(encoding="utf-8"), os.stat(p).st_ino != ino), (True, OLD, True), "置き換えて保存")
        t.eq((_acl(p), bool(os.stat(p).st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN)), (mine, True), "権限・隠し属性が残る")
        _quiet("icacls", str(p.parent), "/grant", GUESTS + ":(OI)(CI)(W)")
        t.ok(any("(I)" in x and "(W)" in x for x in _acl(p)), f"フォルダの権限を後から変えても、今までどおり受け継ぐ: {_acl(p)}")


def test_save_links(t):
    '''ハードリンク（同じ中身の別の名前）は、どちらの名前でも新しい中身になる。シンボリックリンク・ジャンクションは残して、先のファイルを書き替える'''
    with _file() as (s, p):
        other = p.parent / "別名.nlmf"
        os.link(p, other)
        t.eq((_save()[1]["ok"], p.read_text(encoding="utf-8"), other.read_text(encoding="utf-8"), os.path.samefile(p, other)), (True, NEW, NEW, True), "ハードリンク")
    with _file() as (s, p):
        base = Path(tempfile.mkdtemp(prefix="nlm_unitpy_link_"))
        j = base / "フォルダ"
        ok = _quiet("cmd", "/c", "mklink", "/J", str(j), str(p.parent)).returncode == 0 if os.name == "nt" else not os.symlink(p.parent, j)
        t.ok(ok, "準備: ジャンクション")
        s.OPEN_FILE = str(j / p.name)
        t.eq((_save()[1]["ok"], p.read_text(encoding="utf-8"), _names(p)), (True, NEW, ["歌.nlmf"]), "ジャンクションの先のファイル")
        link = base / "リンク.nlmf"
        try:
            os.symlink(p, link)
        except OSError:   # 作れない PC（Windows は開発者モードか管理者だけ）: リンクだと答えさせて、先のファイルを書き替える所だけを見る
            real = os.path.realpath
            with _patched(s.os.path, "islink", lambda q: str(q) == str(link)), _patched(s.os.path, "realpath", lambda q, **k: str(p) if str(q) == str(link) else real(q, **k)):
                s._write_project(str(link), OLD.encode("utf-8"), False)
            t.eq((p.read_text(encoding="utf-8"), link.exists(), _names(p)), (OLD, False, ["歌.nlmf"]), "シンボリックリンクの先のファイル（差し替え）")
            return
        s.OPEN_FILE = str(link)
        t.eq((_save(OLD)[1]["ok"], p.read_text(encoding="utf-8"), link.is_symlink(), _names(p)), (True, OLD, True, ["歌.nlmf"]), "シンボリックリンクの先のファイル")
        t.eq(sorted(x.name for x in base.iterdir()), ["フォルダ", "リンク.nlmf"], "リンクの側のフォルダにも残さない")


def test_openarg_get_broken(t):
    '''開く側: 空のファイルは空の文字のまま返し、文字として読めないファイルは種類 broken・読めない時は read-failed（名前も返す＝画面が知らせる）。先頭の BOM は読み飛ばす'''
    with _file("") as (s, p):
        get = lambda: json.loads(H.req("GET", "/__openarg")[2])   # noqa: E731
        t.eq({k: get().get(k) for k in ("ok", "text", "name")}, {"ok": True, "text": "", "name": "歌.nlmf"}, "空")
        p.write_bytes(b"\xff\xfe\x00{")
        t.eq(get(), {"ok": False, "error": "broken", "name": "歌.nlmf"}, "文字として読めない")
        p.write_bytes(b"\xef\xbb\xbf" + OLD.encode())
        t.eq(get()["text"], OLD, "BOM")
        with _patched(s, "open", _open_with(deny=lambda q, m: q == str(p))):
            t.eq(get(), {"ok": False, "error": "read-failed", "name": "歌.nlmf"}, "読めない")


def test_native_out_dirs_record(t):
    '''書き出し先の記録（config/native_out_dirs.json・app.py の _NativeAccess）も、書きかけで失敗したら前の記録が残る'''
    sys.modules.setdefault("webview", types.SimpleNamespace())
    sys.path.insert(0, str(H.ROOT))
    import app
    d = Path(tempfile.mkdtemp(prefix="nlm_unitpy_dirs_"))
    f = d / "config" / "native_out_dirs.json"
    app._NativeAccess(str(f)).approve_dir(str(d))
    before = f.read_bytes()
    t.ok(json.loads(before)["out_dirs"], "準備: 1 つ記録した")
    a = app._NativeAccess(str(f))
    with _patched(app.json, "dump", _full):
        a.approve_dir(str(d / "別"))
    t.eq(f.read_bytes(), before, "前の記録のまま")
    a.approve_dir(str(d / "別2"))
    t.eq((len(json.loads(f.read_bytes())["out_dirs"]), [x.name for x in f.parent.iterdir()]), (3, ["native_out_dirs.json"]), "次の記録で全部入る")
