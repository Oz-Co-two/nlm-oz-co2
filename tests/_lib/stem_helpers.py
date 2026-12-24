"""パートの音を聞く（打点モードの溝の 🎧＝ソロ・js/onsets/stem-play.js・2026-12-13）のテスト部品（e2e_nle/test_stem_play.py・画面テスト・英語表示の点検で使う）。

分けた音の控えは、テストのサーバー（同じプロセスの serve）の解析の置き場（serve.ANALYSIS.root）を一時フォルダへ差し替えて、そこへ作り物を置く
（利用者の本物の一時フォルダの NLM-analysis/ を使わない・汚さない）。作り物はパートごとに高さの違うサイン波のステレオ FLAC（既定 44.1kHz）。
素材 basic・rich の音源は tools/fixtures/basic.wav（22.05kHz・モノラル・16 秒）＝分けた音の速さ・チャンネルが元と違う。
- use_root(ed) / restore_root(ed): 解析の置き場を一時フォルダへ／元へ（テストの最後に restore_root を呼ぶ）
- song_id(): 素材の音源の id（中身の SHA-256＝serve.py の upload・stem-play.js が計算する値と同じ）
- put_stems(ed, names=…, secs=16.0, sr=44100): 素材の音源の id の分けた音を置く（names の分だけ）
- load_song(ed): 素材の音源を読み直す（applyProject で開き直すと音源は外れる）
- drop_stems(ed): 置いた分けた音を消す（片付けで消えた・別の PC の場面）
- stems(ed): 状態（window._dbgApp.stems()）
- solo_btn(ed, line) / solo_click(ed, line): 打点モードの溝の 🎧（onsetScreen の btns の kind 'solo'）
- stem_pass(): ana_mock に渡す「パートの音の API は本物のテストのサーバーへ通す」の応答
"""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path

from e2e_helpers import wait_until

ROOT = Path(__file__).resolve().parents[2]
SONG = ROOT / "tools" / "fixtures" / "basic.wav"
FREQ = {"vocals": 660.0, "drums": 110.0, "bass": 55.0, "other": 440.0}


def song_id():
    return hashlib.sha256(SONG.read_bytes()).hexdigest()


def use_root(ed):
    """テストのサーバーの解析の置き場を一時フォルダへ（元は ed._stem_root_orig に控える）"""
    svc = ed._serve.ANALYSIS
    if getattr(ed, "_stem_root_orig", None) is None:
        ed._stem_root_orig = svc.root
    ed._stem_tmp = tempfile.mkdtemp(prefix="nlm_stem_test_")
    svc.root = ed._stem_tmp
    return ed._stem_tmp


def restore_root(ed):
    orig = getattr(ed, "_stem_root_orig", None)
    if orig is not None:
        ed._serve.ANALYSIS.root = orig
        ed._stem_root_orig = None
    tmp = getattr(ed, "_stem_tmp", None)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
        ed._stem_tmp = None


def put_stems(ed, names=("vocals", "drums", "bass", "other"), secs=16.0, sr=44100, decay=0):
    """素材の音源の id の分けた音（作り物のステレオ FLAC）を、差し替えた置き場の stems/<id>/ に置く。
    decay＞0 なら 0.5 秒ごと（素材の 1 拍）に鳴り直して小さくなる音（波形の形が見える・大きいほど早く消える）"""
    import numpy as np   # .venv-build（打点の部品）
    import soundfile as sf
    d = Path(ed._serve.ANALYSIS.root, "stems", song_id())
    d.mkdir(parents=True, exist_ok=True)
    tt = np.arange(int(secs * sr)) / sr
    for k in names:
        y = 0.2 * np.sin(2 * np.pi * FREQ[k] * tt) * np.exp(-decay * (tt % 0.5))
        sf.write(str(d / f"{k}.flac"), np.stack([y, y * 0.8], axis=1), sr, format="FLAC")
    return d


def load_song(ed):
    """素材の音源（basic.wav）を読み直す（applyProject で開き直すと音源は外れる・cdp.Editor.load_fixture と同じ道）"""
    ed.js("""(async()=>{ const blob=await (await fetch('tools/fixtures/basic.wav',{cache:'no-store'})).blob();
      const file=new File([blob],'basic.wav',{type:'audio/wav'});
      await window._dbg.rt.loadSongFromItem({isMusic:true,name:'basic',songFh:{getFile:async()=>file},info:{_beatsPerMinute:120}},0); return 1; })()""")
    wait_until(ed, "window._dbgApp.stems().songDur>0", label="音源")


def drop_stems(ed):
    shutil.rmtree(Path(ed._serve.ANALYSIS.root, "stems", song_id()), ignore_errors=True)


def stem_pass():
    """ana_mock の上書き（動作ごとの応答）: パートの音の API は本物のテストのサーバーへ通す"""
    return {"stems": {"pass": True}, "stem": {"pass": True}, "separate": {"pass": True}, "stemWave": {"pass": True}}


def stems(ed):
    return ed.js("window._dbgApp.stems()")


def solo_btn(ed, line):
    s = ed.js("window._dbgApp.onsetScreen(null)")
    b = next((b for b in s["btns"] if b["kind"] == "solo" and b["line"] == line), None)
    assert b, f"溝の 🎧 が見つかりません: {line}"
    return b


def solo_click(ed, line):
    b = solo_btn(ed, line)
    ed.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    ed.wait(0.1)


def wait_active(ed, want, label=None):
    """鳴らしているパート（active）が want（並び・None＝全部の音）になるまで待つ"""
    import json
    wait_until(ed, f"JSON.stringify(window._dbgApp.stems().active)==={json.dumps(json.dumps(want, separators=(",", ":")))}", label=label or f"鳴らすパート {want}")


def stem_tour(ed, scan):
    """英語表示の点検（english_ui_helpers.tour → onset_helpers.onset_tour）用: 溝の 🎧 のツールチップ・札（Music の行・再生のツールバー）・
    分けた音が無い時の「もう一度分ける」の画面。打点モードで呼ぶ。最後に全部の音へ戻し、置き場を元へ"""
    from analysis_helpers import ana_mock
    use_root(ed)
    try:
        put_stems(ed, names=("vocals", "drums", "other"), secs=4.0, sr=22050)
        ana_mock(ed, **stem_pass())
        b = solo_btn(ed, "vocal")
        ed.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2); ed.wait(0.3)
        scan(ed, "パートの音: 溝の 🎧 のツールチップ")
        solo_click(ed, "vocal")
        solo_click(ed, "drums")
        wait_active(ed, ["vocal", "drums"])
        scan(ed, "パートの音: 歌＋ドラムだけの札（Music の行・再生のツールバー）")
        solo_click(ed, "bass")   # ベースは無い（分けた音に無いパート）＝知らせ
        wait_until(ed, "!window._dbgApp.stems().want.includes('bass')&&document.getElementById('errToast').style.display==='block'", label="ベースは無い")
        scan(ed, "パートの音: 分けた音に無いパートの知らせ")
        take_errors(ed, "The split audio of this song has no")   # 想定どおりのエラー表示（showErr は console.error も出す）
        take_errors(ed, "この曲の分けた音に")
        ed.js("document.getElementById('stemChipT').click();true")
        wait_active(ed, None, "札で全部の音へ")
        drop_stems(ed)
        forget(ed)
        solo_click(ed, "other")
        wait_until(ed, "!!document.querySelector('#dirtyDlg[data-dlg=stemSplit]')", label="もう一度分ける画面")
        scan(ed, "パートの音: 分けた音が無い時の「もう一度分ける」の画面")
        ed.js("document.querySelector('#dirtyDlg[data-dlg=stemSplit] #ssCancel').click();true")
        wait_until(ed, "!document.querySelector('#dirtyDlg[data-dlg=stemSplit]')", label="画面が閉じる")
    finally:
        restore_root(ed)


def take_errors(ed, part):
    """console.error のうち part を含むもの（想定どおりのエラー表示）を取り除く（t.no_errors() で誤検知しないため・nle_helpers.take_errors と同じ）"""
    ed.wait(0.05)
    keep = []
    for e in ed._events:
        p = e.get("params", {})
        if e.get("method") == "Runtime.consoleAPICalled" and p.get("type") == "error" and \
                any(part in str(a.get("value", "")) for a in p.get("args", [])):
            continue
        keep.append(e)
    ed._events[:] = keep


def forget(ed):
    """覚えている「分けた音のあるなし」・読んだ音を忘れさせる（置いた物を消した後・stem-play.js は曲ごとに 1 回だけ聞く）＝曲を読み直したのと同じ（外す）"""
    ed.js("window._dbg.rt.stemPlay&&window._dbg.rt.stemPlay.reset();true")
