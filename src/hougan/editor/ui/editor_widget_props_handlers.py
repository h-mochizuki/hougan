"""editor_widget_props.json（右の欄: 選んだ部品の設定の項目 props を、その場に並べる）の動作。

選んだ部品が変わると、エディタの refresh が show(ui, 部品) を呼ぶ。欄の値を変えたら、
editor_side.py の widget_props_apply(エディタの ui, 部品の id, 値) を直接呼ぶ。
"""

import os

from hougan.editor.prop_fields import PropPanel
from hougan.editor.ui import editor_side
from hougan.editor.ui.editor_common import host


def build_fields(ui, frame):
    def changed(wid, values, problems):
        editor = host(ui)
        if problems:
            editor.alert(problems[0], "確認")
            editor_side.refresh(editor)  # 欄を今の値に戻す
            return
        editor_side.widget_props_apply(editor, wid, values)

    return PropPanel(frame, changed)


def show(ui, wd):
    """部品 wd（1 つだけ選んでいなければ None）の設定の欄を出す"""
    panel = ui.custom("fields")
    path = getattr(host(ui).edit_state, "path", None)
    panel.base_dir = os.path.dirname(path) if path else ""
    panel.show(wd)
