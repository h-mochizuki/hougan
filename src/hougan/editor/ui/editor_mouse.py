"""エディタの編集の状態のうち、マウスで置く・動かす・大きさを変える・範囲で選ぶ・消す。

MouseMixin にまとめ、EditState が受け継ぐ。
"""

from hougan import core
from hougan.editor import model


class MouseMixin:
    def press(self, cx, cy, on_handle=False, add=False):
        """方眼のマス (cx, cy) で左ボタンを押した。
        on_handle: 1 つだけ選んでいる部品の右下のつまみの上か。add: Shift・Ctrl を押しながら"""
        p = self.panel()
        self.ghosts = []
        self.drag = None
        if self.tool:
            if 0 <= cx < p["cols"] and 0 <= cy < p["rows"]:
                self.drag = {"mode": "new", "x0": cx, "y0": cy}
                self._ghost(cx, cy)
            return
        if on_handle and not add and self.widget():
            self.drag = {"mode": "resize", "id": self.selection[0]}
            return
        wd = model.hit(p, cx, cy)
        if wd is None:  # 空いた所: ドラッグで範囲を選ぶ（add なら今の選択に足す）
            base = list(self.selection) if add else []
            self.drag = {"mode": "band", "x0": cx, "y0": cy, "base": base, "band": None}
            self.selection = list(base)
        elif add:
            self.click(cx, cy, add=True)
        elif wd["id"] in self.selection and len(self.selection) > 1:
            self.drag = {"mode": "group", "x0": cx, "y0": cy, "delta": (0, 0), "ok": True}
        else:
            self.selection, self.tab = [wd["id"]], 0
            self.drag = {"mode": "move", "id": wd["id"], "ox": cx - wd["x"], "oy": cy - wd["y"]}

    def _ghost(self, cx, cy):
        g = model.ghost(self.panel(), self.drag, cx, cy, self.tool)
        self.ghosts = [g] if g else []

    def motion(self, cx, cy):
        """押したままマスの (cx, cy) に動かした"""
        d = self.drag
        if not d:
            return
        if d["mode"] == "band":
            d["band"] = (d["x0"], d["y0"], cx, cy)
            inside = model.in_band(self.panel(), *d["band"])
            self.selection = d["base"] + [i for i in inside if i not in d["base"]]
        elif d["mode"] == "group":
            rects, d["delta"], d["ok"] = model.move_group(
                self.panel(), self.selection, cx - d["x0"], cy - d["y0"]
            )
            self.ghosts = [(*r, d["ok"]) for r in rects]
        else:
            self._ghost(cx, cy)

    def band(self):
        """ドラッグで選んでいる範囲（マス (x0, y0, x1, y1)）。選んでいなければ None"""
        return self.drag["band"] if self.drag and self.drag["mode"] == "band" else None

    def release(self):
        """ボタンを離した。下の欄に出す文を返す（出さなければ None）"""
        d, ghosts = self.drag, self.ghosts
        self.drag, self.ghosts = None, []
        if not d:
            return None
        if d["mode"] == "band":
            return self.selection_message()
        if d["mode"] == "group":
            if not d["ok"]:
                return "そこには置けません（他の部品と重なっています）"
            if d["delta"] != (0, 0):
                self.move_selected(*d["delta"])
            return None
        if not ghosts:
            return None
        x, y, w, h, ok = ghosts[0]
        if not ok:
            return "そこには置けません（範囲外か他の部品と重なっています）"
        p = self.panel()
        if d["mode"] == "new":
            self.will_change()
            wd = core.make_widget(self.doc, self.tool, x, y, w, h)
            self.panel()["widgets"].append(wd)
            self.selection, self.tool = [wd["id"]], None
            return f"{wd['id']} を置きました"
        wd = model.find(p, d["id"])
        if wd and (wd["x"], wd["y"], wd["w"], wd["h"]) != (x, y, w, h):
            self.will_change()
            model.find(self.panel(), d["id"]).update(x=x, y=y, w=w, h=h)
        return None

    def move_selected(self, dx, dy):
        """選択中の部品をまとめて (dx, dy) マス動かす。はみ出す・重なるなら動かさず False"""
        rects, delta, ok = model.move_group(self.panel(), self.selection, dx, dy)
        if not rects or not ok or delta != (dx, dy):
            return False
        self.will_change()
        for wd, (x, y, _, _) in zip(self.selected(), rects, strict=True):
            wd.update(x=x, y=y)
        return True

    def delete_selected(self):
        """選択中の部品を消す。下の欄に出す文を返す（出さなければ None）"""
        if not self.selected():
            return None
        self.will_change()
        group = self.selected()
        for wd in group:
            self.panel()["widgets"].remove(wd)
        self.selection = []
        return f"{len(group)} 個を削除しました" if len(group) > 1 else None
