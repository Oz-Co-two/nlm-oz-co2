"""打点モード（「打点で置く補助」の画面・js/onsets/onset-pane.js・2026-12-13）。打点の仕事（/__analysis/onsets）は偽物、寄せ直し（onsetSnap）は
本物のテストのサーバー（tests/_lib/onset_helpers.py）。素材 basic は BPM 120・音源 16 秒（32 拍）。
環境設定「打点の解析を使う」→ 曲の解析の後に続けて打点の仕事・下の列のモード（NLE → 打点 → INFO）・区間の選択とつまみ・分ける・つなぐ・Undo・
保存して開き直す・部品が無い時の案内・目盛りが変わったら寄せ直す。docs/開発メモ/打点.md「画面（打点モード）」"""
import json

from sepui_helpers import sep_mock, sep_pack_info, sep_status, wait_phase   # 曲をパートに分ける部品を入れる画面（部品が無い時に開く）
from analysis_helpers import STRUCT, TEMPO_SAME, ana, ana_calls, ana_go, ana_mock, click_sel, start_from_menu
from e2e_helpers import dirty, hover_3d, node_col_to, project, wait_until
from nle_helpers import open_nle, redo, take_errors, undo
from stem_helpers import load_song
from onset_helpers import (WEAK_AT, WEAK_M, WEAK_PICK, btn, click_btn, click_region, line_y, ons, onset_mock, onset_on, onset_status, open_with_onsets, oscr, pane_h,
                           sample_onsets, set_amt, to_nle, to_onset, to_view, wait_fresh, weak_onsets)

PICK4 = {"v": 1, "regions": [{"beat": b, "key": k, "on": ["drums"], "amt": {"vocal": 0.5, "drums": 0.5, "bass": 0.5, "other": 0.5}, "drum": ["kick", "snare"]}
                             for b, k in ((0, "A"), (8, "B"), (16, "A"), (24, "B"))]}
SEP = "#dirtyDlg[data-dlg=sepInstall]"   # 曲をパートに分ける部品を入れる画面（tests/e2e_nle/test_sep_install.py）
# 合成の打点（sample_onsets）と構成の細かい区切り（STRUCT）の区間で、初めの選択（歌の区間は歌・ほかはドラム 50%）の使う打点
USED_AUTO = [float(b) for b in range(12)] + [12.0, 12.5, 13.0] + [16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0] + [float(b) for b in range(24, 32)]


def _open(t, fx="basic"):
    ed = open_nle(t, fx)
    wait_until(ed, "!document.getElementById('bootCover')&&window._dbgApp.analysis().startBtn", label="［曲を解析］が出る")
    click_sel(ed, "#nodeKeys .mkFold")   # 右上の早見表をたたむ（区間の行・ラインの右の方に重なる＝クリックが早見表に当たる）
    return ed


def _open_data(t, pick=PICK4):
    """basic を開き、合成の打点と区間を入れて開き直す → 寄せ直しが終わるまで"""
    ed = _open(t)
    ana_mock(ed)   # 寄せ直し（onsetSnap）は本物へ通しつつ、送った物を数える
    open_with_onsets(ed, sample_onsets(), pick)
    wait_fresh(ed)
    return ed


def _label(ed):
    """下の列の見出しに並んだ画面の名前（今の物の後ろに *）と［TAB］のツールチップ"""
    return ed.js("[[...document.querySelectorAll('#nodeColModeLabel .mlSet>*')].map(e=>e.textContent+(e.classList.contains('mlCur')?'*':'')),"
                 " document.querySelector('#nodeColModeLabel .mlTab')?.title]")


def _wait_label(ed, items):
    wait_until(ed, f"JSON.stringify([...document.querySelectorAll('#nodeColModeLabel .mlSet>*')].map(e=>e.textContent+(e.classList.contains('mlCur')?'*':'')))"
                   f"==={json.dumps(json.dumps(items, ensure_ascii=False, separators=(',', ':')))}", label=f"見出し {items}")


def _toast(ed):
    return ed.js("(e=>e.style.display==='none'?'':e.textContent)(document.getElementById('errToast'))")


def test_onsets_header_always(t):
    '''下の列の見出しは左上の窓（MEDIA・PREVIEW・REPLAY）と同じ形: NLE・ONSET（打点モード）・INFO をいつも同じ順に並べ、今の物に枠。ほかの名前を押すとその画面へ直接移り、
    ［TAB］と Tab は NLE → 打点 → INFO と回る（2026-12-13 利用者の決定＝「打点の解析を使う」がオフでデータが無くても打点を出す）。
    データが無い打点モードには説明と［🧩 部品を入れる…］（テストのサーバーは部品が入っていない。部品がある時の［🎯 打点を解析］は
    tests/e2e_nle/test_onset_flow.py）。見出しのクリックは下の NLE へ通さない'''
    ed = _open(t)
    t.eq((ed.js("localStorage.getItem('bsnm_onsetAna')"), ons(ed)["autoOn"]), ("0", False), "テストの環境は「打点も解析する」が '0'（tools/cdp.py）＝オフ")
    _wait_label(ed, ["NLE*", "ONSET", "INFO"])
    t.eq(_label(ed), [["NLE*", "ONSET", "INFO"], "クリックで ONSET へ切り替え"], "設定オフ・データ無しでも 3 つ並べる・［TAB］の行き先は打点")
    t.eq(ons(ed)["avail"], True, "打点モードは回る")
    t.eq(ed.js("[...document.querySelectorAll('#nodeColModeLabel .mlItem')].map(e=>e.title)"),
         ["クリックで ONSET へ切り替え", "クリックで INFO へ切り替え"], "ほかの名前のツールチップ")
    # Tab: NLE → 打点 → INFO → NLE
    to_onset(ed)
    wait_until(ed, "(o=>o.empty==='noSep'&&o.sepBtn)(window._dbgApp.onsets())", label="説明と［部品を入れる］")
    o = ons(ed)
    t.eq((o["mode"], o["has"], o["used"], o["usedBeats"]), ("onset", False, [], []), "データ無し・使う打点は空")
    t.eq(ed.js("[getComputedStyle(document.getElementById('nodepane')).display, getComputedStyle(document.getElementById('onsetPane')).display,"
               " getComputedStyle(document.getElementById('overview')).display, getComputedStyle(document.getElementById('specPane')).display]"),
         ["none", "block", "block", "block"], "NLE の代わりに打点の箱（Music・スペクトログラムはそのまま）")
    _wait_label(ed, ["NLE", "ONSET*", "INFO"])
    t.eq(_label(ed)[1], "クリックで INFO へ切り替え", "打点の［TAB］は INFO")
    s = oscr(ed, 4)
    ed.move(s["x"], line_y(ed, "bass")); ed.key("Tab")
    wait_until(ed, "window._dbgApp.view()==='info'", label="打点の上で Tab＝INFO")
    _wait_label(ed, ["NLE", "ONSET", "INFO*"])
    # 見出しの名前を押す＝その画面へ直接（INFO → 打点・打点 → NLE・NLE → INFO）
    n0, u0 = ed.js("window._dbgApp.state().counts.notes"), ed.js("window._dbgApp.state().undo")
    click_sel(ed, "#nodeColModeLabel .mlItem[data-mode=onset]")
    wait_until(ed, "window._dbgApp.view()==='onset'", label="見出しの打点を押す")
    _wait_label(ed, ["NLE", "ONSET*", "INFO"])
    click_sel(ed, "#nodeColModeLabel .mlItem[data-mode=nle]")
    wait_until(ed, "window._dbgApp.view()==='nle'", label="見出しの NLE を押す")
    _wait_label(ed, ["NLE*", "ONSET", "INFO"])
    click_sel(ed, "#nodeColModeLabel .mlItem[data-mode=info]")
    wait_until(ed, "window._dbgApp.view()==='info'", label="見出しの INFO を押す（打点を飛ばす）")
    click_sel(ed, "#nodeColModeLabel .mlTab")
    wait_until(ed, "window._dbgApp.view()==='nle'", label="［TAB］＝次（INFO → NLE）")
    _wait_label(ed, ["NLE*", "ONSET", "INFO"])
    click_sel(ed, "#nodeColModeLabel .mlTab")
    wait_until(ed, "window._dbgApp.view()==='onset'", label="［TAB］＝次（NLE → 打点）")
    to_view(ed, "nle")
    t.eq((ed.js("window._dbgApp.state().counts.notes"), ed.js("window._dbgApp.state().undo")), (n0, u0), "見出しのクリックで物を置かない・履歴に積まない")
    t.eq(ed.js("getComputedStyle(document.querySelector('#nodeColModeLabel .mlCur')).pointerEvents"), "none", "今の画面の名前はクリックを下へ通す")
    # 「打点の解析を使う」・データがあっても並びは同じ
    onset_on(ed)
    ed.wait(0.2)
    t.eq(_label(ed)[0], ["NLE*", "ONSET", "INFO"], "設定オンでも同じ並び")
    t.no_errors()


def test_onsets_sheet_shift_wheel(t):
    '''右下の早見表（ONSET）と「標準操作」に Shift＋ホイール（打点を外れて数字の分割で動く）の行がある（日英）。行は 3D ビュー・下の列からはみ出さない'''
    ed = _open(t)
    to_onset(ed)   # 右下の早見表をたたむ（onset_helpers）＝ひらいてから測る
    ed.js("document.querySelector('#nodeKeys.keysFolded .mkFold').click(); true")
    wait_until(ed, "!document.querySelector('#nodeKeys.keysFolded')&&document.querySelector('#nodeKeys .mkrow').getBoundingClientRect().height>0", label="早見表をひらく")
    for lang, a, b in (("ja", "打点を外れて数字の分割で移動Shift + 🖱️ ホイール", "タイムライン操作 / 打点を外れて🖱️ ホイール ／ ＋ Shift"),
                       ("en", "Move by the number snap (off the onsets)Shift + 🖱️ Wheel", "Scroll timeline / off the onsets🖱️ Wheel / + Shift")):
        ed.js(f"(()=>{{const s=document.getElementById('langSel'); s.value='{lang}'; s.onchange(); return 1}})()")
        for box, want in (("nodeKeys", a), ("commonKeys", b)):
            wait_until(ed, f"[...document.querySelectorAll('#{box} .mkrow')].some(r=>r.textContent==={json.dumps(want)})", label=f"{lang} {box}: {want}")
        r = ed.js("['nodeKeys','commonKeys'].map(id=>{ const e=document.getElementById(id), b=e.getBoundingClientRect(), p=e.offsetParent.getBoundingClientRect(),"
                  " w=[...e.querySelectorAll('.mkrow')].map(x=>x.getBoundingClientRect());"
                  " return {top:Math.round(b.top-p.top),bot:Math.round(p.bottom-b.bottom),left:Math.round(b.left-p.left),over:e.scrollWidth-e.clientWidth,last:Math.round(b.bottom-w[w.length-1].bottom)}; })")
        t.ok(all(x["top"] >= 0 and x["bot"] >= 0 and x["left"] >= 0 and x["over"] <= 0 and x["last"] >= 0 for x in r), f"{lang}: 早見表がはみ出さない {r}")
    t.no_errors()


def test_onsets_marker_key(t):
    '''打点モードの上でもマーカーのキー（Ctrl+E・ChroMapper モードは B）でマウスの拍にマーカーを置ける。Undo で戻る（NLE と同じ）'''
    from cm_helpers import press, set_mode
    ed = _open(t)
    open_with_onsets(ed, sample_onsets(), PICK4)   # データが無い打点モードの上では、マウスの拍が決まらない
    to_onset(ed)
    beats = lambda: ed.js("window._dbgApp.nle().markers.map(m=>m.beat)")
    for mode, key, beat, want in (("nlm", "Ctrl + E", 6, [6]), ("cm", "B", 10, [6, 10])):
        if mode == "cm":
            set_mode(ed, "cm")
        s = oscr(ed, beat)
        ed.move(s["x"], line_y(ed, "bass"))
        wait_until(ed, f"window._dbgApp.nle().hover==={beat}", label=f"{mode}: マウスの拍 {beat}")
        press(ed, key)
        wait_until(ed, f"window._dbgApp.nle().markers.length==={len(want)}", label=f"{mode}: {key} でマーカー")
        t.eq(beats(), want, f"{mode}: マウスの拍に置く")
    set_mode(ed, "nlm")
    ed.move(oscr(ed, 6)["x"], line_y(ed, "bass"))
    undo(ed)
    wait_until(ed, "window._dbgApp.nle().markers.length===1", label="Undo")
    t.eq(beats(), [6], "最後に置いた物が消える")
    t.no_errors()


def test_onsets_header_layout(t):
    '''見出しを並べても、右寄せの難易度の帯（#diffTools）と重ならない（狭い窓・英語の ONSETS でも 12px ほどあける＝見出しの幅を測って帯の最大幅を決める）・
    上下は BPM の帯と重ならない'''
    ed = _open(t)
    sizes = []
    try:
        for lang in ("ja", "en"):
            if lang == "en":
                ed.js("localStorage.setItem('bsnm_lang','en');true")
                ed.wait(0.6)   # config/settings.json へ写るのを待つ（開き直すと読み戻される）
                ed.reload(clear_storage=False)
                wait_until(ed, "!document.getElementById('bootCover')&&document.getElementById('mFileBtn').textContent.trim()==='File'", label="英語で起動")
            for w in (1600, 1100, 1000):
                ed.call("Emulation.setDeviceMetricsOverride", width=w, height=980, deviceScaleFactor=1, mobile=False)
                for view in ("nle", "onset"):
                    ed.wait(0.3)
                    node_col_to(ed, view)
                    ed.wait(0.2)
                    r = wait_until(ed, "(l=>{ const d=document.getElementById('diffTools').getBoundingClientRect(), m=document.getElementById('musicBar').getBoundingClientRect(),"
                                       " b=l.getBoundingClientRect(); return l.querySelector('.mlCur')&&b.width>0?{lr:b.right, lb:b.bottom, dl:d.left, mt:m.top,"
                                       " cur:l.querySelector('.mlCur').textContent}:null; })(document.getElementById('nodeColModeLabel'))", label="見出しの大きさ")
                    sizes.append((lang, w, r["cur"], round(r["dl"] - r["lr"]), round(r["mt"] - r["lb"])))
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
    t.ok(all(g >= 11 for *_, g, _ in sizes), f"難易度の帯と 12px ほどあける: {sizes}")
    t.ok(all(v >= 4 for *_, v in sizes), f"BPM の帯と上下に重ならない: {sizes}")
    t.eq(sorted({c for _, _, c, _, _ in sizes}), ["NLE", "ONSET", "ONSETS"], "日英の今の画面の名前")
    t.no_errors()


def test_onsets_auto_after_analysis(t):
    '''「打点の解析を使う」がオン: 曲の解析（テンポ→構成）が終わった所で続けて打点の仕事（音源の id と今の目盛り）。帯の知らせに段ごとの進み具合
    （曲をパートに分けています／打点を拾っています）。届くと区間は構成の細かい区切り（記号＝グループ）・初めの選択は区間ごとに 歌があれば歌・
    無ければドラム（キック・スネア）の量 50%＝使う打点は歌の区間は歌の音符・ほかは拍の頭。届いたのも Ctrl+Z で戻り（構成の帯は残る）、やり直しで戻る'''
    ed = _open(t)
    onset_on(ed)
    res = onset_mock(ed)
    ana_mock(ed, tempo=TEMPO_SAME, req_onsets={"ok": True, "job": "o1"},
             status_o1=[onset_status(res)[0], {"waitFor": "o", "then": onset_status(res)[1]}] + onset_status(res)[2:])
    n0 = ed.js("window._dbgApp.state().counts.notes")
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, "(a=>a.running&&a.running.stage==='onsets'&&a.msg.includes('30%'))(window._dbgApp.analysis())", label="打点の仕事の進み具合")
    a = ana(ed)
    t.eq((a["running"]["step"], a["msg"]), ("separate", "打点を解析中: 曲をパートに分けています 30%やめる"), "段ごとの知らせ")
    t.eq(len(a["labels"]), 4, "構成の帯はもう出ている")
    t.eq(ed.js("document.querySelector('#anaMsg .amBar i').style.width"), "30%", "バー＝打点の仕事の進み具合")
    body = ana_calls(ed, "onsets")[0]["body"]
    t.eq((body["audioId"], body["grid"]["bpm"], body["grid"]["leadMs"], body["grid"]["tp"], body["grid"]["ms"]), ("ab" * 32, 120, 0, [], None), "打点の仕事の依頼")
    ana_go(ed, "o")
    wait_until(ed, "(o=>o&&o.has)(window._dbgApp.onsets())", label="打点が届く")
    wait_until(ed, "!window._dbgApp.analysis().running", label="解析の終わり")
    t.ok(_toast(ed).startswith("✅ 打点を拾いました（歌 10・ドラム 180・ベース 64・その他 24）"), f"知らせ: {_toast(ed)}")
    o = ons(ed)
    t.eq([(r["beat"], r["key"]) for r in o["regions"]], [(s["start"], s["group"]) for s in STRUCT["segments"]], "区間＝構成の細かい区切り")
    t.eq([r["on"] for r in o["regions"]], [["drums"], ["vocal"], ["drums"], ["vocal"], ["drums"], ["vocal"], ["drums"], ["drums"]],
         "初めの選択: 歌が半分以上の拍のマスを覆う区間（拍 4〜8・12〜16・20〜24）は歌・ほかはドラム（1 つだけ）")
    t.eq(o["regions"][0]["drum"], ["kick", "snare"], "ドラムの中身はキック・スネア")
    t.eq(o["autoPend"], False, "届いた寄せた結果で測った（待たない）")
    t.eq(o["usedBeats"], USED_AUTO, "使う打点＝歌の区間は歌の音符・ほかは拍の頭（キック・スネアの量 50%）")
    t.eq(o["fresh"], True, "届いた寄せた結果をそのまま使う（寄せ直さない）")
    t.eq(len(ana_calls(ed, "onsetSnap")), 0, "寄せ直しは頼まない")
    t.eq(ed.js("window._dbgApp.state().counts.notes"), n0, "ノーツには触らない")
    to_onset(ed)
    t.eq(ons(ed)["sel"], [0], "モードに入った時は再生位置の区間を選ぶ")
    undo(ed)
    wait_until(ed, "!window._dbgApp.onsets().has", label="Ctrl+Z で打点が消える")
    t.eq(len(ana(ed)["labels"]), 4, "構成の帯は残る")
    redo(ed)
    wait_until(ed, "window._dbgApp.onsets().has", label="やり直しで戻る")
    t.eq(ons(ed)["usedBeats"], USED_AUTO, "使う打点も戻る")
    to_nle(ed)
    t.no_errors()


def test_onsets_auto_pick(t):
    '''区間の初めの選択（利用者の決定 2026-12-13）は寄せた結果で測る: pick の無い打点（ANP が送り込む形）を開いた時は、寄せ直しが届くまで仮にドラム・
    届いたら区間ごとに 歌 → ドラム → ベース → その他 の順で入れる（履歴には積まない）。待つ間に利用者が選択を変えたら入れない。保存した pick は
    上書きしない。区間を既定に戻すと測り直す（Ctrl+Z で戻る）'''
    ed = _open(t)
    sing = sample_onsets(vocal=[(b, 900, 0.9, 640) for b in range(32)])   # 曲の全部で歌っている
    ana_mock(ed, onsetSnap={"waitFor": "snap", "then": {"pass": True}})
    open_with_onsets(ed, sing)   # pick 無し
    o = ons(ed)
    t.eq((o["autoPend"], o["fresh"], [r["on"] for r in o["regions"]]), (True, False, [["drums"]]), "寄せ直しが届くまでは仮にドラム（区間は 8 小節ごと＝1 つ）")
    u0 = ed.js("window._dbgApp.state().undo")
    ana_go(ed, "snap")
    wait_fresh(ed)
    wait_until(ed, "!window._dbgApp.onsets().autoPend", label="初めの選択を入れる")
    o = ons(ed)
    t.eq([r["on"] for r in o["regions"]], [["vocal"]], "届いたら歌（歌が拍のマスを覆う）")
    t.eq(o["usedBeats"], [float(b) for b in range(32)], "使う打点＝歌の音符")
    t.eq(ed.js("window._dbgApp.state().undo"), u0, "履歴には積まない")
    # 待つ間に利用者が選択を変えたら、届いても入れない
    ana_mock(ed, onsetSnap={"waitFor": "snap2", "then": {"pass": True}})
    open_with_onsets(ed, sing)
    to_onset(ed)
    t.eq((ons(ed)["autoPend"], ons(ed)["sel"]), (True, [0]), "待っている・モードに入って区間を選んだ")
    click_btn(ed, "on", "bass")
    t.eq(ons(ed)["autoPend"], False, "利用者が変えたら待ちは外す")
    ana_go(ed, "snap2")
    wait_fresh(ed)
    t.eq(ons(ed)["regions"][0]["on"], ["drums", "bass"], "届いても上書きしない")
    # 保存した pick は上書きしない（測ると 0〜8 は歌だが PICK4 のままドラム）
    ana_mock(ed)
    open_with_onsets(ed, sing, PICK4)
    t.eq(ons(ed)["autoPend"], False, "pick があれば待たない")
    wait_fresh(ed)
    t.eq([r["on"] for r in ons(ed)["regions"]], [["drums"]] * 4, "保存した選択のまま")
    # 区間を既定に戻すと測り直す
    to_onset(ed)
    s = oscr(ed, 6)
    ed.click(s["x"], line_y(ed, "other"), button="right")
    wait_until(ed, "getComputedStyle(document.getElementById('ctxmenu')).display!=='none'", label="右クリックのメニュー")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent.startsWith('区間を既定')).click()")
    o = ons(ed)
    t.eq((o["regions"][0]["beat"], o["regions"][0]["on"], o["autoPend"]), (0, ["vocal"], False), "既定に戻す＝8 小節ごと・測り直して歌")
    undo(ed)
    t.eq([r["on"] for r in ons(ed)["regions"]], [["drums"]] * 4, "Ctrl+Z で戻る")
    to_nle(ed)
    t.no_errors()


def test_onsets_select_and_knob(t):
    '''区間の選択（クリック・Shift＝範囲・Ctrl＝足す/外す・ダブルクリック＝同じ記号）とつまみ: 量を上げると使う打点は足されるだけ（単調）・
    ドラッグは 1 回の Ctrl+Z で戻る・選んだ区間で値が違えば mixed。K/S/H・オン/オフ。3 連符の打点もそのまま使う。ノーツには触らない'''
    ed = _open_data(t)
    n0 = ed.js("window._dbgApp.state().counts.notes")
    to_onset(ed)
    t.eq(ons(ed)["sel"], [0], "初めは再生位置の区間")
    click_region(ed, 10)
    t.eq(ons(ed)["sel"], [1], "クリック")
    click_region(ed, 25, shift=True)
    t.eq(ons(ed)["sel"], [1, 2, 3], "Shift＝範囲")
    click_region(ed, 18, ctrl=True)
    t.eq(ons(ed)["sel"], [1, 3], "Ctrl＝外す")
    x = oscr(ed, 2)
    ed.click(x["x"], x["reg"]); ed.click(x["x"], x["reg"], count=2); ed.wait(0.15)
    t.eq(ons(ed)["sel"], [0, 2], "区間の行のダブルクリック＝同じ記号（A）の区間を全部")
    # 全部選んでドラムの量を 0 → 1（途中で使う打点が減らない）
    click_region(ed, 2); click_region(ed, 25, shift=True)
    t.eq(ons(ed)["sel"], [0, 1, 2, 3], "全部")
    u0 = ed.js("window._dbgApp.state().undo")
    set_amt(ed, "drums", 0)
    t.eq(ed.js("window._dbgApp.state().undo"), u0 + 1, "ドラッグは履歴に 1 回")
    # 今の値（0）の所を押してから動かしたドラッグも履歴に 1 回（押した所で値が変わらなくても、変わった最初の時に積む・exe の確かめで見つけた漏れ）
    set_amt(ed, "drums", 0.6)
    t.eq(ed.js("window._dbgApp.state().undo"), u0 + 2, "今の値の所から動かしたドラッグも履歴に 1 回")
    undo(ed)
    t.eq(ons(ed)["ctl"]["drums"]["amt"]["lo"], 0, "Ctrl+Z で 0 に戻る（間を飛ばさない）")
    low = ons(ed)["usedBeats"]
    t.ok(set([0.0, 8.0, 16.0, 24.0]) <= set(low) and len(low) < 32, f"量 0＝小節の頭など強い所だけ: {low}")
    prev, ok = set(low), True
    for a in (0.2, 0.4, 0.6, 0.8, 1.0):
        set_amt(ed, "drums", a)
        cur = set(ons(ed)["usedBeats"])
        ok = ok and prev <= cur
        prev = cur
    t.ok(ok, "量を上げると足されるだけ")
    t.eq(sorted(prev), [float(b) for b in range(32)], "量 1＝キック・スネアの全部")
    t.eq(ons(ed)["ctl"]["drums"]["amt"]["lo"], 1, "つまみの値")
    # ハイハット（H）を足す: 1/4 拍と 3 連符（拍 24・25 の 1/3・2/3）
    click_btn(ed, "drum", "drums", "hihat")
    used = ons(ed)["usedBeats"]
    t.ok(0.25 in used and 31.75 in used, "1/4 拍")
    t.ok(any(abs(b - (24 + 1 / 3)) < 1e-9 for b in used) and any(abs(b - (25 + 2 / 3)) < 1e-9 for b in used), "3 連符もそのまま（拍＝q/12）")
    t.eq(len(used), 32 * 4 + 4, "全部")
    # 1 つの区間だけ量を変える → 全部を選ぶと mixed
    click_region(ed, 2)
    set_amt(ed, "drums", 0)
    click_region(ed, 25, shift=True)
    c = ons(ed)["ctl"]["drums"]["amt"]
    t.eq((c["lo"], c["hi"], c["mixed"]), (0, 1, True), "選んだ区間で値が違う（mixed）")
    # 区間 2 でドラムをオフ → 歌をオン（その区間の使う打点は歌だけ・ほかの区間はそのまま）
    click_region(ed, 10)
    before = ons(ed)["perRegion"]
    click_btn(ed, "on", "drums")
    t.eq((ons(ed)["regions"][1]["on"], ons(ed)["perRegion"][1]), ([], 0), "ドラムをオフ＝使う打点無し（自分で取る）")
    click_btn(ed, "on", "vocal")
    t.eq(ons(ed)["regions"][1]["on"], ["vocal"], "区間 2 だけ歌がオン")
    t.eq([b for b in ons(ed)["usedBeats"] if 8 <= b < 16], [12.0, 12.5, 13.0], "歌の打点（拍 12・12.5・13）")
    t.eq([ons(ed)["perRegion"][i] for i in (0, 2, 3)], [before[i] for i in (0, 2, 3)], "ほかの区間は変わらない")
    undo(ed)
    t.eq(ons(ed)["regions"][1]["on"], [], "Ctrl+Z で歌のオンが戻る")
    undo(ed)
    t.eq(ons(ed)["regions"][1]["on"], ["drums"], "もう一度でドラムが戻る")
    t.eq(ed.js("window._dbgApp.state().counts.notes"), n0, "ノーツには触らない")
    t.no_errors()


def _bar(ed, beat):
    """歌のラインの拍 beat の棒の幅（下の端の近くの 1 行で、背景と違う続いた画素の数）と真ん中の色"""
    s = oscr(ed, beat)
    return ed.js("""((bx,by)=>{ const cv=document.getElementById('oncv'), r=cv.getBoundingClientRect(), d=cv.width/r.width, x=Math.round((bx-r.left)*d);
      const p=cv.getContext('2d').getImageData(x-6,Math.round((by-r.top)*d),13,1).data, px=i=>[p[i*4],p[i*4+1],p[i*4+2]], bg=px(0).join();
      let w=0; for(let i=0;i<13;i++) if(px(i).join()!==bg) w++;
      return {w,c:w?px(5).join()===bg?px(6):px(5):null,bg:px(0),d}; })""" + f"({s['x']},{s['lines']['vocal'][1] - 5})")


def test_onsets_weak_vocal(t):
    '''歌の弱い打点（前の音の続きに見えてまとめられた物・歌詞の変わり目のこともある）: 量 0.5 では今までどおり使わず（細く薄い線で見える）、量を上げると高さの
    変わった物から使う打点に入り、1.0 で全部・下げると消える・Ctrl+Z で戻る。使う時はふつうの使う打点と同じ見た目。つまみのツールチップに歌だけ説明が付く'''
    ed = _open(t)
    ana_mock(ed)
    open_with_onsets(ed, weak_onsets(), WEAK_PICK)
    wait_fresh(ed)
    to_onset(ed)
    click_region(ed, 6)
    t.eq(ons(ed)["sel"], [1], "拍 4〜12 の区間（歌だけオン）")
    quiet = {b: m for b, m in WEAK_M.items() if 4 <= b < 12}
    normal, moved = [float(b) for b, m in quiet.items() if m == 0], [float(b) for b, m in quiet.items() if m == 2]
    t.eq(ons(ed)["usedBeats"], normal, "量 0.5: ふつうの物だけ（弱い打点の無い時と同じ）")
    b = btn(ed, "amt", "vocal")
    ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2); ed.wait(0.3)
    t.ok("前の音の続きに見える歌" in ons(ed)["title"], f"歌のつまみのツールチップ: {ons(ed)['title']}")
    b = btn(ed, "amt", "bass")
    ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2); ed.wait(0.3)
    t.ok("ベース の量" in ons(ed)["title"] and "前の音の続き" not in ons(ed)["title"], f"ほかのつまみは今までどおり: {ons(ed)['title']}")
    weak, used = _bar(ed, 5), _bar(ed, 7)   # 拍 4 は区間の境目の線と重なるので 7 で見る
    t.eq((weak["w"], used["w"]), (1, 2), "選んでいない弱い打点は、ふつうの棒（2px）の半分の幅で見える")
    t.ok(sum(weak["c"]) < sum(used["c"]) and sum(weak["c"]) > sum(weak["bg"]) + 60, f"薄いが、背景とは見分けられる {weak} / {used}")
    set_amt(ed, "vocal", 0.6)
    t.eq(ons(ed)["usedBeats"], sorted(normal + moved), "量 0.6: 高さの変わった物（拍の頭）も使う")
    t.eq((_bar(ed, 5)["w"], _bar(ed, 5)["c"]), (2, used["c"]), "使う時は、ふつうの使う打点と同じ見た目")
    t.eq(_bar(ed, 5.5)["w"], 1, "まだ使わない弱い打点は細いまま")
    set_amt(ed, "vocal", 1)
    t.eq(ons(ed)["usedBeats"], [float(b) for b in quiet], "量 1.0: 弱い打点も全部")
    set_amt(ed, "vocal", 0.3)
    t.ok(set(ons(ed)["usedBeats"]) <= set(normal), f"下げると弱い打点は消える {ons(ed)['usedBeats']}")
    undo(ed); undo(ed); undo(ed)
    t.eq(ons(ed)["usedBeats"], normal, "Ctrl+Z で量 0.5 へ")
    t.no_errors()


def test_onsets_weak_by_rise(t):
    '''前に保存した打点（立ち上がりと谷の列が無い）を開くと、弱い打点は今までの順（高さの変わった物から）のまま使える。［打点を解析し直す］で列のある打点が届くと、
    区間と選び方（パートの入/切・量・ドラムの中身・記号）はそのままで、弱い打点は立ち上がりの強い順に出る。Ctrl+Z で前の打点へ戻り、やり直しで新しい打点へ。
    保存して開き直しても列が残り、使う打点は同じ'''
    ed = _open(t)
    pick = json.loads(json.dumps(WEAK_PICK))
    pick["regions"][1].update(key="A", amt={"vocal": 0.6, "drums": 0.3, "bass": 0.5, "other": 0.9}, drum=["snare", "hihat"])
    new = weak_onsets(rise=True)
    onset_mock(ed, new)
    open_with_onsets(ed, weak_onsets(), pick)
    load_song(ed)   # 解析し直すのに音源が要る（開き直すと外れる）
    wait_fresh(ed)
    to_onset(ed)
    click_region(ed, 6)
    normal, weak = [float(b) for b, m in WEAK_M.items() if 4 <= b < 12 and not m], lambda a: [float(b) for b, at in WEAK_AT.items() if at <= a]   # noqa: E731
    old_used = sorted(normal + [float(b) for b, m in WEAK_M.items() if 4 <= b < 12 and m == 2])
    t.eq(ons(ed)["usedBeats"], old_used, "列の無い打点・量 0.6: 高さの変わった物（拍の頭）から＝今までと同じ")
    t.ok("rise" not in project(ed)["onsets"]["parts"]["vocal"], "保存しても列は付かない")
    regs, sel = ons(ed)["regions"], ons(ed)["sel"]
    t.eq(regs, pick["regions"], "開いた区間と選び方")
    s = oscr(ed, 6)
    ed.click(s["x"], line_y(ed, "other"), button="right")
    wait_until(ed, "getComputedStyle(document.getElementById('ctxmenu')).display!=='none'", label="右クリックのメニュー")
    id0 = ons(ed)["id"]
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent==='打点を解析し直す').click()")
    wait_until(ed, f"window._dbgApp.onsets().id!=={id0}&&!window._dbgApp.analysis().running", label="解析し直した打点が届く")
    t.eq((ons(ed)["regions"], ons(ed)["sel"]), (regs, sel), "区間と選び方・選んでいる区間はそのまま")
    new_used = sorted(normal + weak(0.6))
    t.eq(ons(ed)["usedBeats"], new_used, "量 0.6: 確からしい物（立ち上がり 0.9 以上、または 0.7 以上で谷 1dB 以上）だけ")
    undo(ed)
    t.eq((ons(ed)["usedBeats"], ons(ed)["regions"]), (old_used, regs), "Ctrl+Z で前の打点")
    redo(ed)
    t.eq((ons(ed)["usedBeats"], ons(ed)["regions"]), (new_used, regs), "やり直しで新しい打点")
    for a in (0.5, 0.75, 0.85, 1):
        set_amt(ed, "vocal", a)
        t.eq(ons(ed)["usedBeats"], sorted(normal + weak(a)), f"量 {a}: 立ち上がりの強い順に足される")
    set_amt(ed, "vocal", 0.75)
    used, regs = ons(ed)["usedBeats"], ons(ed)["regions"]
    pj = project(ed)
    t.eq({k: v for k, v in pj["onsets"].items() if k != "pick"}, new, "保存した形に立ち上がりと谷の列がある")
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(pj, ensure_ascii=False)}); return 1; }})()")
    wait_fresh(ed, "開き直した後に寄せ直す")
    t.eq((ons(ed)["usedBeats"], ons(ed)["regions"]), (used, regs), "開き直しても同じ")
    t.no_errors()


def _dbl(ed, x, y):
    ed.click(x, y); ed.click(x, y, count=2); ed.wait(0.15)


def test_onsets_line_dblclick(t):
    '''ラインのダブルクリック＝そのパートの入/切（2026-12-13 利用者の要望）: 押した区間が選択に入っていれば選択の区間全部・入っていなければその区間だけを選んでから。
    全部オンなら全部オフ・ほかは全部オン（溝のスイッチと同じ）・履歴は 1 回・ドラムはドラム全体（K/S/H の中身は変えない）。溝のパートの名前のダブルクリックも同じ
    （スイッチの上のダブルクリックは 1 回ずつの押下だけ＝二重に効かない）。区間の行のダブルクリックは同じ記号の区間を全部選ぶ'''
    ed = _open_data(t)
    to_onset(ed)
    on = lambda: [r["on"] for r in ons(ed)["regions"]]
    t.eq(on(), [["drums"]] * 4, "初め（PICK4）")
    click_region(ed, 2); click_region(ed, 18, ctrl=True)
    t.eq(ons(ed)["sel"], [0, 2], "区間 1・3 を選ぶ")
    u0 = ed.js("window._dbgApp.state().undo")
    x = oscr(ed, 2)
    _dbl(ed, x["x"], line_y(ed, "vocal"))
    t.eq((ons(ed)["sel"], on()), ([0, 2], [["vocal", "drums"], ["drums"], ["vocal", "drums"], ["drums"]]),
         "選んだ区間の中の歌のラインをダブルクリック＝選んだ区間全部の歌をオン（選択はそのまま）")
    t.eq(ed.js("window._dbgApp.state().undo"), u0 + 1, "履歴は 1 回")
    t.eq(ons(ed)["regions"][0]["amt"]["vocal"], 0.5, "量は今のまま")
    _dbl(ed, x["x"], line_y(ed, "vocal"))
    t.eq(on(), [["drums"]] * 4, "もう一度＝全部オンなので全部オフ")
    # 選択に入っていない区間（拍 10＝区間 2）のドラムのライン＝その区間だけを選んでドラム全体をオフ（K/S/H の中身は変えない）
    x1 = oscr(ed, 10)
    _dbl(ed, x1["x"], line_y(ed, "drums", 0.3))
    t.eq((ons(ed)["sel"], on()), ([1], [["drums"], [], ["drums"], ["drums"]]), "選択の外の区間＝その区間だけ")
    t.eq(ons(ed)["regions"][1]["drum"], ["kick", "snare"], "ドラムの中身はそのまま")
    t.eq(ons(ed)["perRegion"][1], 0, "使う打点無し")
    undo(ed)
    t.eq(on(), [["drums"]] * 4, "Ctrl+Z で 1 回分戻る")
    # 混ざっている時は全部オン: 区間 1 だけ歌をオン → 区間 1〜2 を選んで歌のラインをダブルクリック
    _dbl(ed, x["x"], line_y(ed, "vocal"))
    click_region(ed, 2); click_region(ed, 10, shift=True)
    _dbl(ed, x1["x"], line_y(ed, "vocal"))
    t.eq([("vocal" in r) for r in on()], [True, True, False, False], "混ざっている時は全部オン")
    # 溝のパートの名前のダブルクリック＝選んだ区間の入/切。スイッチの上のダブルクリックは 2 回の押下だけ（元に戻る・履歴 2 回）
    s = oscr(ed)
    y0 = s["lines"]["bass"][0]
    u1 = ed.js("window._dbgApp.state().undo")
    _dbl(ed, s["left"] + 50, y0 + 10)
    t.eq([("bass" in r) for r in on()], [True, True, False, False], "溝の名前のダブルクリック＝選んだ区間のベースをオン")
    t.eq(ed.js("window._dbgApp.state().undo"), u1 + 1, "履歴は 1 回")
    sw = btn(ed, "on", "bass")
    _dbl(ed, sw["x"] + sw["w"] / 2, sw["y"] + sw["h"] / 2)
    t.eq([("bass" in r) for r in on()], [True, True, False, False], "スイッチのダブルクリック＝2 回の切り替え（二重に効かない）")
    t.eq(ed.js("window._dbgApp.state().undo"), u1 + 3, "スイッチの 2 回分")
    # ツールチップ: ラインの上はパートの入/切・区間の行は同じ記号・使う打点の行は試聴の案内
    ed.move(x1["x"], line_y(ed, "bass")); ed.wait(0.3)
    t.ok("ダブルクリック＝ベース を使う／使わない（選んだ区間）" in ons(ed)["title"], f"ラインのツールチップ: {ons(ed)['title']}")
    ed.move(x1["x"], x1["reg"]); ed.wait(0.3)
    t.ok("ダブルクリック＝同じ記号を全部" in ons(ed)["title"], f"区間の行のツールチップ: {ons(ed)['title']}")
    ed.move(x1["x"], s["used"]); ed.wait(0.3)
    t.ok(ons(ed)["title"].startswith("使う打点（黄）") and "♪ 打点を鳴らす" in ons(ed)["title"], f"使う打点の行のツールチップ: {ons(ed)['title']}")
    t.no_errors()


def test_onsets_click_toggle(t):
    '''打点の試聴の入/切は、溝の「使う打点 n」のすぐ下の文字つきの［♪ 打点を鳴らす］（2026-12-13 利用者「打点を歌と一緒に聞けないか」＝初めの小さな［♪］は
    気づかれなかった・2026-12-20 利用者「打点の黄色のすぐ下ぐらいに」＝黄色の行の入/切に見えるよう、左上のルーラーの溝から移した）。
    データが無くても切り替えられ、状態の帯で短く知らせる。設定は bsnm_onsetClick（キーが無い＝切）'''
    ed = _open(t)
    to_onset(ed)
    s = oscr(ed)
    b = btn(ed, "click", None)
    t.ok(b["x"] >= s["left"] and b["x"] + b["w"] <= s["left"] + s["gut"], f"溝の中にある: {b}")
    t.ok(0 <= b["y"] - s["usedRow"][1] <= 2 and b["y"] + b["h"] <= s["bottom"] <= s["top"] + s["h"], f"使う打点の行のすぐ下にある: {b} {s['usedRow']} {s['bottom']}")
    t.ok(b["w"] >= 100, f"文字が入る幅: {b['w']}")
    # 元の場所（ルーラーの溝）は空き: ツールチップは無く、押しても切り替わらない
    ed.move(s["left"] + 60, s["ruler"]); ed.wait(0.3)
    t.eq(ons(ed)["title"], "", "ルーラーの溝のツールチップは無い")
    ed.click(s["left"] + 60, s["ruler"]); ed.wait(0.2)
    t.eq(ons(ed)["clickOn"], False, "ルーラーの溝を押しても入らない")
    ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2); ed.wait(0.3)
    t.ok(ons(ed)["title"].startswith("打点を鳴らす（切）: 打点モードで再生すると、曲と一緒に使う打点"), f"ツールチップ: {ons(ed)['title']}")
    ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    wait_until(ed, "window._dbgApp.onsets().clickOn===true", label="入")
    t.eq((ed.js("localStorage.getItem('bsnm_onsetClick')"), ed.js("document.getElementById('stat').textContent")),
         ("1", "打点を鳴らす: 入（打点モードで再生すると、曲と一緒に使う打点の位置でクリックが鳴ります）"), "設定と状態の帯")
    ed.move(b["x"] + b["w"] / 2 + 1, b["y"] + b["h"] / 2); ed.wait(0.3)
    t.ok(ons(ed)["title"].startswith("打点を鳴らす（入）"), f"ツールチップ（入）: {ons(ed)['title']}")
    ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    wait_until(ed, "window._dbgApp.onsets().clickOn===false", label="切")
    t.eq((ed.js("localStorage.getItem('bsnm_onsetClick')"), ed.js("document.getElementById('stat').textContent")), ("0", "打点を鳴らす: 切"), "切")
    t.ok("打点を鳴らす" not in _toast(ed), f"浮く知らせは出さない（状態の帯だけ）: {_toast(ed)}")
    t.no_errors()


def test_onsets_click_low_window(t):
    '''低い窓（下の列を縮めた時も同じ）でも［♪ 打点を鳴らす］は切れずに押せる: ボタンの段が入る間は使う打点の行のすぐ下（先にラインを LINE_MIN まで縮める）・
    入らなければ同じ行の右端に ♪ とスイッチだけ・使う打点の行も欄の下に隠れる低さではルーラーの溝。構成の帯が無い時（データも無い）とある時の両方'''
    ed = _open(t)
    to_onset(ed)

    def look(h):
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=h, deviceScaleFactor=1, mobile=False)
        ed.js("window.dispatchEvent(new Event('resize'));true")
        ed.wait(0.4)
        s = oscr(ed)
        b = btn(ed, "click", None)
        y0, y1 = s["usedRow"]
        where = ("under" if 0 <= b["y"] - y1 <= 2 else "row" if b["y"] >= y0 and b["y"] + b["h"] <= y1 else
                 "ruler" if b["y"] >= s["top"] and b["y"] + b["h"] <= s["top"] + 22 else "?")
        name = f"窓の高さ {h}（構成の帯 {'あり' if s['struct'] else 'なし'}・欄の高さ {s['h']}・{where}）"
        t.ok(b["y"] >= s["top"] and b["y"] + b["h"] <= s["top"] + s["h"] and b["x"] >= s["left"] and b["x"] + b["w"] <= s["left"] + s["gut"], f"{name}: 溝の中で切れていない: {b}")
        over = [o for o in s["btns"] if o is not b and o["kind"] != "click" and o["x"] < b["x"] + b["w"] and b["x"] < o["x"] + o["w"] and o["y"] < b["y"] + b["h"] and b["y"] < o["y"] + o["h"]]
        t.eq(over, [], f"{name}: ほかの部品と重ならない")
        for want in (True, False):   # 押せる（入 → 切）
            ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
            wait_until(ed, f"window._dbgApp.onsets().clickOn==={json.dumps(want)}", label=f"{name}: {'入' if want else '切'}")
        return where, s["lineH"]

    try:
        a = {h: look(h) for h in (980, 910, 890, 768, 720)}   # 720＝窓の最小の高さ（app.py の MIN_SIZE）
        t.eq([a[h][0] for h in a], ["under", "under", "row", "ruler", "ruler"], f"構成の帯なし: {a}")
        t.ok(a[980][1] == 34 and a[910][1] < 34, f"段を入れるため、先にラインを縮める: {a}")
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
        ed.js("window.dispatchEvent(new Event('resize'));true")
        onset_on(ed)
        onset_mock(ed)
        start_from_menu(ed)
        wait_until(ed, "(o=>o&&o.has&&o.fresh)(window._dbgApp.onsets())&&window._dbgApp.onsetScreen(0).struct!=null", label="構成の帯と打点")
        b = {h: look(h) for h in (980, 940, 910, 768, 720)}
        t.eq([b[h][0] for h in b], ["under", "under", "row", "ruler", "ruler"], f"構成の帯あり: {b}")
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
        ed.js("window.dispatchEvent(new Event('resize'));true")
    # ボタンの段の右も使う打点の行の続き（ツールチップ）。その下の空きには出さない
    ed.wait(0.4)
    s = oscr(ed, 10)
    ed.move(s["x"], s["bottom"] - 4); ed.wait(0.3)
    t.ok(ons(ed)["title"].startswith("使う打点（黄）"), f"ボタンの段の右: {ons(ed)['title']}")
    t.no_errors()


# 打点の棒（使う打点の行・NLE のルーラーの印）の幅を、キャンバスの 1 行の画素で数える（黄色の続き＝棒 1 本）。読む回数は少なく（Edge が CPU 描画に切り替える）
_RUNS = """((id,yc,gut)=>{ const c=document.getElementById(id), g=c.getContext('2d'), r=c.getBoundingClientRect(), d=c.width/r.width;
  const y=Math.round((yc-r.top)*d), x0=Math.ceil(gut*d)+2, px=g.getImageData(0,y,c.width,1).data, out=[]; let run=0;
  for(let x=x0;x<c.width;x++){ const i=x*4, on=px[i]-px[i+2]>40&&px[i]>=px[i+1]&&px[i+1]>px[i+2]; if(on) run++; else if(run){ out.push(run); run=0; } }
  return {d:d, runs:out}; })"""


def _pan_sub(ed, x, y, dx):
    """中ドラッグで表示を dx（CSS の px・1 画素未満でよい）だけ動かす"""
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="middle", buttons=4, clickCount=1)
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=x + dx, y=y, button="middle", buttons=4)
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=x + dx, y=y, button="middle", buttons=0, clickCount=1)
    ed.wait(0.2)


def test_onsets_bars_pixel_aligned(t):
    '''打点の棒はキャンバスの画素の目盛りで描く（2026-12-13 利用者「スクロールすると棒の横幅が変わってうねうねして見える」）: 表示の倍率 1・1.25・1.5 で、
    1 画素未満ずつスクロールしても、使う打点の行の棒と NLE のルーラーの打点の印の幅（塗った画素の数）はどれも同じ（Math.round(2×倍率)）。
    前は CSS の px で丸めて幅 2px を描いていた＝125%・150% で棒ごとに 2 画素と 3 画素が混ざった'''
    ed = _open_data(t)
    seen = {}
    try:
        for dpr in (1, 1.25, 1.5):
            ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=dpr, mobile=False)
            ed.wait(0.4)
            ed.js("window.dispatchEvent(new Event('resize'));true")   # NLE のキャンバスを新しい倍率で作り直す（打点の画面は描く時に倍率の違いを見る）
            want = int(2 * dpr + 0.5)   # JS の Math.round と同じ（2.5→3）
            to_onset(ed)
            wait_until(ed, f"window._dbgApp.onsetScreen(0).dpr==={dpr}", label=f"打点の画面の倍率 {dpr}")
            s = oscr(ed, 20)
            for k in range(3):
                _pan_sub(ed, s["x"], s["used"], -0.37)
                r = ed.js(_RUNS + f"('oncv',{s['used']},{s['gut']})")
                seen[(dpr, "used", k)] = sorted(set(r["runs"]))
                t.ok(r["d"] == dpr and len(r["runs"]) >= 10 and set(r["runs"]) == {want}, f"倍率 {dpr}・{k + 1} 回目: 使う打点の行の棒の幅 {sorted(set(r['runs']))}（{len(r['runs'])} 本）")
            to_nle(ed)
            g = ed.js("window._dbgApp.nleScreen(20)")
            for k in range(3):
                _pan_sub(ed, g["x"], g["lanes"] + 30, -0.37)
                r = ed.js(_RUNS + f"('ndcv',{g['lanes'] - 2.5},{g['gut']})")
                seen[(dpr, "nle", k)] = sorted(set(r["runs"]))
                t.ok(r["d"] == dpr and len(r["runs"]) >= 10 and set(r["runs"]) == {want}, f"倍率 {dpr}・{k + 1} 回目: NLE のルーラーの印の幅 {sorted(set(r['runs']))}（{len(r['runs'])} 本）")
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
        ed.js("window.dispatchEvent(new Event('resize'));true")
    t.no_errors()


def _window(ed, w=1600, h=980, dpr=1):
    ed.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=False)
    ed.js("window.dispatchEvent(new Event('resize'));true")
    ed.wait(0.4)


def _heights(s):
    return {k: round(v[1] - v[0], 2) for k, v in s["lines"].items()}


def test_onsets_row_heights(t):
    '''行の高さ（2026-12-20 利用者「小さすぎて見にくい」「単純な間延びにならなくて見やすく」）: 欄の高さが 232px までは今までの小さい形（4 本とも 28〜34px）。それより高いと、
    ルーラー・区間・ライン・使う打点の行・文字と溝の部品が大きい形（460px）まで連続して大きくなり、さらに余れば歌のラインだけが 240px まで伸びる＝下に空きを作らない
    （550px より高い時だけ空く）。既定の窓（1600×980）は小さい形のまま'''
    ed = _open_data(t)
    to_onset(ed)
    s = oscr(ed)
    t.eq((s["k"], s["u"], s["bar"], _heights(s), s["boxes"]), (0, 1, 2, dict.fromkeys(("vocal", "drums", "bass", "other"), 34), None), "既定の窓は小さい形（棒のまま）")
    try:
        _window(ed, h=1500)
        out = {}
        for h in (120, 200, 232, 260, 320, 400, 460, 490, 550, 640):
            pane_h(ed, h)
            s = oscr(ed)
            out[h] = {"k": s["k"], "u": s["u"], "bar": s["bar"], "bottom": s["bottom"] - s["top"], "boxes": s["boxes"] is not None, **_heights(s)}
        for h in (120, 200, 232):
            t.ok(out[h]["k"] == 0 and len({out[h][k] for k in ("vocal", "drums", "bass", "other")}) == 1 and 28 <= out[h]["vocal"] <= 34, f"低い欄 {h}px は今までの形: {out[h]}")
        big = out[460]
        t.eq((big["k"], big["u"], big["bar"], big["vocal"], big["drums"], big["bass"], big["other"]), (1, 1.25, 3, 150, 72, 48, 48), "大きい形")
        t.eq((out[490]["vocal"], out[490]["drums"], out[550]["vocal"], out[640]["vocal"]), (180, 72, 240, 240), "さらに高ければ歌のラインだけ・240px まで")
        hs = (232, 260, 320, 400, 460, 490, 550)
        for p, q in zip(hs, hs[1:]):
            t.ok(all(out[q][k] >= out[p][k] for k in ("k", "u", "bar", "vocal", "drums", "bass", "other")), f"高いほど大きい: {p} {out[p]} → {q} {out[q]}")
        t.ok(all(0 <= h - out[h]["bottom"] <= 21 for h in hs), f"下に空きを作らない（構成の帯の分 14〜20px だけ）: {[(h, out[h]['bottom']) for h in hs]}")
        t.eq([h for h in hs if out[h]["boxes"]], [320, 400, 460, 490, 550], "歌のラインが 64px 以上なら音の高さの箱")
    finally:
        pane_h(ed, None)
        _window(ed)
    t.no_errors()


def test_onsets_tall_stays(t):
    '''高い欄の行の高さは、欄の大きさだけで決まる: 区間の選択・パートの入切・量・スクロール・再生・構成の帯が出ても、ラインの高さは変わらない'''
    ed = _open_data(t)
    to_onset(ed)
    try:
        _window(ed, h=1500)
        pane_h(ed, 490)
        h0 = _heights(oscr(ed))
        y0 = oscr(ed)["lines"]

        def same(label):
            t.eq(oscr(ed)["lines"], y0, label)
        click_region(ed, 10); same("区間を選ぶ")
        click_region(ed, 25, shift=True); same("区間を 2 つ以上選ぶ")
        ed.key("Escape"); ed.wait(0.1)
        t.eq(ons(ed)["sel"], [], "選択解除"); same("何も選んでいない")
        click_region(ed, 10)
        for line in ("vocal", "drums", "bass"):
            click_btn(ed, "on", line); same(f"{line} の入/切")
        set_amt(ed, "vocal", 0.9); same("量")
        s = oscr(ed, 20)
        _pan_sub(ed, s["x"], s["used"], -57.3); same("スクロール")
        load_song(ed); same("曲を読み直した")
        hover_3d(ed); ed.key(" ")
        wait_until(ed, "window._dbgApp.state().playing===true", label="再生")
        ed.wait(0.4); same("再生中")
        hover_3d(ed); ed.key(" ")
        wait_until(ed, "window._dbgApp.state().playing===false", label="止める")
        onset_on(ed)
        onset_mock(ed)
        start_from_menu(ed)
        wait_until(ed, "window._dbgApp.onsetScreen(0).struct!=null", label="構成の帯")
        pane_h(ed, 490)   # 構成の帯（解析の結果）は欄の中の行と、欄の下の曲の解析の帯の両方に出る＝欄そのものの高さを元へ
        t.eq(_heights(oscr(ed)), h0, "構成の帯があっても、ラインの高さは同じ（帯の分は空けてある）")
    finally:
        pane_h(ed, None)
        _window(ed)
    t.no_errors()


def test_onsets_tall_parts(t):
    '''高い欄の溝の部品: 当たりは描いた大きさ（端でも効く）・ドラムの K/S/H は名前の下の段・部品どうしと隣のラインに重ならない・溝（128px）の中。
    ルーラー・区間の行・ラインの当たりも描いた高さ'''
    ed = _open_data(t)
    to_onset(ed)
    try:
        _window(ed, h=1500)
        for h in (300, 380, 490):
            pane_h(ed, h)
            s = oscr(ed)
            bs = s["btns"]
            for b in bs:
                t.ok(s["left"] <= b["x"] and b["x"] + b["w"] <= s["left"] + s["gut"] + 0.1, f"{h}: 溝の中 {b}")
                if b["line"]:
                    y0, y1 = s["lines"][b["line"]]
                    t.ok(y0 <= b["y"] + 0.1 and b["y"] + b["h"] <= y1 + 1, f"{h}: ラインの中 {b} {y0}〜{y1}")
            over = [(a, b) for i, a in enumerate(bs) for b in bs[i + 1:]
                    if a["x"] < b["x"] + b["w"] - 0.6 and b["x"] < a["x"] + a["w"] - 0.6 and a["y"] < b["y"] + b["h"] - 0.6 and b["y"] < a["y"] + a["h"] - 0.6]
            t.eq(over, [], f"{h}: 部品どうしが重ならない")
        on, kick, amt = btn(ed, "on", "drums"), btn(ed, "drum", "drums", "kick"), btn(ed, "amt", "drums")
        t.ok(on["y"] + on["h"] < kick["y"] and kick["y"] + kick["h"] <= amt["y"] + 1, f"K/S/H はスイッチ（名前）の下・つまみの上の段: {on} {kick} {amt}")
        t.ok(abs(on["w"] / 22 - 1.25) < 0.01 and abs(kick["w"] / 14 - 1.25) < 0.01, f"1.25 倍: {on['w']} {kick['w']}")
        click_region(ed, 10)
        for kind, line, k, get in (("on", "vocal", None, lambda: "vocal" in ons(ed)["regions"][1]["on"]), ("drum", "drums", "hihat", lambda: "hihat" in ons(ed)["regions"][1]["drum"])):
            b = btn(ed, kind, line, k)
            for fx, fy in ((1.5, 1.5), (b["w"] - 1.5, b["h"] - 1.5)):   # 左上の角の近くと、右下の角の近く
                v = get()
                ed.click(b["x"] + fx, b["y"] + fy); ed.wait(0.15)
                t.eq(get(), not v, f"{kind} {k or line}: 端（{fx}, {fy}）でも切り替わる")
        set_amt(ed, "drums", 1)
        t.eq(ons(ed)["regions"][1]["amt"]["drums"], 1, "つまみを右端まで")
        b = btn(ed, "solo", "other")
        ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] - 1.5); ed.wait(0.3)
        t.ok("その他の音だけを聞く" in ons(ed)["title"], f"🎧 の下の端: {ons(ed)['title'][:40]}")
        # 行の境目: ルーラーの下の端＝再生位置・区間の行の上下の端＝区間・歌のラインの上下の端＝歌の入/切
        s = oscr(ed, 20)
        ed.click(s["x"], s["top"] + 26); ed.wait(0.4)
        t.ok(abs(ed.js("window._dbgApp.state().cur") - 20) < 0.3, "ルーラー（28px）の下の端で再生位置が動く")
        s = oscr(ed, 2)
        for y in (s["reg"] - 12, s["reg"] + 12):
            click_region(ed, 18)
            ed.click(oscr(ed, 2)["x"], y); ed.wait(0.15)
            t.eq(ons(ed)["sel"], [0], "区間の行（28px）の端でも選べる")
        for y in (s["lines"]["vocal"][0] + 2, s["lines"]["vocal"][1] - 2):
            v = "vocal" in ons(ed)["regions"][0]["on"]
            _dbl(ed, oscr(ed, 2)["x"], y)
            t.eq("vocal" in ons(ed)["regions"][0]["on"], not v, "歌のラインの端のダブルクリックで入/切")
            ed.wait(0.5)
    finally:
        pane_h(ed, None)
        _window(ed)
    t.no_errors()


def _px(ed, x, y, w=1, h=1):
    """打点のキャンバスのページ座標 (x, y) から w×h 画素の RGB の並び"""
    return ed.js("""((x,y,w,h)=>{ const c=document.getElementById('oncv'), r=c.getBoundingClientRect(), d=c.width/r.width;
      const p=c.getContext('2d').getImageData(Math.round((x-r.left)*d),Math.round((y-r.top)*d),w,h).data, o=[]; for(let i=0;i<p.length;i+=4) o.push([p[i],p[i+1],p[i+2]]); return o; })"""
                 + f"({x},{y},{w},{h})")


def test_onsets_vocal_boxes(t):
    '''高い欄の歌のライン: 縦＝音の高さ・横＝長さの箱。次の音符（弱い打点も）の始まりで切る・1 つの拍に 1 つ・太さ＝強さ・高さの分からない物は縦の真ん中・
    曲全体で決めた範囲（スクロールで動かない）。選んだ打点＝明るい箱と白い印・まだ使っていない候補＝空の枠（ふつうの打点も弱い打点も同じ・狭い箱でも）・量を上げて選んだ
    弱い打点＝ふつうの選んだ物と同じ'''
    ed = _open(t)
    ana_mock(ed)
    open_with_onsets(ed, weak_onsets(), WEAK_PICK)
    wait_fresh(ed)
    to_onset(ed)
    try:
        _window(ed, h=1500)
        pane_h(ed, 490)
        click_region(ed, 6)
        s = oscr(ed, 0)
        ppb = oscr(ed, 1)["x"] - s["x"]
        bx = {b["b"]: b for b in s["boxes"]}
        t.eq({b: v["m"] for b, v in bx.items()}, {float(b): m for b, m in WEAK_M.items()}, "歌の音符ごとに 1 つ・弱い打点の印")
        ends = {4: 4.5, 4.5: 4.9, 7: 7.5, 9.5: 9.9, 10: 10.4, 17: 17.4}   # 拍 4・7 の音符の長さは、まとめた物の分まで延びている＝次の始まりで切る
        t.ok(all(abs(bx[b]["end"] - e) < 0.03 for b, e in ends.items()), f"箱の終わり: {[(b, bx[b]['end']) for b in ends]}")
        t.ok(all(abs(bx[b]["w"] - min((e - b) * ppb, 1e9)) < 2.1 for b, e in ends.items()), f"箱の幅＝長さ（1 拍 {ppb:.1f}px）: {[(b, bx[b]['w']) for b in ends]}")
        y0, y1 = s["lines"]["vocal"]
        t.ok(bx[9]["y"] < bx[7]["y"] < bx[4]["y"] < bx[5]["y"], f"高い音ほど上（72・70・64・61）: {[(b, bx[b]['y']) for b in (9, 7, 4, 5)]}")
        t.ok(all(y0 + 8 < b["y"] - b["h"] / 2 and b["y"] + b["h"] / 2 < y1 - 8 for b in bx.values()), "ラインの中に収まる")
        t.ok(abs(bx[7.5]["y"] - (y0 + y1) / 2) < 1.5, f"高さの分からない物は縦の真ん中: {bx[7.5]['y']}")
        t.ok(bx[4]["h"] > bx[10]["h"] > bx[7]["h"], f"太さ＝強さ（1.0・0.9・0.8）: {[bx[b]['h'] for b in (4, 10, 7)]}")
        t.eq([b for b, v in bx.items() if v["sel"]], [4, 7, 10], "量 0.5＝ふつうの物だけ選ぶ")

        def look(b):
            """箱の印（始まり）・中身・上の辺（幅の分）の色"""
            o = next(o for o in oscr(ed)["boxes"] if o["b"] == b)
            edge = _px(ed, o["x"] + 4, o["y"] - max(6, o["h"]) / 2, int(o["w"]) - 8)
            return {"mark": sum(_px(ed, o["x"], o["y"])[0]), "fill": sum(_px(ed, o["x"] + o["w"] * 0.6, o["y"])[0]), "edge": [sum(c) for c in edge], "o": o}
        sel, weak, off = look(4), look(5), look(16)
        bg = sum(_px(ed, sel["o"]["x"] + sel["o"]["w"] * 0.6, y0 + 4)[0])
        t.ok(sel["mark"] > 700 and sel["fill"] > 400, f"選んだ物: 白い印と明るい箱 {sel['mark']} {sel['fill']}")
        t.ok(abs(weak["fill"] - bg) < 20 and min(weak["edge"]) > bg + 150, f"選んでいない弱い打点: 中は空・辺は切れ目の無い枠 {weak['fill']} {min(weak['edge'])}〜{max(weak['edge'])}（背景 {bg}）")
        obg = sum(_px(ed, off["o"]["x"] + off["o"]["w"] * 0.6, y0 + 4)[0])
        t.ok(abs(off["fill"] - obg) < 20 and min(off["edge"]) > obg + 60, f"選んでいないふつうの打点も同じ空の枠 {off['fill']} {min(off['edge'])}（背景 {obg}）")
        # 縮小して箱が 8px より狭くなっても枠のまま（前は狭いと薄い塗りになり、同じ物が 2 通りに見えた）
        pv = ed.js("document.getElementById('pvpane').style.width")
        ed.js("document.getElementById('pvpane').style.width='900px'; dispatchEvent(new Event('resize')); true")   # NLE の側を狭くして 1 拍の幅を詰める
        ed.wait(0.4)
        o5 = next(o for o in oscr(ed)["boxes"] if o["b"] == 4.5)
        t.ok(4 < o5["w"] < 8, f"狭い箱: {o5['w']}px")
        row = [sum(c) for c in _px(ed, o5["x"], o5["y"], int(round(o5["w"])))]
        t.ok(row[len(row) // 2] < bg + 40 and max(row[0], row[1]) > bg + 100 and max(row[-1], row[-2]) > bg + 100, f"狭くても中は空・左右に辺 {row}（背景 {bg}）")
        ed.js(f"document.getElementById('pvpane').style.width={json.dumps(pv)}; dispatchEvent(new Event('resize')); true"); ed.wait(0.4)
        set_amt(ed, "vocal", 1)
        w2 = look(5)
        t.eq((w2["o"]["sel"], w2["mark"], w2["fill"]), (True, sel["mark"], sel["fill"]), "量を上げて選んだ弱い打点は、ふつうの選んだ物と同じ見た目")
        geo = lambda: {b["b"]: (round(b["y"], 3), round(b["h"], 3), round(b["w"], 3)) for b in oscr(ed)["boxes"]}
        g0 = geo()
        for _ in range(3):
            s = oscr(ed, 12)
            _pan_sub(ed, s["x"], s["used"], -33.37)
            g1 = geo()
            t.ok(len(g1) >= 5 and all(g0[b] == v for b, v in g1.items()), "スクロールしても箱の高さ・太さ・幅は変わらない")
    finally:
        pane_h(ed, None)
        _window(ed)
    t.no_errors()


def test_onsets_split_join_keys(t):
    '''区間を分ける（C＝マウスの拍・右クリック「ここで区間を分ける」）・つなぐ（選んだ隣り合う区間・Ctrl+G）・既定に戻す・Esc＝選択解除・Tab＝INFO。
    どれも Ctrl+Z で戻る'''
    ed = _open_data(t, {"v": 1, "regions": [{"beat": 0, "key": "", "on": ["drums"], "amt": {"drums": 0.5}, "drum": ["kick", "snare"]},
                                            {"beat": 16, "key": "", "on": ["drums"], "amt": {"drums": 0.5}, "drum": ["kick", "snare"]}]})
    to_onset(ed)
    s = oscr(ed, 6)
    ed.move(s["x"], line_y(ed, "bass")); ed.wait(0.1)
    ed.key("c")
    t.eq([r["beat"] for r in ons(ed)["regions"]], [0, 6, 16], "C＝マウスの拍で分ける")
    undo(ed)
    t.eq([r["beat"] for r in ons(ed)["regions"]], [0, 16], "Ctrl+Z")
    redo(ed)
    t.eq([r["beat"] for r in ons(ed)["regions"]], [0, 6, 16], "やり直し")
    click_region(ed, 2); click_region(ed, 10, shift=True)
    ed.key("g", ctrl=True)
    t.eq(([r["beat"] for r in ons(ed)["regions"]], ons(ed)["sel"]), ([0, 16], [0]), "Ctrl+G＝選んだ区間をつなぐ")
    click_region(ed, 2)
    ed.key("g", ctrl=True)
    t.eq(take_errors(ed, "つなぐ区間を"), 1, "1 つだけではつながない（知らせ）")
    s = oscr(ed, 20)
    ed.click(s["x"], line_y(ed, "other"), button="right")
    wait_until(ed, "getComputedStyle(document.getElementById('ctxmenu')).display!=='none'", label="右クリックのメニュー")
    items = ed.js("[...document.querySelectorAll('#ctxmenu > button')].map(b=>b.textContent)")
    t.eq(items, ["ここで区間を分ける（拍 20）", "選んだ区間をつなぐ", "同じ記号の区間を全部選ぶ", "この区間の選び方を、同じ記号の区間へ写す",
                 "区間を既定に戻す（構成の細かい区切り・無ければ 8 小節ごと）", "打点を解析し直す", "打点のデータを消す"], "メニュー")
    t.eq(ons(ed)["sel"], [1], "右クリックした区間を選ぶ")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')][0].click()")
    t.eq([r["beat"] for r in ons(ed)["regions"]], [0, 16, 20], "メニューで分ける")
    ed.key("Escape")
    t.eq(ons(ed)["sel"], [], "Esc＝選択解除")
    ed.click(s["x"], line_y(ed, "other"), button="right")
    wait_until(ed, "getComputedStyle(document.getElementById('ctxmenu')).display!=='none'", label="右クリックのメニュー")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent.startsWith('区間を既定')).click()")
    t.eq([r["beat"] for r in ons(ed)["regions"]][:2], [0, 32], "既定＝構成が無いので 8 小節ごと")
    undo(ed)
    t.eq([r["beat"] for r in ons(ed)["regions"]], [0, 16, 20], "Ctrl+Z")
    ed.move(s["x"], line_y(ed, "other")); ed.key("Tab")
    wait_until(ed, "window._dbgApp.view()==='info'", label="Tab＝INFO")
    to_view(ed, "nle")
    t.no_errors()


def test_onsets_save_reopen_dirty(t):
    '''保存の形: プロジェクトの onsets＝打点の形そのまま＋pick（区間と選択）。寄せた結果は入れない。量を変えると未保存・Ctrl+Z で戻る。
    開き直すと区間と選び方が戻り、目盛りから寄せ直す（onsetSnap）。形の違う打点は読まずに知らせる。新規では消え、キーも書かない'''
    ed = _open_data(t)
    pj = project(ed)
    o = pj["onsets"]
    sample = sample_onsets()
    t.eq({k: o[k] for k in o if k != "pick"}, sample, "打点の形そのまま")
    t.eq(o["pick"], PICK4, "区間と選び方")
    t.ok("snap" not in o, "寄せた結果は入れない")
    t.ok("onsets" in ed.js("window._dbgApp.pjKeys().known"), "知っている最上位の項目")
    t.eq(json.loads(ed.js("window._dbgApp.sigPair().now"))["ons"], json.dumps({"o": {"a": "ab" * 32, "c": 1, "d": 16, "n": {k: len(sample["parts"][k]["t"]) for k in ("kick", "snare", "hihat", "other", "bass", "vocal")}},
                                                                               "p": PICK4}, ensure_ascii=False, separators=(",", ":")), "未保存の判定は小さな印＋区間と選び方")
    to_onset(ed)
    sig = lambda: ed.js("window._dbgApp.sigPair().now")   # noqa: E731  未保存の判定に使う中身（保存した時の物と比べる）
    s0 = sig()
    click_region(ed, 10)
    t.eq(sig(), s0, "区間を選ぶだけでは変わらない")
    set_amt(ed, "drums", 1)
    t.ok(sig() != s0, "量を変えると変わる（未保存）")
    wait_until(ed, "window._dbgApp.dirty().lamp", label="未保存のランプ")
    undo(ed)
    t.eq(sig(), s0, "Ctrl+Z で元の中身")
    click_region(ed, 2)
    # 開き直す（区間を変えてから保存した物）
    set_amt(ed, "drums", 0.2)
    pj2 = project(ed)
    n_snap = len(ana_calls(ed, "onsetSnap"))
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(pj2, ensure_ascii=False)}); return 1; }})()")
    wait_fresh(ed, "開き直した後に寄せ直す")
    t.eq(len(ana_calls(ed, "onsetSnap")), n_snap + 1, "寄せ直しを頼む")
    t.eq(ana_calls(ed, "onsetSnap")[-1]["body"]["grid"], {"bpm": 120, "leadMs": 0, "tp": [], "mb": 0, "ms": None}, "今の目盛り")
    t.eq(ons(ed)["regions"], pj2["onsets"]["pick"]["regions"], "区間と選び方が戻る")
    t.ok(abs(ons(ed)["regions"][0]["amt"]["drums"] - 0.2) < 0.02, "量")
    # 形の違う打点（版が違う）は読まない
    bad = dict(pj2); bad["onsets"] = {**pj2["onsets"], "ver": 2}
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(bad, ensure_ascii=False)}); return 1; }})()")
    t.eq(take_errors(ed, "打点のデータの形が違う"), 1, "読まずに知らせる")
    t.eq(ons(ed)["has"], False, "データ無し")
    t.ok("onsets" not in project(ed), "保存にキーを書かない")
    # 新規
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject({json.dumps(pj2, ensure_ascii=False)}); return 1; }})()")
    wait_until(ed, "window._dbgApp.onsets().has", label="開き直す")
    ed.js("(async()=>{ await window._dbg.rt.applyProject(null); return 1; })()")
    t.eq((ons(ed)["has"], ons(ed)["regions"], ons(ed)["stored"]), (False, [], 0), "新規で消える")
    t.no_errors()


def test_onsets_no_separator(t):
    '''曲をパートに分ける部品が無い（no-separator）: 曲の解析の続きなら構成の結果はそのままで、部品を入れる画面（頭に「まだ使えません」の文・Enter では
    閉じない・Esc で閉じる）。打点モードの［打点を解析］からも同じ画面。曲の解析の続きで 2 回目は短い知らせだけ'''
    ed = _open(t)
    onset_on(ed)
    sep_mock(ed, status=sep_status())   # 部品の状態は偽物（入っていない）
    ana_mock(ed, tempo=TEMPO_SAME, req_onsets={"ok": False, "error": "no-separator"})
    click_sel(ed, "#anaStartBtn")
    wait_until(ed, f"!!document.querySelector('{SEP}')", label="部品が無い時の案内")
    wait_phase(ed, "choose")
    t.ok(ed.js(f"document.querySelector('{SEP} .siLead').textContent").startswith("打点を拾うには"), "頭に「まだ使えません」の文")
    t.ok(ed.js(f"!!document.querySelector('{SEP} #siInstall')"), "［インストール］がある")
    t.eq((len(ana(ed)["labels"]), ons(ed)["has"]), (4, False), "構成の帯はそのまま・打点は無い")
    ed.key("Enter"); ed.wait(0.2)
    t.ok(ed.js(f"!!document.querySelector('{SEP}')"), "Enter では閉じない")
    ed.key("Escape")
    wait_until(ed, f"!document.querySelector('{SEP}')", label="Esc で閉じる")
    # 打点モードの［打点を解析］（部品の状態は「入っている」でも、サーバーが no-separator と答えた時＝読んだ後に消した等）
    sep_mock(ed, status=sep_status(installed=True, pack=sep_pack_info("cpu")))
    to_onset(ed)
    wait_until(ed, "window._dbgApp.onsets().startBtn", label="［打点を解析］")
    click_sel(ed, "#onsetStartBtn")
    wait_until(ed, f"!!document.querySelector('{SEP}')", label="ボタンからも案内")
    t.eq(len(ana_calls(ed, "upload")), 2, "音源を送ってから頼む")
    click_sel(ed, f"{SEP} #siClose")
    wait_until(ed, f"!document.querySelector('{SEP}')", label="［閉じる］で閉じる")
    # 曲の解析の続きの 2 回目は短い知らせ
    to_nle(ed)
    ana_mock(ed, tempo=TEMPO_SAME, req_onsets={"ok": False, "error": "no-separator"})
    click_sel(ed, "#anaMenuBtn")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent==='解析し直す').click()")
    wait_until(ed, "(a=>!a.running&&a.labels.length===4)(window._dbgApp.analysis())&&document.getElementById('errToast').textContent.includes('打点の解析は使えません')",
               label="2 回目は短い知らせ")
    t.ok(ed.js(f"!document.querySelector('{SEP}')"), "案内は出さない")
    take_errors(ed, "打点の解析は使えません")
    t.no_errors()


def test_onsets_resnap_when_grid_changes(t):
    '''目盛り（BPM）が変わったら打点を寄せ直す（BPM を変えた後、落ち着いてから onsetSnap を 1 回）。寄せ直している間の使う打点は空。
    戻すと前と同じ使う打点'''
    ed = _open_data(t)
    to_onset(ed)
    b0 = ons(ed)["usedBeats"]
    n = len(ana_calls(ed, "onsetSnap"))
    click_sel(ed, "#bpmField .bfA[data-k=up]")
    wait_until(ed, "window._dbgApp.state().BPM===121", label="BPM 121")
    t.eq((ons(ed)["fresh"], ons(ed)["usedBeats"]), (False, []), "寄せ直すまで使う打点は空")
    wait_fresh(ed, "BPM 121 で寄せ直す")
    calls = ana_calls(ed, "onsetSnap")
    t.eq((len(calls), calls[-1]["body"]["grid"]["bpm"]), (n + 1, 121), "1 回・新しい目盛り")
    b1 = ons(ed)["usedBeats"]
    t.ok(b1 != b0 and b1[-1] > 31, f"拍が変わる（秒 15.5 のキック＝拍 31.26 あたり）: {b1[-3:]}")
    click_sel(ed, "#bpmField .bfA[data-k=dn]")
    wait_until(ed, "window._dbgApp.state().BPM===120", label="BPM 120")
    wait_fresh(ed, "戻した目盛りで寄せ直す")
    t.eq(ons(ed)["usedBeats"], b0, "前と同じ")
    t.no_errors()


def _ruler_pt(ed, beat):
    s = oscr(ed, beat)
    return s["x"], s["ruler"]


def _mouse(ed, kind, x, y, buttons):
    ed.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", buttons=buttons, clickCount=1)
    ed._frame()


def test_onsets_ruler_grab_and_seek_line(t):
    '''打点モードのルーラーは NLE の数字の目盛りと同じ（master へ note-feedback を取り込んだ時・2026-12-18）: 押すとその拍へ・ドラッグ中は音を止めて位置だけが動き、
    離した拍から再生が続く（headGrab）。上にマウスがある時だけ、押すと行く拍に黄色の線（tlSeekHover）と左右の形のカーソル。ラインの上では出ない'''
    ST = "window._dbgApp.state()"
    ed = _open(t)
    to_onset(ed)
    # 押すと行く所: ルーラーの上だけ
    x, y = _ruler_pt(ed, 9)
    ed.move(x + 1, y); ed._frame()
    t.eq((ed.js("window._dbgApp.tl().seekHover"), ed.js("document.getElementById('oncv').style.cursor")), (9, "col-resize"), "ルーラーの上: 拍 9・左右の形")
    ed.move(x + 1, line_y(ed, "drums")); ed._frame()
    t.eq((ed.js("window._dbgApp.tl().seekHover"), ed.js("document.getElementById('oncv').style.cursor")), (None, ""), "ラインの上では出ない")
    # 再生中につかんで動かす
    ed.key(" ")
    wait_until(ed, f"{ST}.playing&&{ST}.cur>0.5", label="再生が進む")
    x, y = _ruler_pt(ed, 6)
    ed.move(x, y); ed._frame()
    _mouse(ed, "mousePressed", x, y, 1)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur,window._dbgApp.grab()]"), [False, 6, {"resume": True, "beat": 6}], "つかむと止まって拍 6")
    x, y = _ruler_pt(ed, 11)
    _mouse(ed, "mouseMoved", x, y, 1)
    t.eq(ed.js(f"[{ST}.playing,{ST}.cur,window._dbgApp.tl().seekHover]"), [False, 11, None], "動かしている間は止めたまま拍 11（黄色の線は出さない）")
    _mouse(ed, "mouseReleased", x, y, 0)
    wait_until(ed, f"{ST}.playing&&{ST}.cur>=11&&{ST}.cur<14&&window._dbgApp.grab()===null", label="離した拍 11 から再生が続く")
    ed.key(" ")
    wait_until(ed, f"!{ST}.playing", label="止める")
    t.no_errors()
