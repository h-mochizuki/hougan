"""paint.json 用の動作。キャンバス（canvas）にマウスで絵を描く例。

- on_paper: キャンバスでマウスのボタンを押したとき（点を打つ。スタンプなら丸を置く）
- on_paper_drag: 押したまま動かしたとき（1 つ前の位置から今の位置まで線を引く）
- ui.canvas("paper") で描く窓口を取り出し、cv.line / cv.oval / cv.clear などで描く
"""

COLORS = {"黒": "black", "赤": "#d22", "青": "#1a5fb4", "緑": "#2a8a2a"}


def startup(ui):
    ui.set("width", 4)


def pen(ui):
    """今の (色, 太さ)"""
    return COLORS[ui.get("color")], ui.get("width")


def on_paper(ui):
    cv = ui.canvas("paper")
    x, y = cv.mouse
    color, width = pen(ui)
    r = width * 3 if ui.get("stamp") else width / 2  # スタンプは大きめの丸
    cv.oval(x - r, y - r, x + r, y + r, color=color, fill=color)


def on_paper_drag(ui):
    if ui.get("stamp"):
        return  # スタンプのときは、なぞっても線を引かない
    cv = ui.canvas("paper")
    color, width = pen(ui)
    cv.line(*cv.prev_mouse, *cv.mouse, color=color, width=width)


def on_clear(ui):
    if ui.confirm("全部消しますか？"):
        ui.canvas("paper").clear()
