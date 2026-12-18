# Non-Linear Mapper — デスクトップ版ランチャー（pywebview + 既存 serve.py）
#   - Webコンテンツ（editor.html / js / css / fonts / …）はバンドル(読み取り専用)から配信
#   - 書き込み（環境設定 config/settings.json・アセット asset/*.nlmclip）は
#     %LOCALAPPDATA%\NonLinearMapper\data 配下（ユーザー書込み可・アプリ更新で消えない）
#   - ローカルの空きポートで serve.py を起動し、WebView2 のネイティブウィンドウで表示する。
#     serve.py をそのまま使うので、フォルダ走査・保存・書き出し等のフロント実装は一切変更不要。
import os, re, sys, json, socket, threading
from urllib.parse import urlsplit

# ★pywebview(WinForms) が使う pythonnet のランタイムを .NET Framework(netfx) に固定する。
#   pythonnet 3.x は既定で coreclr(.NET 6+) を優先するが、素の Windows 11 は .NET ランタイム
#   未導入のことがあり、その場合 "Failed to resolve Python.Runtime.Loader.Initialize from
#   ...\Python.Runtime.dll" で起動に失敗する（配布ユーザー報告 2026-07-21）。
#   .NET Framework 4.x は Win10/11 に標準搭載なので netfx を使えば追加インストール不要で確実。
#   ※必ず webview/clr のインポート前に設定すること。
os.environ.setdefault('PYTHONNET_RUNTIME', 'netfx')

def _app_root():
    # PyInstaller onedir/onefile では _MEIPASS にバンドル展開。開発時はこのファイルの隣。
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

def _app_version(app_root):
    # 版番号の定義元は js/constants.js の APP_VERSION（アプリ内表示と共通）。読めなければ空＝タイトルは名前だけ
    try:
        import re
        with open(os.path.join(app_root, 'js', 'constants.js'), encoding='utf-8') as f:
            m = re.search(r"APP_VERSION\s*=\s*'([^']+)'", f.read())
        return m.group(1) if m else ''
    except Exception:
        return ''

def _unblock_dist_folder():
    # 配布zipをダウンロードすると、Windowsが「インターネットからのファイル」の印
    # (Mark of the Web、NTFSの代替データストリーム "Zone.Identifier") を付与し、
    # エクスプローラーでの展開後もDLL等に引き継がれることがある。この状態だと.NET
    # ランタイムがDLLロードを拒否し、pythonnetのCLR初期化が
    # "Failed to resolve Python.Runtime.Loader.Initialize from ...\Python.Runtime.dll"
    # で失敗する（配布ユーザー報告 2026-09-23。手動なら「zipのプロパティ→許可する」で回避可）。
    # ここでは同梱物（_internal = sys._MEIPASS）配下のファイルから Zone.Identifier を自動除去し、
    # ユーザーの手動操作を不要にする。frozen時のみ（devはそもそも付かない）。
    # ※対象は_internalだけ。exeの隣全体を対象にすると、ダウンロードフォルダ直下などに置かれた時に
    #   無関係なダウンロードファイルの「インターネット由来」の印まで消してしまう（セキュリティ点検 2026-09-28）。
    # ※必ず webview/clr のインポート前に呼ぶこと。失敗しても起動は妨げない。
    if not getattr(sys, 'frozen', False):
        return
    base = getattr(sys, '_MEIPASS', '')
    if not base or os.path.normcase(os.path.abspath(base)) == os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))):
        return   # onefile等で_internalが無い構成では何もしない（exeの隣全体を触らない）
    try:
        for root, _dirs, files in os.walk(base):
            for f in files:
                try:
                    os.remove(os.path.join(root, f) + ':Zone.Identifier')
                except OSError:
                    pass   # ストリームが無い(未ブロック)場合も含め、失敗は無視
    except OSError:
        pass

def _data_root(app_root):
    # 書き込み先（config/settings.json と asset/*.nlmclip）。
    # frozen時は exe と同じフォルダ直下（＝_internal の外）に置く＝ポータブル。
    #   ユーザーが config/asset を直接見られる／フォルダごと持ち運べる。
    #   ※Program Files 等の書込み不可な場所に置くと保存できないが、beta は zip 配布の
    #     ポータブル運用（Downloads/Desktop 等の書ける場所で使う）想定。
    # dev（非frozen）は NLM/ 直下＝純粋な serve.py と同じ。
    if getattr(sys, 'frozen', False):
        d = os.path.dirname(sys.executable)
    else:
        d = app_root
    cfg = os.path.join(d, 'config')
    ast = os.path.join(d, 'asset')
    first = not os.path.isdir(ast)
    os.makedirs(cfg, exist_ok=True)
    os.makedirs(ast, exist_ok=True)
    # 同梱のシード（見本クリップ）を exe隣へ複製＝ユーザーが見える・編集できる形にする。
    # asset/ を初めて作った時だけ（2026-12-17。以前は .nlmclip が1つも無い時に写していて、利用者が消した見本が次の起動で戻ってきた）。
    # 同梱の訳（lang/）は写さない（2026-12-09・言語パック）: 読む時に同梱と exe の隣の lang/（利用者のパック）を重ねる＝langpack.py。
    # 写すと、同じキーのまま直した後の版の文が古い写しに負ける（前の版が写した物は lang/history/released.json の表で受けている）
    def _seed(seed_dir, dst_dir, exts):
        try:
            import shutil
            if not os.path.isdir(seed_dir) or os.path.abspath(seed_dir) == os.path.abspath(dst_dir):
                return
            have = any(f.lower().endswith(exts) for f in os.listdir(dst_dir))
            if have:
                return
            for f in os.listdir(seed_dir):
                if f.lower().endswith(exts):
                    try: shutil.copyfile(os.path.join(seed_dir, f), os.path.join(dst_dir, f))
                    except OSError: pass
        except Exception:
            pass
    if first:
        _seed(os.path.join(app_root, 'asset'), ast, ('.nlmclip',))
    return d

def _free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port

# ---- ファイル種別アイコンの登録（配布先でも .nlmf/.nlmclip にアイコンが出るようにする） ----
# ファイルのアイコンは「このPCの HKCU に .nlmf→ローカルの.ico を登録」して初めて表示される。
# .nlmf ファイル自体にアイコンは埋め込めない＝配布先で何もしないと真っ白な書類になる。
# そこで初回起動時に、同梱の .ico をユーザー領域へコピーし HKCU に関連付けを登録する。
# 管理者不要（HKCU のみ）・アイコンだけ（ダブルクリックの動作は変えない）・登録済みなら何もしない。
_ASSOC = [   # 種類名（エクスプローラーの「種類」欄）は表示言語に合わせる
    ('.nlmf',    'NonLinearMapper.Project', {'ja': 'Non-Linear Mapper プロジェクト', 'en': 'Non-Linear Mapper Project'}, 'nlmfile.ico'),
    ('.nlmclip', 'NonLinearMapper.Clip',    {'ja': 'Non-Linear Mapper アセットクリップ', 'en': 'Non-Linear Mapper Asset Clip'}, 'nlmclip.ico'),
]

# ネイティブのファイル選択ダイアログの種類名（表示言語に合わせる）。pywebview は字・数字・空白だけを受け付ける（util.parse_file_type。「-」等があると
# ValueError で開かない＝「Non-Linear Mapper」と書けない・tests/unit_py/test_project_files.py が同じ決まりで確かめる）
_DLG_TEXT = {
    'ja': {'audio': '音源ファイル', 'image': '画像ファイル', 'playdata': 'Beat Saber のプレイ記録', 'project': 'NLM プロジェクト', 'all': 'すべてのファイル'},
    'en': {'audio': 'Audio files', 'image': 'Image files', 'playdata': 'Beat Saber play data', 'project': 'NLM project', 'all': 'All files'},
}

def _ui_lang(data_root, app_root=None):
    # 表示言語＝環境設定の「言語 / Language」（JSが config/settings.json の bsnm_lang に保存）を画面と同じ決め方で解いた物
    # （langpack.py: 環境変数 NLM_LANG → bsnm_lang（無い・auto＝自動）→ OS の表示言語）。ダイアログの種類名は日英だけ＝日本語なら日本語・ほかは英語
    setting = None
    try:
        with open(os.path.join(data_root, 'config', 'settings.json'), encoding='utf-8') as f:
            setting = json.load(f).get('bsnm_lang')
    except (OSError, ValueError, AttributeError):
        pass
    try:
        import langpack
        code = langpack.LangPacks(app_root or _app_root(), data_root).resolve(setting)
    except Exception:
        code = 'ja'
    return 'ja' if code == 'ja' else 'en'

def _register_file_icons(app_root, lang='ja'):
    if sys.platform != 'win32':
        return
    try:
        import winreg, shutil, hashlib
        icon_dst = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                                'NonLinearMapper', 'icons')
        os.makedirs(icon_dst, exist_ok=True)
        changed = False
        for ext, progid, names, icofile in _ASSOC:
            friendly = names.get(lang) or names['ja']
            src = os.path.join(app_root, 'icons', icofile)
            if not os.path.isfile(src):
                continue
            base = os.path.splitext(icofile)[0]   # 'nlmfile'
            # ★アイコンキャッシュ対策: 中身のハッシュをファイル名に入れる。
            #   Windows は「パス+索引」でアイコンを描画キャッシュするので、同名で中身だけ
            #   差し替えても古い絵が出続ける。中身が変わればファイル名が変わる＝別アイコン扱いで
            #   必ず描き直される。アプリ更新でデザインを変えたときも配布先で自動的に反映される。
            h = hashlib.md5(open(src, 'rb').read()).hexdigest()[:8]
            dst = os.path.join(icon_dst, '%s.%s.ico' % (base, h))
            # 旧バージョンの同系ファイルを掃除（base.*.ico のうち今回以外）
            try:
                for f in os.listdir(icon_dst):
                    if (f.startswith(base + '.') and f.endswith('.ico')
                            and f != os.path.basename(dst)):
                        try: os.remove(os.path.join(icon_dst, f))
                        except OSError: pass
            except OSError:
                pass
            if not os.path.isfile(dst):
                try: shutil.copyfile(src, dst)
                except OSError: pass
            exe = sys.executable  # frozen時=NonLinearMapper.exe の絶対パス
            open_cmd = '"%s" "%%1"' % exe
            # 既に完全一致で登録済み（アイコン一致＋拡張子リンク有＋開くコマンドが「今のexe」を指す）なら触らない。
            # ＝毎回書かない（無駄なシェル通知を避ける）。exeを移動した場合は開くコマンドが古いパスのままなので
            #   ここが一致せず、下で新パスへ登録し直される（移動後の初回起動で自動修正）。
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                    r'Software\Classes\%s\DefaultIcon' % progid) as k:
                    cur = winreg.QueryValueEx(k, '')[0]
                if (cur == dst and _ext_points_to(ext, progid) and _open_cmd_is(progid, open_cmd)
                        and _friendly_is(progid, friendly)):   # 表示言語を変えた後の初回起動で種類名も直す
                    continue
            except FileNotFoundError:
                pass
            # 登録: 拡張子→ProgID、ProgID→フレンドリ名＋DefaultIcon(ハッシュ版パス)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\%s' % ext) as k:
                winreg.SetValueEx(k, '', 0, winreg.REG_SZ, progid)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\%s' % progid) as k:
                winreg.SetValueEx(k, '', 0, winreg.REG_SZ, friendly)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                                  r'Software\Classes\%s\DefaultIcon' % progid) as k:
                winreg.SetValueEx(k, '', 0, winreg.REG_SZ, dst)
            # ★開くコマンドは必須。これが無いと Windows が「不完全な関連付け」として
            #   拡張子キー(.nlmf)を後で勝手に削除し、アイコンが消える（アイコンだけの登録は維持されない）。
            #   ダブルクリック=NLM起動（%1=ファイルパス。将来そのファイルを開く実装に使える）。
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                                  r'Software\Classes\%s\shell\open\command' % progid) as k:
                winreg.SetValueEx(k, '', 0, winreg.REG_SZ, open_cmd)
            changed = True
        if changed:
            _notify_shell()
    except Exception:
        pass  # アイコン登録失敗でアプリ起動を妨げない

def _ext_points_to(ext, progid):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\%s' % ext) as k:
            return winreg.QueryValueEx(k, '')[0] == progid
    except OSError:
        return False

def _friendly_is(progid, expected):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Classes\%s' % progid) as k:
            return winreg.QueryValueEx(k, '')[0] == expected
    except OSError:
        return False

def _open_cmd_is(progid, expected):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Classes\%s\shell\open\command' % progid) as k:
            return winreg.QueryValueEx(k, '')[0] == expected
    except OSError:
        return False

def _notify_shell():
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # SHCNE_ASSOCCHANGED
    except Exception:
        pass

def _open_file_arg():
    # Windowsがダブルクリックで渡すファイルパス（shell\open\command の %1）。
    # .nlmf/.bslm/.bsnm のみ受け付ける。無ければ ''（通常起動）。
    for a in sys.argv[1:]:
        if a.lower().endswith(_PROJECT_EXTS) and os.path.isfile(a):
            return os.path.abspath(a)
    return ''

# ---- ネイティブ読み書きの許可範囲（セキュリティ点検 2026-09-28） ----
# 画面側(JS)へ渡すファイル読み書きAPIは、どんな絶対パスでも受け付けると「細工した.nlmf等でJSを乗っ取られた時に
# スタートアップフォルダへ実行ファイルを置かれる」等の被害に直結する。そこで:
#  - 書き込みは「このPCでフォルダ選択ダイアログから選んだ出力フォルダ」の中だけ、かつ書き出しで作る種類のファイルだけ
#  - 読み込みは音源/画像の拡張子、ダイアログで選んだファイル、許可済み出力フォルダの中だけ
# 許可済み出力フォルダは config/native_out_dirs.json に保存（次回以降の自動接続に使う）。JSからは書き換えられない。
_AUDIO_EXTS = {'.egg', '.ogg', '.oga', '.opus', '.mp3', '.m4a', '.aac', '.wav', '.flac', '.weba', '.webm'}
_IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'}
_READ_EXTS = _AUDIO_EXTS | _IMAGE_EXTS
_WRITE_EXTS = {'.dat', '.egg', '.json', '.txt'} | _IMAGE_EXTS   # Info.dat/各難易度.dat/song.egg/.nlm-egg.json/cover.*/審査の指摘の形の書き出し(.txt・2026-10-27)
_PROJECT_EXTS = ('.nlmf', '.bslm', '.bsnm')   # プロジェクト（serve.py の PROJECT_EXTS と同じ）。書き出し先の fs_write では書かない＝保存はサーバーの PROJECTS が書く

# パスの比較・分類（_npath/_lpath/_path_kind/_is_under）は MEDIAライブラリ（media_library.py）と共用するため native_paths.py へ移した。
# UNC を字面だけで判定する考え方の説明もそちら。ここでは同じ名前のまま使う（テストも app._npath 等で呼ぶ）
from native_paths import _npath, _lpath, _path_kind, _is_under   # noqa: E402

class _NativeAccess:
    # ネットワーク上のパス(UNC)は、存在確認・実体の解決をするだけでWindowsがそのサーバーへ接続し、利用者のNTLM認証を送る。
    # 細工した.nlmfに \\攻撃者\... を書かれると開いただけで送ってしまうため、UNCは「このPCでダイアログから選んだファイル」か
    # 「許可済み出力フォルダの中」に字面で一致する時だけ触る（may_touch）。一致の判定に使う字面の一覧も保存先jsonに残す。
    def __init__(self, store_file):
        self.store_file = store_file
        self.picked_files = set()   # このセッションでダイアログから選ばれたファイル（拡張子が想定外でも読めるように）
        self.out_dirs, self.unc_out_dirs, self.unc_files = set(), set(), set()
        try:
            with open(store_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.out_dirs = {_npath(d) for d in data.get('out_dirs', []) if isinstance(d, str)}
            # ダイアログで選んだUNCの出力フォルダ・ファイル（字面のまま。DFS等で実体のパスと違っても一致させるため）
            self.unc_out_dirs = {_lpath(d) for d in data.get('unc_out_dirs', []) if _path_kind(d) == 'unc'}
            self.unc_files = {_lpath(d) for d in data.get('unc_files', []) if _path_kind(d) == 'unc'}
        except Exception:
            pass

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.store_file), exist_ok=True)
            with open(self.store_file + '.tmp', 'w', encoding='utf-8') as f:   # 書きかけで落ちても前の記録は壊さない（_save_window と同じ）
                json.dump({'out_dirs': sorted(self.out_dirs), 'unc_out_dirs': sorted(self.unc_out_dirs),
                           'unc_files': sorted(self.unc_files)}, f, ensure_ascii=False, indent=1)
            os.replace(self.store_file + '.tmp', self.store_file)
        except OSError:
            pass   # 保存に失敗しても今回のセッションは使える（次回は再接続が必要になるだけ）

    def approve_dir(self, path):
        self.out_dirs.add(_npath(path))
        if _path_kind(path) == 'unc':
            self.unc_out_dirs.add(_lpath(path))
        self._save()

    def approve_file(self, path):   # ダイアログで選ばれたファイル。UNCなら次回以降の自動読込のために字面を保存する
        self.picked_files.add(_npath(path))
        if _path_kind(path) == 'unc':
            self.unc_files.add(_lpath(path))
            self._save()

    def may_touch(self, path):
        """JSから来たパスにファイルシステムで触れて（存在確認・実体の解決・読み書き）よいか。字面だけで判定する。
        ドライブ名から始まる絶対パスは可。UNCはこのPCでダイアログから選んだファイル・許可済み出力フォルダの中だけ。他は不可。"""
        k = _path_kind(path)
        if k == 'local':
            return True
        if k != 'unc':
            return False
        p = _lpath(path)
        dirs = self.unc_out_dirs | {d for d in self.out_dirs if _path_kind(d) == 'unc'}
        return p in self.unc_files or any(_is_under(d, p) for d in dirs)

    def in_out_dir(self, path):
        if not self.may_touch(path):   # 実体の解決(realpath)も接続を起こすので、その前に字面で確かめる
            return False
        p = _npath(path)
        return any(_is_under(d, p) for d in self.out_dirs)

    def can_read(self, path):
        if not self.may_touch(path):
            return False
        return (os.path.splitext(path)[1].lower() in _READ_EXTS
                or _npath(path) in self.picked_files or self.in_out_dir(path))

    def can_write(self, path):
        name = os.path.basename(path)
        return (':' not in name and os.path.splitext(name)[1].lower() in _WRITE_EXTS
                and self.in_out_dir(os.path.dirname(path)))

# ---- ファイルの書き込みの許可（WebView2・2026-10-11）----
# 「開く…」等のファイル選択画面（File System Access API）で選んだファイルは読み込みの許可しか付かず、保存の時に
# requestPermission で書き込みの許可を求めると、WebView2 が画面の上の端に枠も無い確認を出す（見落としやすく、見た目も位置も変えられない）。
# exe版ではこの確認を出さずに許可する。書き込み先にできるのは利用者が選んだ（またはドラッグした）ファイル・フォルダだけで
# （画面のコードからパスを指定してつかむことはできない）、書き出し先フォルダの決まり（ダイアログで選んだ所だけ）と同じ考え方。
# 許可するのは次の両方を満たす時だけ（利用者と決めた条件）: ファイルの読み書きの種類／このアプリ自身の画面（この起動の
# http://127.0.0.1:<port>）から。許可はプロファイルに保存しない。他の種類（カメラ等）は既定の確認のまま。
# 「利用者の操作から始まった要求だけ」も条件にする予定だったが、WebView2 はこの種類の要求の IsUserInitiated を、クリックの中で
# すぐ求めても常に False と報告するため使えない（2026-10-11に実機で確認）。操作の無い要求も問い合わせまで届く。
# ただ画面に悪いスクリプトが入り込んだ場合、それは利用者の次のクリックを待てば済むので、この条件ではほとんど守れない（利用者と相談して外した）。
def _file_rw_allowed(uri, origin, is_file_rw):
    """WebView2 の許可の問い合わせを確認なしで許可してよいか。origin は 'http://127.0.0.1:<port>'（大文字小文字は区別しない・完全一致）"""
    if not is_file_rw:
        return False
    try:
        u = urlsplit(str(uri))
    except ValueError:
        return False
    return f'{u.scheme}://{u.netloc}'.lower() == origin.lower()   # netloc の完全一致＝別のポート・userinfo（http://127.0.0.1:p@別のサイト）は通らない


def _file_rw_handler(origin, file_rw_kind, allow_state):
    """CoreWebView2.PermissionRequested に足すハンドラーを作る（.NET の値は引数で受け取る＝単体テストで偽物を渡せる）。
    UIスレッドで呼ばれるので、ここで画面（JS）の応答を待たないこと（待つとデッドロックする）"""
    def on_permission(sender, args):
        try:
            if not _file_rw_allowed(args.Uri, origin, args.PermissionKind == file_rw_kind):
                return   # 何もしない＝WebView2 の既定の確認
            try:
                args.SavesInProfile = False   # 次の起動に持ち越さない（古い WebView2 には無い項目）
            except Exception:
                pass
            args.State = allow_state
        except Exception:
            pass   # 失敗したら既定の確認のまま
    return on_permission


_PERMISSION_HANDLERS = []   # .NET へ渡したハンドラーを生かしておく（Python 側で消えないように）


def _auto_allow_file_rw(win, origin):
    """最初のページの読み込みが終わった時に、WebView2 本体へ許可の問い合わせのハンドラーを1回だけ足す。
    pywebview の内部（win.native.browser.webview）を使うので、無い・失敗した時は何もしない（既定の確認のまま）。
    loaded は pywebview が別スレッドで呼ぶ＝UIスレッドへ Invoke して足す（CoreWebView2 はUIスレッドからしか触れない）"""
    done = []

    def on_loaded():
        if done:
            return
        done.append(True)
        try:
            from System import Action
            from Microsoft.Web.WebView2.Core import CoreWebView2PermissionKind, CoreWebView2PermissionState
            kind = getattr(CoreWebView2PermissionKind, 'FileReadWrite', None)
            wv = getattr(getattr(win.native, 'browser', None), 'webview', None)
            if kind is None or wv is None:
                return
            handler = _file_rw_handler(origin, kind, CoreWebView2PermissionState.Allow)
            _PERMISSION_HANDLERS.append(handler)

            def add():
                wv.CoreWebView2.PermissionRequested += handler
            wv.Invoke(Action(add))
        except Exception:
            pass
    win.events.loaded += on_loaded


def _save_name(name):
    """保存のファイル選びに最初に入れておく名前（画面が勧める名前・場所は含めない）。名前だけ・使えない字は _・長さを切り、.nlmf で終わらせる（古い .bslm・.bsnm は .nlmf に）"""
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(name or '').replace('\\', '/').split('/')[-1]).strip().strip('.')[:120]
    n = re.sub(r'\.(bslm|bsnm)$', '', n, flags=re.I) or n
    if not n:
        n = 'project.nlmf'
    return n if n.lower().endswith('.nlmf') else n + '.nlmf'


def _make_api(access, data_root, close_state, webview, library=None, replays=None, projects=None):
    """JS（window.pywebview.api）へ渡す窓口を作る。main() の外に置いて、単体テストから本物の入口を呼べるようにしてある
    （webview は main() で import したもの。テストでは偽物を渡す）。library は serve.LIBRARY（MEDIA ライブラリ）、
    replays は serve.REPLAYS（REPLAY の窓のリプレイのフォルダ）、projects は serve.PROJECTS（サーバーが書くプロジェクトの保存先）"""
    class Api:
        def set_dirty(self, on):
            close_state['dirty'] = bool(on)

        def quit_app(self):
            close_state['force'] = True
            threading.Thread(target=lambda: webview.windows[0].destroy(), daemon=True).start()


        # ブラウザのFile System Access APIは絶対パスを一切JSへ渡さないため、再オープン時の
        # 自動読込ができない（handleをIndexedDBに保存する手も別問題でWebView2をクラッシュさせる）。
        # pywebviewのネイティブダイアログは実パスを返すので、音源だけこちら経由にして
        # そのパスをプロジェクトJSONへ保存 → 次回はダイアログ無しでPythonが直接読み込む。
        def pick_song_file(self):
            tx = _DLG_TEXT[_ui_lang(data_root)]
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.OPEN,
                file_types=(tx['audio'] + ' (*.egg;*.ogg;*.oga;*.opus;*.mp3;*.m4a;*.aac;*.wav;*.flac;*.weba;*.webm)',
                            tx['all'] + ' (*.*)'))
            if paths:
                access.approve_file(paths[0])
            return paths[0] if paths else None

        def read_song_file(self, path):   # 名前は曲用だが、カバー画像・出力フォルダ内の目印ファイルの読込にも使う汎用読込
            import base64
            try:
                if not path:
                    return {'ok': False, 'error': 'not-found'}
                if not access.may_touch(path):   # 存在確認より前に（UNCは確認しただけで接続・認証が起きる）
                    return {'ok': False, 'error': 'not-allowed'}
                if not os.path.isfile(path):
                    return {'ok': False, 'error': 'not-found'}
                if not access.can_read(path):
                    return {'ok': False, 'error': 'not-allowed'}
                with open(path, 'rb') as f:
                    data = f.read()
                return {'ok': True, 'name': os.path.basename(path), 'mtime': os.path.getmtime(path),
                        'data': base64.b64encode(data).decode('ascii')}
            except Exception as e:
                return {'ok': False, 'error': str(e)}

        # ---- 出力フォルダ / カバー画像もネイティブ方式（曲と同じ理由）----
        # 出力フォルダ・カバー画像もブラウザのFile System Access APIだと絶対パスが取れず、再オープンのたびに
        # 選び直しになり、しかも id指定で覚える「前回の場所」が現在のパスとズレて古い場所で開いてしまう。
        # ネイティブダイアログの実パスをプロジェクトへ保存し、JS側の疑似ハンドル(mkNativeDir/mkNativeFile)が
        # 下のfs_*を呼ぶ＝書き出し処理はFileSystemHandleと同じ呼び方のまま動く。
        def pick_folder(self, start=''):
            kw = {'directory': start} if start and access.may_touch(start) and os.path.isdir(start) else {}
            paths = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER, **kw)
            if paths:
                access.approve_dir(paths[0])   # ユーザーが自分で選んだ＝書き出し先として許可（次回以降も自動接続できる）
            return paths[0] if paths else None

        def pick_image_file(self, start=''):
            d = os.path.dirname(start) if start and access.may_touch(start) else ''
            kw = {'directory': d} if d and os.path.isdir(d) else {}
            tx = _DLG_TEXT[_ui_lang(data_root)]
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.OPEN,
                file_types=(tx['image'] + ' (*.png;*.jpg;*.jpeg;*.webp;*.gif;*.bmp)', tx['all'] + ' (*.*)'), **kw)
            if paths:
                access.approve_file(paths[0])
            return paths[0] if paths else None

        # ---- MEDIA ライブラリ（2026-10-12・media_library.py）----
        # ライブラリに足すフォルダとプレイ記録のファイルは、ここ（ネイティブのダイアログ）で選ばれた物だけが記録される
        # （JS から場所を渡す口は無い）。ライブラリは読むだけ＝書き出し先の許可（access.approve_dir）とは別。
        def lib_pick_folder(self):
            if library is None:
                return None
            paths = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER)
            if not paths:
                return None
            try:
                return library.approve_dir(paths[0])   # → {id, name}
            except Exception as e:
                return {'error': getattr(e, 'code', str(e))}

        def lib_pick_playdata(self):
            if library is None:
                return None
            path, _ = library.playdata_path()
            d = os.path.dirname(path) if path and library.may_touch(path) else ''
            kw = {'directory': d} if d and os.path.isdir(d) else {}
            tx = _DLG_TEXT[_ui_lang(data_root)]
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.OPEN, file_types=(tx['playdata'] + ' (PlayerData.dat)', tx['all'] + ' (*.*)'), **kw)
            if not paths:
                return None
            try:
                return library.set_playdata(paths[0])   # → プレイ記録の状態
            except Exception as e:
                return {'error': getattr(e, 'code', str(e))}

        # ---- REPLAY の窓のリプレイのフォルダ（2026-11-22・replays.py）----
        # MEDIA のライブラリと同じ考え: ここ（ネイティブのダイアログ）で選ばれたフォルダだけが config/replays.json に記録される
        # （JS から場所を渡す口は無い）。読むだけ。取り消し＝None。→ /__replay/status と同じ形
        def replay_pick_folder(self):
            if replays is None:
                return None
            _, dirs = replays.folders()
            start = next((d for d in dirs if _path_kind(d) == 'local' and os.path.isdir(d)), '')
            kw = {'directory': start} if start else {}
            paths = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER, **kw)
            if not paths:
                return None
            try:
                return replays.choose_dir(paths[0])
            except Exception as e:
                return {'ok': False, 'error': getattr(e, 'code', str(e))}

        # ---- プロジェクト（.nlmf）の「開く…」「名前を付けて保存…」「コピーを保存…」（2026-12-18・serve.py の PROJECTS）----
        # ブラウザのファイル選び（showOpenFilePicker 等）は場所を教えないので、落ちた後にバックアップから戻した時、元のファイルへ上書きできなかった。
        # ここ（ネイティブのファイル選び）で選んだ場所はサーバーの表（PROJECTS）にだけ入れ、JS へは id と名前・フォルダの名前だけを返す
        # （JS は id で読む・書く＝/__project/*。場所を渡す口は無い）。target＝今の保存先の id（そのフォルダから開く）。取り消し＝None
        def pick_project_open(self, target=''):
            if projects is None:
                return None
            start = projects.folder_of(target)
            tx = _DLG_TEXT[_ui_lang(data_root)]
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.OPEN, file_types=(tx['project'] + ' (*.nlmf;*.bslm;*.bsnm)', tx['all'] + ' (*.*)'), **({'directory': start} if start else {}))
            if not paths:
                return None
            p = paths[0]
            if os.path.splitext(p)[1].lower() not in _PROJECT_EXTS:   # 「すべてのファイル」で選んだ別の種類
                return {'error': 'bad-ext', 'name': os.path.basename(p)}
            access.approve_file(p)   # UNC なら字面を残す＝次の起動で落ちた回の印の場所を確かめられる（may_touch）
            return {'id': projects.add(p), 'name': os.path.basename(p)}

        def pick_project_save(self, name='', target=''):
            """保存先を選ぶ（name＝勧める名前）→ {id, name, folder, mapDir, exists}。exists＝名前に .nlmf を足した結果、もうあるファイルになった
            （ファイル選びは足す前の名前で上書きを確かめた＝画面が聞き直す）"""
            if projects is None:
                return None
            start = projects.folder_of(target)
            tx = _DLG_TEXT[_ui_lang(data_root)]
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.SAVE, save_filename=_save_name(name), file_types=(tx['project'] + ' (*.nlmf)',), **({'directory': start} if start else {}))
            if not paths:
                return None
            p, added = paths[0], False
            if os.path.splitext(p)[1].lower() != '.nlmf':   # 「a.b」のように別の拡張子に見える名前（ファイル選びは .nlmf を足さない）
                p, added = p + '.nlmf', True
            access.approve_file(p)
            tid = projects.add(p)
            return {'id': tid, **projects.info(tid), 'exists': added and os.path.isfile(p)}

        @staticmethod
        def _child(base, name):   # 名前は1階層分のみ許可（'..'や区切り文字で外へ出さない）
            if not name or name in ('.', '..') or any(c in name for c in '/\\:'):
                return None
            return os.path.join(base, name)

        def out_dir_ok(self, path):
            # 保存済みの出力フォルダへ自動接続してよいか: 'ok'=許可済み / 'unapproved'=このPCで未選択 / 'missing'=存在しない
            if not path:
                return 'missing'
            if not access.may_touch(path):   # このPCで選んでいないネットワーク上のフォルダ等は、存在確認もしない
                return 'unapproved'
            if not os.path.isdir(path):
                return 'missing'
            return 'ok' if access.in_out_dir(path) else 'unapproved'

        def fs_isfile(self, path):
            return bool(path) and access.may_touch(path) and os.path.isfile(path) and access.can_read(path)

        def fs_subdir(self, base, name, create):
            try:
                if not base or not access.in_out_dir(base):
                    return {'ok': False, 'error': 'not-allowed'}
                p = self._child(base, name)
                if not p:
                    return {'ok': False, 'error': 'bad-name'}
                if create:
                    os.makedirs(p, exist_ok=True)
                if not os.path.isdir(p):
                    return {'ok': False, 'error': 'not-found'}
                return {'ok': True, 'path': p}
            except Exception as e:
                return {'ok': False, 'error': str(e)}

        def fs_file(self, base, name, create):
            try:
                if not base or not access.in_out_dir(base):
                    return {'ok': False, 'error': 'not-allowed'}
                p = self._child(base, name)
                if not p:
                    return {'ok': False, 'error': 'bad-name'}
                if not create and not os.path.isfile(p):
                    return {'ok': False, 'error': 'not-found'}
                return {'ok': True, 'path': p}   # create時の実体作成はfs_writeが行う
            except Exception as e:
                return {'ok': False, 'error': str(e)}

        def fs_write(self, path, b64):
            import base64
            try:
                if not path:
                    return {'ok': False, 'error': 'no-dir'}
                if not access.may_touch(path):
                    return {'ok': False, 'error': 'not-allowed'}
                if not os.path.isdir(os.path.dirname(path)):
                    return {'ok': False, 'error': 'no-dir'}
                if not access.can_write(path):
                    return {'ok': False, 'error': 'not-allowed'}
                with open(path, 'wb') as f:
                    f.write(base64.b64decode(b64))
                return {'ok': True}
            except Exception as e:
                return {'ok': False, 'error': str(e)}
    return Api()


# ---- 窓の位置・大きさ（閉じた時の状態で次も開く・2026-10-18。play-list と同じ作り） ----
# 値は pywebview の create_window と同じ「論理の値」（DPI の倍率で割った値。pywebview が倍率を掛けて窓を作る）。
# 拡大率の違うモニターを並べていると、2つ目の画面の上では少しずれることがある（pywebview の換算の都合）
WINDOW_SIZE, MIN_SIZE = (1600, 980), (1100, 720)   # 初めて開く時の窓の大きさと、最小の大きさ
WINDOW_FILE = 'window.json'   # config/ の中。最後に閉じた時の窓の位置・大きさ（環境設定には出さない＝「初期化」でも消えない）

def _load_window(config_dir, screens):
    """create_window に渡す width・height（と x・y・maximized）。前回の記録が無い・壊れていれば初めての大きさ。
    位置は、今つながっている画面のどれかにタイトルバーが見える時だけ（外したモニターの上に開いて見えなくならないように）"""
    out = {'width': WINDOW_SIZE[0], 'height': WINDOW_SIZE[1]}
    try:
        with open(os.path.join(config_dir, WINDOW_FILE), encoding='utf-8') as f:
            w = json.load(f)
        width, height, x, y = (int(w[k]) for k in ('width', 'height', 'x', 'y'))
    except (OSError, ValueError, KeyError, TypeError):
        return out
    out.update(width=max(width, MIN_SIZE[0]), height=max(height, MIN_SIZE[1]), maximized=w.get('maximized') is True)
    if any(_title_bar_visible(x, y, out['width'], s) for s in screens):
        out.update(x=x, y=y)
    return out

def _title_bar_visible(x, y, width, screen):
    """窓のタイトルバー（上の 30）が画面 screen（x・y・width・height）に、つかめるくらい（横 100・縦 20）見えるか"""
    w = min(x + width, screen.x + screen.width) - max(x, screen.x)
    h = min(y + 30, screen.y + screen.height) - max(y, screen.y)
    return w >= 100 and h >= 20

def _window_geometry(form, dpi=None):
    """閉じる時の窓の位置・大きさ（form は WinForms の Form＝window.native。UI スレッドから呼ぶ）。最大化・最小化して
    いる時は、元に戻した時の位置・大きさ（RestoreBounds）。dpi はテスト用の差し替え（省略時はその窓の DPI）"""
    if dpi is None:
        import ctypes
        dpi = ctypes.windll.user32.GetDpiForWindow(form.Handle.ToInt32())   # pywebview と同じ求め方
    scale = (dpi or 96) / 96
    state = str(form.WindowState)
    b = form.Bounds if state.endswith('Normal') else form.RestoreBounds
    return {'x': round(b.X / scale), 'y': round(b.Y / scale), 'width': round(b.Width / scale),
            'height': round(b.Height / scale), 'maximized': state.endswith('Maximized')}

def _save_window(config_dir, geometry):
    path = os.path.join(config_dir, WINDOW_FILE)
    os.makedirs(config_dir, exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:   # 書きかけで落ちても前回の記録は壊さない
        json.dump(geometry, f)
    os.replace(path + '.tmp', path)

def _closing_handler(win, close_state, config_dir, backups):
    """×で閉じる時の処理（win.events.closing に足す）。未保存があれば閉じるのを止めて画面に聞く。main() の外に置いて、単体テストから呼べるようにしてある。
    backups は serve.BACKUPS（正しく閉じた時に、この回の印を消す）"""
    def _on_closing():
        # UIスレッドで同期実行される＝ここでJSの結果を待つとデッドロックするので、止めてから別スレッドでJSへ依頼する。
        # 未保存のランプが消えていても必ず画面に聞く（ランプは最後の操作の 0.5 秒後に付く＝その前に×を押すと編集が黙って消えていた。
        # 画面の confirmDiscard がその場で調べ直し、何も無ければすぐ quit_app で閉じる）
        if close_state['force']:
            # 実際に閉じる時だけ、次に開く時の位置・大きさを残す（未保存の3択で「キャンセル」なら閉じない＝残さない。
            # 3択で終了が決まった時は quit_app → destroy でもう一度ここへ来る）。失敗しても閉じるのは止めない
            try:
                _save_window(config_dir, _window_geometry(win.native))
            except Exception:
                pass
            if not close_state['lost']:   # 正しく閉じた（保存した・「保存せずに終了」を選んだ・更新で再起動する）＝落ちた回の印を消す
                try:
                    backups.end_run()
                except Exception:
                    pass
            return True
        def ask():
            res = {}
            def ev():
                try:
                    res['v'] = win.evaluate_js("window.__nlmAskQuit?window.__nlmAskQuit():'none'")
                except Exception:
                    res['v'] = None
            t = threading.Thread(target=ev, daemon=True); t.start(); t.join(5)
            if res.get('v') != 'ok':   # JSが応答しない/壊れている＝ダイアログを出せない→閉じられなくなるのを防ぐため終了させる
                # 未保存だと聞いていたのに保存するかを聞けなかった＝落ちた回と同じに扱う（次の起動でバックアップから戻すか聞く）。
                # 未保存が無いと聞いていた時は、前と同じく印を消して閉じる
                close_state['lost'] = close_state['lost'] or close_state['dirty']
                close_state['force'] = True
                win.destroy()
        threading.Thread(target=ask, daemon=True).start()
        return False
    return _on_closing

def main():
    # 自動更新の差し替え役として起動された（旧版が _update/new/ に展開したこの exe を起動した）時は、
    # 差し替えて配布フォルダの exe を起動し直すだけで終わる。画面・サーバー・関連付けの登録はしない
    # （ここで関連付けを登録すると .nlmf が消える予定の _update/ の exe を指してしまう）。詳細は app_update.py
    if '--apply-update' in sys.argv:
        import app_update
        app_update.apply_main(sys.argv)
        return
    _unblock_dist_folder()   # webview(→pythonnet/clr)のインポート前に済ませる
    app_root = _app_root()
    data_root = _data_root(app_root)
    # serve.py がインポート時に読む環境変数を先に設定する
    os.environ['NLM_BASE_DIR'] = app_root
    os.environ['NLM_DATA_DIR'] = data_root
    os.environ['NLM_OPEN_FILE'] = _open_file_arg()   # ダブルクリックで開くファイル（serve.py が /__openarg で提供）

    _register_file_icons(app_root, _ui_lang(data_root, app_root))   # 配布先でも .nlmf/.nlmclip にアイコンが出るよう初回登録

    sys.path.insert(0, app_root)
    import serve  # 既存の開発サーバをそのままライブラリとして使う
    import app_update
    app_update.startup(serve.UPDATER)   # 自動更新の直後なら「更新しました」を出す準備と _update/ の片付け

    port = _free_port()
    httpd = serve.make_server(port=port, bind='127.0.0.1')
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    import webview

    # 閉じる時の確認（2026-09-27）: pywebview標準の confirm_close は英語固定の確認を毎回出すため廃止。
    # JSが未保存の有無を set_dirty で知らせ、未保存がある時だけ閉じるのを止めてアプリ内の3択ダイアログ
    # （保存して終了／保存せずに終了／キャンセル＝言語設定に追従）を出す。終了が決まったら quit_app で閉じる。
    close_state = {'dirty': False, 'force': False, 'lost': False}
    # 動いている回の印（未保存の編集の自動の控えがある間だけ・project_backup.py）。正しく閉じた時に _closing_handler が消す＝次に起動した時に
    # 残っていれば、保存しないまま落ちた回（画面が「バックアップから戻しますか」と聞く）
    try:
        serve.BACKUPS.track_runs()
    except Exception:
        pass   # 印が付けられなくても起動する（聞かないだけ）
    access = _NativeAccess(os.path.join(data_root, 'config', 'native_out_dirs.json'))
    if serve.OPEN_FILE:
        access.approve_file(serve.OPEN_FILE)   # ダブルクリックで渡されたファイルも利用者が選んだ物（UNC なら字面を残す＝次の起動で落ちた回の印の場所を確かめられる）
    serve.PROJECTS.may_touch = access.may_touch   # 落ちた回の印の場所に触ってよいか（UNC は、このPCで選んだ・ダブルクリックした物だけ）

    api = _make_api(access, data_root, close_state, webview, serve.LIBRARY, serve.REPLAYS, serve.PROJECTS)

    url = serve.access_url(port)   # 合言葉（#k=…）付き。serve.py の SESSION_TOKEN の説明
    config_dir = os.path.join(data_root, 'config')
    try:
        screens = list(webview.screens)
    except Exception:
        screens = []   # 分からなければ位置は覚えていても使わない（真ん中に開く）
    win = webview.create_window(
        ('Non-Linear Mapper ' + _app_version(app_root)).strip(),   # 例: Non-Linear Mapper v1.1.0-oz（スクリーンショットで版が分かるように）
        url,
        min_size=MIN_SIZE, js_api=api,
        **_load_window(config_dir, screens),   # 前回閉じた時の位置・大きさ・最大化
    )

    win.events.closing += _closing_handler(win, close_state, config_dir, serve.BACKUPS)
    _auto_allow_file_rw(win, f'http://127.0.0.1:{port}')   # 選んだファイルへの書き込みの許可の確認を出さない（上の「ファイルの書き込みの許可」）
    try:
        webview.start()   # WebView2 (Edge Chromium) を使用。既定でメインスレッドをブロック。
    finally:
        try:
            httpd.shutdown()   # REPLAY の窓の viewer（別の番号のサーバー）も一緒に止まる（serve._MainServer）
        except Exception:
            pass
        try:
            serve.stop_viewers()   # 念のため（止め損ねた viewer が残らないように）
        except Exception:
            pass

if __name__ == '__main__':
    main()
