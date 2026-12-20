"""エディタの編集の状態のうち、置く部品の一覧と、右の欄（値を出す・「適用」）。

PropsMixin にまとめ、EditState が受け継ぐ。
"""

import os

from hougan import core, tips, widget_types
from hougan.editor import model

ALIGN_NAMES = {"left": "左", "center": "中央", "right": "右"}  # 寄せ方の、欄に出す文字
MOVE_MESSAGE = "部品をドラッグで移動、右下の赤い■で大きさ変更（Shift+クリックで複数選択）"
MOVE_ITEM = "▶ 選択・移動"  # 部品の一覧の先頭の項目


class PropsMixin:
    # ---- 置く部品
    def palette_items(self):
        """部品の一覧のツリーの項目: 先頭に「選択・移動」（値 ""）、続けて宣言の分類ごとに部品
        （値は種類の名前）。分類は組み込みの順、アプリが足した分類はその後ろ"""
        groups = {g: [] for g in widget_types.GROUPS}
        for wt in widget_types.all_types():
            if self.catalog is not None and wt.type not in self.catalog:
                continue  # アプリが決めた部品の組（kit.start の catalog）に無い
            groups.setdefault(wt.group, []).append({"text": wt.label, "value": wt.type})
        return [{"text": MOVE_ITEM, "value": ""}] + [
            {"text": g, "children": items} for g, items in groups.items() if items
        ]

    def set_tool(self, value):
        """部品の一覧で選んだ項目の値（種類の名前、選択・移動は ""、分類は None）。案内の文を返す"""
        self.tool = value or None
        if value is None:
            return "分類です。置く部品は、その中から選んでください"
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
        can = self.can_align()
        out["prop_align"] = ALIGN_NAMES[wd.get("align", "left")] if can else ""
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

    def can_align(self):
        """選んでいる部品が、文字の寄せ方を決められる部品（ラベル・表示欄）か"""
        wd = self.widget()
        return bool(wd) and wd["type"] in core.ALIGN_TYPES

    def columns_rows(self):
        """「表の列」の表の行（表を選んでいなければ空）"""
        wd = self.widget()
        if not wd or wd["type"] != "table":
            return []
        return [
            [c.title, "" if c.width is None else f"{c.width:g}", ALIGN_NAMES[c.align]]
            for c in core.table_columns(wd)
        ]

    # ---- 右の欄の「適用」
    def apply_props(self, values, column_rows=()):
        """選んでいる部品を、右の欄の値 values（{"id", "text", "tip", "x", "y", "w", "h"} の文字。
        "align"（寄せ方の欄の文字）もあれば使う）にする。
        表なら「表の列」の行 column_rows（[見出し, 幅, 寄せ方]）も使う。
        変えられなければ問題の文を、変えたら None を返す"""
        wd = self.widget()
        if not wd:
            return None
        try:
            x, y, w, h = (int(values[k]) for k in ("x", "y", "w", "h"))
        except ValueError:
            return "x, y, 横マス, 縦マスは整数で入力してください"
        new_id = values["id"].strip()
        problem = model.props_problem(self.doc, self.panel(), wd, new_id, x, y, w, h)
        if problem:
            return problem
        tip = values["tip"].strip()
        if tip and wd["type"] in tips.NO_TIP_TYPES:
            return "パネル・タブには説明を付けられません（中の部品に付けてください）"
        columns = None
        if wd["type"] == "table":
            columns = read_columns(wd, values["text"], column_rows)
            if isinstance(columns, str):
                return columns
        self.will_change()
        wd = self.widget()
        wd.update(id=new_id, text=values["text"], x=x, y=y, w=w, h=h)
        if columns is not None:
            core.set_table_columns(wd, columns)
        if tip:
            wd["tip"] = tip
        else:
            wd.pop("tip", None)
        aligns = {name: a for a, name in ALIGN_NAMES.items()}
        align = aligns.get(values.get("align", ""), "left")
        if wd["type"] in core.ALIGN_TYPES and align != "left":
            wd["align"] = align
        else:
            wd.pop("align", None)
        core.fix_children(wd)
        self.selection = [new_id]
        return None

    def apply_inner(self, cols, rows):
        """選んでいるパネル・タブ（いまのタブ番号）の中の大きさを変える。
        (問題の文, 下の欄に出す文) を返す（どちらも無ければ None）"""
        wd = self.widget()
        if not wd or not core.has_inner(wd):
            return "パネルかタブを選んでください", None
        try:
            cols, rows = int(cols), int(rows)
        except ValueError:
            return "整数で入力してください", None
        subs = core.child_panels(wd)
        if not 0 <= self.tab < len(subs):
            return "そのタブ番号はありません", None
        problem = model.size_problem(subs[self.tab], cols, rows)
        if problem:
            return problem, None
        self.will_change()
        sub = core.child_panels(self.widget())[self.tab]
        sub.update(cols=cols, rows=rows)
        if core.trim_grow(sub):
            return None, "範囲外になった伸びる列・行を取り除きました"
        return None, None

    def apply_panel(self, cols, rows, grow_cols, grow_rows):
        """いま編集中のパネルの大きさと、伸びる列・行を変える。変えられなければ問題の文"""
        try:
            cols, rows = int(cols), int(rows)
        except ValueError:
            return "整数で入力してください"
        try:
            gx, gy = core.parse_grow(grow_cols), core.parse_grow(grow_rows)
        except ValueError:
            return "伸びる列・行は「3,10」のように整数をカンマ区切りで入力してください"
        p = self.panel()
        problem = model.grow_problem(gx, gy, cols, rows) or model.size_problem(p, cols, rows)
        if problem:
            return problem
        self.will_change()
        p = self.panel()
        p.update(cols=cols, rows=rows)
        core.set_grow(p, "cols", gx)
        core.set_grow(p, "rows", gy)
        return None

    def rename_plan(self, old_id, new_id):
        """id を変えたとき、handlers ファイルをどう書き換えるか。書き換えるものが無ければ None。
        {"path", "name", "source"（書き換えたあと）, "funcs", "calls"（か所の数）, "prefix",
        "conflict"（新しい id の関数がもうあって書き換えられない）}"""
        if not self.path:
            return None
        path = core.handlers_path(self.path)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            src = f.read()
        new_src, funcs, calls = core.rename_id_in_source(src, old_id, new_id)
        if funcs + calls == 0:
            return None
        wd = model.find(self.panel(), new_id)
        return {
            "path": path,
            "name": os.path.basename(path),
            "source": new_src,
            "funcs": funcs,
            "calls": calls,
            "prefix": "build_" if wd and wd["type"] == "custom" else "on_",  # 自由枠は build_
            "conflict": core.defines_handler(src, new_id) and core.defines_handler(src, old_id),
        }


def read_columns(wd, text, rows):
    """右の欄の文字 text と「表の列」の行 rows（[見出し, 幅, 寄せ方]）から、表の列を作る
    （core.Column のリスト）。幅が読めなければ、問題を文字で返す。
    文字（見出し）を変えていなければ、列の並びはそのまま（カンマを含む見出しも保つ）。
    変えていれば、同じ見出しの列の幅・寄せ方・セルの編集を引き継ぐ"""
    aligns = {name: a for a, name in ALIGN_NAMES.items()}
    old = core.table_columns(wd)
    edits = {c.title: c.edit for c in old}
    columns = []
    for title, width_text, align_name in rows:
        width_text = width_text.strip()
        width = None
        if width_text:
            try:
                width = float(width_text)
            except ValueError:
                width = 0.0
            if not 0 < width < float("inf"):
                return (
                    f"列「{title}」の幅は、0 より大きい数（マス）で入力してください（空なら自動）"
                )
            width = int(width) if width.is_integer() else width
        columns.append(core.Column(title, width, aligns.get(align_name, "left"), edits.get(title)))
    columns = [c._replace(edit=c.edit or False) for c in columns]
    if text == ",".join(c.title for c in old) and len(columns) == len(old):
        return columns
    by_title = {}
    for c in columns:
        by_title.setdefault(c.title, c)
    return [by_title.get(t, core.Column(t)) for t in core.split_items(text) or ["列1"]]
