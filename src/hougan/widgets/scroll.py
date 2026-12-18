"""中身が枠より大きいときにスクロールする入れ物（パネル・タブの中身）"""

import tkinter as tk
from tkinter import ttk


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
