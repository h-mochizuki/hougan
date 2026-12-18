"""editor_columns.json（右の欄: 表の列）の動作。

幅・寄せ方を書き換えたら、埋め込んだ側（editor_handlers.py の on_columns_box_edit）に知らせる。
"""


def on_columns_edit(ui):
    ui.emit("edit")
