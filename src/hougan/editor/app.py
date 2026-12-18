"""方眼GUIエディタの本体: 方眼紙に部品を置いて GUI のレイアウトを作る

使い方:  uv run hougan edit [layout.json]
  1. 左の一覧から部品を選ぶ → 方眼をクリック（またはドラッグで大きさ指定）
  2. 「▶ 選択・移動」で部品をドラッグ移動、右下の■をドラッグで大きさ変更
     （Shift+クリックや、部品の無い所からのドラッグで、いくつか選んでまとめて動かせる。
     Ctrl+C / Ctrl+X / Ctrl+V でコピー・切り取り・貼り付け。「整列」メニューで端をそろえる）
  3. パネル/タブはダブルクリックで中身を編集
  4. 方眼を右クリックで、その列・行を「伸びる」に切り替え（ウィンドウを広げたとき伸びる）
  （「Tab の順番」メニューで、実行したとき Tab キーで移る順番を確かめ・変えられる）
  5. F5 で実行して確認
表示は画面の DPI に合わせて拡大する（Ctrl++ / Ctrl+- / Ctrl+0 で拡大・縮小・自動に戻す。
Ctrl+マウスホイールでも拡大・縮小できる）。
拡大・縮小は見え方だけで、レイアウトの cell は変わらない。
"""

import json
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from hougan import checks, core, menu, screen, tips
from hougan import ui as ui_module
from hougan.editor import model, sidebar
from hougan.editor.grid import GridView

START_MESSAGE = "部品を選んで方眼をクリック／ドラッグ"
MOVE_MESSAGE = "部品をドラッグで移動、右下の赤い■で大きさ変更（Shift+クリックで複数選択）"


class Editor:
    def __init__(self, root, path=None):
        self.root = root
        self.doc = core.new_doc()
        self.path = None
        self.dirty = False
        self.stack = []  # 編集中の階層 [(部品id, タブ番号0始まり), ...]
        self.selection = []  # 選択中の部品の id（いま編集中のパネルの中。選んだ順）
        self.tool = None  # None=選択・移動 / それ以外は置く部品の type
        self.drag = None
        self.ghosts = []  # ドラッグ中の枠 [(x, y, w, h, 置けるか), ...]
        self.history = model.History()
        self.warned = []  # ダイアログで知らせた問題（保存のとき、これ以外が無ければ出し直さない）
        self.crumbs = ["画面"]
        self.vars = {k: tk.StringVar() for k in sidebar.VAR_NAMES}
        self.msg = tk.StringVar(value=START_MESSAGE)
        self.show_tab = tk.BooleanVar(value=False)  # 部品に Tab キーで移る順番を出すか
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
        menus = (
            (
                "ファイル",
                (
                    ("新規", self.new),
                    ("開く... (Ctrl+O)", self.open_dialog),
                    ("保存 (Ctrl+S)", self.save),
                    ("名前を付けて保存...", self.save_as),
                    None,
                    ("実行 (F5)", self.run),
                    None,
                    ("終了", self.quit),
                ),
            ),
            (
                "編集",
                (
                    ("元に戻す (Ctrl+Z)", self.undo),
                    ("やり直す (Ctrl+Y)", self.redo),
                    None,
                    ("切り取り (Ctrl+X)", self.cut_selected),
                    ("コピー (Ctrl+C)", self.copy_selected),
                    ("貼り付け (Ctrl+V)", self.paste),
                    None,
                    ("選択中の部品を複製 (Ctrl+D)", self.duplicate_selected),
                    ("選択中の部品を削除 (Delete)", self.delete_selected),
                    ("すべて選択 (Ctrl+A)", self.select_all),
                    None,
                    ("動作を書く（選択中の部品） (Ctrl+E)", self.write_handlers),
                    ("動作をまとめて書く（全部品）", lambda: self.write_handlers(every=True)),
                ),
            ),
            ("整列", self.align_items()),
            ("Tab の順番", self.tab_items()),
            (
                "設定",
                (
                    ("画面のタイトル...", self.set_title),
                    ("メニューバー...", self.edit_menu),
                    ("右クリックメニュー...", self.edit_popups),
                    ("閉じるときの確認...", self.set_confirm_close),
                    ("1マスの大きさ(px)...", self.set_cell),
                ),
            ),
            (
                "表示",
                (
                    ("拡大 (Ctrl++ / Ctrl+ホイール)", lambda: self.step_zoom(1)),
                    ("縮小 (Ctrl+- / Ctrl+ホイール)", lambda: self.step_zoom(-1)),
                    ("画面に合わせる（自動） (Ctrl+0)", lambda: self.set_zoom(None)),
                ),
            ),
        )
        for name, items in menus:
            sub = tk.Menu(m, tearoff=0)
            m.add_cascade(label=name, menu=sub)
            add_menu_items(sub, items)

        keys = {
            # Ctrl+= は US 配列で「+」のキー（Shift なしでも拡大できるように）。
            # JIS 配列の Ctrl+; は、クリップボード履歴などの常駐ツールと重なりやすいので使わない
            "<Control-plus>": lambda: self.step_zoom(1),
            "<Control-equal>": lambda: self.step_zoom(1),
            "<Control-KP_Add>": lambda: self.step_zoom(1),
            "<Control-minus>": lambda: self.step_zoom(-1),
            "<Control-KP_Subtract>": lambda: self.step_zoom(-1),
            "<Control-0>": lambda: self.set_zoom(None),
            "<Control-s>": self.save,
            "<Control-o>": self.open_dialog,
            "<Control-z>": self.undo,
            "<Control-y>": self.redo,
            "<Control-Z>": self.redo,  # Ctrl+Shift+Z
            "<F5>": self.run,
            "<Control-e>": self.write_handlers,
        }
        for key, func in keys.items():
            self.root.bind(key, lambda e, func=func: func())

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
        left, self.palette = sidebar.build_palette(body, self.on_palette)
        left.pack(side="left", fill="y")
        self.grid = GridView(body, lambda: self.doc["cell"])
        self.grid.frame.pack(side="left", fill="both", expand=True)
        sidebar.build_props(body, self).pack(side="left", fill="y")

        c = self.canvas = self.grid.canvas
        c.bind("<ButtonPress-1>", self.on_press)
        # Shift / Ctrl を押しながらのクリックで、選択に足す・外す（空いた所からは範囲を足す）
        c.bind("<Shift-ButtonPress-1>", lambda e: self.on_press(e, add=True))
        c.bind("<Control-ButtonPress-1>", lambda e: self.on_press(e, add=True))
        c.bind("<B1-Motion>", self.on_motion)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Double-Button-1>", self.on_double)
        c.bind("<Button-3>", self.on_context)
        # Ctrl+マウスホイールで拡大・縮小（MouseWheel。Tk 8.6 の Linux だけは Button-4/5 で届く）
        c.bind("<Control-MouseWheel>", lambda e: self.step_zoom(1 if e.delta > 0 else -1))
        c.bind("<Control-Button-4>", lambda e: self.step_zoom(1))
        c.bind("<Control-Button-5>", lambda e: self.step_zoom(-1))
        # 部品を扱うキーは方眼にだけ付ける（ウィンドウ全体に付けると、右の欄の入力欄での
        # Ctrl+C（文字のコピー）や Delete（文字の削除）まで部品の操作になる）
        keys = {
            "<Delete>": self.delete_selected,
            "<Control-d>": self.duplicate_selected,
            "<Control-c>": self.copy_selected,
            "<Control-x>": self.cut_selected,
            "<Control-v>": self.paste,
            "<Control-a>": self.select_all,
            "<Escape>": self.clear_selection,
        }
        for key, func in keys.items():
            c.bind(key, lambda e, func=func: (func(), "break")[1])
        for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            c.bind(f"<Key-{key}>", lambda e, dx=dx, dy=dy: self.nudge(dx, dy))

    # ---------------------------------------------------------------- 状態
    def cur_panel(self):
        """いま編集中のパネル（消えた階層はここで取り除く）"""
        p, self.stack, self.crumbs = model.resolve(self.doc, self.stack)
        return p

    @property
    def sel_id(self):
        """1 つだけ選んでいるときはその id（何も選んでいない・2 つ以上選んでいるときは None）"""
        return self.selection[0] if len(self.selection) == 1 else None

    @sel_id.setter
    def sel_id(self, wid):
        self.selection = [] if wid is None else [wid]

    def sel_widget(self):
        """1 つだけ選んでいるときの、その部品"""
        if self.sel_id is None:
            return None
        return model.find(self.cur_panel(), self.sel_id)

    def selected_widgets(self):
        """選択中の部品（いま編集中のパネルに無いものは除く。置いた順）"""
        return [wd for wd in self.cur_panel()["widgets"] if wd["id"] in self.selection]

    def select_all(self):
        self.selection = [wd["id"] for wd in self.cur_panel()["widgets"]]
        self.refresh()
        self.tell_selection()

    def clear_selection(self):
        self.selection = []
        self.refresh()

    def tell_selection(self):
        """2 つ以上選んでいるとき、できることを下の欄に出す"""
        n = len(self.selected_widgets())
        if n > 1:
            self.msg.set(
                f"{n} 個を選択中（ドラッグ・矢印キーでまとめて移動、Delete で削除、"
                "Ctrl+C / Ctrl+X でコピー・切り取り）"
            )
        elif "個を選択中" in self.msg.get():  # 選び直したら、前の数の案内を残さない
            self.msg.set(MOVE_MESSAGE)

    def push_undo(self, before=None):
        """変更の直前に呼ぶ（before: 変更前の状態。省略すると今の状態）。
        新しい変更をすると、やり直しの履歴は消える"""
        self.history.push(before if before is not None else self.doc)
        self.dirty = True

    def undo(self):
        self._restore(self.history.undo(self.doc), "これ以上戻せません")

    def redo(self):
        self._restore(self.history.redo(self.doc), "これ以上やり直せません")

    def _restore(self, doc, none_message):
        if doc is None:
            self.msg.set(none_message)
            return
        self.doc = doc
        self.dirty = True
        self.refresh()

    def err(self, text):
        messagebox.showwarning("確認", text)

    # ---------------------------------------------------------------- 描画
    def refresh(self):
        self.redraw()
        self.update_props()
        self.up_btn.config(state="normal" if self.stack else "disabled")
        self.crumb.config(text="  >  ".join(self.crumbs))
        name = os.path.basename(self.path) if self.path else "（未保存）"
        self.root.title(f"方眼GUIエディタ - {name}{' *' if self.dirty else ''}")

    def redraw(self):
        p = self.cur_panel()
        ids = {wd["id"] for wd in p["widgets"]}
        self.selection = [wid for wid in self.selection if wid in ids]  # 消えた部品は外す
        numbers = model.tab_numbers(p) if self.show_tab.get() else None
        self.grid.draw(p, set(self.selection), self.ghosts, numbers)

    # ---------------------------------------------------------------- 表示の倍率
    def set_zoom(self, zoom):
        """表示の倍率を変える（None で自動に戻す）。見え方だけで、レイアウトは変わらない"""
        self.grid.set_zoom(zoom)
        self._zoomed()

    def step_zoom(self, d):
        """表示の倍率を 1 段階上げる（d=1）／下げる（d=-1）"""
        self.grid.step_zoom(d)
        self._zoomed()

    def _zoomed(self):
        self.redraw()
        how = "自動" if self.grid.zoom is None else "手動"
        percent = round(self.grid.zoom_factor() * 100)
        self.msg.set(f"表示の倍率: {percent}%（{how}。Ctrl++ / Ctrl+- / Ctrl+0）")

    # ---------------------------------------------------------------- マウス
    def on_context(self, ev):
        """右クリック: その列・行の「伸びる」を切り替えるメニューを出す。
        部品を 2 つ以上選んでいれば、整列のメニューも出す"""
        _, _, cx, cy = self.grid.pos(ev)
        p = self.cur_panel()
        if not (0 <= cx < p["cols"] and 0 <= cy < p["rows"]):
            return
        menu = tk.Menu(self.root, tearoff=0)
        if len(self.selected_widgets()) > 1:
            sub = tk.Menu(menu, tearoff=0)
            add_menu_items(sub, self.align_items())
            menu.add_cascade(label="整列", menu=sub)
            menu.add_separator()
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
        self.msg.set(model.grow_message(axis, i, on))
        self.refresh()

    def on_palette(self, tool):
        self.tool = tool
        if tool:
            mw, mh = core.min_size(tool)
            self.msg.set(
                f"{core.WIDGET_TYPES[tool][0]}: 最小 {mw}×{mh} マス。"
                "クリックで置く／ドラッグで大きさ指定"
            )
        else:
            self.msg.set(MOVE_MESSAGE)

    def set_tool_select(self):
        self.tool = None
        self.palette.selection_clear(0, "end")
        self.palette.selection_set(0)

    def on_press(self, ev, add=False):
        """左ボタンを押した。add: Shift / Ctrl を押しながら（選択に足す・外す）"""
        self.canvas.focus_set()
        px, py, cx, cy = self.grid.pos(ev)
        p = self.cur_panel()
        self.ghosts = []
        if self.tool:
            if 0 <= cx < p["cols"] and 0 <= cy < p["rows"]:
                self.drag = {"mode": "new", "x0": cx, "y0": cy}
                self.update_ghost(cx, cy)
            return
        sw = self.sel_widget()
        if not add and sw and self.grid.on_handle(sw, px, py):
            self.drag = {"mode": "resize", "id": sw["id"]}
            return
        wd = model.hit(p, cx, cy)
        if wd is None:  # 空いた所: ドラッグで範囲を選ぶ（add なら今の選択に足す）
            base = list(self.selection) if add else []
            self.drag = {"mode": "band", "x0": cx, "y0": cy, "base": base}
            self.selection = list(base)
        elif add:
            if wd["id"] in self.selection:
                self.selection.remove(wd["id"])
            else:
                self.selection.append(wd["id"])
            self.drag = None
        elif wd["id"] in self.selection and len(self.selection) > 1:
            self.drag = {"mode": "group", "x0": cx, "y0": cy, "delta": (0, 0), "ok": True}
        else:
            self.selection = [wd["id"]]
            self.drag = {"mode": "move", "id": wd["id"], "ox": cx - wd["x"], "oy": cy - wd["y"]}
        self.redraw()
        self.update_props()
        self.tell_selection()

    def update_ghost(self, cx, cy):
        g = model.ghost(self.cur_panel(), self.drag, cx, cy, self.tool)
        self.ghosts = [g] if g else []
        self.grid.draw_ghosts(self.ghosts)

    def on_motion(self, ev):
        d = self.drag
        if not d:
            return
        cx, cy = self.grid.pos(ev)[2:]
        if d["mode"] == "band":
            d["band"] = (d["x0"], d["y0"], cx, cy)
            inside = model.in_band(self.cur_panel(), *d["band"])
            self.selection = d["base"] + [i for i in inside if i not in d["base"]]
            self.redraw()
            self.grid.draw_band(d["band"])
        elif d["mode"] == "group":
            rects, d["delta"], d["ok"] = model.move_group(
                self.cur_panel(), self.selection, cx - d["x0"], cy - d["y0"]
            )
            self.ghosts = [(*r, d["ok"]) for r in rects]
            self.grid.draw_ghosts(self.ghosts)
        else:
            self.update_ghost(cx, cy)

    def on_release(self, ev):
        d, ghosts = self.drag, self.ghosts
        self.drag, self.ghosts = None, []
        if d and d["mode"] == "band":
            self.refresh()
            self.tell_selection()
            return
        if d and d["mode"] == "group":
            if not d["ok"]:
                self.msg.set("そこには置けません（他の部品と重なっています）")
            elif d["delta"] != (0, 0):
                self.move_selected(*d["delta"])
        elif d and ghosts:
            x, y, w, h, ok = ghosts[0]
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
                wd = model.find(p, d["id"])
                if wd and (wd["x"], wd["y"], wd["w"], wd["h"]) != (x, y, w, h):
                    self.push_undo()
                    wd.update(x=x, y=y, w=w, h=h)
        self.refresh()

    def on_double(self, ev):
        wd = model.hit(self.cur_panel(), *self.grid.pos(ev)[2:])
        if wd and wd["type"] in ("panel", "tabs"):
            self.sel_id = wd["id"]
            self.enter_selected()

    # ---------------------------------------------------------------- 操作
    def align_items(self):
        """整列のメニューの項目（(名前, 関数) か、区切りの None）"""
        items = []
        for how, (name, _) in model.ALIGNS.items():
            if how in ("top", "width", "hspace"):
                items.append(None)
            items.append((name, lambda how=how: self.align_selected(how)))
        return tuple(items)

    def align_selected(self, how):
        """選択中の部品を how（model.ALIGNS のキー）でそろえる。そろえられなければ何も変えない"""
        rects, problem = model.align(self.cur_panel(), self.selection, how)
        if problem:
            self.msg.set(problem)
            return
        group = self.selected_widgets()
        if all((wd["x"], wd["y"], wd["w"], wd["h"]) == rects[wd["id"]] for wd in group):
            self.msg.set("もうそろっています")
            return
        self.push_undo()
        for wd in group:
            x, y, w, h = rects[wd["id"]]
            wd.update(x=x, y=y, w=w, h=h)
        self.refresh()
        name = model.ALIGNS[how][0]
        self.msg.set(f"{len(group)} 個を「{name}」でそろえました（Ctrl+Z で元に戻せます）")

    def tab_items(self):
        """「Tab の順番」メニューの項目"""
        items = [("Tab の順番を表示", self.redraw, self.show_tab), None]
        for how, name in model.TAB_MOVES.items():
            items.append((f"選択中の部品を{name}", lambda how=how: self.reorder_tab(how)))
        items += [None, ("位置の順に並べ直す（上の行から、左から右へ）", self.sort_tab)]
        return tuple(items)

    def reorder_tab(self, how):
        """選択中の部品の Tab の順番を変える（how: model.TAB_MOVES のキー）"""
        group = [wd for wd in self.selected_widgets() if wd["type"] in model.TAB_TYPES]
        if not group:
            self.show_tab.set(True)
            self.redraw()
            self.msg.set("Tab キーで止まる部品（ボタン・入力欄など）を選んでください")
            return
        changed = self._set_tab_order(model.reorder_tab(self.cur_panel(), self.selection, how))
        if len(group) == 1:
            n = model.tab_numbers(self.cur_panel())[group[0]["id"]]
            more = "" if changed else "（これ以上動かせません）"
            self.msg.set(f"{group[0]['id']} は Tab で {n} 番目です{more}")

    def sort_tab(self):
        """Tab の順番を、部品の位置の順（上の行から、左から右へ）に並べ直す"""
        if self._set_tab_order(model.reorder_tab(self.cur_panel(), [], "position")):
            self.msg.set("Tab の順番を、位置の順に並べ直しました（Ctrl+Z で元に戻せます）")

    def _set_tab_order(self, widgets):
        """widgets（並べ替えたリスト）を今のパネルに入れ、番号を表示する。変わらなければ False"""
        self.show_tab.set(True)
        p = self.cur_panel()
        if [wd["id"] for wd in widgets] == [wd["id"] for wd in p["widgets"]]:
            self.redraw()
            self.msg.set("Tab の順番は変わりません")
            return False
        self.push_undo()
        p["widgets"][:] = widgets
        self.refresh()
        return True

    def move_selected(self, dx, dy):
        """選択中の部品をまとめて (dx, dy) マス動かす。はみ出す・重なるなら動かさない"""
        rects, delta, ok = model.move_group(self.cur_panel(), self.selection, dx, dy)
        if not rects or not ok or delta != (dx, dy):
            return False
        self.push_undo()
        for wd, (x, y, _, _) in zip(self.selected_widgets(), rects, strict=True):
            wd.update(x=x, y=y)
        self.refresh()
        return True

    def nudge(self, dx, dy):
        """矢印キー: 選択中の部品を 1 マス動かす"""
        self.move_selected(dx, dy)
        return "break"  # 方眼のスクロールは起こさない

    def delete_selected(self):
        group = self.selected_widgets()
        if not group:
            return
        self.push_undo()
        for wd in group:
            self.cur_panel()["widgets"].remove(wd)
        self.selection = []
        self.refresh()
        if len(group) > 1:
            self.msg.set(f"{len(group)} 個を削除しました（Ctrl+Z で元に戻せます）")

    def duplicate_selected(self):
        group = self.selected_widgets()
        if not group:
            self.msg.set("複製する部品を選んでください")
            return
        clip = model.copy_widgets(self.cur_panel(), self.selection)
        new = self.paste_clip(clip, "複製を置く空きがありません")
        if new and len(new) == 1:
            self.msg.set(f"{group[0]['id']} を {new[0]['id']} として複製しました")
        elif new:
            self.msg.set(f"{len(new)} 個を複製しました")

    # ---------------------------------------------------------------- コピーと貼り付け
    def clip_put(self, text):
        """クリップボードに文字を入れる（ほかのアプリや、別に開いたエディタでも読める）"""
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def clip_get(self):
        """クリップボードの文字（空・文字でないときは ""）"""
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    def copy_selected(self):
        """選択中の部品を、JSON の文字にしてクリップボードに入れる"""
        group = self.selected_widgets()
        if not group:
            self.msg.set("コピーする部品を選んでください")
            return False
        self.clip_put(model.copy_widgets(self.cur_panel(), self.selection))
        self.msg.set(
            f"{len(group)} 個をコピーしました（Ctrl+V で貼り付け。"
            "別のパネルやタブ、別に開いたエディタにも貼れます）"
        )
        return True

    def cut_selected(self):
        n = len(self.selected_widgets())
        if self.copy_selected():
            self.delete_selected()
            self.msg.set(
                f"{n} 個を切り取りました（Ctrl+V で貼り付け。"
                "別のパネルやタブ、別に開いたエディタにも貼れます）"
            )

    def paste(self):
        """クリップボードの部品を、いま編集中のパネルに貼り付ける"""
        text = self.clip_get()
        if not text.strip():
            self.msg.set("先に部品をコピー（Ctrl+C）か切り取り（Ctrl+X）してください")
            return
        clip = model.widgets_from_text(text)
        if clip is None:
            self.msg.set(
                "クリップボードの文字は hougan の部品ではありません"
                "（部品を選んで Ctrl+C でコピーしてから貼り付けます）"
            )
            return
        new = self.paste_clip(clip, "貼り付ける空きがありません")
        if new:
            self.msg.set(f"{len(new)} 個を貼り付けました")

    def paste_clip(self, clip, no_room):
        """clip の部品をいま編集中のパネルに置き、置いた部品を選ぶ。置けなければ知らせて None"""
        before = json.dumps(self.doc)
        new = model.paste_widgets(self.doc, self.cur_panel(), clip)
        if new is None:
            self.err(f"{no_room}（パネルを広げるか、部品を動かしてください）")
            return None
        self.push_undo(before)
        self.selection = [wd["id"] for wd in new]
        self.refresh()
        return new

    def enter_selected(self):
        wd = self.sel_widget()
        if not wd or wd["type"] not in ("panel", "tabs"):
            self.err("パネルかタブを選んでください")
            return
        idx = 0
        if wd["type"] == "tabs":
            idx = model.tab_index(self.vars["itab"].get(), len(wd["tabs"]))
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
        sidebar.show_columns(self, wd)
        can_align = bool(wd) and wd["type"] in core.ALIGN_TYPES
        self.align_box.configure(state="readonly" if can_align else "disabled")
        if not wd:
            for k in ("id", "text", "tip", "align", "x", "y", "w", "h", "icols", "irows"):
                v[k].set("")
            return
        for k in ("id", "text", "x", "y", "w", "h"):
            v[k].set(str(wd[k]))
        v["tip"].set(wd.get("tip", ""))
        v["align"].set(sidebar.ALIGN_LABELS[wd.get("align", "left")] if can_align else "")
        subs = core.child_panels(wd)
        if subs:
            i = model.tab_index(v["itab"].get(), len(subs))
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
        problem = model.props_problem(self.doc, self.cur_panel(), wd, new_id, x, y, w, h)
        if problem:
            return self.err(problem)
        tip = v["tip"].get().strip()
        if tip and wd["type"] in tips.NO_TIP_TYPES:
            return self.err("パネル・タブには説明を付けられません（中の部品に付けてください）")
        columns = None
        if wd["type"] == "table":
            columns = self.read_columns(wd)
            if isinstance(columns, str):
                return self.err(columns)
            # セルの編集（edit）は、エディタの欄に無いので、同じ見出しの列のものを引き継ぐ
            edits = {c.title: c.edit for c in core.table_columns(wd)}
            columns = [core.Column(*c[:3], edits.get(c[0], False)) for c in columns]
        old_id = wd["id"]
        self.push_undo()
        wd.update(id=new_id, text=v["text"].get(), x=x, y=y, w=w, h=h)
        if columns is not None:
            core.set_table_columns(wd, columns)
        if tip:
            wd["tip"] = tip
        else:
            wd.pop("tip", None)
        align = sidebar.align_of(v["align"].get())
        if wd["type"] in core.ALIGN_TYPES and align != "left":
            wd["align"] = align
        else:
            wd.pop("align", None)
        core.fix_children(wd)
        self.sel_id = new_id
        self.refresh()
        if new_id != old_id:
            self.rename_in_handlers(old_id, new_id)

    def read_columns(self, wd):
        """右の欄の文字と「表の列」の欄から、表の列を作る
        （[(見出し, 幅のマス or None, 寄せ方), ...]）。
        幅が読めなければ、問題を文字で返す。
        文字（見出し）を変えていなければ、列の並びはそのまま（カンマを含む見出しも保つ）。
        変えていれば、同じ見出しの列の幅と寄せ方を引き継ぐ"""
        widths = []
        for title, var, align_var in self.col_vars:
            align = sidebar.align_of(align_var.get())
            text = var.get().strip()
            if not text:
                widths.append((title, None, align))
                continue
            try:
                width = float(text)
            except ValueError:
                width = 0.0
            if not (0 < width < float("inf")):
                return (
                    f"列「{title}」の幅は、0 より大きい数（マス）で入力してください（空なら自動）"
                )
            widths.append((title, int(width) if width.is_integer() else width, align))
        old = core.table_columns(wd)
        text = self.vars["text"].get()
        if text == ",".join(c.title for c in old) and len(widths) == len(old):
            return widths
        by_title = {}
        for title, width, align in widths:
            by_title.setdefault(title, (width, align))
        return [
            (title, *by_title.get(title, (None, "left")))
            for title in core.split_items(text) or ["列1"]
        ]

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
        wd = model.find(self.cur_panel(), new_id)
        pre = "build_" if wd and wd["type"] == "custom" else "on_"  # 自由枠は build_<id>
        if core.defines_handler(src, new_id) and core.defines_handler(src, old_id):
            self.err(
                f"{name} に {pre}{new_id} が既にあるため、書き換えませんでした。\n"
                f"{pre}{old_id} は手で直してください。"
            )
            return
        if not messagebox.askyesno(
            "handlers も直しますか？",
            f"{name} の中の id '{old_id}' を '{new_id}' に書き換えますか？\n\n"
            f"・関数名 {pre}{old_id}（呼び出しを含む）: {n_func} か所\n"
            f'・ui.get("{old_id}") などの id: {n_call} か所',
            parent=self.root,
        ):
            self.msg.set(f"{name} は書き換えませんでした（実行すると {pre}{old_id} を警告します）")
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
        problem = model.size_problem(sub, cols, rows)
        if problem:
            return self.err(problem)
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
        p = self.cur_panel()
        problem = model.grow_problem(gx, gy, cols, rows) or model.size_problem(p, cols, rows)
        if problem:
            return self.err(problem)
        self.push_undo()
        p.update(cols=cols, rows=rows)
        core.set_grow(p, "cols", gx)
        core.set_grow(p, "rows", gy)
        self.refresh()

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

    def set_confirm_close(self):
        """閉じるときに出す確認の文を決める（空にすると確認しない）"""
        now = self.doc.get("confirm_close")
        if now is True:
            now = ui_module.CLOSE_MESSAGE
        text = simpledialog.askstring(
            "閉じるときの確認",
            "画面を閉じるときに出す確認の文（空にすると確認しない）:\n"
            "動作の中で ui.confirm_close() / ui.confirm_close(False) で切り替えることもできます",
            initialvalue=now if isinstance(now, str) and now else ui_module.CLOSE_MESSAGE,
            parent=self.root,
        )
        if text is None:
            return  # キャンセル
        self.apply_confirm_close(text)

    def apply_confirm_close(self, text):
        text = text.strip()
        if text == (self.doc.get("confirm_close") or ""):
            return
        self.push_undo()
        if text:
            self.doc["confirm_close"] = text
            self.msg.set(f"閉じるときに「{text}」と確認します")
        else:
            self.doc.pop("confirm_close", None)
            self.msg.set("閉じるときに確認しません")
        self.refresh()

    def edit_check(self):
        """選択中の部品の入力チェックを決めるダイアログを開く"""
        wd = self.sel_widget()
        if not wd:
            self.err("入力チェックを付ける部品を 1 つ選んでください")
            return
        if wd["type"] not in checks.RULES_FOR:
            self.err("入力チェックを付けられるのは、入力欄・複数行入力・選択肢・数値入力だけです")
            return
        CheckDialog(self.root, wd, self.apply_check)

    def apply_check(self, form):
        """選択中の部品の入力チェックを、ダイアログの欄の値 form にする（form が None なら外す）。
        書き方に誤りがあれば、変えずにその説明を返す"""
        wd = self.sel_widget()
        if not wd:
            return "部品が選ばれていません"
        rules = None
        if form is not None:
            rules, problem = checks.rules_from_form(wd["type"], form)
            if problem:
                return problem
        if rules == wd.get("check"):
            return None
        self.push_undo()
        if rules:
            wd["check"] = rules
            self.msg.set(
                f"'{wd['id']}' に入力チェックを付けました（handlers で ui.check() を呼ぶ）"
            )
        else:
            wd.pop("check", None)
            self.msg.set(f"'{wd['id']}' の入力チェックを外しました")
        self.refresh()
        return None

    def edit_menu(self):
        """メニューバーを、字下げした文章の形で編集するダイアログを開く"""
        MenuDialog(self.root, menu.menu_to_text(self.doc.get("menu")), self.apply_menu_text)

    def apply_menu_text(self, text):
        """メニューバーを文章 text の内容にする。書き方に誤りがあれば、変えずにその説明を返す"""
        try:
            entries = menu.text_to_menu(text)
        except ValueError as e:
            return str(e)
        trial = {**self.doc, "menu": entries}
        ids = [wd["id"] for wd in core.all_widgets(self.doc["panel"])]
        problems = menu.validate_menu(trial, ids)
        if problems:
            return "\n".join(problems)
        if entries == (self.doc.get("menu") or []):
            return None
        self.push_undo()
        if entries:
            self.doc["menu"] = entries
        else:
            self.doc.pop("menu", None)
        self.refresh()
        self.msg.set(
            f"メニューバーを変えました（項目 {len(menu.menu_items(self.doc))} 個）。"
            "動作は「動作をまとめて書く」で書けます"
        )
        return None

    def edit_popups(self):
        """右クリックメニューを、字下げした文章の形で編集するダイアログを開く"""
        MenuDialog(
            self.root,
            menu.popups_to_text(menu.popup_menus(self.doc)),
            self.apply_popups_text,
            title="右クリックメニュー",
            help_text=menu.POPUP_HELP,
            example=POPUP_EXAMPLE,
        )

    def apply_popups_text(self, text):
        """右クリックメニューを文章 text の内容にする。
        書き方に誤りがあれば、変えずにその説明を返す"""
        try:
            popups = menu.text_to_popups(text)
        except ValueError as e:
            return str(e)
        trial = {**self.doc, "popups": popups}
        ids = [wd["id"] for wd in core.all_widgets(self.doc["panel"])]
        problems = menu.validate_menu(trial, ids)
        if problems:
            return "\n".join(problems)
        if popups == menu.popup_menus(self.doc):
            return None
        self.push_undo()
        if popups:
            self.doc["popups"] = popups
        else:
            self.doc.pop("popups", None)
        self.refresh()
        self.msg.set(
            f"右クリックメニューを変えました（{len(popups)} 個）。"
            'handlers で ui.popup("id") と書いて出します。動作は「動作をまとめて書く」で書けます'
        )
        return None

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
        self.stack, self.sel_id = [], None
        self.history.clear()
        self.dirty = False
        self.warned = []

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
        self.warn_problems("このファイルには問題があります:")
        self.warned = core.validate(self.doc)

    def warn_problems(self, title, problems=None):
        problems = core.validate(self.doc) if problems is None else problems
        if problems:
            more = f"\n（ほか {len(problems) - 8} 件）" if len(problems) > 8 else ""
            self.err(title + "\n" + "\n".join(problems[:8]) + more)

    def save_problems(self):
        """保存したレイアウトの問題（id の重複など）と、handlers ファイルの呼ばれない on_<id>"""
        handlers = core.handlers_path(self.path)
        return core.validate(self.doc) + screen.check_handlers_file(handlers, self.doc)

    def save(self):
        """保存する。問題があれば知らせる（保存はする）。
        ダイアログは、まだ知らせていない問題があるときだけ出す（無ければ下の欄で知らせる）"""
        if not self.path:
            return self.save_as()
        core.save(self.path, self.doc)
        self.dirty = False
        self.refresh()
        problems = self.save_problems()
        if not problems:
            self.msg.set(f"保存しました: {self.path}")
        else:
            self.msg.set(f"保存しました（問題が {len(problems)} 件あります）: {self.path}")
            if any(x not in self.warned for x in problems):
                self.warn_problems("保存しました。ただし、次の問題があります:", problems)
        self.warned = problems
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
            widgets = list(core.all_widgets(self.doc["panel"])) + core.menu_handler_items(self.doc)
        else:
            wd = self.sel_widget()
            if not wd:
                self.err(
                    "動作を書く部品を 1 つ選んでください"
                    "（全部品の分は、編集メニューの「動作をまとめて書く」）"
                )
                return
            problem = model.stub_problem(wd)
            if problem:
                self.err(problem)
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
        if not self.save():  # 問題があれば、保存のときに知らせる
            return
        subprocess.Popen([sys.executable, "-m", "hougan", "run", self.path])
        self.msg.set("実行しました（別ウィンドウ）")

    def quit(self):
        if self.confirm_discard():
            self.root.destroy()


MENU_EXAMPLE = (
    "例:\nファイル\n  開く... = open [Ctrl+O]\n  -\n  終了 = quit [Ctrl+Q]\n"
    "表示\n  [x] 折り返す = wrap"
)
POPUP_EXAMPLE = "例:\nshape_menu\n  塗る = paint\n  手前へ = front\n  -\n  消す = remove"


class MenuDialog:
    """メニューバー・右クリックメニューを文章で編集するダイアログ。OK で apply(text) を呼び、
    誤りの説明が返れば知らせて開いたままにする"""

    def __init__(
        self, root, text, apply, title="メニューバー", help_text=None, example=MENU_EXAMPLE
    ):
        self.apply, self.title = apply, title
        self.win = win = tk.Toplevel(root)
        win.title(title)
        win.transient(root)
        tk.Label(win, text=help_text or menu.TEXT_HELP, justify="left", anchor="w").pack(
            fill="x", padx=10, pady=(10, 4)
        )
        tk.Label(win, text=example, justify="left", anchor="w", fg="#555").pack(fill="x", padx=10)
        self.text = tk.Text(win, width=50, height=14, undo=True)
        self.text.pack(fill="both", expand=True, padx=10, pady=6)
        self.text.insert("1.0", text)
        buttons = tk.Frame(win)
        buttons.pack(fill="x", padx=10, pady=(0, 10))
        tk.Button(buttons, text="キャンセル", width=10, command=win.destroy).pack(side="right")
        tk.Button(buttons, text="OK", width=10, command=self.ok).pack(side="right", padx=6)
        self.text.focus_set()
        win.grab_set()

    def ok(self):
        problem = self.apply(self.text.get("1.0", "end-1c"))
        if problem:
            messagebox.showwarning(self.title, problem, parent=self.win)
            return
        self.win.destroy()


class CheckDialog:
    """部品の入力チェックを決めるダイアログ。OK で apply(欄の値) を呼び、
    「チェックを外す」で apply(None) を呼ぶ。誤りの説明が返れば知らせて開いたままにする"""

    def __init__(self, root, wd, apply):
        self.apply = apply
        usable = checks.RULES_FOR[wd["type"]]
        form = checks.rules_to_form(wd.get("check"))
        self.win = win = tk.Toplevel(root)
        win.title(f"入力チェック（{wd['id']}）")
        win.transient(root)
        body = tk.Frame(win, padx=10, pady=8)
        body.pack(fill="both", expand=True)
        self.vars = {}
        row = 0
        if "required" in usable:
            self.vars["required"] = tk.BooleanVar(win, value=form["required"])
            tk.Checkbutton(
                body, text="必須（空のままにできない）", variable=self.vars["required"]
            ).grid(row=row, column=0, columnspan=2, sticky="w")
            row += 1
        fields = (
            ("kind", "種類"),
            ("min", "最小値"),
            ("max", "最大値"),
            ("min_len", "最小の文字数"),
            ("max_len", "最大の文字数"),
            ("pattern", "形式（正規表現）"),
            ("name", "名前（エラーの文に使う）"),
            ("message", "エラーの文（省略可）"),
        )
        for key, label in fields:
            if key not in usable:
                continue
            tk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=1)
            self.vars[key] = tk.StringVar(win, value=form[key])
            if key == "kind":
                values = ["", *checks.KINDS.values()]
                field = ttk.Combobox(
                    body, textvariable=self.vars[key], values=values, state="readonly", width=24
                )
            else:
                field = tk.Entry(body, textvariable=self.vars[key], width=28)
            field.grid(row=row, column=1, sticky="we", pady=1)
            row += 1
        hint = "最小値・最大値は、種類が整数か数のときに使えます。\n" if "min" in usable else ""
        hint += "名前を空にすると、左隣（または上）のラベルの文字を使います。"
        tk.Label(body, text=hint, justify="left", fg="#555").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        buttons = tk.Frame(win, padx=10, pady=8)
        buttons.pack(fill="x")
        tk.Button(buttons, text="キャンセル", width=10, command=win.destroy).pack(side="right")
        tk.Button(buttons, text="OK", width=10, command=self.ok).pack(side="right", padx=6)
        tk.Button(buttons, text="チェックを外す", command=self.remove).pack(side="left")
        win.grab_set()

    def _done(self, problem):
        if problem:
            messagebox.showwarning("入力チェック", problem, parent=self.win)
            return
        self.win.destroy()

    def ok(self):
        self._done(self.apply({k: v.get() for k, v in self.vars.items()}))

    def remove(self):
        self._done(self.apply(None))


def add_menu_items(menu, items):
    """items（(名前, 関数)、(名前, 関数, チェックの変数)、区切りの None）をメニューに並べる"""
    for item in items:
        if item is None:
            menu.add_separator()
        elif len(item) == 3:  # (名前, 関数, 変数): チェックの付く項目
            menu.add_checkbutton(label=item[0], command=item[1], variable=item[2])
        else:
            menu.add_command(label=item[0], command=item[1])


def open_editor(path=None):
    """エディタを開き、閉じるまで待つ（hougan edit）"""
    screen.set_dpi_aware()  # Windows: OS による引き伸ばし（ぼやける）を止め、自分で拡大する
    root = tk.Tk()
    Editor(root, path)
    root.mainloop()
