"""キャンバス（canvas）の描く仕組み（ui.canvas(id) で返すもの）"""

import os
from tkinter import font as tkfont

from hougan.widgets.common import _modifiers
from hougan.widgets.image import load_photo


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

    def _font(self, size, family="", bold=False):
        """文字の大きさ size（None なら既定）・書体 family（"" なら既定）・太字 bold の、
        今の倍率でのフォント"""
        if size is None and self._z == 1 and not family and not bold:
            return None
        if size is None:
            size = abs(tkfont.nametofont("TkDefaultFont", root=self.tk).actual("size"))
        font = (family or "", max(1, round(size * self._z)))
        return (*font, "bold") if bold else font

    def _font_of(self, base):
        """覚えている文字の大きさ・書体・太字（_base の中身）の、今の倍率でのフォント"""
        return self._font(base.get("size"), base.get("family", ""), base.get("bold", False))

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
            if {"size", "family", "bold"} & base.keys():
                opts["font"] = self._font_of(base)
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

    def text(self, x, y, text, color="black", size=None, anchor="nw", width=None, tag=None,
             family=None, bold=False):  # fmt: skip
        """文字を書く。(x, y) は anchor の位置（"nw" なら左上、"center" なら真ん中）。
        width（px）を書くと、その幅で折り返す。family に書体の名前（"Noto Sans CJK JP" など。
        無い書体なら既定）を書くとその書体で、bold=True なら太字で書く（拡大・縮小しても保つ）"""
        opts = {} if width is None else {"width": width * self._z}
        item = self.tk.create_text(
            x * self._z, y * self._z, text=str(text), fill=color,
            font=self._font(size, family or "", bold), anchor=anchor, tags=self._tags(tag), **opts,
        )  # fmt: skip
        base = {"size": size}
        if family:
            base["family"] = family
        if bold:
            base["bold"] = True
        if width is not None:
            base["width"] = width  # 拡大すると、折り返す幅も広がる
        return self._remember(item, **base)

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
                self._remember(i, size=size)
                opts["font"] = self._font_of(self._base[i])  # 書体・太字は、そのまま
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
            got = {"color": get("fill"), "text": get("text"), "size": size}
            if base.get("family"):
                got["family"] = base["family"]
            if base.get("bold"):
                got["bold"] = True
            return got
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
