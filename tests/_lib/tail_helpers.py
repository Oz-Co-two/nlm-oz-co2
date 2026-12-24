"""曲の終わりを詰める（js/audio/song-tail.js・song-tail-dialog.js）のテスト部品（e2e_nle/test_song_tail.py・画面テスト・英語の点検で使う）。

- load_tail_song(ed, parts): 決まった音の曲を読み込む（利用者が MEDIA から入れた時と同じ道）。parts＝[(秒, 始めの振幅, 終わりの振幅), …]。
  既定 SONG は 36 秒: 0〜20 秒＝はっきり鳴る（0.5）・20〜26 秒＝だんだん小さく（0.5→0.0005）・26〜36 秒＝ほとんど無音（−80dB）
- tail(ed): 状態（window._dbgApp.tail()）／open_tail(ed): 溝のボタンで画面を開く／dlg(ed): 画面の値
- set_slider・type_sec・pick・press: つまみ・秒の欄・選び・ボタン（data-v）の操作
"""
import json

from e2e_helpers import wait_until

SONG = [(20, 0.5, 0.5), (6, 0.5, 0.0005), (10, 0.00005, 0.00005)]


def load_tail_song(ed, parts=SONG, name="long.wav", sr=22050, bpm=120):
    ed.js("""(async()=>{ const P=%s, sr=%d, n=P.reduce((a,p)=>a+Math.round(p[0]*sr),0), b=new ArrayBuffer(44+n*2), d=new DataView(b), S=(o,s)=>[...s].forEach((c,i)=>d.setUint8(o+i,c.charCodeAt(0)));
      S(0,'RIFF'); d.setUint32(4,36+n*2,true); S(8,'WAVEfmt '); d.setUint32(16,16,true); d.setUint16(20,1,true); d.setUint16(22,1,true); d.setUint32(24,sr,true); d.setUint32(28,sr*2,true);
      d.setUint16(32,2,true); d.setUint16(34,16,true); S(36,'data'); d.setUint32(40,n*2,true);
      let i=0; for(const [sec,a0,a1] of P){ const m=Math.round(sec*sr); for(let k=0;k<m;k++,i++){ const a=!a0?0:a0*Math.pow(a1/a0,k/m)*(0.75+0.25*Math.cos(k/sr*Math.PI*4)); d.setInt16(44+i*2,Math.round(a*Math.sin(2*Math.PI*220*i/sr)*32767),true); } }
      const file=new File([b],%s,{type:'audio/wav'});
      await window._dbg.rt.loadSongFromItem({isMusic:true,name:file.name,songFh:{getFile:async()=>file},info:{_beatsPerMinute:%s}},0); return 1; })()""" % (json.dumps(parts), sr, json.dumps(name), bpm))
    total = sum(p[0] for p in parts)
    wait_until(ed, f"Math.abs((window._dbgApp.tail().egg||0)-{total})<0.01", label="曲の読み込み")


def tail(ed):
    return ed.js("window._dbgApp.tail()")


def dlg(ed):
    return tail(ed)["dlg"]


def _center(ed, sel):
    p = ed.js(f"(e=>{{ if(!e||!e.getClientRects().length) return null; const r=e.getBoundingClientRect(); return [r.left+r.width/2,r.top+r.height/2]; }})(document.querySelector({json.dumps(sel)}))")
    assert p, f"見えていません: {sel}"
    return p


def click_sel(ed, sel):
    ed.click(*_center(ed, sel))
    ed.wait(0.05)


def wait_open(ed):
    wait_until(ed, "!!(window._dbgApp.tail().dlg)", label="曲の終わりを詰める画面")


def wait_closed(ed):
    wait_until(ed, "!window._dbgApp.tail().dlg&&!document.getElementById('dirtyDlg')", label="画面が閉じる")


def open_tail(ed):
    click_sel(ed, "#tailBtn")
    wait_open(ed)
    return dlg(ed)


def set_slider(ed, sid, v):
    ed.js(f"(e=>{{ e.value={v}; e.dispatchEvent(new Event('input',{{bubbles:true}})); return 1; }})(document.getElementById('{sid}'))")
    return dlg(ed)


def type_sec(ed, text, enter=True):
    click_sel(ed, "#stSec")
    ed.key("a", ctrl=True)
    ed.call("Input.insertText", text=text)
    if enter:
        ed.key("Enter")
    ed.wait(0.05)
    return dlg(ed)


def pick(ed, mode):
    click_sel(ed, f"#dirtyDlg.songTail input[value={mode}]")
    return dlg(ed)


def press(ed, v):
    click_sel(ed, f"#dirtyDlg.songTail button[data-v={v}]")
    wait_closed(ed)


def line_xy(ed, sec):
    p = ed.js(f"window._dbgApp.tailX({sec})")
    return p["x"], p["y"]


def warns(ed):
    return ed.js("[...document.querySelectorAll('#dirtyDlg.songTail .stWarn')].map(e=>e.textContent)")


def length_text(ed):
    return ed.js("document.querySelector('#dirtyDlg.songTail .stLen').textContent")
