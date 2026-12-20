"""editor_palette.json（左の欄: 置く部品の一覧。分類ごとのツリー）の動作。

どれも editor_side.py の palette_<名前>(エディタの ui) を直接呼ぶ（ui.emit は使わない）。
エディタの ui は editor_common.host でたどる（パーツを置いた画面に、受け取る関数は要らない）。
選んだ項目の値（部品なら種類の名前、「選択・移動」なら ""、分類なら None）を渡す。
"""

from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def on_palette(ui):
    editor_side.palette_select(host(ui), ui.tree("palette").selected_value)
