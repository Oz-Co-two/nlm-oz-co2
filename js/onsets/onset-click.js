// 打点の試聴（「打点を曲と合わせて聞く」・2026-12-13）。再生中に「使う打点」の位置で短いクリックを鳴らす。
// 今の通過音・メトロノームは毎フレームに「またいだか」を見て鳴らす＝最大 1 フレーム（約 16ms）遅れる。ここは AudioContext の時刻で先読みして
// start(when) で予約する＝曲の音（play() が start(when) で予約した音源）と同じ時計で鳴る。
//   鳴らす時刻 when ＝ ctxAt(その拍の曲頭からの秒)（editor-app.js の時計。再生速度を遅くしている時も同じ関数＝曲と同じだけ遅くなる。クリックの音そのものは伸ばさない）。
// 予約は LOOKAHEAD 秒先まで。再生位置を飛ばした・止めた・始め直した・再生速度を変えた（時計の startedAt・offset・rate が変わった）・使う打点が変わった時は、まだ鳴っていない予約を取り消して
// 今の位置から予約し直す。REPLAY とつないでいる間（rpLink）と打点モードの外（NLE・INFO。ノーツの通過音と混ざるため）は、
// 呼ぶ側が clock を null にする＝鳴らさない（再生したまま打点モードを離れたら次のフレームで取り消し、戻ったら今の位置から鳴らす）。
// 仕様は docs/開発メモ/打点.md「試聴」。
import { lowerBound } from './onset-data.js';

export const LOOKAHEAD = 0.3;   // 秒（実時間・毎フレーム呼ぶ・フレームが間引かれても途切れない長さ）
export const LATE = 0.03;       // これより遅れた打点は鳴らさない（再生を始めた拍ちょうどの打点は、少しの遅れなら今すぐ鳴らす）
const LOG_MAX = 400;            // 診断用に覚える予約の数

/**
 * D: actx・out（つなぐ先の AudioNode）・beats()（使う打点の拍の昇順の配列か null）・clock()（鳴らす時、時計の基準 {startedAt, offset, rate}・鳴らさない時 null）・
 *    songAt(AudioContext の時刻)→曲頭からの秒・ctxAt(曲頭からの秒)→AudioContext の時刻・
 *    timeOf(拍)→曲頭からの秒（beatToTimeTM）・beatOf(秒)→拍（timeToBeatTM）
 */
export function createOnsetClick(D) {
  const S = { key: null, beats: null, until: 0, pend: [], log: [], total: 0, cancels: 0 };

  function cancel() {
    if (S.pend.length) S.cancels++;
    const now = D.actx.currentTime;
    for (const p of S.pend) {
      if (p.when + 0.06 < now) continue;   // 鳴り終わった物
      try { p.g.gain.cancelScheduledValues(0); p.g.gain.value = 0; } catch (_) {}
      try { p.o.stop(); } catch (_) {}
      try { p.g.disconnect(); } catch (_) {}
    }
    S.pend = []; S.key = null; S.beats = null;
  }
  function sound(when, beat, t) {
    const a = D.actx, o = a.createOscillator(), g = a.createGain();
    o.type = 'triangle'; o.frequency.value = 2093;   // C7 の短い「チッ」（通過音 880Hz・メトロノーム 1760Hz の矩形波と聞き分けられる音）
    g.gain.setValueAtTime(0.0001, when); g.gain.exponentialRampToValueAtTime(0.9, when + 0.002); g.gain.exponentialRampToValueAtTime(0.001, when + 0.035);
    o.connect(g); g.connect(D.out); o.start(when); o.stop(when + 0.045);
    S.pend.push({ o, g, when });
    S.total++;
    S.log.push({ b: beat, when, t });
    if (S.log.length > LOG_MAX) S.log.splice(0, S.log.length - LOG_MAX);
  }
  /** 毎フレーム: 鳴らす間は LOOKAHEAD 秒先までの使う打点を予約する */
  function tick() {
    const c = D.clock(), bs = c ? D.beats() : null;
    if (!c || !bs || !bs.length) { if (S.pend.length || S.key) cancel(); return; }
    const now = D.actx.currentTime;
    if (S.pend.length > 64) S.pend = S.pend.filter(p => p.when + 0.06 >= now);   // 鳴り終わった物を外す
    const key = c.startedAt + '|' + c.offset + '|' + c.rate;
    if (key !== S.key || bs !== S.beats) {   // 始め直した・飛ばした・使う打点が変わった＝まだ鳴っていない予約を取り消して、今の位置から
      const keepFrom = S.key === key ? S.until : null;   // 使う打点だけが変わった時は、予約し直すのは今から（鳴り終わった物は鳴らし直さない）
      cancel(); S.key = key; S.beats = bs;
      S.until = keepFrom != null ? now : c.startedAt;   // 始めた直後は始めた時刻から（再生を始めた拍の打点も鳴らす）
    }
    const end = now + LOOKAHEAD;
    if (end <= S.until) return;
    const t0 = D.songAt(S.until);   // 曲頭からの秒（予約の済んだ所）
    let i = lowerBound(bs, D.beatOf(Math.max(0, t0)) - 1e-6);
    for (; i < bs.length; i++) {
      const b = bs[i], t = D.timeOf(b), when = D.ctxAt(t);
      if (when < S.until - 1e-9) continue;
      if (when >= end) break;
      if (when < now - LATE) continue;
      sound(Math.max(when, now), b, t);
    }
    S.until = end;
  }
  return {
    tick, cancel,
    /** 開発用の読み取り（tests）: 予約した数・まだ鳴っていない予約の数・最近の予約（拍・鳴らす時刻・曲頭からの秒）・取り消した回数 */
    dbg() {
      const now = D.actx.currentTime;
      return { total: S.total, pending: S.pend.filter(p => p.when >= now).length, cancels: S.cancels, key: S.key,
        log: S.log.map(x => ({ b: x.b, when: x.when, t: x.t })) };
    },
  };
}
