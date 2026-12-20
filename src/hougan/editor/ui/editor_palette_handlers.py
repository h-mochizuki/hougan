"""editor_palette.json（左の欄: 置く部品の一覧。分類ごとのツリー）の動作。

選んだら、埋め込んだ側（editor_side.py の on_palette_box_select）に、項目の値を知らせる
（部品なら種類の名前、「選択・移動」なら ""、分類なら None）。
"""


def on_palette(ui):
    ui.emit("select", ui.tree("palette").selected_value)
