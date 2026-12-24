"""書き出す song.egg への Musicの配置（開始位置・分割・トリム）の反映（2026-10-04）。
以前は無音追加だけを焼き込み、NLEでMusicを動かす/切ると、エディタでは合っているのにゲームではずれた。
ここでは書き出しが変換（/__convert/toOgg・偽物）へ渡す内容と、Info.dat の試聴開始・譜面チェックの音源の長さを確かめる。
切り貼りそのもの（ffmpeg）は tests/unit_py/test_egg_segments.py。
素材 rich: 120BPM（拍16から150）・音源は basic.wav（16秒）・試聴開始は元の音源の4秒"""
import base64
import hashlib
import json
import shutil
from pathlib import Path
from urllib.parse import quote

from e2e_helpers import wait_until
from misc_helpers import stub_convert, convert_calls, native_file_b64   # e2e_info を読み込み先に足すので info_helpers より先に（このファイルだけを回す時に要る）
from info_helpers import to_info
from test_native import OUT_BASE, SONG_PATH, _native_project, _reopen, _export_and_wait, _text


def _open_with_music(t, music_beat=0, segs=None, gain_db=None, fade=None, stub=True):
    """exe版で保存した rich のプロジェクトに Musicの配置（開始の拍・区間）と曲の音量補正・終わりのフェードアウトを書き込み、開き直す（曲・出力フォルダは自動で接続）。
    開き直しで配置が残ること（以前は曲の自動読込で分割・トリムが消えていた）もここで確かめる"""
    pj, state, _b64 = _native_project(t)
    d = json.loads(pj)
    d["musicBeat"], d["musicSegs"] = music_beat, segs
    if gain_db is not None:
        d["graph"]["song"]["gainDb"] = gain_db
    if fade is not None:
        d["graph"]["song"]["fadeOut"] = fade
    ed = _reopen(t, json.dumps(d, ensure_ascii=False), state)
    wait_until(ed, "window._dbgApp.nle().music.audio", label="音源の自動読み込み")
    m = ed.js("window._dbgApp.nle().music")
    t.eq((m["beat"], m["segs"]), (music_beat, segs), "開き直してもMusicの配置が残る")
    to_info(ed)
    if stub:
        stub_convert(ed)
    return ed


def _mapcheck_audio(ed):
    return ed.js("window._dbgApp.mapCheckInput().then(x=>x.audioDuration)")


def test_music_moved_adds_silence(t):
    '''Musicを拍2（1秒）から始めると、song.egg の先頭に1秒の無音（leadInMs=1000）。試聴開始・音源の長さも1秒ずれる'''
    ed = _open_with_music(t, music_beat=2)
    _export_and_wait(ed, "moved")
    t.eq([c["url"] for c in convert_calls(ed)], ["__convert/toOgg?ext=wav&leadInMs=1000"], "変換の呼び方（無音1秒・切り貼り無し）")
    dest = OUT_BASE + "\\moved"
    t.eq(json.loads(_text(ed, dest + "\\Info.dat"))["_previewStartTime"], 5.0, "試聴開始（元の音源の4秒が鳴るのは5秒目）")
    mark = json.loads(_text(ed, dest + "\\.nlm-egg.json"))
    t.eq((mark["leadInMs"], mark["segs"]), (1000, None), "変換のマーカー")
    t.eq(_mapcheck_audio(ed), 17, "譜面チェックの音源の長さ（1秒＋16秒）")
    t.no_errors()


def test_music_split_sends_segments(t):
    '''Musicを分け、後ろの区間を元の音源の8秒目から拍8（4秒）に置く＝元の4〜8秒を切り取った形。切り貼り表を変換へ渡す'''
    segs = [{"beat": 0, "off": 0, "dur": 4}, {"beat": 8, "off": 8, "dur": 4}]
    ed = _open_with_music(t, segs=segs)
    _export_and_wait(ed, "split")
    want = [[0, 4, 0], [8, 12, 4]]   # [元の音源の開始秒, 終了秒, 書き出し先の開始秒]
    t.eq([c["url"] for c in convert_calls(ed)], ["__convert/toOgg?ext=wav&segs=" + quote(json.dumps(want, separators=(",", ":")))],
         "変換の呼び方（切り貼り表）")
    dest = OUT_BASE + "\\split"
    t.eq(json.loads(_text(ed, dest + "\\.nlm-egg.json"))["segs"], want, "変換のマーカーに切り貼り表")
    t.eq(json.loads(_text(ed, dest + "\\Info.dat"))["_previewStartTime"], 4.0,
         "試聴開始（元の音源の4秒は切り取られている＝その後で最初に鳴る区間の頭＝4秒目）")
    t.eq(_mapcheck_audio(ed), 8, "譜面チェックの音源の長さ（4秒＋4秒）")
    t.no_errors()


def test_music_arrangement_cache(t):
    '''同じ配置なら2回目の書き出しは変換しない。配置を変えれば（後ろの区間の位置）変換し直す'''
    segs = [{"beat": 0, "off": 0, "dur": 4}, {"beat": 8, "off": 8, "dur": 4}]
    ed = _open_with_music(t, segs=segs)
    _export_and_wait(ed, "cache")
    _export_and_wait(ed, "cache")
    t.eq(len(convert_calls(ed)), 1, "同じ配置なら変換し直さない")
    # 後ろの区間を拍10（5秒）へ（保存内容を書き換えて開き直すのではなく、ページ内で配置だけ変える＝Undoの仕組みを通す）
    ed.js("""(()=>{ const rt=window._dbg.rt; const st=JSON.parse(rt.dumpDomain('node'));
      st.musicSegs=[{beat:0,off:0,dur:4},{beat:10,off:8,dur:4}]; rt.restoreDomain('node',JSON.stringify(st)); return true; })()""")
    wait_until(ed, "window._dbgApp.nle().music.segs[1].beat===10", label="配置の変更")
    _export_and_wait(ed, "cache")
    urls = [c["url"] for c in convert_calls(ed)]
    t.eq(len(urls), 2, "配置を変えたら変換し直す")
    t.ok(quote(json.dumps([[0, 4, 0], [8, 12, 5]], separators=(",", ":"))) in urls[1], f"新しい切り貼り表: {urls[1]}")
    t.no_errors()


def test_song_gain_export(t):
    '''曲の音量補正（graph.song.gainDb）: 開き直しても残り、書き出しで変換へ渡す（gainDb=3.5）。変換のマーカーにも入り、
    同じ値なら2回目は変換しない。値を変えれば（Undoの仕組みを通して）変換し直す。無音追加と一緒に渡せる'''
    ed = _open_with_music(t, music_beat=2, gain_db=3.5)
    t.eq(ed.js("window._dbgApp.songGain().db"), 3.5, "開き直しても音量補正が残る")
    wait_until(ed, "window._dbgApp.songGain().applied===3.5", label="再生の音量へ反映")
    _export_and_wait(ed, "gain")
    t.eq([c["url"] for c in convert_calls(ed)], ["__convert/toOgg?ext=wav&leadInMs=1000&gainDb=3.5"], "変換の呼び方（無音1秒＋音量補正）")
    t.eq(json.loads(_text(ed, OUT_BASE + "\\gain\\.nlm-egg.json"))["gainDb"], 3.5, "変換のマーカー")
    _export_and_wait(ed, "gain")
    t.eq(len(convert_calls(ed)), 1, "同じ値なら変換し直さない")
    ed.js("""(()=>{ const rt=window._dbg.rt; const st=JSON.parse(rt.dumpDomain('node'));
      st.song.gainDb=-2; rt.restoreDomain('node',JSON.stringify(st)); return true; })()""")
    wait_until(ed, "window._dbgApp.songGain().applied===-2", label="値の変更が再生の音量へ反映")
    _export_and_wait(ed, "gain")
    urls = [c["url"] for c in convert_calls(ed)]
    t.eq(urls[1:], ["__convert/toOgg?ext=wav&leadInMs=1000&gainDb=-2"], "値を変えたら変換し直す")
    t.no_errors()


def _set_song(ed, js):
    """曲の控え（st.song）と Music の区間（st.musicSegs）をページ内で変える（Undo の仕組みを通す）"""
    ed.js("""(()=>{ const rt=window._dbg.rt; const st=JSON.parse(rt.dumpDomain('node')); %s; rt.restoreDomain('node',JSON.stringify(st)); return true; })()""" % js)


def test_song_tail_export(t):
    '''曲の終わりを詰めて、フェードアウト（musicSegs・graph.song.fadeOut）: 開き直しても残り、書き出しで変換へ「下げ始める秒・長さ」を渡す（曲の終わりの手前）。変換のマーカーにも入り、
    同じなら 2 回目は変換しない・フェードを変えれば変換し直す・無くせばフェードの引数もマーカーの項目も無い（前と同じ形）。譜面チェックの曲の長さは切った後'''
    ed = _open_with_music(t, segs=[{"beat": 0, "off": 0, "dur": 10}], fade=2)
    s = ed.js("window._dbgApp.tail()")
    t.eq((s["end"], s["egg"], s["fade"], s["on"]), (10, 10, 2, True), "開き直しても、長さとフェードが残る")
    segs = quote(json.dumps([[0, 10, 0]], separators=(",", ":")))
    _export_and_wait(ed, "tail")
    t.eq([c["url"] for c in convert_calls(ed)], ["__convert/toOgg?ext=wav&segs=" + segs + "&fadeAt=8&fadeOut=2"], "変換の呼び方")
    mark = lambda: json.loads(_text(ed, OUT_BASE + "\\tail\\.nlm-egg.json"))
    t.eq((mark()["segs"], mark()["fade"]), ([[0, 10, 0]], [8, 2]), "変換のマーカー")
    t.eq(_mapcheck_audio(ed), 10, "譜面チェックの音源の長さ")
    _export_and_wait(ed, "tail")
    t.eq(len(convert_calls(ed)), 1, "同じなら変換し直さない")
    _set_song(ed, "st.song.fadeOut=0.5")
    _export_and_wait(ed, "tail")
    t.eq([c["url"] for c in convert_calls(ed)][1:], ["__convert/toOgg?ext=wav&segs=" + segs + "&fadeAt=9.5&fadeOut=0.5"], "フェードを変えたら変換し直す")
    _set_song(ed, "delete st.song.fadeOut")
    _export_and_wait(ed, "tail")
    t.eq([c["url"] for c in convert_calls(ed)][2:], ["__convert/toOgg?ext=wav&segs=" + segs], "フェードを無くしても変換し直す・引数は前と同じ")
    t.eq("fade" in mark(), False, "フェードが無ければマーカーにも書かない")
    t.no_errors()


def test_fade_without_cut_export(t):
    '''切らずにフェードだけ: Music を動かした分の無音追加と一緒に渡す（song.egg の秒）。元が OGG でも、フェードがあれば丸写しせず変換する・無ければ今までどおり丸写し'''
    ed = _open_with_music(t, music_beat=2, fade=3)
    _export_and_wait(ed, "fadeonly")
    t.eq([c["url"] for c in convert_calls(ed)], ["__convert/toOgg?ext=wav&leadInMs=1000&fadeAt=14&fadeOut=3"], "17 秒の曲の終わり 3 秒")
    ogg = base64.b64encode(b"OggS" + b"\0" * 60).decode()
    ed.js(f"window.__nat.addFile({json.dumps(SONG_PATH)},{json.dumps(ogg)},1700000001);1")   # 音源のファイルが OGG（読み込み済みの音はそのまま）
    _set_song(ed, "st.musicBeat=0")
    _export_and_wait(ed, "fadeonly")
    t.eq([c["url"] for c in convert_calls(ed)][1:], ["__convert/toOgg?ext=wav&fadeAt=13&fadeOut=3"], "元が OGG でも変換")
    _set_song(ed, "delete st.song.fadeOut")
    _export_and_wait(ed, "fadeonly")
    t.eq((len(convert_calls(ed)), native_file_b64(ed, OUT_BASE + "\\fadeonly\\song.egg")), (2, ogg), "フェードが無ければ丸写し")
    t.no_errors()


def test_song_tail_export_real(t):
    '''本物の変換（ffmpeg）と本物の控えで: 書き出した song.egg は切った後の長さで、終わりへ向かって小さくなる。REPLAY 用の控えの音も同じ物'''
    if not shutil.which("ffmpeg"):
        t.skip("ffmpeg が無い環境")
    ed = _open_with_music(t, segs=[{"beat": 0, "off": 0, "dur": 10}], fade=4, stub=False)
    msg = _export_and_wait(ed, "real")
    t.ok("song.egg" in msg and "※" not in msg, f"書き出し: {msg}")
    b64 = native_file_b64(ed, OUT_BASE + "\\real\\song.egg")
    r = ed.js("""(async()=>{ const s=atob(%s), u=new Uint8Array(s.length); for(let i=0;i<u.length;i++) u[i]=s.charCodeAt(i);
      const b=await window._dbg.rt.actx.decodeAudioData(u.buffer), c=b.getChannelData(0), pk=(a,z)=>{ let m=0; for(let i=Math.round(a*b.sampleRate);i<Math.min(c.length,z*b.sampleRate);i++) m=Math.max(m,Math.abs(c[i])); return m; };
      return {dur:b.duration,pk:[[4,6],[7.4,8],[9.4,10]].map(q=>pk(...q))}; })()""" % json.dumps(b64))
    t.ok(abs(r["dur"] - 10) < 0.05, f"長さ 10 秒: {r}")
    a, b, c = r["pk"]
    t.ok(0.45 < a < 0.75 and 0.4 * a < b < 0.8 * a and c < 0.2 * a, f"フェード（6〜10 秒）の前・途中・終わりのクリックの大きさ: {r['pk']}")
    raw = base64.b64decode(b64)
    f = Path(ed.data_dir, "replays", "eggs", hashlib.sha1(raw).hexdigest() + ".egg")
    for _ in range(100):
        if f.exists():
            break
        ed.wait(0.1)
    t.ok(f.exists() and f.read_bytes() == raw, "REPLAY 用の控えの音は、書き出した物と同じ")
    t.no_errors()
