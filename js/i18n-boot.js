// 画面の言語の起動（言語パック・2026-12-09。仕組みは docs/開発メモ/メニューと表示言語.md の「言語パック」・サーバーは langpack.py と serve.py の /__lang/*）。
// ふつうの <script>（type="module" を付けない）で editor.html の settings-mirror.js の後に読む＝合言葉が付き、環境設定（bsnm_lang）が
// localStorage へ入った後・どのモジュールより先に、今の言語の辞書を同期で読む（日本語が一瞬出てから英語に変わる、をしない）。
// editor-app.js は始まった時にここで読んだ辞書を使い、静的な HTML の data-i18n 系もすぐ訳す（loadLang は通信せずに同じ物を当てる）。
// 読めない時（合言葉が無い・サーバーが答えない）は ok:false のまま＝editor-app.js の loadLang が今までどおり後から読み直す。
// 通信そのものが失敗した時（send の例外・status 0・200 なのに JSON が読めない）だけ、すぐ読み直す（3 回まで・同期なので待たない）。
// 訳文の '<' は editor-app.js が捨てる（サーバーの langpack.py でも捨てている＝二重）。
(function () {
  var B = window.__nlmI18n = { ok: false, lang: 'ja', dict: {}, list: null };
  if (window.__nlmNoToken) return;   // 合言葉が無い＝サーバーが断る（案内は editor-app.js）
  var set = 'auto';
  try { var v = localStorage.getItem('bsnm_lang'); if (v && /^[A-Za-z0-9_-]{1,32}$/.test(v)) set = v; } catch (_) {}
  for (var i = 0; i < 3; i++) {
    var x = new XMLHttpRequest(), r = null;
    try {
      x.open('GET', '__lang/dict?lang=' + encodeURIComponent(set), false);   // 同期（手元のサーバーなので一瞬・settings-mirror.js と同じ）
      x.send();
    } catch (_) { continue; }
    if (x.status === 0) continue;
    if (x.status !== 200) break;
    try { r = JSON.parse(x.responseText); } catch (_) { continue; }
    if (r && r.ok && r.dict && typeof r.dict === 'object') {
      B.ok = true; B.lang = r.lang; B.dict = r.dict; B.list = r.list; B.os = r.os; B.env = r.env; B.setting = r.setting; B.total = r.total;
    }
    break;
  }
})();
