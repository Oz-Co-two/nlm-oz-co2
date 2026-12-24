"""js/onsets/onset-data.js: 打点モードの DOM を使わない部品（2026-12-13）。打点の形の確かめ（Python の onset_snap.check_onsets と同じ答え）・
寄せた結果の確かめ・区間の既定（構成の細かい区切り／8 小節ごと）・分ける・つなぐ・同じ記号・保存の形（pick）・選び方（つまみに対して単調）・
「使う打点」（区間ごと・オンのパート・同じ拍は 1 つ・3 連符もそのまま）・二分探索。docs/開発メモ/打点.md「画面（打点モード）」"""
import json

HEAD = "const O = await import('/js/onsets/onset-data.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def jq(v):
    return json.dumps(v, ensure_ascii=False)


def _good():
    return {"ver": 1, "calc": 1, "unit": [128, 22050], "dur": 10.0, "audio": "ab" * 32, "sep": "htdemucs_ft",
            "parts": {"kick": {"t": [0, 86, 86], "s": [1000, 870, 912]}, "snare": {"t": [43], "s": [500]},
                      "vocal": {"t": [10, 30], "s": [800, 400], "len": [52, 30], "midi": [645, 672], "weak": [0, 1]},
                      "future": {"t": [1]}},
            "extra": "x"}


def _bad_cases():
    """(名前, 打点の形)。Python の check_onsets と同じ所で断ること"""
    g = _good()
    out = []

    def case(name, f):
        o = json.loads(json.dumps(g))
        f(o)
        out.append((name, o))
    case("ver", lambda o: o.update(ver=2))
    case("calc 小数", lambda o: o.update(calc=1.5))
    case("calc 負", lambda o: o.update(calc=-1))
    case("unit 比", lambda o: o.update(unit=[1, 10]))
    case("unit 形", lambda o: o.update(unit=[128]))
    case("dur 0", lambda o: o.update(dur=0))
    case("dur 文字", lambda o: o.update(dur="10"))
    case("audio 長い", lambda o: o.update(audio="a" * 65))
    case("sep 数", lambda o: o.update(sep=3))
    case("parts 配列", lambda o: o.update(parts=[]))
    case("種類が配列", lambda o: o["parts"].update(kick=[1]))
    case("列が無い", lambda o: o["parts"]["kick"].pop("s"))
    case("長さが違う", lambda o: o["parts"]["kick"]["s"].append(5))
    case("差が負", lambda o: o["parts"]["kick"]["t"].__setitem__(1, -1))
    case("差が小数", lambda o: o["parts"]["kick"]["t"].__setitem__(1, 1.5))
    case("終わりを越える", lambda o: o["parts"]["kick"]["t"].__setitem__(2, 3000))
    case("強さ 1001", lambda o: o["parts"]["snare"]["s"].__setitem__(0, 1001))
    case("強さ 真偽値", lambda o: o["parts"]["snare"]["s"].__setitem__(0, True))
    case("歌の高さ", lambda o: o["parts"]["vocal"]["midi"].__setitem__(0, 1271))
    case("歌の weak", lambda o: o["parts"]["vocal"]["weak"].__setitem__(0, 2))
    case("歌の長さ", lambda o: o["parts"]["vocal"]["len"].__setitem__(0, -1))
    case("歌の列が無い", lambda o: o["parts"]["vocal"].pop("midi"))
    # 歌の無くてもよい列（立ち上がり rise・谷 dip）は、ある物だけを同じ決まりで
    rd = lambda r, d: (lambda o: o["parts"]["vocal"].update({k: v for k, v in (("rise", r), ("dip", d)) if v != "-"}))   # noqa: E731
    case("立ち上がり 2001", rd([0, 2001], [0, 0]))
    case("立ち上がり 負", rd([-1, 0], [0, 0]))
    case("立ち上がり 小数", rd([0.5, 0], [0, 0]))
    case("立ち上がり 数が違う", rd([1], [0, 0]))
    case("立ち上がり 文字", rd("12", [0, 0]))
    case("立ち上がり オブジェクト", rd({"0": 1}, [0, 0]))
    case("谷 201", rd([0, 0], [0, 201]))
    case("谷 -201", rd([0, 0], [-201, 0]))
    case("谷 真偽値", rd([0, 0], [True, 0]))
    case("谷 だけ・数が違う", rd("-", [0]))
    case("立ち上がり だけ・範囲の外", rd([0, 5000], "-"))
    case("立ち上がり 0・谷 null で範囲の外", rd([0, 5000], None))
    return out


def test_check_onsets_same_as_python(t):
    '''打点の形の確かめ: よい形は知っている項目だけの写し（知らない種類・項目は捨てる・無い種類・null は空）。おかしな形は Python の
    check_onsets と同じ所で断る（理由の文字も同じ）。上限（1 種類 10 万個・合計 30 万個）も同じ'''
    from song_analysis import onset_snap   # .venv-build の numpy（打点の部品）

    def py(o):
        try:
            onset_snap.check_onsets(o)
            return [True, None]
        except onset_snap.OnsetError as e:
            return [False, e.detail]
    good = _good()
    good["parts"]["hihat"] = None
    r = _js(t, f"return O.checkOnsets({jq(good)});")
    t.ok(r["ok"], "よい形")
    o = r["onsets"]
    t.eq(sorted(o.keys()), ["audio", "calc", "dur", "parts", "sep", "unit", "ver"], "知らない項目は捨てる")
    t.eq(sorted(o["parts"].keys()), ["bass", "hihat", "kick", "other", "snare", "vocal"], "知らない種類は捨てる・無い種類は空")
    t.eq((o["parts"]["hihat"], o["parts"]["bass"]), ({"t": [], "s": []}, {"t": [], "s": []}), "null・無い種類")
    t.eq(o["parts"]["vocal"]["midi"], [645, 672], "歌の高さ")
    t.eq(py(good), [True, None], "Python でもよい形")
    # 歌の無くてもよい列: 2 つそろった時だけ写しに入る（端の値も）・片方だけ／null は無い物とみる・歌のほかの種類では捨てる。Python と同じ写し
    for r, d, keep in (([0, 2000], [-200, 200], True), ([900, 5], None, False), (None, [1, 2], False), (None, None, False), ("-", "-", False), ([900, 5], "-", False)):
        g = _good()
        g["parts"]["vocal"].update({k: v for k, v in (("rise", r), ("dip", d)) if v != "-"})
        g["parts"]["kick"].update(rise=[1], dip="x")
        o = _js(t, f"return O.checkOnsets({jq(g)});")
        t.eq((o["ok"], o["onsets"]["parts"]), (True, onset_snap.check_onsets(g)["parts"]), f"立ち上がり {r}・谷 {d}: Python と同じ写し")
        t.eq({k: v for k, v in o["onsets"]["parts"]["vocal"].items() if k in ("rise", "dip")}, {"rise": r, "dip": d} if keep else {}, "2 つそろった時だけ")
    for name, case in _bad_cases():
        js = _js(t, f"const r=O.checkOnsets({jq(case)}); return [r.ok, r.ok?null:r.why];")
        t.eq(js, py(case), f"Python と同じ答え: {name}")
    # 上限
    big = _js(t, """const mk=n=>({t:new Array(n).fill(0),s:new Array(n).fill(1)});
      const base={ver:1,calc:0,unit:[128,22050],dur:100,audio:'',sep:''};
      return [O.checkOnsets({...base,parts:{kick:mk(100001)}}).why, O.checkOnsets({...base,parts:{kick:mk(100000),snare:mk(100000),hihat:mk(100000),other:mk(1)}}).why,
              O.checkOnsets({...base,parts:{kick:mk(100000)}}).ok];""")
    t.eq(big, ["kick n", "total", True], "1 種類 10 万個・合計 30 万個まで")
    t.no_errors()


def test_sig_and_counts(t):
    '''小さな印（未保存の判定用）: 音源・拾い方の版・長さ・種類ごとの数だけ（中身は入れない）'''
    r = _js(t, f"const o=O.checkOnsets({jq(_good())}).onsets; return [O.onsetsSig(o), O.kindCounts(o), O.onsetsSig(null)];")
    t.eq(r[0], {"a": "ab" * 32, "c": 1, "d": 10, "n": {"kick": 3, "snare": 1, "hihat": 0, "other": 0, "bass": 0, "vocal": 2}}, "印")
    t.eq(r[1]["kick"], 3, "数")
    t.eq(r[2], None, "データ無し")


def test_clean_snap(t):
    '''寄せた結果の確かめ: 強さは打点の形から（番号で引く）・q の順に並べ直す・打点の番号が範囲の外・数でない q は全体を捨てる'''
    r = _js(t, f"""const o=O.checkOnsets({jq(_good())}).onsets;
      const s=O.cleanSnap({{ver:2,info:{{drumBiasMs:1.5,x:2}},parts:{{kick:{{i:[2,0,1],q:[24,0,12],e:[3,0,-2]}},vocal:{{i:[0],q:[6],e:[0],ln:[500]}}}}}}, o);
      const P=s.parts.kick;
      return [Array.from(P.q), Array.from(P.i), Array.from(P.s), Array.from(s.parts.snare.q), s.info,
        O.cleanSnap({{ver:2,parts:{{kick:{{i:[3],q:[0],e:[0]}}}}}}, o), O.cleanSnap({{ver:2,parts:{{kick:{{i:[0],q:['1'],e:[0]}}}}}}, o),
        O.cleanSnap({{ver:1,parts:{{}}}}, o), O.cleanSnap({{ver:2,parts:{{kick:{{i:[0,1],q:[0],e:[0]}}}}}}, o)];""")
    t.eq(r[:4], [[0, 12, 24], [0, 1, 2], [1000, 870, 912], []], "並べ直し・強さ")
    t.eq(r[4], {"drumBiasMs": 1.5}, "info は知っている項目だけ")
    t.eq(r[5:], [None, None, None, None], "おかしな結果は捨てる")
    # 歌の長さ ln（区間の初めの選択が使う）: 並べ直しに付いてくる・無ければ 0・形が違えば全体を捨てる
    g = _good()
    g["parts"]["vocal"] = {"t": [10, 30, 5], "s": [800, 400, 600], "len": [52, 30, 10], "midi": [645, 672, 600], "weak": [0, 1, 0]}
    r = _js(t, f"""const o=O.checkOnsets({jq(g)}).onsets;
      const s=O.cleanSnap({{ver:2,parts:{{vocal:{{i:[1,0,2],q:[24,6,30],e:[0,0,0],ln:[300,500,700]}}}}}}, o);
      const no=O.cleanSnap({{ver:2,parts:{{vocal:{{i:[0],q:[6],e:[0]}}}}}}, o);
      return [Array.from(s.parts.vocal.q), Array.from(s.parts.vocal.ln), Array.from(s.parts.vocal.s), Array.from(no.parts.vocal.ln), 'ln' in s.parts.kick,
        O.cleanSnap({{ver:2,parts:{{vocal:{{i:[0],q:[6],e:[0],ln:[-1]}}}}}}, o), O.cleanSnap({{ver:2,parts:{{vocal:{{i:[0],q:[6],e:[0],ln:[1,2]}}}}}}, o),
        O.cleanSnap({{ver:2,parts:{{vocal:{{i:[0],q:[6],e:[0],ln:[0.5]}}}}}}, o), Array.from(O.cleanSnap({{ver:2,parts:{{}}}}, o).parts.vocal.ln)];""")
    t.eq(r[:3], [[6, 24, 30], [500, 300, 700], [800, 400, 600]], "歌の長さも q の順に並べ直す")
    t.eq((r[3], r[4]), ([0], False), "ln が無ければ 0・歌のほかには持たない")
    t.eq(r[5:8], [None, None, None], "ln が負・数が違う・小数なら捨てる")
    t.eq(r[8], [], "歌が無い時も空の ln")
    # 弱い打点の印 m: 並べ直しに付いてくる・無ければ 0・形が違えば全体を捨てる。lastQ（曲の終わりに使う一番後ろの打点）は弱い打点を数えない
    r = _js(t, f"""const o=O.checkOnsets({jq(g)}).onsets, V=x=>O.cleanSnap({{ver:2,parts:{{vocal:{{i:[1,0,2],q:[24,6,30],e:[0,0,0],...x}}}}}}, o);
      const s=V({{m:[0,2,1]}}).parts.vocal, no=V({{}}).parts.vocal, all=V({{m:[1,1,2]}}).parts.vocal;
      return [O.SNAP_VER, Array.from(s.m), [0,1,2].map(j=>O.weakOf(s,j)), Array.from(no.m), 'm' in V({{}}).parts.kick, Array.from(O.cleanSnap({{ver:2,parts:{{}}}}, o).parts.vocal.m),
        O.lastQ(s), O.lastQ(no), O.lastQ(all), O.lastQ(V({{}}).parts.kick), V({{m:[0,1]}}), V({{m:[0,3,0]}}), V({{m:[0,'1',0]}}), V({{m:1}})];""")
    t.eq(r[:3], [2, [2, 0, 1], [2, 0, 1]], "印 m も q の順に並べ直す")
    t.eq(r[3:6], [[0, 0, 0], False, []], "m が無ければ 0・歌のほかには持たない・歌が無い時も空")
    t.eq(r[6:10], [24, 30, None, None], "lastQ: 弱い打点を飛ばした一番後ろ・全部弱い／空なら null")
    t.eq(r[10:], [None] * 4, "m の数が違う・範囲の外・文字・配列でないなら捨てる")
    # 弱い打点の優先度 wp: 打点の形に立ち上がりと谷の列がある時だけ・打点の番号で引く（並べ直しても付いてくる）・weakP の値
    g["parts"]["vocal"].update(rise=[800, 950, 300], dip=[14, -15, 0])
    r = _js(t, f"""const c={{ver:2,parts:{{vocal:{{i:[1,0,2],q:[24,6,30],e:[0,0,0],m:[1,1,2]}}}}}}, o=O.checkOnsets({jq(g)}).onsets, s=O.cleanSnap(c,o).parts;
      delete o.parts.vocal.dip;
      return [Array.from(s.vocal.wp), [O.weakP(800,14),O.weakP(950,-15),O.weakP(300,0)], 'wp' in s.kick, O.cleanSnap(c,o).parts.vocal.wp];""")
    t.eq(r[0], r[1], "q の順（打点の番号 0・1・2）")
    t.eq(r[2:], [False, None], "歌のほかには無い・列が無ければ null")


# ---- 区間の初めの選択（autoLines・autoPick・利用者の決定 2026-12-13）----
_AUTO_JS = """
  // 合成の寄せた結果: mk({種類: [[拍, 強さ, (歌は)長さの拍, (歌は)寄せる前のずれ e（拍×1000）]]}) → cleanSnap の形（拍×12 の昇順）
  const mk=P=>{ const snap={parts:{}};
    for(const k of O.KINDS){ const a=(P[k]||[]).map(x=>[Math.round(x[0]*12),x[1],x[2]||0,x[3]||0]).sort((x,y)=>x[0]-y[0]);
      snap.parts[k]={i:Int32Array.from(a.map((_,j)=>j)),q:Int32Array.from(a.map(x=>x[0])),e:Int32Array.from(a.map(x=>x[3])),s:Int16Array.from(a.map(x=>x[1]))};
      if(k==='vocal') snap.parts[k].ln=Int32Array.from(a.map(x=>Math.round(x[2]*1000))); }
    return snap; };
  const regs=bs=>bs.map(b=>O.newRegion(b,''));
  const beats=(a,b,step=1)=>{ const o=[]; for(let x=a;x<b-1e-9;x+=step) o.push(x); return o; };
"""


def test_auto_pick_order(t):
    '''区間の初めの選択の順（利用者の決定）: 歌がある → 歌・無ければドラム（キック・スネア）が鳴っている → ドラム・無ければベース → ベース・
    最後にその他・その他の打点も無い区間は全部オフ（自分で取る区間）。オンにするのは 1 つのラインだけ（量 0.5・ドラムの中身はキック・スネア）'''
    r = _js(t, _AUTO_JS + """
      const A=O.AUTO, sV=A.vocal.s, sD=A.drums.s, sB=A.bass.s, sO=A.other.s;
      // 区間 0〜8: 全部が鳴る → 歌 ／ 8〜16: 歌が無い → ドラム ／ 16〜24: ベースとその他 → ベース ／ 24〜32: その他だけ ／ 32〜40: 何も無い ／
      // 40〜48: ハイハットだけ（ドラムの中身はキック・スネアで測る）→ その他も無い＝全部オフ
      const all=(a,b)=>beats(a,b);
      const snap=mk({vocal:all(0,8).map(b=>[b,sV,0.9]), kick:all(0,16).map(b=>[b,sD]), snare:all(0,16).map(b=>[b+0.5,sD]),
        bass:all(0,24).map(b=>[b,sB]), other:all(0,32).map(b=>[b,sO]), hihat:all(40,48).map(b=>[b,1000])});
      const rs=regs([0,8,16,24,32,40]);
      const ls=O.autoLines(snap, rs, 48);
      O.autoPick(rs, snap, 48);
      return {ls, pk:O.packPick(rs).regions.map(x=>[x.on,x.amt,x.drum]), none:O.autoLines(null, rs, 48), empty:O.autoLines(snap, [], 48)};""")
    t.eq(r["ls"], ["vocal", "drums", "bass", "other", None, None], "歌 → ドラム → ベース → その他 → 全部オフ（ハイハットだけは数えない）")
    amt = {"vocal": 0.5, "drums": 0.5, "bass": 0.5, "other": 0.5}
    t.eq(r["pk"], [[["vocal"], amt, ["kick", "snare"]], [["drums"], amt, ["kick", "snare"]], [["bass"], amt, ["kick", "snare"]],
                   [["other"], amt, ["kick", "snare"]], [[], amt, ["kick", "snare"]], [[], amt, ["kick", "snare"]]], "1 つのラインだけオン・量 0.5")
    t.eq((r["none"], r["empty"]), ([None] * 6, []), "寄せた結果が無い・区間が無い")


def test_auto_pick_thresholds(t):
    '''閾値の境目（値は O.AUTO から）: 8 マスの区間で、覆うマスの数がちょうど fill の所はある・1 マス少なければ無い。強さはちょうど s で数え、1 少なければ
    数えない。ドラム・ベースは 1 つの打点がその拍のマスから ring マスを覆う。その他は強さ s 以上の打点が 1 つでもあれば'''
    r = _js(t, _AUTO_JS + """
      const A=O.AUTO, N=8, out={};
      // 区間 [0,∞)・曲の終わり 8＝マス 0〜7。m マスだけ覆う打点（後ろへ寄せる＝ring がはみ出しても区間の中は m マス）
      const one=(line,m,s)=>{ const ring=line==='vocal'?1:line==='other'?1:A[line].ring, kinds=line==='drums'?['kick']:[line==='vocal'?'vocal':line];
        const P={}; for(const k of kinds) P[k]=[]; for(let c=N-m;c<N;c++) if(c>=0) for(const k of kinds) P[k].push(line==='vocal'?[c,s,0]:[c,s]);
        return O.autoLines(mk(P), regs([0]), N)[0]; };
      for(const line of ['vocal','drums','bass']){ const need=Math.ceil(A[line].fill*N-1e-9);
        out[line]={need, at:one(line,need,A[line].s), below:one(line,need-1,A[line].s), weak:one(line,N,A[line].s-1), full:one(line,N,1000)}; }
      // ring: 1 つの打点で ring マス（ドラム・ベース）
      const rg={}; for(const line of ['drums','bass']){ const k=line==='drums'?'kick':'bass', R=A[line].ring;
        const P={}; P[k]=[]; for(let c=0;c<N;c+=R) P[k].push([c,1000]);
        rg[line]=[R, O.autoLines(mk(P), regs([0]), N)[0]]; }
      // スネアもドラムに数える
      const sn=O.autoLines(mk({snare:beats(0,8).map(b=>[b,1000])}), regs([0]), N)[0];
      out.other={at:O.autoLines(mk({other:[[3,A.other.s]]}), regs([0]), N)[0], weak:O.autoLines(mk({other:[[3,A.other.s-1]]}), regs([0]), N)[0]};
      return {out, rg, sn, A:JSON.parse(JSON.stringify(A)), order:O.AUTO_ORDER};""")
    o = r["out"]
    for line in ("vocal", "drums", "bass"):
        t.eq((o[line]["at"], o[line]["below"]), (line, None), f"{line}: ちょうど fill（{o[line]['need']}/8 マス）はある・1 マス少なければ無い")
        t.eq((o[line]["weak"], o[line]["full"]), (None, line), f"{line}: 強さ s−1 の打点は数えない・強い打点で全部のマス")
    t.eq((r["rg"]["drums"][1], r["rg"]["bass"][1]), ("drums", "bass"), f"ring マスおきの打点で全部を覆う（ring＝{r['rg']['drums'][0]}・{r['rg']['bass'][0]}）")
    t.eq(r["sn"], "drums", "スネアもドラムに数える")
    t.eq((o["other"]["at"], o["other"]["weak"]), ("other", None), "その他: 強さ s の打点が 1 つでもあれば・s−1 だけなら全部オフ")
    t.eq(r["order"], ["vocal", "drums", "bass", "other"], "順")
    t.eq(r["A"]["vocal"], {"s": 300, "fill": 0.5}, "歌は ANP と同じ（強さ 0.3 以上・覆う割合 0.5 以上）")


def test_auto_pick_vocal_like_anp(t):
    '''歌の測り方は ANP（music.sing・form._fill）と同じ: 音符は寄せる前の位置（q/12 + e/1000）の拍のマスから、頭＋長さの拍のマスまで（両端を含む）を覆う。
    区間の拍のマスは区間の頭以上で始まるマス・最後の区間の終わりは曲の終わり。短い区間（拍のマスを含まない）は頭の拍のマス'''
    r = _js(t, _AUTO_JS + """
      const s=O.AUTO.vocal.s;
      // 区間 [0,4)・[4,8): 拍 4 に寄せた音符が、寄せる前は 3.9（e=-100）・長さ 0.2 → マス 3 と 4。拍 5.5 から長さ 1.6 → マス 5・6・7
      const a=O.autoLines(mk({vocal:[[4,s,0.2,-100],[5.5,s,1.6]]}), regs([0,4]), 8);
      // マス 3 だけ（[0,4) は 1/4＝無い）・[4,8) は 4・5・6・7 → ある
      // 最後の区間の終わり: 曲の終わり 16 なら [8,16) の 8 マス・終わり 10 なら 2 マス
      const v=mk({vocal:[[8,s,0.5],[9,s,0.5]]});
      const end16=O.autoLines(v, regs([0,8]), 16)[1], end10=O.autoLines(v, regs([0,8]), 10)[1];
      // 短い区間 [3.25,3.75) は頭の拍のマス 3
      const short=O.autoLines(mk({vocal:[[3,s,0]]}), regs([0,3.25,3.75]), 8);
      // 重い音符（長さが曲より長い）でもマスの数で止まる
      const long=O.autoLines(mk({vocal:[[0,s,1e6]]}), regs([0,4]), 8);
      return {a, end16, end10, short, long};""")
    t.eq(r["a"], [None, "vocal"], "寄せる前の位置から・長さの分まで（両端のマスを含む）")
    t.eq((r["end16"], r["end10"]), (None, "vocal"), "最後の区間は曲の終わりまで")
    t.eq(r["short"], [None, "vocal", None], "短い区間は頭の拍のマス")
    t.eq(r["long"], ["vocal", "vocal"], "長い音符")


def test_grid_key(t):
    '''目盛りの比べ方: 鍵の順をそろえ・song は見ない・省いた値は 0／空／null'''
    r = _js(t, """return [O.gridKey({song:'a',ms:null,mb:0,tp:[],leadMs:160,bpm:150}), O.gridKey({bpm:150,leadMs:160}),
      O.gridKey({bpm:150,leadMs:160,tp:[[8,200]],mb:2,ms:[[0,0.5,3]],song:'b'})];""")
    t.eq(r[0], r[1], "song・省いた値")
    t.eq(json.loads(r[2]), {"bpm": 150, "leadMs": 160, "tp": [[8, 200]], "mb": 2, "ms": [[0, 0.5, 3]]}, "5 つの値")
    t.eq(list(json.loads(r[0]).keys()), ["bpm", "leadMs", "tp", "mb", "ms"], "鍵の順")


def test_default_regions(t):
    '''区間の既定: 構成の細かい区切りの頭と終わりで切る（最後の区切りの終わりは切らない＝最後の区間は曲の終わりまで・隙間と頭の前は記号なし・
    細かすぎる区間はまとめる）。区切りが無ければ 8 小節（32 拍）ごと。曲の長さが分からなければ 1 つ'''
    segs = [{"start": 2, "end": 6, "key": "A"}, {"start": 6, "end": 10, "key": "B"}, {"start": 12, "end": 16, "key": "A"},
            {"start": 16, "end": 16.05, "key": "C"}, {"start": 16.05, "end": 20, "key": "D"}]
    r = _js(t, f"""const f=rs=>rs.map(x=>[x.b,x.key]);
      return [f(O.defaultRegions({jq(segs)}, 100)), f(O.defaultRegions([], 100)), f(O.defaultRegions([], 0)), f(O.defaultRegions(null, 64)),
        O.defaultRegions([],100)[0].use, O.defaultRegions([],100)[0].drum];""")
    t.eq(r[0], [[0, ""], [2, "A"], [6, "B"], [10, ""], [12, "A"], [16.05, "D"]], "構成の細かい区切りから")
    t.eq(r[1], [[0, ""], [32, ""], [64, ""], [96, ""]], "8 小節ごと")
    t.eq(r[2], [[0, ""]], "長さが分からない")
    t.eq(r[3], [[0, ""], [32, ""]], "ちょうど 64 拍")
    t.eq(r[4], {"vocal": {"on": False, "amt": 0.5}, "drums": {"on": True, "amt": 0.5}, "bass": {"on": False, "amt": 0.5}, "other": {"on": False, "amt": 0.5}},
         "寄せた結果が無い時の仮の選択（ドラムだけ・量は真ん中。寄せた結果で測る初めの選択は autoPick）")
    t.eq(r[5], {"kick": True, "snare": True, "hihat": False}, "ドラムの中身（キック・スネア）")


def test_split_join_same(t):
    '''分ける（端の 1/12 拍より近い所は断る・後ろは同じ記号と選択）・つなぐ（隣り合って選んだ物だけ・選択は先頭の物）・同じ記号・拍の区間'''
    r = _js(t, """const rs=O.defaultRegions([{start:0,end:4,key:'A'},{start:4,end:8,key:'B'},{start:8,end:12,key:'A'}], 12);
      rs[1].use.vocal={on:true,amt:0.8};
      const sp=O.splitRegion(rs, 5), f=x=>x.map(r=>[r.b,r.key,r.use.vocal.on]);
      const j=O.joinRegions(sp.regions, new Set([1,2,3]));
      return [f(rs), sp.at, f(sp.regions), O.splitRegion(rs,4.05), O.splitRegion(rs,-1), f(j.regions), [...j.sel], O.joinRegions(rs,new Set([0,2])),
        O.sameKey(rs,0), O.sameKey(rs,1), O.regionAt(rs,7.99), O.regionAt(rs,8), O.regionAt(rs,-3), O.regionSpan(rs,2)[1], O.regionQ(rs,1)];""")
    t.eq(r[0], [[0, "A", False], [4, "B", True], [8, "A", False]], "元")
    t.eq((r[1], r[2]), (1, [[0, "A", False], [4, "B", True], [5, "B", True], [8, "A", False]]), "拍 5 で分ける（後ろも同じ記号・選択）")
    t.eq((r[3], r[4]), (None, None), "端に近すぎる・負の拍")
    t.eq((r[5], r[6]), ([[0, "A", False], [4, "B", True]], [1]), "つなぐ（2〜4 をまとめる）")
    t.eq(r[7], None, "隣り合っていなければつながない")
    t.eq((r[8], r[9]), ([0, 2], [1]), "同じ記号")
    t.eq((r[10], r[11], r[12]), (1, 2, 0), "拍の区間")
    t.eq(r[13], None, "最後の区間の終わり＝Infinity（JSON では null）")
    t.eq(r[14], [48, 96], "打点の範囲（拍×12）")


def test_pick_save_and_check(t):
    '''保存の形（pick）: 往復で同じ。ファイル由来のおかしな区間（負の拍・増えない拍・文字の拍）・知らないライン・量の範囲の外は捨てる／既定に。
    最初の区間は 0 から・使える区間が無ければ null'''
    r = _js(t, """const rs=O.defaultRegions([{start:0,end:4,key:'A'},{start:4,end:8,key:'B'}], 8);
      rs[1].use.vocal={on:true,amt:0.73456}; rs[1].drum.hihat=true;
      const p=O.packPick(rs), back=O.packPick(O.checkPick(JSON.parse(JSON.stringify(p))));
      const bad=O.checkPick({v:1,regions:[{beat:2,key:'Zebra-long-key',on:['vocal','nope'],amt:{vocal:2,drums:0.3},drum:['kick','x']},{beat:1},{beat:'5'},null,{beat:-1},{beat:9,key:'\\u0007Q'}]});
      return [p, back, bad.map(x=>[x.b,x.key,x.use.vocal,x.use.drums,x.drum]), O.checkPick({v:2,regions:[]}), O.checkPick({v:1,regions:[{beat:-3}]})];""")
    t.eq(r[0]["regions"][1], {"beat": 4, "key": "B", "on": ["vocal", "drums"], "amt": {"vocal": 0.735, "drums": 0.5, "bass": 0.5, "other": 0.5},
                              "drum": ["kick", "snare", "hihat"]}, "保存の形（量は 1/1000 に丸める）")
    t.eq(r[1], r[0], "往復")
    t.eq(r[2], [[0, "Zebra-lo", {"on": True, "amt": 0.5}, {"on": False, "amt": 0.3}, {"kick": True, "snare": False, "hihat": False}],
                [9, "Q", {"on": False, "amt": 0.5}, {"on": False, "amt": 0.5}, {"kick": False, "snare": False, "hihat": False}]], "おかしな値")
    t.eq((r[3], r[4]), (None, None), "版が違う・使える区間が無い")


_SNAP_JS = """
// 合成の寄せた結果: キック＝拍の頭（小節の頭 1000・ほか 850）・スネア＝2・4 拍目（900）・ハイハット＝1/4 拍（半拍 700・ほか 400）＋拍 4〜6 の 3 連符（500）
const ons={ver:1,calc:1,unit:[128,22050],dur:20,audio:'',sep:'',parts:{}};
for(const k of O.KINDS) ons.parts[k]=k==='vocal'?{t:[],s:[],len:[],midi:[],weak:[]}:{t:[],s:[]};
const P={}; const add=(k,q,s)=>{ (P[k]=P[k]||[]).push([q,s]); };
for(let b=0;b<16;b++){ add('kick',b*12,b%4===0?1000:850); if(b%2===1) add('snare',b*12,900);
  for(let x=0;x<4;x++) add('hihat',b*12+x*3,x===2?700:x===0?400:400); }
for(let b=4;b<6;b++){ add('hihat',b*12+4,500); add('hihat',b*12+8,500); }
const snap={parts:{}};
for(const k of O.KINDS){ const a=(P[k]||[]).sort((x,y)=>x[0]-y[0]);
  snap.parts[k]={i:Int32Array.from(a.map((_,j)=>j)),q:Int32Array.from(a.map(x=>x[0])),e:new Int32Array(a.length),s:Int16Array.from(a.map(x=>x[1]))}; }
const prepOf=()=>{ const m=new Map(); return (i,line,kinds,q0,q1)=>{ const k=line+kinds+q0+q1; if(!m.has(k)) m.set(k,O.prepLine(snap,kinds,q0,q1)); return m.get(k); }; };
"""


def test_pick_monotone(t):
    '''選び方: T(a)・G(a) は a について下がるだけ。つまみを 0→1 へ上げると、選ぶ打点は足されるだけ（前に選んだ物が消えない）。
    a=0 は区間で一番強い拍の頭だけ・1 拍あけ、a=1 は全部（別の拍なら）。3 連符（1/3 拍）もそのまま候補'''
    r = _js(t, _SNAP_JS + """
      const T=[], G=[]; for(let i=0;i<=20;i++){ T.push(O.T(i/20)); G.push(O.G(i/20)); }
      const c=O.prepLine(snap,['kick','snare','hihat'],0,16*12);
      const sets=[]; let nested=true, prev=null;
      for(let i=0;i<=40;i++){ const s=new Set(O.pickOf(c,i/40).map(o=>o.q)); if(prev) for(const q of prev) if(!s.has(q)) nested=false; prev=s; sets.push(s.size); }
      const a0=O.pickOf(c,0).map(o=>o.q).sort((a,b)=>a-b), a1=O.pickOf(c,1).map(o=>o.q);
      // 乱数の打点でも単調（区間ごと・種類ごとに一番強い物で割る・同じ q は 1 つ）
      let rnd=12345; const R=()=>{ rnd=(rnd*1103515245+12345)%2147483648; return rnd/2147483648; };
      const rs={parts:{}}; for(const k of O.KINDS){ const a=[]; for(let j=0;j<300;j++) a.push([Math.floor(R()*64*12),Math.floor(R()*1001)]); a.sort((x,y)=>x[0]-y[0]);
        rs.parts[k]={q:Int32Array.from(a.map(x=>x[0])),s:Int16Array.from(a.map(x=>x[1])),i:new Int32Array(a.length),e:new Int32Array(a.length)}; }
      let nested2=true;
      for(const kinds of [['kick','snare','hihat'],['vocal'],['other']]){ const cc=O.prepLine(rs,kinds,48,600); let pv=null;
        for(let i=0;i<=50;i++){ const s=new Set(O.pickOf(cc,i/50).map(o=>o.q)); if(pv) for(const q of pv) if(!s.has(q)) nested2=false; pv=s; } }
      return {T,G,nested,sizes:sets,a0,a1n:a1.length,distinct:new Set([...Array.from(snap.parts.kick.q),...Array.from(snap.parts.snare.q),...Array.from(snap.parts.hihat.q)]).size,
        trip:a1.filter(q=>q%12===4||q%12===8).sort((a,b)=>a-b),nested2};""")
    t.ok(all(r["T"][i] >= r["T"][i + 1] for i in range(20)) and all(r["G"][i] > r["G"][i + 1] for i in range(20)), "T・G は下がるだけ")
    t.eq((r["T"][0], r["T"][20], r["G"][0], round(r["G"][20], 9)), (1, 0, 1, round(1 / 12, 9)), "端の値")
    t.ok(r["nested"], "つまみを上げると足されるだけ")
    t.ok(all(r["sizes"][i] <= r["sizes"][i + 1] for i in range(40)), f"数は増えるだけ: {r['sizes']}")
    t.eq(r["a0"], [0, 12, 36, 48, 60, 84, 96, 108, 132, 144, 156, 180], "a=0: 種類ごとに区間で一番強い拍の頭だけ（キックの小節の頭・スネア）")
    t.eq(r["a1n"], r["distinct"], "a=1: 別の拍なら全部")
    t.eq(r["trip"], [52, 56, 64, 68], "3 連符（拍 4・5 の 1/3・2/3）も選ばれる")
    t.ok(r["nested2"], "乱数の打点でも単調")


_WEAK_JS = """
  // 弱い打点を足す前（2026-12-13 の版）の計算の写し: 優先度・dq・選ぶ・区間の初めの選択。弱い打点を除いた寄せた結果に掛けて、今の答えと比べる
  const oldPrep=(snap,kinds,q0,q1)=>{ const byQ=new Map();
    for(const k of kinds){ const P=snap.parts[k]; const lo=Number.isFinite(q0)?O.lowerBound(P.q,q0):0, hi=Number.isFinite(q1)?O.lowerBound(P.q,q1):P.q.length;
      let mx=0; for(let j=lo;j<hi;j++) if(P.s[j]>mx) mx=P.s[j];
      const kw=O.PICK.kindW[k]??1;
      for(let j=lo;j<hi;j++){ const q=P.q[j], p=mx>0?(P.s[j]/mx)*O.PICK.posW[O.level(q)]*kw:0; const o=byQ.get(q); if(!o||p>o.p) byQ.set(q,{q,p,k,j}); } }
    const c=[...byQ.values()].sort((a,b)=>b.p-a.p||a.q-b.q), qs=[];
    for(const o of c){ const at=O.lowerBound(qs,o.q); let d=Infinity; if(at<qs.length) d=Math.min(d,qs[at]-o.q); if(at>0) d=Math.min(d,o.q-qs[at-1]); o.dq=d; qs.splice(at,0,o.q); }
    return c; };
  const oldPick=(c,a)=>{ const t=1-a-1e-12, g=Math.pow(1/12,a)*12-1e-9; return c.filter(o=>o.p>=t&&o.dq>=g); };
  const oldAuto=(snap,rs,end)=>{ let top=Math.max(end,rs[rs.length-1].b+1);
    for(const k of O.KINDS){ const P=snap.parts[k]; if(P.q.length) top=Math.max(top,P.q[P.q.length-1]/12+1); }
    const n=Math.ceil(top)+1, cov={};
    for(const l of O.AUTO_ORDER){ const on=new Uint8Array(n), A=O.AUTO[l], set=(a,z)=>{ for(let c=Math.max(0,a);c<=Math.min(n-1,z);c++) on[c]=1; };
      if(l==='vocal'){ const P=snap.parts.vocal; for(let j=0;j<P.q.length;j++){ if(P.s[j]<A.s) continue; const st=P.q[j]/12+P.e[j]/1000; set(Math.trunc(st),Math.trunc(st+P.ln[j]/1000)); } }
      else for(const k of (l==='drums'?['kick','snare']:[l])){ const P=snap.parts[k]; for(let j=0;j<P.q.length;j++) if(P.s[j]>=A.s){ const c=Math.floor(P.q[j]/12); set(c,c+(A.ring||1)-1); } }
      cov[l]=on; }
    return rs.map((r,i)=>{ const b1=i+1<rs.length?rs[i+1].b:end; let c0=Math.ceil(r.b-1e-9), c1=Math.ceil(b1-1e-9); if(c1<=c0){ c0=Math.floor(r.b); c1=c0+1; }
      c0=Math.min(n,c0); c1=Math.max(c0,Math.min(n,c1));
      for(const l of O.AUTO_ORDER){ let m=0; for(let c=c0;c<c1;c++) m+=cov[l][c]; if(l==='other'?m>0:(c1>c0?m/(c1-c0):0)>=O.AUTO[l].fill-1e-12) return l; }
      return null; }); };
  // 種類ごとの [[q, 強さ, e, ln, m]] → 寄せた結果（cleanSnap の形）・弱い打点を除いた物（前の計算に渡す）
  const mk=P=>{ const snap={parts:{}};
    for(const k of O.KINDS){ const a=(P[k]||[]).slice().sort((x,y)=>x[0]-y[0]);
      snap.parts[k]={i:Int32Array.from(a.map((_,j)=>j)),q:Int32Array.from(a.map(x=>x[0])),s:Int16Array.from(a.map(x=>x[1])),e:Int32Array.from(a.map(x=>x[2]||0))};
      if(k==='vocal'){ snap.parts[k].ln=Int32Array.from(a.map(x=>x[3]||0)); snap.parts[k].m=Uint8Array.from(a.map(x=>x[4]||0)); } }
    return snap; };
  const normal=P=>({...P, vocal:(P.vocal||[]).filter(x=>!x[4])});
  const prep=sn=>{ const m=new Map(); return (i,line,kinds,q0,q1)=>{ const k=line+kinds+q0+q1; if(!m.has(k)) m.set(k,O.prepLine(sn,kinds,q0,q1)); return m.get(k); }; };
  // 前の「使う打点」（区間ごと・オンのパートだけ）
  const oldUsed=(snap,rs)=>{ const u=new Set(); rs.forEach((r,i)=>{ const [q0,q1]=O.regionQ(rs,i);
      for(const l of O.LINES){ if(!r.use[l].on) continue; const kinds=l==='drums'?O.DRUM_KINDS.filter(k=>r.drum[k]):O.LINE_KINDS[l]; for(const o of oldPick(oldPrep(snap,kinds,q0,q1),r.use[l].amt)) u.add(o.q); } });
    return [...u].sort((a,b)=>a-b); };
"""


def test_weak_p(t):
    '''弱い打点の優先度（weakP・量 1−p の所で出る）: 確からしい物（立ち上がり 0.9 以上、または 0.7 以上で谷 1dB 以上）は全部が量 0.51〜0.59・残りは全部が 0.61 から先・
    どちらも立ち上がりの強い順。残りは、人の譜面 150 曲の残りの立ち上がりの分布（10% ごと）で、量 0.1 ごとに同じくらいずつ出る'''
    r = _js(t, """
      const at=(r,d)=>1-O.weakP(r,d), sure=(r,d)=>r>=900||(r>=700&&d>=10), bad=[], rec=[1,0], rest=[1,0];
      for(let d=-200;d<=200;d+=(d>=-20&&d<30?1:10)){ let pr=null, ps=null;
        for(let r=0;r<=2000;r++){ const a=at(r,d), s=sure(r,d), W=s?rec:rest; W[0]=Math.min(W[0],a); W[1]=Math.max(W[1],a);
          if(s){ if(ps!==null&&a>ps) bad.push([r,d]); ps=a; } else { if(pr!==null&&a>=pr) bad.push([r,d]); pr=a; } } }
      return {bad:bad.slice(0,5), rec, rest, max:O.weakP(2000,200), dec:[742,667,616,577,541,508,472,434,383].map(r=>at(r,0)),
        edge:[[900,-200],[899,9],[899,10],[700,10],[700,9],[699,29]].map(([r,d])=>at(r,d)<0.6)};""")
    t.eq(r["bad"], [], "立ち上がりが強いほど先（残りは必ず差が付く）")
    t.ok(0.5 < r["rec"][0] and r["rec"][1] <= 0.6, f"確からしい物の量 {r['rec']}")
    t.ok(0.6 < r["rest"][0] and r["rest"][1] <= 1, f"残りの量 {r['rest']}")
    t.eq(r["edge"], [True, False, True, True, False, False], "条件の境目")
    t.ok(all(abs(a - (0.61 + 0.039 * (i + 1))) < 0.02 for i, a in enumerate(r["dec"])), f"残りは 10% ごとに同じくらいの間隔 {[round(a, 3) for a in r['dec']]}")


def test_weak_vocal_by_rise(t):
    '''立ち上がりと谷の列がある打点: 弱い打点は立ち上がりの強い順に出る（高さの変わった物・強さ・位置によらない）。列の無い同じ打点は、今までの順（高さの変わった物から）'''
    from onset_helpers import WEAK_AT, WEAK_RISE, sample_snap, weak_onsets
    new, old = weak_onsets(rise=True), weak_onsets()
    r = _js(t, f"""const at=(ons,snap)=>{{ const s=O.cleanSnap(snap,O.checkOnsets(ons).onsets), c=O.prepLine(s,['vocal'],48,144), w={{}}, n={{}};
        for(let i=0;i<=1000;i++) for(const o of O.pickOf(c,i/1000)){{ const m=o.weak?w:n; if(!(o.q/12 in m)) m[o.q/12]=i/1000; }}
        return [w,n]; }};
      return [at({jq(new)},{jq(sample_snap(new))}), at({jq(old)},{jq(sample_snap(old))})];""")
    (w, n), (w0, n0) = [[{float(k): v for k, v in m.items()} for m in x] for x in r]
    t.eq(sorted(w), sorted(float(b) for b in WEAK_AT), "弱い打点は全部出る")
    t.ok(all(abs(w[b] - a) < 0.0015 for b, a in WEAK_AT.items()), f"出てくる量 {w}")
    t.ok([b for b in sorted(w, key=w.get)] == sorted(w, key=lambda b: (not (WEAK_RISE[b][0] >= 900 or (WEAK_RISE[b][0] >= 700 and WEAK_RISE[b][1] >= 10)), -WEAK_RISE[b][0])),
         "確からしい物 → 残り・どちらも立ち上がりの強い順")
    t.eq(n, n0, "ふつうの物が出る量は同じ")
    t.eq(sorted(w0, key=w0.get)[:2], [5.0, 9.0], "列の無い打点は高さの変わった物（m=2）から")


def test_weak_vocal_pick(t):
    '''立ち上がりと谷の列の無い打点（前に保存した物・ANP が作った物）の順は今までのまま:
    歌の弱い打点（寄せた結果の m が 1・2）は、量が 0.5 を超えた所から、確からしい順に出る: 高さの変わった物（m=2）の拍の頭 → 半拍 → 変わらない物（m=1）の
    拍の頭 → 半拍。ふつうの物と同じ拍の弱い打点は別に数えない。ふつうの物が無い区間でも量 0.5 までは出ない・1.0 で全部'''
    r = _js(t, _WEAK_JS + """
      // 区間 0〜24 拍: ふつう＝拍 0・8（1000）・拍 12（300）。弱い＝拍 2（m2）・拍 4.5（m2）・拍 5（m1）・拍 6.5（m1）・拍 8（ふつうと同じ拍・m2）・拍 10（m2・強さ 500）。
      // 拍 20 はふつう（360・すぐ後ろの拍 20.25 に 100）と強い弱い物（m2・1000）が同じ拍＝ふつうの物の優先度と間のまま出る
      const P={vocal:[[0,1000],[96,1000],[144,300],[240,360],[243,100],[240,1000,0,0,2],[24,1000,0,0,2],[54,1000,0,0,2],[60,1000,0,0,1],[78,1000,0,0,1],[96,900,0,0,2],[120,500,0,0,2]]};
      const sn=mk(P), c=O.prepLine(sn,['vocal'],0,288), at={};
      for(let i=0;i<=1000;i++){ const a=i/1000; for(const o of O.pickOf(c,a)) if(!(o.q/12 in at)) at[o.q/12]=a; }
      // 弱い物だけの区間（16 拍〜）
      const only=mk({vocal:[[192,400,0,0,2],[204,200,0,0,1]]}), co=O.prepLine(only,['vocal'],192,Infinity);
      return {at, p:c.map(o=>[o.q/12,Math.round(o.p*1e6)/1e6,o.weak]), only:[0,0.5,0.6,1].map(a=>O.pickOf(co,a).map(o=>o.q/12)), PK:[O.PICK.weakMax,O.T(O.DEF_AMT)]};""")
    t.ok(r["PK"][0] < r["PK"][1], f"弱い打点の優先度の上限 {r['PK'][0]} は、量の初め（0.5）の下限 {r['PK'][1]} より小さい")
    t.eq([x[0] for x in r["p"]], [0, 8, 20, 12, 20.25, 2, 4.5, 5, 10, 6.5], "ふつうの物の後ろに弱い物（同じ拍 8・20 はふつうの物の 1 つだけ）")
    at = {float(k): v for k, v in r["at"].items()}
    t.eq(at, {0.0: 0, 8.0: 0, 12.0: 0.6, 2.0: 0.51, 4.5: 0.608, 5.0: 0.706, 6.5: 0.765, 10.0: 0.755, 20.0: 0.52, 20.25: 0.92}, "出てくる量")
    t.eq(r["only"], [[], [], [16], [16, 17]], "ふつうの物が無い区間")


def test_weak_vocal_keeps_old_answers(t):
    '''弱い打点を足しても（乱数の打点・区間・つまみ）: 量 0.5 以下なら使う打点は前の計算（弱い打点を捨てていた版の写し）と完全に同じ・どの量でも前に選ばれる物は
    全部選ばれる・量を上げると足されるだけ・量 1.0 で別の拍の弱い打点が全部出る・ふつうの物の「選んだ」印は 0.5 以下で前と同じ・区間の初めの選択も同じ。
    立ち上がりと谷の列のある打点（半分の回・でたらめな値）でも無い打点でも'''
    r = _js(t, _WEAK_JS + """
      let rnd=20261220; const R=()=>{ rnd=(rnd*1103515245+12345)%2147483648; return rnd/2147483648; }, RI=n=>Math.floor(R()*n);
      const bad={low:0,keep:0,mono:0,all:0,flag:0,auto:0,last:0}, n={weakUsed:0,weakAll:0,vocalAuto:0,cmp:0}, same=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
      for(let it=0;it<120;it++){
        const P={}, dense=10+RI(140);
        for(const k of O.KINDS){ P[k]=[]; const m=k==='vocal'?dense:RI(60);
          for(let j=0;j<m;j++){ const w=k==='vocal'&&R()<0.5; P[k].push([w?RI(64*2)*6:k==='vocal'?RI(64*4)*3:RI(64*12), R()<0.1?0:RI(1001), RI(200)-100, RI(1500), w?1+RI(2):0]); } }
        if(it%3===0) P.vocal=P.vocal.filter(x=>x[4]||x[0]<30*12);   // 後ろは弱い打点だけ（曲の終わり・ふつうの物の無い区間）
        const sn=mk(P), old=mk(normal(P));
        if(it%2) sn.parts.vocal.wp=Float64Array.from(sn.parts.vocal.q,()=>O.weakP(RI(2001),RI(401)-200));
        if(O.lastQ(sn.parts.vocal)!==(old.parts.vocal.q.length?old.parts.vocal.q[old.parts.vocal.q.length-1]:null)) bad.last++;
        const bs=[...new Set([0,...Array.from({length:RI(8)},()=>RI(64*12)/12)])].sort((a,b)=>a-b);
        const base=bs.map(b=>{ const g=O.newRegion(b,''); for(const l of O.LINES) g.use[l].on=l==='vocal'||R()<0.3; for(const k of O.DRUM_KINDS) g.drum[k]=R()<0.6; return g; });
        const end=40+RI(30), al=O.autoLines(sn,base,end);
        if(!same(al,oldAuto(old,base,end))) bad.auto++;
        n.vocalAuto+=al.filter(l=>l==='vocal').length;
        const pr=prep(sn), seenQ=P.vocal.map(x=>x[0]); let prev=new Set();
        for(let i=0;i<=40;i++){ const a=i/40, rs=base.map(g=>{ const x=O.newRegion(g.b,'',g); for(const l of O.LINES) x.use[l].amt=a; return x; });
          const u=O.computeUse(sn,rs,pr), now=Array.from(u.used), was=oldUsed(old,rs), S=new Set(now); n.cmp++;
          if(a<=0.5&&!same(now,was)) bad.low++;
          if(was.some(q=>!S.has(q))) bad.keep++;
          for(const q of prev) if(!S.has(q)){ bad.mono++; break; }
          if(i===40&&seenQ.some(q=>!S.has(q))) bad.all++;
          if(a<=0.5){ const o=O.computeUse(old,rs,prep(old)), V=sn.parts.vocal; let j0=0;   // ふつうの物の印は、弱い打点の無い時と同じ
            for(let j=0;j<V.q.length;j++) if(!V.m[j]){ if(u.flags.vocal[j]!==o.flags.vocal[j0++]) { bad.flag++; break; } } }
          if(i===40){ n.weakAll+=sn.parts.vocal.m.filter(x=>x).length; n.weakUsed+=now.length-oldUsed(old,rs).length; }
          prev=S; }
      }
      return {bad,n};""")
    t.eq(r["bad"], {"low": 0, "keep": 0, "mono": 0, "all": 0, "flag": 0, "auto": 0, "last": 0}, "前の答えが残る・単調・1.0 で全部")
    t.ok(r["n"]["cmp"] == 120 * 41 and r["n"]["weakAll"] > 1500 and r["n"]["weakUsed"] > 500 and r["n"]["vocalAuto"] > 30, f"弱い打点・歌の区間が十分に混ざっている {r['n']}")


def test_compute_use(t):
    '''使う打点: 区間ごとに、オンのパート（ドラムはオンの中身だけ）の選んだ打点を合わせる（同じ拍は 1 つ・拍×12 の昇順）。オフの区間・パートは入らない。
    選んだ印（flags）は同じ拍のオンの種類に全部付く'''
    r = _js(t, _SNAP_JS + """
      const rs=O.defaultRegions([{start:0,end:8,key:'A'},{start:8,end:16,key:'B'}], 16);
      rs[0].use.drums.amt=1; rs[0].drum.hihat=true;     // 区間 1: キック・スネア・ハイハット 全部
      rs[1].use.drums.amt=0;                            // 区間 2: 量 0＝小節の頭だけ
      const u=O.computeUse(snap, rs, prepOf());
      rs[1].use.drums.on=false;
      const u2=O.computeUse(snap, rs, prepOf());
      const kq=Array.from(snap.parts.kick.q), sq=Array.from(snap.parts.snare.q);
      return {used:Array.from(u.used), counts:u.counts, used2:Array.from(u2.used).filter(q=>q>=96), counts2:u2.counts,
        kickFlag:kq.map((q,j)=>u.flags.kick[j]?q:-1).filter(q=>q>=0), snareFlag:sq.map((q,j)=>u.flags.snare[j]?q:-1).filter(q=>q>=0),
        none:Array.from(O.computeUse(null, rs, prepOf()).used)};""")
    first = [q for q in r["used"] if q < 96]
    t.eq(len(first), 8 * 4 + 4, "区間 1: 1/4 拍の全部＋3 連符 4 個")
    t.ok(any(q % 12 == 4 for q in first), "3 連符の拍（q%12==4）")
    t.eq([q for q in r["used"] if q >= 96], [96, 108, 132, 144, 156, 180], "区間 2: 量 0＝種類ごとに一番強い拍の頭だけ（キックの小節の頭・スネア）")
    t.eq(r["used"], sorted(set(r["used"])), "昇順・同じ拍は 1 つ")
    t.eq(r["counts"], [36, 6], "区間ごとの数")
    t.eq((r["used2"], r["counts2"][1]), ([], 0), "ドラムをオフにした区間は入らない")
    t.eq([q for q in r["kickFlag"] if q >= 96], [96, 108, 132, 144, 156, 180], "同じ拍のオンの種類には全部印（キック）")
    t.eq([q for q in r["snareFlag"] if q >= 96], [108, 132, 156, 180], "スネアの印")
    t.eq(r["none"], [], "寄せた結果が無ければ空")


def test_lower_bound_and_level(t):
    '''二分探索（x 以上の最初の位置）と拍の中の位置（拍の頭・半拍・1/4 拍・1/3 拍）'''
    r = _js(t, """const a=Int32Array.from([0,3,3,6,12]);
      return [[-1,0,1,3,4,12,13].map(x=>O.lowerBound(a,x)), O.lowerBound([],5), [0,6,3,9,4,8,1,24].map(O.level)];""")
    t.eq(r, [[0, 0, 1, 1, 3, 4, 5], 0, [0, 1, 2, 2, 3, 3, 3, 0]], "結果")


# ---- 分割「打点」（ホイール・←→ の飛ぶ先と置く拍・2026-12-13）----
_NAV_JS = """
  // 区間: 0〜8 打点を使う（ドラム）・8〜16 使わない（パート無し＝自分で取る）・16〜 使う（その他）。数字の分割は 1/4（n=4）
  const rs=O.defaultRegions([{start:0,end:8,key:'A'},{start:8,end:16,key:'B'},{start:16,end:24,key:'C'}], 24);
  for(const l of O.LINES) rs[1].use[l].on=false;
  rs[2].use.drums.on=false; rs[2].use.other.on=true;
  const beats=[0,1,28/12,4,4.5,7.75,198/12,18,248/12];   // 打点の拍＝q/12（28/12＝2⅓・198/12＝16.5・248/12＝20⅔）
  const nav={beats,regions:rs,n:4};
"""


def test_nav_region_uses_and_grid(t):
    '''打点を使う区間か（オンのパートが 1 つ以上・ドラムは中身が 1 つ以上）と、数字の分割の次・前（目盛りの上なら隣・拍＝整数 ÷ n）'''
    r = _js(t, _NAV_JS + """
      const off=O.newRegion(0,''); off.drum={kick:false,snare:false,hihat:false};   // ドラムはオンでも中身が全部オフ＝使わない
      return {uses:rs.map(O.regionUses), drumNoKind:O.regionUses(off),
        g:[O.gridStep(1,1,4),O.gridStep(1,-1,4),O.gridStep(1.1,1,4),O.gridStep(1.1,-1,4),O.gridStep(7/3,1,3),O.gridStep(7/3,-1,3),O.gridStep(0,-1,2)]};""")
    t.eq(r["uses"], [True, False, True], "区間ごと（パート無しの区間は使わない）")
    t.eq(r["drumNoKind"], False, "ドラムだけオンで中身が全部オフ＝使わない")
    t.eq(r["g"], [1.25, 0.75, 1.25, 1.0, 8 / 3, 2.0, -0.5], "数字の目盛りの次・前（k/n と最後の桁まで同じ）")


def test_nav_step(t):
    '''飛ぶ先: 使う打点の次・前。打点を使わない区間では数字の分割の目盛り。境目をまたぐ時は向きの先で一番近い物
    （次の区間が使わない区間ならその頭の目盛り・使う区間ならその最初の打点）。3 連符の打点は q/12 のまま。先が無ければ null'''
    r = _js(t, _NAV_JS + """
      const walk=(from,dir,n)=>{ const out=[]; let b=from; for(let i=0;i<n;i++){ const x=O.navStep(b,dir,nav); if(x==null){ out.push(null); break; } out.push(x); b=x; } return out; };
      return {fwd:walk(0,1,44), back:walk(248/12,-1,44), mid:[O.navStep(2.5,1,nav),O.navStep(2.5,-1,nav),O.navStep(9.1,1,nav),O.navStep(9.1,-1,nav)],
        empty:O.navStep(3,1,{beats:[],regions:rs,n:4})};""")
    grid = [8 + i / 4 for i in range(32)]   # 8〜15.75（使わない区間・1/4）
    want = [1, 28 / 12, 4, 4.5, 7.75] + grid + [198 / 12, 18, 248 / 12, None]
    t.eq(r["fwd"], want, "0 から進む: 打点 → 使わない区間の頭の目盛り 8 → 1/4 ずつ → 次の区間の最初の打点 16.5 → … → 先が無い＝null")
    t.eq(r["back"], list(reversed([0, 1, 28 / 12, 4, 4.5, 7.75] + grid + [198 / 12, 18])) + [None],
         "20⅔ から戻る: 同じ並びの逆（使わない区間の最後の目盛り 15.75 → … → 8 → 前の区間の最後の打点 7.75 → … → 0 → 先が無い＝null）")
    t.eq(r["mid"], [4, 28 / 12, 9.25, 9.0], "打点の間・目盛りの間から（打点の区間＝次・前の打点／使わない区間＝次・前の目盛り）")
    t.eq(r["empty"], 8, "使う打点が無ければ、使わない区間の目盛りだけ")


def test_nav_snap(t):
    '''置く拍: 使う打点の上ならその拍のまま（丸めない＝3 連符の q/12）・数字の目盛りの上ならその目盛り（Shift＋ホイールで動いた所）・
    それ以外（マウスの拍・再生中の位置）は一番近い使う打点か、使わない区間の数字の目盛り'''
    r = _js(t, _NAV_JS + """
      return [28/12, 2.5, 2.30, 9.1, 8.1, 7.9, 15.95, 16.2, 20.6, 30.1, 30].map(b=>O.navSnap(b,nav));""")
    t.eq(r, [28 / 12, 2.5, 28 / 12, 9.0, 8.0, 8.0, 15.75, 198 / 12, 248 / 12, 248 / 12, 30],
         "打点の上・目盛りの上・近い打点・使わない区間の目盛り・境目の近く（近い方）・最後の打点の後ろ・打点の区間でも目盛りの上はそのまま")


def test_pane_sizes(t):
    '''行の高さ（paneSizes）: 欄の高さだけの関数。232px までは小さい形・460px で大きい形・間は連続（1px 高くすると、どの行も 1px までしか変わらない）・
    歌のラインは残りの全部（合計がちょうど欄の高さ）・550px から先は 240px で止まる。おかしな値でも落ちない'''
    r = _js(t, """
      const R=['ruler','struct','reg','vocal','drums','bass','other','used','click'], sum=z=>R.reduce((a,k)=>a+z[k],2*O.PANE_GAP), pick=z=>R.map(k=>z[k]);
      let jump=0, off=[], uDown=0, p=O.paneSizes(232);
      for(let h=233;h<=550;h++){ const z=O.paneSizes(h); for(const k of R) jump=Math.max(jump,Math.abs(z[k]-p[k])); if(sum(z)!==h) off.push([h,sum(z)]); if(z.u<p.u||z.k<p.k||z.bar<p.bar) uDown++; p=z; }
      return {small:pick(O.paneSizes(232)), lower:pick(O.paneSizes(50)), big:pick(O.paneSizes(460)), k:[0,232,346,460,900].map(h=>O.paneSizes(h).k), jump, off, uDown,
        tall:[O.paneSizes(550).vocal,O.paneSizes(551).vocal,O.paneSizes(2000).vocal], frac:pick(O.paneSizes(460.9)), nan:O.paneSizes(NaN).k};""")
    t.eq(r["small"], [22, 14, 20, 34, 34, 34, 34, 18, 18], "小さい形（今までの値）")
    t.eq((r["lower"], r["big"], r["frac"]), (r["small"], [28, 20, 28, 150, 72, 48, 48, 34, 28], r["big"]), "低い欄も小さい形・大きい形・端数は切り捨て")
    t.eq((r["k"], r["nan"]), ([0, 0, 0.5, 1, 1], 0), "大きさの割合")
    t.ok(r["jump"] <= 1, f"欄が 1px 高くなる時の、行の高さの変わり方（最大 {r['jump']}px）＝分割の線を動かしても揺れない")
    t.eq((r["off"], r["uDown"], r["tall"]), ([], 0, [240, 240, 240]), "合計＝欄の高さ・高いほど大きい・歌の上限")


def test_vocal_boxes(t):
    '''歌の箱（vocalBoxes）: 同じ拍は 1 つ（ふつうの物・強い物が先）・終わりは音符の終わりか次の物（弱い物も）の始まりの早い方・終わりが始まりより前でも 1/8 拍。
    高さの範囲（pitchRange）: 長さで重みを付けた 5〜95% ±1 半音＝1 オクターブ外れた短い物に引っ張られない・狭くても 1 オクターブ・高さの分からない物だけなら決まった範囲'''
    r = _js(t, """
      const P={q:[12,12,18,24,24,36,60],e:[0,300,0,0,0,-400,0],s:[500,900,700,400,800,900,900],ln:[2000,300,250,400,3000,100,500],m:[0,1,1,0,0,0,0]};
      const v=O.vocalBoxes(P), rep=(x,n)=>Array(n).fill(x);
      const pr=(midi,len)=>O.pitchRange({midi,len});
      return {j:[...v.j],q:[...v.q],end:[...v.end].map(x=>Math.round(x*1000)/1000), none:O.vocalBoxes({q:[],e:[],s:[],ln:[],m:[]}).j.length,
        oct:pr([...rep(600,50),...rep(720,50),400,420,900],[...rep(50,100),20,20,20]), narrow:pr(rep(650,9),rep(10,9)), zero:pr([0,0],[10,10]), mix:pr([0,600,720,0],[999,10,10,999]), len0:pr([600,740],[0,0])};""")
    t.eq((r["j"], r["q"]), ([0, 2, 4, 5, 6], [12, 18, 24, 36, 60]), "同じ拍は 1 つ: 弱い物より ふつうの物・ふつうの物どうしは強い物")
    t.eq(r["end"], [1.5, 1.75, 3, 3.125, 5.5], "終わり: 次の始まりで切る・音符の終わり・次の始まり・終わりが始まりより前＝1/8 拍・最後")
    t.eq((r["none"], r["oct"], r["narrow"], r["zero"], r["mix"]), (0, [59, 73], [59, 71], [54, 74], [59, 73]), "範囲")
    t.eq(r["len0"], [59, 75], "長さ 0 でも決まる")
