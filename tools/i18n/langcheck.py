"""同梱の訳（lang/ja.json・lang/en.json）の確かめと、英語の見直しの仕掛け（2026-12-09・docs/開発メモ/メニューと表示言語.md「訳の確かめの道具」）。

NLM の lang/ja.json は手で書く日本語の土台（ANP のように道具がコードから作る物ではない）。m:・sk:・skk: のキーは日本語の文そのもの。
アプリがパックを読む決まりは langpack.py（parse・key_ok 等）を使い回す＝同梱の訳もアプリと同じ答えで確かめる。

落とす物（問題があれば終了コード 1・tests/rules の test_langcheck も落ちる）:
  - ja.json・en.json をアプリ（langpack.parse）が読めない・1 つでも捨てる（'<'・形の違うキー・文字列でない値・長すぎる値・制御文字）・同じキーが 2 回
  - ja.json と en.json のキーの集まりが違う（予約のキー lang.*・注釈 // は除く）・英語が空（日本語が出る）・en.json に lang.name・lang.author が無い
  - 穴 {name} の集まりが日本語と英語で違う（わざと違える物は HOLE_FREE に理由つきで書く）
  - m:・sk:・skk: のキーの日本語の値がキーの文と違う（このキーは文そのもの＝文を直す時はコードの文とキーを直す）
  - 英語の見直しが残っている: 英語を確かめた時の日本語の控え（lang/checked/en.json）と今の日本語が違うキー（新しいキーも）。
    --review で一覧・英語を確かめたら（直したら）--mark-checked で控えを今の日本語に
  - 公開した版の訳の表（lang/history/released.json）が足りない（tools/lang_history.py で作り直す。git が使えない所では見ない）
  - 訳の PR で入って同梱になったほかの言語（lang/<記号>.json）をアプリが読めない・捨てる（その言語の穴が古くなったのは注意だけ）
  - コードの t('キー', '既定の文')・HTML の data-i18n 系の既定の文が ja.json の文と違う（画面は ja.json の文＝既定の文は ja.json が読めない時だけ出る）・
    同じキーで違う既定の文・m:・sk:・skk: のキーのうち文がコードのどこにも無い物（使わなくなった訳）。2026-12-09 に 0 件へ片付けた＝戻らないように落とす
知らせるだけの物（注意）:
  - コードにあって ja.json に無いキー（落とすのは rules の test_lang_keys＝coverage_map.json の理由つきの例外があるため）

使い方（リポジトリの頭で・標準の部品だけ）:
  python tools/i18n/langcheck.py                     確かめる（問題・注意の一覧）
  python tools/i18n/langcheck.py --review            英語の見直しが要るキー（確かめた時の日本語・今の日本語・今の英語）
  python tools/i18n/langcheck.py --mark-checked [キー ...]   英語を確かめた＝控えを今の日本語に（キーを書かなければ英語のある全部）
  python tools/i18n/langcheck.py --defaults          既定の文が ja.json と違う所・同じキーで違う既定の文の一覧
  python tools/i18n/langcheck.py --unused            文がコードに見つからない m:・sk:・skk: のキーの一覧
"""
import argparse
import html.parser
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOLE_RE = re.compile(r'\{([A-Za-z0-9_]+)\}')      # 穴（editor-app.js の tf が {名前} を置き換える・早見表の {操作の id} も同じ形）
TEXT_KEYS = ('m:', 'sk:', 'skk:')                  # キーが日本語の文そのもの（stat()/showErr() のメッセージ・早見表の説明と操作）
# 英語でわざと穴を減らした文（理由）。日本語と英語の穴の集まりが違うのはこの表のキーだけ
HOLE_FREE = {
    'lib.rate.doneFail1': '1 曲だけの時の文＝英語は数（{total}・{n}）を言わない',
}
CHECKED = Path('lang') / 'checked' / 'en.json'    # 英語を確かめた時の日本語の控え（キー → 日本語の文）
JS_CALLS = ('t', 'tf', 'TL')                       # 訳を引く関数（TL は t の別名・api.t 等の「.t(」も数える）

if sys.platform == 'win32':
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding='utf-8')
        except Exception:   # noqa: BLE001
            pass


def langpack(root=ROOT):
    """root の langpack.py（パックを読む決まり＝アプリと同じ答え。名前を変えて読む＝ほかの物とぶつけない）"""
    spec = importlib.util.spec_from_file_location('nlm_langcheck_langpack_%d' % (abs(hash(str(root))) % 10 ** 8), Path(root) / 'langpack.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def holes(s):
    """文の穴の名前（並べた集まり）"""
    return sorted({m.group(1) for m in HOLE_RE.finditer(s or '')})


# ---- JS を字句に分ける（文字・注釈・正規表現・テンプレートを見分ける＝注釈の中の例を拾わない。ANP の tools/i18n/langcheck.py から） ----

PUNCT_BEFORE_REGEX = set('(,=:[!&|?{};+-*%~^<>') | {None}
KEYWORDS_BEFORE_REGEX = {'return', 'typeof', 'case', 'do', 'else', 'in', 'of', 'new', 'delete', 'void', 'throw', 'yield', 'await'}
ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v', '0': '\0'}


def _string(s, i, q):
    """s[i] が引用符 q → (値, 終わりの次)"""
    out, i = [], i + 1
    while i < len(s):
        c = s[i]
        if c == '\\':
            n = s[i + 1]
            if n == 'u':
                if s[i + 2] == '{':
                    j = s.index('}', i)
                    out.append(chr(int(s[i + 3:j], 16)))
                    i = j + 1
                else:
                    out.append(chr(int(s[i + 2:i + 6], 16)))
                    i += 6
                continue
            if n == 'x':
                out.append(chr(int(s[i + 2:i + 4], 16)))
                i += 4
                continue
            if n in '\r\n':   # 行の続き
                i += 2 + (n == '\r' and s[i + 2:i + 3] == '\n')
                continue
            out.append(ESCAPES.get(n, n))
            i += 2
            continue
        if c == q:
            return ''.join(out), i + 1
        if c == '\n':
            raise ValueError(f'閉じていない文字（{i}）')
        out.append(c)
        i += 1
    raise ValueError('閉じていない文字')


def tokens(s):
    """JS → [(種類, 値, 位置)]。種類: 'str'（文字・${} の無いテンプレート）・'tpl'（${} のあるテンプレート）・'id'・'p'（記号）"""
    out = []
    i, n = 0, len(s)
    prev = None

    def regex_ok():
        if prev is None:
            return True
        k, v = prev
        return (k == 'p' and v in PUNCT_BEFORE_REGEX and v not in (')', ']', '}')) or (k == 'id' and v in KEYWORDS_BEFORE_REGEX)

    def template(i):
        """s[i] == '`' → (値か None（${} がある）, 終わりの次)"""
        out_, i, dyn = [], i + 1, False
        while i < n:
            c = s[i]
            if c == '\\':
                v, _ = _string('"' + s[i:i + 2] + '"', 0, '"') if s[i + 1] not in 'ux\r\n' else (s[i:i + 2], 0)
                out_.append(v)
                i += 2
                continue
            if c == '`':
                return (None if dyn else ''.join(out_)), i + 1
            if c == '$' and s[i + 1:i + 2] == '{':
                dyn = True
                i = expr(i + 2)
                continue
            out_.append(c)
            i += 1
        raise ValueError('閉じていないテンプレート')

    def expr(i):
        """${ の中 → 対の } の次（中の字句も out に足す＝呼び出しも拾う）"""
        depth = 0
        while i < n:
            j, tok = step(i)
            if tok and tok[0] == 'p' and tok[1] == '{':
                depth += 1
            elif tok and tok[0] == 'p' and tok[1] == '}':
                if depth == 0:
                    return j
                depth -= 1
            i = j
        raise ValueError('閉じていない ${')

    def step(i):
        nonlocal prev
        c = s[i]
        if c in ' \t\r\n﻿':
            return i + 1, None
        if s.startswith('//', i):
            j = s.find('\n', i)
            return (n if j < 0 else j), None
        if s.startswith('/*', i):
            j = s.find('*/', i + 2)
            return (n if j < 0 else j + 2), None
        if c in '\'"':
            v, j = _string(s, i, c)
            tok = ('str', v, i)
        elif c == '`':
            v, j = template(i)
            tok = ('str', v, i) if v is not None else ('tpl', None, i)
        elif c == '/' and regex_ok():
            j, cls = i + 1, False
            while j < n:
                d = s[j]
                if d == '\\':
                    j += 2
                    continue
                if d == '[':
                    cls = True
                elif d == ']':
                    cls = False
                elif d == '/' and not cls:
                    break
                elif d == '\n':
                    raise ValueError(f'正規表現が読めない（{i}）')
                j += 1
            j += 1
            while j < n and (s[j].isalnum()):
                j += 1
            tok = ('p', 're', i)
        elif c.isalpha() or c in '_$':
            j = i
            while j < n and (s[j].isalnum() or s[j] in '_$'):
                j += 1
            tok = ('id', s[i:j], i)
        elif c.isdigit():
            j = i
            while j < n and (s[j].isalnum() or s[j] in '._'):
                j += 1
            tok = ('id', s[i:j], i)
        else:
            j = i + 1
            tok = ('p', c, i)
        out.append(tok)
        prev = (tok[0], tok[1])
        return j, tok

    while i < n:
        i, _ = step(i)
    return out


def js_calls(text):
    """JS の文字 → ([(キー, 既定の文か None, 行)], 文字の集まり)。キーを文字で書いた t・tf・TL（api.t 等も）だけ拾う。
    既定の文は文字で書いた時だけ（変数・足し算は None）。文字の集まりは m: 等の文がコードにあるかを見るのに使う"""
    line = lambda pos: text.count('\n', 0, pos) + 1   # noqa: E731
    toks = tokens(text)
    got, strs = [], set()
    for k, tok in enumerate(toks):
        if tok[0] == 'str':
            strs.add(tok[1])
        if tok[0] != 'id' or tok[1] not in JS_CALLS:
            continue
        if k + 1 >= len(toks) or toks[k + 1][:2] != ('p', '('):
            continue
        if k and toks[k - 1][0] == 'id' and toks[k - 1][1] in ('function', 'const', 'let', 'var'):
            continue
        a = toks[k + 2] if k + 2 < len(toks) else None
        c = toks[k + 3] if k + 3 < len(toks) else None
        if not (a and a[0] == 'str' and c and c[:2] == ('p', ',')):
            continue
        d = toks[k + 4] if k + 4 < len(toks) else None
        e = toks[k + 5] if k + 5 < len(toks) else None
        default = d[1] if d and d[0] == 'str' and e and e[0] == 'p' and e[1] in (',', ')') else None
        got.append((a[1], default, line(tok[2])))
    return got, strs


class _HtmlKeys(html.parser.HTMLParser):
    """editor.html の data-i18n（字）・data-i18n-t（title）・data-i18n-ph（placeholder）→ [(キー, 既定の文, 行)]"""
    VOID = {'br', 'input', 'img', 'meta', 'link', 'hr', 'wbr', 'source', 'area', 'col', 'embed', 'param', 'track'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.got, self.open = [], []    # open: [タグ, キー, [字], 行]

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        if 'data-i18n-t' in a:
            self.got.append((a['data-i18n-t'], a.get('title') or '', line))
        if 'data-i18n-ph' in a:
            self.got.append((a['data-i18n-ph'], a.get('placeholder') or '', line))
        if tag in self.VOID:
            return
        self.open.append([tag, a.get('data-i18n'), [], line])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID and self.open:
            self.handle_endtag(tag)

    def handle_data(self, data):
        for cur in self.open:
            if cur[1]:
                cur[2].append(data)

    def handle_endtag(self, tag):
        while self.open:
            t, key, text, line = self.open.pop()
            if key:
                self.got.append((key, ''.join(text), line))
            if t == tag:
                break


def _ws(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def scan_code(root=ROOT):
    """コード → ({キー: [(既定の文か None, 'ファイル:行')]}, コードの文字の集まり, [読めなかったファイル])。
    JS は js/ の下（js/vendor/ は除く）・HTML は editor.html。読めない JS（字句に分けられない）はそのファイルだけ飛ばす"""
    root = Path(root)
    uses, strs, bad = {}, set(), []
    for f in sorted((root / 'js').rglob('*.js')):
        if 'vendor' in f.relative_to(root).parts:
            continue
        rel = f.relative_to(root).as_posix()
        text = f.read_text(encoding='utf-8')
        try:
            got, s = js_calls(text)
        except (ValueError, IndexError) as e:
            bad.append(f'{rel}（{e}）')
            continue
        strs |= s
        for k, d, ln in got:
            uses.setdefault(k, []).append((d, f'{rel}:{ln}'))
    h = root / 'editor.html'
    if h.is_file():
        text = h.read_text(encoding='utf-8')
        p = _HtmlKeys()
        p.feed(text)
        p.close()
        for k, d, ln in p.got:
            uses.setdefault(k, []).append((_ws(d), f'editor.html:{ln}'))
            strs.add(_ws(d))
        strs.add(text)
    return uses, strs, bad


# ---- 同梱の訳を読む ----

def read_pack(root, name, lp):
    """lang/<name> → {'raw': {キー: 値}（読めた物そのまま）, 'pk': langpack.parse の答え, 'dups': [2 回あるキー], 'error': 読めない訳か None}"""
    p = Path(root) / 'lang' / name
    out = {'raw': {}, 'pk': None, 'dups': [], 'error': None}
    try:
        raw = p.read_bytes()
    except OSError:
        out['error'] = '無い・読めない'
        return out
    out['pk'] = lp.parse(raw)
    if out['pk']['error']:
        out['error'] = out['pk']['error']
        return out
    dups = []

    def pairs(items):
        seen = {}
        for k, v in items:
            if k in seen and not k.startswith(lp.NOTE):
                dups.append(k)
            seen[k] = v
        return seen

    d = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=pairs)
    out['raw'] = {k: v for k, v in d.items() if isinstance(k, str) and not k.startswith(lp.NOTE)}
    out['dups'] = sorted(set(dups))
    return out


def read_checked(root=ROOT):
    try:
        d = json.loads((Path(root) / CHECKED).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(d, dict) else {}


def _short(keys, n=8):
    keys = list(keys)
    return ', '.join(repr(k) if len(k) <= 50 else repr(k[:50] + '…') for k in keys[:n]) + (f' …ほか {len(keys) - n} 個' if len(keys) > n else '')


def review(root=ROOT):
    """英語の見直しが要るキー → [(キー, 確かめた時の日本語か None, 今の日本語)]（日本語が空のキー・予約のキーは見ない）"""
    lp = langpack(root)
    ja = read_pack(root, 'ja.json', lp)['raw']
    done = read_checked(root)
    return [(k, done.get(k), v) for k, v in sorted(ja.items())
            if k not in lp.RESERVED and isinstance(v, str) and v and done.get(k) != v]


def history_missing(root=ROOT):
    """公開した版の訳の表に無い文 [(版, ファイル, キー)]。git が使えない（タグが読めない）時は None"""
    sys.path.insert(0, str(Path(root) / 'tools'))
    try:
        import lang_history
    finally:
        sys.path.pop(0)
    try:
        refs = lang_history.released_refs(root)
    except (RuntimeError, OSError):
        return None
    if not refs:
        return None
    try:
        return lang_history.missing(root)
    except (RuntimeError, OSError, ValueError):
        return None


def check(root=ROOT, code=True, history=True, hole_free=None):
    """→ (問題 [文], 注意 [文])。code=False でコードを読まない（注意の一部を出さない）・history=False で公開した版の表を見ない・
    hole_free＝穴の違いを許すキー（既定は HOLE_FREE。作り物の訳で確かめる時に差し替える）"""
    hole_free = HOLE_FREE if hole_free is None else hole_free
    root = Path(root)
    lp = langpack(root)
    bad, notes = [], []
    packs = {n: read_pack(root, n + '.json', lp) for n in ('ja', 'en')}
    for n, p in packs.items():
        if p['error']:
            bad.append(f'lang/{n}.json をアプリが読めない（{p["error"]}）')
            continue
        probs = p['pk']['problems']
        if probs:
            bad.append(f'lang/{n}.json の訳をアプリが {len(probs)} 個捨てる（langpack.parse の決まり・'
                       + ', '.join(f'{k!r}＝{why}' for k, why in probs[:6]) + (' …' if len(probs) > 6 else '') + '）')
        if p['dups']:
            bad.append(f'lang/{n}.json に同じキーが 2 回: {_short(p["dups"])}')
    if any(p['error'] for p in packs.values()):
        return bad, notes
    ja = {k: v for k, v in packs['ja']['raw'].items() if k not in lp.RESERVED}
    en = {k: v for k, v in packs['en']['raw'].items() if k not in lp.RESERVED}
    meta = packs['en']['pk']['meta']
    for k in ('lang.name', 'lang.author'):
        if not meta.get(k):
            bad.append(f'lang/en.json に {k} が無い（訳の PR の確かめ tools/i18n/packcheck.py と同じ決まり）')
    only_ja, only_en = sorted(set(ja) - set(en)), sorted(set(en) - set(ja))
    if only_ja:
        bad.append(f'ja.json にだけあるキー {len(only_ja)} 個（en.json にも足す）: {_short(only_ja)}')
    if only_en:
        bad.append(f'en.json にだけあるキー {len(only_en)} 個（ja.json にも足すか、使わないなら消す）: {_short(only_en)}')
    empty = sorted(k for k in ja if isinstance(ja[k], str) and ja[k] and isinstance(en.get(k), str) and not en[k])
    if empty:
        bad.append(f'英語が空のキー {len(empty)} 個（英語の画面に日本語が出る）: {_short(empty)}')
    for k in sorted(set(ja) & set(en)):
        a, b = ja[k], en[k]
        if not (isinstance(a, str) and isinstance(b, str) and b):
            continue
        if holes(a) != holes(b) and k not in hole_free:
            bad.append(f'穴 {{name}} が日本語と英語で違う: {k!r}（日本語 {holes(a)}・英語 {holes(b)}。わざとなら langcheck.py の HOLE_FREE に理由を書く）')
    for k, why in hole_free.items():
        if k not in ja or k not in en or holes(ja[k]) == holes(en[k]):
            bad.append(f'langcheck.py の HOLE_FREE の {k!r} は、もう当てはまらない（表から消す）')
    for k, v in sorted(ja.items()):
        pre = next((p for p in TEXT_KEYS if k.startswith(p)), None)
        if pre and v and v != k[len(pre):]:
            bad.append(f'{pre} のキーの日本語の値がキーの文と違う: {k!r}（このキーは日本語の文そのもの。文を直す時はコードの文とキー（ja.json・en.json）を直す）')
    for f in sorted((root / 'lang').glob('*.json')):       # PR で入って同梱になったほかの言語（訳の中身は見ない）
        c = lp.check_name(f.name)
        if not c or c in ('ja', 'en'):
            continue
        o = read_pack(root, f.name, lp)
        if o['error'] or o['pk']['problems'] or o['dups']:
            bad.append(f'lang/{f.name} をアプリが読めない・捨てる・同じキーが 2 回（{o["error"] or len(o["pk"]["problems"]) or _short(o["dups"], 3)}）'
                       '＝python tools/i18n/packcheck.py --update lang/' + f.name)
            continue
        off = [k for k, v in o['pk']['values'].items() if isinstance(ja.get(k), str) and holes(v) not in (holes(ja[k]), holes(en.get(k) or ''))]
        if off:
            notes.append(f'lang/{f.name} の穴が今の元の文と違うキー {len(off)} 個（日本語・英語を直した後の古い訳＝訳す人の更新を待つ）: {_short(off, 3)}')
    rv = review(root)
    if rv:
        bad.append(f'英語の見直しが要るキー {len(rv)} 個（日本語が、英語を確かめた時と違う・新しいキー）: {_short(k for k, _, _ in rv)}。'
                   'python tools/i18n/langcheck.py --review で一覧 → 英語を確かめて（直して）→ --mark-checked <キー>')
    if history:
        miss = history_missing(root)
        if miss is None:
            notes.append('公開した版の訳の表（lang/history/released.json）は確かめていない（git のタグが読めない）')
        elif miss:
            bad.append(f'公開した版の訳のうち、lang/history/released.json に無い文 {len(miss)} 件（例 {miss[0][0]} {miss[0][1]} {miss[0][2]!r}）。'
                       '公開した文を同じキーのまま直した＝python tools/lang_history.py で表を作り直してコミットする')
    if code:
        uses, strs, unread = scan_code(root)
        for f in unread:
            notes.append(f'JS を字句に分けられず、このファイルの訳の呼び出しは見ていない: {f}')
        diff, multi, nokey = [], [], []
        for k, us in sorted(uses.items()):
            ds = sorted({d for d, _ in us if d is not None})
            if len(ds) > 1:
                multi.append(k)
            if k in ja and isinstance(ja[k], str) and any(_ws(d) != _ws(ja[k]) for d in ds):
                diff.append(k)
            if k not in ja:
                nokey.append(k)
        # 既定の文の違い・使っていない m: 等は 2026-12-09 に 0 件へ片付けた＝戻らないように落とす（利用者の決定・開発メモ「訳の確かめの道具」）
        if diff:
            bad.append(f'コードの既定の文が ja.json の文と違うキー {len(diff)} 個（画面は ja.json の文＝コードの既定の文を ja.json の文にそろえる・'
                       f'説明を足すなら ja.json・en.json も直す。--defaults で一覧）: {_short(diff, 5)}')
        if multi:
            bad.append(f'同じキーで違う既定の文 {len(multi)} 個（そろえるか、場面で文が違うならキーを分ける。--defaults で一覧）: {_short(multi, 5)}')
        if nokey:
            notes.append(f'コードにあって ja.json に無いキー {len(nokey)} 個（落とすのは rules の test_lang_keys）: {_short(nokey, 5)}')
        stale = unused(ja, strs)
        if stale:
            bad.append(f'文がコードに見つからない m:・sk:・skk: のキー {len(stale)} 個（使わなくなった訳＝ja.json・en.json・lang/checked/en.json から消す。'
                       f'知らせの文を直した時は en.json の m: キーも新しい文に。--unused で一覧）: {_short(stale, 3)}')
    return bad, notes


def unused(ja, strs):
    """m:・sk:・skk: のキーのうち、文（キーの頭を除いた所）がコードの文字（その一部も）のどこにも無い物"""
    blob = '\n'.join(strs)
    out = []
    for k in sorted(ja):
        pre = next((p for p in TEXT_KEYS if k.startswith(p)), None)
        if pre and k[len(pre):] not in blob:
            out.append(k)
    return out


def mark_checked(root=ROOT, keys=None):
    """英語を確かめた印（控えを今の日本語に）→ 印を付けた数。keys=None は英語のある全部。日本語に無いキーは控えから消す"""
    root = Path(root)
    lp = langpack(root)
    ja = read_pack(root, 'ja.json', lp)['raw']
    en = read_pack(root, 'en.json', lp)['raw']
    done = read_checked(root)
    targets = keys if keys else [k for k, v in ja.items() if k not in lp.RESERVED and isinstance(v, str) and v and en.get(k)]
    for k in targets:
        if k not in ja or k in lp.RESERVED:
            raise SystemExit(f'ja.json に無いキー: {k!r}')
        if not en.get(k):
            raise SystemExit(f'英語の無いキーは確かめられない: {k!r}')
        done[k] = ja[k]
    done = {k: v for k, v in sorted(done.items()) if k in ja and ja[k]}
    p = root / CHECKED
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(done, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    return len(targets)


def main(argv=None):
    ap = argparse.ArgumentParser(description='同梱の訳（lang/ja.json・lang/en.json）の確かめと英語の見直し（docs/開発メモ/メニューと表示言語.md）')
    ap.add_argument('--review', action='store_true', help='英語の見直しが要るキーの一覧')
    ap.add_argument('--mark-checked', nargs='*', metavar='KEY', help='英語を確かめた＝控えを今の日本語に（キーを書かなければ英語のある全部）')
    ap.add_argument('--defaults', action='store_true', help='コードの既定の文が ja.json と違う所の一覧')
    ap.add_argument('--unused', action='store_true', help='文がコードに見つからない m:・sk:・skk: のキーの一覧')
    ap.add_argument('--root', default=str(ROOT), help=argparse.SUPPRESS)   # テスト用
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.mark_checked is not None:
        n = mark_checked(root, a.mark_checked)
        print(f'英語を確かめた印を付けた: {n} 個（{CHECKED.as_posix()}）')
        return 0
    lp = langpack(root)
    if a.review:
        en = read_pack(root, 'en.json', lp)['raw']
        rv = review(root)
        for k, old, new in rv:
            print(f'{k!r}\n  確かめた時の日本語: {old!r}\n  今の日本語        : {new!r}\n  今の英語          : {en.get(k)!r}')
        print(f'見直しが要るキー {len(rv)} 個。英語を確かめて（直して）から --mark-checked <キー>。'
              '公開した版の英語・日本語を同じキーのまま直したら tools/lang_history.py も')
        return 0
    if a.defaults or a.unused:
        ja = read_pack(root, 'ja.json', lp)['raw']
        uses, strs, _ = scan_code(root)
        if a.defaults:
            for k, us in sorted(uses.items()):
                ds = sorted({d for d, _ in us if d is not None})
                if len(ds) > 1 or (k in ja and any(_ws(d) != _ws(ja[k]) for d in ds)):
                    print(f'{k!r}\n  ja.json: {ja.get(k)!r}')
                    for d, at in us:
                        if d is not None:
                            print(f'  {at}: {d!r}')
        if a.unused:
            for k in unused(ja, strs):
                print(repr(k))
        return 0
    bad, notes = check(root)
    for s in bad:
        print('NG', s)
    for s in notes:
        print('注意', s)
    if not bad:
        print('OK（ja.json・en.json はアプリの決まりで読めて、キー・穴・英語の見直し・公開した版の表がそろっている）')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
