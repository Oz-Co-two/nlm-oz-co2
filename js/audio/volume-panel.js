// 個別の音量（2026-12-17・利用者の要望「環境設定に行かないと音量を変えられないのは面倒」）:
//   右のフェーダー（#vol＝マスター）の上のボタン #volPanelBtn で開く小さなポップアップ #volPanel（縦のスライダーを横に並べる）と、環境設定の「音量設定」の行（#volRows・横のスライダー）。
// どちらも下の表 VOL_ROWS から作る＝音量を足す時は、ここに 1 行足す（ほかに要るのは editor-app.js の volCfg の初めの値と applyVolumes の倍率だけ）。
// 値は editor-app.js の volCfg の 1 つだけ。どのつまみを動かしても setVolume → applyVolumes → ここの sync で、フェーダー・ポップアップ・環境設定の表示がそろう。
// 聞こえ方だけを変える物で、書き出す曲（song.egg）には入らない（曲の音量補正 gainDb とは別物・docs/開発メモ/音と書き出し.md「環境設定の音量」）。

/** 音量の表: [volCfg のキー, 名前の訳のキー, 名前（日本語の予備）, ポップアップの短い名前の訳のキー, 短い名前（日本語の予備）]。この順で出す */
export const VOL_ROWS = [
  ['m', 'set.volMaster', 'マスター音量', 'vol.s.master', 'マスター'],
  ['mu', 'set.volMusic', 'ミュージック音量', 'vol.s.music', 'ミュージック'],
  ['n', 'set.volNotes', 'ノーツ音音量', 'vol.s.notes', 'ノーツ音'],
  ['mt', 'set.volMetro', 'メトロノーム音量', 'vol.s.metro', 'メトロノーム'],
  ['on', 'set.volOnset', '打点の試聴の音量', 'vol.s.onset', '打点'],   // 打点の試聴（打点モード・再生中のクリック・js/onsets/onset-click.js）
];
const GAP = 8;   // ボタンとの間・画面の端との間（画面の px）

/** D: t（訳）・cfg()（今の volCfg）・set(キー, 0〜100)（値を変える唯一の口＝editor-app.js の setVolume）・cssZoom・icon(名前)（icons/ の SVG・Promise） */
export function installVolumePanel(D) {
  const $ = id => document.getElementById(id);
  const btn = $('volPanelBtn'), panel = $('volPanel'), prefs = $('volRows'), fader = $('vol');
  const sync1 = [];   // つまみごとの「今の値に合わせる」
  const el = (tag, cls) => { const e = document.createElement(tag); if (cls) e.className = cls; return e; };
  const named = (e, key, ja) => { e.dataset.i18n = key; e.textContent = D.t(key, ja); return e; };   // data-i18n＝言語の読込・切替で訳し直す

  /** つまみと数字（どちらも volCfg の k を見る） */
  function slider(k) {
    const inp = el('input'), val = el('span');
    inp.type = 'range'; inp.min = '0'; inp.max = '100'; inp.dataset.vol = k;
    inp.addEventListener('input', () => D.set(k, +inp.value));
    sync1.push(() => { const v = D.cfg()[k]; inp.value = v; if (!val.querySelector('input')) val.textContent = inp.value; });   // 手入力の欄が出ている間は数字を書き換えない
    return { inp, val };
  }
  /** 環境設定の 1 行（名前・数字・横のスライダー）。前からの id（volM・volMVal…）を付ける（数字のダブルクリックの手入力は editor-app.js が .slRow に付ける） */
  function prefsRow([k, key, ja]) {
    const r = el('div', 'slRow'), tx = el('div', 't'), { inp, val } = slider(k);
    inp.id = 'vol' + k[0].toUpperCase() + k.slice(1); val.id = inp.id + 'Val';
    tx.append(named(el('span'), key, ja), ' ', val, '%');
    r.append(tx, inp);
    return r;
  }
  /** ポップアップの 1 本（上から数字・縦のスライダー・短い名前）。見た目は右のフェーダーと同じ（.vFader）。長い名前はツールチップに出す */
  function panelCol([k, key, ja, sKey, sJa]) {
    const c = el('div', 'vpCol'), num = el('div', 'vpVal'), { inp, val } = slider(k);
    c.dataset.i18nT = key; c.title = D.t(key, ja);
    inp.className = 'vFader'; num.append(val, '%');
    blurAfterDrag(inp);
    c.append(num, inp, named(el('div', 'vpName'), sKey, sJa));
    return c;
  }
  /** 数値のつまみを離したらフォーカスを外す（付いたままだと Space 等のショートカットが「入力中」として止まる） */
  const blurAfterDrag = inp => inp.addEventListener('pointerdown', () => {
    addEventListener('pointerup', () => inp.blur(), { once: true, capture: true }); });

  for (const d of VOL_ROWS) prefs.appendChild(prefsRow(d));
  const cols = el('div', 'vpCols');
  for (const d of VOL_ROWS) cols.appendChild(panelCol(d));
  panel.append(cols, named(el('div', 'vpNote'), 'vol.note', '聞こえ方だけが変わります（書き出す曲の音量は変わりません）'));
  blurAfterDrag(fader);
  D.icon('mixer').then(svg => { btn.innerHTML = svg; });   // 同梱の SVG

  const isOpen = () => panel.style.display === 'block';
  /** ボタンの左に、上をそろえて出す（画面の外へはみ出さない）。位置は画面の px で決めて、UI文字サイズ（CSS の zoom）で割って入れる */
  function place() {
    panel.style.left = panel.style.top = '0px';
    const b = btn.getBoundingClientRect(), r = panel.getBoundingClientRect(), z = D.cssZoom(panel);
    panel.style.left = Math.max(GAP, b.left - GAP - r.width) / z + 'px';
    panel.style.top = Math.max(GAP, Math.min(b.top, innerHeight - GAP - r.height)) / z + 'px';
  }
  function onDown(e) { if (!(panel.contains(e.target) || btn.contains(e.target))) close(); }   // 枠の外を押した（ボタンは下の click が閉じる）
  function onKey(e) {
    if (e.key !== 'Escape' || $('dirtyDlgBg')) return;   // 上に確認の画面が出ている間の Esc はそちらへ
    e.preventDefault(); e.stopPropagation(); close();    // 裏の Esc（LIGHTING を抜ける・選択を外す等）は動かさない
  }
  function open() {
    if (isOpen()) return;
    panel.style.display = 'block'; btn.classList.add('on'); place();
    addEventListener('pointerdown', onDown, true); addEventListener('keydown', onKey, true); addEventListener('resize', place);
  }
  function close() {
    if (!isOpen()) return;
    panel.style.display = 'none'; btn.classList.remove('on');
    removeEventListener('pointerdown', onDown, true); removeEventListener('keydown', onKey, true); removeEventListener('resize', place);
  }
  btn.addEventListener('click', () => { if (isOpen()) close(); else open(); btn.blur(); });   // フォーカスを残さない（Space は再生・停止のまま）

  return {
    close, isOpen,
    /** 全部の行の表示を今の値に合わせる（applyVolumes から） */
    sync() { for (const f of sync1) f(); },
  };
}
