"""表（table）の部品と、行の並べ替えの順"""

import math
import tkinter as tk
from tkinter import ttk

from hougan.widgets.common import _ANCHORS, _auto_bar, _QuietSelect


def sort_order(rows, column, descending=False):
    """行 rows を column 列の値で並べた、行の番号の順。同じ値の行は、入れた順のまま。
    空でない値がどれも数（"1,200" や "-3.5" も）なら数として、そうでなければ文字として比べる
    （英字の大文字・小文字は区別しない）。空の値の行は、昇順でも降順でも最後"""
    values = [row[column].strip() if column < len(row) else "" for row in rows]
    filled = [i for i, v in enumerate(values) if v]
    numbers = [_number(values[i]) for i in filled]
    if all(n is not None for n in numbers):
        keys = dict(zip(filled, numbers, strict=True))
    else:
        keys = {i: values[i].casefold() for i in filled}
    ordered = sorted(filled, key=keys.__getitem__, reverse=descending)  # reverse でも安定
    return ordered + [i for i, v in enumerate(values) if not v]


def _number(text):
    """数として読める文字なら数、読めなければ None（"1,200" の , は読み飛ばす）"""
    try:
        n = float(text.replace(",", ""))
    except ValueError:
        return None
    return n if math.isfinite(n) else None


class Table(_QuietSelect, tk.Frame):
    """表（ttk.Treeview）。行は文字のリストで持つ
    （Treeview に入れると "001" が 1 になるなどするため、元の文字は self.data に取っておく）。
    列は [(見出し, 幅 px, 寄せ方), ...]。寄せ方は "left"・"center"・"right"
    （行の中身の寄せ方。見出しは中央のまま）。
    幅が None の列は、表の幅の残りを分け合って伸び縮みする
    （どの列も幅が決まっていれば、最後の列が残りを使う）。幅の合計が表より広ければ、横にスクロールする。
    見出しを押すと、その列で並べ替える（押すたびに昇順 ▲・降順 ▼）。並べ替えは見た目だけで、
    self.data・self.iids（ui.get・ui.selected_index・ui.items_of）は入れた順のまま。
    edits は列ごとの、セルを編集できるか（False・True・選択肢のリスト）。編集できるセルは、
    ダブルクリックか F2 で編集を始め、Enter（ほかをクリック）で決める・Esc でやめる。
    Tab・Shift+Tab で、同じ行の次・前の編集できるセルへ移る。値を変えたら on_edit を呼ぶ
    （どのセルかは self.last_edit）"""

    def __init__(self, parent, columns, on_select, edits=None, on_edit=None):
        super().__init__(parent)
        self.ncols = len(columns)
        self.titles = [title for title, _, _ in columns]
        self.edits = list(edits or [False] * self.ncols)
        self.on_edit = on_edit
        self.editor = None  # 編集中のセルの上に出す入力欄（選択肢の列はコンボボックス）
        self.editing = None  # 編集中のセル (行の番号, 列の番号)
        self.last_edit = None  # 最後に書き換えたセル (行の番号, 列の番号)
        self.sorted_by = None  # 並べている (列番号, 降順か)。None なら入れた順
        cols = [str(i) for i in range(self.ncols)]
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        free = [width is None for _, width, _ in columns]
        if not any(free):
            free[-1] = True  # 右に隙間を残さないよう、最後の列が残りを使う
        for i, (c, (title, width, align)) in enumerate(zip(cols, columns, strict=True)):
            self.tree.heading(c, text=title, command=lambda i=i: self._heading_clicked(i))
            px = 40 if width is None else max(20, round(width))
            # 幅を決めた列が残りを使うとき（どの列も幅が決まっているときの最後の列）は、
            # 表が狭くても決めた幅より縮めない（入りきらなければ横にスクロールする）
            least = px if (width is not None and free[i]) else 20
            anchor = _ANCHORS[align]
            self.tree.column(c, width=px, minwidth=least, stretch=free[i], anchor=anchor)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=_auto_bar(vsb), xscrollcommand=_auto_bar(hsb))
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.data = []  # 行（文字のリスト）
        self.iids = []  # 行ごとの Treeview の項目 id
        self._watch_select(on_select)
        if any(self.edits):
            self.tree.bind("<F2>", self._edit_key)
            for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):  # 動く前に決める
                self.tree.bind(seq, lambda e: self.finish_edit(), add="+")
            self.tree.bind("<Configure>", lambda e: self.finish_edit(), add="+")

    # ---- セルの編集
    def column_index(self, column):
        """列の番号（0 から）か見出しの文字を、列の番号にする"""
        if isinstance(column, str):
            if column not in self.titles:
                raise ValueError(
                    f"見出し '{column}' の列はありません（見出し: " + "・".join(self.titles) + "）"
                )
            return self.titles.index(column)
        if isinstance(column, bool) or not isinstance(column, int):
            raise TypeError(f"表の列は、番号（0 から）か見出しの文字で指定してください: {column!r}")
        if not 0 <= column < self.ncols:
            raise ValueError(
                f"表の列の番号 {column} はありません（0〜{self.ncols - 1}。見出し: "
                + "・".join(self.titles)
                + "）"
            )
        return column

    def cell(self, index, column):
        row = self.data[index]
        return row[column] if column < len(row) else ""

    def set_cell(self, index, column, value):
        """index 行 column 列のセルを value にする（on_edit は呼ばない）"""
        if not 0 <= index < len(self.data):
            raise IndexError(f"表の行の番号 {index} はありません（行は {len(self.data)} 行）")
        row = self.data[index]
        row.extend([""] * (column + 1 - len(row)))
        row[column] = str(value)
        self.tree.set(self.iids[index], str(column), row[column])
        if self.sorted_by is not None and self.sorted_by[0] == column:
            self._arrange()

    def at(self, x, y):
        """画面の位置 (x, y) にあるセル (行の番号, 列の番号)。セルが無ければ None"""
        iid, col = self.tree.identify_row(y), self.tree.identify_column(x)
        if not iid or not col.startswith("#") or col == "#0":
            return None
        return self.iids.index(iid), int(col[1:]) - 1

    def start_edit(self, index, column):
        """index 行 column 列のセルの編集を始める。編集できないセルなら False"""
        self.finish_edit()
        if "disabled" in self.tree.state() or not self.edits[column]:
            return False
        iid = self.iids[index]
        self.tree.see(iid)
        self.update_idletasks()
        box = self.tree.bbox(iid, str(column))
        if not box and self.tree.winfo_viewable():  # 横にスクロールして見えていない
            return False
        value = self.cell(index, column)
        choices = self.edits[column]
        if isinstance(choices, list):
            ed = ttk.Combobox(self, values=choices, state="readonly")
            ed.set(value)
            ed.bind("<<ComboboxSelected>>", lambda e: self.finish_edit())
        else:
            ed = ttk.Entry(self)
            ed.insert(0, value)
            ed.select_range(0, "end")
        if box:  # 画面に出していない表（テストなど）では、置かずに編集だけできる
            x, y, w, h = box
            ed.place(in_=self.tree, x=x, y=y, width=w, height=h)
        ed.bind("<Return>", lambda e: self.finish_edit() or "break")
        ed.bind("<KP_Enter>", lambda e: self.finish_edit() or "break")
        ed.bind("<Escape>", lambda e: self.cancel_edit() or "break")
        ed.bind("<Tab>", lambda e: self._edit_next(1))
        ed.bind("<Shift-Tab>", lambda e: self._edit_next(-1))
        if self.tk.call("tk", "windowingsystem") == "x11":  # Shift+Tab の名前が違う
            ed.bind("<ISO_Left_Tab>", lambda e: self._edit_next(-1))
        ed.bind("<FocusOut>", lambda e: self.after_idle(self._focus_left))
        ed.focus_set()
        self.editor, self.editing = ed, (index, column)
        return True

    def finish_edit(self):
        """編集中のセルの値を決める（変わっていれば on_edit を呼ぶ）"""
        if self.editor is None:
            return
        (index, column), value = self.editing, self.editor.get()
        self._close_editor()
        self.tree.focus_set()
        if index < len(self.data) and value != self.cell(index, column):
            self.set_cell(index, column, value)
            self.last_edit = (index, column)
            if self.on_edit:
                self.on_edit()

    def cancel_edit(self):
        """編集をやめる（セルは元のまま）"""
        if self.editor is not None:
            self._close_editor()
            self.tree.focus_set()

    def _close_editor(self):
        ed, self.editor, self.editing = self.editor, None, None
        ed.destroy()

    def _focus_left(self):
        """入力欄からフォーカスが出たら決める（コンボボックスの選択肢の一覧に移ったときは除く）"""
        if self.editor is None:
            return
        now = str(self.tk.call("focus"))
        if not now.startswith(str(self.editor)):
            self.finish_edit()

    def _edit_next(self, step):
        """同じ行の次（step=1）・前（-1）の編集できるセルへ移る"""
        index, column = self.editing
        self.finish_edit()
        targets = [c for c in range(self.ncols) if self.edits[c]]
        later = [c for c in targets if (c - column) * step > 0]
        if later:
            self.start_edit(index, later[0] if step > 0 else later[-1])
        return "break"

    def _edit_key(self, _event):
        """F2: 選んでいる行の、最初の編集できるセルの編集を始める"""
        index = self.selected_index()
        if index is None:
            return None
        first = next(c for c in range(self.ncols) if self.edits[c])
        return "break" if self.start_edit(index, first) else None

    def double_clicked(self, x, y):
        """ダブルクリック: 編集できるセルなら編集を始めて True"""
        cell = self.at(x, y)
        return cell is not None and self.start_edit(*cell)

    def set_rows(self, rows):
        """行を入れ替える（選択は外れる）。1 行は値のリスト。文字 1 つなら 1 列だけの行"""
        self.cancel_edit()
        rows = [[row] if isinstance(row, str) else [str(v) for v in row] for row in rows]

        def change():
            self.tree.delete(*self.iids)
            self.data = rows
            self.iids = [self.tree.insert("", "end", values=row) for row in rows]
            self._arrange()  # 並べ替えていれば、入れ直した行も同じように並べる

        self._quietly(change)

    def sort(self, column, descending=False):
        """column 列（0 から）で並べ替える。None なら入れた順に戻す（見出しの ▲▼ も消す）"""
        self.finish_edit()
        if column is None:
            self.sorted_by = None
        else:
            if isinstance(column, str):
                raise TypeError(
                    f"表の列は、番号（0 から）か見出しの文字で指定してください: {column!r}"
                )
            self.sorted_by = (self.column_index(column), bool(descending))
        self._arrange()

    def _heading_clicked(self, column):
        """見出しを押した: その列で昇順。もう昇順なら降順、降順なら昇順"""
        if "disabled" in self.tree.state():
            return
        self.sort(column, self.sorted_by == (column, False))

    def _arrange(self):
        """画面の行を sorted_by の順に並べ、見出しに ▲▼ を付ける（選んだ行は見えるようにする）"""
        if self.sorted_by is None:
            order = range(len(self.iids))
        else:
            order = sort_order(self.data, *self.sorted_by)
        for pos, i in enumerate(order):
            self.tree.move(self.iids[i], "", pos)
        for i, title in enumerate(self.titles):
            mark = ""
            if self.sorted_by is not None and self.sorted_by[0] == i:
                mark = " ▼" if self.sorted_by[1] else " ▲"
            self.tree.heading(str(i), text=title + mark)
        sel = self.tree.selection()
        if sel:
            self.tree.see(sel[0])

    def selected_index(self):
        """選ばれている行の番号（0 始まり）。選ばれていなければ None"""
        sel = self.tree.selection()
        return self.iids.index(sel[0]) if sel else None

    def select(self, index):
        """index 番の行を選ぶ（None や範囲外なら選択を外す）"""

        def change():
            if index is not None and 0 <= index < len(self.iids):
                iid = self.iids[index]
                self.tree.selection_set(iid)
                self.tree.see(iid)
            else:
                self.tree.selection_remove(*self.tree.selection())

        self._quietly(change)
