"""エディタの編集の状態のうち、画面の設定・メニュー・入力チェック・動作の雛形。

SettingsMixin にまとめ、EditState が受け継ぐ。
"""

import os

from hougan import checks, core, menu
from hougan.editor import model
from hougan.ui import CLOSE_MESSAGE


class SettingsMixin:
    # ---- 設定
    def set_title(self, title):
        """画面のタイトルを title にする（空・同じなら何もしない）。変えたら True"""
        title = (title or "").strip()
        if not title or title == self.doc["title"]:
            return False
        self.will_change()
        self.doc["title"] = title
        return True

    def close_message(self):
        """「閉じるときの確認」の欄に初めに出す文"""
        now = self.doc.get("confirm_close")
        return now if isinstance(now, str) and now else CLOSE_MESSAGE

    def set_confirm_close(self, text):
        """閉じるときに出す確認の文を text にする（空なら確認しない）。下の欄に出す文を返す
        （変わらなければ None）"""
        text = text.strip()
        if text == (self.doc.get("confirm_close") or ""):
            return None
        self.will_change()
        if text:
            self.doc["confirm_close"] = text
            return f"閉じるときに「{text}」と確認します"
        self.doc.pop("confirm_close", None)
        return "閉じるときに確認しません"

    CELL_RANGE = (16, 96)  # 1 マスの大きさ(px) の範囲

    def set_cell(self, n):
        """1 マスの大きさ(px) を n（CELL_RANGE の中の整数）にする。変えたら True"""
        if n == self.doc["cell"]:
            return False
        self.will_change()
        self.doc["cell"] = n
        return True

    def menu_text(self):
        return menu.menu_to_text(self.doc.get("menu"))

    def popups_text(self):
        return menu.popups_to_text(menu.popup_menus(self.doc))

    def apply_menu_text(self, text):
        """メニューバーを文章 text の内容にする。(誤りの説明, 下の欄に出す文) を返す"""
        try:
            entries = menu.text_to_menu(text)
        except ValueError as e:
            return str(e), None
        problem = self._menu_problem({**self.doc, "menu": entries})
        if problem:
            return problem, None
        if entries == (self.doc.get("menu") or []):
            return None, None
        self.will_change()
        if entries:
            self.doc["menu"] = entries
        else:
            self.doc.pop("menu", None)
        return None, (
            f"メニューバーを変えました（項目 {len(menu.menu_items(self.doc))} 個）。"
            "動作は「動作をまとめて書く」で書けます"
        )

    def apply_popups_text(self, text):
        """右クリックメニューを文章 text の内容にする。(誤りの説明, 下の欄に出す文) を返す"""
        try:
            popups = menu.text_to_popups(text)
        except ValueError as e:
            return str(e), None
        problem = self._menu_problem({**self.doc, "popups": popups})
        if problem:
            return problem, None
        if popups == menu.popup_menus(self.doc):
            return None, None
        self.will_change()
        if popups:
            self.doc["popups"] = popups
        else:
            self.doc.pop("popups", None)
        return None, (
            f"右クリックメニューを変えました（{len(popups)} 個）。"
            'handlers で ui.popup("id") と書いて出します。動作は「動作をまとめて書く」で書けます'
        )

    def _menu_problem(self, trial):
        ids = [wd["id"] for wd in core.all_widgets(self.doc["panel"])]
        problems = menu.validate_menu(trial, ids)
        return "\n".join(problems) if problems else None

    # ---- 入力チェック
    def check_target(self):
        """入力チェックを付ける部品。(部品, 問題の文) を返す（どちらかは None）"""
        wd = self.widget()
        if not wd:
            return None, "入力チェックを付ける部品を 1 つ選んでください"
        if wd["type"] not in checks.RULES_FOR:
            return (
                None,
                "入力チェックを付けられるのは、入力欄・複数行入力・選択肢・数値入力だけです",
            )
        return wd, None

    def apply_check(self, form):
        """選択中の部品の入力チェックを、ダイアログの欄の値 form にする（None なら外す）。
        (誤りの説明, 下の欄に出す文) を返す"""
        wd = self.widget()
        if not wd:
            return "部品が選ばれていません", None
        rules = None
        if form is not None:
            rules, problem = checks.rules_from_form(wd["type"], form)
            if problem:
                return problem, None
        if rules == wd.get("check"):
            return None, None
        self.will_change()
        wd = self.widget()
        if rules:
            wd["check"] = rules
            return None, f"'{wd['id']}' に入力チェックを付けました（handlers で ui.check() を呼ぶ）"
        wd.pop("check", None)
        return None, f"'{wd['id']}' の入力チェックを外しました"

    # ---- 動作の雛形
    def stub_targets(self, every=False):
        """動作の雛形を書く部品（every なら全部品とメニューの項目）。(部品のリスト, 問題の文)"""
        if every:
            return list(core.all_widgets(self.doc["panel"])) + core.menu_handler_items(
                self.doc
            ), None
        wd = self.widget()
        if not wd:
            return None, (
                "動作を書く部品を 1 つ選んでください"
                "（全部品の分は、編集メニューの「動作をまとめて書く」）"
            )
        problem = model.stub_problem(wd)
        return (None, problem) if problem else ([wd], None)

    def write_stubs(self, widgets):
        """handlers ファイルに、widgets の動作の雛形を書き足す（保存してから呼ぶ）。
        下の欄に出す文を返す"""
        path = core.handlers_path(self.path)
        added, already = core.add_handler_stubs(path, widgets)
        name = os.path.basename(path)
        if added:
            return f"{name} に {', '.join(added)} を追加しました（エディタで中身を書いてください）"
        if already:
            return f"{name} には {', '.join(already)} が既にあります"
        return "動作を書ける部品がありません"
