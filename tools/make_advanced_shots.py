"""上級編チュートリアル(docs/tutorial-advanced.md)用のスクリーンショットを撮り直すスクリプト。

tools/fixtures/basic.wav（120BPMのクリック音）を読み込み、実際にクリック・キー入力で赤青のノーツ・ライト・
マーカー・テンポパートを置きながら、各章の画面を docs/images/tutorial-advanced/ へ保存する。
ファイル名は「<章>-<連番>-<内容>.png」。撮影の部品（赤枠と番号・ノーツ配置・ダイアログの差し替え）は
make_tutorial_shots.py のものを使う。NLE の帯の位置は _dbgApp.nleScreen で取る（キャンバスに直接描くため）。

3章の「単独編集」(03-2b・03-2c)・「リンクしたクリップ」(03-2d〜03-2h)と4章の難易度間コピーの確認(04-2)・6章の「曲を解析」は、
他の画像と別の起動で撮る（クリップの色・名前・マーカーの番号の続きを他の画像へ持ち込まないため）。リンクは最後に撮るので元へは戻さない。
新規作成はノーツのレーン2本・ライト1本（2026-12-21）で、置いたノーツは Notes 1 に入る＝単独編集・解析からクリップを作る は、空いている Notes 2 を使って撮る。

「曲を解析しますか？」(06-1b)と、解析が終わった時の「次にやること」の案内(06-3b)は、テストの環境（tools/cdp.py の Editor.TEST_SETTINGS）では
出ない設定なので、撮る時だけ localStorage の bsnm_anaAsk / bsnm_anaGuide を消して出し（基本編と同じ analysis_helpers の ask_on・guide_on）、
撮った後に '0' へ戻す。
環境設定(12-1・12-1b)の「曲の解析」の2つと「置いたら向きを反転」のチェックも、初めて使う人と同じ（オン）に見せて撮る。

「曲を解析」(6章)は、解析の応答を自動テストと同じ偽物（tests/_lib/analysis_helpers.py の ana_mock）にして、見本の結果
（TEMPO_SHOT・STRUCT_SHOT。曲名の無い、イントロ・Aメロ・Bメロ・サビが繰り返す形）で撮る。合成音を本当に解析しても中身が乏しいため。
解析からクリップを作る（06-7・06-8）は帯がある間に撮り、Ctrl+Z 1回で戻す。
撮った後は Ctrl+Z で帯・マーカーを戻し、後の画像を前と同じ状態で撮る。

6章の「打点でノーツを置く（ONSET）」(06-9〜06-13) も別の起動で、作り物の見本の曲の打点（onset_song）と、部品の状態・解析の偽の応答
（tests/_lib の onset_helpers・sepui_helpers・stem_helpers）で撮る。本物の部品（PyTorch・Demucs）は取らない。

9章の譜面チェック（09-1〜09-4・09-7）の前に、Hard のノーツを Expert へコピーする（リンクしない）。結果は今の難易度（Hard）だけを開き、
別の難易度は閉じて出す（BL評価リストは拍を隠した行）ので、その両方を写すため。Expert は消さない（後に撮る MEDIA ライブラリの画像には関係しない）。

「難易度を測る」(9章)は追加プラグイン nlm-rating が要る。撮影用の一時データフォルダへコピーして使うので、
取り込み済みのプラグインフォルダ（plugins/rating。中に current.json と版のフォルダがある）を
環境変数 NLM_RATING_DIR で指定する。省略時は配布フォルダ NLM-app/plugins/rating を探し、
無ければ「プラグイン未導入」の画面を撮る。

3章の「曲データを読み込んだ時の知らせ」(03-9〜03-11) も別の起動で撮る（曲データを読み込むと音源・BPM・環境・クリップが変わるため）。
読み込み中の画面(03-9)は 0.25 秒より早く終わると出ないので、合成の譜面の .dat を読む所で止めて撮る（tests/_lib/e2e_helpers.py の synth_load_js と同じ作り）。
読み込んだ後の知らせ(03-10)は作り物の v4 の見本（NJS の変化・ライトボックス・難易度ごとに違う環境）で、数秒で消えるので写しを作って撮る。
3D プレビューに無い環境の印(03-11)の説明はツールチップ（ブラウザの吹き出し）で撮れないので、同じ文の写しの吹き出しを置いて撮る。

10章「遊んだリプレイを見る（REPLAY）」(10-1〜10-4) も別の起動で、素材 rich（テンポパートを外す）を INFO から本当に書き出して書き出しの控えを作り、
その版で遊んだことにした合成のリプレイ（作り物のプレイヤー・セイバーの動きも合成）を一時のリプレイのフォルダ（tools/cdp.py の ed.replays_dir）に
置いて、本物の裏側と本物の BL のリプレイアプリで撮る（説明は replay_shots の上）。利用者の本物のリプレイは読まない。

11章「審査の指摘に対応する」(11-1〜11-5) も別の起動で、素材 tools/fixtures/rich.nlmf（Hard・Expert）を開き、作り物の指摘の文（RV_PASTE・RV_FILE・
RV_NOHEAD。実物の審査の文は使わない）を読み込んで撮る。11-5 の★/Tech は「難易度を測る」の結果を使うので、プラグイン（NLM_RATING_DIR）があれば先に測る。

9章の AutoModder のタブ（09-7・09-8）は追加プラグイン nlm-automodder が要る。最初はプラグインの無い状態で取り込みの案内(09-8)を撮り、
次に一時のデータフォルダへプラグインを置いて［GitHub から取り込む］を押す（取り込みの要求は状態の問い合わせに差し替える＝ネットへは出ない）。
プラグインは、取り込み済みのフォルダ（plugins/automodder。中に current.json と版のフォルダ）を環境変数 NLM_AUTOMODDER_DIR で、
または配布の zip を NLM_AUTOMODDER_ZIP で指定する。省略時は配布フォルダ NLM-app/plugins/automodder を探し、無ければ 09-7 は撮らない。

MEDIA ライブラリ（3章・12章の MEDIA タブ）は、自動テストと同じ素材 tools/fixtures/media_lib（架空の曲）を一時フォルダの
「CustomLevels」へ写し、撮影用のデータフォルダの config/library.json に記録してから読み直させる（exe 版のフォルダ選択で
選んだのと同じ状態。JS から記録を増やす口は無い）。部品は tests/_lib/e2e_helpers.py の media_lib_*（tests/ 側は変えない）。
ネットへは出ない（tools/cdp.py が NLM_NO_NET=1）。全曲データ・NLM推定の★は見本の値（SAMPLE_DETAILS・media_lib_sample_extra）、
プレイ記録は見本の PlayerData.dat を書いて使う。

使い方: .venv-build/Scripts/python.exe tools/make_advanced_shots.py [--en] [章番号 or 画像の番号...]
        例: make_advanced_shots.py 03 09 で3章と9章の画像だけ保存（操作は最初から全部行う。別の起動で撮る章は、要らなければ起動しない）
            make_advanced_shots.py 03-9 09-7 で、その番号の画像だけ保存
        --en: 英語表示で撮って docs/images/tutorial-advanced-en/ へ保存する（英語版 docs/tutorial-advanced.en.md 用）
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tests" / "_lib"))   # MEDIA ライブラリの用意（e2e_helpers の media_lib_*。serve を import しない）
sys.path.insert(0, str(HERE.parent / "tests" / "e2e_nle"))   # NLE のクリップの位置・選択（nle_helpers。serve を import しない）
import make_tutorial_shots as mts  # noqa: E402
from cdp import Editor  # noqa: E402
import e2e_helpers as lib_h  # noqa: E402
import analysis_helpers as ana_h  # noqa: E402
import onset_helpers as on_h  # noqa: E402
import sepui_helpers as sep_h  # noqa: E402
import stem_helpers as st_h  # noqa: E402
import nle_helpers as nh  # noqa: E402
import review_helpers as rv_h  # noqa: E402
import replay_fixture as RF  # noqa: E402
import replay_helpers as rp_h  # noqa: E402

mts.OUT = HERE.parent / "docs" / "images" / ("tutorial-advanced-en" if mts.LANG == "en" else "tutorial-advanced")
# 上級編だけで文言から要素を探す所の、英語表示での文言（lang/en.json と同じ。基本編の表 mts.TEXT_EN に足す）
mts.TEXT_EN.update({
    "ラベルを変更": "Edit label",
    "親へジャンプ": "Jump to parent",
    "これを親にする": "Make this the parent",
    "リンクを解除": "Unlink",
    "他の難易度の同じ位置のクリップとリンク": "Link with clips at the same position in other difficulties",
    "ノーツを転送": "Send notes",
    "クリップを作る": "Create clips",
    "ノーツレーンを追加": "Add Notes lane",
})
W, H = mts.W, mts.H
RIGHT = mts.RIGHT
PLUGIN_DIR = Path(os.environ.get("NLM_RATING_DIR") or HERE.parent / "NLM-app" / "plugins" / "rating")
AM_DIR = Path(os.environ.get("NLM_AUTOMODDER_DIR") or HERE.parent / "NLM-app" / "plugins" / "automodder")   # 取り込み済みの AutoModder のプラグイン
AM_ZIP = os.environ.get("NLM_AUTOMODDER_ZIP")   # または配布の zip（中に plugin.json と exe）
VIEW3D = (400, 560, 1120, 520)   # 3Dビューの中央下（基本編と同じ切り取り）


def move_panel(ed, sel, left=1100):
    """パネルは画面右端に出る＝撮影範囲（右端の音量メーターの手前まで）からはみ出すので、左へ寄せる（見出しドラッグと同じ移動）"""
    ed.js(f"(()=>{{const p=document.querySelector({sel!r}); p.style.left='{left}px'; p.style.right='auto'; return 1}})()")
    ed.wait(0.3)


def box(ed, sels, pad=14, deep=False):
    """セレクタ（または [x,y,w,h]）の外接矩形＋余白を、撮影範囲 (x, y, w, h) にして返す。
    deep=True は中身の要素も含めて囲む（大きさ0の入れ物＝パイメニューは項目だけが見えている）"""
    rs = []
    for s in sels:
        if isinstance(s, (list, tuple)):
            rs.append({"x": s[0], "y": s[1], "w": s[2], "h": s[3]})
        else:
            q = f"[...document.querySelectorAll({s!r}), ...document.querySelectorAll({(s + ' *')!r})]" if deep else f"[...document.querySelectorAll({s!r})]"
            rs += ed.js(q + """
                .map(e=>e.getBoundingClientRect()).filter(r=>r.width>0&&r.height>0)
                .map(r=>({x:r.left,y:r.top,w:r.width,h:r.height}))""") or []
    if not rs:
        raise SystemExit(f"撮影範囲の要素が見つかりません: {sels}")
    x0 = max(0, min(r["x"] for r in rs) - pad); y0 = max(0, min(r["y"] for r in rs) - pad)
    x1 = min(RIGHT, max(r["x"] + r["w"] for r in rs) + pad); y1 = min(H, max(r["y"] + r["h"] for r in rs) + pad)
    return round(x0), round(y0), round(x1 - x0), round(y1 - y0)


def wait_until(ed, js, err, timeout=20):
    """js が真になるまで待つ（errは失敗時の文言。関数なら呼んで作る）"""
    for _ in range(int(timeout / 0.25)):
        if ed.js(js):
            ed.wait(0.3); return
        ed.wait(0.25)
    raise SystemExit(err() if callable(err) else err)


def hide_menu(ed):
    ed.js("(()=>{const m=document.getElementById('ctxmenu'); m.style.display='none'; return 1})()")
    ed.wait(0.2)


def menu_click(ed, text):
    """右クリックメニュー(#ctxmenu)の、textを含む項目をクリックする"""
    ok = ed.js(f"""(()=>{{const it=[...document.querySelectorAll('#ctxmenu *')].reverse()
        .find(e=>e.textContent.includes({text!r})&&e.getBoundingClientRect().height>0&&e.getBoundingClientRect().height<40); if(!it) return false; it.click(); return true}})()""")
    if not ok:
        menu = ed.js("document.getElementById('ctxmenu').innerText")
        raise SystemExit(f"メニュー項目が見つかりません: {text}（メニュー: {menu!r}）")
    ed.wait(0.4)


def menu_mark(ed, text, tid):
    """メニュー項目に撮影用のidを付ける（赤枠の対象にするため）"""
    return ed.js(f"""(()=>{{const it=[...document.querySelectorAll('#ctxmenu *')].reverse()
        .find(e=>e.textContent.includes({text!r})&&e.getBoundingClientRect().height>0&&e.getBoundingClientRect().height<40); if(it) it.id={tid!r}; return !!it}})()""")


def nle(ed, beat=None):
    return ed.js(f"window._dbgApp.nleScreen({'null' if beat is None else beat})")


def key_hold(ed, key, code, vk):
    ed.call("Input.dispatchKeyEvent", type="keyDown", key=key, code=code, text=key, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)


def key_release(ed, key, code, vk):
    ed.call("Input.dispatchKeyEvent", type="keyUp", key=key, code=code, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)


MEDIA_W = 1150     # 詳細表示を撮る時の MEDIA の幅（既定の列が全部入る幅。上限は画面の幅の6割）
LIB_SIDE_W = 120   # 詳細表示を撮る時の左のカタログの幅
# 環境設定のプレイ記録の欄の場所。撮影では一時のデータフォルダ（PC のユーザー名を含む）になるので、既定の場所の例に置き換えて撮る
PLAY_PATH_SHOWN = r"C:\Users\YourName\AppData\LocalLow\Hyperbolic Magnetism\Beat Saber\PlayerData.dat"


def lib_col_rect(ed, col):
    """詳細表示の列（見出し〜最後の行）の画面上の矩形 [x, y, w, h]"""
    return ed.js(f"""(()=>{{ const h=document.querySelector('#libTable .ltH[data-col={col}]').getBoundingClientRect();
      const rows=[...document.querySelectorAll('#libTable .ltRow')].filter(e=>e.style.display!=='none').map(e=>e.getBoundingClientRect().bottom);
      return [h.left, h.top, h.width, Math.max(...rows)-h.top]; }})()""")


def lib_row_xy(ed, name, diff):
    """詳細表示の、曲名 name・難易度 diff の行の曲名のあたりの画面座標"""
    p = ed.js(f"""(()=>{{ const el=[...document.querySelectorAll('#libTable .ltRow')].find(e=>e._row&&e._row.d&&e._row.item.entry
        &&e._row.item.entry.name==={name!r}&&e._row.d.diff==={diff!r}&&e.style.display!=='none'); if(!el) return null;
      const r=el.getBoundingClientRect(), n=document.querySelector('#libTable .ltH[data-col=name]').getBoundingClientRect();
      return {{x:n.left+60,y:r.top+r.height/2}}; }})()""")
    if not p:
        raise SystemExit(f"詳細表示に {name} / {diff} の行がありません")
    return p["x"], p["y"]


def media_pane_clip(ed, top=22):
    """MEDIA のペインの範囲（上は番号の丸が入るようにメニューバーの下端まで広げる）"""
    r = t_rect(ed, "#pvpane")
    return 0, top, round(r["x"] + r["w"] + 4), round(r["y"] + r["h"] + 4 - top)


def eo_band(g, track):
    """nleScreen の結果 g から、ノーツのレーン track（内部の段）の溝の単独編集の帯の画面の矩形（{x,y,w,h}・表示窓に見えている所）"""
    b = next((b for b in g["eo"] if b["t"] == track), None)
    if not b:
        raise RuntimeError(f"段{track}の単独編集の帯が見えていません")
    return b


def t_rect(ed, sel):
    return ed.js(f"(()=>{{const r=document.querySelector({sel!r}).getBoundingClientRect();return {{x:r.left,y:r.top,w:r.width,h:r.height}}}})()")


def hide_toast(ed):
    """画面の下の知らせ（✅/⚠）を消す（撮る画像に写さない）"""
    ed.js("(e=>{e.style.display='none'; return 1})(document.getElementById('errToast'))")


def edit_only(ed, t):
    """3章「単独編集」（03-2b・03-2c）。今までのノーツは Notes 1（段1）にあるので、空いている上の Notes 2（段0）を単独編集にして3Dにノーツを置き、Notes 1 のノーツをクリックして帯を出す。撮った後は元へ戻す"""
    n0 = ed.js("window._dbgApp.state().counts.notes")
    if not ed.js("(g=>g.lanes.n===2&&g.clips.every(c=>c.lk!=='n'||c.track===1))(window._dbgApp.nle())"):
        raise SystemExit(f"Notes 2 が空いていません: {ed.js('window._dbgApp.nle().clips')}")
    g = nle(ed)
    b = eo_band(g, 0)
    sw = (b["x"] + 14, b["y"] + b["h"] / 2)   # Notes 2（内部の段0＝一番上）の溝の2段目の単独編集の帯のスイッチ
    ed.click(*sw)
    wait_until(ed, "window._dbgApp.nle().editOnly===0", "単独編集のスイッチが入りません")
    mts.seek_to(ed, 4.5)
    mts.place_note(t, 0, 2, 0, 8)   # 赤と青のドット（向きの警告を出さない）。上の段の両端＝奥の Notes 1 のノーツと画面で重ならない所
    mts.place_note(t, 3, 2, 1, 8)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n0 + 2}&&window._dbgApp.nle().clips.some(c=>c.lk==='n'&&c.track===0)",
               lambda: f"単独編集のレーンに置けません: {n0} → {ed.js('window._dbgApp.state()')} {ed.js('window._dbgApp.nle().clips')} {ed.errors()}")
    # ---- 03-2b: NLE（①スイッチ ②単独編集のレーン） ----
    ed.move(1700, 1060); ed.wait(0.4)
    g = nle(ed)
    x17 = nle(ed, 17)["x"]
    lane = [g["left"] + g["gut"], g["notes"][0], x17 - g["left"] - g["gut"], g["laneH"]]
    b = eo_band(g, 0)
    t.shot("03-2b-edit-only-lane", marks=json.dumps([
        {"t": [b["x"], b["y"], b["w"], b["h"]], "n": 1, "at": "l", "pad": 2},
        {"t": lane, "n": 2, "at": "r", "pad": -1}]),
        clip=(round(g["left"]) - 46, round(g["ruler"]) - 6, round(x17 - g["left"]) + 92, round(g["lights"][0] - g["ruler"]) + 12))
    # ---- 03-2c: 3D（他のレーンのノーツをクリック→①帯 ②隅の表示） ----
    objs = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["inView"] and o["tr"] != 0]
    o = next((o for o in objs if abs(o["beat"] - 6) < 1e-6 and o["c"] == 0), None)   # Notes 1 の拍6の赤
    if o is None:
        raise SystemExit(f"Notes 1 の拍6のノーツが画面にありません: {[(x['beat'], x['tr']) for x in objs]}")
    ed.move(o["sx"], o["sy"]); ed.wait(0.2); ed.click(o["sx"], o["sy"]); ed.wait(0.3)
    wait_until(ed, "document.getElementById('eoBand').classList.contains('on')", "単独編集の帯が出ません")
    m = t.rect("#eoBand .eoMsg"); ed.move(m["x"] + m["w"] / 2, m["y"] + m["h"] / 2); ed.wait(0.4)   # 帯の上にマウス＝自然に消えない
    t.shot("03-2c-edit-only-band", marks="[{t:'#eoBand',n:1,at:'l'},{t:'#eoInd',n:2,at:'r'}]",
           clip=box(ed, ["#eoBand", "#eoInd", [o["sx"] - 150, o["sy"] - 60, 300, 120]], pad=46))
    # 元へ戻す（置いた2つを取り消し、単独編集をオフにする）
    ed.move(960, 800); ed.wait(0.2)
    for _ in range(2):
        ed.key("z", ctrl=True); ed.wait(0.4)
    wait_until(ed, f"window._dbgApp.state().counts.notes==={n0}&&!window._dbgApp.nle().clips.some(c=>c.lk==='n'&&c.track===0)",
               "単独編集で置いたノーツを取り消せません")
    ed.click(*sw)
    wait_until(ed, "window._dbgApp.nle().editOnly===null", "単独編集をオフにできません")
    hide_toast(ed)
    mts.seek_to(ed, 16)


# 曲を解析（6章）の見本。テンポ: 今の設定（BPM 120・無音追加 0）と無音追加が違い、知らせ（整数・2番目の候補・段差・揺れ・裏拍）を全部含む
TEMPO_SHOT = dict(ana_h.TEMPO, bpm=120.0, raw_bpm=119.982, lead_ms=265.4, alt_lead_ms=515.4, family=120.0,
                  drift=[[0.0, 121.0], [8.0, 119.4]], alt={"bpm": 90.0, "ratio": 0.87})
TEMPO_SHOT.pop("unknown_future_field", None)


def _sections():
    """構成の見本（32拍＝basic.wav の長さ）: イントロ・Aメロ・Bメロ・サビ（★）を2回・アウトロ。細かい区切りは2拍ずつ"""
    sec = [(0, "S1", "イントロ"), (4, "S2", "Aメロ"), (8, "S3", "Bメロ"), (12, "S4", "サビ"),
           (16, "S2", "Aメロ"), (20, "S3", "Bメロ"), (24, "S4", "サビ"), (28, "S5", "アウトロ")]
    cnt = {lab: sum(1 for s in sec if s[1] == lab) for _, lab, _ in sec}
    sections = [{"start": b, "end": b + 4, "label": lab, "count": cnt[lab], "chorus": lab == "S4", "name": nm} for b, lab, nm in sec]
    groups = "A B C D E F G H C D E F G H I J".split()
    sims = {"C": 0.84, "D": 0.79, "E": 0.81, "F": 0.62, "G": 0.9, "H": 0.88}
    segments = []
    for i, gname in enumerate(groups):
        others = [j * 2 for j, x in enumerate(groups) if x == gname and j != i]
        segments.append({"start": i * 2, "end": i * 2 + 2, "group": gname, "count": groups.count(gname),
                         "best": others[0] if others else None, "sim": sims.get(gname) if others else None})
    return {"version": 1, "sub": 4, "chorus": ["G", "H"], "sections": sections, "segments": segments}


STRUCT_SHOT = _sections()
RENAMED = "Guitar solo" if mts.LANG == "en" else "ギターソロ"   # 6章で S3 に付け直す名前


def sec_rect(ed, b0, b1, row="sec"):
    """帯の拍 b0〜b1 の、セクションの段（row='sec'）か細かい区切りの段（'seg'）の矩形 [x, y, w, h]"""
    a, b = ed.js(f"window._dbgApp.anaScreen({b0})"), ed.js(f"window._dbgApp.anaScreen({b1})")
    y0, h = (a["top"] + 3, 18) if row == "sec" else (a["top"] + 24, 13)
    return [a["x"], y0, b["x"] - a["x"], h]


def song_analysis(ed, t):
    """6章「曲を解析（テンポと構成）」（06-1〜06-8。06-7・06-8 は解析からクリップを作る）。撮った後は Ctrl+Z でクリップ・帯・名前・マーカーを戻す"""
    n0 = ed.js("window._dbgApp.state().counts.notes")
    if ed.js("window._dbgApp.nle().markers.length") or ed.js("window._dbgApp.analysis().data"):
        raise SystemExit("曲を解析の前にマーカーか解析の結果があります")
    running = lambda p: {"ok": True, "state": "running", "stage": "tempo", "progress": p}
    ana_h.ana_mock(ed, tempo=TEMPO_SHOT, structure=STRUCT_SHOT,
                   status_t1=[running(0.4), {"waitFor": "t", "then": running(0.7)}] + ana_h.status_seq("tempo", TEMPO_SHOT))
    ana_h.guide_on(ed)   # 解析が終わった時の「次にやること」の案内を出す（テストの環境は既定で出さない）。06-3b を撮ったら戻す
    # ---- 06-1: 解析中（スペクトログラムの溝の［🎼 曲を解析］から）。①進み具合（文とバー） ②やめる ----
    t.click_el("#anaStartBtn")
    wait_until(ed, "(a=>a.running&&a.running.stage==='tempo'&&a.running.progress>=0.4)(window._dbgApp.analysis())", "解析中になりません")
    ed.move(1700, 1060); ed.wait(0.6)
    prog = ed.js("""(()=>{ const rs=['#anaMsg .amTxt','#anaMsg .amBar'].map(s=>document.querySelector(s).getBoundingClientRect());
      const x0=Math.min(...rs.map(r=>r.left)), y0=Math.min(...rs.map(r=>r.top));
      return [x0, y0, Math.max(...rs.map(r=>r.right))-x0, Math.max(...rs.map(r=>r.bottom))-y0]; })()""")
    t.shot("06-1-analyze-running", marks=json.dumps([{"t": prog, "n": 1, "at": "b"}, {"t": "#anaMsg .amBtn", "n": 2, "at": "b"}]),
           clip=box(ed, ["#overview", "#specPane"], pad=40))
    # ---- 06-2: テンポの確認の画面 ----
    ana_h.ana_go(ed, "t")
    wait_until(ed, "!!document.querySelector('#dirtyDlg.anaTempo')", "テンポの確認の画面が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    # 行に撮影用の印を付ける（①提案 ②今の設定 ③無音追加の内わけ ④段差 ⑤揺れ ⑥裏拍 ⑦補足 ⑧ボタン）
    ed.js("""(()=>{ const L=[...document.querySelectorAll('#dirtyDlg.anaTempo .atLine')];
      const warn=L.filter(e=>e.classList.contains('atWarn'));
      const uni=(es)=>{ const rs=es.map(e=>e.getBoundingClientRect()); const x0=Math.min(...rs.map(r=>r.left)), y0=Math.min(...rs.map(r=>r.top));
        return [x0, y0, Math.max(...rs.map(r=>r.right))-x0, Math.max(...rs.map(r=>r.bottom))-y0]; };
      window.__tutAt={prop:uni([L[1]]), cur:uni([L[2]]), note:uni(L.slice(L.indexOf(warn[2])+2)), step:uni([warn[0]]),
        drift:uni([warn[1], L[L.indexOf(warn[1])+1]]), off:uni([warn[2], L[L.indexOf(warn[2])+1]]),
        btns:uni([...document.querySelectorAll('#dirtyDlg.anaTempo .ddBtns button')]), lead:uni([document.querySelector('#dirtyDlg.anaTempo .atLead')])};
      return 1; })()""")
    at = ed.js("window.__tutAt")
    if not all(at.values()):
        raise SystemExit("テンポの確認の画面の行が見本と合いません: " + str(ana_h.dialog_lines(ed)))
    marks = [{"t": at[k], "n": i + 1, "at": "l", "pad": 3} for i, k in enumerate(("prop", "cur", "lead", "step", "drift", "off", "note", "btns"))]
    t.shot("06-2-tempo-dialog", marks=json.dumps(marks), clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el("#dirtyDlg button[data-v=none]")   # 適用しない（BPM 120 のまま構成を解析）
    ana_h.wait_band(ed, len(STRUCT_SHOT["sections"]))
    hide_toast(ed)
    # ---- 06-3b: 解析が終わった時の「次にやること」の案内（①手順 ②ボタンの場所の画像 ③次から出さない ④わかった） ----
    wait_until(ed, f"(i=>!!i&&i.complete&&i.naturalWidth>0)(document.querySelector('{ana_h.GUIDE} .agFig img'))", "解析が終わった時の案内が出ません")
    ed.move(1700, 1060); ed.wait(0.4)
    t.shot("06-3b-analysis-guide", marks=json.dumps([
        {"t": f"{ana_h.GUIDE} .agList", "n": 1, "at": "l"}, {"t": f"{ana_h.GUIDE} .agFig", "n": 2, "at": "l"},
        {"t": f"{ana_h.GUIDE} .agChk", "n": 3, "at": "l"}, {"t": f"{ana_h.GUIDE} .ddBtns button.pri", "n": 4, "at": "l"}]),
        clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el(f"{ana_h.GUIDE} .ddBtns button.pri")   # わかった（閉じると溝のボタンが少しの間光る）
    wait_until(ed, f"!document.querySelector('{ana_h.GUIDE}')", "案内を閉じられません")
    wait_until(ed, "!document.getElementById('anaClipsBtn').classList.contains('glow')", "溝のボタンの光が消えません", timeout=10)
    ed.js("localStorage.setItem('bsnm_anaGuide','0');true")   # テストの環境と同じ（案内を出さない）へ戻す
    # ---- 06-3: 構成の帯（①同じ番号 ②★サビの候補 ③細かい区切り ④⋯ ⑤クリップを作る） ----
    ed.move(1700, 1060); ed.wait(0.4)
    t.shot("06-3-structure-band", marks=json.dumps([
        {"t": sec_rect(ed, 4, 8), "n": 1, "at": "tr", "pad": 1, "dy": -17}, {"t": sec_rect(ed, 16, 20), "n": 1, "at": "tr", "pad": 1, "dy": -17},
        {"t": sec_rect(ed, 12, 16), "n": 2, "at": "tr", "pad": 1, "dy": -17}, {"t": sec_rect(ed, 24, 28), "n": 2, "at": "tr", "pad": 1, "dy": -17},
        {"t": sec_rect(ed, 0, 32, "seg"), "n": 3, "at": "b", "pad": 1}, {"t": "#anaMenuBtn", "n": 4, "at": "l", "pad": 2},
        {"t": "#anaClipsBtn", "n": 5, "at": "l", "pad": 2}]),   # 下は［✂ 終わりを詰める］に重なる
        clip=box(ed, ["#overview", "#specPane"], pad=40))
    # ---- 06-4: 帯の右クリックのメニュー ----
    x, y = ana_h.band_point(ed, 6)
    ed.click(x, y, button="right"); ed.wait(0.4)
    n = ed.js("(()=>{ const bs=[...document.querySelectorAll('#ctxmenu > button')]; bs.forEach((b,i)=>b.id='tutAm'+i); return bs.length; })()")
    if n != 6:
        raise SystemExit(f"帯の右クリックのメニューの項目が見本と違います（{n}）: {ed.js('document.getElementById(`ctxmenu`).innerText')!r}")
    t.shot("06-4-band-menu", marks=json.dumps([{"t": f"#tutAm{i}", "n": i + 1, "at": "r", "pad": 1} for i in range(n)]),
           clip=box(ed, ["#ctxmenu", [x - 160, y - 30, 320, 50]], pad=40))
    hide_menu(ed)
    # ---- 06-5: S3 の名前を付け直してから、マーカーへ書き出す ----
    x, y = ana_h.band_point(ed, 10)
    ed.click(x, y); ed.click(x, y, count=2)
    wait_until(ed, "document.activeElement&&document.activeElement.tagName==='INPUT'&&document.activeElement.style.position==='fixed'", "名前の入力欄が出ません")
    ed.js("(i=>{i.select(); return 1})(document.activeElement)")
    ed.call("Input.insertText", text=RENAMED)
    ed.key("Enter"); ed.wait(0.3)
    wait_until(ed, f"window._dbgApp.analysis().labels.filter(s=>s.startsWith({json.dumps(RENAMED + ' S3')})).length===2", "名前を付け直せません")
    x, y = ana_h.band_point(ed, 30)
    ed.click(x, y, button="right"); ed.wait(0.4)
    menu_click(ed, mts.L("セクションの頭にマーカーを書き出す"))
    wait_until(ed, "window._dbgApp.nle().markers.length===8", "マーカーへ書き出せません")
    hide_toast(ed)
    ed.move(1700, 1060); ed.wait(0.4)
    g = nle(ed)
    t.shot("06-5-markers", marks=json.dumps([
        {"t": [g["left"] + g["gut"], g["marker"], g["w"] - g["gut"], g["lanes"] - g["marker"]], "n": 1, "at": "tr", "pad": 0},   # 左は高さのスライダーに重なる
        {"t": sec_rect(ed, 8, 12), "n": 2, "at": "tr", "pad": 1, "dy": -17}, {"t": sec_rect(ed, 20, 24), "n": 2, "at": "tr", "pad": 1, "dy": -17}]),
        clip=box(ed, ["#ndcv", "#overview", "#specPane"], pad=40))
    # ---- 06-6: 目盛りが変わった（BPM を1つ上げる。BPM の欄は履歴に積まないので、撮った後に1つ下げて戻す） ----
    t.click_el("#bpmField .bfA[data-k=up]")
    wait_until(ed, "window._dbgApp.analysis().stale&&window._dbgApp.analysis().msg!==''", "目盛りが変わった知らせが出ません")
    ed.move(1700, 1060); ed.wait(0.5)
    t.shot("06-6-stale", marks="[{t:'#anaMsg',n:1,at:'l'}]", clip=box(ed, ["#overview", "#specPane"], pad=40))
    t.click_el("#bpmField .bfA[data-k=dn]")
    wait_until(ed, "window._dbgApp.state().BPM===120&&!window._dbgApp.analysis().stale", "BPM を 120 に戻せません")
    # ---- 06-7: 解析からクリップを作る（帯の右クリック「クリップを作る…」の確認の画面。①単位 ②難易度 ③リンク ④まとめ） ----
    clips0 = len(ed.js("window._dbgApp.nle().clips"))
    x, y = ana_h.band_point(ed, 6)
    ed.click(x, y, button="right"); ed.wait(0.4)
    menu_click(ed, mts.L("クリップを作る"))
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-ana=clips] .ddBtns button')", "解析からクリップを作る画面が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    ed.js("""(d=>{ const o=d.querySelectorAll(':scope > .lkOpts'); o[0].id='tutAcUnit'; o[1].id='tutAcLink'; return o.length; })
      (document.querySelector('#dirtyDlg[data-ana=clips]'))""")
    t.shot("06-7-clips-dialog", marks=json.dumps([{"t": "#tutAcUnit", "n": 1, "at": "l"}, {"t": "#dirtyDlg .acDiffs", "n": 2, "at": "l"},
                                                  {"t": "#tutAcLink", "n": 3, "at": "l"}, {"t": "#dirtyDlg .acSum", "n": 4, "at": "l"}]),
           clip=box(ed, ["#dirtyDlg"], pad=50))
    # ---- 06-8: 作った後の NLE（①クリップを作ったレーン＝空いていた Notes 2 ②単独編集）。撮ったら Ctrl+Z 1回で戻す ----
    t.click_el("#dirtyDlg[data-ana=clips] .ddBtns button.pri")
    wait_until(ed, f"window._dbgApp.nle().clips.length>{clips0}&&window._dbgApp.nle().editOnly===0", "解析からクリップを作れません")
    hide_toast(ed)
    ed.move(1700, 1060); ed.wait(0.4)
    g = nle(ed)
    b = eo_band(g, 0)
    t.shot("06-8-clips-made", marks=json.dumps([
        {"t": [g["left"] + g["gut"], g["notes"][0], g["w"] - g["gut"], g["laneH"]], "n": 1, "at": "tr", "pad": 1},
        {"t": [b["x"], b["y"], b["w"], b["h"]], "n": 2, "at": "l", "pad": 2}]),
        clip=(round(g["left"]) - 46, round(g["ruler"]) - 6, round(min(RIGHT, g["left"] + g["w"] + 10) - g["left"]) + 46,
              round(g["lights"][0] - g["ruler"]) + 12))
    nh.nle_mouse(ed); ed.key("z", ctrl=True)
    wait_until(ed, f"window._dbgApp.nle().clips.length==={clips0}&&window._dbgApp.nle().editOnly===null", "作ったクリップを Ctrl+Z で戻せません")
    hide_toast(ed)
    # 元へ戻す（マーカーの書き出し・名前の付け直し・帯の到着を1つずつ Ctrl+Z）
    ed.move(960, 800); ed.wait(0.2)
    for cond in ("window._dbgApp.nle().markers.length===0", "!window._dbgApp.analysis().labels.some(s=>s.startsWith(" + json.dumps(RENAMED) + "))",
                 "!window._dbgApp.analysis().data&&!window._dbgApp.analysis().shown"):
        ed.key("z", ctrl=True)
        wait_until(ed, cond, f"Ctrl+Z で戻せません: {cond}")
    if ed.js("window._dbgApp.state().counts.notes") != n0 or ed.js("window._dbgApp.prev().leadInMs") != 0:
        raise SystemExit("曲を解析の後に、ノーツか無音追加が変わっています")
    hide_toast(ed)


# ---- 6章「打点でノーツを置く（ONSET）」（06-9〜06-13）。別の起動で撮る（打点のデータ・分割「打点」・ノーツを他の画像へ持ち込まない） ----
# 見本の曲の打点（作り物・BPM 120・32 拍）: イントロ（0〜4・ドラムだけ）・Aメロ（4〜12）・サビ（12〜20）・間奏（20〜24・ドラムの 3 連符）・サビ（24〜32）。
# 拍（1/4・1/3）で書き、分けた音（波形の材料）も同じ拍から作る
_THIRD = 1 / 3
_ON_VERSE = [(0, 900, .45, 640), (.75, 820, .4, 660), (1.5, 880, .4, 670), (2, 900, .45, 640), (3, 860, .4, 620), (3.5, 840, .4, 640)]
_ON_CHORUS = [(0, 1000, .4, 690), (.5, 930, .22, 710), (.75, 600, .2, 690), (1, 960, .65, 720), (1.75, 900, .65, 710), (2.5, 920, .22, 690),
              (2.75, 620, .2, 710), (3, 980, .7, 740), (3.75, 560, .2, 720)]   # 強さ 600 前後の 1/4 拍の物は、量 50% では選ばれない＝空の枠
# Aメロの歌の弱い打点（前の音の続きに見える物＝量を 50% より上げると出てくる）: (拍, 強さ, 長さ, 高さ, 立ち上がり×1000)
_ON_WEAK = [(.5, 800, .2, 640, 780), (2.5, 800, .3, 660, 620)]


def onset_song():
    """見本の打点の形（tests/_lib/onset_helpers.py の sample_onsets と同じ作り方）と、分けた音を作るための拍の表"""
    vocal, weak = [], []
    for s in (4, 8):
        vocal += [(s + b, v, ln, m) for b, v, ln, m in _ON_VERSE]
        weak += [(s + b, v, ln, m, r) for b, v, ln, m, r in _ON_WEAK]
    for s in (12, 16, 24, 28):
        vocal += [(s + b, v, ln, m + (20 if s in (16, 28) and b >= 1 else 0)) for b, v, ln, m in _ON_CHORUS]
    rise = {v[0]: 1300 for v in vocal}
    rise.update({w[0]: w[4] for w in weak})
    vocal = sorted([v + (0,) for v in vocal] + [w[:4] + (1,) for w in weak])
    fill = range(20, 24)   # 間奏
    kick = [(b, 1000 if b % 4 == 0 else 850) for b in range(32) if b in fill or b < 4 or b >= 12 or b % 2 == 0]
    kick += [(b + 2.5, 700) for b in range(12, 32, 4) if b not in fill]
    snare = [(b, 920) for b in range(1, 32, 2)] + [(22 + k * _THIRD, 760) for k in (1, 2, 4, 5)]
    hihat = [(b / 2, 700 if b % 2 else 480) for b in range(64) if b // 2 not in (22, 23)] + [(22 + k * _THIRD, 520) for k in range(6)]
    bass = [(b / 2, 850 if b % 4 == 0 else 600) for b in range(24, 64) if b % 2 == 0 or b // 2 not in fill] + [(b, 800) for b in range(4, 12, 2)]
    other = [(b, 800) for b in range(0, 32, 2)] + [(b + .5, 550) for b in list(range(12, 20)) + list(range(24, 32))]
    parts = {"kick": kick, "snare": snare, "hihat": hihat, "bass": bass, "other": other, "vocal": vocal}
    ons = {"ver": 1, "calc": 2, "unit": list(on_h.UNIT), "dur": 16.0, "audio": st_h.song_id(), "sep": "sample",
           "parts": {k: on_h._pack(v, k == "vocal") for k, v in parts.items()}}
    ons["parts"]["vocal"].update(rise=[rise[v[0]] for v in vocal], dip=[60 if rise[v[0]] > 1000 else 5 for v in vocal])
    return ons, parts


def onset_stems(ed, parts):
    """見本の打点の拍で鳴る、作り物の分けた音（ラインの後ろの波形の材料）を、撮影のサーバーの一時の置き場へ置く（st_h.use_root の後に呼ぶ）"""
    import numpy as np
    import soundfile as sf
    d = Path(ed._serve.ANALYSIS.root, "stems", st_h.song_id())
    d.mkdir(parents=True, exist_ok=True)
    sr, rng = 22050, np.random.default_rng(1)
    noise = rng.standard_normal(sr * 2)

    def mix(rows):
        y = np.zeros(sr * 16 + sr)
        for beat, s, secs, tail in rows:
            i, n = round(beat * .5 * sr), round((secs + tail) * sr)
            tt = np.arange(n) / sr
            env = np.where(tt < secs, 1.0 - .35 * tt / max(secs, 1e-6), .65 * np.exp(-(tt - secs) / (tail / 4)))
            y[i:i + n] += .28 * s / 1000 * env * np.minimum(1, tt / .006) * np.sin(2 * np.pi * 220 * tt) * (1 + .25 * noise[:n])
        return np.clip(y[:sr * 16], -1, 1)
    stems = {"vocals": [(v[0], v[1], v[2] * .5, .08) for v in parts["vocal"]],
             "drums": [(b, s, .01, .16) for b, s in parts["kick"] + parts["snare"]] + [(b, s * .4, .005, .06) for b, s in parts["hihat"]],
             "bass": [(b, s, .15, .12) for b, s in parts["bass"]], "other": [(b, s * .7, .12, .5) for b, s in parts["other"]]}
    for k, rows in stems.items():
        y = mix(rows)
        sf.write(str(d / f"{k}.flac"), np.stack([y, y], axis=1), sr, format="FLAC")


def onset_struct():
    """見本の曲の構成（曲の解析の結果の形）"""
    sec = [(0, 4, "S1", "イントロ"), (4, 12, "S2", "Aメロ"), (12, 20, "S3", "サビ"), (20, 24, "S4", "間奏"), (24, 32, "S3", "サビ")]
    seg = [(0, "A"), (4, "B"), (8, "B"), (12, "C"), (16, "C"), (20, "D"), (24, "C"), (28, "C")]
    cnt = lambda rows, i, v: sum(1 for r in rows if r[i] == v)
    return {"version": 1, "sub": 4, "chorus": ["C"],
            "sections": [{"start": a, "end": b, "label": lab, "count": cnt(sec, 2, lab), "chorus": lab == "S3", "name": nm} for a, b, lab, nm in sec],
            "segments": [{"start": a, "end": a + 4, "group": g, "count": cnt(seg, 1, g), "best": None, "sim": None} for a, g in seg]}


def onset_place(ed, t):
    """06-12・06-13: T で分割「打点」にして、使う打点へ飛びながらノーツを置く。06-12 はツールバーの分割の一覧、06-13 は 3D の印（ひし形）"""
    sh = t.center("#splitH"); ed.drag(sh[0], sh[1], sh[0], sh[1] - 170, steps=6); ed.wait(0.6)   # 欄の高さを戻す
    mts.seek_to(ed, 11)
    t.click_el("#tbSnapBtn"); ed.wait(0.4)
    ed.js("[...document.querySelectorAll('#snaps .dirRow')].find(e=>e.textContent==='1/4').id='tutSnap4';true")
    t.click_el("#tutSnap4"); ed.wait(0.3)
    ed.move(960, 800); ed.key("t"); ed.wait(0.4)   # 数字の分割 1/4 →「打点・1/4」
    if not ed.js("(o=>o.on&&o.snap===0.25)(window._dbgApp.onsetSnap())"):
        raise SystemExit("T で分割「打点」に切り替わりません: " + str(ed.js("window._dbgApp.onsetSnap()")["label"]))
    beats = []
    for i, (x, y, c, d) in enumerate(((1, 0, 0, 1), (2, 0, 1, 1), (0, 1, 0, 0), (3, 1, 1, 0), (1, 0, 0, 1), (2, 0, 1, 1), (1, 1, 0, 0), (2, 1, 1, 0))):
        ed.move(960, 800); ed.key("ArrowRight"); ed.wait(0.3)
        beats.append(round(ed.js("window._dbgApp.state().cur"), 3))
        mts.place_note(t, x, y, c, d)
    print("置いた拍:", beats)
    t.click_el("#tbSnapBtn"); ed.wait(0.5)
    t.shot("06-12-onset-snap", marks="[{t:'#tbSnapBtn',n:1,at:'tr',dy:-10},{t:'#snaps .snapOnsetRow',n:2,at:'r'},{t:'#snaps .snapBase',n:3,at:'r'}]",
           clip=box(ed, ["#tbSnapPanel", "#tbSnapBtn"], pad=70))
    t.click_el("#tbSnapBtn"); ed.wait(0.3)
    for _ in range(len(beats) - 2):
        ed.move(960, 800); ed.key("ArrowLeft"); ed.wait(0.2)
    ed.move(1200, 300); ed.wait(1.5)   # マウスを 3D の外へ（置く予定のノーツを写さない）
    # ひし形の印の画面の位置（今の拍の次から 3 つ＝①の枠）。3D の位置を今のカメラで画面へ写す
    q = ed.js("""(()=>{ const r=document.querySelector('#main canvas').getBoundingClientRect(), cam=window._cam, V=cam.position.constructor;
      const L=window._dbgApp.onsetSnap().marks.list, cur=window._dbgApp.state().cur, ps=[];
      for(const m of L.filter(m=>m.beat>cur+1e-6).slice(0,3)) for(const x of m.x) for(const z of m.z){ const v=new V(x,m.y,z).project(cam);
        ps.push([r.left+(v.x+1)/2*r.width, r.top+(1-v.y)/2*r.height]); }
      const xs=ps.map(p=>p[0]), ys=ps.map(p=>p[1]), x0=Math.min(...xs), y0=Math.min(...ys); return [x0,y0,Math.max(...xs)-x0,Math.max(...ys)-y0]; })()""")
    t.shot("06-13-onset-3d", marks=json.dumps([{"t": q, "n": 1, "at": "r", "pad": 5}, {"t": "#tbSnapBtn", "n": 2, "at": "b"}]), clip=VIEW3D)


def onset_shots(ed, t):
    """6章「打点でノーツを置く（ONSET）」（06-9〜06-13）: 部品を入れる画面 → データの無い打点モード → 解析 → 打点モードの全体 → 分割の一覧 → 3D で置く。
    部品の状態・解析の応答は自動テストと同じ偽物（本物の部品は取らない）。寄せ直し（onsetSnap）・波形（stemWave）は撮影のサーバーの本物"""
    ons, parts = onset_song()
    st_h.use_root(ed)
    try:
        onset_stems(ed, parts)
        on_h.onset_on(ed)   # 「打点も解析する」（テストの環境はオフ）
        # ---- 06-9: 部品を入れる画面（①種類 ②この PC の GPU・空き・置き場 ③インストール）。データの無い打点モードの［🧩 部品を入れる…］から ----
        sep_h.sep_mock(ed, status=sep_h.sep_status())
        t.click_el("#nodeColModeLabel .mlItem[data-mode=onset]")
        wait_until(ed, "(o=>o&&o.shown&&o.empty==='noSep'&&o.sepBtn)(window._dbgApp.onsets())", "［部品を入れる…］が出ません")
        t.click_el("#onsetSepBtn")
        wait_until(ed, f"(d=>!!d&&d.dataset.phase==='choose')(document.querySelector('{sep_h.DLG}'))", "部品を入れる画面が出ません")
        ed.move(1700, 1060); ed.wait(0.4)
        t.shot("06-9-onset-install", marks=json.dumps([
            {"t": f"{sep_h.DLG} .siVars", "n": 1, "at": "l"}, {"t": f"{sep_h.DLG} .siInfo", "n": 2, "at": "l"},
            {"t": "#siInstall", "n": 3, "at": "b"}]), clip=box(ed, ["#dirtyDlg"], pad=50))
        sep_h.sep_close(ed)
        # ---- 06-10: データの無い打点モード（①見出しの ONSET ②［🎯 打点を解析］）。部品が入っている状態にして入り直す ----
        sep_h.sep_mock(ed, status=sep_h.sep_status(installed=True, pack=sep_h.sep_pack_info("cu128")))
        t.click_el("#nodeColModeLabel .mlItem[data-mode=nle]"); ed.wait(0.4)
        t.click_el("#nodeColModeLabel .mlItem[data-mode=onset]")
        wait_until(ed, "(o=>o&&o.shown&&o.startBtn)(window._dbgApp.onsets())", "［打点を解析］が出ません")
        ed.move(1700, 1060); ed.wait(0.4)
        nc = t.rect("#nodecol")
        t.shot("06-10-onset-start", marks="[{t:'#nodeColModeLabel .mlCur',n:1,at:'r',pad:4,dx:52},{t:'#onsetStartBtn',n:2,at:'r'}]",
               clip=(round(nc["x"]), round(nc["y"]), 1000, round(t.rect("#overview")["y"] - nc["y"])))
        # 曲の解析（テンポは今と同じ＝確認の画面なし）→ 続けて打点。結果は見本
        on_h.onset_mock(ed, ons, upload={"ok": True, "audioId": st_h.song_id()}, status_s1=ana_h.status_seq("structure", onset_struct()),
                        **st_h.stem_pass())
        ana_h.start_from_menu(ed)
        wait_until(ed, "(o=>o&&o.has&&o.fresh)(window._dbgApp.onsets())&&!window._dbgApp.analysis().running", "打点が届きません")
        # ---- 06-11: 打点モードの全体。上下の境目をドラッグして欄を高くし（歌が音の高さの箱になる）、最初のサビの 2 区間を選んで歌の量を上げる ----
        sh = t.center("#splitH"); ed.drag(sh[0], sh[1], sh[0], sh[1] + 170, steps=6); ed.wait(0.6)
        on_h.click_region(ed, 13); on_h.click_region(ed, 17, shift=True)
        on_h.set_amt(ed, "vocal", 0.58)
        b = on_h.btn(ed, "click", None); ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)   # ♪ 打点を鳴らす を入れる
        hide_toast(ed)
        ed.move(1700, 1060); ed.wait(1.5)
        rect = lambda kind, line, k=None: (lambda b: [b["x"], b["y"], b["w"], b["h"]])(on_h.btn(ed, kind, line, k))
        st = on_h.oscr(ed, 13)
        kd, kh = rect("drum", "drums", "kick"), rect("drum", "drums", "hihat")
        row = lambda y, h: [st["left"], y - h / 2, st["w"] - 4, h]   # 溝も含めた 1 行
        t.shot("06-11-onset-pane", marks=json.dumps([
            {"t": "#nodeColModeLabel .mlCur", "n": 1, "at": "r", "pad": 4, "dx": 52},   # 番号は INFO の右
            {"t": row(st["reg"], 26), "n": 2, "at": "l", "pad": 0, "dy": -8},
            {"t": rect("on", "vocal"), "n": 3, "at": "l", "pad": 3}, {"t": rect("amt", "vocal"), "n": 4, "at": "b", "pad": 2},
            {"t": rect("solo", "vocal"), "n": 5, "at": "r", "pad": 3},
            {"t": [kd[0], kd[1], kh[0] + kh[2] - kd[0], kd[3]], "n": 6, "at": "l", "pad": 3},
            {"t": row(st["used"], 28), "n": 7, "at": "l", "pad": 0, "dy": -6},
            {"t": rect("click", None), "n": 8, "at": "l", "pad": 3, "dy": 4}]),
            clip=(round(nc["x"]) - 46, round(nc["y"]), RIGHT, round(t.rect("#specPane")["y"] + 40 - nc["y"])))
        b = on_h.btn(ed, "click", None); ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
        onset_place(ed, t)
    finally:
        st_h.restore_root(ed)


LINK_NAME = "Chorus" if mts.LANG == "en" else "サビ"   # 3章でリンクするクリップの名前


def clip_rect(ed, c):
    """NLE のクリップの画面上の矩形 [x, y, w, h]（描き方と同じ: レーンの上端+4・高さはレーン-8）"""
    g = nle(ed)
    x0, x1 = nle(ed, c["beat"])["x"], nle(ed, c["beat"] + c["len"])["x"]
    return [x0, g["notes" if c["lk"] == "n" else "lights"][c["track"]] + 4, x1 - x0, g["laneH" if c["lk"] == "n" else "laneHL"] - 8]


def nle_deselect(ed):
    nh.nle_mouse(ed); ed.key("a")
    wait_until(ed, "window._dbgApp.nle().sel.length===0", "クリップの選択を外せません")


def nle_paste_at(ed, beat, track, link=False):
    """選んでいるクリップをコピーして拍 beat へ貼り付け（link=True はリンクして貼り付け）、貼ったクリップを返す"""
    ids0 = {c["id"] for c in nh.clips(ed, "n")}
    nh.nle_mouse(ed); ed.key("c", ctrl=True)
    ed.key("v", ctrl=True, shift=link)
    wait_until(ed, "!!window._dbgApp.nle().paste", "貼り付けの追従が始まりません")
    nh.hover(ed, beat, "n", track)
    ed.click(*nh.clip_xy(ed, {"beat": beat, "len": 0, "lk": "n", "track": track}))
    wait_until(ed, f"window._dbgApp.nle().clips.filter(c=>c.lk==='n').length==={len(ids0) + 1}", f"拍{beat}へ貼り付けられません")
    return next(c for c in nh.clips(ed, "n") if c["id"] not in ids0)


def clip_link(ed, t):
    """3章「リンクしたクリップ」（03-2d〜03-2g）と4章の難易度間コピーの確認（04-2）。
    Notes 1 の拍8〜12のクリップに名前を付け、コピーして拍20へ貼り付け → 2つを選んで K（親を選ぶ画面）→ 拍8を親にリンク →
    親を拍28へリンクして貼り付け（Ctrl+Shift+V）。この起動の最後に撮るので、元へは戻さない"""
    src = next((c for c in nh.clips(ed, "n") if c["beat"] == 8 and c["len"] == 4), None)
    if src is None:
        raise SystemExit(f"拍8〜12のクリップがありません: {nh.clips(ed, 'n')}")
    tr = src["track"]
    # 名前を付ける（右クリック「ラベルを変更…」→ その場の入力欄）
    ed.click(*nh.clip_xy(ed, src), button="right"); ed.wait(0.4)
    menu_click(ed, mts.L("ラベルを変更"))
    wait_until(ed, "!!document.querySelector('body > input[type=text]')", "クリップの名前の入力欄が出ません")
    ed.js(f"""(i=>{{ i.value={json.dumps(LINK_NAME)}; i.dispatchEvent(new KeyboardEvent('keydown',{{key:'Enter',bubbles:true}})); return 1; }})
      ([...document.querySelectorAll('body > input[type=text]')].pop())""")
    wait_until(ed, f"window._dbgApp.nle().clips.some(c=>c.label==={json.dumps(LINK_NAME)})", "クリップに名前を付けられません")
    # コピーして拍20へ（普通の貼り付け）→ 2つを選んで K
    nle_deselect(ed); nh.select(ed, src)
    b = nle_paste_at(ed, 20, tr)
    nle_deselect(ed); nh.select(ed, src); nh.select(ed, b, shift=True)
    nh.nle_mouse(ed); ed.key("k")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-lk=\"parent-link\"] .ddBtns button')", "親を選ぶ画面が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    ed.js("(e=>{e.id='tutLkOpts'; return 1})(document.querySelector('#dirtyDlg .lkOpts'))")
    # ---- 03-2d: 親を選ぶ画面（①候補・②リンクする） ----
    t.shot("03-2d-link-dialog", marks="[{t:'#tutLkOpts',n:1,at:'l'},{t:'#dirtyDlg .ddBtns button.pri',n:2,at:'l'}]",
           clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el("#dirtyDlg .ddBtns button.pri")   # 既定（拍の早い方＝拍8）を親に
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.link).length===2", "リンクできません")
    # 親を拍28へリンクして貼り付け（Ctrl+Shift+V）＝3つのリンク
    nle_deselect(ed); nh.select(ed, src)
    c3 = nle_paste_at(ed, 28, tr, link=True)
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.link).length===3", "リンクして貼り付けられません")
    nle_deselect(ed)
    hide_toast(ed)
    mts.seek_to(ed, 16)   # 再生ヘッド（赤い線）をリンクしたクリップに重ねない
    # ---- 03-2e: NLE（①親 ②子） ----
    ed.move(1700, 1060); ed.wait(0.4)
    cs = {c["id"]: c for c in nh.clips(ed, "n")}
    par, kids = cs[src["id"]], [cs[b["id"]], cs[c3["id"]]]
    if not par["par"] or any(k["par"] or k["link"] != par["link"] for k in kids):
        raise SystemExit(f"リンクの親子が見本と違います: {list(cs.values())}")
    g = nle(ed)
    # 枠は子の点線の外側に・番号はクリップの上（空いている Notes 2）に置く
    marks = [{"t": clip_rect(ed, par), "n": 1, "at": "tr", "pad": 5, "dy": -16}] + \
            [{"t": clip_rect(ed, k), "n": 2, "at": "tr", "pad": 5, "dy": -16} for k in kids]
    x_end = min(RIGHT, g["left"] + g["w"] + 24)
    t.shot("03-2e-link-clips", marks=json.dumps(marks),
           clip=(round(g["left"]) - 10, round(g["ruler"]) - 6, round(x_end - g["left"]) + 10, round(g["lights"][0] - g["ruler"]) + 12))
    # ---- 03-2g: 子の右クリックメニュー（①親へジャンプ ②これを親にする ③リンクを解除 ④他の難易度とリンク） ----
    x, y = nh.clip_xy(ed, kids[0], kids[0]["beat"] + 0.3)   # クリップの左寄り（メニューが画面の右端の撮影範囲からはみ出さない）
    ed.click(x, y, button="right"); ed.wait(0.4)
    for i, text in enumerate(("親へジャンプ", "これを親にする", "リンクを解除", "他の難易度の同じ位置のクリップとリンク")):
        if not menu_mark(ed, mts.L(text), f"tutLkM{i}"):
            raise SystemExit(f"子の右クリックに「{text}」がありません: {ed.js('document.getElementById(`ctxmenu`).innerText')!r}")
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("03-2g-link-menu", marks=json.dumps([{"t": f"#tutLkM{i}", "n": i + 1, "at": "r", "pad": 1} for i in range(4)]),
           clip=box(ed, ["#ctxmenu", clip_rect(ed, kids[0])], pad=56))
    hide_menu(ed)
    # ---- 03-2f: 3D で子のノーツをクリック → 帯 ----
    mts.seek_to(ed, 20)
    objs = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["inView"] and 20 <= o["beat"] < 24]
    if not objs:
        raise SystemExit("子のノーツが3Dに見えません")
    o = max(objs, key=lambda o: o["sy"])   # 一番手前（下）のノーツ
    ed.move(o["sx"], o["sy"]); ed.wait(0.2); ed.click(o["sx"], o["sy"])
    wait_until(ed, "(b=>!!b&&b.classList.contains('on'))(document.getElementById('lkBand'))", "子のノーツを触った帯が出ません")
    hide_toast(ed)
    m = t.rect("#lkBand .lkMsg"); ed.move(m["x"] + m["w"] / 2, m["y"] + m["h"] / 2); ed.wait(0.4)   # 帯の上にマウス＝自然に消えない
    t.shot("03-2f-link-kid-band", marks="[{t:'#lkBand',n:1,at:'l'}]",
           clip=box(ed, ["#lkBand", [o["sx"] - 150, o["sy"] - 60, 300, 120]], pad=46))
    ed.js("(b=>{b.classList.remove('on'); return 1})(document.getElementById('lkBand'))")
    # ---- 03-2h: 親を消す → 次の親を選ぶ画面（①候補 ②決定 ③キャンセル）。［キャンセル］で削除ごと取り消す ----
    mts.seek_to(ed, 16)
    nle_deselect(ed); nh.select(ed, cs[src["id"]])
    nh.nle_mouse(ed); ed.key("Delete")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-lk=\"parent-next\"] .ddBtns button')", "次の親を選ぶ画面が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    if ed.js("document.querySelectorAll('#dirtyDlg .ddBtns button').length") != 2:
        raise SystemExit("次の親を選ぶ画面に［キャンセル］がありません: " + str(ed.js("document.getElementById('dirtyDlg').innerText")))
    ed.js("""(d=>{ d.querySelector('.lkOpts').id='tutLkNext'; d.querySelector('.ddBtns button:not(.pri)').id='tutLkCancel'; return 1; })
      (document.getElementById('dirtyDlg'))""")
    t.shot("03-2h-link-next-parent", marks="""[{t:'#tutLkNext',n:1,at:'l'},{t:'#dirtyDlg .ddBtns button.pri',n:2,at:'b'},
      {t:'#tutLkCancel',n:3,at:'b'}]""", clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el("#tutLkCancel")
    wait_until(ed, f"!document.getElementById('dirtyDlgBg')&&window._dbgApp.nle().clips.some(c=>c.id==={json.dumps(src['id'])}&&c.par)",
               "［キャンセル］で親の削除を取り消せません")
    nle_deselect(ed)
    hide_toast(ed)
    # ---- 04-2: 難易度のメニュー「ノーツを転送 → Expert」の確認（①親の難易度に繋ぐ）。撮ったら取り消す ----
    ed.move(960, 800); ed.wait(0.2)
    t.click_el("#diffBar .dfSeg.on"); ed.wait(0.5)
    if not menu_mark(ed, mts.L("ノーツを転送"), "tutSend"):
        raise SystemExit("難易度のメニューが出ません")
    r = t.rect("#tutSend"); ed.move(r["x"] + 20, r["y"] + r["h"] / 2); ed.wait(0.5)
    ok = ed.js("""(()=>{ const b=[...document.querySelectorAll('#ctxmenu .ctxsub button')].find(b=>b.textContent.trim()==='→ Expert');
      if(!b) return false; b.click(); return true; })()""")
    if not ok:
        raise SystemExit("ノーツを転送の → Expert がありません")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-lk=\"copy\"] .ddBtns button')", "難易度間コピーの確認が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("04-2-diff-copy-link", marks="[{t:'#dirtyDlg .lkOpt',n:1,at:'l'}]", clip=box(ed, ["#dirtyDlg"], pad=50))
    ed.key("Escape")
    wait_until(ed, "!document.getElementById('dirtyDlgBg')", "難易度間コピーの確認を閉じられません")


def media_library(ed, t):
    """3章「MEDIA ライブラリ」と12章の環境設定の MEDIA タブ（03-3〜03-8・12-2）"""
    # 素材（架空の曲）を一時フォルダの CustomLevels へ写して記録する（カタログに「CustomLevels」と出る）。
    # Extras の画像・音楽は名前だけ分かりやすくする（見本の値は曲のフォルダ名で引くので影響しない）
    tmp = Path(tempfile.mkdtemp(prefix="nlm_shots_lib_"))
    try:
        lib = tmp / "CustomLevels"
        shutil.copytree(lib_h.MEDIA_LIB, lib)
        (lib / "Extras" / "art.png").rename(lib / "Extras" / "artwork.png")
        (lib / "Extras" / "loose.wav").rename(lib / "Extras" / "my-song.wav")
        lib_h.media_lib_load(ed, extra=lib_h.media_lib_sample_extra(), covers=2, details=lib_h.SAMPLE_DETAILS, paths=[lib])
        # 見本のプレイ記録（Alpha Song の Hard・Expert と Beta Song の Normal を遊んだ・Alpha Song はお気に入り）。
        # ハッシュはテストのサーバー（同じプロセスの serve.LIBRARY）の走査の結果から取る（Editor の起動後なので手元の config/ は触らない）
        import serve
        lid = next(x["id"] for x in ed.js("window._dbgApp.lib()")["libs"] if x["native"])
        hs = {k: serve.LIBRARY.get_map(lid, rel)["hash"].upper() for k, rel in (("a", "1a01 (Alpha Song - MapperA)"), ("b", "1b02 (Beta Song - MapperB)"))}
        rec = lambda k, df, plays, best, rank, fc: {"levelId": "custom_level_" + hs[k], "difficulty": df, "beatmapCharacteristicName": "Standard",
                                                   "highScore": best, "maxCombo": 50, "fullCombo": fc, "maxRank": rank, "validScore": True, "playCount": plays}
        pd = {"localPlayers": [{"levelsStatsData": [rec("a", 2, 12, 412345, 5, True), rec("a", 3, 5, 301234, 4, False), rec("b", 1, 3, 150000, 6, True)],
                                "favoritesLevelIds": ["custom_level_" + hs["a"]]}]}
        (Path(ed.data_dir) / "PlayerData.dat").write_text(json.dumps(pd), encoding="utf-8")
        ed.js("window._dbg.rt.libRefreshExtra().then(()=>true)")
        wait_until(ed, "[...Array(12).keys()].some(i=>!!((window._dbgApp.libCell(i,'plays')||{}).text))", "見本のプレイ記録が一覧に入りません")
        ed.move(1700, 1060); ed.wait(0.3)

        # ---- 03-3: グリッド（既定の幅）。フォルダを追加・カタログ・表示の切り替え・大きさ ----
        ed.js("""(()=>{ const c=[...document.querySelectorAll('#libList .libCat')].find(e=>e._lib&&e._lib.native); if(c) c.id='tutLibCat'; return !!c; })()""")
        t.shot("03-3-media-grid", marks="""[{t:'#libAddBtn',n:1,at:'tr'},{t:'#tutLibCat',n:2,at:'b'},
          {t:'#libViewSeg',n:3,at:'b'},{t:'#libSizeGrp',n:4,at:'b'}]""", clip=media_pane_clip(ed))

        # ---- 03-4: 詳細表示（MEDIA を広げ、カタログを少し狭め、★の降順に並べる） ----
        sv = t.center("#splitV"); ed.drag(sv[0], sv[1], MEDIA_W, sv[1]); ed.wait(0.8)
        t.click_el("#libViewSeg button[data-view=detail]"); ed.wait(0.6)
        ss = t.rect("#libSideSplit"); sx = ss["x"] + ss["w"] / 2
        ed.drag(sx, ss["y"] + 120, sx + (LIB_SIDE_W - t.rect("#libSide")["w"]), ss["y"] + 120); ed.wait(0.5)
        for _ in range(2):   # 1回目＝昇順 ▲・2回目＝降順 ▼
            t.click_el("#libTable .ltH[data-col=stars]"); ed.wait(0.4)
        # 既定の列が全部入るまで一覧の文字を小さくする（既定 13px。英語は見出しが長く、13px では右端のプレイ回数が切れる）
        for fs in (13, 12, 11):
            ed.js(f"(s=>{{ s.value={fs}; s.dispatchEvent(new Event('input')); return 1; }})(document.getElementById('libSize'))"); ed.wait(0.5)
            if ed.js("(e=>e.scrollWidth<=e.clientWidth+1)(document.getElementById('libTable'))"):
                break
        ed.move(1700, 1060); ed.wait(0.4)
        marks = [{"t": lib_col_rect(ed, "stars"), "n": 1, "at": "b", "pad": 1},
                 {"t": lib_col_rect(ed, "uploaded"), "n": 2, "at": "b", "pad": 1},
                 {"t": lib_col_rect(ed, "plays"), "n": 3, "at": "b", "pad": 1},
                 {"t": "#libSrc", "n": 4, "at": "r"}]
        t.shot("03-4-media-detail", marks=json.dumps(marks), clip=media_pane_clip(ed))

        # ---- 03-5: 列のメニュー（見出しの右クリック） ----
        x, y = t.center("#libTable .ltH[data-col=stars]")
        ed.click(x, y, button="right"); ed.wait(0.5)
        if not ed.js("!!document.getElementById('libColMenu')"):
            raise SystemExit("列のメニューが出ません")
        m, hn, hd = t.rect("#libColMenu"), t.rect("#libTable .ltH[data-col=name]"), t.rect("#libTable .ltHead")
        x0, y0 = hn["x"] - 4, hd["y"] - 6   # 表の左端（曲名の列）から、メニューの右下まで
        t.shot("03-5-media-columns", marks="[{t:'#libColMenu',pad:3}]",
               clip=(round(x0), round(y0), round(m["x"] + m["w"] + 24 - x0), round(m["y"] + m["h"] + 16 - y0)))
        ed.key("Escape"); ed.wait(0.3)

        # ---- 03-6: 検索とフィルター（★5以上） ----
        t.click_el("#libFiltBtn"); ed.wait(0.5)
        ed.js("(i=>{ i.value='5'; i.dispatchEvent(new Event('input')); return 1; })(document.querySelector('#libFiltPanel .lfRow[data-k=stars] .lfLo'))")
        ed.wait(0.6)
        ed.move(1700, 1060); ed.wait(0.3)
        t.shot("03-6-media-filter", marks="""[{t:'#libSearchBox',n:1,at:'tl'},{t:'#libFiltBtn',n:2,at:'tl'},
          {t:'#libCount',n:3,at:'b'},{t:'#libFiltClear',n:4,at:'b'}]""", clip=media_pane_clip(ed))
        t.click_el("#libFiltPanel .lfClose"); ed.wait(0.3)
        t.click_el("#libFiltClear"); ed.wait(0.5)

        # ---- 03-7: 🔍 の確認（全曲データに無い曲。送る前に出る） ----
        t.click_el("#libTable .ltLook"); ed.wait(0.6)
        if not ed.js("!!document.getElementById('dirtyDlg')"):
            raise SystemExit("🔍 の確認が出ません")
        t.shot("03-7-media-lookup", clip=box(ed, ["#dirtyDlg"], pad=30))
        t.click_el("#dirtyDlg button:not(.pri)"); ed.wait(0.4)

        # ---- 03-8: 行の右クリック（★を計算・NLM推定）。★の無い2曲の行（Alpha Song の Hard・Gamma V4）を Ctrl＋クリックで選んで開く ----
        x, y = lib_row_xy(ed, "Alpha Song", "Hard")
        ed.click(x, y); ed.wait(0.3)
        x2, y2 = lib_row_xy(ed, "Gamma V4", "Expert")
        ed.click(x2, y2, ctrl=True); ed.wait(0.3)
        ed.click(x, y, button="right"); ed.wait(0.5)
        n = ed.js("""(()=>{ const bs=[...document.querySelectorAll('#ctxmenu button')].filter(b=>b.textContent.trim().startsWith('★'));
          bs.forEach((b,i)=>b.id='tutRate'+i); return bs.length; })()""")
        if n != 2:
            raise SystemExit(f"行の右クリックに★を計算の項目がありません（{n}）")
        t.shot("03-8-media-row-menu", marks="[{t:'#tutRate0',n:1,at:'r'},{t:'#tutRate1',n:2,at:'r'}]",
               clip=box(ed, ["#ctxmenu", [x - 60, y - 40, 120, 80], [x2 - 60, y2 - 14, 120, 28]], pad=50))
        hide_menu(ed)

        # ---- 12-2: 環境設定の MEDIA タブ ----
        # exe 版の画面（［ファイルを選ぶ…］がある）で撮るため、exe 版の窓口（pywebview）のプレイ記録の選択だけを置く。撮った後に外す
        ed.js("window.pywebview={api:{lib_pick_playdata:async()=>null}};true")
        t.click_el("#mbSettings"); ed.wait(0.3); t.click_el(".mbMenu button[data-act=settings]"); ed.wait(0.6)
        t.click_el("#settingsBox .setTab[data-tab=media]")
        wait_until(ed, "!!document.getElementById('libPlayState').textContent&&!!document.getElementById('libNetState').textContent",
                   "環境設定の MEDIA タブの状態が出ません")
        ed.js(f"(e=>{{ e.textContent={PLAY_PATH_SHOWN!r}; e.title=e.textContent; return 1; }})(document.getElementById('libPlayPath'))")
        # ②は「★の計算を同時に何曲まで」の行と、その下の説明の行をまとめて囲む
        rate = ed.js("""(()=>{ document.getElementById('libNetOn').closest('.row').id='tutSetNet';
          document.getElementById('libPlayState').closest('.row').id='tutSetPlay';
          const a=document.getElementById('libRatePar').closest('.slRow'), b=a.nextElementSibling;
          const r1=a.getBoundingClientRect(), r2=b.getBoundingClientRect();
          return [r1.left, r1.top, Math.max(r1.right,r2.right)-r1.left, r2.bottom-r1.top]; })()""")
        t.shot("12-2-settings-media", marks=json.dumps([{"t": "#tutSetNet", "n": 1, "at": "l"}, {"t": rate, "n": 2, "at": "l"},
                                                         {"t": "#tutSetPlay", "n": 3, "at": "l"}]),
               clip=box(ed, ["#settingsBox"], pad=40))
        t.click_el("#settingsBox .setTab[data-tab=app]"); ed.wait(0.3)
        t.click_el("#settingsClose"); ed.wait(0.4)
        ed.js("delete window.pywebview;true")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---- 3章「曲データを読み込んだ時の知らせ」（03-9〜03-11）。曲名・作者は作り物 ----
BULK_NAME = "Sample Song"
# 合成の譜面（v3）の「曲データを読み込む」を始める（終わりを待たない。終われば window.__bulkDone）。O.gateAt の .dat を読む所で止まり、
# window.__gateOpen() で続く（読み込み中の画面を撮るため。tests/_lib/e2e_helpers.py の synth_load_js と同じ作りで、止める難易度を選べる）
_BULK_GATE_JS = r"""(()=>{
  const O=__OPTS__;
  const bm=(d,i)=>({_difficulty:d,_difficultyRank:1+2*i,_beatmapFilename:d+'Standard.dat',_noteJumpMovementSpeed:16,_noteJumpStartBeatOffset:0});
  const info={_version:'2.1.0',_songName:O.name,_songSubName:'',_songAuthorName:'NLM Tutorial',_levelAuthorName:'YourName',_beatsPerMinute:120,
    _songTimeOffset:0,_shuffle:0,_shufflePeriod:0,_previewStartTime:1,_previewDuration:2,_songFilename:'song.egg',_coverImageFilename:'',
    _environmentName:O.env,_difficultyBeatmapSets:[{_beatmapCharacteristicName:'Standard',_difficultyBeatmaps:O.diffs.map(bm)}]};
  const dat=()=>JSON.stringify({version:'3.3.0',bpmEvents:[],
    colorNotes:Array.from({length:16},(_,k)=>({b:4+k,x:1+(k%2),y:0,c:k%2,d:1,a:0})),bombNotes:[],obstacles:[],sliders:[],burstSliders:[],
    basicBeatmapEvents:Array.from({length:32},(_,k)=>({b:k,et:k%5,i:1,f:1}))});
  let open=null; const gate=new Promise(r=>{ open=r; }); window.__gateOpen=()=>{ open(); return true; };
  window.__bulkDone=false;
  (async()=>{
    const wav=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
    const dir={name:O.name, getFileHandle:async nm=>{
      if(nm===info._songFilename) return {name:nm,getFile:async()=>new File([wav],'basic.wav',{type:'audio/wav'})};
      if(!/\.dat$/.test(nm)) throw new DOMException('not found','NotFoundError');
      if(nm===O.gateAt) await gate;
      return {name:nm,getFile:async()=>new File([dat()],nm,{type:'application/json'})}; }};
    await window._dbg.rt.bulkLoadSongData({name:O.name,info,dir});
    window.__bulkDone=true; })();
  return true; })()"""
# v4 の曲の「曲データを読み込む」（tests/e2e/test_bulk_import.py の _LOAD_V4_JS と同じ。終わるまで待つ）
_LOAD_V4_JS = r"""(async()=>{
  const files=%s;
  const wav=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
  const dir={name:'v4_map', getFileHandle:async nm=>{
    if(nm==='song.ogg') return {name:nm,getFile:async()=>new File([wav],'basic.wav',{type:'audio/wav'})};
    if(!(nm in files)) throw new DOMException('not found','NotFoundError');
    return {name:nm,getFile:async()=>new File([JSON.stringify(files[nm])],nm,{type:'application/json'})}; }};
  await window._dbg.rt.bulkLoadSongData({name:'v4_map',native:true,entry:{},_v4:true,info:{},dir});
  return true; })()"""


def _v4_sample():
    """v4 の見本（03-10）: 3つの難易度（Hard だけ別の環境）・全難易度で共有するライトショーにライトボックス 3 グループ・Expert に NJS の変化 2 回。
    中身の番号はすべて合う（知らせに出したい物だけを入れる）。テンポは 120 BPM の区間 1 つ＝テンポの知らせは出ない"""
    def diff(beats, njs=()):
        return {"version": "4.1.0", "colorNotes": [{"b": b, "i": k % 2} for k, b in enumerate(beats)],
                "colorNotesData": [{"x": 1, "y": 0, "c": 0, "d": 1}, {"x": 2, "y": 0, "c": 1, "d": 1}],
                "bombNotes": [], "bombNotesData": [], "obstacles": [], "obstaclesData": [], "arcs": [], "arcsData": [], "chains": [], "chainsData": [],
                "njsEvents": [{"b": b, "i": k} for k, (b, _, _) in enumerate(njs)],
                "njsEventData": [{"p": 0, "e": e, "d": d} for _, e, d in njs]}
    names = (("Hard", 1), ("Expert", 0), ("ExpertPlus", 0))
    info = {"version": "4.0.1", "song": {"title": "Sample V4 Song", "subTitle": "", "author": "NLM Tutorial"},
            "audio": {"songFilename": "song.ogg", "songDuration": 16, "audioDataFilename": "AudioData.dat", "bpm": 120, "lufs": 0,
                      "previewStartTime": 1, "previewDuration": 2},
            "songPreviewFilename": "song.ogg", "coverImageFilename": "", "environmentNames": ["DefaultEnvironment", "KaleidoscopeEnvironment"],
            "colorSchemes": [],
            "difficultyBeatmaps": [{"characteristic": "Standard", "difficulty": d, "beatmapAuthors": {"mappers": ["YourName"], "lighters": []},
                                    "environmentNameIdx": e, "beatmapColorSchemeIdx": 0, "noteJumpMovementSpeed": 16, "noteJumpStartBeatOffset": 0,
                                    "beatmapDataFilename": d + ".beatmap.dat", "lightshowDataFilename": "Lightshow.dat"} for d, e in names],
            "customData": {}}
    n = round(32 * 60 / 120 * 44100)
    return {"Info.dat": info,
            "AudioData.dat": {"version": "4.0.0", "songChecksum": "", "songSampleCount": n, "songFrequency": 44100,
                              "bpmData": [{"si": 0, "ei": n, "sb": 0, "eb": 32}], "lufsData": []},
            "Lightshow.dat": {"version": "4.0.0", "basicEvents": [{"b": b, "i": 0} for b in range(0, 32, 2)], "basicEventsData": [{"t": 0, "i": 1, "f": 1}],
                              "colorBoostEvents": [], "colorBoostEventsData": [], "waypoints": [], "waypointsData": [], "indexFilters": [],
                              "lightColorEventBoxes": [], "lightColorEvents": [], "eventBoxGroups": [{"b": i, "g": i, "t": 1, "e": []} for i in range(3)],
                              "basicEventTypesWithKeywords": {"d": []}, "useNormalEventsAsCompatibleEvents": True},
            "Hard.beatmap.dat": diff([4, 6, 8, 10, 12, 14]),
            "Expert.beatmap.dat": diff([4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15], njs=((0, -1, 2), (8, 3, -2))),
            "ExpertPlus.beatmap.dat": diff([b / 2 for b in range(8, 32)])}


def tooltip_copy(ed, sel, tid="tutTip"):
    """sel の title（ツールチップ）の写しを、要素のすぐ下に吹き出しとして置く（本物のツールチップはブラウザが描くので撮れない）。画面の右端に入るよう左へ寄せる"""
    ed.js(f"""(()=>{{ const b=document.querySelector({sel!r}), r=b.getBoundingClientRect();
      const tip=document.createElement('div'); tip.id={tid!r}; tip.textContent=b.title;
      Object.assign(tip.style,{{position:'fixed',left:Math.round(r.left+10)+'px',top:Math.round(r.bottom+8)+'px',maxWidth:'460px',padding:'5px 9px',
        background:'#2b2b2b',color:'#f2f2f2',border:'1px solid #6e6e6e',borderRadius:'4px',font:'12px/1.45 "Segoe UI","Yu Gothic UI",sans-serif',
        whiteSpace:'pre-wrap',zIndex:99997,boxShadow:'1px 2px 6px rgba(0,0,0,.55)',pointerEvents:'none'}});
      document.body.appendChild(tip);
      const tr=tip.getBoundingClientRect(); if(tr.right>{RIGHT - 12}) tip.style.left=Math.max(8,{RIGHT - 12}-tr.width)+'px';
      return 1; }})()""")
    ed.wait(0.2)


def toast_copy(ed, tid="tutToast"):
    """画面の下の知らせ（数秒で消える）の写しを同じ位置に作り、本物を隠す"""
    ed.js(f"""(()=>{{ const e=document.getElementById('errToast'), r=e.getBoundingClientRect(), c=e.cloneNode(true); c.id={tid!r};
      Object.assign(c.style,{{left:r.left+'px',top:r.top+'px',bottom:'auto',transform:'none',width:r.width+'px'}});
      document.body.appendChild(c); e.style.display='none'; return 1; }})()""")
    ed.wait(0.2)


def bulk_notices(ed, t):
    """3章「曲データを読み込んだ時の知らせ」（03-9 読み込み中の画面・03-11 プレビューに無い環境の印・03-10 v4 の見本を読み込んだ後の知らせ）"""
    # ---- 03-9: 読み込み中の画面（Expert（2/3）の .dat を読む所で止める）。環境は 3D プレビューに無い Weave ----
    opts = {"name": BULK_NAME, "env": "WeaveEnvironment", "diffs": ["Hard", "Expert", "ExpertPlus"], "gateAt": "ExpertStandard.dat"}
    ed.js(_BULK_GATE_JS.replace("__OPTS__", json.dumps(opts)))
    wait_until(ed, "(b=>!!b&&b.classList.contains('on'))(document.getElementById('busyDlgBg'))", "読み込み中の画面が出ません")
    wait_until(ed, "/Expert\\b/.test(document.querySelector('#busyDlg .bdMsg').textContent)",
               lambda: "読み込み中の画面が Expert で止まりません: " + str(ed.js("document.querySelector('#busyDlg .bdMsg').textContent")))
    ed.move(1700, 1060); ed.wait(0.4)
    t.shot("03-9-bulk-loading", clip=box(ed, ["#busyDlg"], pad=40))
    ed.js("window.__gateOpen()")
    wait_until(ed, "window.__bulkDone&&!document.getElementById('busyDlgBg')", "曲データの読み込みが終わりません", timeout=60)

    # ---- 03-11: トップバーの環境の名前の横の ⚠ と、その説明（ツールチップの写し） ----
    hide_toast(ed)
    wait_until(ed, "!document.getElementById('sqEnvNoPv').hidden", "プレビューに無い環境の印（⚠）が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    tooltip_copy(ed, "#sqEnvBtn")
    t.shot("03-11-env-nopv", marks="[{t:'#sqEnvNoPv',pad:2}]", clip=box(ed, ["#diffTools", "#tutTip"], pad=24))
    ed.js("document.getElementById('tutTip').remove();true")

    # ---- 03-10: v4 の見本を、曲の無い新しい状態で読み込んだ後の知らせ ----
    ed.reload(clear_storage=False)   # 言語の設定は残す
    t = mts.Tut(ed)
    ed.js(_LOAD_V4_JS % json.dumps(_v4_sample()))
    wait_until(ed, "(e=>e.style.display==='block'&&/NJS/.test(e.textContent))(document.getElementById('errToast'))",
               lambda: "v4 の見本を読み込んだ後の知らせが出ません: " + str(ed.js("document.getElementById('errToast').textContent")))
    toast_copy(ed)
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("03-10-bulk-notice", clip=box(ed, ["#tutToast"], pad=30))
    ed.js("document.getElementById('tutToast').remove();true")


# ---- 10章「遊んだリプレイを見る（REPLAY）」（10-1〜10-4） ----
# 素材 rich を開き（テンポパートを外す＝下の注意）、INFO から本当に書き出して（ブラウザの中の仮想フォルダ）書き出しの控え（一時のデータフォルダの
# replays/）を作り、その版で遊んだことにした合成のリプレイ（.bsor）を一時のリプレイのフォルダ（tools/cdp.py の ed.replays_dir＝NLM_REPLAYS）に置いて、
# 本物の裏側（serve.py の /__replay/*）・本物の BL のリプレイアプリ（replay-viewer/blreplay/）で撮る。利用者の本物のリプレイ・プレイヤーは使わない
# （プレイヤーの番号は tests/_lib/replay_fixture.py の作り物・名前は RP_PLAYER）。リプレイの場所は一時フォルダ（PC のユーザー名を含む）なので、
# 一覧の下の表示だけ Steam の既定の場所（RP_DIR_SHOWN）・「（自動）」に置き換えて撮る。
# テンポパートを外す理由: BL のリプレイアプリ（2026-11 に写した版）は、最初の BPM 変化が拍 0 に無い譜面で、その変化より前の拍を後の BPM で
# 秒にしてしまう（拍16から BPM 150 の rich では拍1が 2 秒になる）＝ノーツの時刻がリプレイの出来事とずれて、ノーツが出ない。
# 一覧の3行: ①最新の書き出しで遊んだ Expert（再生して撮る物）②1つ前の書き出し（Hard の NJS を変える前）で遊んで途中でやめた Hard
# ③控えの無い版（灰色）。セイバーの動き（フレーム）は、切る時刻の前後に振りかぶる・振り抜く形を補って作る（_rp_frames）。
RP_PLAYER = "Player"
RP_DIR_SHOWN = r"C:\Program Files (x86)\Steam\steamapps\common\Beat Saber\UserData\BeatLeader\Replays"
RP_SRC_AUTO = {"ja": "（自動）", "en": "(automatic)"}   # lang の rp.src.auto
# 点の段 → 切った時の (振り始め, 振り終わり, 真ん中からの距離)。点＝70×振り始め＋30×振り終わり＋15×(1−距離÷0.3)（bsor.py の cut_score）
RP_CUT = {115: (1.0, 1.0, 0.0), 113: (1.0, 1.0, 0.04), 110: (1.0, 1.0, 0.1), 106: (1.0, 1.0, 0.18), 104: (1.0, 0.8, 0.1), 83: (0.86, 0.6, 0.2)}
# 素材 rich の Expert に合わせた出来事: (拍, 列, 段, 色, 向き, 点の種類（3 通常・4 アークの頭・5 アークの尾・6 チェーンの頭）, 結果（点の段・'bad'・'miss'）)
RP_PLAN = [
    (1, 1, 0, 0, 1, 3, 115), (1, 2, 0, 1, 1, 3, 113), (2, 1, 0, 0, 0, 3, 110), (2, 2, 0, 1, 0, 3, 106),
    (3, 0, 1, 0, 2, 3, "bad"), (3, 3, 1, 1, 3, 3, 115), (4, 1, 2, 0, 4, 3, 104), (4, 2, 2, 1, 5, 3, 115),
    (5, 0, 0, 0, 6, 3, 83), (5, 3, 0, 1, 7, 3, 113), (6, 1, 1, 0, 8, 3, 115), (6, 2, 1, 1, 8, 3, "miss"),
    (7.5, 1, 0, 0, 1, 3, 110), (10, 1, 2, 0, 1, 6, 115), (12, 2, 2, 1, 1, 6, 110),
    (14, 1, 0, 0, 1, 4, 115), (16, 1, 2, 0, 0, 5, 113), (17, 0, 1, 0, 2, 3, 110), (18, 2, 0, 1, 1, 4, 115),
    (19, 3, 1, 1, 3, 3, 106), (20, 2, 2, 1, 0, 5, "miss"), (22, 1, 0, 0, 1, 3, 115), (22, 2, 0, 1, 1, 3, 115),
    (24, 1, 1, 0, 8, 3, 113), (24, 2, 1, 1, 8, 3, 110),
]
# チェーンのつなぎ目（BL のリプレイアプリの番号の付け方: 頭の列・段・向き 8、最後だけ尾の列・段）: (拍, 列, 段, 色)
RP_LINKS = [(10 + 0.5 * i / 4, 1, 2 if i < 4 else 0, 0) for i in range(1, 5)] + [(12 + 0.5 * i / 3, 2, 2 if i < 3 else 0, 1) for i in range(1, 4)]
RP_BOMBS = [(8, 3, 0)]   # 当たったボム (拍, 列, 段)
RP_WALLS = [(9.2, 1)]    # 入った壁 (拍, 壁の番号)
# ②の Hard（途中でやめた＝5.5 秒まで）と、③の灰色の行（Expert をミス無く）
RP_PLAN_HARD = [(2, 1, 0, 0, 1, 3, 115), (3, 2, 0, 1, 1, 3, 113), (4, 0, 1, 0, 2, 3, 110), (5, 3, 1, 1, 3, 3, "miss"),
                (6, 1, 0, 0, 8, 3, 106), (8, 2, 0, 1, 1, 4, 115), (10, 2, 2, 1, 0, 5, 113)]
RP_PLAN_CLEAN = [p[:6] + (110 if p[6] in ("bad", "miss") else p[6],) for p in RP_PLAN]
RP_SWING = {0: (0, 1), 1: (0, -1), 2: (-1, 0), 3: (1, 0), 4: (-0.7, 0.7), 5: (0.7, 0.7), 6: (-0.7, -0.7), 7: (0.7, -0.7), 8: (0, -1)}


def _rp_sec(b):
    """拍 → 曲の秒（テンポパートを外した rich＝BPM 120）"""
    return b * 0.5


def _rp_quat(v):
    """前（0,0,1）を向き v へ回す回転（x,y,z,w）"""
    import math
    n = math.sqrt(sum(a * a for a in v)) or 1.0
    v = [a / n for a in v]
    d = v[2]
    if d > 0.999999:
        return (0.0, 0.0, 0.0, 1.0)
    ax = [-v[1], v[0], 0.0]   # (0,0,1)×v
    al = math.sqrt(ax[0] ** 2 + ax[1] ** 2) or 1.0
    ang = math.acos(max(-1.0, min(1.0, d)))
    s = math.sin(ang / 2)
    return (ax[0] / al * s, ax[1] / al * s, 0.0, math.cos(ang / 2))


def _rp_hand_keys(cuts, c):
    """その手の切る所 [(秒, 列, 段, 向き)] → 手の位置と刃の向きの鍵 [(秒, 位置, 向き)]（切る 0.16 秒前に振りかぶり・後に振り抜く）"""
    keys = [(0.0, (-0.3 if c == 0 else 0.3, 1.0, 0.25), (0.0, 0.35, 1.0))]
    for t, x, y, d in sorted(cuts):
        sx, sy = RP_SWING.get(d, (0, -1))
        hx, hy = (x - 1.5) * 0.45 + (-0.08 if c == 0 else 0.08), 0.6 + y * 0.5
        keys.append((t - 0.16, (hx - sx * 0.12, hy - sy * 0.15, 0.25), (-sx * 1.3, 0.25 - sy * 1.3, 1.0)))
        keys.append((t, (hx, hy, 0.3), (0.0, 0.25, 1.0)))
        keys.append((t + 0.16, (hx + sx * 0.12, hy + sy * 0.15, 0.28), (sx * 1.3, 0.25 + sy * 1.3, 1.0)))
    return sorted(keys, key=lambda k: k[0])


def _rp_at(keys, t):
    if t <= keys[0][0]:
        return keys[0][1], keys[0][2]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t <= b[0]:
            w = (t - a[0]) / max(1e-6, b[0] - a[0])
            w = w * w * (3 - 2 * w)
            return (tuple(a[1][i] + (b[1][i] - a[1][i]) * w for i in range(3)), tuple(a[2][i] + (b[2][i] - a[2][i]) * w for i in range(3)))
    return keys[-1][1], keys[-1][2]


def _rp_frames(cuts, end, fps=60):
    """フレーム（.bsor の 1 の区切り）: 頭は少し揺れるだけ・両手は _rp_hand_keys の鍵の間をなめらかにつなぐ"""
    import math
    import struct
    kl, kr = _rp_hand_keys(cuts[0], 0), _rp_hand_keys(cuts[1], 1)
    n = int(end * fps) + 1
    out = [struct.pack("<Bi", 1, n)]
    for i in range(n):
        t = min(end, i / fps)
        head = (0.04 * math.sin(t * 1.3), 1.62 + 0.02 * math.sin(t * 2.1), 0.0) + _rp_quat((0.05 * math.sin(t * 0.9), -0.12, 1.0))
        pl, vl = _rp_at(kl, t)
        pr, vr = _rp_at(kr, t)
        out.append(struct.pack("<fi", t, fps) + struct.pack("<7f", *head) + struct.pack("<7f", *(tuple(pl) + _rp_quat(vl)))
                   + struct.pack("<7f", *(tuple(pr) + _rp_quat(vr))))
    return b"".join(out)


def _rp_bsor(song, mapper, h, diff, plan, links=(), bombs=(), walls=(), end=15.9, ts=0, score=0):
    """合成の .bsor（BeatLeader の Open Replay Format。形は tests/_lib/replay_fixture.py の bsor_bytes と同じで、セイバーの動き・
    切った手（saberType）・点の段を足した物）"""
    import struct

    def s(x):
        b = x.encode("utf-8")
        return struct.pack("<i", len(b)) + b
    notes, cuts = [], {0: [], 1: []}
    for b, x, y, c, d, st, res in plan:
        t = _rp_sec(b)
        nid = RF.nid(st, x, y, c, d)
        if res == "miss":
            notes.append((nid, t + 0.15, t, RF.MISS, c, 0, 0, 0))
            continue
        if res == "bad":
            notes.append((nid, t + 0.01, t, RF.BAD, c, 0.5, 0.2, 0.2))
        elif st == 6:   # チェーンの頭（振り終わりは数えない・満点 85）
            notes.append((nid, t + 0.01, t, RF.GOOD, c, 1.0, 0.0, 0.0 if res == 115 else 0.1))
        else:
            notes.append((nid, t + 0.01, t, RF.GOOD, c) + RP_CUT[res])
        cuts[c].append((t, x, y, d))
    for b, x, y, c in links:
        notes.append((RF.nid(7, x, y, c, 8), _rp_sec(b) + 0.01, _rp_sec(b), RF.GOOD, c, 0.0, 0.0, 0.0))
    for b, x, y in bombs:   # ボムの番号: 点の種類 2・色 -1・向き 9（＝下 1 桁が 9）
        notes.append((2 * 10000 + x * 1000 + y * 100 - 10 + 9, _rp_sec(b) + 0.01, _rp_sec(b), RF.BOMB, 0, 0, 0, 0))
    notes.sort(key=lambda n: n[1])
    head = struct.pack("<iBB", RF.MAGIC, 1, 0)
    info = b"".join(s(x) for x in ["0.9.0", "1.40.8", str(ts), RF.PLAYER, RP_PLAYER, "steam", "Oculus", "Quest3", "Touch",
                                    h, song, mapper, diff]) + struct.pack("<i", score)
    info += s("Standard") + s("DefaultEnvironment") + s("") + struct.pack("<f?ffff", 17.0, False, 1.75, 0.0, 0.0, 1.0)
    ns = struct.pack("<Bi", 2, len(notes))
    for nid, t, sp, kind, c, before, after, dist in notes:
        ns += struct.pack("<iffi", nid, t, sp, kind)
        if kind in (RF.GOOD, RF.BAD):
            ns += struct.pack("<????f3fiff3f3f4f", True, kind == RF.GOOD, True, False, 4.0, 0, -1, 0, c, 0.0, 0.0,
                              0, 1, 0, 1, 0, 0, dist, 0.0, before, after)
    ws = struct.pack("<Bi", 3, len(walls)) + b"".join(struct.pack("<ifff", wid, 0.8, _rp_sec(b), _rp_sec(b) - 0.2) for b, wid in walls)
    return head + info + _rp_frames(cuts, end) + ns + ws + struct.pack("<Bi", 4, 0) + struct.pack("<Bi", 5, 0)


def _rp_write(folder, song, mapper, h, diff, plan, flags=(), **kw):
    """合成の .bsor を BeatLeader と同じ形の名前で folder に書く（ヘッダーの点は出来事から計算して入れる）"""
    import bsor
    data = _rp_bsor(song, mapper, h, diff, plan, **kw)
    data = _rp_bsor(song, mapper, h, diff, plan, score=bsor.base_score(bsor.parse(data)), **kw)
    (Path(folder) / RF.replay_name(song=song, diff=diff, h=h, ts=kw.get("ts", 0), flags=flags)).write_bytes(data)


def _rp_kept(ed):
    """書き出しの控え（音つき）→ [(hash, 書き出した時刻)] 古い順"""
    root = Path(ed.data_dir) / "replays" / "maps"
    out = []
    for p in root.glob("*/nlm.json") if root.is_dir() else ():
        m = json.loads(p.read_text(encoding="utf-8"))
        if m.get("egg"):
            out.append((p.parent.name, m.get("exportedAt") or 0))
    return sorted(out, key=lambda x: x[1])


def _rp_export(ed, t, n, first):
    """INFO の書き出しノードから書き出し（first＝出力フォルダを選んで名前を入れる）、書き出しの控えが n 個（音つき）になるまで待つ"""
    t.click_el("#nodeColModeLabel .mlItem[data-mode=info]"); ed.wait(1.5)   # 下の列の見出しの INFO を押す（Tab は NLE → 打点 → INFO と回る）
    if first:
        t.click_el("#infoWorld button.oPick"); ed.wait(1.0)
        t.click_el("#infoWorld input.oName"); ed.wait(0.2); t.type("RichTestSong"); ed.wait(0.3)
    ed.js("(()=>{const b=[...document.querySelectorAll('#infoWorld button')].find(x=>x.textContent.includes(" + repr(mts.L("カスタム曲書き出し"))
          + "));b.id='tutExportBtn';return 1})()")
    t.click_el("#tutExportBtn")
    for _ in range(120):
        if len(_rp_kept(ed)) >= n:
            break
        ed.wait(0.5)
    else:
        raise SystemExit(f"書き出しの控えが {n} 個になりません: {_rp_kept(ed)} {ed.errors()}")
    hide_toast(ed)
    ed.move(1200, 300); ed.key("Tab"); ed.wait(1.0)   # NLE へ戻す


def tip_box(ed, x, y, text, tid="tutTip"):
    """ツールチップ（ブラウザの吹き出しは撮れない）の写しを (x, y) に置く（見た目は tooltip_copy と同じ）。画面の右端に入るよう左へ寄せる"""
    ed.js(f"""(()=>{{ const tip=document.createElement('div'); tip.id={tid!r}; tip.textContent={json.dumps(text)};
      Object.assign(tip.style,{{position:'fixed',left:Math.round({x})+'px',top:Math.round({y})+'px',maxWidth:'460px',padding:'5px 9px',
        background:'#2b2b2b',color:'#f2f2f2',border:'1px solid #6e6e6e',borderRadius:'4px',font:'12px/1.45 "Segoe UI","Yu Gothic UI",sans-serif',
        whiteSpace:'pre-wrap',zIndex:99997,boxShadow:'1px 2px 6px rgba(0,0,0,.55)',pointerEvents:'none'}});
      document.body.appendChild(tip);
      const tr=tip.getBoundingClientRect(); if(tr.right>{RIGHT - 12}) tip.style.left=Math.max(8,{RIGHT - 12}-tr.width)+'px';
      return 1; }})()""")
    ed.wait(0.2)


def replay_shots(ed, t):
    """10章 REPLAY: 10-1 一覧 → 10-2 再生中の窓（同期・点数・ズームの案内）→ 10-3 NLE の拍番号の帯の印 → 10-4 3D の点数の輪"""
    song = "Rich Test Song" if mts.LANG == "en" else "リッチ テスト曲"
    mapper = "NLM Tester"
    # 書き出しを2回（2回目の前に Hard の NJS を1つ上げる＝Info.dat が変わり別の版になる。Expert の譜面は同じ）
    _rp_export(ed, t, 1, True)
    t.click_el("#njsField .bfA[data-k=up]"); ed.wait(0.4)
    _rp_export(ed, t, 2, False)
    (h_old, _), (h_new, _) = _rp_kept(ed)[-2:]
    now = int(time.time())
    _rp_write(ed.replays_dir, song, mapper, h_new, "Expert", RP_PLAN, links=RP_LINKS, bombs=RP_BOMBS, walls=RP_WALLS, end=15.9, ts=now - 600)
    _rp_write(ed.replays_dir, song, mapper, h_old, "Hard", RP_PLAN_HARD, flags=("exit",), end=5.5, ts=now - 3 * 3600)
    _rp_write(ed.replays_dir, song, mapper, "5e" * 20, "Expert", RP_PLAN_CLEAN, links=RP_LINKS, end=15.9, ts=now - 2 * 86400)

    # ---- 10-1: 一覧（①見出し ②読み直す ③開いている行 ④以前の書き出し ⑤灰色の行 ⑥リプレイの場所） ----
    # exe 版の画面（［変更…］がある）で撮るため、exe 版の窓口（pywebview）のフォルダの選択だけを置く。撮った後に外す
    ed.js("window.pywebview={api:{replay_pick_folder:async()=>null}};true")
    rp_h.to_replay(ed)
    rp_h.wait_list(ed, 3)
    rp_h.wait_state(ed, "linked", timeout=60)   # 一番新しい再生できる物（①）が自動で開く
    wait_until(ed, "(r=>r.ready&&r.dur>10)(window._dbgApp.replay())", "BL のリプレイアプリが曲を読めません", timeout=60)
    rp_h.click_id(ed, "#rpBack")
    wait_until(ed, "window._dbgApp.replay().view==='list'", "一覧へ戻れません")
    ok = ed.js(f"""(()=>{{ const p=document.querySelector('#rpDirs .rpDirPath'), s=document.querySelector('#rpDirs .rpDirSrc');
      if(!p||!s) return false; p.textContent={json.dumps(RP_DIR_SHOWN)}; p.title=p.textContent; s.textContent={json.dumps(RP_SRC_AUTO[mts.LANG])};
      const rows=[...document.querySelectorAll('#rpList .rpRow')];
      const cur=rows.find(r=>r.classList.contains('cur')), old=rows.find(r=>r.querySelector('.rpVer.old')), off=rows.find(r=>r.classList.contains('off'));
      if(!cur||!old||!off) return false; cur.id='tutRpCur'; old.id='tutRpOld'; off.id='tutRpOff'; return !document.getElementById('rpPick').hidden; }})()""")
    if not ok:
        raise SystemExit("REPLAY の一覧が見本と違います: " + json.dumps(rp_h.rp(ed), ensure_ascii=False)[:800])
    ed.move(1700, 1060); ed.wait(0.4)
    t.shot("10-1-replay-list", marks="""[{t:'#pvModeLabel .mlSet',n:1,at:'tl'},{t:'#rpReloadList',n:2,at:'r'},{t:'#tutRpCur',n:3,at:'tr'},
      {t:'#tutRpOld',n:4,at:'tr'},{t:'#tutRpOff',n:5,at:'tr'},{t:'#rpFoot',n:6,at:'tr'}]""", clip=media_pane_clip(ed))
    ed.js("delete window.pywebview;true")

    # ---- 10-2: 再生中の窓（①一覧へ ②同期 ③点数 ④開き直す ⑤凡例 ⑥ズームの案内）。NLM の ▶（Space）でリプレイも進む ----
    rp_h.click_id(ed, "#tutRpCur")
    rp_h.wait_state(ed, "linked", timeout=30)
    g = nle(ed, 2)
    ed.click(g["x"], g["ruler"] + 6)   # 拍2（1 秒）へ＝リプレイも同じ秒へ
    wait_until(ed, "(r=>Math.abs(r.t-1)<0.05&&!r.hold)(window._dbgApp.replay())", "リプレイが 1 秒へ動きません")
    ed.wait(1.0)
    nh.nle_mouse(ed); ed.key(" ")
    wait_until(ed, "(r=>r.playing&&r.t>1.05)(window._dbgApp.replay())", "リプレイが再生で進みません")
    ed.wait(1.15)   # 拍4〜5（2〜2.5 秒）の切る所
    t.shot("10-2-replay-play", marks="""[{t:'#rpBack',n:1,at:'tl'},{t:'#rpSync',n:2,at:'tl'},{t:'#rpMarks',n:3,at:'tl'},{t:'#rpReopen',n:4,at:'tr'},
      {t:'#rpMk',n:5,at:'b'},{t:'#rpZoom',n:6,at:'l'}]""", clip=media_pane_clip(ed))
    nh.nle_mouse(ed); ed.key(" ")
    wait_until(ed, "(r=>!r.playing&&!r.nlm.playing)(window._dbgApp.replay())", "リプレイを止められません")

    # ---- 10-3: NLE の拍番号の帯の印（①バッド ②ミス ③ボム ④壁）と、印の上のツールチップ（写し） ----
    g = nle(ed, 0.5)
    ed.click(g["x"], g["ruler"] + 6)   # 再生位置（赤い線）を印に重ねない
    wait_until(ed, "Math.abs(window._dbgApp.state().cur-0.5)<1e-6", "拍0.5へ動きません")
    wait_until(ed, "(m=>m&&m.on&&m.marks.length===5)(window._dbgApp.rpMarks())",
               lambda: "NLE の点の印が見本と違います: " + json.dumps(ed.js("window._dbgApp.rpMarks().marks")))
    mk = {(q["kind"], q["beat"]): q for q in ed.js("window._dbgApp.rpMarks().marks")}
    q = mk[("miss", 6)]
    ed.move(q["x"] + q["w"] / 2, q["y"] + q["h"] / 2)
    wait_until(ed, "!!document.getElementById('ndcv').title", "印のツールチップが出ません")
    tip = ed.js("document.getElementById('ndcv').title")
    g = nle(ed)
    tip_box(ed, q["x"] - 20, g["lanes"] + g["laneH"] + 6, tip)
    box_of = lambda q: [q["x"], q["y"], q["w"], q["h"]]
    x22 = nle(ed, 22)["x"]
    t.shot("10-3-replay-nle-marks", marks=json.dumps([
        {"t": box_of(mk[("bad", 3)]), "n": 1, "at": "b", "pad": 5}, {"t": box_of(mk[("miss", 6)]), "n": 2, "at": "b", "pad": 5},
        {"t": box_of(mk[("bomb", 8)]), "n": 3, "at": "b", "pad": 5}, {"t": box_of(mk[("wall", 9.2)]), "n": 4, "at": "b", "pad": 5},
        {"t": box_of(mk[("miss", 20)]), "n": 2, "at": "b", "pad": 5}]),
        clip=(round(g["left"]) - 6, round(g["ruler"]) - 30, round(x22 - g["left"]) + 12, round(g["lanes"] + g["laneH"] * 2 + 40 - g["ruler"])))
    ed.js("document.getElementById('tutTip').remove();true")

    # ---- 10-4: 3D の点数の輪（①115＝虹色 ②ほかの段の色 ③バッド＝橙の太い輪 ④ミス＝赤い太い輪と ✕）と、ノーツの上のツールチップ（写し）。
    # 拍3〜6の輪が見えるよう再生位置を拍3にし、上の端のツールバー（配置モードなど・この画像の説明に要らない）を撮る間だけ隠す ----
    g = nle(ed, 3)
    ed.click(g["x"], g["ruler"] + 6)
    wait_until(ed, "Math.abs(window._dbgApp.state().cur-3)<1e-6", "拍3へ動きません")
    ed.js("document.getElementById('maintb').style.visibility='hidden';true")
    ed.wait(1.0)
    objs = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["inView"]]
    at = lambda b, x, y: next((o for o in objs if abs(o["beat"] - b) < 1e-6 and o["x"] == x and o["y"] == y), None)
    pick = {"t115": at(3, 3, 1), "t100": at(4, 1, 2), "bad": at(3, 0, 1), "miss": at(6, 2, 1)}
    if not all(pick.values()) or not at(4, 2, 2) or not at(6, 1, 1):
        raise SystemExit("3D に見本のノーツが見えていません: " + str({k: bool(v) for k, v in pick.items()}))
    lane = {3: abs(pick["t115"]["sx"] - pick["bad"]["sx"]) / 3, 4: abs(at(4, 2, 2)["sx"] - pick["t100"]["sx"]),
            6: abs(pick["miss"]["sx"] - at(6, 1, 1)["sx"])}   # 拍ごとの1列の画面の幅（輪の大きさの目安）
    o = pick["t100"]
    ed.move(o["sx"], o["sy"])
    wait_until(ed, "!!window._dbgApp.rpMarks().tip3", "3D のノーツのツールチップが出ません")
    tip3 = ed.js("window._dbgApp.rpMarks().tip3")
    tip_box(ed, o["sx"] - 120, o["sy"] + lane[4] * 0.9 + 8, tip3)
    ring = lambda o, k=0.85: [o["sx"] - lane[o["beat"]] * k, o["sy"] - lane[o["beat"]] * k, lane[o["beat"]] * 2 * k, lane[o["beat"]] * 2 * k]
    t.shot("10-4-replay-3d-rings", marks=json.dumps([
        {"t": ring(pick["t115"]), "n": 1, "at": "tr", "pad": 0}, {"t": ring(pick["t100"]), "n": 2, "at": "tl", "pad": 0},
        {"t": ring(pick["bad"]), "n": 3, "at": "tl", "pad": 0}, {"t": ring(pick["miss"], 1.0), "n": 4, "at": "tr", "pad": 0}]),
        clip=VIEW3D)
    ed.js("document.getElementById('tutTip').remove(); document.getElementById('maintb').style.visibility=''; true")


# ---- 11章「審査の指摘に対応する」（11-1〜11-5）。指摘の文は作り物（実物の審査の文は使わない）。
# 素材 rich の Expert: ノーツ 1〜6（2個ずつ）・7.5・10・12…／ボム 8・21／アーク 14・18 ----
RV_PASTE = """Expert
4 - the first notes come in a bit suddenly, consider more lead time
7.5 - slightly early compared to the drum?
(S) 13-15 - this part feels a little cramped
    maybe spread the notes out
(X) 21 - this bomb is hard to see
nice flow overall"""
RV_FILE = ("Hard.txt", """Hard
2 - parity feels awkward here
6, 8 - these swings could flow better
12.g - typo in the beat""")   # 最後の行は拍として読めない（「読み方の注意」に出る）
RV_NOHEAD = """3 - double check this note
5 - small vision block?"""
RV_REPLY = "Moved them half a beat later"


def load_rich(ed, tempo=True):
    """素材 rich（Hard・Expert）を開き、basic.wav を音源にする（tools/cdp.py の load_fixture と同じ）。
    英語で撮る時は、素材の日本語の曲名・クリップの名前（リッチ テスト曲）を英語にする（英語版の画像に日本語を写さない）。
    tempo=False は素材のテンポパート（拍16から BPM 150）を外す（10章 REPLAY。下の replay_shots の説明）"""
    text = (HERE / "fixtures" / "rich.nlmf").read_text(encoding="utf-8")
    if mts.LANG == "en":
        text = text.replace("リッチ テスト曲", "Rich Test Song")
    if not tempo:
        pj = json.loads(text)
        pj["tempoParts"] = []
        text = json.dumps(pj, ensure_ascii=False)
    ed.js("""(async()=>{ const rt=window._dbg.rt; const pj=%s;
      await rt.applyProject(pj);
      const blob=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
      const file=new File([blob],'basic.wav',{type:'audio/wav'});
      await rt.loadSongFromItem({isMusic:true,name:'rich',songFh:{getFile:async()=>file},info:{_beatsPerMinute:pj.bpm}},pj.musicBeat||0);
      return true; })()""" % text)
    ed.wait(1.5)


def _rv_mark_row(ed, text, sel, tid):
    """一覧の、文に text を含む行の中の sel に撮影用の id を付ける"""
    ok = ed.js(f"""(()=>{{ const row=[...document.querySelectorAll('#rvPanel .rvItem')].find(r=>(r.querySelector('.rvText')||{{textContent:''}}).textContent.includes({json.dumps(text)}));
      const e=row&&row.querySelector({sel!r}); if(e) e.id={tid!r}; return !!e; }})()""")
    if not ok:
        raise SystemExit(f"一覧の「{text}」の行に {sel} がありません")


def review_notes(ed, t):
    """11章「審査の指摘に対応する」: 11-2 貼り付けの画面 → 読み込む → 11-3 2回目の読み込みの確認（ファイル＋見出しの無い文・足すか置き換えるか）→
    11-1 一覧（1行へ飛び、返事を書き、別の行を済みに）→ 11-4 NLE の数字の帯の印 → 11-5 書き出し（NLM の確かめの結果）"""
    # ★/Tech（11-5 の R5.A）は「難易度を測る」の結果を使うので、プラグインがあれば先に測っておく
    if (PLUGIN_DIR / "current.json").exists():
        shutil.copytree(PLUGIN_DIR, Path(ed.data_dir) / "plugins" / "rating")
        t.click_el("#mCheckBtn"); ed.wait(0.5)
        t.click_el(".mbMenu button[data-act=rating]")
        wait_until(ed, "!!document.querySelector('#rtPanel .rtTable, #rtPanel .rtErr')", "難易度を測るの結果が出ません", timeout=90)
        t.click_el("#rtPanel .rtClose"); ed.wait(0.4)

    # ---- 11-2: 貼り付けの画面（Discord の本文の例） ----
    t.click_el("#mReviewBtn"); ed.wait(0.5)
    t.click_el(".mbMenu button[data-act=reviewpaste]")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-rv=rvPasteDlg] .rvPasteText')", "貼り付けの画面が出ません")
    ed.js(f"(a=>{{ a.value={json.dumps(RV_PASTE)}; a.dispatchEvent(new Event('input',{{bubbles:true}})); a.scrollTop=0; return 1; }})(document.querySelector('#dirtyDlg .rvPasteText'))")
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("11-2-review-paste", clip=box(ed, ["#dirtyDlg"], pad=30))
    t.click_el("#dirtyDlg[data-rv=rvPasteDlg] .ddBtns button[data-v=ok]")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-rv=rvImport] .ddBtns button.pri')", "貼り付けた文の読み込みの確認が出ません")
    t.click_el("#dirtyDlg[data-rv=rvImport] .ddBtns button.pri")
    wait_until(ed, "window._dbgApp.review().open&&window._dbgApp.review().items.length===4",
               lambda: "貼り付けた指摘を読み込めません: " + json.dumps(rv_h.rv(ed), ensure_ascii=False)[:600])

    # ---- 11-3: 2回目の読み込みの確認（今ある指摘に足すか置き換えるかが出る）。ファイル（Hard.txt）＋見出しの無い貼り付けた文 ----
    rv_h.rv_open_import(ed, [RV_FILE, (None, RV_NOHEAD)])
    ed.js("""(()=>{ const d=document.querySelector('#dirtyDlg .rvWarns'); if(d) d.open=true;
      const st=[...document.querySelectorAll('#dirtyDlg .rvSrcStat')]; st.forEach((e,i)=>e.id='tutRvStat'+i); return st.length; })()""")
    for sel, what in (("#dirtyDlg .rvWarns", "読み方の注意"), ("#dirtyDlg .rvPick", "難易度を選ぶ欄"), ("#dirtyDlg .rvExisting", "足すか置き換えるか")):
        if not ed.js(f"!!document.querySelector({sel!r})"):
            raise SystemExit(f"読み込みの確認に「{what}」が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("11-3-review-import", marks="""[{t:'#tutRvStat0',n:1,at:'l'},{t:'#tutRvStat1'},{t:'#dirtyDlg .rvWarns',n:2,at:'l'},
      {t:'#dirtyDlg .rvPick',n:3,at:'l'},{t:'#dirtyDlg .rvExisting',n:4,at:'l'},{t:'#dirtyDlg .rvISum',n:5,at:'l'}]""",
           clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el("#dirtyDlg[data-rv=rvImport] .ddBtns button.pri")
    wait_until(ed, "!document.querySelector('#dirtyDlg[data-rv=rvImport]')&&window._dbgApp.review().items.length===8",
               lambda: "2回目の指摘を読み込めません: " + str(len(rv_h.rv(ed)["items"])))

    # ---- 11-1: 一覧。Expert の拍4の指摘へ飛び、返事を書く。Hard の1つを済みにする ----
    ed.js("(()=>{ document.querySelectorAll('#rvPanel details').forEach(d=>d.open=true); return 1; })()")
    done_id = rv_h.rv_row(ed, "parity feels awkward")["id"]
    ed.js(f"(c=>{{ c.click(); return 1; }})(document.querySelector('#rvPanel .rvItem[data-id={json.dumps(done_id)}] .rvDone'))")
    wait_until(ed, f"window._dbgApp.review().items.some(x=>x.id==={json.dumps(done_id)}&&x.done)", "指摘を済みにできません")
    rv_h.rv_click_row(ed, "first notes")
    wait_until(ed, "Math.abs(window._dbgApp.state().cur-4)<1e-6", "指摘の拍4へ移動しません")
    _rv_mark_row(ed, "first notes", ".rvReply", "tutRvReply")
    t.click_el("#tutRvReply"); ed.wait(0.2); t.type(RV_REPLY); ed.key("Enter"); ed.wait(0.4)
    wait_until(ed, f"window._dbgApp.review().items.some(x=>x.reply==={json.dumps(RV_REPLY)})", "返事を書けません")
    _rv_mark_row(ed, "first notes", ".rvReply", "tutRvReply")
    _rv_mark_row(ed, "first notes", ".rvBeat", "tutRvBeat")
    _rv_mark_row(ed, "first notes", ".rvText", "tutRvText")
    _rv_mark_row(ed, "parity feels awkward", ".rvDone", "tutRvDone")
    u = ed.js("""(()=>{ const p=document.getElementById('rvPanel'); const a=p.querySelector('.rvLoad').getBoundingClientRect(), b=p.querySelector('.rvExport').getBoundingClientRect();
      const f=p.querySelector('.rvFilt').getBoundingClientRect(), h=p.querySelector('.rvHideDone').getBoundingClientRect();
      return [[a.left,a.top,b.right-a.left,Math.max(a.bottom,b.bottom)-a.top],[f.left,Math.min(f.top,h.top),h.right-f.left,Math.max(f.bottom,h.bottom)-Math.min(f.top,h.top)]]; })()""")
    ed.move(1700, 1060); ed.wait(0.4)
    t.shot("11-1-review-panel", marks=json.dumps([
        {"t": u[0], "n": 1, "at": "r"}, {"t": u[1], "n": 2, "at": "r"}, {"t": "#tutRvDone", "n": 3, "at": "l"},
        {"t": "#tutRvBeat", "n": 4, "at": "r"}, {"t": "#tutRvText", "n": 5, "at": "r"}, {"t": "#tutRvReply", "n": 6, "at": "r"}]),
        clip=box(ed, ["#rvPanel"], pad=46))

    # ---- 11-4: NLE の拍の数字の帯の印（①▼＝拍7.5・②範囲の帯＝13〜15・③選んでいる指摘（範囲 13〜15）の点線と薄い帯） ----
    # 行をクリックすると再生位置もその拍へ動き、点線が再生位置の線に隠れるので、選んだ後に再生位置を拍9へ離す
    rv_h.rv_click_row(ed, "cramped")
    mts.seek_to(ed, 9)
    g = nle(ed)
    x = {b: nle(ed, b)["x"] for b in (4, 7.5, 13, 15, 21)}
    if not all(g["left"] + g["gut"] < x[b] < g["left"] + g["w"] for b in x):
        raise SystemExit(f"指摘の印が NLE に見えていません: {x}")
    bot = g["tempo"]   # 印は数字の帯の下端（テンポの帯の上）に描かれる
    lanes_bot = g["lanes"] + g["laneH"] * 2
    t.shot("11-4-review-marks", marks=json.dumps([
        {"t": [x[7.5] - 6, bot - 11, 12, 12], "n": 1, "at": "b", "pad": 2},
        {"t": [x[13] - 4, bot - 11, x[15] - x[13] + 8, 12], "n": 2, "at": "b", "pad": 2},
        {"t": [x[13] - 3, g["lanes"] + 2, x[15] - x[13] + 6, lanes_bot - g["lanes"] - 6], "n": 3, "at": "r", "pad": 1}]),
        clip=(round(g["left"]), round(g["ruler"]) - 30, round(min(x[21] + 160, g["left"] + g["w"]) - g["left"]), round(lanes_bot - g["ruler"]) + 40))

    # ---- 11-5: 書き出し（NLM の確かめの結果） ----
    t.click_el("#rvPanel .rvExport")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-rv=rvExportDlg]')", "書き出しの画面が出ません")
    t.click_el("#dirtyDlg input[name=rvXKind][value=check]")
    wait_until(ed, "(p=>!!p&&p.value.length>0)(document.querySelector('#dirtyDlg .rvXPre'))", "NLM の確かめの結果が出ません", timeout=40)
    ed.js("""(()=>{ const o=[...document.querySelectorAll('#dirtyDlg .rvXOpts')].find(e=>e.offsetParent); if(o) o.id='tutRvXOpts'; return !!o; })()""")
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("11-5-review-export", marks="""[{t:'#dirtyDlg .lkOpts',n:1,at:'l'},{t:'#tutRvXOpts',n:2,at:'l'},{t:'#dirtyDlg .rvXPre',n:3,at:'l'},
      {t:'#dirtyDlg .ddBtns',n:4,at:'l'}]""", clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el("#dirtyDlg .ddBtns button[data-v=cancel]"); ed.wait(0.3)


def copy_notes_to_expert(ed, t):
    """9章: 開いている Hard のノーツを Expert へコピーする（難易度のメニュー「ノーツを転送 → Expert」・リンクしない）。
    譜面チェックの結果は今の難易度（Hard・「編集中」の札）だけを開き、別の難易度（Expert）は閉じて出すので、その両方を写すため。
    消さずに残す（難易度を測る 09-4 も Hard・Expert の2つで撮る）"""
    ed.move(960, 800); ed.wait(0.2)
    for _ in range(2):   # 4章（04-1）で開いたメニューを撮影用に隠しただけなので、1回目は「開いたメニューを閉じる」扱いになることがある
        t.click_el("#diffBar .dfSeg.on"); ed.wait(0.5)
        if menu_mark(ed, mts.L("ノーツを転送"), "tutSend"):
            break
        hide_menu(ed); ed.wait(0.5)
    else:
        raise SystemExit("難易度のメニューが出ません")
    r = t.rect("#tutSend"); ed.move(r["x"] + 20, r["y"] + r["h"] / 2); ed.wait(0.5)
    ok = ed.js("""(()=>{ const b=[...document.querySelectorAll('#ctxmenu .ctxsub button')].find(b=>b.textContent.trim()==='→ Expert');
      if(!b) return false; b.click(); return true; })()""")
    if not ok:
        raise SystemExit("ノーツを転送の → Expert がありません")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-lk=\"copy\"] .ddBtns button.pri')", "難易度間コピーの確認が出ません")
    ed.js("(()=>{ const c=document.querySelector('#dirtyDlg .lkOpt input[type=checkbox]'); if(c) c.checked=false; return 1; })()")   # 親の難易度に繋がない
    t.click_el("#dirtyDlg .ddBtns button.pri")
    wait_until(ed, "!document.getElementById('dirtyDlgBg')", "難易度間コピーの確認を閉じられません")
    wait_until(ed, "window._dbgApp.mapCheckInput().then(p=>(p.diffs||[]).length===2)",
               "Expert へコピーしたノーツが書き出しに入りません")
    hide_toast(ed)


def am_install_plugin(ed):
    """AutoModder のプラグインを一時のデータフォルダへ置く（取り込み済みのフォルダ AM_DIR か配布の zip AM_ZIP から）。置けたら True"""
    import zipfile
    dst = Path(ed.data_dir) / "plugins" / "automodder"
    if (AM_DIR / "current.json").exists():
        shutil.copytree(AM_DIR, dst)
        return True
    if AM_ZIP and Path(AM_ZIP).exists():
        with zipfile.ZipFile(AM_ZIP) as z:
            ver = json.loads(z.read("plugin.json").decode("utf-8"))["version"]
            z.extractall(dst / ver)
        (dst / "current.json").write_text(json.dumps({"version": ver}), encoding="utf-8")
        return True
    return False


def automodder_shots(ed, t):
    """9章 AutoModder のタブ（09-8 取り込みの案内・09-7 結果）。譜面チェックを開き、プラグインの無い状態で取り込みの案内を撮り、
    プラグインを置いて［GitHub から取り込む］→ 結果を撮る。曲の情報がそろった書き出しノードがアクティブな間に撮る（Info.dat の欄に
    曲名が空のエラーが並ばないように）。撮った後はタブを BS Map Check へ戻して閉じる"""
    t.click_el("#mCheckBtn"); ed.wait(0.5)
    t.click_el(".mbMenu button[data-act=mapcheck]")
    wait_until(ed, "!!document.querySelector('#mcPanel .mcSum')", "譜面チェックが開きません")
    move_panel(ed, "#mcPanel")
    t.click_el("#mcPanel .mcTab[data-tab=am]")
    wait_until(ed, "!!document.querySelector('#mcPanel .amOpen')", "AutoModder のタブの［プラグインを取り込む…］が出ません")
    t.click_el("#mcPanel .amOpen")
    wait_until(ed, "!!document.querySelector('#mcPanel .amInstall')", "AutoModder の取り込みの説明が出ません")
    ed.move(1700, 1060); ed.wait(0.3)
    t.shot("09-8-automodder-install", marks="[{t:'#mcPanel .amInstall',pad:3}]", clip=box(ed, ["#mcPanel"], pad=44))
    if am_install_plugin(ed):
        ed.js(_AM_INSTALL_AS_STATUS_JS)
        t.click_el("#mcPanel .amInstall")
        wait_until(ed, "!!document.querySelector('#mcPanel .amMeta')", "AutoModder の結果が出ません", timeout=120)
        t.click_el("#mcPanel .amRun")   # 取り込んだ時の知らせ（v… を取り込みました）を消すため、もう一度確かめる
        wait_until(ed, "!!document.querySelector('#mcPanel .amMeta')&&!document.querySelector('#mcPanel .amRun').disabled",
                   "AutoModder の確かめ直しが終わりません", timeout=120)
        # ②＝今の難易度（Hard・「編集中」の札・開いている）の見出し、③＝その中の拍。
        # ⑤＝閉じた別の難易度（Expert）の見出し。パネルの中に見えている時だけ付ける（結果が長いと下に隠れる）
        ok = ed.js("""(()=>{ const p=document.getElementById('mcPanel');
          const sec=p.querySelector('details.amSec.mcCurSec[open]'); if(!sec||!sec.querySelector('.mcCurTag')) return 'cur';
          sec.id='tutAmSec';
          const chip=[...sec.querySelectorAll('.mcBeat')].find(c=>c.getClientRects().length); if(!chip) return 'beat';
          chip.id='tutAmBeat';
          const o=p.querySelector('details.amSec:not([open])'), b=p.querySelector('.mcBody').getBoundingClientRect();
          if(o){ const s=o.querySelector('summary'), r=s.getBoundingClientRect(); if(r.top>=b.top&&r.bottom<=b.bottom) s.id='tutAmOther'; }
          return 'ok'; })()""")
        if ok != "ok":
            raise SystemExit("AutoModder の結果に、開いた今の難易度（編集中）か、その中の拍がありません: " + str(ok))
        ed.move(1700, 1060); ed.wait(0.3)
        marks = """{t:'#mcPanel .amBanner',n:1,at:'l'},{t:'#tutAmSec>summary',n:2,at:'l'},
          {t:'#tutAmBeat',n:3,at:'r'},{t:'#mcPanel .amCtl',n:4,at:'l'}"""
        if ed.js("!!document.getElementById('tutAmOther')"):
            marks += ",{t:'#tutAmOther',n:5,at:'l'}"
        else:
            print("09-7: 閉じた別の難易度の見出しがパネルの中に見えないので、⑤は付けません")
        t.shot("09-7-automodder", marks="[" + marks + "]", clip=box(ed, ["#mcPanel"], pad=44))
    else:
        print("AutoModder のプラグインが見つからないので、09-7 は撮りません:", AM_DIR, AM_ZIP)
    t.click_el("#mcPanel .mcTab[data-tab=mc]"); ed.wait(0.3)   # 次回開いた時のタブを元へ戻す
    t.click_el("#mcPanel .mcClose"); ed.wait(0.5)


# ［GitHub から取り込む］の要求（/__automodder/install）を状態の問い合わせ（status）に差し替える＝ネットへ出ず、置いたプラグインを取り込んだのと同じ応答になる
_AM_INSTALL_AS_STATUS_JS = r"""(()=>{ const of=window.fetch.bind(window);
  window.fetch=async function(url,opt){ return String(url).startsWith('__automodder/install') ? of('__automodder/status',opt) : of(url,opt); };
  return true; })()"""


def ask_dialog(ed, t):
    """6章「曲を解析しますか？」（06-1b。①できること ②打点も解析する ③次から聞かない ④解析する ⑤今はしない）。曲を読み込んだ時に出る。
    撮ったら［今はしない］で閉じ、テストの環境と同じ（聞かない）へ戻す"""
    ask = ana_h.ASK
    wait_until(ed, f"!!document.querySelector('{ask} .ddBtns button')", "「曲を解析しますか？」が出ません")
    ed.move(1700, 1060); ed.wait(0.4)
    t.shot("06-1b-ask-dialog", marks=json.dumps([
        {"t": f"{ask} .aaList", "n": 1, "at": "l"}, {"t": f"{ask} .aaOnRow", "n": 2, "at": "l"}, {"t": f"{ask} .aaChk", "n": 3, "at": "l"},
        {"t": f"{ask} .ddBtns button[data-v=go]", "n": 4, "at": "b"}, {"t": f"{ask} .ddBtns button[data-v=later]", "n": 5, "at": "b"}]),
        clip=box(ed, ["#dirtyDlg"], pad=50))
    t.click_el(f"{ask} .ddBtns button[data-v=later]")
    wait_until(ed, f"!document.querySelector('{ask}')", "「曲を解析しますか？」を閉じられません")
    ed.js("localStorage.setItem('bsnm_anaAsk','0');true")


def setup(ed, ask=False):
    """曲（basic.wav）を読み込み、ノーツを置く: 2〜15拍目に赤青1個ずつ、振り下ろし/振り上げを交互に（★の測定は20個以上が必要）。
    ask=True は曲を読み込んだ時の「曲を解析しますか？」を出して撮る（06-1b）"""
    mts.use_lang(ed)
    t = mts.Tut(ed)
    mts.stub_pickers(ed)
    ed.wait(0.5)
    if ask:
        ana_h.ask_on(ed)   # テストの環境は既定で聞かない＝キーを消す（初めて使う人と同じ）
    t.click_el("#mMapBtn"); ed.wait(0.5)
    t.click_el(".mbMenu button[data-act=loadsong]"); ed.wait(2.5)
    if ask:
        ask_dialog(ed, t)
    beat = 0.0
    for i, b in enumerate(range(2, 16)):
        while beat < b - 1e-6:
            ed.move(960, 800); ed.key("ArrowRight"); beat += 0.5   # 既定スナップ1/2拍
        d = 1 if i % 2 == 0 else 0
        mts.place_note(t, 1, 0, 0, d)
        mts.place_note(t, 2, 0, 1, d)
    n = ed.js("window._dbgApp.state().counts.notes")
    if n < 20:
        raise SystemExit(f"ノーツ配置に失敗しました（{n}個）\n{ed.errors()}")
    return t


# 本編と別の起動で撮る3章・4章の画像（番号の頭）。画像の番号で指定した時に、要らない起動を省く判定に使う
SEP_03_04 = ("03-2b", "03-2c", "03-2d", "03-2e", "03-2f", "03-2g", "03-2h", "04-2")   # 単独編集・リンク・難易度間コピーの確認
ANA_06 = ("06-1", "06-1b", "06-2", "06-3", "06-3b", "06-4", "06-5", "06-6", "06-7", "06-8")   # 曲を解析
ONSET_06 = ("06-9", "06-10", "06-11", "06-12", "06-13")                                 # 打点でノーツを置く（ONSET）
BULK_03 = ("03-9", "03-10", "03-11")                                                    # 曲データを読み込んだ時の知らせ


def want_any(heads):
    """番号の頭 heads のどれかの画像を保存するか"""
    return any(mts.wanted(h + "-") for h in heads)


def want_main():
    """本編の起動で撮る画像を1枚でも保存するか（3章・4章は、別の起動で撮る番号だけを指定した時は起動しない）"""
    if not mts.ONLY:
        return True
    for o in mts.ONLY:
        ch = o.split("-")[0]
        if ch in ("01", "02", "05", "07", "08", "09", "12", "13"):
            return True
        if ch in ("03", "04") and (o == ch or o not in SEP_03_04 + BULK_03):
            return True
    return False


def main():
    mts.OUT.mkdir(parents=True, exist_ok=True)
    # 3章の単独編集・リンク、4章の難易度間コピーの確認、6章の曲を解析は、別の起動で撮る
    # （クリップの色・名前・マーカーの番号の続きなど、他の画像の状態を変えないため）
    if want_any(ANA_06 + SEP_03_04):
        with Editor(width=W, height=H) as ed:
            t = setup(ed, ask=True)
            ed.move(960, 800); ed.key("ArrowRight"); ed.key("ArrowRight"); ed.wait(1.0)   # 本編と同じ拍16へ
            edit_only(ed, t)
            song_analysis(ed, t)
            clip_link(ed, t)   # リンクは元へ戻さないので最後
            print(ed.errors())
    # 6章の打点（ONSET。打点のデータ・分割「打点」・置いたノーツを、ほかの画像へ持ち込まない）
    if want_any(ONSET_06):
        with Editor(width=W, height=H) as ed:
            mts.use_lang(ed)
            t = mts.Tut(ed)
            mts.stub_pickers(ed)
            t.click_el("#mMapBtn"); ed.wait(0.5)
            t.click_el(".mbMenu button[data-act=loadsong]"); ed.wait(2.5)
            onset_shots(ed, t)
            print(ed.errors())
    # 3章の曲データを読み込んだ時の知らせ（音源・BPM・環境・クリップが変わるので別の起動）
    if want_any(BULK_03):
        with Editor(width=W, height=H) as ed:
            mts.use_lang(ed)
            bulk_notices(ed, mts.Tut(ed))
            print(ed.errors())
    # 10章の REPLAY（素材 rich を本当に書き出し、合成のリプレイを本物の裏側・BL のリプレイアプリで撮る）
    if mts.want_ch("10"):
        with Editor(width=W, height=H) as ed:
            mts.use_lang(ed)
            load_rich(ed, tempo=False)
            t = mts.Tut(ed)
            mts.stub_pickers(ed)
            replay_shots(ed, t)
            print(ed.errors())
    # 11章の審査の指摘（素材 rich を開いて撮る）
    if mts.want_ch("11"):
        with Editor(width=W, height=H) as ed:
            mts.use_lang(ed)
            load_rich(ed)
            t = mts.Tut(ed)
            mts.stub_pickers(ed)
            review_notes(ed, t)
            print(ed.errors())
    # 本編（下）の画像が要らなければここで終わる
    if not want_main():
        return
    with Editor(width=W, height=H) as ed:
        t = setup(ed)

        # ---- 2章: 同じ向きの警告（15拍目の赤は振り上げ → 16拍目にも振り上げを置く）・直前ノーツ・JD/RT ----
        ed.move(960, 800); ed.key("ArrowRight"); ed.key("ArrowRight"); ed.wait(1.0)
        mts.place_note(t, 1, 0, 0, 0)
        ed.move(300, 800); ed.wait(0.8)
        t.shot("02-1-aux-swing", clip=VIEW3D)
        t.shot("02-2-header", marks="[{t:'#jdInfo',n:1,at:'l'},{t:'#swingLamp',n:2,at:'b'}]",
               clip=box(ed, ["#jdInfo", "#swingLamp", "#diffBar"], pad=30))
        ed.move(960, 800); ed.key("z", ctrl=True); ed.wait(0.5)   # 警告用のノーツを取り消す
        t.shot("02-3-spectrogram", marks="[{t:'#overview',n:1,at:'l',pad:-2},{t:'#specPane',n:2,at:'l',pad:-2}]",
               clip=box(ed, ["#overview", "#specPane"], pad=40))

        # ---- 1章: スナップのパイメニュー（, を押している間だけ出る） ----
        ed.move(960, 760); ed.wait(0.3)
        key_hold(ed, ",", "Comma", 188); ed.wait(0.6)
        t.shot("01-1-snap-pie", clip=box(ed, ["#pie"], pad=110, deep=True))
        key_release(ed, ",", "Comma", 188); ed.wait(0.3)

        # ---- 3章: NLE（マーカー・テンポパート） ----
        for b in (4, 8):   # マーカーはマウスの位置に置かれる
            g = nle(ed, b); ed.move(g["x"], g["notes"][0] + 5); ed.wait(0.3); ed.key("e", ctrl=True); ed.wait(0.3)
        g = nle(ed, 12); ed.click(g["x"], g["tempo"] + 7, button="right"); ed.wait(0.4)
        menu_click(ed, mts.L("テンポパートを追加"))
        g = nle(ed)
        x4, x12 = nle(ed, 4)["x"], nle(ed, 12)["x"]
        ed.move(g["left"] + g["w"] - 40, g["notes"][0] + 5); ed.wait(0.5)
        light_top = g["lights"][0] if g["lights"] else g["lanes"]
        t.shot("03-1-nle-parts", marks=json.dumps([
            {"t": [g["left"] + g["gut"], g["ruler"], g["w"] - g["gut"], g["tempo"] - g["ruler"]], "n": 1, "at": "l", "pad": 0},
            {"t": [x12 - 6, g["tempo"], 52, g["marker"] - g["tempo"]], "n": 2, "at": "r", "pad": 1},   # テンポパートの◆
            {"t": [x4 - 6, g["marker"], 70, g["lanes"] - g["marker"]], "n": 3, "at": "r", "pad": 1},   # マーカー
            # ④⑤の番号は右上（溝の左に置くと、レーンの名前・L/S/M・単独編集の帯に重なる）
            {"t": [g["left"] + g["gut"], g["lanes"], g["w"] - g["gut"], light_top - g["lanes"]], "n": 4, "at": "tr", "pad": -2},
            {"t": [g["left"] + g["gut"], light_top, g["w"] - g["gut"], g["free"][0] - light_top], "n": 5, "at": "tr", "pad": -2},   # レーンの下の空き（free）は囲まない
            {"t": "#overview", "n": 6, "at": "l", "pad": -2}]),
            clip=box(ed, ["#ndcv", "#overview"], pad=40))
        # クリップの右クリックメニュー（ノーツのクリップがあるレーンを探す）
        found = False
        for y in nle(ed, 3)["notes"]:
            g = nle(ed, 3); ed.click(g["x"], y + g["laneH"] / 2, button="right"); ed.wait(0.4)
            if ed.js(f"document.getElementById('ctxmenu').textContent.includes({mts.L('左右反転')!r})"):
                found = True; break
            hide_menu(ed)
        if not found:
            raise SystemExit("ノーツのクリップが見つかりません")
        t.shot("03-2-clip-menu", marks="[{t:'#ctxmenu',pad:3}]", clip=box(ed, ["#ctxmenu", [g["x"] - 160, g["lanes"], 320, 60]], pad=24))
        hide_menu(ed)

        # ---- 1章: マーカーの右クリックメニュー ----
        g = nle(ed, 4); ed.click(g["x"], g["marker"] + 8, button="right"); ed.wait(0.4)
        menu_mark(ed, mts.L("試聴の開始に転送"), "tutMkPrev")
        t.shot("01-2-marker-menu", marks="[{t:'#tutMkPrev',n:1,at:'r'}]",
               clip=box(ed, ["#ctxmenu", [g["x"] - 200, g["ruler"], 400, 80]], pad=24))
        hide_menu(ed)

        # ---- 5章: テンポパートの右クリックメニュー ----
        g = nle(ed, 12); ed.click(g["x"] + 1, g["tempo"] + 7, button="right"); ed.wait(0.4)
        if not ed.js(f"document.getElementById('ctxmenu').textContent.includes({mts.L('自動判定')!r})"):
            raise SystemExit("テンポパートのメニューが出ません")
        t.shot("05-1-tempo-menu", marks="[{t:'#ctxmenu',pad:3},{t:'#tempoDetectAllBtn',n:1,at:'b'}]",
               clip=box(ed, ["#ctxmenu", [g["x"] - 200, g["ruler"], 400, 60], "#tempoDetectAllBtn"], pad=24))
        hide_menu(ed)

        # ---- 5章: 曲の音量補正（Music の段の左溝）。自動調整を押し、結果のメッセージと一緒に撮る ----
        t.click_el("#gainAutoBtn")
        wait_until(ed, "(e=>e.style.display==='block'&&e.textContent.startsWith('✅'))(document.getElementById('errToast'))",
                   lambda: "自動調整の結果が出ません: " + str(ed.js("document.getElementById('errToast').textContent")))
        if not ed.js("window._dbgApp.songGain().db>0"):
            raise SystemExit("自動調整で音量補正が上がりません: " + str(ed.js("document.getElementById('errToast').textContent")))
        # 結果のメッセージは画面の下に4秒だけ出る。写しを作り、Music の段のすぐ下（スペクトログラムの上）に2行で置く
        ov, mg = t.rect("#overview"), t.rect("#musicGain")
        ed.js(f"""(()=>{{ const c=document.getElementById('errToast').cloneNode(true); c.id='tutToast';
          Object.assign(c.style,{{left:'{round(mg["x"] + mg["w"] + 8)}px',top:'{round(ov["y"] + ov["h"] + 14)}px',bottom:'auto',
            transform:'none',maxWidth:'620px'}});
          document.body.appendChild(c); return 1; }})()""")
        ed.move(960, 800); ed.wait(0.4)   # 自動調整のボタンからマウスを離す（ホバーの色を写さない）
        tr = t_rect(ed, "#tutToast")
        t.shot("05-2-song-gain", marks="[{t:'#gainAutoBtn',n:1,at:'r'},{t:'#gainField',n:2,at:'l'},{t:'#tutToast',n:3,at:'r'}]",   # ②の下は［曲を解析］に重なる
               clip=box(ed, ["#musicGain", [mg["x"] - 24, mg["y"], 24, mg["h"]], "#tutToast", [tr["x"] + tr["w"], tr["y"], 50, tr["h"]]], pad=24))
        ed.js("document.getElementById('tutToast').remove();true")
        ed.move(960, 800); ed.key("z", ctrl=True); ed.wait(0.5)   # 音量補正を取り消す（後の画像を前と同じ状態で撮る）
        if ed.js("window._dbgApp.songGain().db") != 0:
            raise SystemExit("音量補正を取り消せません")

        # ---- 4章: 難易度のメニュー（選択中のボタンをもう一度クリック → 受信のサブメニュー） ----
        t.click_el("#diffBar .dfSeg.on"); ed.wait(0.5)
        if not menu_mark(ed, mts.L("ノーツを受信"), "tutRecv"):
            raise SystemExit("難易度のメニューが出ません")
        r = t.rect("#tutRecv"); ed.move(r["x"] + 20, r["y"] + r["h"] / 2); ed.wait(0.6)
        t.shot("04-1-diff-menu", marks="[{t:'#diffBar .dfSeg.on',n:1,at:'l'},{t:'#tutRecv',n:2,at:'l'}]",
               clip=box(ed, ["#ctxmenu", "#diffBar"] + [f"#ctxmenu ~ .ctxsub"], pad=40))
        ed.key("Escape"); hide_menu(ed)

        # ---- 7章: ライトを置いてパイメニュー（W=動き / C=色） ----
        ed.move(960, 800); ed.key("Tab"); ed.wait(1.5)
        for b, lanes in ((1, (2, 4, 6)), (2, (4, 6)), (3, (2,))):
            mts.seek_to(ed, b)
            for li in lanes:
                q = ed.js(f"window._dbgApp.lightLaneScreen({li},{b})")
                ed.move(q["x"], q["y"]); ed.wait(0.2); ed.click(q["x"], q["y"]); ed.wait(0.2)
        ed.move(960, 760); ed.wait(0.3)
        key_hold(ed, "w", "KeyW", 87); ed.wait(0.6)
        t.shot("07-1-light-pie", clip=box(ed, ["#pie"], pad=110, deep=True))
        key_release(ed, "w", "KeyW", 87); ed.wait(0.3)
        ed.move(960, 760); ed.wait(0.3)
        key_hold(ed, "c", "KeyC", 67); ed.wait(0.6)
        t.shot("07-2-color-pie", clip=box(ed, ["#pie"], pad=110, deep=True))
        key_release(ed, "c", "KeyC", 67); ed.wait(0.3)
        # 自動ライティング: ツールバーのボタン → 確認 → クリップ（この前に Light 1 へライトを置いている＝一番上に足したレーン）。
        # 9章は「ライトが足りない」状態を撮るので、撮り終えたら取り消す
        ed.move(960, 760); ed.wait(0.3)
        t.shot("07-3-auto-light-button", marks="[{t:'#tbAutoLight',n:1,at:'b'}]", clip=box(ed, ["#maintb"], pad=36))
        t.click_el("#tbAutoLight"); ed.wait(0.6)
        if not ed.js("!!document.getElementById('dirtyDlg')"):
            raise SystemExit("自動ライティングの確認が出ません")
        t.shot("07-4-auto-light-dialog", clip=box(ed, ["#dirtyDlg"], pad=30))
        t.click_el("#dirtyDlg button.pri"); ed.wait(1.0)
        g = nle(ed)
        t.shot("07-5-auto-light-lane", marks=json.dumps([
            {"t": [g["left"] + g["gut"], g["lights"][0], g["w"] - g["gut"], g["laneHL"]], "n": 1, "at": "b", "pad": -2}]),   # 番号は下（左は L/S/M に重なる）
            clip=box(ed, ["#ndcv"], pad=40))
        ed.move(960, 800); ed.key("z", ctrl=True); ed.wait(0.8)
        if ed.js("window._dbgApp.lights().clips.some(c=>c.n>20)"):
            raise SystemExit("自動ライトを取り消せません")
        ed.move(960, 800); ed.key("Tab"); ed.wait(1.0)   # NOTESへ戻す

        # ---- 8章・13章: INFO（曲情報を入れ、書き出しノードをもう1つ作る） ----
        t.click_el("#nodeColModeLabel .mlItem[data-mode=info]"); ed.wait(1.5)   # 下の列の見出しの INFO を押す
        for f, text in (("name", "My First Map"), ("artist", "NLM Tutorial"), ("author", "YourName")):
            t.click_el(f"#infoWorld input[data-f={f}]"); ed.wait(0.2); t.type(text); ed.wait(0.2)
        ir = t.rect("#inspcol")
        cx, cy = ir["x"] + ir["w"] / 2, ir["y"] + ir["h"] / 2
        nr = t.rect("#nodecol")
        for _ in range(6):   # 書き出しノードの右隣に、もう1つ置ける空きができるまで少しずつ縮小する
            o = t.rect("#infoWorld .iGrp[data-out]")
            if o["x"] + o["w"] * 2 + 60 < nr["x"] + nr["w"]:
                break
            ed.wheel(cx, cy, 120); ed.wait(0.3)
        ed.click(o["x"] + o["w"] + 30, o["y"] + 10, button="right"); ed.wait(0.4)
        menu_click(ed, mts.L("書き出しノード"))
        ed.js("""(()=>{document.querySelectorAll('#infoWorld .iGrp[data-t]').forEach(e=>{ if(!document.getElementById('tutN_'+e.dataset.t)) e.id='tutN_'+e.dataset.t; });
          const outs=[...document.querySelectorAll('#infoWorld .iGrp[data-out]')]; outs.forEach((e,i)=>e.id='tutOut'+i); return outs.length})()""")
        ed.move(ir["x"] + 10, ir["y"] + ir["h"] - 10); ed.wait(0.4)
        t.shot("08-1-info-nodes", marks="""[
          {t:'#tutN_meta',n:1,at:'tr'},{t:'#tutN_cover',n:2,at:'tr'},{t:'#tutN_set',n:3,at:'tr'},{t:'#tutN_prev',n:4,at:'tr'},
          {t:'#tutOut0',n:5,at:'tr'},{t:'#tutOut1',n:5,at:'tl'}]""", clip=box(ed, ["#nodecol"], pad=0))
        # 13章: 新しい書き出しノード（アクティブ）は出力フォルダ未設定＝必須項目に ✕。拡大して枠の中だけを撮る
        c = t.rect("#tutOut1 .oChk")
        for _ in range(2):
            ed.wheel(c["x"] + c["w"] / 2, c["y"] + c["h"] / 2, -120); ed.wait(0.3)
        x, y, w, h = box(ed, ["#tutOut1"], pad=40)
        x1, y1 = min(x + w, nr["x"] + nr["w"]), min(y + h, nr["y"] + nr["h"])
        x, y = max(x, nr["x"]), max(y, nr["y"])
        t.shot("13-1-export-blocked", marks="[{t:'#tutOut1 .oChk',n:1,at:'l'}]", clip=(round(x), round(y), round(x1 - x), round(y1 - y)))
        ed.move(1200, 300); ed.key("Tab"); ed.wait(1.0)   # NLEへ戻す

        # ---- 12章・1章: 環境設定 ----
        ed.js("localStorage.removeItem('bsnm_onsetAna');true")   # 「打点も解析する」の行を、初めて使う人と同じ「自動: …」で写す（テストの環境は自分で選んだオフ）
        t.click_el("#mbSettings"); ed.wait(0.3); t.click_el(".mbMenu button[data-act=settings]"); ed.wait(0.6)
        # 01-4: いちばん上の「操作モード」の行（ChroMapper モードの節。切り替えはせず、NLM オリジナルモードのまま撮る）
        op = t.rect("#settingsBox .opModeRow")
        sb = t.rect("#settingsBox")
        t.shot("01-4-op-mode", marks="[{t:'#settingsBox .opModeRow',n:1,at:'l',pad:4}]",
               clip=(round(sb["x"]) - 50, round(sb["y"]) - 20, round(sb["w"]) + 70, round(op["y"] + op["h"] - sb["y"]) + 70))
        # 「曲の解析」の2つと「置いたら向きを反転」のチェックは、テストの環境（聞かない・案内しない・オフ）でなく初めて使う人と同じ（オン）に見せる
        # （表示だけ・撮った後に戻す）
        # アプリケーション設定の欄は箱の中でスクロールする＝12-1 は「ノーツのレーンの本数」が欄の上端に来るまで、12-1b は「曲の解析」が上端に来るまでスクロールして撮る
        ed.js("""(()=>{ for(const id of ['anaAskOn','anaGuideOn','autoFlipChk']) document.getElementById(id).checked=true;
          const lanes=document.getElementById('laneRatio').closest('.slRow'); lanes.id='tutSetLanes';
          document.getElementById('anaAskOn').closest('.row').id='tutSetAna';
          document.getElementById('autoFlipChk').closest('.row').id='tutSetFlip';
          document.getElementById('bakAuto').closest('.row').id='tutSetBak';
          const p=document.querySelector('#settingsBox .setPanel.on');
          p.scrollTop+=lanes.getBoundingClientRect().top-p.getBoundingClientRect().top-6; return 1; })()""")
        ed.wait(0.3)
        t.shot("12-1-settings", marks="""[{t:'#settingsBox .setTabs',n:1,at:'l'},{t:'#settingsReset',n:2,at:'l'},
          {t:'#tutSetLanes',n:3,at:'l'},{t:'#tutSetFlip',n:4,at:'l'}]""",
               clip=box(ed, ["#settingsBox"], pad=40))
        ed.js("(p=>{ p.scrollTop+=document.getElementById('tutSetAna').getBoundingClientRect().top-p.getBoundingClientRect().top-6; return 1; })(document.querySelector('#settingsBox .setPanel.on'))")
        ed.wait(0.3)
        t.shot("12-1b-settings-lower", marks="[{t:'#tutSetAna',n:5,at:'l'},{t:'#tutSetBak',n:6,at:'l'}]",
               clip=box(ed, ["#settingsBox"], pad=40))
        ed.js("""(()=>{ for(const id of ['anaAskOn','anaGuideOn','autoFlipChk']) document.getElementById(id).checked=false;
          document.querySelector('#settingsBox .setPanel.on').scrollTop=0; return 1; })()""")
        t.click_el("#settingsBox .setTab[data-tab=keys]"); ed.wait(0.6)
        t.shot("01-3-shortcut-edit", marks="[{t:'#keyEditBody button',n:1,at:'r'}]",
               clip=box(ed, ["#settingsBox"], pad=40))
        t.click_el("#settingsBox .setTab[data-tab=app]"); ed.wait(0.3)
        t.click_el("#settingsClose"); ed.wait(0.4)
        ed.js("localStorage.setItem('bsnm_onsetAna','0');true")

        # ---- 9章: 譜面チェック・BL評価リスト・難易度を測る ----
        # 結果は今の難易度（Hard）だけ開き、別の難易度は閉じて出す＝それを写すため、Hard のノーツを Expert へコピーしておく
        copy_notes_to_expert(ed, t)
        # プラグインは BL評価リストの★/Tech（09-3）でも使うので、譜面チェックを開く前に取り込んでおく
        has_plugin = (PLUGIN_DIR / "current.json").exists()
        if has_plugin:
            shutil.copytree(PLUGIN_DIR, Path(ed.data_dir) / "plugins" / "rating")
        else:
            print("プラグインが見つからないので、未導入の画面を撮ります:", PLUGIN_DIR)
        t.click_el("#mCheckBtn"); ed.wait(0.5)
        t.click_el(".mbMenu button[data-act=mapcheck]"); ed.wait(3.0)
        move_panel(ed, "#mcPanel")
        # ⑤＝今の難易度の欄（Hard・「編集中」の札・開いている）、⑥＝別の難易度の欄（Expert・閉じている）
        ok = ed.js("""(()=>{ const p=document.getElementById('mcPanel');
          const cur=p.querySelector('details.mcSec.mcCurSec[open]'), oth=p.querySelector('details.mcSec[data-sec="mc:Expert"]:not([open])');
          if(!cur||!cur.querySelector('.mcCurTag')||!oth) return false;
          cur.querySelector('summary').id='tutMcCur'; oth.querySelector('summary').id='tutMcOther';
          const fx=cur.querySelector('.mcFix'); if(fx) fx.id='tutMcFix'; return true; })()""")
        if not ok:
            raise SystemExit("譜面チェックに、開いた今の難易度（編集中）と閉じた Expert の欄がありません")
        marks = "{t:'#mcPanel .mcTabs',n:1,at:'l'},{t:'#mcPanel .mcSum',n:2,at:'l'},{t:'#mcPanel .mcRerun',n:3,at:'l'}"
        if ed.js("!!document.getElementById('tutMcFix')"):   # ライトが足りない項目の「💡 自動ライティング…」
            marks += ",{t:'#tutMcFix',n:4,at:'l'}"
        marks += ",{t:'#tutMcCur',n:5,at:'l'},{t:'#tutMcOther',n:6,at:'l'}"
        t.shot("09-1-mapcheck", marks="[" + marks + "]", clip=box(ed, ["#mcPanel"], pad=44))
        t.click_el("#mcPanel .mcTab[data-tab=bl]"); ed.wait(1.0)
        t.shot("09-2-bl-criteria", marks="""[
          {t:'#mcPanel .blBanner',n:1,at:'l'},{t:'#mcPanel .blOnly',n:2,at:'l'},
          {t:'#mcPanel .blKind',n:3,at:'r'}]""", clip=box(ed, ["#mcPanel"], pad=44))
        # 09-2b: 1つの項目の中の、今の難易度（Hard・紫の札・拍が出ている）と別の難易度（Expert・拍を隠した行）の所見。
        # 両方に拍のある項目（開始直後のノーツ R1.D.1）を真ん中へ出し、パネルの幅で、その項目と前後の項目だけを撮る
        rule = ed.js("""(()=>{ const p=document.getElementById('mcPanel');
          for(const o of p.querySelectorAll('.blF.blOther')){ const rule=o.closest('.blRule');
            const c=[...rule.querySelectorAll('.blF')].find(f=>f.querySelector('.blDiff.cur')&&f.querySelector('.mcBeat'));
            if(!c) continue; o.id='tutBlOther'; c.id='tutBlCur'; rule.id='tutBlRule'; rule.scrollIntoView({block:'center'});
            const pv=rule.previousElementSibling, nx=rule.nextElementSibling;
            if(pv&&pv.classList.contains('blRule')) pv.id='tutBlPrev'; if(nx&&nx.classList.contains('blRule')) nx.id='tutBlNext';
            return rule.querySelector('.blId').textContent; }
          return null; })()""")
        if not rule:
            raise SystemExit("BL評価リストに、今の難易度と別の難易度の両方に拍のある項目がありません")
        ed.wait(0.4)
        pr = t.rect("#mcPanel")
        top = t.rect("#tutBlPrev" if ed.js("!!document.getElementById('tutBlPrev')") else "#tutBlRule")
        bot = t.rect("#tutBlNext" if ed.js("!!document.getElementById('tutBlNext')") else "#tutBlRule")
        t.shot("09-2b-bl-other-diff", marks="[{t:'#tutBlCur',n:1,at:'l'},{t:'#tutBlOther',n:2,at:'l'}]",
               clip=(round(pr["x"]) - 30, round(top["y"]) - 3, round(pr["w"]) + 60, round(bot["y"] + bot["h"] - top["y"]) + 6))
        print("09-2b の項目:", rule)
        if has_plugin:   # BL評価リストを開くと自動で測る（別プロセス）。★の欄に入るまで待つ
            wait_until(ed, "(()=>{const i=document.querySelector('#mcPanel .blStars input[data-star]');return !!i&&i.value!==''})()",
                       "BL評価リストの★/Techが自動で入りません", timeout=60)
        ed.js("(()=>{const s=document.querySelector('#mcPanel .blStarsBox'); if(s) s.scrollIntoView({block:'center'}); return 1})()")
        ed.wait(0.5)
        t.shot("09-3-bl-stars", marks="[{t:'#mcPanel .blRtCtl',n:1,at:'l'},{t:'#mcPanel .blStars',n:2,at:'l'}]",
               clip=box(ed, ["#mcPanel"], pad=44))
        t.click_el("#mcPanel .mcTab[data-tab=mc]"); ed.wait(0.3)   # 次回開いた時のタブを元へ戻す
        t.click_el("#mcPanel .mcClose"); ed.wait(0.5)

        # ---- 9章: カバー画像の補正（少しだけ正方形でない画像を選ぶ → チェックの「🖼 カバー画像を補正…」→ 確認 → INFOのカード） ----
        ed.js("""(()=>{ const prev=window.showOpenFilePicker;
          window.showOpenFilePicker=async(opt)=>{
            if(!JSON.stringify((opt&&opt.types)||[]).includes('image/')) return prev(opt);
            const W=512,H=496, c=document.createElement('canvas'); c.width=W; c.height=H; const g=c.getContext('2d');
            const gr=g.createLinearGradient(0,0,W,H); gr.addColorStop(0,'#ff3355'); gr.addColorStop(1,'#2d7dff');
            g.fillStyle=gr; g.fillRect(0,0,W,H); g.fillStyle='#fff'; g.font='bold 92px sans-serif'; g.textAlign='center';
            g.fillText('NLM',W/2,232); g.font='bold 48px sans-serif'; g.fillText('Tutorial',W/2,312);
            const blob=await new Promise(r=>c.toBlob(r,'image/png'));
            const f=new File([blob],'my-cover.png',{type:'image/png'});
            return [{kind:'file',name:'my-cover.png',getFile:async()=>f}]; };
          return 1; })()""")
        t.click_el("#nodeColModeLabel .mlItem[data-mode=info]"); ed.wait(1.5)   # INFOへ（8章で拡大したままなので、.で全体が見える位置へ戻す）
        ed.move(1200, 300); ed.key("."); ed.wait(0.8)
        t.click_el("#tutOut0 h3"); ed.wait(0.5)   # 8章で足した書き出しノード（何もつながっていない）から、元の書き出しノードへ
        t.click_el("#tutN_cover .nPick")
        COVER = "(async()=>JSON.stringify((await window._dbgApp.mapCheckInput()).cover))()"
        wait_until(ed, COVER + ".then(c=>c!=='null')", "選んだカバー画像が書き出しに入りません")   # 画像の作成（toBlob）はヘッドレスだと遅い
        ed.move(1200, 300); ed.key("Tab"); ed.wait(1.0)   # NLEへ戻す
        t.click_el("#mCheckBtn"); ed.wait(0.5)
        t.click_el(".mbMenu button[data-act=mapcheck]")
        wait_until(ed, "!!document.querySelector('#mcPanel .mcFix[data-fix=cover]')",
                   lambda: "カバー画像を補正のボタンが出ません: " + str(ed.js(COVER)))
        t.click_el("#mcPanel .mcFix[data-fix=cover]")
        wait_until(ed, "!!document.querySelector('#dirtyDlg canvas')", "カバー画像の補正の確認が出ません")
        ed.js("(()=>{const d=document.getElementById('dirtyDlg'); d.querySelector('.cfModes').id='tutCfModes'; d.querySelector('canvas').parentElement.parentElement.id='tutCfPrev'; return 1})()")
        t.shot("09-5-cover-fit-dialog", marks="[{t:'#tutCfModes',n:1,at:'l'},{t:'#tutCfPrev',n:2,at:'l'}]",
               clip=box(ed, ["#dirtyDlg"], pad=44))
        t.click_el("#dirtyDlg button.pri")
        wait_until(ed, "!document.querySelector('#mcPanel .mcFix[data-fix=cover]')", "補正した後もカバー画像の項目が残っています")
        t.click_el("#mcPanel .mcClose"); ed.wait(0.5)
        t.click_el("#nodeColModeLabel .mlItem[data-mode=info]"); ed.wait(1.5)   # INFOのカバー画像ノード
        ed.move(1200, 300); ed.key("."); ed.wait(0.8)
        nr = t.rect("#nodecol")
        for _ in range(8):   # カバー画像ノード全体（下端の補正の表示まで）が INFO 画面の高さに入るまで縮小する
            c = t.rect("#tutN_cover")
            if c["h"] + 40 < nr["h"]:   # 下の移動で上端を INFO 画面の上から 30px に置く＝下に 10px 残る
                break
            ed.wheel(nr["x"] + nr["w"] / 2, nr["y"] + nr["h"] / 2, 120); ed.wait(0.3)
        for _ in range(4):   # 入る範囲でできるだけ大きく（全体を見せる「.」の位置は小さすぎて補正の文字が読みにくい）
            ed.wheel(nr["x"] + nr["w"] / 2, nr["y"] + nr["h"] / 2, -120); ed.wait(0.3)
            if t.rect("#tutN_cover")["h"] + 40 >= nr["h"]:
                ed.wheel(nr["x"] + nr["w"] / 2, nr["y"] + nr["h"] / 2, 120); ed.wait(0.3)
                break
        # 左下の曲の情報（basic.wav・BPM など）に重ならないよう、ノードを曲の情報の右・画面の上寄りへ動かす（中ボタンのドラッグ）
        c = t.rect("#tutN_cover")
        sx, sy = nr["x"] + nr["w"] / 2, nr["y"] + nr["h"] / 2
        ed.drag(sx, sy, sx + (nr["x"] + 360 - c["x"]), sy + (nr["y"] + 30 - c["y"]), button="middle"); ed.wait(0.5)
        x, y, w, h = box(ed, ["#tutN_cover"], pad=50)
        x1, y1 = min(x + w, nr["x"] + nr["w"]), min(y + h, nr["y"] + nr["h"])
        x, y = max(x, nr["x"]), max(y, nr["y"])
        t.shot("09-6-cover-fit-card", marks="[{t:'#tutN_cover .nCovFit span',n:1,at:'l'},{t:'#tutN_cover .nCovFitOff',n:2,at:'r'}]",
               clip=(round(x), round(y), round(x1 - x), round(y1 - y)))
        # AutoModder のタブ（09-8・09-7）は、曲の情報がそろった元の書き出しノードがアクティブな今のうちに撮る
        if mts.wanted("09-7-") or mts.wanted("09-8-"):
            ed.move(1200, 300); ed.key("Tab"); ed.wait(1.0)   # NLEへ
            automodder_shots(ed, t)
            t.click_el("#nodeColModeLabel .mlItem[data-mode=info]"); ed.wait(1.5)   # INFOへ戻す
        t.click_el("#tutOut1 h3"); ed.wait(0.5)   # アクティブな書き出しノードを元に戻す（難易度を測るの画像を前と同じ状態で撮る）
        ed.move(1200, 300); ed.key("Tab"); ed.wait(1.0)   # NLEへ戻す

        t.click_el("#mCheckBtn"); ed.wait(0.5)
        t.click_el(".mbMenu button[data-act=rating]")
        move_panel(ed, "#rtPanel")
        for _ in range(120):   # 測定（別プロセス）の完了を待つ
            ed.wait(0.5)
            if ed.js("!!document.querySelector('#rtPanel .rtTable, #rtPanel .rtIntro, #rtPanel .rtErr')"):
                break
        ed.wait(0.5)
        has_table = ed.js("!!document.querySelector('#rtPanel .rtTable')")
        marks = ("[{t:'#rtPanel .rtTable',n:1,at:'l'},{t:'#rtPanel .rtRun',n:2,at:'l'},{t:'#rtPanel .rtPlug',n:3,at:'l'}]"
                 if has_table else "[{t:'#rtPanel .rtInstall',n:1,at:'b'}]")
        t.shot("09-4-rating", marks=marks, clip=box(ed, ["#rtPanel"], pad=44))
        print("測定結果あり" if has_table else "未導入の画面")
        t.click_el("#rtPanel .rtClose"); ed.wait(0.4)

        # ---- 3章・12章: MEDIA ライブラリ（MEDIA の幅を変えるので最後に撮る） ----
        media_library(ed, t)
        print(ed.errors())


if __name__ == "__main__":
    main()
