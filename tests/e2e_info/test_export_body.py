"""書き出せる条件＝中身（ノーツ・ボム・壁・アーク・チェーン・ライトのどれか）のある難易度が 1 つ以上（2026-12-17）。
片方だけ（ノーツだけ・ライトだけ）でも書き出せる・画面の判定（書き出しノードの一覧）と実際に書き出す難易度（collectExportDiffs）が食い違わない。
出力フォルダの選択だけをページ内で差し替え、あとは本物のマウス・キーで操作する。"""
import json
import sys
from pathlib import Path

for _d in ("_lib", "e2e_nle"):   # NLE の操作の部品（nle_helpers）も使う
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / _d))
from e2e_helpers import hover_3d, place_at, project, switch_diff   # noqa: E402
from info_helpers import (click_sel, hover_info, install_pickers, open_fixture, to_info, toast, type_text, undo, wait_until,   # noqa: E402
                          written_text)
from nle_helpers import clips, select, take_errors   # noqa: E402

OUT = "#infoWorld .iGrp[data-out=o1]"
BODY = "ノーツかライト（片方だけでも可）"
EMPTY = "ノーツもライトも入っていません（どちらか片方だけでも書き出せます）"
KINDS = ("notes", "bombs", "walls", "arcs", "chains", "lights")


def _rows(ed):
    """書き出しノードの一覧 {項目の名前: [印, 印の後の札]}"""
    rows = ed.js(f"""[...document.querySelectorAll('{OUT} .oChk > div')].map(d=>{{ const s=[...d.querySelectorAll('span')].map(x=>x.textContent);
      return [s.reduce((t,x)=>t.replace(x,''),d.textContent).trim(),s[0],s[1]||'']; }})""")
    return {n: [a, b] for n, a, b in rows}


def _wait_row(ed, name, mark):
    """一覧の項目の印が mark になるまで待つ（一覧は 0.4 秒ごとに描き直される）"""
    wait_until(ed, f"""(d=>d&&d.textContent.trim().startsWith('{mark}'))([...document.querySelectorAll('{OUT} .oChk > div')]
      .find(d=>d.textContent.includes('{name}')))""", label=f"一覧の「{name}」が{mark}")


def _wait_body(ed, ok):
    _wait_row(ed, BODY, "✓" if ok else "✕")


def _set_out(ed, folder="outt"):
    """出力フォルダ（偽物）を選び、フォルダ名を入れる"""
    install_pickers(ed)
    click_sel(ed, f"{OUT} .oPick", "出力フォルダを選択")
    wait_until(ed, "window._dbgApp.infoGraph().outs.o1.outDirName==='CustomLevels'", label="出力フォルダ")
    click_sel(ed, f"{OUT} .oName", "フォルダ名の入力欄")
    type_text(ed, folder)
    wait_until(ed, f"window._dbgApp.infoGraph().outs.o1.folderName==={json.dumps(folder)}", label="フォルダ名")
    _wait_row(ed, "フォルダー名", "✓")


def _export(ed, folder="outt"):
    """［カスタム曲書き出し］を押し、書かれた難易度 {ファイル名: JSON} を返す（Info.dat にある物だけ）"""
    info = f"CustomLevels/{folder}/Info.dat"
    ed.js(f"delete window.__fsw[{json.dumps(info)}]; true")
    click_sel(ed, "#iExport", "書き出しボタン")
    wait_until(ed, f"!!window.__fsw[{json.dumps(info)}]", timeout=20, label="Info.dat の書き出し")
    j = json.loads(written_text(ed, info))
    names = [d["_beatmapFilename"] for d in j["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"]]
    return {n: json.loads(written_text(ed, f"CustomLevels/{folder}/{n}")) for n in names}


def _to_nle(ed):
    hover_info(ed)
    ed.key("Tab")
    wait_until(ed, "window._dbgApp.view()!=='info'", label="NLE への切替")


def _delete_clip(ed, lk):
    """今の難易度のクリップ（ノーツ=n・ライト=l）をクリックで選んで X で消す"""
    select(ed, clips(ed, lk)[0])
    ed.key("x")
    wait_until(ed, f"!window._dbgApp.nle().clips.some(c=>c.lk==='{lk}')", label="クリップの削除")


def test_export_notes_only(t):
    '''ノーツだけの譜面（設定ノードの難易度には何も付けていない）: 一覧の「ノーツかライト」が✓・ライトとカバーは「無くても可」で、［カスタム曲書き出し］で書き出せる'''
    ed = open_fixture(t, "basic")   # Hard にノーツ 8 個だけ
    to_info(ed)
    _set_out(ed)
    _wait_body(ed, True)
    r = _rows(ed)
    t.eq(r[BODY], ["✓", "必須"], "ノーツだけでも✓")
    t.eq(r["ライト"], ["−", "無くても可"], "ライトは無くても書き出せると分かる")
    t.eq(r["カバー画像"], ["−", "無くても可"], "カバー画像も")
    t.eq([n for n, v in r.items() if v[0] == "✕"], [], "足りない必須の物は無い")
    dats = _export(ed)
    t.eq({k: (len(v["colorNotes"]), len(v["basicBeatmapEvents"])) for k, v in dats.items()}, {"HardStandard.dat": (8, 0)}, "書き出した難易度（ノーツ, ライト）")
    t.no_errors()


def test_export_lights_only_and_empty(t):
    '''Hard＝ライトだけ・Expert＝ノーツだけにしても両方書き出される→両方とも空にすると、一覧が✕・片方だけで良いと分かる文で止まり何も書かない→Undo でまた書き出せる'''
    ed = open_fixture(t, "rich")
    _delete_clip(ed, "n")
    switch_diff(ed, "Expert")
    _delete_clip(ed, "l")
    to_info(ed)
    _set_out(ed)
    _wait_body(ed, True)
    dats = _export(ed)
    t.eq({k: (len(v["colorNotes"]) > 0, len(v["basicBeatmapEvents"])) for k, v in dats.items()},
         {"HardStandard.dat": (False, 3), "ExpertStandard.dat": (True, 0)}, "書き出した難易度（ノーツがあるか, ライトの数）")
    _to_nle(ed)
    _delete_clip(ed, "n")
    switch_diff(ed, "Hard")
    to_info(ed)
    t.eq(list(_export(ed)), ["HardStandard.dat"], "Expert を空にすると Hard だけ（ライトだけ）")
    _to_nle(ed)
    _delete_clip(ed, "l")
    to_info(ed)
    _wait_body(ed, False)
    ed.js("delete window.__fsw['CustomLevels/outt/Info.dat']; document.getElementById('errToast').style.display='none'; true")
    click_sel(ed, "#iExport", "書き出しボタン")
    wait_until(ed, "document.getElementById('errToast').style.display!=='none'", label="止めた理由")
    t.eq(toast(ed), "⚠ " + EMPTY, "止めた理由")
    t.eq(ed.js("!!window.__fsw['CustomLevels/outt/Info.dat']"), False, "何も書かない")
    t.eq(ed.js("window._dbgApp.mapCheckInput().then(r=>r.error)"),
         "チェックする中身がありません。ノーツかライトを置いてからもう一度チェックしてください（どちらか片方だけでもチェックできます）", "譜面チェックの文")
    undo(ed)
    _wait_body(ed, True)
    t.eq({k: len(v["basicBeatmapEvents"]) for k, v in _export(ed).items()}, {"HardStandard.dat": 3}, "Undo で戻したライトだけで書き出せる")
    take_errors(ed, EMPTY)   # 意図して出した知らせ（showErr は console.error にも出る）
    t.no_errors()


def test_export_body_matches_export(t):
    '''中身が1種類だけ（ノーツ・ボム・壁・アーク・チェーン・ライトのどれか）でも✓・空なら✕。どれも、実際に書き出す難易度があるかと一致する（今の難易度・開いていない難易度とも）'''
    ed = open_fixture(t, "rich")
    to_info(ed)
    base = project(ed)
    got, want = {}, {}
    for cur, other in (("ExpertStandard.dat", "hardstandard.dat"), ("HardStandard.dat", "expertstandard.dat")):   # 中身を残す Expert を開いている／いない
        for kind in KINDS + (None,):
            pj = json.loads(json.dumps(base))
            pj["current"] = cur
            for k, d in pj["difficulties"].items():
                keep = kind if k == "expertstandard.dat" else None
                for x in KINDS:   # 開いていない難易度は並びの配列を、開いている難易度はクリップの中身を読む＝両方をそろえる
                    if x != keep:
                        d["lightEvents" if x == "lights" else x] = []
                for s in d["sections"]:
                    s["content"] = {x: (v if x == keep else []) for x, v in s["content"].items()}
            ed.js("(async()=>{ await window._dbg.rt.applyProject(%s); return true; })()" % json.dumps(pj))
            key = f"{kind}（{cur} を開いている）"
            got[key] = ed.js(f"window._dbg.rt.exportReadiness().find(r=>r.label==={json.dumps(BODY)}).ok")
            want[key] = ed.js("window._dbgApp.mapCheckInput().then(r=>!r.error&&r.diffs.map(d=>d.difficulty).join()==='Expert')")   # 書き出しと同じ collectExportDiffs
            t.eq(want[key], kind is not None, f"{key}: 実際に書き出す難易度")
    t.eq(got, want, "一覧の✓と、実際に書き出す難易度の有無")
    t.no_errors()


def test_export_body_live_edit(t):
    '''今開いている難易度の、まだ退避していない編集も見る: INFO を出したまま 3D で 1 個置くと✓・消すと✕'''
    ed = open_fixture(t, "basic")
    _delete_clip(ed, "n")
    to_info(ed)
    _wait_body(ed, False)
    place_at(ed, 1, 1)
    _wait_body(ed, True)
    hover_3d(ed)
    ed.key("z", ctrl=True)
    _wait_body(ed, False)
    t.no_errors()
