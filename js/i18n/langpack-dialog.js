// 言語パックの窓（環境設定の「言語 / Language」の［言語パック…］・2026-12-09。#dirtyDlg の様式・見た目は css/chrome.css）。
// 一覧（名前・記号・訳した数／全部・作者・合わせた版・同梱か入れた物か・捨てた訳の数・読めないファイル）・インストール・フォルダを開く・
// ひな形を書き出す。サーバーは serve.py の /__lang/*（langpack.py）。JS が送るのは設定の言語の記号・選んだファイルの名前と中身・
// ひな形の言語の記号だけ（場所は送らない＝書くファイルの名前はサーバーが記号から作る）。
// 一覧の名前・作者・版はパック（他人が作るファイル）由来＝createElement＋textContent だけで組み立てる（innerHTML を使わない）。
// 仕組みは docs/開発メモ/メニューと表示言語.md の「言語パック」。
const ERR = {   // サーバーの失敗の種類 → [訳のキー, 日本語]
  'bad-name': ['lp.err.badName', 'ファイルの名前は、言語を表す英数字の名前にしてください（例 ko.json・zh-Hant.json。使える字は英数字と - _）。ひな形は名前を変えてからインストールします'],
  'too-big': ['lp.err.tooBig', 'ファイルが大きすぎます（{mb}MB まで）'],
  'not-json': ['lp.err.notJson', '中身が JSON の形ではありません'],
  'not-object': ['lp.err.notObject', '言語パックの形ではありません（キーと訳を並べた JSON ではない）'],
  'empty': ['lp.err.empty', 'このアプリの訳が 1 つも入っていません'],
  'write-failed': ['lp.err.write', 'パックのフォルダに書き込めませんでした'],
  'bad-code': ['lp.err.badCode', 'その言語の記号は使えません'],
  'unreadable': ['lp.err.unreadable', 'ファイルを読めません'],
};

export function installLangPack(api) {
  // setting(): 今の設定（bsnm_lang・無い＝'auto'）・current(): 今の言語の記号・choose(code): 言語を切り替える（bsnm_lang に書いて訳し直す）→ Promise
  // reload(): 設定はそのままで今の言語の辞書を読み直す → Promise・listChanged(status): 一覧が変わった（環境設定の選びを作り直す）
  const { t, tf, setting, current, choose, reload, listChanged } = api;
  let bg = null, dlg = null, st = null, ask = null, note = null, onKey = null;

  const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const post = async (path, body, raw) => {
    const r = await fetch(path, raw ? { method: 'POST', headers: { 'X-NLM-Request': '1', 'Content-Type': 'application/octet-stream' }, body: raw }
      : { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-NLM-Request': '1' }, body: JSON.stringify(body || {}) });
    return r.json();
  };
  const errText = (code) => {
    const e = ERR[code];
    return e ? tf(e[0], e[1], { mb: Math.round(((st && st.maxFile) || 4194304) / 1048576) }) : tf('lp.err.other', '言語パックを扱えませんでした（{e}）', { e: String(code || '').slice(0, 60) });
  };
  const where = it => it.code === 'ja' && !it.user ? t('lp.whereBase', '標準（同梱）')
    : it.bundled && it.user ? t('lp.whereBoth', '同梱＋入れた物（重ねて使う）') : it.bundled ? t('lp.whereBundled', '同梱') : t('lp.whereUser', '入れた物');
  const nameOf = c => { const it = st && st.list && st.list.find(x => x.code === c); return it ? it.name : c; };

  async function refresh() {
    try { const j = await post('__lang/status', { lang: setting() }); if (j && j.ok) { st = j; if (listChanged) listChanged(j); } }
    catch (_) { note = { bad: true, text: errText('') }; }
  }

  function render() {
    if (!dlg) return;
    dlg.replaceChildren();
    dlg.append(mk('div', 'lpTitle', t('lp.title', '言語パック')),
      mk('div', 'lpLead', t('lp.lead', '画面の言語を増やしたり、文を言い換えたりする訳のファイル（言語パック）です。環境設定の「自動」は Windows の表示言語に合わせます（日本語なら日本語・それ以外は English）。ほかの言語は、訳す人が作った言語パック（例 ko.json）をインストールすると選べます。')));
    if (st && st.env) dlg.appendChild(mk('div', 'lpEnv', tf('lp.env', '今は環境変数 NLM_LANG で「{name}」に決めています（環境設定の選びは効きません）', { name: nameOf(st.lang) })));
    // 一覧
    const tbl = mk('table', 'lpList');
    const hr = mk('tr');
    for (const [k, d, cls] of [['lp.colName', '言語'], ['lp.colCode', '記号'], ['lp.colN', '訳した数／全部', 'num'], ['lp.colBy', '作者'], ['lp.colFor', '合わせた版'], ['lp.colWhere', '場所']])
      hr.appendChild(mk('th', cls || '', t(k, d)));
    tbl.appendChild(hr);
    for (const it of (st && st.list) || []) {
      const tr = mk('tr', it.code === (st && st.lang) ? 'on' : '');
      tr.dataset.code = it.code;
      const w = mk('td', 'lpWhere', where(it));
      if (it.problems) w.appendChild(mk('span', 'lpBad', ' ' + tf('lp.dropped', '使えない訳 {n} 個を読み飛ばし', { n: it.problems })));
      if (it.error) w.appendChild(mk('span', 'lpBad', ' ' + tf('lp.broken', '読めないファイルがあります（{why}）', { why: errText(it.error) })));
      const own = (cls, text) => { const e = mk('td', cls, text); e.dataset.i18nSkip = ''; return e; };   // パック由来の字（言語の名前はその言語の字のまま・英語の点検は見ない）
      tr.append(own('lpName', it.name), mk('td', 'lpCode', it.code), mk('td', 'num lpN', `${it.translated} / ${it.total}`),
        own('lpBy', it.author || ''), own('lpFor', it.for || ''), w);
      tbl.appendChild(tr);
    }
    const wrap = mk('div', 'lpListWrap'); wrap.appendChild(tbl); dlg.appendChild(wrap);
    // インストールした後に聞く
    if (ask) {
      const box = mk('div', 'lpAsk');
      box.appendChild(mk('div', 'lpAskMsg', tf('lp.installed', '「{name}」（{code}）をインストールしました（訳した数 {n}／全部 {total}）。',
        { name: ask.name, code: ask.code, n: ask.translated, total: ask.total })));
      if (ask.replaced) box.appendChild(mk('div', 'lpAskMsg', t('lp.replaced', '前の同じ言語のパックと置き換えました。')));
      if (ask.problems) box.appendChild(mk('div', 'lpAskMsg lpBad', tf('lp.droppedN', '使えない訳 {n} 個は読み飛ばします（形が違う・使えない字を含む）。', { n: ask.problems })));
      if (ask.code === current()) box.appendChild(mk('div', 'lpAskQ', t('lp.reapplied', '今の言語のパックなので、訳し直しました。')));
      else {
        const row = mk('div', 'lpAskRow');
        const no = mk('button', '', t('lp.no', '今はしない')); no.type = 'button'; no.id = 'lpAskNo';
        const yes = mk('button', 'pri', t('lp.yes', '切り替える')); yes.type = 'button'; yes.id = 'lpAskYes';
        no.addEventListener('click', () => { ask = null; render(); });
        yes.addEventListener('click', async () => { const c = ask.code; ask = null; await choose(c); await refresh(); render(); });
        row.append(mk('b', 'lpAskQ', t('lp.ask', 'この言語に切り替えますか？')), no, yes);
        box.appendChild(row);
      }
      dlg.appendChild(box);
    }
    const m = mk('div', 'lpMsg' + (note && note.bad ? ' bad' : ''), note ? note.text : '');
    dlg.appendChild(m);
    // ボタン
    const btns = mk('div', 'ddBtns lpBtns');
    const b = (id, key, def, tipKey, tip, fn, cls) => {
      const e = mk('button', cls || '', t(key, def)); e.type = 'button'; e.id = id;
      if (tipKey) e.title = t(tipKey, tip);
      e.addEventListener('click', fn); return e;
    };
    btns.append(
      b('lpInstall', 'lp.install', '言語パックをインストール…', 'lp.installTip', 'この PC にある言語パック（.json）を選んでインストールします（同じ言語のパックは置き換えます）', install),
      b('lpOpen', 'lp.open', 'パックのフォルダを開く', 'lp.openTip', 'インストールした言語パックとひな形を置くフォルダを開きます', openDir),
      b('lpTpl', 'lp.tpl', 'ひな形を書き出す', 'lp.tplTip', '訳す人に渡すファイル（訳す文ごとに日本語と英語の見本・今の言語の訳）をパックのフォルダに書き出します', template),
      mk('span', 'lpSp'),
      b('lpClose', 'lp.close', '閉じる', null, null, close, 'pri'));
    dlg.appendChild(btns);
  }

  async function install() {
    note = null;
    let file = null;
    try {
      const [fh] = await window.showOpenFilePicker({ types: [{ description: t('lp.fileType', '言語パック'), accept: { 'application/json': ['.json'] } }] });
      file = await fh.getFile();
    } catch (_) { return; }   // 選ばなかった
    if (!file) return;
    const max = (st && st.maxFile) || 4194304;
    if (file.size > max) { note = { bad: true, text: errText('too-big') }; render(); return; }
    try {
      const j = await post(`__lang/install?name=${encodeURIComponent(file.name)}&lang=${encodeURIComponent(setting())}`, null, await file.arrayBuffer());
      if (!j || !j.ok) { note = { bad: true, text: errText(j && j.error) }; render(); return; }
      if (j.status) { st = j.status; if (listChanged) listChanged(j.status); }
      ask = j;
      if (j.code === current()) { await reload(); await refresh(); }   // 今の言語のパックを入れ直した＝設定はそのままで、すぐ訳し直す
    } catch (_) { note = { bad: true, text: errText('') }; }
    render();
  }

  async function openDir() {
    try { const j = await post('__lang/open', {}); note = j && j.ok ? { text: t('lp.opened', 'パックのフォルダを開きました') } : { bad: true, text: errText(j && j.error) }; }
    catch (_) { note = { bad: true, text: errText('') }; }
    render();
  }

  async function template() {
    try {
      const j = await post('__lang/template', { code: current() });
      note = j && j.ok ? { text: tf('lp.tplDone', 'パックのフォルダに、ひな形 {name} を書き出しました（訳す文 {n} 個）。訳したら、名前を言語を表す名前（例 ko.json）に変えてからインストールします', { name: j.name, n: j.keys }) }
        : { bad: true, text: errText(j && j.error) };
    } catch (_) { note = { bad: true, text: errText('') }; }
    render();
  }

  async function open() {
    if (dlg) return;
    bg = mk('div'); bg.id = 'dirtyDlgBg';
    dlg = mk('div', 'langpack'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'langpack'; bg.appendChild(dlg);
    ask = null; note = null;
    onKey = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); return; } e.stopPropagation(); };   // 裏のショートカットを発火させない
    addEventListener('keydown', onKey, true);
    document.body.appendChild(bg);
    render();
    await refresh();
    render();
    const c = document.getElementById('lpClose'); if (c) c.focus();
  }

  function close() {
    if (onKey) removeEventListener('keydown', onKey, true);
    onKey = null;
    if (bg) bg.remove();
    bg = dlg = null; ask = null;
  }

  // 言語を切り替えた時（editor-app.js の loadLang）: 開いていれば今の言語で作り直す
  async function relabel() { if (!dlg) return; render(); await refresh(); render(); }   // すぐ今の言語で作り直し、一覧（今の言語の印）を聞き直してもう一度

  return { open, close, relabel, isOpen: () => !!dlg, state: () => (st ? JSON.parse(JSON.stringify({ lang: st.lang, list: st.list, ask, note })) : null) };
}
