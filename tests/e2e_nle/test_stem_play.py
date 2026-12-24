"""パートの音を聞く（打点モードの溝の 🎧＝ソロ・js/onsets/stem-play.js・2026-12-13）。docs/開発メモ/打点.md「パートの音を聞く」。

押したパートの分けた音だけで再生（複数で混ぜる・もう一度で外す・全部外せば元の曲）。本編の再生（play()）の源が分けた音になる（_dbgApp.stems の srcs・sched）・
Music の配置と無音追加は元の曲と同じ予約・再生中に替えると今の位置から差し替える・札（Music の行・再生のツールバー）・札で全部の音へ・新規と曲の差し替えで外れる・
REPLAY とつないでいる間は鳴らさない・分けた音が無い時の「もう一度分ける」（分けるだけの仕事・部品が無ければ部品を入れる画面・やめる）。

分けた音は tests/_lib/stem_helpers.py が作り物（44.1kHz のステレオ FLAC・16 秒）をテストのサーバーの差し替えた置き場へ置く。素材 basic（22.05kHz・モノラル・16 秒・BPM 120）。"""
import json
import threading
from pathlib import Path

from e2e_helpers import hover_3d, state, wait_until
from nle_helpers import open_nle, take_errors
from onset_helpers import onset_on, to_onset
from stem_helpers import (drop_stems, forget, put_stems, restore_root, solo_btn, solo_click, song_id, stems, use_root,
                          wait_active)


def _open(t, put=True):
    ed = open_nle(t, "basic")
    use_root(ed)
    if put:
        put_stems(ed)
    onset_on(ed)
    ed.js("(b=>{ if(b&&!document.querySelector('#nodeKeys.keysFolded')) b.click(); return 1; })(document.querySelector('#nodeKeys .mkFold'))")
    to_onset(ed)
    return ed


def _play(ed):
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===true", label="再生")


def _stop(ed):
    if state(ed)["playing"]:
        hover_3d(ed)
        ed.key(" ")
        wait_until(ed, "window._dbgApp.state().playing===false", label="止める")


def _srcs(ed):
    return set(stems(ed)["srcs"])


def test_stem_solo_switch(t):
    '''溝の 🎧: 歌を押すと歌の分けた音だけで再生（源は歌・札「🎧 歌だけ」が Music の行と再生のツールバーに出る）。再生中にドラムを足すと今の位置から
    歌＋ドラム（時計は続く）・歌を外すとドラムだけ・札を押すと全部の音（元の曲）。分けた音は 44.1kHz のステレオでも秒で元の曲（22.05kHz・16 秒）と同じ長さ'''
    ed = _open(t)
    try:
        s = stems(ed)
        t.eq((s["want"], s["active"], s["chipM"], s["chipT"]), ([], None, False, False), "初めは全部の音・札は無い")
        solo_click(ed, "vocal")
        wait_active(ed, ["vocal"])
        s = stems(ed)
        t.eq(s["aid"], song_id(), "音源の id＝曲の中身の SHA-256（serve.py の upload と同じ）")
        v = s["bufInfo"]["vocal"]
        t.ok(abs(v["dur"] - s["songDur"]) < 0.005 and v["ch"] == 2 and v["sr"] == s["ctxRate"],
             f"分けた音の長さ（秒）が元の曲と同じ・速さは AudioContext に直る: {v}・元 {s['songDur']}")
        t.eq((s["chip"], s["chipM"], s["chipT"]), ("🎧 歌だけ", True, True), "札（Music の行・再生のツールバー）")
        t.eq(ed.js("document.querySelector('#stemChipM .scTxt').textContent"), "🎧 歌だけ", "Music の行の札の文")
        _play(ed)
        t.eq(_srcs(ed), {"vocal"}, "再生の源は歌の分けた音だけ")
        c0 = state(ed)["cur"]
        solo_click(ed, "drums")
        wait_active(ed, ["vocal", "drums"])
        wait_until(ed, "(s=>s.srcs.includes('drums'))(window._dbgApp.stems())", label="源にドラム")
        s = stems(ed)
        t.eq((set(s["srcs"]), s["playing"]), ({"vocal", "drums"}, True), "再生中に足す＝今の位置から歌＋ドラム（前の源は外れる）")
        t.ok(all(abs(x["rel"] - 0) < 0.05 for x in s["sched"]), f"差し替えた源は今すぐ鳴らす（予約 {s['sched'][:3]}）")
        t.eq(s["chip"], "🎧 歌＋ドラムだけ", "札（2 つ）")
        ed.wait(0.3)
        t.ok(state(ed)["cur"] > c0, "時計は続く（再生位置は進む）")
        solo_click(ed, "vocal")
        wait_active(ed, ["drums"])
        t.eq(_srcs(ed), {"drums"}, "歌を外すとドラムだけ")
        ed.js("document.getElementById('stemChipM').click();true")
        wait_active(ed, None, "札で全部の音へ")
        t.eq((_srcs(ed), stems(ed)["chipM"], stems(ed)["chipT"]), ({"song"}, False, False), "全部の音（元の曲）に戻る・札は消える")
        _stop(ed)
        t.eq(stems(ed)["srcs"], [], "止めたら源は無い")
        t.no_errors()
    finally:
        restore_root(ed)


def test_stem_same_schedule(t):
    '''Music の配置（切った区間・開始の拍）と無音追加は元の曲と同じに効く: 同じ位置から再生した時の予約（始めてからの秒・音の中の位置・長さ）が、
    元の曲と分けた音で同じ（区間の表は同じ・差し替えるのは AudioBuffer だけ）'''
    ed = _open(t)
    try:
        ed.js("window._dbg.rt.restoreDomain('tempo',JSON.stringify({bpm:120,off:-0.25}))")   # 無音追加 250ms
        ed.js("""(()=>{ const rt=window._dbg.rt; const st=JSON.parse(rt.dumpDomain('node'));
          st.musicBeat=0; st.musicSegs=[{beat:0,off:0,dur:3},{beat:8,off:6,dur:5}]; rt.restoreDomain('node',JSON.stringify(st)); return true; })()""")
        ed.wait(0.2)

        def sched():
            hover_3d(ed)
            ed.key("ArrowLeft", ctrl=True)
            wait_until(ed, "window._dbgApp.state().cur===0", label="先頭へ")
            _play(ed)
            ed.wait(0.15)
            s = stems(ed)
            _stop(ed)
            return sorted([(x["n"], round(x["rel"], 6), round(x["bo"], 6), round(x["du"], 6)) for x in s["sched"]])
        full = sched()
        t.eq(len(full), 2, f"元の曲は区間ごとに 1 つ（{full}）")
        solo_click(ed, "vocal")
        solo_click(ed, "bass")
        wait_active(ed, ["vocal", "bass"])
        st = sched()
        t.eq(sorted(set(x[0] for x in st)), ["bass", "vocal"], "源は歌とベース")
        for n in ("vocal", "bass"):
            t.eq([x[1:] for x in st if x[0] == n], [x[1:] for x in full], f"{n}: 予約が元の曲と同じ（無音追加・切った区間）")
        t.no_errors()
    finally:
        restore_root(ed)


def test_stem_reset_and_replay(t):
    '''外れる: 新規・開く（resetAllState）・曲を読み直した（AudioBuffer が変わった）。REPLAY とつないでいる間は NLM の音を鳴らさない（パートの音も）。
    ソロは未保存にしない（projSig に入れない）'''
    ed = _open(t)
    try:
        sig0 = ed.js("window._dbgApp.sigPair().now")
        solo_click(ed, "other")
        wait_active(ed, ["other"])
        t.eq(ed.js("window._dbgApp.sigPair().now"), sig0, "ソロは未保存の判定に入らない")
        ed.js("window._dbg.rt.rpSetLink({play(){},pause(){},seek(){},state(){ return {t:1,playing:true,hold:false}; }});true")
        wait_until(ed, "window._dbgApp.state().playing===true", label="つないだリプレイが再生中")
        ed.wait(0.3)
        s = stems(ed)
        t.eq((s["srcs"], s["linked"]), ([], True), "rpLink の間は鳴らさない（パートの音も）")
        ed.js("window._dbg.rt.rpSetLink(null);true")
        wait_until(ed, "window._dbgApp.state().playing===false", label="外す")
        # 曲を読み直す（同じ曲でも AudioBuffer が変わる）＝外れる
        ed.js("""(async()=>{ const blob=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
          const file=new File([blob],'basic.wav',{type:'audio/wav'});
          await window._dbg.rt.loadSongFromItem({isMusic:true,name:'basic',songFh:{getFile:async()=>file},info:{_beatsPerMinute:120}},0); return 1; })()""")
        wait_until(ed, "(s=>s.active===null&&!s.want.length&&!s.loaded.length&&!s.chipM)(window._dbgApp.stems())", label="曲の差し替えで外れる")
        solo_click(ed, "drums")
        wait_active(ed, ["drums"])
        ed.js("window._dbg.rt.resetAllState();true")
        wait_until(ed, "(s=>s.active===null&&!s.want.length&&!s.loaded.length&&!s.chipT)(window._dbgApp.stems())", label="新規・開くで外れる")
        t.no_errors()
    finally:
        restore_root(ed)


def _fake_sep(gate=None, calls=None):
    """偽の分ける部品（テストのサーバーは同じプロセス＝song_analysis.stems.separator を差し替える）: 作り物の 4 つの FLAC を書く。gate があれば待つ"""
    import numpy as np
    import soundfile as sf

    def fn(src, out, progress):
        if calls is not None:
            calls.append(src)
        progress(0.3)
        while gate is not None and not gate.wait(0.05):
            progress(0.4)   # 取り消しを確かめる
        y = 0.1 * np.sin(np.arange(16 * 22050) / 22050 * 2 * np.pi * 330)
        for k in ("vocals", "drums", "bass", "other"):
            sf.write(str(Path(out, k + ".flac")), y, 22050, format="FLAC")
        progress(1.0)
    return fn


def test_stem_missing_split(t):
    '''分けた音が無い（片付けで消えた・別の PC）: 🎧 を押すと「もう一度分ける」の画面（部品が GPU で動く時の目安）→［もう一度分ける］＝音源を送り
    分けるだけの仕事（/__analysis/separate・打点は拾い直さない）→ 札に進み具合 → 分けたら押したパートで鳴らす。札を押すとやめる。
    部品が入っていなければ［部品を入れる…］で部品を入れる画面'''
    from sepui_helpers import sep_mock, sep_off, sep_pack_info, sep_status
    from song_analysis import stems as ST
    ed = _open(t, put=False)
    real = ST.separator
    gate, calls = threading.Event(), []
    try:
        sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128", device="gpu")))
        ST.separator = lambda: _fake_sep(gate, calls)
        solo_click(ed, "vocal")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=stemSplit]')", label="もう一度分ける画面")
        d = ed.js("(d=>({pack:d.dataset.pack,text:d.textContent}))(document.querySelector('#dirtyDlg[data-dlg=stemSplit]'))")
        t.eq(d["pack"], "gpu", "時間の目安は GPU")
        t.ok("30 秒ほど" in d["text"] and "拾い直しません" in d["text"], f"文: {d['text'][:120]}")
        t.eq(stems(ed)["want"], [], "分けるまではソロにしない")
        ed.key("Enter")
        ed.wait(0.2)
        t.ok(ed.js("!!document.querySelector('#dirtyDlg[data-dlg=stemSplit]')"), "Enter では押さない")
        solo_click_dlg = "document.querySelector('#dirtyDlg[data-dlg=stemSplit] #ssGo').click();true"
        ed.js(solo_click_dlg)
        wait_until(ed, "(s=>!!s.split&&!!s.split.job)(window._dbgApp.stems())", label="分ける仕事")
        wait_until(ed, "/曲をパートに分けています \\d+%/.test(window._dbgApp.stems().chip)", label="札に進み具合")
        t.eq(ed.js("window._dbgApp.onsetScreen(null).btns.filter(b=>b.kind==='solo').length"), 4, "溝の 🎧 は 4 つ")
        t.eq(len(calls), 1, "分ける部品を 1 回")
        gate.set()
        wait_active(ed, ["vocal"], "分けたら歌で鳴らす")
        s = stems(ed)
        t.eq((s["split"], sorted(s["parts"])), (None, ["bass", "drums", "other", "vocals"]), "分けた音がある")
        root = Path(ed._serve.ANALYSIS.root)
        t.ok((root / "stems" / song_id() / "vocals.flac").is_file(), "控えのフォルダに分けた音")
        t.ok(not (root / "onsets" / (song_id() + ".json")).exists(), "打点は拾い直さない")
        # やめる: 控えを消して、もう一度
        solo_click(ed, "vocal")
        wait_active(ed, None)
        drop_stems(ed)
        forget(ed)
        gate.clear()
        solo_click(ed, "drums")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=stemSplit]')", label="もう一度分ける画面（2 回目）")
        ed.js(solo_click_dlg)
        wait_until(ed, "(s=>!!s.split&&!!s.split.job)(window._dbgApp.stems())", label="分ける仕事（2 回目）")
        job = stems(ed)["split"]["job"]
        ed.js("document.getElementById('stemChipT').click();true")
        wait_until(ed, "(s=>!s.split&&!s.chipT)(window._dbgApp.stems())", label="札でやめる")
        for _ in range(100):
            st = ed._serve.ANALYSIS.status(job)
            if st["state"] != "running":
                break
            ed.wait(0.05)
        t.eq((st["state"], st["error"]), ("error", "cancelled"), "サーバーの仕事も取り消した")
        t.eq(stems(ed)["want"], [], "やめたらソロにしない")
        # 部品が入っていない＝［部品を入れる…］→ 部品を入れる画面
        sep_mock(ed, status=sep_status())
        solo_click(ed, "bass")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=stemSplit]')", label="もう一度分ける画面（部品なし）")
        d = ed.js("(d=>({pack:d.dataset.pack,go:d.querySelector('#ssGo').textContent}))(document.querySelector('#dirtyDlg[data-dlg=stemSplit]'))")
        t.eq(d, {"pack": "noSep", "go": "部品を入れる…"}, "部品が無い")
        ed.js(solo_click_dlg)
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=sepInstall]')", label="部品を入れる画面")
        ed.key("Escape")
        wait_until(ed, "!document.querySelector('#dirtyDlg[data-dlg=sepInstall]')", label="部品を入れる画面が閉じる")
        sep_off(ed)
        t.no_errors()
    finally:
        gate.set()
        ST.separator = real
        restore_root(ed)


def test_stem_missing_part(t):
    '''分けた音にベースが無い（分ける部品が書かなかった）: ベースの 🎧 は知らせだけ（ソロにしない）・ほかのパートは聞ける。ツールチップに状態'''
    ed = _open(t, put=False)
    try:
        put_stems(ed, names=("vocals", "drums", "other"))
        b = solo_btn(ed, "bass")
        ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
        ed.wait(0.3)
        t.ok("ベースの音だけを聞く（切）" in ed.js("window._dbgApp.onsets().title"), "ツールチップ（切）")
        solo_click(ed, "bass")
        wait_until(ed, "/「ベース」はありません/.test(document.getElementById('errToast').textContent)", label="ベースは無い知らせ")
        t.eq((stems(ed)["want"], stems(ed)["active"]), ([], None), "ソロにしない")
        solo_click(ed, "other")
        wait_active(ed, ["other"])
        take_errors(ed, "ベース")
        t.no_errors()
    finally:
        restore_root(ed)
