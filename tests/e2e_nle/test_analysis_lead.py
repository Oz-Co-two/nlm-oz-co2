"""テンポの確認の画面の無音追加の内わけ（2026-12-17・js/analysis/song-analysis.js の leadBox・計算は js/analysis/lead-in.js）:
① 拍に合わせる分（自動）＋ ② さらに足す無音（選んだ時だけ・音が始まるまでの秒数で選ぶ）＝ 合計。

解析の応答は偽物（analysis_helpers の ana_mock）。見本の提案は BPM 128（1拍 468.75 ms）・無音追加 265 ms・候補B 500 ms、素材 basic.wav は頭から鳴る曲。"""
from analysis_helpers import (TEMPO, TEMPO_SAME, ana, ana_calls, ana_mock, click_sel, dialog_buttons, dialog_choose, dialog_lines, run_analysis,
                              start_from_menu, wait_band, wait_tempo_dialog)
from e2e_helpers import wait_until
from nle_helpers import nle_mouse, open_nle, set_field, undo

DLG = "#dirtyDlg.anaTempo"
SHIFT = "⚠ 譜面がもうあります。②を足すと、足した拍の分だけ、置いてあるノーツ・ライトと曲がずれます"
# 頭に無音 silent 秒を置いた 12 秒の曲（1 拍ごとの短い音）を作り、MEDIA から Music へ入れるのと同じ経路で取り込む
_LOAD_JS = """(async()=>{ const sr=22050, n=Math.round(sr*(%S%+12)), x=new Int16Array(n), s0=Math.round(sr*%S%);
  for(let k=0;k*0.46875<12;k++) for(let i=0;i<2000;i++){ const j=s0+Math.round(k*0.46875*sr)+i; if(j<n) x[j]=12000*Math.exp(-i/600)*Math.sin(i*0.3+0.5); }
  const b=new ArrayBuffer(44+n*2), v=new DataView(b), w=(o,s)=>{ for(let i=0;i<s.length;i++) v.setUint8(o+i,s.charCodeAt(i)); };
  w(0,'RIFF'); v.setUint32(4,36+n*2,true); w(8,'WAVEfmt '); v.setUint32(16,16,true); v.setUint16(20,1,true); v.setUint16(22,1,true); v.setUint32(24,sr,true);
  v.setUint32(28,sr*2,true); v.setUint16(32,2,true); v.setUint16(34,16,true); w(36,'data'); v.setUint32(40,n*2,true); new Int16Array(b,44).set(x);
  const file=new File([b],'made.wav',{type:'audio/wav'});
  return await window._dbg.rt.loadSongFromItem({isMusic:true,name:'x',songFh:{getFile:async()=>file},info:{_beatsPerMinute:120}},0); })()"""


def _open(t, silent=0.0):
    """譜面の無い新しいプロジェクトに、頭に無音のある曲だけを入れる"""
    ed = open_nle(t)
    t.ok(ed.js(_LOAD_JS.replace("%S%", str(silent))), "曲を取り込む")
    wait_until(ed, "window._dbgApp.analysis().startBtn", label="［曲を解析］が出る")
    return ed


def _bpm_lead(ed):
    return ed.js("[window._dbgApp.state().BPM,window._dbgApp.prev().leadInMs]")


def _box(ed):
    """内わけの表: on＝②のチェック・sel／own／dis／bad＝長さの選び・head＝列の名前・s1／s2／sum／snd＝各行の数字（提案, 候補B）・near／note／warn＝説明の行（出ていなければ ''）"""
    return ed.js(f"""(b=>{{ if(!b) return null; const q=s=>b.querySelector(s), tx=s=>{{ const e=q(s); return e&&e.checkVisibility()?e.textContent:''; }}, row=k=>[...b.querySelectorAll('tr.at'+k+' td[data-c]')].map(e=>e.textContent);
      return {{on:q('#anaLeadOn').checked, sel:q('input[type=radio]:checked').value, dis:[...b.querySelectorAll('input[type=radio],#anaLeadOwn')].every(i=>i.disabled),
        own:q('#anaLeadOwn').value, bad:q('#anaLeadOwn').classList.contains('bad'), head:[...b.querySelectorAll('tr.atHd th')].map(e=>e.textContent).slice(1),
        s1:row('S1'), s2:row('S2'), sum:row('Sum'), snd:row('Snd'), near:tx('.atNear div'), note:tx('.atLeadNote'), warn:tx('.atWarn')}}; }})(document.querySelector('{DLG} .atLead'))""")


def _nums(ed):
    """①・②・合計・最初の音まで の数字だけ。合計が上の提案の行と同じ・①＋②＝合計 も確かめる"""
    b = _box(ed)
    n = [[int(x.replace(" ms", "")) for x in b[k]] for k in ("s1", "s2", "sum")]
    assert all(a + c == d for a, c, d in zip(*n)), f"①＋②＝合計: {b}"
    assert _prop(ed).endswith(f"無音追加 {n[2][0]} ms"), f"提案の行は合計と同じ: {_prop(ed)} / {b['sum']}"
    return b["s1"], b["s2"], b["sum"], b["snd"]


def _prop(ed):
    return ed.js(f"document.querySelector('{DLG} .atProp').textContent")


def _ask(ed, **kw):
    """解析を始めてテンポの確認の画面を出す"""
    ana_mock(ed, **kw)
    start_from_menu(ed)
    wait_tempo_dialog(ed)


def _own(ed, text):
    click_sel(ed, "#anaLeadOwn")
    ed.key("a", ctrl=True)
    ed.call("Input.insertText", text=text)


def _finish(ed, v):
    dialog_choose(ed, v)
    wait_band(ed)


def test_lead_off_is_default(t):
    '''内わけの表: ① 拍に合わせる（必ず入る）・② さらに無音を足す（初めはオフ＝+0 ms・長さの選びは押せない）・合計＝①。適用すると今までと同じ 1 拍未満の値（265 ms）'''
    ed = _open(t, 0.305)
    _ask(ed)
    t.eq(_box(ed), {"on": False, "sel": "rec", "dis": True, "own": "3", "bad": False, "head": ["提案", "候補B"],
                    "s1": ["265 ms", "500 ms"], "s2": ["+0 ms", "+0 ms"], "sum": ["265 ms", "500 ms"], "snd": ["約 0.56 秒", "約 0.80 秒"],
                    "near": "", "note": "拍がずれないよう、1 拍単位で足します", "warn": ""}, "初めの形")
    t.eq(_prop(ed), "提案: BPM 128 ／ 無音追加 265 ms", "提案は今と同じ")
    ls = ed.js(f"[...document.querySelector('{DLG}').children].map(e=>e.className.split(' ').pop())")
    k = ls.index("atLead")
    t.ok(k == 3 and "atWarn" not in ls[:k] and ls.index("atWarn") < len(ls) - 1 - ls[::-1].index("atNote"), f"内わけは、提案・今の設定のすぐ下。注意（⚠）はその後、細かい説明は最後: {ls}")
    _finish(ed, "a")
    t.eq(_bpm_lead(ed), [128, 265], "今と同じ値")
    t.no_errors()


def test_lead_choices_apply(t):
    '''②を選ぶと、選んだ秒数「以上」になる一番少ない拍を足す: 2 秒（推奨・初めの選び）＝4 拍・1.5 秒（最低）＝2 拍・自分で決める 5 秒＝10 拍。
    選び直すと②と合計の数字だけがその場で変わり（①は同じ）、上の提案の行は合計と同じ。適用した値で構成を解析し（やり直しにならない）、Ctrl+Z 2 回で元の値に戻る'''
    ed = _open(t, 0.305)
    _ask(ed)
    top0 = ed.js(f"document.querySelector('{DLG} .atSum').getBoundingClientRect().top")
    click_sel(ed, "#anaLeadOn")
    t.eq(_nums(ed), (["265 ms", "500 ms"], ["+1875 ms", "+1406 ms"], ["2140 ms", "1906 ms"], ["約 2.44 秒", "約 2.21 秒"]), "2 秒以上")
    t.eq((_box(ed)["note"], _box(ed)["warn"]), ("拍がずれないよう、1 拍単位で足します（提案 4 拍分・候補B 3 拍分）", ""), "足した拍の数・譜面が無ければ、ずれる注意は出ない")
    t.ok(abs(ed.js(f"document.querySelector('{DLG} .atSum').getBoundingClientRect().top") - top0) < 1, "チェックを付けても行の場所は動かない")
    t.ok("どちらが拍の頭かは自動では決められないので、両方を聞いて合う方を選んでください（提案 2140 ms ／ 候補B 1906 ms）" in dialog_lines(ed), "裏拍の説明の値も合計と同じ")
    click_sel(ed, f"{DLG} input[name=anaLeadSel][value=min]")
    t.eq(_nums(ed), (["265 ms", "500 ms"], ["+938 ms", "+937 ms"], ["1203 ms", "1437 ms"], ["約 1.50 秒", "約 1.74 秒"]), "1.5 秒以上")
    _own(ed, "5")
    t.eq((_box(ed)["sel"], _nums(ed)), ("own", (["265 ms", "500 ms"], ["+4688 ms", "+4219 ms"], ["4953 ms", "4719 ms"], ["約 5.25 秒", "約 5.02 秒"])),
         "秒数の欄を押すと「自分で決める」になり、打つとすぐ変わる")
    click_sel(ed, "#anaLeadOn")
    t.eq((_nums(ed)[1:3], _box(ed)["dis"]), ((["+0 ms", "+0 ms"], ["265 ms", "500 ms"]), True), "チェックを外すと合計＝①")
    click_sel(ed, "#anaLeadOn")
    _finish(ed, "a")
    t.eq(_bpm_lead(ed), [128, 4953], "合計の値がそのまま入る")
    g = ana_calls(ed, "structure")
    t.eq((len(g), g[0]["body"]["grid"]["leadMs"], ana(ed)["stale"]), (1, 4953, False), "構成の解析はその値で 1 回だけ（「解析し直して」にならない）")
    nle_mouse(ed)
    undo(ed)
    wait_until(ed, "!window._dbgApp.analysis().shown", label="Undo で帯が消える")
    undo(ed)
    wait_until(ed, "window._dbgApp.state().BPM===120", label="もう一度の Undo")
    t.eq(_bpm_lead(ed), [120, 0], "BPM と無音追加が元に戻る")
    t.no_errors()


def test_lead_no_candidate_b(t):
    '''候補B が無い結果では、数字の列は 1 つだけ（足す拍の数にも名前を付けない）'''
    ed = _open(t, 0.305)
    _ask(ed, tempo={k: v for k, v in TEMPO.items() if k != "alt_lead_ms"})
    click_sel(ed, "#anaLeadOn")
    b = _box(ed)
    t.eq((b["head"], _nums(ed)[2], b["note"], [x["v"] for x in dialog_buttons(ed)]), (["提案"], ["2140 ms"], "拍がずれないよう、1 拍単位で足します（4 拍分）", ["a", "none"]), "列は 1 つ")
    ed.key("Escape")
    wait_band(ed)
    t.no_errors()


def test_lead_candidate_b_and_memory(t):
    '''候補B（半拍ずらし）にも効く。選んだ長さと自分で決めた秒数は次の回まで覚える（開き直しても）が、チェックは毎回オフから'''
    ed = _open(t, 0.305)
    _ask(ed)
    click_sel(ed, "#anaLeadOn")
    _own(ed, "２．５")   # 全角でもよい
    t.eq([x[1] for x in _nums(ed)], ["500 ms", "+1875 ms", "2375 ms", "約 2.67 秒"], "候補B")
    _finish(ed, "b")
    t.eq(_bpm_lead(ed), [128, 2375], "候補Bに拍を足した値")
    t.eq(ed.js("[localStorage.getItem('bsnm_leadSel'),localStorage.getItem('bsnm_leadOwn')]"), ["own", "2.5"], "覚える物")
    ed.reload(clear_storage=False)
    ed.js(_LOAD_JS.replace("%S%", "0.305"))
    wait_until(ed, "window._dbgApp.analysis().startBtn", label="［曲を解析］が出る")
    _ask(ed)
    b = _box(ed)
    t.eq((b["on"], b["sel"], b["own"], _prop(ed)), (False, "own", "2.5", "提案: BPM 128 ／ 無音追加 265 ms"), "選びは残り、チェックはオフ")
    ed.js("localStorage.setItem('bsnm_leadSel','x');localStorage.setItem('bsnm_leadOwn','-4');true")
    dialog_choose(ed, "none")
    wait_band(ed)
    _ask(ed)
    b = _box(ed)
    t.eq((b["sel"], b["own"]), ("rec", "3"), "おかしな設定は初期値に")
    t.no_errors()


def test_lead_own_invalid(t):
    '''自分で決める欄は、数でない値・0・負・30 より大きい値を受けない: 欄が赤くなり、範囲を知らせ、適用のボタンは押せない（チェックを外せば押せる）。
    欄の Enter・Space で適用されない。キーボードの Space でチェックを変えられる'''
    ed = _open(t, 0.305)
    _ask(ed)
    ed.js("document.getElementById('anaLeadOn').focus();true")
    ed.key(" ")
    t.eq(_box(ed)["on"], True, "Space でチェックが付く")
    for bad in ("", "abc", "0", "-2", "31", "1e2"):
        _own(ed, bad) if bad else (_own(ed, "1"), ed.key("Backspace"))
        b = _box(ed)
        t.eq((b["bad"], b["warn"], [x["dis"] for x in dialog_buttons(ed)]), (True, "0 より大きく 30 以下の秒数を入れてください", [True, True, False]), f"{bad!r} は受けない")
        t.eq((b["s1"][0], b["s2"][0], b["sum"][0], b["snd"][0], _prop(ed)), ("265 ms", "—", "—", "—", "提案: BPM 128 ／ 無音追加 — ms"), "合計は出さない（上の提案の行も同じ）")
    t.eq(ed.js("localStorage.getItem('bsnm_leadOwn')"), "1", "おかしな値は覚えない（途中で打った 1 まで）")
    _own(ed, "30")
    t.eq((_box(ed)["bad"], dialog_buttons(ed)[0]["dis"]), (False, False), "30 は受ける")
    _own(ed, "x")
    ed.key("Enter")
    ed.wait(0.2)
    t.ok(ed.js(f"!!document.querySelector('{DLG}')"), "Enter では何も押さない")
    click_sel(ed, "#anaLeadOn")
    t.eq(([x["dis"] for x in dialog_buttons(ed)], _prop(ed)), ([False, False, False], "提案: BPM 128 ／ 無音追加 265 ms"), "チェックを外せば今までどおり")
    ed.key("Escape")
    wait_band(ed)
    t.eq(_bpm_lead(ed), [120, 0], "Esc＝適用しない")
    t.no_errors()


def test_lead_song_already_silent(t):
    '''もともと頭に 2.6 秒の無音がある曲には足さない（ファイルの頭からではなく、最初の音までで数える）。足りない長さを選んだ時だけ足す'''
    ed = _open(t, 2.605)
    _ask(ed)
    t.eq(_box(ed)["snd"][0], "約 2.87 秒", "今の提案のままの秒")
    click_sel(ed, "#anaLeadOn")
    t.eq((_nums(ed)[1:3], _box(ed)["note"]), ((["+0 ms", "+0 ms"], ["265 ms", "500 ms"]), "もう足りているので、足しません"), "足さない")
    _own(ed, "3")
    t.eq(_prop(ed), "提案: BPM 128 ／ 無音追加 734 ms", "3 秒には 1 拍だけ足す")
    _finish(ed, "a")
    t.eq(_bpm_lead(ed), [128, 734], "適用")
    t.no_errors()


def test_lead_with_chart(t):
    '''譜面がある時: チェックは同じくオフから。付けて拍を足すと、置いてあるノーツ・ライトと曲がずれる事を知らせる。
    提案は、同じ拍の位置のうち今の無音追加に一番近い値（今 2000 ms なら 265 ms ではなく 2140 ms）'''
    ed = open_nle(t, "basic")
    _ask(ed)
    t.eq((_box(ed)["on"], _prop(ed)), (False, "提案: BPM 128 ／ 無音追加 265 ms"), "今の無音追加が 0 なら 265 ms")
    click_sel(ed, "#anaLeadOn")
    t.eq((_box(ed)["warn"], _box(ed)["near"]), (SHIFT, ""), "ずれる知らせ")
    dialog_choose(ed, "none")
    wait_band(ed)
    set_field(ed, "leadInField", 2000)
    wait_until(ed, "window._dbgApp.prev().leadInMs===2000", label="無音追加 2000 ms")
    _ask(ed)
    t.eq(_prop(ed), "提案: BPM 128 ／ 無音追加 2140 ms", "今の 2000 ms に一番近い値")
    b = _box(ed)
    t.eq((b["s1"], b["sum"], b["near"]), (["2140 ms", "1906 ms"], ["2140 ms", "1906 ms"], "推定は 265 ms。置いてあるノーツ・ライトと曲がずれないよう、今の無音追加に一番近い、同じ拍の位置にしています"), "①の数字と、その説明")
    click_sel(ed, "#anaLeadOn")
    b = _box(ed)
    t.eq((b["s2"], b["sum"], b["note"], b["warn"]), (["+0 ms", "+469 ms"], ["2140 ms", "2375 ms"], "拍がずれないよう、1 拍単位で足します（提案 0 拍分・候補B 1 拍分）", SHIFT),
         "提案はもう足りていて、候補Bだけ 1 拍足す（その時も、ずれる事を知らせる）")
    click_sel(ed, "#anaLeadOn")
    _finish(ed, "b")
    t.eq(_bpm_lead(ed), [128, 1906], "候補Bも今の値に一番近い値")
    t.no_errors()


def test_lead_whole_beats_count_as_same(t):
    '''無音を確保した後に解析し直しても、拍の整数倍の違いは「今と同じ」＝確認の画面は出ず、値も変わらない（譜面が無い時も・ある時も）。
    画面が出なかった時は、帯の「⋯」→「テンポの推定結果…」から同じ選びを使える（適用すると目盛りが変わる＝構成は解析し直し）'''
    ed = _open(t, 0.305)
    _ask(ed)
    click_sel(ed, "#anaLeadOn")
    _finish(ed, "a")
    t.eq(_bpm_lead(ed), [128, 2140], "2 秒以上")
    run_analysis(ed, choice=None)
    t.eq((_bpm_lead(ed), ana(ed)["dialog"]), ([128, 2140], False), "解析し直しても聞かれず、そのまま")
    t.eq(ed.js("window._dbgApp.analysis().stale"), False, "目盛りも同じ")
    # 推定と今の値が同じで画面が出なかった時
    ed = _open(t, 0.305)
    ana_mock(ed, tempo=TEMPO_SAME)
    start_from_menu(ed)
    wait_band(ed)
    t.eq(_bpm_lead(ed), [120, 0], "推定が今と同じ＝画面は出ない（これまでと同じ）")
    click_sel(ed, "#anaMenuBtn")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent==='テンポの推定結果…').click();true")
    wait_tempo_dialog(ed)
    t.eq(dialog_buttons(ed)[0], {"v": "a", "text": "提案を適用（今の設定）", "dis": True, "pri": False}, "オフのままなら今の設定と同じ")
    click_sel(ed, "#anaLeadOn")
    t.eq((dialog_buttons(ed)[0], _prop(ed)), ({"v": "a", "text": "提案を適用", "dis": False, "pri": True}, "提案: BPM 120 ／ 無音追加 2000 ms"), "付けると適用できる（500 ms × 4 拍）")
    dialog_choose(ed, "a")
    wait_until(ed, "window._dbgApp.analysis().stale", label="目盛りが変わった＝解析し直し")
    t.eq(_bpm_lead(ed), [120, 2000], "適用した値")
    t.no_errors()


def test_lead_layout(t):
    '''崩れないこと: 狭く低い窓（720×560）・文字サイズ 150%・英語で、数字の列が折り返さず枠からはみ出さない・①②合計の数字が右で揃う・適用のボタンはいつも見えている'''
    ed = open_nle(t, "basic")
    measure = f"""(d=>{{ const b=d.querySelector('.atLead'), R=e=>e.getBoundingClientRect(), dr=R(d), br=R(b);
      const cell=[...b.querySelectorAll('td[data-c]')], right=k=>[...new Set(cell.filter(e=>e.dataset.c===k).map(e=>Math.round(R(e).right)))];
      const bt=[...d.querySelectorAll('.ddBtns button')].map(R);
      return {{over:[d.scrollWidth-d.clientWidth, b.scrollWidth-b.clientWidth], inWin:dr.left>=0&&dr.right<=innerWidth&&dr.top>=0&&dr.bottom<=innerHeight,
        wrap:cell.filter(e=>{{ const r=document.createRange(); r.selectNodeContents(e); return r.getClientRects().length>1; }}).length, right:[right('a').length,right('b').length],
        kids:[...b.querySelectorAll('th,td,label,input,.atLeadLn>span')].filter(e=>{{ const r=R(e); return r.width&&(r.right>br.right+0.5||r.left<br.left-0.5); }}).map(e=>e.textContent).slice(0,3),
        btns:bt.every(r=>r.top>=dr.top&&r.bottom<=dr.bottom+0.5&&r.bottom<=innerHeight), scroll:d.scrollHeight>d.clientHeight}}; }})(document.querySelector('{DLG}'))"""
    try:
        for lang, scale, size in (("ja", "1", (720, 560)), ("en", "1", (720, 560)), ("ja", "1.5", (1067, 653)), ("en", "1.5", (1600, 980))):
            ed.call("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=1, mobile=False)
            ed.js(f"localStorage.setItem('bsnm_lang','{lang}');localStorage.setItem('bsnm_uiscale','{scale}');true")
            wait_until(ed, "fetch('config/settings.json?v='+Date.now(),{cache:'no-store'}).then(r=>r.json()).then(o=>['bsnm_lang','bsnm_uiscale'].every(k=>o[k]===localStorage.getItem(k)))", label="設定が書かれる")
            ed.reload("basic", clear_storage=False)
            t.eq(ed.js("[getComputedStyle(document.getElementById('menubar')).zoom,document.documentElement.lang||localStorage.getItem('bsnm_lang')]")[0], scale, "（前提）文字サイズの設定が効いている")
            ana_mock(ed)
            ed.js("document.querySelector('.mbMenu button[data-act=analyze]').click();true")
            wait_tempo_dialog(ed)
            ed.js("document.getElementById('anaLeadOn').click();document.querySelector('input[name=anaLeadSel][value=own]').click();true")
            m = ed.js(measure)
            ok = m["over"] == [0, 0] and m["inWin"] and m["wrap"] == 0 and m["right"] == [1, 1] and m["kids"] == [] and m["btns"]
            t.ok(ok, f"{lang}・文字 {scale}・窓 {size}: {m}")
            if size[1] < 600:
                t.ok(m["scroll"], "低い窓では中身だけが縦に送られる")
            dialog_choose(ed, "none")
            wait_band(ed)
    finally:
        ed.call("Emulation.setDeviceMetricsOverride", width=ed.width, height=ed.height, deviceScaleFactor=1, mobile=False)   # cdp.py の start と同じ大きさへ戻す
    t.no_errors()
