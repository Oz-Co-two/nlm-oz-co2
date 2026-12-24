"""分ける部品（パック＝パック専用の Python＋PyTorch＋Demucs＋学習済みの重み・利用者が入れる）の NLM の側（2026-12-13・打点の段階 2 の後半）:
置き場・入れる仕事（進み具合・取り消し・続きから）・状態・消す・分ける関数（stems.separator() の口が使う）。docs/開発メモ/打点.md「分ける部品の入れ口」

- 入れる道具は separator/sep_install.py（MIT・Auto Note Plotter から写した物・標準ライブラリだけ）。このプロセスで読み込んで使うが、PyTorch は
  読み込まない。pip・入れた部品の確かめ・分ける台本 separator/separate.py（MIT）は、パック専用の Python の別のプロセス
  （PyTorch の NVIDIA・Intel の DLL を GPLv3 の本体のプロセスに読み込まない・THIRD_PARTY_NOTICES.txt の第4部）。
- 置き場は serve.py が決める（exe の隣の plugins/separator/＝自動更新・build_and_deploy.py が上書きしない利用者のデータ・NLM_SEPARATOR_DIR で差し替え）。
- ANP（Auto Note Plotter）と共通の部品（2026-12-13・docs/開発メモ/打点.md「ANP と共通の部品」）: 部品は先に入れたアプリの場所に 1 つだけ置く。
  使うパックは _pick の順（NLM_SEPARATOR_DIR → NLM の置き場に何かある → 案内ファイル → ANP の設定の sep_dir → NLM の置き場）。
  入れる・消す・更新は今使うパックに（ANP の物でも）。入れる・消す・分ける間はパックの鍵（sep_install.PackLock）を持ち、ほかのアプリが
  使っていれば入れる・消すは pack-busy・分けるは待つ（取り消せる）。案内ファイル・ANP の設定はファイル由来＝形と置き場の字面を確かめ、
  入れ終わったパックがある所だけ使う。JS から場所を受け取る口は無い（画面へは表示用に場所と「どのアプリの物か」を返すだけ）。
- JS から受け取るのは種類（auto・cpu・gpu）だけ。取る物・URL・大きさ・指紋は sep_install.py の一覧に固定、場所は serve.py に固定。
- エラーは種類（KIND の値）で返す（画面が訳す）。文（sep_install の Msg）は記録用に英語で detail に入れるだけ。
- NLM_NO_NET=1（テストのサーバー）は、一覧の URL が全部このPC（127.0.0.1 等＝テストの偽のサーバー）の時だけ入れる（ほかは net）。
- 標準ライブラリだけで読み込める（serve.py の起動を遅くしない・sep_install は使う時に読む）。
"""
import codecs
import collections
import json
import os
import queue
import re
import subprocess
import threading
import time
from urllib.parse import urlsplit

VARIANTS = ('auto', 'cpu', 'gpu')   # JS から受け取る種類（gpu＝この PC の GPU に合う GPU 版・合わなければ no-gpu）
LOOPBACK = ('127.0.0.1', 'localhost', '::1')
APPS = ('nlm', 'anp')   # 画面が名前を知っているアプリ（案内ファイル・鍵の持ち主のほかの名前は 'other'）
ANP_CONFIG_MAX = 2 * 1024 * 1024   # ANP の設定を読む大きさの上限
WAIT_POLL = 0.5         # 分ける前に、ほかのアプリが部品を使い終わるのを待つ間隔（秒）
_PCT = re.compile(r'(?:Separating|音を分ける) (\d{1,3})%')   # separate.py の進み具合の行（NLM は英語で動かす）

# sep_install の文のキー → 画面へ返す種類（文を足したらここにも。無い物は failed）
KIND = {
    'sep.net.down': 'net', 'sep.net.http': 'net', 'sep.net.cut': 'net', 'sep.net.cert': 'net.cert', 'sep.net.407': 'net.proxy',
    'sep.net.404': 'net.gone',
    'sep.plan.noSpace': 'disk-full', 'sep.err.diskFull': 'disk-full', 'sep.plan.longPath': 'path-too-long',
    'sep.err.hash': 'hash-mismatch', 'sep.cancelled': 'cancelled', 'sep.stopped': 'cancelled',
    'sep.err.busy': 'pack-busy',   # install.lock をほかのプロセス（ANP・別の NLM）が持っている（このプロセスの中の重なりは SepPack が busy で先に断る）
    'sep.err.packBusy': 'pack-busy', 'sep.err.variant': 'bad-variant', 'sep.err.noTorch': 'bad-variant',
    'sep.err.noRuntime': 'python-failed', 'sep.err.notEmbed': 'python-failed', 'sep.err.badZip': 'python-failed',
    'sep.err.pyRun': 'python-failed', 'sep.err.pyVer': 'python-failed',
    'sep.err.pip': 'pip-failed', 'sep.err.notAll': 'pip-failed',
    'sep.err.verify': 'verify-failed', 'sep.err.badResult': 'verify-failed', 'sep.err.noPackPython': 'verify-failed',
    'sep.err.lockFile': 'failed', 'sep.err.unexpected': 'failed',
}
STEPS = ('python', 'download', 'hash', 'pip', 'weights', 'verify')   # sep_install.STAGES の順（hash は download の中で出る）


def hide_home(s):
    """記録用の文から、利用者のフォルダ（Windows のユーザー名が入る）を伏せる: C:\\Users\\名前\\… → %USERPROFILE%\\…
    画面は「記録を添えて知らせてください」と案内する＝人に見せる文なので、短く切る前に通す"""
    home = os.path.expanduser('~').rstrip('\\/')
    parts = [re.escape(p) for p in re.split(r'[\\/]+', home) if p]
    if len(parts) < 2:
        return str(s)
    return re.sub(r'[\\/]+'.join(parts) + r'(?![^\\/\s\'":;,)])', lambda m: '%USERPROFILE%', str(s), flags=re.I)


class SepError(Exception):
    """画面へ返す失敗（code＝種類・detail＝記録用の英語の文）"""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, hide_home(detail)[:500]


def _tool():
    """入れる道具（separator/sep_install.py・MIT）。PyTorch は読み込まない"""
    try:
        from separator import sep_install
    except ImportError as e:
        raise SepError('unavailable', e)
    return sep_install


def _key(x, prefix):
    k = getattr(x, 'key', None)
    return k[len(prefix):] if isinstance(k, str) and k.startswith(prefix) else None


def _text(e):
    """sep_install のエラー・文 → 記録用の英語の文"""
    m = e.args[0] if isinstance(e, Exception) and e.args else e
    try:
        return hide_home(m.text('en') if hasattr(m, 'text') else str(m))[:500]
    except Exception:   # noqa: BLE001  （文にできなくても種類は返す）
        return hide_home(repr(m))[:500]


def kind_of(e):
    """sep_install のエラー → 種類（KIND）"""
    t = _tool()
    if isinstance(e, t.Cancelled):
        return 'cancelled'
    m = e.args[0] if e.args else None
    key = getattr(m, 'key', None)
    if key == 'sep.err.plan':   # 入れる前の確かめ（空き・場所の長さ）
        for x in (m.vars.get('list') or []):
            if KIND.get(getattr(x, 'key', None)):
                return KIND[x.key]
        return 'failed'
    if key == 'sep.err.unexpected' and t.disk_full(e.__cause__):
        return 'disk-full'
    return KIND.get(key, 'failed')


def _hint(e):
    """エラーに添える手がかり（今は vcredist＝Visual C++ の再頒布可能パッケージが要るかもしれない、だけ）"""
    m = e.args[0] if e.args else None
    h = getattr(m, 'vars', {}).get('hint') if hasattr(m, 'vars') else None
    return 'vcredist' if getattr(h, 'key', None) == 'sep.err.vcredist' else None


def _read_json(p):
    try:
        with open(p, encoding='utf-8') as f:
            v = json.load(f)
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def _s(v, n=100):
    return None if v is None else str(v)[:n]


def _kill_tree(p):
    """子のプロセスを、その子ごと止める（taskkill /T・止まらなければ kill）"""
    if p.poll() is not None:
        return
    try:
        subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, timeout=15,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        p.kill()
    except OSError:
        pass
    try:
        p.wait(timeout=15)
    except subprocess.TimeoutExpired:
        pass


def _app_id(a):
    """案内ファイル・鍵の持ち主のアプリの名前 → 画面へ返す名前（nlm・anp・other）か None"""
    return (a if a in APPS else 'other') if isinstance(a, str) and a else None


def _same(a, b):
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def _anp_config_default():
    """ANP の設定の既定の場所（<LOCALAPPDATA>/AutoNotePlotter/config.json・ANP の automap/config.py の配布物の場所）"""
    base = os.environ.get('LOCALAPPDATA') or os.path.join(os.path.expanduser('~'), 'AppData', 'Local')
    return os.path.join(base, 'AutoNotePlotter', 'config.json')


def _has_pack_files(d):
    """d（ドライブ名から始まる絶対パス・呼ぶ側が確かめる）に入れた・入れかけの物（入れ終わった印 installed.json か段ごとの進み state.json）が
    あるか（ANP の app/setup.py の _has_pack_files と同じ見方）"""
    return any(os.path.isfile(os.path.join(d, n)) for n in ('installed.json', 'state.json'))


class SepPack:
    """root＝NLM のパックの置き場（serve.py が決める）。使うのは _pick が選んだパック（ANP と共通の物のこともある）。
    入れる仕事は同時に 1 つ・入れている間・消している間は分けない（分けている間は入れない・消さない）。
    fixed＝root だけを使う（NLM_SEPARATOR_DIR・案内ファイル・ANP の設定を見ない・書かない）。
    shared＝案内ファイルの置き場（既定は NLM_SEP_SHARED か <LOCALAPPDATA>/StemSeparatorPack）・anp_config＝ANP の設定（既定は NLM_ANP_CONFIG か
    <LOCALAPPDATA>/AutoNotePlotter/config.json）。どちらも読むだけ（案内ファイルは決まった時に書く・ANP の設定は書かない）"""

    def __init__(self, root, no_net=None, fixed=False, shared=None, anp_config=None):
        self.root = os.path.abspath(root)
        self.no_net = (os.environ.get('NLM_NO_NET') == '1') if no_net is None else bool(no_net)
        self.fixed = bool(fixed)
        self.shared = shared or os.environ.get('NLM_SEP_SHARED') or None   # None＝道具の既定（sep_install.shared_dir）
        self.anp_config = anp_config or os.environ.get('NLM_ANP_CONFIG') or _anp_config_default()
        self.lock = threading.Lock()
        self.job = None          # 入れる仕事（_job_view の形の元・dir と shared は入れている置き場）
        self.using = 0           # 分けている数（ほかのアプリを待っている間も数える）
        self.removing = False
        self._rm = None          # 消しているパック (置き場, shared)
        self._gpu = None
        self._gpu_lock = threading.Lock()
        self._ptr_tried = False  # ANP の設定で見つけたパックの案内ファイルを書こうとした（1 回だけ）

    # ---- どのパックを使うか（ANP と共通・docs/開発メモ/打点.md「ANP と共通の部品」の「使う順」） ----

    def _sdir(self):
        return self.shared or str(_tool().shared_dir())

    def _anp_cfg(self):
        """ANP の設定（self.anp_config）→ dict か None（無い・読めない・ANP_CONFIG_MAX より大きい・UTF-8（頭の BOM は可）の JSON の
        オブジェクトでない）。ファイル由来＝中の値は使う側が確かめる。読むだけ（ANP の設定は書かない）"""
        p = self.anp_config
        try:
            if not p or os.path.getsize(p) > ANP_CONFIG_MAX:
                return None
            with open(p, 'rb') as f:
                cfg = json.loads(f.read().decode('utf-8-sig'))
        except (OSError, ValueError, UnicodeDecodeError):
            return None
        return cfg if isinstance(cfg, dict) else None

    def _anp_dir(self, cfg=None):
        """ANP の設定の sep_dir（ANP が自分で入れたパックの置き場）か None。cfg＝読んだ ANP の設定（None なら読む）。ファイル由来＝ドライブ名から
        始まる絶対パスかを字面で確かめる（そこにパックがあるかは呼ぶ側）。入れかけ（sep_pending）は見ない＝ANP の続き"""
        if cfg is None:
            cfg = self._anp_cfg()
        d = cfg.get('sep_dir') if cfg else None
        return os.path.normpath(d) if _tool().local_abs(d) else None

    def _own_any(self):
        """NLM の置き場に、入れた・入れかけの物があるか（入れ終わった印か、段ごとの進み）"""
        return _has_pack_files(self.root)

    def _pick(self):
        """今使うパック → (置き場, shared)。shared＝None（NLM の置き場）か {'app': nlm・anp・other, 'via': 'pointer'・'anp'}。
        順: 入れている・消している最中の物 → fixed なら NLM の置き場 → NLM の置き場に入れた・入れかけの物がある → 案内ファイルの置き場に
        パックがある → ANP の設定の sep_dir にパックがある（案内ファイルが無ければ書く）→ NLM の置き場（入っていない＝入れる先）"""
        with self.lock:
            if self._installing():
                return self.job['dir'], self.job['shared']
            if self._rm:
                return self._rm
        if self.fixed or self._own_any():
            return self.root, None
        t = _tool()
        sdir = self._sdir()
        ptr = t.read_pointer(sdir)
        if ptr and not _same(ptr['dir'], self.root):
            return ptr['dir'], {'app': _app_id(ptr['app']), 'via': 'pointer'}
        a = self._anp_dir()
        if a and not _same(a, self.root) and t.is_pack(a):
            if ptr is None and not self._ptr_tried:   # 前の版の ANP（2026-12-13 の改修より前）は案内ファイルを書かない＝見つけた NLM が書く（ANP の場所のまま）
                self._ptr_tried = True
                try:
                    t.write_pointer(sdir, a, 'anp', (t.pack_info(a) or {}).get('variant'))
                except (OSError, ValueError):
                    pass
            return a, {'app': 'anp', 'via': 'anp'}
        return self.root, None

    def _others(self, d):
        """使っていないほかのパック（入れ終わった物だけ）→ [{app, mine（この NLM の置き場）, dir, size}]。同じ部品が 2 か所にある時の案内"""
        if self.fixed:
            return []
        t = _tool()
        cands = [('nlm', self.root)]
        ptr = t.read_pointer(self._sdir())
        if ptr:
            cands.append((_app_id(ptr['app']), ptr['dir']))
        a = self._anp_dir()
        if a:
            cands.append(('anp', a))
        out, seen = [], [d]
        for app, x in cands:
            if any(_same(x, y) for y in seen) or not t.is_pack(x):
                continue
            seen.append(x)
            size = (t.pack_info(x) or {}).get('size')
            out.append({'app': app, 'mine': _same(x, self.root), 'dir': _s(x, 400), 'size': size if type(size) is int else None})
        return out

    def _anp_uses(self, d, shared):
        """ANP もこのパック d を使っているか。ANP の使う順（ANP の app/setup.py の sep_state・docs/開発メモ/打点.md「anpUses の決め方」）を
        なぞる（ANP の順が変わったら合わせる）。使っている＝次のどれか:
        - ANP の場所のパック（shared.app が anp）・ANP の設定の sep_dir がここ
        - ANP の設定の sep_dir に入れた・入れかけの物が無く（sep_dir が無い・ドライブ名から始まる絶対パスでない物も無い扱い＝触らない）、
          ANP の入れかけ（sep_pending＝dict で dir が字の物）の dir がここ（ANP がこのパックを更新している途中で止まった＝ANP はその続きに使う・
          ドライブ名から始まる絶対パスの時だけ字面で比べる＝触らない）
        - 上の 2 つが無く（sep_pending があればその dir の物を使う＝ここでなければ使っていない）、案内ファイルがここを指す（ANP は案内でこのパックを使う）
        ANP の開発の PC の .venv-sep（ANP の順の 3 番目）は NLM から分からない＝見ない。ANP の設定が無い・読めない時は使っていない。
        ANP の設定は 1 回だけ読む・書かない"""
        if self.fixed:
            return False
        if shared and shared.get('app') == 'anp':
            return True
        cfg = self._anp_cfg()
        if cfg is None:
            return False
        a = self._anp_dir(cfg)
        if a and _same(a, d):
            return True
        if a and _has_pack_files(a):   # ANP は自分の sep_dir の物を使う（入れかけでも＝そこで続きから入れる）
            return False
        t = _tool()
        pend = cfg.get('sep_pending')
        if isinstance(pend, dict) and isinstance(pend.get('dir'), str):   # ANP は自分の入れかけの続き（その置き場）を使う
            return bool(t.local_abs(pend['dir'])) and _same(pend['dir'], d)   # 字面で比べるだけ（触らない）
        ptr = t.read_pointer(self._sdir())
        return bool(ptr and _same(ptr['dir'], d))

    def _note_installed(self, d, shared, variant):
        """入れ終わった: 案内ファイルが無い・古い・ここを指している時だけ、ここを書く（ほかのパックを指す案内は上書きしない）"""
        if self.fixed:
            return
        t = _tool()
        sdir = self._sdir()
        try:
            ptr = t.read_pointer(sdir)
            if ptr is not None and not _same(ptr['dir'], d):
                return
            if ptr:
                app = ptr['app']           # 案内の持ち主のアプリはそのまま（種類だけ書き直す）
            elif not shared:
                app = 'nlm'                # NLM の置き場
            elif shared.get('via') == 'anp':
                app = 'anp'                # ANP の設定で見つけた ANP の場所
            else:
                return                     # 案内で見つけた物なのに案内が消えた＝持ち主が分からない（書かない）
            t.write_pointer(sdir, d, app, variant)
        except (OSError, ValueError):
            pass

    # ---- GPU ----

    def gpu(self):
        """GPU の見分け（sep_install.detect_gpu＝NVML → nvidia-smi・1 回だけ見て覚える＝ドライバーを入れ直したら NLM を開き直す）"""
        with self._gpu_lock:
            if self._gpu is None:
                try:
                    self._gpu = _tool().detect_gpu()
                except Exception:   # noqa: BLE001  （見分けられなければ CPU 版をすすめる）
                    self._gpu = {'nvidia': False, 'variant': 'cpu', 'why': None, 'how': None}
            return self._gpu

    def _gpu_view(self):
        g = self.gpu()
        mem = g.get('mem')
        return {'nvidia': bool(g.get('nvidia')), 'name': _s(g.get('name')), 'driver': _s(g.get('driver'), 40), 'cuda': _s(g.get('cuda'), 20),
                'cc': _s(g.get('cc'), 20), 'mem': mem if isinstance(mem, int) else None, 'recommend': g.get('variant') or 'cpu',
                'reason': _key(g.get('why'), 'sep.gpu.'), 'how': g.get('how')}

    def _resolve(self, variant):
        rec = self.gpu().get('variant') or 'cpu'
        if variant == 'auto':
            return rec
        if variant == 'cpu':
            return 'cpu'
        if rec == 'cpu':   # gpu: この PC の GPU に合う GPU 版が無い（訳は gpu.reason）
            raise SepError('no-gpu')
        return rec

    # ---- 状態 ----

    def _installing(self):
        return bool(self.job and self.job['state'] == 'running')

    def _job_view(self):
        j = self.job
        if not j:
            return None
        return {k: j[k] for k in ('state', 'variant', 'stage', 'step', 'steps', 'done', 'total', 'file', 'progress', 'error', 'detail', 'hint',
                                  'startedAt', 'endedAt')}

    @staticmethod
    def _holder_view(h):
        return None if h is None else {'app': _app_id(h.get('app')) or 'other', 'what': h.get('what')}

    def status(self):
        """入っているか・版・種類・大きさ・GPU の見分け・種類ごとの大きさと空き・入れている途中の進み具合・どのアプリのパックか・
        ほかのアプリが使っているか（docs/開発メモ/打点.md の形）"""
        t = _tool()
        d, shared = self._pick()
        c = t.check(d)
        inst = _read_json(os.path.join(d, 'installed.json'))
        free = t._free_bytes(d)
        variants = {}
        for v in ('cpu', 'cu128', 'cu126'):
            sz = t.sizes(v)
            need = sz['peak'] + t.MARGIN
            variants[v] = dict(sz, need=need, enough=free >= need, estimated=f'torch-{v}' not in t.SIZES_MEASURED)
        pack = None
        if inst:
            ver = inst.get('verify') if isinstance(inst.get('verify'), dict) else {}
            pack = {'variant': _s(inst.get('variant'), 20), 'torch': _s(inst.get('torch'), 40), 'demucs': _s(inst.get('demucs'), 40),
                    'model': _s(inst.get('model'), 40), 'python': _s(inst.get('python'), 20), 'installedAt': _s(inst.get('installed_at'), 30),
                    'seconds': inst.get('seconds') if isinstance(inst.get('seconds'), (int, float)) else None,
                    'size': inst.get('size') if isinstance(inst.get('size'), int) else None,
                    'device': 'gpu' if ver.get('cuda') else 'cpu', 'gpuName': _s(ver.get('gpu'))}
        warns = []
        for w in ((inst or {}).get('verify') or {}).get('warnings_data') or []:
            k = w.get('key') if isinstance(w, dict) else None
            if isinstance(k, str) and k.startswith('sep.warn.'):
                warns.append(k[len('sep.warn.'):])
        r = c.get('resume')
        resume = None if not r else {'variant': r.get('variant'), 'stage': r.get('stage'), 'downloaded': r.get('downloaded_bytes'),
                                     'total': r.get('download_bytes')}
        with self.lock:
            job, busy = self._job_view(), {'installing': self._installing(), 'separating': self.using, 'removing': self.removing}
        # ほかのアプリが使っているか（自分が使っている間は見ない＝同じプロセスの鍵も「ほか」に見えるため）
        busy['other'] = None if (busy['installing'] or busy['separating'] or busy['removing']) else self._holder_view(t.lock_holder(d))
        return {'ok': True, 'dir': d, 'installed': bool(c['ok']), 'stage': c.get('stage'),
                'variant': c.get('variant') if (inst or c.get('resume')) else None,
                'missing': [k for k in (_key(m, 'sep.miss.') for m in c.get('missing') or []) if k],
                'changes': [{'name': _s(x.get('name'), 40), 'have': _s(x.get('have'), 40), 'want': _s(x.get('want'), 40), 'why': x.get('why'),
                             'required': bool(x.get('required')), 'size': x.get('size')} for x in c.get('changes') or []],
                'updateBytes': c.get('update_bytes'), 'resume': resume, 'pack': pack, 'warnings': warns, 'gpu': self._gpu_view(),
                'free': free, 'pathTooLong': bool(t._path_problem(d)), 'variants': variants, 'job': job, 'busy': busy,
                'shared': shared, 'anpUses': self._anp_uses(d, shared), 'others': self._others(d)}

    # ---- 入れる・取り消す・消す ----

    def _loopback_only(self, t, v):
        urls = [t.FILES['python']['url'], t.FILES[f'torch-{v}']['url'], t.FILES['pip']['url']]
        urls += [f['url'] for f in t._lib_files()] + [w['url'] for w in t.WEIGHTS]
        return all(urlsplit(u).hostname in LOOPBACK for u in urls)

    def install(self, variant):
        """入れる仕事を始める（別のスレッド・すぐ返る）。止めた・失敗した所からは、次の install で続きから（取った物・済んだ段を飛ばす）。
        入れる先は今使うパック（_pick・ANP と共通の物ならそこを更新する）。ほかのアプリが使っている間は pack-busy"""
        if variant not in VARIANTS:
            raise SepError('bad-variant')
        t = _tool()
        with self.lock:
            if self._installing() or self.removing or self.using:
                raise SepError('busy')
        v = self._resolve(variant)
        if self.no_net and not self._loopback_only(t, v):
            raise SepError('net', 'NLM_NO_NET')
        d, shared = self._pick()
        if t.lock_holder(d):
            raise SepError('pack-busy')
        try:
            p = t.plan(d, v, online=False, gpu=self.gpu())
        except t.SepInstallError as e:
            raise SepError(kind_of(e), _text(e))
        if p['problems']:
            x = p['problems'][0]
            raise SepError(KIND.get(getattr(x, 'key', None), 'failed'), _text(x))
        with self.lock:
            if self._installing() or self.removing or self.using:
                raise SepError('busy')
            self.job = {'state': 'running', 'variant': v, 'stage': 'python', 'step': 1, 'steps': len(STEPS), 'done': 0, 'total': 0,
                        'file': None, 'progress': 0.0, 'error': None, 'detail': None, 'hint': None, 'startedAt': time.time(), 'endedAt': None,
                        'cancel': threading.Event(), 'dir': d, 'shared': shared}
            threading.Thread(target=self._run, args=(self.job,), name='nlm-sep-install', daemon=True).start()
        return self.status()

    def _on_progress(self, job, ev):
        stage = ev.get('stage')
        done, total = ev.get('done') or 0, ev.get('total') or 0
        msg = ev.get('msg')
        with self.lock:
            job.update(stage=stage, done=done, total=total, file=_s(msg, 120) if isinstance(msg, str) and not hasattr(msg, 'key') and msg else None)
            if stage in STEPS:
                job['step'] = STEPS.index(stage) + 1
                k = STEPS.index('download') if stage == 'hash' else STEPS.index(stage)   # 確かめ（hash）は取る段の中で出る
                frac = min(1.0, done / total) if total else 0.0
                job['progress'] = max(job['progress'], round((k + (frac if stage != 'hash' else 1.0)) / len(STEPS), 4))
            elif stage == 'done':
                job['progress'] = 1.0

    def _run(self, job):
        t = _tool()
        try:
            t.install(job['dir'], job['variant'], progress=lambda ev: self._on_progress(job, ev), cancel=job['cancel'].is_set, gpu=self.gpu(),
                      app='nlm')
            self._note_installed(job['dir'], job['shared'], job['variant'])
            with self.lock:
                job.update(state='done', stage='done', progress=1.0, endedAt=time.time())
        except Exception as e:   # noqa: BLE001  （どの失敗も種類にして状態へ）
            kind = kind_of(e) if isinstance(e, t.SepInstallError) else 'failed'
            with self.lock:
                job.update(state='error', error=kind, detail=_text(e) if isinstance(e, t.SepInstallError) else hide_home(f'{type(e).__name__}: {e}')[:500],
                           hint=_hint(e) if isinstance(e, t.SepInstallError) else None, endedAt=time.time())

    def cancel(self):
        """入れている途中なら止める（次の区切り・pip と確かめの子のプロセスも止める。取った所までは残り、次は続きから）"""
        with self.lock:
            if self._installing():
                self.job['cancel'].set()
        return {'ok': True}

    def wait(self, timeout=None):
        """入れる仕事が終わるまで待つ（テスト・道具用）→ 仕事の状態"""
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            with self.lock:
                if not self._installing():
                    return self._job_view()
            if end is not None and time.monotonic() > end:
                return self._job_view()
            time.sleep(0.05)

    def remove(self):
        """今使うパックを消す（sep_install.remove＝道具が作った物だけ・ANP と共通の物でも）。入れている・分けている・消している間は busy・
        ほかのアプリが使っている間は pack-busy。案内ファイルがそこを指していれば消す（ANP の設定は書かない）"""
        t = _tool()
        d, shared = self._pick()
        with self.lock:
            if self._installing() or self.using or self.removing:
                raise SepError('busy')
            self.removing = True
            self._rm = (d, shared)
        try:
            if t.lock_holder(d):
                raise SepError('pack-busy')
            t.remove(d, app='nlm')
        except t.SepInstallError as e:
            raise SepError(kind_of(e), _text(e))
        except OSError as e:
            raise SepError('remove-failed', e)
        finally:
            with self.lock:
                self.removing = False
                self._rm = None
        if not self.fixed:
            try:
                t.drop_pointer(self._sdir(), d)
            except OSError:
                pass
        with self.lock:
            self.job = None
        return self.status()

    # ---- 分ける（stems.separator() の口） ----

    def separator_fn(self):
        """入れたパックで分ける関数（stems.separator の形）か None（入っていない・入れている・消している）"""
        with self.lock:
            if self._installing() or self.removing:
                return None
        try:
            d, _ = self._pick()
            if not _tool().check(d)['ok']:
                return None
        except Exception:   # noqa: BLE001
            return None
        return self.separate

    def script(self):
        """分ける台本（separator/separate.py・exe では _internal/separator/）"""
        return os.path.join(os.path.dirname(os.path.abspath(_tool().__file__)), 'separate.py')

    def _cmd(self, src, out, d=None):
        t = _tool()
        d = d or self.root
        inst = _read_json(os.path.join(d, 'installed.json')) or {}
        ver = inst.get('verify') if isinstance(inst.get('verify'), dict) else {}
        cpu = inst.get('variant') == 'cpu' or not ver.get('cuda')   # CPU で動く時は ずらす回数 1（ANP と同じ・4 分の曲で約 5 分）
        return [str(t.python_exe(d)), '-I', self.script(), str(src), '--out', str(out)] + (['--shifts', '1'] if cpu else [])

    def _env(self, d=None):
        """子の環境: sep_install.run_env（HF_HOME＝パックの中・HF_HUB_OFFLINE=1・ほかの Python の設定と exe（PyInstaller）・NLM の
        環境変数を除く）＋ 出す文は英語（NLM_SEP_LANG=en＝進み具合の行を読む）"""
        env = _tool().run_env(d or self.root, os.environ)
        env['NLM_SEP_LANG'] = 'en'
        return env

    def _wait_lock(self, d, progress):
        """パックの鍵を取る（ほかのアプリが入れている・消している・分けている間は待つ）→ 取った PackLock。待つ間は progress.step('wait')
        （打点の仕事の段＝画面は「ほかのアプリを待っています」）と progress(0) で取り消しを確かめる（取り消しの例外はそのまま上へ）。
        前からの install.lock（鍵を知らない版の道具が入れている）も待つ"""
        t = _tool()
        step = getattr(progress, 'step', None)
        lk, waited = t.PackLock(d), False
        while True:
            if lk.acquire('separate', 'nlm'):
                if not t.install_holder(d):   # 鍵は取れたが、鍵を知らない版の道具がまだ入れている（install.lock）
                    break
                lk.release()
            if not waited:
                waited = True
                if callable(step):
                    step('wait')
            progress(0.0)
            time.sleep(WAIT_POLL)
        if waited and callable(step):
            step('separate')
        return lk

    def separate(self, src, out_dir, progress):
        """src を分けて out_dir に vocals・drums・bass・other の .flac と separate.json を書く（別のプロセス・stems.separator の約束）。
        progress は 0.25 秒ごと（出力が無い間も）に呼び、取り消しの例外はそのまま上へ（その前に子のプロセスの木を止める）。
        先にパックの鍵を取る（ほかのアプリが使っていれば待つ）。待っている間にパックが消された・使えなくなったら SeparateError（gone）"""
        from . import stems
        t = _tool()
        with self.lock:
            if self._installing() or self.removing:
                raise stems.SeparateError('the separator pack is being installed or removed')
            self.using += 1
        lk = None
        try:
            d, _ = self._pick()
            lk = self._wait_lock(d, progress)
            if not t.check(d)['ok']:
                raise stems.SeparateError('the separator pack was removed or changed by another app', gone=True)
            script = self.script()
            if not os.path.isfile(script):
                raise stems.SeparateError('separate.py not found')
            p = t._popen(self._cmd(src, out_dir, d), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=self._env(d), cwd=d)
            lines = queue.Queue()

            def read():   # \r（同じ行の書き直し）も行の区切り
                dec, buf = codecs.getincrementaldecoder('utf-8')('replace'), ''
                try:
                    while True:
                        b = p.stdout.read1(4096)
                        if not b:
                            break
                        parts = re.split(r'[\r\n]', buf + dec.decode(b))
                        buf = parts.pop()
                        for x in parts:
                            lines.put(x)
                    rest = buf + dec.decode(b'', final=True)
                    if rest:
                        lines.put(rest)
                except (OSError, ValueError):
                    pass
                finally:
                    lines.put(None)
            threading.Thread(target=read, name='nlm-sep-read', daemon=True).start()
            tail, frac = collections.deque(maxlen=30), 0.0
            try:
                progress(frac)
                while True:
                    try:
                        ln = lines.get(timeout=0.25)
                    except queue.Empty:
                        progress(frac)   # 出力が無い間（モデルを読む等）も取り消しを確かめる
                        continue
                    if ln is None:
                        break
                    ln = ln.strip()
                    if not ln:
                        continue
                    tail.append(ln)
                    m = _PCT.search(ln)
                    if m:
                        frac = max(frac, min(99, int(m.group(1))) / 100 * 0.95)
                    elif ln.startswith('Writing'):
                        frac = max(frac, 0.96)
                    progress(frac)
                rc = p.wait()
            except BaseException:
                _kill_tree(p)
                raise
            if rc != 0:
                raise stems.SeparateError('\n'.join(tail)[-500:] or f'exit {rc}')
            progress(1.0)
        finally:
            if lk is not None:
                lk.release()
            with self.lock:
                self.using -= 1


# ---- この起動のパック（serve.py が use で決める・stems.separator() が使う） ----

_PACK = None


def use(pack):
    global _PACK
    _PACK = pack


def current():
    return _PACK


def separator():
    """入れたパックで分ける関数か None（stems.separator の中から呼ぶ）"""
    p = _PACK
    return p.separator_fn() if p is not None else None
