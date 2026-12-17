"""エディタの真ん中の方眼: 描画と、表示の拡大・縮小"""

import os
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from hougan import core
from hougan.editor import model

COLORS = {
    "label": "#f4f4f4",
    "button": "#cfe3ff",
    "entry": "#ffffff",
    "display": "#fff6c8",
    "checkbox": "#e8f5e1",
    "combobox": "#e9ddff",
    "listbox": "#ffe3d1",
    "table": "#ffd9c2",
    "tree": "#f5dcc0",
    "text": "#ffffff",
    "progress": "#cdeeea",
    "radio": "#e8f5e1",
    "spinbox": "#ffffff",
    "scale": "#cdeeea",
    "panel": "#dddddd",
    "tabs": "#d9d4c7",
    "image": "#e6f0f8",
    "canvas": "#fdfdf6",
    "custom": "#e4f2d0",
}
HANDLE = 10  # 右下のリサイズ用つまみ(px、倍率 1 のとき)
GROW_COL_BG = "#dcecff"  # 伸びる列の背景
GROW_ROW_BG = "#dcf5dc"  # 伸びる行の背景
GROW_BOTH_BG = "#cfe6e6"  # 伸びる列と行が重なるところ
LINE = "#e2e2e2"  # 方眼の線
LINE_SHADE = (
    0xE2 / 0xFF
)  # 部品の上の方眼の線は、部品の色をこの割合に暗くする（白地なら LINE と同じ）
TAB_NUMBER = "#6a3d9a"  # Tab キーで移る順番の番号の地の色
SELECTED = "#d22"  # 選択中の部品の枠とつまみ
SHOW_TEXT = (
    "label",
    "button",
    "checkbox",
    "image",
    "panel",
)  # 方眼に、種類の名前でなく文字を出す部品
BAND = "#1a5fb4"  # ドラッグで範囲を選ぶときの枠


def shade(color):
    """ "#rrggbb" の色を LINE_SHADE の割合に暗くする（部品の上の方眼の線の色）"""
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(v * LINE_SHADE):02x}" for v in (r, g, b))


class GridView:
    """方眼を描くキャンバス。レイアウトの 1 マス（cell）に表示の倍率をかけた大きさで描く。
    表示の倍率は見え方だけで、レイアウトは変えない"""

    def __init__(self, parent, get_cell):
        self.get_cell = get_cell  # レイアウトの cell を返す関数
        self.frame = tk.Frame(parent)
        self.canvas = tk.Canvas(
            self.frame, bg="#777777", highlightthickness=0, width=800, height=480
        )
        hb = ttk.Scrollbar(self.frame, orient="horizontal", command=self.canvas.xview)
        vb = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=hb.set, yscrollcommand=vb.set)
        self.frame.grid_rowconfigure(0, weight=1)
        self.frame.grid_columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vb.grid(row=0, column=1, sticky="ns")
        hb.grid(row=1, column=0, sticky="ew")
        # 表示の倍率。None なら自動（HOUGAN_SCALE、無ければ画面の DPI。実行時と同じ決め方）
        self.zoom = None
        self.auto_zoom = self.find_auto_zoom()
        self.font = tkfont.nametofont("TkDefaultFont").copy()
        self.base_font_size = self.font.cget("size")

    # ---------------------------------------------------------------- 表示の倍率
    def find_auto_zoom(self):
        """自動の表示倍率（実行時と同じく HOUGAN_SCALE、無ければ画面の DPI から）"""
        try:
            scale = core.parse_scale(os.environ.get(core.SCALE_ENV))
        except ValueError:
            scale = None
        return scale or core.auto_scale(self.canvas.winfo_fpixels("1i"))

    def zoom_factor(self):
        return self.zoom or self.auto_zoom

    def set_zoom(self, zoom):
        """表示の倍率を変える（None で自動に戻す）。文字も同じ割合で大きくする"""
        self.zoom = zoom
        f = self.zoom_factor()
        self.font.configure(size=model.font_size(self.base_font_size, f, self.auto_zoom))

    def step_zoom(self, d):
        """表示の倍率を 1 段階上げる（d=1）／下げる（d=-1）"""
        self.set_zoom(model.next_zoom(self.zoom_factor(), d))

    def cell(self):
        """方眼の 1 マスの表示上の大きさ(px)"""
        return core.scaled_cell(self.get_cell(), self.zoom_factor())

    def handle(self):
        """右下のリサイズ用つまみの大きさ(px)"""
        return max(HANDLE, round(HANDLE * self.zoom_factor()))

    # ---------------------------------------------------------------- 座標
    def pos(self, ev):
        """マウスの位置を (キャンバス上の x, y, マスの列, 行) にする"""
        px, py = self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)
        s = self.cell()
        return px, py, int(px // s), int(py // s)

    def on_handle(self, wd, px, py):
        """(px, py) が部品 wd の右下のつまみの上か"""
        s, hd = self.cell(), self.handle()
        hx, hy = (wd["x"] + wd["w"]) * s, (wd["y"] + wd["h"]) * s
        return hx - hd <= px <= hx and hy - hd <= py <= hy

    # ---------------------------------------------------------------- 描画
    def draw(self, panel, selected, ghosts, numbers=None):
        """パネルの方眼・伸びる列と行・部品・ドラッグ中の枠を描き直す。
        selected: 選択中の部品の id の集まり（右下のつまみは 1 つだけ選んでいるときに出す）
        numbers: {id: Tab キーで移る順番}。渡すと部品の右上に番号を出す"""
        c, s = self.canvas, self.cell()
        c.delete("all")
        W, H = panel["cols"] * s, panel["rows"] * s
        c.create_rectangle(0, 0, W, H, fill="white", outline="#333")
        gx, gy = core.grow_list(panel, "cols"), core.grow_list(panel, "rows")
        for i in gx:
            c.create_rectangle(i * s, 0, (i + 1) * s, H, fill=GROW_COL_BG, outline="")
        for j in gy:
            c.create_rectangle(0, j * s, W, (j + 1) * s, fill=GROW_ROW_BG, outline="")
        for i in gx:
            for j in gy:
                c.create_rectangle(
                    i * s, j * s, (i + 1) * s, (j + 1) * s, fill=GROW_BOTH_BG, outline=""
                )
        for i in range(1, panel["cols"]):
            c.create_line(i * s, 0, i * s, H, fill=LINE)
        for j in range(1, panel["rows"]):
            c.create_line(0, j * s, W, j * s, fill=LINE)
        for wd in panel["widgets"]:
            sel = wd["id"] in selected
            self._draw_widget(panel, wd, sel, sel and len(selected) == 1)
            if numbers and wd["id"] in numbers:
                self._draw_number(wd, numbers[wd["id"]])
        c.configure(scrollregion=(0, 0, W + 2, H + 2))
        self.draw_ghosts(ghosts)

    def _draw_widget(self, panel, wd, sel, handle):
        c, s, hd = self.canvas, self.cell(), self.handle()
        x0, y0 = wd["x"] * s, wd["y"] * s
        x1, y1 = x0 + wd["w"] * s, y0 + wd["h"] * s
        c.create_rectangle(
            x0 + 1,
            y0 + 1,
            x1 - 1,
            y1 - 1,
            fill=COLORS[wd["type"]],
            outline=SELECTED if sel else "#555",
            width=3 if sel else 1,
        )
        # 部品の上にも方眼を薄く描く（部品の色を少し暗くした線。枠には重ねない）
        line = shade(COLORS[wd["type"]])
        edge = 3 if sel else 1  # 枠の太さの分だけ内側から
        for i in range(1, wd["w"]):
            x = x0 + i * s
            c.create_line(x, y0 + edge, x, y1 - edge, fill=line, tags="cell_line")
        for j in range(1, wd["h"]):
            y = y0 + j * s
            c.create_line(x0 + edge, y, x1 - edge, y, fill=line, tags="cell_line")
        label = core.WIDGET_TYPES[wd["type"]][0]
        text = wd.get("text", "")
        shown = text if wd["type"] in SHOW_TEXT and text else label
        c.create_text(
            x0 + 5,
            y0 + 3,
            anchor="nw",
            text=f"{shown}\n[{wd['id']}]",
            width=max(10, x1 - x0 - 10),
            fill="#222",
            font=self.font,
        )
        mark = model.grow_mark(panel, wd)
        if mark:
            c.create_text(
                x1 - hd - 3, y1 - 2, anchor="se", text=mark, fill="#1a5fb4", font=self.font
            )
        if handle:
            c.create_rectangle(x1 - hd, y1 - hd, x1, y1, fill=SELECTED, outline="")

    def _draw_number(self, wd, n):
        """部品の右上に、Tab キーで移る順番を描く"""
        c, s = self.canvas, self.cell()
        x1, y0 = (wd["x"] + wd["w"]) * s - 3, wd["y"] * s + 3
        t = c.create_text(x1 - 4, y0 + 1, anchor="ne", text=str(n), fill="white", font=self.font)
        bx0, by0, bx1, by1 = c.bbox(t)
        c.create_rectangle(bx0 - 4, by0 - 1, bx1 + 4, by1 + 1, fill=TAB_NUMBER, outline="")
        c.tag_raise(t)

    def draw_ghosts(self, ghosts):
        """ドラッグ中の枠 [(x, y, w, h, 置けるか), ...] だけを描き直す（空なら消す）"""
        self.canvas.delete("ghost")
        s = self.cell()
        for x, y, w, h, ok in ghosts:
            self.canvas.create_rectangle(
                x * s,
                y * s,
                (x + w) * s,
                (y + h) * s,
                tags="ghost",
                outline="#1a7" if ok else SELECTED,
                width=3,
                dash=(4, 3),
            )

    def draw_band(self, band):
        """ドラッグで範囲を選んでいるときの枠。
        band はマスの範囲 (x0, y0, x1, y1)。None なら消す"""
        self.canvas.delete("band")
        if band is None:
            return
        s = self.cell()
        x0, y0, x1, y1 = band
        left, right = sorted((x0, x1))
        top, bottom = sorted((y0, y1))
        self.canvas.create_rectangle(
            left * s,
            top * s,
            (right + 1) * s,
            (bottom + 1) * s,
            tags="band",
            outline=BAND,
            width=2,
            dash=(2, 2),
        )
