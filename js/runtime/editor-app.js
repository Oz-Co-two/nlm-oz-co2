import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { makeChamferBoxGeometry, NOTE_CORNER_CUT, CHAIN_HEAD_SIZE, CHAIN_LINK_SIZE, makeChainHeadGeometry, makeChainLinkGeometry } from '../three/chamfer-box.js';
import { chainLinkLayout, CHAIN_CURVE_DEFAULTS, CHAIN_RAW_KEYS, sampleChainCurve, nearestCutDirection, angleFromWorldDelta } from '../notes/chain-bezier.js';
import { _sniffMime, _rd32be, _parseFlacPic, _id3Pic, _flacPic, _oggPic, _mp4FindAtom, _mp4Pic } from '../media/cover-parse.js';   // 埋め込みアートワーク解析（純関数・監査で切出し 2026-07-14）
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';   // ボムのトゲトゲ合成用


import { installLightingEditor } from '../lighting/lighting-editor.js';
import { installNotesEditor } from '../notes/notes-editor.js';
import { brushDiff, placeDecide } from '../notes/place-over.js';   // 置く拍にある物のクリック＝上書きか選択か（2026-12-17）
import { OP_KEY, normOpMode, opStoreKey, opDefault } from '../input/op-mode.js';   // 操作のモード（NLM オリジナル／ChroMapper・2026-12-17）
import { CM_KEYS, CM_SHARE, SNAP_NS, snapDouble, snapStep, parseSnap, CM_SHEET_COMMON, CM_SHEET_NOTE, CM_SHEET_LIGHT } from '../input/cm-keys.js';
import { installCmInput } from '../input/cm-input.js';                  // ChroMapper モードの入力（同時押し・飛ぶカメラ・中クリック）
import { installOpDialogs } from '../input/op-dialogs.js';              // 起動の時の「どちらで操作しますか」・環境設定の行・拍の移動
import { MIR_D, MIR_M, MIR_ET, mirrorRaw, mirrorPatch, rangeOf, timeFlipPatch, wallEdgePatch, lightFlipI } from '../input/obj-flip.js';
import { flyAngles, flyDir, flyTurn, flyMove, flyDist, parseCamMem } from '../input/fly-cam.js';
import { installNlePanel } from '../nle/nle-panel.js';
import { installMediaPanel } from '../media/media-panel.js';
import { installInfoPanel } from '../info/info-panel.js';
import { installSaveSystem } from '../project/save-system.js';
import { installExportSystem } from '../project/export-system.js';
import { installHistorySystem } from '../core/history.js';
import { installEditorScene } from '../three/editor-scene.js';
import { installAudioEngine } from '../audio/audio-engine.js';
import { installPv4Bridge } from '../preview/pv4-bridge.js';
import { installPaneModes } from '../modes/pane-modes.js';
import { installChartSync } from '../chart/sync.js';
import { installGraphLegacy } from '../chart/graph-legacy.js';
import { installUiChrome } from '../ui/chrome.js';
import { installTickLoop } from '../loop/tick-loop.js';
import { installEditorRuntimeHelpers } from '../runtime/editor-runtime.js';
import { installMapCheckPanel } from '../mapcheck/mapcheck-panel.js';
import { installRatingPanel } from '../rating/rating-panel.js';
import { createRatingClient } from '../rating/rating-client.js';
import { createAutoModderClient } from '../automodder/automodder-client.js';
import { installUpdater } from '../update/update-dialog.js';
import { installBackups } from '../project/backup.js';                  // プロジェクトの控え（自動の控え・「バックアップから開く…」・落ちた後の「バックアップから戻しますか」・2026-12-17）
import { installSavePlace } from '../project/save-place.js';            // 保存先が書き出した譜面のフォルダの中の時の注意（2026-12-17）
import { openAbout } from '../help/about-dialog.js';   // ヘルプの「NLM について」の画面（2026-10-28）
import { installLangPack } from '../i18n/langpack-dialog.js';   // 環境設定の言語パックの窓（2026-12-09）
import { APP_VERSION } from '../constants.js';
import { generateAutoLights, showAutoLightDialog } from '../lighting/auto-light.js';
import { fitCoverImage, measureCoverFit, coverNeedsFix, coverFitSize, showCoverFitDialog } from '../media/cover-fit.js';
import { measureLoudness, autoGain, AUTO_TARGET_LUFS, GAIN_MIN_DB, GAIN_MAX_DB } from '../audio/loudness.js';   // 曲の音量補正の「自動調整」（LUFS・トゥルーピークの測定）
import { specLevelMags, specLevelFor, specColorLUT, specBuildTiles, drawSpecLevel, specMusicSpans, waveLevels, WAVE_MIN_PX } from '../audio/spectro-levels.js';   // スペクトログラム・Musicの波形の段の絵（縮小した時のちらつき対策・Musicの配置どおりに貼る・2026-10-20）
import { libPost, libFileHandle, libDirHandle, dirOf as libDirOf, infoToV2, quickInfo, entryFromInfo, runScan, makeCoverLoader, nativeFilePath } from '../media/lib-native.js';   // MEDIAの記録したフォルダ（serve.py の /__lib/*）
import { installLibTable, charName as libCharName } from '../media/lib-table.js';   // MEDIAの詳細表示（1行＝1難易度）・並べ替え・選択
import { installLibFilter } from '../media/lib-filter.js';   // MEDIAの検索・絞り込み・件数
import { installLibLayout, cssZoom } from '../media/lib-layout.js';   // MEDIAの見出しの行（帯の右へ並べる）・カタログの幅のドラッグ／CSS の zoom（色の選択画面の位置）
import { assetStat, installAssetThumbs } from '../media/asset-view.js';   // MEDIAのアセットの数え方と小さな絵（2026-12-17）
import { installLibOnline } from '../media/lib-online.js';   // MEDIAの全曲データ・🔍（BeatSaver）・★のまとめての計算・環境設定の MEDIA タブ
import { linkDialog, linkBand, hideLinkBand } from '../nle/clip-link.js';   // リンクしたクリップの確認の画面と帯（2026-10-19）
import { installVolumePanel } from '../audio/volume-panel.js';          // 個別の音量（右のフェーダーの上のボタンのポップアップ・環境設定の「音量設定」の行・2026-12-17）
import { beatNumStep, beatLineStep, edgeScrollRate } from '../nle/timeline-scale.js';   // 拍の数字・縦の線の間引き・端で窓を送る速さ（2026-12-17）
import { soundBlocks, nextSoundSec } from '../analysis/lead-in.js';   // 曲の最初の音の位置（音が始まるまでの無音の確保・2026-12-17）
import { installSongAnalysis } from '../analysis/song-analysis.js';   // 曲の解析（テンポの推定・構成の解析）の画面側。解析は serve.py の /__analysis/*
import { anaClipsDialog } from '../analysis/ana-clips.js';            // 解析からクリップを作る確認の画面（作るのは anaMakeClips）
import { installReviewPanel } from '../review/review-panel.js';        // 審査の指摘（「拍 - 文」の .txt・Discord の本文）の一覧・読み込み・書き出し（2026-10-27）
import { pickTargets as rvPickTargets, srcTpOk } from '../review/review-data.js';   // 指摘の拍に当たる物を探す・元の譜面のテンポ（C3）の形の確かめ
import { installReplayPane } from '../replay/replay-pane.js';           // 左上の窓の REPLAY（遊んだリプレイを BL のリプレイアプリで見る・再生位置の同期・2026-11-22）
import { prepEvents, matchObjects, marksRange, RP_COL, TIERS as RP_TIERS } from '../replay/replay-marks.js';   // REPLAY の「点を重ねる」（NLE の印・3D の輪の色・2026-11-22）
import { keepFromDir as replayKeepDir } from '../replay/replay-keep.js'; // 書き出しの控え（遊んだ時の譜面で再生するため。serve.py の /__replay/keep）

/**
 * Editor runtime — original closure (behavior-preserving).
 * Domain class modules hold the split object API + method implementations.
 */
export function createEditorApp() {
const LANE=0.62, LAYER=0.62, BASE_Y=LAYER/2+0.05, ZPB=2.52;   // BASE_Y=一番下の段の中心の高さ＝枠の下の端（半マス＋枠の余白 0.05）が床に着く（2026-12-17。前は 0.7＝枠が 0.34 浮き、ノーツが先の拍の線の上にあるように見えた）。Z/拍=拍間隔。1.8→2.52(1.4倍)：低BPM曲で詰まりすぎないよう横に伸長（ヘルバ様指定）
let RED=0xff274d, BLUE=0x3092ff, cRED='#ff274d', cBLUE='#3092ff';   // ノーツ色（左=赤/右=青。ユーザー変更可）
let LRED=0xff274d, LBLUE=0x3092ff, LRED_B=0xff6f9f, LBLUE_B=0x6fdcff;   // レーザー色（赤系/青系ライト。白は固定）。_B=BOOST色（独立編集・ヘルバ様指定 2026-07-13。未設定の旧ファイルはlaserBoostColsの派生で埋める）
const WHITE_HEX='#e8f0ff';   // ライトの白（i>=9・固定色）。パレット表示/Fサイクルで使う（ヘルバ様指定 2026-07-13）
function boostStateAt(beat){   // 指定拍でのBoost状態: その拍以前の最新Boostイベント(et=5)がON(i>0)ならtrue（無ければOFF）
  let on=false, best=-Infinity;
  for(const e of lightEvents){ if(e.et!==5) continue; if(e.beat<=beat+1e-6 && e.beat>=best){ best=e.beat; on=(e.i>0); } }
  return on; }
// boostStateAt と同じ答えを、ライトをたくさん描く所（NLE のミニロール・ゴースト）向けに速く返す関数を作る（2026-10-27）。
// boostStateAt は1回ごとに lightEvents を全部たどるので、ライト n 個のクリップを描くと1フレームで n² になり、ライト10万の譜面で
// 1フレーム7〜20秒かかって画面が固まっていた。Boost(et=5)だけを拍の順に並べ、二分探索で「その拍以前の最後の Boost」を引く
// （同じ拍の Boost は後に書かれた方＝boostStateAt の e.beat>=best と同じ）。lightEvents が変わったら作り直すこと（描画1回ごとに作る）
function boostLookup(){
  const bs=[];
  for(let k=0;k<lightEvents.length;k++){ const e=lightEvents[k]; if(e.et!==5) continue; const b=+e.beat; if(b===b) bs.push([b,e.i>0,k]); }
  if(!bs.length) return ()=>false;
  bs.sort((p,q)=>p[0]-q[0]||p[2]-q[2]);
  return beat=>{ const lim=beat+1e-6; let lo=0, hi=bs.length;   // 拍が lim 以下の最後の Boost
    while(lo<hi){ const m=(lo+hi)>>1; if(bs[m][0]<=lim) lo=m+1; else hi=m; }
    return lo>0?bs[lo-1][1]:false; }; }
function _briB(c){ const f=(v)=>Math.min(255,v+((255-v)*0.4)|0); return f(c>>16&255)<<16|f(c>>8&255)<<8|f(c&255); }   // ブースト既定＝基本色を明るくした派生
function laserBoostCols(){ LRED_B=_briB(LRED); LBLUE_B=_briB(LBLUE); }
const hexOf=n=>'#'+(n>>>0).toString(16).padStart(6,'0');
// innerHTMLへ差し込む値のうち、ファイル(.nlmf/.nlmclip/Info.dat等)由来の文字列は必ずescHtmlを通す。
// 細工したプロジェクトの曲名等でスクリプトを動かされ、pywebview APIでPCのファイルを書き換えられるのを防ぐ（セキュリティ点検 2026-09-28）
const escHtml=v=>String(v??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
const safeHex=(c,def='#888888')=>(typeof c==='string'&&/^#[0-9a-f]{3,8}$/i.test(c))?c:def;   // SVG属性へ差し込む色（属性の外へ抜けさせない）
function setNoteColStr(){ cRED=hexOf(RED); cBLUE=hexOf(BLUE); try{ updateColorBtn(); }catch(_){} }   // カスタム色変更をツールバー色ボタンへも反映（初期化中はTB_ICONS未定義でTDZ→try/catchで無視）
// カラーピッカーのスウォッチから各色をライブ変更（ノーツ/ライト/ブースト）。値はライブ変数＋セットアップノードの両方へ直接反映＝applyInfoGraphで戻らず、undo連打も出ない（保存はinfoGraph経由・ヘルバ様指定 2026-07-13）
function _hexToInt(hex){ const m=/^#?([0-9a-fA-F]{6})/.exec(hex||''); return m?parseInt(m[1],16)>>>0:null; }
function setNoteColorHex(which,hex){ const v=_hexToInt(hex); if(v==null) return;
  if(which===0) RED=v; else BLUE=v;
  setColorDirect(which===0?'red':'blue',v);
  setNoteColStr(); try{ refreshInfoCards(); }catch(_){} try{ applyModeDim(); }catch(_){} metaDirty=true; }
function setLightColorHex(which,hex){ const v=_hexToInt(hex); if(v==null) return;
  if(which===0) LRED=v; else LBLUE=v;
  setColorDirect(which===0?'lred':'lblue',v);
  try{ refreshInfoCards(); }catch(_){} try{ applyModeDim(); }catch(_){} metaDirty=true; }
function setLightBoostHex(which,hex){ const v=_hexToInt(hex); if(v==null) return;
  if(which===0) LRED_B=v; else LBLUE_B=v;
  setColorDirect(which===0?'lredB':'lblueB',v);
  metaDirty=true; }
/** 色を直接変える（履歴に積まない）: 色を持つ設定ノード（quickSetNode）の key を v にし、履歴の 'info' の控えにも同じ変更を行き渡らせる（histKeepDirectColor） */
function setColorDirect(key,v){
  const id=setNodeIdOf(infoGraph); if(!id) return;
  const d=infoGraph.nodes[id].data, old=d[key]; d[key]=v;
  if(old!==v) histKeepDirectColor(id,key,old,v); }
/** 色の直接の変更を履歴の控えにも入れる（2026-12-13）。直接の変更は履歴に積まない（原作者の指定）が、積まないだけだと、後で 'info' の操作（環境を変える等）を
 *  Undo/Redo した時に、控えの設定ノードの色（変える前の色）まで一緒に戻っていた。そこで取り消し／やり直しの列を今に近い方から見て、今と同じ色（old）を持つ
 *  'info' の控え（＝そこから今までの操作はこの色を変えていない）にも新しい色を入れる。色の違う控え・色を持つ設定ノードが違う控え（＝その操作が色を変えた。
 *  #sqRed 等の履歴に積む色の変更・設定ノードの付け替えや削除）で止める＝その操作の Undo/Redo では今までどおり、その操作の前／後の色へ戻る。
 *  'info' 以外の控えは色を持たない（'node' は色を控えない＝dumpDomain） */
function histKeepDirectColor(id,key,oldV,newV){
  for(const st of [undoStack,redoStack]){
    for(let i=st.length-1;i>=0;i--){ const e=st[i]; if(!e||e.d!=='info') continue;
      let v=null; try{ v=JSON.parse(e.s); }catch(_){}
      const g=v&&v.g, n=g&&g.nodes&&g.nodes[id];
      if(!n||!n.data||setNodeIdOf(g)!==id||n.data[key]!==oldV) break;
      n.data[key]=newV; e.s=JSON.stringify(v); } } }
// ライト用クロマ色（RGB自由指定）のhex⇄rgb01(0-1)変換。.datのcustomData.colorは0-1 float配列
function hexToRgb01(hex){ const n=parseInt((hex||'#ffffff').replace('#',''),16)>>>0;
  return [(n>>16&255)/255,(n>>8&255)/255,(n&255)/255]; }
function rgb01ToHex(rgb){ const h=v=>Math.max(0,Math.min(255,Math.round((v??1)*255))).toString(16).padStart(2,'0');
  return '#'+h(rgb[0])+h(rgb[1])+h(rgb[2]); }
function rgb01ToHexInt(rgb){ const h=v=>Math.max(0,Math.min(255,Math.round((v??1)*255)));
  return (h(rgb[0])<<16)|(h(rgb[1])<<8)|h(rgb[2]); }
const FONT='"M PLUS Rounded 1c",sans-serif';   // Canvas描画共通フォント
let MAXANISO=8;   // テキストテクスチャの異方性フィルタ（レンダラ初期化後に実値へ更新）
const DIRICON={0:'↑',1:'↓',2:'←',3:'→',4:'↖',5:'↗',6:'↙',7:'↘',8:'•'};
const DIRV={0:[0,1],1:[0,-1],2:[-1,0],3:[1,0],4:[-1,1],5:[1,1],6:[-1,-1],7:[1,-1],8:[0,0]};
const ROT=[1,6,2,4,0,5,3,7,8];   // 回転順 ↓↙←↖↑↗→↘[・]（ヘルバ様指定・プルダウンと一致）
const ROT_NODOT=[1,6,2,4,0,5,3,7];   // ドット(8)を除く8方向のみ。チェーン尾の回転用（子ノーツは常にドット表示のためドット枠は不要＝ヘルバ様指摘）
const DIR_ANGLE={0:0,5:45,3:90,7:135,1:180,6:225,2:270,4:315};
function rotStep(d,step){ const i=(ROT.indexOf(d)+step+ROT.length*9)%ROT.length; return ROT[i]; }
function rotStepNoDot(d,step){ let i=ROT_NODOT.indexOf(d); if(i<0) i=(step>0?-1:0); i=(i+step+ROT_NODOT.length*9)%ROT_NODOT.length; return ROT_NODOT[i]; }
// 3連符の拍は 2 進の小数で割り切れない＝クリップの頭からの相対の拍への足し引き・貼り付けや移動のずらしで最後の桁がずれる（拍 k/3 が 1e-16 ほど前後する）。
// ずれたままだと、クリップの頭の物が「頭より前＝左のトリムで隠れた物」と見なされて消えることがある（flatFromSections の 0 以上の判定）。
// 1/48 拍（1/16 と 1/3 の公倍の細かさ）の目盛りのごく近く（数値の誤差の幅だけ）の値を目盛りそのものへ戻す。誤差の幅を超えて離れた値
//（他のエディタの 0.333 などの丸めた拍・1/5 拍など）は変えない（2026-12-13）。目盛りの上の値・数でない物はそのまま返す
function beatTidy(b){ if(typeof b!=='number'||!isFinite(b)) return b;
  const x=b*48, k=Math.round(x), g=k/48;   // x は掛け算で丸まる（k/48 から 1 ulp ずれた b でも x がちょうど整数になる）＝比べるのは g と b
  return (g!==b&&Math.abs(x-k)<=Math.max(1e-12,Math.abs(x)*1e-13))?g:b; }

const cv=document.getElementById('cv');
const renderer=new THREE.WebGLRenderer({canvas:cv,antialias:true,powerPreference:'high-performance'});
let dprScale=1;
function applyDpr(){ renderer.setPixelRatio(Math.min(devicePixelRatio,2)*dprScale); }
applyDpr();
// 実際に使われているGPUを特定（SwiftShader=ソフトウェア描画なら重さの原因）
let gpuName='';   // 取れなかった時は空（表示側で「GPU不明」）
MAXANISO=renderer.capabilities.getMaxAnisotropy();
{ const gl=renderer.getContext(); const ext=gl.getExtension('WEBGL_debug_renderer_info');
  if(ext) gpuName=gl.getParameter(ext.UNMASKED_RENDERER_WEBGL); console.log('WebGL renderer:',gpuName); }
const scene=new THREE.Scene(); scene.fog=new THREE.Fog(0x17171e,22,70);
{ // Blenderテーマと同じ縦グラデーション背景（上#141414→下#191a2a）
  const c=document.createElement('canvas'); c.width=1; c.height=256;
  const g=c.getContext('2d'); const gr=g.createLinearGradient(0,0,0,256);
  gr.addColorStop(0,'#141414'); gr.addColorStop(1,'#191a2a');
  g.fillStyle=gr; g.fillRect(0,0,1,256);
  const t=new THREE.CanvasTexture(c); t.colorSpace=THREE.SRGBColorSpace;
  scene.background=t;
}
const camera=new THREE.PerspectiveCamera(37.85,1,0.1,180);   // 垂直画角37.85°=フルサイズ換算35mm（端の歪み対策で24mm→35mmへ）。farを絞って深度精度を確保（Zファイト対策）
camera.position.set(-16.33,8.67,18.5);                   // 起動直後の暫定値。初期化末尾の setCamMode('place') → flyPlaceCam() が PLACE_CAM_DEF で必ず上書きするため、実際にはこの値では描かれない
const controls=new OrbitControls(camera,cv);
controls.mouseButtons={ LEFT:null, MIDDLE:THREE.MOUSE.ROTATE, RIGHT:null };
controls.enableZoom=false; controls.target.set(-3.48,-3,18.5); controls.update();   // x=0 は2026-07-18のレイアウト改修で「何も無い場所」になったためレーン帯の中央へ（実描画前に上書きされるが、初期化順を変えた時に空画面にならないように）
// 3Dカメラの可動範囲制限（ヘルバ様指示: 譜面を見失うほど遠く/高くへ行けないように。地面以下も禁止）
// 初期視点(-16.33, 8.67, 18.5)/初期注視点(-3.48,-3,18.5)は範囲内に収まる値に設定
const CAM_LIMIT={ px:20, pyMin:0.3, pyMax:18,     // カメラ位置: 高さ=地面の少し上〜18・Xは譜面周辺のみ
                  tx:14, tyMin:-4, tyMax:10 };    // 注視点: 視線が譜面から大きく外れない範囲
const CAM_MARGIN_ZB=8;   // Z制限の余白（拍）: 曲のはじまり−8拍 〜 曲の終わり＋8拍（ヘルバ様指定=曲に合わせて動的）
function camSongEndBeat(){   // 曲末の拍（セグメント末尾の最大）。曲未読込時は暫定128拍
  let e=0; try{ for(const sg of msegs()) e=Math.max(e,segEndBeat(sg)); }catch(_){}
  return e>0?e:128;
}
/** 今のカメラ位置 p・注視点 t の可動範囲 {p:{x:[下,上],…},t:{…}} */
function camLimits(){
  // Z: ワールドzは表示アンカー(viewBeat)相対なので、毎フレーム「拍→z」で絶対範囲に換算してクランプ
  let zLo=-1e9, zHi=1e9;
  try{ const vb=viewBeat();
    zLo=(0-vb-CAM_MARGIN_ZB)*ZPB;                     // 曲頭−8拍
    // 曲末＋8拍。ただし再生ヘッドより手前にはしない＝ヘッドの周りは常に範囲内（2026-10-09）。
    // 開いた直後は保存時の再生位置へ戻すが、音源の読込が終わるまで曲末は暫定の128拍。ヘッドがそれより後ろだと
    // カメラが範囲外として押し出され（位置と注視点が同じZ＝真横向き）、音源を読んだ後も3Dに何も映らなかった
    zHi=(Math.max(camSongEndBeat(),vb)-vb+CAM_MARGIN_ZB)*ZPB;
    if(zHi<zLo+ZPB) zHi=zLo+ZPB;                       // 退化ガード
  }catch(_){}
  const p={x:[-CAM_LIMIT.px,CAM_LIMIT.px],y:[CAM_LIMIT.pyMin,CAM_LIMIT.pyMax],z:[zLo,zHi]};
  if(opMode==='cm') return {p,t:{x:[p.x[0]-CM_LOOK,p.x[1]+CM_LOOK],y:[p.y[0]-CM_LOOK,p.y[1]+CM_LOOK],z:[zLo-CM_LOOK,zHi+CM_LOOK]}};
  return {p,t:{x:[-CAM_LIMIT.tx,CAM_LIMIT.tx],y:[CAM_LIMIT.tyMin,CAM_LIMIT.tyMax],z:[zLo,zHi]}};
}
const CM_LOOK=40;   // ChroMapper モード: 飛ぶカメラでどちらも向けるように、注視点の範囲はカメラの範囲より広くする（狭いままだと、端で止める処理が見ている向きを曲げる）。カメラの位置の範囲は同じ
function clampCamera(){ const L=camLimits();
  for(const [v,l] of [[camera.position,L.p],[controls.target,L.t]]) for(const a of ['x','y','z']) v[a]=Math.max(l[a][0],Math.min(l[a][1],v[a])); }
/** 点 F を中心に k 倍の距離へ（k<1＝寄る・k>1＝引く）。見る向きは変えない（2026-12-17）。
 *  可動範囲の端を越える時は、越えない所まで動いて止める。以前は clampCamera が位置と注視点を別々に止めるので、端まで引くと見下ろす角度が変わった
 *  （配置モードの既定の視点で 23.7°→約 35°）。注視点だけが範囲を出る時は、視線の上で範囲の中へ滑らせる（視線の上ならどこでも画面は同じ）。
 *  minDist＝これより F へ近づかない・tz＝注視点をこの z に置き直す（視線の上で） */
function zoomCamera(F,k,{minDist=0,tz=null}={}){
  const P=camera.position, T=controls.target, L=camLimits(), AX=['x','y','z'];
  let a=k;
  for(const x of AX){ const d=P[x]-F[x], v=F[x]+d*k, b=v<L.p[x][0]?L.p[x][0]:v>L.p[x][1]?L.p[x][1]:null;
    if(b!=null&&Math.abs(d)>1e-9){ const m=(b-F[x])/d; a=k>1?Math.max(1,Math.min(a,m)):Math.min(1,Math.max(a,m)); } }
  if(k<1&&minDist) a=Math.min(1,Math.max(a,minDist/P.distanceTo(F)));
  if(Math.abs(a-1)<1e-6) return;
  const p=P.clone().sub(F).multiplyScalar(a).add(F), t=T.clone().sub(F).multiplyScalar(a).add(F), dir=t.clone().sub(p);
  let s=dir.length(); if(s<1e-6) return; dir.divideScalar(s);
  if(tz!=null&&dir.z>0.05&&tz-p.z>0.5) s=(tz-p.z)/dir.z;
  let s0=0.2, s1=1e9;   // 視線が注視点の範囲の中にある区間
  for(const x of AX){ if(Math.abs(dir[x])<1e-9){ if(p[x]<L.t[x][0]||p[x]>L.t[x][1]) return; continue; }
    const u=(L.t[x][0]-p[x])/dir[x], w=(L.t[x][1]-p[x])/dir[x]; s0=Math.max(s0,Math.min(u,w)); s1=Math.min(s1,Math.max(u,w)); }
  if(s0>s1) return;   // 視線が範囲を通らない＝動かさない
  P.copy(p); T.copy(p).addScaledVector(dir,Math.max(s0,Math.min(s1,s))); }
controls.addEventListener('change',clampCamera);   // 操作時にも即時クランプ（毎フレームのtick側と二重で確実）
// 開発用の窓口は「pywebview外（ブラウザ）かつURLに ?dev=1」の時だけ（配布版exe・通常利用には置かない。2026-09-28）
const NLM_DEV=(()=>{ try{ return !window.pywebview&&new URLSearchParams(location.search).get('dev')==='1'; }catch(_){ return false; } })();
if(NLM_DEV){ window._cam=camera; window._ctl=controls; }   // 開発用: コンソールから視点を確認・調整できるように公開
scene.add(new THREE.AmbientLight(0x5a5a5a,1.4));
const dl=new THREE.DirectionalLight(0xe8e8e8,0.7); dl.position.set(4,8,-3); scene.add(dl);

// ---- 正面プレビュー（第2レンダラ・レイヤー1=編集ヘルパは非表示） ----
camera.layers.enable(1);
camera.layers.enable(3);         // 譜面オブジェクト（プレビュー側は表示トグル対象）
function tagHelper(o){ o.traverse(c=>c.layers.set(1)); }
// ---- エラー可視化（無言で失敗しない） ----
function showErr(msg){
  if(typeof msg==='string') msg=t('m:'+msg,msg);   // 静的メッセージは辞書(m:)で翻訳。動的文字列はキー不一致でそのまま
  console.error(msg);
  const el=document.getElementById('errToast');
  el.textContent='⚠ '+msg; toastRed(el); el.style.display='block';   // 色もここで赤にする（成功の知らせを出した直後だと、緑のまま出ていた・2026-12-17）
  clearTimeout(showErr._t); showErr._t=setTimeout(()=>el.style.display='none',12000);
}
function toastRed(el){ el.style.background='#3a1216'; el.style.borderColor='#ff4d5e'; el.style.color='#ffb3bb'; }
function showOk(msg,act){   // act={label,fn}: 知らせの右にボタンを付ける（アセットの保存→［見る］。押したら閉じる・その間は長めに出す）
  if(typeof msg==='string') msg=t('m:'+msg,msg);   // 静的メッセージは辞書(m:)で翻訳
  const el=document.getElementById('errToast');
  el.textContent='✅ '+msg;
  if(act){ const b=document.createElement('button'); b.type='button'; b.className='etBtn'; b.textContent=act.label;
    b.addEventListener('click',()=>{ b.blur(); el.style.display='none'; act.fn(); }); el.appendChild(b); }
  el.style.background='#12321e'; el.style.borderColor='#56ffc1'; el.style.color='#aef0cd';
  el.style.display='block';
  clearTimeout(showErr._t); showErr._t=setTimeout(()=>{ el.style.display='none'; toastRed(el); },act?10000:4000);
}
addEventListener('error',e=>showErr(`${e.message} (${(e.filename||'').split('/').pop()}:${e.lineno})`));
addEventListener('unhandledrejection',e=>showErr('Promise: '+(e.reason&&e.reason.stack||e.reason)));

// ---- 操作のモード（2026-12-17・js/input/op-mode.js・docs/開発メモ/ChroMapperモード.md） ----
// 'nlm'＝NLM オリジナルモード／'cm'＝ChroMapper モード。bsnm_opMode が無い＝まだ聞いていない（動きは nlm）。切り替えは setOpMode だけ
let opMode=normOpMode(localStorage.getItem(OP_KEY));
/** モードごとに覚える設定の読み書き（name＝bsnm_ の後ろ）。ChroMapper モードの時だけ末尾 Cm のキーになる物がある（opStoreKey）。直に localStorage を見ない */
function opGet(name){ try{ return localStorage.getItem(opStoreKey(name,opMode)); }catch(_){ return null; } }
function opSet(name,v){ try{ localStorage.setItem(opStoreKey(name,opMode),v); }catch(_){} }
// ---- 多言語（言語パック・2026-12-09。docs/開発メモ/メニューと表示言語.md の「言語パック」・サーバーは langpack.py と serve.py の /__lang/*） ----
// 今の言語の辞書は、サーバーが「選んだ言語の利用者のパック → 同梱 →（日本語でなければ）英語 → 日本語の土台」を重ねて返す。言語の選びは
// localStorage の bsnm_lang（無い・'auto'＝Windows の表示言語＝サーバーが決める）。起動の時は js/i18n-boot.js が同期で読んだ辞書を使う
// （最初の画面の前に訳す＝下の i18nApplyAttrs をここで当てる）。langCode＝今の言語（解いた後の記号: ja・en・パックの記号）
const LANG_CODE_RE=/^[A-Za-z0-9_-]{1,32}$/;
const _langBoot=(()=>{ const b=window.__nlmI18n; return b&&b.ok&&b.dict&&typeof b.dict==='object'?b:null; })();
let LANG={}, langCode='ja', langList=null, langOs='ja';
function langSetting(){ let v=null; try{ v=localStorage.getItem('bsnm_lang'); }catch(_){} return v&&LANG_CODE_RE.test(v)?v:'auto'; }
const helpLang=()=>langCode==='ja'?'ja':'en';   // ヘルプのページ・変更履歴・更新の知らせは日英だけ＝ほかの言語の画面は英語
/** /__lang/dict の答えを使う。訳文はinnerHTMLへも差し込まれるため、タグを含む訳(=配布された細工lang等)は捨てて既定文にする（正規の訳に'<'は無い・サーバーでも捨てている） */
function langTake(r){
  const d={};
  for(const k in r.dict){ const v=r.dict[k]; if(k==='__proto__') continue;
    if(typeof v!=='string'||v.includes('<')){ console.warn('lang: 不正な訳を無視',k); continue; } d[k]=v; }
  LANG=d; langCode=LANG_CODE_RE.test(r.lang||'')?r.lang:'ja';
  if(Array.isArray(r.list)) langList=r.list;
  if(r.os==='ja'||r.os==='en') langOs=r.os;
}
if(_langBoot) langTake(_langBoot);
function t(k,def){ return (LANG&&Object.prototype.hasOwnProperty.call(LANG,k))?LANG[k]:def; }
const TL=(k,def)=>t(k,def);   // t()の安全な別名（引数名tでシャドウされる関数=srcCardHTML等の内部からも翻訳できるように）
function tf(key,def,vars){ let s=t(key,def); if(vars) for(const k in vars) s=s.split('{'+k+'}').join(String(vars[k])); return s; }   // 差し込み穴つき翻訳（動的値を含むトースト用。{name}等を置換）
/** 静的な HTML の data-i18n（文字）・data-i18n-t（title）・data-i18n-ph（placeholder）を今の言語で当てる（既定の文＝今の字） */
function i18nApplyAttrs(){
  document.querySelectorAll('[data-i18n]').forEach(el=>{ el.textContent=t(el.dataset.i18n,el.textContent); });
  document.querySelectorAll('[data-i18n-t]').forEach(el=>{ el.title=t(el.dataset.i18nT,el.title); });
  document.querySelectorAll('[data-i18n-ph]').forEach(el=>{ el.placeholder=t(el.dataset.i18nPh,el.placeholder); });
  syncKeyHints();
}
/** 案内の文の {key} に入れる字: 操作の id＝今のキー・'@…'＝モードで変わるマウスの操作など。起動の頭（割り当ての表ができる前）は空（loadLang がもう一度当てる） */
function hkStr(id){ try{
  if(id==='@zoom') return opMode==='cm'?t('hk.zoomCm','右ボタンを押しながらホイール'):t('hk.zoom','Ctrl+ホイール');
  if(id==='@diff') return opMode==='cm'?t('hk.diffCm','1～5キー（3Dの上では Ctrl+1～5）'):t('hk.diff','1～5キー');
  return comboStr(effBind(id)).replace(/ \+ /g,'+'); }catch(_){ return ''; } }
/** data-hk="操作の id" の付いた要素: 文の {key} を今のキーにする（言語・割り当て・モードを変えた時に当て直す） */
function syncKeyHints(){ document.querySelectorAll('[data-hk]').forEach(el=>{ const f=s=>s.split('{key}').join(hkStr(el.dataset.hk));
  if(el.dataset.i18n&&HK_DEF[el.dataset.i18n]) el.textContent=f(t(el.dataset.i18n,HK_DEF[el.dataset.i18n]));
  if(el.dataset.i18nT&&HK_DEF[el.dataset.i18nT]) el.title=f(t(el.dataset.i18nT,HK_DEF[el.dataset.i18nT])); }); }
const HK_DEF={};   // data-hk の付いた要素の、{key} の入った既定の文（editor.html・buildToolbar の文。訳が無い時に使う）
document.querySelectorAll('[data-hk]').forEach(el=>{ if(el.dataset.i18n) HK_DEF[el.dataset.i18n]=el.textContent; if(el.dataset.i18nT) HK_DEF[el.dataset.i18nT]=el.title; });
if(_langBoot) i18nApplyAttrs();   // 最初の画面の前に（モジュールは HTML を読み終えた後に動く＝静的な要素はもうある）
/** 言語の辞書を読み直して画面を訳し直す。pre＝起動の時に i18n-boot.js が読んだ答え（あれば通信しない） */
let _langSeq=0;
async function loadLang(pre){ const my=++_langSeq;
  let r=pre||null;
  if(!r){ try{ const j=await (await fetch('__lang/dict?lang='+encodeURIComponent(langSetting()),{cache:'no-cache'})).json(); if(j&&j.ok&&j.dict&&typeof j.dict==='object') r=j; }catch(e){ console.warn('lang読込失敗',e); } }
  if(my!==_langSeq) return;   // 待っている間に別の言語を頼んだ＝前の答えは捨てる（続けて切り替えた時に、遅れて届いた前の言語で上書きしない・2026-12-17）
  if(r) langTake(r); else { LANG={}; langCode='ja'; }
  i18nApplyAttrs();
  syncLangSel();
  document.documentElement.style.setProperty('--srcon', JSON.stringify('● '+t('ui.srcActive','出力中')));   // CSS ::after（出力中バッジ）の翻訳
  setPvMode(pvMode); setNodeMode(nodeMode); updateMainModeLabel(); updateNodeColLabel();
  if(typeof refreshInspector==='function') refreshInspector();   // INFOノードカード/曲情報など動的生成テキストを再翻訳（言語切替時）
  if(document.getElementById('tbDirPanel')) buildDirPanel();
  if(typeof updateModeIndicator==='function') updateModeIndicator();   // 配置/編集モード表示は動的管理（data-i18n非依存）＝言語切替でも現在モードの訳語を出す
  refreshJdInfo();   // JD/RT表示（差し込み穴つき）
  try{ updateLightColorTB(); }catch(_){}   // 配置色ボタンの説明（ツールチップ）
  try{ if(document.getElementById('keyEditBody')) renderKeyEditor(); }catch(_){}   // ショートカット編集の操作名
  try{ if(typeof renderLibList==='function') renderLibList(); }catch(_){}   // MEDIAの「アセット」など
  try{ for(const l of libDirs) if(l.asset) for(const it of l.items) assetCardText(it); }catch(_){}   // アセットのカードの個数・長さ
  try{ libView.relabel(); libFilter.relabel(); libView.refresh(); libOnline.relabel(); }catch(_){}   // MEDIAの詳細表示の見出し・件数・出どころ・★の計算の帯・環境設定の状態（起動の途中で呼ばれた時はまだ無い）
  try{ if(reviewPanel) reviewPanel.relabel(); }catch(_){}   // 審査の指摘の一覧（開いていれば）
  try{ if(replayPane) replayPane.relabel(); }catch(_){}   // REPLAY の一覧・知らせ
  try{ if(langPack) langPack.relabel(); }catch(_){}   // 言語パックの窓（開いていれば）
  try{ opDialogs.syncPrefs(); }catch(_){}   // 環境設定の「今の割り当て: …」
}
// ---- ペインモード（Tabで切替。マウスの乗っているペインが対象） ----
let curTab='tabFolder', pvMode='media', nodeMode='edit', nodeColMode='nle', hoverPane='main';   // 起動時はMEDIAを先に表示（ヘルバ様指示）
async function setModeLabel(id,icon,txt,nextTxt){ const el=document.getElementById(id);
  const tip=escHtml(tf('ui.mlNext','クリックで {mode} へ切り替え',{mode:nextTxt.toUpperCase()}));
  el.innerHTML=(await tbIcon(icon))+`<span class="mlMain">${txt.toUpperCase()}</span>`
    +`<span class="mlNext" title="${tip}">${await tbIcon('cycle_tab')}<span>${nextTxt.toUpperCase()}</span></span>`;
}
/** 左上の窓の見出し（2026-11-22 利用者「Tab で3つ切り替わることが分からない・3つ並べて今の所に枠を」）:
 * 今の画面のアイコン → ［TAB］（押すと次へ＝.mlNext） → MEDIA・PREVIEW・REPLAY をいつも同じ順に並べ、今の物（.mlMain）だけ大きい字で紫の枠に入れる。
 * ほかの2つ（.mlItem）は小さい灰色の字で、押すとその画面へ直接移る。幅は MEDIA・REPLAY の見出しの部品が測って横に詰める（lib-layout.js・replay-pane.js） */
let _pvLabelSeq=0;
async function setPvModeLabel(m){ const el=document.getElementById('pvModeLabel'); if(!el) return; const my=++_pvLabelSeq;
  const nm={media:t('mode.media','Media'),preview:t('mode.preview','Preview'),replay:t('mode.replay','Replay')};
  const go=k=>escHtml(tf('ui.mlNext','クリックで {mode} へ切り替え',{mode:nm[k].toUpperCase()}));
  let h=(await tbIcon({media:'folder',preview:'eye',replay:'replay'}[m]))+`<span class="mlNext mlTab" title="${go(pvNext(m))}">${await tbIcon('cycle_tab')}</span><span class="mlSet">`;
  for(const k of PV_MODES){ const s=escHtml(nm[k].toUpperCase());
    h+=k===m?`<span class="mlMain mlCur" data-mode="${k}">${s}</span>`:`<span class="mlItem" data-mode="${k}" title="${go(k)}">${s}</span>`; }
  if(my===_pvLabelSeq) el.innerHTML=h+'</span>';   // 続けて切り替えた時に、前の分（アイコンを待っている間）で上書きしない
}
// 「[TAB] 次の画面名」はクリックでも切り替える（Tabキーと同じ＝浮いているメニューを閉じてから切り替え・2026-10-12）。
// ラベル全体はクリックを下の3D/NLEへ通す（pointer-events:none）が、.mlNext（と左上の窓の .mlItem）だけは受ける。下の配置・範囲選択などを始めないよう伝播を止める
{ const onNext=(id,fn)=>{ const el=document.getElementById(id); if(!el) return;
    el.addEventListener('pointerdown',e=>{ if(e.target.closest('.mlNext,.mlItem')) e.stopPropagation(); });
    el.addEventListener('click',e=>{ const it=e.target.closest('.mlNext,.mlItem'); if(!it) return; e.stopPropagation(); closeFloatUI(); fn(it); }); };
  onNext('pvModeLabel',it=>setPvMode(it.dataset.mode||pvNext(pvMode)));
  onNext('nodeColModeLabel',()=>setNodeColMode(nodeColMode==='nle'?'info':'nle'));
  onNext('mainModeLabel',()=>setLightMode(!lightMode)); }
// 左上の窓: MEDIA → PREVIEW → REPLAY → MEDIA（Tab・見出しの「[TAB] 次」のクリック。REPLAY は 2026-11-22・js/replay/replay-pane.js）。
// REPLAY の間は PREVIEW の3D（pv4）を描かない（毎フレームの描画は curTab==='bodyPv' の時だけ）。REPLAY から離れるとリプレイを止めて外す
const PV_MODES=['media','preview','replay'];
function pvNext(m){ return PV_MODES[(PV_MODES.indexOf(m)+1)%PV_MODES.length]; }
function setPvMode(m){ if(!PV_MODES.includes(m)) m='media';
  const was=pvMode; pvMode=m; curTab=m==='preview'?'bodyPv':m==='replay'?'bodyRp':'tabFolder';
  document.getElementById('bodyPv').classList.toggle('on',m==='preview');
  document.getElementById('tabFolder').classList.toggle('on',m==='media');
  { const rp=document.getElementById('bodyRp'); if(rp) rp.classList.toggle('on',m==='replay'); }
  setPvModeLabel(m);
  if(m==='media') renderMetaList();
  if(replayPane){ if(m==='replay'&&was!=='replay') replayPane.show(); else if(m!=='replay') replayPane.hide(); }
}
function setNodeMode(m){ nodeMode='edit';   // INFOモードは廃止（ノード側で編集）
  document.getElementById('infoPanel').style.display='none';
}
// ノード列: NLE（レイヤー/Musicタイムライン＋ボリューム）⇄ INFO（曲情報バー）をTab/クリックで切替
function setNodeColMode(m){ nodeColMode=m; const info=(m==='info'), gid=id=>document.getElementById(id);
  const ins=gid('inspcol'); if(ins) ins.style.display=info?'block':'none';
  renderModeKeys();   // 右列のショートカット表示をNLE/INFOの中身へ（ヘッダーは温存しボディだけ差し替え）
  if(typeof applyShowKeys==='function') applyShowKeys();   // NLE/INFOで表示トグルが別（設定5分割）
  const np=gid('nodepane'), ov=gid('overview'), sp=gid('specPane'), vm=gid('vmcol');
  if(np) np.style.display=info?'none':''; if(ov) ov.style.display=info?'none':''; if(sp) sp.style.display=info?'none':''; if(vm) vm.style.display=info?'none':'flex';
  { const dt=gid('diffTools'); if(dt) dt.style.display=info?'none':'flex'; }   // 難易度バーはNLE専用（INFOでは隠す）
  { const mb=gid('musicBar'); if(mb) mb.style.display=info?'none':'flex'; }   // BPM/メトロ/プレビュー秒の帯もNLE専用
  if(info&&typeof layoutInfoNodes==='function'){ layoutInfoNodes(); if(typeof infoAutoCenter==='function') infoAutoCenter(); }   // センタリングは他パネルを隠してinspcolが最終サイズになった後（先に呼ぶと縮んだ矩形で計算され上に寄る）
  updateNodeColLabel();
  if(!info) resize();
}
function updateNodeColLabel(){ const info=(nodeColMode==='info');   // 他モードラベルと同一様式（アイコン＋TABピル）。言語切替でも作り直す（ツールチップの訳）
  setModeLabel('nodeColModeLabel', info?'info':'nle', info?'INFO':'NLE', info?'NLE':'INFO'); }
// 早見表（画面に浮かぶショートカット一覧）の行: [説明, 操作] / ['---']=区切り線。説明は sk:、操作は skk: で訳す（操作は {…} を含んだままの文字列が訳のキー）。
// 操作の {id} は ACTIONS の今のキー＝ショートカット編集で変えると早見表も変わる（keyText）。再割当できないキーとマウス操作はそのまま書く。
// 説明・操作は関数でもよい（モードで変わる行）。新しいショートカットを足したら、ここにも足す
const KEYS_COMMON=[
  ['回転','🖱️ 中ドラッグ'],
  ['パン','Shift + 🖱️ 中ドラッグ'],
  ['ズーム','Ctrl + 🖱️ ホイール'],
  ['範囲選択','🖱️ 左ドラッグ'],
  ['追加選択','Shift + 🖱️ 左クリック/ドラッグ'],
  ['選択解除','{deselect}'],
  ['キャンセル・解除','Esc'],   // 3D=押すたびに1つずつ（壁の作成→貼り付けの追従→ギズモ→LIGHTING→配置モード）/ NLE=貼り付けの取消・分割モードと選択の解除
  ['---'],
  ['削除','{del} / Del'],
  ['取り消し','{undo}'],
  ['やり直し','{redo}'],
  ['コピー / 貼り付け / カット','{copy} ／ {paste} ／ {cut}'],
  ['---'],
  ['再生 / 停止','{play}'],
  ['タイムライン操作','🖱️ ホイール'],
  ['1コマ進む / 戻る','{frameNext} ／ {framePrev}'],
  ['スタート / 曲末へ','{jumpStart} ／ {jumpEnd}'],
  ['4拍イージング','Ctrl + Shift + ← ／ →'],
  ['---'],
  ['スナップパイ','{snapPie}'],
  ['再生ヘッドにジャンプ','{jumpHead}'],
  ['マーカー挿入','{markerAdd}'],   // 区切り線はここまでで打ち止め（3Dビューの高さに収める。Escの行を足した時に、最後の行が下にはみ出した）
  ['前/次のマーカーへ','{markerPrev} ／ {markerNext}'],
  ['難易度切替',()=>lightMode?'1〜5（Easy〜Expert+・LIGHTINGでは3Dの外で）':'1〜5（Easy〜Expert+）'],   // LIGHTINGの3D上の数字は色を選ぶ
];
const KEYS_NOTE=[
  ['配置モード / カメラ固定モード切替','{camMode}'],
  ['追加','🖱️ 左クリック'],
  ['削除','🖱️ 右クリック'],
  ['配置パイ（ノーツ/ボム/壁）','{notePie}'],
  ['向き回転','Alt + 🖱️ ホイール'],
  ['向きを90°回す（反時計 / 時計回り）','{noteRot90L} ／ {noteRot90R}'],
  ['置いたら向きを反転（入/切）','{noteAutoFlip}'],
  ['ドットにする','{noteDot}'],
  ['色の反転','{noteFlip}'],
  ['アーク / チェーン','2個以上 {noteArc} ／ {noteChain}・C（同色連続ペア）'],
  ['アーク','Alt + 🖱️ ホイール = mu（頭曲率）／ Ctrl + Alt + 🖱️ ホイール = tmu（尾曲率）'],
  ['アークの巻き方向','Shift + Alt + 🖱️ ホイール'],
  ['アークの端・チェーンの頭の向き','その上で Alt + 🖱️ ホイール'],
  ['チェーン','Shift + 🖱️ ホイール = 分割数 ／ Ctrl + Alt + 🖱️ ホイール = squish（詰め）'],
  ['壁のサイズ','{noteWall}'],
  ['貼り付けの確定','Enter'],
  ['直前ノーツ表示 切替','{auxPrev}'],
];
const KEYS_LIGHT=[
  ['配置モード / カメラ固定モード切替','{camMode}'],
  ['追加','🖱️ 左クリック'],
  ['重ねて置く','Ctrl + 🖱️ 左クリック'],
  ['削除(ライト)','🖱️ 右クリック'],
  ['ライト動作パイ','{lightPie}'],
  [()=>chromaMode?'色を選ぶ（左・右・白）':'色を選ぶ（①・②・白）','{lightCol1} / {lightCol2} / {lightCol3}'],
  ['色を回転','{lightCycle}'],
  ['カラーパイ','{lightColorPie}'],
  ['強さの増減','Alt + 🖱️ ホイール（±10）'],
  ['強さを±1刻みで増減','Ctrl + Alt + 🖱️ ホイール'],
  ['レーザー速度の増減','SPEEDレーンで Alt + 🖱️ ホイール（±1）'],
];
const KEYS_NLE=[   // 右列（NLE）
  ['時間移動','🖱️ ホイール'],
  ['ズーム','Ctrl + 🖱️ ホイール'],
  ['表示の移動','🖱️ 中ドラッグ'],
  ['カット','{nleCut}'],
  ['分割モード（クリックで分割）','R'],
  ['マージ','{nleMerge}'],
  ['ロック/ソロ/ミュート','{nleLock} / {nleSolo} / {nleMute}'],
  ['単独編集（ノーツのレーン）','{nleEditOnly}'],
  ['リンク / リンクして貼り付け','{nleLink} ／ {nleLinkPaste}'],
];
const KEYS_NODE=[['新規ノード','🖱️ 右クリック'],['全ノードの中央へ','{jumpHead}']];   // 右列（INFO）
// ================= ショートカット リマップ基盤（データ駆動・ヘルバ様指定 2026-07-15）=================
// ACTIONS = 再割当できるキー系ショートカットの一元定義。def=既定バインド {k:キー, c:Ctrl, a:Alt, s:Shift}。
// マウス/ホイール操作は再割当対象外（ショートカット表に参考表示）。
// ※Phase2 実施済み(2026-07-15)：keydown/keyup各ハンドラの直書きキー判定を hit(e,id) / effBind へ置換＝ショートカット編集の再割当が実際に反映される。既定バインドのままなら挙動は不変。
const ACTIONS=[
  // 共通
  {id:'play',        cat:'common', label:'再生 / 停止',            def:{k:' '}},
  {id:'frameNext',   cat:'common', label:'1コマ進む',             def:{k:'ArrowRight'}},
  {id:'framePrev',   cat:'common', label:'1コマ戻る',             def:{k:'ArrowLeft'}},
  {id:'jumpStart',   cat:'common', label:'スタートへ',            def:{k:'ArrowLeft', c:true}},
  {id:'jumpEnd',     cat:'common', label:'曲末へ',                def:{k:'ArrowRight',c:true}},
  {id:'snapPie',     cat:'common', label:'スナップパイ',          def:{k:','}},
  {id:'jumpHead',    cat:'common', label:'再生ヘッドにジャンプ',  def:{k:'.'}},
  {id:'markerAdd',   cat:'common', label:'マーカー挿入',          def:{k:'e', c:true}},
  {id:'markerPrev',  cat:'common', label:'前のマーカーへ',        def:{k:'[', c:true}},
  {id:'markerNext',  cat:'common', label:'次のマーカーへ',        def:{k:']', c:true}},
  {id:'undo',        cat:'common', label:'取り消し',              def:{k:'z', c:true}},
  {id:'redo',        cat:'common', label:'やり直し',              def:{k:'z', c:true, s:true}},
  {id:'copy',        cat:'common', label:'コピー',                def:{k:'c', c:true}},
  {id:'paste',       cat:'common', label:'貼り付け',              def:{k:'v', c:true}},
  {id:'cut',         cat:'common', label:'カット',                def:{k:'x', c:true}},
  {id:'save',        cat:'common', label:'保存',                  def:{k:'s', c:true}},
  {id:'saveAs',      cat:'common', label:'名前を付けて保存',      def:{k:'s', c:true, s:true}},
  {id:'open',        cat:'common', label:'開く',                  def:{k:'o', c:true}},
  {id:'del',         cat:'common', label:'削除',                  def:{k:'x'}},
  {id:'deselect',    cat:'common', label:'選択解除',              def:{k:'a'}},   // 全ペイン共通（3D/NLE/INFO/ノード）＝そのペインの選択だけを解除（ヘルバ様指定）
  {id:'lightMode',   cat:'common', label:'NOTES / LIGHTING 切替', def:{k:'Tab'}},   // Tabに一本化（3Dビュー上）。旧L切替は廃止（Lはレーンロック専用・ヘルバ様指定 2026-07-15）
  {id:'camMode',     cat:'common', label:'配置 / カメラ固定モード切替',  def:{k:'q'}},
  // ここから def:null の物は ChroMapper モードだけの操作（キーは js/input/cm-keys.js の CM_KEYS・処理は cm-input.js）。NLM オリジナルモードの一覧には出さない
  {id:'goBeat',      cat:'common', label:'拍の数字を入れて移動',  def:null},
  {id:'muteHit',     cat:'common', label:'ノーツの音を消す（入/切）', def:null},
  {id:'muteMetro',   cat:'common', label:'メトロノーム（入/切）', def:null},
  // 3D ビュー（NOTES・LIGHTING のどちらでも）
  {id:'delTool',     cat:'view',   label:'消す道具（入/切）',      def:null},
  {id:'mirror',      cat:'view',   label:'左右反転',              def:null},
  {id:'mirrorColor', cat:'view',   label:'色だけ反転',            def:null},
  {id:'mirrorTime',  cat:'view',   label:'時間の反転',            def:null},
  {id:'pasteOver',   cat:'view',   label:'上書き貼り付け',        def:null},
  {id:'moveL',       cat:'view',   label:'左のマスへ',            def:null},
  {id:'moveR',       cat:'view',   label:'右のマスへ',            def:null},
  {id:'moveU',       cat:'view',   label:'上のマスへ',            def:null},
  {id:'moveD',       cat:'view',   label:'下のマスへ',            def:null},
  {id:'moveFwd',     cat:'view',   label:'後の時間へ（1 刻み）',  def:null},
  {id:'moveBack',    cat:'view',   label:'前の時間へ（1 刻み）',  def:null},
  {id:'camReset',    cat:'view',   label:'視点を定位置へ',        def:null},
  // NOTES
  {id:'noteFlip',    cat:'notes',  label:'色の反転',              def:{k:'f'}},
  {id:'noteDot',     cat:'notes',  label:'ドットにする',          def:{k:'d'}},
  {id:'noteArc',     cat:'notes',  label:'アーク作成',            def:{k:'r', c:true}},
  {id:'noteChain',   cat:'notes',  label:'チェーン作成',          def:{k:'t', c:true}},
  {id:'noteWall',    cat:'notes',  label:'壁のサイズ',            def:{k:'s'}},
  {id:'notePie',     cat:'notes',  label:'配置パイ',              def:{k:'w'}},
  {id:'auxPrev',     cat:'notes',  label:'直前ノーツ表示 切替',   def:{k:'h'}},
  {id:'noteRot90L',  cat:'notes',  label:'向きを90°回す（反時計回り）', def:{k:'v'}},   // Alt+ホイール（±45°）と同じ対象（2026-12-13）。V・B＝D・F の下の空いたキー
  {id:'noteRot90R',  cat:'notes',  label:'向きを90°回す（時計回り）',   def:{k:'b'}},
  {id:'noteAutoFlip',cat:'notes',  label:'置いたら向きを反転（入/切）', def:{k:'g'}},   // 既定はオン（bsnm_autoFlip が '0' の時だけオフ・2026-12-13 利用者の決定）
  {id:'dirU',        cat:'notes',  label:'向き 上',               def:null},   // 上下左右は 2 つ同時で斜め
  {id:'dirL',        cat:'notes',  label:'向き 左',               def:null},
  {id:'dirD',        cat:'notes',  label:'向き 下',               def:null},
  {id:'dirR',        cat:'notes',  label:'向き 右',               def:null},
  {id:'dirUL',       cat:'notes',  label:'向き 左上',             def:null},
  {id:'dirUR',       cat:'notes',  label:'向き 右上',             def:null},
  {id:'dirDL',       cat:'notes',  label:'向き 左下',             def:null},
  {id:'dirDR',       cat:'notes',  label:'向き 右下',             def:null},
  {id:'brushRed',    cat:'notes',  label:'赤のノーツ',            def:null},   // 3D の上だけ（ほかの上の数字は難易度）
  {id:'brushBlue',   cat:'notes',  label:'青のノーツ',            def:null},
  {id:'brushBomb',   cat:'notes',  label:'ボム',                  def:null},
  {id:'brushWall',   cat:'notes',  label:'壁',                    def:null},
  // LIGHTING
  {id:'lightOn',     cat:'light',  label:'動作 オン',             def:null},
  {id:'lightFlash',  cat:'light',  label:'動作 フラッシュ',       def:null},
  {id:'lightOff',    cat:'light',  label:'動作 オフ',             def:null},
  {id:'lightFade',   cat:'light',  label:'動作 フェード',         def:null},
  {id:'lightTrans',  cat:'light',  label:'動作 トランジション',   def:null},
  {id:'lightZero',   cat:'light',  label:'押している間 値 0',     def:null},
  {id:'lightHalf',   cat:'light',  label:'押している間 値を半分', def:null},
  {id:'lightCycle',  cat:'light',  label:'色を回転',              def:{k:'f'}},
  {id:'lightPie',    cat:'light',  label:'ライト動作パイ',        def:{k:'w'}},
  {id:'lightColorPie',cat:'light', label:'カラーパイ',            def:{k:'c'}},
  {id:'lightCol1',   cat:'light',  label:'色を選ぶ ①',            def:{k:'1'}},   // 3Dの上だけ（他のペインの数字は難易度切替）。クロマ時は ①=左・②=右の色
  {id:'lightCol2',   cat:'light',  label:'色を選ぶ ②',            def:{k:'2'}},
  {id:'lightCol3',   cat:'light',  label:'色を選ぶ 白',           def:{k:'3'}},
  // NLE
  {id:'nleCut',      cat:'nle',    label:'カット',                def:{k:'c'}},
  {id:'nleMerge',    cat:'nle',    label:'マージ',                def:{k:'g', c:true}},
  {id:'nleLock',     cat:'nle',    label:'レーン ロック',         def:{k:'l'}},
  {id:'nleSolo',     cat:'nle',    label:'レーン ソロ',           def:{k:'s'}},
  {id:'nleMute',     cat:'nle',    label:'レーン ミュート',       def:{k:'m'}},
  {id:'nleEditOnly', cat:'nle',    label:'レーン 単独編集',       def:{k:'e'}},   // マウスの下のノーツのレーンの単独編集を入/切（Ctrl+E はマーカー挿入＝別物）
  {id:'nleLink',     cat:'nle',    label:'クリップをリンク',      def:{k:'k'}},   // 選んだクリップをリンクする（2026-10-19。L/S/M/E と同じ並びの空きキー）
  {id:'nleLinkPaste',cat:'nle',    label:'リンクして貼り付け',    def:{k:'v', c:true, s:true}},
];
const ACT_BY_ID={}; for(const a of ACTIONS) ACT_BY_ID[a.id]=a;
function actLabel(a){ if(a&&a.id==='snapPie'&&opMode==='cm') return t('act.cmSnap','分割の入れ替え（押し続ける=パイ）');   // ChroMapper モードの X は、短く押すと A/B の入れ替え
  return a&&a.id?t('act.'+a.id,a.label):((a&&a.label)||''); }   // ショートカット編集に出す操作名（言語に合わせる）
const ACT_CATS=[['common','共通'],['view','3D ビュー'],['notes','NOTES'],['light','LIGHTING'],['nle','NLE']];
let _keymap={};   // ユーザー上書き {id:{k,c,a,s}}。既定と異なるものだけ保持。今のモードの分（NLM＝bsnm_keymap・ChroMapper モード＝bsnm_keymapCm）
let _bindMemo=new Map();   // 操作の id → 今効くキーの並び（割り当て・モードを変えたら空にする）
function loadKeymap(){ try{ _keymap=JSON.parse(opGet('keymap')||'{}')||{}; }catch(_){ _keymap={}; } _bindMemo.clear(); }
loadKeymap();
function saveKeymap(){ opSet('keymap',JSON.stringify(_keymap)); _bindMemo.clear();   // bsnm_* なので config/settings.json へ自動ミラー
  syncBindUI(); }
/** キーの表示のある所を、今の割り当て・モードで描き直す: 早見表・向きの一覧の「置いたら向きを反転」・案内の文（メニューは開く時に入れる） */
function syncBindUI(){ renderModeKeys(); syncAutoFlipUI(); syncKeyHints(); }
/** 初めの割り当て（今のモード）。並びの先頭＝変えられる物・2 つ目から＝いつも効く別のキー（ChroMapper モードだけ） */
function defBinds(id){ if(opMode==='cm') return CM_KEYS[id]||[]; const a=ACT_BY_ID[id]; return a&&a.def?[a.def]:[]; }
/** 今効くキーの並び（上書き優先）。2 つ目からのキーは、利用者がほかの操作に割り当てたら、そちらへ譲る */
function effBinds(id){ let r=_bindMemo.get(id); if(r) return r;
  const d=defBinds(id), u=_keymap[id], first=u||d[0];
  r=first?[first,...d.slice(1).filter(b=>!sameBind(b,first)&&!Object.keys(_keymap).some(k=>k!==id&&sameBind(_keymap[k],b)))]:[];
  _bindMemo.set(id,r); return r; }
function effBind(id){ return effBinds(id)[0]||null; }   // 実効バインド（表示・変更の対象＝並びの先頭）
function _normKey(k){ return (k&&k.length===1)?k.toLowerCase():k; }   // 1文字キーは小文字化（大小無視）
/** 割り当てと比べるキー。ChroMapper モードではテンキーの数字を上の数字と分ける（'Numpad7' 等＝e.code。NumLock も関係なくなる） */
function keyOf(e){ return opMode==='cm'&&/^Numpad\d$/.test(e.code||'')?e.code:_normKey(e.key); }
function comboFromEvent(e){ return {k:keyOf(e), c:!!e.ctrlKey||!!e.metaKey, a:!!e.altKey, s:!!e.shiftKey}; }
function sameBind(x,y){ return !!x&&!!y&&_normKey(x.k)===_normKey(y.k)&&!!x.c===!!y.c&&!!x.a===!!y.a&&!!x.s===!!y.s; }
// hit(e,id): 押されたキーが action id の実効バインドと一致するか（Phase2でハンドラの直書き判定を置換）
function hit(e,id){ const bs=effBinds(id); if(!bs.length) return false; const c=comboFromEvent(e); return bs.some(b=>sameBind(c,b)); }
function comboStr(b){ if(!b) return '—';
  let s=''; if(b.c) s+='Ctrl + '; if(b.a) s+='Alt + '; if(b.s) s+='Shift + ';
  const k=b.k===' '?'Space':b.k==='ArrowLeft'?'←':b.k==='ArrowRight'?'→':b.k==='ArrowUp'?'↑':b.k==='ArrowDown'?'↓':/^Numpad\d$/.test(b.k||'')?'Num'+b.k.slice(6):(b.k&&b.k.length===1?b.k.toUpperCase():b.k);
  return s+k; }
/** 早見表の操作の文字: 訳してから {id} を ACTIONS の今のキーに置き換える（英語=skk:キーは日本語を含む操作のみ辞書化・純キーはそのまま） */
function keyText(tpl){ const vars={};
  for(const m of tpl.match(/\{\w+\}/g)||[]){ const id=m.slice(1,-1); if(ACT_BY_ID[id]) vars[id]=comboStr(effBind(id)); }
  return tf('skk:'+tpl,tpl,vars); }
function keyRows(arr){ const v=x=>typeof x==='function'?x():x;
  // キーは config/settings.json（bsnm_keymap）由来なので escHtml を通す
  return arr.map(([d,k])=>d==='---'?'<div class="mksep"></div>'
    :`<div class="mkrow"><span class="mkd">${escHtml(t('sk:'+v(d),v(d)))}</span><span class="mk">${escHtml(keyText(v(k)))}</span></div>`).join(''); }
function renderModeKeys(){   // 3つの早見表を、今のモード・言語・キーの割り当てで描く
  // 題名＝環境設定「ショートカット表示」の項目名（たたむと題名だけが残る＝何の一覧か分かるように）
  const put=(id,arr,title)=>{ const el=document.getElementById(id); if(!el) return;
    (el.querySelector('.mkbody')||el).innerHTML=keyRows(arr);
    const tt=el.querySelector('.mktitle'); if(tt) tt.textContent='⌨ '+title; };
  const cm=opMode==='cm';   // ChroMapper モードの一覧は js/input/cm-keys.js（NLE・INFO はどちらのモードも同じ）
  put('modeKeys',lightMode?(cm?CM_SHEET_LIGHT:KEYS_LIGHT):(cm?CM_SHEET_NOTE:KEYS_NOTE),lightMode?t('set.k.light','LIGHTING'):t('set.k.notes','NOTES'));
  put('commonKeys',cm?CM_SHEET_COMMON:KEYS_COMMON,t('set.k.common','標準操作'));
  put('nodeKeys',nodeColMode==='info'?KEYS_NODE:KEYS_NLE,nodeColMode==='info'?t('set.k.info','INFO'):t('set.k.node','NLE'));
}
function updateMainModeLabel(){
  renderModeKeys();
  if(typeof applyShowKeys==='function') applyShowKeys();   // NOTES/LIGHTで左上の表示切替が変わる
  const nt=t('mode.note','Notes'), lt=t('mode.light','Lighting');
  setModeLabel('mainModeLabel',lightMode?'light_on':'note',lightMode?lt:nt,lightMode?nt:lt);
  document.querySelectorAll('.tbgNoteGrp').forEach(el=>el.style.display=lightMode?'none':'');   // ノーツ系3ボックス（配置/色/アーク・チェイン）をまとめて切替
  document.querySelectorAll('.tbgLightGrp').forEach(el=>el.style.display=lightMode?'':'none');   // ライト系ボックス（動作/色/レーザー色/明るさ）をまとめて切替
  try{ updateLightColorTB(); }catch(_){}   // ライト色ツールバー(Chroma1個/バニラ5個)を現在の状態へ
}
function renderMetaList(){
  const el=document.getElementById('metaList');
  const ordered=[...sections].sort((a,b)=>a.beat-b.beat);
  el.innerHTML=ordered.length?'':`<div style="color:#5d7596">${escHtml(t('ui.noSections','セクション未作成（下部タイムラインをダブルクリック）'))}</div>`;
  ordered.forEach((s,i)=>{ const d=document.createElement('div');
    const col=SEC_COLORS[sections.indexOf(s)%SEC_COLORS.length];
    d.innerHTML=`<span style="color:${col}">■ ${escHtml(s.label)}</span><span style="color:#6f88ad">${escHtml(tf('ui.beatN','拍 {beat}',{beat:s.beat}))}</span>`;
    d.onclick=()=>{ cur=s.beat; offset=beatToTimeTM(cur); };
    el.appendChild(d); });
}

addEventListener('keydown', e=>{ if(e.key==='Control') controls.enabled=false; });
// AltはWindowsではCtrl/Shiftと違い「メニューアクセスキー」としてOS/ブラウザ側で特別扱いされ、
// ホイール操作等と絡むとkeyupが届かず「押されたまま」に見える不具合が起きうる（Alt+ホイールで方向を
// 変えた後、ノーツの移動ギズモが反応しなくなり、Altをもう一度押すと直る症状の原因・ヘルバ様報告 2026-09-20）。
// keydown側でこの経路に入らせない（既定動作を止める）ことで発生を防ぐ。
addEventListener('keydown', e=>{ if(e.key==='Alt') e.preventDefault(); });
addEventListener('keyup',   e=>{ if(e.key==='Control') controls.enabled=true;
  // パイは「押して開き・離して確定」。離したキーが該当アクションの実効バインドと一致したら確定（再割当対応・Phase2）
  if(pieOpen){ const rk=keyOf(e), eq=id=>effBinds(id).some(b=>_normKey(b.k)===rk);
    if((pieKey===','&&eq('snapPie'))||(pieKey==='w'&&(eq('notePie')||eq('lightPie')))||(pieKey==='c'&&eq('lightColorPie'))) closePie(true); } });

// ---- 中ドラッグ回転（自前実装）: 軸はマウスのある拍のグリッド中央線 ----
let orbitDrag=null, panDrag=null;
function rotAround(pivot,axis,angle){
  const q=new THREE.Quaternion().setFromAxisAngle(axis.clone().normalize(),angle);
  camera.position.sub(pivot).applyQuaternion(q).add(pivot);
  controls.target.sub(pivot).applyQuaternion(q).add(pivot);
}
document.getElementById('main').addEventListener('pointerdown', e=>{
  if(e.button===1){
    if(e.ctrlKey||e.altKey||e.metaKey) return;   // 未設定: Ctrl/Alt/Meta+中ドラッグは無効（素=回転・Shift=パンのみ）
    if(e.shiftKey){ controls.mouseButtons.MIDDLE=null; e.preventDefault();
      panDrag={x:e.clientX,y:e.clientY}; }   // 自前パン: 速度を床までの距離基準で安定させる
    else { controls.mouseButtons.MIDDLE=null; e.preventDefault();
      // 支点=マウスポインタ直下の床位置（両モード共通。突然の180度反転を防ぐ）
      setPtr(e);
      let pv=null;
      // 床に当たっても、±12/±36を超える遠方(地平線すれすれ)はクランプでマウス直下から外れるので支点に使わない
      if(raycaster.ray.intersectPlane(floorPlane,_fv)&&Math.abs(_fv.x)<=12&&Math.abs(_fv.z)<=36)
        pv=new THREE.Vector3(_fv.x,0.4,_fv.z);
      // 床に当たらない(地平線より上)/遠すぎる時は、マウスの向きに現在の注視距離だけ進んだ点。
      // 以前はここで再生ヘッド(z=0)固定だったため「ヘッド中心に回る」感覚になっていた
      if(!pv) pv=camera.position.clone().addScaledVector(raycaster.ray.direction,camera.position.distanceTo(controls.target));
      orbitDrag={x:e.clientX,y:e.clientY,pivot:pv}; }
  }
}, true);
addEventListener('pointermove', e=>{
  if(panDrag&&cmInput&&cmInput.midHeld()) return;
  if(panDrag){
    const dx=e.clientX-panDrag.x, dy=e.clientY-panDrag.y;
    panDrag.x=e.clientX; panDrag.y=e.clientY;
    // 画面中央の視線が床と交わる距離を基準に1pxあたりの移動量を決める（2〜28にクランプ）
    const fwd=new THREE.Vector3(); camera.getWorldDirection(fwd);
    let dist=camera.position.distanceTo(controls.target);
    if(Math.abs(fwd.y)>1e-3){ const t=-camera.position.y/fwd.y; if(t>0) dist=t; }
    dist=Math.max(2,Math.min(28,dist));
    const r=cv.getBoundingClientRect();
    const f=2*Math.tan(THREE.MathUtils.degToRad(camera.fov/2))*dist/r.height*camPanSpeed;
    const right=new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld,0);
    const up=new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld,1);
    const mv=right.multiplyScalar(-dx*f).addScaledVector(up,dy*f);
    camera.position.add(mv); controls.target.add(mv); controls.update();
    return;
  }
  if(!orbitDrag) return;
  if(cmInput&&cmInput.midHeld()) return;   // ChroMapper モード: 4px 動くまでは中クリック（色の反転・消す）かもしれないので回さない
  const dx=e.clientX-orbitDrag.x, dy=e.clientY-orbitDrag.y;
  orbitDrag.x=e.clientX; orbitDrag.y=e.clientY;
  rotAround(orbitDrag.pivot,new THREE.Vector3(0,1,0),-dx*0.006*camRotSpeed);       // 中央線(縦軸)まわり
  const right=new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld,0);
  rotAround(orbitDrag.pivot,right,-dy*0.006*camRotSpeed);                           // 上下の見込み角
  controls.update();
});
addEventListener('pointerup', e=>{ if(e.button===1){ orbitDrag=null; panDrag=null; } });

// 背景の薄いグリッド（空間の基準。プレビューには映さない）
const bgGrid=new THREE.GridHelper(400,200,0x2c2c2c,0x1d1d1d);
bgGrid.position.y=-0.02; bgGrid.renderOrder=-2; scene.add(bgGrid);   // ノーツ床（-1・奥行きを書かない）より先に描く＝床が上から覆う
// ---- レーン帯のX配置（ヘルバ様指定 2026-07-18の大改修）----
// 旧: 拍番号帯を挟んで「ライト=左 / ノーツ=右」に分かれ、非編集側は減光して残していた。
// 新: モードごとに片方だけを表示し、ノーツ列は「ライトレーンと同じ場所」へ寄せる＝どちらのモードでも
//     画面上の見え方（拍番号帯との距離・レーンの位置）が揃う。拍番号帯(-NUMX)は動かさない。
// ノーツとライトはワールド座標上で重なるが、同時に表示されることが無いので問題にならない。
const NUMX=1.79;                                      // 拍番号帯の中心X（帯は動かさない＝両モード共通の基準）
const NUM_HALF=0.3;                                   // 拍番号帯の半幅（numStripGeo=PlaneGeometry(0.6,…)）
const NOTE_EDGE=1.25;                                 // ノーツ床の半幅（floor=PlaneGeometry(2.5,…)）
const NUM_GAP=(NUMX-NUM_HALF)-NOTE_EDGE;              // 帯 ↔ レーン群 の隙間（旧レイアウトのノーツ側の隙間を踏襲）
const LANE_NEAR=-(NUMX+NUM_HALF+NUM_GAP);             // レーン群の手前端＝帯の外側＋同じ隙間（ライト/ノーツ共通）
// ノーツ側は全体をこのオフセットで移動する。ワールドX計算は必ず NOTE_DX 込みで行い、
// 逆変換（マウスのワールドX → 列番号）では必ず NOTE_DX を引くこと。
const NOTE_DX=LANE_NEAR-NOTE_EDGE;
// noteRoot = ノーツ側の表示ON/OFFをまとめて切り替えるための入れ物。
// 変換は常に恒等（position/rotation/scaleを触らない）＝ローカル座標＝ワールド座標のまま。
// これにより当たり判定・ギズモ・ゴーストのX計算に一切影響を与えずに visible だけを一括制御できる。
const noteRoot=new THREE.Group(); scene.add(noteRoot);
// floor + lanes
// 奥行きは書かず、ほかの物より先に描く（2026-12-17 に枠を床へ下ろした）＝下段から床の下へ出る物（下へふくらむアーク・斜めのノーツの赤枠・点数の輪）が床に隠れない
const floor=new THREE.Mesh(new THREE.PlaneGeometry(2.5,160),new THREE.MeshStandardMaterial({color:0x141414,roughness:.9,depthWrite:false}));
floor.renderOrder=-1;
floor.rotation.x=-Math.PI/2; floor.position.set(NOTE_DX,0,20); noteRoot.add(floor);
for(let i=0;i<=4;i++){ const l=new THREE.Mesh(new THREE.BoxGeometry(0.02,0.003,160),new THREE.MeshBasicMaterial({color:0x232323,depthWrite:false}));   // 床の上の線（レーン・分割・拍）も床と同じく奥行きを書かない
  l.position.set((i-2)*LANE+NOTE_DX,0.01,20); l.renderOrder=-0.9; noteRoot.add(l); }

// 床の上の線（拍の白い線・再生ヘッドの赤い線・マウスの拍の黄色い線）と、枠の下の端の高さ。全部を同じ高さの厚みの無い面にする（2026-12-17）＝高さ（厚み）が違うと、
// 斜めから見た時に前後のずれに見える（高さの差 h は奥へ h/tan(見下ろす角度)。枠の下の端が床の高さ 0 だった時は、白い線の手前の縁に重なって手前側を隠した）。
// 同じ面なら、どの向き・高さ・距離から見ても赤い線・黄色い線は白い線の真ん中に乗る。重なる順は高さでなく描く順で決める
// （白 -0.7 → 枠 0 → 赤 8 → 黄 7。黄は半透明の組＝不透明の組の赤より後に描かれる）
const FLOOR_LINE_Y=0.015;
const HEAD_LINE_W=0.026;   // 再生ヘッドの赤い線の奥行き。拍の線（BEAT_LINE_W）はこれより広くして、手前と奥の両方に見えるようにする
/** 床に寝かせた線の面（長さ w・奥行き d） */
function floorLineGeo(w,d){ return new THREE.PlaneGeometry(w,d).rotateX(-Math.PI/2); }

// edit plane (4x3)
const editGroup=new THREE.Group(); noteRoot.add(editGroup);   // position.x は触らない（ローカル=ワールドを維持・NOTE_DXは各要素側で加算）
const cellPlanes=[];
const editGridVis=[];   // 黄色の12マス枠＋薄い塗り（配置モードでは非表示にする＝ヘルバ様指定。cellPlanes/ghostは別扱いで残す）
for(let x=0;x<4;x++)for(let y=0;y<3;y++){
  const ed=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(LANE*0.96,LAYER*0.96)),
    new THREE.LineBasicMaterial({color:0xffd82d,transparent:true,opacity:0.8}));
  ed.position.set((1.5-x)*LANE+NOTE_DX,BASE_Y+y*LAYER,0); editGroup.add(ed); editGridVis.push(ed);   // レーン軸反転（NLEの並びと一致させる）
  const p=new THREE.Mesh(new THREE.PlaneGeometry(LANE*0.96,LAYER*0.96),
    new THREE.MeshBasicMaterial({visible:false,side:THREE.DoubleSide}));
  p.position.copy(ed.position); p.userData={x,y}; editGroup.add(p); cellPlanes.push(p);
}
const editFill=new THREE.Mesh(new THREE.PlaneGeometry(4*LANE,3*LAYER),
  new THREE.MeshBasicMaterial({color:0xffd82d,transparent:true,opacity:0.06,side:THREE.DoubleSide}));
editFill.position.set(NOTE_DX,BASE_Y+LAYER,0.001); editGroup.add(editFill); editGridVis.push(editFill);

// マウス拍ライン（常時・黄）
const mouseLine=new THREE.Mesh(floorLineGeo(10.8,0.016),   // 再生ヘッドの赤い線（HEAD_LINE_W）より細く＝同じ拍に重なっても両方見える
  new THREE.MeshBasicMaterial({color:0xffd82d,transparent:true,depthWrite:false}));   // transparent＝拍番号の帯・数字（5・6）と赤い線より後に描く（下に沈まない）
mouseLine.renderOrder=7;
mouseLine.position.set(-3.5,FLOOR_LINE_Y,0); mouseLine.visible=false; scene.add(mouseLine);   // 再生ラインと同じくライティングレーンの端まで

// 再生ヘッド（赤枠+半透明赤盤、常に z=0）
const playFrame=new THREE.Group(); scene.add(playFrame);
// 再生ヘッドはノーツ側・ライト側・共通（床ライン/◆）が同居するため、モード別にvisibleを切れるよう
// 恒等変換のサブグループへ分ける（位置は一切変わらない）。共通部分は playFrame 直下に残す。
const pfNotes=new THREE.Group(); playFrame.add(pfNotes);
const pfLight=new THREE.Group(); playFrame.add(pfLight);
/** 再生ヘッドの枠の面（幅 w・床の高さ 0 から h まで）。下の端だけを床の線の高さ（FLOOR_LINE_Y）に合わせる。原点は真ん中（h/2）のまま */
function headFrameGeo(w,h){ return new THREE.PlaneGeometry(w,h-FLOOR_LINE_Y).translate(0,FLOOR_LINE_Y/2,0); }
pfNotes.add(new THREE.LineSegments(
  new THREE.EdgesGeometry(headFrameGeo(4*LANE+0.1,3*LAYER+0.1)),
  new THREE.LineBasicMaterial({color:0xff3344})));
pfNotes.children[0].position.set(NOTE_DX,BASE_Y+LAYER,0);
const playFill=new THREE.Mesh(headFrameGeo(4*LANE+0.1,3*LAYER+0.1),
  new THREE.MeshBasicMaterial({color:0xff3344,transparent:true,opacity:0.10,side:THREE.DoubleSide,depthWrite:false}));
playFill.position.set(NOTE_DX,BASE_Y+LAYER,0); pfNotes.add(playFill);
// 赤フレーム内部を4列×3行=12マスに分割（ノーツが入る部分の目安。内部線=縦3本+横2本、外枠は既存）
{ const gy0=BASE_Y-0.5*LAYER, gy1=BASE_Y+2.5*LAYER, gp=[];
  for(const gx of [-LANE,0,LANE]) gp.push(gx+NOTE_DX,gy0,0, gx+NOTE_DX,gy1,0);                       // 縦の仕切り3本（4列）
  for(const gy of [BASE_Y+0.5*LAYER,BASE_Y+1.5*LAYER]) gp.push(-2*LANE+NOTE_DX,gy,0, 2*LANE+NOTE_DX,gy,0);   // 横の仕切り2本（3行）
  const gg=new THREE.BufferGeometry(); gg.setAttribute('position',new THREE.Float32BufferAttribute(gp,3));
  pfNotes.add(new THREE.LineSegments(gg,new THREE.LineBasicMaterial({color:0xff3344,transparent:true,opacity:0.30}))); }
const playFloorLine=new THREE.Mesh(floorLineGeo(10.8,HEAD_LINE_W),
  new THREE.MeshBasicMaterial({color:0xff3344,depthTest:false,depthWrite:false}));
playFloorLine.position.set(-3.5,FLOOR_LINE_Y,0); playFloorLine.renderOrder=8; playFrame.add(playFloorLine);   // ライティングレーンの端まで届く長さ。地面に接地（浮きを解消＝ヘルバ様指定 2026-07-14）。depthTest:false+renderOrderでマーカーバナーに埋もれず常に最前面
// 拍番号レーン上の現在拍マーカー（NLEルーラーの▼に相当する赤いひし形）
const playDiamond=new THREE.Mesh(new THREE.BoxGeometry(0.17,0.012,0.17),
  new THREE.MeshBasicMaterial({color:0xff3344,depthTest:false,depthWrite:false}));
playDiamond.rotation.y=Math.PI/4; playDiamond.position.set(-NUMX,0.014,0); playDiamond.renderOrder=9; playFrame.add(playDiamond);   // 地面に接地（浮きを解消・ヘルバ様指定 2026-07-14）。最前面描画でマーカー等に埋もれない
// ---- 直前ノーツ表示（補助グリッド・2026-09-27） ----
// 基準拍より前にある赤/青それぞれの最後のノーツを、枠の左右外に置いた「半分グリッド(2×3)」へ位置・向きごと表示する。
// 4×3を真ん中で割り、ワールド+x側の2列(lineIndex 0,1)は+x外側へ、-x側(2,3)は-x外側へずらす＝画面上の左右がそのまま対応
// （赤用/青用ではない。クロス配置なら交差した側に出る）。基準: 配置モード=赤の再生ヘッド / カメラ固定モード=黄色の配置枠。
// 再生中は非表示。直前がドットならドットのみ（それ以上は遡らない）。チェーンは尾の拍・尾のマスを終点とし頭の向きで扱う。
// 赤青が同じマスに入った時だけ、そのマス内で斜めに分けて縮小表示する（重なると向きが読めないため・2026-09-28）。
// ---- 3D の見え方・操作の設定（環境設定で選ぶ物）の初めの値（2026-12-17） ----
/** 一度も選んでいない（キーが無い）時の値。モードで変わる物も js/input/op-mode.js の表で決める（ズームの中心は ChroMapper モードだけ再生ヘッド）。
 *  自分で選んだ時だけキーに保存する。モードごとに覚える物（ズームの中心）は opStoreKey がキーを分ける・床の線は両モード共通 */
function viewDefault(k){ return opDefault(k,opMode); }
function viewSetting(k,vals){ const v=opGet(k); return vals.includes(v)?v:viewDefault(k); }
function setViewSetting(k,v){ opSet(k,v); }
// 床の拍の線（bsnm_beatLine）: 'beat'＝1拍ごとを濃く（初めの値・2026-12-17 利用者の決定）／'bar'＝4拍ごとを濃く（前の見え方。1拍の線はごく薄い）。
// 1拍ごとの時も、4拍ごと（小節の頭）はほんの少し明るく太い。LIGHTING の線も同じ決まり（色は前から NOTES より少し暗い）。描くのは _tick
const BEAT_LINES={   // [NOTES の色, LIGHTING の色]
  beat:{down:[0xa8a8a8,0x8a8a8a], beat:[0x868686,0x6e6e6e], sub:0x292929},
  bar: {down:[0x555555,0x454545], beat:[0x2a2a2a,0x232323], sub:0x1f1f1f}};
// 太さ（床の上の奥行き）。どちらの設定・NOTES と LIGHTING で同じ。再生ヘッドの赤い線（HEAD_LINE_W）が真ん中に乗っても、手前と奥に赤とほぼ同じ幅の白が残る（2026-12-17 利用者の要望）。
// もっと太くすると、既定の視点の手前の線・分割 1/16（間隔 0.16）の線に対して目立ちすぎる（候補を撮って見比べた）
const BEAT_LINE_W={down:0.1,beat:0.08};
let beatLine=viewSetting('beatLine',['beat','bar']), _beatLineSub=null;   // _beatLineSub＝分割の線の色を入れた時の設定（変わった時だけ入れ直す）
function syncBeatLineUI(){ const el=document.getElementById('beatLineSel'); if(el) el.value=beatLine; }
{ const el=document.getElementById('beatLineSel');
  if(el){ syncBeatLineUI(); el.addEventListener('change',()=>{ if(!BEAT_LINES[el.value]) return; beatLine=el.value; setViewSetting('beatLine',beatLine); }); } }
const AUX_S=1.0, AUX_GAP=0.3, AUX_COLOR=0xc040ff;   // 色は再生ヘッド(赤)・カーソル(黄)と区別できる赤紫
const auxGroup=new THREE.Group(); auxGroup.visible=false; noteRoot.add(auxGroup);
let auxShow=localStorage.getItem('bsnm_auxprev')!=='0';   // 表示ON/OFF（設定のチェック＋Hキー。bsnm_*なので settings.json へ自動ミラー）
function setAuxShow(on){ auxShow=!!on; try{ localStorage.setItem('bsnm_auxprev',auxShow?'1':'0'); }catch(_){}
  const el=document.getElementById('auxPrevShow'); if(el) el.checked=auxShow;
  if(typeof stat==='function') stat(auxShow?t('msg.auxPrevOn','直前ノーツ表示 ON'):t('msg.auxPrevOff','直前ノーツ表示 OFF')); }
{ const el=document.getElementById('auxPrevShow');
  if(el){ el.checked=auxShow; el.addEventListener('change',()=>setAuxShow(el.checked)); } }
const auxNotes=new THREE.Group(); auxGroup.add(auxNotes);
function auxHalfCenter(s){ return NOTE_DX+s*(2*LANE+0.05+AUX_GAP+AUX_S*LANE); }   // s=+1:+x側 / -1:-x側（赤枠の外端+隙間+半分グリッドの半幅）
function auxCellPos(x,y){ const s=x<2?1:-1, wx=(1.5-x)*LANE+NOTE_DX;
  return [auxHalfCenter(s)+(wx-(NOTE_DX+s*LANE))*AUX_S, BASE_Y+LAYER+(y-1)*LAYER*AUX_S]; }
for(const s of [1,-1]){ const cx=auxHalfCenter(s), cy=BASE_Y+LAYER, w=2*LANE*AUX_S, h=3*LAYER*AUX_S;
  const fr=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(w,h)),new THREE.LineBasicMaterial({color:AUX_COLOR}));
  fr.position.set(cx,cy,0); auxGroup.add(fr);
  const gp=[cx,cy-h/2,0, cx,cy+h/2,0];   // 縦の仕切り1本（2列）
  for(const k of [-0.5,0.5]) gp.push(cx-w/2,cy+k*LAYER*AUX_S,0, cx+w/2,cy+k*LAYER*AUX_S,0);   // 横の仕切り2本（3行）
  const gg=new THREE.BufferGeometry(); gg.setAttribute('position',new THREE.Float32BufferAttribute(gp,3));
  auxGroup.add(new THREE.LineSegments(gg,new THREE.LineBasicMaterial({color:AUX_COLOR,transparent:true,opacity:0.35})));
  const fill=new THREE.Mesh(new THREE.PlaneGeometry(w,h),
    new THREE.MeshBasicMaterial({color:AUX_COLOR,transparent:true,opacity:0.08,side:THREE.DoubleSide,depthWrite:false}));
  fill.position.set(cx,cy,0); auxGroup.add(fill); }
let scrubDrag=false;   // シークの入口は拍番号レーンのみ（赤ライン掴みの旧ハンドルは廃止済み）

// スナップ分割線
const subPool=[]; for(let i=0;i<560;i++){ const m=new THREE.Mesh(new THREE.BoxGeometry(2.5,0.003,0.012),
  new THREE.MeshBasicMaterial({color:0x1f1f1f,depthWrite:false})); m.visible=false; m.renderOrder=-0.8; noteRoot.add(m); subPool.push(m); }

// beat lines + 拍番号
const beatPool=[]; for(let i=0;i<96;i++){ const b=new THREE.Mesh(floorLineGeo(2.5,1),   // 奥行きは scale.z（BEAT_LINE_W）
  new THREE.MeshBasicMaterial({color:0x2a2a2a,depthWrite:false})); b.visible=false; b.renderOrder=-0.7; noteRoot.add(b); beatPool.push(b); }
const numTexCache={};
function numTex(n){ if(numTexCache[n]) return numTexCache[n];
  const c=document.createElement('canvas'); c.width=128; c.height=64; const g=c.getContext('2d');
  g.font='bold 38px '+FONT; g.textAlign='center'; g.textBaseline='middle';
  g.fillStyle=(n%4===0)?'#e7e7e7':'#8a8a8a'; g.fillText(String(n),64,33);
  const t=new THREE.CanvasTexture(c); t.anisotropy=MAXANISO; numTexCache[n]=t; return t; }
// 拍番号は床に張り付いた平面（スプライト=立て看板だと画面端/浅い角度でクリック判定の帯とパララックスでズレるため）
const numGeo=new THREE.PlaneGeometry(0.72,0.36); numGeo.rotateX(-Math.PI/2); numGeo.rotateY(Math.PI/2);   // マーカーラベルと同じ向き（タイムライン方向に読む）
const numPool=[]; for(let i=0;i<96;i++){ const s=new THREE.Mesh(numGeo,new THREE.MeshBasicMaterial({transparent:true,depthWrite:false}));
  s.renderOrder=6;   // 常にバーより後=数字が沈まない
  s.visible=false; scene.add(s); numPool.push(s); }
// 拍番号の帯: クリックでその拍へジャンプ（透明な当たり判定）
const numStripGeo=new THREE.PlaneGeometry(0.6,40*ZPB); numStripGeo.rotateX(-Math.PI/2);
const numStrip=new THREE.Mesh(numStripGeo,
  new THREE.MeshBasicMaterial({color:0x2a2a32,transparent:true,opacity:0.8,depthWrite:false}));   // 灰色バー=クリックで飛べる範囲の明示（当たり判定と同一面）
numStrip.renderOrder=5;   // 半透明の距離ソートに任せず「バー→数字」の順を固定（角度で数字が沈む問題の防止）
numStrip.position.set(-NUMX,0.018,0); scene.add(numStrip);
numStrip.raycast=()=>{};   // クリックでの拍ジャンプ/ドラッグスクラブは廃止（表示のみ）。奥の帯が手前のノーツ/ギズモへの
                            // クリックを奪ってしまう不具合の原因だった（ヘルバ様報告 2026-09-20）。見た目はそのまま残す。
// スペクトログラム表示帯: 拍番号帯(-NUMX)とは反対側＝ノーツ床の外側に、ノーツ配置空間(2*NOTE_EDGE)の
// 約70%の幅で表示する（拍番号帯は奥で見づらい・帯自体も細すぎるとのヘルバ様指摘 2026-09-21）。
// 帯とレーン床の隙間は拍番号帯と同じNUM_GAPを踏襲して見た目を揃える。
let specForBuf=null, specMag=null, specBins=56, specHop=0, specCols=0, specTiles=null;   // 解析結果本体はbuildSpectroData（波形データ節）で埋める。specTiles=[段][タイル]（2D の帯の絵）
const SPEC_W=0.7*(2*NOTE_EDGE);
const SPEC_X=NOTE_DX-NOTE_EDGE-NUM_GAP-SPEC_W/2;
const specGeo=new THREE.PlaneGeometry(SPEC_W,40*ZPB); specGeo.rotateX(-Math.PI/2);
const specBand=new THREE.Mesh(specGeo,new THREE.MeshBasicMaterial({color:0x2a2a32,transparent:true,opacity:0.9,depthWrite:false}));
specBand.renderOrder=5; specBand.position.set(SPEC_X,0.018,0); scene.add(specBand);
specBand.raycast=()=>{};   // 表示専用（拍ジャンプ等の当たり判定は持たせない。numStripと同じ流儀）
// ウィンドウ切り出し用の小さなcanvas。specMag(生の解析結果)から直接、周波数=横軸(u)・時間=縦軸(v)で書き込む
// （specTilesは2D側の横長表示用に周波数=縦・時間=横で持っているため、そのままdrawImageすると軸が入れ替わってしまう＝
//   曲頭の解析時点で気付けなかった不具合。ここではspecMagから直接、正しい軸でピクセルを書く）
const _specWinCanvas=document.createElement('canvas'); _specWinCanvas.width=specBins; _specWinCanvas.height=2400;   // 2D側に見劣りしないよう表示解像度を確保（解析自体の細かさはspecHopのまま変えない＝表示だけを上げる）
const _specWinCtx=_specWinCanvas.getContext('2d');
const _specWinTex=new THREE.CanvasTexture(_specWinCanvas); _specWinTex.anisotropy=MAXANISO;
_specWinTex.generateMipmaps=false; _specWinTex.minFilter=THREE.LinearFilter;   // ミップマップ(縮小時に複数解像度を混ぜる)が帯を斜めに見た時の色をぼかして薄く見せていた原因。
                                                                                // 生成をやめて等倍サンプリングにする＝2Dタイムラインと同じ鮮やかさで見えるように（ヘルバ様指摘 2026-09-21）
let _specWinKey=null, _specWinMag=null, _specWinCols=null;   // _specWinCols=行ごとの元の刻みのコマ（-1=音の無い所。開発用窓口 _dbgApp.spec() のテスト用）
/** 拍→元の音源の秒の対応が変わったかの印（BPM・テンポパート・Musicの配置・無音追加）。3D の帯は止まっている間にこれが変わった時も描き直す */
function specMapSig(){ return BPM+'|'+tempoParts.map(p=>p.beat+':'+p.bpm).join()+'|'+musicPieces().map(p=>p.join(':')).join(); }
// centerB=テクスチャの中心にする拍（再生ヘッド）/ viewB=3Dワールドの座標基準（拍番号・ノーツのzと同じ）。
// テクスチャは「量子化した中心拍(cB)±20拍」を焼き、帯自体は (cB-viewB)*ZPB に置く＝画像は拍と同じワールド座標に固定され、
// 再生中は拍番号・ノーツと一緒に流れる（旧: 帯を再生ヘッドのzへ動かしていたため画像が赤ラインと共に動き、実際の音の位置とズレた）。
function updateSpecBand(centerB,viewB){
  if(!specMag){
    if(specBand.material.map){ specBand.material.map=null; specBand.material.color.setHex(0x2a2a32); specBand.material.opacity=0.9; specBand.material.needsUpdate=true; }
    specBand.position.z=(centerB-viewB)*ZPB;
    return;
  }
  const qb=Math.round(centerB*4);   // 1/4拍単位で変化した時だけ書き直す（毎フレームのputImageData/テクスチャアップロードを間引く）
  const cB=qb/4, key=qb+'|'+specMapSig();   // 止まっている間に Musicを動かす・切る・無音追加・BPM を変えた時も描き直す
  specBand.position.z=(cB-viewB)*ZPB;
  if(key!==_specWinKey||specMag!==_specWinMag){
    _specWinKey=key; _specWinMag=specMag;
    const winW=_specWinCanvas.width, winH=_specWinCanvas.height;
    const imgd=_specWinCtx.createImageData(winW,winH), cols=_specWinCols=new Int32Array(winH);
    for(let j=0;j<winH;j++){   // j=拍位置を等間隔に割ったサンプル（0=cB-20側…winH-1=cB+20側）。v軸(canvas縦)→world Z(帯の長さ方向)
      const beat=(cB-20)+40*(j+0.5)/winH;   // 画素の中心が指す拍（端の画素を端の拍そのものにすると全体が半画素ずれる）
      // その拍に鳴る元の音源の秒＝再生と同じ（Musicの配置・分割・トリム・無音追加・テンポパートを考慮。拍→秒は区分的なので1行ごとに変換する）。
      // 音の無い所（クリップの無い所・無音追加・音源の外）は null
      const p=audioPosAtBeat(beat,true);
      const col=cols[j]=p==null?-1:Math.max(0,Math.min(specCols-1,Math.round(p/specHop)));
      for(let f=0;f<winW;f++){   // f=周波数ビン。u軸(canvas横)→world X(帯の幅方向)
        const v=col>=0?specMag[col*specBins+f]:0;   // 音の無い所は真っ黒（無音）にする
        const [r,g,b]=specColor(v);
        const fx=winW-1-f;   // 左右反転（ノーツ側の端と外側の端を入れ替え。ヘルバ様指定 2026-09-21）
        const idx=(j*winW+fx)*4; imgd.data[idx]=r; imgd.data[idx+1]=g; imgd.data[idx+2]=b; imgd.data[idx+3]=255;
      }
    }
    _specWinCtx.putImageData(imgd,0,0);
    _specWinTex.needsUpdate=true;
  }
  if(specBand.material.map!==_specWinTex){ specBand.material.map=_specWinTex; specBand.material.color.setHex(0xffffff); specBand.material.opacity=1; specBand.material.needsUpdate=true; }
}
// 3Dビューのマーカー（縦ライン+半透明帯+名前ラベル）
const markerPool=[];
// マーカーバナーのX。旧=+2.05（レーン群が帯の右側にあった頃の空き地）。
// レーン群を帯の外側へ集約したので、帯を挟んだ反対側＝今は何も無い側へ寄せる（2026-07-18）。
// 段数(laneCount)が増えると外へ広がるので、基準を段数から逆算して「一番内側の段が帯に触れない」位置に固定する。
// 固定値にすると段数が増えたとき帯と拍番号の上へ乗り上げる（監査で検出）。
const MK_EDGE=0.17;   // ラベル半幅0.132＋余白。これ以上は帯(内端 -1.49)へ食い込む
function mkBaseX(){ return -(NUMX-NUM_HALF)+MK_EDGE+((laneCount()-1)/2)*0.20; }
// マーカー名はバーの上面に直接印字（チップは出さない）
const markNameGeo=new THREE.PlaneGeometry(2.4,0.44);
markNameGeo.rotateX(-Math.PI/2); markNameGeo.rotateY(Math.PI/2);
const markNameTexCache={};
function markNameTex(label){ if(markNameTexCache[label]) return markNameTexCache[label];
  const c=document.createElement('canvas'); c.width=512; c.height=96; const g=c.getContext('2d');
  g.font='bold 52px '+FONT; g.textAlign='center'; g.textBaseline='middle';
  g.fillStyle='#141414'; g.fillText(label,256,50,480);   // 中立ダーク（バナー色がパレット任意色になったため）
  const t=new THREE.CanvasTexture(c); t.anisotropy=MAXANISO; markNameTexCache[label]=t; return t; }   // ラベルレーンのX位置（拍番号の反対側=譜面の上側、床に平置き）
for(let i=0;i<32;i++){
  const g=new THREE.Group();
  const mat=new THREE.MeshBasicMaterial({color:0xffffff});
  // NLEのレイヤークリップと同期する薄板バー（4サブレーン・ペラペラ。端のキャップ/仕切り板は廃止）
  const bar=new THREE.Mesh(new THREE.BoxGeometry(0.17,0.012,1),mat);
  bar.position.y=0.02; g.add(bar);
  const label=new THREE.Mesh(markNameGeo,new THREE.MeshBasicMaterial({transparent:true,depthWrite:false}));
  label.position.set(0,0.035,0); label.scale.set(0.6,1,0.6); g.add(label);   // バー上面に名前（バー方向に沿って印字）
  g.userData={bar,label,mat};
  g.visible=false; scene.add(g); markerPool.push(g);
}
// ---- タイムラインマーカーの3D表現（NLEマーカー帯と同期・白固定）: 床ライン+拍番号帯の白◆+名前 ----
const tmPool=[];
const tmNameTexCache={};
function tmNameTex(label){ if(tmNameTexCache[label]) return tmNameTexCache[label];
  const c=document.createElement('canvas'); c.width=512; c.height=96; const g=c.getContext('2d');
  g.font='bold 46px '+FONT; g.textAlign='left'; g.textBaseline='middle';
  const txt='◆ '+label, tw=Math.min(504,g.measureText(txt).width+30);
  g.fillStyle='rgba(14,14,14,.68)'; g.beginPath(); g.roundRect(2,6,tw,84,16); g.fill();   // 半透明の板（視認性）
  g.fillStyle='#e8e8e8'; g.fillText(txt,17,51,474);                                        // ◆は名前の左
  const t=new THREE.CanvasTexture(c); t.anisotropy=MAXANISO; tmNameTexCache[label]=t; return t; }
{ const tmLineGeo=new THREE.BoxGeometry(10.8,0.004,0.016);   // 再生ヘッドの床ラインと同じ長さ（ライトレーン端まで）
  for(let i=0;i<16;i++){
    const g=new THREE.Group();
    const ln=new THREE.Mesh(tmLineGeo,new THREE.MeshBasicMaterial({color:0xffffff,transparent:true,opacity:0.4}));
    ln.position.set(-3.5,0.048,0); g.add(ln);
    const lb=new THREE.Mesh(markNameGeo,new THREE.MeshBasicMaterial({transparent:true,depthWrite:false}));
    lb.rotation.y=Math.PI; lb.scale.set(0.55,1,0.55); lb.position.set(-(NUMX+NUM_HALF+NUM_GAP/2),0.02,0.75); lb.renderOrder=6;   // 帯とレーン群の隙間に「◆ 名前」バナー（ノーツ/ライトどちらのモードでも同じ位置）
    g.add(lb);
    g.userData={lb,ln}; g.visible=false; scene.add(g); tmPool.push(g);   // ln=床ライン。applyLaneVisがレーン端に合わせて伸縮する
  } }
// ---- ライティングレーン（トラック左側・ChroMapper式のイベント表示） ----
const LIGHT_LANES=[   // 並び順=ヘルバ様指定 2026-07-13（t=Beat Saber実イベント種別ID。並びは表示のみ・データ/PREVIEW/書き出しはet=tで動作）
  {t:9, n:'RING ZOOM'},
  {t:8, n:'RING ROT'},
  {t:4, n:'CENTER'},
  {t:13,n:'R SPEED'},
  {t:3, n:'R LASER'},
  {t:12,n:'L SPEED'},
  {t:2, n:'L LASER'},
  {t:1, n:'RINGS'},
  {t:0, n:'BACK'},
  {t:5, n:'BOOST'},
];
const laneIdxByType={}; LIGHT_LANES.forEach((l,i)=>laneIdxByType[l.t]=i);
// 罫線色はノーツトラックと同じ。拍番号エリアの外側に配置
// LLANE=ライトのレーン幅。ノーツ列幅(LANE)の半分＝広すぎたため（ヘルバ様指定 2026-07-17）。
// 幅に関わる寸法（罫線/床/赤パネル/チップ/ホバー判定）は全てここから導出する＝1箇所で調整できる
const LLANE=LANE/2;
const LCHIP_K=LLANE/LANE;   // 旧レーン幅(LANE)前提で書かれた寸法 → 現レーン幅(LLANE)への倍率。チップ形状と重複枠が共有＝幅を変えても比率が崩れない
// ライト床の手前端は「拍番号帯の外側＋ノーツ側と同じ隙間」に置く＝拍番号を挟んで左右対称（ヘルバ様指定 2026-07-17）。
// 手前端 = LANE_X0 + LLANE/2 + 0.02（0.02 = laneAreaW の余白0.04の半分）なので、そこから LANE_X0 を逆算する。
// LLANE直書きの座標にすると幅を変えるたびに隙間が崩れるため、必ずここから導出すること。
// NUMX / NUM_HALF / NOTE_EDGE / NUM_GAP / LANE_NEAR は floor 生成の直前へ集約済み（NOTE_DX がそれらから導出されるため）
const LANE_DX=-LLANE, LANE_X0=LANE_NEAR-LLANE/2-0.02;
let lightEvents=[];
const lightGroup=new THREE.Group(); scene.add(lightGroup);
const laneTexCache={};
function laneTex(name){ if(laneTexCache[name]) return laneTexCache[name];
  const c=document.createElement('canvas'); c.width=512; c.height=64; const g=c.getContext('2d');
  g.font='bold 38px '+FONT; g.textBaseline='middle'; g.textAlign='center';
  g.fillStyle='#9a9a9a'; g.fillText(name,256,33);
  const t=new THREE.CanvasTexture(c); t.anisotropy=MAXANISO; laneTexCache[name]=t; return t; }
const laneAreaW=Math.abs(LANE_DX)*LIGHT_LANES.length+0.04;
const laneAreaCX=LANE_X0+(LIGHT_LANES.length-1)/2*LANE_DX;
// フロア（ノーツ側と同じ見た目）
const laneFloor=new THREE.Mesh(new THREE.PlaneGeometry(laneAreaW,160),
  new THREE.MeshStandardMaterial({color:0x141414,roughness:.9,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:2}));
laneFloor.renderOrder=-1;   // 床 → レーンの線 → 分割の線 → 拍の線 → ほかの物 の順に描く（ノーツ側の床と同じ。線は奥行きを書かない）
laneFloor.rotation.x=-Math.PI/2; laneFloor.position.set(laneAreaCX,0,20); lightGroup.add(laneFloor);
// レーン罫線（境界線11本・トラックのレーン線と同色）
const laneEdgeLines=[];
for(let i=0;i<=LIGHT_LANES.length;i++){
  const x=LANE_X0+(i-0.5)*LANE_DX;
  const l=new THREE.Mesh(new THREE.BoxGeometry(0.02,0.003,160),new THREE.MeshBasicMaterial({color:0x232323,depthWrite:false}));
  l.position.set(x,0.01,20); l.renderOrder=-0.9; lightGroup.add(l); laneEdgeLines.push(l);
}
// ---- ライティングレーン側の赤パネル（再生ヘッド位置・縦一段分＝ノーツ側の赤枠に相当。ヘルバ様指定） ----
// playFrame の子＝毎フレーム z=(curV-viewB)*ZPB に追従（ノーツ側の赤枠/床線と同じ挙動）。床から1段(LAYER)だけ立てる
let _lRedFrame=null, _lRedFill=null, _lRedDiv=null;   // 赤パネル（枠/塗り/縦仕切り）＝レーン本数の増減で作り直す
{ const lw=laneAreaW, lh=LAYER, lx=laneAreaCX;
  _lRedFrame=new THREE.LineSegments(
    new THREE.EdgesGeometry(headFrameGeo(lw+0.1,lh)),
    new THREE.LineBasicMaterial({color:0xff3344}));
  _lRedFrame.position.set(lx,lh/2,0); pfLight.add(_lRedFrame);
  _lRedFill=new THREE.Mesh(headFrameGeo(lw+0.1,lh),
    new THREE.MeshBasicMaterial({color:0xff3344,transparent:true,opacity:0.10,side:THREE.DoubleSide,depthWrite:false}));
  _lRedFill.position.set(lx,lh/2,0); pfLight.add(_lRedFill);
  // 各レーン境界の縦仕切り（ライト10レーン＝内部9本。ノーツ側の12マス分割と同じ流儀）
  const gp=[]; for(let i=1;i<LIGHT_LANES.length;i++){ const gx=LANE_X0+(i-0.5)*LANE_DX; gp.push(gx,FLOOR_LINE_Y,0, gx,lh,0); }
  const gg=new THREE.BufferGeometry(); gg.setAttribute('position',new THREE.Float32BufferAttribute(gp,3));
  _lRedDiv=new THREE.LineSegments(gg,new THREE.LineBasicMaterial({color:0xff3344,transparent:true,opacity:0.30}));
  pfLight.add(_lRedDiv); }
const laneNameSprites=[];
LIGHT_LANES.forEach((l,i)=>{
  const x=LANE_X0+i*LANE_DX;
  const sp=new THREE.Sprite(new THREE.SpriteMaterial({map:laneTex(l.n),transparent:true,depthWrite:false}));   // 深度を書かない=背後のチップに穴を開けない
  sp.scale.set(1.15,0.16,1); sp.position.set(x,0.07,-0.7); lightGroup.add(sp); laneNameSprites.push(sp);
});
// レーン用の拍ライン（ノーツ側の拍線と同期して流れる）
const laneBeatPool=[]; for(let i=0;i<96;i++){ const b=new THREE.Mesh(
  floorLineGeo(laneAreaW,1),   // 奥行きは scale.z（BEAT_LINE_W）
  new THREE.MeshBasicMaterial({color:0x2a2a2a,depthWrite:false}));
  b.position.x=laneAreaCX; b.renderOrder=-0.7; b.visible=false; lightGroup.add(b); laneBeatPool.push(b); }
// スナップ分割の細線（ノーツ側subPoolと同期して表示）
const laneSubPool=[]; for(let i=0;i<560;i++){ const m=new THREE.Mesh(
  new THREE.BoxGeometry(laneAreaW,0.003,0.012),
  new THREE.MeshBasicMaterial({color:0x1f1f1f,depthWrite:false}));
  m.position.x=laneAreaCX; m.renderOrder=-0.8; m.visible=false; lightGroup.add(m); laneSubPool.push(m); }
// ---- Chromaモード中はBOOSTレーンを隠す（各ライトが自由色を持つのでブースト配色が効かない・ヘルバ様指定 2026-07-17） ----
// BOOSTは LIGHT_LANES の末尾なので「表示本数を1本減らす」だけで済む（途中のレーンを隠す想定は無い）
const BOOST_T=5, BOOST_LANE_IDX=laneIdxByType[BOOST_T];
function visLaneN(){ return (chromaMode&&BOOST_LANE_IDX===LIGHT_LANES.length-1)?LIGHT_LANES.length-1:LIGHT_LANES.length; }
function laneHiddenT(t){ return chromaMode&&t===BOOST_T; }        // そのライト種別が今隠れているか
function lightHiddenEv(ev){ return laneHiddenT(ev&&ev.et); }      // 隠れているライトは選択/範囲選択/ギズモの対象外
// 床の3本ライン（赤=再生ヘッド / 黄=マウス拍 / 白=マーカー）は素の長さ10.8・中心x=-3.5 で作ってある。
// レーン幅やBOOSTの表示切替で端が動くため、毎回ここで伸縮させる（固定値のままだとレーン外へはみ出して余る＝ヘルバ様報告 2026-07-17）
const LINE_GEO_LEN=10.8;                    // 3本の素のジオメトリ長
// ノーツとライトを同じ場所へ重ねた（NOTE_DX）ため、3本ラインの両端も「今表示している側」で決める。
// 手前端=拍番号帯の外側（マーカーバナーの少し先）／外端=表示中のレーン群の外端。
const LINE_X_NEAR=-(NUMX-NUM_HALF)+0.12;    // 帯のノーツ側の端をわずかに越えた位置（帯の下に線が消えない）
function laneFarX(){ const n=visLaneN(); return LANE_X0-LLANE*(2*n-1)/2-0.02; }   // 表示中のライトレーンの外端（0.02=laneAreaWの余白の半分）
function laneAreaFarX(){ return lightMode?laneFarX():(NOTE_DX-NOTE_EDGE); }        // 今表示しているレーン群の外端
function applyLaneVis(){   // 表示レーン数に合わせて床/罫線/赤パネル/拍線/ラベル/3本ラインを作り直さずに寄せる
  const n=visLaneN();
  const w=Math.abs(LANE_DX)*n+0.04, cx=LANE_X0+(n-1)/2*LANE_DX;
  { const x0=laneAreaFarX(), len=LINE_X_NEAR-x0, mid=(x0+LINE_X_NEAR)/2;   // 表示中レーンの外端 → 拍番号帯の手前 まで
    const fit=o=>{ if(!o) return; o.scale.x=len/LINE_GEO_LEN; o.position.x=mid; };
    fit(playFloorLine); fit(mouseLine);
    for(const g of tmPool) fit(g.userData&&g.userData.ln); }
  laneFloor.scale.x=w/laneAreaW; laneFloor.position.x=cx;
  laneEdgeLines.forEach((l,i)=>{ l.visible=(i<=n); });            // 境界線は n+1 本だけ
  if(_lRedFrame){ _lRedFrame.scale.x=(w+0.1)/(laneAreaW+0.1); _lRedFrame.position.x=cx; }
  if(_lRedFill){ _lRedFill.scale.x=(w+0.1)/(laneAreaW+0.1); _lRedFill.position.x=cx; }
  if(_lRedDiv) _lRedDiv.geometry.setDrawRange(0,Math.max(0,(n-1)*2));   // 内部仕切りは n-1 本（頂点2個/本・昇順に並んでいる）
  laneNameSprites.forEach((sp,i)=>{ sp.visible=(i<n); });
  for(const b of laneBeatPool){ b.scale.x=w/laneAreaW; b.position.x=cx; }
  for(const m of laneSubPool){ m.scale.x=w/laneAreaW; m.position.x=cx; }
}
// ---- イベントチップ: ペラペラ板 + Canvasテクスチャ（動作別の見た目 + 強さ数字） ----
function chipKindOf(t,i){ const k=laneKind(t);
  if(k==='trigger') return 'trigger';
  if(k==='speed') return i>0?'speed':'off';
  if(k==='boost') return i?'on':'off';
  if(i===0) return 'off';
  return ['','on','flash','fade','trans'][(i-1)%4+1];
}
function chipColorOf(t,i,chroma,boost){ const k=laneKind(t);
  const CTRL=0xb4b4be, OFF=0x484850;                 // コントロール系(BOOST/SPEED/ZOOM/ROT)=明るめ灰（橙/黄はライト色と紛らわしい）／消灯=暗め灰
  if(k==='trigger') return CTRL;
  if(k==='speed') return i>0?CTRL:OFF;
  if(k==='boost') return i?CTRL:OFF;
  if(i>0&&chroma) return rgb01ToHexInt(chroma);        // クロマ色（カスタムRGB）は通常の赤/青/白より優先（クロマはブースト影響を受けない）
  if(i>=9) return 0xe8f0ff;                            // 白は固定（ブーストでも変わらない）
  if(i>=5) return boost?LRED_B:LRED;                   // その拍がブースト中なら①②をブースト色へ差替（各ライトは自分の位置で判定・ヘルバ様指定 2026-07-13）
  if(i>=1) return boost?LBLUE_B:LBLUE;
  return OFF;                                         // OFF=暗め灰
}
function chipNumOf(t,ev){ const k=laneKind(t);
  if(k==='speed'&&ev.i>0) return ev.i;
  if(k==='color'&&ev.i>0) return Math.round((ev.f??1)*100);
  return null;
}
// 上から見た形（フットプリント）で判別: ON=一枚板 / FLASH=縞 / FADE=三角 / TRANS=ペナント / OFF=低い薄板
// 形はレーン幅方向(x)に描き、奥行き0.10を維持 = 1/16スナップでも重ならない
function chipFootGeo(shapes,h){
  const g=new THREE.ExtrudeGeometry(shapes,{depth:h,bevelEnabled:false});
  g.rotateX(-Math.PI/2); g.rotateY(-Math.PI/2);   // (時間,レーン幅)の形を床に寝かせる
  return g;
}
function chipRect(u0,v0,u1,v1){ const sh=new THREE.Shape();
  sh.moveTo(u0,v0); sh.lineTo(u1,v0); sh.lineTo(u1,v1); sh.lineTo(u0,v1); sh.closePath(); return sh; }
const _flashBars=[];
for(let i=0;i<4;i++){ const v0=-0.25+i*0.138; _flashBars.push(chipRect(-0.05,v0,0.05,v0+0.086)); }
// FADE=直角三角形（片辺が直線・斜辺で先細り） / TRANS=中央で尖る砂時計（▶◀）
const _fadeTri=(()=>{ const sh=new THREE.Shape();
  sh.moveTo(-0.05,-0.25); sh.lineTo(0.05,-0.25); sh.lineTo(-0.05,0.25); sh.closePath(); return sh; })();
const _transBow=(()=>{ const sh=new THREE.Shape();   // 中央が繋がった砂時計（首幅0.02）
  sh.moveTo(-0.05,-0.25); sh.lineTo(0.05,-0.25); sh.lineTo(0.024,0);
  sh.lineTo(0.05,0.25); sh.lineTo(-0.05,0.25); sh.lineTo(-0.024,0);
  sh.closePath(); return sh; })();
const CHIP_GEOS={
  on:   new THREE.BoxGeometry(0.5,0.08,0.10).translate(0,0.04,0),
  off:  new THREE.BoxGeometry(0.5,0.035,0.10).translate(0,0.0175,0),
  flash:chipFootGeo(_flashBars,0.08),
  fade: chipFootGeo([_fadeTri],0.08),
  trans:chipFootGeo([_transBow],0.08),
};
// 形状は「レーン幅0.5」を前提に定義してあるので、実レーン幅(LLANE)に合わせて幅方向(x)だけ縮める。
// レーン内の占有率は従来どおり＝レーン幅を変えてもチップが隣へはみ出さない（aliasを貼る前に1回だけ適用）
for(const n of ['on','off','flash','fade','trans']) CHIP_GEOS[n].scale(LCHIP_K,1,1);
CHIP_GEOS.trigger=CHIP_GEOS.on; CHIP_GEOS.speed=CHIP_GEOS.on;
const CHIP_EDGES={};
function chipEdges(kind){ return CHIP_EDGES[kind]||(CHIP_EDGES[kind]=new THREE.EdgesGeometry(CHIP_GEOS[kind]||CHIP_GEOS.on)); }
// 強さ数字（ビルボード = どの角度からでも読める）
const numSprTexCache={};
function numSprTex(n){
  if(numSprTexCache[n]) return numSprTexCache[n];
  const c=document.createElement('canvas'); c.width=256; c.height=128;   // POTサイズ=ミップマップ有効
  const g=c.getContext('2d');
  g.font='bold 72px '+FONT; g.textAlign='center'; g.textBaseline='middle';
  g.fillStyle='#ffffff';
  g.fillText(String(n),128,66);
  const tx=new THREE.CanvasTexture(c); tx.anisotropy=MAXANISO;
  numSprTexCache[n]=tx; return tx;
}
const chipPool=[];
const CHIP_MAX=1200;   // 3Dのライトのチップを一度に出せる数（重複の黄色枠のライトの分もこれまで）
function ensureChips(n){ while(chipPool.length<n&&chipPool.length<CHIP_MAX){
  const mat=new THREE.MeshStandardMaterial({flatShading:true,metalness:0.1,roughness:0.65,transparent:true});
  const body=new THREE.Mesh(CHIP_GEOS.on,mat);
  const num=new THREE.Sprite(new THREE.SpriteMaterial({transparent:true,depthWrite:false}));
  // 数字はチップの真上に載せる（下端=チップ上面0.08）。高く浮かせると浅い角度で隣レーンの上に見えてどのライトの数字か分からない（ヘルバ様報告 2026-07-17。旧 y=0.34）
  num.scale.set(0.25,0.126,1); num.position.y=0.08+0.126/2;   // 0.36×0.18の0.7倍（大きすぎた・ヘルバ様指定 2026-07-18）。下端=チップ上面0.08に載せる計算は維持
  num.renderOrder=6;   // 拍番号帯(numStrip=5)より後に描く＝灰色バーに数字が沈まない（拍番号numPoolと同じ流儀）
  // 数字のレイキャストは有効なまま＝「クリックの盾」に使う。掴めるのは箱(body)だけで、
  // 数字の上では選択も配置も削除も起こさない（overLightNumRay で完全に不活性化・ヘルバ様指定 2026-07-17）
  const edge=new THREE.LineSegments(chipEdges('on'),
    new THREE.LineBasicMaterial({color:0x56ffc1}));
  edge.visible=false; edge.raycast=()=>{};   // 選択枠も表示専用
  const grp=new THREE.Group(); grp.add(body,num,edge);
  grp.userData={body,num,mat,edge};
  grp.visible=false; lightGroup.add(grp); grp.traverse(c=>c.layers.set(1));
  chipPool.push(grp); } }

// 編集ヘルパ類は正面プレビューに映さない（レイヤー1）
// ---- ライティング編集 ----
let lightMode=false, lightHover=null, lastLightFTime=0;   // lightHover={lane,beat}
let _lastHeadBeat=0;   // 直近フレームの再生ヘッド拍（tickで更新）＝配置色ボックスのブースト判定用（ヘルバ様指定 2026-07-14）
// 選択ツール(lightSelectMode)は廃止（ヘルバ様指定）。常に動作ツール武装＝空きクリック=配置／配置済みライトのクリック=選択／Shift=範囲選択
let _notePlaceSaved=false;   // ライトモード中に退避するノーツ側placeMode（ライト⇄ノーツ切替で配置ツールが選択に戻らないよう復元・ヘルバ様指定 2026-07-13）
let lightMove=null;                                        // G移動 {b0,l0,orig:[{ev,beat,lane}]}
let pvShowNotes=true, pvShowLights=true, pvShowStruct=true, pvShowAmbient=false;   // プレビューの表示トグル（環境ライトは既定OFF）
let lightSelection=new Set();                             // ライトイベントの選択（Shift+ドラッグ）
let lightMul=1;   // 置くライトの値に掛ける数（ChroMapper モードで Z＝0・X＝半分を押している間だけ 1 でない）
const lightBrush={behav:1, base:4, f:1, speed:12, chroma:null, _lastChromaHex:null};   // base: 0=青 4=赤 8=白／speed=レーザー回転速度の既定(L/R SPEED共通・ヘルバ様指定 2026-07-14:12)／chroma: '#rrggbb'=クロマ色を重ねる・null=既定（左ノーツ色）
function brushChromaHex(){ return lightBrush.chroma||lightBrush._lastChromaHex||cRED; }   // ライトのクロマ既定=左ノーツ色(cRED)。未ピック時はオレンジではなく左ノーツ色（ヘルバ様指定 2026-07-13）
let _lightPalIdx=-1;   // ライト中Fで保存パレットのクロマ色を巡回する現在位置（ヘルバ様指定 2026-07-13）
let chromaMode=localStorage.getItem('bsnm_chroma')!=='0';   // Chromaモード（既定ON）。ON=各ライト自由色(Mod必要) / OFF=バニラ配色（環境設定で切替・ヘルバ様指定 2026-07-13）
// クロマ色は raw.customData.color（実機Chroma仕様・0-1 float RGB配列）に持たせる＝既存のraw往復(save/.dat import・export)に無改造で乗る
function getLightChroma(ev){ const c=ev&&ev.raw&&ev.raw.customData&&ev.raw.customData.color; return c?c.slice(0,3):null; }
function evChroma(ev){ return chromaMode?getLightChroma(ev):null; }   // 表示用: バニラモード(OFF)では保存クロマを無視してベース色（赤/青/白）で見せる
function setLightChroma(ev,rgbOrNull){
  if(rgbOrNull){ if(!ev.raw) ev.raw={};
    ev.raw.customData={...(ev.raw.customData||{}), color:[...rgbOrNull.map(v=>Math.round(v*1000)/1000),1]}; }
  else if(ev.raw&&ev.raw.customData){ const {color,...rest}=ev.raw.customData;
    if(Object.keys(rest).length) ev.raw.customData=rest; else delete ev.raw.customData;
    if(ev.raw&&!Object.keys(ev.raw).length) ev.raw=null; }
}
function laneKind(t){ return (t===5)?'boost':(t===8||t===9)?'trigger':(t===12||t===13)?'speed':'color'; }
function lightValue(kind){
  if(kind==='color') return lightBrush.behav===0?0:lightBrush.base+lightBrush.behav;
  if(kind==='boost') return lightBrush.behav===0?0:1;
  if(kind==='speed') return lightBrush.speed;
  return 0;
}
const L_BEHAV_N=['オフ','ライト','フラッシュ','フェード','トランジション'];   // 旧 OFF/ON（ヘルバ様指定 2026-07-18）
const L_BEHAV_K=['pie.lOff','pie.lOn','pie.lFlash','pie.lFade','pie.lTrans'];
function lBehavN(i){ return t(L_BEHAV_K[i],L_BEHAV_N[i]); }   // 表示用（言語に合わせる）
function lightDesc(kind,i,f,chroma){
  if(kind==='speed') return tf('ld.speed','速度 {i}',{i});
  if(kind==='trigger') return t('ld.trigger','トリガー');
  if(kind==='boost') return i?t('ld.boostOn','ブーストON'):t('ld.boostOff','ブーストOFF');
  if(i===0) return lBehavN(0);   // 'オフ'（ボタン/パイの表記と揃える）
  const c=i<=4?t('ld.blue','青'):i<=8?t('ld.red','赤'):t('word.white','白');
  const chr=chroma?` ★${rgb01ToHex(chroma)}`:'';
  return `${c} ${lBehavN((i-1)%4+1)} f=${(f??1).toFixed(2)}${chr}`;
}
const _lgMat=new THREE.MeshStandardMaterial({flatShading:true,metalness:0.1,roughness:0.65,transparent:true,opacity:0.45});   // 配置前ゴースト=フィル＋ワイヤーフレーム（薄すぎ修正 2026-07-14: 0.2→0.45）
const _lgBody=new THREE.Mesh(CHIP_GEOS.on,_lgMat);
const _lgWire=new THREE.LineSegments(chipEdges('on'),new THREE.LineBasicMaterial({color:0x9fe8ff,transparent:true,opacity:0.95}));   // 未配置とわかるワイヤーフレーム
const _lgNum=new THREE.Sprite(new THREE.SpriteMaterial({transparent:true,opacity:0.75,depthWrite:false}));
_lgNum.scale.set(0.25,0.126,1); _lgNum.position.y=0.08+0.126/2; _lgNum.renderOrder=6;   // 配置済みチップの数字と同じ寸法/高さ/描画順＝配置の前後で数字が飛ばない
const lightGhost=new THREE.Group(); lightGhost.add(_lgBody,_lgWire,_lgNum);
lightGhost.visible=false; lightGroup.add(lightGhost);
function setLightMode(on){
  if(lightMode===on) return;
  lightMode=on;
  if(on){ _notePlaceSaved=placeMode; setPlaceMode(false); gizmoMode=null; selection.clear(); }   // ノーツ側の配置ツール状態を退避（ライト中はノーツ配置を消す）
  else { lightHover=null; lightGhost.visible=false; if(_notePlaceSaved) setPlaceMode(true,true); }     // ノーツ復帰時に配置ツールを復元＝切替のたびに選択へ落ちない（ヘルバ様指定 2026-07-13）。keepCam=視点を触らない
  lightSelection.clear(); lightMove=null;
  const row=document.getElementById('lightRow');
  if(row) row.style.outline=on?'2px solid var(--accent)':'none';
  updateMainModeLabel(); applyModeDim(); applyModeVis();   // 非編集側を丸ごと非表示（2026-07-18）
  stat(!on?'ライト編集 OFF':opMode==='cm'?t('msg.cmLightOn','ライト編集 ON（左クリック=配置 / Shift+中クリック=消す / 中クリック=色の反転 / その上で Alt+ホイール=強さ）')
    :'ライト編集 ON（選択ツール=左で選択 / 動作ツール=左で配置・右で削除 / Alt+ホイール=強さ±10 / 1・2・3=色）');
}
function refreshLightHover(){
  lightHover=null;
  if(!lightMode){ lightGhost.visible=false; return; }
  if(overLightNumRay()&&!lightUnder(null)){ lightGhost.visible=false; return; }   // 数字だけの上=不活性（ゴーストも出さない＝置けないことが見て分かる）。箱が有れば盾にしない
  if(raycaster.ray.intersectPlane(floorPlane,_fv)){
    const li=Math.round((LANE_X0-_fv.x)/LLANE);   // レーン幅はLLANE（LANE直書きだと罫線とクリック判定がズレる）
    if(li>=0&&li<visLaneN()&&Math.abs(_fv.x-(LANE_X0-li*LLANE))<=LLANE/2){   // 隠れているレーン(Chroma中のBOOST)には置けない
      const atHead=(camMode==='place');   // 配置モード＝赤パネル(再生ヘッド)の拍に固定・レーンのみマウス追従（ヘルバ様指定 2026-07-13）
      const rawB=atHead?lockBeat:Math.max(0,viewBeat()+_fv.z/ZPB);
      lightHover={lane:li,beat:Math.max(0,snapV(rawB)),raw:rawB};   // beat=配置用（スナップ済）/ raw=選択・削除のヒット判定用（スナップ非依存）
    }
  }
  lightGhost.visible=!!lightHover&&!lightMove&&!hoverLightEvent()&&!delTool&&!(opMode==='cm'&&(_shiftHeld||_acHeld||cmInput.flying()));   // 既存イベントの上では消す（選択と数字を邪魔しない）
  if(lightGhost.visible){
    const t=LIGHT_LANES[lightHover.lane].t, kind=laneKind(t), iv=lightValue(kind);
    const num=kind==='speed'?(iv>0?iv:null):(kind==='color'&&iv>0?Math.round(lightBrush.f*lightMul*100):null);
    const gCol=chipColorOf(t,iv,(chromaMode&&kind==='color'&&iv>0)?hexToRgb01(brushChromaHex()):null,boostStateAt(lightHover.beat));   // ゴーストは配置位置のブースト状態で色を出す（バニラモードOFF時はベース色）
    _lgBody.geometry=CHIP_GEOS[chipKindOf(t,iv)]||CHIP_GEOS.on;
    _lgWire.geometry=chipEdges(chipKindOf(t,iv));   // ワイヤーフレームも挙動別ジオメトリに追従
    _lgMat.color.setHex(gCol); _lgMat.emissive.setHex(gCol).multiplyScalar(0.4);
    _lgNum.visible=num!==null;
    if(num!==null) _lgNum.material.map=numSprTex(num);
    lightGhost.position.set(LANE_X0-lightHover.lane*LLANE,0.026,(lightHover.beat-viewBeat())*ZPB);   // レーン幅はLLANE（LANEだとゴーストだけ別レーンに出る）
  }
}
function placeLight(){
  if(!sigConnected('lights')){ stat('⚠ ライティングの配線が切断中です（ノードエディタで再接続してから）'); return; }
  if(inNullRange(lightHover.beat)){ stat('⚠ NULLノードの範囲には配置できません'); return; }
  const ln=LIGHT_LANES[lightHover.lane], b=lightHover.beat, kind=laneKind(ln.t);
  const i=lightValue(kind), f=kind==='color'?lightBrush.f*lightMul:1;
  const chroma=(chromaMode&&kind==='color'&&i>0)?hexToRgb01(brushChromaHex()):null;   // クロマ色を付与（バニラモードOFF時はnull＝customData.colorを書かない＝バニラ配色・ヘルバ様指定 2026-07-13）
  const ex=lightEvents.find(ev=>ev.et===ln.t&&Math.abs(ev.beat-b)<1e-4);
  { const kid=ex?(linkRoL(ex)?linkKidAt('l',ex._tr,ex.beat):null):linkPlaceBlock(b,'l'); if(kid){ linkBandKid(kid); return; } }   // リンクの子のライト・子の範囲＝置かずに帯
  if(ex){ snapshot('light'); ex.i=i; ex.f=f; setLightChroma(ex,chroma); }
  else { const {tr,made}=placeTrackHist(b,'l','light');   // EDIT配置ルールでライトクリップを決定（無→作成／選択優先／一番下／全ロック→上）。自動で作る時はクリップ・レーンごと1つの履歴（placeAtと同じ）
    if(tr<0){ stat('⚠ ライトを置けません（ライトレーンが全てロック/最大です）'); return; }   // 置けない時は履歴も積まない（以前は先に積んでいて Undo が空振りした）
    const nev={beat:b,et:ln.t,i,f,_tr:tr,raw:null};
    if(chroma) setLightChroma(nev,chroma);
    lightEvents.push(nev); lightEvents.sort((a,b2)=>a.beat-b2.beat);
    placeHistDone(made); }
  gizmoMode=null;   // 置いた直後はギズモを出さない＝連続配置中にハンドルが次のクリックを奪わない（ノーツのplaceAtと同じ流儀）
  stat(tf('msg.lightPlaced','{lane} 拍{beat}: {desc}',{lane:ln.n,beat:b,desc:lightDesc(kind,i,f)}));
}
// マウス直下の実チップを拾う。配置モードでは lightHover が再生ヘッドの拍に固定されるため hoverLightEvent では
// 「見えているチップ」を選べない＝ノーツの objUnder と同じくメッシュを直接レイキャストする（ヘルバ様報告）
function lightUnder(e){
  if(!lightMode) return null;
  // ノーツとライトはワールド座標上で重なっているため、モードで拾う対象を必ず分ける（2026-07-18の表示改修）。
  if(e) setPtr(e); else raycaster.setFromCamera(pointer,camera);
  for(const h of raycaster.intersectObjects(chipPool.filter(c=>c.visible),true)){
    if(h.object.isSprite) continue;   // 数字は掴まない＝選択できるのは箱(body)だけ
    let o=h.object; while(o&&!o.userData.ev) o=o.parent;
    const ev=o&&o.userData.ev; if(!ev) continue;
    if(!lightHiddenEv(ev)&&layerVisible('l',ev._tr||0)&&!objLockedL(ev)) return ev; }
  return null;
}
// 現在のraycasterが、表示中の数字スプライトに当たっているか。当たっていれば選択/配置/削除を一切させない＝
// 数字を踏んで意図しない操作が起きるのを防ぐ（数字が出るのはライトチップだけなので、ここだけの判定で足りる・ヘルバ様指定 2026-07-17）
const _numHit=[];
function overLightNumRay(){
  for(const c of chipPool){ if(!c.visible) continue;
    const n=c.userData&&c.userData.num; if(!n||!n.visible) continue;
    _numHit.length=0; n.raycast(raycaster,_numHit);   // intersectObject経由より軽い（表示中のチップだけを走査）
    if(_numHit.length) return true; }
  return false;
}
function hoverLightEvent(){
  if(!lightHover) return null;
  // 許容誤差はスナップ幅の半分まで＝隣のライトの領域に食い込まない。
  // 旧: tol=0.15 固定だったため 1/8(0.125拍) や 1/16 で並べると隣まで拾い、「間に置けない」「Alt+ホイールで隣の数字まで変わる」
  //     が起きていた（ヘルバ様報告 2026-07-18）。上限0.15は据え置き＝粗いスナップでの掴みやすさは従来どおり
  const t=LIGHT_LANES[lightHover.lane].t, tol=Math.min(0.15,(snap||0.5)/2), hb=lightHover.raw??lightHover.beat;
  let best=null,bd=1e9;
  for(const ev of lightEvents){ if(ev.et!==t||objLockedL(ev)) continue;   // ロック中レーンのライトは触れない
    const d=Math.abs(ev.beat-hb); if(d<bd){ bd=d; best=ev; } }
  return (best&&bd<=tol)?best:null;
}
// ※startLightMove(G=ライトを掴んでマウス追従)は撤去（2026-07-17）。Gの割当は以前に廃止済みで呼び出し元ゼロだった。
//   lightMove 自体はペースト追従（貼り付け直後の位置決め）で現役なので applyLightMove/cancelLightMove は残す
function applyLightMove(){
  if(!lightMove||!lightHover) return;
  const dl=lightHover.lane-lightMove.l0;
  let db=lightHover.beat-lightMove.b0;
  const fits=k=>lightMove.orig.every(o=>{ const nb=o.beat+k;   // 全員が元のボックス範囲内に収まる移動量までクランプ（相対間隔は維持）
    return nb>=-1e-9&&(!o.rng||(nb>=o.rng.b0-1e-6&&nb<o.rng.b1-1e-6))
      &&!(k&&linkKidsCur().length&&linkMoveBlocked('l',o.ev._tr||0,o.beat,nb)); });   // リンクの子の中へは入れない・飛び越えない
  while(db!==0&&!fits(db)){ db-=Math.sign(db)*Math.min(Math.abs(db),Math.max(snap,1e-3)); if(Math.abs(db)<1e-9) db=0; }
  for(const o of lightMove.orig){
    o.ev.beat=Math.max(0,o.beat+db);
    const nl=Math.min(LIGHT_LANES.length-1,Math.max(0,o.lane+dl));
    o.ev.et=LIGHT_LANES[nl].t;
  }
  lightEvents.sort((a,b)=>a.beat-b.beat);
}
function cancelLightMove(){
  if(!lightMove) return;
  if(lightMove.pasted){   // 貼り付け由来の追従＝位置を戻すのではなく貼り付けた実体ごと消す（ノーツ側 cancelPasteFollow と同じ流儀）
    const gone=new Set(lightMove.pasted);
    for(const ev of gone) lightSelection.delete(ev);
    if(!dropPasteHist(lightMove.he,'light')){ lightEvents=lightEvents.filter(ev=>!gone.has(ev)); _flatDirty=true; }   // 自動でクリップを作っていれば構造ごと戻す
    lightMove=null; metaDirty=true;
    stat('貼り付けを取り消しました'); return;
  }
  for(const o of lightMove.orig){ o.ev.beat=o.beat; o.ev.et=LIGHT_LANES[o.lane].t; }
  lightEvents.sort((a,b)=>a.beat-b.beat);
  lightMove=null; undoStack.pop(); stat('ライト移動を取消');   // 直前に積んだ自分のスナップショットを破棄
}
// クロマ（カスタムRGB色）: 選択中のライトがあれば書き換え、無ければブラシへ設定
function applyLightChroma(hexOrNull){
  const sel=[...lightSelection].filter(ev=>laneKind(ev.et)==='color');
  const rgb=hexOrNull?hexToRgb01(hexOrNull):null;
  if(sel.length){ snapshot();
    sel.forEach(ev=>setLightChroma(ev,rgb));
    stat(hexOrNull?tf('msg.chromaApplied','クロマ色を適用 ×{n}',{n:sel.length}):tf('msg.chromaCleared','クロマ色を解除 ×{n}',{n:sel.length})); }
  else { lightBrush.chroma=hexOrNull; updateChromaUI();
    stat(hexOrNull?tf('msg.chromaOn','ブラシ: クロマ色 ON（スウォッチで色選択）'):tf('msg.chromaOff','ブラシ: クロマ色 OFF')); }
}
function setBrushChroma(hex){   // ブラシのクロマ色を設定＋色ライトへ即適用（F巡回・Cパイ共通）。適用先=選択中→無ければマウス下のライト（ヘルバ様指定 2026-07-13）
  lightBrush._lastChromaHex=hex; lightBrush.chroma=hex; updateChromaUI();
  let targets=[...lightSelection].filter(ev=>laneKind(ev.et)==='color');
  if(!targets.length){ const hv=hoverLightEvent(); if(hv&&laneKind(hv.et)==='color') targets=[hv]; }   // 選択が無ければマウス下のライトへ
  if(targets.length){ snapshot(); const rgb=hexToRgb01(hex); targets.forEach(ev=>setLightChroma(ev,rgb)); metaDirty=true; }
  stat(tf('msg.chromaSet','クロマ: {hex}{n}',{hex,n:targets.length?` ×${targets.length}`:''}));
}
function lightChromaSeq(){ return [cRED, cBLUE, WHITE_HEX, ...cpSaved()]; }   // 左ノーツ→右ノーツ→白→クロマ登録色（ヘルバ様指定 2026-07-13）
function cycleLightChroma(){   // F(Chroma時)=左ノーツ→右ノーツ→白→クロマ登録色 を巡回
  const seq=lightChromaSeq(); _lightPalIdx=(_lightPalIdx+1)%seq.length; setBrushChroma(seq[_lightPalIdx]);
}
function cycleLightBase(){   // F(バニラ時)=配置色①(赤/base4)→②(青/base0)→白(base8) を巡回＋選択/マウス下の色ライトのiベースも変更（ヘルバ様指定 2026-07-13）
  const order=[4,0,8]; applyLightBase(order[(order.indexOf(lightBrush.base)+1)%3]);
}
function pickLightColor(i){   // 数字キー（lightCol1〜3・既定1/2/3）: バニラ=①・②・白 / クロマ=左・右・白（Cパイの先頭3つ）。適用先は F・Cパイと同じ（選択中→マウス下→ブラシ）
  if(chromaMode){ _lightPalIdx=i; setBrushChroma(lightChromaSeq()[i]); }   // Fの巡回はここから続ける
  else applyLightBase([4,0,8][i]);
}
function applyLightBase(nb){   // バニラの配置色を nb（4=①赤/0=②青/8=白）にし、選択中→無ければマウス下の色ライトも同じ色へ（F と Cパイ共通）
  setLightColor(nb);
  let targets=[...lightSelection].filter(ev=>laneKind(ev.et)==='color'&&ev.i>0);
  if(!targets.length){ const hv=hoverLightEvent(); if(hv&&laneKind(hv.et)==='color'&&hv.i>0) targets=[hv]; }
  if(targets.length){ snapshot(); targets.forEach(ev=>{ const behav=((ev.i-1)%4)+1; ev.i=nb+behav; setLightChroma(ev,null); }); metaDirty=true; }   // バニラはクロマ解除してベース色に
  stat(tf('msg.lightColorSet','ライト色: {c}{n}',{c:nb===4?t('ld.c1','①(赤)'):nb===0?t('ld.c2','②(青)'):t('word.white','白'),n:targets.length?` ×${targets.length}`:''}));
}
// ライトモードのCパイ（色選択）: Chroma時=左ノーツ→右ノーツ→白→クロマ登録色（ヘルバ様指定 2026-07-13）。
// バニラ時=①・②・白の3つだけ（F と同じ切替）。以前はバニラでもクロマ色を書き、画面の色は変わらないのに書き出しにだけ自由色が入っていた
function lightColorPieDefs(){
  if(!chromaMode) return [{val:4,color:hexOf(LRED),angle:0,label:'①'},{val:0,color:hexOf(LBLUE),angle:120,label:'②'},{val:8,color:WHITE_HEX,angle:240,label:t('word.white','白')}];
  const cols=lightChromaSeq(), n=cols.length;
  return cols.map((hex,i)=>({ val:hex, color:hex, angle:i*(360/n), label:(i===0?t('pie.left','左'):i===1?t('pie.right','右'):'') })); }
function commitLightColorPie(v){ if(chromaMode) setBrushChroma(v); else applyLightBase(v); }
function openLightColorPie(){ if(!pieOpen) openPie(lightColorPieDefs(), chromaMode?brushChromaHex():lightBrush.base, commitLightColorPie, 'c'); }
// 現在ライティングで配置する色。ツールバーの1個の箱に表示（ヘルバ様指定 2026-07-14）
function lightBaseHex(){   // 素の配置色（ブースト無視・パレットの起点色に使う）
  return lightBrush.base===0?hexOf(LBLUE):lightBrush.base===8?WHITE_HEX:hexOf(LRED);
}
function lightBoostedHex(boost){   // boost=trueなら①②をブースト色へ差替（白・Chromaはブースト非対象＝chipColorOfと同じ規則）
  if(lightBrush.base===8) return WHITE_HEX;
  if(lightBrush.base===0) return boost?hexOf(LBLUE_B):hexOf(LBLUE);
  return boost?hexOf(LRED_B):hexOf(LRED);
}
function currentLightPlaceHex(){   // Chroma=クロマ色 / バニラ=配置位置(ホバー優先・無ければ再生ヘッド)のブースト状態を反映（ヘルバ様指定 2026-07-14）
  if(chromaMode) return brushChromaHex();
  const beat=(lightHover&&isFinite(lightHover.beat))?lightHover.beat:_lastHeadBeat;
  return lightBoostedHex(boostStateAt(beat));
}
function updateChromaUI(){
  const sw=document.getElementById('lcChromaSw');
  if(sw) sw.innerHTML=chromaSwSvg(currentLightPlaceHex());   // 現在の配置色を常に表示
  updateLightColorTB();
}
// ライト色ツールバー（ヘルバ様指定 2026-07-14）: 色の箱は1個だけ＝現在の配置色を表示・クリックでカラーパレット（色の選択/編集はパレット内で行う）
function updateLightColorTB(){
  const sw=document.getElementById('lcChromaSw'), host=document.getElementById('lcColsHost');
  if(sw){ sw.style.display=''; sw.innerHTML=chromaSwSvg(currentLightPlaceHex());
    sw.title=chromaMode?t('tb.colSwChroma','現在の配置色（クリックでカラーパレット）'):t('tb.colSw','現在の配置色 ①②白（クリックでカラーパレット）'); }
  if(host){ host.innerHTML=''; host.style.display='none'; }   // 5個の箱は廃止＝パレット内で選択（ヘルバ様指定 2026-07-14）
}
function chromaSwSvg(col){ return `<svg viewBox="0 0 64 64"><rect x="3" y="3" width="58" height="58" rx="13" fill="${safeHex(col)}"/></svg>`; }   // 色矩形を大きく＝ノーツ色スウォッチと同等の見た目（ヘルバ様指定 2026-07-13）
let _cpTrigger=null, _cpSuppress=0, _cpSuppressTrig=null;   // カラーピッカーのトグル用（同じスウォッチを再度押したら閉じる・全開き口共通・ヘルバ様指定 2026-07-13）
function pickHexAt(btn,initHex,onCommit){
  const sr=btn.getBoundingClientRect(), nr=ndcv.getBoundingClientRect();
  ndColorEdit(initHex,onCommit,{x:sr.left-nr.left,y:sr.bottom-nr.top,h:0},btn);   // トグル判定はndColorEdit側（第4引数=trigger）
}
function deleteLightAt(){
  const best=hoverLightEvent();
  if(best){ snapshot(); lightEvents=lightEvents.filter(v=>v!==best);
    stat(tf('msg.lightDel','ライト削除: {lane} 拍{beat}',{lane:LIGHT_LANES[lightHover.lane].n,beat:best.beat})); return true; }
  return false;
}
[bgGrid,editGroup,auxGroup,mouseLine,playFrame,lightGroup,...subPool,...beatPool,...numPool,numStrip,specBand,...markerPool,...tmPool].forEach(tagHelper);

// ---- 正面プレビュー用の様式化ライト器具（レイヤー2 = プレビューのみ表示） ----
// モードごとに「編集していない側」を丸ごと隠す（ヘルバ様指定 2026-07-18）。
// 旧仕様は非編集側を減光して残していたが、ノーツとライトは同じ場所に重ねて置くようになったため
// 減光では重なって判別できない＝完全に非表示にする。
// noteRoot / lightGroup / pfNotes / pfLight はいずれも恒等変換のグループなので、
// visible を落としても座標・当たり判定・ギズモの計算には一切影響しない。
// PREVIEW は preview-v4 の別シーンで描いているので、ここで隠してもプレビューには波及しない。
function applyModeVis(){
  noteRoot.visible=!lightMode;
  lightGroup.visible=!!lightMode;
  pfNotes.visible=!lightMode;
  pfLight.visible=!!lightMode;
  applyLaneVis();   // 3本の床ライン（赤/黄/白）を、表示中のレーン群の外端まで伸縮させ直す
}
function applyModeDim(){
  // LIGHTモードでもノーツは減光しない（2026-07-05ヘルバ様指定「previewは基本的にずっと通常。白枠を通過したときだけ光る」）。
  // マテリアルは編集ビューとプレビューで共有のため、減光するとプレビューまで暗くなっていた。
  // 編集中サイドの背景マスを少し明るく（非編集側は従来の暗さ）— これは3D編集の目印なので維持
  // 2026-07-18: 非編集側は丸ごと非表示になったため、モードによる床の明暗切替は不要（見えない側を暗くしていただけ）。
  floor.material.color.setHex(0x2c2c36);
  laneFloor.material.color.setHex(0x2c2c36);
  NOTE_MATS[0].color.setHex(RED);
  NOTE_MATS[1].color.setHex(BLUE);
  NOTE_MATS[0].emissive.setHex(RED);    // 純色に寄せる（従来は暗い0x3a0010で沈んでいた）
  NOTE_MATS[1].emissive.setHex(BLUE);
  NOTE_MATS_HOT[0].color.setHex(RED);   NOTE_MATS_HOT[0].emissive.setHex(RED);   // 白枠（判定面）通過時の発光は従来どおり
  NOTE_MATS_HOT[1].color.setHex(BLUE);  NOTE_MATS_HOT[1].emissive.setHex(BLUE);
  { const DF=0.45;   // LIGHT編集中の編集ビュー用（RED/BLUEを45%に減光＝少し暗く。プレビューには不使用）
    NOTE_MATS_DIM[0].color.setHex(RED).multiplyScalar(DF);   NOTE_MATS_DIM[1].color.setHex(BLUE).multiplyScalar(DF);
    NOTE_MATS_DIM[0].emissive.setHex(RED).multiplyScalar(DF); NOTE_MATS_DIM[1].emissive.setHex(BLUE).multiplyScalar(DF); }
  try{ ghostNoteMats[0].color.setHex(RED); ghostNoteMats[1].color.setHex(BLUE); ghostKey=''; }catch(_){}   // 配置ゴーストのマテリアル(起動時clone)もカスタム色へ追従＝「ゴーストが赤のまま」修正（ヘルバ様報告・初期化中はTDZ→try/catch）
  arrowMatS.opacity=1;
  dotMatS.opacity=1;
  bombMat.color.setHex(0x0c0c0e);
  wallMat.opacity=0.30;
  wallEdgeMat.color.setHex(0xd03060);
  arcMats[0].color.setHex(RED);  arcMats[0].opacity=0.7;   // アークもノーツ色に追従（従来は起動時の既定色で固定＝色バグTODO#8の原因）
  arcMats[1].color.setHex(BLUE); arcMats[1].opacity=0.7;
  laneNameSprites.forEach(sp=>sp.material.opacity=1);   // NOTES中は lightGroup ごと非表示なので減光の出番が無い（2026-07-18）
}
// ---- プレビュー限定の表示トグル（レイヤー切替なので編集ビューには影響しない） ----
function setPvShowNotes(v){ pvShowNotes=v;
  if(pv4On&&_PV4) _PV4.setVisible(pvShowNotes,pvShowLights);   // V2へ反映
  const b=document.getElementById('pvVisNotes'); if(b) b.classList.toggle('on',v); }
function setPvShowLights(v){ pvShowLights=v;
  if(pv4On&&_PV4) _PV4.setVisible(pvShowNotes,pvShowLights);   // V2へ反映
  const b=document.getElementById('pvVisLights'); if(b) b.classList.toggle('on',v); }
function setPvShowStruct(v){ pvShowStruct=v; if(pv4On&&_PV4&&_PV4.setStructVisible) _PV4.setStructVisible(v);   // 構造物トグル(V2)
  const b=document.getElementById('pvVisStruct'); if(b) b.classList.toggle('on',v); }
function setPvShowAmbient(v){ pvShowAmbient=v; if(pv4On&&_PV4&&_PV4.setAmbient) _PV4.setAmbient(v);   // 環境ライト=構造物を明るく（動きを見やすく）
  const b=document.getElementById('pvVisAmbient'); if(b) b.classList.toggle('on',v); }

// ---- 波形データ（下部タイムライン用。1拍=16ビンの高解像度ピーク） ----
function buildWaveData(){
  if(!audioBuf) return;
  const off=getSongOff(), effDur=Math.max(0.5,songDur-off);
  const totalBeats=timeToBeatTM(effDur);
  const bins=Math.max(1024,Math.ceil(totalBeats*16));
  const ch=audioBuf.getChannelData(0), N=ch.length;
  const pk=new Float32Array(bins);
  for(let i=0;i<N;i++){
    const tEff=i/N*songDur-off; if(tEff<0||tEff>=effDur) continue;
    const a=Math.abs(ch[i]), col=Math.min(bins-1,(tEff/effDur*bins)|0);
    if(a>pk[col])pk[col]=a; }
  let maxPk=1e-9; for(let i=0;i<bins;i++){ if(pk[i]>maxPk)maxPk=pk[i]; }
  for(let i=0;i<bins;i++) pk[i]/=maxPk;
  ovWave=pk; ovWaveLen=bins; ovBeats=totalBeats;
  if(specForBuf!==audioBuf){ specForBuf=audioBuf; stat(t('m:スペクトログラム解析中…','スペクトログラム解析中…')); setTimeout(buildSpectroData,0); }   // 音源そのものが変わった時だけ解析（オフセット/無音追加の変更では再解析しない＝生の音声時間軸で持つため無関係）。setTimeoutでstat()の描画を1フレーム挟んでから重い処理へ
}

// ---- スペクトログラム（拍番号帯に重ねる周波数解析。BPMグリッドと実際の音のズレ確認・オンセット視認用） ----
// 生波形の絶対時間軸で1回だけ解析し、オフスクリーンcanvasへ焼き込む（specTiles。縮小用の段の絵も一緒に・js/audio/spectro-levels.js）。
// 表示側（3D specBand / 2D specPane）は、現在のウィンドウ分だけこの画像を切り出すだけ＝毎フレームのコストは軽い。
// ※ specBins等の状態変数は3D初期化ブロック（specBandの定義）より前で参照されるため、そちらの直前で宣言する
//   （このモジュールはconst/letのTDZに引っかかると起動直後に画面が真っ暗になる＝2026-09-21に実際に踏んだ不具合）。
function fftInPlace(re,im){   // 反復版Cooley-Tukey（n=2^k専用、in-place）
  const n=re.length;
  for(let i=1,j=0;i<n;i++){
    let bit=n>>1;
    for(;j&bit;bit>>=1) j^=bit;
    j^=bit;
    if(i<j){ let tmp=re[i];re[i]=re[j];re[j]=tmp; tmp=im[i];im[i]=im[j];im[j]=tmp; }
  }
  for(let len=2;len<=n;len<<=1){
    const ang=-2*Math.PI/len, wr=Math.cos(ang), wi=Math.sin(ang);
    for(let i=0;i<n;i+=len){
      let curWr=1, curWi=0;
      for(let k=0;k<len/2;k++){
        const ur=re[i+k], ui=im[i+k];
        const vr=re[i+k+len/2]*curWr-im[i+k+len/2]*curWi;
        const vi=re[i+k+len/2]*curWi+im[i+k+len/2]*curWr;
        re[i+k]=ur+vr; im[i+k]=ui+vi;
        re[i+k+len/2]=ur-vr; im[i+k+len/2]=ui-vi;
        const nWr=curWr*wr-curWi*wi, nWi=curWr*wi+curWi*wr;
        curWr=nWr; curWi=nWi;
      }
    }
  }
}
// 多色相の知覚均等な連続ランプ（黒→紫→赤→橙→白。いわゆるinferno系）。単色ランプだと強弱の差が
// 分かりにくいとのヘルバ様指摘（2026-09-21）で変更。「明るさが単調増加する」性質は保っているので
// dataviz原則のsequential（虹色=非単調とは違い、境界の錯覚が出ない）を満たす。
const SPEC_STOPS=[
  [0.00,  0,  0,  4],
  [0.25, 87, 16,110],
  [0.50,188, 55, 84],
  [0.75,249,142,  8],
  [1.00,252,255,164],
];
const SPEC_GAMMA=1.8;   // 色の割り付けに傾斜を付ける（線形=均等割り付けだと明るい色が広く出過ぎるとのヘルバ様指摘。
                         // 1より大きくすると中間〜弱い成分が暗色側に寄り、強い成分だけが明るい色になる）
function specColor(v){
  v=Math.pow(Math.max(0,Math.min(1,v)),SPEC_GAMMA);
  let i=0; while(i<SPEC_STOPS.length-2&&v>SPEC_STOPS[i+1][0]) i++;
  const s0=SPEC_STOPS[i], s1=SPEC_STOPS[i+1], f=(v-s0[0])/((s1[0]-s0[0])||1);
  return [Math.round(s0[1]+(s1[1]-s0[1])*f), Math.round(s0[2]+(s1[2]-s0[2])*f), Math.round(s0[3]+(s1[3]-s0[3])*f)];
}
let _specLUT=null;   // specColor の表（タイルを焼く時だけ使う）
function buildSpectroData(){
  specMag=null; specTiles=null;
  if(!audioBuf) return;
  try{
    const sr=audioBuf.sampleRate, ch=audioBuf.getChannelData(0);
    const fftSize=2048, hop=Math.max(256,Math.round(sr*0.010));   // 10ms刻み・2048点FFT（時間軸の解像度をさらに優先。曲全体を一括解析するため一度だけの重さは許容）
    specHop=hop/sr;
    const cols=Math.max(1,Math.floor((ch.length-fftSize)/hop)+1);
    specCols=cols;
    const win=new Float32Array(fftSize);
    for(let i=0;i<fftSize;i++) win[i]=0.5-0.5*Math.cos(2*Math.PI*i/(fftSize-1));   // Hann窓
    const re=new Float32Array(fftSize), im=new Float32Array(fftSize);
    const mag=new Float32Array(cols*specBins);
    const fLo=40, fHi=Math.min(12000,sr/2), nyq=sr/2, halfN=fftSize/2;
    const binEdge=new Float64Array(specBins+1);
    for(let i=0;i<=specBins;i++) binEdge[i]=fLo*Math.pow(fHi/fLo,i/specBins);   // 対数周波数ビン（低音〜高音を人の聴感に近い間隔で分割）
    for(let c=0;c<cols;c++){
      const start=c*hop;
      for(let i=0;i<fftSize;i++){ re[i]=(ch[start+i]||0)*win[i]; im[i]=0; }
      fftInPlace(re,im);
      for(let b=0;b<specBins;b++){
        const k0=Math.max(1,Math.floor(binEdge[b]/nyq*halfN)), k1=Math.min(halfN-1,Math.ceil(binEdge[b+1]/nyq*halfN));
        let sum=0,n=0;
        for(let k=k0;k<=k1;k++){ sum+=Math.hypot(re[k],im[k]); n++; }
        mag[c*specBins+b]=n?sum/n:0;
      }
    }
    let maxV=1e-6; for(let i=0;i<mag.length;i++) if(mag[i]>maxV) maxV=mag[i];
    for(let i=0;i<mag.length;i++){   // -60dBフロアで0〜1に正規化（生の振幅のまま持つとspecColorのclampでほぼ白黒二値になる）
      const db=20*Math.log10((mag[i]/maxV)+1e-6);
      mag[i]=Math.max(0,Math.min(1,(db+60)/60));
    }
    // 2D の帯の絵: 元の刻みと、時間方向に2コマずつまとめた段（2倍・4倍…）を、横幅を区切ったタイルに焼く（b=0=低域が下端）。
    // 段は縮小した時のちらつき対策（drawSpecPane）。絵は生の音源の秒に固定＝BPM・無音追加・テンポパート・Musicの配置・窓の大きさが変わっても作り直さない
    if(!_specLUT) _specLUT=specColorLUT(specColor);
    specTiles=specBuildTiles(specLevelMags(mag,cols,specBins),specBins,_specLUT);
    specMag=mag;   // specMagは正規化済み(0〜1)。3D側(updateSpecBand)はこれを直接specColorに渡せる
  }catch(e){ console.warn('スペクトログラム解析に失敗',e); specMag=null; specTiles=null; }
}

// ---- 全体タイムライン + セクションタグ ----
let ovWave=null, ovWaveLen=0, ovBeats=0;
let _ovWaveLv=null, _ovWaveLvFor=null;   // ovWave の段（waveLevels）と、作った時の ovWave（作り直しの判定。ovWave が作り直されたら次の描画で作る）
let sections=[];            // {beat,label} 昇順管理
const SEC_COLORS=['#56ffc1','#ffd82d','#ff2d55','#6cf06c','#8160e3','#ff9d3d','#4dc8ff','#ff6da8'];
const ovcv=document.getElementById('ovcv'), ovg=ovcv.getContext('2d');
let ovW=0, ovH=0;
let tlSpan=32;                               // 下段共通の時間窓（拍）: ホイールで拡大縮小
let tlFrozen=null;                           // ドラッグ中は窓を凍結（座標系が動かないように）
let ovWin={b0:0,span:tlSpan};
function ovResize(){ const r=ovcv.getBoundingClientRect();   // 親(#overview)ではなくキャンバス自身の内容幅を測る＝ndcvと同一座標系(幅W-16)。拍→xがndcvと完全一致し再生ヘッド/黄ライン/クリック判定が揃う
  ovW=r.width; ovH=r.height; ovcv.width=ovW*devicePixelRatio; ovcv.height=ovH*devicePixelRatio;
  ovg.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0); }
// ---- スペクトログラム帯（Musicの波形の下、独立パネル）----
const speccv=document.getElementById('speccv'), specg=speccv.getContext('2d');
let specPaneW=0, specPaneH=0;
function specResize(){ const r=speccv.getBoundingClientRect();
  specPaneW=r.width; specPaneH=r.height; speccv.width=specPaneW*devicePixelRatio; speccv.height=specPaneH*devicePixelRatio;
  specg.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0); }
let _specLast=null;   // 最後の描画で貼った区間（開発用窓口 _dbgApp.spec() のテスト用）
function drawSpecPane(curV){   // ovcvと同じ窓(TLGUT基準)で、切り出したスペクトログラムを表示する
  if(!specPaneW) return;
  specg.clearRect(0,0,specPaneW,specPaneH);
  specg.fillStyle='#0c0c0e'; specg.fillRect(0,0,specPaneW,specPaneH);
  const win=tlWindow(curV);
  const x=b=>TLGUT+(b-win.b0)/win.span*(specPaneW-TLGUT);
  _specLast=null;
  if(specTiles){
    // 実際に鳴る音（再生 play・書き出す song.egg と同じ切り貼り表 musicPieces）どおりに貼る: Musicの開始位置・分割・トリム・並べ替え・無音追加を反映し、
    // 音の無い所（クリップの無い所・無音追加）は描かない。drawImageは1回につき直線的な拡縮しかできないので、Musicの区間とテンポパートの境界ごとに
    // 区切って個別に描く（specMusicSpans。区間の端は実画素に揃える＝継ぎ目に線が出ない）。
    // 区間ごとに、1コマが画面で1画素以上になる段を選んで拡大して貼る（縮小して貼ると、表示が少しずれるたびに拾うコマが変わってちらつく）
    const dpr=devicePixelRatio;
    const spans=specMusicSpans(win.b0,win.b0+win.span,TLGUT,specPaneW,musicPieces(),beatToTimeTM,timeToBeatTM,tempoParts.map(p=>p.beat),specHop,specCols,dpr);
    for(const sp of spans){
      const k=(sp.dx1-sp.dx0)/(sp.u1-sp.u0);   // 元の1コマの画面の幅（CSS px）
      const L=specLevelFor(k*dpr,specTiles.length), s=2**L; sp.L=L;
      drawSpecLevel(specg,specTiles[L],sp.u0/s,sp.u1/s,sp.dx0,sp.dx1,0,specPaneH);
    }
    _specLast=spans;
  }
  drawMetroLines(specg,speccv,win,x);   // メトロノームON時の拍頭ライン
  // 黄(マウス拍)→赤(再生ヘッド)。この上でも再生位置をつかめるので、今の位置を出す（2026-12-17。Music・構成の帯と一本につながる）
  { const thb=tlSeekHover??tlHoverBeat??hoverBeat; if(thb!=null&&x(thb)>=TLGUT) crispVLine(specg,speccv,x(thb),'rgba(255,216,45,.85)'); }
  if(x(curV)>=TLGUT) phRect(specg,speccv,x(curV));
}
function phRect(ctx,cv,xCss){   // 再生ヘッド本体を必ずデバイスピクセルに乗せてクッキリ2px相当で描く（dpr=1.5等でAA潰れ＝細く見えるのを防止・ndcv/ovcvで同一）
  const dpr=devicePixelRatio, w=Math.max(2,Math.round(2*dpr)), x0=Math.round(xCss*dpr)-(w>>1);
  ctx.save(); ctx.setTransform(1,0,0,1,0,0); ctx.fillStyle='#ff3344'; ctx.fillRect(x0,0,w,cv.height); ctx.restore(); }
function crispVLine(ctx,cv,xCss,col){   // 縦線をデバイスピクセルに乗せてクッキリ全高で描く（黄=マウス拍ライン。赤phRectより細く＝約1px・上端まで・AA潰れ防止）
  const dpr=devicePixelRatio, w=Math.max(1,Math.round(dpr)), x0=Math.round(xCss*dpr)-(w>>1);
  ctx.save(); ctx.setTransform(1,0,0,1,0,0); ctx.fillStyle=col; ctx.fillRect(x0,0,w,cv.height); ctx.restore(); }
function drawMetroLines(ctx,cv,win,xFn){   // メトロノームON時、拍頭(整数拍)に薄い線を重ねて表示（波形/スペクトログラムのレーン共通・ヘルバ様指定 2026-09-21）
  const mn=metroNode(); if(!mn||!mn.data||!mn.data.on) return;
  const st=beatLineStep(xFn(1)-xFn(0)), b0=Math.ceil((win.b0-1e-6)/st)*st, b1=Math.floor(win.b0+win.span+1e-6);   // 縮小しすぎた時は間引く（線が縞に見えるため）
  for(let b=b0;b<=b1;b+=st){ const x=xFn(b); if(x>=TLGUT) crispVLine(ctx,cv,x,'rgba(120,220,255,.6)'); }
}
// タイムライン全長 = 最後尾のボックス（Musicセグメント/クリップの遅い方の終端）+4拍
function tlEnd(){
  let e=0;
  for(const sg of msegs()) e=Math.max(e,segEndBeat(sg));
  for(const s of sections) e=Math.max(e,(s.beat||0)+(s.len||4));
  return e+4;
}
let tlViewB0=null;   // Shift+中ドラッグによる手動スクロール位置（beats）。nullなら再生ヘッド追従
let tlB0=0;          // 追従スクロールの左端。ページ送り（右端→左端へ折り返し）は廃止し、連続スクロールで追う
// 追従の位置: 再生ヘッドが窓の中央を越えたら、中央に留めて窓を送る（2026-10-06）。以前は右端の4拍手前まで進めていたため、
// 右上に浮かぶショートカット一覧(#nodeKeys)の裏にヘッドが隠れていた。戻る向き（ヘッドが左へ動く時）は従来どおり左端の余白で送る
const TL_FOLLOW_AT=0.5;
function tlFollowB0(b){ const mg=Math.min(4,tlSpan*0.3), at=TL_FOLLOW_AT+tlGlideAt();
  if(b>tlB0+tlSpan*at){ tlB0=Math.max(0,b-tlSpan*at); tlKeepL=false; }
  else if(b<tlB0+mg){ if(!tlKeepL||b<tlB0) tlB0=Math.max(0,b-mg); }
  else tlKeepL=false; }
// 再生したまま目盛り等で動かした直後（tlSettle）: 押した所が窓の中央より右でも窓を一度に飛ばさず、0.6 秒かけて中央へ寄せる。左端の余白の中を
// 押した時も、ヘッドが余白を出るまで窓を戻さない（＝クリックした瞬間に窓が動かない。2026-12-17）
const TL_GLIDE_MS=600;
let tlGlide=null, tlKeepL=false;   // tlGlide={f:中央からのずれ（窓の幅の割合）,t:始めた時刻}
function tlGlideAt(){ if(!tlGlide) return 0; const p=(performance.now()-tlGlide.t)/TL_GLIDE_MS;
  if(p>=1){ tlGlide=null; return 0; } return tlGlide.f*(1-p*p*(3-2*p)); }
function tlSettle(b){ const f=(b-tlShownB0())/tlSpan; tlKeepL=f>=0;
  tlGlide=(f>TL_FOLLOW_AT&&f<=1.001)?{f:f-TL_FOLLOW_AT,t:performance.now()}:null; }
/** 今の表示窓の左端（拍）。tlWindowと違って追従の計算をしない＝読むだけ（保存・診断用） */
function tlShownB0(){ return tlFrozen?tlFrozen.b0:(tlViewB0!=null?tlViewB0:tlB0); }
function tlWindow(b){ if(tlFrozen) return tlFrozen;
  if(tlViewB0!=null){
    // 窓外へ出た／中央を越えたら、現在窓から連続で追従へ（ズームの支点・手動スクロールで手動の窓になっていても、ヘッドを一覧の裏へ進めない）。
    // つかんでスクロールしている間は越えても手放さない（ポインタ移動のたびに窓が手動⇔追従で行き来するのを防ぐ）
    if(playing&&(b<tlViewB0||b>=tlViewB0+tlSpan||(b>tlViewB0+tlSpan*TL_FOLLOW_AT&&!layerPan&&!ovPan))){ tlB0=tlViewB0; tlViewB0=null; }
    else return {b0:tlViewB0,span:tlSpan};
  }
  if(playing) tlFollowB0(b);   // 追従スクロールは再生中のみ（クリック/シークで窓は動かさない＝動かすのは使用者）
  return {b0:tlB0,span:tlSpan}; }
/** 停止中でも窓を再生ヘッドへ追従させる（ホイール/←→で動かした時だけ呼ぶ。クリックでのシークでは窓を動かさない＝2026-09-28指定） */
function tlFollow(b){ if(tlFrozen) return; tlGlide=null; tlKeepL=false;
  if(tlViewB0!=null){ tlB0=tlViewB0; tlViewB0=null; }   // 手動スクロール位置から連続で追う（窓が飛ばない）
  tlFollowB0(b); }
// 2Dタイムライン(NLEレイヤー/Music)のホイール: 素=再生ヘッド移動（3Dと同じ向き・環境設定で別に反転可） / Ctrl=ズーム / 他の修飾=無効（2026-09-28）
function tlWheel(e){ e.preventDefault();
  if(!e.ctrlKey&&!e.altKey&&!e.metaKey&&!e.shiftKey){ tlScrub(e,invert2DScroll); return; }
  if(e.altKey||e.metaKey||e.shiftKey) return;
  const maxSpan=Math.max(32,Math.ceil(tlEnd()));   // タイムライン全長（最後尾ボックス+4拍、最低8小節）より広くは縮小できない
  const cv=e.currentTarget, rect=cv.getBoundingClientRect();   // ndcv/ovcv どちらでもマウス支点で拡大縮小（支点の拍がその場に留まる＝編集箇所が逃げない）
  const GUT=128, W=rect.width||1, mx=e.clientX-rect.left, frac=(mx-GUT)/Math.max(1,W-GUT);
  const w0=tlWindow(cur), pivotBeat=w0.b0+Math.max(0,Math.min(1,frac))*w0.span;   // マウス下の拍（支点）
  tlSpan=Math.max(4,Math.min(maxSpan,tlSpan*(e.deltaY>0?1.25:0.8)));
  if(mx>=GUT&&frac<=1) tlViewB0=Math.max(0,pivotBeat-frac*tlSpan);   // 支点の拍がマウス位置に留まるよう窓をスクロール
  if(tlFrozen) tlFrozen=null; }
ovcv.addEventListener('wheel',tlWheel,{passive:false});
const TLGUT=128;   // 左溝幅（S/MボタンとBPMステッパーが入る幅）。レイヤービューのLGUTと同値にして支点の縦線を一直線に揃える
const beatToX=b=>TLGUT+(b-ovWin.b0)/ovWin.span*(ovW-TLGUT);
const xToBeat=x=>ovWin.b0+(x-TLGUT)/(ovW-TLGUT)*ovWin.span;
function drawOverview(curV){
  if(!ovW) return;
  ovg.clearRect(0,0,ovW,ovH);
  const w=tlWindow(curV); ovWin=w;
  // 拍グリッド（4拍ごと。未読込でもNLEと揃った縦線を出す）
  ovg.strokeStyle='rgba(255,255,255,.08)';
  const lnStep=beatLineStep((ovW-TLGUT)/ovWin.span,4);
  for(let b=Math.ceil(ovWin.b0/lnStep)*lnStep;b<ovWin.b0+ovWin.span;b+=lnStep){ const x=beatToX(b); if(x<TLGUT) continue;
    ovg.beginPath(); ovg.moveTo(x,0); ovg.lineTo(x,ovH); ovg.stroke(); }
  // 左溝: Musicラベル（Layerと同じ上付き）＋BPMステッパー（−/値/＋。値ダブルクリックで直接入力）
  const drawOvGutter=()=>{
    ovg.fillStyle='#212121'; ovg.fillRect(0,0,TLGUT,ovH);
    ovg.strokeStyle='#161616'; ovg.lineWidth=1; ovg.beginPath(); ovg.moveTo(TLGUT,0); ovg.lineTo(TLGUT,ovH); ovg.stroke();
    ovg.fillStyle='#9a9a9a'; ovg.font='bold 10px '+FONT; ovg.textAlign='left'; ovg.textBaseline='middle';
    ovg.fillText('Music',8,13);
    // BPM・メトロ・プレビュー秒は難易度バーとルーラーの間の帯 #musicBar（HTML）へ集約（2026-07-08ヘルバ様指示）
    // 曲の音量補正（［自動調整］と音量のステッパー）は HTML の #musicGain をこの溝の上に重ねている（帯は満杯のため・2026-10-18）
  };
  // MEDIAドラッグ中のゴースト（音源のドロップ位置プレビュー）
  const drawOvGhost=()=>{ if(!_dragMedia||_mediaGhostOv==null) return;
    const gb=Math.max(0,snapV(xToBeat(_mediaGhostOv)));
    if(_dragMedia.isClip||_dragMedia.isImage){   // クリップ/画像はMusicレーンに置けない→赤い不可ゴースト（画像1と同じ様式・ヘルバ様指定 2026-07-14）
      const x0=beatToX(gb), gw2=Math.max(160,Math.min(ovW-x0-4,300));
      const msg=_dragMedia.isImage?t('msg.imgToCoverShort','画像はカバー画像へ')
        :(_dragMedia.clipType==='light'?t('msg.clipToLight','LIGHTクリップは LIGHT レーンへ'):t('msg.clipToNotes','NOTESクリップは NOTES レーンへ'));
      ovg.save(); ovg.beginPath(); ovg.roundRect(x0,1,gw2,ovH-2,6); ovg.clip();
      ovg.fillStyle='rgba(226,96,91,.10)'; ovg.fillRect(x0,1,gw2,ovH-2);
      ovg.fillStyle='#e2605b'; ovg.textBaseline='middle'; ovg.textAlign='left';
      ovg.font='bold 13px '+FONT; const qw=ovg.measureText('？').width;
      ovg.font='bold 10px '+FONT; const mw=ovg.measureText(msg).width;
      const tx=x0+Math.max(8,(gw2-(qw+5+mw))/2), cy=ovH/2;
      ovg.font='bold 13px '+FONT; ovg.fillText('？',tx,cy);
      ovg.font='bold 10px '+FONT; ovg.fillText(msg,tx+qw+5,cy);
      ovg.restore();
      ovg.setLineDash([5,4]); ovg.strokeStyle='#e2605b'; ovg.lineWidth=1.5;
      ovg.beginPath(); ovg.roundRect(x0,1,gw2,ovH-2,6); ovg.stroke(); ovg.setLineDash([]);
      return; }
    const gBpm=+((_dragMedia.info||{})._beatsPerMinute)||BPM;   // ドロップでBPMも曲側に切り替わるため、ゴーストは曲のBPMで実長を計算（120のままズレる問題の修正）
    const durB=_dragMedia._durSec?(_dragMedia._durSec*gBpm/60):32;   // デコード済みなら実長・未了はプレースホルダー
    const x0=beatToX(gb), x1=beatToX(gb+durB), gw2=Math.max(26,x1-x0);
    ovg.save(); ovg.beginPath(); ovg.roundRect(x0,1,gw2,ovH-2,6); ovg.clip();
    ovg.fillStyle='rgba(46,143,143,.16)'; ovg.fillRect(x0,1,gw2,ovH-2);
    if(_dragMedia._peaks){                                           // 実波形（先読みピーク）
      const pk=_dragMedia._peaks, hdr=13, mid=(ovH+hdr)/2, amp=(ovH-hdr)/2*0.82;
      ovg.fillStyle='rgba(150,160,175,.45)';
      const xe=Math.min(ovW,x0+gw2);
      for(let px2=Math.max(TLGUT,Math.ceil(x0));px2<xe;px2++){ const p=(px2-x0)/(x1-x0);
        if(p<0||p>=1) continue;
        const v=pk[Math.min(pk.length-1,(p*pk.length)|0)];
        const h2=Math.max(1,Math.pow(v,0.8)*amp); ovg.fillRect(px2,mid-h2,1,h2*2); } }
    ovg.fillStyle='#d8f0f0'; ovg.font='bold 10px '+FONT; ovg.textAlign='left'; ovg.textBaseline='middle';
    ovg.fillText('♪ '+(_dragMedia.name||''),x0+7,9);
    ovg.restore();
    ovg.setLineDash([5,4]); ovg.strokeStyle='#2e8f8f'; ovg.lineWidth=1.5;
    ovg.beginPath(); ovg.roundRect(x0,1,gw2,ovH-2,6); ovg.stroke(); ovg.setLineDash([]); };
  if(!ovBeats){ ovcv.style.cursor='';   // 空状態: ボタン表示・クリック読み込みとも廃止（ヘルバ様指示）
    drawOvGhost();
    for(const m of markers){ const mx2=beatToX(m.beat);   // マーカーの白ライン（空状態でも表示）
      if(mx2>=TLGUT){ ovg.strokeStyle='rgba(255,255,255,.4)'; ovg.lineWidth=1;
        ovg.beginPath(); ovg.moveTo(mx2+0.5,0); ovg.lineTo(mx2+0.5,ovH); ovg.stroke(); } }
    drawOvGutter();
    // 黄(マウス拍)→赤(再生ヘッド)の順で最後に描く＝赤が最前面（ndcvと重なり順を統一。同位置で下だけ黄が上に来る不整合を解消）
    { const thb=tlSeekHover??((camMode==='place')?null:(tlHoverBeat??hoverBeat)); if(thb!=null){ const hx2=beatToX(thb); if(hx2>=TLGUT) crispVLine(ovg,ovcv,hx2,'rgba(255,216,45,.85)'); } }   // 配置モードは黄ライン非表示（ヘルバ様指定）
    { const px=beatToX(curV); if(px>=TLGUT) phRect(ovg,ovcv,px); }
    return; }
  ovcv.style.cursor=musicDrag?'grabbing':_ovEdgeHover?'ew-resize':_ovClipHover?'grab':'';   // 端=ew-resize／クリップ本体=掌／ドラッグ中=グー（ノーツ/ライトと同じ）
  // （旧セクション帯は削除: クリップ範囲はNLEレイヤービュー側で表示。Musicレーンは音源クリップ専用）
  // Music クリップ（セグメント対応: Cカットの各区間を個別ボックス表示。ヘッダー掴みで移動・本体クリックで選択）
  _musicBoxes.length=0;
  if(ovWave&&sigConnected('audio')){
    const effD=Math.max(0.001,songDur-getSongOff());
    msegs().forEach((sg,i)=>{
      const segBeats=segBeatsOf(sg);
      const bx0=beatToX(sg.beat), bx1=beatToX(sg.beat+segBeats);
      const cx0=Math.max(TLGUT,bx0), cx1=Math.min(ovW,bx1), hdr=13;
      if(cx1<=cx0) return;
      _musicBoxes.push({i,cx0,cx1,bx0,bx1,hdr});   // cx=表示窓で切った見かけの範囲（本体の当たり判定）／bx=本当の端（トリムのつまみ＝musicEdgeAt）
      const seld=musicSelSet.has(i);
      // 角丸は実位置（px0/px1）で描き、溝より左は後から描く左溝が覆う＝NLEのボックスと同じ「下に潜り込む」見え方
      const px0=Math.max(TLGUT-24,bx0), px1=Math.min(ovW+24,bx1);
      const mbPath=()=>{ ovg.beginPath(); ovg.roundRect(px0+0.5,0.5,px1-px0-1,ovH-1,6); };   // レイヤークリップと同じ角丸6px
      ovg.save(); mbPath(); ovg.clip();                                                  // 地・波形・ヘッダーを角丸内に収める
      ovg.fillStyle='rgba(46,143,143,.08)'; ovg.fillRect(px0,0,px1-px0,ovH);            // 透明ティールの地（テーマaudio_strip #2e8f8f）
      const mid=(ovH+hdr)/2, amp=(ovH-hdr)/2*0.82;                                        // 波形（グレー・ヘッダー下、音源内オフセット対応）
      ovg.fillStyle='rgba(150,160,175,.55)';
      // 波形はビン（音源の秒に固定）の境目で段になる形を1つの図形で塗る。縮小して1画素に何ビンも入る時は、ビンを最大値でまとめた段
      // （1ビンが1画素以上になる段）を使う。以前は1画素ごとにビンを1つ拾っていたため、再生中のスクロールで拾うビンが変わってちらついた
      if(_ovWaveLvFor!==ovWave){ _ovWaveLvFor=ovWave; _ovWaveLv=waveLevels(ovWave); }
      const tS0=beatToTimeTM(sg.beat), xL=Math.max(TLGUT,bx0);
      const eAt=x=>sg.off+beatToTimeTM(xToBeat(x))-tS0;              // 画面のx → 波形の秒（ovWave の時間軸）
      const xAtE=e=>beatToX(timeToBeatTM(tS0+e-sg.off));
      const eL=eAt(xL), eR=eAt(cx1), e0=Math.max(0,sg.off,eL), e1=Math.min(effD,sg.off+sg.dur,eR);   // 音源の範囲外=無音（トリムで伸ばした部分は波形なし）
      if(e1>e0&&eR>eL){
        const bd0=effD/ovWaveLen, L=specLevelFor((cx1-xL)/((eR-eL)/bd0)*devicePixelRatio,_ovWaveLv.length,WAVE_MIN_PX,WAVE_MIN_PX), lv=_ovWaveLv[L], bd=bd0*2**L;
        const j0=Math.max(0,Math.floor(e0/bd)), j1=Math.min(lv.length,Math.ceil(e1/bd));
        const xs=new Float64Array(j1-j0+1); for(let j=j0;j<=j1;j++) xs[j-j0]=xAtE(j*bd);
        const hOf=j=>Math.max(1,Math.pow(lv[j],0.8)*amp);
        ovg.beginPath(); ovg.moveTo(xs[0],mid);
        for(let j=j0;j<j1;j++){ const h=hOf(j); ovg.lineTo(xs[j-j0],mid-h); ovg.lineTo(xs[j-j0+1],mid-h); }
        for(let j=j1-1;j>=j0;j--){ const h=hOf(j); ovg.lineTo(xs[j-j0+1],mid+h); ovg.lineTo(xs[j-j0],mid+h); }
        ovg.closePath(); ovg.fill();
      }
      ovg.fillStyle=seld?'rgba(46,143,143,.60)':'rgba(46,143,143,.32)'; ovg.fillRect(px0,0,px1-px0,hdr);   // ラベルヘッダー
      ovg.fillStyle='#d8f0f0'; ovg.font='bold 10px '+FONT; ovg.textAlign='left'; ovg.textBaseline='middle';
      ovg.fillText('♪ '+((songNode&&songNode.name)||'Music'),bx0+7,hdr/2+0.5);
      ovg.restore();
      ovg.lineWidth=seld?2.4:1; ovg.strokeStyle=seld?'#ff8f0d':'rgba(46,143,143,.7)';   // 枠（選択=テーマselected_strip）
      mbPath(); ovg.stroke();
    });
  }
  drawOvGhost();
  // マーカーの白ライン（NLE側からMusicの下端まで連続して見えるように）
  for(const m of markers){ const mx2=beatToX(m.beat);
    if(mx2>=TLGUT){ ovg.strokeStyle='rgba(255,255,255,.4)'; ovg.lineWidth=1;
      ovg.beginPath(); ovg.moveTo(mx2+0.5,0); ovg.lineTo(mx2+0.5,ovH); ovg.stroke(); } }
  drawMetroLines(ovg,ovcv,ovWin,beatToX);   // メトロノームON時の拍頭ライン
  // 左溝（支点をレイヤービューのLGUTと揃える）→ 先に描く
  drawOvGutter();
  // 黄(マウス拍)→赤(再生ヘッド)の順で最後に描く＝赤が最前面（ndcvと重なり順を統一）
  { const thb=tlSeekHover??tlHoverBeat??hoverBeat; if(thb!=null){ const hx2=beatToX(thb); if(hx2>=TLGUT) crispVLine(ovg,ovcv,hx2,'rgba(255,216,45,.85)'); } }
  { const px=beatToX(curV); if(px>=TLGUT) phRect(ovg,ovcv,px); }
}
// 音レーン: ドラッグ=シーク
let markers=[], _mkSeq=0;   // タイムラインマーカー {beat,name}（全難易度共通・白固定）。Mで挿入・ダブルクリックで改名（空=削除）
const _mkRects=[];          // マーカー帯のラベル当たり判定（drawLayersで毎フレーム更新）
const _tpRects=[];          // テンポパート帯の当たり判定（drawLayersで毎フレーム更新）
// ---- テンポパート境界の追加/削除/自動判定 ----
function addTempoPartAt(b,{snap:doSnap=true}={}){ b=Math.max(0.25,doSnap?snapV(b??cur):(b??cur));
  if(tempoParts.some(p=>Math.abs(p.beat-b)<1e-6)){ stat('この位置には既にテンポパートがあります'); return; }
  snapshot('node');
  tempoParts.push({beat:b,bpm:bpmAtBeat(b)}); sortTempoParts();   // 追加直後は現在地のテンポを引き継ぐ＝作成時に音が飛ばない
  metaDirty=true; stat(tf('msg.tempoPartAdd','テンポパートを追加: 拍 {beat}（右クリックで自動判定/手入力/削除）',{beat:b}));
}
function addTempoPartAtSec(sec){   // 秒指定はグリッドスナップを介さず正確な拍位置へ変換する（目的が「正確な時刻指定」のため）
  if(isNaN(sec)||sec<0){ stat('秒数を正しく入力してください'); return; }
  const b=timeToBeatTM(sec); addTempoPartAt(b,{snap:false});
}
function setTempoPartBpm(idx,bpm){ if(!tempoParts[idx]||!(bpm>0)) return;
  snapshot('node'); tempoParts[idx].bpm=Math.round(bpm*100)/100; metaDirty=true;
  stat(tf('msg.tempoPartBpm','テンポパート（拍{beat}）のBPM: {bpm}',{beat:tempoParts[idx].beat,bpm:tempoParts[idx].bpm}));
}
function delTempoPart(idx){ if(!tempoParts[idx]) return;
  snapshot('node'); tempoParts.splice(idx,1); metaDirty=true; stat(tf('msg.tempoPartDel','テンポパートを削除しました'));
}
function tempoPartRangeSec(idx){   // idx番目のテンポパートが対象とする生音声上の時間範囲[t0,t1)
  const off=getSongOff();
  const b0=tempoParts[idx].beat, b1=(idx+1<tempoParts.length)?tempoParts[idx+1].beat:timeToBeatTM(songDur-off);
  return [off+beatToTimeTM(b0), off+beatToTimeTM(Math.max(b0+0.01,b1))];
}
// 倍・半分の取り違えを直前のテンポで選び分ける。拍位置の強さで採点すると、強い拍だけを拾う半分のテンポや、8分音符の刻みに合う倍のテンポが
// ほぼ同点になり、どちらが先頭になるかは偶然に近い（120BPMのクリックで60、84BPMの曲で168 等）。テンポの変化は普通は小さいので、
// 先頭の候補とその倍・半分のうち直前のテンポに一番近いものを採る。倍・半分の関係だけを比べる＝4/3倍などの本当の変化はそのまま
function pickTempoOctave(cands,prev){
  const top=cands[0]; if(!(prev>0)) return top;
  const rel=f=>cands.find(c=>Math.abs(c.bpm/(top.bpm*f)-1)<0.04)||{bpm:Math.round(top.bpm*f*100)/100,conf:top.conf};
  const opts=[top, ...(top.bpm*2<=220?[rel(2)]:[]), ...(top.bpm/2>=55?[rel(0.5)]:[])];
  return opts.reduce((a,b)=>Math.abs(Math.log(b.bpm/prev))<Math.abs(Math.log(a.bpm/prev))?b:a);
}
function autoDetectTempoPart(idx){
  if(!audioBuf||!tempoParts[idx]) return;
  const [t0,t1]=tempoPartRangeSec(idx);
  try{
    const r=estimateBPM(t0,t1), c=pickTempoOctave(r.cands,bpmAtBeat(tempoParts[idx].beat-1e-6));
    tempoParts[idx].bpm=c.bpm; metaDirty=true;
    stat(tf('msg.tempoPartDetect','テンポパート（拍{beat}）を自動判定: BPM {bpm}（一致度 {conf}%）',{beat:tempoParts[idx].beat,bpm:c.bpm.toFixed(2),conf:c.conf}));
  }catch(err){ showErr(tf('msg.bpmAnalyzeFail','BPM解析に失敗: {err}',{err:err.message})); }
}
function autoDetectAllTempoParts(){
  if(!audioBuf){ showErr('先に曲を読み込んでください'); return; }
  if(!tempoParts.length){ stat('テンポパートがありません（テンポ帯を右クリックで追加）'); return; }
  snapshot('node');
  let ok=0;
  for(let i=0;i<tempoParts.length;i++){
    const [t0,t1]=tempoPartRangeSec(i);
    try{ const r=estimateBPM(t0,t1); tempoParts[i].bpm=pickTempoOctave(r.cands,bpmAtBeat(tempoParts[i].beat-1e-6)).bpm; ok++; }catch(_){}   // 前から順＝直前のテンポは判定し終えた前のパート
  }
  metaDirty=true; stat(tf('msg.tempoPartDetectAll','全パートを自動判定しました（{n}/{total}件）',{n:ok,total:tempoParts.length}));
}
function addMarkerAt(b){ b=Math.max(0,snapV(b??cur));
  if(markers.some(m=>Math.abs(m.beat-b)<1e-6)){ stat('この位置には既にマーカーがあります'); return; }
  snapshot('node');   // マーカー作成をUndo可能に
  markers.push({beat:b,name:tf('nle.markerN','マーカー{n}',{n:++_mkSeq})}); markers.sort((a,b2)=>a.beat-b2.beat);
  metaDirty=true; stat(tf('msg.markerAdd','マーカー追加: 拍 {beat}（名前はダブルクリックで変更・空にすると削除）',{beat:b})); }
function markerMenuTop(){   // どのトラックの右クリックメニューでも先頭に置く「現在ポジション(再生ヘッド)にマーカー作成」＋区切り線
  return [[t('ctx.addMarkerHere','マーカーを作成'),()=>addMarkerAt(cur)],['---']]; }
let ovPan=null;    // Musicレーンの中ドラッグ=表示窓の移動
let musicBeat=0, musicDrag=null, musicSegs=null, musicSelSet=new Set();   // Musicクリップ。musicSegs=Cカットの分割区間{beat,off,dur}[]（null=未分割）。選択はクリップと同じ複数選択
let musicResize=null;   // Music端トリム {i,side,origBeat,origOff,origDur}。off/durは音源への窓=縮小は非破壊・範囲外は無音
let _ovEdgeHover=false, _ovClipHover=false; // Musicセグメント端ホバー（ew-resize）／クリップ本体ホバー（grab）
const _musicBoxes=[];   // 画面上のセグメント箱（drawOverviewで毎フレーム更新）
const _EMPTY_SEGS=[]; let _msegCache=null, _msegKey='';
function msegs(){ if(musicSegs) return musicSegs;
  if(!audioBuf) return _EMPTY_SEGS;
  const k=musicBeat+':'+songDur+':'+getSongOff();   // 毎フレーム呼ばれるためキャッシュ（GC負荷の予防）
  if(k!==_msegKey){ _msegKey=k; _msegCache=[{beat:musicBeat, off:0, dur:Math.max(0,songDur-getSongOff())}]; }
  return _msegCache; }   // 未分割=全体1セグメント（off=有効音声内の開始秒）
function cutMusicAt(b){   // 選択中のMusicセグメントを拍bでカット（NLEのCと同じ流儀）
  const A=msegs().map(s=>({...s})); if(!A.length) return false;
  const inSeg=j=>{ const sg=A[j]; return sg&&b>sg.beat+1e-4&&b<segEndBeat(sg)-1e-4; };
  const i=[...musicSelSet].find(inSeg);   // Cは「選択したボックスのみ」対象（未選択のMusicは絶対に切らない）
  if(i===undefined) return false;
  snapshot('node');
  const sg=A[i], cutSec=beatToTimeTM(b)-beatToTimeTM(sg.beat);
  A.splice(i,1,{...sg,dur:cutSec},{beat:b,off:sg.off+cutSec,dur:sg.dur-cutSec});
  musicSegs=A; musicSelSet=new Set(); layerSel=new Set();   // カット後は全選択解除
  metaDirty=true; stat('Musicをカットしました'); return true;
}
function mergeMusicSel(){   // 選択中のMusicセグメントを結合（M。タイムライン隣接かつ音源内も連続のみ=無劣化で1本に戻せる場合）
  if(!musicSegs||musicSelSet.size<2){ stat('結合するにはMusicセグメントを2つ以上選択してください'); return; }
  const selIdx=new Set(musicSelSet);
  const sel=[...selIdx].map(j=>musicSegs[j]).filter(Boolean).sort((a,b)=>a.beat-b.beat);
  const mergedSegs=[]; let runBase=null, did=false;
  for(const sg of sel){
    if(runBase&&Math.abs(segEndBeat(runBase)-sg.beat)<1e-3&&Math.abs((runBase.off+runBase.dur)-sg.off)<1e-3){
      runBase.dur+=sg.dur; did=true; }
    else { runBase={...sg}; mergedSegs.push(runBase); }
  }
  if(!did){ stat('E: タイムラインと音源の両方で連続しているセグメントだけ結合できます'); return; }
  snapshot('node');
  const rest=musicSegs.filter((s,j)=>!selIdx.has(j));
  musicSegs=[...rest,...mergedSegs].sort((a,b)=>a.beat-b.beat);
  if(musicSegs.length===1&&Math.abs(musicSegs[0].off)<1e-6){ musicBeat=musicSegs[0].beat; musicSegs=null; }   // 完全に1本へ戻ったら未分割状態に
  musicSelSet=new Set(); metaDirty=true; stat('Musicセグメントを結合しました');
}
function musicHit(sx,sy){ for(const b of _musicBoxes){ if(sx>=b.cx0&&sx<=b.cx1) return {i:b.i,part:sy<=b.hdr?'header':'body'}; } return null; }
// セグメント端±4px=トリムハンドル。本当の端が見えている時だけ（表示窓の右端・溝の境目で切れた見かけの端はつまみにしない＝ノーツのクリップの clipEdgeAt と同じ。以前は窓の端を掴むとトリムになっていた）
function musicEdgeAt(sx){ for(const b of _musicBoxes){ if(b.bx0>=TLGUT-0.5&&Math.abs(sx-b.bx0)<=4) return {i:b.i,side:'l'}; if(b.bx1<=ovW+0.5&&Math.abs(sx-b.bx1)<=4) return {i:b.i,side:'r'}; } return null; }
ovcv.addEventListener('pointerdown', e=>{
  selWatch('node');   // Musicセグメント選択の変化も1動作として履歴へ
  const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  if(e.button===1&&!e.ctrlKey&&!e.altKey&&!e.metaKey){ e.preventDefault();   // パン=中ドラッグ（素/Shift併用可・Ctrl/Alt/Metaは無効。2D画面は素の中ボタンでスクロール）
    ovPan={sx,startB0:tlWindow(cur).b0};
    try{ovcv.setPointerCapture(e.pointerId);}catch(_){} return; }
  if(e.button!==0) return;
  if(sx<TLGUT) return;                       // 左溝（BPMフィールドはNLEヘッダー右端へ移設済み）
  if(!ovBeats) return;   // 空タイムライン=クリックしても何もしない（ファイル→音楽ファイルを読み込む…／MEDIAから。ヘルバ様指示）
  { const eh=musicEdgeAt(sx);                // セグメント端±4px=トリムハンドル（見えている本当の端だけ）
    if(eh){ const pre=dumpDomain('node');   // 履歴は確定時に「実際に変化した場合だけ」積む
      const sg=msegs()[eh.i];               // 未分割の区間化は実際に動かした時（pointermove）に行う＝端をクリックしただけでは状態を変えない（以前は押した時点で1区間の分割状態になり未保存ランプが点いた）
      musicResize={i:eh.i,side:eh.side,origBeat:sg.beat,origOff:sg.off,origDur:sg.dur,pre,wasNull:!musicSegs};
      tlFrozen=tlWindow(cur);
      try{ovcv.setPointerCapture(e.pointerId);}catch(_){} return; } }
  const hit=musicHit(sx,sy);
  if(hit){                                   // 選択はクリップと同じ流儀（Shift=追加/解除・複数選択可）
    if(e.shiftKey){ musicSelSet.has(hit.i)?musicSelSet.delete(hit.i):musicSelSet.add(hit.i); }   // Shift=追加（レイヤー選択は維持＝同時選択）
    else if(!musicSelSet.has(hit.i)){ musicSelSet=new Set([hit.i]); layerSel=new Set(); }   // 単独クリック=このsongのみ（レイヤー選択も解除）。既選択の掴み直しはグループ維持
    tlFrozen=tlWindow(cur);                  // 本体/ヘッダーどちらを掴んでもドラッグ開始（ノーツ/ライトのクリップと同じ）
    let lmin=Infinity; for(const x of sections) if(layerSel.has(x.id)) lmin=Math.min(lmin,x.beat||0);   // 同時選択のクリップの先頭（掴んだ時）。0拍止めは掴んだ時の位置どうしで計算する
    musicDrag={i:hit.i,sx,starts:msegs().map(s=>s.beat),lmin};
    try{ovcv.setPointerCapture(e.pointerId);}catch(_){}
    return; }
  if(!e.shiftKey){ musicSelSet=new Set(); layerSel=new Set(); }     // 空クリック=全選択解除（song/レイヤー両方。シークはNLE上部のルーラーのみ）
});
addEventListener('pointermove', e=>{
  if(ovPan){ const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left, ppb=(ovW-TLGUT)/tlWindow(cur).span;
    tlViewB0=Math.max(0,ovPan.startB0-(sx-ovPan.sx)/ppb); return; }
  if(musicResize){ const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left, R=musicResize;
    const mn=Math.max(snap,0.25);
    let tb=Math.max(0,snapV(xToBeat(sx))), nv;
    if(R.side==='r'){
      const lenBeats=Math.max(mn,tb-R.origBeat);
      nv={beat:R.origBeat,off:R.origOff,dur:beatToTimeTM(R.origBeat+lenBeats)-beatToTimeTM(R.origBeat)};   // 右へ伸ばす=音源末尾を越えたぶんは無音／縮める=窓が狭まるだけで内容保持
    } else {
      tb=Math.min(tb,segEndBeat({beat:R.origBeat,dur:R.origDur})-mn);
      const dSec=beatToTimeTM(tb)-beatToTimeTM(R.origBeat);
      nv={beat:tb,off:R.origOff+dSec,dur:R.origDur-dSec};   // offは負も可=先頭無音
    }
    const now=msegs()[R.i]; if(!now) return;
    if(Math.abs(now.beat-nv.beat)<1e-9&&Math.abs(now.off-nv.off)<1e-9&&Math.abs(now.dur-nv.dur)<1e-9) return;   // 値が変わらない＝状態を変えない
    if(!musicSegs) musicSegs=msegs().map(s=>({...s}));   // 未分割は実際に動かした時に区間化
    Object.assign(musicSegs[R.i],nv);
    metaDirty=true; return; }
  if(musicDrag){ const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left, w=tlWindow(cur), ppb=(ovW-TLGUT)/w.span;
    let nb=snapV(musicDrag.starts[musicDrag.i]+(sx-musicDrag.sx)/ppb);   // 移動は常にスナップ幅（Shiftスムーズ移動は廃止）。0クランプはグループ単位で下記
    let d=nb-musicDrag.starts[musicDrag.i];                         // 掴んだセグメント基準の移動量を選択全体へ
    // 0拍より左はグループ全体で停止＝先頭が0に達したら止める（旧: 個別クランプで2個目以降が0に重なる不具合）。
    // 同時選択のクリップも掴んだ時の先頭（lmin）で数える＝移動量 d と同じ基準（以前はクリップだけ今の位置で数え、拍0の手前で止まっていた）
    { let minB=musicDrag.lmin;
      if(musicSegs){ for(const j of musicSelSet) if(musicSegs[j]) minB=Math.min(minB,musicDrag.starts[j]??0); }
      else minB=Math.min(minB,musicDrag.starts[0]??0);
      if(minB!==Infinity&&minB+d<0) d=-minB; }
    const grabPrev=musicSegs?((musicSegs[musicDrag.i]||{}).beat||0):musicBeat;
    const dInc=(musicDrag.starts[musicDrag.i]+d)-grabPrev;
    if(!dInc) return;                                              // 位置が変わらない（拍0で止まっている等）＝状態も履歴も変えない
    const pre=musicDrag.moved?null:dumpDomain('node');             // Music移動もUndo対象に。最初に実際に動く直前の状態を1回だけ（動かなければ積まない）
    if(layerSel.size&&!shiftSelLayersBeat(dInc)) return;           // songと同時選択したレイヤークリップも同じ拍だけ連動。重なるならこのステップは不適用（音楽も動かさず同期維持）
    if(pre){ pushHist('node',pre); musicDrag.moved=true; }
    if(musicSegs){ for(const j of musicSelSet) if(musicSegs[j]) musicSegs[j].beat=musicDrag.starts[j]+d; }
    else musicBeat=musicDrag.starts[0]+d;
    metaDirty=true; return; }
});
addEventListener('pointerup', ()=>{ const _mDragged=musicDrag&&musicDrag.moved; ovPan=null; musicDrag=null;
  if(_mDragged&&layerSel.size) compileLayersToFlat();   // songと連動して動かしたレイヤークリップを確定（3D/出力へ反映）
  if(musicResize){ const sg=musicSegs&&musicSegs[musicResize.i];
    const changed=sg&&(Math.abs(sg.beat-musicResize.origBeat)>1e-9||Math.abs(sg.dur-musicResize.origDur)>1e-9||Math.abs(sg.off-musicResize.origOff)>1e-9);
    if(changed){ pushHist('node',musicResize.pre);
      stat('Musicをトリムしました'); }
    else if(musicResize.wasNull&&musicSegs&&musicSegs.length===1) musicSegs=null;   // 動かして元の位置へ戻した＝未分割のまま（区間化だけが残って未保存になるのを防ぐ）
    musicResize=null; }
  if(!prSeek) tlFrozen=null; });
// Music（音源）はノート/ライト群と独立して削除可能: Musicレーンを右クリック
function deleteMusic(){
  if(!audioBuf&&!songNode){ stat('削除するMusic（音源）がありません'); return; }
  if(playing) pause();
  graphEdges=graphEdges.filter(e2=>e2.sig!=='audio');   // 音源配線も掃除（あれば）
  songNode=null; songDeleted=true;                       // ensureGraphIOの自動復活を止める
  audioBuf=null; ovWave=null; ovWaveLen=0; ovBeats=0; cur=0; offset=0; musicSegs=null; musicSelSet=new Set(); musicBeat=0;
  specMag=null; specTiles=null; specForBuf=null;
  metaDirty=true; stat('Music（音源）を削除しました（Musicレーンをクリックで再読み込み）');
}
function createFullSongClip(lk){   // 曲の全幅クリップを lk レーンの「一番下(Layer1)の空きトラック」に作成→section。空き無しならnull
  const segs=msegs(); if(!segs.length) return null;
  const start=Math.max(0,Math.min(...segs.map(s=>s.beat||0)));
  const end=Math.max(...segs.map(s=>segEndBeat({beat:s.beat||0,dur:s.dur||0})));
  const len=Math.max(0.25, end-start);
  const N=laneCountOf(lk);
  for(let tr=N-1;tr>=0;tr--){ if(laneOverlaps(start,len,lk,tr)) continue;   // Layer1(一番下)→上へ・最初の空き段に挿入
    const sec={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:start,track:tr,lk,col:pickStripCol(),label:'Sheet',len,kind:'sheet',content:{}};
    sections.push(sec); relinkDiffEdges(); return sec; }
  return null;
}
ovcv.addEventListener('contextmenu', e=>{ e.preventDefault();   // Musicクリップ右クリック=メニュー（NLEボックスと同じ様式）
  const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  if(!audioBuf){   // 空のMusicトラック: PC内から曲を読み込む
    showMenu(e.clientX,e.clientY,[
      ...markerMenuTop(),
      [t('ctx.loadSong','曲を読み込む…'),()=>openSongFile()],
    ]);
    return; }
  const hit=musicHit(sx,sy); if(!hit) return;
  showMenu(e.clientX,e.clientY,[
    [t('ctx.fullClipNL','曲の幅のノーツ＆ライトクリップを作成'),()=>{
      snapshot('node');
      const a=createFullSongClip('n'), b=createFullSongClip('l');
      if(!a&&!b){ undoStack.pop(); showErr('ノーツ/ライトとも空きトラックがありません'); return; }
      layerSel=new Set([...(a?[a.id]:[]),...(b?[b.id]:[])]);
      compileLayersToFlat(); metaDirty=true; stat('曲の幅のノーツ＆ライトクリップを作成しました'); }],
    ['---'],
    [t('ctx.fullClipN','曲の幅のノーツクリップを作成'),()=>{
      snapshot('node'); const s=createFullSongClip('n');
      if(!s){ undoStack.pop(); showErr('ノーツレーンに空きトラックがありません'); return; }
      layerSel=new Set([s.id]); compileLayersToFlat(); metaDirty=true; stat('曲の幅のノーツクリップを作成しました'); }],
    [t('ctx.fullClipL','曲の幅のライトクリップを作成'),()=>{
      snapshot('node'); const s=createFullSongClip('l');
      if(!s){ undoStack.pop(); showErr('ライトレーンに空きトラックがありません'); return; }
      layerSel=new Set([s.id]); compileLayersToFlat(); metaDirty=true; stat('曲の幅のライトクリップを作成しました'); }],
    ['---'],
    [t('ctx.delClip','クリップを削除'),()=>{
      if(musicSegs){ snapshot('node');
        musicSegs=musicSegs.filter((_,j)=>j!==hit.i);
        if(!musicSegs.length){ musicSegs=null; deleteMusic(); }
        else { metaDirty=true; stat('Musicセグメントを削除しました'); }
        musicSelSet=new Set(); }
      else deleteMusic(); }],
  ]);
});

// ---- セクション旗の操作: ピアノロール上部のラベル帯で行う ----
const PR_TAG_H=14;   // ピアノロール上部のラベル帯の高さ
let tgDrag=null;
function secAtPr(x){
  const w=tlWindow(cur), bx=b=>TLGUT+(b-w.b0)/w.span*(prW-TLGUT);
  for(const t of timelineSections()){ if(Math.abs(bx(t.b0)-x)<7) return t.sec; } return null;
}
addEventListener('pointermove', e=>{
  if(!tgDrag) return;
  const r=prcv.getBoundingClientRect(), x=e.clientX-r.left;
  const w=tlWindow(cur);
  tgDrag.sec.beat=Math.max(0,snapV(w.b0+(x-TLGUT)/(prW-TLGUT)*w.span));
  sections.sort((a,b)=>a.beat-b.beat); metaDirty=true;
});
addEventListener('pointerup', ()=>{ if(tgDrag){ tgDrag=null; if(!prSeek) tlFrozen=null; } });
ovcv.addEventListener('contextmenu',e=>e.preventDefault());
// ---- ノード編集ペイン（セクションタグ → 自動ノード化。骨格版） ----
const ndcv=document.getElementById('ndcv'), ndg=ndcv.getContext('2d');
let ndW=0, ndH=0;
let ndCam={x:0,y:0,scale:1};                 // パン/ズーム
const ND_W=170;
function ndResize(){ const r=ndcv.getBoundingClientRect();   // 上端インセットぶんを含めず実キャンバスサイズを計測
  ndW=r.width; ndH=r.height; ndcv.width=ndW*devicePixelRatio; ndcv.height=ndH*devicePixelRatio;
  ndg.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0); }
function ndFromScreen(sx,sy){ return [sx/ndCam.scale+ndCam.x, sy/ndCam.scale+ndCam.y]; }
// ---- ノードグラフ M1: Input/Output + 直列チェーン ----
const IOW=150;
let graphIO=null;   // {in:{nx,ny}, out:{nx,ny}} プロジェクトに保存
let cutSet=new Set();   // はがした配線。キー="下流ノードid|信号"（'out'=OUTPUTノード）
let _nid=0;
function ensureNodeIds(){ for(const s of sections){ if(!s.id) s.id='n'+(++_nid)+Math.random().toString(36).slice(2,6); } }
// ==== 自由配線（エッジ明示・経路走査） ====
let graphEdges=[];        // {fromId,toId,sig}  fromId:'in'|ノードid  toId:ノードid|'out'
function ensureLens(){
  const ordered=[...sections].sort((a,b)=>a.beat-b.beat);
  ordered.forEach((s2,i)=>{ if(!(s2.len>0)){
    const end=i+1<ordered.length?ordered[i+1].beat:Math.max(ovBeats||s2.beat+4,s2.beat+4);
    s2.len=Math.max(0.25,end-s2.beat); } });
}
let edgesInited=false;   // 初期配線はプロジェクト読込時の一度だけ（外した線が勝手に蘇生しないように）
function ensureEdges(){
  ensureNodeIds(); ensureLens();
  if(!sections.length||edgesInited) return;
  edgesInited=true;
  const ordered=[...sections].sort((a,b)=>a.beat-b.beat);
  for(const sig of ['notes','lights']){
    let prev='in';
    for(const s2 of ordered){
      if(!cutSet.has(s2.id+'|'+sig)) graphEdges.push({fromId:prev,toId:s2.id,sig});
      prev=s2.id;
    }
    if(!cutSet.has('out|'+sig)) graphEdges.push({fromId:prev,toId:'out',sig});
  }
  cutSet.clear();
  if(!graphEdges.some(e=>e.sig==='audio'))
    graphEdges.push({fromId:'in',toId:'song',sig:'audio'},{fromId:'song',toId:'out',sig:'audio'});
}
// 信号の経路（INPUTから配線を辿る）。segs=[{sec,start,end}], reachOut=OUTPUT到達
function sigPath(sig){
  const eOut={}; for(const e of graphEdges){ if(e.sig===sig){ (eOut[e.fromId]||(eOut[e.fromId]=[])).push(e.toId); } }
  const byId={}; for(const s2 of sections) byId[s2.id]=s2;
  const pick=from=>{ const outs=eOut[from]; if(!outs) return undefined;
    const sec=outs.find(t=>byId[t]); if(sec!==undefined) return sec;   // 直列(Sheet)を優先
    if(outs.includes('out')) return 'out';                             // 末端: アクティブOUTPUT
    return outs[0]; };
  const segs=[], seen=new Set(); let cur='in', off=0, reach=false;
  for(let guard=0;guard<999;guard++){
    const nxt=pick(cur);
    if(nxt===undefined) break;
    if(nxt==='out'){ reach=true; break; }
    if(seen.has(nxt)) break;                    // 循環ガード
    seen.add(nxt);
    const sec=byId[nxt]; if(!sec) break;
    segs.push({sec,start:off,end:off+(sec.len||1)});
    off+=(sec.len||1); cur=nxt;
  }
  return {segs,reachOut:reach};
}
function sigConnected(sig){
  if(sig==='audio'){
    return !!audioBuf && !songDeleted;   // Musicはノート/ライト群と完全独立。音源が読込済みなら接続扱い（グラフ配線に依存しない）
  }
  ensureEdges(); return sigPath(sig).reachOut;
}
// ---- 追加ノード（info/infoplus/cover/env） ----
const ENW=200;
let extraNodes=[];   // {id,kind,nx,ny,data:{},name?,handle?}
function createExtra(kind,wx,wy){
  const d={};
  if(kind==='info'&&infoBase){ for(const k of ['_songName','_songSubName','_songAuthorName','_levelAuthorName']) d[k]=infoBase[k]??''; }
  if(kind==='infoplus'&&infoBase){ for(const k of ['_shuffle','_shufflePeriod','_previewStartTime','_previewDuration']) d[k]=infoBase[k]??''; }
  if(kind==='env') d._environmentName=(infoBase&&infoBase._environmentName)||'DefaultEnvironment';
  if(kind==='metro') d.on=1;
  const n={id:'x'+(++_nid)+Math.random().toString(36).slice(2,6),kind,nx:wx,ny:wy,data:d,name:''};
  extraNodes.push(n);
  metaDirty=true;
  return n;
}
function applyInfoChain(){
  if(!infoBase) return;
  infoJson={...infoBase};
  if(typeof refreshMusicHdr==='function') refreshMusicHdr();   // プレビュー秒の表示を最新infoBaseへ同期
  // 旧INFOノードチェーンの合成は廃止（INFOノードエディタ=applyInfoGraphがinfoBaseへ確定情報を書く方式。
  // 旧チェーンの自動生成ノードが空文字でinfoBaseを上書きし、曲名が消えるバグの根絶）
}
// NULLレンジ判定（中身を持てないスペーサー）
function inNullRange(b){
  return timelineSections().some(t=>t.sec.kind==='null'&&b>=t.b0-1e-6&&b<t.b1-1e-6);
}
// タイムライン表示用: 接続経路上のノードだけを {sec,b0,b1} で返す（切断ノードは帯を出さない）
function timelineSections(){
  if(!sections.length) return [];
  ensureEdges();
  const out=[], seen=new Set();
  const pn=sigPath('notes');
  if(pn.reachOut) for(const g of pn.segs){ out.push({sec:g.sec,b0:g.start,b1:g.end}); seen.add(g.sec.id); }
  const pl=sigPath('lights');
  if(pl.reachOut) for(const g of pl.segs){ if(!seen.has(g.sec.id)) out.push({sec:g.sec,b0:g.start,b1:g.end}); }
  out.sort((a,b)=>a.b0-b.b0);
  return out;
}
function getSongOff(){ return (songNode&&isFinite(songNode.offset))?songNode.offset:0; }
let _pickOpen=null;  // ダイアログを開いている📁のキー（描画で📂に変わる）
// ---- Blender式カラーピッカー ----
function hsv2rgb(h,s2,v){ const f=(n2)=>{ const k=(n2+h/60)%6;
  return v-v*s2*Math.max(0,Math.min(k,4-k,1)); };
  return [f(5),f(3),f(1)]; }
function rgb2hsv(r2,g2,b2){ const mx=Math.max(r2,g2,b2), mn=Math.min(r2,g2,b2), d=mx-mn;
  let h=0; if(d>0){ h=mx===r2?((g2-b2)/d)%6:mx===g2?(b2-r2)/d+2:(r2-g2)/d+4; h=(h*60+360)%360; }
  return [h, mx?d/mx:0, mx]; }
const hx2=n2=>Math.round(Math.max(0,Math.min(1,n2))*255).toString(16).padStart(2,'0');
// ※色履歴(cpHistory/pushCpHistory・bsnm_cphist)は履歴パレット廃止に伴い撤去（監査 2026-07-14）
let _cpal=[];   // ライトのクロマ保存パレット＝プロジェクト(.nlmf)ごとに保存。localStorageには残さない＝新規ファイルは空（ヘルバ様指定 2026-07-13）
function cpSaved(){ return _cpal.slice(); }
function setCpSaved(a){ _cpal=(a||[]).slice(0,48); metaDirty=true; }   // 保存パレット変更＝プロジェクトをdirty化
function ndColorEdit(val,onCommit,wd,trigger){
  if(trigger&&trigger===_cpSuppressTrig&&performance.now()-_cpSuppress<400){ _cpSuppress=0; _cpSuppressTrig=null; return; }   // 同じスウォッチ再クリックで閉じた直後の再オープンを抑止＝トグルで閉じる（ヘルバ様指定）
  const old=document.getElementById('cpanel'); if(old) old.remove();
  _cpTrigger=trigger||null;
  const st={h:0,s:0,v:0.9,a:1,
    wheel:'linear',   // リニア固定（知覚的トグルは廃止）
    tab:localStorage.getItem('bsnm_cpt')||'hsv'};
  if(/^#[0-9a-fA-F]{6}/.test(val)){ const r2=parseInt(val.slice(1,3),16)/255,
      g2=parseInt(val.slice(3,5),16)/255, b2=parseInt(val.slice(5,7),16)/255;
    [st.h,st.s,st.v]=rgb2hsv(r2,g2,b2); }
  const TGT={   // 編集ターゲット（スウォッチ選択→円/数値で直接ライブ編集）。キー→現在色get と 反映set（ヘルバ様指定 2026-07-13）
    note0:{get:()=>cRED, set:h=>setNoteColorHex(0,h)}, note1:{get:()=>cBLUE, set:h=>setNoteColorHex(1,h)},
    light0:{get:()=>hexOf(LRED), set:h=>setLightColorHex(0,h)}, light1:{get:()=>hexOf(LBLUE), set:h=>setLightColorHex(1,h)},
    boost0:{get:()=>hexOf(LRED_B), set:h=>setLightBoostHex(0,h)}, boost1:{get:()=>hexOf(LBLUE_B), set:h=>setLightBoostHex(1,h)} };
  let activeTgt=null;   // null=元(onCommit) / それ以外=TGTのキー
  // gest=ドラッグ1回ぶんの Set（円・明るさの帯・数値の帯の pointerdown ごとに作る）。渡された時は onCommit 内の履歴を領域ごとに最初の1回だけにする（pushHist の _histGest）。
  // Hex入力・スポイト・パレットのクリックは1回で終わる操作なので渡さない
  const commit=gest=>{ const [r2,g2,b2]=hsv2rgb(st.h,st.s,st.v); const hex='#'+hx2(r2)+hx2(g2)+hx2(b2);
    const hold=_histGest; _histGest=gest||null;
    try{
      if(activeTgt&&TGT[activeTgt]){ TGT[activeTgt].set(hex);
        const sw=pn.querySelector('.cpNoteBar[data-tgt="'+activeTgt+'"]'); if(sw) sw.style.background=hex; }   // 選択中の色を直接変更＋スウォッチ即更新
      else onCommit(hex);
    } finally { _histGest=hold; } };
  // ---- パネル ----
  const pn=document.createElement('div'); pn.id='cpanel';
  const WS=148, BW=16;   // 一回り小さく（ヘルバ様指定 2026-07-13）
  const _nIco=(typeof TB_ICONS!=='undefined'&&TB_ICONS.note)||'♪', _lIco=(typeof TB_ICONS!=='undefined'&&TB_ICONS.light_on)||'💡', _bIco=(typeof TB_ICONS!=='undefined'&&TB_ICONS.light_boost)||'💡';
  const _row=(ico,tip,cols)=>`<div class="cpColRow"><span class="cpRowIco" title="${tip}">${ico}</span><div class="cpCols" data-cols="${cols}"></div></div>`;
  const _notesRow=_row(_nIco,t('cp.notesRow','ノーツの色（左=赤 / 右=青・クリックで選択→円で編集）'),'note');
  // Chroma版=ノーツ色＋Chromaパレット / バニラ版=ノーツ色＋ライト色＋ライトブースト色（ヘルバ様指定 2026-07-13）
  const _bottom = chromaMode
    ? _notesRow+`<div class="cpLightHdr" title="${t('cp.lightPal','ノーツ①②・白＋登録クロマ色（ライト中Fで巡回）')}">${_lIco}<span>${t('cp.lightPalL','Chroma パレット')}</span><span class="cpHint">${t('cp.palHint','右クリック=削除')}</span></div><div class="cpSaved" title="${t('cp.savedPal','ノーツ①②・白は固定 / 登録色はクリック=適用・右クリック=削除・Fで巡回')}"></div>`
    : _notesRow
      +_row(_lIco,t('cp.lightRow','ライト色 ①②（クリック=配置色に選択→円で編集 / 現在色をドロップで色変更）'),'lightvan')
      +_row(_bIco,t('cp.boostRow','ブースト色 ①②（クリック=選択→円で編集 / 現在色をドロップで色変更）'),'lightboost');
  pn.innerHTML=`<div class="cpMain"><div class="cpTop"><canvas class="cw" width="${WS}" height="${WS}"></canvas>
      <canvas class="cv" width="${BW}" height="${WS}"></canvas></div>
    <div class="cpCur" draggable="true" title="${t('cp.dragCur','現在色（クリック=元の対象へ戻す / Chromaパレットへドラッグ=保存）')}"></div>
    <div class="cpSeg cpt"><div data-v="rgb">${t('cp.rgb','RGB')}</div><div data-v="hsv">${t('cp.hsv','HSV')}</div></div>
    <div class="cpRows"></div>
    <div class="cpHex"><span style="color:#9a9aa2">${t('cp.hex','Hex')}</span><input spellcheck="false">
      <button title="${t('cp.pick','スポイト')}">💉</button></div></div>
    ${_bottom}`;
  document.body.appendChild(pn);
  // 位置: スウォッチ付近（画面内に収める）。中身（色の行・スウォッチ・保存パレット）を入れた後の大きさで決める＝place は下の renderSaved と最後に呼ぶ
  //（以前は中身を入れる前の大きさで収めていて、1600×980 の画面でツールバーの色の箱から開くとブーストの行が画面の下にはみ出して押せなかった・2026-12-13）。
  // 押した所（trigger）の下に収まらなければ、上に収まる時は上へ出す（押した所を隠さない＝もう一度押して閉じられる）。どちらにも収まらなければ画面の中へ寄せる。
  // 画面の高さに収まらない時は上端に付けて高さを画面に合わせ、中をスクロールさせる。px は画面の px（getBoundingClientRect）＝style へは cssZoom で割って入れる
  const _cpAt=(r=>({x:r.left+(wd?wd.x:60), y:r.top+(wd?wd.y+wd.h+8:60)}))(ndcv.getBoundingClientRect());
  const _cpTrigTop=(trigger&&trigger.getBoundingClientRect)?trigger.getBoundingClientRect().top:null;
  function place(){ const z=cssZoom(pn), M=8, room=innerHeight-2*M;
    pn.style.maxHeight=''; pn.style.overflowY='';
    if(pn.offsetHeight*z>room){ pn.style.maxHeight=(room/z)+'px'; pn.style.overflowY='auto'; }
    const w=pn.offsetWidth*z, h=pn.offsetHeight*z;
    let y=_cpAt.y;
    if(y+h>innerHeight-M&&_cpTrigTop!=null&&_cpTrigTop-8-h>=M) y=_cpTrigTop-8-h;
    pn.style.left=Math.max(M,Math.min(innerWidth-w-M,_cpAt.x))/z+'px';
    pn.style.top=Math.max(M,Math.min(innerHeight-h-M,y))/z+'px'; }
  const cw=pn.querySelector('.cw'), cv2=pn.querySelector('.cv');
  const wg=cw.getContext('2d'), vg=cv2.getContext('2d');
  const R=WS/2-2, CX=WS/2, CY=WS/2;
  function drawWheel(){
    const img=wg.createImageData(WS,WS);
    for(let y=0;y<WS;y++) for(let x=0;x<WS;x++){
      const dx=x-CX, dy=y-CY, r2=Math.hypot(dx,dy), i=(y*WS+x)*4;
      if(r2>R+1) continue;
      const hue=(Math.atan2(dy,dx)*180/Math.PI-90+360)%360;
      let sat=Math.min(1,r2/R);
      if(st.wheel==='perceptual') sat=sat*sat;
      const [r3,g3,b3]=hsv2rgb(hue,sat,1);
      img.data[i]=r3*255; img.data[i+1]=g3*255; img.data[i+2]=b3*255;
      img.data[i+3]=r2>R-1?(R+1-r2)*127:255;
    }
    wg.putImageData(img,0,0);
    // インジケータ
    const rr=(st.wheel==='perceptual'?Math.sqrt(st.s):st.s)*R;
    const an=(st.h+90)*Math.PI/180;
    const ix=CX+Math.cos(an)*rr, iy=CY+Math.sin(an)*rr;
    wg.beginPath(); wg.arc(ix,iy,7,0,7); wg.strokeStyle='#fff'; wg.lineWidth=1.6; wg.stroke();
    wg.beginPath(); wg.arc(ix,iy,8.5,0,7); wg.strokeStyle='rgba(0,0,0,.55)'; wg.lineWidth=1.2; wg.stroke();
  }
  function drawVBar(){
    const gr=vg.createLinearGradient(0,0,0,WS);
    gr.addColorStop(0,'#fff'); gr.addColorStop(1,'#000');
    vg.fillStyle=gr; vg.fillRect(0,0,BW,WS);
    const y=(1-st.v)*WS;
    vg.fillStyle='#e8e8ec'; vg.fillRect(0,Math.max(0,Math.min(WS-3,y-1.5)),BW,3);
    vg.strokeStyle='rgba(0,0,0,.6)'; vg.strokeRect(0.5,Math.max(0,Math.min(WS-3,y-1.5))+0.5,BW-1,2);
  }
  const rowsEl=pn.querySelector('.cpRows'), hexEl=pn.querySelector('.cpHex input');
  function rowDefs(){
    const A=t('cp.alpha','不透明度');
    if(st.tab==='rgb'){ const [r2,g2,b2]=hsv2rgb(st.h,st.s,st.v);
      return [['R',r2,v2=>{ const c=hsv2rgb(st.h,st.s,st.v); [st.h,st.s,st.v]=rgb2hsv(v2,c[1],c[2]); }],
              ['G',g2,v2=>{ const c=hsv2rgb(st.h,st.s,st.v); [st.h,st.s,st.v]=rgb2hsv(c[0],v2,c[2]); }],
              ['B',b2,v2=>{ const c=hsv2rgb(st.h,st.s,st.v); [st.h,st.s,st.v]=rgb2hsv(c[0],c[1],v2); }],
              [A,st.a,v2=>{ st.a=v2; }]];
    }
    return [[t('cp.hue','色相'),st.h/360,v2=>{ st.h=v2*360; }],
            [t('cp.saturation','彩度'),st.s,v2=>{ st.s=v2; }],
            [t('cp.value','明度'),st.v,v2=>{ st.v=v2; }],
            [A,st.a,v2=>{ st.a=v2; }]];
  }
  function refresh(){
    drawWheel(); drawVBar();
    pn.querySelectorAll('.cpt div').forEach(d=>d.classList.toggle('on',d.dataset.v===st.tab));
    rowsEl.innerHTML='';
    for(const [lb,v2,setr] of rowDefs()){
      const row=document.createElement('div'); row.className='cpSl';
      row.innerHTML=`<div class="fill" style="width:${Math.max(0,Math.min(1,v2))*100}%"></div>
        <span class="lb">${lb}</span><span class="vl">${v2.toFixed(3)}</span>`;
      row.addEventListener('pointerdown',e2=>{
        e2.preventDefault(); row.setPointerCapture(e2.pointerId);
        const rc=row.getBoundingClientRect(), gest=new Set();   // このドラッグ1回ぶん＝履歴1つ
        const mv=e3=>{ const f=Math.max(0,Math.min(1,(e3.clientX-rc.left)/rc.width));
          setr(f); commit(gest); refresh(); };
        mv(e2);
        row.onpointermove=e3=>{ if(e3.buttons&1) mv(e3); };
        row.onpointerup=()=>{ row.onpointermove=null; };
      });
      rowsEl.appendChild(row);
    }
    if(document.activeElement!==hexEl){
      const [r2,g2,b2]=hsv2rgb(st.h,st.s,st.v);
      hexEl.value=('#'+hx2(r2)+hx2(g2)+hx2(b2)+hx2(st.a)).toUpperCase();
    }
    { const ce=pn.querySelector('.cpCur'); if(ce){ const [r3,g3,b3]=hsv2rgb(st.h,st.s,st.v); ce.style.background='#'+hx2(r3)+hx2(g3)+hx2(b3); } }   // ドラッグ元チップに現在色を反映
  }
  // ホイール/Vバーのドラッグ
  function wheelPick(e2,gest){
    const rc=cw.getBoundingClientRect();
    const dx=e2.clientX-rc.left-CX, dy=e2.clientY-rc.top-CY;
    st.h=(Math.atan2(dy,dx)*180/Math.PI-90+360)%360;
    let sat=Math.min(1,Math.hypot(dx,dy)/R);
    st.s=st.wheel==='perceptual'?sat*sat:sat;
    commit(gest); refresh();
  }
  cw.addEventListener('pointerdown',e2=>{ e2.preventDefault(); cw.setPointerCapture(e2.pointerId);
    const gest=new Set();   // このドラッグ1回ぶん＝履歴1つ
    wheelPick(e2,gest); cw.onpointermove=e3=>{ if(e3.buttons&1) wheelPick(e3,gest); };
    cw.onpointerup=()=>{ cw.onpointermove=null; }; });
  function vPick(e2,gest){ const rc=cv2.getBoundingClientRect();
    st.v=Math.max(0,Math.min(1,1-(e2.clientY-rc.top)/WS)); commit(gest); refresh(); }
  cv2.addEventListener('pointerdown',e2=>{ e2.preventDefault(); cv2.setPointerCapture(e2.pointerId);
    const gest=new Set();   // このドラッグ1回ぶん＝履歴1つ
    vPick(e2,gest); cv2.onpointermove=e3=>{ if(e3.buttons&1) vPick(e3,gest); };
    cv2.onpointerup=()=>{ cv2.onpointermove=null; }; });
  // タブ（RGB/HSV。リニア/知覚的トグルは廃止＝リニア固定）
  pn.querySelector('.cpt').addEventListener('pointerdown',e2=>{ const d=e2.target.dataset.v;
    if(d){ st.tab=d; localStorage.setItem('bsnm_cpt',d); refresh(); } });
  // Hex入力
  hexEl.addEventListener('change',()=>{
    const m=hexEl.value.trim().match(/^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$/);
    if(!m){ refresh(); return; }
    const r2=parseInt(m[1].slice(0,2),16)/255, g2=parseInt(m[1].slice(2,4),16)/255, b2=parseInt(m[1].slice(4,6),16)/255;
    [st.h,st.s,st.v]=rgb2hsv(r2,g2,b2);
    if(m[2]) st.a=parseInt(m[2],16)/255;
    commit(); refresh();
  });
  hexEl.addEventListener('keydown',e2=>e2.stopPropagation());
  // スポイト
  pn.querySelector('.cpHex button').addEventListener('click',async()=>{
    if(!window.EyeDropper){ showErr('このブラウザはスポイトに未対応です'); return; }
    try{ const res=await new EyeDropper().open();
      const m=res.sRGBHex.match(/^#([0-9a-fA-F]{6})$/);
      if(m){ const r2=parseInt(m[1].slice(0,2),16)/255, g2=parseInt(m[1].slice(2,4),16)/255, b2=parseInt(m[1].slice(4,6),16)/255;
        [st.h,st.s,st.v]=rgb2hsv(r2,g2,b2); commit(); refresh(); }
    }catch(e3){}
  });
  // 現在色チップ等のドラッグ色（hex）を受けて、その対象の色を変更（ヘルバ様指定 2026-07-14）
  function attachSwatchDrop(bar,key){
    bar.addEventListener('dragover',e2=>{ e2.preventDefault(); e2.dataTransfer.dropEffect='copy'; bar.classList.add('drop'); });
    bar.addEventListener('dragleave',()=>bar.classList.remove('drop'));
    bar.addEventListener('drop',e2=>{ e2.preventDefault(); bar.classList.remove('drop');
      const hex=((e2.dataTransfer.getData('text/plain')||'').trim().slice(0,7)).toUpperCase();
      if(!/^#[0-9A-F]{6}$/.test(hex)||!TGT[key]) return;
      TGT[key].set(hex);
      if(activeTgt===key){ const r2=parseInt(hex.slice(1,3),16)/255, g2=parseInt(hex.slice(3,5),16)/255, b2=parseInt(hex.slice(5,7),16)/255; [st.h,st.s,st.v]=rgb2hsv(r2,g2,b2); refresh(); }
      renderAllCols(); try{ updateColorBtn(); }catch(_){} try{ updateLightColorTB(); }catch(_){} });   // ツールバーの色箱も同期
  }
  // ノーツ色行: クリック=配置色(赤/青)に選択＋円で編集 / ドラッグ元・ドロップ先両対応（ヘルバ様指定 2026-07-14）
  function renderColorPair(cols){ const el=pn.querySelector('.cpCols[data-cols="'+cols+'"]'); if(!el) return;
    el.innerHTML='';
    [cols+'0',cols+'1'].forEach((key,idx)=>{ if(!TGT[key]) return; const hxc=TGT[key].get();
      const bar=document.createElement('div'); bar.className='cpNoteBar'; bar.style.background=hxc; bar.dataset.tgt=key;
      bar.setAttribute('draggable','true');
      if(cols==='note'&&brush.c===idx){ bar.style.boxShadow='0 0 0 2px #e8f0ff'; }   // 現在の配置色(赤/青)を白リングで強調
      if(activeTgt===key) bar.classList.add('sel');
      bar.title=hxc+(cols==='note'?t('cp.barPlaceTip','（クリック=配置色に選択＋円で編集 / 現在色をドロップで色変更）'):t('cp.barSelTip','（クリック=選択して円で編集）'));
      bar.addEventListener('click',()=>{ if(cols==='note') setColor(idx,false); selectTarget(key); renderColorPair(cols); });
      bar.addEventListener('dragstart',e2=>{ e2.dataTransfer.setData('text/plain',TGT[key].get()); e2.dataTransfer.effectAllowed='copy'; });
      attachSwatchDrop(bar,key);
      el.appendChild(bar); }); }
  // バニラ版: ライト行=①②（配置色に選択可）／ブースト行=①②（編集のみ）＝白は廃止・ブーストは一段下げ（ヘルバ様指定 2026-07-14）
  function renderVanillaLights(){
    const elL=pn.querySelector('.cpCols[data-cols="lightvan"]');
    const elB=pn.querySelector('.cpCols[data-cols="lightboost"]');
    const baseOf={light0:4, light1:0};   // ①②のみ配置色に選択（白は廃止）
    const mk=key=>{ const isBase=(key in baseOf); const hxc=TGT[key].get();
      const bar=document.createElement('div'); bar.className='cpNoteBar'; bar.style.background=hxc; bar.dataset.tgt=key;
      if(isBase&&lightBrush.base===baseOf[key]){ bar.style.boxShadow='0 0 0 2px #e8f0ff'; }   // 現在の配置色を白リングで強調
      if(activeTgt===key) bar.classList.add('sel');
      bar.setAttribute('draggable','true');
      bar.title=hxc+(isBase?t('cp.barPlaceTip','（クリック=配置色に選択＋円で編集 / 現在色をドロップで色変更）'):t('cp.barSelDropTip','（クリック=選択して円で編集 / 現在色をドロップで色変更）'));
      bar.addEventListener('click',()=>{ if(isBase) setLightColor(baseOf[key]); selectTarget(key); renderVanillaLights(); });
      bar.addEventListener('dragstart',e2=>{ e2.dataTransfer.setData('text/plain',TGT[key].get()); e2.dataTransfer.effectAllowed='copy'; });
      attachSwatchDrop(bar,key); return bar; };
    if(elL){ elL.innerHTML=''; elL.appendChild(mk('light0')); elL.appendChild(mk('light1')); }
    if(elB){ elB.innerHTML=''; elB.appendChild(mk('boost0')); elB.appendChild(mk('boost1')); } }
  function renderAllCols(){ renderColorPair('note'); renderVanillaLights(); }
  function updateTargetSel(){ pn.querySelectorAll('.cpNoteBar[data-tgt]').forEach(b=>b.classList.toggle('sel',b.dataset.tgt===activeTgt));
    const ce=pn.querySelector('.cpCur'); if(ce) ce.classList.toggle('sel',activeTgt==null); }
  function selectTarget(key){ activeTgt=key||null;   // null=元ターゲット(現在色チップ) / TGTキー=その色を編集
    const src=(key&&TGT[key])?TGT[key].get():val;
    if(/^#[0-9a-fA-F]{6}/.test(src||'')){ const r2=parseInt(src.slice(1,3),16)/255, g2=parseInt(src.slice(3,5),16)/255, b2=parseInt(src.slice(5,7),16)/255; [st.h,st.s,st.v]=rgb2hsv(r2,g2,b2); }
    updateTargetSel(); refresh(); }
  // ※履歴カラーパレット(renderHist)は廃止済み＝死にコード削除（監査 2026-07-14。cpHistory/pushCpHistoryも撤去）
  // 保存パレット（右側・現在色チップをドラッグして保存 / クリック=適用 / 右クリック=削除）＝ヘルバ様指定 2026-07-13
  const curEl=pn.querySelector('.cpCur'), savedEl=pn.querySelector('.cpSaved');
  const curHex=()=>{ const [r2,g2,b2]=hsv2rgb(st.h,st.s,st.v); return ('#'+hx2(r2)+hx2(g2)+hx2(b2)).toUpperCase(); };
  function applyHex(hxc){ const r2=parseInt(hxc.slice(1,3),16)/255, g2=parseInt(hxc.slice(3,5),16)/255, b2=parseInt(hxc.slice(5,7),16)/255;
    [st.h,st.s,st.v]=rgb2hsv(r2,g2,b2); commit(); refresh(); }
  function addSaved(hxc){ const H=(hxc||'').slice(0,7).toUpperCase(); if(!/^#[0-9A-F]{6}$/.test(H)) return;
    const a=cpSaved(); if(!a.includes(H)){ a.push(H); setCpSaved(a); renderSaved(); } }
  function renderSaved(){ if(!savedEl) return; savedEl.innerHTML='';
    const mk=(hxc,removable,label)=>{ const sw=document.createElement('div'); sw.className='cpSavedSw'; sw.style.background=hxc; sw.title=(label?label+' ':'')+hxc;
      sw.dataset.hex=hxc; if(removable) sw.dataset.rm='1';   // 右クリックはコンテナ側で一括処理（下）＝固定色や余白でもブラウザメニューを出さない
      sw.addEventListener('pointerdown',e2=>{ if(e2.button!==0) return; e2.preventDefault(); applyHex(hxc); });   // クリック=この色を適用（ライトのクロマへ）
      savedEl.appendChild(sw); };
    mk(cRED,false,t('cp.note1','ノーツ①')); mk(cBLUE,false,t('cp.note2','ノーツ②')); mk(WHITE_HEX,false,t('word.white','白'));   // 先頭固定=ノーツ①②・白（削除不可・ヘルバ様指定 2026-07-13）
    for(const hxc of cpSaved()) mk(hxc,true,t('cp.saved','登録色'));
    place(); }   // 登録色が増えて行が増えても画面内に収める
  // 右クリックはパレット全体で受ける（以前は登録色にしか付いておらず、固定色・余白でブラウザメニューが出ていた＝ヘルバ様報告）
  if(savedEl) savedEl.addEventListener('contextmenu',e2=>{
    e2.preventDefault();                                        // パレット内ではブラウザメニューを出さない
    const sw=e2.target&&e2.target.closest?e2.target.closest('.cpSavedSw'):null;
    if(!sw) return;                                             // 余白＝抑止だけ
    if(!sw.dataset.rm){ stat(t('msg.palFixed','ノーツ①②・白は削除できません（登録した色のみ削除できます）')); return; }
    const hxc=sw.dataset.hex;
    // 確認はアプリ内メニューで出す。ネイティブconfirm()はページ全体をブロックし、環境によっては
    // ダイアログを閉じるまで一切操作を受け付けなくなる（＝「消せない」状態に見える。ヘルバ様報告 2026-07-18）
    ctxEl.classList.add('overPanel');   // カラーピッカー(z-index:120)より手前に出す＝背面に潜らない
    showMenu(e2.clientX, e2.clientY, [
      [tf('cf.delPalColor','{hex} を削除しますか？',{hex:hxc}), ()=>{ setCpSaved(cpSaved().filter(c=>c!==hxc)); renderSaved();
        stat(tf('msg.palRemoved','{hex} をChromaパレットから削除しました',{hex:hxc})); }],
      ['---'],
      [t('word.cancel','キャンセル'), ()=>{}],
    ]); });
  if(curEl) curEl.addEventListener('click',()=>selectTarget(null));   // 現在色チップをクリック=元ターゲット（onCommit先）へ戻す
  if(curEl) curEl.addEventListener('dragstart',e2=>{ e2.dataTransfer.setData('text/plain',curHex()); e2.dataTransfer.effectAllowed='copy'; });   // 現在色を各スウォッチ/パレットへドラッグ（バニラでも有効・ヘルバ様指定 2026-07-14）
  if(curEl&&savedEl){
    savedEl.addEventListener('dragover',e2=>{ e2.preventDefault(); e2.dataTransfer.dropEffect='copy'; savedEl.classList.add('drop'); });
    savedEl.addEventListener('dragleave',()=>savedEl.classList.remove('drop'));
    savedEl.addEventListener('drop',e2=>{ e2.preventDefault(); savedEl.classList.remove('drop'); addSaved(e2.dataTransfer.getData('text/plain')||curHex()); }); }
  // 外クリック / Esc で閉じる（閉じる時に現在色を履歴へ積む）
  const closePanel=()=>{ pn.remove(); removeEventListener('pointerdown',closer,true); _cpTrigger=null; };
  const closer=e2=>{
    if(ctxEl.contains(e2.target)) return;   // パレットから開いた確認メニュー(#ctxmenuはパレット外のDOM)のクリックで閉じない（ヘルバ様報告 2026-07-18）
    if(!pn.contains(e2.target)){
    if(_cpTrigger&&_cpTrigger.contains&&_cpTrigger.contains(e2.target)){ _cpSuppress=performance.now(); _cpSuppressTrig=_cpTrigger; }   // トリガー(スウォッチ)自身のクリックで閉じた＝直後の同トリガー再オープンを抑止
    closePanel(); } };
  setTimeout(()=>addEventListener('pointerdown',closer,true),0);
  pn.addEventListener('keydown',e2=>{ if(e2.key==='Escape') closePanel(); });
  renderAllCols(); renderSaved(); refresh(); updateTargetSel(); place();
}
// ---- マルチライン: 非アクティブの INPUT/OUTPUT/MUSIC（濃灰・選択するまでラインが通らない） ----
let altIns=[], altOuts=[], altSongs=[];          // {uid,nx,ny,w?,...} id='in@uid'/'out@uid'/'song@uid'
let activeUids={in:null,out:null,song:null};     // アクティブラインの由来uid（null=初期ライン）
// 空の基本構成（新規時のデフォルト盤面）
function newDefaultGraph(){
  const wx=60, wy=230;
  sections=[]; extraNodes=[]; graphEdges=[]; cutSet.clear();
  altIns=[]; altOuts=[]; altSongs=[];
  activeUids={in:null,out:null,song:null};
  // 既定のシートは作らない（シートはNLEの右クリックで作成）。notes/lightsはin→out直結で配置ガードを通す
  graphIO={in:{nx:wx,ny:wy},out:{nx:wx+1020,ny:wy-80}};
  songNode={nx:wx+250,ny:wy+130,name:'',offset:0}; songDeleted=false;
  const inf=createExtra('info',wx+560,wy-170);
  const cov=createExtra('cover',wx+560,wy+120);
  graphEdges.push(
    {fromId:'in',toId:'out',sig:'notes'},
    {fromId:'in',toId:'out',sig:'lights'},
    {fromId:'in',toId:'song',sig:'audio'},{fromId:'song',toId:'out',sig:'audio'},
    {fromId:inf.id,toId:'out',sig:'info'},{fromId:cov.id,toId:'out',sig:'cover'});
  edgesInited=true;
  metaDirty=false;
}
let songDeleted=false;   // MUSICノードを意図的に消した（ensureGraphIOの自動復活を止める）
const OUT_DIFFS=['Easy','Normal','Hard','Expert','ExpertPlus'];
const _coverImgs=new Map();   // coverノードid → {key,bmp} プレビュー用ImageBitmap
const _coverHid=new WeakMap(); let _coverHidSeq=0;   // handle → 通し番号（同じファイル名の別画像に替えても読み直すため）
async function loadCoverPreview(n){
  if(n.handle&&!_coverHid.has(n.handle)) _coverHid.set(n.handle,++_coverHidSeq);
  const key=n.handle?('h:'+_coverHid.get(n.handle)+':'+n.name):('f:'+(n.name||'').toLowerCase());
  const c=_coverImgs.get(n.id);
  if(c&&c.key===key) return;
  const mark={key,bmp:(c&&c.bmp)||null};
  _coverImgs.set(n.id,mark);   // 先にkeyを立てて多重ロード防止
  let file=null;
  try{ if(n.handle) file=await n.handle.getFile(); }catch(e){}
  let bmp=null;
  if(file){ try{ bmp=await createImageBitmap(file); }catch(e){} }
  // 読込中に別の画像へ替わった・開く/新規で控えごと消えた（resetCoverState）＝古い結果で上書きしない。
  // 以前は key だけで比べ、消えた後（控えが無い）は前のプロジェクトの画像を入れ直していた
  if(_coverImgs.get(n.id)!==mark){ if(bmp&&bmp.close) try{ bmp.close(); }catch(_){} return; }
  _coverImgs.set(n.id,{key,bmp});
  if(String(n.id).startsWith('ig:')) refreshInfoCards();   // INFOのカードは読込完了で描き直す（読込中は前の画像のまま＝ここで追いつかせる）
}
let outDirHandle=null;   // 書き出し先（セッション中のみ。名前はgraphIO.outに保存）
// ---- ネイティブ(pywebview)のフォルダ/ファイルを FileSystemHandle 互換の薄い代役で包む ----
// 書き出しが使うのは getDirectoryHandle / getFileHandle / createWritable / getFile だけなので、
// 同じ形で実装すれば書き出し側は無改修。実体はapp.pyのApi.fs_*（絶対パスで直接読み書き）。
// ブラウザのハンドルと違いセッションをまたいで失効しないので、パスをプロジェクトに保存して自動接続できる。
const nativeApi=()=>(window.pywebview&&window.pywebview.api&&window.pywebview.api.fs_write&&window.pywebview.api.pick_folder)?window.pywebview.api:null;
const _pathBase=p=>String(p).split(/[\\/]/).filter(Boolean).pop()||String(p);
function mkNativeFile(path){
  return { kind:'file', name:_pathBase(path), nativePath:path,
    async getFile(){ const j=await nativeApi().read_song_file(path);   // 汎用の読み出し（名前は曲用だが中身はただのファイル読込）
      if(!j||!j.ok) throw new Error((j&&j.error)||'read-failed');
      return new File([b64ToBuf(j.data)],j.name,{lastModified:(j.mtime||0)*1000}); },
    async createWritable(){ const parts=[];
      return { async write(d){ parts.push(d); },
        async close(){ const u=await blobToDataURL(new Blob(parts));
          const j=await nativeApi().fs_write(path,u.slice(u.indexOf(',')+1));
          if(!j||!j.ok) throw new Error((j&&j.error)||'write-failed'); } }; } };
}
function mkNativeDir(path){
  return { kind:'directory', name:_pathBase(path), nativePath:path,
    async getDirectoryHandle(n,o){ const j=await nativeApi().fs_subdir(path,n,!!(o&&o.create));
      if(!j||!j.ok) throw new Error((j&&j.error)||'not-found'); return mkNativeDir(j.path); },
    async getFileHandle(n,o){ const j=await nativeApi().fs_file(path,n,!!(o&&o.create));
      if(!j||!j.ok) throw new Error((j&&j.error)||'not-found'); return mkNativeFile(j.path); } };
}
async function pickCoverImage(startPath){   // →{fh,path}|null。ネイティブがあれば実パス付き、無ければ従来のブラウザピッカー
  const api=nativeApi();
  if(api){ let p=null; try{ p=await api.pick_image_file(startPath||''); }catch(e){} return p?{fh:mkNativeFile(p),path:p}:null; }
  let fh=null;
  try{ [fh]=await showOpenFilePicker({id:'nlm-cover',types:[{description:t('fp.cover','カバー画像'),accept:{'image/*':['.png','.jpg','.jpeg','.webp','.gif','.bmp']}}]}); }catch(e){}
  return fh?{fh,path:''}:null;
}
async function pickOutFolder(){
  const api=nativeApi();
  if(api){   // 保存済みパスを開始位置に渡す＝ダイアログは「今の出力先」で開く（旧: ブラウザが覚えた古い場所で開いていた）
    _pickOpen='outdir'; let path=null;
    try{ path=await api.pick_folder((graphIO&&graphIO.out&&graphIO.out.outDirPath)||''); }catch(e){}
    _pickOpen=null; if(!path) return;
    outDirHandle=mkNativeDir(path);
    if(graphIO&&graphIO.out){ graphIO.out.outDirName=outDirHandle.name; graphIO.out.outDirPath=path; }
    metaDirty=true; stat(tf('msg.exportDest','書き出し先: {name}',{name:outDirHandle.name})); return;
  }
  let h;
  _pickOpen='outdir';
  try{ h=await showDirectoryPicker({mode:'readwrite',id:'nlm-outdir'}); }catch(e){ _pickOpen=null; return; }   // id指定でブラウザに前回の場所を覚えさせる（階層ズレ対策）
  _pickOpen=null;
  outDirHandle=h;
  if(graphIO&&graphIO.out){ graphIO.out.outDirName=h.name; graphIO.out.outDirPath=''; }
  metaDirty=true; stat(tf('msg.exportDest','書き出し先: {name}',{name:h.name}));
}
// ノード上のその場テキスト入力（prompt()の代わり。Enter=確定 / Esc=取消 / 外クリック=確定）
function ndInlineEdit(rect,val,onCommit,numeric,anchor){
  const r=(anchor||ndcv).getBoundingClientRect();
  const inp=document.createElement('input');
  inp.type='text'; inp.value=val??'';
  Object.assign(inp.style,{position:'fixed',left:(r.left+rect.x)+'px',top:(r.top+rect.y)+'px',
    width:Math.max(60,rect.w)+'px',height:Math.max(16,rect.h)+'px',zIndex:'99',
    background:'#1f1f1f',color:'#eee',border:'1px solid #8160e3',borderRadius:'5px',   // INFO入力欄と同じ様式（フォーカス紫）
    font:`${Math.max(11,Math.round(rect.h*0.55))}px ${FONT}`,padding:'0 6px',boxSizing:'border-box',outline:'none'});
  let done=false;
  // pointerdownの処理中にfocusすると直後のデフォルト動作でblurされて一瞬で消えるため、イベント完了後に出す
  setTimeout(()=>{ if(!done){ document.body.appendChild(inp); inp.focus(); inp.select(); } },0);
  const fin=commit=>{ if(done) return; done=true; const v=inp.value; inp.remove();
    if(!commit) return;
    if(numeric){ const n2=parseFloat(v); if(isFinite(n2)) onCommit(n2); }
    else onCommit(v); };
  inp.addEventListener('keydown',ev=>{ ev.stopPropagation();
    if(ev.key==='Enter') fin(true); else if(ev.key==='Escape') fin(false); });
  inp.addEventListener('blur',()=>fin(true));
}
function setBPMv(v){
  if(!isFinite(v)||v<=0) return;
  BPM=Math.round(v*100)/100; refreshJdInfo();
  if(infoBase){ infoBase._beatsPerMinute=BPM; infoDirty=true; applyInfoChain(); }
  offset=beatToTimeTM(cur);
  if(playing) pause();
  if(audioBuf) buildWaveData();
  metaDirty=true; stat(tf('msg.bpmSet','BPM = {bpm}',{bpm:BPM}));
}
// ---- BPM推定（オンセット包絡の自己相関 + コムフィルタ追い込み） ----
// t0/t1（生音声の秒。省略時は曲全体）を指定すると、その区間だけを対象にテンポを推定する（テンポパート機能の自動判定用）。
function estimateBPM(t0,t1){
  const sr=audioBuf.sampleRate, hop=256, chFull=audioBuf.getChannelData(0);
  const i0=Math.max(0,Math.floor((t0||0)*sr)), i1=Math.min(chFull.length,(t1!=null)?Math.ceil(t1*sr):chFull.length);
  const ch=chFull.subarray(i0,Math.max(i0+1,i1));
  const N=Math.floor(ch.length/hop), fps=sr/hop;
  const minSec=(t0||t1!=null)?6:10;   // 区間指定時（テンポパート）は短めの部分でも判定できるよう下限を緩める
  if(N<fps*minSec) throw new Error(tf('msg.bpmTooShort','区間が短すぎます（{sec}秒以上必要）',{sec:String(minSec)}));
  // フレームエネルギー: 低域（キック強調・160Hzローパス）+ 全帯域
  const eLP=new Float32Array(N), eF=new Float32Array(N);
  let lp=0; const a=1-Math.exp(-2*Math.PI*160/sr);
  for(let i=0;i<N;i++){ let sL=0,sF=0; const o=i*hop;
    for(let j=0;j<hop;j++){ const x=ch[o+j]||0; lp+=a*(x-lp); sL+=lp*lp; sF+=x*x; }
    eLP[i]=sL; eF[i]=sF; }
  // オンセット強度 = エネルギー増分の半波整流（低域を2倍重み）
  const env=new Float32Array(N);
  for(let i=1;i<N;i++) env[i]=Math.max(0,eLP[i]-eLP[i-1])*2+Math.max(0,eF[i]-eF[i-1]);
  let mean=0; for(let i=0;i<N;i++) mean+=env[i]; mean/=N;
  // コムスコア: 周期P間隔でパルスを立て、乗った位置の平均オンセット強度（位相8通りの最大）
  const comb=(bpm,i0,i1)=>{ const P=fps*60/bpm; let best=0;
    for(let ph=0;ph<8;ph++){ let s2=0,c=0;
      for(let t=i0+P*ph/8;t<i1;t+=P){ s2+=env[t|0]; c++; }
      if(c>4){ const v=s2/c; if(v>best)best=v; } }
    return best; };
  // 粗探索: 自己相関（55〜220BPM・項数正規化）
  const minL=Math.floor(fps*60/220), maxL=Math.min(N-1,Math.ceil(fps*60/55));
  let bestL=minL, bestA=-1;
  for(let L=minL;L<=maxL;L++){ let s2=0;
    for(let i=L;i<N;i++) s2+=env[i]*env[i-L];
    s2/=(N-L); if(s2>bestA){ bestA=s2; bestL=L; } }
  const coarse=60*fps/bestL;
  // 候補（半分/倍/付点系も含む）を±1.2の範囲で0.01刻みに追い込み
  const seen=new Set(), cands=[];
  for(const b0 of [coarse,coarse*2,coarse/2,coarse*4/3,coarse*3/2]){
    if(b0<55||b0>220) continue;
    let bb=b0, bv=-1;
    for(let b=b0-1.2;b<=b0+1.201;b+=0.01){
      const v=comb(b,0,N)*(b>=90&&b<=180?1.06:1);   // 同点なら常識的レンジを優先
      if(v>bv){ bv=v; bb=b; } }
    bb=Math.abs(bb-Math.round(bb))<=0.03?Math.round(bb):Math.round(bb*100)/100;
    const key=Math.round(bb*10);
    if(seen.has(key)) continue; seen.add(key);
    cands.push({bpm:bb,score:bv});
  }
  cands.sort((p2,q)=>q.score-p2.score);
  // 一致度: 拍位置の平均強度が全体平均の何倍か → %化
  const top=cands.slice(0,3).map(c=>({bpm:c.bpm,
    conf:Math.max(5,Math.min(99,Math.round(100*(1-mean/Math.max(c.score,1e-12)))))}));
  // テンポ揺れ検出: 前半と後半で最良BPMが割れるか
  const half=(i0,i1)=>{ let bb=top[0].bpm, bv=-1;
    for(let b=top[0].bpm-0.6;b<=top[0].bpm+0.601;b+=0.02){
      const v=comb(b,i0,i1); if(v>bv){ bv=v; bb=b; } }
    return bb; };
  const drift=Math.abs(half(0,N>>1)-half(N>>1,N))>0.25;
  return {cands:top,drift};
}
function runBpmEstimate(e){
  if(!audioBuf){ showErr('先に曲を読み込んでください'); return; }
  stat('BPMを解析しています…');
  setTimeout(()=>{
    let r; try{ r=estimateBPM(); }catch(err){ showErr(tf('msg.bpmAnalyzeFail','BPM解析に失敗: {err}',{err:err.message})); return; }
    const items=r.cands.map(c=>[tf('ctx.bpmSetCand','BPM {bpm} に設定（一致度 {conf}%）',{bpm:c.bpm.toFixed(2),conf:c.conf}),()=>setBPMv(c.bpm)]);
    if(r.drift) items.unshift([t('ctx.bpmDrift','⚠ テンポが一定でない曲の可能性があります'),()=>{}]);
    showMenu(e.clientX,e.clientY,items);
    stat('BPM候補を表示しました（採用するものを選んでください）');
  },30);
}
let songNode=null;        // {nx,ny,name} 音源はこのノードが所有（オレンジ専用ルート）
function ensureGraphIO(){
  if(!(graphIO&&graphIO.in&&graphIO.out)){
    const ordered=[...sections].sort((a,b)=>a.beat-b.beat);
    const f=ordered[0]||{nx:60,ny:80}, l=ordered[ordered.length-1]||f;
    graphIO={in:{nx:f.nx-IOW-70,ny:f.ny-10}, out:{nx:l.nx+ND_W+70,ny:l.ny-10}};
  }
  if(!songNode&&!songDeleted){
    songNode={nx:(graphIO.in.nx+graphIO.out.nx)/2, ny:Math.max(graphIO.in.ny,graphIO.out.ny)+170, name:''};
  }
}
// プロジェクト無し（applyProject(null)。今は画面からは通らず、テストが新規の代わりに使う）の基本構成（INPUT / Song / MUSIC / INFO / COVER / OUTPUT）
function buildDefaultGraph(){
  const ordered=[...sections].sort((a,b)=>a.beat-b.beat);
  ordered.forEach((s2,i)=>{ s2.nx=300+i*(ND_W+60); s2.ny=90; });
  const outX=Math.max(700,300+ordered.length*(ND_W+60)+140);
  graphIO={in:{nx:40,ny:200},out:{nx:outX,ny:170}};
  songNode={nx:300,ny:330,name:''};
  extraNodes=[]; graphEdges=[]; edgesInited=false;
  const inf=createExtra('info',outX-ENW-120,10);       // info.datの内容はcreateExtraが取り込む
  const cov=createExtra('cover',outX-ENW-120,350);
  if(infoBase&&infoBase._coverImageFilename) cov.name=infoBase._coverImageFilename;
  graphEdges.push({fromId:inf.id,toId:'out',sig:'info'},{fromId:cov.id,toId:'out',sig:'cover'});
}
// 音源ファイルを開く（主要な音楽形式に対応）
function b64ToBuf(b64){ const bin=atob(b64); const a=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++) a[i]=bin.charCodeAt(i); return a.buffer; }
// デコード後の共通後処理（ネイティブパス経由/ブラウザピッカー経由どちらからも呼ぶ）
// still がある時: プロジェクトを開いた時の自動読込（同じ音源）＝保存したMusicの配置（分割・トリム）と再生位置を残す。
// 以前は常に消していて、Musicを分割・トリムして保存したプロジェクトを開き直すと1本に戻っていた。ファイルを選び直す時は別の曲かもしれないので消す
/** still()＝読み終わった時に、まだ要るか（待っている間に別のプロジェクトを開いた・Music を消した・別の曲を入れた後なら入れない・2026-12-17）。→ 入れたか */
async function applyLoadedSong(buf,name,still=null){
  if(playing) pause();
  const ab=await actx.decodeAudioData(buf);
  if(still&&!still()) return false;
  const put=()=>{ audioBuf=ab; songDur=audioBuf.duration; buildWaveData();
    document.getElementById('tbgTime').style.display='';
    if(!still){ cur=0; offset=0; musicSegs=null; musicSelSet=new Set(); }
    songDeleted=false; ensureGraphIO(); if(songNode) songNode.name=name; metaDirty=true; };
  if(still) lateSync(put); else put();
  return true;
}
// 曲を取り込んだ時の「曲を解析しますか？」（2026-10-20・画面と出す条件は js/analysis/song-analysis.js の songLoaded）。
// 呼ぶのは利用者の操作で新しく曲を取り込んだ時だけ: 音楽ファイルを読み込む（openSongFile/openSongFileNative）・MEDIA から Music へ（loadSongFromItem）・
// 曲データを読み込む（bulkLoadSongData の最後）。プロジェクトを開いた時の自動読込（tryAutoLoadSongNative）・
// 再接続（restoreLineAssets・下の songReconnect）・ドラッグ中の波形の先読み（prepareMediaWave）では呼ばない
function anaAfterLoad(){ if(songAna) songAna.songLoaded(); }
/** 取り込む前に: 音源が読めていないプロジェクトへ、保存してある曲と同じ名前の音源を選び直した＝再接続（解析するかは聞かない） */
function songReconnect(name){ return !audioBuf&&!songDeleted&&!!(songNode&&songNode.name)&&songNode.name===name; }
// pywebviewのネイティブダイアログ経由: 実パスをsongNode.nativePathへ保存＝次回はダイアログ無しで自動読込できる
async function openSongFileNative(){
  let path; try{ path=await window.pywebview.api.pick_song_file(); }catch(e){ path=null; }
  if(!path) return;
  try{
    const j=await window.pywebview.api.read_song_file(path);
    if(!j||!j.ok) throw new Error((j&&j.error)||'read failed');
    const re=songReconnect(j.name);
    await applyLoadedSong(b64ToBuf(j.data),j.name);
    if(songNode){ songNode.nativePath=path; songNode.handle=null; }
    showOk(tf('msg.loadedAudio','音源を読み込みました: {name}（{dur}秒）',{name:j.name,dur:songDur.toFixed(1)}));
    if(!re) anaAfterLoad();
  }catch(err){ showErr(tf('msg.loadAudioFail','音源の読込に失敗: {err}',{err})); }
}
async function openSongFile(){
  if(window.pywebview&&window.pywebview.api&&window.pywebview.api.pick_song_file) return openSongFileNative();
  let fh;
  _pickOpen='song';
  try{ [fh]=await showOpenFilePicker({types:[{description:t('fp.audio','音源ファイル'),
    accept:{'audio/*':['.egg','.ogg','.oga','.opus','.mp3','.m4a','.aac','.wav','.flac','.weba','.webm']}}]}); }
  catch(e){ _pickOpen=null; return; }
  _pickOpen=null;
  try{
    const f=await fh.getFile();
    const re=songReconnect(f.name);
    await applyLoadedSong(await f.arrayBuffer(),f.name);
    if(songNode){ songNode.handle=fh; songNode.nativePath=''; }
    showOk(tf('msg.loadedAudio','音源を読み込みました: {name}（{dur}秒）',{name:f.name,dur:songDur.toFixed(1)}));
    if(!re) anaAfterLoad();
  }catch(err){ showErr(tf('msg.loadAudioFail','音源の読込に失敗: {err}',{err})); }
}
// 右下表示用のジャケット（OUTPUTへ配線中のCOVERノードのhandle。無ければ出さない）
let _coverURL=null, _coverKey='', _coverSeq=0;   // _coverKey=null は「表示を決め直す」（applyInfoGraph・開く/新規の前の resetCoverState）
async function updateCoverThumb(){
  const img=document.getElementById('siCover');
  const covN=extraNodes.find(x=>x.kind==='cover'
    &&graphEdges.some(e2=>e2.sig==='cover'&&e2.fromId===x.id&&e2.toId==='out'));   // OUTPUTへ配線中のみ有効
  const fname=covN?(covN.name||''):'';
  if(covN&&covN.handle&&!_coverHid.has(covN.handle)) _coverHid.set(covN.handle,++_coverHidSeq);
  const key=covN?(covN.handle?'h:'+_coverHid.get(covN.handle)+':'+covN.name:'f:'+fname):'';   // 画像の参照ごとに別のキー（同じファイル名の別の画像でも読み直す）
  if(key===_coverKey) return;
  _coverKey=key; const seq=++_coverSeq;
  let file=null;
  try{ if(covN&&covN.handle) file=await covN.handle.getFile(); }catch(e){}
  // 読んでいる間に表示する画像が替わった（別のプロジェクトを開いた等）＝古い結果で上書きしない（2026-10-27。前のプロジェクトの画像の読み込みが
  // 後から終わり、開いたプロジェクトの右下に前の画像が残っていた）
  if(seq!==_coverSeq) return;
  if(_coverURL){ URL.revokeObjectURL(_coverURL); _coverURL=null; }
  if(file){ _coverURL=URL.createObjectURL(file); img.src=_coverURL; img.style.display=''; }
  else { img.removeAttribute('src'); img.style.display='none'; }
}
ndcv.addEventListener('contextmenu',e=>{ e.preventDefault();
  if(layerPaste){ cancelLayerPaste(); return; }   // ゴースト追従中の右クリック=取消（メニューは出さない）
  const r=ndcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  if(sy>=LRULER-MKRH-TPRH&&sy<LRULER-MKRH){              // テンポパート帯: 右クリック=追加/自動判定/手入力/削除
    const hit=_tpRects.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h);
    if(hit){ const p=tempoParts[hit.i];
      showMenu(e.clientX,e.clientY,[
        [t('ctx.tempoPartDetect','🎯 自動判定'),()=>autoDetectTempoPart(hit.i)],
        [t('ctx.tempoPartManual','BPMを手入力…'),()=>{ const v=prompt('BPM',String(p.bpm)); const n=parseFloat(v);
          if(isFinite(n)&&n>0) setTempoPartBpm(hit.i,n); }],
        [t('ctx.tempoPartDel','テンポパートを削除'),()=>delTempoPart(hit.i)],
      ]); }
    else showMenu(e.clientX,e.clientY,[
      [t('ctx.tempoPartAddHere','＋ ここにテンポパートを追加'),()=>addTempoPartAt(lXToBeat(sx))],
      [t('ctx.tempoPartAddSec','＋ 秒で指定…'),()=>{ const sec=parseFloat(prompt(t('ctx.tempoPartSecPrompt','曲の頭からの秒数'))); if(isFinite(sec)&&sec>=0) addTempoPartAtSec(sec); }],
    ]);
    return; }
  if(sy>=LRULER-MKRH&&sy<LRULER){                        // マーカー帯: 右クリック=名前変更/削除
    const hit=_mkRects.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h)
      ||(()=>{ let best=null,bd=8;                       // ラベル外でも◆/ライン付近8pxなら拾う
        for(let i2=0;i2<markers.length;i2++){ const d=Math.abs(lBeatToX(markers[i2].beat)-sx); if(d<bd){ bd=d; best={i:i2}; } } return best; })();
    if(hit){ const mk=markers[hit.i];
      showMenu(e.clientX,e.clientY,[
        [t('ctx.rename','名前を変更…'),()=>{ const r2=_mkRects.find(q=>q.i===hit.i)||{x:sx,y:LRULER-MKRH+1,w:60};
          ndInlineEdit({x:r2.x-2,y:r2.y,w:Math.max(90,(r2.w||60)+24),h:MKRH-2},mk.name,v=>{ v=(v||'').trim();
            if(v&&v!==mk.name){ snapshot('node'); mk.name=v; metaDirty=true; stat(tf('msg.markerName','マーカー名: {name}',{name:v})); } },false,ndcv); }],
        [t('ctx.mkToPrev','▶ 試聴の開始に転送'),()=>{ const sec=audioPosAtBeat(mk.beat);   // マーカー拍→元の音源の秒を、アクティブ書き出しの試聴ノードの開始へ
          if(sec==null){ showErr(t('msg.mkToPrevNoAudio','このマーカーの位置には音源がありません')); return; }
          infoSnapshot(); setConnectedPrev(sec,null);
          stat(tf('msg.mkToPrev','試聴の開始を {sec}秒 に設定しました（マーカー「{name}」）',{sec,name:mk.name})); }],
        [t('ctx.delMarker','マーカーを削除'),()=>{ snapshot('node'); markers.splice(hit.i,1); metaDirty=true; stat('マーカーを削除しました'); }],
      ]); }
    return; }
  if(sx<LGUT&&sy>=LRULER){   // 溝: レーンの追加/削除（下=1固定・増減は一番上のレーン。各グループ最大LANE_MAX本）
    const la=laneAtY(sy), grpName=la.lk==='n'?t('word.notes','ノーツ'):t('word.light','ライト');
    showMenu(e.clientX,e.clientY,[
      ...markerMenuTop(),
      [tf('ctx.laneAdd','＋ {grp}レーンを追加（一番上に）',{grp:grpName}),()=>{
        if(laneCountOf(la.lk)>=LANE_MAX){ showErr(tf('msg.laneMax','{grp}レーンは最大{max}本です',{grp:grpName,max:LANE_MAX})); return; }
        flushFlatEdits(); snapshot('diffs'); if(la.lk==='n') notesLanes++; else lightLanes++;   // 全難易度のクリップがずれる＝全難易度の履歴（'node' だと Undo で他の難易度のクリップが1段ずれたまま残った）
        laneShiftAll(la.lk,1);   // 既存クリップは番号維持のまま1段下がる（=下1固定・上に空きレーン）
        metaDirty=true; stat(tf('msg.laneAdded','{grp}レーンを追加しました（{n}本）',{grp:grpName,n:laneCountOf(la.lk)})); }],
      [tf('ctx.laneDel','－ {grp}レーンを削除（一番上・空のみ）',{grp:grpName}),()=>{
        const N=laneCountOf(la.lk); if(N<=1){ showErr('レーンは最低1本必要です'); return; }
        if(sections.some(s2=>secLk(s2)===la.lk&&(s2.track||0)===0)){ showErr('一番上のレーンにクリップがあるため削除できません'); return; }
        { const curK=(currentDiffName||'').toLowerCase(); let hit=null;   // レーン数は全難易度共通なので他難易度の一番上も確認
          for(const k in projDiffs){ if(k===curK) continue; const st=projDiffs[k];
            if(st&&(st.sections||[]).some(s2=>secLk(s2)===la.lk&&(s2.track||0)===0)){ hit=st.name||k; break; } }
          if(hit){ showErr(tf('msg.laneTopOtherDiff','一番上のレーンに他の難易度（{diff}）のクリップがあるため削除できません',{diff:dispDiff(String(hit).replace(/Standard\.dat$/i,''))})); return; } }
        flushFlatEdits(); snapshot('diffs'); if(la.lk==='n') notesLanes--; else lightLanes--;   // 追加と同じく全難易度の履歴
        laneShiftAll(la.lk,-1);
        setScr(la.lk,scrOf(la.lk)); metaDirty=true;
        stat(tf('msg.laneDeleted','{grp}レーンを削除しました（{n}本）',{grp:grpName,n:laneCountOf(la.lk)})); }],
    ]); return; }
  if(sx<LGUT||sy<LRULER) return;
  const s=clipAtLayer(sx,sy);
  if(s){                                                   // クリップ上: ラベル変更 / 色変更 / 削除
    showMenu(e.clientX,e.clientY,[
      [t('ctx.editLabel','ラベルを変更…'),()=>{ const x=lBeatToX(s.beat||0), w=(s.len||4)*lPPB(), y=laneY(secLk(s),s.track||0)+4;   // ダブルクリックの改名と同じ位置（以前はノーツのレーン前提の計算で、ライトのクリップだとノーツのレーンに出ていた）
        const gx=Math.max(LGUT,x);
        ndInlineEdit({x:gx+2,y,w:Math.min(x+w,ndW)-gx-4,h:16},s.label||'',nm=>{
          if(nm.trim()){ clipHist(s); if(!s.gid) s.gid='g'+(++_nid); const r0=clipRef(s);
            s.label=nm.trim(); linkCopyProps(s); metaDirty=true; } }); }],
      [t('ctx.editColor','色を変更…'),()=>{ ndColorEdit(stripColOf(s),hex=>{ clipHist(s); if(!s.gid) s.gid='g'+(++_nid);
          s.colHex=hex; linkCopyProps(s); metaDirty=true; },{x:sx,y:sy,h:0}); }],   // ヘッダーの色スウォッチと同じピッカー
      ['---'],
      ...linkClipMenu(s),   // リンク（リンクする・解除・親へジャンプ・これを親にする・他の難易度とリンク）
      [t('ctx.mirrorClip','左右反転'),()=>mirrorClip(s)],   // クリップの中身を左右ミラー＋色反転
      ['---'],
      [t('ctx.cutByMarkers','マーカーでカット'),()=>cutClipAtMarkers(s)],   // クリップ内の全マーカー拍で分割
      ['---'],
      [tf('ctx.saveAsset','📦 アセットへ保存（{type}）',{type:secLk(s)==='l'?'LIGHT':'NOTES'}),()=>saveClipToAsset(s)],   // クリップを .nlmclip 部品として保存
      [t('ctx.delClip','クリップを削除'),()=>{ const tx=linkTxBegin(); layerSel=new Set([s.id]); deleteLayerSel(tx); }],   // tx: 次の親の画面のキャンセルで、選択も右クリックの前へ戻す
    ]);
  } else {                                                 // 空き: その位置に空のシートを作成（レーン種のクリップになる）
    const beat=Math.max(0,snapV(lXToBeat(sx))), la=laneAtY(sy);
    showMenu(e.clientX,e.clientY,[
      ...markerMenuTop(),
      [tf('ctx.newEmptyClip','＋ 空のクリップを作成（{lane}・拍 {beat}）',{lane:laneLabel(la.lk,la.gi),beat}),()=>{
        if(laneOverlaps(beat,16,la.lk,la.gi)){ showErr('この位置は既存クリップと重なります（同じレーン内では重ねられません）'); return; }
        snapshot('node');
        const sec={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat,track:la.gi,lk:la.lk,col:pickStripCol(),label:'Sheet',len:16,kind:'sheet',content:{}};
        sections.push(sec);
        relinkDiffEdges(); layerSel=new Set([sec.id]);
        compileLayersToFlat(); metaDirty=true; stat('空のクリップを作成しました'); }],
      ...(layerClipboard&&layerClipboard.items.length?[[tf('ctx.linkPaste','🔗 リンクして貼り付け（{key}）',{key:comboStr(effBind('nleLinkPaste'))}),()=>startLayerPaste(true)]]:[]),
    ]);
  }
});
/** クリップの右クリックのリンクの項目（最後に区切り線） */
function linkClipMenu(s){
  const sel=layerSel.has(s.id)?sections.filter(x=>layerSel.has(x.id)&&x.kind!=='null'):[s];
  const its=[];
  if(sel.length>=2) its.push([tf('ctx.link','🔗 リンクする（{key}）',{key:comboStr(effBind('nleLink'))}),()=>linkSelected()]);
  if(s.link){
    if(linkIsKid(s)){ its.push([t('ctx.linkJump','親へジャンプ'),()=>linkJumpParent(s)]);
      its.push([t('ctx.linkMakeParent','これを親にする'),()=>linkMakeParent(s)]); }
    const lst=sel.filter(x=>x.link);
    its.push([lst.length>1?tf('ctx.unlinkN','リンクを解除（{n}個）',{n:lst.length}):t('ctx.unlink','リンクを解除'),()=>linkUnlink(lst.includes(s)?lst:[s])]); }
  its.push([t('ctx.linkDiffs','🔗 他の難易度の同じ位置のクリップとリンク…'),()=>linkOtherDiffs(s)]);
  its.push(['---']);
  return its; }

// ============ フェーズ1: レイヤービュー（NLEタイムライン・表示/ナビのみ・非破壊） ============
const LGUT=TLGUT, MKRH=16, TPRH=14, LRULER=22+MKRH+TPRH, LANE_MAX=10, LDIV=3;   // MKRH=マーカー帯・TPRH=テンポパート帯。LDIV=グループ間の継ぎ目(Notes/Light・Light/Music共通)
// レーンの既定の本数（新規作成・プロジェクト無しで開いた時。2026-10-20）: ノーツ1本・ライト3本。ノーツは解析からクリップを作る・自動で足す時に
// 一番上へ増えるので少なく始める（以前は環境設定のレーン構成＝計6の 3:3 で、増やすと初期の高さでは見えなくなった）。
// ノーツの本数だけ環境設定「ノーツのレーンの本数」(bsnm_noteLanes)で変えられる。旧設定の bsnm_laneratio（計6の比率）は読まない＝初期値の3が残る人も1本から
const LANE_DEF_L=3, LANE_OLD_N=3, LANE_OLD_L=3;   // LANE_OLD_*＝レーン数の記録が無い古いファイル（当時の既定）
function laneDefN(){ try{ const n=parseInt(localStorage.getItem('bsnm_noteLanes')); if(n>=1&&n<=5) return n; }catch(e){} return 1; }
let notesLanes=laneDefN(), lightLanes=LANE_DEF_L;   // 上=NOTESグループ／下=LIGHTグループ（各1〜LANE_MAX本・全難易度で共通・プロジェクト保存）
let laneScrN=0, laneScrL=0;       // グループごとの縦スクロール（Notes/Lightは別もの・Musicはスクロールなし）
function laneCount(){ return notesLanes+lightLanes; }
function secLk(s){ return s&&s.lk==='l'?'l':'n'; }
function laneCountOf(lk){ return lk==='l'?lightLanes:notesLanes; }
function rowOf(lk,gi){ return (lk==='l'?notesLanes:0)+gi; }   // 全レーン通しの行番号（3Dのボックス帯の並び等に使用）
function laneShiftAll(lk,d){   // レーン増減時: 全難易度のクリップ/フラットのレーン位置をずらす（下=1固定・増減は一番上）
  const apply=(secs,flats)=>{ for(const s2 of (secs||[])) if(secLk(s2)===lk) s2.track=Math.max(0,(s2.track||0)+d);
    for(const g of flats) if(g[1]===lk) for(const it of (g[0]||[])) it._tr=Math.max(0,(it._tr||0)+d); };
  apply(sections,[[notes,'n'],[bombs,'n'],[walls,'n'],[arcs,'n'],[chains,'n'],[lightEvents,'l']]);
  const curK=(currentDiffName||'').toLowerCase();
  for(const k in projDiffs){ if(k===curK) continue; const st=projDiffs[k]; if(!st) continue;
    apply(st.sections,[[st.notes,'n'],[st.bombs,'n'],[st.walls,'n'],[st.arcs,'n'],[st.chains,'n'],[st.lightEvents,'l']]); }
  layerSoloS.clear(); layerMuteS.clear();   // S/Mはレーン位置キーのため増減でリセット（誤ミュートの防止）
  shiftLocks(lk,d);   // ロックは同じレーン（中身）に付いたままずらす（以前は溝の右クリックでの増減でずれず、ロックが別のレーンへ移っていた）
}
function shiftLocks(lk,d){   // ロック（'n2' 等＝グループ＋レーン位置）を d 段ずらす。0未満（消えたレーン）は外す
  if(!d) return;
  const next=new Set();
  for(const key of layerLockS){ if(key[0]!==lk){ next.add(key); continue; } const tr=+key.slice(1)+d; if(tr>=0) next.add(lk+tr); }
  layerLockS.clear(); for(const k of next) layerLockS.add(k);
  if(lk==='n'&&editOnlyTr!=null){ const tr=editOnlyTr+d; editOnlyTr=tr>=0?tr:null; }   // 単独編集もロックと同じく同じレーン（中身）に付いたままずらす
}
// レーンの高さと各グループの表示窓（2026-10-20〜ノーツとライトで最低の高さが違う）。
// 最低の高さ: ライト＝34px（溝は1段＝名前・L/S/M）、ノーツ＝45px（溝の2段目に単独編集の帯が入る高さ＝EO_GUT の y+h+pb）。
// 合計6本以下は隙間なく埋める（同じ高さ）。ノーツがその高さでは最低に届かない時は、ライトを最低（34px）まで縮めた分をノーツへ回して埋める
// （既定の画面 1600×980・ノーツ1本・ライト3本ならノーツ 45px・ライト 42.7px でスクロール無し）。
// それでも入りきらない時・7本以上（6本ぶんの高さ）は各グループの最低の高さでスクロール。表示窓は各グループの全部の高さ（本数×高さ）に比例
// （高さが同じなら以前と同じ＝レーン数に比例。ノーツ3本・ライト3本の 1600×980 ならノーツ 98.5px＝上の2本が見える・ライト 74.5px）。
// 窓は最低でも1本ぶん。継ぎ目は Notes/Light 間と最下部（Light/Music 間）の2本ぶん確保
const LANE_MIN_L=34;
function laneMinOf(lk){ return lk==='l'?LANE_MIN_L:EO_GUT.y+EO_GUT.h+EO_GUT.pb; }
let _laneG=null;   // laneGeom の結果（キャンバスの高さ・レーンの数が同じ間は使い回す＝毎フレーム何度も呼ばれるため）
function laneGeom(){
  const nN=notesLanes, nL=lightLanes;
  if(_laneG&&_laneG.H===ndH&&_laneG.nN===nN&&_laneG.nL===nL) return _laneG;
  const avail=ndH-LRULER-2*LDIV, total=Math.max(1,nN+nL), h0=avail/Math.min(6,total);
  const hN=Math.max(laneMinOf('n'),h0);
  const hL=(total<=6&&hN>h0)?Math.max(LANE_MIN_L,(avail-nN*hN)/Math.max(1,nL)):Math.max(LANE_MIN_L,h0);
  const needN=nN*hN, needL=nL*hL;
  let vN, vL;
  if(needN+needL<=avail+1e-6){ vN=needN; vL=avail-needN; }   // 全部入る（スクロール無し）
  else { vN=avail*needN/(needN+needL); vL=avail-vN;          // 入りきらない: 全部の高さに比例
    if(vN<hN){ vN=hN; vL=Math.max(hL,avail-hN); }            // 窓は最低でも1本ぶん（狭すぎる時は下へはみ出す＝以前と同じ）
    else if(vL<hL){ vL=hL; vN=Math.max(hN,avail-hL); } }
  _laneG={H:ndH,nN,nL,hN,hL,vN,vL};
  return _laneG; }
function laneHt(lk){ const g=laneGeom(); return lk==='l'?g.hL:g.hN; }   // そのグループのレーンの高さ
function laneVP(lk){ const g=laneGeom(); return lk==='l'?g.vL:g.vN; }   // 各グループの表示窓の高さ
function laneTopOf(lk){ return LRULER+(lk==='l'?laneVP('n')+LDIV:0); }
function scrOf(lk){ return lk==='l'?laneScrL:laneScrN; }
function setScr(lk,v){ v=Math.max(0,Math.min(laneMaxScroll(lk),Math.round(v)));
  if(lk==='l') laneScrL=v; else laneScrN=v; }
function laneMaxScroll(lk){ return Math.max(0,Math.ceil(laneCountOf(lk)*laneHt(lk)-laneVP(lk)-1e-6)); }   // 1e-6＝小数の誤差で1pxのスクロールが出ないように
// レーン増減ヘルパー（溝右クリックメニューと設定スライダーで共用）。一番上に追加/一番上の空を削除。
function laneAdd(lk){ if(laneCountOf(lk)>=LANE_MAX) return false;
  if(lk==='n') notesLanes++; else lightLanes++; laneShiftAll(lk,1); return true; }
function laneRemove(lk){ if(laneCountOf(lk)<=1) return false;   // 一番上=空のみ（全難易度で確認）
  if(sections.some(s2=>secLk(s2)===lk&&(s2.track||0)===0)) return false;
  const curK=(currentDiffName||'').toLowerCase();
  for(const k in projDiffs){ if(k===curK) continue; const st=projDiffs[k];
    if(st&&(st.sections||[]).some(s2=>secLk(s2)===lk&&(s2.track||0)===0)) return false; }
  if(lk==='n') notesLanes--; else lightLanes--; laneShiftAll(lk,-1); setScr(lk,scrOf(lk)); return true; }
function setNoteLanes(n){   // 環境設定「ノーツのレーンの本数」: 今のプロジェクトのノーツのレーンを n 本に（一番上で足す／空の一番上を消す）。ライトは変えない
  n=Math.max(1,Math.min(5,n));
  if(notesLanes===n) return;
  flushFlatEdits(); snapshot('diffs');   // レーンの増減は全難易度のクリップがずれる＝全難易度の履歴（'node' だと Undo で他の難易度のクリップが1段ずれたまま残った）
  let ok=true;
  while(ok&&notesLanes<n) ok=laneAdd('n');
  while(ok&&notesLanes>n) ok=laneRemove('n');
  metaDirty=true;
  { const el=document.getElementById('laneRatio'), lv=document.getElementById('laneRatioVal');
    if(el) el.value=notesLanes; if(lv) lv.textContent=String(notesLanes); }
  if(!ok) showErr(t('msg.noteLanesTop','一番上のレーンにクリップがあるため、その本数にできません（空にしてから再度）'));
  else showOk(tf('msg.noteLanes','ノーツのレーン: {n}本',{n:notesLanes})); }
/** 新規作成・ファイル無しで始める時のレーンの数（前のプロジェクトの数・スクロールを持ち越さない） */
function resetLanes(){ notesLanes=laneDefN(); lightLanes=LANE_DEF_L; laneScrN=0; laneScrL=0; }
/** 開く時のレーンの数: 保存した数（古い版で作った3本のプロジェクトも3本）。記録の無いさらに古いファイルは当時の既定（3:3）。
 *  どちらも、使っている段（クリップの track）が全部見える数より少なくはしない。pj=null（プロジェクト無し）は既定。projDiffs は読み込み済みのこと */
function laneCountsOpen(pj){
  if(!pj) return {n:laneDefN(),l:LANE_DEF_L};
  const used={n:0,l:0};
  for(const k in projDiffs){ for(const s of ((projDiffs[k]&&projDiffs[k].sections)||[])){ if(!s||s.kind==='null') continue;
    const tr=+s.track||0; if(tr>=0&&tr<LANE_MAX){ const lk=secLk(s); used[lk]=Math.max(used[lk],Math.floor(tr)+1); } } }
  const fit=(v,old,u)=>{ v=+v; return Math.max(1,Math.min(LANE_MAX,Math.max(u,(Number.isInteger(v)&&v>=1)?v:old))); };
  return {n:fit(pj.notesLanes,LANE_OLD_N,used.n), l:fit(pj.lightLanes,LANE_OLD_L,used.l)}; }
function laneY(lk,gi){ return laneTopOf(lk)-scrOf(lk)+gi*laneHt(lk); }
function laneAtY(y){
  if(y<laneTopOf('l')-LDIV/2){ const yy=y-laneTopOf('n')+laneScrN;
    return {lk:'n',gi:Math.max(0,Math.min(notesLanes-1,Math.floor(yy/laneHt('n'))))}; }
  const yy=y-laneTopOf('l')+laneScrL;
  return {lk:'l',gi:Math.max(0,Math.min(lightLanes-1,Math.floor(yy/laneHt('l'))))}; }
function laneLabel(lk,gi){ return (lk==='l'?'Light ':'Notes ')+(laneCountOf(lk)-gi); }   // 番号は下が1（旧Layer表記と同じ・ヘルバ様指定）
function hueOf(id){ let h=0; const s=String(id); for(let i=0;i<s.length;i++) h=(h*31+s.charCodeAt(i))>>>0; return h%360; }
// クリップ色はBlenderテーマ(DarkPurpleGreen)のstrip_colorパレット。作成時に「最も使われていない色」を割当（s.colに保存）
const STRIP_COLS=['#e2605b','#f1a355','#f1dc55','#7bcc7b','#5db6ea','#8d59da','#c673b8','#7a5441'];
function stripColOf(s){ if(s&&typeof s==='object'){
    if(s.colHex) return s.colHex;   // スウォッチで指定した任意色が最優先
    return STRIP_COLS[((s.col!=null)?s.col:hueOf(s.id)%STRIP_COLS.length)%STRIP_COLS.length]; }   // 旧データ(col無し)はハッシュにフォールバック
  return STRIP_COLS[hueOf(s)%STRIP_COLS.length]; }
function pickStripCol(){   // 現在のタイムラインで使用数が最少の色（連続ドロップで同色が続かない）
  const cnt=new Array(STRIP_COLS.length).fill(0);
  for(const s of sections){ const c=((s.col!=null)?s.col:hueOf(s.id)%STRIP_COLS.length)%STRIP_COLS.length; cnt[c]++; }
  let best=0; for(let i=1;i<cnt.length;i++) if(cnt[i]<cnt[best]) best=i;
  return best; }
function hexA(hex,a){ const n=parseInt(hex.slice(1),16); return `rgba(${(n>>16)&255},${(n>>8)&255},${n&255},${a})`; }
// レイヤービューは下段Musicと同じ時間窓(tlWindow)を共有＝再生で全部連動。pxb/原点は窓から導出
function lPPB(){ return (ndW-LGUT)/tlWindow(cur).span; }
function lBeatToX(b){ const w=tlWindow(cur); return LGUT+(b-w.b0)/w.span*(ndW-LGUT); }
function lXToBeat(x){ const w=tlWindow(cur); return w.b0+(x-LGUT)/(ndW-LGUT)*w.span; }
function layerFit(){ tlSpan=Math.max(32,Math.ceil(tlEnd())); }   // 全長（最後尾ボックス+4拍）にフィット。最低8小節=32拍
// キャンバス用 notes/light アイコン（MEDIAサムネのLIB_CLIP_*_ICOと同じ意匠を縮小描画）
function drawNoteIco(g,x,y,s){ const q=(s-1)/2;   // 赤青4ブロック
  g.fillStyle='#e0355a'; g.fillRect(x,y,q,q); g.fillRect(x+q+1,y+q+1,q,q);
  g.fillStyle='#2f6fe0'; g.fillRect(x+q+1,y,q,q); g.fillRect(x,y+q+1,q,q); }
function drawLightIco(g,x,y,s){ g.fillStyle='#ffd82d';   // 黄の横バー3本
  const h=Math.max(1,Math.round(s*0.2)), gap=(s-3*h)/2;
  g.fillRect(x,y,s,h); g.fillRect(x,y+h+gap,Math.round(s*0.82),h); g.fillRect(x,y+2*(h+gap),Math.round(s*0.6),h); }
function roundRectND(x,y,w,h,r){ if(typeof r==='number') r=[r,r,r,r];
  ndg.beginPath(); ndg.moveTo(x+r[0],y); ndg.lineTo(x+w-r[1],y); ndg.arcTo(x+w,y,x+w,y+r[1],r[1]);
  ndg.lineTo(x+w,y+h-r[2]); ndg.arcTo(x+w,y+h,x+w-r[2],y+h,r[2]); ndg.lineTo(x+r[3],y+h);
  ndg.arcTo(x,y+h,x,y+h-r[3],r[3]); ndg.lineTo(x,y+r[0]); ndg.arcTo(x,y,x+r[0],y,r[0]); ndg.closePath(); }
let _rulerLast=null;   // 最後の描画の目盛りの間引き（開発用窓口 _dbgApp.ruler() のテスト用）
function drawLayers(curV){
  if(curV===undefined) curV=cur;   // 再生中はtickから音声遅延補正済みの拍(curV)が渡る＝下段Music/Notesと完全一致
  if(!ndW) return;
  let _bAt=null; const boostAt=b=>(_bAt||(_bAt=boostLookup()))(b);   // ミニロールのライトの色（Boost の表はライトを描く時だけ・描画1回に1回作る）
  flushFlatEdits();   // 3D(NOTES/LIGHT)の編集をクリップcontentへ確定してから描画＝ミニロールが即追従・他操作でrevertしない
  ndg.clearRect(0,0,ndW,ndH);
  for(const g of ['n','l']){ const laneH=laneHt(g); ndg.save(); ndg.beginPath(); ndg.rect(0,laneTopOf(g),ndW,laneVP(g)); ndg.clip();
    for(let i=0;i<laneCountOf(g);i++){ ndg.fillStyle=i%2?'#191919':'#1d1d1d'; ndg.fillRect(0,laneY(g,i),ndW,laneH);
      if(g==='n'&&i===editOnlyTr){ ndg.fillStyle=EO_TINT; ndg.fillRect(0,laneY(g,i),ndW,laneH); } }   // 単独編集のレーンはうっすら色を付ける
    ndg.restore(); }
  ndg.fillStyle='#1d1d1d'; ndg.fillRect(0,0,ndW,LRULER);   // ルーラー帯（テーマscrubbing back相当。レーンはスクロールでこの下に潜る）
  const _W=tlWindow(curV), PPB=(ndW-LGUT)/_W.span; const b0=Math.floor(_W.b0), b1=Math.ceil(_W.b0+_W.span);
  ndg.fillStyle='#191919'; ndg.fillRect(0,LRULER-MKRH,ndW,MKRH);     // マーカー帯（数字の下＝拍番号に被らない）
  ndg.strokeStyle='#161616'; ndg.lineWidth=1; ndg.beginPath(); ndg.moveTo(0,LRULER-MKRH+0.5); ndg.lineTo(ndW,LRULER-MKRH+0.5); ndg.stroke();
  const bx=b=>LGUT+(b-_W.b0)/_W.span*(ndW-LGUT);   // 描画は全てこの窓基準（curV）で統一
  // テンポパート帯（拍番号の下・マーカー帯の上）: 曲中のBPM変更ポイント。紫系でマーカー(白)と区別
  { const tpT=LRULER-MKRH-TPRH; ndg.fillStyle='#3a2c4a'; ndg.fillRect(0,tpT,ndW,TPRH);
    ndg.strokeStyle='#161616'; ndg.beginPath(); ndg.moveTo(0,tpT+0.5); ndg.lineTo(ndW,tpT+0.5); ndg.stroke();
    _tpRects.length=0;
    for(let pi=0;pi<tempoParts.length;pi++){ const p=tempoParts[pi], x=bx(p.beat); if(x<LGUT-2) continue;
      ndg.fillStyle='#e0b8ff'; ndg.beginPath(); ndg.moveTo(x,tpT); ndg.lineTo(x+4,tpT+TPRH/2); ndg.lineTo(x,tpT+TPRH); ndg.lineTo(x-4,tpT+TPRH/2); ndg.closePath(); ndg.fill();
      const lbl='♩'+Math.round(p.bpm), tw=ndg.measureText(lbl).width;
      ndg.font='9px '+FONT; ndg.textAlign='left'; ndg.textBaseline='middle'; ndg.fillStyle='#faf0ff';
      ndg.fillText(lbl,x+6,tpT+TPRH/2);
      _tpRects.push({i:pi,x:x-4,y:tpT,w:10+ndg.measureText(lbl).width,h:TPRH}); } }
  // 拍の数字と縦の線の間引き（js/nle/timeline-scale.js）: 見えている一番大きい数字の幅から決める＝縮小しても数字が重ならず、線が縞にならない
  ndg.font='10px '+FONT; const numW=ndg.measureText(String(b1)).width, numStep=beatNumStep(PPB,numW), lineStep=beatLineStep(PPB);
  _rulerLast={ppb:PPB,numW,numStep,lineStep,b1};
  if(snap<1&&snap*PPB>=4){   // スナップ分割の細線（3DのsubPool相当。間隔4px未満は省略）
    ndg.strokeStyle='#1e1e1e'; ndg.lineWidth=1;
    const i0=Math.ceil(_W.b0/snap);
    for(let i2=i0;i2*snap<_W.b0+_W.span;i2++){ const b=i2*snap;
      if(Math.abs(b-Math.round(b))<1e-6) continue;   // 整数拍は既存のラインが描く
      const x=bx(b); if(x<LGUT) continue;
      ndg.beginPath(); ndg.moveTo(x,LRULER); ndg.lineTo(x,ndH); ndg.stroke(); } }
  for(let b=b0;b<=b1;b++){ const x=bx(b); if(x<LGUT) continue;
    const bar=(b%4===0); ndg.strokeStyle=bar?'#2e2e2e':'#232323'; ndg.lineWidth=1;
    if(b%lineStep===0){ ndg.beginPath(); ndg.moveTo(x,LRULER); ndg.lineTo(x,ndH); ndg.stroke(); }
    if(b%numStep===0){ ndg.fillStyle=bar?'#8a8a8a':'#6f6f6f'; ndg.font='10px '+FONT; ndg.textAlign='center'; ndg.textBaseline='top'; ndg.fillText(String(b),x,2); } }
  _clipSw.length=0;
  const _lkInfo=linkDrawInfo();   // リンクの 🔗 と数・子の点線・親より長い所の斜線（リンクが無ければ null）
  for(const s of sections){ const lk=secLk(s), t=s.track||0; if(t>=laneCountOf(lk)) continue;   // 同レーンは重ならない設計＝描画順ソート不要（毎フレームの確保+sortを撤廃）
    ndg.save(); ndg.beginPath(); ndg.rect(LGUT,laneTopOf(lk),ndW-LGUT,laneVP(lk)); ndg.clip();   // 自グループの窓の外（スクロールで隠れた分）＋溝(トラックヘッド)には描かない
    ndg.globalAlpha=layerVisible(lk,t)?1:0.22;   // ミュート/ソロ非対象は薄く表示（3D側は非表示のまま）
    const x=bx(s.beat||0), w=(s.len||4)*PPB, y=laneY(lk,t)+4, h=laneHt(lk)-8;
    if(x+w<LGUT||x>ndW){ ndg.restore(); continue; }
    const isNull=s.kind==='null', scol=stripColOf(s), sel=layerSel.has(s.id);
    const lkI=_lkInfo&&s.link?_lkInfo.get(s.link):null, isKid=!!lkI&&linkIsKid(s);
    // Musicボックスと同じインセット描画（+0.5/幅-1）: 枠線が箱の外へはみ出さない=隣接クリップと1pxも重ならない
    ndg.fillStyle=isNull?'#242424':hexA(scol,.14); roundRectND(x+0.5,y+0.5,w-1,h-1,6); ndg.fill();
    ndg.lineWidth=sel?2.4:1.2; ndg.strokeStyle=sel?'#ff8f0d':(isNull?'#4a4a4a':hexA(scol,.8));
    if(isKid) ndg.setLineDash([5,3]);   // リンクの子は点線の枠（打てない）
    ndg.stroke(); ndg.setLineDash([]);
    ndg.fillStyle=isNull?'#333338':hexA(scol,.5); roundRectND(x+0.5,y+0.5,w-1,16,[6,6,0,0]); ndg.fill();
    ndg.save(); roundRectND(x+0.5,y+0.5,w-1,h-1,6); ndg.clip();   // 角丸パスでクリップ（四隅から中身がはみ出さない）
    if(!isNull){                                       // ラベル左の色スウォッチ（クリックでカラーピッカー）
      ndg.fillStyle=scol; ndg.beginPath(); ndg.roundRect(x+4,y+4,18,9,2); ndg.fill();
      ndg.strokeStyle='rgba(0,0,0,.5)'; ndg.lineWidth=1; ndg.stroke();
      _clipSw.push({id:s.id,x:x+3,y:y+3,w:20,h:11}); }
    ndg.fillStyle='#eafff5'; ndg.font='bold 10.5px '+FONT; ndg.textAlign='left'; ndg.textBaseline='middle';
    ndg.fillText(s.label||'Sheet',x+26,y+8);
    if(lkI){ const lw=ndg.measureText(s.label||'Sheet').width;   // ラベルの右: 🔗と数（親で他の難易度に子がいれば「他の難易度にも n」）
      const txt='🔗'+lkI.n+(!isKid&&lkI.other?' '+TL('nle.linkOther','他の難易度にも {n}').split('{n}').join(String(lkI.other)):'');
      ndg.font='9.5px '+FONT; ndg.fillStyle=isKid?'#c9bcff':'#e2d9ff'; ndg.fillText(txt,x+26+lw+6,y+8.5); }
    const cc=s.content||{}, nN=(cc.notes||[]).length+(cc.chains||[]).length+(cc.arcs||[]).length, nL=(cc.lights||[]).length, L=(s.len||4);   // カウントにチェーン/アークも含める
    // ヘッダー右: そのクリップ種別のカウントのみ（NOTESクリップ=ノーツ数／LIGHTクリップ=ライト数）＋種別アイコン
    if(!isNull&&w>96){ const isL=lk==='l', cnt=isL?nL:nN;
      ndg.fillStyle='#c8d8e2'; ndg.font='9px '+FONT; ndg.textAlign='right'; ndg.textBaseline='middle';
      ndg.fillText(String(cnt),x+w-6,y+8);
      const tw=ndg.measureText(String(cnt)).width, icoX=x+w-6-tw-4-8, icoY=y+8-4;   // 数字の左に8pxアイコン
      if(isL) drawLightIco(ndg,icoX,icoY,8); else drawNoteIco(ndg,icoX,icoY,8);
      ndg.textAlign='left'; }
    // 本体: 真上視点のミニロール（ノーツクリップ=4列フル高さ／ライトクリップ=10レーンフル高さ）
    const byTop=y+18, byH=h-21;
    if(!isNull&&byH>=10){
      if(lk==='n'){
        const laneNH=byH/4;
        for(let i=0;i<4;i++){ ndg.fillStyle=i%2?'rgba(255,255,255,.020)':'rgba(255,255,255,.045)';   // ノーツ4列の帯
          ndg.fillRect(x+2,byTop+i*laneNH,w-4,laneNH); }
        for(const o of (cc.walls||[])){ if((o.beat||0)>=L||(o.beat||0)<0) continue;        // 壁=列×長さ（真上視点そのもの）
          const wx0=Math.max(x+2,x+(o.beat||0)*PPB), wx1=Math.min(x+w-2,x+((o.beat||0)+(o.dur||0))*PPB);
          const c0=Math.max(0,Math.min(3,o.x||0)), cols=Math.max(1,Math.min(o.w||1,4-c0));
          ndg.fillStyle='rgba(208,48,96,.22)'; ndg.fillRect(wx0,byTop+c0*laneNH,Math.max(1.5,wx1-wx0),cols*laneNH); }
        for(const c3 of (cc.chains||[])){ const b0=c3.b||0; if(b0>=L||b0<0) continue;      // チェーン=頭チック＋尾チック＋頭→尾の斜線（真上視点。従来は未描画＝ヘルバ様指摘）
          const hx2=x+b0*PPB, tx2=x+Math.min(L,c3.tb??b0)*PPB;
          if(hx2<x-3||hx2>x+w) continue;
          const l0=Math.max(0,Math.min(3,c3.x||0)), l1=Math.max(0,Math.min(3,c3.tx||0));
          const col2=c3.c===0?cRED:cBLUE, ga=ndg.globalAlpha;
          ndg.save(); ndg.globalAlpha=ga*0.55; ndg.strokeStyle=col2; ndg.lineWidth=2;
          ndg.beginPath();
          ndg.moveTo(hx2+1.5, byTop+l0*laneNH+laneNH/2);
          ndg.lineTo(Math.min(x+w-2,tx2)+1, byTop+l1*laneNH+laneNH/2);
          ndg.stroke(); ndg.restore();
          ndg.fillStyle=col2;
          ndg.fillRect(hx2,byTop+l0*laneNH+0.8,3,Math.max(1.5,laneNH-1.6));                 // 頭（ノーツと同じ太さ）
          ndg.fillRect(Math.max(x+2,Math.min(x+w-3,tx2)),byTop+l1*laneNH+2,2,Math.max(1,laneNH-4)); }   // 尾（細め）
        for(const a3 of (cc.arcs||[])){ const ab0=a3.b||0; if(ab0>=L||ab0<0) continue;      // アーク=頭/尾を丸マーカー＋破線斜線（チェーンの実線+角チックと区別・ヘルバ様指定）
          const hx3=x+ab0*PPB, tx3=x+Math.min(L,a3.tb??ab0)*PPB;
          if(hx3<x-3||hx3>x+w) continue;
          const al0=Math.max(0,Math.min(3,a3.x||0)), al1=Math.max(0,Math.min(3,a3.tx||0));
          const col3=a3.c===0?cRED:cBLUE, ga3=ndg.globalAlpha;
          ndg.save(); ndg.globalAlpha=ga3*0.55; ndg.strokeStyle=col3; ndg.lineWidth=1.6; ndg.setLineDash([3,2]);
          ndg.beginPath();
          ndg.moveTo(hx3+1.5, byTop+al0*laneNH+laneNH/2);
          ndg.lineTo(Math.min(x+w-2,tx3)+1, byTop+al1*laneNH+laneNH/2);
          ndg.stroke(); ndg.setLineDash([]); ndg.restore();
          const rH=Math.max(1.5,laneNH-1.6)/2;
          ndg.fillStyle=col3;
          ndg.beginPath(); ndg.arc(hx3+1.5, byTop+al0*laneNH+laneNH/2, rH, 0, Math.PI*2); ndg.fill();               // 頭=丸（ノーツ/チェーンの角チックと区別）
          ndg.beginPath(); ndg.arc(Math.max(x+3,Math.min(x+w-3,tx3)), byTop+al1*laneNH+laneNH/2, rH*0.65, 0, Math.PI*2); ndg.fill(); }   // 尾=小さめの丸
        for(const n of (cc.notes||[])){ if((n.beat||0)>=L||(n.beat||0)<0) continue;        // ノーツ=列のみ（拍線=頭）
          const nx=x+(n.beat||0)*PPB, lane=Math.max(0,Math.min(3,n.x||0));
          if(nx<x-3||nx>x+w) continue;
          ndg.fillStyle=n.c===0?cRED:cBLUE;
          ndg.fillRect(nx,byTop+lane*laneNH+0.8,3,Math.max(1.5,laneNH-1.6)); }
        for(const n of (cc.bombs||[])){ if((n.beat||0)>=L||(n.beat||0)<0) continue;
          const nx=x+(n.beat||0)*PPB, lane=Math.max(0,Math.min(3,n.x||0));
          if(nx<x-3||nx>x+w) continue;
          ndg.fillStyle='#888899'; ndg.fillRect(nx,byTop+lane*laneNH+1.6,2,Math.max(1,laneNH-3.2)); }
      } else {
        const laneLH=byH/10, ltTop=byTop;
        for(const ev of (cc.lights||[])){ if((ev.beat||0)>=L||(ev.beat||0)<0) continue;    // ライト=3Dと同レーン順・チップ同色
          const li=laneIdxByType[ev.et]; if(li===undefined) continue;
          const nx=x+(ev.beat||0)*PPB; if(nx<x-3||nx>x+w||nx<LGUT-3||nx>ndW) continue;   // 画面の外（溝の下・右端の外）は描かない
          ndg.fillStyle='#'+chipColorOf(ev.et,ev.i,evChroma(ev),boostAt(ev.beat)).toString(16).padStart(6,'0');
          ndg.fillRect(nx,ltTop+li*laneLH+0.3,2,Math.max(1,laneLH-0.6)); }
      }
    } else if(!isNull){
      const bars=(L/4), isL=lk==='l';
      ndg.fillStyle='#9fb8c8'; ndg.font='9px '+FONT; ndg.textAlign='left';
      const bn=(Math.round(bars*10)/10).toString().replace(/\.0$/,'');
      const pre=tf(bn==='1'?'nle.clipBar1':'nle.clipBars','{n}小節 ・ ',{n:bn});   // 英語は1小節だけ単数形（1 bar）   // クリップ種別のカウントのみ＋種別アイコン
      ndg.fillText(pre,x+6,y+24);
      const ix=x+6+ndg.measureText(pre).width, iy=y+24-7;
      if(isL) drawLightIco(ndg,ix,iy,8); else drawNoteIco(ndg,ix,iy,8);
      ndg.fillText(String(isL?nL:nN),ix+10,y+24);
    }
    if(isKid&&lkI.parLen!=null&&lkI.parLen<L-1e-6){   // 子が親より長い: 親の長さより後ろは空白（斜線）
      const hx0=Math.max(x+1,x+lkI.parLen*PPB), hy0=y+17, hy1=y+h;
      ndg.save(); ndg.beginPath(); ndg.rect(hx0,hy0,x+w-hx0,hy1-hy0); ndg.clip();
      ndg.fillStyle='rgba(20,20,24,.35)'; ndg.fillRect(hx0,hy0,x+w-hx0,hy1-hy0);
      ndg.strokeStyle='rgba(200,190,255,.22)'; ndg.lineWidth=1; ndg.beginPath();
      for(let gx=hx0-(hy1-hy0);gx<x+w;gx+=7){ ndg.moveTo(gx,hy1); ndg.lineTo(gx+(hy1-hy0),hy0); }
      ndg.stroke(); ndg.restore(); }
    ndg.restore(); ndg.restore(); }
  ndg.globalAlpha=1;
  // マーカー（白・全難易度共通）: 帯に◆+名前、細い白ラインをペイン下端まで（Musicレーン側はdrawOverviewが続きを描く）
  _mkRects.length=0;
  ndg.font='9.5px '+FONT; ndg.textBaseline='middle';
  const mkT=LRULER-MKRH;   // マーカー帯の上端（数字の下）
  for(let mi2=0;mi2<markers.length;mi2++){ const m=markers[mi2]; const x=bx(m.beat);
    if(x<LGUT-2||x>ndW+2) continue;
    ndg.strokeStyle='rgba(255,255,255,.4)'; ndg.lineWidth=1;
    ndg.beginPath(); ndg.moveTo(x+0.5,mkT); ndg.lineTo(x+0.5,ndH); ndg.stroke();
    ndg.fillStyle='#e8e8e8';
    ndg.beginPath(); ndg.moveTo(x,mkT+3.5); ndg.lineTo(x+4,mkT+MKRH/2); ndg.lineTo(x,mkT+MKRH-3.5); ndg.lineTo(x-4,mkT+MKRH/2); ndg.closePath(); ndg.fill();   // ◆
    const nm=m.name||tf('nle.markerN','マーカー{n}',{n:mi2+1});
    ndg.textAlign='left'; const tw=ndg.measureText(nm).width;
    ndg.fillStyle='#c9c9c9'; ndg.fillText(nm,x+8,mkT+MKRH/2+0.5);
    _mkRects.push({i:mi2,x:x+6,y:mkT+1,w:tw+6,h:MKRH-2});
  }
  { const rvMs=reviewPanel?reviewPanel.marks(curDiffDn()):[], rpP=rpMarksOn()?rpMarksPrep():null;
    drawReviewMarks(bx,rvMs,!!(rpP&&rpP.m.length));   // 審査の指摘の印（数字の帯の下の方・今の難易度の分・2026-10-27）。REPLAY の点の印がある時は上の段
    drawReplayMarks(bx,_W,rpP,rvMs.length>0); }      // REPLAY の点の印（ミス・バッド・ボム・壁・2026-11-22）。審査の指摘の印がある時は下の段
  // MEDIAドラッグ中のゴーストクリップ（ホバー中のレーン種で中身が変わる。曲に現在の難易度が無ければ「？」）
  _assetGhost=null;
  if(_dragMedia&&_mediaGhostNd){
    const gla=laneAtY(_mediaGhostNd.sy), glk=gla.lk;
    const clipLk=_dragMedia.isClip?(_dragMedia.clipType==='light'?'l':'n'):null;   // アセットクリップは種別レーンにしか置けない
    const laneBad=!!clipLk&&clipLk!==glk;                                          // 種別≠ドロップ先レーン＝不一致（NOTESクリップ→Light等）
    const gb=Math.max(0,snapV(lXToBeat(_mediaGhostNd.sx)));
    const at=clipLk&&!laneBad?assetDropLane(gb,_dragMedia._len,glk,gla.gi):null;   // アセット: 実際に入るレーンに描く（置く所 placeClipLine と同じ関数）
    const full=!!clipLk&&!laneBad&&!at;                                            // 上限まで全部埋まっている＝置けない
    if(at) _assetGhost={lk:glk,beat:gb,track:at.tr,add:at.add,from:gla.gi};
    const invalid=_dragMedia._noDiff||laneBad||full;                               // 不一致/難易度なし/音楽/画像＝画像1の赤ゴースト（ヘルバ様指定 2026-07-14）
    ndg.save(); ndg.beginPath(); ndg.rect(0,laneTopOf(glk),ndW,laneVP(glk)); ndg.clip();
    const gl=invalid?16:(_dragMedia._len||32), gx=bx(gb), gw=gl*PPB, gy=laneY(glk,at?at.tr:gla.gi)+4, gh=laneHt(glk)-8;
    // 枠色: 不可=赤／ライトレーン=黄／ノーツレーン=紫（ヘルバ様指示: Lightは黄色フレーム）
    const ghostAccent=invalid?'#e2605b':(glk==='l'?'#ffd82d':'#8160e3');
    const ghostFill=invalid?'rgba(226,96,91,.10)':(glk==='l'?'rgba(255,216,45,.12)':'rgba(129,96,227,.13)');
    if(at) _assetGhost.y=gy;
    if(at&&at.add){ ndg.fillStyle='rgba(24,24,28,.86)'; roundRectND(gx,gy,gw,gh,6); ndg.fill(); }   // レーンを足す時は今の一番上のクリップに重なる＝下を暗くして読めるように
    ndg.fillStyle=ghostFill; roundRectND(gx,gy,gw,gh,6); ndg.fill();
    ndg.setLineDash([5,4]); ndg.strokeStyle=ghostAccent; ndg.lineWidth=1.5; ndg.stroke(); ndg.setLineDash([]);
    ndg.save(); roundRectND(gx,gy,gw,gh,6); ndg.clip();
    const fr=_dragMedia._frag;
    if(invalid){   // ドロップ不可（種別不一致 or 音楽ファイル or 現在の難易度が無い）→ 中央1行で案内（短いレーンでも縦に潰れない）
      const msg=_dragMedia.isImage?t('msg.imgToCoverShort','画像はカバー画像へ')
        :_dragMedia.isMusic?t('msg.dragMusicLane','音楽ファイルは Music レーンへ')
        :full?tf('msg.laneFull','この位置は{grp}レーンが全て埋まっています',{grp:glk==='n'?t('word.notes','ノーツ'):t('word.light','ライト')})
        :laneBad?(clipLk==='n'?t('msg.clipToNotes','NOTESクリップは NOTES レーンへ'):t('msg.clipToLight','LIGHTクリップは LIGHT レーンへ'))   // 種別不一致（ヘルバ様指定）
        :(glk==='l'?t('msg.noDiffLights','この難易度のライティングは含まれていません')
                   :t('msg.noDiffNotes','この難易度のノーツは含まれていません'));   // ドラッグ先レーン種でノーツ/ライティングを出し分け
      ndg.fillStyle='#e2605b'; ndg.textBaseline='middle'; ndg.textAlign='left';
      const qf=Math.min(15,Math.max(11,gh*0.5));
      ndg.font='bold '+qf+'px '+FONT; const qw=ndg.measureText('？').width;
      ndg.font='bold 10px '+FONT; const mw=ndg.measureText(msg).width;
      const total=qw+5+mw, x0=gx+Math.max(6,(gw-total)/2), cy=gy+gh/2;
      ndg.font='bold '+qf+'px '+FONT; ndg.fillText('？',x0,cy);
      ndg.font='bold 10px '+FONT; ndg.fillText(msg,x0+qw+5,cy);
    } else if(fr){ const bTop=gy+14, bH=gh-16;   // ノーツレーン=ノーツ4列／ライトレーン=ライト10レーン
      if(bH>=10&&glk==='n'){
        const laneNH=bH/4;
        for(const o of (fr.walls||[])){ if((o.beat||0)>=gl||(o.beat||0)<0) continue;
          const wx0=Math.max(gx+2,gx+(o.beat||0)*PPB), wx1=Math.min(gx+gw-2,gx+((o.beat||0)+(o.dur||0))*PPB);
          const c0=Math.max(0,Math.min(3,o.x||0)), cols=Math.max(1,Math.min(o.w||1,4-c0));
          ndg.fillStyle='rgba(208,48,96,.22)'; ndg.fillRect(wx0,bTop+c0*laneNH,Math.max(1.5,wx1-wx0),cols*laneNH); }
        for(const n2 of (fr.notes||[])){ if((n2.beat||0)>=gl||(n2.beat||0)<0) continue;
          const nx=gx+(n2.beat||0)*PPB, lane=Math.max(0,Math.min(3,n2.x||0));
          if(nx<gx-3||nx>gx+gw) continue;
          ndg.fillStyle=n2.c===0?cRED:cBLUE; ndg.fillRect(nx,bTop+lane*laneNH+0.8,3,Math.max(1.5,laneNH-1.6)); }
        for(const n2 of (fr.bombs||[])){ if((n2.beat||0)>=gl||(n2.beat||0)<0) continue;
          const nx=gx+(n2.beat||0)*PPB, lane=Math.max(0,Math.min(3,n2.x||0));
          if(nx<gx-3||nx>gx+gw) continue;
          ndg.fillStyle='#888899'; ndg.fillRect(nx,bTop+lane*laneNH+1.6,2,Math.max(1,laneNH-3.2)); }
      } else if(bH>=10){
        const laneLH=bH/10;
        for(const ev of (fr.lights||[])){ if((ev.beat||0)>=gl||(ev.beat||0)<0) continue;
          const li=laneIdxByType[ev.et]; if(li===undefined) continue;
          const nx=gx+(ev.beat||0)*PPB; if(nx<gx-3||nx>gx+gw||nx<LGUT-3||nx>ndW) continue;
          ndg.fillStyle='#'+chipColorOf(ev.et,ev.i,evChroma(ev),boostAt(ev.beat)).toString(16).padStart(6,'0');
          ndg.fillRect(nx,bTop+li*laneLH+0.3,2,Math.max(1,laneLH-0.6)); }
      } }
    if(!invalid){   // 不可時は中央1行の案内のみ（上部ラベルと重ねない）
      ndg.fillStyle='#eafff5'; ndg.font='bold 10.5px '+FONT; ndg.textAlign='left'; ndg.textBaseline='middle';
      ndg.fillText((at&&at.add?'＋ '+t('nle.dropNewLane','新しいレーン')+' ':'')+(_dragMedia.name||'')+(glk==='n'?t('nle.dropNotes','（ノーツ）'):t('nle.dropLights','（ライト）')),gx+6,gy+8); }
    ndg.restore(); ndg.restore();
    if(at){ const vt=laneTopOf(glk), vb=vt+laneVP(glk), up=gy+gh<vt+12, dn=gy>vb-12;   // 入るレーンがスクロールで窓の外: 窓の端に、どのレーンに入るかを出す
      if(up||dn){ const tx=(up?'▲ ':'▼ ')+(at.add?t('nle.dropNewLaneTop','一番上に新しいレーンを足して入ります'):tf('nle.dropLane','{lane} に入ります',{lane:laneLabel(glk,at.tr)}));
        ndg.font='bold 10.5px '+FONT; ndg.textAlign='left'; ndg.textBaseline='middle'; const tw=ndg.measureText(tx).width+14, lx=Math.max(LGUT+4,Math.min(ndW-tw-16,gx)), ly=up?vt+3:vb-21;
        ndg.fillStyle='#26262b'; roundRectND(lx,ly,tw,18,5); ndg.fill(); ndg.strokeStyle=ghostAccent; ndg.lineWidth=1.5; ndg.stroke();
        ndg.fillStyle='#eafff5'; ndg.fillText(tx,lx+7,ly+9.5); _assetGhost.edge=up?'up':'down'; } }
  }
  ndg.fillStyle='#212121'; ndg.fillRect(0,0,LGUT,ndH);
  _lgBtns.length=0; _eoBtns.length=0;
  for(const row of [['n',notesLanes],['l',lightLanes]]){ const lk=row[0], laneH=laneHt(lk);
    ndg.save(); ndg.beginPath(); ndg.rect(0,laneTopOf(lk),LGUT,laneVP(lk)); ndg.clip();
    for(let t=0;t<row[1];t++){
      const vy=laneY(lk,t);
      ndg.fillStyle=t%2?'#1f1f1f':'#242424'; ndg.fillRect(0,vy,LGUT,laneH);   // レーンと同じ交互の色分け
      if(lk==='n'){ const eo=editOnlyTr===t;   // 2段目: 単独編集の帯（スイッチ＋文字を角の丸い帯でひとまとめ・帯全体が押せる）。ノーツのレーンだけ（ライトには持たせない）
        if(eo){ ndg.fillStyle=EO_TINT; ndg.fillRect(0,vy,LGUT,laneH); }
        const B=EO_GUT, by=vy+B.y, bw=LGUT-B.x-B.r;   // 帯の大きさ・色は EO_GUT（ノーツのレーンの最低の高さ＝1段目＋帯＋下の余白）
        ndg.fillStyle=eo?B.onFill:B.offFill; ndg.beginPath(); ndg.roundRect(B.x,by,bw,B.h,B.rad); ndg.fill();
        ndg.strokeStyle=eo?B.onLine:B.offLine; ndg.lineWidth=1; ndg.beginPath(); ndg.roundRect(B.x+0.5,by+0.5,bw-1,B.h-1,B.rad-0.5); ndg.stroke();
        const sx0=B.x+B.padL, sw=B.sw, sh=B.sh, sy0=by+(B.h-sh)/2;   // スイッチ（スライダー型）
        ndg.fillStyle=eo?'#2e8f6e':'#1d1d1d'; ndg.beginPath(); ndg.roundRect(sx0,sy0,sw,sh,sh/2); ndg.fill();
        ndg.fillStyle=eo?'#eafff5':'#8a8a8a'; ndg.beginPath(); ndg.arc(eo?sx0+sw-sh/2:sx0+sh/2,sy0+sh/2,sh/2-1.5,0,Math.PI*2); ndg.fill();
        const lbl=TL('nle.editOnly','単独編集'), tx=sx0+sw+B.gap, room=LGUT-B.r-B.padR-tx;   // ループ変数 t が翻訳の t() を隠すので別名 TL
        let fs=B.font; ndg.font=B.weight+' '+fs+'px '+FONT; ndg.letterSpacing=B.ls+'px';
        while(fs>8&&ndg.measureText(lbl).width>room){ fs-=0.5; ndg.font=B.weight+' '+fs+'px '+FONT; }   // 長い訳でも帯からはみ出さない（今の訳は日英とも 12px のまま入る）
        ndg.textAlign='left'; ndg.textBaseline='middle'; ndg.fillStyle=eo?B.onText:B.offText;
        ndg.fillText(lbl,tx,by+B.h/2+0.5); ndg.letterSpacing='0px';
        // 当たり判定＝帯全体。グループの表示窓の中に見えている所だけ（スクロールで半分隠れていれば見えている半分）
        const vt=laneTopOf('n'), vb=vt+laneVP('n'), y0=Math.max(by,vt), y1=Math.min(by+B.h,vb);
        if(y1-y0>=4) _eoBtns.push({t,x:B.x,y:y0,w:bw,h:y1-y0}); }
      const vis=layerVisible(lk,t);
      ndg.fillStyle=vis?'#9a9a9a':'#5f5f5f'; ndg.font='bold 10px '+FONT; ndg.textAlign='left'; ndg.textBaseline='middle';
      ndg.fillText(laneLabel(lk,t),LANE_LBL_X,vy+10);
      const bw2=16, bh2=14, by2=vy+3;   // L(ロック)/S(ソロ)/M(ミュート)ボタン（2段目の単独編集の帯が入るよう上へ詰めている）
      const lb={lk,t,kind:'l',x:LGUT-3*bw2-14,y:by2,w:bw2,h:bh2}, sb={lk,t,kind:'s',x:LGUT-2*bw2-10,y:by2,w:bw2,h:bh2}, mb={lk,t,kind:'m',x:LGUT-bw2-6,y:by2,w:bw2,h:bh2};
      for(const b of [lb,sb,mb]){
        const on=b.kind==='s'?layerSoloS.has(lk+t):b.kind==='m'?layerMuteS.has(lk+t):layerLockS.has(lk+t);
        ndg.fillStyle=on?(b.kind==='s'?'#f1dc55':b.kind==='m'?'#e2605b':'#5b8fdb'):'#2d2d2d';   // L=青系
        ndg.beginPath(); ndg.roundRect(b.x,b.y,b.w,b.h,3); ndg.fill();
        ndg.strokeStyle=on?'rgba(0,0,0,.4)':'#1d1d1d'; ndg.lineWidth=1; ndg.stroke();
        ndg.fillStyle=on?'#141414':'#9a9a9a'; ndg.font='bold 9px '+FONT; ndg.textAlign='center';
        ndg.fillText(b.kind.toUpperCase(),b.x+b.w/2,b.y+b.h/2+0.5);
        _lgBtns.push(b);
      }
      ndg.textAlign='left';
    }
    ndg.restore(); }
  { const dy=laneTopOf('l')-LDIV;   // ノーツ/ライトグループの継ぎ目（Music/Layerの区切りと同じ様式・固定位置）
    ndg.fillStyle='#0e0e0e'; ndg.fillRect(0,dy,ndW,LDIV);
    ndg.fillRect(0,ndH-LDIV,ndW,LDIV); }   // Light/Music の継ぎ目もndcv内に描く＝全高の再生ヘッドが跨いで連続（ovcvはCSS border撤去で密着）
  ndg.strokeStyle='#161616'; ndg.beginPath(); ndg.moveTo(0,LRULER); ndg.lineTo(ndW,LRULER); ndg.stroke();
  ndg.beginPath(); ndg.moveTo(LGUT,0); ndg.lineTo(LGUT,ndH); ndg.stroke();
  syncLaneSb();   // 右のNotes/Light独立スクロールバー（レーンが入り切らない時だけ表示）
  // マウス拍の黄ライン（3D⇄NLEで双方向共有・Musicまで貫通）
  { const thb=tlSeekHover??((camMode==='place')?null:(tlHoverBeat??hoverBeat));   // 配置モードは黄ライン非表示（ヘルバ様指定）。目盛り・スペクトログラムの上だけは、押すと再生位置が行く所をどちらのモードでも出す
    if(thb!=null){ const hx=bx(thb);
      if(hx>=LGUT) crispVLine(ndg,ndcv,hx,'rgba(255,216,45,.85)'); } }   // 赤と同じく上端(ルーラー)まで全高・クッキリ
  // 範囲選択マーキー
  if(layerBand&&layerBand.moved){
    const bx=Math.min(layerBand.x0,layerBand.x1), by=Math.min(layerBand.y0,layerBand.y1),
      bw=Math.abs(layerBand.x1-layerBand.x0), bh=Math.abs(layerBand.y1-layerBand.y0);
    ndg.fillStyle='rgba(129,96,227,.10)'; ndg.fillRect(bx,by,bw,bh);
    ndg.strokeStyle='#8160e3'; ndg.lineWidth=1; ndg.setLineDash([4,3]);
    ndg.strokeRect(bx+0.5,by+0.5,bw,bh); ndg.setLineDash([]); }
  if(layerPaste){   // ペーストのゴースト（マウス追従・クリックで確定 / Esc取消）。空きが無いレーンは赤で警告
    const {items,at,dtBy}=layerPaste;
    for(const it of items){ const kind=it.lk||'n', sh=dtBy[kind], fits=(sh!=null), add=(fits&&dtBy.add&&dtBy.add[kind])||0;
      const gtr0=fits?it.track+sh-add:it.track, newLane=gtr0<0;   // 今の段の番号。0未満＝貼る時に一番上へ足すレーン（一番上の段に「＋」を付けて描く）
      const gtr=Math.max(0,Math.min(laneCountOf(kind)-1,gtr0));   // 前に別の数のレーンでコピーした物も見えるように今のレーンの中へ
      const gx=bx(at+it.rel), gw=(it.len||4)*PPB, gy=laneY(kind,gtr)+4, gh=laneHt(kind)-8;
      if(gx+gw<LGUT||gx>ndW) continue;
      ndg.save(); ndg.beginPath(); ndg.rect(LGUT,laneTopOf(kind),ndW-LGUT,laneVP(kind)); ndg.clip();
      ndg.globalAlpha=0.6;
      ndg.fillStyle=fits?'rgba(129,96,227,.18)':'rgba(208,48,96,.20)';
      roundRectND(gx+0.5,gy+0.5,gw-1,gh-1,6); ndg.fill();
      ndg.lineWidth=1.6; ndg.setLineDash([5,3]); ndg.strokeStyle=fits?'#8160e3':'#d03060'; ndg.stroke(); ndg.setLineDash([]);
      ndg.globalAlpha=0.9; ndg.fillStyle='#eafff5'; ndg.font='bold 10.5px '+FONT; ndg.textAlign='left'; ndg.textBaseline='middle';
      ndg.fillText((newLane?'＋ ':'')+(layerPaste.link?'🔗 ':'')+(it.label||'Sheet'), Math.max(LGUT+4,gx+6), gy+9);
      // ゴースト内にもミニロール（ピアノロール）を薄く表示＝何を貼るか見える
      const cc=it.content||{}, L=it.len||4, byTop=gy+18, byH=gh-21;
      if(byH>=10){
        ndg.save(); roundRectND(gx+0.5,gy+0.5,gw-1,gh-1,6); ndg.clip(); ndg.globalAlpha=0.5;
        if(kind==='n'){
          const laneNH=byH/4;
          for(const o of (cc.walls||[])){ if((o.beat||0)>=L||(o.beat||0)<0) continue;
            const wx0=Math.max(gx+2,gx+(o.beat||0)*PPB), wx1=Math.min(gx+gw-2,gx+((o.beat||0)+(o.dur||0))*PPB);
            const c0=Math.max(0,Math.min(3,o.x||0)), cols=Math.max(1,Math.min(o.w||1,4-c0));
            ndg.fillStyle='rgba(208,48,96,.22)'; ndg.fillRect(wx0,byTop+c0*laneNH,Math.max(1.5,wx1-wx0),cols*laneNH); }
          for(const n of (cc.notes||[])){ if((n.beat||0)>=L||(n.beat||0)<0) continue;
            const nx=gx+(n.beat||0)*PPB, lane=Math.max(0,Math.min(3,n.x||0)); if(nx<gx-3||nx>gx+gw) continue;
            ndg.fillStyle=n.c===0?cRED:cBLUE; ndg.fillRect(nx,byTop+lane*laneNH+0.8,3,Math.max(1.5,laneNH-1.6)); }
          for(const n of (cc.bombs||[])){ if((n.beat||0)>=L||(n.beat||0)<0) continue;
            const nx=gx+(n.beat||0)*PPB, lane=Math.max(0,Math.min(3,n.x||0)); if(nx<gx-3||nx>gx+gw) continue;
            ndg.fillStyle='#888899'; ndg.fillRect(nx,byTop+lane*laneNH+1.6,2,Math.max(1,laneNH-3.2)); }
        } else {
          const laneLH=byH/10;
          for(const ev of (cc.lights||[])){ if((ev.beat||0)>=L||(ev.beat||0)<0) continue;
            const li=laneIdxByType[ev.et]; if(li===undefined) continue;
            const nx=gx+(ev.beat||0)*PPB; if(nx<gx-3||nx>gx+gw||nx<LGUT-3||nx>ndW) continue;
            ndg.fillStyle='#'+chipColorOf(ev.et,ev.i,evChroma(ev),boostAt(ev.beat)).toString(16).padStart(6,'0');
            ndg.fillRect(nx,byTop+li*laneLH+0.3,2,Math.max(1,laneLH-0.6)); }
        }
        ndg.restore();
      }
      ndg.restore(); }
    ndg.globalAlpha=1;
  }
  // 再生ヘッド（最前面・Musicと同一X・上部まで貫通。音声遅延補正済みcurV基準）
  const _phx=bx(curV);
  if(_phx>=LGUT){ phRect(ndg,ndcv,_phx);   // 本体=デバイスピクセルスナップでクッキリ
    ndg.fillStyle='#ff3344'; ndg.beginPath(); ndg.moveTo(_phx-5,0); ndg.lineTo(_phx+5,0); ndg.lineTo(_phx,7); ndg.closePath(); ndg.fill(); }
  ndcv.style.cursor=(hdGrab||tlSeekHover!=null)?'col-resize':layerRazor?'crosshair':_ndEdgeHover?'ew-resize':layerDrag?'grabbing':_ndClipHover?'grab':(_ndEoHover||_ndRvHover)?'pointer':'';   // クリップ=掌／ドラッグ中=グー／単独編集の帯・審査の指摘の印=指
}
// フェーズ2: レイヤービューの編集（選択・移動・分割・結合・削除）。位置=真実で合成
let layerPan=null, layerDrag=null, layerRazor=false, layerBand=null, layerSel=new Set();
let markerDrag=null;   // マーカー帯のドラッグ移動 {m,moved}
let layerResize=null;   // クリップ端トリム {s,side,origBeat,origLen,ref}
let layerClipboard=null; // クリップのコピー内容 {items:[{rel,track,len,label,col,colHex,content,byDiff}]}（全難易度の中身ごと保持）
let _ndEdgeHover=false; // クリップ端ホバー（ew-resizeカーソル用）
let _ndClipHover=false; // クリップ本体ホバー（掌カーソル用。ドラッグ中はグー）
let _ndEoHover=false, _ndRvHover=false;   // 溝の単独編集の帯の上・数字の帯の審査の指摘の印の上（指のカーソル用）
let tlSeekHover=null;   // 数字の目盛り・スペクトログラムの上のマウスの拍（押すと再生位置が行く所＝黄色の線とカーソルの形。C・貼り付け・マーカーのキーが使う tlHoverBeat とは別）
let tlHoverBeat=null;   // NLE/Musicのマウス拍（3Dの黄ラインと同じ・スナップ済み。両パネルを貫く一本線で描画）
// レイヤーのソロ/ミュート（表示のみのフィルタ。保存・書き出しデータは削らない）
let layerMuteS=new Set(), layerSoloS=new Set(), layerLockS=new Set();   // L=ロック（暗く＋触れない）
// 単独編集（英語 Edit only・2026-10-19）: ノーツのレーンを1つだけ編集できるようにする。値は内部の段（gi・0=一番上）、null=オフ。
// オンの間は他のレーンをロック中と同じ扱い（選択・移動・削除できない・減光）にし、3Dの配置・貼り付けはこのレーンだけに入れる。
// ロックの状態そのものは書き換えない（判定 objLockedN に足すだけ）。保存はするが projSig には入れない（view と同じ）
let editOnlyTr=null;
const objOffEditN=o=>editOnlyTr!=null&&(o._tr||0)!==editOnlyTr;   // 単独編集のレーンの外の物か
const objLockedN=o=>layerLockS.has('n'+(o._tr||0))||objOffEditN(o)||linkRoN(o);   // ノーツ系（'n'グループ）のロック判定（単独編集の外・リンクの子も触れない）
const objLockedL=o=>layerLockS.has('l'+(o._tr||0))||linkRoL(o);   // ライト（'l'グループ）のロック判定（リンクの子も触れない）
const _lgBtns=[];   // 溝内S/Mボタンの当たり判定（drawLayersで毎フレーム更新）
const _eoBtns=[];   // 溝の2段目の単独編集の帯の当たり判定（drawLayersで毎フレーム更新）
const EO_TINT='rgba(86,255,193,.05)';   // 単独編集のレーンの色（NLEのレーンと溝にうっすら重ねる）
// 溝の2段目の単独編集の帯（2026-10-20・利用者の要望で文字を大きく・帯でひとまとめに。同日「詰まって見えて字が読みづらい」で高さと余白を足した）。
// レーンの上端から y・高さ h・角の丸み rad、左端 x・右は溝の右端から r 空ける（右端は M ボタンの右端に揃う。左は溝の左端の細いスクロールバー #sbNL（2〜11px）の右）。
// 1段目（名前・L/S/M＝上端+3〜17）との間 4px・帯の下 pb=4px。ノーツのレーンの最低の高さ＝y+h+pb（45px・laneMinOf）。
// 中: 左の余白 padL・スイッチ sw×sh・スイッチと文字の間 gap・文字の右の余白 padR。文字は太字をやめ中くらいの太さ（500）＋字間 ls で、少し明るい灰色（詰まって見えないように）。
// 色は既存の物だけ: オフ＝L/S/M のオフと同じ灰色の帯、オン＝3Dの帯の［…を単独編集にする］ボタン（#eoBand .eoSw）と同じ深緑＋緑の枠
const EO_GUT={x:13,r:6,y:21,h:20,pb:4,rad:6,padL:5,sw:22,sh:12,gap:7,padR:4,font:12,weight:500,ls:0.5,
  offFill:'#2d2d2d',offLine:'#3a3a3a',offText:'#b4b4b4',onFill:'#1f5544',onLine:'#56ffc1',onText:'#e8fff6'};
const LANE_LBL_X=15;   // 溝のレーン名の左端（左端の細いスクロールバーの右。以前は 8）
const _clipSw=[];   // クリップヘッダー左の色スウォッチの当たり判定（drawLayersで毎フレーム更新）
// ソロはグループ（ノーツ/ライト）内で完結＝ライトのソロでノーツが消えない（逆も同様・ヘルバ様指定）。
// 自グループにソロが1つも無ければ、そのグループは従来どおりミュート判定のみで表示。
const soloInGrp=lk=>{ for(const k of layerSoloS) if(k[0]===lk) return true; return false; };   // 空Setなら即抜け＝ソロ未使用時のコストは実質ゼロ
const layerVisible=(lk,t)=>{ const k=lk+(t||0); return soloInGrp(lk)?layerSoloS.has(k):!layerMuteS.has(k); };   // キー='n0'/'l2'等
function laneOverlaps(beat,len,lk,tr,excludeIds){   // 同一レーン内の重なり判定（同グループ・同レーンのみ比較）
  return sections.some(s=>secLk(s)===lk&&(s.track||0)===tr&&s.kind!=='null'
    &&!(excludeIds&&excludeIds.has(s.id))
    &&(s.beat||0)<beat+len-1e-6&&(s.beat||0)+(s.len||4)>beat+1e-6);
}
function packLanes(){   // 接続に関係なく各グループ(notes/light)のクリップを「一番数字の低いトラック(Notes1/Light1=一番下)」へ詰める（時間が重なる分だけ上へ・隙間はそのまま空き）
  for(const lk of ['n','l']){ const N=laneCountOf(lk);
    const grp=sections.filter(s=>secLk(s)===lk&&s.kind!=='null').sort((a,b)=>(a.beat||0)-(b.beat||0)||(a.track||0)-(b.track||0));
    const lanes=[];   // lanes[d] = 詰め深さd（d=0=Notes1/一番下）に確定済みの[b0,b1]配列
    for(const s of grp){ const b0=s.beat||0, b1=b0+(s.len||4);
      let d=0; while((lanes[d]||[]).some(o=>b0<o.b1-1e-6&&b1>o.b0+1e-6)) d++;   // 時間が重ならない一番下の段を探す
      (lanes[d]=lanes[d]||[]).push({b0,b1});
      s.track=Math.max(0,N-1-d); }   // 詰め深さd（0=Notes1）→ 内部track(gi)。表示番号は下が1
  }
}
// クリップの縦の範囲のうち、自分のグループの表示窓に見えている所（スクロールで窓の外に隠れた所は押せない。以前は隠れた所が
// 隣のグループの上でも当たり、ライトのレーンを押すと下に隠れたノーツのクリップが選ばれた）
function clipVisY(s){ const lk=secLk(s), y=laneY(lk,s.track||0)+4, vt=laneTopOf(lk);
  return [Math.max(y,vt),Math.min(y+laneHt(lk)-8,vt+laneVP(lk))]; }
function clipAtLayer(mx,my){ if(mx<LGUT) return null;   // 溝(トラックヘッド/S・M・Lボタン)はクリップ対象外
  for(let i=sections.length-1;i>=0;i--){ const s=sections[i];
    const x=lBeatToX(s.beat||0), w=(s.len||4)*lPPB(), [y0,y1]=clipVisY(s);
    if(mx>=x&&mx<=x+w&&my>=y0&&my<=y1) return s; } return null; }
function clipEdgeAt(mx,my){ if(mx<LGUT) return null;   // クリップの左右端±4px=トリムハンドル（溝は除外）
  // 2つ以上の端に当たる所（隣り合うクリップの境目・とても短いクリップの両端）は、一番近い端。境目が重なっていて同じ近さの時は、マウスのある側のクリップの端
  //（境目の左＝左のクリップの右端・右＝右のクリップの左端）。以前は後から作ったクリップを先に見て決めていて、境目では必ず片方（分割した後なら右のクリップの左端）になり、
  // 左のクリップの右端を掴めなかった＝境目を左へ動かせなかった。それも同じなら上に描かれる物
  let hit=null, hd=0, hin=false;
  const tryEdge=(s,side,x)=>{ const d=Math.abs(mx-x); if(d>4) return; const inn=side==='l'?mx>=x:mx<x;   // inn=マウスがそのクリップの内側
    if(!hit||d<hd-0.01||(d<hd+0.01&&inn&&!hin)){ hit={s,side}; hd=d; hin=inn; } };
  for(let i=sections.length-1;i>=0;i--){ const s=sections[i];
    const x=lBeatToX(s.beat||0), w=(s.len||4)*lPPB(), [y0,y1]=clipVisY(s);
    if(my<y0||my>y1) continue;
    if(x>=LGUT) tryEdge(s,'l',x);   // 左端は溝より右に見えている時だけ（溝下に隠れた左端はトリム不可）
    tryEdge(s,'r',x+w); }
  return hit; }
const _LCT={notes:['beat'],bombs:['beat'],walls:['beat'],arcs:['b','tb'],chains:['b','tb'],lights:['beat']};
// 実体のあるクリップが1つでもあるか（空配列 [] は truthy だが compile でフラットが消えるので区別）
function hasActiveClips(arr){ return (arr||[]).some(s=>s.kind!=='null'); }
// ノーツ系フラットの _tr を、その拍を含むクリップのトラックへ合わせる（チェイン/アーク生成時の _tr 未設定や packLanes 後のズレを修復）
function alignNoteGroupTracks(arr){
  for(const o of arr||[]){ const bf=o.beat??o.b; if(bf==null) continue;
    const cov=sections.filter(s=>secLk(s)==='n'&&s.kind!=='null'&&(s.beat||0)<=bf+1e-6&&(s.beat||0)+(s.len||4)>bf+1e-6);
    if(!cov.length) continue;
    // 現在の所属トラックに自分の拍を覆うクリップがあれば動かさない。
    // （以前は無条件で「最大トラックのクリップ」へ強制移動→拍範囲が重なる別レーンのクリップに中身が吸われるバグ＝ヘルバ様報告の
    //   「保存したら上のクリップから下のクリップへ移動する」の原因。所属先を失った迷子だけを拾う本来の役目に限定）
    if(cov.some(s=>(s.track||0)===(o._tr||0))) continue;
    o._tr=cov.reduce((a,c)=>((c.track||0)>(a.track||0)?c:a)).track||0; }
}
// クリップ群 → フラット配列（各クリップの内容をそのクリップのbeat位置に合成）。副作用なし＝退避中の難易度(projDiffs)にも使える
function flatFromSections(secs){
  const f={notes:[],bombs:[],walls:[],arcs:[],chains:[],lightEvents:[]};
  const T=beatTidy;   // 絶対拍＝クリップの頭＋相対の拍（3連符の拍の最後の桁のずれを目盛りへ戻す・2026-12-13）
  for(const s of secs||[]){ if(s.kind==='null') continue; const c=s.content||{}, L=s.len||4, off=s.beat||0, tr=s.track||0;
    (c.notes||[]).forEach(n=>{ if(n.beat>=0&&n.beat<L) f.notes.push({...n,beat:T(n.beat+off),_tr:tr}); });   // 負の拍=左トリムで隠れた分（保持・非出力）
    (c.bombs||[]).forEach(n=>{ if(n.beat>=0&&n.beat<L) f.bombs.push({...n,beat:T(n.beat+off),_tr:tr}); });
    (c.walls||[]).forEach(o=>{ if(o.beat>=0&&o.beat<L) f.walls.push({...o,beat:T(o.beat+off),_tr:tr}); });
    (c.arcs||[]).forEach(a=>{ if(a.b>=0&&a.b<L) f.arcs.push({...a,b:T(a.b+off),tb:T(a.tb+off),_tr:tr}); });
    (c.chains||[]).forEach(cc=>{ if(cc.b>=0&&cc.b<L) f.chains.push({...cc,b:T(cc.b+off),tb:T(cc.tb+off),_tr:tr}); });
    (c.lights||[]).forEach(ev=>{ if(ev.beat>=0&&ev.beat<L) f.lightEvents.push({...ev,beat:T(ev.beat+off),_tr:tr}); }); }
  f.lightEvents.sort((a,b)=>a.beat-b.beat);
  return f;
}
function compileLayersToFlat(){   // 各セクションの内容を、そのセクションのbeat位置に合成（チェーン順でなく位置が真実）
  if(_flatDirty) flushFlatEdits();   // 未同期の3D編集を消さない（compile前にcontentへ確定）
  linkSync({flat:false});            // リンクの子を親から作り直してから合成（NLEの操作・Undo・難易度の切り替えの後）
  ({notes,bombs,walls,arcs,chains,lightEvents}=flatFromSections(sections));
  applyInfoChain(); selection.clear(); lightSelection.clear(); gizmoMode=null; rebuild(); }
// 逆同期: 3D編集で変わったフラット(notes[]等)を各クリップのcontentへ書き戻す。範囲外(トリムで隠れた分=負の拍/はみ出し)は保持
let _flatDirty=false;   // 3D(NOTES/LIGHT)でフラットを編集した→contentへ未反映
function syncFlatToSections(){
  const FA={notes,bombs,walls,arcs,chains,lights:lightEvents};   // content-key → フラット配列
  const GK={notes:'n',bombs:'n',walls:'n',arcs:'n',chains:'n',lights:'l'};
  for(const s of sections){ if(s.kind==='null'||linkIsKid(s)) continue;   // リンクの子の中身は親から作る（3Dからは書き戻さない）
    const off=s.beat||0, L=s.len||4, tr=s.track||0, slk=secLk(s);
    if(!s.content) s.content={};
    for(const key in _LCT){ if(GK[key]!==slk) continue;   // そのクリップのグループ種別のみ処理
      const bf=_LCT[key][0];   // 主拍フィールド(notes='beat'/arcs='b'等)
      const old=s.content[key]||[];
      const kept=old.filter(it=>{ const rb=it[bf]??0; return !(rb>=0&&rb<L); });   // 表示範囲[0,L)外=トリム分は保持
      const inside=(FA[key]||[]).filter(o=>(o._tr||0)===tr&&(o[bf]??0)>=off-1e-6&&(o[bf]??0)<off+L-1e-6)
        .map(o=>{ const c={...o}; delete c._tr; for(const f of _LCT[key]) c[f]=beatTidy((c[f]??0)-off); return c; });   // 絶対拍→クリップ相対拍（3連符の最後の桁のずれは目盛りへ＝頭の物が -1e-16 で隠れないように）
      s.content[key]=[...kept,...inside]; } }
  linkSync();   // 親の編集をリンクの子へ（全難易度）
}
function flushFlatEdits(){ if(_flatDirty){ _flatDirty=false; syncFlatToSections(); } }   // 未反映の3D編集をcontentへ確定（ミニロール更新＋revert防止）
// ============ リンクしたクリップ（2026-10-19） ============
// データ: クリップに link（リンクのid・全難易度で共通）と、親だけ linkParent:true。親は1つ（ある難易度のあるクリップ）・子はどの難易度にも置ける。
// 子の中身は「親の中身のうち親の長さまで」の写しを実体で持つ（保存・書き出しは無改修＝古い版で開いてもノーツは消えない）。
// 親だけが編集でき、子は打てない・選べない（objLockedN/L に linkRoN/L を足している）。syncFlatToSections は子を飛ばし、
// 親の編集・トリム・Undo・難易度の切り替えの後は linkSync が子の中身と名前・色を親から作り直す（今の難易度はフラットの子の範囲も、
// 他の難易度は退避データのフラットも）。リンクの付け外しで他の難易度が変わる操作の履歴は 'diffs'（linkHist）。
const LK_KEYS={n:['notes','bombs','walls','arcs','chains'],l:['lights']};
let _linkVer=0;          // リンクの付け外しで上げる（子の一覧の控えを作り直す合図）
let _lkSyncing=false, _lkHold=false, _lkQuiet=false;   // _lkHold=開く途中（読み込み時の点検の前に子を作り直さない）・_lkQuiet=Undo/Redo の直後（親の編集の帯を出さない）
const _lkKidC={ref:null,len:-1,ver:-1,list:[]};
const _lkParSig=new Map(), _lkWarned=new Set();   // リンクごとの親の中身の控え（編集を見分ける）・帯で知らせたリンク（作業中1回）
function linkIsKid(s){ return !!(s&&s.link&&!s.linkParent); }
function linkNewId(){ return 'k'+Date.now().toString(36)+Math.random().toString(36).slice(2,6); }
function linkClear(s){ if(s){ delete s.link; delete s.linkParent; } }
function linkKidsCur(){   // 今の難易度のリンクの子（控え。sections の入れ替え・数の変化・リンクの付け外しで作り直す）
  if(_lkKidC.ref!==sections||_lkKidC.len!==sections.length||_lkKidC.ver!==_linkVer){
    _lkKidC.ref=sections; _lkKidC.len=sections.length; _lkKidC.ver=_linkVer;
    _lkKidC.list=sections.filter(s=>s.kind!=='null'&&linkIsKid(s)); }
  return _lkKidC.list; }
function linkKidAt(lk,tr,b){ for(const s of linkKidsCur()){ if(secLk(s)!==lk||(s.track||0)!==(tr||0)) continue;
    const b0=s.beat||0; if(b>=b0-1e-6&&b<b0+(s.len||4)-1e-6) return s; } return null; }
function linkRoN(o){ return linkKidsCur().length>0&&!!linkKidAt('n',o._tr,o.beat??o.b??0); }   // リンクの子の中の物（触れない）
function linkRoL(ev){ return linkKidsCur().length>0&&!!linkKidAt('l',ev._tr,ev.beat||0); }
/** from→to へ動かす途中にリンクの子がある（拍の範囲が重なる）か＝ギズモ・貼り付けの追従で子の中へ入れない */
function linkMoveBlocked(lk,tr,from,to){ const lo=Math.min(from,to), hi=Math.max(from,to);
  for(const s of linkKidsCur()){ if(secLk(s)!==lk||(s.track||0)!==(tr||0)) continue;
    const b0=s.beat||0, b1=b0+(s.len||4); if(b0<=hi+1e-6&&b1>lo+1e-6) return true; }
  return false; }
function linkDiffName(dk){ const curK=(currentDiffName||'').toLowerCase();
  const nm=dk===curK?currentDiffName:((projDiffs[dk]&&projDiffs[dk].name)||dk);
  return dispDiff(String(nm||'').replace(/Standard\.dat$/i,'')); }
function linkDiffOrder(dk){ const i=OUT_DIFFS.findIndex(d=>(d+'Standard.dat').toLowerCase()===dk); return i<0?99:i; }
/** 全難易度のクリップを1つずつ fn(s,dk,cur)。今の難易度は sections（projDiffs の写しは古い）・他は退避データ */
function linkEachSec(fn){ const curK=(currentDiffName||'').toLowerCase();
  for(const s of sections) fn(s,curK,true);
  for(const k in projDiffs){ if(k===curK||!projDiffs[k]) continue; for(const s of (projDiffs[k].sections||[])) fn(s,k,false); } }
function linkAnyAll(){ if(sections.some(s=>s.link)) return true; const curK=(currentDiffName||'').toLowerCase();
  for(const k in projDiffs){ if(k!==curK&&projDiffs[k]&&(projDiffs[k].sections||[]).some(s=>s.link)) return true; } return false; }
/** リンクごとの {id, par:{s,dk,cur}|null, all:[{s,dk,cur}]}（all は難易度の順・拍の順） */
function linkGroups(){ const m=new Map();
  linkEachSec((s,dk,cur)=>{ if(!s.link||s.kind==='null') return;
    let g=m.get(s.link); if(!g){ g={id:s.link,par:null,all:[]}; m.set(s.link,g); }
    const e={s,dk,cur}; g.all.push(e); if(s.linkParent&&!g.par) g.par=e; });
  for(const g of m.values()) g.all.sort((a,b)=>linkDiffOrder(a.dk)-linkDiffOrder(b.dk)||(a.s.beat||0)-(b.s.beat||0)||(a.s.track||0)-(b.s.track||0));
  return m; }
function linkGroupOf(s){ return s&&s.link?(linkGroups().get(s.link)||null):null; }
/** NLE の描画用（毎フレーム）: リンクごとの {n:メンバー数, other:他の難易度のメンバー数, parLen:親の長さ}。今の難易度にリンクが無ければ null */
function linkDrawInfo(){ if(!sections.some(s=>s.link)) return null; const m=new Map();
  for(const g of linkGroups().values()) m.set(g.id,{n:g.all.length,other:g.all.filter(e=>!e.cur).length,parLen:g.par?(g.par.s.len||4):null});
  return m; }
/** 他の難易度にメンバーがいるリンクか（そのリンクを付け外す操作の履歴は全難易度 'diffs'） */
function linkSpans(ids){ if(!ids||!ids.size) return false; const curK=(currentDiffName||'').toLowerCase();
  for(const k in projDiffs){ if(k===curK||!projDiffs[k]) continue; for(const s of (projDiffs[k].sections||[])) if(s.link&&ids.has(s.link)) return true; }
  return false; }
function linkHist(ids){ flushFlatEdits(); const d=linkSpans(ids)?'diffs':'node'; snapshot(d); return d; }
function clipHist(s){ return linkHist(s&&s.link?new Set([s.link]):null); }   // クリップの名前・色の変更の履歴（リンクなら全メンバーへ写すので他の難易度も）
/** リンクのクリップの名前・色を全メンバー（全難易度）へ写す（子で変えても親に揃う） */
function linkCopyProps(s){ if(!s||!s.link) return;
  linkEachSec(x=>{ if(x.link!==s.link||x===s) return; x.label=s.label; x.col=s.col; x.colHex=s.colHex||null; }); }
/** 親から子の中身を作る: 親の中身のうち親の長さまで（隠れた分は落とす）。他の種類の配列は空 */
function linkDerived(par){ const lk=secLk(par), L=par.len||4, c=par.content||{}, out={notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:[]};
  for(const k of LK_KEYS[lk]){ const bf=_LCT[k][0];
    out[k]=(c[k]||[]).filter(it=>{ const rb=it[bf]??0; return rb>=-1e-6&&rb<L-1e-6; })
      .map(it=>{ const o={}; for(const f in it) if(f[0]!=='_') o[f]=it[f]; return structuredClone(o); }); }
  return out; }
function linkItemKey(k,it){ const a=_ENC[k].f.map(f=>{ const v=it[f]; return typeof v==='number'?Math.round(v*1e6)/1e6:(v??null); });
  const x=_rawX(it.raw,k); if(x) a.push(x); return JSON.stringify(a); }
/** 中身の比較用の文字列（並び順は問わない。保存と同じ項目＝_ENC と raw の標準外の項目） */
function linkSig(content,lk){ const c=content||{}; return LK_KEYS[lk].map(k=>(c[k]||[]).map(it=>linkItemKey(k,it)).sort().join('\n')).join('\u0001'); }
/** K の中身を der で置き換えた時に消える物の数（der に無い物。隠れた分も数える） */
function linkLoss(K,der,lk){ const have=new Map();
  for(const k of LK_KEYS[lk]) for(const it of (der[k]||[])){ const key=k+linkItemKey(k,it); have.set(key,(have.get(key)||0)+1); }
  let n=0; for(const k of LK_KEYS[lk]) for(const it of ((K.content||{})[k]||[])){ const key=k+linkItemKey(k,it), c=have.get(key)||0;
    if(c>0) have.set(key,c-1); else n++; }
  return n; }
/** 子 K の範囲のフラットを中身から作り直す。st=他の難易度の退避データ／null=今の難易度（3Dの表示も直す） */
function linkFlatReplace(K,st){ const lk=secLk(K), tr=K.track||0, b0=K.beat||0, L=K.len||4, c=K.content||{}, cur=!st;
  const inR=o=>{ const b=o.beat??o.b??0; return (o._tr||0)===tr&&b>=b0-1e-6&&b<b0+L-1e-6; };
  const arrs=lk==='n'?[['notes',cur?notes:st.notes],['bombs',cur?bombs:st.bombs],['walls',cur?walls:st.walls],['arcs',cur?arcs:st.arcs],['chains',cur?chains:st.chains]]
    :[['lights',cur?lightEvents:st.lightEvents]];
  for(const [k,arr] of arrs){ if(!arr) continue;
    for(let i=arr.length-1;i>=0;i--){ const o=arr[i]; if(!inR(o)) continue; arr.splice(i,1);
      if(cur){ if(lk==='n'){ removeObjMesh(o); selection.delete(o); } else lightSelection.delete(o); } }
    const bf=_LCT[k][0];
    for(const it of (c[k]||[])){ const rb=it[bf]??0; if(!(rb>=0&&rb<L)) continue;   // flatFromSections と同じ範囲
      const o={...structuredClone(it),_tr:tr}; for(const f of _LCT[k]) o[f]=(o[f]??0)+b0; arr.push(o);
      if(cur&&lk==='n'&&layerVisible('n',tr)) addObj(o); }
    if(k==='lights') arr.sort((a,b)=>a.beat-b.beat); } }
/** 今の難易度のフラットで、子 K の範囲に中身より多く物がある数（紛れ込んだ物） */
function linkFlatExtra(K){ const lk=secLk(K), tr=K.track||0, b0=K.beat||0, L=K.len||4, c=K.content||{};
  const FA={notes,bombs,walls,arcs,chains,lights:lightEvents};
  let have=0, want=0;
  for(const k of LK_KEYS[lk]){ const bf=_LCT[k][0];
    for(const it of (c[k]||[])){ const rb=it[bf]??0; if(rb>=0&&rb<L) want++; }
    for(const o of (FA[k]||[])){ const b=o.beat??o.b??0; if((o._tr||0)===tr&&b>=b0-1e-6&&b<b0+L-1e-6) have++; } }
  return have-want; }
/** 親の中身・名前・色を子へ写す（全難易度）。opt.flat=false: 今の難易度のフラットは呼ぶ側が作り直す（compileLayersToFlat） */
function linkSync(opt){
  if(_lkSyncing||_lkHold) return;
  if(!linkAnyAll()){ _lkQuiet=false; return; }
  const flat=!(opt&&opt.flat===false);
  _lkSyncing=true;
  try{
    const curKids=[], other=[], warn=[];
    for(const g of linkGroups().values()){ if(!g.par) continue;   // 親の無いリンク（次の親を選ぶ前）は触らない
      const P=g.par.s, lk=secLk(P);
      let der=null, dsig=null; const psig=()=>{ if(!der){ der=linkDerived(P); dsig=linkSig(der,lk); } return dsig; };
      const otherKids=[];
      for(const e of g.all){ if(e===g.par||secLk(e.s)!==lk) continue; const K=e.s;
        if(K.label!==P.label) K.label=P.label;
        if((K.col??null)!==(P.col??null)) K.col=P.col;
        if((K.colHex||null)!==(P.colHex||null)) K.colHex=P.colHex||null;
        if(!e.cur) otherKids.push(e);
        if(linkSig(K.content,lk)===psig()){ if(e.cur&&flat) curKids.push([K,false]); continue; }
        K.content=structuredClone(der);
        if(e.cur){ if(flat) curKids.push([K,true]); } else other.push([K,projDiffs[e.dk]]); }
      // 親の中身が前と変わった＝親を編集した（作った直後・Undo/Redo・読み込みは除く）。他の難易度に子がいれば、そのリンクごとに1回だけ帯で知らせる
      const prev=_lkParSig.get(g.id), now=psig(); _lkParSig.set(g.id,now);
      if(prev!=null&&prev!==now&&!_lkQuiet&&otherKids.length&&!_lkWarned.has(g.id)){ _lkWarned.add(g.id); warn.push({P,otherKids}); } }
    let stray=0;
    for(const [K,ch] of curKids){ if(ch) linkFlatReplace(K,null);
      else { const n=linkFlatExtra(K); if(n){ if(n>0) stray+=n; linkFlatReplace(K,null); } } }   // 子の範囲に紛れ込んだ物は取り除く（子は親と同じ中身だけ）
    for(const [K,st] of other) if(st) linkFlatReplace(K,st);
    if(stray) showErr(tf('lk.strayRemoved','リンクの子のクリップには置けません（{n}個を取り除きました）',{n:stray}));
    if(warn.length){ const w=warn[0];
      linkBandMsg(tf('lk.warnEdit','「{name}」は他の難易度（{diffs}）にも繋がっています。親の編集は繋いだ全部に反映されます',
        {name:w.P.label||'Sheet',diffs:[...new Set(w.otherKids.map(e=>linkDiffName(e.dk)))].join('・')}),'warn'); }
  } finally{ _lkSyncing=false; _lkQuiet=false; }
}
/** 1つしか残っていないリンクを外し、親の無いリンク（2つ以上）を返す（呼ぶ側が次の親を選んでもらう） */
function linkTidy(){ const orphan=[];
  for(const g of linkGroups().values()){
    if(g.all.length<2){ for(const e of g.all) linkClear(e.s); continue; }
    if(!g.par) orphan.push(g); }
  _linkVer++; return orphan; }
/** リンクの付け外しの後: 子を作り直して合成し直す */
function linkDone(msg){ _linkVer++; compileLayersToFlat(); relinkDiffEdges(); metaDirty=true; renderDiffBar(); if(msg) stat(msg); }
/** 開いた時の点検: 親と中身の違う子（古い版で子を編集した等）・親の無いリンク・種類の混ざったリンクは外す。外した数を返す */
function linkSanitize(){
  if(!linkAnyAll()) return 0;
  let n=0;
  for(const g of linkGroups().values()){
    for(const e of g.all) if(e!==g.par&&e.s.linkParent) delete e.s.linkParent;   // 親が2つ以上（古い版で親を分割した等）は最初の1つだけ
    if(!g.par){ if(g.all.length>=2) n+=g.all.length; for(const e of g.all) linkClear(e.s); continue; }
    const P=g.par.s, lk=secLk(P), sig=linkSig(linkDerived(P),lk);
    for(const e of g.all){ if(e===g.par) continue;
      if(secLk(e.s)!==lk||linkSig(e.s.content,lk)!==sig){ linkClear(e.s); n++; } } }
  linkTidy();
  for(const g of linkGroups().values()) if(g.par) _lkParSig.set(g.id,linkSig(linkDerived(g.par.s),secLk(g.par.s)));
  return n; }
// ---- リンクの帯（子を触った・分割できない・親の編集の知らせ）と確認の画面（js/nle/clip-link.js） ----
function linkBandAnchor(){ return document.getElementById(hoverPane==='node'?'nodecol':'main')||document.body; }
function linkBandMsg(msg,kind){ hideEditOnlyBand(); linkBand({msg,kind:kind||'msg',anchor:linkBandAnchor(),ms:9000,top:hoverPane==='node'?8:50,
  buttons:[{label:t('lk.ok','OK'),cls:'pri'}]}); stat(msg); }
/** 子を触った時の帯: ［親へジャンプ］［リンクを解除］［そのまま］ */
function linkBandKid(K,why){ if(!K) return; hideEditOnlyBand();
  const g=linkGroupOf(K), P=g&&g.par;
  const msg=why||(P?tf('lk.bandKid','このクリップ「{name}」はリンクの子です（親: {diff}・{lane}・拍 {beat}）。編集は親で行います',
      {name:K.label||'Sheet',diff:linkDiffName(P.dk),lane:laneLabel(secLk(P.s),P.s.track||0),beat:linkFmtB(P.s.beat||0)})
    :tf('lk.bandKidNoPar','このクリップ「{name}」はリンクの子です',{name:K.label||'Sheet'}));
  const live=()=>sections.find(x=>x.id===K.id)||K;   // 帯を押すまでに Undo 等でクリップが作り直されていても、今のクリップに効かせる
  linkBand({msg,kind:'kid',anchor:linkBandAnchor(),ms:7000,top:hoverPane==='node'?8:50,buttons:[
    ...(P?[{label:t('lk.jump','親へジャンプ'),cls:'pri',fn:()=>linkJumpParent(live())}]:[]),
    {label:t('lk.unlink','リンクを解除'),fn:()=>linkUnlink([live()])},
    {label:t('lk.keep','そのまま')}]});
  stat(msg); }
/** 子の物（ノーツ系）がマウスの下にあれば帯を出して true（objUnder は子を拾わない＝その時だけ使う） */
function linkClickKid(e){
  if(lightMode||!linkKidsCur().length||objUnder(e)) return false;
  if(e) setPtr(e); else raycaster.setFromCamera(pointer,camera);
  const hits=raycaster.intersectObjects(meshes.filter(m=>m.group.visible&&linkRoN(m.obj)).map(m=>m.group),true);
  for(const h of hits){ let o=h.object; while(o&&!o.userData.obj)o=o.parent; const ob=o&&o.userData.obj; if(!ob) continue;
    linkBandKid(linkKidAt('n',ob._tr,ob.beat??ob.b??0)); return true; }
  return false; }
/** マウスの下の子のライト（ライトの編集） */
function linkKidLightUnder(e){
  if(!lightMode||!linkKidsCur().length) return null;
  if(e) setPtr(e); else raycaster.setFromCamera(pointer,camera);
  for(const h of raycaster.intersectObjects(chipPool.filter(c=>c.visible),true)){ if(h.object.isSprite) continue;
    let o=h.object; while(o&&!o.userData.ev) o=o.parent; const ev=o&&o.userData.ev;
    if(ev&&linkRoL(ev)) return ev; }
  if(lightHover){ const tt=LIGHT_LANES[lightHover.lane].t, tol=Math.min(0.15,(snap||0.5)/2), hb=lightHover.raw??lightHover.beat;
    const ev=lightEvents.find(v=>v.et===tt&&Math.abs(v.beat-hb)<=tol&&linkRoL(v)); if(ev) return ev; }
  return null; }
/** 3Dで b に置こうとした時、行き先がリンクの子ならその子（置けない）。cell=ノーツのマス（そのマスにある子の物も見る） */
function linkPlaceBlock(b,lk,cell){
  if(!linkKidsCur().length) return null;
  if(cell&&lk==='n'){ const o=[...notes,...bombs].find(n=>Math.abs(n.beat-b)<1e-4&&n.x===cell.x&&n.y===cell.y&&!objOffEditN(n)&&linkRoN(n));
    if(o) return linkKidAt('n',o._tr,o.beat); }
  const p=clipTrackPlan(b,lk); if(!p||p.slot) return null;
  return linkKidAt(lk,p.tr,b); }
const linkFmtB=b=>String(Math.round(b*1000)/1000);
const linkFmtT=sec=>{ sec=Math.max(0,sec||0); const m=Math.floor(sec/60); return m+':'+(sec-m*60).toFixed(1).padStart(4,'0'); };
function linkKindWord(lk){ return lk==='l'?t('word.light','ライト'):t('word.notes','ノーツ'); }
function linkOptSub(e){ const s=e.s, lk=secLk(s), b0=s.beat||0, b1=b0+(s.len||4), c=s.content||{};
  const n=lk==='l'?(c.lights||[]).length:(c.notes||[]).length+(c.chains||[]).length+(c.arcs||[]).length;
  return tf('lk.optSub','{diff} ・ {lane} ・ 拍 {b0}〜{b1}（{t0}〜{t1}）・ {kind} {n}',{diff:linkDiffName(e.dk),lane:laneLabel(lk,s.track||0),
    b0:linkFmtB(b0),b1:linkFmtB(b1),t0:linkFmtT(beatToTimeTM(b0)),t1:linkFmtT(beatToTimeTM(b1)),kind:linkKindWord(lk),n}); }
function linkLossText(loss,lk){ const ks=Object.keys(loss).filter(k=>loss[k]>0).sort((a,b)=>linkDiffOrder(a)-linkDiffOrder(b));
  if(!ks.length) return '';
  return tf('lk.loss','消える{kind}: {list}',{kind:linkKindWord(lk),list:ks.map(k=>linkDiffName(k)+' '+tf('lk.nItems','{n}個',{n:loss[k]})).join('・')}); }
/** 小節の頭からの位置（拍÷4の余り）が違う物があれば1行 */
function linkBarNote(secs){ const r=secs.map(s=>{ const v=((s.beat||0)%4+4)%4; return Math.round(v*1000)/1000; });
  return new Set(r).size>1?tf('lk.barDiff','※小節の頭からの位置が違います（拍 {list}）',{list:secs.map(s=>linkFmtB(s.beat||0)).join('・')}):''; }
/** 親を選ぶ画面。kind='link'(2つ)/'merge'(2つのリンク)/'next'(親が無くなった)。lossFor(i)= i を親にした時に消える数 {dk:n}。
 *  canCancel=次の親の画面に［キャンセル］を出す（きっかけの操作を取り消せる時）。戻り値=選んだ番号/null（キャンセル） */
async function linkParentDialog(kind,cands,lossFor,canCancel){
  const lk=secLk(cands[0].s);
  const radios=cands.map((e,i)=>{ const loss=lossFor?lossFor(i):{}, lt=linkLossText(loss,lk);
    return {main:tf('lk.optMain','「{name}」',{name:e.s.label||'Sheet'}),sub:linkOptSub(e),   // 消える物がある時だけ赤い注意・無ければ灰色の1行
      warn:kind!=='next'&&lt?tf('lk.lossIf','これを親にすると、{loss}',{loss:lt}):'',
      sub2:kind!=='next'&&!lt?tf('lk.noLoss','これを親にしても、消える{kind}はありません',{kind:linkKindWord(lk)}):''}; });
  const lines=kind==='next'
    ?[t('lk.nextBody','リンクの親が無くなりました。残りのクリップから次の親を選んでください（どれを選んでも中身は同じです）。')]
    :[kind==='merge'?t('lk.mergeBody','2つのリンクを1つにまとめます。選ばなかった方のリンクのクリップは全部、選んだ親の子になります。')
       :t('lk.parentBody','親だけを編集でき、子は親と同じ中身になります（子の今の中身は親の中身で置き換わります）。'),
     t('lk.parentHint','親を編集すると、繋いだ全部（他の難易度も）に反映されます。')];
  const r=await linkDialog({kind:'parent-'+kind,title:kind==='next'?t('lk.nextTitle','次の親を選んでください'):t('lk.parentTitle','リンクする — 親を選んでください'),
    lines,radios,radio:0,note:linkBarNote(cands.map(e=>e.s)),
    buttons:[{label:kind==='next'?t('lk.decide','決定'):kind==='merge'?t('lk.merge','まとめる'):t('lk.link','リンクする'),value:'ok',pri:true},
      ...(kind!=='next'||canCancel?[{label:t('word.cancel','キャンセル'),value:null}]:[])],   // 並びは他の確認の画面と同じ（主のボタン・キャンセルの順で右寄せ）
    cancel:kind==='next'&&!canCancel?'ok':null});   // Esc＝キャンセル（取り消せない時だけ、今までどおり決定）
  return r.value==='ok'?r.radio:null; }
/** 既にあるリンクに加える時など: 消える物がある時だけ確認。true=続ける */
async function linkConfirmLoss(title,loss,lk,note){
  const lt=linkLossText(loss,lk); if(!lt&&!note) return true;
  const r=await linkDialog({kind:'confirm',title,lines:[lt?tf('lk.lossBody','子になるクリップの今の中身は親の中身で置き換わります。{loss}',{loss:lt}):''],note,
    buttons:[{label:t('lk.continue','続ける'),value:'ok',pri:true},{label:t('word.cancel','キャンセル'),value:null}]});
  return r.value==='ok'; }
// ---- 次の親の画面の［キャンセル］（2026-10-20・利用者の要望）: きっかけの操作（親の削除・カット・解除・難易度間コピー）をまるごと取り消す ----
// きっかけの操作は変更の前に履歴を1つ積んでいる（linkHist／snapshot）。キャンセルはその項目で操作の前へ戻し、項目を履歴から外す。
// Undo と違ってやり直しの列にも積まない（Ctrl+Shift+Z で復活しない）。やり直しの列・クリップボード（カット）も操作の前の物に戻す。
/** 控えを取る（きっかけの操作が履歴を積む直前に呼ぶ） */
function linkTxBegin(){ return {redo:redoStack.slice(),u0:undoStack[0]||null,top:undoStack[undoStack.length-1]||null,clip:layerClipboard,sel:[...layerSel],e:null}; }   // sel=右クリックの「クリップを削除」が選択を変える前の選択
/** 履歴を積んだ直後に呼ぶ: 積んだ項目を覚える（積まれていなければ覚えない＝キャンセルは出さない） */
function linkTxMark(tx){ if(tx){ const e=undoStack[undoStack.length-1]||null; tx.e=e&&e!==tx.top?e:null; } return tx; }
function linkTxOk(tx){ return !!(tx&&tx.e&&undoStack.lastIndexOf(tx.e)>=0); }
/** キャンセル: 覚えた項目（とその後に積まれた物）を新しい順に戻し、履歴から外す。戻せたら true */
function linkTxCancel(tx){
  const i=linkTxOk(tx)?undoStack.lastIndexOf(tx.e):-1; if(i<0) return false;
  for(let j=undoStack.length-1;j>=i;j--){ const e=undoStack[j];
    gotoHistDiff(e); syncHistView(e.d);
    _lkQuiet=true;   // 戻した親の中身で子を作り直す時、「親を編集した」の帯は出さない（undo と同じ）
    restoreDomain(e.d,e.s);
    if(e.d==='note'||e.d==='light') _flatDirty=true; }
  undoStack.length=i;
  if(tx.u0&&undoStack[0]!==tx.u0&&undoStack.length<HIST_MAX) undoStack.unshift(tx.u0);   // 積んだ時に深さの上限で押し出された一番古い項目も戻す
  redoStack.length=0; for(const e of tx.redo) redoStack.push(e);
  layerClipboard=tx.clip;
  layerSel=new Set(tx.sel.filter(id=>sections.some(s=>s.id===id)));
  _linkVer++; renderDiffBar();
  const msg=t('lk.txCancelled','操作を取り消しました');
  stat(msg);
  { const el=document.getElementById('errToast'); if(el&&el.style.display==='block') showOk(msg); }   // 取り消した操作の知らせ（「コピーしました」等）が出ていれば置き換える
  return true; }
/** 親の無いリンクごとに次の親を選んでもらう（親を消した・解除した後）。tx=きっかけの操作の控え（linkTxBegin）。
 *  取り消せる時は［キャンセル］（Esc）を出し、どの画面で押しても（続けて出る2つ目以降でも）きっかけの操作をまるごと取り消す */
async function linkAskNextParents(orphans,tx){
  const canCancel=linkTxOk(tx);
  for(const g0 of orphans){ const g=linkGroups().get(g0.id); if(!g||g.par||g.all.length<2) continue;
    const i=await linkParentDialog('next',g.all,null,canCancel);
    if(i==null&&canCancel&&linkTxCancel(tx)) return;
    g.all[Math.max(0,i||0)].s.linkParent=true; _linkVer++; }
  linkDone(); }
/** NLEで選んだクリップをリンクする（右クリック「リンクする」・K）。決まりは CLAUDE.md の「NLEと編集」、詳しくは docs/開発メモ/NLEと編集.md の「リンクしたクリップ」 */
async function linkSelected(){
  const sel=sections.filter(s=>layerSel.has(s.id)&&s.kind!=='null');
  if(sel.length<2){ stat(t('lk.needTwo','リンクするクリップを2つ以上選んでください')); return; }
  if(new Set(sel.map(secLk)).size>1){ showErr(t('lk.mixKind','ノーツとライトのクリップはリンクできません')); return; }
  const lk=secLk(sel[0]), curK=(currentDiffName||'').toLowerCase();
  const ids=[...new Set(sel.filter(s=>s.link).map(s=>s.link))], free=sel.filter(s=>!s.link), groups=linkGroups();
  if(!ids.length){   // リンクしていない物だけ: 2つなら親を選ぶ・3つ以上は断る
    if(sel.length>2){ showErr(t('lk.pickTwo','どれを親にするか決めるため、2つに絞ってください（既にある親と一緒に選べば、その子に加えます）')); return; }
    const cands=sel.map(s=>({s,dk:curK,cur:true})).sort((a,b)=>(a.s.beat||0)-(b.s.beat||0)||(a.s.track||0)-(b.s.track||0));
    const r=await linkParentDialog('link',cands,i=>({[curK]:linkLoss(cands[1-i].s,linkDerived(cands[i].s),lk)}));
    if(r==null) return;
    const P=cands[r].s, K=cands[1-r].s;
    if(!sections.includes(P)||!sections.includes(K)) return;   // 画面を出している間に消えた
    linkHist(null);
    const id=linkNewId(); P.link=id; P.linkParent=true; K.link=id; delete K.linkParent;
    linkDone(tf('lk.linked','リンクしました（親: 「{name}」）',{name:P.label||'Sheet'})); return; }
  if(ids.length>2){ showErr(t('lk.tooMany','3つ以上のリンクは一度にまとめられません（2つずつまとめてください）')); return; }
  if(ids.some(id=>{ const g=groups.get(id); return !g||!g.par||g.all.some(e=>secLk(e.s)!==lk); })){ showErr(t('lk.noParent','親の無いリンクには加えられません')); return; }
  if(ids.length===1){   // 既にあるリンクに加える（親は選ばない）。消える物がある時だけ確認
    const g=groups.get(ids[0]);
    if(!free.length){ stat(t('lk.already','既に同じリンクです')); return; }
    const der=linkDerived(g.par.s), n=free.reduce((a,s)=>a+linkLoss(s,der,lk),0);
    const note=linkBarNote([g.par.s,...free]);
    if(n&&!await linkConfirmLoss(tf('lk.addTitle','リンク（親: {diff}「{name}」）に加えます',{diff:linkDiffName(g.par.dk),name:g.par.s.label||'Sheet'}),{[curK]:n},lk,note)) return;
    if(free.some(s=>!sections.includes(s))) return;
    linkHist(null);   // 今の難易度のクリップが子に加わるだけ（他の難易度は変わらない）
    for(const s of free){ s.link=g.id; delete s.linkParent; }
    linkDone(tf('lk.added','リンクに加えました（{n}個・親: {diff}「{name}」）',{n:free.length,diff:linkDiffName(g.par.dk),name:g.par.s.label||'Sheet'})); return; }
  // 別々の2つのリンク: 親を選んでまとめる（選ばなかった方は親も子も全部、選んだ親の子になる）
  const cands=ids.map(id=>groups.get(id).par).sort((a,b)=>linkDiffOrder(a.dk)-linkDiffOrder(b.dk)||(a.s.beat||0)-(b.s.beat||0));
  const lossFor=i=>{ const der=linkDerived(cands[i].s), loss={};
    for(const e of groups.get(cands[1-i].s.link).all){ const n=linkLoss(e.s,der,lk); if(n) loss[e.dk]=(loss[e.dk]||0)+n; }
    for(const s of free){ const n=linkLoss(s,der,lk); if(n) loss[curK]=(loss[curK]||0)+n; }
    return loss; };
  const r=await linkParentDialog('merge',cands,lossFor);
  if(r==null) return;
  const win=cands[r].s.link, lose=linkGroups().get(cands[1-r].s.link);
  if(!lose) return;
  linkHist(new Set(ids));
  for(const e of lose.all){ e.s.link=win; delete e.s.linkParent; }
  for(const s of free){ s.link=win; delete s.linkParent; }
  linkDone(tf('lk.merged','2つのリンクをまとめました（親: 「{name}」）',{name:cands[r].s.label||'Sheet'})); }
/** リンクを解除（list=今の難易度のクリップ）。親を外して2つ以上残れば次の親を選んでもらう */
async function linkUnlink(list){
  list=(list||[]).filter(s=>s&&s.link); if(!list.length) return;
  const tx=linkTxBegin();   // 次の親の画面のキャンセルで、解除をまるごと取り消す
  linkHist(new Set(list.map(s=>s.link))); linkTxMark(tx);
  for(const s of list) linkClear(s);
  const orphans=linkTidy();
  linkDone(tf('lk.unlinked','リンクを解除しました（{n}個）',{n:list.length}));
  if(orphans.length) await linkAskNextParents(orphans,tx); }
/** 子を親にする（右クリック「これを親にする」）。前の親を含む他のメンバーで消える物がある時だけ確認 */
async function linkMakeParent(s){
  const g=linkGroupOf(s); if(!g||!linkIsKid(s)) return;
  const lk=secLk(s), der=linkDerived(s), loss={};
  for(const e of g.all){ if(e.s===s) continue; const n=linkLoss(e.s,der,lk); if(n) loss[e.dk]=(loss[e.dk]||0)+n; }
  if(!await linkConfirmLoss(tf('lk.makeParentTitle','「{name}」をリンクの親にします',{name:s.label||'Sheet'}),loss,lk,'')) return;
  linkHist(new Set([g.id]));
  for(const e of g.all) delete e.s.linkParent;
  s.linkParent=true;
  linkDone(tf('lk.madeParent','「{name}」（{diff}）をリンクの親にしました',{name:s.label||'Sheet',diff:linkDiffName((currentDiffName||'').toLowerCase())})); }
/** 親へジャンプ（親が他の難易度ならその難易度へ切り替える）: 親を選び、再生ヘッドを親の頭へ */
function linkJumpParent(s){
  const g=linkGroupOf(s); if(!g||!g.par){ showErr(t('lk.noParentJump','このリンクには親がありません')); return; }
  const pid=g.par.s.id, lk=secLk(g.par.s);
  if(!g.par.cur){ const i=linkDiffOrder(g.par.dk); if(i>=OUT_DIFFS.length) return; switchDiffByIndex(i); }
  const P=sections.find(x=>x.id===pid); if(!P) return;
  layerSel=new Set([P.id]); musicSelSet=new Set();
  const tr=P.track||0, y=laneY(lk,tr);
  if(y<laneTopOf(lk)||y+laneHt(lk)>laneTopOf(lk)+laneVP(lk)) setScr(lk,tr*laneHt(lk));   // 親のレーンが表示窓の外ならスクロール
  seekEase(P.beat||0);
  stat(tf('lk.jumped','リンクの親「{name}」（{diff}・{lane}）へ移動しました',{name:P.label||'Sheet',diff:linkDiffName((currentDiffName||'').toLowerCase()),lane:laneLabel(lk,tr)})); }
/** 他の難易度の同じ位置（拍・レーン・長さが同じ）のクリップとリンク。s がリンクしていなければ s を親にする */
async function linkOtherDiffs(s){
  if(!s||s.kind==='null') return;
  const lk=secLk(s), curK=(currentDiffName||'').toLowerCase(), b0=s.beat||0, L=s.len||4, tr=s.track||0;
  const g=linkGroupOf(s);
  if(g&&!g.par){ showErr(t('lk.noParent','親の無いリンクには加えられません')); return; }
  const par=g?g.par:{s,dk:curK,cur:true}, der=linkDerived(par.s), rows=[];
  for(const dn of OUT_DIFFS){ const dk=(dn+'Standard.dat').toLowerCase(); if(dk===curK||!projDiffs[dk]) continue;
    const c=(projDiffs[dk].sections||[]).find(x=>x.kind!=='null'&&secLk(x)===lk&&(x.track||0)===tr&&Math.abs((x.beat||0)-b0)<1e-6&&Math.abs((x.len||4)-L)<1e-6);
    if(!c) continue;
    const same=!!(s.link&&c.link===s.link), other=!!(c.link&&!same);
    rows.push({dk,c,same,other,loss:(same||other)?0:linkLoss(c,der,lk)}); }
  if(!rows.length){ stat(t('lk.noSamePos','他の難易度の同じ位置（拍・レーン・長さが同じ）にクリップがありません')); return; }
  const checks=rows.map(r=>({main:tf('lk.diffRow','{diff}「{name}」',{diff:linkDiffName(r.dk),name:r.c.label||'Sheet'}),sub:linkOptSub({s:r.c,dk:r.dk}),
    warn:r.same?t('lk.rowSame','既に同じリンクです'):r.other?t('lk.rowOther','別のリンクに入っています（解除してから）'):(r.loss?linkLossText({[r.dk]:r.loss},lk):''),
    checked:!r.same&&!r.other,disabled:r.same||r.other}));
  if(!rows.some(r=>!r.same&&!r.other)){ stat(t('lk.already','既に同じリンクです')); return; }
  const res=await linkDialog({kind:'diffs',title:t('lk.diffsTitle','他の難易度の同じ位置のクリップとリンク'),
    lines:[g?tf('lk.diffsBodyIn','チェックした難易度のクリップを、このリンク（親: {diff}「{name}」）の子にします。子の今の中身は親の中身で置き換わります。',{diff:linkDiffName(par.dk),name:par.s.label||'Sheet'})
      :tf('lk.diffsBody','このクリップ「{name}」を親にして、チェックした難易度の同じ位置（拍・レーン・長さが同じ）のクリップを子にします。子の今の中身は親の中身で置き換わります。',{name:s.label||'Sheet'})],
    checks,note:t('lk.parentHint','親を編集すると、繋いだ全部（他の難易度も）に反映されます。'),
    buttons:[{label:t('lk.link','リンクする'),value:'ok',pri:true},{label:t('word.cancel','キャンセル'),value:null}]});
  if(res.value!=='ok') return;
  const pick=rows.filter((r,i)=>res.checks[i]&&!r.same&&!r.other); if(!pick.length) return;
  if(!sections.includes(s)) return;
  flushFlatEdits(); snapshot('diffs');
  let id=s.link; if(!id){ id=linkNewId(); s.link=id; s.linkParent=true; }
  for(const r of pick){ r.c.link=id; delete r.c.linkParent; }
  linkDone(tf('lk.linkedDiffs','{n}つの難易度のクリップとリンクしました（{list}）',{n:pick.length,list:pick.map(r=>linkDiffName(r.dk)).join('・')})); }
/** 分割できない時の帯（リンク中は分割不可・解除してから） */
function linkSplitBlocked(s){ hideEditOnlyBand();
  const msg=tf('lk.noSplit','リンク中のクリップ「{name}」は分割できません（リンクを解除してから分割してください）',{name:s.label||'Sheet'});
  linkBand({msg,kind:'split',anchor:linkBandAnchor(),ms:7000,top:hoverPane==='node'?8:50,
    buttons:[{label:t('lk.unlink','リンクを解除'),fn:()=>linkUnlink([sections.find(x=>x.id===s.id)||s])},{label:t('lk.keep','そのまま')}]});
  stat(msg); }
/** 難易度の中身を全部消す前の確認: 他の難易度とリンクしているクリップがあれば断る（消すと親の写しが崩れる・親なら他の難易度まで消える） */
function linkBlocksClear(dk,lk){
  for(const g of linkGroups().values()){ const inD=g.all.some(e=>e.dk===dk&&secLk(e.s)===lk), out=g.all.some(e=>e.dk!==dk);
    if(inD&&out) return true; }
  return false; }
// ============ ボックス構造の全難易度同期（構造=一体、中身=難易度ごと） ============
// クリップは共通ID(gid)で全難易度の対応物と結ばれる。gid無しの旧データは（名前+拍+レーン+長さ）で照合
function clipRef(s){ return {gid:s.gid,label:s.label,beat:s.beat||0,track:s.track||0,len:s.len||4}; }
// 伝播ヘルパ群(eachOtherDiff/propagateLights/propSplit〜propCreate)は撤去（2026-07-05ヘルバ様確定「箱ごと難易度別」）
function splitSectionAt(s,atAbsBeat,quiet){ if(s.kind==='null') return;   // quiet=履歴/通知を抑止（一括分割で外側が1回だけ積む）
  const local=beatTidy(atAbsBeat-(s.beat||0)), L=s.len||4; if(local<=1e-6||local>=L-1e-6) return;   // 3連符の拍の最後の桁のずれは目盛りへ（後ろのクリップの頭の物が -1e-16 で隠れないように）
  if(s.link){ linkSplitBlocked(s); return; }   // リンク中は分割できない（解除してから）
  if(!quiet) snapshot('node');
  if(!s.gid) s.gid='g'+(++_nid);
  const ref0=clipRef(s);
  const right={...s,id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),gid:'g'+(++_nid),beat:beatTidy((s.beat||0)+local),len:beatTidy(L-local),label:(s.label||'')+"'",col:pickStripCol(),colHex:null,content:{}};   // 後ろ半分は別の色（任意色指定も引き継がない）
  const nc={};
  for(const k in _LCT){ const arr=(s.content&&s.content[k])||[];
    nc[k]=arr.filter(it=>(it[_LCT[k][0]]??0)<local-1e-6).map(it=>({...it}));
    right.content[k]=arr.filter(it=>(it[_LCT[k][0]]??0)>=local-1e-6).map(it=>{ const o={...it}; for(const f of _LCT[k]) o[f]=beatTidy((o[f]??0)-local); return o; }); }
  s.content=nc; s.len=local;
  const i=sections.indexOf(s); sections.splice(i+1,0,right);
  layerSel=new Set(); musicSelSet=new Set();   // カット後は全選択解除
  compileLayersToFlat(); metaDirty=true; if(!quiet) stat('クリップを分割しました'); }
function cutClipAtMarkers(s){   // クリップ範囲内の全マーカー拍で一括分割（マーカーが何個あっても全部）
  if(!s||s.kind==='null') return;
  const b0=s.beat||0, b1=b0+(s.len||4);
  const ms=[...new Set(markers.map(m=>m.beat).filter(b=>b>b0+1e-6&&b<b1-1e-6))].sort((a,b)=>a-b);
  if(!ms.length){ stat('このクリップ内にマーカーがありません'); return; }
  if(s.link){ linkSplitBlocked(s); return; }   // リンク中は分割できない（履歴も積まない）
  snapshot('node');
  for(let i=ms.length-1;i>=0;i--) splitSectionAt(s,ms[i],true);   // 大きい拍から分割＝左側sは常にb0始点のまま有効に切れる
  layerSel=new Set(); musicSelSet=new Set();
  compileLayersToFlat(); metaDirty=true; stat(tf('msg.cutByMarkers','{n}個のマーカーで分割しました',{n:ms.length})); }
function mergeLayerSel(){ const sel=sections.filter(x=>layerSel.has(x.id)&&x.kind!=='null');
  if(sel.length<2){ stat('結合するにはクリップを2つ以上選択してください'); return; }
  // 同じ種別(notes同士/light同士)なら、別トラック・離れていても・時間が重なっていても1つに結合（重なった拍のノーツはそのまま重なる＝重複チェックで検知）
  const byGrp=new Map();
  for(const c of sel){ const k=secLk(c); if(!byGrp.has(k)) byGrp.set(k,[]); byGrp.get(k).push(c); }
  const merges=[];
  for(const arr of byGrp.values()){ if(arr.length<2) continue;
    arr.sort((a,b)=>(a.beat||0)-(b.beat||0));
    merges.push(arr); }
  if(!merges.length){ stat('結合できるクリップがありません（同じ種別を2つ以上選択）'); return; }
  if(merges.some(run=>run.some(c=>c.link))){ showErr(t('lk.noMerge','リンク中のクリップは結合できません（リンクを解除してから結合してください）')); return; }
  snapshot('node');
  const newSel=new Set([...layerSel]);
  for(const run of merges){
    for(const c of run) if(!c.gid) c.gid='g'+(++_nid);
    const start=run[0].beat||0, end=Math.max(...run.map(c=>(c.beat||0)+(c.len||4)));   // 最遠端（重なり時は最後尾でなく全クリップの最大終端）
    const lk=secLk(run[0]), len=end-start;
    const content={}; for(const k in _LCT) content[k]=[];
    for(const c of run){ const off=(c.beat||0)-start; for(const k in _LCT){ for(const it of ((c.content&&c.content[k])||[])){ const o={...it}; for(const f of _LCT[k]) o[f]=(o[f]??0)+off; content[k].push(o); } } }
    const ids=new Set(run.map(c=>c.id));
    sections=sections.filter(x=>!ids.has(x.id));   // 先に構成クリップを除去＝重なり判定の対象外にする（他クリップは一切触らない）
    let tr=Math.min(...run.map(c=>c.track||0)), N=laneCountOf(lk);   // 他トラックを動かさず、マージ結果だけ空いている一番下の段へ
    for(let t=N-1;t>=0;t--){ if(!laneOverlaps(start,len,lk,t)){ tr=t; break; } }
    const merged={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),gid:'g'+(++_nid),beat:start,len,track:tr,lk,
      col:run[0].col,colHex:run[0].colHex||null,label:run[0].label,kind:'sheet',content};
    sections.push(merged);
    for(const id of ids) newSel.delete(id);
    newSel.add(merged.id); }
  layerSel=newSel; relinkDiffEdges(); compileLayersToFlat(); metaDirty=true; stat('クリップを結合しました'); }
function deleteLayerSel(tx){ if(!layerSel.size) return;   // tx=呼ぶ側で先に取った控え（カット＝クリップボードを入れる前・右クリックの削除＝選択を変える前。次の親の画面のキャンセルで戻す）
  const lkIds=new Set(sections.filter(x=>layerSel.has(x.id)&&x.link).map(x=>x.link));   // リンクのメンバーを消す＝他の難易度の親・子の付け外しも変わり得る
  if(lkIds.size){ tx=tx||linkTxBegin(); linkHist(lkIds); linkTxMark(tx); } else snapshot('node');
  const _refs=sections.filter(x=>layerSel.has(x.id)).map(s=>{ if(!s.gid) s.gid='g'+(++_nid); return clipRef(s); });
  sections=sections.filter(x=>!layerSel.has(x.id)); layerSel=new Set();
  relinkDiffEdges();   // 消えたIDへの配線を残さない（配置ガードの誤爆防止）
  const orphans=lkIds.size?linkTidy():[];   // 1つだけ残ったリンクは外す・親を消して2つ以上残れば次の親を選んでもらう
  compileLayersToFlat(); metaDirty=true; stat('クリップを削除しました');
  if(orphans.length) linkAskNextParents(orphans,tx); }
// ---- song(Music)とレイヤークリップの同時移動（同じ拍だけ連動） ----
function shiftMusicSelBeat(d){   // 選択中のMusicセグメント（分割/未分割）を拍dだけ相対移動
  if(!musicSelSet.size||!d) return;
  // 0拍より左はグループ全体で停止＝先頭が0に達したら止める（旧: 個別クランプで2個目以降が0に重なる不具合）
  if(musicSegs){
    let minB=Infinity; for(const j of musicSelSet) if(musicSegs[j]) minB=Math.min(minB,musicSegs[j].beat||0);
    if(minB!==Infinity&&minB+d<0) d=-minB;
    if(!d) return;
    for(const j of musicSelSet) if(musicSegs[j]) musicSegs[j].beat=(musicSegs[j].beat||0)+d;
  }
  else if(musicSelSet.has(0)) musicBeat=Math.max(0,musicBeat+d);
  metaDirty=true;
}
function shiftSelLayersBeat(d){   // 選択中のレイヤークリップを拍dだけ相対移動（レーン不変）。他クリップと重なるならfalseで一切不適用
  const grp=sections.filter(x=>layerSel.has(x.id)); if(!grp.length||!d) return true;
  // 0拍より左はグループ全体で停止＝先頭が0に達したら止める（旧: 個別クランプで2個目以降が0に重なる不具合）
  { let minB=Infinity; for(const x of grp) minB=Math.min(minB,x.beat||0);
    if(minB!==Infinity&&minB+d<0) d=-minB;
    if(!d) return true; }
  const gids=new Set(grp.map(x=>x.id));
  for(const x of grp){ const tb=(x.beat||0)+d;   // dはグループでクランプ済み＝個別クランプ不要
    if(laneOverlaps(tb,x.len||4,secLk(x),x.track||0,gids)) return false; }
  const moves=grp.map(x=>({x,ob:x.beat||0,ot:x.track||0,L:x.len||4,nb:(x.beat||0)+d}));
  const shift=(arr,f,f2)=>{ for(const it of arr){ const t=it[f]??0;   // ドラッグ中の3D/プレビュー追従（layerDragと同じ流儀）
    for(const m2 of moves){ if((it._tr||0)===m2.ot&&t>=m2.ob-1e-6&&t<m2.ob+m2.L-1e-6){
      it[f]=t+(m2.nb-m2.ob); if(f2&&it[f2]!=null) it[f2]+=(m2.nb-m2.ob); break; } } } };
  shift(notes,'beat'); shift(bombs,'beat'); shift(walls,'beat'); shift(lightEvents,'beat'); shift(arcs,'b','tb'); shift(chains,'b','tb');
  lightEvents.sort((a,b)=>a.beat-b.beat);
  for(const m2 of moves){ m2.x.beat=m2.nb; }
  return true;
}
let _ndMouseY=-1;   // NLE上のマウスy（レーン特定用。-1=NLE外）
function toggleLaneState(kind, lk, tr){   // レーンのロック(l)/ミュート(m)/ソロ(s)を切替（ボタンとキーで共用）
  const set=kind==='s'?layerSoloS:kind==='m'?layerMuteS:layerLockS, key=lk+tr;
  set.has(key)?set.delete(key):set.add(key);
  if(kind==='s'&&set.has(key)) layerMuteS.delete(key);   // ソロとミュートは同レーンで同時ONにしない（排他）
  if(kind==='m'&&set.has(key)) layerSoloS.delete(key);
  if(kind==='l'&&set.has(key)){ for(const o of [...selection]) if(objLockedN(o)) selection.delete(o);   // ロックしたレーンの選択は解除
    for(const ev of [...lightSelection]) if(objLockedL(ev)) lightSelection.delete(ev); }
  rebuild();
  stat(tf('msg.laneState','{lane} を{state}',{lane:laneLabel(lk,tr),state:kind==='s'?(layerSoloS.has(key)?t('word.solo','ソロ'):t('word.unsolo','ソロ解除')):kind==='m'?(layerMuteS.has(key)?t('word.mute','ミュート'):t('word.unmute','ミュート解除')):(layerLockS.has(key)?t('word.lock','ロック'):t('word.unlock','ロック解除'))}));
}
// ---- 単独編集（Edit only・2026-10-19）: 溝の2段目のスイッチ・Eキー・3Dの帯のボタンで切り替える ----
// ノーツのレーンだけ。1つだけオン（排他）・オンのレーンをもう一度押すと全部オフ（今までどおり自由に置ける）。
// 切り替えは履歴に積まず、未保存にもしない（projSig に入れない＝view と同じ扱い）。ロック中のレーンを単独編集にした時だけロックを外す（ロックは未保存の対象）
function setEditOnly(tr){
  if(tr!=null&&!(Number.isInteger(tr)&&tr>=0&&tr<notesLanes)) return;
  if(tr===editOnlyTr){ hideEditOnlyBand(); return; }
  if(pasteFollow) confirmPasteFollow();   // 貼り付けの追従中は確定してから（追従中の物が触れないレーンに残らないように）
  editOnlyTr=tr;
  let unlocked=false;
  if(tr!=null){
    unlocked=layerLockS.delete('n'+tr);   // 単独編集にしたレーンがロック中ならロックを外す
    for(const o of [...selection]) if(objLockedN(o)) selection.delete(o);   // 他のレーンの選択は外す（ロックした時と同じ）
    if(!selection.size) gizmoMode=null; }
  hideEditOnlyBand(); syncEditOnlyUI();
  stat(tr==null?t('eo.off','単独編集をオフにしました')
    :unlocked?tf('eo.onUnlocked','{lane} を単独編集にしました（ロックを外しました）',{lane:laneLabel('n',tr)})
    :tf('eo.on','{lane} を単独編集にしました',{lane:laneLabel('n',tr)}));
}
function toggleEditOnly(tr){ setEditOnly(editOnlyTr===tr?null:tr); }
/** 単独編集のレーンに置けない理由（置ける時は ''）: ロック中・ミュート中・他のレーンのソロで見えない */
function editOnlyBlockMsg(){
  if(editOnlyTr==null) return '';
  const lane=laneLabel('n',editOnlyTr);
  if(layerLockS.has('n'+editOnlyTr)) return tf('eo.blkLock','単独編集の {lane} はロック中のため置けません',{lane});
  if(layerMuteS.has('n'+editOnlyTr)) return tf('eo.blkMute','単独編集の {lane} はミュート中のため置けません',{lane});
  if(!layerVisible('n',editOnlyTr)) return tf('eo.blkSolo','単独編集の {lane} は他のレーンのソロで見えないため置けません',{lane});
  return ''; }
function editOnlyRefuse(){ const m=editOnlyBlockMsg(); if(!m) return false; showErr(m); return true; }   // 置けなければ知らせて true
// 他のレーンの物をクリックした時の小さな帯（3Dの上・画面を塞がない・少しで消える）。クリック自体は何もしない
const EO_BAND_MS=6000;
let _eoBandT=null, _eoBandTr=null;
function showEditOnlyBand(o){
  const el=document.getElementById('eoBand'); if(!el||editOnlyTr==null||!o) return;
  hideLinkBand();   // リンクの帯と同じ場所なので重ねない
  const tr=o._tr||0, lane=laneLabel('n',tr); _eoBandTr=tr;
  el.querySelector('.eoMsg').textContent=tf('eo.band','このノーツは {lane} にあります（単独編集: {cur}）',{lane,cur:laneLabel('n',editOnlyTr)});
  el.querySelector('.eoSw').textContent=tf('eo.bandSw','{lane} を単独編集にする',{lane});
  el.querySelector('.eoOff').textContent=t('eo.bandOff','単独編集をオフ');
  el.querySelector('.eoKeep').textContent=t('eo.bandKeep','そのまま');
  el.classList.add('on'); armEditOnlyBand(EO_BAND_MS);
  stat(el.querySelector('.eoMsg').textContent); }
function armEditOnlyBand(ms){ clearTimeout(_eoBandT); _eoBandT=setTimeout(hideEditOnlyBand,ms); }
function hideEditOnlyBand(){ clearTimeout(_eoBandT); _eoBandT=null; const el=document.getElementById('eoBand'); if(el) el.classList.remove('on'); }
{ const el=document.getElementById('eoBand'); if(el){
    el.querySelector('.eoSw').addEventListener('click',()=>{ if(_eoBandTr!=null) setEditOnly(_eoBandTr); else hideEditOnlyBand(); });
    el.querySelector('.eoOff').addEventListener('click',()=>setEditOnly(null));
    el.querySelector('.eoKeep').addEventListener('click',hideEditOnlyBand);
    el.addEventListener('pointerenter',()=>clearTimeout(_eoBandT));   // 帯の上にマウスがある間は消さない
    el.addEventListener('pointerleave',()=>{ if(el.classList.contains('on')) armEditOnlyBand(2500); });
    el.addEventListener('pointerdown',e=>e.stopPropagation()); } }   // 下の3Dビューの操作（中ドラッグの回転など）を始めない
// 3Dの隅の「✎ 単独編集: Notes n」（毎フレーム。変わった時だけ書き換える）。範囲選択で他のレーンの物を外した時は、その数を少しの間だけ添える
let _eoNote=null, _eoIndKey=null;
function noteEditOnly(msg){ _eoNote={msg,until:performance.now()+3500}; syncEditOnlyUI(); }
function syncEditOnlyUI(){
  const on=editOnlyTr!=null&&!lightMode;   // LIGHTINGでは出さない（ライトには効かないため）
  if(_eoNote&&performance.now()>_eoNote.until) _eoNote=null;
  const main=on?'✎ '+tf('eo.ind','単独編集: {lane}',{lane:laneLabel('n',editOnlyTr)}):'', note=on&&_eoNote?_eoNote.msg:'';
  const key=main+'|'+note; if(key===_eoIndKey) return; _eoIndKey=key;
  if(!on) hideEditOnlyBand();
  const el=document.getElementById('eoInd'); if(!el) return;
  el.classList.toggle('on',on);
  el.querySelector('.eoIndMain').textContent=main;
  const ne=el.querySelector('.eoIndNote'); ne.textContent=note; ne.style.display=note?'':'none'; }
let layerPaste=null;   // NLEクリップのペースト・ゴースト（マウス追従→クリックで確定 / Esc・右クリックで取消）
function layerPasteFit(items, at){   // グループごとに重ならない空きレーンシフトを求める（見つからなければnull）
  // 今のレーンに空きが無ければ、一番上に足すレーンの数 add[kind] も求める（3Dで置く時・MEDIAのドロップと同じく足して入れる・2026-10-20。
  // レーンの既定が1本になり、重なる位置へ貼るたびに断らないため）。dtBy[kind] は足した後の段の番号でのずらし（足すと今のクリップは add 段下がる）
  const dtBy={add:{n:0,l:0}};
  for(const kind of ['n','l']){ const its=items.filter(i2=>(i2.lk||'n')===kind);
    if(!its.length){ dtBy[kind]=0; continue; }
    const N0=laneCountOf(kind), minT=Math.min(...its.map(i2=>i2.track)), maxT=Math.max(...its.map(i2=>i2.track));
    dtBy[kind]=null;
    for(let k=0;k<=LANE_MAX-N0&&dtBy[kind]==null;k++){ const N=N0+k;
      const cand=[0]; for(let a=1;a<N;a++){ cand.push(a,-a); }
      for(const sh of cand){ if(minT+sh<0||maxT+sh>N-1) continue;
        let ok2=true; for(const it of its){ const t0=it.track+sh-k; if(t0>=0&&laneOverlaps(at+it.rel,it.len,kind,t0)){ ok2=false; break; } }   // t0<0＝足すレーン（空き）
        if(ok2){ dtBy[kind]=sh; dtBy.add[kind]=k; break; } } } }
  return dtBy;
}
/** クリップボードの各項目のコピー元（今もあるもの）: [{s,dk,cur}|null]（消した・種類が違う物は null） */
function linkClipSrcs(cb){ cb=cb||layerClipboard; if(!cb) return []; const curK=(currentDiffName||'').toLowerCase();
  return cb.items.map(it=>{ if(!it.src||!cb.dk) return null;
    const secs=cb.dk===curK?sections:((projDiffs[cb.dk]&&projDiffs[cb.dk].sections)||[]);
    const s=secs.find(x=>x.id===it.src&&x.kind!=='null');
    return s&&secLk(s)===(it.lk||'n')?{s,dk:cb.dk,cur:cb.dk===curK}:null; }); }
/** 貼り付けの追従を始める。link=true: リンクして貼り付け（Ctrl+Shift+V）／未指定: 別の難易度でコピーした物なら「繋ぐ／切る」を毎回選ぶ */
async function startLayerPaste(link){ if(!layerClipboard||!layerClipboard.items.length){ stat('クリップボードが空です'); return; }
  const cb=layerClipboard, curK=(currentDiffName||'').toLowerCase(), have=linkClipSrcs(cb).some(Boolean);
  if(link&&!have){ showErr(t('lk.pasteNoSrc','コピー元のクリップが見つからないため、リンクして貼り付けできません（普通の貼り付けは Ctrl+V）')); return; }
  if(link==null&&cb.dk&&cb.dk!==curK&&have){
    const r=await linkDialog({kind:'paste',title:tf('lk.pasteTitle','{diff} でコピーしたクリップを貼り付けます',{diff:linkDiffName(cb.dk)}),
      lines:[t('lk.pasteBody','コピー元のクリップと繋ぎますか？ 繋ぐと、貼り付けたクリップはコピー元（コピー元が子ならその親）の子になり、親の編集が反映されます。')],
      buttons:[{label:t('lk.pasteLink','繋ぐ（リンク）'),value:'link',pri:true},{label:t('lk.pastePlain','切る（普通に貼り付け）'),value:'plain'},{label:t('word.cancel','キャンセル'),value:null}]});
    if(r.value==null) return;
    link=r.value==='link'; }
  const at=Math.max(0,snapV(tlHoverBeat??cur));
  layerPaste={items:cb.items, at, dtBy:layerPasteFit(cb.items, at), link:!!link, cb};
  metaDirty=true; stat(link?t('lk.pasteStart','リンクして貼り付け — マウスで位置決め → クリックで確定 / Esc取消'):'クリップを貼り付け — マウスで位置決め → クリックで確定 / Esc取消'); }
function updateLayerPaste(beat){ if(!layerPaste) return; layerPaste.at=Math.max(0,snapV(beat)); layerPaste.dtBy=layerPasteFit(layerPaste.items, layerPaste.at); metaDirty=true; }
function commitLayerPaste(){ if(!layerPaste) return;
  const {items,at,dtBy}=layerPaste;
  if(dtBy.n==null||dtBy.l==null){ stat('⚠ ここは空きレーンがありません（別の位置へ / Escで取消）'); return; }   // 置けない位置ではゴーストを残す
  // リンクして貼り付け: 貼った物をコピー元（コピー元が子ならその親）の子にする。コピー元がリンクしていなければ親にする
  //（コピー元が他の難易度にあって親になる時は、その難易度も変わる＝全難易度の履歴）
  const lkSrc=layerPaste.link?linkClipSrcs(layerPaste.cb):[];
  const addN=(dtBy.add&&dtBy.add.n)||0, addL=(dtBy.add&&dtBy.add.l)||0;   // 空きが無い時は一番上にレーンを足して貼る（layerPasteFit）
  if(addN||addL){ flushFlatEdits(); snapshot('diffs'); }   // レーンを足すと全難易度のクリップがずれる＝全難易度の履歴
  else if(layerPaste.link){ flushFlatEdits(); snapshot(lkSrc.some(e=>e&&!e.cur&&!e.s.link)?'diffs':'node'); } else snapshot('node');
  for(let i=0;i<addN;i++) laneAdd('n');
  for(let i=0;i<addL;i++) laneAdd('l');
  const newSel=new Set(); let nLinked=0;
  items.forEach((it,i)=>{ const kind=it.lk||'n';
    const sec={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:beatTidy(at+it.rel),track:it.track+dtBy[kind],lk:kind,len:it.len,
      label:it.label,col:pickStripCol(),colHex:null,kind:'sheet',content:structuredClone(it.content)};
    const e=lkSrc[i]; if(e){ if(!e.s.link){ e.s.link=linkNewId(); e.s.linkParent=true; } sec.link=e.s.link; nLinked++; }
    sections.push(sec); newSel.add(sec.id); });
  const wasLink=layerPaste.link;
  layerSel=newSel; layerPaste=null; if(nLinked) _linkVer++; relinkDiffEdges(); compileLayersToFlat(); metaDirty=true;
  stat(wasLink?tf('lk.pasted','リンクして貼り付けました ×{n}（拍 {at}）',{n:nLinked,at}):tf('msg.clipPaste','クリップを貼り付け ×{n}（拍 {at}）',{n:items.length,at})); }
function cancelLayerPaste(){ if(!layerPaste) return; layerPaste=null; metaDirty=true; stat('貼り付けを取り消しました'); }
ndcv.addEventListener('pointerdown', e=>{
  if(layerPaste){ if(e.button===0){ e.preventDefault(); commitLayerPaste(); } return; }   // ゴースト追従中: 左クリックで確定（他ボタンは無視＝右クリックはcontextmenuで取消）
  selWatch('node');   // 選択の変化を1動作として履歴へ
  const r=ndcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;   // songとの同時選択を保つため、ここでは音楽選択を一律解除しない（単独クリック時のみ下で解除）
  if(e.button===1&&!e.ctrlKey&&!e.altKey&&!e.metaKey){ e.preventDefault();   // パン=中ドラッグ（素/Shift併用可・Ctrl/Alt/Metaは無効）。上下はカーソルのあるグループ（Notes/Light別・Musicはなし）
    const la0=(sy>=LRULER)?laneAtY(sy):null;
    layerPan={sx,sy,startB0:tlWindow(cur).b0,lk:la0?la0.lk:null,sc0:la0?scrOf(la0.lk):0};
    try{ndcv.setPointerCapture(e.pointerId);}catch(_){} return; }
  if(sx<LGUT){                                   // 溝内: L(ロック)/S(ソロ)/M(ミュート)ボタン・2段目の単独編集のスイッチ
    if(e.button===0){ const b=_lgBtns.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h);
      if(b) toggleLaneState(b.kind, b.lk, b.t);
      else { const eb=_eoBtns.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h); if(eb) toggleEditOnly(eb.t); } }
    return; }
  if(sy>=LRULER-MKRH&&sy<LRULER){   // マーカー帯: マーカーのドラッグのみ。ここでは再生ヘッドをジャンプさせない（シークは上の数字ルーラーだけ）
    if(e.button===0){ const hit=_mkRects.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h)
        ||(()=>{ let best=null,bd=8; for(let i2=0;i2<markers.length;i2++){ const d=Math.abs(lBeatToX(markers[i2].beat)-sx); if(d<bd){ bd=d; best={i:i2}; } } return best; })();
      if(hit){ markerDrag={m:markers[hit.i],moved:false}; try{ndcv.setPointerCapture(e.pointerId);}catch(_){} } }
    return; }
  if(sy>=LRULER-MKRH-TPRH&&sy<LRULER-MKRH){      // テンポパート帯: 追加/編集は右クリックかダブルクリックのみ（左クリック単発では何もしない・シークもさせない）
    return; }
  if(sy<LRULER-MKRH){                            // 数字ルーラー（マーカー帯より上）=シーク（Premiere/DaVinciと同じ。ドラッグでスクラブ）
    if(e.button!==0) return;
    { const rv=reviewMarkAt(sx,sy); if(rv){ if(reviewPanel) reviewPanel.focus(rv.id); return; } }   // 審査の指摘の印＝一覧のその項目へ（シークしない）
    { const rm=replayMarksAt(sx,sy); if(rm){ rpMarkSeek(rm[0].beat); return; } }   // REPLAY の点の印＝その位置へ（スナップしない＝出来事の拍そのもの）
    headGrab(e.clientX,ndcv);   // 再生中なら、つかんでいる間だけ止めて離した所から続ける
    try{ndcv.setPointerCapture(e.pointerId);}catch(_){} return; }
  const s=clipAtLayer(sx,sy);
  if(layerRazor){ if(s) splitSectionAt(s,snapV(lXToBeat(sx))); return; }   // 分割位置はスナップ幅に揃える（C＝再生ヘッドでのカットと同じ。以前はクリック位置そのままで拍4.15等の半端な所で切れた）
  if(e.button!==0) return;
  { const sw=_clipSw.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h);   // 色スウォッチ=既存ピッカーで色変更
    if(sw){ const sec=sections.find(x2=>x2.id===sw.id);
      if(sec) ndColorEdit(stripColOf(sec),hex=>{ clipHist(sec); if(!sec.gid) sec.gid='g'+(++_nid);
        sec.colHex=hex; linkCopyProps(sec); metaDirty=true; },{x:sw.x,y:sw.y+14,h:0});
      return; } }
  { const eh=clipEdgeAt(sx,sy);                            // 端ドラッグ=トリム（左右端±4px）
    if(eh&&eh.s.kind!=='null'&&eh.side==='l'&&linkIsKid(eh.s)){   // リンクの子は右端のトリムだけ（中身の頭＝親の頭を動かさない）
      linkBandKid(eh.s,tf('lk.noLeftTrim','リンクの子「{name}」は右端だけトリムできます（左端は親で）',{name:eh.s.label||'Sheet'})); return; }
    if(eh&&eh.s.kind!=='null'){ if(!eh.s.gid) eh.s.gid='g'+(++_nid);
      const origC={}; for(const k2 in _LCT) origC[k2]=((eh.s.content&&eh.s.content[k2])||[]).map(it=>_LCT[k2].map(f=>it[f]??0));   // 中身の元拍（左トリム中の絶対位置固定用）
      layerResize={s:eh.s,side:eh.side,origBeat:eh.s.beat||0,origLen:eh.s.len||4,ref:clipRef(eh.s),origC,
        pre:dumpDomain('node')};   // 履歴は確定時に「実際に変化した場合だけ」積む（クリックだけでRedoが消える汚染の防止）
      try{ndcv.setPointerCapture(e.pointerId);}catch(_){} return; } }
  if(!s){ layerBand={x0:sx,y0:sy,x1:sx,y1:sy,add:e.shiftKey,moved:false};   // 空き左ドラッグ=範囲選択（クリックのみ=解除）
    try{ndcv.setPointerCapture(e.pointerId);}catch(_){} return; }
  if(e.shiftKey){ layerSel.has(s.id)?layerSel.delete(s.id):layerSel.add(s.id); }   // Shift=追加（song選択は維持＝同時選択）
  else if(!layerSel.has(s.id)){ layerSel=new Set([s.id]); musicSelSet=new Set(); }   // 単独クリック=このクリップのみ（song選択も解除）。既選択の掴み直しはグループ維持
  layerDrag={grabBeat:lXToBeat(sx)-(s.beat||0), s, moved:false,
    orig:sections.filter(x=>layerSel.has(x.id)||x===s).map(x=>{ if(!x.gid) x.gid='g'+(++_nid); return {id:x.id,ref:clipRef(x)}; })};   // 移動前の位置（全難易度伝播用）
  try{ndcv.setPointerCapture(e.pointerId);}catch(_){} });
ndcv.addEventListener('pointermove', e=>{
  const r=ndcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  _ndMouseY=sy;   // L/M/Sショートカット用にマウスyを記録
  tlSeekHover=null;
  { _ndEoHover=sx<LGUT&&_eoBtns.some(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h);   // 単独編集の帯の上（指のカーソル）
    const rv=sy<LRULER-MKRH-TPRH?reviewMarkAt(sx,sy):null; _ndRvHover=!!rv;   // 審査の指摘の印の上（指のカーソル・文の頭をツールチップに）
    const rm=!rv&&sy<LRULER-MKRH-TPRH?replayMarksAt(sx,sy):null; if(rm) _ndRvHover=true;   // REPLAY の点の印の上（時刻・種類をツールチップに）
    const tip=_ndEoHover   // 単独編集の帯の説明（キャンバスに描いた部品なので title で出す）
      ?t('nle.editOnlyTip','このレーンだけを編集 — 3Dの編集はこのレーンだけに入ります。他のレーンは編集できません'):rv&&reviewPanel?reviewPanel.tipOf(rv.id):rm?rpMarksTip(rm):'';
    if(ndcv.title!==tip){ if(tip) ndcv.title=tip; else ndcv.removeAttribute('title'); } }
  if(layerPaste){ tlHoverBeat=(sx>=LGUT&&sy>=LRULER)?Math.max(0,snapV(lXToBeat(sx))):null; if(tlHoverBeat!=null) updateLayerPaste(tlHoverBeat); return; }   // ゴースト追従
  if(markerDrag){ const nb=Math.max(0,snapV(lXToBeat(sx)));   // マーカードラッグ中は拍だけ更新
    if(nb!==markerDrag.m.beat){ if(!markerDrag.moved) snapshot('node');   // 最初に実際に動く直前に1回だけ履歴（以前は積まず、Undoで前の操作が取り消されていた）
      markerDrag.m.beat=nb; markerDrag.moved=true; metaDirty=true; }
    return; }
  tlHoverBeat=(sx>=LGUT&&sy>=LRULER)?Math.max(0,snapV(lXToBeat(sx))):null;   // 黄ライン（マウス拍）
  if(!hdGrab&&!e.buttons&&!_ndRvHover&&sx>=LGUT&&sy<LRULER-MKRH-TPRH) tlSeekHover=Math.max(0,snapV(lXToBeat(sx)));   // 数字の目盛りの上（審査の指摘・REPLAY の印の上は除く）
  _ndEdgeHover=!layerDrag&&!layerBand&&!hdGrab&&(layerResize!=null||!!clipEdgeAt(sx,sy));   // 端ホバー=ew-resize
  _ndClipHover=!layerBand&&!hdGrab&&!_ndEdgeHover&&!!clipAtLayer(sx,sy);   // 本体ホバー=掌
  if(layerResize){ const s=layerResize.s, mn=Math.max(snap,0.25);
    const others=sections.filter(x2=>x2!==s&&secLk(x2)===secLk(s)&&(x2.track||0)===(s.track||0)&&x2.kind!=='null');
    if(layerResize.side==='r'){
      let nl=snapV(lXToBeat(sx))-(s.beat||0);
      let lim=Infinity; for(const o2 of others){ const ob=o2.beat||0; if(ob>=(s.beat||0)+mn-1e-6&&ob<lim) lim=ob; }   // 右隣を越えない
      s.len=beatTidy(Math.max(mn,Math.min(nl,lim-(s.beat||0))));   // 3連符の拍の引き算の最後の桁のずれは目盛りへ（beatTidy）
    } else {
      let nb=Math.max(0,snapV(lXToBeat(sx)));
      let lim=0; for(const o2 of others){ const oe=(o2.beat||0)+(o2.len||4); if(oe<=layerResize.origBeat+1e-6&&oe>lim) lim=oe; }   // 左隣を越えない
      nb=Math.max(lim,Math.min(nb,layerResize.origBeat+layerResize.origLen-mn));
      s.len=beatTidy(layerResize.origLen-(nb-layerResize.origBeat)); s.beat=nb;
      const dT=nb-layerResize.origBeat;                        // 中身は絶対位置に固定表示（端だけが動く）
      for(const k2 in _LCT){ const arr=(s.content&&s.content[k2])||[], ov=layerResize.origC[k2], fs=_LCT[k2];
        for(let i2=0;i2<arr.length;i2++){ for(let j2=0;j2<fs.length;j2++) arr[i2][fs[j2]]=beatTidy(ov[i2][j2]-dT); } }   // 新しい頭の物が -1e-16 で隠れないように
    }
    return; }
  if(hdGrab) return;   // 目盛りをつかんでいる間（位置は headPut が入れる）
  if(layerBand){ layerBand.x1=sx; layerBand.y1=sy;
    if(Math.abs(sx-layerBand.x0)+Math.abs(sy-layerBand.y0)>3) layerBand.moved=true; return; }
  if(layerDrag){
    let nb=snapV(lXToBeat(sx)-layerDrag.grabBeat);   // 移動は常にスナップ幅（Shiftスムーズ移動は廃止=1/60拍等の事故防止）。0クランプはグループ単位で下記
    const la=laneAtY(sy), lk0=secLk(layerDrag.s);
    let d=nb-(layerDrag.s.beat||0);
    const dt=(la.lk===lk0?la.gi-(layerDrag.s.track||0):0);   // レーン移動は同グループ内のみ（継ぎ目は跨げない）
    const grp=sections.filter(x=>layerSel.has(x.id)); if(!grp.includes(layerDrag.s)) grp.push(layerDrag.s);
    // 0拍より左は「グループ全体」で停止＝先頭クリップが0に達したらそれ以上動かさない（相対間隔を保つ）。
    // 旧: 各クリップを個別に Math.max(0,..) → 負になる分が全部0へ集まり2個目以降が重なる不具合（ヘルバ様報告 2026-07-15）
    { let minB=Infinity;
      for(const x of grp) minB=Math.min(minB,x.beat||0);
      if(musicSelSet.size){ if(musicSegs){ for(const j of musicSelSet) if(musicSegs[j]) minB=Math.min(minB,musicSegs[j].beat||0); }
        else if(musicSelSet.has(0)) minB=Math.min(minB,musicBeat); }   // 同時選択のMusicも含めて止める＝ズレ防止
      if(minB!==Infinity&&minB+d<0) d=-minB; }
    const gids=new Set(grp.map(x=>x.id));
    const clampT=x2=>Math.max(0,Math.min(laneCountOf(secLk(x2))-1,(x2.track||0)+dt));
    let ok=true;                                             // 移動先が重なるならこのステップは適用しない（ドラッグ中も重ねて表示しない）
    for(const x of grp){ const tb=(x.beat||0)+d;             // dはグループでクランプ済み＝個別クランプ不要
      if(laneOverlaps(tb,x.len||4,secLk(x),clampT(x),gids)){ ok=false; break; } }
    if(ok){
      // 移動対象クリップ範囲のフラットも同時に平行移動 → 3Dビューがドラッグ中リアルタイム追従（全再構築なしで軽量）
      const moves=grp.map(x=>({x,ob:x.beat||0,ot:x.track||0,L:x.len||4,
        nb:(x.beat||0)+d,nt:clampT(x)}));
      if(!moves.some(m2=>m2.nb!==m2.ob||m2.nt!==m2.ot)) return;   // 位置もレーンも変わらない（拍0で止まっている等）＝状態も履歴も変えない
      if(!layerDrag.moved){ snapshot('node'); layerDrag.moved=true; }   // 最初に実際に動く直前に1回だけ履歴（以前は動かなくても積み、Undoが空振りした）
      const shift=(arr,f,f2)=>{ for(const it of arr){ const t=it[f]??0;
        for(const m2 of moves){ if((it._tr||0)===m2.ot&&t>=m2.ob-1e-6&&t<m2.ob+m2.L-1e-6){
          it[f]=t+(m2.nb-m2.ob); if(f2&&it[f2]!=null) it[f2]+=(m2.nb-m2.ob); it._tr=m2.nt; break; } } } };
      shift(notes,'beat'); shift(bombs,'beat'); shift(walls,'beat'); shift(lightEvents,'beat'); shift(arcs,'b','tb'); shift(chains,'b','tb');
      lightEvents.sort((a,b)=>a.beat-b.beat);
      for(const m2 of moves){ m2.x.beat=m2.nb; m2.x.track=m2.nt; }
      if(musicSelSet.size) shiftMusicSelBeat(d);   // songを同時選択している場合は同じ拍だけ連動（レーン移動時も拍dのみ適用）
    }
    return; }
  if(layerPan){ tlViewB0=Math.max(0,layerPan.startB0-(sx-layerPan.sx)/lPPB());   // 掴んだ方向へ表示窓を移動
    if(layerPan.lk) setScr(layerPan.lk,layerPan.sc0-(sy-layerPan.sy)); } });      // 上下パン=そのグループのスクロール
ndcv.addEventListener('pointerup', e=>{
  selWatch('node');   // マーキー範囲選択の確定も1動作として履歴へ
  if(markerDrag){ if(markerDrag.moved){ markers.sort((a,b)=>a.beat-b.beat); metaDirty=true; stat(tf('msg.markerMoved','マーカー「{name}」を拍 {beat} へ移動',{name:markerDrag.m.name,beat:markerDrag.m.beat})); }
    markerDrag=null; return; }   // 動かさずクリックしても再生ヘッドはジャンプさせない（マーカー帯ではシーク無効）
  if(layerResize){ const s=layerResize.s, d=(s.beat||0)-layerResize.origBeat;
    const changed=Math.abs(d)>1e-9||Math.abs((s.len||4)-layerResize.origLen)>1e-9;
    if(changed){   // 変化があった時だけ履歴に積む（端をクリックしただけではUndo/Redoを汚さない）
      pushHist('node',layerResize.pre);
      // 左トリム分の内部シフトはドラッグ中に適用済み（譜面は絶対位置固定・負の拍=保持・非出力）
      relinkDiffEdges(); compileLayersToFlat(); metaDirty=true; stat('クリップをトリムしました'); }
    layerResize=null; return; }
  if(layerBand){
    if(layerBand.moved){
      const bx0=Math.min(layerBand.x0,layerBand.x1), bx1=Math.max(layerBand.x0,layerBand.x1),
        by0=Math.min(layerBand.y0,layerBand.y1), by1=Math.max(layerBand.y0,layerBand.y1);
      const hit=new Set(layerBand.add?[...layerSel]:[]);
      for(const s of sections){   // 縦は表示窓に見えている所だけ（スクロールで隠れたクリップは囲めない）
        const x=lBeatToX(s.beat||0), w=(s.len||4)*lPPB(), [y0,y1]=clipVisY(s);
        if(y0<y1&&x<=bx1&&x+w>=bx0&&y0<=by1&&y1>=by0) hit.add(s.id); }
      layerSel=hit; }
    else if(!layerBand.add){ layerSel=new Set(); musicSelSet=new Set(); }   // 空クリック=全選択解除（song選択も）
    layerBand=null; }
  if(layerDrag&&layerDrag.moved){
    const movedIds=new Set((layerDrag.orig||[]).map(o=>o.id));
    let bad=false;
    for(const o of (layerDrag.orig||[])){ const live=sections.find(x=>x.id===o.id);
      if(live&&laneOverlaps(live.beat||0,live.len||4,secLk(live),live.track||0,movedIds)){ bad=true; break; } }
    if(bad){                                                   // 同じレイヤー内では重ねられない → 元の位置へ戻す
      for(const o of (layerDrag.orig||[])){ const live=sections.find(x=>x.id===o.id);
        if(live){ live.beat=o.ref.beat; live.track=o.ref.track; } }
      stat('⚠ 同じレーン内で重なるため元の位置に戻しました');
    } else {
      // 箱は難易度ごとに独立（2026-07-05確定）＝他難易度への伝播はしない
    }
    compileLayersToFlat(); metaDirty=true; }
  layerDrag=null; layerPan=null; });
ndcv.addEventListener('wheel',tlWheel,{passive:false});   // ズーム/スクラブは下段Musicと共有
ndcv.addEventListener('mouseleave',()=>{ tlSeekHover=null; tlHoverBeat=null; _ndMouseY=-1; ndcv.removeAttribute('title'); });
// レーンの縦のスクロールバー: 右端（sbN/sbL・▲▼付き）と、溝の左端の細い物（sbNL/sbLL・2026-10-20・利用者の要望「縦にスクロールできること自体が
// 分かりにくい」）。どちらも同じ laneScrN/laneScrL を表示・操作する＝常に同じ位置。働きも同じ（つまみのドラッグ・溝のクリック＝その位置へ・ホイール）
const LANE_SBS=[['n','sbN'],['l','sbL'],['n','sbNL'],['l','sbLL']];
function syncLaneSb(){   // drawLayersから毎フレーム（変化時のみstyle書込）。拍数ルーラーには被らない=LRULERから下
  const padTop=ndcv.offsetTop;   // キャンバスの上端（#nodepane の padding-top）。以前は 50 の決め打ちで、padding-top が 78 になった後は28px上にずれていた
  for(const g of LANE_SBS){ const lk=g[0], el=document.getElementById(g[1]); if(el){
    const VP=laneVP(lk);
    const mx=laneMaxScroll(lk);
    if(mx<=0){ if(el.style.display!=='none'){ el.style.display='none'; } setScr(lk,0); continue; }
    const top=padTop+laneTopOf(lk);
    if(el.style.display!=='flex') el.style.display='flex';
    if(el._top!==top){ el._top=top; el.style.top=top+'px'; }
    if(el._h!==VP){ el._h=VP; el.style.height=VP+'px'; }
    const tr=el.querySelector('.sbTr'), th=el.querySelector('.sbTh');
    const trH=tr.clientHeight, thH=Math.min(trH,Math.max(22,trH*VP/Math.max(1,laneCountOf(lk)*laneHt(lk))));
    const tY=mx>0?(scrOf(lk)/mx)*(trH-thH):0;
    if(th._h!==thH){ th._h=thH; th.style.height=thH+'px'; }
    if(Math.abs((th._y||0)-tY)>0.5){ th._y=tY; th.style.top=tY+'px'; }
  } } }
for(const g of LANE_SBS){ const lk=g[0], el=document.getElementById(g[1]);
  if(el){ const tr=el.querySelector('.sbTr'), th=el.querySelector('.sbTh'), up=el.querySelector('.sbUp'), dn=el.querySelector('.sbDn');
    if(up) up.addEventListener('click',()=>setScr(lk,scrOf(lk)-laneHt(lk)));   // ▲▼は右端の物だけ（左の細い物には無い）
    if(dn) dn.addEventListener('click',()=>setScr(lk,scrOf(lk)+laneHt(lk)));
    let dg=null;
    th.addEventListener('pointerdown',e2=>{ e2.preventDefault(); dg={y:e2.clientY,s0:scrOf(lk)};
      try{th.setPointerCapture(e2.pointerId);}catch(_){} });
    th.addEventListener('pointermove',e2=>{ if(!dg) return;
      const trH=tr.clientHeight, thH=th.clientHeight, mx=laneMaxScroll(lk);
      const z=(tr.getBoundingClientRect().height||trH)/Math.max(1,trH);   // 画面の px ÷ CSS の px（祖先に zoom が掛かっても動かした量とつまみが合うように）
      if(trH>thH) setScr(lk,dg.s0+(e2.clientY-dg.y)/z*mx/(trH-thH)); });
    th.addEventListener('pointerup',()=>{ dg=null; });
    tr.addEventListener('pointerdown',e2=>{ if(e2.target===th) return;   // 溝クリック=その位置へジャンプ
      const r2=tr.getBoundingClientRect(); setScr(lk,((e2.clientY-r2.top)/Math.max(1,r2.height))*laneMaxScroll(lk)); });
    el.addEventListener('wheel',e2=>{ e2.preventDefault();   // スクロールバーの上のホイール＝そのグループを縦にスクロール（1目盛り≒1レーン）
      const px=e2.deltaMode===1?e2.deltaY*laneHt(lk)/3:e2.deltaMode===2?e2.deltaY*laneVP(lk):e2.deltaY*laneHt(lk)/100;
      setScr(lk,scrOf(lk)+(Math.abs(px)<1?Math.sign(px):px)); },{passive:false});
  } }
ovcv.addEventListener('pointermove',e=>{ const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  tlHoverBeat=(sx>=TLGUT)?Math.max(0,snapV(xToBeat(sx))):null;   // Musicレーン上でも黄ライン追従
  _ovEdgeHover=musicResize!=null||!!musicEdgeAt(sx);   // 本当の端=ew-resize（押した時のトリムと同じ判定）
  _ovClipHover=_musicBoxes.some(b=>sx>=b.cx0&&sx<=b.cx1);   // クリップ本体上=grab
});
ovcv.addEventListener('mouseleave',()=>{ tlHoverBeat=null; });
// スペクトログラムの上（2026-12-17）: 左クリック・ドラッグ＝再生位置を動かす（数字の目盛りと同じ）・ホイールと中ドラッグ＝NLE の上と同じ（素＝再生位置・Ctrl＝拡大縮小・中ドラッグ＝表示の移動）。
// 左の溝（［曲を解析］等の部品がある所）は何もしない
{ const specX=e=>e.clientX-speccv.getBoundingClientRect().left;
  speccv.addEventListener('pointerdown',e=>{ const sx=specX(e); if(sx<TLGUT) return;
    if(e.button===1&&!e.ctrlKey&&!e.altKey&&!e.metaKey){ e.preventDefault(); ovPan={sx,startB0:tlWindow(cur).b0}; try{speccv.setPointerCapture(e.pointerId);}catch(_){} return; }   // 中ドラッグ＝表示の移動（Music の上と同じ道）
    if(e.button!==0) return;
    headGrab(e.clientX,speccv); try{speccv.setPointerCapture(e.pointerId);}catch(_){} });
  speccv.addEventListener('pointermove',e=>{ const sx=specX(e), on=sx>=TLGUT, w=tlWindow(cur);
    speccv.style.cursor=on||hdGrab?'col-resize':'';
    tlSeekHover=on&&!hdGrab&&!e.buttons?Math.max(0,snapV(w.b0+(sx-TLGUT)/Math.max(1,specPaneW-TLGUT)*w.span)):null; });
  speccv.addEventListener('mouseleave',()=>{ tlSeekHover=null; });
  speccv.addEventListener('wheel',e=>{ if(specX(e)>=TLGUT) tlWheel(e); },{passive:false}); }
ndcv.addEventListener('dblclick', e=>{   // クリップのヘッダー（ラベル帯）ダブルクリック=その場リネーム
  const r=ndcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  if(sy>=LRULER-MKRH-TPRH&&sy<LRULER-MKRH){             // テンポパート帯: 既存の◆ダブルクリック=BPM手入力・空欄ダブルクリック=新規追加
    const hit=_tpRects.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h);
    if(hit){ const p=tempoParts[hit.i];
      ndInlineEdit({x:hit.x-2,y:hit.y,w:Math.max(70,hit.w+24),h:TPRH-2},String(p.bpm),v=>{
        const n=parseFloat(v); if(isFinite(n)&&n>0) setTempoPartBpm(hit.i,n); },false,ndcv); }
    else addTempoPartAt(lXToBeat(sx));
    return; }
  if(sy>=LRULER-MKRH&&sy<LRULER){                       // マーカー帯（数字の下）: ラベルのダブルクリック=改名（空にすると削除）
    const hit=_mkRects.find(r2=>sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h);
    if(hit){ const mk=markers[hit.i];
      ndInlineEdit({x:hit.x-2,y:hit.y,w:Math.max(90,hit.w+24),h:MKRH-2},mk.name,v=>{ v=(v||'').trim();
        // 改名・削除も履歴に積む（以前は積まず Undo で戻せなかった）。名前が同じなら何もしない
        if(!v){ const i2=markers.indexOf(mk); if(i2<0) return; snapshot('node'); markers.splice(i2,1); stat('マーカーを削除しました'); }
        else if(v!==mk.name){ snapshot('node'); mk.name=v; stat(tf('msg.markerName','マーカー名: {name}',{name:v})); }
        else return;
        metaDirty=true; },false,ndcv); }
    return; }
  if(sx<LGUT||sy<LRULER) return;
  const s=clipAtLayer(sx,sy); if(!s) return;
  const x=lBeatToX(s.beat||0), w=(s.len||4)*lPPB(), y=laneY(secLk(s),s.track||0)+4;
  if(sy>y+16) return;                                  // ヘッダー帯のみ対象（本体Wクリックは誤爆させない）
  const gx=Math.max(LGUT,x);
  ndInlineEdit({x:gx+2,y:y,w:Math.min(x+w,ndW)-gx-4,h:16},s.label||'',nm=>{
    if(nm.trim()){ clipHist(s);
      s.label=nm.trim(); linkCopyProps(s); metaDirty=true; stat(tf('msg.clipRename','クリップ名を変更: {label}',{label:s.label})); } });
});

// ============ 左右ミラー ============
// 向き・巻き方向・ライトの左右の組の表（MIR_D・MIR_M・MIR_ET）は js/input/obj-flip.js（3D の左右反転と同じ物）
// ノーツの角度の微調整（V3 colorNotes の a）を逆回りへ。エディタの項目ではなく raw（.datの標準外の値）に入っていて、書き出しは raw が土台（buildDiffJsonFor）。
// raw はコピー元のクリップ等と同じ物を共有していることがあるので、書き換えずに作り直す
function mirrorNoteAngle(o){ if(o.raw) o.raw=mirrorRaw(o.raw); }
function headBeat(o){ return o.kind==='arc'||o.kind==='chain'?o.b:o.beat; }
function mirrorClip(s){   // クリップ単位の左右反転（位置=左右ミラー・色=赤⇄青）。真実はcontent側なのでflatではなくcontentを直接反転する
  if(!s||s.kind==='null') return;
  if(linkIsKid(s)){ linkBandKid(s); return; }   // リンクの子は編集できない（親を反転すれば子も変わる）
  if(_flatDirty) flushFlatEdits();   // 未同期の3D編集を先にcontentへ確定（後のflushで反転結果が巻き戻るのを防ぐ）
  snapshot('node');                  // contentはnodeドメイン（sections）に含まれる＝Undoで戻る
  if(!s.gid) s.gid='g'+(++_nid);
  const c=s.content||{}; let n=0;
  for(const o of (c.notes||[])){ o.x=3-o.x; o.d=MIR_D[o.d]??o.d; o.c=o.c===0?1:0; mirrorNoteAngle(o); n++; }   // 角度の微調整 a も逆回りに（以前は45のまま残っていた）
  for(const o of (c.bombs||[])){ o.x=3-o.x; n++; }
  for(const o of (c.walls||[])){ o.x=3-o.x-((o.w||1)-1); n++; }   // 壁は幅のぶん左端を戻す
  for(const o of (c.arcs||[])){ o.x=3-o.x; o.tx=3-o.tx; o.d=MIR_D[o.d]??o.d; o.tc=MIR_D[o.tc]??o.tc; o.c=o.c===0?1:0; o.m=MIR_M[o.m]??o.m; n++; }   // 巻き方向も時計回り⇄反時計回り
  for(const o of (c.chains||[])){ o.x=3-o.x; o.tx=3-o.tx; o.d=MIR_D[o.d]??o.d; o.c=o.c===0?1:0; n++; }
  for(const ev of (c.lights||[])){
    const isCol=laneKind(ev.et)==='color';   // iが色なのはcolorレーンだけ。SPEED=回転速度・BOOST=ON/OFF・RINGトリガーのiは色ではないので絶対に触らない
    ev.et=MIR_ET[ev.et]??ev.et;              // （左右ペアは種別が同じなので判定は反転前後どちらでも同値）
    if(isCol&&ev.i>=1&&ev.i<=8) ev.i=ev.i<=4?ev.i+4:ev.i-4;   // 赤系⇄青系（i=0のOFF・i>=9の白は対象外）
    n++; }
  compileLayersToFlat(); metaDirty=true;
  stat(tf('msg.mirrorClip','左右反転 ×{n}（位置＋色）',{n}));
}
// ---- 右クリックメニュー ----
const ctxEl=document.getElementById('ctxmenu');
function showMenu(x,y,items){   // 項目=[ラベル, 関数] または [ラベル, サブ項目配列]（配列=ホバーで右横にカスケード展開）
  ctxEl.innerHTML='';
  let sub=null, subFor=null;
  const closeSub=()=>{ if(sub){ sub.remove(); sub=null; } if(subFor){ subFor.classList.remove('subOpen'); subFor=null; } };
  items.forEach(([label,fn])=>{
    if(label==='---'){ const dv=document.createElement('div'); dv.className='ctxdiv'; ctxEl.appendChild(dv); return; }   // '---'=区切り線
    const b=document.createElement('button'); b.textContent=label;
    if(Array.isArray(fn)){
      b.classList.add('hasSub');
      const open=()=>{ if(subFor===b) return; closeSub();
        sub=document.createElement('div'); sub.className='ctxsub'; subFor=b; b.classList.add('subOpen');
        fn.forEach(([l2,f2])=>{ const b2=document.createElement('button'); b2.textContent=l2;
          b2.onclick=()=>{ hideMenu(); f2(); }; sub.appendChild(b2); });
        sub.style.top=b.offsetTop+'px'; ctxEl.appendChild(sub);
        const r=sub.getBoundingClientRect();   // 右にはみ出すなら左側へ・下は画面内へ
        if(r.right>innerWidth-4) sub.style.left=(-r.width+3)+'px';
        if(r.bottom>innerHeight-4) sub.style.top=(b.offsetTop-(r.bottom-innerHeight)-4)+'px'; };
      b.addEventListener('mouseenter',open);
      b.onclick=open;   // クリックでも開ける（タッチ/ペン用）
    } else {
      b.addEventListener('mouseenter',closeSub);   // 通常項目に乗ったらサブを閉じる
      b.onclick=()=>{ hideMenu(); fn(); };
    }
    ctxEl.appendChild(b); });
  ctxEl.style.display='block';
  ctxEl.style.left=Math.min(x,innerWidth-200)+'px'; ctxEl.style.top=Math.min(y,innerHeight-items.length*34-10)+'px';
}
var _menuHidAt=0;   // メニューが閉じた時刻（同じクリックでの即再オープン=トグル判定用）
function hideMenu(){ ctxEl.style.display='none'; ctxEl.classList.remove('overPanel'); _menuHidAt=performance.now(); }
function closeFloatUI(){ hideMenu(); const cp=document.getElementById('cpanel'); if(cp) cp.remove(); if(volPanel) volPanel.close(); }   // 浮いているメニュー/カラーピッカー/個別の音量を閉じる
// 書き出しの充足チェック（配線＋内容から自動判定。必須=出力フォルダ・フォルダ名・音源・中身のある難易度が1つ以上）
function exportReadiness(){
  const okAudio=sigConnected('audio')&&!!audioBuf;
  const okBody=exportDiffs().length>0;   // 書き出される難易度が1つ以上（ノーツだけ・ライトだけ・壁だけでもよい）。以前は設定ノードの難易度のチェックを見ていて、中身があっても止まった
  const ib=infoBase||{};   // 曲情報=infoBaseが真実（INFOノードエディタの確定情報。旧チェーン参照は廃止）
  const nm=ib._songName||'', ar=ib._songAuthorName||'', la=ib._levelAuthorName||'';
  const covOn=extraNodes.some(x=>x.kind==='cover'
    &&graphEdges.some(e=>e.sig==='cover'&&e.fromId===x.id&&e.toId==='out')&&(x.handle||x.name));
  const okLights=sigConnected('lights')&&lightEvents.length>0;
  const okFolderName=!!(graphIO&&graphIO.out&&graphIO.out.folderName);
  const okOutDir=!!outDirHandle;
  return [
    {label:TL('rd.outdir','CustomLevelsフォルダ'), ok:okOutDir, req:true},
    {label:TL('rd.folderName','フォルダー名'), ok:okFolderName, req:true},
    {label:TL('rd.audio','音源（song.egg）'), ok:okAudio, req:true},
    {label:TL('rd.body','ノーツかライト（片方だけでも可）'), ok:okBody, req:true, body:true},
    {label:TL('rd.songName','曲名'), ok:!!nm, req:false},
    {label:TL('rd.artist','アーティスト名'), ok:!!ar, req:false},
    {label:TL('rd.mapper','譜面制作者名'), ok:!!la, req:false},
    {label:TL('rd.cover','カバー画像'), ok:covOn, req:false},
    {label:TL('rd.lights','ライト'), ok:okLights, req:false},
  ];
}
addEventListener('pointerdown', e=>{ if(!ctxEl.contains(e.target)) hideMenu(); }, true);





// ---- ピアノロール式タイムライン（下段・12レーン簡易表示） ----
const prcv=document.getElementById('prcv'), prg=prcv.getContext('2d');
let prW=0, prH=0;
function prResize(){ const r=prcv.parentElement.getBoundingClientRect();
  prW=r.width; prH=r.height; prcv.width=prW*devicePixelRatio; prcv.height=prH*devicePixelRatio;
  prg.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0); }
function drawPRoll(curV){
  if(!prW) return;
  prg.clearRect(0,0,prW,prH);
  // 音タイムラインと同じ時間窓（完全連動・赤線が2段を貫く）
  const w=tlWindow(curV);
  const frac=w.frac, b0=w.b0, pxb=(prW-TLGUT)/w.span, PR_SPAN=w.span;
  const laneH=prH/12;
  // レーン帯（列ごとに濃淡）
  for(let i=0;i<12;i++){ const col=(i/3)|0;
    prg.fillStyle=col%2?'rgba(255,255,255,.015)':'rgba(255,255,255,.035)';
    prg.fillRect(TLGUT,i*laneH,prW-TLGUT,laneH); }
  // セクション帯 + 上部ラベル帯（接続されているノードのレンジだけ）
  if(ovBeats){
    for(const t of timelineSections()){
      const e0=t.b0, e1=t.b1, sec=t.sec;
      if(e1<b0||e0>b0+PR_SPAN) continue;
      const x0=Math.max(TLGUT,TLGUT+(e0-b0)*pxb), x1=Math.min(prW,TLGUT+(e1-b0)*pxb);
      const col=SEC_COLORS[sections.indexOf(sec)%SEC_COLORS.length];
      prg.fillStyle=col+'14'; prg.fillRect(x0,0,x1-x0,prH);
      prg.save(); prg.beginPath(); prg.rect(x0,0,x1-x0,PR_TAG_H); prg.clip();
      prg.fillStyle=col+'3a'; prg.fillRect(x0,0,x1-x0,PR_TAG_H);
      prg.fillStyle='#e8f4ff'; prg.font='bold 10px '+FONT; prg.textBaseline='middle';
      prg.fillText(sec.label,x0+5,PR_TAG_H/2+0.5); prg.restore();
      const fx=TLGUT+(e0-b0)*pxb;
      if(fx>=TLGUT-2&&fx<=prW+2){ prg.fillStyle=col; prg.fillRect(fx-1,0,2,prH); }
    }
  }
  // 拍線
  for(let b=Math.ceil(b0);b<b0+PR_SPAN;b++){ const x=TLGUT+(b-b0)*pxb; if(x<TLGUT) continue;
    prg.strokeStyle=(b%4===0)?'rgba(130,130,130,.5)':'rgba(70,70,70,.55)';
    prg.lineWidth=(b%4===0)?1.6:1;
    prg.beginPath(); prg.moveTo(x,0); prg.lineTo(x,prH); prg.stroke(); }
  // ノーツ（レーン= 列*3 + (2-段)）
  for(const n of notes){ if(n.beat<b0||n.beat>b0+PR_SPAN) continue;
    const lane=n.x*3+(2-n.y), x=TLGUT+(n.beat-b0)*pxb;
    prg.fillStyle=n.c===0?cRED:cBLUE;
    prg.fillRect(x-2,lane*laneH+1.5,4,laneH-3); }
  for(const n of bombs){ if(n.beat<b0||n.beat>b0+PR_SPAN) continue;
    const lane=n.x*3+(2-n.y), x=TLGUT+(n.beat-b0)*pxb;
    prg.fillStyle='#888899'; prg.fillRect(x-1.5,lane*laneH+3,3,laneH-6); }
  // 壁（帯）
  for(const o of walls){ if(o.beat+o.dur<b0||o.beat>b0+PR_SPAN) continue;
    const x0=TLGUT+(o.beat-b0)*pxb, x1=TLGUT+(o.beat+o.dur-b0)*pxb;
    const l0=o.x*3, rows=Math.max(1,Math.min(o.h,3-o.y));
    const yTop=(o.x*3+(2-(o.y+rows-1)))*laneH;
    prg.fillStyle='rgba(208,48,96,.30)';
    prg.fillRect(x0,yTop,Math.max(2,x1-x0),rows*laneH*(o.w));   // 簡易: 幅方向は概略
  }
  // 再生ヘッド（全体タイムラインとX一致・▼付き）
  const px=TLGUT+(curV-b0)*pxb;
  prg.fillStyle='#ff3344'; prg.fillRect(px-1,0,2,prH);
  prg.beginPath(); prg.moveTo(px-5,0); prg.lineTo(px+5,0); prg.lineTo(px,7); prg.closePath(); prg.fill();
  // 赤バーの上に現在の小節数（4/4想定: 拍/4+1）
  if(px>=-30&&px<=prW+30){
    const meas=String(Math.floor(Math.max(0,curV)/4)+1);
    prg.font='bold 10px '+FONT; prg.textAlign='center'; prg.textBaseline='middle';
    const tw=prg.measureText(meas).width+12;
    prg.fillStyle='rgba(18,18,18,.92)';
    prg.beginPath(); prg.roundRect(px-tw/2,1.5,tw,13,4); prg.fill();
    prg.strokeStyle='#ff3344'; prg.lineWidth=1;
    prg.beginPath(); prg.roundRect(px-tw/2,1.5,tw,13,4); prg.stroke();
    prg.fillStyle='#ff6a7a'; prg.fillText(meas,px,8.5);
    prg.textAlign='left';
  }
  // 左溝（支点をレイヤービューのLGUTと揃える）
  prg.fillStyle='#212121'; prg.fillRect(0,0,TLGUT,prH);
  prg.strokeStyle='#161616'; prg.lineWidth=1; prg.beginPath(); prg.moveTo(TLGUT,0); prg.lineTo(TLGUT,prH); prg.stroke();
  prg.fillStyle='#8a8a8a'; prg.font='bold 10px '+FONT; prg.textAlign='left'; prg.textBaseline='middle'; prg.fillText('Notes',8,prH/2);
}
let prSeek=false;
function prSeekTo(clientX){
  const r=prcv.getBoundingClientRect(), x=clientX-r.left;
  const w=tlWindow(cur);
  cur=Math.max(0,snapV(w.b0+(x-TLGUT)/(prW-TLGUT)*w.span)); offset=beatToTimeTM(cur);
}
prcv.addEventListener('pointerdown', e=>{
  const r=prcv.getBoundingClientRect(), x=e.clientX-r.left, y=e.clientY-r.top;
  if(ovBeats&&y<PR_TAG_H){                   // 上部ラベル帯: 旗の操作
    const sc=secAtPr(x);
    if(e.button===2){ if(sc){ sections=sections.filter(v=>v!==sc); metaDirty=true; } return; }
    if(e.button===0&&sc){ tlFrozen=tlWindow(cur); tgDrag={sec:sc}; return; }
  }
  if(e.button!==0) return;
  if(playing) pause();
  tlFrozen=tlWindow(cur);                    // ドラッグ中は窓を固定
  prSeek=true; prSeekTo(e.clientX);
});
prcv.addEventListener('dblclick', e=>{
  if(!ovBeats) return;
  const r=prcv.getBoundingClientRect();
  if(e.clientY-r.top>=PR_TAG_H) return;
  const sc=secAtPr(e.clientX-r.left);
  if(sc){ const nm=prompt(t('pr.secName','セクション名'),sc.label); if(nm){ sc.label=nm; metaDirty=true; } }
});
prcv.addEventListener('contextmenu',e=>e.preventDefault());
addEventListener('pointermove', e=>{ if(prSeek) prSeekTo(e.clientX); });
addEventListener('pointerup', ()=>{ if(prSeek){ prSeek=false; tlFrozen=null; } });
prcv.addEventListener('wheel',tlWheel,{passive:false});

let metaDirty=false;

// textures / geometry
function makeTex(draw){ const c=document.createElement('canvas'); c.width=c.height=128; const g=c.getContext('2d');
  draw(g); const t=new THREE.CanvasTexture(c); t.anisotropy=4; return t; }
const arrowTex=makeTex(g=>{ g.lineJoin='round'; g.lineCap='round'; g.lineWidth=8;
  g.strokeStyle='#fff'; g.fillStyle='#fff';
  // 実物準拠: 矢印は切る方向と逆側の縁に付く（↑ノーツは下端に▲、↓ノーツは上端に▼）
  g.beginPath(); g.moveTo(64,78); g.lineTo(112,112); g.lineTo(16,112); g.closePath(); g.stroke(); g.fill(); });
const dotTex=makeTex(g=>{ g.fillStyle='#fff'; g.beginPath(); g.arc(64,64,23,0,7); g.fill(); });
/** チェーン親用: 中央▲（縁寄せだと半分高さの箱で角に潰れて見える） */
const chainHeadArrowTex=makeTex(g=>{ g.lineJoin='round'; g.lineCap='round'; g.lineWidth=8;
  g.strokeStyle='#fff'; g.fillStyle='#fff';
  g.beginPath(); g.moveTo(64,32); g.lineTo(108,96); g.lineTo(20,96); g.closePath(); g.stroke(); g.fill(); });
const markGeo=new THREE.PlaneGeometry(0.4,0.4);
/** 親ノーツ正面に収まるマーク面（幅は通常と同じ・高さは半分箱に合わせる） */
const chainHeadMarkGeo=new THREE.PlaneGeometry(0.4,0.18);
const noteGeo=makeChamferBoxGeometry(0.46,0.46,0.46,NOTE_CORNER_CUT);
const NOTE_THIN=0.25;   // NOTES編集ビューでのノーツ奥行き=1/4（1/8連打でも読める板状）。プレビューは実寸のまま
const arrowMatS=new THREE.MeshBasicMaterial({map:arrowTex,transparent:true});
const dotMatS=new THREE.MeshBasicMaterial({map:dotTex,transparent:true});
const chainHeadArrowMatS=new THREE.MeshBasicMaterial({map:chainHeadArrowTex,transparent:true});
function makeSpikyBomb(R,sl,sr){   // 黒トゲトゲのボム: icosphere＋20本の四角錐トゲを1ジオメトリに合成（起動時1回）
  const parts=[new THREE.IcosahedronGeometry(R,1)];
  const dirs=new THREE.DodecahedronGeometry(1,0), pos=dirs.attributes.position, seen=new Set(), up=new THREE.Vector3(0,1,0);
  for(let i=0;i<pos.count;i++){ const v=new THREE.Vector3().fromBufferAttribute(pos,i).normalize();
    const key=v.toArray().map(x=>x.toFixed(2)).join(','); if(seen.has(key)) continue; seen.add(key);
    const cone=new THREE.ConeGeometry(sr,sl,4).toNonIndexed();   // 四角錐トゲ（非index化＝icosphereと揃えて合成可能に）
    cone.applyMatrix4(new THREE.Matrix4().compose(v.clone().multiplyScalar(R*0.92+sl*0.5), new THREE.Quaternion().setFromUnitVectors(up,v), new THREE.Vector3(1,1,1)));
    parts.push(cone); }
  return mergeGeometries(parts);
}
const bombGeo=makeSpikyBomb(0.17,0.1,0.06);
const chainHeadGeo=makeChainHeadGeometry();
const chainLinkGeo=makeChainLinkGeometry();
// 共有マテリアル/ジオメトリ（再構築のたびに生成しない: リーク対策）
const bombMat=new THREE.MeshStandardMaterial({color:0x0c0c0e,emissive:0x000000,metalness:.55,roughness:.4});   // 黒（赤発光なし）
const wallMat=new THREE.MeshBasicMaterial({color:0xa0103a,transparent:true,opacity:0.30,depthWrite:false});
const wallEdgeMat=new THREE.LineBasicMaterial({color:0xd03060});
const arcMats=[new THREE.MeshBasicMaterial({color:RED, transparent:true,opacity:0.7}),
               new THREE.MeshBasicMaterial({color:BLUE,transparent:true,opacity:0.7})];

// 選択インジケータ
const selGeom=new THREE.BoxGeometry(0.465,0.465,0.465);   // ノーツ(0.46)にピッタリ密着（隙間なし）
const selEdge=new THREE.EdgesGeometry(selGeom);
// 箱(0.465立方)を対象オブジェクトへ密着させる。選択枠(selPool)とホバー枠(hoverBox)で共用＝二重管理でズレない
function fitBoxTo(sb,o,m){
  if(o.kind==='note'||o.kind==='bomb'){ sb.scale.set(1,1,o.kind==='note'?NOTE_THIN:1); sb.position.copy(m.group.position);
    sb.rotation.z=(o.kind==='note'&&o.d>=4&&o.d<=7)?Math.PI/4:0; }   // 斜めノーツは箱ごと回して密着・厚みもノーツに追従
  else if(o.kind==='wall'){ const {hh,cx,cy,len}=wallDims(o);   // 壁は全体を包む（選択箱の実寸=0.465で割る＝壁にぴったり）
    sb.rotation.z=0;
    sb.position.set(cx,cy,m.group.position.z+len/2);
    sb.scale.set((o.w*LANE+0.04)/0.465,(hh*LAYER+0.04)/0.465,(len+0.08)/0.465); }
  else if(o.kind==='chain'){ const b=chainBounds(o);
    sb.rotation.z=0;
    sb.position.set(b.cx,b.cy,m.group.position.z+b.cz);
    sb.scale.set(b.sx/0.465,b.sy/0.465,b.sz/0.465); }
  else { const b=arcBounds(o);   // アーク=曲線全体を包む（旧: 頭マスに小箱だけで分かりづらい＝ヘルバ様指摘）
    sb.rotation.z=0;
    sb.position.set(b.cx,b.cy,m.group.position.z+b.cz);
    sb.scale.set(b.sx/0.465,b.sy/0.465,b.sz/0.465); }
}
// マウス直下のノーツ/ライトを黄色枠で囲う（どれの上にいるのか分かりづらい＝ヘルバ様指定 2026-07-17）。
// 黄色=このアプリでは「マウス位置」の色（マウス拍ラインと同色）
const hoverBox=new THREE.LineSegments(selEdge,new THREE.LineBasicMaterial({color:0xffd82d,transparent:true,opacity:0.95}));
hoverBox.visible=false; hoverBox.raycast=()=>{}; hoverBox.renderOrder=7; scene.add(hoverBox); tagHelper(hoverBox);
const selPool=[];
let chainSelPart='head';   // チェーンをどの部位で選択したか: 'head'=緑枠+全体移動ギズモ / 'child'=青枠+分割・曲率スライダー（ヘルバ様指定）
function ensureSelPool(n){ while(selPool.length<n){ const g=new THREE.Group();
  g.add(new THREE.Mesh(selGeom,new THREE.MeshBasicMaterial({color:0x50ffb8,transparent:true,opacity:0.18,depthWrite:false})));
  g.add(new THREE.LineSegments(selEdge,new THREE.LineBasicMaterial({color:0x50ffb8})));
  g.visible=false; scene.add(g); tagHelper(g); selPool.push(g); } }
// 重複インジケータ: 選択ボックスより一回り大きい黄色枠（本体の色替えだと黄色ノーツ/レーザーと紛れるため）
const dupPool=[];
function ensureDupPool(n){ while(dupPool.length<n){ const g=new THREE.Group();
  g.add(new THREE.Mesh(selGeom,new THREE.MeshBasicMaterial({color:0xffd82d,transparent:true,opacity:0.13,depthWrite:false})));
  g.add(new THREE.LineSegments(selEdge,new THREE.LineBasicMaterial({color:0xffd82d})));
  g.traverse(c=>{ c.raycast=()=>{}; });   // 表示専用: レイキャストに当たらない（枠が中のノーツへのクリックを遮るバグの防止）
  g.visible=false; scene.add(g); tagHelper(g); dupPool.push(g); } }
// 複数選択時に全体を囲む大きい枠（個別の小さい枠はそのまま残す）
const groupSelBox=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(1,1,1)),new THREE.LineBasicMaterial({color:0x50ffb8,transparent:true,opacity:0.55}));
groupSelBox.visible=false; groupSelBox.raycast=()=>{}; scene.add(groupSelBox); tagHelper(groupSelBox);

// マテリアルは赤/青の2個を全ノーツで共有（ドローコール/メモリ削減）
const NOTE_MATS=[
  new THREE.MeshStandardMaterial({color:RED, emissive:RED, emissiveIntensity:0.2,metalness:.05,roughness:.5,flatShading:true}),   // 純色に寄せる: 半金属(暗背景の反射)をやめ弱く自己発光
  new THREE.MeshStandardMaterial({color:BLUE,emissive:BLUE,emissiveIntensity:0.2,metalness:.05,roughness:.5,flatShading:true}),
];
// 白枠（判定面）通過直後の発光用（共有マテリアル差し替え方式）
const NOTE_MATS_HOT=[
  new THREE.MeshStandardMaterial({color:RED, emissive:RED, emissiveIntensity:0.85,metalness:.05,roughness:.5,flatShading:true}),
  new THREE.MeshStandardMaterial({color:BLUE,emissive:BLUE,emissiveIntensity:0.85,metalness:.05,roughness:.5,flatShading:true}),
];
// LIGHT編集モード時、編集ビューのノーツだけ少し暗くする専用マテリアル（プレビューはNOTE_MATSのまま＝通常）。色はapplyModeDimでRED/BLUEを減光して同期
const NOTE_MATS_DIM=[
  new THREE.MeshStandardMaterial({color:RED, emissive:RED, emissiveIntensity:0.2,metalness:.05,roughness:.5,flatShading:true}),
  new THREE.MeshStandardMaterial({color:BLUE,emissive:BLUE,emissiveIntensity:0.2,metalness:.05,roughness:.5,flatShading:true}),
];
const NOTE_MATS_GHOST=[NOTE_MATS[0].clone(),NOTE_MATS[1].clone()];   // 3Dペースト追従中（配置前）のノーツ本体＝半透明ゴースト
NOTE_MATS_GHOST.forEach(m=>{ m.transparent=true; m.opacity=0.3; m.depthWrite=false; });
function mat(c){ return NOTE_MATS[c===0?0:1]; }
// ---- 重複チェック（TODO10）: 同拍・同位置のノーツ/ボム、同拍・同レーンのライトを検出（黄色枠＋件数チップ＋‹›ジャンプ） ----
let dupNoteSet=new Set(), dupLightSet=new Set(), dupNoteBeats=[], dupLightBeats=[], dupNoteCount=0, dupLightCount=0;
let dupNoteList=[], dupLightList=[], _dupNoteIdx=-1, _dupLightIdx=-1;   // 重複アイテムを1個ずつ選択移動する用（拍順の配列＋現在位置）
let dupChainCells=new Map();   // 重複チェーン → 衝突マス[{beat,x,y}] （黄色枠を衝突している頭/尾のマスに描くため）
function scanDups(){
  const m=new Map();
  const put=(o,beat,x,y)=>{ const k=Math.round((beat||0)*960)+'|'+(x||0)+'|'+(y||0);
    const a=m.get(k)||[]; a.push({o,beat:beat||0,x:x||0,y:y||0}); m.set(k,a); };
  for(const o of notes) put(o,o.beat,o.x,o.y);
  for(const o of bombs) put(o,o.beat,o.x,o.y);
  // チェーンの頭・尾のマスも重複判定に参加（通常ノーツを重ねたら警告＝ヘルバ様指示）。頭=尾の退化形は1回だけ登録
  for(const c of chains){ put(c,c.b,c.x,c.y);
    if(!(Math.abs((c.b||0)-(c.tb||0))<1e-4&&c.x===c.tx&&c.y===c.ty)) put(c,c.tb,c.tx,c.ty); }
  dupNoteSet=new Set(); dupChainCells=new Map(); const nb=new Set(); dupNoteCount=0;
  for(const a of m.values()){ const uniq=new Set(a.map(e=>e.o));
    if(uniq.size>1){ dupNoteCount++; nb.add(a[0].beat);   // 箇所=グループ数（同拍の別マスは別カウント）
      for(const e of a){ dupNoteSet.add(e.o);
        if(e.o.kind==='chain'){ const arr=dupChainCells.get(e.o)||[]; arr.push({beat:e.beat,x:e.x,y:e.y}); dupChainCells.set(e.o,arr); } } } }
  const ml=new Map();
  for(const ev of lightEvents){ const k=Math.round((ev.beat||0)*960)+'|'+ev.et;
    const a=ml.get(k)||[]; a.push(ev); ml.set(k,a); }
  dupLightSet=new Set(); const lb=new Set(); dupLightCount=0;
  for(const a of ml.values()) if(a.length>1){ dupLightCount++; a.forEach(o=>dupLightSet.add(o)); lb.add(a[0].beat||0); }
  dupNoteBeats=[...nb].sort((a,b)=>a-b); dupLightBeats=[...lb].sort((a,b)=>a-b);
  dupNoteList=[...dupNoteSet].sort((a,b)=>((((a.beat??a.b))||0)-(((b.beat??b.b))||0))||((a.x||0)-(b.x||0))||((a.y||0)-(b.y||0)));   // 個々の重複アイテム（拍→列→段順。チェーンは頭拍b）
  dupLightList=[...dupLightSet].sort((a,b)=>((a.beat||0)-(b.beat||0))||((a.et||0)-(b.et||0))||((a.i||0)-(b.i||0)));
  if(_dupNoteIdx>=dupNoteList.length) _dupNoteIdx=-1; if(_dupLightIdx>=dupLightList.length) _dupLightIdx=-1;
}
// ‹›=重複アイテムを1個ずつ選択して移動（kind: 'n'=ノーツ/ボム, 'l'=ライト）
function dupJumpItem(kind,dir){
  const list=kind==='n'?dupNoteList:dupLightList;
  if(!list.length) return; if(playing) pause();
  let idx=kind==='n'?_dupNoteIdx:_dupLightIdx;
  const selSet=kind==='n'?selection:lightSelection;   // 現在の単一選択が重複アイテムなら、その位置から移動
  if(selSet.size===1){ const p=list.indexOf([...selSet][0]); if(p>=0) idx=p; }
  idx=(idx<0)?(dir>0?0:list.length-1):(((idx+dir)%list.length)+list.length)%list.length;   // 端でループ
  if(kind==='n') _dupNoteIdx=idx; else _dupLightIdx=idx;
  const it=list[idx];
  if(kind==='n'){ selection=new Set([it]); lightSelection.clear(); gizmoMode=it.kind==='chain'?null:'move'; }
  else { lightSelection=new Set([it]); selection.clear(); }
  seekEase(((it.beat??it.b))||0);   // カメラも着地点（再生ヘッド）へ寄る
  stat(tf('msg.dupNav','重複{kind} {n}/{total} を選択',{kind:kind==='n'?t('word.notes','ノーツ'):t('word.light','ライト'),n:idx+1,total:list.length}));
}

// ============ data & meshes ============
// note:{kind:'note',beat,x,y,c,d,raw} bomb:{kind:'bomb',beat,x,y,raw}
// wall:{kind:'wall',beat,x,y,dur,w,h,raw} arc:{kind:'arc',b,c,x,y,d,mu,tb,tx,ty,tc,tmu,m,raw}
// chain:{kind:'chain',b,c,x,y,d,tb,tx,ty,sc,s,raw}  raw.cpm/la/s2d/fcp=曲線調整（標準外）
let notes=[], bombs=[], walls=[], arcs=[], chains=[];
/** チェーン曲線のグローバル既定（新規チェイン・raw未指定時） */
let chainCurveGlobal={...CHAIN_CURVE_DEFAULTS};
let meshes=[]; // {obj,group}
function cellPos(x,y){ return [(1.5-x)*LANE+NOTE_DX, BASE_Y+y*LAYER]; }   // レーン軸反転（NLE基準）＋ノーツ帯のXオフセット。ノーツ側のワールドXは必ずここを通す

function buildNote(n){
  const g=new THREE.Group();
  const box=new THREE.Mesh(noteGeo,mat(n.c)); box.userData.obj=n;
  if(n.d>=4&&n.d<=7) box.rotation.z=-Math.PI/4;   // レーン軸反転に伴う鏡映
  if(diffV3&&n.raw&&typeof n.raw.a==='number'&&n.raw.a) g.rotation.z=-THREE.MathUtils.degToRad(n.raw.a);   // 角度の微調整（.dat の a・＋＝反時計回り）。以前は 3D に出ず、書き出しにだけ入っていた（2026-12-17）
  g.add(box); g.userData.body=box;   // 通過発光でマテリアルを差し替えるためのボディ参照
  g.scale.z=NOTE_THIN;               // 編集ビューは1/4厚（プレビュー描画の直前だけ実寸に戻す）
  attachNoteArrowMarks(g, n.d, n, 0);
  const [px,py]=cellPos(n.x,n.y); g.userData.obj=n; g.position.set(px,py,(n.beat-cur)*ZPB); return g;
}
// 通常ノーツと同一の矢印/ドット貼り付け
const NOTE_MARK_Z=0.235;
/** 下半分カット後の箱中心（下面=セル中心 y=0） */
const CHAIN_HEAD_LIFT=CHAIN_HEAD_SIZE.h/2;
function attachNoteArrowMarks(grp, d, obj, markY=0){
  if(d===8){
    const m=new THREE.Mesh(markGeo,dotMatS);
    m.position.set(0,markY,-NOTE_MARK_Z); m.rotation.set(0,Math.PI,0); m.userData.obj=obj; grp.add(m);
    const mb=new THREE.Mesh(markGeo,dotMatS);
    mb.position.set(0,markY,NOTE_MARK_Z); mb.rotation.set(0,0,0); mb.userData.obj=obj; grp.add(mb);
    return;
  }
  const deg=DIR_ANGLE[d]??0;
  const m=new THREE.Mesh(markGeo,arrowMatS);
  m.position.set(0,markY,-NOTE_MARK_Z);
  m.rotation.set(0,Math.PI,-THREE.MathUtils.degToRad(deg));
  m.userData.obj=obj; grp.add(m);
  const mb=new THREE.Mesh(markGeo,arrowMatS);
  mb.position.set(0,markY,NOTE_MARK_Z);
  mb.rotation.set(0,0,THREE.MathUtils.degToRad(deg));
  mb.userData.obj=obj; grp.add(mb);
}
// ---- 直前ノーツ表示（補助グリッドへの描画。グリッド本体は playDiamond の直後で定義） ----
/** 基準拍rbより前（rb自身は含まない）の赤/青それぞれ最後の拍のノーツ群。同じ拍に複数あれば全部 */
function lastNotesBefore(rb){
  const EPS=1e-6, best=[null,null];
  const consider=(c,beat,x,y,d)=>{ if(!(beat<rb-EPS)) return;
    const i=c===0?0:1, b=best[i];
    if(!b||beat>b.beat+EPS) best[i]={beat,items:[{x,y,d}]};
    else if(Math.abs(beat-b.beat)<=EPS) b.items.push({x,y,d}); };
  for(const n of notes) consider(n.c,n.beat,n.x,n.y,n.d);
  for(const ch of chains) consider(ch.c,ch.tb,ch.tx,ch.ty,ch.d);   // チェーン=尾が終点・向きは頭のd
  return best;
}
let auxKey='', auxMats=null;
const AUX_OPACITY=0.6;   // 実ノーツと見分けがつくよう半透明（ユーザー指定 2026-09-27。0.35ではスペクトル帯と重なると見えなかった）
const AUX_SPLIT_S=0.65, AUX_SPLIT_D=0.2;   // 赤青同マス時の縮小率と、マス中心からの斜めずらし量（マス幅/高さ比）
function updateAuxPrev(rb){
  const best=lastNotesBefore(rb);
  const key=mat(0).color.getHex()+'/'+mat(1).color.getHex()+'|'   // ノーツ色のカスタム変更にも追従
    +best.map(b=>b?b.beat+':'+b.items.map(t=>t.x+','+t.y+','+t.d).join(';'):'-').join('|');
  if(key===auxKey) return; auxKey=key;   // 変化した時だけ作り直す
  if(!auxMats){ const tr=m=>{ const c=m.clone(); c.transparent=true; c.opacity=AUX_OPACITY; c.depthWrite=false; return c; };
    auxMats={note:[tr(mat(0)),tr(mat(1))],arrow:tr(arrowMatS),dot:tr(dotMatS)}; }
  for(const c of [0,1]){ auxMats.note[c].color.copy(mat(c).color); auxMats.note[c].emissive?.copy(mat(c).emissive); }
  while(auxNotes.children.length) auxNotes.remove(auxNotes.children[0]);
  const cl=(v,hi)=>Math.max(0,Math.min(hi,Math.round(v||0)));
  // 赤青が同じマスに入った時だけ、そのマスの中で斜めに分けて縮小（赤=画面左上 / 青=画面右下。画面左=ワールド+x）
  const cellsOf=b=>new Set(b?b.items.map(it=>cl(it.x,3)+','+cl(it.y,2)):[]);
  const cRed=cellsOf(best[0]), cBoth=new Set([...cellsOf(best[1])].filter(k=>cRed.has(k)));
  best.forEach((b,c)=>{ if(!b) return;
    for(const it of b.items){ const d=it.d??8;
      const g=new THREE.Group();
      const box=new THREE.Mesh(noteGeo,auxMats.note[c]);
      if(d>=4&&d<=7) box.rotation.z=-Math.PI/4;   // buildNoteと同じ鏡映
      g.add(box); attachNoteArrowMarks(g,d,null,0);
      for(const m of g.children) if(m!==box) m.material=(d===8?auxMats.dot:auxMats.arrow);
      box.renderOrder=6; for(const m of g.children) if(m!==box) m.renderOrder=7;   // スペクトル帯(renderOrder=5)より後に描く＝帯の向こうでも埋もれない
      const cx=cl(it.x,3), cy=cl(it.y,2), both=cBoth.has(cx+','+cy);
      const sc=AUX_S*(both?AUX_SPLIT_S:1), sg=c===0?1:-1;
      g.scale.set(sc,sc,sc*NOTE_THIN);
      const [px,py]=auxCellPos(cx,cy);
      g.position.set(px+(both?sg*AUX_SPLIT_D*LANE*AUX_S:0),py+(both?sg*AUX_SPLIT_D*LAYER*AUX_S:0),0);   // 補助グリッドの面上にそろえる
      auxNotes.add(g); } });
  tagHelper(auxNotes);
}
/** チェーン親専用: 中央▲を箱中心に置く（通常ノーツの縁寄せ▲は半分箱で角に潰れる）。
    箱が向きに完全回転する（リファレンス図準拠）ため、マーク位置も回転後の箱中心へ追従させる */
function attachChainHeadMarks(grp, d, obj){
  const [mx,my]=chainHeadBoxOffset(chainBoxRotZ(d));   // 回転後の箱中心
  if(d===8){
    const m=new THREE.Mesh(markGeo,dotMatS);
    m.position.set(mx,my,-NOTE_MARK_Z); m.rotation.set(0,Math.PI,0); m.userData.obj=obj; grp.add(m);
    const mb=new THREE.Mesh(markGeo,dotMatS);
    mb.position.set(mx,my,NOTE_MARK_Z); mb.rotation.set(0,0,0); mb.userData.obj=obj; grp.add(mb);
    return;
  }
  const deg=DIR_ANGLE[d]??0;
  const m=new THREE.Mesh(chainHeadMarkGeo,chainHeadArrowMatS);
  m.position.set(mx,my,-NOTE_MARK_Z);
  m.rotation.set(0,Math.PI,-THREE.MathUtils.degToRad(deg));
  m.userData.obj=obj; grp.add(m);
  const mb=new THREE.Mesh(chainHeadMarkGeo,chainHeadArrowMatS);
  mb.position.set(mx,my,NOTE_MARK_Z);
  mb.rotation.set(0,0,THREE.MathUtils.degToRad(deg));
  mb.userData.obj=obj; grp.add(mb);
}
function buildBomb(n){
  const g=new THREE.Group();
  const s=new THREE.Mesh(bombGeo,bombMat); s.userData.obj=n; g.add(s);
  const [px,py]=cellPos(n.x,n.y); g.userData.obj=n; g.position.set(px,py,(n.beat-cur)*ZPB); return g;
}
function wallDims(w0){
  const hh=Math.max(1,Math.min(w0.h,3-w0.y));
  const cx=(1.5-(w0.x+(w0.w-1)/2))*LANE+NOTE_DX;   // レーン軸反転＋ノーツ帯のXオフセット
  const cy=BASE_Y+w0.y*LAYER+(hh-1)*LAYER/2;
  return {hh,cx,cy,len:Math.max(0.12,w0.dur*ZPB)};
}
function buildWall(w0){
  const g=new THREE.Group();
  const {hh,cx,cy,len}=wallDims(w0);
  const geo=new THREE.BoxGeometry(w0.w*LANE-0.04,hh*LAYER-0.04,len);  // 縁は固定幅（端がサイズで動かないように）
  const m=new THREE.Mesh(geo,wallMat);
  m.position.set(cx,cy,len/2); m.userData.obj=w0; m.userData.ownGeo=true; g.add(m);
  const eg=new THREE.EdgesGeometry(geo);
  const e=new THREE.LineSegments(eg,wallEdgeMat);
  e.position.copy(m.position); e.userData.obj=w0; e.userData.ownGeo=true; g.add(e);
  g.userData.obj=w0; g.position.set(0,0,(w0.beat-cur)*ZPB); return g;
}
function buildArc(a){
  const g=new THREE.Group();
  const [hx,hy]=cellPos(a.x,a.y), [tx,ty]=cellPos(a.tx,a.ty);
  const zt=(a.tb-a.b)*ZPB;
  const hv=DIRV[a.d]||[0,0], tv=DIRV[a.tc]||[0,0];
  const p0=new THREE.Vector3(hx,hy,0);
  const p1=new THREE.Vector3(hx-hv[0]*0.55*(a.mu??1),hy+hv[1]*0.55*(a.mu??1),zt*0.25);
  const p3=new THREE.Vector3(tx,ty,zt);
  const p2=new THREE.Vector3(tx+tv[0]*0.55*(a.tmu??1),ty-tv[1]*0.55*(a.tmu??1),zt*0.75);
  const curve=new THREE.CubicBezierCurve3(p0,p1,p2,p3);
  const tube=new THREE.Mesh(new THREE.TubeGeometry(curve,24,0.045,6,false),arcMats[a.c===0?0:1]);
  tube.userData.obj=a; tube.userData.ownGeo=true; g.add(tube);
  g.userData.obj=a; g.position.set(0,0,(a.b-cur)*ZPB); return g;
}
// アーク全体のAABB（buildArcと同じベジェをサンプル。選択ボックス/ギズモ用＝ヘルバ様指定「選択枠はアーク全体」）
function arcBounds(a){
  const [hx,hy]=cellPos(a.x,a.y), [tx,ty]=cellPos(a.tx,a.ty);
  const zt=(a.tb-a.b)*ZPB;
  const hv=DIRV[a.d]||[0,0], tv=DIRV[a.tc]||[0,0];
  const p0=new THREE.Vector3(hx,hy,0);
  const p1=new THREE.Vector3(hx-hv[0]*0.55*(a.mu??1),hy+hv[1]*0.55*(a.mu??1),zt*0.25);
  const p3=new THREE.Vector3(tx,ty,zt);
  const p2=new THREE.Vector3(tx+tv[0]*0.55*(a.tmu??1),ty-tv[1]*0.55*(a.tmu??1),zt*0.75);
  const curve=new THREE.CubicBezierCurve3(p0,p1,p2,p3);
  const mn=new THREE.Vector3(1e9,1e9,1e9), mx=new THREE.Vector3(-1e9,-1e9,-1e9);
  for(let i=0;i<=16;i++){ const pt=curve.getPoint(i/16); mn.min(pt); mx.max(pt); }
  const pad=0.12; mn.subScalar(pad); mx.addScalar(pad);
  return { mn, mx, cx:(mn.x+mx.x)/2, cy:(mn.y+mx.y)/2, cz:(mn.z+mx.z)/2,
           sx:Math.max(0.12,mx.x-mn.x), sy:Math.max(0.12,mx.y-mn.y), sz:Math.max(0.12,mx.z-mn.z) };
}
// 幽霊ノーツ制度は廃止（ヘルバ様指示）: チェーン頭/尾に対応する隠しノーツは作らない・探さない。
// 旧データ/実機.datの「チェーンと重なる頭/尾ノーツ」は読み込み境界で absorbChainCompanionNotes が吸収変換する。
function absorbChainCompanionNotes(notesArr, chainsArr){
  if(!chainsArr||!chainsArr.length||!notesArr||!notesArr.length) return 0;
  const isCompanion=n=>n.kind!=='bomb'&&chainsArr.some(ch=>
    (Math.abs((ch.b||0)-n.beat)<1e-4&&ch.x===n.x&&ch.y===n.y&&ch.c===n.c)||
    (Math.abs((ch.tb||0)-n.beat)<1e-4&&ch.tx===n.x&&ch.ty===n.y&&ch.c===n.c));
  let removed=0;
  for(let i=notesArr.length-1;i>=0;i--){ if(isCompanion(notesArr[i])){ notesArr.splice(i,1); removed++; } }
  return removed;
}
// チェーン全体のAABB（頭〜尾リンク・拍方向Zは圧縮しないローカル座標）
function chainBounds(ch){
  const [hx,hy]=cellPos(ch.x,ch.y), [tx,ty]=cellPos(ch.tx,ch.ty);
  const zt=(ch.tb-ch.b)*ZPB;
  const { links }=chainLinkLayout(ch, hx, hy, tx, ty, zt, {...chainCurveGlobal, dirXSign:-1});
  const zR=Math.max(0.05,0.46*NOTE_THIN*0.5);
  const headRx=CHAIN_HEAD_SIZE.w/2, headRy=CHAIN_HEAD_SIZE.h/2;
  const tailR=Math.max(CHAIN_LINK_SIZE.w,CHAIN_LINK_SIZE.h)/2;
  let mn=new THREE.Vector3(hx-headRx,hy+CHAIN_HEAD_LIFT-headRy,-zR), mx=new THREE.Vector3(hx+headRx,hy+CHAIN_HEAD_LIFT+headRy,zR);
  for(const lk of links){
    const lz=lk.lz??zt*lk.t;
    const lr=Math.max(CHAIN_LINK_SIZE.w,CHAIN_LINK_SIZE.h)/2;
    mn.min(new THREE.Vector3(lk.lx-lr,lk.ly-lr,lz-zR));
    mx.max(new THREE.Vector3(lk.lx+lr,lk.ly+lr,lz+zR));
  }
  mn.min(new THREE.Vector3(tx-tailR,ty-tailR,zt-zR));
  mx.max(new THREE.Vector3(tx+tailR,ty+tailR,zt+zR));
  return { mn,mx, cx:(mn.x+mx.x)/2, cy:(mn.y+mx.y)/2, cz:(mn.z+mx.z)/2,
    sx:mx.x-mn.x, sy:mx.y-mn.y, sz:Math.max(mx.z-mn.z,0.12) };
}
// ノーツ面マーク: 0.4 平面 / 0.46 箱幅 ≒ 87%
const NOTE_MARK_RATIO = 0.4 / 0.46;
/** チェーン各パーツのマーク寸法（箱サイズに比例。リンクは実機同様の均一サイズ＝s2縮小は廃止） */
function chainMarkParams(size) {
  const { w, h, d } = size;
  const face = Math.min(w, h) * NOTE_MARK_RATIO;
  return {
    faceScale: face / 0.4,
    markZ: d * 0.5 * 1.02,
    aspect: h / w,
  };
}
// チェーン各パーツの前後マーク（buildNote と同様: box と兄弟・box のみ斜め回転）
function addThinFaceMarks(grp, markMat, arrowDeg, obj, params = {}) {
  const { faceScale = 1, markZ = 0.235, aspect = 1, markY = 0 } = params;
  const m = new THREE.Mesh(markGeo, markMat);
  m.position.set(0, markY, -markZ);
  m.scale.set(faceScale, arrowDeg != null ? faceScale * aspect : faceScale, 1);
  m.userData.obj = obj;
  if (arrowDeg != null) m.rotation.set(0, Math.PI, -THREE.MathUtils.degToRad(arrowDeg));
  else m.rotation.set(0, Math.PI, 0);
  grp.add(m);
  const mb = new THREE.Mesh(markGeo, markMat);
  mb.position.set(0, markY, markZ);
  mb.scale.set(faceScale, arrowDeg != null ? faceScale * aspect : faceScale, 1);
  mb.userData.obj = obj;
  if (arrowDeg != null) mb.rotation.set(0, 0, THREE.MathUtils.degToRad(arrowDeg));
  else mb.rotation.set(0, 0, 0);   // ●背面: buildNote と同じ（Y=π だと面が内側を向き非表示）
  grp.add(mb);
}
// チェーン親=下半分カット。中央▲を箱中心へ（縁寄せ通常矢印は使わない）
/** 向き d → チェーン頭の箱の rotation.z。基準=ヘルバ様の8方向リファレンス図（2026-07-12決定版）:
    箱は向きに完全回転（左右向きは縦長）。平らな切り口が進行方向(リンク側)を向き、面取りは反対側。
    式: DIR_ANGLE[d]+180（全方向共通）。ドット(8)は無回転。
    ※箱のオフセット（切り口=セル中心に置くための持ち上げ）も回転に追従させること（chainHeadBoxOffset）。 */
function chainBoxRotZ(d){
  if(d>=0&&d<=7) return THREE.MathUtils.degToRad((DIR_ANGLE[d]??0)+180);
  return 0;
}
/** 回転φに追従した頭箱の中心オフセット（元は(0,+LIFT)＝切り口がセル中心を通る位置） */
function chainHeadBoxOffset(phi){
  return [-Math.sin(phi)*CHAIN_HEAD_LIFT, Math.cos(phi)*CHAIN_HEAD_LIFT];
}
function addChainHeadVisual(parent, wx, wy, wz, col, d, ch){
  const grp=new THREE.Group();
  grp.position.set(wx,wy,wz);
  grp.scale.z=NOTE_THIN;
  const box=new THREE.Mesh(chainHeadGeo,col);
  const phi=chainBoxRotZ(d);
  const [ox,oy]=chainHeadBoxOffset(phi);
  box.position.set(ox,oy,0);   // 切り口=セル中心（箱は進行方向の後ろ側に座る）
  box.rotation.z=phi;
  box.userData.obj=ch;
  box.userData.partRole='head';
  grp.userData.obj=ch; grp.userData.partRole='head';   // マーク面クリックでも部位が拾えるように
  grp.userData.body=box;   // 通過発光でマテリアルを差し替えるためのボディ参照（ノーツと同じ仕組み）
  grp.add(box);
  attachChainHeadMarks(grp, d, ch);
  parent.add(grp);
  return grp;
}
function buildChain(ch){
  const g=new THREE.Group();
  const [hx,hy]=cellPos(ch.x,ch.y), [tx,ty]=cellPos(ch.tx,ch.ty);
  const zt=(ch.tb-ch.b)*ZPB;
  const col=mat(ch.c);
  const thin=NOTE_THIN;
  const { links }=chainLinkLayout(ch, hx, hy, tx, ty, zt, {...chainCurveGlobal, dirXSign:-1});
  const headGrp=addChainHeadVisual(g, hx, hy, 0, col, ch.d, ch);
  g.userData.body=headGrp.userData.body;   // 通過発光の対象＝頭ボックス（ノーツのjudgment-planeフラッシュと同じ仕組み）
  // リンクの向き=ベジェ接線（実機式）。頭→尾の角度補間・尾の向き上書き(td)は実機非反映のため廃止（ヘルバ様決定 2026-07-12）
  for(let li=0; li<links.length; li++){
    const lk=links[li];
    const isTail=li===links.length-1;
    const lz=lk.lz??zt*lk.t;
    const linkMark=chainMarkParams(CHAIN_LINK_SIZE);
    const linkGrp=new THREE.Group();
    linkGrp.position.set(lk.lx,lk.ly,lz);
    linkGrp.rotation.z=THREE.MathUtils.degToRad(lk.ang);   // 接線角（実機のリンクの向き）
    linkGrp.scale.z=thin;
    const linkBox=new THREE.Mesh(chainLinkGeo,col);
    linkBox.userData.obj=ch;
    linkBox.userData.partRole=isTail?'tail':'link';
    linkGrp.userData.obj=ch; linkGrp.userData.partRole=isTail?'tail':'link';   // ●マーク面クリックでも部位が拾えるように
    linkGrp.add(linkBox);
    addThinFaceMarks(linkGrp, dotMatS, null, ch, linkMark);   // 子ノーツ(テール含む)は回転しても常に●（ヘルバ様指摘）
    g.add(linkGrp);
  }
  { const { pts }=sampleChainCurve(ch, hx, hy, tx, ty, zt, 24, {...chainCurveGlobal, dirXSign:-1});
    const curvePts=pts.map(p=>new THREE.Vector3(p.x,p.y,p.z));
    const cgeom=new THREE.BufferGeometry().setFromPoints(curvePts);
    const cmat=new THREE.LineBasicMaterial({color:ch.c===0?0xff6688:0x55aaff,transparent:true,opacity:0.42});
    const cl=new THREE.Line(cgeom,cmat); cl.userData.ownGeo=true; g.add(cl); }
  g.userData.obj=ch; g.position.set(0,0,(ch.b-cur)*ZPB); return g;
}
function extendClipForChain(ch){
  const sec=clipSectionAt('n',ch._tr,ch.b);
  if(sec) extendClipToFit(sec,ch.b,ch.tb);
}
// ワールドZ→拍。メッシュは毎フレーム viewBeat() 基準で配置されるため、変換も必ず同じアンカーを使う。
// （旧: cur基準。他画面操作後などで vwB(ビュー固定)や補正により viewBeat≠cur になると、ドラッグした瞬間に
//   b/tb が (cur−viewB) ぶん飛んでチェインが崩壊して見えるバグの原因＝ヘルバ様報告）

// ---- チェーン視覚編集（曲線表示 + 尾/頭/向きハンドル + 尾・向きミニギズモ） ----
const chainOverlay=new THREE.Group(); noteRoot.add(chainOverlay); tagHelper(chainOverlay);
let chainHandles=[], chainDrag=null, chainGizmoHandles=[], chainGizmoDrag=null;
const CHAIN_GIZMO_DEFS=[
  {dir:[-1,0,0], axis:'x', sign:1,  color:0xff5566},
  {dir:[1,0,0],  axis:'x', sign:-1, color:0xff5566},
  {dir:[0,1,0],  axis:'y', sign:1,  color:0x55dd66},
  {dir:[0,-1,0], axis:'y', sign:-1, color:0x55dd66},
  {dir:[0,0,1],  axis:'z', sign:1,  color:0x4499ff},
  {dir:[0,0,-1], axis:'z', sign:-1, color:0x4499ff},
];
/** チェーン/アークのミニギズモを箱面に密着させる半サイズ */
function chainHeadGizmoHalf(){
  const {w,h,d}=CHAIN_HEAD_SIZE;
  return { x:w/2, y:h/2, z:d*NOTE_THIN/2 };
}
function chainLinkGizmoHalf(){
  const {w,h,d}=CHAIN_LINK_SIZE;
  return { x:w/2, y:h/2, z:d*NOTE_THIN/2 };
}
function makeChainGizmoArrow(def){
  const grp=new THREE.Group();
  const m=new THREE.MeshBasicMaterial({color:def.color});
  const shaft=new THREE.Mesh(new THREE.CylinderGeometry(0.014,0.014,0.18,8),m);
  shaft.position.y=0.09; grp.add(shaft);
  const cone=new THREE.Mesh(new THREE.ConeGeometry(0.058,0.15,10),m);
  cone.position.y=0.24; grp.add(cone);
  grp.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),new THREE.Vector3(...def.dir));
  grp.scale.setScalar(0.6);   // 頭/尾のミニギズモは一回り小さく（ヘルバ様指定）
  grp.userData.chainGizmoArrow=def;
  grp.children.forEach(c=>c.userData.chainGizmoArrow=def);
  tagHelper(grp);
  return grp;
}
// その方向へ1ステップでも動けるか（動けない矢印は出さない＝ヘルバ様指定。def.signはグリッド系の増分）
function chainGizmoUsable(role, ch, def){
  const s=def.sign;
  if(role==='head'){
    if(def.axis==='x'){ const nx=(ch.x||0)+s; return nx>=0&&nx<=3; }
    if(def.axis==='y'){ const ny=(ch.y||0)+s; return ny>=0&&ny<=2; }
    return s>0 || (ch.b||0)-snap>=-1e-6;                   // 拍: 前へは常に可・後ろは拍0まで
  }
  if(role==='tail'){
    if(def.axis==='x'){ const nx=(ch.tx||0)+s; return nx>=0&&nx<=3; }
    if(def.axis==='y'){ const ny=(ch.ty||0)+s; return ny>=0&&ny<=2; }
    return s>0 || (ch.tb||0)-snap>=(ch.b||0)-1e-6;         // 拍: 前へは常に可・後ろは頭と同拍まで
  }
  return true;   // dir等は常に表示
}
function attachChainGizmoAt(pos, role, chain, axes, half){
  const anchor=new THREE.Group();
  anchor.position.copy(pos);
  const off=0.05;
  for(const def of CHAIN_GIZMO_DEFS){
    if(!axes.includes(def.axis)) continue;
    if(!chainGizmoUsable(role,chain,def)) continue;   // 盤端・拍下限で動けない方向の矢印は非表示
    const g=makeChainGizmoArrow(def);
    g.position.set(def.dir[0]*(half.x+off),def.dir[1]*(half.y+off),def.dir[2]*(half.z+off));
    g.userData.chainGizmo={role,chain,arrow:def,center:pos.clone()};
    anchor.add(g); chainGizmoHandles.push(g);
  }
  chainOverlay.add(anchor);
}
function clearChainOverlay(){
  chainOverlay.children.forEach(ch=>{ if(ch.userData.ownGeo) ch.geometry.dispose(); });
  while(chainOverlay.children.length) chainOverlay.remove(chainOverlay.children[0]);
  chainHandles=[]; chainGizmoHandles=[];
}
let _chainOvIdSeq=0, _chainOverlayKey=null;
// 毎フレーム(_tick)から呼ばれるため、選択/チェーン内容/再生ヘッド位置に変化が無ければ
// ジオメトリを丸ごと作り直さない（毎フレーム全破棄・再生成していたのが重さの原因＝ヘルバ様報告のラグ対策）
function updateChainOverlay(){
  const cs=selChains().filter(c=>layerVisible('n',c._tr||0));
  const as=selArcs().filter(a=>layerVisible('n',a._tr||0));   // アークもチェーンと同じオーバーレイ機構に乗せる（ヘルバ様指定「チェインの操作にできるだけ合わせる」）
  const visible=(cs.length||as.length)&&!lightMode&&!box&&!pasteFollow;   // placeMode条件は撤去＝常時武装でオーバーレイが永久に消える問題の解消（選択中のチェーン/アークが有る時だけ出る）
  // キーには実際に描画で使うZ(本体メッシュのgroup.position.z)も含める＝cur以外(viewB/vwB)の変化でも
  // 確実にオーバーレイが追従する（キャッシュ導入で新たな取り残しを作らないため）
  const key=visible?(JSON.stringify(chainCurveGlobal)+'|'+chainSelPart+'|'+cs.map(c=>{
    const id=c._ovid??(c._ovid=++_chainOvIdSeq);
    const mEntry0=meshes.find(m=>m.obj===c);
    const gz0=mEntry0?mEntry0.group.position.z:(c.b-cur)*ZPB;
    return id+':'+gz0.toFixed(4)+':'+[c.b,c.x,c.y,c.d,c.tb,c.tx,c.ty,c.sc,c.s,JSON.stringify(c.raw||null)].join(',');
  }).join(';')+'|'+as.map(a=>{
    const id=a._ovid??(a._ovid=++_chainOvIdSeq);
    const mEntry0=meshes.find(m=>m.obj===a);
    const gz0=mEntry0?mEntry0.group.position.z:(a.b-cur)*ZPB;
    return id+':'+gz0.toFixed(4)+':'+[a.b,a.x,a.y,a.d,a.tb,a.tx,a.ty,a.tc,a.mu,a.tmu,a.m].join(',');
  }).join(';')):'';
  if(key===_chainOverlayKey) return;
  _chainOverlayKey=key;
  clearChainOverlay();
  if(!visible) return;
  const showGizmo=cs.length===1&&chainSelPart==='child';   // ミニギズモは子ノーツ選択時のみ（頭選択=全体移動ギズモだけ＝ヘルバ様指定）
  for(const ch of cs){
    // 本体メッシュは viewB 基準(m.group.position.z)で毎フレーム位置決めされる（updateGizmoと同じ方式）。
    // ここを独自に (ch.b-cur)*ZPB で再計算すると、ビュー固定(vwB)中や再生中のレイテンシ補正でcur≠viewBとなり、
    // 選択枠/矢印/曲線オーバーレイだけ本体からズレる（他画面へ切替→戻ってチェーンに触ると崩れて見えるバグの原因）
    const mEntry=meshes.find(m=>m.obj===ch);
    const gz=mEntry?mEntry.group.position.z:(ch.b-cur)*ZPB;
    const [hx,hy]=cellPos(ch.x,ch.y), [tx,ty]=cellPos(ch.tx,ch.ty);
    const zt=(ch.tb-ch.b)*ZPB;
    const col=ch.c===0?0xff6688:0x55aaff;
    const { pts,midx,midy }=sampleChainCurve(ch, hx, hy, tx, ty, zt, 36, {...chainCurveGlobal, dirXSign:-1});
    const vecs=pts.map(p=>new THREE.Vector3(p.x,p.y,gz+p.z));
    const hg=new THREE.BufferGeometry().setFromPoints(vecs);
    const hl=new THREE.Line(hg,new THREE.LineBasicMaterial({color:col,transparent:true,opacity:0.95}));
    hl.userData.ownGeo=true; chainOverlay.add(hl);
    { const armMat=new THREE.LineBasicMaterial({color:0x7dffc8,transparent:true,opacity:0.45});
      for(const seg of [[hx,hy,gz,midx,midy,gz],[midx,midy,gz,tx,ty,gz+zt]]){
        const ag=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(seg[0],seg[1],seg[2]),new THREE.Vector3(seg[3],seg[4],seg[5])]);
        const al=new THREE.Line(ag,armMat); al.userData.ownGeo=true; chainOverlay.add(al); }
    }
    // 向き(dir)の黄色球ハンドルは廃止＝回転はAlt+ホイールで行う（ヘルバ様指定・ドラッグ用ハンドルは不要）
    const headPos=new THREE.Vector3(hx,hy+CHAIN_HEAD_LIFT,gz);
    const tailPos=new THREE.Vector3(tx,ty,gz+zt);
    const headHalf=chainHeadGizmoHalf();
    const tailHalf=chainLinkGizmoHalf();
    if(showGizmo){
      attachChainGizmoAt(headPos,'head',ch,['x','y','z'],headHalf);
      attachChainGizmoAt(tailPos,'tail',ch,['x','y','z'],tailHalf);
    }
  }
  const showArcGizmo=as.length===1;   // アークは頭/尾どちらも常にミニギズモ表示（チェーンの「子」相当・部位選択の概念は無い）
  for(const a of as){
    const mEntry=meshes.find(m=>m.obj===a);
    const gz=mEntry?mEntry.group.position.z:(a.b-cur)*ZPB;
    const [hx,hy]=cellPos(a.x,a.y), [tx,ty]=cellPos(a.tx,a.ty);
    const zt=(a.tb-a.b)*ZPB;
    const headPos=new THREE.Vector3(hx,hy,gz);
    const tailPos=new THREE.Vector3(tx,ty,gz+zt);
    const ptHalf={x:0.16,y:0.16,z:0.16};   // アーク端点は箱を持たないため固定の小半径
    if(showArcGizmo){
      attachChainGizmoAt(headPos,'head',a,['x','y','z'],ptHalf);
      attachChainGizmoAt(tailPos,'tail',a,['x','y','z'],ptHalf);
    }
  }
}
function pickChainGizmo(e){
  if(!chainGizmoHandles.length) return null;
  setPtr(e);
  const hit=raycaster.intersectObjects(chainGizmoHandles,true)[0];
  if(!hit) return null;
  let o=hit.object;
  while(o&&!o.userData.chainGizmo) o=o.parent;
  return o?o.userData.chainGizmo:null;
}
function pickChainHandle(e){
  if(!chainHandles.length) return null;
  setPtr(e);
  const hit=raycaster.intersectObjects(chainHandles,false)[0];
  return hit?hit.object.userData.chainHandle:null;
}
function startChainGizmoDrag(cg){
  snapshot();
  const ch=cg.chain, d=cg.arrow;
  const ld=new THREE.Vector3(...d.dir);
  const center=cg.center.clone();
  const t0=axisParam(center,ld);
  if(cg.role==='tail'){
    chainGizmoDrag={role:'tail',chain:ch,d,ld,t0,center,orig:{tx:ch.tx,ty:ch.ty,tb:ch.tb}};
  } else if(cg.role==='head'){
    chainGizmoDrag={role:'head',chain:ch,d,ld,t0,center,orig:{b:ch.b,x:ch.x,y:ch.y,tb:ch.tb}};
  } else {
    const [hx,hy]=cellPos(ch.x,ch.y);
    chainGizmoDrag={role:'dir',chain:ch,d,ld,t0,center,orig:{d:ch.d,hx,hy,hxH:center.x,hyH:center.y}};
  }
}
function applyChainGizmoDrag(){
  if(!chainGizmoDrag) return;
  const {role,chain:ch,d,ld,t0,center,orig}=chainGizmoDrag;
  const t=axisParam(center,ld);
  const unit=d.axis==='x'?LANE:d.axis==='y'?LAYER:snap*ZPB;
  const steps=Math.round((t-t0)/unit);
  if(steps===0){
    if(role==='tail'){ ch.tx=orig.tx; ch.ty=orig.ty; ch.tb=orig.tb; }
    else if(role==='head'){ ch.b=orig.b; ch.x=orig.x; ch.y=orig.y; ch.tb=orig.tb; }
    else { ch.d=orig.d; }
    refreshMesh(ch); updateChainOverlay(); return;
  }
  if(role==='tail'){
    let tx=orig.tx, ty=orig.ty, tb=orig.tb;
    if(d.axis==='x') tx=Math.max(0,Math.min(3,orig.tx+steps*d.sign));
    else if(d.axis==='y') ty=Math.max(0,Math.min(2,orig.ty+steps*d.sign));
    else tb=Math.max(ch.b,beatTidy(orig.tb+steps*d.sign*snap));   // 下限=頭と同拍（縦積み形へ戻せる。旧: b+snap強制で戻れなかった＝ヘルバ様報告）
    ch.tx=tx; ch.ty=ty; ch.tb=tb;
    stat(tf('msg.chainTail','尾: 列{tx} 段{ty} 拍{tb}',{tx,ty,tb:tb.toFixed(2)}));
  } else if(role==='head'){
    let b=orig.b, x=orig.x, y=orig.y, tb=orig.tb;
    if(d.axis==='x') x=Math.max(0,Math.min(3,orig.x+steps*d.sign));
    else if(d.axis==='y') y=Math.max(0,Math.min(2,orig.y+steps*d.sign));
    else b=Math.max(0,beatTidy(orig.b+steps*d.sign*snap));
    ch.b=b; ch.x=x; ch.y=y;
    if(ch.tb<ch.b) ch.tb=ch.b;   // 尾は頭より過去に置けない（同拍=縦積みはOK）
    stat(tf('msg.chainHead','頭: 列{x} 段{y} 拍{b}',{x,y,b:b.toFixed(2)}));
  } else {
    const hxH=orig.hxH+(d.axis==='x'?steps*d.sign*LANE:0);
    const hyH=orig.hyH+(d.axis==='y'?steps*d.sign*LAYER:0);
    ch.d=nearestCutDirection(angleFromWorldDelta(hxH-orig.hx,hyH-orig.hy));
    stat(tf('msg.chainDir','向き: {dir}',{dir:DIRICON[ch.d]}));
  }
  _flatDirty=true;
  (ch.kind==='arc'?extendClipForArc:extendClipForChain)(ch);
  refreshMesh(ch);
  updateChainOverlay();
  refreshChainPanel();
  refreshArcPanel();
}
function endChainGizmoDrag(){
  if(!chainGizmoDrag) return;
  flushFlatEdits();
  chainGizmoDrag=null;
  metaDirty=true;
}
function startChainDrag(h,e){
  // 掴んだ時点では何も変更しない（選択クリックで位置が飛ぶバグの修正＝ヘルバ様報告）。
  // 4px以上動いたら初めてドラッグ扱い。適用は「掴んだ床点からの相対移動量」方式＝
  // レイがノーツを突き抜けて奥の床に当たる絶対投影のワープを原理的に排除。
  const ch=h.chain;
  setPtr(e);
  const f0=new THREE.Vector3();
  if(!raycaster.ray.intersectPlane(floorPlane,f0)) f0.set(0,0,0);
  chainDrag={...h, sx:e.clientX, sy:e.clientY, f0:{x:f0.x,y:f0.y,z:f0.z},
    orig:{b:ch.b,x:ch.x,y:ch.y,tb:ch.tb,tx:ch.tx,ty:ch.ty,d:ch.d}, moved:false};
}
function applyChainDrag(e){
  if(!chainDrag) return;
  if(!chainDrag.moved){
    if(Math.hypot(e.clientX-chainDrag.sx, e.clientY-chainDrag.sy)<4) return;   // クリック（選択）では動かさない
    chainDrag.moved=true; snapshot();   // 実際に動かし始めた時だけ履歴
  }
  setPtr(e);
  if(!raycaster.ray.intersectPlane(floorPlane,_fv)) return;
  const ch=chainDrag.chain, o=chainDrag.orig, f0=chainDrag.f0;
  const dgx=Math.round(-(_fv.x-f0.x)/LANE), dgy=Math.round((_fv.y-f0.y)/LAYER), dbz=(_fv.z-f0.z)/ZPB;   // 相対移動量（レーン軸はワールド反転）
  if(chainDrag.role==='tail'){
    ch.tx=Math.max(0,Math.min(3,o.tx+dgx)); ch.ty=Math.max(0,Math.min(2,o.ty+dgy));
    ch.tb=Math.max(ch.b,snapV(o.tb+dbz));   // 下限=頭と同拍（縦積み形へ戻せる）
  } else if(chainDrag.role==='head'){
    ch.x=Math.max(0,Math.min(3,o.x+dgx)); ch.y=Math.max(0,Math.min(2,o.y+dgy));
    ch.b=Math.max(0,snapV(o.b+dbz));
    if(ch.tb<ch.b) ch.tb=ch.b;   // 尾は頭より過去に置けない（同拍=縦積みはOK）
  } else if(chainDrag.role==='dir'){
    const [hx,hy]=cellPos(ch.x,ch.y);
    ch.d=nearestCutDirection(angleFromWorldDelta(_fv.x-hx,_fv.y-hy));
  }
  _flatDirty=true;
  (ch.kind==='arc'?extendClipForArc:extendClipForChain)(ch);
  refreshMesh(ch);
  updateChainOverlay();
  refreshChainPanel();
  refreshArcPanel();
}
function endChainDrag(){
  if(!chainDrag) return;
  if(chainDrag.moved){ flushFlatEdits(); metaDirty=true; }
  chainDrag=null;
}

// チェーンの頭・尾・子リンクをレイキャスト（ホイール操作・ドラッグの当たり判定）
function pickChainPart(e){
  if(lightMode) return null;
  // ノーツとライトはワールド座標上で重なっているため、モードで拾う対象を必ず分ける（2026-07-18の表示改修）。
  setPtr(e);
  const groups=meshes.filter(m=>{
    const o=m.obj;
    return o.kind==='chain'&&layerVisible('n',o._tr||0)&&!objLockedN(o)&&m.group.visible;   // ロック中レーンのチェーンは触れない（ヘルバ様指摘）
  }).map(m=>m.group);
  const hits=raycaster.intersectObjects(groups,true);
  for(const h of hits){
    let o=h.object;
    while(o){
      const role=o.userData?.partRole;
      if((role==='head'||role==='tail'||role==='link')&&o.userData.obj?.kind==='chain'){
        return {role,obj:o.userData.obj};
      }
      o=o.parent;
    }
  }
  return null;
}
function pickChainArcEndpoint(e){
  const p=pickChainPart(e);
  return p&&(p.role==='head'||p.role==='tail')?p:null;
}
function extendClipForArc(a){
  const sec=clipSectionAt('n',a._tr,a.b);
  if(sec) extendClipToFit(sec,a.b,a.tb);
}
// アークの頭/尾/本体をレイキャスト（チェーンと違いアークは1本のチューブのみ＝実メッシュにpartRoleタグが無いため、
// ヒット点と端点ワールド座標の近接度で判定。ヘルバ様指定「チェインの操作にできるだけ合わせる」の受け皿）
// アーク頭/尾は実ノーツがそのまま残る仕様のため、細いチューブの数学的端点ちょうどを狙うレイは筒の開口部を素通りして外れる
// （TubeGeometryはclosed=falseで両端キャップ無し）。実際にユーザーが自然にクリックする「頭/尾のノーツそのもの」も
// 判定対象に含める＝チェーンの頭/尾箱と同じ感覚でクリックできるようにする。
// ※これは選択中アークの端点上のAlt+ホイール（向き）用。クリックはノーツの選択を優先する（pickCurveEndpoint・objUnder＝2026-10-06）
const ARC_ENDPOINT_NEAR=0.5;
function arcRoleAt(a,point){   // 筒の上の点 point が頭/尾の近く(ARC_ENDPOINT_NEAR)か、本体か
  const mEntry=meshes.find(m=>m.obj===a); const gz=mEntry?mEntry.group.position.z:(a.b-cur)*ZPB;
  const [hx,hy]=cellPos(a.x,a.y), [tx,ty]=cellPos(a.tx,a.ty);
  const zt=(a.tb-a.b)*ZPB;
  const dh=point.distanceTo(new THREE.Vector3(hx,hy,gz)), dt=point.distanceTo(new THREE.Vector3(tx,ty,gz+zt));
  if(dh<=ARC_ENDPOINT_NEAR&&dh<=dt) return 'head';
  if(dt<=ARC_ENDPOINT_NEAR&&dt<dh) return 'tail';
  return 'body';
}
function pickArcPart(e,notesAsEnds=true){   // notesAsEnds=false: 端のノーツは拾わず筒だけを見る
  setPtr(e);
  const arcObjs=arcs.filter(o=>layerVisible('n',o._tr||0)&&!objLockedN(o));
  if(!arcObjs.length) return null;
  const targets=[];   // {group, isNote, arc, role}
  for(const m of meshes){
    if(!m.group.visible) continue;
    const o=m.obj;
    if(o.kind==='arc'&&arcObjs.includes(o)){ targets.push({group:m.group, isNote:false, arc:o}); continue; }
    if(o.kind==='note'&&notesAsEnds){
      for(const a of arcObjs){
        if(arcEndIs(a,'h',o)&&o.c===a.c){ targets.push({group:m.group, isNote:true, arc:a, role:'head'}); }   // 拍は arcEndIs と同じ幅で比べる（3連符の拍の最後の桁のずれで端のノーツを見落とさない）
        else if(arcEndIs(a,'t',o)&&o.c===a.c){ targets.push({group:m.group, isNote:true, arc:a, role:'tail'}); }
      }
    }
  }
  const hits=raycaster.intersectObjects(targets.map(t=>t.group),true);
  for(const h of hits){
    let root=h.object; while(root&&!targets.some(t=>t.group===root)) root=root.parent;
    const t=root&&targets.find(x=>x.group===root); if(!t) continue;
    if(t.isNote) return {role:t.role, obj:t.arc};
    return {role:arcRoleAt(t.arc,h.point), obj:t.arc};
  }
  return null;
}
// クリックで掴むアークの端: 筒の端だけ。端にノーツがある時や、手前に別の物が見えている時はそちらを選ぶ（objUnderが端のノーツを優先する）。
// 以前は端のノーツもアークの端として掴んだため、ノーツを掴んで動かしたいのにアークの端しか動かせなかった（2026-10-06）
function pickArcEndpoint(e){
  if(lightMode) return null;   // ノーツとライトはワールド座標上で重なっているため（2026-07-18の表示改修）
  const p=pickArcPart(e,false);
  return p&&(p.role==='head'||p.role==='tail')&&objUnder(e)===p.obj?p:null;
}
// チェーン/アーク共通: 頭/尾の掴み判定（掴みドラッグの入口。チェーンは実メッシュタグ・アークは近接判定＝優先度はチェーン→アーク）
function pickCurveEndpoint(e){
  return pickChainArcEndpoint(e)||pickArcEndpoint(e);
}
// アークの筒の上の点から、その端につながったノーツ（表示中・ロック無し）: ①レイがその端のノーツも通っている ②筒の端の近くを指している。
// objUnder で筒よりノーツを選ぶのに使う（ノーツ優先・2026-10-06）
function arcEndNoteAt(a,point,hits){
  const shown=n=>n&&n.kind==='note'&&!objLockedN(n)&&meshes.some(m=>m.obj===n&&m.group.visible);
  for(const h of hits){ let o=h.object; while(o&&!o.userData.obj)o=o.parent; const n=o&&o.userData.obj;
    if(shown(n)&&(arcEndIs(a,'h',n)||arcEndIs(a,'t',n))) return n; }
  const role=arcRoleAt(a,point); if(role==='body') return null;
  const n=notes.find(n=>arcEndIs(a,role==='head'?'h':'t',n));
  return shown(n)?n:null;
}

const BUILDERS={note:buildNote,bomb:buildBomb,wall:buildWall,arc:buildArc,chain:buildChain};
function addObj(o){ const grp=BUILDERS[o.kind](o); grp.traverse(c=>{ c.layers.set(3); c.layers.enable(5); }); noteRoot.add(grp); meshes.push({obj:o,group:grp}); }   // 3=編集ビュー・5=プレビュー（通過で外す）
function removeObjMesh(o){ const i=meshes.findIndex(m=>m.obj===o); if(i>=0){
  meshes[i].group.traverse(ch=>{ if(ch.userData.ownGeo) ch.geometry.dispose(); }); // 固有ジオメトリを破棄（リーク対策）
  noteRoot.remove(meshes[i].group); meshes.splice(i,1); } }
function refreshMesh(o){ removeObjMesh(o); addObj(o); }
// 位置だけ変わった時の軽量更新（ノーツ/ボム用。再構築せずグループを動かす）
// ---- 実機プレビュー ミラープール（ArcViewer移植）: 編集メッシュとは別に、プレビュー専用レイヤー6へ実機挙動で描く ----
function syncPos(o){ const m=meshes.find(m=>m.obj===o); if(!m) return;
  const [px,py]=cellPos(o.x,o.y); m.group.position.x=px; m.group.position.y=py; }
function arrOf(kind){ return kind==='note'?notes:kind==='bomb'?bombs:kind==='wall'?walls:kind==='arc'?arcs:chains; }
// 幽霊ノーツ制度は廃止（ヘルバ様指示）: チェーンは頭/尾の座標を自分で持ち、notes側に隠しノーツを一切残さない。
// 作成時=選択2ノーツを削除して変換、削除時=チェーン本体のみ、書き出し時=頭colorNoteをチェーンから合成。
function removeObj(o){ const a=arrOf(o.kind); const i=a.indexOf(o); if(i>=0)a.splice(i,1); removeObjMesh(o); selection.delete(o); }
function rebuild(){
  meshes.forEach(m=>{ m.group.traverse(ch=>{ if(ch.userData.ownGeo) ch.geometry.dispose(); }); noteRoot.remove(m.group); });
  meshes=[];
  [...notes,...bombs,...walls,...arcs,...chains].filter(o=>layerVisible('n',o._tr||0)).forEach(addObj);   // 幽霊廃止: notesは常に全表示
  refreshChainPanel();
  refreshArcPanel();
  refreshJdInfo();   // 難易度切替でNJS/オフセットが変わる
}

// state
let BPM=120, songDur=0, cur=0, snap=0.5, brush={c:0,d:1,type:'note'};
// ---- テンポパート（曲中のBPM変更。V3譜面のbpmEventsとして書き出す＝Beat Saber本体でも実際に速度が変わる） ----
// tempoParts: [{beat, bpm}] を必ずbeat昇順で保持。BPM(上の変数)は「拍0〜最初のパートまで」の基準テンポ。
// 拍番号は据え置きで、テンポを変えると後ろの絶対時刻が自動でズレる（bpmEventsそのままの標準挙動）。
let tempoParts=[];
function sortTempoParts(){ tempoParts.sort((a,b)=>a.beat-b.beat); }
// 譜面(.dat)のテンポ変化 → テンポパート。V3=bpmEvents{b,m}（b を省いた物は拍0）/ V2=_BPMChanges{_time,_BPM}（_bpmChanges・_customData の中も）と
// _events の type 100（公式のBPM変化・_floatValue がBPM。以前は読まずにライトとして持っていた）。
// 拍0の変化も取り込む（2026-10-26。以前は捨てていて、Info.dat と違うBPMで始まる譜面は曲の頭から秒がずれた）。Info.dat のBPMはゲームが
// 飛来の計算に使うので、基準BPMは変えずに拍0のテンポパートとして持つ（利用者が手で足すテンポパートは今までどおり拍0.25から）。
// 直前と同じテンポの変化点は意味が無いので省く
function tempoPartsFromDat(d,baseBpm){
  const cd=(d&&d._customData)||{};
  const src=!d?[]:Array.isArray(d.bpmEvents)?d.bpmEvents.map(e=>({beat:+(e.b??0),bpm:+e.m}))
    :[...(d._BPMChanges||d._bpmChanges||cd._BPMChanges||cd._bpmChanges||[]).map(e=>({beat:+e._time,bpm:+e._BPM||+e._bpm})),
      ...(Array.isArray(d._events)?d._events:[]).filter(e=>e&&e._type===100).map(e=>({beat:+(e._time??0),bpm:+e._floatValue}))];
  const byBeat=new Map();   // 同じ拍に複数あれば後に書かれたもの
  for(const p of src) if(isFinite(p.beat)&&p.beat>-1e-6&&p.bpm>0&&isFinite(p.bpm)) byBeat.set(Math.round(Math.max(0,p.beat)*1e6),{beat:Math.max(0,p.beat),bpm:p.bpm});
  const out=[]; let prev=baseBpm;
  for(const p of [...byBeat.values()].sort((a,b)=>a.beat-b.beat)){
    if(Math.abs(p.bpm-prev)<1e-9) continue;
    out.push({beat:p.beat,bpm:p.bpm}); prev=p.bpm; }
  return out;
}
// v4 の AudioData.dat（全難易度で共通のテンポ。bpmData＝音のサンプルの範囲 si〜ei ⇔ 拍の範囲 sb〜eb）→ テンポパート（2026-10-27）。
// 区間の BPM＝(eb−sb)/((ei−si)/songFrequency/60)。サンプルは整数・拍は小数6桁に丸めて書かれるので、計算した BPM には 194.99972 のような端数が出る
//（ランク譜面: 4拍の区間で 194.99972、曲全体の1区間で 256.000069＝曲の終わりで 0.05ms の差）。
// 区間の長さが 0.5ms（短い区間は 1 サンプル）以内で合う、桁の少ない値（195 等。小数3桁まで）に丸める。丸めた後の各区間の頭の秒が元のサンプルの位置から 1ms を超えてずれたら
// 丸めない（それでもずれる＝区間の間が空いている等は drift で知らせる）。最初の区間の BPM は拍0から（その前の拍も同じ BPM とみなす）。
// 直前と同じテンポは省く（tempoPartsFromDat と同じ）＝区間が1つで Info.dat の BPM と同じ譜面はテンポパート無し。→ {tp, drift(秒)}
function tempoFromAudioData(ad,baseBpm){
  const fq=+(ad&&ad.songFrequency), rs=(ad&&Array.isArray(ad.bpmData))?ad.bpmData:[];
  if(!(fq>0)) return {tp:[],drift:0};
  const reg=[];
  for(const r of rs){ if(!r||typeof r!=='object') continue;
    const si=+(r.si??0), ei=+(r.ei??0), sb=+(r.sb??0), eb=+(r.eb??0);
    if(![si,ei,sb,eb].every(Number.isFinite)||ei<=si||eb<=sb) continue;
    reg.push({si,ei,sb,eb,bpm:(eb-sb)/((ei-si)/fq/60)}); }
  reg.sort((a,b)=>a.sb-b.sb);
  if(!reg.length) return {tp:[],drift:0};
  const snap=r=>{ const dur=(r.ei-r.si)/fq;
    for(let k=0;k<=3;k++){ const p=10**k, c=Math.round(r.bpm*p)/p; if(c>0&&Math.abs((r.eb-r.sb)*60/c-dur)<=Math.max(1/fq,0.0005)) return c; }
    return Math.round(r.bpm*1e6)/1e6; };
  const build=bpms=>tempoPartsFromDat({bpmEvents:reg.map((r,k)=>({b:k?r.sb:0,m:bpms[k]}))},baseBpm);
  // 区間の頭の秒のずれ（NLM の拍0＝音の0秒。最初の区間が音の頭から始まらない＝拍0が音の途中にある譜面も、ここでずれとして出る）
  const driftOf=tp=>{ let m=0;
    for(const r of reg) m=Math.max(m,Math.abs(tpBeatToSec(baseBpm,tp,r.sb)-r.si/fq));
    return m; };
  let tp=build(reg.map(snap)), drift=driftOf(tp);
  if(drift>0.001){ const tp2=build(reg.map(r=>Math.round(r.bpm*1e6)/1e6)), d2=driftOf(tp2); if(d2<drift){ tp=tp2; drift=d2; } }
  return {tp,drift};
}
// テンポの表（基準BPM base＋テンポパート parts）での拍⇔秒。beatToTimeTM/timeToBeatTM と同じ計算を、今のテンポ以外の表
// （曲データを読み込む時の難易度ごとのBPM変化）にも使う
function tpBeatToSec(base,parts,b){ let bb=0,bpm=base,tt=0;
  for(const p of parts){ if(p.beat>=b) break; tt+=(p.beat-bb)*60/bpm; bb=p.beat; bpm=p.bpm; }
  return tt+(b-bb)*60/bpm; }
function tpSecToBeat(base,parts,tm){ let bb=0,bpm=base,tt=0;
  for(const p of parts){ const seg=(p.beat-bb)*60/bpm; if(tt+seg>tm) break; tt+=seg; bb=p.beat; bpm=p.bpm; }
  return bb+(tm-tt)*bpm/60; }
/** 譜面のかけら（parseDiffFragment の形）の拍を、テンポの表 from から to へ付け替える（秒は同じ・長さは終わりの拍も付け替えて引く）。新しいかけらを返す */
function retimeFrag(frag,base,from,to){
  const m=b=>Math.round(tpSecToBeat(base,to,tpBeatToSec(base,from,b))*1e6)/1e6;
  const out={}; let mx=0;
  const M=b=>{ if(b>mx) mx=b; return b; };
  out.notes=(frag.notes||[]).map(o=>({...o,beat:M(m(o.beat))}));
  out.bombs=(frag.bombs||[]).map(o=>({...o,beat:M(m(o.beat))}));
  out.walls=(frag.walls||[]).map(o=>{ const b=m(o.beat); return {...o,beat:M(b),dur:Math.round((m(o.beat+(+o.dur||0))-b)*1e6)/1e6}; });
  out.arcs=(frag.arcs||[]).map(o=>({...o,b:M(m(o.b)),tb:M(m(o.tb))}));
  out.chains=(frag.chains||[]).map(o=>({...o,b:M(m(o.b)),tb:M(m(o.tb))}));
  out.lights=(frag.lights||[]).map(o=>({...o,beat:M(m(o.beat))}));
  if(frag._njs) out._njs=frag._njs.map(e=>[m(e[0]),e[1],e[2],e[3]]);   // v4 の NJS の変化も同じ秒の拍へ
  out._max=mx; return out;
}
function bpmAtBeat(b){ let bpm=BPM; for(const p of tempoParts){ if(p.beat>b+1e-9) break; bpm=p.bpm; } return bpm; }
function beatToTimeTM(b){   // 区分的な拍→秒（曲頭=拍0からの経過秒。offset/leadInは呼び出し側で別途加減する）
  let bb=0, bpm=BPM, tt=0;
  for(const p of tempoParts){ if(p.beat>=b) break; tt+=(p.beat-bb)*60/bpm; bb=p.beat; bpm=p.bpm; }
  return tt+(b-bb)*60/bpm;
}
function timeToBeatTM(tm){   // 区分的な秒→拍（beatToTimeTMの逆関数）
  let bb=0, bpm=BPM, tt=0;
  for(const p of tempoParts){ const segT=(p.beat-bb)*60/bpm; if(tt+segT>tm) break; tt+=segT; bb=p.beat; bpm=p.bpm; }
  return bb+(tm-tt)*bpm/60;
}
// Musicクリップの長さは秒(sg.dur)で保持しているため、拍換算は開始拍(sg.beat)からの区分的な変換が必要
// （テンポパートを跨ぐセグメントで単純な sg.dur*BPM/60 だと長さがズレる）。
function segEndBeat(sg){ return timeToBeatTM(beatToTimeTM(sg.beat)+sg.dur); }
function segBeatsOf(sg){ return segEndBeat(sg)-sg.beat; }
// ジャンプのイージング: 瞬間移動だと視線が追えず「どこへ行ったか分からない」ため、短いスクロールで飛ぶ
let curAnim=null;   // {from,to,start,dur,last} tickが進める。他の操作がcurを触ったら自動中断
// 3Dビューのアンカー拍: 拍番号クリックでビューを固定し、ヘッド（赤ライン）だけが画面内を飛ぶ（NLEと同じ）
let vwB=null;       // null=ヘッド追従（従来どおり世界がスクロール）
let vwPlayD=null;   // 再生中のヘッド画面位置（cur-vwB、再生開始時に確定）。再生中のみビューがヘッドと等速スクロール（±20拍キープ）
// 原則: 停止中にシステムがビュー/カメラを動かすことは絶対にない（動かすのは使用者のみ）。旧・描画窓スライド＋カメラ補償は構造欠陥のため全廃
function viewBeat(){ if(vwB!=null) return vwB;   // レイテンシ補正はミリ秒オーダーの微小量なので、現在地点のBPM(bpmAtBeat)で近似して十分（テンポパートを跨いでも実用上ズレない）
  return (playing&&!rpLink)? cur-(((actx.outputLatency||actx.baseLatency||0)+avOffset/1000)*bpmAtBeat(cur)/60) : cur; }   // REPLAY とつないでいる間はリプレイの絵が基準＝NLM の音の遅れは引かない
// keep=true: 再生中なら止めずに、着地点から鳴らし続ける（イージング無し・曲末とその先へは止める）。付けない時は今までどおり止める（物を選んで見せる移動）
function seekEase(target,dur,keep){ target=Math.max(0,target); const go=!!keep&&playing&&!pastSongEnd(target); if(playing&&!go) pause();
  vwB=null;   // 3Dは世界スクロールでヘッド追従へ
  tlViewB0=null; tlB0=Math.max(0,target-tlSpan*0.5);   // NLE窓を常にヘッド中心へ飛ばす（手動パンも解除＝再生バー/ショートカットで必ず再生ヘッドへ飛ぶ。ヘルバ様指定）
  try{ camToHead(); }catch(_){}   // 3Dカメラもヘッドへ寄せる（「.」キーと同じ＝3D EDITでも再生ヘッドへ飛ぶ）
  curAnim={from:cur,to:target,start:performance.now(),dur:dur||240,last:cur};
  if(go) play(); }   // play() が着地点（curAnim.to）から鳴らす
// 3Dカメラを再生ヘッドへ寄せる: タイムライン軸(Z)の平行移動だけ（角度・高さ・横位置は不変）。
// カメラ固定モードは注視点をヘッド(z=0)へ。配置モードは定位置ビューの注視点がヘッドより先(z=4.08)にあるのでそこへ
// （以前はモードによらずz=0へ寄せていたため、配置モードで先頭・曲末・マーカーへ飛ぶたびに定位置カメラが約4ずれた）
function camToHead(){ if(camFree&&camMode==='place') return;   // 飛ぶカメラ・覚えた視点のまま（配置モードのカメラは再生ヘッドに付いてくるので、寄せなくてもヘッドは同じ所に見える）
  const tz=camMode==='place'?placeCamPreset().tgt[2]:0;
  const dz=tz-controls.target.z; camera.position.z+=dz; controls.target.z+=dz; controls.update(); }
// ==== 再生位置をその場で動かす・つかんで動かす（2026-12-17） ====
// 再生中に動かしても止めず、動かした先から鳴らし続ける（以前は必ず止まっていた）。play()・stopS() の中身は変えず、呼ぶ側のここで決める。
// - 1 回の移動（構成の帯のクリック等）＝headJump（窓は動かさない）。窓と 3D をヘッドへ寄せる移動は seekEase(拍,0,true)
// - つかむ（数字の目盛りのドラッグ）＝押した時に headGrab(マウスの x, 目盛りのキャンバス)。動かす・離すは window の pointermove／pointerup が受けるので、
//   どの目盛りも押した時に呼ぶだけでよい。つかんでいる間は止めて無音（位置を動かすたびに鳴らし直すと音が細切れになる）、離した所から続ける
// 止めたままにする物: 曲末とその先・物を選んで見せる移動（譜面チェックの拍・審査の指摘・重複・リンクの親・同じ向きのランプ・REPLAY の印）・←→ の 1 コマ送り
/** 拍 b が曲の終わり（最後の Music の区間の終わり）か、その先か（＝鳴らす物が無い。再生すると先頭へ繰り返してしまう） */
function pastSongEnd(b){ const e=msegs().reduce((m,sg)=>Math.max(m,beatToTimeTM(sg.beat)+sg.dur),0); return e>0&&beatToTimeTM(b)>=e-0.03; }
/** その拍へ（窓は動かさない）。再生中ならその拍から続ける */
function headJump(b){ b=Math.max(0,b); if(playing&&pastSongEnd(b)) pause();
  curAnim=null; cur=b; offset=beatToTimeTM(cur); if(playing){ tlSettle(cur); play(); } }
// つかんでいる間: {cv:目盛りのキャンバス, x:マウスの x, x0・t0:押した所と時刻, last:前のフレーム, edge0:押した所が端の中か（±1・出たら 0）, resume:離したら再生する, b:最後に入れた拍}。
var hdGrab=null;   // var＝作る前に参照されても TDZ で落ちない
const GRAB_MOVE_PX=4, GRAB_EDGE_MS=150;   // これだけ動かして・これだけ経つまでは、端の近くでも窓を送らない（クリックでは窓を動かさない）
function headGrab(x,cv){ if(hdGrab) headDrop();
  const resume=playing; if(playing) pause(); curAnim=null; tlSeekHover=null;
  const r=cv.getBoundingClientRect(), now=performance.now();
  tlFrozen=tlWindow(cur); hdGrab={cv,x,x0:x,t0:now,last:now,edge0:Math.sign(edgeScrollRate(x-r.left,TLGUT,r.width)),resume,b:null}; headPut(); }
/** つかんでいるマウスの x の拍（スナップ・表示窓の中）へ再生位置を置く */
function headPut(){ const r=hdGrab.cv.getBoundingClientRect(), w=tlWindow(cur);
  const sx=Math.max(TLGUT,Math.min(r.width,hdGrab.x-r.left));
  let b=Math.max(0,snapV(w.b0+(sx-TLGUT)/Math.max(1,r.width-TLGUT)*w.span));
  if(Math.abs(hdGrab.x-hdGrab.x0)>=GRAB_MOVE_PX){ const e=w.b0+w.span, c=b>e+1e-6?snapV(b-snap):b<w.b0-1e-6?snapV(b+snap):b;   // ドラッグ中は、スナップで窓の外へ出た拍を 1 目盛り内側へ（線が見えなくならないように）
    if(c>=w.b0-1e-6&&c<=e+1e-6) b=c; }
  if(b===hdGrab.b) return; hdGrab.b=b; cur=b; offset=beatToTimeTM(cur); }   // 同じ拍なら触らない（REPLAY の同期が送り直さないように）
/** つかんだまま窓の端の近く（EDGE_PX）にいる間、窓を送る（_tick の頭で毎フレーム）。右は最後のボックス＋4拍（tlEnd）まで・左は先頭まで。
 * 押した所がもう端の中だった時は、さらに外へ動かした時だけ送る（端をつかんで内側へ動かす時に、窓が逆へ動かないように） */
function headEdge(){ const g=hdGrab, now=performance.now(), dt=Math.min(0.1,(now-g.last)/1000); g.last=now;
  if(!tlFrozen) tlFrozen=tlWindow(cur);   // つかんだまま Ctrl+ホイール（tlWheel が固定を外す）＝その窓で固定し直す
  const r=g.cv.getBoundingClientRect(), v=edgeScrollRate(g.x-r.left,TLGUT,r.width), dx=g.x-g.x0;
  if(!v){ g.edge0=0; return; }
  if(now-g.t0<GRAB_EDGE_MS||Math.abs(dx)<GRAB_MOVE_PX||(Math.sign(v)===g.edge0&&dx*v<0)) return;
  const w=tlFrozen, b0=Math.max(0,Math.min(Math.max(w.b0,tlEnd()-w.span),w.b0+v*w.span*dt));
  if(b0===w.b0) return;
  tlFrozen={b0,span:w.span}; if(tlViewB0!=null) tlViewB0=b0; else tlB0=b0;   // 窓そのものも動かす＝離した後に元の所へ戻らない
  headPut(); }
function headDrop(){ const g=hdGrab; if(!g) return; hdGrab=null; tlFrozen=null;
  if(g.resume&&!playing&&!pastSongEnd(cur)){ tlSettle(cur); play(); } }
addEventListener('pointermove',e=>{ if(hdGrab){ hdGrab.x=e.clientX; headPut(); } });
addEventListener('pointerup',headDrop);   // 別アプリへの切替・pointercancel でも離す（cancelTransientDrags）
// ==== 配置モード / 編集モード（Qで切替・ヘルバ様指定）====
// 'place'=配置: カメラ=定位置ビュー＋タイムライン追従（再生しながらちょっとづつ置く）／ 'edit'=編集: カメラ自由・再生に非追従（カメラと再生は完全独立）
let camMode='edit';
// 2026-07-18: ヘルバ様がスクリーンショットで指定した構図に合わせて再設定（旧 pos:[-5.2,4.4,-5.0] tgt:[0.2,0.3,3.0]）。
// 赤い再生ヘッド枠の四隅の画素位置から逆算したもので、注視点までの距離は旧設定とほぼ同じ（10.4 対 10.3）＝
// 中ドラッグの回転量やホイールのズーム感は従来どおり。
const PLACE_CAM_DEF={pos:[-6.57,3.07,-3.74],tgt:[-0.97,-1.16,4.08]};   // 配置モードの定位置ビュー（3/4アングル・Ctrl+.プリセットとは別枠。localStorageで上書き可）
// v=2 でないプリセットは無視して既定へ落とす。2026-07-18のレイアウト改修でノーツ帯が動いたため、
// 旧レイアウト時代に手で保存された値（注視点が x≒0＝今は何も無い場所）を読むと、起動直後に何も映らない画面になる。
// 書き込み側はUIに無くコンソール専用なので、版を上げても失うものは無い。
function placeCamPreset(){ try{ const j=JSON.parse(localStorage.getItem('bsnm_placecam')); if(j&&j.v===2&&j.pos&&j.tgt) return j; }catch(_){} return PLACE_CAM_DEF; }
let camFree=false;   // ChroMapper モードで、飛ぶカメラか覚えた視点を使った（定位置から離れている）。定位置へ戻す操作（Shift+J・Q）で false
function flyPlaceCam(){ camFree=false; vwB=null;   // ヘッド追従へ（ヘッド=z0基準の定位置ビュー）
  const p=placeCamPreset();
  try{ camera.position.set(p.pos[0],p.pos[1],p.pos[2]); controls.target.set(p.tgt[0],p.tgt[1],p.tgt[2]); controls.update(); }catch(_){} }
// 編集モードの俯瞰ビュー（タイムライン横向き・再生ヘッド=左端の定点。zは再生ヘッド相対＝入った時点のヘッド位置に合わせて配置し、以後カメラは追従しない・ヘルバ様指定 2026-07-14）
// pos/tgt の z は「再生ヘッドからの相対Z」（flyEditCamで headZ を加算）
// 2026-07-17: 遠すぎたため注視点からのオフセットを 1/1.77 に縮めて寄せた（旧 pos:[-15,9,8]・ヘルバ様指定）。角度は据え置き＝見え方の向きは変わらない
// 2026-07-18: ノーツとライトを同じ場所へ集約した改修に合わせ、レーン帯を画面いっぱいに収める画角へ変更
// （ヘルバ様がスクリーンショットで指定。旧 pos:[-9.56,5.08,8] tgt:[-2.5,0,8] は帯が左右に分かれていた頃の構図）。
// 注視点をレーン帯の中央へ寄せ、距離を詰めて俯角を約66°に。拍の間隔と10レーンの収まりを実測で合わせてある。
// 2026-09-21: スペクトログラム帯が加わり見る範囲が広がったため、注視点はそのまま距離を2.2倍に引いた（旧 pos:[-6.11,5.89,8]・距離6.45→14.2）。
// 配置モードの定位置ビュー（注視点までの距離≒10.4）より明確に遠くして、切り替えた時に画角の違いが分かるようにしてある。
const EDIT_CAM_DEF={pos:[-9.27,12.96,8],tgt:[-3.48,0,8]};
function editCamPreset(){ try{ const j=JSON.parse(localStorage.getItem('bsnm_editcam')); if(j&&j.v===2&&j.pos&&j.tgt) return j; }catch(_){} return EDIT_CAM_DEF; }   // v=2判定の理由は placeCamPreset を参照
// ノーツとライトは同じ場所に重ねてあるので、編集カメラもモードで分けない＝TABで切り替えても視点は動かない
// （モード別の画角にすると、切り替えのたびにカメラを飛ばすか、片方が変な角度のまま残るかの二択になる）。
function flyEditCam(){ camFree=false; const headZ=(cur-viewBeat())*ZPB;   // 再生ヘッドのワールドZ（この瞬間で固定＝カメラは以後ヘッドに連動しない）
  const p=editCamPreset();
  try{ camera.position.set(p.pos[0],p.pos[1],p.pos[2]+headZ); controls.target.set(p.tgt[0],p.tgt[1],p.tgt[2]+headZ); controls.update(); }catch(_){} }
// ※savePlaceCam(配置モードの定位置ビュー保存)はUIから呼ばれず死んでいたため撤去（監査 2026-07-14。placeCamPreset/EDIT/PLACE_CAM_DEFは生存）
function setCamMode(mode){ if(mode===camMode) return;
  camMode=mode;
  if(mode==='place'){ if(!lightMode) setPlaceMode(true); flyPlaceCam(); stat(tf('msg.camModePlace','配置モード：カメラ追従・再生しながら配置（{key} でカメラ固定へ）',{key:hkStr('camMode')})); }   // ライト中はノーツ配置(placeMode)を触らない＝ライトはcamModeで赤パネル固定/自由が切替（ヘルバ様指定 2026-07-13）
  else { if(vwB==null) vwB=viewBeat(); flyEditCam(); stat(tf('msg.camModeEdit','カメラ固定モード：再生してもビューは動きません（{key} で配置へ）',{key:hkStr('camMode')})); }   // 編集モードは俯瞰ビューへ移動（ヘルバ様指定 2026-07-14）。配置ツールは維持＝セレクト廃止に伴い勝手に武装解除しない（配置済みのクリック=選択で両立）
  if(typeof updateModeIndicator==='function') updateModeIndicator(); }
function toggleCamMode(){ setCamMode(camMode==='place'?'edit':'place'); }
function updateModeIndicator(){ const lbl=document.getElementById('camModeLbl'); if(!lbl) return;
  lbl.textContent=camMode==='place'?t('ui.modePlace','配置モード'):t('ui.modeEdit','カメラ固定モード');
  const box=document.getElementById('camModeInd'); if(box) box.classList.toggle('placeon',camMode==='place'); }
let selection=new Set();
// 分割（snap）はどれも 1/n（snapVals）。拍は「整数 k ÷ n」で作る＝3連符（1/3・1/6）でも、どの経路で作っても同じ値（最後の桁までそろう）。
// 以前の Math.round(b/snap)*snap は 1/3 だと k×(1/3) の丸めで k/3 と最後の桁が違う値になることがあった（2 のべき乗の分割は前と同じ値）
const snapV=b=>{ const n=Math.round(1/snap); return Math.abs(n*snap-1)<1e-9?Math.round(b*n)/n:Math.round(b/snap)*snap; };

// ---- undo / redo ----
const HIST_MAX=512;                                         // 統一履歴の深さ（ヘルバ様指定）
// 一本化: {d:対象ドメイン, s:差し戻しダンプ, diff:その編集をした難易度} を発生順に積む（NLE/NOTES/LIGHT混在）。
// diff を持たせることで難易度をまたいでも1本の履歴で辿れる＝切替そのものは履歴に積まない（空振りのUndoを作らないため・ヘルバ様指定 2026-07-17）
const undoStack=[], redoStack=[];
let _histGest=null;   // 1回のドラッグの間だけ入る Set（色の選択画面の円・明るさの帯・数値の帯＝ndColorEdit の commit）。その間は領域ごとに最初の1回だけ積む＝ドラッグ前の状態が1つ残る
function pushHist(d,s2){ if(d==='note'||d==='light') _flatDirty=true;   // 3D編集(note/light)=フラットが変わった→contentへ要反映
  if(_histGest){ if(_histGest.has(d)) return; _histGest.add(d); }   // 以前は動かすたびに積み、元の色に戻すのにUndoが何回も要った
  undoStack.push({d,s:s2,diff:currentDiffName}); if(undoStack.length>HIST_MAX) undoStack.shift(); redoStack.length=0; }
function dumpDomain(d){
  if(d==='node') return JSON.stringify({sections,graphIO,edges:graphEdges,extra:extraNodes.map(({handle,...r})=>r),
    cuts:[...cutSet],altIns,altOuts,altSongs:altSongs.map(({handle,...r})=>r),activeUids,
    song:songNode?(({handle,...r})=>r)(songNode):null,songDeleted,musicBeat,musicSegs,markers,tempoParts,
    laySel:[...layerSel],musSel:[...musicSelSet],lanesN:notesLanes,lanesL:lightLanes});   // 選択・マーカーも履歴の一部（マーカー作成/削除もUndo可）
    // 色（RED 等）は入れない＝色の正は設定ノード（INFO の 'info' の控えに入る）。'node' の操作は色を変えない。以前は色を控えて戻していて、
    // 色に触れない操作（マーカー等）の Undo でブースト色が派生色（laserBoostCols）に置き換わり、色の選択画面で変えた後なら本体の色だけが古い色に戻って設定ノードと食い違った（2026-12-13）
  if(d==='diffs'){   // 全難易度のライト（自動ライティング用）: 今の難易度は'node'、他の難易度はクリップとフラットのライト。レーン追加でずれるロックも含める
    const curK=(currentDiffName||'').toLowerCase(), others={};
    for(const k in projDiffs){ if(k===curK||!projDiffs[k]) continue; const st=projDiffs[k];
      others[k]={name:st.name,v3:!!st.v3,sections:st.sections||[],lightEvents:st.lightEvents||[],notes:st.notes||[],bombs:st.bombs||[],walls:st.walls||[],arcs:st.arcs||[],chains:st.chains||[]}; }   // ノーツ類も（リンクの子は他の難易度のフラットも変える・2026-10-19）。name/v3＝やり直しで作り直す時用
    const absent=OUT_DIFFS.map(dn=>(dn+'Standard.dat').toLowerCase()).filter(k=>k!==curK&&!projDiffs[k]);   // まだ無い難易度（難易度間コピーで作られる）＝戻す時に消す
    // anaMade＝解析の結果から「クリップを作った」の印（溝のボタンを暗くする）。解析からクリップを作る操作の Ctrl+Z で印も戻すため。
    // 解析の結果そのものの変化は全部 'ana' の履歴に積まれる＝ここで戻す時の結果は控えた時と同じなので、印だけを戻せばよい
    return JSON.stringify({node:dumpDomain('node'),others,absent,locks:[...layerLockS],anaMade:!!(songAna&&songAna.made())}); }
  if(d==='ana') return JSON.stringify((songAna&&songAna.save())||null);   // 曲の解析の結果（帯・付け直した名前）
  if(d==='review') return JSON.stringify((reviewPanel&&reviewPanel.save())||null);   // 審査の指摘（読み込み・消す・済みの印・返事）
  if(d==='tempo') return JSON.stringify({bpm:BPM,off:songNode?songNode.offset:null});   // 曲の解析の「適用」（BPM・無音追加）。BPMの欄は履歴に積まないので専用の領域
  if(d==='info') return JSON.stringify({g:{...infoGraph,cam:undefined},sel:[..._inSel]});   // ビュー(cam)は履歴対象外
  if(d==='light') return JSON.stringify({lightEvents,sel:[...lightSelection].map(ev=>lightEvents.indexOf(ev)).filter(i2=>i2>=0)});
  return JSON.stringify({notes,bombs,walls,arcs,chains,
    sel:[...selection].map(o=>[o.kind,arrOf(o.kind).indexOf(o)]).filter(p=>p[1]>=0)});
}
function restoreDomain(d,s2){
  const v=JSON.parse(s2);
  if(d==='diffs'){
    const curK=(currentDiffName||'').toLowerCase();
    for(const k in v.others){ let st=projDiffs[k]; const o=v.others[k];
      // やり直し: その操作で作った難易度（戻した時に absent で消した物）を作り直す。作られる難易度は空の土台から（難易度間コピー・解析からクリップを作る）。
      // 以前は作り直さず、他の難易度に作ったクリップ（リンクの子）がやり直しで消えていた
      if(!st&&k!==curK&&o.name) st=projDiffs[k]={name:o.name,v3:o.v3!==false,base:EMPTY_V3(),notes:[],bombs:[],walls:[],arcs:[],chains:[],lightEvents:[],sections:[]};
      if(st){ st.sections=o.sections; st.lightEvents=o.lightEvents;
        for(const f of ['notes','bombs','walls','arcs','chains']) if(o[f]) st[f]=o[f]; } }
    for(const k of v.absent||[]) if(k!==curK) delete projDiffs[k];
    restoreDomain('node',v.node);   // 先にレーン（ロックのずらしも含む）を戻し、ロックは保存した状態そのものに置き換える
    layerLockS.clear(); for(const k of v.locks||[]) layerLockS.add(k);
    if(songAna&&typeof v.anaMade==='boolean') songAna.setMade(v.anaMade);
    return; }
  if(d==='ana'){ if(songAna) songAna.load(v); metaDirty=true; return; }
  if(d==='review'){ if(reviewPanel) reviewPanel.load(v); metaDirty=true; return; }
  if(d==='tempo'){ anaSetTempoRaw(v.bpm,v.off); metaDirty=true; return; }
  if(d==='node'){
    // handleはJSON不可なので現物から引き継ぐ
    const covH=new Map(extraNodes.filter(x=>x.handle).map(x=>[x.id,x.handle]));
    const sgH=new Map(altSongs.filter(x=>x.handle).map(x=>[x.uid,x.handle]));
    const kh=songNode&&songNode.handle;
    sections=v.sections; graphIO=v.graphIO; graphEdges=v.edges;
    extraNodes=v.extra||[]; extraNodes.forEach(x=>{ if(covH.has(x.id)) x.handle=covH.get(x.id); });
    cutSet=new Set(v.cuts||[]);
    altIns=v.altIns||[]; altOuts=v.altOuts||[];
    altSongs=v.altSongs||[]; altSongs.forEach(x=>{ if(sgH.has(x.uid)) x.handle=sgH.get(x.uid); });
    activeUids=v.activeUids||{in:null,out:null,song:null};
    songNode=v.song||null; if(songNode&&kh) songNode.handle=kh;
    songDeleted=!!v.songDeleted; musicBeat=+v.musicBeat||0;
    musicSegs=v.musicSegs||null;
    if(Array.isArray(v.markers)){ markers=v.markers; _mkSeq=Math.max(_mkSeq,markers.length); }   // マーカーもUndo/Redoで往復
    if(Array.isArray(v.tempoParts)) tempoParts=v.tempoParts;   // テンポパートもUndo/Redoで往復
    metaDirty=true;
    layerSel=new Set(v.laySel||[]); musicSelSet=new Set(v.musSel||[]);   // 選択も復元
    // レーンの増減は一番上で行い全体を同じ段数ずらす＝戻る/やり直す時はレーン数の差だけロックもずらす（ロックは 'node' の履歴に入っていないため）
    if(v.lanesN){ shiftLocks('n',v.lanesN-notesLanes); notesLanes=v.lanesN; }
    if(v.lanesL){ shiftLocks('l',v.lanesL-lightLanes); lightLanes=v.lanesL; }
    relinkDiffEdges();   // 色は戻さない（dumpDomain の 'node' の説明）
    // 戻したクリップが正＝未反映のフラット（3D編集）は書き戻さない。書き戻すと、ノーツのUndoの直後（同じ描画フレーム内）に
    // レーン数の変わるUndoが続いた時、レーン番号の違う戻したクリップへ今のノーツが書き込まれ、別のクリップへ移っていた
    //（undo/redo は戻す前に flushFlatEdits 済み＝編集はやり直し用の写しに入っている）
    _flatDirty=false;
    compileLayersToFlat();                                  // フラットへ再展開（位置=真実。旧ノード画面の合成処理はチェーン順でbeatを上書きしUndo/Redoを破壊していた）
  } else if(d==='info'){
    const cam=infoGraph.cam;                       // 現在のビューは維持
    infoGraph=v.g; infoGraph.cam=cam;
    _inSel=new Set(v.sel||[]);
    sanitizeInfoGraph();
    { // handle（ランタイムのみ）は復元後の出力先と同じフォルダを指す時だけ引き継ぐ。実パスがあれば実パスで比べる（tryAutoRestoreNativeInputs と同じ）。
      // 以前は名前だけで比べ、同じ名前の別の場所（C:\…\CustomLevels と D:\…\CustomLevels）へ選び直してUndoすると、画面は前のパスに戻るのに書き出しは選び直した方へ行っていた。
      // 合わなければ未接続（「再接続」で選び直し）。控え（_outHandles）からも外す＝後でアクティブを選び直した時に古いhandleが戻らない
      const fits=(h,o2)=>!!(h&&o2&&((h.nativePath||o2.outDirPath)?h.nativePath===o2.outDirPath:h.name===o2.outDirName));   // 実パスの無いブラウザのhandleは従来どおり名前で
      for(const oid in _outHandles) if(!fits(_outHandles[oid],infoGraph.outs[oid])) delete _outHandles[oid];
      const ao=infoGraph.activeOut, o=infoGraph.outs[ao];   // 書き出し先ミラーを復元後の姿へ再同期（表示と実書き出し先の乖離防止）
      outDirHandle=(o&&_outHandles[ao])||null;
      if(o&&graphIO&&graphIO.out){ graphIO.out.folderName=o.folderName||''; graphIO.out.outDirName=o.outDirName||''; graphIO.out.outDirPath=o.outDirPath||''; } }
    _infoSnapT=0;   // Undo直後の再入力が600ms窓に飲まれて履歴が取れなくなるのを防ぐ
    layoutInfoNodes(); applyInfoGraph(); infoSelApply();
  } else if(d==='light'){
    lightEvents=v.lightEvents;
    lightSelection=new Set((v.sel||[]).map(i2=>lightEvents[i2]).filter(Boolean));   // 選択も復元
  } else {
    notes=v.notes; bombs=v.bombs; walls=v.walls; arcs=v.arcs; chains=v.chains;
    rebuild();
    selection=new Set((v.sel||[]).map(([k2,i2])=>arrOf(k2)[i2]).filter(Boolean));   // 選択も復元（rebuild後に張り直し）
  }
  metaDirty=true;
}
const DOM_LABEL={note:'NOTES',light:'LIGHT',node:'NODE',info:'INFO',diffs:'ALL DIFFS',ana:'ANALYSIS',tempo:'BPM',review:'REVIEW'};
function snapshot(dom){
  const d=dom||(lightMode?'light':'note');
  pushHist(d,dumpDomain(d));
}
// 履歴の項目が別の難易度のものなら、そこへ戻してから差し戻す。
// projDiffs に居る＝loadDiffの同期パス（awaitを通らない）なので、その場で切替が完了する。
// 履歴がある＝必ず訪問済み＝projDiffsに居る、ので.dat再パースの非同期パスには入らない。
function gotoHistDiff(e){
  if(!e.diff||e.diff===currentDiffName) return '';
  if(!projDiffs[e.diff.toLowerCase()]) return '';   // 未訪問（通常あり得ない）＝切替えずその場で差し戻す
  loadDiff(e.diff);                                  // 入口で stashCurrentDiff() が走る＝今の難易度の編集内容は保たれる
  const sel=document.getElementById('diff'); if(sel) sel.value=e.diff;   // プルダウンの表示も追従
  return e.diff.replace(/Standard\.dat$/i,'');
}
// ライト/ノーツの差し戻しは、何が戻ったか見えるように表示モードも寄せる（履歴には積まない＝表示だけ）
function syncHistView(d){
  if(d==='light'&&!lightMode) setLightMode(true);
  else if(d==='note'&&lightMode) setLightMode(false);
}
function undo(){ const e=undoStack.pop();
  if(!e){ stat('取り消す操作がありません'); return; }
  const moved=gotoHistDiff(e); syncHistView(e.d);
  flushFlatEdits();   // 未反映の3D編集を今のクリップへ確定してから、やり直し用の写しを取る（restoreDomain('node') は戻したクリップへ書き戻さない）
  _lkQuiet=true;   // 戻した親の中身で子を作り直す時、「親を編集した」の帯は出さない
  redoStack.push({d:e.d,s:dumpDomain(e.d),diff:currentDiffName}); restoreDomain(e.d,e.s);
  if(e.d==='note'||e.d==='light') _flatDirty=true;   // フラット復元→contentへ再同期（NLEミニロールと整合）
  stat(tf('msg.undo','取り消し {dom}（残り{n}）',{dom:DOM_LABEL[e.d]+(moved?' @'+moved:''),n:undoStack.length})); }
function redo(){ const e=redoStack.pop();
  if(!e){ stat('やり直す操作がありません'); return; }
  const moved=gotoHistDiff(e); syncHistView(e.d);
  flushFlatEdits();   // undo と同じ
  _lkQuiet=true;
  undoStack.push({d:e.d,s:dumpDomain(e.d),diff:currentDiffName}); restoreDomain(e.d,e.s);
  if(e.d==='note'||e.d==='light') _flatDirty=true;   // フラット復元→contentへ再同期
  stat(tf('msg.redo','やり直し {dom}（残り{n}）',{dom:DOM_LABEL[e.d]+(moved?' @'+moved:''),n:redoStack.length})); }
function resetHistory(){ undoStack.length=0; redoStack.length=0; }
// 選択も1動作として履歴に積む: ハンドラ冒頭でselWatch→処理後（マイクロタスク）に選択が実際に変わっていた時だけpush
function selKey(d){ if(d==='node') return [...layerSel].sort().join()+'|'+[...musicSelSet].sort().join();
  if(d==='light') return [...lightSelection].map(ev=>lightEvents.indexOf(ev)).sort((a,b)=>a-b).join();
  return [...selection].map(o=>o.kind+arrOf(o.kind).indexOf(o)).sort().join(); }
function selWatch(d){ const pre=dumpDomain(d), k=selKey(d);
  queueMicrotask(()=>{ if(selKey(d)===k) return;
    const e=undoStack[undoStack.length-1];   // その操作が同じ控えをもう積んでいる（選択があるまま置いた・上書きした）＝2つ目は積まない（Ctrl+Z が1回空振りするだけ・2026-12-17）
    if(e&&e.d===d&&e.s===pre&&e.diff===currentDiffName){ redoStack.length=0; return; }
    pushHist(d,pre); }); }

// ---- sidebar ----
const pal=document.getElementById('pal');
[4,0,5,2,8,3,6,1,7].forEach(d=>{ const el=document.createElement('div'); el.textContent=DIRICON[d]; el.dataset.d=d;
  if(d===brush.d)el.classList.add('on');
  el.onclick=()=>{ brush.d=d; refreshPal();
    if(placeMode) refreshGhost();
    const sel=[...selection].filter(o=>o.kind==='note');
    if(sel.length){ snapshot(); sel.forEach(n=>{n.d=d; refreshMesh(n); redirLinkedSliders(n);}); } }; pal.appendChild(el); });
function refreshPal(){ [...pal.children].forEach(c=>c.classList.toggle('on',+c.dataset.d===brush.d));
  updateDirBtn(); updateColorBtn(); }
const cRed=document.getElementById('cRed'),cBlue=document.getElementById('cBlue');
// ノーツとアークのつながり: 保存データには無く「拍・列・段が一致」で判定する（色・向き・移動の連動で共通）。end='h'=頭 / 't'=尾
function arcEndIs(a,end,n){ return end==='h'
  ? Math.abs((a.b||0)-n.beat)<1e-4&&a.x===n.x&&a.y===n.y
  : Math.abs((a.tb||0)-n.beat)<1e-4&&a.tx===n.x&&a.ty===n.y; }
function refreshShown(o){ if(meshes.some(m=>m.obj===o)) refreshMesh(o); }   // 表示中の物だけ作り直す（非表示レーンの物にメッシュを足さない）
function recolorLinkedSliders(n){   // ノーツの色変更を、端点(頭/尾)が一致するアークへ連動させる
  if(!n||n.kind!=='note') return;
  for(const a of arcs){
    if((arcEndIs(a,'h',n)||arcEndIs(a,'t',n))&&a.c!==n.c){ a.c=n.c; refreshShown(a); } }
}
function redirLinkedSliders(n){   // ノーツの向きの変更を、端点が一致するアークの向き（頭=d・尾=tc）へ連動させる（2026-10-06）
  if(!n||n.kind!=='note') return;
  for(const a of arcs){ let ch=false;
    if(arcEndIs(a,'h',n)&&a.d!==n.d){ a.d=n.d; ch=true; }
    if(arcEndIs(a,'t',n)&&a.tc!==n.d){ a.tc=n.d; ch=true; }
    if(ch) refreshShown(a); }
}
function setColor(c,applySel=true){ brush.c=c; cRed.classList.toggle('on',c===0); cBlue.classList.toggle('on',c===1);
  updateColorBtn();
  if(placeMode) refreshGhost();                       // 編集モード中はゴーストを即更新
  if(applySel){ const sel=[...selection].filter(o=>o.kind==='note'||o.kind==='arc'||o.kind==='chain');
    if(sel.length){ snapshot(); sel.forEach(n=>{n.c=c; refreshMesh(n); if(n.kind==='note') recolorLinkedSliders(n);}); } } }
cRed.onclick=()=>{ setColor(0); autoFlipColor(); }; cBlue.onclick=()=>{ setColor(1); autoFlipColor(); };   // 手を替えた＝その手の次の向き（置いたら向きを反転がオンの時）
const typeBtns={note:document.getElementById('tNote'),bomb:document.getElementById('tBomb'),wall:document.getElementById('tWall')};
// ---- ライトブラシUI ----
// ※ON/OFFのプルダウン（lbOnOffBtn/lbOnOffPanel・updateOnOffBtn/toggleOnOffPanel/_lastOnOff）は撤去（2026-07-18）。
//   オフ/ライトを独立ボタンに分割したため不要（ヘルバ様指定）
function setLightBehav(b){ lightBrush.behav=b;
  document.querySelectorAll('.lbBehavItem').forEach(x=>x.classList.toggle('modeon',+x.dataset.b===b)); }
document.querySelectorAll('.lbBehavItem').forEach(btn=>btn.onclick=()=>{ setDelTool(false); setLightBehav(+btn.dataset.b); });
function setLightColor(base){ lightBrush.base=base;
  [0,4,8].forEach(v=>{ const b=document.getElementById('lc'+v); if(b) b.classList.toggle('on',v===base); });
  try{ updateLightColorTB(); }catch(_){} }   // バニラ配置色の選択をツールバーへ反映
[0,4,8].forEach(v=>{ const b=document.getElementById('lc'+v); if(b) b.onclick=()=>setLightColor(v); });
// ---- クロマ色（カスタムRGB）UI ----
{ const tgl=document.getElementById('lcChroma'), sw=document.getElementById('lcChromaSw');
  if(tgl){ tgl.onclick=()=>{
    const sel=[...lightSelection].filter(ev=>laneKind(ev.et)==='color');
    if(sel.length){ applyLightChroma(null); return; }   // 選択中はクロマ解除（色を選び直す時はスウォッチをクリック）
    lightBrush.chroma=lightBrush.chroma?null:brushChromaHex();
    updateChromaUI();
    stat(lightBrush.chroma?tf('msg.chromaOn','ブラシ: クロマ色 ON（スウォッチで色選択）'):tf('msg.chromaOff','ブラシ: クロマ色 OFF'));
  }; }
  if(sw){ sw.addEventListener('click',e=>{
    if(chromaMode) pickHexAt(e.currentTarget,brushChromaHex(),hex=>{ lightBrush._lastChromaHex=hex; applyLightChroma(hex); });
    else pickHexAt(e.currentTarget,lightBaseHex(),()=>{}); }); }   // バニラは配置色の選択/色編集をパレット内で（起点は素の①②白＝ブースト非適用）
  updateChromaUI();
}
function updateLightUI(){ const el=document.getElementById('lsVal'); if(el) el.textContent=lightBrush.speed; }   // 明るさ/速度スライダーは撤去（Alt+ホイールで調整＝ヘルバ様指定）＝要素が無くても安全
{ const rg=document.getElementById('lfRange'); if(rg) rg.addEventListener('input',e=>{
  lightBrush.f=e.target.value/100; const lv=document.getElementById('lfVal'); if(lv) lv.textContent=lightBrush.f.toFixed(2); }); }

function setBrushType(t){ setDelTool(false); brush.type=t; for(const k in typeBtns) typeBtns[k].classList.toggle('on',k===t);
  ghostKey=''; refreshHoverVisuals(); if(typeof updateModeButtons==='function') updateModeButtons();
  stat(tf('msg.brush','ブラシ: {kind}',{kind:t==='note'?tf('word.note','ノーツ'):t==='bomb'?tf('word.bomb','ボム'):tf('word.wall','壁')})); }
typeBtns.note.onclick=()=>setBrushType('note'); typeBtns.bomb.onclick=()=>setBrushType('bomb'); typeBtns.wall.onclick=()=>setBrushType('wall');
const snapVals=[[1,'1/1'],[0.5,'1/2'],[1/3,'1/3'],[0.25,'1/4'],[1/6,'1/6'],[0.125,'1/8'],[1/16,'1/16']];   // 大きさの順。1/3・1/6＝3連符（2026-12-13）。どれも 1/n（snapV が n で割る）
const snapsEl=document.getElementById('snaps');
snapVals.forEach(([v,l])=>{ const b=document.createElement('div'); b.className='dirRow';
  b.innerHTML=`<span style="min-width:34px;text-align:center">${l}</span>`; b.dataset.v=v;
  if(v===snap)b.classList.add('on');
  b.onclick=()=>{ setSnap(v); document.querySelectorAll('.tbpanel').forEach(x=>x.style.display='none');
    document.querySelectorAll('#maintb .tbi.on').forEach(x=>x.classList.remove('on')); };
  snapsEl.appendChild(b); });
const snapN=()=>Math.round(1/snap);   // 今の分割が 1 拍を何等分か
function setSnap(v){ snap=v; [...snapsEl.children].forEach(c=>c.classList.toggle('on',+c.dataset.v===v));
  const l='1/'+snapN(), lb=document.getElementById('tbSnapLabel'); if(lb) lb.textContent=l;   // ChroMapper モードは一覧に無い分割（1/12・1/32 など）にもなる
  if(opMode==='cm'){ cmSnap[cmSnap.i?'b':'a']=snapN(); opSet('snap',JSON.stringify(cmSnap)); }   // ChroMapper モードは A/B の両方を覚える（次に開いた時も）
  stat(tf('msg.snap','スナップ {val}',{val:l})); }
let cmSnap=parseSnap(null);   // ChroMapper モードの分割 A/B（{a,b,i}＝1拍を何等分か・i=今使っている方）。NLM オリジナルモードの分割は保存しない（起動の時は 1/2）

// ---- audio ----
const actx=new (window.AudioContext||window.webkitAudioContext)();
const masterGain=actx.createGain(); masterGain.gain.value=1; masterGain.connect(actx.destination);
const gain=actx.createGain(); gain.gain.value=0.12; gain.connect(masterGain);
var songGain=actx.createGain(); songGain.connect(gain);   // 曲の音量補正（songNode.gainDb・applySongGain）。Musicの音（本編・試聴）だけが通る。var＝起動初期の refreshMusicHdr から触られても TDZ で落ちない
const analyser=actx.createAnalyser(); analyser.fftSize=1024; masterGain.connect(analyser);
const vmData=new Float32Array(analyser.fftSize);
let audioBuf=null,srcNs=[],playing=false,startedAt=0,offset=0,playStartB=0;
function aTime(){ if(rpLink) return beatToTimeTM(cur);   // REPLAY とつないでいる間は時刻の元はリプレイ（rpFollow が cur を合わせる）
  return playing? offset+(actx.currentTime-startedAt): offset; }
// 再生を始めた時の3Dのビューの決め方（自分の音で鳴らす時と、つないだリプレイが再生を始めた時の共通）
function playViewStart(){
  if(camMode==='edit'&&vwB==null) vwB=viewBeat();   // 編集モードは再生開始時にビューアンカーを固定＝以後ヘッドだけが動きカメラ/ビューは非連動（2026-07-14改）
  // 再生中はvwBがヘッドに等速追走（両モード共通）: 画面上のヘッド位置は保ったまま世界がスクロールし、常に±24拍を描画キープ
  if(vwB!=null){ let d0=cur-vwB;
    if(d0>16){ vwB=cur-16; d0=16; }                            // ヘッドが窓端の外なら必要最小限だけ窓を寄せる（リピート直後等）
    else if(d0<-16){ vwB=Math.max(0,cur+16); d0=cur-vwB; }
    vwPlayD=d0; } else vwPlayD=null;
  prevPlayBeat=cur; playStartB=cur; }
function play(){
  if(rpLink){ stopPrevPlay(); if(curAnim){ cur=curAnim.to; curAnim=null; }   // つないだリプレイを再生する（NLM の曲の音は鳴らさない）
    rpFlushSeek(); rpLink.play(); playViewStart(); playing=true; document.getElementById('play').textContent='⏸'; return; }
  if(!audioBuf)return;
  stopPrevPlay();   // 試聴中なら止める（本編再生と排他）
  if(curAnim){ cur=curAnim.to; curAnim=null; }   // イージング中に再生したら着地点から
  playViewStart();
  if(!sigConnected('audio')){ showErr('音源の配線が切断されています（ノードエディタで接続してください）'); return; }
  stopS(); startedAt=actx.currentTime;
  offset=beatToTimeTM(cur); prevPlayBeat=cur; playStartB=cur;   // 遅延補正のクランプ基準（開始拍より後ろへは描画しない）
  const t0=actx.currentTime, off0=getSongOff();
  for(const sg of msegs()){                                // セグメントごとにスケジュール（Cカット済み音源・無音トリム対応）
    const bs=beatToTimeTM(sg.beat), rel=offset-bs;
    if(rel>=sg.dur-0.001) continue;
    let when=rel>=0?t0:t0-rel;
    let bo=off0+sg.off+(rel>=0?rel:0);                     // バッファ内の開始位置
    let du=rel>=0?sg.dur-rel:sg.dur;
    if(bo<0){ when+=-bo; du+=bo; bo=0; }                   // off負=先頭無音（その分あとから鳴らす）
    if(du<=0.001||bo>=audioBuf.duration-0.001) continue;   // 全部無音区間なら鳴らさない
    const s=actx.createBufferSource(); s.buffer=audioBuf; s.connect(songGain);
    s.start(when,bo,du);                                   // 末尾はバッファ終端で自然に無音
    srcNs.push(s);
  }
  playing=true; document.getElementById('play').textContent='⏸'; }
function stopS(){ for(const s of srcNs){ try{s.stop()}catch(e){} try{s.disconnect()}catch(e){} } srcNs=[]; }
// ---- 試聴ノードの再生（Beat Saber選曲画面の近似: 区間の頭と終わりをフェードしてループ・2026-09-28）----
// 音はMusicと同じ songGain（曲の音量補正→Music音量・マスター音量に従う）へ流す。本編の再生(play)とは排他。
// ※_pvPlay は var＝起動初期の refreshInfoCards から参照されても TDZ で落ちないように
var _pvPlay=null;
const PV_FADE=1.0;   // フェード秒（区間が短い時は長さの1/3まで縮める）
function stopPrevPlay(){ if(!_pvPlay) return; const p=_pvPlay; _pvPlay=null; clearTimeout(p.timer);
  for(const s of p.srcs){ try{s.stop()}catch(_){} try{s.disconnect()}catch(_){} }
  try{ p.g.disconnect(); }catch(_){} try{ refreshInfoCards(); }catch(_){} }
function startPrevPlay(id){
  stopPrevPlay();
  const n=infoGraph.nodes[id]; if(!n) return;
  if(!audioBuf){ showErr(t('msg.pvNoAudio','音源が読み込まれていないため試聴できません')); return; }
  if(playing) pause();
  const st=Math.max(0,+n.data.start||0), du=Math.min(+n.data.dur||0,audioBuf.duration-st);
  if(!(du>0.2)){ showErr(tf('msg.pvOutOfRange','試聴の開始 {sec}秒 が音源の長さ（{len}秒）を超えています',{sec:st,len:audioBuf.duration.toFixed(2)})); return; }
  if(actx.state==='suspended') actx.resume();
  const g=actx.createGain(); g.connect(songGain);
  const p=_pvPlay={id,g,srcs:[],timer:0}, fade=Math.min(PV_FADE,du/3);
  const once=when=>{ if(_pvPlay!==p) return;
    const s=actx.createBufferSource(); s.buffer=audioBuf;
    const sg=actx.createGain(); s.connect(sg); sg.connect(g);
    sg.gain.setValueAtTime(0,when); sg.gain.linearRampToValueAtTime(1,when+fade);
    sg.gain.setValueAtTime(1,when+du-fade); sg.gain.linearRampToValueAtTime(0,when+du);
    s.start(when,st,du); p.srcs.push(s); if(p.srcs.length>3) p.srcs.shift();
    p.timer=setTimeout(()=>once(when+du),Math.max(0,(when+du-actx.currentTime-0.5)*1000)); };   // 次のループは終わる0.5秒前に予約＝継ぎ目なし
  once(actx.currentTime+0.05);
  try{ refreshInfoCards(); }catch(_){}
}
function togglePrevPlay(id){ if(_pvPlay&&_pvPlay.id===id) stopPrevPlay(); else startPrevPlay(id); }
/** 拍位置→元の音源の秒（Musicの配置・カット・無音追加を考慮）。その拍に音が無ければ null。raw=丸めない（曲の解析の at 用） */
function audioPosAtBeat(beat,raw){ if(!audioBuf) return null;
  const tt=beatToTimeTM(beat), off0=getSongOff();
  for(const sg of msegs()){ const rel=tt-beatToTimeTM(sg.beat);
    if(rel>=0&&rel<sg.dur){ const p=off0+sg.off+rel; return (p>=0&&p<audioBuf.duration)?(raw?p:Math.round(p*100)/100):null; } }
  return null; }
function pause(){ if(rpLink){ rpLink.pause(); offset=beatToTimeTM(cur); playing=false; vwPlayD=null; document.getElementById('play').textContent='▶'; return; }   // つないだリプレイを止める
  offset=aTime(); stopS(); playing=false; vwPlayD=null; document.getElementById('play').textContent='▶'; }
// ---- REPLAY の窓とつないだ同期（2026-11-22・画面と伝言は js/replay/replay-pane.js・ANP の player.setLink／follow と同じ決まり） ----
// 時計はリプレイ側の1つ: つないでいる間は毎フレームの頭（_tick）で rpFollow がリプレイの時刻（L.state()）へ cur を合わせ、NLM の側で位置を
// 動かした（ルーラー・←→・Home・ホイール・マーカー・譜面チェックの拍…＝どの経路でも cur が変わる）のを rpCurSet との違いで見つけてリプレイへ送る。
// ▶・Space は play()／pause() がリプレイの再生・停止を送る。NLM の曲の音・3D の切る音（blip）・メトロノーム・曲末の繰り返しは鳴らさない／しない。
// 時刻: リプレイの秒＝書き出した song.egg の秒＝beatToTimeTM(拍)（無音追加・Music の配置は egg に焼き込む＝足し引き無し）
var rpLink=null;    // つないだリプレイ {play(),pause(),seek(秒),state()→{t,playing,hold}}。var＝作る前に aTime 等から参照されても TDZ で落ちない
var rpCurSet=null;  // 最後に合わせた cur（null＝つないだ直後。これと違えば NLM の側で動かした）
function rpSetLink(L){
  if(L){ if(rpLink===L) return; if(playing&&!rpLink) pause(); stopPrevPlay(); rpLink=L; rpCurSet=null; }   // つなぐ＝NLM の音を止める
  else { if(!rpLink) return; rpLink=null; rpCurSet=null; playing=false; vwPlayD=null; offset=beatToTimeTM(cur);   // 外す＝今の位置から NLM の音で続けられる（再生はしない）
    document.getElementById('play').textContent='▶'; }
}
/** リプレイの窓の中で押したキー（bridge.js が Tab と Ctrl の組み合わせだけ渡す）。窓の中を押した後は入力が窓へ行き、NLM のキーが効かなくなるため。
 * Tab＝左上の窓の切り替え（窓の上にマウスがある＝pv の窓）。切り替えたら入力を NLM へ戻す（隠れた窓に残さない）。
 * Ctrl の組み合わせ＝NLM の本物の keydown と同じ道（保存・取り消し…・割り当ての変更にも付いてくる） */
function rpKeyFromViewer(k){
  const fr=document.activeElement; const back=()=>{ if(fr&&fr.tagName==='IFRAME'){ try{ fr.blur(); }catch(_){} } };
  if(k.key==='Tab'&&!k.ctrl&&!k.alt){ if(k.repeat) return; hoverPane='pv'; closeFloatUI(); setPvMode(pvNext(pvMode)); back(); return; }
  if(!k.ctrl) return;
  dispatchEvent(new KeyboardEvent('keydown',{key:k.key,code:k.code,ctrlKey:true,shiftKey:k.shift,altKey:k.alt,repeat:k.repeat,bubbles:true,cancelable:true}));
}
function rpFlushSeek(){ if(rpLink&&rpCurSet!=null&&Math.abs(cur-rpCurSet)>1e-9){ rpLink.seek(beatToTimeTM(cur)); rpCurSet=cur; } }
function rpFollow(){
  rpFlushSeek();   // NLM の側で位置を動かした → リプレイへ（0.12 秒に1回まで・最後の位置は必ず＝replay-pane.js）
  const s=rpLink.state();
  if(s.playing!==playing){ if(s.playing) playViewStart(); else vwPlayD=null;   // リプレイの側で再生・停止した
    playing=s.playing; document.getElementById('play').textContent=playing?'⏸':'▶'; }
  if(!s.hold&&s.t!=null&&isFinite(s.t)){ const b=Math.max(0,timeToBeatTM(Math.max(0,s.t)));   // 送った位置へ着くまで（hold）は NLM の位置のまま
    if(Math.abs(b-cur)>1e-6){ cur=b; offset=beatToTimeTM(cur); curAnim=null;
      if(!playing){ const w=tlWindow(cur); if(cur<w.b0||cur>w.b0+w.span) tlFollow(cur); } } }   // 止めたままリプレイで動かした＝NLE の窓の外ならそこを見せる
  rpCurSet=cur;
}
document.getElementById('vol').addEventListener('input',e=>setVolume('m',+e.target.value));   // 右のフェーダー=マスター
{ const vol=document.getElementById('vol'), tip=document.getElementById('volTip'); let _tipT=null;   // 調整中はつまみの左に今何%か表示
  const showTip=()=>{ if(!tip) return;
    const fr=vol.getBoundingClientRect(); if(fr.height<10) return;   // フェーダー非表示中（INFO画面等）は出さない
    const v=+vol.value, pad=9;   // つまみの移動域（端の余白ぶんを差し引き）。value=100が上端
    tip.textContent=v+'%'; tip.style.display='block';
    tip.style.top=(fr.top+pad+(1-v/100)*(fr.height-pad*2))+'px';   // ビューポート座標（fixed）
    tip.style.left=(fr.left-tip.offsetWidth-6)+'px';
    clearTimeout(_tipT); _tipT=setTimeout(()=>{ tip.style.display='none'; },700); };
  vol.addEventListener('input',showTip);
  vol.addEventListener('pointerdown',showTip);
}
const avOffset=0;   // AVオフセットUIは廃止。音声出力レイテンシ補正のみ内部で使用
// ショートカット表示のON/OFF（5分割: 標準操作/NOTES/LIGHTING/NLE/INFO・localStorage保存）
const keyShow={common:localStorage.getItem('bsnm_kc')!=='0', node:localStorage.getItem('bsnm_kn')!=='0',
  notes:localStorage.getItem('bsnm_knt')!=='0', light:localStorage.getItem('bsnm_kl')!=='0',
  info:localStorage.getItem('bsnm_ki')!=='0'};
function applyShowKeys(){
  const ck=document.getElementById('commonKeys'); if(ck) ck.style.display=keyShow.common?'':'none';
  const nk=document.getElementById('nodeKeys'); if(nk) nk.style.display=((nodeColMode==='info')?keyShow.info:keyShow.node)?'':'none';   // 右列はNLE/INFOで別トグル
  const mk=document.getElementById('modeKeys'); if(mk) mk.style.display=(lightMode?keyShow.light:keyShow.notes)?'':'none';   // 左上はモードに応じて別トグル
}
{ const wire=(id,key,ls)=>{ const el=document.getElementById(id); if(!el) return;
    el.checked=keyShow[key];
    el.addEventListener('change',()=>{ keyShow[key]=el.checked; localStorage.setItem(ls,el.checked?'1':'0'); applyShowKeys(); }); };
  wire('keysCommon','common','bsnm_kc'); wire('keysNode','node','bsnm_kn');
  wire('keysNotes','notes','bsnm_knt'); wire('keysLight','light','bsnm_kl');
  wire('keysInfo','info','bsnm_ki'); }
applyShowKeys();
{ const cm=document.getElementById('chromaMode');   // Chromaモード On/OFF（ON=各ライト自由色 / OFF=バニラ配色。ヘルバ様指定 2026-07-13）
  if(cm){ cm.checked=chromaMode;
    cm.addEventListener('change',()=>{ chromaMode=cm.checked; localStorage.setItem('bsnm_chroma',cm.checked?'1':'0');
      try{ applyLaneVis();   // BOOSTレーンの表示/非表示を即反映（ON=隠す）。隠す時はBOOSTの選択も解除＝見えない物が選択されたまま残らない
        if(chromaMode){ for(const ev of [...lightSelection]) if(lightHiddenEv(ev)) lightSelection.delete(ev); } }catch(_){}
      // 400msデバウンスを待たず settings.json へ即確定＝トグル直後にリロードしても保存が消えない（ヘルバ様報告の修正 2026-07-13）
      try{ const data={}; for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i); if(k&&k.indexOf('bsnm_')===0) data[k]=localStorage.getItem(k); }
        fetch('__settings/save',{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify({data})}); }catch(_){}
      try{ updateChromaUI(); renderModeKeys(); }catch(_){} stat(cm.checked?'Chromaモード ON（各ライト自由色・要Mod）':'バニラ配色モード（Mod無しでも全員に見える）'); }); } }
// ---- ショートカット表示のフローティング化: 上部ドラッグで移動（親ペインの外へは出ない）・—たたむ・✕閉じる=設定のチェックOFF（再表示は設定から） ----
// 上部の帯には題名（renderModeKeys が書く）。たたむと題名とボタンだけの幅に縮む（左基準の位置なら縮む向きは右端が左へ寄る）
{ const posSaved=JSON.parse(localStorage.getItem('bsnm_keypos')||'{}');
  const foldSaved=JSON.parse(localStorage.getItem('bsnm_keyfold')||'{}');
  const clampXY=(el,x,y)=>{ const p=el.offsetParent||document.body;
    return [Math.max(0,Math.min(x,p.clientWidth-el.offsetWidth)), Math.max(0,Math.min(y,p.clientHeight-el.offsetHeight))]; };
  const mkFloat=(id,closeInfo)=>{ const el=document.getElementById(id); if(!el) return;
    const bd=document.createElement('div'); bd.className='mkbody';
    while(el.firstChild) bd.appendChild(el.firstChild);   // 既存の中身はボディへ（レンダラはボディだけ書き換える）
    const hd=document.createElement('div'); hd.className='mkhead';
    hd.innerHTML=`<span class="mktitle"></span><button class="mkbtn mkFold" data-i18n-t="mk.fold" title="${escHtml(t('mk.fold','たたむ / ひらく'))}">—</button>`
      +`<button class="mkbtn mkClose" data-i18n-t="mk.close" title="${escHtml(t('mk.close','閉じる（設定のショートカット表示で再表示）'))}">✕</button>`;
    el.append(hd,bd);
    if(foldSaved[id]) el.classList.add('keysFolded');
    if(posSaved[id]&&isFinite(posSaved[id].x)){ const [x,y]=clampXY(el,posSaved[id].x,posSaved[id].y);
      el.style.left=x+'px'; el.style.top=y+'px'; el.style.right='auto'; }
    hd.querySelector('.mkFold').addEventListener('click',ev=>{ ev.stopPropagation();
      const on=el.classList.toggle('keysFolded');
      foldSaved[id]=on?1:0; localStorage.setItem('bsnm_keyfold',JSON.stringify(foldSaved));
      if(el.style.right==='auto'){   // 動かした早見表を端の近くでひらくと、広がった分がペインの外へはみ出す＝中へ押し戻す
        const x0=parseFloat(el.style.left)||0, y0=parseFloat(el.style.top)||0;
        el.style.left='0px';   // 幅は左端で測る（右端の近くのままだと、残りの幅に合わせて折り返し縦に伸びる）
        const [x,y]=clampXY(el,x0,y0);
        el.style.left=x+'px'; el.style.top=y+'px';
        posSaved[id]={x,y}; localStorage.setItem('bsnm_keypos',JSON.stringify(posSaved)); } });
    hd.querySelector('.mkClose').addEventListener('click',ev=>{ ev.stopPropagation();
      const [key,ls,chk]=closeInfo();
      keyShow[key]=false; localStorage.setItem(ls,'0');
      const cb=document.getElementById(chk); if(cb) cb.checked=false;   // 設定画面のチェックも外す（再チェックで復活）
      applyShowKeys(); stat('ショートカット表示を閉じました（⚙設定の「ショートカット表示」で再表示できます）'); });
    let dg=null;
    hd.addEventListener('pointerdown',e=>{ if(e.button!==0||e.target.closest('.mkbtn')) return;
      e.preventDefault();
      const p=el.offsetParent||document.body, pr=p.getBoundingClientRect(), r=el.getBoundingClientRect();
      el.style.left=(r.left-pr.left)+'px'; el.style.top=(r.top-pr.top)+'px'; el.style.right='auto';   // right基準→left基準へ切替
      dg={sx:e.clientX,sy:e.clientY,ox:parseFloat(el.style.left),oy:parseFloat(el.style.top)};
      try{hd.setPointerCapture(e.pointerId);}catch(_){} });
    hd.addEventListener('pointermove',e=>{ if(!dg) return;
      const [x,y]=clampXY(el,dg.ox+e.clientX-dg.sx,dg.oy+e.clientY-dg.sy);
      el.style.left=x+'px'; el.style.top=y+'px'; });
    hd.addEventListener('pointerup',()=>{ if(!dg) return; dg=null;
      posSaved[id]={x:parseFloat(el.style.left)||0,y:parseFloat(el.style.top)||0};
      localStorage.setItem('bsnm_keypos',JSON.stringify(posSaved)); });
  };
  mkFloat('commonKeys',()=>['common','bsnm_kc','keysCommon']);
  mkFloat('nodeKeys',()=>nodeColMode==='info'?['info','bsnm_ki','keysInfo']:['node','bsnm_kn','keysNode']);   // 右列は今見えているNLE/INFOのチェックを外す
  mkFloat('modeKeys',()=>lightMode?['light','bsnm_kl','keysLight']:['notes','bsnm_knt','keysNotes']);   // 左上は今見えているモードのチェックを外す
}
document.getElementById('play').addEventListener('click',()=>playToggle());
/** 利用者の再生／停止（Space・▶）。ChroMapper モードは、止めた位置を今の分割へそろえる・曲の終わりからは始めない（NLM オリジナルモードは頭から繰り返す） */
function playToggle(){
  if(playing){ pause(); if(opMode==='cm'&&!rpLink){ cur=Math.max(0,snapV(cur)); offset=beatToTimeTM(cur); tlFollow(cur); } return; }
  if(opMode==='cm'&&!rpLink&&audioBuf&&pastSongEnd(curAnim?curAnim.to:cur)){ stat(tf('msg.cmAtEnd','曲の終わりです（{key} で先頭へ）',{key:hkStr('jumpStart')})); return; }
  play(); }

// 通過音（単音）
const hitGain=actx.createGain(); hitGain.gain.value=0.5; hitGain.connect(masterGain);
function blip(){ const t=actx.currentTime;
  const o=actx.createOscillator(); o.type='square'; o.frequency.value=880;
  const g=actx.createGain(); g.gain.setValueAtTime(0.22,t); g.gain.exponentialRampToValueAtTime(0.001,t+0.05);
  o.connect(g); g.connect(hitGain); o.start(t); o.stop(t+0.06); }
// メトロノーム（METRONOMEノードがONの間、拍頭でクリック音+CENTER点滅）
const metroGain=actx.createGain(); metroGain.gain.value=0.6; metroGain.connect(masterGain);
let metroFlashMs=0;
function metroNode(){ return extraNodes.find(n=>n.kind==='metro'); }
function metroTick(){ const t=actx.currentTime;
  const o=actx.createOscillator(); o.type='square'; o.frequency.value=1760;   // 通過音(880Hz)より1オクターブ上の短いクリック
  const g=actx.createGain(); g.gain.setValueAtTime(0.3,t); g.gain.exponentialRampToValueAtTime(0.001,t+0.03);
  o.connect(g); g.connect(metroGain); o.start(t); o.stop(t+0.04); }
let prevPlayBeat=0;

// ---- load / save ----
let rawDiff=null, diffV3=false, currentDiffName='';
// 同一ハンドルへのqueryPermission/requestPermission再問い合わせを避ける（WebView2埋め込み環境で
// 2回目以降の呼び出しがレンダラをクラッシュさせる不具合の回避策。一度許可が取れたハンドルは
// セッション中に許可が失効しないので、以後は問い合わせ自体をスキップする）
const _fsPermOk=new WeakSet();
async function ensureRW(handle){
  if(_fsPermOk.has(handle)) return;
  if(await handle.queryPermission({mode:'readwrite'})!=='granted')
    await handle.requestPermission({mode:'readwrite'});
  _fsPermOk.add(handle);
}
// ---- プロジェクト(.nlmf): 編集状態を .nlmf に丸ごと保存 ----
let projDiffs={};
let projFileHandle=null;   // 保存先（開いた .nlmf・「名前を付けて保存」で選んだファイル。未指定なら保存の時に選ぶ）
let infoJson=null, infoBase=null, infoDirty=false;
function stashCurrentDiff(){ if(!currentDiffName||!rawDiff) return;
  flushFlatEdits();   // 退避前に3D編集をcontentへ確定（難易度切替でクリップに反映されるように）
  alignNoteGroupTracks([...notes,...bombs,...walls,...arcs,...chains]);
  syncFlatToSections();   // _tr不一致でも常にフラット→contentを確定（チェイン/アークの保存漏れ防止）
  projDiffs[currentDiffName.toLowerCase()]={name:currentDiffName,v3:diffV3,base:rawDiff,
    notes,bombs,walls,arcs,chains,lightEvents,
    sections:structuredClone(sections)}; }   // クリップ構成（レイヤー配置）も難易度ごとに退避
// 空の難易度ベース（v3）。ゼロから作る難易度の切替・書き出しの土台
const EMPTY_V3=()=>({version:'3.2.0',bpmEvents:[],rotationEvents:[],colorNotes:[],bombNotes:[],obstacles:[],
  sliders:[],burstSliders:[],waypoints:[],basicBeatmapEvents:[],colorBoostBeatmapEvents:[],
  lightColorEventBoxGroups:[],lightRotationEventBoxGroups:[],lightTranslationEventBoxGroups:[],
  basicEventTypesWithKeywords:{d:[]},useNormalEventsAsCompatibleEvents:true});
// v3.2.0 の難易度のファイルで必須の lightTranslationEventBoxGroups を、lightRotationEventBoxGroups の直後に入れた物を返す（あれば中身はそのまま・
// 配列でなければ空の配列。lightRotationEventBoxGroups が無ければ末尾）。以前の EMPTY_V3 に無く、BeatSaver が「Must be present」で受け付けなかった（2026-11-15）。
// 書き出しは .nlmf に保存した土台（base）を使うので、雛形を直す前に作った難易度の分は書き出しの時にここで足す
function withLightTranslation(d){
  const tr=Array.isArray(d.lightTranslationEventBoxGroups)?d.lightTranslationEventBoxGroups:[];
  const o={};
  for(const k in d){ if(k==='lightTranslationEventBoxGroups') continue;
    o[k]=d[k]; if(k==='lightRotationEventBoxGroups') o.lightTranslationEventBoxGroups=tr; }
  if(!('lightTranslationEventBoxGroups' in o)) o.lightTranslationEventBoxGroups=tr;
  return o; }
// notes/lights配線を現在のsectionsへ張り直す（audio/info/coverは維持）。難易度切替でIDが変わっても配置ガードが誤爆しない
function relinkDiffEdges(){
  graphEdges=graphEdges.filter(e=>e.sig!=='notes'&&e.sig!=='lights');
  const ordered=[...sections].sort((a,b)=>(a.beat||0)-(b.beat||0));
  for(const sig of ['notes','lights']){ let prev='in';
    for(const s2 of ordered){ graphEdges.push({fromId:prev,toId:s2.id,sig}); prev=s2.id; }
    graphEdges.push({fromId:prev,toId:'out',sig}); }
  edgesInited=true;
}
function resetDiffSections(){   // 新しい難易度は空のタイムラインから（シートは右クリックで作成）
  sections=[]; relinkDiffEdges();
}
// 難易度プルダウン: 標準5難易度を常時提供（空Sheetから難易度別に作るのが大前提）
function ensureDiffSelect(){
  const sel=document.getElementById('diff');
  if(sel.options.length) return;
  OUT_DIFFS.forEach(d=>{ const o=document.createElement('option');
    o.value=d+'Standard.dat'; o.textContent=d; sel.appendChild(o); });
  sel.onchange=()=>loadDiff(sel.value);
}
function initScratchDiff(){
  ensureDiffSelect();
  const sel=document.getElementById('diff');
  sel.value='HardStandard.dat';   // 既定=Hard
  currentDiffName='HardStandard.dat'; rawDiff=EMPTY_V3(); diffV3=true;
  stashCurrentDiff(); updateDiffLabel();
}
// ============ MEDIAライブラリ（CustomLevels一覧 → ドラッグでライン追加） ============
let libDirs=[], _dragMedia=null, _mediaGhostNd=null, _mediaGhostOv=null;   // ゴースト=ドラッグ中のドロップ位置プレビュー
let _dragPick=null;   // ドラッグ中に入れる難易度 {char,diff}（詳細表示の行＝その行の難易度・絞り込み中のグリッドのカード＝合う難易度）。null＝今開いている難易度と同名の Standard
let _restoringLibs=false;   // 起動時のライブラリ復元中は saveLibDirs の途中保存を抑止（未処理フォルダの取りこぼし＝SCANDAL消失バグ対策）
const lineSrc=new Map();   // uid → {dir,info,sheetId,cur} ドロップしたラインの元フォルダ（難易度切替用・セッション限り）
function fillDiffSelectFromInfo(info,selName){
  const sel=document.getElementById('diff'); sel.innerHTML='';
  const sets=info._difficultyBeatmapSets||[];
  const std=sets.find(s2=>s2._beatmapCharacteristicName==='Standard')||sets[0];
  ((std&&std._difficultyBeatmaps)||[]).forEach(d=>{ const o=document.createElement('option');
    o.value=d._beatmapFilename; o.textContent=d._difficulty; sel.appendChild(o); });
  if(selName) sel.value=selName;
  sel.onchange=()=>loadLineDiff(sel.value);
}
async function loadLineDiff(fname){
  // プルダウンは常にプロジェクト難易度の切替（クリップの元譜面差し替えではない）
  const src=lineSrc.get(activeUids.in);   // 旧MEDIAライン経路（現在は未使用）
  if(!src){ loadDiff(fname); return; }
  try{
    const df=await (await src.dir.getFileHandle(fname)).getFile();
    const frag=parseDiffFragment(JSON.parse(await df.text()));
    const sec=sections.find(x=>x.id===src.sheetId);
    if(!sec){ showErr('このクリップの元データが見つかりません'); return; }
    snapshot('node');
    const cp=a=>(a||[]).map(o=>({...o}));
    sec.content={notes:cp(frag.notes),bombs:cp(frag.bombs),walls:cp(frag.walls),arcs:cp(frag.arcs),chains:cp(frag.chains),lights:cp(frag.lights)};
    sec.len=Math.max(4,Math.ceil((frag._max+1)/4)*4);
    src.cur=fname;
    { const o=document.getElementById('diff').selectedOptions[0];
      sec._diffName=o?o.textContent:''; }
    compileLayersToFlat(); metaDirty=true;   // 位置=真実（レイヤー流儀）で再合成
    stat(tf('msg.diffSwitched','難易度を切り替えました: {name}',{name:sec._diffName||fname}));
  }catch(err){ showErr(tf('msg.diffLoadFail','難易度の読込に失敗: {err}',{err})); }
}
// MEDIA の大きさのスライダー（#libSize）は lib-table.js（グリッド＝サムネイルの大きさ・詳細＝文字の大きさの兼用）
document.getElementById('libAddBtn').addEventListener('click', async ()=>{
  const napi=window.pywebview&&window.pywebview.api;
  if(napi&&typeof napi.lib_pick_folder==='function'){   // exe版: ネイティブのフォルダ選択＝記録して次回も自動で読む（app.py の Api.lib_pick_folder）
    let r=null;
    try{ r=await napi.lib_pick_folder(); }catch(e){ showErr(tf('msg.libAddFail','フォルダを追加できませんでした: {err}',{err:e})); return; }
    if(!r) return;   // 選ばなかった
    if(r.error){ showErr(tf('msg.libAddFail','フォルダを追加できませんでした: {err}',{err:libErrText(r.error)})); return; }
    await libAddNative({id:r.id,name:r.name,state:'ok'},true);
    return;
  }
  let dh;   // ブラウザ版: その時限りのフォルダ（File System Access API。記録はしない）
  try{ dh=await showDirectoryPicker(); }catch(e){ return; }
  stat('ライブラリをスキャンしています…');
  await scanLibrary(dh);
});
// ---- 記録したライブラリ（2026-10-12・serve.py の /__lib/*・media_library.py）----
// 起動時に /__lib/list の記録を左のカタログに出し、/__lib/scan を done まで呼んで曲を順に並べる（lib-native.js の runScan）。
// 曲の項目は疑似ハンドル（item.dir.getFileHandle → /__lib/file）で包む＝ドラッグ・曲データを読み込む・INFO へのドロップは今のコードのまま動く。
// item.info は走査の結果から作った v2 の形（quickInfo）。試聴区間など Info.dat の全部が要る所は ensureItemInfo で本物を読む。
let libPlayState=null;   // プレイ記録の状態（/__lib/list の playdata）
const libNativeById=id=>libDirs.find(l=>l.native&&l.id===id);
const LIB_ERR={'unknown-lib':'記録にないライブラリです','missing':'フォルダが見つかりません','not-found':'見つかりません','not-allowed':'許可されていない場所です',
  'bad-path':'場所の指定が正しくありません','too-large':'ファイルが大きすぎます','network':'通信に失敗しました','scan-failed':'走査に失敗しました'};
function libErrText(code){ code=String(code||''); return LIB_ERR[code]?t('lib.err.'+code,LIB_ERR[code]):code; }
/** 記録したライブラリを読み直して画面に出す（起動時。記録から外れた物は画面からも外す）。走査は待たない。
 * 呼び出しは順番に（前の呼び出しの古い一覧の応答が後から届いて、新しく出したライブラリを外してしまわないように） */
let _libListQ=Promise.resolve();
function loadNativeLibs(){ return (_libListQ=_libListQ.then(_loadNativeLibs,_loadNativeLibs)); }
async function _loadNativeLibs(){
  let r; try{ r=await libPost('list',{}); }catch(e){ return; }
  if(!r||!r.ok) return;
  libPlayState=r.playdata||null;
  libOnline.setDetails(r.details);   // 全曲データの状態（取得は走査が終わった後の libAfterScans）
  const ids=new Set((r.libs||[]).map(l=>l.id));
  for(const lib of libDirs.filter(l=>l.native&&!ids.has(l.id))) libDropLib(lib);
  for(const l of r.libs||[]){ const had=libNativeById(l.id); if(had){ had.path=String(l.path||''); continue; } libAddNative(l,false); }
  renderLibList(); libView.refreshSoon(0);
  libAfterScans();   // 走査するライブラリが無い時（全部見つからない等）はここで全曲データの取得を頼む
}
/** 記録したライブラリの走査が全部終わったら、全曲データの取得を1回頼む（設定が ON の時だけ。1日1回の決まりは Python）。
 * 走査と同時に取得すると、初回の走査（全譜面の JSON の解析で約1分 CPU を使い切る）に押されて取得が時間切れになる（exe 版で確認・2026-10-12） */
function libAfterScans(){ if(!libDirs.some(l=>l.native&&l.scanning)) libOnline.ensureDetails(); }
async function libAddNative(l,user){
  const had=libNativeById(l.id);
  if(had){   // 同じフォルダをもう一度選んだ＝前の記録のまま。そのフォルダを表示する
    if(user){ _libActiveCat=had; updateLibCatSel(); applyLibFilter(); stat(tf('msg.libAlready','すでにライブラリにあります: {name}',{name:libDisp(had)})); }
    return;
  }
  // path＝ライブラリの実際の場所（/__lib/list。音源の nativePath を作るのに使う。ダイアログから足した直後は無い＝必要な時に聞く）
  const lib={native:true,id:String(l.id),name:String(l.name||''),path:String(l.path||''),state:l.state==='ok'?'ok':'missing',els:[],urls:[],items:[],scanning:false,progress:null};
  libDirs.push(lib);
  renderLibList();
  if(lib.state==='ok'){ if(user) stat('ライブラリをスキャンしています…'); await libScanNative(lib,null); }
}
/** 記録したライブラリの曲・音楽ファイルの音源の実際のパス（songNode.nativePath 用。開き直した時に exe 版がダイアログ無しで読む）。
 * ドライブ名から始まるライブラリの時だけ（nativeFilePath）。分からなければ '' */
async function libSongNativePath(item){
  const lib=item&&item.lib;
  if(!item||!item.native||!lib||!lib.native||typeof item.rel!=='string') return '';
  if(!lib.path){ try{ const r=await libPost('list',{}); const l=r&&r.ok&&(r.libs||[]).find(x=>x.id===lib.id); if(l) lib.path=String(l.path||''); }catch(_){} }
  if(item.isMusic) return nativeFilePath(lib.path,item.rel,'');
  if(!item.entry) return '';
  const f=item.entry.songFile||(item.info&&item.info._songFilename)||'';   // 走査で見つけた実際のファイル名を優先
  return f?nativeFilePath(lib.path,item.rel,f):'';
}
/** 走査を done まで進めながら、届いた曲を順に並べる（first＝rescan の応答） */
async function libScanNative(lib,first){
  const gen=lib.gen=(lib.gen||0)+1;
  lib.scanning=true; lib.progress={done:0,total:0}; renderLibList();
  const alive=()=>libDirs.includes(lib)&&lib.gen===gen;
  const r=await runScan(lib.id,{alive,
    maps:ms=>{ for(const m of ms) addLibItem(libMapItem(lib,m),lib); libView.refreshSoon(250); },
    progress:p=>{ lib.progress={done:+p.done||0,total:+p.total||0}; libCatProgress(lib); libView.refreshSoon(250); }},first);
  if(!alive()) return;
  lib.scanning=false;
  if(!r||r.ok===false){
    if(r&&r.error==='missing') lib.state='missing';
    renderLibList(); libView.refresh();
    showErr(tf('msg.libScanFail','ライブラリを読み込めませんでした: {name}（{err}）',{name:libDisp(lib),err:libErrText(r&&r.error)}));
    libAfterScans();
    return;
  }
  lib.state='ok';
  let mc=0, ic=0;
  for(const f of r.files||[]){ const it=libFileItem(lib,f); if(!it) continue; addLibItem(it,lib); if(it.isMusic) mc++; else ic++; }
  renderLibList(); libView.refresh();
  const n=lib.items.filter(it=>it.entry).length, parts=[];
  if(n) parts.push(tf(n===1?'lib.songs1':'lib.songsN','{n}曲',{n})); if(mc) parts.push(tf('lib.musicN','音楽{n}件',{n:mc})); if(ic) parts.push(tf('lib.imagesN','画像{n}件',{n:ic}));
  stat(tf('msg.libLoaded','ライブラリ: {name} から {parts} 読み込みました',{name:libDisp(lib),parts:parts.join(t('word.listSep','・'))||t('word.zeroItems','0件')}));
  await libRefreshExtra(lib.id);
  libAfterScans();   // 初めてライブラリを足した時も（起動時に記録が無かった場合）
}
function libMapItem(lib,m){
  const it={name:m.name||String(m.rel).split('/').pop(),entry:m,native:true,rel:m.rel,dir:libDirHandle(lib.id,m.rel),info:quickInfo(m),_infoFull:false,coverURL:null,extra:null};
  if(m.fmt===4) it._v4=true;   // v4 の譜面（読む前に本物の Info.dat が要る＝ライトショー・AudioData のファイル名は走査の結果に無い。ensureItemInfo）
  return it;
}
function libFileItem(lib,f){   // 譜面フォルダの外の音源・画像
  if(!f||typeof f.rel!=='string') return null;
  if(f.kind==='music') return {name:String(f.name||''),isMusic:true,native:true,rel:f.rel,songFh:libFileHandle(lib.id,f.rel,'')};
  if(f.kind==='image') return {name:String(f.name||''),fileName:f.rel.split('/').pop(),isImage:true,native:true,rel:f.rel,imgFh:libFileHandle(lib.id,f.rel,''),coverURL:null};
  return null;
}
/** Info.dat の全部が要る所（試聴区間・曲情報のノード・曲データを読み込む）の前に、記録したライブラリの曲の本物の Info.dat を読む */
async function ensureItemInfo(item){
  if(!item||!item.native||!item.entry||item._infoFull) return item&&item.info;
  try{ const f=await (await item.dir.getFileHandle('Info.dat')).getFile();
    item.info=infoToV2(JSON.parse(await f.text())); item._infoFull=true; }
  catch(e){ console.warn('Info.dat の読込に失敗',e); }
  return item.info;
}
/** ネット・プレイ記録・NLM推定の値（/__lib/extra）を取り直して表示する。走査が終わった後に呼ぶ。
 * 次の担当: 環境設定（全曲データ ON/OFF）の切り替え・🔍・★の計算の後もこれ（1曲だけなら libSetItemExtra） */
async function libRefreshExtra(id){
  const useNet=libOnline.netOn();   // 環境設定で全曲データを OFF にした時（bsnm_libNetData='0'）は net:false＝全曲データの値を使わない
  try{ const r=await libPost('playdata',{act:'status'}); if(r&&r.state) libPlayState=r; }catch(_){}
  for(const lib of libDirs.filter(l=>l.native&&l.state==='ok'&&!l.scanning&&(!id||l.id===id))){
    let r; try{ r=await libPost('extra',{id:lib.id,net:useNet}); }catch(e){ continue; }
    if(!r||!r.ok||!r.extra) continue;
    for(const it of lib.items) if(it.entry){ const e=r.extra[it.rel]; it.extra=(e&&typeof e==='object')?e:null; }
  }
  libView.refresh(); libOnline.afterExtra();
}
/** 1曲の extra を書き足す（🔍 や★の計算の結果を、一覧を取り直さずに反映する） */
function libSetItemExtra(id,rel,patch){
  const lib=libNativeById(id), it=lib&&lib.items.find(x=>x.entry&&x.rel===rel);
  if(!it) return false;
  it.extra=Object.assign({},it.extra||{},patch); libView.refreshSoon();
  return true;
}
/** カタログのフォルダを読み直す（右クリック「読み直す」・見つからないフォルダのクリック） */
async function libRescan(lib){
  if(lib.asset){ const r=await scanAssetLibrary(), n=lib.items.length, bad=[..._assetCache].filter(([k,v])=>/\.nlmclip$/i.test(k)&&!v.base).length;   // 受け取った .nlmclip を asset/ に入れた後
    if(r===false) showErr(tf('msg.libScanFail','ライブラリを読み込めませんでした: {name}（{err}）',{name:libDisp(lib),err:libErrText('network')}));
    else if(r) showOk(tf(n===1?'msg.assetRescan1':'msg.assetRescan','アセットを読み直しました（{n}個）',{n})
      +(bad?tf(bad===1?'msg.assetBad1':'msg.assetBad','　※読めない .nlmclip が {n}個あり、出していません',{n:bad}):''));   // 入れたのに出ない、の訳が分かるように
  } else if(lib.native){
    let r; try{ r=await libPost('rescan',{id:lib.id}); }catch(e){ showErr(tf('msg.libScanFail','ライブラリを読み込めませんでした: {name}（{err}）',{name:libDisp(lib),err:libErrText(e.code)})); return; }
    if(!r||!('done' in r)){ showErr(tf('msg.libScanFail','ライブラリを読み込めませんでした: {name}（{err}）',{name:libDisp(lib),err:libErrText(r&&r.error)})); return; }
    libClearItems(lib); lib.state='ok'; libView.refresh();
    stat('ライブラリをスキャンしています…');
    await libScanNative(lib,r);
  } else if(lib.dh&&!lib.pending){   // ブラウザ版の一時的なフォルダ: 同じハンドルで走査し直す
    libClearItems(lib); libView.refresh();
    await scanLibrary(lib.dh,lib);
  }
}
function libClearItems(lib){
  for(const el of lib.els){ libCovers.unobserve(el); assetThumbs.unobserve(el); el.remove(); }
  for(const u of lib.urls) URL.revokeObjectURL(u);
  for(const it of lib.items||[]) it._libGone=true;
  lib.els.length=0; lib.urls.length=0; if(lib.items) lib.items.length=0;
}
function libDropLib(lib){   // 画面から外す（記録の削除は呼び出し側）
  libClearItems(lib); lib.gen=(lib.gen||0)+1;
  libDirs=libDirs.filter(l=>l!==lib);
  if(_libActiveCat===lib) _libActiveCat=null;
}
/** 曲・音楽ファイル・画像の「フォルダの場所を開く」: 記録したライブラリだけ（serve.py がエクスプローラーで開く）。曲はその譜面フォルダ、ファイルはそのファイルのあるフォルダ */
async function libOpenFolder(item){
  const lib=item.lib;
  if(item._asset) return openAssetFolder(item.isClip?item:null);
  if(!(lib&&lib.native&&typeof item.rel==='string')){
    showErr(t('msg.openFolderExeOnly','「フォルダの場所を開く」は、デスクトップ版（exe）で「フォルダを追加」したライブラリの中の物だけで使えます')); return; }
  const rel=item.entry?item.rel:libDirOf(item.rel);
  try{ const r=await libPost('open',{id:lib.id,rel});
    if(r&&r.ok) stat(tf('msg.folderOpened','📂 フォルダを開きました: {name}',{name:rel||libDisp(lib)}));
    else showErr(tf('msg.openFolderFail','フォルダを開けませんでした: {err}',{err:libErrText(r&&r.error)})); }
  catch(e){ showErr(tf('msg.openFolderFail','フォルダを開けませんでした: {err}',{err:libErrText(e.code)})); }
}
// サムネイル（カバー・画像・音楽の埋め込みアートワーク）は、記録したライブラリの物は見えている物から1件ずつ読む（1000曲を先読みしない）
const libCovers=makeCoverLoader(async it=>{
  if(it.isImage) return await it.imgFh.getFile();
  if(it.isMusic) return await extractArtwork(it.songFh);
  if(it.entry&&it.entry.coverFile) return await (await it.dir.getFileHandle(it.entry.coverFile)).getFile();
  return null;
},(it,blob)=>{ applyArtwork(it,blob,it.lib); libView.invalidate('cover'); });   // カバーが届いただけ＝列の幅は測り直さない
// 検索・絞り込み（lib-filter.js）と詳細表示・並べ替え・グリッドの並び（lib-table.js）
const libFilter=installLibFilter({t,tf,onChange:()=>libView.refreshSoon(0)});
// 全曲データ・🔍（BeatSaver に1曲だけ）・★のまとめての計算・環境設定の MEDIA タブ（lib-online.js）
const libOnline=installLibOnline({t,tf,askYesNo,showErr,showOk,stat,
  refreshExtra:id=>libRefreshExtra(id), setItemExtra:(id,rel,patch)=>libSetItemExtra(id,rel,patch),
  invalidate:()=>libView.invalidate(), rows:kind=>libView.rowObjs(kind),
  items:()=>libDirs.filter(l=>l.native).flatMap(l=>l.items||[]), hasNativeLibs:()=>libDirs.some(l=>l.native),
  playState:()=>libPlayState, setPlayState:r=>{ libPlayState=r; }, errText:code=>libErrText(code),
  openRatingPanel:()=>ratingPanel.open()});
const libView=installLibTable({t,tf,
  items:()=>{ const out=[]; for(const lib of libDirs){ if(_libActiveCat&&lib!==_libActiveCat) continue; for(const it of lib.items||[]) out.push(it); } return out; },
  filter:()=>libFilter,
  scanState:()=>{ let done=0,total=0,on=false;   // 走査中のライブラリ（カタログで選んだ範囲）の進み具合の合計。無ければ null
    for(const l of libDirs) if(l.native&&l.scanning&&(!_libActiveCat||l===_libActiveCat)){ on=true; done+=(l.progress&&l.progress.done)||0; total+=(l.progress&&l.progress.total)||0; }
    return on?{done,total}:null; },
  wantCover:it=>{ if(it.native) libCovers.want(it,true); },
  playOk:()=>!!(libPlayState&&libPlayState.state==='ok'),
  onRowDragStart:(row,el,ev)=>libDragStart(row.item,row.d?{char:row.d.char,diff:row.d.diff}:null,null,ev),
  onRowDragEnd:()=>libDragEnd(),
  onRowContext:(row,ev)=>libItemMenu(row.item,ev.clientX,ev.clientY,true),
  netMissing:(row,td)=>libOnline.netMissing(row,td),   // 全曲データに無い曲の「未照合 🔍」
  netMissingText:row=>libOnline.netMissingText(row),   // その文字だけ（列の幅を測る時。セルを作らない）
  starBusy:row=>libOnline.starBusy(row),               // ★を計算中の曲
  onCellButton:(row,act)=>libOnline.onCellButton(row,act),
  clipInfo:it=>assetInfo(it), clipIcon:(it,size)=>it._stat.main?assetThumbs.icon(it,size):null,   // アセットの種類・個数・長さの文と小さな絵
  clipCat:()=>!!(_libActiveCat&&_libActiveCat.asset),   // カタログの「アセット」を見ている＝カードを見分けられる大きさより小さくしない
  onRefresh:()=>updateLibEmpty(),
});
const libLayout=installLibLayout();   // MEDIA の見出しの行の先頭の空き（帯の幅を測る）・左のカタログの幅（境目のドラッグ・bsnm_libSideW）
/** 入れる難易度の表示名（例 Expert+／Expert+（1本））。char が Standard か無しなら難易度だけ */
function libDiffLabel(diff,ch){ return dispDiff(diff)+(ch&&ch!=='Standard'?t('word.parenL','（')+libCharName(ch,t)+t('word.parenR','）'):''); }
/** 曲の項目・詳細表示の行のドラッグの始まり（共通）。pick＝入れる難易度。el＝追従アイコンの元（無ければ小さなカードを作る） */
let _libDragGen=0;   // ドラッグの通し番号（前のドラッグの後片付けが、次のドラッグの中身を消さないように）
function libDragStart(item,pick,el,ev){
  _libDragGen++; _dragMedia=item; _dragPick=pick;
  prepareMediaFrag(item,pick); prepareMediaWave(item);   // 先読み: ピアノロール+波形ゴースト
  if(item.native&&!item.coverURL) libCovers.now(item);   // INFO へのゴースト・カバー画像ノード用
  ev.dataTransfer.setData('text/plain',item.name); ev.dataTransfer.effectAllowed='copy';
  try{ ev.dataTransfer.setDragImage(_emptyDragImg,0,0); }catch(_){}   // ネイティブのドラッグ画像を消す＝独自の追従アイコンで制御
  if(!el){ el=document.createElement('div'); el.className='libItem';
    const th=document.createElement('div'); th.className='libThumb';
    if(item.coverURL){ const im=document.createElement('img'); im.src=item.coverURL; th.appendChild(im); }
    else if(item.isClip&&item._stat.main) th.appendChild(assetThumbs.icon(item,80)); else th.textContent='♪';
    const nm=document.createElement('div'); nm.className='libName'; nm.textContent=item.name+(pick?' '+libDiffLabel(pick.diff,pick.char):'');
    el.append(th,nm); }
  startMediaDragIcon(el,ev.clientX,ev.clientY);
}
function libDragEnd(){ const g=_libDragGen; removeMediaDragIcon();
  setTimeout(()=>{ if(g!==_libDragGen) return;   // 200ms の間に次のドラッグが始まっていたら消さない（素早く続けてドラッグした時に、次のドロップが無視されていた）
    _dragMedia=null; _dragPick=null; _mediaGhostNd=null; _mediaGhostOv=null; },200); }
/** 曲・ファイルの右クリックメニュー（グリッドのカード・詳細表示の行で共通）。fromTable＝詳細表示の行（★のまとめての計算を足す） */
function libItemMenu(item,x,y,fromTable){
  const menu=(item._asset&&item.isClip)
    ? [ [t('ctx.rename2','✏️ 名前を変更'),()=>{   // 名前の入力欄はグリッドのカードにある＝詳細表示からはグリッドへ切り替えてから
          if(libView.mode()!=='grid'){ libView.setView('grid'); try{ item._el.scrollIntoView({block:'nearest'}); }catch(_){} }
          renameAssetClip(item); }],
        [t('ctx.openFolder','📁 フォルダの場所を開く'),()=>libOpenFolder(item)],
        [t('ctx.delClip2','🗑 クリップを削除'),()=>deleteAssetClip(item)] ]
    : [ [t('ctx.openFolder','📁 フォルダの場所を開く'),()=>libOpenFolder(item)],
        ...((item.isClip||item.isImage||item.isMusic)?[]:[ ['---'], [t('ctx.loadSongData','📥 曲データを読み込む'),()=>bulkLoadSongData(item)] ]) ];
  if(fromTable&&libDirs.some(l=>l.native)){   // 記録したライブラリの曲の★（NLM推定）をまとめて計算（公式の★も NLM推定も無い曲だけ・曲単位）
    const nSel=libOnline.countTargets('selected'), nFilt=libOnline.countTargets('filtered');   // 1曲の時は単数形の訳（英語の 1 song）
    menu.push(['---'],
      [tf(nSel===1?'ctx.rateSel1':'ctx.rateSel','★ 選んだ行の★を計算（NLM推定・{n}曲）',{n:nSel}),()=>libOnline.rateRows('selected')],
      [tf(nFilt===1?'ctx.rateFilt1':'ctx.rateFilt','★ 絞り込んだ行の★を計算（NLM推定・{n}曲）',{n:nFilt}),()=>libOnline.rateRows('filtered')]);
  }
  showMenu(x,y,menu);
}
/** 開発用窓口・次の担当用: 詳細表示で選んだ行（並んでいる順） */
function libSelectedRows(){ return libView.selectedRows(); }
const AUDIO_EXTS=new Set(['egg','ogg','mp3','wav','flac','m4a','aac','opus']);
const IMAGE_EXTS=new Set(['png','jpg','jpeg','webp','gif','bmp']);   // MEDIAフォルダ内の画像=カバー画像アイテム（INFOのカバーノードへドラッグ可）
// 音楽アイテム/カスタム曲どちらでも音源FileHandleを返す（isMusic=直下ファイル、それ以外=曲フォルダ内の_songFilename）
async function getSongFile(item){
  if(item.isMusic) return item.songFh;
  return await item.dir.getFileHandle((item.info&&item.info._songFilename)||'song.egg');
}
// 埋め込みアートワーク抽出の純関数(_sniffMime/_id3Pic/_flacPic/_oggPic/_mp4Pic 等)は ../media/cover-parse.js へ切り出し（監査 2026-07-14）
async function extractArtwork(fh){
  try{
    const file=await fh.getFile();
    const buf=await file.slice(0,Math.min(file.size,4*1024*1024)).arrayBuffer();
    const u=new Uint8Array(buf); let pic=null;
    if(u[0]===0x49&&u[1]===0x44&&u[2]===0x33) pic=_id3Pic(u);                        // "ID3"
    else if(u[0]===0x66&&u[1]===0x4C&&u[2]===0x61&&u[3]===0x43) pic=_flacPic(u.subarray(4)); // "fLaC"
    else if(u[0]===0x4F&&u[1]===0x67&&u[2]===0x67&&u[3]===0x53) pic=_oggPic(u);      // "OggS"
    else if(u[4]===0x66&&u[5]===0x74&&u[6]===0x79&&u[7]===0x70) pic=_mp4Pic(u);      // "....ftyp"
    if(!pic||!pic.data||!pic.data.length) return null;
    return new Blob([pic.data],{type:pic.mime||'image/jpeg'});
  }catch(e){ return null; }
}
// 抽出したアートワークをアイテムのサムネイル（波形→画像）に反映
function applyArtwork(item,blob,lib){
  const url=URL.createObjectURL(blob); item.coverURL=url; item._coverBlob=blob; lib.urls.push(url);
  const th=item._el&&item._el.querySelector('.libThumb'); if(!th) return;
  th.classList.remove('libWave'); th.innerHTML='';
  const im=document.createElement('img'); im.src=url; th.appendChild(im);
  th.appendChild(Object.assign(document.createElement('div'),{className:'libMark'}));
  renderLibMark(item);   // 画像データ=青チップを追加
}
// setTimeout(0)で1回イベントループへ明け渡す＝タイトなawaitループが描画/入力を飢餓状態にするのを防ぐ
// （awaitだけでは足りない: File System Access APIの解決がマイクロタスクとして連続すると、
//  requestAnimationFrame等のマクロタスクが後回しにされ続け、体感「フリーズ」になる＝ヘルバ様報告の直接原因）
function _idleYield(){ return new Promise(r=>setTimeout(r,0)); }
// 埋め込みアートワークを背景で1件ずつ抽出（alive()がfalseになったら中断）。scanLibrary/scanAssetLibrary 共用
function extractArtworkBatch(musicItems,lib,alive){
  if(!musicItems.length) return;
  (async()=>{ for(const it of musicItems){ if(!alive()) break;
    try{ const blob=await extractArtwork(it.songFh); if(blob) applyArtwork(it,blob,lib); }catch(e){}
    await _idleYield(); } })();
}
// Beat Saber譜面フォルダのカバー画像も同じく背景で1件ずつ（大量フォルダ登録時の起動フリーズ対策・ヘルバ様報告）
function extractCoverBatch(mapItems,lib,alive){
  if(!mapItems.length) return;
  (async()=>{ for(const {item,dirH,coverName} of mapItems){ if(!alive()) break;
    try{ const cf=await dirH.getFileHandle(coverName); const blob=await cf.getFile(); applyArtwork(item,blob,lib); }catch(e){}
    await _idleYield(); } })();
}
async function scanLibrary(dh,reuse){   // reuse＝読み直す時の同じフォルダ（カタログの位置・表示名をそのまま）
  const lib=reuse||{dh,els:[],urls:[],items:[]};
  if(!reuse) libDirs.push(lib);
  // libTitle（「ライブラリ（ジャケットをNODEへ…）」の案内文）は廃止（ヘルバ様指示）
  let count=0, mcount=0, icount=0; const musicItems=[], mapCoverItems=[];
  const MAXDEPTH=8;   // アーティスト/アルバム/曲… の深い階層も辿る（暴走防止の上限）
  let _walkN=0;
  async function walk(dir,depth){
    for await (const h of dir.values()){
      if((++_walkN)%6===0){ await _idleYield(); renderLibList(); }   // 数件ごとに描画へ明け渡す＝大量フォルダでもフリーズせず徐々に表示される
      if(h.kind==='directory'){
        // info.dat があれば Beat Saber カスタム曲。中の.eggは列挙せず＝重複回避（ヘルバ様指示）。中へは降りない
        let infoFh=null;
        for(const nm of ['info.dat','Info.dat','INFO.DAT']){
          try{ infoFh=await h.getFileHandle(nm); break; }catch(e){} }
        if(infoFh){
          try{
            const raw=JSON.parse(await (await infoFh.getFile()).text()), v4=Array.isArray(raw&&raw.difficultyBeatmaps);
            const info=infoToV2(raw);   // v4 の Info.dat は v2 の形に写す（一覧・音源・曲情報・譜面の読み込み用。_v4＝v4 の曲）
            // カバー画像はここで同期抽出しない＝音楽ファイルの埋め込みアートワークと同じく背景で1件ずつ（大量の譜面フォルダ登録時にUIが固まるバグの対策）
            const mit={name:info._songName||h.name, info, dir:h, coverURL:null, entry:entryFromInfo(info,h.name,v4?4:2), _v4:v4};   // entry＝詳細表示・絞り込み用（数は分からない）
            addLibItem(mit,lib);
            if(info._coverImageFilename) mapCoverItems.push({item:mit, dirH:h, coverName:info._coverImageFilename});
            count++;
          }catch(e){}
          continue;
        }
        // 通常フォルダ（アーティスト/アルバム等）→ 下の階層も再帰検索して曲ファイルを抽出
        if(depth<MAXDEPTH){ try{ await walk(h,depth+1); }catch(e){} }
      }else if(h.kind==='file'){
        const ext=(h.name.match(/\.([^.]+)$/)||[])[1]?.toLowerCase();
        if(ext&&AUDIO_EXTS.has(ext)){   // 任意階層の音声ファイル＝音楽アイテム（譜面なし。埋め込みアートワークは背景で抽出）
          const mit={name:h.name.replace(/\.[^.]+$/,''), songFh:h, isMusic:true};
          addLibItem(mit,lib); musicItems.push(mit); mcount++;
        }else if(ext&&IMAGE_EXTS.has(ext)){   // 画像ファイル＝カバー画像アイテム（INFOのカバーノードへドラッグ）
          try{ const iurl=URL.createObjectURL(await h.getFile());
            addLibItem({name:h.name.replace(/\.[^.]+$/,''), fileName:h.name, imgFh:h, isImage:true, coverURL:iurl},lib); icount++; }catch(e){}
        }
      }
    }
  }
  await walk(dh,0);
  renderLibList(); if(!_restoringLibs) saveLibDirs();   // 復元中は保存しない（復元完了後に一括保存＝全フォルダ揃ってから）
  const parts=[]; if(count) parts.push(tf(count===1?'lib.songs1':'lib.songsN','{n}曲',{n:count})); if(mcount) parts.push(tf('lib.musicN','音楽{n}件',{n:mcount})); if(icount) parts.push(tf('lib.imagesN','画像{n}件',{n:icount}));
  stat(tf('msg.libLoaded','ライブラリ: {name} から {parts} 読み込みました',{name:dh.name,parts:parts.join(t('word.listSep','・'))||t('word.zeroItems','0件')}));
  if(!count&&!mcount&&!icount) showErr(tf('msg.libNotFound','{name} に譜面フォルダ・音楽ファイルが見つかりませんでした',{name:dh.name}));
  // 埋め込みアートワークを背景で抽出（1件ずつ＝UIをブロックしない。無ければ波形アイコンのまま）
  extractArtworkBatch(musicItems, lib, ()=>lib.els.length>0);   // 背景でアートワーク抽出（フォルダが外れたら中断）
  extractCoverBatch(mapCoverItems, lib, ()=>lib.els.length>0);   // 譜面フォルダのカバーも同様に背景抽出
}
// アセット=アプリ配下の asset/ フォルダをHTTP経由で常時接続（起動時に自動読込・CustomLevelsの上に固定）。一覧は serve.py の /__asset/list（2026-12-17。
// 以前はフォルダ一覧のページをたどって、毎回全部のファイルを読み直していた）。
// 先に全部読んでから一覧を入れ替える。保存・改名・削除のたびに読み直すので、前の走査が終わる前に次が始まることがある＝通し番号 _assetScanGen で
// 一番新しい走査だけが入れ替える（2026-12-17。以前は空にしてから1つずつ足していて、続けて保存すると同じ物が何個も並んだ）
let _assetScanGen=0;
let _assetCache=new Map();   // asset/ からの相対パス → {sig（大きさと更新時刻）, base（一覧の項目の元。アセットでない・読めない物は null）}。sig が同じファイルは読み直さない・絵（base._view）も作り直さない
/** 戻り値: 一覧を入れ替えたら true・読めなければ false（今の一覧のまま）・後から始まった走査に任せたら null */
async function scanAssetLibrary(){
  const gen=++_assetScanGen;
  let lib=libDirs.find(l=>l.asset);
  if(!lib){ lib={asset:true,name:'アセット',els:[],urls:[],items:[]}; libDirs.unshift(lib); }   // 先頭=Allの直下
  const httpFh=(url,name)=>({name,getFile:async()=>new File([await (await fetch(url)).blob()],name)});
  let files; try{ const r=await assetPost('list',{}); if(!r||!r.ok||!Array.isArray(r.files)) return false; files=r.files; }catch(e){ return false; }
  async function load({rel,sig}){   // 1つのファイル → 一覧の項目の元（アセットでない物・読めない物は null）
    const had=_assetCache.get(rel); if(had&&had.sig===sig) return had;
    const fname=rel.split('/').pop(), ext=((fname.match(/\.([^.]+)$/)||[])[1]||'').toLowerCase(), url='asset/'+rel.split('/').map(encodeURIComponent).join('/');
    let base=null;
    if(ext==='nlmclip'){   // NLEクリップ（NOTES/LIGHT部品）＝アセットの主用途
      let tx; try{ const res=await fetch(url); if(!res.ok) throw new Error(res.status); tx=await res.text(); }catch(e){ return {sig:'',base}; }   // 一覧の後で消えた・通信の失敗＝覚えない（次の走査でまた読む）
      try{
        const clip=JSON.parse(tx);
        if(clip&&clip.nlmClip){
          base={name:(typeof clip.name==='string'&&clip.name.trim())?clip.name.slice(0,1000):fname.replace(/\.nlmclip$/i,''), isClip:true, _asset:true,
            clipType:(clip.type==='light'?'light':'notes'), _fileRel:rel,   // _fileRel＝改名・削除・フォルダを開くで serve.py へ渡す場所
            content:assetContentOf(clip.content), _len:(Number.isFinite(clip.len)&&clip.len>0)?clip.len:8};   // 長さは保存したまま（端数・1拍より短い物も）
          base._frag=fragFromContent(base.content); base._bmDiff='*';   // ドラッグ用フラグメント（即用意）
          base._stat=assetStat(base.content,base.clipType,base._len); base._view={};   // 個数・小さな絵の入れ物（asset-view.js）
        }
      }catch(e){}
    } else if(ext&&AUDIO_EXTS.has(ext)) base={name:fname.replace(/\.[^.]+$/,''), isMusic:true, _asset:true, songFh:httpFh(url,fname)};   // 音楽も入れられる（今は主用途ではない）
    return {sig,base};
  }
  if(gen!==_assetScanGen) return null;
  const got=[]; for(let i=0;i<files.length&&gen===_assetScanGen;i+=6) got.push(...await Promise.all(files.slice(i,i+6).map(load)));   // 6つずつ（並びは変わらない）
  if(gen!==_assetScanGen) return null;   // 途中で次の走査が始まった＝そちらに任せる
  _assetCache=new Map(files.map((f,i)=>[f.rel,got[i]]));
  libClearItems(lib); lib._scanned=true;
  const musicItems=[];
  for(const g of got) if(g.base){ const it={...g.base}; addLibItem(it,lib); if(it.isMusic) musicItems.push(it); }
  renderLibList(); libView.refresh();   // 0個の時の案内・並びもすぐ合わせる
  extractArtworkBatch(musicItems, lib, ()=>libDirs.includes(lib));   // 背景でアートワーク抽出（libが外れたら中断）
  return true;
}
async function assetPost(act,body){ return (await fetch('__asset/'+act,{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify(body)})).json(); }
const assetThumbs=installAssetThumbs();   // カードの小さな絵（見えている物から順に描く）
const beatsTx=v=>tf(v===1?'lib.clip.beat1':'lib.clip.beats','{n}拍',{n:+(+v).toFixed(2)});   // 8 → 「8拍」・1/3 → 「0.33拍」
/** アセットのクリップの種類・個数・長さの文（カード・詳細表示・ツールチップ。どれも textContent／title で出す）。個数の数え方は asset-view.js の assetStat */
function assetInfo(it){
  const s=it._stat, light=it.clipType==='light', n=s.main;
  const count=light?tf(n===1?'lib.clip.ev1':'lib.clip.evs','{n}個',{n}):s.other?tf(n===1?'lib.clip.obj1':'lib.clip.objs','{n}個',{n}):tf(n===1?'lib.clip.note1':'lib.clip.notes','{n}個',{n});
  const beats=beatsTx(it._len), dot=t('word.midDot','・'), v={n,beats};   // line＝種類も入れた1行（英語は数の単位が種類になる: 8 notes・20 events）
  const line=light?tf(n===1?'lib.clip.lineL1':'lib.clip.lineL','ライト {n}個・{beats}',v):s.other?tf(n===1?'lib.clip.lineO1':'lib.clip.lineO','ノーツ {n}個・{beats}',v):tf(n===1?'lib.clip.lineN1':'lib.clip.lineN','ノーツ {n}個・{beats}',v);
  const parts=light?[]:[['notes',tf('lib.clip.kNotes','ノーツ {n}',{n:s.notes})],['chains',tf('lib.clip.kChains','チェーン {n}',{n:s.chains})],['arcs',tf('lib.clip.kArcs','アーク {n}',{n:s.arcs})],
    ['bombs',tf('lib.clip.kBombs','ボム {n}',{n:s.bombs})],['walls',tf('lib.clip.kWalls','壁 {n}',{n:s.walls})]].filter(([k])=>s[k]>0).map(([,x])=>x);
  const dir=it._fileRel.split('/').slice(0,-1).join('/');
  return {line,count,beats,light, tip:[it.name,line,parts.length>1||s.other?parts.join(dot):'',dir?'📁 '+dir:''].filter(Boolean).join('\n')};
}
/** カードの名前の下の個数・長さとツールチップ（言語を切り替えた時も） */
function assetCardText(it){ const el=it._el, m=el&&el.querySelector('.libMeta'); if(!m||!it.isClip) return;
  const i=assetInfo(it); m.textContent='';
  for(const x of [i.count,i.beats]) m.appendChild(Object.assign(document.createElement('span'),{textContent:x}));
  el.title=i.tip; const nm=el.querySelector('.libName'); if(nm) nm.title=i.tip; }
/** MEDIA で「アセット」を選んでいて1つも出ない時の案内（#libEmpty）: 0個＝入れ方と使い方・条件で隠れている＝その事と［解除］（2026-12-17。以前は真っ白） */
function updateLibEmpty(){
  const box=document.getElementById('libEmpty'); if(!box) return;
  const lib=_libActiveCat, n=lib&&lib.asset?lib.items.length:0;
  const on=!!(lib&&lib.asset&&lib._scanned)&&!libView.rowObjs('filtered').length;
  box.style.display=on?'':'none'; box.textContent=''; if(!on) return;
  const line=(cls,tx)=>{ const d=document.createElement('div'); d.className=cls; d.textContent=tx; box.appendChild(d); };
  if(!n){ line('leHead',t('lib.empty.head','アセットはまだありません'));
    line('leLine',t('lib.empty.how','NLE のクリップを右クリック →「📦 アセットへ保存」でここに入ります。NLE へドラッグして使います。'));
    line('leLine',t('lib.empty.recv','もらった .nlmclip は、左の「アセット」を右クリック →「フォルダを開く」で開いた所に入れて、「読み直す」を押すと出ます。')); return; }
  line('leHead',tf(n===1?'lib.empty.hid1':'lib.empty.hidN','アセット {n}個は、条件で隠れています',{n}));
  line('leLine',libFilter.condActive()?t('lib.empty.cond','フィルターで曲の条件（★・BPM など）を付けている間は、アセットは出ません。'):t('lib.empty.search','検索の文字に合うアセットがありません。'));
  const b=document.createElement('button'); b.type='button'; b.className='leBtn'; b.textContent=t('lib.empty.clear','条件を解除する'); b.addEventListener('click',()=>libFilter.clear()); box.appendChild(b);
}
/** 保存したアセットを MEDIA に出して選ぶ（保存の知らせの［見る］）。rel＝asset/ からの相対パス。条件で隠れている時は条件を解除する */
async function revealAsset(rel){
  const find=()=>{ const l=libDirs.find(x=>x.asset); return l&&l.items.find(x=>x._fileRel===rel); };
  let it=find(); if(!it){ await scanAssetLibrary(); it=find(); }
  if(!it){ showErr(t('msg.assetNotFound','ファイルが見つかりません（NLM の外で消した・移した可能性があります）')); return; }
  if(pvMode!=='media') setPvMode('media');
  _libActiveCat=it.lib; updateLibCatSel(); applyLibFilter();
  if(assetHidden(it)){ libFilter.clear(); applyLibFilter(); stat('検索・フィルターの条件を解除しました'); }
  libView.reveal(it);
}
/** 検索・フィルターの条件で、一覧に出ない物か */
const assetHidden=it=>libFilter.condActive()||!libFilter.matchText(it);
/** asset/ のフォルダをエクスプローラーで開く。item があれば、その物のあるフォルダ（名前だけを送り、場所は serve.py が決める） */
async function openAssetFolder(item){
  let r; try{ r=await assetPost('open',item?{name:item._fileRel}:{}); }catch(e){ r={error:String(e)}; }
  if(r&&r.ok) stat(tf('msg.folderOpened','📂 フォルダを開きました: {name}',{name:item&&item._fileRel.includes('/')?item._fileRel.split('/').slice(0,-1).join('/'):t('lib.assets','アセット')}));
  else showErr(tf('msg.openFolderFail','フォルダを開けませんでした: {err}',{err:assetErrText(r&&r.error)}));
}
// NLEクリップ(section)を .nlmclip としてアセットへ保存（serve.py の書き込みAPI経由）
async function saveClipToAsset(sec){
  if(!sec||!sec.content){ showErr('保存できるクリップがありません'); return; }
  const type=secLk(sec)==='l'?'light':'notes';
  const c=sec.content||{};
  if(!(type==='light'?['lights']:['notes','bombs','walls','arcs','chains']).some(k=>(c[k]||[]).length)){ showErr('このクリップは空です'); return; }   // 空の物は置けない（placeClipLine）ので、保存の時に断る
  const data={nlmClip:1,type,name:sec.label||'clip',len:sec.len||8,
    content:{notes:c.notes||[],bombs:c.bombs||[],walls:c.walls||[],arcs:c.arcs||[],chains:c.chains||[],lights:c.lights||[]}};
  try{
    const res=await fetch('__asset/save',{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},
      body:JSON.stringify({name:data.name,data})});
    const j=await res.json();
    if(j&&j.ok){ await scanAssetLibrary();   // どこにあるか（左上の窓が MEDIA でない時・条件で隠れる時も分かる文）と、そこを開いて選ぶ［見る］
      const it=(libDirs.find(l=>l.asset)||{items:[]}).items.find(x=>x._fileRel===j.name);
      showOk(tf('msg.assetSaved','アセットへ保存しました: {name}（{type}）',{name:j.label||data.name,type:type==='light'?'LIGHT':'NOTES'})
        +(pvMode==='media'?t('msg.assetWhere','。MEDIA の「アセット」にあります'):t('msg.assetWherePv','。左上の窓の MEDIA →「アセット」にあります'))
        +(it&&assetHidden(it)?t('msg.assetWhereHidden','（今は検索・フィルターの条件で隠れています）'):''),
        {label:t('msg.assetShow','見る'),fn:()=>revealAsset(j.name)}); }
    else showErr(tf('msg.assetSaveFail','アセット保存に失敗: {err}',{err:(j&&j.error)||t('word.unknown','不明')}));
  }catch(e){ showErr(tf('msg.assetSaveFailSrv','アセット保存に失敗（サーバー未対応?）: {err}',{err:e})); }
}
// MEDIAのアセットクリップを右クリックで改名（.nlmclip をリネーム＋name更新）
function renameAssetClip(item){
  const el=item._el; if(!el) return;
  const nm=el.querySelector('.libName'); if(!nm) return;
  const inp=document.createElement('input'); inp.type='text'; inp.value=item.name;
  inp.style.cssText='width:100%;box-sizing:border-box;background:#1d1d20;border:1px solid #8160e3;border-radius:3px;color:#fff;font:inherit;font-size:10.5px;text-align:center;padding:1px 3px;';
  let done=false;
  const restore=()=>{ if(done) return; done=true; const d=Object.assign(document.createElement('div'),{className:'libName'}); d.textContent=item.name; d.title=item.name; inp.replaceWith(d); };
  const commit=async()=>{ if(done) return; const val=inp.value.trim(); done=true;
    const d=Object.assign(document.createElement('div'),{className:'libName'}); d.textContent=val||item.name; d.title=val||item.name; inp.replaceWith(d);
    const back=()=>{ d.textContent=item.name; d.title=item.name; };   // 変えられなかった時は元の名前の表示に戻す（以前は新しい名前のまま残り、変わったように見えた）
    if(val&&val!==item.name){
      try{ const res=await fetch('__asset/rename',{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify({from:item._fileRel,to:val})});
        const j=await res.json(); if(j&&j.ok){ await scanAssetLibrary(); showOk(tf('msg.clipRenamed','クリップ名を変更しました: {name}',{name:val})); } else { back(); showErr(tf('msg.renameFail','改名に失敗: {err}',{err:assetErrText(j&&j.error)})); if(j&&j.error==='notFound') await scanAssetLibrary(); } }catch(e){ back(); showErr(tf('msg.renameFail','改名に失敗: {err}',{err:e})); } } };
  nm.replaceWith(inp); inp.focus(); inp.select();
  inp.addEventListener('keydown',e=>{ e.stopPropagation(); if(e.key==='Enter') commit(); else if(e.key==='Escape') restore(); });
  inp.addEventListener('blur',commit);
}
/** serve.py の /__asset/* のエラーの種類 → 画面の言語の文（それ以外は届いた文のまま） */
function assetErrText(e){ return e==='exists'?t('msg.assetNameExists','同名のクリップが既にあります'):e==='notFound'?t('msg.assetNotFound','ファイルが見つかりません（NLM の外で消した・移した可能性があります）'):String(e||''); }
async function deleteAssetClip(item){   // Undo で戻らないので、先に聞く（2026-12-17。既定は［キャンセル］＝Enter では消えない）
  const nm=item.name.length>80?item.name.slice(0,80)+'…':item.name;
  if(!await askYesNo(tf('dlg.assetDel','アセット「{name}」を削除しますか？\n\nファイルが消えます。元に戻せません（Ctrl + Z でも戻りません）。\nNLE に置いたクリップはそのまま残ります。',{name:nm}),
    t('dlg.assetDelYes','削除する'),t('word.cancel','キャンセル'),true)) return;
  try{ const res=await fetch('__asset/delete',{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify({name:item._fileRel})});
    const j=await res.json(); if(j&&j.ok){ await scanAssetLibrary(); showOk(tf('msg.clipDeleted','クリップを削除しました: {name}',{name:item.name})); } else showErr(tf('msg.deleteFail','削除に失敗: {err}',{err:assetErrText(j&&j.error)})); }catch(e){ showErr(tf('msg.deleteFail','削除に失敗: {err}',{err:e})); }
}
function saveLibDirs(){ /* 無効化: FileSystemHandleのIndexedDB保存がWebView2でクラッシュするため */ }   // アセット(常時接続)は保存対象外
// 起動時: 保存済みライブラリを復元（権限が残っていれば即スキャン、無ければクリックで再接続）
// ※クリックするまでスキャンを遅延する方式を試したが、フリーズの原因はMEDIAではなかった（ヘルバ様確認）ため元に戻す。
// カバー抽出の背景バッチ化・walk()の定期yieldは害が無いのでそのまま残す。
(async()=>{
  await new Promise(r2=>setTimeout(r2,0));   // モジュール評価完了後に実行（idbの初期化前アクセスを回避）
  try{ await scanAssetLibrary(); }catch(e){}   // アセット=常時接続（asset/ フォルダをHTTPで自動読込・先頭固定）
  try{ await loadNativeLibs(); }catch(e){}   // 記録したライブラリ（exe版で追加したフォルダ）。走査は裏で進む（待たない）
  _restoringLibs=true;   // 復元中は途中保存を止める（全フォルダが揃う前にscanLibrary→saveLibDirsが走ると、まだ処理していないフォルダをidbから消す＝SCANDAL消失の原因）
  try{
    const saved=(await idbGet('libDirs'))||[];
    for(const dh of saved){
      try{
        if((await dh.queryPermission({mode:'read'}))==='granted') await scanLibrary(dh);
        else { libDirs.push({dh,els:[],urls:[],items:[],pending:true}); renderLibList(); }   // 権限が外れていても pending として保持（薄く表示・クリックで再接続）
      }catch(e){}
    }
  }catch(e){}
  _restoringLibs=false; saveLibDirs();   // 復元完了後に一括保存: 許可済み/pending の両方を漏れなく保存＝CustomLevelsもSCANDALも同じ仕組みで永続化
  renderLibList();   // ライブラリ0件でも左カタログに「All」を表示
})();
let _libActiveCat=null;   // 選択中カタログ（null=All、それ以外=libオブジェクト）
function applyLibFilter(){ libView.refresh(); }   // カタログ（All/フォルダ）・検索・絞り込み・並べ替えをグリッドと詳細表示へ（lib-table.js）
function updateLibCatSel(){ const box=document.getElementById('libList'); if(!box) return;   // 選択ハイライトだけ更新（リスト再構築なし＝要素が消えずダブルクリックが効く）
  for(const c of box.children){ c.classList.toggle('on',(c._lib||null)===(_libActiveCat||null)); } }
// アセットクリップのサムネアイコン: NOTES=赤青ブロック / LIGHT=横バー
const LIB_CLIP_NOTES_ICO='<svg viewBox="0 0 48 48" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" style="display:block"><rect x="7" y="7" width="15" height="15" rx="2.5" fill="#e0355a"/><rect x="26" y="7" width="15" height="15" rx="2.5" fill="#2f6fe0"/><rect x="7" y="26" width="15" height="15" rx="2.5" fill="#2f6fe0"/><rect x="26" y="26" width="15" height="15" rx="2.5" fill="#e0355a"/></svg>';
const LIB_CLIP_LIGHT_ICO='<svg viewBox="0 0 48 48" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" style="display:block"><g fill="#ffd82d"><rect x="8" y="11" width="26" height="5" rx="2.5"/><rect x="8" y="21.5" width="32" height="5" rx="2.5" opacity="0.85"/><rect x="8" y="32" width="19" height="5" rx="2.5" opacity="0.7"/></g></svg>';
// インラインHTML用ミニアイコン（難易度カウント表示など。♪/☀の置き換え）
const ICO_N_MINI='<svg viewBox="0 0 48 48" width="11" height="11" style="vertical-align:-2px"><rect x="7" y="7" width="15" height="15" rx="2.5" fill="#e0355a"/><rect x="26" y="7" width="15" height="15" rx="2.5" fill="#2f6fe0"/><rect x="7" y="26" width="15" height="15" rx="2.5" fill="#2f6fe0"/><rect x="26" y="26" width="15" height="15" rx="2.5" fill="#e0355a"/></svg>';
const ICO_L_MINI='<svg viewBox="0 0 48 48" width="11" height="11" style="vertical-align:-2px"><g fill="#ffd82d"><rect x="8" y="11" width="26" height="5" rx="2.5"/><rect x="8" y="21.5" width="32" height="5" rx="2.5" opacity="0.85"/><rect x="8" y="32" width="19" height="5" rx="2.5" opacity="0.7"/></g></svg>';
// 左下チップの色: 保有データ種別（左から 音楽=緑 / NOTES=紫 / ライト=黄 / 画像=青）
function libMarkColors(item){
  if(item.isClip) return [item.clipType==='light'?'#ffd82d':'#8160e3'];   // クリップ=種別色1つ（NOTES紫/LIGHT黄）
  if(item.isImage) return ['#4dc8ff'];    // 画像=カバー(青)のみ
  const cols=['#56ffc1'];                 // 音源は常に有る＝音楽(緑)
  if(!item.isMusic){ cols.push('#e36ea8','#8160e3','#ffd82d'); }   // カスタム曲=曲情報(ピンク)＋譜面(NOTES紫＋ライト黄)
  if(item.coverURL) cols.push('#4dc8ff'); // アートワーク/カバー=画像(青)
  return cols;
}
function renderLibMark(item){
  const mk=item._el&&item._el.querySelector('.libMark'); if(!mk) return;
  mk.innerHTML='';
  for(const c of libMarkColors(item)){ const s=document.createElement('i'); s.className='libMarkSeg'; s.style.background=c; mk.appendChild(s); }
}
function addLibItem(item,lib){
  const grid=document.getElementById('libGrid');
  const el=document.createElement('div'); el.className='libItem'; el.draggable=true; el._lib=lib; el._item=item; item._el=el;   // アートワーク後追い反映用
  item.lib=lib; (lib.items||(lib.items=[])).push(item);   // lib.items＝詳細表示・絞り込みの元（lib-table.js）
  const th=document.createElement('div'); th.className='libThumb';
  if(item.coverURL){ const im=document.createElement('img'); im.src=item.coverURL; th.appendChild(im); }
  else if(item.isClip){ el.classList.add('clip'); th.classList.add('libClip', item.clipType==='light'?'libClipL':'libClipN');   // クリップ=種別の色の枠と中身の小さな絵（assetThumbs が見えた時に描く）
    if(!item._stat.main) th.innerHTML=item.clipType==='light'?LIB_CLIP_LIGHT_ICO:LIB_CLIP_NOTES_ICO;   // 何も見えない物は種別アイコン
    else if(item._view.cv) th.appendChild(item._view.cv); }   // 読み直した時: 前に描いた絵をそのまま使う（一瞬消えない）
  else if(item.isMusic){ th.classList.add('libWave'); th.innerHTML=LIB_WAVE_ICO; }   // アートワーク無しの音楽ファイル=緑枠に波形
  else th.textContent=item.isImage?'🖼':'♪';   // 記録したライブラリの画像は見えた時に読む（libCovers）
  th.appendChild(Object.assign(document.createElement('div'),{className:'libMark'}));   // 保有データの色チップ
  const nm=document.createElement('div'); nm.className='libName'; nm.textContent=item.name; nm.title=item.name;
  el.append(th,nm);
  if(item.isClip){ el.appendChild(Object.assign(document.createElement('div'),{className:'libMeta'})); assetCardText(item); }
  renderLibMark(item);   // el に th を append した後（querySelectorが効くように）
  el.addEventListener('click',()=>{ for(const s of grid.querySelectorAll('.libItem.sel')) s.classList.remove('sel'); el.classList.add('sel'); });   // 選択ハイライト
  el.addEventListener('dragstart',ev=>{   // 絞り込み中は合う難易度（今開いている難易度と同名、無ければ一番難しい物）を入れる（libView.pickForCard）
    const so=document.getElementById('diff').selectedOptions[0];
    libDragStart(item,libView.pickForCard(item,so?so.textContent:''),el,ev); });
  el.addEventListener('dragend',()=>libDragEnd());
  el.addEventListener('contextmenu',ev=>{ ev.preventDefault(); libItemMenu(item,ev.clientX,ev.clientY); });
  lib.els.push(el);
  if(item.coverURL) lib.urls.push(item.coverURL);
  grid.appendChild(el);
  if((_libActiveCat&&lib!==_libActiveCat)||libFilter.active()) el.style.display='none';   // 並び・表示は次の libView.refresh で決まる（カタログ・検索・絞り込み・並べ替え）
  if(item.native) libCovers.observe(el,item);
  if(item.isClip&&item._stat.main) assetThumbs.observe(el);
  libView.refreshSoon();
}
const LIB_ALL_ICO='<svg viewBox="0 0 24 24" width="14" height="14" style="display:block"><rect x="4.5" y="4.5" width="15" height="15" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="1" fill="currentColor"/></svg>';   // 画像1の「All」＝四角＋中点
// アートワーク無しの音楽ファイル用: 緑枠＋波形（テーマ緑 #56ffc1）
const LIB_WAVE_ICO='<svg viewBox="0 0 48 48" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" style="display:block"><g fill="none" stroke="#56ffc1" stroke-width="2.4" stroke-linecap="round"><line x1="9" y1="21" x2="9" y2="27"/><line x1="14" y1="16" x2="14" y2="32"/><line x1="19" y1="12" x2="19" y2="36"/><line x1="24" y1="9" x2="24" y2="39"/><line x1="29" y1="14" x2="29" y2="34"/><line x1="34" y1="17" x2="34" y2="31"/><line x1="39" y1="20" x2="39" y2="28"/></g></svg>';
function libLabels(){ try{ return JSON.parse(localStorage.getItem('bsnm_libLabels')||'{}'); }catch(_){ return {}; } }   // フォルダの表示名（実フォルダ名→カスタム名）
// 表示名の鍵: 記録したライブラリは 'lib:'+id（同じ名前のフォルダが別の場所にあっても混ざらない）、ブラウザ版のフォルダは実フォルダ名（従来どおり）
function libKey(lib){ return lib.native?'lib:'+lib.id:(lib.dh?lib.dh.name:''); }
function libRawName(lib){ return lib.native?lib.name:(lib.dh?lib.dh.name:''); }
function libDisp(lib){ if(lib.asset) return t('lib.assets','アセット'); return libLabels()[libKey(lib)]||libRawName(lib); }
function setLibLabel(key,label,raw){ const m=libLabels(); if(label&&label!==(raw!=null?raw:key)) m[key]=label; else delete m[key]; localStorage.setItem('bsnm_libLabels',JSON.stringify(m)); }
/** 記録したライブラリの走査の進み具合だけを書き換える（カタログを作り直さない＝表示名の変更中の入力欄を壊さない） */
function libCatProgress(lib){
  const box=document.getElementById('libList'); if(!box) return;
  const c=[...box.children].find(x=>x._lib===lib); if(!c) return;
  let p=c.querySelector('.libCatProg');
  if(!lib.scanning){ if(p) p.remove(); return; }
  if(!p){ p=document.createElement('span'); p.className='libCatProg'; const del=c.querySelector('.libDel'); c.insertBefore(p,del||null); }
  const g=lib.progress||{done:0,total:0};
  p.textContent=g.total?`${g.done}/${g.total}`:'…';
  p.title=t('lib.scanningTip','読み込み中');
}
function renderLibList(){   // 左カタログ列（Blender風）: All＋各フォルダ。クリックでグリッドを絞り込み
  const box=document.getElementById('libList'); if(!box) return; box.innerHTML='';
  if(_libActiveCat&&!libDirs.includes(_libActiveCat)) _libActiveCat=null;
  const mkCat=(ico,name,lib)=>{ const c=document.createElement('div'); c.className='libCat'; c._lib=lib||null;
    c.innerHTML=`<span class="libCatIco">${ico}</span><span class="libCatName"></span>`;
    c.querySelector('.libCatName').textContent=name; c.title=name;
    if((_libActiveCat||null)===(lib||null)) c.classList.add('on');
    box.appendChild(c); return c; };
  const catAll=mkCat(LIB_ALL_ICO,'All',null);
  catAll.onclick=()=>{ _libActiveCat=null; updateLibCatSel(); applyLibFilter(); };   // 選択更新のみ（再構築しない＝ダブルクリック改名を壊さない）
  libDirs.forEach(lib=>{
    if(lib.asset){   // アセット=常時接続の固定カテゴリ（CustomLevelsの上・削除/改名なし）
      const c=mkCat('<span style="display:inline-block;width:14px;text-align:center;font-size:13px;color:#9a9aa2">›</span>', libDisp(lib), lib);   // 他フォルダと同じ「›」（緑キューブは分かりづらい・ヘルバ様指示）
      c.title=t('lib.assetsTip','アセット（常時接続: assetフォルダ）');
      c.onclick=(e)=>{ _libActiveCat=lib; updateLibCatSel(); applyLibFilter(); };
      c.addEventListener('contextmenu',ev=>{ ev.preventDefault();   // 受け取った .nlmclip を入れてすぐ使えるように（2026-12-17）
        showMenu(ev.clientX,ev.clientY,[[t('ctx.assetOpenDir','📁 フォルダを開く'),()=>openAssetFolder(null)],[t('ctx.libRescan','🔄 読み直す'),()=>libRescan(lib)]]); });
      return;
    }
    const c=mkCat('<span style="display:inline-block;width:14px;text-align:center;font-size:13px;color:#9a9aa2">›</span>', libDisp(lib), lib);   // フォルダ項目の左に「›」（ヘルバ様指示）
    if(lib.pending){ c.querySelector('.libCatIco').style.opacity=.4; c.title=libDisp(lib)+t('lib.reconnectTip','（クリックで再接続）'); }   // 未接続=フォルダを薄く
    const missing=lib.native&&lib.state==='missing';
    if(missing){ c.classList.add('missing'); c.querySelector('.libCatIco').style.opacity=.4; c.title=libDisp(lib)+t('lib.missingTip','（見つかりません。クリックで探し直す）'); }   // 記録したフォルダが無い（ドライブを外した等）
    c.querySelector('.libCatName').addEventListener('dblclick',ev=>{ ev.stopPropagation();   // ダブルクリックで表示名を変更
      const span=ev.currentTarget;
      const inp=document.createElement('input'); inp.type='text'; inp.value=libDisp(lib);
      inp.style.cssText='flex:1;min-width:0;background:#1d1d20;border:1px solid #8160e3;border-radius:3px;color:#fff;font:inherit;font-size:12px;padding:1px 5px;';
      span.replaceWith(inp); inp.focus(); inp.select();
      inp.addEventListener('click',e2=>e2.stopPropagation());
      inp.addEventListener('keydown',e2=>{ e2.stopPropagation();
        if(e2.key==='Enter'){ setLibLabel(libKey(lib),inp.value.trim(),libRawName(lib)); renderLibList(); }
        else if(e2.key==='Escape'){ renderLibList(); } });
      inp.addEventListener('blur',()=>{ setLibLabel(libKey(lib),inp.value.trim(),libRawName(lib)); renderLibList(); }); });
    const del=document.createElement('button'); del.className='libDel'; del.textContent='−';
    del.title=t('lib.removeTip','このフォルダをライブラリから外す');
    del.onclick=async(e)=>{ e.stopPropagation();
      const name=libDisp(lib);
      if(lib.native){   // 記録から外す（フォルダの中身には触れない）
        try{ const r=await libPost('remove',{id:lib.id}); if(!r||!r.ok){ showErr(tf('msg.libRemoveFail','ライブラリから外せませんでした: {err}',{err:libErrText(r&&r.error)})); return; } }
        catch(e2){ showErr(tf('msg.libRemoveFail','ライブラリから外せませんでした: {err}',{err:libErrText(e2.code)})); return; }
        setLibLabel(libKey(lib),'');
      }
      libDropLib(lib);
      renderLibList(); applyLibFilter(); saveLibDirs();
      stat(tf('msg.libRemoved','ライブラリから外しました: {name}',{name})); };
    c.appendChild(del);
    if(lib.native&&lib.scanning) libCatProgress(lib);   // 走査の進み具合（−の左）
    if(!lib.pending&&(lib.native||lib.dh)) c.addEventListener('contextmenu',ev=>{ ev.preventDefault();   // 右クリック「読み直す」
      showMenu(ev.clientX,ev.clientY,[[t('ctx.libRescan','🔄 読み直す'),()=>libRescan(lib)]]); });
    if(lib.pending){ c.onclick=async(e)=>{ if(e.target.closest('.libDel')) return;   // 未接続=クリックで再接続
        try{ if((await lib.dh.requestPermission({mode:'read'}))!=='granted') return; }catch(_){ return; }
        libDirs=libDirs.filter(l=>l!==lib); await scanLibrary(lib.dh); }; }
    else if(missing) c.onclick=(e)=>{ if(e.target.closest('.libDel')) return; libRescan(lib); };   // 見つからない＝クリックで探し直す
    else c.onclick=(e)=>{ if(e.target.closest('.libDel')) return; _libActiveCat=lib; updateLibCatSel(); applyLibFilter(); };   // 選択更新のみ（再構築しない）
  });
}
// ---- MEDIAドラッグの独自追従アイコン: ネイティブ画像は透明化し、これで表示。NLE(タイムライン)上に来たら隠してゴーストだけにする（ヘルバ様指定 2026-07-14） ----
const _emptyDragImg=Object.assign(new Image(),{src:'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'});   // 1x1透明GIF（起動時に先読み）
let _mediaDragIcon=null;
function _overNLE(x,y){ for(const cv of [ndcv,ovcv,document.getElementById('prcv')]){ if(!cv) continue;
  const r=cv.getBoundingClientRect(); if(x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom) return true; } return false; }
function startMediaDragIcon(el,x,y){ removeMediaDragIcon();
  const ic=el.cloneNode(true); ic.classList.add('libDragIcon');   // サムネイル(img/SVG/文字)ごと複製＝ネイティブ画像と同じ見た目
  { const a=el.querySelector('canvas'), b=ic.querySelector('canvas'); if(a&&b) b.getContext('2d').drawImage(a,0,0); }   // canvas は複製すると空＝写し直す（アセットの小さな絵）
  ic.style.cssText='position:fixed;margin:0;pointer-events:none;z-index:99999;opacity:.9;width:'+(el.offsetWidth||92)+'px;transform:translate(-50%,-50%);';   // 詳細表示の行は画面に無い小さなカードを渡す（幅0＝既定の大きさ）
  document.body.appendChild(ic); _mediaDragIcon=ic; moveMediaDragIcon(x,y); }
function moveMediaDragIcon(x,y){ if(!_mediaDragIcon) return;
  _mediaDragIcon.style.display=_overNLE(x,y)?'none':'';   // NLE上ではアイコンを隠す＝ゴーストだけ
  _mediaDragIcon.style.left=x+'px'; _mediaDragIcon.style.top=y+'px'; }
function removeMediaDragIcon(){ if(_mediaDragIcon){ _mediaDragIcon.remove(); _mediaDragIcon=null; } }
document.addEventListener('dragover',e=>{ if(_dragMedia&&_mediaDragIcon) moveMediaDragIcon(e.clientX,e.clientY); });   // ネイティブは座標を渡さない環境対策＝追従は自前で
ndcv.addEventListener('dragover',e=>{ if(_dragMedia){ e.preventDefault(); e.dataTransfer.dropEffect='copy';
  const r=ndcv.getBoundingClientRect(); _mediaGhostNd={sx:e.clientX-r.left,sy:e.clientY-r.top}; } });   // ゴーストクリップ追従
ndcv.addEventListener('dragleave',()=>{ _mediaGhostNd=null; });
ndcv.addEventListener('drop',e=>{
  if(!_dragMedia) return;
  e.preventDefault();
  const r=ndcv.getBoundingClientRect(), sx=e.clientX-r.left, sy=e.clientY-r.top;
  const [wx,wy]=ndFromScreen(sx,sy);
  const item=_dragMedia, pick=_dragPick; _dragMedia=null; _dragPick=null; _mediaGhostNd=null;
  if(item.isImage){ showErr(t('msg.imgToCover','画像はINFOのカバー画像ノードへドラッグしてください')); return; }   // 画像はカバー専用
  { const la=laneAtY(sy);
    addSongLine(item,wx,wy,{beat:Math.max(0,snapV(lXToBeat(sx))),lk:la.lk,track:la.gi,pick}); }   // ドロップ位置（拍・レーン種・レーン）に配置。pick＝入れる難易度
});
/** アセットのクリップを、置けない所（Music のレーン・INFO）へ落とした時の案内 */
function clipLaneMsg(item){ return item.clipType==='light'?t('msg.clipToLight','LIGHTクリップは LIGHT レーンへ'):t('msg.clipToNotes','NOTESクリップは NOTES レーンへ'); }
// Musicレーンへのドロップ = 音源をその位置に配置（譜面・曲情報は変更しない）
ovcv.addEventListener('dragover',e=>{ if(_dragMedia){ e.preventDefault(); e.dataTransfer.dropEffect='copy';
  const r=ovcv.getBoundingClientRect(); _mediaGhostOv=e.clientX-r.left; } });
ovcv.addEventListener('dragleave',()=>{ _mediaGhostOv=null; });
ovcv.addEventListener('drop',e=>{
  if(!_dragMedia) return;
  e.preventDefault();
  const r=ovcv.getBoundingClientRect(), sx=e.clientX-r.left;
  const item=_dragMedia; _dragMedia=null; _mediaGhostOv=null;
  if(item.isImage){ showErr(t('msg.imgToCover','画像はINFOのカバー画像ノードへドラッグしてください')); return; }   // 画像はカバー専用
  if(item.isClip){ showErr(clipLaneMsg(item)); return; }   // クリップはMusicレーン不可（ヘルバ様指定 2026-07-14）
  const w=tlWindow(cur), b=Math.max(0,snapV(w.b0+(sx-TLGUT)/(ovW-TLGUT)*w.span));
  loadSongFromItem(item,b);
});
// ライブラリの曲の音源だけをMusicレーンへ読み込む（配置拍=beat）。
// ask=false: 解析するかを聞くのは呼んだ側（曲データを読み込むは全部読んでから聞く）。戻り値＝新しく曲を取り込んだか（再接続・失敗は false）
async function loadSongFromItem(item,beat,ask=true){
  try{
    await ensureItemInfo(item);   // 記録したライブラリの曲: BPM・試聴区間を本物の Info.dat から
    const fh=await getSongFile(item);
    const f=await fh.getFile();
    const re=songReconnect(f.name);
    if(playing) pause();
    audioBuf=await actx.decodeAudioData(await f.arrayBuffer());
    songDur=audioBuf.duration;
    const inf=item.info||{};
    const bpm=+inf._beatsPerMinute;
    if(bpm>0){ infoBase=infoBase||{}; setBPMv(bpm); }   // カスタム曲=BPMを読み込み（infoBaseを用意して_beatsPerMinuteも保存）
    { const has=v=>v!=null&&v!=='';   // 試聴区間も自動取り込み（アクティブ書き出しの試聴ノードへ）
      if(has(inf._previewStartTime)||has(inf._previewDuration))
        setConnectedPrev(has(inf._previewStartTime)?+inf._previewStartTime:null,has(inf._previewDuration)?+inf._previewDuration:null); }
    if(infoBase) applyInfoChain();
    buildWaveData();
    document.getElementById('tbgTime').style.display='';
    songDeleted=false; ensureGraphIO();
    // 記録したライブラリの音源は実際のパスも持つ＝保存して開き直した時に exe 版がダイアログ無しで読む（tryAutoLoadSongNative）。
    // この起動の間は疑似ハンドル（/__lib/file）で読む。ブラウザで選んだフォルダの曲はパスが分からない（その起動の間だけ）
    const np=await libSongNativePath(item);
    if(songNode){ songNode.name=f.name; songNode.handle=fh; songNode.nativePath=np; }
    musicBeat=Math.max(0,beat); musicSegs=null; musicSelSet=new Set([0]); metaDirty=true;
    showOk(tf('msg.audioPlaced','音源を配置しました: {name}（拍 {beat}{bpm}）',{name:f.name,beat:musicBeat,bpm:bpm>0?`${t('word.midDot','・')}BPM ${BPM}`:''}));
    if(re) return false;
    if(ask) anaAfterLoad();
    return true;
  }catch(err){ showErr(tf('msg.loadAudioFail','音源の読込に失敗: {err}',{err})); return false; }
}
// INFO画面へのドロップ = 曲情報を「未接続のノード3枚」として配置（書き出しへは自分で繋ぐ=ヘルバ様指定）
async function dropInfoNodesFromItem(item,wx,wy){
  if(item.native){ await ensureItemInfo(item); if(!item.coverURL&&(item.isMusic||item.isImage)) await libCovers.now(item); }   // 記録したライブラリ: Info.dat・画像を今読む
  const info=item.info||{};
  if(item.isMusic||item.isImage){   // 音楽ファイル/画像ファイル=カバー画像ノードのみ（曲情報/設定は作らない・ヘルバ様指示）
    infoSnapshot(); _infoSnapSup=true;
    const cid=addSrcNode('cover',wx,wy);
    const hasArt=!!(item._coverBlob||item.coverURL);
    if(hasArt) infoGraph.nodes[cid].data.name=item.isImage?(item.fileName||item.name):(item.name||'artwork')+'.jpg';
    _infoSnapSup=false;
    _inSel=new Set([cid]); infoSelApply(); layoutInfoNodes(); metaDirty=true;
    if(hasArt){ try{
      if(item.isImage&&item.imgFh) _coverHandles[cid]=item.imgFh;   // 画像=実ファイルハンドルをそのまま（書き出し時に曲フォルダへコピー）
      else { const blob=item._coverBlob||await fetch(item.coverURL).then(r=>r.blob());
        _coverHandles[cid]=coverBlobHandle(infoGraph.nodes[cid].data.name,blob); }
      try{ await loadCoverPreview({id:'ig:'+cid,handle:_coverHandles[cid],name:infoGraph.nodes[cid].data.name}); }catch(_){}   // 先にデコードしてからカード更新＝サムネが即表示される
      refreshInfoCards(); }catch(e){} }
    showOk(item.isImage?tf('msg.coverPlaced','「{name}」をカバー画像として配置しました',{name:item.name})
      :hasArt?tf('msg.artworkPlaced','「{name}」のアートワークをカバー画像ノードとして配置しました',{name:item.name})
             :tf('msg.noArtwork','「{name}」にはアートワークがありません（空のカバー画像ノードを配置）',{name:item.name}));
    return;
  }
  infoSnapshot(); _infoSnapSup=true;   // ドロップ=曲情報＋カバー画像の2ノード生成（設定は廃止・ヘルバ様指示）
  const mid=addSrcNode('meta',wx,wy);
  Object.assign(infoGraph.nodes[mid].data,{name:info._songName||item.name||'',sub:info._songSubName||'',
    artist:info._songAuthorName||'',author:info._levelAuthorName||''});
  const cid=addSrcNode('cover',wx,wy+230);
  const hasArt=!!(item._coverBlob||item.coverURL);   // music アイテムの埋め込みアートワーク等（dirハンドル無し）
  if(info._coverImageFilename) infoGraph.nodes[cid].data.name=info._coverImageFilename;
  else if(hasArt) infoGraph.nodes[cid].data.name=(item.name||'artwork')+'.jpg';
  let pid=null;   // Info.datに試聴区間があれば試聴ノードも（未接続で）配置
  if(info._previewStartTime!=null&&info._previewStartTime!==''){ pid=addSrcNode('prev',wx,wy+460);
    Object.assign(infoGraph.nodes[pid].data,{start:Math.max(0,+info._previewStartTime||0),
      dur:(info._previewDuration!=null&&info._previewDuration!=='')?Math.max(0.5,+info._previewDuration):PREV_DEF.dur}); }
  _infoSnapSup=false;   // 抑制はawaitを跨がない（handle取得中のユーザー操作の履歴を飲み込まないため）
  _inSel=new Set([mid,cid,...(pid?[pid]:[])]); infoSelApply(); layoutInfoNodes(); metaDirty=true;   // 配置したノードは選択済み=そのままドラッグでまとめて動かせる
  if(info._coverImageFilename){
    try{ _coverHandles[cid]=await item.dir.getFileHandle(info._coverImageFilename); refreshInfoCards(); }catch(e){} }
  else if(hasArt){   // blob を疑似ハンドル({name,getFile})でカバーノードへ（_coverHandlesはランタイム専用なので安全）
    try{ const blob=item._coverBlob||await fetch(item.coverURL).then(r=>r.blob());
      _coverHandles[cid]=coverBlobHandle(infoGraph.nodes[cid].data.name,blob); refreshInfoCards(); }catch(e){} }
  showOk(tf('msg.infoPlaced','「{name}」の情報をノードとして配置しました（書き出しへは未接続）',{name:info._songName||item.name}));
}
{ const insp=document.getElementById('inspcol');
  let ghost=null;
  const worldXY=e=>infoWorldXY(e);   // 座標変換は本家に一本化
  const showGhost=(e)=>{   // ドロップ後のノード3枚配置を中身（曲情報・設定・カバー画像）ごとゴーストで見せる
    if(!ghost){ ghost=document.createElement('div');
      ghost.style.cssText='position:absolute;pointer-events:none;opacity:.62;z-index:60;';
      const info=(_dragMedia&&_dragMedia.info)||{};
      const esc=v=>String(v??'').replace(/&/g,'&amp;').replace(/</g,'&lt;');
      const row=(lb,v)=>v?`<div style="display:flex;gap:8px;color:#c8ccd4;font-size:10px;padding:2px 11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
        <span style="color:#8a8a92;flex:0 0 52px;">${lb}</span><span style="overflow:hidden;text-overflow:ellipsis;">${esc(v)}</span></div>`:'';
      const mk=(x,y,w,col,title,body)=>`<div style="position:absolute;left:${x}px;top:${y}px;width:${w}px;
        background:rgba(34,34,36,.92);border:1.6px dashed ${col};border-radius:8px;overflow:hidden;padding-bottom:8px;">
        <div style="background:${col}3c;color:#eee;font-size:10.5px;font-weight:700;padding:7px 11px;margin-bottom:5px;">${title}</div>${body}</div>`;
      const cover=(_dragMedia&&_dragMedia.coverURL)
        ?`<img src="${_dragMedia.coverURL}" style="width:calc(100% - 22px);height:auto;border-radius:6px;margin:0 11px;object-fit:contain;">`:'';
      const coverBody=cover+(info._coverImageFilename?row(TL('gh.file','ファイル'),info._coverImageFilename)
        :(_dragMedia&&_dragMedia.coverURL?row('　',TL('gh.artwork','（アートワーク）')):row('　',TL('gh.noImage','（画像なし）'))));
      ghost.innerHTML=(_dragMedia&&(_dragMedia.isMusic||_dragMedia.isImage))   // 音楽ファイル/画像=カバー画像のみ
        ? mk(0,0,280,INFO_NODE_DEFS.cover[1],TL('node.cover','カバー画像'),coverBody)
        : ( mk(0,0,280,INFO_NODE_DEFS.meta[1],TL('node.meta','曲情報'),   // カスタム曲=曲情報＋カバー画像（設定は廃止・ヘルバ様指示）
             row(TL('f.name','曲名'),info._songName||_dragMedia.name)+row(TL('f.sub','サブ'),info._songSubName)
             +row(TL('f.artist','アーティスト'),info._songAuthorName)+row(TL('f.author','制作者'),info._levelAuthorName))
          +mk(0,230,280,INFO_NODE_DEFS.cover[1],TL('node.cover','カバー画像'),coverBody)
          +((info._previewStartTime!=null&&info._previewStartTime!=='')   // 試聴区間があれば試聴ノードも配置される
            ?mk(0,460,280,INFO_NODE_DEFS.prev[1],TL('node.prev','試聴'),
              row(TL('f.pvStart','開始'),(+info._previewStartTime).toFixed(2)+' '+t('ui.secUnit','秒'))
              +row(TL('f.pvDur','長さ'),((info._previewDuration!=null&&info._previewDuration!=='')?+info._previewDuration:PREV_DEF.dur).toFixed(2)+' '+t('ui.secUnit','秒'))):'') );
      document.getElementById('infoWorld').appendChild(ghost); }
    const w=worldXY(e); ghost.style.left=w.x+'px'; ghost.style.top=w.y+'px'; };
  const hideGhost=()=>{ if(ghost){ ghost.remove(); ghost=null; } };
  insp.addEventListener('dragover',e=>{ if(_dragMedia){ e.preventDefault(); e.dataTransfer.dropEffect='copy'; if(!_dragMedia.isClip) showGhost(e); } });
  insp.addEventListener('dragleave',hideGhost);
  insp.addEventListener('drop',e=>{ if(!_dragMedia) return; e.preventDefault(); hideGhost();
    const item=_dragMedia; _dragMedia=null; const w=worldXY(e);
    if(item.isClip){ showErr(clipLaneMsg(item)); return; }   // アセットのクリップに曲情報は無い（以前はクリップの名前の入った「曲情報」と空のカバー画像のノードを作っていた）
    dropInfoNodesFromItem(item,w.x,w.y); });
}
// ドラッグ開始時の先読み: 音源をデコードして波形ピークだけ抽出（Musicレーンのゴースト用。バッファは即破棄でメモリ節約）
async function prepareMediaWave(item){
  if(item.isClip||item.isImage) return;   // クリップ/画像は音源なし
  if(item._peaks||item._waveLoading) return; item._waveLoading=1;
  try{
    const fh=await getSongFile(item);
    const buf=await actx.decodeAudioData(await (await fh.getFile()).arrayBuffer());
    item._durSec=buf.duration;
    const ch=buf.getChannelData(0), N=ch.length, BINS=2048, pk=new Float32Array(BINS);
    const step=Math.max(1,(N/BINS)|0);
    for(let i=0;i<BINS;i++){ let m=0; const o=i*step, e2=Math.min(N,o+step);
      for(let j=o;j<e2;j+=4){ const a=Math.abs(ch[j]); if(a>m)m=a; }   // 4サンプル間引きで十分
      pk[i]=m; }
    item._peaks=pk;   // バッファ本体はここでスコープアウト→GC（保持しない）
  }catch(e){ console.warn('MEDIA波形の先読みに失敗',e); }
  item._waveLoading=0;
}
// ドラッグ開始時の先読み: 譜面（Hard優先）をフラグメント化してゴースト表示・ドロップの即配置に使う
// 入れる難易度の Info の項目。pick＝{char,diff}（詳細表示の行・絞り込み中のカード）。無ければ今開いている難易度と同名の Standard（無ければ最初のモード）
function libFindBm(item,pick,curDn){
  const sets=(item.info&&item.info._difficultyBeatmapSets)||[];
  if(pick){ const st=sets.find(s2=>s2._beatmapCharacteristicName===pick.char); return ((st&&st._difficultyBeatmaps)||[]).find(b2=>b2._difficulty===pick.diff)||null; }
  const std=sets.find(s2=>s2._beatmapCharacteristicName==='Standard')||sets[0];
  return ((std&&std._difficultyBeatmaps)||[]).find(b2=>b2._difficulty===curDn)||null;
}
// 1つの難易度の譜面を曲フォルダから読む（2026-10-27）。v4 の難易度はライトが別のファイル（Info の lightshowDataFilename）なので一緒に読む
//（v4 の Info から v2・v3 の難易度のファイルを指す譜面もある＝その時はライトは難易度のファイルの中）。cache＝全難易度で共有するライトショーを1回だけ読むための Map。
// → {dj（難易度の JSON）, frag（parseDiffFragment の形）, v4, lsFail（読めなかったライトショーの名前・無ければ ''）}
async function readBmFrag(item,bm,cache){
  const rd=async nm=>{ if(cache&&cache.has(nm)) return cache.get(nm);
    const j=JSON.parse(await (await item.dir.getFileHandle(nm)).getFile().then(f=>f.text())); if(cache) cache.set(nm,j); return j; };
  const dj=JSON.parse(await (await item.dir.getFileHandle(bm._beatmapFilename)).getFile().then(f=>f.text())), v4=isV4Dat(dj);
  let ls=null, lsFail='';
  if(v4&&bm._lightshowFilename){ try{ ls=await rd(bm._lightshowFilename); }catch(e){ lsFail=String(bm._lightshowFilename); console.warn('ライトショーの読込に失敗',e); } }
  const frag=parseDiffFragment(dj,ls); frag._lsFail=lsFail;
  return {dj, frag, v4, lsFail};
}
async function prepareMediaFrag(item,pick){   // 入れる難易度の譜面だけを先読み（無い曲は_noDiff=？ゴースト）。pick＝{char,diff}（無ければ今開いている難易度）
  if(item.isClip) return;   // クリップは読込済み(_fragは配列生成時にセット済み)
  if(item.isImage){ item._noDiff=1; return; }   // 画像=NLE/Musicレーンには置けない（カバー専用）→ _noDiffゴースト
  if(item._v4) await ensureItemInfo(item);   // v4: ライトショーのファイル名は本物の Info.dat にだけある（走査の結果には無い）
  const selOpt=document.getElementById('diff').selectedOptions[0];
  const curDn=selOpt?selOpt.textContent:'Hard';
  const key=pick?pick.char+'/'+pick.diff:'*/'+curDn;
  if(item._fragLoading) return;
  if(item._bmKey===key&&(item._frag||item._noDiff)) return;   // 同じ難易度で読み込み済み
  item._fragLoading=1; item._noDiff=0; item._frag=null;
  try{
    const bm=libFindBm(item,pick,curDn);
    item._bmDiff=curDn; item._bmKey=key;
    if(!bm){ item._noDiff=1; }
    else { item._frag=(await readBmFrag(item,bm)).frag;
      item._len=Math.max(4,Math.ceil((item._frag._max+1)/4)*4); }
  }catch(e){ console.warn('MEDIA先読みに失敗',e); }
  item._fragLoading=0;
}
// .dat を編集用フラグメント（Sheetのcontent形式）へ変換。V3は raw=元の値を保持（書き出しは raw を土台に標準の値で上書き＝
// 角度オフセット a・customData 等が残る。loadDiff と同じ）。V2は raw 無し（一括読込の難易度はV3で書き出すため、V2の項目名が混ざる）
const LIGHT_BOX_KEYS=['lightColorEventBoxGroups','lightRotationEventBoxGroups','lightTranslationEventBoxGroups','vfxEventBoxGroups'];
/** v4 の難易度のファイル（4.x。「いつ」の配列＋「何を」の *Data 配列に分けた形）か */
function isV4Dat(d){ return !!d&&typeof d==='object'&&(/^4/.test(String(d.version||''))||Array.isArray(d.colorNotesData)); }
// ls＝v4 のライトショーのファイル（Info.dat の lightshowDataFilename。v4 の難易度のファイルにはライトが無い）。v2・v3 の難易度では使わない（ライトは難易度のファイルの中）
function parseDiffFragment(d,ls=null){
  const v4=isV4Dat(d), v3=!v4&&('colorNotes' in d||!!String(d.version||'').match(/^3/));
  const out={notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:[]}; let mx=0;
  const M=b=>{ b=+b||0; if(b>mx)mx=b; return b; };
  // 省かれた項目・数でない値は既定の値で持つ（2026-10-27）。V3 には 0 の項目を書かない書き方（"x":0 等を省く）があり、以前は undefined のまま持って
  // 3D・編集で NaN になっていた。既定の値は BS Map Check（bsmap）の読み方と同じ＝0。ただしアークの mu・tmu、チェーンの sc・s、ライトの f は 1
  //（bsmap の既定。アークの mu・tmu とライトの f は書き出し・3D の今までの「無ければ 1」とも同じ）。ゲームと同じく、省いた譜面も元の値どおりに読む
  const N=(v,def=0)=>(typeof v==='number'&&Number.isFinite(v))?v:def;
  if(v4){ parseV4Into(d,ls,out,M,N); out._max=mx; return out; }
  if(v3){
    for(const n of d.colorNotes||[]) out.notes.push({kind:'note',beat:M(n.b),x:N(n.x),y:N(n.y),c:N(n.c),d:N(n.d),raw:n});
    for(const n of d.bombNotes||[]) out.bombs.push({kind:'bomb',beat:M(n.b),x:N(n.x),y:N(n.y),raw:n});
    for(const o of d.obstacles||[]) out.walls.push({kind:'wall',beat:M(o.b),x:N(o.x),y:N(o.y),dur:N(o.d),w:N(o.w),h:N(o.h),raw:o});
    for(const a of d.sliders||[]) out.arcs.push({kind:'arc',b:M(a.b),c:N(a.c),x:N(a.x),y:N(a.y),d:N(a.d),mu:N(a.mu,1),tb:M(a.tb),tx:N(a.tx),ty:N(a.ty),tc:N(a.tc),tmu:N(a.tmu,1),m:N(a.m),raw:a});
    for(const c of d.burstSliders||[]) out.chains.push({kind:'chain',b:M(c.b),c:N(c.c),x:N(c.x),y:N(c.y),d:N(c.d),tb:M(c.tb),tx:N(c.tx),ty:N(c.ty),sc:chainScOk(c.sc)?c.sc:1,s:N(c.s,1),raw:c});
    absorbChainCompanionNotes(out.notes, out.chains);   // 実機.datのチェーン頭colorNoteはチェーンへ吸収（幽霊廃止・書き出し時に再合成）
    for(const e of d.basicBeatmapEvents||[]) out.lights.push({beat:M(e.b),et:N(e.et),i:N(e.i),f:N(e.f,1),raw:e});
    // 色のブースト（colorBoostBeatmapEvents の b・o＝オン/オフ・2026-10-27）。NLM の中では V2・v4 と同じ種類 5 のライト（i＝オン 1／オフ 0）で持ち、
    // 書き出しで colorBoostBeatmapEvents へ戻す（buildDiffJsonFor）。以前は読まず、読み込んで書き出すと消えていた。o を省いた物はオフ（bsmap の既定と同じ）。
    // raw は元の値（customData 等を書き出しに残す。o は書き出しで i から書き直す）
    let nBoost=0;
    if(Array.isArray(d.colorBoostBeatmapEvents)) for(const e of d.colorBoostBeatmapEvents){ if(!e||typeof e!=='object') continue;
      out.lights.push({beat:M(e.b),et:5,i:(e.o===true||e.o===1)?1:0,f:1,raw:e}); nBoost++; }
    if(nBoost) out.lights.sort((a,b)=>a.beat-b.beat);   // 基本のライトとブーストを拍の順に（同じ拍は読んだ順のまま＝安定な並べ替え）
  } else {
    for(const n of d._notes||[]){
      if(n._type===3) out.bombs.push({kind:'bomb',beat:M(n._time),x:N(n._lineIndex),y:N(n._lineLayer),raw:null});
      else if(n._type===0||n._type===1) out.notes.push({kind:'note',beat:M(n._time),x:N(n._lineIndex),y:N(n._lineLayer),c:n._type,d:N(n._cutDirection),raw:null}); }
    for(const o of d._obstacles||[]) out.walls.push({kind:'wall',beat:M(o._time),x:N(o._lineIndex),y:o._type===1?2:0,dur:N(o._duration),w:N(o._width),h:o._type===1?3:5,raw:null});
    for(const e of d._events||[]){ if(e._type===100) continue;   // type 100＝BPM変化（テンポパートとして読む・tempoPartsFromDat）
      out.lights.push({beat:M(e._time),et:N(e._type),i:N(e._value),f:1,raw:null}); }
  }
  // ライトボックス（V3 の lightColor/lightRotation/lightTranslation/vfx の EventBoxGroups）のグループの数（2026-10-27）。NLM は読まない（書き出しで消える）ので、
  // 数だけ持って読み込んだ時に知らせ、譜面チェックの BL評価リストのライトの判定（R10.A・R7.B）を対象外にする（クリップの srcLbx → collectMapCheckInput の srcLightBoxes）
  let lbx=0;
  if(v3) for(const k of LIGHT_BOX_KEYS) if(Array.isArray(d[k])) lbx+=d[k].length;
  out._lbx=lbx;
  out._max=mx; return out;
}
// v4 の難易度（4.x）とライトショーを、parseDiffFragment の形へ（2026-10-27）。v4 は「いつ」（colorNotes の b・r＝回転のレーン・i＝中身の番号）と
// 「何を」（colorNotesData の x・y・c・d・a）に分けて同じ中身を使い回す。アークの頭・尾（hi・ti）とチェーンの頭（i）も colorNotesData を指し、
// アークの形（m・tm・a）は arcsData（ai）、チェーンの尾・分割数・詰め具合（tx・ty・c・s）は chainsData（ci）。項目の意味は BSMG Wiki の v4 の頁と
// bsmap（MIT）の読み方: 番号を省いた物は 0 番、「何を」の配列ごと省いて番号も無い物は中身が全部既定の値。番号が指す物が無い物は読まない（数えて知らせる）。
// 省いた項目の既定の値は V3 と同じ（N）。回転のレーン（r・hr・tr）は Standard では使わない（読まない）。
// NJS の変化（njsEvents＋njsEventData: b・p＝前の値を使う・e＝イージング・d＝基本の NJS との差）は NLM では編集できないので、[拍,p,e,d] の並びで持つだけ
// （読み込んだノーツのクリップの srcNjs → 譜面チェックの入力の njsEvents/njsEventData。書き出す .dat には入れない）。
// ライト: 基本のライト（basicEvents＋basicEventsData の t・i・f）と色のブースト（colorBoostEvents＋colorBoostEventsData の b＝オン/オフ。NLM の中では
// V2 と同じ種類 5 のライト）。ライトボックス（eventBoxGroups）は読まず、グループの数だけ持つ（V3 の4種類の EventBoxGroups の合計と同じ扱い＝_lbx）
function parseV4Into(d,ls,out,M,N){
  const A=(o,k)=>(o&&Array.isArray(o[k]))?o[k]:[];
  let bad=0;
  // 「何を」の中身: 番号 i（省いたら 0）。配列が無く番号も無い物は {}（全部既定の値）。指す物が無い・形が違う物は null（読まない）
  const at=(o,k,i)=>{ const arr=o&&o[k];
    if(arr===undefined&&i===undefined) return {};
    if(!Array.isArray(arr)) return null;
    const n=i===undefined?0:i;
    return (Number.isInteger(n)&&n>=0&&n<arr.length&&arr[n]&&typeof arr[n]==='object')?arr[n]:null; };
  const cd=x=>(x&&x.customData&&typeof x.customData==='object'&&!Array.isArray(x.customData))?{customData:x.customData}:null;   // Chroma 等の customData は V3 と同じく raw に残す（書き出しの土台）
  const each=(o,k,fn)=>{ for(const e of A(o,k)){ if(!e||typeof e!=='object'){ bad++; continue; } if(fn(e)===false) bad++; } };
  each(d,'colorNotes',o=>{ const q=at(d,'colorNotesData',o.i); if(!q) return false;
    const b=M(o.b), x=N(q.x), y=N(q.y), c=N(q.c), dd=N(q.d);
    out.notes.push({kind:'note',beat:b,x,y,c,d:dd,raw:{b,x,y,c,d:dd,a:N(q.a),...cd(q)}}); });
  each(d,'bombNotes',o=>{ const q=at(d,'bombNotesData',o.i); if(!q) return false;
    const b=M(o.b), x=N(q.x), y=N(q.y);
    out.bombs.push({kind:'bomb',beat:b,x,y,raw:{b,x,y,...cd(q)}}); });
  each(d,'obstacles',o=>{ const q=at(d,'obstaclesData',o.i); if(!q) return false;
    const b=M(o.b), x=N(q.x), y=N(q.y), du=N(q.d), w=N(q.w), h=N(q.h);
    out.walls.push({kind:'wall',beat:b,x,y,dur:du,w,h,raw:{b,x,y,d:du,w,h,...cd(q)}}); });
  each(d,'arcs',o=>{ const q=at(d,'arcsData',o.ai), h=at(d,'colorNotesData',o.hi), tl=at(d,'colorNotesData',o.ti); if(!q||!h||!tl) return false;
    const a={b:M(o.hb),c:N(h.c),x:N(h.x),y:N(h.y),d:N(h.d),mu:N(q.m,1),tb:M(o.tb),tx:N(tl.x),ty:N(tl.y),tc:N(tl.d),tmu:N(q.tm,1),m:N(q.a)};
    out.arcs.push({kind:'arc',...a,raw:{...a,...cd(q)}}); });
  each(d,'chains',o=>{ const h=at(d,'colorNotesData',o.i), q=at(d,'chainsData',o.ci); if(!h||!q) return false;
    const c={b:M(o.hb),c:N(h.c),x:N(h.x),y:N(h.y),d:N(h.d),tb:M(o.tb),tx:N(q.tx),ty:N(q.ty),sc:chainScOk(q.c)?q.c:1,s:N(q.s,1)};
    out.chains.push({kind:'chain',...c,raw:{...c,...cd(q)}}); });
  absorbChainCompanionNotes(out.notes,out.chains);   // チェーンの頭の colorNote はチェーンへ（V3 と同じ）
  const njs=[];
  each(d,'njsEvents',o=>{ const q=at(d,'njsEventData',o.i); if(!q) return false;
    const b=N(o.b), e=Number.isInteger(q.e)?q.e:0;
    njs.push([b,q.p?1:0,e,N(q.d)]); });
  njs.sort((a,b)=>a[0]-b[0]);
  out._njs=njs;
  let lbx=0;
  if(ls&&typeof ls==='object'){
    each(ls,'basicEvents',o=>{ const q=at(ls,'basicEventsData',o.i); if(!q) return false;
      const b=M(o.b), et=N(q.t), i=N(q.i), f=N(q.f,1);
      out.lights.push({beat:b,et,i,f,raw:{b,et,i,f,...cd(q)}}); });
    each(ls,'colorBoostEvents',o=>{ const q=at(ls,'colorBoostEventsData',o.i); if(!q) return false;
      const b=M(o.b), i=q.b?1:0;
      out.lights.push({beat:b,et:5,i,f:1,raw:{b,et:5,i,f:1}}); });
    lbx=A(ls,'eventBoxGroups').length;
  }
  out.lights.sort((a,b)=>a.beat-b.beat);
  out._lbx=lbx; out._v4bad=bad;
}
/** 難易度のクリップ（secs）が持つ、元の譜面のライトボックスのグループの数（読み込んだ時に作ったクリップの srcLbx。分割・コピーで同じ数が増えても数えすぎないよう一番大きい物） */
function srcLbxOf(secs){ let n=0;
  for(const s of secs||[]){ if(!s||s.kind==='null') continue; const v=s.srcLbx; if(Number.isInteger(v)&&v>0&&v>n) n=v; }
  return n; }
/** 難易度のクリップが持つ、元の v4 の譜面の NJS の変化（読み込んだノーツのクリップの srcNjs＝[[拍,p,e,d],…]・2026-10-27）。NLM では編集できず、書き出す .dat には
 * 入れない（v3 に無い）。譜面チェックの入力にだけ渡す（collectMapCheckInput）。拍は曲の拍のまま（テンポと同じく曲の時間に付く物＝クリップを動かしても動かない）。
 * 分割・コピーで同じ物が増えても1つだけ（一番多い物）。無ければ null */
function srcNjsOf(secs){ let best=null;
  for(const s of secs||[]){ if(!s||s.kind==='null') continue; const v=s.srcNjs; if(Array.isArray(v)&&v.length&&(!best||v.length>best.length)) best=v; }
  return best; }
/** 書き出しの知らせに添える「元の譜面にあったが書き出さない物」（ライトボックス・v4 の NJS の変化。書き出す難易度ごと）。無ければ '' */
function exportLostNote(diffFiles){
  const ls=[];
  for(const d of diffFiles||[]){ const st=projDiffs[d.name.toLowerCase()], secs=st&&st.sections, lb=srcLbxOf(secs), nj=srcNjsOf(secs), p=[];
    if(lb) p.push(tf('msg.exportLostLbx','ライトボックス {n}グループ',{n:lb}));
    if(nj) p.push(tf('msg.exportLostNjs','NJSの変化 {n}回',{n:nj.length}));
    if(p.length) ls.push(dispDiff(d.dnm)+': '+p.join(t('word.listSep','・'))); }
  return ls.length?tf('msg.exportLost','　※元の譜面にあった物のうち、NLMで扱えない物は書き出していません（{list}）',{list:ls.join(' / ')}):'';
}
/** 難易度の名前（Info.dat の _difficultyLabel・v4 は customData.difficultyLabel を infoToV2 が写す）。ファイル由来なので文字列として確かめる（使う所は textContent・照合だけ）。無ければ '' */
function bmDiffLabel(bm){ const cd=bm&&bm._customData, v=cd&&typeof cd==='object'?cd._difficultyLabel:null;
  if(typeof v!=='string') return ''; const s=v.replace(/[\u0000-\u001F\u007F\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF]/g,'').trim();
  return s.length<=80?s:''; }
function srcLabelOk(v){ return typeof v==='string'&&v.length>0&&v.length<=80&&!/[\u0000-\u001F\u007F]/.test(v); }
/** srcNjs の形を確かめる（ファイル由来。[拍,p(0/1),e(整数),d] の並び・数が多すぎない） */
function srcNjsOk(v){
  return Array.isArray(v)&&v.length>0&&v.length<=100000&&v.every(e=>Array.isArray(e)&&e.length===4&&e.every(x=>typeof x==='number'&&Number.isFinite(x))
    &&Math.abs(e[0])<=1e7&&(e[1]===0||e[1]===1)&&Number.isInteger(e[2])&&e[2]>=-1&&e[2]<=1000&&Math.abs(e[3])<=1e6); }
// MEDIA→NLE: 譜面（ノーツ/ライト）をクリップとして配置。プルダウンにある全難易度ぶんを一括読込
// （現在の難易度=ライブ配置、他の難易度=退避データ(projDiffs)へ同じ位置・同じ色で配置。音源=Musicレーン、曲情報=INFO画面）
// アセットのファイル（.nlmclip）の中身を、NLM が使う形だけにして返す（2026-12-17。人から受け取る・手で直したファイルの中身は信用しない）。
// 項目は保存（_ENC）と同じ物と raw（標準外の項目）だけ。数でない値は .dat を読む時（parseDiffFragment）と同じく 0、書き出し・3D が「無ければ既定の値」で扱う
// 項目（_ASSET_OPT）は無しにする。以前はそのまま置いていて、拍が文字だと別の拍に書き出され、アークの尾の拍が文字だと保存したプロジェクトが開けなくなった
const _ASSET_OPT={arcs:['mu','tc','tmu','m'],chains:['sc','s'],lights:['i','f']}, ASSET_SC_MAX=1000;   // ASSET_SC_MAX＝チェーンの分割数の上限（桁外れの数だと3Dを作る所で固まる。画面で変えられるのは50まで）
/** ファイル由来のチェーンの分割数 sc が使える値か。アセット（assetContentOf）・.dat（parseDiffFragment・parseV4Into）・.nlmf（decArr）で同じ決まり＝使えない値は「省いた」のと同じに扱う
 *  （10 万で開くのに 6 秒・100 万で 1 分たっても戻らなかった・2026-12-17） */
function chainScOk(v){ return Number.isFinite(v)&&v<=ASSET_SC_MAX; }
function assetContentOf(c){
  const out={}; if(!c||typeof c!=='object') c={};
  for(const k of _CKEYS){ const d=_ENC[k], opt=_ASSET_OPT[k]||[];
    out[k]=(Array.isArray(c[k])?c[k]:[]).filter(o=>o&&typeof o==='object'&&!Array.isArray(o)).map(o=>{
      const it={}; if(d.k) it.kind=d.k;
      for(const f of d.f){ const v=o[f];
        if(f==='sc'?chainScOk(v):Number.isFinite(v)) it[f]=v; else if(!opt.includes(f)) it[f]=0; }
      it.raw=(o.raw&&typeof o.raw==='object'&&!Array.isArray(o.raw))?o.raw:null;
      return it; }); }
  return out; }
// アセットクリップ内容 → 先読みフラグメント（ゴースト/配置用）。_max も算出
function fragFromContent(c){
  c=c||{}; const arrs=['notes','bombs','walls','arcs','chains','lights'];
  const out={}; let mx=0;
  for(const k of arrs){ out[k]=(c[k]||[]).map(o=>({...o}));
    for(const o of out[k]){ const b=(o.beat??o.b??0); if(b>mx)mx=b; const tb=(o.tb??0); if(tb>mx)mx=tb; } }
  out._max=mx; return out;
}
// アセットクリップをNLEへ配置（全レベル共通＝難易度に依存しない。種別レーンへ）
function placeClipLine(item,place){
  const lk=item.clipType==='light'?'l':'n';
  if(place&&place.lk&&place.lk!==lk){ showErr(tf('msg.clipToLane','{tok}クリップは{tok}レーンへドラッグしてください',{tok:lk==='n'?'NOTES':'LIGHT'})); return; }
  const cp=a=>(a||[]).map(o=>({...o})); const c=item.content||{};
  const content=lk==='n'
    ?{notes:cp(c.notes),bombs:cp(c.bombs),walls:cp(c.walls),arcs:cp(c.arcs),chains:cp(c.chains),lights:[]}
    :{notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:cp(c.lights)};
  const cnt=lk==='n'?(content.notes.length+content.bombs.length+content.walls.length+content.arcs.length+content.chains.length):content.lights.length;
  if(!cnt){ showErr('このクリップは空です'); return; }
  const len=item._len||8;   // 保存した長さのまま。以前は4拍単位に切り上げていて、右端をトリムして隠した物が出てきた・短い部品を続けて並べられなかった（2026-12-17）
  const beat=Math.max(0,place?place.beat:snapV(cur));
  const at=assetDropLane(beat,len,lk,place?place.track:laneCountOf(lk)-1), tr=at?at.tr:-1;   // 落としたレーンから（置く前の絵と同じ関数）
  if(tr<0){ showErr(tf('msg.laneFull','この位置は{grp}レーンが全て埋まっています',{grp:lk==='n'?t('word.notes','ノーツ'):t('word.light','ライト')})); return; }
  if(at.add){ flushFlatEdits(); snapshot('diffs'); laneAdd(lk); } else snapshot('node');   // レーンを足すと全難易度のクリップがずれる＝'diffs'（mediaDropTrack と同じ）
  edgesInited=true;
  const sec={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat,track:tr,lk,col:pickStripCol(),
    label:item.name,len,kind:'sheet',content};
  sections.push(sec); relinkDiffEdges(); layerSel=new Set([sec.id]);
  compileLayersToFlat(); metaDirty=true; laneReveal(lk,tr);
  showOk(tf('msg.assetClipPlaced','アセットクリップ「{name}」を配置しました（{lane}・拍 {beat}）',{name:item.name,lane:laneLabel(lk,tr),beat}));
}
async function addSongLine(item,wx,wy,place){   // place={beat,lk,track,pick}: ドロップ位置。今開いている難易度へ、1つの難易度のノーツ/ライトだけ読み込む（他難易度には一切入れない）
  if(item.isClip){ placeClipLine(item,place); return; }
  if(item.isMusic){ showErr('音楽ファイルには譜面がありません（Musicレーンへドラッグすると音源を配置できます）'); return; }
  if(item._v4) await ensureItemInfo(item);   // v4: ライトショーのファイル名は本物の Info.dat にだけある（走査の結果には無い）
  const info=item.info||{};
  const selOpt=document.getElementById('diff').selectedOptions[0];
  const curDn=selOpt?selOpt.textContent:'';
  const pick=(place&&place.pick)||null;   // 詳細表示の行＝その行の難易度（別の難易度・別のモードも可）。無ければ今開いている難易度と同名の Standard
  const srcDn=pick?pick.diff:curDn, dl=pick?libDiffLabel(pick.diff,pick.char):dispDiff(curDn);
  const bm=libFindBm(item,pick,curDn);
  if(!bm){ showErr(tf('msg.noDiffChart','この曲に {diff} の譜面は含まれていません',{diff:dl})); return; }
  const key=pick?pick.char+'/'+pick.diff:'*/'+curDn;
  let frag;
  try{
    frag=(item._bmKey===key&&item._frag)?item._frag   // dragstart/dragoverの先読みを再利用
      :(await readBmFrag(item,bm)).frag;
  }catch(err){ showErr(tf('msg.chartLoadFail','譜面の読込に失敗: {err}',{err})); return; }
  const lk=(place&&place.lk)==='l'?'l':'n';
  if(lk==='l'&&frag._lsFail){ showErr(tf('msg.v4LightshowFail','ライトのファイル（{name}）を読めませんでした',{name:frag._lsFail})); return; }
  const cp=a=>(a||[]).map(o=>({...o}));
  const content=lk==='n'
    ?{notes:cp(frag.notes),bombs:cp(frag.bombs),walls:cp(frag.walls),arcs:cp(frag.arcs),chains:cp(frag.chains),lights:[]}
    :{notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:cp(frag.lights)};
  const cnt=lk==='n'?(content.notes.length+content.bombs.length+content.walls.length+content.arcs.length+content.chains.length):content.lights.length;
  if(!cnt){ showErr(tf('msg.chartNoContent','この譜面（{diff}）に{kind}がありません',{diff:dl,kind:lk==='n'?t('word.notes','ノーツ'):t('word.lighting','ライティング')})); return; }
  const len=Math.max(4,Math.ceil((frag._max+1)/4)*4);
  const beat=Math.max(0,place?place.beat:snapV(cur));
  const tr=mediaDropTrack(beat,len,lk);   // 一番下から空きを探す。全部埋まっていれば一番上にレーンを足す（履歴もここで積む）
  if(tr<0){ showErr(tf('msg.laneFullNoStack','この位置は{grp}レーンが全て埋まっています（重ねて配置はできません）',{grp:lk==='n'?t('word.notes','ノーツ'):t('word.light','ライト')})); return; }
  // 置き場所が決まってから NJS の取得（以前は先に行い、置けなかった時も NJS が書き換わり空振りの Undo が残った）
  if(lk==='n'){ const k=(curDn+'Standard.dat').toLowerCase();   // ★ノーツ譜面を持ってきた時だけ、その難易度のNJS/オフセットを取得（ライト配置では一切変更しない）
    njsCfg[k]={ njs:(+bm._noteJumpMovementSpeed>0)?+bm._noteJumpMovementSpeed:(_DIFF_NJS[srcDn]||16), offset:+bm._noteJumpStartBeatOffset||0 };   // 別の難易度を入れた時は、その難易度の NJS（その速さで作られた譜面のため）
    metaDirty=true; if(typeof refreshMusicHdr==='function') refreshMusicHdr(); }
  edgesInited=true;                                       // 自動直列配線をここからの追加に走らせない
  const lbx=lk==='l'&&frag._lbx>0?frag._lbx:0;   // ライトを持ってきた時: 元の譜面のライトボックスの数（曲データを読み込むと同じく、クリップに持たせて知らせる）
  // ノーツを持ってきた時: 元の v4 の譜面の NJS の変化（曲データを読み込むと同じく、ノーツのクリップに持たせる）。置いた拍だけずらした曲の拍で持つ
  const njsEv=lk==='n'&&frag._njs&&frag._njs.length?frag._njs.map(e=>[e[0]+beat,e[1],e[2],e[3]]):null;
  const sec={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat,track:tr,lk,col:pickStripCol(),
    label:info._songName||item.name,len,kind:'sheet',content,...(lbx?{srcLbx:lbx}:{}),...(njsEv?{srcNjs:njsEv}:{})};
  sections.push(sec); relinkDiffEdges(); layerSel=new Set([sec.id]);
  lineSrc.set(sec.id,{dir:item.dir,info,sheetId:sec.id,cur:''});
  compileLayersToFlat(); metaDirty=true;
  showOk(tf('msg.chartPlaced','「{name}」の{kind}を配置しました: {diff}（{lane}・拍 {beat}）',{name:info._songName||item.name,kind:lk==='n'?t('word.notes','ノーツ'):t('word.lighting','ライティング'),diff:dl,lane:laneLabel(lk,tr),beat})
    +(pick&&pick.filtered?t('msg.chartPickFiltered','　※フィルターに合う難易度から選びました'):'')
    +(lbx?tf('msg.bulkSongLightBoxes','　※この譜面のライトボックス（{n}グループ）はNLMでは読めず、書き出すと消えます。BL評価リストのライトの判定（R10.A・R7.B）は対象外になります',{n:lbx}):'')
    +(njsEv?tf('msg.bulkSongNjsEvents','　※NJSの変化（{list}）はNLMでは編集できず、書き出すと消えます（譜面チェックの判定には使います）',{list:tf('msg.bulkSongNjsCount','{diff} {n}回',{diff:dl,n:njsEv.length})}):'')
    +(frag._v4bad?tf('msg.bulkSongV4Bad','　※v4 の譜面のうち、中身の番号が合わない物（{n}個）は読み込んでいません',{n:frag._v4bad}):''));
}
// MEDIA の譜面のドロップ（addSongLine。アセットは下の assetDropLane）の行き先のレーン: 一番数字の低いトラック(Notes1/Light1=一番下)から空きを探す（重なる分だけ上へ・
// ドロップしたレーンには縛られない）。全部埋まっていれば一番上にレーンを足して track0（3Dで置く時の clipSlotAt と同じ。レーンの既定が1本になったため、
// 重ねて入れるたびに断らない・2026-10-20）。履歴もここで積む: レーンを足す時は全難易度のクリップがずれる＝'diffs'、足さない時は 'node'。
// -1＝上限で足せない（何も変えず履歴も積まない）
function mediaDropTrack(beat,len,lk){
  let tr=laneCountOf(lk)-1;
  while(tr>=0&&laneOverlaps(beat,len,lk,tr)) tr--;
  if(tr>=0){ snapshot('node'); return tr; }
  if(laneCountOf(lk)>=LANE_MAX) return -1;
  flushFlatEdits(); snapshot('diffs'); laneAdd(lk); return 0; }
/** アセットのクリップが入るレーン（利用者の決定・2026-12-17）。置く前の絵（drawLayers）と置く所（placeClipLine）の両方がこれで決める＝必ず同じ所に入る。
 * 落としたレーン from のその範囲が空いていればそこ・埋まっていれば上へ探して一番近い空き・無ければ一番上にレーンを足す（{tr:0,add:true}）。
 * レーンの上限で足せない時だけ、下へ探す。どこも埋まっていれば null。MEDIA の譜面（mediaDropTrack＝一番下の空きから）とは違う決まり */
function assetDropLane(beat,len,lk,from){
  const n=laneCountOf(lk), f=Math.max(0,Math.min(n-1,from)), ok=tr=>!laneOverlaps(beat,len,lk,tr);
  for(let tr=f;tr>=0;tr--) if(ok(tr)) return {tr,add:false};
  if(n<LANE_MAX) return {tr:0,add:true};
  for(let tr=f+1;tr<n;tr++) if(ok(tr)) return {tr,add:false};
  return null; }
let _assetGhost=null;   // アセットの置く前の絵（最後の描画の時点・検証用）: {lk,beat,track（入るレーン）,y（描いた上端）,add（足す）,from（マウスのレーン）,edge（窓の外の時の案内）}
/** 置いたレーンがグループの表示窓に半分も見えていなければ、見える所までスクロールする（置いた物を見失わない） */
function laneReveal(lk,tr){ const h=laneHt(lk), y=tr*h, v=laneVP(lk), c=scrOf(lk);
  if(Math.min(y+h,c+v)-Math.max(y,c)>=Math.min(h,v)/2) return;
  setScr(lk,y<c?y:y+h-v); }
// 任意のsections配列に対する空きトラック探索（projDiffsの非アクティブ難易度はlaneCountOf/laneOverlapsが使えないため専用実装）
function firstFreeTrackIn(secArr,lk,beat,len,maxTracks){
  for(let tr=0;tr<maxTracks;tr++){
    let ok=true;
    for(const s of secArr){ if(s.lk!==lk||s.track!==tr||s.kind==='null') continue;
      const sb=s.beat||0, se=sb+(s.len||4);
      if(beat<se&&sb<beat+len){ ok=false; break; } }
    if(ok) return tr;
  }
  return -1;
}
// MEDIA右クリック「曲データを読み込む」: 音源/BPM/プレビュー/曲情報&カバー/全難易度のNJS・オフセット・譜面を一括取得。
// 既存の個別取得（addSongLine=現難易度のみ／loadSongFromItem=BPM・プレビューのみ）を統合し「曲を1回持ってくれば全部揃う」を実現（ヘルバ様指定）。
// 曲情報/カバーノードは既存仕様通り書き出しへは未接続のまま生成（手動配線・ヘルバ様指示は維持）。
async function bulkLoadSongData(item){
  if(item.isClip||item.isImage||item.isMusic){ showErr(t('msg.bulkSongBadItem','曲データの読込対象はCustomLevelsの曲のみです')); return; }
  await ensureItemInfo(item);   // 記録したライブラリの曲: 本物の Info.dat（試聴区間など。v4 はライトショー・AudioData のファイル名も）
  const info=item.info||{};
  let newSong=false;   // 音源を新しく取り込んだ＝全部読み込んだ後に「曲を解析しますか？」（途中で聞くとテンポパートの取り込みの前の目盛りになる）
  let loadedOk=false;  // 譜面まで読み込めた（ライトがとても多い時の警告を出す）
  // 読み込み中の画面（2026-10-27・利用者の要望。以前は数秒〜数分、画面が固まって止まったように見えた）。区切りごとに busyPaint で一度描かせる
  //（クリップを置く途中では返さない＝半端な状態を描かせない）。重い所は読み込んだ後の NLE の描画だった（drawLayers の Boost の表・重複の枠の上限で直した）
  const busy=busyDialog(tf('busy.bulkTitle','「{name}」を読み込んでいます',{name:info._songName||item.name}));
  try{
    const hasMusic=!!audioBuf&&!songDeleted;    // 既に音源が入っている＝Music(音源・BPM・プレビュー)は上書きせず読み込まない（ヘルバ様指定）
    if(!hasMusic){ busy.set(t('busy.bulkMusic','音源を読み込み中…'),0.03); await busyPaint(); }
    if(!hasMusic) newSong=await loadSongFromItem(item,0,false);   // 音源・BPM・プレビュー区間（既に音源がある時はスキップ）
    { const sp=infoFreeSpot();   // 曲情報＋カバー画像（＋試聴）ノード（未接続）。既存のノードと重ならない所へ
      await dropInfoNodesFromItem(item,sp.x,sp.y); }
    // 環境: 新しく曲を取り込んだ時（音源も読み込んだ）は、読み込んだ譜面の環境を書き出しへ引き継ぐ（接続中の設定ノード＝トップバーの環境と同じ値。
    // 2026-10-26 までは引き継がず、書き出し・譜面チェックが Default になって、ライトの種類の数え方（R10.A）・3Dの環境が元の譜面と違っていた）。
    // 音源が既にある時は今の環境のまま（音源・BPMと同じ）。Undo は曲情報のノードを足した時の履歴（dropInfoNodesFromItem）と一緒に戻る
    if(!hasMusic) setConnectedEnv(info._environmentName);
    const sets=info._difficultyBeatmapSets||[];
    const std=sets.find(s2=>s2._beatmapCharacteristicName==='Standard')||sets[0];
    const bms=(std&&std._difficultyBeatmaps)||[];
    // Standard 以外のモード（OneSaber・NoArrows・360Degree 等）は読み込まない（NLM は Standard の譜面だけを作る）。黙って捨てずに知らせる（2026-10-27）。
    // モードの名前はファイル由来（知らせは textContent）
    const modeNote=(()=>{ const ls=sets.filter(s2=>s2&&s2!==std&&Array.isArray(s2._difficultyBeatmaps)&&s2._difficultyBeatmaps.length)
        .map(s2=>tf('msg.bulkSongModeCount','{mode} {n}つ',{mode:String(s2._beatmapCharacteristicName||'?').slice(0,40),n:s2._difficultyBeatmaps.length}));
      return ls.length?tf('msg.bulkSongOtherModes','　※Standard 以外の難易度（{list}）は読み込んでいません',{list:ls.join(t('word.listSep','・'))}):''; })();
    if(!bms.length){ showOk(tf('msg.bulkSongNoChart','「{name}」に譜面が含まれていないため、曲情報のみ取り込みました',{name:info._songName||item.name})); return; }
    flushFlatEdits(); snapshot('diffs');   // 開いていない難易度にもクリップを作り、足りなければレーンも足す（全難易度のクリップがずれる）＝全難易度の履歴（以前は 'node' で、Undo で他の難易度に作ったクリップが残った）
    let placedDiffs=0, placedClips=0, curTouched=false;
    const otherTouched=new Set();   // クリップを足した、開いていない難易度
    const loaded=[];   // 先に全難易度を読む（テンポを決めてから置くため）
    let bi=0;
    // v4（2026-10-27）: テンポは全難易度で共通の AudioData.dat（v4 の難易度のファイルに BPM の変化は無い）。基準の BPM は Info.dat の audio.bpm。
    // v4 の Info から v2・v3 の難易度のファイルを指す譜面は、今までどおりそのファイルの BPM の変化を読む（ゲームもそのファイルの形で読む）
    const lsCache=new Map(), lsFail=new Set(); let tpV4=null, v4Drift=0, v4Bad=0, adFail='';
    const tpOfV4=async()=>{ if(tpV4) return tpV4;
      let ad=null; const nm=info._audioDataFilename||'';
      if(nm){ try{ ad=JSON.parse(await (await item.dir.getFileHandle(nm)).getFile().then(f2=>f2.text())); }catch(_){ adFail=nm; } }
      const r=tempoFromAudioData(ad,+info._beatsPerMinute>0?+info._beatsPerMinute:BPM); tpV4=r.tp; v4Drift=r.drift; return tpV4; };
    for(const bm of bms){
      const dnm=bm._difficulty; if(!dnm) continue;
      busy.set(tf('busy.bulkDiff','譜面を読み込み中… {diff}（{i}/{n}）',{diff:dispDiff(dnm),i:++bi,n:bms.length}),0.1+0.75*(bi-1)/bms.length); await busyPaint();
      const key=(dnm+'Standard.dat').toLowerCase();
      njsCfg[key]={ njs:(+bm._noteJumpMovementSpeed>0)?+bm._noteJumpMovementSpeed:(_DIFF_NJS[dnm]||16), offset:+bm._noteJumpStartBeatOffset||0 };
      let frag, dj, v4=false;
      try{ ({dj,frag,v4}=await readBmFrag(item,bm,lsCache)); }
      catch(_){ continue; }   // 譜面ファイル自体が読めなくてもNJS/オフセットは取得済みのまま次の難易度へ
      if(frag._lsFail) lsFail.add(frag._lsFail);
      if(v4) v4Bad+=frag._v4bad||0;
      loaded.push({dnm,key,frag,tp:v4?await tpOfV4():tempoPartsFromDat(dj,BPM),lbx:frag._lbx||0,env:bm._environmentName||'',label:bmDiffLabel(bm)});
    }
    // テンポ変化（V3 bpmEvents / V2 _BPMChanges・type 100）→テンポパート。NLMのテンポは全難易度共通。
    // 難易度ごとにBPM変化が違う譜面（2026-10-26。以前は最初に見つかった難易度の物を全部に当て、他の難易度は秒がずれた）は、
    // 一番多くの難易度が使うテンポ（同じ数なら難しい方）を全体のテンポにし、違う難易度の物は秒が同じになるよう拍を付け替える。
    // 音源も読み込んだ時はそのまま取り込む。音源が既にある時（音源・BPMは上書きしない＝ヘルバ様指定）は、
    // 同じ曲の譜面を持ってきた（取り込むべき）のか、別の曲の譜面を自分の曲へ持ってきた（取り込むと自分の曲のテンポが壊れる）のかを
    // アプリでは見分けられないので、利用者に尋ねる。取り込まない時は、後でテンポパートで足せるよう地点を知らせる（拍の付け替えもしない）
    const tpSig=tp=>JSON.stringify(tp.map(p=>[p.beat,p.bpm]));
    let tpG=null;
    { const cnt=new Map(); for(const L of loaded){ const s=tpSig(L.tp); cnt.set(s,(cnt.get(s)||0)+1); }
      let best=-1; for(const L of loaded){ const n=cnt.get(tpSig(L.tp)); if(n>=best){ best=n; tpG=L.tp; } } }   // 後ろ（難しい方）を優先
    tpG=tpG||[];
    let tempoNote='', take=false;
    if(tpG.length){
      const list=tpG.map(p=>tf('msg.tempoPoint','拍{beat}でBPM{bpm}',{beat:+p.beat.toFixed(3),bpm:p.bpm})).join(t('word.listSep','・'));
      take=!hasMusic;
      if(hasMusic){
        const srcBpm=+info._beatsPerMinute;
        busy.hide(true);   // 確認の画面の間は隠す（キーもその画面へ）
        take=await askYesNo(tf('dlg.tempoImport','読み込んだ譜面にはBPMの変化があります（{list}）。\n今のプロジェクトのテンポに取り込みますか？\n\n同じ曲の譜面なら「取り込む」、別の曲の譜面を自分の曲へ持ってきたなら「取り込まない」を選んでください。',{list})
          +(tempoParts.length?tf('dlg.tempoImportReplace','\n※取り込むと、今のテンポパート（{n}個）は置き換わります。',{n:tempoParts.length}):'')
          +(srcBpm>0&&Math.abs(srcBpm-BPM)>1e-9?tf('dlg.tempoImportBase','\n※基準のBPMは今のまま（今 {now}／読み込んだ譜面 {src}）。',{now:BPM,src:srcBpm}):''),
          t('dlg.tempoImportYes','取り込む'),t('dlg.tempoImportNo','取り込まない'));
        busy.hide(false);
      }
      if(!take) tempoNote=tf('msg.tempoNotImported','　※BPMの変化（{list}）は取り込んでいません。必要ならテンポパートで足してください',{list});
    } else {   // 全体のテンポにBPM変化が無い: 音源も読み込んだ時だけ取り込む（今のテンポパートは消す）
      take=!hasMusic;
      const other=loaded.find(L=>L.tp.length);   // 一部の難易度だけにBPM変化がある＋音源は今のまま＝付け替えない（拍は元のまま）
      if(!take&&other) tempoNote=tf('msg.tempoNotImported','　※BPMの変化（{list}）は取り込んでいません。必要ならテンポパートで足してください',
        {list:other.tp.map(p=>tf('msg.tempoPoint','拍{beat}でBPM{bpm}',{beat:+p.beat.toFixed(3),bpm:p.bpm})).join(t('word.listSep','・'))});
    }
    busy.set(t('busy.bulkPlace','クリップを配置中…'),0.9); await busyPaint();   // ここから最後までは返さない（置く途中を描かせない）
    if(take){ tempoParts=tpG.map(p=>({...p})); sortTempoParts(); }
    const retimed=[], njsList=[];
    let lbxMax=0;   // ライトボックスの数（難易度ごとの一番多い物。ランク譜面はほとんど全難易度で同じ物）
    for(const L of loaded){
      let frag=L.frag;
      if(take&&tpSig(L.tp)!==tpSig(tpG)){ frag=retimeFrag(frag,BPM,L.tp,tpG); retimed.push(dispDiff(L.dnm));
        // C3（2026-10-27）: 元の譜面のテンポをクリップに持たせる＝審査の指摘（元の .dat の拍で書かれる）を NLM の拍へ直せる（review-data.js の origToNlm・retimeFrag と同じ式）
        L.srcTp={b:BPM,f:L.tp.map(p=>[p.beat,p.bpm]),t:tpG.map(p=>[p.beat,p.bpm])}; }
      const {dnm,key}=L;
      const cp=a=>(a||[]).map(o=>({...o}));
      const contentN={notes:cp(frag.notes),bombs:cp(frag.bombs),walls:cp(frag.walls),arcs:cp(frag.arcs),chains:cp(frag.chains),lights:[]};
      const contentL={notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:cp(frag.lights)};
      const cntN=contentN.notes.length+contentN.bombs.length+contentN.walls.length+contentN.arcs.length+contentN.chains.length;
      const cntL=contentL.lights.length;
      placedDiffs++;
      if(!cntN&&!cntL) continue;   // 中身が空の譜面はNJS/オフセットのみ取得
      const len=Math.max(4,Math.ceil((frag._max+1)/4)*4);
      const isCur=key===(currentDiffName||'').toLowerCase();
      const target=isCur?sections:(projDiffs[key]=projDiffs[key]||{name:dnm+'Standard.dat',v3:true,base:EMPTY_V3(),notes:[],bombs:[],walls:[],arcs:[],chains:[],lightEvents:[],sections:[]}).sections;
      // ライトボックスがあれば、その数を作ったクリップに持たせる（ライトのクリップ・無ければノーツのクリップ）。難易度の印＝その難易度のクリップの srcLbx（srcLbxOf）。
      // クリップに持たせる＝保存（encSec）・未保存の判定（projSig のクリップの項目）・Undo（'diffs'）に自動で乗り、読み込んだクリップを消せば印も消える
      const lbxAt=L.lbx>0?(cntL?'l':'n'):null;
      if(L.lbx>lbxMax) lbxMax=L.lbx;
      // v4 の NJS の変化はノーツのクリップに持たせる（ライトボックスの数と同じく保存・未保存の判定・Undo に自動で乗る。ノーツが無ければ判定にも要らない）
      const njsEv=cntN&&frag._njs&&frag._njs.length?frag._njs:null;
      if(njsEv) njsList.push(tf('msg.bulkSongNjsCount','{diff} {n}回',{diff:dispDiff(dnm),n:njsEv.length}));
      const mk=(lk,content,cnt)=>{ if(!cnt) return;
        let tr=firstFreeTrackIn(target,lk,0,len,laneCountOf(lk));   // 今あるレーンの中だけ（以前は上限の10本まで探し、レーンの外＝見えない段へ入ることがあった）
        if(tr<0){ if(!laneAdd(lk)) return; tr=0; }   // 埋まっていれば一番上にレーンを足す（全難易度のクリップが1段下がる＝target も）
        target.push({id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:0,track:tr,lk,col:pickStripCol(),
          label:info._songName||item.name,len,kind:'sheet',content,...(lbxAt===lk?{srcLbx:L.lbx}:{}),...(lk==='n'&&njsEv?{srcNjs:njsEv}:{}),
          ...(L.label?{srcLabel:L.label}:{}),...(L.srcTp?{srcTp:L.srcTp}:{})});   // 元の譜面の難易度の名前（_difficultyLabel）・付け替える前のテンポ＝審査の指摘を読む時に使う（保存・Undo に自動で乗る）
        placedClips++; if(isCur) curTouched=true; else otherTouched.add(key); };
      mk('n',contentN,cntN); mk('l',contentL,cntL);
    }
    if(retimed.length) tempoNote+=tf('msg.tempoRetimed','　※難易度ごとにBPMの変化が違うため、{diffs} の拍を全体のテンポに合わせて付け替えました（時刻は元の譜面と同じ）',{diffs:retimed.join(t('word.listSep','・'))});
    if(curTouched){ relinkDiffEdges(); compileLayersToFlat(); }
    // 開いていない難易度はクリップを足しただけではフラット配列（書き出し・譜面チェックが読む）が空のまま＝クリップから作る
    //（難易度を開いた時の loadDiff と同じく、クリップの内容が正）
    for(const key of otherTouched){ const st=projDiffs[key]; if(st) Object.assign(st,flatFromSections(st.sections)); }
    metaDirty=true; if(typeof refreshMusicHdr==='function') refreshMusicHdr();
    const lbxNote=lbxMax>0?tf('msg.bulkSongLightBoxes','　※この譜面のライトボックス（{n}グループ）はNLMでは読めず、書き出すと消えます。BL評価リストのライトの判定（R10.A・R7.B）は対象外になります',{n:lbxMax}):'';
    // v4 の知らせ（2026-10-27）: 書き出すと消える NJS の変化・難易度ごとに違う環境（NLM の環境は1つ）・テンポのずれ・読めなかった物。名前はファイル由来（知らせは textContent）
    const sep=t('word.listSep','・');
    let v4Note=njsList.length?tf('msg.bulkSongNjsEvents','　※NJSの変化（{list}）はNLMでは編集できず、書き出すと消えます（譜面チェックの判定には使います）',{list:njsList.join(sep)}):'';
    { const by=new Map(); for(const L of loaded) if(L.env){ if(!by.has(L.env)) by.set(L.env,[]); by.get(L.env).push(dispDiff(L.dnm)); }
      if(by.size>1&&!hasMusic) v4Note+=tf('msg.bulkSongEnvMixed','　※難易度ごとに環境が違います（{list}）。NLMの環境は1つなので {env} にしました',
        {list:[...by].map(([e,ds])=>String(e).slice(0,60)+': '+ds.join(sep)).join(' / '),env:String(info._environmentName||'').slice(0,60)}); }
    if(take&&v4Drift>0.001) v4Note+=tf('msg.bulkSongV4Drift','　※AudioData.dat のテンポをNLMのテンポに直すと、最大 {ms}ms ずれます',{ms:Math.round(v4Drift*1000)});
    if(adFail) v4Note+=tf('msg.bulkSongV4NoAudioData','　※テンポのファイル（{name}）を読めなかったため、BPMの変化は取り込んでいません',{name:String(adFail).slice(0,80)});
    if(lsFail.size) v4Note+=tf('msg.bulkSongV4NoLightshow','　※ライトのファイル（{name}）を読めませんでした',{name:[...lsFail].map(s=>String(s).slice(0,80)).join(sep)});
    if(v4Bad) v4Note+=tf('msg.bulkSongV4Bad','　※v4 の譜面のうち、中身の番号が合わない物（{n}個）は読み込んでいません',{n:v4Bad});
    showOk(tf('msg.bulkSongLoaded','「{name}」のデータを一括読み込みしました（{n}難易度分・{c}クリップ配置）{skip}',{name:info._songName||item.name,n:placedDiffs,c:placedClips,skip:(hasMusic?t('msg.bulkSongMusicKept','　※音源は既存のものを維持'):'')+tempoNote+modeNote+lbxNote+v4Note}));
    loadedOk=true;
  }catch(err){ showErr(tf('msg.bulkSongLoadFail','曲データの一括読込に失敗: {err}',{err})); }
  finally{ busy.close();
    if(loadedOk) lightHeavyWarn();   // ライトがとても多い時の警告（「曲を解析しますか？」は #dirtyDlgBg が閉じるのを待つ＝警告の後に出る）
    if(newSong) anaAfterLoad(); }   // 閉じてから「曲を解析しますか？」（他の画面が出ている間は待つため）
}
function resetAllState(){ _openSeq++;   // 新規/開く/最近使った の直前に全状態を初期化＝前ファイルの残留（特にフラット配列と_flatDirty）が新ファイルのクリップへ混入するのを防止（ヘルバ様報告のデータ混在バグ対策）
  if(replayPane) replayPane.reset();                                   // REPLAY の窓も閉じる（リプレイを止めて外す＝NLM の再生は自分の音へ戻る）
  if(playing) pause();
  stopPrevPlay();
  notes=[]; bombs=[]; walls=[]; arcs=[]; chains=[]; lightEvents=[];   // フラット（譜面データ）を必ずクリア
  sections=[];                                                         // クリップ構成もクリア
  projDiffs={}; currentDiffName=''; rawDiff=null;
  markers=[]; _mkSeq=0;
  if(songAna) songAna.reset();                                         // 曲の解析の結果も持ち越さない（解析中ならやめる）
  if(reviewPanel) reviewPanel.reset();                                 // 審査の指摘も持ち越さない
  _flatDirty=false;                                                    // ★未反映の3D編集フラグを消す＝旧フラットが新クリップへ同期されない
  chainCurveGlobal={...CHAIN_CURVE_DEFAULTS};
  // ★音源も必ずクリア＝新規で読み込んだ曲が、その後に開いた別プロジェクトへ残留するバグの対策（ヘルバ様報告）
  graphEdges=graphEdges.filter(e2=>e2.sig!=='audio');
  songNode=null; songDeleted=false; audioBuf=null; ovWave=null; ovWaveLen=0; ovBeats=0; songDur=0; cur=0; offset=0; prevPlayBeat=-1;   // songDeletedも必ずクリア＝前プロジェクトの「MUSIC削除」状態が持ち越されないように（監査 2026-07-14）
  specMag=null; specTiles=null; specForBuf=null;
  musicSegs=null; musicBeat=0; musicSelSet=new Set();
  selection.clear(); lightSelection.clear(); layerSel=new Set(); gizmoMode=null;
  layerLockS.clear(); layerMuteS.clear(); layerSoloS.clear();          // レーンのロック/ミュート/ソロも持ち越さない
  editOnlyTr=null; hideEditOnlyBand();                                 // 単独編集も持ち越さない
  resetLanes();                                                        // レーンの数も既定へ（以前は前のプロジェクトの数のまま新規になり、増やした分が残った。開く時は applyProject が保存した数にする）
  _lkHold=false; _lkParSig.clear(); _lkWarned.clear(); _linkVer++; hideLinkBand();   // リンクの控え・帯も持ち越さない
  _cpal=[]; lightBrush.chroma=null; lightBrush._lastChromaHex=null; _lightPalIdx=-1;   // クロマパレット/ブラシは持ち越さない＝新規は空・既定(左ノーツ色)。開くファイルはapplyProjectで上書き（ヘルバ様指定 2026-07-13）
  try{ updateChromaUI(); }catch(_){}
  resetCoverState();                                                   // カバー画像の控え（画像の参照・同梱の画像・INFOの見本・右下の表示）も持ち越さない（2026-10-27）
  resetOutDirState();                                                  // 書き出し先の参照（outDirHandle・_outHandles）も持ち越さない（2026-10-27）
  _saveHint='';                                                        // 控えから開いた時の元のファイル名も持ち越さない
  _pjExtra=[];                                                         // 開いたファイルの知らない最上位の項目も持ち越さない（新規・別のファイルへ書き戻さない・2026-12-13）
  resetHistory(); _pv4Hist=-1;
}
// プロジェクトデータの適用（pj=null はプロジェクト無し＝既定の構成。今は画面からは通らず、テストが新規の代わりに使う）
async function applyProject(pj){
  resetAllState();   // 読み込み前に一旦リセット（残留の混入防止）
  _pjExtra=pjExtraTake(pj);   // この版が知らない最上位の項目（後の版の物）を控える＝保存で書き戻す（2026-12-13）
  _lkHold=true;      // リンクの点検（linkSanitize）が済むまで子を親から作り直さない（古い版で子を編集したファイルを見分けるため）
  const sel=document.getElementById('diff');
  projDiffs={}; currentDiffName=''; rawDiff=null;
  sections=[]; layerSel=new Set();   // 開く前のボックスを残さない
  if(pj){ const src=pj.difficulties||{}; for(const k2 in src) projDiffs[k2]=decDiff(src[k2]); }   // v2タプル形式をデコード（v1はそのまま通る）
  if(pj&&sel.options.length===0){                      // 難易度のプルダウンが空なら .nlmf の Info から作る
    const sets=(pj.info&&pj.info._difficultyBeatmapSets)||[];
    const std=sets.find(x=>x._beatmapCharacteristicName==='Standard')||sets[0];
    (std&&std._difficultyBeatmaps||[]).forEach(d=>{
      const o=document.createElement('option'); o.value=d._beatmapFilename; o.textContent=d._difficulty; sel.appendChild(o); });
    if(!sel.options.length) for(const k in projDiffs){
      const o=document.createElement('option'); o.value=projDiffs[k].name||k; o.textContent=o.value; sel.appendChild(o); }
    sel.style.display='none'; sel.onchange=()=>loadDiff(sel.value);
    if(infoJson==null&&pj.info) infoJson=pj.info;
  }
  if(pj&&pj.current){ const o=[...sel.options].find(o=>o.value.toLowerCase()===pj.current.toLowerCase());
    if(o) sel.value=o.value; }
  if(pj&&pj.info){ infoBase=pj.info; infoJson={...pj.info}; if(+infoBase._beatsPerMinute>0) BPM=+infoBase._beatsPerMinute; }
  if(pj&&+pj.bpm>0) BPM=+pj.bpm;   // 保存時の作業BPMが最優先（INFO未読込のプロジェクトで120に戻るバグの修正）
  tempoParts=(pj&&Array.isArray(pj.tempoParts))?pj.tempoParts.filter(p=>p&&isFinite(p.beat)&&+p.bpm>0).map(p=>({beat:+p.beat,bpm:+p.bpm})):[];
  sortTempoParts();
  graphIO=(pj&&pj.graph&&pj.graph.in&&pj.graph.out)?{in:pj.graph.in,out:(({diffs,...o})=>o)(pj.graph.out)}:null;   // diffs（難易度のチェックの名残り）は読まない＝保存の時に中身から作り直す（exportDiffsSaved）
  songNode=(pj&&pj.graph&&pj.graph.song)?pj.graph.song:null;
  songDeleted=!!(pj&&pj.songDeleted);   // 「MUSIC削除」状態を復元＝削除済みプロジェクトを再オープンしても空のMUSICノードが自動復活しない（監査 2026-07-14）
  extraNodes=(pj&&pj.graph&&Array.isArray(pj.graph.extra))?pj.graph.extra:[];
  if(songNode&&songNode.handle&&typeof songNode.handle.getFile!=='function') songNode.handle=null;   // JSON化で抜け殻になった参照を無効化
  for(const ex of extraNodes) if(ex.handle&&typeof ex.handle.getFile!=='function') ex.handle=null;
  graphEdges=graphEdges.filter(e2=>!(e2.sig==='info'&&extraNodes.some(x=>x.id===e2.toId)));   // INFO→INFOの残骸を除去
  graphEdges=(pj&&pj.graph&&Array.isArray(pj.graph.edges))?pj.graph.edges:[];
  edgesInited=graphEdges.length>0;                     // 保存済みedgesがあれば初期化不要
  cutSet=new Set((pj&&pj.graph&&pj.graph.cuts)||[]);   // 旧形式はensureEdgesで変換
  altIns=(pj&&pj.graph&&pj.graph.altIns)||[];
  altOuts=(pj&&pj.graph&&pj.graph.altOuts)||[];
  altSongs=(pj&&pj.graph&&pj.graph.altSongs)||[];
  activeUids=(pj&&pj.graph&&pj.graph.activeUids)||{in:null,out:null,song:null};
  musicBeat=(pj&&+pj.musicBeat)||0;
  musicSegs=(pj&&pj.musicSegs)||null; musicSelSet=new Set();   // Cカットのセグメントも復元
  if(pj&&pj.noteRed!=null){ RED=pj.noteRed>>>0; BLUE=pj.noteBlue>>>0; } else { RED=0xff274d; BLUE=0x3092ff; }
  if(pj&&pj.laserRed!=null){ LRED=pj.laserRed>>>0; LBLUE=pj.laserBlue>>>0; } else { LRED=0xff274d; LBLUE=0x3092ff; }
  _cpal=(pj&&Array.isArray(pj.chromaPalette))?pj.chromaPalette.filter(c=>safeHex(c,null)).slice(0,48):[];   // 色として正しい値だけ（ファイル由来の値をSVGへ差し込むため）   // クロマパレットはプロジェクトから復元（無ければ空＝新規/旧ファイル）
  try{ lightBrush.chroma=null; lightBrush._lastChromaHex=null; _lightPalIdx=-1; }catch(_){}   // ブラシのクロマ状態もリセット（既定=左ノーツ色へ戻る）
  laserBoostCols(); setNoteColStr(); refreshInfoCards(); applyModeDim();
  { const lc=laneCountsOpen(pj); notesLanes=lc.n; lightLanes=lc.l; laneScrN=0; laneScrL=0; }   // レーン数（保存した数・無ければ既定）。難易度を読み込む前に決める（以前は読み込みの後で、それまで前のプロジェクトの数のままだった）
  if(pj) oldAdoptDiffs(!(+pj.version>=2));   // 古い形式: クリップの外の物を全難易度でクリップへ（今の形のファイルでは何もしない・2026-10-20）
  await loadDiff(sel.value);
  { _lkHold=false; const n=linkSanitize();   // 親と中身の違う子（古い版で子を編集した等）はリンクを外して知らせる
    if(n){ compileLayersToFlat(); setTimeout(()=>linkBandMsg(tf('lk.unlinkedOnOpen','{n} 個のリンクを外しました（親と中身が違っていたため。古い版で子のクリップを編集した時などに起きます）',{n}),'open'),0); } }
  // セクションタグ: .nlmf（旧 .bsnm）> 既定
  markers=(pj&&Array.isArray(pj.markers))?structuredClone(pj.markers):[]; _mkSeq=markers.length;   // マーカー復元
  if(songAna) songAna.load(pj&&pj.analysis);   // 曲の解析の結果（帯・付け直した名前・解析した時の目盛り）。中身は song-analysis.js が確かめる
  if(reviewPanel) reviewPanel.load(pj&&pj.review);   // 審査の指摘（済みの印・返事も）。中身はファイル由来なので review-data.js の sanitizeReview が確かめる
  njsCfg=(pj&&pj.njsCfg&&typeof pj.njsCfg==='object')?structuredClone(pj.njsCfg):{};   // 難易度別NJS/オフセットの編集値を復元
  if(pj&&pj.chainCurveGlobal&&typeof pj.chainCurveGlobal==='object')
    chainCurveGlobal={...CHAIN_CURVE_DEFAULTS,...pj.chainCurveGlobal};
  else chainCurveGlobal={...CHAIN_CURVE_DEFAULTS};
  { const ls=(pj&&pj.laneStates)||{};   // レーンのミュート/ソロ/ロック状態を復元（未保存の旧ファイルは全解除のまま）
    layerMuteS=new Set(ls.mute||[]); layerSoloS=new Set(ls.solo||[]); layerLockS=new Set(ls.lock||[]);
    editOnlyTr=(Number.isInteger(ls.editOnly)&&ls.editOnly>=0&&ls.editOnly<notesLanes)?ls.editOnly:null; }   // 単独編集（ファイル由来の値なので範囲を確かめる）
  infoGraph=(pj&&pj.infoGraph)?Object.assign(defaultInfoGraph(),structuredClone(pj.infoGraph)):defaultInfoGraph();
  infoGraph.cam={x:0,y:0,s:1,auto:1};   // 保存済みカメラは使わない（起動時は常に全ノード中央=「.」と同じ状態から）
  sanitizeInfoGraph();
  if(!(pj&&pj.infoGraph&&pj.infoGraph.prevMig)) migratePrevNode();   // 試聴ノード導入前のプロジェクト/プロジェクト無しのInfo.dat読込=曲情報の試聴区間を試聴ノードへ
  layoutInfoNodes(); applyInfoGraph();   // INFOノード復元（旧形式は移行）→接続ノードを確定情報として反映
  await restoreCoversFromB64(pj);   // 同梱base64からカバー画像を復元（再取得より優先＝確実）。全読込経路で有効
  if(!(pj&&+pj.version>=2)){   // v2はsectionsをloadDiffがdifficulties[current]から復元済み（トップレベル重複は廃止）。v1/旧形式のみここでsectionsを組む
    sections=[];
    if(pj&&Array.isArray(pj.sections)) sections=pj.sections.map(s2=>decSec(s2)).sort((a,b)=>a.beat-b.beat);
    // マーカーが無ければ曲全体をひとつの大きなノードに（1ノードのまま作る派向け）
    if(!sections.length) sections.push({beat:0,label:(infoBase&&infoBase._songName)||'Song'});
    packLanes();   // 旧形式でも一番低いトラックへ詰める
  }
  if(pj&&!(+pj.version>=2)) oldFixCur();                // 保存形式 v1: 今の難易度のクリップ（上で組んだ物）の長さ・中身を整え、全部の物をクリップの中へ（2026-10-20）
  if(!pj) buildDefaultGraph();                          // プロジェクト無しは基本構成で配置
  ensureNodeIds(); ensureLens(); ensureEdges();
  relinkDiffEdges();
  const flatEmpty=!notes.length&&!bombs.length&&!walls.length&&!arcs.length&&!chains.length&&!lightEvents.length;
  if(flatEmpty&&hasActiveClips(sections))
    compileLayersToFlat();
  else { applyInfoChain(); selection.clear(); lightSelection.clear(); gizmoMode=null; rebuild(); }
  restoreView(pj);
}
/** 保存時の再生位置とNLEのズーム・表示位置を戻す（2026-10-06）。記録の無い旧ファイル・プロジェクト無しは先頭から（ズームはそのまま） */
function restoreView(pj){
  const v=(pj&&pj.view&&typeof pj.view==='object')?pj.view:{};
  const num=(x,lo,hi,d)=>(typeof x==='number'&&isFinite(x))?Math.max(lo,Math.min(hi,x)):d;   // ファイル由来の値なので数の範囲を確かめる
  cur=num(v.beat,0,1e6,0); offset=beatToTimeTM(cur); prevPlayBeat=-1; curAnim=null;
  tlSpan=num(v.span,4,1e4,tlSpan);   // 画面からのズームの上限は曲の全長（開いた時点では音源が未読込で測れない）。極端な値で拍ごとの描画が重くならないよう固定の上限
  tlFrozen=null; tlViewB0=null; tlB0=num(v.b0,0,1e6,Math.max(0,cur-tlSpan*0.5));
  vwB=null; vwPlayD=null;   // 3Dは再生ヘッドへ追従（前に開いていたファイルのビュー固定を持ち越さない）
}
// ============ 古い形式のプロジェクトを開く（2026-10-20） ============
// 古い版のファイルには、クリップの外にある物（フラットにだけある物）・クリップの無い難易度・長さの無いクリップ（保存形式 v1。開く時は音源が無く
// ensureLens が4拍にしていた）・ノーツのクリップの中のライト（ノードの画面の頃）がある。今の形はクリップの中身が正で、開く・難易度の切り替え・
// NLE の操作のたびにクリップから作り直すため、そのままではクリップの外の物が消えていた。開く時に全部をクリップの中へ入れる（その拍を含む同じ種類の
// クリップがあればそこへ・無ければ一番下のレーンの空いている所に小節の区切りで新しいクリップを作る）。
// 今の形で保存したファイルはフラット＝クリップの中身なので何もしない（開き方・保存の中身は変わらない）。
const _OLD_FLAT={notes:'notes',bombs:'bombs',walls:'walls',arcs:'arcs',chains:'chains',lights:'lightEvents'};   // 中身のキー → フラットのキー
const _OLD_GRP={notes:'n',bombs:'n',walls:'n',arcs:'n',chains:'n',lights:'l'};
const _oldKey=(key,o)=>key+'|'+_ENC[key].f.map(f=>{ const v=o[f]; return typeof v==='number'?+v.toFixed(4):(v??''); }).join(',');   // 同じ物か（絶対拍で比べる）
const _oldBeat=(key,o)=>+(o[_LCT[key][0]]??0)||0;
/** 長さの無いクリップ（保存形式 v1）: 次のクリップの頭まで（ensureLens と同じ）。最後のクリップは中身とフラットの最後の物を含む小節の終わりまで */
function oldClipLens(st){
  const ord=(st.sections||[]).filter(s=>s&&s.kind!=='null').sort((a,b)=>(a.beat||0)-(b.beat||0));
  ord.forEach((s,i)=>{ if(s.len>0) return; const b0=s.beat||0; let end;
    if(i+1<ord.length) end=ord[i+1].beat||0;
    else { let mx=b0;
      for(const key in _OLD_FLAT){ for(const o of ((s.content||{})[key]||[])) mx=Math.max(mx,b0+_oldBeat(key,o));
        for(const o of (st[_OLD_FLAT[key]]||[])) mx=Math.max(mx,_oldBeat(key,o)); }
      end=Math.max(b0+4,Math.ceil((mx+1e-3)/4)*4); }
    s.len=Math.max(0.25,end-b0); });
}
/** 1つの難易度 st（{sections, notes…lightEvents}）の、クリップに入っていない物をクリップへ入れる。入れたら true（フラットもクリップから作り直す）。
 *  old=true（保存形式 v1・フラットが正だった頃）: クリップの範囲の中でも中身に無い物を入れ、ノーツのクリップの中のライト（とライトのクリップの中のノーツ系）も
 *  同じ種類のクリップへ移す。old=false（v2）: どのクリップの範囲にも無い物だけ（範囲の中で中身に無い物は今までどおりクリップの中身が正＝消した物を戻さない。
 *  チェーン・アークだけは loadDiff が拾い直す） */
function oldAdoptLoose(st,old){
  const secs=st.sections||(st.sections=[]);
  const moved={};   // 種類の違うクリップから移す物（絶対拍）
  if(old) for(const s of secs){ if(!s||s.kind==='null'||!s.content) continue;
    const lk=secLk(s), off=s.beat||0, L=s.len||4;
    for(const key in _OLD_FLAT){ const arr=s.content[key]; if(_OLD_GRP[key]===lk||!arr||!arr.length) continue;
      const keep=[];
      for(const o of arr){ const rb=_oldBeat(key,o);
        if(!(rb>=0&&rb<L)){ keep.push(o); continue; }   // 隠れている物（トリム）はそのまま
        const c={...o}; for(const f of _LCT[key]) c[f]=(c[f]??0)+off; (moved[key]||(moved[key]=[])).push(c); }
      s.content[key]=keep; } }
  const have=new Map(), comp=flatFromSections(secs);   // 今クリップに入っている物（絶対拍）
  for(const key in _OLD_FLAT) for(const o of comp[_OLD_FLAT[key]]){ const k=_oldKey(key,o); have.set(k,(have.get(k)||0)+1); }
  // 入れる物: 同じ物ごとに「フラットの数」と「クリップの数＋移す数」の多い方まで足す（同じ物を二重にしない）。移す物を先に使う
  const loose=[];
  for(const key in _OLD_FLAT){ const by=new Map();
    const put=(o,src)=>{ const k=_oldKey(key,o); let e=by.get(k); if(!e) by.set(k,e={f:[],m:[]}); e[src].push(o); };
    for(const o of (st[_OLD_FLAT[key]]||[])) put(o,'f');
    for(const o of (moved[key]||[])) put(o,'m');
    for(const [k,e] of by){ const c=have.get(k)||0, nf=Math.max(0,Math.max(e.f.length,c+e.m.length)-c-e.m.length);
      for(const o of [...e.m,...(nf?e.f.slice(-nf):[])]) if(_oldBeat(key,o)>=0) loose.push({key,o}); } }   // 負の拍はクリップに入らない（今までどおり）
  if(!old){ const inAny=(lk,b)=>secs.some(s=>s&&s.kind!=='null'&&secLk(s)===lk&&b>=(s.beat||0)-1e-6&&b<(s.beat||0)+(s.len||4)-1e-6);
    for(let i=loose.length-1;i>=0;i--){ const it=loose[i]; if(inAny(_OLD_GRP[it.key],_oldBeat(it.key,it.o))) loose.splice(i,1); } }
  if(!loose.length&&!Object.keys(moved).length) return false;
  const add=(s,key,o)=>{ const c={...o}; delete c._tr; for(const f of _LCT[key]) c[f]=(c[f]??0)-(s.beat||0);
    if(!s.content) s.content={}; s.content[key]=[...(s.content[key]||[]),c]; };
  // 1) その拍を含む同じ種類のクリップ（リンクの子でない）へ。物のレーン（_tr）のクリップを優先
  const cover=(lk,b,tr)=>{ let best=null;
    for(const s of secs){ if(!s||s.kind==='null'||secLk(s)!==lk||linkIsKid(s)) continue;
      const r=b-(s.beat||0); if(!(r>=0&&r<(s.len||4)-1e-6)) continue;
      if((s.track||0)===tr) return s; if(!best||(s.track||0)>(best.track||0)) best=s; }
    return best; };
  const rest={n:[],l:[]};
  for(const it of loose){ const lk=_OLD_GRP[it.key], s=cover(lk,_oldBeat(it.key,it.o),it.o._tr||0);
    if(s) add(s,it.key,it.o); else rest[lk].push(it); }
  // 2) 覆うクリップが無い物: 一番下のレーンから、その拍が空いているレーンの隙間に、小節（4拍）の区切りで新しいクリップを作る（隣のクリップとは重ねない）
  const label=(infoBase&&infoBase._songName)||'Song';
  for(const lk of ['n','l']){ const arr=rest[lk]; if(!arr.length) continue;
    arr.sort((a,b)=>_oldBeat(a.key,a.o)-_oldBeat(b.key,b.o));
    const N=laneCountOf(lk);
    const gapAt=b=>{ for(let T=N-1;T>=0;T--){ let lo=0, hi=Infinity, busy=false;
        for(const s of secs){ if(!s||s.kind==='null'||secLk(s)!==lk||(s.track||0)!==T) continue;
          const s0=s.beat||0, s1=s0+(s.len||4);
          if(b>=s0-1e-6&&b<s1-1e-6){ busy=true; break; }
          if(s1<=b+1e-6) lo=Math.max(lo,s1); else hi=Math.min(hi,s0); }
        if(!busy) return {T,lo,hi,items:[]}; }
      return null; };
    const make=g=>{ if(!g||!g.items.length) return;
      const bs=g.items.map(it=>_oldBeat(it.key,it.o)), mn=Math.min(...bs), mx=Math.max(...bs);
      const b0=Math.min(mn,Math.max(g.lo,Math.floor(mn/4)*4)), b1=Math.max(Math.min(g.hi,Math.ceil((mx+1e-3)/4)*4),mx+1e-3);
      const used=new Array(STRIP_COLS.length).fill(0); for(const s of secs) if(s&&s.col!=null) used[s.col%STRIP_COLS.length]++;
      let col=0; for(let i=1;i<used.length;i++) if(used[i]<used[col]) col=i;   // 一番使われていない色（pickStripCol と同じ考え方）
      const s={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:b0,len:b1-b0,track:g.T,lk,col,label,kind:'sheet',content:{}};
      secs.push(s); for(const it of g.items) add(s,it.key,it.o); };
    let g=null;
    for(const it of arr){ const b=_oldBeat(it.key,it.o);
      if(g&&b<g.hi-1e-6){ g.items.push(it); continue; }
      make(g); g=gapAt(b); if(g) g.items.push(it); }
    make(g); }
  Object.assign(st,flatFromSections(secs));   // フラットもクリップから（物のレーン _tr をクリップに合わせる）
  return true;
}
/** 開く時（loadDiff の前）: 全難易度の退避データで、クリップの外の物をクリップへ。old=保存形式 v1（長さの無いクリップ・種類の違う中身も直す） */
function oldAdoptDiffs(old){
  for(const k in projDiffs){ const st=projDiffs[k]; if(!st) continue;
    if(old) oldClipLens(st);
    if(oldAdoptLoose(st,old)) console.warn('古い形式: クリップの外にあった物をクリップへ入れました:',k); }
}
/** 保存形式 v1 を開いた時（applyProject が今の難易度のクリップを組んだ後）: 長さ→レーンの詰め直し→クリップの外の物を中へ→フラットをクリップから作り直す。
 *  詰め直すとクリップのレーンとフラットの _tr がずれ、合わせ直さないライトが保存で消えていた */
function oldFixCur(){
  const st={sections,notes,bombs,walls,arcs,chains,lightEvents};
  oldClipLens(st); packLanes();
  if(oldAdoptLoose(st,true)) console.warn('古い形式: 今の難易度でクリップの外にあった物をクリップへ入れました');
  ({notes,bombs,walls,arcs,chains,lightEvents}=flatFromSections(sections));
}
// 音源handleの永続化と自動復元（handleはJSONへ書けない → IndexedDBに退避。これが無いと再オープンで音源が消える）
// window.pywebview はページ読込後に非同期で注入されるため、起動直後の自動読込では
// 注入前に判定してしまう恐れがある→pywebviewready を少し待つ（最大3秒・通常は即解決）
function waitPywebview(ms=3000){
  return new Promise(res=>{
    if(window.pywebview&&window.pywebview.api) return res(true);
    let done=false;
    const on=()=>{ if(done) return; done=true; window.removeEventListener('pywebviewready',on); res(true); };
    window.addEventListener('pywebviewready',on);
    setTimeout(()=>{ if(done) return; done=true; window.removeEventListener('pywebviewready',on); res(!!(window.pywebview&&window.pywebview.api)); },ms);
  });
}
// プロジェクトを開いた直後、songNode.nativePathがあればダイアログ無しでPython経由で自動読込する
// (pywebviewのネイティブダイアログで得た実パスなので、ブラウザの権限確認は一切不要)
async function tryAutoLoadSongNative(){
  if(audioBuf||!songNode||!songNode.nativePath) return;
  const seq=_openSeq, path=songNode.nativePath, still=()=>seq===_openSeq&&!audioBuf&&!songDeleted&&!!songNode&&songNode.nativePath===path;
  await waitPywebview();
  if(!still()||!(window.pywebview&&window.pywebview.api&&window.pywebview.api.read_song_file)) return;
  try{
    const j=await window.pywebview.api.read_song_file(path);
    if(!j||!j.ok||!still()) return;
    if(await applyLoadedSong(b64ToBuf(j.data),j.name,still)) showOk(tf('msg.audioRestored','音源を復元しました: {name}',{name:j.name}));
  }catch(e){ console.warn('音源の自動復元に失敗',e); }
}
// プロジェクトを開いた直後、保存済みのネイティブパス（出力フォルダ・カバー画像）へダイアログ無しで自動接続する。
// パスが今は存在しない（移動・削除）場合は何もしない＝従来どおり「再接続」で選び直してもらう。
// 出力フォルダは「このPCでフォルダ選択ダイアログから選んだことがある」ものだけ自動接続する（app.pyのout_dir_okが判定）。
// 他人から受け取った.nlmfに任意のフォルダ（スタートアップ等）を書き出し先として仕込まれても、黙って書き込まないため。
async function tryAutoRestoreNativeInputs(){
  // 確かめている間に別のプロジェクトを開いた/新規にしたら、前のプロジェクトの出力先・カバーを繋がない（2026-10-27。以前は出力先の確かめが後から終わり、
  // 開いた後のプロジェクトの控え _outHandles へ前のフォルダを入れていた＝カードを押すと書き出し先がそれに替わった）
  const og=_outGen, gen=_coverGen;
  await waitPywebview(); const api=nativeApi(); if(!api||!infoGraph||og!==_outGen) return;
  let changed=false, unapproved=false;
  const outs=infoGraph.outs||{};
  for(const oid in outs){ const path=outs[oid]&&outs[oid].outDirPath; if(!path) continue;
    let st=''; try{ st=await api.out_dir_ok(path); }catch(e){}
    if(og!==_outGen) return;
    const o=infoGraph.outs&&infoGraph.outs[oid];
    if(st==='ok'){ if(o&&o.outDirPath===path){ _outHandles[oid]=mkNativeDir(path); changed=true; } }   // 確かめている間に選び直した・Undoした書き出しノードには入れない（控えと記録を一致させる）
    else if(st==='unapproved') unapproved=true; }
  if(unapproved) stat(t('msg.outDirReconfirm','書き出し先フォルダは「再接続」で選び直してください（このPCでまだ選ばれていないフォルダのため、自動では接続しません）'));
  const act=infoGraph.activeOut, ao=act&&infoGraph.outs[act];
  if(ao&&ao.outDirPath&&_outHandles[act]&&_outHandles[act].nativePath===ao.outDirPath){
    outDirHandle=_outHandles[act];
    if(graphIO&&graphIO.out) lateSync(()=>{ graphIO.out.outDirName=ao.outDirName||outDirHandle.name; graphIO.out.outDirPath=ao.outDirPath; }); }
  for(const cid in (infoGraph.nodes||{})){ const n=infoGraph.nodes[cid]; if(n.t!=='cover'||!n.data.nativePath) continue;
    try{ if(await api.fs_isfile(n.data.nativePath)&&gen===_coverGen){ const h=mkNativeFile(n.data.nativePath); _coverHandles[cid]=h; changed=true;
        try{ await loadCoverPreview({id:'ig:'+cid,handle:h,name:n.data.name}); }catch(_){} } }catch(e){} }
  if(changed&&gen===_coverGen){ lateSync(applyInfoGraph); refreshInfoCards(); refreshOutCards(); }
}
// .nlmf（旧 .bsnm）を開いた後の復元
// .bsnm再オープン時: IndexedDBの元フォルダ参照から 音源・カバー・難易度切替 を復元
async function restoreLineAssets(){
  let m={}; try{ m=(await idbGet('lineDirs'))||{}; }catch(e){}
  const perm=async dh=>{ if(!dh) return false;
    try{ if((await dh.queryPermission({mode:'read'}))==='granted') return true;
      return (await dh.requestPermission({mode:'read'}))==='granted';
    }catch(e){ return false; } };
  const sheetOf=inId=>{ const e2=graphEdges.find(e3=>e3.fromId===inId&&e3.sig==='notes'); return e2?e2.toId:null; };
  // アクティブラインの音源
  const auid=activeUids.song||activeUids.in;
  if(auid&&m[auid]&&songNode&&songNode.name&&!audioBuf&&await perm(m[auid])){
    try{ const fh2=await m[auid].getFileHandle(songNode.name); songNode.handle=fh2;
      const f=await fh2.getFile(); audioBuf=await actx.decodeAudioData(await f.arrayBuffer());
      songDur=audioBuf.duration; buildWaveData();
      document.getElementById('tbgTime').style.display='';
      showOk(tf('msg.audioReconnected','音源を再接続しました: {name}',{name:songNode.name}));
    }catch(e){} }
  // 休止ラインの音源handle
  for(const n of altSongs){ if(n.handle||!n.name||!m[n.uid]) continue;
    if(await perm(m[n.uid])){ try{ n.handle=await m[n.uid].getFileHandle(n.name); }catch(e){} } }
  // カバー画像（名前一致するフォルダを総当たりで再接続）
  for(const ex of extraNodes){ if(ex.kind!=='cover'||ex.handle||!ex.name) continue;
    for(const dh2 of Object.values(m)){
      if(!(await perm(dh2))) continue;
      try{ ex.handle=await dh2.getFileHandle(ex.name); break; }catch(e){}
    } }
  // 難易度切替（lineSrc）の復元
  for(const uid of Object.keys(m)){
    if(lineSrc.has(uid)) continue;
    if(!(await perm(m[uid]))) continue;
    try{
      let ifh=null;
      for(const nm of ['info.dat','Info.dat','INFO.DAT']){ try{ ifh=await m[uid].getFileHandle(nm); break; }catch(e){} }
      if(!ifh) continue;
      const info=JSON.parse(await (await ifh.getFile()).text());
      lineSrc.set(uid,{dir:m[uid],info,
        sheetId:sheetOf(uid===activeUids.in?'in':'in@'+uid),cur:''});
    }catch(e){}
  }
  const src=lineSrc.get(activeUids.in);
  if(src){
    const sec=sections.find(x=>x.id===src.sheetId);
    const dn=sec&&sec._diffName;
    const sets=src.info._difficultyBeatmapSets||[];
    const std=sets.find(s2=>s2._beatmapCharacteristicName==='Standard')||sets[0];
    const bms=(std&&std._difficultyBeatmaps)||[];
    const bm=bms.find(b2=>b2._difficulty===dn)
      ||bms.find(b2=>b2._difficulty==='Hard')||bms[bms.length-1];   // 記録が無い旧保存はHard→最高難度の順
    src.cur=bm?bm._beatmapFilename:'';
    fillDiffSelectFromInfo(src.info,src.cur);
  }
}
let _opening=0;       // プロジェクトを組み立てている最中（途中まで読んだ中身を自動の控えに残さない）。譜面が出た後の、音源などを待つ間は入れない
let _openSeq=0;       // 開く・新規のたびに増やす（resetAllState）。前のプロジェクトの後から読み終わった物を、今のプロジェクトへ入れない
let _saveHint='';     // 保存先の無い時に勧めるファイル名（控えから開いた時＝元のファイル名。控えの名前にも使う）。resetAllState で消す
// ---- サーバーが書く保存先（serve.py の PROJECTS・/__project/*・2026-12-18） ----
// 場所はサーバーだけが持ち、ここは {id, name, folder（フォルダの名前）, inMap（隣に Info.dat がある）} だけを持って id で頼む（JS から場所を渡す口は無い）。
// 入るのは: ダブルクリックで渡されたファイル（openFromNativeArg）・exe の「開く…」「名前を付けて保存…」（ネイティブのファイル選び＝app.py の pick_project_*）・
// 落ちた後の復活で、元のファイルがその時のまま（openBackupProject）。ブラウザのファイル選びの保存先（projFileHandle）とは、どちらか一方だけ。
// exe のプロジェクトをネイティブのファイル選びにしたのは、ブラウザのファイル選びは場所を教えない＝落ちた後に戻した時、元のファイルへ上書きできなかったため（利用者の要望）
let _projTarget=null;
const projApi=()=>(window.pywebview&&window.pywebview.api&&window.pywebview.api.pick_project_open&&window.pywebview.api.pick_project_save)?window.pywebview.api:null;
const projTargetOf=j=>({id:j.target||j.id,name:j.name||'project.nlmf',folder:j.folder||'',inMap:!!j.mapDir});
async function projPost(act,body){
  const r=await fetch('__project/'+act,{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify(body)}); return r.json(); }
/** 開いた .nlmf を今のプロジェクトにする。保存先は fh（ブラウザのファイル選び）か tg（サーバーが書く保存先）のどちらか */
async function applyOpenedProject(pj,fh,tg=null){
  projFileHandle=fh||null; _projTarget=tg; _opening++;
  // 開くのに失敗した（ファイルの中身で applyProject が途中で止まった）時は保存先を外す＝次の保存は保存先を選ばせる（途中まで読んだ中身で開いたファイルを上書きしない・2026-12-13）
  try{ await applyProject(pj); markSaved(); }catch(e){ if(fh&&projFileHandle===fh) projFileHandle=null; if(tg&&_projTarget===tg) _projTarget=null; throw e; } finally{ _opening--; }
  await openFinish((fh||tg).name);
}
/** 開いたプロジェクトの譜面が出た後に、遅れて入る物（前のフォルダ・音源・書き出し先とカバー）。長い曲・NAS では何秒もかかり、その間も編集できる。
 *  保存する中身を変える所は lateSync を通す（利用者の編集と混ぜない）。→ 今も同じプロジェクトか（途中で別の物を開いた・新規にしたら false＝後の知らせも出さない） */
async function openLate(){ const seq=_openSeq;
  for(const id of ['saveBtn','saveAsBtn','exportBtn']) document.getElementById(id).style.display='';
  for(const f of [restoreLineAssets,tryAutoLoadSongNative,tryAutoRestoreNativeInputs]){
    try{ await f(); }catch(e){ console.warn('開いた後の自動の接続に失敗:',f.name,e); }
    if(seq!==_openSeq) return false; }
  return true;
}
/** 開いた（「開く…」・ダブルクリック）後の仕上げ。保存済みの基準は譜面が出た時に取ってある（markSaved）。待っている間に触っていなければ、ここまでに変わった物を基準に入れる。
 *  触っていれば取り直さない＝待っている間の編集は未保存のまま（前は必ず取り直していて、編集が保存済みと見なされた・2026-12-17） */
async function openFinish(name){
  if(!await openLate()) return;
  if(_inputSinceBase) checkDirty(); else markSaved();
  if(audioBuf) showOk(tf('msg.projOpened','プロジェクトを開きました: {name}',{name}));
  else showOk(tf('msg.projOpenedNoAudio','プロジェクトを開きました: {name}　※音源が未読込です — ファイル→音楽ファイルを読み込む…から開いてください',{name}));
  lightHeavyWarn();
}
/** プロジェクトの控えを開く（js/project/backup.js から。it＝{name, at, kind[, file]}）。ふつうは保存先を付けない＝次の保存は場所を選ばせる（元のファイルを黙って上書きしない）。
 *  落ちた後の復活で、落ちた時の保存先（元のファイル）がその時のままだとサーバーが確かめた時（it.file.state==='ok'）だけ、そこを保存先にする
 *  （次の保存は場所を聞かずに上書き・利用者の要望 2026-12-18。戻した後にほかで書き換えられていたら、保存の時に 1 回聞く＝saveDest）。
 *  まだどこにも保存していない中身なので、開いた直後から未保存にする（閉じる時・新規・開くで聞く）。→ {late: 遅れて入る物を待つ（openLate の答え）, over: 保存先にした元のファイルの名前か ''} */
async function openBackupProject(pj,it){
  if(!isProjectJson(pj)) throw new Error('not-nlmf');
  const f=it.file, tg=f&&f.state==='ok'&&f.target?projTargetOf(f):null;
  _opening++;
  try{
    projFileHandle=null; _projTarget=null;
    await applyProject(pj);
    _projTarget=tg;
    _saveHint=it.name||'';
    _savedSig='(控え)'; _inputSinceBase=true; setDirtyLamp(true);   // どの中身とも合わない基準＝保存するまで未保存のまま
    try{ _lastSig=projSig(); }catch(_){}   // 開いたままの中身を、もう一度控えない
  } finally{ _opening--; }
  return {late:openLate().then(ok=>{ if(ok) lightHeavyWarn(); return ok; }),over:tg?tg.name:''};
}
const isProjectJson=pj=>!!pj&&typeof pj==='object'&&(pj.format==='nlmf'||pj.format==='bslm'||pj.format==='bsnm');
/** 開くファイルの中身（文字）→ プロジェクト か null（空・壊れている・nlmf でない。知らせるだけで、今のプロジェクトと保存先には触らない）。
 *  空・壊れている時は、その名前の控えがあれば戻し方も出す（前は、ダブルクリックで開いたファイルが空だと何も知らせずに空の画面になった・2026-12-17） */
async function readProjectText(text,name){
  let pj;
  try{ pj=JSON.parse(text); }catch(_){
    showErr(await backups.has(name)?tf('msg.projBrokenBak','プロジェクト読込失敗: 「{name}」は空か、壊れています。「ファイル」のメニューの「バックアップから開く…」から戻せます',{name})
      :tf('msg.projBroken','プロジェクト読込失敗: 「{name}」は空か、壊れています',{name}));
    return null; }
  if(!isProjectJson(pj)){ showErr('nlmf形式ではありません'); return null; }
  return pj; }
async function openProjectFile(){
  if(!await confirmDiscard('switch')) return;
  const api=projApi();
  if(api){   // exe: ネイティブのファイル選び（選んだ場所はサーバーの表へ・ここへは id と名前）。保存先はそのファイル＝落ちた後に戻した時も、そこへ上書きできる
    let pk=null;
    try{ pk=await api.pick_project_open(_projTarget?_projTarget.id:''); }catch(e){ console.warn('ファイル選び:',e); showErr(tf('msg.projLoadFail','プロジェクト読込失敗: {err}',{err:e})); return; }
    if(!pk) return;   // キャンセル
    if(pk.error||!pk.id){ showErr('nlmf形式ではありません'); return; }
    let j=null; try{ j=await projPost('read',{target:pk.id}); }catch(_){}
    if(!j||(!j.ok&&j.error!=='broken')){ showErr(tf('msg.projLoadFail','プロジェクト読込失敗: {err}',{err:t('msg.projUnreadable','ファイルを読めません')})); return; }
    try{
      const pj=await readProjectText(j.ok?j.text:'',j.name||pk.name); if(!pj) return;   // 空・壊れている＝知らせるだけ（今のプロジェクトと保存先はそのまま）
      await applyOpenedProject(pj,null,projTargetOf({...j,target:pk.id}));
    }catch(err){ showErr(tf('msg.projLoadFail','プロジェクト読込失敗: {err}',{err})); }
    return;
  }
  let fh;
  try{ [fh]=await showOpenFilePicker({types:[{description:t('fp.project','Non-Linear Mapperプロジェクト'),accept:{'application/octet-stream':['.nlmf','.bslm','.bsnm']}}]}); }
  catch(e){ return; }
  try{
    const pj=await readProjectText(await (await fh.getFile()).text(),fh.name); if(!pj) return;
    await applyOpenedProject(pj,fh);   // サーバーが書く保存先（ダブルクリックのファイル）は外れる＝以後は選んだハンドルへ
  }catch(err){ showErr(tf('msg.projLoadFail','プロジェクト読込失敗: {err}',{err})); }
}
// exe版: ダブルクリックで渡されたファイル(.nlmf)を起動時に開く。serve.py の /__openarg が中身と保存先の id を返す。
// FileSystemFileHandle は無いので、保存はサーバーが書く（_projTarget・/__project/save）。
let _nativeOpenTried=false;
async function openFromNativeArg(){
  if(_nativeOpenTried) return; _nativeOpenTried=true;   // 二重実行防止（bootReady/loadの両方から呼ばれても1回だけ）
  let info;
  try{ info=await (await fetch('__openarg',{cache:'no-store'})).json(); }catch(e){ return; }
  if(!info||(!info.ok&&!info.error)) return;   // 渡されたファイルは無い（ふつうの起動）
  if(info.error==='read-failed'){ showErr(tf('msg.projLoadFail','プロジェクト読込失敗: {err}',{err:t('msg.projUnreadable','ファイルを読めません')})); return; }
  const pj=await readProjectText(info.ok?info.text:'',info.name||''); if(!pj) return;   // 保存先は付けない＝空・壊れたファイルへ黙って上書きしない
  try{ await applyOpenedProject(pj,null,projTargetOf(info)); }catch(e){ showErr(tf('msg.projLoadFail','プロジェクト読込失敗: {err}',{err:e})); }   // 失敗したら保存先を外す（applyOpenedProject）
}
// inheritMissingClipsは撤去（箱ごと難易度別・2026-07-05確定）
async function loadDiff(f){ if(!f) return;
  _pv4Hist=-1;                               // 難易度切替後にプレビューを必ず再プッシュ（resetHistoryで履歴0に戻り再プッシュ検知漏れ→消える不具合の対策）
  stashCurrentDiff();                        // 切替前の編集内容をプロジェクトへ退避
  layerSel=new Set(); musicSelSet=new Set();
  const st=projDiffs[f.toLowerCase()];
  if(st){                                    // 編集データがあればそちらを採用
    currentDiffName=st.name||f; rawDiff=st.base; diffV3=!!st.v3;
    notes=st.notes||[]; bombs=st.bombs||[]; walls=st.walls||[]; arcs=st.arcs||[]; chains=st.chains||[]; lightEvents=st.lightEvents||[];
    if(st.sections){
      // 自己修復: 完全重複クリップ（旧ドロップ蓄積バグ）を検出したら除去し、フラットもクリップから作り直す
      const seen=new Set(), uniq=[];
      for(const s2 of st.sections){ const k2=[s2.label,s2.beat||0,s2.track||0,s2.len||4,s2._diffName||'',s2.lk||'n'].join('|');
        if(seen.has(k2)) continue; seen.add(k2); uniq.push(s2); }
      if(uniq.length!==st.sections.length){
        st.sections=uniq;
        const rb={notes:[],bombs:[],walls:[],arcs:[],chains:[],lightEvents:[]};
        for(const s2 of uniq){ if(s2.kind==='null') continue; const c=s2.content||{}, L2=s2.len||4, off=s2.beat||0, trr=s2.track||0;
          (c.notes||[]).forEach(n=>{ if(n.beat<L2) rb.notes.push({...n,beat:n.beat+off,_tr:trr}); });
          (c.bombs||[]).forEach(n=>{ if(n.beat<L2) rb.bombs.push({...n,beat:n.beat+off,_tr:trr}); });
          (c.walls||[]).forEach(o=>{ if(o.beat<L2) rb.walls.push({...o,beat:o.beat+off,_tr:trr}); });
          (c.arcs||[]).forEach(a=>{ if(a.b<L2) rb.arcs.push({...a,b:a.b+off,tb:a.tb+off,_tr:trr}); });
          (c.chains||[]).forEach(c3=>{ if(c3.b<L2) rb.chains.push({...c3,b:c3.b+off,tb:c3.tb+off,_tr:trr}); });
          (c.lights||[]).forEach(ev=>{ if(ev.beat<L2) rb.lightEvents.push({...ev,beat:ev.beat+off,_tr:trr}); }); }
        rb.lightEvents.sort((a,b)=>a.beat-b.beat);
        Object.assign(st,rb);
        notes=st.notes; bombs=st.bombs; walls=st.walls; arcs=st.arcs; chains=st.chains; lightEvents=st.lightEvents;
        console.warn('重複クリップを自己修復:',f);
      }
      if(hasActiveClips(st.sections)){
        // 読み込みは保存時の完全再現（ヘルバ様指示）: packLanes（レーン詰め直し）は行わない＝クリップの配置(track/beat)は保存のまま
        sections=structuredClone(st.sections); relinkDiffEdges();
        // クリップのcontentが正: 先にcontent→フラット合成＝中身は必ず自分のクリップに追従。
        // 旧実装は「packで配置を詰め直し→古い_trのフラットをcontentへ強制flush」の順だったため、
        // 拍範囲の重なる別クリップへ中身が丸ごと移動した（＝ヘルバ様報告「保存したらクリップ間で中身が移動する」の原因）
        const preChains=st.chains||[], preArcs=st.arcs||[];
        compileLayersToFlat();
        // 旧保存形式サルベージ: contentに無くフラットにだけ存在するチェイン/アークを拾ってクリップへ（従来の全量flushの本来の目的）
        const okey=o=>[+(o.b||0).toFixed(4),o.x,o.y,o.c,+(o.tb||0).toFixed(4),o.tx,o.ty].join(',');
        const haveC=new Set(chains.map(okey)), haveA=new Set(arcs.map(okey));
        const orphC=preChains.filter(c=>!haveC.has(okey(c))), orphA=preArcs.filter(a=>!haveA.has(okey(a)));
        if(orphC.length||orphA.length){
          chains.push(...structuredClone(orphC)); arcs.push(...structuredClone(orphA));
          alignNoteGroupTracks([...chains,...arcs]);
          _flatDirty=true; flushFlatEdits(); compileLayersToFlat();
          console.warn('旧形式のフラット残チェイン/アークをクリップへ回収:',orphC.length+orphA.length,'件',f);
        }
      } else if(st.sections){ sections=structuredClone(st.sections);   // クリップ無し: フラット直保持（compileで消さない）
        relinkDiffEdges(); }   // 配線もこの難易度の（空の）クリップへ張り直す。以前は前の難易度のクリップの id を指したままで、空の難易度へ戻ると「配線が切断中」で置けなかった（2026-10-27）
    }
    { // 幽霊制度廃止に伴う旧データ変換: チェーンの頭/尾と重なる隠しノーツ（旧仕様が notes に保持していた分）をチェーンへ吸収
      const g=absorbChainCompanionNotes(notes, chains);
      if(g){ if(st.sections&&hasActiveClips(st.sections)){ _flatDirty=true; flushFlatEdits(); }   // クリップにも書き戻し
        console.warn('旧仕様のチェーン随伴ノーツを吸収:',g,'件',f); }
    }
    selection.clear(); rebuild();   // 履歴は消さない＝難易度をまたいで1本で辿れる（各項目のdiffタグで戻り先が分かる・ヘルバ様指定 2026-07-17）
    stat(tf('msg.projStats','[project] BPM {bpm} ・ ノーツ{notes} ボム{bombs} 壁{walls} アーク{arcs} チェーン{chains}',{bpm:BPM,notes:notes.length,bombs:bombs.length,walls:walls.length,arcs:arcs.length,chains:chains.length}));
    if(mapCheckPanel) mapCheckPanel.diffChanged();   // 譜面チェックの結果は今の難易度の分だけ開く
    return; }
  // 編集データが無い＝ゼロから作る新しい難易度（箱は難易度ごとに独立=空のタイムラインから）
  currentDiffName=f; rawDiff=EMPTY_V3(); diffV3=true;
  notes=[];bombs=[];walls=[];arcs=[];chains=[];lightEvents=[];
  resetDiffSections();
  selection.clear(); rebuild(); stashCurrentDiff();   // 履歴は消さない（上と同じ理由）
  stat(tf('msg.newDiffStart','新しい難易度を開始: {name}',{name:f.replace(/Standard\.dat$/,'')}));
  if(mapCheckPanel) mapCheckPanel.diffChanged(); }
function stat(s){ document.getElementById('stat').textContent=(typeof s==='string')?t('m:'+s,s):s; }

function buildDiffJsonFor(st){
  const d=structuredClone(st.base);
  const sortB=(p,q)=>(p.b??p._time)-(q.b??q._time);
  const mC=st.chains||[];
  // 幽霊廃止: エディタはチェーン随伴ノーツを保持しない。実機仕様（チェーン頭にはcolorNoteが必要）は
  // 書き出し時にチェーンのデータから頭colorNoteを合成して満たす（尾はBS仕様上ノーツ無し）
  const mN=st.notes||[], mB=st.bombs||[], mW=st.walls||[], mA=st.arcs||[], mL=st.lightEvents||[];
  const chainHeadOut=mC.map(c=>({a:0,b:c.b,x:c.x,y:c.y,c:c.c,d:c.d===8?0:c.d}));
  const stripChainTuning=r=>{ if(!r) return r; const o={...r}; for(const k in CHAIN_RAW_KEYS) delete o[k]; return o; };   // cpm/la/s2d/fcp/csqu/td はエディタ専用値・.dat未出力
  // raw のうち書き出す形式の項目だけ（V2の項目名は _ で始まる・V3は始まらない）。V2の譜面のクリップをV3の難易度へ（逆も）
  // 読み込んだ時に、別の形式の項目名（_time や b 等）が混ざらないように
  const RF=(r,v3)=>{ if(!r) return null; let o=null; for(const k in r){ if((k[0]==='_')!==v3){ o=o||{}; o[k]=r[k]; } } return o; };
  const R3=o=>RF(o.raw,true), R2=o=>RF(o.raw,false);
  if(st.v3){
    d.colorNotes=[...mN.map(n=>({...(R3(n)||{a:0}),b:n.beat,x:n.x,y:n.y,c:n.c,d:n.d})),...chainHeadOut].sort(sortB);
    d.bombNotes=mB.map(n=>({...(R3(n)||{}),b:n.beat,x:n.x,y:n.y})).sort(sortB);
    d.obstacles=mW.map(o=>({...(R3(o)||{}),b:o.beat,x:o.x,y:o.y,d:o.dur,w:o.w,h:o.h})).sort(sortB);
    d.sliders=mA.map(a=>({...(R3(a)||{}),b:a.b,c:a.c,x:a.x,y:a.y,d:a.d,mu:a.mu??1,tb:a.tb,tx:a.tx,ty:a.ty,tc:a.tc??a.d,tmu:a.tmu??1,m:a.m??0})).sort(sortB);
    d.burstSliders=mC.map(c=>({...(stripChainTuning(R3(c))||{}),b:c.b,c:c.c,x:c.x,y:c.y,d:c.d,tb:c.tb,tx:c.tx,ty:c.ty,sc:c.sc??4,s:c.s??1})).sort(sortB);
    // 色のブースト（種類 5）は v3 では colorBoostBeatmapEvents（b・o）へ書く（2026-10-27）。v3 の basicBeatmapEvents の種類 5 は廃止された書き方で
    // （BSMG Wiki: 5 は v3 から専用の配列）、以前はここへ書いていた＝ゲームでブーストにならないおそれがあり、BS Map Check もライトの数に入れていた。
    // raw のうち別の配列の項目（ブーストから基本のライトへ変えた物の o・基本のライトや v4 から来た物の et・i・f）は書かない
    const omit=(r,ks)=>{ if(r) for(const k of ks) delete r[k]; return r; };   // R3 は新しい物を返す（raw 自体は変えない）
    d.basicBeatmapEvents=mL.filter(e=>e.et!==5).map(e=>({...(omit(R3(e),['o'])||{}),b:e.beat,et:e.et,i:e.i??0,f:e.f??1})).sort(sortB);
    { const bst=mL.filter(e=>e.et===5).map(e=>({...(omit(R3(e),['et','i','f'])||{}),b:e.beat,o:(e.i??0)>0}));
      // 土台（base）の colorBoostBeatmapEvents は、読み込んだ .dat を土台にしていた古い版のプロジェクトにだけ中身がある（NLM では見えない物）。以前と同じく
      // 書き出しに残す（同じ拍・同じオン/オフの物は1つ）。今の版の土台は空（EMPTY_V3）
      const old=Array.isArray(d.colorBoostBeatmapEvents)?d.colorBoostBeatmapEvents.filter(e=>e&&typeof e==='object'):[];
      const seen=new Set(bst.map(e=>e.b+'|'+e.o));
      d.colorBoostBeatmapEvents=[...old.filter(e=>!seen.has((+e.b||0)+'|'+(e.o===true||e.o===1))),...bst].sort(sortB); }
    d.bpmEvents=tempoParts.map(p=>({b:p.beat,m:p.bpm}));   // 曲中のテンポ変更（パート機能）。拍番号はそのまま・以降の絶対時刻だけ変わるBS標準の仕組み
    d.version=d.version||'3.2.0'; delete d._version;              // v3構造 → v3のversionを自動
    if(d.version==='3.2.0') return withLightTranslation(d);       // 3.2.0 で必須の lightTranslationEventBoxGroups（古い .nlmf の土台に無い）
  } else {
    const ns=mN.map(n=>({...(R2(n)||{}),_time:n.beat,_lineIndex:n.x,_lineLayer:n.y,_type:n.c,_cutDirection:n.d}));
    const bs=mB.map(n=>({...(R2(n)||{_cutDirection:0}),_time:n.beat,_lineIndex:n.x,_lineLayer:n.y,_type:3}));
    d._notes=[...ns,...bs].sort((p,q)=>p._time-q._time);
    d._obstacles=mW.map(o=>({...(R2(o)||{}),_time:o.beat,_lineIndex:o.x,_type:(o.y===2?1:0),_duration:o.dur,_width:o.w})).sort((p,q)=>p._time-q._time);
    d._events=mL.map(e=>({...(R2(e)||{}),_time:e.beat,_type:e.et,_value:e.i??0})).sort((p,q)=>p._time-q._time);
    d._version=d._version||'2.0.0'; delete d.version;            // v2構造 → v2のversionを自動
  }
  return d;
}
// ---- 保存フォーマットv2 ----
// アイテムをタプル配列で保存（キー名の反復と raw:null を排除 → v1比で約1/4サイズ）。
// raw は書き出しスプレッドで必要な「標準外フィールド」だけ抽出して保持。v1（オブジェクト形式）もそのまま読める。
const _ENC={
  notes:{k:'note',f:['beat','x','y','c','d']},
  bombs:{k:'bomb',f:['beat','x','y']},
  walls:{k:'wall',f:['beat','x','y','dur','w','h']},
  arcs:{k:'arc',f:['b','c','x','y','d','mu','tb','tx','ty','tc','tmu','m']},
  chains:{k:'chain',f:['b','c','x','y','d','tb','tx','ty','sc','s']},
  lights:{f:['beat','et','i','f']},
};
const _RAWSKIP={
  notes:['b','x','y','c','d','_time','_lineIndex','_lineLayer','_type','_cutDirection'],
  walls:['b','x','y','d','w','h','_time','_lineIndex','_type','_duration','_width'],
  arcs:['b','c','x','y','d','mu','tb','tx','ty','tc','tmu','m'],
  chains:['b','c','x','y','d','tb','tx','ty','sc','s'],
  lights:['b','et','i','f','o','_time','_type','_value'],   // o＝v3 の色のブースト（colorBoostBeatmapEvents）のオン/オフ。i が正（書き出しで i から書き直す）
};
_RAWSKIP.bombs=_RAWSKIP.notes;
function _rawX(raw,t){ if(!raw) return null; let o=null;   // rawから標準外フィールド（v3のangle等）だけ抽出
  for(const k2 in raw){ if(_RAWSKIP[t].includes(k2)) continue; o=o||{}; o[k2]=raw[k2]; }
  return o; }
function encArr(arr,t){ const d=_ENC[t];
  return (arr||[]).map(o=>{ const a=d.f.map(k2=>o[k2]??null); a.push(o._tr??null);
    const x=_rawX(o.raw,t); if(x) a.push(x); return a; }); }
function decArr(arr,t){ const d=_ENC[t];
  const ok=o=>{ if(t==='chains'&&o&&o.sc!=null&&!chainScOk(o.sc)) delete o.sc; return o; };   // 桁外れの分割数（ファイル由来）は省いたのと同じに＝3Dを作る所で固まらない
  return (arr||[]).map(o=>{ if(!Array.isArray(o)) return ok(o);   // v1（オブジェクト形式）はそのまま
    const it={}; if(d.k) it.kind=d.k;
    d.f.forEach((k2,i2)=>{ if(o[i2]!=null) it[k2]=o[i2]; });
    if(o[d.f.length]!=null) it._tr=o[d.f.length];
    it.raw=o[d.f.length+1]||null; return ok(it); }); }
const _CKEYS=['notes','bombs','walls','arcs','chains','lights'];
function encSec(s){ const c=s.content||{}, o={};
  for(const k2 of _CKEYS){ if((c[k2]||[]).length) o[k2]=encArr(c[k2],k2); }   // 空配列はキーごと省略
  return {...s,content:o}; }
function decSec(s){ const c=s.content||{}, o={};
  for(const k2 of _CKEYS) o[k2]=decArr(c[k2],k2);
  if('srcLbx' in s&&!(Number.isInteger(s.srcLbx)&&s.srcLbx>0&&s.srcLbx<=1e7)) delete s.srcLbx;   // 元の譜面のライトボックスの数（ファイル由来なので数として確かめる）
  if('srcNjs' in s&&!srcNjsOk(s.srcNjs)) delete s.srcNjs;   // 元の v4 の譜面の NJS の変化（ファイル由来なので形を確かめる）
  if('srcLabel' in s&&!srcLabelOk(s.srcLabel)) delete s.srcLabel;   // 元の譜面の難易度の名前（審査の指摘の見出しを読む表。ファイル由来）
  if('srcTp' in s&&!srcTpOk(s.srcTp)) delete s.srcTp;   // 拍を付け替える前の元の譜面のテンポ（C3。ファイル由来）
  s.content=o; return s; }
function _slimBase(st){ const b=structuredClone(st.base||{});
  for(const k2 of (st.v3?['colorNotes','bombNotes','obstacles','sliders','burstSliders','basicBeatmapEvents']:['_notes','_obstacles','_events']))
    if(Array.isArray(b[k2])) b[k2]=[];   // 書き出しで全置換される配列は保存不要（MEDIA由来のbase肥大対策）
  return b; }
function encDiff(st){ return {name:st.name,v3:!!st.v3,base:_slimBase(st),
  notes:encArr(st.notes,'notes'),bombs:encArr(st.bombs,'bombs'),walls:encArr(st.walls,'walls'),
  arcs:encArr(st.arcs,'arcs'),chains:encArr(st.chains,'chains'),lightEvents:encArr(st.lightEvents,'lights'),
  sections:(st.sections||[]).map(encSec)}; }
function decDiff(st){ if(!st) return st;
  st.notes=decArr(st.notes,'notes'); st.bombs=decArr(st.bombs,'bombs'); st.walls=decArr(st.walls,'walls');
  st.arcs=decArr(st.arcs,'arcs'); st.chains=decArr(st.chains,'chains'); st.lightEvents=decArr(st.lightEvents,'lights');
  st.sections=(st.sections||[]).map(decSec); return st; }
// ---- 保存で、この版が知らない最上位の項目を消さない（2026-12-13） ----
// 保存は状態から作り直すので、後の版が .nlmf に足した最上位の項目は、この版で開いて保存すると消えていた。
// 開く時に知らない項目を控え（_pjExtra）、保存の時にそのまま書き戻す（この版が書く項目が常に勝つ）。projSig・履歴には入れない（変わらない物）。
// ファイル由来の値なので画面には出さず、中身も見ない（書き戻すだけ）。控えるのは今の形（format 'nlmf'・version 2 以上）のファイルだけ
// （古い形式の知らない項目は、後の版の項目ではない）。大きすぎる物は控えない＝PJ_EXTRA_MAX（項目の数・1つの文字の長さ・合計）。
// PJ_KNOWN＝この版が書く・読む最上位の項目と、意図して捨てている古い項目（控えると蘇るので「知っている」に入れる）。
// **保存する最上位の項目を buildProjectText に足したら、ここにも足す**（足さないと、その項目を書かない時＝空の時に開いたファイルの古い値が蘇る）
const PJ_KNOWN=new Set(['format','version','savedAt','bpm','tempoParts','current','musicBeat','musicSegs','songDeleted',
  'noteRed','noteBlue','laserRed','laserBlue','markers','notesLanes','lightLanes','info','infoGraph','njsCfg','coverData',
  'chainCurveGlobal','chromaPalette','laneStates','view','analysis','review','graph','difficulties',
  'sections']);   // ここから下は捨てる古い項目: sections＝保存形式 v1 のトップレベルのクリップ（v2 で廃止・applyProject が移す）
const PJ_EXTRA_MAX={keys:64,keyLen:200,bytes:32*1024*1024};   // 控える項目の数・名前の長さ・値（JSON の文字数）の合計
let _pjExtra=[];   // [[項目の名前, 値]]（開いた時の値のまま・resetAllState で消す）
function pjExtraTake(pj){ const out=[];
  if(!pj||typeof pj!=='object'||pj.format!=='nlmf'||!(+pj.version>=2)) return out;
  let total=0;
  for(const k of Object.keys(pj)){
    if(PJ_KNOWN.has(k)) continue;
    if(k==='__proto__'||!k.length||k.length>PJ_EXTRA_MAX.keyLen||out.length>=PJ_EXTRA_MAX.keys){ console.warn('知らない項目を控えませんでした（名前・数の上限）'); continue; }
    const v=pj[k]; if(v===undefined) continue;
    let n=0; try{ n=JSON.stringify(v).length; }catch(_){ continue; }
    if(total+n>PJ_EXTRA_MAX.bytes){ console.warn('知らない項目を控えませんでした（大きさの上限）:',k.slice(0,40)); continue; }
    total+=n; out.push([k,v]); }
  return out; }
/** 保存する物（pj）に、開いた時に控えた知らない項目を足す。この版が書いた項目は上書きしない */
function pjExtraPut(pj){ for(const [k,v] of _pjExtra) if(!Object.prototype.hasOwnProperty.call(pj,k)&&!PJ_KNOWN.has(k)) pj[k]=v; return pj; }
function buildProjectText(){
  stashCurrentDiff();   // 現難易度のsectionsはdifficulties側に入る（v2はトップレベルsectionsの重複を廃止）
  const diffsOut={}; for(const k2 in projDiffs) diffsOut[k2]=encDiff(projDiffs[k2]);
  const outDiffs=exportDiffsSaved();   // 書き出される難易度（前の版のために書く派生値＝読まない・projSig に入れない）
  const coverData={}; for(const id in _coverB64) if(infoGraph.nodes&&infoGraph.nodes[id]) coverData[id]=_coverB64[id];   // カバー画像をbase64で同梱（存在ノードのみ）
  return JSON.stringify(pjExtraPut({format:'nlmf',version:2,savedAt:new Date().toISOString(),
    bpm:BPM,tempoParts,current:currentDiffName,musicBeat,musicSegs,songDeleted,noteRed:RED,noteBlue:BLUE,laserRed:LRED,laserBlue:LBLUE,markers,notesLanes,lightLanes,info:infoBase,infoGraph:infoGraphSaved(outDiffs),njsCfg,coverData,chainCurveGlobal,chromaPalette:_cpal,
    laneStates:{mute:[...layerMuteS],solo:[...layerSoloS],lock:[...layerLockS],   // レーンのミュート/ソロ/ロック状態も保存（ヘルバ様指摘）
      ...(editOnlyTr!=null?{editOnly:editOnlyTr}:{})},   // 単独編集のノーツのレーン（内部の段）。projSigには入れない＝切り替えただけでは未保存にしない（viewと同じ・2026-10-19）
    view:{beat:curAnim?curAnim.to:cur,span:tlSpan,b0:tlShownB0()},   // 再生位置（ジャンプの途中なら着地点）とNLEのズーム・表示位置（開いた時に復元）。projSigには入れない＝動かしただけでは未保存にしない（2026-10-06）
    analysis:songAna?songAna.save():undefined,   // 曲の解析の結果（無ければキーごと書かない）。projSig にも入れる＝名前の付け直しで未保存
    review:reviewPanel?reviewPanel.save():undefined,   // 審査の指摘・済みの印・返事（無ければキーごと書かない）。projSig にも入れる＝済み・返事で未保存
    graph:{...(graphIO||{}),...(graphIO&&graphIO.out?{out:{...graphIO.out,diffs:outDiffs}}:{}),edges:graphEdges,
      song:songNode?(({handle,...r})=>r)(songNode):null,
      extra:extraNodes.map(({handle,...r})=>r),
      altIns,altOuts,altSongs:altSongs.map(({handle,...r})=>r),activeUids},difficulties:diffsOut}));   // 知らない最上位の項目（後の版の物）は最後に足す（pjExtraPut）
}
// ---- 控え（js/project/backup.js・project_backup.py）と、置き場所の注意（js/project/save-place.js）の橋渡し（2026-12-17） ----
// 前の控えは、ブラウザの中の 3 世代（rotateBakIdb。exe は閉じると消え、戻す画面も無い）と、ダブルクリックで開いたファイルの隣の .bak だった
// （譜面のフォルダに置いていると .nlmf と一緒に消される）。どちらも、exe の隣の backup/ に残す今の控えに替えた
const projFileName=()=>projFileHandle?projFileHandle.name:_projTarget?_projTarget.name:_saveHint;
const projSongName=()=>String((infoBase&&infoBase._songName)||(songNode&&songNode.name)||'').slice(0,200);
var backups=null;   // var＝作る前に setDirtyLamp（起動の時）から参照されても TDZ で落ちない
backups=installBackups({t,tf,lang:()=>langCode,dirty:()=>_dirtyNow,sig:()=>_lastSig,playing:()=>playing,
  busy:()=>_opening>0||!!(pasteFollow||lightMove||wallStage||box||handleDrag||wallDrag||hdGrab)||!!document.querySelector('#dirtyDlgBg,#busyDlgBg,#updDlgBg'),
  refreshCover:refreshCoverIfNew,build:buildProjectText,name:projFileName,song:projSongName,target:()=>_projTarget?_projTarget.id:'',
  confirmDiscard:()=>confirmDiscard('switch'),openProject:openBackupProject,showOk,showErr});
const savePlace=installSavePlace({t,tf,outs:()=>{ const o=(infoGraph&&infoGraph.outs)||{}, act=infoGraph&&infoGraph.activeOut;
  return Object.keys(o).map(id=>({dir:id===act?outDirHandle:_outHandles[id],folder:String((id===act&&graphIO&&graphIO.out?graphIO.out.folderName:o[id].folderName)||'').trim()})).filter(x=>x.dir); }});
/** 自動の控えの前のカバー画像の読み込み: 前に読んだ画像のままなら読み直さない（数分ごとに大きな画像を読まない。画像を選び直すと参照が替わる） */
const _coverRead={};
async function refreshCoverIfNew(){
  const ids=Object.keys(_coverHandles).filter(id=>infoGraph.nodes&&infoGraph.nodes[id]);
  if(ids.every(id=>_coverB64[id]&&_coverRead[id]===_coverHandles[id])) return;
  await refreshCoverB64(); for(const id of ids) _coverRead[id]=_coverHandles[id]; }
const _wrote=new WeakMap();   // 保存先 → この回に書いた後の {size, mtime}（ほかで変えられていなければ、古い中身は前の保存の控えにある）
/** 上書きする前の古い中身を控える（この回にまだ書いていない・ほかで変わったファイルだけ）。控えられなくても保存は続ける */
async function backupOld(fh){ try{
  const f=await fh.getFile(), w=_wrote.get(fh); if(!f.size||(w&&w.size===f.size&&w.mtime===f.lastModified)) return;
  await Promise.race([backups.before(await f.text(),fh.name),new Promise(r=>setTimeout(r,5000))]); }catch(e){ console.warn('上書きする前の控え:',e); } }
/** exe: 保存先をネイティブのファイル選びで選ぶ（選んだ場所はサーバーの表へ・ここへは id と名前。選んだだけではファイルを作らない）。
 *  譜面のフォルダの中なら知らせて選び直せる → {id,name,folder,inMap} か null（やめた） */
async function pickSaveTarget(suggestedName=projFileName()||'project.nlmf'){
  const api=projApi();
  for(;;){
    let r=null;
    try{ r=await api.pick_project_save(suggestedName,_projTarget?_projTarget.id:''); }catch(e){ console.warn('ファイル選び:',e); showErr(tf('msg.saveFail','保存失敗: {err}',{err:e})); return null; }
    if(!r||!r.id) return null;   // キャンセル
    const tg=projTargetOf(r);
    // 「a.b」のような名前はファイル選びが .nlmf を足さず、足す前の名前で上書きを確かめた＝足した名前のファイルが前からあれば、ここで聞き直す（app.py の pick_project_save）
    if(r.exists&&!await askYesNo(tf('save.extExists','「{name}」はもうあります。上書きしますか？',{name:tg.name}),t('save.over','上書きする'),t('word.cancel','キャンセル'),true)) continue;
    const go=await savePlace.askNative(tg.name,tg.folder,tg.inMap,{existing:false});
    if(go==='keep') return tg;
    if(go==='cancel') return null;
  }
}
/** 保存先を選ぶ（選んだ所が譜面のフォルダの中なら知らせて、選び直せる）→ ハンドル か null（やめた） */
async function pickSaveFile(suggestedName=projFileName()||'project.nlmf'){
  for(;;){
    let fh;
    try{ fh=await showSaveFilePicker({suggestedName,
      types:[{description:t('fp.project','Non-Linear Mapperプロジェクト'),accept:{'application/octet-stream':['.nlmf']}}]}); }
    catch(e){ return null; }                 // キャンセル
    const go=await savePlace.ask(fh);
    if(go==='keep') return fh;
    await savePlace.dropEmpty(fh);           // ファイル選びが作った空のファイルを、譜面のフォルダに残さない
    if(go==='cancel') return null;
  }
}
// 保存 = .nlmf（開いたファイル・前に保存したファイルへ上書き。無ければ保存先を選ぶ）。saveAs=true で保存先を選択
// クリップが無くても保存する（2026-12-13・利用者の決定）: 以前は今の難易度のクリップが無いと「保存対象がありません」で止めていた（原作の頃から。今の難易度だけを
// 見ていた＝他の難易度にクリップがあっても止まった）。曲・解析・マーカー・INFO だけの作業も残す。空の新規も保存できる（開くと空のまま・余計なクリップは作らない）。
// 開くのに失敗した時は applyOpenedProject・openFromNativeArg が保存先を外す（途中まで読んだ中身で開いたファイルを上書きしない＝以前はこの止めが偶然それも防いでいた）
// 流れ（2026-12-17）: 保存先を決める（saveDest）→ 前の書き込みが終わるのを待つ（saveQueue）→ 中身を作って書く（saveRun）。
//  - 保存済みの基準は、書く中身を作った時の印（savedAs）。書いている間（古い中身を控える間・NAS で遅い時）の編集は未保存のまま。前は書き終わった時の中身を基準にしていて、ファイルに無い編集が保存済みになった
//  - 同じ保存先へは 1 つずつ書く: 続けて保存した時に、前の遅い書き込みが後から終わって、新しい中身を古い中身で上書きしない。待っている保存は 1 つにまとめる（中身は書く直前に作る＝後の編集も入る）。
//    別の保存先なら待たない（書き込みが固まった NAS から、別の場所へ逃がせるように）
//  - 保存先・名前は始めに控える（to）: 書いている間に別のプロジェクトを開いても、前のプロジェクトの中身は前のファイルへ。前は書く時の projFileHandle を見ていて、開いたファイルへ書き得た
let _saveAsk=null;            // 保存先を決めている途中の保存 {as,p}
const _saveQ=new Map();       // 書いている保存先（ハンドルかサーバーの保存先の id＝同じ場所はいつも同じ id）→ {tail:最後の書き込みの終わり, wait:まだ始まっていない保存}
const _saveRuns=new Set();    // 書いている途中の {no,sig:中身の印}（遅れて入った物の分は lateSync が印に足す）
let _saveNo=0, _savedNo=0;    // 中身を作った順の番号・基準にした番号（後に作った中身を書き終えた後で、前の書き込みが終わっても基準を戻さない）
/** 戻り値: 保存できたら true（キャンセル/失敗は false） */
function saveProject(saveAs=false){
  if(_saveAsk) return _saveAsk.as===saveAs?_saveAsk.p:_saveAsk.p.then(()=>saveProject(saveAs));
  const seq=_openSeq, ask={as:saveAs};
  ask.p=saveDest(saveAs).finally(()=>{ _saveAsk=null; }).then(to=>to?saveQueue(to.fh||to.target.id,()=>seq===_openSeq?saveRun(to):false,true):false);
  _saveAsk=ask; return ask.p; }
/** 同じ保存先 key への前の書き込みが終わってから run を始める。join＝まだ始まっていない物があれば、それに乗る */
function saveQueue(key,run,join){
  const q=_saveQ.get(key)||{tail:Promise.resolve(),wait:null}; _saveQ.set(key,q);
  if(join&&q.wait) return q.wait;
  const p=q.tail.then(()=>{ if(q.wait===p) q.wait=null; return run(); }); if(join) q.wait=p;
  const tail=q.tail=p.catch(()=>{}).then(()=>{ if(q.tail===tail) _saveQ.delete(key); });
  return p; }
/** 選んだファイルが、いま書いている保存先と同じなら、そのハンドル（選び直すたびに別のハンドルになる＝同じ列に並ばせる） */
async function saveSameFile(fh){
  for(const k of _saveQ.keys()) try{ if(k!==fh&&k.isSameEntry&&await k.isSameEntry(fh)) return k; }catch(_){}
  return fh; }
/** 保存先を決める → {fh,name}（ブラウザのファイル選び）か {target,name,over}（サーバーが書く保存先）・やめた時は null */
async function saveDest(saveAs){
  const seq=_openSeq;
  // サーバーが書く保存先（ダブルクリック・exe のファイル選び・落ちた後の復活）は、場所を聞かずにサーバーへ id で書く（上書き保存）。
  // 落ちた後に戻した保存先が、戻した後にほかで書き換えられていたら、黙って上書きせずに 1 回聞く（PROJECTS.place の changed・［上書きする］＝over）。
  // 保存先が譜面のフォルダの中なら、書く前に 1 回だけ知らせる（'other'＝別の場所を選び直す）。「名前を付けて保存」は新しい保存先を選ぶ
  let go='keep', over=false;
  const tg=_projTarget;
  if(!saveAs&&tg){
    let j=null; try{ j=await projPost('place',{target:tg.id}); }catch(_){}
    if(seq!==_openSeq) return null;
    if(!j||!j.ok) saveAs=true;   // 保存先が分からなくなった（サーバーの表に無い）＝場所を選ぶ
    else{
      tg.inMap=!!j.mapDir;
      if(j.changed){
        over=await askYesNo(tf('save.changed','「{name}」は、バックアップから戻した後に、ほかで書き換えられています。\n上書きしますか？',{name:tg.name}),
          t('save.over','上書きする'),t('place.other','別の場所に保存'),true);
        if(seq!==_openSeq) return null;
        if(!over) saveAs=true;
      }
      if(!saveAs) go=await savePlace.askNative(tg.name,tg.folder,tg.inMap);
    }
  }else if(!saveAs&&projFileHandle) go=await savePlace.ask(projFileHandle,{existing:true});
  if(go==='cancel'||seq!==_openSeq) return null;
  if(go==='other') saveAs=true;
  if(tg&&!saveAs) return {target:tg,name:tg.name,over};
  if(projApi()){   // exe: 新しい保存先もネイティブのファイル選びで（場所はサーバーの表へ＝落ちた後に戻した時も、そこへ上書きできる）
    const t2=await pickSaveTarget(); if(!t2||seq!==_openSeq) return null;   // キャンセル（前の保存先はそのまま）
    projFileHandle=null; _projTarget=t2;   // 名前を付けて保存＝以後は選んだ保存先へ
    return {target:t2,name:t2.name};
  }
  let fh=projFileHandle;
  if(saveAs||!fh){
    fh=await pickSaveFile(); if(fh) fh=await saveSameFile(fh); if(!fh||seq!==_openSeq) return null;   // キャンセル（前の保存先はそのまま）
    projFileHandle=fh; _projTarget=null;   // 名前を付けて保存＝以後は選んだ保存先へ
  }
  try{ await ensureRW(fh); }catch(err){ showErr(tf('msg.saveFail','保存失敗: {err}',{err})); return null; }
  return {fh,name:fh.name};
}
/** サーバーが .nlmf を書けなかった訳（serve.py の SaveError の種類）→ 画面の文 */
const SAVE_ERR={'bad-request':'保存する中身が正しく届きませんでした（元のファイルは変えていません）',
  'no-space':'保存先の空き容量が足りません（元のファイルは変えていません）',
  'denied':'ファイルが読み取り専用か、ほかのソフトが使っています（元のファイルは変えていません）。「名前を付けて保存…」で別の場所に保存できます',
  'write-failed':'保存先に書き込めません（元のファイルは変えていません）。「名前を付けて保存…」で別の場所に保存できます',
  'half':'書き込みの途中で失敗しました。元のファイルが壊れたかもしれません。「名前を付けて保存…」で別の場所に保存してください',
  'changed':'保存先のファイルが、ほかで書き換えられていました（元のファイルは変えていません）。もう一度保存すると、上書きするか聞きます',
  'not-found':'保存先が分からなくなりました（元のファイルは変えていません）。「名前を付けて保存…」で保存してください'};
const saveErrText=code=>SAVE_ERR[code]?t('save.err.'+code,SAVE_ERR[code]):String(code);
/** 今のプロジェクトの中身を作って to へ書く。中身と印は同じ瞬間に作る（間で待たない） */
async function saveRun(to){
  const seq=_openSeq, fh=to.fh;
  await refreshCoverB64(); if(seq!==_openSeq) return false;   // カバー画像をbase64化してから同梱（保存で画像が消えない）
  const text=buildProjectText(), song=projSongName(), o={no:++_saveNo,sig:null}; try{ o.sig=projSig(); }catch(_){}
  _saveRuns.add(o);
  try{
    let inMap=false;
    if(fh){
      await backupOld(fh);   // 上書き前の古い中身（この回に開いたファイルの最初の 1 回）
      const w=await fh.createWritable(); await w.write(text); await w.close();
      try{ const f=await fh.getFile(); _wrote.set(fh,{size:f.size,mtime:f.lastModified}); }catch(_){}
    }else{   // サーバーが書く（上書きする前の古い中身の控え・途中で落ちても元の中身を残す書き方は serve.py の PROJECTS.save）
      const j=await projPost('save',{target:to.target.id,text,song,...(to.over?{overwrite:true}:{})});
      if(!j||!j.ok) throw saveErrText((j&&j.error)||'?');
      inMap=!!j.mapDir;
    }
    showOk(tf('msg.projSaved','プロジェクト保存: {name}',{name:to.name}));
    const same=seq===_openSeq&&o.no>_savedNo;   // 書いている間に別のプロジェクトを開いた・新規にした・後の保存が先に終わった時は、今のプロジェクトの基準・控えの印に触らない
    backups.saved(text,to.name,song,same?o.sig:undefined);   // 保存した中身の控え（裏で送る＝保存は待たせない）
    if(same){ _savedNo=o.no; metaDirty=false; if(!fh) to.target.inMap=inMap; savedAs(o.sig); }
    return true;
  }catch(err){ showErr(tf('msg.saveFail','保存失敗: {err}',{err})); return false; }
  finally{ _saveRuns.delete(o); }
}
// ============ 未保存検知（ランプ＋終了/新規/開く時の確認・2026-09-27） ============
// 判定は「保存時点のプロジェクト内容」との比較＝Ctrl+Zで保存時点まで戻せばランプは消える。
// metaDirty は履歴に積まれる編集(snapshot)で立たない・Undoで戻らない等の穴があるため判定には使わない。
// projSig は buildProjectText と同じ項目を副作用なしで直列化したもの（保存されない選択・カメラ・savedAt・カバー画像本体、
// 保存はするが比べない再生位置とNLEのズーム(view)は除外）。
// 難易度は「フラット配列＋クリップ構成(content除く)」で統一表現＝難易度を切り替えただけでは変化しない
//（今の難易度で決まる物＝ノーツ・ライトの配線・物の並び・空の難易度の退避は比べない。下の _sigArr・projSig の注記）。
let _savedSig=null, _dirtyNow=false, _dirtyT=0, _inputSinceBase=false;
let _lastSig=null;   // 未保存の確認が最後に作った中身の印（自動の控えが「前の控えから変わったか」を見る＝そのために作り直さない）
// 物の並び順は比べない（2026-10-27）: 3Dで置いた物はフラットの末尾に足されるが、難易度を切り替えて戻るとクリップの順に作り直される
//（flatFromSections）＝中身が同じでも並びが変わり、切り替えて戻っただけで未保存になっていた。並びは、開く時もクリップの中身から作り直される。
// 並べ方（全順序。中身が同じ物どうしの順は結果に出ない）: 値の種類（数・文字・配列・物・その他）→ 数は大小・文字は文字の順・
// 配列は長さ→要素ごと・物は項目の数→項目ごとに名前→値。文字にしてから比べない（Chroma の譜面は同じ拍・種類のライトが多く、標準外の項目まで比べることが多い）
const _sigT=v=>typeof v==='number'?(v===v?0:4):typeof v==='string'?1:Array.isArray(v)?2:v===null?5:typeof v==='object'?3:typeof v==='boolean'?(v?7:6):8;
function _sigCmp(x,y){
  if(x===y) return 0;
  const tx=_sigT(x), ty=_sigT(y); if(tx!==ty) return tx-ty;
  if(tx<2) return x<y?-1:1;
  if(tx===2){ if(x.length!==y.length) return x.length-y.length;
    for(let i=0;i<x.length;i++){ const c=_sigCmp(x[i],y[i]); if(c) return c; } return 0; }
  if(tx===3){ const kx=Object.keys(x), ky=Object.keys(y); if(kx.length!==ky.length) return kx.length-ky.length;
    for(let i=0;i<kx.length;i++){ const p=kx[i], q=ky[i]; if(p!==q) return p<q?-1:1; const c=_sigCmp(x[p],y[q]); if(c) return c; } return 0; }
  return 0; }
const _sigArr=(arr,tp)=>{ const d=_ENC[tp]; return (arr||[]).map(o=>{ const a=d.f.map(k2=>o[k2]??null); const x=_rawX(o.raw,tp); if(x) a.push(x); return a; }).sort(_sigCmp); };
const _sigSec=s=>{ const {content,_diffName,...r}=s; return r; };
function projSig(){
  const dOut={};
  // 物もクリップも無い難易度は「無い」のと同じに扱う（まだ無い難易度を開くと空の退避が作られる＝開いただけで未保存にしない・2026-10-27）。
  // 今の難易度は後から上書きするので、空なら退避側の古い値も消す
  const put=(k2,st)=>{ const e={n:_sigArr(st.notes,'notes'),b:_sigArr(st.bombs,'bombs'),w:_sigArr(st.walls,'walls'),a:_sigArr(st.arcs,'arcs'),
    c:_sigArr(st.chains,'chains'),l:_sigArr(st.lightEvents,'lights'),s:(st.sections||[]).map(_sigSec)};
    if(Object.values(e).some(a=>a.length)) dOut[k2]=e; else delete dOut[k2]; };
  for(const k2 in projDiffs) put(k2,projDiffs[k2]);
  if(currentDiffName) put(currentDiffName.toLowerCase(),{notes,bombs,walls,arcs,chains,lightEvents,sections});   // 現難易度は退避前の生データが正
  return JSON.stringify({..._sigHead(),d:dOut});   // d は最後（sigRebase が頭だけを差し替える）
}
/** projSig の中身のうち、難易度（d）のほか全部。軽い（譜面の大きさに関係しない）＝遅れて入った物の差を見る lateSync もこれを使う */
function _sigHead(){
  const noH=o=>o?(({handle,...r})=>r)(o):null;
  // 書き出し先ミラー(graphIO.out)は INFOのUndo等で「値なし→空文字」に整えられる＝同じ意味なので揃えて比較（旧プロジェクトでの誤検知防止）
  const gio=graphIO?{...graphIO,out:graphIO.out?{...graphIO.out,folderName:graphIO.out.folderName||'',outDirName:graphIO.out.outDirName||'',outDirPath:graphIO.out.outDirPath||''}:graphIO.out}:{};
  const info=infoBase?{...infoBase,_beatsPerMinute:undefined}:null;   // BPMの写し（BPM変更で後から書き足される）はbpmで比較済み＝戻しても差分が残る誤検知を防ぐ
  // ノーツ・ライトの配線は、今の難易度のクリップの id を relinkDiffEdges が張り直した派生値（難易度を切り替えるとその難易度のクリップの id に変わる）。
  // クリップは d に全難易度の分が入っている＝比べない。入れていた時は、保存した時と違う難易度を開いているだけで未保存になった（2026-10-27）
  const edges=graphEdges.filter(e=>e.sig!=='notes'&&e.sig!=='lights');
  return {bpm:BPM,tempoParts,musicBeat,musicSegs,songDeleted,col:[RED,BLUE,LRED,LBLUE],markers,notesLanes,lightLanes,info,
    ig:{...infoGraph,cam:undefined},njsCfg,chainCurveGlobal,cpal:_cpal,lanes:[[...layerMuteS],[...layerSoloS],[...layerLockS]],
    ana:songAna?songAna.sig():undefined,   // 曲の解析の結果・付け直した名前（無ければキーごと無し＝解析していない旧プロジェクトの比較は変わらない）
    rv:reviewPanel?reviewPanel.save():undefined,   // 審査の指摘（無ければキーごと無し）
    graph:{...gio,edges,song:noH(songNode),extra:extraNodes.map(noH),altIns,altOuts,altSongs:altSongs.map(noH),activeUids}};
}
// ---- 開いた後に遅れて入る物（音源の名前・書き出し先の写しなど）を、利用者の編集と混ぜずに「保存済みの基準」へ足す（2026-12-17） ----
/** 基準 b（前に取った中身）に、遅れて入った物による差（p→a）だけを足した中身。p には利用者の編集が入っていることがある＝p と a で違う所だけを b に写す。
 *  その所を利用者も変えていた（b と p も違う）なら触らない（未保存のまま＝失うより安全な側）。並びは a に合わせる（元に戻した時に同じ文字になるように） */
function sigMerge(b,p,a){
  const S=JSON.stringify, obj=o=>!!o&&typeof o==='object'&&!Array.isArray(o), same=(x,y)=>x===y||S(x)===S(y);
  if(same(p,a)) return b; if(same(b,p)) return a;
  if(!(obj(b)&&obj(p)&&obj(a))) return b;
  const out=Object.create(null), has=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
  for(const k of new Set([...Object.keys(a),...Object.keys(b)])){
    const v=sigMerge(has(b,k)?b[k]:undefined,has(p,k)?p[k]:undefined,has(a,k)?a[k]:undefined); if(v!==undefined) out[k]=v; }
  return out; }
/** 中身の印 s（projSig の文字）に、頭（_sigHead の文字）の p→a の差を足す。projSig の文字でない物（控えから開いた時の基準など）はそのまま */
function sigRebase(s,p,a){
  const h=p.slice(0,-1)+',"d":'; if(s.startsWith(h)) return a.slice(0,-1)+',"d":'+s.slice(h.length);   // 頭をまだ変えていない（ふつうはこちら・譜面の分は読まない）
  try{ return JSON.stringify(sigMerge(JSON.parse(s),JSON.parse(p),JSON.parse(a))); }catch(_){ return s; } }
/** 開いた後に遅れて入る物が、保存する中身を変える所（途中で待たない処理 fn）を通す。変わった分だけを保存済みの基準と控えの印に足す＝それだけでは未保存にならず、
 *  待っている間の編集は未保存のまま。まだ触っていない間は要らない（基準は最初の操作の直前に取り直される＝dirtyInputStart） */
function lateSync(fn){
  if(!_inputSinceBase&&!_saveRuns.size){ fn(); return; }
  const p=JSON.stringify(_sigHead()); fn(); const a=JSON.stringify(_sigHead()); if(a===p) return;
  const f=s=>s?sigRebase(s,p,a):s;
  _savedSig=f(_savedSig); _lastSig=f(_lastSig); for(const o of _saveRuns) o.sig=f(o.sig); if(backups) backups.mapSig(f); }
function setDirtyLamp(on){
  on=!!on; if(on===_dirtyNow) return; _dirtyNow=on;
  const el=document.getElementById('dirtyLamp'); if(el) el.classList.toggle('on',on);
  if(backups) backups.dirtyChanged(on);   // 未保存になった＝自動の控えを数え始める・無くなった＝落ちた時に聞く印を消す
  try{ window.pywebview&&window.pywebview.api&&window.pywebview.api.set_dirty&&window.pywebview.api.set_dirty(on); }catch(_){}   // exe版: 閉じる時の確認要否をPython側へ
}
/** ファイルに書いた中身の印を「保存済み」の基準にする（保存成功）。書いている間に変わっていれば未保存のまま。ここから先は、ファイルと違えば必ず未保存＝操作の前でも基準を取り直さない */
function savedAs(sig){ if(sig==null){ markSaved(); return; } _savedSig=sig; _inputSinceBase=true; checkDirty(); }
/** 今の内容を「保存済み」の基準にする（新規・開いた直後） */
function markSaved(){ try{ _savedSig=projSig(); }catch(e){ _savedSig=null; } _inputSinceBase=false; setDirtyLamp(false); }
function checkDirty(){
  let sig; try{ sig=_lastSig=projSig(); }catch(e){ return _dirtyNow; }
  // 基準を取ってから利用者がまだ何も操作していない＝起動/読込直後の非同期な後処理（音源の自動接続等）による変化は基準へ吸収する
  if(!_inputSinceBase||_savedSig==null){ _savedSig=sig; setDirtyLamp(false); return false; }
  setDirtyLamp(sig!==_savedSig); return _dirtyNow;
}
setTimeout(markSaved,0);   // 起動直後の状態を基準に（モジュール初期化の完了後に実行される）// 操作の「開始」（編集ハンドラより先＝windowのcapture）で、基準取得後の初操作なら直前の状態を基準へ取り直す＝非同期の初期化完了分は吸収しつつ利用者の編集は漏らさない
function dirtyInputStart(){ if(_inputSinceBase) return; try{ _savedSig=projSig(); }catch(_){} _inputSinceBase=true; }
function checkDirtySoon(){ dirtyInputStart(); clearTimeout(_dirtyT); _dirtyT=setTimeout(checkDirty,500); }   // 操作が落ち着いてから比較（ドラッグ中などに重くしない）
for(const ev of ['pointerdown','keydown','dragenter']) addEventListener(ev,dirtyInputStart,{capture:true,passive:true});
for(const ev of ['pointerup','keyup','wheel','change','input','drop']) addEventListener(ev,checkDirtySoon,{capture:true,passive:true});
setInterval(()=>{ if(!playing) checkDirty(); },4000);   // 操作後に非同期で反映される変更（BPM測定の結果など）の拾い漏れ対策／操作前は基準の追従
addEventListener('beforeunload',e=>{ if(!window.pywebview&&checkDirty()){ e.preventDefault(); e.returnValue=''; } });   // ブラウザ版(serve.py)はブラウザ標準の確認で代用
/** 処理中の画面（曲データを読み込む・2026-10-27）: 題名・今していること・進み具合のバー。押せる物は無く、出ている間は裏のクリック・キーを止める
 *  （読み込みの途中で Ctrl+Z 等が動かないように）。0.25 秒より早く終わる時は見せない（ちらつかせない。止めるのは最初から）。
 *  処理が画面の描画を止めている間は何も描かれないので、文を変えたら await busyPaint() で一度描かせる */
function busyDialog(title){
  const bg=document.createElement('div'); bg.id='busyDlgBg';
  const dlg=document.createElement('div'); dlg.id='busyDlg'; bg.appendChild(dlg);
  const hd=document.createElement('div'); hd.className='bdTitle'; hd.textContent=title; dlg.appendChild(hd);
  const msg=document.createElement('div'); msg.className='bdMsg'; dlg.appendChild(msg);
  const bar=document.createElement('div'); bar.className='bdBar'; const fill=document.createElement('i'); bar.appendChild(fill); dlg.appendChild(bar);
  const onKey=e=>{ e.preventDefault(); e.stopPropagation(); };
  let keyOn=false; const keys=on=>{ if(on===keyOn) return; keyOn=on; if(on) addEventListener('keydown',onKey,true); else removeEventListener('keydown',onKey,true); };
  keys(true); document.body.appendChild(bg);
  const showT=setTimeout(()=>bg.classList.add('on'),250);
  return {
    set(text,frac){ msg.textContent=text; fill.style.width=Math.round(Math.max(0,Math.min(1,frac||0))*100)+'%'; },
    hide(h){ bg.style.display=h?'none':''; keys(!h); },   // 別の確認の画面（askYesNo）を出す間は隠す（キーもその画面へ通す）
    close(){ clearTimeout(showT); keys(false); bg.remove(); } };
}
/** 一度だけ画面を描かせてから続ける（次の描画の後。窓が隠れて描画が止まっていても 60ms で続ける） */
function busyPaint(){ return new Promise(r=>{ let d=false; const go=()=>{ if(!d){ d=true; r(); } };
  requestAnimationFrame(()=>setTimeout(go,0)); setTimeout(go,60); }); }
// ---- ライトがとても多い譜面の警告（2026-10-27・利用者の決定） ----
// 未保存の確認（checkDirty→projSig）は4秒ごとと操作の0.5秒後に、全難易度のライトを文字にして比べる＝ライトの数に比例して、その間だけ画面が止まる。
// 確認の間隔は変えない（未保存の確認の保険を弱めない）代わりに、プロジェクトを開いた時・曲データを読み込んだ時に目安を超えていたら1回知らせる。
// 目安 LIGHT_WARN_N は projSig の1回が 0.1 秒前後になる数。測った値（2026-10-27・このPC・ヘッドレスEdge・5難易度に等分・7回の中央値）:
//   ライト 10万→40ms・15万→53ms・20万→68ms・30万→105ms（customData なし）／10万→57ms・15万→90ms・20万→116ms・30万→171ms（customData あり＝V3 の Chroma の譜面）。
//   実際の譜面では Nobody's Christmas!（V3・customData あり・合計52.5万）が 0.4〜0.68秒（1個約1µs）、Deutschland（V2＝raw なし・合計43.6万）が 0.1〜0.24秒。
//   → customData のある V3 の譜面で 0.1 秒前後になる 15万 にした（customData の無い譜面では 0.05 秒ほど＝早めに知らせる側に倒した）
//   同じ日に projSig が物を並べ替えて比べるようにした（難易度を切り替えて戻っただけで未保存になる誤検知の直し）分、少し重くなった:
//   2難易度に等分した15万で、customData なし 67→74ms、同じ拍・種類のライトが8個ずつ並ぶ Chroma 風の customData あり 145→165〜185ms（他の検証と並んで動いていて揺れが大きい）
const LIGHT_WARN_N=150000;
/** 全難易度のライトの合計（今の難易度は退避前の生データ） */
function lightTotal(){ const curK=(currentDiffName||'').toLowerCase(); let n=0;
  for(const k in projDiffs){ if(k===curK||!projDiffs[k]) continue; n+=(projDiffs[k].lightEvents||[]).length; }
  return n+(curK?lightEvents.length:0); }
/** 目安を超えていれば警告を出す（急に出るので Enter では閉じない・Esc＝閉じる。#dirtyDlgBg＝「曲を解析しますか？」はこれが閉じるのを待つ） */
function lightHeavyWarn(){
  const n=lightTotal(); if(n<LIGHT_WARN_N) return false;
  if(document.querySelector('#dirtyDlg[data-dlg=lightHeavy]')) return true;   // 2重に出さない
  const bg=document.createElement('div'); bg.id='dirtyDlgBg';
  const dlg=document.createElement('div'); dlg.id='dirtyDlg'; dlg.dataset.dlg='lightHeavy'; bg.appendChild(dlg);
  const msg=document.createElement('div'); msg.className='ddMsg';
  msg.textContent=tf('dlg.lightHeavy','ライトが合計 {n} 個あります。\n編集中に一瞬止まることがあります（未保存の確認のため）。',{n:n.toLocaleString()});
  dlg.appendChild(msg);
  const row=document.createElement('div'); row.className='ddBtns'; dlg.appendChild(row);
  const done=()=>{ removeEventListener('keydown',onKey,true); bg.remove(); };
  const ok=document.createElement('button'); ok.type='button'; ok.className='pri'; ok.textContent=t('lk.ok','OK'); ok.addEventListener('click',done); row.appendChild(ok);
  const onKey=e=>{ if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); done(); return; }
    if(e.key==='Enter'||e.key===' ') e.preventDefault();   // 急に出るので Enter・Space では閉じない（他の急に出る確認と同じ）
    e.stopPropagation(); };   // 裏のショートカットを発火させない
  addEventListener('keydown',onKey,true);
  document.body.appendChild(bg);
  return true; }
/** はい/いいえの確認（見た目は未保存の確認と同じ）。はい=true。Esc=いいえ。safe＝元に戻せない事を聞く時: いいえの方を既定にする（Enter で進まない） */
function askYesNo(text,yesLabel,noLabel,safe=false){
  return new Promise(res=>{
    const bg=document.createElement('div'); bg.id='dirtyDlgBg';
    const dlg=document.createElement('div'); dlg.id='dirtyDlg'; bg.appendChild(dlg);
    const msg=document.createElement('div'); msg.className='ddMsg'; msg.textContent=text; dlg.appendChild(msg);
    const row=document.createElement('div'); row.className='ddBtns'; dlg.appendChild(row);
    const done=v=>{ removeEventListener('keydown',onKey,true); bg.remove(); res(v); };
    const mk=(label,cls,v)=>{ const b=document.createElement('button'); b.textContent=label; if(cls) b.className=cls; b.addEventListener('click',()=>done(v)); row.appendChild(b); return b; };
    const bYes=mk(yesLabel,safe?'':'pri',true), bNo=mk(noLabel,safe?'pri':'',false);
    const onKey=e=>{ if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); done(false); } else e.stopPropagation(); };   // 裏のショートカットを発火させない
    addEventListener('keydown',onKey,true);
    document.body.appendChild(bg); (safe?bNo:bYes).focus();
  });
}
/** 未保存があれば3択で確認。続行してよければ true。kind='quit'=終了 / 'switch'=新規・開く */
function confirmDiscard(kind){
  if(!checkDirty()) return Promise.resolve(true);
  const q=kind==='quit';
  return new Promise(res=>{
    const bg=document.createElement('div'); bg.id='dirtyDlgBg';
    const dlg=document.createElement('div'); dlg.id='dirtyDlg'; bg.appendChild(dlg);
    const msg=document.createElement('div'); msg.className='ddMsg';
    msg.textContent=t('dlg.dirtyMsg','保存していない変更があります。\n保存しますか？'); dlg.appendChild(msg);
    const row=document.createElement('div'); row.className='ddBtns'; dlg.appendChild(row);
    const done=v=>{ removeEventListener('keydown',onKey,true); bg.remove(); res(v); };
    const mk=(label,cls,fn)=>{ const b=document.createElement('button'); b.textContent=label; if(cls) b.className=cls; b.addEventListener('click',fn); row.appendChild(b); return b; };
    const bSave=mk(q?t('dlg.saveQuit','保存して終了'):t('dlg.saveCont','保存して続行'),'pri',async()=>{
      bg.style.display='none';   // 保存のファイル選択と重ならないように一旦隠す
      const ok=await saveProject(false);
      if(q&&ok) await backups.idle();   // この後アプリを閉じる＝保存の控えを送り終わるまで待つ（数秒で諦める）
      if(ok&&!checkDirty()) done(true); else bg.style.display='';   // 保存キャンセル/失敗＝続行しない（ダイアログに戻る）
    });
    mk(q?t('dlg.discardQuit','保存せずに終了'):t('dlg.discardCont','保存せずに続行'),'',()=>done(true));
    mk(t('word.cancel','キャンセル'),'',()=>done(false));
    const onKey=e=>{ if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); done(false); } else e.stopPropagation(); };   // 裏のショートカットを発火させない
    addEventListener('keydown',onKey,true);
    document.body.appendChild(bg); bSave.focus();
  });
}
// exe版: ウィンドウの×（Python側の closing がいつも止めてここを呼ぶ＝ランプが付く前の 0.5 秒の編集も confirmDiscard がその場で調べる。何も無ければすぐ閉じる）
// ---- 開発用の読み取り専用窓口（?dev=1 のブラウザ時のみ。tools/cdp.py の検証用）----
// 状態を「複製して返す」だけで、書き換え・保存・読込の機能は持たない。操作は本物のマウス/キー入力で行う。
if(NLM_DEV) window._dbgApp=Object.freeze({
  state:()=>({cur,BPM,lightMode,camMode,placeMode,playing,diff:currentDiffName,brush:{...brush},
    counts:{notes:notes.length,bombs:bombs.length,walls:walls.length,arcs:arcs.length,chains:chains.length,lights:lightEvents.length},
    sel:selection.size,undo:undoStack.length,redo:redoStack.length}),
  notes:()=>structuredClone({notes:notes.map(({raw,...r})=>r),chains:chains.map(({raw,...r})=>r)}),
  infoGraph:()=>structuredClone(infoGraph),
  booted:()=>_bootDone,   // 起動処理が最後まで終わったか（tools/cdp.py の起動待ち）
  dirty:()=>{ let same=null; try{ same=projSig()===_savedSig; }catch(_){} return {lamp:_dirtyNow,same,inputSinceBase:_inputSinceBase}; },
  sigPair:()=>({now:projSig(),saved:_savedSig}),   // 未保存判定の比較対象（誤検知の調査用。差分は呼び出し側で取る）
  /** 保存の最上位の項目（tests/e2e_project/test_unknown_keys.py 用）: この版が知っている項目の名前と、開いた時に控えた知らない項目の名前（値は返さない） */
  pjKeys:()=>({known:[...PJ_KNOWN],extra:_pjExtra.map(([k])=>k)}),
  aux:()=>({visible:auxGroup.visible,key:auxKey,show:auxShow}),
  /** プロジェクトの控え（tests/e2e_project/test_backup*.py 用）: 自動の控えの間隔・送った数・一覧の画面の様子・今の保存先 */
  backup:()=>structuredClone({...backups.dbg(),name:projFileName(),handle:!!projFileHandle,native:!!_projTarget,
    target:_projTarget?{id:_projTarget.id,name:_projTarget.name,folder:_projTarget.folder,inMap:_projTarget.inMap}:null}),
  /** 置いたら向きを反転（tests/e2e_edit/test_auto_flip.py 用）: 入/切・自動で決めた向きのままか（auto）・その時の向き・色・置く位置の拍 */
  autoFlip:()=>({on:autoFlipOn,auto:_af.d!=null&&brush.d===_af.d&&brush.c===_af.c,d:_af.d,c:_af.c,at:_af.at,ui:!!document.getElementById('tbAutoFlip')?.classList.contains('afOn')}),
  /** 操作のモード（tests/e2e_misc/test_cm_*.py 用）: 今のモード・入力の様子・分割・消す道具・飛んだ後か・今効くキーの並び・重なりの警告 */
  op:()=>({mode:opMode,input:cmInput.dbg(),snap:snapN(),cmSnap:{...cmSnap},delTool:!!delTool,camFree,lightMul,hitMuted,camMem:camMem.map(m=>!!m),box:box?{sticky:!!box.sticky}:null,
    light:{behav:lightBrush.behav,base:lightBrush.base,f:lightBrush.f},binds:Object.fromEntries(ACTIONS.map(a=>[a.id,effBinds(a.id).map(comboStr)])),
    conflicts:ACTIONS.filter(a=>_kfConflict(a.id)).map(a=>a.id+'|'+_kfConflict(a.id))}),
  /** ノーツの角度の微調整（raw.a）と、3D の傾き（度） */
  angles:()=>notes.map(n=>{ const m=meshes.find(x=>x.obj===n); return {beat:n.beat,x:n.x,y:n.y,a:(n.raw&&n.raw.a)||0,rot:m?Math.round(THREE.MathUtils.radToDeg(m.group.rotation.z)*100)/100:null}; }),
  /** 床の拍の線（tests/e2e_edit/test_floor.py 用）: 設定と、描いている線の色・太さ（NOTES・LIGHTING の順。beats＝拍ごと・sub＝分割の線の色） */
  beatLines:()=>{ const vb=viewBeat(), L=(m)=>[m.material.color.getHex(),m.scale.z];
    return {mode:beatLine,beats:beatPool.map((m,i)=>m.visible?{beat:Math.round((m.position.z/ZPB+vb)*1e6)/1e6,notes:L(m),light:L(laneBeatPool[i])}:null).filter(Boolean),
      sub:[subPool[0].material.color.getHex(),laneSubPool[0].material.color.getHex()]}; },
  /** 床の線と枠の下の端の場所（同上）: 実物の形の範囲 {y:[下,上], z:[手前,奥], x:[…]}。beat＝今の画面の拍の線（表示中の物・拍つき）・head＝再生ヘッドの赤い線・
   *  frame＝再生ヘッドの枠（今の画面の物）・mouse＝マウスの拍の黄色い線（出ていなければ null） */
  floorLines:()=>{ const vb=viewBeat(), B=(m)=>{ const b=new THREE.Box3().setFromObject(m); return {x:[b.min.x,b.max.x],y:[b.min.y,b.max.y],z:[b.min.z,b.max.z]}; };
    return {beat:(lightMode?laneBeatPool:beatPool).filter(m=>m.visible).map(m=>({beat:Math.round((m.position.z/ZPB+vb)*1e6)/1e6,...B(m)})),
      head:B(playFloorLine),frame:B(lightMode?_lRedFrame:pfNotes.children[0]),mouse:mouseLine.visible?B(mouseLine):null}; },
  /** 今の所を左クリックしたら起きる事（tests/e2e_edit/test_place_over.py 用）: act（over＝上書き・select・place・block＝置けない・null）と相手・ゴーストの表示とマス・
   *  上書きの予告で隠している物（shown＝描いていない部品のある物の数）・ブラシの控え（手で変えたかを見分ける）・beat＝置く拍 */
  place:()=>{ const b3=o=>o?{kind:o.kind,beat:o.beat??o.b,x:o.x,y:o.y}:null, hid=_overHid&&_overHid.group.children.every(c=>!c.visible)?_overHid.obj:null;
    return {beat:autoFlipBeat(),act:_plan.act,obj:b3(_plan.obj),ghost:ghost.visible&&editGroup.visible?{x:Math.round(1.5-(ghost.position.x-NOTE_DX)/LANE),y:Math.round((ghost.position.y-BASE_Y)/LAYER)}:null,
      hidden:b3(hid),shown:meshes.filter(m=>m.group.children.some(c=>!c.visible)).length,hover:hoverBox.visible,base:{..._bBase}}; },
  cam:()=>({pos:camera.position.toArray(),tgt:controls.target.toArray(),anim:!!curAnim,vwB}),   // 3Dカメラの位置・注視点と、先頭等への移動（イージング）中か
  swing:()=>({on:swingWarnOn,warned:[...swingWarnSet].map(n=>({beat:n.beat,x:n.x,y:n.y,c:n.c,d:n.d})),
    lamp:!!document.getElementById('swingLamp')?.classList.contains('on'),frames:swingPool.filter(g=>g.visible).length}),
  prev:()=>({playing:!!_pvPlay,id:_pvPlay?_pvPlay.id:null,connected:connectedNodeId('prev'),
    infoStart:infoBase?infoBase._previewStartTime:null,infoDur:infoBase?infoBase._previewDuration:null,leadInMs:getLeadInMs()}),
  audioPosAtBeat:(b,raw)=>audioPosAtBeat(b,!!raw),   // raw=丸めない（スペクトログラムの位置の照合用）
  /** 拍→秒（beatToTimeTM・曲頭＝拍0からの秒。PREVIEW の時計と同じ秒） */
  beatSec:b=>beatToTimeTM(+b),
  /** PREVIEW の3D（tests/e2e_misc/test_preview_tempo.py 用）: 受け取ったテンポの表・物（種類・拍・秒・長さの秒）・ライトの出来事（種類・拍・秒）と、
   * 最後に渡した時の履歴の数・テンポの指紋。プレビューを読み込む前は null */
  pv4:()=>_PV4&&_PV4._dbgObjs?structuredClone({..._PV4._dbgObjs(),on:pv4On,hist:_pv4Hist,tempoSig:_pv4Tempo,colorSig:_pv4Col}):null,
  /** 色（tests/e2e_misc/test_preview_colors.py 用）: 本体の6色（RED 等）と、色を持つ設定ノード（quickSetNode と同じ選び方）の id と色 */
  colors:()=>{ const id=setNodeIdOf(infoGraph), d=id?infoGraph.nodes[id].data:null;
    return {live:{red:RED,blue:BLUE,lred:LRED,lblue:LBLUE,lredB:LRED_B,lblueB:LBLUE_B},
      set:d?{id,red:d.red,blue:d.blue,lred:d.lred,lblue:d.lblue,lredB:d.lredB,lblueB:d.lblueB}:null}; },
  /** スペクトログラム（tests/e2e_nle/test_spectro_music.py 用）: 2D の帯に最後に貼った区間（拍・元の刻みのコマ u・画面の横 dx（CSS px）・段 L）と、
   * 元の1コマの秒・コマ数、3D の帯の行ごとの元の刻みのコマ（-1=音の無い所。中心の拍 cB の ±20拍を行数で等分した各行の中心）。
   * band は 3D の帯を最後に描き直した時点の物（中心の拍が 1/4拍動いた時・拍→音源の秒の対応が変わった時に描き直す） */
  spec:()=>structuredClone({spans:_specLast||[],hop:specHop,cols:specCols,
    band:_specWinCols?{cB:parseInt(_specWinKey,10)/4,cols:Array.from(_specWinCols)}:null}),
  /** 曲の解析（tests/e2e_nle/test_analysis.py 用）: 帯が出ているか・解析中の段階と進み具合・目盛りが変わったか・帯の上の知らせ・保存する中身・帯に描く文字 */
  analysis:()=>songAna?songAna.dbg():null,
  /** 審査の指摘（tests/e2e_misc/test_review.py 用）: 一覧が開いているか・項目（済み・返事・NLM の拍）・拍の無い行・読み込んだ物・選んでいる項目・一覧に出ている行・最後の知らせ・飛んだ結果 */
  review:()=>reviewPanel?reviewPanel.dbg():null,
  /** REPLAY の窓（tests/e2e_misc/test_replay.py 用）: 出しているか・一覧と再生のどちらか・一覧の行・開いているリプレイ・窓の状態（none/loading/ready/linked）・
   * 最後に届いたリプレイの時刻・送った位置を待っているか・endSec で止める秒・ズーム・知らせの文。nlm＝NLM の側の再生位置（秒）・再生中か・つないでいるか */
  replay:()=>replayPane?{...replayPane.dbg(),pvMode,nlm:{sec:beatToTimeTM(cur),beat:cur,playing,linked:!!rpLink,srcs:srcNs.length}}:null,
  /** REPLAY の「点を重ねる」（tests/e2e_misc/test_replay_marks.py 用）: 渡されているか・出しているか（同じ難易度）・NLE の印（最後の描画の時点・ページ座標px）・
   * 3D の輪（最後のフレームで見えている物＝物の種類・拍・列・段・色・段・色の値）・合わない出来事の数・3D のツールチップ */
  rpMarks:()=>{ const r=ndcv.getBoundingClientRect(), on=rpMarksOn(), M=on?rpMarksMatch():null;
    return structuredClone({has:!!rpMk,on,diff:rpMk?rpMk.diff:null,mode:rpMk?rpMk.mode:null,events:rpMk?rpMk.ev.notes.length+rpMk.ev.walls.length:0,
      marks:_rpRects.map(q=>({kind:q.kind,beat:q.beat,t:q.t,dim:q.dim,n:q.n,x:r.left+q.x,y:r.top+q.y,w:q.w,h:q.h})),
      rings:rpRingPool.filter(g=>g.visible).map(g=>({...g.userData.rp,mat:'#'+g.material.color.getHexString(),thick:g.geometry===(_rpRingGeo&&_rpRingGeo.thick),
        width:+(g.geometry.parameters.outerRadius-g.geometry.parameters.innerRadius).toFixed(3),outer:g.geometry.parameters.outerRadius,order:g.renderOrder,rainbow:g.geometry===(_rpRingGeo&&_rpRingGeo.rainbow),bands:g.geometry.parameters.bands||0})),
      specOrder:specBand.renderOrder,
      crosses:rpCrossPool.filter(g=>g.visible).map(g=>({...g.userData.rp,mat:'#'+_rpCross.mat.color.getHexString(),parts:g.children.length,
        dz:g.children.map(c=>+c.position.z.toFixed(3))})),
      unNotes:M?M.unNotes:0,unBombs:M?M.unBombs:0,tip3:_rpTip3,info:rpMarksInfo()}); },
  /** 3Dの選択（ノーツ類の種類・拍と、ライトの選択の数）。審査の指摘で飛んだ時の確かめ用 */
  selObjs:()=>({objs:[...selection].map(o=>({kind:o.kind,beat:o.beat??o.b})),lights:lightSelection.size}),
  /** タイムラインの審査の指摘の印（最後の描画の時点）: 項目の id とページ座標px の矩形 */
  reviewMarks:()=>{ const r=ndcv.getBoundingClientRect(); return _rvRects.map(q=>({id:q.id,x:r.left+q.x,y:r.top+q.y,w:q.w,h:q.h})); },
  /** 解析の帯（#anacv）の拍beatのx とセクション・細かい区切りの段の中央のy（ページ座標px） */
  anaScreen:beat=>songAna?songAna.screen(beat??cur):null,
  /** 構成の解析に送る at（拍 0, 0.25, … ごとの元の音源の秒。音の無い所は null） */
  anaAtGrid:()=>anaAtGrid(4),
  /** ライトの状況（自動ライティングの検証用）: 今の難易度のライトとライトのクリップ、各難易度の数 */
  lights:()=>structuredClone({lanes:lightLanes,locks:[...layerLockS],events:lightEvents.map(({raw,...r})=>r),
    clips:sections.filter(s=>secLk(s)==='l').map(s=>({label:s.label,track:s.track||0,beat:s.beat||0,len:s.len,n:((s.content||{}).lights||[]).length})),
    diffs:Object.fromEntries(Object.entries(projDiffs).filter(([,st])=>st).map(([k,st])=>[k,{notes:(st.notes||[]).length,lights:(st.lightEvents||[]).length,
      clips:(st.sections||[]).filter(s=>secLk(s)==='l').map(s=>({label:s.label,track:s.track||0,n:((s.content||{}).lights||[]).length}))}]))}),
  /** 譜面チェックに渡す入力（書き出しと同じ内容）の複製 */
  mapCheckInput:async()=>structuredClone(await collectMapCheckInput()),
  /** MEDIA ライブラリ（tests/e2e_nle/test_media_library.py 用）: 表示（グリッド/詳細）・列・並べ替え・絞り込み・件数・一覧の行（並んでいる順）・選択・
   * グリッドに出ているカード（並び順）・カタログ（記録したフォルダの状態・走査の進み具合）・ドラッグ中に入れる難易度 */
  lib:()=>structuredClone({...libView.dbg(), filter:libFilter.state(), active:libFilter.active(), condActive:libFilter.condActive(), condCount:libFilter.condCount(), count:libFilter.countText(),
    layout:libLayout.dbg(),
    panel:libFilter.isOpen(), cat:_libActiveCat?libDisp(_libActiveCat):null, playdata:libPlayState, pick:_dragPick,
    libs:libDirs.map(l=>({name:libDisp(l), native:!!l.native, id:l.id||null, asset:!!l.asset, state:l.native?l.state:(l.pending?'pending':'ok'),
      scanning:!!l.scanning, progress:l.progress||null, items:(l.items||[]).length, songs:(l.items||[]).filter(it=>it.entry).length,
      extra:(l.items||[]).filter(it=>it.extra).length, covers:(l.items||[]).filter(it=>it.coverURL).length}))}),
  /** アセット（tests/e2e_nle/test_media_assets.py 用）: 置く前の絵の入るレーン・描いた小さな絵の数・出ない時の案内の文 */
  assets:()=>structuredClone({ghost:_assetGhost&&{..._assetGhost,y:ndcv.getBoundingClientRect().top+_assetGhost.y},thumbs:assetThumbs.dbg(),empty:(e=>e&&e.style.display!=='none'?e.textContent:'')(document.getElementById('libEmpty'))}),
  /** 一覧の i 行目の列 id のセル（画面と同じ描き方の文字・ツールチップ・クラス・中のボタン） */
  libCell:(i,id)=>libView.cellOf(i,id),
  /** MEDIA のネットの情報・★の計算（tests/e2e_nle/test_media_library_net.py 用）: 全曲データの状態と取得を頼んだ回数・出どころの表示・
   * 🔍 の問い合わせ中の曲と押した結果・★のまとめての計算の進み具合（同時に送った数の最大・送った順）・計算の対象の数・環境設定の MEDIA タブの表示 */
  libOnline:()=>structuredClone(libOnline.dbg()),
  /** 画面の言語（言語パック・tests/e2e_misc/test_langpack.py 用）: 今の言語・設定・選べる言語・起動の時に i18n-boot.js が読めたか・辞書の数・言語パックの窓の様子 */
  lang:()=>structuredClone({code:langCode,setting:langSetting(),os:langOs,list:langList,boot:!!_langBoot,bootLang:_langBoot?_langBoot.lang:null,
    keys:Object.keys(LANG).length,dlg:langPack&&langPack.isOpen()?langPack.state():null}),
  /** 今の音源の songNode（名前・実際のパス。開き直した時の自動の読み込み用） */
  song:()=>songNode?{name:songNode.name||'',nativePath:songNode.nativePath||'',handle:!!songNode.handle}:null,
  /** カバー画像の補正（検証用）: 書き出しに繋がったカバーノードの補正設定と、カードの表示 */
  coverFit:()=>{ const cid=connectedNodeId('cover'), n=cid&&infoGraph.nodes[cid], el=cid&&infoWorldEl.querySelector(`.iGrp[data-node="${cid}"] .nCovFit`);
    return structuredClone({cid:cid||null,fit:(n&&n.data.fit)||null,card:el&&el.style.display!=='none'?el.querySelector('span').textContent:''}); },
  view:()=>nodeColMode,
  /** 音量（検証用・値の複製）: 環境設定の値・今の倍率（マスター・曲・ノーツ音・メトロノーム）・ミュージック音量の目盛り（0〜100 を 25 ごと） */
  vol:()=>({cfg:{...volCfg},master:masterGain.gain.value,music:gain.gain.value,notes:hitGain.gain.value,metro:metroGain.gain.value,
    musicScale:[0,25,50,75,100].map(musicVolGain)}),
  /** 3Dビューのマス(x=lineIndex,y=lineLayer)の画面座標（ページ座標px）。配置グリッドが出ている時のクリック位置に使う */
  cellScreen:(x,y)=>{ const p=cellPlanes.find(c=>c.userData.x===x&&c.userData.y===y); if(!p) return null;
    const v=p.getWorldPosition(new THREE.Vector3()).project(camera), r=cv.getBoundingClientRect();
    return {x:r.left+(v.x+1)/2*r.width, y:r.top+(1-v.y)/2*r.height, onScreen:Math.abs(v.x)<=1&&Math.abs(v.y)<=1}; },
  /** 3Dビューに表示中のオブジェクトの画面座標（ページ座標px。範囲選択の判定点と同じ）。クリック選択の位置に使う */
  objScreen:()=>{ const r=cv.getBoundingClientRect();
    return meshes.filter(m=>m.group.visible).map(m=>{ const o=m.obj, s=screenPosOf(m.group);
      return {kind:o.kind, beat:o.beat??o.b, x:o.x, y:o.y, c:o.c, tr:o._tr||0, sx:r.left+s.x, sy:r.top+s.y, inView:s.in, sel:selection.has(o)}; }); },
  /** ページ座標 (x,y) のマウスの下の物（objUnder と同じ拾い方・NOTES だけ）。アーク・チェーン・壁の上の点を探すのに使う */
  under:(x,y)=>{ const r=cv.getBoundingClientRect(), p=pointer.clone(); pointer.set(((x-r.left)/r.width)*2-1,-((y-r.top)/r.height)*2+1); const o=objUnder(); pointer.copy(p);
    return o?{kind:o.kind,beat:o.beat??o.b,x:o.x,y:o.y}:null; },
  /** ライトレーンli（0=左端）の拍beatの床の画面座標（ページ座標px。ライト範囲選択の判定点と同じ） */
  lightLaneScreen:(li,beat)=>{ const r=cv.getBoundingClientRect(), v=new THREE.Vector3(LANE_X0+li*LANE_DX,0.03,(beat-viewBeat())*ZPB).project(camera);
    return {x:r.left+(v.x+1)/2*r.width, y:r.top+(1-v.y)/2*r.height, inView:v.z<1}; },
  /** NLE（レイヤービュー）の拍beatのx と各帯・レーンの上端y（ページ座標px）。帯はキャンバスに直接描くのでDOMから取れない */
  nleScreen:beat=>{ const r=ndcv.getBoundingClientRect();
    return {x:r.left+lBeatToX(beat??cur), left:r.left, top:r.top, w:r.width, h:r.height, gut:LGUT,
      ruler:r.top, marker:r.top+LRULER-MKRH, tempo:r.top+LRULER-MKRH-TPRH, lanes:r.top+LRULER, laneH:laneHt('n'), laneHL:laneHt('l'),   // レーンの高さ（laneH＝ノーツ・laneHL＝ライト。2026-10-20〜別の高さ）
      notes:Array.from({length:notesLanes},(_,i)=>r.top+laneY('n',i)), lights:Array.from({length:lightLanes},(_,i)=>r.top+laneY('l',i)),
      eo:_eoBtns.map(b=>({t:b.t,x:r.left+b.x,y:r.top+b.y,w:b.w,h:b.h}))}; },   // 溝の単独編集の帯の押せる所（最後の描画の時点・窓の外は無い）
  /** NLEの状態（tests/e2e_nle の検証用）: 今の難易度のクリップ（位置と中身の数）・選択・分割モード・貼り付け・マーカー・レーンの状態・Music */
  nle:()=>structuredClone({clips:sections.filter(s=>s.kind!=='null').map(s=>({id:s.id,label:s.label,lk:secLk(s),track:s.track||0,beat:s.beat||0,len:s.len||4,
      link:s.link||null,par:!!s.linkParent,col:s.col??null,colHex:s.colHex||null,
      n:Object.fromEntries(Object.keys(_LCT).map(k=>[k,((s.content||{})[k]||[]).length]))})),
    sel:[...layerSel], razor:layerRazor, paste:layerPaste?{at:layerPaste.at,n:layerPaste.items.length}:null, clipboard:layerClipboard?layerClipboard.items.length:0,
    markers, lanes:{n:notesLanes,l:lightLanes}, mute:[...layerMuteS], solo:[...layerSoloS], lock:[...layerLockS], editOnly:editOnlyTr,
    music:{beat:musicBeat, segs:musicSegs, sel:[...musicSelSet], audio:!!audioBuf, dur:songDur}, hover:tlHoverBeat, snap,
    vp:(r=>({n:[r.top+laneTopOf('n'),r.top+laneTopOf('n')+laneVP('n')], l:[r.top+laneTopOf('l'),r.top+laneTopOf('l')+laneVP('l')]}))(ndcv.getBoundingClientRect()),   // 各グループの表示窓（ページ座標px。レーンが多いと窓の外はスクロールで隠れる）
    scroll:{n:laneScrN,l:laneScrL,maxN:laneMaxScroll('n'),maxL:laneMaxScroll('l')}}),   // 各グループの縦のスクロール量（px）と最大
  /** リンクしたクリップ（tests/e2e_nle/test_clip_link.py 用）: 全難易度のクリップ（難易度・位置・リンク・中身の数と相対拍の一覧）と、各難易度のフラットの数 */
  links:()=>{ const clips=[]; linkEachSec((s,dk,cur)=>{ if(s.kind==='null') return; const c=s.content||{};
      clips.push({dk,cur,id:s.id,label:s.label,lk:secLk(s),track:s.track||0,beat:s.beat||0,len:s.len||4,link:s.link||null,par:!!s.linkParent,col:s.col??null,colHex:s.colHex||null,
        n:Object.fromEntries(Object.keys(_LCT).map(k=>[k,(c[k]||[]).length])),
        notes:(c.notes||[]).map(o=>[o.beat,o.x,o.y,o.c,o.d]).sort((a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2]),
        lights:(c.lights||[]).map(o=>[o.beat,o.et,o.i]).sort((a,b)=>a[0]-b[0]||a[1]-b[1])}); });
    const curK=(currentDiffName||'').toLowerCase(), flats={};
    for(const k in projDiffs){ const st=k===curK?{notes,lightEvents}:projDiffs[k]; if(st) flats[k]={notes:(st.notes||[]).length,lights:(st.lightEvents||[]).length}; }
    if(curK&&!flats[curK]) flats[curK]={notes:notes.length,lights:lightEvents.length};
    const b=document.getElementById('lkBand');
    return structuredClone({clips,flats,band:b&&b.classList.contains('on')?{kind:b.dataset.lk,text:b.textContent}:null}); },
  /** 曲の音量補正: 値（dB）・再生へ反映済みの値（dB）・再生の音量部品の今の倍率 */
  songGain:()=>({db:getSongGainDb(),applied:_songGainApplied,param:songGain.gain.value}),
  /** NLE・Musicの表示窓（拍）: 左端・幅（ズーム）・手動スクロール中か・追従を始める位置（窓の中の割合） */
  tl:()=>({b0:tlShownB0(),span:tlSpan,manual:tlViewB0!=null,followAt:TL_FOLLOW_AT,seekHover:tlSeekHover}),
  /** NLE の目盛りの間引き（最後の描画）: 1拍の幅 ppb・一番大きい数字の幅 numW・数字と縦の線を何拍ごとに描いたか */
  ruler:()=>_rulerLast?{..._rulerLast}:null,
  /** 目盛りをつかんでいる間: 離したら再生するか（つかんでいなければ null） */
  grab:()=>hdGrab?{resume:hdGrab.resume,beat:hdGrab.b}:null,
  /** Musicレーン（ovcv）の拍beatのx と上端・高さ（ページ座標px） */
  musicScreen:beat=>{ const r=ovcv.getBoundingClientRect(), w=tlWindow(cur);
    return {x:r.left+TLGUT+((beat??cur)-w.b0)/w.span*(ovW-TLGUT), left:r.left, top:r.top, h:r.height}; },
  /** 3D編集の途中状態（tests/e2e_edit の検証用）: ギズモの種類・貼り付け追従・段階式の壁・ライトの選択（lightEventsの添字）とブラシ */
  edit:()=>structuredClone({gizmo:gizmoMode, pasteFollow:!!pasteFollow, lightMove:!!lightMove, wallStage:wallStage?wallStage.stage:null,
    lightSel:[...lightSelection].map(ev=>lightEvents.indexOf(ev)), lightBrush:{...lightBrush}, pie:pieOpen}),
  /** 今の難易度のボム・壁・アーク（notes() に無い種類）の複製 */
  objs:()=>structuredClone({bombs:bombs.map(({raw,...r})=>r), walls:walls.map(({raw,...r})=>r), arcs:arcs.map(({raw,...r})=>r)}),
  /** ギズモの表示中のハンドル（つまみ）と中心の画面座標（ページ座標px）。つまみのドラッグ位置に使う。hot＝今押すとつかむ矢印 */
  gizmoScreen:()=>{ const r=cv.getBoundingClientRect(), P=w=>{ const p=w.clone().project(camera);
      return {x:r.left+(p.x+1)/2*r.width, y:r.top+(1-p.y)/2*r.height, onScreen:Math.abs(p.x)<=1&&Math.abs(p.y)<=1&&p.z<1}; };
    return {visible:gizmo.visible, center:P(gizmoCenter), handles:gizmo.visible?gizmoHandles.filter(g=>g.visible).map(g=>{ const d=g.userData.arrow, size=g.userData.cube.visible;
      return {axis:d.axis, sign:d.sign, dir:[...d.dir], size, scale:g.scale.x, hot:g===_gizHot, ...P((size?g.userData.cube:g.userData.cone).getWorldPosition(new THREE.Vector3()))}; }):[],
    mini:chainGizmoHandles.length}; },   // mini=チェーン/アークの頭・尾のミニギズモの矢印の数
});
// 同期で 'ok' を返す＝Python側はJSが生きていることだけ確認して待たない（結果はquit_appで伝える）
window.__nlmAskQuit=()=>{
  if(document.getElementById('dirtyDlgBg')) return 'ok';   // 既にダイアログ表示中（×の連打）
  confirmDiscard('quit').then(ok=>{ if(ok){ try{ window.pywebview.api.quit_app(); }catch(_){} } });
  return 'ok';
};
// 書き出し = Info.dat + 各難易度 .dat を実ファイルとして生成（初回のみ .bsnm.bak バックアップ）
let njsCfg={};   // 難易度キー(小文字 例:hardstandard.dat) → {njs, offset} ユーザー編集値。未設定は既定（_DIFF_NJS）
const _DIFF_RANK={Easy:1,Normal:3,Hard:5,Expert:7,ExpertPlus:9};
const _DIFF_NJS={Easy:10,Normal:10,Hard:10,Expert:12,ExpertPlus:16};
function srcInfo(){ for(const [,v] of lineSrc){ if(v&&v.info) return v.info; } return null; }   // 読み込んだ元曲のInfo.dat（セッション保持）
// ユーザー編集(njsCfg)があればそれを、無ければ既定を返す
function njsOffExport(dnm){ const c=njsCfg[(dnm+'Standard.dat').toLowerCase()]||{}; return {njs:c.njs!=null?c.njs:(_DIFF_NJS[dnm]||16), offset:c.offset!=null?c.offset:0}; }   // njsCfg(取得/編集済み)のみ→無ければ既定。lineSrcフォールバックは廃止（全難易度が元曲に化ける問題の解消）
function njsOffCur(){ const dnm=(currentDiffName||'').replace(/Standard\.dat$/i,'').replace(/\.dat$/i,'')||'Hard';
  const c=njsCfg[(currentDiffName||'').toLowerCase()]||{}; return {njs:c.njs!=null?c.njs:(_DIFF_NJS[dnm]||16), offset:c.offset!=null?c.offset:0}; }
function setNjsCur(field,v){ const k=(currentDiffName||'').toLowerCase(); if(!k) return; (njsCfg[k]=njsCfg[k]||{})[field]=v; metaDirty=true;
  if(pv4On&&typeof pv4Push==='function') pv4Push(); refreshJdInfo(); }   // 飛来速度/オフセットの変更をプレビューへ即反映
// JD/RT（ゲームと同じ計算・mapcheck.jsのcalcHjdと同じ）。BPMはInfo.datの基準BPM＝テンポパートの影響を受けない
function jdInfoCur(){ const {njs,offset}=njsOffCur(), spb=60/BPM; let hjd=4;
  while(njs*spb*hjd>17.999) hjd/=2;
  if(hjd<1) hjd=1;
  hjd=Math.max(hjd+offset,0.25);
  return {jd:2*njs*spb*hjd, half:njs*spb*hjd, rt:spb*hjd*1000}; }   // jd=出現〜消失 / half=出現〜プレイヤー位置 / rt=ms
function refreshJdInfo(){ const el=document.getElementById('jdInfo'); if(!el) return;
  const j=jdInfoCur(); if(!isFinite(j.jd)){ el.textContent=''; return; }
  const v={jd:j.jd.toFixed(1),half:j.half.toFixed(1),rt:Math.round(j.rt)};   // 2段（上=JD/到達・下=RT）。難易度バーの幅を食わないよう小さく
  el.replaceChildren(...[tf('ui.jdInfo','JD {jd}m／到達 {half}m',v), tf('ui.rtInfo','RT {rt}ms',v)].map(s=>{ const d=document.createElement('div'); d.textContent=s; return d; })); }
// song.egg変換キャッシュ: 出力先フォルダに小さなマーカーを置き、音源が前回書き出しと同一なら
// 変換/コピーをスキップする（毎回ffmpegを起動しない・毎回でかいファイルを書き直さない）
async function readEggMark(dest){ try{ const fh=await dest.getFileHandle('.nlm-egg.json'); return JSON.parse(await (await fh.getFile()).text()); }catch(e){ return null; } }
async function writeEggMark(dest,mark){ try{ const fh=await dest.getFileHandle('.nlm-egg.json',{create:true}); const w=await fh.createWritable(); await w.write(JSON.stringify(mark)); await w.close(); }catch(e){} }
// 音源をFile相当({name,size,lastModified,arrayBuffer()})で返す。ネイティブ読込(handleなし)の場合は
// pywebview経由でバイトを取得してポリフィルする（ブラウザhandle経由/ネイティブpath経由の両方をexportMapへ透過）
async function getSongFileLike(){
  const songH=songNode&&songNode.handle;
  if(songH&&typeof songH.getFile==='function'){ try{ return await songH.getFile(); }catch(e){ return null; } }
  if(songNode&&songNode.nativePath&&window.pywebview&&window.pywebview.api&&window.pywebview.api.read_song_file){
    try{
      const j=await window.pywebview.api.read_song_file(songNode.nativePath);
      if(!j||!j.ok) return null;
      const buf=b64ToBuf(j.data);
      return {name:j.name,size:buf.byteLength,lastModified:(j.mtime||0)*1000,arrayBuffer:async()=>buf};
    }catch(e){ return null; }
  }
  return null;
}
/** 難易度の中身: 物（ノーツ・ボム・壁・アーク・チェーン）があれば n・ライトがあれば l。どちらも無ければ null＝書き出さない難易度。
 *  書き出す難易度はここだけで決める（collectExportDiffs＝実際に書き出す時・exportDiffs＝画面の判定）。配列の長さを見るだけ＝ライトが何万個でも軽い */
function diffBodyOf(st){ if(!st) return null;
  const has=k=>!!(st[k]&&st[k].length), n=has('notes')||has('bombs')||has('walls')||has('arcs')||has('chains'), l=has('lightEvents');
  return n||l?{n,l}:null; }
/** 書き出される難易度（OUT_DIFFS順の {dnm,n,l}）。今開いている難易度は退避前なので今の配列を見る（退避する条件は stashCurrentDiff と同じ） */
function exportDiffs(){ const curK=rawDiff?(currentDiffName||'').toLowerCase():'', out=[];
  for(const dnm of OUT_DIFFS){ const k=(dnm+'Standard.dat').toLowerCase();
    const b=diffBodyOf(k===curK?{notes,bombs,walls,arcs,chains,lightEvents}:projDiffs[k]); if(b) out.push({dnm,...b}); }
  return out; }
/** 保存用の「書き出される難易度」 {Hard:1,…}。前の版は設定ノードの難易度のチェック（infoGraph.nodes[].data.diffs →読み込みで graph.out.diffs へ写す）が
 *  1つも無いと書き出しを止める＝前の版で開いても書き出せるように、今の中身から作って両方に書く。今の版は読まない・作業中は持たない（編集のたびに変わる派生値＝
 *  持つと未保存のランプ・履歴に混ざる） */
function exportDiffsSaved(){ return Object.fromEntries(exportDiffs().map(d=>[d.dnm,1])); }
function infoGraphSaved(diffs){ const nodes={};
  for(const id in infoGraph.nodes){ const n=infoGraph.nodes[id]; nodes[id]=n.t==='set'?{...n,data:{...n.data,diffs}}:n; }
  return {...infoGraph,nodes}; }
// 書き出す難易度の.dat（中身のある Standard 難易度・OUT_DIFFS順）。譜面チェックも同じものを検査する
function collectExportDiffs(){
  const cutB=msegs().reduce((m,sg)=>Math.max(m,segEndBeat(sg)),0);   // Music終端で長さ固定
  const clip=arr=>cutB>0?(arr||[]).filter(o=>o.beat<=cutB+1e-6):(arr||[]);
  const diffFiles=[];
  for(const dnm of OUT_DIFFS){
    const st=projDiffs[(dnm+'Standard.dat').toLowerCase()]; if(!diffBodyOf(st)) continue;   // 無い・空は出さない
    const stX=cutB>0?{...st, notes:clip(st.notes),bombs:clip(st.bombs),walls:clip(st.walls),
      arcs:(st.arcs||[]).filter(a=>a.b<=cutB+1e-6),chains:(st.chains||[]).filter(c2=>c2.b<=cutB+1e-6),lightEvents:clip(st.lightEvents)}:st;
    diffFiles.push({dnm, name:dnm+'Standard.dat', json:buildDiffJsonFor(stX)});
  }
  return diffFiles;
}
// Info.dat（完全版・Beat Saber v2 Info）
function buildExportInfo(diffFiles, coverName){
  const b=infoJson||infoBase||{}, numv=(v,d)=>Number.isFinite(+v)?+v:d;
  return { _version:'2.1.0',
    _songName:b._songName||'', _songSubName:b._songSubName||'', _songAuthorName:b._songAuthorName||'', _levelAuthorName:b._levelAuthorName||'',
    _beatsPerMinute:BPM, _songTimeOffset:numv(b._songTimeOffset,0), _shuffle:numv(b._shuffle,0),
    // Shuffleはゲームで使われていない古い項目。BeatLeaderの基準（R1.B.2: 未使用または0）に合わせ、Shuffleが0なら周期も0で書く
    //（他のエディタや公式譜面は0.5を書くので、読み込んだ値をそのまま出すと常に違反になる）
    _shufflePeriod:numv(b._shuffle,0)!==0?numv(b._shufflePeriod,0):0,
    _previewStartTime:Math.round(eggOutSecOf(numv(b._previewStartTime,PREV_DEF.start))*1000)/1000,   // 試聴ノードは元音源の秒＝書き出す song.egg の秒へ（無音追加・Musicの配置ぶんずらす）
    _previewDuration:numv(b._previewDuration,PREV_DEF.dur),
    _songFilename:'song.egg', _coverImageFilename:coverName||b._coverImageFilename||'',
    _environmentName:b._environmentName||(srcInfo()||{})._environmentName||'DefaultEnvironment', _allDirectionsEnvironmentName:b._allDirectionsEnvironmentName||(srcInfo()||{})._allDirectionsEnvironmentName||'GlassDesertEnvironment',
    _difficultyBeatmapSets:[{ _beatmapCharacteristicName:'Standard',
      _difficultyBeatmaps:diffFiles.map(d=>{ const nj=njsOffExport(d.dnm); return { _difficulty:d.dnm, _difficultyRank:_DIFF_RANK[d.dnm], _beatmapFilename:d.name,
        _noteJumpMovementSpeed:nj.njs, _noteJumpStartBeatOffset:nj.offset }; }) }] };
}
// ---- 譜面チェック（BeatLeader基準）: 書き出すのと同じ.dat/Info.datの値を検査する ----
async function collectMapCheckInput(){
  if(!currentDiffName) return {error:t('mc.noChart','チェックする譜面がありません')};
  stashCurrentDiff(); applyInfoGraph();
  const diffFiles=collectExportDiffs();
  if(!diffFiles.length) return {error:t('mc.empty','チェックする中身がありません。ノーツかライトを置いてからもう一度チェックしてください（どちらか片方だけでもチェックできます）')};
  const info=buildExportInfo(diffFiles,'');
  let cover=null;   // 書き出しと同じく、書き出しノードに繋がったカバー画像ファイルを見る
  const covN=extraNodes.find(n=>n.kind==='cover'&&graphEdges.some(e=>e.sig==='cover'&&e.fromId===n.id&&e.toId==='out'));
  if(covN&&covN.handle){ try{ const r=await measureCoverFit(await covN.handle.getFile(),connectedCoverFit()); cover={w:r.w,h:r.h,name:r.name}; }catch(_){} }   // 補正の設定があれば補正後の寸法・名前で判定（書き出しと同じ計算）
  const sets=info._difficultyBeatmapSets||[], bms=sets.flatMap(s=>s._difficultyBeatmaps||[]);
  return { info:{bpm:info._beatsPerMinute, environment:info._environmentName, previewStart:info._previewStartTime, previewDuration:info._previewDuration},
    // NLM版BL評価リスト用（書き出すInfo.datの値そのまま。NLMはカラースキーム・必須MOD・難易度名を書かないので空になる）
    meta:{songName:info._songName, subName:info._songSubName, author:info._songAuthorName, mapper:info._levelAuthorName},
    infoRaw:{songTimeOffset:info._songTimeOffset, shuffle:info._shuffle, shufflePeriod:info._shufflePeriod,
      colorSchemes:info._colorSchemes||[], requirements:[...new Set(bms.flatMap(b=>(b._customData&&b._customData._requirements)||[]))]},
    // srcLightBoxes: 元の譜面のライトボックスのグループの数（4種類の EventBoxGroups の要素数の合計。ボックス・イベントの数ではない。NLM は読めず書き出しで消える＝BL評価リストがライトの判定 R10.A・R7.B を対象外にする。無ければ 0・2026-10-27）
    // NJS の変化: 元の v4 の譜面にあった物（読み込んだクリップの srcNjs）を、v4 と同じ形（njsEvents＋njsEventData）で json に足す＝BL評価リストが読む
    //（R1.B.8 のイージング・R9・R3.A.1 の重なりの NJS）。書き出す .dat（collectExportDiffs の json）には入れない＝ここで写しを作る
    diffs:diffFiles.map(d=>{ const nj=njsOffExport(d.dnm), st=projDiffs[d.name.toLowerCase()], ev=srcNjsOf(st&&st.sections);
      const json=ev?{...d.json, njsEvents:ev.map((e,i)=>({b:e[0],i})), njsEventData:ev.map(e=>({p:e[1],e:e[2],d:e[3]}))}:d.json;
      return {difficulty:d.dnm, json, njs:nj.njs, njsOffset:nj.offset, srcLightBoxes:srcLbxOf(st&&st.sections)}; }),
    audioDuration:eggLength(),   // 書き出す song.egg の長さ（無音追加・Musicの配置を反映。音源が無ければ null）
    cover };
}
// チェック結果の拍をクリック → その難易度へ切り替え、該当オブジェクトを選択してその拍へ移動（重複チェックの‹›と同じ流儀）
async function mapCheckJump(dn,o){
  if(!diffIsCurrent(dn)){
    switchDiffByIndex(OUT_DIFFS.indexOf(dn));
    for(let i=0;i<40&&!diffIsCurrent(dn);i++) await new Promise(r=>setTimeout(r,50));   // 難易度の読込（非同期）を待つ
    if(!diffIsCurrent(dn)) return;
  }
  if(playing) pause();
  const near=(a,b2)=>Math.abs((a||0)-b2)<1e-4, at=it=>near(it.beat??it.b,o.beat)&&it.x===o.x&&it.y===o.y;
  const pool=o.kind==='note'?[...notes.filter(it=>at(it)&&(o.c==null||it.c===o.c)),...chains.filter(at)]   // チェーンの頭は書き出し時に合成されるノーツ
    :o.kind==='bomb'?bombs.filter(at):o.kind==='wall'?walls.filter(at):o.kind==='arc'?arcs.filter(at):o.kind==='chain'?chains.filter(at):[];
  if(pool.length){ selection=new Set(pool.slice(0,1)); lightSelection.clear(); gizmoMode=pool[0].kind==='chain'?null:'move'; }
  seekEase(o.beat||0);   // カメラも着地点（再生ヘッド）へ寄る
  stat(tf('mc.jumped','{diff} の {beat} 拍目へ移動しました',{diff:dispDiff(dn),beat:Math.round((o.beat||0)*1000)/1000}));
}
// ---- 審査の指摘（2026-10-27・画面と状態は js/review/review-panel.js、形は review-txt.js・review-data.js） ----
// ここは本体との橋渡しだけ: 難易度の名前の表・付け替えた難易度の元のテンポ（C3）・飛ぶ・.txt の保存。保存は buildProjectText の review、
// 未保存の判定は projSig の rv、履歴は 'review'（読み込み・消す・済みの印・返事）。タイムラインの印は drawLayers の drawReviewMarks
/** 今の難易度の名前（Easy〜ExpertPlus。無ければ null） */
function curDiffDn(){ const k=(currentDiffName||'').toLowerCase(); return OUT_DIFFS.find(dn=>k===(dn+'standard.dat').toLowerCase())||null; }
/** 難易度のクリップの並び（今の難易度は今のクリップ） */
function diffSecsOf(dn){ return dn===curDiffDn()?sections:((projDiffs[(dn+'Standard.dat').toLowerCase()]||{}).sections||[]); }
/** 指摘の見出し・ファイル名を読む難易度の名前の表（曲データを読み込んだ時にクリップへ持たせた _difficultyLabel＝srcLabel） */
function reviewLabels(){ const out=[];
  for(const dn of OUT_DIFFS){ const s=diffSecsOf(dn).find(x=>x&&x.kind!=='null'&&typeof x.srcLabel==='string'&&x.srcLabel); if(s) out.push({label:s.srcLabel,difficulty:dn}); }
  return out; }
/** C3: 曲データを読み込んだ時に拍を付け替えた難易度の、元の譜面のテンポ（srcTp）。付け替えていなければ null */
function reviewRetime(dn){ const s=diffSecsOf(dn).find(x=>x&&x.kind!=='null'&&srcTpOk(x.srcTp)); return s?s.srcTp:null; }
/** 指摘の位置（NLM の拍）へ: その難易度へ切り替え、±0.01拍の物（無ければ ±1/16拍の一番近い物。範囲は中の物）を選んで移動。
 * ノーツ類が無ければ同じ探し方でライトを選ぶ。ロック・単独編集の外・リンクの子の物は選ばない（数だけ返す） */
async function reviewJump(dn,spots){
  if(!diffOptOf(dn)) return {kind:'nodiff'};
  if(!diffIsCurrent(dn)){
    switchDiffByIndex(OUT_DIFFS.indexOf(dn));
    for(let i=0;i<40&&!diffIsCurrent(dn);i++) await new Promise(r=>setTimeout(r,50));   // 難易度の読込（非同期）を待つ
    if(!diffIsCurrent(dn)) return {kind:'fail'};
  }
  if(playing) pause();
  flushFlatEdits();
  const pool=[];
  for(const o of notes) pool.push({beat:o.beat,ref:o});
  for(const o of bombs) pool.push({beat:o.beat,ref:o});
  for(const o of walls) pool.push({beat:o.beat,ref:o});
  for(const o of arcs) pool.push({beat:o.b,ref:o});
  for(const o of chains) pool.push({beat:o.b,ref:o});
  let r=rvPickTargets(pool,spots), light=false, locked=0;
  if(r.kind==='none'){ const r2=rvPickTargets(lightEvents.map(ev=>({beat:ev.beat,ref:ev})),spots); if(r2.kind!=='none'){ r=r2; light=true; } }
  if(light){ selection.clear(); lightSelection=new Set(r.refs); gizmoMode=null; }
  else { const ok=r.refs.filter(o=>!objLockedN(o)); locked=r.refs.length-ok.length;
    selection=new Set(ok); lightSelection.clear(); gizmoMode=ok.some(o=>o.kind!=='chain')?'move':null; }
  seekEase(r.seek);   // カメラも着地点（再生ヘッド）へ寄る
  return {kind:r.kind,light,n:r.refs.length,locked,seek:r.seek,delta:r.delta};
}
/** 書き出した .txt の保存: 書き出しの出力フォルダ（INFO の書き出しノードで選んだフォルダ。譜面のフォルダの1つ上＝譜面の zip に入らない）へ。
 * 無ければダウンロード。exe 版は app.py の _WRITE_EXTS（.txt）と許可済みの出力フォルダの中だけ書ける */
async function reviewSaveTxt(name,text){
  if(outDirHandle){
    try{ const fh=await outDirHandle.getFileHandle(name,{create:true}); const w=await fh.createWritable(); await w.write(text); await w.close();
      return {ok:true,where:(outDirHandle.name?outDirHandle.name+'/':'')+name}; }
    catch(err){ return {ok:false,err:String(err&&err.message||err)}; }
  }
  try{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([text],{type:'text/plain'})); a.download=name; a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),2000); return {ok:true,download:true}; }
  catch(err){ return {ok:false,err:String(err&&err.message||err)}; }
}
var reviewPanel=null;   // var＝作る前に resetAllState・projSig・loadLang 等から参照されても TDZ で落ちない（songAna と同じ）
reviewPanel=installReviewPanel({t,tf,dispDiff,stat,
  curDiff:curDiffDn, diffs:()=>OUT_DIFFS.map(dn=>({dn,has:!!diffOptOf(dn)})), labels:reviewLabels, retime:reviewRetime, jump:reviewJump,
  snapshot:()=>snapshot('review'), dirty:()=>{ metaDirty=true; }, collect:collectMapCheckInput, rating:()=>ratingClient,
  saveTxt:reviewSaveTxt, outBase:()=>((graphIO&&graphIO.out&&graphIO.out.folderName)||(infoBase&&infoBase._songName)||'NLM')});
/** タイムライン（NLE の数字の帯の下の方）の審査の指摘の印。今の難易度の分だけ。重さの色・済みは薄く・選んでいる指摘は縦の線（範囲は帯） */
const _rvRects=[];   // 印の当たり判定（最後の描画の時点・キャンバスの px）
const RV_SEV_COL={X:'#ff5a6a','?':'#f0a03c',S:'#5aa8ff',N:'#a0a6b0','':'#f2c94c'};
function drawReviewMarks(bx,ms,up){
  _rvRects.length=0;
  if(!ms||!ms.length) return;
  // 数字の帯の下端（数字は上の方に描いてある）。REPLAY の点の印がある時（up）は上の段へ少し小さく（下の段を REPLAY の印に空ける＝重なっても両方読める）
  const bot=LRULER-MKRH-TPRH-(up?5:0), hw=up?3.5:4, th=up?7:8, tb=up?1.5:1, hy=up?8:10, hh=up?6.5:10;   // hy・hh＝当たり判定の上端（bot から）と高さ（up の時は下の段の REPLAY の印と重ならない）
  ndg.save(); ndg.beginPath(); ndg.rect(LGUT,0,ndW-LGUT,ndH); ndg.clip();
  const curM=[];
  for(const m of ms){ const col=RV_SEV_COL[m.sev||'']||RV_SEV_COL[''];
    ndg.globalAlpha=m.done?0.35:1; ndg.fillStyle=col;
    for(const s of m.spots){ const xa=bx(s.a);
      if(s.b!=null){ const xb=Math.max(bx(s.b),xa+3); if(xb<LGUT-4||xa>ndW+4) continue;
        ndg.beginPath(); if(up) ndg.roundRect(xa,bot-5.5,xb-xa,3.5,1.75); else ndg.roundRect(xa,bot-6,xb-xa,4,2); ndg.fill();
        ndg.beginPath(); ndg.moveTo(xa,bot-(up?7.5:9)); ndg.lineTo(xa,bot-tb); ndg.lineWidth=1.5; ndg.strokeStyle=col; ndg.stroke();
        _rvRects.push({id:m.id,x:xa-3,y:bot-hy,w:xb-xa+6,h:hh}); }
      else { if(xa<LGUT-5||xa>ndW+5) continue;
        ndg.beginPath(); ndg.moveTo(xa-hw,bot-th); ndg.lineTo(xa+hw,bot-th); ndg.lineTo(xa,bot-tb); ndg.closePath(); ndg.fill();
        _rvRects.push({id:m.id,x:xa-5,y:bot-hy,w:10,h:hh}); } }
    if(m.cur) curM.push(m); }
  ndg.globalAlpha=1;
  for(const m of curM){ const col=RV_SEV_COL[m.sev||'']||RV_SEV_COL[''];   // 選んでいる指摘: レーンの上にも位置を出す（範囲は薄い帯）
    for(const s of m.spots){ const xa=bx(s.a);
      if(s.b!=null){ const xb=Math.max(bx(s.b),xa+2); ndg.fillStyle=col; ndg.globalAlpha=0.10; ndg.fillRect(xa,LRULER,xb-xa,ndH-LRULER); ndg.globalAlpha=1; }
      ndg.strokeStyle=col; ndg.lineWidth=1; ndg.setLineDash([4,3]); ndg.beginPath(); ndg.moveTo(Math.round(xa)+0.5,LRULER); ndg.lineTo(Math.round(xa)+0.5,ndH); ndg.stroke(); ndg.setLineDash([]); } }
  ndg.restore();
}
const reviewMarkAt=(sx,sy)=>{ for(let i=_rvRects.length-1;i>=0;i--){ const r2=_rvRects[i]; if(sx>=r2.x&&sx<=r2.x+r2.w&&sy>=r2.y&&sy<=r2.y+r2.h) return r2; } return null; };
// ---- 曲の解析（テンポの推定・構成の解析・2026-10-19）: 画面・通信・保存の形は js/analysis/song-analysis.js、解析は serve.py の /__analysis/* ----
// ここは本体の状態との橋渡しだけ（目盛り・at・BPMと無音追加の適用・マーカー・移動）。帯はスペクトログラムの箱の上の段（#anaPane）
/** 目盛り＝解析した時と比べる値（BPM・無音追加・テンポパート・Musicの配置・音源の名前）。変われば帯に「解析し直してください」 */
function anaGrid(){ return {bpm:BPM,leadMs:getLeadInMs(),tp:tempoParts.map(p=>[p.beat,p.bpm]),mb:musicBeat,
  ms:musicSegs?musicSegs.map(s=>[s.beat,s.off,s.dur]):null,song:(songNode&&songNode.name)||''}; }
/** 構成の解析に送る at: NLM の拍 0, 1/sub, 2/sub … ごとの元の音源の秒（Musicの配置・カット・無音追加・テンポパートを考慮＝audioPosAtBeat）。曲末まで・音の無い所は null */
function anaAtGrid(sub){ let e=0; for(const sg of msegs()) e=Math.max(e,segEndBeat(sg));
  const n=Math.floor(e*sub+1e-6), at=[];
  for(let k=0;k<=n;k++){ const p=audioPosAtBeat(k/sub,true); at.push(p==null?null:Math.round(p*1000)/1000); }
  return at; }
/** BPM と無音追加を丸めずにそのまま戻す（'tempo' の履歴の差し戻し用。setBPMv は 0.01 に丸めるため） */
function anaSetTempoRaw(bpm,off){
  if(+bpm>0&&bpm!==BPM){ BPM=+bpm; refreshJdInfo(); if(infoBase){ infoBase._beatsPerMinute=BPM; infoDirty=true; applyInfoChain(); }
    offset=beatToTimeTM(cur); if(playing) pause(); if(audioBuf) buildWaveData(); }
  if(songNode&&off!=null&&isFinite(off)&&off!==songNode.offset){ songNode.offset=+off; if(audioBuf) buildWaveData(); if(pv4On&&typeof pv4Push==='function') pv4Push(); }
  refreshMusicHdr(); }
/** テンポの推定の「適用」（BPM・無音追加の欄と同じ値の入れ方。1回の Ctrl+Z で両方戻る） */
function anaApplyTempo(bpm,leadMs){ snapshot('tempo'); setBPMv(bpm); setLeadInMs(leadMs); refreshMusicHdr(); }
/** BPM と無音追加をこの値にした時、曲の頭（書き出す song.egg の頭）から最初の音が鳴るまでの秒。Music の開始位置・分割・トリムも数える（musicPieces と同じ並べ方）。音源が無い・全部無音なら null */
let _sndFor=null, _sndBlocks=null;
function anaFirstSound(bpm,leadMs){ if(!audioBuf) return null;
  if(_sndFor!==audioBuf){ _sndFor=audioBuf; _sndBlocks=soundBlocks(Array.from({length:audioBuf.numberOfChannels},(_,i)=>audioBuf.getChannelData(i)),audioBuf.sampleRate); }   // 音源ごとに 1 回だけ見る
  const off0=-leadMs/1000; let best=null;
  for(const sg of (musicSegs||[{beat:musicBeat,off:0,dur:songDur-off0}])){ const s=off0+sg.off, h=nextSoundSec(_sndBlocks,Math.max(0,s));
    if(h==null||h>=s+sg.dur) continue;
    const at=tpBeatToSec(Math.round(bpm*100)/100,tempoParts,sg.beat)+h-s; if(best==null||at<best) best=at; }
  return best; }
/** ノーツ・ライト等がどれかの難易度にあるか（適用の画面の注意書き用） */
function anaHasChart(){ const has=st=>!!st&&['notes','bombs','walls','arcs','chains','lightEvents'].some(k=>(st[k]||[]).length>0);
  return has({notes,bombs,walls,arcs,chains,lightEvents})||Object.values(projDiffs).some(has); }
/** 帯のクリック＝その拍へ（表示の窓は動かさない・再生中ならその拍から続ける）。押してから動かせる目盛りは、押した時に headGrab を呼ぶ（動かすたびにこれを呼ぶと音が細切れになる） */
function anaSeek(b){ headJump(b); }
/** セクションの頭へ名前付きのマーカー。書き出したマーカーには ana=書き出した時の名前 を持たせ、手で名前を変えていなければ次の書き出しで名前を直す。
 * 同じ位置にある他のマーカーは変えない。1回の Ctrl+Z で戻る */
function anaExportMarkers(items){ const plan=[]; let skipped=0;
  for(const it of items){ const b=Math.max(0,+it.beat||0), ex=markers.find(m=>Math.abs(m.beat-b)<1e-6);
    if(!ex){ if(!plan.some(p=>!p.m&&Math.abs(p.beat-b)<1e-6)) plan.push({beat:b,name:it.name}); }
    else if(typeof ex.ana==='string'&&ex.name===ex.ana){ if(ex.name!==it.name) plan.push({m:ex,name:it.name}); }
    else skipped++; }
  const added=plan.filter(p=>!p.m).length, updated=plan.length-added;
  if(plan.length){ snapshot('node');
    for(const p of plan){ if(p.m){ p.m.name=p.name; p.m.ana=p.name; } else markers.push({beat:p.beat,name:p.name,ana:p.name}); }
    markers.sort((a,b)=>a.beat-b.beat); _mkSeq=Math.max(_mkSeq,markers.length); metaDirty=true; }
  return {added,updated,skipped}; }
// ---- 解析からクリップを作る（2026-10-19・確認の画面は js/analysis/ana-clips.js・入口は解析の帯の右クリック／溝の「⋯」） ----
// 帯の区間どおりに空のクリップを、一番上に足した新しいノーツのレーンへ作る（既存のノーツ・レーンには触らない）。作った後そのレーンを単独編集にする。
// 同じ番号（セクション）・グループ（細かい区切り）のクリップは自動でリンクできる（既定オン）。親＝開いている難易度のその番号の一番先頭
//（空のクリップなので消える物は無い）。他の難易度にも作った分は、開いている難易度の親の子にする（難易度をまたぐリンク）。
// レーンの追加で全難易度のクリップがずれるので、履歴は常に全難易度 'diffs'＝1回の Ctrl+Z で全部戻る（作った難易度も absent で消える）。
/** 作る難易度の候補（難易度のプルダウンにある物） */
function anaClipDiffs(){ const curK=(currentDiffName||'').toLowerCase(), out=[];
  for(const dn of OUT_DIFFS){ const o=diffOptOf(dn); if(!o) continue; const dk=o.value.toLowerCase(), cur=dk===curK, st=cur?null:projDiffs[dk];
    const n=cur?notes.length+chains.length:st?(st.notes||[]).length+(st.chains||[]).length:0;
    out.push({dk,dn,value:o.value,label:dispDiff(dn),cur,empty:!cur&&!st,n}); }
  return out; }
/** 帯の右クリック／「⋯」の「クリップを作る…」: 結果が無い・目盛りが変わった（解析し直しが要る）・レーンが上限の時は理由を出して断る */
async function anaOpenClips(){
  const src=songAna&&songAna.clipSource();
  if(!src||(!src.sections.length&&!src.segments.length)){ showErr(t('ana.c.noResult','構成の解析の結果がありません。先に［曲を解析］を押してください')); return; }
  if(src.stale){ showErr(t('ana.c.stale','目盛り（BPM・無音追加・テンポパート・Music の配置）が解析した時と変わったため、帯の区間が今の拍と合っていない可能性があります。解析し直してからクリップを作ってください')); return; }
  if(!currentDiffName){ showErr(t('ana.c.noDiff','クリップを作る難易度がありません')); return; }
  if(notesLanes>=LANE_MAX){ showErr(tf('ana.c.laneFull','ノーツのレーンが上限（{n}本）です。空いているレーンを消してからもう一度実行してください',{n:LANE_MAX})); return; }
  const r=await anaClipsDialog({t,tf,src,diffs:anaClipDiffs(),free:LANE_MAX-notesLanes,max:LANE_MAX});
  if(!r) return;
  const now=songAna&&songAna.clipSource();   // 解析は裏で進む＝画面を出している間に結果が変わった（解析し直しが終わった等）なら作らない
  if(!now||JSON.stringify(now)!==JSON.stringify(src)){ showErr(t('ana.c.changed','画面を出している間に解析の結果が変わったため、クリップを作りませんでした。もう一度［クリップを作る…］を押してください')); return; }
  anaMakeClips(src,r); }
/** 作る: r={unit:'sec'|'seg'|'both', eo:単独編集にする方, diffs:[難易度のキー], link}。開いている難易度には必ず作る */
function anaMakeClips(src,r){
  const kinds=r.unit==='both'?['sec','seg']:[r.unit==='seg'?'seg':'sec'], listOf={sec:src.sections||[],seg:src.segments||[]};
  if(kinds.some(k=>!listOf[k].length)) return;
  if(notesLanes+kinds.length>LANE_MAX){ showErr(tf('ana.c.laneFull','ノーツのレーンが上限（{n}本）です。空いているレーンを消してからもう一度実行してください',{n:LANE_MAX})); return; }
  if(!currentDiffName) return;
  if(pasteFollow) confirmPasteFollow();   // 貼り付けの追従中・NLEの貼り付けの途中は確定／取り消してから（レーンがずれるため）
  if(layerPaste) cancelLayerPaste();
  stashCurrentDiff();
  const curK=currentDiffName.toLowerCase(), cand=anaClipDiffs();
  const keys=[curK,...cand.filter(d=>!d.cur&&(r.diffs||[]).includes(d.dk)).map(d=>d.dk)];
  pushHist('diffs',dumpDomain('diffs'));   // 画面外の難易度も含めて1回の Undo で戻す（足したレーン・ずれたロック・作った難易度・リンク）
  for(const _k of kinds) laneAdd('n');     // 一番上に足す（既存のクリップ・フラット・ロック・単独編集は全難易度で1段ずつ下へ）
  const trOf={sec:0,seg:kinds.length>1?1:0};   // 両方＝上のレーンがセクション・その下が細かい区切り（帯と同じ並び）
  const made=[];
  for(const dk of keys){
    let target=sections;
    if(dk!==curK){ let st=projDiffs[dk];
      if(!st){ const d=cand.find(x=>x.dk===dk);   // まだ無い難易度は空から作る（Undo で消える＝'diffs' の absent）
        st=projDiffs[dk]={name:d?d.value:dk,v3:true,base:EMPTY_V3(),notes:[],bombs:[],walls:[],arcs:[],chains:[],lightEvents:[],sections:[]}; }
      target=st.sections||(st.sections=[]); }
    for(const kind of kinds) for(const it of listOf[kind]){
      const s={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:it.start,len:it.end-it.start,track:trOf[kind],lk:'n',
        col:it.order%STRIP_COLS.length,colHex:it.color,label:it.name,kind:'sheet',content:{notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:[]}};   // 色は帯と同じ（任意色）
      target.push(s); made.push({s,dk,kind,key:it.key}); } }
  let nLinks=0;
  if(r.link){ const used=new Set(); linkEachSec(s=>{ if(s.link) used.add(s.link); });
    const by=new Map();
    for(const m of made){ const g=m.kind+'\u0001'+m.key; if(!by.has(g)) by.set(g,[]); by.get(g).push(m); }
    for(const ms of by.values()){ if(ms.length<2) continue;   // 1つだけ（開いている難易度に1回だけ・他の難易度に作らない）はリンクしない
      const par=ms.filter(m=>m.dk===curK).sort((a,b)=>a.s.beat-b.s.beat)[0]||ms[0];
      let id; do{ id=linkNewId(); }while(used.has(id)); used.add(id);
      for(const m of ms){ m.s.link=id; if(m===par) m.s.linkParent=true; }
      nLinks++; } }
  layerSel=new Set(); musicSelSet=new Set();
  linkDone();   // 子の控えを作り直し、今の難易度のフラット・配線を作り直す（作ったクリップは空なので中身は変わらない）
  stashCurrentDiff();
  if(songAna) songAna.setMade(true);   // 溝の［クリップを作る］を暗い紫に（もう一度押せる）。印は解析の結果と一緒に保存し、上の 'diffs' の Ctrl+Z で戻る
  const eoTr=trOf[kinds.length>1&&r.eo==='seg'?'seg':kinds[0]];
  setEditOnly(eoTr);
  { const y=laneY('n',eoTr); if(y<laneTopOf('n')||y+laneHt('n')>laneTopOf('n')+laneVP('n')) setScr('n',eoTr*laneHt('n')); }   // 単独編集にしたレーンが表示窓の外ならスクロール
  const lanes=kinds.map(k=>laneLabel('n',trOf[k])).join(t('ana.sep','・'));
  const vars={lanes,n:made.filter(m=>m.dk===curK).length,diffs:keys.slice().sort((a,b)=>linkDiffOrder(a)-linkDiffOrder(b)).map(k=>linkDiffName(k)).join(t('ana.sep','・')),
    links:nLinks?tf('ana.c.doneLinks','・リンク {k}組',{k:nLinks}):'',eo:laneLabel('n',eoTr)};
  showOk(keys.length>1?tf('ana.c.doneMulti','{lanes} にクリップを {n} 個ずつ作りました（{diffs}）{links}。{eo} を単独編集にしました（Ctrl+Z で戻せます）',vars)
    :tf('ana.c.done','{lanes} にクリップを {n} 個作りました{links}。{eo} を単独編集にしました（Ctrl+Z で戻せます）',vars)); }
var songAna=null;   // var＝作る前に resetAllState・projSig 等から参照されても TDZ で落ちない（作る前は null）
songAna=installSongAnalysis({t,tf,FONT,showErr,showOk,stat,
  hasAudio:()=>!!audioBuf, songFile:getSongFileLike, grid:anaGrid, atGrid:anaAtGrid, applyTempo:anaApplyTempo,
  hasChart:anaHasChart, firstSound:anaFirstSound, tempoParts:()=>tempoParts.length, snapshot:()=>snapshot('ana'), dirty:()=>{ metaDirty=true; },
  tlWindow, phRect, crispVLine, wheel:tlWheel, specResize, seek:anaSeek, inlineEdit:ndInlineEdit, showMenu, exportMarkers:anaExportMarkers, makeClips:anaOpenClips,
  hoverBeat:()=>tlSeekHover??tlHoverBeat??hoverBeat, setHover:b=>{ tlHoverBeat=(b==null)?null:Math.max(0,snapV(b)); }});
// 難易度を測るプラグインの窓口（状態・測定結果）は「難易度を測る」パネルと譜面チェック（BL評価リストの★/Tech）で共有する
const ratingClient=createRatingClient({t,collect:collectRatingInput});
// AutoModder の判定のプラグインの窓口（譜面チェックの3つ目のタブ。js/automodder/・automodder_plugin.py）
const amClient=createAutoModderClient({t,collect:collectAutoModderInput});
// curDiff＝今の難易度（開いておく結果・別の難易度の拍で切り替えを確かめる）・ask＝その確認の画面。var＝作る前に loadDiff（diffChanged）から参照されても TDZ で落ちない
var mapCheckPanel=null;
mapCheckPanel=installMapCheckPanel({t,escHtml,dispDiff,collect:collectMapCheckInput,jump:mapCheckJump,autoLight:openAutoLight,coverFix:openCoverFit,rating:ratingClient,automodder:amClient,
  curDiff:curDiffDn,ask:askYesNo});
// ---- カバー画像の補正（js/media/cover-fit.js）: 元の画像は変えず、カバーノードの data.fit={mode,bg} を書き出し・譜面チェックの時に当てる ----
function connectedCoverFit(){ const cid=connectedNodeId('cover'), n=cid&&infoGraph.nodes[cid]; return (n&&n.data.fit)||null; }
async function openCoverFit(after){   // after=補正した後に呼ぶ（譜面チェックの再実行）
  const cid=connectedNodeId('cover'), n=cid&&infoGraph.nodes[cid], h=cid&&_coverHandles[cid];
  if(!n||!h){ showErr(t('cf.noCover','書き出しに繋がったカバー画像がありません（INFOのカバー画像ノードで画像を選んでください）')); return; }
  let f=null, bmp=null;
  try{ f=await h.getFile(); bmp=await createImageBitmap(f); }
  catch(e){ showErr(t('cf.readFail','カバー画像を読み込めません。INFOのカバー画像ノードで画像を選び直してください')); return; }
  const name=f.name||n.data.name||'cover.png';
  if(!coverNeedsFix(bmp.width,bmp.height,name)){ if(bmp.close) bmp.close(); showOk(t('cf.alreadyOk','カバー画像は基準を満たしています（補正は不要です）')); if(after) after(); return; }
  showCoverFitDialog({t,tf,bmp,name,fit:n.data.fit,onOk:fit=>{
    const nd=infoGraph.nodes[cid]; if(!nd) return;
    infoSnapshot(); nd.data.fit=fit; metaDirty=true; applyInfoGraph(); refreshInfoCards();
    showOk(t('cf.done','カバー画像の補正を設定しました（書き出し時に補正します）'));
    if(after) after(); }});
}
// ---- 難易度を測る（BeatLeaderの星の近似）: 書き出すのと同じInfo.dat/.datを別配布のプラグインへ渡す（rating_plugin.py） ----
async function collectRatingInput(){
  if(!currentDiffName) return {error:t('rt.noChart','測る譜面がありません')};
  stashCurrentDiff(); applyInfoGraph();
  const diffFiles=collectExportDiffs();
  if(!diffFiles.length) return {error:t('rt.empty','測る中身がありません。ノーツを置いてからもう一度測ってください')};
  const info=buildExportInfo(diffFiles,'');
  return {files:[{name:'Info.dat',text:JSON.stringify(info)}, ...diffFiles.map(d=>({name:d.name,text:JSON.stringify(d.json)}))]};
}
const ratingPanel=installRatingPanel({t,escHtml,dispDiff,rating:ratingClient});
// ---- AutoModder の判定（別配布のプラグイン nlm-automodder・automodder_plugin.py）: 書き出すのと同じ Info.dat/.dat と、書き出す song.egg の長さを渡す ----
async function collectAutoModderInput(){
  if(!currentDiffName) return {error:t('mc.noChart','チェックする譜面がありません')};
  stashCurrentDiff(); applyInfoGraph();
  const diffFiles=collectExportDiffs();
  if(!diffFiles.length) return {error:t('mc.empty','チェックする中身がありません。ノーツかライトを置いてからもう一度チェックしてください（どちらか片方だけでもチェックできます）')};
  const len=eggLength();   // AutoModder は曲の長さを Cold End・Outside・Light に使う（無いと確かめられない）
  if(!(len>0)) return {error:t('am.noAudio','音源がありません。AutoModder は曲の長さを使うので、音源を読み込んでから確かめてください。')};
  const info=buildExportInfo(diffFiles,'');
  return {files:[{name:'Info.dat',text:JSON.stringify(info)}, ...diffFiles.map(d=>({name:d.name,text:JSON.stringify(d.json)}))], songLength:len};
}
// ---- 自動ライティング（js/lighting/auto-light.js）: 一番ノーツの多い難易度から作り、中身のある全難易度へ同じものを配る ----
// 置き方は「ライトのレーンを一番上に1本足し、曲の頭から最後までの1クリップ」。既存のライトには触れない（重なりは利用者がレーン単位で選ぶ）
function autoLightPlan(){
  if(!currentDiffName) return {error:t('al.noChart','ライトを作る譜面がありません')};
  stashCurrentDiff(); applyInfoGraph();
  const hasBody=st=>st&&['notes','bombs','walls','arcs','chains'].some(k=>(st[k]||[]).length);
  const targets=OUT_DIFFS.map(dn=>({dn,key:(dn+'Standard.dat').toLowerCase()})).filter(x=>hasBody(projDiffs[x.key]));
  if(!targets.length) return {error:t('al.noBody','ノーツのある難易度がありません')};
  const nOf=x=>(projDiffs[x.key].notes||[]).length+(projDiffs[x.key].chains||[]).length;
  const src=targets.reduce((a,x)=>nOf(x)>=nOf(a)?x:a);   // 同数なら難しい方
  const S=projDiffs[src.key];
  const cutB=msegs().reduce((m,sg)=>Math.max(m,segEndBeat(sg)),0);   // 書き出しと同じ曲の終わり（Music終端）
  const env=(infoBase&&infoBase._environmentName)||'DefaultEnvironment';
  const result=generateAutoLights({notes:S.notes||[],chains:S.chains||[],
    others:[...(S.bombs||[]),...(S.walls||[]).map(w=>({beat:w.beat,dur:w.dur})),...(S.arcs||[])],
    endBeat:cutB>0?cutB:undefined,bpm:BPM,env,markers:markers.map(m=>m.beat)});
  if(!result||!result.events.length) return {error:t('al.noBody','ノーツのある難易度がありません')};
  return {source:dispDiff(src.dn),sourceNotes:nOf(src),targets:targets.map(x=>dispDiff(x.dn)),
    targetKeys:targets.map(x=>x.key),env,result};
}
function applyAutoLight(plan){
  if(lightLanes>=LANE_MAX){ showErr(tf('al.laneFull','ライトのレーンが上限（{n}本）です。空いているレーンを消してからもう一度実行してください',{n:LANE_MAX})); return; }
  stashCurrentDiff();
  pushHist('diffs',dumpDomain('diffs'));   // 画面外の難易度も含めて1回のUndoで戻せる
  laneAdd('l');   // 一番上(track0)に空きレーン。既存のクリップ・フラット・ロックは全難易度で1段下がる（laneShiftAll）
  const evs=plan.result.events, len=Math.ceil(plan.result.endBeat-1e-6), col=pickStripCol(), label=t('al.clipName','自動ライト');
  const mkSec=()=>({id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:0,track:0,lk:'l',col,label,len,kind:'sheet',
    content:{notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:evs.map(e=>({...e,raw:null}))}});
  const flat=()=>evs.map(e=>({...e,_tr:0,raw:null}));
  const byBeat=(a,b2)=>a.beat-b2.beat, curK=currentDiffName.toLowerCase();
  for(const k of plan.targetKeys){
    if(k===curK){ sections.push(mkSec()); lightEvents.push(...flat()); lightEvents.sort(byBeat); }
    else { const st=projDiffs[k]; if(!st) continue;
      st.sections=[...(st.sections||[]),mkSec()]; st.lightEvents=[...(st.lightEvents||[]),...flat()].sort(byBeat); }
  }
  relinkDiffEdges(); lightSelection.clear(); rebuild(); stashCurrentDiff();
  metaDirty=true; renderDiffBar();
  showOk(tf('al.done','自動ライトを追加しました（{n}個・{diffs}）',{n:evs.length,diffs:plan.targets.join(' / ')}));
}
function openAutoLight(after){   // after=作成した後に呼ぶ（譜面チェックの再実行）
  const plan=autoLightPlan();
  if(plan.error){ showErr(plan.error); return; }
  showAutoLightDialog({t,tf,plan,onOk:()=>{ applyAutoLight(plan); if(after) after(); }});
}
document.getElementById('tbAutoLight')?.addEventListener('click',()=>openAutoLight(()=>{ if(mapCheckPanel.isOpen()) mapCheckPanel.run(); }));   // LIGHTINGのツールバー
// 本体の自動更新（js/update/update-dialog.js → serve.py → app_update.py）。起動時の確認はexe版・環境設定ONの時だけ。
// 取り込み済みのプラグインの更新も同じ確認で知らせる（取り込みはパネルと共有の部品＝ratingClient・amClient）
const updater=installUpdater({t,tf,lang:helpLang,confirmDiscard,showOk,plugins:[
  {base:'__rating/',skipKey:'bsnm_rtUpdSkip',errKey:'rt.err.',client:ratingClient,
   name:()=>t('upd.pl.rating','「難易度を測る」のプラグイン（nlm-rating）'),where:()=>t('upd.pl.ratingWhere','「難易度を測る」のパネル')},
  {base:'__automodder/',skipKey:'bsnm_amUpdSkip',errKey:'am.err.',client:amClient,
   name:()=>t('upd.pl.automodder','AutoModder のプラグイン（nlm-automodder）'),where:()=>t('upd.pl.amWhere','譜面チェックの AutoModder のタブ')}]});
{ const el=document.getElementById('updateCheckOn');
  if(el){ el.checked=updater.isOn(); el.addEventListener('change',()=>updater.setOn(el.checked)); } }
// 更新の確認は起動の順番の最後（下の STARTUP）。起動直後の読み込み（曲・プロジェクト）と重ならないよう 3 秒は待つ
const _bootAt=performance.now();
function exportEmptyMsg(){ return t('msg.exportEmpty','ノーツもライトも入っていません（どちらか片方だけでも書き出せます）'); }
async function exportMap(forceEgg=false){
  if(!currentDiffName){ stat('書き出し対象がありません'); return; }
  stashCurrentDiff();
  applyInfoGraph();   // 接続ノード(曲情報/設定/カバー)の確定情報をinfoBaseへ＋カバーhandleをextraNodesへミラー＋applyInfoChainでinfoJson更新
  const diffFiles=collectExportDiffs();
  if(!diffFiles.length){ showErr(exportEmptyMsg()); return; }
  // --- 出力先: outDirHandle(選んだCustomLevels) 内に「出力フォルダ名」サブフォルダを作成。無ければダウンロード ---
  const folderName=((graphIO&&graphIO.out&&graphIO.out.folderName)||'').trim();
  let dest=null, destLabel='';
  if(outDirHandle&&folderName){
    try{ dest=await outDirHandle.getDirectoryHandle(folderName,{create:true}); destLabel=folderName; }
    catch(err){ showErr(tf('msg.exportFail','書き出し失敗: {err}',{err})); return; }
  }
  // --- カバー画像 → cover.<ext> ---
  let coverName='';
  const covN=extraNodes.find(n=>n.kind==='cover'&&graphEdges.some(e=>e.sig==='cover'&&e.fromId===n.id&&e.toId==='out'));
  if(covN&&covN.handle&&dest){
    try{ const f=await covN.handle.getFile(), fit=connectedCoverFit();
      const r=fit?await fitCoverImage(f,fit):{blob:f,name:f.name||covN.name||'cover.png'};   // 補正の設定がある時だけ補正（無ければ従来どおりバイトコピー）。名前の無い Blob でも止まらない
      coverName='cover.'+((r.name.match(/\.([^.]+)$/)||[,'png'])[1].toLowerCase());
      const ch=await dest.getFileHandle(coverName,{create:true}); const cw=await ch.createWritable();
      await cw.write(await r.blob.arrayBuffer()); await cw.close();
    }catch(err){ showErr(tf('msg.coverCopyFail','カバー画像のコピーに失敗: {err}',{err})); coverName=''; }
  }
  // --- song.egg（元がOGGならバイトコピー。それ以外はffmpeg経由でOGG Vorbisへ変換） ---
  // 未変更ならスキップ（forceEggで強制再変換=初期化）。
  // 音源はFileSystemFileHandle(ブラウザピッカー経由)かnativePath(pywebviewネイティブ読込経由)のどちらか。
  let eggWritten=false, eggWarn='';
  const songF=await getSongFileLike();
  if(dest){
    if(songF){
      try{
        const f=songF;
        // Musicの配置: 切っていない（元の音源を丸ごと1回）なら、先頭に（無音追加＋Musicの開始位置）ぶんの無音を足すだけ。
        // 分割・トリムしてあれば切り貼り表(segs)をサーバーへ渡し、ffmpeg で切り出して並べ直す
        const P=eggPieces(), whole=P.length===1&&P[0][0]<1e-6&&audioBuf&&Math.abs(P[0][1]-audioBuf.duration)<1e-3;
        const leadInMs=!P.length?getLeadInMs():whole?Math.round(P[0][2]*1000):0;
        const segs=(P.length&&!whole)?P.map(q=>q.map(v=>Math.round(v*1000)/1000)):null;
        const gainDb=getSongGainDb();   // 曲の音量補正（dB）
        const mark={name:f.name,size:f.size,mtime:f.lastModified,leadInMs,segs,gainDb};
        let eggExists=true; try{ await dest.getFileHandle('song.egg'); }catch(_){ eggExists=false; }
        const prev=(!forceEgg&&eggExists)?await readEggMark(dest):null;
        if(prev&&prev.name===mark.name&&prev.size===mark.size&&prev.mtime===mark.mtime&&(prev.leadInMs||0)===leadInMs
          &&JSON.stringify(prev.segs||null)===JSON.stringify(segs)&&(prev.gainDb||0)===gainDb){
          eggWritten=true;   // 音源・無音追加・Musicの配置・音量補正が前回と同一＝再変換不要
        } else {
          const buf=await f.arrayBuffer();
          const u=new Uint8Array(buf.slice(0,4)), isOgg=(u[0]===0x4F&&u[1]===0x67&&u[2]===0x67&&u[3]===0x53);   // "OggS"
          let outBuf=buf;
          if(!isOgg||leadInMs>0||segs||gainDb){   // 無音追加・Musicの配置・音量補正があれば、元がOGGでも必ずffmpegで焼き込む
            stat(t('m:song.eggへ変換中…（ffmpeg）','song.eggへ変換中…（ffmpeg）'));
            const ext=(f.name.match(/\.([^.]+)$/)||[,'bin'])[1].toLowerCase();
            let qs='ext='+encodeURIComponent(ext); if(leadInMs>0) qs+='&leadInMs='+leadInMs;
            if(segs) qs+='&segs='+encodeURIComponent(JSON.stringify(segs));
            if(gainDb) qs+='&gainDb='+gainDb;
            let r; try{ r=await fetch('__convert/toOgg?'+qs,{method:'POST',headers:{'X-NLM-Request':'1'},body:buf}); }catch(e){ r=null; }
            if(r&&r.ok&&(r.headers.get('content-type')||'').includes('audio')){
              outBuf=await r.arrayBuffer();
            } else {
              let em='conv-failed'; try{ const j=await r.json(); if(j&&j.error) em=j.error; }catch(_){}
              outBuf=null;
              eggWarn=' '+(em==='ffmpeg-not-found'
                ? t('msg.ffmpegMissing','※ffmpegが見つかりません。"winget install Gyan.FFmpeg" でインストールし、NLMを起動し直してから再度書き出してください')   // serve.pyは起動時のPATHで探す＝インストール後は再起動が必要
                : tf('msg.eggConvFail','※song.egg変換に失敗: {err}',{err:em}));
            }
          }
          if(outBuf){
            const eh=await dest.getFileHandle('song.egg',{create:true}); const ew=await eh.createWritable();
            await ew.write(outBuf); await ew.close(); eggWritten=true;
            await writeEggMark(dest,mark);
          }
        }
      }catch(err){ eggWarn=' '+tf('msg.eggFail','※song.egg書き込み失敗: {err}',{err}); }
    } else eggWarn=' '+t('m:※音源のファイル参照が無くsong.eggを書けません（曲を読み込み直してください）','※音源のファイル参照が無くsong.eggを書けません（曲を読み込み直してください）');
  }
  const info=buildExportInfo(diffFiles, coverName);
  const files2=[['Info.dat',JSON.stringify(info,null,2)], ...diffFiles.map(d=>[d.name,JSON.stringify(d.json)])];
  const lostNote=exportLostNote(diffFiles);   // 元の譜面から読んだが書き出さない物（ライトボックス・v4 の NJS の変化）
  // --- 書き込み ---
  if(dest){
    try{
      for(const [name,text] of files2){ const fh=await dest.getFileHandle(name,{create:true});
        const w=await fh.createWritable(); await w.write(text); await w.close(); }
      const listed=['Info.dat',...diffFiles.map(d=>d.name),coverName,eggWritten&&'song.egg'].filter(Boolean).join(' / ');
      showOk(tf('msg.exportedFolder','書き出しました: 「{folder}」に {list}{warn}',{folder:destLabel,list:listed,warn:eggWarn+lostNote}));
      replayKeepAfterExport(dest,eggWritten);   // 裏で書き出しの控え（REPLAY で遊んだ時の譜面のまま再生するため・失敗しても書き出しの結果は変えない）
      placeAfterExport();   // 今のプロジェクトが、書き出した譜面のフォルダの中にあれば知らせる
    }catch(err){ showErr(tf('msg.exportFail','書き出し失敗: {err}',{err})); }
  } else {   // フォルダ未選択: 従来どおりダウンロード（Info.dat＋難易度のみ・song.egg等は不可）
    for(const [name,text] of files2){ const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([text],{type:'application/json'})); a.download=name; a.click(); URL.revokeObjectURL(a.href); }
    stat(t('m:ダウンロードとして書き出しました（出力フォルダ未選択のため）','ダウンロードとして書き出しました（出力フォルダ未選択のため）')+lostNote);
  }
}
/** 書き出した直後: 今のプロジェクトのファイルがその譜面のフォルダの中にあれば知らせ、［別の場所に保存］で「名前を付けて保存」へ（js/project/save-place.js） */
async function placeAfterExport(){ try{
  let go='keep';
  const tg=_projTarget;
  if(tg){ const j=await projPost('place',{target:tg.id});
    tg.inMap=!!(j&&j.ok&&j.mapDir); go=await savePlace.askNative(tg.name,tg.folder,tg.inMap,{after:true}); }
  else if(projFileHandle) go=await savePlace.ask(projFileHandle,{existing:true,after:true});
  if(go==='other') await saveProject(true);
}catch(e){ console.warn('プロジェクトの置き場所の確かめ:',e); } }
// ---- REPLAY の窓（js/replay/replay-pane.js）と書き出しの控え（js/replay/replay-keep.js）の橋渡し（2026-11-22） ----
// 控え: 書き出した Info.dat・難易度の .dat・カバーと song.egg を、書き出し先のフォルダから読み直してサーバーへ（遊んだ版の譜面で再生するため）。
// 裏で行い、失敗しても書き出しの結果は変えない（console に残すだけ）。REPLAY を出した時は、書き出し先がつながっていて
// 今の書き出し先をこの起動でまだ控えていなければ1回（控えを始める前に書き出した譜面も、遊んだ版と同じなら再生できる）
const _rpKept=new WeakMap();   // 書き出し先のハンドル → この起動で控えた出力フォルダ名
function rpMarkKept(h,name){ if(!h) return; let s=_rpKept.get(h); if(!s){ s=new Set(); _rpKept.set(h,s); } s.add(name); }
function rpOutFolder(){ return ((graphIO&&graphIO.out&&graphIO.out.folderName)||'').trim(); }
function replayKeepAfterExport(dest,eggWritten){
  const h=outDirHandle, name=rpOutFolder();
  replayKeepDir(dest,{egg:eggWritten?'always':'none'})   // 書いた直後＝song.egg も送る（同じ hash で音だけ違う書き出しは後の方が勝つ）。書けなかった時は古い egg を送らない
    .then(r=>{ if(r&&r.ok) rpMarkKept(h,name); else if(r&&r.error!=='no-api') console.warn('リプレイの控え（書き出しの後）:',r&&r.error); })
    .catch(e=>console.warn('リプレイの控え（書き出しの後）:',e));
}
async function replayKeepNow(){
  const h=outDirHandle, name=rpOutFolder();
  if(!h||!name) return null;
  const s=_rpKept.get(h); if(s&&s.has(name)) return null;
  rpMarkKept(h,name);   // この起動で1回（失敗しても繰り返さない）
  let dest; try{ dest=await h.getDirectoryHandle(name); }catch(_){ return null; }   // まだ書き出していない＝控える物が無い
  const r=await replayKeepDir(dest,{egg:'need'});
  if(!r.ok&&r.error!=='no-api'&&r.error!=='no-info') console.warn('リプレイの控え:',r.error);
  return r;
}
/** 今の曲（書き出す Info.dat の曲名・マッパー）＝REPLAY の一覧の「この曲」 */
function replaySong(){ try{ applyInfoChain(); }catch(_){} const b=infoJson||infoBase||{};
  return {name:String(b._songName||'').trim(),mapper:String(b._levelAuthorName||'').trim()}; }
/** リプレイを開く時に NLM の難易度をそのリプレイの難易度へ（Standard の時だけ）→ {kind:'same'|'switched'|'mode'|'none'} */
function rpMatchDiff(diff,mode){
  if(mode&&mode!=='Standard') return {kind:'mode'};
  if(!OUT_DIFFS.includes(diff)||!diffOptOf(diff)) return {kind:'none'};
  if(diffIsCurrent(diff)) return {kind:'same'};
  switchDiffByIndex(OUT_DIFFS.indexOf(diff));
  stat(tf('rp.diffSwitched','リプレイに合わせて難易度を {diff} にしました',{diff:dispDiff(diff)}));
  return {kind:'switched'};
}
// ---- REPLAY の「点を重ねる」（2026-11-22・計算は js/replay/replay-marks.js・切り替えと凡例は replay-pane.js） ----
// リプレイを開いている間だけ（replay-pane.js の syncMarks → rpMarksSet。一覧へ戻した・別の画面へ・新規・開くで消える）:
// NLE の拍番号の帯にミス・バッド・ボム・壁の印（drawReplayMarks・押すとその位置へ＝cur を動かすだけ＝同期中ならリプレイも付いてくる）、
// 下の 3D の合ったノーツ・ボム・チェーンの頭に点の段の色の輪（tick の物の並び・rpRingPool）。今の難易度とリプレイの難易度が違う・Standard 以外は出さない。
// 出来事の秒→拍は timeToBeatTM（BPM・テンポパートを変えたら作り直す）。合わせ（matchObjects）は難易度・物の数が変わった時と 0.4 秒ごと
// （編集で動かしたノーツに付いていく）。描画は合わせた結果を引くだけ・NLE の印は見えている範囲だけ（物ごと・フレームごとに全部の出来事をなめない）
var rpMk=null;   // {ev, diff, mode, id, prep, tsig, match, mkey, mAt}。var＝作る前に drawLayers・tick から参照されても TDZ で落ちない
function rpMarksSet(m){
  if(!m||!m.events){ rpMk=null; return; }
  if(rpMk&&rpMk.id===m.id&&rpMk.ev===m.events){ rpMk.diff=m.diff; rpMk.mode=m.mode||'Standard'; return; }
  rpMk={ev:m.events,diff:m.diff,mode:m.mode||'Standard',id:m.id,prep:null,tsig:'',match:null,mkey:'',mAt:0};
}
/** 出すか（リプレイを開いていて、今の難易度がリプレイの難易度＝Standard の時だけ） */
function rpMarksOn(){ return !!rpMk&&rpMk.mode==='Standard'&&curDiffDn()===rpMk.diff; }
function rpMarksPrep(){ const ts=BPM+'|'+tempoParts.map(p=>p.beat+':'+p.bpm).join(',');
  if(!rpMk.prep||rpMk.tsig!==ts){ rpMk.prep=prepEvents(rpMk.ev,s=>timeToBeatTM(s)); rpMk.tsig=ts; rpMk.match=null; }
  return rpMk.prep; }
function rpMarksMatch(){ const p=rpMarksPrep(), now=performance.now();
  const key=currentDiffName+'|'+notes.length+'|'+bombs.length+'|'+chains.length;
  if(!rpMk.match||rpMk.mkey!==key||now-rpMk.mAt>400){ rpMk.match=matchObjects(p,{notes,bombs,chains}); rpMk.mkey=key; rpMk.mAt=now; }
  return rpMk.match; }
/** REPLAY の窓の凡例の行に出す物（replay-pane.js が 0.3 秒ごとに読む） */
function rpMarksInfo(){
  if(!rpMk) return null;
  if(rpMk.mode!=='Standard') return {reason:'mode'};
  const cd=curDiffDn();
  if(cd!==rpMk.diff) return {reason:'diff',cur:cd?dispDiff(cd):'-',diff:dispDiff(rpMk.diff)};
  const p=rpMarksPrep(), M=rpMarksMatch();
  if(!p.counts){ p.counts=Object.fromEntries([...RP_TIERS,'wall'].map(k=>[k,0])); for(const e of p.n) p.counts[e.tier]++; p.counts.wall=p.walls; }   // 段ごとの数（全部の出来事・作り直すまで同じ）
  return {reason:null,counts:{...p.counts},unNotes:M.unNotes,unBombs:M.unBombs,events:p.n.length+p.walls};
}
const fmtRpT=s=>{ s=Math.max(0,s||0); const m=Math.floor(s/60), r=s-m*60; return m+':'+r.toFixed(2).padStart(5,'0'); };
const RP_KIND_JA={miss:'ミス（見逃し）',bad:'バッド（悪い切り方）',bomb:'ボムに当たった',wall:'壁に入った'};
const rpKindText=k=>t('rp.mk.k.'+k,RP_KIND_JA[k]||k);
/** NLE の拍番号の帯の印（数字の下・審査の指摘の ▼ と同じ帯）。形: ミス＝✕・バッド＝◆・ボム＝●・壁＝▬。今の譜面に合うノーツの無い出来事は薄く。
 * 同じ位置（1px 以内）に違う種類がある時は横に並べる（同じ種類は重ねる＝数はツールチップ）。
 * 審査の指摘の印がある時は2段（上＝▼・下＝この印）にして、重なっても両方読めるようにする（drawReviewMarks の up と compact） */
var _rpRects=[];   // 印の当たり判定（最後の描画の時点・キャンバスの px）。var＝作る前に drawLayers から参照されても TDZ で落ちない
function drawReplayGlyph(kind,x,cy,r){ const col=RP_COL[kind]||'#ffffff';
  if(kind==='miss'){ ndg.lineCap='round';   // ✕（下に暗い縁＝帯の数字や ▼ の上でも読める）
    for(const lw of [3.4,1.7]){ ndg.lineWidth=lw; ndg.strokeStyle=lw>2?'#101014':col; ndg.beginPath();
      ndg.moveTo(x-r,cy-r); ndg.lineTo(x+r,cy+r); ndg.moveTo(x+r,cy-r); ndg.lineTo(x-r,cy+r); ndg.stroke(); }
    ndg.lineCap='butt'; }
  else if(kind==='bad'){ ndg.beginPath(); ndg.moveTo(x,cy-r-0.6); ndg.lineTo(x+r+0.6,cy); ndg.lineTo(x,cy+r+0.6); ndg.lineTo(x-r-0.6,cy); ndg.closePath();
    ndg.fillStyle=col; ndg.fill(); ndg.lineWidth=1; ndg.strokeStyle='#101014'; ndg.stroke(); }   // ◆
  else if(kind==='bomb'){ ndg.beginPath(); ndg.arc(x,cy,r,0,Math.PI*2); ndg.fillStyle=col; ndg.fill(); ndg.lineWidth=1; ndg.strokeStyle='#101014'; ndg.stroke(); }   // ●
  else { ndg.fillStyle='#101014'; ndg.fillRect(x-r-0.5,cy-r*0.55-0.5,r*2+1,r*1.1+1); ndg.fillStyle=col; ndg.fillRect(x-r,cy-r*0.55,r*2,r*1.1); } }   // ▬
function drawReplayMarks(bx,W,p,compact){
  _rpRects.length=0;
  if(!p||!p.m.length) return;
  const bot=LRULER-MKRH-TPRH, cy=compact?bot-3.2:bot-5, r=compact?2.7:3.4, step=r*2+2;
  const used=rpMarksMatch().used, KO=['miss','bad','bomb','wall'];
  const [i0,i1]=marksRange(p,W.b0-0.5,W.b0+W.span+0.5);
  ndg.save(); ndg.beginPath(); ndg.rect(LGUT,0,ndW-LGUT,bot); ndg.clip();
  for(let i=i0;i<i1;){ const x=bx(p.m[i].beat), g=new Map();   // 同じ位置の印をまとめる（種類 → 出来事）
    let j=i; for(;j<i1&&bx(p.m[j].beat)-x<1;j++){ const mk=p.m[j]; if(!g.has(mk.kind)) g.set(mk.kind,[]);
      g.get(mk.kind).push({k:j,kind:mk.kind,beat:mk.beat,t:mk.t,dim:mk.ni>=0&&!used[mk.ni]}); }
    i=j;
    if(x<LGUT-12||x>ndW+12) continue;
    const kinds=KO.filter(k=>g.has(k));
    kinds.forEach((k,n)=>{ const evs=g.get(k), gx=x+(n-(kinds.length-1)/2)*step, dim=evs.every(e=>e.dim);
      ndg.globalAlpha=dim?0.42:1; drawReplayGlyph(k,gx,cy,r);
      _rpRects.push({kind:k,beat:evs[0].beat,t:evs[0].t,dim,n:evs.length,evs,x:gx-r-1.5,y:cy-r-(compact?0.6:1.5),w:r*2+3,h:r*2+(compact?1.2:3)}); }); }   // 2段の時は上の段（▼）の当たり判定と重ならない
  ndg.globalAlpha=1; ndg.restore();
}
/** マウスの下の印（重なっていれば全部・近い順）。無ければ null */
function replayMarksAt(sx,sy){ const hits=_rpRects.filter(q=>sx>=q.x&&sx<=q.x+q.w&&sy>=q.y&&sy<=q.y+q.h);
  if(!hits.length) return null;
  hits.sort((a,b)=>Math.abs(a.x+a.w/2-sx)-Math.abs(b.x+b.w/2-sx)); return hits; }
/** 印のツールチップ: 出来事ごとに時刻（曲の秒）・拍・種類（合わない物はそう書く）。6 件まで */
function rpMarksTip(hits){ const lines=[], evs=[], seen=new Set();
  for(const q of hits) for(const e of q.evs) if(!seen.has(e.k)){ seen.add(e.k); evs.push(e); }
  evs.sort((a,b)=>a.beat-b.beat);
  for(const e of evs.slice(0,6)) lines.push(tf('rp.mk.tipLine','{time}（{beat} 拍）{kind}',{time:fmtRpT(e.t),beat:Math.round(e.beat*1000)/1000,kind:rpKindText(e.kind)})
    +(e.dim?t('rp.mk.tipNo','（今の譜面に合うノーツがありません）'):''));
  if(evs.length>6) lines.push(tf('rp.mk.tipMore','ほか {n} 件',{n:evs.length-6}));
  lines.push(t('rp.mk.tipClick','クリックでこの位置へ'));
  return lines.join('\n'); }
/** 印を押した＝その位置へ（同期中は cur を動かせば rpFollow がリプレイへ送る）。3D はヘッドへ寄せる（輪を見せる） */
function rpMarkSeek(b){ if(playing) pause(); cur=Math.max(0,b); offset=beatToTimeTM(cur); curAnim=null; vwB=null; try{ camToHead(); }catch(_){} }
/** 3D の輪（点の段の色・合った物ごと）。切った物は細い輪（幅 0.03・外の半径は前と同じ 0.40＝2026-11-22 に半分の細さへ）、ミス・バッド・ボムは太い輪。
 * ミスはさらにノーツに大きな ✕（赤・黒い縁＝赤いノーツの上でも形で分かる。ノーツの表と裏の両方の面の前に置く）。材質は変えない・物の当たり判定は無し（クリックは下の物へ） */
var RP_RING_MAX=1500, rpRingPool=[], rpCrossPool=[], _rpRingGeo=null, _rpRingMat=null, _rpCross=null;   // var＝作る前に tick の物の並びから参照されても TDZ で落ちない
// 115 の輪だけ虹色（2026-11-22 利用者「BL のリプレイは 115 を虹色にするので」・BL の Highlight 115s はノーツの箱を塗るが、NLM は輪だけ＝箱は変えない）。
// 色の境目をはっきり切った6色の帯（同日の利用者「グラデーションは分かりづらい・パッと切ったデジタルな虹に」）: 色ごとに別の輪の欠片を作って合わせる
// ＝境目の頂点を分け合わない＝にじまない。輪の上から時計回りに 赤・橙・黄・緑・青・紫。材質は頂点の色を使う白（t115 の色 #ffffff は凡例・診断用）
const RP_RAINBOW=['#ff2a2a','#ff9a1f','#ffe81f','#33e04a','#2aa8ff','#a64dff'];
function rpRainbowRing(inner,outer){ const n=RP_RAINBOW.length, seg=2*Math.PI/n, col=new THREE.Color();
  const parts=RP_RAINBOW.map((hex,i)=>{ const g=new THREE.RingGeometry(inner,outer,12,1,Math.PI/2-(i+1)*seg,seg);
    col.set(hex); const k=g.attributes.position.count, c=new Float32Array(k*3);
    for(let j=0;j<k;j++){ c[j*3]=col.r; c[j*3+1]=col.g; c[j*3+2]=col.b; }
    g.setAttribute('color',new THREE.BufferAttribute(c,3)); return g; });
  const m=mergeGeometries(parts); m.parameters={innerRadius:inner,outerRadius:outer,bands:n}; return m; }   // parameters＝診断（太さ・外の半径）用
function rpRingMat(tier){ if(!_rpRingMat){ _rpRingMat={};
    for(const k of RP_TIERS) _rpRingMat[k]=new THREE.MeshBasicMaterial({color:new THREE.Color(RP_COL[k]),vertexColors:k==='t115',transparent:true,opacity:0.95,side:THREE.DoubleSide,depthWrite:false}); }
  return _rpRingMat[tier]||_rpRingMat.t115; }
function rpRingAt(i){ if(!_rpRingGeo) _rpRingGeo={thin:new THREE.RingGeometry(0.37,0.40,40),rainbow:rpRainbowRing(0.37,0.40),thick:new THREE.RingGeometry(0.33,0.46,40)};
  // 描く順番 8＝3D のスペクトログラムの帯（specBand・5）とノーツの箱（6・7）より後。輪は半透明で奥行きを書かないので、前だと後から描く半透明の帯に
  // 上塗りされて、帯の重なる所だけ輪が暗くなった（2026-11-22 利用者の報告）。不透明の ✕ は奥行きで守られる
  while(rpRingPool.length<=i){ const g=new THREE.Mesh(_rpRingGeo.thin,rpRingMat('t115')); g.raycast=()=>{}; g.visible=false; g.renderOrder=8;
    scene.add(g); tagHelper(g); rpRingPool.push(g); }
  return rpRingPool[i]; }
/** ミスの ✕（2本の帯を ±45° に重ねた形）。黒い縁を少し大きく後ろに、赤を前に。ノーツの表（-z）と裏（+z）の両方 */
function rpCrossAt(i){
  if(!_rpCross){ const bar=(len,w)=>mergeGeometries([1,-1].map(a=>new THREE.PlaneGeometry(len,w).rotateZ(a*Math.PI/4)));
    _rpCross={geo:bar(0.80,0.085),edge:bar(0.88,0.16),
      mat:new THREE.MeshBasicMaterial({color:new THREE.Color(RP_COL.miss),side:THREE.DoubleSide}),
      edgeMat:new THREE.MeshBasicMaterial({color:0x08080a,side:THREE.DoubleSide})}; }
  while(rpCrossPool.length<=i){ const g=new THREE.Group();
    for(const s of [-1,1]){ const e=new THREE.Mesh(_rpCross.edge,_rpCross.edgeMat), x=new THREE.Mesh(_rpCross.geo,_rpCross.mat);
      e.position.z=s*0.072; x.position.z=s*0.082; e.renderOrder=4; x.renderOrder=5; g.add(e,x); }   // ノーツの面（±0.059）の少し前
    g.traverse(c=>{ c.raycast=()=>{}; }); g.visible=false; scene.add(g); tagHelper(g); rpCrossPool.push(g); }
  return rpCrossPool[i]; }
function rpRingPlace(ri,o,m,r){ const g=rpRingAt(ri), bad=r.tier==='bad'||r.tier==='miss'||r.tier==='bomb';
  g.visible=true; g.material=rpRingMat(r.tier); g.geometry=bad?_rpRingGeo.thick:r.tier==='t115'?_rpRingGeo.rainbow:_rpRingGeo.thin;
  if(o.kind==='chain'){ const [px,py]=cellPos(o.x,o.y); g.position.set(px,py,m.group.position.z); } else g.position.copy(m.group.position);
  g.userData.rp={kind:o.kind,beat:o.kind==='chain'?o.b:o.beat,x:o.x,y:o.y,c:o.c??null,tier:r.tier,col:RP_COL[r.tier]}; }
function rpCrossPlace(xi,ring){ const g=rpCrossAt(xi); g.visible=true; g.position.copy(ring.position); g.userData.rp={...ring.userData.rp}; }
/** 3D のマウスの下の物の点（ツールチップ。updateHoverBox から） */
var _rpTip3='';   // 今出している 3D のツールチップ（var＝作る前に updateHoverBox から参照されても落ちない）
function rpTip3D(o){ let s='';
  if(o&&rpMarksOn()){ const r=rpMarksMatch().map.get(o);
    if(r){ const e=r.ev, what=e.type!=='good'?rpKindText(e.type)   // 頭の出来事（チェーンの色は後ろも含めた悪い方＝下に書き足す）
        :tf('rp.mk.score','{score} 点（満点 {max}）',{score:e.score??'-',max:e.max??'-'});
      s=tf('rp.mk.tip3','リプレイ {time}: {what}',{time:fmtRpT(e.t),what})
        +(r.links?tf('rp.mk.tip3Chain','（チェーンの後ろ {n} 個も含めた悪い方の色）',{n:r.links}):''); } }
  if(s!==_rpTip3){ _rpTip3=s; if(s) cv.title=s; else cv.removeAttribute('title'); } }
var replayPane=null;   // var＝作る前に setPvMode・resetAllState・loadLang・_tick から参照されても TDZ で落ちない（作る前は null）
replayPane=installReplayPane({t,tf,song:replaySong,nlmTime:()=>beatToTimeTM(cur),setLink:rpSetLink,matchDiff:rpMatchDiff,
  curDiff:()=>{ const d=curDiffDn(); return d?dispDiff(d):''; }, diffColor:diffColOf, keepNow:replayKeepNow, onKey:rpKeyFromViewer,
  setMarks:rpMarksSet, marksInfo:rpMarksInfo});
document.getElementById('saveBtn').addEventListener('click',()=>saveProject(false));
document.getElementById('saveAsBtn').addEventListener('click',()=>saveProject(true));
document.getElementById('openProjBtn').addEventListener('click',openProjectFile);
document.getElementById('exportBtn').addEventListener('click',exportMap);

// ---- picking ----
const raycaster=new THREE.Raycaster(), pointer=new THREE.Vector2();
raycaster.params.Line={threshold:0.03};   // 輪郭線の当たり判定が広すぎるのを防ぐ（既定値1は広大）
raycaster.layers.enableAll();             // ヘルパ(レイヤー1)もクリック判定の対象にする
function setPtr(e){ const r=cv.getBoundingClientRect(); pointer.x=((e.clientX-r.left)/r.width)*2-1; pointer.y=-((e.clientY-r.top)/r.height)*2+1;
  raycaster.setFromCamera(pointer,camera); }
function objUnder(e){ if(lightMode) return null;
  // ノーツとライトはワールド座標上で重なっているため、モードで拾う対象を必ず分ける（2026-07-18の表示改修）。
  if(e) setPtr(e); else raycaster.setFromCamera(pointer,camera);   // eなし=直近のマウス位置(pointer)でレイキャスト（Fキー等・イベント非依存）
  const hits=raycaster.intersectObjects(meshes.filter(m=>m.group.visible&&!objLockedN(m.obj)).map(m=>m.group),true);   // ロック中レーンは触れない
  // 壁は大きくて他を覆うので、壁以外(ノーツ等)を優先。壁しか無ければ壁を返す
  let wallHit=null, wallDist=1e9;
  for(const h of hits){ let o=h.object; while(o&&!o.userData.obj)o=o.parent;
    const obj=o&&o.userData.obj; if(!obj) continue;
    if(obj.kind==='wall'){ if(!wallHit){ wallHit=obj; wallDist=h.distance; } continue; }
    if(obj.kind==='arc'){ const n=arcEndNoteAt(obj,h.point,hits); if(n) return n; }   // 筒の端と端のノーツが重なる所はノーツ（2026-10-06）
    return obj; }
  if(wallHit){ // 床の方が手前なら「空クリック」扱い（壁の下の床を選んでも壁を拾わない）
    if(raycaster.ray.intersectPlane(floorPlane,_fv)){
      const fd=_fv.distanceTo(raycaster.ray.origin);
      if(fd<wallDist-0.05) return null; } }
  return wallHit; }
// 単独編集中、マウスの下にある「他のレーン」の物（objUnder と同じ拾い方＝壁より他を優先）。objUnder が何も拾わなかった時に、帯を出すために使う
//（重なっている時は objUnder＝単独編集のレーンが先に拾う）。ロック中の他のレーンも含める（帯の［そのレーンを単独編集にする］でロックは外れる）
function otherLaneObjUnder(e){
  if(lightMode||editOnlyTr==null) return null;
  if(e) setPtr(e); else raycaster.setFromCamera(pointer,camera);
  const hits=raycaster.intersectObjects(meshes.filter(m=>m.group.visible&&objOffEditN(m.obj)).map(m=>m.group),true);
  let wallHit=null, wallDist=1e9;
  for(const h of hits){ let o=h.object; while(o&&!o.userData.obj)o=o.parent;
    const obj=o&&o.userData.obj; if(!obj) continue;
    if(obj.kind==='wall'){ if(!wallHit){ wallHit=obj; wallDist=h.distance; } continue; }
    return obj; }
  if(wallHit&&raycaster.ray.intersectPlane(floorPlane,_fv)&&_fv.distanceTo(raycaster.ray.origin)<wallDist-0.05) return null;
  return wallHit; }
/** 単独編集中に、マウスの下が他のレーンの物だけなら帯を出して true（クリック自体は何もしない） */
function editOnlyClickOther(e){
  if(editOnlyTr==null||lightMode||objUnder(e)) return false;
  const o=otherLaneObjUnder(e); if(!o) return false;
  showEditOnlyBand(o); return true; }

// ---- 編集モード（Eトグル・拍ロック・ゴースト） ----
let hoverBeat=null;
let placeMode=false, ghostCell=null, ghostKey='', lockBeat=0;
const floorPlane=new THREE.Plane(new THREE.Vector3(0,1,0),0);
const _fv=new THREE.Vector3();
const _noteGP=new THREE.Plane(new THREE.Vector3(0,0,1),0);   // ノーツ配置グリッド面(z=0・垂直)＝ゴーストの自由追従用の交差面（ヘルバ様指定 2026-07-14）
const _gv=new THREE.Vector3();
const ghost=new THREE.Group(); ghost.visible=false; editGroup.add(ghost);
// ゴースト用の共有マテリアル（毎回cloneせず使い回す）
const ghostNoteMats=[mat(0).clone(),mat(1).clone()];
ghostNoteMats.forEach(m=>{ m.transparent=true; m.opacity=0.42; });   // 配置前ゴースト=フィル＋ワイヤーフレームで「未配置」と分かるように（薄すぎ修正 2026-07-14: 0.18→0.42）
const ghostEdgeGeo=new THREE.EdgesGeometry(noteGeo);
const ghostEdgeMat=new THREE.LineBasicMaterial({color:0x9fe8ff,transparent:true,opacity:0.95});
const ghostArrowMat=new THREE.MeshBasicMaterial({map:arrowTex,transparent:true,opacity:0.85});
const ghostDotMat=new THREE.MeshBasicMaterial({map:dotTex,transparent:true,opacity:0.85});
const ghostBombMat=new THREE.MeshBasicMaterial({color:0x333344,transparent:true,opacity:0.72});
function refreshGhost(){ const key=brush.type+'_'+brush.c+'_'+brush.d; if(key===ghostKey) return; ghostKey=key;
  while(ghost.children.length) ghost.remove(ghost.children[0]);
  // 配置済みノーツ(buildNote)と同じ1/4厚の板にする＝ゴーストだけ分厚くて見た目が食い違うのを解消（ヘルバ様指定 2026-07-17）。
  // ボムは実物も薄くしないので等倍のまま。矢印/ドットもgroupの子なので一緒に潰れる（buildNoteと同じ振る舞い）
  ghost.scale.z=(brush.type==='note')?NOTE_THIN:1;
  if(brush.type==='note'){
    const box=new THREE.Mesh(noteGeo,ghostNoteMats[brush.c===0?0:1]);
    if(brush.d>=4&&brush.d<=7) box.rotation.z=-Math.PI/4;   // buildNoteと同符号（レーン軸反転の鏡映）＝ゴーストと実配置の向き一致（ヘルバ様報告）
    ghost.add(box);
    const wf=new THREE.LineSegments(ghostEdgeGeo,ghostEdgeMat);   // ワイヤーフレーム＝未配置ゴースト表示
    if(brush.d>=4&&brush.d<=7) wf.rotation.z=-Math.PI/4; ghost.add(wf);
    const gm=(brush.d===8?ghostDotMat:ghostArrowMat);
    const deg=(brush.d===8)?0:(DIR_ANGLE[brush.d]??0);   // 矢印角。attachNoteArrowMarksと同じ符号: 前面=-deg / 背面=+deg
    const mk=new THREE.Mesh(markGeo,gm); mk.position.z=-0.235;
    mk.rotation.set(0,Math.PI,-THREE.MathUtils.degToRad(deg)); ghost.add(mk);
    const mkb=new THREE.Mesh(markGeo,gm); mkb.position.z=0.235;
    mkb.rotation.set(0,0,THREE.MathUtils.degToRad(deg)); ghost.add(mkb);
  } else if(brush.type==='bomb'){
    ghost.add(new THREE.Mesh(bombGeo,ghostBombMat));
  }
  // 壁は wallGhost（床ドラッグ）を使うのでここでは作らない
}

// ---- 壁: グリッドで起点（列・段）→ドラッグで断面、グリッド外に引いて長さ ----
const wallGhost=new THREE.Mesh(new THREE.BoxGeometry(1,1,1),
  new THREE.MeshBasicMaterial({color:0xd03060,transparent:true,opacity:0.30,depthWrite:false}));
wallGhost.visible=false; noteRoot.add(wallGhost); tagHelper(wallGhost);
let wallDrag=null;        // {x0,y0} ドラッグ開始マス
let wallHoverCell=null;   // {x,y}  現在ホバー中のマス
let wallDurLive=1;        // 作成中の長さ（拍）
let wallStage=null;       // 配置モードの段階式壁: {wall,stage:'height'|'depth'} マウス追従で仮配置を調整中
const WALL_MIN_DUR=+(LANE/ZPB).toFixed(4);   // 奥行きの最小=1ボックス分（見た目でノーツ1マスと同じ深さ・ヘルバ様指定）
const _zNormal=new THREE.Vector3(0,0,1);     // 高さ調整用の縦平面（壁の深さに置く）法線
const _wallHPlane=new THREE.Plane(_zNormal,0);
// 段階式壁で「今どの軸を広げられるか」を示すゴースト矢印（ギズモとは別: 黄・四角錐・両矢印・常時前面）
const _up=new THREE.Vector3(0,1,0);
const wallDimArrows=new THREE.Group(); wallDimArrows.visible=false; noteRoot.add(wallDimArrows);
const _dimAxes={x:[],y:[],z:[]};
function makeDimArrow(){
  const m=new THREE.MeshBasicMaterial({color:0xffcc22,transparent:true,opacity:0.95,depthTest:false});
  const g=new THREE.Group();
  const shaft=new THREE.Mesh(new THREE.CylinderGeometry(0.028,0.028,0.20,6),m); shaft.position.y=0.10; g.add(shaft);
  const cone=new THREE.Mesh(new THREE.ConeGeometry(0.12,0.24,4),m); cone.position.y=0.30; g.add(cone);   // 四角錐=ギズモ(10角錐)と別形状
  g.traverse(c=>{ c.renderOrder=999; });
  return g;
}
for(const ax of ['x','y','z']){ for(const s of [1,-1]){ const a=makeDimArrow(); wallDimArrows.add(a); _dimAxes[ax].push({node:a,sign:s}); } }
wallDimArrows.traverse(c=>tagHelper(c));
function updateWallDimArrows(){
  if(!wallStage){ wallDimArrows.visible=false; return; }
  const w=wallStage.wall, m=meshes.find(mm=>mm.obj===w);
  if(!m){ wallDimArrows.visible=false; return; }
  const {hh,cx,cy,len}=wallDims(w), gz=m.group.position.z;
  wallDimArrows.position.set(cx,cy,gz+len/2);
  const half={x:w.w*LANE/2, y:hh*LAYER/2, z:len/2};
  const active=wallStage.stage==='width'?'x':wallStage.stage==='height'?'y':'z';
  for(const ax of ['x','y','z']){ const on=ax===active;
    for(const it of _dimAxes[ax]){ it.node.visible=on;
      if(on){ const dir=new THREE.Vector3(ax==='x'?it.sign:0, ax==='y'?it.sign:0, ax==='z'?it.sign:0);
        it.node.position.copy(dir.clone().multiplyScalar(half[ax]+0.10));
        it.node.quaternion.setFromUnitVectors(_up,dir); } } }
  wallDimArrows.visible=true;
}
function floorColBeat(){ if(!raycaster.ray.intersectPlane(floorPlane,_fv)) return null;
  const col=Math.max(0,Math.min(3,Math.floor(2-(_fv.x-NOTE_DX)/LANE)));   // レーン軸反転の逆変換（NOTE_DXを外してから）
  const beat=Math.max(0,snapV(viewBeat()+_fv.z/ZPB));
  return {col,beat}; }
function wallSpan(){
  const a=wallDrag, b=wallHoverCell||wallDrag;
  return { x0:Math.min(a.x0,b.x), x1:Math.max(a.x0,b.x),
           y0:Math.min(a.y0,b.y), y1:Math.max(a.y0,b.y) };
}
function updateWallGhost(){
  if(!placeMode||brush.type!=='wall'){ wallGhost.visible=false; return; }
  let x0,x1,y0,y1,len;
  if(wallDrag){ const s=wallSpan(); x0=s.x0;x1=s.x1;y0=s.y0;y1=s.y1; len=Math.max(snap,wallDurLive)*ZPB; }
  else if(wallHoverCell){ x0=x1=wallHoverCell.x; y0=y1=wallHoverCell.y; len=WALL_MIN_DUR*ZPB; }   // 配置前の仮ゴーストは最小(1ボックス)・ヘルバ様指定
  else { wallGhost.visible=false; return; }
  const w=(x1-x0+1), rows=(y1-y0+1);
  wallGhost.scale.set(w*LANE-0.04, rows*LAYER-0.04, len);
  wallGhost.position.set((1.5-(x0+x1)/2)*LANE+NOTE_DX, BASE_Y+y0*LAYER+(rows-1)*LAYER/2, (lockBeat-viewBeat())*ZPB+len/2);
  wallGhost.visible=true;
}
function selWalls(){ return [...selection].filter(o=>o.kind==='wall'); }
// 編集モードの入退室を一元化（E / 右クリック / Esc で終了）
function setPlaceMode(on,keepCam){
  if(placeMode===on) return;
  placeMode=on;
  if(on){ selection.clear(); gizmoMode=null;          // 編集モードに入ったら選択は解除
    lockBeat=snapV(hoverBeat??cur);
    // 回転中心をロック拍の深さへ移す。視線上に置くのでカメラ位置は変わらないが、注視点までの距離は変わる＝
    // 奥行き方向を向いた視点だと注視点が大きく飛び「カメラが動いた」ように見える。
    // keepCam=true（LIGHTING⇄NOTES切替での配置ツール復元など、ユーザーが視点変更を意図していない場面）では行わない（ヘルバ様報告 2026-07-18）
    if(!keepCam){
      const lockZ=(lockBeat-viewBeat())*ZPB;
      const dir=controls.target.clone().sub(camera.position);
      if(Math.abs(dir.z)>1e-4){ const t=(lockZ-camera.position.z)/dir.z;
        if(t>0.05){ controls.target.copy(camera.position).addScaledVector(dir,t); controls.update(); } } } }
  else { if(wallStage) cancelWallStage(); ghost.visible=false; ghostCell=null; wallHoverCell=null; wallGhost.visible=false; wallDrag=null; }
  refreshHoverVisuals();
  if(typeof updateModeButtons==='function') updateModeButtons();   // 配置/セレクト切替をツールバーへ反映
  stat(on?tf('msg.editModeOn','編集モード ON（拍 {beat} にロック）',{beat:lockBeat}):'編集モード OFF');
}

// ---- 置く拍にある物の上のクリック: 上書きか選択か（2026-12-17）。決まりは js/notes/place-over.js ----
// ブラシの控え＝アプリが決めた所・最後に使った所（置いた・クリックで写した・選んだノーツを直してブラシがついていった・「置いたら向きを反転」が決めた向き）。
// 今のブラシと違う所＝手で変えた所（変える経路ごとに印を付けなくてよい＝_af と同じ考え方）
const _bBase={...brush};
function brushMark(...ks){ for(const k of ks.length?ks:['type','c','d']) _bBase[k]=brush[k]; }
/** 手で変えていないブラシでも、いつも上書きするか。ChroMapper モードだけ true（選ぶのは Shift+クリック） */
function placeOverAlways(){ return opMode==='cm'; }
/** ノーツ/ボムをクリックで選んだ時、その色と向きをブラシへ写す */
function brushFrom(n){ if(n.kind!=='note') return; brush.c=n.c; brush.d=n.d; setColor(n.c,false); refreshPal(); brushMark('c','d'); }
/** 置く拍 b のマスにもうあるノーツ・ボムのうち、見えていて触れる物（ロック・単独編集の他のレーン・リンクの子・隠れたレーンの物は相手にしない） */
function placeCellObj(cell,b){ const f=n=>Math.abs(n.beat-b)<1e-4&&n.x===cell.x&&n.y===cell.y&&!objLockedN(n)&&layerVisible('n',n._tr||0);
  return notes.find(f)||bombs.find(f)||null; }
let _shiftHeld=false;   // Shift を押している間のクリックは選択・範囲選択＝置く予告を出さない
let _acHeld=false;      // Alt か Ctrl を押している（ChroMapper モード＝置かないので予告を出さず、マウスの下の物を枠で囲う）
for(const ev of ['keydown','keyup','pointermove','pointerdown']) addEventListener(ev,e=>{ _shiftHeld=e.shiftKey; _acHeld=e.altKey||e.ctrlKey; },true);
addEventListener('blur',()=>{ _shiftHeld=false; _acHeld=false; });
/** 配置モードでマウスの下の物（objUnder）。ただし、枠の空きのマスに奥（置く拍より先）のノーツ・ボムが重なって見えている時は、マスの真ん中の方が近ければ拾わない＝置ける。
 *  その物の真ん中の方が近ければ今までどおりその物（選ぶ・消す）。どちらになるかはゴースト／黄色の枠で見える（2026-12-17。前は、空きのマスの真ん中を押しても奥のノーツが選ばれる所があった） */
const _phA=new THREE.Vector3();
function placeHit(e){
  const o=objUnder(e);
  if(opMode==='cm') return o&&(o.kind==='note'||o.kind==='bomb')&&Math.abs(o.beat-autoFlipBeat())<1e-4?o:null;   // ChroMapper モード: 置く拍の物だけを相手にする（奥の物・壁・アークが重なって見えていても、マスに置く）
  if(!o||(o.kind!=='note'&&o.kind!=='bomb')||!placeMode||camMode!=='place'||pasteFollow||(e?e.shiftKey:_shiftHeld)) return o;
  const b=autoFlipBeat(), m=o.beat>b+1e-4?meshes.find(x=>x.obj===o):null; if(!m) return o;
  _noteGP.constant=-editGroup.position.z; if(!raycaster.ray.intersectPlane(_noteGP,_gv)) return o;
  const x=Math.round(1.5-(_gv.x-NOTE_DX)/LANE), y=Math.round((_gv.y-BASE_Y)/LAYER);
  if(x<0||x>3||y<0||y>2||placeCellObj({x,y},b)) return o;   // 枠の外・もう物のあるマスは今までどおり
  const r=camera.aspect, d=v=>{ v.project(camera); return Math.hypot((v.x-pointer.x)*r,v.y-pointer.y); };   // 画面の距離（縦横比を合わせる）
  const [cx,cy]=cellPos(x,y), dCell=d(_phA.set(cx,cy,editGroup.position.z)), dObj=d(_phA.copy(m.group.position));
  return dCell<dObj?null:o; }
/** 今の所を左クリックしたら起きる事（クリックの処理と予告が同じ物を使う）: {act,obj}
 *  act: 'over'＝obj を今のブラシで上書き・'select'＝obj を選ぶ・'place'＝ghostCell へ置く・'block'＝触れない物があるマス（placeAt が知らせる）・null＝何も無い
 *  hit=マウスの下の物（objUnder）。無くても置くマスにもう物があればその物を相手にする＝マスの縁でも面でも同じ（以前は縁だけ上書きになり、ボムとノーツは重なった） */
function placePlan(hit,shift=false){
  if(delTool||(cmInput&&cmInput.flying())) return {act:null,obj:null};   // 消す道具を持っている間・飛ぶカメラの間は置かない
  if(opMode==='cm'&&_acHeld) return {act:null,obj:null};
  if(shift||pasteFollow) return {act:hit?'select':ghostCell&&!shift?'place':null,obj:hit};
  const b=autoFlipBeat();   // 置く拍（placeAt と同じ）
  const o=hit||(ghostCell?placeCellObj(ghostCell,b):null);
  if(o) return {act:placeDecide(o,{brush,base:_bBase,beat:b,always:placeOverAlways()}),obj:o};
  if(!ghostCell) return {act:null,obj:null};
  const f=n=>Math.abs(n.beat-b)<1e-4&&n.x===ghostCell.x&&n.y===ghostCell.y&&objLockedN(n);
  return {act:notes.some(f)||bombs.some(f)?'block':gizmoPick()?null:'place',obj:null}; }   // 矢印をつかむ所の空きには置かない
/** 置く予告（ゴースト）を、クリックしたら起きる事に合わせる。上書きの時は相手のマスに出し、前の物は描かない（置き換わった後の見え方） */
const NO_PLAN={act:null,obj:null};
let _plan=NO_PLAN;
function syncPlaceGhost(hit){
  _plan=handleDrag||chainGizmoDrag||chainDrag?NO_PLAN:placePlan(hit,_shiftHeld);   // つまみを引いている間は出さない
  const cell=_plan.act==='over'?_plan.obj:_plan.act==='place'?ghostCell:null;
  ghost.visible=!!cell;
  if(cell){ const [px,py]=cellPos(cell.x,cell.y); ghost.position.set(px,py,-0.001); } }
let _overHid=null;   // 上書きの予告で描かずにおく物（meshes の項目）。当たり判定は残る（raycast は visible を見ない）
/** 毎フレーム: 予告の間だけ相手の物を描かない。予告が終わった・物が作り直された時は元へ戻す */
function syncOverHide(){
  const o=placeMode&&ghost.visible&&_plan.act==='over'?_plan.obj:null, m=o?meshes.find(x=>x.obj===o)||null:null;
  if(_overHid&&_overHid!==m) for(const c of _overHid.group.children) c.visible=true;
  if(m) for(const c of m.group.children) c.visible=false;
  _overHid=m; }
// 現在のレイ位置に基づいてゴースト/壁ゴーストを更新（キー切替時にも呼べる）
function refreshHoverVisuals(){
  _plan=NO_PLAN;   // 壁のブラシ・配置していない時は無し（下の syncPlaceGhost が入れ直す）
  if(!placeMode){ ghost.visible=false; ghostCell=null; wallHoverCell=null; wallGhost.visible=false; return; }
  if(brush.type==='wall'){
    ghost.visible=false; ghostCell=null;
    const cHit=raycaster.intersectObjects(cellPlanes)[0];
    if(cHit){ wallHoverCell=cHit.object.userData; }
    else if(!wallDrag) wallHoverCell=null;
    // ドラッグ中にグリッド外へ引いたら床の拍で長さを伸ばす
    if(wallDrag&&!cHit){ const p=floorColBeat(); if(p) wallDurLive=beatTidy(Math.max(snap,p.beat-lockBeat)); }
    updateWallGhost();
  } else {
    wallHoverCell=null; wallGhost.visible=false;
    refreshGhost();
    // ライトと同様にゴーストが自由追従＝最寄りの4×3セルへスナップし、どこにでも配置可（旧: cellPlanesの直上のみ・黄色枠は廃止。ヘルバ様指定 2026-07-14）
    // 交差面はグリッドの実z（editGroup）に合わせる。_noteGPはワールドz=0固定なので、
    // 配置モード（lockBeat=viewBeat＝z0）では一致するが、編集モードではロック拍とズレる（ヘルバ様報告 2026-07-17）
    _noteGP.constant=-editGroup.position.z;
    if(raycaster.ray.intersectPlane(_noteGP,_gv)){
      const fx=1.5-(_gv.x-NOTE_DX)/LANE, fy=(_gv.y-BASE_Y)/LAYER;   // NOTE_DXを外してから列番号へ
      // 配置モード=最寄りセルへスナップ（拍は赤ライン固定なのでどこでも置ける）。
      // 編集モード=グリッドの枠内にいる時だけ掴む＝枠外では ghostCell=null になり、拍がマウスに追従できる（下のlockBeat追従）
      const inGrid=(fx>=-0.5&&fx<=3.5&&fy>=-0.5&&fy<=2.5);
      if(camMode==='place'||inGrid){
        const cx=Math.max(0,Math.min(3,Math.round(fx)));
        const cy=Math.max(0,Math.min(2,Math.round(fy)));
        ghostCell={x:cx,y:cy};
      } else ghostCell=null;
    } else ghostCell=null;
    syncPlaceGhost(placeHit());   // 置く・上書きの所だけゴーストを出す（選択になる所では消す）
  }
}
cv.addEventListener('pointermove', e=>{
  if(box||orbitDrag||(cmInput&&cmInput.flying())) return;                 // 回転中・飛ぶカメラの間はホバー更新を止める（黄ラインが暴れないように）
  // 別アプリ切替等でpointerupを取りこぼすとドラッグ状態が残留し、戻った後マウスを動かすだけで
  // オブジェクトが勝手に動く（ヘルバ様報告）。ボタンが押されていなければ残留ドラッグを終了する保険
  if(!(e.buttons&(handleDrag&&handleDrag.free?handleDrag.free.btn:1))&&(scrubDrag||handleDrag||chainGizmoDrag||chainDrag)){ cancelTransientDrags(); return; }
  setPtr(e);
  if(wallStage){ applyWallStage(); return; }   // 段階式壁: マウス追従で高さ/奥行きを更新
  if(scrubDrag){ // 再生ヘッド: 固定ビュー上でマウス直下の拍へ（NLEルーラーと同じ絶対シーク。基準vwBは不変＝ズレも暴走もしない）
    if(raycaster.ray.intersectPlane(floorPlane,_fv)){
      cur=Math.max(0,snapV(viewBeat()+_fv.z/ZPB)); offset=beatToTimeTM(cur); }
    return; }
  if(handleDrag){ const ck=handleDrag.click; if(ck&&Math.hypot(e.clientX-ck.e.clientX,e.clientY-ck.e.clientY)>4) ck.moved=true;   // 4px までは押しただけ
    applyHandleDrag(); return; }
  if(chainGizmoDrag){ applyChainGizmoDrag(); return; }
  if(chainDrag){ applyChainDrag(e); return; }
  refreshHoverVisuals();
  refreshLightHover();
  if(lightMove){ applyLightMove(); return; }
  if(placeMode&&(ghostCell||wallHoverCell)) return;   // マス上ではロック維持（壁ブラシは ghostCell を使わず wallHoverCell が立つ）
  if(raycaster.ray.intersectPlane(floorPlane,_fv)){
    const b=snapV(viewBeat()+_fv.z/ZPB);
    hoverBeat=Math.max(0,Math.min(cur+20,Math.max(cur-20,b)));   // 有効範囲=描画範囲と同じ「ヘッド±20拍」（アンカー基準の旧クランプが右側不追従の原因だった）
  }
});
cv.addEventListener('mouseleave', ()=>{ hoverBeat=null; ghost.visible=false; ghostCell=null; lightHover=null; lightGhost.visible=false;
  if(!wallDrag){ wallHoverCell=null; wallGhost.visible=false; } });
// 別アプリ切替（ウィンドウblur/タブ非表示/pointercancel）で進行中のドラッグを全て終了。
// pointerupが届かず残留したドラッグが「戻った後に触ると勝手に移動する」原因だった（ヘルバ様報告）
function cancelTransientDrags(){
  try{ if(handleDrag) endHandleDrag(); }catch(_){ handleDrag=null; }
  try{ if(chainGizmoDrag) endChainGizmoDrag(); }catch(_){ chainGizmoDrag=null; }
  try{ if(chainDrag) endChainDrag(); }catch(_){ chainDrag=null; }
  scrubDrag=null; lightMove=null;
  try{ headDrop(); }catch(_){ hdGrab=null; }   // 目盛りをつかんだまま＝その位置で離した扱い（再生していたなら続ける）
  if(wallDrag){ wallDrag=null; try{ updateWallGhost(); }catch(_){} }
  if(box){ box=null; try{ selrect.style.display='none'; }catch(_){} }
}
addEventListener('blur',cancelTransientDrags);
document.addEventListener('visibilitychange',()=>{ if(document.hidden) cancelTransientDrags(); });
addEventListener('pointercancel',cancelTransientDrags);

// ---- box select ----
const selrect=document.getElementById('selrect');
let box=null;
const mainEl=document.getElementById('main');
function mainPos(e){ const r=mainEl.getBoundingClientRect(); return {x:e.clientX-r.left, y:e.clientY-r.top}; }
function screenPosOf(group){ const v=group.position.clone();
  if(group.userData.obj&&(group.userData.obj.kind==='wall'||group.userData.obj.kind==='arc'||group.userData.obj.kind==='chain')){
    // 位置がz原点基準のオブジェクトは先頭位置で判定
    const o=group.userData.obj; const bb=o.kind==='wall'?o.beat:o.b;
    v.set(NOTE_DX,BASE_Y+LAYER,(bb-viewBeat())*ZPB); }   // ノーツ帯のXオフセット込み（0のままだと判定点だけ旧位置に残り、壁/アーク/チェーンが範囲選択で拾えない・2026-07-18）
  v.project(camera);
  const r=cv.getBoundingClientRect(); return { x:(v.x+1)/2*r.width, y:(-v.y+1)/2*r.height, in:v.z<1 }; }

// bを含む1小節(4拍)クリップを作る場所（状態は変えない）: {tr,add}。top=true:一番上寄り/false:一番下寄りに探す。ロック中レーンは避ける。
// add=空きが無い（全て埋まり/ロック）ので一番上にレーンを足して track0 に作る。足せない（最大本数）なら null
function clipSlotAt(b,lk,top){
  const start=Math.max(0,Math.floor(b/4)*4), N=laneCountOf(lk);
  for(let i=0;i<N;i++){ const tr=top?i:N-1-i;   // top=上から / bottom=下(Layer1)から
    if(layerLockS.has(lk+tr)) continue;          // ロック中レーンには作らない
    if(laneOverlaps(start,4,lk,tr)) continue;    // 他クリップと重ならない段のみ
    return {tr,add:false}; }
  return N<LANE_MAX?{tr:0,add:true}:null;
}
function makeClipAt(b,lk,slot){   // clipSlotAt で決めた場所に空の1小節クリップを作る→track（slot.beat/len があればその範囲＝単独編集の空き）
  if(slot.add){ if(lk==='n') notesLanes++; else lightLanes++;
    laneShiftAll(lk,1); }   // 既存を1段下げ、track0を空ける（ソロ/ミュートはリセット・ロックは1段ずらす＝新track0は非ロック）
  const sec={id:'n'+(++_nid)+Math.random().toString(36).slice(2,6),beat:slot.beat!=null?slot.beat:Math.max(0,Math.floor(b/4)*4),track:slot.tr,lk,col:pickStripCol(),
    label:'Sheet',len:slot.len||4,kind:'sheet',content:{notes:[],bombs:[],walls:[],arcs:[],chains:[],lights:[]}};
  sections.push(sec); relinkDiffEdges(); return slot.tr; }
// 単独編集の行き先: 必ず単独編集のレーン。その拍にクリップがあればそれ、無ければそのレーンの1小節（前後のクリップと重なる分は詰めた空き）に新しいクリップ。
// 置けない（ロック・ミュート・他のソロで見えない）時は null（呼ぶ側が editOnlyRefuse で知らせる）
function editOnlyPlan(b){
  const tr=editOnlyTr;
  if(editOnlyBlockMsg()) return null;
  const mine=s=>secLk(s)==='n'&&s.kind!=='null'&&(s.track||0)===tr;
  if(sections.some(s=>mine(s)&&(s.beat||0)<=b+1e-6&&(s.beat||0)+(s.len||4)>b+1e-6)) return {tr};
  const start=Math.max(0,Math.floor(b/4)*4); let b0=start, b1=start+4;
  for(const s of sections){ if(!mine(s)) continue; const s0=s.beat||0, s1=s0+(s.len||4);
    if(s1<=b+1e-6&&s1>b0) b0=s1;
    if(s0>b+1e-6&&s0<b1) b1=s0; }
  return {tr,slot:{tr,add:false,beat:b0,len:b1-b0}};
}
// EDIT配置の対象クリップ決定ルール（ヘルバ様指定）: 無→作成／有→そのクリップ／重なり→①選択中②なければ一番下／全ロック→一番上に新規（空き無ければ上に新レーン）
// 行き先だけを求める（状態は変えない）: {tr}=既存のクリップ／{tr,slot}=クリップを作る（clipSlotAt）／null=作れない
function clipTrackPlan(b,lk){
  if(lk==='n'&&editOnlyTr!=null) return editOnlyPlan(b);   // 単独編集中は自動の振り分けを使わない（NLEで他のレーンのクリップを選んでいても単独編集のレーン）
  const cover=sections.filter(s=>secLk(s)===lk&&s.kind!=='null'&&(s.beat||0)<=b+1e-6&&(s.beat||0)+(s.len||4)>b+1e-6);
  if(!cover.length){ const slot=clipSlotAt(b,lk,false); return slot&&{tr:slot.tr,slot}; }   // クリップ無し→作成（一番下寄り）
  const isLk=c=>layerLockS.has(lk+(c.track||0));
  const sel=cover.find(c=>layerSel.has(c.id)&&!isLk(c)&&!linkIsKid(c));          // ①選択中クリップを優先（リンクの子は打てない）
  if(sel) return {tr:sel.track||0};
  const unlocked=cover.filter(c=>!isLk(c)), free=unlocked.filter(c=>!linkIsKid(c));   // リンクの子より他のクリップを優先（子しか無ければ子＝呼ぶ側が帯を出す）
  if(unlocked.length) return {tr:(free.length?free:unlocked).reduce((a,c)=>((c.track||0)>(a.track||0)?c:a)).track||0};   // ②一番下(track最大)
  const slot=clipSlotAt(b,lk,true); return slot&&{tr:slot.tr,slot};   // ③全ロック→一番上に新規
}
function clipTrackForBeat(b,lk){ const p=clipTrackPlan(b,lk); if(!p) return -1; if(p.slot) makeClipAt(b,lk,p.slot); return p.tr; }
// 3Dの配置: 行き先のクリップを決め、履歴を取ってからクリップを作る。クリップを自動で作る時（必要ならレーンも足す）は、置く物も含めて構造の履歴1つにまとめる
// ＝1回のUndoでクリップ・レーン・ずれたロックも戻る（以前は作った後に 'note'/'light' の履歴を取り、Undoで置いた物だけが消えて空のクリップ・レーンが残った）。
// 作らない時は従来どおり dom（'note'/'light'）の履歴。戻り値 {tr,made}。tr<0=作れない（何も変えず履歴も積まない）。置いた後に placeHistDone(made) を呼ぶ
function placeTrackHist(b,lk,dom){
  const p=clipTrackPlan(b,lk);
  if(!p) return {tr:-1,made:false};
  if(!p.slot){ snapshot(dom); return {tr:p.tr,made:false}; }
  const hd=p.slot.add?'diffs':'node';   // レーンを足すと他の難易度のクリップもずれる＝全難易度の履歴（自動ライティングと同じ）
  flushFlatEdits();                     // 履歴の中身（クリップのcontent）を今の3D編集に揃えてから取る
  pushHist(hd,dumpDomain(hd));
  makeClipAt(b,lk,p.slot);
  return {tr:p.tr,made:true};
}
function placeHistDone(made){ if(made){ _flatDirty=true; flushFlatEdits(); } }   // 置いた物を作ったクリップの content へすぐ書き込む＝構造の履歴（Undo/Redo）だけで置いた物も戻る
// ペースト用トラック解決: コピー元のトラックがその拍でまだ有効（クリップがあり非ロック）ならそのまま使う。
// ロック済み/クリップ消失なら通常配置と同じ規則へフォールバック（clipTrackForBeat＝全ロックなら新規クリップを自動作成）。
// ヘルバ様指摘: 「ペースト先の一番下トラックがロックされていたら、新規トラックを作ってでも別の場所へ」
function pasteTrackFor(b,lk,preferTr){
  if(lk==='n'&&editOnlyTr!=null) return clipTrackForBeat(b,lk);   // 単独編集中はコピー元のレーンを使わず単独編集のレーンへ
  if(preferTr!=null&&!layerLockS.has(lk+preferTr)){
    const cov=sections.find(s=>secLk(s)===lk&&s.kind!=='null'&&(s.track||0)===preferTr&&(s.beat||0)<=b+1e-6&&(s.beat||0)+(s.len||4)>b+1e-6);
    if(cov&&!linkIsKid(cov)) return preferTr;   // リンクの子へは貼らない（他の行き先へ）
  }
  return clipTrackForBeat(b,lk);
}
/** 今のブラシ（ノーツ・ボム）の物を1つ作る（履歴・クリップは呼ぶ側）→ 作った物 */
function addBrushObj(beat,x,y,tr){
  const n=brush.type==='bomb'?{kind:'bomb',beat,x,y,_tr:tr,raw:null}:{kind:'note',beat,x,y,c:brush.c,d:brush.d,_tr:tr,raw:null};
  arrOf(n.kind).push(n); addObj(n); return n; }
/** 物 o を今のブラシの物にする（履歴は呼ぶ側）→ 上書きした後の物。ノーツ同士＝色と向きを書き換える（アークの端も連動）・ノーツ⇔ボム＝前の物を消して置く。
 *  レーン（クリップ）は前の物のまま＝行き先の決まり（clipTrackPlan）で他のクリップへ移さない（リンクの親のノーツが外へ出て子から消える等を防ぐ）。
 *  同じマスに重なっていたほかの物（見えていて触れる物だけ）も消す＝上書きした後はマスに1つ */
function overwriteObj(o){
  for(let n;(n=[...notes,...bombs].find(x=>x!==o&&Math.abs(x.beat-o.beat)<1e-4&&x.x===o.x&&x.y===o.y&&!objLockedN(x)&&layerVisible('n',x._tr||0)));) removeObj(n);
  if(o.kind===brush.type){ o.c=brush.c; o.d=brush.d; refreshMesh(o); recolorLinkedSliders(o); redirLinkedSliders(o); return o; }   // ボム同士は違いが無い＝ここへ来るのはノーツだけ
  removeObj(o); return addBrushObj(o.beat,o.x,o.y,o._tr||0); }
function placeAt(cell){
  if(inNullRange(snapV(lockBeat))){ stat('⚠ NULLノードの範囲には配置できません'); return; }
  const b=snapV(lockBeat);
  // 置かない場合の確認はクリップを作る前に済ませる（以前は先にクリップ・レーンを自動で作り、ここで止まると履歴の無い空のクリップが残った）
  if(!sigConnected('notes')){ stat('⚠ ノーツの配線が切断中です（ノードエディタで再接続してから）'); return; }
  const atCell=n=>Math.abs(n.beat-b)<1e-4&&n.x===cell.x&&n.y===cell.y;
  const mine=n=>!objOffEditN(n);   // 単独編集中は単独編集のレーンの物だけを相手にする（オフなら全部）
  const over=cell.over||placeCellObj(cell,b);   // 上書きの相手（cell.over＝マウスの下の物。無ければマスにある見えている・触れる物）
  { const kid=linkPlaceBlock(b,'n',cell); if(kid){ linkBandKid(kid); return; } }   // 行き先がリンクの子（親より長い空白も）＝置かずに帯
  if(editOnlyTr!=null){
    // 単独編集: 他のレーンの物があるマス（単独編集のレーンの物は無い）をクリック＝書き換えずに帯（クリック自体は何もしない）
    const other=![...notes,...bombs].some(n=>atCell(n)&&mine(n))&&[...notes,...bombs].find(n=>atCell(n)&&!mine(n));
    if(other){ showEditOnlyBand(other); return; }
    if(editOnlyRefuse()) return;   // 単独編集のレーンがミュート中等＝置かずに知らせる
  }
  // ロック中のレーンにある物は上書きしない（以前は配置ブラシのクリックで向き・色が書き換わり、ロックしていないレーンへ移っていた）
  else if(!over&&[...notes,...bombs].some(n=>atCell(n)&&objLockedN(n))){
    stat('🔒 ロック中のレーンのオブジェクトは変更できません'); return; }
  if(over&&!brushDiff(over,brush).any) return;   // もう同じ物がある＝変化なし（履歴も積まない）
  let placed, made=false;
  if(over){ snapshot('note'); placed=overwriteObj(over); }
  else { const r=placeTrackHist(b,'n','note'); made=r.made;   // クリップが無い拍なら Layer1 の空きにクリップを自動生成（履歴ごと）
    if(r.tr<0){ stat('⚠ クリップを作れません（ノーツレーンが全て埋まっています）'); return; }
    placed=addBrushObj(b,cell.x,cell.y,r.tr); }
  selection=new Set([placed]);
  placeHistDone(made);
  gizmoMode=null;   // 置いた直後はギズモを出さない＝連続配置中にハンドルが次のクリックを奪わない（ギズモは既存をクリックで選択した時だけ）
  if(brush.type==='note'){ swingWarnCheckPlaced(placed);
    autoFlipPlaced(placed); }   // 置いたら向きを反転（オンの時だけ・その手の次の向きをブラシへ）
  brushMark();   // ここまでのブラシは使った＝次に手で変えるまで、置いた物のクリックは選択
  if(camMode==='place') selection.clear();   // 配置モードは置いた後に選択を残さない＝次を違う傾きで置ける（ヘルバ様指定）
}
// ---- 同じ向きの連続の警告（2026-10-01）----
// 同じ色で前後の振りと向きの差が0°/45°だと、振り返しができず以降の流れが崩れる。置いた瞬間にだけ判定し、
// 引っかかったノーツに赤枠＋ランプ＋短いビープ。赤枠は直す（向き変更・削除・Undo等）と定期再判定で消える。
// 判定の簡略化（譜面チェックほど厳密ではない）: 1/5拍未満の間隔はスライダー＝同じ振りとして判定しない／
// ドットは向きが無いので判定しない／間にボムがあれば意図的なリセットとみなして判定しない／チェーンは頭の向きで尾まで1振り。
let swingWarnOn=localStorage.getItem('bsnm_swingwarn')!=='0';   // 環境設定でOFF可（bsnm_*なので settings.json へ自動ミラー）
const swingWarnSet=new Set();
// 選択中に向き/色を変えたノーツ。選択から外れた時に判定する（回している途中で毎回鳴らさないため・2026-10-01）。
// 選択の外し方（A・クリック・範囲選択・Undo等）は経路が多いので、描画ループで「選択に入っていないもの」を拾う
const swingPending=new Set();
function swingPendingFlush(){ if(!swingPending.size) return;
  const done=[...swingPending].filter(n=>!selection.has(n)); if(!done.length) return;
  done.forEach(n=>swingPending.delete(n)); swingWarnCheckPlaced(done); }
let brushArrowD=1;   // Dキーでブラシをドットにする前の矢印（もう一度Dで戻す）
const SWING_SLIDER_GAP=0.2;
function swingItemsOf(c){ const out=[];
  for(const n of notes) if(n.c===c&&!n._ghost) out.push({o:n,beat:n.beat,end:n.beat,d:n.d});
  for(const ch of chains) if(ch.c===c&&!ch._ghost) out.push({o:ch,beat:ch.b,end:Math.max(ch.b,ch.tb??ch.b),d:ch.d});
  return out; }
function dirDiff(a,b){ const x=Math.abs((DIR_ANGLE[a]??0)-(DIR_ANGLE[b]??0))%360; return Math.min(x,360-x); }
// ---- 置いたら向きを反転（手ごとの次の向き・2026-12-13・利用者の要望） ----
// 逆向きに置くことが多いので、置いたら次の向きを 180 度反転しておき、そこから Alt+ホイール（±45°）・±90°（noteRot90L/R）で決める。
// 既定はオン（bsnm_autoFlip が '0' の時だけオフ＝キーが無い＝一度も切り替えていない人はオン・2026-12-13 利用者の決定。前は既定オフ＝'1' の時だけオン）。
// 入/切は G（noteAutoFlip）・ツールバーの向きの一覧の一番下の行・環境設定のアプリケーション設定の行（#autoFlipChk）。どこで変えても syncAutoFlipUI がほかを合わせる。
// 手（色 c）ごとの次の向き＝その手の、置く位置より前にある最後のノーツの逆向き（今の難易度・全部のレーン＝swingItemsOf と同じ。チェーンは頭の向き）。
// ボムは数えない・ドットはさかのぼって前のドットでない向きを使う・見つからなければ今のブラシのまま。
// 求める時: ①置いた直後（置いた向きの逆）②ブラシの色を切り替えた時（F・色のボタン）③オンにした時。ブラシが自動で決めた向きのままの間は、
// 置く位置（配置の拍）が動いた時にも求め直す（autoFlipTick・毎フレーム）。手で向きを変えたら（Alt+ホイール・向きのボタン・D・±90°・ノーツのクリックで写す等）、
// 次に置くまで求め直さない。手で変えたかは、自動で決めた時の向き・色と今のブラシを比べて見分ける（向きを変える経路ごとに印を付けなくてよい）
const DIR_OPP={0:1,1:0,2:3,3:2,4:7,7:4,5:6,6:5};   // 逆向き（Beat Saber の cutDirection）
const loadAutoFlip=()=>{ const v=opGet('autoFlip'); return v==null?opDefault('autoFlip',opMode):v!=='0'; };   // ChroMapper モードは別のキー・初めはオフ
let autoFlipOn=loadAutoFlip();
const _af={d:null,c:null,at:null};   // 自動で決めた向き（d=null＝手で決めた向き・オフ）・その時のブラシの色・置く位置（拍。null＝まだ一度も求めていない）
/** 手 c の、拍 beat より前（1e-4 より前）にある最後のノーツ（ドットは飛ばす）の逆向き。無ければ null */
function autoFlipDirFor(c,beat){ let best=null;
  for(const it of swingItemsOf(c)){ if(it.d===8||!(it.beat<beat-1e-4)) continue; if(!best||it.beat>best.beat) best=it; }
  return best&&DIR_OPP[best.d]!=null?DIR_OPP[best.d]:null; }
/** 今の置く位置（placeAt と同じ拍）。配置しない時は再生位置 */
function autoFlipBeat(){ return Math.max(0,snapV((camMode==='place'||placeMode)?lockBeat:cur)); }
function autoFlipBrush(d){ if(d==null) return; _bBase.d=d; if(d===brush.d) return; brush.d=d; refreshPal(); if(placeMode) refreshGhost(); }
function autoFlipMark(at){ _af.d=brush.d; _af.c=brush.c; _af.at=at; }
/** 置く位置 beat（省略＝今の置く位置）での今の手の次の向きをブラシへ入れ、自動の向きとして覚える */
function autoFlipSet(beat){ if(!autoFlipOn) return; const at=beat??autoFlipBeat();
  autoFlipBrush(autoFlipDirFor(brush.c,at)); autoFlipMark(at); }
/** ①置いた直後: 置いた向きの逆（ドットを置いたら、置いた拍までのドットでない最後の向きの逆） */
function autoFlipPlaced(n){ if(!autoFlipOn||!n||n.kind!=='note') return;
  autoFlipBrush(n.d!==8?DIR_OPP[n.d]:autoFlipDirFor(n.c,n.beat+2e-4)); autoFlipMark(autoFlipBeat()); }
/** ②ブラシの色を切り替えた時（手で決めた向きでも求め直す＝前の手のための向きを持ち越さない） */
function autoFlipColor(){ if(autoFlipOn) autoFlipSet(); }
/** 毎フレーム: 自動の向きのまま置く位置が動いたら求め直す。ブラシの向き・色が自動で決めた時と違えば手で変えた＝止める */
function autoFlipTick(){
  if(!autoFlipOn) return;
  if(_af.d==null){ if(_af.at===null&&!lightMode) autoFlipSet(); return; }   // 起動した時からオン（既定・2026-12-13）＝まだ一度も求めていなければ、オンにした時と同じく 1 回求める
  if(brush.d!==_af.d||brush.c!==_af.c){ _af.d=null; return; }
  if(lightMode) return;
  const at=autoFlipBeat(); if(at!==_af.at) autoFlipSet(at); }
/** ③入/切（ツールバーの向きの一覧・ショートカット noteAutoFlip・環境設定の行）。設定は bsnm_autoFlip（'1'／'0'・settings.json へ自動で写る） */
function setAutoFlip(on){ autoFlipOn=!!on; opSet('autoFlip',autoFlipOn?'1':'0');
  if(autoFlipOn) autoFlipSet(); else _af.d=null;
  syncAutoFlipUI();
  showOk(autoFlipOn?t('msg.autoFlipOn','置いたら向きを反転: オン（置くたびに、その手の次の向きを逆向きにします）'):t('msg.autoFlipOff','置いたら向きを反転: オフ')); }
function syncAutoFlipUI(){ const ck=document.getElementById('autoFlipChk'); if(ck) ck.checked=autoFlipOn;   // 環境設定の行
  const el=document.getElementById('tbAutoFlip'); if(!el) return;
  el.classList.toggle('afOn',autoFlipOn);
  const ky=el.querySelector('.afKey'); if(ky) ky.textContent=comboStr(effBind('noteAutoFlip'));   // キーは bsnm_keymap 由来＝textContent・title（innerHTML に入れない）
  el.title=tf('tb.autoFlipTip','オンにすると、ノーツを置くたびにその手（色）の次の向きを逆向きにします。そこから Alt+ホイール（±45°）・{v}／{b}（±90°）で決めます',
    {v:comboStr(effBind('noteRot90L')),b:comboStr(effBind('noteRot90R'))}); }
{ const ck=document.getElementById('autoFlipChk');   // 環境設定（アプリケーション設定）の「置いたら向きを反転」の行
  if(ck){ ck.checked=autoFlipOn; ck.addEventListener('change',()=>{ if(ck.checked!==autoFlipOn) setAutoFlip(ck.checked); }); } }
/** ±90° 回す（step=+1 時計回り・-1 反時計回り）。対象の決め方は Alt+ホイール（±45°）と同じ＝カーソルの下が選択中のノーツなら選択中のノーツ全部、
 *  それ以外はブラシ。ドットは Alt+ホイールと同じく矢印へ戻す（1 刻み）＝矢印と混ざったドットはドットのまま */
function rot90(d,step){ return d===8?rotStepNoDot(d,step):rotStepNoDot(d,2*step); }
function rotate90(step){
  const hov=objUnder();
  const targets=(hov&&hov.kind==='note'&&selection.has(hov))?[...selection].filter(o=>o.kind==='note'):[];
  if(targets.length){ const now=performance.now();
    if(now-lastRotTime>500||lastRotTarget!==hov) snapshot();   // 続けて回した分は Undo 1 回（Alt+ホイールと同じ）
    lastRotTime=now; lastRotTarget=hov;
    const arrows=targets.filter(n=>n.d!==8), rot=arrows.length?arrows:targets;
    rot.forEach(n=>{ n.d=rot90(n.d,step); refreshMesh(n); redirLinkedSliders(n); swingPending.add(n); });
    _flatDirty=true;   // 続けて回した分（snapshot を積まない刻み）もクリップの中身へ
    brush.d=rot[rot.length-1].d; refreshPal(); brushMark('d');   // 選んだノーツについていった向き＝手で変えたブラシではない
    if(placeMode) refreshGhost();
    metaDirty=true;
    stat(tf('msg.rotate','回転: {dir}{mult}',{dir:DIRICON[rot[0].d],mult:targets.length>1?` ×${targets.length}`:''})); }
  else { brush.d=rot90(brush.d,step); refreshPal();
    if(placeMode) refreshGhost();
    stat(tf('msg.brushDir','ブラシ向き: {dir}',{dir:DIRICON[brush.d]})); } }
/** nの前後の振りのうち、向きの差が45°以下の相手 {prev,next}（無ければnull） */
function swingConflicts(n){
  const none={prev:null,next:null};
  if(!n||n.kind!=='note'||n.d===8||n._ghost) return none;
  const EPS=1e-4, items=swingItemsOf(n.c);
  let prev=null, next=null;
  for(const it of items){ if(it.o===n) continue;
    if(it.beat<n.beat-EPS){ if(!prev||it.end>prev.end) prev=it; }
    else if(it.beat>n.beat+EPS){ if(!next||it.beat<next.beat) next=it; } }
  const bombBetween=(b0,b1)=>bombs.some(x=>x.beat>b0+EPS&&x.beat<b1-EPS);
  const bad=(it,b0,b1)=>it&&it.d!==8&&b1-b0>=SWING_SLIDER_GAP&&!bombBetween(b0,b1)&&dirDiff(it.d,n.d)<=45;
  return {prev:bad(prev,prev&&prev.end,n.beat)?prev.o:null, next:bad(next,n.beat,next&&next.beat)?next.o:null}; }
function swingViolation(n){ const c=swingConflicts(n); return c.prev||c.next; }
function swingBeep(){ try{ if(actx.state==='suspended') actx.resume();
  const t0=actx.currentTime;
  [[0,520],[0.09,390]].forEach(([dt,f])=>{ const o=actx.createOscillator(); o.type='triangle'; o.frequency.value=f;
    const g=actx.createGain(); g.gain.setValueAtTime(0.3,t0+dt); g.gain.exponentialRampToValueAtTime(0.001,t0+dt+0.08);
    o.connect(g); g.connect(masterGain); o.start(t0+dt); o.stop(t0+dt+0.09); }); }catch(_){} }
function updateSwingLamp(flash){ const el=document.getElementById('swingLamp'); if(!el) return;
  el.style.display=swingWarnOn?'':'none';
  el.classList.toggle('on',swingWarnOn&&swingWarnSet.size>0);
  if(flash){ el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); } }
/** 置いた/向きを変えたノーツ（1個または配列）を判定する。複数でも音とメッセージは1回だけ */
function swingWarnCheckPlaced(arg){
  if(!swingWarnOn||!arg) return;
  // 前と同じ向き＝置いたノーツが悪い→置いたノーツに赤枠／後ろと同じ向き＝前からの流れでは後ろが崩れている→後ろのノーツに赤枠
  // （途中を消して向きを変えて置き直した時、正しく置いた方に赤枠が出ないように・2026-10-01）。チェーンには赤枠を出せないので置いたノーツへ
  // 複数は時刻順に見る（一緒に回した隣どうしは「後ろ側」に赤枠＝1個ずつ置いた時と同じ結果）
  const list=(Array.isArray(arg)?arg:[arg]).filter(n=>n&&n.kind==='note'&&notes.includes(n)).sort((a,b)=>a.beat-b.beat);
  let first=null;
  for(const n of list){ const c=swingConflicts(n);
    if(c.prev) swingWarnSet.add(n); else swingWarnSet.delete(n);
    if(c.next) swingWarnSet.add(c.next.kind==='note'?c.next:n);
    if(!first&&(c.prev||c.next)) first=c; }
  if(!first){ updateSwingLamp(false); return; }
  updateSwingLamp(true); swingBeep();
  const prev=first.prev, other=first.prev||first.next;
  const ob=other.kind==='chain'?other.b:other.beat;
  if(prev) stat(tf('msg.swingWarn','⚠ 同じ向きが続いています（{beat}拍の{dir}と同じ向き）',{beat:+ob.toFixed(3),dir:DIRICON[other.d]}));
  else stat(tf('msg.swingWarnNext','⚠ 後ろの{beat}拍の{dir}が同じ向きになりました（赤枠）',{beat:+ob.toFixed(3),dir:DIRICON[other.d]})); }
/** 今の難易度の全部のノーツを調べて、同じ向きの連続に赤枠とランプを付ける（音・知らせは出さない）。2026-12-18 利用者の決定:
 *  前は置いた時（向きを変えた時）だけ調べていて、開き直すと赤枠が消えた。ノーツの並びが入れ替わった時（開く・難易度を替える・Undo で戻す＝_tick が見張る）と、
 *  警告をオンにした時に呼ぶ。判定は swingConflicts の「前」と同じ（前の同じ色の物＝終わりが一番遅い物・ドット・1/5 拍未満・間のボムは判定しない）。
 *  1 つずつ swingConflicts を呼ぶと全部の組を比べる（数千個で重い）ので、拍の順に 1 回なめる */
let _swingScanned=null;
function swingWarnScanAll(){ _swingScanned=notes; swingWarnSet.clear();
  if(!swingWarnOn){ updateSwingLamp(false); return; }
  const EPS=1e-4, bb=bombs.map(b=>b.beat).sort((a,b)=>a-b);
  const bombBetween=(b0,b1)=>{ let lo=0, hi=bb.length; while(lo<hi){ const m=(lo+hi)>>1; if(bb[m]<=b0+EPS) lo=m+1; else hi=m; } return lo<bb.length&&bb[lo]<b1-EPS; };
  for(const c of [0,1]){
    const items=swingItemsOf(c).map((it,i)=>({...it,i})).sort((a,b)=>a.beat-b.beat||a.i-b.i);
    let best=null, j=0;   // best＝今のノーツより前（拍が EPS より前）の物のうち、終わりが一番遅い物（同じなら swingItemsOf で先の物＝swingConflicts と同じ）
    for(const it of items){ const n=it.o;
      while(j<items.length&&items[j].beat<it.beat-EPS){ const p=items[j++]; if(!best||p.end>best.end||(p.end===best.end&&p.i<best.i)) best=p; }
      if(n.kind!=='note'||n.d===8||!best) continue;
      if(best.d!==8&&it.beat-best.end>=SWING_SLIDER_GAP&&!bombBetween(best.end,it.beat)&&dirDiff(best.d,n.d)<=45) swingWarnSet.add(n); } }
  updateSwingLamp(false); }
let _swingRecheckAt=0;
function swingWarnRecheck(){ _swingRecheckAt=performance.now();
  if(!swingWarnSet.size) return;
  for(const n of [...swingWarnSet]) if(!swingWarnOn||!notes.includes(n)||!swingViolation(n)) swingWarnSet.delete(n);
  updateSwingLamp(false); }
function setSwingWarnOn(on){ swingWarnOn=!!on; try{ localStorage.setItem('bsnm_swingwarn',swingWarnOn?'1':'0'); }catch(_){}
  const el=document.getElementById('swingWarnOn'); if(el) el.checked=swingWarnOn;
  if(!swingWarnOn) swingWarnSet.clear(); else swingWarnScanAll();   // オンにしたら、今ある物も調べる（音は出さない）
  updateSwingLamp(false); }
{ const el=document.getElementById('swingWarnOn');
  if(el){ el.checked=swingWarnOn; el.addEventListener('change',()=>setSwingWarnOn(el.checked)); }
  const lamp=document.getElementById('swingLamp');   // クリック=赤枠のノーツのうち一番手前へ移動
  if(lamp) lamp.addEventListener('click',()=>{ const ns=[...swingWarnSet].filter(n=>notes.includes(n)); if(!ns.length) return;
    const b=Math.min(...ns.map(n=>n.beat)); if(playing) pause(); cur=b; offset=beatToTimeTM(cur); tlFollow(cur); });
  updateSwingLamp(false); }
// 赤枠（重複の黄色枠より一回り大きい）
const swingPool=[];
function ensureSwingPool(n){ while(swingPool.length<n){ const g=new THREE.Group();
  g.add(new THREE.Mesh(selGeom,new THREE.MeshBasicMaterial({color:0xff3344,transparent:true,opacity:0.16,depthWrite:false})));
  g.add(new THREE.LineSegments(selEdge,new THREE.LineBasicMaterial({color:0xff3344})));
  g.traverse(c=>{ c.raycast=()=>{}; });
  g.visible=false; scene.add(g); tagHelper(g); swingPool.push(g); } }
function deleteNoteBombAt(e){   // 配置モードの右クリック: マウス下のノーツ/ボム/壁を削除（ヘルバ様指定）
  const o=placeHit(e);
  if(o&&(o.kind==='note'||o.kind==='bomb'||o.kind==='wall')){ snapshot(); removeObj(o); metaDirty=true; stat(tf('msg.deleted','削除しました')); return true; }
  if(!o&&(editOnlyClickOther(e)||linkClickKid(e))) return true;   // 単独編集: 他のレーンの物は消さずに帯／リンクの子の物も消さずに帯
  return false;
}
// 配置モードの壁は段階式（ヘルバ様指定）:
//  ①クリック=一番小さい壁を仮配置→高さ調整へ ②マウス追従で高さ変動→クリックで確定→奥行き調整へ ③マウス追従で奥行き変動→クリックで確定=終了
function wallPlaceClick(e){
  if(wallStage){                                // 進行中: クリックで確定→次ステージ（横幅→高さ→奥行き→終了）
    if(wallStage.stage==='width'){ wallStage.stage='height'; applyWallStage(); stat(tf('msg.wallStageH','壁: 高さを調整（クリックで確定）')); }
    else if(wallStage.stage==='height'){ wallStage.stage='depth'; applyWallStage(); stat(tf('msg.wallStageD','壁: 奥行きを調整（クリックで確定）')); }
    else { const w=wallStage.wall; wallStage=null; wallDimArrows.visible=false; selection=new Set([w]); metaDirty=true; stat(tf('msg.wallDone','壁を確定しました')); }
    return;
  }
  const cHit=raycaster.intersectObjects(cellPlanes)[0];   // 新規: 一番小さい壁を仮配置
  if(!cHit) return;
  const {x,y}=cHit.object.userData;
  const wb=snapV(lockBeat);
  if(inNullRange(wb)){ stat('⚠ NULLノードの範囲には配置できません'); return; }
  if(!sigConnected('notes')){ stat('⚠ ノーツの配線が切断中です（ノードエディタで再接続してから）'); return; }   // クリップを自動で作る前に確認（placeAtと同じ）
  if(editOnlyRefuse()) return;   // 単独編集のレーンがミュート中等＝置かずに知らせる
  { const kid=linkPlaceBlock(wb,'n'); if(kid){ linkBandKid(kid); return; } }   // 行き先がリンクの子＝置かずに帯
  const {tr:wtr,made}=placeTrackHist(wb,'n','note');   // クリップが無い拍なら自動生成（クリップ・レーンごと1つの履歴＝placeAtと同じ）
  if(wtr<0){ stat('⚠ クリップを作れません（ノーツレーンが全て埋まっています）'); return; }
  const n={kind:'wall',beat:wb,x,y,dur:WALL_MIN_DUR,w:1,h:1,_tr:wtr,raw:null};   // 1ボックス分からスタート
  walls.push(n); addObj(n); placeHistDone(made);
  wallGhost.visible=false; wallHoverCell=null;
  wallStage={wall:n, stage:'width', baseX:x, baseY:y, made};   // 起点マスを保持（横幅/高さは起点からの双方向スパン）。made=クリップを自動で作った（中止の時に作る前へ戻す）
  updateWallDimArrows();
  stat(tf('msg.wallStageW','壁: 横幅を調整（クリックで確定）'));
}
// マウス追従で仮配置中の壁を更新（高さ=マス段 / 奥行き=床の拍）
function applyWallStage(){
  if(!wallStage) return;
  const w=wallStage.wall;
  if(wallStage.stage==='depth'){
    if(raycaster.ray.intersectPlane(floorPlane,_fv)){
      const b=Math.max(0,snapV(viewBeat()+_fv.z/ZPB));
      const nd=Math.max(WALL_MIN_DUR, +(b-w.beat).toFixed(4));
      if(Math.abs(nd-w.dur)>1e-4){ w.dur=nd; refreshMesh(w); _flatDirty=true; }   // _flatDirty=クリップの content へも反映（以前は仮配置の時点の大きさのまま残り、後の再構築で戻ることがあった）
    }
  } else {
    // 横幅/高さ: 壁の深さに縦平面を置き、マウスのX/Yを読む（グリッド外・再生ヘッド外でも柔軟に効く・ヘルバ様指定）
    const m=meshes.find(mm=>mm.obj===w);
    const wz=m?m.group.position.z:(w.beat-cur)*ZPB;
    _wallHPlane.set(_zNormal,-wz);
    if(raycaster.ray.intersectPlane(_wallHPlane,_fv)){
      if(wallStage.stage==='width'){
        const col=Math.max(0,Math.min(3, Math.round(1.5-(_fv.x-NOTE_DX)/LANE)));   // 起点からの双方向スパン（NOTE_DXを外してから）
        const x0=Math.min(wallStage.baseX,col), nw=Math.abs(col-wallStage.baseX)+1;
        if(x0!==w.x||nw!==w.w){ w.x=x0; w.w=nw; refreshMesh(w); _flatDirty=true; }
      } else {   // height: 起点からの双方向スパン（最上段でも下へ伸ばせる・ヘルバ様指定）
        const layer=Math.max(0,Math.min(2, Math.round((_fv.y-BASE_Y)/LAYER)));
        const y0=Math.min(wallStage.baseY,layer), nh=Math.abs(layer-wallStage.baseY)+1;
        if(y0!==w.y||nh!==w.h){ w.y=y0; w.h=nh; refreshMesh(w); _flatDirty=true; }
      }
    }
  }
  updateWallDimArrows();
}
// 仮配置中の壁を撤去（右クリック/Esc/モード離脱）
function cancelWallStage(){
  if(!wallStage) return;
  removeObj(wallStage.wall);
  const e=undoStack.length?undoStack.pop():null;   // 仮配置時のスナップショットも捨てる
  if(wallStage.made&&e){ _flatDirty=false; restoreDomain(e.d,e.s); }   // 自動で作ったクリップ・レーンも消して仮配置の前へ戻す（仮の壁は捨てるので、今の3D編集は content へ書き戻さない）
  else _flatDirty=true;   // 消した壁を content からも消す（content には仮配置の時点の壁が書き込まれていて、後の再構築で復活していた）
  wallStage=null; wallDimArrows.visible=false;
  stat(tf('msg.wallCancel','壁の配置を中止しました'));
}

/** 3Dビューの左・右クリックの頭。through＝矢印の下の物のクリックをやり直す時（つまみは見ない） */
function mainDown(e,through){
  if(pieOpen) return;
  { const ae=document.activeElement; if(ae&&ae.blur&&/^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName||'')) ae.blur(); }   // 3Dビューをクリックしたら入力欄のフォーカスを外す＝以後の単キー(F色切替/S/W等)が確実に効く。入力欄にフォーカスが残るとkeydownが7339で全遮断され「配置中にFが効かない」が起きる（ヘルバ様報告 2026-07-14）
  selWatch(lightMode?'light':'note');   // 3Dの選択変化も1動作として履歴へ
  const cm=opMode==='cm'; if(cm&&cmMainDown(e)) return;   // ChroMapper モードだけのクリック（修飾キー付き・右ボタン・消す道具）
  // チェーン曲線ギズモ
  // placeMode(常時武装)ではなくShiftの有無で門を作る＝素クリックはチェーン/アークの掴み・編集を通し、Shiftは選択/範囲選択へ落とす
  if(e.button===0&&!lightMode&&!e.shiftKey&&!through){ setPtr(e);
    const cgH=pickChainGizmo(e);
    if(cgH){ startChainGizmoDrag(cgH); return; }
    const chH=pickChainHandle(e);
    if(chH){ startChainDrag(chH,e); return; }
    const ep=pickCurveEndpoint(e);
    if(ep&&(!cm||selection.has(ep.obj))){   // ChroMapper モード: 選んでいないアーク・チェーンの上では、つかまずに置く
      selection=new Set([ep.obj]);
      if(ep.obj.kind==='chain'){   // 部位でモード決定: 頭=親選択(緑+全体移動) / 尾=修正モード(青+スライダー)（ヘルバ様指定）
        chainSelPart=(ep.role==='head')?'head':'child';
        gizmoMode=chainSelPart==='head'?'move':null;
        stat(chainSelPart==='child'
          ? tf('msg.chainEditChild','チェーン(子): スライダー=分割/詰め ・ ミニギズモ=頭/尾の移動')
          : chainEditMsg());
      } else if(ep.obj.kind==='arc'){   // アーク: 頭/尾どちらを掴んでも全体移動ギズモ+ミニギズモを併用（チェーンの「子」相当・部位モード分けは不要）
        gizmoMode='move';
        stat(opMode==='cm'?tf('msg.arcEditCm','アーク: 頭/尾ドラッグ=XYZ移動 ／ その上で Alt+ホイール=mu・Shift+ホイール=tmu')
          :tf('msg.arcEdit','アーク: 頭/尾ドラッグ=XYZ移動 ／ 端点上Alt+ホイール=向き ／ Alt+ホイール=mu・Ctrl+Alt=tmu・Shift+Alt=巻き方向'));
      } else { gizmoMode=null; syncGizmoForSelection(); }
      startChainDrag({role:ep.role,chain:ep.obj},e);
      return;
    } }
  // ギズモハンドル → ドラッグ開始
  if(e.button===0&&gizmo.visible&&!through){ setPtr(e);
    const g=gizmoPick();
    if(g&&startHandleDrag(g.userData.arrow)){   // 動かさずに離したら、矢印の下の物のクリックにする（gizmoClick）
      if(!lightMode&&!pasteFollow) handleDrag.click={e,hit:objUnder(e)};
      return; } }
  // ペーストゴースト: 床クリックで確定（ギズモ/オブジェクト以外）
  if(pasteFollow&&e.button===0&&!lightMode&&!placeMode&&!e.shiftKey){ setPtr(e);
    const n=objUnder(e);
    if(!n){
      const cell=hoverGridCell();
      if(cell||raycaster.ray.intersectPlane(floorPlane,_fv)){ pasteFloorClick=true; return; } }
  }
  // 拍番号レーン: クリック=その拍へジャンプ／そのままドラッグ=スクラブ（NLEルーラーと同じ操作。赤ライン自体のドラッグは廃止）
  if(e.button===0){ setPtr(e);
    const nh=raycaster.intersectObject(numStrip)[0];
    if(nh){ if(playing) pause();
      if(vwB==null) vwB=viewBeat();                      // ビューを固定: 画面は動かず、ヘッドがクリック位置へ飛んでくる（NLEと同じ）
      curAnim=null;
      // 着地拍=黄ライン(hoverBeat)そのもの＝見えている値と必ず一致（帯と床の交差面の高さ差による半拍ズレを排除）
      cur=Math.max(0,(hoverBeat!=null)?hoverBeat:snapV(vwB+nh.point.z/ZPB)); offset=beatToTimeTM(cur);
      scrubDrag=true; return; } }                        // そのままドラッグ=固定ビュー上で絶対シーク（NLEルーラーと同じ。ビューは一切動かさない）
  // ペースト追従中の右クリック=取消（NLEの layerPaste と同じ流儀・ヘルバ様指定 2026-07-18）。
  // 削除や配置より手前で拾う＝ゴーストを消すだけで他の操作は起こさない
  if(e.button===2&&pasteFollow){ e.preventDefault(); cancelPasteFollow(); return; }
  if(e.button===2&&lightMove){ e.preventDefault(); cancelLightMove(); return; }   // ライトのペースト追従も同様に右クリックで取消
  // ライト編集モード: レーンへ配置 / 右クリックで削除（外れたら終了）
  if(lightMode){ setPtr(e); refreshLightHover();
    if(e.button===0&&lightMove){ lightMove=null; stat('ライト移動確定'); return; }   // ペースト追従の確定（数字の盾より前＝確定を邪魔しない）
    // 数字が盾になるのは「その奥に箱が無いとき」だけ。箱が有れば箱を優先＝真上寄りの角度で数字が箱に重なっても掴める
    // （ヘルバ様報告 2026-07-17: 盾が効きすぎて一切クリックできなかった）
    if(cm&&e.button===0&&!e.shiftKey&&lightHover){ placeLight(); return; }   // ChroMapper モード: 素のクリックはいつも置く（同じ拍・同じレーンの物は置き換え）。選ぶのは Shift+クリック
    if(overLightNumRay()&&!lightUnder(e)) return;   // 数字だけの上＝選択/配置/削除/範囲選択の起点、どれも起こさない
    if((e.button===0||e.button===2)&&!e.ctrlKey&&!lightUnder(e)){ const kev=linkKidLightUnder(e);   // リンクの子のライトの上＝選択・削除せずに帯
      if(kev){ linkBandKid(linkKidAt('l',kev._tr,kev.beat)); return; } }
    if(e.button===0&&e.shiftKey){
      const ex=lightUnder(e)||hoverLightEvent();
      if(ex){ lightSelection.has(ex)?lightSelection.delete(ex):lightSelection.add(ex); cmAnchor=ex;
        gizmoMode=lightSelection.size?'move':null; return; }   // Shift+クリック=追加/解除
      const p=mainPos(e); box={x0:p.x,y0:p.y,light:true,add:true}; return; }   // Shift=追加範囲選択
    if(e.button===0&&e.ctrlKey&&lightHover){ placeLight(); return; }               // Ctrl+左=強制配置＝配置済みライトの上にも重ねられる（選択に化けない逃げ道）
    if(e.button===0){
      const ex=lightUnder(e)||(lightHover?hoverLightEvent():null);   // 見えているチップを最優先（配置モードでも拾える）
      if(ex){ lightSelection=new Set([ex]); gizmoMode='move';                      // 配置済みライトの上=選択＋移動ギズモ（セレクトツール廃止・ヘルバ様指定）
        stat(tf('msg.lightSel','選択: {lane} 拍{beat} {desc}',{lane:(LIGHT_LANES[laneIdxByType[ex.et]]||{}).n||'',beat:ex.beat,desc:lightDesc(laneKind(ex.et),ex.i,ex.f,getLightChroma(ex))})); return; }
      if(lightHover){ placeLight(); return; }                                      // レーン上の空き=配置
      const p=mainPos(e); box={x0:p.x,y0:p.y,light:true}; return; }   // レーン外の左ドラッグ=範囲選択・クリックのみ=解除（NLEと同じ）
    if(e.button===2){ if(lightHover) deleteLightAt(); return; }   // 右=削除に統一（ヘルバ様指定）。何もない場所の右クリックでノーツモードへは戻さない
  }
  // 配置モード＋配置系ブラシ: 左=配置 / 右=削除。Shift付きは必ず下の選択・範囲選択へ落とす（以前はここで飲み込まれ、Shift範囲選択がブラシ武装中に効かなかった＝ヘルバ様報告）
  if(camMode==='place'&&!lightMode&&placeMode&&!e.shiftKey){
    if(e.button===0){ setPtr(e);
      // 段階式の壁を調整中は選択へ落とさない＝2回目以降のクリックが「今置いた壁の選択」に吸われて
      // ステージ（横幅→高さ→奥行き）が進まなくなる（ヘルバ様報告 2026-07-17）
      if(wallStage){ wallPlaceClick(e); return; }
      const hit=placeHit(e);
      if(!cm&&!hit&&(editOnlyClickOther(e)||linkClickKid(e))) return;   // 単独編集: 他のレーンの物の上＝帯だけ（置かない・選ばない）／リンクの子の物の上も帯だけ
      if((cm||!hit)&&brush.type==='wall'){ wallPlaceClick(e); return; }   // 段階式（仮配置→高さ→奥行き）
      refreshHoverVisuals();
      const {act,obj:n}=placePlan(hit);
      if(act==='over') placeAt({x:n.x,y:n.y,over:n});   // 手で変えたブラシで、置く拍にある物の上=上書き（2026-12-17）
      else if(act==='select'){ selection=new Set([n]); syncGizmoForSelection();   // 配置済みノーツの上=選択（セレクトツール廃止・ヘルバ様指定）
        brushFrom(n); }
      else if(ghostCell) placeAt(ghostCell);
      return; }
    if(e.button===2){ if(wallStage){ cancelWallStage(); return; } deleteNoteBombAt(e); return; }   // 右クリック=（壁作成中は中止）/ 削除
  }
  if(e.button===0){
    // 段階式の壁を調整中は選択へ落とさない（上の配置モード側と同じ理由）
    if(wallStage&&placeMode&&!e.shiftKey){ setPtr(e); wallPlaceClick(e); return; }
    if(cm&&placeMode&&!e.shiftKey){ setPtr(e);   // ChroMapper モードのカメラ固定モード: 枠の中＝置く・置き換え。枠の外の物の上＝何もしない（選ぶのは Shift+クリック）・空き＝範囲選択（下へ）
      if(brush.type==='wall'&&raycaster.intersectObjects(cellPlanes)[0]){ wallPlaceClick(e); return; }
      const p=placePlan(placeHit(e)); if(p.act==='over'){ placeAt({x:p.obj.x,y:p.obj.y,over:p.obj}); return; } if(ghostCell){ placeAt(ghostCell); return; }
      if(objUnder(e)){ stat(t('msg.cmShiftSel','選ぶのは Shift+クリックです')); return; } }
    if(editOnlyClickOther(e)||linkClickKid(e)) return;   // 単独編集: 他のレーンの物の上＝帯だけ（選択・配置・範囲選択の起点にしない）／リンクの子の物の上も帯だけ
    // 配置済みオブジェクトの上では配置しない＝クリックで選択（セレクトツール廃止・ヘルバ様指定）。空きの時だけブラシで配置する
    const _hit=(!cm&&!e.shiftKey&&placeMode)?objUnder(e):null;
    // 壁は配置モードと同じ段階式（①クリックで仮配置→横幅 ②高さ ③奥行き）に統一。
    // 旧: 編集モードだけ床ドラッグ式で挙動が食い違っていた（ヘルバ様報告 2026-07-17）
    if(!cm&&placeMode&&!_hit&&brush.type==='wall'&&!e.shiftKey){ setPtr(e); wallPlaceClick(e); return; }
    const plan=!cm&&placeMode&&!e.shiftKey?placePlan(_hit):null;   // 配置モードと同じ決まり（上書き・選択・配置）
    if(plan&&plan.act==='over'){ placeAt({x:plan.obj.x,y:plan.obj.y,over:plan.obj}); return; }
    if(plan&&!plan.obj&&ghostCell){ placeAt(ghostCell); return; }
    if(e.shiftKey){
      const n=objUnder(e);
      if(n){ if(n.kind==='chain'&&!selection.has(n)){ const part=pickChainPart(e); chainSelPart=(part&&part.obj===n&&part.role==='head')?'head':'child'; }
        selection.has(n)?selection.delete(n):selection.add(n); cmAnchor=n; syncGizmoForSelection(); }   // 選択があれば自動で移動モード
      else { const p=mainPos(e); box={x0:p.x,y0:p.y,add:true}; }   // Shift=追加選択
      return;
    }
    const n=plan&&plan.obj||objUnder(e);
    if(n){ selection=new Set([n]);
      if(pasteFollow) return;   // ゴースト配置中は選択を変えない
      if(n.kind==='chain'){
        const part=pickChainPart(e);   // どの部位を掴んだか: 頭=全体移動 / 子(リンク・尾)=調整モード（ヘルバ様指定）
        chainSelPart=(part&&part.obj===n&&part.role==='head')?'head':'child';   // 頭の箱を掴んだ時だけ親選択・他は全て修正モード（ヘルバ様指定）
        gizmoMode=chainSelPart==='child'?null:'move';
        stat(chainSelPart==='child'
          ? tf('msg.chainEditChild','チェーン(子): スライダー=分割/詰め ・ ミニギズモ=頭/尾の移動')
          : chainEditMsg());
      }
      else { gizmoMode='move';
        brushFrom(n); } }
    else { if(pasteFollow) return; const p=mainPos(e); box={x0:p.x,y0:p.y}; }   // 空き左ドラッグ=範囲選択
  } else if(e.button===2&&placeMode){          // 右=削除に統一（セレクトツール廃止で「配置モードを抜ける」行き先が無くなったため・ヘルバ様指定）
    if(wallStage){ cancelWallStage(); return; }
    deleteNoteBombAt(e);
  }
}
cv.addEventListener('pointerdown',e=>mainDown(e));
/** 矢印を押して動かさずに離した: 下に別の物があれば選ぶ・手で変えたブラシなら上書き（矢印が隣のノーツに重なっていても、押すだけで選べる）。
 *  空きのマスには置かない（矢印を外した時に新しいノーツが置かれないように）・選択中の物の上なら選択はそのまま */
function gizmoClick({e,hit}){
  if(opMode==='cm'){ mainDown(e,true); return; }   // ChroMapper モード: 矢印を押すだけなら、矢印が無い時と同じクリック（置く・置き換える）
  if(!hit||!meshes.some(m=>m.obj===hit)) return;
  if((placeMode&&placePlan(hit).act==='over')||!selection.has(hit)) mainDown(e,true); }
addEventListener('pointermove', e=>{
  if(box){ const p=mainPos(e);
    const x=Math.min(box.x0,p.x), y=Math.min(box.y0,p.y), w=Math.abs(p.x-box.x0), h=Math.abs(p.y-box.y0);
    Object.assign(selrect.style,{display:'block',left:x+'px',top:y+'px',width:w+'px',height:h+'px'}); }
});
addEventListener('pointerup', e=>{
  const wasHandleDrag=!!handleDrag;
  if(scrubDrag){ scrubDrag=null; if(camMode==='place'){ vwB=null; vwPlayD=null; } return; }   // 配置モード=拍ラベルのクリック/スクラブ後はヘッド追従へ復帰（ビュー固定を残さない・ヘルバ様指定）
  if(chainGizmoDrag){ endChainGizmoDrag(); return; }
  if(chainDrag){ endChainDrag(); return; }
  if(handleDrag){ const ck=handleDrag.click, changed=endHandleDrag(); if(ck&&!ck.moved&&!changed) gizmoClick(ck); return; }
  if(pasteFloorClick&&!box&&!wasHandleDrag){ pasteFloorClick=false; confirmPasteFollow(); return; }
  pasteFloorClick=false;
  if(wallDrag){                                       // 壁: ドラッグ確定
    const wb=snapV(lockBeat);
    if(!sigConnected('notes')){ wallDrag=null; updateWallGhost();   // クリップを自動で作る前に確認（placeAtと同じ）
      stat('⚠ ノーツの配線が切断中です（ノードエディタで再接続してから）'); return; }
    if(editOnlyRefuse()){ wallDrag=null; updateWallGhost(); return; }   // 単独編集のレーンがミュート中等＝置かずに知らせる
    { const kid=linkPlaceBlock(wb,'n'); if(kid){ wallDrag=null; updateWallGhost(); linkBandKid(kid); return; } }   // 行き先がリンクの子＝置かずに帯
    const {tr:wtr,made}=placeTrackHist(wb,'n','note');   // クリップが無い拍なら Layer1 の空きに自動生成（クリップ・レーンごと1つの履歴＝placeAtと同じ）
    if(wtr<0){ wallDrag=null; updateWallGhost(); stat('⚠ クリップを作れません（ノーツレーンが全て埋まっています）'); return; }
    const s=wallSpan();
    const rows=s.y1-s.y0+1;
    const n={kind:'wall',beat:wb,x:s.x0,y:s.y0,dur:Math.max(snap,wallDurLive),
             w:s.x1-s.x0+1,h:rows,_tr:wtr,raw:null};
    walls.push(n); addObj(n); placeHistDone(made); selection=new Set([n]);
    stat(tf('msg.wallInfo','壁: 列{cols} 段{rows} / {dur}拍',{cols:`${s.x0}${s.x1>s.x0?`-${s.x1}`:''}`,rows:`${s.y0}${s.y1>s.y0?`-${s.y1}`:''}`,dur:n.dur}));
    wallDrag=null; updateWallGhost();
    return;
  }
  if(box&&box.ctrl&&!box.sticky&&Math.hypot(mainPos(e).x-box.x0,mainPos(e).y-box.y0)<=4){ box.sticky=true; return; }   // ChroMapper モード: Ctrl+クリック＝そのままマウスに付いてきて、次のクリックで決める
  if(box){ const p=mainPos(e);
    selWatch(box.light?'light':'note');   // 範囲選択の確定も1動作として履歴へ
    const x0=Math.min(box.x0,p.x), y0=Math.min(box.y0,p.y), x1=Math.max(box.x0,p.x), y1=Math.max(box.y0,p.y);
    if(x1-x0>4||y1-y0>4){
      if(box.light){                                     // ライトイベントの範囲選択（Shiftなし=置き換え/Shift=追加。NLEと同じ）
        if(!box.add) lightSelection.clear();
        let added=0; const r=cv.getBoundingClientRect(), v=new THREE.Vector3();
        const vb=viewBeat();   // チップの描画基準(drawの db=ev.beat-viewB)と必ず揃える。curで判定すると編集モード/ビュー固定中に
                               // vwB!=cur となり、枠を描いても当たり判定だけ (cur-viewBeat())*ZPB ぶんズレて何も選べなかった（ヘルバ様報告）
        for(const ev of lightEvents){ const li=laneIdxByType[ev.et]; if(li===undefined) continue;
          if(lightHiddenEv(ev)||!layerVisible('l',ev._tr||0)||objLockedL(ev)) continue;   // 見えていないライト(Chroma中のBOOST/ミュート/ソロ対象外)とロック中レーンは選ばない＝ノーツ側(m.group.visible/objLockedN)と同じ流儀
          const db=ev.beat-vb; if(db<-20||db>20) continue;
          v.set(LANE_X0+li*LANE_DX,0.03,db*ZPB); v.project(camera);
          const sx=(v.x+1)/2*r.width, sy=(-v.y+1)/2*r.height;
          if(v.z<1&&sx>=x0&&sx<=x1&&sy>=y0&&sy<=y1){ if(!lightSelection.has(ev)){ lightSelection.add(ev); added++; } } }
        stat(tf('msg.lightBoxSel','ライト範囲選択: +{added}（計{total}）',{added,total:lightSelection.size}));
      } else {
        if(!box.add) selection.clear();
        let added=0, other=0;
        for(const m of meshes){ if(!m.group.visible) continue; const off=objOffEditN(m.obj);
          if(!off&&objLockedN(m.obj)) continue; const s=screenPosOf(m.group);   // ロック中レーンは範囲選択からも除外
          if(s.in&&s.x>=x0&&s.x<=x1&&s.y>=y0&&s.y<=y1){ if(off){ other++; continue; }   // 単独編集: 他のレーンの物は帯を出さず黙って外す（数だけ隅に出す）
            if(!selection.has(m.obj)){selection.add(m.obj); added++;} } }
        stat(tf('msg.boxSel','範囲選択: +{added}（計{total}）',{added,total:selection.size}));
        if(other) noteEditOnly(tf('eo.boxSkip','他のレーンの {n} 個は対象外',{n:other})); } }
    else if(!box.add){ if(box.light) lightSelection.clear(); else selection.clear(); }
    if(box.light) gizmoMode=lightSelection.size?'move':null;   // 範囲選択の結果にもギズモを出す（ノーツのsyncGizmoForSelectionと同じ流儀）
    else syncGizmoForSelection();
    box=null; selrect.style.display='none'; }
});
cv.addEventListener('contextmenu',e=>e.preventDefault());
// ---- wheel ----
let lastRotTime=0, lastRotTarget=null;
function tlScrub(e,invert){ e.preventDefault();   // ホイール=再生ヘッドをスナップ幅でスクラブ（3D・2D共通）。
  // invert は3D/2Dそれぞれの環境設定「ホイール操作を反転」（別項目）。2Dの窓も追従させる＝3Dと2Dが連動して見える
  const up=invert?(e.deltaY>=0):(e.deltaY<0);
  cur=Math.max(0,snapV(cur+(up?snap:-snap))); offset=beatToTimeTM(cur); tlFollow(cur);
  if(playing) play();   // 再生中は止めず新位置から再スケジュール（A/Dと同じ流儀）
}
// ---- ズームの中心（環境設定のカメラ設定・bsnm_zoomAt・2026-12-17）: 'mouse'＝マウスの指す床（初めの値・原作者の指定）／'head'＝再生ヘッドの枠の真ん中 ----
// head: 枠が画面の同じ所に残ったまま寄る・引く＝今の拍を見失わない。枠が画面に無い時（カメラ固定モードで離れた所を見ている等）は、枠へ寄ると見ている所が
// 画面の外へ流れるので、画面の真ん中が指す床の点を中心にする。配置モードは注視点の z を定位置（camToHead の戻り先）に置き直す＝寄った後に先頭・曲末・マーカーへ
// 飛んでもカメラがずれない
let zoomAt=viewSetting('zoomAt',['mouse','head']);
const ZOOM_HEAD_MIN=1.2;   // 枠の真ん中へこれより近づかない（マス1つが画面いっぱいになる手前。0 まで寄ると枠を突き抜けて何も見えない）
{ const el=document.getElementById('zoomAtSel');
  if(el){ el.value=zoomAt; el.addEventListener('change',()=>{ if(el.value!=='mouse'&&el.value!=='head') return; zoomAt=el.value; setViewSetting('zoomAt',zoomAt); }); } }
/** 再生ヘッドの枠（NOTES・LIGHTING）の真ん中。画面に見えていなければ null */
function zoomHeadPoint(){
  const p=lightMode?new THREE.Vector3(_lRedFrame.position.x,_lRedFrame.position.y,playFrame.position.z):new THREE.Vector3(NOTE_DX,BASE_Y+LAYER,playFrame.position.z);
  camera.updateMatrixWorld(); const q=p.clone().project(camera);
  return Math.abs(q.x)<1&&Math.abs(q.y)<1&&q.z<1?p:null; }
cv.addEventListener('wheel', e=>{ e.preventDefault();
  if(opMode==='cm'&&cmWheel(e)) return;   // ChroMapper モードの割り振り（ズーム・分割・マウスの下の物）
  if(e.altKey&&lightMode){ // ライト: 強さ調整（Alt=±10 / Ctrl+Alt=±1）。ホバー中のイベント優先、なければブラシ
    const dir=(e.deltaY!==0?e.deltaY:e.deltaX)>0?-1:1;
    setPtr(e); refreshLightHover();
    const kind=lightHover?laneKind(LIGHT_LANES[lightHover.lane].t):'color';
    const now=performance.now();
    if(kind==='speed'){                                // 速度レーンは±1
      // 強さ(f)と同じく選択優先＝選択中のSPEEDライトを一括で増減（ヘルバ様指定 2026-07-18）
      let sp=[...lightSelection].filter(x=>laneKind(x.et)==='speed');
      if(!sp.length){ const hv=hoverLightEvent(); if(hv&&laneKind(hv.et)==='speed') sp=[hv]; }
      if(sp.length){ if(now-lastLightFTime>500) snapshot(); lastLightFTime=now;
        for(const ev of sp) ev.i=Math.max(0,Math.min(50,ev.i+dir));
        _flatDirty=true; metaDirty=true;
        stat(tf('msg.laserSpeed','レーザー速度: {v}',{v:sp[0].i})+(sp.length>1?` ×${sp.length}`:'')); }
      else { lightBrush.speed=Math.max(0,Math.min(50,lightBrush.speed+dir));
        updateLightUI(); stat(tf('msg.brushSpeed','ブラシ速度: {v}',{v:lightBrush.speed})); }
    } else {
      const step=dir*(e.ctrlKey?1:10);
      // 適用先＝選択中のライト全部（色と同じ流儀）→ 選択が無ければマウス下の1つ（ヘルバ様指定 2026-07-18）
      let targets=[...lightSelection].filter(x=>x.i>0&&laneKind(x.et)==='color');
      if(!targets.length){ const hv=hoverLightEvent(); if(hv&&hv.i>0&&laneKind(hv.et)==='color') targets=[hv]; }
      if(targets.length){
        if(now-lastLightFTime>500) snapshot(); lastLightFTime=now;
        for(const ev of targets) ev.f=Math.max(0,Math.min(2.0,(ev.f??1)+step/100));
        _flatDirty=true; metaDirty=true;
        stat(tf('msg.lightIntensity','ライト強さ: {v}',{v:Math.round(targets[0].f*100)})+(targets.length>1?` ×${targets.length}`:''));
      } else {
        lightBrush.f=Math.max(0,Math.min(2.0,lightBrush.f+step/100));
        const rg=document.getElementById('lfRange'); if(rg) rg.value=Math.round(lightBrush.f*100);
        const lv=document.getElementById('lfVal'); if(lv) lv.textContent=lightBrush.f.toFixed(2);
        stat(tf('msg.brushIntensity','ブラシ強さ: {v}',{v:Math.round(lightBrush.f*100)}));
      }
    }
    refreshLightHover();
    return; }
  if(e.altKey&&!lightMode){ // アーク: 端点上Alt+ホイール=向き(d/tc) / それ以外Alt+ホイール=mu / Ctrl+Alt=tmu / Shift+Alt=巻き方向m（チェーンのAlt+ホイール流儀に合わせた・ヘルバ様指定）
    const as=selArcs();
    if(as.length){
      const delta=(e.deltaY!==0?e.deltaY:e.deltaX); const dir=delta>0?-1:1;
      const part=(!e.ctrlKey&&!e.shiftKey)?pickArcPart(e):null;   // 端点の向き変更はCtrl/Shift無しの素のAlt+ホイールのみ（mu/tmu/mと衝突しないように）
      const a=(part&&part.obj&&as.includes(part.obj))?part.obj:null;
      if(a&&part.role==='head'){
        const now=performance.now(); if(now-lastRotTime>500||lastRotTarget!==a) snapshot();
        lastRotTime=now; lastRotTarget=a;
        a.d=rotStep(a.d,dir);   // アークの端点はドットも許容（実データにdot終端あり・チェーンの頭とは違う制約）
        _flatDirty=true; refreshMesh(a); updateChainOverlay();
        stat(tf('msg.arcHeadDir','頭の向き: {dir}',{dir:DIRICON[a.d]}));
      } else if(a&&part.role==='tail'){
        const now=performance.now(); if(now-lastRotTime>500||lastRotTarget!==a) snapshot();
        lastRotTime=now; lastRotTarget=a;
        a.tc=rotStep(a.tc??a.d,dir);
        _flatDirty=true; refreshMesh(a); updateChainOverlay();
        stat(tf('msg.arcTailDir','尾の向き: {dir}',{dir:DIRICON[a.tc]}));
      } else if(e.ctrlKey){
        tweakSelArcs(a2=>{ a2.tmu=Math.max(0.1,Math.min(10,Math.round((a2.tmu+(dir*0.1))*100)/100)); },
          tf('msg.arcTmu','アーク尾曲率={v}',{v:as[0].tmu}));
      } else if(e.shiftKey){
        tweakSelArcs(a2=>{ a2.m=((a2.m??0)+dir+3)%3; },
          tf('msg.arcWrap','巻き方向: {m}',{m:[t('ui.wrapAuto','自動'),t('ui.wrapCW','時計回り'),t('ui.wrapCCW','反時計回り')][as[0].m??0]}));
      } else {
        tweakSelArcs(a2=>{ a2.mu=Math.max(0.1,Math.min(10,Math.round((a2.mu+(dir*0.1))*100)/100)); },
          tf('msg.arcMu','アーク頭曲率={v}',{v:as[0].mu}));
      }
      return; }
    // チェーン選択時のホイールは3つだけ（ヘルバ様指定 2026-07-12）:
    //   Shift+ホイール=分割数sc（別ハンドラ） / Ctrl+Alt+ホイール=squish / 頭・尾ノーツ上 Alt+ホイール=向き
    //   Shift系の組み合わせ（旧: Shift+Alt=曲率・Ctrl+Shift+Alt=縮小率）は廃止
    const cs=selChains();
    if(cs.length){
      const delta=(e.deltaY!==0?e.deltaY:e.deltaX); const dir=delta>0?-1:1;
      if(e.shiftKey){ /* Shift系は未割り当て */ }
      else if(e.ctrlKey){
        tweakSelChains(c=>{ c.s=Math.max(0.1,Math.min(2,Math.round((c.s+(dir*0.1))*100)/100)); },   // 範囲はスライダーと統一(0.1〜2)
          tf('msg.chainSquish','チェーン詰め={v}',{v:cs[0].s}));
      } else {
        const part=pickChainPart(e);
        const ch=part?.obj?.kind==='chain'&&selection.has(part.obj)?part.obj:null;
        if(ch&&part.role==='head'){
          const now=performance.now();
          if(now-lastRotTime>500||lastRotTarget!==ch) snapshot();
          lastRotTime=now; lastRotTarget=ch;
          const step=delta>0?1:-1;   // 通常ノーツの Alt+ホイール回転と同じ向き
          ch.d=rotStepNoDot(ch.d,step);   // チェーン頭もドット(8)を除く8方向のみ（ヘルバ様指摘）
          _flatDirty=true;
          refreshMesh(ch);
          updateChainOverlay();
          stat(tf('msg.rotate','回転: {dir}{mult}',{dir:DIRICON[ch.d],mult:''}));
        }
      }
      return; }
  }
  if(e.shiftKey&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&!lightMode){   // チェーン選択中: Shift+ホイール=分割数 sc（2026-09-28にCtrlから移動＝Ctrl+ホイールはズームへ）
    const cs=selChains();
    if(cs.length){
      const delta=(e.deltaY!==0?e.deltaY:e.deltaX); const dir=delta>0?-1:1;
      tweakSelChains(c=>{ c.sc=Math.max(2,Math.min(50,(c.sc??5)+dir)); },
        tf('msg.chainSc','チェーン 分割数 sc={v}',{v:cs[0].sc??5}));
      return; }
  }
  if(e.altKey&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey){ // 向き回転（Alt+ホイール・カーソル直下が選択中ノーツなら選択全体を回転 / それ以外は配置済み・選択の有無に関わらずブラシ向きのみ）
    const delta=(e.deltaY!==0?e.deltaY:e.deltaX); const step=delta>0?1:-1;   // スクロール下=ROT順（下→左下→…→ドット＝プルダウンと同順・ドットは最後。ヘルバ様指定）
    const hov=objUnder(e);
    // カーソル直下が選択中ノーツの時だけ選択全体を回す＝「1個だけ回したいなら1個だけ選択してその上で」「複数なら複数選択してその上で」に統一（ヘルバ様指定 2026-09-22）。
    // 配置モード中でも既存ノーツをクリック選択できる（7058行目）が、そこで武装解除はされない＝選択に入っていないノーツの上や空き地では従来通りブラシ側だけが動く（配置中の巻き込み事故を防ぐ安全策はそのまま維持）
    const targets = (hov&&hov.kind==='note'&&selection.has(hov)) ? [...selection].filter(o=>o.kind==='note') : [];
    if(targets.length){ const now=performance.now();
      if(now-lastRotTime>500||lastRotTarget!==hov) snapshot();
      lastRotTime=now; lastRotTarget=hov;
      // 回転はドットを除く8方向＝全ノーツが同じ角度だけ回り、向きの関係が崩れない（ドットはDキーで変換・2026-10-01）。
      // 矢印と混ざったドットはドットのまま。ドットだけを回した時は矢印へ戻す
      const arrows=targets.filter(n=>n.d!==8), rot=arrows.length?arrows:targets;
      rot.forEach(n=>{ n.d=rotStepNoDot(n.d,step); refreshMesh(n); redirLinkedSliders(n); swingPending.add(n); });
      _flatDirty=true;   // 続けて回した分（snapshot を積まない刻み）もクリップの中身へ＝NLE の表示・リンクの子が最後の向きになる（以前は最初の1刻みだけ・2026-12-17）
      brush.d=rot[rot.length-1].d; refreshPal(); brushMark('d');   // 選んだノーツについていった向き＝手で変えたブラシではない
      if(placeMode) refreshGhost();
      stat(tf('msg.rotate','回転: {dir}{mult}',{dir:DIRICON[rot[0].d],mult:targets.length>1?` ×${targets.length}`:''})); }
    else { brush.d=rotStepNoDot(brush.d,step); refreshPal();
      if(placeMode) refreshGhost();
      stat(tf('msg.brushDir','ブラシ向き: {dir}',{dir:DIRICON[brush.d]})); }
    return; }
  if(e.ctrlKey&&!e.shiftKey&&!e.altKey&&!e.metaKey){ wheelZoom(e); return; }   // Ctrl+ホイール=ズーム（マウス位置に向かって寄る・ヘルバ様指定 2026-07-13。2026-09-28にShiftから移動＝2Dのズームと統一）
  if(e.ctrlKey||e.altKey||e.metaKey||e.shiftKey) return;   // 他の修飾+ホイールは無効（Shiftはチェーン未選択なら何もしない）
  tlScrub(e,invert3DScroll);   // 素のホイール=タイムライン操作（スクラブ）（ヘルバ様指定 2026-07-13）。3Dビューのみ環境設定で向きを反転できる
}, {passive:false});
/** 3D のホイールのズーム（NLM＝Ctrl+ホイール・ChroMapper モード＝右ボタンを押しながらホイール） */
function wheelZoom(e){
    setPtr(e);
    const zk=Math.pow(e.deltaY>0?1.12:0.89,camZoomSpeed), hd=zoomAt==='head'?zoomHeadPoint():null;   // 中心は環境設定の「ズームの中心」
    if(hd) zoomCamera(hd,zk,{minDist:ZOOM_HEAD_MIN,tz:camMode==='place'?placeCamPreset().tgt[2]:null});
    else if(zoomAt==='head'){ raycaster.setFromCamera(new THREE.Vector2(0,0),camera);   // 再生ヘッドが画面に無い時は、画面の真ん中が指す床の点（遠すぎる・空を見ている時は注視点）
      zoomCamera(raycaster.ray.intersectPlane(floorPlane,_fv)&&_fv.distanceTo(camera.position)<=40?_fv.clone():controls.target.clone(),zk,{minDist:ZOOM_HEAD_MIN}); }
    else { zoomCamera(raycaster.ray.intersectPlane(floorPlane,_fv)?new THREE.Vector3(Math.max(-12,Math.min(12,_fv.x)),0.4,Math.max(-36,Math.min(36,_fv.z))):controls.target.clone(),zk); }
}

// ---- ギズモ（シャフト付きハンドル。ドラッグで連続移動/サイズ変更） ----
// 移動=円錐ハンドル / サイズ(S・壁)=立方体ハンドル
const gizmo=new THREE.Group(); gizmo.visible=false; scene.add(gizmo); tagHelper(gizmo);
const gizmoHandles=[];
const GIZMO_SCALE=0.58, GIZMO_SCALE_BIG=0.9;   // BIG=アークの頭/尾のミニギズモ(0.6)と並ぶ時の全体移動の矢印（updateGizmo）
{
  const defs=[
    {dir:[-1,0,0], axis:'x', sign:1,  color:0xff5566},   // レーン軸はcellPosで反転(x増=画面左)。矢印の向きと移動方向を一致させるため符号を反転
    {dir:[1,0,0],  axis:'x', sign:-1, color:0xff5566},
    {dir:[0,1,0],  axis:'y', sign:1,  color:0x55dd66},
    {dir:[0,-1,0], axis:'y', sign:-1, color:0x55dd66},
    {dir:[0,0,1],  axis:'z', sign:1,  color:0x4499ff},
    {dir:[0,0,-1], axis:'z', sign:-1, color:0x4499ff},
  ];
  for(const d of defs){
    const grp=new THREE.Group();
    // いつも手前に描く（2026-12-17）＝隣のノーツに埋もれて見えない・つかめない、を無くす。不透明の物の後に描くため transparent（opacity は 1）・点の輪（8）より後
    const m=new THREE.MeshBasicMaterial({color:d.color,depthTest:false,depthWrite:false,transparent:true});
    const shaft=new THREE.Mesh(new THREE.CylinderGeometry(0.018,0.018,0.24,8),m);
    shaft.position.y=0.12; grp.add(shaft);
    const cone=new THREE.Mesh(new THREE.ConeGeometry(0.075,0.2,10),m);
    cone.position.y=0.32; grp.add(cone);
    const cube=new THREE.Mesh(new THREE.BoxGeometry(0.13,0.13,0.13),m);
    cube.position.y=0.30; cube.visible=false; grp.add(cube);
    grp.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),new THREE.Vector3(...d.dir));
    grp.scale.setScalar(GIZMO_SCALE);   // 矢印を小さく（隣接ノーツへ埋まりにくく＝隣を選択しやすい・ヘルバ様指定）
    grp.userData.arrow=d; grp.children.forEach(c=>c.userData.arrow=d);
    grp.userData.cone=cone; grp.userData.cube=cube;
    grp.userData.mat=m; grp.userData.hot=new THREE.Color(d.color).lerp(new THREE.Color(0xffffff),0.6); grp.children.forEach(c=>{ c.renderOrder=20; });
    gizmo.add(grp); gizmoHandles.push(grp);
  }
}
gizmoHandles.forEach(tagHelper);
// ---- つかむ矢印（2026-12-17） ----
// NOTES は画面の距離で決める: 見えている矢印（根元〜円錐の真ん中）から GIZ_PICK_PX 以内で一番近い物。以前はレイが矢印に当たった時だけ（約 16×12px）で、外すと隣のマスに
// 新しいノーツが置かれ、隣にノーツがある向きはそのノーツが優先されて一度もつかめなかった。押すだけ（動かさない）なら矢印の下の物のクリックになる（pointerup の gizmoClick）。
// 矢印が画面で短い時（引いた視点・奥を向いた矢印）は、隣のマスの真ん中まで塞がないように狭める（矢印の長さの 0.75 倍・最低 GIZ_PICK_MIN）。
// LIGHTING と貼り付けの追従中は今までどおりレイ（隣のチップのクリック・貼る位置の確定を奪わない）
const GIZ_PICK_PX=10, GIZ_PICK_MIN=5;
const _gzA=new THREE.Vector3(), _gzB=new THREE.Vector3();
function gizmoPick(){
  if(!gizmo.visible||wallStage) return null;
  const hs=gizmoHandles.filter(g=>g.visible);
  if(lightMode||pasteFollow){ raycaster.setFromCamera(pointer,camera);
    const gh=raycaster.intersectObjects(hs,true)[0]; if(!gh) return null;
    if(!lightMode) for(const h of raycaster.intersectObjects(meshes.filter(m=>m.group.visible&&!objLockedN(m.obj)).map(m=>m.group),true)){   // 手前に未選択の物が見えていれば、そちらを優先（ライト編集中はノーツを盾にしない＝重なっているため）
      let ob=h.object; while(ob&&!ob.userData.obj)ob=ob.parent; const oo=ob&&ob.userData.obj; if(!oo) continue;
      if(!selection.has(oo)&&h.distance<gh.distance) return null; break; }
    let o=gh.object; while(o&&!o.userData.arrow)o=o.parent; return hs.find(g=>g.userData.arrow===o.userData.arrow)||null; }
  if(_shiftHeld) return null;   // Shift は選択に足す・範囲選択
  const r=cv.getBoundingClientRect(), sx=(pointer.x+1)/2*r.width, sy=(1-pointer.y)/2*r.height;
  const px=v=>{ v.project(camera); v.x=(v.x+1)/2*r.width; v.y=(1-v.y)/2*r.height; return v; };
  let best=null, bd=1e9;
  for(const g of hs){ g.updateWorldMatrix(true,false);
    px(_gzA.set(0,0,0).applyMatrix4(g.matrixWorld)); px(_gzB.set(0,0.32,0).applyMatrix4(g.matrixWorld)); if(_gzA.z>=1||_gzB.z>=1) continue;
    const dx=_gzB.x-_gzA.x, dy=_gzB.y-_gzA.y, tol=Math.max(GIZ_PICK_MIN,Math.min(GIZ_PICK_PX,Math.hypot(dx,dy)*0.75)), k=Math.max(0,Math.min(1,((sx-_gzA.x)*dx+(sy-_gzA.y)*dy)/(dx*dx+dy*dy||1)));
    const d=Math.hypot(sx-_gzA.x-k*dx,sy-_gzA.y-k*dy); if(d<=tol&&d<bd){ bd=d; best=g; } }
  return best; }
/** 毎フレーム: 今押すとつかむ矢印・引いている矢印を明るくする（大きさは変えない） */
let _gizHot=null;
function syncGizmoHot(){
  _gizHot=handleDrag?gizmoHandles.find(g=>g.userData.arrow===handleDrag.d)||null:(hoverPane==='main'&&!box&&!orbitDrag?gizmoPick():null);
  for(const g of gizmoHandles){ const m=g.userData.mat; if(g===_gizHot) m.color.copy(g.userData.hot); else m.color.setHex(g.userData.arrow.color); } }
let gizmoCenter=new THREE.Vector3(), gizmoHalf=new THREE.Vector3(), gizmoValid=false;   // 選択のAABB（矢印と全体枠が共有＝ズレない）
// ライトの選択チップを囲うギズモ。動かせるのはレーン(x)と拍(z)だけ＝段(y)は存在しないのでハンドルも出ない
const _LCHIP_H={x:LLANE*0.42, y:0.13, z:0.17};   // チップ1個ぶんの半径（矢印を箱に密着させる）。幅はレーンに追従＝隣へはみ出さない
function updateGizmoLight(){
  if(!lightSelection.size||box){ gizmo.visible=false; gizmoValid=false; return; }
  const vb=viewBeat();
  let mn=new THREE.Vector3(1e9,1e9,1e9), mx=new THREE.Vector3(-1e9,-1e9,-1e9), any=false;
  for(const ev of lightSelection){
    const li=laneIdxByType[ev.et]; if(li===undefined) continue;
    if(lightHiddenEv(ev)||!layerVisible('l',ev._tr||0)||objLockedL(ev)) continue;   // 見えない/ロック中は対象外（範囲選択と同じ流儀）
    any=true;
    const p=new THREE.Vector3(LANE_X0+li*LANE_DX, 0.02, (ev.beat-vb)*ZPB);
    mn.min(new THREE.Vector3(p.x-_LCHIP_H.x,p.y-_LCHIP_H.y,p.z-_LCHIP_H.z));
    mx.max(new THREE.Vector3(p.x+_LCHIP_H.x,p.y+_LCHIP_H.y,p.z+_LCHIP_H.z)); }
  if(!any){ gizmo.visible=false; gizmoValid=false; return; }
  const c=mn.clone().add(mx).multiplyScalar(0.5), half=mx.clone().sub(mn).multiplyScalar(0.5);
  gizmoCenter.copy(c); gizmoHalf.copy(half); gizmoValid=true;
  if(!gizmoMode){ gizmo.visible=false; return; }
  gizmo.visible=true;
  const off=0.05;
  gizmoHandles.forEach(g=>{ const d=g.userData.arrow;
    g.visible=handleUsable(d,false);
    g.userData.cone.visible=true; g.userData.cube.visible=false;   // ライトはサイズ変更が無い＝常に移動用の円錐
    g.position.set(c.x+d.dir[0]*(half.x+off), c.y+d.dir[1]*(half.y+off), c.z+d.dir[2]*(half.z+off)); });
}
// チップ種別ごとの実寸（中心と各辺）。ホバー枠をぴったり合わせる用＝毎フレームの再計算を避けてキャッシュ
const _CHIP_BB={};
function chipBB(kind){
  if(_CHIP_BB[kind]) return _CHIP_BB[kind];
  const g=CHIP_GEOS[kind]||CHIP_GEOS.on;
  if(!g.boundingBox) g.computeBoundingBox();
  const b=g.boundingBox;
  return _CHIP_BB[kind]={cx:(b.min.x+b.max.x)/2, cy:(b.min.y+b.max.y)/2, cz:(b.min.z+b.max.z)/2,
                         sx:b.max.x-b.min.x, sy:b.max.y-b.min.y, sz:b.max.z-b.min.z};
}
// マウス直下のノーツ/ライトを黄色枠で囲う。ドラッグ中や3D外は出さない（枠がチラついて邪魔になるため）
function updateHoverBox(){
  hoverBox.visible=false;
  if(hoverPane!=='main'||box||orbitDrag||panDrag||handleDrag||wallDrag||lightMove||pasteFollow){ if(_rpTip3) rpTip3D(null); return; }
  if(lightMode){ if(_rpTip3) rpTip3D(null);
    const ev=lightUnder(null);   // 直近のマウス位置(pointer)でチップを拾う
    if(!ev) return;
    const li=laneIdxByType[ev.et]; if(li===undefined) return;
    // チップの実ジオメトリにぴったり＋わずかな余白。_LCHIP_H(ギズモ用の余裕込み)を使うと高さ/奥行きが3.8倍になり
    // 数字まで飲み込んで「一回り大きい枠」に見えなかった（ヘルバ様報告 2026-07-17）
    const b=chipBB(chipKindOf(ev.et,ev.i)), pad=0.03;
    hoverBox.rotation.z=0;
    hoverBox.position.set(LANE_X0+li*LANE_DX+b.cx, 0.02+b.cy, (ev.beat-viewBeat())*ZPB+b.cz);   // 0.02=チップ本体の設置Y
    hoverBox.scale.set((b.sx+pad)/0.465,(b.sy+pad)/0.465,(b.sz+pad)/0.465);
    hoverBox.visible=true; return;
  }
  const hit=objUnder(null);
  if(rpMk||_rpTip3) rpTip3D(hit);   // REPLAY の点を重ねている間: マウスの下のノーツの点（時刻・点・ミス等）をツールチップに
  if(placeMode&&camMode!=='place'&&brush.type!=='wall') syncPlaceGhost(hit);   // カメラ固定モードも毎フレーム予告を合わせる（マウスを止めたままブラシを変えた・置いた・Undo の時も。配置モードは _tick の refreshHoverVisuals）
  const o=opMode==='cm'?(_shiftHeld||_acHeld||delTool||!placeMode?hit:null)   // ChroMapper モード: 修飾キー・消す道具＝その物に効く操作なので枠で囲う。素の時は置く予告だけ
    :!placeMode?hit:brush.type==='wall'?placeHit():_plan.act==='select'?_plan.obj:null;   // 黄色の枠＝クリックで選ばれる物。上書き・置く所では出さない（ゴーストが見せる）
  if(!o) return;
  const m=meshes.find(x=>x.obj===o); if(!m||!m.group.visible) return;
  fitBoxTo(hoverBox,o,m);   // 選択枠と同じ密着計算
  hoverBox.visible=true;
}
function updateGizmo(){
  // 表示は常に選択物へ追従（ドラッグ計算は handleDrag.center 固定なので安全）
  // placeMode(ブラシ武装)は条件から外す＝セレクトツール廃止で常時武装のため、これを見ると選択してもギズモが一切出ない。
  // 出る/出ないは gizmoMode（下）が決める＝配置直後は出ず、既存をクリックで選択した時だけ出る（ヘルバ様指定）
  if(lightMode){ return updateGizmoLight(); }   // ライトはレーン(x)/拍(z)の2軸だけ動く＝専用の箱寄せ
  if(!selection.size||box){ gizmo.visible=false; gizmoValid=false; return; }
  const sizeShape=gizmoMode==='size'&&selWalls().length>0;
  let mn=new THREE.Vector3(1e9,1e9,1e9), mx=new THREE.Vector3(-1e9,-1e9,-1e9), any=false;
  for(const m of meshes){ const o=m.obj; if(!selection.has(o)||!m.group.visible) continue; any=true;
    if(o.kind==='wall'){ const {hh,cx,cy,len}=wallDims(o); const z=m.group.position.z;
      mn.min(new THREE.Vector3(cx-o.w*LANE/2, cy-hh*LAYER/2, z));
      mx.max(new THREE.Vector3(cx+o.w*LANE/2, cy+hh*LAYER/2, z+len)); }
    else if(o.kind==='note'||o.kind==='bomb'){ const p=m.group.position;
      const diag=o.kind==='note'&&o.d>=4&&o.d<=7;   // 斜めノーツは枠が45°回転→外接がsqrt2倍
      const hxy=0.2325*(diag?1.42:1), hz=0.2325*(o.kind==='note'?NOTE_THIN:1);   // 選択枠(selGeom 0.465)の実寸に一致＝矢印が箱に密着
      mn.min(new THREE.Vector3(p.x-hxy,p.y-hxy,p.z-hz)); mx.max(new THREE.Vector3(p.x+hxy,p.y+hxy,p.z+hz)); }
    else if(o.kind==='chain'){ const b=chainBounds(o), gz=m.group.position.z;
      mn.min(new THREE.Vector3(b.mn.x,b.mn.y,gz+b.mn.z)); mx.max(new THREE.Vector3(b.mx.x,b.mx.y,gz+b.mx.z)); }
    else { const b=arcBounds(o), gz=m.group.position.z;   // アーク=曲線全体のAABB
      mn.min(new THREE.Vector3(b.mn.x,b.mn.y,gz+b.mn.z)); mx.max(new THREE.Vector3(b.mx.x,b.mx.y,gz+b.mx.z)); } }
  if(!any){ gizmo.visible=false; gizmoValid=false; return; }
  const c=mn.clone().add(mx).multiplyScalar(0.5);
  const half=mx.clone().sub(mn).multiplyScalar(0.5);
  gizmoCenter.copy(c); gizmoHalf.copy(half); gizmoValid=true;   // 全体枠(groupSelBox)もこのAABBを使う＝矢印と一致
  if(!gizmoMode&&!pasteFollow){ gizmo.visible=false; return; }
  gizmo.visible=true;
  const off=0.05;   // 箱の面にほぼ密着（矢印を箱にくっつける・ヘルバ様指定）
  const plan=sizeShape?null:arcLinkPlan(movables());
  // アークの頭/尾のミニギズモ（端だけを動かす）が出ている時は、全体移動の矢印を大きくして見分けやすくする（2026-10-06）。
  // それ以外は小さいまま（隣のノーツに埋まりにくく＝隣を選択しやすい・ヘルバ様指定）
  const sc=chainGizmoHandles.length?GIZMO_SCALE_BIG:GIZMO_SCALE;
  gizmoHandles.forEach(g=>{ const d=g.userData.arrow;
    g.scale.setScalar(sc);
    g.visible=handleUsable(d,sizeShape,plan);       // 操作できない方向は隠す
    g.userData.cone.visible=!sizeShape;
    g.userData.cube.visible=sizeShape;
    g.position.set(
      c.x+d.dir[0]*(half.x+off),
      c.y+d.dir[1]*(half.y+off),
      c.z+d.dir[2]*(half.z+off)); });
}
// チェーン選択中: 選択箱の上に曲率スライダーを浮かせる（Shift+Alt+ホイールのGUI版＝ヘルバ様指定）
const _ccpEl=document.getElementById('chainCpSlide');
const _ccpSc=_ccpEl&&_ccpEl.querySelector('.scR'), _ccpScV=_ccpEl&&_ccpEl.querySelector('.scV');
const _ccpSq=_ccpEl&&_ccpEl.querySelector('.sqR'), _ccpSqV=_ccpEl&&_ccpEl.querySelector('.sqV');
function updateChainCpSlide(){
  if(!_ccpEl) return;
  const cs=selChains();
  const show=cs.length&&chainSelPart==='child'&&!lightMode&&!box&&!pasteFollow&&gizmoValid;   // 子ノーツで選択した時だけ表示（ヘルバ様指定）。placeMode条件は撤去（常時武装のため）
  if(!show){ if(_ccpEl.style.display!=='none') _ccpEl.style.display='none'; return; }
  const sc=cs[0].sc??5;
  if(document.activeElement!==_ccpSc) _ccpSc.value=Math.max(3,Math.min(12,sc));
  _ccpScV.textContent=String(sc);
  const sq=cs[0].s??1;
  if(document.activeElement!==_ccpSq) _ccpSq.value=Math.max(0.1,Math.min(2,sq));
  _ccpSqV.textContent=(+sq).toFixed(2);
  const p=new THREE.Vector3(gizmoCenter.x, gizmoCenter.y+gizmoHalf.y+0.55, gizmoCenter.z);   // 選択AABB上辺の少し上（0.12は近すぎ=回転でガクつく→0.55へ戻し）
  p.project(camera);
  if(p.z>=1){ _ccpEl.style.display='none'; return; }
  const r=cv.getBoundingClientRect(), mr=mainEl.getBoundingClientRect();
  const sx=(p.x+1)/2*r.width+(r.left-mr.left), sy=(-p.y+1)/2*r.height+(r.top-mr.top);
  _ccpEl.style.display='flex';
  _ccpEl.style.left=Math.round(sx-_ccpEl.offsetWidth/2)+'px';
  _ccpEl.style.top=Math.round(sy-_ccpEl.offsetHeight)+'px';
}
{ // スライダー配線（snapshot=掴んだ時1回・input=即時反映・change=クリップ確定）
  const wire=(rng,apply)=>{ if(!rng) return;
    rng.addEventListener('pointerdown',()=>{ if(selChains().length) snapshot(); });
    rng.addEventListener('input',()=>{ const cs=selChains(); if(!cs.length) return;
      apply(cs,+rng.value);
      _flatDirty=true;
      cs.forEach(c=>refreshMesh(c));
      updateChainOverlay();
      if(typeof refreshChainPanel==='function') refreshChainPanel(); });
    rng.addEventListener('change',()=>{ flushFlatEdits(); metaDirty=true; }); };
  wire(_ccpSc,(cs,val)=>{ const v=Math.max(3,Math.min(12,Math.round(val)));   // スライダー範囲=3〜12（ヘルバ様指定）
    cs.forEach(c=>{ c.sc=v; }); _ccpScV.textContent=String(v); });
  wire(_ccpSq,(cs,val)=>{ const v=Math.max(0.1,Math.min(2,Math.round(val*100)/100));   // squish（実機フィールド）
    cs.forEach(c=>{ c.s=v; }); _ccpSqV.textContent=v.toFixed(2); });
}
// ---- アーク選択中: 選択箱の上に mu/tmu/巻き方向 パネルを浮かせる（チェーンのchainCpSlideと同じ流儀＝ヘルバ様指定） ----
const _aesEl=document.getElementById('arcEditSlide');
const _aesMu=_aesEl&&_aesEl.querySelector('.muR'), _aesMuV=_aesEl&&_aesEl.querySelector('.muV');
const _aesTmu=_aesEl&&_aesEl.querySelector('.tmuR'), _aesTmuV=_aesEl&&_aesEl.querySelector('.tmuV');
const _aesWrapBtn=_aesEl&&_aesEl.querySelector('.mBtn');
const WRAP_LABELS=()=>[t('ui.wrapAuto','自動'),t('ui.wrapCW','時計回り'),t('ui.wrapCCW','反時計回り')];
function updateArcEditSlide(){
  if(!_aesEl) return;
  const as=selArcs();
  const show=as.length&&!lightMode&&!box&&!pasteFollow&&gizmoValid;   // placeMode条件は撤去（常時武装のため）
  if(!show){ if(_aesEl.style.display!=='none') _aesEl.style.display='none'; return; }
  const mu=as[0].mu??1;
  if(document.activeElement!==_aesMu) _aesMu.value=Math.max(0.1,Math.min(3,mu));
  _aesMuV.textContent=(+mu).toFixed(2);
  const tmu=as[0].tmu??1;
  if(document.activeElement!==_aesTmu) _aesTmu.value=Math.max(0.1,Math.min(3,tmu));
  _aesTmuV.textContent=(+tmu).toFixed(2);
  if(_aesWrapBtn) _aesWrapBtn.textContent=WRAP_LABELS()[as[0].m??0];
  const p=new THREE.Vector3(gizmoCenter.x, gizmoCenter.y+gizmoHalf.y+0.55, gizmoCenter.z);
  p.project(camera);
  if(p.z>=1){ _aesEl.style.display='none'; return; }
  const r=cv.getBoundingClientRect(), mr=mainEl.getBoundingClientRect();
  const sx=(p.x+1)/2*r.width+(r.left-mr.left), sy=(-p.y+1)/2*r.height+(r.top-mr.top);
  _aesEl.style.display='flex';
  _aesEl.style.left=Math.round(sx-_aesEl.offsetWidth/2)+'px';
  _aesEl.style.top=Math.round(sy-_aesEl.offsetHeight)+'px';
}
{ const wire=(rng,apply)=>{ if(!rng) return;
    rng.addEventListener('pointerdown',()=>{ if(selArcs().length) snapshot(); });
    rng.addEventListener('input',()=>{ const as=selArcs(); if(!as.length) return;
      apply(as,+rng.value);
      _flatDirty=true;
      as.forEach(a=>{ extendClipForArc(a); refreshMesh(a); });
      updateChainOverlay(); });
    rng.addEventListener('change',()=>{ flushFlatEdits(); metaDirty=true; }); };
  wire(_aesMu,(as,val)=>{ const v=Math.max(0.1,Math.min(10,Math.round(val*100)/100));
    as.forEach(a=>{ a.mu=v; }); _aesMuV.textContent=v.toFixed(2); });
  wire(_aesTmu,(as,val)=>{ const v=Math.max(0.1,Math.min(10,Math.round(val*100)/100));
    as.forEach(a=>{ a.tmu=v; }); _aesTmuV.textContent=v.toFixed(2); });
  if(_aesWrapBtn) _aesWrapBtn.addEventListener('click',()=>{
    const as=selArcs(); if(!as.length) return;
    snapshot();
    as.forEach(a=>{ a.m=((a.m??0)+1)%3; });
    _flatDirty=true; as.forEach(a=>refreshMesh(a));
    _aesWrapBtn.textContent=WRAP_LABELS()[as[0].m??0];
    flushFlatEdits(); metaDirty=true;
    stat(tf('msg.arcWrap','巻き方向: {m}',{m:WRAP_LABELS()[as[0].m??0]}));
  });
}
// そのハンドルで1ステップでも操作できるか
function handleUsable(d,size,plan){   // plan=arcLinkPlan(movables())（描画ごとに1回だけ作って渡す。無ければここで作る）
  if(lightMode){   // ライトが動けるのは拍(z)＝画面の縦方向だけ。
    // レーン(x)は出さない＝レーンを跨ぐとet(ライト種別)が変わり L LASER が BACK に化けるため、ドラッグで起こさせない（ヘルバ様指定）。
    // 段(y)はライトに概念が無い。
    if(d.axis!=='z') return false;
    const sel=[...lightSelection].filter(ev=>!lightHiddenEv(ev)&&layerVisible('l',ev._tr||0)&&!objLockedL(ev));
    if(!sel.length) return false;
    for(const ev of sel){ if(d.sign<0&&ev.beat-snap<0) return false; }
    return true;
  }
  if(size){
    const ws=selWalls(); if(!ws.length) return false;
    // 伸ばす or 縮める、どちらかできれば表示
    return ws.some(o=>{
      if(d.axis==='x'){ const grow=d.sign>0? o.x+o.w-1<3 : o.x>0; return grow||o.w>1; }
      if(d.axis==='y'){ if(o.h>3) return false;
        const grow=d.sign>0? o.y+o.h-1<2 : o.y>0; return grow||o.h>1; }
      const grow=d.sign>0? true : o.beat>=snap; return grow||o.dur>snap;
    });
  }
  const sel=movables(); if(!sel.length) return false;
  for(const o of sel){
    if(o.kind==='chain'||o.kind==='arc'){   // チェーン/アーク=頭と尾の両方で判定
      if(d.axis==='x'){ if(o.x+d.sign<0||o.x+d.sign>3||o.tx+d.sign<0||o.tx+d.sign>3) return false; }
      else if(d.axis==='y'){ if(o.y+d.sign<0||o.y+d.sign>2||o.ty+d.sign<0||o.ty+d.sign>2) return false; }
      else { if(d.sign<0&&o.b-snap<0) return false; }
      continue; }
    if(d.axis==='x'){ const nx=o.x+d.sign, wEnd=o.kind==='wall'?o.w-1:0;
      if(nx<0||nx+wEnd>3) return false; }
    else if(d.axis==='y'){
      if(o.kind==='wall'){ if(o.h>3) return false;
        const ny=o.y+d.sign; if(ny<0||ny+o.h-1>2) return false; }
      else { const ny=o.y+d.sign; if(ny<0||ny>2) return false; } }
    else { if(d.sign<0&&o.beat-snap<0) return false; } }
  if(d.axis==='z'&&!arcLinksAllowBeat((plan||arcLinkPlan(sel)).links,d.sign*snap)) return false;   // ついていくアークの頭が尾を追い越す向き
  return true;
}

// レイと軸直線の最近接パラメータ（軸上の距離）
function axisParam(p,ld){
  const rO=raycaster.ray.origin, rD=raycaster.ray.direction;
  const w0=rO.clone().sub(p);
  const a=rD.dot(rD), b=rD.dot(ld), c=ld.dot(ld);
  const d=rD.dot(w0), e=ld.dot(w0);
  const den=a*c-b*b; if(Math.abs(den)<1e-8) return 0;
  return (a*e-b*d)/den;
}

// ---- ハンドルドラッグ（移動 / サイズ） ----
let handleDrag=null;   // {d(axis def), t0, size:boolean, orig:[[obj,{...}]]}
function clipRangeAt(lk,tr,b){   // その拍を含む同レーン（種別付き）のクリップ範囲
  const s=clipSectionAt(lk,tr,b);
  return s?{b0:s.beat||0,b1:(s.beat||0)+(s.len||4),sec:s}:null; }
function clipSectionAt(lk,tr,b){
  return sections.find(s2=>s2.kind!=='null'&&secLk(s2)===lk&&(s2.track||0)===(tr||0)&&b>=(s2.beat||0)-1e-6&&b<(s2.beat||0)+(s2.len||4)-1e-6)||null; }
function beatExtentOf(o){
  if(o.kind==='wall') return {min:o.beat,max:o.beat+(o.dur||snap)};
  if(o.kind==='arc'||o.kind==='chain') return {min:o.b,max:o.tb};
  return {min:o.beat??0,max:o.beat??0}; }
function shiftSectionContentBeats(sec,delta){
  if(!delta||!sec.content) return;
  const slk=secLk(sec), GK={notes:'n',bombs:'n',walls:'n',arcs:'n',chains:'n',lights:'l'};
  for(const key in _LCT){ if(GK[key]!==slk) continue;
    for(const it of (sec.content[key]||[])) for(const f of _LCT[key]) it[f]=beatTidy((it[f]??0)+delta); } }   // 3連符の拍の最後の桁のずれは目盛りへ
function trimSectionStart(sec,newBeat){
  const oldB=sec.beat||0, delta=newBeat-oldB;
  if(Math.abs(delta)<1e-6) return;
  shiftSectionContentBeats(sec,-delta);
  sec.beat=newBeat; sec.len=beatTidy(Math.max(snap,(sec.len||4)-delta)); }
function trimSectionEnd(sec,newEnd){
  const b0=sec.beat||0, newLen=beatTidy(Math.max(snap,newEnd-b0));
  if(newLen>=(sec.len||4)-1e-6) return;
  sec.len=newLen; }
function neighborClip(sec,side){
  const tr=sec.track||0, lk=secLk(sec), b0=sec.beat||0, b1=b0+(sec.len||4);
  let best=null, bd=1e9;
  for(const s2 of sections){
    if(s2===sec||s2.kind==='null'||secLk(s2)!==lk||(s2.track||0)!==tr) continue;
    const sb=s2.beat||0, se=sb+(s2.len||4);
    if(side==='l'&&se<=b0+1e-6&&b0-se<bd){ bd=b0-se; best=s2; }
    if(side==='r'&&sb>=b1-1e-6&&sb-b1<bd){ bd=sb-b1; best=s2; } }
  return best; }
function extendClipToFit(sec,minB,maxB){
  if(!sec||sec.kind==='null') return false;
  let changed=false, b0=sec.beat||0, b1=b0+(sec.len||4);
  if(minB<b0-1e-6){
    let newB0=Math.max(0,minB);
    const ln=neighborClip(sec,'l');
    if(ln){ const lnEnd=(ln.beat||0)+(ln.len||4); if(newB0<lnEnd-1e-6){ if(ln.link) newB0=Math.min(b0,lnEnd); else trimSectionEnd(ln,newB0); } }   // リンクしたクリップは削らない（その手前まで）
    const delta=b0-newB0;
    if(delta>1e-6){ sec.beat=newB0; sec.len=beatTidy((sec.len||4)+delta); changed=true; }
  }
  if(maxB>b1-1e-6){
    let newEnd=Math.max(b1,maxB+snap*0.001);
    newEnd=beatTidy(Math.ceil(newEnd/snap)*snap)||snap;
    const rn=neighborClip(sec,'r');
    if(rn&&newEnd>(rn.beat||0)+1e-6){ if(rn.link) newEnd=Math.max(b1,rn.beat||0); else trimSectionStart(rn,newEnd); }   // リンクしたクリップは削らない（その手前まで）
    const newLen=beatTidy(newEnd-b0);
    if(newLen>(sec.len||4)+1e-6){ sec.len=newLen; changed=true; }
  }
  return changed; }
function extendClipsForObjects(objs,homeMap){
  const groups=new Map();
  for(const o of objs){
    const sec=(homeMap&&homeMap.get(o))||clipSectionAt('n',o._tr,headBeat(o));
    if(!sec) continue;
    const {min,max}=beatExtentOf(o);
    const g=groups.get(sec.id);
    if(!g) groups.set(sec.id,{sec,min,max});
    else{ g.min=Math.min(g.min,min); g.max=Math.max(g.max,max); } }
  let any=false;
  for(const g of groups.values()) if(extendClipToFit(g.sec,g.min,g.max)) any=true;
  if(any){ _flatDirty=true; metaDirty=true; }
  return any; }
function extendClipsForDragOrig(orig,links){
  const map=new Map(), objs=[];
  for(const [o,o0] of orig){ objs.push(o); if(o0.clipSec) map.set(o,o0.clipSec); }
  for(const l of links||[]){ objs.push(l.a); if(l.sec) map.set(l.a,l.sec); }   // ノーツについていったアークも元のクリップを広げる
  return extendClipsForObjects(objs,map); }
// ギズモで動かす時のノーツとアークの連動（2026-10-06）。つながりは「拍・列・段が一致」（arcEndIs）で、ドラッグ開始時に決める:
//  ・選んだアークを全体移動する時は、端につながったノーツも連れていく（extra）
//  ・動くノーツにつながった、選ばれていないアークは、その端がノーツについていく（links。片端だけ=変形・両端=平行移動）
//  ロック中のレーンの物は動かさない（つながりが外れる）。貼り付けの追従中は貼った物だけを動かす
function arcLinkPlan(targets){
  const plan={extra:[],links:[]};
  if(!arcs.length||pasteFollow) return plan;
  const inT=new Set(targets);
  const byCell=list=>{ const m=new Map(); for(const n of list){ const k=n.x+'|'+n.y; (m.get(k)||m.set(k,[]).get(k)).push(n); } return m; };
  const find=(idx,a,end)=>(idx.get(end==='h'?a.x+'|'+a.y:a.tx+'|'+a.ty)||[]).find(n=>arcEndIs(a,end,n))||null;
  const selA=targets.filter(o=>o.kind==='arc');
  if(selA.length){ const idx=byCell(notes), ex=new Set();
    for(const a of selA) for(const end of ['h','t']){ const n=find(idx,a,end); if(n&&!inT.has(n)&&!objLockedN(n)) ex.add(n); }
    plan.extra=[...ex]; }
  const moved=[...targets.filter(o=>o.kind==='note'),...plan.extra];
  if(!moved.length) return plan;
  const idx=byCell(moved);
  for(const a of arcs){ if(inT.has(a)||objLockedN(a)) continue;
    const h=find(idx,a,'h'), t=find(idx,a,'t');
    if(h||t) plan.links.push({a,h,t}); }
  return plan;
}
// 片端だけがついていくアークは、頭が尾より後ろへ行かない（同じ拍までは可＝アークの端のドラッグと同じ決まり）。db=拍の移動量
function arcLinksAllowBeat(links,db){
  for(const l of links){ if(!l.h===!l.t) continue;
    const b=l.o0?l.o0.b:l.a.b, tb=l.o0?l.o0.tb:l.a.tb;
    if(l.h&&b+db>tb+1e-6) return false;
    if(l.t&&tb+db<b-1e-6) return false; }
  return true; }
function startHandleDrag(d,only){   // only＝動かす物の並び（省略＝選択中の物。ChroMapper モードの Alt+ドラッグは、選んでいない物もそのまま動かす）
  if(lightMode){   // ライト: 対象=選択中のライトイベント。レーン(x)/拍(z)だけを動かす
    const sel=(only||[...lightSelection]).filter(ev=>!lightHiddenEv(ev)&&layerVisible('l',ev._tr||0)&&!objLockedL(ev));
    if(!sel.length) return false;
    const ld=new THREE.Vector3(...d.dir), center=gizmoCenter.clone();
    handleDrag={d, ld, t0:axisParam(center,ld), size:false, center, dom:'light', light:true, pre:dumpDomain('light'),
      orig:sel.map(ev=>({ev, beat:ev.beat, lane:laneIdxByType[ev.et]??0, rng:clipRangeAt('l',ev._tr,ev.beat)}))};
    return true;
  }
  const size=!only&&gizmoMode==='size'&&selWalls().length>0;
  const targets=only||(size?selWalls():movables());
  if(!targets.length) return false;
  const plan=size?{extra:[],links:[]}:arcLinkPlan(targets);   // アークの端につながったノーツ／ノーツにつながったアーク
  const dom=lightMode?'light':'note';
  const ld=new THREE.Vector3(...d.dir);
  const center=gizmoCenter.clone();            // 基準点はドラッグ開始時に固定
  const t0=axisParam(center,ld);
  handleDrag={d, ld, t0, size, center, dom, pre:dumpDomain(dom),   // 履歴は確定時に「実際に変化した場合だけ」積む（ノーツとアークは同じ履歴＝1回のUndoで両方戻る）
    orig:[...targets,...plan.extra].map(o=>[o,{beat:o.beat,x:o.x,y:o.y,dur:o.dur,w:o.w,h:o.h,b:o.b,tb:o.tb,tx:o.tx,ty:o.ty,   // b/tb/tx/ty=チェーン全体移動用
      rng:clipRangeAt('n',o._tr,headBeat(o)),clipSec:clipSectionAt('n',o._tr,headBeat(o))}]),
    links:plan.links.map(l=>({...l, o0:{b:l.a.b,x:l.a.x,y:l.a.y,tb:l.a.tb,tx:l.a.tx,ty:l.a.ty}, sec:clipSectionAt('n',l.a._tr,l.a.b)}))};
  return true;
}
function applyHandleDrag(){
  if(!handleDrag) return;
  if(handleDrag.free){ cmDragApply(); return; }   // Alt+ドラッグ（ChroMapper モード）
  const {d,ld,t0,size,center,orig}=handleDrag, links=handleDrag.links||[];
  const t=axisParam(center,ld);
  const unit=d.axis==='x'?LANE:d.axis==='y'?LAYER:snap*ZPB;   // レーン幅はライトも同じ(|LANE_DX|=LANE)
  let steps=Math.round((t-t0)/unit);           // ハンドル外向きが正
  if(handleDrag.light){   // ---- ライト: 拍(z)の移動のみ。レーン(et)はドラッグでは絶対に変えない（handleUsableでz以外は出さない） ----
    const db=moveHeldLights(steps*d.sign*snap);
    stat(tf('msg.move','移動: {delta}',{delta:tf('msg.moveBeat','Δ拍 {n}',{n:db})}));
    return; }
  if(steps===0){ restoreHeld(); return; }   // 変化なし→元に戻す
  if(!size){ // ---- 移動 ----
    const s=steps*d.sign, m=moveHeld(d.axis==='x'?s:0,d.axis==='y'?s:0,d.axis==='z'?s*snap:0);
    stat(tf('msg.move','移動: {delta}',{delta:d.axis==='z'?tf('msg.moveBeat','Δ拍 {n}',{n:m[2]}):d.axis==='x'?tf('msg.moveCol','Δ列 {n}',{n:m[0]}):tf('msg.moveRow','Δ段 {n}',{n:m[1]})}));
  } else { // ---- サイズ（壁のみ）: 引いた側の面が動く ----
    for(const [o,o0] of orig){
      if(d.axis==='z'){
        if(d.sign>0){ o.dur=beatTidy(Math.max(snap,o0.dur+steps*snap)); }
        else { const end=o0.beat+o0.dur;
          const nb=beatTidy(Math.max(0,Math.min(o0.beat-steps*snap,end-snap))); o.beat=nb; o.dur=beatTidy(end-nb); }
      } else if(d.axis==='x'){
        if(d.sign>0){ o.w=Math.max(1,Math.min(o0.w+steps,4-o0.x)); }
        else { const x1=o0.x+o0.w-1;
          const nx=Math.max(0,Math.min(o0.x-steps,x1)); o.x=nx; o.w=x1-nx+1; }
      } else { if(o0.h>3) continue;      // 全高壁は縦サイズ変更不可
        if(d.sign>0){ o.h=Math.max(1,Math.min(o0.h+steps,3-o0.y)); }
        else { const y1=o0.y+o0.h-1;
          const ny=Math.max(0,Math.min(o0.y-steps,y1)); o.y=ny; o.h=y1-ny+1; }
      }
      refreshMesh(o); }
    extendClipsForDragOrig(orig);
    stat(tf('msg.resize','サイズ変更: {axis} {sign}{steps}',{axis:d.axis,sign:steps>0?'+':'',steps}));
  }
}
/** つかんだ時の所へ戻す */
function restoreHeld(){ const {orig}=handleDrag, links=handleDrag.links||[];
    for(const [o,o0] of orig){
      if(o.kind==='chain'||o.kind==='arc'){ o.b=o0.b; o.tb=o0.tb; o.x=o0.x; o.y=o0.y; o.tx=o0.tx; o.ty=o0.ty; refreshMesh(o); continue; }
      o.beat=o0.beat; o.x=o0.x; o.y=o0.y;
      if(o.kind==='wall'){ o.dur=o0.dur; o.w=o0.w; o.h=o0.h; refreshMesh(o); }
      else syncPos(o); }
    for(const l of links){ Object.assign(l.a,l.o0); refreshShown(l.a); } }
/** つかんでいるライトを、つかんだ時の所から db 拍へ（収まる所まで）→ 実際に動かした拍 */
function moveHeldLights(db){ const {orig}=handleDrag;
    const ok=k=>orig.every(o=>{
      const nb=o.beat+k;   // 拍は元のクリップ範囲内まで（applyLightMoveと同じ規則＝箱の外へ逃がさない）
      return nb>=-1e-9&&(!o.rng||(nb>=o.rng.b0-1e-6&&nb<o.rng.b1-1e-6)); });
    db=heldBeat(db,ok);
    for(const o of orig) o.ev.beat=Math.max(0,beatTidy(o.beat+db));   // 3連符の拍の最後の桁のずれは目盛りへ（beatTidy）
    lightEvents.sort((a,b)=>a.beat-b.beat);
    _flatDirty=true; return db; }
/** 拍の移動量を、収まる所（ok）まで分割 1 つずつ 0 へ寄せる */
function heldBeat(db,ok){ const sg=Math.sign(db); let k=Math.ceil(Math.abs(db)/snap-1e-6);
  while(k>0&&!ok(db)){ k--; db=sg*k*snap; } return k>0?db:0; }
/** つかんでいる物（handleDrag の orig・links）を、つかんだ時の所から dx 列・dy 段・db 拍へ。収まらない分は軸ごとに 0 へ寄せて止める → 実際に動かした [列,段,拍]。
 *  ギズモの矢印・Alt+ドラッグ・キーでの移動の共通の中身（盤の端・リンクの子・アークのつながり・クリップを広げる） */
function moveHeld(dx,dy,db){ const {orig}=handleDrag, links=handleDrag.links||[];
    // barrier: 全員が収まる範囲にクランプ
    const ok=(dx,dy,db)=>{ for(const [o,o0] of orig){
      if(o.kind==='chain'||o.kind==='arc'){   // チェーン/アーク=頭と尾の両方が盤内・拍0以上
        if(o0.x+dx<0||o0.x+dx>3||o0.tx+dx<0||o0.tx+dx>3) return false;
        if(o0.y+dy<0||o0.y+dy>2||o0.ty+dy<0||o0.ty+dy>2) return false;
        if(o0.b+db<0) return false;
        if(db&&linkMoveBlocked('n',o._tr,o0.b,o0.b+db)) return false;   // リンクの子の中へ入れない・飛び越えない
        continue; }
      const nx=o0.x+dx, ny=o0.y+dy, nb=o0.beat+db;
      if(nb!==o0.beat&&linkMoveBlocked('n',o._tr,o0.beat,nb)) return false;   // リンクの子の中へ入れない・飛び越えない
      const wEnd=o.kind==='wall'?o.w-1:0;
      const hEnd=o.kind==='wall'?Math.min(o.h,3-o0.y)-1:0;
      if(nx<0||nx+wEnd>3) return false;
      if(o.kind!=='wall'&&(ny<0||ny>2)) return false;
      if(o.kind==='wall'&&dy&&(o.h>3||ny<0||ny+hEnd>2)) return false;
      if(nb<0) return false; }
      return !db||arcLinksAllowBeat(links,db); };   // ついていくアークの頭が尾を追い越す所で止める
    while(dx&&!ok(dx,0,0)) dx-=Math.sign(dx);
    while(dy&&!ok(0,dy,0)) dy-=Math.sign(dy);
    if(db) db=heldBeat(db,b=>ok(0,0,b));
    if(!dx&&!dy&&!db){ restoreHeld(); return [0,0,0]; }
    for(const [o,o0] of orig){
      if(o.kind==='chain'||o.kind==='arc'){   // チェーン/アーク=頭・尾を同じ量だけ平行移動
        o.x=o0.x+dx; o.tx=o0.tx+dx; o.y=o0.y+dy; o.ty=o0.ty+dy; o.b=beatTidy(o0.b+db); o.tb=beatTidy(o0.tb+db);
        refreshMesh(o); continue; }
      o.x=o0.x+dx;
      o.y=o0.y+(o.kind!=='wall'||o.h<=3?dy:0);
      o.beat=db?beatTidy(o0.beat+db):o0.beat;   // 3連符の拍の最後の桁のずれは目盛りへ（beatTidy）
      if(o.kind==='wall') refreshMesh(o); else syncPos(o); }
    for(const l of links){ const a=l.a;   // 動いたノーツの所へアークの端を合わせる（片端=変形・両端=平行移動）
      if(l.h){ a.b=l.h.beat; a.x=l.h.x; a.y=l.h.y; }
      if(l.t){ a.tb=l.t.beat; a.tx=l.t.x; a.ty=l.t.y; }
      refreshShown(a); }
    extendClipsForDragOrig(orig,links);
    return [dx,dy,db]; }
function endHandleDrag(){ let changed=false;   // 戻り値＝実際に変わったか
  if(handleDrag){ const {orig,pre,dom,light}=handleDrag;
    changed=light
      ? orig.some(o=>o.ev.beat!==o.beat||(laneIdxByType[o.ev.et]??0)!==o.lane)
      : orig.some(([o,o0])=>['beat','x','y','dur','w','h','b','tb','tx','ty'].some(f=>o[f]!==o0[f]));
    if(changed){ pushHist(dom,pre); flushFlatEdits(); metaDirty=true; }
    if(!light&&pasteFollow) syncPasteFollowOffsets(); }
  handleDrag=null; return changed; }

// ---- ギズモモード ----
// 配置済みをクリックで選択＝'move'（矢印ハンドル）が自動で出る。S=壁のサイズハンドル。Escで解除。
// ※toggleMoveMode(G=移動モードの手動トグル)は撤去（2026-07-17）。Gの割当は以前に廃止済みで呼び出し元ゼロ、
//   かつ「選択しただけでは何も出さない」という前提自体が現行仕様（選択でギズモが出る）と食い違っていた
let gizmoMode=null;    // null | 'move' | 'size'
function toggleSizeMode(){
  if(gizmoMode==='size'){ gizmoMode=null; stat('サイズモード OFF'); return; }
  if(!selWalls().length){ stat(tf('msg.wallNeedSel','{key}: 壁を選択してから',{key:hkStr('noteWall')})); return; }
  if(placeMode) setPlaceMode(false);
  gizmoMode='size'; stat('サイズモード（四角ハンドルをドラッグ / Esc解除）'); }

function movables(){ return [...selection].filter(o=>o.kind==='note'||o.kind==='bomb'||o.kind==='wall'||o.kind==='chain'||o.kind==='arc'); }   // チェーン/アークも全体移動可（ヘルバ様指定）

// ---- pie menu ----
const pieEl=document.getElementById('pie');
let pieOpen=false, pieItems=[], pieDefs=[], pieHot=-1, pieKey=null, pieOnCommit=null, lastMouse={x:300,y:300};
let pieCX=0,pieCY=0;
addEventListener('pointermove', e=>{ const p={x:e.clientX,y:e.clientY}; lastMouse=p;   // パイはfixed=viewport座標（全ペイン共通）
  if(pieOpen){ const dx=p.x-pieCX, dy=p.y-pieCY, dist=Math.hypot(dx,dy);
    const centerIdx=pieDefs.findIndex(d=>d.center);
    if(dist<=22){ if(centerIdx>=0) pieHot=centerIdx; }
    else { const a=(Math.atan2(dy,dx)*180/Math.PI+450)%360;
      let best=-1,bd=1e9; pieDefs.forEach((d,i)=>{ if(d.center)return;
        let diff=Math.abs(a-d.angle); if(diff>180)diff=360-diff; if(diff<bd){bd=diff;best=i;} });
      pieHot=best; }
    pieItems.forEach((el,i)=>el.classList.toggle('hot',i===pieHot)); }
});
function openPie(defs,currentVal,onCommit,key){ pieOpen=true; pieHot=-1; pieKey=key; pieOnCommit=onCommit; pieDefs=defs;
  pieEl.style.display='block'; pieCX=lastMouse.x; pieCY=lastMouse.y;
  pieEl.style.left=pieCX+'px'; pieEl.style.top=pieCY+'px';
  pieEl.querySelectorAll('.pieitem').forEach(el=>el.remove()); pieItems=[];
  const R=86;
  defs.forEach((d,i)=>{ const el=document.createElement('div'); el.className='pieitem';
    if(d.color){ el.classList.add('piecolor'); el.style.background=d.color; el.title=d.color; if(d.label) el.innerHTML=`<span>${d.label}</span>`; }   // 色スウォッチのパイ（ライトCパイ等・ヘルバ様指定）
    else if(d.icon){ el.classList.add('pieicon'); el.innerHTML=(TB_ICONS[d.icon]||'')+(d.label?`<span>${d.label}</span>`:''); }   // アイコン付きパイ（配置モード等）
    else el.textContent=d.label;
    if(d.center){ el.style.left='0px'; el.style.top='0px'; }
    else { const a=(d.angle-90)*Math.PI/180; el.style.left=Math.cos(a)*R+'px'; el.style.top=Math.sin(a)*R+'px'; }
    if(d.val===currentVal){ el.classList.add('hot'); pieHot=i; }
    pieEl.appendChild(el); pieItems.push(el); });
}
function closePie(commit){ if(commit&&pieHot>=0&&pieOnCommit) pieOnCommit(pieDefs[pieHot].val);
  pieOpen=false; pieKey=null; pieEl.style.display='none'; }
function confirmPasteFollow(){
  if(!pasteFollow) return;
  setFollowGhost(pasteFollow.items.map(it=>it.o),false);
  pasteFollow=null; pasteFloorClick=false;
  _flatDirty=true; flushFlatEdits();
  metaDirty=true;
  stat(tf('msg.pasteConfirm','貼り付け位置を確定しました'));
}
// ペースト追従の取消（Esc／3Dビューの右クリック共用）。貼り付けた実体ごと消す＝NLE側 cancelLayerPaste と同じ流儀
// 貼り付けの取消で、その貼り付けの履歴を外す（取消した後の Ctrl+Z が空振りしないように）。クリップ・レーンを自動で作った貼り付け
//（構造の履歴）なら、その履歴へ戻して作ったクリップ・レーン・ずれたロックも消す。戻したら true
function dropPasteHist(he,dom){
  const i=he?undoStack.lastIndexOf(he):-1; if(i<0) return false;
  undoStack.splice(i,1);
  if(he.d===dom) return false;
  restoreDomain(he.d,he.s); return true;
}
function cancelPasteFollow(){
  if(!pasteFollow) return false;
  pasteFloorClick=false;
  if(!dropPasteHist(pasteFollow.he,'note')) for(const it of pasteFollow.items) removeObj(it.o);
  pasteFollow=null; selection.clear();
  stat('貼り付けを取り消しました');
  return true;
}
function syncPasteFollowOffsets(){
  if(!pasteFollow||!pasteFollow.items.length) return;
  const anchor=pasteFollow.items.reduce((a,it)=>headBeat(it.o)<headBeat(a.o)?it:a).o;
  const ax=anchor.x, ay=anchor.y, at=headBeat(anchor);
  pasteFollow.ax=ax; pasteFollow.ay=ay; pasteFollow.at=at;
  for(const it of pasteFollow.items){
    const o=it.o;
    it.rel=headBeat(o)-at;
    it.relX=o.x-ax; it.relY=o.y-ay;
    if(o.kind==='arc'||o.kind==='chain'){ it.relT=o.tb-at; it.relTx=o.tx-ax; it.relTy=o.ty-ay; }
  }
}
function applyPasteFollowPosition(ax, ay, at){
  if(!pasteFollow) return false;
  const at2=Math.max(0,snapV(at));
  if(at2===pasteFollow.at&&ax===pasteFollow.ax&&ay===pasteFollow.ay) return false;
  if(at2!==pasteFollow.at&&pasteFollow.items.some(it=>linkMoveBlocked('n',it.o._tr,headBeat(it.o),at2+it.rel))) return false;   // リンクの子の中へは追従させない
  pasteFollow.at=at2; pasteFollow.ax=ax; pasteFollow.ay=ay;
  for(const it of pasteFollow.items){
    const o=it.o;
    o.x=ax+it.relX; o.y=ay+it.relY;
    if(o.kind==='arc'||o.kind==='chain'){
      o.b=beatTidy(at2+it.rel); o.tb=beatTidy(at2+it.relT); o.tx=ax+it.relTx; o.ty=ay+it.relTy;
      refreshMesh(o);
    } else {
      o.beat=beatTidy(at2+it.rel);
      if(o.kind==='wall') refreshMesh(o); else syncPos(o);
    }
  }
  _flatDirty=true;
  const map=new Map(pasteFollow.items.map(it=>[it.o,it.clipSec||clipSectionAt('n',it.o._tr,headBeat(it.o))]));
  extendClipsForObjects(pasteFollow.items.map(it=>it.o),map);
  return true;
}
function hoverGridCell(){
  if(lightMode) return null;
  // ノーツとライトはワールド座標上で重なっているため、モードで拾う対象を必ず分ける（2026-07-18の表示改修）。
  const cHit=raycaster.intersectObjects(cellPlanes)[0];
  return cHit?cHit.object.userData:null;
}
const snapPieDefs=snapVals.map(([v,l],i)=>({label:l,val:v,angle:i*(360/snapVals.length)}));
// 配置モードのパイ（W長押し）: セレクト/ノーツ/ボム/壁（ヘルバ様指定・N/B/W単体ショートカットの置き換え）
// ※アイコンの先読みは TB_ICONS 定義後（下部）で行う＝ここで tbIcon を呼ぶと const TB_ICONS のTDZで失敗する
// セレクト枠は廃止（ヘルバ様指定）。ノーツを頂点(0°)に置き、時計回りに ノーツ→ボム→壁（ライトパイと同じ流儀・ヘルバ様指定 2026-07-18）
function placeModePieDefs(){ return [
  {label:t('pie.note','ノーツ'),   val:'note',   icon:'note',   angle:0},     // 上
  {label:t('pie.bomb','ボム'),     val:'bomb',   icon:'bomb',   angle:120},
  {label:t('pie.wall','壁'),       val:'wall',   icon:'wall',   angle:240},
]; }
function placeModeCurVal(){ return placeMode?brush.type:null; }   // 現在の配置状態（ハイライト用）
function commitPlaceModePie(val){
  setPlaceMode(true); setBrushType(val);   // setPlaceMode(true)は既ONならno-op・setBrushTypeで種別確定
}
function openPlaceModePie(){ if(!pieOpen) openPie(placeModePieDefs(),placeModeCurVal(),commitPlaceModePie,'w'); }
// ライトモードのパイ（W）: 選択/ON/OFF/フラッシュ/フェード/トランジション（ノーツのW配置パイのライト版・ヘルバ様指定 2026-07-13）
// セレクト枠は廃止（ヘルバ様指定）。オフを頂点(0°)に置き、時計回りに オフ→ライト→フラッシュ→フェード→トランジション
// ＝ツールバーの並びと一致させる（ヘルバ様指定 2026-07-18）
function lightPieDefs(){ return [
  {label:t('pie.lOff','オフ'),             val:0,        icon:'light_off',        angle:0},     // 上
  {label:t('pie.lOn','ライト'),            val:1,        icon:'light_on',         angle:72},
  {label:t('pie.lFlash','フラッシュ'),     val:2,        icon:'light_flash',      angle:144},
  {label:t('pie.lFade','フェード'),        val:3,        icon:'light_fade',       angle:216},
  {label:t('pie.lTrans','トランジション'),  val:4,        icon:'light_transition', angle:288},
]; }
function lightPieCurVal(){ return lightBrush.behav; }   // 現在の武装状態（ハイライト用）
function commitLightPie(val){
  setLightBehav(val); stat(tf('msg.lightBehav','ライト動作: {behav}',{behav:lBehavN(val)}));
}
function openLightPie(){ if(!pieOpen) openPie(lightPieDefs(),lightPieCurVal(),commitLightPie,'w'); }
document.addEventListener('pointerdown', e=>{ if(pieOpen){ e.stopPropagation(); e.preventDefault(); closePie(true); } }, true);
function setFollowGhost(objs,on){   // ペースト追従中(配置前)=半透明ゴースト。ノーツ本体は描画ループのフックで、他種はマテリアル差し替えで
  for(const o of objs){ if(!o) continue; o._ghost=on;
    if(o.kind==='note') continue;   // ノーツ本体は毎フレーム再設定されるため描画ループ側(o._ghost)で処理
    const m=meshes.find(x=>x.obj===o); if(!m) continue;
    m.group.traverse(c=>{ if(!c.isMesh) return;
      if(on){ if(!c.userData._gm){ c.userData._gm=c.material; c.material=c.material.clone(); c.material.transparent=true; c.material.opacity=0.3; c.material.depthWrite=false; } }
      else if(c.userData._gm){ c.material=c.userData._gm; c.userData._gm=null; } }); }
}

// ---- 3D編集のコピー&ペースト（Ctrl+C / Ctrl+V・再生ヘッドへ相対配置） ----
let clip3D=null;
function copySel3D(){
  if(lightMode){
    if(!lightSelection.size){ stat('コピー: ライトを選択してください'); return; }
    const evs=[...lightSelection]; const b0=Math.min(...evs.map(v=>v.beat));
    clip3D={kind:'light',evs:evs.map(v=>({beat:beatTidy(v.beat-b0),et:v.et,i:v.i,f:v.f,chroma:getLightChroma(v),_tr:v._tr??0}))};
    stat(tf('msg.copyLights','コピー: ライト {n}件',{n:evs.length}));
  } else {
    if(!selection.size){ stat('コピー: オブジェクトを選択してください'); return; }
    const objs=[...selection]; const b0=Math.min(...objs.map(headBeat));
    clip3D={kind:'obj',objs:objs.map(o=>{
      const c=JSON.parse(JSON.stringify({...o,raw:null}));
      if(o.kind==='arc'||o.kind==='chain'){ c.b=beatTidy(o.b-b0); c.tb=beatTidy(o.tb-b0); } else c.beat=beatTidy(o.beat-b0);   // 3連符の拍の最後の桁のずれは目盛りへ（beatTidy）
      return c; })};
    stat(tf('msg.copyObjs','コピー: {n}オブジェクト',{n:objs.length}));
  }
}
let pasteFollow=null;   // 貼り付け後のマウス追従 {at,ax,ay,items:[{o,rel,relT,relX,relY,relTx?,relTy?}]}
let pasteFloorClick=false;
/** over＝上書き貼り付け（ChroMapper モードの Ctrl+Shift+V）: 貼る範囲に前からある物を消してから貼る（履歴は 1 つ） */
function pasteSel3D(over=false){
  const cm=opMode==='cm';   // ChroMapper モード: 置く拍（配置モード＝再生ヘッド）へ貼って、その場で決まる（マウスに付いてこない・貼った物は選択中）
  if(!clip3D){ stat('貼り付ける内容がありません（Ctrl+Cでコピー）'); return; }
  if(clip3D.kind!=='light'&&editOnlyRefuse()) return;   // 単独編集のレーンがミュート中等＝貼らずに知らせる
  if(pasteFollow){ setFollowGhost(pasteFollow.items.map(it=>it.o),false); pasteFollow=null; }   // 連続ペーストは前のを確定扱い（前バッチの半透明を戻す）
  // 履歴: 貼り先にクリップが無いとクリップ（全ロックならレーンも）を自動で作る。作ったかは貼った後で分かるので、候補の履歴を先に写しておき、
  // 作っていれば構造の履歴（'node'・レーンを足したら全難易度の 'diffs'）を積む＝1回のUndoでクリップ・レーン・ずれたロックも戻る
  //（以前は先に 'note'/'light' を積み、Undoで貼った物だけが消えて空のクリップ・レーンが残った。3Dの配置 placeTrackHist と同じ考え方）
  const pdom=clip3D.kind==='light'?'light':'note';
  flushFlatEdits();   // 写しの中身（クリップのcontent）を今の3D編集に揃える
  const pre={[pdom]:dumpDomain(pdom),node:dumpDomain('node'),diffs:dumpDomain('diffs')}, nSec0=sections.length, nLane0=notesLanes+lightLanes;
  const pasteHist=()=>{ const hd=(notesLanes+lightLanes!==nLane0)?'diffs':(sections.length!==nSec0)?'node':pdom;
    pushHist(hd,pre[hd]); const he=undoStack[undoStack.length-1];
    if(hd!==pdom){ _flatDirty=true; flushFlatEdits(); }   // 貼った物を作ったクリップの content へすぐ書く＝構造の履歴だけで貼った物も戻る
    return he; };
  // 選択中のNLEクリップ（1個・種別一致）があれば、そのクリップへ放り込む（ヘルバ様指定＝別クリップへ移す手段）
  const selSec=(lk)=>{ if(layerSel.size!==1) return null;
    const s=sections.find(s2=>layerSel.has(s2.id));
    if(lk==='n'&&s&&editOnlyTr!=null&&(s.track||0)!==editOnlyTr) return null;   // 単独編集中は他のレーンのクリップを選んでいても単独編集のレーンへ（帯は出さない）
    return (s&&s.kind!=='null'&&secLk(s)===lk)?s:null; };
  if(clip3D.kind==='light'){
    const tSec=selSec('l');
    const at=snapV(lightHover&&!(cm&&camMode==='place')?lightHover.beat:cur);
    if(over){ const bs=clip3D.evs.map(v=>v.beat+at), lo=Math.min(...bs)-1e-4, hi=Math.max(...bs)+1e-4;
      lightEvents=lightEvents.filter(v=>v.beat<lo||v.beat>hi||objLockedL(v)||!layerVisible('l',v._tr||0)||lightHiddenEv(v)); }   // ロック・リンクの子・見えないレーンの物は残す
    const added=clip3D.evs.map(v=>{ const beat=beatTidy(v.beat+at);
      const tr=tSec?(tSec.track||0):pasteTrackFor(beat,'l',v._tr);   // クリップ未選択時: 元トラックがロック中なら空きへ自動回避（新規クリップ作成もあり得る）
      const nv={beat,et:v.et,i:v.i,f:v.f,raw:null,_tr:tr};
      if(v.chroma) setLightChroma(nv,v.chroma); return nv; });
    lightEvents.push(...added); lightEvents.sort((a,b2)=>a.beat-b2.beat);
    { const bad=added.find(v=>linkKidAt('l',v._tr,v.beat));   // 行き先がリンクの子＝貼り付けを取り消して帯（自動で作ったクリップ・レーンも戻す）
      if(bad){ const kid=linkKidAt('l',bad._tr,bad.beat), hd=(notesLanes+lightLanes!==nLane0)?'diffs':(sections.length!==nSec0)?'node':pdom;
        if(hd!==pdom||over) restoreDomain(hd,pre[hd]); else { const set=new Set(added); lightEvents=lightEvents.filter(v=>!set.has(v)); }
        lightSelection.clear(); linkBandKid(kid); return; } }
    const he=pasteHist();
    if(tSec){ const mn=Math.min(...added.map(v=>v.beat)), mx=Math.max(...added.map(v=>v.beat));
      extendClipToFit(tSec,mn,mx); _flatDirty=true; metaDirty=true;
      stat(tf('msg.pasteIntoClip','クリップ「{label}」へ貼り付け',{label:tSec.label||'Sheet'})); }
    lightSelection.clear(); added.forEach(v=>lightSelection.add(v));
    if(!cm&&lightMode&&lightHover){                             // そのままマウス追従（クリック確定/Esc取消）
      lightMove={b0:lightHover.beat, l0:lightHover.lane, pasted:added.slice(), he,   // pasted=この追従が貼り付け由来＝取消では実体ごと消す（ヘルバ様指定 2026-07-18）。he=この貼り付けの履歴
        orig:added.map(ev=>({ev,beat:ev.beat,lane:laneIdxByType[ev.et]??0}))};
      stat(tf('msg.pasteLightsFollow','ライト {n}件を貼り付け — マウスで位置決め → クリックで確定 / 右クリック・Escで取消',{n:added.length}));
    } else stat(tf('msg.pasteLightsAt','ライト {n}件を拍{at}へ貼り付けました',{n:added.length,at}));
  } else {
    const tSec=selSec('n');
    const at=cm?autoFlipBeat():Math.max(0,snapV(hoverBeat!=null?hoverBeat:cur));
    if(over){ const r=rangeOf(clip3D.objs), lo=r[0]+at-1e-4, hi=r[1]+at+1e-4, hasW=clip3D.objs.some(o=>o.kind==='wall'), hasN=clip3D.objs.some(o=>o.kind!=='wall');
      // 消すのは、始まりが範囲の中の物。ノーツ・ボム・アーク・チェーンはひとまとめ（片方だけ残すとつながりが壊れる）・壁は壁を貼る時だけ。ロック・単独編集の他のレーン・リンクの子・見えない物は残す
      for(const o of [...(hasN?[...notes,...bombs,...arcs,...chains]:[]),...(hasW?walls:[])]) if(headBeat(o)>=lo&&headBeat(o)<=hi&&!objLockedN(o)&&layerVisible('n',o._tr||0)) removeObj(o); }
    const added=[];
    for(const c0 of clip3D.objs){
      const o=JSON.parse(JSON.stringify(c0));
      if(o.kind==='arc'||o.kind==='chain'){ o.b=beatTidy(o.b+at); o.tb=beatTidy(o.tb+at); } else o.beat=beatTidy(o.beat+at);
      if(tSec) o._tr=tSec.track||0;   // 選択中クリップのレーンへ所属替え
      else o._tr=pasteTrackFor(headBeat(o),'n',o._tr);   // クリップ未選択時: 元トラックがロック中なら空きへ自動回避（新規クリップ作成もあり得る）
      arrOf(o.kind).push(o); addObj(o); added.push(o);
    }
    { const bad=added.find(o=>linkKidAt('n',o._tr,headBeat(o)));   // 行き先がリンクの子＝貼り付けを取り消して帯（自動で作ったクリップ・レーンも戻す）
      if(bad){ const kid=linkKidAt('n',bad._tr,headBeat(bad)), hd=(notesLanes+lightLanes!==nLane0)?'diffs':(sections.length!==nSec0)?'node':pdom;
        if(hd!==pdom||over) restoreDomain(hd,pre[hd]); else for(const o of added) removeObj(o);
        selection.clear(); linkBandKid(kid); return; } }
    const he=pasteHist();
    selection=new Set(added);
    const anchor=added.reduce((a,o)=>headBeat(o)<headBeat(a)?o:a);
    const ax=anchor.x, ay=anchor.y;
    pasteFollow={at,ax,ay,he,items:added.map(o=>({o,
      rel:beatTidy(headBeat(o)-at),
      relT:(o.kind==='arc'||o.kind==='chain')?beatTidy(o.tb-at):0,
      relX:o.x-ax, relY:o.y-ay,
      relTx:(o.kind==='arc'||o.kind==='chain')?o.tx-ax:0,
      relTy:(o.kind==='arc'||o.kind==='chain')?o.ty-ay:0,
      clipSec:tSec||clipSectionAt('n',o._tr,headBeat(o))}))};   // 確定/移動時のクリップ拡張先も選択クリップに固定
    if(tSec) extendClipsForObjects(added, new Map(added.map(o=>[o,tSec])));   // 置いた位置がクリップ外ならその場で拡張
    gizmoMode='move';
    if(cm){ confirmPasteFollow(); stat(over?tf('msg.cmPasteOver','上書き貼り付け: {n}個（拍 {at} から）',{n:added.length,at}):tf('msg.cmPaste','貼り付け: {n}個（拍 {at} から）',{n:added.length,at})); return; }
    setFollowGhost(added,true);
    stat(tSec
      ? tf('msg.pasteObjsIntoClip','{n}オブジェクトをクリップ「{label}」へ貼り付け — 移動 → 床クリック or Enterで確定 / Esc取消',{n:added.length,label:tSec.label||'Sheet'})
      : tf('msg.pasteObjsFollow','{n}オブジェクトを貼り付け — ギズモ/マウスで移動 → 床クリック or Enterで確定 / Esc取消',{n:added.length}));
  }
  metaDirty=true;
}
// Ctrl+X=カット（コピー＋削除・1操作扱い）。lightMode中はライト、それ以外はノーツ/壁/アーク/チェーンを対象（Ctrl+C/Vと同じ切替）
function cutSel3D(){
  if(lightMode){
    if(!lightSelection.size){ stat('カットするライトを選択してください'); return; }
    copySel3D();
    const c=lightSelection.size;
    snapshot();
    lightEvents=lightEvents.filter(ev=>!lightSelection.has(ev));
    lightSelection.clear(); _flatDirty=true; metaDirty=true;
    stat(tf('msg.lightCutN','ライトをカット ×{n}（Ctrl+Vで貼り付け）',{n:c}));
  } else {
    if(!selection.size){ stat('カットするオブジェクトを選択してください'); return; }
    copySel3D();
    const c=selection.size;
    snapshot();
    [...selection].forEach(o=>removeObj(o));
    selection.clear(); metaDirty=true;
    stat(tf('msg.cutN','カット ×{n}（Ctrl+Vで貼り付け）',{n:c}));
  }
}
// ---- arc / chain 作成（ChroMapper ArcPlacement / ChainPlacement 準拠） ----
function isColorNote(o){ return o&&o.kind==='note'; }
function createArcData(head, tail){
  let h=head, t=tail;
  if(h.beat>t.beat) [h,t]=[t,h];
  return { kind:'arc', b:h.beat, c:h.c, x:h.x, y:h.y, d:h.d, mu:1,
    tb:t.beat, tx:t.x, ty:t.y, tc:t.d, tmu:1, m:0, _tr:h._tr??0, raw:null };
}
function spawnArcsFromSelection(){
  const sel=[...selection].filter(isColorNote);
  sel.sort((a,b)=>a.beat-b.beat||a.y-b.y||a.x-b.x);
  if(!diffV3&&sel.length>1){ showErr(tf('m:アーク: このマップはv2形式のため非対応です','アーク: このマップはv2形式のため非対応です')); return 0; }
  if(sel.length<2){ showErr(tf('msg.arcNeed2','アーク: ノーツを2個以上選択してから実行してください（{key}）',{key:hkStr('noteArc')})); return 0; }
  const reds=sel.filter(n=>n.c===0), blues=sel.filter(n=>n.c===1);
  const generated=[];
  for(const group of [reds,blues]){
    for(let i=1;i<group.length;i++){ generated.push(createArcData(group[i-1], group[i])); }
  }
  if(!generated.length){
    showErr(tf('m:アーク: 作成できるペアがありません（同色2個以上）','アーク: 作成できるペアがありません（同色2個以上）'));
    return 0;
  }
  snapshot();
  // 実機準拠: アークは「実在する2ノーツを繋ぐガイド」＝頭も尾もノーツはそのまま残す
  // （旧実装は尾ノーツをremoveObjで消費→「アークを作ると後ろのノーツが消える」バグ＝ヘルバ様報告）
  for(const a of generated) arcs.push(a);
  selection=new Set(generated);
  gizmoMode='move';
  rebuild();
  alignNoteGroupTracks(generated);
  _flatDirty=true; flushFlatEdits();
  stat(generated.length===1
    ? tf('m:アーク作成','アーク作成')
    : tf('m:アークを{n}個作成','アークを{n}個作成',{n:generated.length}));
  metaDirty=true;
  return generated.length;
}
function createArc(){ spawnArcsFromSelection(); }
function tryCreateChainData(head, tail){
  let h=head, t=tail;
  if(h.beat>t.beat) [h,t]=[t,h];
  if(h.d===8) return null;
  return { kind:'chain', b:h.beat, c:h.c, x:h.x, y:h.y, d:h.d,
    tb:t.beat, tx:t.x, ty:t.y, sc:5, s:1, _tr:h._tr??0, raw:null };
}
function spawnChainFromSelection(){
  const sel=[...selection].filter(isColorNote);
  sel.sort((a,b)=>a.beat-b.beat||a.y-b.y||a.x-b.x);
  if(!diffV3&&sel.length){ showErr(tf('m:チェーン: このマップはv2形式のため非対応です','チェーン: このマップはv2形式のため非対応です')); return 0; }
  // 1個変換は廃止＝同色ノーツ2個以上を選択して初めてチェーン化（ヘルバ様指定・2026-07-13）
  if(sel.length<2){ showErr(tf('msg.chainNeed2','チェーン: 同色ノーツを2個以上選択してください（{key}）',{key:hkStr('noteChain')})); return 0; }
  const reds=sel.filter(n=>n.c===0), blues=sel.filter(n=>n.c===1);
  const generated=[], used=new Set();   // used=チェーンへ変換されて消費されるノーツ（頭・尾とも。幽霊ノーツ制度は廃止＝ヘルバ様指示）
  // 頭/尾の判別: 拍が違えば早い方が頭。同拍なら「矢印が相手を向いている方」が頭（実機の作法＝チェーンは頭の切る方向へ流れる。ヘルバ様指定）
  const orderChainPair=(a,b)=>{
    if(Math.abs((a.beat||0)-(b.beat||0))>1e-4) return a.beat<b.beat?[a,b]:[b,a];
    const score=(h,t)=>{ if(h.d===8) return -1e9;   // ドットは頭になれない
      const v=DIRV[h.d]||[0,0], dx=t.x-h.x, dy=t.y-h.y, len=Math.hypot(dx,dy)||1;
      return (v[0]*dx+v[1]*dy)/len; };   // 矢印方向と相手方向の一致度（cos）
    return score(a,b)>=score(b,a)?[a,b]:[b,a];
  };
  for(const group of [reds,blues]){
    for(let i=1;i<group.length;i++){
      const [h,t]=orderChainPair(group[i-1], group[i]);
      const chain=tryCreateChainData(h,t);
      if(chain){ generated.push(chain); used.add(h); used.add(t); }
    }
  }
  if(!generated.length){
    showErr(tf('m:チェーン: 作成できるペアがありません（同色2個以上・頭は●不可）','チェーン: 作成できるペアがありません（同色2個以上・頭は●不可）'));
    return 0;
  }
  snapshot();
  for(const n of used) removeObj(n);   // 選択ノーツをチェーンの頭/尾へ「変換」＝元ノーツは削除（隠して残さない）
  for(const c of generated) chains.push(c);
  selection=new Set(generated);
  chainSelPart='head'; gizmoMode='move';   // 作成直後=頭扱い（緑枠+全体移動）
  rebuild();
  alignNoteGroupTracks(generated);
  _flatDirty=true; flushFlatEdits();   // 作成直後にクリップへ反映（保存前に消えないように）
  stat(generated.length===1
    ? tf('m:チェーン作成','チェーン作成')
    : tf('m:チェーンを{n}個作成','チェーンを{n}個作成',{n:generated.length}));
  if(generated.length===1) stat(chainEditMsg());
  metaDirty=true;
  return generated.length;
}
function createChain(){ spawnChainFromSelection(); }

function chainEditMsg(){ return opMode==='cm'?tf('msg.chainEditCm','チェーン: 外枠矢印=全体移動 ／ その上で Alt+ホイール=分割数・Shift+ホイール=詰め ／ Alt+向きのキー=向き')
  :tf('msg.chainEdit','チェーン: 外枠矢印=全体移動 ／ 尾・リンクをクリック=頭/尾の移動・分割/詰め ／ 頭の上でAlt+ホイール=向き'); }
function selChains(){ return [...selection].filter(o=>o.kind==='chain'); }
function selArcs(){ return [...selection].filter(o=>o.kind==='arc'); }
function syncGizmoForSelection(){
  const cs=selChains();
  // 範囲選択・ジャンプ等の経由は「頭で選択した」扱い（緑枠+全体移動ギズモ。子扱い=青枠+スライダーはクリック時のみ）
  chainSelPart='head';
  gizmoMode=selection.size?'move':null;
  if(cs.length===1&&cs.length===selection.size) stat(chainEditMsg());
}
// ホイール等の調整が何かを変えるか（写しで試す）。上限・下限で値が変わらない時に履歴を積まない＝Ctrl+Zが空振りしないように
const _tweakSig=o=>JSON.stringify(Object.entries(o).filter(([,v])=>v===null||typeof v!=='object'));
const tweakChanges=(objs,mut)=>objs.some(o=>{ const c={...o}; mut(c); return _tweakSig(c)!==_tweakSig(o); });
function tweakSelArcs(mut, msg){
  const as=selArcs(); if(!as.length) return false;
  if(!tweakChanges(as,mut)) return true;   // 対象はあるが値は変わらない（上限・下限）＝処理済み扱い・履歴なし
  snapshot();
  as.forEach(mut);
  _flatDirty=true; flushFlatEdits();
  as.forEach(a=>{ extendClipForArc(a); refreshMesh(a); });
  metaDirty=true;
  if(msg) stat(msg);
  refreshArcPanel();
  return true;
}
function refreshArcPanel(){}   // 上部バーのアーク設定群は撤去済み（調整=選択箱上のarcEditSlideパネル＋ホイールに集約。チェーンと同じ流儀）
function tweakSelChains(mut, msg){
  const cs=selChains(); if(!cs.length) return false;
  if(!tweakChanges(cs,mut)) return true;
  snapshot();
  cs.forEach(mut);
  _flatDirty=true; flushFlatEdits();
  cs.forEach(c=>refreshMesh(c));
  metaDirty=true;
  if(msg) stat(msg);
  refreshChainPanel();
  updateChainOverlay();
  return true;
}
function refreshChainPanel(){}   // 上部バーのチェーン設定群は撤去済み（調整=選択箱上のスライダー＋ホイールに集約）

// タイムライン末尾拍: 曲(ovBeats)＋クリップ/ノーツ/ライトの最遠端。曲が無くてもNLEの内容で「曲末へ」が効く
function timelineEndBeat(){
  let end=ovBeats||0;
  for(const s of sections) end=Math.max(end,(s.beat||0)+(s.len||0));
  for(const n of notes) end=Math.max(end,n.beat||0);
  for(const e of lightEvents) end=Math.max(end,e.beat||0);
  return end;
}

// ==== ChroMapper モード（2026-12-17・docs/開発メモ/ChroMapperモード.md） ====
// 割り当て・早見表＝js/input/cm-keys.js、入力の割り振り＝js/input/cm-input.js、計算＝js/input/ のほかのモジュール。ここは譜面・カメラ・再生を変える中身だけで、
// 今ある決まり（ロック・単独編集・リンクの子・アークのつながり・履歴・beatTidy・クリップを広げる）を、NLM オリジナルモードと同じ関数で通す
// （delTool・cmInput・hitMuted は上の方の関数から先に参照されるので var）
var delTool=false, hitMuted=false, cmInput=null;
/** 消す道具の入/切（入れている間は、左クリックがマウスの下の物を消す。ブラシ・向き・動作を選ぶとやめる） */
function setDelTool(on){ on=!!on; if(!!delTool===on) return; delTool=on;
  mainEl.classList.toggle('delTool',on); hoverBox.material.color.setHex(on?0xff4455:0xffd82d);
  stat(on?t('msg.cmDelOn','消す道具: 左クリックで消します'):t('msg.cmDelOff','消す道具をやめました')); }
/** マウスの下の物（NOTES＝ノーツ系・LIGHTING＝ライト）。触れない物（単独編集の他のレーン・リンクの子）の上なら帯を出して undefined・何も無ければ null */
function cmTarget(e){
  if(lightMode){ setPtr(e); refreshLightHover(); const ev=lightUnder(null)||hoverLightEvent(); if(ev) return ev;
    const k=linkKidLightUnder(e); if(k){ linkBandKid(linkKidAt('l',k._tr,k.beat)); return undefined; } return null; }
  const o=objUnder(e); if(o) return o;
  return editOnlyClickOther(e)||linkClickKid(e)?undefined:null; }
let cmAnchor=null;   // 最後に Shift+クリックした物（「間を全部選ぶ」の片方の端）
/** 左・右ボタンを押した時の、ChroMapper モードだけの操作。true＝ここで済んだ（素の左クリック・Shift+左は NLM と同じ道へ） */
function cmMainDown(e){
  const m=(e.ctrlKey||e.metaKey?'c':'')+(e.altKey?'a':'')+(e.shiftKey?'s':'');
  if(box&&box.sticky){ if(e.button===0) box.sticky=box.ctrl=false; else { box=null; selrect.style.display='none'; } return true; }   // Ctrl+クリックで始めた範囲選択: 次の左クリックで決める・右でやめる
  if(e.button===2){ e.preventDefault();   // 右ボタンは消さない＝飛ぶカメラ（Alt を押して物の上なら、その物の時間の移動）
    if(wallStage){ cancelWallStage(); return true; }
    if(m==='a'){ const o=cmTarget(e); if(o===undefined) return true; if(o){ cmDragStart(e,o,2); return true; } }
    cmInput.startFly(e); return true; }
  if(e.button!==0||wallStage) return false;   // 段階式の壁を作っている間の左クリックは、いつも次の段階へ
  if(m==='as'){ const o=cmTarget(e); if(o){ if(playing) pause(); seekEase(lightMode?o.beat:headBeat(o)); } return true; }
  if(m==='a'){ const o=cmTarget(e); if(o) cmDragStart(e,o,1); return true; }
  if(m==='cs'){ const o=cmTarget(e); if(o) cmSelectBetween(o); return true; }
  if(m==='c'){ const p=mainPos(e); box={x0:p.x,y0:p.y,add:true,ctrl:true,...(lightMode?{light:true}:{})}; return true; }
  if(m&&m!=='s') return true;
  if(!m&&delTool){ setPtr(e); if(raycaster.intersectObject(numStrip)[0]) return false; cmDeleteAt(e); return true; }   // 拍番号の帯は今までどおり（再生位置）
  return false; }
/** Ctrl+Shift+クリック: 前に選んだ物と、押した物の間の時間にある物を全部選ぶ */
function cmSelectBetween(o){
  const S=lightMode?lightSelection:selection, B=x=>lightMode?x.beat:headBeat(x);
  const near=S.has(cmAnchor)?cmAnchor:[...S].sort((a,b)=>Math.abs(B(a)-B(o))-Math.abs(B(b)-B(o)))[0]||o;
  const lo=Math.min(B(near),B(o))-1e-4, hi=Math.max(B(near),B(o))+1e-4;
  const all=lightMode?lightEvents.filter(v=>!lightHiddenEv(v)&&layerVisible('l',v._tr||0)&&!objLockedL(v))
    :[...notes,...bombs,...walls,...arcs,...chains].filter(x=>layerVisible('n',x._tr||0)&&!objLockedN(x));
  for(const x of all) if(B(x)>=lo&&B(x)<=hi) S.add(x);
  cmAnchor=o; if(lightMode) gizmoMode=S.size?'move':null; else syncGizmoForSelection();
  stat(tf('msg.cmBetween','間を選択: 計{total}',{total:S.size})); }
/** マウスの下の物を 1 つ消す（Shift+中クリック・消す道具） */
function cmDeleteAt(e){ const o=cmTarget(e); if(!o) return;
  snapshot();
  if(lightMode){ lightEvents=lightEvents.filter(v=>v!==o); lightSelection.delete(o); } else removeObj(o);
  metaDirty=true; stat(tf('msg.deleted','削除しました')); }
/** ライトの色の反転（赤⇄青）。自由色（Chroma）は、左右のノーツの色の時だけ入れ替える → 変わったか（白・消灯・ほかの自由色は変えない） */
function cmFlipLight(ev){ const k=laneKind(ev.et);
  if(k==='boost'){ ev.i=ev.i?0:1; return true; }
  const ni=k==='color'?lightFlipI(ev.i):null; if(ni==null) return false;
  const c=getLightChroma(ev);
  if(c){ const same=h=>hexToRgb01(h).every((v,i)=>Math.abs(v-c[i])<0.004), to=same(cRED)?cBLUE:same(cBLUE)?cRED:null;
    if(!to&&chromaMode) return false; if(to) setLightChroma(ev,hexToRgb01(to)); }
  ev.i=ni; return true; }
/** 中クリック: 色の反転（ノーツ・アーク・チェーン・ライト） */
function cmInvertAt(e){ const o=cmTarget(e); if(!o) return;
  if(lightMode){ const pre=dumpDomain('light'); if(!cmFlipLight(o)){ stat(t('msg.cmNoFlip','この物の色は反転できません')); return; } pushHist('light',pre); }
  else { if(o.c==null){ stat(t('msg.cmNoFlip','この物の色は反転できません')); return; }
    snapshot(); o.c=o.c===0?1:0; refreshMesh(o); recolorLinkedSliders(o); cmSwingLater(o); }
  _flatDirty=true; metaDirty=true; stat(t('msg.cmFlipped','色を反転しました')); }
/** 続けて変える操作（ホイール・Alt+向きのキー）の履歴: 同じ物を 0.5 秒以内に続けて変えた分は Undo 1 回（Alt+ホイールの回転と共通） */
function cmTweakHist(o){ const now=performance.now(); if(now-lastRotTime>500||lastRotTarget!==o) snapshot(); lastRotTime=now; lastRotTarget=o; }
let _cmSwingT=null; const _cmSwing=new Set();
/** 同じ向きの警告は、続けて変え終わってから見る（回している途中の向きで鳴らさない） */
function cmSwingLater(o){ if(!o||o.kind!=='note') return; _cmSwing.add(o); clearTimeout(_cmSwingT);
  _cmSwingT=setTimeout(()=>{ const l=[..._cmSwing].filter(n=>notes.includes(n)); _cmSwing.clear(); swingWarnRecheck(); swingWarnCheckPlaced(l); },600); }
/** 物 o を mut で変える（変わらない時は何もしない＝履歴も積まない）→ 変わったか */
function cmTweak(o,mut){ if(!tweakChanges([o],mut)) return false;
  cmTweakHist(o); mut(o); _flatDirty=true; metaDirty=true; refreshMesh(o);
  if(o.kind==='note'){ redirLinkedSliders(o); cmSwingLater(o); } else if(o.kind==='wall') extendClipsForObjects([o]);
  if(selection.has(o)) updateChainOverlay();
  return true; }

// ---- 向き・ブラシ・分割 ----
function cmDirBrush(d){ setDelTool(false); brush.d=d; if(d!==8) brushArrowD=d; refreshPal(); if(placeMode) refreshGhost();
  stat(tf('msg.brushDir','ブラシ向き: {dir}',{dir:DIRICON[d]})); }
let _cmDirObj=null;   // Alt+向きのキーで最後に変えた物（同時押しの続きは同じ物にだけ効かせる）
/** Alt+向きのキー: マウスの下のノーツ（チェーンは頭）の向きをその場で変える */
function cmDirHover(d,cont){ const o=cont?_cmDirObj:hoverPane==='main'?objUnder():null; _cmDirObj=null;
  if(!o||!(o.kind==='note'||(o.kind==='chain'&&d!==8))||!arrOf(o.kind).includes(o)) return;
  _cmDirObj=o; if(cmTweak(o,x=>{ x.d=d; })) stat(tf('msg.rotate','回転: {dir}{mult}',{dir:DIRICON[d],mult:''})); }
function cmBrush(kind){ setDelTool(false); if(wallStage&&kind!=='wall') cancelWallStage(); if(!placeMode) setPlaceMode(true);
  if(kind==='bomb'||kind==='wall'){ setBrushType(kind); return; }
  setBrushType('note'); const c=kind==='red'?0:1; if(brush.c!==c){ setColor(c,false); autoFlipColor(); } }
/** ライトのブラシの色（i=0 赤・1 青・2 白・-1 赤⇄青）。置いてあるライトは変えない（NLM オリジナルモードの 1〜3 は、選択中・マウスの下のライトも変える） */
function cmLightColor(i){ if(i<0) i=lightBrush.base===4?1:0;
  setLightColor([4,0,8][i]);
  if(chromaMode){ const hex=lightChromaSeq()[i]; _lightPalIdx=i; lightBrush._lastChromaHex=lightBrush.chroma=hex; updateChromaUI(); }
  refreshLightHover(); stat(tf('msg.lightColorSet','ライト色: {c}{n}',{c:[t('ld.c1','①(赤)'),t('ld.c2','②(青)'),t('word.white','白')][i],n:''})); }
function cmSnapSwap(){ cmSnap.i=cmSnap.i?0:1; setSnap(1/(cmSnap.i?cmSnap.b:cmSnap.a)); }

// ---- 選んだ物の反転・移動 ----
/** kind: 'lr'＝左右反転（位置・向き・色）・'color'＝色だけ・'time'＝時間の反転 */
function cmFlip(kind){
  if(pasteFollow||lightMove||handleDrag||wallStage) return;
  const word={lr:t('msg.cmFlipLr','左右反転'),color:t('msg.cmFlipColor','色を反転'),time:t('msg.cmFlipTime','時間を反転')}[kind];
  const none=()=>stat(t('msg.cmNeedSel','選択してから（Shift+クリックで選びます）'));
  if(lightMode){ const sel=[...lightSelection].filter(v=>!objLockedL(v)); if(!sel.length) return none();
    if(kind==='time'){ const r=[Math.min(...sel.map(v=>v.beat)),Math.max(...sel.map(v=>v.beat))];
      const bad=sel.find(v=>linkMoveBlocked('l',v._tr||0,r[0],r[1])); if(bad) return linkBandKid(linkKidsCur().find(s=>secLk(s)==='l'&&(s.track||0)===(bad._tr||0)));
      snapshot(); for(const v of sel){ const sec=clipSectionAt('l',v._tr,v.beat); v.beat=beatTidy(r[0]+r[1]-v.beat); if(sec&&!clipSectionAt('l',v._tr,v.beat)) extendClipToFit(sec,v.beat,v.beat); }
      lightEvents.sort((a,b)=>a.beat-b.beat); }
    else { snapshot(); for(const v of sel){ if(kind==='lr') v.et=MIR_ET[v.et]??v.et; if(laneKind(v.et)==='color') cmFlipLight(v); } }
    _flatDirty=true; metaDirty=true; stat(word+' ×'+sel.length); return; }
  const base=movables(); if(!base.length) return none();
  const plan=kind==='color'?{extra:[],links:[]}:arcLinkPlan(base);   // 選んだアークの端のノーツは連れていく・選んだノーツにつながったアークは付いてくる
  const all=[...base,...plan.extra,...plan.links.filter(l=>l.h&&l.t).map(l=>l.a)], ends=plan.links.filter(l=>!(l.h&&l.t));
  let home=null;
  if(kind==='time'){ const r=rangeOf(all), bad=all.find(o=>linkMoveBlocked('n',o._tr,r[0],r[1]));   // 範囲の中にリンクの子がある＝子の中へ入ってしまう
    if(bad) return linkBandKid(linkKidsCur().find(s=>secLk(s)==='n'&&(s.track||0)===(bad._tr||0)));
    home=new Map(all.map(o=>[o,clipSectionAt('n',o._tr,headBeat(o))]));
    snapshot(); const ps=all.map(o=>timeFlipPatch(o,r,beatTidy)); all.forEach((o,i)=>Object.assign(o,ps[i])); }
  else { snapshot(); for(const o of all) Object.assign(o,mirrorPatch(o,{pos:kind==='lr',color:true})); }
  for(const l of ends){ const a=l.a, n=l.h||l.t;   // 片方の端だけつながったアーク: 端が付いていく（時間で頭と尾が逆になる時は付いていかない）
    if(l.h&&n.beat<=a.tb+1e-6){ a.b=n.beat; a.x=n.x; a.y=n.y; } else if(l.t&&n.beat>=a.b-1e-6){ a.tb=n.beat; a.tx=n.x; a.ty=n.y; } }
  for(const o of all){ if(o.kind==='note'){ recolorLinkedSliders(o); redirLinkedSliders(o); cmSwingLater(o); } refreshShown(o); }
  for(const l of ends) refreshShown(l.a);
  _flatDirty=true; metaDirty=true;
  if(home){ for(const o of all) if(clipSectionAt('n',o._tr,headBeat(o))) home.delete(o); extendClipsForObjects(all,home); }   // 新しい拍にクリップがあればそこ・無ければ元のクリップを広げる
  flushFlatEdits(); stat(word+' ×'+base.length); }
/** 選んだ物をキーで動かす: dx 列・dy 段・dt 刻み（今の分割） */
function cmMove(dx,dy,dt){
  if(pasteFollow||lightMove||handleDrag||wallStage) return;
  const sel=lightMode?[...lightSelection]:movables();
  if(!sel.length){ stat(t('msg.cmNeedSel','選択してから（Shift+クリックで選びます）')); return; }
  if(lightMode&&dx) return cmLightLane(dx);
  if(lightMode&&dy) return;
  if(!startHandleDrag({axis:'z',sign:1,dir:[0,0,1]},sel)) return;
  const m=lightMode?[0,0,moveHeldLights(dt*snap)]:moveHeld(dx,dy,dt*snap);
  endHandleDrag(); cmMoveStat(m); }
function cmMoveStat([x,y,b]){ const p=[]; if(x) p.push(tf('msg.moveCol','Δ列 {n}',{n:x})); if(y) p.push(tf('msg.moveRow','Δ段 {n}',{n:y}));
  if(b) p.push(tf('msg.moveBeat','Δ拍 {n}',{n:+b.toFixed(4)}));
  stat(p.length?tf('msg.move','移動: {delta}',{delta:p.join('・')}):t('msg.cmNoMove','これ以上は動かせません')); }
/** ライトを隣のレーンへ。種類（色・速度など）の同じレーンへだけ動かす（種類が変わると、色のライトが速度になってしまう） */
function cmLightLane(dx){ const sel=[...lightSelection].filter(v=>!objLockedL(v)), N=visLaneN();
  const to=sel.map(v=>{ const k=laneKind(v.et); let i=(laneIdxByType[v.et]??-9)+dx; while(i>=0&&i<N&&laneKind(LIGHT_LANES[i].t)!==k) i+=dx; return i; });
  if(!sel.length||to.some(i=>i<0||i>=N)){ cmMoveStat([0,0,0]); return; }
  snapshot(); sel.forEach((v,i)=>{ v.et=LIGHT_LANES[to[i]].t; }); _flatDirty=true; metaDirty=true; cmMoveStat([dx,0,0]); }

// ---- Alt+ドラッグ（左＝マスと時間・右＝時間だけ） ----
// 左: マウスが「物のある拍の枠」の中＝マス、枠の外の床の上＝その床の時間（横は列）。右: つかんだ所から床の上を動いた分だけ時間。引きながらホイール＝時間 1 刻み
function cmFloorBeat(){ return raycaster.ray.intersectPlane(floorPlane,_fv)&&Math.abs(_fv.z)<=24*ZPB?viewBeat()+_fv.z/ZPB:null; }
function cmFrameCell(z){ _noteGP.constant=-z; if(!raycaster.ray.intersectPlane(_noteGP,_gv)) return null;
  const x=1.5-(_gv.x-NOTE_DX)/LANE, y=(_gv.y-BASE_Y)/LAYER;
  return x>=-0.5&&x<=3.5&&y>=-0.5&&y<=2.5?{x:Math.max(0,Math.min(3,Math.round(x))),y:Math.max(0,Math.min(2,Math.round(y)))}:null; }
function cmDragStart(e,o,btn){ setPtr(e);
  const sel=lightMode?lightSelection:selection, objs=sel.has(o)?(lightMode?[...sel]:movables()):[o];   // 選んである物をつかんだら、選んだ物を全部
  if(!startHandleDrag({axis:'z',sign:1,dir:[0,0,1]},objs)) return;
  const b0=lightMode?o.beat:headBeat(o), c=lightMode?null:cmFrameCell((b0-viewBeat())*ZPB);
  handleDrag.free={btn,b0,fb:cmFloorBeat(),gx:c?c.x:o.x,gy:c?c.y:o.y,wheel:0}; }
function cmDragApply(){ const f=handleDrag.free; let dx=0, dy=0, db=0;
  raycaster.setFromCamera(pointer,camera);
  const b=cmFloorBeat(), c=f.btn===1&&!handleDrag.light?cmFrameCell((f.b0-viewBeat())*ZPB):null;
  if(c){ dx=c.x-f.gx; dy=c.y-f.gy; }
  else if(b!=null){
    if(f.btn===1&&!handleDrag.light){ db=snapV(Math.max(0,b))-f.b0; const x=Math.round(1.5-(_fv.x-NOTE_DX)/LANE); if(x>=0&&x<=3) dx=x-f.gx; }
    else if(f.fb!=null&&Math.abs(b-f.fb)>=snap/2) db=snapV(Math.max(0,f.b0+b-f.fb))-f.b0; }
  db+=f.wheel*snap;
  cmMoveStat(handleDrag.light?[0,0,moveHeldLights(db)]:moveHeld(dx,dy,db)); }

// ---- ホイール（3D の上） ----
/** true＝ここで済んだ。false＝素のホイール（拍送り）へ */
function cmWheel(e){
  const d=e.deltaY!==0?e.deltaY:e.deltaX, up=d<0, c=e.ctrlKey||e.metaKey, a=e.altKey, s=e.shiftKey;   // Shift を押していると横のホイールとして届く
  const ev={clientX:e.clientX,clientY:e.clientY,deltaY:d,preventDefault(){}}, scrub=()=>{ tlScrub(ev,invert3DScroll); return true; };
  if(handleDrag&&handleDrag.free){ handleDrag.free.wheel+=up?1:-1; cmDragApply(); return true; }
  if(cmInput.flying()||(e.buttons&2)){ wheelZoom(ev); return true; }   // 右ボタンを押しながら＝ズーム
  if(c&&!a){ const n=snapN(), v=s?snapStep(n,up):snapDouble(n,up); setSnap(1/v); return true; }   // 分割: 奥へ回す＝細かく
  if(c) return true;
  if(!a&&!s) return false;
  if(lightMode){ if(!a) return scrub();
    setPtr(e); refreshLightHover(); const L=lightUnder(null)||hoverLightEvent(), st=(up?1:-1)*(s?1:10);
    if(!L){ lightBrush.f=Math.max(0,Math.min(2,Math.round(lightBrush.f*100+st)/100)); refreshLightHover(); stat(tf('msg.brushIntensity','ブラシ強さ: {v}',{v:Math.round(lightBrush.f*100)})); return true; }
    const k=laneKind(L.et); if(k==='speed'){ cmTweakHist(L); L.i=Math.max(0,Math.min(50,L.i+(up?1:-1))); stat(tf('msg.laserSpeed','レーザー速度: {v}',{v:L.i})); }
    else if(k==='color'&&L.i>0){ cmTweakHist(L); L.f=Math.max(0,Math.min(2,Math.round((L.f??1)*100+st)/100)); stat(tf('msg.lightIntensity','ライト強さ: {v}',{v:Math.round(L.f*100)})); }
    else return true;
    _flatDirty=true; metaDirty=true; return true; }
  const o=objUnder(e), sg=up?1:-1, r2=v=>Math.max(0.1,Math.min(10,Math.round(v*100)/100));
  if(!o){ if(!a) return scrub();
    if(!s){ brush.d=rotStepNoDot(brush.d,-sg); brushArrowD=brush.d; refreshPal(); if(placeMode) refreshGhost(); stat(tf('msg.brushDir','ブラシ向き: {dir}',{dir:DIRICON[brush.d]})); }
    return true; }
  if(o.kind==='arc'){
    if(a&&s){ if(cmTweak(o,x=>{ x.m=((x.m??0)+sg+3)%3; })) stat(tf('msg.arcWrap','巻き方向: {m}',{m:WRAP_LABELS()[o.m??0]})); }
    else if(a){ if(cmTweak(o,x=>{ x.mu=r2((x.mu??1)+sg*0.1); })) stat(tf('msg.arcMu','アーク頭曲率={v}',{v:o.mu})); }
    else if(cmTweak(o,x=>{ x.tmu=r2((x.tmu??1)+sg*0.1); })) stat(tf('msg.arcTmu','アーク尾曲率={v}',{v:o.tmu}));
    return true; }
  if(o.kind==='chain'){
    if(a&&s) return true;
    if(a){ if(cmTweak(o,x=>{ x.sc=Math.max(2,Math.min(50,(x.sc??5)+sg)); })) stat(tf('msg.chainSc','チェーン 分割数 sc={v}',{v:o.sc})); }
    else if(cmTweak(o,x=>{ x.s=Math.max(0.1,Math.min(2,Math.round(((x.s??1)+sg*0.1)*100)/100)); })) stat(tf('msg.chainSquish','チェーン詰め={v}',{v:o.s}));
    return true; }
  if(o.kind==='wall'){
    if(a&&!s){ if(cmTweak(o,x=>{ x.dur=beatTidy(Math.max(WALL_MIN_DUR,snapV(x.dur+sg*snap))); })) stat(tf('msg.cmWallDur','壁の長さ: {v} 拍',{v:+o.dur.toFixed(3)})); }
    else { const p=wallEdgePatch(o,a?'bottom':'top',sg); if(p&&cmTweak(o,x=>{ Object.assign(x,p); })) stat(tf('msg.cmWallRows','壁: 段 {a}〜{b}',{a:o.y+1,b:o.y+o.h})); }
    return true; }
  if(!a) return scrub();
  if(o.kind!=='note') return true;
  if(!s){ if(cmTweak(o,x=>{ x.d=rotStepNoDot(x.d,-sg); })) stat(tf('msg.rotate','回転: {dir}{mult}',{dir:DIRICON[o.d],mult:''})); return true; }
  if(!diffV3){ stat(t('msg.cmNoAngle','この難易度（v2 形式）では、角度の微調整は使えません')); return true; }
  const a1=((((o.raw&&+o.raw.a)||0)+sg*5+540)%360)-180;   // 角度の微調整（.dat の a・＋＝反時計回り）。raw はほかの物と共有していることがあるので作り直す
  cmTweakHist(o); o.raw={...(o.raw||{}),a:a1}; _flatDirty=true; metaDirty=true; refreshMesh(o); stat(tf('msg.cmAngle','角度の微調整: {v}°',{v:a1}));
  return true; }

// ---- 飛ぶカメラ・覚えた視点 ----
let _flyA=null;
function cmCamAim(){ const p=camera.position.toArray(), d=flyDir(_flyA), s=flyDist(p,d); controls.target.set(p[0]+d[0]*s,p[1]+d[1]*s,p[2]+d[2]*s); controls.update(); }
function cmFlyStart(){ camFree=true; _flyA=flyAngles(controls.target.clone().sub(camera.position).normalize().toArray()); ghost.visible=false; }
function cmFlyTurn(dx,dy){ _flyA=flyTurn(_flyA,dx,dy,camRotSpeed); cmCamAim(); }
function cmFlyMove(keys,dt){ const v=flyMove(_flyA,keys,dt,camPanSpeed); if(!v) return; const L=camLimits().p;
  ['x','y','z'].forEach((k,i)=>{ camera.position[k]=Math.max(L[k][0],Math.min(L[k][1],camera.position[k]+v[i])); }); cmCamAim(); }
const cmHeadZ=()=>(cur-viewBeat())*ZPB;   // 視点は再生ヘッドからの位置で覚える
let camMem=parseCamMem(null);
function cmCamStore(i){ const z=cmHeadZ(), r=v=>v.toArray().map((n,k)=>Math.round((n-(k===2?z:0))*1e4)/1e4);
  camMem[i]={pos:r(camera.position),tgt:r(controls.target)}; opSet('camMem',JSON.stringify({s:camMem}));
  stat(tf('msg.cmCamStored','視点 {n} を覚えました',{n:i+1})); }
function cmCamRecall(i){ const m=camMem[i], z=cmHeadZ(); if(!m){ stat(tf('msg.cmCamNone','視点 {n} はまだ覚えていません（Ctrl を押しながら押すと覚えます）',{n:i+1})); return; }
  camera.position.set(m.pos[0],m.pos[1],m.pos[2]+z); controls.target.set(m.tgt[0],m.tgt[1],m.tgt[2]+z); camFree=true; controls.update();
  stat(tf('msg.cmCamRecall','視点 {n}',{n:i+1})); }
function cmCamReset(){ if(camMode==='place') flyPlaceCam(); else flyEditCam(); stat(t('msg.cmCamReset','視点を定位置へ戻しました')); }

// ---- 入力とつなぐ ----
const opDialogs=installOpDialogs({t,tf,mode:()=>opMode,set:m=>setOpMode(m),asked:()=>localStorage.getItem(OP_KEY)!=null,
  firstRun:async()=>!!(await (await fetch('__update/status',{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:'{}'})).json()).firstRun});
cmInput=installCmInput({on:()=>opMode==='cm',cv,hit,binds:effBinds,keyOf,pane:()=>hoverPane,light:()=>lightMode,playing:()=>playing,pieOpen:()=>pieOpen,
  dialogOpen:()=>!!document.querySelector('#dirtyDlgBg,#busyDlgBg,#updDlgBg')||settingsOpen(),
  dirBrush:cmDirBrush,dirHover:cmDirHover,brush:cmBrush,delTool:()=>delTool,setDelTool,
  lightBehav:commitLightPie,lightColor:cmLightColor,lightMul:x=>{ lightMul=x; refreshLightHover(); },
  snapSwap:cmSnapSwap,snapPie:()=>{ if(!pieOpen) openPie(snapPieDefs,snap,setSnap,','); },
  flip:cmFlip,move:cmMove,pasteOver:()=>pasteSel3D(true),diff:switchDiffByIndex,
  goBeat:async()=>{ if(playing) pause(); const b=await opDialogs.askBeat(cur); if(b!=null) seekEase(beatTidy(b)); },
  play:()=>{ const was=playing, b=curAnim?curAnim.to:cur; playToggle(); return !was&&playing?b:null; },
  playCancel:b=>{ pause(); curAnim=null; cur=b; offset=beatToTimeTM(cur); tlFollow(cur); },
  mute:w=>{ if(w==='metro'){ document.getElementById('vmMetroBtn')?.click(); return; }
    hitMuted=!hitMuted; applyVolumes(); stat(hitMuted?t('msg.cmHitOff','ノーツの音: 消す'):t('msg.cmHitOn','ノーツの音: 鳴らす')); },
  camReset:cmCamReset,camRecall:cmCamRecall,camStore:cmCamStore,flyStart:cmFlyStart,flyTurn:cmFlyTurn,flyMove:cmFlyMove,
  midClick:(e,shift)=>{ if(pieOpen||wallStage||box) return; if(shift) cmDeleteAt(e); else cmInvertAt(e); }});
let _snapNlm=null;   // NLM オリジナルモードで使っていた分割（切り替えて戻した時に元どおり。保存はしない）
/** 今のモードの設定を読み直して、画面をそろえる（切り替えた時・起動の時） */
function applyOpMode(){
  loadKeymap(); autoFlipOn=loadAutoFlip(); _af.d=null; _af.at=null;
  zoomAt=viewSetting('zoomAt',['mouse','head']); { const el=document.getElementById('zoomAtSel'); if(el) el.value=zoomAt; }
  camMem=parseCamMem(opGet('camMem'));
  if(opMode==='cm'){ cmSnap=parseSnap(opGet('snap')); setSnap(1/(cmSnap.i?cmSnap.b:cmSnap.a)); } else if(_snapNlm!=null) setSnap(_snapNlm);
  syncBindUI(); opDialogs.syncPrefs(); try{ renderKeyEditor(); }catch(_){}
}
/** 操作のモードを切り替える（すぐ効く）。入口は環境設定の行と、起動の時の画面だけ */
function setOpMode(m){ m=normOpMode(m); try{ localStorage.setItem(OP_KEY,m); }catch(_){}
  if(m===opMode){ opDialogs.syncPrefs(); return; }
  cmInput.reset(); cancelTransientDrags(); if(pieOpen) closePie(false); if(wallStage) cancelWallStage(); setDelTool(false); _keyCapture=null;
  if(pasteFollow) confirmPasteFollow();
  lightMove=null; hitMuted=false; applyVolumes();
  if(opMode==='nlm') _snapNlm=snap;
  opMode=m; applyOpMode();
  if(m==='nlm'&&camFree) cmCamReset();   // 飛んだ先の視点は NLM の可動範囲の外のことがある＝定位置へ戻す
  refreshHoverVisuals();
  stat(tf('msg.opMode','操作モード: {mode}',{mode:opDialogs.name(m)})); }

// ---- keys ----
// 画面上ではブラウザのショートカットを抑止（リロード/保存/印刷/検索/ブックマーク/ダウンロード/ソース表示/Ctrl+数字のタブ切替）。exe化までの暫定。
// ※Ctrl+T(新規タブ)/Ctrl+N/Ctrl+W はブラウザ予約で、webページからは preventDefault できない（Chrome仕様）＝抑止不可。
addEventListener('keydown', e=>{
  if(!(e.ctrlKey||e.metaKey)||e.altKey) return;
  const tag=(e.target&&e.target.tagName)||''; if(/^(INPUT|TEXTAREA|SELECT)$/.test(tag)) return;   // 入力欄はコピペ等を通す
  const k=(e.key||'').toLowerCase();
  if('rspdfgjou'.includes(k)||/^[0-9]$/.test(k)) e.preventDefault();   // アプリ側の処理(伝播)は止めない＝ブラウザ既定動作のみ抑止
}, true);
addEventListener('keydown', e=>{
  if(settingsOpen()){ settingsKey(e); return; }   // 環境設定を開いている間は、裏の譜面へのショートカットを動かさない（Esc で閉じる・再生中の停止だけ）
  if(e.target&&/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName||'')){   // フォーム入力中はショートカット無効
    if(e.key==='Escape'||e.key==='Tab') e.target.blur();
    if(e.key==='Tab') e.preventDefault();
    return; }
  if(e.key==='Tab') closeFloatUI();   // Tabのモード切替時、浮いているメニュー/カラーピッカーを閉じる（どの分岐でも）
  // ---- タイムライン再生系（全画面共通・どのペインにマウスがあっても効く） ----
  if(hdGrab&&hit(e,'play')){ e.preventDefault();   // 目盛りをつかんでいる間は、離した後に再生するかを切り替える（ここで鳴らすと、動かした時に音と位置がずれる）
    if(!e.repeat){ hdGrab.resume=!hdGrab.resume; stat(hdGrab.resume?t('msg.grabPlay','離すと、その位置から再生します'):t('msg.grabStop','離しても止めたままにします')); } return; }
  if(cmInput&&cmInput.keydown(e)) return;   // ChroMapper モードだけの操作（js/input/cm-input.js。NLM オリジナルモードでは何もしない）
  if(hit(e,'play')){ e.preventDefault(); playToggle(); return; }   // Phase2: 実効バインドで判定（再割当対応）
  { const _mp=hit(e,'markerPrev'), _mn=hit(e,'markerNext'); if(_mp||_mn){ e.preventDefault(); if(!e.repeat) jumpMarker(_mp?-1:1); return; } }   // 前/次のマーカーへ（全画面共通）
  if(lightMode&&hoverPane==='main'){ const ci=[1,2,3].find(i=>hit(e,'lightCol'+i));   // LIGHTINGの3D上: 色を選ぶ（既定1/2/3）
    if(ci){ e.preventDefault(); if(!e.repeat) pickLightColor(ci-1); return; } }
  if(/^[1-5]$/.test(e.key)&&!e.ctrlKey&&!e.altKey&&!e.shiftKey&&!(lightMode&&hoverPane==='main')){   // 1〜5=難易度切替（LIGHTINGの3D上では数字で難易度を変えない＝1〜3は色を選ぶ・4/5は何もしない）
    if(!e.repeat) switchDiffByIndex(+e.key-1); return; }
  { const _js=hit(e,'jumpStart'), _je=hit(e,'jumpEnd'), _fp=hit(e,'framePrev'), _fn=hit(e,'frameNext');
    const _ease4=(e.ctrlKey&&e.shiftKey&&(e.key==='ArrowLeft'||e.key==='ArrowRight'));   // 未登録=Shift+Ctrl+←/→=4拍イージング
    if(_js||_je||_fp||_fn||_ease4){ e.preventDefault(); if(playing&&(_fp||_fn||_je)) pause();   // 先頭へ・4拍は再生を続ける（seekEase の keep）。1コマ送りと曲末は止める
      if(_ease4){ const dir=e.key==='ArrowRight'?1:-1; seekEase(Math.max(0,cur+dir*4),0,true); return; }   // Shift+Ctrl+←/→=4拍・イージング
      if(_js||_je){ const dir=_je?1:-1; const tgt=dir<0?0:timelineEndBeat();                        // スタート/末尾へ（曲無しでもNLEクリップ末尾へ・窓もスクロール）
        if(!e.repeat&&(dir<0||tgt>0)){ seekEase(tgt,0,dir<0); tlViewB0=null; tlB0=Math.max(0,tgt-tlSpan*0.5); } return; }
      const dir=_fn?1:-1; cur=Math.max(0,snapV(cur+dir*snap)); offset=beatToTimeTM(cur); tlFollow(cur); return; }        // 素の←/→=スナップ幅・即時（2Dの窓も追従）
  }
  // F=色の巡回/反転は「ブラシの色」を変える操作＝どのペインにマウスがあっても効かせる（全画面共通）。
  // 下のNODE分岐より前に置く＝NLE/INFO上にマウスがあると効かなかった（ヘルバ様報告「Fがちょこちょこ効かない」2026-07-18）。
  // マウス下オブジェクトへの適用は3Dビューにマウスがある時だけ＝NLE上では常にブラシ色のみを変える
  if(lightMode&&hit(e,'lightCycle')){ if(!e.repeat){ if(chromaMode) cycleLightChroma(); else cycleLightBase(); } return; }
  if(!lightMode&&hit(e,'noteFlip')){ if(!e.repeat){
      const o=objUnder();   // NLE上等マウス位置が無い/拾えない時はnull（objUnderは直近のpointer位置で判定）
      // カーソル直下が選択中のノーツ/アーク/チェーンの時だけ選択全体の色を反転＝回転(Alt+ホイール)と同じ統一ルール（ヘルバ様指定 2026-09-22）。
      // それ以外（空き地・未選択・色を持たないオブジェクト・配置モード中の巻き込み）は従来通りブラシ色だけを反転
      const targets = (opMode!=='cm'&&o&&o.c!=null&&(o.kind==='note'||o.kind==='arc'||o.kind==='chain')&&selection.has(o))   // ChroMapper モードはいつもブラシ（物の色の反転は中クリック）
        ? [...selection].filter(x=>x.c!=null&&(x.kind==='note'||x.kind==='arc'||x.kind==='chain')) : [];
      if(targets.length){ snapshot();
        targets.forEach(n=>{ n.c=(n.c===0?1:0); refreshMesh(n); if(n.kind==='note'){ recolorLinkedSliders(n); swingPending.add(n); } });
        brush.c=targets[targets.length-1].c; setColor(brush.c,false); brushMark('c');
        metaDirty=true;
        stat('ノーツの色を反転しました'+(targets.length>1?` ×${targets.length}`:'')); }
      else if(opMode!=='cm'&&o&&o.c==null) stat('F: このオブジェクトに色はありません');
      else { setDelTool(false); setColor(brush.c===0?1:0,false); autoFlipColor(); } } return; }   // ブラシの手を替えた＝その手の次の向き（置いたら向きを反転がオンの時）
  // 向きを±90°回す（Alt+ホイールの±45°と同じ対象＝カーソルの下が選択中のノーツなら選択中のノーツ全部・それ以外はブラシ。F・D と同じくどのペインでも効く）
  if(!lightMode){ const _r90L=hit(e,'noteRot90L'), _r90R=hit(e,'noteRot90R');
    if(_r90L||_r90R){ e.preventDefault(); if(!e.repeat) rotate90(_r90R?1:-1); return; } }
  if(!lightMode&&hit(e,'noteAutoFlip')){ e.preventDefault(); if(!e.repeat) setAutoFlip(!autoFlipOn); return; }   // 置いたら向きを反転（入/切）
  // D=ドットにする（Alt+ホイールの回転からドットを外したので、その代わりの入口・2026-10-01）。
  // 対象の決め方はFと同じ＝カーソル直下が選択中のノーツなら選択中のノーツ全部、それ以外はブラシ（ブラシはドット⇄直前の矢印を切替）
  if(!lightMode&&hit(e,'noteDot')){ if(!e.repeat){
      const o=objUnder();
      const targets = (o&&o.kind==='note'&&selection.has(o)) ? [...selection].filter(x=>x.kind==='note'&&x.d!==8) : [];
      if(targets.length){ snapshot();
        targets.forEach(n=>{ n.d=8; refreshMesh(n); redirLinkedSliders(n); });
        brush.d=8; refreshPal(); brushMark('d'); if(placeMode) refreshGhost();
        metaDirty=true; swingWarnRecheck();
        stat(t('msg.toDot','ドットにしました')+(targets.length>1?` ×${targets.length}`:'')); }
      else if(o&&o.kind==='note'&&selection.has(o)) stat(t('msg.alreadyDot','すでにドットです'));
      else { if(brush.d!==8){ brushArrowD=brush.d; brush.d=8; } else brush.d=brushArrowD;
        refreshPal(); if(placeMode) refreshGhost();
        stat(tf('msg.brushDir','ブラシ向き: {dir}',{dir:DIRICON[brush.d]})); } } return; }
  // 直前ノーツ表示の切替（どのペインでも効く・設定のチェックと連動）。
  // 旧版で他の操作をHへ割り当て済みの利用者の設定を壊さないよう、ユーザーが明示的に同じキーへ割り当てた操作があればそちらを優先
  if(!lightMode&&hit(e,'auxPrev')&&!ACTIONS.some(a=>a.id!=='auxPrev'&&effBinds(a.id).some(b=>sameBind(b,effBind('auxPrev'))))){
    if(!e.repeat) setAuxShow(!auxShow); return; }
  if(hoverPane==='node'){                                                 // NODEペイン専用キー（NOTES系はここで遮断）
    if(nodeColMode==='info'){                                             // INFOノード画面のキー（NLEのクリップ操作はここで遮断）
      { const _sa=hit(e,'saveAs'),_sv=hit(e,'save'); if(_sa||_sv){ e.preventDefault(); saveProject(_sa); return; } }
      if(hit(e,'open')){ e.preventDefault(); openProjectFile(); return; }
      { const _rd=hit(e,'redo'),_un=hit(e,'undo'); if(_rd||_un){ e.preventDefault(); _rd?redo():undo(); return; } }
      if(hit(e,'deselect')){ e.preventDefault(); if(!e.repeat&&_inSel.size){ selWatch('info'); _inSel=new Set(); infoSelApply(); stat(t('msg.deselect','選択解除')); } return; }   // A=選択解除
      if(hit(e,'jumpHead')){ e.preventDefault(); if(!e.repeat) infoCenterView(); return; }   // .=全ノードの中央へ
      if(hit(e,'copy')){ e.preventDefault(); if(!e.repeat){
        if(_inSel.size){   // コピー時点の中身を複製して保持（元ノードを消してもペースト可能・Undoのid再利用にも安全）
          _infoClip={items:[..._inSel].map(key=>{
            if(key.startsWith('out:')){ const o=infoGraph.outs[key.slice(4)];
              return o?{kind:'out',x:o.x,y:o.y,folderName:o.folderName||''}:null; }
            const n=infoGraph.nodes[key];
            return n?{kind:'src',t:n.t,x:n.x,y:n.y,data:structuredClone(n.data),cover:_coverHandles[key]||null}:null;
          }).filter(Boolean)};
          stat(tf('msg.nodeCopied','ノードをコピーしました ×{n}（Ctrl+Vで複製）',{n:_infoClip.items.length})); }
        else stat('コピーするノードを選択してください'); } return; }
      if(hit(e,'cut')){ e.preventDefault(); if(!e.repeat){   // カット（コピー＋削除・1操作扱い）
        if(_inSel.size){
          _infoClip={items:[..._inSel].map(key=>{
            if(key.startsWith('out:')){ const o=infoGraph.outs[key.slice(4)];
              return o?{kind:'out',x:o.x,y:o.y,folderName:o.folderName||''}:null; }
            const n=infoGraph.nodes[key];
            return n?{kind:'src',t:n.t,x:n.x,y:n.y,data:structuredClone(n.data),cover:_coverHandles[key]||null}:null;
          }).filter(Boolean)};
          const n2=_infoClip.items.length;
          const pre=dumpDomain('info'); const sup=_infoSnapSup; _infoSnapSup=true;
          for(const key of [..._inSel]){ if(key.startsWith('out:')) deleteOutNode(key.slice(4));
            else if(infoGraph.nodes[key]) deleteSrcNode(key); }
          _infoSnapSup=sup;
          if(dumpDomain('info')!==pre) pushHist('info',pre);
          stat(tf('msg.nodeCut','ノードをカット ×{n}（Ctrl+Vで貼り付け）',{n:n2})); }
        else stat('カットするノードを選択してください'); } return; }
      if(hit(e,'paste')){ e.preventDefault(); if(!e.repeat){
        if(_infoClip&&_infoClip.items&&_infoClip.items.length){
          const pre=dumpDomain('info'); const sup=_infoSnapSup; _infoSnapSup=true;   // 一括ペースト=1ステップ
          const ns=new Set();
          for(const it of _infoClip.items){
            if(it.kind==='out'){ const oid=addOutNode(it.x+50,it.y+50);
              infoGraph.outs[oid].folderName=it.folderName; ns.add('out:'+oid); }
            else { const id=addSrcNode(it.t,it.x+50,it.y+50);
              infoGraph.nodes[id].data=structuredClone(it.data);
              if(it.cover) _coverHandles[id]=it.cover; ns.add(id); } }
          _infoClip.items.forEach(it=>{ it.x+=50; it.y+=50; });   // 連続ペーストで重ならないよう次回分をずらす
          _infoSnapSup=sup;
          if(dumpDomain('info')!==pre) pushHist('info',pre);
          _inSel=ns; infoSelApply(); layoutInfoNodes(); }
        else stat('クリップボードが空です（ノードをCtrl+Cでコピーしてから）'); } return; }
      if((hit(e,'del')||(e.key==='Delete'&&!e.ctrlKey&&!e.altKey&&!e.metaKey))){ e.preventDefault(); if(!e.repeat&&_inSel.size){
        const pre=dumpDomain('info'); const sup=_infoSnapSup; _infoSnapSup=true;   // 一括削除=1ステップ（最後のoutが残る等、実変化なしなら積まない）
        for(const key of [..._inSel]){ if(key.startsWith('out:')) deleteOutNode(key.slice(4));
          else if(infoGraph.nodes[key]) deleteSrcNode(key); }
        _infoSnapSup=sup;
        if(dumpDomain('info')!==pre) pushHist('info',pre); } return; }
      if(e.key==='Tab'){ e.preventDefault(); if(!e.repeat) setNodeColMode('nle'); return; }
      return; }
    // NLE（レイヤー）画面の編集キー
    { const _sa=hit(e,'saveAs'),_sv=hit(e,'save'); if(_sa||_sv){ e.preventDefault(); saveProject(_sa); return; } }
    if(hit(e,'open')){ e.preventDefault(); openProjectFile(); return; }
    { const _rd=hit(e,'redo'),_un=hit(e,'undo'); if(_rd||_un){ e.preventDefault(); _rd?redo('node'):undo('node'); return; } }
    if(hit(e,'deselect')){ e.preventDefault(); if(!e.repeat&&(layerSel.size||musicSelSet.size)){   // A=選択解除（クリップ＋Music）。下の修飾キー遮断より前に置く＝Ctrl+A等へ再割当しても効く
      selWatch('node'); layerSel=new Set(); musicSelSet=new Set(); stat(t('msg.deselect','選択解除')); } return; }
    if(hit(e,'copy')){ e.preventDefault();   // クリップをコピー（現在の難易度のみ=箱は難易度別）
      const sel=sections.filter(x=>layerSel.has(x.id)&&x.kind!=='null');
      if(!sel.length){ stat('コピーするクリップを選択してください'); return; }
      const base=Math.min(...sel.map(s=>s.beat||0));
      layerClipboard={dk:(currentDiffName||'').toLowerCase(),   // コピー元の難易度とクリップの id（リンクして貼り付け・別の難易度への貼り付けで繋ぐ時に使う）
        items:sel.map(s=>({rel:beatTidy((s.beat||0)-base),track:s.track||0,lk:secLk(s),len:s.len||4,label:s.label,col:s.col,colHex:s.colHex||null,src:s.id,
          content:structuredClone(s.content||{})}))};
      stat(tf('msg.clipCopy','クリップをコピー ×{n}',{n:sel.length})); return; }
    if(hit(e,'cut')){ e.preventDefault();   // カット（コピー＋削除）
      const sel=sections.filter(x=>layerSel.has(x.id)&&x.kind!=='null');
      if(!sel.length){ stat('カットするクリップを選択してください'); return; }
      const base=Math.min(...sel.map(s=>s.beat||0)), tx=linkTxBegin();   // リンクの親をカットして次の親の画面でキャンセルした時は、クリップボードも前の物に戻す
      layerClipboard={dk:(currentDiffName||'').toLowerCase(),   // カットは元が消えるので、リンクして貼り付けはできない（コピー元が見つからない）
        items:sel.map(s=>({rel:beatTidy((s.beat||0)-base),track:s.track||0,lk:secLk(s),len:s.len||4,label:s.label,col:s.col,colHex:s.colHex||null,src:s.id,
          content:structuredClone(s.content||{})}))};
      const n2=sel.length;
      deleteLayerSel(tx);
      stat(tf('msg.clipCut','クリップをカット ×{n}（Ctrl+Vで貼り付け）',{n:n2})); return; }
    if(hit(e,'paste')){ e.preventDefault(); if(!e.repeat) startLayerPaste(); return; }   // ゴースト追従ペースト（マウスで位置決め→クリックで確定 / Esc取消）
    if(hit(e,'nleMerge')){ e.preventDefault(); if(!e.repeat){ musicSelSet.size>=2?mergeMusicSel():mergeLayerSel(); } return; }   // マージ。Musicセグメント選択中はそちらを結合
    if(hit(e,'markerAdd')){ e.preventDefault(); if(!e.repeat) addMarkerAt(tlHoverBeat??cur); return; }   // カーソル位置にマーカー挿入（NLE）
    if(hit(e,'nleLinkPaste')){ e.preventDefault(); if(!e.repeat) startLayerPaste(true); return; }   // リンクして貼り付け（既定 Ctrl+Shift+V）
    if(hit(e,'nleLink')){ e.preventDefault(); if(!e.repeat) linkSelected(); return; }   // 選んだクリップをリンク（既定 K）
    const mod=e.ctrlKey||e.altKey||e.metaKey||e.shiftKey;   // 決め打ちのキー（R・Delete・Esc・Tab）は素の時だけ。割り当てられる操作は hit が修飾キーも見る（以前はここで修飾キー付きを全部止めていて、修飾キーを付けた割り当てが下の操作で効かなかった・2026-12-17）
    if(hit(e,'nleLock')&&_ndMouseY>=LRULER){ if(!e.repeat){ const la=laneAtY(_ndMouseY); toggleLaneState('l',la.lk,la.gi); } return; }   // L=マウス下トラックをロック切替(on/off)
    if(hit(e,'nleMute')&&_ndMouseY>=LRULER){ if(!e.repeat){ const la=laneAtY(_ndMouseY); toggleLaneState('m',la.lk,la.gi); } return; }   // M=ミュート切替
    if(hit(e,'nleSolo')&&_ndMouseY>=LRULER){ if(!e.repeat){ const la=laneAtY(_ndMouseY); toggleLaneState('s',la.lk,la.gi); } return; }   // S=ソロ切替
    if(hit(e,'nleEditOnly')&&_ndMouseY>=LRULER){ if(!e.repeat){ const la=laneAtY(_ndMouseY); if(la.lk==='n') toggleEditOnly(la.gi); } return; }   // E=単独編集の入/切（ノーツのレーンだけ。ライトのレーンの上では何もしない）
    if(!mod&&(e.key==='r'||e.key==='R')){ if(!e.repeat){ layerRazor=!layerRazor; stat(layerRazor?'分割モード ON（クリップをクリックで分割）':'分割モード OFF'); } return; }
    // マーカー挿入は Ctrl+E（上のCtrl系ハンドラで処理）。旧Qは廃止（ヘルバ様指定）
    if(hit(e,'del')||(!mod&&e.key==='Delete')){ e.preventDefault();
      if(musicSelSet.size){
        if(musicSegs){ snapshot('node');
          musicSegs=musicSegs.filter((_,j)=>!musicSelSet.has(j));   // 選択セグメントを一括削除（余韻カット等）
          if(!musicSegs.length){ musicSegs=null; deleteMusic(); }
          else { metaDirty=true; stat('Musicセグメントを削除しました'); }
          musicSelSet=new Set(); }
        else deleteMusic();
      } else deleteLayerSel(); return; }
    if(hit(e,'nleCut')){ if(e.repeat) return;                      // C=カット: 選択ボックスをカーソル拍で分割
      if(tlHoverBeat==null){ stat('C: タイムライン上にマウスを置いてから'); return; }
      let did=false;
      const targets=sections.filter(s2=>layerSel.has(s2.id));               // カットが選択を解除する前に対象を確定
      if(musicSelSet.size&&cutMusicAt(tlHoverBeat)) did=true;               // Musicは選択中のセグメントのみカット
      for(const s of targets){ const b0=s.beat||0, L=s.len||4;
        if(tlHoverBeat>b0+1e-6&&tlHoverBeat<b0+L-1e-6){ splitSectionAt(s,tlHoverBeat); did=true; } }
      if(!did) stat('C: カーソル位置が選択ボックスの範囲内にありません');
      return; }
    if(hit(e,'snapPie')){ e.preventDefault(); if(!e.repeat&&!pieOpen) openPie(snapPieDefs,snap,setSnap,','); return; }   // スナップパイ（全画面共通）
    if(!mod&&e.key==='Escape'){ if(pieOpen){ closePie(false); return; } if(layerPaste){ cancelLayerPaste(); return; } selWatch('node'); layerRazor=false; layerSel=new Set(); return; }
    if(hit(e,'jumpHead')){ if(!e.repeat){ tlViewB0=null; tlB0=Math.max(0,cur-tlSpan*0.5); } return; }   // .=再生ヘッドへジャンプ（窓をヘッド中心へ）
    if(!mod&&e.key==='Tab'){ e.preventDefault(); if(!e.repeat) setNodeColMode(nodeColMode==='nle'?'info':'nle'); return; }   // Tab=NLE⇄INFO切替（他ペインと同じ流儀）
    return;
  }
  if(e.key==='Tab'&&hoverPane==='pv'){ e.preventDefault(); setPvMode(pvNext(pvMode)); return; }   // Tab=MEDIA→PREVIEW→REPLAY→MEDIA（pvペイン。ペイン切替はTab固定）
  if(hoverPane!=='node'&&hoverPane!=='pv'&&hit(e,'lightMode')){ e.preventDefault(); setLightMode(!lightMode); return; }   // NOTES⇄LIGHTING切替（既定Tab・再割当対応・Phase2）
  { const _sa=hit(e,'saveAs'), _sv=hit(e,'save'); if(_sa||_sv){ e.preventDefault(); saveProject(_sa); return; } }   // 保存 / 名前を付けて保存
  if(hit(e,'open')){ e.preventDefault(); openProjectFile(); return; }
  { const _rd=hit(e,'redo'), _un=hit(e,'undo'); if(_rd||_un){ e.preventDefault(); _rd?redo():undo(); return; } }
  if(hit(e,'copy')){ e.preventDefault(); copySel3D(); return; }
  if(hit(e,'paste')){ e.preventDefault(); pasteSel3D(); return; }
  if(hit(e,'cut')){ e.preventDefault(); if(!e.repeat) cutSel3D(); return; }
  if(hit(e,'markerAdd')){ e.preventDefault(); if(!e.repeat) addMarkerAt(hoverBeat??cur); return; }   // マーカー挿入（3D EDIT・NLEと統一）
  if(hit(e,'noteArc')&&!lightMode){ e.preventDefault(); if(!e.repeat) createArc(); return; }   // 選択2ノーツからアーク
  if(hit(e,'noteChain')&&!lightMode){ e.preventDefault(); if(!e.repeat) createChain(); return; }   // 選択2ノーツからチェーン
  const mod=e.ctrlKey||e.altKey||e.metaKey||e.shiftKey;   // 決め打ちのキー（Esc・Enter・C・Delete）は素の時だけ。割り当てられる操作は hit が修飾キーも見る（NLE の分岐と同じ・2026-12-17）
  if(hit(e,'jumpHead')){ e.preventDefault(); if(!e.repeat){ // 再生ヘッドにジャンプ: カメラの角度・高さ・横位置は不変、タイムライン軸(Z)の平行移動のみ
    vwB=null;   // ビュー固定を解除してヘッド追従に戻る（ヘッド=z0）
    camToHead(); } return; }
  if(hit(e,'snapPie')){ e.preventDefault(); if(!e.repeat&&!pieOpen) openPie(snapPieDefs,snap,setSnap,','); return; }
  if(!mod&&e.key==='Escape'&&pieOpen){ closePie(false); return; }
  if(hit(e,'camMode')){ if(!e.repeat) toggleCamMode(); return; }   // Q=配置/編集モード切替（配置=カメラ追従+定位置ビュー・編集=カメラ自由）。ライトモードでも有効（ヘルバ様指定 2026-07-13）
  // A=選択解除（NOTES/LIGHTING 共通）
  if(hit(e,'deselect')){ e.preventDefault(); if(!e.repeat){
      if(lightMode){ if(lightSelection.size){ selWatch('light'); lightSelection.clear(); } }
      else if(selection.size){ selWatch('note'); selection.clear(); }
      gizmoMode=null; stat(t('msg.deselect','選択解除')); } return; }
  // R=配置モードトグルは廃止（ヘルバ様指定。配置/編集はQで切替・配置種別はWパイ/ツールバー）
  // NOTES/LIGHTING 切替は Tab に一本化（旧・L単キー切替は廃止＝Lはレーンロック専用に。ヘルバ様指定 2026-07-15）
  // ※F(lightCycle/noteFlip)は上のNODE分岐より前へ移動済み＝全画面共通（2026-07-18）
  if(lightMode&&hit(e,'lightPie')){ if(!e.repeat&&!pieOpen) openLightPie(); return; }   // W=ライト用パイ（選択/ON/OFF/フラッシュ/フェード/トランジション・離して確定・ヘルバ様指定）
  if(lightMode&&hit(e,'lightColorPie')){ if(!e.repeat&&!pieOpen) openLightColorPie(); return; }   // C=ライト色パイ（左ノーツ→右ノーツ→クロマ登録色・離して確定・ヘルバ様指定 2026-07-13）
  // ライティング中はノーツ系の操作（壁のサイズ・配置パイ・C のチェーン）を動かさない。以前は決め打ちの文字（wasnbrtgv）で止めていて、別のキーに割り当てると効いてしまい、その文字を削除に割り当てると効かなかった
  if(!lightMode&&hit(e,'noteWall')){ if(!e.repeat) toggleSizeMode(); return; }   // S=壁のサイズモード
  if(!mod&&pasteFollow&&(e.key==='Enter'||e.code==='NumpadEnter')){ e.preventDefault(); confirmPasteFollow(); return; }
  if(!mod&&e.key==='Escape'){
    if(box&&box.sticky){ box=null; selrect.style.display='none'; return; }
    if(delTool){ setDelTool(false); return; }
    if(wallStage){ cancelWallStage(); return; }
    if(cancelPasteFollow()) return;
    if(lightMove){ cancelLightMove(); return; }   // ライトの貼り付け/移動の追従中＝つまみの解除より先（以前は逆で、貼り付けの取消に Esc が2回要った）
    if(gizmoMode){ gizmoMode=null; stat('ギズモ OFF'); return; }
    if(opMode==='cm') return;   // ChroMapper モード: ブラシはいつも持ったまま・画面も切り替えない
    if(lightMode){ setLightMode(false); return; }
    if(placeMode){ setPlaceMode(false); return; } return; }
  // N/B/W単体のブラシ切替は廃止＝W長押しの配置パイ（セレクト/ノーツ/ボム/壁）に集約（ヘルバ様指定）
  if(!lightMode&&hit(e,'notePie')){ if(!e.repeat&&!pieOpen) openPlaceModePie(); return; }   // W=押した瞬間に配置パイ（離して確定・ヘルバ様指定＝長押し廃止）
  if(!mod&&!lightMode&&opMode!=='cm'&&(e.key==='c'||e.key==='C')){ if([...selection].filter(isColorNote).length>=2) createChain(); return; }   // チェーン=同色2個以上必須（1個変換は廃止・ヘルバ様指定2026-07-13）。<2個なら何もしない（Ctrl+Tも同条件）
  // V(ブラシ色反転)は廃止＝Fに集約（何も無い所でF=ブラシ色反転・ノーツ上でF=そのノーツ反転。ヘルバ様指定）
  // ※本体は上のNODE分岐より前へ移動済み（全画面共通・2026-07-18）
  // マーカー挿入は Ctrl+E（上のCtrl系ハンドラで処理）。旧Qは廃止（NLEと統一・ヘルバ様指定）
  if((hit(e,'del')||(!mod&&e.key==='Delete'))&&lightMode&&lightSelection.size){ snapshot();
    const c=lightSelection.size;
    lightEvents=lightEvents.filter(ev=>!lightSelection.has(ev));
    lightSelection.clear(); stat(tf('msg.lightDelN','ライト削除 ×{n}',{n:c})); return; }
  if((hit(e,'del')||(!mod&&e.key==='Delete'))&&selection.size){ snapshot();
    const c=selection.size; [...selection].forEach(o=>removeObj(o));
    stat(tf('msg.delN','削除 ×{n}',{n:c})); selection.clear(); }
});

// ---- loop ----
function resize(){ const r=cv.parentElement.getBoundingClientRect(); renderer.setSize(r.width,r.height);
  camera.aspect=r.width/r.height; camera.updateProjectionMatrix();
  ovResize(); specResize(); ndResize(); prResize(); vmResize(); }
addEventListener('resize',resize); resize();
layerFit();   // タイムラインの表示範囲を全長に合わせる（最低8小節）
initScratchDiff();     // 難易度プルダウンを起動時から常時表示（標準5難易度・既定Hard）

// ============ 右インスペクタ: ノードの設定を集約（曲情報/難易度/カバー/出力） ============
let _inspCoverKey='';
function refreshInspector(){
  if(typeof refreshInfoCards==='function') refreshInfoCards();   // 各ノードカード（独立データ箱）の表示更新
  if(typeof refreshOutCards==='function') refreshOutCards();     // 書き出しノードの表示更新
  refreshChartInfo();
}
let _chartInfoKey='';
function refreshChartInfo(){   // 譜面データ: NLE/NOTES/LIGHTINGの実データを背景に直書き（Blender風・表示専用。書き出しには常時この本体が流れる）
  const el=document.getElementById('chartInfo'); if(!el) return;
  const nm2=(songNode&&songNode.name)||TL('ci.noAudio','（音源未読込）');
  const dur=audioBuf?`${Math.floor(songDur/60)}:${String(Math.floor(songDur%60)).padStart(2,'0')}`:'--:--';
  let html2=`<div>${TL('ci.song','曲')}<b>${escHtml(nm2)} ・ ${dur}</b></div><div>BPM<b>${escHtml(BPM)}</b></div>`
    +`<div style="display:flex;align-items:center;gap:9px;border:1px solid #43434a;border-radius:6px;background:rgba(43,43,43,.85);padding:5px 11px;margin-top:8px;min-width:150px;"><img src="icons/char_standard.svg" alt="Standard" style="width:20px;height:20px;flex:0 0 auto;"><span style="font-size:12.5px;color:#c8ccd4;">${TL('ui.dualStandard','二刀流（Standard）')}</span></div>`;   // 二刀流アイコンを横長の四角で囲む（設定ノードと統一・ヘルバ様指示）
  const curK=(currentDiffName||'').toLowerCase();
  for(const dnm of OUT_DIFFS){ const key2=dnm.toLowerCase()+'standard.dat';
    const st2=key2===curK?{notes,lightEvents}:projDiffs[key2];
    const nN=st2?(st2.notes||[]).length:0, nL=st2?(st2.lightEvents||[]).length:0;
    html2+=`<div${(nN||nL)?'':' class="dim"'}>${dnm==='ExpertPlus'?'Expert+':dnm}<b>${ICO_N_MINI} ${nN}　${ICO_L_MINI} ${nL}</b></div>`; }
  if(_chartInfoKey!==html2){ _chartInfoKey=html2; el.innerHTML=html2; }
}
// 出力フォルダ名は英数のみ（非ASCIIやWindows禁止文字が混ざるとBeat Saberが読み込めない）。各書き出しノードの入力時に自動除去
function sanitizeFolderName(v){ return v.replace(/[^A-Za-z0-9 \-_.()\[\]&'!+,]/g,''); }
// INFOのBPM行は廃止（BPM操作はMusicレーン左溝のステッパーに集約。MEDIAの音源ドロップ時は自動設定）
// （旧・静的カードのiCoverBtn/iOutBtn配線は廃止。全ノードは動的生成=renderInfoCards/renderOutCards内で配線）
// ---- INFO画面のノード化（Phase1・ヘルバ様指示）: 既存カード=ノード（フィールドの配線は無変更）。ドラッグ/パン/ズーム/右クリック追加削除＋OUTPUTへの配線表示 ----
// 各ノード=独立したデータ箱。書き出しノードに接続されている箱だけが「確定情報」としてアプリへ反映される
// （未接続=保管のみ・切断=右下表示等からも消える・繋ぎ替え=即差し替え。旧ノードシステムのaltIns/activeUidsと同じ思想）
function infoNodeName(k){ return TL('node.'+k,(INFO_NODE_DEFS[k]||[k])[0]); }   // メッセージに出すノード名（言語に合わせる）
const INFO_NODE_DEFS={meta:['曲情報','#e36ea8'],set:['設定','#9a9aa6'],cover:['カバー画像','#4dc8ff'],prev:['試聴','#5fcf7a']};   // 曲情報=ピンク/設定=灰/カバー=青（ヘルバ様指示）/試聴=緑（2026-09-28）
const INFO_SRCS=['meta','cover','set','prev'];   // 書き出しノードの入力ポート順＝ピンク(曲情報)→青(カバー)→灰(設定)→緑(試聴)
// 試聴=Beat Saberの選曲画面で流れる区間（Info.datの_previewStartTime/_previewDuration）。
// start/durは「元の音源」の秒。書き出し時に無音追加(leadIn)ぶんを足す（song.eggの先頭に無音が焼き込まれるため）
const PREV_DEF={start:12,dur:10};   // 未接続時もこの値で書き出す（Beat Saber/旧版の既定と同じ）
function defInfoData(t){ return t==='meta'?{name:'',sub:'',artist:'',author:''}
  :t==='set'?{red:0xff274d,blue:0x3092ff,lred:0xff274d,lblue:0x3092ff,lredB:0xff6f9f,lblueB:0x6fdcff,env:''}
  :t==='prev'?{...PREV_DEF}
  :{name:''}; }
function defaultInfoGraph(){ return {
  nodes:{m1:{t:'meta',x:24,y:16,data:defInfoData('meta')},
         s1:{t:'set',x:336,y:16,data:defInfoData('set')},
         c1:{t:'cover',x:24,y:206,data:defInfoData('cover')},
         p1:{t:'prev',x:336,y:300,data:defInfoData('prev')}},nseq:1,
  outs:{o1:{x:660,y:100,folderName:'',outDirName:'',outDirPath:''}},activeOut:'o1',oseq:1,
  edges:[{s:'m1',o:'o1'},{s:'s1',o:'o1'},{s:'c1',o:'o1'},{s:'p1',o:'o1'}],cam:{x:0,y:0,s:1,auto:1},prevMig:1}; }
/** 試聴ノード導入前のデータ（旧プロジェクト/Info.dat読込）: 曲情報(infoBase)にあった試聴区間を試聴ノードへ移す。
    試聴ノードが無ければ作って全書き出しノードへ繋ぐ（旧版は1つの値が全書き出しに効いていたため） */
function migratePrevNode(){
  const ib=infoBase||{}, num=(v,d)=>(v!=null&&v!==''&&isFinite(+v))?+v:d;
  let pid=Object.keys(infoGraph.nodes).find(id=>infoGraph.nodes[id].t==='prev');
  if(!pid){ let y=16; for(const id in infoGraph.nodes) y=Math.max(y,(infoGraph.nodes[id].y||0)+230);
    pid='p'+(++infoGraph.nseq); infoGraph.nodes[pid]={t:'prev',x:24,y,data:defInfoData('prev')};
    for(const oid in infoGraph.outs) infoGraph.edges.push({s:pid,o:oid}); }
  Object.assign(infoGraph.nodes[pid].data,{start:num(ib._previewStartTime,PREV_DEF.start),dur:num(ib._previewDuration,PREV_DEF.dur)});
  infoGraph.prevMig=1;
}
function sanitizeInfoGraph(){
  if(!infoGraph.outs){   // 旧形式（out単一・edges=文字列配列）
    const p=(infoGraph.pos&&infoGraph.pos.out)||{x:800,y:110};
    infoGraph.outs={o1:{x:p.x,y:p.y,folderName:(graphIO&&graphIO.out&&graphIO.out.folderName)||'',outDirName:(graphIO&&graphIO.out&&graphIO.out.outDirName)||'',outDirPath:(graphIO&&graphIO.out&&graphIO.out.outDirPath)||''}};
    infoGraph.activeOut='o1'; infoGraph.oseq=1;
  }
  if(!infoGraph.nodes){   // 旧形式（タイプ単一カード）→ 現在のグローバル値を初期データにして各1個のノードへ移行
    const P=infoGraph.pos||{}, ib=infoBase||{};
    infoGraph.nodes={
      m1:{t:'meta',x:(P.meta&&P.meta.x)??24,y:(P.meta&&P.meta.y)??16,
        data:{name:ib._songName||'',sub:ib._songSubName||'',artist:ib._songAuthorName||'',author:ib._levelAuthorName||''}},
      s1:{t:'set',x:(P.set&&P.set.x)??400,y:(P.set&&P.set.y)??16,
        data:{red:RED,blue:BLUE,lred:LRED,lblue:LBLUE,lredB:LRED_B,lblueB:LBLUE_B,env:ib._environmentName||''}},
      c1:{t:'cover',x:(P.cover&&P.cover.x)??24,y:(P.cover&&P.cover.y)??236,
        data:{name:(extraNodes.find(x=>x.kind==='cover')||{}).name||''}}};
    infoGraph.nseq=1;
    const cv=extraNodes.find(x=>x.kind==='cover'); if(cv&&cv.handle) _coverHandles.c1=cv.handle;   // 既存カバーの参照を引き継ぐ
    const map={meta:'m1',set:'s1',cover:'c1'};
    infoGraph.edges=(infoGraph.edges||[]).map(ed=>{
      if(typeof ed==='string') return map[ed]?{s:map[ed],o:'o1'}:null;
      if(ed&&map[ed.s]) return {s:map[ed.s],o:ed.o||'o1'};
      return ed; }).filter(Boolean);
    delete infoGraph.pos; delete infoGraph.hidden; delete infoGraph.clones; delete infoGraph.cseq;
  }
  for(const id in infoGraph.nodes){ const n=infoGraph.nodes[id];
    if(!n||!INFO_NODE_DEFS[n.t]){ delete infoGraph.nodes[id]; continue; }
    n.data=Object.assign(defInfoData(n.t),n.data||{}); if(n.t==='set') delete n.data.diffs; }   // 難易度のチェックの名残りは作業中は持たない（exportDiffsSaved）
  infoGraph.oseq=infoGraph.oseq||Object.keys(infoGraph.outs).length;
  infoGraph.nseq=infoGraph.nseq||Object.keys(infoGraph.nodes).length;
  if(!infoGraph.outs[infoGraph.activeOut]) infoGraph.activeOut=Object.keys(infoGraph.outs)[0];
  infoGraph.edges=(infoGraph.edges||[]).filter(ed=>ed&&typeof ed==='object'&&infoGraph.nodes[ed.s]&&infoGraph.outs[ed.o]);
  { const seen=new Set();   // 完全重複と「同out同タイプ2本」を除去（後勝ち=最後に繋いだものが有効。手編集/破損プロジェクト対策）
    for(let i=infoGraph.edges.length-1;i>=0;i--){ const ed=infoGraph.edges[i], k=ed.s+'>'+ed.o, kt=ed.o+'|'+(infoGraph.nodes[ed.s]||{}).t;
      if(seen.has(k)||seen.has(kt)) infoGraph.edges.splice(i,1); else { seen.add(k); seen.add(kt); } } }
  for(const id in _coverHandles) if(!infoGraph.nodes[id]) delete _coverHandles[id];   // 死んだidのランタイム参照を掃除（Undoでのid再採番に旧handleが憑依しない）
  for(const oid in _outHandles) if(!infoGraph.outs[oid]) delete _outHandles[oid];
  for(const key of [..._coverImgs.keys()]) if(key.startsWith('ig:')&&!infoGraph.nodes[key.slice(3)]){
    const c=_coverImgs.get(key); if(c&&c.bmp&&c.bmp.close) try{ c.bmp.close(); }catch(_){}
    _coverImgs.delete(key); }
}
const _coverHandles={};   // カバーノードid→画像handle（ランタイムのみ。名前はdataに保存）
let _coverB64={};   // カバーノードid→画像のbase64 dataURL（プロジェクトに埋め込んで保存＝再取得に頼らず確実に復元）
let _coverGen=0;    // 開く/新規のたびに増やす（前のプロジェクトのカバーの自動接続が、開いた後のプロジェクトへ入らないように）
/** 画像のデータ（Blob）をカバー画像の参照（{name,getFile}）に包む。getFile は名前付きの File を返す（書き出しは拡張子をファイル名から決める）。
 *  以前は名前の無い Blob を返し、同梱の画像から戻したカバー（ブラウザ版で開き直した時・exe 版で元の画像が無い時）と MEDIA から入れたカバーで、
 *  補正の無い書き出しが「カバー画像のコピーに失敗」していた（2026-10-27） */
function coverBlobHandle(name,blob){
  const f=(blob instanceof File&&blob.name)?blob:new File([blob],name||'cover.png',{type:blob.type||''});
  return {name:f.name,getFile:async()=>f};
}
/** 開く/新規の前（resetAllState）: 前のプロジェクトのカバー画像の控えを全部消す（2026-10-27）。
 *  控えはカバーノードの id（既定は c1）で持つので、消さないと次のプロジェクトの同じ id のノードへ前の画像が残っていた:
 *  カバーの無いプロジェクト・新規・画像を戻せないプロジェクト（同梱の画像が無く実パスも無い）で、INFO・右下の表示・譜面チェック・書き出しに
 *  前の画像が使われ、保存するとその画像がプロジェクトに入った。 */
function resetCoverState(){
  _coverGen++;
  for(const id in _coverHandles) delete _coverHandles[id];
  _coverB64={};
  for(const c of _coverImgs.values()) if(c&&c.bmp&&c.bmp.close) try{ c.bmp.close(); }catch(_){}
  _coverImgs.clear();
  for(const ex of extraNodes) if(ex&&ex.kind==='cover') ex.handle=null;
  _coverKey=null;   // 右下の表示も決め直す（読み込み中の前の画像は updateCoverThumb が捨てる）
}
function blobToDataURL(blob){ return new Promise((res,rej)=>{ const r=new FileReader(); r.onload=()=>res(r.result); r.onerror=rej; r.readAsDataURL(blob); }); }
function dataURLToBlob(u){ const [h,b]=String(u).split(','); const mime=(h.match(/:(.*?);/)||[])[1]||'image/png'; const bin=atob(b); const a=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++) a[i]=bin.charCodeAt(i); return new Blob([a],{type:mime}); }
async function refreshCoverB64(){   // 保存前に各カバー画像をbase64化（存在するノードのみ）
  const out={}, gen=_coverGen;
  for(const id in _coverHandles){ if(!infoGraph.nodes||!infoGraph.nodes[id]) continue;
    try{ const f=await _coverHandles[id].getFile(); if(f) out[id]=await blobToDataURL(f); }catch(e){} }
  if(gen===_coverGen) _coverB64=out;   // 読んでいる間に別のプロジェクトを開いた・新規にした時は、そちらの画像を消さない
}
async function restoreCoversFromB64(pj){   // 読込時: 同梱base64からカバー画像を復元（再取得に頼らない）
  if(!pj||!pj.coverData) return; let any=false; const gen=_coverGen;
  for(const id in pj.coverData){
    if(gen!==_coverGen) return;   // 復元の途中で別のプロジェクトを開いた/新規にした
    try{ _coverB64[id]=pj.coverData[id];
      const blob=dataURLToBlob(pj.coverData[id]);
      const nm=(infoGraph.nodes&&infoGraph.nodes[id]&&infoGraph.nodes[id].data&&infoGraph.nodes[id].data.name)||'cover';
      _coverHandles[id]=coverBlobHandle(nm,blob); any=true;
      try{ await loadCoverPreview({id:'ig:'+id,handle:_coverHandles[id],name:nm}); }catch(_){}
    }catch(e){} }
  if(any&&gen===_coverGen){ if(typeof applyInfoGraph==='function') applyInfoGraph(); if(typeof refreshInfoCards==='function') refreshInfoCards(); }
}
let _infoSnapT=0,_infoSnapSup=false;   // INFOのUndoスナップショット（連続編集は600msで1回・複合操作は抑制フラグで1回）
function infoSnapshot(){ if(_infoSnapSup) return; snapshot('info'); }
function infoSnapBurst(){ if(_infoSnapSup) return; const now=performance.now(); if(now-_infoSnapT>600) snapshot('info'); _infoSnapT=now; }
function infoNodeT(id){ const n=infoGraph.nodes[id]; return n?n.t:null; }
function connectedNodeId(t,oid){ oid=oid||infoGraph.activeOut;   // そのoutに接続中の指定タイプのノード（最後に繋いだもの）
  for(let i=(infoGraph.edges||[]).length-1;i>=0;i--){ const ed=infoGraph.edges[i];
    if(ed.o===oid&&infoNodeT(ed.s)===t) return ed.s; } return null; }
/** アクティブな書き出しに繋がった試聴ノードへ値を入れる（無ければ作って繋ぐ）。null=その項目は変えない。
    Undoの区切りは呼び出し側で取る（曲読込の自動取り込みは履歴に積まない） */
function setConnectedPrev(start,dur){
  let pid=connectedNodeId('prev');
  if(!pid){ const o=infoGraph.outs[infoGraph.activeOut]||{x:660,y:100}, sup=_infoSnapSup; _infoSnapSup=true;
    pid=addSrcNode('prev',Math.max(0,o.x-320),o.y+260);
    infoGraph.edges.push({s:pid,o:infoGraph.activeOut}); _infoSnapSup=sup; }
  const d=infoGraph.nodes[pid].data;
  if(start!=null&&isFinite(start)) d.start=Math.max(0,Math.round(start*100)/100);
  if(dur!=null&&isFinite(dur)) d.dur=Math.max(0.5,Math.round(dur*100)/100);
  metaDirty=true; applyInfoGraph(); try{ drawInfoEdges(); }catch(_){}
  return pid; }
function applyInfoGraph(){   // アクティブな書き出しに接続されたノードだけを確定情報としてアプリへ反映
  infoBase=infoBase||{};
  const mid=connectedNodeId('meta'), m=mid&&infoGraph.nodes[mid];
  infoBase._songName=m?(m.data.name||''):''; infoBase._songSubName=m?(m.data.sub||''):'';
  infoBase._songAuthorName=m?(m.data.artist||''):''; infoBase._levelAuthorName=m?(m.data.author||''):'';
  const sid=connectedNodeId('set'), s=sid&&infoGraph.nodes[sid];
  if(s){ RED=s.data.red>>>0; BLUE=s.data.blue>>>0; LRED=s.data.lred>>>0; LBLUE=s.data.lblue>>>0;
    LRED_B=(s.data.lredB!=null)?s.data.lredB>>>0:_briB(LRED); LBLUE_B=(s.data.lblueB!=null)?s.data.lblueB>>>0:_briB(LBLUE);   // ブースト色は独立保存（旧ファイルは派生でフォールバック）
    infoBase._environmentName=s.data.env||''; }
  else { RED=0xff274d; BLUE=0x3092ff; LRED=0xff274d; LBLUE=0x3092ff; LRED_B=_briB(LRED); LBLUE_B=_briB(LBLUE);
    infoBase._environmentName=''; }
  setNoteColStr(); applyModeDim();   // laserBoostCols()は撤去＝上でブースト色を独立設定済み
  const cid=connectedNodeId('cover'), c=cid&&infoGraph.nodes[cid];
  { let cv=extraNodes.find(x=>x.kind==='cover');   // 既存の右下表示/書き出しコード（extraNodesカバー）へミラー
    if(c&&(c.data.name||_coverHandles[cid])){
      if(!cv&&graphIO&&graphIO.out) cv=createExtra('cover',(graphIO.out.nx||0)-260,(graphIO.out.ny||0)+120);
      if(cv){ cv.name=c.data.name||''; cv.handle=_coverHandles[cid]||null;
        ensureEdges(); if(!graphEdges.some(e2=>e2.sig==='cover'&&e2.fromId===cv.id&&e2.toId==='out')) graphEdges.push({fromId:cv.id,toId:'out',sig:'cover'}); } }
    else if(cv){ cv.name=''; cv.handle=null; }
    _coverKey=null; _inspCoverKey='';   // null＝右下の表示を決め直す（''だとカバー無しの時に決め直さず、読み込み中の前の画像が後から入った）
  }
  { const pid=connectedNodeId('prev'), p=pid&&infoGraph.nodes[pid];   // 試聴区間（元音源の秒。書き出しで無音追加ぶんを足す）
    infoBase._previewStartTime=p?+p.data.start:PREV_DEF.start; infoBase._previewDuration=p?+p.data.dur:PREV_DEF.dur; }
  infoDirty=true; applyInfoChain(); metaDirty=true;
  if(typeof refreshInfoCards==='function') refreshInfoCards();
  // 環境が確定/変更されたらV2プレビューへ追従（曲読込・環境ノード変更）。
  // setEnvironmentは同名なら即return（行100）なので毎回呼んでも再ロードしない＝「消える」嵐は起きない。
  // try/catchは起動時の先行呼び出し(pv4On未初期化=TDZ)を無害に飲むため。
  try{ if(pv4On) pv4SyncEnv(); }catch(_e){}
}
// ---- 複数の書き出しノード: 最後に選択したものがアクティブ（書き出し対象）、他は休止=灰色（旧ノードのactiveUids/休止ライン方式） ----
const _outHandles={};   // oid→フォルダhandle（ランタイムのみ）
let _outGen=0;          // 開く/新規のたびに増やす（前のプロジェクトの出力先の自動の接続が、開いた後のプロジェクトへ入らないように）
/** 開く/新規の前（resetAllState）: 前のプロジェクトの書き出し先（outDirHandle・書き出しノードごとの控え _outHandles）を消す（2026-10-27）。
 *  控えは書き出しノードの id（既定 o1）で持つので、消さないと次のプロジェクトへ前のフォルダが残っていた: カードは開いたプロジェクトの記録
 *  （空・別のフォルダ）なのに「CustomLevelsフォルダ」が準備済みのまま・「再接続」も出ず、書き出し・審査の指摘の .txt が前のフォルダへ行った
 *  （exe 版で開いたプロジェクトの実パスが未許可・記録が無い時、新規、ブラウザ版）。開いたプロジェクトの実パスが許可済みなら
 *  tryAutoRestoreNativeInputs が繋ぎ直す。ブラウザ版は参照がセッション限定なので、開き直したら「再接続」 */
function resetOutDirState(){
  _outGen++;
  outDirHandle=null;
  for(const oid in _outHandles) delete _outHandles[oid];
}
let _infoClip=null;     // Ctrl+Cでコピーしたノード {items:[{kind:'src',t,x,y,data,cover}|{kind:'out',x,y,folderName}]}（コピー時点の実体を保持）
function setActiveOut(oid){ const oNew=infoGraph.outs[oid]; if(!oNew) return;
  if(infoGraph.activeOut===oid){   // 既にアクティブ: ミラーだけ揃え直す（Undoには積まない）
    outDirHandle=_outHandles[oid]||null;
    if(graphIO&&graphIO.out){ graphIO.out.folderName=oNew.folderName||''; graphIO.out.outDirName=oNew.outDirName||''; graphIO.out.outDirPath=oNew.outDirPath||''; }
    refreshOutCards(); return; }
  infoSnapshot();   // アクティブ切替もUndo対象
  const cur=infoGraph.activeOut;
  if(cur&&infoGraph.outs[cur]){ _outHandles[cur]=outDirHandle;   // 現アクティブの状態を控える
    if(graphIO&&graphIO.out){ infoGraph.outs[cur].folderName=graphIO.out.folderName||''; infoGraph.outs[cur].outDirName=graphIO.out.outDirName||''; infoGraph.outs[cur].outDirPath=graphIO.out.outDirPath||''; } }
  infoGraph.activeOut=oid;
  const o=infoGraph.outs[oid];
  outDirHandle=_outHandles[oid]||null;   // 書き出し系の既存コードはgraphIO.out/outDirHandleを見るため、アクティブをミラー
  if(graphIO&&graphIO.out){ graphIO.out.folderName=o.folderName||''; graphIO.out.outDirName=o.outDirName||''; graphIO.out.outDirPath=o.outDirPath||''; }
  applyInfoGraph();   // アクティブoutが変われば確定情報（接続ノード）も変わる
  metaDirty=true; refreshOutCards(); drawInfoEdges();
}
function addOutNode(x,y,copyFrom){ infoSnapshot(); const sup=_infoSnapSup; _infoSnapSup=true;
  const oid='o'+(++infoGraph.oseq);
  const src=copyFrom&&infoGraph.outs[copyFrom];
  infoGraph.outs[oid]={x,y,folderName:src?(src.folderName||''):'',outDirName:'',outDirPath:''};   // フォルダ実体はコピーしない（選び直し）
  renderOutCards(); setActiveOut(oid); drawInfoEdges(); metaDirty=true; _infoSnapSup=sup; stat('書き出しノードを追加しました'); return oid; }
function deleteOutNode(oid){ if(!infoGraph.outs[oid]) return;
  if(Object.keys(infoGraph.outs).length<=1){ showErr('最後の書き出しノードは消せません'); return; }   // NOTES画面の注意書きと同じ赤トースト
  infoSnapshot(); const sup=_infoSnapSup; _infoSnapSup=true;
  delete infoGraph.outs[oid]; delete _outHandles[oid];
  infoGraph.edges=(infoGraph.edges||[]).filter(ed=>ed.o!==oid);
  if(infoGraph.activeOut===oid){ infoGraph.activeOut=null; setActiveOut(Object.keys(infoGraph.outs)[0]); }
  _inSel.delete('out:'+oid);
  renderOutCards(); drawInfoEdges(); metaDirty=true; _infoSnapSup=sup; stat('書き出しノードを削除しました'); }
// 出力フォルダ/カバー画像は「セッション中のみ」の実handleなので、アプリ再起動やプロジェクト再読込の直後は
// 名前は覚えていても実体が無くNGになる。カバーは「handleがあるように見えても実は権限が切れている」
// ケースを事前に判定できないため、設定済みなら毎回無条件で選び直す（1クリックでまとめて選び直せる）。
function needsReconnect(){
  if(!outDirHandle) return true;
  const cid=connectedNodeId('cover'), c=cid&&infoGraph.nodes[cid];
  return !!(c&&c.data.name&&!coverNativeOk(cid));
}
function coverNativeOk(cid){ const n=infoGraph.nodes[cid], h=_coverHandles[cid];   // 実ファイルに繋がっている（権限切れが無い）＝選び直し不要
  return !!(n&&n.data.nativePath&&h&&h.nativePath===n.data.nativePath); }
async function reconnectExportInputs(){
  let did=false;
  if(!outDirHandle){
    const oid=infoGraph.activeOut, pre=dumpDomain('info');
    try{ await pickOutFolder(); }catch(e){}
    const o=oid&&infoGraph.outs[oid]; if(o&&graphIO&&graphIO.out){ o.outDirName=graphIO.out.outDirName||''; o.outDirPath=graphIO.out.outDirPath||''; }
    _outHandles[oid]=outDirHandle;
    if(outDirHandle) did=true;
    if(dumpDomain('info')!==pre) pushHist('info',pre);
  }
  const cid=connectedNodeId('cover'), c=cid&&infoGraph.nodes[cid];
  if(c&&c.data.name&&!coverNativeOk(cid)){   // ブラウザhandleは権限切れを事前検知できないため常に選び直す（ネイティブで実ファイルに繋がっていれば不要）
    const pr=await pickCoverImage(c.data.nativePath);
    if(pr){ infoSnapshot(); if(pr.fh.name!==(c.data.name||'')) delete c.data.fit;   // 別の画像に替えたら補正の設定は外す（同じ画像の再接続なら残す）
      c.data.name=pr.fh.name; c.data.nativePath=pr.path; _coverHandles[cid]=pr.fh; metaDirty=true; did=true; }
  }
  applyInfoGraph(); refreshInfoCards(); refreshOutCards();
  stat(did?t('m:書き出し設定を再接続しました','書き出し設定を再接続しました'):t('m:再接続する項目はありませんでした','再接続する項目はありませんでした'));
}
function readinessHTML(){ return exportReadiness().map(it=>{ const icon=it.ok?'✓':(it.req?'✕':'−'), col=it.ok?'#56ffc1':(it.req?'#ff5a6a':'#6a6a72');
  const tag=it.req?` <span style="font-size:9px;color:#ff8a94;border:1px solid #5a3038;border-radius:3px;padding:0 3px;">${TL('rd.req','必須')}</span>`
    :it.ok?'':` <span style="font-size:9px;color:#8a8a92;border:1px solid #3c3c44;border-radius:3px;padding:0 3px;">${TL('rd.opt','無くても可')}</span>`;   // 任意の物が無い行＝足りないのではなく、無いまま書き出せると分かるように
  return `<div style="color:${it.ok?'#d8dce2':(it.req?'#e2b0b6':'#8a8a92')}"><span style="color:${col};font-weight:700;width:12px;text-align:center;">${icon}</span>${it.label}${tag}</div>`; }).join(''); }
function renderOutCards(){
  for(const el of [...infoWorldEl.querySelectorAll('.iGrp[data-out]')]) if(!infoGraph.outs[el.dataset.out]){
    for(const bid of ['iMapCheck','iRating','iExport']){ const ex=el.querySelector('#'+bid); if(ex) document.getElementById('uiStash').appendChild(ex); }   // 書き出し/チェックのボタンはカードと道連れにしない（Undoでカードが消えても退避→refreshでアクティブへ戻る）
    el.remove(); }
  for(const oid in infoGraph.outs){ let el=infoWorldEl.querySelector(`.iGrp[data-out="${oid}"]`);
    if(!el){ el=document.createElement('div'); el.className='iGrp'; el.dataset.node='out:'+oid; el.dataset.out=oid;
      el.innerHTML=`<h3 data-i18n="node.export">${TL('node.export','書き出し')}</h3>
        <button class="iBtn folder oPick">📁 ${TL('ui.selectOutFolder','出力フォルダを選択')}</button>
        <div class="iRow"><label data-i18n="ui.outFolderName">${TL('ui.outFolderName','出力フォルダ名')}</label><input type="text" class="oName" data-i18n-ph="ph.folderName" placeholder="${TL('ph.folderName','半角英数のみ')}"></div>
        <label class="iRow" style="font-size:10.5px;color:#9a9aa2;" data-i18n-t="ui.forceEggTip" title="${TL('ui.forceEggTip','チェックすると次の書き出しでsong.eggを未変更でも強制的に再変換します（音源変換のやり直し用）')}"><input type="checkbox" class="oForceEgg" style="margin-right:5px;"><span data-i18n="ui.forceEgg">${TL('ui.forceEgg','song.eggを強制再変換')}</span></label>
        <div class="oChk" style="padding:0 11px;font-size:11px;display:flex;flex-direction:column;gap:2px;"></div>
        <button class="iBtn oReconnect" style="display:none;margin:2px 11px 0;width:calc(100% - 22px);">🔌 <span data-i18n="ui.reconnect">${TL('ui.reconnect','出力フォルダ/カバー画像を再接続')}</span></button>`;
      INFO_SRCS.forEach(k=>{ const pd=document.createElement('div'); pd.className='oPort'; pd.dataset.oport=oid+'|'+k;
        pd.innerHTML='<i></i>'; el.appendChild(pd); });   // 3色の入力ポート（カードの子・位置はrefreshで縦中央に追従）
      el.style.zIndex=String(++_inZTop);   // 新規生成は最前面に出す
      infoWorldEl.appendChild(el);
      const nameEl=el.querySelector('.oName');
      const applyN=()=>{ const o=infoGraph.outs[oid]; if(!o) return; infoSnapBurst(); const cln=sanitizeFolderName(nameEl.value);
        if(cln!==nameEl.value){ nameEl.value=cln; stat(t('m:出力フォルダ名は英数字のみ（日本語等はBeat Saberが読み込めないため自動除去）','出力フォルダ名は英数字のみ（日本語等はBeat Saberが読み込めないため自動除去）')); }
        o.folderName=cln.trim(); if(infoGraph.activeOut===oid&&graphIO&&graphIO.out) graphIO.out.folderName=o.folderName;
        metaDirty=true; };
      nameEl.addEventListener('input',ev=>{ if(!ev.isComposing) applyN(); });
      nameEl.addEventListener('compositionend',applyN); nameEl.addEventListener('blur',applyN);
      el.querySelector('.oPick').addEventListener('click',async()=>{ setActiveOut(oid);
        _pickOpen='outdir'; refreshOutCards();
        const pre=dumpDomain('info');   // キャンセル時に空のUndoステップを積まない
        try{ await pickOutFolder(); }catch(e){}
        _pickOpen=null;
        const o=infoGraph.outs[oid]; if(o&&graphIO&&graphIO.out){ o.outDirName=graphIO.out.outDirName||''; o.outDirPath=graphIO.out.outDirPath||''; }
        _outHandles[oid]=outDirHandle;
        if(dumpDomain('info')!==pre) pushHist('info',pre);
        metaDirty=true; refreshOutCards(); });
      el.querySelector('.oReconnect').addEventListener('click',()=>reconnectExportInputs());
    }
    const o=infoGraph.outs[oid]; el.style.left=o.x+'px'; el.style.top=o.y+'px'; el.style.display='flex';
  }
  refreshOutCards();
}
function refreshOutCards(){
  for(const el of infoWorldEl.querySelectorAll('.iGrp[data-out]')){ const oid=el.dataset.out, o=infoGraph.outs[oid]; if(!o) continue;
    const act=infoGraph.activeOut===oid;
    el.classList.toggle('outInactive',!act);
    el.classList.toggle('sel',_inSel.has('out:'+oid));
    el.querySelector('.oPick').textContent=(((act&&_pickOpen==='outdir')||o.outDirName)?'📂 ':'📁 ')+(o.outDirName||TL('ui.selectOutFolder','出力フォルダを選択'));
    const ne=el.querySelector('.oName'); if(document.activeElement!==ne) ne.value=o.folderName||'';
    el.querySelector('.oChk').innerHTML=act?readinessHTML():`<div style="color:#8a8a92;font-size:10px;">${TL('ui.outInactive','休止中（クリックでアクティブに）')}</div>`;
    el.querySelector('.oReconnect').style.display=(act&&needsReconnect())?'':'none';
    { const h2=el.offsetHeight||160;
      el.querySelectorAll('.oPort').forEach(pd=>{ const k=pd.dataset.oport.split('|')[1], dot=pd.querySelector('i');
        pd.style.top=(h2/2+(INFO_SRCS.indexOf(k)-(INFO_SRCS.length-1)/2)*20-15)+'px';   // 縦中央に並べる（ポート数・高さ変化に追従）
        const on=(infoGraph.edges||[]).some(ed=>ed.o===oid&&infoNodeT(ed.s)===k), col=INFO_NODE_DEFS[k][1];
        dot.style.background=on?col:'#1b1b1d';
        dot.style.border=on?'1.5px solid #141416':('3px solid '+col); }); }
    if(act){ const mc=document.getElementById('iMapCheck'), rt=document.getElementById('iRating'), ex=document.getElementById('iExport');   // 書き出し/チェック/難易度のボタンはアクティブノードの最下段のみ（チェック→難易度→書き出しの順）
      // 付け直すのは置き場所が違う時だけ（pointerdownのたびに付け直すとクリックが届かない＝docs/開発メモ/exe版とサーバーの守り.md「WebView2…の制約」の6番）
      if(ex&&(ex.parentElement!==el||(mc&&mc.nextElementSibling!==rt)||(rt&&rt.nextElementSibling!==ex))){ if(mc) el.appendChild(mc); if(rt) el.appendChild(rt); el.appendChild(ex); } }
  }
}
// ---- ソースノード（曲情報/設定/カバー）の動的カード ----
function srcCardHTML(t){
  if(t==='meta') return `<h3 data-i18n="node.meta">${TL('node.meta','曲情報')}</h3>
    <div class="iRow"><label data-i18n="f.name">${TL('f.name','曲名')}</label><input type="text" data-f="name"></div>
    <div class="iRow"><label data-i18n="f.sub">${TL('f.sub','サブ')}</label><input type="text" data-f="sub"></div>
    <div class="iRow"><label data-i18n="f.artist">${TL('f.artist','アーティスト')}</label><input type="text" data-f="artist"></div>
    <div class="iRow"><label data-i18n="f.author">${TL('f.author','制作者')}</label><input type="text" data-f="author"></div>`;
  if(t==='set') return `<h3 data-i18n="node.set">${TL('node.set','設定')}</h3>
    <div class="iSub" style="padding:6px 11px 2px;">
      <div style="display:flex;align-items:center;gap:9px;border:1px solid #43434a;border-radius:6px;background:#2b2b2b;padding:6px 11px;">
        <img src="icons/char_standard.svg" alt="Standard" style="width:20px;height:20px;flex:0 0 auto;">
        <span style="font-size:11px;color:#c8ccd4;" data-i18n="ui.dualStandard">${TL('ui.dualStandard','二刀流（Standard）')}</span>
      </div></div>
    <div class="nDiffHd" data-i18n-t="ui.outDiffsTip" title="${escHtml(TL('ui.outDiffsTip','ノーツ・ボム・壁・アーク・チェーン・ライトのどれかが入っている難易度が、書き出す時に自動で入ります（ここで選ぶ物ではありません）'))}"><b data-i18n="ui.outDiffs">${TL('ui.outDiffs','書き出される難易度')}</b><span data-i18n="ui.outDiffsHint">${TL('ui.outDiffsHint','中身のある物が自動で入ります')}</span></div>
    <div class="nDiffs" style="display:grid;grid-template-columns:auto;gap:3px 14px;padding:0 11px;">`+
    OUT_DIFFS.map(d=>`<div class="iDiff" data-d="${d}"><i></i><span>${d==='ExpertPlus'?'Expert+':d}</span><em></em></div>`).join('')+`</div>`;
  if(t==='prev'){ const fld=(k,lb,key)=>`<div class="iRow"><label data-i18n="${key}">${lb}</label>
      <div class="bfField pvF" data-f2="${k}" style="flex:1;height:24px;justify-content:space-between;"><span class="bfA" data-k="dn">‹</span><span class="bfV" style="cursor:text;"></span><span class="bfA" data-k="up">›</span></div></div>`;
    return `<h3 data-i18n="node.prev">${TL('node.prev','試聴')}</h3>
    ${fld('start',TL('f.pvStart','開始'),'f.pvStart')}${fld('dur',TL('f.pvDur','長さ'),'f.pvDur')}
    <button class="iBtn pvPlay"></button>
    <div style="font-size:10px;color:#8a8a92;padding:0 11px;line-height:1.5;" data-i18n="ui.pvHint">${TL('ui.pvHint','Beat Saberの選曲画面で流れる区間（元の音源の秒）。無音追加ぶんは書き出し時に自動で足します')}</div>`; }
  return `<h3 data-i18n="node.cover">${TL('node.cover','カバー画像')}</h3>
    <button class="iBtn nPick" style="text-align:left">📁 <span data-i18n="ui.selImage">${TL('ui.selImage','画像を選択…')}</span></button>
    <img class="nThumb" style="width:calc(100% - 22px);height:auto;border-radius:6px;margin:0 11px;display:none;object-fit:contain;" alt="">
    <div class="nCovName" style="font-size:10px;color:#8a8a8a;padding:0 11px;">${TL('ui.noneSelected','（未選択）')}</div>
    <div class="nCovFit" style="display:none;font-size:10px;color:#7fd3ff;padding:0 11px;line-height:1.5;"><span></span>
      <button class="nCovFitOff" style="margin-left:4px;padding:0 6px;font:inherit;font-size:10px;color:#cfd3da;background:#2d2d2d;border:1px solid #44444c;border-radius:4px;cursor:pointer;" data-i18n="cf.off">${TL('cf.off','補正をやめる')}</button></div>`;
}
function renderInfoCards(){
  for(const el of [...infoWorldEl.querySelectorAll('.iGrp[data-t]')]) if(!infoGraph.nodes[el.dataset.node]) el.remove();
  for(const id in infoGraph.nodes){ const n=infoGraph.nodes[id];
    let el=infoWorldEl.querySelector(`.iGrp[data-node="${id}"]`);
    if(!el){ el=document.createElement('div'); el.className='iGrp'; el.dataset.node=id; el.dataset.t=n.t;
      el.innerHTML=srcCardHTML(n.t);
      const pd=document.createElement('div'); pd.className='nPort'; pd.dataset.port=id; pd.innerHTML='<i></i>';   // 出力ポート（カードの子=前後関係に従う）
      el.appendChild(pd);
      el.style.zIndex=String(++_inZTop);   // 新規生成（ペースト/追加/ドロップ）は最前面に出す
      infoWorldEl.appendChild(el);
      // フィールド→そのノードのdataへ（接続中なら確定情報として即反映）
      el.querySelectorAll('[data-f]').forEach(inp=>{
        const f=inp.dataset.f;
        const apply=()=>{ const nd2=infoGraph.nodes[id]; if(!nd2) return; infoSnapBurst(); nd2.data[f]=inp.value; metaDirty=true; applyInfoGraph(); };
        inp.addEventListener('input',ev=>{ if(!ev.isComposing) apply(); });
        inp.addEventListener('compositionend',apply); });
      const pk=el.querySelector('.nPick');
      if(pk) pk.addEventListener('click',async()=>{
        _pickOpen='cover'; refreshInfoCards();
        const cur2=infoGraph.nodes[id];
        const pr=await pickCoverImage(cur2&&cur2.data.nativePath);
        _pickOpen=null;
        if(pr){ const nd2=infoGraph.nodes[id]; if(nd2){ infoSnapshot(); nd2.data.name=pr.fh.name; nd2.data.nativePath=pr.path; _coverHandles[id]=pr.fh;
          delete nd2.data.fit;   // 選び直した画像には前の画像の補正を当てない（必要なら譜面チェックからもう一度）
          metaDirty=true; applyInfoGraph(); } }
        refreshInfoCards(); });
      const fo=el.querySelector('.nCovFitOff');   // カバー: 補正をやめる（カード生成時に一度だけ作る固定要素）
      if(fo) fo.addEventListener('click',()=>{ const nd2=infoGraph.nodes[id]; if(!nd2||!nd2.data.fit) return;
        infoSnapshot(); delete nd2.data.fit; metaDirty=true; applyInfoGraph(); refreshInfoCards();
        showOk(t('cf.offDone','カバー画像の補正をやめました（元の画像のまま書き出します）')); });
      if(n.t==='prev'){   // 試聴: 開始/長さ（‹›=±1秒・Shift+‹›=±0.1秒・数値クリック=手入力）＋試聴ボタン
        el.querySelectorAll('.pvF').forEach(fe=>{ const k=fe.dataset.f2;
          wireStepper(fe,{get:()=>{ const nd2=infoGraph.nodes[id]; return nd2?(+nd2.data[k]||0):0; },
            set:v=>{ const nd2=infoGraph.nodes[id]; if(!nd2||!isFinite(v)) return; infoSnapBurst();
              nd2.data[k]=Math.max(k==='dur'?0.5:0,Math.round(v*100)/100); metaDirty=true; applyInfoGraph();
              if(_pvPlay&&_pvPlay.id===id) startPrevPlay(id); },   // 試聴中に変えたら新しい区間で鳴らし直す
            fmt:x=>(+x).toFixed(2)+' '+t('ui.secUnit','秒'), editFmt:x=>(+x).toFixed(2)}); });
        el.querySelector('.pvPlay').addEventListener('click',()=>togglePrevPlay(id)); }
    }
    el.style.left=n.x+'px'; el.style.top=n.y+'px'; el.style.display='flex';
  }
  refreshInfoCards();
}
/** 設定ノードの「書き出される難易度」: 書き出される難易度（exportDiffs＝書き出しと同じ判定）を光らせ、片方だけの難易度は「ノーツだけ」「ライトだけ」を添える。押して選ぶ物ではない。
 *  INFO を出している間だけ毎フレーム（tick）見比べ、変わった時だけ書く。force＝作り直したカード・言語の切り替えの後（refreshInfoCards）は必ず書く */
let _outDiffsKey='';
function syncOutDiffs(force){
  const ds=exportDiffs(), key=ds.map(d=>d.dnm+(d.n?'n':'')+(d.l?'l':'')).join(), changed=key!==_outDiffsKey;
  if(!changed&&!force) return;
  _outDiffsKey=key;
  for(const el of infoWorldEl.querySelectorAll('.nDiffs .iDiff')){ const d=ds.find(x=>x.dnm===el.dataset.d), em=el.querySelector('em');
    const s=!d||(d.n&&d.l)?'':d.n?TL('ui.diffNotesOnly','ノーツだけ'):TL('ui.diffLightsOnly','ライトだけ');
    el.classList.toggle('on',!!d); if(em.textContent!==s) em.textContent=s; }
  if(changed&&!force) refreshOutCards();   // 書き出しノードの一覧（ノーツかライト）もすぐ合わせる
}
function refreshInfoCards(){
  if(nodeColMode==='info') syncOutDiffs(true);
  for(const el of infoWorldEl.querySelectorAll('.iGrp[data-t]')){ const id=el.dataset.node, n=infoGraph.nodes[id]; if(!n) continue;
    el.classList.toggle('sel',_inSel.has(id));
    el.classList.toggle('srcOn',connectedNodeId(n.t)===id);   // アクティブ書き出しへ接続中=確定
    el.querySelectorAll('[data-f]').forEach(inp=>{ if(document.activeElement===inp) return;
      const v=n.data[inp.dataset.f]??'';
      if(inp.tagName==='SELECT'&&v&&![...inp.options].some(o2=>o2.value===v)){ const o2=document.createElement('option'); o2.value=o2.textContent=v; inp.appendChild(o2); }
      if(inp.value!==v) inp.value=v; });
    el.querySelectorAll('.pvF').forEach(fe=>{ if(fe._sync) fe._sync(); });   // 試聴: Undo等で変わった値を表示へ
    { const pb=el.querySelector('.pvPlay');
      if(pb){ const on=!!(_pvPlay&&_pvPlay.id===id); pb.classList.toggle('pvOn',on);
        pb.textContent=on?'■ '+TL('ui.pvStop','停止'):'▶ '+TL('ui.pvPlay','試聴'); } }
    { const dot=el.querySelector('.nPort i');   // ポートドット: 接続=塗りつぶし／未接続=色リング（中は暗）
      if(dot){ const col=INFO_NODE_DEFS[n.t][1], on=(infoGraph.edges||[]).some(ed=>ed.s===id);
        dot.style.background=on?col:'#1b1b1d';
        dot.style.border=on?'1.5px solid #141416':('3px solid '+col); } }
    const pk=el.querySelector('.nPick');
    if(pk){ pk.textContent=((_pickOpen==='cover'||n.data.name||_coverHandles[id])?'📂':'📁')+' '+TL('ui.selImage','画像を選択…');
      const th=el.querySelector('.nThumb'), nm=el.querySelector('.nCovName');
      if(n.data.name||_coverHandles[id]){
        loadCoverPreview({id:'ig:'+id,handle:_coverHandles[id]||null,name:n.data.name});
        const c=_coverImgs.get('ig:'+id);
        if(c&&c.bmp){
          if(el._thumbBmp!==c.bmp){ el._thumbBmp=c.bmp;   // 画像そのもので比べる（名前で比べると読込中の古い画像のまま固まる）
            const cc=document.createElement('canvas'); cc.width=c.bmp.width; cc.height=c.bmp.height;
            cc.getContext('2d').drawImage(c.bmp,0,0); th.src=cc.toDataURL('image/png'); }
          th.style.display='block'; }
        else { th.style.display='none'; el._thumbBmp=null; }   // 画像が無い・読めない（名前だけ）＝見本を出さない（以前は前に出していた画像＝前のプロジェクトの画像が残った）。読込中は c.bmp が前の画像
        nm.textContent=n.data.name||''; }
      else { th.style.display='none'; nm.textContent=TL('ui.noneSelected','（未選択）'); el._thumbBmp=null; }
      { const fe=el.querySelector('.nCovFit'), fit=n.data.fit;   // 補正の設定: 書き出しで実際に効く時だけ表示（基準を満たす画像なら何もしないため）
        const c=_coverImgs.get('ig:'+id), bmp=c&&c.bmp, mode=fit&&fit.mode;
        let txt='';
        if(fit&&(n.data.name||_coverHandles[id])){
          const ml=mode==='stretch'?TL('cf.sStretch','引き伸ばし'):mode==='pad'?TL('cf.sPad','余白で埋める'):TL('cf.sCrop','中央を切り抜き');
          if(!bmp) txt=tf('cf.cardOn','書き出し時に補正（{mode}）',{mode:ml});
          else if(coverNeedsFix(bmp.width,bmp.height,n.data.name||'')){ const s=coverFitSize(bmp.width,bmp.height,mode);
            txt=tf('cf.cardSize','書き出し時に {w}×{h} → {s}×{s} へ補正（{mode}）',{w:bmp.width,h:bmp.height,s,mode:ml}); } }
        if(fe){ fe.style.display=txt?'block':'none'; fe.querySelector('span').textContent=txt; } } }
  }
}
let infoGraph=defaultInfoGraph();
const infoWorldEl=document.getElementById('infoWorld'), infoSvg=document.getElementById('infoEdgeSvg'), infoPortSvg=document.getElementById('infoPortSvg'), inspEl=document.getElementById('inspcol');
function infoCamApply(){ const c=infoGraph.cam; infoWorldEl.style.transform=`translate(${c.x}px,${c.y}px) scale(${c.s})`; }
function infoCenterView(){   // 全ノードの中央へ（.キー / 初期表示）。ズーム率は維持
  const r=inspEl.getBoundingClientRect(); if(r.width<50||r.height<50) return;
  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  for(const el of infoNodeEls()){ if(el.style.display==='none') continue;
    const p=el.dataset.out?infoGraph.outs[el.dataset.out]:infoGraph.nodes[el.dataset.node]; if(!p) continue;
    x0=Math.min(x0,p.x); y0=Math.min(y0,p.y);
    x1=Math.max(x1,p.x+(el.offsetWidth||280)); y1=Math.max(y1,p.y+(el.offsetHeight||120)); }
  if(x1<x0) return;
  // .=最初の状態と同じビュー: ノード群の中心を枠の中央へ。枠に収まらなければ縮小して収める（最小70%）。
  // それでも収まらない向きは左端・上端に合わせる（以前は常に100%で中央＝一番上のノードの見出しや書き出しノードの下のボタンが枠の外に出ていた）。
  // 上端は枠に重なる見出しバー（INFO⇄NLEの表示）の下から
  const M=16, gw=x1-x0, gh=y1-y0, bar=document.getElementById('nodeColBar');
  const br=bar&&bar.getBoundingClientRect(), MT=Math.max(M,br&&br.height?Math.round(br.bottom-r.top)+8:M);
  const aw=r.width-2*M, ah=r.height-MT-M, s=Math.max(0.7,Math.min(1,aw/gw,ah/gh));
  infoGraph.cam.s=Math.round(s*1000)/1000;
  infoGraph.cam.x=Math.round(gw*s<=aw?(r.width-gw*s)/2-x0*s:M-x0*s);
  infoGraph.cam.y=Math.round(gh*s<=ah?MT+(ah-gh*s)/2-y0*s:MT-y0*s);
  infoCamApply(); drawInfoEdges();
}
// ノードを新しく置く起点: 一番左のノードの列で、その列に掛かる既存ノード（書き出しノード含む）より下。
// 一括読込は以前 (60,60) 固定で、既定の曲情報・カバー・試聴ノードのほぼ真上に重なっていた。
// INFOが非表示の時は要素の高さが0なので、ノードの種類ごとの目安の高さを使う
function infoFreeSpot(colW=320){
  const EST={meta:200,set:200,cover:130,prev:200,out:440};
  const items=[...Object.entries(infoGraph.nodes).map(([id,n])=>({n,t:n.t,el:inspEl.querySelector(`.iGrp[data-node="${id}"]`)})),
    ...Object.entries(infoGraph.outs||{}).map(([oid,o])=>({n:o,t:'out',el:inspEl.querySelector(`.iGrp[data-out="${oid}"]`)}))];
  if(!items.length) return {x:60,y:60};
  const x0=Math.min(...items.map(it=>it.n.x));
  let y1=-Infinity;
  for(const it of items){ const w=(it.el&&it.el.offsetWidth)||300, h=(it.el&&it.el.offsetHeight)||EST[it.t]||200;
    if(it.n.x<x0+colW&&it.n.x+w>x0) y1=Math.max(y1,it.n.y+h); }
  return {x:Math.round(x0),y:Math.round((isFinite(y1)?y1:0)+40)};
}
function infoAutoCenter(){   // 初回表示時のみ自動センター（ユーザー操作後は発動しない）
  if(!infoGraph.cam||!infoGraph.cam.auto) return;
  delete infoGraph.cam.auto; infoCenterView();
}
function infoNodeEls(){ return [...inspEl.querySelectorAll('.iGrp[data-node]')]; }
function layoutInfoNodes(){
  renderInfoCards();
  renderOutCards();
  infoCamApply(); drawInfoEdges();
}
function infoCoord(v){ return (typeof v==='number'&&isFinite(v))?v:0; }   // ファイル由来の座標は数だけ通す（ポート座標はdrawInfoEdgesでSVGのinnerHTMLへ入るため。文字列のままだと要素を差し込める）
function infoPortOf(id){   // ソースノード（インスタンス）の出力ポート（右辺中央）のワールド座標
  const n=infoGraph.nodes[id]; if(!n) return null;
  const el=inspEl.querySelector(`.iGrp[data-node="${id}"]`);
  return {x:infoCoord(n.x)+(el?el.offsetWidth:340), y:infoCoord(n.y)+(el?el.offsetHeight:120)/2};
}
function infoOutPortOf(oid,k){   // 書き出しノードの入力ポート（左辺・縦中央に3つ・色分け）
  const o=infoGraph.outs[oid]||{x:0,y:0};
  const el=infoWorldEl&&infoWorldEl.querySelector(`.iGrp[data-out="${oid}"]`);
  const h=(el&&el.offsetHeight)||160;
  return {x:infoCoord(o.x),y:infoCoord(o.y)+h/2+(INFO_SRCS.indexOf(k)-(INFO_SRCS.length-1)/2)*20};
}
function drawInfoEdges(){   // エッジ={s:ノードid,o:出力id}。同タイプは1つのoutに1本（繋ぎ替え=差し替え）。休止outへの線は薄く
  let under='', over='';   // under=ポートラベル（カードの下層）/ over=ドラッグ中のゴースト線のみ
  const edges=infoGraph.edges||[];
  // エッジは「出どころカードの子SVG」に描く=カードと同じ重なり順（前面ノードの線は前面・背面ノードの線は背面。全面前 or 全面後だと重なりで破綻するため）
  const bySrc={};
  for(const ed of edges) (bySrc[ed.s]=bySrc[ed.s]||[]).push(ed);
  for(const el of infoWorldEl.querySelectorAll('.iGrp[data-t]')){
    const id=el.dataset.node, n=infoGraph.nodes[id], list=bySrc[id];
    let svg=el.querySelector(':scope > .edgeSvg');
    if(!list||!n){ if(svg) svg.innerHTML=''; continue; }
    if(!svg){ svg=document.createElementNS('http://www.w3.org/2000/svg','svg'); svg.setAttribute('class','edgeSvg');
      svg.style.cssText='position:absolute;left:0;top:0;width:10px;height:10px;overflow:visible;pointer-events:none;';
      el.appendChild(svg); }
    let s2='';   // 座標はカード原点基準（world座標 - カード位置）
    for(const ed of list){ const pt=infoPortOf(ed.s); if(!pt) continue;
      const t=infoNodeT(ed.s), op=infoOutPortOf(ed.o,t), col=INFO_NODE_DEFS[t][1], act=ed.o===infoGraph.activeOut;
      const dx=Math.max(46,Math.abs(op.x-pt.x)/2);
      s2+=`<path d="M${pt.x-n.x},${pt.y-n.y} C${pt.x+dx-n.x},${pt.y-n.y} ${op.x-dx-n.x},${op.y-n.y} ${op.x-n.x},${op.y-n.y}" fill="none" stroke="${col}" stroke-width="2" opacity="${act?1:0.35}"/>`; }   // 切断=ポートをクリック（線自体は掴まない）
    svg.innerHTML=s2;
  }
  // 書き出しノードのポートラベル（線と同じ下層）
  for(const oid in infoGraph.outs){ const act=oid===infoGraph.activeOut;
    for(const k of INFO_SRCS){ const op=infoOutPortOf(oid,k);
      under+=`<text x="${op.x+9}" y="${op.y+3}" font-size="8.5" fill="${act?'#c8ccd4':'#7a7a82'}" style="pointer-events:none">${TL('node.'+k,INFO_NODE_DEFS[k][0])}</text>`; } }
  if(_inWire) over+=`<path d="M${_inWire.ax},${_inWire.ay} L${_inWire.x2},${_inWire.y2}" fill="none" stroke="${INFO_NODE_DEFS[_inWire.t][1]}" stroke-width="2" stroke-dasharray="5 4" style="pointer-events:none"/>`;
  infoSvg.innerHTML=under;
  infoPortSvg.innerHTML=over;
}
let _inDrag=null,_inPan=null,_inWire=null,_inZTop=10;
function infoWorldXY(e){ const r=inspEl.getBoundingClientRect(), c=infoGraph.cam;
  return {x:(e.clientX-r.left-c.x)/c.s, y:(e.clientY-r.top-c.y)/c.s}; }
inspEl.addEventListener('pointerdown',e=>{
  if(e.button===1&&!e.ctrlKey&&!e.altKey&&!e.metaKey){ e.preventDefault();   // パン=中ドラッグ（素/Shift併用可・Ctrl/Alt/Metaは無効。2D画面は素の中ボタンでスクロール）
    delete infoGraph.cam.auto;
    _inPan={x:e.clientX,y:e.clientY,cx:infoGraph.cam.x,cy:infoGraph.cam.y};
    try{inspEl.setPointerCapture(e.pointerId);}catch(_){} return; }
  if(e.button!==0) return;
  const port=e.target.closest&&e.target.closest('[data-port]');
  const oport=e.target.closest&&e.target.closest('[data-oport]');
  if(port){   // ソース側（出力）ポート: ドラッグ=接続／空きへ捨てる=はがす（Comfy/Blender/Fusion流）
    e.preventDefault(); const k=port.dataset.port, pt=infoPortOf(k);
    if(pt){ const pre=dumpDomain('info');   // 選択変更の前に控える（「選択も1動作」＝NLEと同じ流儀）
      _inSel=new Set([k]); infoSelApply(); refreshInfoCards();
      _inWire={mode:'src',k,t:infoNodeT(k),ax:pt.x,ay:pt.y,x2:pt.x,y2:pt.y,sx:e.clientX,sy:e.clientY,moved:false,pre}; drawInfoEdges();
      try{inspEl.setPointerCapture(e.pointerId);}catch(_){} } return; }
  if(oport){   // 書き出し側（入力）ポート: 既存の線を掴んだ瞬間に引き抜いて保持（空きへ捨てる=はがす／別ソースへ=繋ぎ直し）
    e.preventDefault(); const [oid,t]=oport.dataset.oport.split('|');
    const pre=dumpDomain('info');   // 引き抜き前の状態（確定時に変化があればUndoへ）
    const ed=(infoGraph.edges||[]).find(x2=>x2.o===oid&&infoNodeT(x2.s)===t);
    let ax,ay,held=null,heldIdx=-1;
    if(ed){ const sp=infoPortOf(ed.s); ax=sp?sp.x:0; ay=sp?sp.y:0; held=ed.s; heldIdx=infoGraph.edges.indexOf(ed);
      infoGraph.edges=(infoGraph.edges||[]).filter(x2=>x2!==ed); applyInfoGraph(); metaDirty=true; }
    else { const op=infoOutPortOf(oid,t); ax=op.x; ay=op.y; }
    const w=infoWorldXY(e);
    _inWire={mode:'in',oid,t,held,heldIdx,ax,ay,x2:w.x,y2:w.y,sx:e.clientX,sy:e.clientY,moved:false,pre}; drawInfoEdges();
    try{inspEl.setPointerCapture(e.pointerId);}catch(_){} return; }
  const h3=e.target.closest('h3'), nd=e.target.closest('.iGrp[data-node]');
  if(nd){ const key=nd.dataset.node, pre=dumpDomain('info');   // クリックで選択（Shift=追加/解除・選択済みノードはそのまま=グループ移動可）
    if(e.shiftKey){ _inSel.has(key)?_inSel.delete(key):_inSel.add(key); }
    else if(!_inSel.has(key)) _inSel=new Set([key]);
    infoSelApply();
    nd.style.zIndex=String(++_inZTop);                  // クリックしたノードを手前へ（重なり解決・ポートも一緒に前へ）
    { const sup=_infoSnapSup; _infoSnapSup=true;        // 選択＋アクティブ化を合わせて1ステップ（「選択も1動作」）
      if(nd.dataset.out) setActiveOut(nd.dataset.out);  // 書き出しノードはクリックでアクティブ化（他は休止=灰色）
      _infoSnapSup=sup;
      if(dumpDomain('info')!==pre) pushHist('info',pre); } }
  if(h3&&nd){ e.preventDefault();
    const grab=nd.dataset.node, keys=_inSel.has(grab)?[..._inSel]:[grab];
    _inDrag={sx:e.clientX,sy:e.clientY,items:keys.map(key=>{ const isOut=key.startsWith('out:');
      const p=isOut?infoGraph.outs[key.slice(4)]:infoGraph.nodes[key];
      return p?{key,isOut,ox:p.x,oy:p.y}:null; }).filter(Boolean)};   // 選択中なら全員まとめて移動
    try{inspEl.setPointerCapture(e.pointerId);}catch(_){} return; }
  if(!nd&&e.button===0){   // 空きから左ドラッグ=範囲選択（クリックのみ=解除）
    _inBand={x0:e.clientX,y0:e.clientY,x1:e.clientX,y1:e.clientY,add:e.shiftKey,moved:false,pre:dumpDomain('info')};
    try{inspEl.setPointerCapture(e.pointerId);}catch(_){} }
});
let _inSel=new Set();   // 選択ノード（複数可。'm1' / 'out:o1'）
function infoSelApply(){ for(const el of infoNodeEls()) el.classList.toggle('sel',_inSel.has(el.dataset.node)); }
let _inBand=null,_bandEl=null;   // 空きから左ドラッグ=範囲選択（NLE/3Dと同じマーキー）
function drawBand(){ if(!_inBand){ if(_bandEl) _bandEl.style.display='none'; return; }
  if(!_bandEl){ _bandEl=document.createElement('div');
    _bandEl.style.cssText='position:absolute;border:1px dashed var(--accent);background:rgba(129,96,227,.12);pointer-events:none;z-index:80;';
    inspEl.appendChild(_bandEl); }
  const r=inspEl.getBoundingClientRect();
  _bandEl.style.display='block';
  _bandEl.style.left=(Math.min(_inBand.x0,_inBand.x1)-r.left)+'px';
  _bandEl.style.top=(Math.min(_inBand.y0,_inBand.y1)-r.top)+'px';
  _bandEl.style.width=Math.abs(_inBand.x1-_inBand.x0)+'px';
  _bandEl.style.height=Math.abs(_inBand.y1-_inBand.y0)+'px';
}
inspEl.addEventListener('pointermove',e=>{
  if(_inPan){ infoGraph.cam.x=_inPan.cx+(e.clientX-_inPan.x); infoGraph.cam.y=_inPan.cy+(e.clientY-_inPan.y); infoCamApply(); drawInfoEdges(); return; }
  if(_inWire){ const w=infoWorldXY(e); _inWire.x2=w.x; _inWire.y2=w.y;
    if(Math.abs(e.clientX-_inWire.sx)+Math.abs(e.clientY-_inWire.sy)>4) _inWire.moved=true;
    drawInfoEdges(); return; }
  if(_inBand){ _inBand.x1=e.clientX; _inBand.y1=e.clientY;
    if(Math.abs(_inBand.x1-_inBand.x0)+Math.abs(_inBand.y1-_inBand.y0)>3) _inBand.moved=true;
    drawBand(); return; }
  if(_inDrag){ const s=infoGraph.cam.s, dx=(e.clientX-_inDrag.sx)/s, dy=(e.clientY-_inDrag.sy)/s;
    if(!_inDrag.snapped){ _inDrag.snapped=1; infoSnapshot(); }   // 移動もUndo対象（掴んだだけでは積まない）
    for(const it of _inDrag.items){ const p=it.isOut?infoGraph.outs[it.key.slice(4)]:infoGraph.nodes[it.key];
      if(p){ p.x=it.ox+dx; p.y=it.oy+dy; } }
    layoutInfoNodes(); metaDirty=true; }
});
addEventListener('pointerup',e=>{
  if(_inBand){ const b=_inBand; _inBand=null; drawBand();   // 範囲選択の確定（Shift=追加・クリックのみ=解除）
    if(b.moved){
      const x0=Math.min(b.x0,b.x1),x1=Math.max(b.x0,b.x1),y0=Math.min(b.y0,b.y1),y1=Math.max(b.y0,b.y1);
      const hit=new Set(b.add?[..._inSel]:[]);
      for(const el of infoNodeEls()){ const rc=el.getBoundingClientRect();
        if(rc.left<=x1&&rc.right>=x0&&rc.top<=y1&&rc.bottom>=y0) hit.add(el.dataset.node); }
      _inSel=hit; }
    else if(!b.add) _inSel=new Set();
    infoSelApply(); refreshOutCards(); refreshInfoCards();
    if(b.pre&&dumpDomain('info')!==b.pre) pushHist('info',b.pre);   // 選択の変化も1動作（NLEと同じ）
    _inDrag=null; _inPan=null; return; }
  if(_inWire){ const wi=_inWire; _inWire=null;
    const w=infoWorldXY(e);
    if(wi.mode==='src'){
      if(wi.moved){
        let target=null;   // 書き出しノード上/対応ポート付近 → 接続（同タイプ差し替え）
        for(const oid in infoGraph.outs){ const op=infoOutPortOf(oid,wi.t), o=infoGraph.outs[oid];
          const el=infoWorldEl.querySelector(`.iGrp[data-out="${oid}"]`);
          if((Math.hypot(w.x-op.x,w.y-op.y)<26)||(el&&w.x>=o.x-12&&w.x<=o.x+el.offsetWidth&&w.y>=o.y&&w.y<=o.y+el.offsetHeight)){ target=oid; break; } }
        if(target){
          if(!(infoGraph.edges||[]).some(ed=>ed.s===wi.k&&ed.o===target)){
            const rep=(infoGraph.edges||[]).some(ed=>ed.o===target&&infoNodeT(ed.s)===wi.t);
            infoGraph.edges=(infoGraph.edges||[]).filter(ed=>!(ed.o===target&&infoNodeT(ed.s)===wi.t));   // 同タイプは1本=差し替え
            infoGraph.edges.push({s:wi.k,o:target});
            applyInfoGraph(); metaDirty=true;
            stat(tf('msg.infoConnected','「{node}」を書き出し（{target}）へ接続{rep}しました',{node:infoNodeName(wi.t),target,rep:rep?t('word.replaced','（差し替え）'):''})); }
          else stat('既に接続されています'); }
        else {   // 空きへ捨てる=この口の線を全部はがす（Comfy/Blender/Fusion流）
          const cut=(infoGraph.edges||[]).filter(ed=>ed.s===wi.k);
          if(cut.length){ infoGraph.edges=(infoGraph.edges||[]).filter(ed=>ed.s!==wi.k);
            applyInfoGraph(); metaDirty=true;
            stat(tf('msg.infoUnplugN','「{node}」の配線を{cnt}はがしました',{node:infoNodeName(wi.t),cnt:cut.length>1?tf('word.wireCount','{n}本',{n:cut.length}):''})); } }
      }   // クリックのみ=何もしない
    } else {   // mode 'in'（書き出し側から引き抜いた線）
      if(!wi.moved){   // クリックのみ=引き抜きを取り消して元へ戻す（元の位置へ=並び順不変で空Undoを積まない）
        if(wi.held){ infoGraph.edges.splice(Math.min(Math.max(wi.heldIdx,0),infoGraph.edges.length),0,{s:wi.held,o:wi.oid}); applyInfoGraph(); metaDirty=true; } }
      else {
        let src=null;   // ソースノード上/そのポート付近 → そのソースへ繋ぎ直し
        for(const id in infoGraph.nodes){ const n=infoGraph.nodes[id];
          const el=infoWorldEl.querySelector(`.iGrp[data-node="${id}"]`); const pt2=infoPortOf(id);
          if((pt2&&Math.hypot(w.x-pt2.x,w.y-pt2.y)<26)||(el&&w.x>=n.x&&w.x<=n.x+el.offsetWidth&&w.y>=n.y&&w.y<=n.y+el.offsetHeight)){ src=id; break; } }
        if(src&&infoNodeT(src)===wi.t){
          infoGraph.edges=(infoGraph.edges||[]).filter(ed=>!(ed.o===wi.oid&&infoNodeT(ed.s)===wi.t));
          infoGraph.edges.push({s:src,o:wi.oid});
          applyInfoGraph(); metaDirty=true;
          stat(tf('msg.infoRewired','「{node}」を書き出し（{oid}）へ繋ぎ直しました',{node:infoNodeName(wi.t),oid:wi.oid})); }
        else if(src){ stat(tf('msg.infoTypeMismatch','タイプが違います（このポートは{node}用）',{node:infoNodeName(wi.t)}));
          if(wi.held) applyInfoGraph(); }
        else if(wi.held){ applyInfoGraph(); metaDirty=true; stat(tf('msg.infoUnplug','「{node}」の配線をはがしました',{node:infoNodeName(wi.t)})); }   // 空き=はがれたまま
      }
    }
    if(wi.pre&&dumpDomain('info')!==wi.pre) pushHist('info',wi.pre);   // 実際に配線が変わった時だけUndoへ
    drawInfoEdges(); _inDrag=null; _inPan=null; return; }
  _inDrag=null; _inPan=null; });
inspEl.addEventListener('wheel',e=>{ if(e.target.closest('select')) return; e.preventDefault();   // ズーム=ホイール（カーソル中心）
  if(e.ctrlKey||e.altKey||e.metaKey||e.shiftKey) return;   // 未設定の修飾+ホイールは無効（ズームは素のホイールのみ）
  const r=inspEl.getBoundingClientRect(), mx=e.clientX-r.left, my=e.clientY-r.top, c=infoGraph.cam;
  delete infoGraph.cam.auto;
  const k=e.deltaY<0?1.1:1/1.1, ns=Math.max(0.4,Math.min(2.2,c.s*k)), f=ns/c.s;
  c.x=mx-(mx-c.x)*f; c.y=my-(my-c.y)*f; c.s=ns; infoCamApply(); drawInfoEdges(); },{passive:false});
inspEl.addEventListener('contextmenu',e=>{
  if(/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName||'')) return;   // 入力欄はブラウザ標準メニュー（コピー/貼り付け）を通す
  e.preventDefault();
  const nd=e.target.closest('.iGrp[data-node]');
  if(nd) return;   // ノード上の右クリックメニューは廃止（複製=Ctrl+C/V・削除=X で統一）
  const w=infoWorldXY(e), wx=w.x, wy=w.y;
  showMenu(e.clientX,e.clientY,[
    ...Object.keys(INFO_NODE_DEFS).map(k=>[
      tf('ctx.addInfoNode','＋ {node} ノード',{node:infoNodeName(k)}),()=>addSrcNode(k,wx,wy)]),
    [t('ctx.addOutNode','＋ 書き出しノード'),()=>addOutNode(wx,wy)],
  ]);
});
function addSrcNode(t,x,y,copyFrom){   // 新規/複製=独立したデータ箱（複製は中身ごとコピー・カバーは画像参照もコピー）
  infoSnapshot();
  const id=t.slice(0,1)+(++infoGraph.nseq);
  const src=copyFrom&&infoGraph.nodes[copyFrom];
  infoGraph.nodes[id]={t,x,y,data:src?structuredClone(src.data):defInfoData(t)};
  if(t==='cover'&&copyFrom&&_coverHandles[copyFrom]) _coverHandles[id]=_coverHandles[copyFrom];
  _inSel=new Set([id]); layoutInfoNodes(); infoSelApply(); metaDirty=true;
  stat(tf('msg.infoNodeAdded','{node}ノードを{action}しました',{node:infoNodeName(t),action:copyFrom?TL('word.duplicated','複製'):TL('word.added','追加')})); return id; }
function deleteSrcNode(id){ const n=infoGraph.nodes[id]; if(!n) return;
  if(_pvPlay&&_pvPlay.id===id) stopPrevPlay();
  infoSnapshot();
  delete infoGraph.nodes[id]; delete _coverHandles[id];
  { const c=_coverImgs.get('ig:'+id); if(c&&c.bmp&&c.bmp.close) try{ c.bmp.close(); }catch(_){}
    _coverImgs.delete('ig:'+id); }   // デコード済みカバー画像も解放（複製/削除の繰り返しでのメモリリーク防止）
  infoGraph.edges=(infoGraph.edges||[]).filter(ed=>ed.s!==id);
  _inSel.delete(id);
  applyInfoGraph(); layoutInfoNodes(); metaDirty=true; stat('ノードを削除しました'); }
setInterval(()=>{ if(nodeColMode==='info') drawInfoEdges(); },400);   // カード高さの変化（カバー画像読込等）に追従
layoutInfoNodes(); applyInfoGraph();
document.getElementById('iMapCheck').addEventListener('click',()=>mapCheckPanel.open());
document.getElementById('iRating').addEventListener('click',()=>ratingPanel.open());
function exportFromInfo(){   // INFO の［カスタム曲書き出し］・ファイルメニューの「カスタム曲を書き出す…」。必須項目（出力先/フォルダー名/音源/ノーツかライト）が揃うまで書き出しは止める
  flushFlatEdits();   // 未反映の3D編集（リンクの子の中身も）を確定してから見る＝実際に書き出す難易度（exportMap は先に stashCurrentDiff する）と同じ判定
  const miss=exportReadiness().filter(x=>x.req&&!x.ok);
  if(miss.length===1&&miss[0].body){ showErr(exportEmptyMsg()); return; }
  if(miss.length){ showErr(tf('msg.exportMissing','書き出せません: {list} が足りません',{list:miss.map(m=>m.label.replace(/（.*/,'').replace(/ \(.*/,'')).join(t('word.listSep','・'))})); return; }
  const fEl=infoWorldEl.querySelector(`.iGrp[data-out="${infoGraph.activeOut}"] .oForceEgg`);
  exportMap(!!(fEl&&fEl.checked)); }
document.getElementById('iExport').onclick=exportFromInfo;
// ---- ノーツ色スウォッチ（設定グループ。クリック→カラーピッカー→3D/2Dへ即反映） ----
function laserSwSvg(col){ return `<svg viewBox="0 0 64 64"><rect x="8" y="8" width="48" height="48" rx="11" fill="${safeHex(col)}"/><rect x="28" y="16" width="8" height="32" rx="3" fill="#fff"/></svg>`; }   // 縦ビーム=レーザー
setInterval(refreshInspector,400);
// 重複チェックのチップ（左下・chartInfoの真上・400ms間隔で再スキャン）
{ const dupEl=document.getElementById('dupChip');
  dupEl.addEventListener('click',e=>{ const a=e.target.dataset.act;
    if(a==='np') dupJumpItem('n',-1); else if(a==='nn') dupJumpItem('n',1);
    else if(a==='lp') dupJumpItem('l',-1); else if(a==='ln') dupJumpItem('l',1); });
  let _dupKey='';
  setInterval(()=>{
    scanDups();
    const n=dupNoteSet.size, l=dupLightSet.size;   // 箇所(グループ数)ではなく重複している「個数」を表示（＝偶数になる）
    if(!n&&!l){ if(dupEl.style.display!=='none'){ dupEl.style.display='none'; _dupKey=''; } return; }
    const key=n+'|'+l;
    if(key!==_dupKey){ _dupKey=key;
      dupEl.innerHTML=(n?`⚠ ${escHtml(t('ui.dupNotes','重複ノーツ'))} <b>${n}</b><span class="dj" data-act="np">‹</span><span class="dj" data-act="nn">›</span>`:'')
        +(n&&l?'<span style="color:#5a5a5a;padding:0 4px">｜</span>':'')
        +(l?`⚠ ${escHtml(t('ui.dupLights','重複ライト'))} <b>${l}</b><span class="dj" data-act="lp">‹</span><span class="dj" data-act="ln">›</span>`:'');
      dupEl.style.display='flex'; }
    dupEl.style.left='14px'; dupEl.style.bottom='14px'; dupEl.style.top='auto';   // 一番左下（#main=3D編集ペインの左下に固定。chartInfoは右インスペクタへ移設済みのため基準にしない）
  },400); }
function fmt(s){ s=s||0; return `${Math.floor(s/60)}:${Math.floor(s%60).toString().padStart(2,'0')}`; }
let pv4On=false, _PV4=null, _pv4Hist=-1, _pv4HU=null, _pv4HR=null, _pv4Tempo='', _pv4Col='';   // _pv4Tempo＝最後に渡したテンポの指紋（pv4TempoSig）・_pv4Col＝色の指紋（pv4ColorSig）
// _pv4Hist＝最後に渡した時の履歴の数（-1＝次のフレームで必ず作り直す）・_pv4HU/_pv4HR＝その時の取り消し／やり直しの列の一番上の項目（参照）
async function setPv4Mode(v){
  if(v){
    if(!_PV4){ try{ _PV4=await import('../../preview-v4/preview-v4.js?v='+Date.now()); }
      catch(e){ showErr(tf('msg.v2EngineFail','V2エンジンの読込に失敗: {err}',{err:e&&e.message||e})); return; }
      _PV4.init(document.getElementById('pv4host')); } }
  pv4On=v;
  const h=document.getElementById('pv4host'); if(h) h.style.display=v?'block':'none';
  if(_PV4){ _PV4.setActive(v); if(v){ pv4SyncEnv(); pv4Push(); _PV4.setVisible(pvShowNotes,pvShowLights); if(_PV4.setStructVisible) _PV4.setStructVisible(pvShowStruct); if(_PV4.setAmbient) _PV4.setAmbient(pvShowAmbient); if(typeof applyPvSettings==='function') applyPvSettings(); } }   // preview設定(bloom/ambient等)を反映
  const b=document.getElementById('pvVisV4'); if(b) b.classList.toggle('on',v);
  pvFinderVis();
}
// ArcViewer対応の13環境（ARCのsupportedEnvironments順＝customenvironment index）。V2の書き出しJSONと同一集合。
const PV_ENVS=['DefaultEnvironment','OriginsEnvironment','TriangleEnvironment','NiceEnvironment','BigMirrorEnvironment','DragonsEnvironment','KDAEnvironment','MonstercatEnvironment','PanicEnvironment','TimbalandEnvironment','FitBeatEnvironment','LinkinParkEnvironment','KaleidoscopeEnvironment'];
function pv4EnvOf(){
  const e=(infoBase&&infoBase._environmentName)||'';   // 曲(MEDIA)のステージは読まない＝設定ノードのenvのみ。無ければDefault
  return e||'DefaultEnvironment';
}
function pv4SyncEnv(){ if(_PV4&&_PV4.setEnvironment) _PV4.setEnvironment(pv4EnvOf()); }
function pv4NjsOf(){ return njsOffCur().njs; }   // 現在の難易度の飛来速度（編集/取得済みnjsCfg→無ければ既定）をプレビューへ反映
function pv4Push(){   // 現難易度のフラット配列をV2へ（編集で再呼び出し）
  if(!_PV4) return;
  // 環境同期はここ（配置ごと）ではやらない＝毎ノート再ロードの「消える」嵐を防ぐため。
  // 環境の追従は applyInfoGraph(曲/環境確定時) と setPv4Mode(切替時) の pv4SyncEnv に一本化。
  // テンポの表（基準のBPM＋tempoParts の複製）も渡す＝プレビューの拍→秒を beatToTimeTM と同じ式にする（時計は beatToTimeTM・aTime の秒）
  _PV4.setData({notes,bombs,walls,arcs,chains,lights:lightEvents,bpm:BPM,tempoParts:tempoParts.map(p=>({beat:p.beat,bpm:p.bpm})),njs:pv4NjsOf(),njsOffset:njsOffCur().offset,songDur,
    ...pv4Colors()});   // ノーツ/レーザー色をV2へ同期
  _pv4Hist=undoStack.length+redoStack.length*1000; _pv4HU=pv4HistTop(undoStack); _pv4HR=pv4HistTop(redoStack); _pv4Tempo=pv4TempoSig(); _pv4Col=pv4ColorSig();
}
// PREVIEW に渡す色（ノーツ・ライト・ブーストの6色）と、その指紋。色の選択画面のスウォッチ・ツールバーの色の箱（setNoteColorHex 等）は履歴を通らずに色を変える＝
// 履歴・テンポの指紋では拾えない。pv4Frame が指紋の違いを見て、色だけを入れ替える（setColors＝物・ライトは作り直さない。円のドラッグ中は毎フレーム変わり得る）。
// 渡す色を足したら両方に足すこと
function pv4Colors(){ return {noteRed:RED,noteBlue:BLUE,laserRed:LRED,laserBlue:LBLUE,laserRedB:LRED_B,laserBlueB:LBLUE_B}; }
function pv4ColorSig(){ return RED+','+BLUE+','+LRED+','+LBLUE+','+LRED_B+','+LBLUE_B; }
// 履歴が最後に渡した時のままか。数だけでは足りない＝深さの上限（HIST_MAX）に達した後は、積むたびに一番古い項目が押し出されて数が変わらない
//（512 回を超えて編集を続けると PREVIEW が古いまま残った）。積む・戻す・やり直す・取り消す（linkTxCancel）・捨てる（pop）のどれでも、
// 一番上の項目か数のどちらかが変わる＝履歴を変える所に手を入れずに拾える（新しく履歴をいじる所を足しても漏れにくい）。参照の比べ＝毎フレーム軽い
function pv4HistTop(a){ return a.length?a[a.length-1]:null; }
function pv4HistSame(){ return _pv4Hist===undoStack.length+redoStack.length*1000&&_pv4HU===pv4HistTop(undoStack)&&_pv4HR===pv4HistTop(redoStack); }
// テンポの指紋（基準のBPM＋テンポパート）。BPM の欄・曲データの読み込み等は履歴を通らずにテンポを変える＝履歴の数だけでは作り直しを拾えない。
// 中身（拍・BPM）で作る＝その場の書き換え（setTempoPartBpm）も拾う。テンポパートは数十個まで＝毎フレーム作っても軽い
function pv4TempoSig(){ let s=''+BPM; for(const p of tempoParts) s+='|'+p.beat+','+p.bpm; return s; }
function pvFinderVis(){ const f=document.getElementById('pvFinder');
  const ext=pv4On;
  if(f) f.style.display=ext?'none':''; }
function pv4Frame(){ if(!pv4On||!_PV4) return;
  if(!pv4HistSame()||pv4TempoSig()!==_pv4Tempo) pv4Push();   // 編集（履歴の数か一番上の項目）かテンポが変わったら作り直す
  else if(pv4ColorSig()!==_pv4Col){ _PV4.setColors(pv4Colors()); _pv4Col=pv4ColorSig(); }   // 色だけ変わった（MEDIA・REPLAY の間に変えた時も PREVIEW へ戻った最初のフレームで）
  _PV4.frame(playing?aTime():beatToTimeTM(cur), playing); }
let _tickErrAt=0;
function tick(){   // 1フレームの例外で描画ループごと死なない（=アプリが固まらない）。エラーは表面化させて継続
  try{ _tick(); }
  catch(err){ console.error('tickエラー:',err);
    if(performance.now()-_tickErrAt>5000){ _tickErrAt=performance.now();
      try{ showErr(tf('msg.drawErr','描画エラーが発生しました（動作は継続）: {err}',{err:err&&err.message||err})); }catch(_){}}
    requestAnimationFrame(tick); }   // 本体末尾のRAF登録に到達していないので自前で継続
}
function _tick(){
  if(opMode==='cm') cmInput.tick();   // 向きの同時押しの猶予・飛ぶカメラの移動
  if(hdGrab) headEdge();   // 目盛りをつかんだまま端にいる間、窓を送る
  if(rpLink) rpFollow();   // REPLAY とつないでいる間: リプレイの時刻へ（NLM の曲の音・通過音・メトロノーム・曲末の繰り返しは無し）
  else if(playing){ cur=timeToBeatTM(aTime());
    if(cur>prevPlayBeat){ let hit=false;
      for(const n of notes){ if(n.beat>prevPlayBeat&&n.beat<=cur&&layerVisible('n',n._tr||0)){ hit=true; break; } }   // ミュート/ソロ対象外のレーンは通過音を鳴らさない
      if(!hit) for(const c4 of chains){ if(c4.b>prevPlayBeat&&c4.b<=cur&&layerVisible('n',c4._tr||0)){ hit=true; break; } }   // チェーンは頭ノーツ通過で鳴る（ヘルバ様指摘: 無音だった）
      if(hit) blip();
      const mn=metroNode();
      if(mn&&mn.data&&mn.data.on&&Math.floor(cur)>Math.floor(prevPlayBeat)){   // 拍頭（整数拍）をまたいだ
        metroTick(); metroFlashMs=performance.now(); } }
    prevPlayBeat=cur;
    { const _mend=msegs().reduce((m,sg)=>Math.max(m,beatToTimeTM(sg.beat)+sg.dur),0);   // 曲末（最後のセグメント末尾）で自動リピート
      if(_mend>0&&aTime()>=_mend-0.03){ pause(); if(opMode==='cm'){ cur=timeToBeatTM(_mend); offset=_mend; } else { cur=0; offset=0; prevPlayBeat=-1; play(); } } } }   // ChroMapper モードは曲の終わりで止まる
  // ジャンプのイージング（停止中のみ。介入検知=前フレームと違うcurなら他操作が動かした→中断）
  if(playing) curAnim=null;
  else if(curAnim){
    if(cur!==curAnim.last) curAnim=null;
    else{ const p=Math.min(1,(performance.now()-curAnim.start)/curAnim.dur);
      cur=curAnim.from+(curAnim.to-curAnim.from)*(1-Math.pow(1-p,3));   // ease-out
      offset=beatToTimeTM(cur); curAnim.last=cur; if(p>=1) curAnim=null; } }
  // 音声出力レイテンシ補正 + 手動AVオフセット: 再生中は「耳に届いている時刻」に映像を合わせる
  const latB=(playing&&!rpLink)?(((actx.outputLatency||actx.baseLatency||0)+avOffset/1000)*bpmAtBeat(cur)/60):0;   // 微小量の近似でOK（viewBeatと同じ理由）。REPLAY とつないでいる間は0
  const curV=(playing&&!rpLink)?Math.max(playStartB,cur-latB):cur;   // 補正は開始拍を下回らない（再生開始時に一瞬後退して見えるのを防止）。REPLAY とつないでいる間はリプレイの側で前へ戻すこともある＝開始拍で止めない
  // 3Dビューの原則（2026-07-14改）: 配置モード=再生中はビューがヘッドに追走＝世界がスクロール（vwB=nullの定点機構）。編集モード=カメラと再生ヘッドは非連動＝ビューは固定しヘッドだけが動く（ヘルバ様指定）
  if(vwB!=null&&playing&&camMode!=='edit'){ if(vwPlayD==null) vwPlayD=cur-vwB;
    vwB=Math.max(0,curV-vwPlayD); }             // 編集モードはvwB固定＝ヘッド非追従（配置モードはvwB=nullで別機構により追従）
  const viewB=(vwB!=null)?vwB:curV;             // 3Dワールドの表示アンカー（座標の基準。再生中は下の追走でvwBがヘッドに追随＝世界スクロール）
  let vLo=curV-24, vHi=curV+24;   // 両モード共通=再生ヘッド±24拍のみ描画（過去24拍超は消え、未来が順次現れる・ヘルバ様指定 2026-07-13）
  playFrame.position.z=(curV-viewB)*ZPB;        // 再生ヘッド（赤枠/床線/◆）はアンカー基準で画面内を移動（追従時はz=0）
  if(camMode==='place') lockBeat=viewBeat();   // 配置モード=赤の再生ラインに配置グリッドを追従（ノーツ/ライト共通＝ライトはplaceMode=falseだが同じ拍に置けるようlockBeatを更新・ヘルバ様指定 2026-07-13）
  // 編集モードはマウスの拍へ配置グリッドを追従。マス上にいる間は pointermove 側(placeMode&&ghostCell)で
  // hoverBeat が凍結されるので、そのまま拍が固定される＝マスのXY選びで拍が飛ばない。
  // ※旧実装は setPlaceMode(true) の瞬間にしか lockBeat を更新せず、セレクトツールで持ち替えて再ロックする前提だった。
  //   セレクト廃止で解除手段が消え「一度ロックしたら黄ラインもグリッドも動かない」状態になっていた（ヘルバ様報告 2026-07-17）
  else if(placeMode&&!lightMode&&!wallStage&&!ghostCell&&!wallHoverCell&&hoverBeat!=null) lockBeat=snapV(hoverBeat);   // 段階式の壁を調整中(wallStage)は拍を動かさない
  autoFlipTick();   // 置いたら向きを反転（オンで自動の向きのままなら、置く位置が動いた時に次の向きを求め直す）
  // 黄色ライン: 編集モード中はロック拍（=マウス追従）に表示、通常時はマウス追従
  if(camMode==='place'){ mouseLine.visible=false; }   // 配置モード=赤の再生ラインに固定配置。黄ラインは非表示（ヘルバ様指定 2026-07-13）
  else if(placeMode){ mouseLine.visible=true; mouseLine.position.z=(lockBeat-viewB)*ZPB; }
  else { const hb2=hoverBeat??tlHoverBeat;   // NLE/Musicホバー中も3D側に黄ラインを出す（双方向共有）
    mouseLine.visible=hb2!=null; mouseLine.position.z=((hb2??viewB)-viewB)*ZPB; }
  if(wallGhost.visible) updateWallGhost();
  editGroup.visible=placeMode;   // グループ自体は表示（cellPlanesのレイキャスト/ゴースト用）
  // 黄色の12マス枠は黄ライン（=マウス拍）に付ける＝どのマスへ置くのか見て分かる（ヘルバ様指定 2026-07-17）。
  // editGroup は placeMode 時 lockBeat の位置＝mouseLine と同じzなので、表示するだけで黄ラインに乗る。
  // 配置モードは「赤ライン＋自由追従ゴースト」で置く流儀なので従来どおり出さない（黄ライン自体も非表示）
  { const showGrid=(camMode!=='place');
    for(const g of editGridVis) g.visible=showGrid; }
  if(lightMode&&lightHover) lightGhost.position.z=(lightHover.beat-viewB)*ZPB;
  // レーン名は黄色ライン（マウス位置）に追従。ライン非表示時は再生ヘッド付近
  { const lblZ=(mouseLine.visible?mouseLine.position.z:0)-0.55;
    for(const sp of laneNameSprites) sp.position.z=lblZ; }
  editGroup.position.z=placeMode?(lockBeat-viewB)*ZPB:((hoverBeat??viewB)-viewB)*ZPB;
  // 直前ノーツの補助グリッド: 配置モード=赤の再生ヘッド基準 / カメラ固定モード=黄色の配置枠(lockBeat)基準。再生中は非表示
  { const rb=(!auxShow||playing||lightMode)?null:(camMode==='place'?curV:(placeMode?lockBeat:null));
    auxGroup.visible=rb!=null;
    if(rb!=null){ auxGroup.position.z=(rb-viewB)*ZPB; updateAuxPrev(rb); } }
  // 配置モードはcellPlanesが毎フレーム赤ラインへ動くので、ゴーストもマウス直下で毎フレーム更新＝モード切替直後(マウス静止)でも即表示され、Fの色反転が見える（ヘルバ様報告の修正）
  if(placeMode&&camMode==='place'&&!box&&!orbitDrag&&!wallStage&&hoverPane==='main'){ raycaster.setFromCamera(pointer,camera); refreshHoverVisuals(); }
  if(lightMode&&camMode==='place'&&!box&&!orbitDrag&&hoverPane==='main'){ raycaster.setFromCamera(pointer,camera); refreshLightHover(); }   // ライトも配置モードは毎フレーム更新＝赤パネル(再生ヘッド)の拍にゴースト/配置が追従（ノーツと同仕様・ヘルバ様指定 2026-07-13）
  // objects
  updateGizmo();
  syncGizmoHot();   // つかむ矢印を明るく
  updateHoverBox();   // マウス直下のノーツ/ライトを黄色枠で囲う
  syncOverHide();     // 上書きの予告の間だけ、前の物を描かない
  updateChainCpSlide();   // チェーン曲率スライダー（選択箱の上に追従）
  updateArcEditSlide();   // アークのmu/tmu/巻き方向パネル（選択箱の上に追従）
  updateChainOverlay();
  ensureSelPool(selection.size); let si=0;
  // ライトの分は画面に出せるチップの数（CHIP_MAX）まで＝それ以上は使われない（2026-10-27。以前は曲全体の重複ライトの数だけ作り、重複ライトが数千ある譜面で
  // 3Dの部品が数千個増え、three.js が毎フレーム全部の行列を計算して1フレーム0.1〜0.2秒かかっていた）
  ensureDupPool(dupNoteSet.size+dupChainCells.size+Math.min(dupLightSet.size,CHIP_MAX)); let di=0;   // 重複の黄色枠（ノーツ/ボム+チェーン頭尾+ライトチップ共用プール。チェーンは最大2マスぶん余分に確保）
  swingPendingFlush();   // 選択中に向き/色を変えたノーツが選択から外れたら判定
  if(_swingScanned!==notes) swingWarnScanAll();   // 開いた・難易度を替えた・Undo で戻した（ノーツの並びが入れ替わった）＝全部を調べ直す（音は出さない）
  if(swingWarnSet.size&&performance.now()-_swingRecheckAt>300) swingWarnRecheck();   // 赤枠のノーツを直したら消す（定期再判定）
  ensureSwingPool(swingWarnSet.size); let wi=0;
  const rpMap=(!lightMode&&rpMarksOn())?rpMarksMatch().map:null; let ri=0, xi=0;   // REPLAY の点を重ねている間: 合った物の輪（点の段の色）・ミスの ✕
  for(const m of meshes){ const o=m.obj;
    let head, tail;
    if(o.kind==='note'||o.kind==='bomb'){ head=o.beat; tail=o.beat; m.group.position.z=(o.beat-viewB)*ZPB;
      const dts=beatToTimeTM(curV)-beatToTimeTM(o.beat);
      if(o.kind==='note'){ const bm=m.group.userData.body;                    // 白枠（判定面）通過直後の一瞬だけ発光。LIGHT編集中は編集ビューのノーツを減光
        if(bm) bm.material=(playing&&dts>=0&&dts<0.16)?NOTE_MATS_HOT[o.c===0?0:1]:(o._ghost?NOTE_MATS_GHOST[o.c===0?0:1]:((objLockedN(o))?NOTE_MATS_DIM[o.c===0?0:1]:mat(o.c))); }   // 配置前(ペースト追従)=ゴースト半透明／LIGHT編集・ロックは減光
      { const gone=dts>=0.16;                                                 // 発光が終わったらプレビューからは消す（停止中も=通過済みは常に非表示。編集ビューには残る）
        if(m.group.userData._pvGone!==gone){ m.group.userData._pvGone=gone;
          m.group.traverse(c=>{ if(gone) c.layers.disable(5); else c.layers.enable(5); }); } } }
    else if(o.kind==='wall'){ head=o.beat; tail=o.beat+o.dur; m.group.position.z=(o.beat-viewB)*ZPB;
      { const gone=(curV-(o.beat+(o.dur||0)))>=0.5;                           // 壁は白枠を抜けてから半拍でプレビューから消す（停止中も。編集ビューには残る）
        if(m.group.userData._pvGone!==gone){ m.group.userData._pvGone=gone;
          m.group.traverse(c=>{ if(gone) c.layers.disable(5); else c.layers.enable(5); }); } } }
    else if(o.kind==='chain'){ head=o.b; tail=o.tb; m.group.position.z=(o.b-viewB)*ZPB;
      const dts=beatToTimeTM(curV)-beatToTimeTM(o.b);                                             // 頭ノーツ通過直後の一瞬だけ発光（ノーツと同じ演出・ヘルバ様指摘: 無反応だった）
      const bm=m.group.userData.body;
      if(bm) bm.material=(playing&&dts>=0&&dts<0.16)?NOTE_MATS_HOT[o.c===0?0:1]:(o._ghost?NOTE_MATS_GHOST[o.c===0?0:1]:((objLockedN(o))?NOTE_MATS_DIM[o.c===0?0:1]:mat(o.c))); }
    else { head=o.b; tail=o.tb; m.group.position.z=(o.b-viewB)*ZPB; }
    m.group.visible=tail>=vLo&&head<=vHi;
    if(!lightMode&&selection.has(o)&&m.group.visible){ const sb=selPool[si++]; sb.visible=true;   // LIGHTING中はノーツの選択枠を出さない（Undo等で選択が復活すると光レーンの上に浮く・2026-07-18）
      { const colHex=((o.kind==='chain'&&chainSelPart==='child')||o.kind==='arc')?0x55aaff:0x50ffb8;   // 子選択チェーン・アーク=青枠 / 他=緑枠
        sb.children[0].material.color.setHex(colHex); sb.children[1].material.color.setHex(colHex); }
      fitBoxTo(sb,o,m); }
    if(!lightMode&&(o.kind==='note'||o.kind==='bomb')&&dupNoteSet.has(o)&&m.group.visible&&di<dupPool.length){   // 重複=一回り大きい黄色枠（LIGHTING中は出さない）
      const db2=dupPool[di++]; db2.visible=true;
      db2.position.copy(m.group.position);
      db2.rotation.z=(o.kind==='note'&&o.d>=4&&o.d<=7)?Math.PI/4:0;
      db2.scale.set(1.3,1.3,o.kind==='note'?NOTE_THIN+0.18:1.3); }
    else if(!lightMode&&o.kind==='chain'&&dupNoteSet.has(o)&&m.group.visible){   // チェーン重複=衝突している頭/尾のマスに黄色枠（LIGHTING中は出さない）
      for(const cell of (dupChainCells.get(o)||[])){ if(di>=dupPool.length) break;
        const db2=dupPool[di++]; db2.visible=true;
        const [px,py]=cellPos(cell.x,cell.y);
        db2.position.set(px,py,m.group.position.z+(cell.beat-(o.b||0))*ZPB);
        db2.rotation.z=0;
        db2.scale.set(1.3,1.3,NOTE_THIN+0.18); } }
    if(!lightMode&&o.kind==='note'&&swingWarnSet.has(o)&&m.group.visible&&wi<swingPool.length){   // 同じ向きの連続=赤枠（重複の黄色枠より一回り大きい）
      const wb=swingPool[wi++]; wb.visible=true;
      wb.position.copy(m.group.position);
      wb.rotation.z=(o.d>=4&&o.d<=7)?Math.PI/4:0;
      wb.scale.set(1.5,1.5,NOTE_THIN+0.3); }
    if(rpMap&&m.group.visible&&ri<RP_RING_MAX&&(o.kind==='note'||o.kind==='bomb'||o.kind==='chain')){ const r=rpMap.get(o); if(r){ rpRingPlace(ri,o,m,r); if(r.tier==='miss') rpCrossPlace(xi++,rpRingPool[ri]); ri++; } } }
  for(;wi<swingPool.length;wi++) swingPool[wi].visible=false;
  for(let i=ri;i<rpRingPool.length;i++) rpRingPool[i].visible=false;
  for(let i=xi;i<rpCrossPool.length;i++) rpCrossPool[i].visible=false;
  // 段階式壁の寸法矢印は、上のループで壁の group.z が (o.beat-viewB) へ更新された「後」に位置を取り直す。
  // pointermove時だけの更新では、viewB が動いたフレームで矢印だけ前の位置に取り残される（ヘルバ様報告「一瞬変な場所に←が出る」2026-07-18）
  if(wallStage) updateWallDimArrows();
  for(let i=si;i<selPool.length;i++) selPool[i].visible=false;
  // 2つ以上選択で全体を囲む枠（矢印と同じAABB＝ぴったり一致）。ライトも同じ枠を出す（ヘルバ様指定）＝
  // AABBは updateGizmoLight が gizmoCenter/gizmoHalf に入れているので、見る選択数だけモードで切り替える
  { const nSel=lightMode?lightSelection.size:selection.size;
    if(gizmoValid&&nSel>=2){ const pad=0.1;
      groupSelBox.position.copy(gizmoCenter);
      groupSelBox.scale.set(gizmoHalf.x*2+pad,gizmoHalf.y*2+pad,gizmoHalf.z*2+pad);
      groupSelBox.visible=true; }
    else groupSelBox.visible=false; }
  // beat lines + numbers（濃さ・太さは環境設定の「床の拍の線」＝BEAT_LINES）
  if(_beatLineSub!==beatLine){ _beatLineSub=beatLine; for(const m of [...subPool,...laneSubPool]) m.material.color.setHex(BEAT_LINES[beatLine].sub); }
  let idx=0; const startB=Math.floor(vLo);
  for(let bn=startB; bn<=Math.ceil(vHi)&&idx<beatPool.length; bn++){ if(bn<vLo) continue; if(bn>vHi) break;
    const z=(bn-viewB)*ZPB;
    const b=beatPool[idx]; b.visible=true; b.position.set(NOTE_DX,FLOOR_LINE_Y,z); const down=(((bn%4)+4)%4)===0;
    const k=down?'down':'beat', ln=BEAT_LINES[beatLine][k]; b.material.color.setHex(ln[0]); b.scale.z=BEAT_LINE_W[k];
    const lb=laneBeatPool[idx]; lb.visible=true; lb.position.y=FLOOR_LINE_Y; lb.position.z=z;
    lb.material.color.setHex(ln[1]); lb.scale.z=BEAT_LINE_W[k];
    const s=numPool[idx]; if(bn>=0){ s.visible=true;
      const tx=numTex(bn);
      if(s.material.map!==tx){ const had=!!s.material.map; s.material.map=tx; if(!had) s.material.needsUpdate=true; }
      s.rotation.y=Math.PI;   // 常に通常視点（camera.x<0側）の向きで固定（反対側から見ても反転しない=ヘルバ様指示）
      s.position.set(-NUMX, 0.022, z); } else s.visible=false;
    idx++; }
  for(;idx<beatPool.length;idx++){ beatPool[idx].visible=false; numPool[idx].visible=false; laneBeatPool[idx].visible=false; }
  numStrip.position.x=-NUMX;   // 灰色バーも左右フリップしない（通常視点側=ノーツとライトの間）
  numStrip.position.z=playFrame.position.z;     // クリック判定帯も数字と同じくヘッド±20拍に追従（右側が押せなくなる回帰の修正）
  updateSpecBand(curV,viewB);   // 帯の位置もここで決める（拍と同じワールド座標に固定＝再生ヘッドには連動させない）。曲未解析時は元の単色のまま
  playDiamond.position.x=numStrip.position.x;   // ◆は常に拍番号レーンの上
  // 3Dビューのマーカー: NLEのレイヤークリップと完全同期（4サブレーンの薄板・クリップ色・S/M反映）
  let mi=0;
  if(sections.length){
    const mkSide=1;   // 常に拍番号の反対側で固定（視点によるフリップ廃止・通常視点=camera.x<0基準）
    for(const s of sections){ const t=s.track||0; if(t>=laneCountOf(secLk(s))) continue;
      if(!layerVisible(secLk(s),t)) continue;              // ミュート/ソロは3Dでは非表示
      const e0=s.beat||0, e1=e0+(s.len||4);
      if(e1<vLo||e0>vHi||mi>=markerPool.length) continue;
      const mp=markerPool[mi++]; mp.visible=true;
      mp.position.set(mkSide*(mkBaseX()+((laneCount()-1)/2-rowOf(secLk(s),t))*0.20),0,0);     // 上段レーンほど外側=NLEと同じ並び
      const col=stripColOf(s);                              // NLEのクリップボックスと同じ色
      const u=mp.userData; u.mat.color.set(col);
      const z0=Math.max((e0-viewB)*ZPB,(vLo-viewB)*ZPB), z1=Math.min((e1-viewB)*ZPB,(vHi-viewB)*ZPB);
      u.bar.position.z=(z0+z1)/2; u.bar.scale.z=Math.max(z1-z0,0.01);
      u.label.material.map=markNameTex(s.label);
      u.label.rotation.y=Math.PI;   // 常に通常視点（camera.x<0側）の向きで固定（反転しない）
      u.label.position.set(0,0.035,(z0+z1)/2);
    } }
  for(;mi<markerPool.length;mi++) markerPool[mi].visible=false;
  // タイムラインマーカー（NLEマーカー帯と同期・白◆+床ライン+名前）
  let tmi=0;
  for(const m of markers){ if(m.beat<vLo||m.beat>vHi||tmi>=tmPool.length) continue;
    const g=tmPool[tmi++]; g.visible=true;
    g.position.z=(m.beat-viewB)*ZPB;
    const tx=tmNameTex(m.name||'');
    const lb=g.userData.lb;
    if(lb.material.map!==tx){ const had=!!lb.material.map; lb.material.map=tx; if(!had) lb.material.needsUpdate=true; } }
  for(;tmi<tmPool.length;tmi++) tmPool[tmi].visible=false;
  // ライトイベント（形状=明るさエンベロープの立体チップ）
  // ブースト配色プレビュー: 各ライトを「自分の拍以前の最新Boost」で判定して固定表示＝マウスで色は変わらない（ヘルバ様指定 2026-07-13）。lightEventsは拍昇順なので通過順にブースト状態を更新
  let ei=0, _curBoost=false;
  const _lastByLane={};                        // 数字表示の間引き用（値変化 or 1拍以上空いた時だけ）
  for(const ev of lightEvents){
    const db=ev.beat-viewB; if(ev.beat>vHi) break;
    if(ev.et===5) _curBoost=(ev.i>0);          // Boostイベント通過＝以降のライトチップに反映（範囲外の前方Boostも含めて正しく積算）
    const pl=_lastByLane[ev.et];
    const numShow=!pl||pl.i!==ev.i||(pl.f??1)!==(ev.f??1)||ev.beat-pl.beat>=1;
    _lastByLane[ev.et]=ev;
    if(ev.beat<vLo) continue;
    if(lightHiddenEv(ev)) continue;             // Chroma中のBOOSTはレーンごと隠す（ヘルバ様指定）
    if(!layerVisible('l',ev._tr||0)) continue;   // ミュート中レーンのライトチップは表示しない
    const li=laneIdxByType[ev.et]; if(li===undefined) continue;
    ensureChips(ei+1); if(ei>=chipPool.length) break;
    const mch=chipPool[ei]; mch.visible=true;
    mch.position.set(LANE_X0+li*LANE_DX,0.02,db*ZPB);
    const kind=chipKindOf(ev.et,ev.i), colHex=chipColorOf(ev.et,ev.i,evChroma(ev),_curBoost), u=mch.userData;
    u.ev=ev;   // チップ→元イベントの逆引き（lightUnderのレイキャスト用。プールの使い回しがあるので毎フレーム貼り直す）
    u.body.geometry=CHIP_GEOS[kind]||CHIP_GEOS.on;
    const evSel=lightSelection.size>0&&lightSelection.has(ev);   // 必ずboolean（0だとthree.jsが描画してしまう）
    u.mat.color.setHex(colHex);
    u.mat.emissive.setHex(colHex).multiplyScalar(0.4);                            // 中身はそのまま見せる
    u.mat.opacity=(kind==='off'?0.6:1)*(objLockedL(ev)?0.4:1);                        // Noteモード中は暗く／ロック中レーンはさらに暗く
    u.edge.visible=evSel;                                                          // 選択=緑の輪郭線
    if(evSel) u.edge.geometry=chipEdges(kind);
    const num=numShow?chipNumOf(ev.et,ev):null;
    u.num.visible=num!==null;
    if(num!==null){ u.num.material.map=numSprTex(num); u.num.material.opacity=1; }
    mch.scale.setScalar(evSel?1.08:1);
    if(dupLightSet.has(ev)&&di<dupPool.length){   // 重複ライト=チップを包む黄色枠
      const db2=dupPool[di++]; db2.visible=true;
      db2.rotation.z=0; db2.position.set(mch.position.x,0.055,mch.position.z);
      db2.scale.set(1.55*LCHIP_K,0.2,0.5); }   // 幅(x)はレーン幅に追従＝チップと同じ係数。高さ/奥行きはチップ寸法が変わっていないので据え置き
    ei++;
  }
  for(let ci=ei;ci<chipPool.length;ci++) chipPool[ci].visible=false;
  for(;di<dupPool.length;di++) dupPool[di].visible=false;   // 重複枠の余りを隠す
  // snap subdivision lines
  let sj=0;
  if(snap<1){ const R=Math.min(16,(subPool.length-2)*snap/2), k0=Math.ceil(Math.max(0,curV-R)/snap), k1=Math.floor((curV+R)/snap);   // 1/16 までは ±16 拍・それより細かい分割（ChroMapper モード）は線の数に収まる範囲
    for(let k=k0;k<=k1&&sj<subPool.length;k++){ const b=k*snap;
      if(Math.abs(b-Math.round(b))<1e-6) continue;
      const m=subPool[sj]; m.visible=true; m.position.set(NOTE_DX,0.012,(b-viewB)*ZPB);
      const lm=laneSubPool[sj]; lm.visible=true; lm.position.y=0.012; lm.position.z=(b-viewB)*ZPB;
      sj++; } }
  for(;sj<subPool.length;sj++){ subPool[sj].visible=false; laneSubPool[sj].visible=false; }
  drawMeter();
  if(playing!==_lastPlaying){ _lastPlaying=playing; syncPlayIcons(); }
  if(pasteFollow&&!lightMode){            // ペースト追従: マウスの列・段・拍へ
    const at2=hoverBeat!=null?Math.max(0,snapV(hoverBeat)):pasteFollow.at;
    const cell=hoverGridCell();
    const ax2=cell?cell.x:pasteFollow.ax, ay2=cell?cell.y:pasteFollow.ay;
    applyPasteFollowPosition(ax2, ay2, at2); }
  if(nodeColMode!=='info'){ drawOverview(curV); drawSpecPane(curV); drawLayers(curV); }   // INFO表示中は nodepane/overview が display:none＝毎フレームの描画を丸ごとスキップ
  else { flushFlatEdits(); syncOutDiffs(); }   // 設定ノードの「書き出される難易度」（配列の長さを見るだけ・変わった時だけ書く）。先に3Dの編集を確定する（drawLayers と同じ＝他の難易度のリンクの子も合う）
  syncEditOnlyUI();   // 3Dの隅の「✎ 単独編集: Notes n」（レーンの増減・言語・NOTES/LIGHTINGの切替に追従。変わった時だけ書き換える）
  drawPRoll(curV);
  if(nodeColMode!=='info'&&songAna) songAna.draw(curV);   // 曲の解析の帯（スペクトログラムの箱の上の段。結果がある時・解析中だけ出る）
  if(curTab==='bodyPv') pv4Frame();   // pv4エンジン（現行プレビュー）
  else if(curTab==='bodyRp'&&replayPane) replayPane.frame();   // REPLAY（曲名・マッパーが変わったら一覧を読み直す。pv4 は描かない）
  document.getElementById('time').textContent=`${fmt(beatToTimeTM(cur))} / ${fmt(songDur)} ・ beat ${cur.toFixed(2)} ・ ♪ ${notes.length}${selection.size?` ・ ${tf('ui.selN','選択{n}',{n:selection.size})}`:''}`;
  // 診断HUD: FPS / フレーム時間 / 音声レイテンシ
  perfFrames++; const nowMs=performance.now();
  if(nowMs-perfLast>500){
    const fps=perfFrames/((nowMs-perfLast)/1000);
    const ft=1000/Math.max(fps,1);
    const lat=((actx.outputLatency||actx.baseLatency||0)*1000);
    const inf=renderer.info.render;
    const gpuShort=!gpuName?t('ui.gpuUnknown','GPU不明'):/SwiftShader/i.test(gpuName)?t('ui.gpuSwiftShader','⚠SwiftShader(CPU描画!)'):gpuName.replace(/^ANGLE \(([^,]+),\s*([^,)]+).*/,'$2').slice(0,28);
    { const si=document.getElementById('songInfo');
      applyInfoChain();                                          // 書き出しと同じ最終値（infoBase+INFOノード合成=infoJson）を表示に使う
      const ij=infoJson||infoBase||{};
      const nm=ij._songName||'', ar=ij._songAuthorName||'';
      updateCoverThumb();
      const covOn=extraNodes.some(x=>x.kind==='cover'
        &&graphEdges.some(e2=>e2.sig==='cover'&&e2.fromId===x.id&&e2.toId==='out'));
      if(nm||ar||covOn){
        si.style.display='flex';
        const stl=document.getElementById('siTitle'), sar=document.getElementById('siArtist');
        stl.textContent=nm; stl.style.display=nm?'':'none';
        sar.textContent=ar; sar.style.display=ar?'':'none';
      } else si.style.display='none'; }
    { const okA=sigConnected('audio')&&audioBuf;                      // OUTPUTへ配線済みの曲だけ数える
      const eff=okA?Math.max(0,songDur-getSongOff()):0;
      updateDiffLabel(); }
    document.getElementById('perf').style.display='none';
    // 自動解像度スケーリング: 重ければ下げ、余裕があれば戻す（30fps死守）
    // 注: タブ非表示中はRAFが間引かれ偽の低fpsになるため自動降格しない（ft>250msはスロットリングとみなす）
    if(ft>30&&ft<250&&!document.hidden&&dprScale>0.5){ dprScale=Math.max(0.5,dprScale-0.25); applyDpr(); resize(); }
    else if(ft<11&&dprScale<1){ dprScale=Math.min(1,dprScale+0.25); applyDpr(); resize(); }
    perfFrames=0; perfLast=nowMs; }
  _lastHeadBeat=curV;   // 再生ヘッド拍を保持＝配置色ボックスのブースト判定に使う（ヘルバ様指定 2026-07-14）
  if(lightMode&&!chromaMode){ const _sw=document.getElementById('lcChromaSw');   // 配置位置がブースト中なら箱もブースト色へ自動追従（変化時のみDOM更新）
    if(_sw){ const _hx=currentLightPlaceHex(); if(_sw._bHx!==_hx){ _sw._bHx=_hx; _sw.innerHTML=chromaSwSvg(_hx); } } }
  controls.update(); clampCamera(); renderer.render(scene,camera); requestAnimationFrame(tick);   // 毎フレーム可動範囲へクランプ（どの操作経路でも確実）
}

// ---- ファイルメニュー ----
let _idbP=null;
function idbDB(){ if(_idbP) return _idbP;
  _idbP=new Promise(res=>{ const r=indexedDB.open('nodemapper',1);
    r.onupgradeneeded=()=>r.result.createObjectStore('kv');
    r.onsuccess=()=>res(r.result); r.onerror=()=>res(null); });
  return _idbP; }
async function idbGet(k){ const db=await idbDB(); if(!db) return null;
  return new Promise(res=>{ const t=db.transaction('kv').objectStore('kv').get(k);
    t.onsuccess=()=>res(t.result); t.onerror=()=>res(null); }); }
async function idbSet(k,v){ const db=await idbDB(); if(!db) return;
  return new Promise(res=>{ const t=db.transaction('kv','readwrite').objectStore('kv').put(v,k);
    t.onsuccess=()=>res(); t.onerror=()=>res(); }); }
async function idbDel(k){ const db=await idbDB(); if(!db) return;
  return new Promise(res=>{ const t=db.transaction('kv','readwrite').objectStore('kv')['delete'](k);
    t.onsuccess=()=>res(); t.onerror=()=>res(); }); }
// FileSystemHandleを直接IndexedDBへ保存する実装(recents/songHandles/libDirs)はWebView2埋め込み環境で
// 構造化クローン処理がネイティブクラッシュを起こす(保存直後にアプリ全体が落ちる不具合の原因)。
// 通常のChrome/Edgeでは問題ないが、この配布形態では機能を無効化する。過去のクラッシュ以前に
// 書き込まれてしまった残留データも起動時に一度だけ消しておく。
for(const k2 of ['recents','lastSongHandle','songHandles','libDirs']) idbDel(k2).catch(()=>{});
async function newProject(){
  closeFileMenu();
  if(!await confirmDiscard('switch')) return;   // 未保存がある時だけ3択で確認（旧: 常にネイティブconfirm）
  resetAllState();   // 前ファイルの残留を全消し（フラット/_flatDirty/クリップ/ロック等）
  projFileHandle=null;
  _projTarget=null;   // サーバーが書く保存先（ダブルクリック・exe の開く…等）を引き継がない＝新規を保存して元ファイルを上書きする事故の防止
  infoGraph=defaultInfoGraph(); layoutInfoNodes(); applyInfoGraph();
  diffV3=true;
  infoBase=null; infoJson=null;
  if(playing) pause();
  audioBuf=null; ovWave=null; songDur=0; BPM=120; cur=0; offset=0; prevPlayBeat=-1;
  specMag=null; specTiles=null; specForBuf=null; tempoParts=[];
  restoreView(null);   // NLEの表示も先頭へ（前に開いていたファイルの表示位置を残さない。ズームはそのまま）
  document.getElementById('diff').innerHTML=''; lineSrc.clear();   // 難易度リストを初期化
  newDefaultGraph();
  initScratchDiff();   // 標準5難易度で再スタート（プルダウンは常時表示）
  rebuild();
  markSaved();
  showOk('新規プロジェクトを作成しました');
}
async function saveProjectCopy(){   // クリップが無くても保存する（saveProject と同じ・2026-12-13）
  closeFileMenu();
  const seq=_openSeq;
  if(projApi()){   // exe: ネイティブのファイル選び（保存済みの基準・今の保存先は変えない）
    const tg=await pickSaveTarget('project_copy.nlmf'); if(!tg) return;
    await saveQueue(tg.id,async()=>{   // 同じファイルへの保存とは 1 つずつ
      if(seq!==_openSeq) return; await refreshCoverB64(); if(seq!==_openSeq) return;
      const text=buildProjectText(), song=projSongName();
      try{ const j=await projPost('save',{target:tg.id,text,song}); if(!j||!j.ok) throw saveErrText((j&&j.error)||'?');
        showOk(tf('msg.copySaved','コピーを保存: {name}',{name:tg.name}));
        backups.saved(text,tg.name,song);
      }catch(err){ showErr(tf('msg.saveFail','保存失敗: {err}',{err})); } },false);
    return;
  }
  let fh=await pickSaveFile('project_copy.nlmf'); if(!fh) return; fh=await saveSameFile(fh);
  await saveQueue(fh,async()=>{   // 同じファイルへの保存とは 1 つずつ（保存済みの基準・保存先は変えない）
    if(seq!==_openSeq) return; await refreshCoverB64(); if(seq!==_openSeq) return;   // カバー画像をbase64化してから同梱
    const text=buildProjectText(), song=projSongName();
    try{ const w=await fh.createWritable(); await w.write(text); await w.close();
      showOk(tf('msg.copySaved','コピーを保存: {name}',{name:fh.name}));
      backups.saved(text,fh.name,song);
    }catch(err){ showErr(tf('msg.saveFail','保存失敗: {err}',{err})); } },false);
}
// ---- メニューバー（ファイル／譜面作り／確かめる／審査／環境設定／ヘルプ・作業の流れで分ける・2026-10-28） ----
// 押すと開き、開いている間は見出しへマウスを動かすだけで隣のメニューへ切り替わる・Esc か外側のクリックで閉じる（ふつうのメニューバーと同じ）。
// 「環境設定」も他と同じく開く（中は「環境設定…」の1行・2026-10-29。押してすぐ設定の画面だと、下に何も出ず不具合に見えた）。項目は data-act（runMenuAct）
const MENU_WRAPS=[...document.querySelectorAll('#menubar .mbWrap')];
const menuOpen=()=>MENU_WRAPS.some(w=>w.classList.contains('open'));
function closeFileMenu(){   // 全部のメニューを閉じる（名前はメニューが1つだったころのまま＝editor-runtime.js の methodNames）
  for(const w of MENU_WRAPS){ w.classList.remove('open'); w.querySelector('.mbMenu').style.display='none'; } }
function openMenu(w){ closeFileMenu(); syncMenu(w); w.classList.add('open'); w.querySelector('.mbMenu').style.display='block'; }
/** 開く時に今の状態へ合わせる: ショートカットの今の割り当て（環境設定で変えられる）・ブラウザで開く印・使えない項目と理由・解析中の「やめる」 */
function syncMenu(w){
  for(const k of w.querySelectorAll('.mkey[data-key]')) k.textContent=comboStr(effBind(k.dataset.key)).replace(/ \+ /g,'+');
  for(const k of w.querySelectorAll('.mkey[data-ext]')){ k.textContent='↗'; k.parentElement.title=t('menu.extTip','ブラウザで開きます'); }
  const ana=w.querySelector('[data-act=analyze] span[data-i18n]');
  if(ana){ const run=!!(songAna&&songAna.running()); ana.dataset.i18n=run?'menu.anaStop':'menu.analyze';
    ana.textContent=run?t('menu.anaStop','曲の解析をやめる'):t('menu.analyze','曲を解析（テンポ・構成）…'); }
  const hasAna=!!(songAna&&songAna.hasStructure());
  for(const b of w.querySelectorAll('[data-act=anaclips],[data-act=anamarkers]')){
    b.disabled=!hasAna; b.title=hasAna?'':t('menu.noAna','曲の構成を解析した結果がありません（先に「曲を解析」）'); }
}
document.getElementById('menubar').addEventListener('click',e=>{
  const head=e.target.closest('.mbWrap > .mbtn');
  if(head){ const w=head.parentElement; if(w.classList.contains('open')) closeFileMenu(); else openMenu(w); return; }
  const it=e.target.closest('.mbMenu button'); if(!it||it.disabled||!it.dataset.act) return;
  closeFileMenu(); runMenuAct(it.dataset.act);
});
for(const w of MENU_WRAPS) w.querySelector('.mbtn').addEventListener('pointerenter',()=>{ if(menuOpen()&&!w.classList.contains('open')) openMenu(w); });
addEventListener('keydown',e=>{ if(e.key==='Escape'&&menuOpen()){ e.preventDefault(); e.stopPropagation(); closeFileMenu(); } },true);   // 裏の Esc（選択の解除など）より先に閉じる
/** ヘルプの「ページを開く」: 決まった名前だけを送る（URL は serve.py の HELP_DOCS／変更履歴は app_update.py の NOTES_URL） */
async function helpPost(path,body){
  const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify(body||{})});
  return r.json(); }
function helpOpen(path,body){
  helpPost(path,{...body,lang:helpLang()}).then(j=>{ if(!j||!j.ok) throw 0; }).catch(()=>showErr(t('about.openFail','開けませんでした'))); }
function openSettings(tab){   // 環境設定の画面（環境設定のメニューの「環境設定…」・ヘルプの「ショートカットの一覧・変更…」）。tab＝そのタブで開く
  { const el=document.getElementById('laneRatio'), lv=document.getElementById('laneRatioVal');   // 開くたび現在のレーン数へ同期
    if(el){ el.value=notesLanes; if(lv) lv.textContent=String(notesLanes); } }
  document.getElementById('settingsBg').style.display='flex';
  backups.refreshPrefs();   // 「プロジェクトの控え」の今の合計
  if(document.querySelector('#settingsBox .setPanel.on[data-panel=media]')) libOnline.refreshPrefs();   // MEDIA タブを開いたまま閉じていた時も状態を聞き直す
  if(tab) document.querySelector(`#settingsBox .setTab[data-tab="${tab}"]`)?.click(); }
function runMenuAct(act){
  if(act==='new') newProject();
  else if(act==='open') openProjectFile();
  else if(act==='openbackup') backups.openDialog();   // プロジェクトの控えの一覧から開く
  else if(act==='save') saveProject(false);
  else if(act==='saveas') saveProject(true);
  else if(act==='savecopy') saveProjectCopy();
  else if(act==='addfolder') document.getElementById('libAddBtn').click();   // MEDIAの「フォルダを追加」と同じ（showDirectoryPicker→scanLibrary）
  else if(act==='export') exportFromInfo();   // INFO の［カスタム曲書き出し］と同じ
  else if(act==='loadsong') openSongFile();   // Musicレーンの「音楽ファイルを読み込む」と同じ
  else if(act==='analyze'){ if(songAna){ if(songAna.running()) songAna.cancel(); else songAna.start(); } }   // 曲の解析（テンポ・構成）・解析中は「やめる」
  else if(act==='anaclips') anaOpenClips();   // 帯の溝の［🧩 クリップを作る］・「⋯」と同じ
  else if(act==='anamarkers'){ if(songAna) songAna.exportMarkers(); }   // 帯の「⋯」と同じ
  else if(act==='autolight') openAutoLight();
  else if(act==='mapcheck') mapCheckPanel.open('mc');   // 譜面チェックを、そのタブで開く
  else if(act==='mapcheckbl') mapCheckPanel.open('bl');
  else if(act==='mapcheckam') mapCheckPanel.open('am');
  else if(act==='rating') ratingPanel.open();
  else if(act==='reviewload') reviewPanel.openFile();   // 審査の指摘を読み込む（.txt・複数可）
  else if(act==='reviewpaste') reviewPanel.openPaste();   // 審査の指摘を貼り付けて読む（Discord の本文）
  else if(act==='reviewlist') reviewPanel.open();   // 審査の指摘の一覧
  else if(act==='reviewexport') reviewPanel.exportDialog();   // 一覧の［書き出す…］と同じ
  else if(act==='settings') openSettings();
  else if(act==='tutorial') helpOpen('__help/open',{doc:'tutorial'});
  else if(act==='advanced') helpOpen('__help/open',{doc:'advanced'});
  else if(act==='keys') openSettings('keys');
  else if(act==='changelog') helpOpen('__update/openNotes',{});   // 本体の更新のお知らせの「詳しく見る」と同じ（版を付けない＝変更履歴の頭）
  else if(act==='update') updater.manualCheck();
  else if(act==='about') openAbout({t,version:APP_VERSION,lang:helpLang,post:helpPost,showErr,plugins:[
    {id:'rating',client:ratingClient,name:()=>t('about.plRating','難易度を測る（nlm-rating）')},
    {id:'automodder',client:amClient,name:()=>t('about.plAm','AutoModder の判定（nlm-automodder）')}]});
}

// ---- フローティングツールバー ----
const TB_ICONS={};
// 切る向き: 時計回り + ドット（d値, アイコン名, langキー, 既定ラベル）
const DIR_LIST=[   // 順: ↓↙←↖↑↗→↘[・]（ヘルバ様指定・ROTと一致）
  [1,'cut_down','dir.bottom','Bottom'],[6,'cut_downleft','dir.bottomleft','Bottom Left'],
  [2,'cut_left','dir.left','Left'],[4,'cut_upleft','dir.topleft','Top Left'],
  [0,'cut_up','dir.top','Top'],[5,'cut_upright','dir.topright','Top Right'],
  [3,'cut_right','dir.right','Right'],[7,'cut_downright','dir.bottomright','Bottom Right'],
  [8,'cut_any','dir.dot','Dot'],
];
const DIR_ICON_NAME={0:'cut_up',5:'cut_upright',3:'cut_right',7:'cut_downright',1:'cut_down',6:'cut_downleft',2:'cut_left',4:'cut_upleft',8:'cut_any'};
async function buildDirPanel(){
  // 方向プルダウン（アイコン+名前、選択中ハイライト）。言語切替時にも再構築される
  const dp=document.getElementById('tbDirPanel'); dp.innerHTML='';
  for(const [d,icon,k,def] of DIR_LIST){
    const row=document.createElement('div'); row.className='dirRow'; row.dataset.d=d;
    row.innerHTML=(await tbIcon(icon))+`<span>${t(k,def)}</span>`;
    row.onclick=()=>{ brush.d=d; refreshPal(); if(placeMode) refreshGhost();
      updateDirBtn(); togglePanel('tbModeNote','tbDirPanel'); stat(tf('msg.brushDir','ブラシ向き: {dir}',{dir:DIRICON[d]})); };
    dp.appendChild(row);
  }
  // 置いたら向きを反転（入/切・2026-12-13）: 一覧の下に1行。押しても一覧は閉じない（入/切の状態が見えるように）
  { const sep=document.createElement('div'); sep.className='dirSep'; dp.appendChild(sep);
    const row=document.createElement('div'); row.className='dirRow dirAutoFlip'; row.id='tbAutoFlip';
    const chk=document.createElement('span'); chk.className='afChk'; row.appendChild(chk);
    const lb=document.createElement('span'); lb.textContent=t('tb.autoFlip','置いたら向きを反転'); row.appendChild(lb);
    const ky=document.createElement('span'); ky.className='afKey'; row.appendChild(ky);   // キー・ツールチップは syncAutoFlipUI（割り当てを変えた時も）
    row.onclick=()=>setAutoFlip(!autoFlipOn);
    dp.appendChild(row); syncAutoFlipUI(); }
  updateDirBtn();
}
function updateDirBtn(){ const nb=document.getElementById('tbModeNote');   // ノーツボタン自体を現在の切る向きアイコンへ更新（旧tbDirBtnは廃止＝メイン表示が向きに追従・ヘルバ様指摘）
  if(nb&&TB_ICONS[DIR_ICON_NAME[brush.d]]){
    let ic=TB_ICONS[DIR_ICON_NAME[brush.d]];
    // アイコンの紫はinline styleで入っており .modeon の属性セレクタでは白くならないため、配置ノーツ中はJSで白へ（紫背景で潰れる・ヘルバ様指定）
    if(placeMode&&brush.type==='note') ic=ic.replaceAll('#8160e3','#ffffff');
    nb.innerHTML=ic+'<span class="tbdrop">▾</span>'; }
  const dp=document.getElementById('tbDirPanel');
  if(dp) [...dp.children].forEach(r=>r.classList.toggle('on',+r.dataset.d===brush.d)); }
function updateColorBtn(){   // 1個のスウォッチ＝現在の配置色(赤/青)を表示・クリックでカラーパレット（ヘルバ様指定 2026-07-14）
  const sw=document.getElementById('tbColSw');
  if(sw) sw.innerHTML=chromaSwSvg(brush.c===0?cRED:cBLUE); }
// 配置モードボタンのアクティブ表示（現在のモード=紫点灯＝.modeon）。.on はtogglePanelが一括解除するため別クラス
function updateModeButtons(){
  const cur=placeMode?brush.type:null;
  for(const [id,val] of [['tbModeNote','note'],['tbModeBomb','bomb'],['tbModeWall','wall']]){
    const b=document.getElementById(id); if(b) b.classList.toggle('modeon',val===cur);
  }
  updateDirBtn();   // ノーツボタンの矢印色（アクティブ=白/非アクティブ=紫）をモード切替に追従
}
const ICON_V='3';   // アイコンを更新したらここを上げる（ブラウザキャッシュ対策）
async function tbIcon(name){ if(TB_ICONS[name]) return TB_ICONS[name];
  try{ const txt=await (await fetch('icons/'+name+'.svg?v='+ICON_V)).text();
    TB_ICONS[name]=txt.replace('style="color:#c5c5c5"',''); }
  catch(e){ TB_ICONS[name]='?'; }
  return TB_ICONS[name]; }
['select','note','bomb','wall','light_on','light_boost'].forEach(n=>tbIcon(n));   // W長押し配置パイ＋カラーピッカーのアイコンを先読み（tbIcon/ICON_V定義後＝TDZ回避・パイ/パネルは同期でTB_ICONSから即引く）
const MARKER_BACK_SEC=1;   // 再生中の「前のマーカーへ」: 通り過ぎてからこの秒数の内なら、そのマーカーではなくもう 1 つ前へ
function jumpMarker(dir){   // 矢印方向の一番近いマーカーへ（マーカーが無ければ従来どおりボックス先頭へ）
  const beats=markers.length?markers.map(m=>m.beat):[...sections].map(x=>x.beat||0);
  if(!beats.length) return;
  beats.sort((a,b)=>a-b);
  let tgt=null;
  const back=playing?Math.min(cur-1e-3,timeToBeatTM(beatToTimeTM(cur)-MARKER_BACK_SEC)):cur-1e-3;   // 再生中は、通ったばかりのマーカーを飛ばす（続けて押すと 1 つずつ前へ戻れる）
  if(dir<0){ for(const b of beats){ if(b<back) tgt=b; } if(tgt===null) tgt=0; }
  else { tgt=beats.find(b=>b>cur+1e-3); if(tgt===undefined) return; }
  seekEase(tgt,0,true); }   // 再生中は、飛んだ先から続ける
let _bootDone=false;   // 起動処理（buildToolbar）が最後まで終わった＝起動直後の非同期の初期化（配置モードへの切替など）が済んだ。テストの起動待ち用
async function buildToolbar(){
  const tr=document.getElementById('tbTransport');
  const defs=[
    ['tp_start','tb.start','スタートに戻る（{key}）',()=>{ seekEase(0,0,true); },'jumpStart'],
    ['tp_prevkey','tb.prevkey','前のマーカーへ（{key}）',()=>jumpMarker(-1),'markerPrev'],
    ['tp_play','tb.play','再生 / 一時停止（Space）',()=>playToggle()],
    ['tp_nextkey','tb.nextkey','次のマーカーへ（{key}）',()=>jumpMarker(1),'markerNext'],
    ['tp_end','tb.end','曲末へ（{key}）',()=>{ const tgt=timelineEndBeat(); if(tgt>0) seekEase(tgt); },'jumpEnd'],
  ];
  for(const [icon,k,tip,fn,hk] of defs){
    const b=document.createElement('button'); b.className='tbi'; b.id='tbi_'+icon;
    b.dataset.i18nT=k; if(hk){ b.dataset.hk=hk; HK_DEF[k]=tip; } b.title=t(k,tip); b.innerHTML=await tbIcon(icon); b.onclick=fn;   // {key} は loadLang（syncKeyHints）が今のキーにする
    tr.appendChild(b);
  }
  document.getElementById('tbSnapIcon').innerHTML=await tbIcon('snap');
  await buildDirPanel();
  // ライト動作ボタンのアイコン（ON/OFFプルダウン0/1＋FFTボタン2/3/4。横並びツールバー化）
  const behavIcons={0:'light_off',1:'light_on',2:'light_flash',3:'light_fade',4:'light_transition'};
  for(const ch of document.querySelectorAll('.lbBehavItem')){
    const b=+ch.dataset.b, ico=ch.querySelector('.lbIco');
    if(ico) ico.innerHTML=await tbIcon(behavIcons[b]);   // ラベルspan(data-i18n)は触らず＝loadLangがアイコンを消さない
  }
  setLightBehav(lightBrush.behav);   // アイコン付与後に現在behavの点灯＋ON/OFFボタンを同期
  try{ applyModeVis(); }catch(_){}   // 起動時のモード別表示＋BOOSTレーン表示を、保存済みchromaMode（既定ON=隠す）へ合わせる
  document.getElementById('tbArcBtn').innerHTML=await tbIcon('arc');
  document.getElementById('tbChainBtn').innerHTML=await tbIcon('chain');
  document.getElementById('tbArcBtn').onclick=()=>createArc();
  document.getElementById('tbChainBtn').onclick=()=>createChain();
  // 配置モードボタン（セレクト/ノーツ/ボム/壁）＝W長押しパイと同じ切替
  for(const [id,name,val] of [['tbModeBomb','bomb','bomb'],['tbModeWall','wall','wall']]){
    const b=document.getElementById(id); if(b){ b.innerHTML=await tbIcon(name); b.onclick=()=>commitPlaceModePie(val); }
  }
  // ノーツは「アイコン＋▾」の一体型プルダウン: クリックでノーツモード＋切る向きプルダウンを開く（ヘルバ様指定）
  { const nb=document.getElementById('tbModeNote');
    if(nb){ nb.innerHTML=(await tbIcon('note'))+'<span class="tbdrop">▾</span>';
      nb.onclick=()=>{ commitPlaceModePie('note'); togglePanel('tbModeNote','tbDirPanel'); }; } }
  updateDirBtn(); updateColorBtn(); updateModeButtons(); updateModeIndicator();
  try{ setCamMode('place'); }catch(_){}   // 起動時は配置モードから始める（ヘルバ様指定）
  document.getElementById('pvVisNotes').innerHTML=await tbIcon('note');
  document.getElementById('pvVisLights').innerHTML=await tbIcon('light_on');
  document.getElementById('pvVisStruct').innerHTML=await tbIcon('struct');
  document.getElementById('pvVisAmbient').innerHTML=await tbIcon('ambient');
  document.getElementById('pvVisNotes').onclick=()=>setPvShowNotes(!pvShowNotes);
  document.getElementById('pvVisLights').onclick=()=>setPvShowLights(!pvShowLights);
  document.getElementById('pvVisStruct').onclick=()=>setPvShowStruct(!pvShowStruct);
  document.getElementById('pvVisAmbient').onclick=()=>setPvShowAmbient(!pvShowAmbient);
  pvFinderVis();
  setPv4Mode(true);   // pv4固定（ARC/pv4切替ボタンは廃止・ARC先読みも停止）
  // 事前ロード（再生中の差し替え用）
  await tbIcon('tp_pause');
  _bootDone=true;
}
let _lastPlaying=null;
function syncPlayIcons(){
  const b=document.getElementById('tbi_tp_play');
  if(!b||!TB_ICONS.tp_pause) return;
  b.innerHTML=playing?TB_ICONS.tp_pause:TB_ICONS.tp_play;
}
function togglePanel(btnId,panelId){
  const pnl=document.getElementById(panelId), show=pnl.style.display!=='block';
  document.querySelectorAll('.tbpanel').forEach(x=>x.style.display='none');
  document.querySelectorAll('#maintb .tbi.on').forEach(x=>x.classList.remove('on'));
  if(show){ pnl.style.display='block'; document.getElementById(btnId).classList.add('on'); }
}
document.getElementById('tbSnapBtn').onclick=()=>togglePanel('tbSnapBtn','tbSnapPanel');
// ---- 難易度バー（プルダウン廃止→5ボタン均等・ON=難易度色。選択中クリック=転送/受信/削除メニュー。ヘルバ様設計2026-07-05） ----
let _dfMenuFor=null;   // 直前にメニューを開いた難易度（トグル閉じ判定）
function diffColOf(dn){ return {Easy:'#3ddc84',Normal:'#3092ff',Hard:'#ffd23d',Expert:'#ff9d3d',ExpertPlus:'#ff3b52'}[dn]||'#8a8a8a'; }   // 関数宣言=巻き上げ（起動時のinitScratchDiff→renderDiffBarがこの定義より先に走るため。constはTDZでモジュール評価ごと死ぬ）
function dispDiff(n){ return n==='ExpertPlus'?'Expert+':n; }
function diffOptOf(name){ const sel=document.getElementById('diff');
  return [...sel.options].find(o=>o.textContent===name||o.value.toLowerCase().startsWith(name.toLowerCase()+'standard'))||null; }
function diffIsCurrent(name){ const o=diffOptOf(name); return !!o&&o.value===document.getElementById('diff').value; }
/** 難易度の中身の数: n=ノーツ類（ノーツ・ボム・壁・アーク・チェーン）・l=ライト・nc/lc=ノーツ／ライトのクリップの数（空のクリップも。転送で置き換わる物） */
function diffCountsOf(name){
  const cnt=(st,secs)=>({n:['notes','bombs','walls','arcs','chains'].reduce((a,k)=>a+(st[k]||[]).length,0),l:(st.lightEvents||[]).length,
    nc:(secs||[]).filter(s=>s.kind!=='null'&&secLk(s)==='n').length,lc:(secs||[]).filter(s=>s.kind!=='null'&&secLk(s)==='l').length});
  if(diffIsCurrent(name)) return cnt({notes,bombs,walls,arcs,chains,lightEvents},sections);
  const o=diffOptOf(name), st=o&&projDiffs[o.value.toLowerCase()];
  return st?cnt(st,st.sections):{n:0,l:0,nc:0,lc:0};
}
function renderDiffBar(){
  const bar=document.getElementById('diffBar'); if(!bar) return;
  try{ syncSetQuick(); }catch(_e){}   // トップバー左（環境＋ノーツ色）は曲/難易度の有無に関わらず同期（早期returnより前）
  const sel=document.getElementById('diff');
  if(!sel.options.length){ bar.style.display='none'; return; }
  bar.style.display='flex';
  if(!bar.childElementCount){
    OUT_DIFFS.forEach((dn,i)=>{ const seg=document.createElement('div'); seg.className='dfSeg'; seg.dataset.dn=dn;
      seg.innerHTML=`<span class="dfName">${dn==='ExpertPlus'?'EXPERT+':dn.toUpperCase()}</span><span class="dfArr">▼</span>`;
      seg.addEventListener('click',()=>{ if(!diffOptOf(dn)) return;
        if(diffIsCurrent(dn)){
          if(_dfMenuFor===dn&&performance.now()-_menuHidAt<400){ _dfMenuFor=null; return; }   // 開いた状態で再度押した=閉じるだけ（トグル）
          openDiffMenu(dn,i,seg); _dfMenuFor=dn; }      // 選択中のボタン=プルダウン
        else switchDiffByIndex(i); });                  // 未選択のボタン=1回目のクリックで選択（切替）
      bar.appendChild(seg); });
  }
  const cur=sel.selectedOptions[0]&&sel.selectedOptions[0].textContent;
  for(const seg of bar.children){ const dn=seg.dataset.dn;
    seg.classList.toggle('on',dn===cur);
    seg.classList.toggle('dis',!diffOptOf(dn));
    seg.style.setProperty('--dfc',diffColOf(dn)); }
}
function openDiffMenu(dn,idx,seg){
  const sr=seg.getBoundingClientRect(), x=sr.left, y=sr.bottom+3;   // ボタンの左端に揃えて直下に開く（ファイルメニュー/スナップと同じ流儀）
  const others=OUT_DIFFS.filter(n2=>n2!==dn&&diffOptOf(n2));
  // 転送・受信は確認の画面（上書きの注意・「親の難易度に繋ぐ」（既定オン）・繋いだ時の注意）を挟む（リンクしたクリップ・2026-10-19）
  const ask=(s2,d2,payload)=>diffCopyAsk(s2,d2,payload).then(r=>{ if(r) diffCopyRun(s2,d2,payload,r.link); });
  const sendSub=payload=>others.map(n2=>['→ '+dispDiff(n2),()=>ask(dn,n2,payload)]);   // 転送=→
  const recvSub=payload=>others.map(n2=>['← '+dispDiff(n2),()=>ask(n2,dn,payload)]);   // 受信=←
  showMenu(x,y,[
    [t('ctx.sendNotes','ノーツを転送'),sendSub('notes')],
    [t('ctx.recvNotes','ノーツを受信'),recvSub('notes')],
    ['---'],
    [t('ctx.sendLights','ライティングを転送'),sendSub('lights')],
    [t('ctx.recvLights','ライティングを受信'),recvSub('lights')],
    ['---'],
    [t('ctx.sendAll','丸ごと転送（ノーツ＋ライト）'),sendSub('all')],
    ['---'],
    [t('ctx.delAllNotes','全ノーツを削除'),[[tf('ctx.delAllNotesGo','⚠ {diff}の全ノーツを削除 — 実行する',{diff:dispDiff(dn)}),()=>diffClear(dn,'notes')],[t('ctx.cancel','キャンセル'),()=>{}]]],
    [t('ctx.delAllLights','全ライティングを削除'),[[tf('ctx.delAllLightsGo','⚠ {diff}の全ライティングを削除 — 実行する',{diff:dispDiff(dn)}),()=>diffClear(dn,'lights')],[t('ctx.cancel','キャンセル'),()=>{}]]],
    [t('ctx.delAll','含まれる内容を全て削除'),[[tf('ctx.delAllGo','⚠ {diff}のノーツとライティングを全て削除 — 実行する',{diff:dispDiff(dn)}),()=>{ diffClear(dn,'notes'); diffClear(dn,'lights'); }],[t('ctx.cancel','キャンセル'),()=>{}]]],
  ]);
}
// ---- BPMフィールド（難易度バーの右・Blender式: ホバーで‹›・中央クリック=その場入力。Musicレーン左溝から移設） ----
// BPM/プレビュー秒の配線は wireStepper で共通化（下部・langSel近く）
// ---- 設定クイック（難易度バー左: 環境＋ノーツ色）。設定ノードの env/red/blue を直接編集し applyInfoGraph で全体反映 ----
/** 接続中の設定ノードの環境を env にする（読み込んだ譜面の環境を引き継ぐ時）。Default は空（トップバーの環境の選び方と同じ）。
 * ファイル由来の文字なので英数字と _ だけ受け付ける。履歴は呼ぶ側 */
function setConnectedEnv(env){ env=String(env||'').trim();
  if(!/^[A-Za-z0-9_]{1,64}$/.test(env)) return;
  const sid=connectedNodeId('set'); if(!sid) return;
  infoGraph.nodes[sid].data.env=(env==='DefaultEnvironment'?'':env); metaDirty=true; applyInfoGraph(); }
function quickSetNode(){   // アクティブ書き出しに接続中の設定ノード（無ければ最初の設定ノード）
  const id=setNodeIdOf(infoGraph);
  return id?infoGraph.nodes[id]:null;
}
/** INFO のグラフ g（今の infoGraph・履歴の 'info' の控えの g）で quickSetNode が選ぶ設定ノードの id（無ければ null）。
 *  アクティブな書き出しに最後に繋いだ設定ノード（connectedNodeId と同じ）、無ければ最初の設定ノード */
function setNodeIdOf(g){
  const nodes=(g&&g.nodes)||{}, eds=(g&&g.edges)||[], isSet=id=>!!(nodes[id]&&nodes[id].t==='set');
  for(let i=eds.length-1;i>=0;i--){ const ed=eds[i]; if(ed&&ed.o===g.activeOut&&isSet(ed.s)) return ed.s; }
  for(const k in nodes) if(isSet(k)) return k;
  return null;
}
{ const sqEnvBtn=document.getElementById('sqEnvBtn'), sqEnvPanel=document.getElementById('sqEnvPanel');
  if(sqEnvBtn&&sqEnvPanel){ const short=n=>n.replace(/Environment$/,'');
    for(const n of PV_ENVS){ const row=document.createElement('div'); row.className='dirRow'; row.dataset.env=n;   // 既存の統一ドロップダウン(.tbpanel/.dirRow/togglePanel)を流用
      row.innerHTML=`<span>${short(n)}</span>`;
      row.onclick=()=>{ const nd=quickSetNode();
        if(nd){ infoSnapshot(); nd.data.env=(n==='DefaultEnvironment'?'':n); metaDirty=true; applyInfoGraph(); }
        togglePanel('sqEnvBtn','sqEnvPanel'); };
      sqEnvPanel.appendChild(row); }
    sqEnvBtn.onclick=()=>togglePanel('sqEnvBtn','sqEnvPanel'); }
  const sqPick=(ck,btn)=>{ if(!btn) return; btn.addEventListener('click',()=>{ const nd=quickSetNode(); if(!nd) return;
    const sr=btn.getBoundingClientRect(), nr=ndcv.getBoundingClientRect();
    ndColorEdit(hexOf(nd.data[ck]>>>0),hex=>{ infoSnapshot(); nd.data[ck]=parseInt(hex.slice(1,7),16)>>>0;
      metaDirty=true; applyInfoGraph(); syncSetQuick(); },{x:sr.left-nr.left,y:sr.bottom-nr.top,h:0},btn); }); };   // btn=trigger（再クリックでトグル閉じ）
  sqPick('red',document.getElementById('sqRed')); sqPick('blue',document.getElementById('sqBlue'));
  sqPick('lred',document.getElementById('lpLRed')); sqPick('lblue',document.getElementById('lpLBlue'));   // レーザー色をライト編集パネルへ移設（設定ノードのlred/lblueを直接編集＝INFOと同一データ）
}
function syncSetQuick(){   // トップバーの表示を「実効値」へ同期（renderDiffBar=RAFから毎フレーム。差分でのみ再描画）
  const btn=document.getElementById('sqEnvBtn'); if(!btn) return;
  let v=(infoBase&&infoBase._environmentName)||'';   // 確定情報（接続中の設定ノード由来＝applyInfoGraphが設定）
  if(!v){ const nd=quickSetNode(); if(nd) v=nd.data.env||''; }   // 未接続なら設定ノードの値
  if(!v) v='DefaultEnvironment';   // 実効環境名（正規化）
  const short=n=>n.replace(/Environment$/,'');
  const nm=document.getElementById('sqEnvName'); if(nm&&nm.textContent!==short(v)) nm.textContent=short(v);
  // 3Dプレビューに無い環境（Weave・BTS・Billie 等・曲データを読み込んだ譜面から引き継いだ物）: 名前はそのまま書き出し、プレビューは Default で見せる（pv4EnvOf→
  // preview-v4 が知らない環境は Default）。そのことを小さな印とツールチップで添える（2026-10-27）。毎フレーム t() で作る＝言語を切り替えればすぐ訳し直される
  { const noPv=!PV_ENVS.includes(v), mk=document.getElementById('sqEnvNoPv');
    if(mk&&mk.hidden===noPv){ mk.hidden=!noPv; btn.classList.toggle('noPv',noPv); }
    const tt=t('ui.envStage','環境（ステージ）')+(noPv?'\n'+tf('ui.envNoPv','「{env}」は3Dプレビューに無い環境のため、プレビューは Default で表示しています（書き出しはこの環境のまま）',{env:short(v)}):'');
    if(btn.title!==tt) btn.title=tt; }
  const panel=document.getElementById('sqEnvPanel');
  if(panel){ [...panel.children].forEach(r=>r.classList.toggle('on',r.dataset.env===v));
    btn.classList.toggle('on',panel.style.display==='block'); }   // ボタンのハイライト=パネル開閉に同期
  for(const [id,g] of [['sqRed',RED],['sqBlue',BLUE]]){ const b=document.getElementById(id); if(!b) continue;   // ライブのノーツ色（RED/BLUE=全体の真実）を表示
    const col=hexOf(g>>>0);
    if(b.dataset.col!==col){ b.dataset.col=col; b.style.background=col; } }   /* Edit(.colbtns)様式＝無地の色矩形（背景色を直接塗る） */
  for(const [id,g] of [['lpLRed',LRED],['lpLBlue',LBLUE]]){ const b=document.getElementById(id); if(!b) continue;   // ライト編集パネルのレーザー色スウォッチ（ライブLRED/LBLUE）
    const col=hexOf(g>>>0);
    if(b.dataset.col!==col){ b.dataset.col=col; b.innerHTML=laserSwSvg(col); } }
}
/** 空の難易度の退避データ（空のタイムライン＝クリップも無し） */
function diffBlankStore(name){ return {name,v3:true,base:EMPTY_V3(),notes:[],bombs:[],walls:[],arcs:[],chains:[],lightEvents:[],sections:[]}; }
function diffStoreOf(name,create){   // 難易度の退避データ（現在の難易度も退避してから返す=常に最新）
  const o=diffOptOf(name); if(!o) return null;
  stashCurrentDiff();
  const key=o.value.toLowerCase();
  let st=projDiffs[key];
  // まだ無い難易度は空のタイムラインから（箱は難易度ごとに独立＝loadDiff・解析からクリップを作る・'diffs' のやり直しと同じ）。2026-10-20 まで今の難易度の
  // クリップの並びを中身だけ空にして複製していたため、まだ開いていない難易度へライトを転送するとノーツのクリップ（空のクリップ・リンクも）まで写っていた
  if(!st&&create) st=projDiffs[key]=diffBlankStore(o.value);
  return st;
}
function _diffApplyLive(D,payload){   // 対象が現在表示中の難易度ならライブ状態へ反映
  if(payload==='lights'){ lightEvents=D.lightEvents; lightSelection.clear(); }
  else { notes=D.notes; bombs=D.bombs; walls=D.walls; arcs=D.arcs; chains=D.chains; selection.clear(); }
  sections=structuredClone(D.sections||[]); relinkDiffEdges(); gizmoMode=null; rebuild();
}
/** 転送・受信の確認の画面（上書きの注意・「親の難易度に繋ぐ」（既定オン）・繋いだ時の注意）。戻り値 {link}|null */
async function diffCopyAsk(src,dst,payload){
  const c=diffCountsOf(dst), hit=(payload!=='lights'?c.n+c.nc:0)+(payload!=='notes'?c.l+c.lc:0);   // 写す種類の物とクリップ（空のクリップも置き換わる）
  const kindW=payload==='lights'?t('word.lighting','ライティング'):payload==='notes'?t('word.notes','ノーツ'):t('word.content','内容');
  const r=await linkDialog({kind:'copy',title:tf('lk.copyTitle','{src} の{kind}を {dst} へコピー',{src:dispDiff(src),dst:dispDiff(dst),kind:kindW}),
    lines:[hit>0?tf('lk.copyOverwrite','⚠ {dst} の今の{kind}は置き換わります',{dst:dispDiff(dst),kind:kindW}):''],
    checks:[{main:t('lk.copyLink','親の難易度に繋ぐ（リンク）'),checked:true,
      sub:tf('lk.copyLinkSub','{dst} の各クリップを {src} の同じクリップの子にします（{src} のクリップが子なら、その親に繋ぎます）',{src:dispDiff(src),dst:dispDiff(dst)})}],
    note:t('lk.copyWarn','繋ぐと、親を編集した時に繋いだ全難易度へ反映されます。後から必要な所だけリンクを解除できます。'),
    buttons:[{label:t('lk.copyRun','コピーする'),value:'ok',pri:true},{label:t('word.cancel','キャンセル'),value:null}]});
  return r.value==='ok'?{link:!!r.checks[0]}:null; }
function diffCopyRun(src,dst,payload,link){ return diffCopy(src,dst,payload,{link}); }
function diffCopy(srcName,dstName,payload,opts){   // payload: 'notes'（ボム/壁/アーク/チェーン込み）| 'lights' | 'all'。opts.link=送り先を送り元の子にする
  const link=!!(opts&&opts.link), kinds=payload==='all'?['n','l']:[payload==='lights'?'l':'n'];
  const so=diffOptOf(srcName), dop=diffOptOf(dstName);
  if(!so||!dop){ showErr('対象の難易度がありません'); return; }
  const sk=so.value.toLowerCase(), dk=dop.value.toLowerCase();
  const dstCur=diffIsCurrent(dstName), srcCur=diffIsCurrent(srcName);
  flushFlatEdits();
  // 履歴: 常に全難易度 'diffs'＝1回のUndoで送り先（まだ無かった難易度は消える）・送り元に付けたリンク・他の難易度の親子まで戻る
  //（2026-10-20。以前は繋がない画面外への転送はUndoできなかった）。クリップ（箱）ごと差し替えるので、フラットだけの 'note'/'light' では戻らない
  let lkTouch=link; if(!lkTouch) linkEachSec((s,k)=>{ if(s.link&&(k===sk||k===dk)&&kinds.includes(secLk(s))) lkTouch=true; });
  const tx=lkTouch?linkTxBegin():null;   // 送り先で親が消えて次の親の画面が出た時、キャンセルでコピーをまるごと取り消す
  snapshot('diffs');
  linkTxMark(tx);
  const S=diffStoreOf(srcName,false)||diffBlankStore(so.value), D=diffStoreOf(dstName,true);   // 送り元がまだ無い難易度＝空（退避データは作らない）。送り先は後（今の難易度なら最新の退避を書き換える）
  if(!S||!D){ showErr('対象の難易度がありません'); return; }
  for(const kind of kinds){
    const flatK=kind==='l'?['lightEvents']:['notes','bombs','walls','arcs','chains'];
    for(const k of flatK) D[k]=structuredClone(S[k]||[]);
    // 箱は難易度ごとに独立: 対象種（ノーツ/ライト）のクリップを、送り元のクリップ群で丸ごと差し替える
    D.sections=(D.sections||[]).filter(x2=>secLk(x2)!==kind);
    for(const ss of (S.sections||[])){ if(ss.kind==='null'||secLk(ss)!==kind) continue;
      const ds=structuredClone(ss); ds.id='n'+(++_nid)+Math.random().toString(36).slice(2,6); linkClear(ds);
      if(link){ if(!ss.link){ ss.link=linkNewId(); ss.linkParent=true; } ds.link=ss.link; }   // 送り元が子ならその親に繋ぐ（同じリンクの子になる）
      D.sections.push(ds); } }
  if(srcCur&&link) for(const ss of (S.sections||[])){ const live=sections.find(x=>x.id===ss.id);   // 送り元が今の難易度: 退避の写しに付けたリンクを画面のクリップへも
    if(live&&ss.link){ live.link=ss.link; if(ss.linkParent) live.linkParent=true; } }
  if(dstCur){ if(kinds.includes('n')) _diffApplyLive(D,'notes'); if(kinds.includes('l')) _diffApplyLive(D,'lights'); }
  let orphans=[];
  if(lkTouch){
    // 送り先で消えたクリップが親だったリンク: 送り元にメンバーがいればそれを親に（同じ中身）。いなければ次の親を選んでもらう
    for(const g of linkGroups().values()){ if(g.par) continue; const e=g.all.find(x=>x.dk===sk); if(e) e.s.linkParent=true; }
    orphans=linkTidy(); linkSync(); }
  metaDirty=true; renderDiffBar();
  const kindW=payload==='all'?t('word.notesLights','ノーツとライティング'):payload==='lights'?t('word.lighting','ライティング'):t('word.notes','ノーツ');
  showOk(link?tf('msg.diffCopiedLinked','{src} の{kind}を {dst} へコピーしました（{src} に繋ぎました）',{src:dispDiff(srcName),kind:kindW,dst:dispDiff(dstName)})
    :tf('msg.diffCopied','{src} の{kind}を {dst} へコピーしました{warn}',{src:dispDiff(srcName),kind:kindW,dst:dispDiff(dstName),warn:''}));
  if(orphans.length) linkAskNextParents(orphans,tx);
}
function diffClear(dnName,payload){
  { const o=diffOptOf(dnName);   // 他の難易度とリンクしているクリップがあれば消さない（親なら他の難易度まで消え、子なら親の写しが崩れる）
    if(o&&linkBlocksClear(o.value.toLowerCase(),payload==='lights'?'l':'n')){
      showErr(tf('lk.noClear','{diff} の{kind}には他の難易度とリンクしているクリップがあるため消せません（リンクを解除してから）',{diff:dispDiff(dnName),kind:payload==='lights'?t('word.lighting','ライティング'):t('word.notes','ノーツ')})); return; } }
  const D=diffStoreOf(dnName,true); if(!D){ showErr('対象の難易度がありません'); return; }
  const cur=diffIsCurrent(dnName);
  if(cur) snapshot(payload==='lights'?'light':'note');
  const flatK=payload==='lights'?['lightEvents']:['notes','bombs','walls','arcs','chains'];
  const contK=payload==='lights'?['lights']:['notes','bombs','walls','arcs','chains'];
  for(const k of flatK) D[k]=[];
  for(const ds of (D.sections||[])) if(ds.content) for(const k of contK) ds.content[k]=[];
  if(cur) _diffApplyLive(D,payload);
  metaDirty=true; renderDiffBar();
  showOk(tf('msg.diffCleared','{diff} の{kind}を全て削除しました{warn}',{diff:dispDiff(dnName),kind:payload==='lights'?t('word.lighting','ライティング'):t('word.notes','ノーツ'),warn:cur?'':t('word.offscreenNoUndo','　※画面外の難易度への操作はUndoできません')}));
}
function switchDiffByIndex(i){   // 1〜5キー: Easy〜Expert+（プルダウンの行クリックと同じ経路）
  const sel=document.getElementById('diff'); if(!sel||!sel.options.length) return;
  const name=OUT_DIFFS[i];
  const o=[...sel.options].find(o2=>o2.textContent===name||o2.value.toLowerCase().startsWith(name.toLowerCase()+'standard'));
  if(!o){ stat(tf('msg.diffNotInProject','難易度 {diff} はこのプロジェクトにありません',{diff:name==='ExpertPlus'?'Expert+':name})); return; }
  if(sel.value===o.value) return;
  sel.value=o.value; if(sel.onchange) sel.onchange(); updateDiffLabel();
}
function updateDiffLabel(){ renderDiffBar(); }   // 表示は状態駆動（RAFループからも呼ばれ、常に#diffBarへ同期）
// 切る向きプルダウンはノーツボタン直後のキャレット(tbDirCaret)で開く（旧tbDirBtnは廃止・buildToolbarで配線）
{ const sw=document.getElementById('tbColSw');   // 1個のスウォッチ＝クリックでカラーパレット（配置色の切替はパレット内 or F・ヘルバ様指定 2026-07-14）
  if(sw) sw.addEventListener('click',e=>{ pickHexAt(e.currentTarget, brush.c===0?cRED:cBLUE, hex=>setNoteColorHex(brush.c,hex)); }); }
// ライトブラシは横並びツールバー化（旧tbLightBtnの単一ドロップダウンは廃止・ヘルバ様指定）
addEventListener('pointerdown', e=>{                       // ツールバー外クリックでパネルを閉じる
  if(!e.target.closest||(!e.target.closest('#maintb')&&!e.target.closest('#setQuick'))){
    document.querySelectorAll('.tbpanel').forEach(x=>x.style.display='none');
    document.querySelectorAll('#maintb .tbi.on').forEach(x=>x.classList.remove('on')); }
  if(!e.target.closest||!e.target.closest('#menubar .mbWrap')) closeFileMenu();   // メニューの外を押した＝閉じる
}, true);
// ---- ペインホバー追跡（Tabの対象） ----
// enterだけだと起動処理中（three.js初期化等）にイベントを取りこぼし、初回TabがNOTES/LIGHTに化ける
// → pointermoveでも常時更新して自己修復（どのタイミングでマウスが入っていても正しいペインを指す）
function paneOf(t){ if(!t||!t.closest) return null;
  return t.closest('#nodecol')?'node':t.closest('#pvpane')?'pv':t.closest('#main')?'main':null; }
addEventListener('pointermove',e=>{ const m=paneOf(e.target); if(m) hoverPane=m; },{passive:true});
[['pvpane','pv'],['nodecol','node'],['main','main']].forEach(([id,m])=>{
  const el=document.getElementById(id); if(el) el.addEventListener('pointerenter',()=>hoverPane=m); });
// ---- 設定モーダル（開くのは openSettings） ----
function settingsOpen(){ return document.getElementById('settingsBg').style.display==='flex'; }
function closeSettings(){
  const el=document.activeElement; if(el&&el.closest&&el.closest('#settingsBg')) el.blur();   // 入力の途中の値を決めてから（見えない欄にキーを残さない）
  if(_keyCapture){ _keyCapture=null; renderKeyEditor(); }   // キー待ちのまま閉じた＝やめる（残すと、次に押したキーが見えない所で割り当てられる）
  document.getElementById('settingsBg').style.display='none'; }
/** 環境設定を開いている間のキー（2026-12-17。前は裏の譜面に効いた＝Delete で選んだノーツが消える・Space で再生が始まる・Tab で裏の画面が切り替わる・Esc で閉じない）。
 *  上に重なる画面（言語パック・確認など）は capture で止める＝ここへは来ない（Esc は上の画面が先）。数値の手入力・ショートカットのキー待ちも、それぞれの所で先に止まる。
 *  再生のキーは「止める」だけ残す: 再生したまま開くと音を止められなくなる（止めても譜面は変わらない）。始めるのは、見えない裏で動き出すのでしない。
 *  チェック・選択欄・文字の欄の上では、そのキー本来の働き（チェックを付ける等）が先 */
function settingsKey(e){
  if(e.key==='Escape'){ if(!e.repeat&&!e.isComposing){ e.preventDefault(); closeSettings(); } return; }
  if(e.key==='Tab'){ settingsTab(e); return; }
  const el=e.target;
  if(playing&&hit(e,'play')&&!(el&&el.matches&&el.matches('select,textarea,input:not([type=range])'))){ e.preventDefault(); if(!e.repeat) playToggle(); } }
/** Tab は環境設定の中だけを回る（端で折り返す。外へ出ると、裏のボタンを Enter・Space で押せてしまう） */
function settingsTab(e){
  const all=[...document.querySelectorAll('#settingsBox :is(button,input,select,textarea,a[href])')].filter(x=>!x.disabled&&x.tabIndex>=0&&x.getClientRects().length);
  const i=all.indexOf(document.activeElement), back=e.shiftKey; if(!all.length) return;
  if(i<0||i===(back?0:all.length-1)){ e.preventDefault(); all[back?all.length-1:0].focus(); } }
document.getElementById('settingsClose').onclick=closeSettings;
document.querySelectorAll('#settingsBox .setTab').forEach(btn=>btn.addEventListener('click',()=>{   // タブで項目画面を切替（アプリ/音量/Preview/カメラ）
  const tab=btn.dataset.tab;
  document.querySelectorAll('#settingsBox .setTab').forEach(b=>b.classList.toggle('on',b===btn));
  document.querySelectorAll('#settingsBox .setPanel').forEach(p=>p.classList.toggle('on',p.dataset.panel===tab));
  if(tab==='keys'){ try{ renderKeyEditor(); }catch(_){} }   // ショートカット編集タブ＝表示時に描画
  if(tab==='media') libOnline.refreshPrefs();   // MEDIA タブ＝全曲データ・プレイ記録の今の状態を聞き直す
}));
// ---- ショートカット編集タブ（Phase1: 表示・取込・保存。実ハンドラへの反映=Phase2で置換） ----
let _keyCapture=null;   // {id} 取込中のアクション
const _catMeet=(x,y)=>x===y||x==='common'||y==='common'||(x==='view'&&(y==='notes'||y==='light'))||(y==='view'&&(x==='notes'||x==='light'));   // 同じ時に効く区分どうしか（3D ビュー＝NOTES・LIGHTING の両方）
const _kfShare=(x,y)=>opMode==='cm'&&CM_SHARE.some(p=>p.includes(x)&&p.includes(y));   // わざと同じキーにした組
function _kfConflict(id){   // 重複警告: 同カテゴリ or 共通との衝突のみ（別ペイン同士は許容）。2つ目のキーどうしも見る
  const a=ACT_BY_ID[id]; if(!a) return null; const bs=effBinds(id);
  for(const o of ACTIONS){ if(o.id===id||!_catMeet(o.cat,a.cat)||_kfShare(o.id,id)) continue;
    if(effBinds(o.id).some(b=>bs.some(x=>sameBind(b,x)))) return o.id; }
  return null;
}
function renderKeyEditor(){
  const host=document.getElementById('keyEditBody'); if(!host) return;
  host.innerHTML='';
  for(const [cat,catLabel] of ACT_CATS){
    const acts=ACTIONS.filter(a=>a.cat===cat&&(defBinds(a.id).length||_keymap[a.id])); if(!acts.length) continue;   // 今のモードに初めの割り当てが無い操作（ChroMapper モードだけの物）は出さない
    const h=document.createElement('div'); h.textContent=t('act.cat.'+cat,catLabel);
    h.style.cssText='color:#8a8a92;font-weight:700;margin:18px 0 7px;font-size:11px;letter-spacing:.1em;text-transform:uppercase'; host.appendChild(h);
    for(const a of acts){
      const b=effBind(a.id), overridden=!!_keymap[a.id], capturing=_keyCapture&&_keyCapture.id===a.id;
      const row=document.createElement('div'); row.style.cssText='display:flex;align-items:center;gap:8px;padding:6px 0;font-size:12.5px';
      const lbl=document.createElement('span'); lbl.textContent=actLabel(a); lbl.style.cssText='flex:1;color:#cfd6de';
      const cur=document.createElement('kbd'), cf=_kfConflict(a.id); cur.textContent=capturing?t('key.press','キーを押す…'):comboStr(b); cur.dataset.act=a.id;
      cur.style.cssText='min-width:96px;text-align:center;background:'+(capturing?'#8160e3':'#2d2d2d')+';border:1px solid '+(cf?'#ff8a94':'#000')+';border-radius:5px;padding:2px 8px;color:#fff;font-weight:700';
      if(cf) cur.title=tf('key.conflict','「{name}」と重複しています',{name:actLabel(ACT_BY_ID[cf]||{})});
      const also=effBinds(a.id).slice(1);   // いつも効く別のキー（ChroMapper モード）
      if(also.length){ const s=document.createElement('span'); s.className='keyAlso'; s.textContent=tf('key.also','{keys} でも',{keys:also.map(comboStr).join('・')}); s.style.cssText='color:#8a8a92;font-size:11px'; lbl.append(' ',s); }
      const chg=document.createElement('button'); chg.textContent=capturing?t('key.cancel','取消'):t('key.change','変更'); chg.style.cssText='padding:3px 10px;font-size:11px';
      chg.onclick=()=>{ _keyCapture=capturing?null:{id:a.id}; renderKeyEditor(); };
      row.append(lbl,cur,chg);
      if(overridden){ const rs=document.createElement('button'); rs.textContent=t('key.default','既定'); rs.title=t('key.defaultTip','既定に戻す'); rs.style.cssText='padding:3px 8px;font-size:11px';
        rs.onclick=()=>{ delete _keymap[a.id]; saveKeymap(); renderKeyEditor(); }; row.append(rs); }
      host.appendChild(row);
    }
  }
}
addEventListener('keydown',e=>{   // 取込中: 押されたキーを捕捉しアプリのショートカットには流さない（capture段階で先取り）
  if(!_keyCapture) return;
  if(['Control','Alt','Shift','Meta'].includes(e.key)) return;   // 修飾単独は確定待ち
  e.preventDefault(); e.stopPropagation();
  if(e.key!=='Escape'){
    const b=comboFromEvent(e), a=ACT_BY_ID[_keyCapture.id];
    if(a&&sameBind(b,defBinds(a.id)[0])) delete _keymap[a.id]; else if(a) _keymap[a.id]=b;   // 既定（今のモードの）と同じなら上書き解除
    saveKeymap();
  }
  _keyCapture=null; renderKeyEditor();
}, true);
{ const rb=document.getElementById('keysResetAll'); if(rb) rb.onclick=()=>{ _keymap={}; saveKeymap(); renderKeyEditor(); }; }
document.getElementById('settingsReset').onclick=async()=>{   // 全ての環境設定(bsnm_*)を初回起動時=settings.default.json の状態へ戻す
  if(!confirm(t('cf.resetPrefs','画面比率・音量・カメラ速度・ショートカット表示など、全ての環境設定を初回起動時の状態に戻します。よろしいですか？'))) return;
  let defs={};
  try{ defs=await (await fetch('config/settings.default.json?v='+Date.now(),{cache:'no-store'})).json(); }catch(e){}
  try{ for(let i=localStorage.length-1;i>=0;i--){ const k=localStorage.key(i); if(k&&k.indexOf('bsnm_')===0) localStorage.removeItem(k); } }catch(e){}   // 既存の個人設定を全消去
  try{ for(const k in defs) if(k.indexOf('bsnm_')===0) localStorage.setItem(k,defs[k]); }catch(e){}   // デフォルト値を適用
  try{ await fetch('__settings/save',{method:'POST',headers:{'Content-Type':'application/json','X-NLM-Request':'1'},body:JSON.stringify({data:defs})}); }catch(e){}   // settings.json も即確定（reload前にデバウンス待ちしない）
  location.reload();
};
document.getElementById('settingsBg').addEventListener('pointerdown',e=>{ if(e.target.id==='settingsBg') closeSettings(); });
// 音量（マスター/ミュージック/ノーツ音/メトロノーム。localStorage保存）。右のフェーダー（マスター）・その上のボタンのポップアップ・環境設定の 3 か所が同じ volCfg を見る（js/audio/volume-panel.js）
// 初めの値: 全部 100（2026-12-18 利用者の決定。前は全部 50＝ヘルバ様指定で、曲が元の大きさより約 33dB 小さく聞こえた）。保存（bsnm_vol）があればその値。
// 保存はあるがキーが欠けている時は前の初めの値 50 で補う（前から使っている人の音が急に大きくならない）。config/settings.default.json の bsnm_vol（保存の無い人が読む）も同じ値にする
const VOL_FIRST=localStorage.getItem('bsnm_vol')==null?100:50;
let volCfg={m:VOL_FIRST,mu:VOL_FIRST,n:VOL_FIRST,mt:VOL_FIRST};
try{ Object.assign(volCfg,JSON.parse(localStorage.getItem('bsnm_vol')||'{}')); }catch(e){}
if(volCfg.mt==null) volCfg.mt=50;   // 旧保存データ（mt無し）でも既定値を補完
/** ミュージック音量のつまみ（0〜100）→ 曲の音の倍率（2026-12-13 利用者の決定・docs/開発メモ/音と書き出し.md「ミュージック音量」）:
 *  50 以下は前と同じ (mu/100)²×0.35（原作者の既定 50＝−21.16dB の聞こえ方を変えない）、50 より上は dB で直線に伸ばして 100＝1.0（0dB＝曲の元の大きさ）。0＝無音。
 *  ＝50 より上は (50 の倍率)^((100−mu)/50)。作業中の聞こえ方だけで、書き出し（song.egg）には入れない（曲の音量補正 gainDb とは別物） */
const MU_KNEE=50, MU_KNEE_G=(MU_KNEE/100)**2*0.35;
function musicVolGain(mu){ mu=Math.max(0,Math.min(100,+mu||0));
  return mu<=MU_KNEE?(mu/100)**2*0.35:MU_KNEE_G**((100-mu)/(100-MU_KNEE)); }
function applyVolumes(){
  masterGain.gain.value=(volCfg.m/100)**2;
  gain.gain.value=musicVolGain(volCfg.mu);
  hitGain.gain.value=hitMuted?0:(volCfg.n/100)**2;   // hitMuted＝ChroMapper モードの Alt+F1（覚えない）
  metroGain.gain.value=(volCfg.mt/100)**2*1.2;   // 従来の既定0.6相当（60%^2*1.2≈0.43、100%で1.2）
  const f=document.getElementById('vol'); if(f) f.value=volCfg.m;
  const db=document.getElementById('vmDb');
  if(db) db.textContent=volCfg.m<=0?'-∞':(20*Math.log10((volCfg.m/100)**2)).toFixed(1);   // マスターの倍率（2 乗）の dB（2026-12-17。前は 2 乗が抜けて半分の値＝50 で -6.0 と出ていた。実際は -12.0）
  if(volPanel) volPanel.sync();   // ポップアップ・環境設定の行
}
/** 音量を変える（値を変える所はここだけ）: 保存し、すぐ効かせ（2026-12-13 利用者の決定。前は右のマスターフェーダーだけ・ほかは再起動で反映）、3 か所の表示をそろえる */
function setVolume(key,v){ volCfg[key]=v; localStorage.setItem('bsnm_vol',JSON.stringify(volCfg)); applyVolumes(); }
var volPanel=null;   // var＝作る前に closeFloatUI・applyVolumes から参照されても TDZ で落ちない
volPanel=installVolumePanel({t,cfg:()=>volCfg,set:setVolume,cssZoom,icon:tbIcon});   // つまみは VOL_ROWS の表から（音量を足す時はそこに 1 行＋上の applyVolumes に倍率）
applyVolumes();
// UI文字サイズ（80〜150%、localStorage保存。Canvas描画以外のUIに適用）
let uiScale=parseFloat(localStorage.getItem('bsnm_uiscale')||'1');
function applyUiScale(){
  ['#menubar','#maintb','.modeLabel','#modeKeys','#nodeKeys','#statChip','#infoPanel','#pvVis','#settingsBox','#volPanel','#tabFolder','#bodyRp .rpZ']   // REPLAY はリプレイの窓（iframe）の外だけ
    .forEach(sel=>document.querySelectorAll(sel).forEach(el=>el.style.zoom=uiScale));   // #ctxmenu は除外（position:fixed＋zoomで右クリックメニューの位置がズレるため）
}
{ const el=document.getElementById('uiSpd'), lv=document.getElementById('uiVal');
  el.value=Math.round(uiScale*100); lv.textContent=el.value;
  el.addEventListener('input',()=>{ lv.textContent=el.value;
    localStorage.setItem('bsnm_uiscale',el.value/100); });   // 保存のみ・再起動で反映（ドラッグ中に実サイズを変えない）
  applyUiScale(); }
// カメラ速度（現行速度=100%基準、localStorage保存）
let camRotSpeed=1, camZoomSpeed=1, camPanSpeed=1;
try{ const cs=JSON.parse(localStorage.getItem('bsnm_camspd')||'{}');
  camRotSpeed=cs.rot??1; camZoomSpeed=cs.zoom??1; camPanSpeed=cs.pan??1; }catch(e){}
function wireSpd(id,valId,key,initVal){
  const el=document.getElementById(id), lv=document.getElementById(valId);
  el.value=Math.round(initVal*100); lv.textContent=el.value;
  el.addEventListener('input',()=>{ lv.textContent=el.value;   // 保存のみ・実速度(camRotSpeed等)は変えない＝再起動で反映
    let cs={}; try{ cs=JSON.parse(localStorage.getItem('bsnm_camspd')||'{}'); }catch(e){}
    cs[key]=el.value/100; localStorage.setItem('bsnm_camspd',JSON.stringify(cs)); });
}
wireSpd('rotSpd','rotVal','rot',camRotSpeed);
wireSpd('zoomSpd','zoomVal','zoom',camZoomSpeed);
wireSpd('panSpd','panVal','pan',camPanSpeed);
// 3Dビューのホイール（タイムラインスクラブ）方向反転。感覚に個人差があるため環境設定でON/OFF（ヘルバ様指定 2026-09-21）
let invert3DScroll=(localStorage.getItem('bsnm_invert3dscroll')==='1');
{ const el=document.getElementById('invert3DScroll'); if(el){ el.checked=invert3DScroll;
  el.addEventListener('change',()=>{ invert3DScroll=el.checked; localStorage.setItem('bsnm_invert3dscroll',invert3DScroll?'1':'0'); }); } }
// 2D画面（NLEレイヤー/Music）のホイール時間移動の反転。3Dとは別項目（2026-09-28）。初期値=反転なし＝3Dの既定と同じ向き
let invert2DScroll=(localStorage.getItem('bsnm_invert2dscroll')==='1');
{ const el=document.getElementById('invert2DScroll'); if(el){ el.checked=invert2DScroll;
  el.addEventListener('change',()=>{ invert2DScroll=el.checked; localStorage.setItem('bsnm_invert2dscroll',invert2DScroll?'1':'0'); }); } }
// preview設定（bloom/ambient等。bsnm_pv4に%で保存=100%が既定・pv4へはrawでpush。Previewを開くと反映）
let pvCfg={str:100,rad:100,thr:100,amb:100,ems:100,refl:100};
try{ Object.assign(pvCfg,JSON.parse(localStorage.getItem('bsnm_pv4')||'{}')); }catch(e){}
const PV_BASE={str:0.85,rad:1.0,thr:0.32,amb:1.0,ems:1.0,refl:1.0};   // 100%時の実値（preview-v4の既定と一致）
function applyPvSettings(){ if(!_PV4) return;   // pv4未ロード時はスキップ（起動時にactivateフックが再適用）
  _PV4.setBloomStrength&&_PV4.setBloomStrength(PV_BASE.str*pvCfg.str/100);
  _PV4.setBloomRadius&&_PV4.setBloomRadius(PV_BASE.rad*pvCfg.rad/100);
  _PV4.setBloomThreshold&&_PV4.setBloomThreshold(PV_BASE.thr*pvCfg.thr/100);
  _PV4.setAmbientLevel&&_PV4.setAmbientLevel(pvCfg.amb/100);
  _PV4.setEmissionScale&&_PV4.setEmissionScale(pvCfg.ems/100);
  _PV4.setReflStrength&&_PV4.setReflStrength(pvCfg.refl/100); }
function wirePv(id,key){ const el=document.getElementById(id), lv=document.getElementById(id+'Val'); if(!el) return;
  el.value=pvCfg[key]; if(lv) lv.textContent=el.value;
  el.addEventListener('input',()=>{ pvCfg[key]=+el.value; if(lv) lv.textContent=el.value;
    try{ localStorage.setItem('bsnm_pv4',JSON.stringify(pvCfg)); }catch(e){}
    applyPvSettings();   // 保存＋即時反映（applyPvSettingsは_PV4未ロード時に自前でskip＝起動フックで再適用）
  }); }
wirePv('pvBloomStr','str'); wirePv('pvBloomRad','rad'); wirePv('pvBloomThr','thr');
wirePv('pvAmb','amb'); wirePv('pvEms','ems'); wirePv('pvRefl','refl');
// 環境設定の全スライダー: 値(100%等)をダブルクリックで数値入力（範囲内にクランプ→既存handlerで適用）
document.querySelectorAll('#settingsBox .slRow').forEach(row=>{
  const range=row.querySelector('input[type=range]'), valSpan=row.querySelector('.t span[id]');
  if(!range||!valSpan) return;
  valSpan.style.cursor='text'; valSpan.title=t('ui.dblClickInput','ダブルクリックで数値入力'); valSpan.dataset.i18nT='ui.dblClickInput';   // 起動直後（言語の読込前）に作る＝言語の読込・切替で訳し直す
  valSpan.addEventListener('dblclick',()=>{
    if(valSpan.querySelector('input')) return;
    const inp=document.createElement('input'); inp.type='text'; inp.value=range.value;
    inp.style.cssText='width:46px;background:#1f1f1f;border:1px solid #8160e3;border-radius:4px;color:#eee;font:inherit;text-align:right;outline:none;';
    valSpan.textContent=''; valSpan.appendChild(inp); inp.focus(); inp.select();
    let done0=false;
    const done=ok=>{ if(done0) return; done0=true; const n=parseFloat(inp.value); inp.remove();
      if(ok&&isFinite(n)){ range.value=Math.max(+range.min||0,Math.min(+range.max||100,n));
        range.dispatchEvent(new Event('input',{bubbles:true})); range.dispatchEvent(new Event('change',{bubbles:true})); }
      if(!valSpan.textContent) valSpan.textContent=range.value; };   // handlerがvalSpanを更新しない場合の保険
    inp.addEventListener('keydown',e=>{ e.stopPropagation(); if(e.key==='Enter')done(true); if(e.key==='Escape')done(false); });
    inp.addEventListener('blur',()=>done(true));
  });
});
// ノーツのレーンの本数のスライダー（今のプロジェクトのノーツのレーンを直接編集＋新規作成の既定。既存のレーン増減を流用。ライトは変えない）
{ const el=document.getElementById('laneRatio'), lv=document.getElementById('laneRatioVal');
  if(el){ el.value=notesLanes; if(lv) lv.textContent=String(notesLanes);
    el.addEventListener('input',()=>{ if(lv) lv.textContent=String(+el.value); });   // ドラッグ中はラベルだけ
    el.addEventListener('change',()=>{ try{ localStorage.setItem('bsnm_noteLanes',String(el.value)); }catch(e){} setNoteLanes(+el.value); }); } }   // 個人の初期設定として保存＋現プロジェクトへ適用
// 環境設定の「言語 / Language」: 選び（自動＝Windows の表示言語・日本語・English・入れた言語パック＝名前と訳した数／全部）と［言語パック…］（2026-12-09）。
// 選ぶと bsnm_lang に書いて（自動は 'auto'）読み込み直さずに訳し直す（loadLang）。選びの一覧はサーバーの答え（/__lang/dict・status の list）から作る
const langSel=document.getElementById('langSel');
function syncLangSel(){ const langSel=document.getElementById('langSel'); if(!langSel) return;   // loadLang から呼ぶ＝上の const より前に呼ばれても落ちないように要素を引き直す
  const L=Array.isArray(langList)&&langList.length?langList:[{code:'ja',name:'日本語'},{code:'en',name:'English'}];
  const nm=c=>{ const it=L.find(x=>x.code===c); return it&&it.name?it.name:({ja:'日本語',en:'English'}[c]||c); };
  const opts=[['auto',tf('set.langAuto','自動（Windows の表示言語: {name}）',{name:nm(langOs)})]];
  for(const it of L) opts.push([it.code,(it.code==='ja'||it.code==='en'||!it.total)?nm(it.code):tf('set.langPart','{name}（{n}／{total}）',{name:nm(it.code),n:it.translated,total:it.total})]);
  langSel.replaceChildren(...opts.map(([v,txt])=>new Option(txt,v)));   // 名前はパック（他人のファイル）由来＝Option の文字（textContent）
  const s=langSetting(); langSel.value=s!=='auto'&&L.some(x=>x.code===s)?s:'auto'; }
function chooseLang(code){ try{ localStorage.setItem('bsnm_lang',LANG_CODE_RE.test(code)?code:'auto'); }catch(_){} return loadLang(); }
langSel.onchange=()=>{ chooseLang(langSel.value); };
syncLangSel();
var langPack=installLangPack({t,tf,setting:langSetting,current:()=>langCode,choose:chooseLang,reload:()=>loadLang(),
  listChanged:st=>{ if(st&&Array.isArray(st.list)){ langList=st.list; if(st.os==='ja'||st.os==='en') langOs=st.os; syncLangSel(); } }});
{ const b=document.getElementById('langPackBtn'); if(b) b.addEventListener('click',()=>langPack.open()); }
// ---- 数値ステッパー共通（BPM・プレビュー秒）: ‹›=±1 / Shift+‹›=±0.1 / 値クリック=手打ち ----
function wireStepper(el,{get,set,fmt,editFmt,prefix='',step=1,shiftStep=0.1}){   // editFmt=編集時の表示（単位を除く等）。無ければfmt
  if(!el) return; const v=el.querySelector('.bfV'); if(!v) return;
  const sync=()=>{ if(!v.querySelector('input')) v.textContent=prefix+fmt(get()); };
  el.querySelectorAll('.bfA').forEach(a=>a.addEventListener('click',e2=>{
    set(get()+(a.dataset.k==='up'?1:-1)*(e2.shiftKey?shiftStep:step)); sync(); }));   // ‹›=±step / Shift+‹›=±shiftStep（既定 ±1 / ±0.1）
  const startEdit=()=>{ if(v.querySelector('input')) return;   // 見出し/数値どちらのクリックでも編集。ラベルも消して入力欄を全幅に（Blender風）・欄幅は固定のまま
    const lbl=el.querySelector('.bfLbl'), fw=el.getBoundingClientRect().width;
    el.style.width=fw+'px';                                    // 欄幅を今の幅に固定（ラベルを隠しても縮まない）
    if(lbl) lbl.style.display='none';                          // 見出しを隠す
    v.style.flex='1'; v.style.width='auto'; v.style.marginLeft='0';   // 数値欄を全幅へ広げる
    const inp=document.createElement('input'); inp.type='text'; inp.value=(editFmt||fmt)(get());   // 編集中は単位を除いた数値だけ（秒など）
    inp.style.cssText='width:100%;box-sizing:border-box;background:#1f1f1f;border:1px solid var(--accent,#8160e3);border-radius:3px;color:#eee;font:inherit;text-align:center;outline:none;padding:0 4px;margin:0;';
    v.textContent=''; v.appendChild(inp); inp.focus(); inp.select();
    let done0=false;
    const done=ok=>{ if(done0) return; done0=true; const n=parseFloat(inp.value);
      if(ok&&isFinite(n)) set(n); inp.remove();
      el.style.width=''; if(lbl) lbl.style.display=''; v.style.flex=''; v.style.width=''; v.style.marginLeft='';   // 元に戻す
      sync(); };
    inp.addEventListener('keydown',e2=>{ e2.stopPropagation(); if(e2.key==='Enter')done(true); if(e2.key==='Escape')done(false); });
    inp.addEventListener('blur',()=>done(true)); };
  v.addEventListener('click',startEdit);
  const lbl=el.querySelector('.bfLbl'); if(lbl) lbl.addEventListener('click',startEdit);   // 見出しクリックでも入力（Blender風）
  el._sync=sync; sync();
}
// ※試聴区間（旧ヘッダーの「プレビュー開始/プレビュー長」）はINFO画面の試聴ノードへ移設（2026-09-28）
function refreshMusicHdr(){ ['bpmField','njsField','offField','leadInField','gainField'].forEach(id=>{ const el=document.getElementById(id); if(el&&el._sync) el._sync(); }); applySongGain(); refreshJdInfo(); refreshChainPanel(); refreshArcPanel(); }
wireStepper(document.getElementById('bpmField'),{get:()=>BPM,set:setBPMv,fmt:x=>x.toFixed(2)});   // 見出し「BPM」は .bfLbl（フィールド内）に分離
wireStepper(document.getElementById('njsField'),{get:()=>njsOffCur().njs, set:v=>setNjsCur('njs',Math.max(0,Math.round(v*100)/100)), fmt:x=>String(parseFloat((+x).toFixed(2)))});   // 飛来速度NJS（難易度別・整数～小数）
wireStepper(document.getElementById('offField'),{get:()=>njsOffCur().offset, set:v=>setNjsCur('offset',Math.round(v*1000)/1000), fmt:x=>(+x).toFixed(3), step:0.01, shiftStep:0.001});   // 飛来オフセット（難易度別・0.000表示・‹›=±0.01・Shift=±0.001）
// 曲頭への無音追加（ms・全難易度共通）。songNode.offsetは負の秒数として保持し、
// getSongOff()経由でプレビュー再生にもそのまま反映される。書き出し時はexportMap()がffmpegで
// song.eggへ実際に焼き込む（追加方向のみ・Info.dat側の対応状況に依存しない確実な方式）。
function getLeadInMs(){ const o=songNode&&songNode.offset; return (isFinite(o)&&o<0)?Math.round(-o*1000):0; }
// ---- song.egg へ Musicの配置（開始位置・分割・トリム）を反映する（2026-10-04）----
// 以前は無音追加だけを焼き込み、NLEでMusicを動かす/切ると、エディタでは合っているのにゲームではずれた。
// 切り貼り表 [[元の音源の開始秒, 終了秒, 書き出し先の開始秒], …] はエディタの再生（play）と同じ計算＝区間 sg は
// 「拍 sg.beat の時刻から、元の音源の off0+sg.off 秒目を sg.dur 秒鳴らす」（off0=getSongOff()＝無音追加ぶんの負の値）。
// 元の音源の範囲外（無音追加の先頭など）は切り詰め、その分あとから鳴らす（play と同じ）。
// musicPieces は msegs の順のまま（スペクトログラムの帯も同じ表で描く＝drawSpecPane。Musicを動かす・切ると波形と一緒に動く・切れる・2026-10-20）
function musicPieces(){
  if(!audioBuf) return [];
  const off0=getSongOff(), D=audioBuf.duration, out=[];
  for(const sg of msegs()){ let s=off0+sg.off, d=sg.dur, at=beatToTimeTM(sg.beat);
    if(s<0){ at-=s; d+=s; s=0; }
    const e=Math.min(D,s+d); if(e-s>0.001) out.push([s,e,at]); }
  return out;
}
function eggPieces(){ return musicPieces().sort((a,b)=>a[2]-b[2]); }
// 元の音源の秒 → 書き出した song.egg の秒（試聴区間の開始用）。その秒が切り取られていれば、その後で最初に鳴る区間の頭
function eggOutSecOf(src){
  const P=eggPieces(); if(!P.length) return src+getLeadInMs()/1000;
  for(const [s,e,at] of P) if(src>=s-1e-6&&src<e) return at+(src-s);
  const nx=P.filter(q=>q[0]>src).sort((a,b)=>a[0]-b[0])[0];
  return nx?nx[2]:P[0][2];
}
function eggLength(){ const P=eggPieces(); return P.length?Math.max(...P.map(([s,e,at])=>at+e-s)):null; }   // 書き出す song.egg の長さ（秒）
function setLeadInMs(ms){ if(!songNode) return; ms=Math.max(0,Math.round(ms));
  songNode.offset=ms>0?-(ms/1000):0; metaDirty=true;
  if(audioBuf) buildWaveData();
  if(pv4On&&typeof pv4Push==='function') pv4Push(); }
wireStepper(document.getElementById('leadInField'),{get:getLeadInMs, set:setLeadInMs, fmt:x=>Math.round(x)+' ms', editFmt:x=>String(Math.round(x)), step:10, shiftStep:1});
// ---- 曲の音量補正（dB・全難易度共通・2026-10-18）----
// 無音追加と同じく曲そのものの加工: 再生（本編・試聴）は songGain で効かせ、書き出しは ffmpeg の volume で song.egg に焼き込む。
// 環境設定の「ミュージック音量」（作業中の聞こえ方だけ・書き出しに入らない）とは別物。値は songNode.gainDb（0 の時はキーを持たない＝
// 0 に戻せば未保存のランプも消える）。「自動調整」は loudness.js（平均 -9 LUFS を目標・ピーク -1 dB で止める・自動では下げない）。
// 部品は Musicレーンの左溝（#musicGain）
function getSongGainDb(){ const g=songNode?+(songNode.gainDb||0):0; return isFinite(g)?g:0; }
const fmtGainDb=x=>(x>0?'+':'')+(+x).toFixed(1)+' dB';
function setSongGainDb(db){ if(!songNode) return;
  db=Math.round(Math.min(GAIN_MAX_DB,Math.max(GAIN_MIN_DB,+db||0))*10)/10;
  if(db===getSongGainDb()) return;
  snapshot('node');   // 戻す/やり直すの対象（songNode は 'node' の履歴に入っている）
  if(db) songNode.gainDb=db; else delete songNode.gainDb;
  metaDirty=true; applySongGain(); }
var _songGainApplied=null;   // var＝起動初期の refreshMusicHdr から呼ばれても TDZ で落ちない
/** songNode.gainDb を再生の音量へ反映（変更・Undo・プロジェクトの読込のどれでも、refreshMusicHdr の定期同期で追従する） */
function applySongGain(){ if(!songGain) return;
  const db=getSongGainDb(); if(db===_songGainApplied) return; _songGainApplied=db;
  const p=songGain.gain, now=actx.currentTime;   // 急に変えるとプツッと鳴るので 30ms かけて変える
  p.cancelScheduledValues(now); p.setValueAtTime(p.value,now); p.linearRampToValueAtTime(10**(db/20),now+0.03); }
wireStepper(document.getElementById('gainField'),{get:getSongGainDb, set:setSongGainDb, fmt:fmtGainDb, editFmt:x=>(+x).toFixed(1), step:0.5, shiftStep:0.1});
let _gainBusy=false;
async function autoSongGain(){
  if(_gainBusy) return;
  if(!songNode||!audioBuf){ showErr(t('msg.gainNoAudio','音源が読み込まれていないため音量を測れません')); return; }
  _gainBusy=true;
  try{
    stat(t('msg.gainMeasuring','曲の音量を測っています…'));
    await new Promise(r=>setTimeout(r,30));   // 表示してから測る（3分の曲で0.4秒ほど止まる）
    const P=eggPieces();   // 書き出す song.egg に入る所だけを測る（Musicを切っていれば切った後の音）
    const chs=Array.from({length:audioBuf.numberOfChannels},(_,i)=>audioBuf.getChannelData(i));
    const m=measureLoudness(chs,audioBuf.sampleRate,P.length?P.map(q=>[q[0],q[1]]):null), a=autoGain(m);
    if(a.by==='silent'){ showErr(t('msg.gainSilent','音が小さすぎて測れませんでした')); return; }
    setSongGainDb(a.db); refreshMusicHdr();
    const f1=v=>(+v).toFixed(1), v={gain:fmtGainDb(a.db),l0:f1(m.lufs),p0:f1(m.peakDb),l1:f1(m.lufs+a.db),p1:f1(m.peakDb+a.db),target:AUTO_TARGET_LUFS};
    if(a.by==='loud') showOk(tf('msg.gainLoud','十分な音量のため上げません（平均 {l0} LUFS・目標 {target} LUFS。自動では下げません）。音量補正は 0.0 dB です',v));
    else if(a.by==='noRoom') showOk(tf('msg.gainNoRoom','これ以上上げると音が割れるため上げません（ピーク {p0} dB）。音量補正は 0.0 dB です',v));
    else if(a.by==='peak') showOk(tf('msg.gainUpPeak','音量補正を {gain} にしました（平均 {l0} → {l1} LUFS・ピーク {p0} → {p1} dB）。目標の {target} LUFS の手前ですが、これ以上は音が割れます',v));
    else showOk(tf('msg.gainUp','音量補正を {gain} にしました（平均 {l0} → {l1} LUFS・ピーク {p0} → {p1} dB）',v));
  } finally { _gainBusy=false; }
}
{ const b=document.getElementById('gainAutoBtn'); if(b) b.addEventListener('click',()=>autoSongGain()); }
{ const b=document.getElementById('tempoDetectAllBtn'); if(b) b.addEventListener('click',()=>autoDetectAllTempoParts()); }
setInterval(refreshMusicHdr,300);   // BPM/プレビュー/NJS/オフセットは曲読込・難易度切替・マーカー転送など外部からも変わるため定期同期
// ---- 簡易レベルメーター ----
// varで宣言: 初期化時のresize()がこの定義より先に走ってもTDZにならない
var vmEl=null, vmg=null, vmW=0, vmH=0, vmHold=0;
function vmResize(){ vmEl=vmEl||document.getElementById('vmcv'); if(!vmEl) return;
  vmg=vmg||vmEl.getContext('2d');
  const r=vmEl.getBoundingClientRect();
  vmW=r.width; vmH=r.height; vmEl.width=vmW*devicePixelRatio; vmEl.height=vmH*devicePixelRatio;
  vmg.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0); }
function drawMeter(){
  if(!vmW||!vmg) return;
  analyser.getFloatTimeDomainData(vmData);
  let pk=0; for(let i=0;i<vmData.length;i+=2){ const a=Math.abs(vmData[i]); if(a>pk) pk=a; }
  vmHold=Math.max(pk,vmHold*0.96);
  vmg.clearRect(0,0,vmW,vmH); vmg.fillStyle='#101010'; vmg.fillRect(0,0,vmW,vmH);
  const toN=v=>{ const db=20*Math.log10(Math.max(1e-4,v)); return Math.max(0,Math.min(1,(db+50)/50)); };
  const topPad=5, mH=vmH-10, barX=2, barW=Math.max(6,vmW-22), bot=topPad+mH;
  // dB目盛り（0〜50 = 0〜-50dBFS）
  vmg.font='8px '+FONT; vmg.fillStyle='#7a7a7a'; vmg.textAlign='left'; vmg.textBaseline='middle';
  vmg.strokeStyle='#3a3a3a'; vmg.lineWidth=1;
  for(const d of [0,5,10,15,20,30,40,50]){
    const y=topPad+(d/50)*mH;
    vmg.beginPath(); vmg.moveTo(barX+barW+1,y); vmg.lineTo(barX+barW+4,y); vmg.stroke();
    vmg.fillText(String(d),barX+barW+5,y);
  }
  const yFor=db=>topPad+(-db/50)*mH;                 // dbは負値
  const lvlY=bot-toN(pk)*mH, gTop=yFor(-18), yTop=yFor(-9);
  vmg.fillStyle='#3ddc84'; vmg.fillRect(barX,Math.max(lvlY,gTop),barW,Math.max(0,bot-Math.max(lvlY,gTop)));
  if(lvlY<gTop){ vmg.fillStyle='#ffd23d'; vmg.fillRect(barX,Math.max(lvlY,yTop),barW,gTop-Math.max(lvlY,yTop)); }
  if(lvlY<yTop){ vmg.fillStyle='#ff4d4d'; vmg.fillRect(barX,lvlY,barW,yTop-lvlY); }
  const py=bot-toN(vmHold)*mH;
  vmg.fillStyle='#ddd'; vmg.fillRect(barX,Math.max(topPad,py),barW,1.5);
}
// ---- 初期化 ----
setPvMode('media'); setNodeMode('edit');   // 起動時はMEDIAを先に表示（ヘルバ様指示）
setNodeColMode('nle');   // 切替はTabのみ（ラベルクリックでの切替は廃止）
const _bootReady=buildToolbar().then(()=>{ updateMainModeLabel(); return loadLang(_langBoot); });   // ツールバーのアイコン＋言語適用の完了を待てるようにPromiseを保持（言語は i18n-boot.js が読んだ辞書＝通信しない）
applyOpMode();   // 操作のモードの設定（分割・覚えた視点）と、キーの表示
if(!sections.length) newDefaultGraph();   // 起動直後はデフォルト盤面
vmResize(); applyModeDim();
// ---- ボリューム下ツール: BPM測定 / メトロノーム（既存機能への入口。アイコン=icons/bpm.svg, metronome.svg） ----
(async()=>{
  const bb=document.getElementById('vmBpmBtn'), mb=document.getElementById('vmMetroBtn');
  if(bb){ bb.innerHTML=await tbIcon('bpm'); bb.onclick=e=>runBpmEstimate(e); }
  if(mb){ mb.innerHTML=await tbIcon('metronome');
    const sync=()=>{ const n=metroNode(); mb.classList.toggle('on',!!(n&&n.data&&n.data.on)); };
    mb.onclick=()=>{ let n=metroNode();
      if(n){ n.data.on=n.data.on?0:1; } else { n=createExtra('metro',0,0); }
      metaDirty=true; sync(); stat(n.data.on?'メトロノーム ON':'メトロノーム OFF'); };
    sync(); setInterval(sync,1000); }   // プロジェクト読込等で外から状態が変わっても追従
  // BPMステッパーはMusicレーン左溝（drawOvGutter）へ移設
})();
// フォント読込完了後、代替フォントで焼けたCanvasテクスチャを作り直す
document.fonts.ready.then(()=>{
  [numTexCache,markNameTexCache,numSprTexCache,laneTexCache,tmNameTexCache].forEach(c=>{ for(const k in c) delete c[k]; });
  laneNameSprites.forEach((sp,i)=>{ sp.material.map=laneTex(LIGHT_LANES[i].n); sp.material.needsUpdate=true; });
});

// ---- Blender風スプリッタ: ペイン境界ドラッグでリサイズ（位置は自動保存→次回起動時に復元。localStorage=ブラウザプロファイル単位=ユーザーごと） ----
function saveSplits(){ localStorage.setItem('bsnm_split',JSON.stringify({
  v:Math.round(document.getElementById('pvpane').getBoundingClientRect().width),
  h:Math.round(document.getElementById('toprow').getBoundingClientRect().height)})); }
{ let sv={}; try{ sv=JSON.parse(localStorage.getItem('bsnm_split')||'{}'); }catch(e){}
  if(sv.v>0) document.getElementById('pvpane').style.width=Math.max(240,Math.min(innerWidth*0.6,sv.v))+'px';   // ウィンドウが小さくなっていても範囲内へクランプ
  if(sv.h>0) document.getElementById('toprow').style.height=Math.max(120,Math.min(innerHeight*0.7,sv.h))+'px';
  if(sv.v>0||sv.h>0) resize(); }
// ---- 起動カバーの解除: 初期化(ツールバー+言語)＋レイアウト確定後に暗幕を外す（FOUC防止）----
// 万一 buildToolbar/loadLang が失敗しても操作不能にならないよう、load・3.5秒のフォールバックも張る（idempotent）
function _bootReveal(){ const bc=document.getElementById('bootCover'); if(bc&&!bc._gone){ bc._gone=1; bc.style.opacity='0'; setTimeout(()=>{ try{ bc.remove(); }catch(_){}} ,240); } }
_bootReady.catch(()=>{}).then(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>{ try{ resize(); }catch(_){} _bootReveal(); })));   // 2フレーム待ってレイアウト確定→表示
addEventListener('load',()=>setTimeout(_bootReveal,120));
setTimeout(_bootReveal,3500);
// ---- 起動の時に順番に出す物（2026-12-17）: 1 つが終わって（画面が閉じて）から次へ進む。画面を足す時は、この列に 1 行（例: 操作のモードの問い合わせは、控えの後・更新の前） ----
const STARTUP=[
  ()=>openFromNativeArg(),       // exe版: ダブルクリックで渡されたファイルを開く（何よりも先）
  ()=>backups.askRecover(),      // exe版: 前の回が未保存のまま落ちていたら「バックアップから戻しますか」
  ()=>opDialogs.askAtStart(),    // 操作のモードをまだ選んでいなければ「どちらで操作しますか」（1回だけ）
  async()=>{ await new Promise(r=>setTimeout(r,Math.max(0,3000-(performance.now()-_bootAt)))); await updater.autoCheck(); },   // 本体・プラグインの更新の知らせ（exe版）
];
let _startup=null;
function runStartup(){ return _startup||(_startup=(async()=>{ for(const f of STARTUP){ try{ await f(); }catch(e){ console.warn('起動の時の処理:',e); } } })()); }
// rAFはタブ非表示/最小化で発火しないため、タイマー/promiseベース（bootReady と load の両方、先に来た方）で確実に1回だけ始める。
_bootReady.catch(()=>{}).then(runStartup);
addEventListener('load',()=>setTimeout(runStartup,200));
setTimeout(runStartup,1500);
// 合言葉（URL の #k=…）なしで開いた時は、保存・環境設定・アセットがサーバーに断られる（serve.py の SESSION_TOKEN）。開き直しを案内する
_bootReady.catch(()=>{}).then(()=>{ if(window.__nlmNoToken) showErr(t('msg.noToken','このURLには合言葉が付いていないため、保存・環境設定・アセットが使えません。サーバーを起動した時に表示されたURL（#k=… 付き）で開き直してください。')); });
function makeSplit(id, start, move){
  const el = document.getElementById(id);
  if(!el) return;
  el.addEventListener('pointerdown', e=>{
    e.preventDefault(); try{ el.setPointerCapture(e.pointerId); }catch(_){} el.classList.add('drag');
    const sx=e.clientX, sy=e.clientY, st=start();
    const mv=ev=>{ move(st, ev.clientX-sx, ev.clientY-sy); resize(); };
    const up=ev=>{ el.classList.remove('drag'); el.removeEventListener('pointermove',mv);
      el.removeEventListener('pointerup',up); el.removeEventListener('pointercancel',up);
      saveSplits(); };   // ドラッグを離した時に保存
    el.addEventListener('pointermove',mv); el.addEventListener('pointerup',up); el.addEventListener('pointercancel',up);
  });
}
makeSplit('splitV',
  ()=>document.getElementById('pvpane').getBoundingClientRect().width,
  (w,dx,dy)=>{ document.getElementById('pvpane').style.width=Math.max(240,Math.min(innerWidth*0.6,w+dx))+'px'; });
makeSplit('splitH',
  ()=>document.getElementById('toprow').getBoundingClientRect().height,
  (h,dx,dy)=>{ document.getElementById('toprow').style.height=Math.max(120,Math.min(innerHeight*0.7,h+dy))+'px'; });

let perfFrames=0, perfLast=performance.now();


  const rt = {
    THREE,
    OrbitControls,
    makeChamferBoxGeometry,
    EffectComposer,
    RenderPass,
    UnrealBloomPass,
    mergeGeometries,
  };
  try { rt.LANE = LANE; } catch (_) {}
  try { rt.LAYER = LAYER; } catch (_) {}
  try { rt.BASE_Y = BASE_Y; } catch (_) {}
  try { rt.ZPB = ZPB; } catch (_) {}
  try { rt.RED = RED; } catch (_) {}
  try { rt.BLUE = BLUE; } catch (_) {}
  try { rt.cRED = cRED; } catch (_) {}
  try { rt.cBLUE = cBLUE; } catch (_) {}
  try { rt.LRED = LRED; } catch (_) {}
  try { rt.LBLUE = LBLUE; } catch (_) {}
  try { rt.LRED_B = LRED_B; } catch (_) {}
  try { rt.LBLUE_B = LBLUE_B; } catch (_) {}
  try { rt.hexOf = hexOf; } catch (_) {}
  try { rt.FONT = FONT; } catch (_) {}
  try { rt.MAXANISO = MAXANISO; } catch (_) {}
  try { rt.DIRICON = DIRICON; } catch (_) {}
  try { rt.DIRV = DIRV; } catch (_) {}
  try { rt.ROT = ROT; } catch (_) {}
  try { rt.DIR_ANGLE = DIR_ANGLE; } catch (_) {}
  try { rt.cv = cv; } catch (_) {}
  try { rt.renderer = renderer; } catch (_) {}
  try { rt.dprScale = dprScale; } catch (_) {}
  try { rt.gpuName = gpuName; } catch (_) {}
  try { rt.scene = scene; } catch (_) {}
  try { rt.camera = camera; } catch (_) {}
  try { rt.controls = controls; } catch (_) {}
  try { rt.dl = dl; } catch (_) {}
  try { rt.LANG = LANG; } catch (_) {}
  try { rt.langCode = langCode; } catch (_) {}
  try { rt.TL = TL; } catch (_) {}
  try { rt.curTab = curTab; } catch (_) {}
  try { rt.pvMode = pvMode; } catch (_) {}
  try { rt.nodeMode = nodeMode; } catch (_) {}
  try { rt.nodeColMode = nodeColMode; } catch (_) {}
  try { rt.hoverPane = hoverPane; } catch (_) {}
  try { rt.KEYS_COMMON = KEYS_COMMON; } catch (_) {}
  try { rt.KEYS_NOTE = KEYS_NOTE; } catch (_) {}
  try { rt.KEYS_LIGHT = KEYS_LIGHT; } catch (_) {}
  try { rt.KEYS_NLE = KEYS_NLE; rt.KEYS_NODE = KEYS_NODE; } catch (_) {}
  try { rt.orbitDrag = orbitDrag; } catch (_) {}
  try { rt.panDrag = panDrag; } catch (_) {}
  try { rt.bgGrid = bgGrid; } catch (_) {}
  try { rt.floor = floor; } catch (_) {}
  try { rt.editGroup = editGroup; } catch (_) {}
  try { rt.cellPlanes = cellPlanes; } catch (_) {}
  try { rt.editFill = editFill; } catch (_) {}
  try { rt.mouseLine = mouseLine; } catch (_) {}
  try { rt.playFrame = playFrame; } catch (_) {}
  try { rt.playFill = playFill; } catch (_) {}
  try { rt.playFloorLine = playFloorLine; } catch (_) {}
  try { rt.NUMX = NUMX; } catch (_) {}
  try { rt.playDiamond = playDiamond; } catch (_) {}
  try { rt.scrubDrag = scrubDrag; } catch (_) {}
  try { rt.subPool = subPool; } catch (_) {}
  try { rt.beatPool = beatPool; } catch (_) {}
  try { rt.numTexCache = numTexCache; } catch (_) {}
  try { rt.numGeo = numGeo; } catch (_) {}
  try { rt.numPool = numPool; } catch (_) {}
  try { rt.numStripGeo = numStripGeo; } catch (_) {}
  try { rt.numStrip = numStrip; } catch (_) {}
  try { rt.markerPool = markerPool; } catch (_) {}
  try { rt.mkBaseX = mkBaseX; } catch (_) {}
  try { rt.markNameGeo = markNameGeo; } catch (_) {}
  try { rt.markNameTexCache = markNameTexCache; } catch (_) {}
  try { rt.tmPool = tmPool; } catch (_) {}
  try { rt.tmNameTexCache = tmNameTexCache; } catch (_) {}
  try { rt.LIGHT_LANES = LIGHT_LANES; } catch (_) {}
  try { rt.laneIdxByType = laneIdxByType; } catch (_) {}
  try { rt.LANE_DX = LANE_DX; } catch (_) {}
  try { rt.LANE_X0 = LANE_X0; } catch (_) {}
  try { rt.lightEvents = lightEvents; } catch (_) {}
  try { rt.lightGroup = lightGroup; } catch (_) {}
  try { rt.laneTexCache = laneTexCache; } catch (_) {}
  try { rt.laneAreaW = laneAreaW; } catch (_) {}
  try { rt.laneAreaCX = laneAreaCX; } catch (_) {}
  try { rt.laneFloor = laneFloor; } catch (_) {}
  try { rt.laneNameSprites = laneNameSprites; } catch (_) {}
  try { rt.laneBeatPool = laneBeatPool; } catch (_) {}
  try { rt.laneSubPool = laneSubPool; } catch (_) {}
  try { rt._flashBars = _flashBars; } catch (_) {}
  try { rt._fadeTri = _fadeTri; } catch (_) {}
  try { rt._transBow = _transBow; } catch (_) {}
  try { rt.CHIP_GEOS = CHIP_GEOS; } catch (_) {}
  try { rt.CHIP_EDGES = CHIP_EDGES; } catch (_) {}
  try { rt.numSprTexCache = numSprTexCache; } catch (_) {}
  try { rt.chipPool = chipPool; } catch (_) {}
  try { rt.lightMode = lightMode; } catch (_) {}
  try { rt.lightHover = lightHover; } catch (_) {}
  try { rt.lastLightFTime = lastLightFTime; } catch (_) {}
  try { rt.lightMove = lightMove; } catch (_) {}
  try { rt.pvShowNotes = pvShowNotes; } catch (_) {}
  try { rt.pvShowLights = pvShowLights; } catch (_) {}
  try { rt.pvShowStruct = pvShowStruct; } catch (_) {}
  try { rt.pvShowAmbient = pvShowAmbient; } catch (_) {}
  try { rt.lightSelection = lightSelection; } catch (_) {}
  try { rt.lightBrush = lightBrush; } catch (_) {}
  try { rt.getLightChroma = getLightChroma; } catch (_) {}
  try { rt.setLightChroma = setLightChroma; } catch (_) {}
  try { rt.applyLightChroma = applyLightChroma; } catch (_) {}
  try { rt.hexToRgb01 = hexToRgb01; } catch (_) {}
  try { rt.rgb01ToHex = rgb01ToHex; } catch (_) {}
  try { rt.L_BEHAV_N = L_BEHAV_N; } catch (_) {}
  try { rt._lgMat = _lgMat; } catch (_) {}
  try { rt._lgBody = _lgBody; } catch (_) {}
  try { rt._lgWire = _lgWire; } catch (_) {}
  try { rt._lgNum = _lgNum; } catch (_) {}
  try { rt.lightGhost = lightGhost; } catch (_) {}
  try { rt.ovWave = ovWave; } catch (_) {}
  try { rt.ovWaveLen = ovWaveLen; } catch (_) {}
  try { rt.ovBeats = ovBeats; } catch (_) {}
  try { rt.sections = sections; } catch (_) {}
  try { rt.SEC_COLORS = SEC_COLORS; } catch (_) {}
  try { rt.ovcv = ovcv; } catch (_) {}
  try { rt.ovg = ovg; } catch (_) {}
  try { rt.ovW = ovW; } catch (_) {}
  try { rt.ovH = ovH; } catch (_) {}
  try { rt.tlSpan = tlSpan; } catch (_) {}
  try { rt.tlFrozen = tlFrozen; } catch (_) {}
  try { rt.ovWin = ovWin; } catch (_) {}
  try { rt.tlViewB0 = tlViewB0; } catch (_) {}
  try { rt.tlB0 = tlB0; } catch (_) {}
  try { rt.TLGUT = TLGUT; } catch (_) {}
  try { rt.beatToX = beatToX; } catch (_) {}
  try { rt.xToBeat = xToBeat; } catch (_) {}
  try { rt.markers = markers; } catch (_) {}
  try { rt._mkSeq = _mkSeq; } catch (_) {}
  try { rt._mkRects = _mkRects; } catch (_) {}
  try { rt.ovPan = ovPan; } catch (_) {}
  try { rt.musicBeat = musicBeat; } catch (_) {}
  try { rt.musicDrag = musicDrag; } catch (_) {}
  try { rt.musicSegs = musicSegs; } catch (_) {}
  try { rt.musicSelSet = musicSelSet; } catch (_) {}
  try { rt.musicResize = musicResize; } catch (_) {}
  try { rt._ovEdgeHover = _ovEdgeHover; } catch (_) {}
  try { rt._ovClipHover = _ovClipHover; } catch (_) {}
  try { rt._musicBoxes = _musicBoxes; } catch (_) {}
  try { rt._EMPTY_SEGS = _EMPTY_SEGS; } catch (_) {}
  try { rt.PR_TAG_H = PR_TAG_H; } catch (_) {}
  try { rt.tgDrag = tgDrag; } catch (_) {}
  try { rt.ndcv = ndcv; } catch (_) {}
  try { rt.ndg = ndg; } catch (_) {}
  try { rt.ndW = ndW; } catch (_) {}
  try { rt.ndH = ndH; } catch (_) {}
  try { rt.ndCam = ndCam; } catch (_) {}
  try { rt.ND_W = ND_W; } catch (_) {}
  try { rt.IOW = IOW; } catch (_) {}
  try { rt.graphIO = graphIO; } catch (_) {}
  try { rt.cutSet = cutSet; } catch (_) {}
  try { rt._nid = _nid; } catch (_) {}
  try { rt.graphEdges = graphEdges; } catch (_) {}
  try { rt.edgesInited = edgesInited; } catch (_) {}
  try { rt.ENW = ENW; } catch (_) {}
  try { rt.extraNodes = extraNodes; } catch (_) {}
  try { rt._pickOpen = _pickOpen; } catch (_) {}
  try { rt.hx2 = hx2; } catch (_) {}
  try { rt.altIns = altIns; } catch (_) {}
  try { rt.altOuts = altOuts; } catch (_) {}
  try { rt.altSongs = altSongs; } catch (_) {}
  try { rt.activeUids = activeUids; } catch (_) {}
  try { rt.songDeleted = songDeleted; } catch (_) {}
  try { rt.OUT_DIFFS = OUT_DIFFS; } catch (_) {}
  try { rt._coverImgs = _coverImgs; } catch (_) {}
  try { rt.outDirHandle = outDirHandle; } catch (_) {}
  try { rt.songNode = songNode; } catch (_) {}
  try { rt._coverURL = _coverURL; } catch (_) {}
  try { rt._coverKey = _coverKey; } catch (_) {}
  try { rt.LGUT = LGUT; } catch (_) {}
  try { rt.MKRH = MKRH; } catch (_) {}
  try { rt.LRULER = LRULER; } catch (_) {}
  try { rt.LANE_MAX = LANE_MAX; } catch (_) {}
  try { rt.LDIV = LDIV; } catch (_) {}
  try { rt.notesLanes = notesLanes; } catch (_) {}
  try { rt.lightLanes = lightLanes; } catch (_) {}
  try { rt.laneScrN = laneScrN; } catch (_) {}
  try { rt.laneScrL = laneScrL; } catch (_) {}
  try { rt.STRIP_COLS = STRIP_COLS; } catch (_) {}
  try { rt.layerPan = layerPan; } catch (_) {}
  try { rt.layerDrag = layerDrag; } catch (_) {}
  try { rt.layerRazor = layerRazor; } catch (_) {}
  try { rt.layerBand = layerBand; } catch (_) {}
  try { rt.layerSel = layerSel; } catch (_) {}
  try { rt.markerDrag = markerDrag; } catch (_) {}
  try { rt.layerResize = layerResize; } catch (_) {}
  try { rt.layerClipboard = layerClipboard; } catch (_) {}
  try { rt._ndEdgeHover = _ndEdgeHover; } catch (_) {}
  try { rt._ndClipHover = _ndClipHover; } catch (_) {}
  try { rt.tlHoverBeat = tlHoverBeat; } catch (_) {}
  try { rt.layerMuteS = layerMuteS; } catch (_) {}
  try { rt.layerSoloS = layerSoloS; } catch (_) {}
  try { rt.layerLockS = layerLockS; } catch (_) {}
  try { rt.objLockedN = objLockedN; } catch (_) {}
  try { rt.objLockedL = objLockedL; } catch (_) {}
  try { rt.objOffEditN = objOffEditN; } catch (_) {}
  try { rt._lgBtns = _lgBtns; } catch (_) {}
  try { rt._clipSw = _clipSw; } catch (_) {}
  try { rt.layerVisible = layerVisible; } catch (_) {}
  try { rt._LCT = _LCT; } catch (_) {}
  try { rt._flatDirty = _flatDirty; } catch (_) {}
  try { rt._ndMouseY = _ndMouseY; } catch (_) {}
  try { rt.layerPaste = layerPaste; } catch (_) {}
  try { rt.MIR_D = MIR_D; } catch (_) {}
  try { rt.MIR_M = MIR_M; } catch (_) {}
  try { rt.ctxEl = ctxEl; } catch (_) {}
  try { rt._menuHidAt = _menuHidAt; } catch (_) {}
  try { rt.prcv = prcv; } catch (_) {}
  try { rt.prg = prg; } catch (_) {}
  try { rt.prW = prW; } catch (_) {}
  try { rt.prH = prH; } catch (_) {}
  try { rt.prSeek = prSeek; } catch (_) {}
  try { rt.metaDirty = metaDirty; } catch (_) {}
  try { rt.arrowTex = arrowTex; } catch (_) {}
  try { rt.dotTex = dotTex; } catch (_) {}
  try { rt.markGeo = markGeo; } catch (_) {}
  try { rt.noteGeo = noteGeo; } catch (_) {}
  try { rt.NOTE_THIN = NOTE_THIN; } catch (_) {}
  try { rt.arrowMatS = arrowMatS; } catch (_) {}
  try { rt.dotMatS = dotMatS; } catch (_) {}
  try { rt.bombGeo = bombGeo; } catch (_) {}
  try { rt.chainHeadGeo = chainHeadGeo; } catch (_) {}
  try { rt.chainLinkGeo = chainLinkGeo; } catch (_) {}
  try { rt.bombMat = bombMat; } catch (_) {}
  try { rt.wallMat = wallMat; } catch (_) {}
  try { rt.wallEdgeMat = wallEdgeMat; } catch (_) {}
  try { rt.arcMats = arcMats; } catch (_) {}
  try { rt.selGeom = selGeom; } catch (_) {}
  try { rt.selEdge = selEdge; } catch (_) {}
  try { rt.selPool = selPool; } catch (_) {}
  try { rt.dupPool = dupPool; } catch (_) {}
  try { rt.groupSelBox = groupSelBox; } catch (_) {}
  try { rt.NOTE_MATS = NOTE_MATS; } catch (_) {}
  try { rt.NOTE_MATS_HOT = NOTE_MATS_HOT; } catch (_) {}
  try { rt.NOTE_MATS_DIM = NOTE_MATS_DIM; } catch (_) {}
  try { rt.NOTE_MATS_GHOST = NOTE_MATS_GHOST; } catch (_) {}
  try { rt.dupNoteSet = dupNoteSet; } catch (_) {}
  try { rt.dupLightSet = dupLightSet; } catch (_) {}
  try { rt.dupNoteBeats = dupNoteBeats; } catch (_) {}
  try { rt.dupLightBeats = dupLightBeats; } catch (_) {}
  try { rt.dupNoteCount = dupNoteCount; } catch (_) {}
  try { rt.dupLightCount = dupLightCount; } catch (_) {}
  try { rt.dupNoteList = dupNoteList; } catch (_) {}
  try { rt.dupLightList = dupLightList; } catch (_) {}
  try { rt._dupNoteIdx = _dupNoteIdx; } catch (_) {}
  try { rt._dupLightIdx = _dupLightIdx; } catch (_) {}
  try { rt.notes = notes; } catch (_) {}
  try { rt.bombs = bombs; } catch (_) {}
  try { rt.walls = walls; } catch (_) {}
  try { rt.arcs = arcs; } catch (_) {}
  try { rt.chains = chains; } catch (_) {}
  try { rt.meshes = meshes; } catch (_) {}
  try { rt.BUILDERS = BUILDERS; } catch (_) {}
  try { rt.BPM = BPM; } catch (_) {}
  try { rt.songDur = songDur; } catch (_) {}
  try { rt.cur = cur; } catch (_) {}
  try { rt.snap = snap; } catch (_) {}
  try { rt.brush = brush; } catch (_) {}
  try { rt.curAnim = curAnim; } catch (_) {}
  try { rt.vwB = vwB; } catch (_) {}
  try { rt.vwPlayD = vwPlayD; } catch (_) {}
  try { rt.selection = selection; } catch (_) {}
  try { rt.snapV = snapV; } catch (_) {}
  try { rt.HIST_MAX = HIST_MAX; } catch (_) {}
  try { rt.undoStack = undoStack; } catch (_) {}
  try { rt.redoStack = redoStack; } catch (_) {}
  try { rt.DOM_LABEL = DOM_LABEL; } catch (_) {}
  try { rt.pal = pal; } catch (_) {}
  try { rt.cRed = cRed; } catch (_) {}
  try { rt.cBlue = cBlue; } catch (_) {}
  try { rt.typeBtns = typeBtns; } catch (_) {}
  try { rt.snapVals = snapVals; } catch (_) {}
  try { rt.snapsEl = snapsEl; } catch (_) {}
  try { rt.actx = actx; } catch (_) {}
  try { rt.masterGain = masterGain; } catch (_) {}
  try { rt.gain = gain; } catch (_) {}
  try { rt.analyser = analyser; } catch (_) {}
  try { rt.vmData = vmData; } catch (_) {}
  try { rt.audioBuf = audioBuf; } catch (_) {}
  try { rt.srcNs = srcNs; } catch (_) {}
  try { rt.playing = playing; } catch (_) {}
  try { rt.startedAt = startedAt; } catch (_) {}
  try { rt.offset = offset; } catch (_) {}
  try { rt.playStartB = playStartB; } catch (_) {}
  try { rt.avOffset = avOffset; } catch (_) {}
  try { rt.keyShow = keyShow; } catch (_) {}
  try { rt.hitGain = hitGain; } catch (_) {}
  try { rt.metroGain = metroGain; } catch (_) {}
  try { rt.metroFlashMs = metroFlashMs; } catch (_) {}
  try { rt.prevPlayBeat = prevPlayBeat; } catch (_) {}
  try { rt.rawDiff = rawDiff; } catch (_) {}
  try { rt.diffV3 = diffV3; } catch (_) {}
  try { rt.currentDiffName = currentDiffName; } catch (_) {}
  try { rt.projDiffs = projDiffs; } catch (_) {}
  try { rt.projFileHandle = projFileHandle; } catch (_) {}
  try { rt.infoJson = infoJson; } catch (_) {}
  try { rt.infoBase = infoBase; } catch (_) {}
  try { rt.infoDirty = infoDirty; } catch (_) {}
  try { rt.EMPTY_V3 = EMPTY_V3; } catch (_) {}
  try { rt.libDirs = libDirs; } catch (_) {}
  try { rt._dragMedia = _dragMedia; } catch (_) {}
  try { rt._mediaGhostNd = _mediaGhostNd; } catch (_) {}
  try { rt._mediaGhostOv = _mediaGhostOv; } catch (_) {}
  try { rt._restoringLibs = _restoringLibs; } catch (_) {}
  try { rt.lineSrc = lineSrc; } catch (_) {}
  try { rt.AUDIO_EXTS = AUDIO_EXTS; } catch (_) {}
  try { rt.IMAGE_EXTS = IMAGE_EXTS; } catch (_) {}
  try { rt._libActiveCat = _libActiveCat; } catch (_) {}
  try { rt.LIB_CLIP_NOTES_ICO = LIB_CLIP_NOTES_ICO; } catch (_) {}
  try { rt.LIB_CLIP_LIGHT_ICO = LIB_CLIP_LIGHT_ICO; } catch (_) {}
  try { rt.ICO_N_MINI = ICO_N_MINI; } catch (_) {}
  try { rt.ICO_L_MINI = ICO_L_MINI; } catch (_) {}
  try { rt.LIB_ALL_ICO = LIB_ALL_ICO; } catch (_) {}
  try { rt.LIB_WAVE_ICO = LIB_WAVE_ICO; } catch (_) {}
  try { rt._ENC = _ENC; } catch (_) {}
  try { rt._RAWSKIP = _RAWSKIP; } catch (_) {}
  try { rt._CKEYS = _CKEYS; } catch (_) {}
  try { rt.njsCfg = njsCfg; } catch (_) {}
  try { rt._DIFF_RANK = _DIFF_RANK; } catch (_) {}
  try { rt._DIFF_NJS = _DIFF_NJS; } catch (_) {}
  try { rt.raycaster = raycaster; } catch (_) {}
  try { rt.pointer = pointer; } catch (_) {}
  try { rt.hoverBeat = hoverBeat; } catch (_) {}
  try { rt.placeMode = placeMode; } catch (_) {}
  try { rt.ghostCell = ghostCell; } catch (_) {}
  try { rt.ghostKey = ghostKey; } catch (_) {}
  try { rt.lockBeat = lockBeat; } catch (_) {}
  try { rt.floorPlane = floorPlane; } catch (_) {}
  try { rt._fv = _fv; } catch (_) {}
  try { rt.ghost = ghost; } catch (_) {}
  try { rt.ghostNoteMats = ghostNoteMats; } catch (_) {}
  try { rt.ghostEdgeGeo = ghostEdgeGeo; } catch (_) {}
  try { rt.ghostEdgeMat = ghostEdgeMat; } catch (_) {}
  try { rt.ghostArrowMat = ghostArrowMat; } catch (_) {}
  try { rt.ghostDotMat = ghostDotMat; } catch (_) {}
  try { rt.ghostBombMat = ghostBombMat; } catch (_) {}
  try { rt.wallGhost = wallGhost; } catch (_) {}
  try { rt.wallDimArrows = wallDimArrows; rt._dimAxes = _dimAxes; } catch (_) {}
  try { rt.wallDrag = wallDrag; } catch (_) {}
  try { rt.wallHoverCell = wallHoverCell; } catch (_) {}
  try { rt.wallDurLive = wallDurLive; } catch (_) {}
  try { rt.selrect = selrect; } catch (_) {}
  try { rt.box = box; } catch (_) {}
  try { rt.mainEl = mainEl; } catch (_) {}
  try { rt.lastRotTime = lastRotTime; } catch (_) {}
  try { rt.lastRotTarget = lastRotTarget; } catch (_) {}
  try { rt.gizmo = gizmo; } catch (_) {}
  try { rt.gizmoHandles = gizmoHandles; } catch (_) {}
  try { rt.chainGizmoHandles = chainGizmoHandles; } catch (_) {}
  try { rt.selArcs = selArcs; } catch (_) {}
  try { rt.selChains = selChains; } catch (_) {}
  try { rt.chainOverlay = chainOverlay; } catch (_) {}
  try { rt.gizmoCenter = gizmoCenter; } catch (_) {}
  try { rt.gizmoHalf = gizmoHalf; } catch (_) {}
  try { rt.gizmoValid = gizmoValid; } catch (_) {}
  try { rt.handleDrag = handleDrag; } catch (_) {}
  try { rt.gizmoMode = gizmoMode; } catch (_) {}
  try { rt.pieEl = pieEl; } catch (_) {}
  try { rt.pieOpen = pieOpen; } catch (_) {}
  try { rt.pieItems = pieItems; } catch (_) {}
  try { rt.pieDefs = pieDefs; } catch (_) {}
  try { rt.pieHot = pieHot; } catch (_) {}
  try { rt.pieKey = pieKey; } catch (_) {}
  try { rt.pieOnCommit = pieOnCommit; } catch (_) {}
  try { rt.lastMouse = lastMouse; } catch (_) {}
  try { rt.pieCX = pieCX; } catch (_) {}
  try { rt.pieCY = pieCY; } catch (_) {}
  try { rt.snapPieDefs = snapPieDefs; } catch (_) {}
  try { rt.clip3D = clip3D; } catch (_) {}
  try { rt.pasteFollow = pasteFollow; } catch (_) {}
  try { rt._inspCoverKey = _inspCoverKey; } catch (_) {}
  try { rt._chartInfoKey = _chartInfoKey; } catch (_) {}
  try { rt.INFO_NODE_DEFS = INFO_NODE_DEFS; } catch (_) {}
  try { rt.INFO_SRCS = INFO_SRCS; } catch (_) {}
  try { rt._coverHandles = _coverHandles; } catch (_) {}
  try { rt._coverB64 = _coverB64; } catch (_) {}
  try { rt._infoSnapT = _infoSnapT; } catch (_) {}
  try { rt._infoSnapSup = _infoSnapSup; } catch (_) {}
  try { rt._outHandles = _outHandles; } catch (_) {}
  try { rt._infoClip = _infoClip; } catch (_) {}
  try { rt.infoGraph = infoGraph; } catch (_) {}
  try { rt.infoWorldEl = infoWorldEl; } catch (_) {}
  try { rt.infoSvg = infoSvg; } catch (_) {}
  try { rt.infoPortSvg = infoPortSvg; } catch (_) {}
  try { rt.inspEl = inspEl; } catch (_) {}
  try { rt._inDrag = _inDrag; } catch (_) {}
  try { rt._inPan = _inPan; } catch (_) {}
  try { rt._inWire = _inWire; } catch (_) {}
  try { rt._inZTop = _inZTop; } catch (_) {}
  try { rt._inSel = _inSel; } catch (_) {}
  try { rt._inBand = _inBand; } catch (_) {}
  try { rt._bandEl = _bandEl; } catch (_) {}
  try { rt.pv4On = pv4On; } catch (_) {}
  try { rt._PV4 = _PV4; } catch (_) {}
  try { rt._pv4Hist = _pv4Hist; } catch (_) {}
  try { rt.PV_ENVS = PV_ENVS; } catch (_) {}
  try { rt._tickErrAt = _tickErrAt; } catch (_) {}
  try { rt._idbP = _idbP; } catch (_) {}
  try { rt.TB_ICONS = TB_ICONS; } catch (_) {}
  try { rt.DIR_LIST = DIR_LIST; } catch (_) {}
  try { rt.DIR_ICON_NAME = DIR_ICON_NAME; } catch (_) {}
  try { rt.ICON_V = ICON_V; } catch (_) {}
  try { rt._lastPlaying = _lastPlaying; } catch (_) {}
  try { rt._dfMenuFor = _dfMenuFor; } catch (_) {}
  try { rt.volCfg = volCfg; } catch (_) {}
  try { rt.uiScale = uiScale; } catch (_) {}
  try { rt.camRotSpeed = camRotSpeed; } catch (_) {}
  try { rt.camZoomSpeed = camZoomSpeed; } catch (_) {}
  try { rt.camPanSpeed = camPanSpeed; } catch (_) {}
  try { rt.pvCfg = pvCfg; } catch (_) {}
  try { rt.PV_BASE = PV_BASE; } catch (_) {}
  try { rt.langSel = langSel; } catch (_) {}
  try { rt.vmEl = vmEl; } catch (_) {}
  try { rt.vmg = vmg; } catch (_) {}
  try { rt.vmW = vmW; } catch (_) {}
  try { rt.vmH = vmH; } catch (_) {}
  try { rt.vmHold = vmHold; } catch (_) {}
  try { rt._bootReady = _bootReady; } catch (_) {}
  try { rt.perfFrames = perfFrames; } catch (_) {}
  try { rt.perfLast = perfLast; } catch (_) {}
  try { rt.laserBoostCols = laserBoostCols; } catch (_) {}
  try { rt.setNoteColStr = setNoteColStr; } catch (_) {}
  try { rt.rotStep = rotStep; } catch (_) {}
  try { rt.applyDpr = applyDpr; } catch (_) {}
  try { rt.tagHelper = tagHelper; } catch (_) {}
  try { rt.showErr = showErr; } catch (_) {}
  try { rt.showOk = showOk; } catch (_) {}
  try { rt.t = t; } catch (_) {}
  try { rt.tf = tf; } catch (_) {}
  try { rt.loadLang = loadLang; } catch (_) {}
  try { rt.setModeLabel = setModeLabel; } catch (_) {}
  try { rt.setPvMode = setPvMode; } catch (_) {}
  try { rt.setNodeMode = setNodeMode; } catch (_) {}
  try { rt.setNodeColMode = setNodeColMode; } catch (_) {}
  try { rt.renderModeKeys = renderModeKeys; } catch (_) {}
  try { rt.updateMainModeLabel = updateMainModeLabel; } catch (_) {}
  try { rt.renderMetaList = renderMetaList; } catch (_) {}
  try { rt.rotAround = rotAround; } catch (_) {}
  try { rt.numTex = numTex; } catch (_) {}
  try { rt.markNameTex = markNameTex; } catch (_) {}
  try { rt.tmNameTex = tmNameTex; } catch (_) {}
  try { rt.laneTex = laneTex; } catch (_) {}
  try { rt.chipKindOf = chipKindOf; } catch (_) {}
  try { rt.chipColorOf = chipColorOf; } catch (_) {}
  try { rt.chipNumOf = chipNumOf; } catch (_) {}
  try { rt.chipFootGeo = chipFootGeo; } catch (_) {}
  try { rt.chipRect = chipRect; } catch (_) {}
  try { rt.chipEdges = chipEdges; } catch (_) {}
  try { rt.numSprTex = numSprTex; } catch (_) {}
  try { rt.ensureChips = ensureChips; } catch (_) {}
  try { rt.laneKind = laneKind; } catch (_) {}
  try { rt.lightValue = lightValue; } catch (_) {}
  try { rt.lightDesc = lightDesc; } catch (_) {}
  try { rt.setLightMode = setLightMode; } catch (_) {}
  try { rt.refreshLightHover = refreshLightHover; } catch (_) {}
  try { rt.placeLight = placeLight; } catch (_) {}
  try { rt.openAutoLight = openAutoLight; } catch (_) {}
  try { rt.openCoverFit = openCoverFit; rt.connectedCoverFit = connectedCoverFit; } catch (_) {}
  try { rt.hoverLightEvent = hoverLightEvent; } catch (_) {}
  try { rt.applyLightMove = applyLightMove; } catch (_) {}
  try { rt.cancelLightMove = cancelLightMove; } catch (_) {}
  try { rt.deleteLightAt = deleteLightAt; } catch (_) {}
  try { rt.applyModeDim = applyModeDim; } catch (_) {}
  try { rt.setPvShowNotes = setPvShowNotes; } catch (_) {}
  try { rt.setPvShowLights = setPvShowLights; } catch (_) {}
  try { rt.setPvShowStruct = setPvShowStruct; } catch (_) {}
  try { rt.setPvShowAmbient = setPvShowAmbient; } catch (_) {}
  try { rt.buildWaveData = buildWaveData; } catch (_) {}
  try { rt.ovResize = ovResize; } catch (_) {}
  try { rt.phRect = phRect; } catch (_) {}
  try { rt.crispVLine = crispVLine; } catch (_) {}
  try { rt.tlEnd = tlEnd; } catch (_) {}
  try { rt.tlWindow = tlWindow; } catch (_) {}
  try { rt.tlWheel = tlWheel; } catch (_) {}
  try { rt.drawOverview = drawOverview; } catch (_) {}
  try { rt.addMarkerAt = addMarkerAt; } catch (_) {}
  try { rt.markerMenuTop = markerMenuTop; } catch (_) {}
  try { rt.msegs = msegs; } catch (_) {}
  try { rt.cutMusicAt = cutMusicAt; } catch (_) {}
  try { rt.mergeMusicSel = mergeMusicSel; } catch (_) {}
  try { rt.musicHit = musicHit; } catch (_) {}
  try { rt.musicEdgeAt = musicEdgeAt; } catch (_) {}
  try { rt.deleteMusic = deleteMusic; } catch (_) {}
  try { rt.createFullSongClip = createFullSongClip; } catch (_) {}
  try { rt.secAtPr = secAtPr; } catch (_) {}
  try { rt.ndResize = ndResize; } catch (_) {}
  try { rt.ndFromScreen = ndFromScreen; } catch (_) {}
  try { rt.ensureNodeIds = ensureNodeIds; } catch (_) {}
  try { rt.ensureLens = ensureLens; } catch (_) {}
  try { rt.ensureEdges = ensureEdges; } catch (_) {}
  try { rt.sigPath = sigPath; } catch (_) {}
  try { rt.sigConnected = sigConnected; } catch (_) {}
  try { rt.createExtra = createExtra; } catch (_) {}
  try { rt.applyInfoChain = applyInfoChain; } catch (_) {}
  try { rt.inNullRange = inNullRange; } catch (_) {}
  try { rt.timelineSections = timelineSections; } catch (_) {}
  try { rt.getSongOff = getSongOff; } catch (_) {}
  try { rt.hsv2rgb = hsv2rgb; } catch (_) {}
  try { rt.rgb2hsv = rgb2hsv; } catch (_) {}
  try { rt.ndColorEdit = ndColorEdit; } catch (_) {}
  try { rt.newDefaultGraph = newDefaultGraph; } catch (_) {}
  try { rt.loadCoverPreview = loadCoverPreview; } catch (_) {}
  try { rt.pickOutFolder = pickOutFolder; } catch (_) {}
  try { rt.ndInlineEdit = ndInlineEdit; } catch (_) {}
  try { rt.setBPMv = setBPMv; } catch (_) {}
  try { rt.estimateBPM = estimateBPM; } catch (_) {}
  try { rt.runBpmEstimate = runBpmEstimate; } catch (_) {}
  try { rt.ensureGraphIO = ensureGraphIO; } catch (_) {}
  try { rt.buildDefaultGraph = buildDefaultGraph; } catch (_) {}
  try { rt.openSongFile = openSongFile; } catch (_) {}
  try { rt.updateCoverThumb = updateCoverThumb; } catch (_) {}
  try { rt.laneDefN = laneDefN; } catch (_) {}
  try { rt.laneCount = laneCount; } catch (_) {}
  try { rt.secLk = secLk; } catch (_) {}
  try { rt.laneCountOf = laneCountOf; } catch (_) {}
  try { rt.rowOf = rowOf; } catch (_) {}
  try { rt.laneShiftAll = laneShiftAll; } catch (_) {}
  try { rt.laneHt = laneHt; } catch (_) {}
  try { rt.laneVP = laneVP; } catch (_) {}
  try { rt.laneTopOf = laneTopOf; } catch (_) {}
  try { rt.scrOf = scrOf; } catch (_) {}
  try { rt.setScr = setScr; } catch (_) {}
  try { rt.laneMaxScroll = laneMaxScroll; } catch (_) {}
  try { rt.laneAdd = laneAdd; } catch (_) {}
  try { rt.laneRemove = laneRemove; } catch (_) {}
  try { rt.setNoteLanes = setNoteLanes; } catch (_) {}
  try { rt.laneY = laneY; } catch (_) {}
  try { rt.laneAtY = laneAtY; } catch (_) {}
  try { rt.laneLabel = laneLabel; } catch (_) {}
  try { rt.hueOf = hueOf; } catch (_) {}
  try { rt.stripColOf = stripColOf; } catch (_) {}
  try { rt.pickStripCol = pickStripCol; } catch (_) {}
  try { rt.hexA = hexA; } catch (_) {}
  try { rt.lPPB = lPPB; } catch (_) {}
  try { rt.lBeatToX = lBeatToX; } catch (_) {}
  try { rt.lXToBeat = lXToBeat; } catch (_) {}
  try { rt.layerFit = layerFit; } catch (_) {}
  try { rt.drawNoteIco = drawNoteIco; } catch (_) {}
  try { rt.drawLightIco = drawLightIco; } catch (_) {}
  try { rt.roundRectND = roundRectND; } catch (_) {}
  try { rt.drawLayers = drawLayers; } catch (_) {}
  try { rt.laneOverlaps = laneOverlaps; } catch (_) {}
  try { rt.packLanes = packLanes; } catch (_) {}
  try { rt.clipAtLayer = clipAtLayer; } catch (_) {}
  try { rt.clipEdgeAt = clipEdgeAt; } catch (_) {}
  try { rt.compileLayersToFlat = compileLayersToFlat; } catch (_) {}
  try { rt.syncFlatToSections = syncFlatToSections; } catch (_) {}
  try { rt.flushFlatEdits = flushFlatEdits; } catch (_) {}
  try { rt.clipRef = clipRef; } catch (_) {}
  try { rt.splitSectionAt = splitSectionAt; } catch (_) {}
  try { rt.cutClipAtMarkers = cutClipAtMarkers; } catch (_) {}
  try { rt.mergeLayerSel = mergeLayerSel; } catch (_) {}
  try { rt.deleteLayerSel = deleteLayerSel; } catch (_) {}
  try { rt.shiftMusicSelBeat = shiftMusicSelBeat; } catch (_) {}
  try { rt.shiftSelLayersBeat = shiftSelLayersBeat; } catch (_) {}
  try { rt.toggleLaneState = toggleLaneState; } catch (_) {}
  try { rt.setEditOnly = setEditOnly; } catch (_) {}
  try { rt.toggleEditOnly = toggleEditOnly; } catch (_) {}
  try { rt.linkSelected = linkSelected; } catch (_) {}
  try { rt.linkUnlink = linkUnlink; } catch (_) {}
  try { rt.linkMakeParent = linkMakeParent; } catch (_) {}
  try { rt.linkJumpParent = linkJumpParent; } catch (_) {}
  try { rt.linkOtherDiffs = linkOtherDiffs; } catch (_) {}
  try { rt.linkSync = linkSync; } catch (_) {}
  try { rt.anaOpenClips = anaOpenClips; } catch (_) {}
  try { rt.anaMakeClips = anaMakeClips; } catch (_) {}
  try { rt.layerPasteFit = layerPasteFit; } catch (_) {}
  try { rt.startLayerPaste = startLayerPaste; } catch (_) {}
  try { rt.updateLayerPaste = updateLayerPaste; } catch (_) {}
  try { rt.commitLayerPaste = commitLayerPaste; } catch (_) {}
  try { rt.cancelLayerPaste = cancelLayerPaste; } catch (_) {}
  try { rt.syncLaneSb = syncLaneSb; } catch (_) {}
  try { rt.headBeat = headBeat; } catch (_) {}
  try { rt.mirrorNoteAngle = mirrorNoteAngle; } catch (_) {}
  try { rt.showMenu = showMenu; } catch (_) {}
  try { rt.hideMenu = hideMenu; } catch (_) {}
  try { rt.closeFloatUI = closeFloatUI; } catch (_) {}
  try { rt.exportReadiness = exportReadiness; } catch (_) {}
  try { rt.prResize = prResize; } catch (_) {}
  try { rt.drawPRoll = drawPRoll; } catch (_) {}
  try { rt.prSeekTo = prSeekTo; } catch (_) {}
  try { rt.makeTex = makeTex; } catch (_) {}
  try { rt.makeSpikyBomb = makeSpikyBomb; } catch (_) {}
  try { rt.sanitizeFolderName = sanitizeFolderName; } catch (_) {}
  try { rt.makeChainHeadGeo = makeChainHeadGeometry; } catch (_) {}
  try { rt.makeChainLinkGeo = makeChainLinkGeometry; } catch (_) {}
  try { rt.ensureSelPool = ensureSelPool; } catch (_) {}
  try { rt.ensureDupPool = ensureDupPool; } catch (_) {}
  try { rt.mat = mat; } catch (_) {}
  try { rt.scanDups = scanDups; } catch (_) {}
  try { rt.dupJumpItem = dupJumpItem; } catch (_) {}
  try { rt.cellPos = cellPos; } catch (_) {}
  try { rt.buildNote = buildNote; } catch (_) {}
  try { rt.buildBomb = buildBomb; } catch (_) {}
  try { rt.wallDims = wallDims; } catch (_) {}
  try { rt.buildWall = buildWall; } catch (_) {}
  try { rt.buildArc = buildArc; } catch (_) {}
  try { rt.buildChain = buildChain; } catch (_) {}
  try { rt.addObj = addObj; } catch (_) {}
  try { rt.removeObjMesh = removeObjMesh; } catch (_) {}
  try { rt.refreshMesh = refreshMesh; } catch (_) {}
  try { rt.updateChainOverlay = updateChainOverlay; } catch (_) {}
  try { rt.syncPos = syncPos; } catch (_) {}
  try { rt.arrOf = arrOf; } catch (_) {}
  try { rt.removeObj = removeObj; } catch (_) {}
  try { rt.rebuild = rebuild; } catch (_) {}
  try { rt.viewBeat = viewBeat; } catch (_) {}
  try { rt.seekEase = seekEase; } catch (_) {}
  try { rt.pushHist = pushHist; } catch (_) {}
  try { rt.dumpDomain = dumpDomain; } catch (_) {}
  try { rt.restoreDomain = restoreDomain; } catch (_) {}
  try { rt.snapshot = snapshot; } catch (_) {}
  try { rt.undo = undo; } catch (_) {}
  try { rt.redo = redo; } catch (_) {}
  try { rt.resetHistory = resetHistory; } catch (_) {}
  try { rt.selKey = selKey; } catch (_) {}
  try { rt.selWatch = selWatch; } catch (_) {}
  try { rt.refreshPal = refreshPal; } catch (_) {}
  try { rt.recolorLinkedSliders = recolorLinkedSliders; } catch (_) {}
  try { rt.setColor = setColor; } catch (_) {}
  try { rt.setLightBehav = setLightBehav; } catch (_) {}
  try { rt.setLightColor = setLightColor; } catch (_) {}
  try { rt.updateLightUI = updateLightUI; } catch (_) {}
  try { rt.setBrushType = setBrushType; } catch (_) {}
  try { rt.setSnap = setSnap; } catch (_) {}
  try { rt.aTime = aTime; } catch (_) {}
  try { rt.play = play; } catch (_) {}
  try { rt.stopS = stopS; } catch (_) {}
  try { rt.pause = pause; } catch (_) {}
  try { rt.applyShowKeys = applyShowKeys; } catch (_) {}
  try { rt.blip = blip; } catch (_) {}
  try { rt.metroNode = metroNode; } catch (_) {}
  try { rt.metroTick = metroTick; } catch (_) {}
  try { rt.stashCurrentDiff = stashCurrentDiff; } catch (_) {}
  try { rt.relinkDiffEdges = relinkDiffEdges; } catch (_) {}
  try { rt.resetDiffSections = resetDiffSections; } catch (_) {}
  try { rt.ensureDiffSelect = ensureDiffSelect; } catch (_) {}
  try { rt.initScratchDiff = initScratchDiff; } catch (_) {}
  try { rt.fillDiffSelectFromInfo = fillDiffSelectFromInfo; } catch (_) {}
  try { rt.loadLineDiff = loadLineDiff; } catch (_) {}
  try { rt.getSongFile = getSongFile; } catch (_) {}
  try { rt._sniffMime = _sniffMime; } catch (_) {}
  try { rt._rd32be = _rd32be; } catch (_) {}
  try { rt._parseFlacPic = _parseFlacPic; } catch (_) {}
  try { rt._id3Pic = _id3Pic; } catch (_) {}
  try { rt._flacPic = _flacPic; } catch (_) {}
  try { rt._oggPic = _oggPic; } catch (_) {}
  try { rt._mp4FindAtom = _mp4FindAtom; } catch (_) {}
  try { rt._mp4Pic = _mp4Pic; } catch (_) {}
  try { rt.extractArtwork = extractArtwork; } catch (_) {}
  try { rt.applyArtwork = applyArtwork; } catch (_) {}
  try { rt.extractArtworkBatch = extractArtworkBatch; } catch (_) {}
  try { rt.scanLibrary = scanLibrary; } catch (_) {}
  try { rt.scanAssetLibrary = scanAssetLibrary; } catch (_) {}
  try { rt.saveClipToAsset = saveClipToAsset; } catch (_) {}
  try { rt.renameAssetClip = renameAssetClip; } catch (_) {}
  try { rt.deleteAssetClip = deleteAssetClip; } catch (_) {}
  try { rt.saveLibDirs = saveLibDirs; } catch (_) {}
  try { rt.applyLibFilter = applyLibFilter; } catch (_) {}
  try { rt.updateLibCatSel = updateLibCatSel; } catch (_) {}
  try { rt.libMarkColors = libMarkColors; } catch (_) {}
  try { rt.renderLibMark = renderLibMark; } catch (_) {}
  try { rt.addLibItem = addLibItem; } catch (_) {}
  try { rt.libLabels = libLabels; } catch (_) {}
  try { rt.libDisp = libDisp; } catch (_) {}
  try { rt.setLibLabel = setLibLabel; } catch (_) {}
  try { rt.renderLibList = renderLibList; } catch (_) {}
  try { rt.loadNativeLibs = loadNativeLibs; } catch (_) {}
  try { rt.libRefreshExtra = libRefreshExtra; } catch (_) {}
  try { rt.libSetItemExtra = libSetItemExtra; } catch (_) {}
  try { rt.libRescan = libRescan; } catch (_) {}
  try { rt.libOpenFolder = libOpenFolder; } catch (_) {}
  try { rt.libSelectedRows = libSelectedRows; } catch (_) {}
  try { rt.libOnline = libOnline; } catch (_) {}
  try { rt.libSongNativePath = libSongNativePath; } catch (_) {}
  try { rt.ensureItemInfo = ensureItemInfo; } catch (_) {}
  try { rt.libView = libView; } catch (_) {}
  try { rt.libFilter = libFilter; } catch (_) {}
  try { rt.loadSongFromItem = loadSongFromItem; } catch (_) {}
  try { rt.dropInfoNodesFromItem = dropInfoNodesFromItem; } catch (_) {}
  try { rt.prepareMediaWave = prepareMediaWave; } catch (_) {}
  try { rt.prepareMediaFrag = prepareMediaFrag; } catch (_) {}
  try { rt.parseDiffFragment = parseDiffFragment; } catch (_) {}
  try { rt.fragFromContent = fragFromContent; } catch (_) {}
  try { rt.placeClipLine = placeClipLine; } catch (_) {}
  try { rt.addSongLine = addSongLine; } catch (_) {}
  try { rt.bulkLoadSongData = bulkLoadSongData; } catch (_) {}
  try { rt.reviewPanel = reviewPanel; } catch (_) {}
  try { rt.reviewJump = reviewJump; } catch (_) {}
  try { rt.firstFreeTrackIn = firstFreeTrackIn; } catch (_) {}
  try { rt.resetAllState = resetAllState; } catch (_) {}
  try { rt.applyProject = applyProject; } catch (_) {}
  try { rt.tryAutoLoadSongNative = tryAutoLoadSongNative; } catch (_) {}
  try { rt.restoreLineAssets = restoreLineAssets; } catch (_) {}
  try { rt.applyOpenedProject = applyOpenedProject; rt.sigRebase = sigRebase; } catch (_) {}
  try { rt.openProjectFile = openProjectFile; } catch (_) {}
  try { rt.loadDiff = loadDiff; } catch (_) {}
  try { rt.stat = stat; } catch (_) {}
  try { rt.buildDiffJsonFor = buildDiffJsonFor; } catch (_) {}
  try { rt._rawX = _rawX; } catch (_) {}
  try { rt.encArr = encArr; } catch (_) {}
  try { rt.decArr = decArr; } catch (_) {}
  try { rt.encSec = encSec; } catch (_) {}
  try { rt.decSec = decSec; } catch (_) {}
  try { rt._slimBase = _slimBase; } catch (_) {}
  try { rt.encDiff = encDiff; } catch (_) {}
  try { rt.decDiff = decDiff; } catch (_) {}
  try { rt.buildProjectText = buildProjectText; } catch (_) {}
  try { rt.saveProject = saveProject; } catch (_) {}
  try { rt.srcInfo = srcInfo; } catch (_) {}
  try { rt.njsOffExport = njsOffExport; } catch (_) {}
  try { rt.njsOffCur = njsOffCur; } catch (_) {}
  try { rt.setNjsCur = setNjsCur; } catch (_) {}
  try { rt.exportMap = exportMap; } catch (_) {}
  try { rt.setPtr = setPtr; } catch (_) {}
  try { rt.objUnder = objUnder; } catch (_) {}
  try { rt.refreshGhost = refreshGhost; } catch (_) {}
  try { rt.floorColBeat = floorColBeat; } catch (_) {}
  try { rt.wallSpan = wallSpan; } catch (_) {}
  try { rt.updateWallGhost = updateWallGhost; } catch (_) {}
  try { rt.selWalls = selWalls; } catch (_) {}
  try { rt.setPlaceMode = setPlaceMode; } catch (_) {}
  try { rt.setCamMode = setCamMode; } catch (_) {}
  try { rt.toggleCamMode = toggleCamMode; } catch (_) {}
  try { rt.getCamMode = ()=>camMode; } catch (_) {}
  try { rt.getPlaceMode = ()=>placeMode; rt.getSel = ()=>[...selection]; rt.getWallStage = ()=>wallStage&&wallStage.stage; } catch (_) {}
  try { rt._getVwB = ()=>vwB; rt.getCur = ()=>cur; rt.getHandleDrag = ()=>handleDrag; } catch (_) {}
  try { rt.flyPlaceCam = flyPlaceCam; } catch (_) {}
  try { rt.refreshHoverVisuals = refreshHoverVisuals; } catch (_) {}
  try { rt.mainPos = mainPos; } catch (_) {}
  try { rt.screenPosOf = screenPosOf; } catch (_) {}
  try { rt.clipSlotAt = clipSlotAt; } catch (_) {}
  try { rt.makeClipAt = makeClipAt; } catch (_) {}
  try { rt.clipTrackForBeat = clipTrackForBeat; } catch (_) {}
  try { rt.clipTrackPlan = clipTrackPlan; } catch (_) {}
  try { rt.placeTrackHist = placeTrackHist; } catch (_) {}
  try { rt.placeHistDone = placeHistDone; } catch (_) {}
  try { rt.placeAt = placeAt; } catch (_) {}
  try { rt.tlScrub = tlScrub; } catch (_) {}
  try { rt.updateGizmo = updateGizmo; } catch (_) {}
  try { rt.handleUsable = handleUsable; } catch (_) {}
  try { rt.axisParam = axisParam; } catch (_) {}
  try { rt.clipRangeAt = clipRangeAt; } catch (_) {}
  try { rt.startHandleDrag = startHandleDrag; } catch (_) {}
  try { rt.applyHandleDrag = applyHandleDrag; } catch (_) {}
  try { rt.endHandleDrag = endHandleDrag; } catch (_) {}
  try { rt.toggleSizeMode = toggleSizeMode; } catch (_) {}
  try { rt.movables = movables; } catch (_) {}
  try { rt.openPie = openPie; } catch (_) {}
  try { rt.closePie = closePie; } catch (_) {}
  try { rt.openPlaceModePie = openPlaceModePie; } catch (_) {}
  try { rt.commitPlaceModePie = commitPlaceModePie; } catch (_) {}
  try { rt.placeModePieDefs = placeModePieDefs; } catch (_) {}
  try { rt.setFollowGhost = setFollowGhost; } catch (_) {}
  try { rt.copySel3D = copySel3D; } catch (_) {}
  try { rt.pasteSel3D = pasteSel3D; } catch (_) {}
  try { rt.cutSel3D = cutSel3D; } catch (_) {}
  try { rt.pickArcPart = pickArcPart; } catch (_) {}
  try { rt.pickCurveEndpoint = pickCurveEndpoint; } catch (_) {}
  try { rt.tweakSelArcs = tweakSelArcs; } catch (_) {}
  try { rt.movables = movables; } catch (_) {}
  try { rt.handleUsable = handleUsable; } catch (_) {}
  try { rt.pasteTrackFor = pasteTrackFor; } catch (_) {}
  try { rt.createArcData = createArcData; } catch (_) {}
  try { rt.spawnArcsFromSelection = spawnArcsFromSelection; } catch (_) {}
  try { rt.tryCreateChainData = tryCreateChainData; } catch (_) {}
  try { rt.spawnChainFromSelection = spawnChainFromSelection; } catch (_) {}
  try { rt.createArc = createArc; } catch (_) {}
  try { rt.createChain = createChain; } catch (_) {}
  try { rt.timelineEndBeat = timelineEndBeat; } catch (_) {}
  try { rt.resize = resize; } catch (_) {}
  try { rt.refreshInspector = refreshInspector; } catch (_) {}
  try { rt.refreshChartInfo = refreshChartInfo; } catch (_) {}
  try { rt.defInfoData = defInfoData; } catch (_) {}
  try { rt.defaultInfoGraph = defaultInfoGraph; } catch (_) {}
  try { rt.sanitizeInfoGraph = sanitizeInfoGraph; } catch (_) {}
  try { rt.blobToDataURL = blobToDataURL; } catch (_) {}
  try { rt.dataURLToBlob = dataURLToBlob; } catch (_) {}
  try { rt.refreshCoverB64 = refreshCoverB64; } catch (_) {}
  try { rt.restoreCoversFromB64 = restoreCoversFromB64; } catch (_) {}
  try { rt.infoSnapshot = infoSnapshot; } catch (_) {}
  try { rt.infoSnapBurst = infoSnapBurst; } catch (_) {}
  try { rt.infoNodeT = infoNodeT; } catch (_) {}
  try { rt.connectedNodeId = connectedNodeId; } catch (_) {}
  try { rt.applyInfoGraph = applyInfoGraph; } catch (_) {}
  try { rt.setActiveOut = setActiveOut; } catch (_) {}
  try { rt.addOutNode = addOutNode; } catch (_) {}
  try { rt.deleteOutNode = deleteOutNode; } catch (_) {}
  try { rt.readinessHTML = readinessHTML; } catch (_) {}
  try { rt.renderOutCards = renderOutCards; } catch (_) {}
  try { rt.refreshOutCards = refreshOutCards; } catch (_) {}
  try { rt.srcCardHTML = srcCardHTML; } catch (_) {}
  try { rt.renderInfoCards = renderInfoCards; } catch (_) {}
  try { rt.refreshInfoCards = refreshInfoCards; } catch (_) {}
  try { rt.infoCamApply = infoCamApply; } catch (_) {}
  try { rt.infoCenterView = infoCenterView; } catch (_) {}
  try { rt.infoAutoCenter = infoAutoCenter; } catch (_) {}
  try { rt.infoNodeEls = infoNodeEls; } catch (_) {}
  try { rt.layoutInfoNodes = layoutInfoNodes; } catch (_) {}
  try { rt.infoPortOf = infoPortOf; } catch (_) {}
  try { rt.infoOutPortOf = infoOutPortOf; } catch (_) {}
  try { rt.drawInfoEdges = drawInfoEdges; } catch (_) {}
  try { rt.infoWorldXY = infoWorldXY; } catch (_) {}
  try { rt.infoSelApply = infoSelApply; } catch (_) {}
  try { rt.drawBand = drawBand; } catch (_) {}
  try { rt.addSrcNode = addSrcNode; } catch (_) {}
  try { rt.deleteSrcNode = deleteSrcNode; } catch (_) {}
  try { rt.laserSwSvg = laserSwSvg; } catch (_) {}
  try { rt.fmt = fmt; } catch (_) {}
  try { rt.setPv4Mode = setPv4Mode; } catch (_) {}
  try { rt.pv4EnvOf = pv4EnvOf; } catch (_) {}
  try { rt.pv4SyncEnv = pv4SyncEnv; } catch (_) {}
  try { rt.pv4NjsOf = pv4NjsOf; } catch (_) {}
  try { rt.pv4Push = pv4Push; } catch (_) {}
  try { rt.pvFinderVis = pvFinderVis; } catch (_) {}
  try { rt.pv4Frame = pv4Frame; } catch (_) {}
  try { rt.tick = tick; } catch (_) {}
  try { rt._tick = _tick; } catch (_) {}
  try { rt.idbDB = idbDB; } catch (_) {}
  try { rt.idbGet = idbGet; } catch (_) {}
  try { rt.idbSet = idbSet; } catch (_) {}
  try { rt.newProject = newProject; } catch (_) {}
  try { rt.saveProjectCopy = saveProjectCopy; } catch (_) {}
  try { rt.backups = backups; rt.savePlace = savePlace; rt.opDialogs = opDialogs; } catch (_) {}   // 起動の時だけ・書き出しの後だけに出る画面を、画面テスト・英語の点検から出す（開発用窓口）
  try { rt.closeFileMenu = closeFileMenu; } catch (_) {}
  try { rt.buildDirPanel = buildDirPanel; } catch (_) {}
  try { rt.updateDirBtn = updateDirBtn; } catch (_) {}
  try { rt.updateColorBtn = updateColorBtn; } catch (_) {}
  try { rt.updateModeButtons = updateModeButtons; } catch (_) {}
  try { rt.tbIcon = tbIcon; } catch (_) {}
  try { rt.jumpMarker = jumpMarker; } catch (_) {}
  try { rt.buildToolbar = buildToolbar; } catch (_) {}
  try { rt.syncPlayIcons = syncPlayIcons; } catch (_) {}
  try { rt.togglePanel = togglePanel; } catch (_) {}
  try { rt.diffColOf = diffColOf; } catch (_) {}
  try { rt.dispDiff = dispDiff; } catch (_) {}
  try { rt.diffOptOf = diffOptOf; } catch (_) {}
  try { rt.diffIsCurrent = diffIsCurrent; } catch (_) {}
  try { rt.diffCountsOf = diffCountsOf; } catch (_) {}
  try { rt.renderDiffBar = renderDiffBar; } catch (_) {}
  try { rt.openDiffMenu = openDiffMenu; } catch (_) {}
  try { rt.quickSetNode = quickSetNode; } catch (_) {}
  try { rt.syncSetQuick = syncSetQuick; } catch (_) {}
  try { rt.diffStoreOf = diffStoreOf; } catch (_) {}
  try { rt._diffApplyLive = _diffApplyLive; } catch (_) {}
  try { rt.diffCopy = diffCopy; } catch (_) {}
  try { rt.diffClear = diffClear; } catch (_) {}
  try { rt.switchDiffByIndex = switchDiffByIndex; } catch (_) {}
  try { rt.updateDiffLabel = updateDiffLabel; } catch (_) {}
  try { rt.paneOf = paneOf; } catch (_) {}
  try { rt.applyVolumes = applyVolumes; } catch (_) {}
  try { rt.setVolume = setVolume; } catch (_) {}
  try { rt.applyUiScale = applyUiScale; } catch (_) {}
  try { rt.wireSpd = wireSpd; } catch (_) {}
  try { rt.applyPvSettings = applyPvSettings; } catch (_) {}
  try { rt.wirePv = wirePv; } catch (_) {}
  try { rt.wireStepper = wireStepper; } catch (_) {}
  try { rt.refreshMusicHdr = refreshMusicHdr; } catch (_) {}
  try { rt.vmResize = vmResize; } catch (_) {}
  try { rt.drawMeter = drawMeter; } catch (_) {}
  try { rt.saveSplits = saveSplits; } catch (_) {}
  try { rt._bootReveal = _bootReveal; } catch (_) {}
  try { rt.makeSplit = makeSplit; } catch (_) {}

  installLightingEditor(rt);
  installNotesEditor(rt);
  installNlePanel(rt);
  installMediaPanel(rt);
  installInfoPanel(rt);
  installSaveSystem(rt);
  installExportSystem(rt);
  installHistorySystem(rt);
  installEditorScene(rt);
  installAudioEngine(rt);
  installPv4Bridge(rt);
  installPaneModes(rt);
  installChartSync(rt);
  installGraphLegacy(rt);
  installUiChrome(rt);
  installTickLoop(rt);
  installEditorRuntimeHelpers(rt);

  return rt;
}
