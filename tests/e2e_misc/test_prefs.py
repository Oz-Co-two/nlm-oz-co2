"""環境設定ダイアログ（メニュー「環境設定」）: 各タブの主な設定を変えると localStorage(bsnm_*) に保存され、開き直しても残る。
config/settings.json へのミラー保存・全設定の初期化・ショートカットの割り当て変更も確かめる。
開き直しは localStorage を消さない reload_keep（cdp の既定の reload は消す）。各テストは終わりに設定を初回起動時の状態へ戻す（prefs_page）。"""
import json
from pathlib import Path

from cdp import CdpError
from misc_helpers import (center, click_in_view, click_sel, close_prefs, file_menu, hover_3d, ls, ls_json, mirror_json, open_prefs, prefs_page,
                          prefs_set_number, prefs_tab, prefs_toggle, reload_keep, to_info, wait_mirrored, wait_until)
from e2e_helpers import canvas_center

ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = json.loads((ROOT / "config" / "settings.default.json").read_text(encoding="utf-8"))


def _val(ed, el_id):
    return ed.js(f"document.getElementById({json.dumps(el_id)}).value")


def _checked(ed, el_id):
    return ed.js(f"document.getElementById({json.dumps(el_id)}).checked")


def _near(a, b, tol=1e-3):
    return abs(a - b) <= tol


# ---------------------------------------------------------------- ダイアログ
def test_prefs_dialog_tabs(t):
    '''環境設定を開くとアプリケーション設定のタブが出る→6つのタブ（アプリ/音量/Preview/カメラ/ショートカット/MEDIA）を押すとその画面だけが出る→閉じる・外側のクリックで閉じる'''
    with prefs_page(t) as ed:
        t.eq(ed.js("document.getElementById('settingsBg').style.display"), "", "最初は閉じている")
        open_prefs(ed)
        tabs = ed.js("[...document.querySelectorAll('#settingsBox .setTab')].map(b=>b.dataset.tab)")
        t.eq(tabs, ["app", "vol", "preview", "cam", "keys", "media"], "タブの並び")
        t.eq(ed.js("[...document.querySelectorAll('#settingsBox .setPanel.on')].map(p=>p.dataset.panel)"), ["app"], "最初はアプリケーション設定")
        for tab in tabs:
            prefs_tab(ed, tab)
            t.eq(ed.js("[...document.querySelectorAll('#settingsBox .setPanel.on')].map(p=>p.dataset.panel)"), [tab], f"{tab} だけが表示される")
            t.eq(ed.js("[...document.querySelectorAll('#settingsBox .setTab.on')].map(b=>b.dataset.tab)"), [tab], f"{tab} のタブが選択表示")
        t.ok(ed.js("document.querySelectorAll('#keyEditBody > div').length") > 30, "ショートカット編集の一覧が描かれる")
        close_prefs(ed)
        open_prefs(ed)
        ed.click(8, 8)   # ダイアログの外（背景）を押す
        wait_until(ed, "document.getElementById('settingsBg').style.display==='none'", label="外側のクリックで閉じる")
        t.no_errors()


# ミュージック音量の目盛り（2026-12-13 利用者の決定）: 50 以下は前と同じ (mu/100)²×0.35・50 より上は dB で直線に 100＝1.0（0dB）
_MU50 = 0.5 ** 2 * 0.35


def _mu_gain(mu):
    return 0.0 if mu <= 0 else (mu / 100) ** 2 * 0.35 if mu <= 50 else _MU50 ** ((100 - mu) / 50)


def _gains(ed):
    v = ed.js("window._dbgApp.vol()")
    return [v[k] for k in ("master", "music", "notes", "metro", "onset")]


def test_prefs_volume(t):
    '''音量: 5つのスライダー（2026-12-13 に打点の試聴の音量を足した）を手入力で変えると bsnm_vol に保存され config/settings.json にもミラーされ、
    動かしたらすぐ実際の音量に効く（2026-12-13 利用者の決定。前はマスターと打点の試聴以外は再起動後）。開き直すと設定画面・右のフェーダー・実際の音量に出る。
    右のマスターフェーダーも即座に効き、設定画面のマスター音量と同じ値になる'''
    with prefs_page(t) as ed:
        t.eq(ls_json(ed, "bsnm_vol"), {"m": 100, "mu": 100, "n": 100, "mt": 100, "on": 100}, "初期値は全部 100（打点の試聴も）")
        t.ok(_near(ed.js("window._dbg.rt.masterGain.gain.value"), 1.0), "初期のマスター音量 (100%)^2")
        t.ok(_near(ed.js("window._dbgApp.vol().music"), 1.0, 1e-6), "初期のミュージック音量（100＝曲の元の大きさ）")
        open_prefs(ed)
        prefs_tab(ed, "vol")
        t.eq(ed.js("document.querySelector('[data-i18n=\"set.applyOnRestart\"]').textContent"),
             "※ 文字サイズとカメラ速度のスライダーは、再起動（リロード）後に反映されます", "注記は音量に触れない")
        want = {"volM": 0.09, "volMu": _mu_gain(70), "volN": 0.04, "volMt": 0.8 ** 2 * 1.2, "volOn": 0.6 ** 2 * 0.9}
        for i, (rid, n) in enumerate((("volM", 30), ("volMu", 70), ("volN", 20), ("volMt", 80), ("volOn", 60))):
            prefs_set_number(ed, rid, n)
            t.ok(_near(_gains(ed)[i], want[rid], 1e-6), f"{rid} を {n} にするとすぐ効く: {_gains(ed)[i]}")
        t.eq(ls_json(ed, "bsnm_vol"), {"m": 30, "mu": 70, "n": 20, "mt": 80, "on": 60}, "保存された値（on＝打点の試聴）")
        t.eq([ed.js(f"document.getElementById('{i}').textContent") for i in ("volMVal", "volMuVal", "volNVal", "volMtVal", "volOnVal")],
             ["30", "70", "20", "80", "60"], "スライダー横の数値表示")
        t.eq(int(_val(ed, "vol")), 30, "設定画面のマスター音量で右のフェーダーも動く")
        wait_mirrored(ed, "bsnm_vol")
        t.eq(json.loads(mirror_json(ed)["bsnm_vol"]), {"m": 30, "mu": 70, "n": 20, "mt": 80, "on": 60}, "config/settings.json にミラーされた")
        reload_keep(ed)
        t.eq(ls_json(ed, "bsnm_vol"), {"m": 30, "mu": 70, "n": 20, "mt": 80, "on": 60}, "開き直しても保存されている")
        open_prefs(ed)
        prefs_tab(ed, "vol")
        t.eq([int(_val(ed, i)) for i in ("volM", "volMu", "volN", "volMt", "volOn")], [30, 70, 20, 80, 60], "設定画面のスライダー")
        t.eq(int(_val(ed, "vol")), 30, "右のフェーダー（マスター）")
        t.ok(all(_near(a, b, 1e-6) for a, b in zip(_gains(ed), want.values())), f"開き直した後の実際の音量: {_gains(ed)}")
        # 右のマスターフェーダーをキーで動かすと、すぐ実際の音量に効き、設定画面のマスター音量・保存値も同じ値になる
        ed.js("document.getElementById('vol').focus()")
        ed.key("ArrowDown")
        wait_until(ed, "+document.getElementById('vol').value===29", label="フェーダーが29に")
        t.eq(ls_json(ed, "bsnm_vol")["m"], 29, "フェーダーを動かした保存値")
        t.ok(_near(ed.js("window._dbg.rt.masterGain.gain.value"), 0.29 ** 2), "フェーダーは即座に実際の音量へ反映")
        t.eq((int(_val(ed, "volM")), ed.js("document.getElementById('volMVal').textContent")), (29, "29"), "設定画面のマスター音量も追従")
        t.no_errors()


def test_prefs_master_db_label(t):
    '''右のフェーダーの上の dB の表示は、マスターを通った音の実際の大きさと合う（2026-12-17 に直した。前は 50 で -6.0 と出ていて、実際は -12.0）。
    大きさ 1 の音をマスターに通し、出てきた大きさを測って比べる'''
    import math
    with prefs_page(t) as ed:
        t.eq(ed.js("document.getElementById('vmDb').textContent"), "0.0", "初めの値（100）は 0.0")
        for m in (100, 75, 50, 25, 10):
            r = ed.js("""(async(m)=>{ const v=document.getElementById('vol'); v.value=m; v.dispatchEvent(new Event('input'));
              const g=window._dbg.rt.masterGain, c=g.context; await c.resume();
              const s=c.createConstantSource(), an=c.createAnalyser(), d=new Float32Array(an.fftSize); s.connect(g); g.connect(an); s.start();
              const t1=c.currentTime+0.2; while(c.currentTime<t1) await new Promise(r=>setTimeout(r,30));
              an.getFloatTimeDomainData(d); s.stop(); s.disconnect(); g.disconnect(an);
              return {amp:Math.max(...d),shown:document.getElementById('vmDb').textContent}; })(%d)""" % m)
            t.eq(r["shown"], f"{20 * math.log10(r['amp']):.1f}".replace("-0.0", "0.0"), f"マスター {m}: 測った大きさ {r['amp']:.4f}")
        ed.js("(v=>{ v.value=0; v.dispatchEvent(new Event('input')); })(document.getElementById('vol'));true")
        t.eq(ed.js("document.getElementById('vmDb').textContent"), "-∞", "0 は無音")
        t.no_errors()


def _reopen_with_vol(ed, vol):
    """config/settings.json の bsnm_vol を vol（保存の文字列・None＝キー無し・"nofile"＝settings.json そのものが無い）にして開き直す（localStorage も消す＝ファイルから読む）"""
    p = Path(ed.data_dir) / "config" / "settings.json"
    with ed._serve._settings_lock:
        if vol == "nofile":
            p.unlink(missing_ok=True)
        else:
            o = json.loads(p.read_text(encoding="utf-8")) if p.exists() else dict(DEFAULTS, **ed.TEST_SETTINGS)
            o.pop("bsnm_vol", None)
            if vol is not None:
                o["bsnm_vol"] = vol
            ed._serve._write_text_atomic(str(p), json.dumps(o, ensure_ascii=False, indent=1))
    ed.reload()
    wait_until(ed, "!document.getElementById('bootCover')", label="起動中の覆いが外れる")


def test_prefs_volume_first_values(t):
    '''音量の初めの値（2026-12-18 利用者の決定）: 保存が無ければ全部 100（settings.json が無い時は settings.default.json・キーが無い時はアプリの値＝どちらも同じ）。
    保存があればその値のまま（前の初めの値 50 の人は 50 のまま）。保存のキーが欠けている古い形は、前の初めの値 50 で補う＝前からの人の音が急に大きくならない。
    打点の試聴（on・master の打点の作業で足した）も同じ決まり（保存の無い人は 100・前からの保存に無い時は 50）'''
    first = {"m": 100, "mu": 100, "n": 100, "mt": 100, "on": 100}
    t.eq(json.loads(DEFAULTS["bsnm_vol"]), first, "settings.default.json の初めの値")
    with prefs_page(t) as ed:
        for vol, want, label in (
                ("nofile", first, "settings.json が無い（初めて使う人）"),
                (None, first, "bsnm_vol のキーが無い"),
                ('{"m":50,"mu":50,"n":50,"mt":50}', {"m": 50, "mu": 50, "n": 50, "mt": 50, "on": 50}, "前の初めの値が保存されている人"),
                ('{"m":80,"mu":40,"n":30,"mt":20,"on":70}', {"m": 80, "mu": 40, "n": 30, "mt": 20, "on": 70}, "自分で変えた人"),
                ('{"mu":60,"n":40}', {"m": 50, "mu": 60, "n": 40, "mt": 50, "on": 50}, "キーが欠けている古い形（m・mt・on 無し）"),
                ('{"m":70,"mu":60,"n":40}', {"m": 70, "mu": 60, "n": 40, "mt": 50, "on": 50}, "キーが欠けている古い形（mt・on 無し）")):
            _reopen_with_vol(ed, vol)
            v = ed.js("window._dbgApp.vol()")
            t.eq(v["cfg"], want, f"{label}: 値")
            t.ok(_near(v["master"], (want["m"] / 100) ** 2, 1e-6), f"{label}: 実際のマスターの倍率 {v['master']}")
            t.eq((int(_val(ed, "vol")), int(_val(ed, "volM")), ed.js("document.getElementById('volMVal').textContent")), (want["m"], want["m"], str(want["m"])),
                 f"{label}: 右のフェーダー・設定画面")
        t.no_errors()


def test_prefs_music_volume_scale(t):
    '''ミュージック音量の目盛り（2026-12-13 利用者の決定）: 0＝無音・25 と 50 は前と同じ (mu/100)²×0.35（50＝−21.16dB）・50 より上は dB で直線に伸ばし
    75＝−10.58dB・100＝1.0（0dB＝曲の元の大きさ）。ノーツ音・メトロノームの目盛りは変えない。書き出しには入れない（曲の音量補正 gainDb とは別物）'''
    import math
    with prefs_page(t) as ed:
        sc = ed.js("window._dbgApp.vol().musicScale")
        t.ok(all(_near(a, b, 1e-12) for a, b in zip(sc, [0, 0.25 ** 2 * 0.35, 0.0875, 0.0875 ** 0.5, 1.0])), f"0・25・50・75・100 の倍率: {sc}")
        t.ok(_near(20 * math.log10(sc[2]), -21.16, 0.01) and _near(20 * math.log10(sc[3]), -10.58, 0.01), "50＝−21.16dB・75＝その半分")
        open_prefs(ed)
        prefs_tab(ed, "vol")
        for n in (0, 25, 50, 75, 100):
            prefs_set_number(ed, "volMu", n)
            t.ok(_near(ed.js("window._dbgApp.vol().music"), _mu_gain(n), 1e-6), f"スライダー {n} の実際の倍率（float32）")
        for n, g in ((100, 1.2), (50, 0.3)):
            prefs_set_number(ed, "volMt", n)
            t.ok(_near(ed.js("window._dbgApp.vol().metro"), g, 1e-6), f"メトロノーム {n}＝(n/100)²×1.2 のまま")
        prefs_set_number(ed, "volN", 100)
        t.ok(_near(ed.js("window._dbgApp.vol().notes"), 1.0, 1e-6), "ノーツ音 100＝(n/100)² のまま")
        t.no_errors()


# ---------------------------------------------------------------- カメラ・スクロール
def test_prefs_camera_speed(t):
    '''カメラ速度（回転・ズーム・パン）を手入力で変えると bsnm_camspd に倍率で保存され、開き直すとスライダーと実際の速度に出る'''
    with prefs_page(t) as ed:
        open_prefs(ed)
        prefs_tab(ed, "cam")
        for rid, n in (("rotSpd", 130), ("zoomSpd", 70), ("panSpd", 120)):
            prefs_set_number(ed, rid, n)
        t.eq(ls_json(ed, "bsnm_camspd"), {"rot": 1.3, "zoom": 0.7, "pan": 1.2}, "倍率で保存される")
        t.eq([ed.js(f"document.getElementById('{i}').textContent") for i in ("rotVal", "zoomVal", "panVal")], ["130", "70", "120"], "数値表示")
        # 範囲外（50〜150）の入力は範囲内に丸められる（今は130%＝上限に丸められれば150になる）
        ed.click(*_xy(center(ed, "#rotVal"))); ed.click(*_xy(center(ed, "#rotVal")), count=2)
        wait_until(ed, "!!document.querySelector('#rotVal input')", label="数値の入力欄")
        ed.key("a", ctrl=True)
        ed.call("Input.insertText", text="999")
        ed.key("Enter")
        wait_until(ed, "+document.getElementById('rotSpd').value===150", label="上限に丸められる")
        t.eq(ls_json(ed, "bsnm_camspd")["rot"], 1.5, "上限150%に丸めて保存")
        ed.click(*_xy(center(ed, "#rotVal"))); ed.click(*_xy(center(ed, "#rotVal")), count=2)
        wait_until(ed, "!!document.querySelector('#rotVal input')", label="数値の入力欄")
        ed.key("a", ctrl=True)
        ed.call("Input.insertText", text="1")
        ed.key("Enter")
        wait_until(ed, "+document.getElementById('rotSpd').value===50", label="下限に丸められる")
        t.eq(ls_json(ed, "bsnm_camspd")["rot"], 0.5, "下限50%に丸めて保存")
        prefs_set_number(ed, "rotSpd", 130)
        wait_mirrored(ed, "bsnm_camspd")
        reload_keep(ed)
        t.eq([ed.js("window._dbg.rt.camRotSpeed"), ed.js("window._dbg.rt.camZoomSpeed"), ed.js("window._dbg.rt.camPanSpeed")],
             [1.3, 0.7, 1.2], "開き直した後の実際のカメラ速度")
        open_prefs(ed)
        prefs_tab(ed, "cam")
        t.eq([int(_val(ed, i)) for i in ("rotSpd", "zoomSpd", "panSpd")], [130, 70, 120], "設定画面のスライダー")
        t.no_errors()


def _xy(p):
    return p["x"], p["y"]


def _wheel_3d(ed, dy):
    c = canvas_center(ed)
    ed.wheel(c["x"], c["y"], dy)


def _cur(ed):
    return ed.js("window._dbgApp.state().cur")


def test_prefs_invert_scroll(t):
    '''ホイール（時間移動）の向きの反転は3D・2D（NLE）で別項目: 3Dのチェックを入れると3Dのホイールだけ逆向きになり、2Dのチェックを入れるとNLE上のホイールだけ逆向きになる。保存され、開き直しても残る'''
    with prefs_page(t) as ed:
        ed.load_fixture("basic", settle=0.3)
        hover_3d(ed)
        snap = ed.js("window._dbgApp.nle().snap")
        _wheel_3d(ed, -100)
        wait_until(ed, f"window._dbgApp.state().cur==={snap}", label="3Dで上へ回すと進む")
        _wheel_3d(ed, 100)
        wait_until(ed, "window._dbgApp.state().cur===0", label="3Dで下へ回すと戻る")
        open_prefs(ed)
        prefs_tab(ed, "cam")
        prefs_toggle(ed, "invert3DScroll")
        t.eq((ls(ed, "bsnm_invert3dscroll"), ls(ed, "bsnm_invert2dscroll")), ("1", None), "3Dだけ保存（2Dは触っていない）")
        close_prefs(ed)
        hover_3d(ed)
        _wheel_3d(ed, 100)
        wait_until(ed, f"window._dbgApp.state().cur==={snap}", label="反転後は3Dで下へ回すと進む")
        _wheel_3d(ed, -100)
        wait_until(ed, "window._dbgApp.state().cur===0", label="反転後は3Dで上へ回すと戻る")
        # 2D（NLE）は別項目: まだ反転していない。1 回の量は見えている広さに合わせる（32 拍の窓＝2 拍）
        s = ed.js("window._dbgApp.nleScreen(0)")
        x, y = s["left"] + s["w"] * 0.5, s["lanes"] + 40
        ed.move(x, y)
        ed.wheel(x, y, -100)
        wait_until(ed, "window._dbgApp.state().cur===2", label="NLEは反転していない＝上へ回すと進む")
        ed.wheel(x, y, 100)
        wait_until(ed, "window._dbgApp.state().cur===0", label="NLEで下へ回すと戻る")
        open_prefs(ed)
        prefs_tab(ed, "cam")
        prefs_toggle(ed, "invert2DScroll")
        t.eq(ls(ed, "bsnm_invert2dscroll"), "1", "2Dも保存")
        close_prefs(ed)
        ed.move(x, y)
        ed.wheel(x, y, 100)
        wait_until(ed, "window._dbgApp.state().cur===2", label="反転後はNLEで下へ回すと進む")
        ed.wheel(x, y, 100, shift=True)
        wait_until(ed, f"window._dbgApp.state().cur==={2 + snap}", label="Shift+ホイール（1 つずつ）も反転する")
        ed.wheel(x, y, -100)
        wait_until(ed, "window._dbgApp.state().cur===2", label="反転後はNLEで上へ回すと戻る（2.5 拍から 2 拍へ）")
        ed.wheel(x, y, -100)
        wait_until(ed, "window._dbgApp.state().cur===0", label="先頭へ")
        # 「NLE のホイールの量」を分割どおりにしても、向きの反転はそのまま効く
        open_prefs(ed)
        prefs_tab(ed, "cam")
        ed.js("(e=>{ e.value='snap'; e.dispatchEvent(new Event('change',{bubbles:true})); return 1; })(document.getElementById('wheel2dSel'))")
        close_prefs(ed)
        ed.move(x, y)
        ed.wheel(x, y, 100)
        wait_until(ed, f"window._dbgApp.state().cur==={snap}", label="分割どおり＋反転: 下へ回すと 1 つ進む")
        wait_mirrored(ed, "bsnm_invert3dscroll", "bsnm_invert2dscroll")
        reload_keep(ed)
        open_prefs(ed)
        prefs_tab(ed, "cam")
        t.eq((_checked(ed, "invert3DScroll"), _checked(ed, "invert2DScroll")), (True, True), "開き直してもチェックが残る")
        close_prefs(ed)
        hover_3d(ed)
        _wheel_3d(ed, 100)
        wait_until(ed, f"window._dbgApp.state().cur==={snap}", label="開き直した後も3Dの反転が効く")
        t.no_errors()


# ---------------------------------------------------------------- Preview
def test_prefs_preview_sliders(t):
    '''Preview設定: 6つのスライダー（%）を手入力で変えると bsnm_pv4 に保存され、実行中の設定値(pvCfg)にもすぐ入る。開き直しても残る'''
    with prefs_page(t) as ed:
        want = {"str": 150, "rad": 60, "thr": 120, "amb": 80, "ems": 130, "refl": 170}
        t.eq(ed.js("({...window._dbg.rt.pvCfg})"), {"str": 100, "rad": 100, "thr": 100, "amb": 100, "ems": 100, "refl": 100}, "初期値は全て100%")
        open_prefs(ed)
        prefs_tab(ed, "preview")
        for rid, k in (("pvBloomStr", "str"), ("pvBloomRad", "rad"), ("pvBloomThr", "thr"), ("pvAmb", "amb"), ("pvEms", "ems"), ("pvRefl", "refl")):
            prefs_set_number(ed, rid, want[k])
        t.eq(ls_json(ed, "bsnm_pv4"), want, "保存された値")
        t.eq(ed.js("({...window._dbg.rt.pvCfg})"), want, "実行中の設定値にもすぐ反映")
        wait_mirrored(ed, "bsnm_pv4")
        reload_keep(ed)
        t.eq(ed.js("({...window._dbg.rt.pvCfg})"), want, "開き直した後の設定値")
        open_prefs(ed)
        prefs_tab(ed, "preview")
        t.eq({k: int(_val(ed, i)) for i, k in (("pvBloomStr", "str"), ("pvBloomRad", "rad"), ("pvBloomThr", "thr"), ("pvAmb", "amb"), ("pvEms", "ems"), ("pvRefl", "refl"))},
             want, "設定画面のスライダー")
        t.no_errors()


# ---------------------------------------------------------------- アプリケーション設定
def test_prefs_app_checkboxes(t):
    '''アプリケーション設定のチェック項目: ショートカット表示・直前ノーツ表示・同じ向きの警告・更新の確認・Chromaを切り替えるとそれぞれ効き、bsnm_* に保存されて開き直しても残る'''
    with prefs_page(t) as ed:
        t.eq(ed.js("document.getElementById('commonKeys').style.display"), "", "標準操作のショートカット表示は最初は出ている")
        open_prefs(ed)
        prefs_toggle(ed, "keysCommon")
        t.eq(ls(ed, "bsnm_kc"), "0", "保存（標準操作）")
        t.eq(ed.js("document.getElementById('commonKeys').style.display"), "none", "標準操作の表示が消える")
        prefs_toggle(ed, "keysNotes")
        t.eq(ls(ed, "bsnm_knt"), "0", "保存（NOTES）")
        t.eq(ed.js("document.getElementById('modeKeys').style.display"), "none", "NOTESの表示が消える（今はNOTES画面）")
        prefs_toggle(ed, "auxPrevShow")
        t.eq((ls(ed, "bsnm_auxprev"), ed.js("window._dbgApp.aux().show")), ("0", False), "直前ノーツ表示 OFF")
        prefs_toggle(ed, "swingWarnOn")
        t.eq((ls(ed, "bsnm_swingwarn"), ed.js("window._dbgApp.swing().on")), ("0", False), "同じ向きの警告 OFF")
        prefs_toggle(ed, "updateCheckOn")
        t.eq(ls(ed, "bsnm_updateCheck"), "0", "起動時の更新確認 OFF")
        t.eq(ls(ed, "bsnm_chroma"), "0", "Chroma は初期値OFF")
        prefs_toggle(ed, "chromaMode")
        t.eq(ls(ed, "bsnm_chroma"), "1", "Chroma ON")
        keys = ["bsnm_kc", "bsnm_knt", "bsnm_auxprev", "bsnm_swingwarn", "bsnm_updateCheck", "bsnm_chroma"]
        wait_mirrored(ed, *keys)
        t.eq({k: mirror_json(ed)[k] for k in keys},
             {"bsnm_kc": "0", "bsnm_knt": "0", "bsnm_auxprev": "0", "bsnm_swingwarn": "0", "bsnm_updateCheck": "0", "bsnm_chroma": "1"}, "config/settings.json にミラー")
        reload_keep(ed)
        open_prefs(ed)
        t.eq({i: _checked(ed, i) for i in ("keysCommon", "keysNotes", "keysLight", "keysNode", "keysInfo", "auxPrevShow", "swingWarnOn", "updateCheckOn", "chromaMode")},
             {"keysCommon": False, "keysNotes": False, "keysLight": True, "keysNode": True, "keysInfo": True, "auxPrevShow": False,
              "swingWarnOn": False, "updateCheckOn": False, "chromaMode": True}, "開き直した後のチェック（触っていない項目は初期値のまま）")
        t.eq(ed.js("document.getElementById('commonKeys').style.display"), "none", "開き直しても標準操作の表示は消えたまま")
        t.eq((ed.js("window._dbgApp.aux().show"), ed.js("window._dbgApp.swing().on")), (False, False), "開き直した後の動作")
        t.no_errors()

def test_prefs_app_sliders(t):
    '''アプリケーション設定のスライダー: 文字サイズ110%は bsnm_uiscale に1.1で保存され反映は再起動後（開き直すとメニューバー等のズームが1.1）。
    「新規作成のノーツのレーンの本数」を5にすると bsnm_noteLanes に保存されるだけで今のプロジェクトのレーンは変わらず、開き直した（プロジェクト無しの）初めの本数になる'''
    with prefs_page(t) as ed:
        t.eq(ed.js("document.getElementById('menubar').style.zoom"), "1", "初期は等倍")
        t.eq(ed.js("window._dbgApp.nle().lanes"), {"n": 2, "l": 1}, "レーンの初期はノーツ2・ライト1")
        t.eq(ed.js("document.getElementById('laneRatioVal').textContent"), "2", "設定画面の初期の表示")
        open_prefs(ed)
        prefs_set_number(ed, "uiSpd", 110)
        t.eq(ls(ed, "bsnm_uiscale"), "1.1", "文字サイズの保存")
        t.eq(ed.js("document.getElementById('menubar').style.zoom"), "1", "文字サイズの変更は再起動後に反映（ドラッグ中に実サイズを変えない）")
        prefs_set_number(ed, "laneRatio", 5)
        t.eq(ed.js("document.getElementById('laneRatioVal').textContent"), "5", "表示")
        t.eq(ls(ed, "bsnm_noteLanes"), "5", "ノーツのレーンの本数の保存")
        ed.wait(0.3)
        t.eq(ed.js("window._dbgApp.nle().lanes"), {"n": 2, "l": 1}, "今のレーンは変わらない")
        wait_mirrored(ed, "bsnm_uiscale", "bsnm_noteLanes")
        reload_keep(ed)
        t.eq(ed.js("document.getElementById('menubar').style.zoom"), "1.1", "開き直すと文字サイズが反映される")
        t.eq(ed.js("window._dbgApp.nle().lanes"), {"n": 5, "l": 1}, "開き直した新しいプロジェクトのレーンの初期値")
        open_prefs(ed)
        t.eq((int(_val(ed, "uiSpd")), ed.js("document.getElementById('uiVal').textContent")), (110, "110"), "設定画面の文字サイズ")
        t.eq((int(_val(ed, "laneRatio")), ed.js("document.getElementById('laneRatioVal').textContent")), (5, "5"), "設定画面のノーツのレーンの本数")
        t.no_errors()


def test_prefs_note_lanes_new_project_only(t):
    '''「新規作成のノーツのレーンの本数」（2026-12-21 利用者の決定）は新規作成の初めの本数だけ: ノーツ3本で一番上のレーンにクリップのあるプロジェクト（rich）を開いたまま 1 本にしても、断られず、
    今のプロジェクトのレーン・クリップ・保存の中身・未保存・履歴は変わらない。設定の画面に出るのは今のプロジェクトの本数でなく設定の値。次の新規作成でその本数になる'''
    with prefs_page(t) as ed:
        ed.load_fixture("rich")
        wait_until(ed, "window._dbgApp.nle().lanes.n===3&&!window._dbgApp.dirty().lamp", label="準備: ノーツ3本のプロジェクト")
        t.ok(ed.js("window._dbgApp.nle().clips.some(c=>c.lk==='n'&&c.track===0)"), "準備: 一番上のレーンにクリップがある")
        snap = "(()=>{const g=window._dbgApp.nle(); return JSON.stringify([g.lanes,g.clips.map(c=>[c.lk,c.track,c.beat]),window._dbgApp.state().undo,window._dbg.rt.buildProjectText().replace(/\"savedAt\": ?\"[^\"]*\",?/,'')])})()"
        before = ed.js(snap)
        open_prefs(ed)
        t.eq((int(_val(ed, "laneRatio")), ed.js("document.getElementById('laneRatioVal').textContent")), (2, "2"), "出るのは設定の値（今のプロジェクトは3本）")
        t.eq(ed.js("document.querySelector('[data-i18n=\"set.noteLanesHint\"]').textContent.includes('今のプロジェクトのレーンは変わりません')"), True, "今のプロジェクトは変わらない事の注記")
        for n in (1, 4, 1):   # 減らす（前は一番上のクリップで断られた）・増やす・もう一度減らす
            prefs_set_number(ed, "laneRatio", n)
            t.eq((ls(ed, "bsnm_noteLanes"), ed.js("document.getElementById('laneRatioVal').textContent")), (str(n), str(n)), f"{n} 本を保存")
            t.eq(ed.js(snap), before, f"{n} 本: 今のプロジェクトは何も変わらない")
        t.ok("レーン" not in ed.js("document.getElementById('errToast').textContent"), "断る・変えた知らせは出ない（断る知らせは最後の no_errors でも見つかる）")
        ed.js("(e=>{e.scrollIntoView({block:'center'}); e.focus(); return 1})(document.getElementById('laneRatio'))")
        ed.key("ArrowRight")   # スライダーそのもの
        wait_until(ed, "localStorage.getItem('bsnm_noteLanes')==='2'", label="キーで 1 本増やす")
        ed.key("ArrowLeft")
        wait_until(ed, "localStorage.getItem('bsnm_noteLanes')==='1'", label="1 本へ戻す")
        close_prefs(ed)
        ed.wait(1.2)   # 未保存の判定は間を置いて走る
        t.eq((ed.js("window._dbgApp.dirty().lamp"), ed.js(snap) == before), (False, True), "未保存にならない・閉じた後も同じ")
        open_prefs(ed)
        t.eq((int(_val(ed, "laneRatio")), ed.js("document.getElementById('laneRatioVal').textContent")), (1, "1"), "開き直しても設定の値のまま")
        close_prefs(ed)
        file_menu(ed, "new")
        wait_until(ed, "window._dbgApp.nle().clips.length===0", label="新規作成")
        t.eq(ed.js("window._dbgApp.nle().lanes"), {"n": 1, "l": 1}, "次の新規作成でその本数になる（ライトは1本）")
        t.eq((ed.js("window._dbgApp.dirty().lamp"), ed.js("window._dbgApp.state().undo")), (False, 0), "新規の直後は未保存でない")
        t.no_errors()


def test_prefs_lane_height(t):
    '''レーンの高さ（2026-12-21・NLE の溝の上の端のスライダー。環境設定の画面には無い）: 初めは 100%（キーは持たない）。変えるとノーツとライトに同じ倍率ですぐ効き、bsnm_laneH に保存されて
    開き直しても残る（スライダーの表示も合う）。75〜200%・5% 刻みに丸め、75% でもノーツ 45px・ライト 34px を割らない。未保存・履歴に関係しない。壊れた値なら 100% で動く
    （マウスでの操作・置き場所は tests/e2e_nle/test_lane_height.py）'''
    with prefs_page(t) as ed:
        hs = "(s=>[s.laneH,s.laneHL,s.lanePct])(window._dbgApp.nleScreen(0))"
        ui = "(e=>[e.value,e.min,e.max,e.step,!!document.getElementById('laneHGrp').title.includes(' '+e.value+'%'),e.getAttribute('aria-label')===document.getElementById('laneHGrp').title])(document.getElementById('laneHSl'))"

        def shown(v):
            return [str(v), "75", "200", "5", True, True]
        t.eq((ls(ed, "bsnm_laneH"), ed.js(hs)), (None, [60, 50, 100]), "初めは 100%（ノーツ 60px・ライト 50px）")
        t.eq(ed.js(ui), shown(100), "スライダーの初めの表示・範囲・刻み・ツールチップ")
        t.eq(ed.js("!!document.querySelector('#nodepane #laneHSl')&&!document.querySelector('#settingsBox #laneHSl,#settingsBox [data-i18n=\"set.laneH\"]')"), True, "NLE の画面だけにある（環境設定には無い）")
        u0 = ed.js("window._dbgApp.state().undo")
        for n, want in ((150, [90, 75, 150]), (200, [120, 100, 200]), (75, [45, 38, 75])):
            ed.js(f"(e=>{{e.value={n}; e.dispatchEvent(new Event('input',{{bubbles:true}})); return 1}})(document.getElementById('laneHSl'))")
            t.eq((ed.js(hs), ls(ed, "bsnm_laneH"), ed.js(ui)), (want, str(n), shown(n)), f"{n}%: すぐ効く・保存・表示")
        # スライダーそのもの（キーで 1 目盛り＝5%）
        ed.js("document.getElementById('laneHSl').focus()")
        ed.key("ArrowRight")
        wait_until(ed, "window._dbgApp.nleScreen(0).lanePct===80", label="1 目盛り＝5%")
        t.eq((ed.js(hs), ls(ed, "bsnm_laneH")), ([48, 40, 80], "80"), "80%")
        ed.wait(1.2)
        t.eq((ed.js("window._dbgApp.dirty().lamp"), ed.js("window._dbgApp.state().undo")), (False, u0), "未保存にならない・履歴も増えない")
        wait_mirrored(ed, "bsnm_laneH")
        reload_keep(ed)
        t.eq((ed.js(hs), ed.js(ui)), ([48, 40, 80], shown(80)), "開き直しても残る・スライダーの表示も同じ")
        for bad, pct in (("xx", 100), ("999", 200), ("10", 75), ("83", 85)):
            ed.js(f"localStorage.setItem('bsnm_laneH','{bad}')")
            wait_mirrored(ed, "bsnm_laneH")
            reload_keep(ed)
            t.eq((ed.js(hs)[2], ed.js(ui)), (pct, shown(pct)), f"保存された値 {bad} → {pct}%")
        t.no_errors()


def test_prefs_language(t):
    '''言語: 自動（テストは日本語）→English に切り替えるとメニュー・設定画面の文言が英語になり bsnm_lang='en' が保存される。開き直しても英語のまま・日本語へ戻せる
    （選びの並びは 自動・日本語・English・入れた言語パック＝tests/e2e_misc/test_langpack.py）'''
    with prefs_page(t) as ed:
        t.eq(ed.js("document.getElementById('mbSettings').textContent"), "環境設定", "最初は日本語")
        open_prefs(ed)
        ed.js("document.getElementById('langSel').focus()")
        ed.key("ArrowDown")   # 自動→日本語（フォーカスした選択欄をキーで切り替える）
        wait_until(ed, "localStorage.getItem('bsnm_lang')==='ja'", label="日本語を選ぶ")
        ed.key("ArrowDown")   # 日本語→English
        wait_until(ed, "document.getElementById('mbSettings').textContent==='Preferences'", label="英語に切り替わる")
        t.eq(ls(ed, "bsnm_lang"), "en", "保存")
        t.eq(ed.js("document.querySelector('#settingsBox h2').textContent"), "Preferences", "設定画面の見出しも英語")
        t.eq(ed.js("document.querySelector('#settingsBox .setTab[data-tab=app]').textContent"), "Application", "タブも英語")
        t.eq(ed.js("document.getElementById('laneHGrp').title"), "Lane height 100% (double-click to reset to 100%)", "NLE のレーンの高さのスライダーの説明（値つきの文）も訳し直す")
        wait_mirrored(ed, "bsnm_lang")
        reload_keep(ed)
        # 翻訳ファイルの読込は起動後に非同期で行われる＝PCが混んでいると開き直した直後はまだ日本語のことがある。切り替わるまで待つ
        try:
            wait_until(ed, "document.getElementById('mbSettings').textContent==='Preferences'", label="開き直しても英語")
        except AssertionError:
            pass
        t.eq(ed.js("document.getElementById('mbSettings').textContent"), "Preferences", "開き直しても英語")
        open_prefs(ed)
        t.eq(ed.js("document.getElementById('langSel').value"), "en", "選択欄も English")
        ed.js("document.getElementById('langSel').focus()")
        ed.key("ArrowUp")
        wait_until(ed, "document.getElementById('mbSettings').textContent==='環境設定'", label="日本語へ戻る")
        t.eq(ls(ed, "bsnm_lang"), "ja", "日本語へ戻した値が保存される")
        t.no_errors()


def test_prefs_language_late_answer(t):
    '''言語を続けて切り替えた時、先に頼んだ言語の答えが後から届いても、後から選んだ言語のまま（以前は、保存は英語なのに画面が日本語へ戻った）'''
    with prefs_page(t) as ed:
        open_prefs(ed)
        ed.js("""(()=>{const of=window.fetch; window.__late=0;
          window.fetch=async(u,o)=>{ const r=await of(u,o); if(/__lang.dict.lang=ja/.test(String(u))){ await new Promise(r=>setTimeout(r,800)); window.__late++; } return r; }; return 1;})()""")
        ed.js("document.getElementById('langSel').focus()")
        ed.key("ArrowDown")   # 自動→日本語（答えは 0.8 秒遅れる）
        ed.key("ArrowDown")   # 日本語→English
        wait_until(ed, "document.getElementById('mbSettings').textContent==='Preferences'", label="英語に切り替わる")
        wait_until(ed, "window.__late===1", label="遅れた日本語の答えが届く")
        ed.wait(0.3)
        t.eq((ls(ed, "bsnm_lang"), ed.js("document.getElementById('mbSettings').textContent")), ("en", "Preferences"), "英語のまま")
        t.no_errors()


# ---------------------------------------------------------------- ショートカット編集
def _key_rows(ed):
    return ed.js("[...document.querySelectorAll('#keyEditBody > div')].map(r=>r.textContent)")


def _row_idx(ed, label):
    i = ed.js(f"[...document.querySelectorAll('#keyEditBody > div')].findIndex(r=>r.firstChild&&r.firstChild.textContent==={json.dumps(label)})")
    assert i >= 0, f"ショートカットの行が見つかりません: {label}"
    return i


def _row_btn(ed, label, n=0):
    """label の行の n 番目のボタン（0=変更/取消・1=既定）の中央。行が画面外ならスクロールしてから座標を返す"""
    i = _row_idx(ed, label)
    p = ed.js(f"""(()=>{{const b=[...document.querySelectorAll('#keyEditBody > div')][{i}].querySelectorAll('button')[{n}];
      if(!b) return null; b.scrollIntoView({{block:'center'}}); const q=b.getBoundingClientRect(); return {{x:q.left+q.width/2,y:q.top+q.height/2}}}})()""")
    assert p, f"{label} の {n} 番目のボタンがありません"
    return p


def _row_text(ed, label):
    return ed.js(f"[...document.querySelectorAll('#keyEditBody > div')][{_row_idx(ed, label)}].textContent")


def _row_kbd(ed, label):
    return ed.js(f"(()=>{{const k=[...document.querySelectorAll('#keyEditBody > div')][{_row_idx(ed, label)}].querySelector('kbd'); return {{text:k.textContent,title:k.title}}}})()")


def _remap(ed, label, key):
    """label の行の「変更」→ キーを押す"""
    p = _row_btn(ed, label)
    ed.click(p["x"], p["y"])
    wait_until(ed, "[...document.querySelectorAll('#keyEditBody kbd')].some(k=>k.textContent==='キーを押す…')", label="キー待ち")
    ed.key(key)


def test_prefs_shortcut_remap(t):
    '''ショートカット編集: 「直前ノーツ表示 切替」(H)の「変更」→Jを押すと割り当てが変わり bsnm_keymap に保存され、実際にJで切り替わりHでは切り替わらない。「既定」で戻る。開き直しても残る'''
    with prefs_page(t) as ed:
        L = "直前ノーツ表示 切替"
        open_prefs(ed)
        prefs_tab(ed, "keys")
        t.eq(_row_kbd(ed, L)["text"], "H", "初期のキー")
        t.eq(ls(ed, "bsnm_keymap"), None, "初期は割り当て変更なし")
        _remap(ed, L, "j")
        wait_until(ed, f"document.querySelector('#keyEditBody').textContent.includes({json.dumps(L + 'J')})", label="割り当ての表示")
        t.eq(ls_json(ed, "bsnm_keymap"), {"auxPrev": {"k": "j", "c": False, "a": False, "s": False}}, "保存された割り当て")
        t.ok(_row_text(ed, L).endswith("既定"), "変更した行には「既定」ボタンが出る")
        close_prefs(ed)
        hover_3d(ed)
        t.eq(ed.js("window._dbgApp.aux().show"), True, "初期は直前ノーツ表示ON")
        ed.key("h")
        ed.wait(0.2)
        t.eq(ed.js("window._dbgApp.aux().show"), True, "Hでは切り替わらない")
        ed.key("j")
        wait_until(ed, "window._dbgApp.aux().show===false", label="Jで切り替わる")
        # 開き直しても割り当ては残り、Jが効く
        wait_mirrored(ed, "bsnm_keymap")
        reload_keep(ed)
        t.eq(ed.js("window._dbgApp.aux().show"), False, "開き直しても直前ノーツ表示のOFFは残っている")
        hover_3d(ed)
        ed.key("j")
        wait_until(ed, "window._dbgApp.aux().show===true", label="開き直した後もJで切り替わる（OFF→ON）")
        # 「既定」で戻す
        open_prefs(ed)
        prefs_tab(ed, "keys")
        p = _row_btn(ed, L, 1)
        ed.click(p["x"], p["y"])
        wait_until(ed, f"document.querySelector('#keyEditBody').textContent.includes({json.dumps(L + 'H')})", label="既定へ戻る")
        t.eq(ls_json(ed, "bsnm_keymap"), {}, "割り当てが空に戻る")
        t.no_errors()


def test_prefs_shortcut_conflict_cancel_and_reset_all(t):
    '''ショートカット編集: 同じ種類の別の操作と同じキーにすると「…と重複しています」と出る／取り込み中にEscで取り消せる／「全て既定に戻す」で全部戻る'''
    with prefs_page(t) as ed:
        L = "直前ノーツ表示 切替"
        open_prefs(ed)
        prefs_tab(ed, "keys")
        # 取り込み中に Esc → 取り消し（何も変わらない）
        p = _row_btn(ed, L)
        ed.click(p["x"], p["y"])
        wait_until(ed, "[...document.querySelectorAll('#keyEditBody kbd')].some(k=>k.textContent==='キーを押す…')", label="キー待ち")
        t.ok(_row_text(ed, L).endswith("取消"), "取り込み中のボタンは「取消」")
        ed.key("Escape")
        wait_until(ed, "![...document.querySelectorAll('#keyEditBody kbd')].some(k=>k.textContent==='キーを押す…')", label="取り込みの終了")
        t.eq(ls(ed, "bsnm_keymap"), None, "Escでは割り当てを変えない")
        t.eq(_row_kbd(ed, L)["text"], "H", "表示も元のまま")
        # 色の反転(F・NOTES)と同じFにする → 重複の警告
        _remap(ed, L, "f")
        wait_until(ed, f"document.querySelector('#keyEditBody').textContent.includes({json.dumps(L + 'F')})", label="割り当ての表示")
        t.eq(_row_kbd(ed, L)["title"], "「色の反転」と重複しています", "重複の警告")
        t.eq(_row_kbd(ed, "色の反転")["title"], "「直前ノーツ表示 切替」と重複しています", "相手の行にも警告")
        # LIGHTING の「色を回転」(F) は別の種類なので、重複とは見なされない
        t.eq(_row_kbd(ed, "色を回転")["title"], "", "別の種類（LIGHTING）とは重複扱いにしない")
        # 全て既定に戻す
        _remap(ed, "再生 / 停止", "p")
        wait_until(ed, "Object.keys(JSON.parse(localStorage.getItem('bsnm_keymap')||'{}')).length===2", label="2件の割り当て")
        click_in_view(ed, "#keysResetAll", "全て既定に戻す")
        wait_until(ed, "localStorage.getItem('bsnm_keymap')==='{}'", label="全て既定へ")
        t.eq((_row_kbd(ed, L)["text"], _row_kbd(ed, "再生 / 停止")["text"]), ("H", "Space"), "表示も既定へ")
        t.no_errors()


def _sheet_key(ed, sel, label):
    """画面に浮かぶショートカット一覧（早見表）sel の、説明が label の行のキーの文字（行が無ければ None）"""
    return ed.js(f"""(()=>{{const r=[...document.querySelectorAll('{sel} .mkrow')].find(r=>r.children[0].textContent==={json.dumps(label)});
      return r?r.children[1].textContent:null}})()""")


def test_prefs_shortcut_sheet_follows_remap(t):
    '''早見表（画面に浮かぶショートカット一覧）はショートカット編集の割り当てで表示する: NOTESの「直前ノーツ表示 切替」・共通の「1コマ進む」・NLEの「レーン ロック」を
    変えると、左上・右上・右列（NLE）の早見表のキーが変わる。「全て既定に戻す」で元へ。設定ファイル由来のキー名はHTMLとして解釈しない'''
    with prefs_page(t) as ed:
        before = (_sheet_key(ed, "#modeKeys", "直前ノーツ表示 切替"), _sheet_key(ed, "#commonKeys", "1コマ進む / 戻る"),
                  _sheet_key(ed, "#nodeKeys", "ロック/ソロ/ミュート"))
        t.eq(before, ("H", "→ ／ ←", "L / S / M"), "初期の早見表")
        open_prefs(ed)
        prefs_tab(ed, "keys")
        _remap(ed, "直前ノーツ表示 切替", "j")
        wait_until(ed, "Object.keys(JSON.parse(localStorage.getItem('bsnm_keymap')||'{}')).length===1", label="1件目の割り当て")
        _remap(ed, "1コマ進む", "ArrowUp")
        wait_until(ed, "Object.keys(JSON.parse(localStorage.getItem('bsnm_keymap')||'{}')).length===2", label="2件目の割り当て")
        _remap(ed, "レーン ロック", "k")
        wait_until(ed, "Object.keys(JSON.parse(localStorage.getItem('bsnm_keymap')||'{}')).length===3", label="3件目の割り当て")
        after = (_sheet_key(ed, "#modeKeys", "直前ノーツ表示 切替"), _sheet_key(ed, "#commonKeys", "1コマ進む / 戻る"),
                 _sheet_key(ed, "#nodeKeys", "ロック/ソロ/ミュート"))
        t.eq(after, ("J", "↑ ／ ←", "K / S / M"), "割り当てを変えると早見表もすぐ変わる")
        click_in_view(ed, "#keysResetAll", "全て既定に戻す")
        wait_until(ed, "localStorage.getItem('bsnm_keymap')==='{}'", label="全て既定へ")
        t.eq(_sheet_key(ed, "#modeKeys", "直前ノーツ表示 切替"), "H", "既定へ戻すと早見表も戻る")
        close_prefs(ed)
        # 設定ファイル（config/settings.json の bsnm_keymap）に細工したキー名が入っていても、文字として出すだけ
        ed.js("""localStorage.setItem('bsnm_keymap',JSON.stringify({auxPrev:{k:'<img src=x id=nlmInj>',c:false,a:false,s:false}}))""")
        wait_mirrored(ed, "bsnm_keymap")
        reload_keep(ed)
        t.eq(_sheet_key(ed, "#modeKeys", "直前ノーツ表示 切替"), "<img src=x id=nlmInj>", "キー名はそのままの文字で出る")
        t.eq(ed.js("!!document.getElementById('nlmInj')"), False, "HTMLとしては解釈されない")
        t.no_errors()


def _sheet(ed, sel):
    """早見表 sel の題名・たたんでいるか・本文が見えるか・画面上の矩形と、親ペインの矩形"""
    return ed.js(f"""(()=>{{const e=document.querySelector('{sel}'), r=e.getBoundingClientRect(), p=e.offsetParent.getBoundingClientRect();
      return {{title:e.querySelector('.mktitle').textContent, folded:e.classList.contains('keysFolded'),
        body:getComputedStyle(e.querySelector('.mkbody')).display!=='none', l:r.left, r:r.right, t:r.top, b:r.bottom, w:r.width, h:r.height,
        pl:p.left, pr:p.right, pt:p.top, pb:p.bottom}}}})()""")


def test_prefs_shortcut_sheet_title_and_fold(t):
    '''早見表の帯には何の一覧かの題名（環境設定の「ショートカット表示」の項目名）が出て、NOTES/LIGHTING・NLE/INFO の切り替えで変わる。
    「—」でたたむと題名とボタンだけの1行に縮み（右寄せの早見表は右端の位置のまま）、ひらくと元の大きさ。たたんだ状態は開き直しても残る。
    動かした早見表をペインの端の近くでひらいても、ペインの外へはみ出さない'''
    with prefs_page(t) as ed:
        t.eq([_sheet(ed, s)["title"] for s in ("#modeKeys", "#commonKeys", "#nodeKeys")], ["⌨ NOTES", "⌨ 標準操作", "⌨ NLE"], "題名")
        hover_3d(ed)
        ed.key("Tab")   # 3Dの上で Tab ＝ LIGHTING
        wait_until(ed, "document.querySelector('#modeKeys .mktitle').textContent==='⌨ LIGHTING'", label="LIGHTINGの題名")
        hover_3d(ed)
        ed.key("Tab")
        wait_until(ed, "document.querySelector('#modeKeys .mktitle').textContent==='⌨ NOTES'", label="NOTESへ戻る")
        to_info(ed)
        wait_until(ed, "document.querySelector('#nodeKeys .mktitle').textContent==='⌨ INFO'", label="INFOの題名")
        # たたむ（右上の標準操作＝右寄せ）
        open0 = _sheet(ed, "#commonKeys")
        t.ok(open0["body"] and not open0["folded"], "最初はひらいている")
        click_sel(ed, "#commonKeys .mkFold", "たたむ")
        f = _sheet(ed, "#commonKeys")
        t.ok(f["folded"] and not f["body"], "たたむと本文が消える")
        t.ok(f["w"] < 200 and f["h"] < 32, f"題名とボタンだけの1行に縮む: {f['w']:.0f}×{f['h']:.0f}（ひらいた時 {open0['w']:.0f}×{open0['h']:.0f}）")
        t.ok(abs(f["r"] - open0["r"]) < 1, "右寄せの早見表は右端の位置のまま（「—」がマウスの下に残る）")
        t.eq(f["title"], "⌨ 標準操作", "たたんでも題名は出ている")
        t.eq(ls_json(ed, "bsnm_keyfold"), {"commonKeys": 1}, "たたんだ状態の保存")
        # たたんだまま右下の角へ動かしてからひらく → ペインの中へ押し戻す
        ed.drag(f["l"] + 20, f["t"] + f["h"] / 2, f["pr"] - 4, f["pb"] - 4)
        moved = _sheet(ed, "#commonKeys")
        t.ok(moved["r"] > f["pr"] - 3 and moved["b"] > f["pb"] - 3, f"右下の角まで動いた: {moved}")
        click_sel(ed, "#commonKeys .mkFold", "ひらく")
        o = _sheet(ed, "#commonKeys")
        t.ok(o["body"] and abs(o["h"] - open0["h"]) < 2, "ひらくと元の大きさ")
        t.ok(o["l"] >= o["pl"] - 0.5 and o["r"] <= o["pr"] + 0.5 and o["t"] >= o["pt"] - 0.5 and o["b"] <= o["pb"] + 0.5,
             f"ペインの外へはみ出さない: {o}")
        # 開き直してもたたんだ状態が残る
        click_sel(ed, "#modeKeys .mkFold", "NOTESの早見表をたたむ")
        reload_keep(ed)   # bsnm_keyfold は config/settings.json へ写さない（settings-mirror.js の LOCAL_ONLY）＝localStorage に残る
        m = _sheet(ed, "#modeKeys")
        t.ok(m["folded"] and not m["body"] and m["w"] < 200, f"開き直してもたたんだまま: {m['w']:.0f}px")
        t.eq(m["title"], "⌨ NOTES", "開き直した後も題名")
        t.no_errors()


# ---------------------------------------------------------------- 初期化
def _wait_reloaded(ed, marker):
    """ページ自身が location.reload() した（印 window.<marker> が消え、起動が終わった）のを待つ。読み込み中のJS実行エラーは無視"""
    import time
    end = time.time() + 30
    while time.time() < end:
        try:
            if ed.js(f"window.{marker}===undefined&&document.readyState==='complete'&&!!window._dbgApp&&window._dbgApp.booted()&&!document.getElementById('bootCover')"):
                return
        except CdpError:
            pass
        time.sleep(0.1)
    raise AssertionError("初期化後のリロードが終わりません")


def test_prefs_reset_all(t):
    '''「初期設定に戻す」: 確認（環境設定を初回起動時の状態に戻す）の後、変えた設定・ショートカット・カメラ速度が全て初回起動時（settings.default.json）に戻り、config/settings.json も同じ内容になる'''
    with prefs_page(t) as ed:
        open_prefs(ed)
        prefs_tab(ed, "vol")
        prefs_set_number(ed, "volM", 20)
        prefs_tab(ed, "cam")
        prefs_set_number(ed, "rotSpd", 140)
        prefs_toggle(ed, "invert3DScroll")
        ed.js("(e=>{ e.value='snap'; e.dispatchEvent(new Event('change',{bubbles:true})); return 1; })(document.getElementById('wheel2dSel'))")
        t.eq(_checked(ed, "slideChk"), False, "準備: スクロールの滑りは切ってある（テストの既定 '0'）")
        prefs_tab(ed, "app")
        prefs_toggle(ed, "keysCommon")
        prefs_set_number(ed, "laneRatio", 3)
        ed.js("(e=>{e.value=150; e.dispatchEvent(new Event('input',{bubbles:true})); return 1})(document.getElementById('laneHSl'))")   # レーンの高さ（NLE の溝のスライダー）
        prefs_tab(ed, "keys")
        _remap(ed, "直前ノーツ表示 切替", "j")
        wait_until(ed, "!!localStorage.getItem('bsnm_keymap')", label="割り当ての保存")
        t.eq(ls_json(ed, "bsnm_vol")["m"], 20, "準備: 音量を変えた")
        wait_mirrored(ed, "bsnm_vol", "bsnm_camspd", "bsnm_kc", "bsnm_keymap", "bsnm_invert3dscroll", "bsnm_wheel2d", "bsnm_noteLanes", "bsnm_laneH")
        t.eq(json.loads(mirror_json(ed)["bsnm_vol"])["m"], 20, "準備: ミラーも変わっている")
        ed.js("window.__mk=1")
        n0 = len([e for e in ed._events if e.get("method") == "Page.javascriptDialogOpening"])
        click_in_view(ed, "#settingsReset", "初期設定に戻す")
        _wait_reloaded(ed, "__mk")
        dialogs = [e["params"]["message"] for e in ed._events if e.get("method") == "Page.javascriptDialogOpening"]
        t.ok(len(dialogs) > n0 and "初回起動時の状態に戻します" in dialogs[-1], f"確認が出た: {dialogs[-1:]}")
        store = {k: ls(ed, k) for k in ("bsnm_vol", "bsnm_camspd", "bsnm_kc", "bsnm_keymap", "bsnm_invert3dscroll", "bsnm_wheel2d", "bsnm_slide", "bsnm_lang", "bsnm_noteLanes", "bsnm_laneH")}
        t.eq(store, {"bsnm_vol": DEFAULTS["bsnm_vol"], "bsnm_camspd": None, "bsnm_kc": "1", "bsnm_keymap": None, "bsnm_invert3dscroll": None,
                     "bsnm_wheel2d": None, "bsnm_slide": None, "bsnm_lang": None, "bsnm_noteLanes": None, "bsnm_laneH": None}, "初回起動時の値へ戻る（初期値の無い項目は消える・言語は自動）")
        t.eq(mirror_json(ed), DEFAULTS, "config/settings.json も初期値と同じ内容")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=opMode]')", label="操作のモードも、もう一度聞く")
        ed.key("Escape")
        open_prefs(ed)
        t.eq((int(_val(ed, "volM")), _checked(ed, "keysCommon")), (100, True), "設定画面も初期値")
        t.eq(_val(ed, "wheel2dSel"), "view", "NLE のホイールの量も初めの値（見えている広さに合わせる）")
        t.eq((_checked(ed, "slideChk"), ed.js("window._dbgApp.slide().on")), (True, True), "スクロールを滑らかに動かすも初めの値（オン）")
        t.ok(ed.js("window._dbg.rt.camRotSpeed") == 1, "カメラ速度も等倍")
        t.eq(ed.js("(s=>[s.laneH,s.laneHL,document.getElementById('laneHSl').value])(window._dbgApp.nleScreen(0))"), [60, 50, "100"], "レーンの高さも 100%（NLE のスライダーの表示も）")
        t.eq((ed.js("window._dbgApp.nle().lanes"), _val(ed, "laneRatio")), ({"n": 2, "l": 1}, "2"), "レーンの本数も初めの 2:1")
        close_prefs(ed)   # 開いている間は裏のショートカットは動かない（test_prefs_keys.py）
        hover_3d(ed)
        ed.key("h")
        wait_until(ed, "window._dbgApp.aux().show===false", label="Hが既定の割り当てへ戻っている")
        t.no_errors()
