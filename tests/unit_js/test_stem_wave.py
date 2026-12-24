"""js/onsets/stem-wave.js: 分けた音の波形（打点モードのラインの後ろ・2026-12-20）。届いた材料の形の確かめ・段の選び方・拍への当てはめ（無音追加・テンポパート・
Music の切り取りと移動）・スクロールで値の境目が動かない・取りに行くのは want を呼んだ時だけ（覚える・やり直す・手放す）。通信は偽物。"""
HEAD = """
const m = await import('/js/onsets/stem-wave.js');
const b64 = a => btoa(String.fromCharCode(...a));
const r4 = v => Math.round(v * 1e4) / 1e4;
const N = 1000, AID = 'a'.repeat(64);
const ramp = (f, n = N) => b64(Array.from({ length: n }, (_, i) => f(i) & 255));
const good = (over = {}) => ({ ok: true, ver: 1, hop: [1, 50], n: N, parts: { vocals: ramp(i => i % 251), drums: ramp(i => (i === 500 ? 255 : 10)), other: ramp(() => 100) }, ...over });   // 1 つ 0.02 秒・20 秒
// 描いた図形を控える偽の絵の具（区間ごとの点の並び）
const pen = () => { const P = { subs: [], fills: 0, globalAlpha: 1, beginPath() { P.subs = []; }, moveTo(x, y) { P.subs.push([[x, y]]); }, lineTo(x, y) { P.subs[P.subs.length - 1].push([x, y]); },
  closePath() {}, fill() { P.fills++; P.alpha = P.globalAlpha; P.color = P.fillStyle; } }; return P; };
// x の所の上の高さ（真ん中から・px）。描いていなければ null
const hAt = (P, x, mid) => { for (const s of P.subs) { const up = s.filter(p => p[1] <= mid); for (let i = 1; i + 1 < up.length; i++) if (x >= up[i][0] && x < up[i + 1][0] && up[i][1] === up[i + 1][1]) return mid - up[i][1]; } return null; };
const tp = (bpm, parts) => {   // editor-app.js の beatToTimeTM / timeToBeatTM と同じ式
  const bt = b => { let bb = 0, p = bpm, tt = 0; for (const [pb, pp] of parts) { if (pb >= b) break; tt += (pb - bb) * 60 / p; bb = pb; p = pp; } return tt + (b - bb) * 60 / p; };
  const tb = tm => { let bb = 0, p = bpm, tt = 0; for (const [pb, pp] of parts) { const st = (pb - bb) * 60 / p; if (tt + st > tm) break; tt += st; bb = pb; p = pp; } return bb + (tm - tt) * p / 60; };
  return { bt, tb, cuts: () => parts.map(p => p[0]) }; };
const calls = []; let answer = () => good();
const realFetch = window.fetch;
window.fetch = async (u, o) => { if (!String(u).includes('__analysis/stemWave')) return realFetch(u, o); calls.push({ u, o }); const r = answer(); if (r instanceof Error) throw r; return new Response(JSON.stringify(await r)); };
const tick = () => new Promise(r => setTimeout(r, 20));
const mk = (pieces = [[0, 20, 0]], T = tp(120, [])) => m.installStemWave({ pieces: () => pieces, ...T });
const BOX = { x: 100, y: 0, w: 1000, h: 60 };
"""


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + "try {" + body + "} finally { window.fetch = realFetch; } })()")


def test_check_wave(t):
    '''形の確かめ: 正しい物は 0〜1 の列（ラインの名前で）・無い（parts が空）は空・形や長さや範囲が違えば null・知らない名前は見ない'''
    t.fresh()
    r = _js(t, """
const w = m.checkWave(good()), e = m.checkWave({ ok: true, parts: {} }), x = m.checkWave(good({ parts: { vocals: ramp(() => 255), __proto__x: 'zz', extra: 5 } }));
const bad = { null: null, text: 'x', noParts: { ok: true, ver: 1, hop: [1, 50], n: N }, arr: good({ parts: [] }), ver: good({ ver: 2 }), hop0: good({ hop: [0, 50] }), hopF: good({ hop: [1.5, 50] }), hop3: good({ hop: [1, 50, 2] }),
  hopBig: good({ hop: [61, 1] }), hopNone: good({ hop: undefined }), n0: good({ n: 0 }), nF: good({ n: 10.5 }), nBig: good({ n: 131073 }), nOff: good({ n: N + 3 }), short: good({ parts: { vocals: ramp(() => 1, N - 3) } }),
  num: good({ parts: { vocals: 5 } }), notB64: good({ parts: { vocals: '*'.repeat(Math.ceil(N / 3) * 4) } }), oneBad: good({ parts: { vocals: ramp(() => 1), drums: null } }) };
return { keys: Object.keys(w.parts), hop: w.hop, n: w.n, v: [r4(w.parts.vocal[250] * 255), r4(w.parts.drums[500]), w.parts.other.length], empty: [e.n, Object.keys(e.parts).length], x: Object.keys(x.parts),
  bad: Object.entries(bad).filter(([, j]) => m.checkWave(j) !== null).map(q => q[0]) };""")
    t.eq((r["keys"], r["hop"], r["n"], r["v"]), (["vocal", "drums", "other"], 0.02, 1000, [250, 1, 1000]), "正しい物")
    t.eq((r["empty"], r["x"]), ([0, 0], ["vocal"]), "空・知らない名前")
    t.eq(r["bad"], [], "形の違う物は全部 null")


def test_wave_run(t):
    '''段: 1 つの値が 1.5 画素以上になる一番細かい段。段の番号の範囲は、貼る区間を覆い、はみ出しは 1 つまで・材料の終わりを越えない'''
    t.fresh()
    r = _js(t, """
const run = (px, u0 = 100.4, u1 = 300.6, dpr = 1) => m.waveRun({ u0, u1, dx0: 0, dx1: (u1 - u0) * px }, 8, N, dpr);
const R = [4, 1.5, 1.49, 0.75, 0.5, 0.01].map(p => { const q = run(p); return [q.L, r4(q.k / p), q.j0 * q.s <= 100.4 && (q.j0 + 1) * q.s > 100.4, q.j1 * q.s >= 300.6 && (q.j1 - 1) * q.s < 300.6]; });
const end = run(0.5, 900, 1000); return { R, dpr: [run(1, 100, 300, 1).L, run(1, 100, 300, 2).L], end: [end.L, end.j0, end.j1] };""")
    t.eq([x[0] for x in r["R"]], [0, 0, 1, 1, 2, 7], "段（4・1.5・1.49・0.75・0.5・0.01 画素）")
    t.eq([x[1] for x in r["R"]], [1, 1, 2, 2, 4, 128], "段の 1 つの幅＝2^段 倍")
    t.ok(all(x[2] and x[3] for x in r["R"]), "区間を覆う・余分は 1 つまで")
    t.eq((r["dpr"], r["end"]), ([1, 0], [2, 225, 250]), "表示の倍率が高いほど細かい段・終わり")


def test_draw_mapping(t):
    '''拍への当てはめ: どの x でも、描いた高さ＝その拍に鳴る元の音源の秒の値（テンポパート・無音追加・切って並べ替えた Music）。音の無い所は描かない'''
    t.fresh()
    r = _js(t, """
const out = {};
const sets = { plain: [[[0, 20, 0]], tp(120, [])], lead: [[[0, 20, 1.3]], tp(120, [])], tempo: [[[0, 20, 0.4]], tp(120, [[8, 180], [20, 90]])],
  cut: [[[5, 9, 2], [1, 3, 8], [12, 15, 11.5]], tp(150, [[10, 100]])] };
for (const [name, [pieces, T]] of Object.entries(sets)) {
  const w = mk(pieces, T), P = pen(), win = { b0: 1.7, span: 30 }; w.want(AID); await tick();
  const got = w.draw(P, 'vocal', BOX, win, { dpr: 1, pad: 0 }), sps = w.dbg().last.vocal.spans, ppb = BOX.w / win.span; let on = 0, off = 0, bad = [];
  for (let x = 100.5; x < 1100; x += 1) { const tm = T.bt(win.b0 + (x - 100) / ppb), pc = pieces.find(([a, e, at]) => tm >= at && tm < at + e - a), h = hAt(P, x, 30);
    if (pieces.some(([a, e, at]) => [at, at + e - a].some(q => Math.abs(T.tb(q) - (win.b0 + (x - 100) / ppb)) * ppb < 2))) continue;   // 区間の端（実画素に揃える）
    if (!pc) { off++; if (h !== null) bad.push([x, '無い所に描いた']); continue; }
    const sp = sps.find(q => x >= q.dx0 && x < q.dx1), s = 2 ** (sp ? sp.L : 0);   // 段は区間ごと（テンポで 1 つの幅が変わる）
    const u = (pc[0] + tm - pc[2]) / 0.02, near = []; for (const du of [-0.05, 0, 0.05]) { const j = Math.floor((u + du) / s); let v = 0; for (let i = j * s; i < Math.min(N, (j + 1) * s); i++) v = Math.max(v, i % 251); near.push(v / 255 * 30); }
    on++; if (h === null || !near.some(v => Math.abs(v - h) < 1e-3)) bad.push([x, h, near]); }
  out[name] = { on, off, bad: bad.slice(0, 3), L: sps.map(q => q.L), n: got.n, fills: P.fills, alpha: r4(P.alpha), back: P.globalAlpha }; }
return out;""")
    for k, v in r.items():
        t.eq(v["bad"], [], f"{k}: 描いた高さ＝鳴る所の値（{v['on']} か所・音の無い所 {v['off']} か所）")
        t.eq((v["fills"], v["alpha"], v["back"]), (1, 0.28, 1), f"{k}: 1 回で塗る（重なっても濃くならない）・濃さを戻す")
    t.ok(r["plain"]["on"] > 900 and r["lead"]["off"] >= 0 and r["cut"]["off"] > 100, f"確かめた数（{[(k, v['on'], v['off']) for k, v in r.items()]}）")


def test_draw_scroll_stable(t):
    '''スクロールしてもちらつかない: 縮小して窓を少しずつずらしても、使う段と、値の境目の音源の秒（と高さ）は同じ＝絵は同じ物が横へずれるだけ。描く数は画面の幅まで'''
    t.fresh()
    r = _js(t, """
const w = mk(); w.want(AID); await tick();
const pts = b0 => { const P = pen(), q = w.draw(P, 'vocal', BOX, { b0, span: 400 }, { dpr: 1, pad: 0 }), up = P.subs[0].slice(1).filter((_, i) => i % 2 === 0), o = new Map();
  for (const [x, y] of P.subs[0]) if (y < 30) { const u = ((x - 100) / 2.5 + b0) * 0.5 / 0.02; if (x > 100 && x < 1099) o.set(Math.round(u * 100) / 100, r4(30 - y)); } return { o, L: q.L, n: q.n }; };
const a = pts(0), L = new Set([a.L]); let diff = 0, same = 0;
for (let k = 1; k <= 12; k++) { const c = pts(k * 0.037); L.add(c.L); for (const [u, h] of c.o) { if (a.o.get(u) === h) same++; else if (u > 20 && u < 980) diff++; } }
const full = mk([[0, 20, 0]]); full.want(AID); await tick();
return { L: [...L], diff, same, n: a.n };""")
    t.eq(r["diff"], 0, f"境目と高さが同じ（{r['same']} 点）")
    t.ok(r["same"] > 200 and len(r["L"]) == 1, f"段は変わらない {r['L']}")
    t.ok(r["n"] <= 1000 / 1.5 + 2, f"描く数（{r['n']}）")


def test_fetch_rules(t):
    '''取りに行くのは want を呼んだ時だけ・1 回だけ（毎フレーム呼んでよい）・送るのは id だけ。読み込み中・無い・失敗は何も描かない。refresh で取り直す（届くまで前の絵）・
    曲を替えれば前の曲は描かない・覚えるのは 4 曲・reset の後に届いた答えは捨てる・id の形でなければ何もしない'''
    t.fresh()
    r = _js(t, """
const o = {}, w = mk(), d = line => !!w.draw(pen(), line || 'vocal', BOX, { b0: 0, span: 32 });
d(); o.idle = calls.length;
for (const x of [null, '', 'zz', 5, 'A'.repeat(64)]) w.want(x); o.badId = calls.length;
let rel; answer = () => new Promise(res => { rel = () => res(good()); });
w.want(AID); w.want(AID); await tick(); w.want(AID); o.loading = [calls.length, d(), w.has('vocal'), w.dbg().st];
rel(); await tick(); o.ok = [d(), d('drums'), d('bass'), d('nope'), w.has('vocal'), w.has('bass')];
o.sent = [calls[0].u, calls[0].o.method, calls[0].o.headers['X-NLM-Request'], calls[0].o.body];
for (let i = 0; i < 5; i++) w.want(AID); o.again = calls.length;
w.want(null); o.off = d(); w.want(AID); o.on = [d(), calls.length];
answer = () => ({ ok: true, parts: {} }); w.want('b'.repeat(64)); await tick(); w.want('b'.repeat(64)); o.none = [d(), w.dbg().st, calls.length];
answer = () => good(); w.refresh(); w.want('b'.repeat(64)); await tick(); o.made = [d(), calls.length];
w.want(AID); o.keepWhile = d(); answer = () => new Error('net'); await tick();
const warn = console.warn; let warns = 0; console.warn = () => warns++;
w.want('c'.repeat(64)); await tick(); w.want('c'.repeat(64)); o.err = [d(), w.dbg().st, warns]; answer = () => ({ ok: false, error: 'failed' }); w.want('d'.repeat(64)); await tick(); o.err2 = w.dbg().st;
answer = () => good({ n: 5 }); w.want('e'.repeat(64)); await tick(); o.badShape = [d(), w.dbg().st]; console.warn = warn;
o.kept = w.dbg().kept;
answer = () => new Promise(res => { rel = () => res(good()); }); w.want('f'.repeat(64)); await tick(); w.reset(); rel(); await tick(); o.reset = [w.dbg().kept, w.dbg().aid, d()];
return o;""")
    t.eq((r["idle"], r["badId"]), (0, 0), "want を呼ぶまで・id の形でなければ取りに行かない")
    t.eq(r["loading"], [1, False, False, "loading"], "読み込み中は描かない・1 回だけ")
    t.eq(r["ok"], [True, True, False, False, True, False], "届けば描く（無いパート・知らないラインは描かない）")
    t.eq(r["sent"], ["__analysis/stemWave", "POST", "1", '{"audioId":"' + "a" * 64 + '"}'], "送る物")
    t.eq((r["again"], r["off"], r["on"]), (1, False, [True, 1]), "覚えている・外せば描かない・戻せばすぐ描く")
    t.eq((r["none"], r["made"], r["keepWhile"]), ([False, "none", 2], [True, 3], True), "無い＝取り直さない・refresh の後の want で取り直す・前の曲は覚えている")
    t.eq((r["err"], r["err2"], r["badShape"]), ([False, "err", 1], "err", [False, "err"]), "失敗・おかしな形は描かない")
    t.eq((r["kept"], r["reset"]), (4, [0, None, False]), "覚えるのは 4 曲・手放した後に届いた答えは捨てる")
