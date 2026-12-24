"""打点の分ける部品の入れ口（separator/sep_install.py・song_analysis/sep_pack.py）のテストの部品: このPCの偽のサーバー（Range で続きから・
途中で切る・遅く送る・送った要求の記録）・偽の一覧（中身の小さい wheel・埋め込み用の Python の zip・重み）・重い所の差し替え
（パックの Python の版を見る・pip・入れた部品の確かめ＝本物の Python・PyTorch を動かさない）。本物は docs/開発メモ/打点.md「本物で確かめた事」。"""
import contextlib
import hashlib
import http.server
import io
import os
import sys
import tempfile
import threading
import time
import urllib.parse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from separator import sep_install as T  # noqa: E402

# このプロセスで作る SepPack が、利用者の本物の案内ファイル（<LOCALAPPDATA>/StemSeparatorPack）・ANP の設定を読まない・書かないように
# （unitpy_helpers.server() も同じ物を決める・テストは shared=・anp_config= で自分の一時フォルダを渡す）
_ISO = os.path.join(tempfile.gettempdir(), f'nlm_sep_iso_{os.getpid()}')
os.environ.setdefault('NLM_SEP_SHARED', os.path.join(_ISO, 'sep-shared'))
os.environ.setdefault('NLM_ANP_CONFIG', os.path.join(_ISO, 'anp', 'config.json'))


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self._serve(head=True)

    def do_GET(self):
        self._serve(head=False)

    def _serve(self, head):
        srv = self.server
        path = urllib.parse.unquote(self.path)
        rng = self.headers.get('Range')
        srv.log.append((path, rng))
        body = srv.files.get(path)
        if body is None:
            self.send_response(404)
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        start = 0
        if rng:
            start = int(rng.split('=', 1)[1].split('-', 1)[0])
            if start >= len(body):
                self.send_response(416)
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            self.send_response(206)
            self.send_header('Content-Range', f'bytes {start}-{len(body) - 1}/{len(body)}')
        else:
            self.send_response(200)
        part = body[start:]
        self.send_header('Content-Length', str(len(part)))
        self.end_headers()
        if head:
            return
        cut = srv.cut.pop(path, None)   # 1 回だけ途中で切る（送った数）
        if cut is not None:
            self.wfile.write(part[:cut])
            self.wfile.flush()
            self.close_connection = True
            return
        slow = srv.slow.get(path)
        step = 64 * 1024
        try:
            for i in range(0, len(part), step):
                self.wfile.write(part[i:i + step])
                if slow:
                    self.wfile.flush()
                    time.sleep(slow)
        except OSError:
            pass


class FakeServer:
    """このPCの偽のファイルの置き場（http://127.0.0.1:<番号>/f/<名前>）。files＝{パス: 中身}・cut＝{パス: 送る数（1 回だけ途中で切る）}・
    slow＝{パス: 64KB ごとに待つ秒}・log＝[(パス, Range)]"""

    def __init__(self):
        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
        self.httpd.daemon_threads = True
        self.httpd.files, self.httpd.cut, self.httpd.slow, self.httpd.log = {}, {}, {}, []
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.port = self.httpd.server_address[1]

    files = property(lambda self: self.httpd.files)
    cut = property(lambda self: self.httpd.cut)
    slow = property(lambda self: self.httpd.slow)
    log = property(lambda self: self.httpd.log)

    def put(self, name, data):
        self.httpd.files['/f/' + name] = data
        return f'http://127.0.0.1:{self.port}/f/{urllib.parse.quote(name)}'

    def path(self, name):
        return '/f/' + name

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def _zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, b in entries.items():
            z.writestr(n, b)
    return buf.getvalue()


# 部品ごとに入れる中身（check の KEY_FILES に当たる物）
_PKG_FILES = {
    'torch': {'torch/__init__.py': b'__version__ = "fake"\n', 'torch/lib/c10.dll': b'x', 'torch/lib/torch_cpu.dll': b'x', 'torch/lib/torch_cuda.dll': b'x'},
    'demucs': {'demucs/__init__.py': b'', 'demucs/api.py': b'# fake\n'},
    'numpy': {'numpy/__init__.py': b'# fake\n'},
    'soundfile': {'soundfile.py': b'# fake\n', '_soundfile_data/libsndfile.dll': b'x'},
}


def fake_wheel(name, version, pad=0):
    """中身の小さい wheel（dist-info の RECORD つき）。pad＝大きさを足す（遅く送る・途中で切るのに使う）"""
    top = T._norm(name)
    files = dict(_PKG_FILES.get(name) or {f'{top}/__init__.py': b'# fake\n'})
    if pad:
        files[f'{top}_pad.bin'] = os.urandom(pad)
    dist = f'{top}-{version}.dist-info'
    files[f'{dist}/METADATA'] = f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'.encode()
    files[f'{dist}/WHEEL'] = b'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n'
    files[f'{dist}/RECORD'] = ''.join(f'{n},,\n' for n in list(files) + [f'{dist}/RECORD']).encode()
    return _zip(files)


def fake_embed():
    """埋め込み用の Python の zip の形だけ（python.exe は動かない＝_py_version を差し替える）"""
    return _zip({'python.exe': b'MZ fake', 'python314.dll': b'x', 'python314.zip': _zip({'os.py': b''}),
                 'python314._pth': b'python314.zip\n.\n# import site\n', 'LICENSE.txt': b'PSF'})


def fake_lists(srv, torch_pad=0, bad=()):
    """偽の一覧 (FILES, WEIGHTS)。本物の一覧と同じ鍵・名前・版で、置き場は srv。bad＝指紋を違えておく鍵"""
    files = {}
    for k, f in T.FILES.items():
        if k == 'python':
            data = fake_embed()
        else:
            data = fake_wheel(f['name'], f['version'], pad=torch_pad if f['name'] == 'torch' else 0)
        url = srv.put(f['file'], data)
        sha = hashlib.sha256(data).hexdigest()
        files[k] = dict(f, url=url, size=len(data), sha256=('0' * 64 if k in bad else sha))
    weights = []
    for w in T.WEIGHTS:
        data = (w['file'] + ' fake weights\n').encode() * 50
        url = srv.put('w/' + w['file'], data)
        weights.append(dict(w, url=url, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
    return files, weights


def _fake_pip(d, files, rep, cancel, total_bytes, base_bytes, log):
    """pip の代わり: 取った wheel をそのまま site-packages へ展開する（RECORD・dist-info は wheel の物）"""
    site = T._site(d)
    site.mkdir(parents=True, exist_ok=True)
    for f in files:
        T._check_cancel(cancel)
        with zipfile.ZipFile(Path(d) / 'downloads' / f['file']) as z:
            z.extractall(site)
        rep('pip', min(total_bytes, T._du(site) - base_bytes), total_bytes, f['name'])


def _fake_verify(cuda=False):
    def verify(dir, log=None, cancel=None, timeout=900):
        T._check_cancel(cancel)
        inst_v = (T._read_json(Path(dir) / 'state.json') or {}).get('variant')
        warn = [T.Msg('sep.warn.noGpu')] if inst_v != 'cpu' and not cuda else []
        r = {'torch': T.FILES[f'torch-{inst_v}']['version'], 'cuda': cuda, 'finite': True, 'seconds': 0.1, 'warnings': warn,
             'warnings_data': [T.msg_data(w) for w in warn], 'ok': True}
        if cuda:
            r['gpu'] = 'Fake GPU'
        return r
    return verify


@contextlib.contextmanager
def fake_tool(srv, torch_pad=0, bad=(), cuda=False, gpu=None):
    """sep_install の一覧を偽の置き場の物に、重い所（Python の版を見る・pip・確かめ）を差し替える（抜けたら戻す）。gpu＝detect_gpu の答え"""
    saved = {k: getattr(T, k) for k in ('FILES', 'WEIGHTS', '_py_version', '_run_pip', 'verify', 'detect_gpu')}
    files, weights = fake_lists(srv, torch_pad=torch_pad, bad=bad)
    T.FILES, T.WEIGHTS = files, weights
    T._py_version = lambda py: (3, 14, 11, 64)
    T._run_pip = _fake_pip
    T.verify = _fake_verify(cuda)
    if gpu is not None:
        T.detect_gpu = lambda: dict(gpu)
    try:
        yield files, weights
    finally:
        for k, v in saved.items():
            setattr(T, k, v)


CPU_GPU = {'nvidia': False, 'name': None, 'driver': None, 'cuda': None, 'cc': None, 'mem': None, 'variant': 'cpu', 'why': T.Msg('sep.gpu.none'), 'how': None}
RTX_GPU = {'nvidia': True, 'name': 'Fake RTX', 'driver': '600.00', 'cuda': '13.0', 'cc': '8.9', 'mem': 12 << 30, 'variant': 'cu128',
           'why': T.Msg('sep.gpu.cu128', name='Fake RTX'), 'how': 'nvml'}


def wait_job(pack, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        j = pack.wait(0.2)
        if j and j['state'] != 'running':
            return j
    raise AssertionError(f'入れる仕事が {timeout} 秒で終わりません: {pack._job_view()}')
