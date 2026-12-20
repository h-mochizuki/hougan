"""editor_inner.json（右の欄: 中身（パネル／タブ））の動作。

どれも editor_side.py の inner_<名前>(エディタの ui) を直接呼ぶ（ui.emit は使わない）。
エディタの ui は editor_common.host でたどる（パーツを置いた画面に、受け取る関数は要らない）。
"""

from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def on_inner_tab(ui):  # タブ番号を変えたら、そのタブの中の大きさを出す
    editor_side.inner_tab(host(ui), int(ui.get("inner_tab")))


def on_inner_cols(ui):
    editor_side.inner_apply(host(ui))


def on_inner_rows(ui):
    editor_side.inner_apply(host(ui))


def on_btn_apply_inner(ui):
    editor_side.inner_apply(host(ui))


def on_btn_enter_inner(ui):
    editor_side.inner_enter(host(ui))
