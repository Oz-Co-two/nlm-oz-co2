// 向きのキー（W/A/S/D）の同時押し → ノーツの向き（2026-12-17・ChroMapper モード）。DOM を使わない計算だけ（確かめは tests/unit_js/test_dir_keys.py）。
// 2 つ同時＝斜め。斜めから 1 つずつ離す時、指は同時には上がらない＝離してから GRACE_MS の間は斜めのまま。その間に全部離せば斜めで決まり、
// 1 つを押し続けていれば、その 1 つの向きになる。反対どうし（上と下）は打ち消し合う
export const GRACE_MS = 300;
/** 上下左右 → cutDirection（0↑ 1↓ 2← 3→ 4↖ 5↗ 6↙ 7↘） */
export const DIR_OF = { U: 0, D: 1, L: 2, R: 3, UL: 4, UR: 5, DL: 6, DR: 7 };

/** 押しているキーの集まり（U/D/L/R の Set）→ 向き。決まらない（無し・反対どうしだけ）は null */
export function dirOfHeld(held) {
  const v = held.has('U') === held.has('D') ? '' : held.has('U') ? 'U' : 'D';
  const h = held.has('L') === held.has('R') ? '' : held.has('L') ? 'L' : 'R';
  const d = DIR_OF[v + h]; return d == null ? null : d; }
const isDiag = d => d != null && d >= 4 && d <= 7;

export class DirKeys {
  constructor() { this.held = new Set(); this.dir = null; this.due = null; }
  /** 押した → 新しい向き（変えない時は null） */
  press(k) { this.held.add(k); this.due = null; this.dir = dirOfHeld(this.held); return this.dir; }
  /** 離した（時刻 now ms） → 新しい向き（今すぐは変えない時は null）。斜めから 1 つ離した時は、猶予の終わりを due に入れる */
  release(k, now) {
    if (!this.held.delete(k)) return null;
    if (!this.held.size) { this.due = null; this.dir = null; return null; }   // 全部離した＝最後の向きのまま
    const d = dirOfHeld(this.held);
    if (isDiag(this.dir) && !isDiag(d)) { if (this.due == null) this.due = now + GRACE_MS; return null; }
    this.dir = d; return d; }
  /** 毎フレーム: 猶予が過ぎてもまだ押しているキーがあれば、その向き。無ければ null */
  tick(now) {
    if (this.due == null || now < this.due) return null;
    this.due = null; this.dir = dirOfHeld(this.held); return this.dir; }
  clear() { this.held.clear(); this.dir = null; this.due = null; }
}
