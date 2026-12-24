// 打点モード（「打点で置く補助」の画面・2026-12-13）。下の NLE の列のモード（NLE → 打点 → INFO）の 1 つ。計算・確かめ・保存の形は onset-data.js、
// 打点を拾う仕事は曲の解析（song-analysis.js の打点の段）、寄せ直しは serve.py の /__analysis/onsetSnap。仕様は docs/開発メモ/打点.md「画面（打点モード）」。
//
// 画面（NLE と同じ横の窓＝ズーム・表示の位置・再生位置・ホイールの時間移動が NLE・Music・スペクトログラムと揃う）:
//   上から ルーラー（クリック・ドラッグ＝その拍へ）／構成の帯（曲の解析の結果がある時。セクション）／区間の行／ライン 4 本（歌・ドラム・ベース・その他）／使う打点の行（溝はそのすぐ下に［♪ 打点を鳴らす］の段）。
//   左の溝: ラインごとに オン/オフ・名前・量のつまみ（選んだ区間に効く。選んだ区間で値が違えば幅のある帯と白抜きのつまみ）・ドラムの K/S/H・
//   つまみの右の 🎧＝そのパートの音だけを聞く（ソロ・複数で混ぜる・D.stems＝js/onsets/stem-play.js）。
//   打点は強さを高さで描き、選んだ物（区間ごとに、オンのパートの量で選んだ物）を明るく、ほかを薄く描く。描くのは窓の範囲だけ（二分探索）。
//   歌の弱い打点（前の音の続きに見える物・量を上げると使う）は、選んでいない間はさらに控えめな細い線で描く。
// 区間: クリック＝選ぶ・Shift＝範囲・Ctrl＝足す/外す・ドラッグ＝範囲・区間の行のダブルクリック＝同じ記号の区間を全部・構成の帯のクリック＝そのセクションの区間。
//   ラインのダブルクリック＝そのパートの入/切（押した区間が選択に入っていれば選択の区間全部・入っていなければその区間だけ）。
//   分ける（C＝マウスの拍・右クリック）・つなぐ（J＝選んだ続きの区間・右クリック）・既定に戻す（右クリック）。区間と選択の操作は Undo できる（履歴の領域 'onset'）。
// 打点の選択はノーツに触らない（選び方を変えてもノーツは動かない）。
// 溝の「使う打点 n」のすぐ下の［♪ 打点を鳴らす］＝打点の試聴の入/切（bsnm_onsetClick・鳴らすのは onset-click.js。低い窓で段が入らない時の場所は layout）。分割「打点」（ホイール・←→・置く拍）・NLE の印・3D の床の線と印は nav() を使う。
// 打点の棒はキャンバスの画素の目盛りで位置と幅を決めて描く（inPx。CSS の px で丸めると、表示の倍率が 125%・150% の PC でスクロールのたびに幅が変わって見えた）。
// 履歴に積むのは区間と選択と「どの打点のデータか」の番号だけ（打点の形そのもの＝数十 KB は積まない・番号→データは store に持つ）。
// 寄せた結果は保存しない（開いた時・目盛りが変わった時に onsetSnap で作り直す）。
import { LINES, LINE_KINDS, DRUM_KINDS, Q, checkOnsets, cleanSnap, gridKey, gridOf, onsetsSig, kindCounts, lowerBound, defaultRegions, autoPick,
  regionAt, regionSpan, regionQ, splitRegion, joinRegions, sameKey, packPick, checkPick, prepLine, computeUse, weakOf, lastQ,
  SMALL, VOCAL_MAX, PANE_GAP, paneSizes, vocalBoxes, pitchRange } from './onset-data.js';

import { beatNumStep, beatLineStep } from '../nle/timeline-scale.js';   // 目盛りの数字・縦の線の間引き（NLE と同じ）
import { installSepInstall } from './sep-install-dialog.js';   // 曲をパートに分ける部品を入れる画面（部品が無い時・メニュー・環境設定から）

const GUT = 128;                   // 左の溝（NLE・Music・スペクトログラムと同じ TLGUT）
// 行の高さ・文字と溝の部品の大きさは欄の高さだけで決まる（onset-data.js の paneSizes・2026-12-20 利用者「小さすぎて見にくい」「単純な間延びにならなくて見やすく」）:
// 小さい形（SMALL）が入る高さから大きい形へ連続して大きくし、余りは歌のライン（音の高さの箱と波形）に使う。小さい形も入らない窓は、今までどおり 4 本を LINE_MIN まで縮める
const LINE_MIN = 28, LINE_MAX = SMALL.vocal;
const BOX_LINE_H = 64;             // 歌のラインがこの高さから、棒の代わりに音の高さの箱で描く
const BAR_MAX_H = 46;              // 棒の高さの上限（縦に間延びさせない・歌のラインが箱になる手前で効く）
const SETTING_KEY = 'bsnm_onsetAna';   // 環境設定「打点も解析する」（'1'／'0'＝自分で選んだ値。キーが無い＝曲をパートに分ける部品が使えればオン・autoOn）
const CLICK_KEY = 'bsnm_onsetClick';   // 打点の試聴（再生中に使う打点で音を鳴らす・'1'＝入。キーが無い＝切＝既定）。鳴らすのは onset-click.js
const SNAP_WAIT_MS = 250;              // 目盛りが変わってから寄せ直しを頼むまで（BPM の欄を続けて押している間は頼まない）
const TICK_MS = 150;                   // 目盛りを見る間隔
const LINE_COL = { vocal: '#ef7fb1', drums: '#f2b134', bass: '#4c9be8', other: '#3fb37f' };
const KIND_COL = { kick: '#f2b134', snare: '#ff8f5a', hihat: '#ffe39a', vocal: '#ef7fb1', bass: '#4c9be8', other: '#3fb37f' };
const KEY_PAL = ['#e4572e', '#4c9be8', '#f2b134', '#3fb37f', '#a66fd6', '#ef7fb1', '#58c4c4', '#9b8b6e', '#7d8cf0', '#c4c94a', '#d9883b', '#5fa35a'];   // 解析の帯の細かい区切りと同じ色
const LINE_JA = { vocal: '歌', drums: 'ドラム', bass: 'ベース', other: 'その他' };
const DRUM_LETTER = { kick: 'K', snare: 'S', hihat: 'H' };
const DRUM_JA = { kick: 'キック', snare: 'スネア', hihat: 'ハイハット' };
const USED_BG = '#141418';         // 使う打点の行とボタンの段の背景（溝からタイムラインまで続く・ラインの溝より暗い）
const SOLO_W = 22;                 // 溝の量のつまみの右の 🎧（パートの音を聞く・js/onsets/stem-play.js）の幅
const lsGet = k => { try { return localStorage.getItem(k); } catch (_) { return null; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} };
const fmtB = b => String(Math.round(b * 1000) / 1000);

export function installOnsetPane(D) {
  const { t, tf } = D;
  const pane = document.getElementById('onsetPane'), cv = document.getElementById('oncv'), startBtn = document.getElementById('onsetStartBtn');
  const setChk = document.getElementById('onsetAnaOn');
  if (!pane || !cv) return null;
  const g = cv.getContext('2d');
  let W = 0, H = 0, DPR = 1;   // DPR＝キャンバスの画素 ÷ CSS の px（resize で決めた値。打点の棒はこの画素の目盛りで描く＝inPx）
  // data=今の打点の形（確かめた物・null=無し）/ id=その番号（履歴は番号で持つ）/ store=番号→打点の形 / cache=番号→{key:寄せた目盛り, snap} /
  // regions=区間 / sel=選んだ区間の番号 / anchor=Shift の範囲の起点 / ver=区間・選択・データが変わるたびに増やす（選んだ打点の控えの鍵）/
  // vox=歌の箱の控え（寄せた結果が変わった時だけ作り直す・voxOf）/ autoPend=区間の初めの選択を、今の目盛りで寄せた結果が届いたら入れるデータの番号（0＝待っていない・makeDefaults）
  const S = { data: null, id: 0, nid: 0, store: new Map(), cache: new Map(), regions: [], sel: new Set(), anchor: -1, ver: 0, autoPend: 0,
    prep: new Map(), prepSnap: null, comp: null, snapping: null, snapErr: null, keyWait: null, keyAt: 0, tickAt: 0,
    vox: null, shown: false, L: null, win: { b0: 0, span: 32 }, btns: [], hover: null, tip: '', drag: null, sepDlg: null, sepShownAuto: false,
    downCur: null, downPrev: null };   // タイムラインを押した時の、押す前の選択（今の押下・1 つ前の押下＝ダブルクリックの 1 回目・toggleLineAt）

  function resize() {
    const r = cv.getBoundingClientRect(), dpr = devicePixelRatio || 1;
    W = r.width; H = r.height; DPR = dpr;
    cv.width = Math.max(1, Math.round(W * dpr)); cv.height = Math.max(1, Math.round(H * dpr));
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  try { new ResizeObserver(() => resize()).observe(pane); } catch (_) {}

  // ---- 環境設定「打点も解析する」（2026-12-13 利用者と決めた流れ）: 自分で選んだ人（'1'／'0'）はその値・選んでいない（キーが無い）＝部品が使えればオン。
  //      部品の状態は非同期＝P.pack に控えた物（起動時・部品を入れた／消した時・状態を読んだ時。読めるまではオフ扱い）。下の「既定と部品の状態の控え」 ----
  // P.pack＝曲をパートに分ける部品の状態の控え {installed, gpu, installing}（null＝まだ読めていない）/ P.emptyKey＝データが無い時の中身を最後に書いた時の値
  const P = { pack: null, emptyKey: '' };
  const autoMine = () => { const v = lsGet(SETTING_KEY); return v === '1' || v === '0'; };
  const autoOn = () => { const v = lsGet(SETTING_KEY); return v === '1' ? true : v === '0' ? false : !!(P.pack && P.pack.installed); };
  if (setChk) { setChk.checked = autoOn(); setChk.addEventListener('change', () => setAuto(setChk.checked)); }
  // ---- 打点の試聴（入/切）: 溝の「使う打点 n」のすぐ下の［♪ 打点を鳴らす］。鳴らすのは打点モードの時だけ（editor-app.js の onsetClickClock）。
  //      初めは使う打点の行の溝の小さな［♪］で、気づかれず（2026-12-13）、文字つきにして左上（ルーラーの溝）へ。その後、黄色の行の入/切に見えるよう行のすぐ下へ
  //      （2026-12-20 利用者「打点の黄色のすぐ下ぐらいに」「そこのところをオンオフするみたいな感じに見えた方が良い」） ----
  const clickOn = () => lsGet(CLICK_KEY) === '1';
  function toggleClick() {
    const on = !clickOn(); lsSet(CLICK_KEY, on ? '1' : '0');
    D.stat(on ? t('on.clickOn', '打点を鳴らす: 入（打点モードで再生すると、曲と一緒に使う打点の位置でクリックが鳴ります）') : t('on.clickOff', '打点を鳴らす: 切'));
  }

  // ---- データ・寄せた結果・選んだ打点 ----
  const cacheOf = () => S.cache.get(S.id) || null;
  const curKey = () => gridKey(D.grid());
  /** 今の目盛りで寄せた結果があるか（無い＝寄せ直し待ち・失敗） */
  function fresh() { const c = cacheOf(); return !!(c && c.key === curKey()); }
  function bump() { S.ver++; }
  function comp() {
    const c = cacheOf(), snap = c ? c.snap : null;
    if (S.comp && S.comp.ver === S.ver && S.comp.snap === snap) return S.comp;
    if (S.prepSnap !== snap || S.prep.size > 4000) { S.prep.clear(); S.prepSnap = snap; }
    const prep = (i, line, kinds, q0, q1) => {   // 候補は区間の範囲・種類・寄せた結果だけで決まる＝つまみを動かしている間は作り直さない
      const k = line + '|' + kinds.join() + '|' + q0 + '|' + q1;
      let v = S.prep.get(k); if (!v) { v = prepLine(snap, kinds, q0, q1); S.prep.set(k, v); }
      return v;
    };
    const r = computeUse(snap, S.regions, prep);
    S.comp = { ver: S.ver, snap, ...r, beats: Array.from(r.used, q => q / Q) };
    return S.comp;
  }
  /** 新しい打点の形を入れる（番号を付けて store へ）。区間は、前のデータが無い・別の音源の物なら既定から作り直す */
  function setData(ons, snap, sentKey, keepRegions) {
    const id = ++S.nid;
    S.store.set(id, ons);
    if (snap) S.cache.set(id, { key: sentKey, snap });
    const prev = S.data, pend = !!prev && S.autoPend === S.id;   // 前のデータで初めの選択を待っていた（区間は利用者が触っていない仮の選択のまま）
    S.data = ons; S.id = id; S.snapErr = null; S.autoPend = 0;
    if (!keepRegions || !S.regions.length || !prev || prev.audio !== ons.audio) { S.regions = makeDefaults(); S.sel = new Set(); S.anchor = -1; }
    else if (pend) { S.autoPend = id; applyPend(); }   // 区間は今のまま・待っていた初めの選択は新しいデータで（届いた寄せた結果が今の目盛りの物なら今）
    bump();
  }
  /** 曲の終わりの拍（Music の区間の終わりと、寄せた打点の一番後ろ＋1 拍の大きい方） */
  function songEnd() {
    let end = D.songEnd();
    const c = cacheOf();
    if (c) for (const k in c.snap.parts) { const q = lastQ(c.snap.parts[k]); if (q != null) end = Math.max(end, q / Q + 1); }
    return end;
  }
  /** 既定の区間（構成の細かい区切り・無ければ 8 小節ごと）と初めの選択（autoPick＝歌 → ドラム → ベース → その他）。選択は寄せた結果で測る＝今の目盛りで
   *  寄せた結果がまだ無い（開いた直後・寄せ直し中）なら仮にドラムにしておき、届いた時に入れる（autoPend・applyPend） */
  function makeDefaults() {
    const src = D.clipSource && D.clipSource();
    const segs = src && !src.stale ? src.segments.map(s => ({ start: s.start, end: s.end, key: s.key })) : [];
    const end = songEnd(), rs = defaultRegions(segs, end);
    if (fresh()) { autoPick(rs, cacheOf().snap, end); S.autoPend = 0; } else S.autoPend = S.data ? S.id : 0;
    return rs;
  }
  /** 待っていた初めの選択を入れる（今のデータを今の目盛りで寄せた結果が届いた時。待つ間に利用者が区間・選択を変えたら待ちは外れている）。
   *  履歴には積まない（届くまでの仮の選択を置き換えるだけ＝開いた直後なら未保存の基準へ吸収される） */
  function applyPend() {
    if (!S.autoPend || S.autoPend !== S.id || !S.data || !fresh()) return;
    S.autoPend = 0;
    autoPick(S.regions, cacheOf().snap, songEnd());
    bump();
  }

  // ---- 寄せ直し（目盛りが変わった・開いた） ----
  function tick() {
    if (!S.data) return;
    const now = performance.now();
    if (now - S.tickAt < TICK_MS) return;
    S.tickAt = now;
    const key = curKey(), c = cacheOf();
    if (c && c.key === key) { S.keyWait = null; applyPend(); return; }
    if (S.snapping) return;
    if (S.snapErr && S.snapErr.id === S.id && S.snapErr.key === key) return;   // この目盛りで失敗した＝頼み直さない（目盛りを変えれば頼む）
    if (S.keyWait !== key) { S.keyWait = key; S.keyAt = now; return; }        // 変わったばかり＝落ち着くまで待つ
    if (now - S.keyAt < SNAP_WAIT_MS) return;
    requestSnap(key);
  }
  async function requestSnap(key) {
    const id = S.id, data = S.data, grid = gridOf(D.grid());
    if (!data || gridKey(grid) !== key) return;
    S.snapping = { id, key };
    try {
      let r;
      try { r = await fetch('__analysis/onsetSnap', { method: 'POST', headers: { 'X-NLM-Request': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ onsets: data, grid }) }); }
      catch (_) { throw { code: 'network' }; }
      let j = null; try { j = await r.json(); } catch (_) {}
      const code = j && typeof j.error === 'string' && /^[\w-]{1,40}$/.test(j.error) ? j.error : '';
      if (!j || !j.ok) throw { code: (r.status === 404 && (!code || code === 'unknown')) || (j && j.error === 'unknown endpoint') ? 'no-api' : (code || 'failed') };
      const snap = cleanSnap(j.snap, data);
      if (!snap) throw { code: 'failed' };
      S.cache.set(id, { key, snap });
      if (S.cache.size > 8) for (const k of [...S.cache.keys()]) if (k !== S.id && S.cache.size > 8) S.cache.delete(k);
      bump();
      applyPend();   // 区間の初めの選択を待っていたら、ここで入れる（使う打点がドラムの仮の選択で一度出ないように）
    } catch (e) {
      S.snapErr = { id, key, code: (e && e.code) || 'failed' };
      console.warn('打点の寄せ直し:', S.snapErr.code);
    } finally { S.snapping = null; }
  }

  // ---- 区間の操作（Undo できる） ----
  const selList = () => [...S.sel].filter(i => i >= 0 && i < S.regions.length).sort((a, b) => a - b);
  function needSel() { if (!S.sel.size) { D.showErr(t('on.needSel', '区間を選んでください（区間の行かラインをクリック）')); return true; } return false; }
  function change(fn) { S.autoPend = 0; D.snapshot(); fn(); bump(); D.dirty(); }   // 利用者が変えた＝初めの選択の待ちは外す（既定に戻す時は fn の中で付け直す）
  function splitAt(beat) {
    if (!S.data) return;
    const r = splitRegion(S.regions, beat);
    if (!r) { D.stat(t('on.cantSplit', 'ここでは分けられません（区間の端に近すぎる）')); return; }
    change(() => {
      const wasSel = S.sel.has(r.at), sel = new Set();
      for (const i of S.sel) sel.add(i > r.at ? i + 1 : i);
      if (wasSel) sel.add(r.at + 1);
      S.regions = r.regions; S.sel = sel;
    });
    D.stat(tf('on.split', '区間を拍 {b} で分けました', { b: fmtB(beat) }));
  }
  function joinSel() {
    if (!S.data) return;
    const r = joinRegions(S.regions, S.sel);
    if (!r) { D.showErr(t('on.cantJoin', 'つなぐ区間を、隣り合った 2 つ以上選んでください')); return; }
    const n = S.regions.length - r.regions.length;
    change(() => { S.regions = r.regions; S.sel = r.sel; S.anchor = -1; });
    D.stat(tf('on.joined', '区間をつなぎました（{n} か所）', { n }));
  }
  function resetRegions() {
    if (!S.data) return;
    change(() => { S.regions = makeDefaults(); S.sel = new Set(); S.anchor = -1; });
    D.showOk(tf('on.reset', '区間を既定に戻しました（{n} 区間）', { n: S.regions.length }));
  }
  function copyToSame(i) {
    const ids = sameKey(S.regions, i);
    if (ids.length < 2) { D.showErr(t('on.noSame', '同じ記号の区間がありません')); return; }
    change(() => { const src = S.regions[i]; for (const j of ids) if (j !== i) { const r = S.regions[j]; for (const l of LINES) r.use[l] = { ...src.use[l] }; r.drum = { ...src.drum }; } });
    D.showOk(tf('on.copied', '同じ記号「{key}」の区間 {n} 個に同じ選び方を入れました', { key: S.regions[i].key, n: ids.length - 1 }));
  }
  function clearData() {
    if (!S.data) return;
    change(() => { S.data = null; S.id = 0; S.regions = []; S.sel = new Set(); S.anchor = -1; });
    D.stat(t('on.cleared', '打点のデータを消しました（Ctrl+Z で戻せます）'));
  }
  /** 選んだ区間の値（揃っているか・幅） */
  function selVals(get) {
    const ids = selList(); if (!ids.length) return null;
    const vs = ids.map(i => get(S.regions[i]));
    const nums = vs.map(Number), lo = Math.min(...nums), hi = Math.max(...nums);
    return { lo, hi, mixed: hi - lo > 1e-9, avg: nums.reduce((a, b) => a + b, 0) / nums.length };
  }
  function toggleOn(line) {
    if (needSel()) return;
    const v = selVals(r => (r.use[line].on ? 1 : 0)), on = v.mixed ? true : !v.hi;
    change(() => { for (const i of selList()) S.regions[i].use[line].on = on; });
  }
  function toggleDrum(k) {
    if (needSel()) return;
    const v = selVals(r => (r.drum[k] ? 1 : 0)), on = v.mixed ? true : !v.hi;
    change(() => { for (const i of selList()) { S.regions[i].drum[k] = on; if (on) S.regions[i].use.drums.on = true; } });
  }
  function setAmt(line, a, first) {
    a = Math.max(0, Math.min(1, a));
    const ids = selList();
    if (ids.every(i => S.regions[i].use[line].on && Math.abs(S.regions[i].use[line].amt - a) < 1e-9)) return false;
    if (first) D.snapshot();   // つまみのドラッグは最初に変わる時に 1 回だけ積む
    S.autoPend = 0;
    for (const i of ids) { const u = S.regions[i].use[line]; u.amt = a; u.on = true; }   // つまみを動かした＝そのパートを使う
    bump(); D.dirty();
    return true;
  }

  // ---- 選択（履歴に積まない） ----
  function selectOnly(ids) { S.sel = new Set(ids); bump(); }
  function selectSame(i) { const ids = sameKey(S.regions, i); selectOnly(ids); S.anchor = i; if (ids.length > 1) D.stat(tf('on.sameSel', '同じ記号「{key}」の区間を {n} 個選びました', { key: S.regions[i].key, n: ids.length })); }
  function regionsIn(b0, b1) { const out = []; for (let i = 0; i < S.regions.length; i++) { const [a, b] = regionSpan(S.regions, i); if (a < b1 - 1e-9 && b > b0 + 1e-9) out.push(i); } return out; }
  function deselect() { if (!S.sel.size) return false; S.sel = new Set(); S.anchor = -1; bump(); return true; }

  // ---- 部品の配置 ----
  function structure() { const src = D.clipSource && D.clipSource(); return src && src.sections && src.sections.length ? src : null; }
  /** 行の場所 L（z＝大きさ＝paneSizes・u＝文字と溝の部品の倍率・bar＝棒の幅・pad＝使う打点の棒の上下の空き・boxes＝歌を箱で描く） */
  function layout() {
    const z = paneSizes(H), st = !!structure(), L = { ruler: [0, z.ruler], k: z.k, u: z.u, bar: z.bar, pad: 3 + z.k, lines: {} };
    let y = z.ruler;
    if (st) { L.struct = [y, y + z.struct]; y += z.struct; }
    L.reg = [y, y + z.reg]; y += z.reg + PANE_GAP;
    let row = true;   // ボタンの段が入るか
    if (z.k <= 0) {   // 小さい形（まで縮めた窓）: 4 本を同じ高さで。under＝ラインの下に要る高さ。ボタンの段が入るよう、まずラインを LINE_MIN まで縮める
      const lineH = under => Math.max(LINE_MIN, Math.min(LINE_MAX, Math.floor((H - y - PANE_GAP - under) / LINES.length)));
      let lh = lineH(z.used + z.click);
      row = y + LINES.length * lh + PANE_GAP + z.used + z.click <= H;
      if (!row) lh = lineH(z.used);
      for (const l of LINES) z[l] = lh;
    }
    for (const l of LINES) { L.lines[l] = [y, y + z[l]]; y += z[l]; }
    y += PANE_GAP;
    L.boxes = z.vocal >= BOX_LINE_H;
    L.used = [y, y + z.used];
    L.bottom = L.used[1];   // 中身の下端（その下は空き＝拍の線・区間の境目もここまで）
    // ［♪ 打点を鳴らす］の場所 L.click（small＝文字なし）。普段は使う打点の行のすぐ下の段。低い窓（下の列を縮めた時も）で段が入らなければ、切れて押せなくならないよう:
    // 使う打点の行が見えている＝同じ行の右端に ♪ とスイッチだけ・その行も欄の下に隠れている＝ルーラーの溝（ラインを隠さない・いつも見える所）
    if (row) { L.click = { x: 5, y: L.bottom + Math.round(z.k), w: GUT - 10, h: z.click - 2 - Math.round(2 * z.k) }; L.bottom += z.click; }
    else if (L.used[1] - L.pad <= H) L.click = { x: GUT - 5 - 34, y: L.used[0] + L.pad, w: 34, h: z.used - 2 * L.pad, small: true };
    else L.click = { x: 5, y: 3, w: GUT - 10, h: z.ruler - 6 };
    return L;
  }
  const X = b => GUT + (b - S.win.b0) / S.win.span * (W - GUT);
  const beatAt = sx => S.win.b0 + (sx - GUT) / Math.max(1, W - GUT) * S.win.span;
  /** キャンバスの画素の目盛りで描く（fn(d) の中は transform を外した画素の座標・d＝DPR。前に掛けたクリップは残る）。縦の棒は x を Math.round(xCss×d) の列に、
   *  幅を Math.max(1, Math.round(幅×d)) 画素にして塗る＝スクロールしても幅が変わらない（本体の phRect・crispVLine と同じやり方） */
  function inPx(fn) { g.save(); g.setTransform(1, 0, 0, 1, 0, 0); try { fn(DPR); } finally { g.restore(); } }
  // 記号の色: 区間に出てくる順（解析の帯の細かい区切りのグループと同じ並び）。並びは区間が変わった時だけ作り直す（描くたびに全部の区間をなめない）
  let keyOrder = { ver: -1, map: new Map() };
  function keyColor(key) {
    if (!key) return '#3b3b44';
    if (keyOrder.ver !== S.ver) { const m = new Map(); for (const r of S.regions) if (r.key && !m.has(r.key)) m.set(r.key, m.size); keyOrder = { ver: S.ver, map: m }; }
    return KEY_PAL[(keyOrder.map.get(key) || 0) % KEY_PAL.length];
  }

  // ---- 描画 ----
  function draw(curV) {
    syncStartBtn();
    if (S.shown && (devicePixelRatio || 1) !== DPR) resize();   // 表示の倍率が変わった（別の画面へ移した等・CSS の大きさは同じで ResizeObserver が来ない）
    if (!S.shown || !W || !H) return;
    const win = S.win = D.tlWindow(curV), L = S.L = layout();
    if (D.waves && S.data) D.waves.want(S.data.audio);   // 分けた音の波形（js/onsets/stem-wave.js）: 打点モードを開いていて打点のデータがある時だけ取りに行く
    g.clearRect(0, 0, W, H);
    g.fillStyle = '#191919'; g.fillRect(0, 0, W, H);
    g.textBaseline = 'middle'; g.textAlign = 'left';
    const ppb = (W - GUT) / win.span;
    drawRuler(win, ppb, L);
    const c = S.data ? comp() : null, snap = c && c.snap, stale = !!S.data && !fresh();
    if (L.struct) drawStruct(L);
    g.save(); g.beginPath(); g.rect(GUT, L.reg[0], W - GUT, H - L.reg[0]); g.clip();
    // 拍の線（小節は濃く・中身の下端まで）
    { const st = beatLineStep(ppb);   // 縮小しすぎた時は間引く（線が縞に見えるため・NLE と同じ js/nle/timeline-scale.js）
      inPx(d => {
        const lw = Math.max(1, Math.round(d)), ya = Math.round(L.reg[1] * d), yh = Math.round(L.bottom * d) - ya;
        for (let b = Math.ceil((win.b0 - 1e-6) / st) * st; b <= win.b0 + win.span; b += st) { g.fillStyle = b % 4 === 0 ? '#2e2e2e' : '#232323'; g.fillRect(Math.round(X(b) * d) - (lw >> 1), ya, lw, yh); }
      }); }
    if (S.data) {
      drawLanes(L, stale);
      drawRegions(L, c);
      if (L.k > 0) drawBeats(L, ppb);
      if (snap) drawOnsets(L, c, snap, stale);
      drawUsed(L, c, stale);
    }
    g.restore();
    drawGutter(L, c);
    drawMsg(L, stale);
    // マウスの拍（黄）→ 再生ヘッド（赤）
    const hb = D.hoverBeat(); if (hb != null) { const hx = X(hb); if (hx >= GUT) D.crispVLine(g, cv, hx, 'rgba(255,216,45,.85)'); }
    const px = X(curV); if (px >= GUT) D.phRect(g, cv, px);
  }
  function drawRuler(win, ppb, L) {
    const rh = L.ruler[1], ty = 2 + 4 * L.k;
    g.fillStyle = '#1d1d1d'; g.fillRect(0, 0, W, rh);
    g.font = (10 + 2 * L.k) + 'px ' + D.FONT; g.textAlign = 'center'; g.textBaseline = 'top';
    const step = beatNumStep(ppb, g.measureText(String(Math.floor(win.b0 + win.span))).width);   // 数字と数字の間を空ける（NLE と同じ・大きい数字でも重ならない）
    for (let b = Math.ceil(win.b0); b <= win.b0 + win.span; b++) {
      if (b % step) continue;
      const x = X(b); if (x < GUT) continue;
      g.fillStyle = b % 4 === 0 ? '#8a8a8a' : '#6f6f6f'; g.fillText(String(b), x, ty);
    }
    g.textAlign = 'left'; g.textBaseline = 'middle';
    g.strokeStyle = '#161616'; g.beginPath(); g.moveTo(0, L.ruler[1] + 0.5); g.lineTo(W, L.ruler[1] + 0.5); g.stroke();
  }
  function drawStruct(L) {
    const src = structure(), [y0, y1] = L.struct;
    g.fillStyle = '#141418'; g.fillRect(GUT, y0, W - GUT, y1 - y0);
    g.save(); g.beginPath(); g.rect(GUT, y0, W - GUT, y1 - y0); g.clip();
    g.font = 'bold ' + (9.5 + 2.5 * L.k) + 'px ' + D.FONT;
    for (const s of src.sections) {
      const x0 = X(s.start), x1 = X(s.end); if (x1 < GUT || x0 > W) continue;
      g.globalAlpha = src.stale ? 0.4 : 0.9; g.fillStyle = s.color; g.fillRect(x0 + 0.5, y0 + 1, Math.max(1, x1 - x0 - 1), y1 - y0 - 2);
      g.globalAlpha = 1;
      const vx0 = Math.max(x0, GUT), w = Math.min(x1, W) - vx0;
      if (w > 14) { g.fillStyle = '#fff'; g.fillText(fit(s.name, w - 6), vx0 + 3, (y0 + y1) / 2 + 0.5); }
    }
    g.restore();
  }
  function fit(s, w) { if (g.measureText(s).width <= w) return s; let n = s.length; while (n > 1 && g.measureText(s.slice(0, n) + '…').width > w) n--; return n > 1 ? s.slice(0, n) + '…' : ''; }
  function visRegions() { const rs = S.regions; if (!rs.length) return [0, -1]; return [regionAt(rs, Math.max(0, S.win.b0)), regionAt(rs, S.win.b0 + S.win.span)]; }
  const laneBg = l => (LINES.indexOf(l) % 2 ? '#1b1b1b' : '#1e1e1e');
  /** ラインの背景と、その上に薄く、分けた音の波形（読み込み中・無い時は背景だけ。打点より目立たせない＝棒が細い小さい形ではさらに薄く）。使わないパートの区間はこの後で薄くする（drawRegions） */
  function drawLanes(L, stale) {
    LINES.forEach(l => {
      const [y0, y1] = L.lines[l];
      g.fillStyle = laneBg(l); g.fillRect(GUT, y0, W - GUT, y1 - y0);
      if (D.waves) D.waves.draw(g, l, { x: GUT, y: y0, w: W - GUT, h: y1 - y0 }, S.win, { color: LINE_COL[l], alpha: (0.14 + 0.1 * L.k) * (stale ? 0.6 : 1), pad: 2 + 2 * L.k, dpr: DPR });
    });
  }
  function drawRegions(L, c) {
    const [i0, i1] = visRegions(), [ry0, ry1] = L.reg, ly0 = L.lines[LINES[0]][0], ly1 = L.lines[LINES[LINES.length - 1]][1];
    g.font = 'bold ' + (10 + 2 * L.k) + 'px ' + D.FONT;
    for (let i = i0; i <= i1; i++) {
      const r = S.regions[i], [b0, b1] = regionSpan(S.regions, i), x0 = Math.max(GUT - 2, X(b0)), x1 = Math.min(W + 2, Number.isFinite(b1) ? X(b1) : W + 2);
      const sel = S.sel.has(i);
      // オフのパートは波形を薄く（背景の色を重ねる）してから暗く・選んだ区間はうっすら紫
      for (const l of LINES) {
        if (r.use[l].on) continue;
        const [y0, y1] = L.lines[l];
        g.globalAlpha = 0.5 - 0.2 * L.k; g.fillStyle = laneBg(l); g.fillRect(x0, y0, x1 - x0, y1 - y0); g.globalAlpha = 1;
        g.fillStyle = 'rgba(0,0,0,.32)'; g.fillRect(x0, y0, x1 - x0, y1 - y0);
      }
      if (sel) { g.fillStyle = 'rgba(129,96,227,.13)'; g.fillRect(x0, ly0, x1 - x0, ly1 - ly0); }
      // 区間の行
      g.globalAlpha = sel ? 1 : 0.62; g.fillStyle = keyColor(r.key); g.fillRect(x0 + 1, ry0 + 2, Math.max(1, x1 - x0 - 2), ry1 - ry0 - 4); g.globalAlpha = 1;
      if (sel) { g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.strokeRect(x0 + 1.5, ry0 + 2.5, Math.max(1, x1 - x0 - 3), ry1 - ry0 - 5); g.lineWidth = 1; }
      const vx0 = Math.max(x0, GUT), w = Math.min(x1, W) - vx0, n = c ? c.counts[i] || 0 : 0;
      const label = (r.key ? r.key + ' · ' : '') + n;
      if (w > 18) { g.fillStyle = '#fff'; g.fillText(fit(label, w - 8), vx0 + 4, (ry0 + ry1) / 2 + 0.5); }
      // 区間の境目（中身の下端まで・画素の列にそろえる）
      const bx = X(b0);
      if (i > 0 && bx >= GUT) inPx(d => { const lw = Math.max(1, Math.round(d)), ya = Math.round(ry0 * d);
        g.fillStyle = 'rgba(255,255,255,.22)'; g.fillRect(Math.round(bx * d) - (lw >> 1), ya, lw, Math.round(L.bottom * d) - ya); });
    }
  }
  /** ラインの上の拍の線（小節は濃く）。小さい形には無く、大きくなるほどはっきり（棒と棒・箱と箱の間が広くなる＝どの拍かを見分ける） */
  function drawBeats(L, ppb) {
    const st = beatLineStep(ppb), b1 = S.win.b0 + S.win.span;
    inPx(d => {
      const lw = Math.max(1, Math.round(d)), ya = Math.round(L.lines[LINES[0]][0] * d), yh = Math.round(L.lines[LINES[LINES.length - 1]][1] * d) - ya;
      g.fillStyle = '#fff';
      for (let b = Math.ceil((S.win.b0 - 1e-6) / st) * st; b <= b1; b += st) { g.globalAlpha = (b % 4 === 0 ? 0.1 : 0.04) * L.k; g.fillRect(Math.round(X(b) * d) - (lw >> 1), ya, lw, yh); }
    });
  }
  function drawOnsets(L, c, snap, stale) {
    const [i0, i1] = visRegions(), qw0 = Math.floor(S.win.b0 * Q) - 1, qw1 = Math.ceil((S.win.b0 + S.win.span) * Q) + 2;
    inPx(d => {   // 画素の目盛りへの切り替えは 1 回だけ（区間×種類ごとに切り替えると、縮小して区間が多い時に重い）
      for (const line of LINES) {
        if (line === 'vocal' && L.boxes) { drawVocalBoxes(d, L, c, snap, stale); continue; }
        const [y0, y1] = L.lines[line], kinds = LINE_KINDS[line], nk = kinds.length, h = y1 - y0 - 5;
        for (let i = i0; i <= i1; i++) {
          const r = S.regions[i], [rq0, rq1] = regionQ(S.regions, i), qa = Math.max(qw0, rq0), qb = Math.min(qw1, rq1);
          for (let ki = 0; ki < nk; ki++) {
            const k = kinds[ki], base = y1 - 2 - ki * h / nk, sh = Math.min(BAR_MAX_H, h / nk - (nk > 1 ? 3 * L.k : 0));   // ドラムは下からキック・スネア・ハイハットの段（大きい形では段の間を空ける）
            const on = r.use[line].on && (line !== 'drums' || r.drum[k]);
            drawKind(d, snap.parts[k], c.flags[k], qa, qb, base, sh, KIND_COL[k], on, stale, L);
          }
        }
      }
    });
  }
  // 打点の棒: 高さ＝強さ（s/1000 × 段の高さ・最低 2px）・幅 bar（2〜3px）。位置・幅・高さはキャンバスの画素で決める（inPx）。同じ画素の列は一番高い物だけ
  // （ズームアウトしても描く数は画面の幅まで）。選んでいない弱い打点（歌の、前の音の続きに見える物）は半分の幅で控えめに・ふつうの物と同じ列には描かない
  // （下に重なってふつうの物が濃く見えるため）。選んだ弱い打点はふつうの選んだ打点と同じ
  function drawKind(d, P, F, qa, qb, base, sh, col, on, stale, L) {
    const lo = lowerBound(P.q, qa), hi = lowerBound(P.q, qb);
    if (lo >= hi) return;
    const cls = j => (F[j] === 1 ? 2 : weakOf(P, j) ? 0 : 1);
    const bw = Math.max(1, Math.round(L.bar * d)), ww = Math.max(1, bw >> 1), yb = Math.round(base * d), hmin = Math.max(1, Math.round(2 * d)), sd = sh * d / 1000;
    for (let pass = P.m ? 0 : 1; pass < 3; pass++) {   // 0＝選んでいない弱い打点（細い）→ 1＝選んでいない（薄い）→ 2＝選んだ（明るい・上に白い頭）
      const alpha = pass === 2 ? (stale ? 0.45 : 1) : (on ? 0.3 + 0.06 * L.k : 0.12 + 0.2 * L.k) * (stale ? 0.7 : 1), w = pass ? bw : ww, half = w >> 1;
      let lx = -1e9, lh = 0, hide = false;
      const flush = () => {
        if (!lh || hide) return;
        g.globalAlpha = alpha; g.fillStyle = col; g.fillRect(lx - half, yb - lh, w, lh);
        if (pass === 2) { g.fillStyle = '#fff'; g.globalAlpha = alpha * 0.85; g.fillRect(lx - half, yb - lh, w, Math.min(hmin, lh)); }
      };
      for (let j = lo; j < hi; j++) {
        const c = cls(j);
        if (c !== pass && pass) continue;
        const x = Math.round(X(P.q[j] / Q) * d);
        if (x !== lx) { flush(); lx = x; lh = 0; hide = false; }
        if (c !== pass) { hide = true; continue; }
        const hh = Math.max(hmin, Math.round(P.s[j] * sd)); if (hh > lh) lh = hh;
      }
      flush();
    }
  }
  // ---- 歌の箱（ラインが十分高い時・2026-12-20 利用者が選んだ案 2）: 縦＝音の高さ・横＝長さ・太さ＝強さ・始まりに白い印と細い縦の線 ----
  /** 箱の控え（寄せた結果が変わった時だけ作る）: 箱の並び・歌の高さの範囲・打点の番号 → 高さ */
  function voxOf(snap) {
    if (!S.vox || S.vox.snap !== snap) { const v = S.data.parts.vocal; S.vox = { snap, ...vocalBoxes(snap.parts.vocal), range: pitchRange(v), midi: v.midi }; }
    return S.vox;
  }
  /** i 番目の箱の場所（キャンバスの画素）{x, w, y: 縦の真ん中, h: 太さ}。幅は長さから決める（x と別に丸める＝スクロールで変わらない）。次の箱との間は 1px 以上空ける。
   *  高さの分からない物（0）は縦の真ん中・範囲の外の物は端 */
  function boxAt(L, V, i, d) {
    const P = V.snap.parts.vocal, j = V.j[i], b = V.q[i] / Q, ppb = (W - GUT) / S.win.span * d, [y0, y1] = L.lines.vocal, [lo, hi] = V.range;
    const room = i + 1 < V.q.length ? Math.round((V.q[i + 1] - V.q[i]) / Q * ppb) - Math.max(1, Math.round(d)) : Infinity;
    const w = Math.max(1, Math.min(room, Math.max(Math.round(6 * d), Math.round((V.end[i] - b) * ppb))));
    const m = V.midi[P.i[j]] / 10, f = m > 0 ? Math.max(0, Math.min(1, (m - lo) / (hi - lo))) : 0.5, pad = 12 * L.u;
    const h = Math.max(2, Math.round((3 + 8 * Math.max(0, Math.min(1, P.s[j] / 500 - 1))) * L.u * 0.8 * d));   // 強さ 0.5 以下＝3px 〜 1.0＝11px（大きい形）。歌の強さは 0.7〜1.0 に集まる
    return { x: Math.round(X(b) * d), w, y: Math.round((y1 - pad - f * (y1 - y0 - 2 * pad)) * d), h };
  }
  function drawVocalBoxes(d, L, c, snap, stale) {
    const V = voxOf(snap), F = c.flags.vocal, [i0, i1] = visRegions(), [y0, y1] = L.lines.vocal, col = KIND_COL.vocal;
    const from = Math.max(0, lowerBound(V.q, Math.floor(S.win.b0 * Q)) - 1), to = lowerBound(V.q, Math.ceil((S.win.b0 + S.win.span) * Q) + 2);   // 窓の左から続いている箱も
    const near = Math.max(0, Math.min(1, (W - GUT) / S.win.span / 12 - 0.5));   // 縮小した時（1 拍 18px 未満）は縦の線と白い印を薄く・6px で消す（線で埋まるため）
    const lw = Math.max(1, Math.round(d)), ya = Math.round(y0 * d), yh = Math.round((y1 - 1) * d) - ya, mw = Math.round((L.bar + 1) * d);
    for (let pass = 0; pass < 2; pass++) {   // 0＝まだ使っていない候補（空の枠・ふつうの物も弱い打点も同じ＝2026-12-21 利用者の決定）→ 1＝選んだ（明るい・弱い打点も同じ）
      let lx = -1e9;
      for (let ri = i0; ri <= i1; ri++) {
        const on = S.regions[ri].use.vocal.on, [q0, q1] = regionQ(S.regions, ri), dim = pass ? (stale ? 0.45 : 1) : (on ? 1 : 0.5) * (stale ? 0.7 : 1);
        for (let i = Math.max(from, lowerBound(V.q, q0)), e = Math.min(to, lowerBound(V.q, q1)); i < e; i++) {
          if ((F[V.j[i]] === 1 ? 1 : 0) !== pass) continue;
          const r = boxAt(L, V, i, d), top = r.y - (r.h >> 1); if (r.x === lx) continue;   // 縮小して同じ画素の列に重なる物は 1 つ
          lx = r.x;
          g.fillStyle = col;
          if (near > 0) { g.globalAlpha = dim * near * (pass ? 0.4 : 0.16); g.fillRect(r.x - (lw >> 1), ya, lw, yh); }
          if (!pass) {   // 空の枠（線の真ん中を画素にそろえる）。中が空かないほど狭い時（縮小）だけ薄い塗り
            const t2 = Math.max(1, Math.round(1.3 * d)), o = t2 / 2, hh = Math.max(Math.round(6 * d), r.h);
            if (r.w > 2 * t2) { g.globalAlpha = dim * 0.85; g.strokeStyle = col; g.lineWidth = t2; g.strokeRect(r.x + o, r.y - (hh >> 1) + o, r.w - t2, hh - t2); }
            else { g.globalAlpha = dim * 0.4; g.fillRect(r.x, r.y - (hh >> 1), r.w, hh); }
            continue;
          }
          g.globalAlpha = 0.85 * dim; g.fillRect(r.x, top, r.w, r.h);
          if (near > 0) { const mh = r.h + Math.round(8 * d * L.u * 0.8); g.fillStyle = '#fff'; g.globalAlpha = dim * near; g.fillRect(r.x - (mw >> 1), r.y - (mh >> 1), Math.min(mw, r.w + (mw >> 1)), mh); }
        }
      }
    }
  }
  function drawUsed(L, c, stale) {
    const [y0, y1] = L.used;
    g.fillStyle = USED_BG; g.fillRect(GUT, y0, W - GUT, L.bottom - y0);   // ボタンの段の右も続きの背景（棒は使う打点の行だけ）
    if (!c) return;
    const u = c.used, lo = lowerBound(u, Math.floor(S.win.b0 * Q) - 1), hi = lowerBound(u, Math.ceil((S.win.b0 + S.win.span) * Q) + 2);
    if (lo >= hi) return;
    inPx(d => {
      const bw = Math.max(1, Math.round(L.bar * d)), half = bw >> 1, ya = Math.round((y0 + L.pad) * d), yh = Math.round((y1 - L.pad) * d) - ya;
      g.fillStyle = '#ffd84a'; g.globalAlpha = stale ? 0.4 : 1;
      let lx = -1e9;
      for (let j = lo; j < hi; j++) { const x = Math.round(X(u[j] / Q) * d); if (x === lx) continue; lx = x; g.fillRect(x - half, ya, bw, yh); }
    });
  }
  // 左の溝: ラインの名前・オン/オフ・量のつまみ・ドラムの K/S/H（選んだ区間に効く。区間を選んでいなければ薄く）
  function drawGutter(L, c) {
    S.btns = [];
    g.fillStyle = '#1b1b1f'; g.fillRect(0, L.ruler[1], GUT, L.bottom - L.ruler[1]);
    g.strokeStyle = '#161616'; g.beginPath(); g.moveTo(GUT + 0.5, 0); g.lineTo(GUT + 0.5, L.bottom); g.stroke();
    const u = L.u;   // 文字と部品の倍率（大きい形で 1.25）。当たりも描いた大きさ（S.btns）
    g.fillStyle = '#9a9a9a';
    if (L.struct) { g.font = (9.5 + 2 * L.k) + 'px ' + D.FONT; g.fillText(t('on.gStruct', '構成'), 8, (L.struct[0] + L.struct[1]) / 2 + 0.5); }
    g.font = 'bold ' + (10 + 2 * L.k) + 'px ' + D.FONT;
    const ns = selList().length;
    g.fillText(fit(S.data ? tf('on.gRegions', '区間（選択 {n}）', { n: ns }) : t('on.gRegions0', '区間'), GUT - 12), 8, (L.reg[0] + L.reg[1]) / 2 + 0.5);
    const has = ns > 0 && !!S.data;
    for (const line of LINES) {
      const [y0, y1] = L.lines[line];
      g.fillStyle = '#1f1f24'; g.fillRect(0, y0, GUT, y1 - y0);
      g.strokeStyle = '#161616'; g.beginPath(); g.moveTo(0, y1 - 0.5); g.lineTo(GUT, y1 - 0.5); g.stroke();
      g.globalAlpha = has ? 1 : 0.45;
      const col = LINE_COL[line];
      // オン/オフ
      const onV = has ? selVals(r => (r.use[line].on ? 1 : 0)) : null;
      const sw = { kind: 'on', line, x: 6, y: y0 + 4, w: 22 * u, h: 12 * u }, sy = sw.y + sw.h / 2;
      g.fillStyle = onV && onV.hi ? (onV.mixed ? '#555' : col) : '#2d2d2d'; g.beginPath(); g.roundRect(sw.x, sw.y, sw.w, sw.h, sw.h / 2); g.fill();
      if (onV && onV.mixed) { g.fillStyle = col; g.beginPath(); g.roundRect(sw.x, sw.y, sw.w / 2, sw.h, [sw.h / 2, 0, 0, sw.h / 2]); g.fill(); }
      const kx = onV && onV.hi && !onV.mixed ? sw.x + sw.w - 7 * u : onV && onV.mixed ? sw.x + sw.w / 2 : sw.x + 7 * u;
      g.fillStyle = '#e8e8ee'; g.beginPath(); g.arc(kx, sy, 4.2 * u, 0, Math.PI * 2); g.fill();
      S.btns.push(sw);
      // 名前。ドラムの中身（K/S/H）は名前の右・ラインが十分高ければ名前の下の段
      const low = line === 'drums' && y1 - y0 >= 43 * u + 10, nx = sw.x + sw.w + 5;
      g.fillStyle = '#d6d6de'; g.font = 'bold ' + 10.5 * u + 'px ' + D.FONT;
      g.fillText(fit(t('on.line.' + line, LINE_JA[line]), (line === 'drums' && !low ? GUT - 52 : GUT - 7) - nx), nx, sy + 0.5);
      if (line === 'drums') {
        DRUM_KINDS.forEach((k, i) => {
          const z = low ? 14 * u : 14, b = { kind: 'drum', line, k, x: low ? 10 + i * (z + 5) : GUT - 52 + i * 16, y: low ? sw.y + sw.h + 5 : sy - 7, w: z, h: z };
          const v = has ? selVals(r => (r.drum[k] ? 1 : 0)) : null;
          g.fillStyle = v && v.hi && !v.mixed ? KIND_COL[k] : '#2d2d2d'; g.beginPath(); g.roundRect(b.x, b.y, b.w, b.h, 3); g.fill();
          if (v && v.mixed) { g.strokeStyle = KIND_COL[k]; g.lineWidth = 1.2; g.beginPath(); g.roundRect(b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1, 3); g.stroke(); g.lineWidth = 1; }
          g.fillStyle = v && v.hi && !v.mixed ? '#141414' : '#9a9a9a'; g.font = 'bold ' + 9 * z / 14 + 'px ' + D.FONT; g.textAlign = 'center';
          g.fillText(DRUM_LETTER[k], b.x + b.w / 2, b.y + b.h / 2 + 0.5); g.textAlign = 'left';
          S.btns.push(b);
        });
      }
      // 量のつまみ（選んだ区間で値が違えば、幅のある帯と白抜きのつまみ）。高いラインでも上の段のすぐ下に置く（離さない）
      const ty = Math.min(y1 - 9 * u, sw.y + sw.h + (low ? 14 * u + 5 : 0) + 14 * u), tx0 = 10, tx1 = GUT - SOLO_W * u - 12, tw = tx1 - tx0, th = 4 * u;   // 右端はパートの音を聞く 🎧（drawSolo）
      const av = has ? selVals(r => r.use[line].amt) : null, onAll = onV && onV.lo === 1;
      g.fillStyle = '#34343c'; g.beginPath(); g.roundRect(tx0, ty - th / 2, tw, th, th / 2); g.fill();
      if (av) {
        g.globalAlpha = (has ? 1 : 0.45) * (onAll ? 0.85 : 0.4);
        g.fillStyle = col; g.beginPath(); g.roundRect(tx0, ty - th / 2, Math.max(2, tw * av.lo), th, th / 2); g.fill();
        if (av.mixed) { g.globalAlpha = (has ? 1 : 0.45) * 0.45; g.fillRect(tx0 + tw * av.lo, ty - th, Math.max(2, tw * (av.hi - av.lo)), 2 * th); }
        g.globalAlpha = has ? 1 : 0.45;
        const kxx = tx0 + tw * av.avg;
        g.beginPath(); g.arc(kxx, ty, 5 * u, 0, Math.PI * 2);
        if (av.mixed) { g.fillStyle = '#1f1f24'; g.fill(); g.strokeStyle = '#e8e8ee'; g.lineWidth = 1.5; g.stroke(); g.lineWidth = 1; }
        else { g.fillStyle = onAll ? '#f2f2f6' : '#9a9aa2'; g.fill(); }
      }
      S.btns.push({ kind: 'amt', line, x: tx0 - 4, y: ty - 7 * u, w: tw + 8, h: 14 * u, tx0, tw });
      g.globalAlpha = 1;
      drawSolo(line, sw.y + sw.h + 2, y1, ty, u);
    }
    // 使う打点の行（再生すると試聴のクリックが鳴る位置）と、その入/切のボタン: 同じ背景と左端の黄の帯でひとまとまりに見せる（間に線を引かない）
    g.fillStyle = USED_BG; g.fillRect(0, L.used[0], GUT, L.bottom - L.used[0]);
    g.fillStyle = '#ffd84a'; g.fillRect(0, L.used[0], 2, L.bottom - L.used[0]);
    g.font = 'bold ' + (10 + 3 * L.k) + 'px ' + D.FONT;
    g.fillText(fit(tf('on.gUsed', '使う打点 {n}', { n: c ? c.used.length : 0 }), (L.click.small ? L.click.x : GUT) - 12), 8, (L.used[0] + L.used[1]) / 2 + 0.5);
    drawClickBtn(L.click, L.k);
  }
  /** ［♪ 打点を鳴らす］＝打点の試聴の入/切（場所は layout の L.click＝普段は「使う打点 n」のすぐ下）。文字と右端の小さなスイッチ（ラインのオン/オフと同じ形）で、
   *  入は黄の枠と黄のスイッチ・切は灰色。データが無くても切り替えられる */
  function drawClickBtn(at, k) {
    const on = clickOn(), b = { kind: 'click', line: null, x: at.x, y: at.y, w: at.w, h: at.h };
    g.fillStyle = on ? 'rgba(255,216,74,.16)' : '#26262c'; g.beginPath(); g.roundRect(b.x, b.y, b.w, b.h, b.h / 2); g.fill();
    g.strokeStyle = on ? '#ffd84a' : '#45454e'; g.lineWidth = 1; g.beginPath(); g.roundRect(b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1, (b.h - 1) / 2); g.stroke();
    const sw = { w: 18 + 2 * k, h: at.small ? 8 : 10 + 2 * k }, sx = b.x + b.w - sw.w - (at.small ? 2 : 4), sy = b.y + (b.h - sw.h) / 2;
    g.fillStyle = on ? '#ffd84a' : '#3a3a42'; g.beginPath(); g.roundRect(sx, sy, sw.w, sw.h, sw.h / 2); g.fill();
    g.fillStyle = on ? '#1a1a1a' : '#b8b8c0'; g.beginPath(); g.arc(on ? sx + sw.w - sw.h / 2 : sx + sw.h / 2, sy + sw.h / 2, at.small ? 2.8 : 3.4 + 0.8 * k, 0, Math.PI * 2); g.fill();
    g.font = 'bold ' + (10.5 + 0.6 * k) + 'px ' + D.FONT; g.fillStyle = on ? '#ffe27a' : '#d0d0d8';   // 溝の幅 128px に文字が収まる大きさまで
    g.fillText(at.small ? '♪' : fit(t('on.clickBtn', '♪ 打点を鳴らす'), sx - b.x - 12), b.x + (at.small ? 4 : 8), b.y + b.h / 2 + 0.5);
    S.btns.push(b);
  }
  /** パートの音を聞く 🎧（ソロ・js/onsets/stem-play.js）: 下の段（量のつまみ）の右端。押すとそのパートの音だけで再生（複数で混ぜる・もう一度で外す）。
   *  区間の選択・打点のデータが無くても押せる（薄くしない）。入＝パートの色・読み込み中＝パートの色の枠が明滅・切＝灰色。
   *  縦は上の段（オン/オフ＝top0 まで）の下からラインの下端の 2px 上まで（高さ 13×u・ラインが低い時は縮める＝LINE_MIN 28 で 8）＝上の段と重ならない */
  function drawSolo(line, top0, y1, ty, u) {
    const st = D.stems ? D.stems.state(line) : 'off', col = LINE_COL[line], on = st === 'on', wait = st === 'wait';
    const top = Math.max(top0, ty - 6.5 * u), h = Math.max(6, Math.min(13 * u, y1 - 2 - top));
    const b = { kind: 'solo', line, x: GUT - SOLO_W * u - 6, y: top, w: SOLO_W * u, h };
    g.fillStyle = on ? col : '#2d2d2d'; g.beginPath(); g.roundRect(b.x, b.y, b.w, b.h, 3); g.fill();
    if (wait) {
      g.globalAlpha = 0.5 + 0.5 * Math.abs(Math.sin(performance.now() / 260));
      g.strokeStyle = col; g.lineWidth = 1.2; g.beginPath(); g.roundRect(b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1, 3); g.stroke(); g.lineWidth = 1;
    }
    // ヘッドホン（頭の弧＋左右の耳あて・ボタンの高さに合わせて縮める）
    const cx = b.x + b.w / 2, cy = b.y + b.h / 2, k = h / 13, ic = on ? '#141414' : wait ? col : '#a8a8b0';
    g.strokeStyle = ic; g.fillStyle = ic; g.lineWidth = 1.3 * k;
    g.beginPath(); g.arc(cx, cy + k, 4 * k, Math.PI, 0); g.stroke();
    g.fillRect(cx - 5.3 * k, cy + 0.6 * k, 2.5 * k, 4 * k); g.fillRect(cx + 2.8 * k, cy + 0.6 * k, 2.5 * k, 4 * k);
    g.lineWidth = 1; g.globalAlpha = 1;
    S.btns.push(b);
  }
  function drawMsg(L, stale) {
    if (!S.data) return;   // データが無い時の中身（説明と大きなボタン）は HTML の #onsetEmpty（syncEmpty）
    let msg = '';
    if (S.snapErr && S.snapErr.id === S.id && stale) msg = tf('on.msgSnapErr', '⚠ 打点を今の目盛りへ寄せられませんでした（{code}）。打点は前の目盛りの位置です', { code: S.snapErr.code });
    else if (stale) msg = t('on.msgSnapping', '目盛りが変わったので、打点を寄せ直しています…');
    if (!msg) return;
    g.font = '11px ' + D.FONT;
    const w = Math.min(W - GUT - 16, g.measureText(msg).width + 16), x = W - w - 8, y = L.reg[0] + (L.reg[1] - L.reg[0] - 16) / 2;
    g.fillStyle = 'rgba(40,30,70,.92)'; g.fillRect(x, y, w, 16);
    g.fillStyle = '#f0eaff'; g.fillText(fit(msg, w - 10), x + 6, y + 8.5);
  }
  function syncStartBtn() { syncEmpty(); }   // データが無い時の中身（下の「打点のデータが無い時の中身」）

  // ---- マウス ----
  const local = e => { const r = cv.getBoundingClientRect(); return { sx: e.clientX - r.left, sy: e.clientY - r.top }; };
  const btnAt = (sx, sy) => S.btns.find(b => sx >= b.x && sx <= b.x + b.w && sy >= b.y && sy <= b.y + b.h) || null;
  const inRuler = sy => !S.L || sy < S.L.ruler[1];
  const inTimeline = sy => S.L && sy >= S.L.reg[0];
  const inRegRow = sy => !!S.L && sy >= S.L.reg[0] && sy < S.L.reg[1];
  /** y にあるライン（歌・ドラム・ベース・その他。無ければ null） */
  const lineAt = sy => (S.L && LINES.find(l => sy >= S.L.lines[l][0] && sy < S.L.lines[l][1])) || null;
  const inStruct = sy => S.L && S.L.struct && sy >= S.L.struct[0] && sy < S.L.struct[1];
  function sectionAt(b) { const src = structure(); return src ? src.sections.find(s => b >= s.start && b < s.end) || null : null; }
  cv.addEventListener('pointerdown', e => {
    const { sx, sy } = local(e);
    if (e.button === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) {   // 中ドラッグ＝表示の移動（NLE と同じ）
      e.preventDefault();
      S.drag = { type: 'pan', sx, b0: S.win.b0, ppb: (W - GUT) / S.win.span };
      try { cv.setPointerCapture(e.pointerId); } catch (_) {}
      return;
    }
    if (e.button !== 0) return;
    if (sx < GUT) {
      const b = btnAt(sx, sy); if (!b) return;
      if (b.kind === 'click') { toggleClick(); return; }   // 試聴の入/切はデータが無くても切り替えられる
      if (b.kind === 'solo') { if (D.stems) D.stems.toggle(b.line); return; }   // パートの音を聞く（データ・区間の選択が無くても）
      if (!S.data) return;
      if (b.kind === 'on') toggleOn(b.line);
      else if (b.kind === 'drum') toggleDrum(b.k);
      else if (b.kind === 'amt') {
        if (needSel()) return;
        S.drag = { type: 'amt', line: b.line, b, first: true };
        amtDrag(sx);
        try { cv.setPointerCapture(e.pointerId); } catch (_) {}
      }
      return;
    }
    if (inRuler(sy)) {   // ルーラー＝その拍へ・ドラッグで動かす（NLE の数字の目盛りと同じ D.grab＝headGrab。動かす・離す・端で窓を送るは本体の側・再生中なら離した所から続ける）
      D.grab(e.clientX, cv); S.grab = true; D.setSeekHover(null);
      try { cv.setPointerCapture(e.pointerId); } catch (_) {}
      return;
    }
    if (!S.data || !S.regions.length) return;
    const b = Math.max(0, beatAt(sx));
    if (inStruct(sy)) { const s = sectionAt(b); if (s) { selectOnly(regionsIn(s.start, s.end)); S.anchor = regionAt(S.regions, s.start); } return; }
    if (!inTimeline(sy)) return;
    const ri = regionAt(S.regions, b);
    // 押す前の選択を覚える（ダブルクリックの 1 回目で選択がその区間だけになる＝ラインのダブルクリックは、1 回目の前の選択＝downPrev に押した区間が入っていれば
    // その選択全部へ効かせる。pointerdown の detail は Chromium では 0＝クリックの回数は分からないので、1 つ前の押下を控える）
    S.downPrev = S.downCur; S.downCur = { ri, sel: new Set(S.sel), anchor: S.anchor };
    const base = e.ctrlKey || e.metaKey || e.shiftKey ? new Set(S.sel) : new Set();
    if (e.shiftKey && S.anchor >= 0) { const a = Math.min(S.anchor, ri), z = Math.max(S.anchor, ri); for (let i = a; i <= z; i++) base.add(i); S.sel = base; }
    else if (e.ctrlKey || e.metaKey) { if (base.has(ri)) base.delete(ri); else base.add(ri); S.sel = base; S.anchor = ri; }
    else { S.sel = new Set([ri]); S.anchor = ri; }
    bump();
    S.drag = { type: 'sel', from: ri, base: e.shiftKey ? null : base, moved: false };
    D.freeze(true);
    try { cv.setPointerCapture(e.pointerId); } catch (_) {}
  });
  function amtDrag(sx) {
    const d = S.drag, b = d.b;
    // 積むのは実際に変わった最初の 1 回（押した所が今の値と同じ・端で 0/1 に丸まった時は、次に変わる時に積む＝ドラッグが履歴から漏れない）
    if (setAmt(d.line, (sx - b.tx0) / b.tw, d.first)) d.first = false;
  }
  cv.addEventListener('pointermove', e => {
    const { sx, sy } = local(e), d = S.drag;
    if (d && d.type === 'pan') { D.panTo(Math.max(0, d.b0 - (sx - d.sx) / d.ppb)); return; }
    if (d && d.type === 'amt') { amtDrag(sx); return; }
    const b = sx >= GUT ? Math.max(0, beatAt(sx)) : null;
    D.setHover(b);
    // 目盛りの上＝押すと再生位置が行く所（黄色の線・NLE の数字の目盛りと同じ tlSeekHover）。つかんでいる間・ボタンを押している間は出さない
    const onRuler = b != null && inRuler(sy);
    D.setSeekHover(onRuler && !S.grab && !e.buttons ? b : null);
    cv.style.cursor = onRuler || S.grab ? 'col-resize' : '';
    if (d && d.type === 'sel' && b != null && S.regions.length) {   // ドラッグ＝範囲を選ぶ
      const ri = regionAt(S.regions, b);
      if (ri !== d.from || d.moved) {
        d.moved = true;
        const sel = new Set(d.base || []), a = Math.min(d.from, ri), z = Math.max(d.from, ri);
        for (let i = a; i <= z; i++) sel.add(i);
        S.sel = sel; bump();
      }
    }
    const tip = tipAt(sx, sy, b);
    if (tip !== S.tip) { S.tip = tip; if (tip) cv.title = tip; else cv.removeAttribute('title'); }
  });
  const endDrag = () => { if (S.drag && S.drag.type === 'sel') D.freeze(false); S.drag = null; S.grab = false; };
  cv.addEventListener('pointerup', endDrag);
  cv.addEventListener('pointercancel', endDrag);
  cv.addEventListener('mouseleave', () => { if (!S.drag) D.setHover(null); D.setSeekHover(null); if (!S.grab) cv.style.cursor = ''; if (S.tip) { S.tip = ''; cv.removeAttribute('title'); } });
  // ダブルクリック: 構成の帯＝同じ番号のセクションの区間を全部・区間の行＝同じ記号の区間を全部・ライン＝そのパートの入/切（2026-12-13 利用者の要望）・
  // 溝のパートの名前＝同じ入/切（選んだ区間。スイッチ・K/S/H・つまみの上は 1 回ずつのクリックで効くので何もしない）
  cv.addEventListener('dblclick', e => {
    const { sx, sy } = local(e);
    if (!S.data || !S.regions.length) return;
    if (sx < GUT) { const line = lineAt(sy); if (line && !btnAt(sx, sy)) toggleOn(line); return; }
    const b = Math.max(0, beatAt(sx));
    if (inStruct(sy)) {   // 構成の帯のダブルクリック＝同じ番号のセクションの区間を全部
      const s = sectionAt(b); if (!s) return;
      const src = structure(), ids = new Set();
      for (const q of src.sections) if (q.key === s.key) for (const i of regionsIn(q.start, q.end)) ids.add(i);
      selectOnly([...ids]); return;
    }
    if (inRegRow(sy)) { selectSame(regionAt(S.regions, b)); return; }
    const line = lineAt(sy); if (line) toggleLineAt(regionAt(S.regions, b), line);
  });
  /** ラインのダブルクリック: 押した区間が 1 回目のクリックの前の選択に入っていれば、その選択の区間全部（選択を戻す）・入っていなければその区間だけを選んでから、
   *  そのパートを入/切（全部オンなら全部オフ・ほかは全部オン＝溝のスイッチと同じ。ドラムはドラム全体＝K/S/H の中身は変えない。履歴は 1 回） */
  function toggleLineAt(ri, line) {
    const pre = S.downPrev && S.downPrev.ri === ri ? S.downPrev : null;   // ダブルクリックの 1 回目の押下（の前の選択）
    if (pre && pre.sel.has(ri)) { S.sel = new Set([...pre.sel].filter(i => i < S.regions.length)); S.anchor = pre.anchor; }
    else { S.sel = new Set([ri]); S.anchor = ri; }
    S.downPrev = S.downCur = null; bump();
    toggleOn(line);
  }
  cv.addEventListener('contextmenu', e => {
    e.preventDefault();
    const { sx, sy } = local(e);
    if (sx < GUT || inRuler(sy)) return;
    D.showMenu(e.clientX, e.clientY, menuItems(Math.max(0, beatAt(sx))));
  });
  cv.addEventListener('wheel', D.wheel, { passive: false });   // 素＝時間移動・Ctrl＝ズーム（NLE・Music と同じ）
  if (startBtn) startBtn.addEventListener('click', () => D.analyze());
  function menuItems(b) {
    const it = [];
    if (S.data && S.regions.length) {
      const ri = regionAt(S.regions, b), sb = D.snapV(b);
      if (!S.sel.has(ri)) { S.sel = new Set([ri]); S.anchor = ri; bump(); }   // 選んでいない区間の上の右クリック＝その区間を選ぶ
      it.push([tf('on.m.split', 'ここで区間を分ける（拍 {b}）', { b: fmtB(sb) }), () => splitAt(sb)],
        [t('on.m.join', '選んだ区間をつなぐ'), joinSel],
        [t('on.m.same', '同じ記号の区間を全部選ぶ'), () => selectSame(ri)],
        [t('on.m.copySame', 'この区間の選び方を、同じ記号の区間へ写す'), () => copyToSame(ri)],
        ['---'],
        [t('on.m.reset', '区間を既定に戻す（構成の細かい区切り・無ければ 8 小節ごと）'), resetRegions],
        [t('on.m.reanalyze', '打点を解析し直す'), () => D.analyze()],
        [t('on.m.clear', '打点のデータを消す'), clearData]);
    } else it.push([t('on.m.analyze', '打点を解析'), () => D.analyze()]);
    return it;
  }
  function tipAt(sx, sy, b) {
    if (sx < GUT) {
      const bt = btnAt(sx, sy);
      if (!bt) { const l = lineAt(sy); return l ? tf('on.tipName', '{name}: ダブルクリック（か左のスイッチ）＝選んだ区間でこのパートの打点を使う／使わない', { name: t('on.line.' + l, LINE_JA[l]) }) : ''; }
      if (bt.kind === 'solo') return D.stems ? D.stems.tip(bt.line) : '';
      if (bt.kind === 'click') return tf('on.tipClick', '打点を鳴らす（{state}）: 打点モードで再生すると、曲と一緒に使う打点（黄色の行）の位置でクリックが鳴ります（NLE・INFO では鳴りません）。音量は環境設定の音量「打点の試聴の音量」',
        { state: clickOn() ? t('on.clickStOn', '入') : t('on.clickStOff', '切') });
      const name = t('on.line.' + bt.line, LINE_JA[bt.line]);
      if (bt.kind === 'on') return tf('on.tipOn', '{name}: 選んだ区間でこのパートの打点を使う／使わない', { name });
      if (bt.kind === 'drum') return tf('on.tipDrum', 'ドラムの {kind}（{k}）を使う／使わない（選んだ区間）', { kind: t('on.drum.' + bt.k, DRUM_JA[bt.k]), k: DRUM_LETTER[bt.k] });
      const v = S.sel.size ? selVals(r => r.use[bt.line].amt) : null;
      return tf('on.tipAmt', '{name} の量（選んだ区間）: 右へ＝打点が増える・左へ＝減る{val}', { name, val: v ? ' ／ ' + (v.mixed ? Math.round(v.lo * 100) + '〜' + Math.round(v.hi * 100) : Math.round(v.avg * 100)) + '%' : '' })
        + (bt.line === 'vocal' ? '\n' + t('on.tipAmtWeak', '空の枠（低い欄では薄い線）＝まだ使っていない候補。上げると使えます（50% より上では、前の音の続きに見える歌も入ります）') : '');   // 弱い打点は歌だけ（寄せた結果の m）
    }
    if (!S.data || b == null || !S.L) return '';
    if (inStruct(sy)) { const s = sectionAt(b); return s ? tf('on.tipStruct', '{name}: クリック＝このセクションの区間を選ぶ／ダブルクリック＝同じ番号のセクション全部', { name: s.name }) : ''; }
    if (sy < S.L.reg[0] || sy >= S.L.bottom) return '';
    if (sy >= S.L.used[0]) return t('on.tipUsed', '使う打点（黄）: 分割「打点」のホイール・←→ が飛ぶ先。左の［♪ 打点を鳴らす］を入れて再生すると、曲と一緒にここでクリックが鳴ります');
    const i = regionAt(S.regions, b), r = S.regions[i], [b0, b1] = regionSpan(S.regions, i), c = comp(), line = lineAt(sy);
    const uses = LINES.filter(l => r.use[l].on).map(l => t('on.line.' + l, LINE_JA[l]) + ' ' + Math.round(r.use[l].amt * 100) + '%').join(t('ana.sep', '・')) || t('on.tipNone', '使うパート無し（自分で取る）');
    const v = { i: i + 1, key: r.key ? tf('on.tipKey', '（記号 {k}）', { k: r.key }) : '', s: fmtB(b0), e: Number.isFinite(b1) ? fmtB(b1) : '…', n: c.counts[i] || 0, uses };
    if (line) return tf('on.tipLine', '区間 {i}{key}・拍 {s}〜{e}・使う打点 {n}\n{uses}\nクリック＝選ぶ（Shift＝範囲・Ctrl＝足す）／ダブルクリック＝{name} を使う／使わない（選んだ区間）／右クリック＝分ける・つなぐ',
      { ...v, name: t('on.line.' + line, LINE_JA[line]) }) + (line === 'vocal' && S.L.boxes ? '\n' + t('on.tipBoxes', '箱の高さ＝音の高さ・横の長さ＝音の長さ・太さ＝強さ。空の枠＝まだ使っていない候補（量を上げると使えます）') : '');
    return tf('on.tipRegion', '区間 {i}{key}・拍 {s}〜{e}・使う打点 {n}\n{uses}\nクリック＝選ぶ（Shift＝範囲・Ctrl＝足す）／ダブルクリック＝同じ記号を全部／右クリック＝分ける・つなぐ', v);
  }

  // ---- 曲をパートに分ける部品を入れる画面（js/onsets/sep-install-dialog.js・docs/開発メモ/打点.md「部品を入れる画面」） ----
  const sep = installSepInstall({ t, tf, showErr: D.showErr, showOk: D.showOk, onClose: () => { S.sepDlg = null; },
    onStatus: packSeen, onInstalled: () => { if (D.sepInstalled) D.sepInstalled(); } });   // 状態の控え・入れ終わったら「今の曲の打点の解析を始めますか？」
  { const b = document.getElementById('sepInstallBtn'); if (b) b.addEventListener('click', () => openSepInstall(false, true)); }   // 環境設定の「打点の解析の部品…」
  /** 部品を入れる画面を開く。auto＝曲の解析の続きで部品が無かった（この起動で 2 回目からは短い知らせだけ）・menu＝メニュー・環境設定から（「まだ使えません」の頭の文を出さない）。
   *  部品が無い（no-separator）時は auto が true／false（打点モードの［打点を解析］）で呼ばれる */
  function openSepInstall(auto, menu) {
    if (S.sepDlg) return;
    if (auto && S.sepShownAuto) { D.showErr(t('on.sep.short', '打点の解析は使えません（曲をパートに分ける部品が入っていません）')); return; }
    if (auto) S.sepShownAuto = true;
    S.sepDlg = { close: () => sep.close() };
    sep.open({ noSep: !menu });
  }

  // ---- 「打点も解析する」の既定と部品の状態の控え（2026-12-13・利用者と決めた流れ・docs/開発メモ/打点.md「曲の取り込みから打点の解析までの流れ」） ----
  // 部品の状態は /__separator/status を読むたびに控える（sep-install-dialog.js の onStatus＝起動時・部品を入れる画面・入れた／消した時・「曲を解析しますか？」・
  // 空の打点モードに入った時・環境設定を開いた時）。変わったら環境設定の行・空の打点モード・「曲を解析しますか？」（D.packChanged）を合わせる
  const autoNote = document.getElementById('onsetAnaNote'), autoReset = document.getElementById('onsetAnaAuto');
  /** 「打点も解析する」を自分で選ぶ（環境設定の行・「曲を解析しますか？」のチェック）。次からの既定にもなる（部品の有無では変わらなくなる） */
  function setAuto(on) { lsSet(SETTING_KEY, on ? '1' : '0'); syncSetting(); }
  /** 自分で選んだ値をやめて自動（部品が使えればオン）に戻す */
  function resetAuto() { try { localStorage.removeItem(SETTING_KEY); } catch (_) {} syncSetting(); }
  if (autoReset) autoReset.addEventListener('click', resetAuto);
  const NOTE = {   // 環境設定の行の右の文（[訳のキー, 日本語]）
    mine: ['set.onsetAnaMine', '自分で選んだ設定です（部品の有無では変わりません）'],
    on: ['set.onsetAnaAutoOn', '自動: 曲をパートに分ける部品が入っているので、オン'],
    off: ['set.onsetAnaAutoOff', '自動: 曲をパートに分ける部品が入っていないので、オフ（部品を入れると自動でオンになります）'],
    unknown: ['set.onsetAnaAutoUnknown', '自動: 曲をパートに分ける部品が入っていれば、オン'],
  };
  /** 環境設定の行（チェック＝今の値・右の文＝自動か自分で選んだか・［自動に戻す］は自分で選んだ時だけ）。文は data-i18n にも入れる＝言語を切り替えたら訳し直される */
  function syncSetting() {
    if (setChk) setChk.checked = autoOn();
    const mine = autoMine(), n = NOTE[mine ? 'mine' : !P.pack ? 'unknown' : P.pack.installed ? 'on' : 'off'];
    if (autoNote && autoNote.dataset.i18n !== n[0]) { autoNote.dataset.i18n = n[0]; autoNote.textContent = t(n[0], n[1]); }
    if (autoReset) autoReset.style.display = mine ? '' : 'none';
  }
  syncSetting();
  /** 部品の状態を控える（真偽値だけ）。変わった時だけ合わせる */
  function packSeen(p) {
    const next = { installed: !!p.installed, gpu: !!p.gpu, installing: !!p.installing };
    if (P.pack && P.pack.installed === next.installed && P.pack.gpu === next.gpu && P.pack.installing === next.installing) return;
    P.pack = next; P.emptyKey = '';
    syncSetting();
    if (D.packChanged) D.packChanged({ ...next });
  }
  /** 部品の状態を読み直す（答えは onStatus → packSeen で控える・読めなければ前の控えのまま） */
  function refreshPack() { return sep.packInfo(); }
  refreshPack();   // 起動時（読めるまでは「打点も解析する」の既定はオフ扱い）

  // ---- 打点のデータが無い時の中身（2026-12-13・利用者と決めた流れ）: 一言の説明（HTML の data-i18n）と大きなボタン。部品が使える（か状態が分からない）＝
  //      ［🎯 打点を解析］（打点の段だけ＝テンポ・構成はやり直さない・D.analyze）・入っていない＝［🧩 部品を入れる…］（部品を入れる画面）・入れている途中＝
  //      ［🧩 インストールの進み具合…］・曲が無い・解析中はその旨だけ。毎フレーム呼ばれる＝変わった時だけ書き換える（P.emptyKey） ----
  const emptyEl = document.getElementById('onsetEmpty'), emptyState = document.getElementById('onsetEmptyState'), emptySub = document.getElementById('onsetEmptySub');
  const sepBtn = document.getElementById('onsetSepBtn'), sepBtnTx = sepBtn && sepBtn.querySelector('span');
  if (sepBtn) sepBtn.addEventListener('click', () => openSepInstall(false));
  const EMPTY = {   // 種類 → [状態の文, 下の小さな文（無ければ null）]（[訳のキー, 日本語]）
    noSong: [['on.e.noSong', '曲がまだありません。先に曲を読み込んでください（MEDIA から Music へ入れるか、譜面作りのメニューの「{menu}」）。'], null],
    running: [['on.msgRunning', '打点を解析しています…（下の帯に進み具合）'], null],
    anaRunning: [['on.e.anaRunning', '曲を解析しています（下の帯に進み具合）。終わってから［🎯 打点を解析］を押せます。'], null],
    anaRunningOn: [['on.e.anaRunningOn', '曲を解析しています。構成の後に、続けて打点も解析します（下の帯に進み具合）。'], null],
    installing: [['on.e.installing', '曲をパートに分ける部品をインストールしています。終わると［🎯 打点を解析］で打点を拾えます。'], null],
    noSep: [['on.e.noSep', '打点を拾うには、曲をパートに分ける部品（CPU 版で約 1 GB・GPU 版で約 5 GB）のインストールが要ります。'], null],
    ready: [['on.e.ready', '打点だけを解析します（テンポ・構成はやり直しません。解析中も編集できます）。'], null],
    readyGpu: [['on.e.ready', '打点だけを解析します（テンポ・構成はやり直しません。解析中も編集できます）。'], ['on.e.timeGpu', '時間の目安: 3分の曲で30秒ほど（この PC の部品は GPU で動きます）']],
    readyCpu: [['on.e.ready', '打点だけを解析します（テンポ・構成はやり直しません。解析中も編集できます）。'], ['on.e.timeCpu', '時間の目安: 4分の曲で5〜10分ほど（この PC の部品は CPU で動きます）']],
  };
  /** 今出す中身の種類（'' ＝出さない＝打点モードでない・データがある） */
  function emptyKind() {
    if (!S.shown || S.data) return '';
    if (D.hasAudio && !D.hasAudio()) return 'noSong';
    const run = D.runInfo && D.runInfo();
    if (run) return run.stage === 'onsets' || run.only ? 'running' : run.onsets ? 'anaRunningOn' : 'anaRunning';
    const p = P.pack;
    if (p && p.installing) return 'installing';
    if (p && !p.installed) return 'noSep';
    return !p ? 'ready' : p.gpu ? 'readyGpu' : 'readyCpu';
  }
  const emptyShown = () => !!emptyEl && emptyEl.style.display !== 'none';
  function syncEmpty() {
    if (!emptyEl) return;
    const kind = emptyKind(), ent = EMPTY[kind];
    const text = ent ? tf(ent[0][0], ent[0][1], { menu: t('menu.loadSong', '音楽ファイルを読み込む…') }) : '';
    const key = kind + '|' + text;   // 言語を切り替えたら書き直す
    if (key === P.emptyKey) return;
    P.emptyKey = key;
    emptyEl.style.display = kind ? '' : 'none';
    emptyEl.dataset.kind = kind;
    if (!ent) return;
    emptyState.textContent = text;
    emptySub.textContent = ent[1] ? t(ent[1][0], ent[1][1]) : '';
    emptySub.style.display = ent[1] ? '' : 'none';
    if (startBtn) startBtn.style.display = kind.startsWith('ready') ? '' : 'none';
    if (sepBtn) {
      const on = kind === 'noSep' || kind === 'installing';
      sepBtn.style.display = on ? '' : 'none';
      const b = kind === 'installing' ? ['on.e.sepProg', '🧩 インストールの進み具合…'] : ['on.e.sepBtn', '🧩 部品を入れる…'];
      if (sepBtnTx) { sepBtnTx.dataset.i18n = b[0]; sepBtnTx.textContent = t(b[0], b[1]); }
    }
  }

  return {
    draw, tick, splitAt, joinSel, deselect, openSepInstall,
    /** 「打点も解析する」の今の値（自分で選んだ値か、選んでいなければ部品が使えるか）・自分で選んだか・自分で選ぶ（次からの既定） */
    autoOn, autoMine, setAuto,
    /** 曲をパートに分ける部品の状態の控え {installed, gpu, installing}（null＝まだ読めていない）・読み直す（Promise）・部品を入れる画面が出ているか */
    packNow: () => (P.pack ? { ...P.pack } : null), refreshPack, sepOpen: () => sep.isOpen(),
    /** 環境設定を開いた: 部品の状態を読み直して「打点も解析する」の行を合わせる */
    prefsOpened() { syncSetting(); refreshPack(); },
    /** 曲をパートに分ける部品を入れている途中か（打点の仕事を頼む前に確かめる・Promise） */
    sepBusy: () => sep.installing(),
    /** 曲をパートに分ける部品が使えるか・GPU で動くか（「曲を解析しますか？」の時間の目安・Promise。読めなければ null） */
    sepPack: () => sep.packInfo(),
    hasData: () => !!S.data,
    /** モードに入った・出た（入った時に何も選んでいなければ再生位置の区間を選ぶ） */
    shown(on) {
      S.shown = !!on;
      if (on) { resize(); if (S.data && S.regions.length && !S.sel.size) { const i = regionAt(S.regions, Math.max(0, D.cur())); S.sel = new Set([i]); S.anchor = i; bump(); }
        if (!S.data) refreshPack(); }   // データが無い＝中身のボタン（［打点を解析］か［部品を入れる］）を今の部品の状態で選ぶ
      else { S.drag = null; }
      syncStartBtn();
    },
    /** 曲の解析（song-analysis.js の打点の段）の結果が届いた: {onsets, snap}・grid＝頼んだ時の目盛り。区間は同じ音源なら今のまま */
    arrive(res, grid) {
      const r = checkOnsets(res && res.onsets);
      if (!r.ok) { console.warn('打点の形が違います:', r.why); D.showErr(tf('on.badData', '打点のデータの形が違うため使えませんでした（{why}）', { why: r.why })); return false; }
      const snap = cleanSnap(res.snap, r.onsets);
      if (D.waves) D.waves.refresh();   // 曲をパートに分けた直後かもしれない＝波形を取り直す
      D.snapshot();   // 届いた（置き換わった）のも Ctrl+Z で戻せる（履歴に積むのは番号だけ）
      setData(r.onsets, snap, gridKey(grid), true);
      D.dirty();
      const n = kindCounts(r.onsets);
      D.showOk(tf('on.arrived', '打点を拾いました（歌 {v}・ドラム {d}・ベース {b}・その他 {o}）。下の NLE の列の打点モード（見出しの「ONSET」・Tab）で区間ごとに使うパートと量を選べます',
        { v: n.vocal, d: n.kick + n.snare + n.hihat, b: n.bass, o: n.other }));
      return true;
    },
    /** プロジェクトへ保存する物: 打点の形そのまま＋pick（区間と選択）。データが無ければ undefined＝キーごと書かない */
    save() { return S.data ? { ...S.data, pick: packPick(S.regions) } : undefined; },
    /** プロジェクト（ファイル由来）から: 打点の形は onset_snap.check_onsets と同じ確かめ・pick は checkPick（おかしければ既定の区間） */
    load(raw) {
      S.data = null; S.id = 0; S.regions = []; S.sel = new Set(); S.anchor = -1; S.snapErr = null; S.autoPend = 0; bump();
      if (raw == null) return;
      const r = checkOnsets(raw);
      if (!r.ok) { console.warn('打点のデータを読みませんでした:', r.why); D.showErr(tf('on.badFile', 'プロジェクトの打点のデータの形が違うため、読み込みませんでした（{why}）', { why: r.why })); return; }
      setData(r.onsets, null, '', false);   // 既定の区間（pick が無い・使えない時。初めの選択は寄せ直した結果が届いてから＝autoPend）
      const pick = checkPick(raw.pick);
      if (pick) { S.regions = pick; S.autoPend = 0; }   // 保存した選択は上書きしない
      bump();
    },
    /** 新規・開く: 全部消す（履歴も消えるので番号→データの控えも消す） */
    reset() {
      S.data = null; S.id = 0; S.store.clear(); S.cache.clear(); S.regions = []; S.sel = new Set(); S.anchor = -1; S.autoPend = 0;
      S.snapping = null; S.snapErr = null; S.keyWait = null; S.prep.clear(); S.comp = null; S.vox = null; bump();
      if (S.sepDlg) S.sepDlg.close();
    },
    /** 未保存の判定（projSig）: 打点の形の小さな印＋区間と選択（データが無ければ undefined） */
    sig() { return S.data ? JSON.stringify({ o: onsetsSig(S.data), p: packPick(S.regions) }) : undefined; },
    /** 履歴の控え（'onset'）: データの番号と区間・選択だけ */
    histDump() { return { id: S.data ? S.id : 0, pick: packPick(S.regions) }; },
    histLoad(v) {
      const id = v && Number.isInteger(v.id) ? v.id : 0, ons = id ? S.store.get(id) : null;
      S.data = ons || null; S.id = ons ? id : 0;
      S.regions = (ons && checkPick(v.pick)) || [];
      S.sel = new Set([...S.sel].filter(i => i < S.regions.length)); if (S.anchor >= S.regions.length) S.anchor = -1;
      S.snapErr = null; S.autoPend = 0; bump();   // 控えた選択のまま（初めの選択を待っていても入れない）
    },
    /** 使う打点（拍の昇順・同じ拍は 1 つ・拍＝q/12）。後の段階でホイールが飛ぶ先。今の目盛りで寄せた結果が無い間（寄せ直し中）は空 */
    usedBeats() { return S.data && fresh() ? comp().beats.slice() : []; },
    /** 分割「打点」の飛び方・置く拍・印・試聴が使う物（onset-data.js の navStep・navSnap）: {beats: 使う打点の拍（昇順・中の配列＝書き換えない・
     *  中身が変わると別の配列になる）, regions: 区間（書き換えない）}。今の目盛りで寄せた結果が無い（寄せ直し中・データ無し）なら null */
    nav() { if (!S.data || !fresh()) return null; const c = comp(); return { beats: c.beats, regions: S.regions }; },
    /** 寄せ直しを待っているか（データはあるが今の目盛りの結果がまだ無い） */
    stale: () => !!S.data && !fresh(),
    /** 打点の試聴が入か */
    clickOn,
    /** 拍 beat の次（dir=1）・前（dir=-1）の使う打点（無ければ null） */
    usedNext(beat, dir) {
      const bs = S.data && fresh() ? comp().beats : null; if (!bs || !bs.length) return null;
      if (dir > 0) { const i = lowerBound(bs, beat + 1e-6); return i < bs.length ? bs[i] : null; }
      const i = lowerBound(bs, beat - 1e-6) - 1; return i >= 0 ? bs[i] : null;
    },
    /** 開発用の読み取り（tests）。値の複製だけ */
    dbg() {
      const c = S.data ? comp() : null;
      return JSON.parse(JSON.stringify({ shown: S.shown, has: !!S.data, id: S.id, audio: S.data ? S.data.audio : null, counts: kindCounts(S.data),
        regions: packPick(S.regions).regions, sel: selList(), fresh: !!S.data && fresh(), snapping: !!S.snapping, snapErr: S.snapErr ? S.snapErr.code : null,
        autoPend: !!S.autoPend,
        used: S.data && fresh() ? c.beats : [], usedAll: c ? c.beats : [], perRegion: c ? c.counts : [], stored: S.store.size, sepDlg: !!S.sepDlg,
        startBtn: !!(startBtn && emptyShown() && startBtn.style.display !== 'none'), autoOn: autoOn(), clickOn: clickOn(), title: cv.title || '',
        // データが無い時の中身（種類・［部品を入れる］が出ているか・状態の文）・部品の状態の控え・「打点も解析する」を自分で選んだか
        empty: emptyShown() ? emptyEl.dataset.kind : '', sepBtn: !!(sepBtn && emptyShown() && sepBtn.style.display !== 'none'),
        emptyText: emptyShown() ? emptyState.textContent : '', emptySub: emptyShown() ? emptySub.textContent : '', pack: P.pack, autoMine: autoMine(),
        // 溝の部品が出している値（選んだ区間の オン・量・ドラムの中身。値が違えば mixed）
        ctl: S.sel.size && S.data ? Object.fromEntries(LINES.map(l => [l, { on: selVals(r => (r.use[l].on ? 1 : 0)), amt: selVals(r => r.use[l].amt) }])) : null,
        drum: S.sel.size && S.data ? Object.fromEntries(DRUM_KINDS.map(k => [k, selVals(r => (r.drum[k] ? 1 : 0))])) : null }));
    },
    /** 画面の位置（ページ座標px）: 拍 beat の x・各行の y の範囲・溝の部品の矩形 */
    screen(beat) {
      const r = cv.getBoundingClientRect(), L = S.L || layout(), off = y => r.top + y;
      const lines = {}; for (const l of LINES) lines[l] = [off(L.lines[l][0]), off(L.lines[l][1])];
      return { x: beat == null ? null : r.left + X(beat), left: r.left, top: r.top, w: r.width, h: r.height, gut: GUT, dpr: DPR,
        ruler: off(L.ruler[1] / 2), struct: L.struct ? off((L.struct[0] + L.struct[1]) / 2) : null, reg: off((L.reg[0] + L.reg[1]) / 2), lines, used: off((L.used[0] + L.used[1]) / 2),
        usedRow: [off(L.used[0]), off(L.used[1])],
        bottom: off(L.bottom), lineH: L.lines[LINES[0]][1] - L.lines[LINES[0]][0], lineMin: LINE_MIN, lineMax: LINE_MAX, vocalMax: VOCAL_MAX, k: L.k, u: L.u, bar: L.bar,
        // 歌の箱（最後に描いた窓の範囲・CSS px）: b＝始まりの拍・m＝弱い打点の印・sel＝選んだか・midi・s＝強さ・x/y（縦の真ん中）/w/h
        boxes: !L.boxes || !S.vox || !S.data ? null : Array.from(S.vox.q, (q, i) => ({ i, b: q / Q })).filter(o => o.b >= S.win.b0 && o.b < S.win.b0 + S.win.span).map(({ i, b }) => {
          const P = S.vox.snap.parts.vocal, j = S.vox.j[i], o = boxAt(L, S.vox, i, DPR);
          return { b, end: S.vox.end[i], m: weakOf(P, j), sel: comp().flags.vocal[j] === 1, midi: S.vox.midi[P.i[j]], s: P.s[j], x: r.left + o.x / DPR, y: r.top + o.y / DPR, w: o.w / DPR, h: o.h / DPR }; }),
        btns: S.btns.map(b => ({ kind: b.kind, line: b.line, k: b.k || null, x: r.left + b.x, y: r.top + b.y, w: b.w, h: b.h })) };
    },
  };
}
