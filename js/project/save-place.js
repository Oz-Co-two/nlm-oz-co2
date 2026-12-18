// プロジェクト（.nlmf）の置き場所の注意（2026-12-17・利用者の決定）: 保存先が書き出した譜面のフォルダ（Info.dat のあるフォルダ）だと分かった時に知らせる。
// Beat Saber の公式エディタは、譜面を保存する時にフォルダを作り直す（知っているファイルだけを残す）らしく、そこに置いた .nlmf は消えることがあるようだ（実機では未確認）。
// 分かる時: ① つないである書き出し先の「書き出し先/出力フォルダ名」か書き出し先そのものに、保存先と同じファイルがある（調べるだけ＝作らない）
//          ② サーバーが書く保存先（ダブルクリック・exe のファイル選び・落ちた後の復活＝serve.py の PROJECTS が場所を知っている）の隣に Info.dat がある。
//          ほかは分からない（ブラウザのファイル選びは場所を教えない）。
// 仕組みは docs/開発メモ/プロジェクトと保存.md「プロジェクトの置き場所の注意」。
const OK_KEY = 'bsnm_placeOk', OK_MAX = 50;   // ［このまま保存］を選んだファイル（フォルダ/ファイル名。同じファイルの事は二度と聞かない）
const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

/** D: t・tf・outs()（[{dir: フォルダのハンドル, folder: 出力フォルダ名}]） */
export function installSavePlace(D) {
  const { t, tf } = D;
  const okList = () => { try { const a = JSON.parse(localStorage.getItem(OK_KEY) || '[]'); return Array.isArray(a) ? a.filter(x => typeof x === 'string') : []; } catch (_) { return []; } };
  const isOk = key => okList().includes(key);
  function remember(key) { try { localStorage.setItem(OK_KEY, JSON.stringify([...okList().filter(x => x !== key), key].slice(-OK_MAX))); } catch (_) {} }

  const real = h => typeof FileSystemHandle !== 'undefined' && h instanceof FileSystemHandle;
  /** 同じファイルか。どちらもブラウザのハンドルなら確実に分かる。exe の書き出し先（疑似ハンドル）とは、大きさと更新時刻で比べる */
  async function same(a, b) {
    if (real(a) && real(b)) return a.isSameEntry(b);
    const x = await a.getFile(), y = await b.getFile();
    return x.size === y.size && Math.abs(x.lastModified - y.lastModified) <= 5;
  }
  /** 保存先 fh が書き出した譜面のフォルダの中なら、そのフォルダの名前（分からない・違うなら null）。どこにも何も作らない */
  async function mapFolderOf(fh) {
    if (!fh || !fh.name) return null;
    for (const { dir, folder } of D.outs()) {
      const dirs = [];
      if (folder) { try { dirs.push(await dir.getDirectoryHandle(folder)); } catch (_) {} }   // まだ書き出していない
      dirs.push(dir);   // 譜面のフォルダそのものを書き出し先に選んでいる時
      for (const d of dirs) {
        try {
          await d.getFileHandle('Info.dat');
          if (await same(fh, await d.getFileHandle(fh.name))) return d.name;
        } catch (_) {}   // 無い・読めない＝そのフォルダではない
      }
    }
    return null;
  }

  /** 知らせる画面 → 'other'（別の場所に保存）・'keep'（このまま）・'cancel'。after＝書き出しの後に急に出る時（Enter では押さない・Esc はこのまま） */
  function dialog({ name, folder, existing, after }) {
    return new Promise(res => {
      const bg = mk('div'); bg.id = 'dirtyDlgBg';
      const dlg = mk('div', 'placeDlg'); dlg.id = 'dirtyDlg'; dlg.dataset.dlg = 'savePlace'; bg.appendChild(dlg);
      dlg.appendChild(mk('div', 'ddMsg plHead', after
        ? tf('place.headAfter', 'プロジェクト「{name}」が、書き出した譜面のフォルダ（{folder}）の中にあります', { name, folder })
        : tf('place.head', '保存先が、書き出した譜面のフォルダ（{folder}）の中です', { folder })));
      dlg.appendChild(mk('div', 'ddMsg plBody', t('place.why', 'Beat Saber の公式エディタでその譜面を保存すると、フォルダが作り直されて、ここに置いたプロジェクトのファイル（.nlmf）が消えることがあるようです。\n譜面のフォルダの外（ドキュメントなど）に置くのがおすすめです。')));
      if (existing) dlg.appendChild(mk('div', 'plNote', t('place.stays', '別の場所に保存しても、今のファイルはそのまま残ります。')));
      const row = mk('div', 'ddBtns'); dlg.appendChild(row);
      const done = v => { removeEventListener('keydown', onKey, true); bg.remove(); res(v); };
      const b = (id, label, cls, v) => { const e = mk('button', cls, label); e.type = 'button'; e.id = id; e.addEventListener('click', () => done(v)); row.appendChild(e); return e; };
      const other = b('placeOther', t('place.other', '別の場所に保存'), 'pri', 'other');
      b('placeKeep', after ? t('place.keepAfter', 'このままにする') : t('place.keep', 'このまま保存'), '', 'keep');
      const onKey = e => {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(after ? 'keep' : 'cancel'); return; }
        if (after && (e.key === 'Enter' || e.key === ' ')) e.preventDefault();
        e.stopPropagation();   // 裏のショートカットを発火させない
      };
      addEventListener('keydown', onKey, true);
      document.body.appendChild(bg); if (!after) other.focus();
    });
  }

  return {
    /** 保存先 fh に書く前に確かめる → 'keep'（書いてよい）・'other'（別の場所を選び直す）・'cancel'（保存をやめる）。existing＝前からあるファイル */
    async ask(fh, { existing = false, after = false } = {}) {
      let folder = null;
      try { folder = await mapFolderOf(fh); } catch (_) {}
      if (!folder || isOk(folder + '/' + fh.name)) return 'keep';
      const v = await dialog({ name: fh.name, folder, existing, after });
      if (v === 'keep') remember(folder + '/' + fh.name);
      return v;
    },
    /** 同じく、サーバーが書く保存先（場所はサーバーが知っている。画面へ来るのはファイルの名前・フォルダの名前と、inMap＝隣に Info.dat がある）。
     *  existing＝今の保存先（false＝「名前を付けて保存」で選んだばかりの所） */
    async askNative(name, folder, inMap, { after = false, existing = true } = {}) {
      name = String(name || ''); folder = String(folder || '');
      if (!inMap || isOk(folder + '/' + name)) return 'keep';
      const v = await dialog({ name, folder, existing, after });
      if (v === 'keep') remember(folder + '/' + name);
      return v;
    },
    /** 選んだだけで、まだ書いていないファイル（ファイル選びが作った空のファイル）を消す。中身のあるファイルは消さない */
    async dropEmpty(fh) {
      try { if ((await fh.getFile()).size === 0 && fh.remove) { await fh.remove(); return true; } } catch (e) { console.warn('空のファイルを消せませんでした:', e); }
      return false;
    },
  };
}
