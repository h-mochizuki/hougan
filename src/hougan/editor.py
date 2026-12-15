"""方眼GUIエディタ: 方眼紙に部品を置いて GUI のレイアウトを作る

使い方:  uv run hougan edit [layout.json]
  1. 左の一覧から部品を選ぶ → 方眼をクリック（またはドラッグで大きさ指定）
  2. 「▶ 選択・移動」で部品をドラッグ移動、右下の■をドラッグで大きさ変更
  3. パネル/タブはダブルクリックで中身を編集
  4. 方眼を右クリックで、その列・行を「伸びる」に切り替え（ウインドウを広げたとき伸びる）
  5. F5 で実行して確認
表示は画面の DPI に合わせて拡大する（Ctrl++ / Ctrl+- / Ctrl+0 で拡大・縮小・自動に戻す。
Ctrl+マウスホイールでも拡大・縮小できる）。
拡大・縮小は見え方だけで、レイアウトの cell は変わらない。
"""

import json
import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter import font as tkfont

from hougan import core, screen

COLORS = {
    "label": "#f4f4f4",
    "button": "#cfe3ff",
    "entry": "#ffffff",
    "display": "#fff6c8",
    "checkbox": "#e8f5e1",
    "combobox": "#e9ddff",
    "listbox": "#ffe3d1",
    "table": "#ffd9c2",
    "text": "#ffffff",
    "progress": "#cdeeea",
    "radio": "#e8f5e1",
    "spinbox": "#ffffff",
    "scale": "#cdeeea",
    "panel": "#dddddd",
    "tabs": "#d9d4c7",
}
HANDLE = 10  # 右下のリサイズ用つまみ(px、倍率 1 のとき)
ZOOMS = (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)  # 表示の倍率の段階（Ctrl++ / Ctrl+-）
GROW_COL_BG = "#dcecff"  # 伸びる列の背景
GROW_ROW_BG = "#dcf5dc"  # 伸びる行の背景
GROW_BOTH_BG = "#cfe6e6"  # 伸びる列と行が重なるところ


class Editor:
    def __init__(self, root, path=None):
        self.root = root
        self.doc = core.new_doc()
        self.path = None
        self.dirty = False
        self.stack = []  # 編集中の階層 [(部品id, タブ番号0始まり), ...]
        self.sel_id = None
        self.tool = None  # None=選択・移動 / それ以外は置く部品の type
        self.drag = None
        self.ghost = None  # (x, y, w, h, 置けるか)
        self.undo_stack = []
        self.redo_stack = []
        self.crumbs = ["画面"]
        names = (
            "id", "text", "x", "y", "w", "h",
            "pcols", "prows", "pgcols", "pgrows", "icols", "irows", "itab",
        )  # fmt: skip
        self.vars = {k: tk.StringVar() for k in names}
        self.msg = tk.StringVar(value="部品を選んで方眼をクリック／ドラッグ")
        # 表示の倍率。None なら自動（HOUGAN_SCALE、無ければ画面の DPI。実行時と同じ決め方）
        self.zoom = None
        self.auto_zoom = self.find_auto_zoom()
        self.canvas_font = tkfont.nametofont("TkDefaultFont").copy()
        self.base_font_size = self.canvas_font.cget("size")
        self.build_menu()
        self.build_ui()
        if path:
            self.load_path(path)
        self.refresh()
        root.protocol("WM_DELETE_WINDOW", self.quit)

    # ---------------------------------------------------------------- UI構築
    def build_menu(self):
        m = tk.Menu(self.root)
        self.root.config(menu=m)
        f = tk.Menu(m, tearoff=0)
        m.add_cascade(label="ファイル", menu=f)
        f.add_command(label="新規", command=self.new)
        f.add_command(label="開く... (Ctrl+O)", command=self.open_dialog)
        f.add_command(label="保存 (Ctrl+S)", command=self.save)
        f.add_command(label="名前を付けて保存...", command=self.save_as)
        f.add_separator()
        f.add_command(label="実行 (F5)", command=self.run)
        f.add_separator()
        f.add_command(label="終了", command=self.quit)
        e = tk.Menu(m, tearoff=0)
        m.add_cascade(label="編集", menu=e)
        e.add_command(label="元に戻す (Ctrl+Z)", command=self.undo)
        e.add_command(label="やり直す (Ctrl+Y)", command=self.redo)
        e.add_separator()
        e.add_command(label="選択中の部品を複製 (Ctrl+D)", command=self.duplicate_selected)
        e.add_command(label="選択中の部品を削除 (Delete)", command=self.delete_selected)
        e.add_separator()
        e.add_command(label="動作を書く（選択中の部品） (Ctrl+E)", command=self.write_handlers)
        e.add_command(
            label="動作をまとめて書く（全部品）", command=lambda: self.write_handlers(every=True)
        )
        s = tk.Menu(m, tearoff=0)
        m.add_cascade(label="設定", menu=s)
        s.add_command(label="画面のタイトル...", command=self.set_title)
        s.add_command(label="1マスの大きさ(px)...", command=self.set_cell)
        v = tk.Menu(m, tearoff=0)
        m.add_cascade(label="表示", menu=v)
        v.add_command(label="拡大 (Ctrl++ / Ctrl+ホイール)", command=lambda: self.step_zoom(1))
        v.add_command(label="縮小 (Ctrl+- / Ctrl+ホイール)", command=lambda: self.step_zoom(-1))
        v.add_command(label="画面に合わせる（自動） (Ctrl+0)", command=lambda: self.set_zoom(None))
        # Ctrl+= は US 配列で「+」のキー（Shift なしでも拡大できるように）。
        # JIS 配列の Ctrl+; は、クリップボード履歴などの常駐ツールと重なりやすいので使わない
        for key in ("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"):
            self.root.bind(key, lambda e: self.step_zoom(1))
        for key in ("<Control-minus>", "<Control-KP_Subtract>"):
            self.root.bind(key, lambda e: self.step_zoom(-1))
        self.root.bind("<Control-0>", lambda e: self.set_zoom(None))
        self.root.bind("<Control-s>", lambda e: self.save())
        self.root.bind("<Control-o>", lambda e: self.open_dialog())
        self.root.bind("<Control-z>", lambda e: self.undo())
        self.root.bind("<Control-y>", lambda e: self.redo())
        self.root.bind("<Control-Z>", lambda e: self.redo())  # Ctrl+Shift+Z
        self.root.bind("<F5>", lambda e: self.run())
        self.root.bind("<Control-e>", lambda e: self.write_handlers())

    def build_ui(self):
        top = tk.Frame(self.root)
        top.pack(side="top", fill="x")
        self.up_btn = tk.Button(top, text="↑ 上の階層へ", command=self.go_up)
        self.up_btn.pack(side="left", padx=4, pady=2)
        self.crumb = tk.Label(top, text="", anchor="w")
        self.crumb.pack(side="left", fill="x")
        tk.Label(self.root, textvariable=self.msg, anchor="w", relief="sunken").pack(
            side="bottom", fill="x"
        )

        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body, padx=4)
        left.pack(side="left", fill="y")
        tk.Label(left, text="部品").pack()
        self.palette = tk.Listbox(left, exportselection=False, width=14, height=len(core.ORDER) + 1)
        self.palette.insert("end", "▶ 選択・移動")
        for t in core.ORDER:
            self.palette.insert("end", core.WIDGET_TYPES[t][0])
        self.palette.selection_set(0)
        self.palette.bind("<<ListboxSelect>>", self.on_palette)
        self.palette.pack(fill="y")

        mid = tk.Frame(body)
        mid.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(mid, bg="#777777", highlightthickness=0, width=800, height=480)
        hb = ttk.Scrollbar(mid, orient="horizontal", command=self.canvas.xview)
        vb = ttk.Scrollbar(mid, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=hb.set, yscrollcommand=vb.set)
        mid.grid_rowconfigure(0, weight=1)
        mid.grid_columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vb.grid(row=0, column=1, sticky="ns")
        hb.grid(row=1, column=0, sticky="ew")
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Double-Button-1>", self.on_double)
        self.canvas.bind("<Button-3>", self.on_context)
        # Ctrl+マウスホイールで拡大・縮小（MouseWheel。Tk 8.6 の Linux だけは Button-4/5 で届く）
        self.canvas.bind("<Control-MouseWheel>", lambda e: self.step_zoom(1 if e.delta > 0 else -1))
        self.canvas.bind("<Control-Button-4>", lambda e: self.step_zoom(1))
        self.canvas.bind("<Control-Button-5>", lambda e: self.step_zoom(-1))
        self.canvas.bind("<Delete>", lambda e: self.delete_selected())
        self.canvas.bind("<Control-d>", lambda e: self.duplicate_selected())
        for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            self.canvas.bind(f"<Key-{key}>", lambda e, dx=dx, dy=dy: self.nudge(dx, dy))

        right = tk.Frame(body, padx=6)
        right.pack(side="left", fill="y")
        box = tk.LabelFrame(right, text="選択中の部品")
        box.pack(fill="x", pady=2)
        for r, (label, key) in enumerate(
            (
                ("id", "id"),
                ("文字", "text"),
                ("x (左)", "x"),
                ("y (上)", "y"),
                ("横マス", "w"),
                ("縦マス", "h"),
            )
        ):
            tk.Label(box, text=label).grid(row=r, column=0, sticky="e")
            tk.Entry(box, textvariable=self.vars[key], width=16).grid(row=r, column=1)
        btns = tk.Frame(box)
        btns.grid(row=6, column=0, columnspan=2, pady=2)
        tk.Button(btns, text="適用", command=self.apply_props).pack(side="left", padx=2)
        tk.Button(btns, text="削除", command=self.delete_selected).pack(side="left", padx=2)
        tk.Button(btns, text="複製", command=self.duplicate_selected).pack(side="left", padx=2)
        tk.Label(
            box,
            text="選択肢・リスト・ラジオ・タブの文字、\n表の列見出しは「A,B,C」のように\nカンマ区切り。\n"
            "数値入力・スライダーは「最小,最大」",
            justify="left",
            fg="#555",
        ).grid(row=7, column=0, columnspan=2)
        tk.Button(box, text="動作を書く (Ctrl+E)", command=self.write_handlers).grid(
            row=8, column=0, columnspan=2, pady=2
        )

        ibox = tk.LabelFrame(right, text="中身（パネル／タブ）")
        ibox.pack(fill="x", pady=2)
        tk.Label(ibox, text="タブ番号").grid(row=0, column=0, sticky="e")
        tk.Spinbox(
            ibox, from_=1, to=99, width=5, textvariable=self.vars["itab"], command=self.update_props
        ).grid(row=0, column=1, sticky="w")
        tk.Label(ibox, text="中の横マス").grid(row=1, column=0, sticky="e")
        tk.Entry(ibox, textvariable=self.vars["icols"], width=8).grid(row=1, column=1)
        tk.Label(ibox, text="中の縦マス").grid(row=2, column=0, sticky="e")
        tk.Entry(ibox, textvariable=self.vars["irows"], width=8).grid(row=2, column=1)
        tk.Button(ibox, text="中身のサイズ適用", command=self.apply_inner).grid(
            row=3, column=0, columnspan=2
        )
        tk.Button(ibox, text="中を編集 (ダブルクリック)", command=self.enter_selected).grid(
            row=4, column=0, columnspan=2, pady=2
        )

        pbox = tk.LabelFrame(right, text="いま編集中のパネル")
        pbox.pack(fill="x", pady=2)
        tk.Label(pbox, text="横マス").grid(row=0, column=0, sticky="e")
        tk.Entry(pbox, textvariable=self.vars["pcols"], width=8).grid(row=0, column=1)
        tk.Label(pbox, text="縦マス").grid(row=1, column=0, sticky="e")
        tk.Entry(pbox, textvariable=self.vars["prows"], width=8).grid(row=1, column=1)
        tk.Label(pbox, text="伸びる列").grid(row=2, column=0, sticky="e")
        tk.Entry(pbox, textvariable=self.vars["pgcols"], width=8).grid(row=2, column=1)
        tk.Label(pbox, text="伸びる行").grid(row=3, column=0, sticky="e")
        tk.Entry(pbox, textvariable=self.vars["pgrows"], width=8).grid(row=3, column=1)
        tk.Button(pbox, text="適用", command=self.apply_panel_size).grid(
            row=4, column=0, columnspan=2
        )
        tk.Label(
            pbox,
            text="伸びる列・行は「3,10」のように\n0 始まりの番号をカンマ区切り。\n"
            "方眼の右クリックでも切り替え",
            justify="left",
            fg="#555",
        ).grid(row=5, column=0, columnspan=2)

    # ---------------------------------------------------------------- 状態
    def cur_panel(self):
        p = self.doc["panel"]
        valid, crumbs = [], ["画面"]
        for wid, idx in self.stack:
            wd = next((w for w in p["widgets"] if w["id"] == wid), None)
            if wd is None or wd["type"] not in ("panel", "tabs"):
                break
            if wd["type"] == "panel":
                p = wd["panel"]
            else:
                idx = max(0, min(idx, len(wd["tabs"]) - 1))
                p = wd["tabs"][idx]["panel"]
            valid.append((wid, idx))
            crumbs.append(f"{wid}[タブ{idx + 1}]" if wd["type"] == "tabs" else wid)
        self.stack = valid
        self.crumbs = crumbs
        return p

    def sel_widget(self):
        if self.sel_id is None:
            return None
        return next((w for w in self.cur_panel()["widgets"] if w["id"] == self.sel_id), None)

    def push_undo(self, before=None):
        """変更の直前に呼ぶ（before: 変更前の状態。省略すると今の状態）。
        新しい変更をすると、やり直しの履歴は消える"""
        self.undo_stack.append(before if before is not None else json.dumps(self.doc))
        del self.undo_stack[:-100]
        self.redo_stack.clear()
        self.dirty = True

    def undo(self):
        if not self.undo_stack:
            self.msg.set("これ以上戻せません")
            return
        self.redo_stack.append(json.dumps(self.doc))
        self.doc = json.loads(self.undo_stack.pop())
        self.dirty = True
        self.refresh()

    def redo(self):
        if not self.redo_stack:
            self.msg.set("これ以上やり直せません")
            return
        self.undo_stack.append(json.dumps(self.doc))
        self.doc = json.loads(self.redo_stack.pop())
        self.dirty = True
        self.refresh()

    def err(self, text):
        messagebox.showwarning("確認", text)

    # ---------------------------------------------------------------- 描画
    def refresh(self):
        self.cur_panel()
        self.redraw()
        self.update_props()
        self.up_btn.config(state="normal" if self.stack else "disabled")
        self.crumb.config(text="  >  ".join(self.crumbs))
        name = os.path.basename(self.path) if self.path else "（未保存）"
        self.root.title(f"方眼GUIエディタ - {name}{' *' if self.dirty else ''}")

    # ---------------------------------------------------------------- 表示の倍率
    def find_auto_zoom(self):
        """自動の表示倍率（実行時と同じく HOUGAN_SCALE、無ければ画面の DPI から）"""
        try:
            scale = core.parse_scale(os.environ.get(core.SCALE_ENV))
        except ValueError:
            scale = None
        return scale or core.auto_scale(self.root.winfo_fpixels("1i"))

    def zoom_factor(self):
        return self.zoom or self.auto_zoom

    def vcell(self):
        """方眼の 1 マスの表示上の大きさ(px)。レイアウトの cell に表示の倍率をかけたもの"""
        return core.scaled_cell(self.doc["cell"], self.zoom_factor())

    def handle(self):
        """右下のリサイズ用つまみの大きさ(px)"""
        return max(HANDLE, round(HANDLE * self.zoom_factor()))

    def set_zoom(self, zoom):
        """表示の倍率を変える（None で自動に戻す）。見え方だけで、レイアウトは変わらない"""
        self.zoom = zoom
        # 文字も同じ割合で大きくする。ポイント指定の文字は Tk が DPI に合わせて拡大済みなので、
        # 自動の倍率との比だけかける（ピクセル指定（負の値）のときは倍率をそのままかける）
        f, base = self.zoom_factor(), self.base_font_size
        size = round(base * f) if base < 0 else round(base * f / self.auto_zoom)
        self.canvas_font.configure(size=size or base)
        self.redraw()
        how = "自動" if zoom is None else "手動"
        self.msg.set(f"表示の倍率: {round(f * 100)}%（{how}。Ctrl++ / Ctrl+- / Ctrl+0）")

    def step_zoom(self, d):
        """表示の倍率を 1 段階上げる（d=1）／下げる（d=-1）"""
        f = self.zoom_factor()
        if d > 0:
            nxt = next((z for z in ZOOMS if z > f + 1e-9), ZOOMS[-1])
        else:
            nxt = next((z for z in reversed(ZOOMS) if z < f - 1e-9), ZOOMS[0])
        self.set_zoom(nxt)

    def redraw(self):
        c, s, p = self.canvas, self.vcell(), self.cur_panel()
        c.delete("all")
        W, H = p["cols"] * s, p["rows"] * s
        c.create_rectangle(0, 0, W, H, fill="white", outline="#333")
        gx, gy = core.grow_list(p, "cols"), core.grow_list(p, "rows")
        for i in gx:
            c.create_rectangle(i * s, 0, (i + 1) * s, H, fill=GROW_COL_BG, outline="")
        for j in gy:
            c.create_rectangle(0, j * s, W, (j + 1) * s, fill=GROW_ROW_BG, outline="")
        for i in gx:
            for j in gy:
                c.create_rectangle(
                    i * s, j * s, (i + 1) * s, (j + 1) * s, fill=GROW_BOTH_BG, outline=""
                )
        for i in range(1, p["cols"]):
            c.create_line(i * s, 0, i * s, H, fill="#e2e2e2")
        for j in range(1, p["rows"]):
            c.create_line(0, j * s, W, j * s, fill="#e2e2e2")
        for wd in p["widgets"]:
            self.draw_widget(wd)
        c.configure(scrollregion=(0, 0, W + 2, H + 2))
        self.draw_ghost()

    def draw_widget(self, wd):
        c, s, hd = self.canvas, self.vcell(), self.handle()
        x0, y0 = wd["x"] * s, wd["y"] * s
        x1, y1 = x0 + wd["w"] * s, y0 + wd["h"] * s
        sel = wd["id"] == self.sel_id
        c.create_rectangle(
            x0 + 1,
            y0 + 1,
            x1 - 1,
            y1 - 1,
            fill=COLORS[wd["type"]],
            outline="#d22" if sel else "#555",
            width=3 if sel else 1,
        )
        label = core.WIDGET_TYPES[wd["type"]][0]
        text = wd.get("text", "")
        shown = f"{text}" if wd["type"] in ("label", "button", "checkbox") and text else label
        c.create_text(
            x0 + 5,
            y0 + 3,
            anchor="nw",
            text=f"{shown}\n[{wd['id']}]",
            width=max(10, x1 - x0 - 10),
            fill="#222",
            font=self.canvas_font,
        )
        mark = self.grow_mark(wd)
        if mark:
            c.create_text(
                x1 - hd - 3, y1 - 2, anchor="se", text=mark, fill="#1a5fb4", font=self.canvas_font
            )
        if sel:
            c.create_rectangle(x1 - hd, y1 - hd, x1, y1, fill="#d22", outline="")

    def grow_mark(self, wd):
        """ウインドウを広げたときに伸びる部品の印（↔ 横 / ↕ 縦 / ⤡ 両方）"""
        p = self.cur_panel()
        wide = any(wd["x"] <= i < wd["x"] + wd["w"] for i in core.grow_list(p, "cols"))
        tall = wd["type"] in core.GROW_TALL and any(
            wd["y"] <= j < wd["y"] + wd["h"] for j in core.grow_list(p, "rows")
        )
        return {(True, False): "↔", (False, True): "↕", (True, True): "⤡"}.get((wide, tall), "")

    def draw_ghost(self):
        self.canvas.delete("ghost")
        if not self.ghost:
            return
        s = self.vcell()
        x, y, w, h, ok = self.ghost
        self.canvas.create_rectangle(
            x * s,
            y * s,
            (x + w) * s,
            (y + h) * s,
            tags="ghost",
            outline="#1a7" if ok else "#d22",
            width=3,
            dash=(4, 3),
        )

    # ---------------------------------------------------------------- マウス
    def pos(self, ev):
        px, py = self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)
        s = self.vcell()
        return px, py, int(px // s), int(py // s)

    def hit(self, cx, cy):
        for wd in reversed(self.cur_panel()["widgets"]):
            if wd["x"] <= cx < wd["x"] + wd["w"] and wd["y"] <= cy < wd["y"] + wd["h"]:
                return wd
        return None

    def on_context(self, ev):
        """右クリック: その列・行の「伸びる」を切り替えるメニューを出す"""
        _, _, cx, cy = self.pos(ev)
        p = self.cur_panel()
        if not (0 <= cx < p["cols"] and 0 <= cy < p["rows"]):
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.grow_vars = []  # メニューを出している間、チェックの変数を消さないように持っておく
        for axis, i, name in (("cols", cx, f"列 {cx}"), ("rows", cy, f"行 {cy}")):
            var = tk.BooleanVar(menu, value=i in core.grow_list(p, axis))
            menu.grow_vars.append(var)
            menu.add_checkbutton(
                label=f"{name} を伸ばす",
                variable=var,
                command=lambda axis=axis, i=i: self.toggle_grow(axis, i),
            )
        self.context_menu = menu
        try:
            menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            menu.grab_release()

    def toggle_grow(self, axis, i):
        self.push_undo()
        on = core.toggle_grow(self.cur_panel(), axis, i)
        name, side = (f"列 {i}", "右") if axis == "cols" else (f"行 {i}", "下")
        if on:
            self.msg.set(
                f"{name} を伸ばす設定にしました"
                f"（またぐ部品は伸び、{side}側の部品は{side}へ動きます）"
            )
        else:
            self.msg.set(f"{name} は伸びない設定に戻しました")
        self.refresh()

    def on_palette(self, _):
        sel = self.palette.curselection()
        if not sel:
            return
        i = sel[0]
        self.tool = None if i == 0 else core.ORDER[i - 1]
        if self.tool:
            mw, mh = core.min_size(self.tool)
            self.msg.set(
                f"{core.WIDGET_TYPES[self.tool][0]}: 最小 {mw}×{mh} マス。"
                "クリックで置く／ドラッグで大きさ指定"
            )
        else:
            self.msg.set("部品をドラッグで移動、右下の赤い■で大きさ変更")

    def set_tool_select(self):
        self.tool = None
        self.palette.selection_clear(0, "end")
        self.palette.selection_set(0)

    def on_press(self, ev):
        self.canvas.focus_set()
        px, py, cx, cy = self.pos(ev)
        p, s, hd = self.cur_panel(), self.vcell(), self.handle()
        if self.tool:
            if 0 <= cx < p["cols"] and 0 <= cy < p["rows"]:
                self.drag = {"mode": "new", "x0": cx, "y0": cy}
                self.calc_ghost(cx, cy)
                self.draw_ghost()
            return
        sw = self.sel_widget()
        if sw:
            hx, hy = (sw["x"] + sw["w"]) * s, (sw["y"] + sw["h"]) * s
            if hx - hd <= px <= hx and hy - hd <= py <= hy:
                self.drag = {"mode": "resize", "id": sw["id"]}
                return
        wd = self.hit(cx, cy)
        self.sel_id = wd["id"] if wd else None
        if wd:
            self.drag = {"mode": "move", "id": wd["id"], "ox": cx - wd["x"], "oy": cy - wd["y"]}
        self.ghost = None
        self.redraw()
        self.update_props()

    def calc_ghost(self, cx, cy):
        p, d = self.cur_panel(), self.drag
        ign = None
        if d["mode"] == "new":
            mw, mh = core.min_size(self.tool)
            w = max(abs(cx - d["x0"]) + 1, mw)
            h = max(abs(cy - d["y0"]) + 1, mh)
            x = max(0, min(min(d["x0"], cx), p["cols"] - w))
            y = max(0, min(min(d["y0"], cy), p["rows"] - h))
        else:
            ign = next((w for w in p["widgets"] if w["id"] == d["id"]), None)
            if ign is None:
                self.ghost = None
                return
            if d["mode"] == "move":
                w, h = ign["w"], ign["h"]
                x = max(0, min(cx - d["ox"], p["cols"] - w))
                y = max(0, min(cy - d["oy"], p["rows"] - h))
            else:  # resize
                mw, mh = core.min_size(ign["type"])
                x, y = ign["x"], ign["y"]
                w = max(mw, cx - x + 1)
                h = max(mh, cy - y + 1)
        self.ghost = (x, y, w, h, core.can_place(p, x, y, w, h, ign))

    def on_motion(self, ev):
        if not self.drag:
            return
        _, _, cx, cy = self.pos(ev)
        self.calc_ghost(cx, cy)
        self.draw_ghost()

    def on_release(self, ev):
        d, g = self.drag, self.ghost
        self.drag = self.ghost = None
        if d and g:
            x, y, w, h, ok = g
            p = self.cur_panel()
            if not ok:
                self.msg.set("そこには置けません（範囲外か他の部品と重なっています）")
            elif d["mode"] == "new":
                self.push_undo()
                wd = core.make_widget(self.doc, self.tool, x, y, w, h)
                p["widgets"].append(wd)
                self.sel_id = wd["id"]
                self.set_tool_select()
                self.msg.set(f"{wd['id']} を置きました")
            else:
                wd = next((q for q in p["widgets"] if q["id"] == d["id"]), None)
                if wd and (wd["x"], wd["y"], wd["w"], wd["h"]) != (x, y, w, h):
                    self.push_undo()
                    wd.update(x=x, y=y, w=w, h=h)
        self.refresh()

    def on_double(self, ev):
        _, _, cx, cy = self.pos(ev)
        wd = self.hit(cx, cy)
        if wd and wd["type"] in ("panel", "tabs"):
            self.sel_id = wd["id"]
            self.enter_selected()

    # ---------------------------------------------------------------- 操作
    def nudge(self, dx, dy):
        wd = self.sel_widget()
        if not wd:
            return "break"
        nx, ny = wd["x"] + dx, wd["y"] + dy
        if core.can_place(self.cur_panel(), nx, ny, wd["w"], wd["h"], wd):
            self.push_undo()
            wd.update(x=nx, y=ny)
            self.refresh()
        return "break"

    def delete_selected(self):
        wd = self.sel_widget()
        if not wd:
            return
        self.push_undo()
        self.cur_panel()["widgets"].remove(wd)
        self.sel_id = None
        self.refresh()

    def duplicate_selected(self):
        wd = self.sel_widget()
        if not wd:
            self.msg.set("複製する部品を選んでください")
            return
        before = json.dumps(self.doc)
        new = core.duplicate_widget(self.doc, self.cur_panel(), wd)
        if new is None:
            self.err("複製を置く空きがありません（パネルを広げるか、部品を動かしてください）")
            return
        self.push_undo(before)
        self.sel_id = new["id"]
        self.refresh()
        self.msg.set(f"{wd['id']} を {new['id']} として複製しました")

    def enter_selected(self):
        wd = self.sel_widget()
        if not wd or wd["type"] not in ("panel", "tabs"):
            self.err("パネルかタブを選んでください")
            return
        idx = 0
        if wd["type"] == "tabs":
            try:
                idx = int(self.vars["itab"].get()) - 1
            except ValueError:
                idx = 0
            idx = max(0, min(idx, len(wd["tabs"]) - 1))
        self.stack.append((wd["id"], idx))
        self.sel_id = None
        self.refresh()

    def go_up(self):
        if self.stack:
            wid, idx = self.stack.pop()
            self.sel_id = wid
            self.vars["itab"].set(str(idx + 1))
            self.refresh()

    # ---------------------------------------------------------------- 右の欄
    def update_props(self):
        v = self.vars
        wd = self.sel_widget()
        p = self.cur_panel()
        v["pcols"].set(str(p["cols"]))
        v["prows"].set(str(p["rows"]))
        v["pgcols"].set(",".join(map(str, core.grow_list(p, "cols"))))
        v["pgrows"].set(",".join(map(str, core.grow_list(p, "rows"))))
        if not wd:
            for k in ("id", "text", "x", "y", "w", "h", "icols", "irows"):
                v[k].set("")
            return
        for k in ("id", "text", "x", "y", "w", "h"):
            v[k].set(str(wd[k]))
        subs = core.child_panels(wd)
        if subs:
            try:
                i = int(v["itab"].get()) - 1
            except ValueError:
                i = 0
            i = max(0, min(i, len(subs) - 1))
            v["itab"].set(str(i + 1))
            v["icols"].set(str(subs[i]["cols"]))
            v["irows"].set(str(subs[i]["rows"]))
        else:
            v["icols"].set("")
            v["irows"].set("")

    def apply_props(self):
        wd = self.sel_widget()
        if not wd:
            return
        v = self.vars
        try:
            x, y, w, h = (int(v[k].get()) for k in ("x", "y", "w", "h"))
        except ValueError:
            return self.err("x, y, 横マス, 縦マスは整数で入力してください")
        new_id = v["id"].get().strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", new_id):
            return self.err("id は英数字と _ だけ（先頭は英字か _）にしてください")
        used = {q["id"] for q in core.all_widgets(self.doc["panel"]) if q is not wd}
        if new_id in used:
            return self.err("その id は他の部品が使っています")
        mw, mh = core.min_size(wd["type"])
        if w < mw or h < mh:
            return self.err(f"この部品の最小サイズは {mw}×{mh} マスです")
        if not core.can_place(self.cur_panel(), x, y, w, h, wd):
            return self.err("範囲外か、他の部品と重なっています")
        old_id = wd["id"]
        self.push_undo()
        wd.update(id=new_id, text=v["text"].get(), x=x, y=y, w=w, h=h)
        core.fix_children(wd)
        self.sel_id = new_id
        self.refresh()
        if new_id != old_id:
            self.rename_in_handlers(old_id, new_id)

    def rename_in_handlers(self, old_id, new_id):
        """id を変えたとき、handlers ファイルの on_<id> と ui.get("id") などを書き換えるか聞く"""
        if not self.path:
            return
        path = core.handlers_path(self.path)
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8") as f:
            src = f.read()
        new_src, n_func, n_call = core.rename_id_in_source(src, old_id, new_id)
        if n_func + n_call == 0:
            return
        name = os.path.basename(path)
        if core.defines_handler(src, new_id) and core.defines_handler(src, old_id):
            self.err(
                f"{name} に on_{new_id} が既にあるため、書き換えませんでした。\n"
                f"on_{old_id} は手で直してください。"
            )
            return
        if not messagebox.askyesno(
            "handlers も直しますか？",
            f"{name} の中の id '{old_id}' を '{new_id}' に書き換えますか？\n\n"
            f"・関数名 on_{old_id}（呼び出しを含む）: {n_func} か所\n"
            f'・ui.get("{old_id}") などの id: {n_call} か所',
            parent=self.root,
        ):
            self.msg.set(f"{name} は書き換えませんでした（実行すると on_{old_id} が警告されます）")
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_src)
        self.msg.set(
            f"{name} の '{old_id}' を '{new_id}' に書き換えました（{n_func + n_call} か所）。"
            "レイアウトも保存してください"
        )

    def apply_inner(self):
        wd = self.sel_widget()
        if not wd or wd["type"] not in ("panel", "tabs"):
            return self.err("パネルかタブを選んでください")
        try:
            cols, rows = int(self.vars["icols"].get()), int(self.vars["irows"].get())
            idx = int(self.vars["itab"].get()) - 1
        except ValueError:
            return self.err("整数で入力してください")
        subs = core.child_panels(wd)
        if not (0 <= idx < len(subs)):
            return self.err("そのタブ番号はありません")
        sub = subs[idx]
        if not self.size_ok(sub, cols, rows):
            return
        self.push_undo()
        sub.update(cols=cols, rows=rows)
        trimmed = core.trim_grow(sub)
        self.refresh()
        if trimmed:
            self.msg.set("範囲外になった伸びる列・行を取り除きました")

    def apply_panel_size(self):
        try:
            cols, rows = int(self.vars["pcols"].get()), int(self.vars["prows"].get())
        except ValueError:
            return self.err("整数で入力してください")
        try:
            gx, gy = (core.parse_grow(self.vars[k].get()) for k in ("pgcols", "pgrows"))
        except ValueError:
            return self.err("伸びる列・行は「3,10」のように整数をカンマ区切りで入力してください")
        if any(not 0 <= i < cols for i in gx) or any(not 0 <= j < rows for j in gy):
            return self.err(
                f"伸びる列は 0〜{cols - 1}、伸びる行は 0〜{rows - 1} の番号で入力してください"
            )
        p = self.cur_panel()
        if not self.size_ok(p, cols, rows):
            return
        self.push_undo()
        p.update(cols=cols, rows=rows)
        core.set_grow(p, "cols", gx)
        core.set_grow(p, "rows", gy)
        self.refresh()

    def size_ok(self, panel, cols, rows):
        need_c = max((w["x"] + w["w"] for w in panel["widgets"]), default=1)
        need_r = max((w["y"] + w["h"] for w in panel["widgets"]), default=1)
        if cols < max(1, need_c) or rows < max(1, need_r):
            self.err(f"中の部品が入らなくなります（最低 {need_c}×{need_r} マス必要）")
            return False
        if cols > 200 or rows > 200:
            self.err("大きすぎます（200マスまで）")
            return False
        return True

    # ---------------------------------------------------------------- 設定
    def set_title(self):
        t = simpledialog.askstring(
            "画面のタイトル",
            "ウィンドウのタイトル:",
            initialvalue=self.doc["title"],
            parent=self.root,
        )
        if t:
            self.push_undo()
            self.doc["title"] = t
            self.refresh()

    def set_cell(self):
        n = simpledialog.askinteger(
            "1マスの大きさ",
            "1マスのピクセル数 (16〜96、96dpi の画面での大きさ):",
            initialvalue=self.doc["cell"],
            minvalue=16,
            maxvalue=96,
            parent=self.root,
        )
        if n:
            self.push_undo()
            self.doc["cell"] = n
            self.refresh()

    # ---------------------------------------------------------------- ファイル
    def confirm_discard(self):
        if not self.dirty:
            return True
        r = messagebox.askyesnocancel("確認", "変更を保存しますか？")
        if r is None:
            return False
        if r:
            return self.save()
        return True

    def reset_state(self):
        self.stack, self.sel_id, self.undo_stack, self.redo_stack = [], None, [], []
        self.dirty = False

    def new(self):
        if self.confirm_discard():
            self.doc, self.path = core.new_doc(), None
            self.reset_state()
            self.refresh()

    def open_dialog(self):
        if not self.confirm_discard():
            return
        path = filedialog.askopenfilename(filetypes=[("レイアウト", "*.json"), ("すべて", "*")])
        if path:
            self.load_path(path)
            self.refresh()

    def load_path(self, path):
        try:
            self.doc = core.load(path)
        except Exception as ex:  # noqa: BLE001
            self.err(f"開けませんでした: {ex}")
            return
        self.path = path
        self.reset_state()
        problems = core.validate(self.doc)
        if problems:
            self.err("このファイルには問題があります:\n" + "\n".join(problems[:8]))

    def save(self):
        if not self.path:
            return self.save_as()
        core.save(self.path, self.doc)
        self.dirty = False
        self.msg.set(f"保存しました: {self.path}")
        self.refresh()
        return True

    def save_as(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("レイアウト", "*.json")]
        )
        if not path:
            return False
        self.path = path
        return self.save()

    def write_handlers(self, every=False):
        """handlers ファイルに on_<id>(ui) のひな形を書き足す（選択中の部品、または全部品）"""
        if every:
            widgets = list(core.all_widgets(self.doc["panel"]))
        else:
            wd = self.sel_widget()
            if not wd:
                self.err("動作を書く部品を選んでください")
                return
            if wd["type"] not in core.EVENTS:
                names = "・".join(core.WIDGET_TYPES[t][0] for t in core.EVENTS)
                self.err(
                    f"{core.WIDGET_TYPES[wd['type']][0]}は操作で呼ばれる動作がありません。\n"
                    f"動作を書けるのは {names} です。"
                )
                return
            widgets = [wd]
        if not self.path and not self.save():  # ファイル名はレイアウトの保存先で決まる
            return
        path = core.handlers_path(self.path)
        added, already = core.add_handler_stubs(path, widgets)
        name = os.path.basename(path)
        if added:
            self.msg.set(
                f"{name} に {', '.join(added)} を追加しました（エディタで中身を書いてください）"
            )
        elif already:
            self.msg.set(f"{name} には {', '.join(already)} が既にあります")
        else:
            self.msg.set("動作を書ける部品がありません")

    def run(self):
        if not self.save():
            return
        problems = core.validate(self.doc)
        if problems:
            self.err("このレイアウトには問題があります:\n" + "\n".join(problems[:8]))
        subprocess.Popen([sys.executable, "-m", "hougan", "run", self.path])
        self.msg.set("実行しました（別ウィンドウ）")

    def quit(self):
        if self.confirm_discard():
            self.root.destroy()


def open_editor(path=None):
    """エディタを開き、閉じるまで待つ（hougan edit）"""
    screen.set_dpi_aware()  # Windows: OS による引き伸ばし（ぼやける）を止め、自分で拡大する
    root = tk.Tk()
    Editor(root, path)
    root.mainloop()
