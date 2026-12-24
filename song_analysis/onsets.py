"""打点を拾う（分けた音＝歌・ドラム・ベース・その他の 4 つの音のファイルから、ノーツを置くタイミングの候補）。規則と計算だけ（学習済みのモデルは使わない）。

元は Auto Note Plotter（同じ作者・別のリポジトリ nlm-automap）の automap/audio.py と automap/rhythm.py の打点の所（2026-12-13 に 1 回だけ移した。
**以後はここが正**＝ANP から写し直さない・ANP が後でこの形に合わせる）。NLM の一部として GPLv3 のみ（LICENSE）。
移した時に変えた所: 拾う所（ここ）と目盛りへ寄せる所（onset_snap.py）を分けた＝拾った結果は目盛り（BPM・無音追加・テンポパート・Music の配置）に
よらない元の音源の秒で持ち、目盛りが変わっても拾い直さない（ANP の控え onsets.json は BPM・無音追加を鍵にしていた）。計算そのものは同じ。

- ドラム: 帯域ごとの音の立ち上がり（対数の振幅の増え方の和＝スペクトルフラックス）の山。低い帯＝キック・中＝スネア・高い帯＝ハイハット。
- 歌: 1 音ずつの「歌の音符の表」（始まり・終わり・高さ・強さ）。音の高さは YIN（自己相関の一種）で測り、
  ①無声→有声になった所 ②子音などで音が立ち上がった所 ③高さが半音近く変わってそのまま続いた所、を音の区切りにする。
  声を重ねた所（サビのハモり・重ね録り・合唱）は高さが取れないので、大きさと立ち上がりで拾う（LAYER_*・HEAD）。
- ベース: 30〜400Hz の立ち上がりの山。その他の楽器: 150〜5000Hz の立ち上がりの山。

答えを変えない決まり: 行列の掛け算（@・np.dot・matmul 等）を使わない（numpy の BLAS はスレッドの数で答えの最後の桁が変わる・
tests/unit_py/test_onsets.py が見る）。4 つの音を同時に計算しても答えは同じ（同じ関数を同じ入力で）。
scipy.signal・soundfile は使う関数の中で読む（serve.py の起動を遅くしない）。
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

CALC = 2             # 拾い方の版（拾い方の決まりを変えたら上げる＝控えを作り直す・打点の形の calc）。拾う音符は ANP の打点の候補の版 7 と同じ。
                     # 2＝歌の音符ごとに立ち上がりの強さと谷の深さも残す（音符は 1 と同じ）
SR = 22050
HOP = 128            # 5.8ms（打点の時刻の単位＝onset_snap.UNIT）
NFFT = 1024
FPS = SR / HOP
VOCAL_HOP = 256      # 歌の高さを測る間（時刻は HOP の 2 倍＝打点の時刻の単位で割り切れる）
WEAK_DIP_DB = 3.0    # 前の音符と続いていて、区切りの谷がこれより浅い歌の音符＝位置があやふや（weak・寄せる時に 1/4 拍の位置に置かない）
STEMS = ('vocals', 'drums', 'bass', 'other')   # 分けた音の名前（ファイルの名前 <名前>.flac・.wav）


def load_mono(path, sr=SR):
    """分けた音を読み、モノラル・sr にする（float32）"""
    import soundfile as sf
    y, r = sf.read(str(path), dtype='float32', always_2d=True)
    y = y.mean(axis=1)
    if r != sr:
        from math import gcd
        from scipy import signal
        g = gcd(int(r), int(sr))
        y = signal.resample_poly(y, sr // g, int(r) // g).astype(np.float32)
    return y


def stft_mag(y):
    """振幅のスペクトログラム（コマ, 周波数）。コマ i の中心＝i×HOP の標本（頭に NFFT/2 の無音を足す）"""
    pad = np.concatenate([np.zeros(NFFT // 2, np.float32), y, np.zeros(NFFT // 2, np.float32)])
    win = np.hanning(NFFT).astype(np.float32)
    out = []
    fr = sliding_window_view(pad, NFFT)[::HOP]
    for i in range(0, len(fr), 4096):
        out.append(np.abs(np.fft.rfft(fr[i:i + 4096] * win, axis=1)).astype(np.float32))
    return np.concatenate(out)


def band_flux(mag, lo, hi, lag=2):
    """lo〜hi Hz の帯の、対数の振幅の増え方の和（音の立ち上がりの強さ・コマごと）"""
    f = np.fft.rfftfreq(NFFT, 1 / SR)
    m = np.log1p(100 * mag[:, (f >= lo) & (f < hi)])
    d = np.zeros(len(m), np.float32)
    d[lag:] = np.maximum(m[lag:] - m[:-lag], 0).sum(axis=1)
    return d


def pick_peaks(nov, *, gap=0.07, win=0.4, k=1.0, floor_pct=60, rel=0.1):
    """立ち上がりの強さの山（コマの番号, 強さ）。近くの平均＋k×ばらつき を越え、±gap 秒で一番大きく、全体の floor_pct 番目の値と、
    強い山（99 番目の値）の rel 倍より大きい物（一定の音の中のごく小さな揺れを拾わない）"""
    g = max(1, int(gap * FPS))
    w = max(3, int(win * FPS)) | 1
    ker = np.ones(w) / w
    mu = np.convolve(nov, ker, mode='same')
    sd = np.sqrt(np.maximum(np.convolve(nov ** 2, ker, mode='same') - mu ** 2, 0))
    floor = max(np.percentile(nov, floor_pct), rel * np.percentile(nov, 99))
    from scipy import signal   # 使う時まで読まない（serve.py の起動を遅くしない）
    mx = signal.order_filter(nov, np.ones(2 * g + 1), 2 * g)
    idx = np.where((nov >= mx) & (nov > mu + k * sd) & (nov > floor))[0]
    return idx, nov[idx]


def _norm(s):
    """山の強さ → 0〜1（曲全体のその音の強い方から 5% の強さ＝95 番目の値で 1。それより強い物も 1）"""
    if not len(s):
        return np.zeros(0)
    return np.minimum(1.0, s / (np.percentile(s, 95) + 1e-9))


def drum_onsets(path):
    """ドラムの音 → {kick, snare, hihat: (コマの番号, 強さ0〜1)}"""
    mag = stft_mag(load_mono(path))
    out = {}
    for name, lo, hi, k in (('kick', 30, 150, 1.0), ('snare', 180, 2500, 1.2), ('hihat', 6000, 11000, 1.0)):
        idx, s = pick_peaks(band_flux(mag, lo, hi), k=k)
        out[name] = (idx, _norm(s))
    return out


def bass_onsets(path):
    """ベースの音 → (コマの番号, 強さ0〜1)（30〜400Hz の立ち上がりの山）。低い音は立ち上がりがなまり、目盛りより遅れて出る
    ＝寄せる時に遅れを測って差し引く（onset_snap）"""
    idx, s = pick_peaks(band_flux(stft_mag(load_mono(path)), 30, 400), k=1.0)
    return idx, _norm(s)


def other_onsets(path):
    """その他の音（ギター等）→ (コマの番号, 強さ0〜1)（150〜5000Hz の立ち上がりの山）"""
    idx, s = pick_peaks(band_flux(stft_mag(load_mono(path)), 150, 5000), gap=0.08, k=1.2)
    return idx, _norm(s)


# ---- 歌 ----

def yin(y, fmin=80, fmax=1000, hop=VOCAL_HOP, W=512, thr=0.15):
    """YIN の高さ（Hz・0＝無声）と、有声らしさ（1−周期の崩れ）を hop ごとに。コマ i の中心＝i×hop の標本"""
    tmax = int(SR / fmin)
    tmin = int(SR / fmax)
    L = W + tmax   # W＝足し合わせる幅（一番長い周期より長く）
    pad = np.concatenate([np.zeros(L // 2, np.float32), y, np.zeros(L, np.float32)])
    fr = sliding_window_view(pad, L)[::hop]
    n = len(fr)
    f0 = np.zeros(n, np.float32)
    conf = np.zeros(n, np.float32)
    nfft = 1 << int(np.ceil(np.log2(L + W)))
    for a in range(0, n, 1024):
        x = fr[a:a + 1024].astype(np.float64)
        # d(τ) = Σ_{j<W} (x_j − x_{j+τ})² = e(0) + e(τ) − 2 r(τ)
        X = np.fft.rfft(x, nfft, axis=1)
        Wf = np.fft.rfft(x[:, :W], nfft, axis=1)
        r = np.fft.irfft(X * np.conj(Wf), nfft, axis=1)[:, :tmax + 1]
        cs = np.cumsum(np.concatenate([np.zeros((len(x), 1)), x ** 2], axis=1), axis=1)
        tau = np.arange(tmax + 1)
        e0 = cs[:, W] - cs[:, 0]
        et = cs[:, tau + W] - cs[:, tau]
        d = e0[:, None] + et - 2 * r
        d[:, 0] = 0
        cm = np.cumsum(d[:, 1:], axis=1) / np.arange(1, tmax + 1)
        dn = np.ones_like(d)
        dn[:, 1:] = d[:, 1:] / np.maximum(cm, 1e-12)
        seg = dn[:, tmin:]
        below = seg < thr
        first = np.where(below.any(axis=1), below.argmax(axis=1), seg.argmin(axis=1))
        # 谷の底まで進める
        rows = np.arange(len(seg))
        t = first.copy()
        for _ in range(8):
            nxt = np.minimum(t + 1, seg.shape[1] - 1)
            go = seg[rows, nxt] < seg[rows, t]
            if not go.any():
                break
            t = np.where(go, nxt, t)
        v = seg[rows, t]
        # 放物線で補間
        tl, tr = np.maximum(t - 1, 0), np.minimum(t + 1, seg.shape[1] - 1)
        a_, b_, c_ = seg[rows, tl], v, seg[rows, tr]
        den = a_ - 2 * b_ + c_
        sh = np.where(np.abs(den) > 1e-12, 0.5 * (a_ - c_) / np.where(np.abs(den) > 1e-12, den, 1), 0)
        period = t + tmin + np.clip(sh, -1, 1)
        f0[a:a + 1024] = SR / period
        conf[a:a + 1024] = 1 - np.clip(v, 0, 1)
    return f0, conf


def hz_to_midi(f):
    return 69 + 12 * np.log2(np.maximum(f, 1e-6) / 440.0)


# 重ねた歌（ハモり・重ね録り・合唱）の所: 声が重なると YIN の確かさが 0.6〜0.7 に落ちる。高さが取れたコマだけを「歌っている」とみると、
# サビの言葉が抜けるか、高さが取れるまで（1/4 拍ほど）遅れる。高さの取れた割合が低い所だけ、大きく鳴っているコマも歌っているとみて、
# そこでは立ち上がりがはっきりした所だけを音符の始まりにする（ANP で人の譜面 149 曲を比べて決めた値・docs/開発メモ/打点.md）
LAYER_SEC = 4.0      # 高さの取れた割合を測る窓（秒）
LAYER_SHARE = 0.6    # 窓の中の、鳴っているコマ（大きさ −20dB 以上）のうち高さの取れた割合がこれ未満なら「重ねた歌の所」
LAYER_CONF = 0.3     # 重ねた歌の所で、歌っているとみる高さの確かさの下限（ほかは voiced_conf）
LAYER_DB = 10.0      # 同じ: 大きさの下限（曲の歌の大きさ＝90 番目の値から、この dB 下まで）
HEAD = 0.6           # 同じ: 音符の始まりにする立ち上がりの強さ（前後 50ms の山÷曲の 99 番目の値）
HEAD_CONT = 0.9      # 同じ: 前の音と続いていて谷が浅い（HEAD_DIP_DB 未満）所の立ち上がりの強さ
HEAD_DIP_DB = 3.0    # 同じ: 谷が浅いとみる深さ（WEAK_DIP_DB と同じ）
HEAD_BACK = 0.1      # 同じ: 歌っているコマの始まりから、この秒数までの手前にはっきりした立ち上がりがあり、そこで大きさが HEAD_RISE_DB 以上
HEAD_RISE_DB = 20.0  # 上がるなら、そこから歌っているとみる（言葉の頭の子音・重ねた声の出だしは高さが取れない）


def vocal_notes(path, *, voiced_conf=0.75, min_note=0.06, jump=0.8, layered=True):
    """歌の音から [{b, e, midi, s, cont, dip, rise}]（b・e＝始まり・終わりのコマの番号（VOCAL_HOP ごと）・MIDI の高さ・強さ0〜1・
    前の音符と続いているか・区切りの谷の深さ dB・始まりの立ち上がりの強さ）。layered＝重ねた歌の所の言葉も拾う（上の説明）"""
    y = load_mono(path)
    hop = VOCAL_HOP
    fps = SR / hop
    f0, conf = yin(y, hop=hop)
    n = len(f0)
    # 音量（dB）。曲の中の歌の大きさに対して相対で見る
    fr = sliding_window_view(np.concatenate([np.zeros(512, np.float32), y, np.zeros(1024, np.float32)]), 1024)[::hop][:n]
    rms = np.sqrt((fr.astype(np.float64) ** 2).mean(axis=1))
    db = 20 * np.log10(rms + 1e-9)
    loud = np.percentile(db[db > -80], 90) if (db > -80).any() else -20
    in_range = (f0 >= 80) & (f0 <= 1000)
    raw = (conf >= voiced_conf) & (db > loud - 30) & in_range
    # 短い穴（30ms 未満）は埋め、短い有声（40ms 未満）は捨てる
    fill = lambda b: _open(_close(b, int(0.03 * fps)), int(0.04 * fps))   # noqa: E731
    voiced = fill(raw)   # 高さの取れたコマ
    sung = voiced        # 歌っているコマ（重ねた歌の所では、高さの取れない大きいコマも）
    if layered:
        act = db > loud - 20
        w = int(LAYER_SEC * fps) // 2
        low = _around(raw & act, w) < LAYER_SHARE * np.maximum(_around(act, w), 1)
        sung = fill(raw | (low & (conf >= LAYER_CONF) & (db > loud - LAYER_DB) & in_range)) | voiced
    # 子音などの立ち上がり（歌の音の 150〜5000Hz のフラックス）を hop 256 のコマへ
    mag = stft_mag(y)
    nov = band_flux(mag, 150, 5000)
    pk, _ = pick_peaks(nov, gap=0.08, k=1.2)
    on_t = pk / FPS
    nov_top = np.percentile(nov, 99) + 1e-9
    if layered:   # 重ねた歌の所の言葉の頭: 歌っているコマの手前のはっきりした立ち上がりから
        at = np.round(on_t * fps).astype(int)[nov[pk] >= HEAD * nov_top]
        for a in np.where(sung & ~np.r_[False, sung[:-1]])[0].tolist():
            i = next((int(x) for x in at[np.searchsorted(at, a - int(HEAD_BACK * fps)):np.searchsorted(at, a)]), None)
            if (i is not None and low[i] and not sung[i:a].any() and db[min(i + 3, a):a + 1].min() > loud - LAYER_DB
                    and db[i:i + 6].max() - db[max(0, i - 7):i + 1].min() >= HEAD_RISE_DB):
                sung[i:a] = True
    midi = np.where(voiced, hz_to_midi(f0), np.nan)
    sm = _nanmedian_filter(midi, 5)
    midi_all = np.where(sung, hz_to_midi(f0), np.nan)

    def rise(i):
        """コマ i の立ち上がりの強さ（前後 50ms の立ち上がりの山 ÷ 曲の 99 番目の値）"""
        c, r = int(round(i / fps * FPS)), int(0.05 * FPS)
        return nov[max(0, c - r):c + r + 1].max() / nov_top

    def head(i):
        """高さの取れない所のコマ i を音符の始まりにしてよいか（立ち上がりがはっきりしているか）"""
        return rise(i) >= (HEAD_CONT if i > 0 and sung[i - 1] and _dip(db, i, fps) < HEAD_DIP_DB else HEAD)

    bounds = set()
    # ① 有声の始まり（高さの取れない所で始まり、立ち上がりがはっきりしなければ、高さの取れた所から）
    vs = np.where(voiced & ~np.r_[False, voiced[:-1]])[0]
    if sung is voiced:
        bounds.update(vs.tolist())
    else:
        st = np.where(sung & ~np.r_[False, sung[:-1]])[0]
        en = np.where(sung & ~np.r_[sung[1:], False])[0] + 1
        for a, b in zip(st.tolist(), en.tolist()):
            if voiced[a] or head(a):
                bounds.add(a)
            else:
                j = int(np.searchsorted(vs, a))
                if j < len(vs) and vs[j] < b:
                    bounds.add(int(vs[j]))
    # ② 立ち上がり（有声の中か、その直前 60ms 以内）
    for t in on_t:
        i = int(round(t * fps))
        j = min(n - 1, i + int(0.06 * fps))
        if 0 <= i < n and sung[i:j + 1].any():
            k = i + int(np.argmax(sung[i:j + 1])) if not sung[i] else i
            if not voiced[k] and not head(k):   # 高さの取れない所のはっきりしない立ち上がり: 60ms 以内に高さが取れればそこから・無ければ使わない
                if not voiced[i:j + 1].any():
                    continue
                k = i + int(np.argmax(voiced[i:j + 1]))
            bounds.add(k)
    # ③ 高さが jump 半音以上変わり、60ms 以上そのまま（高さの取れた所だけ）
    hold = int(0.06 * fps)
    i = 1
    while i < n - hold:
        if voiced[i] and voiced[i - 1] and not np.isnan(sm[i]) and not np.isnan(sm[i - 1]):
            before = np.nanmedian(sm[max(0, i - hold):i])
            after = np.nanmedian(sm[i:i + hold])
            if abs(after - before) >= jump and np.all(np.abs(sm[i:i + hold] - after) < 0.6):
                bounds.add(i)
                i += hold
                continue
        i += 1
    bounds = sorted(bounds)
    # 近すぎる区切りはまとめる（前を残す）
    merged = []
    for b in bounds:
        if merged and b - merged[-1] < int(min_note * fps):
            continue
        merged.append(b)
    notes = []
    for k, b in enumerate(merged):
        e = merged[k + 1] if k + 1 < len(merged) else n
        seg = sung[b:e]
        if not seg.any():
            continue
        last = b + int(np.where(seg)[0][-1]) + 1   # 有声の終わり
        if (last - b) / fps < min_note:
            continue
        m = np.nanmedian(midi[b:last] if voiced[b:last].any() else midi_all[b:last])   # 高さの取れたコマから（無ければ大きいコマの高さ）
        s = float(np.max(db[b:last]))
        notes.append({'b': int(b), 'e': int(last), 'midi': float(m), 'db': s,
                      'cont': bool(notes) and b / fps - notes[-1]['e'] / fps < 0.02, 'dip': _dip(db, b, fps), 'rise': float(rise(b))})
    if notes:
        top = np.percentile([x['db'] for x in notes], 95)
        for x in notes:
            x['s'] = float(np.clip(1 + (x.pop('db') - top) / 30, 0, 1))
    return notes


def _dip(db, i, fps):
    """区切り（コマ i）の所で大きさが沈む深さ（dB）: 前と後の 50〜200ms の大きさの中央値の小さい方 − 区切りの −50〜+15ms の最小。
    子音・息で歌い直した所は深く、伸ばしの中の高さの揺れ・ビブラート（±4dB ほど）・合唱の高さの取り違えで切れた所は浅い"""
    a, w, c = int(0.05 * fps), int(0.2 * fps), int(0.015 * fps)
    lo = float(db[max(0, i - a):i + c + 1].min())
    pre, post = db[max(0, i - w):max(0, i - a)], db[i + a // 2:i + w]
    if not len(pre) or not len(post):
        return 99.0
    return float(min(np.median(pre), np.median(post)) - lo)


def _around(b, w):
    """真偽の並びの、前後 w コマ（2w+1 コマ）の真の数（整数で数える＝足す順で答えが変わらない）"""
    c = np.concatenate([[0], np.cumsum(b.astype(np.int64))])
    i = np.arange(len(b))
    return c[np.minimum(i + w + 1, len(b))] - c[np.maximum(i - w, 0)]


def _close(b, w):
    if w <= 0:
        return b
    out = b.copy()
    idx = np.where(~b)[0]
    if not len(idx):
        return out
    runs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
    for r in runs:
        if len(r) < w and r[0] > 0 and r[-1] < len(b) - 1:
            out[r] = True
    return out


def _open(b, w):
    return ~_close(~b, w)


def _nanmedian_filter(x, w):
    h = w // 2
    p = np.concatenate([np.full(h, np.nan), x, np.full(h, np.nan)])
    v = sliding_window_view(p, w)
    with np.errstate(all='ignore'):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            return np.nanmedian(v, axis=1)


# ---- まとめ ----

def stem_seconds(path):
    """分けた音の長さ（秒）"""
    import soundfile as sf
    info = sf.info(str(path))
    return info.frames / float(info.samplerate)


def detect(paths, progress=None, workers=1):
    """分けた音 {vocals, drums, bass, other: ファイル}（bass は無くてよい）→ 拾った打点（目盛りによらない）:
    {kick・snare・hihat・other・bass: {'f': コマの番号（HOP ごと＝onset_snap.UNIT）, 's': 強さ0〜1},
     vocal: {'f', 's', 'len': 長さ（コマ）, 'midi': 高さ, 'weak': 谷の浅い続き, 'rise': 立ち上がりの強さ, 'dip': 谷の深さ dB}}。
    workers＝同時に計算する音の数（答えは同じ）。progress(0〜1) は 1 つの音が済むたびに呼ぶ（取り消しの区切り）"""
    from concurrent.futures import ThreadPoolExecutor
    jobs = {'drums': drum_onsets, 'vocals': vocal_notes, 'other': other_onsets}
    if paths.get('bass'):
        jobs['bass'] = bass_onsets
    got = {}
    with ThreadPoolExecutor(max(1, min(int(workers), len(jobs)))) as ex:
        futs = {k: ex.submit(fn, paths[k]) for k, fn in jobs.items()}
        for n, k in enumerate(('drums', 'vocals', 'other', 'bass'), 1):
            if k in futs:
                got[k] = futs[k].result()
            if progress:
                progress(n / 4)
    out = {k: {'f': np.asarray(i, np.int64), 's': np.asarray(s, float)} for k, (i, s) in got['drums'].items()}
    out['other'] = {'f': np.asarray(got['other'][0], np.int64), 's': np.asarray(got['other'][1], float)}
    b = got.get('bass') or (np.zeros(0, np.int64), np.zeros(0))
    out['bass'] = {'f': np.asarray(b[0], np.int64), 's': np.asarray(b[1], float)}
    vn = got['vocals']
    step = VOCAL_HOP // HOP
    out['vocal'] = {'f': np.array([x['b'] * step for x in vn], np.int64), 's': np.array([x['s'] for x in vn], float),
                    'len': np.array([(x['e'] - x['b']) * step for x in vn], np.int64),
                    'midi': np.array([x['midi'] for x in vn], float),
                    'weak': np.array([bool(x['cont']) and x['dip'] < WEAK_DIP_DB for x in vn], bool),
                    'rise': np.array([x['rise'] for x in vn], float), 'dip': np.array([x['dip'] for x in vn], float)}
    return out
