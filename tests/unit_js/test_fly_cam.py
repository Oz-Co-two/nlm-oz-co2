"""js/input/fly-cam.js（右ボタンを押している間だけ飛ぶカメラの計算・覚えた視点の読み方）。x＝横（＋が画面の左）・y＝高さ・z＝奥。"""

HEAD = "const m = await import('/js/input/fly-cam.js'), S = (...k) => new Set(k), r = v => v && v.map(n => Math.round(n*1e6)/1e6 + 0);\n"


def _js(t, body):
    return t.ed.js("(async () => {" + HEAD + body + "})()")


def test_fly_math(t):
    '''向きと角度の行き来・右へ動かすと右を向く・縦は真上の手前で止まる・W/S＝見ている向き・A/D＝左右・Space/Ctrl＝真上真下・斜めでも速さは同じ'''
    t.fresh()
    t.eq(_js(t, "return [[0,0,1],[0.6,0,0.8],[0,-0.6,0.8]].map(d=>r(m.flyDir(m.flyAngles(d))))"), [[0, 0, 1], [0.6, 0, 0.8], [0, -0.6, 0.8]], "行き来")
    t.ok(_js(t, "return m.flyDir(m.flyTurn({yaw:0,pitch:0},100,0))[0]<0"), "マウスを右へ＝画面の右（−x）を向く")
    t.ok(_js(t, "return m.flyDir(m.flyTurn({yaw:0,pitch:0},0,100))[1]<0"), "マウスを下へ＝下を向く")
    t.eq(_js(t, "return [m.flyTurn({yaw:0,pitch:0},0,-99999).pitch,m.flyTurn({yaw:0,pitch:0},0,99999).pitch]"), [1.48, -1.48], "縦は止まる")
    t.eq(_js(t, "const A={yaw:0,pitch:0}; return [S('w'),S('s'),S('d'),S('a'),S('up'),S('down')].map(k=>r(m.flyMove(A,k,1)))"),
         [[0, 0, 9], [0, 0, -9], [-9, 0, 0], [9, 0, 0], [0, 9, 0], [0, -9, 0]], "1 秒に動く量")
    t.eq(_js(t, "const A={yaw:0,pitch:0}; return [S(),S('w','s'),S('a','d')].map(k=>m.flyMove(A,k,1))"), [None, None, None], "押していない・打ち消し")
    t.ok(_js(t, "return Math.abs(Math.hypot(...m.flyMove({yaw:1,pitch:-0.3},S('w','d','up'),0.5))-4.5)<1e-9"), "斜めでも速さは同じ")
    t.eq(_js(t, "return [m.flyDist([0,4,0],[0,-0.5,0.866]),m.flyDist([0,4,0],[0,0.5,0.866]),m.flyDist([0,18,0],[0,-0.1,0.99]),m.flyDist([0,0.3,0],[0,-0.9,0.4])].map(v=>Math.round(v*1e6)/1e6)"),
         [8, 10, 10, 10], "注視点までの距離（床・床が無い・遠い・近すぎ）")
    t.no_errors()


def test_cam_mem(t):
    '''覚えた視点の読み方: 8 個の並び・壊れた物・数でない物・大きすぎる値は無し'''
    t.fresh()
    t.eq(_js(t, "return [null,'x','{}','{\"s\":3}'].map(s=>m.parseCamMem(s).every(v=>v===null))"), [True] * 4, "読めない物は全部無し")
    t.eq(_js(t, "return m.parseCamMem(JSON.stringify({s:[null,{pos:[1,2,3],tgt:[4,5,6],x:1},{pos:[1,2],tgt:[4,5,6]},{pos:['1',2,3],tgt:[4,5,6]},{pos:[1e9,2,3],tgt:[4,5,6]}]}))"),
         [None, {"pos": [1, 2, 3], "tgt": [4, 5, 6]}, None, None, None, None, None, None], "正しい物だけ")
    t.no_errors()
