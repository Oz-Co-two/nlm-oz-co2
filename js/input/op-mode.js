// 操作のモード（環境設定の「操作モード」・2026-12-17・利用者の決定）: 'nlm'＝NLM オリジナルモード（初めの値）／'cm'＝ChroMapper モード。
// DOM を使わない（確かめは tests/unit_js/test_op_mode.py）。画面・保存への橋渡しは editor-app.js の opMode・setOpMode・opGet／opSet。
// 仕組みと理由は docs/開発メモ/ChroMapperモード.md。
//  - bsnm_opMode が無い＝まだ聞いていない（起動の時に聞く・動きは nlm）。config/settings.default.json には入れない（入れると「無い」にならない）
//  - 操作の設定のうち、モードで初めの値が違う物（PER_MODE）は、ChroMapper モードの時だけ末尾 Cm の別のキーに持つ＝切り替えて戻せば元どおり。
//    NLM 用のキーは前からの物のまま（前からの利用者の割り当て・設定は何も変わらない）。ほかの設定（音量・言語・床の線など）は両モード共通
export const OP_KEY = 'bsnm_opMode';
const PER_MODE = new Set(['keymap', 'autoFlip', 'zoomAt', 'snap', 'camMem']);

/** 保存の値 → モード（知らない値・無い＝nlm） */
export function normOpMode(v) { return v === 'cm' ? 'cm' : 'nlm'; }

/** 設定 name（bsnm_ の後ろ）を、そのモードで読み書きする localStorage のキー */
export function opStoreKey(name, mode) { return 'bsnm_' + name + (mode === 'cm' && PER_MODE.has(name) ? 'Cm' : ''); }

/** 一度も選んでいない（キーが無い）時の値。モードで変わる物はここだけで決める */
const DEFAULTS = {
  nlm: { beatLine: 'beat', zoomAt: 'mouse', autoFlip: true, wheel2d: 'view', slide: true },
  cm: { beatLine: 'beat', zoomAt: 'head', autoFlip: false, wheel2d: 'view', slide: true },
};
export function opDefault(name, mode) { return (DEFAULTS[mode] || DEFAULTS.nlm)[name]; }
