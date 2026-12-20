"""editor_basic.json（右の欄: 選択中の部品の基本だけ。id・文字・位置・大きさ）の動作。

標準の editor_props.json から、説明・寄せ方と、動作を書く・入力チェックなどのボタンを除いたもの
（帳票のエディタのように、それらが要らないアプリが置く）。欄の id は editor_props.json と同じで、
どれも editor_side.py の props_<名前>(エディタの ui) を直接呼ぶ。
"""

from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def on_prop_id(ui):  # 入力欄で Enter を押したら、適用する
    editor_side.props_apply(host(ui))


def on_prop_text(ui):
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


def on_btn_look(ui):
    editor_side.props_look(host(ui))
