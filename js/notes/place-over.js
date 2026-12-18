// 3D で、置く拍にもうある物（ノーツ・ボム）を左クリックした時に「上書きする」か「選ぶ」かの決まり（2026-12-17）。
// DOM・THREE を使わない計算だけ（確かめは tests/unit_js/test_place_over.py）。クリックの処理と置く予告（ゴースト）の両方が editor-app.js の placePlan から同じ物を使う。
// 仕組みと理由は docs/開発メモ/NLEと編集.md「同じ拍の同じマスの上書き」。

/** 物 o（ノーツ・ボム）と、ブラシ {c,d,type} で置く物の違い。ボムには色・向きが無い（種類だけ） */
export function brushDiff(o,brush){
  const type=o.kind!==brush.type, note=!type&&brush.type==='note';
  const c=note&&o.c!==brush.c, d=note&&o.d!==brush.d;
  return {type,c,d,any:type||c||d}; }

/** ブラシのうち手で変えた所＝控え base（アプリが決めた・最後に使った所）と違う所 */
export function brushHand(brush,base){
  const type=brush.type!==base.type, c=brush.c!==base.c, d=brush.d!==base.d;
  return {type,c,d,any:type||c||d}; }

/** 物 o を左クリックした時に起きる事: 'over'＝今のブラシで上書き・'select'＝選ぶ。
 *  beat=置く拍（違う拍の物は選ぶだけ）。always=いつも上書きするか（false＝手で変えたブラシの時だけ）。
 *  手で変えたブラシでも、違うのが向きだけで、その向きは手で決めていない（「置いたら向きを反転」が決めた向き・前のままの向き）時は選ぶ
 *  ＝F で色を戻しただけのブラシで、置いたばかりのノーツが逆向きに書き換わらない */
export function placeDecide(o,{brush,base,beat,always=false}){
  if(!o||(o.kind!=='note'&&o.kind!=='bomb')||(brush.type!=='note'&&brush.type!=='bomb')) return 'select';
  if(!(Math.abs(o.beat-beat)<1e-4)) return 'select';
  if(always) return 'over';
  const f=brushDiff(o,brush), hand=brushHand(brush,base);
  return hand.any&&(f.type||f.c||(f.d&&hand.d))?'over':'select'; }
