// 曲をパートに分ける部品（PyTorch＋Demucs＋学習済みの重み）を入れる画面（「打点で置く補助」・2026-12-13）。#dirtyDlg の様式・見た目は css/sep-install.css。
// 裏側は serve.py の /__separator/*（song_analysis/sep_pack.py・入れる道具は separator/sep_install.py＝MIT）。仕様は docs/開発メモ/打点.md「部品を入れる画面」。
//
// 段（data-phase）: loading（状態を読んでいる）→ choose（入れる前・種類を選ぶ・止めた／失敗した後の「続きから」・種類を変える）／
//   installing（段・進み具合・取り消し）／installed（種類・版・大きさ・GPU で動くか・警告・消す・種類を変える・おすすめの更新）／removing（消し終わるまで待つ）／fail（状態を読めない）。
// JS から送るのは種類（cpu・gpu）だけ（URL・場所・取る物の名前は送らない＝serve.py と sep_install.py の一覧に固定）。
// PC から読んだ字（GPU の名前・ドライバーの版・置き場の道・取っているファイルの名前・エラーの記録の文）は全部 textContent で出す（innerHTML を使わない）。
// 閉じても入れる仕事は裏で続く（この画面が状態を読み続け、終わったら知らせる）。
// ANP（Auto Note Plotter）と共通の部品（2026-12-13）: 使っているのが ANP の場所の部品なら、そう出す（状態の shared・anpUses）。消す・入れ替えは ANP にも効く旨を出し、
// ほかのアプリが使っている間（busy.other）・ほかの場所にも同じ部品がある時（others）も出す。場所・アプリはサーバーが決めた物を表示するだけ（JS から送らない）。

const POLL_MS = 700;          // 入れている間に状態を読む間隔（開いている時）
const WATCH_MS = 1500;        // 閉じた後も入れている間は読み続ける間隔（終わったら知らせる）
const STAGE = {   // 入れる段（job.stage）→ [訳のキー, 日本語]
  python: ['sep.st.python', 'Python を準備しています'],
  download: ['sep.st.download', '部品をダウンロードしています（PyTorch・Demucs ほか）'],
  hash: ['sep.st.hash', 'ダウンロードした部品が壊れていないか確かめています'],
  pip: ['sep.st.pip', '部品を展開してインストールしています'],
  weights: ['sep.st.weights', '学習済みの重みをダウンロードしています（htdemucs_ft）'],
  verify: ['sep.st.verify', 'インストールした部品を試しに動かしています'],
  done: ['sep.st.done', 'インストールが終わりました'],
};
const VAR = {   // 入れた・入れかけの種類（状態の variant）→ [訳のキー, 日本語]
  cpu: ['sep.v.cpu', 'CPU 版'],
  cu128: ['sep.v.cu128', 'GPU 版（NVIDIA・CUDA 12.8）'],
  cu126: ['sep.v.cu126', 'GPU 版（NVIDIA・CUDA 12.6・古い GPU・古いドライバー向け）'],
};
const GPU_WHY = {   // GPU の見分けの理由（gpu.reason）→ [訳のキー, 日本語]。{name}・{mem}・{driver}・{cuda} は PC から読んだ字
  none: ['sep.gpu.none', 'NVIDIA の GPU が見つかりません → CPU 版（4 分の曲で 5〜10 分ほどかかります）'],
  lowMem: ['sep.gpu.lowMem', '{name} は GPU のメモリが少ない（{mem} GB・3 GB 以上が要る）→ CPU 版'],
  old: ['sep.gpu.old', '{name} は古くて PyTorch の GPU 版が対応していません → CPU 版'],
  noDriver: ['sep.gpu.noDriver', '{name} のドライバーの版が分かりません → CPU 版（ドライバーを入れ直すと GPU 版を使えます）'],
  cu128: ['sep.gpu.cu128', '{name} で分けます（4 分の曲で 1 分ほど）'],
  cu126gen: ['sep.gpu.cu126gen', '{name} は CUDA 12.8 版が対応していない世代です → CUDA 12.6 版'],
  cu126drv: ['sep.gpu.cu126drv', '{name} のドライバー（{driver}・CUDA {cuda} まで）は CUDA 12.8 に足りません → CUDA 12.6 版（ドライバーを新しくすると 12.8 版も使えます）'],
  oldDriver: ['sep.gpu.oldDriver', '{name} のドライバー（{driver}・CUDA {cuda} まで）が古い → CPU 版（NVIDIA のドライバーを新しくすると GPU 版を使えます）'],
};
const MISS = {   // 使えない訳（状態の missing）→ [訳のキー, 日本語]
  notYet: ['sep.miss.notYet', 'まだインストールしていません'],
  halfway: ['sep.miss.halfway', 'インストールが途中で止まっています（［続きからインストール］で、済んだ所から続けます）'],
  format: ['sep.miss.format', 'NLM が新しくなり、部品の作りが変わりました（インストールし直してください）'],
  python: ['sep.miss.python', 'NLM が新しくなり、部品用の Python の版が変わりました（インストールし直してください）'],
  noPython: ['sep.miss.noPython', '部品用の Python がありません（インストールし直してください）'],
  variant: ['sep.miss.variant', '入れた部品の種類が分かりません（インストールし直してください）'],
  lost: ['sep.miss.lost', '部品のファイルが消えています（ウイルス対策ソフトが消した等。インストールし直すと、消えた物を取り直します）'],
  parts: ['sep.miss.parts', '部品が足りません（インストールし直すと、足りない物だけ取ります）'],
  older: ['sep.miss.older', 'この NLM には古すぎる版の部品があります（インストールし直してください）'],
  ng: ['sep.miss.ng', '使ってはいけない版の部品が入っています（インストールし直してください）'],
  modelVer: ['sep.miss.modelVer', 'NLM が新しくなり、学習済みの重みの版が変わりました（インストールし直してください）'],
  model: ['sep.miss.model', '学習済みの重みが足りません（インストールし直してください）'],
  ref: ['sep.miss.ref', '学習済みの重みの印（refs/main）がありません（インストールし直してください）'],
  appUpdate: ['sep.miss.appUpdate', 'この版の NLM が入れる部品に、使ってはいけない版があります（NLM を更新してください）'],
};
const WARN = {   // 入れた部品の警告（状態の warnings）
  noGpu: ['sep.w.noGpu', 'GPU 版を入れましたが、グラフィックボードを使えません（ドライバーが古い・対応していない等）。CPU で動きます（遅い）。NVIDIA のドライバーを新しくするか、CPU 版に入れ替えてください'],
  torchVer: ['sep.w.torchVer', 'PyTorch の版が、NLM の一覧と違います（インストールし直すと一覧の版になります）'],
};
const ERR = {   // 失敗の種類（{ok:false,error}・job.error）→ [訳のキー, 日本語]。{need}・{free}・{why} は差し込み
  net: ['sep.err.net', 'ネットにつながりませんでした（つながらない・ダウンロード元のエラー・途中で切れた）。つながってから［続きからインストール］を押してください（ダウンロードした所までは残っています）'],
  'net.cert': ['sep.err.net.cert', 'HTTPS の証明書を確かめられませんでした。ウイルス対策ソフトや会社のプロキシが通信を中継している時は、その証明書が Windows の証明書の置き場に入っているかを確かめてください（NLM は証明書の確かめを切りません）'],
  'net.proxy': ['sep.err.net.proxy', 'プロキシの認証が要ります（407）。Windows のプロキシの設定を確かめてください'],
  'net.gone': ['sep.err.net.gone', 'ダウンロード元にファイルがありません（404）。置き場が変わったので、NLM を新しい版に更新してください'],
  'disk-full': ['sep.err.diskFull', '空き容量が足りません（要る量 {need}・空き {free}）。空きを作ってから、もう一度押してください'],
  'path-too-long': ['sep.err.pathLong', '置き場の場所の名前が長すぎます（Windows の上限）。NLM のフォルダごと、もっと短い場所（例 C:\\NLM）へ動かしてください'],
  'hash-mismatch': ['sep.err.hash', 'ダウンロードしたファイルが壊れていました（通信の途中で壊れたか、ダウンロード元のファイルが変わった）。もう一度押してください（続けて起きる時は NLM を更新してください）'],
  cancelled: ['sep.err.cancelled', 'インストールを止めました。［続きからインストール］で、済んだ所から続けます'],
  busy: ['sep.err.busy', 'ほかの作業の途中です（インストール・曲を分ける・消すのどれか）。終わってから、もう一度押してください'],
  'pack-busy': ['sep.err.packBusy', '{app}が部品を使っています（インストール・曲を分ける・消すのどれか）。終わってから、もう一度押してください'],
  'bad-variant': ['sep.err.badVariant', 'その種類は選べません'],
  'no-gpu': ['sep.err.noGpu', 'この PC では GPU 版を使えません（{why}）。CPU 版を選んでください'],
  'python-failed': ['sep.err.python', '部品用の Python を準備できませんでした（動かない・版が違う）'],
  'pip-failed': ['sep.err.pip', '部品のインストールに失敗しました'],
  'verify-failed': ['sep.err.verify', 'インストールした部品を試しに動かせませんでした'],
  'remove-failed': ['sep.err.remove', '消せないファイルがありました（使っている・ウイルス対策ソフトが開いている等）。NLM を開き直してから、もう一度押してください'],
  'bad-request': ['sep.err.badRequest', 'NLM の中の頼み方が違いました（NLM の不具合です）'],
  unavailable: ['sep.err.unavailable', '部品を入れる道具を読み込めませんでした（NLM のファイルが足りない）'],
  network: ['sep.err.network', 'NLM の中のサーバーとつながりませんでした'],
  'no-api': ['sep.err.noApi', 'この NLM では部品を入れられません（部品を入れる口がありません）'],
};
const APP = {   // 部品の置き場のアプリ・使っているアプリ（状態の shared.app・others[].app・busy.other.app）→ [訳のキー, 日本語]
  anp: ['sep.app.anp', 'ANP（Auto Note Plotter）'],
  nlm: ['sep.app.nlm', 'NLM（別の場所）'],
  other: ['sep.app.other', 'ほかのアプリ'],
};
const WHAT = {   // ほかのアプリがしている事（busy.other.what）
  install: ['sep.what.install', 'インストール'],
  remove: ['sep.what.remove', '消す作業'],
  separate: ['sep.what.separate', '曲を分ける作業'],
};
const OTHER_ERR = ['sep.err.other', '思わぬエラーで止まりました（{code}）。もう一度押してください（続けて起きる時は、下の記録を添えて知らせてください）'];

/** バイト → 「約 1.0 GB」の数の所（1000 で割る＝sep_install の大きさと同じ） */
export function fmtBytes(n) {
  n = Number(n) || 0;
  if (n >= 1e9) return (n / 1e9).toFixed(1) + ' GB';
  if (n >= 1e6) return Math.round(n / 1e6) + ' MB';
  return Math.max(0, Math.round(n / 1e3)) + ' KB';
}

export function installSepInstall(api) {
  // onStatus({installed, gpu, installing})＝状態を読むたび（status・install・remove の答え。onset-pane.js が「打点も解析する」の既定のために控える）・
  // onInstalled()＝この画面から始めた、入っていなかった部品のインストールが済んだ（「今の曲の打点の解析を始めますか？」・2026-12-13 利用者と決めた流れ）
  const { t, tf, showErr, showOk, onClose, onStatus, onInstalled } = api;
  // st＝最後に読んだ状態 / phase＝今の段 / sel＝選んだ種類（cpu・gpu）/ change＝入っている時に「種類を変える」を開いている /
  // ask＝消す前の確かめを開いている / reqErr＝頼んだ時の失敗 {code, detail} / note＝済んだ知らせ（消した）/ noSep＝部品が無くて開いた（頭に案内の文）/
  // watch＝この画面から始めた入れる仕事（startedAt・閉じた後も読み続けて、終わったら知らせる）/ stopping＝［止める］を押した
  const S = { bg: null, dlg: null, st: null, phase: 'loading', loadErr: null, sel: null, change: false, ask: false, reqErr: null, noSep: false,
    removing: false, stopping: false, watch: null, timer: null, watchTimer: null, onKey: null, note: '', seq: 0 };

  const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  async function post(act, body) {
    let r;
    try { r = await fetch('__separator/' + act, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-NLM-Request': '1' }, body: JSON.stringify(body || {}) }); }
    catch (_) { throw { code: 'network' }; }
    let j = null; try { j = await r.json(); } catch (_) {}
    if (!j || typeof j !== 'object') throw { code: r.status === 404 ? 'no-api' : 'failed' };
    if (j.ok === false) {
      const code = typeof j.error === 'string' && /^[\w.-]{1,40}$/.test(j.error) ? j.error : 'failed';
      throw { code: code === 'unknown endpoint' || (r.status === 404 && code === 'failed') ? 'no-api' : code, detail: typeof j.detail === 'string' ? j.detail.slice(0, 500) : '' };
    }
    if (onStatus && typeof j.installed === 'boolean') { try { onStatus(brief(j)); } catch (e) { console.warn('部品の状態の控え:', e); } }
    return j;
  }
  /** 状態 → 真偽値だけの要約（GPU の名前など PC から来た字は渡さない） */
  const brief = st => { const on = !!st.installed; return { installed: on, gpu: on && !!(st.pack && st.pack.device === 'gpu'), installing: !!(st.busy && st.busy.installing) }; };
  const num = v => typeof v === 'number' && isFinite(v);
  const vName = v => (VAR[v] ? t(VAR[v][0], VAR[v][1]) : String(v || ''));
  const gpu = () => (S.st && S.st.gpu) || {};
  /** GPU 版の具体の種類（この PC のおすすめが GPU 版の時だけ cu128・cu126。CPU なら null＝GPU 版は選べない） */
  const gpuVar = () => { const r = gpu().recommend; return r === 'cu128' || r === 'cu126' ? r : null; };
  const concrete = sel => (sel === 'gpu' ? gpuVar() : sel === 'cpu' ? 'cpu' : null);
  const asSel = v => (v === 'cpu' ? 'cpu' : v === 'cu128' || v === 'cu126' ? 'gpu' : null);
  function gpuWhy() {
    const g = gpu(), w = GPU_WHY[g.reason];
    if (!w) return t('sep.gpu.unknown', 'GPU を見分けられませんでした → CPU 版');
    return tf(w[0], w[1], { name: g.name || 'GPU', mem: num(g.mem) ? (g.mem / 1024 ** 3).toFixed(1) : '?', driver: g.driver || '?', cuda: g.cuda || '?' });
  }
  const appName = a => { const x = APP[a] || APP.other; return t(x[0], x[1]); };
  const whatName = w => (WHAT[w] ? t(WHAT[w][0], WHAT[w][1]) : '?');
  const otherBusy = () => (S.st && S.st.busy && S.st.busy.other) || null;
  function errText(code, hint) {
    const st = S.st || {}, v = concrete(S.sel) || 'cpu', sz = (st.variants || {})[v] || {};
    const e = ERR[code];
    let s = e ? tf(e[0], e[1], { need: fmtBytes(sz.need), free: fmtBytes(st.free), why: gpuWhy(), app: appName((otherBusy() || {}).app) })
      : tf(OTHER_ERR[0], OTHER_ERR[1], { code: String(code || 'failed').slice(0, 40) });
    if (hint === 'vcredist') s += t('sep.err.vcredist', '（Microsoft の Visual C++ 再頒布可能パッケージ（x64）を入れると直ることがあります）');
    return s;
  }
  const installed = () => !!(S.st && S.st.installed);
  const running = () => !!(S.st && ((S.st.busy && S.st.busy.installing) || (S.st.job && S.st.job.state === 'running')));
  function phaseOf() {
    if (S.removing) return 'removing';
    if (!S.st) return S.loadErr ? 'fail' : 'loading';
    if (running()) return 'installing';
    if (installed() && !S.change) return 'installed';
    return 'choose';
  }
  /** 種類の選びの既定（続きから＞入れかけ・壊れた種類＞種類を変える時は今と違う物＞おすすめ） */
  function defaultSel() {
    const st = S.st || {};
    const ok = s => s === 'cpu' || (s === 'gpu' && !!gpuVar());
    if (S.change) {
      const cur = st.pack && st.pack.variant;
      const rec = gpuVar() || 'cpu';
      if (rec !== cur && ok(asSel(rec))) return asSel(rec);
      return ['cpu', 'gpu'].find(s => ok(s) && concrete(s) !== cur) || null;
    }
    const r = st.resume && asSel(st.resume.variant);
    if (r && ok(r)) return r;
    const p = asSel(st.variant);
    if (p && ok(p)) return p;
    return gpuVar() ? 'gpu' : 'cpu';
  }

  // ---- 状態を読む ----
  async function refresh() {
    const my = ++S.seq;   // 前に頼んだ読み直しが後から届いても、新しい答えを上書きしない
    let st = null, err = null;
    try { st = await post('status'); } catch (e) { err = e; }
    if (my !== S.seq) return;
    if (st) { S.st = st; S.loadErr = null; } else S.loadErr = err;
    if (S.sel == null || !['cpu', 'gpu'].includes(S.sel)) S.sel = S.st ? defaultSel() : null;
    if (S.sel === 'gpu' && S.st && !gpuVar()) S.sel = 'cpu';
  }
  function schedule() {
    clearTimeout(S.timer); S.timer = null;
    if (!S.dlg) return;
    if (S.phase === 'installing') S.timer = setTimeout(tickPoll, POLL_MS);
  }
  async function tickPoll() {
    S.timer = null;
    if (!S.dlg) return;
    const was = S.phase;
    await refresh();
    if (!S.dlg) return;
    const now = phaseOf();
    if (was === 'installing' && now !== 'installing') finished(true);
    if (now === 'installing' && was === 'installing') syncProgress(); else render();
    schedule();
  }
  /** 入れる仕事が終わった（open＝画面を開いている）。この画面から始めた仕事だけ知らせる */
  function finished(open) {
    const w = S.watch; S.watch = null; S.stopping = false;
    if (!w) return;
    const j = S.st && S.st.job;
    if (j && j.state === 'done' && installed()) {
      if (!open) showOk(t('sep.doneToast', '曲をパートに分ける部品をインストールしました（打点の解析を使えます）'));
      if (w.fresh && onInstalled) onInstalled();   // 入っていなかった部品が使えるようになった（更新・種類の入れ替えでは呼ばない）
    }
    else if (j && j.state === 'error' && j.error !== 'cancelled' && !open) showErr(tf('sep.failToast', '曲をパートに分ける部品をインストールできませんでした: {why}', { why: errText(j.error, j.hint) }));
  }
  // 閉じた後も、この画面から始めた仕事が終わるまで読み続ける（終わったら知らせる）
  function startWatch() {
    clearTimeout(S.watchTimer); S.watchTimer = null;
    if (S.dlg || !S.watch) return;
    S.watchTimer = setTimeout(async () => {
      S.watchTimer = null;
      if (S.dlg || !S.watch) return;
      await refresh();
      if (S.dlg) return;   // 開き直した（画面の方で読み続ける）
      if (!running() && S.st) finished(false); else startWatch();
    }, WATCH_MS);
  }

  // ---- 組み立て ----
  function render() {
    const dlg = S.dlg; if (!dlg) return;
    S.phase = phaseOf();
    dlg.dataset.phase = S.phase;
    dlg.dataset.sel = S.sel || '';
    dlg.replaceChildren();
    dlg.appendChild(mk('div', 'siTitle', S.phase === 'installed' ? t('sep.titleIn', '曲をパートに分ける部品（入っています）')
      : S.change ? t('sep.titleChange', '曲をパートに分ける部品の種類を変える') : t('sep.title', '曲をパートに分ける部品（打点の解析）')));
    if (S.noSep && !installed() && S.phase !== 'installing' && S.phase !== 'removing')
      dlg.appendChild(mk('div', 'siLead', t('sep.leadNoSep', '打点を拾うには、曲を歌・ドラム・ベース・その他の 4 つの音に分ける部品が要ります。この PC では、まだ使えません。')));
    const btns = mk('div', 'ddBtns siBtns');
    const btn = (id, key, def, fn, cls) => { const b = mk('button', cls || '', t(key, def)); b.type = 'button'; b.id = id; b.addEventListener('click', fn); return b; };
    const close = btn('siClose', 'sep.close', '閉じる', () => api_.close());
    if (S.phase === 'loading') {
      dlg.appendChild(mk('div', 'siLine', t('sep.loading', '部品の状態を確かめています…')));
      btns.append(close);
    } else if (S.phase === 'fail') {
      dlg.appendChild(mk('div', 'siErr', tf('sep.loadFail', '部品の状態を読めませんでした: {why}', { why: errText(S.loadErr && S.loadErr.code) })));
      btns.append(close);
    } else if (S.phase === 'removing') {
      dlg.appendChild(mk('div', 'siLine', t('sep.removing', '部品を消しています…')));
      const bar = mk('div', 'siBar busy'); bar.appendChild(mk('i')); dlg.appendChild(bar);
      dlg.appendChild(mk('div', 'siNote', t('sep.removingNote', '消し終わるまで数十秒かかることがあります（GPU 版はもっとかかります）。閉じても消す作業は続きます。')));
      btns.append(close);
    } else if (S.phase === 'installing') {
      buildProgress(dlg, btns, close);
    } else if (S.phase === 'installed') {
      buildInstalled(dlg, btns, btn, close);
    } else {
      buildChoose(dlg, btns, btn, close);
    }
    dlg.appendChild(btns);
  }
  // 入れる前・種類を変える・止めた／失敗した後
  function buildChoose(dlg, btns, btn, close) {
    const st = S.st, vs = st.variants || {}, g = gpu();
    if (!S.change) {
      dlg.appendChild(mk('div', 'siLine', t('sep.what1', '打点の解析で、曲を歌・ドラム・ベース・その他の 4 つの音に分けるための部品（PyTorch と Demucs）です。分けた音から、パートごとの打点（ノーツを置くタイミングの候補）を拾います。')));
      dlg.appendChild(mk('div', 'siLine siSub', t('sep.what2', '入れなくても、NLM はこれまでどおり使えます（使えないのは打点の解析だけです）。入れるのは、使いたい人だけで大丈夫です。')));
    } else {
      dlg.appendChild(mk('div', 'siLine', tf('sep.changeLead', '今は{v}が入っています。違う部品だけを取り直して入れ替えます（入れ替えている間は、打点の解析を使えません）。', { v: vName(st.pack && st.pack.variant) })));
      if (st.anpUses) dlg.appendChild(mk('div', 'siShareNote', t('sep.changeShare', '入れ替えると、ANP（Auto Note Plotter）の部品も入れ替わります（ANP と共通の部品です。ANP を閉じてから入れ替えてください）。')));
    }
    if (!S.change) appendShared(dlg);
    // 種類
    dlg.appendChild(mk('div', 'siSec', t('sep.secVar', '種類')));
    const box = mk('div', 'siVars');
    const cur = S.change && st.pack ? st.pack.variant : null;
    for (const s of ['gpu', 'cpu']) {
      const cv = s === 'gpu' ? gpuVar() : 'cpu', sz = vs[cv || 'cu128'] || {};
      const dis = !cv || (cur && cv === cur);
      const lab = mk('label', 'siVar' + (dis ? ' dis' : '') + (S.sel === s ? ' on' : ''));
      const r = mk('input'); r.type = 'radio'; r.name = 'siVar'; r.value = s; r.checked = S.sel === s && !dis; r.disabled = dis;
      r.addEventListener('change', () => { if (r.checked) { S.sel = s; S.reqErr = null; render(); } });
      const main = mk('div', 'siVarMain');
      const head = mk('div', 'siVarHead');
      head.appendChild(mk('b', '', s === 'gpu' ? (cv ? vName(cv) : t('sep.v.gpu', 'GPU 版（NVIDIA）')) : vName('cpu')));
      if (cv && cv === (gpuVar() || 'cpu')) head.appendChild(mk('span', 'siRec', t('sep.rec', 'おすすめ')));
      if (cur && cv === cur) head.appendChild(mk('span', 'siCur', t('sep.cur', '今の種類')));
      main.appendChild(head);
      main.appendChild(mk('div', 'siVarSub', s === 'gpu' ? t('sep.vSubGpu', 'NVIDIA のグラフィックボードで分ける（速い・大きい）') : t('sep.vSubCpu', 'GPU を使わずに分ける（遅い・4 分の曲で 5〜10 分ほど）')));
      if (s === 'gpu' && !cv) main.appendChild(mk('div', 'siVarNo', tf('sep.vNoGpu', 'この PC では使えません: {why}', { why: gpuWhy() })));
      else {
        const v = { dl: fmtBytes(sz.download), inst: fmtBytes(sz.install) };
        main.appendChild(mk('div', 'siVarSz', sz.estimated ? tf('sep.vSizeEst', 'ダウンロード 約 {dl}・インストールした後 約 {inst}（見積もり）', v) : tf('sep.vSize', 'ダウンロード 約 {dl}・インストールした後 約 {inst}', v)));
      }
      lab.append(r, main);
      box.appendChild(lab);
    }
    dlg.appendChild(box);
    // GPU の見分け・空き・置き場
    const info = mk('div', 'siInfo');
    const row = (key, def, val, cls) => { const d = mk('div', 'siRow' + (cls ? ' ' + cls : '')); d.append(mk('span', 'siK', t(key, def)), mk('span', 'siV', val)); info.appendChild(d); return d; };
    row('sep.kGpu', 'この PC の GPU', gpuWhy());
    const cv = concrete(S.sel), sz = (cv && vs[cv]) || {};
    const sp = row('sep.kFree', '置き場の空き', tf('sep.free', '{free}（要る量 約 {need}）', { free: fmtBytes(st.free), need: fmtBytes(sz.need) }));
    if (cv && sz.enough === false) sp.appendChild(mk('div', 'siWarnTxt', t('sep.freeLow', '空きが足りないかもしれません（もう一部が入っていれば、足りる時もあります）。')));
    const dr = row('sep.kDir', '置き場', st.dir || '');
    dr.querySelector('.siV').classList.add('siPath');
    if (st.pathTooLong) dr.appendChild(mk('div', 'siWarnTxt', errText('path-too-long')));
    dlg.appendChild(info);
    // 取る物とライセンス
    const lic = mk('div', 'siLic');
    lic.appendChild(mk('div', '', t('sep.lic1', 'PyTorch・Demucs と学習済みの重み（htdemucs_ft・約 336 MB）は、NLM が配る物ではありません。インストールすると、この PC が公式の置き場（www.python.org・download.pytorch.org・PyPI・Hugging Face）から取り、指紋（SHA-256）を確かめてから入れます。入れた後は、ネットにつながらなくても動きます。')));
    lic.appendChild(mk('div', '', t('sep.lic2', '学習済みの重みのライセンスははっきりしません（Demucs の作者の説明では、研究用に限るデータも使って学習した物）。NLM の GPLv3 の対象外です。')));
    const nb = btn('siNotices', 'sep.notices', 'ライセンスの説明を開く（第三者のライセンスの第4部）', openNotices, 'siLink');
    lic.appendChild(nb);
    dlg.appendChild(lic);
    // 続きから・使えない訳・失敗
    if (st.resume && !S.change) {
      const r = st.resume;
      dlg.appendChild(mk('div', 'siResume', num(r.total) && r.total > 0
        ? tf('sep.resume', '途中までインストールしてあります（{v}・ダウンロード {done} / {total}）。［続きからインストール］で、済んだ所から続けます。', { v: vName(r.variant), done: fmtBytes(r.downloaded), total: fmtBytes(r.total) })
        : tf('sep.resume0', '途中までインストールしてあります（{v}）。［続きからインストール］で、済んだ所から続けます。', { v: vName(r.variant) })));
    }
    const miss = (st.missing || []).filter(k => k !== 'notYet' && k !== 'halfway' && MISS[k]);
    if (!S.change && miss.length) {
      const m = mk('div', 'siMiss');
      m.appendChild(mk('div', 'siMissHead', t('sep.missHead', '入っている部品は、今のままでは使えません:')));
      const ul = mk('ul'); for (const k of miss) ul.appendChild(mk('li', '', t(MISS[k][0], MISS[k][1]))); m.appendChild(ul);
      dlg.appendChild(m);
    }
    if (!S.change) appendDup(dlg);
    if (S.note) dlg.appendChild(mk('div', 'siNoteBox', S.note));
    appendError(dlg);
    // ボタン
    const c = concrete(S.sel);
    let label = ['sep.install', 'インストール'];
    if (S.change) label = ['sep.switch', 'この種類に入れ替える'];
    else if (st.resume && c === st.resume.variant) label = ['sep.resumeBtn', '続きからインストール'];
    else if (st.pack && c === st.pack.variant) label = ['sep.reinstall', 'インストールし直す'];
    const go = btn('siInstall', label[0], label[1], () => install(S.sel), 'pri');
    go.disabled = !c || !!(S.change && st.pack && c === st.pack.variant);
    const hasAny = !!(st.resume || st.pack || st.variant);
    if (S.change) btns.append(btn('siBack', 'sep.back', '戻る', () => { S.change = false; S.reqErr = null; S.sel = defaultSel(); render(); }));
    else if (hasAny) btns.append(btn('siRemove', 'sep.removeHalf', '取ってある物を消す', () => { S.ask = true; render(); }));
    btns.append(mk('span', 'siSp'), close, go);
    if (S.ask) appendAsk(dlg);
  }
  // 入っている時
  function buildInstalled(dlg, btns, btn, close) {
    const st = S.st, p = st.pack || {};
    dlg.appendChild(mk('div', 'siOk', t('sep.okLine', '入っています。打点の解析（曲をパートに分けて打点を拾う）で使えます。')));
    appendShared(dlg);
    const info = mk('div', 'siInfo');
    const row = (key, def, val) => { const d = mk('div', 'siRow'); d.append(mk('span', 'siK', t(key, def)), mk('span', 'siV', val)); info.appendChild(d); return d; };
    row('sep.kVar', '種類', vName(p.variant));
    row('sep.kDevice', '動く所', p.device === 'gpu' ? tf('sep.devGpu', 'GPU（{name}）', { name: p.gpuName || gpu().name || 'GPU' }) : t('sep.devCpu', 'CPU（GPU は使いません）'));
    row('sep.kVer', '版', tf('sep.vers', 'PyTorch {torch}・Demucs {demucs}・重み {model}・Python {python}', { torch: p.torch || '?', demucs: p.demucs || '?', model: p.model || '?', python: p.python || '?' }));
    if (num(p.size)) row('sep.kSize', '大きさ', fmtBytes(p.size));
    if (p.installedAt) row('sep.kAt', 'インストールした日時', String(p.installedAt).replace('T', ' ').slice(0, 16));   // sep_install の _now（2026-12-13T12:00:00）
    row('sep.kDir', '置き場', st.dir || '').querySelector('.siV').classList.add('siPath');
    dlg.appendChild(info);
    for (const w of st.warnings || []) if (WARN[w]) dlg.appendChild(mk('div', 'siWarn', t(WARN[w][0], WARN[w][1])));
    if (st.stage === 'recommended') {
      const u = mk('div', 'siUpd');
      u.appendChild(mk('div', 'siUpdHead', num(st.updateBytes) && st.updateBytes > 0
        ? tf('sep.updHead', 'おすすめの更新があります（今のままでも使えます・ダウンロード 約 {size}）', { size: fmtBytes(st.updateBytes) })
        : t('sep.updHead0', 'おすすめの更新があります（今のままでも使えます）')));
      const ul = mk('ul');
      for (const c of (st.changes || []).slice(0, 12)) ul.appendChild(mk('li', '', tf('sep.updItem', '{name}: {have} → {want}', { name: c.name || '?', have: c.have || '—', want: c.want || '?' })));
      u.appendChild(ul);
      dlg.appendChild(u);
    }
    appendDup(dlg);
    appendError(dlg);
    btns.append(btn('siRemove', 'sep.remove', '消す', () => { S.ask = true; render(); }),
      btn('siChange', 'sep.change', '種類を変える', () => { S.change = true; S.reqErr = null; S.ask = false; S.sel = defaultSel(); render(); }));
    btns.append(mk('span', 'siSp'), close);
    if (st.stage === 'recommended') btns.append(btn('siUpdate', 'sep.update', '更新する', () => install(asSel(p.variant) || 'cpu'), 'pri'));
    if (S.ask) appendAsk(dlg);
  }
  function appendAsk(dlg) {
    const st = S.st || {}, p = st.pack;
    const a = mk('div', 'siAsk');
    const fb = !st.shared && (st.others || [])[0];   // NLM の部品を消した後は、ほかの場所の部品を使う
    a.appendChild(mk('div', '', p && installed()
      ? (fb ? tf('sep.askRemoveFb', '部品を消しますか？（約 {size}。消した後は、{app}の部品を使います。分けた音・拾った打点の控えは消しません）', { size: fmtBytes(p.size), app: appName(fb.app) })
        : tf('sep.askRemove', '部品を消しますか？（約 {size}。消した後は打点の解析を使えません。もう一度使う時はダウンロードし直します。分けた音・拾った打点の控えは消しません）', { size: fmtBytes(p.size) }))
      : t('sep.askRemoveHalf', 'インストールの途中で取ってある物を消しますか？（もう一度インストールする時は、頭からダウンロードし直します）')));
    if (st.anpUses) a.appendChild(mk('div', 'siAskShare', t('sep.askShare', 'ANP（Auto Note Plotter）でも使っている部品です。消すと ANP でも使えなくなります（ANP を閉じてから消してください）。')));
    const row = mk('div', 'siAskRow');
    const no = mk('button', '', t('sep.askNo', 'やめる')); no.type = 'button'; no.id = 'siRemoveNo'; no.addEventListener('click', () => { S.ask = false; render(); });
    const yes = mk('button', 'danger', t('sep.askYes', '消す')); yes.type = 'button'; yes.id = 'siRemoveYes'; yes.addEventListener('click', remove);
    row.append(no, yes); a.appendChild(row);
    dlg.appendChild(a);
  }
  /** どのアプリの場所の部品か・ANP と共通か・ほかのアプリが今使っているか（入っている時・入れる前） */
  function appendShared(dlg) {
    const st = S.st || {};
    if (st.shared) dlg.appendChild(mk('div', 'siShared', tf('sep.sharedIn', '{app}で入れた部品を使っています（NLM には別に入れていません）。', { app: appName(st.shared.app) })));
    if (st.anpUses) dlg.appendChild(mk('div', 'siShareNote', t('sep.shareNote', 'この部品は ANP（Auto Note Plotter）と共通です。更新・種類の入れ替え・消すは ANP にも効きます（ANP を閉じてから行ってください）。')));
    const o = otherBusy();
    if (o) dlg.appendChild(mk('div', 'siOther', tf('sep.otherBusy', '今は{app}が部品を使っています（{what}）。終わるまで、インストール・更新・入れ替え・消すはできません。', { app: appName(o.app), what: whatName(o.what) })));
  }
  /** ほかの場所にも同じ部品がある（使っていない方を消すと空く） */
  function appendDup(dlg) {
    const st = S.st || {}, list = (st.others || []).slice(0, 4);
    if (!list.length) return;
    const box = mk('div', 'siDup');
    box.appendChild(mk('div', 'siDupHead', t('sep.dupHead', 'ほかの場所にも、同じ部品があります:')));
    const ul = mk('ul');
    for (const o of list) ul.appendChild(mk('li', '', tf('sep.dupItem', '{app}: 約 {size}・{dir}', { app: o.mine ? t('sep.app.mine', 'この NLM') : appName(o.app), size: num(o.size) ? fmtBytes(o.size) : '?', dir: String(o.dir || '') })));
    box.appendChild(ul);
    box.appendChild(mk('div', 'siDupHint', st.shared ? t('sep.dupHint', '使っていない方を消すと、その分の空きが増えます。')
      : installed() ? t('sep.dupHintOwn', 'この NLM の部品を消すと、NLM はほかの場所の部品を使います（その分の空きが増えます）。')
        : t('sep.dupHintHalf', '［取ってある物を消す］と、NLM はほかの場所の部品を使います（インストールし直さなくて済みます）。')));
    dlg.appendChild(box);
  }
  /** 頼んだ時の失敗・最後の入れる仕事の失敗（止めた時は灰色の案内） */
  function appendError(dlg) {
    const j = S.st && S.st.job;
    const e = S.reqErr || (j && j.state === 'error' ? { code: j.error, detail: j.detail, hint: j.hint } : null);
    if (!e) return;
    const box = mk('div', e.code === 'cancelled' ? 'siNoteBox' : 'siErr');
    box.appendChild(mk('div', '', errText(e.code, e.hint)));
    if (e.detail && e.code !== 'cancelled') {
      const d = mk('details', 'siDetail'); d.appendChild(mk('summary', '', t('sep.detail', '記録用の詳しい文（英語）')));
      const pre = mk('pre'); pre.textContent = String(e.detail).slice(0, 500); d.appendChild(pre); box.appendChild(d);
    }
    dlg.appendChild(box);
  }
  // 入れている間（段・進み具合・取り消し）。読み直すたびに作り直さず、文とバーの幅だけを書き換える（syncProgress）
  function buildProgress(dlg, btns, close) {
    const v = S.st.job && S.st.job.variant;
    dlg.appendChild(mk('div', 'siLine', tf('sep.installing', '{v}をインストールしています。', { v: vName(v) })));
    const pr = mk('div', 'siProg');
    pr.append(mk('div', 'siStage'), (() => { const b = mk('div', 'siBar'); b.appendChild(mk('i')); return b; })(), mk('div', 'siNums'), mk('div', 'siFile'));
    dlg.appendChild(pr);
    dlg.appendChild(mk('div', 'siNote', t('sep.bgNote', '閉じても、インストールは裏で続きます（終わったら知らせます）。止めた時は、次に［続きからインストール］で済んだ所から続けます。')));
    const stop = mk('button', '', S.stopping ? t('sep.stopping', '止めています…') : t('sep.stop', '止める')); stop.type = 'button'; stop.id = 'siCancel'; stop.disabled = S.stopping;
    stop.addEventListener('click', cancel);
    btns.append(stop, mk('span', 'siSp'), close);
    syncProgress();
  }
  function syncProgress() {
    const dlg = S.dlg, j = S.st && S.st.job; if (!dlg || !j) return;
    const q = c => dlg.querySelector('.' + c);
    const st = STAGE[j.stage];
    const stage = st ? t(st[0], st[1]) : String(j.stage || '');
    const s1 = q('siStage'), s2 = q('siNums'), s3 = q('siFile'), bar = dlg.querySelector('.siBar i');
    const txt = tf('sep.stepOf', '段 {n} / {m}: {stage}', { n: num(j.step) ? j.step : '?', m: num(j.steps) ? j.steps : 6, stage });
    if (s1 && s1.textContent !== txt) s1.textContent = txt;
    const pct = Math.max(0, Math.min(100, Math.floor((num(j.progress) ? j.progress : 0) * 100)));
    const n = num(j.total) && j.total > 0 ? tf('sep.numsBytes', '全体 {p}%・この段 {done} / {total}', { p: pct, done: fmtBytes(j.done), total: fmtBytes(j.total) }) : tf('sep.nums', '全体 {p}%', { p: pct });
    if (s2 && s2.textContent !== n) s2.textContent = n;
    const f = typeof j.file === 'string' ? j.file : '';
    if (s3 && s3.textContent !== f) s3.textContent = f;
    if (bar) bar.style.width = pct + '%';
    dlg.dataset.progress = String(pct);
    dlg.dataset.stage = String(j.stage || '');
  }
  // ---- 操作 ----
  async function install(sel) {
    if (!sel) return;
    S.reqErr = null; S.ask = false; S.note = '';
    const fresh = !installed();   // 入っていない所へ入れる（済んだら onInstalled）。入っている時の更新・種類の入れ替えは false
    try {
      const st = await post('install', { variant: sel });
      S.seq++; S.st = st; S.change = false; S.watch = { at: Date.now(), fresh }; S.stopping = false;
      if (!running()) finished(!!S.dlg);   // すぐ終わった（もう入っていた等）
    } catch (e) {
      S.reqErr = { code: (e && e.code) || 'failed', detail: (e && e.detail) || '' };
      await refresh();
    }
    if (S.dlg) { render(); schedule(); } else startWatch();
  }
  async function cancel() {
    S.stopping = true;
    const b = S.dlg && S.dlg.querySelector('#siCancel'); if (b) { b.disabled = true; b.textContent = t('sep.stopping', '止めています…'); }
    try { await post('cancel'); } catch (e) { S.stopping = false; S.reqErr = { code: (e && e.code) || 'failed' }; if (S.dlg) render(); }
  }
  async function remove() {
    S.ask = false; S.reqErr = null; S.note = ''; S.removing = true;
    render();
    try {
      const st = await post('remove'); S.seq++; S.st = st; S.removing = false; S.change = false; S.sel = defaultSel();
      if (S.dlg) S.note = t('sep.removed', '部品を消しました。'); else showOk(t('sep.removedToast', '曲をパートに分ける部品を消しました'));
    }
    catch (e) { S.removing = false; S.reqErr = { code: (e && e.code) || 'failed', detail: (e && e.detail) || '' }; await refresh(); if (!S.dlg) showErr(errText(S.reqErr.code)); }
    if (S.dlg) { render(); schedule(); }
  }
  async function openNotices() {
    try {
      const r = await fetch('__help/openFile', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-NLM-Request': '1' }, body: JSON.stringify({ name: 'notices' }) });
      const j = await r.json(); if (!j || !j.ok) throw 0;
    } catch (_) { showErr(t('sep.noticesFail', 'ライセンスの説明（THIRD_PARTY_NOTICES.txt）を開けませんでした')); }
  }

  // ---- 開く・閉じる ----
  async function open(opts) {
    if (S.dlg) return;
    S.noSep = !!(opts && opts.noSep); S.change = false; S.ask = false; S.reqErr = null; S.note = ''; S.sel = null; S.loadErr = null;
    S.st = null; S.seq++;   // 前に開いた時の状態は出さない（読み直すまで「確かめています…」）
    clearTimeout(S.watchTimer); S.watchTimer = null;
    const bg = S.bg = mk('div'); bg.id = 'dirtyDlgBg';
    const dlg = S.dlg = mk('div', 'sepInst'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'sepInstall'; bg.appendChild(dlg);
    // 解析の途中に急に出ることがある＝Enter・Space ではボタンを押さない（テンポの確認と同じ）。Esc＝消す前の確かめを閉じる→画面を閉じる。裏のショートカットを発火させない
    S.onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); if (S.ask) { S.ask = false; render(); } else api_.close(); return; }
      if (e.key === 'Enter' || (e.key === ' ' && !(e.target && e.target.type === 'radio'))) e.preventDefault();
      e.stopPropagation();
    };
    addEventListener('keydown', S.onKey, true);
    document.body.appendChild(bg);
    render();
    await refresh();
    if (S.dlg !== dlg) return;
    if (running() && !S.watch) S.watch = { at: Date.now(), seen: true, fresh: !installed() };   // 前に開いた時に始めた仕事（閉じた後も知らせる）
    render(); schedule();
  }
  function close() {
    if (!S.dlg) return;
    if (S.onKey) removeEventListener('keydown', S.onKey, true);
    S.onKey = null;
    clearTimeout(S.timer); S.timer = null;
    if (S.bg) S.bg.remove();
    S.bg = S.dlg = null; S.ask = false;
    if (onClose) onClose();
    if (S.watch && running()) startWatch();
  }
  /** 入れている途中か（打点の仕事を頼む前に確かめる。読めなければ false＝今までどおり頼む） */
  async function installing() {
    try { const st = await post('status'); return !!(st.busy && st.busy.installing); } catch (_) { return false; }
  }
  /** 「曲を解析しますか？」の時間の目安・「打点も解析する」の既定・空の打点モード用（2026-12-13）: {installed: 使えるか, gpu: GPU で動くか（verify で CUDA が使えた）,
   *  installing: 入れている途中か}。読めなければ null。返すのは真偽値だけ（GPU の名前など PC から来た字は渡さない） */
  async function packInfo() {
    try { return brief(await post('status')); } catch (_) { return null; }
  }
  const api_ = { open, close, installing, packInfo, isOpen: () => !!S.dlg,
    /** 開発用の読み取り（tests）。値の複製だけ */
    state: () => JSON.parse(JSON.stringify({ open: !!S.dlg, phase: S.dlg ? S.phase : null, sel: S.sel, change: S.change, ask: S.ask, watch: !!S.watch, noSep: S.noSep })) };
  return api_;
}
