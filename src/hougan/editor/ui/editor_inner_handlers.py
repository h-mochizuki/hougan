"""editor_inner.json（右の欄: 中身（パネル／タブ））の動作。

どれも、埋め込んだ側（editor_handlers.py の on_inner_box_<名前>）に知らせるだけ。
"""


def on_inner_tab(ui):  # タブ番号を変えたら、そのタブの中の大きさを出す
    ui.emit("tab", int(ui.get("inner_tab")))


def on_inner_cols(ui):
    ui.emit("apply")


def on_inner_rows(ui):
    ui.emit("apply")


def on_btn_apply_inner(ui):
    ui.emit("apply")


def on_btn_enter_inner(ui):
    ui.emit("enter")
