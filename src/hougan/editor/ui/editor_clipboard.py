"""エディタの編集の状態のうち、複製・コピー・貼り付け。

ClipboardMixin にまとめ、EditState が受け継ぐ。
"""

import json

from hougan.editor import model


class ClipboardMixin:
    # ---- 複製・コピー・貼り付け
    def copy(self):
        """選択中の部品を、クリップボードに入れる文字にする（選んでいなければ None）"""
        if not self.selected():
            return None
        return model.copy_widgets(self.panel(), self.selection)

    def paste_text(self, text):
        """クリップボードの文字 text の部品を、いま編集中のパネルに貼り付ける。
        (貼った部品のリスト, 問題の文) を返す（どちらかは None）"""
        if not text.strip():
            return None, "先に部品をコピー（Ctrl+C）か切り取り（Ctrl+X）してください"
        clip = model.widgets_from_text(text)
        if clip is None:
            return None, (
                "クリップボードの文字は hougan の部品ではありません"
                "（部品を選んで Ctrl+C でコピーしてから貼り付けます）"
            )
        return self.paste_clip(clip, "貼り付ける空きがありません")

    def duplicate(self):
        """選択中の部品を複製する。(複製した部品のリスト, 問題の文) を返す（どちらかは None）"""
        if not self.selected():
            return None, "複製する部品を選んでください"
        return self.paste_clip(self.copy(), "複製を置く空きがありません")

    def paste_clip(self, clip, no_room):
        """model.copy_widgets の形の clip の部品を、いま編集中のパネルに置いて選ぶ"""
        before = json.dumps(self.doc)
        new = model.paste_widgets(self.doc, self.panel(), clip)
        if new is None:
            return None, f"{no_room}（パネルを広げるか、部品を動かしてください）"
        self.will_change(before)
        self.selection = [wd["id"] for wd in new]
        return new, None
