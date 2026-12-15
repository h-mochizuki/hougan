"""レイアウトの部品を tkinter のウィジェットとして組み立てる"""

import math
import os
import tkinter as tk
from tkinter import ttk

from hougan import core, errors

PAD = 2  # 部品の周りの余白(px)


class ScrollArea(tk.Frame):
    """中身(inner)が枠より大きいときだけスクロールバーを出す。
    grow_x / grow_y なら、枠が中身より大きいとき中身をその方向に枠いっぱいまで広げる"""

    def __init__(self, parent, inner_w, inner_h, grow_x=False, grow_y=False):
        super().__init__(parent)
        self.iw, self.ih = inner_w, inner_h
        self.grow_x, self.grow_y = grow_x, grow_y
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)
        self.inner = tk.Frame(self.canvas, width=inner_w, height=inner_h)
        self.win = self.canvas.create_window(
            0, 0, window=self.inner, anchor="nw", width=inner_w, height=inner_h
        )
        self.canvas.configure(scrollregion=(0, 0, inner_w, inner_h))
        self.bind("<Configure>", self._layout)
        self.canvas.bind("<Enter>", self._wheel_on)
        self.canvas.bind("<Leave>", self._wheel_off)
        # マウスが上にあるまま画面が閉じても、ホイールの割り当て（bind_all）を残さない
        self.canvas.bind("<Destroy>", self._wheel_off, add="+")

    def _layout(self, e):
        W, H, sb = e.width, e.height, 17
        need_v, need_h = self.ih > H, self.iw > W
        if need_v and not need_h:
            need_h = self.iw > W - sb
        if need_h and not need_v:
            need_v = self.ih > H - sb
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
            w = max(self.iw, W - vw) if self.grow_x else self.iw
            h = max(self.ih, H - hh) if self.grow_y else self.ih
            self.canvas.itemconfigure(self.win, width=w, height=h)
            self.canvas.configure(scrollregion=(0, 0, w, h))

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


class Table(tk.Frame):
    """表（ttk.Treeview）。行は文字のリストで持つ
    （Treeview に入れると "001" が 1 になるなどするため、元の文字は self.data に取っておく）。
    列は表の幅に合わせて伸び縮みする"""

    def __init__(self, parent, headings, on_select):
        super().__init__(parent)
        self.ncols = len(headings)
        cols = [str(i) for i in range(self.ncols)]
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        for c, title in zip(cols, headings, strict=True):
            self.tree.heading(c, text=title)
            self.tree.column(c, width=40, minwidth=20, stretch=True)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.data = []  # 行（文字のリスト）
        self.iids = []  # 行ごとの Treeview の項目 id
        # <<TreeviewSelect>> は、プログラムから選択を変えたときにも後から届く。
        # その分は on_<id> を呼ばないよう、届くはずの数を数えておく
        # （届いた分だけ減らし、アイドルになったら 0 に戻す）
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

    def set_rows(self, rows):
        """行を入れ替える（選択は外れる）。1 行は値のリスト。文字 1 つなら 1 列だけの行"""
        rows = [[row] if isinstance(row, str) else [str(v) for v in row] for row in rows]

        def change():
            self.tree.delete(*self.iids)
            self.data = rows
            self.iids = [self.tree.insert("", "end", values=row) for row in rows]

        self._quietly(change)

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
                img = tk.PhotoImage(master=self, file=resolve_path(self.ui, path))
            except tk.TclError as e:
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


class CanvasArea:
    """キャンバス部品の、handlers 向けの窓口（ui.canvas(id) で取り出す）。
    座標は px で、左上が (0, 0)。描く関数は、描いたものの番号を返す（move / delete に使う）。
    色は "black" "red" や "#ff8800" のように書く。
    tk: tkinter の tk.Canvas そのもの（ここに無いことをしたいときに直接使う）
    mouse: いちばん最近のマウスの位置 (x, y)
    prev_mouse: その 1 つ前の位置（押したときは mouse と同じ）"""

    def __init__(self, canvas, base_dir=None, fire=None):
        self.tk = canvas
        self.mouse = None
        self.prev_mouse = None
        self._fire = fire  # fire(event=...) で on_<id> / on_<id>_<event> を呼ぶ
        self._base_dir = base_dir  # 画像のファイル名を、この場所からの相対パスとして読む
        self._images = {}  # 描いた画像の番号 -> PhotoImage（持っていないと画像が消える）

    def _on_mouse(self, event, x, y):
        """マウスのボタンを押した（event=""）・押したまま動かした（"drag"）・離した（"release"）。
        位置を覚えてから on_<id>(ui) / on_<id>_drag(ui) / on_<id>_release(ui) を呼ぶ"""
        if str(self.tk.cget("state")) == "disabled":  # ui.disable 中は呼ばない
            return
        self.prev_mouse = self.mouse if event else (x, y)
        self.mouse = (x, y)
        if self._fire:
            self._fire(event=event)

    @property
    def size(self):
        """キャンバスの今の大きさ (幅, 高さ)（px）。ウィンドウを広げると変わる"""
        return self.tk.winfo_width(), self.tk.winfo_height()

    def line(self, *xy, color="black", width=2):
        """線を引く。xy は x0, y0, x1, y1（さらに点を続けると折れ線）"""
        return self.tk.create_line(
            *xy, fill=color, width=width, capstyle="round", joinstyle="round"
        )

    def rect(self, x0, y0, x1, y1, color="black", fill="", width=1):
        """四角を描く（fill に色を書くと中を塗る）"""
        return self.tk.create_rectangle(x0, y0, x1, y1, outline=color, fill=fill, width=width)

    def oval(self, x0, y0, x1, y1, color="black", fill="", width=1):
        """(x0, y0)〜(x1, y1) の四角に収まる丸を描く（fill に色を書くと中を塗る）"""
        return self.tk.create_oval(x0, y0, x1, y1, outline=color, fill=fill, width=width)

    def text(self, x, y, text, color="black", size=None, anchor="nw"):
        """文字を書く。(x, y) は anchor の位置（"nw" なら左上、"center" なら真ん中）"""
        font = ("", size) if size else None
        return self.tk.create_text(x, y, text=str(text), fill=color, font=font, anchor=anchor)

    def image(self, x, y, path, anchor="nw"):
        """画像（PNG・GIF）を置く。path はレイアウトのファイルからの相対パスでもよい"""
        if self._base_dir and not os.path.isabs(path):
            path = os.path.join(self._base_dir, path)
        img = tk.PhotoImage(master=self.tk, file=path)
        item = self.tk.create_image(x, y, image=img, anchor=anchor)
        self._images[item] = img
        return item

    def move(self, item, dx, dy):
        """描いたもの item を (dx, dy) だけ動かす"""
        self.tk.move(item, dx, dy)

    def delete(self, item):
        """描いたもの item を消す"""
        self.tk.delete(item)
        self._images.pop(item, None)

    def clear(self):
        """全部消す"""
        self.tk.delete("all")
        self._images.clear()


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


def _place(w, rect):
    """部品を rect（x, y, 幅, 高さ。px）に置く。ui.hide で隠している部品は、位置だけ覚えて置かない
    （ui.show で、覚えた位置に出す）"""
    w.hougan_rect = rect
    if getattr(w, "hougan_hidden", False):
        return
    x, y, ww, hh = rect
    w.place(x=x + PAD, y=y + PAD, width=ww - 2 * PAD, height=hh - 2 * PAD)


def wrap_to_width(w, width):
    """ラベル・表示欄 w の文字を、幅に合わせて折り返す（高さが 2 マス以上のときに使う）。
    幅は最初は設計どおりの幅（width。px）で、そのあとは大きさが変わるたびに合わせ直す"""
    margin = 2 * int(w.cget("borderwidth")) + 2 * int(w.cget("padx")) + 2

    def rewrap(e):
        w.configure(wraplength=max(1, e.width - margin))

    w.configure(justify="left", wraplength=max(1, width - margin))
    w.bind("<Configure>", rewrap, add="+")
    w.hougan_rewrap = rewrap


def make_widget(parent, wd, cell, ui, handlers):
    """部品を作って設計どおりの位置に置き、いちばん外側のウィジェットを返す"""
    t, wid, text = wd["type"], wd["id"], wd.get("text", "")

    def fire(*_, event=""):
        """on_<id>(ui)（event があれば on_<id>_<event>(ui)）を呼ぶ。
        ui.set で値を入れている間は呼ばない（handlers の中で同じ部品を書き換えても繰り返さない）"""
        if ui.quiet:
            return
        name = f"on_{wid}_{event}" if event else "on_" + wid
        fn = getattr(handlers, name, None) if handlers else None
        if fn:
            try:
                fn(ui)
            except Exception as e:
                errors.report_error(ui.root, name, e)

    def fire_change(*_):
        fire(event="change")

    var = None
    if t == "label":
        w = tk.Label(parent, text=text, anchor="w")
    elif t == "button":
        w = tk.Button(parent, text=text, command=fire)
    elif t == "entry":
        var = tk.StringVar(parent, value=text)
        w = tk.Entry(parent, textvariable=var)
        w.bind("<Return>", fire)
        var.trace_add("write", fire_change)
    elif t == "display":
        var = tk.StringVar(parent, value=text)
        w = tk.Label(
            parent, textvariable=var, anchor="w", bg="white", relief="sunken", borderwidth=1
        )
    elif t == "checkbox":
        var = tk.BooleanVar(parent, value=False)
        w = tk.Checkbutton(parent, text=text, variable=var, anchor="w", command=fire)
    elif t == "combobox":
        items = core.split_items(text)
        var = tk.StringVar(parent, value=items[0] if items else "")
        w = ttk.Combobox(parent, textvariable=var, values=items, state="readonly")
        w.bind("<<ComboboxSelected>>", fire)
    elif t == "listbox":
        w = tk.Frame(parent)
        lb = tk.Listbox(w, exportselection=False)
        sb = ttk.Scrollbar(w, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        for s in core.split_items(text):
            lb.insert("end", s)
        lb.bind("<<ListboxSelect>>", fire)
        lb.bind("<Double-Button-1>", lambda _: fire(event="double"))
        w.listbox = lb
    elif t == "table":
        w = Table(parent, core.split_items(text) or ["列1"], fire)
        w.tree.bind(
            "<Double-Button-1>",
            lambda e: fire(event="double") if w.tree.identify_row(e.y) else None,
        )
    elif t == "text":
        w = tk.Frame(parent)
        tx = tk.Text(w, wrap="word", width=1, height=1)
        sb = ttk.Scrollbar(w, orient="vertical", command=tx.yview)
        tx.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tx.pack(side="left", fill="both", expand=True)
        tx.insert("1.0", text)
        tx.edit_modified(False)

        def on_modified(_):
            if tx.edit_modified():  # False に戻したときにも来るので、変わったときだけ
                tx.edit_modified(False)
                fire_change()

        tx.bind("<<Modified>>", on_modified)
        ui.items[wid] = (t, tx, None)
        ui.outer[wid] = w
        _place(w, (wd["x"] * cell, wd["y"] * cell, wd["w"] * cell, wd["h"] * cell))
        return w
    elif t == "progress":
        w = ttk.Progressbar(parent, maximum=100)
    elif t == "radio":
        var = tk.StringVar(parent)
        w = tk.Frame(parent)
        w.rows = wd["h"]
        w.disabled = False

        def rebuild(items):
            """項目を並べ直す。縦に並べきれる高さ（マス）なら縦、そうでなければ横"""
            for b in w.winfo_children():
                b.destroy()
            w.items = list(items)
            side = "top" if 1 < len(w.items) <= w.rows else "left"
            state = "disabled" if w.disabled else "normal"  # ui.disable 中は新しい項目も押せない
            for s in w.items:
                tk.Radiobutton(
                    w, text=s, value=s, variable=var, anchor="w", command=fire, state=state
                ).pack(side=side, anchor="w", padx=(0, 6))
            if var.get() not in w.items:
                var.set(w.items[0] if w.items else "")

        w.rebuild = rebuild
        rebuild(core.split_items(text))
    elif t == "spinbox":
        lo, hi = core.number_range(text)
        var = tk.StringVar(parent, value=str(lo))
        w = tk.Spinbox(parent, from_=lo, to=hi, increment=1, textvariable=var, command=fire)
        w.configure(validate="key", validatecommand=(w.register(_is_int_input), "%P"))
        w.range = (lo, hi)
        w.bind("<Return>", fire)
    elif t == "scale":
        lo, hi = core.number_range(text)
        var = tk.IntVar(parent, value=lo)
        w = tk.Scale(
            parent, from_=lo, to=hi, orient="horizontal", variable=var, showvalue=wd["h"] >= 2
        )
        w.range = (lo, hi)
        w.last = lo  # ui.set で入れた値。スライダーの command は後から呼ばれるので、これで見分ける

        def on_slide(_):
            if var.get() != w.last:
                w.last = var.get()
                fire()

        w.configure(command=on_slide)
    elif t == "panel":
        w = tk.Frame(parent, relief="groove", borderwidth=2)
        w.pack_propagate(False)
        sub = wd["panel"]
        sa = ScrollArea(w, sub["cols"] * cell, sub["rows"] * cell, *core.can_grow(sub))
        sa.pack(fill="both", expand=True)
        build_panel(sa.inner, sub, cell, ui, handlers)
    elif t == "tabs":
        w = ttk.Notebook(parent)
        for tab in wd["tabs"]:
            sub = tab["panel"]
            sa = ScrollArea(w, sub["cols"] * cell, sub["rows"] * cell, *core.can_grow(sub))
            w.add(sa, text=tab["title"])
            build_panel(sa.inner, sub, cell, ui, handlers)
    elif t == "image":
        w = ImageView(parent, ui, fire)
        w.load(text.strip())
    elif t == "canvas":
        try:
            w = tk.Canvas(parent, bg=text.strip() or "white", highlightthickness=0)
        except tk.TclError:  # 色として読めない文字なら白
            w = tk.Canvas(parent, bg="white", highlightthickness=0)
        base = os.path.dirname(os.path.abspath(ui.layout_path)) if ui.layout_path else None
        var = CanvasArea(w, base, fire)
        for seq, event in (
            ("<ButtonPress-1>", ""),
            ("<B1-Motion>", "drag"),
            ("<ButtonRelease-1>", "release"),
        ):
            w.bind(seq, lambda e, event=event, area=var: area._on_mouse(event, e.x, e.y))
    elif t == "custom":
        # 中身は handlers の build_<id>(ui, frame) が作る。ほかの部品がそろってから呼ぶよう、
        # ここでは覚えておくだけ（screen.open_window が ui._run_builders で呼ぶ）
        w = tk.Frame(parent)
        fn = getattr(handlers, f"build_{wid}", None) if handlers else None
        if fn:
            ui._builders.append((wid, fn))
    else:
        raise ValueError(f"未対応の部品: {t}")

    if t in ("label", "display") and wd.get("h", 1) >= 2:
        wrap_to_width(w, wd["w"] * cell - 2 * PAD)
    ui.items[wid] = (t, w, var)
    ui.outer[wid] = w
    _place(w, (wd["x"] * cell, wd["y"] * cell, wd["w"] * cell, wd["h"] * cell))
    return w
