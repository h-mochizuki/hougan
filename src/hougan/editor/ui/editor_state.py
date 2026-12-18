"""hougan で作り直しているエディタの、編集の状態（tkinter を使わない）。

いま開いているレイアウト・編集中の階層・選んでいる部品・置く部品を持つ。
決まりごとの多くは hougan/editor/model.py にあり、ここから呼ぶ。
"""

import os

from hougan import core, screen
from hougan.editor import model

START_MESSAGE = "部品を選んで方眼をクリック／ドラッグ"
MOVE_MESSAGE = "部品をドラッグで移動、右下の赤い■で大きさ変更（Shift+クリックで複数選択）"


class EditState:
    def __init__(self):
        self.doc = core.new_doc()
        self.path = None
        self.dirty = False
        self.stack = []  # 編集中の階層 [(部品id, タブ番号0始まり), ...]
        self.crumbs = ["画面"]
        self.selection = []  # 選択中の部品の id（いま編集中のパネルの中。選んだ順）
        self.tool = None  # None=選択・移動 / それ以外は置く部品の type
        self.tab = 0  # 右の欄のタブ番号（0 始まり）
        self.zoom = None  # 表示の倍率。None なら自動（1 倍）
        # ドラッグ中の操作（None・{"mode": "new" / "move" / "resize" / "group" / "band", ...}）
        self.drag = None
        self.ghosts = []  # ドラッグ中の枠 [(x, y, w, h, 置けるか), ...]
        self.history = model.History()  # 元に戻す・やり直す
        self.warned = []  # 知らせた問題（保存のとき、これ以外が無ければダイアログを出し直さない）

    # ---- ファイル
    def new(self):
        self.__init__()

    def load(self, path):
        """path のレイアウトを読む。読めなければ例外のまま。読めたら問題のリストを返す"""
        doc = core.load(path)
        self.new()
        self.doc, self.path = doc, path
        self.warned = core.validate(doc)
        return self.warned

    def save(self, path=None):
        """path（省略すると今のファイル）に保存する。
        (問題のリスト, まだ知らせていない問題があるか) を返す（問題があっても保存はする）"""
        if path:
            self.path = path
        core.save(self.path, self.doc)
        self.dirty = False
        problems = core.validate(self.doc) + screen.check_handlers_file(
            core.handlers_path(self.path), self.doc
        )
        new = any(x not in self.warned for x in problems)
        self.warned = problems
        return problems, new

    # ---- 元に戻す・やり直す
    def undo(self):
        """1 つ前に戻す。戻せなければ False"""
        return self._restore(self.history.undo(self.doc))

    def redo(self):
        """戻したのをやり直す。やり直せなければ False"""
        return self._restore(self.history.redo(self.doc))

    def _restore(self, doc):
        if doc is None:
            return False
        self.doc, self.dirty = doc, True
        ids = {wd["id"] for wd in self.panel()["widgets"]}
        self.selection = [wid for wid in self.selection if wid in ids]  # 消えた部品は外す
        return True

    def title(self):
        name = os.path.basename(self.path) if self.path else "（未保存）"
        return f"方眼GUIエディタ - {name}{' *' if self.dirty else ''}"

    # ---- 階層
    def panel(self):
        """いま編集中のパネル（消えた階層はここで取り除く）"""
        p, self.stack, self.crumbs = model.resolve(self.doc, self.stack)
        return p

    def enter(self, wid=None):
        """パネル・タブ wid（省略すると選んでいる部品）の中に入る。入れなければ、その理由"""
        wd = model.find(self.panel(), wid) if wid else self.widget()
        if not wd or wd["type"] not in ("panel", "tabs"):
            return "パネルかタブを選んでください"
        subs = core.child_panels(wd)
        self.stack.append((wd["id"], min(self.tab, len(subs) - 1)))
        self.selection = []
        return None

    def go_up(self):
        """1 つ上の階層に戻り、いままで中にいた部品を選ぶ"""
        if self.stack:
            wid, idx = self.stack.pop()
            self.selection, self.tab = [wid], idx

    # ---- 選択
    def widget(self):
        """1 つだけ選んでいるときの、その部品（それ以外は None）"""
        if len(self.selection) != 1:
            return None
        return model.find(self.panel(), self.selection[0])

    def selected(self):
        """選択中の部品（いま編集中のパネルに無いものは除く。置いた順）"""
        return [wd for wd in self.panel()["widgets"] if wd["id"] in self.selection]

    def click(self, cx, cy, add=False):
        """マス (cx, cy) をクリックした。add（Shift・Ctrl）なら選択に足す・外す"""
        wd = model.hit(self.panel(), cx, cy)
        if wd is None:
            if not add:
                self.selection = []
        elif add:
            if wd["id"] in self.selection:
                self.selection.remove(wd["id"])
            else:
                self.selection.append(wd["id"])
        elif wd["id"] not in self.selection:
            self.selection = [wd["id"]]
        if len(self.selection) == 1:
            self.tab = 0
        return wd

    def select_all(self):
        self.selection = [wd["id"] for wd in self.panel()["widgets"]]

    def selection_message(self):
        """2 つ以上選んでいるとき、できることの案内（それ以外は None）"""
        n = len(self.selected())
        if n > 1:
            return (
                f"{n} 個を選択中（ドラッグ・矢印キーでまとめて移動、Delete で削除、"
                "Ctrl+C / Ctrl+X でコピー・切り取り）"
            )
        return None

    # ---- マウスで置く・動かす・大きさを変える・範囲で選ぶ
    def will_change(self):
        """レイアウトを変える直前に呼ぶ（元に戻すための記録を取る。やり直しの記録は消える）"""
        self.history.push(self.doc)
        self.dirty = True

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

    # ---- 置く部品
    def palette_names(self):
        return ["▶ 選択・移動"] + [core.WIDGET_TYPES[t][0] for t in core.ORDER]

    def set_tool(self, index):
        """部品の一覧の index 番を選んだ（0 は選択・移動）。案内の文を返す"""
        self.tool = core.ORDER[index - 1] if index else None
        if self.tool is None:
            return MOVE_MESSAGE
        mw, mh = core.min_size(self.tool)
        return (
            f"{core.WIDGET_TYPES[self.tool][0]}: 最小 {mw}×{mh} マス。"
            "クリックで置く／ドラッグで大きさ指定"
        )

    # ---- 右の欄
    def props(self):
        """右の欄に出す値 {部品の id: 値}"""
        p, wd = self.panel(), self.widget()
        out = {
            "panel_cols": str(p["cols"]),
            "panel_rows": str(p["rows"]),
            "panel_grow_cols": ",".join(map(str, core.grow_list(p, "cols"))),
            "panel_grow_rows": ",".join(map(str, core.grow_list(p, "rows"))),
        }
        for k in ("id", "text", "tip", "x", "y", "w", "h"):
            out["prop_" + k] = "" if wd is None else str(wd.get(k, ""))
        subs = core.child_panels(wd) if wd else []
        if subs:
            self.tab = min(self.tab, len(subs) - 1)
            out["inner_tab"] = self.tab + 1
            out["inner_cols"], out["inner_rows"] = (
                str(subs[self.tab]["cols"]),
                str(subs[self.tab]["rows"]),
            )
        else:
            out["inner_tab"] = 1
            out["inner_cols"] = out["inner_rows"] = ""
        return out

    def columns_rows(self):
        """「表の列」の表の行（表を選んでいなければ空）"""
        wd = self.widget()
        if not wd or wd["type"] != "table":
            return []
        names = {"left": "左", "center": "中央", "right": "右"}
        return [
            [c.title, "" if c.width is None else f"{c.width:g}", names[c.align]]
            for c in core.table_columns(wd)
        ]
