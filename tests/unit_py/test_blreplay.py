"""REPLAY の窓の中身（replay-viewer/）: BL のリプレイアプリの写しが MANIFEST.json の指紋どおりか・写しの道具（tools/blreplay_fetch.py・
A-Frame の点検の道具（inspector）を付けない確かめ no_inspector）・伝言の受け手（replay-viewer/bridge.js）の名前。ブラウザは使わない（ズームの動きはスクラッチの確かめ・REPLAY の窓の e2e で見る）"""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unitpy_helpers as H

sys.path.insert(0, str(H.ROOT / 'tools'))
import blreplay_fetch as bf  # noqa: E402

VIEW = H.ROOT / 'replay-viewer'


def _check(dest=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = bf.check(dest)
    return rc, out.getvalue()


def test_copy_matches_manifest(t):
    '''写した BL のリプレイアプリが MANIFEST.json の指紋（SHA-256）どおりで、一覧に無いファイルも無い（git が行の終わりを変えていない）'''
    t.eq(bf.DEST, VIEW / 'blreplay', '写す先')
    rc, msg = _check()
    t.eq(rc, 0, '--check: ' + msg.strip())
    man = json.loads((bf.DEST / 'MANIFEST.json').read_text(encoding='utf-8'))
    t.ok(len(man['files']) > 300, f'ファイルの数 {len(man["files"])}')
    t.eq(man['patches'], [list(p) for p in bf.PATCHES], '写した時の直しが道具の PATCHES と同じ')
    t.ok((bf.DEST / 'SOURCE.md').is_file() and (bf.DEST / 'LICENSE.txt').is_file(), 'SOURCE.md・LICENSE.txt がある')
    t.ok((bf.DEST / 'fontawesome' / 'LICENSE.txt').is_file(), 'Font Awesome の LICENSE.txt がある')
    t.ok('replay-viewer/blreplay/** -text' in (H.ROOT / '.gitattributes').read_text(encoding='utf-8').splitlines(),
         '.gitattributes で行の終わりを変えない')


def test_patches_applied(t):
    '''直し（PATCHES）が写した物に当たっている＝CDN・サーバーの頭からの場所を読まない'''
    for pat, old, new in bf.PATCHES:
        files = sorted(bf.DEST.glob(pat))
        t.ok(files, f'{pat} がある')
        body = ''.join(f.read_text(encoding='utf-8') for f in files)
        t.ok(old not in body and body.count(new) >= 1, f'{pat}: {old} → {new}')
    html = (bf.DEST / 'index.html').read_text(encoding='utf-8')
    t.ok('use.fontawesome.com' not in html, 'index.html が Font Awesome の CDN を読まない')
    t.eq(html.count('</body>'), 1, 'viewer が bridge.js を足す </body> が 1 つ')


def test_check_detects_changes(t):
    '''--check は中身の違い・無いファイル・一覧に無いファイルを見つける'''
    tmp = Path(tempfile.mkdtemp(prefix='nlm_blr_'))
    try:
        (tmp / 'a').mkdir()
        files = {'index.html': b'<html></html>\n', 'a/b.js': b'x\r\n'}
        for p, b in files.items():
            (tmp / p).write_bytes(b)
        (tmp / 'SOURCE.md').write_text('手で書いた物', encoding='utf-8')
        man = {'files': {p: hashlib.sha256(b).hexdigest() for p, b in files.items()}}
        (tmp / 'MANIFEST.json').write_text(json.dumps(man), encoding='utf-8')
        t.eq(_check(tmp)[0], 0, '同じ（SOURCE.md・MANIFEST.json は数えない）')
        (tmp / 'a/b.js').write_bytes(b'x\n')
        t.eq(_check(tmp)[0], 1, '行の終わりが変わった')
        (tmp / 'a/b.js').write_bytes(b'x\r\n')
        (tmp / 'extra.js').write_bytes(b'1')
        rc, msg = _check(tmp)
        t.ok(rc == 1 and 'extra.js' in msg, '一覧に無いファイル: ' + msg.strip())
        (tmp / 'extra.js').unlink()
        (tmp / 'index.html').unlink()
        t.eq(_check(tmp)[0], 1, '無いファイル')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _stops(files):
    """no_inspector が止めるか（SystemExit）"""
    try:
        bf.no_inspector(files)
    except SystemExit:
        return True
    return False


INSP_ATTR = 'inspector="url: https://cdn.jsdelivr.net/gh/aframevr/aframe-inspector@master/dist/aframe-inspector.min.js"'


def test_no_inspector(t):
    '''2026-11-28（ANP と同じ直し）: BL のリプレイアプリの A-Frame の点検の道具（inspector）は付けない＝Ctrl+Alt+I・送り元を確かめない伝言
    INJECT_AFRAME_INSPECTOR で、版を固定していない CDN（jsdelivr の @master）からスクリプトを読ませない。直しは PATCHES（a-scene の属性を消す）・
    付く形が残っていれば写す道具と --check が止まる（no_inspector）'''
    html = (bf.DEST / 'index.html').read_text(encoding='utf-8')
    t.ok('aframe-inspector' not in html and '<a-scene' in html, '今の写しの index.html に inspector の属性が無い')
    js = {p.relative_to(bf.DEST).as_posix(): p.read_bytes() for p in bf.DEST.rglob('*.js')}
    t.ok(not _stops({'index.html': html.encode('utf-8'), **js}), '今の写しは no_inspector を通る')
    t.ok("// this.setAttribute('inspector', '');" in js['vendor/aframe-master.min.js'].decode('utf-8'),
         'この BL 版の A-Frame は a-scene に inspector を既定で付けない（既定の部品の行は書き消してある）')
    t.ok(INSP_ATTR in [p[1] for p in bf.PATCHES], 'PATCHES に inspector の属性を消す直しがある')

    # 属性のある元のページは直しで消える（ほかの属性は残る）
    src = ('<link href="https://use.fontawesome.com/releases/v6.4.0/css/all.css"><img src="/assets/img/firefoxautoplay.jpg">'
           f'<a-scene\n\t\t\thack\n\t\t\t{INSP_ATTR}\n\t\t\tiframe-url></a-scene>')
    files = {'index.html': src.encode('utf-8'), 'build/b.1.js': b'x("/assets/sounds/silence.mp3")'}
    bf.patch(files)
    t.ok(b'inspector' not in files['index.html'] and b'iframe-url' in files['index.html'] and b'hack' in files['index.html'],
         '直しで inspector の属性だけが消える')

    # 付く形なら止まる: 属性（値あり・値なし・ほかのタグ）・A-Frame や本体の .js の書き消していない setAttribute
    for name, bad in (('値のある属性', {'index.html': src.encode('utf-8')}),
                      ('値の無い属性（unpkg の既定の場所を読む）', {'index.html': b'<a-scene hack inspector></a-scene>'}),
                      ('ほかのタグの属性', {'index.html': b'<a-scene></a-scene><a-entity INSPECTOR="url: x"></a-entity>'}),
                      ('A-Frame が既定で付ける', {'index.html': b'<a-scene></a-scene>',
                                                 'vendor/aframe-master.min.js': b"        this.setAttribute('inspector', '');"}),
                      ('本体が付ける', {'index.html': b'<a-scene></a-scene>', 'build/build.2.js': b'a();e.setAttribute( "inspector" ,"url: x")'})):
        t.ok(_stops(bad), f'止まる: {name}')
    # 付かない形は通る: 書き消した行・メニューの文字・書き消したタグ・<script> の中の文字・写しの外（assets/）の .js
    t.ok(not _stops({'index.html': b'<a-scene></a-scene><div>Show inspector</div><!-- <a-scene inspector="url: x"> -->'
                                   b'<script>var s = "<a-scene inspector>";</script>',
                     'vendor/a.js': b"  // this.setAttribute('inspector', '');",
                     'assets/x.js': b"el.setAttribute('inspector', '')"}), '通る: 付かない形')

    # --check も止まる（指紋が合っていても）: 一時の写しに属性を戻す
    tmp = Path(tempfile.mkdtemp(prefix='nlm_blr_insp_'))
    try:
        (tmp / 'vendor').mkdir()
        files = {'index.html': f'<a-scene {INSP_ATTR}></a-scene>'.encode('utf-8'), 'vendor/aframe-master.min.js': b'// x\n'}
        for p, b in files.items():
            (tmp / p).write_bytes(b)
        man = {'files': {p: hashlib.sha256(b).hexdigest() for p, b in files.items()}}
        (tmp / 'MANIFEST.json').write_text(json.dumps(man), encoding='utf-8')
        rc, msg = _check(tmp)
        t.ok(rc == 1 and 'inspector' in msg, '--check: 属性があれば止まる: ' + msg.strip())
        files['index.html'] = b'<a-scene></a-scene>'
        (tmp / 'index.html').write_bytes(files['index.html'])
        man['files']['index.html'] = hashlib.sha256(files['index.html']).hexdigest()
        (tmp / 'MANIFEST.json').write_text(json.dumps(man), encoding='utf-8')
        t.eq(_check(tmp)[0], 0, '--check: 属性が無ければ通る')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_safe_rel(t):
    '''外から来た名前（公開ページ・GitHub の一覧）のうち、写しのフォルダの外へ出る形・使えない文字は書かない'''
    for p in ('index.html', 'build/build.1.js', 'assets/flags/not set.png', 'fontawesome/webfonts/fa-solid-900.woff2'):
        t.ok(bf.safe_rel(p), f'書いてよい: {p}')
    for p in ('..', '../x', 'a/../b', 'a/./b', '/abs', 'C:/x', 'a\\b', ' x', 'x.', 'a//b', '.hidden', ''):
        t.ok(not bf.safe_rel(p), f'書かない: {p!r}')


def test_bridge_messages(t):
    '''bridge.js は NLM の伝言の名前（nlm:'blr'）だけを使い、送る先のオリジンを決めて送る（'*' にしない）'''
    js = (VIEW / 'bridge.js').read_text(encoding='utf-8')
    t.ok("Object.assign({nlm: 'blr'}, m), PO)" in js, "送る伝言は nlm:'blr'・送る先は PO")
    t.ok("d.nlm !== 'blr'" in js, "受ける伝言は nlm:'blr' だけ")
    t.ok('anp' not in js.replace('ANP', ''), "ANP の名前（anp:'blr'）を使わない")
    t.ok("postMessage(" in js and ", '*')" not in js, "postMessage の送る先に '*' を使わない")
    t.ok('e.source !== window.parent || !ALLOW.includes(e.origin)' in js, '相手の窓とオリジンを確かめる')
    for ev in ("ev: 'hi'", "ev: 'ready'", "ev: 'time'", "ev: 'zoom'"):
        t.ok(ev in js, f'知らせ {ev}')
