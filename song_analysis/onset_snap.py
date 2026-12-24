"""打点の形（.nlmf に入れる・画面と ANP が読み書きする形）と、その確かめ・NLM の目盛りへの寄せ（numpy だけで動く・分ける部品は要らない）。

形の仕様は docs/開発メモ/打点.md（ここが正。形を変えたら VER・SNAP_VER を上げ、文書と tests/unit_py/test_onsets.py も直す）。

- 打点（onsets・VER）: 目盛りによらない「拾った物」。時刻は元の音源の秒を整数（UNIT＝128/22050 秒）で持つ（テンポ・無音追加・Music の配置を
  後で変えても付いてくる）。種類ごと（kick・snare・hihat・other・bass・vocal）に、時刻の差分 t・強さ s（0〜1000）、歌は長さ len・高さ midi・weak と、
  無くてもよい列（立ち上がり rise・谷 dip＝画面が弱い打点を出す順に使う）。
- 寄せた結果（snap・SNAP_VER）: 目盛り（grid＝画面の anaGrid と同じ値: bpm・leadMs・tp・mb・ms）に対して、打点ごとに寄せた先の NLM の拍（1/12 拍の
  整数 q）・寄せる前の位置との差 e など。目盛りが変われば寄せ直す（snap(onsets, grid)＝速い）。歌は、前の音符にまとめた物も
  「弱い打点」として印 m 付きで残す（量のつまみを上げた時だけ使う）。

寄せ方は Auto Note Plotter（同じ作者）の automap/rhythm.py の analyze・_bias・vocal_lag・snap_vocals・merge_phantoms・_bass を移した物
（2026-12-13・以後はここが正・GPLv3 のみ）。違いは NLM のテンポパート・無音追加・Music の配置を扱うこと: 元の音源の秒→拍は画面の
audioPosAtBeat の逆（beatToTimeTM・timeToBeatTM と同じ式）、ドラムのずれ・歌とベースの遅れは秒で測って秒で引く、歌の寄せ方の減点は
その所の BPM（テンポパートの無い曲では ANP と同じ答え）。

答えを変えない決まり: 行列の掛け算（@・np.dot・matmul 等）を使わない（BLAS はスレッドの数で答えの最後の桁が変わる）。
"""
import math

import numpy as np

VER = 1                     # 打点の形の版（.nlmf の onsets.ver）
SNAP_VER = 2                # 寄せた結果の形の版（snap.ver）。2＝歌の m（前の音符にまとめた物も残す）
UNIT = [128, 22050]         # 時刻の単位の既定: 整数 × 128 / 22050 秒（onsets.HOP / onsets.SR・約 5.8ms）
KINDS = ('kick', 'snare', 'hihat', 'other', 'bass', 'vocal')
FIELDS = {k: ('t', 's') for k in KINDS}
FIELDS['vocal'] = ('t', 's', 'len', 'midi', 'weak')
OPT_VOCAL = ('rise', 'dip')  # 歌の、無くてもよい列（拾い方の版 1 の物・ANP が作った物には無い）。2 つそろった時だけ使う
S_MAX = 1000                # 強さの整数の上限（1000＝1.0）
MIDI_MUL = 10               # 歌の高さの整数＝MIDI の番号 × 10（0＝分からない）
RISE_MUL, RISE_MAX = 1000, 2000   # 歌の立ち上がりの整数＝値 × 1000（切り捨て＝0.9 以上かどうかが変わらない）・上は 2.0 で切る
DIP_MUL, DIP_MAX = 10, 200        # 歌の谷の整数＝dB × 10（切り捨て）・±20dB で切る
Q = 12                      # 寄せた先の拍の整数＝拍 × 12（1/4 拍と 1/3 拍の目盛りが両方とも整数になる）
E_MUL = 1000                # 寄せる前の位置との差・歌の長さの整数＝拍 × 1000

# ファイル由来として読む時の上限（他人の .nlmf・ANP から送られた物を信用しない）
MAX_PER_KIND = 100000
MAX_TOTAL = 300000
MAX_DUR = 4 * 3600          # 元の音源の長さ（秒）
MAX_TP = 4096               # テンポパートの数
MAX_SEGS = 4096             # Music の区間の数
MAX_ABS = 1e7               # 目盛りの数の大きさ
END_SLACK = 64              # 時刻が元の音源の長さを越えてよい分（時刻の整数・約 0.37 秒）

# 寄せ方の決まり（ANP の rhythm.py と同じ値）
STRONG_S = 400              # ドラムのずれを測るキック・スネアの強さ（これより強い物）
VOCAL_MIN_S = 300           # 歌・ベースの遅れを測る打点の強さの下限・merge_phantoms で「鳴っている」とみるドラムと楽器の強さの下限
VOCAL_LAG_MAX = 0.04        # 歌の遅れの上限（秒・歌の無い曲などで外れた値を使わない）
BASS_LAG_MAX = 0.05         # ベースの遅れの上限（秒）
GRID_KINDS = ('kick', 'snare', 'hihat', 'other')   # 1/4 拍と 1/3 拍の近い方へ寄せる（歌・ベースは迷ったら強い位置へ＝snap_vocals）
PITCH_MOVE = 2 * MIDI_MUL   # まとめた歌の音符を「高さが変わった」（m=2）とみる差（2 半音・高さの整数＝MIDI×10）
OCTAVE = 12 * MIDI_MUL      # 高さの取り違え（1 オクターブ）＝差から除いてから比べる


class OnsetError(ValueError):
    """形の違う打点・目盛り。code＝画面へ返すエラーの種類（bad-onsets・bad-grid）"""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code = code
        self.detail = detail


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi


def _int(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


# ---- 打点の形 ----

def pack(raw, dur, audio='', calc=0, sep=''):
    """onsets.detect の結果 → 打点の形（VER）。時刻は差分（最初は 0 からの差）・強さは 0〜1000 の整数・高さは MIDI×10・
    歌の立ち上がり×1000 と谷 dB×10（raw に 2 つともある時だけ）"""
    parts = {}
    for k in KINDS:
        r = raw.get(k) or {}
        f = np.asarray(r.get('f', []), np.int64)
        o = np.argsort(f, kind='stable')
        f = f[o]
        p = {'t': np.diff(f, prepend=0).tolist() if len(f) else [],
             's': [int(x) for x in np.clip(np.round(np.asarray(r.get('s', []), float)[o] * S_MAX), 0, S_MAX)]}
        if k == 'vocal':
            m = np.asarray(r.get('midi', []), float)[o]
            p['len'] = [max(0, int(x)) for x in np.asarray(r.get('len', []), np.int64)[o]]
            p['midi'] = [int(x) if math.isfinite(x) else 0 for x in np.clip(np.round(np.nan_to_num(m, nan=0.0) * MIDI_MUL), 0, 127 * MIDI_MUL)]
            p['weak'] = [1 if x else 0 for x in np.asarray(r.get('weak', []), bool)[o]]
            if all(x in r for x in OPT_VOCAL):
                for x, mul, lo, hi in (('rise', RISE_MUL, 0, RISE_MAX), ('dip', DIP_MUL, -DIP_MAX, DIP_MAX)):
                    v = np.nan_to_num(np.asarray(r[x], float)[o], nan=0.0)
                    p[x] = [int(y) for y in np.clip(np.floor(v * mul), lo, hi)]
        parts[k] = p
    return {'ver': VER, 'calc': int(calc), 'unit': list(UNIT), 'dur': round(float(dur), 3), 'audio': str(audio or ''), 'sep': str(sep or '')[:40],
            'parts': parts}


def check_onsets(obj):
    """ファイル由来・画面から来た打点の形を確かめ、知っている項目だけの写しを返す（だめなら OnsetError('bad-onsets')）。
    知らない種類・項目は捨てる（後の版・ANP が足した物で落ちない）。知っている項目の形・数・範囲が違えば全体を断る。
    歌の無くてもよい列（OPT_VOCAL）は、ある物だけを同じ決まりで確かめ、2 つそろった時だけ写しに入れる"""
    bad = lambda why: OnsetError('bad-onsets', why)   # noqa: E731
    if not isinstance(obj, dict) or obj.get('ver') != VER:
        raise bad('ver')
    calc = obj.get('calc', 0)
    unit = obj.get('unit')
    dur = obj.get('dur')
    if not _int(calc, 0, 10 ** 6):
        raise bad('calc')
    if not (isinstance(unit, list) and len(unit) == 2 and _int(unit[0], 1, 10 ** 6) and _int(unit[1], 1, 10 ** 7)
            and unit[0] / unit[1] <= 0.05):
        raise bad('unit')
    if not _num(dur, 0, MAX_DUR) or dur <= 0:
        raise bad('dur')
    audio = obj.get('audio', '')
    sep = obj.get('sep', '')
    if not isinstance(audio, str) or len(audio) > 64 or not isinstance(sep, str) or len(sep) > 40:
        raise bad('audio')
    parts = obj.get('parts')
    if not isinstance(parts, dict):
        raise bad('parts')
    end = int(dur * unit[1] / unit[0]) + END_SLACK   # 元の音源の終わり（時刻の整数・歌の高さを測るコマは終わりを少し越える）
    out, total = {}, 0
    for k in KINDS:
        p = parts.get(k)
        if p is None:
            p = {f: [] for f in FIELDS[k]}
        if not isinstance(p, dict):
            raise bad(k)
        cols = {}
        for f in FIELDS[k]:
            v = p.get(f)
            if not isinstance(v, list):
                raise bad(f'{k}.{f}')
            cols[f] = v
        opt = [f for f in OPT_VOCAL if k == 'vocal' and p.get(f) is not None]
        for f in opt:
            if not isinstance(p[f], list):
                raise bad(f'{k}.{f}')
            cols[f] = p[f]
        n = len(cols['t'])
        if n > MAX_PER_KIND or any(len(v) != n for v in cols.values()):
            raise bad(f'{k} n')
        total += n
        if total > MAX_TOTAL:
            raise bad('total')
        acc = 0
        for d in cols['t']:
            if not _int(d, 0, end):
                raise bad(f'{k}.t')
            acc += d
        if acc > end:
            raise bad(f'{k}.t end')
        lim = {'s': (0, S_MAX), 'len': (0, end), 'midi': (0, 127 * MIDI_MUL), 'weak': (0, 1), 'rise': (0, RISE_MAX), 'dip': (-DIP_MAX, DIP_MAX)}
        for f, (lo, hi) in lim.items():
            if f in cols and not all(_int(x, lo, hi) for x in cols[f]):
                raise bad(f'{k}.{f}')
        out[k] = {f: list(cols[f]) for f in FIELDS[k] + (OPT_VOCAL if len(opt) == len(OPT_VOCAL) else ())}
    return {'ver': VER, 'calc': calc, 'unit': list(unit), 'dur': dur, 'audio': audio, 'sep': sep, 'parts': out}


def unpack(ons):
    """確かめた打点の形 → 種類ごとの配列 {'sec': 元の音源の秒, 's': 強さ0〜1, …}（歌は 'len'＝長さの秒・'midi'・'weak'）"""
    a, b = ons['unit']
    out = {}
    for k in KINDS:
        p = ons['parts'][k]
        f = np.cumsum(np.asarray(p['t'], np.int64))
        d = {'f': f, 'sec': f * a / b, 's': np.asarray(p['s'], float) / S_MAX, 'si': np.asarray(p['s'], np.int64)}
        if k == 'vocal':
            d['len'] = np.asarray(p['len'], np.int64) * a / b
            d['midi'] = np.asarray(p['midi'], float) / MIDI_MUL
            d['weak'] = np.asarray(p['weak'], bool)
        out[k] = d
    return out


# ---- 目盛り（画面の anaGrid と同じ値・元の音源の秒 ↔ NLM の拍） ----

def check_grid(grid):
    """目盛り {bpm, leadMs, tp, mb, ms} を確かめ、その 5 つだけの写しを返す（だめなら OnsetError('bad-grid')）。
    tp＝テンポパート [[拍, BPM], …]（画面の tempoParts の並びのまま）・mb＝Music の開始の拍（ms が無い時）・
    ms＝Music の区間 [[拍, 元の音源の窓の頭（秒・無音追加の後）, 長さ（秒）], …] か null。ほかの項目（song 等）は見ない"""
    bad = lambda why: OnsetError('bad-grid', why)   # noqa: E731
    if not isinstance(grid, dict):
        raise bad('grid')
    bpm, lead, tp, mb, ms = grid.get('bpm'), grid.get('leadMs', 0), grid.get('tp', []), grid.get('mb', 0), grid.get('ms')
    if not _num(bpm, 1, 10000) or not _num(lead, 0, MAX_ABS) or not _num(mb, -MAX_ABS, MAX_ABS):
        raise bad('bpm')
    if not isinstance(tp, list) or len(tp) > MAX_TP:
        raise bad('tp')
    for p in tp:
        if not (isinstance(p, list) and len(p) == 2 and _num(p[0], -MAX_ABS, MAX_ABS) and _num(p[1], 1, 10000)):
            raise bad('tp')
    if ms is not None:
        if not isinstance(ms, list) or len(ms) > MAX_SEGS:
            raise bad('ms')
        for s in ms:
            if not (isinstance(s, list) and len(s) == 3 and _num(s[0], -MAX_ABS, MAX_ABS) and _num(s[1], -MAX_ABS, MAX_ABS)
                    and _num(s[2], 0, MAX_ABS)):
                raise bad('ms')
    return {'bpm': bpm, 'leadMs': lead, 'tp': [list(p) for p in tp], 'mb': mb, 'ms': None if ms is None else [list(s) for s in ms]}


def same_grid(a, b):
    """2 つの目盛りが同じか（値で比べる・check_grid の 5 つの項目）"""
    try:
        return check_grid(a) == check_grid(b)
    except OnsetError:
        return False


class TempoGrid:
    """NLM のテンポ（BPM＋テンポパート）の拍 ↔ 秒（曲頭＝拍 0 からの経過秒）。画面の beatToTimeTM・timeToBeatTM・bpmAtBeat と
    同じ式・同じ計算の順（テンポパートの並びも画面のまま＝並んでいなくても同じ答え）。配列をまとめて計算する"""

    def __init__(self, bpm, tp):
        self.bpm = float(bpm)
        bb, b, tt = [0.0], [self.bpm], [0.0]   # k 個のテンポパートを過ぎた後の (拍, BPM, 秒)
        ends = []                              # k 番目のテンポパートの頭の秒（timeToBeatTM の tt+segT）
        for pb, pbpm in tp:   # 画面の tt+=(p.beat-bb)*60/bpm と同じ値（timeToBeatTM の tt+segT も同じ式）
            ends.append(tt[-1] + (pb - bb[-1]) * 60 / b[-1])
            tt.append(ends[-1])
            bb.append(float(pb))
            b.append(float(pbpm))
        self.BB, self.B, self.TT = np.array(bb), np.array(b), np.array(tt)
        self.Mb = np.maximum.accumulate(np.array([float(p[0]) for p in tp])) if tp else np.zeros(0)   # 拍の頭の累積の最大（最初の「越えた」を探す）
        self.Mt = np.maximum.accumulate(np.array(ends)) if tp else np.zeros(0)

    def beat_to_time(self, b):
        """beatToTimeTM: for(p of tp){ if(p.beat>=b) break; …} → tt+(b-bb)*60/bpm"""
        b = np.asarray(b, float)
        k = np.searchsorted(self.Mb, b, side='left')   # 拍の頭が b 以上になる最初のテンポパート
        return self.TT[k] + (b - self.BB[k]) * 60 / self.B[k]

    def time_to_beat(self, t):
        """timeToBeatTM: for(p of tp){ segT=…; if(tt+segT>tm) break; …} → bb+(tm-tt)*bpm/60"""
        t = np.asarray(t, float)
        k = np.searchsorted(self.Mt, t, side='right')   # 頭の秒が t を越える最初のテンポパート
        return self.BB[k] + (t - self.TT[k]) * self.B[k] / 60

    def bpm_at(self, b):
        """bpmAtBeat: 拍 b（+1e-9 まで）で効いている BPM"""
        b = np.asarray(b, float)
        return self.B[np.searchsorted(self.Mb, b + 1e-9, side='right')]


def music_segs(grid, dur):
    """Music の区間 [(拍, 窓の頭, 長さ)]（画面の msegs と同じ: 分けていなければ 1 本＝{beat: mb, off: 0, dur: 音源の長さ − 無音追加の秒}）"""
    off0 = -grid['leadMs'] / 1000 if grid['leadMs'] > 0 else 0.0
    if grid['ms'] is not None:
        return [(float(b), float(o), float(d)) for b, o, d in grid['ms']]
    return [(float(grid['mb']), 0.0, max(0.0, dur - off0))]


def place(sec, grid, dur, tg=None):
    """元の音源の秒（配列）→ 鳴る所 (番号, 曲頭からの秒)（audioPosAtBeat の逆。Music の区間ごとに、窓の中にある物を全部・
    切り取られた所は無し・2 つの区間が同じ所を鳴らせば 2 つ）。秒の順"""
    tg = tg or TempoGrid(grid['bpm'], grid['tp'])
    off0 = -grid['leadMs'] / 1000 if grid['leadMs'] > 0 else 0.0
    sec = np.asarray(sec, float)
    ii, tt = [], []
    ok = (sec >= 0) & (sec < dur)
    for b, o, d in music_segs(grid, dur):
        rel = sec - off0 - o
        m = ok & (rel >= 0) & (rel < d)
        if m.any():
            idx = np.nonzero(m)[0]
            ii.append(idx)
            tt.append(float(tg.beat_to_time(b)) + rel[idx])
    if not ii:
        return np.zeros(0, np.int64), np.zeros(0)
    ii, tt = np.concatenate(ii), np.concatenate(tt)
    o = np.lexsort((ii, tt))
    return ii[o], tt[o]


def grid_level(q):
    """寄せた先 q（拍×12）の拍の中の位置: 0＝拍の頭・1＝半拍・2＝1/4 拍・3＝1/3 拍（3 連符）"""
    q = np.asarray(q, np.int64)
    return np.where(q % 12 == 0, 0, np.where(q % 6 == 0, 1, np.where(q % 3 == 0, 2, 3)))


# ---- 寄せ方（ANP の rhythm.py から） ----

def vocal_prior_ms(bpm):
    """歌の打点を寄せる時、半拍・1/4 拍の弱い位置ほど足す減点（ms）。1/4 拍が 90ms 以下の速い曲は 45ms、110ms 以上の曲は 15ms、その間はなめらかに
    （ANP で人の譜面 7 曲を比べて決めた）。bpm は配列でもよい（その所の BPM）"""
    q = 60 / np.asarray(bpm, float) / 4
    t = np.minimum(1.0, np.maximum(0.0, (0.110 - q) / 0.020))
    return 15 + 30 * t


def vocal_lag(raw, grids=(2, 4), min_coh=0.08):
    """歌の始まりの、目盛りに対する平均の遅れ（拍）。目盛りの間を一周とみた円の平均＝ずれが大きくても平均が取れる。
    1/2 拍と 1/4 拍のうち歌がよく集まる方の目盛りで測る。どちらにも集まらなければ 0"""
    raw = np.asarray(raw, float)
    if not len(raw):
        return 0.0
    best = (0.0, 0.0)
    for g in grids:
        c = np.mean(np.exp(2j * np.pi * ((raw * g) % 1.0)))
        if abs(c) > best[0]:
            best = (abs(c), float(np.angle(c) / (2 * np.pi) / g))
    return best[1] if best[0] >= min_coh else 0.0


def snap_vocals(x, bpm, coarse=None):
    """歌の始まり（拍・遅れを差し引いた後）→ 寄せた先（拍×12 の整数）。1/4 拍の目盛りのうち、近さ（拍）＋弱さ（拍の頭 0・半拍 1・1/4 拍 2）×
    減点（vocal_prior_ms・その所の BPM）が一番小さい所＝迷ったら強い位置へ。coarse（谷の浅い続き）の音符は 1/4 拍の位置に置かない（半拍まで）"""
    x = np.asarray(x, float)
    bpm = np.broadcast_to(np.asarray(bpm, float), x.shape)
    lam = vocal_prior_ms(bpm) / 1000 * bpm / 60
    no_q = np.zeros(len(x), bool) if coarse is None else np.asarray(coarse, bool)
    m0 = np.floor(x * 4).astype(np.int64)
    best, bc = None, None
    for k in (-1, 0, 1, 2):
        m = m0 + k
        c = m / 4
        lvl = np.where(m % 4 == 0, 0, np.where(m % 2 == 0, 1, 2))
        cost = np.abs(x - c) + lam * lvl + np.where(no_q & (lvl == 2), 9.0, 0.0)
        if best is None:
            best, bc = m.copy(), cost
        else:
            w = cost < bc
            best[w], bc[w] = m[w], cost[w]
    return best * 3


def snap_grid(x):
    """一番近い 1/4 拍か 1/3 拍の目盛り（拍×12 の整数・同じ近さなら 1/4 拍）"""
    x = np.asarray(x, float)
    r4, r3 = np.round(x * 4), np.round(x * 3)
    use3 = np.abs(x - r3 / 3) < np.abs(x - r4 / 4) - 1e-9
    return np.where(use3, r3 * 4, r4 * 3).astype(np.int64)


def _cell(q):
    """寄せた先（拍×12）の 1/4 拍の升＝round(拍×4)（q/3 の端数は 1/3・2/3 だけ＝半分ちょうどは無い・負の q も同じ式）"""
    return (np.asarray(q, np.int64) + 1) // 3


def _pitch_moved(a, b):
    """歌の高さ a → b（MIDI×10 の整数・0＝分からない）が、オクターブの違いを除いて 2 半音以上変わったか（分からなければ False）。
    重ねた歌の所は 1 オクターブ下を拾うことがある＝12 半音ちょうど・その前後 2 半音未満の差は、同じ高さの取り違えとみる"""
    if not a or not b:
        return False
    d = abs(int(a) - int(b)) % OCTAVE
    return min(d, OCTAVE - d) >= PITCH_MOVE


def snap(ons, grid):
    """確かめた打点の形（check_onsets の戻り値）と目盛り（check_grid の戻り値）→ 寄せた結果（SNAP_VER）:
    {ver, grid, info: {drumBiasMs, vocalLagMs, bassLagMs}, parts: {種類: {i, q, e}（歌は ln・m も）}}。
    i＝打点の番号（打点の形の並び＝時刻の順）・q＝寄せた先の NLM の拍×12・e＝(寄せる前の位置（ずれ・遅れを引いた後）− q/12)×1000・
    ln＝歌の長さ（拍×1000・まとめた音符の分も）・m＝0: ふつう／1: 前の音符にまとめた物（弱い打点）／2: まとめた物のうち、すぐ前の歌の音符から
    高さが変わった物（歌詞の変わり目らしい）。1 つの打点が Music の区間で 2 回鳴れば 2 つ・鳴らない（切り取った・拍 0 より前）物は無し。
    並びは (q, i) の順"""
    dur = float(ons['dur'])
    u = unpack(ons)
    tg = TempoGrid(grid['bpm'], grid['tp'])
    occ = {}
    for k in KINDS:
        i, tt = place(u[k]['sec'], grid, dur, tg)
        occ[k] = (i, tt)
    # ドラムのずれ: 強いキック・スネアの、半拍の目盛りからのずれ（拍で ±1/8 以内）の中央値（秒）
    st = [occ[k][1][u[k]['si'][occ[k][0]] > STRONG_S] for k in ('kick', 'snare')]
    st = np.concatenate(st) if st else np.zeros(0)
    bias = 0.0
    if len(st):
        b = tg.time_to_beat(st)
        q = np.round(b * 2) / 2
        m = np.abs(b - q) < 0.25 / 2
        if m.any():
            bias = float(np.median(st[m] - tg.beat_to_time(q[m])))
    out = {}
    cells = set()
    for k in GRID_KINDS:
        i, tt = occ[k]
        x = tg.time_to_beat(tt - bias)
        q = snap_grid(x)
        out[k] = {'i': i, 'q': q, 'x': x}
        cells.update(_cell(q[u[k]['si'][i] >= VOCAL_MIN_S]).tolist())
    # 歌・ベース: 遅れ（円の平均）を差し引き、迷ったら強い位置へ
    lags = {}
    for k, lim in (('vocal', VOCAL_LAG_MAX), ('bass', BASS_LAG_MAX)):
        i, tt = occ[k]
        x0 = tg.time_to_beat(tt - bias)
        use = u[k]['si'][i] >= VOCAL_MIN_S
        lag = 0.0
        if use.any():
            lb = vocal_lag(x0[use])
            ref = float(np.median(tg.bpm_at(x0[use])))
            lag = float(np.clip(lb * 60 / ref, -lim, lim))
        lags[k] = lag
        x = tg.time_to_beat(tt - bias - lag)
        coarse = u[k]['weak'][i] if k == 'vocal' else None
        q = snap_vocals(x, tg.bpm_at(x), coarse)
        out[k] = {'i': i, 'q': q, 'x': x}
        if k == 'vocal':
            out[k]['end'] = tg.time_to_beat(tt - bias - lag + u[k]['len'][i])
    # 谷の浅い続きの歌の音符で、寄せた 1/4 拍の升でドラム・楽器が鳴り始めていない物は前の音符にまとめる（merge_phantoms）＝前の音符の長さを延ばす。
    # まとめた物も捨てずに印 m を付けて残す（伸ばし・ビブラートの細切れのことが多いが、歌詞の変わり目のこともある＝画面の量のつまみを上げると使える）
    v = out['vocal']
    weak = u['vocal']['weak'][v['i']]
    midi = np.asarray(ons['parts']['vocal']['midi'], np.int64)[v['i']]
    v['ln'] = v['end'] - v['x']
    v['m'] = np.zeros(len(v['i']), np.int64)
    p = -1   # まとめる先＝一番近い前のふつうの音符（無ければ -1）
    for j in range(len(v['i'])):
        if weak[j] and p >= 0 and int(_cell(v['q'][j])) not in cells:
            v['ln'][p] = max(v['ln'][p], v['end'][j] - v['x'][p])
            v['m'][j] = 2 if _pitch_moved(midi[j - 1], midi[j]) else 1   # 高さはすぐ前の音符（まとめた物も含む）と比べる
            continue
        p = j
    parts = {}
    for k in KINDS:
        d = out[k]
        ok = d['q'] >= 0
        o = np.lexsort((d['i'][ok], d['q'][ok]))
        p = {'i': d['i'][ok][o].tolist(), 'q': d['q'][ok][o].tolist(),
             'e': np.round((d['x'][ok][o] - d['q'][ok][o] / Q) * E_MUL).astype(np.int64).tolist()}
        if k == 'vocal':
            p['ln'] = np.round(np.maximum(d['ln'][ok][o], 0) * E_MUL).astype(np.int64).tolist()
            p['m'] = d['m'][ok][o].tolist()
        parts[k] = p
    info = {'drumBiasMs': round(bias * 1000, 1), 'vocalLagMs': round(lags['vocal'] * 1000, 1), 'bassLagMs': round(lags['bass'] * 1000, 1)}
    return {'ver': SNAP_VER, 'grid': grid, 'info': info, 'parts': parts}
