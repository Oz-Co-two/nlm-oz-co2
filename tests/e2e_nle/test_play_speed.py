"""再生速度（下の再生のツールバーのスライダー #speedSl・25〜100%・2026-12-21・js/audio/play-speed.js）。docs/開発メモ/音と書き出し.md「再生速度」。

100% では予約が前と同じ（伸ばす処理を通らない）・遅い時は時計の 1 つ（曲の秒 ⇔ AudioContext の時刻）で曲の音・赤い線・打点のクリックが一緒に遅くなる・
再生中に変えても位置が飛ばず続く・止めたら予約も裏の処理も残らない・パートの音・Music のカット・無音追加・テンポパートとの組み合わせ・曲の終わりの繰り返しと
ChroMapper モードの停止・新規と開くで 100%・未保存にしない・設定に書かない・触った後のショートカット・REPLAY とつないだ間は効かない・狭い窓の並び。
伸ばした音そのもの（位置・高さ・つなぎ目）は tests/unit_js/test_play_speed.py。素材 basic は BPM 120・16 秒（1 拍＝0.5 秒）。"""
import json

from e2e_helpers import dirty, hover_3d, node_col_to, project_text, state, wait_until
from nle_helpers import open_nle, scr, set_field
from onset_helpers import btn, onset_mock, open_with_onsets, sample_onsets, to_onset, wait_fresh
from stem_helpers import load_song, put_stems, restore_root, solo_click, use_root, wait_active

CUR = "window._dbgApp.state().cur"
PLAYING = "window._dbgApp.state().playing"


def sp(ed):
    return ed.js("window._dbgApp.speed()")


def put(ed, pct):
    """スライダーの値を変える（input の知らせ＝ドラッグ中と同じ道）"""
    ed.js(f"(e=>{{ e.value={pct}; e.dispatchEvent(new Event('input',{{bubbles:true}})); return 1; }})(document.getElementById('speedSl'))")


def _rect(ed, sel):
    return ed.js(f"(e=>{{ if(!e||!e.getClientRects().length) return null; const r=e.getBoundingClientRect(); return {{l:r.left,t:r.top,r:r.right,b:r.bottom}}; }})(document.querySelector({json.dumps(sel)}))")


def _xy(ed, pct):
    """スライダーのつまみが pct% の所（つまみの幅は 16px）"""
    r = _rect(ed, "#speedSl")
    return r["l"] + 8 + (pct - 25) / 75 * (r["r"] - r["l"] - 16), (r["t"] + r["b"]) / 2


def _ui(ed):
    return ed.js("""(()=>{ const g=document.getElementById('tbgSpeed'), s=document.getElementById('speedSl');
      return {val:+s.value,txt:document.getElementById('speedVal').textContent,slow:g.classList.contains('slow'),off:g.classList.contains('off'),dis:s.disabled,tip:g.title}; })()""")


def _go(ed, beat):
    ed.js(f"window._dbg.rt.seekEase({beat},0);1")
    wait_until(ed, f"Math.abs({CUR}-{beat})<1e-9&&!window._dbgApp.cam().anim", label=f"{beat} 拍へ")


def _play(ed):
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, PLAYING, label="再生")


def _stop(ed):
    if state(ed)["playing"]:
        hover_3d(ed)
        ed.key(" ")
        wait_until(ed, "!" + PLAYING, label="止める")


def _lead(ed, ms):
    set_field(ed, "leadInField", ms)
    wait_until(ed, f"window._dbgApp.prev().leadInMs==={ms}", label=f"無音追加 {ms}ms")


def _watch_srcs(ed):
    """予約して、まだ鳴り終わっても止められてもいない源を window.__live に数える・作った数を window.__made に"""
    ed.js("""(()=>{ const a=window._dbg.rt.actx, mk=a.createBufferSource.bind(a); window.__live=new Set(); window.__made=0;
      a.createBufferSource=()=>{ const s=mk(); window.__live.add(s); window.__made++; const stop=s.stop.bind(s); s.addEventListener('ended',()=>window.__live.delete(s));
        s.stop=w=>{ if(!w) window.__live.delete(s); return stop(w||0); }; return s; }; })();1""")


def _live(ed):
    """(鳴り終わっていない源の数, 今の遅い曲の予約の数)。同じ時に読む"""
    return ed.js("[window.__live.size, window._dbgApp.speed().slow.nodes]")


def _near(t, got, want, msg, tol=1e-6):
    t.ok(abs(got - want) <= tol, f"{msg}: {got} / {want}")


def test_speed_slider(t):
    '''下の再生のツールバーのスライダー: 初めは 100%。ドラッグで 5% 刻みに変わり、100% でない間は色が付く。ダブルクリックで 100%（印の上でも）。ツールチップに今の値。
    未保存・履歴・保存する中身・設定に関係しない'''
    ed = open_nle(t, "basic")
    before, keys, u0 = project_text(ed), ed.js("Object.keys(localStorage).sort()"), state(ed)["undo"]
    tip = "再生速度 {}%（曲をゆっくり再生します。音の高さは変わりません。ダブルクリックで 100% に戻す）"
    t.eq(_ui(ed), {"val": 100, "txt": "100%", "slow": False, "off": False, "dis": False, "tip": tip.format(100)}, "初めは 100%")
    (x0, y), (x1, _) = _xy(ed, 100), _xy(ed, 50)
    ed.drag(x0, y, x1, y)
    wait_until(ed, "window._dbgApp.speed().pct===50", label="ドラッグで 50%")
    t.eq((_ui(ed), sp(ed)["rate"]), ({"val": 50, "txt": "50%", "slow": True, "off": False, "dis": False, "tip": tip.format(50)}, 0.5), "50%")
    ed.click(x1, y)
    ed.click(x1, y, count=2)
    wait_until(ed, "window._dbgApp.speed().pct===100", label="ダブルクリックで 100%")
    ed.click(*_xy(ed, 25))
    wait_until(ed, "window._dbgApp.speed().pct===25", label="左の端＝25%")
    i = _rect(ed, "#speedIco")
    ix, iy = (i["l"] + i["r"]) / 2, (i["t"] + i["b"]) / 2
    ed.click(ix, iy)
    ed.click(ix, iy, count=2)
    wait_until(ed, "window._dbgApp.speed().pct===100", label="印のダブルクリックでも 100%")
    put(ed, 70)
    ed.wait(1.2)   # 未保存の判定・設定の写しは間を置いて走る
    t.eq((dirty(ed)["lamp"], state(ed)["undo"]), (False, u0), "未保存にならない・履歴も増えない")
    t.eq(project_text(ed), before, "保存する中身は同じ")
    t.eq(ed.js("Object.keys(localStorage).sort()"), keys, "設定のキーは増えない")
    t.no_errors()


def test_shortcuts_after_slider(t):
    '''スライダーを触った後も、Space・→ がそのまま効く（フォーカスを残さない）'''
    ed = open_nle(t, "basic")
    ed.drag(*_xy(ed, 100), *_xy(ed, 60))
    wait_until(ed, "window._dbgApp.speed().pct===60", label="60%")
    t.ok(ed.js("document.activeElement.id!=='speedSl'"), "フォーカスが外れている")
    ed.key("ArrowRight")
    wait_until(ed, f"{CUR}===0.5", label="→＝1 刻み進む")
    t.eq(sp(ed)["pct"], 60, "→ でスライダーは動かない")
    ed.key(" ")
    wait_until(ed, PLAYING, label="Space で再生")
    ed.key(" ")
    wait_until(ed, "!" + PLAYING, label="Space で止める")
    t.no_errors()


def test_full_speed_unchanged(t):
    '''100% の時は伸ばす処理を通らず、曲の源 1 つを今までと同じ時刻・位置・長さで予約する（遅くしてから 100% に戻した時も・無音追加の時も）'''
    ed = open_nle(t, "basic")
    sched = "window._dbgApp.stems().sched"
    for name, before in (("初めから", None), ("50% にしてから戻した", 50)):
        if before:
            put(ed, before)
            put(ed, 100)
        _go(ed, 5)
        _play(ed)
        s = sp(ed)
        t.eq((s["rate"], s["slow"], s["srcs"]), (1, None, 1), f"{name}: 伸ばさない・源は 1 つ")
        t.eq(ed.js(sched), [{"n": "song", "rel": 0, "bo": 2.5, "du": 13.5}], f"{name}: 予約")
        t.eq(s["offset"], 2.5, "始めた所")
        _near(t, s["song"], 2.5 + s["now"] - s["startedAt"], "曲の秒＝始めた所＋経った時間", 1e-9)
        _stop(ed)
    _lead(ed, 500)
    _go(ed, 0)
    _play(ed)
    r = ed.js(sched)
    t.eq([(x["bo"], round(x["rel"], 9)) for x in r], [(0, 0.5)], "無音追加 0.5 秒: 0.5 秒後に音の頭から")
    _stop(ed)
    t.no_errors()


def test_half_speed_clock(t):
    '''50%: 曲の秒・赤い線は、実時間の半分の速さで進む。先に作った音は、隙間なく続き、時計どおりの時刻に予約してある（3 秒先まで）。音の出口の遅れの分も半分'''
    ed = open_nle(t, "basic")
    lat1 = sp(ed)["latB"]
    put(ed, 50)
    _go(ed, 4)
    _play(ed)
    wait_until(ed, "(s=>s.now>s.startedAt)(window._dbgApp.speed())", label="鳴り始め（始めた所で待つ 10ms の後）")
    ms = "(()=>{ const s=window._dbgApp.speed(); return [performance.now()/1000, s.now, s.song]; })()"
    a = ed.js(ms)
    ed.wait(1.6)
    b = ed.js(ms)
    _near(t, (b[2] - a[2]) / (b[1] - a[1]), 0.5, "曲の秒の進み÷AudioContext の進み", 1e-6)
    _near(t, (b[2] - a[2]) / (b[0] - a[0]), 0.5, "曲の秒の進み÷実時間の進み", 0.04)
    s = sp(ed)
    t.ok(abs(state(ed)["cur"] / 2 - s["song"]) < 0.12, f"赤い線（{state(ed)['cur']} 拍）は曲の秒（{s['song']}）と同じ所")
    _near(t, s["latB"], lat1 / 2, "音の出口の遅れの拍も半分", 1e-9)
    q = s["slow"]
    t.eq((s["srcs"], q["rate"], q["gaps"]), (0, 0.5, 0), "100% の予約は無い・途切れない")
    t.ok(2.5 < q["ahead"] < 3.3, f"約 3 秒先まで作ってある {q['ahead']}")
    log = q["log"]
    t.ok(all(abs(y["when"] - x["when"] - x["du"]) < 1e-6 for x, y in zip(log, log[1:])), "隙間・重なりなく続く")
    t.ok(all(abs(x["song"] - (s["offset"] + (x["when"] - s["startedAt"]) * 0.5)) < 1e-4 for x in log), "予約の時刻は時計どおり")
    _stop(ed)
    t.no_errors()


def test_change_while_playing(t):
    '''再生中に速さを変える: 止まらず、位置が飛ばず、今の位置から続く。ドラッグのように続けて変えても、鳴らすのは最後の 1 つだけ（前の音が残って重ならない）。100% に戻すと元の道'''
    ed = open_nle(t, "basic")
    _watch_srcs(ed)
    _go(ed, 2)
    _play(ed)
    ed.js("""window.__p=[]; (function f(){ if(!window.__p) return; const s=window._dbgApp.speed(); window.__p.push([s.now,s.song,s.rate,s.playing]); requestAnimationFrame(f); })();1""")
    ed.wait(0.3)
    # 実際のドラッグ（100% → 25% → 60%）
    m = dict(button="left", buttons=1, clickCount=1)
    x, y = _xy(ed, 100)
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, **m)
    for p in list(range(95, 20, -5)) + list(range(30, 65, 5)):
        ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=_xy(ed, p)[0], y=y, **m)
        ed.wait(0.02)
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=_xy(ed, 60)[0], y=y, button="left", buttons=0, clickCount=1)
    wait_until(ed, "window._dbgApp.speed().rate===0.6", label="60%")
    ed.wait(0.4)
    ps = ed.js("(p=>{ window.__p=null; return p; })(window.__p)")
    t.ok(all(p[3] for p in ps), "ずっと再生中")
    t.ok(len({p[2] for p in ps}) >= 4, f"動かしている間も速さが変わる {sorted({p[2] for p in ps})}")
    bad = [(a, b) for a, b in zip(ps, ps[1:]) if not -1e-9 <= b[1] - a[1] <= (b[0] - a[0]) + 1e-6]
    t.eq(bad, [], "曲の秒は戻らず、実時間より速く進まない（飛ばない）")
    s = sp(ed)
    t.ok(all(abs(x["song"] - (s["offset"] + (x["when"] - s["startedAt"]) * 0.6)) < 1e-4 for x in s["slow"]["log"]), "新しい速さの時計どおりに予約")
    t.eq(*_live(ed), "残っているのは今の速さの予約だけ")
    put(ed, 100)
    wait_until(ed, "window._dbgApp.speed().rate===1", label="100%")
    ed.wait(0.2)
    s = sp(ed)
    t.eq((s["playing"], s["slow"], s["srcs"], ed.js("window.__live.size")), (True, None, 1, 1), "100% は元の道の 1 つだけ")
    q = ed.js("window._dbgApp.stems().sched")[0]
    _near(t, q["bo"], s["offset"] + 0.01, "今の位置から（差し替えは 10ms 先）", 0.002)
    _stop(ed)
    t.no_errors()


def test_stop_leaves_nothing(t):
    '''止めた・位置を飛ばした後に、予約も裏の処理も残らない'''
    ed = open_nle(t, "basic")
    _watch_srcs(ed)
    put(ed, 25)
    _play(ed)
    wait_until(ed, "window._dbgApp.speed().slow.ahead>2.9", label="3 秒先まで作る")
    t.eq(*_live(ed), "予約の数")
    ed.key("ArrowRight", ctrl=True, shift=True)   # 4 拍先へ（再生は続く）
    wait_until(ed, f"{PLAYING}&&{CUR}>4", label="4 拍先から続く")
    ed.wait(0.3)
    s = sp(ed)
    t.eq(*_live(ed), "飛ばした後は、飛んだ先の予約だけ")
    t.ok(s["slow"]["log"][0]["song"] >= 2, "飛んだ先から")
    _stop(ed)
    t.eq((sp(ed)["slow"], ed.js("window.__live.size")), (None, 0), "止めた後の予約は 0")
    n = ed.js("window.__made")
    ed.wait(0.6)
    t.eq(ed.js("window.__made"), n, "止めた後は何も作らない")
    t.no_errors()


def test_click_with_slow(t):
    '''打点の試聴: 50% でも、クリックは曲と同じ時計で予約する（鳴らす時刻＝始めた時刻＋曲の秒の差÷0.5）。再生中に速さを変えると、新しい時計で予約し直す'''
    ed = open_nle(t, "basic")
    onset_mock(ed)
    open_with_onsets(ed, sample_onsets())
    load_song(ed)
    wait_fresh(ed)
    to_onset(ed)
    b = btn(ed, "click", None)
    ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    wait_until(ed, "window._dbgApp.onsets().clickOn===true", label="［♪］で入")
    put(ed, 50)
    _go(ed, 0)
    _play(ed)
    ed.wait(1.8)
    c = ed.js("window._dbgApp.onsetSnap().click")
    k, log = c["clock"], c["log"]
    t.eq(k["rate"], 0.5, "時計の速さ")
    t.ok(len(log) >= 2, f"予約した {log}")
    t.ok(all(abs(x["when"] - (k["startedAt"] + (x["t"] - k["offset"]) / 0.5)) < 0.03 if x["b"] == 0 else abs(x["when"] - (k["startedAt"] + (x["t"] - k["offset"]) / 0.5)) < 1e-9 for x in log), "鳴らす時刻")
    t.ok(max(x["when"] for x in log) <= c["now"] + 0.3 + 1e-6, "先読みは実時間で 0.3 秒")
    n = c["total"]
    put(ed, 80)
    wait_until(ed, f"window._dbgApp.speed().rate===0.8&&window._dbgApp.onsetSnap().click.total>{n}", label="80% で予約し直す")
    c = ed.js("window._dbgApp.onsetSnap().click")
    k, x = c["clock"], c["log"][-1]
    _near(t, x["when"], k["startedAt"] + (x["t"] - k["offset"]) / 0.8, "新しい時計での時刻", 1e-9)
    bs = [x["b"] for x in c["log"] if x["when"] <= c["now"]]
    t.eq(bs, sorted(set(bs)), "鳴った打点は 1 回ずつ（変えた時に鳴らし直さない）")
    _stop(ed)
    t.eq(ed.js("window._dbgApp.onsetSnap().click.pending"), 0, "止めたら予約なし")
    t.no_errors()


def test_with_stems(t):
    '''パートの音を聞く: 50% では選んだパートを同じ所で足し合わせて、1 回だけ伸ばす（源の表は歌とドラムが同じ時刻・位置）。再生中にパートを替えても遅いまま続く'''
    ed = open_nle(t, "basic")
    use_root(ed)
    try:
        put_stems(ed)
        onset_mock(ed, stems={"pass": True}, stem={"pass": True}, separate={"pass": True}, stemWave={"pass": True})
        open_with_onsets(ed, sample_onsets())
        load_song(ed)
        to_onset(ed)
        solo_click(ed, "vocal")
        wait_active(ed, ["vocal"])
        put(ed, 50)
        _go(ed, 6)
        _play(ed)
        t.eq(ed.js("window._dbgApp.stems().srcs"), ["vocal"], "歌だけ")
        x0 = sp(ed)
        solo_click(ed, "drums")
        wait_active(ed, ["vocal", "drums"])
        s = sp(ed)
        t.eq(ed.js("window._dbgApp.stems().srcs"), ["vocal", "drums"], "歌＋ドラム")
        t.eq((s["pieces"][0], len(s["pieces"])), (s["pieces"][1], 2), "同じ時刻・位置・長さで足し合わせる")
        t.eq((s["playing"], s["rate"], s["startedAt"], s["offset"]), (True, 0.5, x0["startedAt"], x0["offset"]), "時計はそのまま続く")
        t.ok(all(abs(q["song"] - (s["offset"] + (q["when"] - s["startedAt"]) * 0.5)) < 1e-4 for q in s["slow"]["log"]), "予約は時計どおり")
        _stop(ed)
    finally:
        restore_root(ed)
    t.no_errors()


def test_with_cut_leadin_tempo(t):
    '''Music を切ってずらした・無音追加・テンポパートのある曲: 遅い時に読む区間の表は 100% の時の予約と同じ。テンポの変わり目をまたいでも、赤い線は曲の秒どおり'''
    ed = open_nle(t, "rich")
    _lead(ed, 300)
    m = ed.js("window._dbgApp.musicScreen(2)")
    y = m["top"] + m["h"] * 0.6
    ed.click(m["x"], y)
    wait_until(ed, "window._dbgApp.nle().music.sel.length===1", label="Music の選択")
    ed.move(ed.js("window._dbgApp.musicScreen(8).x"), y)
    wait_until(ed, "Math.abs((window._dbgApp.nle().hover??-99)-8)<1e-6", label="拍 8 にマウス")
    ed.key("c")
    wait_until(ed, "(window._dbgApp.nle().music.segs||[]).length===2", label="Music を切る")
    _go(ed, 0)
    _play(ed)
    full = ed.js("window._dbgApp.stems().sched")
    t.eq(len(full), 2, "100%: 区間 2 つの予約")
    _stop(ed)
    put(ed, 50)
    _go(ed, 0)
    _play(ed)
    got = sp(ed)["pieces"]
    t.ok(len(got) == 2 and all(abs(a["rel"] - b["at"]) < 1e-9 and abs(a["bo"] - b["bo"]) < 1e-9 and abs(a["du"] - b["du"]) < 1e-9 for a, b in zip(full, got)), f"区間の表が同じ {full} / {got}")
    _stop(ed)
    _go(ed, 15)   # 拍 16 で BPM が変わる
    _play(ed)
    wait_until(ed, f"{CUR}>17", label="テンポの変わり目をまたぐ")
    d = ed.js("(()=>{ const s=window._dbgApp.speed(), c=window._dbgApp.state().cur; return window._dbgApp.beatSec(c)-s.song; })()")
    t.ok(-0.12 < d <= 1e-6, f"赤い線の拍の秒は、曲の秒（最後のフレームの分だけ前）{d}")
    _stop(ed)
    t.no_errors()


def test_loop_keeps_speed(t):
    '''曲の終わり: NLM オリジナルモードは頭へ戻って、同じ速さのまま鳴り続ける。ChroMapper モードは終わりで止まる（速さは保つ）'''
    from cm_helpers import set_mode
    ed = open_nle(t, "basic")
    put(ed, 75)
    _go(ed, 31)
    _play(ed)
    wait_until(ed, f"{PLAYING}&&{CUR}<8", label="頭へ戻って続く")
    s = sp(ed)
    t.eq((s["pct"], s["rate"], s["slow"] is not None), (75, 0.75, True), "速さはそのまま")
    _stop(ed)
    set_mode(ed, "cm")
    node_col_to(ed, "nle")
    _go(ed, 31)
    _play(ed)
    wait_until(ed, "!" + PLAYING, label="終わりで止まる")
    t.ok(state(ed)["cur"] > 31.9, f"頭へ戻らない {state(ed)['cur']}")
    t.eq((sp(ed)["pct"], sp(ed)["slow"]), (75, None), "速さは保つ・予約は無い")
    t.no_errors()


def test_reset_on_new(t):
    '''新規・開くで 100% に戻る（遅いまま再生している途中でも）。未保存にならない・読み込み直すと 100%'''
    ed = open_nle(t, "basic")
    for name, js in (("新規", "window._dbg.rt.applyProject(null)"), ("開く", f"window._dbg.rt.applyProject(JSON.parse({json.dumps(project_text(ed))}))")):
        load_song(ed)
        put(ed, 40)
        _go(ed, 0)
        _play(ed)
        t.eq(sp(ed)["rate"], 0.4, f"{name}の前は 40%")
        ed.js(f"(async()=>{{ await {js}; return 1; }})()")
        wait_until(ed, "window._dbgApp.speed().pct===100", label=f"{name}で 100%")
        s = sp(ed)
        t.eq((s["rate"], s["playing"], s["slow"], _ui(ed)["val"], _ui(ed)["slow"]), (1, False, None, 100, False), f"{name}: 時計・表示・予約")
    put(ed, 40)
    ed.wait(0.8)
    ed.reload(clear_storage=False)
    t.eq((sp(ed)["pct"], _ui(ed)["txt"]), (100, "100%"), "起動した時は 100%")
    t.no_errors()


def test_replay_link_disables(t):
    '''REPLAY とつないでいる間は、スライダーが薄くなって動かせず、ツールチップで訳を言う（時計はリプレイ）。外すと、選んでいた速さに戻って効く'''
    ed = open_nle(t, "basic")
    put(ed, 50)
    ed.js("window._dbg.rt.rpSetLink({play(){},pause(){},seek(){},state(){ return {t:1,playing:true,hold:false}; }});true")
    wait_until(ed, PLAYING, label="つないだリプレイが再生中")
    u = _ui(ed)
    t.eq((u["off"], u["dis"], u["slow"]), (True, True, False), "薄い・動かせない・遅い色は出さない")
    t.ok("REPLAY とつないでいる間は" in u["tip"], u["tip"])
    ed.click(*_xy(ed, 25))
    ed.click(*_xy(ed, 25), count=2)
    ed.wait(0.2)
    s = sp(ed)
    t.eq((s["pct"], s["slow"], s["srcs"], s["song"]), (50, None, 0, 1), "押しても変わらない・NLM の音は鳴らさない・時計はリプレイ")
    ed.js("window._dbg.rt.rpSetLink(null);true")
    wait_until(ed, "!" + PLAYING, label="外す")
    u = _ui(ed)
    t.eq((u["off"], u["dis"], u["slow"], u["txt"]), (False, False, True, "50%"), "元に戻る")
    _play(ed)
    t.eq(sp(ed)["slow"]["rate"], 0.5, "50% で再生")
    _stop(ed)
    t.no_errors()


def test_wheel_back_in_real_time(t):
    '''NLE の上のホイールで戻る時に飛ばす「通ったばかりの線」は、実時間で 0.5 秒: 25% では曲の 0.125 秒＝0.25 拍。0.4 拍（実時間 0.8 秒）過ぎた線へは、1 回で戻る（曲の秒で数えると飛ばしてしまう）'''
    ed = open_nle(t, "basic")
    put(ed, 25)
    _go(ed, 10)
    s = scr(ed, 12)
    ed.move(s["x"], s["ruler"] + 40)
    ed.key(" ")
    wait_until(ed, f"{PLAYING}&&{CUR}>10.4", label="0.4 拍進む")
    ed.js("""window.__log=[]; document.getElementById('ndcv').addEventListener('wheel',()=>{ window.__log.push(window._dbgApp.state().cur); }); 1""")
    ed.wheel(s["x"], s["ruler"] + 40, 100)
    t.eq(ed.js("window.__log[0]"), 10, "10 拍の線へ戻る（8 拍まで飛ばさない）")
    ed.key(" ")
    wait_until(ed, "!" + PLAYING, label="止める")
    t.no_errors()


def test_layout_narrow(t):
    '''狭い窓（1280・1024・853）・UI文字サイズ 150%・英語・パートの札が出ている時でも、再生のツールバーは画面の中に収まり、中の部品が重ならず・切れず、左下の「✎ 単独編集」に重ならない'''
    ed = open_nle(t, "basic")
    use_root(ed)
    js = "(s=>[...document.querySelectorAll(s)].filter(e=>e.getClientRects().length).map(e=>{ const r=e.getBoundingClientRect(); return [e.id,r.left,r.right]; }))"
    try:
        for lang, zoom in (("ja", "1"), ("en", "1.5")):
            ed.js(f"localStorage.setItem('bsnm_lang','{lang}'); localStorage.setItem('bsnm_uiscale','{zoom}'); true")
            ed.wait(0.8)
            ed.reload(clear_storage=False)
            ed.load_fixture("basic")
            put(ed, 50)
            ed.js("window._dbg.rt.setEditOnly(0); document.getElementById('tbgStem').style.display=''; const c=document.getElementById('stemChipT'); c.style.display=''; c.querySelector('.scTxt').textContent='🎧 歌＋ドラムだけ'; 1")
            for w, h in ((1600, 980), (1280, 720), (1024, 576), (853, 480)):
                ed.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
                ed.wait(0.3)
                name = f"{lang}・文字 {zoom}・{w}×{h}"
                box = ed.js(js + "('#transportBar>*')")
                t.eq([x[0] for x in box], ["tbTransport", "tbgTime", "tbgSpeed", "tbgStem"], f"{name}: 並び")
                t.ok(all(a[2] <= b[1] for a, b in zip(box, box[1:])), f"{name}: 重ならない {box}")
                t.ok(box[0][1] >= 0 and box[-1][2] <= w, f"{name}: 画面の中 {box}")
                g, sl, v = _rect(ed, "#tbgSpeed"), _rect(ed, "#speedSl"), _rect(ed, "#speedVal")
                t.ok(g["l"] < sl["l"] and sl["r"] <= v["l"] and v["r"] < g["r"] and sl["r"] - sl["l"] >= 44, f"{name}: スライダーと数字 {g} {sl} {v}")
                t.eq(ed.js("(e=>e.scrollWidth<=e.clientWidth+1)(document.getElementById('tbgSpeed'))"), True, f"{name}: 切れない")
                ed.js("document.getElementById('tbgStem').style.display='none';1")
                e, b0 = _rect(ed, "#eoInd"), ed.js(js + "('#transportBar>*')")[0]
                t.ok(e and e["r"] <= b0[1], f"{name}: 左下の単独編集の表示に重ならない {e} / {b0}")
                ed.js("document.getElementById('tbgStem').style.display='';1")
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
        restore_root(ed)
    t.no_errors()
