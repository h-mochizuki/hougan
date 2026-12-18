"""方眼GUIエディタ: 方眼紙に部品を置いて GUI のレイアウトを作る（hougan edit）

- ui: hougan で作ったエディタ（標準。hougan edit で開く）。画面と動作は ui/ の JSON と handlers
- model: 編集の決まりごと（元に戻す・入力の検査など。tkinter 不要）
- move_handlers: パネルを別のファイルに分けるとき、中の部品の動作を移す（tkinter 不要）
- grid: 方眼の色などの決まり（描くのは ui/editor_draw.py）
"""

import os

NEW_EDITOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "editor.json")


def open_new_editor(path=None):
    """hougan で作ったエディタを開き、閉じるまで待つ（hougan edit。標準）。
    path を渡すと、そのレイアウトを開く"""
    from hougan import runner

    runner.run(NEW_EDITOR, data={"path": os.path.abspath(path) if path else None})


__all__ = ["NEW_EDITOR", "open_new_editor"]
