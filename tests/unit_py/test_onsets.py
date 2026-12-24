"""打点（song_analysis/onsets.py・onset_snap.py・stems.py・serve.py の /__analysis/onsets・onsetSnap）: 合成の分けた音から決まった時刻の
打点が出る・NLM の目盛り（テンポパート・無音追加・Music の配置）への寄せ・打点の形の確かめ・API・分けた音と打点の控え・分ける部品の口。
音は全部その場で作る合成音（著作物でない）。docs/開発メモ/打点.md"""
import ast
import hashlib
import io
import json
import os
import random
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT))
BPM = 120.0


def _np():
    try:
        import numpy as np
        import scipy.signal  # noqa: F401
        import soundfile  # noqa: F401
        return np
    except ImportError as e:
        raise AssertionError(f"打点の部品が入っていません（.venv-build に numpy・scipy・soundfile を入れる）: {e}")


def _band_noise(np, rng, n, lo, hi, sr):
    x = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / sr)
    x[(f < lo) | (f >= hi)] = 0
    y = np.fft.irfft(x, n)
    return y / (np.max(np.abs(y)) + 1e-9)


def _burst(np, y, at, sig, sr, decay, ramp=0.002, release=0.03):
    """y の at 秒に sig を足す（ramp 秒で立ち上がり・decay 秒で減り・終わりの release 秒で消える＝途中で切ると帯の外にも山が出る）"""
    a = int(round(at * sr))
    seg = sig[:max(0, min(len(sig), len(y) - a))]
    env = np.exp(-np.arange(len(seg)) / sr / decay)
    env[:int(ramp * sr)] *= np.linspace(0, 1, int(ramp * sr))
    r = min(len(env), int(release * sr))
    if r:
        env[-r:] *= np.linspace(1, 0, r)
    y[a:a + len(seg)] += seg * env


def beat_sec(b, bpm=BPM, lead=0.0):
    return b * 60 / bpm - lead


def make_stems(d, secs=16.0, sr=44100, bpm=BPM, lead=0.0, seed=3, shift=0.0, vshift=0.0):
    """合成の分けた音（ステレオの .flac）を d に書き、置いた時刻を返す。時刻は元の音源の秒（拍 b ＝ b×60/bpm − 無音追加）:
    キック＝拍の頭（0〜）・スネア＝奇数の拍の頭・ハイハット＝拍 8〜11 の 3 連符・歌＝拍の頭ごとの音符（4 拍目は休み・高さが変わる）・
    ベース＝偶数の拍・その他＝拍の裏の和音。shift＝ドラムを全部ずらす秒・vshift＝歌を全部ずらす秒"""
    np = _np()
    import soundfile as sf
    rng = np.random.default_rng(seed)
    n = int(secs * sr)
    t = np.arange(n) / sr
    nb = int((secs + lead) * bpm / 60) - 1
    kick = [beat_sec(b, bpm, lead) + shift for b in range(nb) if beat_sec(b, bpm, lead) >= 0.05]
    snare = [beat_sec(b, bpm, lead) + shift for b in range(1, nb, 2) if beat_sec(b, bpm, lead) >= 0.05]
    hihat = [beat_sec(8 + k / 3, bpm, lead) + shift for k in range(12) if 0.05 <= beat_sec(8 + k / 3, bpm, lead) < secs - 0.5]
    drums = np.zeros(n)
    kick_sig = np.sin(2 * np.pi * 60 * t[:int(0.4 * sr)]) * 0.9   # 終わりまで減らしきる（途中で切ると高い帯に山が出る）
    snare_sig = _band_noise(np, rng, int(0.12 * sr), 400, 1800, sr) * 0.6
    hat_sig = _band_noise(np, rng, int(0.05 * sr), 7000, 10000, sr) * 0.5
    for a in kick:
        _burst(np, drums, a, kick_sig, sr, 0.04, ramp=0.008)   # 速く立ち上げると高い帯（スネア）にも山が出る
    for a in snare:
        _burst(np, drums, a, snare_sig, sr, 0.03)
    for a in hihat:
        _burst(np, drums, a, hat_sig, sr, 0.01)
    voc, vocal, midis = np.zeros(n), [], []
    pitches = [57, 60, 64, 62, 59, 64, 67, 65]
    for b in range(nb):
        a = beat_sec(b, bpm, lead) + vshift
        if b % 4 == 3 or a < 0.05 or a > secs - 0.6:
            continue
        m = pitches[b % len(pitches)]
        f0 = 440 * 2 ** ((m - 69) / 12)
        L = int(0.3 * sr)
        tt = np.arange(L) / sr
        sig = sum(np.sin(2 * np.pi * f0 * h * tt) / h for h in (1, 2, 3)) * 0.3
        env = np.minimum(1, tt / 0.01) * np.minimum(1, (0.3 - tt) / 0.03)
        i = int(round(a * sr))
        voc[i:i + L] += (sig * env)[:max(0, min(L, n - i))]
        vocal.append(a)
        midis.append(m)
    bass, bass_t = np.zeros(n), []
    for b in range(0, nb, 2):
        a = beat_sec(b, bpm, lead)
        if a < 0.05 or a > secs - 0.6:
            continue
        L = int(0.4 * sr)
        tt = np.arange(L) / sr
        sig = (np.sin(2 * np.pi * 55 * tt) + 0.5 * np.sin(2 * np.pi * 110 * tt)) * 0.5
        _burst(np, bass, a, sig, sr, 0.3)
        bass_t.append(a)
    other, other_t = np.zeros(n), []
    for b in range(0, nb, 2):
        a = beat_sec(b + 0.5, bpm, lead)
        if a < 0.05 or a > secs - 0.6:
            continue
        L = int(0.25 * sr)
        tt = np.arange(L) / sr
        sig = sum(np.sin(2 * np.pi * f * tt) for f in (523.3, 659.3, 784.0)) * 0.2
        _burst(np, other, a, sig, sr, 0.15)
        other_t.append(a)
    os.makedirs(d, exist_ok=True)
    for k, y in (('drums', drums), ('vocals', voc), ('bass', bass), ('other', other)):
        y = np.clip(y + 1e-4 * rng.standard_normal(n), -1, 1)
        sf.write(os.path.join(d, f'{k}.flac'), np.stack([y, y * 0.9], axis=1).astype(np.float32), sr)
    return {'kick': kick, 'snare': snare, 'hihat': hihat, 'vocal': vocal, 'midi': midis, 'bass': bass_t, 'other': other_t, 'secs': secs}


def wav_bytes(secs=16.0, sr=22050, seed=0):
    """元の音源の作り物（中身は何でもよい・音源の id を変えるため seed で変える）"""
    np = _np()
    rng = np.random.default_rng(seed)
    y = (0.1 * rng.standard_normal(int(secs * sr))).clip(-1, 1)
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((y * 32000).astype("<i2").tobytes())
    return bio.getvalue()


def grid(bpm=BPM, lead=0, tp=(), mb=0, ms=None):
    return {'bpm': bpm, 'leadMs': lead, 'tp': [list(p) for p in tp], 'mb': mb, 'ms': ms}


def near(xs, want, tol):
    """want の時刻ごとに、xs に tol 以内の物があるか・xs のうち want のどれからも tol より遠い物の数"""
    miss = [w for w in want if not any(abs(x - w) <= tol for x in xs)]
    extra = [x for x in xs if not any(abs(x - w) <= tol for w in want)]
    return miss, extra


def packed_from(times, dur, kinds=('kick',), s=1.0, vocal=None):
    """決まった時刻（秒）の打点の形（拾う所を通さない）"""
    from song_analysis import onset_snap as S, onsets as O
    raw = {}
    for k in S.KINDS:
        ts = times if k in kinds else []
        raw[k] = {'f': [round(x * O.SR / O.HOP) for x in ts], 's': [s] * len(ts)}
    if vocal:
        raw['vocal'] = {'f': [round(x * O.SR / O.HOP) for x, *_ in vocal], 's': [v[1] for v in vocal],
                        'len': [round(v[2] * O.SR / O.HOP) for v in vocal], 'midi': [60.0] * len(vocal), 'weak': [v[3] for v in vocal]}
    elif 'vocal' not in kinds:
        raw['vocal'] = {'f': [], 's': [], 'len': [], 'midi': [], 'weak': []}
    else:
        raw['vocal'].update({'len': [10] * len(times), 'midi': [60.0] * len(times), 'weak': [False] * len(times)})
    return S.check_onsets(S.pack(raw, dur, calc=O.CALC))


# ---- 拾う ----

def test_detect_synthetic_stems(t):
    '''合成の分けた音（44.1kHz・ステレオ）から、置いた時刻の打点が出る（キック・スネア・ハイハットの 3 連符・歌の音符と高さ・ベース・その他）。
    120BPM・無音追加 0 の目盛りへ寄せると、キックは拍の頭・ハイハットは 1/3 拍・歌は拍の頭・その他は拍の裏'''
    np = _np()
    from song_analysis import onset_snap as S, onsets as O
    with tempfile.TemporaryDirectory() as td:
        want = make_stems(td)
        paths = {k: os.path.join(td, k + '.flac') for k in O.STEMS}
        raw = O.detect(paths)
        dur = O.stem_seconds(paths['vocals'])
        ons = S.check_onsets(S.pack(raw, dur, calc=O.CALC))
    t.eq(abs(dur - want['secs']) < 1e-6, True, '長さ')
    u = S.unpack(ons)
    tol = 0.02
    strong = {k: u[k]['si'] >= 300 for k in S.KINDS}   # 強さ 0.3 以上（合成音は鳴っている間の揺れで弱い山も出る＝ベースで 0.07 ほど）
    for k in ('kick', 'snare', 'hihat', 'bass', 'other'):
        miss, extra = near(u[k]['sec'][strong[k]].tolist(), want[k], tol if k != 'bass' else 0.04)   # 立ち上がりの山はコマ（5.8ms）単位で 2〜3 コマずれる
        if k == 'snare':   # キックの立ち上がりはスネアの帯（対数）にも山を作る（本物の分けた音でも同じ＝拾い方のまま）
            extra = [x for x in extra if not any(abs(x - w) <= tol for w in want['kick'])]
        t.eq((miss, extra), ([], []), f'{k} の時刻（{len(want[k])} 個）')
    t.eq(bool(strong['vocal'].all()), True, '歌の音符は全部強い')
    miss, extra = near(u['vocal']['sec'].tolist(), want['vocal'], 0.03)
    t.eq((miss, extra), ([], []), '歌の始まり')
    t.ok(np.all(np.abs(u['vocal']['midi'] - np.array(want['midi'])) < 0.5), f"歌の高さ {u['vocal']['midi'].tolist()}")
    t.ok(np.all(np.abs(u['vocal']['len'] - 0.3) < 0.06), f"歌の長さ {u['vocal']['len'].tolist()}")
    sn = S.snap(ons, S.check_grid(grid()))
    P = {k: {f: [x for x, i in zip(v, p['i']) if strong[k][i]] for f, v in p.items()} for k, p in sn['parts'].items()}
    t.eq(P['kick']['q'], [round(x * 2) * 12 for x in want['kick']], 'キックは拍の頭')
    t.eq(P['hihat']['q'], [round(x * 6) * 4 for x in want['hihat']], 'ハイハットは 1/3 拍（3 連符）')
    t.ok(all(q % 4 == 0 for q in P['hihat']['q']) and any(q % 12 for q in P['hihat']['q']), '3 連符の目盛り')
    t.eq(P['vocal']['q'], [round(x * 2) * 12 for x in want['vocal']], '歌は拍の頭')
    t.eq(P['other']['q'], [round(x * 8) * 3 for x in want['other']], 'その他は拍の裏')
    t.eq(P['bass']['q'], [round(x * 2) * 12 for x in want['bass']], 'ベースは拍の頭（遅れを差し引く）')
    t.ok(all(abs(e) <= 30 for k in S.KINDS for e in P[k]['e']), '寄せる前の位置との差は小さい')
    t.eq(S.grid_level([0, 6, 3, 4, 8, 9]).tolist(), [0, 1, 2, 3, 3, 2], '拍の中の位置')


def test_detect_rise_and_dip(t):
    '''歌の音符ごとに、立ち上がりの強さ（始まりの前後 50ms の山 ÷ 曲の 99 番目の値）と谷の深さ（dB）を残す（拾い方の版 2）。人の譜面で測った時と同じ計算
    （ここに写した式と比べる）。打点の形では ×1000・×10 の切り捨ての整数・0〜2.0 と ±20dB で切る'''
    np = _np()
    from song_analysis import onset_snap as S, onsets as O
    with tempfile.TemporaryDirectory() as td:
        make_stems(td, secs=10.0, sr=22050)
        paths = {k: os.path.join(td, k + '.flac') for k in O.STEMS}
        raw, dur = O.detect(paths), O.stem_seconds(paths['vocals'])
        notes, y = O.vocal_notes(paths['vocals']), O.load_mono(paths['vocals'])
    nov = O.band_flux(O.stft_mag(y), 150, 5000)
    top, r = np.percentile(nov, 99) + 1e-9, int(0.05 * O.FPS)
    at = [int(round(x['b'] / (O.SR / O.VOCAL_HOP) * O.FPS)) for x in notes]
    rise = [float(nov[max(0, c - r):c + r + 1].max() / top) for c in at]
    t.ok(len(notes) >= 10, f'歌の音符 {len(notes)}')
    t.eq((raw['vocal']['rise'].tolist(), raw['vocal']['dip'].tolist()), (rise, [x['dip'] for x in notes]), '立ち上がり・谷')
    t.ok(min(rise) > 0.5, f'はっきり始まる合成の歌は立ち上がりが強い {min(rise):.2f}')
    V = S.check_onsets(S.pack(raw, dur, calc=O.CALC))['parts']['vocal']
    t.eq(V['rise'], [min(2000, int(x * 1000)) for x in rise], '打点の形の立ち上がり')
    t.eq(V['dip'], [max(-200, min(200, int(np.floor(x['dip'] * 10)))) for x in notes], '打点の形の谷')
    t.eq(sorted(V), ['dip', 'len', 'midi', 'rise', 's', 't', 'weak'], '歌の列')


def test_detect_same_answer_any_workers(t):
    '''拾った打点は同時に計算する音の数によらず同じ（同じ関数を同じ入力で）。拾う所・寄せる所に行列の掛け算（BLAS＝スレッドの数で
    答えの最後の桁が変わる）を使わない'''
    np = _np()
    from song_analysis import onset_snap as S, onsets as O
    with tempfile.TemporaryDirectory() as td:
        make_stems(td, secs=10.0, sr=22050)
        paths = {k: os.path.join(td, k + '.flac') for k in O.STEMS}
        a, b = O.detect(paths, workers=1), O.detect(paths, workers=4)
    for k in a:
        for f in a[k]:
            t.ok(np.array_equal(a[k][f], b[k][f]), f'{k}.{f} が同じ')
    for f in ('song_analysis/onsets.py', 'song_analysis/onset_snap.py'):
        tree = ast.parse((H.ROOT / f).read_text(encoding='utf-8'))
        bad = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.MatMult)]
        bad += [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ('dot', 'matmul', 'einsum', 'tensordot', 'inner', 'vdot')]
        t.eq(bad, [], f'{f} に行列の掛け算')
    t.eq(O.STEMS, __import__('song_analysis.stems', fromlist=['STEMS']).STEMS, '分けた音の名前は stems.py と同じ')


# ---- 目盛りへ寄せる ----

def _js_beat_to_time(b, bpm, tp):
    bb, cur, tt = 0.0, bpm, 0.0
    for pb, pbpm in tp:
        if pb >= b:
            break
        tt += (pb - bb) * 60 / cur
        bb, cur = pb, pbpm
    return tt + (b - bb) * 60 / cur


def _js_time_to_beat(tm, bpm, tp):
    bb, cur, tt = 0.0, bpm, 0.0
    for pb, pbpm in tp:
        seg = (pb - bb) * 60 / cur
        if tt + seg > tm:
            break
        tt += seg
        bb, cur = pb, pbpm
    return bb + (tm - tt) * cur / 60


def test_tempo_grid_same_as_editor(t):
    '''拍 ↔ 秒は画面の beatToTimeTM・timeToBeatTM・bpmAtBeat と同じ式・同じ順の計算＝1 ビットも同じ（テンポパートが並んでいなくても）'''
    np = _np()
    from song_analysis import onset_snap as S
    rng = random.Random(4)
    cases = [(120.0, []), (128.0, [[0, 140.0]]), (90.0, [[16, 180.0], [40.5, 75.25], [41, 200.0]]), (150.0, [[32, 100.0], [8, 170.0], [64, 133.3]])]
    for bpm, tp in cases:
        tg = S.TempoGrid(bpm, tp)
        bs = [rng.uniform(-4, 120) for _ in range(300)] + [p[0] for p in tp] + [0.0]
        ts = [rng.uniform(-2, 90) for _ in range(300)]
        t.eq(tg.beat_to_time(bs).tolist(), [_js_beat_to_time(b, bpm, tp) for b in bs], f'拍→秒 {bpm} {tp}')
        t.eq(tg.time_to_beat(ts).tolist(), [_js_time_to_beat(x, bpm, tp) for x in ts], f'秒→拍 {bpm} {tp}')
        want = []
        for b in bs:
            cur = bpm
            for pb, pbpm in tp:
                if pb > b + 1e-9:
                    break
                cur = pbpm
            want.append(cur)
        t.eq(tg.bpm_at(bs).tolist(), want, f'その所の BPM {bpm} {tp}')
    t.ok(np.isfinite(S.TempoGrid(120.0, []).time_to_beat([0.0, 1.0])).all(), '空のテンポパート')


def test_snap_tempo_parts_and_lead(t):
    '''テンポパートと無音追加のある目盛り: 拍 b の画面の秒（beatToTimeTM − 無音追加）に置いた打点は、テンポが変わった後も拍 b の
    目盛り（1/4 拍・1/3 拍）へ寄る。歌の寄せ方の減点はその所の BPM'''
    from song_analysis import onset_snap as S
    g = S.check_grid(grid(bpm=100.0, lead=250, tp=[[8, 172.0], [20, 90.5]]))
    tg = S.TempoGrid(g['bpm'], g['tp'])
    beats = [k / 4 for k in range(4, 120)] + [24 + k / 3 for k in range(1, 6)]
    times = [float(tg.beat_to_time(b)) - 0.25 for b in beats]
    ons = packed_from(times, 60.0, kinds=('kick',))
    sn = S.snap(ons, g)
    t.eq(sorted(sn['parts']['kick']['q']), sorted(round(b * 12) for b in beats), '寄せた先')
    t.ok(max(abs(e) for e in sn['parts']['kick']['e']) <= 10, '寄せる前の位置との差（時刻の単位 5.8ms の丸めだけ）')
    t.eq(sn['grid'], g, '目盛りを返す')
    vb = [2, 3, 4, 4.25, 5, 12, 12.25, 13, 14, 15]
    ons = packed_from(times, 60.0, kinds=('kick',), vocal=[(float(tg.beat_to_time(b)) - 0.25, 0.9, 0.1, False) for b in vb])
    V = S.snap(ons, g)['parts']['vocal']
    t.eq(dict(zip(V['i'], V['q'])), {0: 24, 1: 36, 2: 48, 3: 51, 4: 60, 5: 144, 6: 144, 7: 156, 8: 168, 9: 180},
         '歌の 1/4 拍は遅い所（100BPM）では残り、速い所（172BPM）では拍の頭へ')
    p = S.vocal_prior_ms([100.0, 172.0, 90.5])
    t.ok(p[1] > p[0] > p[2] - 1e-9 and abs(p[2] - 15) < 1e-9, f'減点はその所の BPM で（速いほど大きい） {p.tolist()}')


def test_snap_music_segments(t):
    '''Music の配置（区間）: 切り取った所の打点は無し・動かした区間の打点は動いた先の拍・2 つの区間が同じ所を鳴らせば 2 つ。
    分けていなければ Music の開始の拍（mb）からずれる'''
    from song_analysis import onset_snap as S
    ons = packed_from([1.0, 6.0, 11.0], 20.0)
    ms = [[0, 0, 4], [16, 10, 4], [32, 0, 2]]   # 拍 0 から元の 0〜4 秒・拍 16 から 10〜14 秒・拍 32 から 0〜2 秒（120BPM＝1 拍 0.5 秒）
    sn = S.snap(ons, S.check_grid(grid(ms=ms)))
    t.eq(list(zip(sn['parts']['kick']['i'], sn['parts']['kick']['q'])), [(0, 2 * 12), (2, 18 * 12), (0, 34 * 12)], '区間ごと')
    sn = S.snap(ons, S.check_grid(grid(mb=8)))
    t.eq(sn['parts']['kick']['q'], [(8 + 2) * 12, (8 + 12) * 12, (8 + 22) * 12], 'Music の開始の拍')
    sn = S.snap(ons, S.check_grid(grid(lead=500, ms=[[0, 0.5, 3]])))
    t.eq(sn['parts']['kick']['q'], [2 * 12], '無音追加と窓（元の音源の秒＝−無音追加＋off＋区間の頭からの秒）')


def test_snap_bias_lag_and_merge(t):
    '''ドラムが全部 15ms 遅れていても寄せる先は同じ（ずれを測って差し引く・info に出る）。歌（20ms 遅れ）はドラムのずれを引いた残りの遅れを差し引く。
    谷の浅い続きの歌の音符（weak）で、寄せた 1/4 拍の升でドラム・楽器が鳴っていない物は前の音符にまとめる（長さが延びる・印 m を付けて残す）'''
    from song_analysis import onset_snap as S
    kicks = [b * 0.5 + 0.015 for b in range(1, 30)]
    voc = [(b * 0.5 + 0.02, 0.9, 0.2, False) for b in range(2, 20, 2)]
    voc += [(10.25 + 0.02, 0.9, 0.2, False), (10.7 + 0.02, 0.9, 0.2, True), (11.0 + 0.02, 0.9, 0.2, True)]   # 拍 20.5・21.4（半拍 21.5 へ）・22
    ons = packed_from(kicks, 20.0, kinds=('kick',), vocal=sorted(voc))
    sn = S.snap(ons, S.check_grid(grid()))
    t.ok(12 <= sn['info']['drumBiasMs'] <= 18, f"ドラムのずれ（時刻の単位 5.8ms の丸めの分ばらつく） {sn['info']}")
    t.eq(sn['parts']['kick']['q'], [b * 12 for b in range(1, 30)], 'キックは拍の頭のまま')
    t.ok(1 <= sn['info']['vocalLagMs'] <= 9, f"歌の遅れ（ドラムのずれを引いた後の残り 5ms・円の平均） {sn['info']}")
    V = sn['parts']['vocal']
    qs = dict(zip(V['i'], V['q']))
    ms = dict(zip(V['i'], V['m']))
    t.eq(sorted(qs.values())[:9], [b * 12 for b in range(2, 20, 2)], '歌は拍の頭')
    i_weak_drum, i_weak_none = len(voc) - 1, len(voc) - 2   # 拍 22（キックが鳴る）・拍 21.5 へ寄る物（鳴らない）
    t.eq((qs[i_weak_drum], ms[i_weak_drum]), (22 * 12, 0), '谷の浅い続きでもドラムの鳴る升ならふつうの物')
    t.eq((qs[i_weak_none], ms[i_weak_none]), (21 * 12 + 6, 1), '鳴らない升の物は前の音符にまとめる＝弱い打点（高さは同じ）')
    t.eq(sum(1 for m in V['m'] if m), 1, 'ほかはふつうの物')
    prev = V['i'].index(len(voc) - 3)
    t.ok(V['ln'][prev] > 600, f"まとめた先の長さが延びる {V['ln'][prev]}")


def _vocal_before_m(S, ons, g):
    '''印 m を足す前（寄せた結果の版 1）の歌の寄せ方の写し: まとめた音符を捨てた並び {i, q, e, ln}'''
    np = _np()
    u, tg = S.unpack(ons), S.TempoGrid(g['bpm'], g['tp'])
    occ = {k: S.place(u[k]['sec'], g, float(ons['dur']), tg) for k in S.KINDS}
    st = np.concatenate([occ[k][1][u[k]['si'][occ[k][0]] > S.STRONG_S] for k in ('kick', 'snare')])
    bias = 0.0
    if len(st):
        b = tg.time_to_beat(st)
        q = np.round(b * 2) / 2
        m = np.abs(b - q) < 0.25 / 2
        if m.any():
            bias = float(np.median(st[m] - tg.beat_to_time(q[m])))
    cells = set()
    for k in S.GRID_KINDS:
        i, tt = occ[k]
        cells.update(S._cell(S.snap_grid(tg.time_to_beat(tt - bias))[u[k]['si'][i] >= S.VOCAL_MIN_S]).tolist())
    i, tt = occ['vocal']
    x0 = tg.time_to_beat(tt - bias)
    use = u['vocal']['si'][i] >= S.VOCAL_MIN_S
    lag = 0.0
    if use.any():
        lag = float(np.clip(S.vocal_lag(x0[use]) * 60 / float(np.median(tg.bpm_at(x0[use]))), -S.VOCAL_LAG_MAX, S.VOCAL_LAG_MAX))
    x = tg.time_to_beat(tt - bias - lag)
    weak = u['vocal']['weak'][i]
    q = S.snap_vocals(x, tg.bpm_at(x), weak)
    end = tg.time_to_beat(tt - bias - lag + u['vocal']['len'][i])
    keep, ln = [], []
    for j in range(len(i)):
        if weak[j] and keep and int(S._cell(q[j])) not in cells:
            ln[-1] = max(ln[-1], end[j] - x[keep[-1]])
            continue
        keep.append(j)
        ln.append(end[j] - x[j])
    keep = np.array(keep, np.int64)
    i, q, x, ln = i[keep], q[keep], x[keep], np.array(ln, float)
    ok = q >= 0
    o = np.lexsort((i[ok], q[ok]))
    return {'i': i[ok][o].tolist(), 'q': q[ok][o].tolist(), 'e': np.round((x[ok][o] - q[ok][o] / S.Q) * S.E_MUL).astype(np.int64).tolist(),
            'ln': np.round(np.maximum(ln[ok][o], 0) * S.E_MUL).astype(np.int64).tolist()}


def test_snap_keeps_merged_as_weak(t):
    '''前の音符にまとめた歌の音符は、捨てずに弱い打点として残す（SNAP_VER 2 の m）: 高さがすぐ前の歌の音符から 2 半音以上変わった物は 2・同じ高さ、
    1 オクターブの取り違え、高さの分からない物は 1。量のつまみのテストに使う合成の形（onset_helpers の weak_onsets）で、どの拍がどの m になるかも見る'''
    from onset_helpers import WEAK_M, weak_onsets
    from song_analysis import onset_snap as S
    ons = S.check_onsets(weak_onsets())
    sn = S.snap(ons, S.check_grid(grid()))
    V = sn['parts']['vocal']
    t.eq((sn['ver'], S.SNAP_VER, S.VER), (2, 2, 1), '寄せた結果の版は 2・打点の形の版は 1 のまま')
    t.eq(sorted(V), ['e', 'i', 'ln', 'm', 'q'], '歌の列')
    t.eq({q / 12: m for q, m in zip(V['q'], V['m'])}, WEAK_M, '拍ごとの m')
    t.eq(V['i'], list(range(len(WEAK_M))), 'まとめた物も打点の番号を持って並びに入る（(q, i) の順）')
    t.ok(all('m' not in sn['parts'][k] for k in S.KINDS if k != 'vocal'), '歌のほかには無い')
    ln = {q / 12: v for q, v in zip(V['q'], V['ln'])}
    t.ok(abs(ln[4] - 2400) <= 15 and abs(ln[7] - 2900) <= 15, f'まとめた先の長さは、まとめた物の終わり（拍 6.4・9.9）まで {ln}')
    t.ok(all(abs(ln[b] - 400) <= 15 for b, m in WEAK_M.items() if m), '弱い打点は自分の長さ')
    for a, b, want in ((640, 620, True), (640, 621, False), (640, 520, False), (640, 760, False), (640, 400, False), (640, 530, False), (640, 540, True), (640, 570, True),
                       (640, 500, True), (0, 640, False), (640, 0, False), (0, 0, False)):
        t.eq((S._pitch_moved(a, b), S._pitch_moved(b, a)), (want, want), f'高さ {a}→{b}（MIDI×10）: 2 半音以上・オクターブの違いは除く')


def test_snap_normal_same_as_before(t):
    '''弱い打点を残しても、ふつうの物（m=0）の並び・番号・寄せた先・ずれ・長さは、まとめた音符を捨てていた前の計算と完全に同じ（乱数の打点・
    テンポパート・無音追加・Music の区間で）'''
    from song_analysis import onset_snap as S
    rng = random.Random(7)
    seen = [0, 0, 0]
    for n in range(60):
        dur = rng.uniform(6, 40)
        end = int(dur * 22050 / 128)
        parts = {}
        for k in S.KINDS:
            f = sorted(rng.randint(0, end) for _ in range(rng.randint(0, 90 if k == 'vocal' else 20)))
            parts[k] = {'t': [x - (f[i - 1] if i else 0) for i, x in enumerate(f)], 's': [rng.randint(0, 1000) for _ in f]}
            if k == 'vocal':
                parts[k].update(len=[rng.randint(0, 150) for _ in f], midi=[rng.choice((0, rng.randint(450, 750))) for _ in f], weak=[int(rng.random() < 0.6) for _ in f])
        ons = S.check_onsets({'ver': 1, 'calc': 1, 'unit': [128, 22050], 'dur': dur, 'audio': '', 'sep': '', 'parts': parts})
        tp = [[rng.uniform(0, 40), rng.uniform(70, 200)] for _ in range(rng.randint(0, 2))]
        ms = [[rng.uniform(-3, 40), rng.uniform(0, 10), rng.uniform(2, 20)] for _ in range(rng.randint(1, 3))] if n % 2 else None
        g = S.check_grid(grid(bpm=rng.uniform(70, 200), lead=rng.choice((0, 260)), tp=tp, mb=rng.choice((0, 4)), ms=ms))
        V = S.snap(ons, g)['parts']['vocal']
        for m in V['m']:
            seen[m] += 1
        keep = [j for j, m in enumerate(V['m']) if not m]
        t.eq({f: [V[f][j] for j in keep] for f in ('i', 'q', 'e', 'ln')}, _vocal_before_m(S, ons, g), f'{n} 回目: ふつうの物は前と同じ')
        t.eq(list(zip(V['q'], V['i'])), sorted(zip(V['q'], V['i'])), f'{n} 回目: (q, i) の順')
    t.ok(min(seen) >= 50, f'ふつう・1・2 がどれも十分に出ている {seen}')


def test_snap_ignores_rise(t):
    '''立ち上がりと谷の列は寄せ方を変えない（弱い打点の順に使うのは画面の選び方だけ）＝列のある打点と無い打点で、寄せた結果は同じ'''
    from onset_helpers import weak_onsets
    from song_analysis import onset_snap as S
    a, b = S.check_onsets(weak_onsets(rise=True)), S.check_onsets(weak_onsets())
    t.ok('rise' in a['parts']['vocal'] and 'rise' not in b['parts']['vocal'], '列のある物・無い物')
    g = S.check_grid(grid())
    t.eq(json.loads(json.dumps(S.snap(a, g))), json.loads(json.dumps(S.snap(b, g))), '寄せた結果')


def test_snap_drops_before_zero(t):
    '''拍 0 より前に寄った打点・Music の窓の前の打点は無し'''
    from song_analysis import onset_snap as S
    ons = packed_from([0.0, 0.3, 3.0, 19.99], 20.0)
    sn = S.snap(ons, S.check_grid(grid(ms=[[-4, 0, 30]])))
    t.eq((sn['parts']['kick']['i'], sn['parts']['kick']['q']), ([2, 3], [2 * 12, 36 * 12]), '拍 0 より前')
    sn = S.snap(ons, S.check_grid(grid(ms=[[0, 0.5, 30]])))
    t.eq(sn['parts']['kick']['i'], [2, 3], '窓の前の打点は無し')


# ---- 打点の形 ----

def test_pack_check_roundtrip(t):
    '''打点の形: 時刻は差分の整数・強さ 0〜1000・歌の長さ・高さ（MIDI×10）・weak。確かめると同じ物が返り、知らない種類・項目は捨てる。
    寄せ直しはファイルから戻した形でも同じ答え（JSON を通しても）'''
    from song_analysis import onset_snap as S
    ons = packed_from([0.5, 1.0, 1.25], 4.0, kinds=('kick', 'snare'), vocal=[(0.5, 0.5, 0.2, False), (1.0, 0.25, 0.1, True)])
    t.eq((ons['ver'], ons['unit'], ons['parts']['kick']['t'][:2]), (1, [128, 22050], [86, 86]), '形')
    t.eq(ons['parts']['vocal']['weak'], [0, 1], 'weak')
    again = json.loads(json.dumps(ons))
    again['parts']['future'] = {'t': [1]}
    again['parts']['kick']['x'] = [1, 2, 3]
    again['extra'] = 1
    t.eq(S.check_onsets(again), ons, '知らない種類・項目は捨てる')
    g = S.check_grid(grid(bpm=133.0, lead=30, tp=[[4, 150.0]]))
    t.eq(json.loads(json.dumps(S.snap(S.check_onsets(again), g))), json.loads(json.dumps(S.snap(ons, g))), '寄せ直しは同じ')
    del again['parts']['bass']
    t.eq(S.check_onsets(again)['parts']['bass'], {'t': [], 's': []}, '無い種類は空')


def test_rise_dip_columns(t):
    '''歌の無くてもよい列（立ち上がり rise・谷 dip）: 無い打点（前に保存した物・ANP が作った物）はそのまま読める・2 つそろえば写しに入る・片方だけや null は
    無い物とみる。詰める時は時刻の順に並べ替え、切り捨て（0.9 に届かない物を 0.9 にしない）・範囲で切る・数でない値は 0'''
    from song_analysis import onset_snap as S
    old = packed_from([0.5], 4.0, vocal=[(0.5, 0.5, 0.2, False), (1.0, 0.25, 0.1, True)])
    t.eq(sorted(old['parts']['vocal']), ['len', 'midi', 's', 't', 'weak'], '列の無い打点')

    def put(**cols):
        o = json.loads(json.dumps(old))
        o['parts']['vocal'].update(cols)
        return S.check_onsets(o)
    t.eq((put(rise=[0, 2000], dip=[-200, 200])['parts']['vocal']['rise'], put(rise=[0, 2000], dip=[-200, 200])['parts']['vocal']['dip']), ([0, 2000], [-200, 200]), '2 つそろった物（端の値）')
    t.eq((put(rise=[1, 2]), put(dip=[1, 2]), put(rise=None, dip=None), put(rise=[1, 2], dip=None)), (old,) * 4, '片方だけ・null は無い物とみる')
    k = json.loads(json.dumps(old))
    k['parts']['kick'].update(rise=[1], dip='x')
    t.eq(S.check_onsets(k), old, '歌のほかの種類では知らない項目＝捨てる')
    raw = {'vocal': {'f': [30, 10, 20, 40], 's': [1.0] * 4, 'len': [5] * 4, 'midi': [60.0] * 4, 'weak': [0] * 4,
                     'rise': [0.8999, 0.9, 5.0, float('nan')], 'dip': [0.99, 1.0, 99.0, -42.3]}}
    V = S.check_onsets(S.pack(raw, 4.0))['parts']['vocal']
    t.eq((V['t'], V['rise'], V['dip']), ([10, 10, 10, 10], [900, 2000, 899, 0], [10, 200, 9, -200]), '時刻の順・切り捨て・範囲')


def test_check_onsets_rejects(t):
    '''ファイル由来の打点の形の確かめ: 形・型・範囲・数の上限が違えば bad-onsets（真偽値・小数は整数とみない）'''
    from song_analysis import onset_snap as S
    good = packed_from([0.5, 1.0], 4.0, vocal=[(0.5, 0.5, 0.2, False)])
    good['parts']['vocal'].update(rise=[900], dip=[10])
    t.eq(S.check_onsets(good), good, 'よい形')

    def mod(f):
        o = json.loads(json.dumps(good))
        f(o)
        return o
    bad = {
        '版': mod(lambda o: o.update(ver=2)),
        '版が無い': mod(lambda o: o.pop('ver')),
        '単位': mod(lambda o: o.update(unit=[128, 0])),
        '単位が粗すぎる': mod(lambda o: o.update(unit=[1, 10])),
        '長さ 0': mod(lambda o: o.update(dur=0)),
        '長さが文字': mod(lambda o: o.update(dur='4')),
        '長さが長すぎる': mod(lambda o: o.update(dur=10 ** 6)),
        'parts が配列': mod(lambda o: o.update(parts=[])),
        '種類が配列': mod(lambda o: o['parts'].update(kick=[1])),
        '時刻が無い': mod(lambda o: o['parts']['kick'].pop('t')),
        '負の差分': mod(lambda o: o['parts']['kick']['t'].__setitem__(1, -1)),
        '小数の時刻': mod(lambda o: o['parts']['kick']['t'].__setitem__(0, 86.5)),
        '真偽値の時刻': mod(lambda o: o['parts']['kick']['t'].__setitem__(0, True)),
        '音源の外': mod(lambda o: o['parts']['kick']['t'].__setitem__(1, 5000)),
        '数がそろわない': mod(lambda o: o['parts']['kick']['s'].pop()),
        '強さが大きい': mod(lambda o: o['parts']['kick']['s'].__setitem__(0, 1001)),
        '高さが大きい': mod(lambda o: o['parts']['vocal']['midi'].__setitem__(0, 2000)),
        'weak が 2': mod(lambda o: o['parts']['vocal']['weak'].__setitem__(0, 2)),
        '立ち上がりが大きい': mod(lambda o: o['parts']['vocal']['rise'].__setitem__(0, 2001)),
        '立ち上がりが負': mod(lambda o: o['parts']['vocal']['rise'].__setitem__(0, -1)),
        '立ち上がりが小数': mod(lambda o: o['parts']['vocal']['rise'].__setitem__(0, 0.9)),
        '立ち上がりの数が違う': mod(lambda o: o['parts']['vocal']['rise'].append(1)),
        '立ち上がりが配列でない': mod(lambda o: o['parts']['vocal'].update(rise='900')),
        '谷が深すぎる': mod(lambda o: o['parts']['vocal']['dip'].__setitem__(0, 201)),
        '谷が下へ外れる': mod(lambda o: o['parts']['vocal']['dip'].__setitem__(0, -201)),
        '谷が真偽値': mod(lambda o: o['parts']['vocal']['dip'].__setitem__(0, True)),
        '谷だけで数が違う': mod(lambda o: (o['parts']['vocal'].pop('rise'), o['parts']['vocal'].update(dip=[]))),
        '音源の id が長い': mod(lambda o: o.update(audio='a' * 65)),
        'オブジェクトでない': [1, 2],
    }
    for label, o in bad.items():
        try:
            S.check_onsets(o)
            t.ok(False, f'{label}: 断らない')
        except S.OnsetError as e:
            t.eq(e.code, 'bad-onsets', label)
    old = S.MAX_PER_KIND
    S.MAX_PER_KIND = 1
    try:
        S.check_onsets(good)
        t.ok(False, '数の上限: 断らない')
    except S.OnsetError as e:
        t.eq(e.code, 'bad-onsets', '数の上限')
    finally:
        S.MAX_PER_KIND = old


def test_check_grid(t):
    '''目盛りの確かめ: 画面の anaGrid と同じ 5 つの値（bpm・leadMs・tp・mb・ms）だけを返す（song 等は見ない）。形が違えば bad-grid'''
    from song_analysis import onset_snap as S
    g = {**grid(tp=[[8, 140]], ms=[[0, 0, 10]]), 'song': 'a.mp3'}
    t.eq(S.check_grid(g), grid(tp=[[8, 140]], ms=[[0, 0, 10]]), '5 つの値')
    t.ok(S.same_grid(g, grid(tp=[[8, 140.0]], ms=[[0, 0.0, 10]])), '値で比べる（120 と 120.0 は同じ）')
    t.ok(not S.same_grid(g, grid(tp=[[8, 141]], ms=[[0, 0, 10]])), 'テンポパートが違う')
    bads = [None, [], {**grid(), 'bpm': 0}, {**grid(), 'bpm': '120'}, {**grid(), 'bpm': True}, {**grid(), 'leadMs': -1},
            {**grid(), 'tp': [[1]]}, {**grid(), 'tp': [[1, 0]]}, {**grid(), 'tp': {}}, {**grid(), 'ms': [[0, 0]]},
            {**grid(), 'ms': [[0, 0, -1]]}, {**grid(), 'ms': 'x'}, {**grid(), 'mb': float('nan')}, {**grid(), 'tp': [[0, 120]] * 5000}]
    for g in bads:
        try:
            S.check_grid(g)
            t.ok(False, f'断らない: {str(g)[:80]}')
        except S.OnsetError as e:
            t.eq(e.code, 'bad-grid', str(g)[:80])


# ---- API ----

def _upload(data):
    st, _, b = H.req("POST", "/__analysis/upload?ext=wav", body=data,
                     headers={"X-NLM-Request": "1", "Content-Type": "application/octet-stream"})
    r = json.loads(b.decode("utf-8"))
    assert st == 200 and r.get("ok"), r
    return r["audioId"]


def _wait(job, timeout=120):
    end = time.time() + timeout
    seen = set()
    while time.time() < end:
        st, r = H.post_json("/__analysis/status", {"job": job})
        assert st == 200 and r and r.get("ok"), f"状態を取れません: {st} {r}"
        seen.add(r.get('step'))
        if r["state"] in ("done", "error"):
            r['seen'] = seen
            return r
        time.sleep(0.05)
    raise AssertionError(f"打点の仕事が {timeout} 秒で終わりません")


class _Env:
    """環境変数を一時的に変える（開発用の道 NLM_DEV_*）"""

    def __init__(self, **kw):
        self.kw, self.old = kw, {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.old[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return self

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_api_onsets_and_snap(t):
    '''API: 音源を送り /__analysis/onsets（開発用の NLM_DEV_STEMS の分けた音）→ 状態に段（detect・snap）→ 結果は {onsets, snap}。
    /__analysis/onsetSnap に結果の onsets と同じ目盛りを渡すと同じ snap・BPM を倍にすると拍の頭の打点の拍も倍。
    同じ音源で目盛りだけ変えた 2 回目は拾い直さない（控え onsets/<id>.json）'''
    _np()
    s = H.server()
    with tempfile.TemporaryDirectory() as td:
        want = make_stems(td, secs=12.0, sr=22050)
        aid = _upload(wav_bytes(12.0, seed=101))
        with _Env(NLM_DEV_STEMS=td, NLM_DEV_SEPARATOR=None):
            g = grid()
            st, r = H.post_json("/__analysis/onsets", {"audioId": aid, "grid": {**g, "song": "x.wav"}})
            t.ok(st == 200 and r.get("ok"), f"始める {r}")
            r = _wait(r["job"])
            t.eq((r["state"], r["stage"], r["error"], r.get("step")), ("done", "onsets", None, "snap"), "状態")
            res = r["result"]
            t.eq(sorted(res), ["onsets", "snap"], "結果の項目")
            t.eq((res["onsets"]["ver"], res["onsets"]["audio"], res["snap"]["ver"], res["snap"]["grid"]), (1, aid, 2, g), "版・音源・目盛り")
            t.eq(sorted(res["snap"]["parts"]), sorted(["kick", "snare", "hihat", "other", "bass", "vocal"]), "種類")
            t.eq(res["snap"]["parts"]["kick"]["q"], [round(x * 2) * 12 for x in want["kick"]], "キック")
            cache = Path(s.serve.ANALYSIS.root) / "onsets" / (aid + ".json")
            t.ok(cache.is_file(), "拾った打点の控え")
            mt = cache.stat().st_mtime_ns
            st, r2 = H.post_json("/__analysis/onsetSnap", {"onsets": res["onsets"], "grid": g})
            t.eq((st, r2), (200, {"ok": True, "snap": res["snap"]}), "寄せ直し＝同じ")
            g2 = grid(bpm=240.0)
            st, r3 = H.post_json("/__analysis/onsetSnap", {"onsets": res["onsets"], "grid": g2})
            t.eq(r3["snap"]["parts"]["kick"]["q"], [round(x * 4) * 12 for x in want["kick"]], "BPM を倍にすると拍も倍")
            r4 = _wait(H.post_json("/__analysis/onsets", {"audioId": aid, "grid": g2})[1]["job"])
            t.eq(r4["result"]["snap"], r3["snap"], "目盛りを変えた仕事＝寄せ直し")
            t.eq(r4["result"]["onsets"], res["onsets"], "拾った打点は同じ")
            t.eq(cache.stat().st_mtime_ns >= mt and 'detect' not in r4['seen'], True, "拾い直さない（控えを使う）")


def test_api_onsets_errors(t):
    '''打点の API のエラーは種類: 分ける部品も分けた音も無い→no-separator（すぐ）・知らない音源・目盛り・打点の形・合言葉と X-NLM-Request'''
    _np()
    H.server()
    aid = _upload(wav_bytes(8.0, seed=202))
    with _Env(NLM_DEV_STEMS=None, NLM_DEV_SEPARATOR=None, NLM_DEV_SEPARATOR_SCRIPT=None):
        st, r = H.post_json("/__analysis/onsets", {"audioId": aid, "grid": grid()})
        t.eq((st, r), (200, {"ok": False, "error": "no-separator"}), "分ける部品が無い")
    st, r = H.post_json("/__analysis/onsets", {"audioId": "0" * 64, "grid": grid()})
    t.eq(r, {"ok": False, "error": "unknown-audio"}, "知らない音源")
    st, r = H.post_json("/__analysis/onsets", {"audioId": aid, "grid": {**grid(), "bpm": -1}})
    t.eq(r, {"ok": False, "error": "bad-grid"}, "目盛り")
    good = packed_from([0.5, 1.0], 4.0)
    st, r = H.post_json("/__analysis/onsetSnap", {"onsets": {**good, "ver": 99}, "grid": grid()})
    t.eq(r, {"ok": False, "error": "bad-onsets"}, "打点の形")
    st, r = H.post_json("/__analysis/onsetSnap", {"onsets": good, "grid": {"bpm": 120}})
    t.eq(r["ok"], True, "目盛りの省いた項目は既定（無音追加 0・テンポパート無し）")
    st, r = H.post_json("/__analysis/onsetSnap", {"onsets": good, "grid": "x"})
    t.eq(r, {"ok": False, "error": "bad-grid"}, "目盛りが文字")
    for path in ("/__analysis/onsets", "/__analysis/onsetSnap"):
        st, _ = H.post_json(path, {"audioId": aid, "grid": grid()}, token=False)
        t.eq(st, 403, path + " 合言葉なし")
        st, _, _ = H.req("POST", path, body=b"{}")
        t.eq(st, 403, path + " X-NLM-Request なし")


# ---- 分ける部品の口・控え ----

def _svc_wait(svc, job, timeout=120):
    end = time.time() + timeout
    steps = set()
    while time.time() < end:
        r = svc.status(job)
        steps.add(r.get('step'))
        if r["state"] in ("done", "error"):
            r['seen'] = steps
            return r
        time.sleep(0.02)
    raise AssertionError("終わりません")


def test_separator_hook_and_caches(t):
    '''分ける部品の口（stems.separator）: 分けた音は stems/<id>/ に置き（書きかけは残さない）、次は分けない・拾わない。
    拾い方の版（onsets.CALC）が変われば分けた音から拾い直す。分けている間の取り消し・失敗（separate-failed）'''
    _np()
    from song_analysis import onsets as O, service as SV, stems as ST
    calls = {'sep': 0, 'detect': 0}
    real_sep, real_detect, real_calc = ST.separator, O.detect, O.CALC

    def fake_sep(src, out, progress):
        calls['sep'] += 1
        assert os.path.isfile(src)
        progress(0.3)
        make_stems(out, secs=8.0, sr=22050)
        progress(1.0)

    def detect(*a, **k):
        calls['detect'] += 1
        return real_detect(*a, **k)
    with tempfile.TemporaryDirectory() as td, _Env(NLM_DEV_STEMS=None):
        ST.separator, O.detect = (lambda: fake_sep), detect
        try:
            svc = SV.AnalysisService(td)
            data = wav_bytes(8.0, seed=303)
            aid = svc.store(io.BytesIO(data).read, len(data), 'wav')
            r = _svc_wait(svc, svc.start_onsets(aid, grid()))
            t.eq((r['state'], calls), ('done', {'sep': 1, 'detect': 1}), f"分けて拾う {r.get('error')} {r.get('detail')}")
            t.ok(ST.find_in(ST.stems_dir(td, aid)) and not [p for p in os.listdir(os.path.join(td, 'stems')) if '.part' in p], '控えのフォルダ・書きかけは無い')
            r = _svc_wait(svc, svc.start_onsets(aid, grid(bpm=121.0)))
            t.eq((r['state'], calls), ('done', {'sep': 1, 'detect': 1}), '2 回目は分けない・拾わない')
            O.CALC = real_calc + 1
            r = _svc_wait(svc, svc.start_onsets(aid, grid(bpm=122.0)))
            t.eq((r['state'], calls, r['result']['onsets']['calc']), ('done', {'sep': 1, 'detect': 2}, real_calc + 1), '拾い方の版が変われば拾い直す（分けない）')
            V = r['result']['onsets']['parts']['vocal']
            t.ok(len(V['t']) and len(V['rise']) == len(V['dip']) == len(V['t']), '仕事の結果にも立ち上がりと谷の列')
            O.CALC = real_calc
            # 取り消し: 分けている途中で止まり、書きかけのフォルダを残さない
            data2 = wav_bytes(8.0, seed=304)
            aid2 = svc.store(io.BytesIO(data2).read, len(data2), 'wav')
            holder = {}

            def slow_sep(src, out, progress):
                progress(0.1)
                holder['go'] = True
                for _ in range(200):
                    time.sleep(0.02)
                    progress(0.2)
            ST.separator = lambda: slow_sep
            job = svc.start_onsets(aid2, grid())
            end = time.time() + 20
            while not holder.get('go') and time.time() < end:
                time.sleep(0.01)
            svc.cancel(job)
            r = _svc_wait(svc, job)
            t.eq((r['state'], r['error']), ('error', 'cancelled'), '分けている途中の取り消し')
            t.eq([p for p in os.listdir(os.path.join(td, 'stems')) if p.startswith(aid2)], [], '書きかけを残さない')

            def bad_sep(src, out, progress):
                raise ST.SeparateError('boom')
            ST.separator = lambda: bad_sep
            r = _svc_wait(svc, svc.start_onsets(aid2, grid()))
            t.eq((r['state'], r['error'], r.get('detail')), ('error', 'separate-failed', 'boom'), '失敗')
            ST.separator = lambda: (lambda src, out, progress: None)
            r = _svc_wait(svc, svc.start_onsets(aid2, grid(bpm=99.0)))
            t.eq((r['state'], r['error']), ('error', 'separate-failed'), '分けた音を書かない')
        finally:
            ST.separator, O.detect, O.CALC = real_sep, real_detect, real_calc


def test_dev_paths(t):
    '''開発用の道（exe では使わない）: NLM_DEV_STEMS の親のフォルダは元の音源の SHA-256 で曲を探す・NLM_DEV_SEPARATOR は別の Python で
    スクリプトを動かし「NN%」を進み具合にする（失敗は SeparateError）。凍結した時（exe）はどちらも使わない'''
    from song_analysis import stems as ST
    with tempfile.TemporaryDirectory() as td:
        for name, seed in (('a', 1), ('b', 2)):
            d = os.path.join(td, name)
            os.makedirs(os.path.join(d, 'source'))
            for k in ST.STEMS:
                Path(d, k + '.flac').write_bytes(b'x')
            Path(d, 'source', 'song.mp3').write_bytes(b'song-%d' % seed)
        aid = hashlib.sha256(b'song-2').hexdigest()
        with _Env(NLM_DEV_STEMS=td):
            got = ST.find(os.path.join(td, 'nowhere'), aid)
            t.eq(got and os.path.basename(os.path.dirname(got['vocals'])), 'b', '元の音源の SHA-256 で探す')
            t.eq(ST.find(os.path.join(td, 'nowhere'), '0' * 64), None, '無い曲')
            sys.frozen = True
            try:
                t.eq((ST.find(os.path.join(td, 'nowhere'), aid), ST.separator()), (None, None), 'exe では使わない')
            finally:
                del sys.frozen
        with _Env(NLM_DEV_STEMS=os.path.join(td, 'a')):
            t.ok(ST.find(os.path.join(td, 'nowhere'), '1' * 64), '分けた音のフォルダそのもの＝どの音源にも')
        script = Path(td, 'sep.py')
        script.write_text("import sys, os\nout = sys.argv[sys.argv.index('--out') + 1]\n"
                          "print('loading'); print('50%', flush=True)\n"
                          "for k in ('vocals', 'drums', 'bass', 'other'):\n    open(os.path.join(out, k + '.wav'), 'wb').write(b'x')\n"
                          "print('100%')\nsys.exit(int(os.environ.get('FAKE_RC', '0')))\n", encoding='utf-8')
        out = os.path.join(td, 'out')
        os.makedirs(out)
        seen = []
        with _Env(NLM_DEV_SEPARATOR=sys.executable, NLM_DEV_SEPARATOR_SCRIPT=str(script)):
            fn = ST.separator()
            t.ok(fn is not None, '分ける部品の口')
            fn(str(script), out, seen.append)
            t.eq((seen, sorted(os.listdir(out))), ([0.0, 0.5, 1.0], ['bass.wav', 'drums.wav', 'other.wav', 'vocals.wav']), '進み具合・出力')
            with _Env(FAKE_RC='3'):
                try:
                    fn(str(script), out, lambda f: None)
                    t.ok(False, '失敗に気づかない')
                except ST.SeparateError as e:
                    t.ok('100%' in e.detail, f'出力の終わり {e.detail!r}')

            class Stop(Exception):
                pass

            def stop(f):
                if f >= 0.5:
                    raise Stop()
            try:
                fn(str(script), out, stop)
                t.ok(False, '取り消しが通らない')
            except Stop:
                t.ok(True, '取り消し（進み具合の例外）はそのまま上へ')


def test_clean_stems_and_raw(t):
    '''片付け: 最後に使ってから KEEP_SEC を過ぎた分けた音・RAW_KEEP_SEC を過ぎた打点の控え・古い書きかけを消す。使っている音源の物は残す。
    合計が上限を超えたら古い順。分けた音のファイルの時刻は変えない（使った印はフォルダの時刻）'''
    from song_analysis import service as SV, stems as ST
    with tempfile.TemporaryDirectory() as td:
        now = time.time()

        def mk(aid, age, size=10, part=False):
            d = ST.stems_dir(td, aid) + ('.part-0001' if part else '')
            os.makedirs(d)
            for k in ST.STEMS:
                p = Path(d, k + '.flac')
                p.write_bytes(b'x' * size)
                os.utime(p, (now - age, now - age))
            os.utime(d, (now - age, now - age))
            return d
        old, new, busy, part = mk('a' * 64, 20 * 86400), mk('b' * 64, 3600), mk('c' * 64, 30 * 86400), mk('d' * 64, 7 * 3600, part=True)
        os.makedirs(os.path.join(td, 'onsets'))
        raw_old, raw_new = Path(ST.raw_cache(td, 'a' * 64)), Path(ST.raw_cache(td, 'b' * 64))
        for p, age in ((raw_old, 90 * 86400), (raw_new, 86400)):
            p.write_text('{}')
            os.utime(p, (now - age, now - age))
        svc = SV.AnalysisService(td)
        job = SV._Job('onsets', 'c' * 64, {}, ('onsets', 'c' * 64))
        svc.jobs[job.id] = job
        t.eq(svc.clean(now), 3, '消した数')
        t.eq([os.path.isdir(d) for d in (old, new, busy, part)] + [raw_old.exists(), raw_new.exists()], [False, True, True, False, False, True], '残る物')
        mt = os.stat(os.path.join(new, 'vocals.flac')).st_mtime_ns
        ST.touch(td, 'b' * 64)
        t.eq((os.stat(os.path.join(new, 'vocals.flac')).st_mtime_ns, os.stat(new).st_mtime > now - 60), (mt, True), '使った印はフォルダの時刻')
        mk('e' * 64, 600, size=400)
        keep = ST.KEEP_BYTES
        ST.KEEP_BYTES = 1000
        try:
            ST.clean(td, now, busy={'c' * 64})
        finally:
            ST.KEEP_BYTES = keep
        t.eq(sorted(os.listdir(os.path.join(td, 'stems'))), ['b' * 64, 'c' * 64], '上限を超えた分は古い順（今使った b は新しい・使用中は残す）')
