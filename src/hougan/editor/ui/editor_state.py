"""hougan で作り直しているエディタの、編集の状態（tkinter を使わない）。

いま開いているレイアウト・編集中の階層・選んでいる部品・置く部品を持つ。
決まりごとの多くは hougan/editor/model.py にあり、ここから呼ぶ。
"""

import os

from hougan import core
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

    # ---- ファイル
    def new(self):
        self.__init__()

    def load(self, path):
        """path のレイアウトを読む。読めなければ例外のまま。読めたら問題のリストを返す"""
        doc = core.load(path)
        self.new()
        self.doc, self.path = doc, path
        return core.validate(doc)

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
