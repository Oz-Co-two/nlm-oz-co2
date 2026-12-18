"""色（ノーツ・ライト・ブーストの6色）の直接の変更と、PREVIEW・履歴・色の選択画面。

- A: 色の選択画面のスウォッチ・ツールバーの色の箱は履歴を通らずに色を変える（setNoteColorHex 等）。PREVIEW（preview-v4.js）は
  色の指紋（pv4ColorSig）の違いで色だけを入れ替える（setColors＝物・ライトは作り直さない）。止まっていても描き直し、MEDIA の間に変えても PREVIEW へ戻れば合う。
- B: 色の正は設定ノード。色に関係の無い 'node' の操作（マーカー等）の Undo/Redo で本体の色（ブーストも）が変わらない・設定ノードと食い違わない
  （以前は 'node' の控えから色を戻し、ブーストは派生色 laserBoostCols に置き換わっていた）。
- C: 色の直接の変更は、後から別の操作（'info' の環境の変更等）を Undo/Redo しても戻らない。履歴に積む色の変更（#sqRed から対象を選ばずに変える）の
  Undo/Redo では今までどおり色も戻る。積んだ色の変更の後にスウォッチで直接変えてからその操作を Undo すると、積んだ操作の前の色へ戻る（Redo は最後の色）。
- D: 色の選択画面は中身を入れた後の大きさで画面内に収める（以前は 1600×980 でブーストの行が画面の下にはみ出して押せなかった）。
  画面の高さに収まらない時は高さを画面に合わせて中をスクロールする。

プレビューの中は開発用窓口 window._dbgApp.pv4()（preview-v4.js の _dbgObjs の複製）、本体の色は window._dbgApp.colors() で読む。"""
import json
import time

from misc_helpers import click_sel, clean_prefs, fresh_page, hover_3d, reload_keep, wait_mirrored, wait_until
from e2e_helpers import place_at

KEY = {"note0": "red", "note1": "blue", "light0": "lred", "light1": "lblue", "boost0": "lredB", "boost1": "lblueB"}
NEW = {"note0": "#00FF00", "note1": "#FFFF00", "light0": "#FF8000", "light1": "#8000FF", "boost0": "#00FFA0", "boost1": "#FF00FF"}


def _int(h):
    return int(h.lstrip("#")[:6], 16)


def _lin(n):
    """sRGB の整数色 → 線形 RGB（preview-v4.js の hexToLin と同じ式）"""
    f = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return [f(((n >> s) & 255) / 255) for s in (16, 8, 0)]


def _near(a, b, eps=1e-6):
    return a is not None and b is not None and len(a) == len(b) and all(abs(x - y) <= eps for x, y in zip(a, b))


# ---- 開く・移動 ----
def _open(t):
    """rich の Hard を開く（色のブーストを拍0で ON・拍6で OFF に足す）。拍4〜8は赤（種類0）・青（種類1）のライトが点いている"""
    ed = fresh_page(t)
    ed.js("""(async()=>{ const rt=window._dbg.rt;
      const pj=await (await fetch('tools/fixtures/rich.nlmf',{cache:'no-store'})).json();
      pj.current='HardStandard.dat';
      const d=pj.difficulties['hardstandard.dat'], ls=d.sections.find(s=>s.lk==='l');
      ls.content.lights.push([0,5,1,1,null],[6,5,0,1,null]); d.lightEvents.push([0,5,1,1,0],[6,5,0,1,0]);
      await rt.applyProject(pj); return true; })()""")
    wait_until(ed, "window._dbgApp.state().diff==='HardStandard.dat'", label="rich の Hard を開く")
    return ed


def _to_mode(ed, mode):
    click_sel(ed, f"#pvModeLabel .mlItem[data-mode={mode}]", f"左上の窓を {mode} へ")
    body = {"preview": "bodyPv", "media": "tabFolder"}[mode]
    wait_until(ed, f"document.getElementById('{body}').classList.contains('on')", label=f"{mode} が出る")


def _seek(ed, beat):
    """NLE のルーラーを本物のクリックで押して再生位置を動かす"""
    s = ed.js(f"window._dbgApp.nleScreen({beat})")
    ed.click(s["x"], s["ruler"] + 4)
    wait_until(ed, f"Math.abs(window._dbgApp.state().cur-{beat})<0.3", label=f"拍{beat}へ")
    if ed.js("document.getElementById('bodyPv').classList.contains('on')"):   # PREVIEW がその時刻を描くまで
        wait_until(ed, "(p=>p&&Math.abs(p.colors.curSec-window._dbgApp.beatSec(window._dbgApp.state().cur))<1e-6)(window._dbgApp.pv4())",
                   label=f"PREVIEW が拍{beat}を描く")


def _preview_at(t, beat=5):
    ed = _open(t)
    _to_mode(ed, "preview")
    _seek(ed, beat)
    return ed


# ---- 読み出し ----
def _cols(ed):
    return ed.js("window._dbgApp.colors()")


def _pv(ed):
    return ed.js("window._dbgApp.pv4()")


def _env(ed):
    return ed.js("(g=>{ const s=Object.values(g.nodes).find(n=>n.t==='set'); return s?s.data.env:null; })(window._dbgApp.infoGraph())")


def _undo_n(ed):
    return ed.js("window._dbgApp.state().undo")


def _pv_bad(p, live):
    """PREVIEW の色が本体の6色と違う所（無ければ空）。器具（fx）は今のライトの色（ev）の定数倍＝描き直されたか"""
    if not p or not p.get("colors"):
        return ["PREVIEW が無い"]
    c, bad = p["colors"], []
    if (c["noteRed"], c["noteBlue"]) != (live["red"], live["blue"]):
        bad.append(("受け取ったノーツの色", c["noteRed"], c["noteBlue"]))
    m = c["mat"]
    if m and (m["red"], m["emRed"], m["arcR"], m["blue"], m["emBlue"], m["arcB"]) != (live["red"],) * 3 + (live["blue"],) * 3:
        bad.append(("ノーツ・アークの材質", m))
    for k, lk in (("red", "lred"), ("blue", "lblue"), ("redB", "lredB"), ("blueB", "lblueB")):
        if not _near(c["las"][k], _lin(live[lk])):
            bad.append(("レーザー色", k, c["las"][k], _lin(live[lk])))
    for et, (k, kb) in ((0, ("lred", "lredB")), (1, ("lblue", "lblueB"))):
        ev, fx = c["ev"].get(str(et)), c["fx"].get(str(et))
        if ev is None:
            continue
        want = _lin(live[kb if c["boost"] else k])
        if not _near(ev["rgb"], want):
            bad.append(("ライトの色", et, c["boost"], ev["rgb"], want))
        elif fx is not None and ev["a"] > 0:
            s = sum(fx) / max(1e-9, sum(ev["rgb"]))
            if not all(abs(f - r * s) <= 1e-4 * max(1, s) for f, r in zip(fx, ev["rgb"])):
                bad.append(("器具の材質（描き直されていない）", et, fx, ev["rgb"]))
    return bad


def _wait_pv(ed, label, timeout=5.0, need_lights=True):
    """PREVIEW の色が本体の今の6色と合うまで待って返す"""
    end = time.time() + timeout
    while True:
        p, live = _pv(ed), _cols(ed)["live"]
        bad = _pv_bad(p, live)
        if need_lights and not bad and not all(p["colors"]["fx"].get(k) for k in ("0", "1")):
            bad = ["器具が読み込まれていない"]
        if not bad:
            return p
        if time.time() > end:
            raise AssertionError(f"{label}: PREVIEW の色が本体と合いません {json.dumps(bad, ensure_ascii=False)}")
        ed.wait(0.1)


def _same_as_set(t, ed, label):
    """本体の6色＝設定ノードの色。保存した中身の noteRed 等も設定ノードと同じ"""
    c = _cols(ed)
    t.ok(c["set"] is not None, f"{label}: 設定ノードがある")
    t.eq({k: c["set"][k] for k in KEY.values()}, c["live"], f"{label}: 本体の色＝設定ノード")
    pj = json.loads(ed.js("window._dbg.rt.buildProjectText()"))
    sd = pj["infoGraph"]["nodes"][c["set"]["id"]]["data"]
    t.eq({k: sd[k] for k in KEY.values()}, c["live"], f"{label}: 保存する設定ノードの色")
    t.eq((pj["noteRed"], pj["noteBlue"], pj["laserRed"], pj["laserBlue"]), (sd["red"], sd["blue"], sd["lred"], sd["lblue"]),
         f"{label}: 保存する noteRed 等＝設定ノード")
    return c["live"]


# ---- 色の選択画面 ----
def _timers(ed):
    """「外のクリックで閉じる」の登録（setTimeout 0）を済ませる（tests/e2e_nle/test_nle_details.py の _timers と同じ）"""
    ed.js("new Promise(r=>setTimeout(()=>r(true),0))")


def _enter(ed):
    """文字（\\r）付きの Enter（入力欄の change は文字付きのキー入力で起きる）"""
    base = dict(key="Enter", code="Enter", windowsVirtualKeyCode=13, nativeVirtualKeyCode=13)
    ed.call("Input.dispatchKeyEvent", type="keyDown", text="\r", **base)
    ed.call("Input.dispatchKeyEvent", type="keyUp", **base)


def _open_picker(ed, trig):
    click_sel(ed, trig, f"{trig} を押す")
    wait_until(ed, "!!document.getElementById('cpanel')", label="色の選択画面が開く")
    _timers(ed)


def _close_picker(ed):
    """画面の外（押しても何もしない所＝難易度バーの JD の表示か、メニューバーの空き）を本物のクリックで押して閉じる"""
    p = ed.js("""(()=>{ const pn=document.getElementById('cpanel'), j=document.getElementById('jdInfo').getBoundingClientRect();
      for(const q of [{x:j.left+j.width/2,y:j.top+j.height/2},{x:innerWidth*0.45,y:12}]){
        const e=document.elementFromPoint(q.x,q.y); if(e&&!(pn&&pn.contains(e))) return q; }
      return null; })()""")
    ed.click(p["x"], p["y"])
    wait_until(ed, "!document.getElementById('cpanel')", label="色の選択画面が閉じる")


def _hex(ed, tgt, value):
    """（tgt があれば下のスウォッチを押して選んでから）Hex の欄へ入れて確定する"""
    if tgt:
        click_sel(ed, f"#cpanel .cpNoteBar[data-tgt={tgt}]", f"スウォッチ {tgt}")
        wait_until(ed, f"document.querySelector('#cpanel .cpNoteBar[data-tgt={tgt}]').classList.contains('sel')", label=f"{tgt} を選ぶ")
    click_sel(ed, "#cpanel .cpHex input", "Hex の欄")
    ed.key("a", ctrl=True)
    ed.call("Input.insertText", text=value)
    _enter(ed)
    if tgt:
        wait_until(ed, f"window._dbgApp.colors().live.{KEY[tgt]}==={_int(value)}", label=f"{tgt} が {value} になる")


def _pick(ed, trig, colors):
    """trig から色の選択画面を開き、{tgt: '#RRGGBB'}（tgt=None は開いた入口の色＝onCommit）を入れて閉じる"""
    _open_picker(ed, trig)
    for tgt, v in colors.items():
        _hex(ed, tgt, v)
    _close_picker(ed)


def _undo(ed):
    hover_3d(ed)
    ed.key("z", ctrl=True)


def _redo(ed):
    hover_3d(ed)
    ed.key("z", ctrl=True, shift=True)


# ==== A ====
def test_preview_follows_direct_colors(t):
    '''A: PREVIEW を開いたまま色の選択画面のスウォッチで6色を変えると、数フレームで PREVIEW の色（ノーツ・アークの材質・レーザー色・ブースト中の器具）が
    本体と同じになる。履歴は増えず、物・ライトの作り直し（setData）は起きず、止まっていても描き直す。円のドラッグでも作り直さない'''
    ed = _preview_at(t, 5)
    p0 = _wait_pv(ed, "開いた時")
    t.ok(p0["colors"]["boost"], "拍5はブースト中（器具はブースト色）")
    u0, sets0, cs0, r0 = _undo_n(ed), p0["sets"], p0["colorSets"], p0["renders"]
    t.eq(ed.js("window._dbgApp.state().playing"), False, "止まっている")
    _open_picker(ed, "#tbColSw")
    for tgt, v in NEW.items():
        r1 = _pv(ed)["renders"]
        _hex(ed, tgt, v)
        p = _wait_pv(ed, f"{tgt}={v} の後")
        t.ok(p["renders"] > r1, f"{tgt}: 止まっていても描き直す")
    p = _wait_pv(ed, "6色を変えた後")
    t.eq({k: _cols(ed)["live"][KEY[k]] for k in NEW}, {k: _int(v) for k, v in NEW.items()}, "本体の6色が変わった")
    t.eq(_undo_n(ed), u0, "色の直接の変更は履歴に積まない")
    t.eq(p["sets"], sets0, "物・ライトの作り直し（setData）は起きない")
    t.ok(p["colorSets"] >= cs0 + len(NEW), f"色だけの入れ替え（setColors）で届く: {cs0}→{p['colorSets']}")
    t.ok(p["renders"] > r0, "描き直した")
    # 円のドラッグ（ライト①）: 動かすたびに色が変わっても作り直さない
    click_sel(ed, "#cpanel .cpNoteBar[data-tgt=light0]")
    r = ed.js("(r=>({x:r.left+r.width/2,y:r.top+r.height/2}))(document.querySelector('#cpanel canvas.cw').getBoundingClientRect())")
    lred0, cs1 = _cols(ed)["live"]["lred"], _pv(ed)["colorSets"]
    ed.drag(r["x"] + 40, r["y"], r["x"] - 10, r["y"] + 45, steps=8)
    p = _wait_pv(ed, "円のドラッグの後")
    t.ok(_cols(ed)["live"]["lred"] != lred0, "ドラッグでライト①の色が変わった")
    t.eq((p["sets"], _undo_n(ed)), (sets0, u0), "ドラッグでも作り直さない・履歴に積まない")
    t.ok(p["colorSets"] > cs1, "ドラッグの色も色だけの入れ替えで届く")
    _close_picker(ed)
    # ブーストの無い拍でも合う（器具は基本の色）
    _seek(ed, 7)
    p = _wait_pv(ed, "拍7（ブーストなし）")
    t.eq(p["colors"]["boost"], False, "拍7はブーストなし")
    _same_as_set(t, ed, "6色を変えた後")
    t.no_errors()


def test_preview_colors_after_media(t):
    '''A: MEDIA の間に色を変えても、PREVIEW へ戻した時に色だけを入れ替えて合わせる（作り直さない）'''
    ed = _preview_at(t, 5)
    p0 = _wait_pv(ed, "開いた時")
    _to_mode(ed, "media")
    _pick(ed, "#tbColSw", {"note1": "#00FFFF", "light0": "#FF8000", "boost1": "#FF00FF"})
    p1 = _pv(ed)
    t.eq(p1["colorSets"], p0["colorSets"], "MEDIA の間は入れ替えない（PREVIEW の毎フレームの処理は止まっている）")
    t.ok(_pv_bad(p1, _cols(ed)["live"]), "MEDIA の間は PREVIEW の色はまだ古い")
    _to_mode(ed, "preview")
    p = _wait_pv(ed, "PREVIEW へ戻した後", timeout=3.0)
    t.eq(p["colorSets"], p0["colorSets"] + 1, "戻した時に1回だけ色を入れ替える")
    t.eq(p["sets"], p0["sets"], "作り直さない")
    t.no_errors()


# ==== B ====
def test_node_undo_keeps_colors(t):
    '''B: 自分で決めたブースト色が、マーカーを足して（'node'）Ctrl+Z・Ctrl+Shift+Z しても変わらない（本体・PREVIEW・設定ノード）。
    色を変えた後に 'node' の操作（マーカー）・ノーツを置く操作を Undo/Redo しても、本体の色は設定ノードと食い違わない'''
    ed = _preview_at(t, 5)
    _pick(ed, "#tbColSw", {"boost0": "#123456", "boost1": "#654321"})
    c0 = _same_as_set(t, ed, "ブースト色を決めた後")
    t.eq((c0["lredB"], c0["lblueB"]), (0x123456, 0x654321), "ブースト色")
    _wait_pv(ed, "ブースト色を決めた後")
    # マーカーを足して取り消す・やり直す（'node' の履歴）
    hover_3d(ed)
    ed.key("e", ctrl=True)
    wait_until(ed, "window._dbgApp.nle().markers.length===1", label="マーカーを足す")
    _undo(ed)
    wait_until(ed, "window._dbgApp.nle().markers.length===0", label="Ctrl+Z でマーカーが消える")
    t.eq(_same_as_set(t, ed, "マーカーの Ctrl+Z の後"), c0, "Ctrl+Z で色は変わらない（ブーストを派生色にしない）")
    _wait_pv(ed, "マーカーの Ctrl+Z の後")
    _redo(ed)
    wait_until(ed, "window._dbgApp.nle().markers.length===1", label="Ctrl+Shift+Z でマーカーが戻る")
    t.eq(_same_as_set(t, ed, "マーカーの Ctrl+Shift+Z の後"), c0, "Ctrl+Shift+Z でも色は変わらない")
    # 色を変えた後に、その前の 'node' の操作（マーカー）を取り消す
    _pick(ed, "#tbColSw", {"note0": "#11EE11", "light0": "#EE1111", "boost0": "#1111EE"})
    c1 = _same_as_set(t, ed, "色を変えた後")
    _undo(ed)
    wait_until(ed, "window._dbgApp.nle().markers.length===0", label="Ctrl+Z でマーカーが消える")
    t.eq(_same_as_set(t, ed, "色を変えた後の 'node' の Ctrl+Z"), c1, "本体の色は古い色に戻らない")
    _wait_pv(ed, "色を変えた後の 'node' の Ctrl+Z")
    _redo(ed)
    wait_until(ed, "window._dbgApp.nle().markers.length===1", label="Ctrl+Shift+Z")
    t.eq(_same_as_set(t, ed, "色を変えた後の 'node' の Ctrl+Shift+Z"), c1, "やり直しでも同じ")
    # ノーツを置いて取り消す
    n0 = ed.js("window._dbgApp.state().counts.notes")
    place_at(ed, 1, 1)
    _pick(ed, "#tbColSw", {"note1": "#FFFF00", "light1": "#8000FF"})
    c2 = _same_as_set(t, ed, "ノーツを置いて色を変えた後")
    _undo(ed)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n0}", label="Ctrl+Z でノーツが消える")
    t.eq(_same_as_set(t, ed, "ノーツの Ctrl+Z の後"), c2, "ノーツの Undo でも色は変わらない")
    _wait_pv(ed, "ノーツの Ctrl+Z の後")
    # 保存して開き直しても同じ色
    text = ed.js("window._dbg.rt.buildProjectText()")
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject(JSON.parse({json.dumps(text)})); return true; }})()")
    wait_until(ed, "window._dbgApp.state().diff==='HardStandard.dat'", label="開き直す")
    t.eq(_same_as_set(t, ed, "開き直した後"), c2, "開き直しても同じ色")
    t.no_errors()


# ==== C ====
def test_info_undo_keeps_direct_colors(t):
    '''C: 環境を変え（'info' の履歴）、スウォッチで色を直接変えてから Ctrl+Z すると、環境は戻り、直接変えた色は戻らない（本体・設定ノード・PREVIEW）。
    Ctrl+Shift+Z でも同じ。保存する中身も食い違わない'''
    ed = _preview_at(t, 5)
    t.eq(_env(ed), "", "最初は Default")
    click_sel(ed, "#sqEnvBtn", "環境のボタン")
    click_sel(ed, "#sqEnvPanel .dirRow[data-env=NiceEnvironment]", "Nice")
    wait_until(ed, "(g=>Object.values(g.nodes).find(n=>n.t==='set').data.env==='NiceEnvironment')(window._dbgApp.infoGraph())", label="環境が Nice")
    u = _undo_n(ed)
    _pick(ed, "#tbColSw", {"note0": "#00FF00", "light1": "#8000FF", "boost0": "#00FFA0"})
    t.eq(_undo_n(ed), u, "直接の変更は履歴に積まない")
    c1 = _same_as_set(t, ed, "色を直接変えた後")
    _undo(ed)
    wait_until(ed, "(g=>Object.values(g.nodes).find(n=>n.t==='set').data.env==='')(window._dbgApp.infoGraph())", label="Ctrl+Z で環境が Default に戻る")
    t.eq(_same_as_set(t, ed, "環境の Ctrl+Z の後"), c1, "直接変えた色は戻らない")
    _wait_pv(ed, "環境の Ctrl+Z の後")
    _redo(ed)
    wait_until(ed, "(g=>Object.values(g.nodes).find(n=>n.t==='set').data.env==='NiceEnvironment')(window._dbgApp.infoGraph())", label="Ctrl+Shift+Z で Nice")
    t.eq(_same_as_set(t, ed, "環境の Ctrl+Shift+Z の後"), c1, "やり直しでも直接変えた色のまま")
    t.no_errors()


def test_recorded_color_change_undo(t):
    '''C: 履歴に積む色の変更（難易度バー左の #sqRed から対象を選ばずに変える＝'info'）は、その Undo/Redo で色も戻る・進む。
    順番の微妙な場合: 積んだ色の変更（A→B）→ 環境の変更 → スウォッチで直接（B→C）→ Undo（環境）は C のまま・Undo（色の変更）は A・
    Redo は C（最後に決めた色）・もう一度 Redo で環境と C'''
    ed = _preview_at(t, 5)
    a = _cols(ed)["live"]["red"]
    u0 = _undo_n(ed)
    _pick(ed, "#sqRed", {None: "#FF6600"})
    wait_until(ed, "window._dbgApp.colors().live.red===0xFF6600", label="#sqRed で赤ノーツの色を変える")
    t.eq(_undo_n(ed), u0 + 1, "#sqRed からの変更は履歴に積む")
    _same_as_set(t, ed, "#sqRed で変えた後")
    _undo(ed)
    wait_until(ed, f"window._dbgApp.colors().live.red==={a}", label="Ctrl+Z で前の色に戻る")
    _same_as_set(t, ed, "#sqRed の Ctrl+Z の後")
    _wait_pv(ed, "#sqRed の Ctrl+Z の後")
    _redo(ed)
    wait_until(ed, "window._dbgApp.colors().live.red===0xFF6600", label="Ctrl+Shift+Z で変えた色に戻る")
    _same_as_set(t, ed, "#sqRed の Ctrl+Shift+Z の後")
    # 順番の微妙な場合
    click_sel(ed, "#sqEnvBtn", "環境のボタン")
    click_sel(ed, "#sqEnvPanel .dirRow[data-env=NiceEnvironment]", "Nice")
    wait_until(ed, "(g=>Object.values(g.nodes).find(n=>n.t==='set').data.env==='NiceEnvironment')(window._dbgApp.infoGraph())", label="環境が Nice")
    _pick(ed, "#tbColSw", {"note0": "#22CC22"})
    _undo(ed)
    wait_until(ed, "(g=>Object.values(g.nodes).find(n=>n.t==='set').data.env==='')(window._dbgApp.infoGraph())", label="Undo（環境）")
    t.eq(_same_as_set(t, ed, "Undo（環境）")["red"], 0x22CC22, "環境の Undo では直接変えた色のまま")
    _undo(ed)
    wait_until(ed, f"window._dbgApp.colors().live.red==={a}", label="Undo（積んだ色の変更）＝その操作の前の色")
    _same_as_set(t, ed, "Undo（積んだ色の変更）")
    _wait_pv(ed, "Undo（積んだ色の変更）")
    _redo(ed)
    wait_until(ed, "window._dbgApp.colors().live.red===0x22CC22", label="Redo（積んだ色の変更）＝最後に決めた色")
    t.eq(_env(ed), "", "環境はまだ Default")
    _redo(ed)
    wait_until(ed, "(g=>Object.values(g.nodes).find(n=>n.t==='set').data.env==='NiceEnvironment')(window._dbgApp.infoGraph())", label="Redo（環境）")
    t.eq(_same_as_set(t, ed, "Redo（環境）")["red"], 0x22CC22, "環境の Redo でも直接変えた色のまま")
    _wait_pv(ed, "Redo（環境）")
    t.no_errors()


# ==== D ====
_FIT_JS = r"""(()=>{ const pn=document.getElementById('cpanel'); if(!pn) return null;
  const W=innerWidth, H=innerHeight, R=e=>{ const r=e.getBoundingClientRect(); return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}; };
  const pr=R(pn), parts=[...pn.querySelectorAll('canvas.cw,.cpSl,.cpHex input,.cpNoteBar,.cpSavedSw')];
  const out=parts.filter(e=>{ const r=R(e); return r.t<pr.t-0.5||r.b>pr.b+0.5||r.l<pr.l-0.5||r.r>pr.r+0.5; }).length;   // 枠の外（スクロールで隠れている）
  return {panel:pr, W, H, inView:pr.l>=0&&pr.t>=0&&pr.r<=W&&pr.b<=H, scroll:pn.scrollHeight>pn.clientHeight+1, hidden:out,
    bars:[...pn.querySelectorAll('.cpNoteBar')].map(b=>b.dataset.tgt), saved:pn.querySelectorAll('.cpSavedSw').length}; })()"""


def _fit(ed):
    return ed.js(_FIT_JS)


def _press_all_bars(t, ed, label):
    """下のスウォッチを全部、本物のクリックで押せる（見えていなければホイールでスクロールしてから）。押すと選ばれる"""
    bars = _fit(ed)["bars"]
    t.ok(len(bars) >= 2, f"{label}: スウォッチがある {bars}")
    for k in bars:
        sel = f"#cpanel .cpNoteBar[data-tgt={k}]"
        for _ in range(20):   # 枠の外ならパネルの上でホイールを回して見える所へ
            st = ed.js(f"""(()=>{{ const pn=document.getElementById('cpanel'), e=document.querySelector({json.dumps(sel)});
              const p=pn.getBoundingClientRect(), r=e.getBoundingClientRect();
              return {{d:r.top<p.top?-1:(r.bottom>p.bottom?1:0), x:p.left+p.width/2, y:p.top+p.height/2}}; }})()""")
            if st["d"] == 0:
                break
            ed.wheel(st["x"], st["y"], 120 * st["d"])
            ed.wait(0.05)
        p = ed.js(f"(r=>({{x:r.left+r.width/2,y:r.top+r.height/2}}))(document.querySelector({json.dumps(sel)}).getBoundingClientRect())")
        t.ok(0 <= p["y"] <= ed.js("innerHeight") and 0 <= p["x"] <= ed.js("innerWidth"), f"{label}: {k} が画面の中")
        t.ok(ed.js(f"(e=>!!e&&e.closest('.cpNoteBar')===document.querySelector({json.dumps(sel)}))(document.elementFromPoint({p['x']},{p['y']}))"),
             f"{label}: {k} の上に他の物が無い")
        ed.click(p["x"], p["y"])
        wait_until(ed, f"document.querySelector({json.dumps(sel)}).classList.contains('sel')", label=f"{label}: {k} を押して選べる")


def _check_open(t, ed, trig, label, scroll=False):
    _open_picker(ed, trig)
    f = _fit(ed)
    t.ok(f["inView"], f"{label}: 色の選択画面が画面の中 {f}")
    t.eq(f["scroll"], scroll, f"{label}: 中のスクロール")
    if not scroll:
        t.eq(f["hidden"], 0, f"{label}: 全部の行が枠の中")
    _press_all_bars(t, ed, label)
    f = _fit(ed)
    t.ok(f["inView"], f"{label}: 押した後も画面の中")
    _close_picker(ed)
    return f


def _viewport(ed, w, h):
    ed.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
    wait_until(ed, f"innerWidth==={w}&&innerHeight==={h}", label=f"画面 {w}×{h}")
    ed.wait(0.3)


def test_color_panel_fits_screen(t):
    '''D: 色の選択画面は中身を入れた後の大きさで画面に収める: 1600×980 のツールバーの色の箱（ブーストの行まで押せる）・難易度バー左の色・
    小さい画面（1280×600）。高さが足りない画面（1280×420）では高さを画面に合わせて中をスクロールし、ホイールで下の行まで押せる'''
    ed = _open(t)
    t.eq(ed.js("[innerWidth,innerHeight]"), [1600, 980], "テストの画面は 1600×980")
    f = _check_open(t, ed, "#tbColSw", "1600×980 のツールバーの色の箱")
    t.eq(f["bars"], ["note0", "note1", "light0", "light1", "boost0", "boost1"], "バニラはノーツ・ライト・ブーストの行")
    # 下に収まらない時は押した所の上へ出す＝押した所を隠さず、もう一度押すと閉じる（同じスウォッチの再クリックで閉じる）
    trig = ed.js("(r=>({t:r.top,x:r.left+r.width/2,y:r.top+r.height/2}))(document.getElementById('tbColSw').getBoundingClientRect())")
    _open_picker(ed, "#tbColSw")
    pr = _fit(ed)["panel"]
    t.ok(abs(pr["b"] - (trig["t"] - 8)) < 1.5, f"押した所のすぐ上に出す {pr} {trig}")
    t.ok(ed.js(f"document.getElementById('tbColSw').contains(document.elementFromPoint({trig['x']},{trig['y']}))"), "押した所は隠れていない")
    ed.click(trig["x"], trig["y"])
    wait_until(ed, "!document.getElementById('cpanel')", label="もう一度押すと閉じる")
    ed.wait(0.5)
    t.ok(not ed.js("!!document.getElementById('cpanel')"), "閉じたまま（開き直さない）")
    f = _check_open(t, ed, "#sqRed", "1600×980 の難易度バー左のノーツ色")
    trig = ed.js("(r=>({l:r.left,b:r.bottom}))(document.getElementById('sqRed').getBoundingClientRect())")
    _open_picker(ed, "#sqRed")
    pr = _fit(ed)["panel"]
    t.ok(abs(pr["t"] - (trig["b"] + 8)) < 1.5 and abs(pr["l"] - trig["l"]) < 1.5, f"下に余裕がある時は押した所のすぐ下に出す {pr} {trig}")
    _close_picker(ed)
    try:
        _viewport(ed, 1280, 600)
        _check_open(t, ed, "#tbColSw", "1280×600 のツールバーの色の箱")
        _viewport(ed, 1280, 420)
        f = _check_open(t, ed, "#tbColSw", "1280×420（高さが足りない）", scroll=True)
        t.ok(f["panel"]["t"] >= 7.5 and f["panel"]["b"] <= 420 - 7.5, f"上下に余白を残して画面に合わせる {f['panel']}")
    finally:
        _viewport(ed, ed.width, ed.height)
    t.no_errors()


def test_color_panel_fits_chroma_and_ui_scale(t):
    '''D: Chroma ON（保存パレットに登録色が多い）と UI 文字サイズ 150%（CSS の zoom）でも、色の選択画面が画面に収まり全部の行を押せる'''
    ed = fresh_page(t)
    try:
        ed.js("localStorage.setItem('bsnm_chroma','1'); localStorage.setItem('bsnm_uiscale','1.5'); true")
        wait_mirrored(ed, "bsnm_chroma", "bsnm_uiscale")
        reload_keep(ed)
        t.eq(ed.js("[localStorage.getItem('bsnm_chroma'),localStorage.getItem('bsnm_uiscale')]"), ["1", "1.5"], "設定が残っている")
        t.ok(abs(ed.js("document.getElementById('maintb').currentCSSZoom") - 1.5) < 1e-6, "ツールバーに zoom が掛かっている")
        pal = ["#%02X%02X%02X" % (i * 5, 255 - i * 5, (i * 37) % 256) for i in range(40)]
        ed.js(f"""(async()=>{{ const rt=window._dbg.rt;
          const pj=await (await fetch('tools/fixtures/rich.nlmf',{{cache:'no-store'}})).json();
          pj.chromaPalette={json.dumps(pal)}; await rt.applyProject(pj); return true; }})()""")
        wait_until(ed, "window._dbgApp.state().diff==='HardStandard.dat'", label="登録色の多いプロジェクトを開く")
        f = _check_open(t, ed, "#tbColSw", "Chroma ON・UI 150%")
        t.eq(f["bars"], ["note0", "note1"], "Chroma はノーツの行と保存パレット")
        t.eq(f["saved"], 3 + len(pal), "保存パレット（ノーツ①②・白＋登録色）")
        t.eq(f["hidden"], 0, "保存パレットの最後の行まで枠の中")
    finally:
        clean_prefs(ed)
    t.no_errors()
