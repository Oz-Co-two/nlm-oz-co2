"""unit_py の部品: 一時の git のリポジトリ（訳の PR の確かめ test_packcheck.py・公開のコミットの道具 test_make_public.py が使う）。
中では git の全体・システムの設定と全体の除外（~/.config/git/ignore）を読まない（手元の設定で結果が変わらないように）。ネットワークには触らない。"""
import contextlib
import io
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ENV = {"GIT_AUTHOR_NAME": "zz-tester", "GIT_AUTHOR_EMAIL": "zz-tester@zz-fake.invalid",
       "GIT_COMMITTER_NAME": "zz-tester", "GIT_COMMITTER_EMAIL": "zz-tester@zz-fake.invalid"}


def _rm(path):
    def onexc(fn, p, ex):   # git の objects は読むだけの印が付いている
        os.chmod(p, stat.S_IWRITE)
        fn(p)
    shutil.rmtree(path, onexc=onexc)


class TmpRepo:
    """with TmpRepo() as r: r.dir に git のリポジトリ（master）。r.git(...)・r.write(...)・r.commit(...)。抜ける時に消して環境変数を戻す"""

    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="nlm_tmpgit_"))
        self.dir = self.base / "repo"
        self.dir.mkdir()
        cfg = self.base / "empty.gitconfig"
        cfg.write_bytes(b"")
        keys = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "XDG_CONFIG_HOME", *ENV)
        self._old = {k: os.environ.get(k) for k in keys}
        os.environ.update({"GIT_CONFIG_GLOBAL": str(cfg), "GIT_CONFIG_NOSYSTEM": "1", "XDG_CONFIG_HOME": str(self.base / "xdg"), **ENV})
        self._cwd = os.getcwd()
        self.git("init", "-q", "-b", "master")
        self.git("config", "core.autocrlf", "false")
        return self

    def __exit__(self, *a):
        os.chdir(self._cwd)
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _rm(self.base)

    def git(self, *args, input=None, cwd=None):
        p = subprocess.run(["git", "-C", str(cwd or self.dir), *args], capture_output=True, input=input, creationflags=NO_WIN)
        if p.returncode != 0:
            raise AssertionError(f"git {' '.join(args[:3])}: {p.stderr.decode('utf-8', 'replace').strip()}")
        return p.stdout.decode("utf-8").strip()

    def write(self, rel, data, cwd=None):
        p = Path(cwd or self.dir) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return p

    def commit(self, msg="x", cwd=None):
        self.git("add", "-A", cwd=cwd)
        self.git("commit", "-q", "--allow-empty", "-m", msg, cwd=cwd)
        return self.git("rev-parse", "HEAD", cwd=cwd)

    def entry(self, path, mode, sha, msg=None):
        """作業フォルダを使わずに、path を mode（120000＝シンボリックリンク・160000＝サブモジュール・100755 等）にしたコミットを作る"""
        self.git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}")
        self.git("commit", "-q", "-m", msg or f"{mode} {path}")

    def chdir(self):
        os.chdir(self.dir)


def quiet(fn, *a, **kw):
    """fn を呼んで (戻り値, 画面に出した字)。SystemExit の値も戻り値にする"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            rc = fn(*a, **kw)
        except SystemExit as ex:
            rc = ex.code
    return rc, out.getvalue()
