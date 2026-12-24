"""分けた音の波形（打点モードのラインの後ろ・js/onsets/stem-wave.js）の裏側: serve.py の /__analysis/stemWave・song_analysis/stem_wave.py と
service.py の stem_wave。分けた音は作り物の FLAC（決まった時刻に鳴る音）。docs/開発メモ/打点.md「分けた音の波形」"""
import base64
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT))

HOP = 128 / 22050
PARTS = ("vocals", "drums", "bass", "other")


def _aid(name):
    return hashlib.sha256(b"stem-wave-" + name.encode()).hexdigest()


def _tone(at, amp, secs=4.0, sr=44100, length=0.5, right_only=False):
    """at 秒から length 秒だけ鳴る 400Hz の音（ステレオ・始まりの標本からすぐ amp の大きさ＝矩形波）"""
    import numpy as np
    n = int(secs * sr)
    tt = np.arange(n) / sr
    y = np.where((tt >= at) & (tt < at + length), amp * np.sign(np.cos(2 * np.pi * 400 * (tt - at)) + 1e-9), 0.0)
    return np.stack([y * (0 if right_only else 1), y], axis=1), sr


def _put(root, aid, sounds):
    """{名前: (音, 速さ)} を stems/<id>/ に置く"""
    import soundfile as sf
    d = Path(root, "stems", aid)
    d.mkdir(parents=True, exist_ok=True)
    for k, (y, sr) in sounds.items():
        sf.write(str(d / f"{k}.flac"), y, sr, format="FLAC")
    return d


def _four(**over):
    s = {"vocals": _tone(1.0, 0.5), "drums": _tone(2.0, 0.4), "bass": _tone(0.0, 0.25), "other": _tone(3.0, 0.3)}
    s.update(over)
    return s


def _wave(aid):
    st, r = H.post_json("/__analysis/stemWave", {"audioId": aid})
    assert st == 200, (st, r)
    return r


def _vals(r, part):
    return list(base64.b64decode(r["parts"][part]))


def _cache(root, aid):
    return Path(root, "waves", aid + ".json")


def _rm(root, *aids):
    for a in aids:
        shutil.rmtree(Path(root, "stems", a), ignore_errors=True)
        _cache(root, a).unlink(missing_ok=True)


def test_values(t):
    '''値: 間隔は元の音源の秒に固定（128/22050 秒）・鳴り始めた間隔から値が出る（前には出ない）・片方のチャンネルだけの音も・速さの違う分けた音も同じ秒・
    パートごとに一番大きい所が 255・ほとんど鳴っていないパート（-40dB）の雑音は小さいまま。分けた音のファイルの時刻は変えない'''
    s = H.server()
    root = s.serve.ANALYSIS.root
    aid = _aid("values")
    d = _put(root, aid, _four(vocals=_tone(1.0, 0.5, right_only=True), drums=_tone(2.0, 0.4, sr=48000), bass=_tone(0.0, 0.005, length=4.0)))
    before = {p.name: p.stat().st_mtime_ns for p in d.iterdir()}
    r = _wave(aid)
    t.eq((r["ok"], r["ver"], r["hop"], sorted(r["parts"])), (True, 1, [128, 22050], sorted(PARTS)), "形")
    t.ok(abs(r["n"] * HOP - 4.0) < HOP, f"数×間隔＝音の長さ（{r['n']}）")
    t.eq({len(_vals(r, k)) for k in PARTS}, {r["n"]}, "どのパートも n 個")
    for k, at in (("vocals", 1.0), ("drums", 2.0), ("other", 3.0)):
        v = _vals(r, k)
        first = next(i for i, x in enumerate(v) if x)
        last = max(i for i, x in enumerate(v) if x)
        t.eq(first, int(at / HOP), f"{k}: 鳴り始めた間隔（{at} 秒）から")
        t.ok(0 <= last - int((at + 0.5) / HOP) <= 2, f"{k}: 終わりは 2 つまで延びる（{last}）")
        t.eq(set(v[first:last + 1]), {255}, f"{k}: 鳴っている間は 255（パートごとにそろえる）")
    quiet = max(_vals(r, "bass"))
    t.ok(0 < quiet < 30, f"ほとんど鳴っていないパートは小さいまま（{quiet}／255）")
    t.eq({p.name: p.stat().st_mtime_ns for p in d.iterdir()}, before, "分けた音のファイルの時刻はそのまま")
    _rm(root, aid)


def test_low_note_and_silence(t):
    '''低い音（40Hz）でも、波の谷で値が落ちない。曲全体がほぼ無音なら大きく見せない'''
    import numpy as np
    s = H.server()
    root = s.serve.ANALYSIS.root
    a1, a2 = _aid("low"), _aid("silent")
    tt = np.arange(44100 * 4) / 44100
    low = 0.4 * np.sin(2 * np.pi * 40 * tt)
    _put(root, a1, _four(bass=(np.stack([low, low], axis=1), 44100)))
    v = _vals(_wave(a1), "bass")[4:-4]
    t.ok(min(v) > 180, f"40Hz の一定の音の一番小さい値（{min(v)}）")
    noise = np.random.default_rng(1).uniform(-1e-4, 1e-4, (44100 * 2, 2))
    _put(root, a2, {k: (noise, 44100) for k in PARTS})
    r = _wave(a2)
    t.ok(max(max(_vals(r, k)) for k in PARTS) < 40, "ほぼ無音の曲は小さいまま")
    _rm(root, a1, a2)


def test_guards(t):
    '''守り: 受けるのは音源の id だけ（形が違えば bad-request）・合言葉と X-NLM-Request が要る・分けた音も控えも無ければ空（エラーにしない）・ベースは無くてよい'''
    s = H.server()
    root = s.serve.ANALYSIS.root
    for bad in (None, 5, "", "x" * 64, "A" * 64, "../" + "a" * 61, "a" * 65, ["a" * 64]):
        st, r = H.post_json("/__analysis/stemWave", {"audioId": bad})
        t.eq((st, r), (200, {"ok": False, "error": "bad-request"}), f"形の違う id {bad!r}")
    t.eq(_wave(_aid("none")), {"ok": True, "parts": {}}, "分けた音も控えも無い＝空")
    t.ok(not _cache(root, _aid("none")).exists(), "空は控えない")
    st, _ = H.post_json("/__analysis/stemWave", {"audioId": _aid("none")}, token=False)
    t.eq(st, 403, "合言葉なし")
    st, _, _ = H.req("POST", "/__analysis/stemWave", body=json.dumps({"audioId": _aid("none")}).encode())
    t.eq(st, 403, "X-NLM-Request なし")
    aid = _aid("nobass")
    snd = _four()
    del snd["bass"]
    _put(root, aid, snd)
    t.eq(sorted(_wave(aid)["parts"]), ["drums", "other", "vocals"], "ベースの無い控え")
    _rm(root, aid)


def test_cache(t):
    '''控え: 2 回目は計算しない・分けた音が片付けで消えても出せる・分けた音を作り直したら作り直す・壊れた控えは作り直す・決め方の版が違えば作り直す
    （分けた音が消えていれば古い版のまま出す）'''
    s = H.server()
    root = s.serve.ANALYSIS.root
    from song_analysis import stem_wave
    aid = _aid("cache")
    _put(root, aid, _four())
    orig, calls = stem_wave.make, []
    stem_wave.make = lambda paths, workers=1: calls.append(1) or orig(paths, workers)
    try:
        r1 = _wave(aid)
        t.eq((_wave(aid) == r1, len(calls)), (True, 1), "2 回目は控えから（計算しない）")
        time.sleep(0.01)
        _put(root, aid, _four(vocals=_tone(0.5, 0.5, secs=5.0)))
        r2 = _wave(aid)
        t.eq((len(calls), next(i for i, x in enumerate(_vals(r2, "vocals")) if x)), (2, int(0.5 / HOP)), "分けた音を作り直した＝控えも作り直す")
        for broken in ("{", "[]", json.dumps({"calc": stem_wave.CALC, "src": None, "wave": {}})):
            _cache(root, aid).write_text(broken, encoding="utf-8")
            t.eq(_wave(aid), r2, "壊れた控えは作り直す")
        c = json.loads(_cache(root, aid).read_text(encoding="utf-8"))
        for wave in ({**c["wave"], "n": c["wave"]["n"] + 1}, {**c["wave"], "ver": 99}, {**c["wave"], "parts": {"x": c["wave"]["parts"]["bass"]}}, {**c["wave"], "hop": [0, 1]}):
            t.eq(stem_wave.check(wave), None, "形の違う控えは使わない")
        _cache(root, aid).write_text(json.dumps({**c, "calc": stem_wave.CALC + 1}), encoding="utf-8")
        n = len(calls)
        t.eq((_wave(aid) == r2, len(calls)), (True, n + 1), "決め方の版が違う＝作り直す")
        _cache(root, aid).write_text(json.dumps({**c, "calc": stem_wave.CALC + 1}), encoding="utf-8")
        shutil.rmtree(Path(root, "stems", aid))
        t.eq((_wave(aid) == r2, len(calls)), (True, n + 1), "分けた音が消えた後も控えから（版が古くても）")
        t.eq(list(Path(root, "waves").glob("*.tmp")), [], "書きかけを残さない")
    finally:
        stem_wave.make = orig
        _rm(root, aid)


def test_broken_stem(t):
    '''読めないパート（壊れたファイル）は入れない・そろっていない物は控えない（直ればそろった物を控える）'''
    s = H.server()
    root = s.serve.ANALYSIS.root
    aid = _aid("broken")
    d = _put(root, aid, _four())
    good = (d / "other.flac").read_bytes()
    (d / "other.flac").write_bytes(b"not a flac")
    t.eq(sorted(_wave(aid)["parts"]), ["bass", "drums", "vocals"], "読めたパートだけ")
    t.ok(not _cache(root, aid).exists(), "控えない")
    (d / "other.flac").write_bytes(good)
    t.eq((sorted(_wave(aid)["parts"]), _cache(root, aid).exists()), (sorted(PARTS), True), "直れば全部・控える")
    _rm(root, aid)


def test_long_song(t):
    '''長い曲: 数の上限を超えたら 2 つずつ最大でまとめる（間隔が 2 倍・4 倍…）。読む単位の境目をまたいでも、答えは同じ'''
    H.server()
    from song_analysis import stem_wave, stems
    import tempfile
    root = tempfile.mkdtemp(prefix="nlm_wave_test_")
    keep = stem_wave.MAX_BINS, stem_wave.BLOCK
    try:
        d = _put(root, _aid("long"), _four())
        found = stems.find_in(str(d))
        full, _ = stem_wave.make(found)
        stem_wave.BLOCK = 7
        t.eq(stem_wave.make(found, workers=4)[0], full, "読む単位・同時に読む数が違っても同じ")
        stem_wave.MAX_BINS = 200
        r, _ = stem_wave.make(found)
        n = full["n"]
        mul = 1
        while n > 200:
            n, mul = (n + 1) // 2, mul * 2
        t.eq((r["hop"], r["n"]), ([128 * mul, 22050], n), f"{full['n']} 個 → {n} 個（間隔 {mul} 倍）")
        v, w = _vals(full, "drums"), _vals(r, "drums")
        t.eq(w, [max(v[i * mul:(i + 1) * mul]) for i in range(n)], "まとめた値＝その間の最大")
        t.ok(keep[0] * 4 * 4 / 3 < 800_000, "上限いっぱいの答えの大きさ（4 パート・800KB 未満）")
    finally:
        stem_wave.MAX_BINS, stem_wave.BLOCK = keep
        shutil.rmtree(root, ignore_errors=True)


def test_clean(t):
    '''片付け: 波形の控えは、拾った打点の控えと同じ期間（60 日）残す・使えば延びる・使っている音源の物は残す'''
    s = H.server()
    svc = s.serve.ANALYSIS
    from song_analysis import stems
    a, b, c = _aid("old"), _aid("new"), _aid("busy")
    for x in (a, b, c):
        _put(svc.root, x, _four())
        _wave(x)
        shutil.rmtree(Path(svc.root, "stems", x))
    now = time.time()
    for x, days in ((a, 61), (b, 59), (c, 61)):
        os.utime(_cache(svc.root, x), (now - days * 86400,) * 2)
    stems.clean(svc.root, now, busy=(c,))
    t.eq([_cache(svc.root, x).exists() for x in (a, b, c)], [False, True, True], "61 日は消す・59 日と使っている物は残す")
    _wave(b)
    t.ok(_cache(svc.root, b).stat().st_mtime > now - 60, "使えば時刻が新しくなる（期間が延びる）")
    _rm(svc.root, a, b, c)


def test_not_blocking(t):
    '''計算している間も、ほかの要求（解析の状態・分けた音のあるなし・画面のファイル・別の曲の控え）はすぐ答える。同じ曲を同時に頼んでも計算は 1 回'''
    s = H.server()
    root = s.serve.ANALYSIS.root
    from song_analysis import stem_wave
    aid, other = _aid("slow"), _aid("cached")
    _put(root, aid, _four())
    _put(root, other, _four())
    want = _wave(other)
    orig, go, started, calls = stem_wave.make, threading.Event(), threading.Event(), []

    def slow(paths, workers=1):
        calls.append(1)
        started.set()
        assert go.wait(20)
        return orig(paths, workers)
    stem_wave.make = slow
    got = []
    ths = [threading.Thread(target=lambda: got.append(_wave(aid))) for _ in range(2)]
    try:
        for th in ths:
            th.start()
        t.ok(started.wait(10), "計算が始まった")
        t0 = time.perf_counter()
        t.eq(H.post_json("/__analysis/status", {"job": "nope"})[1]["error"], "unknown-job", "解析の状態")
        t.eq(len(H.post_json("/__analysis/stems", {"audioId": aid})[1]["parts"]), 4, "分けた音のあるなし")
        t.eq(H.req("GET", "/js/onsets/stem-wave.js")[0], 200, "画面のファイル")
        t.eq(_wave(other), want, "別の曲の控え")
        dt = time.perf_counter() - t0
        t.ok(dt < 5 and not got, f"計算の終わりを待たずに答える（4 つで {dt:.2f} 秒）")
    finally:
        go.set()
        for th in ths:
            th.join(20)
        stem_wave.make = orig
    t.eq((len(calls), len(got), got[0] == got[1], sorted(got[0]["parts"])), (1, 2, True, sorted(PARTS)), "同じ曲の 2 つの要求＝計算は 1 回・同じ答え")
    _rm(root, aid, other)
