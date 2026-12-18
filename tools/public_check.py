"""公開の検査: 公開される中身に、PC の中の場所・ユーザー名・メール・サーバーの場所・鍵などが紛れていないかを探す。
使い方・探す物・許す一覧の書き方・この道具では見つからない物は tools/README.md「公開の検査（public_check.py）」。

公開は master の中身（tree）をそのまま GitHub へ出す＝git が管理している物は全部が公開される（外す一覧は無い）。

  .venv-build/Scripts/python.exe tools/public_check.py                 コミット済みの HEAD（公開される中身そのもの）
  .venv-build/Scripts/python.exe tools/public_check.py --rev <rev>     別の版
  .venv-build/Scripts/python.exe tools/public_check.py --worktree      作業中のファイル（コミットの前に）
  .venv-build/Scripts/python.exe tools/public_check.py --dir <場所>    git と関係ないフォルダ・ファイル（配布の zip を作る元など。何度でも）
      --compare <rev>   当たりがその版にもある（公開済み）／無い（新しい）の印。既定は public（あれば）。--no-compare で付けない
      --out <ファイル>  全部の当たりを UTF-8 で書く（画面は種類ごとに上位 30 件まで）

探す値そのもの（ユーザー名・ホスト名・メール等）はこのファイルに書かない（このファイルも公開される）。動かした時に PC から読む
（pc_values）。探す所（Scanner・run）は値を引数で受ける＝テストは作り物の値で呼ぶ。画面・--out には値を出さず [種類] に置き換える
（出力を人に見せても値が漏れない）。
利用者の言葉の一覧 tools/public_check.local.txt（git の管理外）: 1 行 1 語で足すと探す。「-値」の行は、PC から読んだ値のうち
ありふれた言葉の物を単独の語では探さない（その値を含む場所は探し続ける）。
終了コード: 0＝止める当たりなし / 1＝止める当たりあり / 2＝使い方・環境の誤り
（利用者の言葉の一覧 tools/public_check.local.txt が git の管理に入っている時も 2＝何も調べずに止まる。中身が公開されるため）。
make_release.py（公開する物を作る前）と rules のテスト（作業中のファイル）もこの道具を呼ぶ。
"""
import argparse
import bz2
import fnmatch
import gzip
import io
import json
import lzma
import os
import re
import socket
import subprocess
import sys
import tarfile
import time
import zipfile
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ALLOW_REL = "tools/public_check_allow.json"
WORDS_REL = "tools/public_check.local.txt"   # 利用者の言葉の一覧（git の管理外・.gitignore 済み）
TOP = 30          # 画面に出す数（種類ごと）
CTX = 40          # 前後に出す字の数
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# 種類: id → (画面の名前, 区分, 重さ)。区分 A＝PC から読む値・B＝利用者の言葉（どちらも止める・許す一覧では消せない）、
# C＝形で探す物（テキストのファイルだけ・写しは見ない）・D＝置いてはいけないファイル。重さ stop＝止める / view＝見るだけ。
# ファイルの名前（パス）に A・B の値があった物（E）は A・B と同じ種類で、where='name' になる
KINDS = {
    "user-name":   ("ユーザー名", "A", "stop"),
    "home":        ("ホームフォルダの場所", "A", "stop"),
    "pc-name":     ("PC の名前", "A", "stop"),
    "repo-dir":    ("リポジトリの場所", "A", "stop"),
    "remote-host": ("公開先でない remote のホスト", "A", "stop"),
    "remote-user": ("公開先でない remote の利用者名", "A", "stop"),
    "remote-url":  ("公開先でない remote の URL", "A", "stop"),
    "remote-path": ("公開先でない remote の場所", "A", "stop"),
    "git-email":   ("git のメール", "A", "stop"),
    "word":        ("利用者の言葉", "B", "stop"),
    "ip":          ("家の中の IP アドレス", "C", "stop"),
    "users":       ("Users\\<名前> の場所", "C", "stop"),
    "unc":         ("UNC（\\\\<名前>\\）", "C", "stop"),
    "key":         ("鍵らしい物", "C", "stop"),
    "drive":       ("ドライブから始まる場所", "C", "view"),
    "email":       ("メールアドレス", "C", "view"),
    "file":        ("置いてはいけないファイル", "D", "stop"),
    "ignored":     (".gitignore に当たるのに管理されている物", "D", "stop"),
}

# 探さない値（ありふれていて、どこにでも出る）。3 字以下も探さない
COMMON = {
    "user", "users", "admin", "administrator", "root", "localhost", "home", "public", "default", "guest", "owner",
    "git", "test", "dev", "pc", "desktop", "laptop", "computer", "server", "nas", "host", "windows", "master", "main",
    "origin", "github", "gitlab", "www", "example", "local", "share", "shared", "data", "backup", "127.0.0.1", "::1",
}

# Users\<名前> の名前が置き字・例の時は止めない
USERS_PLACE = {
    "xxx", "you", "user", "username", "user_name", "user-name", "yourname", "your_name", "your-name", "yourusername",
    "name", "me", "public", "default", "all", "defaultapppool", "example", "foo", "bob", "alice", "someone", "somebody",
    "runneradmin", "...", "…", "*", "ユーザー名", "あなた", "あなたの名前", "名前", "自分", "ユーザー",
}
# UNC の名前が例の時は止めない
UNC_EXAMPLE = {
    "?", ".", "server", "servername", "server-name", "myserver", "fileserver", "host", "hostname", "computer",
    "computername", "machine", "pc", "share", "example", "example.com", "localhost", "127.0.0.1", "wsl$",
    "wsl.localhost", "tsclient", "unc", "name", "名前", "サーバー", "サーバー名", "ホスト名", "コンピューター名", "pc名",
    "攻撃者",
}
# メールに見えるがファイルの名前（icon@2x.png 等）
NOT_TLD = {"png", "jpg", "jpeg", "gif", "svg", "webp", "ico", "js", "mjs", "css", "json", "md", "txt", "py", "html",
           "woff", "woff2", "ttf", "otf", "mp3", "ogg", "wav", "zip"}

# 形の正規表現。速さのため、どれも先に決まった字（. \\ : @ users）で当たりそうな所を探してから当てる（shape_hits）
RX_IP = re.compile(r"(?<![\w.])(?:192\.168|172\.(?:1[6-9]|2\d|3[01])|10\.\d{1,3})\.\d{1,3}\.\d{1,3}(?!\w|\.\d)", re.A)
RX_IP_PRE = re.compile(r"(?:192\.168|172\.(?:1[6-9]|2\d|3[01])|10\.\d{1,3})\.\d", re.A)
RX_USERS = re.compile(r"[\\/]+Users[\\/]+(<[^<>\r\n]{1,40}>|%\w+%|\$env:\w+|\$\{?\w+\}?|\*|[^\\/\s\"'`|*?<>:;,()\[\]{}]+)",
                      re.I)
# UNC: 前の \ の数の半分が名前の後ろに続く物だけ（文書の \\<名前>\<共有> と、コードの文字列の中で \ を 2 つずつ書いた形）。
# コードの文字列の中の「\ 2 つ・名前・\ 2 つ」（＝ \<名前>\ というただの区切り）や改行の書き方は UNC ではない
RX_UNC = re.compile(r"(?<![\\\w:.])(\\{2}|\\{4})([\w.$?-]+)(\\+)(?!\\)")
RX_DRIVE_SEP = re.compile(r":(?:\\{1,2}|/)")
RX_DRIVE_TAIL = re.compile(r"[^\s\"'`<>|*?,;)\]　-〿（），：]*")
RX_EMAIL_L = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+-]*\Z", re.A)
RX_EMAIL_R = re.compile(r"(?:[A-Za-z0-9-]+\.)+([A-Za-z]{2,24})(?![\w-])", re.A)
# 鍵: 形が確かな物だけ（秘密鍵の PEM・GitHub・AWS・Slack・Anthropic・Google の API キー）
_KEY = (r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"
        r"|(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,}|AKIA[0-9A-Z]{16}"
        r"|xox[baprs]-[0-9A-Za-z-]{10,}|sk-ant-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{35})(?![A-Za-z0-9_])")
RX_KEY_B = re.compile(_KEY.encode("ascii"))
KEY_PRE = (b"PRIVATE KEY", b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_", b"github_pat_", b"AKIA", b"xoxb-", b"xoxa-",
           b"xoxp-", b"xoxr-", b"xoxs-", b"sk-ant-", b"AIza")

# 中を読む入れ物の大きさの上限（壊れた・わざと大きくした物で止まらないように）
MAX_MEMBER = 512 * 1048576
MAX_DEPTH = 3
ZIP_EXTS = (".zip", ".whl", ".jar", ".nupkg", ".apk", ".xpi", ".egg")
PYI_COOKIE = b"MEI\x0c\x0b\x0a\x0b\x0e"   # PyInstaller の exe の印


class UsageError(Exception):
    """使い方・環境の誤り（終了コード 2）"""


# ---------------------------------------------------------------- git
def git(repo, *args, input=None, check=True):
    try:
        r = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=off", *args], input=input,
                           capture_output=True, creationflags=NO_WINDOW)
    except FileNotFoundError:
        raise UsageError("git が見つかりません")
    if check and r.returncode != 0:
        raise UsageError(f"git {' '.join(args[:2])} が失敗しました: {r.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return r


def git_out(repo, *args, **kw):
    return git(repo, *args, **kw).stdout.decode("utf-8", "replace")


def rev_ok(repo, rev):
    return git(repo, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}", check=False).returncode == 0


def tree_blobs(repo, rev):
    """rev の全部のファイル [(パス, oid)]（サブモジュールは除く）"""
    out = git(repo, "ls-tree", "-r", "-z", "--full-tree", rev).stdout
    res = []
    for ent in out.split(b"\0"):
        if not ent:
            continue
        meta, path = ent.split(b"\t", 1)
        mode, typ, oid = meta.split(b" ")
        if typ == b"blob":
            res.append((path.decode("utf-8", "surrogateescape"), oid.decode()))
    return res


def read_blobs(repo, oids):
    """oid → 中身（git cat-file --batch を 1 回）"""
    if not oids:
        return {}
    out = git(repo, "cat-file", "--batch", input="".join(o + "\n" for o in oids).encode()).stdout
    res, pos = {}, 0
    for o in oids:
        nl = out.index(b"\n", pos)
        head = out[pos:nl].split(b" ")
        if len(head) < 3 or head[1] == b"missing":
            pos = nl + 1
            continue
        size = int(head[2])
        res[o] = out[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1
    return res


def worktree_paths(repo):
    """作業中のファイル（管理している物と、まだ足していない .gitignore に無い物）"""
    out = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout
    return sorted({p.decode("utf-8", "surrogateescape") for p in out.split(b"\0") if p})


def ignored_paths(repo, paths):
    """.gitignore の決まりに当たる物（管理されていても調べる＝--no-index。! の例外は git が外す）"""
    if not paths:
        return set()
    r = git(repo, "check-ignore", "--no-index", "--stdin", "-z",
            input=b"".join(p.encode("utf-8", "surrogateescape") + b"\0" for p in paths), check=False)
    if r.returncode not in (0, 1):
        raise UsageError("git check-ignore が失敗しました: " + r.stderr.decode("utf-8", "replace").strip()[:300])
    return {p.decode("utf-8", "surrogateescape") for p in r.stdout.split(b"\0") if p}


# ---------------------------------------------------------------- PC から読む値（ここだけが本物の値を読む）
def pc_values(repo=ROOT):
    """[(種類, 値)]。ユーザー名・ホームフォルダ・PC の名前・リポジトリの場所・公開先でない remote・git のメール"""
    vals = []

    def add(kind, v):
        if v and v.strip():
            vals.append((kind, v.strip()))

    home = Path.home()
    add("user-name", home.name)
    add("user-name", os.environ.get("USERNAME"))
    add("user-name", os.environ.get("USER"))
    for h in {str(home), os.environ.get("USERPROFILE") or ""}:
        for v in path_forms(h):
            add("home", v)
    add("pc-name", os.environ.get("COMPUTERNAME"))
    try:
        add("pc-name", socket.gethostname())
    except OSError:
        pass
    for v in path_forms(str(Path(repo).resolve())):
        add("repo-dir", v)
    try:
        cfg = git_out(repo, "config", "--get-regexp", r"^remote\..*\.(url|pushurl)$", check=False)
    except UsageError:
        cfg = ""
    ssh = ssh_hosts()
    for line in cfg.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            for kind, v in remote_values(parts[1], ssh):
                add(kind, v)
    for scope in ("--local", "--global"):
        try:
            e = git_out(repo, "config", scope, "--get", "user.email", check=False).strip()
        except UsageError:
            e = ""
        if e and "noreply" not in e.lower():
            add("git-email", e)
    return vals


def path_forms(p):
    """場所の書き方: \\ と / と、コードの中の \\\\、Git Bash の /c/…"""
    if not p:
        return []
    out = [p, p.replace("\\", "/"), p.replace("\\", "\\\\")]
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    if m:
        out.append("/" + m.group(1).lower() + "/" + m.group(2).replace("\\", "/"))
    return list(dict.fromkeys(out))


def ssh_hosts():
    """~/.ssh/config の Host → {HostName, User}（remote の名前が別名の時に本当のホストも探す）"""
    p = Path.home() / ".ssh" / "config"
    res, cur = {}, []
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return res
    for line in lines:
        kv = line.strip().split(None, 1)
        if len(kv) != 2 or kv[0].startswith("#"):
            continue
        k, v = kv[0].lower(), kv[1].strip()
        if k == "host":
            cur = v.split()
            for h in cur:
                res.setdefault(h.lower(), {})
        elif k in ("hostname", "user"):
            for h in cur:
                res[h.lower()].setdefault(k, v)
    return res


def remote_values(url, ssh=None):
    """remote の URL → [(種類, 値)]。ホストが github.com の物（公開先）は []"""
    url = url.strip()
    host = user = path = None
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", url):
        s = urlsplit(url)
        host, user, path = s.hostname, s.username, s.path
        if s.scheme == "file":
            host = None
    elif re.match(r"^[A-Za-z]:[\\/]", url) or url.startswith(("\\\\", "/", ".")):
        path = url
        m = re.match(r"^[\\/]{2}([^\\/]+)", url)
        if m:
            host = m.group(1)
    else:
        m = re.match(r"^(?:([^@/\s]+)@)?([^:/\s]+):(.*)$", url)   # scp の形 user@host:path
        if m:
            user, host, path = m.groups()
        else:
            path = url
    if host and (host.lower() == "github.com" or host.lower().endswith(".github.com")):
        return []
    out = [("remote-url", url)]
    if host:
        out.append(("remote-host", host))
        ent = (ssh or {}).get(host.lower()) or {}
        if ent.get("hostname"):
            out.append(("remote-host", ent["hostname"]))
        if ent.get("user"):
            out.append(("remote-user", ent["user"]))
    if user:
        out.append(("remote-user", user))
    if path and len(path.strip("/\\")) >= 8:
        out.append(("remote-path", path))
    return out


def load_words(repo):
    """利用者の言葉の一覧 → ([(行, 言葉)], 状態)。1 行 1 語・# から後ろは注釈・空行は無視。
    「-値」の行は、PC から読んだ値のうち、ありふれた言葉の物を単独の語では探さない印（make_needles）"""
    p = Path(repo) / WORDS_REL
    if not p.is_file():
        return [], "無し"
    try:
        b = p.read_bytes()
    except OSError as ex:
        return [], f"読めない（{type(ex).__name__}）"
    try:
        txt = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        txt = b.decode("cp932", "replace")
    out = []
    for i, line in enumerate(txt.splitlines(), 1):
        w = line.split("#", 1)[0].strip()
        if w:
            out.append((i, w))
    return out, "あり"


def words_guard(repo, revs=()):
    """利用者の言葉の一覧が公開される形なら理由（その時は何も調べずに止まる）"""
    if git(repo, "ls-files", "--cached", "--", WORDS_REL).stdout.strip():
        return f"{WORDS_REL} が git の管理に入っています（git rm --cached {WORDS_REL} で外す）"
    for rev in revs:
        if rev and git(repo, "cat-file", "-e", f"{rev}:{WORDS_REL}", check=False).returncode == 0:
            return f"{WORDS_REL} が {rev} の中にあります（その版を公開すると中身が出る）"
    if (Path(repo) / WORDS_REL).is_file() and not ignored_paths(repo, [WORDS_REL]):
        return f"{WORDS_REL} が .gitignore で外されていません（git add で管理に入ってしまう）"
    return None


# ---------------------------------------------------------------- 値で探す（A・B・E）
@dataclass
class Needle:
    kind: str
    label: str
    value: str
    pats: list            # [(文字コード, 小文字にしたバイト列)]
    head: bool = False    # 頭が英数字＝前が英数字の所は当たりにしない
    tail: bool = False


ENCS = ("utf-8", "utf-16-le", "cp932")
ALNUM = frozenset(b"abcdefghijklmnopqrstuvwxyz0123456789")


def _needle(kind, label, v):
    pats, seen = [], set()
    for enc in ENCS:
        try:
            b = v.encode(enc).lower()
        except UnicodeEncodeError:
            continue
        if b not in seen:
            seen.add(b)
            pats.append((enc, b))
    return Needle(kind, label, v, pats, v[0].isascii() and v[0].isalnum(), v[-1].isascii() and v[-1].isalnum())


def make_needles(values, words=()):
    """(探す値, 探さなかった値の数, 一覧の「-値」で外した値の数)。values＝[(種類, 値)]（A）、words＝[(行, 言葉)]（B）。長い値から。
    一覧の「-値」の行は、A の値のうちそれと同じ物を探さない（PC から読んだ値がありふれた言葉で、部品の中の文に出る時など。
    その値を含む場所＝ホームフォルダ・Users\\<名前> の形は探し続ける）。値は一覧（git の管理外）にだけ書く"""
    nots = {w[1:].strip().lower() for _, w in words if w.startswith("-")}
    out, seen, skipped, removed = [], set(), set(), set()
    for kind, v in values:
        v = (v or "").strip()
        if not v:
            continue
        if v.lower() in nots:
            removed.add(v.lower())
            continue
        if len(v) <= 3 or v.lower() in COMMON:
            skipped.add(v.lower())
            continue
        if v.lower() not in seen:
            seen.add(v.lower())
            out.append(_needle(kind, KINDS[kind][0], v))
    for line, w in words:
        w = w.strip()
        if w.startswith("-"):
            continue
        if len(w) < 2:
            skipped.add(w.lower())
            continue
        if w.lower() not in seen:
            seen.add(w.lower())
            out.append(_needle("word", f"利用者の言葉（一覧の {line} 行目）", w))
    out.sort(key=lambda n: -len(n.value))
    return out, len(skipped), len(removed)


def _edge_ok(low, s, e, enc, nd):
    if enc == "utf-16-le":
        if nd.head and s >= 2 and low[s - 1] == 0 and low[s - 2] in ALNUM:
            return False
        if nd.tail and e + 1 < len(low) and low[e + 1] == 0 and low[e] in ALNUM:
            return False
        return True
    if nd.head and s > 0 and low[s - 1] in ALNUM:
        return False
    if nd.tail and e < len(low) and low[e] in ALNUM:
        return False
    return True


def scan_values(data, needles, encs=None):
    """[(始め, 終わり, Needle, 文字コード)]。大文字小文字を問わない。重なった当たりは長い方だけ"""
    if not needles or not data:
        return []
    low = data.lower()
    found = []
    for nd in needles:
        for enc, pat in nd.pats:
            if encs and enc not in encs:
                continue
            i = low.find(pat)
            while i >= 0:
                if _edge_ok(low, i, i + len(pat), enc, nd):
                    found.append((i, i + len(pat), nd, enc))
                i = low.find(pat, i + 1)
    found.sort(key=lambda f: (f[0], f[0] - f[1]))
    out, end = [], -1
    for f in found:
        if f[0] >= end:
            out.append(f)
            end = f[1]
    return out


# ---------------------------------------------------------------- 形で探す（C）
def _users_place(name):
    n = name.strip().lower().rstrip(".")
    return (n in USERS_PLACE or not n or (n[0] == "<" and n[-1] == ">") or (n[0] == "%" and n[-1] == "%")
            or n.startswith("$") or n.startswith("{") or len(set(n)) == 1 and n[0] in "x*_-.…" or "…" in n)


def _in_url(text, s):
    """s の前の、空白・引用符までの字に :// がある（URL の中の /users/…）"""
    i = s
    while i > 0 and text[i - 1] not in " \t\r\n\"'`(<>=[":
        i -= 1
    return "://" in text[i:s]


RESERVED_DOMAINS = (".invalid", ".example", ".test", ".localhost", ".example.com", ".example.org", ".example.net")


def _unc_example(name):
    n = name.lower()
    return (n in UNC_EXAMPLE or len(n) < 2 or set(n) <= set("?.")
            or n.endswith(RESERVED_DOMAINS))   # 例に取っておかれた名前（RFC 2606）


def shape_hits(text):
    """[(種類, 始め, 終わり, 当たった字)]。テキストのファイルだけ"""
    out = []
    seen = set()
    for m in RX_IP_PRE.finditer(text):
        s = m.start()
        if s in seen:
            continue
        mm = RX_IP.match(text, s)
        if mm and (s == 0 or not (text[s - 1].isascii() and (text[s - 1].isalnum() or text[s - 1] in "._"))):
            seen.add(s)
            if all(int(x) <= 255 for x in mm.group(0).split(".")):
                out.append(("ip", s, mm.end(), mm.group(0)))
    if "sers" in text or "SERS" in text:
        for m in RX_USERS.finditer(text):
            if not _users_place(m.group(1)) and not _in_url(text, m.start()):
                out.append(("users", m.start(), m.end(), m.group(0)))
    if "\\\\" in text:
        for m in RX_UNC.finditer(text):
            if len(m.group(3)) * 2 == len(m.group(1)) and not _unc_example(m.group(2)):
                out.append(("unc", m.start(), m.end(), m.group(0)))
    for m in RX_DRIVE_SEP.finditer(text):
        s = m.start() - 1
        if s < 0 or not ("A" <= text[s] <= "Z" or "a" <= text[s] <= "z"):
            continue
        if s > 0 and text[s - 1].isascii() and (text[s - 1].isalnum() or text[s - 1] == "_"):
            continue
        e = RX_DRIVE_TAIL.match(text, m.end()).end()
        if any(k in ("users", "unc") and s < he and hs < e for k, hs, he, _ in out):
            continue   # 止める当たり（Users\<名前>）と同じ所は見るだけに重ねて出さない
        out.append(("drive", s, e, text[s:e]))
    if "@" in text:
        for m in re.finditer("@", text):
            i = m.start()
            lm = RX_EMAIL_L.search(text, max(0, i - 64), i)
            rm = RX_EMAIL_R.match(text, i + 1)
            if not lm or not rm or rm.group(1).lower() in NOT_TLD:
                continue
            dom = text[i + 1:rm.end()].lower()
            if dom.endswith(RESERVED_DOMAINS) or dom in ("example.com", "example.org", "example.net"):
                continue   # 例に取っておかれた名前（RFC 2606）
            s = lm.start()
            if s > 0 and (text[s - 1].isalnum() or text[s - 1] in "._%+-"):
                continue
            out.append(("email", s, rm.end(), text[s:rm.end()]))
    return out


def as_text(data):
    """(文字列, 文字コード, BOM の長さ) か None（バイナリ）"""
    if data.startswith(b"\xef\xbb\xbf"):
        try:
            return data[3:].decode("utf-8"), "utf-8", 3
        except UnicodeDecodeError:
            return None
    if data.startswith(b"\xff\xfe"):
        try:
            return data[2:].decode("utf-16-le"), "utf-16-le", 2
        except UnicodeDecodeError:
            return None
    if b"\0" in data:
        return None
    for enc in ("utf-8", "cp932"):
        try:
            return data.decode(enc), enc, 0
        except UnicodeDecodeError:
            pass
    return None


# ---------------------------------------------------------------- 置いてはいけないファイル（D）
def bad_file(path):
    """理由か None"""
    parts = path.split("/")
    base = parts[-1].lower()
    for i, p in enumerate(parts[:-1]):
        if p.lower() == ".claude" and not (len(parts) > i + 2 and parts[i + 1].lower() == "rules"):
            return ".claude/ の下（.claude/rules/ 以外）は手元の設定・メモ"
    if base == "claude.local.md" or fnmatch.fnmatch(base, "claude.local.*.md"):
        return "CLAUDE.local.md は手元だけのメモ"
    if base == ".env" or base.startswith(".env."):
        return ".env は秘密の値の置き場"
    if base.endswith((".pem", ".key", ".ppk", ".pfx", ".p12")) or re.match(r"id_(rsa|dsa|ecdsa|ed25519)", base):
        return "鍵のファイル"
    return None


# ---------------------------------------------------------------- 当たり
@dataclass
class Hit:
    kind: str
    path: str
    where: str = "content"   # content＝中身 / name＝ファイルの名前
    line: int = None
    offset: int = None       # バイナリの時のバイト目
    text: str = ""           # 当たった字（A・B は [種類]）
    raw: str = ""            # 比べる用（小文字）
    ctx: str = ""            # 前後の字（A・B の値は [種類] に置き換え済み）
    allowed: str = None      # 許した行の why
    mark: str = None         # 公開済み / 新しい

    @property
    def group(self):
        return KINDS[self.kind][1]

    @property
    def stop(self):
        return KINDS[self.kind][2] == "stop"


@dataclass
class Result:
    title: str = ""
    files: int = 0
    members: int = 0
    text_n: int = 0
    bin_n: int = 0
    hits: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    unread: list = field(default_factory=list)   # [(場所, 理由)]
    values_by_kind: Counter = field(default_factory=Counter)
    words_state: str = "無し"
    words_n: int = 0
    skipped: int = 0
    removed: int = 0         # 一覧の「-値」で外した PC の値の数
    compare: str = None
    secs: float = 0.0
    guard: str = None        # 利用者の言葉の一覧が公開される形（何も調べていない）
    mask: object = None      # 値を [種類] に置き換える関数（Scanner.mask）

    @property
    def stops(self):
        return [h for h in self.hits if h.stop and not h.allowed]

    @property
    def views(self):
        return [h for h in self.hits if not h.stop and not h.allowed]

    @property
    def allowed(self):
        return [h for h in self.hits if h.allowed]

    @property
    def rc(self):
        return 2 if self.guard else (1 if self.stops else 0)


def _clean(s):
    return "".join(" " if c in "\r\n\t" else ("·" if (ord(c) < 32 or c == "�" or 0x7f <= ord(c) < 0xa0) else c)
                   for c in s)


class Scanner:
    def __init__(self, needles, copies=(), shapes=True, keys=True, names=True):
        self.needles = needles
        self.copies = list(copies)
        self.shapes, self.keys, self.names = shapes, keys, names
        self.name_needles = needles
        if needles:
            alts = sorted({n.value.lower(): n.label for n in needles}.items(), key=lambda kv: -len(kv[0]))
            self._lab = dict(alts)
            self._mask_rx = re.compile("|".join(re.escape(v) for v, _ in alts), re.I)
        else:
            self._mask_rx = None

    def mask(self, s):
        """値を [種類] に置き換える（画面・--out に値を出さない）"""
        if not self._mask_rx:
            return s
        return self._mask_rx.sub(lambda m: "[" + self._lab.get(m.group(0).lower(), "値") + "]", s)

    def is_copy(self, path):
        return any(glob_match(c, path) for c in self.copies)

    def scan(self, path, data, res, outer=None, depth=0):
        """1 つのファイルを調べて res.hits に足す。入れ物（zip 等）は中も調べる"""
        hits = []
        if depth == 0:
            res.files += 1
        else:
            res.members += 1
        if self.names:   # E: ファイルの名前
            for s, e, nd, enc in scan_values(path.encode("utf-8", "surrogateescape"), self.name_needles, ("utf-8",)):
                hits.append(Hit(nd.kind, path, "name", text=f"[{nd.label}]", raw=nd.value.lower(),
                                ctx="ファイルの名前: " + self.mask(path)))
        ab = scan_values(data, self.needles)
        tx = as_text(data)
        if tx:
            res.text_n += 1
        else:
            res.bin_n += 1
        for s, e, nd, enc in ab:
            hits.append(self._ab_hit(path, data, s, e, nd, enc, tx))
        # 許す一覧は許す字そのものを書く所なので形の検査をしない（PC から読む値・利用者の言葉は見る）
        if tx and self.shapes and not self.is_copy(outer or path) and (outer or path) != ALLOW_REL:
            text, enc, bom = tx
            starts = None
            spans = [(s, e) for s, e, _, _ in ab]
            for kind, s, e, shown in shape_hits(text):
                if spans:   # A・B の当たりと重なる物は A・B にまとめる
                    bs = bom + len(text[:s].encode(enc))
                    be = bs + len(text[s:e].encode(enc))
                    if any(bs < se and ss < be for ss, se in spans):
                        continue
                if starts is None:
                    starts = [0] + [m.end() for m in re.finditer("\n", text)]
                hits.append(Hit(kind, path, line=bisect_right(starts, s), text=self.mask(shown), raw=shown.lower(),
                                ctx=self.mask(_clean(text[max(0, s - CTX):s]) + _clean(text[s:e]) + _clean(text[e:e + CTX]))))
        if self.keys and any(p in data for p in KEY_PRE):
            for m in RX_KEY_B.finditer(data):
                s = m.start()
                shown = m.group(0).decode("ascii")
                h = Hit("key", path, text=shown[:24] + ("…" if len(shown) > 24 else ""), raw=shown.lower())
                if tx:
                    h.line = data.count(b"\n", 0, s) + 1
                else:
                    h.offset = s
                h.ctx = h.text
                hits.append(h)
        res.hits += hits
        if depth < MAX_DEPTH:
            for name, sub in self._members(path, data, res):
                self.scan(f"{path}!{name}", sub, res, outer or path, depth + 1)

    def _ab_hit(self, path, data, s, e, nd, enc, tx):
        h = Hit(nd.kind, path, text=f"[{nd.label}]", raw=nd.value.lower())
        if tx:
            text, tenc, bom = tx
            if tenc == "utf-16-le":
                h.line = data[bom:s].decode("utf-16-le", "replace").count("\n") + 1
            else:
                h.line = data.count(b"\n", 0, s) + 1
        else:
            h.offset = s
        a = max(0, s - CTX * 4)
        if enc == "utf-16-le" and (s - a) % 2:
            a += 1
        pre = data[a:s].decode(enc, "replace")[-CTX:]
        post = data[e:e + CTX * 4].decode(enc, "replace")[:CTX]
        h.ctx = self.mask(_clean(pre)) + h.text + self.mask(_clean(post))
        if not tx:
            h.ctx += f"（{enc}）"
        return h

    def _members(self, path, data, res):
        """入れ物の中のファイル [(名前, 中身)]。読めない物は res.unread へ"""
        low = path.lower()
        try:
            if data[:4] == b"PK\x03\x04" or (low.endswith(ZIP_EXTS) and data[:2] == b"PK"):
                try:
                    zf = zipfile.ZipFile(io.BytesIO(data))
                except (zipfile.BadZipFile, OSError):
                    res.unread.append((path, "zip として読めない"))
                    return []
                out = []
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    if info.flag_bits & 1:
                        res.unread.append((f"{path}!{info.filename}", "鍵の掛かった zip の中"))
                    elif info.file_size > MAX_MEMBER:
                        res.unread.append((f"{path}!{info.filename}", "大きすぎる"))
                    else:
                        try:
                            out.append((info.filename, zf.read(info)))
                        except Exception as ex:   # 対応していない圧縮の形など
                            res.unread.append((f"{path}!{info.filename}", f"読めない（{type(ex).__name__}）"))
                return out
            if len(data) > 262 and data[257:262] == b"ustar":
                return self._tar(path, io.BytesIO(data), res)
            for magic, mod, what in ((b"\x1f\x8b", gzip, "gzip"), (b"BZh", bz2, "bzip2"), (b"\xfd7zXZ\x00", lzma, "xz")):
                if data[:len(magic)] == magic:
                    try:
                        with mod.open(io.BytesIO(data)) as f:
                            sub = f.read(MAX_MEMBER + 1)
                    except Exception:
                        res.unread.append((path, f"{what} として読めない"))
                        return []
                    if len(sub) > MAX_MEMBER:
                        res.unread.append((path, "大きすぎる"))
                        return []
                    if len(sub) > 262 and sub[257:262] == b"ustar":
                        return self._tar(path, io.BytesIO(sub), res)
                    return [(re.sub(r"\.(gz|tgz|bz2|xz)$", "", path.rsplit("/", 1)[-1], flags=re.I) or "data", sub)]
            for magic, what in ((b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!\x1a\x07", "rar"), (b"MSCF", "cab"),
                                (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "msi などの OLE"), (b"%PDF", "PDF の圧縮された中身")):
                if data[:len(magic)] == magic:
                    res.unread.append((path, what))
                    return []
            if low.endswith((".exe", ".pyz")) and PYI_COOKIE in data:
                res.unread.append((path, "PyInstaller の exe の中の圧縮された部分"))
        except Exception as ex:
            res.unread.append((path, f"中を読めない（{type(ex).__name__}）"))
        return []

    def _tar(self, path, fobj, res):
        out = []
        try:
            with tarfile.open(fileobj=fobj) as tf:
                for m in tf:
                    if not m.isfile():
                        continue
                    if m.size > MAX_MEMBER:
                        res.unread.append((f"{path}!{m.name}", "大きすぎる"))
                        continue
                    f = tf.extractfile(m)
                    if f:
                        out.append((m.name, f.read()))
        except Exception:
            res.unread.append((path, "tar として読めない"))
        return out


def glob_match(pat, path):
    p = PurePosixPath(path)
    try:
        return p.full_match(pat)
    except AttributeError:   # Python 3.12 以前
        return fnmatch.fnmatch(path, pat.replace("**/", "*").replace("/**", "*"))


# ---------------------------------------------------------------- 許す一覧
@dataclass
class Allow:
    copies: list = field(default_factory=list)    # [{"path","why"}]
    entries: list = field(default_factory=list)   # [{"path","kind","text","why","used"}]
    warnings: list = field(default_factory=list)


def load_allow(path):
    """tools/public_check_allow.json（無くても動く）。壊れていれば UsageError"""
    a = Allow()
    p = Path(path)
    if not p.is_file():
        a.warnings.append(f"許す一覧 {p.name} がありません（何も許さずに調べた）")
        return a
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as ex:
        raise UsageError(f"許す一覧 {p.name} が読めません: {ex}")
    for i, c in enumerate(obj.get("copies", []), 1):
        if not isinstance(c, dict) or not c.get("path"):
            a.warnings.append(f"許す一覧の copies の {i} 番目に path がありません（使っていない）")
            continue
        if not str(c.get("why", "")).strip():
            a.warnings.append(f"許す一覧の copies の {i} 番目（{c['path']}）に why（なぜ写しか）がありません")
        a.copies.append(c["path"])
    for i, e in enumerate(obj.get("allow", []), 1):
        if not isinstance(e, dict) or not e.get("path") or not e.get("kind"):
            a.warnings.append(f"許す一覧の allow の {i} 番目に path か kind がありません（使っていない）")
            continue
        kind = e["kind"]
        if kind not in KINDS:
            a.warnings.append(f"許す一覧の allow の {i} 番目の kind「{kind}」を知りません（使っていない）")
            continue
        if KINDS[kind][1] not in "CD":
            a.warnings.append(f"許す一覧の allow の {i} 番目は {KINDS[kind][0]}（{kind}）＝PC から読む値・利用者の言葉は"
                              "許す一覧では消せません（使っていない）")
            continue
        if not str(e.get("why", "")).strip():
            a.warnings.append(f"許す一覧の allow の {i} 番目（{e['path']} の {kind}）に why（なぜ公開してよいか）がありません")
        a.entries.append({"n": i, "path": e["path"], "kind": kind, "text": e.get("text"),
                          "why": str(e.get("why", "")).strip() or "（理由なし）", "used": 0})
    return a


def apply_allow(hits, allow):
    for h in hits:
        if h.group not in "CD":
            continue
        for e in allow.entries:
            if e["kind"] != h.kind:
                continue
            if not (glob_match(e["path"], h.path) or ("!" in h.path and glob_match(e["path"], h.path.split("!", 1)[0]))):
                continue
            if e["text"] is not None and e["text"] not in (h.text if h.group == "C" else h.path):
                continue
            h.allowed = e["why"]
            e["used"] += 1
            break


# ---------------------------------------------------------------- 流す
def run(repo=ROOT, mode="head", rev="HEAD", dirs=(), compare="auto", values=None, words=None,
        allow_path=None, check_words=True):
    """調べて Result を返す（印刷はしない）。mode: head（rev の tree）・worktree・dir。
    values＝[(種類, 値)]（None＝pc_values で PC から読む）、words＝[(行, 言葉)]（None＝一覧のファイルから読む）。
    compare: "auto"＝public があれば public・None＝付けない・それ以外＝その rev"""
    t0 = time.perf_counter()
    repo = Path(repo)
    res = Result()
    if mode == "head":
        if not rev_ok(repo, rev):
            raise UsageError(f"版 {rev} が見つかりません")
        short = git_out(repo, "rev-parse", "--short", rev).strip()
        res.title = f"コミット済みの {rev}（{short}）"
    elif mode == "worktree":
        git(repo, "rev-parse", "--git-dir")
        res.title = "作業中のファイル（管理している物と、まだ足していない .gitignore に無い物）"
    elif mode == "dir":
        if not dirs:
            raise UsageError("--dir に場所がありません")
        res.title = "フォルダ・ファイル: " + "、".join(str(d) for d in dirs)
    else:
        raise UsageError(f"知らない見方: {mode}")
    cmp_rev = None
    if mode != "dir" and compare:
        cmp_rev = "public" if compare == "auto" else compare
        if not rev_ok(repo, cmp_rev):
            if compare != "auto":
                raise UsageError(f"比べる版 {cmp_rev} が見つかりません")
            cmp_rev = None
    if check_words:
        res.guard = words_guard(repo, [rev] if mode == "head" else [])
        if not res.guard and cmp_rev:
            res.guard = words_guard(repo, [cmp_rev])
        if res.guard:
            res.secs = time.perf_counter() - t0
            return res
    if values is None:
        values = pc_values(repo)
    if words is None:
        words, res.words_state = load_words(repo)
    else:
        res.words_state = "渡された"
    needles, res.skipped, res.removed = make_needles(values, words)
    res.values_by_kind = Counter(n.label if n.kind != "word" else "利用者の言葉" for n in needles)
    res.words_n = sum(1 for n in needles if n.kind == "word")
    allow = load_allow(allow_path or (repo / ALLOW_REL))
    res.warnings += allow.warnings
    sc = Scanner(needles, allow.copies, shapes=mode != "dir", keys=mode != "dir")
    res.mask = sc.mask

    if mode == "dir":
        for d in dirs:
            d = Path(d)
            if d.is_file():
                sc.scan(d.name, d.read_bytes(), res)
            elif d.is_dir():
                for p in sorted(d.rglob("*")):
                    if p.is_file() and not p.is_symlink():
                        sc.scan(p.relative_to(d).as_posix(), p.read_bytes(), res)
            else:
                raise UsageError(f"{d} がありません")
        paths = []
    else:
        if mode == "head":
            blobs = tree_blobs(repo, rev)
            data = read_blobs(repo, [o for _, o in blobs])
            paths = [p for p, _ in blobs]
            for p, o in blobs:
                sc.scan(p, data.get(o, b""), res)
        else:
            paths = []
            for p in worktree_paths(repo):
                f = repo / p
                if f.is_file():
                    paths.append(p)
                    sc.scan(p, f.read_bytes(), res)
        for p in paths:
            why = bad_file(p)
            if why:
                res.hits.append(Hit("file", p, "name", text=p, raw=p.lower(), ctx=why))
        for p in sorted(ignored_paths(repo, paths)):
            res.hits.append(Hit("ignored", p, "name", text=p, raw=p.lower(),
                                ctx=".gitignore の決まりに当たる（公開しないつもりの物か確かめる）"))
        for c in allow.copies:
            if not any(glob_match(c, p) for p in paths):
                res.warnings.append(f"許す一覧の copies の「{c}」に当たるファイルがありません（古くなった？）")

    apply_allow(res.hits, allow)
    if mode != "dir":
        for e in allow.entries:
            if not e["used"]:
                res.warnings.append(f"許す一覧の allow の {e['n']} 番目（{e['path']} の {e['kind']}"
                                    + (f"「{e['text']}」" if e["text"] is not None else "") + "）はどの当たりにも使われませんでした（古くなった？）")
    if cmp_rev:
        res.compare = f"{cmp_rev}（{git_out(repo, 'rev-parse', '--short', cmp_rev).strip()}）"
        mark_compare(repo, cmp_rev, res.hits, sc)
    res.secs = time.perf_counter() - t0
    return res


def mark_compare(repo, rev, hits, sc):
    """当たりごとに、rev の同じファイルにも同じ当たりがあれば「公開済み」、無ければ「新しい」"""
    tree = dict(tree_blobs(repo, rev))
    outer = sorted({h.path.split("!", 1)[0] for h in hits if h.where == "content"})
    data = read_blobs(repo, [tree[p] for p in outer if p in tree])
    have = Counter()
    for p in outer:
        if p in tree:
            r = Result()
            sc.scan(p, data.get(tree[p], b""), r)
            for h in r.hits:
                if h.where == "content":
                    have[(h.path, h.kind, h.raw)] += 1
    for h in hits:
        if h.where == "name":
            h.mark = "公開済み" if h.path.split("!", 1)[0] in tree else "新しい"
        else:
            k = (h.path, h.kind, h.raw)
            if have[k] > 0:
                have[k] -= 1
                h.mark = "公開済み"
            else:
                h.mark = "新しい"


# ---------------------------------------------------------------- 書き出し
HOW_TO_FIX = ("本当に公開して困る物は消す（文書・コードを直す。もう公開済みの物は履歴にも残っている）。見かけの当たり（例の値・テストの偽の値）は "
              f"{ALLOW_REL} に理由つきで足す（PC から読む値・利用者の言葉は許す一覧では消せない。PC から読んだ値がありふれた言葉で、"
              f"場所でない所に出ているだけなら {WORDS_REL} に「-その値」の行を足す）。詳しくは tools/README.md「公開の検査（public_check.py）」")
NOT_FOUND = [
    "画像（スクリーンショット・図・アイコン）に写った字（PC の中の場所・ユーザー名・曲名・人の名前）",
    "一覧に無い実在の曲名・人の名前・アカウント名（tools/public_check.local.txt に 1 行ずつ足すと次から探す）",
    "他人の文章の写し（Discord・審査の指摘・メールなど）と、その許しの有無",
    "意味の上での個人の事情（住んでいる所・勤め先・予定・体の事など、決まった字の形が無い物）",
    "値の書き換え（一部だけ・ローマ字と仮名の違い・URL エンコード・Base64・エスケープ・UTF-16 の BE 等）",
    "圧縮された中身のうち読めない物（exe の中の圧縮された部分・PDF・画像や音の中の圧縮された説明・7z/rar 等）",
    "git の履歴とコミットの説明・作者名とメール（公開は 1 コミットにまとめる手順。まとめずに push すると履歴も出る）",
    "公開の後に足される物（GitHub のリリースの添付・リリースノート・Issue・Discussions）",
]


def _where(h):
    if h.where == "name":
        return h.text if h.group == "D" else h.ctx
    if h.line is not None:
        return f"{h.path}:{h.line}"
    if h.offset is not None:
        return f"{h.path}（{h.offset} バイト目）"
    return h.path


def _label(kind):
    return f"{KINDS[kind][0]}（{kind}）"


def report(res, limit=TOP):
    """画面・--out の文。limit=None で全部。値（ファイルの名前・場所に入った物も）は [種類] に置き換えて出す"""
    mask = res.mask or (lambda s: s)
    L = []
    L.append(f"公開の検査（tools/public_check.py）: {mask(res.title)}")
    if res.guard:
        L.append("")
        L.append(f"■ 止めました（何も調べていません）: {res.guard}")
        L.append("  利用者の言葉の一覧は公開してはいけない物です。git の管理から外し、.gitignore に入っているか確かめてから流し直す。")
        return "\n".join(L) + "\n"
    L.append(f"  見たファイル {res.files}（テキスト {res.text_n}・バイナリ {res.bin_n}"
             + (f"・入れ物の中 {res.members}" if res.members else "") + "）"
             f"  止める当たり {len(res.stops)}  見るだけ {len(res.views)}  許した {len(res.allowed)}  （{res.secs:.1f} 秒）")
    kinds = "・".join(f"{k} {n}" for k, n in res.values_by_kind.items()) or "無し"
    L.append(f"  探した値: {kinds}（利用者の言葉の一覧: {res.words_state}）／探さなかった値: {res.skipped} 個（短い・ありふれている）"
             + (f"・一覧の「-値」で外した値 {res.removed} 個" if res.removed else ""))
    if res.compare:
        L.append(f"  比べた版: {res.compare}（公開済み＝その版にも同じ当たりがある・新しい＝今回はじめて公開される）")
    L.append("")
    stops = res.stops
    L.append(f"■ 止める当たり（{len(stops)} 件）" + ("" if stops else ": 無し"))
    by = defaultdict(list)
    for h in stops:
        by[h.kind].append(h)
    for kind in KINDS:
        hs = by.get(kind)
        if not hs:
            continue
        L.append(f"  {_label(kind)} {len(hs)} 件")
        for h in hs[:limit] if limit else hs:
            mk = f"  ［{h.mark}］" if h.mark else ""
            L.append(f"    {_where(h)}{mk}")
            if h.where == "content" or h.group == "D":
                L.append(f"        {h.ctx}")
        if limit and len(hs) > limit:
            L.append(f"    ほか {len(hs) - limit} 件（--out で全部）")
    if stops:
        L.append("  直し方: " + HOW_TO_FIX)
    L.append("")
    views = res.views
    L.append(f"■ 見るだけ（{len(views)} 件）" + ("" if views else ": 無し"))
    vb = defaultdict(list)
    for h in views:
        vb[h.kind].append(h)
    for kind, hs in vb.items():
        cnt, files = Counter(), defaultdict(set)
        for h in hs:
            key = h.text.lower() if kind == "email" else h.text
            cnt[key] += 1
            files[key].add(h.path)
        L.append(f"  {_label(kind)} {len(hs)} 件・{len({h.path for h in hs})} ファイル・{len(cnt)} 種類")
        for key, n in (cnt.most_common(limit) if limit else cnt.most_common()):
            fl = sorted(files[key])
            ex = "、".join(fl[:2]) + ("…" if len(fl) > 2 else "")
            L.append(f"    {n:>4} 件・{len(fl):>3} ファイル  {key[:80]}   （{ex}）")
        if limit and len(cnt) > limit:
            L.append(f"    ほか {len(cnt) - limit} 種類（--out で全部）")
    if limit is None and res.allowed:
        L.append("")
        L.append(f"■ 許した当たり（{len(res.allowed)} 件）")
        for h in res.allowed:
            L.append(f"  {_label(h.kind)} {_where(h)}  {h.text[:80]}  ← {h.allowed}")
    if res.unread:
        L.append("")
        L.append(f"■ 中を見ていない物（{len(res.unread)} 件）")
        cnt = Counter(w for _, w in res.unread)
        for w, n in cnt.most_common():
            ex = [p for p, ww in res.unread if ww == w]
            L.append(f"  {w}: {n} 件（例: {'、'.join(ex[:3])}）")
            if limit is None:
                for p in ex[3:]:
                    L.append(f"      {p}")
    if res.warnings:
        L.append("")
        L.append(f"■ 注意（{len(res.warnings)} 件）")
        for w in res.warnings:
            L.append(f"  - {w}")
    L.append("")
    L.append("■ この道具では見つからない物（通っても終わりではない。公開の前に人の目で見る）")
    for s in NOT_FOUND:
        L.append(f"  - {s}")
    return "\n".join(mask(x) for x in L) + "\n"


def main(argv=None, values=None):
    """values はテスト用（作り物の値で流す）。既定は PC から読む"""
    ap = argparse.ArgumentParser(description="公開の検査（使い方は tools/README.md「公開の検査（public_check.py）」）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--rev", default=None, help="調べる版（既定 HEAD）")
    g.add_argument("--worktree", action="store_true", help="作業中のファイルを調べる")
    g.add_argument("--dir", action="append", default=[], help="git と関係ないフォルダ・ファイル（何度でも）")
    ap.add_argument("--compare", default="auto", help="比べる版（既定は public があれば public）")
    ap.add_argument("--no-compare", action="store_true", help="公開済み／新しいの印を付けない")
    ap.add_argument("--out", help="全部の当たりを UTF-8 で書くファイル")
    ap.add_argument("--repo", default=str(ROOT), help=argparse.SUPPRESS)   # テスト用（既定はこの道具のリポジトリ）
    try:
        a = ap.parse_args(argv)
    except SystemExit as ex:
        return 0 if ex.code == 0 else 2
    if a.dir and a.rev:
        print("--dir と --rev は一緒に使えません", file=sys.stderr)
        return 2
    mode = "dir" if a.dir else ("worktree" if a.worktree else "head")
    try:
        res = run(repo=a.repo, mode=mode, rev=a.rev or "HEAD", dirs=a.dir, compare=None if a.no_compare else a.compare,
                  values=values)
    except UsageError as ex:
        print(f"エラー: {ex}", file=sys.stderr)
        return 2
    print(report(res), end="")
    if a.out:
        Path(a.out).write_text(report(res, limit=None), encoding="utf-8")
        print(f"全部の当たりを書きました: {a.out}")
    return res.rc


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
