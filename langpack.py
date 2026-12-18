"""言語パック（画面の言語・2026-12-09）。訳の重ね方・言語の決め方・パックを読む決まりと守り・一覧・インストール・ひな形。
仕組みとはまりどころは docs/開発メモ/メニューと表示言語.md の「言語パック」。標準の部品だけ（訳の PR を確かめる道具からも読む）。

- 同梱の訳: アプリの中の lang/（ja.json＝日本語の土台・en.json＝英語。exe は _internal/lang）。利用者の場所へは写さない（読む時に重ねるだけ）。
- 利用者のパック: exe の隣の lang/（user_dir）。開発（python serve.py＝データの場所がリポジトリ）はリポジトリの lang/ が同梱なので、
  git の管理外の lang.local/。言語の記号＝ファイルの名前（ko.json → ko）。ひな形 template.<記号>.json は点が 2 つ＝パックとしては読まない。
- 重ね方（上が勝つ）: 選んだ言語 X の利用者のパック → 同梱の X →（X が日本語でなければ）利用者の en → 同梱の en → 同梱の ja（日本語の土台）→
  コードの日本語の既定の文（画面の t(キー, 既定の文)）。日本語の時は 利用者の ja → 同梱の ja だけ（英語へは落ちない）。
  利用者が ja.json・en.json を置けば同梱の文を言い換えられる。前の版が exe の隣へ写した ja.json・en.json の文のうち、公開した版の同梱の文
  そのまま（lang/history/released.json・tools/lang_history.py）は使わない（同じキーのまま直した今の文が届くように）。
  それを除くと何も変えない写し（全部が今の同梱と同じ）は、層に入れない＝一覧で「入れた物」に数えない（ファイルは消さない）。
- 言語の決め方: 環境変数 NLM_LANG（確かめ用・'auto'＝設定を見ずに OS）→ 設定 bsnm_lang（無い・'auto'＝自動）→ OS の表示言語
  （Windows の GetUserDefaultUILanguage の主言語が日本語 0x11 なら ja・ほかは en。テストは NLM_OS_LANG で差し替える）。
  自動で選ぶのは ja・en だけ。選んだパックが無くなっていたら自動に落ちる。
- 守り（外から入れるファイル）: 文字だけ。JSON でない・頭がオブジェクトでない・大きすぎる（MAX_FILE）ファイルは読まない。値は文字列だけ・
  '<' を含む値（画面は訳を innerHTML にも入れる）・長すぎる値（MAX_VALUE）・制御文字を含む値・形の違うキーは捨てる（捨てた数を一覧に出す）。
  '//' で始まるキーは注釈・空の値は「訳していない」。予約のキー lang.name（一覧に出す名前）・lang.author・lang.for（合わせた版）は訳の数に入れない。
- キーの形: NLM のキーは記号（menu.settings）のほか、画面のメッセージの日本語の文そのもの（'m:曲を読み込みました'）・早見表の文（'sk:'・'skk:'）
  ＝日本語・空白・記号を含む。キーは画面に出さない＝字の種類は問わず、長さ（MAX_KEY）と制御文字・壊れた字（サロゲート）だけを断る（key_ok）。
"""
import json
import os
import re
import threading

ENV_LANG = 'NLM_LANG'          # 確かめ用: 設定より先に使う言語（'auto'＝設定を見ずに OS で決める）
ENV_OS = 'NLM_OS_LANG'         # テスト用: OS の表示言語の判定を差し替える（'ja'・'en' だけ）
AUTO, JA, EN = 'auto', 'ja', 'en'
BUILTIN_NAMES = {JA: '日本語', EN: 'English'}   # 同梱の言語の一覧の名前（パックの lang.name があればそちら）
CODE_RE = re.compile(r'[A-Za-z0-9_-]{1,32}')    # 言語の記号＝ファイルの名前（.json の前）
RESERVED = ('lang.name', 'lang.author', 'lang.for')
NOTE = '//'                    # 注釈のキーの頭
MAX_FILE = 4 * 1024 * 1024     # パック 1 つの大きさの上限（ひな形の注釈を入れても足りる）
MAX_VALUE = 4000               # 1 つの値の長さの上限
MAX_KEY = 400                  # 1 つのキーの長さの上限（今の一番長いキーは 67 字）
META_SHOW = 100                # 一覧に出す名前・作者・版の長さ（それより長い分は切る）
_KEY_BAD = re.compile('[\x00-\x1f\x7f-\x9f\ud800-\udfff]')                 # キー: 制御文字・壊れた字（サロゲート）
_VALUE_BAD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]')   # 値: 改行・タブ以外の制御文字・壊れた字
USER_DEV_DIR = 'lang.local'    # 開発の時の利用者のパックの置き場（データの場所＝リポジトリの時）
TEMPLATE = 'template.{code}.json'


class LangError(Exception):
    """画面へ種類で返す失敗（JS が訳す）: bad-name・bad-code・too-big・not-json・not-object・empty・write-failed"""
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ---- パックを読む決まり（訳の PR を確かめる道具も使う） ----

def check_name(name):
    """'ko.json' → 'ko'（言語の記号）か None（形が違う＝読まない・入れない。ひな形 template.ko.json も None）"""
    s = str(name or '')
    if not s.lower().endswith('.json'):
        return None
    code = s[:-5]
    return code if CODE_RE.fullmatch(code) else None


def key_ok(k):
    """キーの形: 文字列・1〜MAX_KEY 字・制御文字と壊れた字を含まない（日本語・空白・記号はよい＝m: のキーが日本語の文）"""
    return isinstance(k, str) and 0 < len(k) <= MAX_KEY and not _KEY_BAD.search(k)


def parse(raw):
    """パックのバイト列 → {'values': {キー: 文}, 'meta': {予約のキー: 文}, 'problems': [(キー, 訳)], 'error': 読めない訳か None}。
    problems の訳: key（キーの形）・type（文字列でない）・lt（'<' を含む）・long（長すぎる）・char（制御文字・壊れた字）"""
    out = {'values': {}, 'meta': {}, 'problems': [], 'error': None}
    if len(raw) > MAX_FILE:
        out['error'] = 'too-big'
        return out
    try:
        d = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeDecodeError, ValueError, RecursionError):
        out['error'] = 'not-json'
        return out
    if not isinstance(d, dict):
        out['error'] = 'not-object'
        return out
    for k, v in d.items():
        if isinstance(k, str) and k.startswith(NOTE):
            continue                                    # 注釈
        if not key_ok(k):
            out['problems'].append((str(k)[:60], 'key'))
        elif not isinstance(v, str):
            out['problems'].append((k[:60], 'type'))
        elif v == '':
            continue                                    # 訳していない
        elif '<' in v:
            out['problems'].append((k[:60], 'lt'))      # 画面は訳を innerHTML にも入れる（正しい訳に '<' は要らない）
        elif len(v) > MAX_VALUE:
            out['problems'].append((k[:60], 'long'))
        elif _VALUE_BAD.search(v):
            out['problems'].append((k[:60], 'char'))
        elif k in RESERVED:
            out['meta'][k] = v
        else:
            out['values'][k] = v
    return out


# ---- 言語を決める ----

def _ui_langid():
    """OS の表示言語（Windows の LANGID）か None（テストは差し替える）"""
    try:
        import ctypes
        return int(ctypes.windll.kernel32.GetUserDefaultUILanguage())
    except (AttributeError, OSError, ValueError, ImportError):
        return None


def os_lang():
    """OS の表示言語で決める言語（日本語なら ja・ほかは en）。環境変数 NLM_OS_LANG（ja・en）があればそれ（テストを日本語に固定する）"""
    v = os.environ.get(ENV_OS)
    if v in (JA, EN):
        return v
    lid = _ui_langid()
    if lid is None:
        import locale
        loc = (locale.getlocale()[0] or os.environ.get('LANG') or '').lower()
        return JA if loc.startswith(('ja', 'japanese')) else EN
    return JA if (lid & 0x3FF) == 0x11 else EN


def norm_setting(v):
    """設定の値（bsnm_lang）→ 記号か 'auto'（無い・形が違う＝自動）"""
    return v if isinstance(v, str) and v != AUTO and CODE_RE.fullmatch(v) else AUTO


def user_dir(base_dir, data_dir):
    """利用者のパックの置き場: データの場所の lang/。データの場所の lang/ が同梱（開発でリポジトリから動かす時）なら lang.local/"""
    d = os.path.join(data_dir, 'lang')
    if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(os.path.join(base_dir, 'lang'))):
        d = os.path.join(data_dir, USER_DEV_DIR)
    return d


def app_version(base_dir):
    """js/constants.js の APP_VERSION（ひな形の lang.for に書く。読めなければ空）"""
    try:
        with open(os.path.join(base_dir, 'js', 'constants.js'), encoding='utf-8') as f:
            m = re.search(r"APP_VERSION\s*=\s*'([^']+)'", f.read())
        return m.group(1) if m else ''
    except OSError:
        return ''


_EMPTY = {'values': {}, 'meta': {}, 'problems': [], 'error': 'unreadable'}


class LangPacks:
    """同梱と利用者のパックを読んで重ねる（serve.py の LANGS・app.py の _ui_lang）。base_dir＝アプリの中・data_dir＝exe の隣"""

    def __init__(self, base_dir, data_dir):
        self.base_dir = base_dir
        self.bundled_dir = os.path.join(base_dir, 'lang')
        self.user_dir = user_dir(base_dir, data_dir)
        self._lock = threading.Lock()
        self._cache = {}        # 場所 → ((更新時刻, 大きさ), parse の答え)
        self._old = None        # 公開した版の同梱の文（lang/history/released.json）

    # ---- 読む ----
    def _read(self, path):
        try:
            st = os.stat(path)
        except OSError:
            return None
        sig = (st.st_mtime_ns, st.st_size)
        with self._lock:
            got = self._cache.get(path)
            if got and got[0] == sig:
                return got[1]
        if st.st_size > MAX_FILE:
            pk = {'values': {}, 'meta': {}, 'problems': [], 'error': 'too-big'}
        else:
            try:
                with open(path, 'rb') as f:
                    pk = parse(f.read())
            except OSError:
                pk = dict(_EMPTY)
        with self._lock:
            self._cache[path] = (sig, pk)
        return pk

    @staticmethod
    def _scan(d):
        """フォルダの中のパック {記号: 場所}（形の違う名前・ひな形は読まない）"""
        out = {}
        try:
            with os.scandir(d) as it:
                for e in it:
                    code = check_name(e.name)
                    if code and e.is_file():
                        out[code] = e.path
        except OSError:
            pass
        return out

    def bundled(self):
        return self._scan(self.bundled_dir)

    def user(self):
        return self._scan(self.user_dir)

    def released(self):
        """{ファイル名: {キー: {公開した版の同梱の文（今の同梱と違う物）}}}（読めなければ空）"""
        if self._old is None:
            out = {}
            try:
                with open(os.path.join(self.bundled_dir, 'history', 'released.json'), encoding='utf-8') as f:
                    files = json.load(f).get('files')
                for name, m in (files.items() if isinstance(files, dict) else ()):
                    if isinstance(m, dict):
                        out[name] = {k: {s for s in v if isinstance(s, str)} for k, v in m.items() if isinstance(v, list)}
            except (OSError, ValueError, AttributeError):
                out = {}
            self._old = out
        return self._old

    def catalog(self):
        """日本語の土台（同梱の ja.json の訳した文）{キー: 文}。キーの数が「全部」"""
        pk = self._read(os.path.join(self.bundled_dir, JA + '.json'))
        return dict(pk['values']) if pk else {}

    def _own(self, code, with_bundled=True):
        """その言語だけの層（下から上へ）[(どこ, parse の答え, 使う値)]。利用者の ja.json・en.json は、前の版が写した古い文
        （公開した版の同梱の文そのままで、今の同梱と違う物）を除く。除いた後に何も変えない写し（_inert）は層に入れない
        （一覧で「同梱＋入れた物」に見せない・ひな形に写さない。ファイルは消さない）"""
        out, bvals = [], {}
        b = self.bundled().get(code)
        if b:
            pk = self._read(b) or _EMPTY
            bvals = pk['values']
            if with_bundled:
                out.append(('bundled', pk, pk['values']))
        u = self.user().get(code)
        if u:
            pk = self._read(u) or _EMPTY
            vals = pk['values']
            old = self.released().get(code + '.json')
            if old:
                vals = {k: v for k, v in vals.items() if not (k in bvals and v != bvals[k] and v in old.get(k, ()))}
            if not (b and self._inert(pk, vals, bvals)):
                out.append(('user', pk, vals))
        return out

    @staticmethod
    def _inert(pk, vals, bvals):
        """同梱と同じ言語の利用者のファイルが、何も変えない（前の版が exe の隣へ写した同梱の写しのまま）か: 読めて・捨てた訳が無く・
        予約のキー（名前・作者）も無く、使う値が全部、今の同梱と同じ（今の同梱に無いキー＝使われない古いキーは見ない）"""
        if pk.get('error') or pk.get('problems') or pk.get('meta'):
            return False
        return all(k not in bvals or v == bvals[k] for k, v in vals.items())

    def available(self, code):
        """選べる言語か（日本語・同梱のパック・利用者のパック）"""
        return code == JA or code in self.bundled() or code in self.user()

    def resolve(self, setting=None):
        """今の言語の記号（環境変数 NLM_LANG → 設定 → OS）"""
        env = os.environ.get(ENV_LANG) or ''
        if env and env != AUTO and CODE_RE.fullmatch(env) and self.available(env):
            return env
        s = AUTO if env == AUTO else norm_setting(setting)
        if s != AUTO and self.available(s):
            return s
        return os_lang()

    def dict_for(self, code):
        """その言語で引く辞書（重ねた後）。下から: 同梱の ja →（ja でなければ）同梱の en・利用者の en →（ja・en でなければ）同梱の X・利用者の X。
        日本語の時だけ利用者の ja が一番上（ほかの言語の時の日本語の土台は同梱の ja だけ）"""
        d = {}
        for where, _, vals in self._own(JA):
            if where == 'bundled' or code == JA:
                d.update(vals)
        if code != JA:
            for c in ([EN] if code == EN else [EN, code]):
                for _, _, vals in self._own(c):
                    d.update(vals)
        return d

    def file_dict(self, name):
        """/lang/<記号>.json（その言語だけ＝利用者の物が同梱に勝つ・ほかの言語へは落ちない）。どちらにも無ければ None"""
        code = check_name(name)
        layers = self._own(code) if code else []
        if not layers:
            return None
        d = {}
        for _, _, vals in layers:
            d.update(vals)
        return d

    # ---- 一覧 ----
    def listing(self):
        """選べる言語 [{code, name, author, for, translated, total, bundled, user, problems, error}]（日本語・English・ほかは記号の順）"""
        cat = self.catalog()
        total = len(cat)
        b, u = self.bundled(), self.user()
        rest = sorted((set(b) | set(u)) - {JA, EN}, key=lambda c: (c.lower(), c))
        out = []
        for code in [JA, EN] + rest:
            if code != JA and code not in b and code not in u:
                continue
            vals, meta, probs, err, mine = {}, {}, 0, None, False
            for where, pk, v in self._own(code):
                vals.update(v)
                meta.update(pk['meta'])
                probs += len(pk['problems'])
                err = err or pk['error']
                mine = mine or where == 'user'
            cut = lambda s: s[:META_SHOW] if isinstance(s, str) and s else None
            out.append({'code': code, 'name': cut(meta.get('lang.name')) or BUILTIN_NAMES.get(code) or code,
                        'author': cut(meta.get('lang.author')), 'for': cut(meta.get('lang.for')),
                        'translated': total if code == JA else sum(1 for k in vals if k in cat), 'total': total,
                        'bundled': code in b, 'user': mine, 'problems': probs, 'error': err})
        return out

    def status(self, setting=None):
        """今の言語・設定・環境変数・OS の言語・一覧"""
        lst = self.listing()
        return {'ok': True, 'lang': self.resolve(setting), 'setting': norm_setting(setting), 'env': os.environ.get(ENV_LANG) or None,
                'os': os_lang(), 'list': lst, 'total': lst[0]['total'] if lst else 0, 'maxFile': MAX_FILE}

    def dict_reply(self, setting=None):
        """/__lang/dict の答え（画面の起動の頭で i18n-boot.js が読む・言語を切り替えた時の loadLang）"""
        st = self.status(setting)
        st['dict'] = self.dict_for(st['lang'])
        return st

    # ---- 入れる・ひな形・フォルダ ----
    def install(self, name, raw):
        """パックのファイル（名前と中身のバイト列）を利用者の置き場へ入れる（parse と同じ決まりで確かめてから・同じ記号は置き換える）。
        書くファイルの名前は記号から作る（画面から場所は受け取らない）→ {ok, code, name, translated, total, problems, replaced}"""
        code = check_name(name if isinstance(name, str) and len(name) <= 200 else '')
        if code is None:
            raise LangError('bad-name')
        if len(raw) > MAX_FILE:
            raise LangError('too-big')
        pk = parse(raw)
        if pk['error']:
            raise LangError(pk['error'])
        cat = self.catalog()
        n = sum(1 for k in pk['values'] if k in cat)
        if not n and not pk['meta']:
            raise LangError('empty')
        # 大文字小文字だけ違う記号は、今ある物の綴りにそろえる（Windows では同じファイル＝別の言語にしない）
        u = self.user()
        same = next((c for c in list(self.bundled()) + list(u) if c.lower() == code.lower()), None)
        code = same or code
        try:
            os.makedirs(self.user_dir, exist_ok=True)
            dst = os.path.join(self.user_dir, code + '.json')
            replaced = code in u
            tmp = dst + '.tmp'
            with open(tmp, 'wb') as f:
                f.write(raw)
            os.replace(tmp, dst)
        except OSError:
            raise LangError('write-failed')
        name = pk['meta'].get('lang.name') or BUILTIN_NAMES.get(code) or code
        return {'ok': True, 'code': code, 'name': name[:META_SHOW], 'translated': n, 'total': len(cat),
                'problems': len(pk['problems']), 'replaced': replaced}

    def template(self, code):
        """訳す人に渡すひな形（パックと同じ形の 1 つの JSON）を利用者の置き場に書く → {ok, name, keys}。
        キーごとに直前に注釈の行 "//<キー>": "ja: <日本語> ｜ en: <英語>"、値はその言語の今の訳か空（日本語は利用者の ja.json の訳だけ＝ふつうは空）。
        名前は template.<記号>.json（点が 2 つ＝パックとしては読まない・訳したら <記号>.json に変えればそのまま入れられる）"""
        if not isinstance(code, str) or not CODE_RE.fullmatch(code):
            raise LangError('bad-code')
        cat = self.catalog()
        en = {}
        for _, _, v in self._own(EN):
            en.update(v)
        vals, meta = {}, {}
        for _, pk, v in self._own(code, with_bundled=code != JA):
            vals.update(v)
            meta.update(pk['meta'])
        doc = {
            '//about': 'Non-Linear Mapper language pack template / 言語パックのひな形',
            '//howto': ('Fill in the empty values in your language, rename this file to <code>.json (e.g. ko.json) and install it from '
                        '"Preferences" > "Language" > "Language packs…". Lines starting with // are notes. Do not use the "<" character. '
                        'Keep {name} placeholders as they are. Keys are never shown. ／ 空の値を訳して、名前を <記号>.json（例 ko.json）に変え、'
                        '「環境設定」の「言語」の［言語パック…］からインストールします。// で始まる行は注釈。「<」は使えません。'
                        '{name} の穴はそのまま残します。キーは画面に出ません（日本語のキーもそのまま残します）。'),
            'lang.name': meta.get('lang.name', '' if code != EN else BUILTIN_NAMES[EN]),
            'lang.author': meta.get('lang.author', ''),
            'lang.for': app_version(self.base_dir),
        }
        for k in sorted(cat):
            doc[NOTE + k] = f'ja: {cat[k]} ｜ en: {en.get(k, "")}'
            doc[k] = vals.get(k, '')
        fname = TEMPLATE.format(code=code)
        try:
            os.makedirs(self.user_dir, exist_ok=True)
            dst = os.path.join(self.user_dir, fname)
            with open(dst + '.tmp', 'w', encoding='utf-8') as f:
                f.write(json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
            os.replace(dst + '.tmp', dst)
        except OSError:
            raise LangError('write-failed')
        return {'ok': True, 'name': fname, 'keys': len(cat)}

    def open_dir(self):
        """パックのフォルダ（無ければ作る）の場所"""
        try:
            os.makedirs(self.user_dir, exist_ok=True)
        except OSError:
            raise LangError('write-failed')
        return self.user_dir
