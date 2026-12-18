"""方眼GUIエディタ: 方眼紙に部品を置いて GUI のレイアウトを作る（hougan edit）

- app: エディタの本体（メニュー・マウスとキーの操作・ファイル）
- grid: 真ん中の方眼の描画と、表示の拡大・縮小
- sidebar: 左の部品の一覧と、右の欄
- model: 編集の決まりごと（元に戻す・入力の検査など。tkinter 不要）
- ui: hougan で作り直しているエディタ（hougan edit --new で開く。作りかけ）
"""

import os

from hougan.editor.app import Editor, open_editor

NEW_EDITOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "editor.json")


def open_new_editor(path=None):
    """hougan で作り直しているエディタを開き、閉じるまで待つ（hougan edit --new）。
    path を渡すと、そのレイアウトを開く"""
    from hougan import runner

    runner.run(NEW_EDITOR, data={"path": os.path.abspath(path) if path else None})


__all__ = ["Editor", "open_editor", "open_new_editor"]
