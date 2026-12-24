"""分割「打点」（「打点で置く補助」の置く所・2026-12-13）と打点の試聴。docs/開発メモ/打点.md「分割『打点』」「印」「試聴」。

分割の選択肢の最後に「打点」: ホイール（3D・打点モード・拡大した NLE）・←→ が「使う打点」の次・前へ飛ぶ（NLE の上は、1 回の量が 1 拍以上になる広さなら拍の線へ・2026-12-21）。打点を使わない区間（パートが 1 つもオンでない）は数字の分割の目盛り。
Shift＋ホイール＝数字の分割で動く。置く拍は打点のまま（3 連符の q/12 も丸めない）・カメラ固定（マウスの拍）は一番近い使う打点（使わない区間は数字の目盛り）へ寄せる。
置いたら向きを反転も同じ置く拍で求める。T で「打点」⇔ 直前の数字の分割（ツールバーは「打点・1/4」）。NLE のルーラーの印・3D の床の線（「打点」の時だけ）と、すき間のひし形の印
（データがあればいつも。「打点」＝はっきりした黄・数字＝暗めの黄）・試聴（打点モードだけ・再生中に使う打点でクリックを AudioContext の時刻で予約・離れた／REPLAY とつないだら
鳴らさない）。

素材 basic: BPM 120・音源 16 秒。打点は onset_helpers.sample_onsets（合成）を開き直して入れ、寄せ直しは本物のテストのサーバー。
区間（PICK）: 0〜8 ドラム（キック・スネア 50%）＝拍の頭 0〜7 ／ 8〜16 その他 100%＝1/3 拍ずつ（3 連符）／ 16〜24 パート無し＝数字の分割 ／
24〜 ハイハット 100%＝1/4 拍ずつ＋3 連符 4 つ（24⅓・24⅔・25⅓・25⅔）。"""
import json
import sys
from pathlib import Path

_P = str(Path(__file__).resolve().parents[1] / "e2e_edit")   # 3D の画素を読む部品（edit_helpers）
if _P not in sys.path:
    sys.path.insert(0, _P)

from analysis_helpers import ana_go, ana_mock
from cm_helpers import kd, ku, op, press, set_mode
from e2e_helpers import canvas_center, cell, counts, go_clock, hover_3d, node_col_to, notes_at, place_at, slide_on, state, stop_clock, wait_until
from edit_helpers import click_obj, frames, pixel, pixel_near, render_3d, to_light_mode
from nle_helpers import open_nle, take_errors
from onset_helpers import btn, line_y, open_with_onsets, ons, oscr, sample_onsets, to_nle, to_onset, wait_fresh

AMT = {"vocal": 0.5, "drums": 0.5, "bass": 0.5, "other": 0.5}
PICK = {"v": 1, "regions": [
    {"beat": 0, "key": "A", "on": ["drums"], "amt": AMT, "drum": ["kick", "snare"]},
    {"beat": 8, "key": "B", "on": ["other"], "amt": {**AMT, "other": 1}, "drum": ["kick", "snare"]},
    {"beat": 16, "key": "C", "on": [], "amt": AMT, "drum": ["kick", "snare"]},
    {"beat": 24, "key": "D", "on": ["drums"], "amt": {**AMT, "drums": 1}, "drum": ["hihat"]}]}
R0 = [float(b) for b in range(8)]
R1 = [q / 12 for q in range(96, 192, 4)]                                         # 8, 8⅓, 8⅔, … 15⅔
R3 = sorted({q / 12 for q in range(288, 384, 3)} | {q / 12 for q in (292, 296, 304, 308)})
USED = R0 + R1 + R3
CUR = "window._dbgApp.state().cur"
LIT, DIM = "#ffd84a", "#94802f"   # 3D の印の色: 分割が「打点」・数字


def _os(ed):
    return ed.js("window._dbgApp.onsetSnap()")


def _load_wav(ed):
    """開き直す（applyProject）と音源は外れる＝素材の .wav を読み直す（cdp.Editor.load_fixture と同じ道）"""
    ed.js("""(async()=>{ const blob=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
      const file=new File([blob],'basic.wav',{type:'audio/wav'});
      await window._dbg.rt.loadSongFromItem({isMusic:true,name:'basic',songFh:{getFile:async()=>file},info:{_beatsPerMinute:120}},0); return 1; })()""")


def _open(t, data=True, pick=PICK):
    ed = open_nle(t, "basic")
    if data:
        ana_mock(ed)   # 寄せ直し（onsetSnap）は本物のサーバーへ
        open_with_onsets(ed, sample_onsets(), pick)
        _load_wav(ed)
        wait_fresh(ed)
    return ed


def _rows(ed):
    return ed.js("[...document.querySelectorAll('#snaps .dirRow')].map(e=>({t:e.textContent,on:e.classList.contains('on'),off:e.classList.contains('snapOff')}))")


def _pick(ed, label, ok=True):
    """ツールバーの分割の一覧から選ぶ（ok=False＝選べずに一覧が開いたまま）。「打点」の時のボタンの文字は「打点・（今の数字の分割）」"""
    want = label if label != "打点" else "打点・" + _os(ed)["label"].split("・")[-1]
    ed.js("document.getElementById('tbSnapBtn').click()")
    wait_until(ed, "getComputedStyle(document.getElementById('tbSnapPanel')).display==='block'", label="分割の一覧が開く")
    p = ed.js(f"""(()=>{{ const r=[...document.querySelectorAll('#snaps .dirRow')].find(e=>e.textContent==={json.dumps(label)});
      const b=r.getBoundingClientRect(); return {{x:b.left+b.width/2,y:b.top+b.height/2}}; }})()""")
    ed.click(p["x"], p["y"])
    if ok:
        wait_until(ed, f"document.getElementById('tbSnapLabel').textContent==={json.dumps(want)}", label=f"分割 {want}")
    else:
        ed.wait(0.15)
        ed.js("document.getElementById('tbSnapBtn').click()")


def _walk(ed, n, key="ArrowRight"):
    """←→ を n 回（1 回ごとに位置を読む）"""
    hover_3d(ed)
    out = []
    for _ in range(n):
        b0 = state(ed)["cur"]
        ed.key(key)
        wait_until(ed, f"{CUR}!=={b0!r}", timeout=5, label=f"{key} で動く（{b0} から）")
        out.append(state(ed)["cur"])
    return out


def _nle_xy(ed):
    s = ed.js("window._dbgApp.nleScreen(0)")
    return s["left"] + s["w"] * 0.5, s["lanes"] + 40


def _wheel(ed, x, y, dy, want, label, **mods):
    ed.move(x, y)
    ed.wheel(x, y, dy, **mods)
    wait_until(ed, f"{CUR}==={want!r}", timeout=5, label=label)


def test_onset_snap_choose(t):
    '''分割の一覧・, のパイの最後に「打点」。打点のデータが無い時は薄く・押しても選べない（知らせだけ）。データが入ると選べ、ツールバーの文字は「打点・1/2」・
    数字の分割（snap）は前のままで、一覧のその行に枠が付く。数字を選び直すと戻る'''
    ed = _open(t, data=False)
    ed.js("document.getElementById('tbSnapBtn').click()")
    rows = _rows(ed)
    ed.js("document.getElementById('tbSnapBtn').click()")
    t.eq([r["t"] for r in rows], ["1/1", "1/2", "1/3", "1/4", "1/6", "1/8", "1/16", "打点"], "一覧の並び（最後に打点）")
    t.eq(rows[-1]["off"], True, "データが無い時の「打点」は薄い")
    t.eq(ed.js("window._dbg.rt.snapPieDefs.map(d=>[d.label,d.angle])"),
         [[l, i * 45] for i, l in enumerate(["1/1", "1/2", "1/3", "1/4", "1/6", "1/8", "1/16", "打点"])], ", のパイも同じ並び（8 つ・45 度ずつ）")
    _pick(ed, "打点", ok=False)
    t.eq((_os(ed)["on"], _os(ed)["label"]), (False, "1/2"), "データが無いと選べない")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('打点のデータがありません')", label="知らせ")
    take_errors(ed, "打点のデータがありません")
    ana_mock(ed)
    open_with_onsets(ed, sample_onsets(), PICK)
    wait_fresh(ed)
    t.eq(ons(ed)["used"], USED, "使う打点（区間ごと・3 連符は q/12）")
    _pick(ed, "打点")
    o = _os(ed)
    t.eq((o["on"], o["snap"], o["active"], o["label"]), (True, 0.5, True, "打点・1/2"), "打点を選んだ（数字の分割は 1/2 のまま・ボタンに両方出す）")
    t.eq(o["base"], ["1/2"], "一覧の 1/2 の行に「裏で使う数字」の枠")
    ed.js("document.getElementById('tbSnapBtn').click()")
    rows = _rows(ed)
    ed.js("document.getElementById('tbSnapBtn').click()")
    t.eq([(r["on"], r["off"]) for r in rows][-1], (True, False), "一覧の「打点」が選ばれている")
    t.eq(sum(r["on"] for r in rows), 1, "選ばれているのは 1 つだけ")
    _pick(ed, "1/4")
    o = _os(ed)
    t.eq((o["on"], o["snap"], o["label"], o["base"]), (False, 0.25, "1/4", []), "数字を選ぶと打点は外れる（枠も）")
    t.no_errors()


def test_onset_snap_wheel_keys(t):
    '''←→・ホイール（3D・拡大した NLE）が使う打点の次・前へ（3 連符も q/12 のまま）。打点を使わない区間は数字の分割（1/2）の目盛り・境目は向きの先で一番近い物。
    NLE の上は、既定の窓（32 拍）では 2 拍ずつの拍の線に止まり、その後 3D の上で回すと次の打点へ飛ぶ。Shift＋ホイールは数字の分割で動く（打点の区間でも）'''
    ed = _open(t)
    _pick(ed, "打点")
    got = _walk(ed, 7 + 24 + 2)
    t.eq(got, R0[1:] + R1 + [16.0, 16.5], "→: 拍の頭 → 3 連符の区間 → 使わない区間の頭 16 → 1/2 ずつ")
    got = _walk(ed, 2, "ArrowLeft")
    t.eq(got, [16.0, R1[-1]], "←: 使わない区間 → 前の区間の最後の打点 15⅔")
    cx = canvas_center(ed)
    _wheel(ed, cx["x"], cx["y"], -100, 16.0, "3D のホイール（進む）＝境目の目盛り 16")
    _wheel(ed, cx["x"], cx["y"], 100, R1[-1], "3D のホイール（戻る）＝15⅔")
    x, y = _nle_xy(ed)
    _wheel(ed, x, y, 100, 14.0, "既定の窓の NLE のホイール（戻る）＝拍の線 14（打点へは飛ばない）")
    _wheel(ed, cx["x"], cx["y"], -100, R1[-5], "その後の 3D のホイール（進む）＝次の打点 14⅓")
    _wheel(ed, x, y, -100, 16.0, "NLE のホイール（進む）＝拍の線 16")
    _wheel(ed, cx["x"], cx["y"], 100, R1[-1], "3D のホイール（戻る）＝前の打点 15⅔")
    for _ in range(4):
        ed.wheel(x, y, -100, ctrl=True)   # 32 → 13.1 拍＝1 回の量が 1 拍より小さい
    _wheel(ed, x, y, 100, R1[-2], "拡大した NLE のホイール（戻る）＝15⅓")
    _wheel(ed, x, y, 100, 15.0, "NLE のホイール（戻る）＝15")
    _wheel(ed, x, y, -100, R1[-2], "NLE のホイール（進む）＝15⅓")
    _wheel(ed, x, y, 100, 15.0, "NLE の Shift＋ホイール（戻る）＝数字の分割 1/2 の前の目盛り 15", shift=True)
    _wheel(ed, x, y, 100, 14.5, "NLE の Shift＋ホイール（戻る）＝14.5（打点ではない所）", shift=True)
    _wheel(ed, cx["x"], cx["y"], -100, R1[-4], "3D のホイール（進む）＝次の打点 14⅔")
    _wheel(ed, cx["x"], cx["y"], 100, 14.5, "3D の Shift＋ホイール（戻る）＝前の目盛り 14.5（打点 14⅔ から隣の目盛り・飛ばさない）", shift=True)
    _wheel(ed, cx["x"], cx["y"], 100, R1[-5], "3D のホイール（戻る）＝前の打点 14⅓")
    # 24〜: ハイハットの 1/4 拍と 3 連符
    hover_3d(ed)
    for _ in range(40):
        if state(ed)["cur"] >= 24:
            break
        b0 = state(ed)["cur"]
        ed.key("ArrowRight")
        wait_until(ed, f"{CUR}!=={b0!r}", timeout=5, label="24 へ")
    t.eq(state(ed)["cur"], 24.0, "使わない区間の最後 23.5 → 次の区間の最初の打点 24")
    t.eq(_walk(ed, 6), R3[1:7], "1/4 拍と 3 連符（24¼・24⅓・24½・24⅔・24¾・25）")
    t.no_errors()


def test_onset_mode_wheel(t):
    '''打点モードの間のホイールは、窓の広さに関わらず 1 つずつ: 打点の欄・Music・スペクトログラムのどの上でも、分割が数字なら 1/2 拍・「打点」なら次の打点へ'''
    ed = _open(t)
    to_onset(ed)
    t.eq(ed.js("window._dbgApp.tl().span"), 32, "窓は 32 拍（NLE なら 1 回＝2 拍の広さ）")
    s, m = oscr(ed, 8), ed.js("window._dbgApp.musicScreen(8)")
    spots = [("打点の欄", s["x"], line_y(ed, "drums")), ("Music", m["x"], m["top"] + m["h"] * 0.6),
             ("スペクトログラム", s["x"], ed.js("(r=>r.top+r.height*0.6)(document.getElementById('speccv').getBoundingClientRect())"))]
    for i, (name, x, y) in enumerate(spots):
        _wheel(ed, x, y, -100, (i + 1) * 0.5, f"{name}: 分割 1/2 で 1 つ進む")
    _wheel(ed, *spots[0][1:], -100, 2.0, "打点の欄: 2 拍へ")
    _pick(ed, "打点")
    for i, (name, x, y) in enumerate(spots):
        _wheel(ed, x, y, -100, R0[3 + i], f"{name}: 次の打点へ")
    _wheel(ed, *spots[0][1:], 100, R0[4], "打点の欄: 前の打点へ")
    to_nle(ed)
    x, y = _nle_xy(ed)
    _wheel(ed, x, y, -100, 6.0, "NLE へ戻ると 2 拍ずつの拍の線")
    t.no_errors()


def test_onset_snap_place(t):
    '''置く拍は打点のまま（3 連符の 8⅓・8⅔ を 1/4 に丸めない）。置いたら向きを反転は同じ置く拍で次の向きを求める。Shift＋ホイールで数字の分割（1/4）へ
    動いた所（8.5）にも置ける。打点を使わない区間は数字の分割の目盛りに置く'''
    ed = _open(t)
    _pick(ed, "1/4")
    _pick(ed, "打点")
    hover_3d(ed)
    ed.key("g")
    wait_until(ed, "window._dbgApp.autoFlip().on===true", label="置いたら向きを反転をオン")
    _walk(ed, 9)
    t.eq(state(ed)["cur"], R1[1], "8⅓ へ")
    wait_until(ed, f"window._dbgApp.onsetSnap().placeBeat==={R1[1]!r}", timeout=5, label="置く拍＝打点のまま（丸めない）")
    wait_until(ed, "window._dbgApp.state().brush.d===0", label="オンにした時の向き＝赤の最後（拍 3 の↓）の逆（↑）")
    place_at(ed, 0, 0)
    t.eq(notes_at(ed, R1[1]), [{"x": 0, "y": 0, "c": 0, "d": 0}], "8⅓ に置いた（↑）")
    t.eq(ed.js("window._dbgApp.autoFlip()")["at"], R1[1], "置いたら向きを反転の位置も同じ置く拍")
    wait_until(ed, "window._dbgApp.state().brush.d===1", label="置いたら次の向きは逆（↓）")
    _walk(ed, 1)
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")   # 置く位置が動いた時の求め直しは描画のたび
    t.eq(state(ed)["brush"]["d"], 1, "8⅔ で求め直しても 8⅓（↑）の逆＝↓")
    place_at(ed, 1, 0)
    t.eq(notes_at(ed, R1[2]), [{"x": 1, "y": 0, "c": 0, "d": 1}], "8⅔ に反転した向きで置いた")
    beats = sorted(n["beat"] for n in ed.js("window._dbgApp.notes().notes"))
    t.ok(R1[1] in beats and R1[2] in beats, f"拍は q/12 と最後の桁まで同じ: {beats}")
    cx = canvas_center(ed)
    _wheel(ed, cx["x"], cx["y"], 100, 8.5, "Shift＋ホイール（戻る）＝数字の分割 1/4 で 8.5", shift=True)
    wait_until(ed, "window._dbgApp.onsetSnap().placeBeat===8.5", timeout=5, label="数字の目盛りの上はそのまま")
    place_at(ed, 2, 0)
    t.eq([n["x"] for n in notes_at(ed, 8.5)], [2], "8.5 に置いた（打点の区間でも数字の目盛りに置ける）")
    _wheel(ed, cx["x"], cx["y"], -100, R1[2], "ホイール（進む）＝次の打点 8⅔")
    hover_3d(ed)
    for _ in range(40):
        if state(ed)["cur"] >= 16:
            break
        b0 = state(ed)["cur"]
        ed.key("ArrowRight")
        wait_until(ed, f"{CUR}!=={b0!r}", timeout=5, label="16 へ")
    _walk(ed, 1)
    t.eq(state(ed)["cur"], 16.25, "使わない区間は 1/4 ずつ")
    place_at(ed, 3, 0)
    t.eq([n["x"] for n in notes_at(ed, 16.25)], [3], "使わない区間は数字の目盛りに置く")
    t.no_errors()


# カメラ固定の俯瞰で見える拍（0〜10 くらい）に打点を使わない区間が入るように: 0〜4 ドラム（拍の頭）・4〜8 パート無し（1/2）・8〜 その他（3 連符）
PICK_CAM = {"v": 1, "regions": [PICK["regions"][0], {**PICK["regions"][2], "beat": 4}, PICK["regions"][1]]}


def test_onset_snap_edit_cam(t):
    '''カメラ固定（マウスの拍で置く）: 分割「打点」なら、マウスの拍に一番近い使う打点（使わない区間は数字の分割の目盛り）へ寄せる'''
    ed = _open(t, pick=PICK_CAM)
    _pick(ed, "打点")
    c = canvas_center(ed)
    ed.move(c["x"], c["y"] - 40)
    ed.key("q")
    wait_until(ed, "window._dbgApp.state().camMode==='edit'&&window._dbgApp.state().placeMode", label="カメラ固定モード（配置のまま）")
    ed.wait(0.2)

    cvr = ed.js("(r=>({l:r.left,r:r.right,t:r.top,b:r.bottom}))(document.getElementById('cv').getBoundingClientRect())")

    def floor(beat):
        p = ed.js(f"window._dbgApp.lightLaneScreen(0,{beat})")
        assert p["inView"] and cvr["l"] < p["x"] < cvr["r"] and cvr["t"] < p["y"] < cvr["b"], f"拍 {beat} の床が画面に無い: {p} {cvr}"
        return p

    # 並び: 前の置く拍の格子（縦のマス）の近くの床を指すと、マスの上＝拍を固定する所に当たる＝離れた拍を交互に指す
    for raw, want, label in ((8.4, R1[1], "8.4 → 一番近い打点 8⅓"), (5.2, 5.0, "5.2（使わない区間）→ 数字の目盛り 5"),
                             (2.3, 2.0, "2.3 → 打点 2"), (7.9, 8.0, "7.9 → 次の区間の打点 8（使わない区間の目盛り 7.5 より近い）"),
                             (5.4, 5.5, "5.4 → 数字の目盛り 5.5"), (8.6, R1[2], "8.6 → 打点 8⅔")):
        p = floor(raw)
        ed.move(p["x"], p["y"]); ed.wait(0.12)
        wait_until(ed, f"window._dbgApp.onsetSnap().lockBeat==={want!r}", timeout=5, label=label)
    p = cell(ed, 0, 1)
    assert p and p["onScreen"], p
    before = counts(ed)["notes"]
    ed.move(p["x"], p["y"]); ed.wait(0.15)
    ed.click(p["x"], p["y"])
    wait_until(ed, f"window._dbgApp.state().counts.notes==={before + 1}", label="置く")
    t.eq([(n["x"], n["y"]) for n in notes_at(ed, R1[2])], [(0, 1)], "カメラ固定でも 8⅔（q/12）に置く")
    t.no_errors()


def test_onset_marks(t):
    '''NLE のルーラーの印（窓の範囲の使う打点・分割が数字でも出す）と、3D の印（再生位置の ±16 拍・LIGHTING では出さない）。3D の印は分割が「打点」＝はっきりした黄と床の線・
    数字＝暗めの黄で床の線は無し。拍の白い線の端とスペクトログラムの帯のすき間の中に、打点ごとに 1 つ（拍ちょうども拍の間も同じ形・隣と重ならない）'''
    ed = _open(t)
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")
    o = _os(ed)
    w = ed.js("window._dbg.rt.tlWindow(window._dbgApp.state().cur)")
    want = [b for b in USED if w["b0"] - 0.05 <= b <= w["b0"] + w["span"] + 0.05]
    t.ok(len(want) > 4, f"窓に打点がある（{w}）")
    t.eq(o["nle"], want, "NLE の印＝窓の範囲の使う打点（1/3 拍の間も別の画素の列）")
    want = [b for b in USED if b <= 16]
    _look(t, ed, False, "分割が数字の時")
    _check_marks(t, ed, o["marks"], want, 0, "分割が数字・再生位置 0")
    _pick(ed, "打点")
    wait_until(ed, "window._dbgApp.onsetSnap().floor.length>0", label="床の線")
    o = _os(ed)
    _look(t, ed, True, "分割が「打点」の時")
    t.eq(o["floor"], want, "床の線＝再生位置（0）の ±16 拍の使う打点")
    _check_marks(t, ed, o["marks"], want, 0, "再生位置 0")
    # 再生位置を動かすと一緒に動く（3 連符の区間の中・減った分は残らない）
    _walk(ed, 9)
    frames(ed)
    cur = state(ed)["cur"]
    t.eq(cur, R1[1], "8⅓ へ")
    _check_marks(t, ed, _os(ed)["marks"], [b for b in USED if cur - 16 <= b <= cur + 16], cur, "再生位置 8⅓")
    ed.key("Tab")
    wait_until(ed, "window._dbgApp.state().lightMode", label="LIGHTING")
    frames(ed)
    o = _os(ed)
    t.eq((o["on"], o["floor"], o["marks"]["on"], o["marks"]["list"]), (True, [], False, []), "LIGHTING では出さない（分割は「打点」のまま）")
    ed.key("Tab")
    wait_until(ed, "!window._dbgApp.state().lightMode&&window._dbgApp.onsetSnap().marks.on", label="NOTES へ戻ると出る")
    _pick(ed, "1/2")
    frames(ed)
    _look(t, ed, False, "数字に戻す")
    _check_marks(t, ed, _os(ed)["marks"], [b for b in USED if cur - 16 <= b <= cur + 16], cur, "分割が数字・再生位置 8⅓")
    _walk(ed, 3)
    frames(ed)
    c2 = state(ed)["cur"]
    _check_marks(t, ed, _os(ed)["marks"], [b for b in USED if c2 - 16 <= b <= c2 + 16], c2, "数字のまま動かした所")
    ed.key("Tab")
    wait_until(ed, "window._dbgApp.state().lightMode", label="LIGHTING")
    frames(ed)
    o = _os(ed)
    t.eq((o["floor"], o["marks"]["on"], o["marks"]["list"]), ([], False, []), "分割が数字でも LIGHTING では出さない")
    t.no_errors()


def _look(t, ed, lit, name):
    """3D の印の見た目が、分割が「打点」（はっきりした黄＋床の線）か数字（暗めの黄・線なし）か"""
    o = _os(ed)
    t.eq((o["marks"]["on"], o["marks"]["lit"], o["marks"]["color"], bool(o["floor"])), (True, lit, LIT if lit else DIM, lit), f"{name}: 印の色・床の線")
    n = ed.js("(()=>{ let n=0; window._dbg.rt.scene.traverseVisible(o=>{ if(o.isMesh&&!o.isInstancedMesh&&o.renderOrder===-0.75) n++; }); return n; })()")
    t.eq(n, len(o["floor"]), f"{name}: 見えている床の線の数（実物）")


def test_onset_marks_stale_and_none(t):
    '''3D の印は、打点のデータが無い時・今の目盛りに寄せ直している間は、分割が数字でも「打点」でも出さない（NLE の印と同じ条件）。寄せ直したら新しい拍に出る'''
    ed = _open(t, data=False)
    frames(ed)
    o = _os(ed)
    t.eq((o["marks"]["on"], o["marks"]["list"], o["nle"], o["floor"]), (False, [], [], []), "データが無い")
    ana_mock(ed)
    open_with_onsets(ed, sample_onsets(), PICK)
    wait_fresh(ed)
    frames(ed)
    _look(t, ed, False, "データが入った")
    for lab, k in (("1/2", "up"), ("打点", "dn")):
        _pick(ed, lab)
        ana_mock(ed, onsetSnap={"waitFor": "snap", "then": {"pass": True}})   # 寄せ直しの答えを待たせる
        p = ed.still(f"document.querySelector('#bpmField .bfA[data-k={k}]')")
        ed.click(p["x"], p["y"])
        wait_until(ed, "window._dbgApp.onsets().fresh===false", label="BPM を変えた＝寄せ直し中")
        frames(ed)
        o = _os(ed)
        t.eq((o["marks"]["on"], o["marks"]["list"], o["nle"], o["floor"]), (False, [], [], []), f"分割 {lab}: 寄せ直している間は出さない")
        ana_go(ed, "snap")
        wait_fresh(ed)
        frames(ed)
        _look(t, ed, lab == "打点", f"分割 {lab}: 寄せ直した")
        used = [b for b in ons(ed)["usedBeats"] if b <= 16]
        got = [m["beat"] for m in _os(ed)["marks"]["list"]]
        t.ok(len(used) == len(got) > 8 and all(abs(a - b) < 1e-3 for a, b in zip(got, used)), f"分割 {lab}: 新しい目盛りの使う打点の拍")
    t.no_errors()


def test_onset_marks_slide(t):
    '''スクロールの滑りの間、暗い印・明るい印のどちらも、拍の白い線と一緒に動く（絵の基準の拍で置く）'''
    ed = _open(t)
    slide_on(ed)
    zpb = ed.js("window._dbg.rt.ZPB")
    for lab in ("1/2", "打点"):
        _pick(ed, lab)
        hover_3d(ed)
        stop_clock(ed)
        go_clock(ed, 400)
        c0 = state(ed)["cur"]
        ed.key("ArrowRight")
        s = go_clock(ed, 30)
        c1 = state(ed)["cur"]
        t.ok(c1 > c0 and s["left"] < -0.05, f"{lab}: 滑っている途中（{c0} → {c1}・ずれ {s['left']}）")
        m = _os(ed)["marks"]
        want = [b for b in USED if s["world"] - 16 <= b <= s["world"] + 16]
        t.ok(len(m["list"]) == len(want) and all(abs(sum(a["z"]) / 2 - (b - s["world"]) * zpb) < 1e-4 for a, b in zip(m["list"], want)), f"{lab}: 印は絵の拍の所")
        ln = next(x for x in ed.js("window._dbgApp.floorLines()")["beat"] if abs(x["beat"] - 4) < 1e-6)
        mk = next(a for a in m["list"] if abs(a["beat"] - 4) < 1e-3)
        t.ok(abs(sum(ln["z"]) - sum(mk["z"])) < 2e-4, f"{lab}: 拍 4 の印と白い線の真ん中がそろう")
        go_clock(ed, 400)
    t.no_errors()


def _check_marks(t, ed, m, want, cur, name):
    zpb, eps = ed.js("window._dbg.rt.ZPB"), 1e-4
    ls = m["list"]
    t.ok(m["on"], f"{name}: 印が見えている")
    t.ok(len(ls) == len(want) and all(abs(a["beat"] - b) < 1e-3 for a, b in zip(ls, want)), f"{name}: 印＝床の線と同じ打点（{[a['beat'] for a in ls]}）")
    g0, g1 = m["gap"]
    t.ok(0.2 < g1 - g0 < 0.3, f"{name}: すき間（帯の縁〜白い線の端）{m['gap']}")
    t.ok(all(g0 < a["x"][0] < a["x"][1] < g1 for a in ls), f"{name}: 全部すき間の中（白い線にも帯にも重ならない）{ls[0]['x']}")
    t.ok(any(b % 1 for b in want) and any(b % 1 == 0 for b in want), f"{name}: 拍ちょうどと拍の間の両方がある")
    w, d = ls[0]["x"][1] - ls[0]["x"][0], ls[0]["z"][1] - ls[0]["z"][0]
    t.ok(w > 0.7 * (g1 - g0) and 0.5 * zpb / 12 < d < zpb / 12, f"{name}: 大きさ（幅 {w:.3f}・奥行き {d:.3f}）はすき間いっぱい・一番細かい間隔（1/12 拍）より短い")
    t.ok(all(abs((a["x"][1] - a["x"][0]) - w) < eps and abs((a["z"][1] - a["z"][0]) - d) < eps for a in ls), f"{name}: 拍ちょうども拍の間も同じ大きさ")
    t.ok(all(abs(sum(a["z"]) / 2 - (b - cur) * zpb) < eps for a, b in zip(ls, want)), f"{name}: 真ん中＝打点の拍")
    line = ed.js("window._dbgApp.floorLines()")["beat"][0]
    t.ok(all(abs(a["y"] - line["y"][0]) < eps for a in ls), f"{name}: 拍の白い線と同じ高さ")


def test_onset_marks_pixels(t):
    '''画素でも: 3D の印が拍ちょうどの打点でも拍の間の打点でも同じ色（「打点」＝はっきりした黄・数字＝暗めの黄）で見え、白い線は白いまま・隣の印との間は床のまま。
    打点の床の線は「打点」の時だけ'''
    ed = _open(t)
    _pick(ed, "打点")
    render_3d(ed)
    zpb = ed.js("window._dbg.rt.ZPB")
    m = _os(ed)["marks"]
    x = sum(m["gap"]) / 2
    zc = 8.5 * zpb
    ed.js(f"(()=>{{const c=window._cam,k=window._ctl;c.position.set({x},7,{zc - 2});k.target.set({x},0,{zc});k.update();return 0;}})()")   # 拍 8〜9 を上から
    frames(ed, 3)

    def px(wx, beat):
        p = ed.js("""(p=>{ const m=(M,v)=>{const e=M.elements,[x,y,z,w]=v;return [0,1,2,3].map(i=>e[i]*x+e[i+4]*y+e[i+8]*z+e[i+12]*w)};
          const c=m(window._cam.projectionMatrix,m(window._cam.matrixWorldInverse,[...p,1])), r=document.getElementById('cv').getBoundingClientRect();
          return {x:r.left+(c[0]/c[3]+1)/2*r.width,y:r.top+(1-c[1]/c[3])/2*r.height,top:r.top+70,bot:r.bottom-60}; })""" + f"([{wx},0.015,{beat * zpb}])")
        assert p["top"] < p["y"] < p["bot"], f"拍 {beat} が画面（上のツールバーと下の再生のバーの間）に無い: {p}"
        return p["x"], p["y"]

    floor = {}
    for lab, col in (("打点", (0xff, 0xd8, 0x4a)), ("1/2", (0x94, 0x80, 0x2f))):
        _pick(ed, lab)
        frames(ed, 3)
        for b, name in ((8, "拍ちょうど（白い線のある拍）"), (R1[1], "拍の間 8⅓"), (R1[2], "拍の間 8⅔"), (9, "拍ちょうど 9")):
            ok, got = pixel_near(ed, *px(x, b), col, tol=30)
            t.ok(ok, f"{lab}・{name}: 印の色（{got}）")
        ok, got = pixel_near(ed, *px(x, 8 + 1 / 6), (0x18, 0x18, 0x1c), tol=40)
        t.ok(ok, f"{lab}: 印と印の間は床のまま（{got}）")
        ok, got = pixel_near(ed, *px(m["gap"][1] + 0.3, 8), (0xb0, 0xb0, 0xa0), tol=60)
        t.ok(ok and got[0] - got[2] < 60, f"{lab}: 拍の白い線は白いまま（{got}）")
        floor[lab] = pixel(ed, *px(m["gap"][1] + 0.3, R1[1]))   # 8⅓ の床（分割の細線 8.5 とは別の所）
    a, b = floor["打点"], floor["1/2"]
    t.ok(a[0] - a[2] > 25 and a[0] - b[0] > 25, f"「打点」の時は床に黄の線（{a}）")
    t.ok(max(b) - min(b) < 12 and max(b) < 60, f"数字の時は床の線が無い（{b}）")
    t.no_errors()


def _t_key(ed, on, num, name, key="T"):
    """T を押して、分割が on（「打点」か）・裏の数字 num になるまで待つ"""
    press(ed, key)
    lab = ("打点・" if on else "") + num
    wait_until(ed, f"(o=>o.on==={json.dumps(on)}&&o.label==={json.dumps(lab)})(window._dbgApp.onsetSnap())", timeout=5, label=f"{name}: {lab}")


def test_snap_toggle(t):
    '''T: 「打点」⇔ 直前に使っていた数字の分割（1/2・1/4・1/3＝値も最後の桁まで同じ）。押しっぱなし・パイを開いている間は動かない。3D の印の見た目も一緒に変わり、道具の列は左右に動かない'''
    ed = _open(t)
    hover_3d(ed)
    t.eq((_os(ed)["on"], _os(ed)["label"]), (False, "1/2"), "起動の時は 1/2")
    for num, v in (("1/2", 0.5), ("1/4", 0.25), ("1/3", 1 / 3)):
        if num != "1/2":
            _pick(ed, num)
            hover_3d(ed)
        _t_key(ed, True, num, f"{num} から")
        frames(ed)
        t.eq((_os(ed)["snap"], _os(ed)["base"], _os(ed)["active"]), (v, [num], True), f"{num}: 数字の分割はそのまま・一覧のその行に枠")
        _look(t, ed, True, f"{num} → 打点")
        x0 = ed.js("document.getElementById('maintb').getBoundingClientRect().left")
        _t_key(ed, False, num, f"{num} へ戻す")
        frames(ed)
        t.eq((_os(ed)["snap"], _os(ed)["base"]), (v, []), f"{num}: 同じ値へ戻る")
        _look(t, ed, False, f"打点 → {num}")
        t.eq(ed.js("document.getElementById('maintb').getBoundingClientRect().left"), x0, "ツールバーの場所は変わらない")
    kd(ed, "T")
    for _ in range(3):
        kd(ed, "T", repeat=True)
    ku(ed, "T")
    frames(ed)
    t.eq(_os(ed)["on"], True, "押しっぱなしでは 1 回だけ")
    kd(ed, ",")
    wait_until(ed, "document.getElementById('pie').style.display==='block'", label="分割のパイ")
    press(ed, "T")
    t.eq(_os(ed)["on"], True, "パイを開いている間の T は何もしない")
    ku(ed, ",")
    wait_until(ed, "document.getElementById('pie').style.display!=='block'", label="パイを閉じる")
    t.eq(_os(ed)["on"], True, "動かさずに離したパイでは変わらない")
    # Shift・Ctrl・Alt を付けた T では動かない
    for k in ("Shift + T", "Alt + T"):
        press(ed, k)
    t.eq(_os(ed)["on"], True, "修飾キー付きの T は別")
    # ホイールは今までどおり: 「打点」なら使う打点へ・数字なら目盛りへ
    _walk(ed, 9)
    t.eq(state(ed)["cur"], R1[1], "「打点」で 8⅓ へ")
    _t_key(ed, False, "1/3", "8⅓ で数字へ")
    t.eq(state(ed)["cur"], R1[1], "切り替えても再生位置は動かない")
    t.no_errors()


def test_snap_toggle_everywhere(t):
    '''T はどこにマウスがあっても効く（NOTES・LIGHTING の 3D・NLE・打点モード・INFO・MEDIA）。文字を打つ所（INFO の曲名・MEDIA の検索）では文字が入るだけ'''
    ed = _open(t)
    on = False

    def flip(name):
        nonlocal on
        on = not on
        _t_key(ed, on, "1/2", name)
    hover_3d(ed)
    flip("NOTES の 3D")
    to_light_mode(ed)
    hover_3d(ed)
    flip("LIGHTING の 3D")
    flip("LIGHTING の 3D でもう一度")
    ed.move(*_nle_xy(ed))
    flip("NLE（LIGHTING の時）")
    hover_3d(ed)
    ed.key("Tab")
    wait_until(ed, "!window._dbgApp.state().lightMode", label="NOTES へ")
    ed.move(*_nle_xy(ed))
    flip("NLE")
    to_onset(ed)
    ed.move(oscr(ed, 4)["x"], line_y(ed, "drums"))
    flip("打点モード")
    node_col_to(ed, "info")
    r = ed.js("(r=>({x:r.left+r.width/2,y:r.bottom-30}))(document.getElementById('nodecol').getBoundingClientRect())")
    ed.move(r["x"], r["y"])
    flip("INFO")
    ed.move(200, 300)
    flip("MEDIA")
    for sel, name in (("#infoPanel input[type=text], #nodecol input[type=text], #nodecol input:not([type])", "INFO の入力欄"), ("#libSearch", "MEDIA の検索")):
        v0 = ed.js(f"(()=>{{ const e=[...document.querySelectorAll({json.dumps(sel)})].find(e=>e.checkVisibility()); if(!e) return null; e.focus(); window.__in=e; return e.value; }})()")
        t.ok(v0 is not None and ed.js("document.activeElement===window.__in"), f"{name}がある")
        ed.key("t")
        frames(ed)
        t.eq((_os(ed)["on"], ed.js("window.__in.value").count("t")), (on, v0.count("t") + 1), f"{name}では文字が入るだけ")
        ed.js("window.__in.blur(); true")
    t.no_errors()


def test_snap_toggle_no_data(t):
    '''打点のデータが無い時の T: 知らせを出して、数字の分割のまま（データを消した後の「打点」からは数字へ戻れる）'''
    ed = _open(t, data=False)
    _pick(ed, "1/4")
    hover_3d(ed)
    press(ed, "T")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('打点のデータがありません')", label="知らせ")
    t.eq((_os(ed)["on"], _os(ed)["snap"], _os(ed)["label"]), (False, 0.25, "1/4"), "変わらない")
    take_errors(ed, "打点のデータがありません")
    t.no_errors()


def _keymap(ed, km):
    """ショートカットの割り当てを入れる（環境設定のショートカット編集で変えた時と同じ道: 行の［変更］→ キー）"""
    ed.js("document.querySelector('#settingsBox .setTab[data-tab=keys]').click(); true")
    for act, combo in km.items():
        ed.js(f"document.querySelector('#keyEditBody kbd[data-act={act}]').parentElement.querySelector('button').click(); true")
        press(ed, combo)
        wait_until(ed, f"document.querySelector('#keyEditBody kbd[data-act={act}]').textContent==={json.dumps(combo)}", label=f"{act}＝{combo}")


def test_snap_toggle_rebind(t):
    '''T はショートカット編集で変えられ、早見表・ツールバーの説明も今のキーになる。T をほかの操作（削除）に割り当てた利用者では、そちらが効いて切り替えはキー無し（「—」・重なりの警告も無い）'''
    ed = _open(t)
    tip = lambda: ed.js("document.getElementById('tbSnapBtn').title")
    row = lambda: ed.js("[...document.querySelectorAll('#commonKeys .mkrow')].map(r=>r.textContent).find(s=>s.includes('⇔'))")
    t.eq((tip(), row()), ("スナップ（, を押し続ける=パイメニュー・T=打点 ⇔ 数字）", "スナップパイ / 打点 ⇔ 数字, ／ T"), "初めの割り当て")
    _keymap(ed, {"snapToggle": "Shift + Y"})
    hover_3d(ed)
    press(ed, "T")
    frames(ed)
    t.eq(_os(ed)["on"], False, "変えた後の T は何もしない")
    _t_key(ed, True, "1/2", "Shift+Y", key="Shift + Y")
    t.eq((tip(), row()), ("スナップ（, を押し続ける=パイメニュー・Shift+Y=打点 ⇔ 数字）", "スナップパイ / 打点 ⇔ 数字, ／ Shift + Y"), "説明と早見表も")
    ed.js("document.getElementById('keysResetAll').click(); true")
    _keymap(ed, {"del": "T"})
    t.eq((op(ed)["binds"]["snapToggle"], op(ed)["binds"]["del"], op(ed)["conflicts"]), ([], ["T"], []), "T を削除に使っている人では、切り替えはキー無し")
    t.eq(row(), "スナップパイ / 打点 ⇔ 数字, ／ —", "早見表は「—」")
    n = counts(ed)["notes"]
    click_obj(ed, beat=1)
    press(ed, "T")
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n - 1}", label="T＝削除")
    t.eq(_os(ed)["on"], True, "分割は変わらない")
    _keymap(ed, {"snapToggle": "Y"})
    hover_3d(ed)
    _t_key(ed, False, "1/2", "別のキー Y を選べる", key="Y")
    t.no_errors()


def test_snap_toggle_cm(t):
    '''ChroMapper モードでも T。分割 A/B に覚えた値は変わらず、X の入れ替え・一覧に無い分割（1/12）からの行き来もそのまま'''
    ed = _open(t)
    set_mode(ed, "cm")
    hover_3d(ed)
    sv = lambda: json.loads(ed.js("localStorage.getItem('bsnm_snapCm')"))
    press(ed, "X")
    wait_until(ed, "window._dbgApp.op().snap===4", label="B＝1/4")
    ab = {"a": 1, "b": 4, "i": 1}
    t.eq((op(ed)["cmSnap"], sv()), (ab, ab), "A＝1/1・B＝1/4")
    _t_key(ed, True, "1/4", "B から")
    t.eq((op(ed)["cmSnap"], sv(), op(ed)["snap"]), (ab, ab, 4), "「打点」にしても A/B はそのまま")
    _t_key(ed, False, "1/4", "戻す")
    t.eq((op(ed)["cmSnap"], sv(), op(ed)["snap"]), (ab, ab, 4), "戻しても A/B はそのまま")
    _t_key(ed, True, "1/4", "もう一度")
    press(ed, "X")
    wait_until(ed, "window._dbgApp.op().snap===1", label="X＝A へ（「打点」は外れる）")
    t.eq((_os(ed)["on"], op(ed)["cmSnap"]), (False, {**ab, "i": 0}), "X は前と同じ＝入れ替えるだけ")
    _t_key(ed, True, "1/1", "A から")
    _t_key(ed, False, "1/1", "A へ戻す")
    ed.js("window._dbg.rt.setSnap(1/12); true")
    _t_key(ed, True, "1/12", "一覧に無い 1/12 から")
    t.eq(_os(ed)["base"], [], "一覧に行が無い分割は枠も無い")
    _t_key(ed, False, "1/12", "1/12 へ戻す")
    t.eq((op(ed)["snap"], op(ed)["cmSnap"]), (12, {"a": 12, "b": 4, "i": 0}), "A＝1/12")
    row = ed.js("[...document.querySelectorAll('#commonKeys .mkrow')].map(r=>r.textContent).find(s=>s.includes('⇔'))")
    t.eq(row, "分割の入れ替え / パイ / 打点 ⇔ 数字X ／ 長押し ／ T", "早見表")
    to_light_mode(ed)
    hover_3d(ed)
    _t_key(ed, True, "1/12", "LIGHTING の 3D でも")
    set_mode(ed, "nlm")
    t.eq(_os(ed)["on"], False, "モードを切り替えると数字の分割（前からの動き）")
    t.no_errors()


def test_onset_wheel_cm_shift(t):
    '''ChroMapper モードの 3D でも Shift＋ホイール（物の無い所）＝数字の分割で動く（打点へ飛ばない）。素のホイールは使う打点へ。LIGHTING でも同じ'''
    ed = _open(t)
    set_mode(ed, "cm")
    hover_3d(ed)
    ed.js("window._dbg.rt.setSnap(1/2); window._dbg.rt.setSnap('onset'); true")
    wait_until(ed, "window._dbgApp.onsetSnap().on", label="分割「打点」")
    for light in (False, True):
        if light:
            to_light_mode(ed)
        hover_3d(ed)
        p = canvas_center(ed)
        w = "LIGHTING" if light else "NOTES"
        ed.js("window._dbg.rt.seekEase(8,0); true")
        wait_until(ed, f"{CUR}===8", label=f"{w}: 拍 8 へ")
        _wheel(ed, p["x"], p["y"], -100, R1[1], f"{w}: 素のホイール（進む）＝次の打点 8⅓")
        _wheel(ed, p["x"], p["y"], -100, 8.5, f"{w}: Shift＋ホイール（進む）＝数字の分割 1/2 の次の目盛り 8.5", shift=True)
        _wheel(ed, p["x"], p["y"], -100, 9, f"{w}: もう一度＝9（打点 8⅔ を飛ばす）", shift=True)
        _wheel(ed, p["x"], p["y"], 100, R1[2], f"{w}: 素のホイール（戻る）＝打点 8⅔")
    t.no_errors()


def test_snap_label_lang(t):
    '''ツールバーの文字は「打点・1/4」・英語は「Onsets · 1/4」（言語を切り替えても付いてくる・一覧の枠の行の説明も）。1/16 でも文字サイズ 150% でも、ボタンからはみ出さず 1 段のまま'''
    ed = _open(t)
    _pick(ed, "1/4")
    _pick(ed, "打点")
    st = """(()=>{ const b=document.getElementById('tbSnapBtn'), l=document.getElementById('tbSnapLabel'), L=l.getBoundingClientRect(), B=b.getBoundingClientRect(), c=b.querySelector('.snapCaret').getBoundingClientRect();
      const g=[...document.querySelectorAll('#maintb>.tbg')].filter(e=>e.checkVisibility()).map(e=>e.getBoundingClientRect());
      return {txt:l.textContent,over:Math.max(b.scrollWidth-b.clientWidth,l.scrollWidth-l.clientWidth),inside:L.left>=B.left-0.5&&c.right<=B.right+0.5&&L.right<=c.left+0.5,
        rows:new Set(g.map(r=>Math.round(r.top))).size,gap:Math.min(...g.slice(1).map((r,i)=>r.left-g[i].right)),
        tip:(document.querySelector('#snaps .snapBase')||{}).title}; })()"""
    for lang, mid, tip in (("ja", "打点・", "Shift＋ホイール"), ("en", "Onsets · ", "Shift+wheel")):
        ed.js(f"(()=>{{const s=document.getElementById('langSel'); s.value='{lang}'; s.onchange(); return 1}})()")
        wait_until(ed, f"document.getElementById('tbSnapLabel').textContent==={json.dumps(mid + '1/4')}", label=f"{lang}: {mid}1/4")
        t.ok(tip in ed.js(st)["tip"], f"{lang}: 枠の行の説明（{ed.js(st)['tip']}）")
        for z in (1, 1.5):
            ed.js(f"document.getElementById('maintb').style.zoom={z}; true")   # UI文字サイズ（applyUiScale と同じ＝次の起動で効く値を今当てる）
            ed.js("window._dbg.rt.setSnap(1/16); window._dbg.rt.setSnap('onset'); true")
            frames(ed)
            a = ed.js(st)
            t.eq((a["txt"], a["over"], a["inside"], a["rows"]), (mid + "1/16", 0, True, 1), f"{lang}・{z} 倍: はみ出さず 1 段")
            t.ok(a["gap"] > 0, f"{lang}・{z} 倍: 隣の箱と重ならない（{a['gap']}）")
        ed.js("window._dbg.rt.setSnap(0.25); window._dbg.rt.setSnap('onset'); true")
    t.no_errors()


def _play(ed, sec):
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===true", label="再生")
    ed.wait(sec)


def _stop(ed):
    if state(ed)["playing"]:
        hover_3d(ed)
        ed.key(" ")
        wait_until(ed, "window._dbgApp.state().playing===false", label="止める")


def test_onset_click_schedule(t):
    '''試聴: 打点モードの溝の［♪］で入/切（既定は切・設定は bsnm_onsetClick）。鳴らすのは打点モードの時だけ（NLE では分割が「打点」でも鳴らさない）。再生中は使う打点の位置を
    AudioContext の時刻で予約する（鳴らす時刻＝再生を始めた時刻＋その拍の秒−始めた拍の秒）。止めると予約を取り消す。REPLAY とつないだら鳴らさない'''
    ed = _open(t)
    t.eq(ed.js("localStorage.getItem('bsnm_onsetClick')"), None, "既定はキー無し＝切")
    ed.js("(b=>{ if(b&&!document.querySelector('#nodeKeys.keysFolded')) b.click(); return 1; })(document.querySelector('#nodeKeys .mkFold'))")
    to_onset(ed)
    b = btn(ed, "click", None)
    ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    wait_until(ed, "window._dbgApp.onsets().clickOn===true", label="［♪］で入")
    t.eq(ed.js("localStorage.getItem('bsnm_onsetClick')"), "1", "設定に残る")
    to_nle(ed)
    _play(ed, 0.5)
    t.eq((_os(ed)["click"]["total"], _os(ed)["click"]["clock"]), (0, None), "NLE で分割が数字の時は鳴らさない")
    _stop(ed)
    _pick(ed, "打点")
    _play(ed, 0.8)
    o = _os(ed)
    t.eq((o["active"], o["click"]["total"], o["click"]["clock"]), (True, 0, None), "NLE では分割が「打点」でも鳴らさない（ノーツの通過音と混ざる）")
    _stop(ed)
    t.eq(ed.js("localStorage.getItem('bsnm_onsetClick')"), "1", "入/切の設定はそのまま")
    to_onset(ed)
    hover_3d(ed)
    ed.key("ArrowLeft", ctrl=True)
    wait_until(ed, f"{CUR}===0", label="先頭へ")
    _play(ed, 1.6)
    o = _os(ed)
    c = o["click"]
    t.ok(c["clock"] is not None, "鳴らす時計がある")
    log = c["log"]
    bs = [x["b"] for x in log]
    t.ok(len(bs) >= 3, f"予約した: {bs}")
    t.eq(bs, sorted(set(bs)), "拍の順・同じ拍は 1 回")
    t.ok(all(b in USED for b in bs), f"使う打点だけ: {bs}")
    st, off = c["clock"]["startedAt"], c["clock"]["offset"]
    secs = ed.js(f"{json.dumps(bs)}.map(b=>window._dbgApp.beatSec(b))")
    t.eq([x["t"] for x in log], secs, "曲頭からの秒＝beatToTimeTM(拍)")
    exact = [x for x in log if x["b"] > 0]
    t.ok(all(abs(x["when"] - (st + x["t"] - off)) < 1e-9 for x in exact), "鳴らす時刻＝始めた時刻＋その拍の秒−始めた拍の秒（先読みで予約）")
    t.ok(max(x["when"] for x in log) <= c["now"] + 0.3 + 1e-6, "予約は 0.3 秒先まで")
    played = [b for b in USED if st + ed.js(f"window._dbgApp.beatSec({b})") - off < c["now"] - 0.05]
    t.ok(set(played) <= set(bs), f"過ぎた打点は全部予約した: {played}")
    _stop(ed)
    t.eq(_os(ed)["click"]["pending"], 0, "止めたらまだ鳴っていない予約は無い（取り消した）")
    n0 = _os(ed)["click"]["total"]
    # REPLAY とつないでいる間は鳴らさない（偽のリプレイ: 再生中・拍 2 の秒）
    ed.js("window._dbg.rt.rpSetLink({play(){},pause(){},seek(){},state(){ return {t:1,playing:true,hold:false}; }});true")
    wait_until(ed, "window._dbgApp.state().playing===true", label="つないだリプレイが再生中")
    ed.wait(0.5)
    o = _os(ed)
    t.eq((o["click"]["clock"], o["click"]["total"]), (None, n0), "rpLink の間は鳴らさない")
    ed.js("window._dbg.rt.rpSetLink(null);true")
    wait_until(ed, "window._dbgApp.state().playing===false", label="外す")
    # 打点モードなら分割が数字でも鳴らす
    _pick(ed, "1/2")
    _play(ed, 0.6)
    t.ok(_os(ed)["click"]["total"] > n0, "打点モードでは分割が数字でも鳴らす")
    _stop(ed)
    t.no_errors()


def test_onset_click_mode_switch(t):
    '''試聴: 再生したまま打点モードを離れる（Tab で INFO・NLE、見出しで NLE）と、予約済みのクリックも取り消されて止まり、戻ると今の位置から鳴り始める（過ぎた打点は
    鳴らし直さない・曲の再生はそのまま続く）'''
    ed = _open(t)
    ed.js("localStorage.setItem('bsnm_onsetClick','1')")
    _pick(ed, "打点")
    to_onset(ed)
    _walk(ed, 8)
    t.eq(state(ed)["cur"], 8.0, "3 連符の区間の頭（1/3 拍＝0.17 秒ごと＝予約の 0.3 秒先までにいつも次の打点がある）")

    def click():
        return _os(ed)["click"]

    def ringing(name, n):
        wait_until(ed, f"(c=>c.clock&&c.total>{n}&&c.pending>0)(window._dbgApp.onsetSnap().click)", timeout=3, label=f"{name}: 鳴らす")
        return click()

    def silent(name, c0):
        wait_until(ed, "(c=>!c.clock&&c.pending===0)(window._dbgApp.onsetSnap().click)", timeout=2, label=f"{name}: 予約も取り消す")
        a = click()
        t.ok(a["cancels"] > c0["cancels"], f"{name}: まだ鳴っていない予約を取り消した（{c0['cancels']}→{a['cancels']}）")
        ed.wait(0.35)
        b = click()
        t.eq((b["total"], b["pending"]), (a["total"], 0), f"{name}: 新しく予約しない")
        t.ok(state(ed)["playing"], f"{name}: 曲の再生は続いている")
        return b

    def back(name, off, st):
        c = ringing(name, off["total"])
        t.eq((c["clock"]["startedAt"], c["clock"]["offset"]), st, f"{name}: 再生は始め直していない")
        new = c["log"][len(c["log"]) - (c["total"] - off["total"]):]
        t.ok(all(x["b"] in R1 for x in new) and [x["b"] for x in new] == sorted({x["b"] for x in new}), f"{name}: 使う打点を順に 1 回ずつ（{new}）")
        t.ok(all(x["when"] >= off["now"] - 1e-6 for x in new), f"{name}: 離れている間に過ぎた打点は鳴らさない（{off['now']} から）")
        t.ok(all(abs(x["when"] - (st[0] + x["t"] - st[1])) < 0.031 for x in new), f"{name}: 鳴らす時刻＝その拍の秒")
        return c

    _play(ed, 0.1)
    c = ringing("打点モード", 0)
    st = (c["clock"]["startedAt"], c["clock"]["offset"])
    p = ed.js("(r=>({x:r.left+r.width/2,y:r.top+r.height/2}))(document.getElementById('nodeColBar').getBoundingClientRect())")
    ed.move(p["x"], p["y"]); ed.wait(0.1)
    ed.key("Tab")
    off = silent("Tab で INFO へ", c)
    t.eq(ed.js("window._dbgApp.view()"), "info", "INFO にいる")
    ed.key("Tab")
    wait_until(ed, "window._dbgApp.view()==='nle'", label="Tab で NLE へ")
    ed.wait(0.2)
    off2 = click()
    t.eq((off2["total"], off2["pending"], off2["clock"]), (off["total"], 0, None), "NLE でも鳴らさない（分割は「打点」のまま）")
    ed.key("Tab")
    c = back("Tab で打点モードへ戻る", off2, st)
    _stop(ed)
    hover_3d(ed)
    while state(ed)["cur"] > 8.01:   # 見出しで移る時も同じ（8 拍目から始め直す）
        b0 = state(ed)["cur"]
        ed.key("ArrowLeft")
        wait_until(ed, f"{CUR}!=={b0!r}", timeout=5, label="8 へ戻る")
    n0 = click()["total"]
    _play(ed, 0.1)
    c = ringing("打点モード（2 回目）", n0)
    st = (c["clock"]["startedAt"], c["clock"]["offset"])
    node_col_to(ed, "nle")
    off = silent("見出しで NLE へ", c)
    node_col_to(ed, "onset")
    back("見出しで打点モードへ戻る", off, st)
    _stop(ed)
    t.eq(click()["pending"], 0, "止めたら予約は無い")
    t.no_errors()
