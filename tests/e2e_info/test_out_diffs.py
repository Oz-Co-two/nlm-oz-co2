"""設定ノードの「書き出される難易度」（2026-12-17・前は難易度のチェック）。中身のある難易度が自動で光る表示で、押して選ぶ物ではない。
判定は書き出しと同じ 1 つ（exportDiffs）。保存には前の版のための値（設定ノードの data.diffs・graph.out.diffs）を今の中身から書く＝未保存・履歴には混ざらない。"""
import json
import sys
from pathlib import Path

for _d in ("_lib", "e2e_nle"):   # NLE の操作の部品（nle_helpers）も使う
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / _d))
from e2e_helpers import dirty, hover_3d, place_at, project, switch_diff   # noqa: E402
from info_helpers import center, hover_info, open_fixture, to_info, wait_until   # noqa: E402
from nle_helpers import clips, select   # noqa: E402

ROWS = "[...document.querySelectorAll('#infoWorld .iGrp[data-node=s1] .iDiff')]"
NONE = {"Easy": None, "Normal": None, "Hard": None, "Expert": None, "ExpertPlus": None}


def _shown(ed):
    """{難易度: None＝暗い／''＝光っている／'ノーツだけ' 等}"""
    return {d: (tag if on else None) for d, on, tag in ed.js(f"{ROWS}.map(e=>[e.dataset.d,e.classList.contains('on'),e.querySelector('em').textContent])")}


def _wait_shown(ed, want, label):
    w = {**NONE, **want}
    wait_until(ed, f"""(w=>{ROWS}.length===5&&{ROWS}.every(e=>e.classList.contains('on')===(w[e.dataset.d]!==null)
      &&e.querySelector('em').textContent===(w[e.dataset.d]||'')))({json.dumps(w)})""", label=f"{label}: {want}")


def _undo(ed):
    hover_3d(ed)
    ed.key("z", ctrl=True)


def _open(ed, pj):
    ed.js("(async()=>{ await window._dbg.rt.applyProject(%s); return true; })()" % json.dumps(pj))


def _only(pj, keep):
    """保存内容 pj から、keep {難易度の鍵: 残す種類} 以外の中身を消す（クリップは残す）"""
    for k, d in pj["difficulties"].items():
        for x in ("notes", "bombs", "walls", "arcs", "chains", "lights"):
            if keep.get(k) != x:
                d["lightEvents" if x == "lights" else x] = []
                for s in d["sections"]:
                    if x in s["content"]:
                        s["content"][x] = []
    return pj


def test_out_diffs_follow_edits(t):
    '''書き出される難易度: 中身のある難易度だけ光る。片方だけは「ノーツだけ」「ライトだけ」。INFO を出したままの配置・Undo・難易度の切り替え・開く・新規ですぐ合う。
    押しても変わらない。INFO を出していない間は書き換えず、INFO へ移った時に合っている'''
    ed = open_fixture(t, "rich")
    to_info(ed)
    _wait_shown(ed, {"Hard": "", "Expert": ""}, "素材 rich（両方の中身がある）")
    t.eq(ed.js(f"{ROWS}.map(e=>e.querySelector('input'))"), [None] * 5, "押して選ぶ物ではない")
    p = center(ed, "#infoWorld .iGrp[data-node=s1] .iDiff[data-d=Easy] span")
    ed.click(p["x"], p["y"])
    ed.wait(0.2)
    _wait_shown(ed, {"Hard": "", "Expert": ""}, "押しても変わらない")
    switch_diff(ed, "Easy")   # 空の難易度へ切り替えただけ
    _wait_shown(ed, {"Hard": "", "Expert": ""}, "空の難易度を開く")
    place_at(ed, 1, 1)
    _wait_shown(ed, {"Easy": "ノーツだけ", "Hard": "", "Expert": ""}, "Easy に 1 個置く")
    _undo(ed)
    _wait_shown(ed, {"Hard": "", "Expert": ""}, "Undo")
    # INFO を出していない間は計算しない（表示は前のまま）→ INFO へ移った時に合っている
    hover_info(ed)
    ed.key("Tab")
    wait_until(ed, "window._dbgApp.view()!=='info'", label="NLE への切替")
    switch_diff(ed, "Hard")
    select(ed, clips(ed, "n")[0])
    ed.key("x")
    wait_until(ed, "!window._dbgApp.nle().clips.some(c=>c.lk==='n')", label="ノーツのクリップの削除")
    ed.wait(0.6)
    t.eq(_shown(ed), {**NONE, "Hard": "", "Expert": ""}, "NLE を出している間は書き換えない")
    to_info(ed)
    t.eq(_shown(ed), {**NONE, "Hard": "ライトだけ", "Expert": ""}, "INFO へ移るとすぐ合っている")
    pj = _only(project(ed), {"expertstandard.dat": "walls"})
    _open(ed, pj)
    _wait_shown(ed, {"Expert": "ノーツだけ"}, "開く（壁だけ＝ノーツの側だけ）")
    ed.js("(async()=>{ await window._dbg.rt.applyProject(null); return true; })()")
    _wait_shown(ed, {}, "新規（全部空）")
    t.no_errors()


def test_out_diffs_link_kid(t):
    '''他の難易度のリンクの子も、親に 1 個置く・Undo するとすぐ合う（INFO を出したまま）'''
    ed = open_fixture(t, "rich")
    pj = _only(project(ed), {})
    for k, d in pj["difficulties"].items():
        s = next(s for s in d["sections"] if s["lk"] == "n")
        s.update(link="kx", len=16, label="link")
        if k == "hardstandard.dat":
            s["linkParent"] = True
    _open(ed, pj)
    t.eq(len([c for c in ed.js("window._dbgApp.links().clips") if c["link"]]), 2, "リンクした 2 つのクリップ")
    to_info(ed)
    _wait_shown(ed, {}, "空")
    place_at(ed, 1, 1)
    _wait_shown(ed, {"Hard": "ノーツだけ", "Expert": "ノーツだけ"}, "親（Hard）に置くと、子（Expert）も")
    _undo(ed)
    _wait_shown(ed, {}, "Undo")
    t.no_errors()


def _saved(pj):
    return pj["graph"]["out"].get("diffs"), {k: n["data"].get("diffs") for k, n in pj["infoGraph"]["nodes"].items() if n["t"] == "set"}


def test_out_diffs_saved_for_old_versions(t):
    '''保存: 前の版のための値（設定ノードの data.diffs と graph.out.diffs）は今の中身から書く。古い値のファイルを開いても未保存にならず、
    中身を足して Undo すればランプは消える。履歴の控え（INFO・NLE）にも入らない'''
    ed = open_fixture(t, "basic")
    pj = project(ed)
    t.eq(_saved(pj), ({"Hard": 1}, {"s1": {"Hard": 1}}), "ノーツのある Hard だけ（素材のファイルでは空だった）")
    for n in (pj["graph"]["out"], pj["infoGraph"]["nodes"]["s1"]["data"]):
        n["diffs"] = {"Easy": 1, "Expert": 0}   # 前の版で付けたチェック（中身とは合わない）
    ed.js("(async()=>{ await window._dbg.rt.applyOpenedProject(%s,{name:'t.nlmf'}); return 1; })()" % json.dumps(pj))
    wait_until(ed, "window._dbgApp.state().counts.notes===8", label="開く")
    to_info(ed)
    _wait_shown(ed, {"Hard": "ノーツだけ"}, "表示はファイルの値ではなく中身")
    ed.wait(0.8)
    t.eq(dirty(ed)["lamp"], False, "開いただけでは未保存にしない")
    t.eq(_saved(project(ed)), ({"Hard": 1}, {"s1": {"Hard": 1}}), "保存し直すと中身に合う")
    switch_diff(ed, "Easy")
    place_at(ed, 1, 1)
    _wait_shown(ed, {"Easy": "ノーツだけ", "Hard": "ノーツだけ"}, "Easy に置く")
    t.eq(_saved(project(ed))[0], {"Easy": 1, "Hard": 1}, "保存の値も増える")
    t.eq(ed.js("window._dbg.rt.dumpDomain('info').includes('diffs')||window._dbg.rt.dumpDomain('node').includes('\"diffs\"')"), False, "履歴の控えに入らない")
    _undo(ed)
    _wait_shown(ed, {"Hard": "ノーツだけ"}, "Undo")
    wait_until(ed, "!window._dbgApp.dirty().lamp", label="Undo で未保存のランプが消える")
    t.eq(_saved(project(ed))[0], {"Hard": 1}, "保存の値も戻る")
    t.no_errors()
