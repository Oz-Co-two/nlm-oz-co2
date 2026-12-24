// 曲の解析（テンポの推定・構成の解析）の画面側（2026-10-19）。解析そのものは serve.py の /__analysis/*（Python）。
//
// 流れ（ボタン1つ「曲を解析」）: 音源を送る(upload) → テンポを推定(tempo) → 今の BPM・無音追加と違えば適用するかを聞く
// （候補B＝半拍ずらしも選べる・適用しないも選べる。自動では変えない）→ 今の目盛りで構成を解析(structure) → 解析の帯に出す。
// 1曲 15〜30秒ほどかかるので、その間も編集できる（帯に進み具合と［やめる］）。
//
// 帯はスペクトログラムの箱（#specPane）の上の段（#anaPane）。結果がある時と解析中だけ出し、その間スペクトログラムは下へ詰める
// （NLE のレーンの高さは変えない＝1600×980 でもレーンにスクロールが出ない）。帯は曲ごと＝全難易度共通。
// 上の段＝セクション（「Aメロ S3」＝名前＋番号。同じ番号＝同じ中身・同じ色。★＝サビの候補）、下の段＝細かい区切り（A/B/C…）。
// クリック＝その頭へ移動・ダブルクリック＝番号ごとに名前を付け直す（同じ番号のセクション全部）・右クリック＝メニュー。
//
// 保存（save/load。editor-app.js がプロジェクトの analysis に入れる・projSig にも入る＝名前の付け直しで未保存のランプが点く）:
//   {v:1, tempo:テンポの結果, structure:{sub,sections,segments,chorus}, names:{番号:付け直した名前}, grid:解析した時の目盛り,
//    made:true＝この結果からクリップを作った（溝の［クリップを作る］を暗くする。作っていなければキーごと無し）}
//   セクションには解析した時の「元の音源の秒」(a0/a1) も入れる（解析し直した時に、付け直した名前を同じ位置の番号へ引き継ぐため）。
// 目盛り（grid＝BPM・無音追加・テンポパート・Music の配置・音源の名前。editor-app.js の anaGrid）が解析した時と違えば
// 帯を薄くして「目盛りが変わりました。解析し直してください」と出す。
// サーバー・ファイル由来の文字列（名前・番号・エラーの種類）は textContent とキャンバスの fillText にだけ使う（innerHTML に入れない）。
//
// 打点（2026-12-13・docs/開発メモ/打点.md）: 環境設定「打点も解析する」（D.onsetAuto＝自分で選んだ値か、選んでいなければ曲をパートに分ける部品が使えるか）が
// オンなら、構成の解析が終わった所で続けて打点の仕事（onsets）を頼む（同じ帯の知らせに 曲をパートに分ける／打点を拾う／目盛りへ寄せる の進み具合）。
// どの入口（溝の［曲を解析］・メニュー・解析し直す・「曲を解析しますか？」）も同じ値で決める（「曲を解析しますか？」はチェックの値を渡す）。
// 打点モードの［打点を解析］は startOnsets（音源を送って打点の仕事だけ）。結果は D.onsetsArrived（editor-app.js → onset-pane.js）、届いたら帯の上の知らせに
// ［打点モードを開く］（打点モードにいない時だけ）。部品が無い（no-separator）は D.onsetNoSep（部品を入れる画面）。
// 部品をインストールしている間（D.onsetBusy）は打点の仕事を始めない（短い知らせだけ）。打点の段で失敗・やめても、先に終わったテンポ・構成の結果はそのまま。
// 部品を入れ終わった時（sepInstalled）は、曲があって打点のデータが無ければ「今の曲の打点の解析を始めますか？」（2026-12-13 利用者と決めた流れ）。
//
// 曲を取り込んだ時の「曲を解析しますか？」（2026-10-20）: editor-app.js が利用者の操作で新しく曲を取り込んだ時だけ songLoaded() を呼ぶ
// （プロジェクトを開いた時の自動読込・再接続・ドラッグ中の波形の先読みでは呼ばない）。ここで聞くかを決める: 環境設定 bsnm_anaAsk='0'（キーが無い＝聞く）・
// この起動で解析を使えないと分かった（no-api・unavailable）・解析中・この曲の結果がある（目盛りが今と同じ）なら聞かない。他の画面（未保存の確認など）が
// 出ていれば閉じるのを待って出す。急に出る画面なので Enter では押さない（テンポの確認と同じ）。Esc＝今はしない。
// 「打点も解析する」のチェックをその場で切り替えられる（切り替えると次からの既定にもなる・部品が無ければ「部品のインストールが要ります［部品について…］」）。
// チェックがオンなら、打点の箇条と部品の状態に合わせた時間の目安を出す（2026-12-13・下の ASK_POINTS の後の注記）。解析の後の案内も、打点のデータが
// あれば打点モードへの入り方と分割「打点」の段を足す（showGuide）。

import { LEAD_MIN_SEC, LEAD_REC_SEC } from '../mapcheck/blcriteria.js';   // BeatLeader の「最初の当たる物まで」の最低と推奨（R1.D.1 の判定と同じ値）
import { padLead, parseLeadSec, LEAD_OWN_MAX } from './lead-in.js';

export const ANA_SUB = 4;          // at（拍→元の音源の秒）の細かさ（1拍を4つ）
const POLL_MS = 500;               // 進み具合を聞く間隔
const ASK_KEY = 'bsnm_anaAsk';     // 曲を取り込んだ時に解析するか聞く（'0'＝聞かない。キーが無い＝聞く）
const LEAD_SEL_KEY = 'bsnm_leadSel', LEAD_OWN_KEY = 'bsnm_leadOwn';   // 「② さらに無音を足す」で選んだ長さ（min・rec・own。キーが無い＝rec）と、自分で決めた秒数（無い＝3）
const LEAD_OWN_DEF = 3;
const ASK_POLL_MS = 400, ASK_WAIT_MAX = 10 * 60 * 1000;   // 他の画面が閉じるのを待つ間隔・最長（それを過ぎたら聞かない）
// 「曲を解析しますか？」の本文の箇条（解析すると何ができるか）
const ASK_POINTS = [
  ['p1', 'BPM と無音追加（曲の頭のずれ）を推定して提案します（今の設定と違う時だけ確認が出ます。自動では変えません）'],
  ['p2', '曲の構成（イントロ・Aメロ・サビ…と細かい区切り）を NLE の帯で表示します（クリックでその位置へ・名前の付け直し・マーカーへ書き出し）'],
  ['p3', '構成から空のクリップをまとめて作れます（同じくり返しは自動でリンク＝1回目のサビを打てば2回目以降にも入ります）'],
  ['p4', '1曲 15〜30秒ほど。解析中も編集できます。解析は PC の中で行い、曲をネットへ送りません'],
];
// 「打点も解析する」（bsnm_onsetAna・D.onsetAuto）のチェックがオンの時は、p4（15〜30秒）の代わりに 打点の箇条・（部品が無ければ）インストールが要る旨・時間の目安・
// 解析中も編集できる旨を出す（2026-12-13・利用者の決定）。時間の目安は曲をパートに分ける部品の状態（D.onsetPack＝入っているか・GPU で動くか）で選ぶ。
// 状態は出す前に 1 回読む（チェックの行の「部品のインストールが要ります」にも使う）が、PACK_WAIT_MS で待つのをやめる（読めない・遅い時は GPU・CPU 両方の目安＝
// 止まらない）。数字は実測（docs/開発メモ/打点.md「『曲を解析しますか？』の時間の目安と、解析の後の案内の打点の段」）
const PACK_WAIT_MS = 2000;
const DONE_MS = 90 * 1000;         // 打点が届いた時の帯の上の知らせ（［打点モードを開く］）を出しておく長さ（打点モードに入る・×・次の解析で消える）
const lsGet = k => { try { return localStorage.getItem(k); } catch (_) { return null; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} };
const GUT = 128;                   // 左の溝（NLE・Music と同じ TLGUT）
const SEC_Y = [3, 21];             // セクションの段（キャンバスの y の範囲）
const SEG_Y = [24, 37];            // 細かい区切りの段
const MAX_ITEMS = 4000;            // ファイル由来の配列の上限
const NAME_MAX = 40;
// 番号（セクション）の色＝報告ページ（tools/analyze_structure.py）と同じ落ち着いた色／細かい区切りのグループの色
const SPAL = ['#5b6c8f', '#8f6b5b', '#5b8f78', '#8a5b8f', '#8f875b', '#5b858f', '#8f5b6e', '#6e8f5b', '#6b5b8f', '#8f7a5b'];
const PAL = ['#e4572e', '#4c9be8', '#f2b134', '#3fb37f', '#a66fd6', '#ef7fb1', '#58c4c4', '#9b8b6e', '#7d8cf0', '#c4c94a', '#d9883b', '#5fa35a'];
// 解析が付ける仮の名前（Python の name_sections は日本語で返す）→ 訳のキー（英語の画面では訳して出す）
const AUTO_NAMES = { 'イントロ': 'intro', 'Aメロ': 'verseA', 'Bメロ': 'verseB', 'サビ': 'chorus', '間奏': 'interlude', 'Cメロ': 'bridge', 'アウトロ': 'outro' };
const ERR_JA = {
  'no-api': 'この版では解析を使えません',
  'no-audio': '先に曲を読み込んでください',
  'no-file': '音源のファイルが見つかりません（曲を読み込み直してください）',
  'too-large': '音源のファイルが大きすぎて解析できません',
  'bad-audio': '音源を読み込めませんでした（壊れているか、対応していない形式です）',
  'unknown-job': '解析の作業が見つかりません（アプリを起動し直した等）。もう一度［曲を解析］を押してください',
  'busy': '別の解析が実行中です。終わってからもう一度押してください',
  'network': '解析のサーバーに接続できませんでした',
  'too-short': "曲が短すぎて解析できません",
  'ffmpeg-not-found': "この形式の音源の解析には ffmpeg が要ります。\"winget install Gyan.FFmpeg\" でインストールし、NLMを起動し直してから、もう一度［曲を解析］を押してください",
  'unknown-audio': "解析用に預けた音源が見つかりません（片付けられた等）。もう一度［曲を解析］を押してください",
  'unavailable': "この版では解析を使えません（解析の部品を読み込めませんでした）",
  'failed': '曲の解析に失敗しました',
  // 打点（2026-12-13・docs/開発メモ/打点.md）
  'no-separator': '曲をパートに分ける部品が入っていません',
  'separate-failed': '曲をパートに分けられませんでした（分ける部品が失敗しました）',
  'bad-onsets': '打点のデータの形が違います',
  'bad-grid': '目盛り（BPM・無音追加・テンポパート・Music の配置）の値が解析できない形です',
};
const ONSET_STEPS = ['wait', 'separate', 'detect', 'snap'];   // 打点の仕事の段（サーバーの status の step・wait＝ほかのアプリが分ける部品を使い終わるのを待つ）

const num = x => typeof x === 'number' && isFinite(x);
const str = (x, n) => (typeof x === 'string' ? x.slice(0, n) : '');
const fmtN = (x, d = 3) => String(+(+x).toFixed(d));
const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const anaErr = code => ({ anaCode: code });
const CANCELLED = { cancelled: true };

// ---- 受け取った結果・ファイルの中身を、知っている項目だけ・正しい形だけにする（知らない項目が増えても壊れない） ----
function cleanTempo(r) {
  if (!r || typeof r !== 'object' || !num(r.bpm) || r.bpm <= 0) return null;
  const o = { bpm: r.bpm, lead_ms: num(r.lead_ms) ? r.lead_ms : 0 };
  for (const k of ['raw_bpm', 'alt_lead_ms', 'offbeat_ratio', 'drift_pct', 'block_mad_ms', 'n_beats', 'family', 'slope', 'resid_mad_ms']) if (num(r[k])) o[k] = r[k];
  o.low_offbeat = !!r.low_offbeat;
  o.slope_sig = !!r.slope_sig;
  o.steps = (Array.isArray(r.steps) ? r.steps : []).filter(s => s && num(s.sec) && num(s.ms)).slice(0, 50).map(s => ({ sec: s.sec, ms: s.ms }));
  o.drift = (Array.isArray(r.drift) ? r.drift : []).filter(d => Array.isArray(d) && num(d[0]) && num(d[1])).slice(0, 400).map(d => [d[0], d[1]]);
  o.alt = (r.alt && num(r.alt.bpm) && num(r.alt.ratio)) ? { bpm: r.alt.bpm, ratio: r.alt.ratio } : null;
  if (r.error) o.error = true;   // 打点が少なすぎる等（Python の文は日本語なので出さない。種類だけ持つ）
  return o;
}
function cleanStructure(r) {
  if (!r || typeof r !== 'object') return null;
  const sections = (Array.isArray(r.sections) ? r.sections : []).filter(s => s && num(s.start) && num(s.end) && s.end > s.start).slice(0, MAX_ITEMS)
    .map(s => {
      const o = { start: s.start, end: s.end, label: str(s.label, 12) || '?', count: num(s.count) ? s.count : 1, chorus: !!s.chorus, name: str(s.name, NAME_MAX) };
      if (num(s.a0)) o.a0 = s.a0;
      if (num(s.a1)) o.a1 = s.a1;
      return o;
    }).sort((a, b) => a.start - b.start);
  const segments = (Array.isArray(r.segments) ? r.segments : []).filter(s => s && num(s.start) && num(s.end) && s.end > s.start).slice(0, MAX_ITEMS)
    .map(s => ({ start: s.start, end: s.end, group: str(s.group, 8) || '?', count: num(s.count) ? s.count : 1,
      best: num(s.best) ? s.best : null, sim: num(s.sim) ? s.sim : null })).sort((a, b) => a.start - b.start);
  if (!sections.length && !segments.length) return null;
  const chorus = (Array.isArray(r.chorus) ? r.chorus : []).filter(x => typeof x === 'string').slice(0, 64).map(x => x.slice(0, 8));
  return { sub: num(r.sub) ? r.sub : ANA_SUB, sections, segments, chorus };
}
function cleanGrid(g) {
  if (!g || typeof g !== 'object' || !num(g.bpm) || !num(g.leadMs)) return null;
  const pairs = (a, n) => (Array.isArray(a) ? a : []).filter(p => Array.isArray(p) && p.length === n && p.every(num)).slice(0, MAX_ITEMS).map(p => p.slice());
  return { bpm: g.bpm, leadMs: g.leadMs, tp: pairs(g.tp, 2), mb: num(g.mb) ? g.mb : 0, ms: Array.isArray(g.ms) ? pairs(g.ms, 3) : null, song: str(g.song, 300) };
}
function cleanNames(n, st) {
  const out = {};
  if (!n || typeof n !== 'object' || !st) return out;
  const labels = new Set(st.sections.map(s => s.label));
  for (const k of Object.keys(n)) if (labels.has(k) && typeof n[k] === 'string' && n[k].trim()) out[k] = n[k].slice(0, NAME_MAX);
  return out;
}
/** 拍 b → 元の音源の秒（at の中で一番近い音のある所。無ければ null） */
function atSec(at, sub, b, dir) {
  if (!Array.isArray(at) || !at.length) return null;
  let k = Math.max(0, Math.min(at.length - 1, Math.round(b * sub)));
  for (let i = k; i >= 0 && i < at.length; i += dir) if (num(at[i])) return at[i];
  for (let i = k; i >= 0 && i < at.length; i -= dir) if (num(at[i])) return at[i];
  return null;
}

/** 解析した時の目盛り a と今の目盛り b が、帯の拍に関しては同じか。曲の終わりを縮めただけ（右端を縮めた・後ろの区間を消した＝「曲の終わりを詰める」・2026-12-21）なら、
 *  残っている所の拍と音の対応は変わらない＝同じとみなす（伸ばした時は、解析していない所が増えるので違う） */
export function sameGrid(a, b) {
  const key = g => JSON.stringify({ ...g, mb: 0, ms: null });
  if (key(a) !== key(b)) return false;
  const segs = g => (Array.isArray(g.ms) ? g.ms.slice().sort((p, q) => p[0] - q[0]) : [[g.mb || 0, 0, Infinity]]), A = segs(a), B = segs(b), n = B.length - 1;
  return n >= 0 && B.length <= A.length && B.every((s, i) => s[0] === A[i][0] && s[1] === A[i][1] && (i < n ? s[2] === A[i][2] : s[2] <= A[i][2] + 1e-6));
}

export function installSongAnalysis(D) {
  const { t, tf } = D;
  const spec = document.getElementById('specPane'), pane = document.getElementById('anaPane'), cv = document.getElementById('anacv');
  const startBtn = document.getElementById('anaStartBtn'), menuBtn = document.getElementById('anaMenuBtn'), msgEl = document.getElementById('anaMsg');
  const askChk = document.getElementById('anaAskOn');   // 環境設定（アプリケーション設定）の「曲を読み込んだ時に、解析するか聞く」
  if (!spec || !pane || !cv) return null;
  const g = cv.getContext('2d');
  let W = 0, H = 0;
  // data=保存する結果（null=無し） / run=解析中の状態 / win=最後に描いた表示窓 / hover=マウスの下 / dlg=テンポの確認画面
  // ask=「曲を解析しますか？」の画面 / askWait=他の画面が閉じるのを待ち始めた時刻（0=待っていない）/ askSeq=待ちの番号（部品の状態を読んでいる間に
  // 新規・開く・別の曲を取り込んだら、読み終わっても出さない）/ apiOff=この起動で解析を使えないと分かった /
  // done=打点が届いた知らせ（帯の上に［打点モードを開く］・{at}・null=出さない）
  const S = { data: null, run: null, win: { b0: 0, span: 32 }, hover: null, shown: null, startShown: null, msgKey: '', dlg: null, staleNow: false, tip: '',
    ask: null, askWait: 0, askT: null, askSeq: 0, apiOff: false, done: null };

  function resize() {
    const r = cv.getBoundingClientRect(), dpr = devicePixelRatio || 1;
    W = r.width; H = r.height;
    cv.width = Math.max(1, Math.round(W * dpr)); cv.height = Math.max(1, Math.round(H * dpr));
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  try { new ResizeObserver(() => resize()).observe(pane); } catch (_) {}   // キャンバスの画素数だけを変える（見ている要素の大きさは変えない）

  const structure = () => (S.data && S.data.structure) || null;
  // ---- 名前・色 ----
  function autoName(s) { const k = AUTO_NAMES[s.name]; return k ? t('ana.nm.' + k, s.name) : (s.name || ''); }
  function dispName(s) { const u = S.data && S.data.names && S.data.names[s.label]; return (typeof u === 'string') ? u : autoName(s); }
  function secTexts(s) { const n = dispName(s); return [(n ? n + ' ' : '') + s.label + (s.chorus ? '★' : ''), n || s.label, s.label]; }
  function colorOf(list, key, pal) { const i = list.indexOf(key); return pal[(i < 0 ? 0 : i) % pal.length]; }
  const secOrder = () => { const st = structure(); return st ? [...new Set(st.sections.map(s => s.label))] : []; };
  const segOrder = () => { const st = structure(); return st ? [...new Set(st.segments.map(s => s.group))] : []; };

  // ---- 目盛り（解析した時と今） ----
  function isStale() { const d = S.data; if (!d || !d.grid || !d.structure) return false; return !sameGrid(d.grid, D.grid()); }

  // ---- 通信（すべて POST・X-NLM-Request。合言葉は settings-mirror.js が自動で付ける） ----
  async function post(act, body, raw) {
    let r;
    try {
      r = await fetch('__analysis/' + act, { method: 'POST',
        headers: raw ? { 'X-NLM-Request': '1', 'Content-Type': 'application/octet-stream' } : { 'X-NLM-Request': '1', 'Content-Type': 'application/json' },
        body: raw ? body : JSON.stringify(body || {}) });
    } catch (_) { throw anaErr('network'); }
    let j = null;
    try { j = await r.json(); } catch (_) {}
    const code = j && typeof j.error === 'string' && /^[\w-]{1,40}$/.test(j.error) ? j.error : '';
    if (r.status === 404 && (!code || code === 'unknown' || !j || j.error === 'unknown endpoint')) throw anaErr('no-api');   // この版のサーバーに解析の API が無い
    if (!j || !j.ok) throw anaErr(code || (r.ok ? 'failed' : 'http-' + r.status));
    return j;
  }
  function errText(e) {
    const code = (e && e.anaCode) || 'failed';
    if (ERR_JA[code]) return t('ana.err.' + code, ERR_JA[code]);
    return tf('ana.err.other', '曲の解析に失敗しました（{code}）', { code });
  }
  async function startJob(run, act, body) {
    const j = await post(act, body);
    const job = String(j.job || '');
    if (!job) throw anaErr('failed');
    run.job = job;
    if (run.cancelled) { post('cancel', { job }).catch(() => {}); throw CANCELLED; }   // 頼んでいる間にやめた
    return job;
  }
  async function poll(run, job) {
    for (;;) {
      await sleep(POLL_MS);
      if (run.cancelled) throw CANCELLED;
      const s = await post('status', { job });
      if (run.cancelled) throw CANCELLED;
      if (num(s.progress)) run.progress = Math.max(0, Math.min(1, s.progress));
      if (typeof s.step === 'string' && ONSET_STEPS.includes(s.step)) run.step = s.step;   // 打点の仕事の今の段
      if (s.state === 'done') { run.job = null; return s.result; }
      if (s.state === 'error') { run.job = null; throw anaErr(typeof s.error === 'string' && /^[\w-]{1,40}$/.test(s.error) ? s.error : 'failed'); }
    }
  }

  // ---- 曲を解析（ボタン1つ）。only＝打点だけ（打点モードの［打点を解析］） ----
  async function uploadSong(run) {
    const f = await D.songFile();
    if (run.cancelled) return null;
    if (!f) throw anaErr('no-file');
    const buf = await f.arrayBuffer();
    if (run.cancelled) return null;
    let ext = (String(f.name || '').match(/\.([A-Za-z0-9]{1,8})$/) || [, 'bin'])[1].toLowerCase();
    if (ext === 'egg') ext = 'ogg';   // song.egg は中身が OGG
    const up = await post('upload?ext=' + encodeURIComponent(ext), buf, true);
    if (run.cancelled) return null;
    const audioId = String(up.audioId || '');
    if (!/^[0-9a-zA-Z]{8,128}$/.test(audioId)) throw anaErr('failed');
    return audioId;
  }
  /** only＝打点だけ。withOnsets＝構成の後に打点も解析するか（「曲を解析しますか？」のチェックの値。省けば構成が終わった時の D.onsetAuto＝環境設定の値か既定） */
  async function start(only, withOnsets) {
    if (S.run) { D.stat(t('ana.busy', '曲を解析しています（やめる時は帯の［やめる］）')); return; }
    if (!D.hasAudio()) { D.showErr(errText(anaErr('no-audio'))); return; }
    S.done = null;
    const run = S.run = { stage: 'upload', progress: 0, job: null, cancelled: false, step: '', only: !!only,
      withOnsets: typeof withOnsets === 'boolean' ? withOnsets : null };
    try {
      const audioId = await uploadSong(run);
      if (!audioId) return;
      if (only) { await runOnsets(run, audioId, false); return; }
      // テンポ
      run.stage = 'tempo'; run.progress = 0;
      const tempo = cleanTempo(await poll(run, await startJob(run, 'tempo', { audioId })));
      run.stage = 'decide'; run.progress = 0;
      await decideTempo(run, tempo);
      if (run.cancelled) return;
      // 構成（今の目盛りで。at＝NLM の拍 0, 0.25, 0.5 … ごとの元の音源の秒）
      run.stage = 'structure'; run.progress = 0;
      const grid = D.grid(), at = D.atGrid(ANA_SUB);
      const res = await poll(run, await startJob(run, 'structure', { audioId, grid: { bpm: grid.bpm, leadMs: grid.leadMs, sub: ANA_SUB, at } }));
      const st = cleanStructure(res);
      if (!st) throw anaErr('failed');
      for (const s of st.sections) {   // 解析した時の元の音源の秒（名前の引き継ぎ用）
        const a0 = atSec(at, ANA_SUB, s.start, 1), a1 = atSec(at, ANA_SUB, s.end, -1);
        if (a0 != null) s.a0 = a0; if (a1 != null) s.a1 = a1;
      }
      D.snapshot();   // 帯が出る（置き換わる）のも Ctrl+Z で戻せる
      const prev = S.data;
      S.data = { v: 1, tempo, structure: st, names: carryNames(prev, st), grid: cleanGrid(grid) };
      D.dirty();
      D.showOk(tf('ana.done', '曲の構成を解析しました（セクション {s}・細かい区切り {g}）', { s: st.sections.length, g: st.segments.length }));
      if (withOnsetsOf(run)) {   // 打点も解析する＝続けて打点（失敗・やめても構成の結果はそのまま）
        await runOnsets(run, audioId, true);
        if (run.cancelled) return;
      }
      setTimeout(guideAfterAnalysis, 0);   // 次にやることの案内（下の finally で解析中を外した後に判断する）
    } catch (e) {
      if (e && (e.anaCode === 'no-api' || e.anaCode === 'unavailable')) S.apiOff = true;   // この起動では曲を取り込んでも解析するか聞かない
      if (!run.cancelled && e !== CANCELLED) { console.warn('曲の解析:', e); D.showErr(errText(e)); }
    } finally {
      if (S.run === run) S.run = null;
      if (S.dlg && S.dlg.run === run) S.dlg.close('none');
    }
  }
  /** 打点の仕事（分ける→拾う→寄せる）。エラーはここで知らせる（auto＝構成の続き・部品が無い時の案内を 1 回にする） */
  async function runOnsets(run, audioId, auto) {
    run.stage = 'onsets'; run.step = ''; run.progress = 0;
    // 曲をパートに分ける部品をインストールしている間は始めない（短い知らせだけ・構成の結果はそのまま。js/onsets/sep-install-dialog.js）
    if (D.onsetBusy && await D.onsetBusy()) {
      if (!run.cancelled) D.showErr(t('sep.busyOnsets', '曲をパートに分ける部品をインストールしている間は、打点を解析できません（終わってから、もう一度）'));
      return;
    }
    if (run.cancelled) return;
    const grid = D.grid();
    try {
      const res = await poll(run, await startJob(run, 'onsets', { audioId, grid }));
      if (run.cancelled) return;
      run.step = 'snap';
      const ok = D.onsetsArrived ? D.onsetsArrived(res, grid) : false;
      // 届いた: 打点モードにいなければ、帯の上の知らせに［打点モードを開く］（2026-12-13 利用者と決めた流れ・syncMsg の done）
      if (ok && !(D.onsetModeOn && D.onsetModeOn())) S.done = { at: Date.now() };
    } catch (e) {
      if (run.cancelled || e === CANCELLED) return;
      const code = (e && e.anaCode) || 'failed';
      if (code === 'no-separator') { if (D.onsetNoSep) D.onsetNoSep(auto); return; }
      console.warn('打点の解析:', e);
      D.showErr(ERR_JA[code] && code !== 'failed' ? errText(e) : tf('ana.err.onsets', '打点の解析に失敗しました（{code}）', { code }));
    }
  }
  /** この解析で構成の後に打点も解析するか（チェックの値を渡された時はそれ・無ければ今の「打点も解析する」） */
  const withOnsetsOf = run => (run.withOnsets != null ? run.withOnsets : !!(D.onsetAuto && D.onsetAuto()));
  /** 打点が届いた知らせを出すか（DONE_MS を過ぎた・打点モードに入った・打点のデータが無くなった＝消す） */
  function doneOn() {
    const d = S.done; if (!d) return false;
    if (Date.now() - d.at > DONE_MS || !(D.onsetHas && D.onsetHas()) || (D.onsetModeOn && D.onsetModeOn())) { S.done = null; return false; }
    return true;
  }
  function cancel(quiet) {
    const run = S.run; if (!run) return;
    run.cancelled = true; S.run = null;
    if (run.job) post('cancel', { job: run.job }).catch(() => {});
    if (S.dlg && S.dlg.run === run) S.dlg.close('none');
    if (!quiet) D.stat(t('ana.cancelled', '曲の解析をやめました'));
  }
  // 解析し直した時は帯だけ置き換え、付け直した名前は同じ位置（元の音源の秒。無ければ拍）の番号へできる範囲で引き継ぐ
  function carryNames(prev, st) {
    const out = {};
    const old = prev && prev.structure, names = prev && prev.names;
    if (!old || !names || !Object.keys(names).length) return out;
    const useSec = old.sections.every(s => num(s.a0) && num(s.a1)) && st.sections.every(s => num(s.a0) && num(s.a1));
    const span = s => useSec ? [s.a0, s.a1] : [s.start, s.end];
    const tot = (list, lab) => list.filter(s => s.label === lab).reduce((m, s) => { const [a, b] = span(s); return m + Math.max(0, b - a); }, 0);
    const pairs = [];
    for (const lab of Object.keys(names)) {
      const ov = {};
      for (const o of old.sections) if (o.label === lab) for (const n of st.sections) {
        const [a0, a1] = span(o), [b0, b1] = span(n), v = Math.min(a1, b1) - Math.max(a0, b0);
        if (v > 0) ov[n.label] = (ov[n.label] || 0) + v;
      }
      for (const nl in ov) pairs.push({ lab, nl, v: ov[nl], need: 0.5 * Math.min(tot(old.sections, lab), tot(st.sections, nl)) });
    }
    pairs.sort((a, b) => b.v - a.v);
    const usedOld = new Set();
    for (const p of pairs) if (p.v >= p.need && !usedOld.has(p.lab) && !(p.nl in out)) { out[p.nl] = names[p.lab]; usedOld.add(p.lab); }
    return out;
  }

  // ---- テンポの結果: 今の値と比べる・確認の画面 ----
  function compare(tp) {
    const cur = D.grid();
    const sameBpm = Math.abs(tp.bpm - cur.bpm) < 0.005, chart = D.hasChart(), beat = 60000 / (Math.round(tp.bpm * 100) / 100);   // 1拍の ms（BPM は 0.01 に丸めて入る）
    // 無音追加は、拍の長さの整数倍だけ違っても拍の位置は同じ＝「今と同じ」と数える（音が始まるまでの無音を確保した後に解析し直しても聞き直さない）。
    // 譜面がある時は、同じ拍の位置の値のうち今の値に一番近い物を提案する（1 拍未満の値を適用すると、譜面と曲が拍の整数倍ずれるため）
    const cand = ms => { const k = Math.max(0, Math.round((cur.leadMs - ms) / beat)); return { k, base: chart ? ms + k * beat : ms, same: sameBpm && Math.abs(cur.leadMs - Math.round(ms + k * beat)) <= 1 }; };
    const A = cand(tp.lead_ms), B = num(tp.alt_lead_ms) ? cand(tp.alt_lead_ms) : null;
    const a = Math.round(A.base), b = B ? Math.round(B.base) : null;
    const isA = sameBpm && Math.abs(cur.leadMs - a) <= 1, isB = sameBpm && b != null && Math.abs(cur.leadMs - b) <= 1;
    // 同じ拍の流れ: BPM が同じ・2倍・半分で、無音追加の差が短い方の拍の長さの整数倍
    const ratio = cur.bpm / tp.bpm, oct = [1, 2, 0.5].some(k => Math.abs(ratio - k) < 0.005 * k);
    const per = 60000 / Math.max(cur.bpm, tp.bpm), d = ((cur.leadMs - tp.lead_ms) % per + per) % per;
    const flow = oct && Math.min(d, per - d) <= 2;
    return { cur, a, b, isA, isB, flow, A, B, sameBpm, chart, beat };
  }
  async function decideTempo(run, tp) {
    if (!tp || tp.error) { D.stat(t('ana.tempoFew', '強い打点が少なすぎるため、テンポを推定できませんでした。今の BPM・無音追加のまま構成を解析します')); return; }
    const c = compare(tp);
    if (c.A.same || (c.B && c.B.same)) {
      D.stat((c.A.same ? c.A : c.B).k ? t('ana.tempoSameBeats', 'テンポの推定: 今の BPM・無音追加で拍が合っています（無音追加は、推定より拍の整数倍だけ長い値です）')
        : t('ana.tempoSame', 'テンポの推定: 今の BPM・無音追加と同じです'));
      return;
    }
    const ch = await showTempo(tp, 'ask', run);
    if (run.cancelled) return;
    if (ch.v !== 'none') applyTempo(tp, ch.lead);
  }
  function applyTempo(tp, lead) {
    D.applyTempo(tp.bpm, lead);
    const cur = D.grid();
    D.showOk(tf('ana.applied', 'BPM {bpm}・無音追加 {lead} ms にしました（Ctrl+Z で戻せます）', { bpm: fmtN(cur.bpm, 3), lead: cur.leadMs }));
  }
  /** 無音追加の内わけ（テンポの確認の画面の表・2026-12-17）: ① 拍に合わせる分（必ず入る）＋ ② さらに足す無音（選んだ時だけ）＝合計。
   *  ②のチェックは毎回オフから始める（選んだ長さだけ覚える）。hasB＝候補Bの列も出す・near＝①を今の値に近い拍の位置にした時の説明（無ければ ''）・onChange は選びを変えるたびに呼ぶ。
   *  → {el, need()＝②で確保する秒（オフ＝0・欄の値がおかしい＝null）, sync(plan, bad, chart)} */
  function leadBox(hasB, near, onChange) {
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const cols = hasB ? ['a', 'b'] : ['a'], box = el('div', 'atLead'), tb = el('table'), cells = {};
    const row = (key, head) => { const tr = el('tr', 'at' + key), th = el('th'); th.scope = 'row'; th.append(...head); tr.appendChild(th); cells[key] = {};
      for (const k of cols) { const td = cells[key][k] = el('td'); td.dataset.c = k; tr.appendChild(td); } tb.appendChild(tr); return tr; };
    const wide = (cls, ...kids) => { const tr = el('tr', cls), td = el('td'); td.colSpan = cols.length + 1; td.append(...kids); tr.appendChild(td); tb.appendChild(tr); return tr; };
    const hd = el('tr', 'atHd'), ht = el('th', '', t('ana.t.bdTitle', '無音追加の内わけ')); ht.scope = 'col'; hd.appendChild(ht);
    for (const k of cols) { const th = el('th', '', k === 'a' ? t('ana.t.colA', '提案') : t('ana.t.colB', '候補B')); th.scope = 'col'; hd.appendChild(th); }
    tb.appendChild(hd);
    // ① 拍に合わせる（自動）
    row('S1', [el('span', 'atNo', '①'), el('span', '', t('ana.t.s1', '拍に合わせる')), el('span', 'atTag', t('ana.t.s1Auto', '自動'))]);
    if (near) wide('atNear', el('div', '', near));
    // ② さらに無音を足す（選んだ時だけ）
    const lab = el('label', 'atLeadChk'), chk = el('input'); chk.type = 'checkbox'; chk.id = 'anaLeadOn';
    lab.append(el('span', 'atNo', '②'), chk, el('span', '', t('ana.t.s2', 'さらに無音を足す')));
    row('S2', [lab]);
    const opts = el('div', 'atLeadOpts'), list = el('div', 'atLeadList'), sel0 = lsGet(LEAD_SEL_KEY), radios = {};
    const own = el('input', 'atLeadSec'); own.type = 'text'; own.inputMode = 'decimal'; own.maxLength = 6; own.id = 'anaLeadOwn';
    own.setAttribute('aria-label', t('ana.t.leadOwn', '自分で決める'));
    own.value = String(parseLeadSec(lsGet(LEAD_OWN_KEY)) || LEAD_OWN_DEF);
    for (const [v, text] of [['min', tf('ana.t.leadMin', '{s} 秒以上（BeatLeader の最低）', { s: LEAD_MIN_SEC })], ['rec', tf('ana.t.leadRec', '{s} 秒以上（BeatLeader の推奨）', { s: LEAD_REC_SEC })],
      ['own', t('ana.t.leadOwn', '自分で決める')]]) {
      const l = el('label', 'atLeadOpt'), r = radios[v] = el('input'), ln = el('div', 'atLeadLn'); r.type = 'radio'; r.name = 'anaLeadSel'; r.value = v;
      l.append(r, el('span', '', text)); ln.appendChild(l);
      if (v === 'own') ln.append(own, el('span', '', t('ana.t.leadSec', '秒以上')));
      list.appendChild(ln);
      r.addEventListener('change', () => { lsSet(LEAD_SEL_KEY, v); onChange(); });
    }
    radios[radios[sel0] ? sel0 : 'rec'].checked = true;
    const note = el('div', 'atLeadNote'), warn = el('div', 'atWarn');
    opts.append(el('div', 'atLeadCap', t('ana.t.leadCap', '音が始まるまで')), list);
    wide('atOpts', opts, note, warn);
    // 合計
    row('Sum', [el('span', '', t('ana.t.sum', '合計の無音追加'))]);
    row('Snd', [el('span', '', t('ana.t.snd', '最初の音が鳴るまで'))]);
    box.appendChild(tb);
    const sel = () => Object.keys(radios).find(k => radios[k].checked);
    own.addEventListener('focus', () => { if (sel() !== 'own') { radios.own.checked = true; lsSet(LEAD_SEL_KEY, 'own'); onChange(); } });
    own.addEventListener('input', () => { const v = parseLeadSec(own.value); if (v != null) lsSet(LEAD_OWN_KEY, String(v)); onChange(); });
    chk.addEventListener('change', onChange);
    return { el: box, need: () => !chk.checked ? 0 : sel() === 'min' ? LEAD_MIN_SEC : sel() === 'rec' ? LEAD_REC_SEC : parseLeadSec(own.value),
      /** plan={a,b}（それぞれ {base:①の ms, n:足す拍数, ms:合計, sec:最初の音までの秒}）。bad＝秒数の欄がおかしい・chart＝譜面がある */
      sync(plan, bad, chart) {
        const on = chk.checked, ms = x => tf('ana.t.ms', '{n} ms', { n: x });
        box.classList.toggle('on', on);
        for (const k in radios) radios[k].disabled = !on;
        own.disabled = !on; own.classList.toggle('bad', bad);
        for (const k of cols) { const q = plan[k];
          cells.S1[k].textContent = ms(q.base);
          cells.S2[k].textContent = bad ? '—' : '+' + ms(q.ms - q.base);   // 合計から引く＝①＋②がいつも合計とぴったり合う
          cells.Sum[k].textContent = bad ? '—' : ms(q.ms);
          cells.Snd[k].textContent = bad || q.sec == null ? '—' : tf('ana.t.about', '約 {sec} 秒', { sec: q.sec.toFixed(2) }); }
        const any = cols.some(k => plan[k].n > 0);
        const beats = cols.map(k => tf('ana.t.beats', '{name} {n} 拍分', { name: !hasB ? '' : k === 'a' ? t('ana.t.colA', '提案') : t('ana.t.colB', '候補B'), n: plan[k].n }).trim()).join(t('ana.t.beatsSep', '・'));
        note.textContent = !on || bad ? t('ana.t.whole', '拍がずれないよう、1 拍単位で足します')
          : any ? tf('ana.t.wholeN', '拍がずれないよう、1 拍単位で足します（{list}）', { list: beats }) : t('ana.t.leadEnough', 'もう足りているので、足しません');
        warn.textContent = bad ? tf('ana.t.leadBad', '0 より大きく {max} 以下の秒数を入れてください', { max: LEAD_OWN_MAX })
          : on && chart && any ? '⚠ ' + t('ana.t.leadChart', '譜面がもうあります。②を足すと、足した拍の分だけ、置いてあるノーツ・ライトと曲がずれます') : '';   // ノーツは拍の位置のまま動かない
        warn.style.display = warn.textContent ? '' : 'none';
      } };
  }
  // テンポの結果の画面。mode='ask'＝解析の途中（適用しない＝今のまま構成へ）/ 'view'＝メニューから見返す。→ {v:'a'|'b'|'none', lead:適用する無音追加 ms}
  function showTempo(tp, mode, run) {
    if (S.dlg) S.dlg.close('none');
    return new Promise(res => {
      const c = compare(tp);
      const bg = document.createElement('div'); bg.id = 'dirtyDlgBg';
      const dlg = document.createElement('div'); dlg.id = 'dirtyDlg'; dlg.className = 'anaTempo'; bg.appendChild(dlg);
      let propEl = null, pickEl = null, flowEl = null, lead = null, plan = null;   // ②の選びで変わる行・ボタン（refresh が書き直す）
      const line = (txt, cls) => { const e = document.createElement('div'); e.className = 'atLine' + (cls ? ' ' + cls : ''); e.textContent = txt; dlg.appendChild(e); return e; };
      line(t('ana.t.title', 'テンポの推定'), 'atHead');
      if (tp.error) line('⚠ ' + tf('ana.t.few', '強い打点が少なすぎるため、テンポを推定できませんでした（BPM {bpm} は目安です）', { bpm: fmtN(tp.bpm) }), 'atWarn');
      else {
        propEl = line('', 'atProp');
        line(tf('ana.t.cur', '今の設定: BPM {bpm} ／ 無音追加 {lead} ms', { bpm: fmtN(c.cur.bpm), lead: c.cur.leadMs }));
        // 最初の音の位置が分からない時（音源が無い・全部無音）は、内わけの表ごと出さない
        const near = c.chart && c.A.k ? tf('ana.t.near', '推定は {raw} ms。置いてあるノーツ・ライトと曲がずれないよう、今の無音追加に一番近い、同じ拍の位置にしています', { raw: Math.round(tp.lead_ms) }) : '';
        if (D.firstSound(tp.bpm, c.a) != null) { lead = leadBox(c.b != null, near, () => refresh()); dlg.appendChild(lead.el); } else if (near) line(near, 'atNote');
        // 注意（⚠）→ 適用の説明 → 細かい情報 の順
        for (const s of tp.steps)
          line('⚠ ' + tf('ana.t.step', '{time} あたりから、打点が目盛りより {ms} ms ずれます（それまでとそれ以降はそれぞれ平ら）。拍の長さの違う所があるか、曲がそこで少しずれています。耳で確かめ、必要ならテンポパートで直してください',
            { time: mmss(s.sec), ms: (s.ms > 0 ? '+' : '') + Math.round(s.ms) }), 'atWarn');
        if (num(tp.drift_pct) && tp.drift_pct > 1.5) {
          line('⚠ ' + tf('ana.t.drift', '区間ごとのテンポの幅が {pct}% あります（ライブ録音・テンポの変わる曲の疑い）。1つの BPM では途中から合わなくなります:', { pct: tp.drift_pct.toFixed(1) }), 'atWarn');
          if (tp.drift.length) line(tp.drift.map(([s, b]) => `${mmss(s)} ${b.toFixed(1)}`).join('  '), 'atDrift');
        }
        const offR = num(tp.offbeat_ratio) && tp.offbeat_ratio >= 0.2;
        if (offR || tp.low_offbeat) {
          let s = '';
          if (offR) s += tf('ana.t.offRatio', '6秒区間の {pct}% で、強い打点が半拍ずれた位置にあります（裏拍の疑い）。', { pct: Math.round(tp.offbeat_ratio * 100) });
          if (tp.low_offbeat) s += t('ana.t.offLow', '低い音（キック・ベース）は、半拍ずれた位置の方に強く出ています（裏拍の疑い）。');
          line('⚠ ' + s, 'atWarn');
          if (c.b != null) pickEl = line('', 'atNote');
        }
        if (c.flow && !c.isA && !c.isB) flowEl = line(t('ana.t.flow', '今の設定は提案と同じ拍の流れです（BPM が2倍・半分か、無音追加が拍の長さの整数倍だけ違う）。適用しなくても構いません'), 'atNote');
        if (D.tempoParts() > 0) line(t('ana.t.tp', 'テンポパートがあります。適用で変わるのは曲頭の BPM と無音追加だけです'), 'atNote');
        if (D.hasChart()) line(t('ana.t.chart', '置いてあるノーツ・ライトは拍の位置のまま動きません（曲との合い方が変わります）。適用は Ctrl+Z で戻せます'), 'atNote');
        if (mode === 'ask') line(t('ana.t.askNote', '適用しなくても、今の BPM・無音追加のまま構成を解析します'), 'atNote');
        line(tf('ana.t.oct', '2倍の {x2}・半分の {half} も同じ拍の流れです（譜面の細かさで選んでかまいません）', { x2: fmtN(tp.bpm * 2), half: fmtN(tp.bpm / 2) }), 'atNote');
        if (num(tp.raw_bpm) && tp.raw_bpm !== tp.bpm)
          line(tf('ana.t.int', '当てはめの値は {raw}。整数の {bpm} でも曲全体でずれが溜まらないので整数にしました', { raw: fmtN(tp.raw_bpm), bpm: fmtN(tp.bpm) }), 'atNote');
        if (num(tp.block_mad_ms))
          line(tf('ana.t.mad', '8秒ごとの、目盛りとのずれの中央値のばらつき {mad} ms（20ms 前後までなら耳では区別できません）・使った拍 {n}',
            { mad: Math.round(tp.block_mad_ms), n: num(tp.n_beats) ? tp.n_beats : '—' }), 'atNote');
        if (tp.alt) line(tf('ana.t.alt', '2番目の候補: BPM {bpm}（強さ {pct}%）', { bpm: fmtN(tp.alt.bpm), pct: Math.round(tp.alt.ratio * 100) })
          + (tp.alt.ratio >= 0.85 ? t('ana.t.altUnsure', '（迷いあり。こちらも聞いて確かめてください）') : ''), 'atNote');
      }
      const row = document.createElement('div'); row.className = 'ddBtns'; dlg.appendChild(row);
      const done = v => { if (S.dlg !== ctl) return; S.dlg = null; removeEventListener('keydown', onKey, true); bg.remove();
        res({ v, lead: v === 'a' ? plan.a.ms : v === 'b' ? plan.b.ms : null }); };
      const mk = (label, cls, v) => { const b = document.createElement('button'); b.textContent = label; if (cls) b.className = cls; b.dataset.v = v;
        b.addEventListener('click', () => done(v)); row.appendChild(b); return b; };
      const btnA = tp.error ? null : mk('', '', 'a'), btnB = tp.error || c.b == null ? null : mk('', '', 'b');
      /** ②の選びから、適用する値（合計）・文・ボタンを書き直す（選び直すたび） */
      function refresh() {
        if (tp.error) return;
        const need = lead ? lead.need() : 0, bad = need == null, at = ms => D.firstSound(tp.bpm, ms), mkPlan = base => ({ base: Math.round(base), ...padLead(base, c.beat, need || 0, at) });
        plan = { a: mkPlan(c.A.base), b: c.B ? mkPlan(c.B.base) : null };   // base＝①の ms・ms＝合計
        propEl.textContent = tf('ana.t.prop', '提案: BPM {bpm} ／ 無音追加 {lead} ms', { bpm: fmtN(tp.bpm), lead: bad ? '—' : plan.a.ms });   // 内わけの合計と同じ数字
        if (pickEl) pickEl.textContent = tf('ana.t.pickAB', 'どちらが拍の頭かは自動では決められないので、両方を聞いて合う方を選んでください（提案 {a} ms ／ 候補B {b} ms）', { a: bad ? '—' : plan.a.ms, b: bad ? '—' : plan.b.ms });
        if (flowEl) flowEl.style.display = plan.a.n ? 'none' : '';
        const isCur = p => c.sameBpm && Math.abs(c.cur.leadMs - p.ms) <= 1, set = (b, label, p) => { b.textContent = label + (isCur(p) ? t('ana.t.isCur', '（今の設定）') : ''); b.disabled = bad || isCur(p); };
        set(btnA, t('ana.t.applyA', '提案を適用'), plan.a);
        btnA.className = isCur(plan.a) || (c.flow && !plan.a.n) ? '' : 'pri';
        if (btnB) set(btnB, t('ana.t.applyB', '候補B（半拍ずらし）を適用'), plan.b);
        if (lead) lead.sync(plan, bad, c.chart);
      }
      refresh();
      mk(mode === 'ask' ? t('ana.t.skip', '適用しない') : t('ui.close', '閉じる'), '', 'none');
      // 解析の途中に急に出るので、Enter では何も押さない（編集中の Enter で適用しないように）。Esc＝適用しない
      const onKey = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done('none'); } 
        else { if (e.key === 'Enter' || (e.key === ' ' && !(lead && lead.el.contains(e.target)))) e.preventDefault(); e.stopPropagation(); } };   // Space は②のチェック・選びだけ
      addEventListener('keydown', onKey, true);
      const ctl = S.dlg = { run, close: v => done(v) };
      document.body.appendChild(bg);
    }).then(r => {
      if (mode === 'view' && r.v !== 'none') applyTempo(tp, r.lead);
      return r;
    });
  }

  // ---- 曲を取り込んだ時の「曲を解析しますか？」 ----
  const askOn = () => lsGet(ASK_KEY) !== '0';
  function setAskOn(on) { lsSet(ASK_KEY, on ? '1' : '0'); if (askChk) askChk.checked = !!on; }
  if (askChk) { askChk.checked = askOn(); askChk.addEventListener('change', () => setAskOn(askChk.checked)); }
  /** 今聞いてよいか（設定・解析を使えない・解析中・画面を出している・音源が無い・この曲の結果がある＝目盛りが今と同じ） */
  function askWanted() {
    if (!askOn() || S.apiOff || S.run || S.ask || !D.hasAudio()) return false;
    return !(S.data && S.data.structure && !isStale());
  }
  /** 他の画面（未保存の確認・テンポの確認・更新・環境設定など）が出ているか＝重ねない */
  function otherDialog() {
    if (document.querySelector('#dirtyDlgBg, #updDlgBg')) return true;
    const s = document.getElementById('settingsBg');
    return !!s && getComputedStyle(s).display !== 'none';
  }
  function stopAskWait() { clearTimeout(S.askT); S.askT = null; S.askWait = 0; S.askSeq++; }
  /** editor-app.js から: 利用者の操作で新しく曲を取り込んだ */
  function songLoaded() {
    stopAskWait();
    if (!askWanted()) return;
    S.askWait = Date.now();
    tryAsk();
  }
  /** 曲をパートに分ける部品の状態 {installed, gpu}（読めない・PACK_WAIT_MS を過ぎたら null＝待ち続けない） */
  async function packState() {
    if (!D.onsetPack) return null;
    try { return (await Promise.race([Promise.resolve(D.onsetPack()), sleep(PACK_WAIT_MS).then(() => null)])) || null; } catch (_) { return null; }
  }
  /** 打点の箇条の種類: gpu＝部品が GPU で動く / cpu＝CPU で動く / noSep＝部品が使えない（インストールが要る）/ any＝状態が分からない */
  const onsetKind = p => (!p ? 'any' : !p.installed ? 'noSep' : p.gpu ? 'gpu' : 'cpu');
  async function tryAsk() {
    S.askT = null;
    if (!S.askWait) return;
    if (!askWanted()) { S.askWait = 0; return; }
    if (otherDialog()) {   // 閉じるのを待つ（待っている間に条件が変われば出さない）
      if (Date.now() - S.askWait < ASK_WAIT_MAX) S.askT = setTimeout(tryAsk, ASK_POLL_MS); else S.askWait = 0;
      return;
    }
    // 部品の状態で「打点も解析する」の行（インストールが要るか）と時間の目安を選ぶ（読んでいる間に待ちをやめた・条件が変わったら出さない）
    const seq = S.askSeq;
    const onset = onsetKind(await packState());
    if (seq !== S.askSeq || !S.askWait) return;
    if (!askWanted()) { S.askWait = 0; return; }
    if (otherDialog()) { tryAsk(); return; }   // 読んでいる間に他の画面が出た＝閉じるのを待つ（上の分かれ道）
    S.askWait = 0;
    showAsk(onset);
  }
  /** onset＝打点の箇条の種類（onsetKind）。「打点も解析する」のチェック（今の D.onsetAuto）がオンなら打点の箇条と時間の目安、オフなら今までの4つの箇条。
   *  チェックを切り替えると箇条を書き直し、次からの既定にもする（D.setOnsetAuto）。部品が使えない時はチェックの行に「部品のインストールが要ります［部品について…］」
   *  （押すと部品を入れる画面＝この画面の上に重ねる。入れ終わると packChanged で書き直す） */
  function showAsk(onset) {
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    let kind = onset || 'any';
    const bg = el('div'); bg.id = 'dirtyDlgBg';
    const dlg = el('div', 'anaAsk'); dlg.id = 'dirtyDlg'; dlg.dataset.ana = 'ask'; bg.appendChild(dlg);
    dlg.appendChild(el('div', 'aaHead', t('ana.ask.title', '曲を解析しますか？')));
    dlg.appendChild(el('div', 'aaLead', t('ana.ask.lead', '曲を解析すると、次のことができます。')));
    const ul = el('ul', 'aaList'); dlg.appendChild(ul);
    // 「打点も解析する」のチェック（切り替えると次からの既定にも）と、部品が使えない時の注意・［部品について…］
    const onRow = el('div', 'aaOnRow'), onLab = el('label', 'aaOnChk'), oc = el('input'); oc.type = 'checkbox'; oc.id = 'anaAskOnset';
    oc.checked = !!(D.onsetAuto && D.onsetAuto());
    onLab.append(oc, el('span', '', t('ana.ask.onsetChk', '打点も解析する（切り替えると、次からもこの設定になります）')));
    const sepRow = el('div', 'aaSep'), sepTx = el('span', 'aaSepTx'), sepBtn = el('button', 'aaSepBtn', t('ana.ask.sepBtn', '部品について…'));
    sepBtn.type = 'button'; sepBtn.id = 'anaAskSep';
    sepRow.append(sepTx, sepBtn);
    sepBtn.addEventListener('click', () => { if (D.openSep) D.openSep(); });
    onRow.append(onLab, sepRow);
    dlg.appendChild(onRow);
    function render() {
      const on = oc.checked;
      dlg.dataset.onset = kind; dlg.dataset.onsetOn = on ? '1' : '0';
      ul.replaceChildren();
      for (const [k, ja] of ASK_POINTS) if (!(on && k === 'p4')) ul.appendChild(el('li', '', t('ana.ask.' + k, ja)));
      if (on) {
        ul.appendChild(el('li', 'aaOnset', t('ana.ask.onsets', '曲を歌・ドラム・ベース・その他に分けて、パートごとに打点（ノーツを置くタイミングの候補）を拾います（打点モードで区間ごとに使うパートを選び、分割「打点」で 3D ビューのホイール・←→ が打点へ飛びます）')));
        ul.appendChild(el('li', 'aaTime', kind === 'gpu' ? t('ana.ask.timeGpu', '時間の目安: 3分の曲で、テンポ・構成・打点まで約1分（この PC の部品は GPU で動きます。曲をパートに分けるのは30秒ほど）')
          : kind === 'cpu' ? t('ana.ask.timeCpu', '時間の目安: テンポ・構成は 15〜30秒ほど。打点は曲をパートに分けるのに時間がかかります（この PC の部品は CPU で動くため、4分の曲で分けるだけで5〜10分ほど）')
            : t('ana.ask.timeAny', '時間の目安: テンポ・構成は 15〜30秒ほど。打点は、部品が GPU で動けば3分の曲で全部で約1分・CPU で動く時は4分の曲を分けるだけで5〜10分ほど')));
        ul.appendChild(el('li', '', t('ana.ask.local', '解析中も編集できます。解析は PC の中で行い、曲をネットへ送りません')));
      }
      // 部品が使えない時の注意（チェックの行）: オンなら解析の流れ（構成の後に部品を入れる画面）まで・オフなら要ることだけ
      sepRow.style.display = kind === 'noSep' ? '' : 'none';
      sepTx.textContent = on ? '⚠ ' + t('ana.ask.needSep', '打点の解析には、曲をパートに分ける部品のインストールが要ります（構成の解析の後に、部品を入れる画面が出ます。入れなくても、テンポ・構成は解析できます）')
        : t('ana.ask.sepNeed', '⚠ 打点の解析には、曲をパートに分ける部品のインストールが要ります');
    }
    oc.addEventListener('change', () => { if (D.setOnsetAuto) D.setOnsetAuto(oc.checked); render(); });
    dlg.appendChild(el('div', 'aaNote', tf('ana.ask.laterMenu', '後で解析する時は、スペクトログラムの左の［{btn}］か、譜面作りのメニューの「{menu}」から。',
      { btn: t('ana.startBtn', '🎼 曲を解析'), menu: t('menu.analyze', '曲を解析（テンポ・構成）…') })));
    const lab = el('label', 'aaChk'), chk = el('input'); chk.type = 'checkbox'; chk.id = 'anaAskNever';
    lab.append(chk, el('span', '', t('ana.ask.never', '次から聞かない（環境設定で戻せます）')));
    dlg.appendChild(lab);
    const row = el('div', 'ddBtns'); dlg.appendChild(row);
    const done = v => {
      if (S.ask !== ctl) return;
      S.ask = null; removeEventListener('keydown', onKey, true); bg.remove();
      if (chk.checked) { setAskOn(false); D.stat(t('ana.ask.off', '曲を読み込んだ時に解析するかを聞かないようにしました（環境設定の「アプリケーション設定」で戻せます）')); }
      if (v === 'go') start(false, oc.checked);   // 打点まで行うかはチェックの値（切り替えた時に次からの既定にも保存済み）
    };
    const mk = (label, cls, v) => { const b = el('button', cls, label); b.type = 'button'; b.dataset.v = v; b.addEventListener('click', () => done(v)); row.appendChild(b); return b; };
    mk(t('ana.ask.go', '解析する'), 'pri', 'go');
    mk(t('ana.ask.notNow', '今はしない'), '', 'later');
    // 曲を読み込んだ直後に急に出るので、Enter では何も押さない（テンポの確認と同じ）。Esc＝今はしない。Space は2つのチェックだけ。
    // 上に部品を入れる画面を重ねている間は、キーはそちらに任せる（Esc でこの画面まで閉じない）
    const onKey = e => {
      if (D.sepOpen && D.sepOpen()) return;
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done('later'); return; }
      if (e.key === 'Enter' || (e.key === ' ' && e.target !== chk && e.target !== oc)) e.preventDefault();
      e.stopPropagation();   // 裏のショートカットを発火させない
    };
    addEventListener('keydown', onKey, true);
    // refresh＝部品の状態が変わった（［部品について…］から入れた・消した）: 行と目安を書き直し、チェックは今の「打点も解析する」に（選んでいなければ部品があればオン）
    const ctl = S.ask = { close: v => done(v), refresh: p => { kind = onsetKind(p); oc.checked = !!(D.onsetAuto && D.onsetAuto()); render(); } };
    render();
    document.body.appendChild(bg);
  }

  // ---- 部品を入れ終わった時の「今の曲の打点の解析を始めますか？」（2026-12-13・利用者と決めた流れ） ----
  // 部品を入れる画面から入っていなかった部品を入れ終わった時（onset-pane.js → editor-app.js → sepInstalled）、曲があって打点のデータが無ければ聞く
  // （解析中・「曲を解析しますか？」が出ている／出す待ちの時は聞かない＝そちらのチェックで打点まで行う）。他の画面（入れ終わった部品の画面など）が出ていれば
  // 閉じるまで待つ。急に出るので Enter では押さない・Esc＝今はしない。［打点を解析する］＝打点の段だけ（startOnsets と同じ＝テンポ・構成はやり直さない）
  const OA = { dlg: null, wait: 0, timer: null };
  function oaWanted() {
    const p = D.onsetPackNow ? D.onsetPackNow() : null;
    return !!(p && p.installed && !p.installing) && D.hasAudio() && !(D.onsetHas && D.onsetHas()) && !S.run && !S.apiOff && !S.ask && !S.askWait && !OA.dlg;
  }
  function stopOaWait() { clearTimeout(OA.timer); OA.timer = null; OA.wait = 0; }
  function sepInstalled() {
    stopOaWait();
    if (!oaWanted()) return;
    OA.wait = Date.now();
    tryOa();
  }
  function tryOa() {
    OA.timer = null;
    if (!OA.wait) return;
    if (!oaWanted()) { OA.wait = 0; return; }
    if (otherDialog()) {   // 閉じるのを待つ（待っている間に部品が消えた・打点が届いた等なら出さない）
      if (Date.now() - OA.wait < ASK_WAIT_MAX) OA.timer = setTimeout(tryOa, ASK_POLL_MS); else OA.wait = 0;
      return;
    }
    OA.wait = 0;
    showOnsetAsk();
  }
  function showOnsetAsk() {
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const p = (D.onsetPackNow && D.onsetPackNow()) || {}, gpu = !!p.gpu;
    const bg = el('div'); bg.id = 'dirtyDlgBg';
    const dlg = el('div', 'anaAsk anaOnsetAsk'); dlg.id = 'dirtyDlg'; dlg.dataset.ana = 'onsetAsk'; dlg.dataset.onset = gpu ? 'gpu' : 'cpu'; bg.appendChild(dlg);
    dlg.appendChild(el('div', 'aaHead', t('ana.oa.title', '今の曲の打点の解析を始めますか？')));
    dlg.appendChild(el('div', 'aaLead', t('ana.oa.lead', '曲をパートに分ける部品が使えるようになりました。今の曲を歌・ドラム・ベース・その他に分けて、パートごとに打点（ノーツを置くタイミングの候補）を拾います。')));
    const ul = el('ul', 'aaList'); dlg.appendChild(ul);
    ul.appendChild(el('li', '', t('on.e.ready', '打点だけを解析します（テンポ・構成はやり直しません。解析中も編集できます）。')));
    ul.appendChild(el('li', 'aaTime', gpu ? t('on.e.timeGpu', '時間の目安: 3分の曲で30秒ほど（この PC の部品は GPU で動きます）')
      : t('on.e.timeCpu', '時間の目安: 4分の曲で5〜10分ほど（この PC の部品は CPU で動きます）')));
    dlg.appendChild(el('div', 'aaNote', t('ana.oa.later', '後で解析する時は、打点モード（下の NLE の列の見出しの「ONSET」）の［🎯 打点を解析］から。')));
    const row = el('div', 'ddBtns'); dlg.appendChild(row);
    const done = v => {
      if (OA.dlg !== ctl) return;
      OA.dlg = null; removeEventListener('keydown', onKey, true); bg.remove();
      if (v === 'go') start(true);
    };
    const mk = (label, cls, v) => { const b = el('button', cls, label); b.type = 'button'; b.dataset.v = v; b.addEventListener('click', () => done(v)); row.appendChild(b); return b; };
    mk(t('ana.oa.go', '打点を解析する'), 'pri', 'go');
    mk(t('ana.ask.notNow', '今はしない'), '', 'later');
    // 部品を入れ終わった後に急に出るので、Enter・Space では何も押さない。Esc＝今はしない。裏のショートカットを発火させない
    const onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done('later'); return; }
      if (e.key === 'Enter' || e.key === ' ') e.preventDefault();
      e.stopPropagation();
    };
    addEventListener('keydown', onKey, true);
    const ctl = OA.dlg = { close: v => done(v) };
    document.body.appendChild(bg);
  }
  /** 部品の状態が変わった（onset-pane.js の控え）: 「曲を解析しますか？」が出ていれば、チェックの行と時間の目安を書き直す。部品が使えなくなったら
   *  「今の曲の打点の解析を始めますか？」の待ちはやめる（入れ終わった後に、閉じる前に消した等） */
  function packChanged(p) {
    if (S.ask && S.ask.refresh) S.ask.refresh(p);
    if (!(p && p.installed)) stopOaWait();
  }

  // ---- 溝の［🧩 クリップを作る］と、解析が終わった時の「次にやること」の案内（2026-10-20・利用者の要望） ----
  // ボタン: 結果がある時だけ、帯の溝を下へ延ばした所（#anaAct）に出す。押す＝帯のメニューの「クリップを作る…」と同じ（D.makeClips＝editor-app.js の anaOpenClips）。
  // 目盛りが変わった（stale）時は薄くし、押すと anaOpenClips が今と同じ理由を知らせて断る。
  // 案内: 「曲を解析」で構成の解析が終わって帯が出た時（テンポの確認の後・解析し直した時も）に1回。保存した結果を開いた時・取り消し・エラーでは出さない。
  // 区切りが良いかは曲を聞かないと決められないので、いきなりクリップを作る画面は出さず、確かめ方とボタンの場所（画像）を案内する。
  // 環境設定 bsnm_anaGuide='0'＝出さない（キーが無い＝出す）。他の画面が出ていれば閉じるまで待つ。急に出るので Enter では閉じない・Esc＝閉じる。
  // 閉じた時に本物のボタンを少しの間光らせる。画像（guide/*.png・tools/make_guide_shots.py が撮る）が読めなくても文だけで分かるように書く。
  const GUIDE_KEY = 'bsnm_anaGuide', GLOW_MS = 2600;
  const GUIDE_STEPS = [
    ['s1', '曲を再生して、帯の区切りが曲に合っているかを耳で確かめてください。上の段＝セクション（大きい区切り。イントロ・Aメロ・サビ…）、下の段＝細かい区切り（A・B・C…）です。'],
    ['s2', 'どちらの区切りで打つかを決めます。帯をクリックするとその位置へ移動し、セクションの名前はダブルクリックで付け直せます。'],
    ['s3', '決めたら、帯の左の［{btn}］を押します。選んだ区切りどおりに空のクリップをノーツのレーンへ作り、同じ番号のくり返しは自動でリンクします（両方を選べば両方作れます）。'],
  ];
  const actEl = document.getElementById('anaAct'), clipsBtn = document.getElementById('anaClipsBtn'), guideChk = document.getElementById('anaGuideOn');
  // dlg=案内の画面 / wait=他の画面が閉じるのを待ち始めた時刻（0=待っていない）/ key=ボタンの表示を最後に書いた時の値 / glowT=光らせるのを止めるタイマー
  const G = { dlg: null, wait: 0, timer: null, key: '', glowT: null };
  const clipsLabel = () => t('ana.clipsBtn', '🧩 クリップを作る');
  // この解析の結果から一度クリップを作った後（S.data.made・保存される。解析し直すと新しい結果には無い＝元の紫に戻る）は、彩度を落とした暗い紫（.made）。押せるのは同じ
  function syncClipsBtn() {
    if (!actEl || !clipsBtn) return;
    const on = !!structure(), stale = on && S.staleNow, made = on && !!S.data.made, label = clipsLabel();
    const tip = stale ? t('ana.clipsStaleTip', '目盛り（BPM・無音追加・テンポパート・Music の配置）が解析した時と変わったため、今はクリップを作れません。解析し直してから押してください')
      : made ? t('ana.clipsMadeTip', 'この解析の結果からクリップを作成済みです。もう一度押すと、別のレーンにもう1組作ります（帯のメニューの「クリップを作る…」と同じです）')
      : t('ana.clipsTip', '帯の区切り（セクション／細かい区切り）どおりに空のクリップを、空いているノーツのレーン（無ければ一番上に足すレーン）へ作ります（同じ番号のくり返しは自動でリンク）。帯のメニューの「クリップを作る…」と同じです');
    const key = (on ? 1 : 0) + '|' + (stale ? 1 : 0) + '|' + (made ? 1 : 0) + '|' + label + '|' + tip;   // 言語を切り替えたら書き直す
    if (key === G.key) return;
    G.key = key;
    actEl.classList.toggle('on', on);
    clipsBtn.classList.toggle('stale', stale);
    clipsBtn.classList.toggle('made', made);
    clipsBtn.textContent = label; clipsBtn.title = tip;
  }
  if (clipsBtn) clipsBtn.addEventListener('click', e => { e.stopPropagation(); D.makeClips(); });
  function glowClips() {
    if (!clipsBtn) return;
    clearTimeout(G.glowT);
    clipsBtn.classList.remove('glow'); void clipsBtn.offsetWidth;   // 続けて光らせる時もアニメーションを頭から
    clipsBtn.classList.add('glow');
    G.glowT = setTimeout(() => clipsBtn.classList.remove('glow'), GLOW_MS);
  }
  const guideOn = () => lsGet(GUIDE_KEY) !== '0';
  function setGuideOn(on) { lsSet(GUIDE_KEY, on ? '1' : '0'); if (guideChk) guideChk.checked = !!on; }
  if (guideChk) { guideChk.checked = guideOn(); guideChk.addEventListener('change', () => setGuideOn(guideChk.checked)); }
  const guideWanted = () => guideOn() && !!structure() && !S.run && !G.dlg;
  function stopGuideWait() { clearTimeout(G.timer); G.timer = null; G.wait = 0; }
  /** 新規・開く: 待っている案内・出ている案内をやめる（光らせない） */
  function stopGuide() { stopGuideWait(); if (G.dlg) G.dlg.close(false); }
  /** 構成の解析が終わって帯が出た（start の成功の後） */
  function guideAfterAnalysis() {
    stopGuideWait();
    if (!guideWanted()) return;
    G.wait = Date.now();
    tryGuide();
  }
  function tryGuide() {
    G.timer = null;
    if (!G.wait) return;
    if (!guideWanted()) { G.wait = 0; return; }
    if (otherDialog()) {   // 閉じるのを待つ（待っている間に結果が消えた・解析し直し始めた等なら出さない）
      if (Date.now() - G.wait < ASK_WAIT_MAX) G.timer = setTimeout(tryGuide, ASK_POLL_MS); else G.wait = 0;
      return;
    }
    G.wait = 0;
    showGuide();
  }
  function showGuide() {
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const bg = el('div'); bg.id = 'dirtyDlgBg';
    const dlg = el('div', 'anaGuide'); dlg.id = 'dirtyDlg'; dlg.dataset.ana = 'guide'; bg.appendChild(dlg);
    dlg.appendChild(el('div', 'agHead', t('ana.guide.title', '曲の解析が終わりました ― 次にやること')));
    const ol = el('ol', 'agList'); dlg.appendChild(ol);
    for (const [k, ja] of GUIDE_STEPS) ol.appendChild(el('li', '', tf('ana.guide.' + k, ja, { btn: clipsLabel() })));
    // 1 番（耳で確かめる）の下に、違っていた時の直し方への一言（帯の区切りそのものは動かせない＝マーカーで直す）
    ol.firstChild.appendChild(el('div', 'agFix', t('ana.guide.fix', '区切りは目安で、少し早めに出ることがあります。ずれていたら、帯を右クリック →「セクションの頭にマーカーを書き出す」で、マーカーを動かして直せます（手順はヘルプの上級編チュートリアル「区切りがずれていた時の直し方」）。')));
    // ボタンの場所の画像（言語ごと。訳の値は guide/ の .png の名前だけを受け付ける）。読めなければ図ごと外す＝文だけで分かる
    const src = String(t('ana.guide.img', 'guide/ana-clips-btn-ja.png'));
    if (/^guide\/[\w.-]{1,80}\.png$/.test(src)) {
      const fig = el('figure', 'agFig'), img = el('img');
      img.alt = t('ana.guide.imgAlt', '解析の帯の左の溝にある［クリップを作る］のボタン（赤枠）');
      img.addEventListener('error', () => fig.remove());
      img.src = src;
      fig.append(img, el('figcaption', '', tf('ana.guide.cap', '赤枠＝［{btn}］（帯の左の溝・「構成」の下）', { btn: clipsLabel() })));
      dlg.appendChild(fig);
    }
    // 打点のデータがある（打点も解析した）時は、続きの手順として打点モードへの入り方と分割「打点」を足す（2026-12-13・利用者の決定。無ければ今までの 3 つだけ）
    if (D.onsetHas && D.onsetHas()) {
      dlg.dataset.onset = '1';
      const ol2 = el('ol', 'agList agOnset'); ol2.start = GUIDE_STEPS.length + 1; dlg.appendChild(ol2);
      ol2.appendChild(el('li', '', t('ana.guide.onset1', '打点を使う時は、NLE の左上の見出しで「ONSET」を押して打点モードへ（Tab でも NLE → ONSET → INFO と回ります）。区間ごとに、使うパート（歌・ドラム・ベース・その他）と量を選びます（初めは区間ごとに、歌 → ドラム → ベース → その他 の順で見つかった 1 つだけがオン）。左の「使う打点」の下の［♪ 打点を鳴らす］を入れて再生すると、曲と一緒に使う打点の位置でクリックが鳴ります。')));
      ol2.appendChild(el('li', '', t('ana.guide.onset2', 'ツールバーのスナップ（分割）で「打点」を選ぶと、3D ビューのホイール・←→ が使う打点へ飛び、置くノーツの拍も打点のままになります（打点を使わない区間と Shift＋ホイールは数字の分割）。')));
    }
    const lab = el('label', 'agChk'), chk = el('input'); chk.type = 'checkbox'; chk.id = 'anaGuideNever';
    lab.append(chk, el('span', '', t('ana.guide.never', '次から出さない（環境設定で戻せます）')));
    dlg.appendChild(lab);
    const row = el('div', 'ddBtns'); dlg.appendChild(row);
    const done = glow => {
      if (G.dlg !== ctl) return;
      G.dlg = null; removeEventListener('keydown', onKey, true); bg.remove();
      if (chk.checked) { setGuideOn(false); D.stat(t('ana.guide.off', '解析が終わった時の案内を出さないようにしました（環境設定の「アプリケーション設定」で戻せます）')); }
      if (glow) glowClips();   // 本物のボタンの場所を示す
    };
    const ok = el('button', 'pri', t('ana.guide.ok', 'わかった')); ok.type = 'button'; ok.dataset.v = 'ok';
    ok.addEventListener('click', () => done(true)); row.appendChild(ok);
    // 解析の終わりに急に出るので、Enter では閉じない（編集中の Enter で読まずに閉じないように）。Esc＝閉じる。Space は「次から出さない」のチェックだけ
    const onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(true); return; }
      if (e.key === 'Enter' || (e.key === ' ' && e.target !== chk)) e.preventDefault();
      e.stopPropagation();   // 裏のショートカットを発火させない
    };
    addEventListener('keydown', onKey, true);
    const ctl = G.dlg = { close: glow => done(glow) };
    document.body.appendChild(bg);
  }

  // ---- 名前の付け直し・マーカー・消す ----
  function rename(sec) {
    const st = structure(); if (!st) return;
    const X = beatX(S.win);
    const x0 = Math.max(GUT, X(sec.start)), x1 = Math.min(W, X(sec.end));
    const rect = { x: x0 < W - 40 ? x0 : GUT, y: SEC_Y[0] - 1, w: Math.max(120, x1 - x0), h: SEC_Y[1] - SEC_Y[0] + 2 };
    D.inlineEdit(rect, dispName(sec), v => setName(sec.label, v), false, cv);
  }
  function setName(label, v) {
    const d = S.data, st = structure(); if (!st) return;
    v = String(v ?? '').replace(/[\r\n\t]+/g, ' ').trim().slice(0, NAME_MAX);
    const secs = st.sections.filter(s => s.label === label); if (!secs.length) return;
    const allAuto = secs.every(s => autoName(s) === v);   // 自動の名前と同じ＝付け直しをやめる
    const next = (!v || allAuto) ? undefined : v, cur = (d.names || {})[label];
    if (next === cur) return;
    D.snapshot();
    const names = { ...(d.names || {}) };
    if (next === undefined) delete names[label]; else names[label] = next;
    d.names = names; D.dirty();
    D.stat(next === undefined ? tf('ana.renamedAuto', '{label} の名前を自動の名前に戻しました', { label })
      : tf('ana.renamed', '{label} の名前: {name}（同じ番号のセクション全部）', { label, name: next }));
  }
  function exportMarkers() {
    const st = structure(); if (!st) return;
    const items = st.sections.map(s => { const n = dispName(s); return { beat: s.start, name: (n ? n + ' ' : '') + s.label }; });
    const r = D.exportMarkers(items);
    const parts = [];
    if (r.added) parts.push(tf('ana.mk.added', 'セクションの頭にマーカーを {n} 個足しました', { n: r.added }));
    if (r.updated) parts.push(tf('ana.mk.updated', '{n} 個のマーカーの名前を直しました', { n: r.updated }));
    if (r.skipped) parts.push(tf('ana.mk.skipped', '{n} 個は同じ位置に別のマーカーがあるため飛ばしました', { n: r.skipped }));
    if (!r.added && !r.updated) D.stat(parts.concat(t('ana.mk.none', '書き出すマーカーはありません（書き出し済みです）')).join(t('ana.sep', '・')));
    else D.showOk(parts.join(t('ana.sep', '・')));
  }
  function clear() {
    if (!S.data) return;
    D.snapshot(); S.data = null; D.dirty();
    D.stat(t('ana.cleared', '解析の結果を消しました（Ctrl+Z で戻せます）'));
  }
  function menuItems(sec) {
    const st = structure(), it = [];
    if (sec) it.push([tf('ana.m.rename', '{label}「{name}」の名前を付け直す…', { label: sec.label, name: dispName(sec) || '—' }), () => rename(sec)], ['---']);
    if (st) it.push([t('ana.m.clips', 'クリップを作る…'), () => D.makeClips()],   // 解析からクリップを作る（editor-app.js の anaOpenClips。目盛りが変わっていれば理由を出して断る）
      [t('ana.m.markers', 'セクションの頭にマーカーを書き出す'), exportMarkers]);
    if (S.data && S.data.tempo) it.push([t('ana.m.tempo', 'テンポの推定結果…'), () => showTempo(S.data.tempo, 'view', null)]);
    if (S.run) it.push([t('ana.m.cancel', '解析をやめる'), () => cancel()]);
    else it.push([st ? t('ana.reanalyze', '解析し直す') : t('ana.m.analyze', '曲を解析'), start]);
    if (S.data) it.push(['---'], [t('ana.m.clear', '解析の結果を消す'), clear]);
    return it;
  }

  // ---- 描画 ----
  const beatX = win => b => GUT + (b - win.b0) / win.span * (W - GUT);
  function fitText(cands, w) { for (const s of cands) if (s && g.measureText(s).width + 8 <= w) return s; return ''; }
  function syncShown() {
    const on = !!(structure() || S.run || doneOn());   // 打点が届いた知らせの間も（打点だけを解析して構成の結果が無い時も、知らせを出す所として）
    if (on !== S.shown) { S.shown = on; spec.classList.toggle('anaOn', on); resize(); try { D.specResize(); } catch (_) {} }
    const sb = !on && D.hasAudio();
    if (sb !== S.startShown) { S.startShown = sb; if (startBtn) startBtn.style.display = sb ? '' : 'none'; }
  }
  // 帯の上の知らせ: 解析中＝帯の左寄せ（溝のすぐ右）の濃い紫・進み具合のバーに流れる縞・枠がゆっくり明滅（見た目は analysis.css）／目盛りが変わった＝右寄せ。
  // 部品は種類（解析中／目盛りが変わった）と言語が変わった時だけ作り直し、文・バーの幅はその場で書き換える
  //（作り直すと縞のアニメーションが頭からになり、進み具合が届くたびに縞が跳ねるため）
  const M = { mode: '', lang: '', tx: null, bar: null };
  function runText(stage, p, step, only) {
    const head = stage === 'onsets' || only ? t('ana.runOn', '打点を解析中:') : t('ana.run', '曲を解析中:');
    return head + ' ' + (stage === 'upload' ? t('ana.st.upload', '音源を送っています…')
      : stage === 'tempo' ? tf('ana.st.tempo', 'テンポを推定 {p}%', { p })
      : stage === 'decide' ? t('ana.st.decide', 'テンポの確認待ち')
      : stage === 'onsets' ? (step === 'wait' ? t('ana.st.sepWait', 'ほかのアプリを待っています')
        : step === 'separate' ? tf('ana.st.separate', '曲をパートに分けています {p}%', { p })
        : step === 'detect' ? tf('ana.st.detect', '打点を拾っています {p}%', { p })
        : step === 'snap' ? t('ana.st.snap', '目盛りへ寄せています') : tf('ana.st.onsets', '打点の仕事を始めています {p}%', { p }))
      : tf('ana.st.structure', '構成を解析 {p}%', { p }));
  }
  // 解析中の文の欄は、この言語で一番長くなる文（どの段階も 100%）の幅に固定する＝数字の桁・段階が変わっても箱の長さとバーの位置が動かない
  //（利用者の要望: 1桁→2桁で箱が伸び縮みし、解析が進んだり戻ったりして見えた）
  function fixRunTextWidth() {
    M.tx.style.width = '';
    let w = 0;
    for (const [s, step, only] of [['upload'], ['tempo'], ['decide'], ['structure'], ['upload', '', true], ['onsets', ''], ['onsets', 'wait'], ['onsets', 'separate'], ['onsets', 'detect'], ['onsets', 'snap']]) {
      M.tx.textContent = runText(s, 100, step, only); w = Math.max(w, M.tx.scrollWidth); }
    M.tx.style.width = Math.ceil(w + 1) + 'px';
  }
  /** 打点が届いた知らせのボタン: ［打点モードを開く］（下の NLE の列を打点モードへ）・［×］（知らせを閉じる） */
  function doneBtns() {
    const go = document.createElement('button'); go.type = 'button'; go.className = 'amBtn amGo'; go.textContent = t('ana.onOpen', '打点モードを開く');
    go.addEventListener('click', e => { e.stopPropagation(); S.done = null; if (D.openOnsetMode) D.openOnsetMode(); });
    const x = document.createElement('button'); x.type = 'button'; x.className = 'amBtn amX'; x.textContent = '×'; x.title = t('ana.onClose', 'この知らせを閉じる');
    x.addEventListener('click', e => { e.stopPropagation(); S.done = null; });
    return [go, x];
  }
  function syncMsg() {
    if (!msgEl) return;
    // 打点が届いた知らせ（done・2026-12-13 利用者と決めた流れ）は右寄せ・［打点モードを開く］［×］。解析中・目盛りが変わった知らせの方が先
    const run = S.run, stale = !run && S.staleNow, done = !run && !stale && doneOn(), mode = run ? 'run' : stale ? 'stale' : done ? 'done' : '';
    let text = '', frac = 0;
    if (run) {
      text = runText(run.stage, Math.round((run.progress || 0) * 100), run.step, run.only);
      frac = run.stage === 'upload' ? 0.02 : run.stage === 'tempo' ? 0.05 + 0.3 * (run.progress || 0) : run.stage === 'decide' ? 0.35
        : run.stage === 'onsets' ? (run.progress || 0) : 0.35 + 0.65 * (run.progress || 0);   // 打点の段はその仕事の進み具合（0〜1）
    } else if (stale) text = t('ana.stale', '目盛りが変わりました。解析し直してください');
    else if (done) text = t('ana.onDone', '打点を拾いました。打点モードで、区間ごとに使うパートと量を選べます');
    const lang = t('ana.cancelBtn', 'やめる') + '|' + t('ana.reanalyze', '解析し直す') + '|' + t('ana.onOpen', '打点モードを開く');   // 言語を切り替えたら作り直す
    const key = mode + '|' + text + '|' + frac.toFixed(3) + '|' + lang;
    if (key === S.msgKey) return;
    S.msgKey = key;
    if (mode !== M.mode || lang !== M.lang) {
      M.mode = mode; M.lang = lang; M.tx = M.bar = null;
      msgEl.textContent = '';
      msgEl.className = mode;
      msgEl.style.display = mode ? 'flex' : 'none';
      msgEl.title = stale ? t('ana.staleTip', '解析した後に BPM・無音追加・テンポパート・Music の配置（または音源）が変わったため、帯の位置が今の目盛りと合っていない可能性があります') : '';
      if (mode) {
        M.tx = document.createElement('span'); M.tx.className = 'amTxt'; msgEl.appendChild(M.tx);
        if (run) { const bar = document.createElement('span'); bar.className = 'amBar'; M.bar = document.createElement('i'); bar.appendChild(M.bar); msgEl.appendChild(bar); }
        if (mode === 'done') msgEl.append(...doneBtns());
        else {
          const b = document.createElement('button'); b.type = 'button'; b.className = 'amBtn';
          b.textContent = run ? t('ana.cancelBtn', 'やめる') : t('ana.reanalyze', '解析し直す');
          b.addEventListener('click', e => { e.stopPropagation(); if (S.run) cancel(); else start(); });
          msgEl.appendChild(b);
        }
        if (run) fixRunTextWidth();
      }
    }
    if (M.tx) M.tx.textContent = (stale ? '⚠ ' : done ? '✅ ' : '') + text;
    if (M.bar) M.bar.style.width = (frac * 100).toFixed(1) + '%';
  }
  function draw(curV) {
    S.staleNow = isStale();
    syncShown(); syncMsg(); syncClipsBtn();
    if (!S.shown || !W || !H) return;
    const win = S.win = D.tlWindow(curV), X = beatX(win), st = structure();
    g.clearRect(0, 0, W, H);
    g.fillStyle = '#121216'; g.fillRect(0, 0, W, H);
    g.textBaseline = 'middle'; g.textAlign = 'left';
    if (st) {
      g.save(); g.beginPath(); g.rect(GUT, 0, W - GUT, H); g.clip();
      g.globalAlpha = S.staleNow ? 0.4 : 1;
      const so = secOrder(), go = segOrder(), hv = S.hover && S.hover.sec ? S.hover.sec.label : null, hg = S.hover && S.hover.seg ? S.hover.seg.group : null;
      g.font = 'bold 10.5px ' + D.FONT;
      for (const s of st.sections) {
        const x0 = X(s.start), x1 = X(s.end); if (x1 < GUT || x0 > W) continue;
        g.fillStyle = colorOf(so, s.label, SPAL); g.fillRect(x0 + 0.5, SEC_Y[0], Math.max(1, x1 - x0 - 1), SEC_Y[1] - SEC_Y[0]);
        if (s.chorus) { g.fillStyle = '#ffd25a'; g.fillRect(x0 + 0.5, SEC_Y[1] - 2, Math.max(1, x1 - x0 - 1), 2); }   // サビの候補＝下の縁を金色に
        if (hv === s.label) { g.strokeStyle = 'rgba(255,255,255,.85)'; g.lineWidth = 1; g.strokeRect(x0 + 1, SEC_Y[0] + 0.5, Math.max(1, x1 - x0 - 2), SEC_Y[1] - SEC_Y[0] - 1); }
        const vx0 = Math.max(x0, GUT), vx1 = Math.min(x1, W), txt = fitText(secTexts(s), vx1 - vx0);   // 収まらない幅では番号を出さない（切れて別の番号に見えるため）
        if (txt) { g.fillStyle = '#fff'; g.fillText(txt, vx0 + 4, (SEC_Y[0] + SEC_Y[1]) / 2 + 0.5); }
      }
      g.font = 'bold 9.5px ' + D.FONT;
      for (const s of st.segments) {
        const x0 = X(s.start), x1 = X(s.end); if (x1 < GUT || x0 > W) continue;
        g.globalAlpha = (S.staleNow ? 0.4 : 1) * 0.85;
        g.fillStyle = colorOf(go, s.group, PAL); g.fillRect(x0 + 0.5, SEG_Y[0], Math.max(1, x1 - x0 - 1), SEG_Y[1] - SEG_Y[0]);
        g.globalAlpha = S.staleNow ? 0.4 : 1;
        if (hg === s.group) { g.strokeStyle = 'rgba(255,255,255,.85)'; g.lineWidth = 1; g.strokeRect(x0 + 1, SEG_Y[0] + 0.5, Math.max(1, x1 - x0 - 2), SEG_Y[1] - SEG_Y[0] - 1); }
        const vx0 = Math.max(x0, GUT), vx1 = Math.min(x1, W), txt = fitText([s.group], vx1 - vx0);
        if (txt) { g.fillStyle = '#fff'; g.fillText(txt, vx0 + 4, (SEG_Y[0] + SEG_Y[1]) / 2 + 0.5); }
      }
      g.restore();
    }
    // 左の溝（ラベル。⋯ のボタンは HTML の #anaMenuBtn を重ねている）
    g.fillStyle = '#1b1b1f'; g.fillRect(0, 0, GUT, H);
    g.strokeStyle = '#161616'; g.lineWidth = 1; g.beginPath(); g.moveTo(GUT + 0.5, 0); g.lineTo(GUT + 0.5, H); g.stroke();
    g.fillStyle = '#9a9a9a'; g.font = 'bold 10px ' + D.FONT;
    g.fillText(t('ana.gSec', '構成'), 8, (SEC_Y[0] + SEC_Y[1]) / 2 + 0.5);
    g.font = '9.5px ' + D.FONT;
    g.fillText(t('ana.gSeg', '細かい区切り'), 8, (SEG_Y[0] + SEG_Y[1]) / 2 + 0.5);
    // マウスの拍（黄）→ 再生ヘッド（赤）の順＝赤が最前面（Music・NLE と同じ）
    const hb = D.hoverBeat(); if (hb != null) { const hx = X(hb); if (hx >= GUT) D.crispVLine(g, cv, hx, 'rgba(255,216,45,.85)'); }
    const px = X(curV); if (px >= GUT) D.phRect(g, cv, px);
  }

  // ---- マウス ----
  function hitAt(e) {
    const r = cv.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top, st = structure();
    if (sx < GUT || !st) return null;
    const b = S.win.b0 + (sx - GUT) / Math.max(1, W - GUT) * S.win.span;
    if (sy < SEC_Y[1] + 1.5) return { beat: b, sec: st.sections.find(q => b >= q.start && b < q.end) || null };
    return { beat: b, seg: st.segments.find(q => b >= q.start && b < q.end) || null };
  }
  function tipOf(h) {
    if (!h) return '';
    const st = structure();
    if (h.sec) {
      const s = h.sec, n = st.sections.filter(q => q.label === s.label).length;
      return tf('ana.tipSec', '{text}・同じ番号 {count}回・拍 {s}〜{e}{chorus}\nクリック＝この位置へ ／ ダブルクリック＝名前を付け直す（同じ番号の全部）／ 右クリック＝メニュー',
        { text: secTexts(s)[0], count: n, s: fmtN(s.start, 2), e: fmtN(s.end, 2), chorus: s.chorus ? t('ana.tipChorus', '（★サビの候補）') : '' });
    }
    if (h.seg) {
      const s = h.seg;
      const best = s.best == null ? t('ana.tipOnce', '・1回だけ') : tf('ana.tipBest', '・一番似ている所 拍 {b}（{sim}%）', { b: fmtN(s.best, 2), sim: s.sim == null ? '—' : Math.round(s.sim * 100) });
      return tf('ana.tipSeg', '{group}・{count}回・拍 {s}〜{e}{best}{chorus}\nクリック＝この位置へ ／ 右クリック＝メニュー',
        { group: s.group, count: s.count, s: fmtN(s.start, 2), e: fmtN(s.end, 2), best, chorus: st.chorus.includes(s.group) ? t('ana.tipSegChorus', '（サビの候補）') : '' });
    }
    return '';
  }
  cv.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    const h = hitAt(e), it = h && (h.sec || h.seg);
    if (it) D.seek(it.start);   // 帯をクリック＝その頭へ（窓は動かさない＝ルーラーのクリックと同じ）
  });
  cv.addEventListener('dblclick', e => { const h = hitAt(e); if (h && h.sec) rename(h.sec); });
  cv.addEventListener('contextmenu', e => {
    e.preventDefault();
    const r = cv.getBoundingClientRect(); if (e.clientX - r.left < GUT && !structure()) return;
    const h = hitAt(e);
    D.showMenu(e.clientX, e.clientY, menuItems(h && h.sec));
  });
  cv.addEventListener('pointermove', e => {
    const h = hitAt(e);
    S.hover = h && (h.sec || h.seg) ? h : null;
    D.setHover(h ? h.beat : null);
    const tip = tipOf(S.hover);
    if (tip !== S.tip) { S.tip = tip; cv.title = tip; }
  });
  cv.addEventListener('mouseleave', () => { S.hover = null; D.setHover(null); if (S.tip) { S.tip = ''; cv.title = ''; } });
  cv.addEventListener('wheel', D.wheel, { passive: false });   // 素=時間移動・Ctrl=ズーム（NLE・Music と同じ）
  if (startBtn) startBtn.addEventListener('click', () => start());
  if (menuBtn) menuBtn.addEventListener('click', e => { const r = menuBtn.getBoundingClientRect(); e.stopPropagation(); D.showMenu(r.left, r.bottom + 2, menuItems(null)); });

  return {
    start: () => start(false), cancel, draw,
    /** 打点だけを解析する（打点モードの［打点を解析］。音源を送って打点の仕事を頼む） */
    startOnsets: () => start(true),
    /** 解析中の段階（打点モードの知らせ用）: {stage, step, progress, only, onsets＝打点まで解析するか} か null */
    runInfo: () => (S.run ? { stage: S.run.stage, step: S.run.step || '', progress: S.run.progress || 0, only: !!S.run.only,
      onsets: !!S.run.only || withOnsetsOf(S.run) } : null),
    /** 曲をパートに分ける部品の状態が変わった（onset-pane.js の控え）・入っていなかった部品を入れ終わった（「今の曲の打点の解析を始めますか？」） */
    packChanged, sepInstalled,
    /** メニュー（譜面作り）から: 解析中か・構成の結果があるか・セクションの頭にマーカーを書き出す（帯の「⋯」と同じ） */
    running: () => !!S.run,
    hasStructure: () => !!structure(),
    exportMarkers,
    /** 利用者の操作で新しく曲（音源）を取り込んだ（editor-app.js から）: 条件が合えば「曲を解析しますか？」を出す */
    songLoaded,
    /** プロジェクトへ保存する中身（結果が無ければ undefined＝キーごと書かない）。made＝この結果からクリップを作った（作っていなければキーごと無し＝以前の版と同じ中身） */
    save() {
      const d = S.data; if (!d) return undefined;
      const o = { v: 1, tempo: d.tempo || null, structure: d.structure || null, names: { ...(d.names || {}) }, grid: d.grid || null };
      if (d.made && d.structure) o.made = true;
      return o;
    },
    /** プロジェクト（ファイル由来）・履歴から戻す。解析中の作業はそのまま */
    load(raw) {
      if (!raw || typeof raw !== 'object') { S.data = null; return; }
      const structure = cleanStructure(raw.structure), tempo = cleanTempo(raw.tempo);
      S.data = (structure || tempo) ? { v: 1, tempo, structure, names: cleanNames(raw.names, structure), grid: cleanGrid(raw.grid) } : null;
      if (S.data && structure && raw.made === true) S.data.made = true;   // ファイル由来なので真偽値の true だけ受け付ける
    },
    /** この結果からクリップを作ったか（溝のボタンを暗くする印）。editor-app.js の anaMakeClips が作った後に true、
     *  全難易度の履歴 'diffs' が控え・戻す（クリップを作る操作の Ctrl+Z で印も戻る）。結果が無ければ何もしない */
    made() { return !!(S.data && S.data.structure && S.data.made); },
    setMade(on) { const d = S.data; if (!d || !d.structure) return; if (on) d.made = true; else delete d.made; },
    /** 新規・開く: 結果を消し、解析中ならやめる（取り込んだ曲について聞く画面・その待ちもやめる） */
    reset() { cancel(true); S.data = null; S.hover = null; S.done = null; stopAskWait(); if (S.ask) S.ask.close('later'); stopGuide();
      stopOaWait(); if (OA.dlg) OA.dlg.close('later'); },
    /** 未保存の判定（projSig）に入れる文字列 */
    sig() { const v = this.save(); return v ? JSON.stringify(v) : undefined; },
    /** 帯のセクション（表示している名前・番号・拍・サビの候補） */
    sections() { const st = structure(); return st ? st.sections.map(s => ({ start: s.start, end: s.end, label: s.label, name: dispName(s), chorus: s.chorus, count: s.count })) : []; },
    /** 解析からクリップを作る（editor-app.js の anaMakeClips）の材料。結果が無ければ null。
     *  各区間 {start,end,key:番号/グループ, name:クリップ名（「Aメロ S3」＝表示している名前＋番号／細かい区切りは「C」）, color:帯の色, order:番号の順}。
     *  拍が負・前の区間と重なる区間（ファイル由来のおかしな値）は飛ばす（同じレーンにクリップを重ねないため）。stale＝目盛りが解析した時と違う */
    clipSource() {
      const st = structure(); if (!st) return null;
      const so = secOrder(), go = segOrder();
      const tidy = list => { const out = []; let end = 0;
        for (const it of list) { const s = Math.max(0, it.start); if (it.end <= s + 1e-6 || s < end - 1e-6) continue; out.push({ ...it, start: s }); end = it.end; }
        return out; };
      return {
        stale: isStale(),
        sections: tidy(st.sections.map(s => { const n = dispName(s);
          return { start: s.start, end: s.end, key: s.label, name: (n ? n + ' ' : '') + s.label, color: colorOf(so, s.label, SPAL), order: Math.max(0, so.indexOf(s.label)) }; })),
        segments: tidy(st.segments.map(s => ({ start: s.start, end: s.end, key: s.group, name: s.group, color: colorOf(go, s.group, PAL), order: Math.max(0, go.indexOf(s.group)) }))),
      };
    },
    /** 開発用の読み取り（tests）。値の複製だけを返す */
    dbg() {
      const st = structure();
      return JSON.parse(JSON.stringify({
        shown: !!S.shown, startBtn: !!S.startShown, stale: isStale(), dialog: !!S.dlg,
        ask: !!S.ask, askWait: !!S.askWait, askOn: askOn(), apiOff: S.apiOff,
        onsetAsk: !!OA.dlg, onsetAskWait: !!OA.wait, done: !!(msgEl && msgEl.classList.contains('done') && msgEl.style.display !== 'none'),
        guide: !!G.dlg, guideWait: !!G.wait, guideOn: guideOn(),
        clipsBtn: { shown: !!(actEl && actEl.classList.contains('on')), stale: !!(clipsBtn && clipsBtn.classList.contains('stale')), glow: !!(clipsBtn && clipsBtn.classList.contains('glow')),
          made: !!(clipsBtn && clipsBtn.classList.contains('made')) },
        running: S.run ? { stage: S.run.stage, progress: S.run.progress, step: S.run.step || '', only: !!S.run.only } : null,
        msg: msgEl && msgEl.style.display !== 'none' ? msgEl.textContent : '',
        title: cv.title, data: this.save() || null,
        labels: st ? st.sections.map(s => secTexts(s)[0]) : [], groups: st ? st.segments.map(s => s.group) : [],
        canvasH: H, specH: (document.getElementById('speccv') || {}).clientHeight || 0,
      }));
    },
    /** 帯の拍 beat の x と各段の中央の y（ページ座標px） */
    screen(beat) {
      const r = cv.getBoundingClientRect(), X = beatX(S.win);
      return { x: r.left + X(beat), left: r.left, top: r.top, w: r.width, h: r.height, gut: GUT,
        sec: r.top + (SEC_Y[0] + SEC_Y[1]) / 2, seg: r.top + (SEG_Y[0] + SEG_Y[1]) / 2 };
    },
  };
}
