// ChroMapper モードのキーの割り当て・早見表・分割の段（2026-12-17）。DOM を使わない（確かめは tests/unit_js/test_op_mode.py・本物の入力は tests/e2e_misc/test_cm_*.py）。
// 割り当ては、別の譜面エディタ ChroMapper の初めの割り当て（安定版）に合わせた物。NLM にしか無い操作は、ぶつからないキーへ移した。
// 一覧と移した理由は docs/開発メモ/ChroMapperモード.md。操作そのもの（ACTIONS）と NLM オリジナルモードの割り当ては editor-app.js。
const K = (k, m = '') => ({ k, ...(m.includes('c') && { c: true }), ...(m.includes('a') && { a: true }), ...(m.includes('s') && { s: true }) });

/** 操作の id → キーの並び。先頭＝ショートカット編集で変えられる物・2 つ目から＝いつも効く別のキー（先頭を変えても残る）。
 *  'Numpad7' 等＝テンキー（e.code で見る＝上の数字・NumLock と混ざらない） */
export const CM_KEYS = {
  // 共通
  play: [K(' ')], frameNext: [K('.'), K('ArrowRight')], framePrev: [K(','), K('ArrowLeft')],
  jumpStart: [K(';'), K('Home')], jumpEnd: [K('End')], goBeat: [K('g')],
  snapPie: [K('x')], snapToggle: [K('t')], jumpHead: [K('j')],
  markerAdd: [K('b')], markerPrev: [K('[')], markerNext: [K(']')],
  undo: [K('z', 'c'), K('y', 'cs')], redo: [K('y', 'c'), K('z', 'cs')],
  copy: [K('c', 'c')], paste: [K('v', 'c')], cut: [K('x', 'c')],
  save: [K('s', 'c')], saveAs: [K('s', 'cs')], open: [K('o', 'c')],
  del: [K('Backspace')], deselect: [K('a', 'c')], lightMode: [K('Tab')], camMode: [K('q')],
  muteHit: [K('F1', 'a')], muteMetro: [K('F2', 'a')],
  // 3D ビュー（NOTES・LIGHTING のどちらでも）
  delTool: [K('5')], mirror: [K('m')], mirrorColor: [K('m', 's')], mirrorTime: [K('m', 'a')], pasteOver: [K('v', 'cs')],
  moveL: [K('ArrowLeft', 'c')], moveR: [K('ArrowRight', 'c')], moveU: [K('ArrowUp', 'c')], moveD: [K('ArrowDown', 'c')],
  moveFwd: [K('ArrowUp', 's')], moveBack: [K('ArrowDown', 's')], camReset: [K('j', 's')],
  // NOTES
  dirU: [K('w'), K('Numpad8')], dirL: [K('a'), K('Numpad4')], dirD: [K('s'), K('Numpad2')], dirR: [K('d'), K('Numpad6')],
  dirUL: [K('Numpad7')], dirUR: [K('Numpad9')], dirDL: [K('Numpad1')], dirDR: [K('Numpad3')],
  brushRed: [K('1')], brushBlue: [K('2')], brushBomb: [K('3')], brushWall: [K('4')],
  noteFlip: [K('q', 'a')], noteDot: [K('f'), K('Numpad5')], noteArc: [K('v')], noteChain: [K('c')],
  noteWall: [K('r')], notePie: [K('e')], auxPrev: [K('h')],
  noteRot90L: [K('q', 's')], noteRot90R: [K('e', 's')], noteAutoFlip: [K('g', 's')],
  // LIGHTING
  lightOn: [K('w')], lightFlash: [K('a')], lightOff: [K('s')], lightFade: [K('d')], lightTrans: [K('c')],
  lightZero: [K('z')], lightHalf: [K('x')],
  lightCycle: [K('f')], lightPie: [K('e')], lightColorPie: [K('r')], lightCol1: [K('1')], lightCol2: [K('2')], lightCol3: [K('3')],
  // NLE（ChroMapper に無い画面＝NLM と同じ）
  nleCut: [K('c')], nleMerge: [K('g', 'c')], nleLock: [K('l')], nleSolo: [K('s')], nleMute: [K('m')], nleEditOnly: [K('e')],
  nleLink: [K('k')], nleLinkPaste: [K('v', 'cs')],
};
/** わざと同じキーにした組（重なりの警告を出さない）: LIGHTING の 3D の上の X は「値を半分」を優先し、ほかは分割（ChroMapper と同じ） */
export const CM_SHARE = [['lightHalf', 'snapPie']];

/** 向きのキーの id → 上下左右（斜めは 2 つ）。向きの番号は dir-keys.js */
export const DIR_IDS = { dirU: 'U', dirD: 'D', dirL: 'L', dirR: 'R', dirUL: 'UL', dirUR: 'UR', dirDL: 'DL', dirDR: 'DR' };

// ---- 分割の段（1 拍を何等分か） ----
/** Ctrl+Shift+ホイールで 1 つずつ動く段。3連符・2 のべき乗だけ＝拍の目盛り（1/48 拍・2 進で割り切れる値）の上に乗り、最後の桁がずれない物（editor-app.js の beatTidy） */
export const SNAP_NS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64];
export const SNAP_DEF = { a: 1, b: 4, i: 0 };   // A（初めに使う方）＝1/1・B＝1/4。X で入れ替え
/** Ctrl+ホイール: 2 倍（up）／半分。半分にできない奇数・端では変えない */
export function snapDouble(n, up) { const v = up ? n * 2 : n / 2; return SNAP_NS.includes(v) ? v : n; }
/** Ctrl+Shift+ホイール: 段を 1 つずつ */
export function snapStep(n, up) {
  if (up) return SNAP_NS.find(v => v > n) || n;
  return [...SNAP_NS].reverse().find(v => v < n) || n; }
/** 保存の文字 → {a,b,i}（読めない・段に無い値は初めの値） */
export function parseSnap(s) {
  let j = null; try { j = JSON.parse(s); } catch (_) {}
  const ok = v => SNAP_NS.includes(v);
  return j && ok(j.a) && ok(j.b) ? { a: j.a, b: j.b, i: j.i === 1 ? 1 : 0 } : { ...SNAP_DEF }; }

// ---- 早見表（画面に浮かぶ一覧） ----
// 行の形・訳し方は editor-app.js の KEYS_COMMON と同じ: [説明, 操作]。{id} は今の割り当て・{id+}＝2 つ目のキーも並べる
export const CM_SHEET_COMMON = [
  ['見回す・飛ぶ', '🖱️ 右ドラッグ・＋ W A S D'],
  ['ズーム', '🖱️ 右を押しながら ホイール'],
  ['回転 / パン', '🖱️ 中ドラッグ ／ ＋ Shift'],
  ['視点を呼ぶ / 覚える', 'F5〜F8 ／ Ctrl + F5〜F8'],
  ['再生ヘッドへ / 視点を定位置へ', '{jumpHead} ／ {camReset}'],
  ['---'],
  ['選ぶ・外す / 間を全部', 'Shift + 🖱️ 左 ／ ＋ Ctrl'],
  ['範囲選択', 'Ctrl + 🖱️ 左ドラッグ'],
  ['選択解除', '{deselect}'],
  ['削除', 'Del / {del}'],
  ['取り消し / やり直し', '{undo} ／ {redo}'],
  ['コピー / 貼り付け / カット', '{copy} ／ {paste} ／ {cut}'],
  ['上書き貼り付け', '{pasteOver}'],
  ['左右反転 / 色だけ / 時間', '{mirror} ／ {mirrorColor} ／ {mirrorTime}'],
  ['マスの移動 / 時間の移動', 'Ctrl + ←↑↓→ ／ Shift + ↑↓'],
  ['---'],
  ['再生 / 停止', '{play}（長押し＝元の位置へ）'],
  ['1 刻み進む / 戻る（打点を外れて）', '{frameNext} ／ {framePrev}・🖱️ ホイール（＋ Shift）'],
  ['スタート / 曲末 / 4 拍ずつ', '{jumpStart} ／ {jumpEnd} ／ Ctrl + Shift + ←→'],
  ['拍の数字で移動', '{goBeat}'],
  ['分割 2倍・半分 / 1 つずつ', 'Ctrl + 🖱️ ホイール ／ ＋ Shift'],
  ['分割の入れ替え / パイ / 打点 ⇔ 数字', '{snapPie} ／ 長押し ／ {snapToggle}'],
  ['マーカー / 前 / 次', '{markerAdd} ／ {markerPrev} ／ {markerNext}'],
  ['難易度切替', '1〜5（3Dの外で）／ Ctrl + 1〜5'],
];
export const CM_SHEET_NOTE = [
  ['追加・置き換え', '🖱️ 左クリック'],
  ['消す', 'Shift + 🖱️ 中クリック'],
  ['色の反転', '🖱️ 中クリック'],
  ['向き', '{dirU} {dirL} {dirD} {dirR}（2 つ同時で斜め）・テンキー'],
  ['ドットにする', '{noteDot}'],
  ['赤 / 青 / ボム / 壁', '{brushRed} / {brushBlue} / {brushBomb} / {brushWall}'],
  ['消す道具（入/切）', '{delTool}'],
  ['赤青の切り替え', '{noteFlip}'],
  ['置いた物の向き', 'その上で Alt + 🖱️ ホイール・Alt + {dirU} {dirL} {dirD} {dirR}'],
  ['角度を 5° ずつ', 'その上で Shift + Alt + 🖱️ ホイール'],
  ['物の移動 / 時間だけ', 'Alt + 🖱️ 左ドラッグ ／ Alt + 🖱️ 右ドラッグ'],
  ['その物の時刻へ', 'Alt + Shift + 🖱️ 左クリック'],
  ['アーク / チェーン', '2個以上 {noteArc} ／ {noteChain}'],
  ['アークの曲がり 頭 / 尾 / 巻き方向', 'その上で Alt ／ Shift ／ Alt + Shift + 🖱️ ホイール'],
  ['チェーンの数 / 詰め', 'その上で Alt ／ Shift + 🖱️ ホイール'],
  ['壁の長さ / 上端 / 下端', 'その上で Alt ／ Shift ／ Alt + Shift + 🖱️ ホイール'],
  ['配置パイ / 壁のサイズ', '{notePie} ／ {noteWall}'],
  ['向きを90°回す（反時計 / 時計回り）', '{noteRot90L} ／ {noteRot90R}'],
  ['置いたら向きを反転（入/切）', '{noteAutoFlip}'],
  ['配置 / カメラ固定・直前ノーツ', '{camMode} ・ {auxPrev}'],
];
export const CM_SHEET_LIGHT = [
  ['追加・置き換え', '🖱️ 左クリック'],
  ['消す', 'Shift + 🖱️ 中クリック'],
  ['色の反転', '🖱️ 中クリック'],
  ['オン / フラッシュ / オフ', '{lightOn} / {lightFlash} / {lightOff}'],
  ['フェード / トランジション', '{lightFade} / {lightTrans}'],
  ['赤 / 青 / 白', '{lightCol1} / {lightCol2} / {lightCol3}'],
  ['押している間 値 0 / 半分', '{lightZero} / {lightHalf}'],
  ['強さの増減', 'その上で Alt + 🖱️ ホイール（±10）'],
  ['強さを±1刻みで増減', 'その上で Shift + Alt + 🖱️ ホイール'],
  ['消す道具（入/切）', '{delTool}'],
  ['物の移動 / その時刻へ', 'Alt + 🖱️ 左ドラッグ ／ Alt + Shift + 🖱️ 左クリック'],
  ['ライト動作パイ / カラーパイ', '{lightPie} ／ {lightColorPie}'],
  ['色を回転', '{lightCycle}'],
  ['配置モード / カメラ固定モード切替', '{camMode}'],
];
