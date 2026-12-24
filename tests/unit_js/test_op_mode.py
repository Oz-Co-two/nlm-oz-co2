"""js/input/op-mode.js・cm-keys.js（操作のモードの設定の形・ChroMapper モードの割り当ての表・分割の段）。"""

HEAD = "const o = await import('/js/input/op-mode.js'), k = await import('/js/input/cm-keys.js');\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_op_mode_store(t):
    '''モードの値（無い・知らない値＝NLM）と、モードごとに覚える設定のキー（NLM は前からのキーのまま・ChroMapper だけ末尾 Cm・ほかは共通）・初めの値'''
    t.fresh()
    t.eq(_js(t, "return [null,'','nlm','cm','CM','x'].map(o.normOpMode)"), ["nlm", "nlm", "nlm", "cm", "nlm", "nlm"], "モードの値")
    t.eq(_js(t, "return ['keymap','autoFlip','zoomAt','snap','camMem','beatLine','wheel2d','slide','vol','lang'].map(n=>[o.opStoreKey(n,'nlm'),o.opStoreKey(n,'cm')])"),
         [["bsnm_keymap", "bsnm_keymapCm"], ["bsnm_autoFlip", "bsnm_autoFlipCm"], ["bsnm_zoomAt", "bsnm_zoomAtCm"], ["bsnm_snap", "bsnm_snapCm"],
          ["bsnm_camMem", "bsnm_camMemCm"], ["bsnm_beatLine", "bsnm_beatLine"], ["bsnm_wheel2d", "bsnm_wheel2d"], ["bsnm_slide", "bsnm_slide"], ["bsnm_vol", "bsnm_vol"], ["bsnm_lang", "bsnm_lang"]], "設定のキー")
    t.eq(_js(t, "return ['beatLine','zoomAt','autoFlip','wheel2d','slide'].map(n=>[o.opDefault(n,'nlm'),o.opDefault(n,'cm')])"),
         [["beat", "beat"], ["mouse", "head"], [True, False], ["view", "view"], [True, True]], "初めの値（床の線・NLE のホイールの量・スクロールの滑りは両モード同じ）")
    t.no_errors()


def test_snap_steps(t):
    '''分割の段: 2 倍・半分（奇数・端では変えない）・1 つずつ・保存の文字の読み方'''
    t.fresh()
    t.eq(_js(t, "return [1,2,3,16,48,64].map(n=>[k.snapDouble(n,true),k.snapDouble(n,false)])"),
         [[2, 1], [4, 1], [6, 3], [32, 8], [48, 24], [64, 32]], "2 倍・半分")
    t.eq(_js(t, "return [1,4,16,64].map(n=>[k.snapStep(n,true),k.snapStep(n,false)])"), [[2, 1], [6, 3], [24, 12], [64, 48]], "1 つずつ")
    t.eq(_js(t, "return [null,'x','{\"a\":8,\"b\":3,\"i\":1}','{\"a\":7,\"b\":4,\"i\":0}','[]'].map(k.parseSnap)"),
         [{"a": 1, "b": 4, "i": 0}, {"a": 1, "b": 4, "i": 0}, {"a": 8, "b": 3, "i": 1}, {"a": 1, "b": 4, "i": 0}, {"a": 1, "b": 4, "i": 0}], "保存の文字")
    # どの段でも、拍は目盛り（1/48 拍）か 2 進で割り切れる値＝足し引きで最後の桁がずれない
    t.ok(_js(t, "return k.SNAP_NS.every(n=>48%n===0||(n&(n-1))===0)"), "段は 1/48 拍の目盛りか 2 のべき乗")
    t.no_errors()
