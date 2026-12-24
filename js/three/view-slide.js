// 時間を動かした時に、3D ビューの絵を前の位置から短く滑らせる計算（DOM も THREE も使わない・2026-12-21）。
// 仕組み・選んだ値の理由は docs/開発メモ/NLEと編集.md「スクロールの滑り」。使うのは editor-app.js の stepTo（動かす）と _tick（毎フレーム）。
// 再生位置（cur）はすぐ新しい拍になる。ここが持つのは「絵がまだどれだけ手前か」（拍・0＝滑り終わり）だけ。

/** 滑り終わるまでの時間（ミリ秒）。動かした量によらず同じ */
export const SLIDE_MS = 130;
/** 滑らせる距離の上限（拍）。これより大きく動いた時は、新しい位置の手前（上限の内）から滑る */
export const SLIDE_MAX = 2;

// 減り方: 指数の形の先を少し切り、SLIDE_MS でちょうど 0 になる（(1+CUT)・e^(-RATE・p) − CUT）。初めが速く、すっと止まる。
// 時刻だけで決まるので、フレームの速さによらない。CUT を小さくすると初めが速く・終わりが長くなる
const CUT = 0.04, RATE = Math.log((1 + CUT) / CUT);
/** 動かしてから ms 後に残っている割合（1 → 0） */
export function slideLeft(ms) {
  const p = ms / SLIDE_MS;
  return p <= 0 ? 1 : p >= 1 ? 0 : (1 + CUT) * Math.exp(-RATE * p) - CUT;
}

/** 距離 d（拍・正負あり）を上限の内へ。1 拍単位で切る＝床の拍の線の並びがずれないので、続けて大きく動かしても線が途切れずに流れて見える */
export function slideClamp(d) {
  const over = Math.abs(d) - SLIDE_MAX;
  return over > 1e-9 ? d - Math.sign(d) * Math.ceil(over - 1e-9) : d;
}

/** 滑りの状態を 1 つ作る。left＝絵のヘッドの拍 − 再生位置の拍（進んだ直後は負・戻った直後は正） */
export function createSlide() {
  let left = 0, d0 = 0, t0 = 0, to = null;
  const S = {
    /** 再生位置が from → next に動いた（now＝ミリ秒）。まだ滑っている途中なら、その場から続ける（止まって始め直さない・逆向きなら逆へ流れる） */
    push(from, next, now) {
      if (from === next) return;
      left = S.at(from) + from - next;   // 次のフレームまで、絵は今の所のまま
      d0 = slideClamp(left); t0 = now; to = next;
    },
    /** 毎フレーム: cur＝今の再生位置。滑りの後でほかの操作が再生位置を動かしていれば、そこでやめる（絵はすぐ今の位置）→ left */
    step(cur, now) {
      if (left) left = (cur === to && d0 * slideLeft(now - t0)) || 0;   // || 0＝-0・false を 0 に
      return left;
    },
    stop() { left = 0; return 0; },
    /** 最後に描いた絵のずれ（再生位置が cur の時）。0＝滑っていない */
    at(cur) { return cur === to ? left : 0; },
    /** 今の滑りで、絵のヘッドが通る範囲の始まり（拍・終わりは再生位置） */
    start() { return to + d0; },
  };
  return S;
}
