"""image.json 用の動作。画像（image）の部品と、ブラウザでページを開く ui.open_url の例。

- 画像の部品の「文字」に、画像のファイル名（レイアウトのファイルからの相対パス）を書く
- ui.set("pic", "images/moon.png") で画像を差し替え、ui.get("pic") で今のファイル名を読む
- 画像をクリックすると on_pic(ui) が呼ばれる
"""

PICTURES = {"images/sun.png": "太陽", "images/moon.png": "月"}


def startup(ui):
    show(ui, ui.get("pic"))


def show(ui, path):
    ui.set("pic", path)
    ui.set("info", f"いまの画像: {PICTURES[path]}（{path}）")


def on_sun(ui):
    show(ui, "images/sun.png")


def on_moon(ui):
    show(ui, "images/moon.png")


def on_pic(ui):  # 画像をクリックしたら、もう一方に切り替える
    show(ui, "images/moon.png" if ui.get("pic") == "images/sun.png" else "images/sun.png")


def on_docs(ui):
    if not ui.open_url("https://docs.python.org/ja/3/library/tkinter.html"):
        ui.alert("ブラウザを開けませんでした")
