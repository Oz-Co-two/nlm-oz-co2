"""タイムライン（NLE の数字の目盛り・スペクトログラム）の目盛りと再生位置の動かし方（2026-12-17）:
縮小した時の数字と縦の線の間引き・再生中に動かしても再生を続ける・スペクトログラムでも動かせる・カーソルの形と線・端まで動かすと窓を送る。

再生の位置は曲の長さ（素材 basic＝16 秒・BPM 120＝32 拍）の中で、時計の揺れを見込んで幅で確かめる。"""
from analysis_helpers import band_point, click_sel, run_analysis
from e2e_helpers import hover_3d, wait_until
from nle_helpers import hover, lane_y, nle_mouse, open_nle, scr, set_field

ST = "window._dbgApp.state()"
SRCS = "window._dbgApp.replay().nlm.srcs"   # 今鳴らしている曲の音の源の数（0＝無音）

# NLE のキャンバスに描いた数字の目盛り（拍の数字だけ・画面のx と幅）を、次の1回の描画で集める
_NUMS_JS = """new Promise(res=>{ const P=CanvasRenderingContext2D.prototype, of=P.fillText, out=[];
  P.fillText=function(s,x,y,...a){ if(this.canvas.id==='ndcv'&&y===2&&/^\\d+$/.test(s)) out.push({n:+s,x,w:this.measureText(s).width}); return of.call(this,s,x,y,...a); };
  requestAnimationFrame(()=>requestAnimationFrame(()=>{ P.fillText=of;
    const seen=new Map(); for(const o of out) seen.set(o.n,o); res([...seen.values()].sort((a,b)=>a.n-b.n)); })); })"""
# 縦の線（上端がルーラーの下・下端がキャンバスの下＝拍の線）の x
_LINES_JS = """new Promise(res=>{ const P=CanvasRenderingContext2D.prototype, om=P.moveTo, out=new Set(), top=window._dbgApp.nleScreen(0).lanes-window._dbgApp.nleScreen(0).top;
  P.moveTo=function(x,y){ if(this.canvas.id==='ndcv'&&Math.abs(y-top)<1e-6&&(this.strokeStyle==='#2e2e2e'||this.strokeStyle==='#232323')) out.add(x); return om.call(this,x,y); };
  requestAnimationFrame(()=>requestAnimationFrame(()=>{ P.moveTo=om; res([...out].sort((a,b)=>a-b)); })); })"""


def test_ruler_numbers_never_overlap(t):
    '''縮小しても拍の数字が重ならない: 3桁の拍まで見える長い曲（BPM 999＝271拍）で、全体が見えるまで縮小する間ずっと、描いた数字と数字の間が 6px 以上。
    縦の線も 4px より詰まらない（線が縞に見えない）'''
    ed = open_nle(t, "basic")
    set_field(ed, "bpmField", 999)
    wait_until(ed, "window._dbgApp.state().BPM===999", label="BPM 999")
    s = scr(ed)
    x, y = s["left"] + s["gut"] + 2, lane_y(ed, "n", 0)
    steps = []
    for _ in range(12):
        nums = ed.js(_NUMS_JS)
        gaps = [b["x"] - b["w"] / 2 - (a["x"] + a["w"] / 2) for a, b in zip(nums, nums[1:])]
        r = ed.js("window._dbgApp.ruler()")
        t.ok(len(nums) >= 8 and min(gaps) >= 5.99, f"{r}: 数字 {len(nums)} 個・一番狭い間 {min(gaps or [0]):.1f}px")
        t.eq({n["n"] % r["numStep"] for n in nums}, {0}, f"数字は {r['numStep']} 拍ごと")
        xs = ed.js(_LINES_JS)
        t.ok(min(b - a for a, b in zip(xs, xs[1:])) >= 3.99, f"縦の線の間隔（{r['lineStep']} 拍ごと）: {min(b - a for a, b in zip(xs, xs[1:])):.2f}px")
        steps.append(r["numStep"])
        ed.wheel(x, y, 100, ctrl=True)
    t.eq(ed.js("window._dbgApp.tl().span"), 271, "全体（曲の終わり＋4拍）が見えるまで縮小した")
    t.ok(steps[0] == 1 and steps[-1] >= 8 and steps == sorted(steps), f"縮小するほど間引く: {steps}")
    t.no_errors()


# ---- 再生中に動かす ----
def ruler(ed, beat):
    """数字の目盛りの拍 beat の位置（ページ座標）"""
    s = scr(ed, beat)
    return s["x"], (s["ruler"] + s["tempo"]) / 2


def press(ed, x, y):
    ed.move(x, y)
    ed._frame()
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", buttons=1, clickCount=1)


def drag_to(ed, x, y):
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y, button="left", buttons=1)
    ed._frame()


def release(ed, x, y):
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", buttons=0, clickCount=1)
    ed._frame()


def play_from_start(ed, sec=0.25):
    """先頭から再生を始めて少し進むまで（NLE の上の Space）"""
    nle_mouse(ed)
    ed.key(" ")
    wait_until(ed, f"{ST}.playing&&{ST}.cur>{sec * 2}", label="再生が進む")


def playing_from(ed, beat, label, upto=3.0):
    """beat から再生が続いている（止まらず・鳴る源があり・beat より前へ戻らず、進む）"""
    r = ed.js(f"(s=>({{p:s.playing,c:s.cur,n:{SRCS}}}))({ST})")
    assert r["p"] and r["n"] >= 1 and beat - 1e-6 <= r["c"] < beat + upto, f"{label}: 拍{beat}から再生が続く: {r}"
    wait_until(ed, f"{ST}.playing&&{ST}.cur>{r['c'] + 0.2}", timeout=5, label=f"{label}: 再生が進む")


def test_play_continues_ruler_click(t):
    '''再生中に数字の目盛りをクリックすると、止まらずにその拍から再生が続く。窓の右寄りを押しても、押した瞬間に窓は飛ばない
    （少しずつ送って、ヘッドを中央へ寄せる）。止めている時のクリックは、今までどおり位置が動くだけ'''
    ed = open_nle(t, "basic")
    ed.click(*ruler(ed, 4))
    wait_until(ed, f"{ST}.cur===4", label="止めている時のクリック")
    t.eq(ed.js(f"{ST}.playing"), False, "止めている時は止めたまま")
    ed.key("ArrowLeft", ctrl=True)
    wait_until(ed, f"{ST}.cur===0&&!window._dbgApp.cam().anim", label="先頭へ")
    play_from_start(ed)
    b0 = ed.js("window._dbgApp.tl().b0")
    span = ed.js("window._dbgApp.tl().span")
    far = round(b0 + span * 0.8)
    ed.js("""(()=>{ const L=window.__tl=[]; window.__stop=false; const f=()=>{ const a=window._dbgApp, s=a.state(), w=a.tl(); L.push([performance.now(),s.cur,w.b0,s.playing]);
      if(!window.__stop) requestAnimationFrame(f); }; requestAnimationFrame(f); return true; })()""")
    ed.click(*ruler(ed, far))
    playing_from(ed, far, "右寄りのクリック")
    ed.wait(1.0)
    log = ed.js("(window.__stop=true, window.__tl)")
    # 止まってよいのは、押してから離すまでの間（混んだ PC では 1 コマ挟まる）＝位置が押した拍のコマだけ
    t.ok(all(r[3] or abs(r[1] - far) < 1e-6 for r in log) and log[-1][3], f"押している間のほかは止まっていない: {[r for r in log if not r[3]][:5]}")
    k = next(i for i, r in enumerate(log) if r[1] >= far - 1e-6)
    steps = [abs(b[2] - a[2]) / span for a, b in zip(log, log[1:])]
    t.ok(abs(log[k][2] - log[k - 1][2]) < span * 0.03, f"押した瞬間に窓は飛ばない: {log[k - 1][2]:.2f} → {log[k][2]:.2f}")
    t.ok(max(steps) < 0.2, f"窓は少しずつ送る（1 コマの動きの最大 {max(steps) * 100:.0f}%）")
    f = (log[-1][1] - log[-1][2]) / span
    t.ok(0.45 < f < 0.56, f"ヘッドは中央へ寄る: 窓の {f * 100:.0f}%")
    t.eq(ed.js("window._dbgApp.state().undo"), 0, "履歴は積まない")
    t.no_errors()


def test_play_continues_ruler_drag(t):
    '''再生中に目盛りをドラッグ: つかんでいる間は音を止めて位置だけが動き、離した拍から再生が続く。止めている時のドラッグの後は止まったまま。
    つかんでいる間の Space は「離した後に再生するか」の切り替え（その場では鳴らさない）'''
    ed = open_nle(t, "basic")
    play_from_start(ed)
    x, y = ruler(ed, 6)
    press(ed, x, y)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur,{SRCS},window._dbgApp.grab()]"), [False, 6, 0, {"resume": True, "beat": 6}], "つかむと止まって無音")
    for b in (8, 11):
        x, y = ruler(ed, b)
        drag_to(ed, x, y)
        t.eq(ed.js(f"[{ST}.playing,{ST}.cur,{SRCS}]"), [False, b, 0], f"動かしている間は無音で、位置だけ拍{b}へ")
    ed.wait(0.3)
    t.eq(ed.js(f"{ST}.cur"), 11, "つかんだまま待っても進まない")
    release(ed, x, y)
    playing_from(ed, 11, "離した所から")
    # つかんでいる間の Space: 再生していた → 離しても止めたまま
    x, y = ruler(ed, 5)
    press(ed, x, y)
    ed.key(" ")
    t.eq(ed.js(f"[{ST}.playing,window._dbgApp.grab().resume]"), [False, False], "Space はその場では鳴らさない")
    x, y = ruler(ed, 7)
    drag_to(ed, x, y)
    release(ed, x, y)
    ed.wait(0.3)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur,window._dbgApp.grab()]"), [False, 7, None], "離しても止めたまま")
    # 止めている時: そのまま離せば止まったまま・Space を押してから離せばそこから再生
    press(ed, x, y)
    x, y = ruler(ed, 9)
    drag_to(ed, x, y)
    release(ed, x, y)
    ed.wait(0.2)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur]"), [False, 9], "止めている時のドラッグの後は止まったまま")
    press(ed, x, y)
    ed.key(" ")
    release(ed, x, y)
    playing_from(ed, 9, "つかんで Space を押してから離す")
    t.no_errors()


def test_ruler_grab_ends_on_blur(t):
    '''目盛りをつかんだまま別のアプリへ切り替わった（blur）時は、その位置で離した扱い: 再生していたなら続き、戻ってから（ボタンを離した後に）マウスを動かしても位置は付いてこない'''
    ed = open_nle(t, "basic")
    play_from_start(ed)
    x, y = ruler(ed, 6)
    press(ed, x, y)
    ed.js("dispatchEvent(new Event('blur'));true")
    playing_from(ed, 6, "blur")
    t.eq(ed.js("window._dbgApp.grab()"), None, "つかんだ状態は終わる")
    nle_mouse(ed)
    ed.key(" ")
    wait_until(ed, f"!{ST}.playing", label="止める")
    c = ed.js(f"{ST}.cur")
    drag_to(ed, *ruler(ed, 12))
    release(ed, *ruler(ed, 12))
    t.eq(ed.js(f"{ST}.cur"), c, "後から動かしても付いてこない")
    t.no_errors()


def test_play_continues_jumps(t):
    '''再生中の移動のキー・ボタン: 先頭へ（Ctrl+←・ボタン）・4拍（Ctrl+Shift+←→）・マーカーへ（Ctrl+[ ]・ボタン）は、飛んだ先から再生が続く。
    「前のマーカーへ」は、通ったばかりのマーカーを飛ばしてもう 1 つ前へ戻れる。曲末へ（Ctrl+→・ボタン）と ←→ の 1 コマ送りは止まる'''
    ed = open_nle(t, "basic")
    for b in (8, 14):
        hover(ed, b, "n", 1)
        ed.key("e", ctrl=True)
        wait_until(ed, f"window._dbgApp.nle().markers.some(m=>m.beat==={b})", label=f"拍{b}にマーカー")
    wait_until(ed, "document.getElementById('errToast').style.display==='none'", timeout=8, label="読み込みの通知が消える")
    play_from_start(ed)
    ed.key("]", ctrl=True)
    playing_from(ed, 8, "Ctrl+]")
    click_sel(ed, "#tbi_tp_nextkey")
    playing_from(ed, 14, "次のマーカーのボタン")
    ed.key("[", ctrl=True)   # 拍14 を通って 1 秒以内＝拍14 ではなく拍8 へ
    playing_from(ed, 8, "Ctrl+[（通ったばかりのマーカーは飛ばす）")
    wait_until(ed, f"{ST}.cur>11", label="拍8 から 1 秒より先へ進む")
    click_sel(ed, "#tbi_tp_prevkey")
    playing_from(ed, 8, "前のマーカーのボタン（通ってから 1 秒より後＝そのマーカーへ）")
    c = ed.js(f"{ST}.cur")
    ed.key("ArrowRight", ctrl=True, shift=True)
    playing_from(ed, c + 4, "Ctrl+Shift+→")
    ed.key("ArrowLeft", ctrl=True, shift=True)
    t.ok(ed.js(f"{ST}.playing&&{ST}.cur<{c + 4}"), "Ctrl+Shift+← も続く")
    ed.key("ArrowLeft", ctrl=True)
    playing_from(ed, 0, "Ctrl+←")
    ed.wait(0.4)
    click_sel(ed, "#tbi_tp_start")
    playing_from(ed, 0, "スタートに戻るのボタン")
    ed.key("ArrowRight", ctrl=True)
    wait_until(ed, f"{ST}.cur===32&&!window._dbgApp.cam().anim", label="曲末へ")
    ed.wait(0.3)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur]"), [False, 32], "曲末へは止まる（先頭へ繰り返さない）")
    ed.key("ArrowLeft", ctrl=True)
    wait_until(ed, f"{ST}.cur===0&&!window._dbgApp.cam().anim", label="先頭へ")
    play_from_start(ed)
    ed.key("ArrowRight")
    wait_until(ed, f"!{ST}.playing", label="1 コマ送りは止まる")
    t.no_errors()


def test_play_stops_past_song_end(t):
    '''再生中に、目盛りを曲の終わりより先で離すと止まる（先頭へ繰り返さない）'''
    ed = open_nle(t, "basic")
    s = scr(ed, 8)
    ed.wheel(s["x"], lane_y(ed, "n", 0), 100, ctrl=True)   # 縮小して曲の終わりの先まで見せる
    t.ok(ed.js("window._dbgApp.tl().span") >= 35, "曲末の先まで見えている")
    play_from_start(ed)
    ed.click(*ruler(ed, 34))
    ed.wait(0.4)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur]"), [False, 34], "曲末より先では止まる")
    t.no_errors()


def test_play_continues_hit_sounds_and_cam(t):
    '''再生中に先へ飛んでも、飛ばした間のノーツの通過音・メトロノームがまとめて鳴らない。カメラ固定モード（Q）でも、目盛りのクリックで再生が続き
    3D の表示の基準がヘッドの近くに付いてくる'''
    ed = open_nle(t, "basic")
    wait_until(ed, "document.getElementById('errToast').style.display==='none'", timeout=8, label="読み込みの通知が消える")
    click_sel(ed, "#vmMetroBtn")
    wait_until(ed, "document.getElementById('vmMetroBtn').classList.contains('on')", label="メトロノーム ON")
    hover_3d(ed)
    ed.key("q")
    wait_until(ed, f"{ST}.camMode==='edit'", label="カメラ固定モード")
    ed.js("""(()=>{ const P=AudioContext.prototype, B=BaseAudioContext.prototype, o=B.createOscillator; window.__osc=[];
      B.createOscillator=function(...a){ window.__osc.push(window._dbgApp.state().cur); return o.apply(this,a); }; return true; })()""")
    play_from_start(ed)
    ed.js("window.__osc.length=0;true")
    ed.click(*ruler(ed, 20))
    playing_from(ed, 20, "カメラ固定モードのクリック", upto=1.5)
    near = ed.js("window.__osc.filter(b=>b>=20&&b<20.4).length")
    t.ok(near <= 2, f"飛んだ直後にまとめて鳴らない（拍20 の頭の通過音とメトロノームまで）: {near}")
    c = ed.js(f"({{cur:{ST}.cur,vwB:window._dbgApp.cam().vwB}})")
    t.ok(c["vwB"] is not None and abs(c["cur"] - c["vwB"]) <= 20, f"3D の表示の基準はヘッドの近く: {c}")
    wait_until(ed, f"{ST}.cur>21.2", label="拍21 を越える")
    t.ok(ed.js("window.__osc.some(b=>b>=21)"), "その後のメトロノームは鳴る")
    t.no_errors()


def test_play_continues_structure_band(t):
    '''再生中に構成の帯をクリックすると、その区切りの頭から再生が続く（窓は押した瞬間に飛ばない）'''
    ed = open_nle(t, "basic")
    run_analysis(ed, choice="none")
    ed.key("ArrowLeft", ctrl=True)
    wait_until(ed, f"{ST}.cur===0&&!window._dbgApp.cam().anim", label="先頭へ")
    play_from_start(ed)
    ed.click(*band_point(ed, 10))
    playing_from(ed, 8, "構成の帯")
    t.no_errors()


# ---- つかみやすさ（スペクトログラム・カーソル・線） ----
def spec_pt(ed, beat, frac=0.6):
    """スペクトログラムの拍 beat の位置（ページ座標）。横は NLE と同じ"""
    r = ed.js("(r=>({t:r.top,h:r.height}))(document.getElementById('speccv').getBoundingClientRect())")
    return scr(ed, beat)["x"], r["t"] + r["h"] * frac


def tl(ed):
    return ed.js("window._dbgApp.tl()")


def zoom_in(ed, n=6, beat=0):
    """拍 beat を支点に拡大（既定の 32 拍 → 6 回で約 8.4 拍）"""
    for _ in range(n):
        ed.wheel(scr(ed, beat)["x"] + 0.5, lane_y(ed, "n", 0), -100, ctrl=True)


def test_spectrogram_moves_playhead(t):
    '''スペクトログラムの上の左クリック・ドラッグで再生位置が動く（スナップする・窓は動かない・履歴は積まない）。ホイール・中ドラッグは NLE の上と同じ
    （素＝再生位置・Ctrl＝拡大縮小・中ドラッグ＝表示の移動）。左の溝では何も起きない。解析の帯が出ている時（スペクトログラムが下へ詰まる）も同じ'''
    ed = open_nle(t, "basic")
    w0 = tl(ed)
    ed.click(*spec_pt(ed, 6.1))
    wait_until(ed, f"{ST}.cur===6", label="スペクトログラムのクリック")
    x, y = spec_pt(ed, 10)
    press(ed, x, y)
    x, y = spec_pt(ed, 13.4)
    drag_to(ed, x, y)
    t.eq(ed.js(f"{ST}.cur"), 13.5, "ドラッグ中も位置が付いてくる（1/2 拍のスナップ）")
    release(ed, x, y)
    ed.move(*spec_pt(ed, 20))
    ed._frame()
    t.eq(ed.js(f"{ST}.cur"), 13.5, "離した後は付いてこない")
    t.eq((tl(ed)["b0"], tl(ed)["span"]), (w0["b0"], w0["span"]), "窓は動かない")
    ed.wheel(*spec_pt(ed, 8), -100)
    t.eq(ed.js(f"{ST}.cur"), 14, "素のホイール＝13.5 拍から次の偶数の拍へ（32 拍の窓の 1 回＝2 拍）")
    x8 = spec_pt(ed, 8)
    ed.wheel(*x8, -100, ctrl=True)
    t.eq(round(tl(ed)["span"], 3), round(w0["span"] * 0.8, 3), "Ctrl+ホイール＝拡大")
    t.ok(abs(scr(ed, 8)["x"] - x8[0]) < 0.5, "マウスの下の拍がその場に留まる")
    ppb, b0 = scr(ed, 1)["x"] - scr(ed, 0)["x"], tl(ed)["b0"]
    ed.drag(*x8, x8[0] - 80, x8[1], button="middle")
    t.ok(abs(tl(ed)["b0"] - b0 - 80 / ppb) < 0.02, f"中ドラッグ＝表示の移動: {b0} → {tl(ed)['b0']}")
    # 左の溝
    s = scr(ed)
    w1, gx = tl(ed), s["left"] + 100
    ed.click(gx, x8[1])
    ed.wheel(gx, x8[1], -100)
    t.eq((ed.js(f"{ST}.cur"), tl(ed)["span"], tl(ed)["b0"]), (14, w1["span"], w1["b0"]), "左の溝では何も起きない")
    t.eq((ed.js(f"{ST}.undo"), ed.js("window._dbgApp.nle().music.beat"), ed.js("window._dbgApp.dirty().same")), (0, 0, True),
         "履歴は積まない・Music は動かない・未保存にもならない")
    run_analysis(ed, choice="none")
    ed.click(*spec_pt(ed, 9))
    wait_until(ed, f"{ST}.cur===9", label="解析の帯が出ている時のクリック")
    ed.key(" ")
    wait_until(ed, f"{ST}.playing&&{ST}.cur>9.3", label="再生")
    ed.click(*spec_pt(ed, 13))
    playing_from(ed, 13, "再生中のスペクトログラムのクリック")
    t.no_errors()


# 次の描画で、縦の線（黄＝マウスの拍・赤＝再生ヘッド）を描いたキャンバスと x（デバイスの画素）を集める
_VLINES_JS = """new Promise(res=>{ const P=CanvasRenderingContext2D.prototype, of=P.fillRect, L={y:{},r:{}};
  P.fillRect=function(x,y,w,h){ if(y===0&&h===this.canvas.height&&w<6){ const c=String(this.fillStyle);
      if(c.startsWith('rgba(255, 216, 45')) L.y[this.canvas.id]=x+w/2; else if(c==='#ff3344') L.r[this.canvas.id]=x+w/2; }
    return of.call(this,x,y,w,h); };
  requestAnimationFrame(()=>requestAnimationFrame(()=>{ P.fillRect=of; res(L); })); })"""


def test_seek_cursor_and_line(t):
    '''数字の目盛り・スペクトログラムの上だけ、カーソルが左右の形になり、押すと行く拍に黄色の線が出る（配置モードでも。NLE・Music・スペクトログラムを貫く）。
    テンポの帯・マーカーの帯・レーンの上・左の溝では出ない。赤い再生ヘッドの線はスペクトログラムにも出る'''
    ed = open_nle(t, "basic")
    dpr = ed.js("devicePixelRatio")
    cur_of = lambda cid: ed.js(f"document.getElementById('{cid}').style.cursor")
    s = scr(ed, 9)
    left = s["left"]
    for name, (x, y), cid in (("数字の目盛り", ruler(ed, 9), "ndcv"), ("スペクトログラム", spec_pt(ed, 9), "speccv")):
        ed.move(x + 2, y)
        ln = ed.js(_VLINES_JS)
        t.eq((tl(ed)["seekHover"], cur_of(cid)), (9, "col-resize"), f"{name}: スナップした拍・カーソルの形")
        want, head = (x - left) * dpr, (scr(ed, 0)["x"] - left) * dpr
        t.ok(all(abs(ln["y"].get(c, -99) - want) <= 1.5 for c in ("ndcv", "ovcv", "speccv")), f"{name}: 黄色の線が 3 つの面の同じ所に出る: {ln['y']} / {want:.1f}")
        t.ok(all(abs(ln["r"].get(c, -99) - head) <= 1.5 for c in ("ndcv", "ovcv", "speccv")), f"{name}: 再生ヘッドの線: {ln['r']} / {head:.1f}")
    mk, tp = (s["marker"] + s["lanes"]) / 2, (s["tempo"] + s["marker"]) / 2
    spec_y = spec_pt(ed, 0)[1]
    for name, x, y in (("テンポの帯", s["x"], tp), ("マーカーの帯", s["x"], mk), ("レーン", s["x"], lane_y(ed, "n", 1)),
                       ("左の溝（目盛り）", left + 60, s["ruler"] + 8), ("左の溝（スペクトログラム）", left + 115, spec_y)):
        ed.move(*ruler(ed, 9))
        ed.move(x, y)
        ed._frame()
        cid = "speccv" if "スペクトログラム" in name else "ndcv"
        t.ok(tl(ed)["seekHover"] is None and cur_of(cid) != "col-resize", f"{name}: 線もカーソルの形も出ない（{tl(ed)['seekHover']}・{cur_of(cid)!r}）")
    # 分割モード（R）の間も、目盛りの上は「つかめる」形
    nle_mouse(ed)
    ed.key("r")
    wait_until(ed, "window._dbgApp.nle().razor", label="分割モード")
    ed._frame()
    t.eq(cur_of("ndcv"), "crosshair", "レーンの上は分割の形")
    ed.move(*ruler(ed, 9))
    ed._frame()
    t.eq(cur_of("ndcv"), "col-resize", "目盛りの上")
    hover_3d(ed)
    wait_until(ed, "window._dbgApp.tl().seekHover===null", label="NLE の外では消える")
    t.no_errors()


def test_key_targets_unchanged_on_ruler(t):
    '''目盛りの上にマウスがある時のキーは前のまま: Ctrl+E のマーカーは（マウスの拍ではなく）再生位置に付く・C は分割しない'''
    ed = open_nle(t, "basic")
    ed.click(*ruler(ed, 3))
    ed.move(*ruler(ed, 9))
    ed.key("e", ctrl=True)
    wait_until(ed, "window._dbgApp.nle().markers.length===1", label="マーカー")
    t.eq(ed.js("window._dbgApp.nle().markers[0].beat"), 3, "再生位置に付く")
    n = ed.js("window._dbgApp.nle().clips.length")
    ed.key("c")
    ed.wait(0.2)
    t.eq(ed.js("window._dbgApp.nle().clips.length"), n, "C は分割しない")
    t.no_errors()


# ---- 端で窓を送る ----
def _edge_x(ed, side, inset):
    """窓の端から内側へ inset px（負＝外側）の x"""
    s = scr(ed)
    return s["left"] + s["w"] - inset if side == "r" else s["left"] + s["gut"] + inset


def test_drag_to_edge_scrolls(t):
    '''拡大して、目盛りを窓の右の端までドラッグすると窓が右へ送られ、再生位置は窓の中に見えたまま付いてくる。離した後も窓は元へ戻らない（ホイールを回しても）。
    左の端では左へ送られ、先頭で止まる。右は曲の終わり＋4拍で止まる'''
    ed = open_nle(t, "basic")
    zoom_in(ed)
    span = tl(ed)["span"]
    y = ruler(ed, 0)[1]
    press(ed, scr(ed, 4)["x"], y)
    drag_to(ed, _edge_x(ed, "r", 60), y)
    ed.wait(0.4)
    t.ok(tl(ed)["b0"] < 0.05, "端から離れていれば窓は動かない")
    drag_to(ed, _edge_x(ed, "r", 8), y)
    wait_until(ed, f"window._dbgApp.tl().b0>{span * 0.6}", timeout=8, label="右へ送られる")
    w = ed.js(f"({{w:window._dbgApp.tl(),c:{ST}.cur}})")
    t.ok(w["w"]["b0"] + span * 0.85 < w["c"] <= w["w"]["b0"] + span + 1e-6, f"再生位置は窓の右端の中に見えている: {w}")
    drag_to(ed, _edge_x(ed, "r", 60), y)   # 端から戻す＝止まる
    b1 = tl(ed)["b0"]
    ed.wait(0.4)
    t.eq(tl(ed)["b0"], b1, "端から離すと送るのが止まる")
    release(ed, _edge_x(ed, "r", 60), y)
    ed.wait(0.4)
    c = ed.js(f"{ST}.cur")
    t.eq(tl(ed)["b0"], b1, "離した後も窓は元へ戻らない")
    ed.wheel(_edge_x(ed, "r", 60), y, 100, shift=True)
    wait_until(ed, f"{ST}.cur==={c - 0.5}", label="Shift+ホイールで 1 コマ戻る")
    t.ok(tl(ed)["b0"] >= b1 - 1e-6, f"その後のホイールでも元の所へは戻らない: {b1} → {tl(ed)['b0']}")
    # 曲の終わり＋4拍で止まる（外まで引っ張るほど速い）
    press(ed, _edge_x(ed, "r", 100), y)
    drag_to(ed, _edge_x(ed, "r", -60), y)
    wait_until(ed, f"window._dbgApp.tl().b0+{span}>=36-1e-3", timeout=12, label="曲の終わり＋4拍まで")
    ed.wait(0.3)
    t.ok(abs(tl(ed)["b0"] + span - 36) < 1e-3, f"それより先へは送らない: {tl(ed)}")
    t.ok(ed.js(f"{ST}.cur") <= 36, f"再生位置は窓の中: {ed.js(f'{ST}.cur')}")
    # そのまま左の端へ＝先頭まで戻る
    drag_to(ed, _edge_x(ed, "l", -60), y)
    wait_until(ed, "window._dbgApp.tl().b0===0", timeout=15, label="先頭まで")
    t.eq(ed.js(f"{ST}.cur"), 0, "再生位置も先頭")
    release(ed, _edge_x(ed, "l", -60), y)
    ed.wait(0.2)
    t.eq((tl(ed)["b0"], ed.js(f"{ST}.undo")), (0, 0), "先頭のまま・履歴は積まない")
    t.no_errors()


def test_click_near_edge_keeps_window(t):
    '''クリックでは窓を動かさない: 端の近く（10px）を押して少し待ってから離しても・手ぶれで 2px 動いても窓は動かない。
    端の中をつかんで内側へ動かす時も、窓は逆へ動かない'''
    ed = open_nle(t, "basic")
    zoom_in(ed)
    x, y = scr(ed, 4)["x"], lane_y(ed, "n", 0)
    ed.drag(x, y, x - 200, y, button="middle")   # 左にも送れるように窓を右へ
    b0 = tl(ed)["b0"]
    t.ok(b0 > 1, f"（前提）左右どちらへも送れる窓: {b0}")
    ry = ruler(ed, 0)[1]
    for side, out in (("r", 1), ("l", -1)):
        for dx in (0, 2):
            x = _edge_x(ed, side, 10)
            press(ed, x, ry)
            drag_to(ed, x + dx * out, ry)
            ed.wait(0.5)
            release(ed, x + dx * out, ry)
            t.eq(tl(ed)["b0"], b0, f"{side}: {dx}px の手ぶれでは送らない")
        x = _edge_x(ed, side, 6)
        press(ed, x, ry)
        drag_to(ed, x - 10 * out, ry)   # まだ端の中
        ed.wait(0.4)
        t.eq(tl(ed)["b0"], b0, f"{side}: 端の中から内側へ動かす間は送らない")
        release(ed, x - 10 * out, ry)
    t.no_errors()


def test_edge_scroll_while_playing_and_spectrogram(t):
    '''再生中に、スペクトログラムをつかんで右の端まで動かして離す: 離した拍（窓の右端）から再生が続き、窓は押した時の所へ戻らず、ヘッドを中央へ寄せていく。
    カメラ固定モード（Q）でも同じ。つかんだまま Ctrl+ホイールで拡大しても、つかんだ所からずれない'''
    ed = open_nle(t, "basic")
    hover_3d(ed)
    ed.key("q")
    wait_until(ed, f"{ST}.camMode==='edit'", label="カメラ固定モード")
    zoom_in(ed)
    span = tl(ed)["span"]
    play_from_start(ed)
    x, y = spec_pt(ed, 4)
    press(ed, x, y)
    drag_to(ed, _edge_x(ed, "r", 6), y)
    wait_until(ed, f"window._dbgApp.tl().b0>{span * 0.5}", timeout=8, label="窓が送られる")
    t.eq(ed.js(f"{ST}.playing"), False, "つかんでいる間は止まっている")
    release(ed, _edge_x(ed, "r", 6), y)
    r = ed.js(f"({{c:{ST}.cur,b0:window._dbgApp.tl().b0}})")
    playing_from(ed, r["c"] - 0.5, "離した所から")
    t.ok(tl(ed)["b0"] >= r["b0"] - 1e-6, "窓は戻らない")
    ed.wait(0.9)
    f = ed.js(f"({ST}.cur-window._dbgApp.tl().b0)/window._dbgApp.tl().span")
    t.ok(0.45 < f < 0.56, f"ヘッドは窓の中央へ: {f:.2f}")
    nle_mouse(ed)
    ed.key(" ")
    wait_until(ed, f"!{ST}.playing", label="止める")
    # つかんだまま拡大
    c = round(tl(ed)["b0"] + span * 0.5)
    x, y = ruler(ed, c)
    press(ed, x, y)
    ed.call("Input.dispatchMouseEvent", type="mouseWheel", x=x, y=y, deltaX=0, deltaY=-100, modifiers=2, buttons=1, button="left")
    ed._frame()
    t.ok(tl(ed)["span"] < span and abs(scr(ed, c)["x"] - x) < 1, f"つかんだ拍がマウスの下のまま拡大する: {tl(ed)}")
    drag_to(ed, scr(ed, c + 1)["x"], y)
    t.eq(ed.js(f"{ST}.cur"), c + 1, "その後の動きも合っている")
    release(ed, scr(ed, c + 1)["x"], y)
    t.no_errors()


def test_edge_scroll_zoomed_out(t):
    '''全体が見えるまで縮小した時は、端までドラッグしても窓は動かない（送る先が無い）。再生位置は窓の右端までで止まり、見えなくならない'''
    ed = open_nle(t, "basic")
    for _ in range(4):
        ed.wheel(scr(ed, 0)["x"] + 1, lane_y(ed, "n", 0), 100, ctrl=True)
    t.eq(tl(ed)["span"], 36, "全体（曲の終わり 32 拍＋4拍）")
    y = ruler(ed, 0)[1]
    press(ed, scr(ed, 10)["x"], y)
    drag_to(ed, _edge_x(ed, "r", -80), y)
    ed.wait(0.5)
    t.eq((tl(ed)["b0"], ed.js(f"{ST}.cur")), (0, 36), "窓は動かず、位置は右端まで")
    drag_to(ed, _edge_x(ed, "l", -80), y)
    ed.wait(0.3)
    t.eq((tl(ed)["b0"], ed.js(f"{ST}.cur")), (0, 0), "左端まで")
    release(ed, _edge_x(ed, "l", -80), y)
    t.no_errors()
