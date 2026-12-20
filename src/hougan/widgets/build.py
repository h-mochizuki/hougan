"""レイアウトの部品を、tkinter のウィジェットとして組み立てる"""

import copy
import os
import tkinter as tk
from tkinter import ttk

from hougan import core, custom_use, errors, look, widget_types
from hougan.widgets.canvas import CanvasArea
from hougan.widgets.common import _ANCHORS, PAD, _auto_bar, _right_button
from hougan.widgets.image import ImageView
from hougan.widgets.paint import inherited, paint
from hougan.widgets.scroll import ScrollArea
from hougan.widgets.table import Table
from hougan.widgets.tree import TreeView, tree_items_from_text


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
    """部品を 1 つ作るのに要るもの（宣言の build の関数に渡す）。
    parent: 置く先の枠。wd: レイアウトの部品。id・type・text。ui・handlers。
    look: この部品の見え方（外側から引き継いだものに、部品に書いたものを重ねたもの）。
    fire(event=""): on_<id>（on_<id>_<event>）を呼ぶ"""

    def __init__(self, parent, wd, cell, ui, handlers):
        self.parent, self.wd, self.cell, self.ui, self.handlers = parent, wd, cell, ui, handlers
        self.type, self.id, self.text = wd["type"], wd["id"], wd.get("text", "")
        self.look = look.inherit(inherited(parent), wd, look.allowed(self.type))

    def pass_look(self, w):
        """w の中に置く部品に、この部品の見え方を引き継ぐ（パネル・タブ）"""
        w.hougan_look = self.look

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

    def sub_area(self, master, sub, build=True):
        """入れ子の方眼 sub（パネル・タブの中）を、スクロールできる場所に組み立てる
        （build=False なら場所だけ作る。埋め込むパーツは、あとで screen がこの中に作る）"""
        cell = self.cell
        sa = ScrollArea(
            master,
            sub["cols"] * cell,
            sub["rows"] * cell,
            *core.can_grow(sub),
            _reach(sub, cell),
            PAD,
        )
        if build:
            build_panel(sa.inner, sub, cell, self.ui, self.handlers)
        return sa


class _Made:
    """make_<種類> が作ったもの（作る関数は、部品だけを返してもよい）。
    widget: ui.items に入れる部品。var: 値の変数（無ければ None）。
    outer: 画面に置く外側の枠（部品そのものを置くなら None）"""

    def __init__(self, widget, var=None, outer=None):
        self.widget, self.var, self.outer = widget, var, outer


def _text_align(wd):
    """ラベル・表示欄の寄せ方 "align" を、tk.Label の anchor・justify にする"""
    align = wd.get("align", "left")
    if align not in core.ALIGNS:
        align = "left"
    return {"anchor": _ANCHORS[align], "justify": align}


def make_label(b):
    return _Made(tk.Label(b.parent, text=b.text, **_text_align(b.wd)))


def make_button(b):
    return _Made(tk.Button(b.parent, text=b.text, command=b.fire))


def make_entry(b):
    var = tk.StringVar(b.parent, value=b.text)
    w = tk.Entry(b.parent, textvariable=var)
    w.bind("<Return>", b.fire)
    var.trace_add("write", b.fire_change)
    return _Made(w, var)


def make_display(b):
    var = tk.StringVar(b.parent, value=b.text)
    w = tk.Label(
        b.parent, textvariable=var, bg="white", relief="sunken", borderwidth=1, **_text_align(b.wd)
    )
    return _Made(w, var)


def make_checkbox(b):
    var = tk.BooleanVar(b.parent, value=False)
    w = tk.Checkbutton(b.parent, text=b.text, variable=var, anchor="w", command=b.fire)
    return _Made(w, var)


def make_combobox(b):
    items = core.split_items(b.text)
    var = tk.StringVar(b.parent, value=items[0] if items else "")
    w = ttk.Combobox(b.parent, textvariable=var, values=items, state="readonly")
    w.bind("<<ComboboxSelected>>", b.fire)
    return _Made(w, var)


def make_listbox(b):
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


def make_table(b):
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


def make_tree(b):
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


def make_text(b):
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


def make_progress(b):
    return _Made(ttk.Progressbar(b.parent, maximum=100))


def make_radio(b):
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


def make_spinbox(b):
    lo, hi = core.number_range(b.text)
    var = tk.StringVar(b.parent, value=str(lo))
    w = tk.Spinbox(b.parent, from_=lo, to=hi, increment=1, textvariable=var, command=b.fire)
    w.configure(validate="key", validatecommand=(w.register(_is_int_input), "%P"))
    w.range = (lo, hi)
    w.bind("<Return>", b.fire)
    return _Made(w, var)


def make_scale(b):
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


def make_panel(b):
    # 文字があれば、それを見出しにした枠（LabelFrame）。無ければ、見出しの無い枠
    title = b.text.strip()
    if title:
        w = tk.LabelFrame(b.parent, text=title, relief="groove", borderwidth=2)
    else:
        w = tk.Frame(b.parent, relief="groove", borderwidth=2)
    w.pack_propagate(False)
    b.pass_look(w)
    if core.is_part(b.wd):  # 別のファイルのレイアウトを、小さな画面（パーツ）として埋め込む
        try:
            path = core.part_path(b.ui.layout_path, b.wd)
            part = core.load(path)
        except Exception as e:  # noqa: BLE001  読めなければ、枠の中にそう書いておく
            text = f"{b.wd['file']} を読めません:\n{e}"
            tk.Label(w, text=text, fg="#b00", justify="left").pack(fill="both", expand=True)
            return _Made(w)
        area = b.sub_area(w, part["panel"], build=False)
        area.pack(fill="both", expand=True)
        b.ui._parts_pending.append((b.id, area.inner, path, b.wd.get("data")))
        return _Made(w)
    b.sub_area(w, b.wd["panel"]).pack(fill="both", expand=True)
    return _Made(w)


def make_tabs(b):
    w = ttk.Notebook(b.parent, style=_notebook_style(b.parent))
    b.pass_look(w)  # タブ自身には見え方を書けないが、外側の見え方を中の部品に引き継ぐ
    for tab in b.wd["tabs"]:
        page = b.sub_area(w, tab["panel"])
        paint(page, look.pick(b.look, ("bg",)))  # タブの中の地の色
        w.add(page, text=tab["title"])
    return _Made(w)


def make_image(b):
    w = ImageView(b.parent, b.ui, b.fire)
    w.load(b.text.strip())
    return _Made(w)


def make_canvas(b):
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


def make_custom(b):
    # 中身は handlers の build_<id>(ui, frame) か、"use" に書いた関数 (ui, frame, options) が作る。
    # ほかの部品がそろってから呼ぶよう、ここでは覚えておくだけ（screen.open_window が
    # ui._run_builders で呼ぶ）。"use" の関数が読めないことは、画面を開くときに知らせる
    w = tk.Frame(b.parent)
    if "use" in b.wd:
        fn = _use_builder(b.wd)
    else:
        fn = getattr(b.handlers, f"build_{b.id}", None) if b.handlers else None
    if fn:
        b.ui._builders.append((b.id, fn))
    return _Made(w)


def _use_builder(wd):
    """自由枠 wd の "use" の関数を、build_<id> と同じ (ui, frame) で呼べる形にする
    （読めなければ None）"""
    if custom_use.layout_problems(wd):
        return None
    fn, _ = custom_use.resolve(wd["use"])
    if fn is None:
        return None
    options = wd.get("options", {})

    def build(ui, frame):
        return fn(ui, frame, copy.deepcopy(options))  # 部品ごとに別の写し

    build.__name__ = wd["use"]  # エラーのダイアログに出す名前
    return build


def make_widget(parent, wd, cell, ui, handlers):
    """部品を作って設計どおりの位置に置き、画面に置いたいちばん外側のウィジェットを返す"""
    t, wid = wd["type"], wd["id"]
    make = widget_types.func(t, "build") if t in core.WIDGET_TYPES else None
    if make is None:
        raise ValueError(f"未対応の部品: {t}")
    b = _Build(parent, wd, cell, ui, handlers)
    made = make(b)
    if not isinstance(made, _Made):
        made = _Made(made)
    w = made.widget
    if t in ("label", "display") and wd.get("h", 1) >= 2:
        wrap_to_width(w, wd["w"] * cell - 2 * PAD)
    box = made.outer if made.outer is not None else w  # 画面に置くもの（キャンバス・文章は枠ごと）
    box.hougan_flush = t in ("panel", "tabs")
    shown = look.pick(b.look, look.allowed(t))  # 書ける項目だけ（書けない種類は、引き継がない）
    if shown:
        paint(box, shown)
    box.hougan_id = wid  # 外側の部品に付ける見え方は、ここから中には付けない
    ui._looks[wid] = (shown, dict(shown))  # (レイアウトの見え方, 今の見え方)。ui.set_color で変える
    ui.items[wid] = (t, w, made.var)
    ui.outer[wid] = box
    _place(box, (wd["x"] * cell, wd["y"] * cell, wd["w"] * cell, wd["h"] * cell))
    return box
