"""アセット（.nlmclip）の見本と、一覧に出す・掴んで NLE の上に置く部品（画面テスト visual と英語の点検 e2e_misc/english_ui_helpers.py の共通。2026-12-17）。

見本は作り物（ノーツの交互・片手の連打・アーク・チェーンと壁・ボム・長い流れ・ライト）。asset_load はテストのデータフォルダの asset/ に書いて一覧を読み直させた後、
ファイルを消す＝一覧はそのまま残り、後の場面の MEDIA に出てこない。中身の確かめは tests/e2e_nle/test_media_assets.py。"""
import json
import math
from pathlib import Path

from e2e_helpers import wait_until


def _n(b, x, y, c, d):
    return {"kind": "note", "beat": b, "x": x, "y": y, "c": c, "d": d, "raw": None}


def _l(b, et, i, f=1, color=None):
    return {"beat": b, "et": et, "i": i, "f": f, "raw": {"customData": {"color": color}} if color else None}


def _arc(b, c, x, y, d, tb, tx, ty, tc):
    return {"b": b, "c": c, "x": x, "y": y, "d": d, "mu": 1, "tb": tb, "tx": tx, "ty": ty, "tc": tc, "tmu": 1, "m": 0, "raw": None}


def _chain(b, c, x, y, d, tb, tx, ty):
    return {"b": b, "c": c, "x": x, "y": y, "d": d, "tb": tb, "tx": tx, "ty": ty, "sc": 5, "s": 1, "raw": None}


def _wall(b, x, dur, w=1):
    return {"kind": "wall", "beat": b, "x": x, "y": 0, "dur": dur, "w": w, "h": 5, "raw": None}


def asset_samples(en=False):
    """[(名前, 種類, 長さ, 中身)]。en＝英語の名前（英語の点検に日本語が混ざらないように）"""
    ja_en = lambda ja, e: e if en else ja
    return [
        (ja_en("交互の縦振り", "Alternating"), "notes", 4, {"notes": [_n(i * .5, 1 + i % 2, 0, i % 2, 1 if (i // 2) % 2 == 0 else 0) for i in range(8)]}),
        (ja_en("右手だけの連打", "Right hand only"), "notes", 2, {"notes": [_n(i * .25, 2 + (i // 4) % 2, 0, 1, 1 - i % 2) for i in range(8)]}),
        (ja_en("サビの始まりの横振りとアーク", "Chorus opening with arcs"), "notes", 8, {
            "notes": [_n(0, 0, 1, 0, 3), _n(0, 3, 1, 1, 2), _n(2, 1, 1, 0, 2), _n(2, 2, 1, 1, 3), _n(6, 0, 0, 0, 6), _n(6, 3, 0, 1, 7), _n(7, 1, 2, 0, 0), _n(7, 2, 2, 1, 0)],
            "arcs": [_arc(2, 0, 1, 1, 2, 6, 0, 0, 6), _arc(2, 1, 2, 1, 3, 6, 3, 0, 7)]}),
        (ja_en("チェーンと壁", "Chains and walls"), "notes", 4, {"notes": [_n(1, 1, 0, 0, 1), _n(3, 2, 0, 1, 1)], "chains": [_chain(0, 1, 2, 2, 1, .5, 2, 0), _chain(2, 0, 1, 2, 1, 2.5, 0, 0)],
                                                                "walls": [_wall(0, 0, 1.5), _wall(2, 3, 1.5)]}),
        (ja_en("ボムの道", "Bomb path"), "notes", 4, {"notes": [_n(0, 1, 0, 0, 8), _n(0, 2, 0, 1, 8), _n(3.5, 1, 0, 0, 1), _n(3.5, 2, 0, 1, 1)],
                                                    "bombs": [{"kind": "bomb", "beat": b, "x": x, "y": 0, "raw": None} for b in (1, 2, 3) for x in (0, 3)]}),
        (ja_en("長い流れ", "Long stream"), "notes", 32, {"notes": [_n(i * .25, (1, 2, 0, 3)[i % 4], (0, 0, 1, 1)[i % 4], i % 2, ((1, 1, 6, 7), (0, 0, 5, 4))[(i // 4) % 2][i % 4]) for i in range(128)]}),
        (ja_en("赤と青のフラッシュ", "Red and blue flashes"), "light", 8, {"lights": [_l(b, 4, 6 if b % 2 == 0 else 2) for b in range(8)] + [_l(b, 0, 5 if b % 4 < 2 else 1, .6) for b in range(0, 8, 2)]
                                                                          + [_l(b + .5, 1, 3) for b in range(8)]}),
        (ja_en("レーザーの掛け合い", "Laser call and response"), "light", 4, {"lights": [x for k in range(8) for x in (_l(k * .5, 2 + k % 2, 5 if k % 2 else 1), _l(k * .5 + .4, 2 + k % 2, 0))]
                                                                      + [_l(0, 12, 4), _l(0, 13, 4), _l(2, 8, 1)]}),
        (ja_en("虹（Chroma）", "Rainbow (Chroma)"), "light", 8, {"lights": [_l(i * .5, 4, 5, 1, [abs(math.sin(i * .4 + p)) for p in (0, 2, 4)]) for i in range(16)] + [_l(0, 0, 9), _l(4, 0, 9)]}),
    ]


def asset_load(ed, samples):
    """見本を asset/ に書いて一覧を読み直させ、ファイルは消す（samples＝asset_samples の形。[] なら0個にする）"""
    d = Path(ed.data_dir) / "asset"   # テストの一時フォルダ（tools/cdp.py の NLM_DATA_DIR）
    d.mkdir(parents=True, exist_ok=True)
    for p in d.glob("*.nlmclip"):
        p.unlink()
    for i, (name, typ, ln, content) in enumerate(samples):
        (d / f"s{i}.nlmclip").write_text(json.dumps({"nlmClip": 1, "type": typ, "name": name, "len": ln, "content": content}, ensure_ascii=False), encoding="utf-8")
    ed.js("window._dbg.rt.scanAssetLibrary()")
    for p in d.glob("*.nlmclip"):
        p.unlink()
    wait_until(ed, f"document.querySelectorAll('#libGrid .libItem.clip').length==={len(samples)}&&window._dbgApp.assets().thumbs.waiting===0", label="アセットの見本")


def asset_hold(ed, name, beat, lk="n", track=0):
    """MEDIA のアセットを掴んで、NLE の拍 beat・レーン track の上に置いたままにする（置く前の絵を撮る。離すのは asset_release）"""
    ed.js(f"""(()=>{{ const e=[...document.querySelectorAll('#libGrid .libItem')].find(e=>e.querySelector('.libName').textContent==={json.dumps(name)}), s=window._dbgApp.nleScreen({beat});
      const tops=s[{json.dumps('notes' if lk == 'n' else 'lights')}], o={{bubbles:true,cancelable:true,clientX:s.x,clientY:tops[{track}]+12,dataTransfer:new DataTransfer()}};
      window.__held=e; e.dispatchEvent(new DragEvent('dragstart',o)); document.elementFromPoint(o.clientX,o.clientY).dispatchEvent(new DragEvent('dragover',o)); return true; }})()""")
    wait_until(ed, "!!window._dbgApp.assets().ghost", label="置く前の絵")


def asset_release(ed):
    """掴んだ物を、どこにも置かずに離す"""
    ed.js("(()=>{ window.__held.dispatchEvent(new DragEvent('dragend',{bubbles:true,dataTransfer:new DataTransfer()})); return true; })()")
    wait_until(ed, "!window._dbgApp.assets().ghost", label="離す")
