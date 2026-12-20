"""editor_props.json（右の欄: 選択中の部品）の動作。

どれも、埋め込んだ側（editor_handlers.py の on_props_<名前>）に知らせるだけ。
欄の値を読んで部品に決めるのは、埋め込んだ側がする。
"""


def on_prop_id(ui):  # 入力欄で Enter を押したら、適用する
    ui.emit("apply")


def on_prop_text(ui):
    ui.emit("apply")


def on_prop_tip(ui):
    ui.emit("apply")


def on_prop_align(ui):  # 寄せ方を選んだら、すぐ変える
    ui.emit("apply")


def on_prop_x(ui):
    ui.emit("apply")


def on_prop_y(ui):
    ui.emit("apply")


def on_prop_w(ui):
    ui.emit("apply")


def on_prop_h(ui):
    ui.emit("apply")


def on_btn_apply(ui):
    ui.emit("apply")


def on_btn_delete(ui):
    ui.emit("delete")


def on_btn_duplicate(ui):
    ui.emit("duplicate")


def on_btn_write_handlers(ui):
    ui.emit("write_handlers")


def on_btn_edit_check(ui):
    ui.emit("edit_check")


def on_btn_widget_props(ui):
    ui.emit("widget_props")


def on_btn_custom_use(ui):
    ui.emit("custom_use")
