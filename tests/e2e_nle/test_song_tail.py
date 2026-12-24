"""曲の終わりを詰める（2026-12-21・スペクトログラムの溝の［✂ 終わりを詰める］と Music の右クリック・js/audio/song-tail.js・song-tail-dialog.js）。
docs/開発メモ/音と書き出し.md「曲の終わりを詰める」。

ボタンの場所（解析の結果あり・なし・打点モード・低い欄・英語・文字サイズ 150%・曲が無い時）・画面の値と線・詰める→長さとフェードと未保存のランプ・1 回の Undo・
分割した Music・もう詰めてある時と元の長さに戻す・2 秒の下限・注意の文・試聴と排他・キー・再生中のフェードの予約（100%・50%・パートの音・再生中の Undo）・
解析の帯は「解析し直して」にならない。計算は tests/unit_js/test_song_tail.py、書き出しは e2e_misc/test_music_egg.py・unit_py/test_egg_segments.py。
曲は tail_helpers の SONG（36 秒: 0〜20 秒ははっきり鳴る・26 秒までにだんだん小さく・残りはほぼ無音）、譜面は basic（最後のノーツは 3 拍＝1.5 秒）"""
import json

from analysis_helpers import TEMPO_SAME, run_analysis
from e2e_helpers import dirty, hover_3d, node_col_to, project, state, wait_until
from nle_helpers import drag_split, menu, nle, nle_mouse, open_nle, redo, take_errors, undo
from onset_helpers import onset_mock, open_with_onsets, sample_onsets, to_onset
from stem_helpers import load_song, put_stems, restore_root, solo_click, use_root, wait_active
from tail_helpers import (click_sel, dlg, length_text, line_xy, load_tail_song, open_tail, pick, press, set_slider, tail, type_sec, wait_closed,
                          wait_open, warns)

PLAYING = "window._dbgApp.state().playing"
BTN = """(()=>{ const R=e=>{ if(!e||!e.getClientRects().length) return null; const r=e.getBoundingClientRect(); return {l:r.left,t:r.top,r:r.right,b:r.bottom}; }, g=id=>document.getElementById(id), b=g('tailBtn'), r=R(b);
  return {btn:r,spec:R(g('specPane')),others:['anaStartBtn','anaAct','anaClipsBtn','anaMenuBtn','anacv','musicGain'].map(id=>[id,R(g(id))]).filter(x=>x[1]),
    top:r?document.elementFromPoint((r.l+r.r)/2,(r.t+r.b)/2)===b:false,cut:b.scrollWidth>b.clientWidth,win:innerHeight}; })()"""


def _open(t, **kw):
    ed = open_nle(t, "basic")
    load_tail_song(ed, **kw)
    wait_until(ed, "window._dbgApp.dirty().same===true", label="保存済みの基準")   # 操作の前に入った物は基準になる
    return ed


def _near(t, got, want, msg, tol=0.02):
    t.ok(got is not None and abs(got - want) <= tol, f"{msg}: {got} / {want}")


def _music(ed):
    return ed.js("(m=>({beat:m.beat,segs:m.segs}))(window._dbgApp.nle().music)")


def _set_music(ed, segs, fade=None):
    """Music の区間（とフェード）を決まった形に（Undo の仕組みを通す）"""
    ed.js(f"""(()=>{{ const rt=window._dbg.rt, st=JSON.parse(rt.dumpDomain('node')); st.musicSegs={json.dumps(segs)};
      if({json.dumps(fade)}) st.song.fadeOut={json.dumps(fade)}; else delete st.song.fadeOut; rt.restoreDomain('node',JSON.stringify(st)); return 1; }})()""")


def _trim(ed, text, fade=2):
    """画面を開き、手で text の長さ・フェード fade 秒で詰める"""
    open_tail(ed)
    type_sec(ed, text)
    set_slider(ed, "stFadeSl", fade)
    press(ed, "ok")


def _go(ed, beat):
    ed.js(f"window._dbg.rt.seekEase({beat},0);1")
    wait_until(ed, f"Math.abs(window._dbgApp.state().cur-{beat})<1e-9&&!window._dbgApp.cam().anim", label=f"{beat} 拍へ")


def _play(ed):
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, PLAYING, label="再生")


def _stop(ed):
    if state(ed)["playing"]:
        hover_3d(ed)
        ed.key(" ")
        wait_until(ed, "!" + PLAYING, label="止める")


def _check_place(t, ed, name):
    g = ed.js(BTN)
    b, s = g["btn"], g["spec"]
    t.ok(b and g["top"] and not g["cut"], f"{name}: 見えていて押せる・文字が切れない {g}")
    t.ok(b["l"] >= s["l"] and b["r"] <= s["l"] + 128 and b["b"] <= min(s["b"], g["win"]) and b["t"] >= s["t"], f"{name}: 溝の中 {g}")
    hit = [k for k, r in g["others"] if k != "anacv" and b["l"] < r["r"] and b["r"] > r["l"] and b["t"] < r["b"] and b["b"] > r["t"]]
    t.eq(hit, [], f"{name}: ほかの部品と重ならない")
    return round(b["l"] - s["l"], 1), round(s["b"] - b["b"], 1)


def test_button_place(t):
    '''溝のボタンは、解析の結果あり・なし・打点モード・低い欄のどれでも同じ場所（溝の一番下）に、ほかの部品と重ならず出る。INFO では出ない'''
    ed = _open(t)
    p0 = _check_place(t, ed, "解析なし")
    t.eq(p0, (6, 5), "溝の左から 6px・下から 5px")
    t.eq(tail(ed)["btn"]["text"], "✂ 終わりを詰める", "文字")
    run_analysis(ed, None, tempo=TEMPO_SAME)
    t.ok(ed.js("document.getElementById('anaClipsBtn').getClientRects().length>0"), "［クリップを作る］が出ている")
    t.eq(_check_place(t, ed, "解析あり"), p0, "解析あり")
    drag_split(ed, -200)
    t.eq(_check_place(t, ed, "低い欄"), p0, "低い欄")
    drag_split(ed, 200)
    node_col_to(ed, "onset")
    t.eq(_check_place(t, ed, "打点モード"), p0, "打点モード")
    node_col_to(ed, "info")
    t.eq(ed.js(BTN)["btn"], None, "INFO では出ない")
    t.no_errors()


def test_button_english_and_big_text(t):
    '''英語・UI文字サイズ 150% でも、ボタンの文字が溝に収まる（詰めてある時の文字も）'''
    ed = open_nle(t, "basic")
    ed.js("localStorage.setItem('bsnm_uiscale','1.5'); localStorage.setItem('bsnm_lang','en'); 1")
    ed.wait(0.6)   # 環境設定の写し（config/settings.json）へ書かれるのを待つ
    ed.reload(clear_storage=False)
    wait_until(ed, "document.getElementById('mFileBtn').textContent.trim()==='File'", label="英語で起動")
    ed.load_fixture("basic", settle=0.3)
    load_tail_song(ed)
    _check_place(t, ed, "英語 150%")
    t.eq(tail(ed)["btn"]["text"], "✂ Trim song end", "英語")
    open_tail(ed)
    press(ed, "ok")
    wait_until(ed, "window._dbgApp.tail().btn.cls==='on'", label="詰めてある色")
    _check_place(t, ed, "英語 150%・詰めた後")
    t.eq(tail(ed)["btn"]["text"], "✓ End trimmed", "英語・詰めた後")
    t.no_errors()


def test_without_song(t):
    '''曲が無い時: ボタンは薄く・押すと「曲を読み込んでください」と知らせるだけ'''
    ed = open_nle(t)
    wait_until(ed, "window._dbgApp.tail().btn.cls==='off'", label="薄い")
    click_sel(ed, "#tailBtn")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('曲を読み込んでください')", label="知らせ")
    t.eq((dlg(ed), take_errors(ed, "曲を読み込んでください")), (None, 1), "画面は開かない")
    t.no_errors()


def test_dialog_values(t):
    '''画面の値: 初めは①②の短くなる方・フェード 2 秒。つまみを動かすとその選び方に変わり、切る所と長さの文が付いてくる。やめれば何も変わらない'''
    ed = _open(t)
    before = project(ed)
    d = open_tail(ed)
    t.eq((d["mode"], d["db"], d["after"], d["fade"], d["cut"]), ("after", -30, 3, 2, 4.5), "初めは②（最後のノーツ 1.5 秒＋3 秒）")
    _near(t, d["cuts"]["quiet"], 23, "①（1 秒に 10dB ずつ下がる所の −30dB）", 0.11)
    t.eq(length_text(ed), "曲の長さ: 0:36.0 → 0:04.5（31.5 秒短く）", "今と後の長さ")
    t.ok(any("試聴ノード" in s for s in warns(ed)), f"試聴の区間（12〜22 秒）が切る所を越える注意 {warns(ed)}")
    d = set_slider(ed, "stDb", -40)
    t.eq((d["mode"], d["cut"]), ("quiet", d["cuts"]["quiet"]), "dB を動かすと①に")
    _near(t, d["cut"], 24, "−40dB", 0.11)
    t.eq(warns(ed), [], "試聴の区間より後ろなら注意は無い")
    d = set_slider(ed, "stAfter", 10)
    t.eq((d["mode"], d["cut"]), ("after", 11.5), "残す秒を動かすと②に")
    d = type_sec(ed, "0:20.5")
    t.eq((d["mode"], d["cut"], ed.js("document.getElementById('stSec').value")), ("hand", 20.5, "0:20.5"), "打ち込むと③に")
    t.eq(length_text(ed), "曲の長さ: 0:36.0 → 0:20.5（15.5 秒短く）", "長さ")
    d = type_sec(ed, "abc", enter=False)
    t.ok(d["bad"] and ed.js("document.querySelector('#dirtyDlg [data-v=ok]').disabled") and any("3:05.2" in s for s in warns(ed)), f"読めない字の間は押せない {d}")
    ed.key("Enter")
    t.eq((dlg(ed)["bad"], ed.js("document.getElementById('stSec').value")), (False, "0:20.5"), "確定すると元の値に戻る")
    t.eq(pick(ed, "after")["cut"], 11.5, "選び直すと②の値")
    t.eq(pick(ed, "hand")["cut"], 11.5, "③を選ぶと、今の線の所から")
    d = type_sec(ed, "0:36")
    set_slider(ed, "stFadeSl", 0)
    t.eq((d["cut"], length_text(ed), ed.js("document.querySelector('#dirtyDlg [data-v=ok]').disabled")), (36, "曲の長さ: 0:36.0（変わりません）", True), "変わらない時は押せない")
    press(ed, "cancel")
    t.eq((project(ed), tail(ed)["fade"], dirty(ed)["same"]), (before, 0, True), "やめる＝何も変わらない")
    t.no_errors()


def test_default_is_the_shorter(t):
    '''①の方が短くなる曲では①を選んでおく（最後のノーツの 2 秒後より前へは行かない）。全部無音の曲では①は選べない'''
    ed = _open(t, parts=[(3, 0.5, 0.5), (12, 0.0001, 0.0001)])
    d = open_tail(ed)
    t.eq((d["mode"], d["lo"]), ("quiet", 3.51), "①")
    _near(t, d["cut"], 3.51, "音は 3 秒で消えるが、最後のノーツ 1.5 秒の 2 秒後まで残す")
    t.ok(any("2 秒後より前では切れません" in s for s in warns(ed)), f"下限の説明 {warns(ed)}")
    press(ed, "cancel")
    load_tail_song(ed, parts=[(15, 0, 0)], name="silent.wav")
    d = open_tail(ed)
    t.eq((d["mode"], d["cuts"]["quiet"], ed.js("document.querySelector('#dirtyDlg input[value=quiet]').disabled")), ("after", None, True), "全部無音")
    press(ed, "cancel")
    t.no_errors()


def test_drag_line(t):
    '''波形の線をドラッグ: ③になり、その位置へ動く。最後のノーツの 2 秒後より前・曲の終わりより後ろへは動かない'''
    ed = _open(t)
    d = open_tail(ed)
    x0, y = line_xy(ed, d["cut"])
    x1, _ = line_xy(ed, 15)
    ed.drag(x0, y, x1, y)
    d = dlg(ed)
    t.eq(d["mode"], "hand", "手で")
    _near(t, d["cut"], 15, "ドラッグした所", 0.12)
    v = d["view"]
    ed.drag(x1, y, line_xy(ed, 0)[0], y)
    t.eq(dlg(ed)["cut"], 3.51, "前の端: 最後のノーツ 1.5 秒の 2 秒後まで")
    ed.drag(*line_xy(ed, 3.51), line_xy(ed, 36)[0] + 80, y)
    t.eq((dlg(ed)["cut"], dlg(ed)["view"]), (36, v), "後ろの端・波形の範囲は動かない")
    press(ed, "cancel")
    t.no_errors()


def test_trim_undo_save(t):
    '''詰める: Music の終わりが縮み、フェードが付き、未保存のランプが点く。1 回の Ctrl+Z で両方戻ってランプも消え、やり直しで両方付く。保存する中身は musicSegs と graph.song.fadeOut。
    時刻の表示の曲の長さ・溝のボタンの色も変わる。フェード 0 ならキーを持たない'''
    ed = _open(t)
    t.eq(dirty(ed)["same"], True, "初めは保存済みと同じ")
    u0 = state(ed)["undo"]
    _trim(ed, "0:20", 3)
    s = tail(ed)
    t.eq((s["end"], s["egg"], s["fade"], s["on"], s["btn"]["cls"], s["btn"]["text"]), (20, 20, 3, True, "on", "✓ 終わりを詰めた"), "長さ・フェード・ボタン")
    t.ok("0:20.0・フェードアウト 3.0 秒" in s["btn"]["tip"], s["btn"]["tip"])
    t.eq(_music(ed), {"beat": 0, "segs": [{"beat": 0, "off": 0, "dur": 20}]}, "Music の右端を縮めた形")
    t.eq((state(ed)["undo"], dirty(ed)["same"]), (u0 + 1, False), "履歴は 1 つ・未保存")
    wait_until(ed, "/ \\/ 0:20 /.test(document.getElementById('time').textContent)", label="時刻の表示の曲の長さ")
    pj = project(ed)
    t.eq((pj["musicSegs"], pj["graph"]["song"]["fadeOut"]), ([{"beat": 0, "off": 0, "dur": 20}], 3), "保存する中身")
    nle_mouse(ed)
    undo(ed)
    wait_until(ed, "window._dbgApp.tail().egg===36", label="Undo")
    s = tail(ed)
    t.eq((s["fade"], s["on"], _music(ed)["segs"], dirty(ed)["same"], "fadeOut" in project(ed)["graph"]["song"]), (0, False, None, True, False), "1 回で両方戻る")
    redo(ed)
    wait_until(ed, "window._dbgApp.tail().egg===20", label="Redo")
    t.eq(tail(ed)["fade"], 3, "やり直しで両方")
    undo(ed)
    _trim(ed, "0:20", 0)
    t.eq(("fadeOut" in project(ed)["graph"]["song"], tail(ed)["egg"]), (False, 20), "フェード 0 はキーを持たない")
    t.no_errors()


def test_already_trimmed_and_restore(t):
    '''もう詰めてある時（Music の右端を手で縮めた時も）は今の値で開き、［元の長さに戻す］で長さもフェードも戻る（未保存のランプも消える）。詰めていない時は出さない'''
    ed = _open(t)
    open_tail(ed)
    t.eq(ed.js("!!document.querySelector('#dirtyDlg [data-v=restore]')"), False, "詰めていない時は［元の長さに戻す］は無い")
    press(ed, "cancel")
    _set_music(ed, [{"beat": 0, "off": 0, "dur": 17.345}], 1.5)
    wait_until(ed, "window._dbgApp.tail().btn.cls==='on'", label="詰めてある色")
    d = open_tail(ed)
    t.eq((d["mode"], d["cut"], d["fade"], d["end"]), ("hand", 17.345, 1.5, 36), "今の値で開く・波形は元の音源の終わりまで")
    t.eq(length_text(ed), "曲の長さ: 0:17.3（変わりません）", "今の長さ")
    t.eq(ed.js("document.querySelector('#dirtyDlg [data-v=ok]').disabled"), True, "変えていない")
    type_sec(ed, "0:30")
    t.eq(length_text(ed), "曲の長さ: 0:17.3 → 0:30.0（12.7 秒長く）", "後ろへも動かせる")
    press(ed, "restore")
    s = tail(ed)
    t.eq((s["egg"], s["fade"], s["on"], _music(ed)["segs"]), (36, 0, False, None), "元の長さ")
    wait_until(ed, "window._dbgApp.dirty().same===true", label="元に戻せば未保存も消える")
    nle_mouse(ed)
    undo(ed)
    wait_until(ed, "window._dbgApp.tail().egg===17.345&&window._dbgApp.tail().fade===1.5", label="戻す事も 1 回の Undo で取り消せる")
    t.no_errors()


def test_split_music(t):
    '''分割した Music: 切る所より後ろの区間は消し、またぐ区間を縮める。区間の間で切ると前の区間の終わりまで。無音追加つき・右クリックのメニューから'''
    ed = _open(t)
    segs = [{"beat": 0, "off": 0, "dur": 10}, {"beat": 24, "off": 12, "dur": 8}, {"beat": 44, "off": 20, "dur": 16}]   # 0〜10・12〜20・22〜38 秒（10〜12・20〜22 秒は無音）
    _set_music(ed, segs)
    m = ed.js("window._dbgApp.musicScreen(4)")
    menu(ed, m["x"], m["top"] + m["h"] * 0.6, "曲の終わりを詰める…")
    wait_open(ed)
    t.eq((dlg(ed)["now"], dlg(ed)["end"]), (38, 38), "今の長さ")
    d = type_sec(ed, "0:21")
    t.eq(d["cut"], 20, "区間の間＝前の区間の終わり")
    type_sec(ed, "0:15")
    press(ed, "ok")
    t.eq(_music(ed)["segs"], [segs[0], {"beat": 24, "off": 12, "dur": 3}], "後ろの区間を消し、またぐ区間を縮める")
    t.eq((tail(ed)["egg"], tail(ed)["fade"]), (15, 2), "長さ・フェード")
    nle_mouse(ed)
    undo(ed)
    wait_until(ed, "window._dbgApp.tail().egg===38", label="Undo")
    t.eq((_music(ed)["segs"], tail(ed)["fade"]), (segs, 0), "消した区間も戻る")
    t.no_errors()


def test_notes_lights_and_warnings(t):
    '''最後の物は全部の難易度から探す（開いていない難易度・テンポパートの後ろも）。切る所より後ろのライトの数・フェードがノーツに掛かる・試聴ノードの注意。ライトは消さない'''
    ed = open_nle(t, "rich")
    load_tail_song(ed)   # 120BPM・拍 16 から 150
    ed.js("""(()=>{ const rt=window._dbg.rt, L=JSON.parse(rt.dumpDomain('light')), ev=L.lightEvents[0]; for(const b of [40,50,60]) L.lightEvents.push({...ev,beat:b}); rt.restoreDomain('light',JSON.stringify(L)); return 1; })()""")
    d = open_tail(ed)
    t.eq(state(ed)["diff"], "HardStandard.dat", "開いている難易度（最後は壁の 17 拍）")
    _near(t, d["last"], ed.js("window._dbgApp.beatSec(25)"), "最後の物＝開いていない Expert の壁（23 拍から 2 拍）の終わり・テンポパートの後ろの秒", 1e-6)
    type_sec(ed, "0:20")   # ライトは 17.6 秒（40 拍）・21.6 秒・25.6 秒
    t.ok(any("ライトが 2 個あります" in s and "消しません" in s for s in warns(ed)), f"切る所より後ろのライト {warns(ed)}")
    d = set_slider(ed, "stAfter", 2)
    t.eq(any("最後のノーツに掛かります" in s for s in warns(ed)), False, "フェード 2 秒・2 秒残す＝掛からない")
    set_slider(ed, "stFadeSl", 4)
    t.ok(any("最後のノーツに掛かります" in s for s in warns(ed)), f"フェードが最後のノーツに掛かる {warns(ed)}")
    t.eq(dlg(ed)["cut"], d["cut"], "切る所は変えない")
    t.eq(any("試聴ノード" in s for s in warns(ed)), False, "試聴の区間は切る所より前")
    n = state(ed)["counts"]["lights"]
    press(ed, "ok")
    t.eq(state(ed)["counts"]["lights"], n, "ライトは消さない")
    t.no_errors()


def test_audition(t):
    '''［▶ 終わりを試聴］: まだ決めていない値で、フェードの始まりの 3 秒前から終わりまで鳴らす。もう一度押すと止まり、値を変えても・閉じても止まる。本編の再生・試聴ノードとは排他。終わりまで鳴れば止まる'''
    ed = _open(t)
    _go(ed, 2)
    _play(ed)
    open_tail(ed)
    t.eq(state(ed)["playing"], True, "開いただけでは止めない")
    type_sec(ed, "0:12")
    click_sel(ed, "#stAud")
    a = tail(ed)["aud"]
    t.eq((a["from"], a["end"], a["fade"], state(ed)["playing"], ed.js("window._dbgApp.prev().playing")), (7, 12, 2, False, False), "7 秒から 12 秒まで・本編は止まる")
    t.eq(a["sched"], [{"when": 0, "bo": 7, "du": 5}], "鳴らす所")
    t.eq((tail(ed)["egg"], ed.js("document.getElementById('stAud').textContent")), (36, "■ 止める"), "まだ詰めていない・ボタンの文字")
    wait_until(ed, "(window._dbgApp.tail().aud||{}).pos>7.3", label="進む")
    click_sel(ed, "#stAud")
    t.eq((tail(ed)["aud"], ed.js("document.getElementById('stAud').textContent")), (None, "▶ 終わりを試聴"), "もう一度押すと止まる")
    click_sel(ed, "#stAud")
    t.ok(tail(ed)["aud"], "鳴らす")
    set_slider(ed, "stFadeSl", 1)
    t.eq(tail(ed)["aud"], None, "値を変えたら止まる")
    ed.key(" ")
    a = tail(ed)["aud"]
    t.eq((a["from"], a["fade"]), (8, 1), "Space でも試聴・新しい値で")
    press(ed, "cancel")
    t.eq(tail(ed)["aud"], None, "閉じたら止まる")
    node_col_to(ed, "info")
    click_sel(ed, "#infoWorld .iGrp[data-node='p1'] .pvPlay")
    wait_until(ed, "window._dbgApp.prev().playing", label="試聴ノードの再生")
    node_col_to(ed, "nle")
    open_tail(ed)
    type_sec(ed, "0:04")
    set_slider(ed, "stFadeSl", 0)
    click_sel(ed, "#stAud")
    t.eq((ed.js("window._dbgApp.prev().playing"), tail(ed)["aud"]["from"]), (False, 1), "試聴ノードも止まる・フェード 0 は 3 秒前から")
    wait_until(ed, "!window._dbgApp.tail().aud", label="終わりまで鳴ったら止まる")
    t.eq(ed.js("document.getElementById('stAud').textContent"), "▶ 終わりを試聴", "ボタンも戻る")
    press(ed, "cancel")
    t.no_errors()


def test_keys(t):
    '''Esc＝やめる・Enter＝詰める（秒の欄では打った値の確定だけ）。Space は試聴で、裏の再生・削除などのショートカットには渡らない'''
    ed = _open(t)
    n, u = state(ed)["counts"]["notes"], state(ed)["undo"]
    open_tail(ed)
    for k in ("Delete", "a", "ArrowRight", "m"):
        ed.key(k)
    ed.key("z", ctrl=True)
    s = state(ed)
    t.eq((s["counts"]["notes"], s["undo"], s["cur"], s["playing"]), (n, u, 0, False), "裏へ渡らない")
    ed.key("Escape")
    wait_closed(ed)
    t.eq(tail(ed)["egg"], 36, "Esc＝やめる")
    open_tail(ed)
    type_sec(ed, "0:09")
    t.ok(dlg(ed) and dlg(ed)["cut"] == 9, "欄の Enter では閉じない")
    ed.key("Enter")
    wait_closed(ed)
    t.eq(tail(ed)["egg"], 9, "Enter＝詰める")
    t.no_errors()


def _armed(t, ed, name, a, b):
    """再生中のフェードの予約が、曲の a〜b 秒を今の時計で直した時刻にあるか"""
    s = ed.js("({p:window._dbgApp.tail().play,c:window._dbgApp.speed()})")
    c, p = s["c"], s["p"]
    ctx = lambda x: c["startedAt"] + (x - c["offset"]) / c["rate"]
    t.ok(p["node"] and p["at"], f"{name}: フェードの予約がある {p}")
    _near(t, p["at"]["from"], ctx(a), f"{name}: 下げ始める時刻", 1e-6)
    _near(t, p["at"]["to"], ctx(b), f"{name}: 終わりの時刻", 1e-6)


def _gain_follows(t, ed, name, a, b):
    """フェードの途中で、実際の大きさが曲の秒どおりに下がっている"""
    mid = a + (b - a) * 0.4
    wait_until(ed, f"(s=>s.playing&&s.song>{mid})(window._dbgApp.speed())", label=f"{name}: フェードの途中")
    s = ed.js("({g:window._dbgApp.tail().play.gain,s:window._dbgApp.speed().song})")
    _near(t, s["g"], (b - s["s"]) / (b - a), f"{name}: 今の大きさ", 0.06)


def test_play_fade(t):
    '''再生のフェード: 100% でも 50% でも、曲の終わりの手前の同じ所から下がる（予約の時刻は時計の 1 つを通す）。途中から始めれば、その大きさから。フェードが無ければ音量部品を挟まず、
    予約は前と同じ。曲の終わりの繰り返しは今のまま'''
    ed = _open(t)
    _go(ed, 5)
    _play(ed)
    t.eq((tail(ed)["play"]["node"], ed.js("window._dbgApp.stems().sched")), (False, [{"n": "song", "rel": 0, "bo": 2.5, "du": 33.5}]), "フェード無し＝前と同じ予約")
    _stop(ed)
    _trim(ed, "0:06", 2)
    _go(ed, 5)
    _play(ed)
    t.eq(ed.js("window._dbgApp.stems().sched"), [{"n": "song", "rel": 0, "bo": 2.5, "du": 3.5}], "切った所まで")
    _armed(t, ed, "100%", 4, 6)
    _gain_follows(t, ed, "100%", 4, 6)
    wait_until(ed, "window._dbgApp.speed().song<2&&window._dbgApp.state().playing", label="曲の終わりで先頭から繰り返す")
    _armed(t, ed, "繰り返し", 4, 6)
    _near(t, tail(ed)["play"]["gain"], 1, "先頭では元の大きさ")
    _stop(ed)
    _go(ed, 10)   # 5 秒＝フェードの真ん中から
    _play(ed)
    wait_until(ed, "window._dbgApp.speed().song>5.1", label="鳴り始める")
    s = ed.js("({g:window._dbgApp.tail().play.gain,s:window._dbgApp.speed().song})")
    _near(t, s["g"], (6 - s["s"]) / 2, "フェードの途中から始めた大きさ", 0.06)
    _stop(ed)
    ed.js("(e=>{ e.value=50; e.dispatchEvent(new Event('input',{bubbles:true})); return 1; })(document.getElementById('speedSl'))")
    _go(ed, 7)
    _play(ed)
    _armed(t, ed, "50%", 4, 6)
    _gain_follows(t, ed, "50%", 4, 6)
    ed.js("(e=>{ e.value=100; e.dispatchEvent(new Event('input',{bubbles:true})); return 1; })(document.getElementById('speedSl'))")
    wait_until(ed, "window._dbgApp.speed().rate===1", label="再生中に 100% へ")
    s = ed.js("({p:window._dbgApp.tail().play,c:window._dbgApp.speed()})")
    _near(t, s["p"]["at"]["to"], s["c"]["startedAt"] + 6 - s["c"]["offset"], "速さを変えた後も、曲の終わりちょうどで 0", 1e-6)
    _stop(ed)
    t.eq(tail(ed)["play"], None, "止めたら残らない")
    t.no_errors()


def test_play_fade_follows_changes(t):
    '''再生したまま曲の終わり・フェードが変わっても付いてくる: Undo（フェードが消える＝元の大きさ）・Redo（予約し直す）・Music の右端が動く。フェード無しで再生中に付いた時も'''
    ed = _open(t)
    _trim(ed, "0:20", 2)
    _go(ed, 2)
    _play(ed)
    _armed(t, ed, "初め", 18, 20)
    nle_mouse(ed)
    undo(ed)
    wait_until(ed, "window._dbgApp.tail().fade===0&&window._dbgApp.tail().play.at===null", label="Undo＝フェードの予約が消える")
    t.eq((tail(ed)["play"]["gain"], state(ed)["playing"]), (1, True), "元の大きさ・再生は続く")
    _stop(ed)
    _go(ed, 2)
    _play(ed)
    t.eq(tail(ed)["play"]["node"], False, "フェード無しの再生")
    nle_mouse(ed)
    redo(ed)
    wait_until(ed, "(window._dbgApp.tail().play||{}).node", label="Redo＝再生したままフェードが付く")
    _armed(t, ed, "Redo の後", 18, 20)
    _set_music(ed, [{"beat": 0, "off": 0, "dur": 15}], 2)
    wait_until(ed, "Math.abs(window._dbgApp.tail().end-15)<1e-9", label="右端が動いた")
    ed.wait(0.1)
    _armed(t, ed, "右端を動かした後", 13, 15)
    t.eq(state(ed)["playing"], True, "再生は続く")
    _stop(ed)
    t.no_errors()


def test_play_fade_with_stems(t):
    '''パートの音を聞く間も、同じ所からフェードする（再生中にパートを替えても・50% でも）'''
    ed = open_nle(t, "basic")
    use_root(ed)
    try:
        put_stems(ed)
        onset_mock(ed, stems={"pass": True}, stem={"pass": True}, separate={"pass": True}, stemWave={"pass": True})
        open_with_onsets(ed, sample_onsets())
        load_song(ed)
        _set_music(ed, [{"beat": 0, "off": 0, "dur": 12}], 2)
        to_onset(ed)
        solo_click(ed, "vocal")
        wait_active(ed, ["vocal"])
        _go(ed, 4)
        _play(ed)
        t.eq(ed.js("window._dbgApp.stems().srcs"), ["vocal"], "歌だけ")
        _armed(t, ed, "歌", 10, 12)
        solo_click(ed, "drums")
        wait_active(ed, ["vocal", "drums"])
        _armed(t, ed, "歌＋ドラム（再生中に替えた）", 10, 12)
        t.eq([round(q["bo"] + q["du"], 1) for q in ed.js("window._dbgApp.stems().sched")], [12, 12], "切った所まで")
        ed.js("(e=>{ e.value=50; e.dispatchEvent(new Event('input',{bubbles:true})); return 1; })(document.getElementById('speedSl'))")
        wait_until(ed, "window._dbgApp.speed().rate===0.5", label="50%")
        _armed(t, ed, "50%", 10, 12)
        _stop(ed)
    finally:
        restore_root(ed)
    t.no_errors()


def test_analysis_band_stays(t):
    '''曲の解析の後に曲の終わりを詰めても、解析の帯は「目盛りが変わりました」にならない（残っている所の拍と音の対応は同じ）。Music を動かせば今までどおり出る'''
    ed = _open(t)
    run_analysis(ed, None, tempo=TEMPO_SAME)
    _trim(ed, "0:18", 2)
    ed.wait(0.3)
    t.eq((ed.js("window._dbgApp.analysis().stale"), tail(ed)["egg"]), (False, 18), "詰めた後")
    _set_music(ed, [{"beat": 2, "off": 0, "dur": 18}], 2)
    wait_until(ed, "window._dbgApp.analysis().stale", label="動かすと「解析し直して」")
    t.no_errors()


def test_new_song_and_new_project(t):
    '''新しい音源を取り込むと Music は 1 本に戻る・フェードも外れる（詰めたのは前の曲の物＝ボタンも「✂」に戻る）。新規（開く前の片付け）でも消える'''
    ed = _open(t)
    _trim(ed, "0:20", 3)
    load_tail_song(ed, parts=[(12, 0.5, 0.5)], name="other.wav")
    s = tail(ed)
    t.eq((s["egg"], s["fade"], _music(ed)["segs"], s["on"]), (12, 0, None, False), "別の曲")
    _trim(ed, "0:08", 3)
    ed.js("window._dbg.rt.applyProject(null)")
    wait_until(ed, "window._dbgApp.tail().btn.cls==='off'", label="新規")
    t.eq(tail(ed)["fade"], 0, "新規ではフェードも消える")
    t.no_errors()
