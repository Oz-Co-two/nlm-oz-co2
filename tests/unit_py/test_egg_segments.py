"""song.egg の変換（serve.py の /__convert/toOgg）: 無音追加と、Musicの配置（分割・トリム）の切り貼り、曲の音量補正、曲の終わりのフェードアウト。
ffmpeg が無い環境では飛ばす。出来た OGG を ffmpeg で WAV に戻し、「ピッ」の位置で切り貼りの結果を確かめる"""
import io
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

RATE = 22050


def _beep_wav(beeps, seconds=14):
    """beeps（秒）の位置にだけ 0.1秒の「ピッ」がある WAV（モノラル16bit）"""
    n = int(seconds * RATE)
    smp = [0.0] * n
    for b in beeps:
        st = int(b * RATE)
        for k in range(int(0.1 * RATE)):
            if st + k < n:
                smp[st + k] = 0.7 * math.sin(2 * math.pi * 1000 * k / RATE)
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(v * 32767)) for v in smp))
    return bio.getvalue()


def _convert(t, query, body):
    st, hd, out = H.req("POST", "/__convert/toOgg?" + query, headers={"X-NLM-Request": "1"}, body=body)
    t.eq(st, 200, "status")
    t.ok(out[:4] == b"OggS", f"OGGが返る: {out[:120]!r}")
    return out


def _beeps_in(ogg):
    """OGG を WAV に戻し、0.1秒より長く続く音のかたまりの開始秒と、全体の長さ（秒）"""
    with tempfile.TemporaryDirectory() as td:
        src, dst = Path(td, "a.ogg"), Path(td, "a.wav")
        src.write_bytes(ogg)
        subprocess.run([shutil.which("ffmpeg"), "-y", "-i", str(src), "-ac", "1", "-ar", str(RATE), str(dst)],
                       capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with wave.open(str(dst), "rb") as w:
            raw = w.readframes(w.getnframes())
    vals = struct.unpack("<%dh" % (len(raw) // 2), raw)
    win = int(0.01 * RATE)   # 10msごとの最大振幅
    starts, on = [], False
    for i in range(0, len(vals) - win, win):
        loud = max(abs(v) for v in vals[i:i + win]) > 6000
        if loud and not on:
            starts.append(round(i / RATE, 2))
        on = loud
    return starts, len(vals) / RATE


def _peak(ogg):
    """OGG を WAV に戻した時の最大振幅（0〜1）"""
    with tempfile.TemporaryDirectory() as td:
        src, dst = Path(td, "a.ogg"), Path(td, "a.wav")
        src.write_bytes(ogg)
        subprocess.run([shutil.which("ffmpeg"), "-y", "-i", str(src), "-ac", "1", "-ar", str(RATE), str(dst)],
                       capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with wave.open(str(dst), "rb") as w:
            raw = w.readframes(w.getnframes())
    return max(abs(v) for v in struct.unpack("<%dh" % (len(raw) // 2), raw)) / 32767


def _need_ffmpeg(t):
    if not shutil.which("ffmpeg"):
        t.skip("ffmpeg が無い環境")


def test_egg_lead_in(t):
    '''無音追加（leadInMs）: 先頭に無音を足すだけ＝「ピッ」が足した分だけ遅れる（これまでの動き）'''
    _need_ffmpeg(t)
    starts, dur = _beeps_in(_convert(t, "ext=wav&leadInMs=500", _beep_wav([1, 9])))
    t.eq([round(s, 1) for s in starts], [1.5, 9.5], "「ピッ」の位置（秒）")
    t.ok(abs(dur - 14.5) < 0.1, f"長さ 14.5秒: {dur:.2f}")


def test_egg_segments_cut_and_move(t):
    '''Musicの切り貼り: 0〜4秒を先頭に、8〜12秒を4秒目に並べる＝元の1秒・9秒の「ピッ」が1秒・5秒に来て、長さは8秒'''
    _need_ffmpeg(t)
    segs = quote(json.dumps([[0, 4, 0], [8, 12, 4]]))
    starts, dur = _beeps_in(_convert(t, "ext=wav&segs=" + segs, _beep_wav([1, 6, 9])))
    t.eq([round(s, 1) for s in starts], [1.0, 5.0], "「ピッ」の位置（元の6秒は切り取った区間なので鳴らない）")
    t.ok(abs(dur - 8.0) < 0.1, f"長さ 8秒: {dur:.2f}")


def test_egg_segments_gap_and_order(t):
    '''区間の間は無音・並べる順は書き出し先の位置どおり（元の9秒を先、元の1秒を後に並べ替えられる）'''
    _need_ffmpeg(t)
    segs = quote(json.dumps([[8, 10, 2], [0, 2, 6]]))   # 元の8〜10秒→2秒目、元の0〜2秒→6秒目（間の4〜6秒は無音）
    starts, dur = _beeps_in(_convert(t, "ext=wav&segs=" + segs, _beep_wav([1, 9])))
    t.eq([round(s, 1) for s in starts], [3.0, 7.0], "「ピッ」の位置（元の9秒→3秒、元の1秒→7秒）")
    t.ok(abs(dur - 8.0) < 0.1, f"長さ 8秒: {dur:.2f}")


def test_egg_gain(t):
    '''音量補正（gainDb）: 「ピッ」の振幅（元は0.7）が -6dB で半分になる。無音追加・切り貼りと一緒でも効き、位置は変わらない'''
    _need_ffmpeg(t)
    wav = _beep_wav([1, 9])
    p0 = _peak(_convert(t, "ext=wav", wav))
    t.ok(abs(p0 - 0.7) < 0.05, f"補正なしの振幅 0.7: {p0:.3f}")
    p = _peak(_convert(t, "ext=wav&gainDb=-6", wav))
    t.ok(abs(p - 0.35) < 0.03, f"-6dB で 0.35: {p:.3f}")
    ogg = _convert(t, "ext=wav&leadInMs=500&gainDb=-6", wav)
    t.ok(abs(_peak(ogg) - 0.35) < 0.03, f"無音追加と一緒: {_peak(ogg):.3f}")
    starts, dur = _beeps_in(_convert(t, "ext=wav&leadInMs=500&gainDb=3", wav))
    t.eq([round(s, 1) for s in starts], [1.5, 9.5], "無音追加と一緒でも「ピッ」の位置は無音追加の分だけ遅れる")
    ogg = _convert(t, "ext=wav&gainDb=-6&segs=" + quote(json.dumps([[0, 4, 0], [8, 12, 4]])), wav)
    t.ok(abs(_peak(ogg) - 0.35) < 0.03, f"切り貼りと一緒: {_peak(ogg):.3f}")
    starts, dur = _beeps_in(_convert(t, "ext=wav&gainDb=3&segs=" + quote(json.dumps([[0, 4, 0], [8, 12, 4]])), wav))
    t.eq([round(s, 1) for s in starts], [1.0, 5.0], "切り貼りと一緒でも「ピッ」の位置は切り貼りどおり")


def test_egg_gain_rejects_bad_input(t):
    '''音量補正の値がおかしい（数でない・範囲外・無限）時は変換せず bad-gain（空の値は parse_qs が捨てる＝指定なしと同じ）'''
    for bad in ("x", "41", "-41", "inf", "nan", "1e999"):
        st, hd, body = H.req("POST", "/__convert/toOgg?ext=wav&gainDb=" + quote(bad),
                             headers={"X-NLM-Request": "1"}, body=_beep_wav([1], seconds=2))
        if not shutil.which("ffmpeg"):
            t.eq(json.loads(body).get("error"), "ffmpeg-not-found", "ffmpeg無し")
            continue
        t.eq(json.loads(body), {"ok": False, "error": "bad-gain"}, f"音量補正 {bad!r}")


def test_egg_segments_rejects_bad_input(t):
    '''切り貼り表がおかしい（負の秒・終わりが開始より前・数でない・多すぎる）時は変換せず bad-segs'''
    for bad in ([[-1, 2, 0]], [[3, 2, 0]], [["a", 2, 0]], [[0, 1, float("nan")]], [[0, 1, 0]] * 1001, [], "x"):
        st, hd, body = H.req("POST", "/__convert/toOgg?ext=wav&segs=" + quote(json.dumps(bad)),
                             headers={"X-NLM-Request": "1"}, body=_beep_wav([1], seconds=2))
        if not shutil.which("ffmpeg"):
            t.eq(json.loads(body).get("error"), "ffmpeg-not-found", "ffmpeg無し")
            continue
        t.eq(json.loads(body), {"ok": False, "error": "bad-segs"}, f"切り貼り表 {str(bad)[:40]}")


def _tone_wav(seconds, amp=0.5):
    """鳴り続ける音（モノラル16bit・440Hz）"""
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(amp * 32767 * math.sin(2 * math.pi * 440 * i / RATE))) for i in range(int(seconds * RATE))))
    return bio.getvalue()


def _levels(ogg, at):
    """OGG を WAV に戻し、at（秒）のまわり 50ms の振幅（正弦波の頂点・0〜1）の並びと、全体の長さ"""
    with tempfile.TemporaryDirectory() as td:
        src, dst = Path(td, "a.ogg"), Path(td, "a.wav")
        src.write_bytes(ogg)
        subprocess.run([shutil.which("ffmpeg"), "-y", "-i", str(src), "-ac", "1", "-ar", str(RATE), str(dst)],
                       capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with wave.open(str(dst), "rb") as w:
            raw = w.readframes(w.getnframes())
    v = struct.unpack("<%dh" % (len(raw) // 2), raw)
    out = []
    for s in at:
        a, b = max(0, int((s - 0.025) * RATE)), min(len(v), int((s + 0.025) * RATE))
        out.append(math.sqrt(2 * sum(x * x for x in v[a:b]) / max(1, b - a)) / 32767)
    return out, len(v) / RATE


def _near_levels(t, got, want, msg):
    t.ok(all(abs(g - w) < 0.03 for g, w in zip(got, want)), f"{msg}: {[round(g, 3) for g in got]} / {want}")


def test_egg_fade_out(t):
    '''曲の終わりを詰めて、フェードアウト: 10 秒の曲を 8 秒で切り、6 秒から 2 秒で下げる＝長さは 8 秒・6 秒まではそのまま・7 秒で半分・終わりはほぼ 0（まっすぐ下がる）'''
    _need_ffmpeg(t)
    wav = _tone_wav(10)
    lv, dur = _levels(_convert(t, "ext=wav&fadeAt=6&fadeOut=2&segs=" + quote(json.dumps([[0, 8, 0]])), wav), [1, 5.9, 6.5, 7, 7.5, 7.96])
    t.ok(abs(dur - 8) < 0.05, f"長さ 8 秒: {dur:.3f}")
    _near_levels(t, lv, [0.5, 0.5, 0.375, 0.25, 0.125, 0.01], "大きさ")


def test_egg_fade_with_others(t):
    '''フェードアウトは、分割・無音追加・音量補正と一緒でも「書き出す曲の秒」で掛かる。Music を切っていなくても（区間の表が無くても）効く'''
    _need_ffmpeg(t)
    wav = _tone_wav(10)
    segs = quote(json.dumps([[0, 3, 0], [5, 9, 4]]))   # 0〜3 秒と 4〜8 秒に鳴る（3〜4 秒は無音）
    lv, dur = _levels(_convert(t, "ext=wav&gainDb=-6&fadeAt=6&fadeOut=2&segs=" + segs, wav), [1, 3.5, 5, 7, 7.96])
    t.ok(abs(dur - 8) < 0.05, f"分割: 長さ 8 秒: {dur:.3f}")
    _near_levels(t, lv, [0.25, 0, 0.25, 0.125, 0], "分割＋音量補正 -6dB")
    lv, dur = _levels(_convert(t, "ext=wav&leadInMs=500&gainDb=-6&fadeAt=7.5&fadeOut=3", wav), [0.25, 1, 7.4, 9, 10.45])
    t.ok(abs(dur - 10.5) < 0.05, f"無音追加: 長さ 10.5 秒: {dur:.3f}")
    _near_levels(t, lv, [0, 0.25, 0.25, 0.125, 0], "無音追加＋音量補正（区間の表なし）")


def test_egg_fade_rejects_bad_input(t):
    '''フェードの値がおかしい（数でない・負・0 秒・長すぎる・片方だけ・無限）時は変換せず bad-fade'''
    for bad in ("fadeAt=x&fadeOut=2", "fadeAt=-1&fadeOut=2", "fadeAt=1&fadeOut=0", "fadeAt=1&fadeOut=-2", "fadeAt=1&fadeOut=31", "fadeAt=1", "fadeOut=2",
                "fadeAt=nan&fadeOut=2", "fadeAt=1&fadeOut=inf", "fadeAt=1e999&fadeOut=2", "fadeAt=1:a&fadeOut=2,volume%3D9"):
        st, hd, body = H.req("POST", "/__convert/toOgg?ext=wav&" + bad, headers={"X-NLM-Request": "1"}, body=_beep_wav([1], seconds=2))
        if not shutil.which("ffmpeg"):
            t.eq(json.loads(body).get("error"), "ffmpeg-not-found", "ffmpeg無し")
            continue
        t.eq(json.loads(body), {"ok": False, "error": "bad-fade"}, f"フェード {bad!r}")


def test_egg_command_without_fade(t):
    '''フェードを使わない書き出しの ffmpeg の命令は、フェードを足す前（v2.3.0-oz）と一字一句同じ。使う時は、並べて音量を変えた後の最後に掛ける'''
    f = H.server().serve._ogg_cmd
    end, seg = ["-c:a", "libvorbis", "-q:a", "5", "O"], "[0:a]atrim=start=%s:end=%s,asetpts=PTS-STARTPTS,adelay=%d:all=1[p%d]"
    head, vol, fd = ["ff", "-y", "-i", "I", "-vn"], "volume=-6.00dB", "afade=t=out:st=6.000:d=2.000:curve=tri"
    one, two = [(0.0, 8.0, 0.0)], [(0.0, 3.0, 0.0), (5.0, 9.0, 4.0)]
    p1, p2 = seg % ("0.000000", "8.000000", 0, 0), ";".join([seg % ("0.000000", "3.000000", 0, 0), seg % ("5.000000", "9.000000", 4000, 1)])
    mix = ";[p0][p1]amix=inputs=2:normalize=0:dropout_transition=0[out]"
    for args, want in [((0, None, "", ""), []),
                       ((500, None, "", ""), ["-af", "adelay=500:all=true"]),
                       ((500, None, vol, ""), ["-af", "adelay=500:all=true," + vol]),
                       ((0, None, vol, ""), ["-af", vol]),
                       ((0, one, "", ""), ["-filter_complex", p1, "-map", "[p0]"]),
                       ((0, one, vol, ""), ["-filter_complex", p1 + ";[p0]" + vol + "[vol]", "-map", "[vol]"]),
                       ((0, two, "", ""), ["-filter_complex", p2 + mix, "-map", "[out]"]),
                       ((0, two, vol, ""), ["-filter_complex", p2 + mix + ";[out]" + vol + "[vol]", "-map", "[vol]"]),
                       ((500, None, vol, fd), ["-af", "adelay=500:all=true," + vol + "," + fd]),
                       ((0, None, "", fd), ["-af", fd]),
                       ((0, one, "", fd), ["-filter_complex", p1 + ";[p0]" + fd + "[fade]", "-map", "[fade]"]),
                       ((0, two, vol, fd), ["-filter_complex", p2 + mix + ";[out]" + vol + "[vol];[vol]" + fd + "[fade]", "-map", "[fade]"])]:
        t.eq(f("ff", "I", "O", *args), head + want + end, f"命令 {args}")
