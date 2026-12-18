"""レイアウトの部品を tkinter のウィジェットとして組み立てる"""

import base64
import math
import os
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from hougan import core, errors

PAD = 2  # 部品の周りの余白(px)


class ScrollArea(tk.Frame):
    """中身(inner)が枠より大きいときだけスクロールバーを出す。
    grow_x / grow_y なら、枠が中身より大きいとき中身をその方向に枠いっぱいまで広げる。
    content=(幅, 高さ) を渡すと、スクロールが要るかは、中身の大きさでなく、中に置いたものが
    実際に届いている所で決める（枠線や見出しの分だけ枠が狭くても、部品が見えていれば出さない）。
    inset を渡すと、中身の上下左右の端から inset px を隠す（部品の周りの余白を、枠線に重ねる）"""

    def __init__(self, parent, inner_w, inner_h, grow_x=False, grow_y=False, content=None, inset=0):
        super().__init__(parent)
        self.iw, self.ih, self.inset = inner_w, inner_h, inset
        cw, ch = content if content is not None else (inner_w, inner_h)
        self.cw, self.ch = cw - inset, ch - inset  # 見える所の左上からの、届いている所
        self.grow_x, self.grow_y = grow_x, grow_y
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)
        self.inner = tk.Frame(self.canvas, width=inner_w, height=inner_h)
        self.win = self.canvas.create_window(
            -inset, -inset, window=self.inner, anchor="nw", width=inner_w, height=inner_h
        )
        self.canvas.configure(scrollregion=(0, 0, inner_w - 2 * inset, inner_h - 2 * inset))
        self.bind("<Configure>", self._layout)
        self.canvas.bind("<Enter>", self._wheel_on)
        self.canvas.bind("<Leave>", self._wheel_off)
        # マウスが上にあるまま画面が閉じても、ホイールの割り当て（bind_all）を残さない
        self.canvas.bind("<Destroy>", self._wheel_off, add="+")

    def _layout(self, e):
        W, H, sb = e.width, e.height, 17
        need_v, need_h = self.ch > H, self.cw > W
        if need_v and not need_h:
            need_h = self.cw > W - sb
        if need_h and not need_v:
            need_v = self.ch > H - sb
        vw = sb if need_v else 0
        hh = sb if need_h else 0
        self.canvas.place(x=0, y=0, width=max(1, W - vw), height=max(1, H - hh))
        if need_v:
            self.vbar.place(x=W - vw, y=0, width=vw, height=max(1, H - hh))
        else:
            self.vbar.place_forget()
        if need_h:
            self.hbar.place(x=0, y=H - hh, width=max(1, W - vw), height=hh)
        else:
            self.hbar.place_forget()
        self._need_v, self._need_h = need_v, need_h
        if self.grow_x or self.grow_y:
            d = 2 * self.inset  # 隠している端の分
            w = max(self.iw, W - vw + d) if self.grow_x else self.iw
            h = max(self.ih, H - hh + d) if self.grow_y else self.ih
            self.canvas.itemconfigure(self.win, width=w, height=h)
            self.canvas.configure(scrollregion=(0, 0, w - d, h - d))

    def _wheel_on(self, _):
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", lambda e: self._scroll(-1))
        self.canvas.bind_all("<Button-5>", lambda e: self._scroll(1))

    def _wheel_off(self, _):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(ev)

    def _wheel(self, e):
        self._scroll(-1 if e.delta > 0 else 1)

    def _scroll(self, d):
        if getattr(self, "_need_v", False):
            self.canvas.yview_scroll(d, "units")


class _QuietSelect:
    """ttk.Treeview の選択が変わったときに on_select を呼ぶ（表・ツリー用）。
    <<TreeviewSelect>> は、プログラムから選択を変えたときにも後から届く。
    その分は on_<id> を呼ばないよう、届くはずの数を数えておく
    （届いた分だけ減らし、アイドルになったら 0 に戻す）"""

    def _watch_select(self, on_select):
        self._pending = 0
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._selected(on_select))

    def _selected(self, on_select):
        if self._pending:
            self._pending -= 1
            return
        on_select()

    def _quietly(self, change):
        before = self.tree.selection()
        change()
        if before or self.tree.selection():  # 選択が空のまま変わらないときは、イベントが来ない
            self._pending += 1
            self.after_idle(self._forget)

    def _forget(self):
        self._pending = 0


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


_ANCHORS = {"left": "w", "center": "center", "right": "e"}  # 列の寄せ方 → Treeview の anchor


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


def tree_items_from_text(text):
    """ツリーの初めの項目を、レイアウトの文字「親/子,親/子2,別の親」から作る（同じ親はまとめる）"""
    items = []
    for line in core.split_items(text):
        level = items
        for name in [n.strip() for n in line.split("/") if n.strip()]:
            found = next((i for i, it in enumerate(level) if _item_text(it) == name), None)
            if found is None:
                level.append(name)
                found = len(level) - 1
            if not isinstance(level[found], tuple):
                level[found] = (name, [])
            level = level[found][1]
    return [_drop_empty(it) for it in items]


def _item_text(item):
    return item if isinstance(item, str) else item[0]


def _drop_empty(item):
    """子の無い (文字, []) を文字だけにする"""
    if isinstance(item, tuple):
        return (item[0], [_drop_empty(c) for c in item[1]]) if item[1] else item[0]
    return item


ICON_GAP = 4  # ツリーのアイコンと文字の間（px）


class TreeView(_QuietSelect, tk.Frame):
    """ツリー（ttk.Treeview）。ui.tree(id) で取り出し、開く・閉じる・消すなどをする。

    項目の書き方（ui.set_items / ui.items_of）:
    - 子の無い項目は文字だけ: "りんご"
    - 子のある項目は (文字, [子の項目, ...]): ("果物", ["りんご", "みかん"])
    - 値（プログラムで使う、見せる文字とは別のもの）を持たせるときは辞書:
      {"text": "a.txt", "value": "C:/data/a.txt", "children": [...]}（value・children は省略可）
    - 文字の左にアイコン（PNG・GIF。16×16 くらい）を出すときも辞書:
      {"text": ..., "icon": "folder.png"}
      （レイアウトのファイルからの相対パスでもよい。同じ画像は 1 度だけ読む）
    - 子を「あとで読む」ときは、子のリストの代わりに None:
      ("写真", None)・{"text": ..., "children": None}
      開ける印（▷）だけ出し、使う人が開いたときに on_<id>_open(ui) で set_children を呼んで入れる
    項目は、根元からたどる文字のリスト（パス。例: ["果物", "りんご"]）で指す。

    selected_path: 選んでいる項目のパス（選んでいなければ None）
    selected_value: 選んでいる項目の値（値の無い項目や、選んでいなければ None）
    selected_text: 選んでいる項目の文字（選んでいなければ ""）
    opened_path / opened_value: いちばん最近、使う人が開いた項目のパス / 値
    （on_<id>_open の中で読む）"""

    def __init__(self, parent, on_select, on_open=None, open_name="on_<id>_open", base_dir=None):
        super().__init__(parent)
        self.tree = ttk.Treeview(self, show="tree", selectmode="browse")
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=_auto_bar(vsb), xscrollcommand=_auto_bar(hsb))
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        # Treeview の項目 id -> {"text", "value", "dict"（辞書で書いたか）,
        #                        "lazy"（子をまだ読んでいない）}
        self.nodes = {}
        self._placeholders = set()  # 子をまだ読んでいない項目に入れておく、仮の子（▷ を出すため）
        self._on_open, self._open_name = on_open, open_name
        self._opened = None  # いちばん最近、使う人が開いた項目の id
        self._base_dir = base_dir  # アイコンのファイル名を、この場所からの相対パスとして読む
        self._icons = {}  # アイコンのファイルのパス → 読んだ画像（同じ画像は 1 度だけ読む）
        self._watch_select(on_select)
        # 使う人が開いたとき（▷・ダブルクリック・→ キー）。開いた項目に Tk がフォーカスを移す
        self.tree.bind("<<TreeviewOpen>>", self._opening)

    # --- 項目を入れる・読む --------------------------------------------------------

    def set_items(self, items):
        """項目を入れ替える。同じパスの項目は、開き具合と選択を保つ
        （ファイルを消したあとに入れ直しても、開いていたフォルダは開いたまま）"""
        self._fill("", items)

    def set_children(self, path, items):
        """項目 path の子を入れ替える（「あとで読む」項目の中身を入れる、など）。
        孫の開き具合と選択は、set_items と同じく保つ"""
        iid = self._need(path)
        self._fill(iid, items)
        self.nodes[iid]["lazy"] = False

    def _fill(self, parent, items):
        """parent（"" なら一番上）の子を items にする。同じパスの項目の開き具合と選択を保つ。
        「あとで読む」（None）項目は、パスも値も同じ項目をもう読んでいれば、読んであった中身を残す
        （フォルダを読み直しても、開いていた中のフォルダが閉じないように。値が変われば読み直す）"""
        if not isinstance(items, list | tuple):
            raise ValueError(f"ツリーの項目は、リストで渡してください: {items!r}")
        parsed = [self._parse(it) for it in items]
        opened = {self.path_of(i) for i in self._all() if self.tree.item(i, "open")}
        chosen = self.selected_path
        loaded = {  # 読んである項目のパス → (値, その子（書き方をそろえたもの）)
            self.path_of(i): (
                self.nodes[i]["value"],
                [self._parse(self._export(c)) for c in self._kids(i)],
            )
            for i in self._all(parent)
            if not self.nodes[i]["lazy"]
        }

        def change():
            for c in self.tree.get_children(parent):
                self._forget_node(c)
                self.tree.delete(c)
            for it in parsed:
                self._insert(parent, it, loaded)
            for i in self._all(parent):  # まだ読んでいない項目は開かない（仮の子が見えるので）
                if self.path_of(i) in opened and not self.nodes[i]["lazy"]:
                    self.tree.item(i, open=True)
            iid = self._find(chosen) if chosen else None
            if iid:
                self.tree.selection_set(iid)
            elif self.tree.selection():
                self.tree.selection_remove(*self.tree.selection())

        self._quietly(change)

    def _forget_node(self, iid):
        """項目 iid と、その子の記録を消す（Treeview から消す前に）"""
        for c in self.tree.get_children(iid):
            self._forget_node(c)
        self.nodes.pop(iid, None)
        self._placeholders.discard(iid)

    def items(self):
        """項目を、set_items と同じ書き方のリストで返す（まだ読んでいない子は None）"""
        return [self._export(i) for i in self._kids("")]

    def _parse(self, item):
        """書き方を確かめて、(文字, 値, 辞書で書いたか, [子]) にする"""
        if isinstance(item, str):
            return (item, None, False, [], None)
        if isinstance(item, dict):
            if not isinstance(item.get("text"), str):
                raise ValueError(f'ツリーの項目の辞書には、文字 "text" を書いてください: {item!r}')
            children = item.get("children", [])
            if children is not None and not isinstance(children, list | tuple):
                raise ValueError(
                    f'ツリーの項目の "children" は、項目のリストか None にしてください: {item!r}'
                )
            icon = item.get("icon")
            if icon is not None:
                self._icon(icon, item)  # 読めるかを、入れ替える前に確かめる
            children = self._parse_children(children, item)
            return (item["text"], item.get("value"), True, children, icon)
        if (
            isinstance(item, list | tuple)
            and len(item) == 2
            and isinstance(item[0], str)
            and (item[1] is None or isinstance(item[1], list | tuple))
        ):
            return (item[0], None, False, self._parse_children(item[1], item), None)
        raise ValueError(
            'ツリーの項目は、文字（"りんご"）か、(文字, [子の項目]) か、'
            f'辞書（{{"text": ..., "value": ..., "children": [...]}}）で書いてください: {item!r}'
        )

    def _parse_children(self, children, item):
        """子のリスト。None（あとで読む）はそのまま。読む関数（on_<id>_open）が無ければエラー"""
        if children is None:
            if self._on_open is None:
                raise ValueError(
                    f"子を「あとで読む」（None）項目がありますが、開いたときに中身を入れる "
                    f"{self._open_name}(ui) が handlers にありません: {item!r}"
                )
            return None
        return [self._parse(c) for c in children]

    def _insert(self, parent, parsed, loaded=None):
        """項目を入れる。loaded（パス → (値, 子)）は、もう読んであった項目"""
        text, value, as_dict, children, icon = parsed
        if icon is None:
            iid = self.tree.insert(parent, "end", text=text)
        else:
            iid = self.tree.insert(parent, "end", text=text, image=self._icon(icon))
        self.nodes[iid] = {"text": text, "value": value, "dict": as_dict, "lazy": False}
        self.nodes[iid]["icon"] = icon
        if children is None and loaded:
            old_value, old_children = loaded.get(self.path_of(iid), (None, None))
            if old_children is not None and old_value == value:
                children = old_children
        if children is None:  # 仮の子を入れて、開ける印（▷）を出す
            self.nodes[iid]["lazy"] = True
            self._placeholders.add(self.tree.insert(iid, "end", text=""))
            return
        for c in children:
            self._insert(iid, c, loaded)

    def _export(self, iid):
        node = self.nodes[iid]
        if node["lazy"]:
            children = None
        else:
            children = [self._export(c) for c in self._kids(iid)]
        if node["dict"]:
            out = {"text": node["text"]}
            if node["value"] is not None:
                out["value"] = node["value"]
            if node["icon"] is not None:
                out["icon"] = node["icon"]
            if children or children is None:
                out["children"] = children
            return out
        if children is None:
            return (node["text"], None)
        return (node["text"], children) if children else node["text"]

    def _icon(self, path, item=None):
        """アイコンの画像（読んだものは使い回す）。読めなければ ValueError。
        行より背の高い画像なら、行を高くする（画像が切れないように）"""
        if not isinstance(path, str) or not path:
            raise ValueError(f'ツリーの項目の "icon" は、画像のファイル名にしてください: {item!r}')
        full = path
        if self._base_dir and not os.path.isabs(full):
            full = os.path.join(self._base_dir, full)
        if full in self._icons:
            return self._icons[full]
        try:
            img = load_photo(self.tree, full)
        except OSError:
            raise ValueError(f"ツリーのアイコンの画像のファイルがありません: {path}") from None
        except tk.TclError:
            raise ValueError(
                f"ツリーのアイコンを、画像として読めません（PNG・GIF にしてください）: {path}"
            ) from None
        # 右に透明なすき間を足す（ttk のツリーは、アイコンと文字の間を空けないので）
        padded = tk.PhotoImage(master=self.tree, width=img.width() + ICON_GAP, height=img.height())
        padded.tk.call(padded, "copy", img, "-to", 0, 0)
        self._icons[full] = padded
        self._fit_rows(img.height())
        return padded

    def _fit_rows(self, height):
        """行の高さを、高さ height の画像が収まるようにする（今の高さで足りていれば変えない）"""
        style = ttk.Style(self)
        name = self.tree.cget("style") or "Treeview"
        try:
            now = int(style.lookup(name, "rowheight") or 0)
        except ValueError:
            now = 0
        if not now:
            now = tkfont.nametofont("TkDefaultFont").metrics("linespace") + 2
        if height + 2 <= now:
            return
        own = f"Hougan{id(self)}.Treeview"  # このツリーだけの見た目（ほかのツリーは変えない）
        style.configure(own, rowheight=height + 2)
        self.tree.configure(style=own)

    def _kids(self, iid):
        """項目 iid の子（仮の子は除く）"""
        return [c for c in self.tree.get_children(iid) if c not in self._placeholders]

    # --- 開いたとき --------------------------------------------------------------

    def _opening(self, _=None):
        """使う人が項目を開いた: on_<id>_open(ui) を呼ぶ（その中で set_children を呼べば、
        開いた項目の中身が入る）。プログラムから開いたとき（open）は呼ばれない"""
        iid = self.tree.focus()
        if not iid or iid not in self.nodes:
            return
        self._opened = iid
        if self._on_open:
            self._on_open()

    @property
    def opened_path(self):
        iid = self._opened
        return list(self.path_of(iid)) if iid in self.nodes else None

    @property
    def opened_value(self):
        iid = self._opened
        return self.nodes[iid]["value"] if iid in self.nodes else None

    def is_loaded(self, path):
        """項目の子を読んであるか
        （「あとで読む」（None）で入れて、まだ set_children していなければ False）"""
        return not self.nodes[self._need(path)]["lazy"]

    # --- 項目を指す ----------------------------------------------------------------

    def _all(self, parent=""):
        """項目の id（上から順。子も）"""
        for i in self._kids(parent):
            yield i
            yield from self._all(i)

    def path_of(self, iid):
        """項目の id → パス（文字のタプル）"""
        path = []
        while iid:
            path.append(self.nodes[iid]["text"])
            iid = self.tree.parent(iid)
        return tuple(reversed(path))

    def _find(self, path):
        """パス（文字のリスト。文字 1 つなら、上から探して最初にその文字の項目）→ 項目の id"""
        if isinstance(path, str):
            return next((i for i in self._all() if self.nodes[i]["text"] == path), None)
        iid = ""
        for name in path:
            iid = next(
                (c for c in self._kids(iid) if self.nodes[c]["text"] == str(name)),
                None,
            )
            if iid is None:
                return None
        return iid or None

    def _need(self, path):
        iid = self._find(path)
        if iid is None:
            raise ValueError(f"ツリーに、その項目がありません: {path!r}")
        return iid

    # --- 選ぶ ----------------------------------------------------------------------

    def _chosen(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    @property
    def selected_path(self):
        iid = self._chosen()
        return list(self.path_of(iid)) if iid else None

    @property
    def selected_value(self):
        iid = self._chosen()
        return self.nodes[iid]["value"] if iid else None

    @property
    def selected_text(self):
        iid = self._chosen()
        return self.nodes[iid]["text"] if iid else ""

    def select(self, path):
        """項目を選ぶ（親を開いて見えるようにする）。None か、無い項目なら選択を外す。
        path はパス（["果物", "りんご"]）か、文字 1 つ（上から探して最初の項目）"""
        iid = self._find(path) if path is not None else None
        self._select_iid(iid)

    def _select_iid(self, iid):
        def change():
            if iid:
                self._show(iid)
                self.tree.selection_set(iid)
                self.tree.focus(iid)
            elif self.tree.selection():
                self.tree.selection_remove(*self.tree.selection())

        self._quietly(change)

    def _show(self, iid):
        parent = self.tree.parent(iid)
        while parent:
            self.tree.item(parent, open=True)
            parent = self.tree.parent(parent)
        self.tree.see(iid)

    # --- 開く・閉じる・消す ----------------------------------------------------------

    def open(self, path):
        """項目を開く（親も開いて見えるようにする）。on_<id>_open は呼ばないので、
        まだ読んでいない項目は、先に set_children で中身を入れておく"""
        iid = self._need(path)
        if self.nodes[iid]["lazy"]:
            raise ValueError(
                f"ツリーの項目 {list(self.path_of(iid))!r} の中身をまだ読んでいません。"
                "先に set_children で中身を入れてから開いてください"
            )
        self._show(iid)
        self.tree.item(iid, open=True)

    def close(self, path):
        """項目を閉じる"""
        self.tree.item(self._need(path), open=False)

    def is_open(self, path):
        return bool(self.tree.item(self._need(path), "open"))

    def open_all(self):
        """全部開く（子をまだ読んでいない項目は開かない）"""
        for i in self._all():
            if not self.nodes[i]["lazy"]:
                self.tree.item(i, open=True)

    def close_all(self):
        for i in self._all():
            self.tree.item(i, open=False)

    def remove(self, path=None):
        """項目を消す（子も一緒に）。path を省くと、選んでいる項目
        （同じ文字の項目が並んでいても、選んでいるものを消す）"""
        iid = self._chosen() if path is None else self._need(path)
        if iid is None:
            return

        def change():
            self._forget_node(iid)
            self.tree.delete(iid)

        self._quietly(change)

    def _clicked(self, y):
        """マウスの位置 y の項目を、選んだことにする（右クリック用。on_<id> は呼ばない）"""
        self._select_iid(self.tree.identify_row(y) or None)

    def _active(self):
        return "disabled" not in self.tree.state()


def _notebook_style(widget):
    """タブ（ttk.Notebook）の見た目の名前。
    macOS の見た目（aqua）は、ページを角丸の箱で囲み、その内側と周りに大きな余白（左右 27px ほど、
    下 26px ほど）を取るので、方眼どおりに置いた部品が入りきらず、スクロールバーが出てしまう。
    macOS では、箱の代わりに、ほかの OS と同じ 1px の枠線の見た目にする（見出しは macOS のまま）"""
    if widget.tk.call("tk", "windowingsystem") != "aqua":
        return "TNotebook"
    name = "Hougan.TNotebook"
    style = ttk.Style(widget)
    if "Hougan.client" not in style.element_names():  # 枠線の部品は、1 度だけ作れる
        style.element_create("Hougan.client", "from", "default", "client")
    style.layout(name, [("Hougan.client", {"sticky": "nswe"})])
    style.configure(name, padding=0, borderwidth=1)
    return name


def _right_button(widget):
    """右ボタンを押したイベントの書き方（macOS は 2 番、ほかは 3 番のボタン）"""
    aqua = widget.tk.call("tk", "windowingsystem") == "aqua"
    return "<ButtonPress-2>" if aqua else "<ButtonPress-3>"


def resolve_path(ui, path):
    """path がレイアウトのファイルからの相対パスなら、レイアウトのフォルダからのパスにする"""
    if ui.layout_path and path and not os.path.isabs(path):
        return os.path.join(os.path.dirname(os.path.abspath(ui.layout_path)), path)
    return path


MAX_DENOMINATOR = 8  # 画像の倍率を分数で表すときの、分母のいちばん大きい数
MAX_ZOOM_PIXELS = 4_000_000  # 拡大した途中の画像の画素数の上限（重くならないように）


def fit_scale(iw, ih, w, h):
    """iw×ih の画像を w×h の枠に収める倍率を、分数 (分子, 分母) で返す。
    tkinter の画像は整数倍の拡大（zoom）と縮小（subsample）しかできないので、先に分子の倍に
    拡大してから分母の分の 1 に縮小して、分数倍にする（scaled）。次の候補から、いちばん大きい
    倍率を選ぶ（同じなら分母が小さい方）:
    - 縮小で端数が切り上がっても、枠からはみ出さない
    - 拡大した途中の画像が MAX_ZOOM_PIXELS を超えない（1/n 倍は拡大しないので、いつでも選べる）"""

    def size(a, b):
        return -(-iw * a // b), -(-ih * a // b)  # subsample は端数を切り上げる

    best = (1, max(1, -(-iw // w), -(-ih // h)))  # 1/n 倍なら、必ず収まる
    for b in range(1, MAX_DENOMINATOR + 1):
        a = math.floor(min(w / iw, h / ih) * b + 1e-9)
        while a > 1 and (size(a, b)[0] > w or size(a, b)[1] > h):
            a -= 1
        if a < 1 or (a > 1 and iw * a * ih * a > MAX_ZOOM_PIXELS):
            continue
        if a * best[1] > best[0] * b:  # a/b の方が大きい
            best = (a, b)
    a, b = best
    g = math.gcd(a, b)
    return a // g, b // g


def scaled(img, a, b):
    """画像 img を a/b 倍にした画像（先に a 倍に拡大してから、1/b に縮小する）"""
    if a == b:
        return img
    if a > 1:
        img = img.zoom(a)
    return img.subsample(b) if b > 1 else img


class ImageView(tk.Label):
    """画像の部品。画像（PNG・GIF）を枠に収まるように拡大・縮小し、真ん中に出す。
    path: 今出している画像のファイル名（レイアウトや ui.set で指定したまま）"""

    def __init__(self, parent, ui, on_click):
        super().__init__(parent, anchor="center", borderwidth=0)
        self.ui = ui
        self.path = ""
        self.original = None  # 読み込んだままの画像
        self.shown = None  # 枠に合わせて出している画像（持っていないと消える）
        self._fitted = None  # 今の (枠の幅, 高さ)
        self.bind("<Configure>", self._fit)
        self.on_click = on_click
        self.bind("<Button-1>", self._click)

    def _click(self, _=None):
        """クリックされた: on_<id>(ui) を呼ぶ（ui.disable 中は呼ばない）"""
        if str(self.cget("state")) != "disabled":
            self.on_click()

    def load(self, path, strict=False):
        """画像 path を出す（"" なら何も出さない）。読めなければ、strict なら ValueError、
        そうでなければ代わりに「画像を読めません」と出す"""
        path = str(path)
        img = None
        if path:
            try:
                img = load_photo(self, resolve_path(self.ui, path))
            except (tk.TclError, OSError) as e:
                if strict:
                    raise ValueError(
                        f"画像を読めません: {path}（読めるのは PNG・GIF）: {e}"
                    ) from None
                self.configure(image="", text=f"画像を読めません\n{path}", fg="#a00")
        # 前の画像（shown）は、ラベルが新しい画像に切り替わるまで持っておく
        # （先に手放すと、ラベルが出している画像を Python が消してしまう）
        self.path, self.original, self._fitted = path, img, None
        if img is None:
            if not path:
                self.configure(image="", text="")
            self.shown = None
        self._fit()

    def _fit(self, _=None):
        """枠の大きさに合わせて、画像を拡大・縮小し直す"""
        if self.original is None:
            return
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:  # まだ置かれていない
            w, h = self.original.width(), self.original.height()
        if self._fitted == (w, h):
            return
        a, b = fit_scale(self.original.width(), self.original.height(), w, h)
        img = scaled(self.original, a, b)
        # ラベルに画像を設定すると、その場で <Configure> が届いて _fit が入れ子で呼ばれることがある
        # （本物の画面）。先に覚えておけば、入れ子の方は「合わせ済み」ですぐ戻る。
        # 後で覚えると、入れ子の方が作ってラベルに出した画像を、ここで上書きして消してしまう
        self.shown, self._fitted = img, (w, h)
        self.configure(image=img, text="")


def _modifiers(widget, state):
    """イベントの state から (shift, ctrl, alt) を読む。macOS では ctrl は ⌘、alt は Option"""
    system = widget.tk.call("tk", "windowingsystem")
    if system == "aqua":
        ctrl, alt = state & 0x8, state & 0x10
    elif system == "win32":
        ctrl, alt = state & 0x4, state & 0x20000
    else:
        ctrl, alt = state & 0x4, state & 0x8
    return bool(state & 0x1), bool(ctrl), bool(alt)


def load_photo(master, path):
    """画像のファイル path（PNG・GIF）を読んで tk.PhotoImage にする。
    ファイルは Python で読み、中身を Tk に渡す（Tk にファイル名を渡して読ませると、
    Windows では中身の無い TclError で読めないことがあったため）。
    ファイルが無い・読めないときは OSError、画像として読めないときは tk.TclError"""
    with open(path, "rb") as f:
        data = f.read()
    return tk.PhotoImage(master=master, data=base64.b64encode(data).decode("ascii"))


class CanvasArea:
    """キャンバス部品の、handlers 向けの窓口（ui.canvas(id) で取り出す）。
    座標は px で、左上が (0, 0)。描く関数は、描いたものの番号を返す（move / delete などに使う）。
    描いたものを指すところには、番号のほか、描くときに付けた名札（tag）も書ける（その名札のもの全部）。
    色は "black" "red" や "#ff8800" のように書く。
    tk: tkinter の tk.Canvas そのもの（ここに無いことをしたいときに直接使う）
    mouse: いちばん最近のマウスの位置 (x, y)
    prev_mouse: その 1 つ前の位置（押したときは mouse と同じ）
    shift / ctrl / alt: いちばん最近のマウスの操作のとき、そのキーを押していたか
    wheel: いちばん最近のホイールの向き（奥へ回すと 1、手前へ回すと -1）

    描く範囲をキャンバスより広くしたり（set_scroll_area）、拡大・縮小したり（set_zoom）できる。
    そのときも、座標はいつも「描いたときの座標」のまま（マウスの位置も、描いたものの位置も）。
    スクロールや拡大の分は、ここで換算する"""

    KINDS = {"rectangle": "rect", "line": "line", "oval": "oval", "text": "text", "image": "image"}

    ZOOM_RANGE = (0.1, 10.0)  # 拡大・縮小できる倍率

    def __init__(self, canvas, base_dir=None, fire=None, has=None, bars=None):
        self.tk = canvas
        self.mouse = None
        self.prev_mouse = None
        self.shift = self.ctrl = self.alt = False
        self.wheel = 0
        self._fire = fire  # fire(event=...) で on_<id> / on_<id>_<event> を呼ぶ
        self._has = has  # has(event) で on_<id>_<event> が handlers にあるか
        self._base_dir = base_dir  # 画像のファイル名を、この場所からの相対パスとして読む
        self._images = {}  # 描いた画像の番号 -> PhotoImage（持っていないと画像が消える）
        self._z = 1.0  # 拡大の倍率
        self._area = None  # 描く範囲 (幅, 高さ)（描いたときの座標）。None ならキャンバスの大きさ
        self._bars = bars  # (縦, 横) のスクロールバー。描く範囲を決めたときだけ出す
        self._base = {}  # 描いたものの番号 -> 倍率 1 のときの太さ・文字の大きさ

    # --- 座標の換算（描いたときの座標 <-> キャンバスの中の座標） ----------------------

    def _out(self, v):
        """キャンバスの中の座標を、描いたときの座標にする"""
        if self._z == 1:
            return v
        r = v / self._z
        return int(r) if r == int(r) else round(r, 2)

    def _font(self, size):
        """文字の大きさ size（None なら既定）の、今の倍率でのフォント"""
        if size is None and self._z == 1:
            return None
        if size is None:
            size = abs(tkfont.nametofont("TkDefaultFont", root=self.tk).actual("size"))
        return ("", max(1, round(size * self._z)))

    def _remember(self, item, **base):
        self._base.setdefault(item, {}).update(base)
        return item

    # --- マウス ------------------------------------------------------------

    def _active(self):
        return str(self.tk.cget("state")) != "disabled"  # ui.disable 中は呼ばない

    def _on_mouse(self, event, x, y, state=0):
        """マウスのボタンを押した（event=""）・押したまま動かした（"drag"）・離した（"release"）・
        ダブルクリックした（"double"）・右ボタンを押した（"right"）・ボタンを押さずに動かした（"move"）。
        位置と修飾キーを覚えてから on_<id>(ui) / on_<id>_<event>(ui) を呼ぶ。
        ボタンを押したときは、キャンバスにカーソルを移す
        （Delete・矢印などの on_key_<キー> が、キャンバスを押したあとに呼ばれるように）"""
        if not self._active():
            return
        if event in ("", "double", "right"):
            self.tk.focus_set()
        # 画面の中の位置を、スクロールと拡大の分を戻して、描いたときの座標にする
        x = round(self.tk.canvasx(x) / self._z)
        y = round(self.tk.canvasy(y) / self._z)
        self.prev_mouse = self.mouse if event in ("drag", "release", "move") else (x, y)
        if self.prev_mouse is None:
            self.prev_mouse = (x, y)
        self.mouse = (x, y)
        self.shift, self.ctrl, self.alt = _modifiers(self.tk, state)
        if self._fire:
            self._fire(event=event)

    def _on_wheel(self, x, y, step, state=0):
        """ホイールを回した（step: 奥へ 1、手前へ -1）。on_<id>_wheel(ui) があれば呼び、
        ほかの部品（画面のスクロール）には渡さない。無ければ、描く範囲を決めていればキャンバスを
        スクロールし（Shift を押していれば横）、決めていなければ画面のスクロールに任せる"""
        if not self._active():
            return None
        if self._has and self._has("wheel"):
            self.wheel = step
            self._on_mouse("wheel", x, y, state)
            return "break"
        if self._area is not None:
            self._scroll_units(step, _modifiers(self.tk, state)[0])
            return "break"
        return None

    def _scroll_units(self, step, sideways):
        (self.tk.xview_scroll if sideways else self.tk.yview_scroll)(-step, "units")

    def scroll_wheel(self):
        """on_<id>_wheel の中で呼ぶと、on_<id>_wheel が無いときと同じように、
        回した分だけスクロールする（Shift を押していれば横）。
        描く範囲（set_scroll_area）を決めていなければ何もしない。
        Ctrl のときだけ拡大・縮小し、ほかはふだんどおりスクロールする、などに使う"""
        if self._area is not None and self.wheel:
            self._scroll_units(self.wheel, self.shift)

    @property
    def size(self):
        """キャンバスの今の大きさ (幅, 高さ)（画面の px）。ウィンドウを広げると変わる"""
        return self.tk.winfo_width(), self.tk.winfo_height()

    # --- スクロールと拡大・縮小 ------------------------------------------------

    @property
    def scroll_area(self):
        """描く範囲 (幅, 高さ)。set_scroll_area で決めていなければ None"""
        return self._area

    def set_scroll_area(self, width, height=None):
        """描く範囲を (0, 0)〜(width, height) にし、スクロールバーを出す
        （キャンバスより広く描ける）。
        width に None を書くと元に戻す（描く範囲はキャンバスの大きさ。スクロールバーも消す）"""
        if width is None:
            self._area = None
            self.tk.xview_moveto(0)
            self.tk.yview_moveto(0)
        else:
            if height is None or width <= 0 or height <= 0:
                raise ValueError("描く範囲は、0 より大きい幅と高さで書いてください")
            self._area = (width, height)
        self._update_region()
        if self._bars:
            vbar, hbar = self._bars
            if self._area is None:
                vbar.grid_remove()
                hbar.grid_remove()
            else:
                vbar.grid(row=0, column=1, sticky="ns")
                hbar.grid(row=1, column=0, sticky="ew")

    def _update_region(self):
        if self._area is None:
            self.tk.configure(scrollregion="")
        else:
            w, h = self._area
            self.tk.configure(scrollregion=(0, 0, w * self._z, h * self._z))

    @property
    def view(self):
        """いま見えている範囲 (x0, y0, x1, y1)（描いたときの座標）"""
        x0, y0 = self.tk.canvasx(0), self.tk.canvasy(0)
        w, h = self.size
        return tuple(self._out(v) for v in (x0, y0, x0 + w, y0 + h))

    def scroll_to(self, x, y):
        """見えている範囲の左上が (x, y) になるようにスクロールする（描く範囲の端で止まる）。
        描く範囲を決めていなければ何もしない"""
        if self._area is None:
            return
        w, h = self._area
        self.tk.xview_moveto(max(0.0, x / w))
        self.tk.yview_moveto(max(0.0, y / h))

    def scroll_by(self, dx, dy):
        """見えている範囲を (dx, dy) だけずらす（描いたときの座標で）"""
        x0, y0, _, _ = self.view
        self.scroll_to(x0 + dx, y0 + dy)

    @property
    def zoom(self):
        """拡大の倍率（1 なら等倍）"""
        return self._z

    def set_zoom(self, scale, x=None, y=None):
        """拡大・縮小する（scale は 0.1〜10。2 なら 2 倍）。線の太さ・文字の大きさも変わる
        （画像は、位置だけ変わり、大きさは変わらない）。
        描く範囲を決めているときは、点 (x, y) が画面の同じ場所に残るようにスクロールする
        （ホイールで拡大するときにマウスの位置を書く。書かなければ見えている範囲の真ん中）"""
        lo, hi = self.ZOOM_RANGE
        scale = float(scale)
        if not lo <= scale <= hi:
            raise ValueError(f"倍率は {lo} から {hi:g} までにしてください: {scale:g}")
        old = self._z
        if scale == old:
            return
        if x is None or y is None:
            x0, y0, x1, y1 = self.view
            x = (x0 + x1) / 2 if x is None else x
            y = (y0 + y1) / 2 if y is None else y
        # (x, y) の、見えている範囲の左上からの位置（画面の px）。拡大のあとも同じにする
        px, py = x * old - self.tk.canvasx(0), y * old - self.tk.canvasy(0)
        self.tk.scale("all", 0, 0, scale / old, scale / old)
        self._z = scale
        for item, base in self._base.items():
            opts = {}
            if "width" in base:
                opts["width"] = base["width"] * scale
            if base.get("dash"):
                opts["dash"] = self._tk_dash(base["dash"])
            if "size" in base:
                opts["font"] = self._font(base["size"])
            if opts:
                self.tk.itemconfigure(item, **opts)
        self._update_region()
        if self._area is not None:
            self.scroll_to((x * scale - px) / scale, (y * scale - py) / scale)

    # --- 描く --------------------------------------------------------------

    def _tags(self, tag):
        if tag is None:
            return ()
        return (tag,) if isinstance(tag, str) else tuple(tag)

    DASH = (4, 3)  # dash=True のときの破線（線の長さ, すき間の長さ。px）

    @classmethod
    def _dash(cls, dash):
        """dash（None・False なら実線、True なら DASH、(線, すき間, ...) の長さ）を、
        長さの組にする（実線は ()）"""
        if dash is None or dash is False:
            return ()
        if dash is True:
            return cls.DASH
        if isinstance(dash, (str, bytes)) or not hasattr(dash, "__iter__"):
            raise TypeError(
                "dash は True か、(線の長さ, すき間の長さ) のような数の組で書いてください: "
                + repr(dash)
            )
        dash = tuple(dash)
        if (
            not dash
            or len(dash) % 2
            or not all(
                isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 255
                for v in dash
            )
        ):
            raise ValueError(
                "dash は、(線の長さ, すき間の長さ) を繰り返した 1〜255 の数の組で書いてください"
                f"（(4, 3) や (6, 2, 2, 2) など）: {dash!r}"
            )
        return dash

    def _tk_dash(self, dash):
        """破線の長さの組を、いまの倍率の Tk の dash にする（実線は ""）"""
        return tuple(min(255, max(1, round(v * self._z))) for v in dash) if dash else ""

    def line(self, *xy, color="black", width=2, dash=None, tag=None):
        """線を引く。xy は x0, y0, x1, y1（さらに点を続けると折れ線）。
        dash=True で破線（(線の長さ, すき間の長さ) の px でも書ける）"""
        dash = self._dash(dash)
        item = self.tk.create_line(
            *(v * self._z for v in xy),
            fill=color,
            width=width * self._z,
            dash=self._tk_dash(dash),
            capstyle="butt" if dash else "round",  # 丸いと、すき間が埋まる
            joinstyle="round",
            tags=self._tags(tag),
        )
        return self._remember(item, width=width, dash=dash)

    def rect(self, x0, y0, x1, y1, color="black", fill="", width=1, dash=None, tag=None):
        """四角を描く（fill に色を書くと中を塗る。dash=True で枠を破線に）"""
        z, dash = self._z, self._dash(dash)
        item = self.tk.create_rectangle(
            x0 * z, y0 * z, x1 * z, y1 * z, outline=color, fill=fill, width=width * z,
            dash=self._tk_dash(dash), tags=self._tags(tag),
        )  # fmt: skip
        return self._remember(item, width=width, dash=dash)

    def oval(self, x0, y0, x1, y1, color="black", fill="", width=1, dash=None, tag=None):
        """(x0, y0)〜(x1, y1) の四角に収まる丸を描く
        （fill に色を書くと中を塗る。dash=True で枠を破線に）"""
        z, dash = self._z, self._dash(dash)
        item = self.tk.create_oval(
            x0 * z, y0 * z, x1 * z, y1 * z, outline=color, fill=fill, width=width * z,
            dash=self._tk_dash(dash), tags=self._tags(tag),
        )  # fmt: skip
        return self._remember(item, width=width, dash=dash)

    def text(self, x, y, text, color="black", size=None, anchor="nw", width=None, tag=None):
        """文字を書く。(x, y) は anchor の位置（"nw" なら左上、"center" なら真ん中）。
        width（px）を書くと、その幅で折り返す"""
        opts = {} if width is None else {"width": width * self._z}
        item = self.tk.create_text(
            x * self._z, y * self._z, text=str(text), fill=color, font=self._font(size),
            anchor=anchor, tags=self._tags(tag), **opts,
        )  # fmt: skip
        if width is None:
            return self._remember(item, size=size)
        return self._remember(item, size=size, width=width)  # 拡大すると、折り返す幅も広がる

    def image(self, x, y, path, anchor="nw", tag=None):
        """画像（PNG・GIF）を置く。path はレイアウトのファイルからの相対パスでもよい"""
        if self._base_dir and not os.path.isabs(path):
            path = os.path.join(self._base_dir, path)
        img = load_photo(self.tk, path)
        item = self.tk.create_image(
            x * self._z, y * self._z, image=img, anchor=anchor, tags=self._tags(tag)
        )
        self._images[item] = img
        return item

    # --- 描いたものを扱う ------------------------------------------------------

    def move(self, item, dx, dy):
        """描いたもの item を (dx, dy) だけ動かす"""
        self.tk.move(item, dx * self._z, dy * self._z)

    def move_to(self, item, x, y):
        """描いたもの item を、囲む四角（bbox）の左上が (x, y) になるように動かす"""
        box = self.tk.bbox(item)
        if box:
            self.tk.move(item, x * self._z - box[0], y * self._z - box[1])

    def coords(self, item, *xy):
        """xy が無ければ、描いたもの item の位置（rect なら [x0, y0, x1, y1]）を返す。
        あれば位置をそれに変える（四角や丸の大きさを変える・線の点を変えるのに使う）"""
        if xy:
            self.tk.coords(item, *(v * self._z for v in xy))
            return None
        return [self._out(v) for v in self.tk.coords(item)]

    def bbox(self, item):
        """描いたもの item を囲む四角 (x0, y0, x1, y1)。無ければ None"""
        box = self.tk.bbox(item)
        return tuple(self._out(v) for v in box) if box else None

    def kind(self, item):
        """描いたもの item の種類（"line" "rect" "oval" "text" "image"）。無ければ None"""
        t = self.tk.type(item)
        return self.KINDS.get(t, t) if t else None

    def change(self, item, color=None, fill=None, width=None, text=None, size=None, dash=None):
        """描いたもの item の色・塗り・太さ・文字・文字の大きさ・破線を変える
        （書いたものだけ変える。破線をやめて実線にするときは dash=False）"""
        if dash is not None:
            dash = self._dash(dash)
        for i in self.tk.find_withtag(item):
            k = self.kind(i)
            opts = {}
            if color is not None and k in ("line", "text"):
                opts["fill"] = color
            if color is not None and k in ("rect", "oval"):
                opts["outline"] = color
            if fill is not None and k in ("rect", "oval"):
                opts["fill"] = fill
            if width is not None and k in ("line", "rect", "oval"):
                opts["width"] = width * self._z
                self._remember(i, width=width)
            if dash is not None and k in ("line", "rect", "oval"):
                opts["dash"] = self._tk_dash(dash)
                if k == "line":
                    opts["capstyle"] = "butt" if dash else "round"
                self._remember(i, dash=dash)
            if text is not None and k == "text":
                opts["text"] = str(text)
            if size is not None and k == "text":
                opts["font"] = self._font(size)
                self._remember(i, size=size)
            if opts:
                self.tk.itemconfigure(i, **opts)

    def style(self, item):
        """描いたもの item の色などを辞書で返す（change に書けるものと同じ名前）"""
        k = self.kind(item)
        get = lambda o: self.tk.itemcget(item, o)  # noqa: E731
        base = self._base.get(self.tk.find_withtag(item)[0], {}) if self.items(item) else {}
        width = base.get("width", float(get("width") or 0) / self._z) if k != "text" else None
        dash = base.get("dash") or False
        if k in ("rect", "oval"):
            return {
                "color": get("outline"),
                "fill": get("fill"),
                "width": float(width),
                "dash": dash,
            }
        if k == "line":
            return {"color": get("fill"), "width": float(width), "dash": dash}
        if k == "text":
            size = base.get("size") or round(
                abs(tkfont.Font(root=self.tk, font=get("font")).actual("size")) / self._z
            )
            return {"color": get("fill"), "text": get("text"), "size": size}
        return {}

    def to_front(self, item):
        """描いたもの item をいちばん手前に出す"""
        self.tk.tag_raise(item)

    def to_back(self, item):
        """描いたもの item をいちばん奥にやる"""
        self.tk.tag_lower(item)

    def item_at(self, x, y):
        """(x, y) にある描いたもののうち、いちばん手前のものの番号。無ければ None。
        中を塗っていない四角・丸は、枠の線の上だけで見つかる"""
        found = self.items_at(x, y)
        return found[0] if found else None

    def items_at(self, x, y):
        """(x, y) にある描いたものの番号のリスト（手前のものから）"""
        x, y = x * self._z, y * self._z
        return list(reversed(self.tk.find_overlapping(x, y, x, y)))

    def items_in(self, x0, y0, x1, y1):
        """四角 (x0, y0)〜(x1, y1) にすっぽり入っている描いたものの番号のリスト（描いた順）"""
        x0, x1 = sorted((x0 * self._z, x1 * self._z))
        y0, y1 = sorted((y0 * self._z, y1 * self._z))
        return list(self.tk.find_enclosed(x0, y0, x1, y1))

    def items(self, tag=None):
        """描いたものの番号のリスト（描いた順）。tag を書くと、その名札のものだけ"""
        return list(self.tk.find_withtag(tag) if tag else self.tk.find_all())

    def tags_of(self, item):
        """描いたもの item に付いている名札のリスト"""
        return [t for t in self.tk.gettags(item) if t != "current"]

    def add_tag(self, item, tag):
        """描いたもの item に名札 tag を付ける"""
        self.tk.addtag_withtag(tag, item)

    def remove_tag(self, item, tag):
        """描いたもの item から名札 tag を外す"""
        self.tk.dtag(item, tag)

    def delete(self, item):
        """描いたもの item を消す"""
        for i in self.tk.find_withtag(item):
            self._images.pop(i, None)
            self._base.pop(i, None)
        self.tk.delete(item)

    def clear(self):
        """全部消す"""
        self.tk.delete("all")
        self._images.clear()
        self._base.clear()


def _is_int_input(text):
    """数値入力に打てるのは、整数とその途中（空・「-」だけ）"""
    return text in ("", "-") or text.lstrip("-").isdigit() and text.count("-") <= 1


def build_panel(parent, panel, cell, ui, handlers):
    """parent の上にパネルの部品を並べる。
    伸びる列・行（grow_cols / grow_rows）があれば、parent の大きさが変わるたびに並べ直す"""
    placed = [(wd, make_widget(parent, wd, cell, ui, handlers)) for wd in panel["widgets"]]
    gx, gy = core.grow_list(panel, "cols"), core.grow_list(panel, "rows")
    cols, rows = panel["cols"], panel["rows"]

    if not (gx or gy):
        return  # 伸びないパネルは make_widget が置いたまま

    def layout(e):
        xs = core.track_edges(cols, cell, gx, e.width - cols * cell)
        ys = core.track_edges(rows, cell, gy, e.height - rows * cell)
        for wd, w in placed:
            _place(w, core.widget_rect(wd, xs, ys, cell))

    parent.bind("<Configure>", layout, add="+")


def _reach(panel, cell):
    """パネルの中に置いた部品が届いている所 (右端, 下端)（px。部品の周りの余白は除く）"""
    ws = panel["widgets"]
    right = max(((wd["x"] + wd["w"]) * cell - PAD for wd in ws), default=0)
    bottom = max(((wd["y"] + wd["h"]) * cell - PAD for wd in ws), default=0)
    return right, bottom


def _place(w, rect):
    """部品を rect（x, y, 幅, 高さ。px）に置く。ui.hide で隠している部品は、位置だけ覚えて置かない
    （ui.show で、覚えた位置に出す）。周りに PAD の余白を空ける。
    パネル・タブ（hougan_flush）は余白を空けず、マス目いっぱいに置く
    （中の部品の周りの余白を枠線に重ねて、中を部品で埋めてもはみ出さないように）"""
    w.hougan_rect = rect
    if getattr(w, "hougan_hidden", False):
        return
    x, y, ww, hh = rect
    pad = 0 if getattr(w, "hougan_flush", False) else PAD
    w.place(x=x + pad, y=y + pad, width=ww - 2 * pad, height=hh - 2 * pad)


def wrap_to_width(w, width):
    """ラベル・表示欄 w の文字を、幅に合わせて折り返す（高さが 2 マス以上のときに使う）。
    幅は最初は設計どおりの幅（width。px）で、そのあとは大きさが変わるたびに合わせ直す"""
    margin = 2 * int(w.cget("borderwidth")) + 2 * int(w.cget("padx")) + 2

    def rewrap(e):
        w.configure(wraplength=max(1, e.width - margin))

    w.configure(justify="left", wraplength=max(1, width - margin))
    w.bind("<Configure>", rewrap, add="+")
    w.hougan_rewrap = rewrap


class _Build:
    """部品を 1 つ作るのに要るもの（_make_<種類> に渡す）"""

    def __init__(self, parent, wd, cell, ui, handlers):
        self.parent, self.wd, self.cell, self.ui, self.handlers = parent, wd, cell, ui, handlers
        self.type, self.id, self.text = wd["type"], wd["id"], wd.get("text", "")

    def fire(self, *_, event=""):
        """on_<id>(ui)（event があれば on_<id>_<event>(ui)）を呼ぶ。
        ui.set で値を入れている間は呼ばない（handlers の中で同じ部品を書き換えても繰り返さない）"""
        if self.ui.quiet:
            return
        name = f"on_{self.id}_{event}" if event else "on_" + self.id
        fn = getattr(self.handlers, name, None) if self.handlers else None
        if fn:
            try:
                fn(self.ui)
            except Exception as e:
                errors.report_error(self.ui.root, name, e)

    def fire_change(self, *_):
        self.fire(event="change")

    def has_handler(self, name):
        """handlers に、その名前の関数があるか"""
        return bool(self.handlers) and callable(getattr(self.handlers, name, None))

    def base_dir(self):
        """レイアウトのファイルのフォルダ（画像の場所の基準）。ファイルが無ければ None"""
        path = self.ui.layout_path
        return os.path.dirname(os.path.abspath(path)) if path else None

    def sub_area(self, master, sub):
        """入れ子の方眼 sub（パネル・タブの中）を、スクロールできる場所に組み立てる"""
        cell = self.cell
        sa = ScrollArea(
            master,
            sub["cols"] * cell,
            sub["rows"] * cell,
            *core.can_grow(sub),
            _reach(sub, cell),
            PAD,
        )
        build_panel(sa.inner, sub, cell, self.ui, self.handlers)
        return sa


class _Made:
    """_make_<種類> が作ったもの。
    widget: ui.items に入れる部品。var: 値の変数（無ければ None）。
    outer: 画面に置く外側の枠（部品そのものを置くなら None）"""

    def __init__(self, widget, var=None, outer=None):
        self.widget, self.var, self.outer = widget, var, outer


def _auto_bar(bar):
    """スクロールバー bar を、中身が入りきらないときだけ出す（grid で置いたもの）。
    部品の yscrollcommand / xscrollcommand に渡す関数を返す"""

    def set_(first, last):
        bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            bar.grid_remove()  # 全部見えている。grid() で、同じ場所にまた出せる
        else:
            bar.grid()

    return set_


def _text_align(wd):
    """ラベル・表示欄の寄せ方 "align" を、tk.Label の anchor・justify にする"""
    align = wd.get("align", "left")
    if align not in core.ALIGNS:
        align = "left"
    return {"anchor": _ANCHORS[align], "justify": align}


def _make_label(b):
    return _Made(tk.Label(b.parent, text=b.text, **_text_align(b.wd)))


def _make_button(b):
    return _Made(tk.Button(b.parent, text=b.text, command=b.fire))


def _make_entry(b):
    var = tk.StringVar(b.parent, value=b.text)
    w = tk.Entry(b.parent, textvariable=var)
    w.bind("<Return>", b.fire)
    var.trace_add("write", b.fire_change)
    return _Made(w, var)


def _make_display(b):
    var = tk.StringVar(b.parent, value=b.text)
    w = tk.Label(
        b.parent, textvariable=var, bg="white", relief="sunken", borderwidth=1, **_text_align(b.wd)
    )
    return _Made(w, var)


def _make_checkbox(b):
    var = tk.BooleanVar(b.parent, value=False)
    w = tk.Checkbutton(b.parent, text=b.text, variable=var, anchor="w", command=b.fire)
    return _Made(w, var)


def _make_combobox(b):
    items = core.split_items(b.text)
    var = tk.StringVar(b.parent, value=items[0] if items else "")
    w = ttk.Combobox(b.parent, textvariable=var, values=items, state="readonly")
    w.bind("<<ComboboxSelected>>", b.fire)
    return _Made(w, var)


def _make_listbox(b):
    w = tk.Frame(b.parent)
    lb = tk.Listbox(w, exportselection=False)
    sb = ttk.Scrollbar(w, orient="vertical", command=lb.yview)
    lb.configure(yscrollcommand=_auto_bar(sb))
    lb.grid(row=0, column=0, sticky="nsew")
    sb.grid(row=0, column=1, sticky="ns")
    w.grid_rowconfigure(0, weight=1)
    w.grid_columnconfigure(0, weight=1)
    for s in core.split_items(b.text):
        lb.insert("end", s)
    lb.bind("<<ListboxSelect>>", b.fire)
    lb.bind("<Double-Button-1>", lambda _: b.fire(event="double"))
    w.listbox = lb

    def on_right(e):  # 右クリック: その行を選んでから on_<id>_right を呼ぶ
        if str(lb.cget("state")) == "disabled":
            return
        lb.focus_set()
        lb.selection_clear(0, "end")  # プログラムから選んでも <<ListboxSelect>> は起きない
        i = lb.nearest(e.y)  # いちばん近い行（最後の行より下を押しても、最後の行になる）
        box = lb.bbox(i) if lb.size() else None
        if box and box[1] <= e.y < box[1] + box[3]:  # 本当に行の上なら
            lb.selection_set(i)
            lb.activate(i)
        b.fire(event="right")

    w.on_right = on_right  # テストから呼べるように
    lb.bind(_right_button(lb), on_right)
    return _Made(w)


def _make_table(b):
    cols = core.table_columns(b.wd)
    columns = [
        (c.title, None if c.width is None else c.width * b.cell, c.align)  # 幅はマスで書く
        for c in cols
    ]
    w = Table(b.parent, columns, b.fire, [c.edit for c in cols], lambda: b.fire(event="edit"))

    def on_double(e):  # 編集できるセルなら編集を始め、そうでなければ on_<id>_double
        if w.double_clicked(e.x, e.y):
            return
        if w.tree.identify_row(e.y):
            b.fire(event="double")

    w.on_double = on_double  # テストから呼べるように
    w.tree.bind("<Double-Button-1>", on_double)

    def on_right(e):  # 右クリック: その行を選んでから on_<id>_right を呼ぶ
        if "disabled" in w.tree.state():
            return
        w.tree.focus_set()
        row = w.tree.identify_row(e.y)

        def change():
            if row:
                w.tree.selection_set(row)
                w.tree.focus(row)
            elif w.tree.selection():
                w.tree.selection_remove(*w.tree.selection())

        w._quietly(change)  # 選んだことで on_<id> は呼ばない
        b.fire(event="right")

    w.on_right = on_right  # テストから呼べるように
    w.tree.bind(_right_button(w.tree), on_right)
    return _Made(w)


def _make_tree(b):
    open_name = f"on_{b.id}_open"
    on_open = (lambda: b.fire(event="open")) if b.has_handler(open_name) else None
    w = TreeView(b.parent, b.fire, on_open, open_name, base_dir=b.base_dir())
    w.set_items(tree_items_from_text(b.text))

    def on_double(e):  # 項目の上でダブルクリック: on_<id>_double
        if w._active() and w.tree.identify_row(e.y):
            b.fire(event="double")

    def on_right(e):  # 右クリック: その項目を選んでから on_<id>_right を呼ぶ
        if w._active():
            w.tree.focus_set()
            w._clicked(e.y)
            b.fire(event="right")

    w.on_double, w.on_right = on_double, on_right  # テストから呼べるように
    w.tree.bind("<Double-Button-1>", on_double)
    w.tree.bind(_right_button(w.tree), on_right)
    return _Made(w)


def _make_text(b):
    outer = tk.Frame(b.parent)
    tx = tk.Text(outer, wrap="word", width=1, height=1)
    sb = ttk.Scrollbar(outer, orient="vertical", command=tx.yview)
    tx.configure(yscrollcommand=_auto_bar(sb))
    tx.grid(row=0, column=0, sticky="nsew")
    sb.grid(row=0, column=1, sticky="ns")
    outer.grid_rowconfigure(0, weight=1)
    outer.grid_columnconfigure(0, weight=1)
    tx.insert("1.0", b.text)
    tx.edit_modified(False)

    def on_modified(_):
        if tx.edit_modified():  # False に戻したときにも来るので、変わったときだけ
            tx.edit_modified(False)
            b.fire_change()

    tx.bind("<<Modified>>", on_modified)
    return _Made(tx, outer=outer)


def _make_progress(b):
    return _Made(ttk.Progressbar(b.parent, maximum=100))


def _make_radio(b):
    var = tk.StringVar(b.parent)
    w = tk.Frame(b.parent)
    w.rows = b.wd["h"]
    w.disabled = False

    def rebuild(items):
        """項目を並べ直す。縦に並べきれる高さ（マス）なら縦、そうでなければ横"""
        for child in w.winfo_children():
            child.destroy()
        w.items = list(items)
        side = "top" if 1 < len(w.items) <= w.rows else "left"
        state = "disabled" if w.disabled else "normal"  # ui.disable 中は新しい項目も押せない
        for s in w.items:
            tk.Radiobutton(
                w, text=s, value=s, variable=var, anchor="w", command=b.fire, state=state
            ).pack(side=side, anchor="w", padx=(0, 6))
        if var.get() not in w.items:
            var.set(w.items[0] if w.items else "")

    w.rebuild = rebuild
    rebuild(core.split_items(b.text))
    return _Made(w, var)


def _make_spinbox(b):
    lo, hi = core.number_range(b.text)
    var = tk.StringVar(b.parent, value=str(lo))
    w = tk.Spinbox(b.parent, from_=lo, to=hi, increment=1, textvariable=var, command=b.fire)
    w.configure(validate="key", validatecommand=(w.register(_is_int_input), "%P"))
    w.range = (lo, hi)
    w.bind("<Return>", b.fire)
    return _Made(w, var)


def _make_scale(b):
    lo, hi = core.number_range(b.text)
    var = tk.IntVar(b.parent, value=lo)
    w = tk.Scale(
        b.parent, from_=lo, to=hi, orient="horizontal", variable=var, showvalue=b.wd["h"] >= 2
    )
    w.range = (lo, hi)
    w.last = lo  # ui.set で入れた値。スライダーの command は後から呼ばれるので、これで見分ける

    def on_slide(_):
        if var.get() != w.last:
            w.last = var.get()
            b.fire()

    w.configure(command=on_slide)
    return _Made(w, var)


def _make_panel(b):
    # 文字があれば、それを見出しにした枠（LabelFrame）。無ければ、見出しの無い枠
    title = b.text.strip()
    if title:
        w = tk.LabelFrame(b.parent, text=title, relief="groove", borderwidth=2)
    else:
        w = tk.Frame(b.parent, relief="groove", borderwidth=2)
    w.pack_propagate(False)
    b.sub_area(w, b.wd["panel"]).pack(fill="both", expand=True)
    return _Made(w)


def _make_tabs(b):
    w = ttk.Notebook(b.parent, style=_notebook_style(b.parent))
    for tab in b.wd["tabs"]:
        w.add(b.sub_area(w, tab["panel"]), text=tab["title"])
    return _Made(w)


def _make_image(b):
    w = ImageView(b.parent, b.ui, b.fire)
    w.load(b.text.strip())
    return _Made(w)


def _make_canvas(b):
    # キャンバスとスクロールバーを枠に入れる（スクロールバーは、描く範囲を決めたときだけ出す）
    outer = tk.Frame(b.parent)
    outer.grid_rowconfigure(0, weight=1)
    outer.grid_columnconfigure(0, weight=1)
    try:
        w = tk.Canvas(outer, bg=b.text.strip() or "white", highlightthickness=0)
    except tk.TclError:  # 色として読めない文字なら白
        w = tk.Canvas(outer, bg="white", highlightthickness=0)
    w.grid(row=0, column=0, sticky="nsew")
    vbar = ttk.Scrollbar(outer, orient="vertical", command=w.yview)
    hbar = ttk.Scrollbar(outer, orient="horizontal", command=w.xview)
    w.configure(xscrollcommand=hbar.set, yscrollcommand=vbar.set)

    def has(event):
        return b.has_handler(f"on_{b.id}_{event}")

    area = CanvasArea(w, b.base_dir(), b.fire, has, bars=(vbar, hbar))
    for seq, event in (
        ("<ButtonPress-1>", ""),
        ("<B1-Motion>", "drag"),
        ("<ButtonRelease-1>", "release"),
        ("<Double-Button-1>", "double"),
        (_right_button(w), "right"),
        ("<Motion>", "move"),
    ):
        w.bind(seq, lambda e, event=event: area._on_mouse(event, e.x, e.y, e.state))
    # ホイール（Windows・macOS・Tk 9 は MouseWheel、Tk 8.6 の Linux は Button-4/5）
    w.bind("<MouseWheel>", lambda e: area._on_wheel(e.x, e.y, 1 if e.delta > 0 else -1, e.state))
    w.bind("<Button-4>", lambda e: area._on_wheel(e.x, e.y, 1, e.state))
    w.bind("<Button-5>", lambda e: area._on_wheel(e.x, e.y, -1, e.state))
    return _Made(w, area, outer)  # ui.items の 3 つ目は、描くための CanvasArea


def _make_custom(b):
    # 中身は handlers の build_<id>(ui, frame) が作る。ほかの部品がそろってから呼ぶよう、
    # ここでは覚えておくだけ（screen.open_window が ui._run_builders で呼ぶ）
    w = tk.Frame(b.parent)
    fn = getattr(b.handlers, f"build_{b.id}", None) if b.handlers else None
    if fn:
        b.ui._builders.append((b.id, fn))
    return _Made(w)


# 部品の種類 → それを作る関数（新しい部品は、_make_<種類> を書いてここに足す）
_MAKERS = {
    "label": _make_label,
    "button": _make_button,
    "entry": _make_entry,
    "display": _make_display,
    "checkbox": _make_checkbox,
    "combobox": _make_combobox,
    "listbox": _make_listbox,
    "table": _make_table,
    "tree": _make_tree,
    "text": _make_text,
    "progress": _make_progress,
    "radio": _make_radio,
    "spinbox": _make_spinbox,
    "scale": _make_scale,
    "panel": _make_panel,
    "tabs": _make_tabs,
    "image": _make_image,
    "canvas": _make_canvas,
    "custom": _make_custom,
}


def make_widget(parent, wd, cell, ui, handlers):
    """部品を作って設計どおりの位置に置き、画面に置いたいちばん外側のウィジェットを返す"""
    t, wid = wd["type"], wd["id"]
    make = _MAKERS.get(t)
    if make is None:
        raise ValueError(f"未対応の部品: {t}")
    made = make(_Build(parent, wd, cell, ui, handlers))
    w = made.widget
    if t in ("label", "display") and wd.get("h", 1) >= 2:
        wrap_to_width(w, wd["w"] * cell - 2 * PAD)
    box = made.outer if made.outer is not None else w  # 画面に置くもの（キャンバス・文章は枠ごと）
    box.hougan_flush = t in ("panel", "tabs")
    ui.items[wid] = (t, w, made.var)
    ui.outer[wid] = box
    _place(box, (wd["x"] * cell, wd["y"] * cell, wd["w"] * cell, wd["h"] * cell))
    return box
