"""左上の窓の PREVIEW（3Dプレビュー・preview-v4/preview-v4.js）の拍→秒が、本体のテンポの表（基準の BPM＋テンポパート）と同じ秒になること。
PREVIEW の時計は本体の秒（再生中は aTime()・止まっている時は beatToTimeTM(cur)）なので、物・ライトの秒も beatToTimeTM と同じ式で求める
（以前は基準の BPM 一定で割っていて、テンポの変わる譜面でノーツ・ライトが先走った）。

素材は rich の Expert（ノーツ・ボム・壁・アーク・チェーン・ライト）にテンポパートを数個入れた作り物。
プレビューの中は開発用窓口 window._dbgApp.pv4()（preview-v4.js の _dbgObjs の複製）で読む。
編集で作り直すこと（履歴が深さの上限に達した後も）も確かめる。"""
import json

from misc_helpers import click_sel, fresh_page, wait_until
from e2e_helpers import place_at, switch_diff

BASE = 120
# 壁（拍9→10・23→25）・アーク（14→16・18→20）・チェーン（12→12.5）の途中でテンポが変わるように置く。拍 0 のテンポパート（読み込んだ譜面にある形）も含める
PARTS = [{"beat": 0, "bpm": 100}, {"beat": 9.5, "bpm": 150}, {"beat": 12.25, "bpm": 110},
         {"beat": 15, "bpm": 80}, {"beat": 19, "bpm": 170}, {"beat": 23.5, "bpm": 130}]
LIGHT_KINDS = {0, 1, 2, 3, 4, 5, 8, 9, 12, 13}   # プレビューが扱うライトの種類（ほかは読まない）
EPS = 1e-9


def _sec(b, base, parts):
    """本体の beatToTimeTM と同じ区分的な拍→秒（期待値をテストの側でも計算する）"""
    bb, bpm, tt = 0.0, base, 0.0
    for p in parts:
        if p["beat"] >= b:
            break
        tt += (p["beat"] - bb) * 60 / bpm
        bb, bpm = p["beat"], p["bpm"]
    return tt + (b - bb) * 60 / bpm


def _open(t, base, parts):
    """rich を Expert で、基準の BPM・テンポパートを差し替えて開く（ブーストのライトを1つ足す）。音源は読まない"""
    ed = fresh_page(t)
    _apply(ed, base, parts)
    return ed


def _apply(ed, base, parts):
    ed.js(f"""(async()=>{{ const rt=window._dbg.rt;
      const pj=await (await fetch('tools/fixtures/rich.nlmf',{{cache:'no-store'}})).json();
      pj.current='ExpertStandard.dat'; pj.bpm={base}; if(pj.info) pj.info._beatsPerMinute={base}; pj.tempoParts={json.dumps(parts)};
      const d=pj.difficulties['expertstandard.dat'], ls=d.sections.find(s=>s.lk==='l');
      ls.content.lights.push([6,5,1,1,null]); d.lightEvents.push([6,5,1,1,0]);   // 色のブースト（種類5）も確かめる
      await rt.applyProject(pj); return true; }})()""")
    wait_until(ed, f"(s=>s.diff==='ExpertStandard.dat'&&s.BPM==={base})(window._dbgApp.state())", label="素材を開く")


def _to_preview(ed):
    click_sel(ed, "#pvModeLabel .mlNext", "［TAB］ PREVIEW")
    wait_until(ed, "document.getElementById('bodyPv').classList.contains('on')", label="PREVIEW へ")


def _pv(ed, base, parts, label):
    """プレビューが今の本体のテンポの表と中身を受け取るまで待って返す"""
    want = json.dumps({"bpm": base, "parts": parts}, separators=(",", ":"))   # JS の JSON.stringify と同じ書き方
    return wait_until(ed, f"""(p=>(p&&JSON.stringify({{bpm:p.bpm,parts:p.parts}})==={json.dumps(want)}
      &&p.objs.length>0&&p.objs.filter(o=>!o.chain).length===(c=>c.notes+c.bombs+c.walls+c.arcs)(window._dbgApp.state().counts))?p:null)(window._dbgApp.pv4())""",
                      label=label)


def _check_seconds(t, ed, p, base, parts, what):
    """物・ライトの秒が本体の拍→秒（テストの計算と _dbgApp.beatSec の両方）と一致する。長さのある物は終わりの秒−始めの秒"""
    beats = sorted({o["b"] for o in p["objs"]} | {o["b1"] for o in p["objs"] if o["b1"] is not None} | {e["b"] for e in p["lights"]})
    main = dict(zip(beats, ed.js(f"{json.dumps(beats)}.map(b=>window._dbgApp.beatSec(b))")))
    bad = []
    for o in p["objs"]:
        exp = _sec(o["b"], base, parts)
        if abs(o["time"] - exp) > EPS or abs(o["time"] - main[o["b"]]) > EPS:
            bad.append(("始め", o, exp, main[o["b"]]))
        if o["b1"] is not None:
            d = _sec(o["b1"], base, parts) - exp
            if abs(o["durTime"] - d) > EPS or abs(o["durTime"] - (main[o["b1"]] - main[o["b"]])) > EPS:
                bad.append(("長さ", o, d))
        if o["kind"] == "arc" and abs(o["len"] - o["durTime"] * p["njs"] * 1.4) > 1e-6:
            bad.append(("アークの奥行き＝秒の差×NJS×譜面の伸ばし", o))
    for e in p["lights"]:
        if abs(e["t"] - _sec(e["b"], base, parts)) > EPS or abs(e["t"] - main[e["b"]]) > EPS:
            bad.append(("ライト", e, _sec(e["b"], base, parts)))
    t.eq(bad, [], f"{what}: プレビューの秒が本体の拍→秒と一致")


def _check_same_objects(t, ed, p):
    """プレビューの物・ライトが本体の今の難易度の物と同じ（拍で照らす）"""
    st = ed.js("window._dbgApp.state().counts")
    nc = ed.js("window._dbgApp.notes()")
    objs = p["objs"]
    t.eq(sorted(o["b"] for o in objs if o["kind"] == "note" and not o["chain"]), sorted(n["beat"] for n in nc["notes"]), "ノーツの拍")
    for k, n in (("bomb", "bombs"), ("wall", "walls"), ("arc", "arcs")):
        t.eq(sum(1 for o in objs if o["kind"] == k), st[n], f"{k} の数")
    heads = sorted(c["b"] for c in nc["chains"])
    t.ok(len(heads) >= 2, f"素材にチェーンがある: {heads}")
    chain_b = [o["b"] for o in objs if o["chain"]]
    t.ok(all(h in chain_b for h in heads), f"チェーンの頭は頭の拍: {heads} / {chain_b}")
    t.ok(all(any(c["b"] <= b <= c["tb"] for c in nc["chains"]) for b in chain_b), "チェーンのリンクは頭〜尾の拍の間")
    t.ok(len(chain_b) > len(heads), "チェーンのリンクも各自の拍で出ている")
    lights = ed.js("window._dbgApp.lights().events")
    t.eq(sorted((e["et"], e["b"]) for e in p["lights"]), sorted((e["et"], e["beat"]) for e in lights if e["et"] in LIGHT_KINDS),
         "ライト（種類・拍）")
    t.ok(any(e["et"] == 5 for e in p["lights"]), "色のブーストも入っている")


def test_preview_seconds_follow_tempo_parts(t):
    '''テンポパートのある譜面: PREVIEW のノーツ・ボム・チェーン（頭とリンク）・壁（始めと長さ）・アーク（始めと長さ・形の奥行き）・ライト（ブースト・リング・レーザー速度も）の秒が、
    本体の拍→秒（beatToTimeTM）と一致する。飛来の計算は基準の BPM のまま'''
    ed = _open(t, BASE, PARTS)
    _to_preview(ed)
    p = _pv(ed, BASE, PARTS, "PREVIEW がテンポの表を受け取る")
    _check_same_objects(t, ed, p)
    _check_seconds(t, ed, p, BASE, PARTS, "テンポパートあり")
    t.eq(p["hjdBpm"], BASE, "飛来の計算（HJD）は基準の BPM")
    # 基準の BPM 一定で割った秒（以前の計算）とは大きく違う＝テンポの効く素材になっている
    far = max(abs(o["time"] - o["b"] * 60 / BASE) for o in p["objs"])
    t.ok(far > 1.0, f"一定の BPM の秒との差が出る素材（最大 {far:.3f} 秒）")
    t.no_errors()


def test_preview_seconds_without_tempo_parts(t):
    '''テンポパートが無い譜面: PREVIEW の秒は今までどおり「拍×60÷BPM」（長さは拍の長さ×60÷BPM）'''
    bpm = 137
    ed = _open(t, bpm, [])
    _to_preview(ed)
    p = _pv(ed, bpm, [], "PREVIEW がテンポの表を受け取る")
    bad = [o for o in p["objs"] if abs(o["time"] - o["b"] * 60 / bpm) > EPS
           or (o["b1"] is not None and abs(o["durTime"] - (o["b1"] - o["b"]) * 60 / bpm) > EPS)]
    bad += [e for e in p["lights"] if abs(e["t"] - e["b"] * 60 / bpm) > EPS]
    t.eq(bad, [], "拍×60÷BPM のまま")
    _check_same_objects(t, ed, p)
    t.no_errors()


def test_preview_rebuilds_on_tempo_change(t):
    '''PREVIEW を開いたままテンポを変えると作り直す: BPM の欄（履歴に積まない）・テンポパートの BPM の手入力（履歴に積む）と Ctrl+Z・別のプロジェクトを開く'''
    parts = [{"beat": 4, "bpm": 150}, {"beat": 12, "bpm": 90}]
    ed = _open(t, BASE, parts)
    _to_preview(ed)
    p = _pv(ed, BASE, parts, "PREVIEW がテンポの表を受け取る")
    _check_seconds(t, ed, p, BASE, parts, "開いた時")
    # BPM の欄の ›（+1）: 履歴に積まない経路でも作り直す
    undo0 = ed.js("window._dbgApp.state().undo")
    click_sel(ed, "#bpmField .bfA[data-k=up]")
    p = _pv(ed, BASE + 1, parts, "BPM の欄の変更が PREVIEW に届く")
    t.eq(ed.js("window._dbgApp.state().undo"), undo0, "BPM の欄は履歴に積まない（履歴の数では拾えない経路）")
    _check_seconds(t, ed, p, BASE + 1, parts, "BPM の欄を変えた後")
    # テンポパートの BPM の手入力（NLE のテンポ帯の◆をダブルクリック）
    s = ed.js("window._dbgApp.nleScreen(12)")
    ty = (s["tempo"] + s["marker"]) / 2
    ed.click(s["x"] + 3, ty); ed.click(s["x"] + 3, ty, count=2)
    wait_until(ed, "document.activeElement&&document.activeElement.tagName==='INPUT'", label="テンポパートの BPM の入力欄")
    ed.key("a", ctrl=True)
    ed.call("Input.insertText", text="100")
    ed.key("Enter")
    parts2 = [parts[0], {"beat": 12, "bpm": 100}]
    p = _pv(ed, BASE + 1, parts2, "テンポパートの BPM の変更が PREVIEW に届く")
    _check_seconds(t, ed, p, BASE + 1, parts2, "テンポパートを変えた後")
    ed.key("z", ctrl=True)
    p = _pv(ed, BASE + 1, parts, "Ctrl+Z で PREVIEW も戻る")
    _check_seconds(t, ed, p, BASE + 1, parts, "Ctrl+Z の後")
    # 別のテンポのプロジェクトを開く（PREVIEW は開いたまま）
    _apply(ed, BASE, PARTS)
    p = _pv(ed, BASE, PARTS, "開いたプロジェクトのテンポが PREVIEW に届く")
    _check_seconds(t, ed, p, BASE, PARTS, "別のプロジェクトを開いた後")
    t.no_errors()


def _pv_notes(p):
    return sorted(o["b"] for o in p["objs"] if o["kind"] == "note" and not o["chain"])


def test_preview_rebuilds_after_history_full(t):
    '''履歴が深さの上限（HIST_MAX）に達した後も、編集のたびに PREVIEW を作り直す: ノーツを置く・Ctrl+Z・続けて2つ置く・難易度の切り替え
    （以前は履歴の数で変化を見ていて、上限の後は積んでも数が変わらず、512 回を超えて編集を続けると古いまま残った）'''
    ed = _open(t, BASE, [])
    _to_preview(ed)
    p = _pv(ed, BASE, [], "PREVIEW が中身を受け取る")
    notes0 = _pv_notes(p)
    # 履歴を上限まで埋める（512 回の本物の編集は遅い＝今の中身の写しを積む。積んでも譜面は変わらない）
    full = ed.js("""(()=>{ const rt=window._dbg.rt, u=rt.undoStack;
      for(let i=0;i<rt.HIST_MAX+8;i++) rt.pushHist('note',rt.dumpDomain('note'));
      return {n:u.length,max:rt.HIST_MAX,redo:rt.redoStack.length}; })()""")
    mx = full["max"]
    t.eq((full["n"], full["redo"]), (mx, 0), f"履歴が上限（{mx}）に達している（それ以上積んでも数は増えない）")
    wait_until(ed, f"(p=>p&&p.hist==={mx})(window._dbgApp.pv4())", label="埋めた後の履歴を PREVIEW が見た")
    # 上限のまま本物の編集: 3D ビューでノーツを置く（履歴の数は 512 のまま）
    place_at(ed, 3, 2)
    t.eq(ed.js("window._dbgApp.state().undo"), mx, "置いても履歴の数は上限のまま（数だけでは変化が見えない）")
    p = _pv(ed, BASE, [], "上限の後に置いたノーツが PREVIEW に届く")
    t.eq(len(_pv_notes(p)), len(notes0) + 1, "PREVIEW のノーツが1個増える")
    # Ctrl+Z（取り消しの列が減り、やり直しの列が増える）
    ed.key("z", ctrl=True)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={len(notes0)}", label="Ctrl+Z でノーツが消える")
    p = _pv(ed, BASE, [], "Ctrl+Z が PREVIEW に届く")
    t.eq(_pv_notes(p), notes0, "PREVIEW のノーツが置く前に戻る")
    # 続けて2つ置く（1つ目で取り消しの列は上限へ戻り、2つ目は上限のまま積む）
    place_at(ed, 0, 0)
    p = _pv(ed, BASE, [], "1つ目（やり直しの列を捨てて上限へ）が PREVIEW に届く")
    t.eq(len(_pv_notes(p)), len(notes0) + 1, "1つ目")
    place_at(ed, 1, 1)
    t.eq((ed.js("window._dbgApp.state().undo"), ed.js("window._dbgApp.state().redo")), (mx, 0), "2つ目も上限のまま積む")
    p = _pv(ed, BASE, [], "2つ目（上限のまま）が PREVIEW に届く")
    t.eq(len(_pv_notes(p)), len(notes0) + 2, "2つ目")
    # 難易度の切り替えは履歴に積まない（数も一番上も変わらない）＝loadDiff の _pv4Hist=-1 の強制で作り直す
    switch_diff(ed, "Hard")
    t.eq((ed.js("window._dbgApp.state().undo"), ed.js("window._dbgApp.state().redo")), (mx, 0), "切り替えは履歴に積まない")
    p = _pv(ed, BASE, [], "上限のまま難易度を切り替えると PREVIEW も Hard になる")
    t.eq(_pv_notes(p), sorted(n["beat"] for n in ed.js("window._dbgApp.notes()")["notes"]), "PREVIEW のノーツが Hard の物")
    t.no_errors()
