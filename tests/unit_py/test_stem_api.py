"""パートの音を聞く（打点モードの溝の 🎧・js/onsets/stem-play.js）の裏側: serve.py の /__analysis/stems・stem・separate と
song_analysis/service.py の stem_parts・stem_file・start_separate。分けた音の控え（stems/<id>/）は作り物（中身は何でもよい）・
分ける部品は偽物（stems.separator を差し替える）。docs/開発メモ/打点.md「パートの音を聞く」"""
import hashlib
import io
import json
import os
import shutil
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT))


def _wav(secs=6.0, sr=8000, seed=0):
    """元の音源の作り物（標準の部品だけ・seed で中身＝音源の id を変える）"""
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes((seed * 7 + i * 13) % 256 for i in range(int(secs * sr) * 2)))
    return bio.getvalue()


def _upload(data):
    st, _, b = H.req("POST", "/__analysis/upload?ext=wav", body=data,
                     headers={"X-NLM-Request": "1", "Content-Type": "application/octet-stream"})
    r = json.loads(b.decode("utf-8"))
    assert st == 200 and r.get("ok"), r
    return r["audioId"]


def _put_stems(root, aid, names=("vocals", "drums", "bass", "other"), ext="flac"):
    """控えの分けた音（作り物）を stems/<id>/ に置く → {名前: 中身}"""
    d = Path(root, "stems", aid)
    d.mkdir(parents=True, exist_ok=True)
    out = {}
    for i, k in enumerate(names):
        data = (k.encode() + b"-" + bytes(range(256))) * (40 + i)
        Path(d, f"{k}.{ext}").write_bytes(data)
        out[k] = data
    return out


def _post_raw(path, obj, **kw):
    """(状態, ヘッダー, 本体のバイト)"""
    return H.req("POST", path, headers={"Content-Type": "application/json", "X-NLM-Request": "1"}, body=json.dumps(obj).encode("utf-8"), **kw)


def _wait(job, timeout=60):
    end = time.time() + timeout
    seen = set()
    while time.time() < end:
        st, r = H.post_json("/__analysis/status", {"job": job})
        assert st == 200 and r and r.get("ok"), f"状態を取れません: {st} {r}"
        seen.add(r.get("step"))
        if r["state"] in ("done", "error"):
            r["seen"] = seen
            return r
        time.sleep(0.03)
    raise AssertionError(f"仕事が {timeout} 秒で終わりません")


def test_stems_and_stem(t):
    '''API: /__analysis/stems＝分けた音のあるなしと大きさ（無ければ {}）・/__analysis/stem＝1 パートの中身をそのまま（FLAC は audio/flac・WAV は audio/wav・
    X-NLM-File）。受けるのは音源の id（64 字の 16 進）とパートの名前（4 つ）だけ＝形が違えば bad-request・無いパートは no-stems。使った印は控えのフォルダの時刻'''
    s = H.server()
    root = s.serve.ANALYSIS.root
    aid = hashlib.sha256(b"stem-api-1").hexdigest()
    st, r = H.post_json("/__analysis/stems", {"audioId": aid})
    t.eq((st, r), (200, {"ok": True, "parts": {}}), "分けた音が無い＝空")
    want = _put_stems(root, aid, names=("vocals", "drums", "other"))
    bass = _put_stems(root, aid, names=("bass",), ext="wav")["bass"]
    d = Path(root, "stems", aid)
    old = time.time() - 5 * 86400
    os.utime(d, (old, old))
    st, r = H.post_json("/__analysis/stems", {"audioId": aid})
    t.eq(r, {"ok": True, "parts": {"vocals": len(want["vocals"]), "drums": len(want["drums"]), "bass": len(bass), "other": len(want["other"])}}, "あるパートと大きさ")
    t.ok(d.stat().st_mtime > time.time() - 60, "使った印（控えのフォルダの時刻）")
    for k in ("vocals", "drums", "other"):
        st, hd, body = _post_raw("/__analysis/stem", {"audioId": aid, "part": k})
        t.eq((st, hd.get("Content-Type"), hd.get("X-NLM-File"), hd.get("Content-Length"), body == want[k]),
             (200, "audio/flac", "1", str(len(want[k])), True), f"{k} の中身")
    st, hd, body = _post_raw("/__analysis/stem", {"audioId": aid, "part": "bass"})
    t.eq((st, hd.get("Content-Type"), body == bass), (200, "audio/wav", True), "WAV の分けた音")
    for bad in ({"audioId": aid, "part": "vocal"}, {"audioId": aid, "part": "../vocals"}, {"audioId": aid, "part": None},
                {"audioId": aid.upper(), "part": "vocals"}, {"audioId": "../" + aid[3:], "part": "vocals"}, {"audioId": 5, "part": "vocals"}, {}):
        st, r = H.post_json("/__analysis/stem", bad)
        t.eq((st, r), (200, {"ok": False, "error": "bad-request"}), f"形が違う {bad}")
    for bad in ({"audioId": "x" * 64}, {"audioId": None}, {"audioId": aid + "0"}):
        st, r = H.post_json("/__analysis/stems", bad)
        t.eq(r, {"ok": False, "error": "bad-request"}, f"stems の形が違う {bad}")
    aid2 = hashlib.sha256(b"stem-api-2").hexdigest()
    _put_stems(root, aid2, names=("vocals", "drums", "other"))
    st, r = H.post_json("/__analysis/stem", {"audioId": aid2, "part": "bass"})
    t.eq(r, {"ok": False, "error": "no-stems"}, "無いパート（ベースは無くてもよい）")
    st, r = H.post_json("/__analysis/stem", {"audioId": hashlib.sha256(b"none").hexdigest(), "part": "vocals"})
    t.eq(r, {"ok": False, "error": "no-stems"}, "分けた音が無い音源")
    _put_stems(root, aid2, names=("bass",))
    os.remove(Path(root, "stems", aid2, "vocals.flac"))
    st, r = H.post_json("/__analysis/stems", {"audioId": aid2})
    t.eq(r, {"ok": True, "parts": {}}, "要る音（歌・ドラム・その他）が欠けた控えは無い物と同じ")
    for path in ("/__analysis/stems", "/__analysis/stem", "/__analysis/separate"):
        st, _ = H.post_json(path, {"audioId": aid, "part": "vocals"}, token=False)
        t.eq(st, 403, path + " 合言葉なし")
        st, _, _ = H.req("POST", path, body=b'{"audioId":"' + aid.encode() + b'"}')
        t.eq(st, 403, path + " X-NLM-Request なし")
    shutil.rmtree(Path(root, "stems", aid), ignore_errors=True)
    shutil.rmtree(Path(root, "stems", aid2), ignore_errors=True)


def test_separate_job(t):
    '''API: /__analysis/separate＝分けるだけの仕事（打点は拾わない・段 separate・進み具合は 0.98 まで）→ 結果は {parts}。分けた音があればすぐ済む（分けない）・
    分けた音も分ける部品も無ければすぐ no-separator・送っていない音源は unknown-audio。結果は覚えない（控えが消えたら次は分け直す）・
    取り消し（書きかけを残さない）・失敗は separate-failed'''
    s = H.server()
    from song_analysis import stems as ST
    root = s.serve.ANALYSIS.root
    real = ST.separator
    calls = []

    def fake(src, out, progress):
        calls.append(src)
        assert os.path.isfile(src)
        progress(0.4)
        for k in ST.STEMS:   # out＝stems/<id>.part-xxx（書きかけのフォルダ）に 4 つ
            Path(out, k + ".flac").write_bytes(k.encode() * 100)
        progress(1.0)
    try:
        aid = _upload(_wav(seed=11))
        ST.separator = lambda: None
        st, r = H.post_json("/__analysis/separate", {"audioId": aid})
        t.eq((st, r), (200, {"ok": False, "error": "no-separator"}), "分ける部品も分けた音も無い＝すぐ no-separator")
        st, r = H.post_json("/__analysis/separate", {"audioId": hashlib.sha256(b"never-sent").hexdigest()})
        t.eq(r, {"ok": False, "error": "unknown-audio"}, "送っていない音源")
        st, r = H.post_json("/__analysis/separate", {"audioId": "../x"})
        t.eq(r, {"ok": False, "error": "unknown-audio"}, "id の形が違う")
        ST.separator = lambda: fake
        r = _wait(H.post_json("/__analysis/separate", {"audioId": aid})[1]["job"])
        t.eq((r["state"], r["stage"], r["error"], r["progress"]), ("done", "separate", None, 1.0), f"分けた {r.get('detail')}")
        t.ok("separate" in r["seen"], f"段 separate（見えた段 {r['seen']}）")
        t.eq(sorted(r["result"]["parts"]), ["bass", "drums", "other", "vocals"], "結果のパート")
        t.eq(len(calls), 1, "分けた回数")
        t.ok(not Path(root, "onsets", aid + ".json").exists(), "打点は拾わない（拾った打点の控えを作らない）")
        t.eq([p for p in os.listdir(Path(root, "stems")) if p.startswith(aid) and ".part" in p], [], "書きかけを残さない")
        st, r2 = H.post_json("/__analysis/stems", {"audioId": aid})
        t.eq(r2["parts"], r["result"]["parts"], "stems で同じパートが見える")
        r = _wait(H.post_json("/__analysis/separate", {"audioId": aid})[1]["job"])
        t.eq((r["state"], len(calls)), ("done", 1), "分けた音があれば分けない")
        ST.separator = lambda: None
        r = _wait(H.post_json("/__analysis/separate", {"audioId": aid})[1]["job"])
        t.eq((r["state"], sorted(r["result"]["parts"])), ("done", ["bass", "drums", "other", "vocals"]), "分けた音があれば部品が無くても済む")
        shutil.rmtree(Path(root, "stems", aid))
        ST.separator = lambda: fake
        r = _wait(H.post_json("/__analysis/separate", {"audioId": aid})[1]["job"])
        t.eq((r["state"], len(calls)), ("done", 2), "控えが消えたら分け直す（結果を覚えない）")
        # 取り消し
        aid2 = _upload(_wav(seed=12))
        hold = {}

        def slow(src, out, progress):
            hold["go"] = True
            for _ in range(300):
                time.sleep(0.02)
                progress(0.3)
        ST.separator = lambda: slow
        job = H.post_json("/__analysis/separate", {"audioId": aid2})[1]["job"]
        end = time.time() + 20
        while not hold.get("go") and time.time() < end:
            time.sleep(0.01)
        H.post_json("/__analysis/cancel", {"job": job})
        r = _wait(job)
        t.eq((r["state"], r["error"]), ("error", "cancelled"), "分けている途中の取り消し")
        t.eq([p for p in os.listdir(Path(root, "stems")) if p.startswith(aid2)], [], "書きかけを残さない")

        def bad(src, out, progress):
            raise ST.SeparateError("boom")
        ST.separator = lambda: bad
        r = _wait(H.post_json("/__analysis/separate", {"audioId": aid2})[1]["job"])
        t.eq((r["state"], r["error"]), ("error", "separate-failed"), "失敗")
        shutil.rmtree(Path(root, "stems", aid), ignore_errors=True)
    finally:
        ST.separator = real
