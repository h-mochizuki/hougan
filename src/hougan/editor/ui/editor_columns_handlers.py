"""editor_columns.json（右の欄: 表の列）の動作。

どれも editor_side.py の columns_<名前>(エディタの ui) を直接呼ぶ（ui.emit は使わない）。
エディタの ui は editor_common.host でたどる（パーツを置いた画面に、受け取る関数は要らない）。
"""

from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def on_columns_edit(ui):
    editor_side.columns_edit(host(ui))
