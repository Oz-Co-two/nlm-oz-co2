"""分けた音（歌・ドラム・ベース・その他）の波形の材料: 一定の間隔ごとの大きさの山（0〜255）。打点モードのラインの後ろに薄く描く
（serve.py の /__analysis/stemWave → 画面の js/onsets/stem-wave.js）。形・値の決め方・控えは docs/開発メモ/打点.md「分けた音の波形」。

- 間隔は元の音源の秒に固定（HOP＝打点の時刻の単位と同じ 128/22050 秒 ≒ 5.8ms）。目盛り（テンポ・無音追加・Music の配置）によらない＝画面が拍へ当てはめる。
  長い曲は MAX_BINS 以下になるまで 2 つずつまとめる（間隔が 2 倍・4 倍…になる）。
- 1 つの値＝その間の振幅（左右の大きい方）の最大。低い音の波の谷で値が落ちないように、山を HOLD 個だけ後ろへ延ばす（立ち上がりの位置は動かさない）。
- 高さはパートごとにそろえる（曲の中の大きい方から 0.5% の値＝255）。ほとんど鳴っていないパートの雑音を大きく見せないように、一番大きいパートの
  FLOOR 倍より小さい値では割らない。
- 音は少しずつ読む（長い曲でも全部をメモリに置かない）。分けた音のファイルは読むだけ（時刻を変えない＝控えの鍵）。

標準ライブラリだけで読み込める（numpy・soundfile は使う関数の中で読む＝serve.py の起動を遅くしない）。
"""
import base64
import binascii
import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor

from .stems import STEMS, src, src_ok

VER = 1              # 返す形の版（画面の js/onsets/stem-wave.js の VER と同じ値）
CALC = 1             # 値の決め方の版（決め方を変えたら上げる＝控えを作り直す）
HOP = (128, 22050)   # 1 つの間隔の秒＝128/22050（打点の時刻の単位 onset_snap.UNIT と同じ）
MAX_BINS = 131072    # 1 パートの値の数の上限（約 12 分 40 秒まではまとめない。答えは 4 パートで最大 約 700KB）
HOLD = 2             # 山を後ろへ延ばす数（3 つ＝約 17ms の最大＝29Hz までの低い音で谷ができない）
TOP_PCT = 99.5       # 255 にする値（パートの値の小さい方からの %）
FLOOR = 0.16         # 一番大きいパートに対する下限（約 −16dB。手元の 26 曲では、鳴っているパートは全部これより上）
SILENT = 1e-3        # 曲全体がこれ（−60dB）より小さければ、大きく見せない
BLOCK = 4096         # 1 回に読む間隔の数（約 24 秒）


def _peaks(path):
    """1 つのパートの、間隔ごとの振幅の最大（左右の大きい方・float32）"""
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(path) as f:
        sr, frames = int(f.samplerate), int(f.frames)
        n = max(0, -(-frames * HOP[1] // (sr * HOP[0])))
        out = np.zeros(n, np.float32)
        for j in range(0, n, BLOCK):
            e = np.arange(j, min(n, j + BLOCK) + 1, dtype=np.int64) * sr * HOP[0] // HOP[1]   # 間隔の境目（標本の番号）
            x = f.read(int(min(e[-1], frames) - e[0]), dtype='float32', always_2d=True)
            if not len(x):
                break
            m = np.abs(x[:, 0])
            for c in range(1, x.shape[1]):
                np.maximum(m, np.abs(x[:, c]), out=m)
            at = e[:-1] - e[0]
            at = at[at < len(m)]
            out[j:j + len(at)] = np.maximum.reduceat(m, at)
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


def _pool(a):
    """2 つずつの最大（端数はそのまま）"""
    import numpy as np
    return np.maximum.reduceat(a, np.arange(0, len(a), 2))


def make(paths, workers=1):
    """分けた音 {名前: ファイル} → (返す形, 読めなかったパートの名前)。返す形は {ver, hop: [a, b], n, parts: {名前: base64（n バイト・0〜255）}}。
    パートの長さが違えば一番長い物にそろえる（後ろは 0）"""
    import numpy as np
    names = [k for k in STEMS if k in paths]

    def one(k):
        try:
            return _peaks(paths[k])
        except (OSError, RuntimeError, ValueError):   # 壊れている・読んでいる間に消えた（soundfile のエラーは RuntimeError）
            return None
    with ThreadPoolExecutor(max(1, min(int(workers), len(names) or 1))) as ex:
        got = dict(zip(names, ex.map(one, names)))
    bad = [k for k in names if got[k] is None]
    pk = {k: v for k, v in got.items() if v is not None and len(v)}
    if not pk:
        return {'ver': VER, 'hop': list(HOP), 'n': 0, 'parts': {}}, bad
    n, mul = max(len(v) for v in pk.values()), 1
    for k, v in pk.items():
        v = np.concatenate([v, np.zeros(n - len(v), np.float32)])
        h = v.copy()
        for i in range(1, HOLD + 1):   # 立ち上がりはそのまま・山の後ろだけ延ばす
            np.maximum(h[i:], v[:-i], out=h[i:])
        pk[k] = h
    while n > MAX_BINS:
        pk = {k: _pool(v) for k, v in pk.items()}
        n, mul = (n + 1) // 2, mul * 2
    top = {k: float(np.percentile(v, TOP_PCT)) for k, v in pk.items()}
    low = max(max(top.values()) * FLOOR, SILENT)
    parts = {k: base64.b64encode(np.rint(np.minimum(1.0, v / max(top[k], low)) * 255).astype(np.uint8).tobytes()).decode('ascii')
             for k, v in pk.items()}
    return {'ver': VER, 'hop': [HOP[0] * mul, HOP[1]], 'n': n, 'parts': parts}, bad


def check(w):
    """控えから読んだ返す形を確かめる（壊れていれば None＝作り直す）"""
    try:
        hop, n, parts = w['hop'], w['n'], w['parts']
        if w['ver'] != VER or len(hop) != 2 or not all(type(v) is int and v > 0 for v in hop) or type(n) is not int or not 0 < n <= MAX_BINS:
            return None
        if not parts or any(k not in STEMS or len(base64.b64decode(v, validate=True)) != n for k, v in parts.items()):
            return None
        return {'ver': VER, 'hop': hop, 'n': n, 'parts': parts}
    except (KeyError, TypeError, ValueError, AttributeError, binascii.Error):
        return None


def load(path, found):
    """控え（{calc, src, wave}）を読む。分けた音（found＝{名前: ファイル}・無ければ None）がある時は、値の決め方の版と分けた音が同じ物だけ使う。
    分けた音が片付けで消えていれば、版が古くても使う（作り直す元が無い）。使えなければ None"""
    try:
        with open(path, encoding='utf-8') as f:
            c = json.load(f)
        if found and not (c.get('calc') == CALC and src_ok(c.get('src'), src(found))):
            return None
        return check(c.get('wave'))
    except (OSError, ValueError, AttributeError):
        return None


def save(path, wave, cur):
    """控える（一時ファイルから置き換え＝書きかけを読ませない）。書けなくてもよい（次に作り直す）"""
    tmp = '%s.%s.tmp' % (path[:-5], secrets.token_hex(4))
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'calc': CALC, 'src': cur, 'wave': wave}, f, separators=(',', ':'))
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
