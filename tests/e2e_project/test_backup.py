"""プロジェクトの控え（2026-12-17・js/project/backup.js・サーバーは project_backup.py）: 保存のたび・上書きする前・編集中の自動の控えと、「バックアップから開く…」。
ファイル選びだけページ内で偽物（project_helpers.install_fake_fs）。控えは本物のサーバーが一時のデータフォルダの backup/ に書く。
間隔は待たずに、画面の時計を進めて確かめる（clock_forward）。形・片付けは tests/unit_py/test_project_backup.py、落ちた後の問い合わせは test_backup_recover.py"""
import json
import time

from e2e_helpers import counts, dirty, hover_3d, open_fixture, place_at, project, project_text, wait_until
from project_helpers import (_click_el, backup_items, backups, backups_clear, clock_forward, dialog_buttons, dialog_click, fake, file_menu, forget_errors, install_fake_fs,
                             queue_open, strip_saved_at, toast, wait_dialog, wait_for)

DLG = "!!document.querySelector('#dirtyDlg[data-dlg=bakOpen]')"
ROWS = "[...document.querySelectorAll('.bkList tr[data-id]')]"


def _setup(t, fx="basic"):
    ed = open_fixture(t, fx)
    backups_clear(ed)
    install_fake_fs(ed)
    ed.js("document.getElementById('errToast').style.display='none'")
    return ed


def _edit(ed, x=1, y=1):
    place_at(ed, x, y)
    wait_until(ed, "window._dbgApp.dirty().lamp===true", label="編集後に未保存")


def _save(ed, n):
    hover_3d(ed)
    ed.key("s", ctrl=True)
    wait_until(ed, f"__fake.writes.length>={n}", label=f"{n}回目の書き込み")
    wait_until(ed, "window._dbgApp.dirty().lamp===false", label="保存後に未保存が消える")


def _kinds(ed):
    return [(n, k) for n, k, _ in backup_items(ed)]


def _seed(ed, name="歌.nlmf", song="夏の歌", plan=(("save", 7200), ("before", 3600), ("auto", 600))):
    """控えを直接置く（新しいほど BPM が大きい＝どれを開いたか分かる）"""
    pj = json.loads(project_text(ed))
    for i, (kind, ago) in enumerate(plan):
        pj["bpm"] = 130 + i
        backups(ed).put(kind, name, song, json.dumps(pj, ensure_ascii=False).encode("utf-8"), now=time.time() - ago)


def _open_list(ed):
    file_menu(ed, "openbackup")
    wait_until(ed, f"{DLG}&&!!document.getElementById('bakOk')&&(!!document.querySelector('.bkList tr.on')||!!document.querySelector('.bkEmpty'))", label="控えの一覧")


def test_backup_on_save_and_before_overwrite(t):
    '''保存に成功するたび、その中身の控えが残る（保存は待たせない・キャンセルでは残らない）。「開く…」で開いたファイルを最初に上書きする時は、古い中身も残る（2 回目からは残さない）'''
    ed = _setup(t)
    _edit(ed)
    ed.js("__fake.cancelSave=true")
    hover_3d(ed); ed.key("s", ctrl=True); ed.wait(0.6)
    t.eq(_kinds(ed), [], "保存先を選ばなかった時は残らない")
    ed.js("__fake.cancelSave=false; __fake.saveNames.unshift('')")
    _save(ed, 1)
    wait_for(ed, lambda: len(_kinds(ed)) == 1, "保存の控え")
    n, k, pj = backup_items(ed)[0]
    t.eq((n, k, pj), ("a.nlmf", "save", json.loads(fake(ed)["writes"][0]["text"])), "保存した中身そのもの")
    # 開いたファイルの古い中身
    old = json.loads(project_text(ed)); old["bpm"] = 99
    queue_open(ed, "old.nlmf", json.dumps(old))
    file_menu(ed, "open")
    wait_until(ed, "window._dbgApp.backup().name==='old.nlmf'", label="開く")
    wait_until(ed, "window._dbgApp.dirty().lamp===false&&window._dbgApp.state().BPM===99", label="開き終わる")
    _edit(ed, 2, 1)
    _save(ed, 2)
    wait_for(ed, lambda: len([1 for n, _ in _kinds(ed) if n == "old.nlmf"]) == 2, "古い中身と保存の控え")
    its = [x for x in backup_items(ed) if x[0] == "old.nlmf"]
    t.eq([k for _, k, _ in its], ["save", "before"], "新しい順")
    t.eq(its[1][2], old, "上書きする前の中身そのもの")
    _edit(ed, 3, 1)
    _save(ed, 3)
    wait_for(ed, lambda: len([1 for n, _ in _kinds(ed) if n == "old.nlmf"]) == 3, "2 回目の保存")
    t.eq([k for n, k in _kinds(ed) if n == "old.nlmf"], ["save", "save", "before"], "2 回目からは、古い中身（＝前の保存の控え）を重ねて残さない")
    t.no_errors()


def test_backup_auto(t):
    '''未保存の編集がある間だけ、2 分ごと（初めの値）に自動の控えが残る。変わっていなければ残さない。保存した後は残さない。まだ保存していない作業も残る'''
    ed = _setup(t)
    clock_forward(ed, 600)
    ed.wait(2.6)
    t.eq(_kinds(ed), [], "編集していなければ残さない")
    _edit(ed)
    ed.wait(2.6)
    t.eq(_kinds(ed), [], "編集してすぐは残さない")
    t.eq(ed.js("window._dbgApp.backup().interval"), 120000, "間隔は 2 分")
    clock_forward(ed, 125)
    wait_for(ed, lambda: len(_kinds(ed)) == 1, "自動の控え")
    n, k, pj = backup_items(ed)[0]
    t.eq((n, k), ("", "auto"), "まだ保存していないプロジェクト")
    pj.pop("savedAt"); t.eq(pj, project(ed), "今の中身")
    t.eq((dirty(ed)["lamp"], fake(ed)["writes"]), (True, []), "未保存のまま・どのファイルにも書かない")
    clock_forward(ed, 300)
    ed.wait(2.6)
    t.eq(len(_kinds(ed)), 1, "変わっていなければ残さない")
    _edit(ed, 2, 1)
    ed.wait(1.0)
    wait_for(ed, lambda: len(_kinds(ed)) == 2, "編集した後はまた残る")
    _save(ed, 1)
    wait_for(ed, lambda: ("a.nlmf", "save") in _kinds(ed), "保存の控え")
    clock_forward(ed, 300)
    ed.wait(2.6)
    t.eq(_kinds(ed).count(("", "auto")) + _kinds(ed).count(("a.nlmf", "auto")), 2, "保存した後は残さない")
    _edit(ed, 3, 1)
    clock_forward(ed, 125)
    wait_for(ed, lambda: ("a.nlmf", "auto") in _kinds(ed), "保存先のあるプロジェクトの自動の控え")
    t.no_errors()


def _pick_auto(ed, value):
    """環境設定の「自動バックアップ」を選ぶ（開いて・選んで・閉じる）"""
    file_menu(ed, "settings")
    wait_until(ed, "document.getElementById('settingsBg').style.display==='flex'", label="環境設定")
    ed.js("(e=>{e.scrollIntoView({block:'center'}); e.focus();})(document.getElementById('bakAuto'))")
    ed.js(f"(e=>{{e.value='{value}'; e.dispatchEvent(new Event('change',{{bubbles:true}}));}})(document.getElementById('bakAuto'))")
    r = ed.js("({v:document.getElementById('bakAuto').value,note:document.getElementById('bakAutoNote').offsetParent!==null&&document.getElementById('bakAutoNote').textContent,key:localStorage.getItem('bsnm_bakAuto')})")
    _click_el(ed, "#settingsClose")
    wait_until(ed, "document.getElementById('settingsBg').style.display==='none'", label="環境設定を閉じる")
    return r


def test_backup_auto_interval_pref(t):
    '''環境設定「自動バックアップ」: キーが無い・知らない値＝2 分。選び直すとすぐ効く（1 分・10 分）。重い譜面で延ばした間隔（上限 5 分）とは長い方。開き直しても残る'''
    ed = _setup(t)
    b = lambda: ed.js("window._dbgApp.backup()")
    t.eq((ed.js("localStorage.getItem('bsnm_bakAuto')"), b()["auto"], b()["interval"]), (None, "2", 120000), "最初はキーが無い＝2 分")
    ed.js("localStorage.setItem('bsnm_bakAuto','7')")
    t.eq((b()["auto"], b()["interval"]), ("2", 120000), "知らない値＝2 分")
    r = _pick_auto(ed, "1")
    t.eq((r, b()["interval"]), ({"v": "1", "note": False, "key": "1"}, 60000), "1 分")
    _edit(ed)
    clock_forward(ed, 65)
    wait_for(ed, lambda: _kinds(ed) == [("", "auto")], "1 分で残る")
    _pick_auto(ed, "10")
    _edit(ed, 2, 1)
    clock_forward(ed, 400)
    ed.wait(2.6)
    t.eq((b()["interval"], b()["due"], len(_kinds(ed))), (600000, False, 1), "10 分: 6 分半では残らない（重い譜面の上限 5 分で縮まない）")
    clock_forward(ed, 210)
    wait_for(ed, lambda: len(_kinds(ed)) == 2, "10 分で残る")
    # 重い譜面: 中身を作る時間が長い（1 秒）→ 上限の 5 分。選んだ 1 分より長い方
    _pick_auto(ed, "1")
    _edit(ed, 3, 1)
    ed.js("(()=>{const p=performance.now.bind(performance); let k=0; window.__now=performance.now; performance.now=()=>p()+(k+=1000); return 0;})()")   # 測るたびに 1 秒たった事にする
    clock_forward(ed, 65)
    wait_for(ed, lambda: len(_kinds(ed)) == 3, "重い中身の控え")
    ed.js("(()=>{performance.now=window.__now; return 0;})()")
    t.eq((b()["cost"] >= 1000, b()["interval"]), (True, 300000), "選んだ 1 分より、重さで延ばした 5 分が長い")
    _pick_auto(ed, "10")
    t.eq(b()["interval"], 600000, "10 分を選んでいれば 10 分のまま")
    t.no_errors()


def test_backup_auto_off(t):
    '''「自動バックアップ」オフ: 編集中の自動の控えだけを作らない（保存の控え・上書きする前の控えは残る）。注意の文はオフの時だけ出る。途中でオフにしても、もうある控えは消えない。戻すとまた残る'''
    ed = _setup(t)
    _edit(ed)
    clock_forward(ed, 125)
    wait_for(ed, lambda: _kinds(ed) == [("", "auto")], "自動の控え")
    r = _pick_auto(ed, "0")
    t.eq((r["v"], r["key"]), ("0", "0"), "オフを保存")
    t.ok("最後に保存した所まで" in (r["note"] or ""), f"注意の文: {r['note']}")
    _edit(ed, 2, 1)
    clock_forward(ed, 4000)
    ed.wait(2.6)
    b = ed.js("window._dbgApp.backup()")
    t.eq((_kinds(ed), b["due"], b["marked"]), ([("", "auto")], False, True), "自動の控えは増えない。前の控えと、落ちた時に聞く印は残す")
    _save(ed, 1)
    wait_for(ed, lambda: ("a.nlmf", "save") in _kinds(ed), "保存の控えは残る")
    t.eq(ed.js("window._dbgApp.backup().marked"), False, "保存したら印は消える")
    old = json.loads(project_text(ed)); old["bpm"] = 99
    queue_open(ed, "old.nlmf", json.dumps(old))
    file_menu(ed, "open")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('開きました: old.nlmf')", label="開き終わる（ブラウザでは、音源の自動の読み込みを数秒待つ）")
    _edit(ed, 0, 1)
    _save(ed, 2)
    wait_for(ed, lambda: [k for n, k in _kinds(ed) if n == "old.nlmf"] == ["save", "before"], "上書きする前の控えも残る")
    backups_clear(ed)
    _open_list(ed)
    t.ok("環境設定でオフ" in ed.js("document.querySelector('.bkEmpty').textContent"), "控えが無い時の文も、オフに合わせる")
    ed.key("Escape")
    wait_until(ed, f"!({DLG})", label="Esc で閉じる")
    _edit(ed, 3, 1)
    clock_forward(ed, 600)
    ed.wait(2.6)
    t.eq(_kinds(ed), [], "オフの間は作らない")
    t.eq(_pick_auto(ed, "2")["note"], False, "戻すと注意の文は消える")
    wait_for(ed, lambda: _kinds(ed) == [("old.nlmf", "auto")], "戻したらすぐ残る（間隔はもう過ぎている）")
    t.no_errors()


def test_backup_auto_while_playing(t):
    '''再生したまま編集し続けている時（ループ再生など）: 控えていない編集が、選んだ間隔の 3 倍残ったら、再生中でも 1 回だけ残す。再生は止まらず、位置も曲の音の予約もそのまま。
    目盛りをつかんでいる間は、それを過ぎても作らない'''
    ed = _setup(t)
    b = lambda: ed.js("window._dbgApp.backup()")
    _edit(ed)
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===true", label="再生")
    wait_until(ed, "window._dbgApp.backup().fresh", label="控えていない編集を数え始める")
    t.eq(b()["playWait"], 360000, "2 分の 3 倍＝6 分")
    clock_forward(ed, 300)
    ed.wait(2.6)
    t.eq((b()["due"], b()["calm"], _kinds(ed)), (True, False, []), "5 分では待つ")
    a, c = ed.js("[4,9].map(v=>window._dbgApp.nleScreen(v))")
    y = (a["ruler"] + a["tempo"]) / 2
    ed.move(a["x"], y)
    ed._frame()
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=a["x"], y=y, button="left", buttons=1, clickCount=1)
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=c["x"], y=y, button="left", buttons=1)
    clock_forward(ed, 120)
    ed.wait(2.6)
    t.eq((b()["due"], b()["calm"], _kinds(ed)), (True, False, []), "つかんでいる間は、過ぎても作らない")
    ed.js("window.__starts=0; (p=>{const s=p.start; p.start=function(...a){window.__starts++; return s.apply(this,a);};})(AudioBufferSourceNode.prototype)")
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=a["x"] + 40, y=y, button="left", buttons=0, clickCount=1)
    wait_until(ed, "window._dbgApp.state().playing", label="離した所から再生が続く")
    n0 = ed.js("window.__starts")
    wait_for(ed, lambda: _kinds(ed) == [("", "auto")], "再生したまま 1 回残る")
    s = ed.js("window._dbgApp.state()")
    t.eq((s["playing"], ed.js("window.__starts") - n0), (True, 0), "再生は止まらない・曲の音を鳴らし直さない（予約のまま）")
    clock_forward(ed, 1000)
    ed.wait(2.6)
    t.eq((len(_kinds(ed)), b()["fresh"]), (1, False), "編集していなければ、再生が続いても増えない")
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===false", label="停止")
    t.no_errors()


def test_backup_auto_waits_for_calm(t):
    '''自動の控えは、再生中（長く続いている時は別＝下）・マウスを押している間・他の画面が出ている間は作らず、終わってから残す（再生・編集を引っかけない）'''
    ed = _setup(t)
    _edit(ed)
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===true", label="再生")
    clock_forward(ed, 200)
    ed.wait(2.6)
    b = ed.js("window._dbgApp.backup()")
    t.eq((_kinds(ed), b["due"], b["calm"]), ([], True, False), "再生中は待つ")
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===false", label="停止")
    p = ed.js("(r=>({x:r.left+r.width/2,y:r.top+6}))(document.getElementById('menubar').getBoundingClientRect())")
    ed.move(p["x"], p["y"])
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=p["x"], y=p["y"], button="left", buttons=1, clickCount=1)
    ed.wait(3.2)
    t.eq(_kinds(ed), [], "押している間は待つ")
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=p["x"], y=p["y"], button="left", buttons=0, clickCount=1)
    _open_list(ed)
    ed.wait(3.2)
    t.eq(_kinds(ed), [], "他の画面が出ている間は待つ")
    ed.key("Escape")
    wait_for(ed, lambda: _kinds(ed) == [("", "auto")], "終わってから残る")
    t.no_errors()


def test_backup_auto_not_while_holding_playhead(t):
    '''再生中に目盛りをつかんで位置を動かしている間（再生は一時止まる・離すと続く）も、自動の控えは作らない。再生を止めたら残る'''
    ed = _setup(t)
    _edit(ed)
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===true", label="再生")
    clock_forward(ed, 400)
    a, b = ed.js("[4,9].map(v=>window._dbgApp.nleScreen(v))")
    y = (a["ruler"] + a["tempo"]) / 2
    ed.move(a["x"], y)
    ed._frame()
    ed.call("Input.dispatchMouseEvent", type="mousePressed", x=a["x"], y=y, button="left", buttons=1, clickCount=1)
    ed.call("Input.dispatchMouseEvent", type="mouseMoved", x=b["x"], y=y, button="left", buttons=1)
    ed.wait(2.6)
    v = ed.js("({grab:window._dbgApp.grab(),playing:window._dbgApp.state().playing,b:window._dbgApp.backup()})")
    t.eq((v["grab"], v["playing"], v["b"]["due"], v["b"]["calm"], _kinds(ed)), ({"resume": True, "beat": 9}, False, True, False, []), "つかんでいる間は待つ")
    ed.call("Input.dispatchMouseEvent", type="mouseReleased", x=b["x"], y=y, button="left", buttons=0, clickCount=1)
    wait_until(ed, "window._dbgApp.state().playing&&window._dbgApp.state().cur>=9", label="離した所から再生が続く")
    t.eq(_kinds(ed), [], "再生が続いている間も待つ")
    hover_3d(ed)
    ed.key(" ")
    wait_until(ed, "window._dbgApp.state().playing===false", label="停止")
    wait_for(ed, lambda: _kinds(ed) == [("", "auto")], "止めたら残る")
    t.no_errors()


def _info_and_back(ed):
    """NLE の上の Tab で INFO を開いて戻る"""
    g = ed.js("window._dbgApp.nleScreen(8)")
    ed.move(g["x"], g["lanes"] + 30)
    for v in ("info", "nle"):
        ed.key("Tab")
        wait_until(ed, f"window._dbgApp.view()==='{v}'", label=v)
        ed.wait(0.3)


def test_backup_same_content_once(t):
    '''保存の時に中身から作る値（書き出される難易度）・再生位置・INFO を開いた事では、控えは増えない: 自動の控えの後に何も変えずに保存すると、同じ控えが「保存」に変わるだけ'''
    ed = _setup(t, "rich")
    _info_and_back(ed)   # INFO の見え方（拡大・位置）は最初に開いた時に決まって保存に入る＝先に済ませておく
    _save(ed, 1)
    wait_for(ed, lambda: _kinds(ed) == [("a.nlmf", "save")], "保存の控え")
    _edit(ed)
    clock_forward(ed, 125)
    wait_for(ed, lambda: _kinds(ed) == [("a.nlmf", "auto"), ("a.nlmf", "save")], "自動の控え")
    pj = backup_items(ed)[0][2]
    s1 = [n["data"]["diffs"] for n in pj["infoGraph"]["nodes"].values() if n["t"] == "set"]
    t.eq((pj["graph"]["out"]["diffs"], s1), ({"Hard": 1, "Expert": 1}, [{"Hard": 1, "Expert": 1}] * len(s1)), "書き出される難易度は控えにも入る（前の版で開いても書き出せる）")
    g = ed.js("window._dbgApp.nleScreen(8)")
    ed.click(g["x"], (g["ruler"] + g["tempo"]) / 2)   # 再生位置を動かす
    _info_and_back(ed)
    clock_forward(ed, 300)
    ed.wait(2.6)
    t.eq(_kinds(ed), [("a.nlmf", "auto"), ("a.nlmf", "save")], "中身が変わっていなければ増えない")
    _save(ed, 2)
    wait_for(ed, lambda: _kinds(ed) == [("a.nlmf", "save"), ("a.nlmf", "save")], "同じ中身の保存＝自動の控えが保存に変わる")
    t.no_errors()


def test_backup_failure_is_quiet(t):
    '''控えを書けなくても保存は終わり、同じ理由は 1 回だけ知らせる'''
    ed = _setup(t)
    b = backups(ed)
    real = b.put
    err = type(b).put.__globals__["BackupError"]

    def broken(*a, **k):
        raise err("write-failed")
    b.put = broken
    try:
        _edit(ed)
        _save(ed, 1)
        wait_until(ed, "document.getElementById('errToast').textContent.includes('バックアップを残せませんでした')", label="知らせ")
        t.ok("バックアップのフォルダに書き込めません" in toast(ed) and "保存そのものは" in toast(ed), f"理由と、保存は終わっている旨: {toast(ed)}")
        ed.js("document.getElementById('errToast').style.display='none'; document.getElementById('errToast').textContent=''")
        _edit(ed, 2, 1)
        _save(ed, 2)
        ed.wait(0.6)
        t.ok("バックアップを残せませんでした" not in toast(ed), f"2 回目は知らせない: {toast(ed)}")
    finally:
        b.put = real
    forget_errors(ed, "バックアップを残せませんでした")
    t.no_errors()


def test_open_backup_list(t):
    '''「バックアップから開く…」: プロジェクトごとの一覧（新しい順・日時・種類・曲名・大きさ）。今のプロジェクトの控えから見せる。選んで開くとその中身になり、未保存で、保存先は付かない（保存は場所を選ばせる・元の名前を勧める）'''
    ed = _setup(t)
    _seed(ed, "別の歌.nlmf", "冬の歌", (("save", 60),))
    _seed(ed)
    _open_list(ed)
    t.eq(ed.js("[...document.querySelectorAll('.bkProj .bkName')].map(e=>e.textContent)"), ["別の歌.nlmf", "歌.nlmf"], "プロジェクト（新しい順）")
    t.eq(ed.js(f"{ROWS}.map(r=>r.cells[1].textContent)"), ["保存"], "一番新しいプロジェクトから見せる")
    _click_el(ed, ".bkProj:nth-child(2)")
    rows = ed.js(f"{ROWS}.map(r=>[...r.cells].map(c=>c.textContent))")
    t.eq([r[1:3] for r in rows], [["自動", "夏の歌"], ["上書きする前", "夏の歌"], ["保存", "夏の歌"]], "新しい順の控え")
    t.ok(all(str(time.localtime().tm_year) in r[0] and ":" in r[0] and r[3].endswith("KB") for r in rows), f"日時と大きさ: {rows}")
    t.eq(ed.js(f"{ROWS}.map(r=>r.classList.contains('on'))"), [True, False, False], "一番新しい控えを選んでいる")
    _click_el(ed, ".bkList tr[data-kind=before]")
    _click_el(ed, "#bakOk")
    wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===131", label="選んだ控えを開く")
    wait_until(ed, "window._dbgApp.dirty().lamp===true&&document.getElementById('errToast').textContent.includes('バックアップ')", label="未保存")
    t.ok("「歌.nlmf」のバックアップ" in toast(ed) and "まだ保存していません" in toast(ed), f"知らせ: {toast(ed)}")
    b = ed.js("window._dbgApp.backup()")
    t.eq((b["name"], b["handle"], b["native"]), ("歌.nlmf", False, False), "保存先は付かない")
    ed.wait(4.5)
    t.eq(dirty(ed)["lamp"], True, "時間がたっても未保存のまま")
    n = len(fake(ed)["saveCalls"])
    _save(ed, 1)
    f = fake(ed)
    t.eq((len(f["saveCalls"]), f["saveCalls"][-1]["suggestedName"]), (n + 1, "歌.nlmf"), "保存は場所を選ばせ、元の名前を勧める")
    t.eq(json.loads(f["writes"][-1]["text"])["bpm"], 131, "控えの中身が保存される")
    t.no_errors()


def test_open_backup_keys_and_empty(t):
    '''「バックアップから開く…」: 控えが無い時の文。キーは ↑↓ で選び Enter で開く・Esc で閉じる（裏の操作は動かない）。ダブルクリックでも開く。今のプロジェクトの控えから見せる'''
    ed = _setup(t)
    _open_list(ed)
    t.ok("バックアップはまだありません" in ed.js("document.querySelector('.bkEmpty').textContent") and ed.js("document.getElementById('bakOk').disabled"), "控えが無い時")
    n0 = counts(ed)["notes"]
    ed.key("Enter"); ed.key("Delete")
    t.eq((ed.js(DLG), counts(ed)["notes"]), (True, n0), "Enter では何も起きない・裏の操作は動かない")
    ed.key("Escape")
    wait_until(ed, f"!({DLG})", label="Esc で閉じる")
    _seed(ed, "a.nlmf")
    _seed(ed, "新しい.nlmf", "", (("save", 5),))
    _edit(ed)
    _save(ed, 1)   # 今のプロジェクト＝a.nlmf
    wait_for(ed, lambda: len([1 for n, _ in _kinds(ed) if n == "a.nlmf"]) == 4, "保存の控え")
    backups(ed).put("save", "もっと新しい.nlmf", "", json.dumps({"format": "nlmf", "version": 2}).encode(), now=time.time() + 5)
    _open_list(ed)
    t.eq(ed.js("document.querySelector('.bkProj.on .bkName').textContent"), "a.nlmf", "今のプロジェクトの控えから見せる")
    sel = f"{ROWS}.findIndex(r=>r.classList.contains('on'))"
    ed.key("ArrowDown"); ed.key("ArrowDown"); ed.key("ArrowUp")
    t.eq(ed.js(sel), 1, "↓↓↑")
    for _ in range(6):
        ed.key("ArrowDown")
    t.eq(ed.js(sel), 3, "端で止まる")
    ed.key("ArrowUp")
    ed.key("Enter")
    wait_until(ed, f"!({DLG})&&window._dbgApp.state().BPM===131", label="Enter で開く")
    _edit(ed, 2, 1)
    _open_list(ed)
    p = ed.js(f"(r=>({{x:r.left+r.width/2,y:r.top+r.height/2}}))({ROWS}.at(-1).getBoundingClientRect())")
    ed.click(p["x"], p["y"]); ed.click(p["x"], p["y"], count=2)
    wait_dialog(ed)
    t.eq(dialog_buttons(ed), ["保存して続行", "保存せずに続行", "キャンセル"], "未保存の確認が先に出る")
    dialog_click(ed, 2)
    ed.wait(0.4)
    t.eq((ed.js("window._dbgApp.state().BPM"), dirty(ed)["lamp"]), (131, True), "キャンセルなら今のまま")
    t.no_errors()


def test_open_backup_bad_file(t):
    '''壊れた控え・プロジェクトでない控えは開かず、今の中身はそのまま（理由を知らせる）。ほかの人のファイル由来の名前・曲名は文字のまま出る'''
    ed = _setup(t)
    b = backups(ed)
    b.put("save", "<img src=x onerror=window.__xss=1>.nlmf", "<b>太字</b>", b'{"format":"other"}')
    before = strip_saved_at(project_text(ed))
    _open_list(ed)
    t.eq((ed.js("document.querySelector('.bkList .bkSong').textContent"), ed.js("!!window.__xss||!!document.querySelector('#dirtyDlg img,#dirtyDlg .bkSong b')")), ("<b>太字</b>", False), "文字のまま")
    _click_el(ed, "#bakOk")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('バックアップを開けませんでした')", label="プロジェクトでない")
    backups_clear(ed)
    _seed(ed)
    _open_list(ed)
    for p in (b.root,):
        import pathlib
        for f in pathlib.Path(p).glob("*/*_auto_*.gz"):
            f.write_bytes(f.read_bytes()[:40])
    ed.js("document.getElementById('errToast').textContent=''")
    _click_el(ed, "#bakOk")
    wait_until(ed, "document.getElementById('errToast').textContent.includes('壊れていて')", label="壊れた控え")
    t.eq((strip_saved_at(project_text(ed)), dirty(ed)["lamp"], ed.js("window._dbgApp.backup().native")), (before, False, False), "今の中身はそのまま")
    forget_errors(ed, "バックアップを開けませんでした")
    t.no_errors()


def test_backup_auto_cover(t):
    '''自動の控えにもカバー画像が入る。画像は、替わった時だけ読み直す（数分ごとに読まない）'''
    ed = _setup(t)
    ed.js("""(async()=>{ const h=window._dbg.rt._coverHandles; window.__cov={n:0};
      const mk=async(c)=>{ const cv=document.createElement('canvas'); cv.width=cv.height=64; const g=cv.getContext('2d'); g.fillStyle=c; g.fillRect(0,0,64,64);
        const b=await new Promise(r=>cv.toBlob(r,'image/png')); return {kind:'file',name:'c.png',async getFile(){ __cov.n++; return new File([b],'c.png',{type:'image/png'}); }}; };
      window.__setCover=async c=>{ h.c1=await mk(c); __cov.n=0; }; await __setCover('#f00'); return true; })()""")
    _edit(ed)
    clock_forward(ed, 125)
    wait_for(ed, lambda: len(_kinds(ed)) == 1, "1 つ目")
    a = backup_items(ed)[0][2]["coverData"]["c1"]
    t.ok(a.startswith("data:image/png;base64,"), "カバー画像が入る")
    ed.js("__cov.n=0")
    _edit(ed, 2, 1)
    clock_forward(ed, 125)
    wait_for(ed, lambda: len(_kinds(ed)) == 2, "2 つ目")
    t.eq((backup_items(ed)[0][2]["coverData"]["c1"] == a, ed.js("__cov.n")), (True, 0), "同じ画像は読み直さない")
    ed.js("__setCover('#00f')")
    _edit(ed, 3, 1)
    clock_forward(ed, 125)
    wait_for(ed, lambda: len(_kinds(ed)) == 3, "3 つ目")
    t.eq((backup_items(ed)[0][2]["coverData"]["c1"] != a, ed.js("__cov.n>=1")), (True, True), "替わった画像は読み直す")
    t.no_errors()


def test_backup_list_english_not_cut(t):
    '''英語の画面の一覧: 日時（AM／PM まで）と種類（Before overwrite）が … で切れない・長い曲名は … になる・1 件の時は「1 backup」'''
    ed = _setup(t)
    _seed(ed, "one.nlmf", "A very long song name " * 6, (("before", 60),))
    ed.js("localStorage.setItem('bsnm_lang','en'); window._dbg.rt.loadLang().then(()=>true)")
    _open_list(ed)
    cells = ed.js(f"[...{ROWS}[0].cells].map(c=>[c.textContent,c.scrollWidth>c.clientWidth])")
    t.ok(("AM" in cells[0][0] or "PM" in cells[0][0]) and cells[1][0] == "Before overwrite", f"英語の文: {cells}")
    t.eq([c[1] for c in cells], [False, False, True, False], f"切れているのは長い曲名だけ: {cells}")
    t.ok(ed.js("document.querySelector('.bkProj .bkSub').textContent").endswith("1 backup"), "1 件の言い方")
