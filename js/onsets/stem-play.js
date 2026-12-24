// パートの音を聞く（打点モードの溝の 🎧＝ソロ・2026-12-13）。仕様と経緯は docs/開発メモ/打点.md「パートの音を聞く」。
//
// 曲をパートに分けた音（歌・ドラム・ベース・その他＝打点の解析が控えた分けた音・serve.py の /__analysis/stems・stem）を、押したパートだけ遅れて読み、
// 本編の再生（editor-app.js の play()・schedSongSrcs）の音の源をそれに差し替える。複数押せば混ぜて鳴らし、全部外せば全部の音（元の曲）に戻る。
// - 差し替えるのは鳴らす AudioBuffer だけ＝区間の表（Music の配置・切り貼り・トリム・無音追加）・曲の音量補正（songGain）・ミュージック音量は全部の音と同じに効く。
//   分けた音は元の音源と同じ秒の並び（Demucs は 44.1kHz で書く。decodeAudioData が AudioContext の速さへ直す＝秒で合う）。
// - 書き出す song.egg・波形・スペクトログラム・試聴ノード（Info の試聴）・音量の自動調整は全部の音のまま（ここは本編の再生だけ）。REPLAY とつないでいる間は
//   今までどおり鳴らさない（play() が先に抜ける）。
// - 読み込み中は今の音のまま鳴らし、読めたら差し替える（再生中なら今の位置から・editor-app.js の stemSwap）。
// - 状態は保存しない（プロジェクト・projSig・履歴に入れない）。新規・開く（reset）・曲の差し替え（今の AudioBuffer が変わった）で外す。
// - 分けた音が無い（片付けで消えた・別の PC で開いた）時は「もう一度分ける」の画面（/__analysis/separate＝分けるだけ・打点は拾い直さない）。
//   部品が無ければ部品を入れる画面（onset-pane.js の openSepInstall）。
// - 消し忘れないように、ソロの間は Music の行（溝のすぐ右）と再生のツールバーに「🎧 歌だけ」等の札を出す。札を押すと全部の音に戻る。
// JS から送るのは音源の id（今の曲の中身の SHA-256）とパートの名前だけ（場所は送らない・serve.py が控えから決める）。

export const STEM_PARTS = ['vocal', 'drums', 'bass', 'other'];   // 打点モードのライン（onset-data.js の LINES と同じ並び）
const STEM_OF = { vocal: 'vocals', drums: 'drums', bass: 'bass', other: 'other' };   // ライン → 分けた音の名前（song_analysis/stems.py の STEMS）
const LINE_JA = { vocal: '歌', drums: 'ドラム', bass: 'ベース', other: 'その他' };
const KEEP_MS = 120000;   // 外したパートの音を覚えておく時間（すぐ押し直しても読み直さない。その後は手放す＝3 分の曲で 1 パート約 60MB）
const POLL_MS = 500;      // 分け直しの進み具合を読む間隔
const PACK_WAIT_MS = 2000;   // 「もう一度分ける」の画面の時間の目安のために部品の状態を待つ長さ（返らなければ両方の目安）
const ERR_JA = {          // エラーの種類 → 文（曲の解析と同じ種類は ana.err.* の訳を使う）
  'separate-failed': '曲をパートに分けられませんでした（分ける部品が失敗しました）',
  'ffmpeg-not-found': 'この形式の音源の解析には ffmpeg が要ります。"winget install Gyan.FFmpeg" でインストールし、NLMを起動し直してから、もう一度［曲を解析］を押してください',
  busy: '別の解析が実行中です。終わってからもう一度押してください',
  unavailable: 'この版では解析を使えません（解析の部品を読み込めませんでした）',
  'too-large': '音源のファイルが大きすぎて解析できません',
};
const CANCELLED = { stemCode: 'cancelled' };
const err = code => ({ stemCode: code });
const okCode = c => (typeof c === 'string' && /^[\w-]{1,40}$/.test(c) ? c : '');
const sleep = ms => new Promise(r => setTimeout(r, ms));

/**
 * D: {t, tf, showErr, showOk, stat, decode(arrayBuffer)→Promise<AudioBuffer>, audioBuf()→今の曲の AudioBuffer か null,
 *     songFile()→Promise<File 風 {name, arrayBuffer()} か null>, swap()→再生中なら今の位置から源を差し替える（editor-app.js の stemSwap）,
 *     sepBusy()→Promise<部品をインストールしている途中か>, sepPack()→Promise<{installed, gpu} か null>, openSepInstall()→部品を入れる画面, onSplit()→もう一度分け終わった}
 */
export function installStemPlay(D) {
  const { t, tf } = D;
  // want＝選んだパート（STEM_PARTS の並び）/ active＝今鳴らしているパート（null＝全部の音。want のうち読めた物）/ bufs＝パート→{buf, off: 外した時刻・0＝使っている}/
  // loading＝パート→読み込み中の Promise / forBuf＝選び始めた時の曲の AudioBuffer（変わったら外す）/ aid・aidFor＝今の曲の音源の id とその AudioBuffer /
  // parts・partsFor＝分けた音の {名前: 大きさ}（/__analysis/stems の答え）とその id / split＝分け直し / seq＝reset のたびに増やす（途中の答えを捨てる）
  const S = { want: [], active: null, bufs: new Map(), loading: new Map(), forBuf: null, aid: null, aidFor: null, parts: null, partsFor: null,
    split: null, seq: 0, dlg: null, label: null, loadMs: {}, bytes: {}, lastErr: '' };

  // ---- 通信（すべて POST・X-NLM-Request。合言葉は settings-mirror.js が自動で付ける） ----
  async function post(act, body, raw) {
    let r;
    try {
      r = await fetch('__analysis/' + act, { method: 'POST',
        headers: raw ? { 'X-NLM-Request': '1', 'Content-Type': 'application/octet-stream' } : { 'X-NLM-Request': '1', 'Content-Type': 'application/json' },
        body: raw ? body : JSON.stringify(body || {}) });
    } catch (_) { throw err('network'); }
    let j = null;
    try { j = await r.json(); } catch (_) {}
    if (r.status === 404 && (!j || j.error === 'unknown endpoint')) throw err('no-api');
    if (!j || !j.ok) throw err(okCode(j && j.error) || (r.ok ? 'failed' : 'http-' + r.status));
    return j;
  }
  /** 1 パートの分けた音を読む（FLAC・WAV のまま届く → decodeAudioData） */
  async function fetchStem(aid, part) {
    let r;
    try {
      r = await fetch('__analysis/stem', { method: 'POST', headers: { 'X-NLM-Request': '1', 'Content-Type': 'application/json' },
        body: JSON.stringify({ audioId: aid, part: STEM_OF[part] }) });
    } catch (_) { throw err('network'); }
    if (r.headers.get('X-NLM-File') !== '1') {   // 失敗は JSON の {ok:false, error}
      let j = null; try { j = await r.json(); } catch (_) {}
      if (r.status === 404 && (!j || j.error === 'unknown endpoint')) throw err('no-api');
      throw err(okCode(j && j.error) || 'failed');
    }
    let ab;
    try { ab = await r.arrayBuffer(); } catch (_) { throw err('network'); }
    S.bytes[part] = ab.byteLength;
    try { return await D.decode(ab); } catch (_) { throw err('decode'); }
  }
  function cleanParts(p) {
    const out = {};
    if (p && typeof p === 'object') for (const k of Object.values(STEM_OF)) if (Number.isFinite(p[k]) && p[k] > 0) out[k] = p[k];
    return out;
  }
  const hex = buf => Array.from(new Uint8Array(buf), b => b.toString(16).padStart(2, '0')).join('');
  const extOf = f => { let e = (String((f && f.name) || '').match(/\.([A-Za-z0-9]{1,8})$/) || [, 'bin'])[1].toLowerCase(); return e === 'egg' ? 'ogg' : e; };
  /** 今の曲の音源の id（中身の SHA-256＝serve.py の upload と同じ値）。曲（AudioBuffer）ごとに 1 回だけ計算する。
   *  crypto.subtle が使えない時（安全でないとみなされる場所で開いた時）は音源を送って id を受け取る */
  async function audioId() {
    const ab = D.audioBuf();
    if (S.aid && S.aidFor === ab) return S.aid;
    const f = await D.songFile();
    if (!f) throw err('no-file');
    const buf = await f.arrayBuffer();
    let id = '';
    try { if (window.crypto && crypto.subtle) id = hex(await crypto.subtle.digest('SHA-256', buf)); } catch (_) { id = ''; }
    if (!id) id = String((await post('upload?ext=' + encodeURIComponent(extOf(f)), buf, true)).audioId || '');
    if (!/^[0-9a-f]{64}$/.test(id)) throw err('failed');
    if (D.audioBuf() === ab) { S.aid = id; S.aidFor = ab; }
    return id;
  }

  // ---- 選ぶ・読む・差し替える ----
  /** 曲が変わった（別の曲・読み直した＝AudioBuffer が違う）ら外す（覚えている音も手放す） */
  function checkSong() {
    if (S.forBuf && D.audioBuf() !== S.forBuf) reset();
  }
  /** 今の状態から鳴らすパートを決める: 選んだパートのうち読めた物（全部まだなら全部の音のまま＝読めたら差し替える）。変われば再生の源を差し替える */
  function settle() {
    const ready = S.want.filter(p => S.bufs.has(p));
    const target = ready.length ? ready : null;
    if (String(target) !== String(S.active)) { S.active = target; D.swap(); }
    syncChips();
  }
  /** 溝の 🎧 を押した: そのパートを足す／外す */
  async function toggle(part) {
    if (!STEM_PARTS.includes(part)) return;
    checkSong();
    if (S.split) { D.stat(t('stem.busySplit', '曲をパートに分けています（やめる時は Music の行の札を押す）')); return; }
    if (S.want.includes(part)) { S.want = S.want.filter(p => p !== part); release(part); settle(); return; }
    if (!D.audioBuf()) { D.showErr(t('stem.noAudio', '音源が読み込まれていないため、パートの音を聞けません')); return; }
    if (!S.forBuf) S.forBuf = D.audioBuf();
    S.want = STEM_PARTS.filter(p => p === part || S.want.includes(p));
    syncChips();
    const seq = S.seq;
    try { await ensure(part, seq); }
    catch (e) {
      if (seq !== S.seq || e === CANCELLED) return;
      S.want = S.want.filter(p => p !== part);
      settle();
      fail(e, part);
      return;
    }
    if (seq === S.seq) settle();
  }
  /** パートの音を読む（覚えていればそれ・読み込み中ならそれを待つ） */
  async function ensure(part, seq) {
    const have = S.bufs.get(part);
    if (have) { have.off = 0; return; }
    let p = S.loading.get(part);
    if (!p) {
      p = load(part, seq);
      S.loading.set(part, p);
      const done = () => { if (S.loading.get(part) === p) S.loading.delete(part); };
      p.then(done, done);
    }
    await p;
    if (seq !== S.seq) throw CANCELLED;
    const got = S.bufs.get(part); if (got) got.off = 0;
  }
  async function load(part, seq) {
    const t0 = performance.now();
    const aid = await audioId();
    if (seq !== S.seq) throw CANCELLED;
    if (S.partsFor !== aid) {
      const j = await post('stems', { audioId: aid });
      if (seq !== S.seq) throw CANCELLED;
      S.parts = cleanParts(j.parts); S.partsFor = aid;
    }
    if (!S.parts[STEM_OF[part]]) throw err(Object.keys(S.parts).length ? 'no-part' : 'no-stems');
    const buf = await fetchStem(aid, part);
    if (seq !== S.seq) throw CANCELLED;
    S.bufs.set(part, { buf, off: 0 });
    S.loadMs[part] = Math.round(performance.now() - t0);
  }
  /** 外したパートの音は KEEP_MS だけ覚えておく（sync が手放す） */
  function release(part) { const b = S.bufs.get(part); if (b) b.off = performance.now(); }
  function purge() {
    const now = performance.now();
    for (const [p, b] of S.bufs) if (b.off && !S.want.includes(p) && now - b.off >= KEEP_MS) S.bufs.delete(p);
  }
  /** 全部外して全部の音（元の曲）に戻す（札・メニューから） */
  function clear(quiet) {
    if (S.split) { cancelSplit(); return; }
    if (!S.want.length && !S.active) return;
    for (const p of S.want) release(p);
    S.want = [];
    settle();
    if (!quiet) D.stat(t('stem.cleared', '全部の音（元の曲）で再生します'));
  }
  function fail(e, part) {
    const code = (e && e.stemCode) || 'failed';
    if (code === 'no-stems') { S.partsFor = null; askSplit([part]); return; }   // 控えが消えた（片付け・別の PC）＝もう一度分けるかを聞く
    D.showErr(errText(code, part));
  }
  function errText(code, part) {
    if (code === 'network') return t('stem.err.network', '解析のサーバーにつながりませんでした');
    if (code === 'no-api') return t('stem.err.noApi', 'この版のサーバーでは、パートの音を聞けません');
    if (code === 'no-file') return t('stem.err.noFile', '曲のファイルを読めません（曲をつなぎ直してください）');
    if (code === 'decode') return t('stem.err.decode', 'パートの音を読めませんでした（分けた音のファイルが壊れています）');
    if (code === 'no-part') return tf('stem.err.noPart', 'この曲の分けた音に「{part}」はありません', { part: t('on.line.' + part, LINE_JA[part]) });
    if (ERR_JA[code]) return t('ana.err.' + code, ERR_JA[code]);
    return tf('stem.err.other', 'パートの音を用意できませんでした（{code}）', { code });
  }

  // ---- 分けた音が無い時: もう一度分ける（/__analysis/separate・打点の仕事と同じ分ける道・打点は拾い直さない） ----
  /** もう一度分けるかを聞く画面。parts＝分けた後にオンにするパート（画面を出している間にほかの 🎧 を押せば足す） */
  async function askSplit(parts) {
    if (S.dlg) { for (const p of parts) if (!S.dlg.want.includes(p)) S.dlg.want.push(p); return; }
    const seq = S.seq, ask = S.dlg = { want: parts.slice(), close: null };
    let pack = null;   // 時間の目安・部品が入っているか（2 秒で返らなければ両方の目安）
    try { pack = await Promise.race([Promise.resolve(D.sepPack ? D.sepPack() : null), sleep(PACK_WAIT_MS).then(() => null)]); } catch (_) { pack = null; }
    if (seq !== S.seq || S.dlg !== ask) return;
    const noSep = !!pack && !pack.installed, kind = !pack ? 'any' : noSep ? 'noSep' : pack.gpu ? 'gpu' : 'cpu';
    const bg = document.createElement('div'); bg.id = 'dirtyDlgBg';
    const dlg = document.createElement('div'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'stemSplit';
    dlg.dataset.pack = kind;   // テスト用（時間の目安の種類）
    bg.appendChild(dlg);
    const line = (cls, text) => { const d = document.createElement('div'); d.className = cls; d.textContent = text; dlg.appendChild(d); return d; };
    line('ddMsg', t('stem.miss.lead', 'このパートの音（曲をパートに分けた音）が、この PC にありません'));
    line('ssP', t('stem.miss.why', '分けた音は、打点を解析した時に PC の一時フォルダへ控えています。使わないまま 14 日たつと自動で消えます（別の PC で開いたプロジェクトにもありません）。'));
    line('ssP', t('stem.miss.again', '曲をもう一度パートに分けると聞けます。打点のデータはそのまま（拾い直しません）。'));
    line('ssP ssTime' + (noSep ? ' ssWarn' : ''), kind === 'gpu' ? t('stem.miss.timeGpu', '時間の目安: 30 秒ほど（この PC の部品は GPU で動きます）')
      : kind === 'cpu' ? t('stem.miss.timeCpu', '時間の目安: 4 分の曲で 5〜10 分ほど（この PC の部品は CPU で動きます）。その間も編集できます')
      : kind === 'noSep' ? t('stem.miss.noSep', '曲をパートに分ける部品が、この PC に入っていません。先に部品のインストールが要ります')
      : t('stem.miss.timeAny', '時間の目安: 部品が GPU で動けば 30 秒ほど・CPU では 4 分の曲で 5〜10 分ほど。その間も編集できます'));
    const row = document.createElement('div'); row.className = 'ddBtns'; dlg.appendChild(row);
    const done = v => {
      removeEventListener('keydown', onKey, true); bg.remove();
      if (S.dlg === ask) S.dlg = null;
      if (v && seq === S.seq) { if (noSep) D.openSepInstall(); else startSplit(ask.want); }
    };
    ask.close = () => done(false);
    const mk = (label, cls, v, id) => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.textContent = label; if (cls) b.className = cls;
      b.addEventListener('click', () => done(v)); row.appendChild(b); return b; };
    mk(noSep ? t('stem.miss.install', '部品を入れる…') : t('stem.miss.split', 'もう一度分ける'), 'pri', true, 'ssGo');
    mk(t('stem.miss.cancel', 'やめる'), '', false, 'ssCancel');
    // Esc＝やめる。Enter・Space ではボタンを押さない（分けるのは数分かかることがある＝はずみで始めない）。裏のショートカットへは渡さない
    const onKey = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(false); return; }
      if (e.key === 'Enter' || e.key === ' ') e.preventDefault();
      e.stopPropagation(); };
    addEventListener('keydown', onKey, true);
    document.body.appendChild(bg);
  }
  async function startSplit(want) {
    if (S.split) return;
    if (D.sepBusy && await D.sepBusy()) { D.showErr(t('stem.busyInstall', '曲をパートに分ける部品をインストールしている間は、分けられません（終わってから、もう一度）')); return; }
    const seq = S.seq, run = S.split = { job: null, progress: 0, step: '', cancelled: false, want: want.slice() };
    if (!S.forBuf) S.forBuf = D.audioBuf();
    syncChips();
    try {
      const f = await D.songFile();
      if (!f) throw err('no-file');
      const buf = await f.arrayBuffer();
      if (run.cancelled || seq !== S.seq) return;
      const up = await post('upload?ext=' + encodeURIComponent(extOf(f)), buf, true);
      const aid = String(up.audioId || '');
      if (!/^[0-9a-f]{64}$/.test(aid)) throw err('failed');
      if (run.cancelled || seq !== S.seq) return;
      S.aid = aid; S.aidFor = D.audioBuf();
      const j = await post('separate', { audioId: aid });
      run.job = String(j.job || '');
      if (!run.job) throw err('failed');
      if (run.cancelled || seq !== S.seq) { post('cancel', { job: run.job }).catch(() => {}); return; }
      const res = await poll(run, seq);
      S.parts = cleanParts(res && res.parts); S.partsFor = aid;
      if (S.split === run) S.split = null;
      if (D.onSplit) D.onSplit();   // 分けた音ができた（打点モードの波形を取り直す）
      D.showOk(t('stem.splitDone', '曲をパートに分けました（選んだパートの音で再生します）'));
      // 分けた後に、押していたパートをオンにする
      S.want = STEM_PARTS.filter(p => S.want.includes(p) || run.want.includes(p));
      syncChips();
      for (const p of run.want) {
        try { await ensure(p, seq); }
        catch (e) { if (seq !== S.seq || e === CANCELLED) return; S.want = S.want.filter(q => q !== p); fail(e, p); }
      }
      if (seq === S.seq) settle();
    } catch (e) {
      if (run.cancelled || seq !== S.seq || e === CANCELLED) return;
      const code = (e && e.stemCode) || 'failed';
      if (code === 'no-separator') { D.openSepInstall(); return; }
      D.showErr(code === 'cancelled' ? t('stem.splitStopped', '曲をパートに分けるのをやめました') : errText(code));
    } finally {
      if (S.split === run) S.split = null;
      syncChips();
    }
  }
  async function poll(run, seq) {
    for (;;) {
      await sleep(POLL_MS);
      if (run.cancelled || seq !== S.seq) throw CANCELLED;
      const s = await post('status', { job: run.job });
      if (run.cancelled || seq !== S.seq) throw CANCELLED;
      if (Number.isFinite(s.progress)) run.progress = Math.max(0, Math.min(1, s.progress));
      if (s.step === 'wait' || s.step === 'separate') run.step = s.step;
      syncChips();
      if (s.state === 'done') return s.result;
      if (s.state === 'error') throw err(okCode(s.error) || 'failed');
    }
  }
  function cancelSplit() {
    const run = S.split; if (!run) return;
    run.cancelled = true; S.split = null;
    if (run.job) post('cancel', { job: run.job }).catch(() => {});
    syncChips();
    D.stat(t('stem.splitStopped', '曲をパートに分けるのをやめました'));
  }

  // ---- 札（Music の行・再生のツールバー）: ソロの間・分けている間だけ。押すと全部の音に戻す（分けている間はやめる） ----
  function mkChip(id, host) {
    if (!host) return null;
    const b = document.createElement('button'); b.type = 'button'; b.id = id; b.className = 'stemChip';
    const tx = document.createElement('span'); tx.className = 'scTxt'; b.appendChild(tx);
    const x = document.createElement('span'); x.className = 'scX'; x.textContent = '✕'; b.appendChild(x);
    b.addEventListener('click', e => { e.stopPropagation(); clear(); });
    b.addEventListener('pointerdown', e => e.stopPropagation());   // 下の Music の行（ドラッグ・シーク）へ渡さない
    host.appendChild(b);
    return b;
  }
  const chipM = mkChip('stemChipM', document.getElementById('overview'));
  let grpT = null, chipT = null;
  { const tb = document.getElementById('transportBar');
    if (tb) { grpT = document.createElement('div'); grpT.className = 'tbg'; grpT.id = 'tbgStem'; grpT.style.display = 'none'; chipT = mkChip('stemChipT', grpT); tb.appendChild(grpT); } }
  const partNames = ps => ps.map(p => t('on.line.' + p, LINE_JA[p])).join(t('stem.join', '＋'));
  /** 札の文（出さない時は ''） */
  function chipText() {
    const r = S.split;
    if (r) return r.step === 'wait' ? t('stem.chipWait', '🎧 ほかのアプリを待っています') : tf('stem.chipSplit', '🎧 曲をパートに分けています {p}%', { p: Math.round(r.progress * 100) });
    if (!S.want.length) return '';
    if (S.want.some(p => !S.bufs.has(p))) return tf('stem.chipLoad', '🎧 {parts} を読み込んでいます…', { parts: partNames(S.want) });
    return tf('stem.chip', '🎧 {parts}だけ', { parts: partNames(S.want) });
  }
  function syncChips() {
    const text = chipText(), split = !!S.split;
    const tip = split ? t('stem.chipSplitTip', '曲をパートに分けています。押すと、やめます')
      : t('stem.chipTip', 'パートの音だけで再生しています（打点モードの溝の 🎧 で選んだパート）。押すと全部の音（元の曲）に戻します。書き出す song.egg・波形・試聴ノードは全部の音のままです');
    const key = text + '|' + tip;
    if (key === S.label) return;
    S.label = key;
    for (const c of [chipM, chipT]) {
      if (!c) continue;
      c.style.display = text ? '' : 'none';
      c.querySelector('.scTxt').textContent = text;
      c.title = tip;
      c.classList.toggle('split', split);
    }
    if (grpT) grpT.style.display = text ? '' : 'none';
  }

  /** 新規・開く・曲の差し替え: 全部外し、覚えている音を手放し、分けている途中ならやめる */
  function reset() {
    S.seq++;
    const was = !!S.active;
    if (S.split) { const run = S.split; run.cancelled = true; if (run.job) post('cancel', { job: run.job }).catch(() => {}); }
    S.want = []; S.active = null; S.bufs.clear(); S.loading.clear(); S.forBuf = null; S.aid = null; S.aidFor = null; S.parts = null; S.partsFor = null; S.split = null;
    if (S.dlg && S.dlg.close) S.dlg.close();
    S.dlg = null;
    if (was) D.swap();
    syncChips();
  }

  return {
    toggle, clear, reset,
    /** 本編の再生で鳴らす AudioBuffer の並び（null＝全部の音＝元の曲）。editor-app.js の schedSongSrcs が呼ぶ */
    bufs() { checkSong(); if (!S.active) return null; const out = S.active.map(p => S.bufs.get(p)).filter(Boolean).map(b => b.buf); return out.length ? out : null; },
    /** 毎フレーム（editor-app.js の _tick）: 曲が変わったら外す・外したパートの音を手放す・札を合わせる */
    sync() { checkSong(); if (S.bufs.size) purge(); syncChips(); },
    /** 溝の 🎧 の見た目: 'on'＝鳴らしている・'wait'＝選んだが読み込み中・分けている・'off' */
    state(part) {
      if (S.split && S.split.want.includes(part)) return 'wait';
      if (!S.want.includes(part)) return 'off';
      return S.bufs.has(part) ? 'on' : 'wait';
    },
    /** 溝の 🎧 のツールチップ */
    tip(part) {
      const name = t('on.line.' + part, LINE_JA[part]), st = this.state(part);
      return tf('stem.tip', '{name}の音だけを聞く（{state}）: 押すとこのパートの音で再生します。複数押すと混ぜて鳴らし、もう一度押すと外れます（全部外すと元の曲）。「使う打点」の下の［♪ 打点を鳴らす］と一緒に使うと、打点が{name}と合っているかを聞けます',
        { name, state: st === 'on' ? t('stem.stOn', '入') : st === 'wait' ? t('stem.stWait', '読み込み中') : t('stem.stOff', '切') });
    },
    /** ソロ中か（選んだパートがある・分けている） */
    on: () => !!(S.want.length || S.split),
    /** 開発用（tests）: AudioBuffer → パートの名前（鳴らしている源を見る） */
    nameOf(buf) { for (const [p, b] of S.bufs) if (b.buf === buf) return p; return null; },
    /** 開発用の読み取り（tests）。値の複製だけ */
    dbg() {
      return JSON.parse(JSON.stringify({ want: S.want, active: S.active, loaded: [...S.bufs.keys()], loading: [...S.loading.keys()], aid: S.aid, parts: S.parts,
        split: S.split ? { progress: S.split.progress, step: S.split.step, want: S.split.want, job: S.split.job } : null, dialog: !!S.dlg,
        chip: chipText(), chipM: !!(chipM && chipM.style.display !== 'none'), chipT: !!(grpT && grpT.style.display !== 'none'),
        loadMs: S.loadMs, bytes: S.bytes,
        bufInfo: Object.fromEntries([...S.bufs].map(([p, b]) => [p, { dur: b.buf.duration, sr: b.buf.sampleRate, ch: b.buf.numberOfChannels, off: !!b.off }])) }));
    },
  };
}
