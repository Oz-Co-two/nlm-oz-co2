"""js/analysis/lead-in.js: 音が始まるまでの無音の確保（最初の音の位置・足す拍数・秒数の欄の読み方）"""
HEAD = "const m = await import('/js/analysis/lead-in.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_sound_blocks_and_next(t):
    '''最初の音: 曲で一番大きい所の −40dB を超える所（10ms ごと）。小さな雑音は数えない・片方のチャンネルだけでも数える・途中から探せる・全部無音は null'''
    t.fresh()
    r = _js(t, """
const sr = 44100, mk = parts => { const x = new Float32Array(Math.round(sr * parts.reduce((a, p) => a + p[0], 0))); let i = 0;
  for (const [sec, amp] of parts) for (const e = i + Math.round(sec * sr); i < e; i++) x[i] = amp * Math.sin(2 * Math.PI * 440 * i / sr); return x; };
const a = mk([[1.5, 0.004], [1, 0.8], [2, 0], [0.5, 0.02]]), quiet = mk([[5, 0]]), B = m.soundBlocks([quiet, a], sr);
return { first: m.nextSoundSec(B, 0), inside: m.nextSoundSec(B, 1.83), after: m.nextSoundSec(B, 2.6), end: m.nextSoundSec(B, 9), none: m.soundBlocks([quiet], sr), nul: m.nextSoundSec(null, 0), empty: m.soundBlocks([], sr) };""")
    t.ok(abs(r["first"] - 1.5) <= 0.011, f"−46dB の雑音は飛ばし、鳴り始めの 1.5 秒: {r['first']}")
    t.eq(r["inside"], 1.83, "鳴っている所から探せば、その秒")
    t.ok(abs(r["after"] - 4.5) <= 0.011, f"無音の所から探せば、次に鳴る 4.5 秒（−32dB は音）: {r['after']}")
    t.eq((r["end"], r["none"], r["nul"], r["empty"]), (None, None, None, None), "無ければ null")


def test_pad_lead(t):
    '''足す拍数: 選んだ秒数「以上」になる一番少ない拍の整数倍。オフ（0）・もう足りている時は足さない。ms に丸めてわずかに届かない時は 1 拍多く。音の位置が分からなければ足さない'''
    t.fresh()
    r = _js(t, """const at = t0 => ms => ms / 1000 + t0, P = (...a) => Object.values(m.padLead(...a));
const per = 60000 / 128, o = { off: P(265.4, per, 0, at(0.3)), min: P(265.4, per, 1.5, at(0.3)), rec: P(265.4, per, 2, at(0.3)), own: P(265.4, per, 5, at(0.3)),
  enough: P(265.4, per, 2, at(3)), exact: P(0, 500, 2, at(0)), round: P(0.4, 500, 2, at(0)), nul: P(265.4, per, 2, () => null) };
o.bad = []; for (let i = 0; i < 4000; i++) { const p = 200 + (i * 7.13) % 900, b = (i * 3.77) % p, need = 0.1 + (i * 0.037) % 9, t0 = (i * 0.0113) % 4, x = m.padLead(b, p, need, at(t0));
  const k = x.n; if (x.sec < need - 1e-9 || x.ms !== Math.round(b + k * p) || (k > 0 && Math.round(b + (k - 1) * p) / 1000 + t0 >= need)) o.bad.push([b, p, need, t0, k]); }
o.bad = o.bad.slice(0, 3); return o;""")
    t.eq(r["off"][:2], [0, 265], "オフ＝今までと同じ値")
    t.eq((r["min"][:2], r["rec"][:2], r["own"][:2]), ([2, 1203], [4, 2140], [10, 4953]), "1.5 秒・2 秒・5 秒")
    t.eq(r["enough"][:2], [0, 265], "もともと無音のある曲には足さない")
    t.eq((r["exact"], r["round"]), ([4, 2000, 2], [4, 2000, 2]), "ちょうど 2 秒")
    t.eq(r["nul"], [0, 265, None], "音の位置が分からない")
    t.eq(r["bad"], [], "どの組み合わせでも、足りる一番少ない拍数")


def test_parse_lead_sec(t):
    '''秒数の欄: 0 より大きく 30 以下の数だけを受ける（全角・コンマの小数点も）。数でない物・負・0・大きすぎる値は受けない'''
    t.fresh()
    r = _js(t, """return { ok: ['3', '2.5', '.5', ' 4 ', '２．５', '1,5', '30'].map(m.parseLeadSec),
  ng: ['', 'abc', '-1', '0', '0.0', '30.1', '999', '1e1', '2.5.1', 'NaN', 'Infinity', null, undefined, '3秒'].map(m.parseLeadSec) };""")
    t.eq(r["ok"], [3, 2.5, 0.5, 4, 2.5, 1.5, 30], "受ける")
    t.eq(set(r["ng"]), {None}, f"受けない: {r['ng']}")
