"""プロジェクトの控え（js/project/backup.js）と置き場所の注意（js/project/save-place.js）の画面を、決まった中身で出す部品（visual・英語の点検で使う）。
/__backup/* の一覧・合計・落ちた回の問い合わせへの応答をページ内で偽物にする（日時・大きさが毎回同じ＝画像で比べられる）。ほかの通信・控えを書く所はそのまま。
操作の確かめは本物のサーバーで行う（tests/e2e_project/test_backup*.py・test_save_place.py）"""
import json
import time

_T = int(time.mktime((2026, 12, 17, 8, 37, 0, 0, 0, -1)) * 1000)   # この PC の時刻で 2026-12-17 08:37


def _items(*rows):
    return [{"id": f"{i:024x}", "at": _T - int(ago * 60000), "kind": kind, "song": song, "size": size} for i, (ago, kind, song, size) in enumerate(rows)]


BAK_LIST = {"ok": True, "projects": [
    {"name": "sample song.nlmf", "bytes": 900000, "items": _items((0, "auto", "Sample Song", 1459631), (2, "auto", "Sample Song", 1458120), (9, "save", "Sample Song", 1455002),
                                                                  (24 * 60, "save", "Sample Song", 1204410), (24 * 60 + 50, "before", "Sample Song", 1180022), (40 * 24 * 60, "save", "Sample Song", 803114))},
    {"name": "a very long project file name that does not fit.nlmf", "bytes": 1, "items": _items((60 * 30, "save", "Another Song With a Long Title (Extended Mix)", 12456789))},
    {"name": "", "bytes": 1, "items": _items((60 * 80, "auto", "", 295226))}]}
BAK_ASK = {"ok": True, "more": 1, "ask": {"id": "0" * 24, "at": _T, "kind": "auto", "song": "Sample Song", "size": 1459631, "name": "sample song.nlmf",
                                          "file": {"state": "ok", "name": "sample song.nlmf", "target": "1" * 24, "folder": "Projects", "mapDir": False}}}   # 元のファイルがその時のまま＝上書きする

_MOCK_JS = r"""(()=>{ if(window.__bakOrig) return true; const of=window.__bakOrig=window.fetch, R=__R__;
  window.fetch=async(u,o)=>{ const m=/^__backup\/(list|pending|status|answer)$/.exec(String(u)); return m?new Response(JSON.stringify(R[m[1]]),{headers:{'content-type':'application/json'}}):of.call(window,u,o); };
  return true; })()"""


def bak_mock(ed, empty=False):
    """一覧・合計・問い合わせを決まった中身にする（empty＝控えが無い時）。bak_unmock で戻す"""
    bak_unmock(ed)
    r = {"list": {"ok": True, "projects": []} if empty else BAK_LIST, "pending": BAK_ASK, "status": {"ok": True, "count": 0 if empty else 128, "bytes": 0 if empty else 48300000}, "answer": {"ok": True}}
    ed.js(_MOCK_JS.replace("__R__", json.dumps(r)))


def bak_unmock(ed):
    ed.js("(()=>{ if(window.__bakOrig){ window.fetch=window.__bakOrig; delete window.__bakOrig; } return true; })()")


def bak_recover(ed):
    """落ちた後の「バックアップから戻しますか」を出す（起動の時に 1 回だけ出る画面を、入口から呼ぶ）"""
    bak_mock(ed)
    ed.js("(()=>{ window._dbg.rt.backups.askRecover(); return true; })()")


def place_dialog(ed, after=False):
    """置き場所の注意を出す（after＝書き出しの後の形）"""
    ed.js("(()=>{ window._dbg.rt.savePlace.askNative('sample song.nlmf','Sample Map',true,{after:%s}); return true; })()" % json.dumps(after))
