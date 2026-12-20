"""editor_panel.json（右の欄: いま編集中のパネル）の動作。

どれも editor_side.py の panel_<名前>(エディタの ui) を直接呼ぶ（ui.emit は使わない）。
エディタの ui は editor_common.host でたどる（パーツを置いた画面に、受け取る関数は要らない）。
"""

from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def on_panel_cols(ui):
    editor_side.panel_apply(host(ui))


def on_panel_rows(ui):
    editor_side.panel_apply(host(ui))


def on_panel_grow_cols(ui):
    editor_side.panel_apply(host(ui))


def on_panel_grow_rows(ui):
    editor_side.panel_apply(host(ui))


def on_btn_apply_panel(ui):
    editor_side.panel_apply(host(ui))
