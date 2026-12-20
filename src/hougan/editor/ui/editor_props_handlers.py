"""editor_props.json（右の欄: 選択中の部品）の動作。

どれも editor_side.py の props_<名前>(エディタの ui) を直接呼ぶ（ui.emit は使わない）。
エディタの ui は editor_common.host でたどる（パーツを置いた画面に、受け取る関数は要らない）。
"""

from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def on_prop_id(ui):  # 入力欄で Enter を押したら、適用する
    editor_side.props_apply(host(ui))


def on_prop_text(ui):
    editor_side.props_apply(host(ui))


def on_prop_tip(ui):
    editor_side.props_apply(host(ui))


def on_prop_align(ui):  # 寄せ方を選んだら、すぐ変える
    editor_side.props_apply(host(ui))


def on_prop_x(ui):
    editor_side.props_apply(host(ui))


def on_prop_y(ui):
    editor_side.props_apply(host(ui))


def on_prop_w(ui):
    editor_side.props_apply(host(ui))


def on_prop_h(ui):
    editor_side.props_apply(host(ui))


def on_btn_apply(ui):
    editor_side.props_apply(host(ui))


def on_btn_delete(ui):
    editor_side.props_delete(host(ui))


def on_btn_duplicate(ui):
    editor_side.props_duplicate(host(ui))


def on_btn_write_handlers(ui):
    editor_side.props_write_handlers(host(ui))


def on_btn_edit_check(ui):
    editor_side.props_edit_check(host(ui))


def on_btn_widget_props(ui):
    editor_side.props_widget_props(host(ui))


def on_btn_custom_use(ui):
    editor_side.props_custom_use(host(ui))


def on_btn_look(ui):
    editor_side.props_look(host(ui))
