"""保存で、この版が知らない最上位の項目を消さない（2026-12-13）。

後の版が .nlmf に足す最上位の項目（例: 2026-12-13 の打点のデータ onsets のような物。onsets はもう知っている項目＝見本の名前は futureMap）を、この版で開いて保存しても消さずに書き戻すこと。
意図して捨てている古い項目（v1 のトップレベルの sections）・この版が書く項目は蘇らせないこと、新規・別のファイルを開いた後には残らないこと、
未保存の判定（projSig）に入らないことを確かめる（決まりは CLAUDE.md「プロジェクトと保存」・詳しくは docs/開発メモ/プロジェクトと保存.md）。
見本は今の版で保存した tools/fixtures/rich.nlmf に項目を足して作る。"""
import json
from pathlib import Path

from e2e_helpers import hover_3d, place_at, project, wait_until
from project_helpers import fake, file_menu, install_fake_fs, queue_open

RICH = Path(__file__).resolve().parents[2] / "tools" / "fixtures" / "rich.nlmf"

# 後の版が足す（かもしれない）最上位の項目の見本。値の形はいろいろ（物・配列・文字・数・null・入れ子）
FUTURE = {
    "futureMap": {"version": 1, "parts": [{"b0": 0, "b1": 8, "hits": [0.5, 1, 4 / 3, 2.25]}], "note": "日本語も そのまま"},
    "futureList": [1, "two", None, {"x": [3]}],
    "futureNum": 42,
    "futureNull": None,
}


def _rich(**add):
    pj = json.loads(RICH.read_text(encoding="utf-8"))
    pj.update(add)
    return pj


def _open(ed, fname, pj):
    """ファイル→開く（Ctrl+O・ファイル選択は偽物）でアプリの開く処理を通す"""
    install_fake_fs(ed)
    ed.js("document.getElementById('errToast').textContent=''")
    queue_open(ed, fname, json.dumps(pj, ensure_ascii=False))
    hover_3d(ed)
    ed.key('o', ctrl=True)
    wait_until(ed, f"document.getElementById('errToast').textContent.includes({fname!r})", label=f'{fname} を開き終える')
    ed.wait(0.2)


def _save(ed, n=1):
    hover_3d(ed)
    ed.key('s', ctrl=True)
    wait_until(ed, f"__fake.writes.length>={n}", label=f'{n}回目の保存')
    return json.loads(fake(ed)['writes'][n - 1]['text'])


def test_unknown_keys_kept_on_save(t):
    '''知らない最上位の項目を持つ .nlmf を開いて保存すると、値ごとそのまま残る（編集して保存し直しても・未保存のランプは点かない）'''
    ed = t.fresh()
    _open(ed, 'future.nlmf', _rich(**FUTURE))
    t.eq(sorted(ed.js("window._dbgApp.pjKeys().extra")), sorted(FUTURE), '開いた時に知らない項目を控える')
    wait_until(ed, "window._dbgApp.dirty().lamp===false", timeout=5, label='開いた直後は未保存でない')
    t.eq('futureMap' in ed.js("window._dbgApp.sigPair().now"), False, '未保存の判定（projSig）には入れない')
    saved = _save(ed)
    for k, v in FUTURE.items():
        t.eq(saved.get(k, '（無い）'), v, f'保存した物に {k} がそのまま残る')
    t.eq(saved['format'], 'nlmf', 'この版の項目はこの版が書く')
    place_at(ed, 1, 1)   # 編集してから保存し直しても残る
    wait_until(ed, "window._dbgApp.dirty().lamp===true", label='編集で未保存')
    saved2 = _save(ed, 2)
    t.eq({k: saved2.get(k, '（無い）') for k in FUTURE}, FUTURE, '編集して保存し直しても残る')
    t.eq(saved2['difficulties']['hardstandard.dat']['notes'] != saved['difficulties']['hardstandard.dat']['notes'], True,
         '編集した中身は保存される（書き戻すのは知らない項目だけ）')
    t.no_errors()


def test_known_and_old_keys_not_revived(t):
    '''この版が知っている項目は控えない: 捨てる古い項目（v2 のファイルのトップレベルの sections）は保存で蘇らない・
    この版が空の時に書かない項目（analysis・review）はファイルの古い値が蘇らない'''
    ed = t.fresh()
    pj = _rich(sections=[{"beat": 0, "label": "古いクリップ", "content": {}}], analysis="壊れた値", review=12345, futureMap=[1, 2])
    _open(ed, 'mixed.nlmf', pj)
    t.eq(ed.js("window._dbgApp.pjKeys().extra"), ['futureMap'], '控えるのは知らない項目だけ')
    saved = _save(ed)
    t.eq('sections' in saved, False, '捨てる古い項目（トップレベルの sections）は蘇らない')
    t.eq(('analysis' in saved, 'review' in saved), (False, False), '空の時に書かない項目は、開いたファイルの古い値が蘇らない')
    t.eq(saved.get('futureMap'), [1, 2], '知らない項目は残る')
    t.no_errors()


def test_unknown_keys_not_from_old_formats(t):
    '''古い形式（version の無い v1・旧名 bsnm）の知らない項目は控えない（後の版の項目ではない）'''
    for fmt, ver in (('nlmf', None), ('bsnm', 2)):
        ed = t.fresh()
        pj = _rich(oldThing={"a": 1})
        pj['format'] = fmt
        if ver is None:
            pj.pop('version', None)
        _open(ed, f'old_{fmt}.nlmf', pj)
        t.eq(ed.js("window._dbgApp.pjKeys().extra"), [], f'format={fmt} version={ver}: 控えない')
        t.eq('oldThing' in project(ed), False, f'format={fmt} version={ver}: 保存に入らない')
    t.no_errors()


def test_unknown_keys_cleared_by_new_and_open(t):
    '''新規・別のファイルを開いた後は、前のファイルの知らない項目を書かない'''
    ed = t.fresh()
    _open(ed, 'future.nlmf', _rich(**FUTURE))
    t.eq('futureMap' in project(ed), True, '前提: 開いたファイルの知らない項目は保存に入る')
    file_menu(ed, 'new')
    wait_until(ed, "window._dbgApp.state().counts.notes===0", label='新規')
    t.eq(ed.js("window._dbgApp.pjKeys().extra"), [], '新規で控えを消す')
    t.eq([k for k in FUTURE if k in project(ed)], [], '新規の後の保存には入らない')
    _open(ed, 'future.nlmf', _rich(**FUTURE))
    _open(ed, 'plain.nlmf', _rich())
    t.eq([k for k in FUTURE if k in project(ed)], [], '別のファイルを開いた後の保存には入らない')
    t.no_errors()


def test_unknown_keys_limits(t):
    '''控える数の上限（64 項目）・__proto__ の項目は控えない（Object の原型を書き換えない）'''
    ed = t.fresh()
    many = {f"k{i:03d}": i for i in range(70)}
    text = json.dumps(_rich(**many), ensure_ascii=False)
    text = text[:-1] + ', "__proto__": {"polluted": 1}}'   # JSON.parse は __proto__ を自分の項目として読む
    install_fake_fs(ed)
    ed.js("document.getElementById('errToast').textContent=''")
    queue_open(ed, 'many.nlmf', text)
    hover_3d(ed)
    ed.key('o', ctrl=True)
    wait_until(ed, "document.getElementById('errToast').textContent.includes('many.nlmf')", label='開き終える')
    extra = ed.js("window._dbgApp.pjKeys().extra")
    t.eq(len(extra), 64, '控えるのは 64 項目まで')
    t.eq('__proto__' in extra, False, '__proto__ は控えない')
    saved = json.loads(ed.js("window._dbg.rt.buildProjectText()"))
    t.eq(sum(1 for k in saved if k.startswith('k')), 64, '保存に入るのも 64 項目まで')
    t.eq(ed.js("({}).polluted===undefined"), True, 'Object の原型は書き換わらない')
    t.no_errors()


def test_known_list_covers_saved_keys(t):
    '''この版が保存する最上位の項目は全部「知っている項目」（PJ_KNOWN）にある（足し忘れると、空の時に開いたファイルの古い値が蘇る）'''
    ed = t.fresh('rich')
    known = set(ed.js("window._dbgApp.pjKeys().known"))
    saved = json.loads(ed.js("window._dbg.rt.buildProjectText()"))
    t.eq(sorted(set(saved) - known), [], '保存した項目は全部知っている項目')
    t.eq({'analysis', 'review', 'view', 'sections'} <= known, True, '空の時に書かない項目・捨てる古い項目も入っている')
    t.no_errors()
