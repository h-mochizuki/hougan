"""editor_palette.json（左の欄: 置く部品の一覧）の動作。

選んだら、埋め込んだ側（editor_handlers.py の on_palette_box_select）に何番目かを知らせる。
"""


def on_palette(ui):
    ui.emit("select", ui.selected_index("palette") or 0)
