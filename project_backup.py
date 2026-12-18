"""プロジェクト（.nlmf）の控え（2026-12-17・利用者の決定）。仕組みと理由は docs/開発メモ/プロジェクトと保存.md「プロジェクトの控え」。標準の部品だけ。

なぜ要るか: .nlmf を書き出した譜面のフォルダに置くと、Beat Saber の公式エディタでその譜面を保存した時にフォルダが作り直され、一緒に消えることがあるようだ。
前の控えは、同じフォルダの .bak（一緒に消える）か、ブラウザの中（exe は閉じると消え、戻す画面も無い）だった。

置き場（データの場所＝exe の隣・開発ではリポジトリの直下）:
- backup/<プロジェクトの名前>/<日時>_<種類>_<中身の印>.nlmf.gz … 1 つの控え。例 20261217-083755+0900_save_0123456789ab.nlmf.gz
    種類: save＝保存した中身・auto＝未保存の編集の自動の控え・before＝開いたファイルを上書きする前の古い中身。
    中身の印＝savedAt（保存のたびに変わる）と view（再生位置・ズーム）を除いた中身の SHA-256 の頭 12 字。
    ふつうの gzip（7-Zip 等で開けば .nlmf が出る）。元のファイル名・曲名・大きさは gzip の注釈（FCOMMENT）に JSON で入れる＝一覧のために全部は開かない。
- backup/.runs/<プロセスの番号>-<始まった時刻>.json … 動いている回の印（未保存の編集があり、その自動の控えがある間だけ）。正しく閉じた・保存した・捨てたら消す
    ＝次に起動した時に残っていて、そのプロセスがもう動いていなければ、保存しないまま落ちた回（exe 版だけ・track_runs()）。
    その時の保存先（元のファイル）が分かっていれば、その場所と、最後に開いた／保存した時の大きさ・更新時刻も入れる（file・2026-12-18＝戻した時に元のファイルへ上書きできるように）。
    書くのはサーバーだけ（serve.py の PROJECTS が持つ場所）・読む時はファイル由来として確かめる（pending の check_file＝serve.py の PROJECTS.recover）

守り:
- JS から受けるのは控えの id（サーバーが付ける＝置き場の中の名前の SHA-256）・種類・プロジェクトの名前・曲名・中身だけ。場所は受けない。
- フォルダの名前はプロジェクトの名前から作る（_folder_of）: Windows で使えない字・装置の名前・長さ・`..`・見えない字を避け、変えた時は印を付けて別の名前と混ざらない。
- 片付け（clean）で消すのは、上の形の名前のふつうのファイル（と自分の書きかけ）だけ。ほかの物・リンク（シンボリックリンク・ジャンクション）の先には触らない。
- 書く時は一時ファイルに書き終えて（fsync）から名前を付ける＝書きかけで落ちても壊れた控えは残らない。
"""
import datetime
import hashlib
import json
import os
import re
import secrets
import struct
import threading
import time
import unicodedata
import zlib

ROOT_NAME = 'backup'
RUNS = '.runs'                    # 動いている回の印の置き場（_folder_of は「.」で始まる名前を作らない＝プロジェクトと重ならない）
UNSAVED = '_unsaved'              # まだ保存していない（名前の無い）プロジェクトのフォルダ
KINDS = ('save', 'auto', 'before')
MAX_BODY = 128 * 1024 * 1024      # 控え 1 つの中身（.nlmf の文字）の上限
MAX_FILES = 20000                 # 一覧・片付けで見るファイルの数の上限（暴走防止）
NAME_MAX = 200                    # 覚える名前・曲名の長さ
FOLDER_MAX = 48                   # フォルダの名前にする長さ（Windows のパスの長さの上限に余裕を残す）
DAY = 86400.0
KEEP_DAYS = {'1': 31, '3': 92, '6': 183, '12': 366, '0': 0}   # 環境設定 bsnm_bakKeep（か月・0＝削除しない）→ 日
KEEP_DEFAULT = '6'                # 利用者の決定（2026-12-17）
AUTO_ALL = 3600.0                 # 自動の控え: ここまでは全部（2 分ごとなら 30 個・一番細かい 1 分ごとで 60 個）
AUTO_SLOT = 15 * 60.0             # 〃 1 日前までは、この長さごとに最後の 1 つ（それより前は 1 日に 1 つ）
SAVE_ALL = 7 * DAY                # 保存の控え: ここまでは全部（それより前は 1 日の最後の 1 つ）
BUDGET = 300 * 1024 * 1024        # 1 つのプロジェクトの控えがこの大きさを超えたら、古い方は日が浅くても 1 日の最後の 1 つに（カバー画像が大きいと 1 つで数 MB になる）
CLEAN_EVERY = 600.0               # 控えを書いた後の片付けの間隔
FILE_RE = re.compile(r'(\d{8}-\d{6}[+-]\d{4})_(save|auto|before)_([0-9a-f]{12})\.nlmf\.gz')
TMP_RE = re.compile(r'~[0-9a-f]{16}\.tmp')
RUN_RE = re.compile(r'(\d{1,10})-([0-9a-f]{1,16})\.json')
ID_RE = re.compile(r'[0-9a-f]{24}')
_RESERVED = re.compile(r'(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)(\..*)?', re.I)   # Windows の装置の名前（拡張子が付いても使えない）
_SAVED_AT = re.compile(rb'"savedAt":"[^"\\]{0,40}",?')
_VIEW = re.compile(rb'"view":\{[^{}]{0,400}\},?')


class BackupError(Exception):
    """画面へ種類で返す失敗（JS が訳す）: bad-request・too-large・not-found・broken・write-failed"""
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---- 名前・中身の部品 ----

def _clean_str(v):
    """画面に出す名前・曲名（ファイル由来）: 文字列だけ・制御文字と見えない字を除き、長さを切る"""
    if not isinstance(v, str):
        return ''
    return ''.join(c for c in v[:NAME_MAX * 4] if unicodedata.category(c) not in ('Cc', 'Cf', 'Cs', 'Co', 'Cn', 'Zl', 'Zp')).strip()[:NAME_MAX]


def _folder_of(name):
    """プロジェクトのファイル名 → 控えのフォルダの名前（1 階層・Windows で使える字だけ）。使えない字を変えた・長さを切った時は元の名前の印を付ける"""
    base = re.sub(r'\.(nlmf|bslm|bsnm)$', '', str(name or ''), flags=re.I).strip()
    if not base:
        return UNSAVED
    s = unicodedata.normalize('NFC', base)
    s = ''.join('_' if c in '<>:"/\\|?*' or unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Co', 'Cn', 'Zl', 'Zp') else c for c in s)
    s = s[:FOLDER_MAX].strip(' .')
    if not s or _RESERVED.fullmatch(s):
        s = '_' + s
    if s != base or s.casefold() == UNSAVED:
        s += '~' + hashlib.sha256(base.encode('utf-8', 'surrogatepass')).hexdigest()[:8]
    return s


def digest(data):
    """中身の印（savedAt と view を除いた SHA-256 の頭 12 字）。view は buildProjectText の最上位の 1 つだけ（入れ子の無い形）を 1 回だけ外す"""
    body = _VIEW.sub(b'', _SAVED_AT.sub(b'', data, count=1), count=1)
    return hashlib.sha256(body).hexdigest()[:12]


def _stamp(at):
    """epoch 秒 → '20261217-083755+0900'（この PC の時刻と、UTC との差＝夏時間の切り替わりでも前後が決まる）"""
    return datetime.datetime.fromtimestamp(at).astimezone().strftime('%Y%m%d-%H%M%S%z')


def _at(stamp):
    """_stamp の逆（形が合わなければ None）"""
    try:
        return datetime.datetime.strptime(stamp, '%Y%m%d-%H%M%S%z').timestamp()
    except ValueError:
        return None


def _gzip(data, at, meta):
    """注釈（meta の JSON・ASCII）付きの gzip。中のファイル名は project.nlmf"""
    c = zlib.compressobj(6, zlib.DEFLATED, -15)
    body = c.compress(data) + c.flush()
    head = b'\x1f\x8b\x08' + bytes([0x08 | 0x10]) + struct.pack('<L', int(at) & 0xffffffff) + b'\x00\xff'
    return (head + b'project.nlmf\x00' + json.dumps(meta, ensure_ascii=True, separators=(',', ':')).encode('ascii') + b'\x00'
            + body + struct.pack('<LL', zlib.crc32(data) & 0xffffffff, len(data) & 0xffffffff))


def _gunzip(raw):
    """_gzip の逆（上限 MAX_BODY・壊れていれば broken）"""
    try:
        d = zlib.decompressobj(31)
        out = d.decompress(raw, MAX_BODY + 1)
        if len(out) > MAX_BODY or not d.eof:
            raise BackupError('broken')
        return out
    except zlib.error:
        raise BackupError('broken')


def _meta(path):
    """控えの注釈 {name, song, n}（無い・壊れていれば空）。頭の数 KB だけ読む"""
    try:
        with open(path, 'rb') as f:
            b = f.read(8192)
        if b[:3] != b'\x1f\x8b\x08' or b[3] != 0x18:
            return {}
        i = b.index(b'\0', 10) + 1
        m = json.loads(b[i:b.index(b'\0', i)])
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError, IndexError):
        return {}


def _is_link(path):
    """リンク（シンボリックリンク・ジャンクション）か。調べられなければリンクとして扱う（触らない側）"""
    try:
        return os.path.islink(path) or os.path.isjunction(path)
    except OSError:
        return True


def _write(path, data):
    """同じフォルダの一時ファイルに書き終えて（fsync＝電源が落ちても中身が届いている）から置き換える"""
    tmp = os.path.join(os.path.dirname(path), '~%s.tmp' % secrets.token_hex(8))
    try:
        with open(tmp, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        for i in range(20):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:   # ウイルス対策ソフト等が開いている（serve.py の _write_text_atomic と同じ）
                if i == 19:
                    raise
                time.sleep(0.05)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ---- 動いているプロセスの見分け（番号は使い回されるので、始まった時刻も合わせて見る） ----

def proc_start(pid):
    """そのプロセスの始まった時刻（中身の意味は問わない 16 進の文字列）。動いていなければ ''・調べられなければ None"""
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        h = k.OpenProcess(0x1000 | 0x100000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE
        if not h:
            return '' if ctypes.get_last_error() == 87 else None   # 87＝その番号のプロセスは無い（ほかは権限など＝分からない）
        try:
            if k.WaitForSingleObject(h, 0) == 0:   # 終わっている（誰かがハンドルを持っているだけ）
                return ''
            t = [wintypes.FILETIME() for _ in range(4)]
            if not k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
                return None
            return '%x' % ((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime)
        finally:
            k.CloseHandle(h)
    try:
        with open('/proc/%d/stat' % int(pid), encoding='utf-8', errors='replace') as f:
            return '%x' % int(f.read().rsplit(')', 1)[1].split()[19])
    except FileNotFoundError:
        return ''
    except (OSError, ValueError, IndexError):
        return None


class BackupStore:
    def __init__(self, data_dir, keep=None):
        """keep(): 環境設定の残す期間（bsnm_bakKeep の値・無い・知らない値＝既定の 6 か月）"""
        self.root = os.path.join(data_dir, ROOT_NAME)
        self._keep = keep or (lambda: None)
        self._lock = threading.RLock()     # 書く・片付ける・印を交互にする（サーバーは要求ごとに別のスレッド）
        self._metas = {}                   # 控えの名前（root から）→ 注釈（名前が同じなら中身も同じ）
        self._cleaned = 0.0
        self._cleaning = False
        self._run = None                   # この回の印のファイルの場所（track_runs の後だけ）
        self._ended = False
        self._asked = []                   # pending で見つけた、落ちた回の印

    # ---- 一覧 ----
    def _folders(self):
        """控えのフォルダの名前（リンク・.runs は除く）"""
        try:
            with os.scandir(self.root) as it:
                names = [e.name for e in it if not e.name.startswith('.') and e.is_dir(follow_symlinks=False)]
        except OSError:
            return []
        return [n for n in names if not _is_link(os.path.join(self.root, n))]

    def _entries(self, folder):
        """1 つのフォルダの控え [{rel, at, kind, dig, bytes}]（新しい順）。形の違う名前・リンクは無いものとして扱う"""
        out = []
        try:
            with os.scandir(os.path.join(self.root, folder)) as it:
                for e in it:
                    m = FILE_RE.fullmatch(e.name)
                    at = _at(m.group(1)) if m else None
                    if at is None or not e.is_file(follow_symlinks=False):
                        continue
                    out.append({'rel': folder + '/' + e.name, 'at': at, 'kind': m.group(2), 'dig': m.group(3), 'bytes': e.stat(follow_symlinks=False).st_size})
                    if len(out) >= MAX_FILES:
                        break
        except OSError:
            pass
        out.sort(key=lambda x: (x['at'], x['rel']), reverse=True)
        return out

    @staticmethod
    def _id(rel):
        return hashlib.sha256(rel.encode('utf-8', 'surrogatepass')).hexdigest()[:24]

    def _path(self, rel):
        return os.path.join(self.root, *rel.split('/'))

    def _meta_of(self, rel):
        m = self._metas.get(rel)
        if m is None:
            raw = _meta(self._path(rel))
            n = raw.get('n')
            m = {'name': _clean_str(raw.get('name')), 'song': _clean_str(raw.get('song')), 'n': n if isinstance(n, int) and 0 <= n <= MAX_BODY else None}
            if len(self._metas) >= MAX_FILES:
                self._metas.clear()
            self._metas[rel] = m
        return m

    def _item(self, e):
        m = self._meta_of(e['rel'])
        return {'id': self._id(e['rel']), 'at': int(e['at'] * 1000), 'kind': e['kind'], 'song': m['song'], 'size': m['n'] if m['n'] is not None else e['bytes']}

    def list(self):
        """プロジェクトごとの控え（どちらも新しい順）。name＝プロジェクトのファイル名（'' ＝まだ保存していないプロジェクト）"""
        out = []
        for f in self._folders():
            es = self._entries(f)
            if es:
                out.append({'name': '' if f == UNSAVED else self._meta_of(es[0]['rel'])['name'] or f, 'items': [self._item(e) for e in es],
                            'bytes': sum(e['bytes'] for e in es)})
        out.sort(key=lambda p: p['items'][0]['at'], reverse=True)
        return {'ok': True, 'projects': out}

    def status(self):
        """環境設定の行: 控えの数とディスクの上の大きさの合計"""
        n = total = 0
        for f in self._folders():
            es = self._entries(f)
            n += len(es)
            total += sum(e['bytes'] for e in es)
        return {'ok': True, 'count': n, 'bytes': total}

    def _find(self, bid):
        if not isinstance(bid, str) or not ID_RE.fullmatch(bid):
            raise BackupError('bad-request')
        for f in self._folders():
            for e in self._entries(f):
                if self._id(e['rel']) == bid:
                    return e
        raise BackupError('not-found')

    def read(self, bid):
        """控えの中身（.nlmf のバイト列）"""
        e = self._find(bid)
        try:
            if e['bytes'] > MAX_BODY:
                raise BackupError('broken')
            with open(self._path(e['rel']), 'rb') as f:
                return _gunzip(f.read())
        except OSError:
            raise BackupError('not-found')

    def open_dir(self):
        """控えのフォルダ（無ければ作る）の場所"""
        try:
            os.makedirs(self.root, exist_ok=True)
        except OSError:
            raise BackupError('write-failed')
        return self.root

    # ---- 書く ----
    def put(self, kind, name, song, data, now=None, file=None):
        """控えを 1 つ書く → {id, skipped}。一番新しい控えと同じ中身なら書かない（自動の控えの後に同じ中身を保存したら、種類だけ保存に変える）。
        before（上書きする前の古い中身）は、どれかの控えと同じなら書かない（いつもは前の保存の控えがある）。
        file＝自動の控えの時の保存先 {path, size, mtime}（serve.py の PROJECTS.mark_file が作る。無ければ None）＝この回の印に入れる"""
        if kind not in KINDS or not isinstance(data, (bytes, bytearray)) or data[:64].lstrip()[:1] != b'{':
            raise BackupError('bad-request')
        if len(data) > MAX_BODY:
            raise BackupError('too-large')
        name, song = _clean_str(name), _clean_str(song)
        at = time.time() if now is None else now
        dig = digest(bytes(data))
        with self._lock:
            folder = _folder_of(name)
            d = os.path.join(self.root, folder)
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                raise BackupError('write-failed')
            if _is_link(d):
                raise BackupError('write-failed')
            es = self._entries(folder)
            hit = next((e for e in (es if kind == 'before' else es[:1]) if e['dig'] == dig), None)
            if hit and hit['kind'] == 'auto' and kind != 'auto':   # 自動の控えと同じ中身を保存した＝保存の控えとして長く残す
                rel = '%s/%s_save_%s.nlmf.gz' % (folder, os.path.basename(hit['rel']).split('_', 1)[0], dig)
                try:
                    os.replace(self._path(hit['rel']), self._path(rel))
                except OSError:
                    rel = hit['rel']
            elif hit:
                rel = hit['rel']
            else:
                rel = '%s/%s_%s_%s.nlmf.gz' % (folder, _stamp(at), kind, dig)
                try:
                    _write(self._path(rel), _gzip(bytes(data), at, {'name': name, 'song': song, 'n': len(data)}))
                except OSError:
                    raise BackupError('write-failed')
            if kind == 'auto':
                self._mark(rel, file)
            self._clean_later()
        return {'ok': True, 'id': self._id(rel), 'skipped': bool(hit)}

    # ---- 片付け ----
    def _keep_days(self):
        try:
            v = self._keep()
        except Exception:
            v = None
        return KEEP_DAYS.get(v if isinstance(v, str) else '', KEEP_DAYS[KEEP_DEFAULT])

    @staticmethod
    def stale(entries, now, days):
        """片付ける控え（entries は 1 つのプロジェクトの新しい順）: 期間を過ぎた物・間引く物。時計が戻っていた＝未来の日時の物は残す"""
        out, seen, used = [], set(), 0
        for e in entries:
            age, day = now - e['at'], e['rel'].rsplit('/', 1)[-1][:8]   # 日は控えを書いた時の、この PC の日付
            if days and age > days * DAY:
                out.append(e)
                continue
            auto = e['kind'] == 'auto'
            daily, key = ('auto' if auto else 'save', day), None   # key＝この枠にもっと新しい控えがあれば消す（None＝必ず残す）
            if used > BUDGET:
                key = daily
            elif age > (AUTO_ALL if auto else SAVE_ALL):
                key = ('slot', int(e['at'] // AUTO_SLOT)) if auto and age <= DAY else daily
            if key in seen:
                out.append(e)
                continue
            seen.update((daily, ('slot', int(e['at'] // AUTO_SLOT)) if auto else daily))
            used += e['bytes']
        return out

    def clean(self, now=None):
        """期間を過ぎた控えを消し、古い控えを間引く（上の stale）。消した数を返す。リンクの先・形の違う名前の物には触らない"""
        now = time.time() if now is None else now
        n = 0
        if _is_link(self.root):
            return 0
        with self._lock:
            days, hold = self._keep_days(), self._held()
            for f in self._folders():
                for e in self.stale(self._entries(f), now, days):
                    if e['rel'] in hold:   # 動いている回・まだ聞いていない落ちた回の控え
                        continue
                    try:
                        os.remove(self._path(e['rel']))
                        self._metas.pop(e['rel'], None)
                        n += 1
                    except OSError:
                        pass
                d = os.path.join(self.root, f)
                self._clean_tmp(d, now)
                try:
                    os.rmdir(d)   # 空になった時だけ消える
                except OSError:
                    pass
            self._clean_tmp(os.path.join(self.root, RUNS), now)
            self._cleaned = time.monotonic()
        return n

    @staticmethod
    def _clean_tmp(d, now):
        """書きかけで落ちた時の一時ファイル（1 日より前の物）"""
        try:
            with os.scandir(d) as it:
                old = [e.path for e in it if TMP_RE.fullmatch(e.name) and e.is_file(follow_symlinks=False) and now - e.stat(follow_symlinks=False).st_mtime > DAY]
        except OSError:
            return
        for p in old:
            try:
                os.remove(p)
            except OSError:
                pass

    def _clean_later(self, delay=2.0):
        """裏で片付ける（前の片付けから間が短ければ何もしない）"""
        if self._cleaning or (self._cleaned and time.monotonic() - self._cleaned < CLEAN_EVERY):
            return
        self._cleaning = True

        def run():
            try:
                time.sleep(delay)
                self.clean()
            except Exception:
                pass   # 片付けられなくても、控え・保存には影響しない
            finally:
                self._cleaning = False
        threading.Thread(target=run, daemon=True).start()

    # ---- 動いている回の印（exe 版だけ・次に起動した時に「バックアップから戻しますか」と聞くため） ----
    def track_runs(self):
        """この回の印を付け始める（app.py から。呼ばなければ印を付けず、pending は何も返さない。python serve.py ではタブを閉じたのか落ちたのかを見分けられない）"""
        st = proc_start(os.getpid())
        if st:
            self._run = os.path.join(self.root, RUNS, '%d-%s.json' % (os.getpid(), st))

    def _mark(self, rel, file=None):
        if not self._run or self._ended:
            return
        try:
            os.makedirs(os.path.dirname(self._run), exist_ok=True)
            m = self._meta_of(rel)
            d = {'v': 1, 'backup': rel, 'name': m['name'], 'song': m['song'], 'time': time.time()}
            if file:
                d['file'] = file   # 保存先（元のファイル）の場所・大きさ・更新時刻（サーバーが知っている物だけ）
            _write(self._run, json.dumps(d).encode('utf-8'))
        except OSError:
            pass   # 印が書けなくても控えは残っている

    def mark(self, bid, file=None):
        """控えから開いた（＝未保存の編集がある状態で始まる）時に、その控えをこの回の印にする。file＝戻した後の保存先（put と同じ形・無ければ None）"""
        with self._lock:
            self._mark(self._find(bid)['rel'], file)
            self._asked = [p for p in self._asked if p != self._run]   # 新しく付けた印は answer で消さない
        return {'ok': True}

    def clear(self):
        """未保存の編集が無くなった（保存した・捨てた・元に戻した）"""
        with self._lock:
            if self._run:
                try:
                    os.remove(self._run)
                except OSError:
                    pass
        return {'ok': True}

    def end_run(self):
        """正しく閉じた（app.py の closing）。この後に届いた控えは印を付けない"""
        with self._lock:
            self._ended = True
            self.clear()

    def _marks(self):
        """印 [(場所, 落ちた回か, 中身 か None)]。番号と始まった時刻の両方が合うプロセスが動いていれば「動いている」・調べられない時も動いている側に倒す"""
        out = []
        try:
            names = os.listdir(os.path.join(self.root, RUNS))
        except OSError:
            return out
        for n in names:
            m = RUN_RE.fullmatch(n)
            p = os.path.join(self.root, RUNS, n)
            if not m or not os.path.isfile(p) or _is_link(p):
                continue
            st = proc_start(int(m.group(1)))
            try:
                with open(p, 'rb') as f:
                    d = json.loads(f.read(65536))
                if not (isinstance(d, dict) and isinstance(d.get('backup'), str)):
                    d = None
            except (OSError, ValueError):
                d = None
            out.append((p, st is not None and st != m.group(2), d))
        return out

    def _held(self):
        return {d['backup'] for _, _, d in self._marks() if d}

    def pending(self, check_file=None):
        """前の回が未保存のまま終わっていて（落ちた・強制終了・電源断）、その自動の控えが読めるなら、聞く内容を返す。
        {ok, ask: {id, at, name, song[, file]} か None, more: ほかにも落ちた回がある数}。印が壊れている・控えがもう無い物は、聞かずに片付ける。
        check_file(印の file) → 画面へ返す元のファイルの様子（serve.py の PROJECTS.recover・場所は返さない）か None＝印の場所はファイル由来として向こうで確かめる"""
        self._clean_later(20.0)   # 起動の後の片付け（曲・プロジェクトの読み込みと重ならないように）
        if not self._run:
            return {'ok': True, 'ask': None, 'more': 0}
        found = []
        with self._lock:
            for p, dead, d in self._marks():
                if not dead and p != self._run:   # この回の印が起動の時にある＝画面だけが読み直された（未保存だった物は画面から消えている）
                    continue
                e = None
                if d:
                    try:
                        e = self._find(self._id(d['backup']))
                        self.read(self._id(e['rel']))
                    except BackupError:
                        e = None
                if e:
                    found.append((e, p, d))
                else:
                    self._drop(p)
            found.sort(key=lambda x: x[0]['at'], reverse=True)
            self._asked = [p for _, p, _ in found]
        if not found:
            return {'ok': True, 'ask': None, 'more': 0}
        e, _, d = found[0]
        ask = {**self._item(e), 'name': self._meta_of(e['rel'])['name']}
        if check_file and d.get('file') is not None:   # 鍵の外で（NAS の元のファイルを確かめる間、控えを止めない）
            try:
                f = check_file(d['file'])
            except Exception:
                f = None
            if f:
                ask['file'] = f
        return {'ok': True, 'ask': ask, 'more': len(found) - 1}

    def answer(self):
        """聞いた回の印を消す（同じ回の事は二度と聞かない。控えは残る）"""
        with self._lock:
            for p in self._asked:
                self._drop(p)
            self._asked = []
        return {'ok': True}

    @staticmethod
    def _drop(p):
        try:
            os.remove(p)
        except OSError:
            pass
