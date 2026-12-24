"""英語表示の訳し漏れ検出（test_english_ui.py 用）。

ページに見張りを仕込み、画面に出た日本語を集める:
- 見えている要素の文字・ツールチップ（title）・入力欄の薄い説明（placeholder）
- キャンバスに描いた文字（fillText / strokeText。NLE のクリップの「〇小節」など）
- 画面下部のメッセージや一時的な通知（追加・書き換えられた文字を MutationObserver で拾う）
- confirm / prompt / alert の文面
「日本語」は ひらがな・カタカナ（中黒「・」は除く）・漢字。全角の記号（①（）／＋など）は数えない。
"""
import json

from backup_helpers import bak_mock, bak_recover, bak_unmock, place_dialog   # tests/_lib
from tail_helpers import open_tail, press as tail_press, set_slider, type_sec
from misc_helpers import click_sel, close_prefs, file_menu, open_prefs, prefs_tab, wait_until
from e2e_helpers import media_lib_load, media_lib_sample_extra, media_lib_mock, node_col_to, show_lane, SAMPLE_DETAILS

# 英語表示でも日本語のまま出してよいもの（言語の選択肢そのもの）
ALLOW = ("日本語", "言語 / Language")

SCAN_JS = r"""
(()=>{ if(window.__jp) return true;
  const JP=/[぀-ゟ゠-ヺー-ヿ㐀-䶿一-鿿]/;
  const ALLOW=new Set(%ALLOW%);
  const found=new Map();   // 文字 → どこで見たか
  const add=(s,where)=>{ s=String(s||'').trim(); if(!s||!JP.test(s)||ALLOW.has(s)) return; if(!found.has(s)) found.set(s,where); };
  const vis=el=>{ if(!el||!el.getClientRects) return false; if(!el.getClientRects().length) return false;
    const cs=getComputedStyle(el); return cs.visibility!=='hidden'&&cs.display!=='none'&&+cs.opacity>0; };
  const pathOf=el=>{ const p=[]; for(let e=el;e&&e.nodeType===1&&p.length<4;e=e.parentElement) p.unshift(e.id?'#'+e.id:(e.tagName.toLowerCase()+(e.classList[0]?'.'+e.classList[0]:''))); return p.join('>'); };
  // data-i18n-skip＝利用者・パックのデータ（言語パックの窓の言語の名前「日本語」・作者など。言語の名前はその言語の字のまま）
  const skip=el=>!!(el&&el.closest&&el.closest('script,style,#langSel,noscript,[data-i18n-skip]'));
  const textOf=nd=>{ if(!nd.querySelector||!nd.querySelector('[data-i18n-skip]')) return nd.innerText||'';
    const c=nd.cloneNode(true); c.querySelectorAll('[data-i18n-skip]').forEach(e=>e.remove()); return c.textContent||''; };
  function scan(step){
    const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
    for(let n=w.nextNode();n;n=w.nextNode()){ const el=n.parentElement; if(!el||skip(el)||!vis(el)) continue; add(n.nodeValue,step+' 文字 '+pathOf(el)); }
    for(const el of document.body.querySelectorAll('[title],[placeholder],[aria-label]')){ if(skip(el)||!vis(el)) continue;
      for(const a of ['title','placeholder','aria-label']) if(el.hasAttribute(a)) add(el.getAttribute(a),step+' '+a+' '+pathOf(el)); }
    for(const el of document.body.querySelectorAll('option')){ const s=el.closest('select'); if(s&&!skip(s)&&vis(s)) add(el.textContent,step+' option '+pathOf(s)); }
  }
  for(const fn of ['fillText','strokeText']){ const o=CanvasRenderingContext2D.prototype[fn];
    CanvasRenderingContext2D.prototype[fn]=function(txt,...a){ try{ add(txt,'キャンバス '+(this.canvas&&(this.canvas.id||this.canvas.className)||'')); }catch(_){} return o.call(this,txt,...a); }; }
  new MutationObserver(ms=>{ for(const m of ms){
      if(m.type==='characterData'){ const el=m.target.parentElement; if(el&&!skip(el)) add(m.target.nodeValue,'変化 '+pathOf(el)); continue; }
      for(const nd of m.addedNodes){ if(nd.nodeType===3){ const el=nd.parentElement; if(el&&!skip(el)) add(nd.nodeValue,'変化 '+pathOf(el)); }
        else if(nd.nodeType===1&&!skip(nd)) add(textOf(nd),'追加 '+pathOf(nd)); } } })
    .observe(document.body,{subtree:true,childList:true,characterData:true});
  for(const fn of ['confirm','prompt','alert']){ const o=window[fn]; window[fn]=function(msg,...a){ add(msg,fn); return fn==='confirm'?false:(fn==='prompt'?null:undefined); }; }
  window.__jp={ scan, found:()=>[...found.entries()], clear:()=>found.clear() };
  return true; })()
""".replace("%ALLOW%", json.dumps(list(ALLOW), ensure_ascii=False))


def start_english(t, fixture="basic"):
    """英語表示（環境設定の言語＝English）で開き直し、素材を読み込んで見張りを仕込む"""
    from nlmtest import LIGHT_RENDER_JS
    ed = t.fresh()
    ed.js("localStorage.setItem('bsnm_lang','en');true")
    ed.wait(0.6)   # 環境設定のミラー（config/settings.json）へ書き戻されるのを待つ
    ed.reload(clear_storage=False)
    ed.js(LIGHT_RENDER_JS)
    wait_until(ed, "!document.getElementById('bootCover')", label="起動中の覆いが外れる")
    wait_until(ed, "document.getElementById('mFileBtn').textContent.trim()==='File'", label="英語表示で起動")
    if fixture:
        ed.load_fixture(fixture)
    ed.js(SCAN_JS)
    return ed


def take_errors(ed, part):
    """console.error のうち part を含むもの（想定どおりのエラー表示）を取り除く。t.no_errors() で誤検知しないため"""
    ed.wait(0.05)
    keep = []
    for e in ed._events:
        p = e.get("params", {})
        if e.get("method") == "Runtime.consoleAPICalled" and p.get("type") == "error" and \
                any(part in str(a.get("value", "")) for a in p.get("args", [])):
            continue
        keep.append(e)
    ed._events[:] = keep


def scan(ed, step):
    ed.wait(0.25)
    ed.js(f"window.__jp.scan({json.dumps(step, ensure_ascii=False)})")


def found(ed):
    return ed.js("window.__jp.found()")


def nle(ed, beat=None):
    return ed.js(f"window._dbgApp.nleScreen({'null' if beat is None else beat})")


def tab_over(ed, x, y):
    ed.move(x, y); ed.wait(0.2); ed.key("Tab"); ed.wait(0.6)


def hide_menu(ed):
    ed.key("Escape"); ed.wait(0.2)
    ed.js("(()=>{const m=document.getElementById('ctxmenu'); if(m) m.style.display='none'; return 1})()")


def right_click(ed, x, y, step):
    ed.click(x, y, button="right"); ed.wait(0.4)
    scan(ed, step)
    hide_menu(ed)


def edit_only_switch_xy(ed, track):
    """NLE のノーツのレーン track の溝の2段目にある単独編集の帯（帯全体が押せる）のスイッチのあたり"""
    b = next(b for b in nle(ed)["eo"] if b["t"] == track)
    return b["x"] + 14, b["y"] + b["h"] / 2


def edit_only_tour(ed):
    """単独編集（2026-10-19）: 溝のスイッチ（文字はキャンバス・ツールチップ）・3Dの隅の表示・他のレーンのノーツをクリックした時の帯。最後にオフへ戻す"""
    objs = [o for o in ed.js("window._dbgApp.objScreen()") if o["kind"] == "note" and o["inView"]]
    if not objs:
        return
    o = max(objs, key=lambda o: o["sy"])   # 手前のノーツ（帯に重ならない所）
    x, y = edit_only_switch_xy(ed, 1 if o["tr"] != 1 else 0)
    ed.click(x, y)
    wait_until(ed, "document.getElementById('eoInd').classList.contains('on')", label="単独編集の隅の表示")
    ed.move(x + 20, y); ed.wait(0.3); scan(ed, "単独編集のスイッチ（ツールチップ）・隅の表示")
    ed.move(o["sx"], o["sy"]); ed.wait(0.15); ed.click(o["sx"], o["sy"])
    wait_until(ed, "document.getElementById('eoBand').classList.contains('on')", label="単独編集の帯")
    scan(ed, "単独編集の帯（他のレーンのノーツをクリック）")
    ed.js("(()=>{const b=document.querySelector('#eoBand .eoOff'); if(b) b.click(); return 1})()"); ed.wait(0.3)


def link_tour(ed):
    """リンクしたクリップ（2026-10-19）: 親を選ぶ画面・🔗の数（キャンバス）・リンクしたクリップの右クリック・分割できない帯・難易度間コピーの確認の画面"""
    cs = ed.js("window._dbgApp.nle().clips.filter(c=>c.lk==='n')")
    if not cs:
        return
    c0 = cs[0]
    show_lane(ed, "n", c0["track"])   # 素材 basic のクリップは一番下の Notes 1＝スクロールしないと見えない（最後に戻す）
    def at(beat, tr):   # レーンの本体（表示窓の下に半分隠れたレーンでも見えている所）
        g = nle(ed, beat)
        v1 = ed.js("window._dbgApp.nle().vp.n[1]")
        return g["x"], min(g["notes"][tr] + g["laneH"] * 0.7, v1 - 3)
    g0 = nle(ed)
    ed.move(g0["left"] + g0["gut"] + 4, g0["marker"] - 4); ed.key("a"); ed.wait(0.2)
    ed.click(*at(c0["beat"] + c0["len"] / 2, c0["track"])); ed.wait(0.2)
    ed.key("c", ctrl=True); ed.key("v", ctrl=True); ed.wait(0.3)
    to = c0["beat"] + c0["len"]
    x, y = at(to, c0["track"]); ed.move(x, y); ed.wait(0.3); ed.click(x, y); ed.wait(0.4)   # 貼った直後は貼った物だけが選ばれている
    ed.click(*at(c0["beat"] + c0["len"] / 2, c0["track"]), shift=True); ed.wait(0.2)   # 元も足す
    ed.move(g0["left"] + g0["gut"] + 4, g0["marker"] - 4); ed.wait(0.1)
    ed.key("k")
    wait_until(ed, "!!document.querySelector('#dirtyDlg[data-lk]')", label="リンクの親を選ぶ画面")
    scan(ed, "リンクの親を選ぶ画面")
    click_sel(ed, "#dirtyDlg .ddBtns button.pri", "リンクする")
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.link).length===2", label="リンク")
    scan(ed, "リンクした NLE（🔗の数）")
    right_click(ed, *at(to + 1, c0["track"]), "リンクした子のクリップの右クリック")
    ed.click(*at(to + 1, c0["track"])); ed.wait(0.2)
    ed.move(*at(to + 2, c0["track"])); ed.wait(0.2); ed.key("c"); ed.wait(0.3)
    scan(ed, "リンク中は分割できない帯")
    ed.js("(e=>{ if(e) e.classList.remove('on'); return 1; })(document.getElementById('lkBand'))")
    for _ in range(2):   # 直前にメニューを使っていると、同じボタンの1回目は「閉じる」扱い（トグル）になる
        click_sel(ed, "#diffBar .dfSeg.on", "選択中の難易度"); ed.wait(0.4)
        if ed.js("document.getElementById('ctxmenu').style.display==='block'"):
            break
    ed.js("(b=>{ b.click(); return 1; })(document.querySelector('#ctxmenu > button'))"); ed.wait(0.3)
    ed.js("(b=>{ if(b) b.click(); return 1; })(document.querySelector('#ctxmenu .ctxsub button'))"); ed.wait(0.4)
    if ed.js("!!document.querySelector('#dirtyDlg[data-lk=copy]')"):
        scan(ed, "難易度間コピーの確認の画面")
        click_sel(ed, "#dirtyDlg .ddBtns button:not(.pri)", "キャンセル"); ed.wait(0.3)
    hide_menu(ed)
    show_lane(ed, "n", 0)


def asset_tour(ed):
    """アセット（2026-12-17）: 一覧（ツールチップ）・カードの右クリック・削除の確認・詳細表示・NLE へ持っていった時の絵・カタログの右クリック・読み直した知らせ・
    条件で隠れている時と1つも無い時の案内・保存の知らせ（MEDIA／PREVIEW／検索で隠れる時）"""
    from asset_helpers import asset_hold, asset_load, asset_release, asset_samples
    asset_load(ed, asset_samples(en=True))
    ed.js("document.querySelectorAll('#libList .libCat')[1].click(); true"); ed.wait(0.4); scan(ed, "アセットの一覧")
    c = ed.js("(r=>({x:r.left+r.width/2,y:r.top+r.height/2}))(document.querySelector('#libGrid .libItem.clip').getBoundingClientRect())")
    ed.click(c["x"], c["y"], button="right"); ed.wait(0.3); scan(ed, "アセットの右クリック")
    ed.js("document.querySelector('#ctxmenu > button:last-child').click(); true")
    wait_until(ed, "!!document.getElementById('dirtyDlg')", label="削除の確認"); scan(ed, "アセットの削除の確認"); ed.key("Escape"); ed.wait(0.2)
    asset_hold(ed, "Alternating", 2, "n", 0); scan(ed, "アセットを NLE へ（置く前の絵）"); asset_release(ed)
    click_sel(ed, "#libViewSeg button[data-view=detail]", "詳細表示"); ed.wait(0.4); scan(ed, "アセットの詳細表示")
    click_sel(ed, "#libViewSeg button[data-view=grid]", "グリッド表示"); ed.wait(0.3)
    click_sel(ed, "#libSearch", "検索欄"); ed.call("Input.insertText", text="zzz"); wait_until(ed, "window._dbgApp.assets().empty", label="隠れている時の案内"); scan(ed, "アセットが検索で隠れている時")
    cs = ed.js("window._dbgApp.nle().clips.filter(c=>c.lk==='n')")

    def save():   # クリップの右クリック「アセットへ保存」
        show_lane(ed, "n", cs[0]["track"])
        g, v1 = nle(ed, cs[0]["beat"] + 1), ed.js("window._dbgApp.nle().vp.n[1]")
        ed.click(g["x"], min(g["notes"][cs[0]["track"]] + g["laneH"] * 0.7, v1 - 3), button="right"); ed.wait(0.3)
        ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent.includes('Save to assets')).click(); true")
    if cs:   # 保存の知らせ（今は検索で隠れている）→［見る］
        save()
        wait_until(ed, "!!document.querySelector('#errToast .etBtn')", label="保存の知らせ"); scan(ed, "アセットの保存の知らせ（隠れている時）")
        click_sel(ed, "#errToast .etBtn", "見る"); ed.wait(0.4); scan(ed, "アセットの保存の知らせ［見る］の後")
        tab_over(ed, 280, 300)
        save()
        wait_until(ed, "!!document.querySelector('#errToast .etBtn')", label="保存の知らせ"); scan(ed, "アセットの保存の知らせ（PREVIEW の時）")
        click_sel(ed, "#errToast .etBtn", "見る"); ed.wait(0.6)
    click_sel(ed, "#libFiltBtn", "フィルター"); ed.wait(0.3)
    ed.js("(i=>{ i.value='5'; i.dispatchEvent(new Event('input')); return 1; })(document.querySelector('#libFiltPanel .lfRow[data-k=stars] .lfLo'))")
    click_sel(ed, "#libFiltPanel .lfClose", "フィルターを閉じる")
    wait_until(ed, "window._dbgApp.assets().empty", label="条件で隠れている時の案内"); scan(ed, "アセットが条件で隠れている時")
    click_sel(ed, "#libEmpty .leBtn", "条件を解除する"); ed.wait(0.3)
    asset_load(ed, []); wait_until(ed, "window._dbgApp.assets().empty", label="0個の案内"); scan(ed, "アセットが1つも無い時")
    p = ed.js("(r=>({x:r.left+40,y:r.top+r.height/2}))(document.querySelectorAll('#libList .libCat')[1].getBoundingClientRect())")
    ed.click(p["x"], p["y"], button="right"); ed.wait(0.3); scan(ed, "アセットのカタログの右クリック")
    ed.js("document.querySelector('#ctxmenu > button:last-child').click(); true"); ed.wait(0.4); scan(ed, "アセットを読み直した知らせ")
    ed.js("document.querySelectorAll('#libList .libCat')[0].click(); true"); ed.wait(0.2)


def tour(ed):
    """主な画面・メニュー・パネルを順に開いて scan する"""
    g = nle(ed)
    scan(ed, "起動直後")
    # 左上: MEDIA → PREVIEW → REPLAY → MEDIA、右上: NLE → 打点 → INFO（見出しの名前を押して直接）、下: NOTES ⇄ LIGHTING
    # REPLAY はここでは素材 basic（曲名が空）＝「曲名がありません」の文。一覧・再生は最後の replay_tour（応答は偽物）
    tab_over(ed, 280, 300); scan(ed, "PREVIEW"); tab_over(ed, 280, 300); scan(ed, "REPLAY"); tab_over(ed, 280, 300); scan(ed, "MEDIA")
    asset_tour(ed)
    # MEDIA の記録したライブラリ（2026-10-12）: グリッド・詳細表示（全部の列）・列のメニュー・絞り込みのパネル
    media_lib_load(ed, extra=media_lib_sample_extra(), covers=1, details=SAMPLE_DETAILS); scan(ed, "MEDIA ライブラリ")   # 全曲データは取得済み（出どころの表示・🔍）
    click_sel(ed, "#libViewSeg button[data-view=detail]", "詳細表示"); ed.wait(0.4); scan(ed, "MEDIA 詳細表示")
    # 🔍（全曲データに無い曲）の確認・★のまとめての計算（右クリックのメニュー・計算中の帯）。応答は差し替え（ネット・プラグインへ出ない）
    media_lib_mock(ed, rate="async b=>{ while(!window.__rateGo) await new Promise(r=>setTimeout(r,50)); return {ok:false,error:'run'}; }")
    ed.js("(t=>{ t.scrollLeft=t.querySelector('.ltH[data-col=uploaded]').offsetLeft-120; return 1; })(document.getElementById('libTable'))"); ed.wait(0.3)
    scan(ed, "MEDIA 詳細表示（🔍）")
    click_sel(ed, "#libTable .ltLook", "🔍"); wait_until(ed, "!!document.getElementById('dirtyDlg')", label="🔍 の確認"); scan(ed, "MEDIA 🔍 の確認")
    click_sel(ed, "#dirtyDlg button:not(.pri)", "やめる"); ed.wait(0.3)
    r0 = ed.js("(()=>{ const e=[...document.querySelectorAll('#libTable .ltRow')].find(e=>e._i===0), r=e.getBoundingClientRect(), t=document.getElementById('libTable').getBoundingClientRect();"
               " return {x:t.left+60,y:r.top+r.height/2}; })()")
    ed.click(r0["x"], r0["y"], button="right"); ed.wait(0.4); scan(ed, "MEDIA 行の右クリック")
    ed.js("[...document.querySelectorAll('#ctxmenu > button')].find(b=>b.textContent.includes('filtered rows')||b.textContent.includes('絞り込んだ行')).click();true")
    wait_until(ed, "!!window._dbgApp.libOnline().rate.bar", label="★の計算中の帯"); scan(ed, "MEDIA ★の計算中")
    click_sel(ed, "#libRateStop", "中止"); ed.wait(0.2); scan(ed, "MEDIA ★の計算を中止中")
    ed.js("window.__rateGo=true"); wait_until(ed, "!window._dbgApp.libOnline().rate.running", label="★の計算の終わり"); scan(ed, "MEDIA ★の計算の終わり")
    ed.js("(t=>{ t.scrollLeft=0; return 1; })(document.getElementById('libTable'))")
    hx = ed.js("(r=>({x:r.left+r.width/2,y:r.top+r.height/2}))(document.querySelector('#libTable .ltH[data-col=name]').getBoundingClientRect())")
    ed.click(hx["x"], hx["y"], button="right"); ed.wait(0.3); scan(ed, "MEDIA 列のメニュー")
    ed.js("[...document.querySelectorAll('#libColMenu input')].forEach(c=>{ if(!c.checked) c.click(); }); true"); ed.wait(0.3)   # 隠れている列も出してセル・ツールチップを点検
    scan(ed, "MEDIA 詳細表示（全部の列）")
    ed.js("document.querySelector('#libColMenu .lcmReset').click(); true"); ed.key("Escape"); ed.wait(0.2)
    # 詳細表示の文字の大きさ（スライダーのツールチップ）・フィルター（条件の数の丸）・検索欄の ×（2026-10-12）
    ed.js("document.getElementById('libSize').value=16; document.getElementById('libSize').dispatchEvent(new Event('input')); true"); ed.wait(0.3)
    scan(ed, "MEDIA 詳細表示（文字の大きさ）")
    click_sel(ed, "#libFiltBtn", "フィルター"); ed.wait(0.4); scan(ed, "MEDIA フィルター")
    ed.js("(i=>{ i.value='5'; i.dispatchEvent(new Event('input')); return 1; })(document.querySelector('#libFiltPanel .lfRow[data-k=stars] .lfLo'))"); ed.wait(0.3)
    scan(ed, "MEDIA フィルター（条件の数の丸）")
    click_sel(ed, "#libFiltPanel .lfClose", "フィルターを閉じる"); ed.wait(0.2)
    click_sel(ed, "#libSearch", "検索欄"); ed.call("Input.insertText", text="a"); ed.wait(0.4); scan(ed, "MEDIA 検索欄（×）")
    click_sel(ed, "#libSearchX", "検索を消す"); click_sel(ed, "#libFiltClear", "解除"); ed.wait(0.3)
    click_sel(ed, "#libViewSeg button[data-view=grid]", "グリッド表示"); ed.wait(0.3)
    node_col_to(ed, "info"); ed.wait(0.6); scan(ed, "INFO")
    node_col_to(ed, "nle"); ed.wait(0.6); scan(ed, "NLE")
    ed.move(960, 820); ed.wait(0.2); ed.key("Tab"); ed.wait(0.8); scan(ed, "LIGHTING")
    for k, code, vk in (("w", "KeyW", 87), ("c", "KeyC", 67)):
        ed.move(960, 820); ed.wait(0.2)
        ed.call("Input.dispatchKeyEvent", type="keyDown", key=k, code=code, text=k, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)
        ed.wait(0.5); scan(ed, f"LIGHTING {k}パイ")
        ed.call("Input.dispatchKeyEvent", type="keyUp", key=k, code=code, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk); ed.wait(0.3)
    ed.move(960, 820); ed.key("Tab"); ed.wait(0.8)
    for k, code, vk in (("w", "KeyW", 87), (",", "Comma", 188)):
        ed.move(960, 820); ed.wait(0.2)
        ed.call("Input.dispatchKeyEvent", type="keyDown", key=k, code=code, text=k, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)
        ed.wait(0.5); scan(ed, f"NOTES {k}パイ")
        ed.call("Input.dispatchKeyEvent", type="keyUp", key=k, code=code, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk); ed.wait(0.3)
    # 配置色のパレット
    click_sel(ed, "#tbColSw", "配置色"); ed.wait(0.5); scan(ed, "カラーパレット"); ed.key("Escape"); ed.click(1700, 1000); ed.wait(0.3)
    # ツールバーのスナップ・ノーツの向きの一覧と、環境（ステージ）の一覧（もう一度押すと閉じる）。
    # 点検の名前は文字で書く（tests/coverage_map.json から名前で指す＝rules が scan(ed, "…") を文字で探す）
    click_sel(ed, "#tbSnapBtn", "スナップ"); ed.wait(0.4); scan(ed, "スナップの一覧"); click_sel(ed, "#tbSnapBtn", "スナップ"); ed.wait(0.3)
    click_sel(ed, "#tbModeNote", "ノーツの向き"); ed.wait(0.4); scan(ed, "ノーツの向きの一覧"); click_sel(ed, "#tbModeNote", "ノーツの向き"); ed.wait(0.3)
    click_sel(ed, "#sqEnvBtn", "環境"); ed.wait(0.4); scan(ed, "環境（ステージ）の一覧"); click_sel(ed, "#sqEnvBtn", "環境"); ed.wait(0.3)
    click_sel(ed, "#volPanelBtn", "音量の調整"); ed.wait(0.4); scan(ed, "個別の音量"); click_sel(ed, "#volPanelBtn", "音量の調整"); ed.wait(0.2)   # 右のフェーダーの上のボタン（2026-12-17）
    # 再生速度のスライダーの説明（遅くした時・REPLAY とつないで動かせない時。2026-12-21）
    ed.js("(e=>{ e.value=50; e.dispatchEvent(new Event('input',{bubbles:true})); return 1; })(document.getElementById('speedSl'))"); scan(ed, "再生速度 50%")
    ed.js("window._dbg.rt.rpSetLink({play(){},pause(){},seek(){},state(){ return {t:0,playing:false,hold:false}; }});true"); scan(ed, "再生速度: REPLAY とつないでいる間")
    ed.js("window._dbg.rt.rpSetLink(null); (e=>{ e.value=100; e.dispatchEvent(new Event('input',{bubbles:true})); })(document.getElementById('speedSl'));true")
    # 曲の終わりを詰める（2026-12-21）: 溝のボタン・画面（注意の文がそろう所まで）・詰めた後のボタンと、もう詰めてある時の画面
    ed.js("""(()=>{ const rt=window._dbg.rt, L=JSON.parse(rt.dumpDomain('light')); window.__tailL=JSON.stringify(L); L.lightEvents.push({beat:25,et:1,i:5,f:1,_tr:0,raw:null},{beat:26,et:1,i:5,f:1,_tr:0,raw:null}); rt.restoreDomain('light',JSON.stringify(L)); return 1; })()""")
    open_tail(ed); ed.wait(0.2); scan(ed, "曲の終わりを詰める 画面")
    set_slider(ed, "stAfter", 2); set_slider(ed, "stFadeSl", 5); ed.js("document.getElementById('stAud').click();true"); ed.wait(0.2); scan(ed, "曲の終わりを詰める 画面（注意）")
    type_sec(ed, "x", enter=False); scan(ed, "曲の終わりを詰める 画面（読めない字）"); type_sec(ed, "0:10"); tail_press(ed, "ok"); ed.wait(0.5); scan(ed, "曲の終わりを詰めた後")
    open_tail(ed); ed.wait(0.2); scan(ed, "曲の終わりを詰める 画面（もう詰めてある時）"); tail_press(ed, "restore"); ed.wait(0.4)
    ed.js("window._dbg.rt.restoreDomain('light',window.__tailL);true")
    # メニューバーの全部のメニュー（2026-10-29 から6つ）・「NLM について」
    for head, name in (("#mFileBtn", "ファイル"), ("#mMapBtn", "譜面作り"), ("#mCheckBtn", "確かめる"), ("#mReviewBtn", "審査"), ("#mbSettings", "環境設定"),
                       ("#mHelpBtn", "ヘルプ")):
        click_sel(ed, head, name); ed.wait(0.4); scan(ed, f"{name}のメニュー"); ed.key("Escape"); ed.wait(0.3)
    click_sel(ed, "#mHelpBtn", "ヘルプ"); ed.wait(0.3); click_sel(ed, ".mbMenu button[data-act=about]", "NLM について")
    wait_until(ed, "[...document.querySelectorAll('#dirtyDlg[data-dlg=about] .abPlVer')].every(e=>e.textContent!=='…')", label="NLM について")
    scan(ed, "NLM について"); ed.key("Escape"); ed.wait(0.3)
    # プロジェクトの控え（「バックアップから開く…」・控えが無い時・落ちた後の「バックアップから戻しますか」）と、置き場所の注意（2026-12-17）
    bak_mock(ed); file_menu(ed, "openbackup"); wait_until(ed, "!!document.querySelector('.bkList tr.on')", label="バックアップから開く"); ed.wait(0.2)
    scan(ed, "バックアップから開く"); ed.key("Escape"); ed.wait(0.2)
    bak_mock(ed, empty=True); file_menu(ed, "openbackup"); wait_until(ed, "!!document.querySelector('.bkEmpty')", label="控えが無い時"); ed.wait(0.2)
    scan(ed, "バックアップから開く（控えが無い時）"); ed.key("Escape"); ed.wait(0.2)
    bak_recover(ed); wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=bakRecover]')", label="バックアップから戻しますか"); ed.wait(0.2)
    scan(ed, "落ちた後の控えの問い合わせ"); ed.key("Escape"); ed.wait(0.2)
    place_dialog(ed); wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=savePlace]')", label="置き場所の注意"); ed.wait(0.2)
    scan(ed, "プロジェクトの置き場所の注意"); ed.key("Escape"); ed.wait(0.2)
    place_dialog(ed, after=True); wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=savePlace]')", label="置き場所の注意（書き出しの後）"); ed.wait(0.2)
    scan(ed, "プロジェクトの置き場所の注意（書き出しの後）"); ed.key("Escape"); ed.wait(0.2)
    cm_tour(ed)
    # 環境設定の全タブ（控えの合計は偽物のまま＝「控えはまだありません」でなく数が出る）
    bak_mock(ed)
    open_prefs(ed)
    for tab in ("app", "vol", "preview", "cam", "keys", "media"):
        prefs_tab(ed, tab); scan(ed, f"環境設定 {tab}")
    prefs_tab(ed, "app")
    ed.js("(e=>{e.value='0';e.dispatchEvent(new Event('change'));})(document.getElementById('bakAuto'))"); scan(ed, "環境設定 app（自動の控えがオフ）")
    ed.js("(e=>{e.value='2';e.dispatchEvent(new Event('change'));})(document.getElementById('bakAuto'))")
    # 環境設定の「言語」の［言語パック…］の窓（一覧の「日本語」は言語の名前＝ALLOW）
    prefs_tab(ed, "app"); click_sel(ed, "#langPackBtn", "言語パック…")
    wait_until(ed, "(window._dbgApp.lang().dlg||{}).list", label="言語パックの窓"); scan(ed, "言語パックの窓")
    ed.key("Escape"); wait_until(ed, "!document.querySelector('#dirtyDlg[data-dlg=langpack]')", label="言語パックの窓を閉じる")
    # 控えの偽物は先に外す（bak_unmock は fetch を控えの偽物を入れる前の物へ戻す＝後から入れた部品の偽物 sep_mock まで外れ、打点モードの点検が本物のサーバーへ行く）
    bak_unmock(ed)
    from sepui_helpers import sep_tour   # 環境設定の［打点の解析の部品…］→ 曲をパートに分ける部品を入れる画面の段（2026-12-13・状態は偽物）
    sep_tour(ed, scan)
    close_prefs(ed)
    # NLE の右クリック: クリップ・空き・レーンの左端・Music・テンポの帯・マーカーの帯（Ctrl+E で1つ置く）
    g = nle(ed, 4)
    ed.move(g["x"], g["notes"][0] + g["laneH"] * 0.7); ed.wait(0.2); ed.key("e", ctrl=True); ed.wait(0.4)
    clips = ed.js("window._dbgApp.nle().clips.filter(c=>c.lk==='n')")
    if clips:
        c0 = clips[0]; show_lane(ed, "n", c0["track"]); gc = nle(ed, c0["beat"] + 0.5)
        right_click(ed, gc["x"], gc["notes"][c0["track"]] + gc["laneH"] * 0.3, "クリップの右クリック")
    show_lane(ed, "n", 0)
    g = nle(ed, 40)
    right_click(ed, g["x"], g["notes"][0] + g["laneH"] * 0.5, "空きの右クリック")
    right_click(ed, g["left"] + 20, g["notes"][0] + 6, "レーン左端の右クリック")   # 溝のレーン名の所（溝の 2〜11px は左のスクロールバー）
    right_click(ed, g["x"], g["tempo"] + 7, "テンポの帯の右クリック")
    g4 = nle(ed, 4)
    right_click(ed, g4["x"] + 2, g4["marker"] + 6, "マーカーの右クリック")
    mus = ed.js("window._dbgApp.musicScreen?window._dbgApp.musicScreen(2):null")
    if mus:
        right_click(ed, mus["x"], mus["top"] + mus["h"] / 2, "Musicの右クリック")
    edit_only_tour(ed)
    # 未保存の時の3択（上で Ctrl+E で置いたマーカーで未保存）: ファイル→新規 → Esc（キャンセル）
    wait_until(ed, "window._dbgApp.dirty().lamp===true", label="未保存")
    click_sel(ed, "#mFileBtn", "ファイル"); ed.wait(0.3); click_sel(ed, ".mbMenu button[data-act=new]", "新規")
    wait_until(ed, "!!document.getElementById('dirtyDlg')", label="未保存の3択"); scan(ed, "未保存の3択")
    ed.key("Escape"); wait_until(ed, "!document.getElementById('dirtyDlg')", label="3択を閉じる")
    # 難易度のメニュー（選択中のボタンをもう一度）
    click_sel(ed, "#diffBar .dfSeg.on", "選択中の難易度"); ed.wait(0.4); scan(ed, "難易度のメニュー"); hide_menu(ed)
    link_tour(ed)   # 難易度のメニューを使うので、上の点検の後に
    # 譜面チェック（2つのタブ）・自動ライティング・難易度を測る
    click_sel(ed, "#mCheckBtn", "確かめる"); ed.wait(0.3); click_sel(ed, ".mbMenu button[data-act=mapcheck]", "譜面チェック")
    wait_until(ed, "!!document.querySelector('#mcPanel .mcSum, #mcPanel .mcOk')", label="譜面チェックの結果")
    scan(ed, "譜面チェック")
    # 別の難易度の結果の拍 → 切り替えの確認（Esc でやめる）。ここまでの巡回で中身のある難易度は Hard だけ＝空の Expert を開いて Hard の拍を押す
    from e2e_helpers import switch_diff
    hard = ed.js("window._dbgApp.state().diff")
    switch_diff(ed, "Expert")
    oc = wait_until(ed, "(()=>{const d=[...document.querySelectorAll('#mcPanel details.mcSec')].find(x=>!x.open&&x.querySelector('.mcBeat'));"
                        "if(!d)return null;d.open=true;const c=d.querySelector('.mcBeat');c.scrollIntoView({block:'center'});return c.dataset.ref})()",
                    label="閉じた別の難易度の結果の拍")
    scan(ed, "譜面チェック（別の難易度の結果）")
    click_sel(ed, f"#mcPanel .mcBeat[data-ref='{oc}']", "別の難易度の拍")
    wait_until(ed, "!!document.getElementById('dirtyDlg')", label="難易度の切り替えの確認"); scan(ed, "譜面チェック: 難易度の切り替えの確認")
    ed.key("Escape"); wait_until(ed, "!document.getElementById('dirtyDlg')", label="切り替えの確認を閉じる")
    switch_diff(ed, hard.replace("Standard.dat", ""))
    click_sel(ed, "#mcPanel .mcTab[data-tab=bl]", "BL評価リスト"); ed.wait(0.6); scan(ed, "BL評価リスト")
    click_sel(ed, "#mcPanel .mcTab[data-tab=mc]", "BS Map Check"); click_sel(ed, "#mcPanel .mcClose", "閉じる"); ed.wait(0.3)
    from automodder_helpers import am_tour   # 譜面チェックの AutoModder のタブ（未導入・取り込みの説明・結果。応答は偽物）
    am_tour(ed, scan)
    click_sel(ed, "#mMapBtn", "譜面作り"); ed.wait(0.3); click_sel(ed, ".mbMenu button[data-act=autolight]", "自動ライティング")
    wait_until(ed, "!!document.getElementById('dirtyDlg')", label="自動ライティングの確認"); scan(ed, "自動ライティングの確認")
    ed.key("Escape"); ed.wait(0.3)
    ed.js("(()=>{const b=document.querySelector('#dirtyDlg button:not(.pri)'); if(b) b.click(); return 1})()"); ed.wait(0.3)
    click_sel(ed, "#mCheckBtn", "確かめる"); ed.wait(0.3); click_sel(ed, ".mbMenu button[data-act=rating]", "難易度を測る")
    wait_until(ed, "!!document.querySelector('#rtPanel .rtTable, #rtPanel .rtIntro, #rtPanel .rtErr')", label="難易度を測る")
    scan(ed, "難易度を測る")
    ed.js("(()=>{const b=document.querySelector('#rtPanel .rtClose, #rtPanel .mcClose'); if(b) b.click(); return 1})()"); ed.wait(0.3)
    # INFO: カバー画像の補正の確認・書き出し（出力フォルダ未設定＝足りない物の一覧が出る）
    node_col_to(ed, "info"); ed.wait(0.6)
    cover_fit_tour(ed)
    ed.js("(()=>{const b=document.getElementById('iExport'); if(b) b.click(); return 1})()"); ed.wait(0.8)
    scan(ed, "INFO 書き出し")
    take_errors(ed, "Cannot export: missing")   # 想定どおりのエラー表示（showErr は console.error も出す）
    ed.move(1200, 300); ed.key("Tab"); ed.wait(0.6)
    # 曲の解析（2026-10-19）: 解析中の帯・テンポの画面・帯・右クリック・⋯・ツールチップ・目盛りが変わった知らせ（応答は偽物）
    from analysis_helpers import analysis_tour
    analysis_tour(ed, scan)
    from onset_helpers import onset_tour   # 打点モード（2026-12-13）: データ無し・部品が無い時の案内・ライン・ツールチップ・右クリック（応答は偽物）
    onset_tour(ed, scan)
    from review_helpers import review_tour   # 審査の指摘（2026-10-27）: 読み込みの確認・一覧・飛んだ知らせ・書き出し・貼り付け・消すの確認
    review_tour(ed, scan)
    import_tour(ed)
    from plugin_update_helpers import plugin_update_tour   # 本体とプラグインの更新の知らせ（2026-10-28）: 知らせ・更新した通知・まとめ（応答は偽物）
    plugin_update_tour(ed, scan)
    # REPLAY の窓（2026-11-22）: 一覧・再生・ズームの案内・Standard 以外の知らせ・空の一覧・フォルダが無い（応答と窓は偽物）。
    # 素材 basic に英語の曲名を入れて読み直す（rich の曲名は日本語＝点検に出てしまう）＝最後に置く
    from replay_helpers import load_named, replay_tour
    load_named(ed)
    replay_tour(ed, scan)


def cm_tour(ed):
    """操作のモード（2026-12-17）: 起動の時の画面 2 種・ChroMapper モードの早見表（NOTES・LIGHTING）・消す道具の印・拍の移動・ショートカット編集。終わったら NLM へ戻す"""
    from cm_helpers import op_ask, press, set_mode
    from e2e_helpers import hover_3d
    op_ask(ed, False); scan(ed, "操作のモードの問い合わせ（前からの人）"); ed.key("Escape"); ed.wait(0.2)
    op_ask(ed, True); scan(ed, "操作のモードの問い合わせ（初めての人）"); ed.key("Escape"); ed.wait(0.2)
    set_mode(ed, "cm"); hover_3d(ed); ed.wait(0.2)
    scan(ed, "ChroMapper モードの早見表（NOTES）")
    press(ed, "5"); ed.wait(0.2); scan(ed, "消す道具の印"); press(ed, "5")
    press(ed, "G"); wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=goBeat]')", label="拍の入力"); scan(ed, "拍の数字を入れて移動"); ed.key("Escape"); ed.wait(0.2)
    press(ed, "Tab"); ed.wait(0.3); scan(ed, "ChroMapper モードの早見表（LIGHTING）"); press(ed, "Tab"); ed.wait(0.2)
    for k in ("M", "Ctrl + →", "F6", "Ctrl + F6", "F6", "Shift + J", "Alt + F1", "Alt + F1", "Shift + V"):   # 下の知らせの文
        press(ed, k); ed.wait(0.05); scan(ed, "ChroMapper モードの知らせ")
    open_prefs(ed); prefs_tab(ed, "keys"); scan(ed, "環境設定 keys（ChroMapper モード）"); prefs_tab(ed, "app"); close_prefs(ed)
    set_mode(ed, "nlm"); ed.wait(0.1)


def cover_fit_tour(ed):
    """カバー画像の補正の確認（INFO の表示中に呼ぶ）: カバー画像ノード（c1）で横長の 400×300 の画像を選び（ファイル選択は偽物＝
    tests/e2e_info/info_helpers.py）、譜面チェックの「🖼 カバー画像を補正…」で出す"""
    from info_helpers import install_pickers, set_pick_image
    install_pickers(ed); set_pick_image(ed, 400, 300)
    click_sel(ed, "#infoWorld .iGrp[data-node=c1] .nPick", "カバーの「画像を選択」")
    wait_until(ed, "window._dbgApp.infoGraph().nodes.c1.data.name==='art.png'", label="カバーの名前")
    click_sel(ed, "#iMapCheck", "譜面チェック")
    wait_until(ed, "!!document.querySelector('#mcPanel .mcFix[data-fix=cover]')", timeout=20, label="「カバー画像を補正…」のボタン")
    click_sel(ed, "#mcPanel .mcFix[data-fix=cover]", "カバー画像を補正")
    wait_until(ed, "!!document.getElementById('dirtyDlg')", label="カバー画像の補正の確認"); scan(ed, "カバー画像の補正の確認")
    ed.key("Escape"); wait_until(ed, "!document.getElementById('dirtyDlg')", label="補正の確認を閉じる")
    click_sel(ed, "#mcPanel .mcClose", "譜面チェックを閉じる"); ed.wait(0.3)


def import_tour(ed):
    """曲データを読み込む（2026-10-27）: 読み込み中の画面・ライトがとても多い時の警告・知らせ（Standard 以外のモード・ライトボックス）・
    3Dプレビューに無い環境の印のツールチップ。合成の譜面（ライト合計15万）を読むので最後に回る"""
    from e2e_helpers import synth_load_js
    ed.js(synth_load_js(lights=150000, diffs=("Hard", "Expert"), modes=[("OneSaber", ["Expert"])], boxes=3, gate=True))
    wait_until(ed, "(b=>!!b&&b.classList.contains('on'))(document.getElementById('busyDlgBg'))", label="読み込み中の画面")
    scan(ed, "曲データを読み込む（読み込み中）")
    ed.js("window.__gateOpen()")
    wait_until(ed, "window.__bulkDone&&!!document.querySelector('#dirtyDlg[data-dlg=lightHeavy]')", timeout=60, label="ライトがとても多い時の警告")
    scan(ed, "ライトがとても多い時の警告")
    click_sel(ed, "#dirtyDlg[data-dlg=lightHeavy] .ddBtns button", "OK"); ed.wait(0.3)
    ed.js("(()=>{ const nd=window._dbg.rt.quickSetNode(); nd.data.env='WeaveEnvironment'; window._dbg.rt.applyInfoGraph(); return 1; })()")
    wait_until(ed, "!document.getElementById('sqEnvNoPv').hidden", label="プレビューに無い環境の印")
    scan(ed, "プレビューに無い環境")
