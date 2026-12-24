"""打点の分ける部品の入れ口（separator/sep_install.py＝MIT・song_analysis/sep_pack.py・serve.py の /__separator/*）と、入れた部品で分ける所
（stems.separator() の選び方・別のプロセス・進み具合・取り消しで子の木ごと止める・子の環境）。ネットへは出ない（このPCの偽のサーバー・
偽の一覧）。本物の部品で入れて分けた確かめは手で（docs/開発メモ/打点.md「本物で確かめた事」）"""
import ast
import errno
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H  # noqa: E402
import sep_helpers as S  # noqa: E402

T = S.T
ROOT = H.ROOT


def _pack(root, **kw):
    """テストの SepPack（案内ファイル・ANP の設定は root の隣の一時の物＝テストごとに別・利用者の本物は読まない）"""
    from song_analysis import sep_pack
    base = os.path.dirname(os.path.abspath(root))
    kw.setdefault('shared', os.path.join(base, 'sep-shared'))
    kw.setdefault('anp_config', os.path.join(base, 'anp', 'config.json'))
    p = sep_pack.SepPack(root, no_net=True, **kw)
    p._gpu = dict(S.CPU_GPU)
    return p


def _err(fn):
    from song_analysis import sep_pack
    try:
        fn()
    except sep_pack.SepError as e:
        return e.code
    return None


def _real_python():
    """止めて確かめる・鍵を持つ子のプロセスを起こす Python。venv の python.exe は本物の Python を子として起こす中継ぎ＝それで起こすと
    「テスト → 中継ぎ → 本物の Python」の孫ができ、PID が違い、止めても孫が残って鍵を持ち続け得る（ANP で起きた）＝もとの Python を直に
    （-I で動かす物は標準の部品だけを使う・本物のパックの python.exe も中継ぎではない）"""
    return getattr(sys, '_base_executable', None) or sys.executable


# ---- 一覧・道具の作り ----

def test_lock_list_shape(t):
    '''取る物の一覧: 埋め込み用の Python（www.python.org・3.14 系＝wheel の cp314 と合う）・3 種類の torch・PyPI の部品・pip・重み（Hugging Face の
    決めた版）が https の公式の置き場で、大きさと sha256 を持つ。確かめた組は最低の版を満たす。CPU 版は取る約 0.5GB・入れた後 約 1GB'''
    hosts = {'www.python.org', 'download.pytorch.org', 'files.pythonhosted.org'}
    probs = []
    for k, f in T.FILES.items():
        u = f['url']
        m = re.match(r'https://([^/]+)/', u)
        if not m or m[1] not in hosts:
            probs.append(f'{k}: 置き場 {u}')
        if not (isinstance(f['size'], int) and f['size'] > 0 and re.fullmatch(r'[0-9a-f]{64}', f['sha256'])):
            probs.append(f'{k}: 大きさ・指紋')
        if T.urllib.parse.unquote(u.rsplit('/', 1)[1]) != f['file']:
            probs.append(f'{k}: ファイルの名前 {f["file"]}')
    for w in T.WEIGHTS:
        if not (w['url'].startswith(f'https://huggingface.co/{T.HF_REPO}/resolve/{T.HF_REV}/') and w['size'] > 0
                and re.fullmatch(r'[0-9a-f]{64}', w['sha256'])):
            probs.append(f'重み {w["file"]}')
    t.eq(probs, [], '一覧の形')
    py = T.FILES['python']
    t.eq((py['version'], py['file'], tuple(int(x) for x in py['version'].split('.')[:2])),
         (T.PY_EMBED, f'python-{T.PY_EMBED}-embed-amd64.zip', T.PY_VER), '埋め込み用の Python')
    t.eq(sorted(k for k in T.FILES if k.startswith('torch-')), ['torch-cpu', 'torch-cu126', 'torch-cu128'], 'torch の種類')
    t.ok(all(f['file'].endswith(('-win_amd64.whl', '-none-any.whl')) and ('cp314' in f['file'] or 'abi3' in f['file'] or '-py' in f['file'])
             for k, f in T.FILES.items() if k != 'python'), 'wheel は Windows 64 ビット・cp314 で入る物')
    for name, lo in T.MIN_VERSIONS.items():
        f = next((f for k, f in T.FILES.items() if f['name'] == name), None)
        t.ok(f is not None and not T._ver_lt(f['version'], lo), f'確かめた組が最低の版を満たす: {name}')
    cpu = T.sizes('cpu')
    t.ok(0.4e9 < cpu['download'] < 0.6e9 and 0.8e9 < cpu['install'] < 1.3e9, f'CPU 版の大きさ {cpu}')
    t.ok(T.sizes('cu128')['install'] > 4e9, 'GPU 版は約 5GB')


def test_tool_is_mit_and_separate(t):
    '''separator/ の台本は MIT の表示を持ち、NLM の本体（GPLv3）のコードを読み込まない（separate.py が読むのは numpy・soundfile・torch・demucs と
    標準ライブラリだけ）。sep_pack.py は PyTorch を読み込まない'''
    local = {p.stem for p in ROOT.glob('*.py')} | {'song_analysis', 'separator', 'serve', 'app'}
    for name in ('sep_install.py', 'separate.py', '__init__.py'):
        src = (ROOT / 'separator' / name).read_text(encoding='utf-8')
        t.ok(src.startswith('# SPDX-License-Identifier: MIT'), f'{name}: MIT の表示')
        if name != '__init__.py':
            t.ok('Permission is hereby granted, free of charge' in src and 'Copyright (c) 2026 Auto Note Plotter contributors' in src,
                 f'{name}: MIT の本文と元の著作権の表示')
        mods = set()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                mods |= {a.name.split('.')[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and not node.level:
                mods.add((node.module or '').split('.')[0])
        t.eq(sorted(mods & local), [], f'{name}: 本体のコードを読み込まない')
    src = (ROOT / 'song_analysis' / 'sep_pack.py').read_text(encoding='utf-8')
    t.ok(not re.search(r'^\s*(import|from)\s+(torch|demucs)\b', src, re.M), 'sep_pack.py は PyTorch を読み込まない')


def test_error_keys_have_kinds(t):
    '''道具が上げるエラーの文のキーは、全部 sep_pack.KIND に種類がある（画面へは種類だけ）。種類の名前は決めた一覧の中'''
    from song_analysis import sep_pack
    src = (ROOT / 'separator' / 'sep_install.py').read_text(encoding='utf-8')
    raised = set(re.findall(r"(?:SepInstallError|Cancelled)\(Msg\('(sep\.[\w.]+)'", src))
    raised |= set(re.findall(r"return Msg\('(sep\.net\.\w+)'", src)) | {'sep.net.cut'}
    raised -= {'sep.err.plan'}   # 入れる前の確かめ＝中の問題の種類（kind_of）
    t.ok(len(raised) >= 15, f'キーを拾えていません {sorted(raised)}')
    t.eq(sorted(k for k in raised if k not in sep_pack.KIND), [], '種類の無いキー')
    kinds = {'net', 'net.cert', 'net.proxy', 'net.gone', 'disk-full', 'path-too-long', 'hash-mismatch', 'cancelled', 'busy', 'pack-busy', 'bad-variant',
             'python-failed', 'pip-failed', 'verify-failed', 'failed'}
    t.eq(sorted(set(sep_pack.KIND.values()) - kinds), [], '種類の名前（docs/開発メモ/打点.md の一覧）')
    e = T.SepInstallError(T.Msg('sep.err.plan', list=T.Join(' / ', [T.Msg('sep.plan.longPath', n=300), T.Msg('sep.plan.noSpace', drive='C:', need='1', free='0')])))
    t.eq(sep_pack.kind_of(e), 'path-too-long', '入れる前の確かめ＝最初の問題')
    try:
        raise T.SepInstallError(T.Msg('sep.err.unexpected', type='OSError', err='x', log='l')) from OSError(errno.ENOSPC, 'no space')
    except T.SepInstallError as e2:
        t.eq(sep_pack.kind_of(e2), 'disk-full', '思わぬエラーの元が空き容量')
    t.eq(sep_pack.kind_of(T.Cancelled(T.Msg('sep.cancelled'))), 'cancelled', '取り消し')


def test_child_env_clean(t):
    '''子のプロセスの環境: ほかの Python・pip の設定と、exe（PyInstaller）・NLM の環境変数を渡さない（言語の NLM_SEP_LANG は残す）。
    分ける時は HF_HOME＝パックの中・HF_HUB_OFFLINE=1'''
    base = {'PATH': 'p', '_PYI_APPLICATION_HOME_DIR': 'x', 'PYINSTALLER_RESET_ENVIRONMENT': '1', '_MEIPASS2': 'm', 'NLM_DATA_DIR': 'd',
            'NLM_SEP_LANG': 'ja', 'PIP_INDEX_URL': 'u', 'PYTHONPATH': 'q', 'VIRTUAL_ENV': 'v', 'FOO': 'bar'}
    env = T._clean_env(base)
    t.eq(sorted(k for k in base if k in env), ['FOO', 'NLM_SEP_LANG', 'PATH'], '残す物')
    with tempfile.TemporaryDirectory() as td:
        run = T.run_env(td, base)
        t.eq((run['HF_HOME'], run['HF_HUB_OFFLINE'], 'NLM_DATA_DIR' in run), (str(Path(td).resolve() / 'hf'), '1', False), '分ける時の環境')


# ---- GPU の見分け ----

def test_gpu_choose(t):
    '''GPU の見分け（NVML → nvidia-smi）: 無い・メモリ 3GB 未満・古い世代・ドライバーの版が分からない → CPU 版、新しいドライバーと RTX 20 以降 →
    CUDA 12.8 版、古い世代・古いドライバー（12.6 まで）→ 12.6 版、もっと古いドライバー → CPU 版。ドライバーの版から CUDA の版を見積もる'''
    def g(cc=(8, 9), mem=12 << 30, name='G'):
        return {'name': name, 'cc': cc, 'mem': mem}

    def ch(info):
        v, why = T._choose(info)
        return v, why.key.rsplit('.', 1)[1]
    t.eq(ch(None), ('cpu', 'none'), 'GPU なし')
    t.eq(ch({'driver': '600.0', 'cuda': (13, 0), 'gpus': [g(mem=2 << 30)]}), ('cpu', 'lowMem'), 'メモリ 2GB')
    t.eq(ch({'driver': '600.0', 'cuda': (13, 0), 'gpus': [g(cc=(3, 5))]}), ('cpu', 'old'), '古い世代')
    t.eq(ch({'driver': None, 'cuda': None, 'gpus': [g()]}), ('cpu', 'noDriver'), 'ドライバーの版が分からない')
    t.eq(ch({'driver': '600.0', 'cuda': (13, 0), 'gpus': [g()]}), ('cu128', 'cu128'), 'RTX 40')
    t.eq(ch({'driver': '575.1', 'cuda': None, 'gpus': [g()]}), ('cu128', 'cu128'), 'ドライバーの版から CUDA 12.8')
    t.eq(ch({'driver': '600.0', 'cuda': (12, 8), 'gpus': [g(cc=(6, 1))]}), ('cu126', 'cu126gen'), 'GTX 10（12.8 版が対応しない世代）')
    t.eq(ch({'driver': '561.0', 'cuda': (12, 6), 'gpus': [g()]}), ('cu126', 'cu126drv'), 'ドライバーが 12.6 まで')
    t.eq(ch({'driver': '531.0', 'cuda': (12, 1), 'gpus': [g()]}), ('cpu', 'oldDriver'), '古いドライバー')
    t.eq(ch({'driver': '600.0', 'cuda': (13, 0), 'gpus': [g(cc=(6, 1), mem=4 << 30), g(cc=(8, 6), mem=8 << 30, name='B')]})[0], 'cu128',
         '何枚かあれば新しい方')
    saved = T._nvml, T._smi
    try:
        T._nvml, T._smi = (lambda: None), (lambda: {'driver': '600.0', 'cuda': (13, 0), 'gpus': [g(name='S')]})
        r = T.detect_gpu()
        t.eq((r['nvidia'], r['name'], r['variant'], r['how'], r['cc'], r['cuda']), (True, 'S', 'cu128', 'nvidia-smi', '8.9', '13.0'), 'NVML が無ければ nvidia-smi')
        T._smi = lambda: None
        r = T.detect_gpu()
        t.eq((r['nvidia'], r['variant'], r['how'], r['why'].key), (False, 'cpu', None, 'sep.gpu.none'), 'どちらも無い')
    finally:
        T._nvml, T._smi = saved
    with tempfile.TemporaryDirectory() as td:
        p = _pack(os.path.join(td, 'pack'))
        t.eq(_err(lambda: p.install('gpu')), 'no-gpu', 'GPU 版を頼んでも合う GPU が無い')
        t.eq(_err(lambda: p.install('cuda')), 'bad-variant', '知らない種類')
        p._gpu = dict(S.RTX_GPU)
        t.eq((p._resolve('auto'), p._resolve('gpu'), p._resolve('cpu')), ('cu128', 'cu128', 'cpu'), '自動・GPU・CPU')
        gv = p.status()['gpu']
        t.eq((gv['recommend'], gv['reason'], gv['name'], gv['how']), ('cu128', 'cu128', 'Fake RTX', 'nvml'), '状態の GPU の見分け')


# ---- 入れる・続き・指紋・空き・取り消し・消す ----

def test_install_check_remove(t):
    '''入れる（偽の置き場から）: 埋め込み用の Python を取って展開し（._pth をパック用に）、部品・重みを指紋を確かめてから入れ、入れ終わった印を書き、
    取った物は消す。状態は「入っている」・種類 cpu。分ける関数が出る。消すと道具の作った物だけ消える（ほかの物は残す）'''
    from song_analysis import sep_pack
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, gpu=S.CPU_GPU):
            root = os.path.join(td, 'pack')
            p = _pack(root)
            st = p.install('auto')
            t.eq((st['busy']['installing'], st['job']['variant']), (True, 'cpu'), '始めた（すぐ返る・自動＝この PC では CPU 版）')
            j = S.wait_job(p)
            t.eq((j['state'], j['error'], j['progress'], j['stage']), ('done', None, 1.0, 'done'), f'入れ終わった {j}')
            st = p.status()
            t.eq((st['installed'], st['stage'], st['variant'], st['pack']['variant'], st['pack']['torch'], st['pack']['device'], st['missing']),
                 (True, 'none', 'cpu', 'cpu', T.FILES['torch-cpu']['version'], 'cpu', []), '状態')
            py = Path(root, 'python')
            t.eq((py.joinpath('python.exe').is_file(), sorted(x.name for x in py.glob('*._pth')),
                  py.joinpath('python314._pth').read_text(encoding='utf-8').splitlines()),
                 (True, ['python314._pth'], ['python314.zip', '.', r'Lib\site-packages', 'import site']), '埋め込み用の Python と ._pth')
            t.eq(Path(root, 'downloads').exists(), False, '取った物は消す')
            t.ok(Path(root, 'hf', 'hub', 'models--adefossez--HTDemucs-ft', 'refs', 'main').read_text() == T.HF_REV, '重みの置き場の印')
            fn = p.separator_fn()
            t.ok(fn is not None and fn.__self__ is p, '分ける関数')
            st2 = p.install('cpu')
            S.wait_job(p)
            t.eq((p.status()['installed'], [x for x in srv.log if x[1]]), (True, []), 'もう入っている＝取り直さない')
            Path(root, 'mine.txt').write_text('keep')
            st = p.remove()
            t.eq((st['installed'], sorted(os.listdir(root))), (False, ['mine.txt']), '消す（ほかの物は残す）')
            os.remove(os.path.join(root, 'mine.txt'))
            p.remove()
            t.eq(os.path.exists(root), False, '空になったら置き場のフォルダも消す')
            t.eq(p.separator_fn(), None, '消した後は分けられない')
            del st2
    finally:
        srv.close()


def test_resume_cut_and_cancel(t):
    '''続きから: 途中で切れた取得は Range で続きを取る。取得の途中で取り消すと cancelled・取った所までと済んだ段は残り（状態の resume）、
    次に入れると続きから（Range）。入れている間は 2 つ目の入れる・消すは busy・分ける関数は出ない'''
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, torch_pad=3 << 20, gpu=S.CPU_GPU) as (files, _):
            root = os.path.join(td, 'pack')
            p = _pack(root)
            torch = srv.path(files['torch-cpu']['file'])
            srv.cut[torch] = 1 << 20
            p.install('cpu')
            j = S.wait_job(p)
            t.eq(j['state'], 'done', f'切れても続きを取って入れ終わる {j}')
            t.ok([r for path, r in srv.log if path == torch and r and r.startswith('bytes=')], f'Range で続き {[x for x in srv.log if x[0] == torch]}')
            p.remove()
            srv.log.clear()
            srv.slow[torch] = 0.03
            p.install('cpu')
            end = time.time() + 20
            while time.time() < end:
                part = Path(root, 'downloads', files['torch-cpu']['file'] + '.part')
                if part.exists() and part.stat().st_size >= (1 << 20):
                    break
                time.sleep(0.02)
            st = p.status()
            t.eq((st['busy']['installing'], _err(lambda: p.install('cpu')), _err(p.remove), p.separator_fn()), (True, 'busy', 'busy', None),
                 '入れている間')
            p.cancel()
            j = S.wait_job(p)
            t.eq((j['state'], j['error']), ('error', 'cancelled'), '取り消し')
            st = p.status()
            t.ok(st['resume'] and st['resume']['variant'] == 'cpu' and st['resume']['stage'] == 'download' and st['resume']['downloaded'] > 0,
                 f'続きから（取った量）{st["resume"]}')
            t.eq((st['installed'], st['job']['error']), (False, 'cancelled'), '入っていない')
            got = part.stat().st_size
            srv.slow.pop(torch)
            p.install('cpu')
            j = S.wait_job(p)
            t.eq(j['state'], 'done', '続きから入れ終わる')
            t.ok(any(path == torch and r == f'bytes={got}-' for path, r in srv.log), f'取った所から {got}')
            t.eq(sum(1 for path, r in srv.log if path == srv.path(files['python']['file'])), 1, '済んだ段（Python）は取り直さない')
    finally:
        srv.close()


def test_hash_disk_and_errors(t):
    '''指紋が違う → hash-mismatch（2 回取って合わなければ・入れない）。空きが足りない → disk-full（始める前に断る）・書く時に空きが尽きた →
    disk-full。NLM_NO_NET の時は一覧がこの PC の物でなければ net（ネットへ出ない）'''
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td:
            root = os.path.join(td, 'pack')
            with S.fake_tool(srv, bad=('lib-numpy',), gpu=S.CPU_GPU) as (files, _):
                p = _pack(root)
                p.install('cpu')
                j = S.wait_job(p)
                t.eq((j['state'], j['error'], p.status()['installed']), ('error', 'hash-mismatch', False), '指紋が違う')
                t.eq(sum(1 for path, _ in srv.log if path == srv.path(files['lib-numpy']['file'])), 2, '1 回だけ取り直す')
                saved = T._free_bytes
                T._free_bytes = lambda d: 1000
                try:
                    t.eq(_err(lambda: p.install('cpu')), 'disk-full', '空きが足りない')
                    t.eq(p.status()['variants']['cpu']['enough'], False, '状態にも出る')
                finally:
                    T._free_bytes = saved
            t.eq(_err(lambda: p.install('cpu')), 'net', '本物の一覧は NLM_NO_NET では取らない')

        class Resp:
            status, headers = 200, {}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                raise OSError(errno.ENOSPC, 'No space left on device')
        saved = T._open
        T._open = lambda *a, **k: Resp()
        try:
            with tempfile.TemporaryDirectory() as td:
                try:
                    T._download('http://127.0.0.1:9/x', Path(td, 'x.part'), 10, lambda n: None, None)
                    t.ok(False, '空きが尽きたのに気づかない')
                except T.SepInstallError as e:
                    from song_analysis import sep_pack
                    t.eq((e.args[0].key, sep_pack.kind_of(e)), ('sep.err.diskFull', 'disk-full'), '書く時に空きが尽きた')
        finally:
            T._open = saved
    finally:
        srv.close()


# ---- 分ける（入れたパックの Python で separate.py を別のプロセスで） ----

_FAKE_SEP = r'''
import json, os, subprocess, sys, time
out = sys.argv[sys.argv.index('--out') + 1]
info = {'argv': sys.argv[1:], 'env': {k: os.environ.get(k) for k in ('HF_HUB_OFFLINE', 'NLM_SEP_LANG', '_PYI_TEST', 'NLM_FOO', 'HF_HOME')}}
open(os.path.join(out, 'child.json'), 'w').write(json.dumps(info))
print('Preparing to separate (loading the components and the model htdemucs_ft)', flush=True)
mode = os.environ.get('FAKE_MODE', 'ok')
if mode == 'hang':   # 孫も本物の Python で（中継ぎの venv の python.exe で起こすと、確かめる PID と実際に動く物が違う）
    c = subprocess.Popen([getattr(sys, '_base_executable', None) or sys.executable, '-c', 'import time; time.sleep(60)'])
    open(os.path.join(out, 'pids.txt'), 'w').write(f'{os.getpid()} {c.pid}')
    time.sleep(60)
for pct in (10, 50, 99):
    sys.stdout.write(f'\rSeparating {pct}%, about 0:05 left (8 runs)')
    sys.stdout.flush()
    time.sleep(0.05)
sys.stdout.write('\rSeparating 100% (took 0:01)\nWriting the separated stems (vocals, drums, bass, other)\n')
src = os.environ.get('FAKE_STEMS')
for k in ('vocals', 'drums', 'bass', 'other'):
    data = open(os.path.join(src, k + '.flac'), 'rb').read() if src else b'x'
    open(os.path.join(out, k + '.flac'), 'wb').write(data)
open(os.path.join(out, 'separate.json'), 'w').write(json.dumps({'model': 'htdemucs_ft'}))
print(json.dumps({'took': 0.1}))
sys.exit(3 if mode == 'fail' else 0)
'''


class _Env:
    def __init__(self, **kw):
        self.kw, self.old = kw, {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.old[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _installed_pack(t, srv, td, cuda=False):
    """偽の置き場から入れたパック（分ける所のテスト用）"""
    p = _pack(os.path.join(td, 'pack'))
    if cuda:
        p._gpu = dict(S.RTX_GPU)
    p.install('auto')
    j = S.wait_job(p)
    assert j['state'] == 'done', j
    return p


def test_separate_process(t):
    '''分ける: パックの Python で separate.py を別のプロセスで動かす（-I・CPU の時は --shifts 1・GPU で動く時は付けない）。子の環境に exe・NLM の
    環境変数を渡さず HF_HUB_OFFLINE=1・NLM_SEP_LANG=en。行（\\r 区切りも）の「Separating NN%」を進み具合に。失敗は SeparateError（出力の終わり）。
    取り消しは子のプロセスの木ごと止める（出力が無い間も）'''
    from song_analysis import stems as ST
    srv = S.FakeServer()
    saved_py = T.python_exe
    try:
        for cuda in (False, True):
            with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, cuda=cuda):
                p = _installed_pack(t, srv, td, cuda=cuda)
                script = Path(td, 'fake_separate.py')
                script.write_text(_FAKE_SEP, encoding='utf-8')
                T.python_exe = lambda d: Path(_real_python())   # パックの python.exe の代わり（本物も中継ぎではない＝子の木が実際と同じ形）
                p.script = lambda: str(script)
                out = Path(td, 'out')
                out.mkdir()
                seen = []
                with _Env(_PYI_TEST='1', NLM_FOO='x'):
                    p.separate(str(script), str(out), seen.append)
                info = json.loads(out.joinpath('child.json').read_text())
                t.eq((info['argv'][0], info['argv'][1:3], '--shifts' in info['argv']), (str(script), ['--out', str(out)], not cuda),
                     f'コマンド（cuda={cuda}）{info["argv"]}')
                if not cuda:
                    t.eq(info['argv'][-2:], ['--shifts', '1'], 'CPU はずらす回数 1')
                    t.eq(info['env'], {'HF_HUB_OFFLINE': '1', 'NLM_SEP_LANG': 'en', '_PYI_TEST': None, 'NLM_FOO': None,
                                       'HF_HOME': str(Path(p.root).resolve() / 'hf')}, '子の環境')
                    t.ok(0.095 in seen and 0.475 in seen and 0.96 in seen and seen[-1] == 1.0 and seen == sorted(seen), f'進み具合 {seen}')
                    t.eq(sorted(os.listdir(out)), ['bass.flac', 'child.json', 'drums.flac', 'other.flac', 'separate.json', 'vocals.flac'], '出力')
                    with _Env(FAKE_MODE='fail'):
                        try:
                            p.separate(str(script), str(out), lambda f: None)
                            t.ok(False, '失敗に気づかない')
                        except ST.SeparateError as e:
                            t.ok('Writing the separated stems' in e.detail, f'出力の終わり {e.detail!r}')

                    class Stop(Exception):
                        pass

                    def stop(f):
                        if out.joinpath('pids.txt').exists():
                            raise Stop()
                    t0 = time.time()
                    with _Env(FAKE_MODE='hang'):
                        try:
                            p.separate(str(script), str(out), stop)
                            t.ok(False, '取り消しが通らない')
                        except Stop:
                            pass
                    pids = [int(x) for x in out.joinpath('pids.txt').read_text().split()]
                    time.sleep(0.3)
                    t.eq(([T._alive(x) for x in pids], time.time() - t0 < 20, p.using), ([False, False], True, 0), '子の木ごと止まる')
                T.python_exe = saved_py
    finally:
        T.python_exe = saved_py
        srv.close()


def test_separator_choice_and_onsets_job(t):
    '''分ける部品の口（stems.separator）: 入れたパックがあればそれ（入れている・入っていない間は無い）。開発用の道（NLM_DEV_SEPARATOR）が
    決めてあれば先・exe では使わずパック。打点の仕事が入れたパックで分けて（段 separate → detect → snap）最後まで通る'''
    from song_analysis import sep_pack, stems as ST, service as SV
    import test_onsets as TO   # 合成の分けた音・音源・目盛り（同じグループの部品）
    TO._np()
    srv = S.FakeServer()
    saved_pack, saved_py = sep_pack.current(), T.python_exe
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv), _Env(NLM_DEV_STEMS=None, NLM_DEV_SEPARATOR=None, NLM_DEV_SEPARATOR_SCRIPT=None):
            p = _pack(os.path.join(td, 'pack'))
            sep_pack.use(p)
            t.eq(ST.separator(), None, '入っていない')
            p.install('cpu')
            S.wait_job(p)
            fn = ST.separator()
            t.ok(getattr(fn, '__self__', None) is p, '入れたパック')
            dev = Path(td, 'dev.py')
            dev.write_text('print(1)', encoding='utf-8')
            with _Env(NLM_DEV_SEPARATOR=sys.executable, NLM_DEV_SEPARATOR_SCRIPT=str(dev)):
                t.ok(getattr(ST.separator(), 'func', None) is ST._run_dev, '開発用の道が先')
                sys.frozen = True
                try:
                    t.ok(getattr(ST.separator(), '__self__', None) is p, 'exe では開発用の道を使わない')
                finally:
                    del sys.frozen
            # 打点の仕事（分ける → 拾う → 寄せる）
            stems_src = Path(td, 'synth')
            stems_src.mkdir()
            TO.make_stems(str(stems_src), secs=8.0, sr=22050)
            script = Path(td, 'fake_separate.py')
            script.write_text(_FAKE_SEP, encoding='utf-8')
            T.python_exe = lambda d: Path(_real_python())
            p.script = lambda: str(script)
            svc = SV.AnalysisService(os.path.join(td, 'ana'))
            data = TO.wav_bytes(8.0, seed=505)
            import io
            aid = svc.store(io.BytesIO(data).read, len(data), 'wav')
            with _Env(FAKE_STEMS=str(stems_src)):
                job = svc.start_onsets(aid, TO.grid())
                end, steps, r = time.time() + 120, set(), None
                while time.time() < end:
                    r = svc.status(job)
                    steps.add(r.get('step'))
                    if r['state'] in ('done', 'error'):
                        break
                    time.sleep(0.02)
            t.eq((r['state'], r.get('error'), {'separate', 'detect', 'snap'} <= steps), ('done', None, True), f'打点の仕事 {r.get("detail")} {steps}')
            t.eq((r['result']['onsets']['sep'], sorted(r['result']['snap']['parts'])), ('htdemucs_ft', sorted(['kick', 'snare', 'hihat', 'other', 'bass', 'vocal'])),
                 '分けた部品の名前・種類')
            t.ok(ST.find_in(ST.stems_dir(svc.root, aid)), '分けた音の控え')
            p.job = {'state': 'running'}
            try:
                t.eq(ST.separator(), None, '入れている間は無い')
            finally:
                p.job = None
    finally:
        sep_pack.use(saved_pack)
        T.python_exe = saved_py
        srv.close()


# ---- API ----

def test_api_separator(t):
    '''API（/__separator/status・install・cancel・remove）: 状態の形・偽の置き場から入れる → 入っている → 消す。種類は auto・cpu・gpu だけ
    （ほかは bad-variant・合う GPU が無いのに gpu は no-gpu）・NLM_NO_NET の時は本物の一覧を取らない（net）・入れている間は busy・
    取り消しは cancelled。合言葉・X-NLM-Request が無ければ 403'''
    s = H.server()
    pack = s.serve.SEPARATOR
    t.eq((pack.root, pack.no_net), (os.path.join(s.data_dir, 'plugins', 'separator'), True), '置き場（データの plugins/separator）・ネットへ出ない')
    saved_gpu = pack._gpu
    pack._gpu = dict(S.CPU_GPU)
    srv = S.FakeServer()
    try:
        st, r = H.post_json('/__separator/status', {})
        keys = {'ok', 'dir', 'installed', 'stage', 'variant', 'missing', 'changes', 'updateBytes', 'resume', 'pack', 'warnings', 'gpu', 'free',
                'pathTooLong', 'variants', 'job', 'busy', 'shared', 'anpUses', 'others'}
        t.eq((st, set(r), r['installed'], r['missing'], sorted(r['variants'])), (200, keys, False, ['notYet'], ['cpu', 'cu126', 'cu128']), '状態の形')
        t.eq((r['shared'], r['anpUses'], r['others'], r['busy']['other']), (None, False, [], None), 'ANP と共通の物は無い')
        t.eq((os.path.normcase(pack.shared), os.path.normcase(pack.anp_config)),
             (os.path.normcase(os.path.join(s.data_dir, 'sep-shared')), os.path.normcase(os.path.join(s.data_dir, 'anp', 'config.json'))),
             'テストのサーバーは案内ファイル・ANP の設定を一時フォルダで（利用者の本物を読まない）')
        t.eq(H.post_json('/__separator/install', {'variant': 'cpu'})[1], {'ok': False, 'error': 'net'}, 'NLM_NO_NET＝本物の一覧は取らない')
        t.eq(H.post_json('/__separator/install', {'variant': 'x'})[1], {'ok': False, 'error': 'bad-variant'}, '知らない種類')
        t.eq(H.post_json('/__separator/install', {'variant': 'gpu'})[1], {'ok': False, 'error': 'no-gpu'}, '合う GPU が無い')
        t.eq(H.post_json('/__separator/install', [1])[1], {'ok': False, 'error': 'bad-request'}, '形が違う')
        with S.fake_tool(srv, torch_pad=2 << 20) as (files, _):
            torch = srv.path(files['torch-cpu']['file'])
            srv.slow[torch] = 0.03
            st, r = H.post_json('/__separator/install', {'variant': 'cpu'})
            t.eq((st, r['ok'], r['busy']['installing']), (200, True, True), '始める')
            t.eq(H.post_json('/__separator/install', {'variant': 'cpu'})[1], {'ok': False, 'error': 'busy'}, '入れている間')
            t.eq(H.post_json('/__separator/remove', {})[1], {'ok': False, 'error': 'busy'}, '入れている間は消さない')
            t.eq(H.post_json('/__separator/cancel', {})[1], {'ok': True}, '取り消す')
            j = S.wait_job(pack)
            t.eq(j['error'], 'cancelled', '取り消した')
            srv.slow.pop(torch)
            H.post_json('/__separator/install', {'variant': 'auto'})
            S.wait_job(pack)
            st, r = H.post_json('/__separator/status', {})
            t.eq((r['installed'], r['variant'], r['job']['state'], r['job']['progress'], r['pack']['variant']), (True, 'cpu', 'done', 1.0, 'cpu'), '入った')
            st, r = H.post_json('/__separator/remove', {})
            t.eq((r['ok'], r['installed'], os.path.exists(pack.root)), (True, False, False), '消した')
        for path in ('/__separator/status', '/__separator/install', '/__separator/cancel', '/__separator/remove'):
            st, _ = H.post_json(path, {}, token=False)
            t.eq(st, 403, path + ' 合言葉なし')
            st, _, _ = H.req('POST', path, body=b'{}')
            t.eq(st, 403, path + ' X-NLM-Request なし')
    finally:
        pack._gpu = saved_gpu
        srv.close()


# ---- ANP と共通の部品（案内ファイル・ANP の設定・鍵・2026-12-13・docs/開発メモ/打点.md「ANP と共通の部品」） ----

def _make_pack(t, srv, d, variant='cpu', gpu=None):
    """偽の置き場から d へ入れたパック（ほかのアプリが入れた物の代わり・fixed＝案内ファイルを書かない）"""
    from song_analysis import sep_pack
    p = sep_pack.SepPack(d, no_net=True, fixed=True)
    p._gpu = dict(gpu or S.CPU_GPU)
    p.install(variant)
    j = S.wait_job(p)
    assert j['state'] == 'done', j
    return d


def _anp_config(path, sep_dir, **more):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Path(path).write_text(json.dumps(dict(more, ui_prefs={'x': 1}, sep_dir=sep_dir), ensure_ascii=False), encoding='utf-8')


def _ptr(sdir):
    try:
        return json.loads(Path(sdir, 'pack.json').read_text(encoding='utf-8'))
    except OSError:
        return None


def _pick(p):
    d, sh = p._pick()
    return os.path.normcase(d), sh


def test_shared_pick_order(t):
    '''使うパックの順: NLM_SEPARATOR_DIR（fixed）はそこだけ → NLM の置き場に入れた・入れかけの物 → 案内ファイルの置き場のパック → ANP の設定の
    sep_dir のパック（案内ファイルが無ければ ANP の場所で書く）→ NLM の置き場。入れ終わったら案内ファイルを書く（ほかのパックを指す案内は
    上書きしない）・消したら案内がそこを指していれば消す。ANP の設定は書かない。状態に shared・anpUses・others（同じ部品のほかの置き場）'''
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, gpu=S.CPU_GPU):
            own, anp, other = (os.path.join(td, x) for x in ('nlm', 'anp-parts', 'other-pack'))
            sdir, cfg = os.path.join(td, 'shared'), os.path.join(td, 'anpcfg', 'config.json')
            nc = os.path.normcase
            p = _pack(own, shared=sdir, anp_config=cfg)
            t.eq((_pick(p), p.status()['others'], _ptr(sdir)), ((nc(own), None), [], None), '何も無い＝NLM の置き場')
            _make_pack(t, srv, anp)
            _anp_config(cfg, anp, work_dir=td)
            cfg_before = Path(cfg).read_bytes()
            st = p.status()
            t.eq((st['shared'], st['installed'], st['anpUses'], nc(st['dir'])), ({'app': 'anp', 'via': 'anp'}, True, True, nc(anp)),
                 'ANP の設定の sep_dir のパックを使う')
            t.eq(_pick(p), (nc(anp), {'app': 'anp', 'via': 'pointer'}), '次からは書いた案内ファイルで見つける')
            ptr = _ptr(sdir)
            t.eq((ptr['format'], nc(ptr['dir']), ptr['app'], ptr['variant']), (1, nc(anp), 'anp', 'cpu'), '案内ファイルが無ければ ANP の場所で書く')
            t.eq(Path(cfg).read_bytes(), cfg_before, 'ANP の設定は書かない')
            t.ok(getattr(p.separator_fn(), '__self__', None) is p, 'ANP のパックで分けられる')
            # 案内ファイルが先（ANP の設定より）
            _make_pack(t, srv, other)
            T.write_pointer(sdir, other, 'anp')
            st = p.status()
            t.eq((_pick(p), st['anpUses']), ((nc(other), {'app': 'anp', 'via': 'pointer'}), True), '案内ファイルの置き場が先')
            t.eq(sorted((o['app'], nc(o['dir']), o['mine']) for o in st['others']), [('anp', nc(anp), False)], 'ほかの置き場（ANP の設定の物）')
            T.write_pointer(sdir, other, 'zzz-app')
            t.eq((_pick(p)[1], p.status()['anpUses']), ({'app': 'other', 'via': 'pointer'}, False), '知らないアプリの名前は other（ANP の設定は別の置き場＝ANP はここを使っていない）')
            # fixed＝そこだけ（案内ファイル・ANP の設定を見ない・書かない）
            fx = _pack(os.path.join(td, 'fixed'), shared=sdir, anp_config=cfg, fixed=True)
            st = fx.status()
            t.eq((_pick(fx), st['others'], st['anpUses'], st['shared']), ((nc(os.path.join(td, 'fixed')), None), [], False, None), 'fixed はそこだけ')
            # NLM の置き場の入れかけ（state.json）が先（案内・ANP の設定のパックがあっても）
            os.makedirs(own)
            Path(own, 'state.json').write_text(json.dumps({'format': 1, 'variant': 'cpu', 'stages': {}}), encoding='utf-8')
            st = p.status()
            t.eq((_pick(p), st['installed'], st['shared']), ((nc(own), None), False, None), 'NLM の置き場の入れかけが先')
            t.eq(sorted((o['app'], nc(o['dir'])) for o in st['others']), sorted([('other', nc(other)), ('anp', nc(anp))]),
                 'ほかの置き場の部品（大きさつき）')
            t.ok(all(isinstance(o['size'], int) for o in st['others']), '大きさ（installed.json の size）')
            # NLM の置き場へ入れる → 案内はほかのパックを指したまま（上書きしない）
            p.install('cpu')
            S.wait_job(p)
            t.eq((nc(_ptr(sdir)['dir']), _ptr(sdir)['app']), (nc(other), 'zzz-app'), 'ほかのパックを指す案内は上書きしない')
            st = p.status()
            t.eq((_pick(p)[0], st['installed'], [nc(o['dir']) for o in st['others'] if o['mine']]), (nc(own), True, []), 'NLM のパックを使う')
            # 案内が古い（指す先が消えた）→ 入れ終わった時に NLM の置き場を書く
            import shutil
            shutil.rmtree(other)
            t.eq(T.read_pointer(sdir), None, '指す先にパックが無い案内は使わない')
            p.install('cpu')
            S.wait_job(p)
            t.eq((nc(_ptr(sdir)['dir']), _ptr(sdir)['app']), (nc(own), 'nlm'), '入れ終わったら NLM の置き場を書く（古い案内の代わり）')
            # 消す → 案内がそこを指していれば消す → 次は ANP の設定のパック
            p.remove()
            t.eq((_ptr(sdir), _pick(p)[0], os.path.exists(own)), (None, nc(anp), False), '消したら案内も消える・ANP のパックへ')
            # ANP のパックを NLM から消す（案内は ANP の場所＝書いた物も消える・ANP の設定はそのまま）
            T.write_pointer(sdir, anp, 'anp')
            st = p.remove()
            t.eq((_ptr(sdir), st['installed'], os.path.exists(anp), Path(cfg).read_bytes() == cfg_before, nc(st['dir'])),
                 (None, False, False, True, nc(own)), 'ANP のパックを消す（ANP の設定は書かない）')
    finally:
        srv.close()


def test_shared_untrusted(t):
    '''案内ファイル・ANP の設定はファイル由来＝信用しない: 壊れている・大きすぎる・形の版が違う・置き場が UNC・相対・\\\\?\\・パックの無い所・
    アプリの名前が変・入れかけ（installed.json が無い）は使わない（NLM の置き場のまま）。UNC は字面で断る（触らない）'''
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, gpu=S.CPU_GPU):
            own, sdir, cfg = os.path.join(td, 'nlm'), os.path.join(td, 'shared'), os.path.join(td, 'anp', 'config.json')
            good = _make_pack(t, srv, os.path.join(td, 'good'))
            half = os.path.join(td, 'half')
            os.makedirs(half)
            Path(half, 'state.json').write_text('{}', encoding='utf-8')
            empty = os.path.join(td, 'empty')
            os.makedirs(os.path.join(empty, 'python'))
            p = _pack(own, shared=sdir, anp_config=cfg)
            nc = os.path.normcase
            os.makedirs(sdir, exist_ok=True)
            bad = {
                '壊れた JSON': b'{"format": 1, "dir": ',
                '大きすぎる': json.dumps({'format': 1, 'dir': good, 'app': 'anp', 'pad': 'x' * 20000}).encode(),
                '形の版が 2': json.dumps({'format': 2, 'dir': good, 'app': 'anp'}).encode(),
                '形の版が true': json.dumps({'format': True, 'dir': good, 'app': 'anp'}).encode(),
                'UNC': json.dumps({'format': 1, 'dir': r'\\nlm-test-host\share\pack', 'app': 'anp'}).encode(),
                'デバイスパス': json.dumps({'format': 1, 'dir': '\\\\?\\' + good, 'app': 'anp'}).encode(),
                '相対': json.dumps({'format': 1, 'dir': 'good', 'app': 'anp'}).encode(),
                'パックが無い': json.dumps({'format': 1, 'dir': empty, 'app': 'anp'}).encode(),
                '入れかけ': json.dumps({'format': 1, 'dir': half, 'app': 'anp'}).encode(),
                'アプリの名前': json.dumps({'format': 1, 'dir': good, 'app': '<b>x</b>'}).encode(),
                '配列': json.dumps([good]).encode(),
            }
            for name, data in bad.items():
                Path(sdir, 'pack.json').write_bytes(data)
                t.eq((T.read_pointer(sdir), _pick(p)), (None, (nc(own), None)), f'案内ファイル: {name}')
            Path(sdir, 'pack.json').write_bytes(b'\xef\xbb\xbf' + json.dumps({'format': 1, 'dir': good, 'app': 'anp', 'extra': {'new': 1}}).encode())
            t.eq(_pick(p), (nc(good), {'app': 'anp', 'via': 'pointer'}), '頭に BOM・知らない項目は無視して読む')
            os.remove(os.path.join(sdir, 'pack.json'))
            p._ptr_tried = True   # ここからは ANP の設定だけを見る（案内ファイルを書かない）
            touched = []
            saved = T.is_pack

            def spy(d):
                touched.append(d)
                return saved(d)
            T.is_pack = spy
            try:
                for name, sep_dir in (('UNC', r'\\nlm-test-host\share\pack'), ('相対', 'good'), ('数', 5), ('入れかけ', half), ('パックが無い', empty)):
                    _anp_config(cfg, sep_dir)
                    t.eq((p._anp_dir() if name not in ('UNC', '相対', '数') else p._anp_dir() is None, _pick(p)),
                         (os.path.normpath(sep_dir) if name not in ('UNC', '相対', '数') else True, (nc(own), None)), f'ANP の設定: {name}')
                t.eq([x for x in touched if str(x).startswith('\\\\')], [], 'UNC には触らない（字面で断る）')
            finally:
                T.is_pack = saved
            Path(cfg).write_text('not json', encoding='utf-8')
            t.eq(p._anp_dir(), None, 'ANP の設定が壊れている')
            Path(cfg).write_text(json.dumps({'sep_dir': good, 'pad': 'x' * (3 << 20)}), encoding='utf-8')
            t.eq(p._anp_dir(), None, 'ANP の設定が大きすぎる')
            try:
                T.write_pointer(sdir, r'\\nlm-test-host\share\pack', 'anp')
                t.ok(False, 'UNC の案内を書けてしまう')
            except ValueError:
                pass
            t.eq(os.path.exists(os.path.join(sdir, 'pack.json')), False, '書かない')
    finally:
        srv.close()


def test_shared_anp_uses(t):
    '''状態の anpUses（ANP もこのパックを使っているか）は ANP の使う順（ANP の app/setup.py の sep_state）をなぞる: NLM の置き場のパックを
    案内ファイルが指し、ANP の設定の sep_dir に入れた・入れかけの物が無く（キーが無い・null・フォルダが無い・空・UNC や相対や数＝無い扱いで
    触らない）、入れかけ（sep_pending＝dict で dir が字）も無い → true。sep_dir に入れた・入れかけの物が無く、sep_pending の dir が NLM の置き場
    （字面で比べる・案内がどこを指しても）→ true。sep_dir に別のパック・入れかけがある・sep_pending の dir が別の置き場（UNC・相対・デバイスパスも
    ＝触らない）・ANP の設定が無い・壊れた・大きすぎる・配列・案内が無い・別のパックを指す・fixed → false。ANP の設定は書かない'''
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, gpu=S.CPU_GPU):
            own, sdir, cfg = os.path.join(td, 'nlm'), os.path.join(td, 'shared'), os.path.join(td, 'anpcfg', 'config.json')
            nc = os.path.normcase
            p = _pack(own, shared=sdir, anp_config=cfg)
            p.install('cpu')
            S.wait_job(p)
            t.eq((nc(_ptr(sdir)['dir']), _ptr(sdir)['app'], _pick(p)), (nc(own), 'nlm', (nc(own), None)), 'NLM の置き場に入れた・案内は NLM の置き場')
            last = {}

            def cfgw(data):
                os.makedirs(os.path.dirname(cfg), exist_ok=True)
                b = data if isinstance(data, bytes) else json.dumps(dict(data, ui_prefs={'x': 1}), ensure_ascii=False).encode('utf-8')
                Path(cfg).write_bytes(b)
                last['b'] = b

            def uses(want, name):
                got = p._anp_uses(*p._pick())
                after = Path(cfg).read_bytes() if os.path.exists(cfg) else None
                t.eq((got, after == last.get('b')), (want, True), f'{name}（ANP の設定は書かない）')
            # (e) ANP の設定が無い（ANP を入れていない）
            uses(False, 'ANP の設定が無い')
            t.eq(p.status()['anpUses'], False, '状態でも false')
            # (a) sep_dir が無い・null → ANP は案内で NLM のパックを使う
            cfgw({'work_dir': td})
            uses(True, 'sep_dir が無い')
            st = p.status()
            t.eq((st['anpUses'], st['shared'], nc(st['dir'])), (True, None, nc(own)), '状態でも true（使っているのは NLM の置き場の部品）')
            cfgw({'sep_dir': None, 'sep_pending': None})
            uses(True, 'sep_dir・sep_pending が null')
            cfgw(b'\xef\xbb\xbf' + json.dumps({'work_dir': td}).encode('utf-8'))
            uses(True, '頭に BOM の ANP の設定も読む')
            # (b) sep_dir に別のパック・入れかけ → ANP はそれを使う
            other = _make_pack(t, srv, os.path.join(td, 'other'))
            cfgw({'sep_dir': other})
            uses(False, 'sep_dir に別のパック')
            t.eq(p.status()['anpUses'], False, '状態でも false')
            half = os.path.join(td, 'half')
            os.makedirs(half)
            Path(half, 'state.json').write_text(json.dumps({'format': 1, 'variant': 'cpu', 'stages': {}}), encoding='utf-8')
            cfgw({'sep_dir': half})
            uses(False, 'sep_dir に入れかけ（state.json だけ）')
            # (c) sep_dir はあるが中身が無い（NLM から消した・ANP の作業フォルダを移した等）→ ANP は案内へ進む
            cfgw({'sep_dir': os.path.join(td, 'gone')})
            uses(True, 'sep_dir のフォルダが無い')
            empty = os.path.join(td, 'empty')
            os.makedirs(os.path.join(empty, 'python'))
            cfgw({'sep_dir': empty})
            uses(True, 'sep_dir のフォルダに印が無い')
            # (d) ANP の入れかけ（sep_pending）がある → ANP はその続き（dir が NLM の置き場なら使っている＝字面で比べる）
            for pend, want, name in (({'dir': os.path.join(td, 'pend'), 'variant': 'cpu'}, False, 'dict で dir が別の置き場'),
                                     ({'dir': ''}, False, 'dir が空の字（ANP も「ある」と読む）'),
                                     ({}, True, '{}＝無い'), ({'dir': 5}, True, 'dir が数＝無い'), ({'variant': 'cpu'}, True, 'dir が無い＝無い'),
                                     ('C:\\pend', True, '字＝無い'), ([{'dir': 'C:\\pend'}], True, '配列＝無い'),
                                     ({'dir': own, 'variant': 'cpu', 'shared': 'nlm'}, True, 'dir が NLM の置き場（ANP が NLM の部品を更新している途中で止まった）'),
                                     ({'dir': own.upper().replace('\\', '/') + '/', 'variant': 'cpu'}, True,
                                      'dir が NLM の置き場（大文字と小文字・区切り・末尾の区切りが違う）')):
                cfgw({'sep_pending': pend})
                uses(want, f'sep_pending: {name}')
            cfgw({'sep_dir': empty, 'sep_pending': {'dir': empty, 'variant': 'cpu'}})
            uses(False, '中身の無い sep_dir と入れかけ＝入れかけの続き')
            cfgw({'sep_dir': empty, 'sep_pending': {'dir': own, 'variant': 'cpu'}})
            uses(True, '中身の無い sep_dir と NLM の置き場の入れかけ＝入れかけの続き（NLM の置き場）')
            cfgw({'sep_dir': other, 'sep_pending': {'dir': own, 'variant': 'cpu'}})
            uses(False, 'sep_dir に別のパックと NLM の置き場の入れかけ＝sep_dir が先')
            T.write_pointer(sdir, other, 'nlm')
            cfgw({'sep_pending': {'dir': own, 'variant': 'cpu', 'shared': 'nlm'}})
            uses(True, '案内が別のパックを指しても、NLM の置き場の入れかけ＝入れかけが先')
            cfgw({'sep_pending': {'dir': other, 'variant': 'cpu'}})
            uses(False, '入れかけが別の置き場（案内も別のパック）')
            T.write_pointer(sdir, own, 'nlm')
            uses(False, '入れかけが別の置き場なら、案内が NLM の置き場を指しても使っていない')
            # (e) ANP の設定が読めない
            for name, data in (('壊れた JSON', b'{"sep_dir": '), ('配列', b'[{"sep_dir": null}]'), ('UTF-8 でない', b'{"a": "\xff"}'),
                               ('大きすぎる', json.dumps({'pad': 'x' * (3 << 20)}).encode('utf-8'))):
                cfgw(data)
                uses(False, f'ANP の設定: {name}')
            # UNC・相対・数の sep_dir は「無い」扱い（字面で断る＝触らない・UNC は触るだけで Windows の認証を送る）
            seen, saved = [], []
            for mod, name in ((os.path, 'isfile'), (os.path, 'isdir'), (os.path, 'exists'), (os, 'stat'), (T, 'is_pack')):
                f = getattr(mod, name)
                saved.append((mod, name, f))

                def spy(x, *a, _f=f, **k):
                    seen.append(str(x))
                    return _f(x, *a, **k)
                setattr(mod, name, spy)
            try:
                for name, sep_dir in (('UNC', r'\\nlm-test-host\share\pack'), ('相対', 'nlm-rel-pack'), ('数', 5)):
                    cfgw({'sep_dir': sep_dir})
                    uses(True, f'sep_dir が{name}＝無い扱い')
                # sep_pending の dir が UNC・相対・デバイスパス → ANP はその続き（NLM の置き場ではない）・触らない
                for name, pd in (('UNC', r'\\nlm-test-host\share\pack'), ('相対', 'nlm-rel-pack'), ('デバイスパス', '\\\\?\\' + own)):
                    cfgw({'sep_pending': {'dir': pd, 'variant': 'cpu'}})
                    uses(False, f'sep_pending の dir が{name}')
            finally:
                for mod, name, f in saved:
                    setattr(mod, name, f)
            t.ok(seen, '見張りが働いている（案内ファイルの置き場は見る）')
            t.eq([x for x in seen if x.startswith('\\\\') or 'nlm-rel-pack' in x], [], 'UNC・相対の sep_dir・sep_pending には触らない')
            # (f) 案内が無い・別のパックを指す → ANP は NLM のパックを使っていない
            cfgw({'work_dir': td})
            os.remove(os.path.join(sdir, 'pack.json'))
            uses(False, '案内ファイルが無い')
            T.write_pointer(sdir, other, 'nlm')
            uses(False, '案内ファイルが別のパックを指す')
            T.write_pointer(sdir, own, 'nlm')
            uses(True, '案内ファイルが NLM の置き場を指す（戻した）')
            # fixed は見ない（同じ置き場・同じ案内・同じ ANP の設定でも）
            fx = _pack(own, shared=sdir, anp_config=cfg, fixed=True)
            t.eq((fx._anp_uses(*fx._pick()), fx.status()['anpUses']), (False, False), 'fixed は false')
            t.eq(Path(cfg).read_bytes(), last['b'], 'ANP の設定は書かない（最後に）')
    finally:
        srv.close()


_HOLD = r'''
import sys
sys.path.insert(0, sys.argv[1])
from separator import sep_install as T
lk = T.PackLock(sys.argv[2])
print('held' if lk.acquire(sys.argv[3], 'anp') else 'busy', flush=True)
sys.stdin.readline()
'''


def _hold_other(d, what='separate'):
    """ほかのプロセス（ANP の代わり）がパックの鍵を持つ（止めると OS が外す）。本物の Python で起こす（_real_python・中継ぎの孫が鍵を持ち続けない）"""
    import subprocess
    pr = subprocess.Popen([_real_python(), '-I', '-c', _HOLD, str(ROOT), str(d), what], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    line = pr.stdout.readline().strip()
    assert line == 'held', line
    return pr


def _stop(pr):
    pr.kill()
    pr.wait(timeout=15)


def test_shared_lock(t):
    '''鍵（パックの use.lock・OS の鍵）: ほかのプロセスが持っている間は、状態に busy.other（アプリ・何をしているか）・入れる・消すは pack-busy
    （道具を直に呼んでも sep.err.packBusy）・分けるは待つ（打点の仕事の段 wait・取り消せる）。持ち主が落ちると OS が外す＝分けるが進む。
    前からの install.lock（鍵を知らない版の道具）が生きている間も同じ。自分が持っている鍵は「ほか」に数えない'''
    from song_analysis import stems as ST
    import threading
    srv = S.FakeServer()
    saved_py = T.python_exe
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, gpu=S.CPU_GPU):
            p = _installed_pack(t, srv, td)
            script = Path(td, 'fake_separate.py')
            script.write_text(_FAKE_SEP, encoding='utf-8')
            T.python_exe = lambda d: Path(_real_python())
            p.script = lambda: str(script)
            pr = _hold_other(p.root, 'separate')
            try:
                st = p.status()
                t.eq((st['busy']['other'], st['installed']), ({'app': 'anp', 'what': 'separate'}, True), '状態: ほかのアプリが使っている')
                t.eq((_err(lambda: p.install('cpu')), _err(p.remove)), ('pack-busy', 'pack-busy'), '入れる・消すは断る')
                try:
                    T.install(p.root, 'cpu', app='nlm')
                    t.ok(False, '道具が断らない')
                except T.SepInstallError as e:
                    from song_analysis import sep_pack
                    t.eq((e.args[0].key, sep_pack.kind_of(e), e.args[0].vars.get('app'), e.args[0].vars.get('what')),
                         ('sep.err.packBusy', 'pack-busy', 'anp', 'separate'), '道具を直に呼んでも断る（持ち主の様子つき）')
                t.ok(os.path.isfile(os.path.join(p.root, 'installed.json')), 'パックはそのまま')

                class Stop(Exception):
                    pass

                class Prog:
                    def __init__(self):
                        self.steps, self.stop, self.calls = [], False, 0

                    def __call__(self, f):
                        self.calls += 1
                        if self.stop:
                            raise Stop()

                    def step(self, name):
                        self.steps.append(name)
                # 待っている間に取り消す
                out = Path(td, 'out1')
                out.mkdir()
                prog, res = Prog(), {}

                def run():
                    try:
                        p.separate(str(script), str(out), prog)
                        res['r'] = 'done'
                    except Stop:
                        res['r'] = 'stopped'
                    except Exception as e:   # noqa: BLE001
                        res['r'] = repr(e)
                th = threading.Thread(target=run, daemon=True)
                th.start()
                end = time.time() + 10
                while time.time() < end and 'wait' not in prog.steps:
                    time.sleep(0.05)
                t.eq((prog.steps, p.status()['busy']['separating'], os.listdir(out)), (['wait'], 1, []), '待つ（段 wait・まだ分けない）')
                prog.stop = True
                th.join(10)
                t.eq((res.get('r'), p.using), ('stopped', 0), '待っている間に取り消せる')
                # 待っている間に持ち主が落ちる → OS が鍵を外す → 分ける
                out2 = Path(td, 'out2')
                out2.mkdir()
                prog, res = Prog(), {}
                out = out2
                th = threading.Thread(target=run, daemon=True)
                th.start()
                end = time.time() + 10
                while time.time() < end and 'wait' not in prog.steps:
                    time.sleep(0.05)
                _stop(pr)
                th.join(30)
                t.eq((res.get('r'), prog.steps, os.path.isfile(out2 / 'vocals.flac')), ('done', ['wait', 'separate'], True), '持ち主が落ちたら進む')
                t.eq((p.status()['busy']['other'], os.path.exists(os.path.join(p.root, 'use.lock'))), (None, False), '鍵は外れて残らない')
            finally:
                if pr.poll() is None:
                    _stop(pr)
            # 前からの install.lock（鍵を知らない版の道具が入れている）
            import subprocess
            alive = subprocess.Popen([_real_python(), '-I', '-c', 'import sys; sys.stdin.readline()'], stdin=subprocess.PIPE,
                                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))   # install.lock に書く PID＝動いている Python そのもの
            try:
                Path(p.root, 'install.lock').write_text(str(alive.pid))
                t.eq((p.status()['busy']['other'], _err(p.remove), _err(lambda: p.install('cpu'))),
                     ({'app': 'other', 'what': 'install'}, 'pack-busy', 'pack-busy'), 'install.lock を持つ生きたプロセス')
            finally:
                alive.kill()
                alive.wait(timeout=15)
            os.remove(os.path.join(p.root, 'install.lock'))
            # 自分の鍵は「ほか」に数えない（同じプロセスの別の口は取り合う）
            lk = T.PackLock(p.root)
            t.ok(lk.acquire('separate', 'nlm'), '取れる')
            t.eq((T.PackLock(p.root).acquire('install', 'nlm'), T.install_holder(p.root)), (False, None), '同じプロセスでも別の口は取り合う・install.lock は無い')
            lk.release()
            t.eq(T.lock_holder(p.root), None, '外した')
    finally:
        T.python_exe = saved_py
        srv.close()


def test_shared_python_patch(t):
    '''ANP のパック（埋め込み用の Python 3.14.10）: Python は 3.14（major.minor）だけを比べる＝patch の版が違っても「入っている」・おすすめの更新
    にもならない。種類の入れ替え（CPU → GPU）でもパックの Python は作り直さない（Python を取り直さない・3.14.10 のまま）'''
    srv = S.FakeServer()
    try:
        with tempfile.TemporaryDirectory() as td, S.fake_tool(srv, gpu=S.RTX_GPU, cuda=True) as (files, _):
            anp = _make_pack(t, srv, os.path.join(td, 'anp'))
            for name in ('installed.json', 'state.json'):
                f = Path(anp, name)
                o = json.loads(f.read_text(encoding='utf-8'))
                if name == 'installed.json':
                    o['python'] = '3.14.10'
                else:
                    o['stages']['python']['version'] = '3.14.10'
                f.write_text(json.dumps(o), encoding='utf-8')
            cfg = os.path.join(td, 'anpcfg', 'config.json')
            _anp_config(cfg, anp)
            p = _pack(os.path.join(td, 'nlm'), shared=os.path.join(td, 'shared'), anp_config=cfg)
            p._gpu = dict(S.RTX_GPU)
            st = p.status()
            t.eq((st['installed'], st['stage'], st['changes'], st['pack']['python'], st['shared']['app']), (True, 'none', [], '3.14.10', 'anp'),
                 'patch の版だけ違う Python は「入っている」')
            srv.log.clear()
            p.install('gpu')
            j = S.wait_job(p)
            st = p.status()
            t.eq((j['state'], st['pack']['variant'], st['pack']['python'], os.path.normcase(st['dir'])), ('done', 'cu128', '3.14.10', os.path.normcase(anp)),
                 '種類を入れ替えても Python はそのまま（ANP のパックの中で）')
            t.eq([x for x in srv.log if x[0] == srv.path(files['python']['file'])], [], 'Python を取り直さない')
            t.ok(not os.path.exists(os.path.join(td, 'nlm')), 'NLM の置き場には何も作らない')
    finally:
        srv.close()


def test_detail_hides_home(t):
    '''失敗の記録用の文（画面が「添えて知らせてください」と案内する）では、利用者のフォルダ＝Windows のユーザー名の入る所を伏せる（区切りの向き・二重の \\・大文字小文字の違いも）'''
    from song_analysis import sep_pack
    old = os.environ.get('USERPROFILE')
    os.environ['USERPROFILE'] = 'D:\\home\\Some One'
    try:
        h = sep_pack.hide_home
        for src, want in (('see D:\\home\\Some One\\NLM\\plugins\\x.log', 'see %USERPROFILE%\\NLM\\plugins\\x.log'),
                          ("OSError: 'd:\\\\HOME\\\\some one\\\\a.txt'", "OSError: '%USERPROFILE%\\\\a.txt'"),
                          ('D:/home/Some One/a D:\\home\\Some One', '%USERPROFILE%/a %USERPROFILE%'),
                          ('D:\\home\\Some Oneself\\a', 'D:\\home\\Some Oneself\\a'), ('E:\\NLM\\a', 'E:\\NLM\\a')):
            t.eq(h(src), want, src)
        t.eq(sep_pack.SepError('failed', 'D:\\home\\Some One\\' + 'x' * 600).detail[:15], '%USERPROFILE%\\x', '短く切る前に伏せる')
        t.eq(sep_pack._text(Exception('at D:\\home\\Some One\\b')), 'at %USERPROFILE%\\b', '道具のエラーの文')
    finally:
        if old is None:
            os.environ.pop('USERPROFILE', None)
        else:
            os.environ['USERPROFILE'] = old
