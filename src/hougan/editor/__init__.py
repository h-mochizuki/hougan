"""方眼GUIエディタ: 方眼紙に部品を置いて GUI のレイアウトを作る（hougan edit）

- app: エディタの本体（メニュー・マウスとキーの操作・ファイル）
- grid: 真ん中の方眼の描画と、表示の拡大・縮小
- sidebar: 左の部品の一覧と、右の欄
- model: 編集の決まりごと（元に戻す・入力の検査など。tkinter 不要）
"""

from hougan.editor.app import Editor, open_editor

__all__ = ["Editor", "open_editor"]
