// 操作のモードの画面（2026-12-17）: 起動の時の「どちらで操作しますか」・環境設定の「操作モード」の行・拍の数字を入れて移動（ChroMapper モードの G）。
// モードを変える処理は editor-app.js の setOpMode。見た目は css/opmode.css。仕組みは docs/開発メモ/ChroMapperモード.md。
const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

/** D: t・tf・mode()（今のモード）・set(モード)・firstRun()→Promise（初めての人か）・asked()（もう選んだか） */
export function installOpDialogs(D) {
  const { t, tf } = D;
  const name = m => m === 'cm' ? t('op.cm', 'ChroMapper モード') : t('op.nlm', 'NLM オリジナルモード');

  // ---- 起動の時に 1 回だけ聞く ----
  async function askAtStart() {
    if (D.asked()) return;
    let first = false;
    try { first = await D.firstRun(); } catch (_) {}
    while (document.querySelector('#dirtyDlgBg, #updDlgBg, #busyDlgBg')) await sleep(300);   // ほかの画面が閉じてから
    if (D.asked()) return;   // 待っている間に環境設定で選んだ
    D.set(await modeDialog(first));
  }
  function modeDialog(first) {
    return new Promise(res => {
      const bg = mk('div'); bg.id = 'dirtyDlgBg';
      const dlg = mk('div', 'opAsk'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'opMode'; bg.appendChild(dlg);
      if (!first) dlg.appendChild(mk('div', 'oaNews', t('op.ask.news', 'ChroMapper のキーアサインモードを入れました。')));
      dlg.appendChild(mk('div', 'ddMsg oaTitle', t('op.ask.title', 'どちらで操作しますか？')));
      const done = m => { removeEventListener('keydown', onKey, true); bg.remove(); res(m); };
      const row = mk('div', 'oaRow'); dlg.appendChild(row);
      const card = (m, id, lines) => {
        const b = mk('button', 'oaCard'); b.type = 'button'; b.id = id;
        b.appendChild(mk('span', 'oaName', name(m)));
        for (const s of lines) b.appendChild(mk('span', 'oaLine', s));
        b.addEventListener('click', () => done(m)); row.appendChild(b); };
      card('nlm', 'opAskNlm', [
        ...(first ? [] : [t('op.ask.same', '今までと同じ操作です')]),
        t('op.ask.n1', '向きは Alt＋ホイール と V・B'),
        t('op.ask.n2', '右クリックで消す・置いた物はクリックで選ぶ'),
        t('op.ask.n3', '難易度は 1〜5・Ctrl＋ホイールでズーム')]);
      card('cm', 'opAskCm', [
        t('op.ask.c1', '向きは W / A / S / D・ブラシは 1〜5'),
        t('op.ask.c2', '右ボタンを押しながらカメラを動かす（消すのは Shift＋中クリック）'),
        t('op.ask.c3', '置いた物はクリックで置き換え・Shift＋クリックで選ぶ'),
        t('op.ask.c4', 'Ctrl＋ホイールで分割・中クリックで色の反転')]);
      dlg.appendChild(mk('div', 'oaNote', t('op.ask.later', '後から「環境設定」の「操作モード」で、いつでも変えられます。')));
      const onKey = e => {   // 起動の直後に急に出る＝Enter・Space では押さない（他の急に出る画面と同じ）。Esc＝NLM のまま（次からは聞かない）
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done('nlm'); return; }
        if (e.key === 'Enter' || e.key === ' ') e.preventDefault();
        e.stopPropagation();
      };
      addEventListener('keydown', onKey, true);
      document.body.appendChild(bg);
    });
  }

  // ---- 環境設定の「操作モード」の行（アプリケーション設定の一番上） ----
  const radios = [...document.querySelectorAll('input[name=opModeSel]')];
  for (const r of radios) r.addEventListener('change', () => { if (r.checked) D.set(r.value); });
  function syncPrefs() {
    for (const r of radios) r.checked = r.value === D.mode();
    const el = document.getElementById('keysModeNow'); if (el) el.textContent = tf('set.keysMode', '今の割り当て: {mode}（モードごとに別々に覚えます）', { mode: name(D.mode()) });
  }

  // ---- 拍の数字を入れて移動 ----
  /** → 入れた拍（やめた時は null） */
  function askBeat(now) {
    return new Promise(res => {
      const bg = mk('div'); bg.id = 'dirtyDlgBg';
      const dlg = mk('div', 'opBeat'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'goBeat'; bg.appendChild(dlg);
      const lb = mk('label', 'ddMsg', t('op.beat.msg', '移動する拍')); dlg.appendChild(lb);
      const inp = mk('input'); inp.type = 'number'; inp.min = '0'; inp.step = 'any'; inp.id = 'goBeatInp'; inp.value = String(Math.round(now * 1000) / 1000); lb.appendChild(inp);
      const row = mk('div', 'ddBtns'); dlg.appendChild(row);
      const done = v => { removeEventListener('keydown', onKey, true); bg.remove(); res(v); };
      const ok = () => { const v = parseFloat(inp.value); done(isFinite(v) ? Math.max(0, v) : null); };
      const b = (id, label, cls, fn) => { const e = mk('button', cls, label); e.type = 'button'; e.id = id; e.addEventListener('click', fn); row.appendChild(e); };
      b('goBeatCancel', t('word.cancel', 'キャンセル'), '', () => done(null));
      b('goBeatOk', t('op.beat.go', '移動'), 'pri', ok);
      const onKey = e => {
        if (e.key === 'Escape') { e.preventDefault(); done(null); }
        else if (e.key === 'Enter' && !e.isComposing && e.target.id !== 'goBeatCancel') { e.preventDefault(); ok(); }
        e.stopPropagation();
      };
      addEventListener('keydown', onKey, true);
      document.body.appendChild(bg); inp.focus(); inp.select();
    });
  }
  return { askAtStart, syncPrefs, askBeat, name };
}
