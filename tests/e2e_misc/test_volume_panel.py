"""個別の音量（2026-12-17・js/audio/volume-panel.js）: 右のフェーダーの上のボタンで開く小さなポップアップ（縦のスライダーが横に並ぶ）。
右のフェーダー（マスター）・ポップアップ・環境設定の「音量設定」の 3 か所が同じ値（volCfg）を見て、どこで変えても残りがすぐ合う。
入力は本物のマウス・キー。倍率は _dbgApp.vol()（マスター (m/100)²・曲 musicVolGain・ノーツ音 (n/100)²・メトロノーム (mt/100)²×1.2・打点の試聴 (on/100)²×0.9）。"""
import json

from misc_helpers import (center, click_sel, close_prefs, hover_3d, ls_json, mirror_json, open_fixture_ready, open_prefs, prefs_page, prefs_set_number,
                          prefs_tab, reload_keep, wait_mirrored, wait_until)
from e2e_helpers import place_at, state

OPEN = "document.getElementById('volPanel').style.display==='block'"
KEYS = ("m", "mu", "n", "mt", "on")   # on＝打点の試聴（打点の作業で足した 5 本目）


def _open(ed):
    click_sel(ed, "#volPanelBtn", "音量の調整のボタン")
    wait_until(ed, OPEN, label="個別の音量が開く")


def _shown(ed):
    """3 か所の表示 {fader, panel: {キー: [つまみ, 数字]}, prefs: 同じ}"""
    return ed.js("""(()=>{ const rows=(sel,num)=>Object.fromEntries([...document.querySelectorAll(sel)].map(r=>{ const i=r.querySelector('input[type=range]');
        return [i.dataset.vol,[+i.value,+r.querySelector(num).textContent]]; }));
      return {fader:+document.getElementById('vol').value, panel:rows('#volPanel .vpCol','.vpVal span'), prefs:rows('#volRows .slRow','.t span:last-of-type')}; })()""")


def _want(m, mu, n, mt, on):
    r = {k: [v, v] for k, v in zip(KEYS, (m, mu, n, mt, on))}
    return {"fader": m, "panel": r, "prefs": r}


def _rect(ed, sel):
    return ed.js(f"(r=>({{l:r.left,t:r.top,r:r.right,b:r.bottom}}))(document.querySelector({json.dumps(sel)}).getBoundingClientRect())")


def _drag_to(ed, sel, pct):
    """縦のスライダー（上が 100）のつまみを本物のドラッグで pct（%）の所へ（端の丸みの分があるので、値は動かした後に読む）"""
    v, r = ed.js(f"+document.querySelector({json.dumps(sel)}).value"), _rect(ed, sel)
    y = lambda p: r["b"] - 8 - (r["b"] - r["t"] - 16) * p / 100
    x = (r["l"] + r["r"]) / 2
    ed.drag(x, y(v), x, y(pct))
    return ed.js(f"+document.querySelector({json.dumps(sel)}).value")


def _gains_ok(t, ed, label):
    v = ed.js("window._dbgApp.vol()")
    c = v["cfg"]
    mu = (c["mu"] / 100) ** 2 * 0.35 if c["mu"] <= 50 else 0.0875 ** ((100 - c["mu"]) / 50)
    want = [(c["m"] / 100) ** 2, mu, (c["n"] / 100) ** 2, (c["mt"] / 100) ** 2 * 1.2, (c["on"] / 100) ** 2 * 0.9]
    got = [v["master"], v["music"], v["notes"], v["metro"], v["onset"]]
    t.ok(all(abs(a - b) < 1e-5 for a, b in zip(got, want)), f"{label}: 実際の倍率 {got}（期待 {want}）")


def _overlap(a, b):
    return min(a["r"], b["r"]) - max(a["l"], b["l"]) > 0.5 and min(a["b"], b["b"]) - max(a["t"], b["t"]) > 0.5


def test_volume_panel_rows_and_sync(t):
    '''右のフェーダーの上のボタンで個別の音量が開く（マスター・ミュージック・ノーツ音・メトロノーム・打点の試聴の縦のスライダー 5 本と、書き出す曲の音量は変わらない旨）。つまみを動かすとすぐ実際の音量に効いて保存され、
    右のフェーダー・環境設定とそろう。フェーダー・環境設定で変えた時も残りがそろう。開き直しても残る'''
    with prefs_page(t) as ed:
        t.eq(ed.js("document.getElementById('volPanelBtn').title"), "音量の調整", "ボタンのツールチップ")
        t.eq(ed.js(OPEN), False, "最初は閉じている")
        _open(ed)
        t.eq(ed.js("[...document.querySelectorAll('#volPanel .vpCol')].map(e=>[e.querySelector('.vpName').textContent,e.title])"),
             [["マスター", "マスター音量"], ["ミュージック", "ミュージック音量"], ["ノーツ音", "ノーツ音音量"], ["メトロノーム", "メトロノーム音量"], ["打点", "打点の試聴の音量"]],
             "縦のスライダーの下の短い名前と、ツールチップの名前（環境設定の「音量設定」と同じ名前・並び）")
        cols = ed.js("""[...document.querySelectorAll('#volPanel .vpCol')].map(c=>{ const r=s=>c.querySelector(s).getBoundingClientRect(), v=r('.vpVal'), f=r('input'), n=r('.vpName');
            return {x:f.left, tall:f.height>f.width*4, order:v.bottom<=f.top&&f.bottom<=n.top, top:f.top}; })""")
        t.ok(all(c["tall"] and c["order"] for c in cols), f"縦のスライダーで、上に数字・下に名前: {cols}")
        t.ok(all(a["x"] + 30 < b["x"] and abs(a["top"] - b["top"]) < 1 for a, b in zip(cols, cols[1:])), f"横に並び、高さがそろう: {cols}")
        t.eq(ed.js("(()=>{ const g=e=>{ const s=getComputedStyle(e); return [s.writingMode,s.direction,s.width,s.accentColor].join(); }; return g(document.querySelector('#volPanel input'))===g(document.getElementById('vol')); })()"),
             True, "右のフェーダーと同じ見た目")
        t.eq(ed.js("[...document.querySelectorAll('#volRows .slRow .t span:first-child')].map(e=>e.textContent)"),
             ["マスター音量", "ミュージック音量", "ノーツ音音量", "メトロノーム音量", "打点の試聴の音量"], "環境設定の行も同じ表から")
        t.ok("書き出す曲の音量は変わりません" in ed.js("document.getElementById('volPanel').innerText"), "聞こえ方だけが変わる旨")
        t.eq(_shown(ed), _want(100, 100, 100, 100, 100), "初めの値")
        # ポップアップで変える
        vals = {}
        for k, pct in (("mu", 80), ("n", 20), ("mt", 70), ("on", 40), ("m", 60)):
            vals[k] = _drag_to(ed, f"#volPanel input[data-vol={k}]", pct)
            t.ok(abs(vals[k] - pct) <= 3, f"{k} を {pct} の所へ: {vals[k]}")
            _gains_ok(t, ed, f"{k} を動かしてすぐ")
        t.eq(ls_json(ed, "bsnm_vol"), {k: vals[k] for k in KEYS}, "保存された値")
        t.eq(_shown(ed), _want(*(vals[k] for k in KEYS)), "右のフェーダー・ポップアップ・環境設定がそろう")
        t.eq(ed.js(OPEN), True, "動かしても閉じない")
        # 右のフェーダー（マスター）をキーで動かす
        ed.js("document.getElementById('vol').focus()")
        ed.key("ArrowDown")
        vals["m"] -= 1
        wait_until(ed, f"+document.getElementById('vol').value==={vals['m']}", label="フェーダーが 1 下がる")
        t.eq(_shown(ed), _want(*(vals[k] for k in KEYS)), "フェーダーで変えた時も 3 か所がそろう")
        _gains_ok(t, ed, "フェーダーで変えてすぐ")
        # 環境設定で変える（メニューを押す＝枠の外なのでポップアップは閉じる）
        open_prefs(ed)
        t.eq(ed.js(OPEN), False, "メニューを押すと閉じる")
        prefs_tab(ed, "vol")
        prefs_set_number(ed, "volMu", 35)
        vals["mu"] = 35
        close_prefs(ed)
        _open(ed)
        t.eq(_shown(ed), _want(*(vals[k] for k in KEYS)), "環境設定で変えた時も 3 か所がそろう")
        _gains_ok(t, ed, "環境設定で変えてすぐ")
        wait_mirrored(ed, "bsnm_vol")
        t.eq(json.loads(mirror_json(ed)["bsnm_vol"]), {k: vals[k] for k in KEYS}, "config/settings.json へのミラー")
        reload_keep(ed)
        t.eq(_shown(ed), _want(*(vals[k] for k in KEYS)), "開き直しても 3 か所とも同じ値")
        t.no_errors()


def test_volume_panel_close(t):
    '''個別の音量の閉じ方: もう一度ボタン・枠の外のクリック・Tab（画面の切り替え）・Esc。Esc はポップアップだけを閉じて、裏の Esc（LIGHTING を抜ける）は動かさない。
    上に確認の画面が出ている間の Esc は、その画面だけを閉じる'''
    ed = open_fixture_ready(t, "basic")
    _open(ed)
    t.eq(ed.js("document.getElementById('volPanelBtn').classList.contains('on')"), True, "開いている間はボタンが光る")
    r = _rect(ed, "#volPanel")
    ed.click(r["l"] + 30, r["b"] - 12)   # 枠の中（説明の行）
    t.eq(ed.js(OPEN), True, "枠の中を押しても閉じない")
    click_sel(ed, "#volPanelBtn")
    t.eq((ed.js(OPEN), ed.js("document.getElementById('volPanelBtn').classList.contains('on')")), (False, False), "もう一度ボタンで閉じる")
    _open(ed)
    hover_3d(ed)
    n0 = state(ed)["counts"]["notes"]
    p = center(ed, "#nodeColModeLabel .mlMain")
    ed.click(p["x"], p["y"] + 60)   # NLE の空き（枠の外）
    t.eq(ed.js(OPEN), False, "枠の外のクリックで閉じる")
    # Esc: LIGHTING で開いて Esc → ポップアップだけ閉じて LIGHTING のまま → もう一度 Esc で NOTES へ（前からの動き）
    hover_3d(ed); ed.key("Tab")
    wait_until(ed, "window._dbgApp.state().lightMode===true", label="LIGHTING へ")
    _open(ed)
    hover_3d(ed); ed.key("Escape")
    t.eq((ed.js(OPEN), state(ed)["lightMode"]), (False, True), "Esc はポップアップだけを閉じる")
    ed.key("Escape")
    wait_until(ed, "window._dbgApp.state().lightMode===false", label="閉じた後の Esc は前からの動き")
    # スライダーをキー操作できる状態（フォーカス）でも Esc で閉じる
    _open(ed)
    ed.js("document.querySelector('#volPanel input[data-vol=n]').focus()")
    ed.key("Escape")
    t.eq(ed.js(OPEN), False, "スライダーにフォーカスがあっても Esc で閉じる")
    # Tab（画面の切り替え）で閉じる
    _open(ed)
    hover_3d(ed); ed.key("Tab")
    wait_until(ed, "window._dbgApp.state().lightMode===true", label="Tab は画面の切り替え")
    t.eq(ed.js(OPEN), False, "Tab で閉じる")
    ed.key("Tab"); wait_until(ed, "window._dbgApp.state().lightMode===false", label="NOTES へ戻す")
    t.eq(state(ed)["counts"]["notes"], n0, "ここまでの操作でノーツは増えない")
    # 確認の画面が上に出ている時の Esc
    place_at(ed, 1, 1)
    wait_until(ed, "window._dbgApp.dirty().lamp===true", label="未保存")
    _open(ed)
    ed.key("o", ctrl=True)
    wait_until(ed, "!!document.getElementById('dirtyDlg')", label="未保存の確認")
    ed.key("Escape")
    wait_until(ed, "!document.getElementById('dirtyDlgBg')", label="確認が閉じる")
    t.eq(ed.js(OPEN), True, "確認の画面の Esc ではポップアップは閉じない")
    ed.key("Escape")
    t.eq(ed.js(OPEN), False, "次の Esc で閉じる")
    t.no_errors()


def test_volume_panel_while_playing(t):
    '''開いたまま再生・停止（Space）ができる: ボタンを押した後・つまみをドラッグした後も Space が効き（入力中として止まらない・ポップアップは閉じない）、再生しながら変えた値がすぐ効く。
    右のフェーダーをドラッグした後の Space も効く'''
    ed = open_fixture_ready(t, "basic")
    playing = "document.getElementById('play').textContent==='⏸'"
    _open(ed)
    ed.key(" ")
    wait_until(ed, playing, label="開いたまま Space で再生")
    t.eq(ed.js(OPEN), True, "Space でポップアップは閉じない（ボタンが押されない）")
    v = _drag_to(ed, "#volPanel input[data-vol=mu]", 90)
    t.ok(abs(v - 90) <= 3, f"再生しながら動かす: {v}")
    _gains_ok(t, ed, "再生しながら動かしてすぐ")
    t.eq(ed.js(playing), True, "動かしても再生は続く")
    ed.key(" ")
    wait_until(ed, f"!({playing})", label="つまみを離した後の Space で停止")
    t.eq((ed.js(OPEN), ed.js("+document.querySelector('#volPanel input[data-vol=mu]').value")), (True, v), "値も枠もそのまま")
    # 右のフェーダー（縦・上が 100）
    r = _rect(ed, "#vol")
    x = (r["l"] + r["r"]) / 2
    ed.drag(x, r["t"] + 9, x, (r["t"] + r["b"]) / 2)
    m = ed.js("window._dbgApp.vol().cfg.m")
    t.ok(40 <= m <= 60, f"右のフェーダーを真ん中へ: {m}")
    t.eq(ed.js(OPEN), False, "右のフェーダーは枠の外＝閉じる")
    ed.key(" ")
    wait_until(ed, playing, label="フェーダーを離した後の Space で再生")
    ed.key(" ")
    wait_until(ed, f"!({playing})", label="停止")
    t.no_errors()


def test_volume_panel_layout(t):
    '''ボタンは右のフェーダーの上にあり、フェーダー・メーター・dB の表示・難易度の上の道具の列（「未保存有り」のランプ・BPM など）と重ならず、ランプは画面の中に見える。開いた枠は画面の中に収まって
    ボタンを隠さず、名前が切れない（1600×980・1280×720・表示倍率 125%・150% の 1280×720＝1024×576・853×480・UI文字サイズ 150%・英語でも。音量がもう 1 本増えて 6 本になっても）'''
    ed = open_fixture_ready(t, "basic")
    try:
        for lang, zoom in (("ja", "1"), ("ja", "1.5"), ("en", "1"), ("en", "1.5")):
            ed.js(f"localStorage.setItem('bsnm_lang','{lang}'); localStorage.setItem('bsnm_uiscale','{zoom}'); true")
            wait_mirrored(ed, "bsnm_lang", "bsnm_uiscale")
            reload_keep(ed)
            # 音量が 1 本増えた時も崩れないか（一番長い名前の列を足して見る）
            ed.js("(()=>{ const c=document.querySelector('#volPanel .vpCols').lastElementChild.cloneNode(true); c.querySelector('input').dataset.vol='x'; document.querySelector('#volPanel .vpCols').appendChild(c); })()")
            for w, h in ((1600, 980), (1280, 720), (1024, 576), (853, 480)):
                label = f"{lang}・文字 {zoom}・{w}×{h}"
                ed.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
                ed.wait(0.3)
                b = _rect(ed, "#volPanelBtn")
                t.ok(b["r"] - b["l"] > 20 and b["b"] - b["t"] > 16 and b["r"] <= w and b["b"] <= h, f"{label}: ボタンが見える {b}")
                t.ok(b["b"] <= _rect(ed, "#vmDb")["t"] and b["b"] <= _rect(ed, "#vol")["t"], f"{label}: ボタンは dB とフェーダーの上")
                for sel in ("#vol", "#vmcv", "#vmDb", "#diffTools", "#musicBar"):
                    t.ok(not _overlap(b, _rect(ed, sel)), f"{label}: ボタンが {sel} に重ならない")
                # 道具の列は右（音量の列）へも左（NLE の見出し）へもはみ出さない。未保存のランプはいつも見える
                box, lamp, head = _rect(ed, "#vmcol"), _rect(ed, "#dirtyLamp"), _rect(ed, "#nodeColModeLabel")
                items = ed.js("[...document.querySelectorAll('#diffTools>*')].filter(e=>e.offsetWidth).map(e=>{ const r=e.getBoundingClientRect(); return [e.id||e.className,r.left,r.right]; })")
                t.eq([x for x in items if x[2] > box["l"] + 0.5 or x[1] < head["r"] - 0.5], [], f"{label}: 道具の列がはみ出さない")
                t.ok(lamp["r"] - lamp["l"] > 40, f"{label}: 未保存のランプが見える {lamp}")
                t.ok((lambda r: r["b"] - r["t"])(_rect(ed, "#vol")) > 100, f"{label}: フェーダーの長さが残る")
                _open(ed)
                p = _rect(ed, "#volPanel")
                t.ok(p["l"] >= 0 and p["t"] >= 0 and p["r"] <= w and p["b"] <= h, f"{label}: 枠が画面に収まる {p}")
                t.ok(not _overlap(p, b), f"{label}: 枠がボタンを隠さない")
                cut = ed.js("[...document.querySelectorAll('#volPanel .vpName')].filter(e=>e.scrollWidth>e.clientWidth+1||e.offsetHeight>20).map(e=>e.textContent)")
                t.eq(cut, [], f"{label}: 名前が切れない・折り返さない")
                click_sel(ed, "#volPanelBtn")
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=1600, height=980, deviceScaleFactor=1, mobile=False)
    t.no_errors()
