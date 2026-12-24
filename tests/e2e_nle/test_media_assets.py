"""アセット（クリップを .nlmclip で残し、MEDIA から別の所へ置く）の中身が変わらない・失われないことの確かめ。

保存・一覧・改名・削除の基本の操作は test_media.py。ここは「保存した物と置いた物が同じか」「ほかのアセットを巻き込まないか」
「壊れた・細工したファイルを置いてもプロジェクトが壊れないか」を見る（受け取った .nlmclip の中身は信用しない）。
アセットの保存先は一時フォルダ（tools/cdp.py の NLM_DATA_DIR）。書いた物は各テストの頭の clear_assets で消す。"""
import json

from e2e_helpers import project, wait_until
from nle_helpers import (asset_dir, clear_assets, clip_xy, clips, delete_asset, drag_media, export_dat, lane_h, lane_y, lib_item_xy, lib_items, library_cat,
                         library_cat_xy, menu, nle, nle_mouse, open_nle, redo, scr, show_lane, take_errors, undo)


def _files(ed):
    return sorted(p.relative_to(asset_dir(ed)).as_posix() for p in asset_dir(ed).rglob("*.nlmclip"))


def _write(ed, rel, data):
    """アセットのファイルを直接置く（エクスプローラーで asset/ へ入れた・人から受け取った物の代わり）"""
    p = asset_dir(ed) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _save(ed, clip):
    """クリップの右クリック「アセットへ保存」→ファイルができて一覧に出るまで待つ。増えたファイルの名前を返す"""
    f0, n0 = _files(ed), len(lib_items(ed))
    menu(ed, *clip_xy(ed, clip), "アセットへ保存")
    wait_until(ed, f"document.querySelectorAll('#libGrid .libItem').length==={n0 + 1}", label="保存した物が一覧に出る")
    new = [f for f in _files(ed) if f not in f0]
    assert len(new) == 1, f"保存で増えたファイル: {new}"
    return new[0]


def _drop(ed, name, beat, lk="n", track=0, before_drop=None):
    """MEDIA の項目を拍 beat のレーンへドラッグして落とし、置かれたクリップを返す"""
    ids = {c["id"] for c in clips(ed)}
    drag_media(ed, name, scr(ed, beat)["x"], lane_y(ed, lk, track), before_drop=before_drop)
    wait_until(ed, f"window._dbgApp.nle().clips.length==={len(ids) + 1}", label=f"「{name}」を置く")
    return next(c for c in clips(ed) if c["id"] not in ids)


DAT_KEYS = ("colorNotes", "bombNotes", "obstacles", "sliders", "burstSliders", "basicBeatmapEvents", "colorBoostBeatmapEvents")


def _dat(ed, b0, b1, diff="Hard"):
    """書き出した .dat の物のうち拍 b0〜b1 の物を、拍だけ b0 からの拍に直して種類ごとに返す（並び順は問わない形＝文字にして並べる）"""
    d, out = export_dat(ed)[f"{diff}Standard.dat"], {}
    rel = lambda v: int(v) if v == int(v) else v   # 4.0 と 4 を同じ文字にする
    for k in DAT_KEYS:
        rows = [{**e, **{f: rel(round(e[f] - b0, 6)) for f in ("b", "tb") if f in e}} for e in d.get(k) or [] if b0 <= e["b"] < b1]
        out[k] = sorted(json.dumps(e, sort_keys=True, ensure_ascii=False) for e in rows)
    return out


def _num(dat):
    return {k: len(v) for k, v in dat.items() if v}


# 全部の種類・標準外の項目・3連符の拍・頭ちょうどとトリムで隠れた物を含む中身（保存の形＝項目の並びは editor-app.js の _ENC。最後の辞書が raw の標準外の項目）
_T = 1 / 3
FULL_NOTES = {
    "notes": [[d, d % 4, d % 3, d % 2, d, None, {"a": a}] for d, a in enumerate((0, 15, -15, 45, 30, 0, 5, 0, 0))]   # 全部の向き（8＝ドット）と角度のずらし
    + [[9 + _T, 0, 0, 0, 1, None, {"a": 0}], [9 + 2 * _T, 3, 0, 1, 0, None, {"a": 0}], [10 + 1 / 6, 1, 0, 0, 0, None, {"a": 0}],
       [11, 1, 1, 0, 1, None, {"a": 0, "customData": {"color": [1, 0.5, 0, 1], "track": "t<1>", "coordinates": [-1.5, 0.25]}}],
       [-1, 0, 0, 0, 1, None, {"a": 0}], [13.5, 2, 0, 1, 1, None, {"a": 0}]],   # 左・右のトリムで隠れた物
    "bombs": [[0, 3, 0, None, {"customData": {"color": [0, 1, 0]}}], [4.5, 0, 0, None]],
    "walls": [[0, -1, 0, 12, 1, 5, None], [7 + _T, 3, 2, _T, 1, 3, None, {"customData": {"size": [1, 2, 3]}}]],
    "arcs": [[2, 0, 1, 0, 1, 1.25, 4 + _T, 2, 2, 0, 0.75, 1, None], [8, 1, 2, 0, 8, 1, 12, 3, 2, 8, 1, 2, None, {"customData": {"color": [1, 1, 0]}}]],
    "chains": [[5.25, 0, 1, 2, 1, 5.5, 1, 0, 5, 0.8, None], [10.5, 1, 2, 2, 1, 10.5 + _T, 3, 0, 8, 1.2, None, {"customData": {"x": 1}}]]}
FULL_LIGHTS = {"lights": [[k * 0.125, et, i, (1, 0.5, 0.25, 0.8)[k % 4], None] for k, (et, i) in enumerate(
    [(et, i) for et in (0, 1, 2, 3, 4) for i in (0, 1, 5, 7, 9, 12)] + [(8, 0), (9, 0), (12, 3), (13, 5), (6, 1), (7, 2), (10, 1), (11, 4)])]
    + [[_T, 5, 1, 1, None], [2 + 2 * _T, 5, 0, 1, None, {"customData": {"z": 1}}],   # 色のブースト（種類 5）
       [5 + _T, 0, 5, 1, None, {"customData": {"color": [0.25, 0.5, 0.75, 1]}}],      # Chroma の色
       [6, 12, 7, 1, None, {"customData": {"lockRotation": True, "preciseSpeed": 3.5}}], [7, 8, 0, 1, None, {"customData": {"rotation": 90, "step": 5}}],
       [8, 4, 5, 1, None, {"customData": {"lightID": [1, 2, 3]}}], [12.5, 0, 1, 1, None]]}   # 最後＝右のトリムで隠れた物


def _project(ed, secs, **top):
    """rich の曲のプロジェクトを、Hard のクリップだけ secs にして開く（保存の形のまま・Expert は空）"""
    from pathlib import Path
    pj = json.loads((Path(__file__).resolve().parents[2] / "tools" / "fixtures" / "rich.nlmf").read_text(encoding="utf-8"))
    for k, d in pj["difficulties"].items():
        d.update({a: [] for a in ("notes", "bombs", "walls", "arcs", "chains", "lightEvents")}, sections=secs if k == "hardstandard.dat" else [])
    pj.update(top)
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(pj, ensure_ascii=False)}); return true; }})()")
    wait_until(ed, f"window._dbgApp.nle().clips.length==={len(secs)}", label="プロジェクトを開く")


def test_asset_roundtrip_to_other_project(t):
    '''保存→BPM とテンポの違う別のプロジェクトへ置く→書き出し: 全部の種類・向き・角度・標準外の項目（Chroma 等）・3連符の拍・ライトの明るさ・
    ブーストが1つも変わらない。隠した物は隠れたまま・元の曲だけの印（リンク・NJS の変化など）は付いてこない。Undo／Redo・保存して開き直しても同じ。
    置いた物を直しても、アセットは変わらない'''
    ed = t.ed
    clear_assets(ed)
    ed = open_nle(t, "rich")
    sec = lambda i, beat, lk, label, content, ln=12, tr=0, **k: {"id": i, "beat": beat, "track": tr, "lk": lk, "col": 0, "label": label, "len": ln,
                                                               "kind": "sheet", "content": content, **k}
    marks = {"colHex": "#12ab34", "srcLbx": 7, "srcNjs": [[4, 0, 0, 2]], "srcLabel": "Hard mode", "srcTp": {"b": 120, "f": [[0, 120]], "t": [[0, 150]]}}
    _project(ed, [sec("a1", 4, "n", "全部のノーツ", FULL_NOTES, link="L1", linkParent=True, **marks), sec("a2", 4, "l", "全部のライト", FULL_LIGHTS),
                  sec("a3", 4, "n", "全部のノーツ", FULL_NOTES, tr=1, link="L1")])
    menu(ed, *clip_xy(ed, next(c for c in clips(ed, "n") if c["track"] == 1)), "クリップを削除")   # リンクの子を消す＝比べる書き出しを1つ分にする
    wait_until(ed, "window._dbgApp.nle().clips.length===2", label="子の削除")
    want = _dat(ed, 4, 16)
    t.eq(_num(want), {"colorNotes": 13 + 2, "bombNotes": 2, "obstacles": 2, "sliders": 2, "burstSliders": 2, "basicBeatmapEvents": 38 + 4,
                      "colorBoostBeatmapEvents": 2}, "前提: 元の書き出しに全部ある（チェーンの頭の2個を含む・隠した物は出ない）")
    for c in clips(ed):
        _save(ed, c)
    _project(ed, [], bpm=93.5, tempoParts=[{"beat": 0, "bpm": 180}, {"beat": 12, "bpm": 77.7}])
    a, b = _drop(ed, "全部のノーツ", 8.5), _drop(ed, "全部のライト", 8.5, "l")
    t.eq([(c["beat"], c["len"], c["label"]) for c in (a, b)], [(8.5, 12, "全部のノーツ"), (8.5, 12, "全部のライト")], "落とした拍・元の長さ・名前")
    t.eq(_dat(ed, 8.5, 20.5), want, "別のプロジェクトでも、書き出す物が全部同じ")
    secs = project(ed)["difficulties"]["hardstandard.dat"]["sections"]
    t.eq([sorted(set(s) - {"id", "beat", "track", "lk", "col", "label", "len", "kind", "content"}) for s in secs], [[], []], "元の曲だけの印は付いてこない")
    y = lane_y(ed, "n", a["track"])   # 置いた方の左端を2拍トリムする（中身の拍が書き換わる）
    ed.drag(scr(ed, 8.5)["x"] + 1, y, scr(ed, 10.5)["x"], y, steps=12)
    wait_until(ed, "window._dbgApp.nle().clips.find(c=>c.lk==='n').beat===10.5", label="左端のトリム")
    _drop(ed, "全部のノーツ", 20.5)
    lights = {k: want[k] for k in ("basicBeatmapEvents", "colorBoostBeatmapEvents")}   # ライトは 8.5 にだけ置いた
    t.eq({**_dat(ed, 20.5, 32.5), **lights}, want, "もう一度置くと元の中身（置いた物を直してもアセットは変わらない）")
    nle_mouse(ed)
    undo(ed); undo(ed)
    wait_until(ed, "(c=>c.length===2&&c.find(x=>x.lk==='n').beat===8.5)(window._dbgApp.nle().clips)", label="Undo 2回で、トリムの前へ")
    t.eq(_dat(ed, 8.5, 20.5), want, "Undo で戻した物も同じ")
    redo(ed); redo(ed)
    wait_until(ed, "window._dbgApp.nle().clips.length===3", label="Redo 2回")
    ed.js("(async()=>{ const rt=window._dbg.rt; await rt.applyProject(JSON.parse(rt.buildProjectText())); return true; })()")
    t.eq({**_dat(ed, 20.5, 32.5), **lights}, want, "Redo して、保存して開き直しても同じ")
    t.no_errors()


def test_asset_keeps_length_and_trim(t):
    '''右端をトリムして長さ7拍にしたクリップを保存して置くと、長さは7拍のまま・隠した物は出てこない（以前は4拍単位の8拍に伸び、隠したボムが
    3D と書き出しに出た）。すぐ後ろへ続けて置ける（同じレーン）。1拍より短い部品も同じ'''
    ed = t.ed
    clear_assets(ed)
    ed = open_nle(t, "rich")
    src = clips(ed, "n")[0]
    y = lane_y(ed, "n", src["track"])
    ed.drag(scr(ed, 16)["x"] - 1, y, scr(ed, 7)["x"], y, steps=12)
    wait_until(ed, "window._dbgApp.nle().clips.find(c=>c.lk==='n').len===7", label="右端のトリム")
    src = clips(ed, "n")[0]
    want = _dat(ed, 0, 16)
    t.eq((_num(want)["colorNotes"], "bombNotes" in _num(want)), (5, False), "前提: 拍7からの物（ボム等）は隠れて書き出されない")
    want["basicBeatmapEvents"] = []   # ライトは別のクリップ
    _save(ed, src)
    a = _drop(ed, src["label"], 20)
    t.eq((a["beat"], a["len"], a["track"]), (20, 7, 0), "長さは保存したクリップのまま・落としたレーン（Notes 3）に入る")
    t.eq(_dat(ed, 20, 36), want, "書き出す物は保存したクリップと同じ（隠した物は出てこない）")
    t.eq(a["n"], src["n"], "隠した物は中に残る（右端を伸ばせば出せる）")
    b = _drop(ed, src["label"], 27)
    t.eq((b["beat"], b["track"]), (27, a["track"]), "すぐ後ろの同じレーンに続けて置ける")
    # 1拍より短い部品（ファイルに長さ0.5）
    _write(ed, "短い.nlmclip", {"nlmClip": 1, "type": "notes", "name": "短い", "len": 0.5, "content": {"notes": [
        {"kind": "note", "beat": x, "x": 1, "y": 0, "c": 0, "d": 1, "raw": None} for x in (0, 0.25, 0.75)]}})
    ed = open_nle(t, "basic")
    c = _drop(ed, "短い", 20)
    t.eq((c["len"], _num(_dat(ed, 20, 24))), (0.5, {"colorNotes": 2}), "長さ0.5拍のまま・その外の物は隠れたまま")
    t.no_errors()


def test_asset_save_twice_quickly(t):
    '''一覧の読み直しが終わる前に続けて2回保存しても、MEDIA に同じ物が重ならない（以前は読み直しが2つ同時に足して、何個も並んだ）'''
    ed = t.ed
    clear_assets(ed)
    for i in range(6):
        _write(ed, f"型{i}.nlmclip", {"nlmClip": 1, "type": "notes", "name": f"型{i}", "len": 4, "content": {}})
    ed = open_nle(t, "rich")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===6", label="起動時の読み込み")
    # アセットの読み込みを1つ 40ms 遅らせる（数が多い時・遅い PC の代わり）＝1回目の読み直しの途中で2回目の保存が来る
    ed.js("""(()=>{ const of=window.fetch; window.fetch=async function(u){ const r=await of.apply(this,arguments);
      if(String(u).startsWith('asset/')) await new Promise(ok=>setTimeout(ok,40)); return r; }; return true; })()""")
    nc, lc = clips(ed, "n")[0], clips(ed, "l")[0]
    menu(ed, *clip_xy(ed, nc), "アセットへ保存")
    menu(ed, *clip_xy(ed, lc), "アセットへ保存")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length>=8", label="2つとも一覧に出る")
    ed.wait(0.6)   # 遅れて終わる方の読み直しも待つ
    t.eq((len(_files(ed)), len(lib_items(ed))), (8, 8), "ファイルの数と一覧の数が同じ")
    t.no_errors()


def test_asset_broken_file(t):
    '''壊れた・細工した .nlmclip: 読めないファイルは飛ばして残りは出る・名前は文字のまま出る（HTML として動かない）・数でない値は既定の値にして
    置け、置いた後に保存して開き直せる（以前はアークの尾の拍が文字だと、保存したプロジェクトが開けなくなった）'''
    ed = t.ed
    clear_assets(ed)
    n = lambda **k: {**{"kind": "note", "beat": 0, "x": 1, "y": 0, "c": 0, "d": 1, "raw": None}, **k}
    for i, s in enumerate(("{壊れた", "", "null", "[1]", '{"name":"印なし"}')):
        _write(ed, f"読めない{i}.nlmclip", s)
    evil = "<img src=x onerror=window.__xss=1>"
    _write(ed, "細工.nlmclip", {"nlmClip": 1, "type": "notes", "name": evil, "len": 4, "content": {
        "notes": [None, 5, n(beat="1"), n(beat=1, x="<b>", kind=evil), n(beat=2, x=2, raw={"a": 15, "customData": {"z": 1}}), n(beat=3, raw="abc")],
        "bombs": "x", "walls": [{"beat": 1, "x": 0, "y": 0, "dur": "x", "w": 1, "h": 5}],
        "arcs": [{"b": 0, "c": 0, "x": 0, "y": 0, "d": 1, "tb": "x", "tx": 1, "ty": 0, "mu": "y"}],
        "chains": [{"b": 2, "c": 1, "x": 3, "y": 2, "d": 1, "tb": 2.5, "tx": 3, "ty": 0, "sc": 1e9, "s": 1}]}})
    _write(ed, "名前が変.nlmclip", {"nlmClip": 1, "type": "light", "name": {"a": 1}, "len": "x", "content": {
        "lights": [{"beat": 0, "et": 1, "i": 5, "f": 1, "raw": None}, {"beat": "a", "et": "b", "i": "c", "f": None}]}})
    ed = open_nle(t, "basic")
    t.eq(sorted(lib_items(ed)), sorted([evil, "名前が変"]), "読めないファイルは飛ばす・名前が文字でない物はファイルの名前で出す")
    _drop(ed, evil, 20)
    _drop(ed, "名前が変", 20, "l")
    note = lambda **k: json.dumps({**{"a": 0, "b": 0, "c": 0, "d": 1, "x": 1, "y": 0}, **k}, sort_keys=True)
    want = {"colorNotes": sorted([note(), note(b=1, x=0), note(b=2, x=2, a=15, customData={"z": 1}), note(b=3), note(b=2, c=1, x=3, y=2)]),   # 最後はチェーンの頭
            "obstacles": ['{"b": 1, "d": 0, "h": 5, "w": 1, "x": 0, "y": 0}'],
            "sliders": ['{"b": 0, "c": 0, "d": 1, "m": 0, "mu": 1, "tb": 0, "tc": 1, "tmu": 1, "tx": 1, "ty": 0, "x": 0, "y": 0}'],
            "burstSliders": ['{"b": 2, "c": 1, "d": 1, "s": 1, "sc": 4, "tb": 2.5, "tx": 3, "ty": 0, "x": 3, "y": 2}'],
            "basicBeatmapEvents": sorted(['{"b": 0, "et": 1, "f": 1, "i": 5}', '{"b": 0, "et": 0, "f": 1, "i": 0}'])}
    got = _dat(ed, 20, 24)
    t.eq({k: v for k, v in got.items() if v}, want, "読める値はそのまま・数でない値は既定の値で書き出す")
    t.ok(not ed.js("window.__xss"), "名前の HTML は動かない")
    ed.js("(async()=>{ const rt=window._dbg.rt; await rt.applyProject(JSON.parse(rt.buildProjectText())); return true; })()")
    t.eq(_dat(ed, 20, 24), got, "保存して開き直しても同じ")
    t.no_errors()


def _clip_file(name, *beats):
    """ノーツだけの小さなアセットの中身"""
    return {"nlmClip": 1, "type": "notes", "name": name, "len": 4, "content": {"notes": [
        {"kind": "note", "beat": b, "x": 1, "y": 0, "c": 0, "d": 1, "raw": None} for b in (beats or (0,))]}}


def _rename(ed, old, new):
    """MEDIA の右クリック「名前を変更」で名前を打って Enter"""
    menu(ed, *lib_item_xy(ed, old), "名前を変更")
    wait_until(ed, "document.activeElement&&document.activeElement.closest&&!!document.activeElement.closest('#libGrid')", label="名前の入力欄")
    ed.key("a", ctrl=True)
    ed.call("Input.insertText", text=new)
    ed.key("Enter")


def test_asset_in_subfolder(t):
    '''asset/ の中のフォルダに分けたアセット: 置ける・改名と削除はその1つだけに効く（以前は、直下にある同じファイル名の別のアセットが消えた）'''
    import shutil
    ed = t.ed
    clear_assets(ed)
    _write(ed, "同じ.nlmclip", _clip_file("直下"))
    _write(ed, "歌 #1/同じ.nlmclip", _clip_file("中", 0, 1))
    _write(ed, "歌 #1/別.nlmclip", _clip_file("中の別"))
    try:
        ed = open_nle(t, "basic")
        wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===3", label="サブフォルダの中も出る")
        t.eq(_drop(ed, "中", 20)["n"]["notes"], 2, "サブフォルダの中のアセットを置ける")
        _rename(ed, "中の別", "変えた")
        wait_until(ed, "document.getElementById('errToast').textContent.includes('変更しました')", label="改名")
        t.eq(_files(ed), sorted(["同じ.nlmclip", "歌 #1/同じ.nlmclip", "歌 #1/変えた.nlmclip"]), "同じフォルダの中で名前が変わる")
        delete_asset(ed, "中")
        wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===2", label="削除")
        t.eq(_files(ed), sorted(["同じ.nlmclip", "歌 #1/変えた.nlmclip"]), "選んだ1つだけが消え、直下の同じ名前のファイルは残る")
        t.eq(sorted(lib_items(ed)), sorted(["直下", "変えた"]), "一覧も同じ")
        t.no_errors()
    finally:
        shutil.rmtree(asset_dir(ed) / "歌 #1", ignore_errors=True)


def test_asset_rename_refused(t):
    '''同じ名前のアセットがある時の改名は断り、表示も元の名前に戻る（以前は新しい名前のまま見えていた）。大文字・小文字だけなら変えられる。
    NLM の外で消した物を改名しようとすると知らせて、一覧からも消える'''
    ed = t.ed
    clear_assets(ed)
    _write(ed, "abc.nlmclip", _clip_file("abc"))
    _write(ed, "xyz.nlmclip", _clip_file("xyz"))
    ed = open_nle(t, "basic")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===2", label="一覧")
    _rename(ed, "xyz", "abc")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('同名のクリップ')", label="断る")
    t.eq((lib_items(ed), _files(ed)), (["abc", "xyz"], ["abc.nlmclip", "xyz.nlmclip"]), "表示もファイルも元のまま")
    t.eq(take_errors(ed, "同名のクリップ"), 1, "知らせ")
    _rename(ed, "abc", "ABC")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('変更しました')", label="大文字だけの改名")
    t.eq((lib_items(ed), sorted(_files(ed))), (["ABC", "xyz"], ["ABC.nlmclip", "xyz.nlmclip"]), "大文字・小文字だけの改名")
    (asset_dir(ed) / "xyz.nlmclip").unlink()
    _rename(ed, "xyz", "新しい名前")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===1", label="無くなった物は一覧からも消える")
    t.eq(take_errors(ed, "見つかりません"), 1, "見つからない知らせ")
    t.eq((lib_items(ed), _files(ed)), (["ABC"], ["ABC.nlmclip"]), "残りはそのまま")
    t.no_errors()


def test_asset_drop_on_info(t):
    '''アセットを INFO へ落とすと、レーンへ置く案内が出るだけで何も作らない（以前は、クリップの名前を曲名にした「曲情報」のノードができた）'''
    ed = t.ed
    clear_assets(ed)
    _write(ed, "型.nlmclip", _clip_file("型"))
    ed = open_nle(t, "rich")
    s = scr(ed)
    for _ in range(5):   # NLE の上の Tab を INFO になるまで（NLE → 打点 → INFO と回る・読み込みの直後は効かないことがある）
        ed.move(s["left"] + s["gut"] + 4, s["marker"] - 4)
        ed.key("Tab")
        ed.wait(0.3)
        if ed.js("window._dbgApp.view()") == "info":
            break
    wait_until(ed, "window._dbgApp.view()==='info'", label="INFO への切り替え")
    g0, undo0 = ed.js("window._dbgApp.infoGraph()"), ed.js("window._dbgApp.state().undo")
    x, y = ed.js("(()=>{const r=document.getElementById('inspcol').getBoundingClientRect();return [r.left+r.width*0.8,r.top+r.height*0.7]})()")
    drag_media(ed, "型", x, y)
    wait_until(ed, "document.getElementById('errToast').textContent.includes('NOTES レーンへ')", label="案内")
    t.eq((ed.js("window._dbgApp.infoGraph()"), ed.js("window._dbgApp.state().undo")), (g0, undo0), "ノードも履歴も増えない")
    t.eq(take_errors(ed, "NOTES"), 1, "案内は1回")
    t.no_errors()


def test_asset_save_empty_clip(t):
    '''空のクリップは保存せずに知らせる（以前は「保存しました」と出て一覧にも並ぶのに、置こうとすると「空です」で置けなかった）'''
    ed = t.ed
    clear_assets(ed)
    ed = open_nle(t, "basic")
    menu(ed, scr(ed, 20)["x"], lane_y(ed, "n", 1), "空のクリップを作成")
    wait_until(ed, "window._dbgApp.nle().clips.length===2", label="空のクリップ")
    c = next(c for c in clips(ed, "n") if c["beat"] == 20)
    menu(ed, *clip_xy(ed, c), "アセットへ保存")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('このクリップは空です')", label="空の知らせ")
    ed.wait(0.3)
    t.eq((_files(ed), lib_items(ed)), ([], []), "ファイルも一覧も増えない")
    t.eq(take_errors(ed, "空です"), 1, "知らせは1回")
    t.no_errors()


def test_asset_samples(t):
    '''初めから入っている見本（今までの版が保存した形のファイル）が、ファイルのとおりに置ける'''
    from pathlib import Path
    ed = t.ed
    clear_assets(ed)
    files = sorted((Path(__file__).resolve().parents[2] / "asset").glob("*.nlmclip"))
    t.ok(files, "見本がある")
    for p in files:
        _write(ed, p.name, p.read_text(encoding="utf-8"))
    ed = open_nle(t, "basic")
    for p in files:
        d = json.loads(p.read_text(encoding="utf-8"))
        c = _drop(ed, d["name"], 20)
        t.eq((c["len"], c["n"]["notes"]), (d["len"], len(d["content"]["notes"])), f"{p.stem}: 長さとノーツの数")
        want = sorted([n["beat"] + 20, n["x"], n["y"], n["c"], n["d"]] for n in d["content"]["notes"])
        t.eq(sorted([n["beat"], n["x"], n["y"], n["c"], n["d"]] for n in ed.js("window._dbgApp.notes().notes") if n["beat"] >= 20), want, f"{p.stem}: 拍・位置・色・向き")
        nle_mouse(ed)
        undo(ed)
        wait_until(ed, "window._dbgApp.nle().clips.length===1", label="Undo")
    t.no_errors()


# ---- 一覧の見え方（2026-12-17）: 小さな絵・個数・長さ ----
def _n(beat, x=1, y=0, c=0, d=1, **k):
    return {"kind": "note", "beat": beat, "x": x, "y": y, "c": c, "d": d, "raw": None, **k}


def _asset(name, typ="notes", ln=4, **content):
    return {"nlmClip": 1, "type": typ, "name": name, "len": ln, "content": content}


# カードの絵（canvas の画素を文字にした物）・枠の色・名前の下の文・ツールチップ
_CARDS_JS = """(()=>Object.fromEntries([...document.querySelectorAll('#libGrid .libItem')].filter(e=>e.style.display!=='none').map(e=>{ const c=e.querySelector('canvas');
  return [e.querySelector('.libName').textContent,{pic:c?c.toDataURL():'',px:c?c.width:0,edge:getComputedStyle(e.querySelector('.libThumb')).borderTopColor,
    meta:[...e.querySelectorAll('.libMeta span')].map(s=>s.textContent),tip:e.title}]; })))()"""


def _cards(ed, n):
    """見えているカードの絵が全部描けるまで待って返す（{名前: …}）"""
    wait_until(ed, f"document.querySelectorAll('#libGrid .libItem').length==={n}&&window._dbgApp.assets().thumbs.waiting===0"
                   f"&&[...document.querySelectorAll('#libGrid .libItem')].every(e=>e.querySelector('canvas,svg'))", label="カードの絵")
    return ed.js(_CARDS_JS)


def test_asset_cards_show_contents(t):
    '''一覧のカードで中身を見分けられる: 拍・列・色・向き・種類のどれか1つが違えば違う絵、名前だけが違えば同じ絵。ノーツは紫・ライトは黄色の枠。
    名前の下に個数（NLE のクリップの見出しと同じ数え方）と長さ・ツールチップに内わけ。トリムで隠れた物は数えず、絵にも出ない'''
    ed = t.ed
    clear_assets(ed)
    base = [_n(0), _n(1, 2, 0, 1), _n(2), _n(3, 2, 0, 1)]
    vary = lambda **k: [{**base[0], **k}] + base[1:]
    li = lambda *e: [{"beat": b, "et": et, "i": i, "f": f, "raw": raw} for b, et, i, f, raw in e]
    red = (0, 4, 5, 1, None)
    files = {
        "元": _asset("元", notes=base), "元と同じ": _asset("元と同じ", notes=base), "拍": _asset("拍", notes=base[:1] + [_n(1.5, 2, 0, 1)] + base[2:]),
        "列": _asset("列", notes=vary(x=0)), "段": _asset("段", notes=vary(y=2)), "色": _asset("色", notes=vary(c=1)), "向き": _asset("向き", notes=vary(d=0)), "ドット": _asset("ドット", notes=vary(d=8)),
        "隠れた物あり": _asset("隠れた物あり", notes=base + [_n(-1, 3), _n(4, 0), _n(9, 0)]),
        "全部の種類": _asset("全部の種類", notes=base[:2], bombs=[{"kind": "bomb", "beat": 2, "x": 0, "y": 0, "raw": None}],
                        walls=[{"kind": "wall", "beat": 2, "x": 3, "y": 0, "dur": 1, "w": 1, "h": 5, "raw": None}],
                        arcs=[{"b": 0, "c": 0, "x": 1, "y": 0, "d": 0, "tb": 2, "tx": 0, "ty": 2, "tc": 1, "raw": None}],
                        chains=[{"b": 3, "c": 1, "x": 2, "y": 2, "d": 1, "tb": 3.5, "tx": 2, "ty": 0, "raw": None}]),
        "壁だけ": _asset("壁だけ", ln=0.5, walls=[{"kind": "wall", "beat": 0, "x": 0, "y": 0, "dur": 1, "w": 2, "h": 5, "raw": None}]),
        "赤": _asset("赤", "light", 8, lights=li(red)), "青": _asset("青", "light", 8, lights=li((0, 4, 1, 1, None))), "消灯つき": _asset("消灯つき", "light", 8, lights=li(red, (4, 4, 0, 1, None))),
        "別のレーン": _asset("別のレーン", "light", 8, lights=li(red, (4, 1, 5, 1, None))), "暗い赤": _asset("暗い赤", "light", 8, lights=li((0, 4, 5, 0.2, None))),
        "Chroma": _asset("Chroma", "light", 8, lights=li((0, 4, 5, 1, {"customData": {"color": [0, 1, 0]}})))}
    for k, v in files.items():
        _write(ed, k + ".nlmclip", v)
    ed = open_nle(t, "rich")
    library_cat(ed)
    ed.js("document.getElementById('libGrid').style.maxHeight='none';document.getElementById('libGrid').style.overflow='visible';document.getElementById('libGrid').style.position='fixed';"
          "document.getElementById('libGrid').style.inset='0 0 auto 0';document.getElementById('libGrid').style.gridTemplateColumns='repeat(9,90px)';document.body.appendChild(document.getElementById('libGrid'))")   # 全部のカードが見える大きさで並べる
    c = _cards(ed, len(files))
    pics = {}
    for k, v in c.items():
        pics.setdefault(v["pic"], []).append(k)
    t.eq(sorted(map(sorted, (v for v in pics.values() if len(v) > 1))), [sorted(["元", "元と同じ", "隠れた物あり"])], "同じ絵は、見える中身が同じ物だけ")
    t.ok("" not in pics, "絵の無いカードは無い")
    t.eq({c[k]["edge"] for k in ("元", "壁だけ")}, {"rgb(129, 96, 227)"}, "ノーツは紫の枠")
    t.eq({c[k]["edge"] for k in ("赤", "Chroma")}, {"rgb(255, 216, 45)"}, "ライトは黄色の枠")
    t.eq({k: c[k]["meta"] for k in ("元", "隠れた物あり", "全部の種類", "壁だけ", "消灯つき")},
         {"元": ["4個", "4拍"], "隠れた物あり": ["4個", "4拍"], "全部の種類": ["4個", "4拍"], "壁だけ": ["1個", "0.5拍"], "消灯つき": ["2個", "8拍"]}, "個数と長さ")
    t.eq(c["全部の種類"]["tip"], "全部の種類\nノーツ 4個・4拍\nノーツ 2・チェーン 1・アーク 1・ボム 1・壁 1", "ツールチップに内わけ")
    t.eq(c["赤"]["tip"], "赤\nライト 1個・8拍", "ライトのツールチップ")
    t.no_errors()


def test_asset_cards_default_size(t):
    '''最初の大きさの一覧: カタログの「アセット」では、カードが絵と名前の読める幅（78px 以上）になり、名前は2行まで出る（以前は約46px で2〜3文字で切れた）。
    All では今までどおり5列。大きさのスライダーは効き、絵はその大きさで描き直す。同じ中身の読み直しでは絵を作り直さない'''
    ed = t.ed
    clear_assets(ed)
    name = "サビの前の横振り"
    _write(ed, "長い名前.nlmclip", _asset(name, notes=[_n(0), _n(1, 2)]))
    for i in range(8):
        _write(ed, f"型{i}.nlmclip", _asset(f"型{i}", notes=[_n(0, i % 4), _n(1, 2, i % 3)]))
    ed = open_nle(t, "rich")
    W = "(r=>Math.round(r.width))(document.querySelector('#libGrid .libItem').getBoundingClientRect())"
    _cards(ed, 9)
    cols = "getComputedStyle(document.getElementById('libGrid')).gridTemplateColumns.split(' ').length"
    t.eq(ed.js(cols), 5, "All は今までどおり5列")
    library_cat(ed)
    wait_until(ed, f"{W}>=78", label="アセットのカードの幅")
    t.ok(ed.js(cols) >= 2, "2列以上は並ぶ")
    fit = f"""(()=>{{ const e=[...document.querySelectorAll('#libGrid .libName')].find(e=>e.textContent==={json.dumps(name)}); return [e.scrollHeight<=e.clientHeight+1,getComputedStyle(e).webkitLineClamp]; }})()"""
    t.eq(ed.js(fit), [True, "2"], f"「{name}」が切れずに全部出る（2行まで）")
    px = _cards(ed, 9)[name]["px"]
    ed.js("(s=>{ s.value=8; s.dispatchEvent(new Event('input')); })(document.getElementById('libSize'))")
    wait_until(ed, f"window._dbgApp.assets().thumbs.waiting===0&&document.querySelector('#libGrid .libItem canvas').width>{px + 20}", label="大きくすると絵もその大きさで描き直す")
    d0 = ed.js("window._dbgApp.assets().thumbs.drawn")
    _write(ed, "型1.nlmclip", _asset("型1", notes=[_n(0, 3), _n(3, 3)]))
    ed.js("window._dbg.rt.scanAssetLibrary()")
    ed.wait(0.4)
    t.eq(ed.js("window._dbgApp.assets().thumbs.drawn") - d0, 1, "読み直しても、変えた1つの絵だけを作り直す")
    t.no_errors()


def test_asset_detail_view(t):
    '''詳細表示の行にも種類・個数・長さと小さな絵が出る（以前は「クリップ」とだけ）。長さの列で並べ替えると拍の順・数の列はノーツ・ボム・壁の数'''
    ed = t.ed
    clear_assets(ed)
    _write(ed, "a.nlmclip", _asset("長い", ln=16, notes=[_n(b) for b in range(12)], bombs=[{"kind": "bomb", "beat": 2, "x": 0, "y": 0, "raw": None}]))
    _write(ed, "b.nlmclip", _asset("短い", ln=2, notes=[_n(0)]))
    _write(ed, "c.nlmclip", _asset("光", "light", 8, lights=[{"beat": 0, "et": 1, "i": 5, "f": 1, "raw": None}] * 3))
    ed = open_nle(t, "rich")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===3", label="一覧")
    ed.js("localStorage.setItem('bsnm_libCols',JSON.stringify(['cover','name','len','notes','bombs','walls']))")
    ed.reload(clear_storage=False)
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===3", label="一覧")
    ed.click(*ed.js("(r=>[r.left+r.width/2,r.top+r.height/2])(document.querySelector('#libViewSeg button[data-view=detail]').getBoundingClientRect())"))
    wait_until(ed, "document.querySelectorAll('#libTable .ltRow .ltClip').length===3", label="詳細表示")
    cell = lambda i, c: ed.js(f"window._dbgApp.libCell({i},{json.dumps(c)}).text")
    t.eq([cell(i, "name") for i in range(3)], ["長いノーツ 12個・16拍", "短いノーツ 1個・2拍", "光ライト 3個・8拍"], "名前の右に種類・個数・長さ")
    t.eq([[cell(i, c) for c in ("len", "notes", "bombs", "walls")] for i in range(3)], [["16拍", "12", "1", "0"], ["2拍", "1", "0", "0"], ["8拍", "0", "0", "0"]], "長さ・数の列")
    t.eq(ed.js("[...document.querySelectorAll('#libTable .ltRow')].filter(e=>e.style.display!=='none').map(e=>e.querySelectorAll('.ltCov canvas').length)"), [1, 1, 1], "左に小さな絵")
    t.eq(ed.js("[...document.querySelectorAll('#libTable .ltC.ltClip .ltKind')].filter(e=>e.offsetWidth).every(e=>e.scrollWidth<=e.offsetWidth&&e.getBoundingClientRect().right<=document.getElementById('libTable').getBoundingClientRect().right)"),
         True, "既定の MEDIA の幅で、個数と長さが切れない")
    ed.js("document.getElementById('libTable').scrollLeft=200")
    ed.wait(0.1)
    ed.click(*ed.js("(r=>[r.left+r.width/2,r.top+r.height/2])(document.querySelector('#libTable .ltH[data-col=len]').getBoundingClientRect())"))
    wait_until(ed, "window._dbgApp.lib().sort&&window._dbgApp.lib().sort.col==='len'", label="長さで並べ替え")
    t.eq([r["name"] for r in ed.js("window._dbgApp.lib().rows")], ["短い", "光", "長い"], "拍の短い順")
    t.no_errors()


def test_asset_hostile_thumbs(t):
    '''細工した中身でも、一覧の絵で止まらない・エラーにならない: 桁外れの値・同じ拍に大量・極端に長いクリップ・何も見えない物（種別の印になる）'''
    ed = t.ed
    clear_assets(ed)
    big = 1e300
    _write(ed, "値.nlmclip", _asset("値", ln=big, notes=[_n(0, big, -big, 7, 99, raw={"a": big}), _n(big / 2), _n("x", None, [], {}, "y")],
                                 walls=[{"beat": 0, "x": -big, "y": 0, "dur": big, "w": -big, "h": 5}], arcs=[{"b": 0, "c": 0, "x": 0, "y": 0, "d": 0, "tb": -big, "tx": big, "ty": 0}],
                                 chains=[{"b": 1, "c": 0, "x": 0, "y": 0, "d": 0, "tb": big, "tx": 0, "ty": 0}]))
    _write(ed, "大量.nlmclip", _asset("大量", ln=4, notes=[_n(0, i % 4, i % 3) for i in range(20000)]))
    _write(ed, "光.nlmclip", _asset("光", "light", big, lights=[{"beat": 0, "et": 1, "i": 5, "f": -big, "raw": {"customData": {"color": [big, "</canvas>", None]}}}, {"beat": big / 3, "et": big, "i": 3.5, "f": big}]))
    _write(ed, "短すぎ.nlmclip", _asset("短すぎ", "light", 1e-300, lights=[{"beat": 0, "et": 1, "i": 7, "f": 1}]))
    _write(ed, "空.nlmclip", _asset("空", notes=[_n(9)]))
    ed = open_nle(t, "rich")
    c = _cards(ed, 5)
    t.eq([k for k in c if not c[k]["pic"]], ["空"], "見える物が無いアセットだけは絵が無い（種別の印）")
    t.eq(c["空"]["meta"], ["0個", "4拍"], "何も見えない物の個数")
    ed.js("window.__a=performance.now()")
    t.ok(ed.js("performance.now()-window.__a") < 1000, "画面が固まらない")
    t.no_errors()


# ---- 保存の知らせ・入るレーン・確認・案内・読み直す（2026-12-17）----
_TOAST = "document.getElementById('errToast').textContent"


def _press(ed, sel, label):
    ed.click(*ed.js(f"(r=>[r.left+r.width/2,r.top+r.height/2])(document.querySelector({json.dumps(sel)}).getBoundingClientRect())"))


def _shown(ed, rel_name):
    """［見る］の後: MEDIA が出ていて、カタログは「アセット」、保存した物だけが選ばれて見えている"""
    wait_until(ed, "document.getElementById('tabFolder').classList.contains('on')&&window._dbgApp.lib().cat==='アセット'&&document.querySelectorAll('#libGrid .libItem.sel').length===1", label="MEDIA のアセット")
    return ed.js("""(()=>{ const e=document.querySelector('#libGrid .libItem.sel'), r=e.getBoundingClientRect(), g=document.getElementById('libGrid').getBoundingClientRect();
      return [e.querySelector('.libName').textContent, r.height>0&&r.top>=g.top-1&&r.bottom<=g.bottom+1]; })()""") == [rel_name, True]


def test_asset_save_tells_where(t):
    '''保存の知らせに、どこにあるかが出る（MEDIA の「アセット」・左上の窓が PREVIEW や REPLAY の時はその切り替え・検索や条件で隠れる時はその事）。
    ［見る］を押すとそこが開いて、保存した物が選ばれる（隠れていれば条件を解除。詳細表示でも）'''
    ed = t.ed
    clear_assets(ed)
    for i in range(30):
        _write(ed, f"型{i:02}.nlmclip", _clip_file(f"型{i:02}"))
    ed = open_nle(t, "rich")
    c = clips(ed, "n")[0]
    _save(ed, c)
    wait_until(ed, f"{_TOAST}.includes('保存しました')", label="知らせ")
    msg = ed.js(_TOAST)
    t.ok("MEDIA の「アセット」にあります" in msg and "左上の窓" not in msg and "隠れて" not in msg, f"MEDIA が出ている時: {msg}")
    _press(ed, "#errToast .etBtn", "見る")
    t.ok(_shown(ed, c["label"]), "選んで見える所まで動く")
    t.eq(ed.js("getComputedStyle(document.getElementById('errToast')).display"), "none", "押したら知らせは閉じる")
    for mode, word in (("preview", "PREVIEW"), ("replay", "REPLAY")):
        _press(ed, f"#pvModeLabel [data-mode={mode}]", word)
        wait_until(ed, "!document.getElementById('tabFolder').classList.contains('on')", label=f"{word} へ")
        n = len(_files(ed))
        menu(ed, *clip_xy(ed, c), "アセットへ保存")
        wait_until(ed, f"{_TOAST}.includes('({n - 30 + 1})')", label="保存の知らせ")
        t.ok("左上の窓の MEDIA →「アセット」" in ed.js(_TOAST), f"{word} の時: {ed.js(_TOAST)}")
        _press(ed, "#errToast .etBtn", "見る")
        t.ok(_shown(ed, f"{c['label']} ({n - 30 + 1})"), f"{word} から MEDIA のアセットへ")
    # 検索と、曲の条件で隠れている時（詳細表示でも同じ）
    _press(ed, "#libSearch", "検索欄")
    ed.call("Input.insertText", text="型0")
    wait_until(ed, "window._dbgApp.lib().active", label="検索")
    _press(ed, "#libViewSeg button[data-view=detail]", "詳細表示")
    menu(ed, *clip_xy(ed, c), "アセットへ保存")
    wait_until(ed, f"{_TOAST}.includes('(4)')", label="保存の知らせ")
    t.ok("検索・フィルターの条件で隠れています" in ed.js(_TOAST), f"隠れている時: {ed.js(_TOAST)}")
    _press(ed, "#errToast .etBtn", "見る")
    wait_until(ed, "!window._dbgApp.lib().active&&window._dbgApp.lib().sel.length===1", label="条件を解除して選ぶ")
    t.eq([r["name"] for r in ed.js("window._dbgApp.lib().sel")], [c["label"] + " (4)"], "詳細表示でもその行が選ばれる")
    t.ok(ed.js("(e=>!!e&&e.style.display!=='none'&&e.getBoundingClientRect().bottom<=document.getElementById('libTable').getBoundingClientRect().bottom+1)(document.querySelector('#libTable .ltRow.sel'))"), "その行が見える")
    t.no_errors()


def _half_seen(ed, lk, track):
    """レーンが、グループの表示窓に半分以上見えているか"""
    s, (v0, v1) = scr(ed), nle(ed)["vp"][lk]
    top, h = s["notes" if lk == "n" else "lights"][track], lane_h(s, lk)
    return min(top + h, v1) - max(top, v0) >= min(h, v1 - v0) / 2 - 1


def test_asset_lane_rule(t):
    '''落としたレーンに入る: 空いていればそこ・埋まっていれば上へ探して一番近い空き（下が空いていても）・上に無ければ一番上にレーンを足す。どれも置く前の絵と同じ所。
    置いた所が窓の外なら見えるまでスクロールする。レーンを足した時も1回の Undo で戻る。ライトも同じ。MEDIA の譜面の決まり（一番下から）は test_media.py'''
    ed = t.ed
    clear_assets(ed)
    _write(ed, "型.nlmclip", _clip_file("型"))
    _write(ed, "光.nlmclip", _asset("光", "light", lights=[{"beat": 0, "et": 1, "i": 5, "f": 1, "raw": None}]))
    ed = open_nle(t, "rich")

    def drop(name, beat, lk, track):
        seen = []

        def look():
            wait_until(ed, "!!window._dbgApp.assets().ghost", label="置く前の絵")
            g = ed.js("window._dbgApp.assets().ghost")
            t.ok(abs(g["y"] - 4 - scr(ed)["notes" if lk == "n" else "lights"][g["track"]]) < 1.5, f"絵は、入るレーンの高さに描く: {g}")
            seen.append(g)
        n0 = nle(ed)["lanes"][lk]
        c = _drop(ed, name, beat, lk, track, before_drop=look)
        g = seen[0]
        t.eq((g["lk"], g["beat"], g["track"], g["add"]), (lk, c["beat"], c["track"], nle(ed)["lanes"][lk] > n0), f"置く前の絵と入った所が同じ（{name} 拍{beat} {lk}{track}）")
        wait_until(ed, "!window._dbgApp.assets().ghost", label="置いた後は絵が消える")
        t.ok(_half_seen(ed, lk, c["track"]), f"置いた物が見えている（{name} 拍{beat} → {lk}{c['track']}）")
        return c["track"], nle(ed)["lanes"][lk] - n0
    t.eq(drop("型", 20, "n", 1), (1, 0), "空いているレーンの真ん中（Notes 2）へ")
    t.eq(drop("型", 24, "n", 1), (1, 0), "すぐ後ろの拍も同じレーン")
    t.eq(drop("型", 22, "n", 1), (0, 0), "埋まっていれば、下（Notes 1）が空いていても上（Notes 3）へ")
    undo0 = ed.js("window._dbgApp.state().undo")
    t.eq(drop("型", 21, "n", 1), (0, 1), "上も埋まっていれば、一番上にレーンを足す")
    nle_mouse(ed)
    undo(ed)
    wait_until(ed, "window._dbgApp.nle().lanes.n===3", label="1回の Undo でレーンも戻る")
    t.eq(ed.js("window._dbgApp.state().undo"), undo0, "履歴は1つ")
    s, (v0, v1) = scr(ed), nle(ed)["vp"]["n"]
    ed.drag(scr(ed, 30)["x"], v0 + 20, scr(ed, 30)["x"], v0 + 20 - (s["notes"][2] + 15 - v1), steps=4, button="middle"); ed.wait(0.15)   # 一番下のレーンの上の 15px だけを見せる
    t.ok(scr(ed)["notes"][2] < v1 - 8 and not _half_seen(ed, "n", 2), "前提: 一番下のレーンは上の端だけが見えている")
    t.eq(drop("型", 21, "n", 2), (2, 0), "一番下のレーンも、落とせばそこへ")
    show_lane(ed, "n", 2)
    edge = []
    ed_edge = lambda: (wait_until(ed, "!!window._dbgApp.assets().ghost", label="置く前の絵"), edge.append(ed.js("window._dbgApp.assets().ghost")))
    _drop(ed, "型", 21.5, "n", 2, before_drop=ed_edge)
    t.eq((edge[0]["track"], edge[0]["add"], edge[0]["edge"]), (0, True, "up"), "入る先が窓の外（上）の時は、窓の端に案内を出す")
    t.ok(_half_seen(ed, "n", 0), "足したレーンが見える所まで動く")
    t.eq(drop("光", 20, "l", 1), (1, 0), "ライトも落としたレーンへ")
    t.eq(drop("光", 20, "l", 1), (0, 0), "埋まっていれば上へ")
    t.no_errors()


def test_asset_lane_rule_at_limit(t):
    '''レーンの上限（10本）で足せない時: 落としたレーンから上が全部埋まっていても、下に空きがあればそこへ（置く前の絵も同じ）。どこも空いていなければ
    置く前の絵が赤い案内になり、置かない（その確かめは test_media.py の test_drop_when_lanes_full）'''
    ed = t.ed
    clear_assets(ed)
    _write(ed, "型.nlmclip", _clip_file("型"))
    ed = open_nle(t, "basic")
    ed.js("(()=>{const rt=window._dbg.rt; while(rt.laneCountOf('n')<rt.LANE_MAX) rt.laneAdd('n'); for(let i=0;i<10;i++) if(i!==3&&i!==8) rt.makeClipAt(20,'n',{tr:i,add:false,beat:20,len:8}); return true; })()")
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.beat===20).length===8", label="準備: 10本のうち2本だけ空ける")
    seen = []
    look = lambda: (wait_until(ed, "!!window._dbgApp.assets().ghost", label="置く前の絵"), seen.append(ed.js("window._dbgApp.assets().ghost")))
    show_lane(ed, "n", 1)
    c = _drop(ed, "型", 20, "n", 1, before_drop=look)
    t.eq((c["track"], seen[0]["track"], seen[0]["add"], nle(ed)["lanes"]["n"]), (3, 3, False, 10), "下の一番近い空きへ")
    t.no_errors()


def _enter(ed):
    """フォーカスのあるボタンも押せる Enter（ed.key の Enter は文字を送らないので、ボタンは押されない）"""
    k = dict(key="Enter", code="Enter", windowsVirtualKeyCode=13, nativeVirtualKeyCode=13)
    ed.call("Input.dispatchKeyEvent", type="keyDown", text="\r", **k)
    ed.call("Input.dispatchKeyEvent", type="keyUp", **k)


def test_asset_delete_asks(t):
    '''アセットの削除は、名前を出して「元に戻せません」と先に聞く。Enter・Esc・［キャンセル］では消えない。［削除する］で消える（グリッドも詳細表示も）。名前は文字のまま出る'''
    ed = t.ed
    clear_assets(ed)
    evil = "<b>太字</b>" + "長" * 120
    _write(ed, "a.nlmclip", _clip_file("残す"))
    _write(ed, "b.nlmclip", _clip_file(evil))
    ed = open_nle(t, "basic")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===2", label="一覧")
    dlg = "document.querySelector('#dirtyDlg .ddMsg')"
    for how in ("Enter", "Escape", "キャンセル"):
        menu(ed, *lib_item_xy(ed, evil), "クリップを削除")
        wait_until(ed, f"!!{dlg}", label="確認")
        msg = ed.js(dlg + ".textContent")
        t.ok("<b>太字</b>長長" in msg and "元に戻せません" in msg and "…" in msg and len(msg) < 220, f"名前（長い時は途中まで）と、戻せない事: {msg}")
        t.eq(ed.js("document.activeElement.textContent"), "キャンセル", "既定は［キャンセル］")
        if how == "キャンセル":
            ed.click(*ed.js("(r=>[r.left+r.width/2,r.top+r.height/2])(document.activeElement.getBoundingClientRect())"))
        elif how == "Enter":
            _enter(ed)
        else:
            ed.key(how)
        wait_until(ed, "!document.getElementById('dirtyDlg')", label=f"{how} で閉じる")
        ed.wait(0.2)
        t.eq((_files(ed), len(lib_items(ed))), (["a.nlmclip", "b.nlmclip"], 2), f"{how} では消えない")
    delete_asset(ed, evil)
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===1", label="削除")
    t.eq((_files(ed), lib_items(ed)), (["a.nlmclip"], ["残す"]), "［削除する］で、その1つだけが消える")
    _press(ed, "#libViewSeg button[data-view=detail]", "詳細表示")
    wait_until(ed, "!!document.querySelector('#libTable .ltRow .ltClip')", label="詳細表示")
    menu(ed, *ed.js("(r=>[r.left+30,r.top+r.height/2])(document.querySelector('#libTable .ltRow .ltClip').getBoundingClientRect())"), "クリップを削除")
    wait_until(ed, f"!!{dlg}", label="詳細表示からも確認")
    _enter(ed)
    wait_until(ed, "!document.getElementById('dirtyDlg')", label="Enter で閉じる")
    ed.wait(0.2)
    t.eq(_files(ed), ["a.nlmclip"], "詳細表示からも同じ")
    t.no_errors()


def test_asset_empty_hint(t):
    '''カタログの「アセット」が0個なら、入れ方と使い方の案内を出す（以前は真っ白）。アセットはあるが検索・曲の条件で隠れている時は別の文と［条件を解除する］。
    1つでも出ていれば・ほかのカタログでは出さない'''
    ed = t.ed
    clear_assets(ed)
    ed = open_nle(t, "rich")
    empty = "window._dbgApp.assets().empty"
    t.eq(ed.js(empty), "", "All では出さない")
    library_cat(ed)
    wait_until(ed, empty, label="0個の案内")
    t.ok(all(w in ed.js(empty) for w in ("まだありません", "アセットへ保存", "ドラッグ", "読み直す")), f"使い方: {ed.js(empty)}")
    _save(ed, clips(ed, "n")[0])
    t.eq(ed.js(empty), "", "1つできたら消える")
    _press(ed, "#libSearch", "検索欄")
    ed.call("Input.insertText", text="無い名前")
    wait_until(ed, empty, label="検索で隠れている案内")
    t.ok("隠れています" in ed.js(empty) and "検索の文字" in ed.js(empty) and "まだありません" not in ed.js(empty), f"検索: {ed.js(empty)}")
    _press(ed, "#libEmpty .leBtn", "条件を解除する")
    wait_until(ed, f"!{empty}&&!window._dbgApp.lib().active", label="解除すると出る")
    t.eq(len(lib_items(ed)), 1, "アセットが出る")
    ed.js("localStorage.setItem('bsnm_libFilter',JSON.stringify({stars:['5','']}))")   # 曲の条件（★5以上）は次の起動にも残る
    ed.reload(clear_storage=False)
    wait_until(ed, "window._dbgApp.lib().condActive&&window._dbgApp.lib().libs.some(l=>l.asset&&l.items===1)", label="開き直し")
    library_cat(ed)
    wait_until(ed, empty, label="条件で隠れている案内")
    t.ok("曲の条件" in ed.js(empty), f"条件: {ed.js(empty)}")
    _press(ed, "#libViewSeg button[data-view=detail]", "詳細表示")
    t.ok(ed.js("(r=>r.width>0&&r.height>0)(document.getElementById('libEmpty').getBoundingClientRect())"), "詳細表示でも見える")
    t.no_errors()


def test_asset_rescan_and_open_folder(t):
    '''カタログの「アセット」の右クリック: 「読み直す」で、外から asset/ に入れた・変えた・消した .nlmclip がそのまま一覧に出る（開き直さなくてよい）。
    「フォルダを開く」は asset/ を、アセットの右クリック「フォルダの場所を開く」はその物のあるフォルダを開く（場所は送らない）'''
    import shutil
    ed = t.ed
    clear_assets(ed)
    _write(ed, "a.nlmclip", _clip_file("前からある"))
    _write(ed, "b.nlmclip", _clip_file("消す"))
    ed = open_nle(t, "basic")
    wait_until(ed, "document.querySelectorAll('#libGrid .libItem').length===2", label="一覧")
    ed.js("""(()=>{ const of=window.fetch; window.__open=[]; window.fetch=async function(u,o){ const r=await of.apply(this,arguments);
      if(String(u)==='__asset/open') window.__open.push([o.body,await r.clone().json()]); return r; }; return true; })()""")
    try:
        (asset_dir(ed) / "b.nlmclip").unlink()
        _write(ed, "a.nlmclip", _clip_file("中を変えた", 0, 1, 2))
        _write(ed, "もらった/c.nlmclip", _clip_file("もらった物"))
        _write(ed, "もらった/壊れた.nlmclip", "{")
        menu(ed, *library_cat_xy(ed), "読み直す")
        wait_until(ed, f"{_TOAST}.includes('読み直しました（2個）')", label="読み直し")
        t.ok("読めない .nlmclip が 1個" in ed.js(_TOAST), f"読めない物がある事も知らせる: {ed.js(_TOAST)}")
        t.eq(sorted(lib_items(ed)), sorted(["中を変えた", "もらった物"]), "今の asset/ のとおりになる")
        t.eq(_drop(ed, "もらった物", 20)["n"]["notes"], 1, "そのまま置ける")
        menu(ed, *library_cat_xy(ed), "フォルダを開く")
        wait_until(ed, "window.__open.length===1", label="フォルダを開く")
        menu(ed, *lib_item_xy(ed, "もらった物"), "フォルダの場所を開く")
        wait_until(ed, "window.__open.length===2", label="フォルダの場所を開く")
        o = ed.js("window.__open")
        t.eq([json.loads(b) for b, _ in o], [{}, {"name": "もらった/c.nlmclip"}], "送るのは名前だけ")
        from pathlib import Path
        t.eq([Path(r["opened"]).resolve() for _, r in o], [asset_dir(ed), asset_dir(ed) / "もらった"], "開くフォルダ（テストでは実際には開かない）")
        t.no_errors()
    finally:
        shutil.rmtree(asset_dir(ed) / "もらった", ignore_errors=True)
