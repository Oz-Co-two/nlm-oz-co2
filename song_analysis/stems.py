"""分けた音（歌・ドラム・ベース・その他の 4 つの音のファイル）の置き場・控えと、分ける部品の口（打点の仕事＝service.py が使う）。

- 分けた音の控え: 解析の置き場（service の root＝OS の一時フォルダの下の NLM-analysis/）の stems/<音源の id>/<名前>.flac（.wav も読む）。
  音源の id は中身の SHA-256（同じ曲なら同じ控え）。分けるのは重い（GPU で約 1 分・CPU では数分〜）ので、音源（1 日）より長く残す
  （最後に使ってから KEEP_SEC・合計 KEEP_BYTES を超えた分は古い順に消す）。
- 拾った打点の控え: onsets/<音源の id>.json（{calc, src, onsets}）。拾い方の版 calc が違えば・分けた音が変わった（src＝更新時刻と大きさ）なら作り直す。
- 分けた音の波形の控え: waves/<音源の id>.json（stem_wave.py＝打点モードのラインの後ろに描く大きさの列・約 180KB）。決まりは拾った打点の控えと同じ。
- 分けた音は打点モードの「パートの音を聞く」（🎧）でも、そのまま画面へ渡す（serve.py の /__analysis/stems・stem・sizes・part_file）。
- 分ける部品の口は separator() の 1 つ（分ける関数を返す・無ければ None＝画面へ no-separator）。利用者が入れた部品（パック）があれば
  それで分ける（sep_pack.py＝パック専用の Python で separator/separate.py を別のプロセスで動かす・2026-12-13）。
  開発用の道（環境変数・exe では使わない・JS から場所を渡せない・決めてあればパックより先に使う）:
  - NLM_DEV_STEMS＝分けた音のフォルダ（4 つの音のファイルがあればどの音源にもそれを使う）か、その親（<曲>/<名前>.flac と <曲>/source/<元の音源>
    のフォルダを並べた所＝元の音源の SHA-256 が同じ曲の分けた音を使う。Auto Note Plotter の cache/ の形）。読むだけ。
  - NLM_DEV_SEPARATOR（分ける部品を入れた Python）と NLM_DEV_SEPARATOR_SCRIPT（`<script> <音源> --out <フォルダ>` で 4 つの音を書くスクリプト・
    例 Auto Note Plotter の tools/separate.py）。別のプロセスで動かす（分ける部品＝PyTorch 等を NLM のプロセスに読み込まない）。

標準ライブラリだけで読み込める（serve.py の起動を遅くしない）。
"""
import collections
import functools
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

STEMS = ('vocals', 'drums', 'bass', 'other')   # 分けた音の名前（onsets.STEMS と同じ）
NEED = ('vocals', 'drums', 'other')             # 無いと拾えない物（ベースは無くてもよい）
EXTS = ('flac', 'wav')
KEEP_SEC = 14 * 86400        # 分けた音の控えを残す時間（最後に使ってから）
KEEP_BYTES = 4 * 1024 ** 3   # 分けた音の控えの合計の上限
RAW_KEEP_SEC = 60 * 86400    # 拾った打点・波形の控え（小さい）を残す時間
PART_SEC = 6 * 3600          # 分けている途中のフォルダ（落ちた等で残った物）を残す時間
SRC_TOL_NS = 2_000_000_000   # 分けた音の更新時刻のずれの許し（FAT・exFAT への写しは時刻が丸まる＝要らない計算し直しをしない）
_ID = re.compile(r'[0-9a-f]{64}')
_DEV_HASH = {}               # 開発用: 元の音源の (場所, 大きさ, 更新時刻) → SHA-256


class SeparateError(Exception):
    """分けるのに失敗した（detail＝子のプロセスの出力の終わり等。画面へは種類 separate-failed だけ）。
    gone＝分ける部品が無くなった（ほかのアプリが消した・入れ替えた＝画面へは no-separator）"""

    def __init__(self, detail='', gone=False):
        super().__init__(detail)
        self.detail = detail
        self.gone = bool(gone)


def _dev():
    """開発用の道を使ってよいか（exe＝凍結した時は使わない）"""
    return not getattr(sys, 'frozen', False)


def stems_dir(root, aid):
    return os.path.join(root, 'stems', aid)


def raw_cache(root, aid):
    return os.path.join(root, 'onsets', aid + '.json')


def wave_cache(root, aid):
    return os.path.join(root, 'waves', aid + '.json')


def find_in(folder):
    """フォルダの分けた音 {名前: ファイル}（vocals・drums・other が無ければ None）"""
    out = {}
    for k in STEMS:
        for e in EXTS:
            p = os.path.join(folder, f'{k}.{e}')
            if os.path.isfile(p):
                out[k] = p
                break
    return out if all(k in out for k in NEED) else None


def find(root, aid):
    """音源の id の分けた音（控え → 開発用の NLM_DEV_STEMS の順・無ければ None）"""
    if not isinstance(aid, str) or not _ID.fullmatch(aid):
        return None
    got = find_in(stems_dir(root, aid))
    if got:
        return got
    return dev_stems(aid)


def dev_stems(aid):
    """開発用: NLM_DEV_STEMS の分けた音（上の説明）"""
    base = os.environ.get('NLM_DEV_STEMS') if _dev() else None
    if not base or not os.path.isdir(base):
        return None
    got = find_in(base)
    if got:
        return got
    for sub in sorted(glob.glob(os.path.join(glob.escape(base), '*', ''))):
        got = find_in(sub)
        if not got:
            continue
        for p in glob.glob(os.path.join(glob.escape(sub), 'source', '*')):
            if os.path.isfile(p) and _sha_file(p) == aid:
                return got
    return None


def _sha_file(p):
    st = os.stat(p)
    k = (os.path.abspath(p), st.st_size, st.st_mtime_ns)
    h = _DEV_HASH.get(k)
    if h is None:
        d = hashlib.sha256()
        with open(p, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''):
                d.update(b)
        h = _DEV_HASH[k] = d.hexdigest()
    return h


def src(paths):
    """分けた音の {名前: [更新時刻 ns, 大きさ]}（拾った打点の控えの鍵）"""
    out = {}
    for k, p in sorted(paths.items()):
        try:
            st = os.stat(p)
        except OSError:
            continue
        out[k] = [st.st_mtime_ns, st.st_size]
    return out


def src_ok(saved, now):
    """控えの src が今の分けた音と同じか（同じ名前・大きさが同じ・時刻が SRC_TOL_NS 以内＝時刻を保つ写し・引っ越しでは作り直さない）"""
    return (isinstance(saved, dict) and set(saved) == set(now)
            and all(isinstance(saved[k], list) and len(saved[k]) == 2 and saved[k][1] == now[k][1]
                    and isinstance(saved[k][0], int) and abs(saved[k][0] - now[k][0]) <= SRC_TOL_NS for k in now))


def label(paths):
    """分けた部品の名前（分けた音のフォルダの separate.json の model・無ければ ''）"""
    try:
        with open(os.path.join(os.path.dirname(paths['vocals']), 'separate.json'), encoding='utf-8') as f:
            m = json.load(f).get('model')
        return m[:40] if isinstance(m, str) else ''
    except (OSError, ValueError, AttributeError, KeyError):
        return ''


def sizes(paths):
    """分けた音の {名前: 大きさ（バイト）}（打点モードのパートの音を聞く＝serve.py の /__analysis/stems）。読めない物は入れない"""
    out = {}
    for k in STEMS:
        p = paths.get(k)
        if not p:
            continue
        try:
            out[k] = os.path.getsize(p)
        except OSError:
            pass
    return out


def part_file(root, aid, part):
    """音源の id の 1 つのパートの分けた音のファイル（無い・名前が 4 つ以外なら None）。場所は控え（か開発用の道）から決める＝JS から受けない"""
    if part not in STEMS:
        return None
    got = find(root, aid)
    return got.get(part) if got else None


def touch(root, aid):
    """控えの分けた音を使った（片付けの目安）: 控えのフォルダ（stems/<id>/）の時刻だけを新しくする。分けた音のファイルの時刻は
    変えない（src＝拾った打点の控えの鍵が変わる）。開発用の NLM_DEV_STEMS の物には触らない（読むだけ）"""
    d = stems_dir(root, aid)
    if os.path.isdir(d):
        try:
            os.utime(d, None)
        except OSError:
            pass


# ---- 分ける部品の口 ----

def separator():
    """分ける関数 fn(src, out_dir, progress) か None（無い）。fn は src（libsndfile で読める音源のファイル）を分けて out_dir に
    vocals・drums・bass・other の .flac（か .wav）を書く。progress(0〜1) は呼ばれるたびに取り消しを確かめ、取り消されていれば例外を
    上げる＝fn は後片付け（子のプロセスを止める）をしてそのまま上へ通す。失敗は SeparateError。
    progress は step(名前) を持つことがある（'wait'＝ほかのアプリが部品を使い終わるのを待っている・'separate'＝分けている・打点の仕事の段）。
    開発用の道（NLM_DEV_SEPARATOR・NLM_DEV_SEPARATOR_SCRIPT・exe では使わない）→ 利用者が入れたパック（sep_pack・入れている間は None）の順"""
    if _dev():
        py, script = os.environ.get('NLM_DEV_SEPARATOR'), os.environ.get('NLM_DEV_SEPARATOR_SCRIPT')
        if py and script and os.path.isfile(py) and os.path.isfile(script):
            return functools.partial(_run_dev, py, script)
    from . import sep_pack
    return sep_pack.separator()


def _run_dev(py, script, src_path, out_dir, progress):
    """開発用: 別の Python で分けるスクリプトを動かす。出力の行の「NN%」を進み具合にする（行が来るたびに取り消しを確かめる）"""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([py, script, src_path, '--out', out_dir], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         text=True, encoding='utf-8', errors='replace', env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    tail = collections.deque(maxlen=20)
    try:
        for line in p.stdout:
            tail.append(line.rstrip())
            m = re.search(r'(\d{1,3})%', line)
            progress(min(1.0, int(m.group(1)) / 100) if m else 0.0)
        rc = p.wait()
    except BaseException:
        from . import sep_pack
        sep_pack._kill_tree(p)   # 子ごと止める（venv の python.exe は本物の Python を子に起動する＝それだけ止めると、子が書いているファイルがまだ開いていることがある）
        raise
    if rc != 0:
        raise SeparateError('\n'.join(tail)[-500:])


# ---- 片付け ----

def _size(folder):
    n = 0
    for p in glob.glob(os.path.join(glob.escape(folder), '*')):
        try:
            n += os.path.getsize(p)
        except OSError:
            pass
    return n


def clean(root, now=None, busy=()):
    """古い分けた音・打点と波形の控えを片付ける（busy＝使っている音源の id は残す）。消した数を返す"""
    now = time.time() if now is None else now
    removed = 0
    sd = os.path.join(root, 'stems')
    dirs = []
    for d in glob.glob(os.path.join(glob.escape(sd), '*')):
        name = os.path.basename(d)
        if not os.path.isdir(d) or name.split('.', 1)[0] in busy:
            continue
        try:
            mt = max([os.path.getmtime(d)] + [os.path.getmtime(p) for p in glob.glob(os.path.join(glob.escape(d), '*'))])
        except OSError:
            continue
        if '.part-' in name:
            if now - mt > PART_SEC:
                shutil.rmtree(d, ignore_errors=True)
                removed += 1
            continue
        dirs.append((mt, _size(d), d))
    total = sum(s for _, s, _ in dirs)
    for mt, size, d in sorted(dirs):   # 古い順
        if now - mt > KEEP_SEC or total > KEEP_BYTES:
            shutil.rmtree(d, ignore_errors=True)
            if not os.path.exists(d):
                removed += 1
                total -= size
    for p in [p for d in ('onsets', 'waves') for p in glob.glob(os.path.join(glob.escape(os.path.join(root, d)), '*'))]:
        try:
            if os.path.basename(p).split('.', 1)[0] not in busy and now - os.path.getmtime(p) > RAW_KEEP_SEC:
                os.remove(p)
                removed += 1
        except OSError:
            pass
    return removed
