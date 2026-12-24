# SPDX-License-Identifier: MIT
# このファイルだけ MIT License（NLM のほかの所は GPLv3）。音を分ける部品（PyTorch の NVIDIA・Intel の部品）を読み込むのはこのファイルを
# 動かす別のプロセスだけで、NLM の本体（GPLv3）とはコマンドの引数とファイルでやり取りする（THIRD_PARTY_NOTICES.txt の第4部）。
# このファイルは NLM の本体のコードを読み込まない＝本体のコードを足さないこと。
# Auto Note Plotter（ANP・同じ作者）の tools/separate.py（MIT）を写して NLM 用に直した物（2026-12-13・ANP の d7fb3e3 の物）。
#
# Copyright (c) 2026 Auto Note Plotter contributors
# Copyright (c) 2026 Non-Linear Mapper (Oz-Co2) contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files
# (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge,
# publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so,
# subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
# MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR
# ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH
# THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""曲を「歌・ドラム・ベース・その他」の音に分ける（学習済みの音源分離 Demucs）。曲ごとに1回だけ動かし、結果を保存する。

重い部品（PyTorch・Demucs）は NLM の本体と分けて、利用者が入れたパック（separator/sep_install.py が入れる・パック専用の Python）で動かす。
NLM（song_analysis/sep_pack.py）は `<パックの python.exe> -I separator/separate.py <音源> --out <フォルダ> [--shifts 1]` で別のプロセスとして呼ぶ。

使い方: <パックの python.exe> -I separate.py <音源> --out <フォルダ> [--model htdemucs_ft] [--shifts 2]
        まとめて: separate.py --list <一覧>（1行に「音源<TAB>出力のフォルダ」・モデルの読み込みは1回・separate.json がある曲は飛ばす）
出力: <out>/vocals.flac・drums.flac・bass.flac・other.flac（元の音源と同じ長さ・44.1kHz（元が 48kHz 等でも）・ステレオ）と separate.json（使ったモデル等）。
分離そのものは学習済みのモデル（AI）だが、出てくるのは音だけ。打点はこの音から NLM が計算で拾う（docs/開発メモ/打点.md）。
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

# 終わりだけが壊れた音源（最後のフレームが切れたまま ID3v1 のタグが続く MP3 等）は読めた所まで使う（2026-11-11・ANP の automap/sfread.py と
# 同じ決まり＝このファイルは本体を読み込めないので自前で持つ）。見出しの長さの残りがこれ未満で読めなくなったら「終わりが壊れている」
TAIL_SEC = 3.0
STEP = 1152   # 読み直す単位（MP3 の 1 フレーム）

# ---- 出す文（日本語・英語）: キー → (日本語, 英語)。言語は環境変数 NLM_SEP_LANG（ja で始まれば日本語・ほかの言語は英語・'auto' は OS で）か
# OS の表示言語（日本語なら日本語・ほかは英語）。このファイルは本体を読み込めない（MIT）＝表を自前で持つ（sep_install.py の TEXT・text_lang と同じ決まり）。
# NLM は英語（NLM_SEP_LANG=en）で動かし、行の「Separating NN%」を進み具合として読むだけ（文は画面に出さない・sep_pack.py）
TEXT = {
    'sep.split.prep': ('分ける準備（部品とモデル {model} を読み込む）', 'Preparing to separate (loading the components and the model {model})'),
    'sep.split.fail': ('{i}/{n} {out} 失敗: {err}', '{i}/{n} {out} failed: {err}'),
    'sep.split.models': ('{n} つのモデル', '{n} models'),
    'sep.split.shifts': ('それぞれ {n} 回ずらして', 'each shifted {n} times'),
    'sep.split.runs': ('曲の全体を {runs} 回計算して平均する（{how}）', 'Computing the whole song {runs} times and averaging ({how})'),
    'sep.split.once': ('曲の全体を 1 回計算する', 'Computing the whole song once'),
    'sep.split.few': ('残りわずか', 'almost done'),
    'sep.split.left': ('残り約 {t}', 'about {t} left'),
    'sep.split.measure': ('残りを測っている', 'estimating the time left'),
    'sep.split.pct': ('音を分ける {pct}%・{left}', 'Separating {pct}%, {left}'),
    'sep.split.runsDone': ('（{runs} 回の計算のうち {done} 回済み）', ' ({done} of {runs} runs done)'),
    'sep.split.runsNow': ('（{runs} 回の計算のうち {run} 回済み・{next} 回目 {f}%）', ' ({run} of {runs} runs done, run {next} at {f}%)'),
    'sep.split.end': ('音を分ける 100%（{runs} 回の計算が済んだ・{took} かかった）', 'Separating 100% ({runs} runs done, took {took})'),
    'sep.split.end1': ('音を分ける 100%（{took} かかった）', 'Separating 100% (took {took})'),
    'sep.split.cut': ('音源の終わりが壊れていて最後まで読めないので、読めた所（{sec} 秒）まで使う: {name}',
                      'The end of the audio file is damaged and cannot be read to the end, so the readable part ({sec} s) is used: {name}'),
    'sep.split.write': ('分けた音を書いている（歌・ドラム・ベース・その他）', 'Writing the separated stems (vocals, drums, bass, other)'),
    'sep.split.sep': ('・', ', '),
    'sep.split.hList': ('1行に「音源<TAB>出力のフォルダ」の一覧（まとめて分ける）', 'list with one "audio<TAB>output folder" per line (separate them all)'),
    'sep.split.hModel': ('htdemucs_ft（4つのモデルの平均・既定）／htdemucs（速い）', 'htdemucs_ft (average of 4 models, default) / htdemucs (faster)'),
    'sep.split.hShifts': ('少しずつずらして平均する回数（多いほど良く遅い）', 'number of shifted runs to average (more is better but slower)'),
}
_HOLE = re.compile(r'\{([A-Za-z0-9_]+)\}')


def text_lang():
    """文の言語 'ja' か 'en'（環境変数 NLM_SEP_LANG → OS の表示言語）"""
    env = (os.environ.get('NLM_SEP_LANG') or '').strip().lower()
    if env and env != 'auto':
        return 'ja' if env.startswith('ja') else 'en'
    try:
        import ctypes
        return 'ja' if (int(ctypes.windll.kernel32.GetUserDefaultUILanguage()) & 0x3FF) == 0x11 else 'en'
    except (AttributeError, OSError, ValueError, ImportError):
        import locale
        loc = (locale.getlocale()[0] or os.environ.get('LANG') or '').lower()
        return 'ja' if loc.startswith(('ja', 'japanese')) else 'en'


def _t(key, **v):
    """キーの文を今の言語で（穴 {name} は 1 回で値に）"""
    ja, en = TEXT[key]
    return _HOLE.sub(lambda m: str(v[m.group(1)]) if m.group(1) in v else m.group(0), ja if text_lang() == 'ja' else en)


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser()
    p.add_argument('audio', nargs='?')
    p.add_argument('--list', help=_t('sep.split.hList'))
    p.add_argument('--model', default='htdemucs_ft', help=_t('sep.split.hModel'))
    p.add_argument('--shifts', type=int, default=2, help=_t('sep.split.hShifts'))
    p.add_argument('--out')
    a = p.parse_args(argv)
    print(_t('sep.split.prep', model=a.model), flush=True)
    import torch
    from demucs.api import Separator
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    if a.list:
        jobs = [ln.split('\t') for ln in Path(a.list).read_text(encoding='utf-8').splitlines() if '\t' in ln]
        sep = Separator(model=a.model, device=dev, shifts=a.shifts, progress=False)
        for i, (src, out) in enumerate(jobs):
            if (Path(out) / 'separate.json').exists():
                continue
            try:
                info = one(sep, Path(src), Path(out), a, dev)
                print(f'{i + 1}/{len(jobs)} {out} {info["took"]}s', flush=True)
            except Exception as e:   # 読めない音源などは飛ばして続ける
                print(_t('sep.split.fail', i=i + 1, n=len(jobs), out=out, err=e), flush=True)
        return
    if not a.audio or not a.out:
        p.error('audio and --out are required')
    src = Path(a.audio)
    out = Path(a.out)
    prog = Progress(a.shifts)   # Demucs の棒（progress=True）は計算の回ごとに 0→100% をくり返すので使わない
    sep = Separator(model=a.model, device=dev, shifts=a.shifts, progress=False, callback=prog)
    print(json.dumps(one(sep, src, out, a, dev, prog), ensure_ascii=False))


def _mmss(s):
    s = max(0, int(round(s)))
    return f'{s // 60}:{s % 60:02d}'


class Progress:
    """音を分ける計算の全体の進み具合を 1 行で（Demucs の Separator の callback・2026-11-11 利用者「何度も 100% になったり残りが何度も
    0 秒になるのがわかりにくい・全体の進み具合が見えればよい・個別の計算は括弧書きで、全体のうちの何個が終わったか」＝ANP で決めた形）。
    htdemucs_ft は 4 つのモデルの平均で、モデルごとに shifts 回ずらして曲の全体を計算する（4 × 2＝8 回・CPU の shifts 1 は 4 回）。
    Demucs の棒（tqdm）は 1 回ごとに 0→100% になり、そのたびに残りが 0 になっていた。
    → 「音を分ける 38%・残り約 0:35（8 回の計算のうち 3 回済み・4 回目 60%）」を \\r で同じ行に書き直す（NLM の sep_pack.py は \\r・\\n で
    区切った行の頭の割合を読む）。全体の割合＝(済んだ回＋今の回の
    進み)÷回の数（下がらない・100% は終わった時の 1 回だけ）・残り＝最初の区切りからの時間と全体の割合から。表示の失敗で分けるのを止めない"""

    def __init__(self, shifts, out=None, clock=time.monotonic, every=0.5):
        self.shifts = max(1, int(shifts or 0))
        self.out, self.clock, self.every = out, clock, every
        self.t0 = None       # 最初の区切りを始めた時刻（モデルの読み込みは入れない）
        self.runs = 1        # 計算の回の数（モデルの数 × ずらす回数）
        self.run = -1        # 今の回（0 から）
        self.prev = None     # 今の回で最後に始めた区切りの位置（フレーム）
        self.stride = 0      # 区切りの間（フレーム・回をまたいで使う）
        self.frac = 0.0      # 全体の割合（下げない）
        self.shown = None    # 最後に書いた時刻
        self.shown_run = -1  # 最後に書いた回
        self.width = 0

    def _write(self, s):
        o = self.out or sys.stdout
        o.write(s)
        o.flush()

    def __call__(self, d):
        try:
            self._step(d)
        except Exception:   # noqa: BLE001  （進み具合を出せなくても分けるのは続ける）
            pass

    def _step(self, d):
        now = self.clock()
        models = max(1, int(d.get('models') or 1))
        runs = models * self.shifts
        run = int(d.get('model_idx_in_bag') or 0) * self.shifts + int(d.get('shift_idx') or 0)
        length = max(1, int(d.get('audio_length') or 1))
        off = int(d.get('segment_offset') or 0)
        if self.t0 is None:
            self.t0, self.runs = now, runs
            how = [_t('sep.split.models', n=models)] if models > 1 else []
            how += [_t('sep.split.shifts', n=self.shifts)] if self.shifts > 1 else []
            self._write((_t('sep.split.runs', runs=runs, how=_t('sep.split.sep').join(how)) if runs > 1 else _t('sep.split.once')) + '\n')
        if run != self.run:
            self.run, self.prev = run, None
        if d.get('state') == 'start':
            if self.prev is not None and off > self.prev:
                self.stride = off - self.prev
            self.prev = off
            f = off / length
        else:   # 区切りを終えた＝次の区切りの頭まで（ずらした分だけ曲より少し長いので 1 で止める）
            f = (off + self.stride) / length
        f = min(1.0, max(0.0, f))
        self.frac = max(self.frac, min(1.0, (run + f) / runs))
        if not (run != self.shown_run or f >= 1 or self.shown is None or now - self.shown >= self.every):
            return
        self.shown, self.shown_run = now, run
        el = now - self.t0
        if self.frac >= 0.02 and el >= 2:
            rem = el * (1 - self.frac) / self.frac
            left = _t('sep.split.few') if rem < 5 else _t('sep.split.left', t=_mmss(rem))
        else:
            left = _t('sep.split.measure')
        text = _t('sep.split.pct', pct=min(99, int(self.frac * 100)), left=left)
        if runs > 1:
            text += (_t('sep.split.runsDone', runs=runs, done=run + 1) if f >= 1
                     else _t('sep.split.runsNow', runs=runs, run=run, next=run + 1, f=int(f * 100)))
        self.width = max(self.width, len(text))
        self._write('\r' + text.ljust(self.width))

    def done(self):
        """計算が済んだ（separate_tensor の後）: 100% の行で閉じる"""
        if self.t0 is None:
            return
        took = _mmss(self.clock() - self.t0)
        text = _t('sep.split.end', runs=self.runs, took=took) if self.runs > 1 else _t('sep.split.end1', took=took)
        self._write('\r' + text.ljust(self.width) + '\n')


def read_audio(src):
    """(音 (サンプル, チャンネル), 周波数, 終わりが壊れていたか)。sf.read で読めなかった時は 1 フレームずつ読み直し、読めなくなったのが
    終わり近くならそこまで（ffmpeg と同じ音・同じ位置で、切れた最後のフレームの分だけ短い）・途中が壊れた物は読めないエラーのまま"""
    try:
        wav, sr = sf.read(str(src), dtype='float32', always_2d=True)
        return wav, sr, False
    except sf.LibsndfileError:
        pass
    parts, n, cut = [], 0, False
    with sf.SoundFile(str(src)) as f:
        while True:
            try:
                b = f.read(STEP, dtype='float32', always_2d=True)
            except sf.LibsndfileError:
                if f.frames - n > TAIL_SEC * f.samplerate:
                    raise
                cut = True
                break
            if not len(b):
                break
            parts.append(b)
            n += len(b)
        wav = np.concatenate(parts) if parts else np.zeros((0, f.channels), np.float32)
        return wav, f.samplerate, cut


def one(sep, src, out, a, dev, prog=None):
    import torch
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    wav, sr, cut = read_audio(src)   # (サンプル, チャンネル)
    if cut:
        print(_t('sep.split.cut', sec=f'{len(wav) / sr:.2f}', name=src.name), flush=True)
    x = torch.from_numpy(np.ascontiguousarray(wav.T))
    _, stems = sep.separate_tensor(x, sr)
    if prog is not None:
        prog.done()
        print(_t('sep.split.write'), flush=True)
    for name, y in stems.items():   # 分けた音はモデルの標本化の周波数（44.1kHz）で書く（元が 48kHz 等でも、separate_tensor が変換する）
        y = y.cpu().numpy().T
        sf.write(str(out / f'{name}.flac'), np.clip(y, -1, 1), sep.samplerate, subtype='PCM_16')
    info = {'source': src.name, 'model': a.model, 'shifts': a.shifts, 'device': dev, 'sr': sep.samplerate, 'source_sr': sr,
            'seconds': round(len(wav) / sr, 3), 'took': round(time.time() - t0, 1), 'stems': sorted(stems)}
    (out / 'separate.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    return info


if __name__ == '__main__':
    main()
