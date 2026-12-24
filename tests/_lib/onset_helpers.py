"""打点モード（「打点で置く補助」・js/onsets/onset-pane.js・2026-12-13）のテスト部品（e2e_nle/test_onsets.py・画面テスト・英語表示の点検で使う）。

打点の仕事（/__analysis/onsets）は偽物（analysis_helpers の ana_mock）。寄せ直し（/__analysis/onsetSnap）は本物のテストのサーバーへ通す
（分ける部品は要らない・numpy だけ）。素材 basic は BPM 120・音源 16 秒（32 拍）・無音追加 0。
- sample_onsets(): 合成の打点の形（拍で決めた時刻・キック＝拍の頭／スネア＝奇数拍／ハイハット＝1/4 拍＋拍 24〜26 の 3 連符／歌・ベース・その他。
  歌は拍 4〜7・12〜13・20〜22＝構成の細かい区切り（STRUCT）の区間なら 2・4・6 番目が歌・ほかはドラム（区間の初めの選択））
- weak_onsets(rise=False): 歌の弱い打点（前の音符にまとめた物）のある合成の打点の形。拍 4〜12 はドラム・その他が無く、歌の谷の浅い続き（weak）がまとまる。
  寄せた結果の印 m は WEAK_M（拍→m）・WEAK_PICK＝拍 4〜12 で歌だけをオンにした区間。rise=True＝立ち上がりと谷の列（WEAK_RISE）も付ける＝拾い方の版 2 の形・
  出てくる量は WEAK_AT（拍→量）
- sample_snap(ons, grid): Python の onset_snap で寄せた結果（打点の仕事の結果に入れる）
- onset_mock(ed, …): 解析（テンポは今と同じ＝確認の画面なし・構成は STRUCT）に続く打点の仕事の応答を差し替える
- onset_on(ed): 環境設定「打点も解析する」を自分で選んだオン（'1'・localStorage。テストの環境は '0'＝tools/cdp.py の TEST_SETTINGS。キーが無い既定は
  部品が使えればオン＝tests/e2e_nle/test_onset_flow.py）
- to_onset(ed) / to_nle(ed): 下の列を打点モード／NLE へ（NLE の見出しの上で Tab）
- ons(ed) / oscr(ed, beat): 状態（window._dbgApp.onsets()）と画面の位置（onsetScreen）
- open_with_onsets(ed, ons, pick): プロジェクトの onsets に入れて開き直す（applyProject）
"""
import json

from analysis_helpers import TEMPO_SAME, ana_mock, status_seq
from e2e_helpers import wait_until

BPM = 120.0
UNIT = (128, 22050)


def _f(beat):
    return round(beat * 60 / BPM * UNIT[1] / UNIT[0])


def _pack(items, vocal=False):
    """[(拍, 強さ[, 長さの拍, midi[, weak]])] → {t:差分, s, …}"""
    items = sorted(items, key=lambda x: x[0])
    fs = [_f(x[0]) for x in items]
    out = {"t": [f - (fs[i - 1] if i else 0) for i, f in enumerate(fs)], "s": [x[1] for x in items]}
    if vocal:
        out["len"] = [_f(x[2]) for x in items]
        out["midi"] = [x[3] for x in items]
        out["weak"] = [x[4] if len(x) > 4 else 0 for x in items]
    return out


def sample_onsets(audio="ab" * 32, vocal=None, quiet=None):
    """vocal＝歌の音符 [(拍, 強さ, 長さの拍, midi[, weak])] を差し替える（None＝既定の 10 個）・quiet＝(頭, 終わり) の拍にドラム・その他を置かない"""
    kick = [(b, 1000 if b % 4 == 0 else 850) for b in range(32)]
    snare = [(b, 900) for b in range(32) if b % 2 == 1]
    hihat = [(b + x / 4, 700 if x == 2 else 400) for b in range(32) for x in range(4)]
    hihat += [(b + x / 3, 500) for b in (24, 25) for x in (1, 2)]
    other = [(b + x / 3, 600 if x == 0 else 450) for b in range(8, 16) for x in range(3)]
    bass = [(b / 2, 800 if b % 2 == 0 else 500) for b in range(64)]
    if vocal is None:
        vocal = [(b, 900, 0.75, 640 + int(b * 2)) for b in (4, 5, 6, 7, 12, 12.5, 13, 20, 21, 22)]
    if quiet:
        kick, snare, hihat, other = ([x for x in v if not quiet[0] - 0.01 <= x[0] < quiet[1]] for v in (kick, snare, hihat, other))
    return {"ver": 1, "calc": 1, "unit": list(UNIT), "dur": 16.0, "audio": audio, "sep": "test",
            "parts": {"kick": _pack(kick), "snare": _pack(snare), "hihat": _pack(hihat), "other": _pack(other), "bass": _pack(bass),
                      "vocal": _pack(vocal, True)}}


# 弱い打点の見本（拍, 強さ, 長さの拍, midi×10, weak, 寄せた結果の m）。m は、拍 4〜12（ドラム・その他が無い）の weak＝前の音符にまとめた物: 高さがすぐ前の歌の音符から
# 2 半音以上変われば 2・同じ高さ／1 オクターブの取り違え／高さが分からない（0）なら 1。拍 17 は weak でもキックが鳴る＝ふつう（0）
WEAK_VOCAL = [(4, 1000, 0.4, 640, 0, 0), (4.5, 900, 0.4, 640, 1, 1), (5, 1000, 0.4, 610, 1, 2), (5.5, 1000, 0.4, 612, 1, 1), (6, 1000, 0.4, 732, 1, 1),
              (7, 800, 0.4, 700, 0, 0), (7.5, 1000, 0.4, 0, 1, 1), (8, 900, 0.4, 740, 1, 1), (9, 900, 0.4, 720, 1, 2), (9.5, 900, 0.4, 701, 1, 1),
              (10, 900, 0.4, 701, 0, 0), (16, 900, 0.4, 640, 0, 0), (17, 900, 0.4, 600, 1, 0)]
WEAK_M = {v[0]: v[5] for v in WEAK_VOCAL}
WEAK_PICK = {"v": 1, "regions": [{"beat": b, "key": "", "on": on, "amt": {"vocal": 0.5, "drums": 0.5, "bass": 0.5, "other": 0.5}, "drum": ["kick", "snare"]}
                                 for b, on in ((0, []), (4, ["vocal"]), (12, []))]}


# 同じ見本の立ち上がり×1000 と谷 dB×10（拾い方の版 2）。高さの順（m=2 から）とは違う順にしてある
WEAK_RISE = {4: (1300, -200), 4.5: (950, -5), 5: (300, 0), 5.5: (780, 12), 6: (780, 5), 7: (500, 200), 7.5: (640, 0), 8: (540, 0), 9: (460, 20), 9.5: (1200, -50),
             10: (900, 35), 16: (2000, 60), 17: (700, 25)}
# 拍 4〜12 の弱い打点が出てくる量（立ち上がりの強い順。拍 5.5 は 0.7 以上で谷 1dB 以上＝確からしい物・拍 6 は同じ立ち上がりで谷が浅い＝残り）
WEAK_AT = {9.5: 0.51, 4.5: 0.54, 5.5: 0.574, 6: 0.629, 7.5: 0.697, 8: 0.805, 9: 0.895, 5: 0.982}


def weak_onsets(rise=False):
    o = sample_onsets(vocal=[v[:5] for v in WEAK_VOCAL], quiet=(4, 12))
    if rise:
        o["calc"] = 2
        o["parts"]["vocal"].update(rise=[WEAK_RISE[v[0]][0] for v in WEAK_VOCAL], dip=[WEAK_RISE[v[0]][1] for v in WEAK_VOCAL])
    return o


GRID = {"bpm": 120, "leadMs": 0, "tp": [], "mb": 0, "ms": None}


def sample_snap(ons, grid=GRID):
    from song_analysis import onset_snap   # .venv-build の numpy（打点の部品）
    from song_analysis.service import _plain
    return _plain(onset_snap.snap(onset_snap.check_onsets(ons), onset_snap.check_grid(grid)))


def onset_status(result, steps=(("separate", 0.3), ("detect", 0.8), ("snap", 0.98))):
    """打点の仕事の進み具合の応答（段 step 付き）→ done"""
    return [{"ok": True, "state": "running", "stage": "onsets", "progress": p, "step": s, "result": None, "error": None} for s, p in steps] + \
           [{"ok": True, "state": "done", "stage": "onsets", "progress": 1, "step": "snap", "result": result, "error": None}]


def onset_mock(ed, ons=None, snap=True, **over):
    """解析（テンポ＝今と同じ・構成＝STRUCT）と打点の仕事 o1 の応答。snap=True＝Python で寄せた結果を入れる・None＝入れない（画面が寄せ直す）"""
    ons = ons or sample_onsets()
    res = {"onsets": ons, "snap": sample_snap(ons) if snap is True else snap}
    q = {"req_onsets": {"ok": True, "job": "o1"}, "status_o1": onset_status(res)}
    q.update(over)
    ana_mock(ed, tempo=TEMPO_SAME, **q)
    return res


def onset_on(ed, on=True):
    ed.js(f"localStorage.setItem('bsnm_onsetAna','{1 if on else 0}');(e=>{{if(e) e.checked={str(on).lower()};}})(document.getElementById('onsetAnaOn'));true")


def ons(ed):
    return ed.js("window._dbgApp.onsets()")


def oscr(ed, beat=None):
    return ed.js(f"window._dbgApp.onsetScreen({'null' if beat is None else beat})")


def _tab_node(ed):
    r = ed.js("(r=>({x:r.left+r.width/2,y:r.top+r.height/2}))(document.getElementById('nodeColBar').getBoundingClientRect())")
    ed.move(r["x"], r["y"]); ed.wait(0.15); ed.key("Tab"); ed.wait(0.25)


def to_view(ed, view, tries=6):
    for _ in range(tries):
        if ed.js("window._dbgApp.view()") == view:
            break
        _tab_node(ed)
    wait_until(ed, f"window._dbgApp.view()==={json.dumps(view)}", label=f"下の列を {view} へ")


def to_onset(ed):
    to_view(ed, "onset")
    wait_until(ed, "(o=>o&&o.shown)(window._dbgApp.onsets())", label="打点モード")


def pane_h(ed, h):
    """打点の欄（キャンバス）の高さを h（px）にする（上の段の高さ＝上下の分割の線を動かしたのと同じ。None＝窓の大きさごとの既定へ戻す）。窓は十分高くしておく"""
    if h is None:
        ed.js("document.getElementById('toprow').style.height='';window.dispatchEvent(new Event('resize'));true")
    else:
        ed.js("(h=>{ const t=document.getElementById('toprow'), c=document.getElementById('oncv').getBoundingClientRect().height;"
              f" t.style.height=(t.getBoundingClientRect().height+h-c)+'px'; window.dispatchEvent(new Event('resize')); return 1; }})({h})")
        wait_until(ed, f"Math.abs(window._dbgApp.onsetScreen(null).h-{h})<0.6", label=f"欄の高さ {h}")
    ed.wait(0.3)


def to_nle(ed):
    to_view(ed, "nle")


def wait_fresh(ed, label="打点を今の目盛りへ寄せた"):
    wait_until(ed, "(o=>o&&o.has&&o.fresh&&!o.snapping)(window._dbgApp.onsets())", label=label)


def open_with_onsets(ed, ons_, pick=None):
    """今のプロジェクトの onsets に入れて開き直す"""
    pj = json.loads(ed.js("window._dbg.rt.buildProjectText()"))
    o = dict(ons_)
    if pick is not None:
        o["pick"] = pick
    pj["onsets"] = o
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(pj, ensure_ascii=False)}); return 1; }})()")
    return pj


def line_y(ed, line, frac=0.6):
    s = oscr(ed)
    y0, y1 = s["lines"][line]
    return y0 + (y1 - y0) * frac


def btn(ed, kind, line, k=None):
    s = oscr(ed)
    b = next((b for b in s["btns"] if b["kind"] == kind and b["line"] == line and (k is None or b["k"] == k)), None)
    assert b, f"溝の部品が見つかりません: {kind} {line} {k}"
    return b


def click_btn(ed, kind, line, k=None):
    b = btn(ed, kind, line, k)
    ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    ed.wait(0.1)


def set_amt(ed, line, a, steps=1):
    """量のつまみを a（0〜1）の所までドラッグ（steps＝動かす回数）"""
    b = btn(ed, "amt", line)
    x0, x1 = b["x"] + 4, b["x"] + b["w"] - 4
    y = b["y"] + b["h"] / 2
    ed.drag(x0, y, x0 + (x1 - x0) * a, y, steps=steps)
    ed.wait(0.1)


def click_region(ed, beat, **mods):
    s = oscr(ed, beat)
    ed.click(s["x"], s["reg"], **mods)
    ed.wait(0.1)


def onset_tour(ed, scan):
    """英語表示の点検（english_ui_helpers.tour）用: 打点モード（データ無しの中身＝部品が無い時・ある時・［♪ 打点を鳴らす］のツールチップと状態の帯・
    部品が無い時の部品を入れる画面・部品を入れ終わった時の「今の曲の打点の解析を始めますか？」・届いた知らせ（トーストと帯の上の［打点モードを開く］）・
    ライン・溝・区間の行・ライン・使う打点の行のツールチップ・右クリックのメニュー）。最後にデータを消し、設定を戻して NLE へ"""
    from analysis_helpers import ana_mock, click_sel
    from sepui_helpers import (GPU_NONE, sep_click, sep_close, sep_go, sep_job, sep_mock, sep_off, sep_pack_info, sep_status, wait_closed,
                               wait_phase)   # 部品の状態は偽物
    onset_on(ed)
    ed.js("(b=>{ if(b&&!document.querySelector('#nodeKeys.keysFolded')) b.click(); return 1; })(document.querySelector('#nodeKeys .mkFold'))")
    # データ無しの中身: 部品が無い＝［Install the component…］（下で部品を入れる画面・頭に「まだ使えません」）
    sep_mock(ed, status=sep_status())
    to_onset(ed)
    wait_until(ed, "(o=>o.empty==='noSep'&&o.sepBtn)(window._dbgApp.onsets())", label="［Install the component…］")
    scan(ed, "打点モード（データ無し・部品が無い）")
    c = btn(ed, "click", None)   # 「使う打点」の下の［♪ 打点を鳴らす］: ツールチップ → 押して状態の帯 → 戻す
    ed.move(c["x"] + c["w"] / 2, c["y"] + c["h"] / 2); ed.wait(0.3)
    scan(ed, "打点モードの［♪ 打点を鳴らす］のツールチップ")
    ed.click(c["x"] + c["w"] / 2, c["y"] + c["h"] / 2); ed.wait(0.2)
    scan(ed, "打点モードの［♪ 打点を鳴らす］の入（状態の帯）")
    ed.click(c["x"] + c["w"] / 2, c["y"] + c["h"] / 2); ed.wait(0.2)
    click_sel(ed, "#onsetSepBtn")
    wait_phase(ed, "choose")
    scan(ed, "打点: 部品が無い時の案内")
    sep_close(ed)
    # 部品を入れ終わった時の「今の曲の打点の解析を始めますか？」（入れる画面の［インストール］→ 済む → 閉じる）→［Not now］
    oa = "#dirtyDlg[data-ana=onsetAsk]"
    sep_mock(ed, status=[sep_status(gpu=GPU_NONE), {"waitFor": "oa", "then": sep_status(gpu=GPU_NONE, job=sep_job())},
                         sep_status(installed=True, pack=sep_pack_info("cpu"), gpu=GPU_NONE, job=sep_job("done", stage="done", progress=1.0))],
             install=sep_status(gpu=GPU_NONE, job=sep_job()))
    click_sel(ed, "#onsetSepBtn")
    wait_phase(ed, "choose")
    sep_click(ed, "#siInstall"); wait_phase(ed, "installing")
    sep_click(ed, "#siClose"); wait_closed(ed)
    sep_go(ed, "oa")
    wait_until(ed, f"!!document.querySelector('{oa}')", label="今の曲の打点の解析を始めますか")
    scan(ed, "打点: 部品を入れ終わった時の確認")
    click_sel(ed, f"{oa} .ddBtns button[data-v=later]")
    wait_until(ed, f"!document.querySelector('{oa}')", label="閉じる")
    # 部品がある＝［Analyze onsets］と時間の目安
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cu128")))
    to_view(ed, "info"); to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().startBtn", label="［Analyze onsets］")
    scan(ed, "打点モード（データ無し）")
    sep_off(ed)
    onset_mock(ed)
    click_sel(ed, "#onsetStartBtn")
    wait_until(ed, "(o=>o&&o.has&&o.fresh)(window._dbgApp.onsets())", label="打点が届く")
    scan(ed, "打点モード（届いた知らせ・ライン）")
    from stem_helpers import stem_tour   # パートの音を聞く（溝の 🎧・札・もう一度分ける画面・2026-12-13）
    stem_tour(ed, scan)
    # 打点も解析した時の「次にやること」の案内（2026-12-13）: 打点モードへの入り方と分割「打点」の段 →「次から出さない」で元の設定（出さない）へ
    from analysis_helpers import GUIDE, guide_on, start_from_menu, wait_guide
    guide_on(ed)
    onset_mock(ed)
    start_from_menu(ed)
    wait_guide(ed)
    wait_until(ed, f"(d=>!!d&&d.dataset.onset==='1')(document.querySelector('{GUIDE}'))", label="案内（打点）")
    scan(ed, "打点: 解析が終わった時の案内（打点モード・分割「打点」の段）")
    click_sel(ed, f"{GUIDE} #anaGuideNever")
    click_sel(ed, f"{GUIDE} .ddBtns button.pri")
    wait_until(ed, f"!document.querySelector('{GUIDE}')", label="案内が閉じる")
    # NLE で解析して打点が届いた時の帯の上の知らせ（［Open the Onsets mode］［×］）→ 押して打点モードへ
    to_view(ed, "nle")
    onset_mock(ed)
    start_from_menu(ed)
    wait_until(ed, "window._dbgApp.analysis().done", label="届いた知らせ")
    scan(ed, "打点: 届いた知らせ（打点モードを開く）")
    click_sel(ed, "#anaMsg .amGo")
    wait_until(ed, "window._dbgApp.view()==='onset'", label="打点モードへ")
    b = btn(ed, "amt", "drums")
    ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2); ed.wait(0.3)
    scan(ed, "打点モードの溝のツールチップ")
    b = btn(ed, "amt", "vocal")
    ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2); ed.wait(0.3)
    scan(ed, "打点モードの歌の量のつまみのツールチップ")   # 弱い打点の文が付く
    s = oscr(ed, 2)
    ed.move(s["x"], line_y(ed, "bass")); ed.wait(0.3)
    scan(ed, "打点モードの区間のツールチップ")   # ラインの上（ダブルクリック＝パートの入/切）
    pane_h(ed, 400)   # 高い欄＝歌は音の高さの箱（読み方の文が付く）
    ed.move(oscr(ed, 2)["x"], line_y(ed, "vocal")); ed.wait(0.3)
    scan(ed, "打点モードの歌の箱のツールチップ（高い欄）")
    pane_h(ed, None)
    s = oscr(ed, 2)
    ed.move(s["x"], s["reg"]); ed.wait(0.3)
    scan(ed, "打点モードの区間の行のツールチップ")
    ed.move(s["x"], s["used"]); ed.wait(0.3)
    scan(ed, "打点モードの使う打点の行のツールチップ")
    ed.move(s["left"] + 50, s["lines"]["bass"][0] + 10); ed.wait(0.3)
    scan(ed, "打点モードの溝のパートの名前のツールチップ")
    ed.click(s["x"], line_y(ed, "bass"), button="right"); ed.wait(0.4)
    scan(ed, "打点モードの右クリック")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent==='Remove the onset data').click();true")
    wait_until(ed, "!window._dbgApp.onsets().has", label="打点のデータを消す")
    onset_on(ed, False)
    to_view(ed, "nle")
