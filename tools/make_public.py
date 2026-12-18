"""公開版（GitHub に出す物）のコミットとタグを、手元の public ブランチに作る（2026-12-09。それまでは手で git commit-tree していた）。
開発の master は全部の開発の履歴、public は公開した版ごとに 1 コミットの積み重ね（GitHub の master には public を push する＝開発の履歴・
コミットの文は出ない）。手順の全体は docs/開発メモ/ビルドと配布.md「公開の手順」・tools/README.md「公開のコミットを作る（make_public.py）」。

  python tools/make_public.py [--body-file <ファイル>]   「<版> 公開」のコミットとタグ <版> を public に作る（中身は master の木そのまま）
  python tools/make_public.py --check                    作らずに、公開の検査と GitHub の取り込み忘れの確かめだけ
  --keep-dev <場所>   GitHub でマージされた変更と違っていても、開発の master の物で公開するファイル（取り込んだ上でわざと違えた物）
  --source <枝>       master の代わりに、この枝の木から作る（master に、まだ公開しない大きな作業が入っている時に、公開版を元にした枝から先に出す・2026-12-17）

- 中身は master（--source の時はその枝）の木（公開から外す物は無い＝git が管理している物は全部が公開される）。作業中のフォルダ・ブランチ・index には触らない。
- 公開の検査（tools/public_check.py）を master に流し、止める当たりがあれば止まる。
- 版は js/constants.js の APP_VERSION。CHANGELOG.md・CHANGELOG.en.md の先頭の版と違えば止まる（--check は見ない）。
  public の先頭が同じ版の「公開」のコミットなら、作り直す（まだ push していない時だけ使うこと）。
- コミットの文は「<版> 公開」と、--body-file の中身（あれば・UTF-8）。作者・コミッタ・タグを付けた人は GitHub の noreply のアドレス。
- push はしない（GitHub への公開は利用者の指示を得てから）。最後に送るコマンドを出す。
- GitHub の上で訳の Pull Request をマージすると、GitHub の master（手元では git fetch github の後の github/master）が手元の public より
  先に進む（CONTRIBUTING.md）。その時は: ① 進んだ分で変わったファイルが、これから作る公開版の中身（＝開発の master）に入っているかを見て、
  入っていなければ止まる（取り込み忘れで訳を消さない・取り込んだ後に直した所は 3 方向の git merge-file で見る・わざと違えるファイルは --keep-dev）
  ② 新しい版のコミットの親を github/master にする（push が先へ進むだけになる）。github/master が public と食い違っている（どちらの先祖でもない）・
  もう GitHub に出した版を作り直そうとした時は止まる。git fetch github をしていない時の動きは前と同じ。ネットワークには触らない（fetch は人がする）。
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.platform == 'win32':
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding='utf-8')
        except Exception:   # noqa: BLE001
            pass

ROOT = Path(__file__).resolve().parents[1]
BRANCH = 'public'
SOURCE = 'master'
UPSTREAM = 'refs/remotes/github/master'   # GitHub の master（git fetch github で手元に来る）
AUTHOR = ('Oz-Co-two', '332386196+Oz-Co-two@users.noreply.github.com')
NO_WIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class PublicError(Exception):
    pass


def git(repo, *args, env=None, input=None):
    p = subprocess.run(['git', '-C', str(repo), '-c', 'core.quotepath=false', *args], capture_output=True, text=True, encoding='utf-8',
                       env={**os.environ, **(env or {})}, input=input, creationflags=NO_WIN)
    if p.returncode != 0:
        raise PublicError('git %s: %s' % (' '.join(args[:3]), (p.stderr or p.stdout).strip()))
    return p.stdout.strip()


def ref(repo, name):
    """ref のコミット（無ければ None）"""
    p = subprocess.run(['git', '-C', str(repo), 'rev-parse', '--verify', '--quiet', name + '^{commit}'], capture_output=True, text=True,
                       encoding='utf-8', creationflags=NO_WIN)
    return p.stdout.strip() or None


def is_ancestor(repo, a, b):
    """a が b の先祖か（同じも含む）"""
    return subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', a, b], capture_output=True, creationflags=NO_WIN).returncode == 0


def _blob(repo, rev, path):
    """rev（コミットか tree）の中のファイルの blob（無ければ None）"""
    p = subprocess.run(['git', '-C', str(repo), 'rev-parse', '--verify', '--quiet', f'{rev}:{path}'], capture_output=True, text=True,
                       encoding='utf-8', creationflags=NO_WIN)
    return p.stdout.strip() or None


def _contains(repo, base_b, ours_b, theirs_b):
    """ours（これから作る公開版）が theirs（GitHub）の変更を含んでいるか。同じなら含む・違えば 3 方向に合わせて ours のままなら含む
    （取り込んだ後に開発の側で別の所を直したのはよい）"""
    if ours_b == theirs_b:
        return True
    if ours_b is None or theirs_b is None:
        return False
    with tempfile.TemporaryDirectory() as td:
        files = [Path(td) / n for n in ('ours', 'base', 'theirs')]
        for f, b in zip(files, (ours_b, base_b, theirs_b)):
            f.write_bytes(subprocess.run(['git', '-C', str(repo), 'cat-file', 'blob', b], capture_output=True, check=True,
                                         creationflags=NO_WIN).stdout if b else b'')
        p = subprocess.run(['git', 'merge-file', '-p', *map(str, files)], capture_output=True, creationflags=NO_WIN)
        return p.returncode == 0 and p.stdout == files[0].read_bytes()


def github_missing(repo, base, up, tree):
    """base から up（GitHub の master）までに変わったファイルのうち、tree（これから作る公開版）が含んでいない物 → [場所]"""
    p = subprocess.run(['git', '-C', str(repo), '-c', 'core.quotepath=false', 'diff', '--name-only', '--no-renames', '-z', base, up],
                       capture_output=True, check=True, creationflags=NO_WIN)
    paths = [s.decode('utf-8') for s in p.stdout.split(b'\0') if s]
    return [n for n in paths if not _contains(repo, _blob(repo, base, n), _blob(repo, tree, n), _blob(repo, up, n))]


def _onto_github(repo, version, tree, old, parent, up, keep_dev=(), check_only=False, source=SOURCE):
    """GitHub の master（up）が手元の public（old）より先に進んでいる時（訳の PR をマージした後）の新しい版の親＝up。
    食い違っている・この版をもう出している・GitHub の変更が公開版に入っていない（取り込み忘れ）時は止まる"""
    if not check_only and parent != old and is_ancestor(repo, old, up):
        raise PublicError(f'{version} はもう GitHub に出しています（{UPSTREAM} に入っている）。js/constants.js の APP_VERSION を上げてから作ってください')
    if parent is None or not is_ancestor(repo, parent, up):
        raise PublicError(f'GitHub の master（{UPSTREAM} {up[:7]}）が手元の {BRANCH}（{old[:7]}）と食い違っています（どちらの先祖でもない）。'
                          f'GitHub の履歴と手元の {BRANCH} を確かめてください')
    miss = [n for n in github_missing(repo, parent, up, tree) if n not in keep_dev]
    if miss:
        short = UPSTREAM.split('/', 2)[-1]
        raise PublicError(f'GitHub でマージされた変更が、開発の {source} に入っていません（このまま作ると GitHub の中身が消えます）:\n  '
                          + '\n  '.join(miss)
                          + f'\n開発の {source} に取り込んでから作ってください（例 git checkout {short} -- <場所> → テスト → コミット・'
                            'tools/README.md「訳の PR を取り込む手順」）。取り込んだ上でわざと違えている物は --keep-dev <場所>')
    return up


def public_check(repo, rev=SOURCE):
    """公開の検査（tools/public_check.py）を rev に流す。止める当たりがあれば PublicError（一覧つき）"""
    sys.path.insert(0, str(ROOT / 'tools'))
    try:
        import public_check as pc
    finally:
        sys.path.pop(0)
    try:
        res = pc.run(repo=repo, mode='head', rev=rev)
    except pc.UsageError as e:
        raise PublicError(f'公開の検査ができません: {e}')
    if res.rc != 0:
        raise PublicError(pc.report(res).rstrip() + f'\n公開の検査で止める当たりがあります（{len(res.stops)} 件・tools/README.md「公開の検査」）')
    return res


def make(repo, version, check_only=False, keep_dev=(), upstream=UPSTREAM, body='', check=public_check, source=SOURCE):
    """public に「<版> 公開」のコミットとタグを作る → (コミット, 作ったか)。check＝公開の検査（None で見ない＝テスト用）・
    source＝中身を取る枝（--source）。
    GitHub の master（upstream・手元にあれば）が public より先に進んでいれば、取り込み忘れを確かめてから、その上に作る"""
    if not ref(repo, source):
        raise PublicError(f'{source} がありません')
    tree = git(repo, 'rev-parse', source + '^{tree}')
    if check:
        check(repo, source)
    msg = f'{version} 公開'
    old = ref(repo, BRANCH)
    parent = old
    if old and git(repo, 'log', '-1', '--format=%s', old) == msg:   # まだ push していない同じ版を作り直す
        parent = ref(repo, old + '^')
    up = ref(repo, upstream) if old else None
    if up and up != old and not is_ancestor(repo, up, old):          # GitHub が先に進んでいる（か食い違っている）時だけ
        parent = _onto_github(repo, version, tree, old, parent, up, keep_dev, check_only, source)
    if check_only:
        return None, False
    if parent and git(repo, 'rev-parse', parent + '^{tree}') == tree:
        raise PublicError(f'公開版の中身が前の公開（{BRANCH}）と同じです。版を上げてから作ってください')
    env = {'GIT_AUTHOR_NAME': AUTHOR[0], 'GIT_AUTHOR_EMAIL': AUTHOR[1], 'GIT_COMMITTER_NAME': AUTHOR[0], 'GIT_COMMITTER_EMAIL': AUTHOR[1]}
    text = msg + ('\n\n' + body.strip() if body and body.strip() else '') + '\n'
    new = git(repo, 'commit-tree', tree, *(['-p', parent] if parent else []), '-F', '-', env=env, input=text)
    git(repo, 'update-ref', 'refs/heads/' + BRANCH, new, *([old] if old else []))
    if ref(repo, 'refs/tags/' + version):
        git(repo, 'tag', '-d', version)
    git(repo, 'tag', '-a', version, new, '-m', version, env=env)
    return new, True


def changelog_head(repo, name):
    """CHANGELOG の先頭の「## v〇.〇.〇-oz」の版（無ければ None）"""
    try:
        text = (Path(repo) / name).read_text(encoding='utf-8')
    except OSError:
        return None
    m = re.search(r'^## (v\d+\.\d+\.\d+-oz)\s*$', text, re.M)
    return m.group(1) if m else None


def main(argv=None):
    ap = argparse.ArgumentParser(description='公開版のコミットとタグを public に作る（tools/README.md「公開のコミットを作る（make_public.py）」）')
    ap.add_argument('--check', action='store_true', help='作らずに公開の検査と GitHub の取り込み忘れの確かめだけ')
    ap.add_argument('--keep-dev', action='append', default=[], metavar='PATH',
                    help='GitHub でマージされた変更と違っていても、開発の master の物で公開するファイル（取り込んだ上でわざと違えた物）')
    ap.add_argument('--source', default=SOURCE, metavar='BRANCH', help=f'{SOURCE} の代わりに、この枝の中身から作る（{SOURCE} にまだ公開しない作業が入っている時）')
    ap.add_argument('--body-file', metavar='FILE', help='コミットの文の 2 行目から（公開の中身の説明・UTF-8）')
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    import app_update
    ver = app_update.read_app_version(str(ROOT))
    if not app_update.vtuple(ver):
        print(f'APP_VERSION（{ver!r}）が v〇.〇.〇-oz の形ではありません', file=sys.stderr)
        return 1
    if a.source != SOURCE and ref(ROOT, a.source) != ref(ROOT, 'HEAD'):   # 版・変更履歴は作業フォルダの物を読む＝その枝を開いているフォルダで流す
        print(f'止めました: --source {a.source} は、その枝を開いている作業フォルダで流してください（今の HEAD と違います）', file=sys.stderr)
        return 1
    body = ''
    if a.body_file:
        try:
            body = Path(a.body_file).read_text(encoding='utf-8-sig')
        except OSError as e:
            print(f'--body-file が読めません: {e}', file=sys.stderr)
            return 1
    if not a.check:
        for name in ('CHANGELOG.md', 'CHANGELOG.en.md'):
            head = changelog_head(ROOT, name)
            if head != ver:
                print(f'止めました: {name} の先頭の版（{head}）が APP_VERSION（{ver}）と違います', file=sys.stderr)
                return 1
    try:
        new, made = make(ROOT, ver, check_only=a.check, keep_dev=tuple(a.keep_dev), body=body, source=a.source)
    except PublicError as e:
        print('止めました: ' + str(e), file=sys.stderr)
        return 1
    if not made:
        up, old = ref(ROOT, UPSTREAM), ref(ROOT, BRANCH)
        gh = ('github/master は手元に無い（git fetch github をしていない）' if not up
              else f'GitHub の master（{up[:7]}）は手元の {BRANCH} と同じか後ろ' if old and is_ancestor(ROOT, up, old)
              else f'先に進んだ GitHub の master（{up[:7]}）の変更は {a.source} に取り込み済み')
        print(f'検査は通りました（{a.source} の中身に公開の検査の止める当たりは無い・{gh}）')
        return 0
    print(f'{BRANCH} に「{ver} 公開」（{new[:7]}）とタグ {ver} を作りました（親 {git(ROOT, "rev-parse", "--short", new + "^")}）。')
    print('（GitHub で訳の Pull Request をマージした後は、先に git fetch github をしてから作ると、github/master の上に作り、'
          '取り込み忘れも確かめます＝tools/README.md「訳の PR を取り込む手順」）')
    print('GitHub に出す時（利用者の指示を得てから）:')
    print(f'  git push github {BRANCH}:master && git push github {ver}')
    print(f'  git push origin {BRANCH} {ver}   （開発用のリモートにも残す）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
