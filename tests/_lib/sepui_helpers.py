"""曲をパートに分ける部品を入れる画面（js/onsets/sep-install-dialog.js・2026-12-13）のテスト部品（e2e_nle/test_sep_install.py・画面テスト・英語表示の点検で使う）。

裏側（serve.py の /__separator/*）は、ページ内の fetch を差し替えて決まった応答を返す（本物の部品は入れない）。状態の形は song_analysis/sep_pack.py の
SepPack.status と同じ（docs/開発メモ/打点.md「分ける部品の入れ口」の「状態の形」）。大きさは separator/sep_install.py の sizes（ネット・ディスクを見ない）。
- sep_status(...): 状態の応答を作る（入っていない・入れている・入っている・続きから・失敗・GPU の見分け・ANP と共通の部品＝shared・anp_uses・others・other）
- sep_job(...): 状態の job（入れる仕事）
- sep_mock(ed, status=…, install=…, cancel=…, remove=…): 応答を差し替える。応答の並び（リスト）は 1 つずつ使い、最後の 1 つは何度でも返す。
  {"waitFor":"名前","then":応答} で sep_go(ed, "名前") まで止める・{"pass":true} は本物のテストのサーバーへ通す・{"netErr":true} は通信の失敗
- sep_off(ed): 差し替えをやめる（全部本物へ通す）
- shared_status(...): ANP の場所の部品を使っている状態（画面テスト・英語の点検）
- sep_calls(ed, act): 送られた要求（動作・本体）
- open_from_menu(ed) / wait_phase(ed, phase) / sep_close(ed) / sep_text(ed, sel)
"""
import json

from e2e_helpers import wait_until

DLG = "#dirtyDlg[data-dlg=sepInstall]"
DIR = "C:\\NLM\\plugins\\separator"   # 画面に出す置き場（偽物・英数字だけ＝英語の点検に日本語が出ない）
ANP_DIR = "D:\\AutoNotePlotter\\parts\\separate"   # ANP の場所の部品（偽物）
GPU_CU128 = {"nvidia": True, "name": "NVIDIA GeForce RTX 4070", "driver": "600.00", "cuda": "13.0", "cc": "8.9", "mem": 12 * 1024 ** 3,
             "recommend": "cu128", "reason": "cu128", "how": "nvml"}
GPU_NONE = {"nvidia": False, "name": None, "driver": None, "cuda": None, "cc": None, "mem": None, "recommend": "cpu", "reason": "none", "how": None}
GPU_LOWMEM = {"nvidia": True, "name": "NVIDIA GeForce GT 1030", "driver": "560.94", "cuda": "12.6", "cc": "6.1", "mem": 2 * 1024 ** 3,
              "recommend": "cpu", "reason": "lowMem", "how": "nvml"}
FREE = 50 * 10 ** 9


def _sizes():
    from separator import sep_install   # 標準ライブラリだけ（PyTorch は読まない）
    out = {}
    for v in ("cpu", "cu128", "cu126"):
        sz = sep_install.sizes(v)
        out[v] = dict(sz, need=sz["peak"] + sep_install.MARGIN, estimated=f"torch-{v}" not in sep_install.SIZES_MEASURED)
    return out


def sep_job(state="running", variant="cpu", stage="download", step=2, done=120 * 10 ** 6, total=480 * 10 ** 6, progress=0.25, file=None,
            error=None, detail=None, hint=None):
    return {"state": state, "variant": variant, "stage": stage, "step": step, "steps": 6, "done": done, "total": total, "file": file,
            "progress": progress, "error": error, "detail": detail, "hint": hint, "startedAt": 1765600000.0,
            "endedAt": None if state == "running" else 1765600100.0}


def sep_pack_info(variant="cpu", device=None, gpu_name=None, size=1_038_005_417):
    return {"variant": variant, "torch": "2.11.0+" + variant, "demucs": "4.1.0", "model": "htdemucs_ft", "python": "3.14.11",
            "installedAt": "2026-12-13T12:00:00", "seconds": 122.0, "size": size, "device": device or ("cpu" if variant == "cpu" else "gpu"),
            "gpuName": gpu_name}


def sep_status(installed=False, pack=None, job=None, resume=None, gpu=None, free=FREE, stage=None, missing=None, changes=None, update_bytes=0,
               warnings=(), dir=DIR, path_too_long=False, installing=None, removing=False, variant=None, shared=None, anp_uses=False, others=None,
               other=None):
    """状態の応答（sep_pack.SepPack.status の形）。shared＝{"app","via"}（ANP 等の場所の部品を使っている）・anp_uses＝ANP も使う部品・
    others＝[{"app","mine","dir","size"}]（ほかの場所にも同じ部品）・other＝{"app","what"}（ほかのアプリが使っている＝busy.other）"""
    v = {k: dict(x, enough=free >= x["need"]) for k, x in _sizes().items()}
    running = bool(job and job["state"] == "running")
    return {"ok": True, "dir": dir, "installed": installed, "stage": stage or ("none" if installed else "required"),
            "variant": variant or (pack or {}).get("variant") or (resume or {}).get("variant"),
            "missing": missing if missing is not None else ([] if installed else (["halfway"] if resume else ["notYet"])),
            "changes": changes or [], "updateBytes": update_bytes, "resume": resume, "pack": pack, "warnings": list(warnings),
            "gpu": gpu or GPU_CU128, "free": free, "pathTooLong": path_too_long, "variants": v, "job": job,
            "busy": {"installing": running if installing is None else installing, "separating": 0, "removing": removing, "other": other},
            "shared": shared, "anpUses": anp_uses, "others": others or []}


_MOCK_JS = r"""(()=>{ const A=window.__sep=window.__sep||{calls:[],q:{},go:{}};
  A.calls.length=0; A.q=%Q%; A.go={};
  if(!A.installed){ A.installed=true; const of=window.fetch.bind(window);
    window.fetch=async function(url,opt){ const u=String(url), m=u.match(/^(?:\.?\/)?__separator\/([A-Za-z]+)/);
      if(!m) return of(url,opt);
      const act=m[1], body=opt&&opt.body; let parsed=null; try{ parsed=JSON.parse(body); }catch(_){}
      A.calls.push({act,body:parsed,headers:(opt&&opt.headers)||{}});
      const q=A.q[act]; let r=Array.isArray(q)?(q.length>1?q.shift():q[0]):q;
      if(r===undefined||(r&&r.pass)) return of(url,opt);
      if(r&&r.waitFor){ const f=r.waitFor; while(!A.go[f]) await new Promise(res=>setTimeout(res,30)); r=r.then; }
      if(r&&r.netErr) throw new TypeError('Failed to fetch');
      const status=(r&&r.http)||200, b=(r&&r.http)?r.body:r;
      return new Response(JSON.stringify(b),{status,headers:{'content-type':'application/json'}}); }; }
  return true; })()"""


def sep_mock(ed, status=None, install=None, cancel=None, remove=None):
    """/__separator/* の応答を差し替える（渡さなかった動作は本物へ通す）。status は 1 つかリスト"""
    q = {}
    for k, v in (("status", status), ("install", install), ("cancel", cancel), ("remove", remove)):
        if v is not None:
            q[k] = v
    ed.js(_MOCK_JS.replace("%Q%", json.dumps(q, ensure_ascii=False)))


def sep_off(ed):
    ed.js("(A=>{ if(A){ A.q={}; A.go={}; } return true; })(window.__sep)")


def sep_go(ed, flag):
    ed.js(f"window.__sep.go[{json.dumps(flag)}]=true;true")


def sep_calls(ed, act=None):
    return [c for c in (ed.js("window.__sep?window.__sep.calls:[]") or []) if act is None or c["act"] == act]


def sep_phase(ed):
    return ed.js(f"(d=>d?d.dataset.phase:null)(document.querySelector({json.dumps(DLG)}))")


def wait_phase(ed, phase, label=None):
    wait_until(ed, f"(d=>!!d&&d.dataset.phase==={json.dumps(phase)})(document.querySelector({json.dumps(DLG)}))", label=label or f"部品を入れる画面: {phase}")


def wait_closed(ed):
    wait_until(ed, f"!document.querySelector({json.dumps(DLG)})", label="部品を入れる画面が閉じる")


def sep_text(ed, sel=""):
    """画面（か中の sel）の字（innerText）"""
    return ed.js(f"(e=>e?e.innerText:null)(document.querySelector({json.dumps(DLG + (' ' + sel if sel else ''))}))")


def sep_click(ed, sel):
    """画面の中の部品を本物のクリックで押す（画面の中が縦に送られている時は、見える所へ出してから）"""
    from analysis_helpers import click_sel
    ed.js(f"(e=>{{ if(e) e.scrollIntoView({{block:'nearest'}}); return 1; }})(document.querySelector({json.dumps(DLG + ' ' + sel)}))")
    click_sel(ed, f"{DLG} {sel}")


def open_from_menu(ed):
    """メニュー「環境設定」→「打点の解析の部品…」"""
    from analysis_helpers import click_sel
    click_sel(ed, "#mbSettings")
    click_sel(ed, ".mbMenu button[data-act=sepinstall]")
    wait_until(ed, f"!!document.querySelector({json.dumps(DLG)})", label="部品を入れる画面")


def open_from_prefs(ed):
    """環境設定のアプリケーションのタブの［打点の解析の部品…］（タブの中を送って見える所へ出してから押す）"""
    from analysis_helpers import click_sel
    ed.js("document.getElementById('sepInstallBtn').scrollIntoView({block:'center'});true")
    ed.wait(0.2)
    click_sel(ed, "#sepInstallBtn")
    wait_until(ed, f"!!document.querySelector({json.dumps(DLG)})", label="部品を入れる画面")


def sep_close(ed):
    sep_click(ed, "#siClose")
    wait_closed(ed)


def sep_tour(ed, scan):
    """英語表示の点検（english_ui_helpers.tour）用: 部品を入れる画面の段（入れる前・続きから・失敗・入れている・入っている・おすすめの更新・
    消す前の確かめ・種類を変える・消している）。環境設定の［打点の解析の部品…］から開く（呼ぶ前に環境設定のアプリケーションのタブを開いておく）。
    最後に差し替えをやめて閉じる"""
    sep_mock(ed, status=sep_status(gpu=GPU_LOWMEM, resume={"variant": "cpu", "stage": "download", "downloaded": 2 * 10 ** 8, "total": 5 * 10 ** 8},
                                   job=sep_job("error", error="net.cert", detail="SSL: CERTIFICATE_VERIFY_FAILED"), path_too_long=True, free=10 ** 9))
    open_from_prefs(ed)
    wait_phase(ed, "choose")
    ed.js(f"document.querySelector('{DLG} details.siDetail').open=true;true")
    scan(ed, "部品を入れる画面（入れる前・続きから・失敗）")
    sep_mock(ed, status=sep_status(job=sep_job(file="torch-2.11.0+cpu-cp314-cp314-win_amd64.whl")), install=sep_status(job=sep_job()))
    sep_click(ed, "#siInstall")
    wait_phase(ed, "installing")
    scan(ed, "部品を入れる画面（入れている）")
    done = sep_status(installed=True, stage="recommended", pack=sep_pack_info("cu128", device="cpu", gpu_name=None),
                      warnings=["noGpu", "torchVer"], update_bytes=2 * 10 ** 6,
                      changes=[{"name": "numpy", "have": "2.5.3", "want": "2.5.4", "why": "diff", "required": False, "size": 2 * 10 ** 6}],
                      job=sep_job("done", stage="done", progress=1.0))
    sep_mock(ed, status=done)
    wait_phase(ed, "installed")
    sep_click(ed, "#siRemove")
    scan(ed, "部品を入れる画面（入っている・消す前の確かめ）")
    sep_click(ed, "#siRemoveNo")
    sep_click(ed, "#siChange")
    wait_phase(ed, "choose")
    scan(ed, "部品を入れる画面（種類を変える）")
    sep_click(ed, "#siBack")
    wait_phase(ed, "installed")
    sep_mock(ed, status=done, remove={"waitFor": "rm", "then": sep_status()})
    sep_click(ed, "#siRemove")
    sep_click(ed, "#siRemoveYes")
    wait_phase(ed, "removing")
    scan(ed, "部品を入れる画面（消している）")
    sep_go(ed, "rm")
    wait_phase(ed, "choose")
    sep_close(ed)
    # ANP と共通の部品（ANP の場所の部品・ほかのアプリが使用中・ほかの場所にも同じ部品）
    sep_mock(ed, status=shared_status(other={"app": "anp", "what": "separate"}))
    open_from_prefs(ed)
    wait_phase(ed, "installed")
    sep_click(ed, "#siRemove")
    scan(ed, "部品を入れる画面（ANP と共通・消す前の確かめ）")
    sep_click(ed, "#siRemoveNo")
    sep_click(ed, "#siChange")
    wait_phase(ed, "choose")
    scan(ed, "部品を入れる画面（ANP と共通・種類を変える）")
    sep_off(ed)
    sep_close(ed)


def shared_status(**kw):
    """ANP の場所の部品を使っている状態（ANP と共通・別の場所の NLM にも同じ部品）。画面テスト・英語の点検用"""
    return sep_status(installed=True, pack=sep_pack_info("cpu"), dir=ANP_DIR, shared={"app": "anp", "via": "anp"}, anp_uses=True,
                      others=[{"app": "nlm", "mine": False, "dir": "E:\\NLM2\\plugins\\separator", "size": 1_038_005_417}], **kw)
