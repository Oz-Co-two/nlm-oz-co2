"""Check language packs (lang/<code>.json) for Non-Linear Mapper. 言語パックを確かめる道具（訳の Pull Request の自動の確かめ・
CONTRIBUTING.md・docs/開発メモ/メニューと表示言語.md「訳の Pull Request の受け付け」・2026-12-09。ANP の tools/i18n/packcheck.py と同じ見方）。

訳す人が読むので、出す字は英語（後ろに日本語を添える）。落ちた時はファイル・キー・理由を 1 行ずつ。終わりの値は通れば 0・落ちれば 1・使い方の誤りは 2。

  python tools/i18n/packcheck.py lang/ko.json [...]        新しい言語として確かめる（訳した割合 NEW_MIN% 以上）
  python tools/i18n/packcheck.py --update lang/ko.json     もうある言語の更新として確かめる（割合を問わない）
  python tools/i18n/packcheck.py --base <ref> lang/ko.json その ref に同じ名前のパックがあれば更新・無ければ新しい言語
  python tools/i18n/packcheck.py --changed <ref> [--base <ref>]
      その ref から HEAD までに変わったファイルが、訳の PR で変えてよい物（lang/<記号>.json・TRANSLATORS.md）だけかも見て、
      変わったパックを確かめる（GitHub Actions の .github/workflows/langpack.yml）。この時は、変わったファイルが HEAD の木で
      ふつうのファイル（mode 100644・100755）か（シンボリックリンク・サブモジュール・フォルダは中身を読まずに断る）・パックは作業フォルダでなく git の木から読む・
      TRANSLATORS.md は表の行を足す・直すだけか（表の外の行は 1 字も変えない・表の頭の 2 行・列の数・< と画像・行を消さない・
      同じ記号が 2 つ無い＝check_translators・ref に無ければ見ない）も見る。lang/ の下のほかの物（lang/history/ 等）は変えさせない
  --src <フォルダ>  元の文（lang/ja.json・lang/en.json）を読むリポジトリ（既定はこの道具のあるリポジトリ）

見る事: アプリがパックを読む決まり（この道具のあるリポジトリの langpack.py の check_name・parse・key_ok と値＝アプリと同じ答え）で
アプリが捨てる値は、ここでは落とす（通したパックは parse が 1 つも捨てない）。ほかに: 同じキーが 2 回・lang.name・lang.author・lang.for が無い
（en.json は lang.for 不要）・穴 {name} の集まりが元の文（日本語か英語）と違う・元の文に無い URL・lang.* の URL・新しい言語で NEW_MIN% 未満・
ja.json・template.*・大文字小文字だけ違う記号。アプリに無いキーは注意だけ（en.json では落とす・en.json は全部のキーが要る）。
標準の部品だけ（GitHub の実行環境で pip を使わない）。穴の決まりは tools/i18n/langcheck.py を使い回す。
"""
import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

if sys.platform == 'win32':
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding='utf-8')
        except Exception:   # noqa: BLE001
            pass


def _load(name, path):
    """名前を変えて読む（ほかの物とぶつけない・標準の部品だけ）"""
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LP = _load('nlm_packcheck_langpack', ROOT / 'langpack.py')      # アプリがパックを読む決まり（取り込む先の物）
LC = _load('nlm_packcheck_langcheck', HERE / 'langcheck.py')    # 穴の決まり

# 受け付けの決まり（CONTRIBUTING.md と同じ数・tests/unit_py/test_packcheck.py が文書の数と同じかを見張る）
NEW_MIN = 80                     # 新しい言語は画面の文の NEW_MIN% 以上を訳してから（もうある言語の更新は割合を問わない）
ALLOWED_FILES = ('TRANSLATORS.md',)   # lang/<記号>.json のほかに、訳の PR で変えてよいファイル
URL_RE = re.compile(r'(?:https?://|www\.)[^\s"\'<>()（）「」『』、。，,]+', re.I)
WHY = {   # langpack.parse の捨てる訳 → (英語, 日本語)
    'key': ('invalid key (use the keys of the template as they are, including keys written in Japanese; up to %d characters, no control characters)'
            % LP.MAX_KEY, 'キーの形が違う（ひな形のキーのまま・日本語のキーもそのまま）'),
    'type': ('the value must be a string ("...")', '値は文字列'),
    'lt': ('the character "<" cannot be used (the app drops such values); use ( ) or other brackets', '「<」は使えない（アプリが捨てる）'),
    'long': (f'the value is longer than {LP.MAX_VALUE} characters', f'値が {LP.MAX_VALUE} 字より長い'),
    'char': ('control characters (other than line breaks and tabs) cannot be used', '改行・タブ以外の制御文字は使えない'),
}


def show(s, n=60):
    """外から来た字を 1 行で安全に出す（改行・制御の字は \\n 等に＝GitHub Actions の記録の命令にならない）"""
    s = json.dumps(str(s)[:n], ensure_ascii=False)      # 制御の字は JSON が \n 等にする・ほかの言語の字は読めるまま
    return ''.join(c if c.isprintable() else '\\u%04x' % ord(c) for c in s)   # 行の区切り（U+2028 等）・見えない字も


def code_of(name):
    """'ko.json' → 'ko'（langpack.check_name と同じ）か None"""
    return LP.check_name(name)


def urls(s):
    return [u.rstrip('.,;:!?') for u in URL_RE.findall(s)]


class Result:
    def __init__(self, name):
        self.name = name
        self.errors = []      # (キー, 英語, 日本語)
        self.notes = []
        self.translated = 0
        self.total = 0
        self.mode = None

    def err(self, key, en, ja):
        self.errors.append((key, en, ja))

    @property
    def ok(self):
        return not self.errors


def check_pack(name, raw, ja, en, mode='new', known=()):
    """パック 1 つ → Result。name＝ファイルの名前・raw＝バイト列・ja／en＝元の文（キー → 文・空の値と予約のキーを除く）・
    mode＝'new'（新しい言語）・'update'（もうある言語）・'en' は名前で決まる・known＝もうある言語の記号（大文字小文字だけ違う物を断る）"""
    r = Result(name)
    code = code_of(name)
    if name.lower().startswith('template.'):
        r.err(None, 'this is a template file: translate it, then rename it to <code>.json (e.g. ko.json)',
              'ひな形のファイル（訳したら <記号>.json に名前を変える）')
        return r
    if code is None:
        r.err(None, 'the file name must be <code>.json, where <code> uses only A-Z a-z 0-9 - _ (up to 32 characters), e.g. ko.json, zh-Hant.json',
              'ファイルの名前は <記号>.json（記号は英数字と - _ の 32 字まで）')
        return r
    if code.lower() == 'ja':
        r.err(None, 'Japanese is the language the app is developed in, and lang/ja.json is made by the author: do not edit it '
                    '(report mistakes in the Japanese text as an Issue)',
              '日本語は開発の元の言語で、lang/ja.json は作者が作る（直さない・日本語の誤りは Issue へ）')
        return r
    same = [k for k in known if k.lower() == code.lower() and k != code]
    if same:
        r.err(None, f'a language with the code {show(same[0])} already exists (codes must not differ only in upper/lower case)',
              '大文字・小文字だけ違う記号の言語がもうある')
        return r
    r.mode = 'en' if code == 'en' else mode
    if len(raw) > LP.MAX_FILE:
        r.err(None, f'the file is larger than {LP.MAX_FILE // (1024 * 1024)} MB', f'ファイルが {LP.MAX_FILE // (1024 * 1024)}MB より大きい')
        return r
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        r.err(None, 'the file is not UTF-8 text', 'UTF-8 の文字でない')
        return r
    dup = []

    def pairs(items):
        seen = {}
        for k, v in items:
            if k in seen:
                dup.append(k)
            seen[k] = v
        return seen

    try:
        d = json.loads(text, object_pairs_hook=pairs)
    except RecursionError:
        r.err(None, 'not valid JSON (nested too deeply)', 'JSON として読めない（入れ子が深すぎる）')
        return r
    except ValueError as e:
        r.err(None, f'not valid JSON ({show(e, 120)})', 'JSON として読めない')
        return r
    if not isinstance(d, dict):
        r.err(None, 'the file must be one JSON object {"key": "text", ...}', '中身は 1 つの JSON のオブジェクト')
        return r
    for k in sorted(set(dup)):
        if not k.startswith(LP.NOTE):
            r.err(k, 'the same key appears more than once (only the last one would be used)', '同じキーが 2 回以上ある')
    pk = LP.parse(raw)                                 # アプリと同じ読み方（捨てる値は全部落とす）
    if pk['error']:
        r.err(None, f'the app cannot read this file ({pk["error"]})', 'アプリが読めない')
        return r
    for k, why in pk['problems']:
        en_, ja_ = WHY.get(why, (f'the app drops this value ({why})', 'アプリが捨てる'))
        r.err(k, en_, ja_)
    vals, meta = pk['values'], pk['meta']
    need = ('lang.name', 'lang.author') if r.mode == 'en' else LP.RESERVED
    for k in need:
        if not meta.get(k):
            r.err(k, {'lang.name': 'missing: the name of the language, written in that language (e.g. "한국어")',
                      'lang.author': 'missing: the translator name(s) shown in the app (e.g. "Alice, Bob"); put links in TRANSLATORS.md',
                      'lang.for': 'missing: the app version you translated for (e.g. "v2.3.0-oz")'}[k],
                  {'lang.name': '言語の名前が無い', 'lang.author': '作者が無い', 'lang.for': '合わせた版が無い'}[k])
    for k, v in meta.items():
        if urls(v):
            r.err(k, 'URLs cannot be used here (put your link in TRANSLATORS.md)', 'ここに URL は書けない（リンクは TRANSLATORS.md へ）')
    unknown = []
    for k, v in sorted(vals.items()):
        src = ja.get(k)
        if src is None:
            unknown.append(k)
            continue
        ref = en.get(k) or ''
        got = LC.holes(v)
        if got != LC.holes(src) and not (ref and got == LC.holes(ref)):
            want = LC.holes(src)
            miss = sorted(set(want) - set(got))
            extra = sorted(set(got) - set(want))
            part = []
            if miss:
                part.append('missing ' + ' '.join('{%s}' % h for h in miss))
            if extra:
                part.append('unknown ' + ' '.join('{%s}' % h for h in extra))
            r.err(k, 'placeholders differ from the original: ' + ', '.join(part) + ' (keep every {name} as it is)',
                  '穴 {name} が元の文と違う')
        low = (src + '\n' + ref).lower()
        for u in urls(v):
            if u.lower() not in low:
                r.err(k, f'a URL that is not in the original text: {show(u, 80)}', '元の文に無い URL')
    r.total = len(ja)
    r.translated = sum(1 for k in vals if k in ja)
    if unknown:
        if r.mode == 'en':
            r.err(None, f'{len(unknown)} key(s) not used by the app: ' + ', '.join(show(k) for k in unknown[:10]),
                  'アプリに無いキー（en.json では不可）')
        else:
            r.notes.append(f'note: {len(unknown)} key(s) not used by the app are ignored: ' + ', '.join(show(k) for k in unknown[:10])
                           + (' ...' if len(unknown) > 10 else '') + ' (アプリに無いキー・使われない)')
    if r.mode == 'en':
        miss = [k for k in sorted(ja) if k not in vals]
        if miss:
            r.err(None, f'{len(miss)} key(s) are not translated (lang/en.json needs every key): ' + ', '.join(show(k) for k in miss[:10]),
                  'en.json は全部のキーが要る')
    elif r.mode == 'new' and r.total and r.translated * 100 < NEW_MIN * r.total:
        r.err(None, f'a new language needs at least {NEW_MIN}% of the texts translated: now {r.translated}/{r.total} '
                    f'({r.translated * 100 // r.total}%)', f'新しい言語は {NEW_MIN}% 以上を訳してから')
    return r


# ---- git ----

def git(*args, cwd=None):
    p = subprocess.run(['git', '-c', 'core.quotepath=false', *args], capture_output=True, cwd=cwd)
    return p.returncode, p.stdout


def in_ref(ref, path, cwd=None):
    return git('cat-file', '-e', f'{ref}:{path}', cwd=cwd)[0] == 0


def codes_in(ref, cwd=None):
    rc, out = git('ls-tree', '--name-only', '-z', ref, '--', 'lang/', cwd=cwd)
    if rc:
        return []
    return [c for c in (code_of(Path(p.decode('utf-8', 'replace')).name) for p in out.split(b'\0') if p) if c]


def changed(ref, cwd=None):
    """ref から HEAD までに変わったファイル → [(状態, 場所)]（場所はリポジトリの頭から）"""
    rc, out = git('diff', '--name-status', '--no-renames', '-z', ref, 'HEAD', cwd=cwd)
    if rc:
        raise SystemExit(f'git diff {ref} HEAD failed (git の差分が取れない)')
    parts = [p.decode('utf-8', 'replace') for p in out.split(b'\0')]
    return [(parts[i], parts[i + 1]) for i in range(0, len(parts) - 1, 2) if parts[i]]


def allowed(path):
    """訳の PR で変えてよいファイルか（lang/<記号>.json・TRANSLATORS.md。lang/history/ 等 lang/ の下のほかの物は不可）"""
    if path in ALLOWED_FILES:
        return True
    p = path.split('/')
    return len(p) == 2 and p[0] == 'lang' and code_of(p[1]) is not None


REGULAR = ('100644', '100755')    # ふつうのファイル（git の blob）。120000＝シンボリックリンク・160000＝サブモジュール・040000＝フォルダは断る


def tree_entry(ref, path, cwd=None):
    """ref の木の中の path → (mode, 種類, sha) か None"""
    rc, out = git('--literal-pathspecs', 'ls-tree', '-z', ref, '--', path, cwd=cwd)
    if rc:
        return None
    for ent in out.split(b'\0'):
        meta, _, name = ent.partition(b'\t')
        if name.decode('utf-8', 'replace') == path:
            mode, typ, sha = meta.decode('ascii', 'replace').split()
            return mode, typ, sha
    return None


def blob(spec, cwd=None):
    """git の blob（'<sha>' か '<ref>:<場所>'）のバイト列か None"""
    rc, out = git('cat-file', 'blob', spec, cwd=cwd)
    return None if rc else out


# ---- TRANSLATORS.md（表の行を足す・直すだけ・持ち主は説明の文を読めない＝機械的に見る） ----

def _lines(text):
    lines = text.replace('\r\n', '\n').split('\n')     # 行の終わりの CRLF／LF の違いは見ない
    if lines and lines[-1] == '':
        lines.pop()                                    # 最後の改行の有る無しも
    return lines


def _cells(row):
    inner = row.strip()
    inner = inner[1:] if inner.startswith('|') else inner
    inner = inner[:-1] if inner.endswith('|') and not inner.endswith('\\|') else inner
    return [c.strip() for c in re.split(r'(?<!\\)\|', inner)]


def _shape(lines):
    """表の行（| で始まる行）の続きを 1 つの印にまとめた並び（表の外の行はそのまま）"""
    out = []
    for x in lines:
        if x.startswith('|'):
            if not out or out[-1] is not None:
                out.append(None)
        else:
            out.append(x)
    return out


def _code(row):
    c = _cells(row)
    return c[1].strip('`').strip() if len(c) > 1 else ''


def check_translators(old, new):
    """TRANSLATORS.md の直し（old＝取り込む先・new＝PR）→ [(英語, 日本語)]（空なら通る）"""
    errs = []
    a, b = _lines(old), _lines(new)
    sa, sb = _shape(a), _shape(b)
    if sa != sb:
        i = next((k for k, (x, y) in enumerate(zip(sa, sb)) if x != y), min(len(sa), len(sb)))
        near = sb[i] if i < len(sb) and sb[i] is not None else (sa[i] if i < len(sa) and sa[i] is not None else '')
        errs.append(('only table rows may be added or changed: keep the text outside the table exactly as it is'
                     + (f' (near {show(near, 80)})' if near else ''),
                     '変えてよいのは表の行だけ（表の外の文は 1 字も変えない）'))
        return errs
    ta = [x for x in a if x.startswith('|')]
    tb = [x for x in b if x.startswith('|')]
    if not ta:
        return errs
    if tb[:2] != ta[:2]:
        errs.append(('the first two lines of the table (the header and |---|) must stay as they are', '表の頭の 2 行（見出しと |---|）は変えない'))
        return errs
    cols = len(_cells(ta[0]))
    seen = {}
    for n, row in enumerate(tb[2:], 1):
        if len(_cells(row)) != cols:
            errs.append((f'table row {n} must have {cols} columns like the header: {show(row, 80)}', f'表の {n} 行目の列の数が見出しと違う'))
        if '<' in row:
            errs.append((f'table row {n}: the character "<" cannot be used: {show(row, 80)}', f'表の {n} 行目に「<」は使えない'))
        if '![' in row:
            errs.append((f'table row {n}: images cannot be used: {show(row, 80)}', f'表の {n} 行目に画像は使えない'))
        c = _code(row)
        if c and c in seen:
            errs.append((f'two rows for the same language code {show(c)}: add your name to the existing row instead',
                         '同じ記号の行が 2 つある（もうある行に名前を足す）'))
        seen.setdefault(c, n)
    gone = sorted({_code(r) for r in ta[2:]} - set(seen) - {''})
    if gone:
        errs.append(('rows must not be removed: ' + ', '.join(show(c) for c in gone), '行を消さない'))
    return errs


def read_src(src):
    """元の文 (日本語, 英語)。どちらも アプリの読み方（langpack.parse）の値＝空の値・予約のキー・注釈を除く"""
    def load(p):
        try:
            pk = LP.parse((Path(src) / 'lang' / p).read_bytes())
        except OSError:
            pk = {'error': 'unreadable'}
        if pk['error']:
            raise SystemExit(f'cannot read the original texts: lang/{p} (元の文が読めない)')
        return dict(pk['values'])
    return load('ja.json'), load('en.json')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Check Non-Linear Mapper language packs (lang/<code>.json). 言語パックを確かめる')
    ap.add_argument('files', nargs='*', help='language pack files (lang/<code>.json)')
    ap.add_argument('--base', metavar='REF', help='git ref: if it has the same pack, check it as an update (no minimum)')
    ap.add_argument('--update', action='store_true', help='check as an update of an existing language (no minimum)')
    ap.add_argument('--changed', metavar='REF', help='git ref: also check that only lang/<code>.json and TRANSLATORS.md changed since REF')
    ap.add_argument('--src', metavar='DIR', help='repository to read lang/ja.json and lang/en.json from (default: this tool\'s repository)')
    a = ap.parse_args(argv)
    ja, en = read_src(Path(a.src) if a.src else ROOT)
    fails = 0
    files = list(a.files)
    blobs = {}    # --changed で見つけたパック → HEAD の木の blob（作業フォルダのファイルでなく git の木から読む）
    if a.changed:
        ch = changed(a.changed)
        print(f'Changed files since {a.changed}: {len(ch)} (変わったファイル)')
        for st, p in ch:
            print(f'  {st} {show(p, 200)}')
            if st.startswith('D'):
                fails += 1
                print(f'FAIL {show(p, 200)}: deleting files is not accepted in a translation pull request (訳の PR でファイルを消さない)')
                continue
            if not allowed(p):
                fails += 1
                print(f'FAIL {show(p, 200)}: a translation pull request may change only lang/<code>.json and TRANSLATORS.md '
                      f'(see CONTRIBUTING.md) (訳の PR で変えてよいのは lang/<記号>.json と TRANSLATORS.md だけ)')
                continue
            ent = tree_entry('HEAD', p)
            if ent is None or ent[0] not in REGULAR or ent[1] != 'blob':
                fails += 1         # 中身は読まない（リンクの先・サブモジュールを読んで通さない）
                print(f'FAIL {show(p, 200)}: must be a regular file (not a symbolic link, submodule or folder) '
                      f'(ふつうのファイルにする・シンボリックリンク・サブモジュール・フォルダは不可)')
                continue
            if p in ALLOWED_FILES:
                old = blob(f'{a.changed}:{p}')
                if old is None:
                    print(f'     {show(p, 200)}: new file, the table check is skipped (取り込む先に無い＝表の確かめはしない)')
                    continue
                errs = check_translators(old.decode('utf-8', 'replace'), (blob(ent[2]) or b'').decode('utf-8', 'replace'))
                for e, j in errs:
                    print(f'FAIL {show(p, 200)}: {e} ({j})')
                fails += len(errs)
                if not errs:
                    print(f'OK  {show(p, 200)}: only table rows were added or changed (表の行だけを足した・直した)')
            elif p not in files:
                files.append(p)
                blobs[p] = ent[2]
    if not files and not a.changed:
        ap.print_usage()
        return 2
    known = codes_in(a.base) if a.base else []
    for f in files:
        path = Path(f)
        name = path.name
        try:
            raw = blob(blobs[f]) if f in blobs else path.read_bytes()
            if raw is None:
                raise OSError(f)
        except OSError:
            fails += 1
            print(f'FAIL {show(f, 200)}: cannot read the file (読めない)')
            continue
        mode = 'update' if a.update else 'new'
        if a.base:
            mode = 'update' if in_ref(a.base, f'lang/{name}') else 'new'
        r = check_pack(name, raw, ja, en, mode, known=known)
        label = {'new': 'new language', 'update': 'update', 'en': 'English'}.get(r.mode, '')
        for key, e, j in r.errors:
            print(f'FAIL {show(name, 80)}: ' + (f'{show(key)}: ' if key else '') + f'{e} ({j})')
        for n in r.notes:
            print(f'     {show(name, 80)}: {n}')
        pct = f' ({r.translated * 100 // r.total}%)' if r.total else ''
        print(f'{"OK  " if r.ok else "NG  "}{show(name, 80)} [{label}]: translated {r.translated}/{r.total}{pct}'
              + ('' if r.ok else f', {len(r.errors)} problem(s)'))
        fails += len(r.errors)
    if fails:
        print(f'\n{fails} problem(s). Fix them and push again; the check runs again automatically. '
              'Rules: CONTRIBUTING.md and docs/language-packs.en.md section 3. '
              f'（{fails} 個の問題・直して push すると自動でもう一度確かめる）')
        return 1
    print('\nAll checks passed. (全部通った)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
