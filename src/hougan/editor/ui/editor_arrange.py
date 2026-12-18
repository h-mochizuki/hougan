"""エディタの編集の状態のうち、伸びる列・行、整列、Tab キーで移る順番。

ArrangeMixin にまとめ、EditState が受け継ぐ。
"""

from hougan import core
from hougan.editor import model


class ArrangeMixin:
    # ---- 伸びる列・行
    def grow_at(self, cx, cy):
        """右クリックしたマス (cx, cy) の列・行が伸びるか (列, 行)。パネルの外なら None"""
        p = self.panel()
        if not (0 <= cx < p["cols"] and 0 <= cy < p["rows"]):
            return None
        return cx in core.grow_list(p, "cols"), cy in core.grow_list(p, "rows")

    def toggle_grow(self, axis, i):
        """列（axis="cols"）・行（"rows"）の i 番の、伸びるかどうかを切り替える。
        下の欄に出す文を返す"""
        self.will_change()
        on = core.toggle_grow(self.panel(), axis, i)
        return model.grow_message(axis, i, on)

    # ---- 整列
    def align(self, how):
        """選択中の部品を how（model.ALIGNS のキー）でそろえる。下の欄に出す文を返す
        （そろえられなければ、その理由）"""
        rects, problem = model.align(self.panel(), self.selection, how)
        if problem:
            return problem
        group = self.selected()
        if all((wd["x"], wd["y"], wd["w"], wd["h"]) == rects[wd["id"]] for wd in group):
            return "もうそろっています"
        self.will_change()
        for wd in self.selected():
            x, y, w, h = rects[wd["id"]]
            wd.update(x=x, y=y, w=w, h=h)
        name = model.ALIGNS[how][0]
        return f"{len(group)} 個を「{name}」でそろえました（Ctrl+Z で元に戻せます）"

    # ---- Tab の順番
    def tab_numbers(self):
        """{部品の id: Tab キーで移る順番}（順番を出さないときは None）"""
        return model.tab_numbers(self.panel()) if self.show_tab else None

    def reorder_tab(self, how):
        """選択中の部品の Tab の順番を変える（how: model.TAB_MOVES のキー）。
        下の欄に出す文を返す"""
        self.show_tab = True
        group = [wd for wd in self.selected() if wd["type"] in model.TAB_TYPES]
        if not group:
            return "Tab キーで止まる部品（ボタン・入力欄など）を選んでください"
        changed = self._set_tab_order(model.reorder_tab(self.panel(), self.selection, how))
        if len(group) != 1:
            return None if changed else "Tab の順番は変わりません"
        n = model.tab_numbers(self.panel())[group[0]["id"]]
        more = "" if changed else "（これ以上動かせません）"
        return f"{group[0]['id']} は Tab で {n} 番目です{more}"

    def sort_tab(self):
        """Tab の順番を、部品の位置の順（上の行から、左から右へ）に並べ直す"""
        self.show_tab = True
        if self._set_tab_order(model.reorder_tab(self.panel(), [], "position")):
            return "Tab の順番を、位置の順に並べ直しました（Ctrl+Z で元に戻せます）"
        return "Tab の順番は変わりません"

    def _set_tab_order(self, widgets):
        """widgets（並べ替えたリスト）を今のパネルに入れる。変わらなければ False"""
        if [wd["id"] for wd in widgets] == [wd["id"] for wd in self.panel()["widgets"]]:
            return False
        ids = [wd["id"] for wd in widgets]
        self.will_change()
        p = self.panel()
        by_id = {wd["id"]: wd for wd in p["widgets"]}
        p["widgets"][:] = [by_id[i] for i in ids]
        return True
