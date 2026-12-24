# NLM開発サーバー: キャッシュ無効ヘッダ付き（Chromeの古いファイル使い回しを根絶）
# ＋ アセット(asset/)クリップの保存/改名/削除API（ローカル専用。Tauri化時はネイティブ書込みへ置換）
import errno, hmac, http.server, json, math, os, posixpath, re, secrets, shutil, subprocess, sys, tempfile, threading, time
from urllib.parse import unquote, urlsplit, parse_qs
from rating_plugin import RatingPlugin, PluginError
from automodder_plugin import AutoModderPlugin, PluginError as AutoModderError
from app_update import Updater, UpdateError
from media_library import MediaLibrary, LibError, RatingCache
from song_details import SongDetails
from beatsaver_api import BeatSaverLookup
from song_analysis.service import AnalysisService, AnalysisError, MAX_UPLOAD as ANALYSIS_MAX_UPLOAD
from song_analysis import sep_pack
from replays import ReplayStore, ReplayError, KEEP_MAX as REPLAY_KEEP_MAX, EGG_MAX as REPLAY_EGG_MAX, stop_viewers
from langpack import LangPacks, LangError, MAX_FILE as LANG_MAX_FILE
from project_backup import BackupStore, BackupError, MAX_BODY as BACKUP_MAX_BODY
from native_paths import _path_kind

# BASE_DIR = Webコンテンツの置き場（読み取り専用でよい）。exe化(PyInstaller)ではバンドル展開先を渡す。
# DATA_DIR = 書き込み対象（config/settings.json と asset/*.nlmclip）。exe化では exe と同居のユーザー書込み可フォルダを渡す。
# 環境変数が無ければ両方 NLM/ を指す＝dev の従来動作と完全に同じ。
BASE_DIR = os.environ.get('NLM_BASE_DIR') or os.path.dirname(os.path.abspath(__file__))          # NLM/
DATA_DIR = os.environ.get('NLM_DATA_DIR') or BASE_DIR
ASSET_DIR = os.path.join(DATA_DIR, 'asset')                     # 素材は NLM/asset（ヘルバ様指定 2026-07-14: ルート直下→NLM内へ移動）
ASSET_SEED_DIR = os.path.join(BASE_DIR, 'asset')               # バンドル同梱の見本クリップ（DATA_DIR に無い時のフォールバック）
CONFIG_DIR = os.path.join(DATA_DIR, 'config')
SETTINGS_FILE = os.path.join(CONFIG_DIR, 'settings.json')        # 個人の環境設定(bsnm_*)をファイル保存（localStorageの喪失対策）
LANG_DIR = os.path.join(DATA_DIR, 'lang')                       # exe の隣の lang/（利用者の言語パックの置き場・langpack.py）
LANG_SEED_DIR = os.path.join(BASE_DIR, 'lang')                  # 同梱の訳（アプリの中の lang/）
# 初めて起動した人か（起動した時に、config/ に設定・記録のファイルが 1 つも無い）。操作のモードを聞く画面の文を変えるためだけに使う（/__update/status の firstRun）。
# settings.default.json は同梱の初期値なので数えない（python serve.py では同じフォルダにある）
def _first_run():
    try:
        return not any(n.endswith('.json') and n != 'settings.default.json' for n in os.listdir(CONFIG_DIR))
    except OSError:
        return True


FIRST_RUN = _first_run()
OPEN_FILE = os.environ.get('NLM_OPEN_FILE') or ''              # ダブルクリックで開くファイル（app.pyが%1から設定）。ネイティブパスなので保存もここへ書き戻せる（PROJECTS の保存先の 1 つ）

# 本体の自動更新（app_update.py）。exe 版では DATA_DIR＝exe の隣＝差し替える配布フォルダ
UPDATER = Updater(BASE_DIR, DATA_DIR, bool(getattr(sys, 'frozen', False)))

# MEDIA ライブラリ（2026-10-12）。記録したフォルダ（config/library.json）は exe 版のフォルダ選択ダイアログ（app.py の
# Api.lib_pick_folder）からだけ増える。JS から受け取るのは記録の id と、その中の相対パス・ファイル名だけ（media_library.py）。
# 全曲データ（song_details.py・jsDelivr）と BeatSaver（beatsaver_api.py）の取得先 URL はそれぞれのファイルに固定。
# NLM_PLAYDATA はプレイ記録の既定の場所の差し替え（テスト用。利用者の本物の記録を読まないように）
# NLM_NO_NET=1 はネットへ出ない（自動テスト用。画面は記録したライブラリを読むと全曲データの取得を頼むため、テストのサーバーが
# 毎回 jsDelivr から約10MB を取りに行かないように。全曲データ・BeatSaver の取得は「通信の失敗」として扱われる）
def _no_net(*a, **k):
    import urllib.error
    raise urllib.error.URLError('NLM_NO_NET')
_NET = None if os.environ.get('NLM_NO_NET') != '1' else _no_net
LIBRARY = MediaLibrary(DATA_DIR, default_playdata=os.environ.get('NLM_PLAYDATA') or None)
SONG_DETAILS = SongDetails(DATA_DIR, app_root=BASE_DIR, opener=_NET)
BEATSAVER = BeatSaverLookup(DATA_DIR, app_root=BASE_DIR, opener=_NET)
RATING_CACHE = RatingCache(DATA_DIR)
# 曲の解析（song_analysis/。2026-10-19）。音源は OS の一時フォルダの下の専用フォルダに置く（exe 隣の config/ ではない）。
# NLM_ANALYSIS_DIR はその置き場の差し替え（テスト用）
ANALYSIS = AnalysisService(os.environ.get('NLM_ANALYSIS_DIR') or None)
# 打点の分ける部品（パック＝PyTorch＋Demucs・利用者が入れる・song_analysis/sep_pack.py・2026-12-13）。置き場は exe の隣の plugins/separator/
# （自動更新・build_and_deploy.py が上書きしない利用者のデータ。python serve.py ではリポジトリの plugins/＝.gitignore）。NLM_SEPARATOR_DIR で差し替え（テスト用・
# その時はそこだけを使う）。ANP と共通の部品: 先に ANP が入れていれば、案内ファイル（<LOCALAPPDATA>/StemSeparatorPack/pack.json）か ANP の設定の
# sep_dir のパックを使う（NLM_SEP_SHARED・NLM_ANP_CONFIG で差し替え＝テストは一時フォルダ＝利用者の本物を読まない・書かない）。
# JS から受け取るのは種類（auto・cpu・gpu）だけ（取る物・URL は separator/sep_install.py の一覧に固定・場所は受け取らない）
SEPARATOR = sep_pack.SepPack(os.environ.get('NLM_SEPARATOR_DIR') or os.path.join(DATA_DIR, 'plugins', 'separator'),
                             fixed=bool(os.environ.get('NLM_SEPARATOR_DIR')))
sep_pack.use(SEPARATOR)   # 打点の仕事（stems.separator()）がこのパックで分ける
# REPLAY の窓（BeatLeader のリプレイ・replays.py・2026-11-22）。リプレイのフォルダは exe 版のダイアログ（app.py の Api.replay_pick_folder）で
# 選んだ物か自動（MEDIA のライブラリに記録したフォルダから推定）。JS から場所を渡す口は無い。
# NLM_REPLAYS はリプレイのフォルダの差し替え（テスト用。os.pathsep 区切り・あれば自動の検出をしない＝利用者の本物のリプレイを読まない）
REPLAYS = ReplayStore(DATA_DIR, BASE_DIR, library=LIBRARY, env_dirs=os.environ.get('NLM_REPLAYS'))

# ヘルプのメニュー・「NLM について」から開くページと文書（/__help/*・2026-10-28）。JS から受け取るのは下の表の名前と言語だけ
# （URL・ファイルの場所はここに固定）。文書は exe の隣（DATA_DIR）を先に、無ければ BASE_DIR を探してメモ帳で開く。
# NLM_NO_OPEN=1 は実際には開かない（自動テスト用。開く物を応答の opened で返す）
HELP_REPO = 'https://github.com/Oz-Co-two/nlm-oz-co2'
HELP_DOCS = {
    'tutorial': {'ja': HELP_REPO + '/blob/master/docs/tutorial.md', 'en': HELP_REPO + '/blob/master/docs/tutorial.en.md'},
    'advanced': {'ja': HELP_REPO + '/blob/master/docs/tutorial-advanced.md', 'en': HELP_REPO + '/blob/master/docs/tutorial-advanced.en.md'},
    'home': {'ja': HELP_REPO, 'en': HELP_REPO + '/blob/master/README.en.md'},
    'original': {'ja': 'https://helba.flashhub.net/nlm/', 'en': 'https://helba.flashhub.net/nlm/'},
}
HELP_FILES = {'license': 'LICENSE', 'notices': 'THIRD_PARTY_NOTICES.txt'}
_NO_OPEN = os.environ.get('NLM_NO_OPEN') == '1'


def _help_open_url(url):
    import webbrowser
    webbrowser.open(url)


def _help_open_file(path):
    if os.name == 'nt':   # 拡張子の無い LICENSE も開けるようにメモ帳を名指しする
        subprocess.Popen(['notepad.exe', path])
    else:
        import webbrowser, pathlib
        webbrowser.open(pathlib.Path(path).as_uri())

# ---- 言語パック（画面の言語・langpack.py・2026-12-09） ----
# 同梱の訳（アプリの中の lang/）と利用者のパック（exe の隣の lang/・開発は lang.local/）を、読む時にキー単位で重ねる（利用者の場所へは写さない）。
# 言語は 環境変数 NLM_LANG → 画面が送る設定 bsnm_lang（無い・auto＝自動）→ OS の表示言語（ja・en）。重ね方と守りは langpack.py。
# 画面は起動の頭で /__lang/dict を同期で読み（js/i18n-boot.js）、言語の一覧・インストール・ひな形・フォルダを開くは /__lang/*（_lang）。
LANGS = LangPacks(BASE_DIR, DATA_DIR)


# ---- プロジェクトの控え（project_backup.py・2026-12-17） ----
# exe の隣の backup/ に、保存した中身・未保存の編集の自動の控え・上書きする前の古い中身を置く（/__backup/*＝_backup）。残す期間は環境設定 bsnm_bakKeep。
# 動いている回の印（落ちた後の「バックアップから戻しますか」）は app.py が track_runs を呼んだ時だけ
def _backup_keep():
    with _settings_lock:
        with open(SETTINGS_FILE, encoding='utf-8') as f:
            return json.load(f).get('bsnm_bakKeep')


BACKUPS = BackupStore(DATA_DIR, keep=_backup_keep)


def _open_folder(path):
    """フォルダをエクスプローラーで開く（ShellExecute・media_library と同じ）"""
    if os.name == 'nt':
        os.startfile(path)   # noqa: S606（langpack の利用者のパックのフォルダ・プロジェクトの控えのフォルダ・asset/ の中のフォルダだけ）
    else:
        import webbrowser, pathlib
        webbrowser.open(pathlib.Path(path).as_uri())


_CLIP_NAME_MAX = 100   # アセットのファイル名の長さ（拡張子と連番を除く）。長い名前のクリップも保存できるように切る（Windows の 255 文字・フォルダを含めた 260 文字の上限）。中の名前はそのまま

def _safe(name):
    # 名前 → アセットのファイル名（拡張子なし）。安全化（パストラバーサル・不正文字の除去）。ディレクトリ部は捨てる
    name = os.path.basename(str(name or ''))
    name = re.sub(r'\.nlmclip$', '', re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(), flags=re.I)
    return name[:_CLIP_NAME_MAX].strip().strip('.') or 'clip'

_asset_lock = threading.Lock()   # アセットの保存・改名・削除は1つずつ（続けて保存した時に、同じ番号の名前へ2つ書かないように）

def _asset_file(rel):
    """一覧のアセット（asset/ からの相対パス。サブフォルダの区切りは /）の実際の場所。asset/ の外へ出る物・.nlmclip でない物は None（2026-12-17）。
    以前はファイル名だけを見ていて、サブフォルダの中のアセットを消す・改名すると、直下にある同じファイル名の別のアセットが消えた"""
    parts = str(rel or '').split('/')
    if not parts[-1].lower().endswith('.nlmclip') or any(p.strip('. ') == '' or re.search(r'[:\\\x00-\x1f]', p) for p in parts):
        return None
    p = os.path.join(ASSET_DIR, *parts)
    root, real = os.path.realpath(ASSET_DIR), os.path.realpath(p)
    return p if real.startswith(root + os.sep) else None   # リンク（ジャンクション）の先は触らない

_ASSET_DEPTH = 8   # asset/ の中のフォルダを何段まで見るか（暴走防止）

def _asset_list():
    """MEDIA の一覧のための asset/ の中の全部のファイル [{rel, sig}]（2026-12-17）。rel＝asset/ からの相対パス（区切りは /）・並びは名前の順（フォルダも混ぜて）。
    sig＝大きさと更新時刻（画面は前と同じ物を読み直さない・絵を作り直さない）。同じフォルダ（リンクの輪）は 1 回だけ"""
    out, seen = [], set()

    def walk(folder, rel, depth):
        real = os.path.normcase(os.path.realpath(folder))
        if real in seen:
            return
        seen.add(real)
        with os.scandir(folder) as it:
            entries = sorted(it, key=lambda e: e.name.lower())
        for e in entries:
            try:
                e.name.encode('utf-8')   # 名前を送れない（壊れた文字の）物は飛ばす
                if e.is_dir():
                    if depth < _ASSET_DEPTH:
                        walk(e.path, rel + e.name + '/', depth + 1)
                    continue
                st = e.stat()   # Windows ではフォルダを読んだ時の値＝1つずつ開かない（数百個でも速い）
            except (OSError, UnicodeError):
                continue
            out.append({'rel': rel + e.name, 'sig': '%d-%d' % (st.st_size, st.st_mtime_ns)})

    walk(ASSET_DIR, '', 0)
    return out

# ---- アクセス制御（2026-09-28） ----
# 待ち受けは127.0.0.1のみだが、それだけでは「普段のブラウザで開いた悪意あるサイトが127.0.0.1へ要求を送る」
# 攻撃（CSRF）と、DNSリバインディング（攻撃者のドメイン名を127.0.0.1へ向け直して読み書きする）を防げない。
#  ① Hostヘッダーがローカルの名前でなければ拒否（DNSリバインディング対策）
#  ② 書き込み系(POST)は独自ヘッダー X-NLM-Request 必須。他サイトからこのヘッダー付きで送るにはブラウザの
#     事前確認(CORSプリフライト)が必要で、ここはそれを許可しないため送れない（アプリ自身の通信は同一オリジンなので影響なし）
#  ③ Originヘッダーが付いていて他サイトのものなら拒否（念のための二重化）
# Docker/WSLのポート転送やリバースプロキシで別名アクセスする場合は、環境変数 NLM_ALLOWED_HOSTS に
# カンマ区切りでホスト名を追加する（例: NLM_ALLOWED_HOSTS=nlm.local,192.168.0.10）。
ALLOWED_HOSTS = {'127.0.0.1', 'localhost', '::1'} | {
    h.strip().lower() for h in (os.environ.get('NLM_ALLOWED_HOSTS') or '').split(',') if h.strip()}

# ---- 合言葉（2026-10-11・セキュリティ点検 2026-10-10 の F8） ----
# 上の①〜③はブラウザ経由の攻撃への対策で、ブラウザ以外のプログラムから直接送られると全部通る（固定の値なので誰でも付けられる）。
# 同じPCの別アカウントや、ポート転送で届く LAN の他の機器から API を使われないよう、起動ごとの合言葉を X-NLM-Token ヘッダーで求める。
#  - 画面へは URL の #k=… で渡す（access_url。# 以降はサーバーへも Referer にも送られない）。JS は settings-mirror.js が
#    同じオリジンへの fetch/XHR に自動で付ける。
#  - Cookie では渡さない: 127.0.0.1 の Cookie はポートを区別しないため、別ポートに立てられたページへも送られて盗まれる。
#  - 合言葉なしで返すのは PUBLIC_* の静的ファイル（<script src>・<link>・<img>・import() はヘッダーを付けられない）だけ。
#    守る場所を列挙すると取りこぼす（asset/ 内のジャンクションで抜けられた）ので、返してよい物だけを列挙する。
SESSION_TOKEN = secrets.token_urlsafe(32)
PUBLIC_FILES = {'editor.html'}
PUBLIC_DIRS = {'js', 'css', 'icons', 'fonts', 'preview-v4', 'guide'}   # guide＝画面の中の案内の画像（<img>。2026-10-20）


def access_url(port, host='127.0.0.1'):
    """合言葉付きの、エディタを開く URL"""
    return 'http://%s:%d/editor.html#k=%s' % (host, port, SESSION_TOKEN)


def _url_parts(path):
    """URL のパスを translate_path と同じ手順で要素に分ける（? # を落とし、%xx を戻して .. を畳む）"""
    rel = posixpath.normpath(unquote(path.split('?', 1)[0].split('#', 1)[0]))
    return [p for p in rel.split('/') if p and p != '.']


def _is_public(path):
    """合言葉なしで返してよい静的ファイルか。名前の完全一致だけで判定する（大文字小文字のみ同一視）。
    8.3 形式の短い名前・末尾の点などの別名は一致しない＝合言葉が要る側に倒れる"""
    parts = [p.lower() for p in _url_parts(path)]
    if not parts:
        return False
    if len(parts) == 1:
        return parts[0] in PUBLIC_FILES
    return parts[0] in PUBLIC_DIRS

def _hostname(hostport):
    """'127.0.0.1:8138' / '[::1]:8138' / 'localhost' → ホスト名部分（小文字）"""
    hp = (hostport or '').strip().lower()
    if hp.startswith('['):
        return hp[1:hp.find(']')] if ']' in hp else hp[1:]
    return hp.rsplit(':', 1)[0] if hp.count(':') == 1 else hp

_settings_lock = threading.Lock()   # config/settings.json の保存と配信を交互にする（書きかけを読ませない）


def _write_text_atomic(path, text):
    """一時ファイルに書き終えてから置き換える＝読み手が書きかけ（空・途中まで）を見ない・途中で落ちても前の中身が残る（2026-10-09）。
    以前は空にしてから書いていたため、保存と同時の読み込みが空のファイルを受け取ることがあった。
    Windows では置き換え先を他が開いていると失敗する（ウイルス対策ソフト・起動時に言語を読む app.py 等）ので少し待ってやり直す"""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    _retry_denied(lambda: os.replace(tmp, path))


def _retry_denied(fn):
    """fn を、拒まれている間（ほかのソフトが開いている等）は少し待ってやり直す（約 1 秒で諦めて PermissionError）"""
    for i in range(20):
        try:
            return fn()
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.05)


# ---- 利用者の .nlmf への上書き（/__project/save＝PROJECTS.save・2026-12-17）。仕組みと理由は docs/開発メモ/プロジェクトと保存.md「サーバーが書く .nlmf の書き方」 ----
class SaveError(Exception):
    """書けなかった訳（画面へ種類で返す・JS が訳す）。half のほかは、元のファイルは元の中身のまま:
    bad-request（中身がおかしい）・no-space（空き容量）・denied（読み取り専用・権限・ほかのソフトが使っている）・write-failed・half（その場で書く途中で失敗した）"""
    def __init__(self, code):
        super().__init__(code)
        self.code = code


_SAVE_TMP_RE = re.compile(r'~nlm-[0-9a-f]{16}\.tmp')   # 上書きの時に、同じフォルダに作る一時ファイル
_SAVE_TMP_OLD = 600.0        # 落ちて残った一時ファイルを片付けるまで（秒。書いている途中の物は、時刻が新しい・開いているので消えない）
_SAVE_PARSE_MAX = 8 * 1024 * 1024   # ここまでの中身は JSON として全部読んで確かめる（40MB では 1 秒を超え、その間ほかの要求も止まる＝大きい物は両端だけ）
_save_lock = threading.Lock()


def _disk_full(e):
    return e.errno in (errno.ENOSPC, errno.EDQUOT) or getattr(e, 'winerror', None) in (39, 112, 1295)   # ハンドル・ディスクがいっぱい・割り当ての上限


def _project_bytes(b):
    """保存の要求 → ファイルに書くバイト列（改行は今までの open(…, 'w') と同じ変換）。本文が無い・空・JSON の物でなければ bad-request"""
    text = b.get('text') if isinstance(b, dict) else None
    if not isinstance(text, str) or text[:1] != '{' or text[-1:] != '}':
        raise SaveError('bad-request')
    try:
        if len(text) <= _SAVE_PARSE_MAX and not json.loads(text):
            raise SaveError('bad-request')
        return text.replace('\n', os.linesep).encode('utf-8')
    except (ValueError, RecursionError):   # 組にならないサロゲート（UnicodeEncodeError）も
        raise SaveError('bad-request')


def _copy_props(src, st, dst):
    """置き換えで変わって困る物を、元のファイル src（st＝その os.stat）から一時ファイル dst へ写す: 作った日時・隠し／システム／検索の対象外の属性・
    そのファイルだけに付けたアクセス権（DACL。フォルダから受け継いだ権限だけのふつうのファイルでは何もしない）。写せない所（NAS など）では、新しいファイルの物になる"""
    if os.name != 'nt':
        return
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32')
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.SetFileTime.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 3
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.CreateFileW(dst, 0x100, 7, None, 3, 0, None)   # FILE_WRITE_ATTRIBUTES・共有は全部・ある物だけ
    if h and h != wintypes.HANDLE(-1).value:
        n = st.st_birthtime_ns // 100 + 116444736000000000   # 1601 年からの 100 ナノ秒
        k.SetFileTime(h, ctypes.byref(wintypes.FILETIME(n & 0xffffffff, n >> 32)), None, None)
        k.CloseHandle(h)
    if st.st_file_attributes & 0x2006:
        k.SetFileAttributesW(ctypes.c_wchar_p(dst), wintypes.DWORD(st.st_file_attributes & 0x2006 | 0x20))
    adv = ctypes.WinDLL('advapi32')
    adv.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    adv.SetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]

    def dacl(p):
        n = wintypes.DWORD()
        adv.GetFileSecurityW(p, 4, None, 0, ctypes.byref(n))   # 4＝DACL_SECURITY_INFORMATION。まず要る大きさを聞く
        buf = ctypes.create_string_buffer(n.value or 1)
        return buf if n.value and adv.GetFileSecurityW(p, 4, buf, n, ctypes.byref(n)) else None
    a, b = dacl(src), dacl(dst)
    if a and b and a.raw != b.raw:
        if a.raw[3] & 0x04:   # 「受け継いだ物を含む」の印（SE_DACL_AUTO_INHERITED）は、頼む印（…_REQ）も付けないと落ちる
            a[3] = a.raw[3] | 0x01
        adv.SetFileSecurityW(dst, 4, a)


def _overwrite(path, data):
    """その場で上書きする（置き換えられない所だけ）。先に長さを足りるだけ伸ばす＝空きが足りなければ、元の中身に触る前に分かる"""
    with open(path, 'r+b') as f:
        size = f.seek(0, 2)
        if len(data) > size:
            try:
                f.truncate(len(data))
            except OSError:
                f.truncate(size)
                raise
        try:
            f.seek(0)
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            raise SaveError('half')


def _write_project(path, data, kept):
    """利用者のファイル path の中身を data にする（書けなければ SaveError）。書き終えるまで元のファイルには触らない: 同じフォルダの一時ファイルに
    書き終えて（fsync）から置き換える＝途中で落ちても・空きが足りなくても・NAS が切れても、元の中身が残る（前は空にしてから書いていて、0 バイトになった）。
    置き換えられない時（フォルダに新しいファイルを作れない・ほかのソフトが開いている）は、kept（元の中身の控えが取れている）の時だけ、その場で上書きする"""
    if os.path.islink(path):   # リンクは残して、先のファイルを書き替える
        path = os.path.realpath(path)
    tmp, made = os.path.join(os.path.dirname(path), '~nlm-%s.tmp' % secrets.token_hex(8)), False
    try:
        try:
            _retry_denied(lambda: open(path, 'r+b').close())   # 書いてよいファイルか（中身には触らない）。置き換えだけだと、書き込みを禁じたファイルも替えられる
            st = os.stat(path)
        except FileNotFoundError:
            st = None   # 開いた後に消された・動かされた＝作り直す
        except PermissionError:
            raise SaveError('denied')
        if st is None or (st.st_nlink <= 1 and not getattr(st, 'st_file_attributes', 0) & 0x4000):   # ハードリンク（別の名前の方が古いまま残る）・暗号化したファイルは、置き換えずにその場で
            try:
                f = open(tmp, 'xb')
            except OSError as e:
                if _disk_full(e):
                    raise
            else:
                made = True
                with f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                if st is not None:
                    _copy_props(path, st, tmp)
                try:
                    _retry_denied(lambda: os.replace(tmp, path))
                    made = False
                    return _clean_save_tmp(os.path.dirname(path))
                except PermissionError:
                    pass
        if st is None or not kept:
            raise SaveError('write-failed')
        _overwrite(path, data)
    except OSError as e:
        raise SaveError('no-space' if _disk_full(e) else 'write-failed')
    finally:
        if made:
            try:
                os.remove(tmp)
            except OSError:
                pass


def _clean_save_tmp(folder):
    """書いている途中で落ちて残った一時ファイルを片付ける（この形の名前の、古いふつうのファイルだけ）"""
    try:
        with os.scandir(folder) as it:
            for e in it:
                if _SAVE_TMP_RE.fullmatch(e.name) and e.is_file(follow_symlinks=False) and time.time() - e.stat(follow_symlinks=False).st_mtime > _SAVE_TMP_OLD:
                    os.remove(e.path)
    except OSError:
        pass


def _in_map_dir(path):
    """そのファイルが譜面のフォルダ（同じ所に Info.dat がある）の中にあるか。サーバーが書く保存先（PROJECTS）の置き場所の注意に使う"""
    try:
        return os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(path)), 'Info.dat'))
    except OSError:
        return False


# ---- サーバーが書く保存先（PROJECTS・/__project/*・2026-12-18）。仕組みと理由は docs/開発メモ/プロジェクトと保存.md「サーバーが書く保存先」 ----
# この回に開いた・保存先に選んだプロジェクトのファイルの場所を、サーバーだけが持つ。場所が入るのは 3 つの道だけ: ダブルクリックで渡されたファイル（OPEN_FILE）・
# exe のネイティブのファイル選び（app.py の pick_project_open／pick_project_save＝利用者が選んだ物）・落ちた回の印（recover＝前の回にここが書いた物を確かめて）。
# 画面（JS）へは id（起動ごとの乱数・同じ場所はいつも同じ id）と名前・フォルダの名前だけを渡し、画面は id で「読む・書く・置き場所を見る」を頼む＝JS から場所を受ける口は無い
PROJECT_EXTS = ('.nlmf', '.bslm', '.bsnm')
_PROJ_ID_RE = re.compile(r'[0-9a-f]{24}')
_PROJ_PATH_MAX = 4096   # 落ちた回の印から読む場所の長さ（Windows の長いパスの上限より小さい物だけ）


class ProjectFiles:
    def __init__(self):
        self._lock = threading.Lock()
        self._by_id, self._by_key = {}, {}   # id → {path, sig: [大きさ, 更新時刻 ns]（最後に開いた・書いた時）, check}・字面（normcase(abspath)）→ id
        self.may_touch = lambda p: _path_kind(p) == 'local'   # 落ちた回の印の場所に触ってよいか。exe は app.py が _NativeAccess.may_touch に替える（UNC は、このPCで選んだ・ダブルクリックした物だけ）

    def add(self, path, expect=None):
        """場所 path を表に入れて id を返す（同じ場所なら前と同じ id）。expect＝落ちた回の印の [大きさ, 更新時刻]＝次に書く前に、ファイルが今もそれかを確かめる（check）。
        expect の無い時（ファイル選びで選んだ・ダブルクリック）は確かめを外す＝利用者が選んだ（前からあるファイルなら、上書きの確認はファイル選びが出す）"""
        p = os.path.abspath(path)
        k = os.path.normcase(p)
        with self._lock:
            tid = self._by_key.get(k)
            if tid is None:
                tid = secrets.token_hex(12)
                self._by_key[k], self._by_id[tid] = tid, {'path': p, 'sig': None, 'check': False}
            e = self._by_id[tid]
            if expect is not None:
                e['sig'], e['check'] = list(expect), True
            else:
                e['check'] = False
        return tid

    def _get(self, tid):
        if not isinstance(tid, str) or not _PROJ_ID_RE.fullmatch(tid):
            raise SaveError('bad-request')
        with self._lock:
            e = self._by_id.get(tid)
        if e is None:
            raise SaveError('not-found')
        return e

    @staticmethod
    def _now(path):
        """今の [大きさ, 更新時刻 ns]（無い・ふつうのファイルでない・読めない＝None）"""
        try:
            if not os.path.isfile(path):
                return None
            st = os.stat(path)
        except OSError:
            return None
        return [st.st_size, st.st_mtime_ns]

    def info(self, tid):
        """画面へ渡す名前・フォルダの名前（置き場所の注意の文）・譜面のフォルダの中か"""
        p = self._get(tid)['path']
        return {'name': os.path.basename(p), 'folder': os.path.basename(os.path.dirname(p)), 'mapDir': _in_map_dir(p)}

    def read(self, tid):
        """開く: 中身の文字（先頭の BOM は「開く…」の File.text() と同じく読み飛ばす）。読んだ時の大きさ・更新時刻を覚える（落ちた回の印に入れる）。
        読めない → OSError・文字として読めない → ValueError"""
        e = self._get(tid)
        with open(e['path'], 'r', encoding='utf-8-sig') as f:
            text = f.read()
            st = os.fstat(f.fileno())
        with self._lock:
            e['sig'], e['check'] = [st.st_size, st.st_mtime_ns], False
        return text

    def place(self, tid):
        """保存の前の確かめ: 名前・フォルダの名前・譜面のフォルダの中か・changed（落ちた回から戻した保存先が、その時から変わった＝黙って上書きしない）"""
        e = self._get(tid)
        return {'ok': True, **self.info(tid), 'changed': bool(e['check'] and self._now(e['path']) != e['sig'])}

    def save(self, tid, data, song=None, overwrite=False):
        """書く（_write_project）→ {name, mapDir}。書く前に、上書きする古い中身を控える（before）。落ちた回から戻した保存先が、その時から変わっていれば
        書かずに changed（overwrite＝画面で「上書きする」を選んだ）。書けなければ SaveError"""
        e = self._get(tid)
        path = e['path']
        with _save_lock:
            if e['check'] and not overwrite and self._now(path) != e['sig']:
                raise SaveError('changed')
            # 上書きする前の古い中身を控える（project_backup.py・どれかの控えと同じなら書かない）。前は同じフォルダの .bak だったが、
            # 譜面のフォルダに置いていると、公式エディタで保存した時に .nlmf と一緒に消えることがあるようだ。控えられなくても保存は続ける（その場で上書きするのは、控えが取れた時だけ）
            kept = False
            try:
                with open(path, 'rb') as f:
                    old = f.read(BACKUP_MAX_BODY + 1)
                if old:
                    BACKUPS.put('before', os.path.basename(path), song, old.removeprefix(b'\xef\xbb\xbf'))
                kept = True
            except Exception:
                pass
            _write_project(path, data, kept)
            now = self._now(path)
            with self._lock:
                e['sig'], e['check'] = now, False
        return {'name': os.path.basename(path), 'mapDir': _in_map_dir(path)}

    def folder_of(self, tid):
        """ファイル選びを開く場所（今の保存先のフォルダ。分からない・無い時は ''）。app.py から"""
        try:
            d = os.path.dirname(self._get(tid)['path'])
        except SaveError:
            return ''
        return d if self.may_touch(d) and os.path.isdir(d) else ''

    def mark_file(self, tid):
        """落ちた回の印に入れる保存先 {path, size, mtime}（最後に開いた・書いた時の物）。分からなければ None"""
        try:
            e = self._get(tid)
        except SaveError:
            return None
        with self._lock:
            sig = e['sig']
        if not sig or len(e['path']) > _PROJ_PATH_MAX:   # 長すぎる場所は入れない（recover が読まない・印は 64KB までしか読まない）
            return None
        return {'path': e['path'], 'size': sig[0], 'mtime': sig[1]}

    def recover(self, raw):
        """落ちた回の印の file → 画面へ返す元のファイルの様子 {state, name[, target, folder, mapDir]}（場所は返さない）か None（形が違う・触ってはいけない場所）。
        印は前の回にここが書いた物だが、ファイル由来として確かめる（形・長さ・種類・may_touch・あるか・大きさと更新時刻）。
        state: ok＝その時のまま（表に入れて id を返す＝戻すとそこへ上書きする。次に書く前にもう一度確かめる）・changed＝大きさか更新時刻が違う・missing＝無い"""
        if not isinstance(raw, dict):
            return None
        p, size, mt = raw.get('path'), raw.get('size'), raw.get('mtime')
        if not (isinstance(p, str) and len(p) <= _PROJ_PATH_MAX and _path_kind(p) and os.path.splitext(p)[1].lower() in PROJECT_EXTS
                and type(size) is int and size >= 0 and type(mt) is int and mt >= 0):
            return None
        if not self.may_touch(p):   # 確かめる前に（UNC は触っただけで接続・認証が起きる）
            return None
        name = os.path.basename(p)
        now = self._now(p)
        if now is None:
            return {'state': 'missing', 'name': name}
        if now != [size, mt]:
            return {'state': 'changed', 'name': name}
        tid = self.add(p, expect=[size, mt])
        return {'state': 'ok', 'target': tid, **self.info(tid)}


PROJECTS = ProjectFiles()


def _ogg_cmd(ffmpeg, src, dst, lead_in_ms, segs, vol, fade):
    """song.egg を作る ffmpeg の命令。segs＝Music の切り貼り表（無ければ None）・vol／fade＝音量補正／曲の終わりのフェードアウトのフィルター（無ければ空）"""
    cmd = [ffmpeg, '-y', '-i', src, '-vn']
    if segs:   # 区間ごとに切り出し（atrim）→書き出し先の位置へずらし（adelay）→重ねる（amix・音量はそのまま）
        parts = ['[0:a]atrim=start=%.6f:end=%.6f,asetpts=PTS-STARTPTS,adelay=%d:all=1[p%d]' % (a, b, round(at * 1000), i)
                 for i, (a, b, at) in enumerate(segs)]
        if len(segs) == 1:
            out = '[p0]'
        else:
            parts.append(''.join('[p%d]' % i for i in range(len(segs)))
                         + 'amix=inputs=%d:normalize=0:dropout_transition=0[out]' % len(segs))
            out = '[out]'
        for f, name in ((vol, '[vol]'), (fade, '[fade]')):   # 並べ終えた後で音量を変え、最後に曲の終わりを下げる
            if f:
                parts.append(out + f + name)
                out = name
        cmd += ['-filter_complex', ';'.join(parts), '-map', out]
    else:
        # 曲頭に無音を追加(ms)＝実際の音声データを前にずらす（Info.dat側の指定に頼らず確実に効かせる）
        af = (['adelay=%d:all=true' % lead_in_ms] if lead_in_ms > 0 else []) + [f for f in (vol, fade) if f]
        if af:
            cmd += ['-af', ','.join(af)]
    return cmd + ['-c:a', 'libvorbis', '-q:a', '5', dst]


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def _access_ok(self, write=False):
        if _hostname(self.headers.get('Host')) not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get('Origin')
        if origin and origin != 'null' and _hostname(urlsplit(origin).netloc) not in ALLOWED_HOSTS:
            return False
        if write and self.headers.get('X-NLM-Request') != '1':
            return False
        if write or not _is_public(self.path):   # 合言葉（SESSION_TOKEN の説明）
            given = (self.headers.get('X-NLM-Token') or '').encode('utf-8', 'replace')
            return hmac.compare_digest(given, SESSION_TOKEN.encode('ascii'))
        return True

    def _deny(self):
        self._drain()   # 拒否する時も本体を読み捨ててから応答する（_drain の説明）
        self.send_error(403, 'Forbidden (NLM local server: this host/origin is not allowed, or the access key is missing.'
                             ' Open the URL shown when the server started.)')

    def translate_path(self, path):
        parts = _url_parts(path)
        # Windowsでは '\' やドライブ名('C:')もパス区切りとして効くため、1要素でもそれを含めば配信しない。
        # （例: /C:%5CWindows%5Cwin.ini がフォルダ外の実ファイルを返していた。元のSimpleHTTPRequestHandlerが
        #   持っていたこの検査を独自実装で落としていた。セキュリティ点検 2026-09-28）
        if any(p == '..' or '\\' in p or ':' in p or os.path.splitdrive(p)[0] for p in parts):
            return os.path.join(BASE_DIR, '__forbidden__')   # 存在しないパス＝404
        # /asset/* は DATA_DIR/asset/ へ。無ければバンドル同梱の見本(ASSET_SEED_DIR)へフォールバック。
        if parts and parts[0] == 'asset':
            sub = os.path.join(ASSET_DIR, *parts[1:]) if len(parts) > 1 else ASSET_DIR
            sub = os.path.normpath(sub)
            if len(parts) > 1 and not os.path.exists(sub):
                seed = os.path.normpath(os.path.join(ASSET_SEED_DIR, *parts[1:]))
                if os.path.exists(seed):
                    return seed
            return sub
        # config/settings.json は書込み先(DATA_DIR)を優先。無ければ「初期値(settings.default.json)」へ
        # フォールバックする＝配布版に個人設定を持ち込まない（新規環境は必ず初期状態で始まる）。
        # （個人設定 settings.json はバンドルしない。dev では DATA_DIR に実ファイルがあるので live が使われる）
        if len(parts) == 2 and parts[0] == 'config' and parts[1] == 'settings.json':
            live = os.path.join(CONFIG_DIR, 'settings.json')
            if os.path.exists(live):
                return live
            return os.path.join(BASE_DIR, 'config', 'settings.default.json')
        # /lang/* は exe隣(DATA_DIR/lang)を優先し、無ければ同梱(BASE_DIR/lang)へフォールバック。
        if parts and parts[0] == 'lang':
            sub = os.path.normpath(os.path.join(LANG_DIR, *parts[1:])) if len(parts) > 1 else LANG_DIR
            if len(parts) > 1 and not os.path.exists(sub):
                seed = os.path.normpath(os.path.join(LANG_SEED_DIR, *parts[1:]))
                if os.path.exists(seed):
                    return seed
            return sub
        return os.path.join(self.directory, *parts) if parts else self.directory

    def do_HEAD(self):
        if not self._access_ok():
            return self._deny()
        return super().do_HEAD()

    def do_GET(self):
        if not self._access_ok():
            return self._deny()
        # ダブルクリックで開くファイルの取得（起動時にフロントが読み、そのプロジェクトを開く）。保存先（PROJECTS）の id を返す＝保存は /__project/save へ id で（場所は返さない）
        if self.path.split('?', 1)[0] == '/__openarg':
            ok = bool(OPEN_FILE) and os.path.isfile(OPEN_FILE)
            obj = {'ok': ok}
            if ok:
                obj['name'] = os.path.basename(OPEN_FILE)
                try:
                    tid = PROJECTS.add(OPEN_FILE)
                    obj['text'] = PROJECTS.read(tid)
                    obj.update(target=tid, **PROJECTS.info(tid))
                except (OSError, ValueError) as e:   # 種類で返す（JS が訳す）: broken＝文字として読めない・read-failed
                    obj.update(ok=False, error='read-failed' if isinstance(e, OSError) else 'broken')
            return self._reply(200, obj)
        lp = unquote(self.path.split('?', 1)[0])
        if lp.startswith('/__lang/'):   # 言語パック（今の言語の辞書）。詳細は _lang
            return self._lang()
        # /lang/<記号>.json はその言語だけの訳（利用者のパックが同梱に勝つ・キー単位・langpack.py の file_dict。審査の指摘の英語の書き出しが読む）
        m = re.fullmatch(r'/lang/([A-Za-z0-9_-]+\.json)', lp)
        if m:
            merged = LANGS.file_dict(m.group(1))
            if merged is not None:
                return self._reply(200, merged)
        if lp == '/config/settings.json':   # 保存（__settings/save）と同じ鍵の中で読む＝保存の途中を返さない
            with _settings_lock:
                return super().do_GET()
        return super().do_GET()

    def list_directory(self, path):
        # フォルダ一覧はアセット(asset/)だけ（画面の一覧は 2026-12-17 から /__asset/list）。それ以外（アプリ本体のフォルダ等）は見せない
        p = os.path.normcase(os.path.abspath(path))
        for root in (ASSET_DIR, ASSET_SEED_DIR):
            r = os.path.normcase(os.path.abspath(root))
            if p == r or p.startswith(r + os.sep):
                return super().list_directory(path)
        self.send_error(404, 'File not found')
        return None

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

    def log_message(self, *a):   # 静かに
        pass

    _DRAIN_MAX = 16 * 1024 * 1024   # 使わない本体を読み捨てる上限（これより大きい本体は読まない＝接続がリセットされても構わない不正な要求）

    def _content_length(self):
        if self.command != 'POST':
            return 0
        try:
            return max(0, int(self.headers.get('Content-Length', 0) or 0))
        except ValueError:
            return 0   # 数値でない Content-Length は本体なしとして扱う（例外にすると応答が返らない）

    def _raw_body(self):
        # POSTの本体は1回だけ読む（_body も同じものを使う）
        if getattr(self, '_raw', None) is None:
            n = self._content_length()
            self._raw = self.rfile.read(n) if n > 0 else b''
        return self._raw

    def _drain(self):
        # 応答する前に、まだ読んでいない本体を読み捨てる（_reply・_deny から呼ぶ）。読まずに応答して閉じると、Windows では残った
        # データのせいで接続がリセットされ、応答が届かずに通信エラーになることがある（本体が大きいほど起きやすい。小さい本体でも
        # まれに起き、全テストで __update/status がたまに ConnectionAbortedError になっていた）。拒否する要求（他サイトから送られた物）
        # に大きなメモリを使わせないよう、保存せずに少しずつ読み、上限を超える本体・届かない本体は諦める
        if getattr(self, '_raw', None) is not None:
            return
        n, self._raw = self._content_length(), b''
        if not 0 < n <= self._DRAIN_MAX:
            return
        try:
            self.connection.settimeout(2)
            while n > 0:
                d = self.rfile.read(min(n, 65536))
                if not d:
                    break
                n -= len(d)
        except OSError:
            pass

    def _body(self):
        return json.loads(self._raw_body() or b'{}')

    def _reply(self, code, obj):
        self._drain()
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _convert_to_ogg(self):
        # 本体（音源）はエラーを返す時も先に読み切る（_drain の説明。数MBの音源を送るため特に起きやすかった）
        raw = self._raw_body()
        ffmpeg = shutil.which('ffmpeg')
        if not ffmpeg:
            return self._reply(200, {'ok': False, 'error': 'ffmpeg-not-found'})
        qs = parse_qs(urlsplit(self.path).query)
        ext = re.sub(r'[^a-z0-9]', '', (qs.get('ext', ['bin'])[0] or 'bin').lower()) or 'bin'
        try:
            lead_in_ms = max(0, int(float(qs.get('leadInMs', ['0'])[0] or '0')))
        except (TypeError, ValueError):
            lead_in_ms = 0
        # segs: Musicの配置（分割・トリム）の切り貼り表 [[元の音源の開始秒, 終了秒, 書き出し先の開始秒], …]（editor-app.js の eggPieces）
        segs = None
        if 'segs' in qs:
            try:
                v = json.loads(qs['segs'][0])
                if not isinstance(v, list) or not (0 < len(v) <= 1000):
                    raise ValueError
                segs = []
                for it in v:
                    a, b, at = (float(x) for x in it)
                    if not all(math.isfinite(x) and 0 <= x < 86400 for x in (a, b, at)) or b <= a:
                        raise ValueError
                    segs.append((a, b, at))
            except (TypeError, ValueError):
                return self._reply(200, {'ok': False, 'error': 'bad-segs'})
        # gainDb: 曲の音量補正（dB・editor-app.js の setSongGainDb。画面の範囲は ±20）。0 なら何もしない
        gain_db = 0.0
        if 'gainDb' in qs:
            try:
                gain_db = float(qs['gainDb'][0])
                if not (math.isfinite(gain_db) and -40 <= gain_db <= 40):
                    raise ValueError
            except (TypeError, ValueError):
                return self._reply(200, {'ok': False, 'error': 'bad-gain'})
        vol = 'volume=%.2fdB' % gain_db if abs(gain_db) >= 0.005 else ''
        # fadeAt・fadeOut: 曲の終わりのフェードアウト（下げ始める秒＝書き出す曲の秒・長さの秒。editor-app.js の songFade・画面の範囲は 5 秒まで）。
        # 2 つそろっていなければ・数でない・範囲の外なら断る。終わりの位置は画面が決める（こちらで長さを測らない＝mp3 の読み方の違いで終わりがずれない）
        fade = ''
        if 'fadeAt' in qs or 'fadeOut' in qs:
            try:
                f_at, f_len = float(qs['fadeAt'][0]), float(qs['fadeOut'][0])
                if not (math.isfinite(f_at) and math.isfinite(f_len) and 0 <= f_at < 86400 and 0 < f_len <= 30):
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                return self._reply(200, {'ok': False, 'error': 'bad-fade'})
            fade = 'afade=t=out:st=%.3f:d=%.3f:curve=tri' % (f_at, f_len)
        try:
            with tempfile.TemporaryDirectory() as td:
                src = os.path.join(td, 'in.' + ext)
                dst = os.path.join(td, 'out.ogg')
                with open(src, 'wb') as f:
                    f.write(raw)
                cmd = _ogg_cmd(ffmpeg, src, dst, lead_in_ms, segs, vol, fade)
                # creationflags=CREATE_NO_WINDOW: 親(exe)にコンソールが無くてもffmpeg単体がコンソール窓を
                # 一瞬出してしまう(Windowsの既定動作)のを防ぐ
                r = subprocess.run(cmd, capture_output=True, timeout=300,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                if r.returncode != 0 or not os.path.isfile(dst):
                    err = (r.stderr or b'').decode('utf-8', 'ignore')[-800:]
                    return self._reply(200, {'ok': False, 'error': 'ffmpeg-failed: ' + err})
                with open(dst, 'rb') as f:
                    ogg = f.read()
        except Exception as e:
            return self._reply(200, {'ok': False, 'error': str(e)})
        self.send_response(200)
        self.send_header('Content-Type', 'audio/ogg')
        self.send_header('Content-Length', str(len(ogg)))
        self.end_headers()
        self.wfile.write(ogg)

    def _rating(self):
        # 取得先URL・置き場所は rating_plugin.py に固定。JSから受け取るのは「使う版」と譜面の中身だけ
        rp = RatingPlugin(DATA_DIR)
        act = self.path[len('/__rating/'):]
        try:
            if act == 'status':
                return self._reply(200, rp.status())
            if act == 'check':
                return self._reply(200, rp.check())
            if act == 'install':
                return self._reply(200, rp.install())
            if act == 'use':
                return self._reply(200, rp.use(self._body().get('version')))
            if act == 'measure':
                return self._reply(200, rp.measure(self._body()))
            if act == 'openNotes':   # 更新のお知らせの「詳しく見る」（その版のリリースのページ。版の形は rating_plugin が確かめる）
                b = self._body()
                return self._reply(200, rp.open_notes(b.get('version') if isinstance(b, dict) else None))
        except PluginError as e:
            return self._reply(200, {'ok': False, 'error': e.code, 'detail': e.detail})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _automodder(self):
        # AutoModder の判定のプラグイン（automodder_plugin.py）。取得先URL・置き場所は automodder_plugin.py に固定。
        # JSから受け取るのは「使う版」と譜面の中身（Info.dat・各難易度の .dat の文字列と曲の長さ）だけ
        ap = AutoModderPlugin(DATA_DIR)
        act = self.path[len('/__automodder/'):]
        try:
            if act == 'status':
                return self._reply(200, ap.status())
            if act == 'check':
                return self._reply(200, ap.check())
            if act == 'install':
                return self._reply(200, ap.install())
            if act == 'use':
                b = self._body()
                return self._reply(200, ap.use(b.get('version') if isinstance(b, dict) else None))
            if act == 'run':
                try:
                    b = self._body()
                except ValueError:
                    raise AutoModderError('badInput')
                return self._reply(200, ap.run(b))
            if act == 'openNotes':   # 更新のお知らせの「詳しく見る」（その版のリリースのページ。版の形は automodder_plugin が確かめる）
                b = self._body()
                return self._reply(200, ap.open_notes(b.get('version') if isinstance(b, dict) else None))
        except AutoModderError as e:
            return self._reply(200, {'ok': False, 'error': e.code, 'detail': e.detail})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _update(self):
        # 取得先URL・差し替える物は app_update.py に固定。JSから受け取るのは言語（と更新内容を開く版番号）だけ
        act = self.path[len('/__update/'):]
        try:
            if act == 'status':
                return self._reply(200, {**UPDATER.status(), 'firstRun': FIRST_RUN})
            if act == 'check':
                return self._reply(200, UPDATER.check())
            if act == 'download':
                return self._reply(200, UPDATER.start_download())
            if act == 'progress':
                return self._reply(200, UPDATER.progress())
            if act == 'cancel':
                return self._reply(200, UPDATER.cancel())
            if act == 'apply':
                return self._reply(200, UPDATER.apply(self._body().get('lang')))
            if act == 'openNotes':
                b = self._body()
                return self._reply(200, UPDATER.open_notes(b.get('lang'), b.get('version')))
            if act == 'openReleases':
                return self._reply(200, UPDATER.open_releases())
        except UpdateError as e:
            return self._reply(200, {'ok': False, 'error': e.code, 'detail': e.detail})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _help(self):
        # ヘルプ: 決まったページをブラウザで・決まった文書をメモ帳で開く（名前は HELP_DOCS・HELP_FILES。それ以外は bad-request）
        act = self.path[len('/__help/'):]
        try:
            b = self._body()
        except ValueError:
            b = None
        b = b if isinstance(b, dict) else {}
        lang = 'ja' if b.get('lang') in (None, '', 'ja') else 'en'   # ページは日本語と英語だけ（ほかの言語の画面は英語のページ）
        if act == 'open':
            doc = HELP_DOCS.get(b.get('doc')) if isinstance(b.get('doc'), str) else None
            if not doc:
                return self._reply(200, {'ok': False, 'error': 'bad-request'})
            if not _NO_OPEN:
                _help_open_url(doc[lang])
            return self._reply(200, {'ok': True, 'opened': doc[lang]})
        if act == 'openFile':
            name = HELP_FILES.get(b.get('name')) if isinstance(b.get('name'), str) else None
            if not name:
                return self._reply(200, {'ok': False, 'error': 'bad-request'})
            path = next((p for p in (os.path.join(DATA_DIR, name), os.path.join(BASE_DIR, name)) if os.path.isfile(p)), None)
            if not path:
                return self._reply(200, {'ok': False, 'error': 'missing'})
            if not _NO_OPEN:
                _help_open_file(path)
            return self._reply(200, {'ok': True, 'opened': name})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _lang(self):
        # 言語パック（langpack.py）。JS から受け取るのは設定の言語の記号・入れるパックのファイル名と中身・ひな形の言語の記号だけ
        # （場所は受け取らない＝書くファイルの名前は記号から作る）。エラーは種類で返す（JS が訳す）
        act = self.path.split('?', 1)[0][len('/__lang/'):]
        qs = parse_qs(urlsplit(self.path).query)
        q1 = lambda k: (qs.get(k) or [''])[0]
        try:
            if self.command == 'GET':
                if act == 'dict':   # 今の言語の辞書と一覧（?lang=<設定の bsnm_lang>・無い＝自動）
                    return self._reply(200, LANGS.dict_reply(q1('lang')))
                return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})
            if act == 'install':   # 本体＝パックのファイルの中身・?name=<選んだファイルの名前>（記号＝名前の .json の前）
                n = self._content_length()
                if n > LANG_MAX_FILE:
                    self._discard(n)
                    raise LangError('too-big')
                res = LANGS.install(q1('name'), self._raw_body())
                res['status'] = LANGS.status(q1('lang'))
                return self._reply(200, res)
            if self._content_length() > 64 * 1024:
                self._discard(self._content_length())
                return self._reply(200, {'ok': False, 'error': 'bad-request'})
            try:
                b = self._body()
            except ValueError:
                b = None
            b = b if isinstance(b, dict) else {}
            if act == 'status':
                return self._reply(200, LANGS.status(b.get('lang')))
            if act == 'template':
                return self._reply(200, LANGS.template(b.get('code')))
            if act == 'open':   # パックのフォルダをエクスプローラーで開く（NLM_NO_OPEN=1 は開かない＝テスト・開く物は応答の opened）
                d = LANGS.open_dir()
                if not _NO_OPEN:
                    _open_folder(d)
                return self._reply(200, {'ok': True, 'opened': d})
        except LangError as e:
            return self._reply(200, {'ok': False, 'error': e.code})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _project(self):
        # サーバーが書く保存先（PROJECTS）。JS から受け取るのは保存先の id（サーバーが付けた物）・中身・曲名・「上書きする」を選んだかだけ（場所は受け取らない）。
        # エラーは種類で返す（JS が訳す。SaveError の種類＋changed・not-found）。本文の形が違う物は 400
        act = self.path.split('?', 1)[0][len('/__project/'):]
        try:
            b = self._body()
        except ValueError:
            b = None
        if not isinstance(b, dict):
            return self._reply(400, {'ok': False, 'error': 'bad-request'})
        try:
            if act == 'save':   # 書く {target, text, song, overwrite} → {ok, name, mapDir}
                data = _project_bytes(b)
                return self._reply(200, {'ok': True, **PROJECTS.save(b.get('target'), data, b.get('song'), b.get('overwrite') is True)})
            if act == 'read':   # 開く（exe の「開く…」で選んだ物）{target} → {ok, text, name, folder, mapDir}
                info = PROJECTS.info(b.get('target'))
                try:
                    return self._reply(200, {'ok': True, 'text': PROJECTS.read(b.get('target')), **info})
                except (OSError, ValueError) as e:   # /__openarg と同じ種類: read-failed・broken（文字として読めない）
                    return self._reply(200, {'ok': False, 'error': 'read-failed' if isinstance(e, OSError) else 'broken', 'name': info['name']})
            if act == 'place':   # 保存の前・書き出しの後 {target} → {ok, name, folder, mapDir, changed}
                return self._reply(200, PROJECTS.place(b.get('target')))
        except SaveError as e:
            return self._reply(400 if e.code == 'bad-request' else 200, {'ok': False, 'error': e.code})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _backup(self):
        # プロジェクトの控え（project_backup.py）。JS から受け取るのは控えの id（サーバーが付けた物）・種類・プロジェクトの名前・曲名・中身・
        # 保存先の id（PROJECTS・落ちた回の印に場所を入れる）だけ（場所は受け取らない）。エラーは種類で返す（JS が訳す）
        act = self.path.split('?', 1)[0][len('/__backup/'):]
        n = self._content_length()
        try:
            if act == 'put':   # 本体＝.nlmf の文字（UTF-8）。?m=<JSON {kind,name,song,target}>（target＝今の保存先の id・自動の控えの時だけ使う）
                if n > BACKUP_MAX_BODY:
                    self._discard(n)
                    raise BackupError('too-large')
                data = self._raw_body()
                try:
                    m = json.loads((parse_qs(urlsplit(self.path).query).get('m') or [''])[0])
                except ValueError:
                    m = None
                if not isinstance(m, dict):
                    raise BackupError('bad-request')
                file = PROJECTS.mark_file(m.get('target')) if m.get('kind') == 'auto' else None   # 落ちた回の印に入れる元のファイル（戻した時にそこへ上書きできるように）
                return self._reply(200, BACKUPS.put(m.get('kind'), m.get('name'), m.get('song'), data, file=file))
            if n > 64 * 1024:
                self._discard(n)
                raise BackupError('too-large')
            try:
                b = self._body()
            except ValueError:
                b = None
            b = b if isinstance(b, dict) else {}
            if act == 'list':
                return self._reply(200, BACKUPS.list())
            if act == 'status':
                return self._reply(200, BACKUPS.status())
            if act == 'read':   # 控えの中身（.nlmf のバイト列）
                return self._reply_bytes(BACKUPS.read(b.get('id')), 'application/octet-stream')
            if act == 'open':   # 控えのフォルダをエクスプローラーで開く（NLM_NO_OPEN=1 は開かない＝テスト・開く物は応答の opened）
                d = BACKUPS.open_dir()
                if not _NO_OPEN:
                    _open_folder(d)
                return self._reply(200, {'ok': True, 'opened': d})
            if act == 'pending':   # 起動の時: 前の回が未保存のまま落ちていたら、聞く内容（元のファイルの様子は PROJECTS.recover が確かめる・場所は返さない）
                return self._reply(200, BACKUPS.pending(check_file=PROJECTS.recover))
            if act == 'answer':   # 聞いた回の事は二度と聞かない
                return self._reply(200, BACKUPS.answer())
            if act == 'mark':   # 控えから開いた＝その控えをこの回の印に（target＝戻した後の保存先の id・無ければ保存先なし）
                return self._reply(200, BACKUPS.mark(b.get('id'), file=PROJECTS.mark_file(b.get('target'))))
            if act == 'clear':   # 未保存の編集が無くなった
                return self._reply(200, BACKUPS.clear())
        except BackupError as e:
            return self._reply(200, {'ok': False, 'error': e.code})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _reply_bytes(self, data, ctype):
        self._drain()
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('X-NLM-File', '1')   # ファイルの中身（失敗の {ok:false} と見分ける。.dat も application/json のため）
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    _AUDIO_CT = {'flac': 'audio/flac', 'wav': 'audio/wav'}

    def _reply_file(self, path):
        """ファイルの中身をそのまま返す（大きい＝1 パートで数十MB をメモリに読まずに少しずつ送る・打点モードのパートの音）。
        先に開く（開けなければ no-stems の JSON）。本体（JSON）は _body で読み済み＝応答の前に _drain（_drain の説明）"""
        self._drain()
        try:
            f = open(path, 'rb')
        except OSError:
            return self._reply(200, {'ok': False, 'error': 'no-stems'})
        with f:
            size = os.fstat(f.fileno()).st_size
            self.send_response(200)
            self.send_header('Content-Type', self._AUDIO_CT.get(path.rsplit('.', 1)[-1].lower(), 'application/octet-stream'))
            self.send_header('X-NLM-File', '1')   # ファイルの中身（失敗の {ok:false} と見分ける）
            self.send_header('Content-Length', str(size))
            self.end_headers()
            left = size
            try:
                while left > 0:
                    d = f.read(min(left, 1 << 20))
                    if not d:
                        break
                    self.wfile.write(d)
                    left -= len(d)
            except OSError:   # 画面が読むのをやめた（別の曲へ移った等）
                pass

    @staticmethod
    def _lib_net(m, use_dump):
        """1曲の「ネットの情報」（取り決めの Extra の net）。版が一致する（ハッシュで当たった）物を優先し、全曲データ＞BeatSaver の記録の順。
        どちらにも無ければ {'src':'none'}（画面に🔍を出す）。BeatSaver にも無かった曲は bsMissAt 付き"""
        h, k = m.get('hash'), m.get('key')
        dump = SONG_DETAILS.lookup(hash=h, key=k) if use_dump else None
        bs = BEATSAVER.cached(h) if h else None
        cands = [x for x in (dump, bs) if isinstance(x, dict) and x.get('src') in ('dump', 'beatsaver')]
        for x in cands:
            if x.get('match') == 'hash':
                return x
        if cands:
            return cands[0]
        if isinstance(bs, dict) and bs.get('bsMissAt'):
            return {'src': 'none', 'bsMissAt': bs['bsMissAt']}
        return {'src': 'none'}

    def _lib(self):
        # MEDIA ライブラリ（media_library.py・song_details.py・beatsaver_api.py）。JS から受け取るのは記録の id・相対パス・ファイル名・
        # 同時に計算する数・全曲データを使うか、だけ。フォルダを増やす口は無い（exe 版のダイアログ＝app.py の Api.lib_pick_folder だけ）
        act = self.path[len('/__lib/'):]
        b = self._body()
        b = b if isinstance(b, dict) else {}
        sv = lambda k: b.get(k) if isinstance(b.get(k), str) else ''
        lid, rel = sv('id'), sv('rel')
        use_dump = b.get('net') is not False
        try:
            if act == 'list':
                return self._reply(200, {'ok': True, 'libs': LIBRARY.list(), 'details': SONG_DETAILS.status(),
                                         'playdata': LIBRARY.playdata_status()})
            if act == 'scan':
                return self._reply(200, LIBRARY.scan(lid, b.get('from') or 0))
            if act == 'rescan':
                return self._reply(200, LIBRARY.rescan(lid))
            if act == 'remove':
                return self._reply(200, LIBRARY.remove(lid))
            if act == 'open':
                return self._reply(200, LIBRARY.open_folder(lid, rel))
            if act == 'file':
                data, ctype = LIBRARY.read_file(lid, rel, sv('name'))
                return self._reply_bytes(data, ctype)
            if act == 'extra':
                maps = LIBRARY.scan(lid, 0)['maps']
                plays = LIBRARY.play_all(lid)
                cur = RatingPlugin(DATA_DIR).current()
                ver = cur['version'] if cur else None
                out = {}
                for m in maps:
                    e = {'net': self._lib_net(m, use_dump)}
                    if m['rel'] in plays:
                        e['play'] = plays[m['rel']]
                    est = RATING_CACHE.get(m.get('hash'), ver) if ver else None
                    if est:
                        e['est'] = {'version': ver, 'diffs': est}
                    out[m['rel']] = e
                return self._reply(200, {'ok': True, 'extra': out})
            if act == 'details':   # 全曲データ。update は JS が環境設定 ON の時だけ呼ぶ（1日1回の決まりは song_details.py が守る）
                return self._reply(200, SONG_DETAILS.update() if sv('act') == 'update' else SONG_DETAILS.status())
            if act == 'beatsaver':   # 利用者が🔍を押して確認した1曲だけ（確認は JS が取る）
                m = LIBRARY.get_map(lid, rel)
                if not m or not m.get('hash'):
                    return self._reply(200, {'ok': False, 'error': 'not-found'})
                r = BEATSAVER.lookup(m['hash'])
                if 'error' in r:
                    return self._reply(200, {'ok': False, **r})
                return self._reply(200, {'ok': True, 'net': self._lib_net(m, use_dump)})
            if act == 'rate':   # NLM推定の★（nlm-rating）。同時に動かす数は rating_plugin が 1〜CPU数に丸める
                m = LIBRARY.get_map(lid, rel)
                if not m or not m.get('hash'):
                    return self._reply(200, {'ok': False, 'error': 'not-found'})
                rp = RatingPlugin(DATA_DIR)
                cur = rp.current()
                if not cur:
                    return self._reply(200, {'ok': False, 'error': 'notInstalled'})
                hit = RATING_CACHE.get(m['hash'], cur['version'])
                if hit is None:
                    try:
                        par = int(b.get('parallel') or 1)
                    except (TypeError, ValueError):
                        par = 1
                    res = rp.measure({'files': LIBRARY.rating_input(lid, rel), 'modifiers': ['none']}, par)
                    hit = RatingCache.from_plugin(res.get('results'))
                    RATING_CACHE.put(m['hash'], cur['version'], hit)
                return self._reply(200, {'ok': True, 'est': {'version': cur['version'], 'diffs': hit}})
            if act == 'playdata':
                return self._reply(200, LIBRARY.reset_playdata() if sv('act') == 'reset' else LIBRARY.playdata_status())
        except LibError as e:
            return self._reply(200, {'ok': False, 'error': e.code})
        except PluginError as e:
            return self._reply(200, {'ok': False, 'error': e.code, 'detail': e.detail})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _replay(self):
        # REPLAY の窓（replays.py）。JS から受け取るのは曲名・マッパー名・一覧の id・開く位置と、書き出しの控え（Info.dat・難易度の .dat・
        # カバー・song.egg のバイト列とファイル名だけ）。リプレイのフォルダの場所は受け取らない。エラーは種類で返す（JS が訳す）
        act = self.path.split('?', 1)[0][len('/__replay/'):]
        n = self._content_length()
        qs = parse_qs(urlsplit(self.path).query)
        q1 = lambda k: (qs.get(k) or [''])[0]
        try:
            if act == 'keepEgg':   # 本体＝song.egg。?hash=<控えの hash>&sha1=<中身の SHA-1>
                if n > REPLAY_EGG_MAX:
                    self._discard(n)
                    raise ReplayError('too-large')
                self._raw = b''   # 本体は keep_egg が最後まで読む（_reply の _drain に読ませない）
                return self._reply(200, REPLAYS.keep_egg(q1('hash'), q1('sha1'), self.rfile, n))
            if act == 'keep':   # 本体＝ファイルを m の順に繋げた物。?m=<JSON {files:[{name,size}]}>
                if n > REPLAY_KEEP_MAX:
                    self._discard(n)
                    raise ReplayError('too-large')
                return self._reply(200, REPLAYS.keep(q1('m'), self._raw_body()))
            if n > 1024 * 1024:
                self._discard(n)
                raise ReplayError('too-large')
            try:
                b = self._body()
            except ValueError:
                raise ReplayError('bad-request')
            if not isinstance(b, dict):
                raise ReplayError('bad-request')
            if act == 'status':
                return self._reply(200, REPLAYS.status())
            if act == 'resetFolder':
                return self._reply(200, REPLAYS.reset_folder())
            if act == 'list':
                return self._reply(200, REPLAYS.list(b.get('song')))
            if act == 'open':   # viewer（別のオリジンの BL のリプレイアプリ）は最初の open で待ち始める
                return self._reply(200, REPLAYS.open(b.get('id'), b.get('t'), self.server.server_address[1]))
            if act == 'events':
                return self._reply(200, REPLAYS.events(b.get('id')))
        except ReplayError as e:
            return self._reply(200, {'ok': False, 'error': e.code})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    _JSON_MAX = 16 * 1024 * 1024   # 解析の JSON の本体の上限（目盛り at は1曲で数百KB）

    def _discard(self, n, cap=4 * 1024 ** 3):
        """使わない本体を読み捨てる（合言葉を確かめた後の要求だけ。大きすぎる音源を断る時も応答が届くように。_drain の説明）"""
        self._raw = b''
        if not 0 < n <= cap:
            return
        try:
            while n > 0:
                d = self.rfile.read(min(n, 1 << 20))
                if not d:
                    break
                n -= len(d)
        except OSError:
            pass

    def _analysis(self):
        # 曲の解析（song_analysis/service.py）。JS から受け取るのは音源のバイト列と拡張子・音源の id・目盛り・仕事の id・打点の形（.nlmf の物）・
        # パートの名前（決まった 4 つ）だけ。
        # 音源は中身のハッシュの名前で一時フォルダに置く（パスは受け取らない・返さない）。エラーは種類で返す（JS が訳す）
        act = self.path.split('?', 1)[0][len('/__analysis/'):]
        n = self._content_length()
        try:
            if act == 'upload':   # 本体＝音源のバイト列・?ext=mp3 等 → {audioId}
                if n > ANALYSIS_MAX_UPLOAD:
                    self._discard(n)
                    raise AnalysisError('too-large')
                ext = parse_qs(urlsplit(self.path).query).get('ext', [''])[0]
                self._raw = b''   # 本体は store が最後まで読む（_reply の _drain に読ませない）
                return self._reply(200, {'ok': True, 'audioId': ANALYSIS.store(self.rfile.read, n, ext)})
            if n > self._JSON_MAX:
                self._discard(n)
                raise AnalysisError('too-large')
            try:
                b = self._body()
            except ValueError:
                raise AnalysisError('bad-request')
            if not isinstance(b, dict):
                raise AnalysisError('bad-request')
            if act == 'tempo':
                return self._reply(200, {'ok': True, 'job': ANALYSIS.start_tempo(b.get('audioId'))})
            if act == 'structure':
                return self._reply(200, {'ok': True, 'job': ANALYSIS.start_structure(b.get('audioId'), b.get('grid'))})
            if act == 'onsets':   # 打点（分ける→拾う→目盛りへ寄せる）。分ける部品が無ければ no-separator。docs/開発メモ/打点.md
                return self._reply(200, {'ok': True, 'job': ANALYSIS.start_onsets(b.get('audioId'), b.get('grid'))})
            if act == 'onsetSnap':   # 打点の形（.nlmf の物）を目盛りへ寄せ直す（すぐ答える・分けた音は要らない）
                return self._reply(200, {'ok': True, 'snap': ANALYSIS.snap_onsets(b.get('onsets'), b.get('grid'))})
            # パートの音を聞く（打点モードの溝の 🎧・js/onsets/stem-play.js）。受け取るのは音源の id とパートの名前（vocals・drums・bass・other）だけ＝場所は控えから決める
            if act == 'stems':   # 分けた音のあるなしと大きさ {parts: {名前: バイト}}（無ければ {}）
                return self._reply(200, {'ok': True, 'parts': ANALYSIS.stem_parts(b.get('audioId'))})
            if act == 'stem':    # 1 パートの分けた音のバイト（FLAC か WAV のまま・画面の decodeAudioData で読む）
                return self._reply_file(ANALYSIS.stem_file(b.get('audioId'), b.get('part')))
            if act == 'stemWave':   # 分けた音の波形の材料（打点モードのラインの後ろ・js/onsets/stem-wave.js）{ver, hop, n, parts: {名前: base64}}（無ければ parts が {}）
                return self._reply(200, {'ok': True, **ANALYSIS.stem_wave(b.get('audioId'))})
            if act == 'separate':   # 曲をパートに分けるだけの仕事（分けた音の控えが消えていた時。打点は拾い直さない・音源は先に upload）
                return self._reply(200, {'ok': True, 'job': ANALYSIS.start_separate(b.get('audioId'))})
            if act == 'status':
                return self._reply(200, ANALYSIS.status(b.get('job')))
            if act == 'cancel':
                return self._reply(200, ANALYSIS.cancel(b.get('job')))
        except AnalysisError as e:
            return self._reply(200, {'ok': False, 'error': e.code})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def _separator(self):
        # 打点の分ける部品の入れ口（song_analysis/sep_pack.py）。JS から受け取るのは種類（variant＝auto・cpu・gpu）だけ。エラーは種類で返す（JS が訳す）
        act = self.path.split('?', 1)[0][len('/__separator/'):]
        n = self._content_length()
        try:
            if n > self._JSON_MAX:
                self._discard(n)
                raise sep_pack.SepError('bad-request')
            try:
                b = self._body()
            except ValueError:
                raise sep_pack.SepError('bad-request')
            if not isinstance(b, dict):
                raise sep_pack.SepError('bad-request')
            if act == 'status':   # 入っているか・版・種類・大きさ・GPU の見分け・入れている途中の進み具合
                return self._reply(200, SEPARATOR.status())
            if act == 'install':   # {variant} → 入れる仕事を始める（すぐ返る・進み具合は status の job）
                return self._reply(200, SEPARATOR.install(b.get('variant', 'auto')))
            if act == 'cancel':   # 入れている途中なら止める（次は続きから）
                return self._reply(200, SEPARATOR.cancel())
            if act == 'remove':   # パックを消す
                return self._reply(200, SEPARATOR.remove())
        except sep_pack.SepError as e:
            return self._reply(200, {'ok': False, 'error': e.code})
        return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})

    def do_POST(self):
        self._raw = None   # 本体の読み込みは要求ごと（_raw_body）
        if not self._access_ok(write=True):
            return self._deny()
        try:
            if self.path.split('?', 1)[0].startswith('/__analysis/'):   # 曲の解析（テンポ・構成）。詳細は _analysis
                return self._analysis()
            if self.path.split('?', 1)[0].startswith('/__separator/'):   # 打点の分ける部品の入れ口。詳細は _separator
                return self._separator()
            if self.path == '/__settings/save':   # 環境設定(bsnm_*)を config/settings.json へ保存
                b = self._body()
                os.makedirs(CONFIG_DIR, exist_ok=True)
                with _settings_lock:
                    _write_text_atomic(SETTINGS_FILE, json.dumps(b.get('data', {}), ensure_ascii=False, indent=1))
                return self._reply(200, {'ok': True})
            if self.path.startswith('/__project/'):   # サーバーが書く保存先（ダブルクリック・exe のファイル選び・落ちた後の復活）。詳細は _project
                return self._project()
            if self.path.split('?', 1)[0] == '/__convert/toOgg':   # 書き出し時: OGG以外の音源をsong.egg用にOGG Vorbisへ変換（ffmpeg利用・無ければエラー返却）
                return self._convert_to_ogg()
            if self.path.startswith('/__update/'):   # 本体の自動更新。詳細は app_update.py
                return self._update()
            if self.path.startswith('/__rating/'):   # 難易度を測る（BeatLeaderの星の近似）プラグイン。詳細は rating_plugin.py
                return self._rating()
            if self.path.startswith('/__automodder/'):   # AutoModder の判定（譜面チェックの3つ目のタブ）のプラグイン。詳細は automodder_plugin.py
                return self._automodder()
            if self.path.startswith('/__lib/'):   # MEDIA ライブラリ。詳細は _lib
                return self._lib()
            if self.path.startswith('/__help/'):   # ヘルプのページ・ライセンスの文書を開く。詳細は _help
                return self._help()
            if self.path.startswith('/__replay/'):   # REPLAY の窓（BeatLeader のリプレイ）。詳細は _replay
                return self._replay()
            if self.path.startswith('/__lang/'):   # 言語パック（一覧・インストール・ひな形・フォルダを開く）。詳細は _lang
                return self._lang()
            if self.path.startswith('/__backup/'):   # プロジェクトの控え。詳細は _backup
                return self._backup()
            os.makedirs(ASSET_DIR, exist_ok=True)
            if self.path == '/__asset/list':   # MEDIA の一覧（中身は画面が /asset/<場所> で読む）
                return self._reply(200, {'ok': True, 'files': _asset_list()})
            if self.path == '/__asset/open':   # フォルダをエクスプローラーで開く。name（一覧のアセット）があればその物のあるフォルダ・無ければ asset/（NLM_NO_OPEN=1 は開かない＝テスト・開く物は応答の opened）
                b = self._body()
                d = ASSET_DIR
                if isinstance(b, dict) and b.get('name') is not None:
                    p = _asset_file(b['name'])
                    if not p or not os.path.isfile(p):
                        return self._reply(200, {'ok': False, 'error': 'notFound'})
                    d = os.path.dirname(p)
                if not _NO_OPEN:
                    _open_folder(d)
                return self._reply(200, {'ok': True, 'opened': d})
            if self.path == '/__asset/save':
                b = self._body()
                base, data = _safe(b.get('name', 'clip')), b.get('data', {})
                with _asset_lock:
                    # 同名が既存なら連番付与＝既存クリップを黙って上書きしない（監査 2026-07-14）。中の名前（MEDIA に出る名前）にも同じ番号を付ける
                    name, i = base + '.nlmclip', 1
                    while os.path.exists(os.path.join(ASSET_DIR, name)):
                        i += 1
                        name = '%s (%d).nlmclip' % (base, i)
                    if i > 1 and isinstance(data, dict):
                        data['name'] = '%s (%d)' % (data.get('name') or base, i)
                    _write_text_atomic(os.path.join(ASSET_DIR, name), json.dumps(data, ensure_ascii=False))
                return self._reply(200, {'ok': True, 'name': name, 'label': data.get('name') if isinstance(data, dict) else None})
            if self.path == '/__asset/rename':
                b = self._body()
                sp = _asset_file(b.get('from', ''))
                newlabel = str(b.get('to', '')).strip()
                dst = _safe(newlabel) + '.nlmclip'
                with _asset_lock:
                    if not sp or not os.path.isfile(sp):
                        return self._reply(200, {'ok': False, 'error': 'notFound'})   # 文言はJS側で訳す（msg.assetNotFound）
                    dp = os.path.join(os.path.dirname(sp), dst)
                    # 別クリップと同名になる改名は拒否＝黙って潰さない（監査 2026-07-14）。大文字・小文字だけの変更は同じファイルなので通す
                    if os.path.exists(dp) and not os.path.samefile(sp, dp):
                        return self._reply(200, {'ok': False, 'error': 'exists'})   # 文言はJS側で訳す（msg.assetNameExists）
                    os.rename(sp, dp)   # 先にファイルの名前（できなければ何も変わらない）、次に中の名前
                    try:
                        with open(dp, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        data['name'] = re.sub(r'\.nlmclip$', '', newlabel, flags=re.I)
                        _write_text_atomic(dp, json.dumps(data, ensure_ascii=False))
                    except (ValueError, TypeError):
                        pass   # 中身を読めないファイルは、ファイルの名前だけ変える
                return self._reply(200, {'ok': True, 'name': dst})
            if self.path == '/__asset/delete':
                b = self._body()
                p = _asset_file(b.get('name', ''))
                if not p:
                    return self._reply(200, {'ok': False, 'error': 'notFound'})
                with _asset_lock:
                    if os.path.isfile(p):
                        os.remove(p)
                return self._reply(200, {'ok': True})
            return self._reply(404, {'ok': False, 'error': 'unknown endpoint'})
        except Exception as e:
            return self._reply(500, {'ok': False, 'error': str(e)})

class _MainServer(http.server.ThreadingHTTPServer):
    """本体のサーバー。止める時（shutdown・server_close）に、この本体の REPLAY の窓の viewer（replays.py・最初の open で待ち始めた
    別の番号のサーバー）も止める＝app.py から起動した時も python serve.py 単体の時も同じ"""
    # 受付待ちの列。既定の 5 だと、PC が混んで受付が遅れた時に画面の読み込み（同時に 6 本＋ウイルス対策ソフトの中継）があふれ、Windows が接続を断る
    # ＝JS が 1 つでも読めないと起動が暗い画面で止まる（2026-12-17・docs/開発メモ/exe版とサーバーの守り.md「受付待ちの列」）
    request_queue_size = 128

    def shutdown(self):
        stop_viewers(self.server_address[1])
        super().shutdown()

    def server_close(self):
        stop_viewers(self.server_address[1])
        super().server_close()


def make_server(port=8138, bind='127.0.0.1'):
    # ランチャー(app.py)から呼ぶ用。BASE_DIR/DATA_DIR は環境変数で差し替え済み。
    # NoCacheHandler は __init__ 内で directory=BASE_DIR を自前指定するため、ここでは渡さない。
    os.makedirs(CONFIG_DIR, exist_ok=True)
    os.makedirs(ASSET_DIR, exist_ok=True)
    return _MainServer((bind, port), NoCacheHandler)

if __name__ == '__main__':
    os.chdir(BASE_DIR)
    port = next((int(a.split('=', 1)[1]) for a in sys.argv[1:] if a.startswith('--port=')), 8138)
    httpd = make_server(port=port)
    url = access_url(port)
    # 表示は英語(ASCII)だけ: 日本語は、日本語を表せない文字コードの環境で出力をファイルへ回すと変換に失敗して起動前に落ちる
    print('NLM local server is running. Open this URL in Chrome / Edge'
          ' (it contains an access key that changes every time the server starts):', flush=True)
    print('  ' + url, flush=True)
    print('Press Ctrl+C to stop.', flush=True)
    if '--no-browser' not in sys.argv:   # 合言葉付きの URL を既定のブラウザで開く（開けなくても上の URL を開けばよい）
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
