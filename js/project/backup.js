// プロジェクトの控え（2026-12-17・利用者の決定）の画面側: 控えを送る時機・「バックアップから開く…」の画面・落ちた後の「バックアップから戻しますか」・環境設定の行。
// 置き場・形・片付け・落ちた回の見分けはサーバー（project_backup.py・serve.py の /__backup/*）。仕組みと理由は docs/開発メモ/プロジェクトと保存.md「プロジェクトの控え」。
//  - 送る時機: 保存に成功するたび（saved）・開いたファイルを初めて上書きする前の古い中身（before）・未保存の編集がある間は数分ごと（auto）。
//    自動の控えは、保存の中身を作る間だけ画面が止まるので、再生中・押している最中・他の画面が出ている間・操作の直後は避ける。
//    間隔は環境設定「自動バックアップ」（bsnm_bakAuto・初めの値 2 分＝落ちた時に失う量・オフ＝編集中の自動の控えだけを作らない）で、中身を作る時間が長い譜面では、
//    その 300 倍まで（上限 5 分）延ばす＝編集の時間の 0.3% まで（選んだ間隔の方が長ければ、選んだ間隔のまま）。
//    再生したまま編集し続けている時（ループ再生など）は、控えていない編集が選んだ間隔の 3 倍（上限 15 分）残ったら、再生中でも 1 回作る（playWait）。
//  - 控えに失敗しても保存は止めない（1 回だけ知らせる）。サーバーへは 1 つずつ順に送る（保存の後の「印を消す」が、先に送った自動の控えより前に着かないように）
//  - 送るのは種類・プロジェクトのファイル名・曲名・中身と、今の保存先の id（サーバーの表 PROJECTS の id・場所ではない）だけ。一覧の名前・曲名はファイル由来＝textContent だけで出す
//  - 落ちた後に戻す時、落ちた時の保存先（元のファイル）が分かっていて、その時のままなら、そこを保存先にして開く（次の保存は場所を聞かずに上書き・2026-12-18）。
//    元のファイルの場所・確かめはサーバー（serve.py の PROJECTS.recover）。画面へ来るのは様子（ok・changed・missing）と名前と id だけ
const HEAVY_MAX_MS = 5 * 60e3, COST_X = 300, CALM_MS = 1500, HEAVY_MS = 150, TICK_MS = 2000;   // HEAVY_MAX_MS・COST_X＝重い譜面で延ばす間隔の上限と倍率
const PLAY_X = 3, PLAY_MAX_MS = 15 * 60e3;   // 再生中でも 1 回作るまで（選んだ間隔の何倍か・上限。選んだ間隔より短くはしない）
const AUTO_KEY = 'bsnm_bakAuto', AUTO_DEFAULT = '2', AUTO_VALS = ['0', '1', '2', '5', '10'];   // 自動の控え（分ごと・0＝オフ）。キーが無い・知らない値＝2 分
const KEEP_KEY = 'bsnm_bakKeep', KEEP_DEFAULT = '6';   // 残す期間（か月・0＝削除しない）。キーが無い＝6 か月（project_backup.py の KEEP_DAYS と同じ値）
const ERR = {   // サーバーの失敗の種類 → 日本語（訳のキーは bak.err.<種類>）
  'too-large': 'プロジェクトが大きすぎます',
  'write-failed': 'バックアップのフォルダに書き込めません（空き容量・フォルダの権限を確かめてください）',
  'not-found': 'バックアップが見つかりません（片付けられたか、動かされたようです）',
  'broken': 'バックアップのファイルが壊れていて読めません',
  'bad-request': 'バックアップの形が正しくありません',
};
const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const lsGet = k => { try { return localStorage.getItem(k); } catch (_) { return null; } };
const sleep = ms => new Promise(r => setTimeout(r, ms));

/**
 * D: t・tf・lang()（今の言語の記号）・dirty()（未保存か）・sig()（未保存の確認が最後に作った中身の印。変わっていれば編集があった）・
 *    playing()・busy()（ドラッグ・貼り付けの途中・読み込み中など、中身を作ってはいけない時）・refreshCover()・build()（保存の中身の文字）・
 *    name()（プロジェクトのファイル名。無ければ ''）・song()（曲名）・target()（今のサーバーが書く保存先の id。無ければ ''）・confirmDiscard()・
 *    openProject(pj, 控え)（開く→{late: 遅れて入る物が入り終わるまで, over: 元のファイルを保存先にした時はその名前}。失敗は例外）・showOk・showErr
 */
export function installBackups(D) {
  const { t, tf } = D;
  const S = { lastAt: 0, since: 0, newAt: 0, lastSig: null, cost: 0, saves: 0, running: false, marked: false, pressed: 0, inputAt: 0, moveAt: 0, told: new Set(), err: null, n: { save: 0, auto: 0, before: 0 }, dlg: null, skipped: 0 };
  const errText = code => t('bak.err.' + code, ERR[code] || String(code || '?').slice(0, 60));
  let queue = Promise.resolve();

  // ---- 通信（1 つずつ順に） ----
  function send(act, body, raw) {
    const p = queue.then(async () => {
      const r = await fetch('__backup/' + act, raw != null
        ? { method: 'POST', headers: { 'X-NLM-Request': '1', 'Content-Type': 'application/octet-stream' }, body: raw }
        : { method: 'POST', headers: { 'X-NLM-Request': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
      if (act === 'read' && r.headers.get('X-NLM-File') === '1') return { ok: true, text: await r.text() };
      return r.json();
    });
    queue = p.catch(() => {});
    return p;
  }
  async function put(kind, text, name, song) {
    let r = null;
    // target＝今の保存先の id（自動の控えの時に、サーバーが落ちた回の印へ元のファイルの場所を入れる。中身を作ったのと同じ時の物＝auto は作った直後に呼ぶ）
    try { r = await send('put?m=' + encodeURIComponent(JSON.stringify({ kind, name: name == null ? D.name() : name, song: song == null ? D.song() : song, target: D.target() })), null, text); }
    catch (e) { r = { ok: false, error: 'write-failed' }; }
    if (r && r.ok) { S.err = null; S.n[kind]++; if (r.skipped) S.skipped++; return r; }
    S.err = (r && r.error) || '?';
    if (!S.told.has(S.err)) {   // 同じ理由は 1 回だけ（保存のたびに出さない）。保存そのものは終わっている
      S.told.add(S.err);
      D.showErr(kind === 'auto' ? tf('bak.autoFail', '編集中の自動バックアップを残せませんでした（{why}）', { why: errText(S.err) })
        : tf('bak.saveFail', 'プロジェクトのバックアップを残せませんでした（{why}）。保存そのものは、いつもどおり行います', { why: errText(S.err) }));
    }
    return null;
  }

  // ---- 自動の控え ----
  const autoNow = () => { const v = lsGet(AUTO_KEY); return AUTO_VALS.includes(v) ? v : AUTO_DEFAULT; };   // 読むたびに見る＝選び直したらすぐ効く
  const chosen = () => +autoNow() * 60e3;   // 選んだ間隔（0＝オフ）
  const interval = () => Math.max(chosen(), Math.min(HEAVY_MAX_MS, S.cost * COST_X));
  const waited = () => Date.now() - Math.max(S.lastAt, S.since);
  /** 再生中でも作るまでの長さ。数えるのは「控えていない編集ができてから」（S.newAt）＝長く手を止めた後に再生して編集し始めた所では、すぐには作らない */
  const playWait = () => Math.max(interval(), Math.min(PLAY_X * chosen(), PLAY_MAX_MS));
  /** 再生中に作ってよいか。曲の音は AudioContext に先に予約してある（editor-app.js の play()）ので、画面が止まっても途切れない。
   *  遅れるのは画面の動きと、描画のたびに鳴らす通過音・メトロノームだけ（ふつうの譜面で 10〜50ms） */
  const playOk = () => S.newAt > 0 && Date.now() - S.newAt >= playWait();
  /** 今なら画面が一瞬止まっても困らないか。押している最中・目盛りや物をつかんでいる間・他の画面が出ている間は必ず避ける。再生中も避けるが、続いている時は playWait で 1 回作る。
   *  操作の直後（重い譜面ではマウスを動かしている間も）は避けるが、ずっと続いている時は、間隔の 2 倍で諦めて残す */
  const calm = () => !S.pressed && (!D.playing() || playOk()) && !D.busy()
    && (waited() > interval() * 2 || (Date.now() - S.inputAt >= CALM_MS && (S.cost < HEAVY_MS || Date.now() - S.moveAt >= CALM_MS)));
  const due = () => chosen() > 0 && D.dirty() && waited() >= interval() && D.sig() !== S.lastSig;
  async function auto() {
    if (S.running) return;
    S.running = true;
    try {
      await D.refreshCover();
      if (!due() || !calm()) return;   // 待っている間に保存した・触り始めた・オフにした（次の機会に）
      const sig = D.sig(), t0 = performance.now(), text = D.build();
      S.cost = performance.now() - t0;
      S.lastAt = Date.now(); S.lastSig = sig; S.newAt = 0;
      const n = S.saves;
      if (await put('auto', text)) { S.marked = true; if (!D.dirty() || n !== S.saves) clearMark(); }   // 送っている間に保存した＝この控えは保存より古い
    } catch (e) { console.warn('自動の控え:', e); S.lastAt = Date.now(); }
    finally { S.running = false; }
  }
  function clearMark() { if (S.marked) { S.marked = false; send('clear').catch(() => {}); } }
  addEventListener('pointerdown', () => { S.pressed = 1; S.inputAt = Date.now(); }, { capture: true, passive: true });
  for (const ev of ['pointerup', 'pointercancel', 'blur']) addEventListener(ev, () => { S.pressed = 0; S.inputAt = Date.now(); }, { capture: true, passive: true });
  for (const ev of ['keydown', 'keyup', 'wheel']) addEventListener(ev, () => { S.inputAt = Date.now(); }, { capture: true, passive: true });
  addEventListener('pointermove', () => { S.moveAt = Date.now(); }, { capture: true, passive: true });
  setInterval(() => {
    if (!D.dirty() || D.sig() === S.lastSig) S.newAt = 0; else if (!S.newAt) S.newAt = Date.now();   // 控えていない編集ができた時刻
    if (due() && calm()) auto();
  }, TICK_MS);

  // ---- 日時・大きさの書き方（画面の言語で） ----
  function date(ms, opt) {
    const d = new Date(ms);
    try { return new Intl.DateTimeFormat(D.lang(), opt).format(d); } catch (_) { return new Intl.DateTimeFormat('en', opt).format(d); }
  }
  const dateRow = ms => date(ms, { year: 'numeric', month: 'numeric', day: 'numeric', weekday: 'short', hour: '2-digit', minute: '2-digit' });
  const dateLong = ms => date(ms, { month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' });
  const size = n => n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : Math.max(n ? 1 : 0, Math.round(n / 1e3)) + ' KB';
  const kindText = k => k === 'auto' ? t('bak.kAuto', '自動') : k === 'before' ? t('bak.kBefore', '上書きする前') : t('bak.kSave', '保存');
  const projText = n => n || t('bak.unsaved', '（保存前のプロジェクト）');

  // ---- 控えを開く ----
  /** 控え it（{id, at, kind, name}）を開く → 'ok'・'cancel'（未保存の確認でやめた）・'fail' */
  async function openItem(it) {
    if (!await D.confirmDiscard()) return 'cancel';
    let r = null;
    try { r = await send('read', { id: it.id }); } catch (_) {}
    if (!r || !r.ok) { D.showErr(tf('bak.openFail', 'バックアップを開けませんでした（{why}）', { why: errText((r && r.error) || 'not-found') })); return 'fail'; }
    let late = null, over = '';
    try {
      ({ late, over } = await D.openProject(JSON.parse(r.text), it));
    } catch (e) { console.warn('控えを開く:', e); D.showErr(tf('bak.openFail', 'バックアップを開けませんでした（{why}）', { why: errText('broken') })); return 'fail'; }
    S.lastSig = D.sig(); S.lastAt = Date.now();   // 開いた控えと同じ中身は、もう一度控えない（音源などを待つ前に取る＝待っている間の編集は次の自動の控えに残る）
    // 開いた後に落ちても、次に聞けるように（元のファイルを保存先にした時は、その場所も印に入れる＝続けて落ちても、また元のファイルへ戻せる）
    try { const m = await send('mark', { id: it.id, target: D.target() }); S.marked = !!(m && m.ok); if (!D.dirty()) clearMark(); } catch (_) {}
    if (!await late) return 'ok';   // 音源などが入り終わるのを待つ。その間に別のプロジェクトを開いた・新規にした時は知らせない
    const what = { name: projText(it.name), date: dateLong(it.at), file: over };
    D.showOk(over ? tf('bak.openedOver', '「{name}」のバックアップ（{date}）を開きました。まだ保存していません（保存すると、元のファイル「{file}」に上書きします）', what)
      : tf('bak.opened', '「{name}」のバックアップ（{date}）を開きました。まだ保存していません（保存する時は、場所を選びます）', what));
    return 'ok';
  }

  // ---- 「バックアップから開く…」の画面 ----
  async function openDialog() {
    if (S.dlg) return;
    const bg = mk('div'); bg.id = 'dirtyDlgBg';
    const dlg = mk('div', 'bakDlg'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'bakOpen'; bg.appendChild(dlg);
    const st = S.dlg = { projects: null, cur: 0, sel: null, err: null };
    const close = v => { if (S.dlg !== st) return; S.dlg = null; removeEventListener('keydown', onKey, true); bg.remove(); if (v) openItem(v); };
    const cur = () => (st.projects && st.projects[st.cur]) || null;
    const pick = () => { const p = cur(), it = p && p.items.find(x => x.id === st.sel); return it ? { ...it, name: p.name } : null; };
    function render() {
      dlg.replaceChildren(mk('div', 'bkTitle', t('bak.title', 'バックアップから開く')),
        mk('div', 'bkLead', t('bak.lead', '保存した時と、編集中の数分ごとに自動で残した、プロジェクトのバックアップです。開いても、元のファイルは変わりません（保存する時に場所を選びます）。')));
      const p = cur();
      if (st.projects && !st.projects.length || st.err) {
        dlg.appendChild(mk('div', 'bkEmpty' + (st.err ? ' bad' : ''), st.err || (chosen() ? t('bak.empty', 'バックアップはまだありません。プロジェクトを保存するか、数分編集すると残ります。')
          : t('bak.emptyOff', 'バックアップはまだありません。プロジェクトを保存すると残ります（編集中の自動バックアップは、環境設定でオフになっています）。'))));
      } else {
        const body = mk('div', 'bkBody'), left = mk('div', 'bkProjs'), right = mk('div', 'bkList');
        (st.projects || []).forEach((q, i) => {
          const b = mk('button', 'bkProj' + (i === st.cur ? ' on' : '')); b.type = 'button';
          const nm = mk('span', 'bkName', projText(q.name)); if (q.name) nm.dataset.i18nSkip = ''; nm.title = projText(q.name);   // 名前はファイル由来（英語の点検は見ない）
          b.append(nm, mk('span', 'bkSub', tf(q.items.length === 1 ? 'bak.projSub1' : 'bak.projSub', '{date}・{n} 件', { date: date(q.items[0].at, { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }), n: q.items.length })));
          b.addEventListener('click', () => { st.cur = i; st.sel = q.items[0].id; render(); });
          left.appendChild(b);
        });
        const tbl = mk('table'), hr = mk('tr');
        for (const [k, ja, cls] of [['bak.cDate', '日時'], ['bak.cKind', '種類'], ['bak.cSong', '曲名'], ['bak.cSize', '大きさ', 'num']]) hr.appendChild(mk('th', cls || '', t(k, ja)));
        tbl.appendChild(hr);
        for (const it of p ? p.items : []) {
          const tr = mk('tr', it.id === st.sel ? 'on' : ''); tr.dataset.id = it.id; tr.dataset.kind = it.kind;
          const song = mk('td', 'bkSong', it.song || ''); song.dataset.i18nSkip = ''; song.title = it.song || '';
          tr.append(mk('td', 'bkDate', dateRow(it.at)), mk('td', 'bkKind k-' + it.kind, kindText(it.kind)), song, mk('td', 'num', size(it.size)));
          tr.addEventListener('click', () => { st.sel = it.id; mark(); });
          tr.addEventListener('dblclick', () => { st.sel = it.id; close(pick()); });
          tbl.appendChild(tr);
        }
        right.appendChild(tbl); body.append(left, right); dlg.appendChild(body);
      }
      const btns = mk('div', 'ddBtns');
      const b = (id, label, cls, fn) => { const e = mk('button', cls, label); e.type = 'button'; e.id = id; e.addEventListener('click', fn); btns.appendChild(e); return e; };
      b('bakOpenDirBtn', t('set.bakOpen', 'フォルダを開く'), 'bkDir', openDir);
      b('bakCancel', t('word.cancel', 'キャンセル'), '', () => close(null));
      const ok = b('bakOk', t('bak.ok', 'このバックアップを開く'), 'pri', () => { const it = pick(); if (it) close(it); });
      ok.disabled = !pick();
      dlg.appendChild(btns);
      const on = dlg.querySelector('.bkList tr.on'); if (on) on.scrollIntoView({ block: 'nearest' });
    }
    function mark() { for (const tr of dlg.querySelectorAll('.bkList tr[data-id]')) tr.classList.toggle('on', tr.dataset.id === st.sel);
      const on = dlg.querySelector('.bkList tr.on'); if (on) on.scrollIntoView({ block: 'nearest' });
      const ok = document.getElementById('bakOk'); if (ok) ok.disabled = !pick(); }
    const onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(null); return; }
      const p = cur(), dn = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
      if (dn && p) { e.preventDefault(); const i = p.items.findIndex(x => x.id === st.sel); st.sel = p.items[Math.max(0, Math.min(p.items.length - 1, i + dn))].id; mark(); }
      if (e.key === 'Enter' && !(e.target && e.target.tagName === 'BUTTON')) { e.preventDefault(); const it = pick(); if (it) close(it); }
      e.stopPropagation();   // 裏のショートカットを発火させない
    };
    addEventListener('keydown', onKey, true);
    document.body.appendChild(bg);
    render();
    let j = null;
    try { j = await send('list'); } catch (_) {}
    if (S.dlg !== st) return;
    if (j && j.ok) {
      st.projects = j.projects;
      const nm = D.name().toLowerCase(), i = nm ? j.projects.findIndex(p => p.name.toLowerCase() === nm) : -1;   // 今のプロジェクトの控えから見せる（無ければ一番新しい物）
      st.cur = Math.max(0, i); st.sel = j.projects.length ? j.projects[st.cur].items[0].id : null;
    } else { st.projects = []; st.err = tf('bak.listFail', 'バックアップの一覧を読めませんでした（{why}）', { why: errText((j && j.error) || 'not-found') }); }
    render();
  }
  async function openDir() {
    let j = null;
    try { j = await send('open'); } catch (_) {}
    if (!j || !j.ok) D.showErr(tf('bak.dirFail', 'バックアップのフォルダを開けませんでした（{why}）', { why: errText((j && j.error) || 'write-failed') }));
  }

  // ---- 落ちた後の「バックアップから戻しますか」（起動の時に 1 回・exe 版だけ＝サーバーが見分ける） ----
  async function whenFree() {   // 他の画面（ライトの多い譜面の警告など）が閉じるのを待つ
    while (document.querySelector('#dirtyDlgBg, #updDlgBg, #busyDlgBg')) await sleep(300);
  }
  async function askRecover() {
    let j = null;
    try { j = await send('pending'); } catch (_) {}
    if (!j || !j.ok || !j.ask) return;
    await whenFree();
    if (await recoverDialog(j) && await openItem(j.ask) === 'cancel') return;   // 未保存の確認でやめた＝答えていない（次の起動でもう一度聞く）
    try { await send('answer'); } catch (_) {}
  }
  function recoverDialog({ ask, more }) {
    return new Promise(res => {
      const bg = mk('div'); bg.id = 'dirtyDlgBg';
      const dlg = mk('div', 'bakRec'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'bakRecover'; bg.appendChild(dlg);
      dlg.appendChild(mk('div', 'ddMsg bkAsk', tf('bak.rec.msg', '前回、保存しないまま終了しました。\n{date} のバックアップから戻しますか？', { date: dateLong(ask.at) })));
      const info = mk('div', 'bkInfo'); dlg.appendChild(info);
      const line = (label, text) => { const r = mk('div'); const v = mk('b', '', text); v.dataset.i18nSkip = ''; r.append(mk('span', '', label), v); info.appendChild(r); };
      line(t('bak.rec.proj', 'プロジェクト'), projText(ask.name));
      if (ask.song) line(t('bak.cSong', '曲名'), ask.song);
      const note = (text, cls) => dlg.appendChild(mk('div', 'bkNote' + (cls ? ' ' + cls : ''), text));
      // 戻した後の保存先（元のファイル。サーバーが落ちた回の印の場所を確かめた結果＝名前はファイル由来なので textContent だけ）
      const f = ask.file, fv = { file: f && f.name || '' };
      if (f && f.state === 'ok') note(tf('bak.rec.over', '保存すると、元のファイル「{file}」に上書きします（場所は聞きません）。', fv), 'bkSave');
      else note(f && f.state === 'changed' ? tf('bak.rec.changed', '元のファイル「{file}」は、前回の作業の後に、ほかで書き換えられています。保存する時は場所を選びます（元のファイルには上書きしません）。', fv)
        : f && f.state === 'missing' ? tf('bak.rec.missing', '元のファイル「{file}」が見つかりません。保存する時は場所を選びます。', fv)
        : ask.name ? t('bak.rec.noFile', '元のファイルの場所が分からないため、保存する時は場所を選びます。')
        : t('bak.rec.unsaved', 'まだ保存していないプロジェクトです。保存する時は場所を選びます。'), 'bkSave pick');
      const now = D.name();
      if (now) note(tf('bak.rec.opened', 'いまは「{name}」を開いています。［バックアップから戻す］を押すと、代わりにバックアップを開きます（「{name}」のファイルは変わりません）。', { name: now }));
      note(t('bak.rec.later', '戻さなくてもバックアップは消えません。後で「ファイル」のメニューの「バックアップから開く…」から戻せます。'));
      if (more) note(tf('bak.rec.more', 'ほかにも、保存しないまま終わった作業のバックアップが {n} 件あります（「バックアップから開く…」から戻せます）。', { n: more }));
      const row = mk('div', 'ddBtns'); dlg.appendChild(row);
      const done = v => { removeEventListener('keydown', onKey, true); bg.remove(); res(v); };
      const b = (id, label, cls, v) => { const e = mk('button', cls, label); e.type = 'button'; e.id = id; e.addEventListener('click', () => done(v)); row.appendChild(e); };
      b('bakRecYes', t('bak.rec.yes', 'バックアップから戻す'), 'pri', true);
      b('bakRecNo', t('bak.rec.no', '戻さない'), '', false);
      const onKey = e => {   // 起動の直後に急に出る＝Enter・Space では押さない（他の急に出る画面と同じ）。Esc＝戻さない
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(false); return; }
        if (e.key === 'Enter' || e.key === ' ') e.preventDefault();
        e.stopPropagation();
      };
      addEventListener('keydown', onKey, true);
      document.body.appendChild(bg);
    });
  }

  // ---- 環境設定の「プロジェクトの控え」（アプリケーション設定） ----
  const keepSel = document.getElementById('bakKeep'), total = document.getElementById('bakTotal'), dirBtn = document.getElementById('bakOpenDir');
  const keepNow = () => { const v = lsGet(KEEP_KEY); return keepSel && [...keepSel.options].some(o => o.value === v) ? v : KEEP_DEFAULT; };
  if (keepSel) { keepSel.value = keepNow(); keepSel.addEventListener('change', () => { try { localStorage.setItem(KEEP_KEY, keepSel.value); } catch (_) {} }); }
  // 「自動バックアップ」（オフ・1・2・5・10 分）。オフにしても、もう残してある自動の控えと「落ちた時の印」には触らない（2026-12-17）:
  //  控えは、消すと戻せる所が減るだけ（片付けは残す期間に任せる）。印は「最後の保存より新しい控えがある」事を表す＝オフにした後に落ちても、日時を見せて
  //  そこへ戻すかを聞ける方が安全。保存・新規／開く・正しく閉じた時は今までどおり消える。その後はオフの間は新しい印が付かない＝落ちても聞かない
  const autoSel = document.getElementById('bakAuto'), autoNote = document.getElementById('bakAutoNote');
  const syncAuto = () => { if (autoSel) autoSel.value = autoNow(); if (autoNote) autoNote.hidden = chosen() > 0; };
  if (autoSel) autoSel.addEventListener('change', () => { try { localStorage.setItem(AUTO_KEY, autoSel.value); } catch (_) {} syncAuto(); });
  syncAuto();
  if (dirBtn) dirBtn.addEventListener('click', openDir);
  /** 環境設定を開いた時（と言語を替えた時）: 今の数と合計の大きさを聞き直す */
  async function refreshPrefs() {
    syncAuto();
    if (!total) return;
    if (keepSel) keepSel.value = keepNow();
    let j = null;
    try { j = await send('status'); } catch (_) {}
    total.textContent = j && j.ok ? (j.count ? tf(j.count === 1 ? 'bak.total1' : 'bak.total', '今の合計: {size}（{n} 件）', { size: size(j.bytes), n: j.count }) : t('bak.totalNone', 'バックアップはまだありません'))
      : t('bak.totalFail', '合計を読めませんでした');
  }

  return {
    openDialog, askRecover, refreshPrefs,
    /** 保存に成功した（その中身・保存したファイルの名前・曲名）。sig＝今のプロジェクトを書いた時の、書いた中身の印（「コピーを保存」・書いている間に別のプロジェクトへ替えた時は無し）:
     *  自動の控えは書いた中身から数え直し、前の自動の控えの「落ちた時の印」は消す＝書いている間の編集が残っていても（その控えは保存したファイルより古い。残った編集は次の自動の控えで印が付く） */
    saved(text, name, song, sig) {
      S.lastAt = Date.now();
      const p = put('save', text, name, song);
      if (sig !== undefined) { S.saves++; S.lastSig = sig; S.newAt = 0; clearMark(); }
      return p;
    },
    /** その名前のプロジェクトの控えがあるか（空・壊れたファイルを開こうとした時に、戻し方を出すか決める） */
    async has(name) {
      const nm = String(name || '').toLowerCase();
      try { const j = await send('list'); return !!(j && j.ok && nm && j.projects.some(p => p.name.toLowerCase() === nm)); } catch (_) { return false; } },
    /** 開いたファイルを上書きする前の古い中身 */
    before(text, name) { return put('before', text, name); },
    /** 未保存のランプが変わった（editor-app.js の setDirtyLamp） */
    dirtyChanged(on) { if (on) S.since = Date.now(); else { S.lastSig = null; clearMark(); } },
    /** 開いた後に遅れて入った物の分を、最後に控えた中身の印にも足す（editor-app.js の lateSync。それだけで控えを増やさない） */
    mapSig(f) { S.lastSig = f(S.lastSig); },
    /** 送り終わるまで待つ（アプリを閉じる前。届かない時も ms で諦める） */
    idle(ms = 3000) { return Promise.race([queue.then(() => {}), sleep(ms)]); },
    dbg: () => ({ auto: autoNow(), interval: interval(), playWait: playWait(), fresh: S.newAt > 0, cost: S.cost, marked: S.marked, err: S.err, n: { ...S.n }, skipped: S.skipped, due: due(), calm: calm(),
      dlg: S.dlg ? { projects: (S.dlg.projects || []).map(p => ({ name: p.name, n: p.items.length })), cur: S.dlg.cur, sel: S.dlg.sel } : null }),
  };
}
