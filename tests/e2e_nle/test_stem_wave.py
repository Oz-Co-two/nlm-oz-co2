"""分けた音の波形（js/onsets/stem-wave.js・2026-12-20）を本体につないだ確かめ: テストのサーバーの本物の計算（/__analysis/stemWave）から取ってきて、
本体の Music の配置・無音追加・テンポパートで拍へ当てはめる。どの拍に描いた音源の秒も audioPosAtBeat（再生と同じ計算）と一致する。docs/開発メモ/打点.md「分けた音の波形」。

分けた音は tests/_lib/stem_helpers.py の作り物（44.1kHz・16 秒）。素材 basic（22.05kHz・16 秒・BPM 120）。"""
import json
import os
import shutil
from pathlib import Path

from e2e_helpers import wait_until
from nle_helpers import open_nle
from onset_helpers import click_btn, open_with_onsets, oscr, pane_h, sample_onsets, to_nle, to_onset, wait_fresh
from stem_helpers import drop_stems, forget, load_song, put_stems, restore_root, song_id, use_root

# 窓を 400 等分した拍ごとに、貼った区間の音源の秒と audioPosAtBeat を比べる（区間の端から 1 画素は、端を実画素に揃えるので飛ばす）
MAPPING = """(([b0,span])=>{ const c=document.createElement('canvas'); c.width=1400; c.height=80; const w=window._dbg.rt.stemWave, X0=128, W=1272;
  const r=w.draw(c.getContext('2d'),'vocal',{x:X0,y:0,w:W,h:80},{b0,span},{color:'#fff',alpha:1,dpr:1}); if(!r) return null;
  const px=c.getContext('2d').getImageData(0,40,1400,1).data, d=window._dbgApp.stemWave(), sp=d.last.vocal.spans, out={spans:sp.length,on:0,off:0,bad:[]};
  for(let k=0;k<400;k++){ const b=b0+span*(k+.5)/400, x=X0+(b-b0)/span*W; if(sp.some(q=>Math.abs(x-q.dx0)<1.5||Math.abs(x-q.dx1)<1.5)) continue;
    const s=sp.find(q=>x>=q.dx0&&x<q.dx1), want=window._dbgApp.audioPosAtBeat(b,true), ink=px[Math.floor(x)*4+3]>0;
    if(want==null||want>=d.n*d.hop){ if(s||ink) out.bad.push([b,'音が無いのに描いた']); else out.off++; continue; }
    if(!s||!ink){ out.bad.push([b,'描いていない',want]); continue; }
    const got=(s.u0+(x-s.dx0)/(s.dx1-s.dx0)*(s.u1-s.u0))*d.hop; if(Math.abs(got-want)>0.002) out.bad.push([b,got,want]); else out.on++; }
  out.bad=out.bad.slice(0,5); return out; })(%s)"""


def _wave(ed):
    return ed.js("window._dbgApp.stemWave()")


def test_wave_follows_song(t):
    '''本物の計算から取ってきて、Music の配置どおりに描く: そのまま・無音追加とテンポパート・切って並べ替えた Music。開いただけでは取りに行かない・
    resetAllState（新規・開く）で手放す・
    分けた音が片付けで消えた後も、控えから描ける'''
    ed = open_nle(t, "basic")
    use_root(ed)
    try:
        put_stems(ed)
        ed.wait(0.3)
        t.eq((_wave(ed)["gets"], _wave(ed)["aid"]), (0, None), "頼むまでは取りに行かない")
        ed.js(f"window._dbg.rt.stemWave.want({json.dumps(song_id())});true")
        wait_until(ed, "window._dbgApp.stemWave().st==='ok'", label="波形")
        w = _wave(ed)
        t.eq((w["parts"], w["gets"]), (["vocal", "drums", "bass", "other"], 1), "4 つのパート")
        t.ok(abs(w["n"] * w["hop"] - 16) < 0.01, f"長さ {w['n'] * w['hop']:.3f} 秒")

        def check(label, spans, win=(0, 40)):
            r = ed.js(MAPPING % json.dumps(win))
            t.eq((r["spans"], r["bad"]), (spans, []), f"{label}: どの拍も再生と同じ音源の秒（{r['on']} か所・音の無い所 {r['off']} か所）")
            t.ok(r["on"] > 100 and r["off"] > 10, f"{label}: 確かめた数 {r['on']}・{r['off']}")
        check("そのまま", 1)
        ed.js("""(()=>{ const rt=window._dbg.rt; rt.restoreDomain('tempo',JSON.stringify({bpm:120,off:-0.75}));
          const st=JSON.parse(rt.dumpDomain('node')); st.tempoParts=[{beat:8,bpm:180},{beat:20,bpm:90}]; rt.restoreDomain('node',JSON.stringify(st)); return 1; })()""")
        t.eq(ed.js("JSON.parse(window._dbg.rt.dumpDomain('node')).tempoParts.map(p=>p.bpm)"), [180, 90], "テンポパートが入った")
        check("無音追加 0.75 秒とテンポパート 2 つ", 3)
        ed.js("""(()=>{ const rt=window._dbg.rt, st=JSON.parse(rt.dumpDomain('node')); st.musicBeat=0;
          st.musicSegs=[{beat:2,off:6,dur:3},{beat:14,off:1,dur:4},{beat:30,off:12,dur:2}]; rt.restoreDomain('node',JSON.stringify(st)); return 1; })()""")
        check("切って並べ替えた Music", 4)
        ed.js("window._dbg.rt.resetAllState();true")
        w = _wave(ed)
        t.eq((w["aid"], w["kept"]), (None, 0), "新規・開くで手放す")
        drop_stems(ed)
        ed.js(f"window._dbg.rt.stemWave.want({json.dumps(song_id())});true")
        wait_until(ed, "window._dbgApp.stemWave().st==='ok'", label="分けた音が消えた後も控えから")
        t.no_errors()
    finally:
        restore_root(ed)


def _ink(ed, beat, line, frac):
    """打点のキャンバスの、拍 beat・ラインの上から frac の所の色（R+G+B）"""
    s = oscr(ed, beat)
    y0, y1 = s["lines"][line]
    return ed.js("""((x,y)=>{ const c=document.getElementById('oncv'), r=c.getBoundingClientRect(), d=c.width/r.width, p=c.getContext('2d').getImageData(Math.round((x-r.left)*d),Math.round((y-r.top)*d),1,1).data;
      return p[0]+p[1]+p[2]; })""" + f"({s['x']},{y0 + (y1 - y0) * frac})")


def test_wave_behind_lines(t):
    '''打点モード: ラインの後ろに波形が薄く出る（音のある所だけ・使わないパートではさらに薄く・低い欄でも高い欄でも）。取りに行くのは打点モードを開いていて打点の
    データがある時だけ・1 回だけ。分けた音が無ければ何も出さない（知らせも出さない）。分けた音を作り直したら取り直す'''
    ed = open_nle(t, "basic")
    use_root(ed)
    try:
        put_stems(ed, secs=8.0)   # 8 秒＝拍 16 まで（その後ろは音が無い）
        forget(ed)
        o = sample_onsets(audio=song_id(), vocal=[(b, 900, 0.5, 640) for b in (2, 20)])
        open_with_onsets(ed, o, {"v": 1, "regions": [{"beat": b, "key": "", "on": on, "amt": {}, "drum": ["kick"]} for b, on in ((0, ["vocal"]), (8, []))]})
        load_song(ed)
        wait_fresh(ed)
        ed.wait(0.4)
        t.eq(_wave(ed)["gets"], 0, "NLE を開いている間は取りに行かない")
        to_onset(ed)
        wait_until(ed, "window._dbgApp.stemWave().st==='ok'", label="波形")
        ed.js("(b=>{ if(b&&!document.querySelector('#nodeKeys.keysFolded')) b.click(); return 1; })(document.querySelector('#nodeKeys .mkFold'))")
        ed.js("window._dbg.rt.seekEase(0,1);true")
        ed.wait(0.4)
        ed.key("Escape")
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=1500, deviceScaleFactor=1, mobile=False)
        for h in (231, 490):
            pane_h(ed, h)
            c = {k: _ink(ed, b, "vocal", 0.3) for k, b in (("on", 5.37), ("off", 11.37), ("none", 21.37))}
            t.ok(c["on"] > c["off"] + 8 and c["off"] > c["none"] + 4, f"欄 {h}px: 使う区間の波形 > 使わない区間の波形 > 音の無い所 {c}")
            t.ok(c["on"] < 330, f"欄 {h}px: 薄い（打点より目立たない） {c['on']}")
        ed.wait(0.5)
        t.eq(_wave(ed)["gets"], 1, "毎フレーム描いても、取りに行くのは 1 回")
        to_nle(ed)
        # 分けた音も控えも無い曲
        ed.js("window._dbg.rt.stemWave.reset();true")
        drop_stems(ed)
        shutil.rmtree(Path(ed._serve.ANALYSIS.root, "waves"), ignore_errors=True)
        to_onset(ed)
        wait_until(ed, "window._dbgApp.stemWave().st==='none'", label="分けた音が無い")
        ed.wait(0.3)
        t.eq((_wave(ed)["last"].get("vocal"), _ink(ed, 5.37, "vocal", 0.3)), (None, _ink(ed, 5.37, "vocal", 0.06)), "何も描かない（ラインの端と同じ背景の色）")
        t.eq(ed.js("(e=>e.style.display==='none'?'':e.textContent)(document.getElementById('errToast'))"), "", "知らせは出さない")
        # 溝の 🎧 →「もう一度分ける」→ 分け終わったら波形も取り直す（偽の分ける部品）
        n = _wave(ed)["gets"]
        from sepui_helpers import sep_mock, sep_off, sep_pack_info, sep_status
        from song_analysis import stems as st_mod
        sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128", device="gpu")))
        orig = st_mod.separator
        st_mod.separator = lambda: (lambda src, out, progress: _fake_sep(out))
        try:
            click_btn(ed, "solo", "vocal")
            wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=stemSplit] #ssGo')", label="もう一度分ける")
            ed.js("document.querySelector('#ssGo').click();true")
            wait_until(ed, f"window._dbgApp.stemWave().st==='ok'&&window._dbgApp.stemWave().gets==={n + 1}", timeout=30, label="波形を取り直した")
        finally:
            st_mod.separator = orig
            sep_off(ed)
        t.no_errors()
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
        pane_h(ed, None)
        ed.js("window._dbg.rt.stemPlay.reset();true")
        restore_root(ed)


def _fake_sep(out):
    import numpy as np
    import soundfile as sf
    tt = np.arange(22050 * 6) / 22050
    for k in ("vocals", "drums", "bass", "other"):
        sf.write(os.path.join(out, k + ".flac"), 0.2 * np.sin(2 * np.pi * 220 * tt), 22050, format="FLAC")
