"""3連符の分割（1/3・1/6・2026-12-13）: 分割の選び（ツールバー・, のパイ）・3D の目盛りの線・置いた拍・クリップの境目・書き出し・保存して開き直した拍。

1/3 は 2 進の小数で割り切れないので、拍は「整数 ÷ n」で作り（snapV）、足し引きで最後の桁がずれた拍は 1/48 拍の目盛りへ戻す（beatTidy）。
どの経路を通っても、拍 k/3 は JS の k/3 と最後の桁まで同じであること（Python の k/3 とも同じ倍精度の値）を確かめる。
素材 basic: BPM120・ノーツのクリップは拍0〜16・ノーツは全部↓（赤: 拍1(1,0)・拍3(0,1)(1,0)(1,2) / 青: 拍2(2,0)・拍3(3,1)(2,0)(2,2)）。"""
import json

from e2e_helpers import counts, export_files, hover_3d, place_at, wait_until
from nle_helpers import fit_lanes, clips, hover, open_nle, select

SNAPS = ['1/1', '1/2', '1/3', '1/4', '1/6', '1/8', '1/16']
CUR = "window._dbgApp.state().cur"


def _pick_snap(ed, label):
    """ツールバーの分割の一覧から選ぶ"""
    ed.js("document.getElementById('tbSnapBtn').click()")
    wait_until(ed, "getComputedStyle(document.getElementById('tbSnapPanel')).display==='block'", label='分割の一覧が開く')
    p = ed.js(f"""(()=>{{ const r=[...document.querySelectorAll('#snaps .dirRow')].find(e=>e.textContent==={json.dumps(label)});
      const b=r.getBoundingClientRect(); return {{x:b.left+b.width/2,y:b.top+b.height/2}}; }})()""")
    ed.click(p['x'], p['y'])
    wait_until(ed, f"document.getElementById('tbSnapLabel').textContent==={json.dumps(label)}", label=f'分割 {label}')


def _step(ed, n, key='ArrowRight'):
    hover_3d(ed)
    for _ in range(n):
        ed.key(key)


def _cur_is(ed, b, label):
    wait_until(ed, f"{CUR}==={b!r}", label=label)


def _beats(ed):
    return sorted(n['beat'] for n in ed.js("window._dbgApp.notes().notes"))


def test_snap_choices_and_3d_grid(t):
    '''分割の一覧は 1/1・1/2・1/3・1/4・1/6・1/8・1/16（大きさの順）と最後に打点・, のパイも同じ並び。1/3 にすると 3D の細線は 1/3・2/3 拍に出る'''
    ed = open_nle(t, 'basic')
    ed.js("document.getElementById('tbSnapBtn').click()")
    t.eq(ed.js("[...document.querySelectorAll('#snaps .dirRow')].map(e=>e.textContent)"), SNAPS + ['打点'], 'ツールバーの分割の一覧（最後に打点＝test_onset_place.py）')
    ed.js("document.getElementById('tbSnapBtn').click()")
    t.eq([d['label'] for d in ed.js("window._dbg.rt.snapPieDefs.map(d=>({label:d.label}))")], SNAPS + ['打点'], ', のパイの並び')
    _pick_snap(ed, '1/3')
    t.eq(ed.js("window._dbgApp.nle().snap"), 1 / 3, '分割が 1/3 になる')
    t.eq(ed.js("getComputedStyle(document.getElementById('tbSnapPanel')).display"), 'none', '選ぶと一覧は閉じる')
    # 3D の細線（拍の間の線）: 再生位置 0・配置モード（3D の基準の拍 0）で、見えている線の拍の端数は 1/3・2/3 だけ
    wait_until(ed, f"{CUR}===0&&window._dbgApp.state().camMode==='place'", label='拍0・配置モード')
    ed.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(0))))")
    zs = ed.js("window._dbg.rt.subPool.filter(m=>m.visible).map(m=>m.position.z/window._dbg.rt.ZPB)")
    fr = sorted({round(abs(z) % 1, 6) for z in zs})
    t.eq(fr, [round(1 / 3, 6), round(2 / 3, 6)], '細線の拍の端数（1/3 拍ごと・整数の拍は太い線）')
    t.ok(len(zs) >= 30, f'細線が出ている（{len(zs)}本）')
    t.no_errors()


def test_triplet_place_split_export_save(t):
    '''1/3・1/6 で置いた拍は k/3・k/6 と最後の桁まで同じ。3連符の拍でクリップを分けても（頭が 2/3 拍のクリップを 5/3 拍で分ける）
    物は消えず拍もずれない。書き出しの .dat の拍・保存して開き直した拍も同じ'''
    ed = open_nle(t, 'basic')
    fit_lanes(ed)   # クリップは一番下の Notes 1
    _pick_snap(ed, '1/3')
    _step(ed, 7)
    _cur_is(ed, 7 / 3, '←→ で 1/3 拍ずつ 7 回＝拍 7/3（7×(1/3) ではなく 7÷3 と同じ値）')
    ed.key('ArrowLeft', ctrl=True)
    _cur_is(ed, 0, '先頭へ')
    _step(ed, 2)
    _cur_is(ed, 2 / 3, '拍 2/3')
    place_at(ed, 0, 0)
    _step(ed, 3)
    _cur_is(ed, 5 / 3, '拍 5/3')
    place_at(ed, 1, 1)
    _pick_snap(ed, '1/6')
    _step(ed, 1)
    _cur_is(ed, 11 / 6, '1/6 で 1 つ進む＝拍 11/6')
    place_at(ed, 2, 1)
    want = sorted([1, 2, 3, 3, 3, 3, 3, 3, 2 / 3, 5 / 3, 11 / 6])
    t.eq(_beats(ed), want, '置いた拍（k/3・k/6 と同じ値）')
    # NLE: 拍 2/3 で分け、後ろのクリップ（頭が 2/3 拍）を 5/3 拍で分ける＝頭の拍の足し引きが 3連符どうしになる
    c0 = clips(ed, 'n')[0]
    select(ed, c0)
    hover(ed, 2 / 3, 'n', c0['track'])
    ed.key('c')
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.lk==='n').length===2", label='拍 2/3 で分割')
    c1 = clips(ed, 'n')[1]
    select(ed, c1)
    hover(ed, 5 / 3, 'n', c1['track'])
    ed.key('c')
    wait_until(ed, "window._dbgApp.nle().clips.filter(c=>c.lk==='n').length===3", label='拍 5/3 で分割')
    t.eq([c['beat'] for c in clips(ed, 'n')], [0, 2 / 3, 5 / 3], 'クリップの頭の拍（最後の桁まで 2/3・5/3）')
    t.eq([c['n']['notes'] for c in clips(ed, 'n')], [0, 2, 9], 'クリップの中身の数（頭の 2/3・5/3 の物はそのクリップの頭へ）')
    t.eq(counts(ed)['notes'], 11, '分けても物は消えない')
    t.eq(_beats(ed), want, '分けた後の拍もずれない')
    # 書き出しの .dat の拍
    dat = json.loads(export_files(ed)['HardStandard.dat'])
    got = sorted(n['b'] for n in dat.get('colorNotes', dat.get('_notes', [])))
    t.eq(got, want, '書き出しの .dat の拍（k/3・k/6 と同じ値）')
    # 保存して開き直す
    text = ed.js("window._dbg.rt.buildProjectText()")
    ed.js(f"(async()=>{{ await window._dbg.rt.applyProject(JSON.parse({json.dumps(text)})); return true; }})()")
    wait_until(ed, "window._dbgApp.state().counts.notes===11", label='開き直す')
    t.eq(_beats(ed), want, '保存して開き直した拍')
    t.eq([c['beat'] for c in clips(ed, 'n')], [0, 2 / 3, 5 / 3], '開き直したクリップの頭の拍')
    t.no_errors()
