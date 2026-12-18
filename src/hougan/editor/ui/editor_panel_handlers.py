"""editor_panel.json（右の欄: いま編集中のパネル）の動作。

どれも、埋め込んだ側（editor_handlers.py の on_panel_box_apply）に知らせるだけ。
"""


def on_panel_cols(ui):
    ui.emit("apply")


def on_panel_rows(ui):
    ui.emit("apply")


def on_panel_grow_cols(ui):
    ui.emit("apply")


def on_panel_grow_rows(ui):
    ui.emit("apply")


def on_btn_apply_panel(ui):
    ui.emit("apply")
