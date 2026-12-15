"""方眼GUIエディタの本体: 方眼紙に部品を置いて GUI のレイアウトを作る

使い方:  uv run hougan edit [layout.json]
  1. 左の一覧から部品を選ぶ → 方眼をクリック（またはドラッグで大きさ指定）
  2. 「▶ 選択・移動」で部品をドラッグ移動、右下の■をドラッグで大きさ変更
  3. パネル/タブはダブルクリックで中身を編集
  4. 方眼を右クリックで、その列・行を「伸びる」に切り替え（ウィンドウを広げたとき伸びる）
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
from tkinter import filedialog, messagebox, simpledialog

from hougan import core, screen
from hougan.editor import model, sidebar
from hougan.editor.grid import GridView

START_MESSAGE = "部品を選んで方眼をクリック／ドラッグ"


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
        self.history = model.History()
        self.crumbs = ["画面"]
        self.vars = {k: tk.StringVar() for k in sidebar.VAR_NAMES}
        self.msg = tk.StringVar(value=START_MESSAGE)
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
                    ("選択中の部品を複製 (Ctrl+D)", self.duplicate_selected),
                    ("選択中の部品を削除 (Delete)", self.delete_selected),
                    None,
                    ("動作を書く（選択中の部品） (Ctrl+E)", self.write_handlers),
                    ("動作をまとめて書く（全部品）", lambda: self.write_handlers(every=True)),
                ),
            ),
            (
                "設定",
                (
                    ("画面のタイトル...", self.set_title),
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
            for item in items:
                if item is None:
                    sub.add_separator()
                else:
                    sub.add_command(label=item[0], command=item[1])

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
        c.bind("<B1-Motion>", self.on_motion)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Double-Button-1>", self.on_double)
        c.bind("<Button-3>", self.on_context)
        # Ctrl+マウスホイールで拡大・縮小（MouseWheel。Tk 8.6 の Linux だけは Button-4/5 で届く）
        c.bind("<Control-MouseWheel>", lambda e: self.step_zoom(1 if e.delta > 0 else -1))
        c.bind("<Control-Button-4>", lambda e: self.step_zoom(1))
        c.bind("<Control-Button-5>", lambda e: self.step_zoom(-1))
        c.bind("<Delete>", lambda e: self.delete_selected())
        c.bind("<Control-d>", lambda e: self.duplicate_selected())
        for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            c.bind(f"<Key-{key}>", lambda e, dx=dx, dy=dy: self.nudge(dx, dy))

    # ---------------------------------------------------------------- 状態
    def cur_panel(self):
        """いま編集中のパネル（消えた階層はここで取り除く）"""
        p, self.stack, self.crumbs = model.resolve(self.doc, self.stack)
        return p

    def sel_widget(self):
        if self.sel_id is None:
            return None
        return model.find(self.cur_panel(), self.sel_id)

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
        self.grid.draw(self.cur_panel(), self.sel_id, self.ghost)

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
        """右クリック: その列・行の「伸びる」を切り替えるメニューを出す"""
        _, _, cx, cy = self.grid.pos(ev)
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
            self.msg.set("部品をドラッグで移動、右下の赤い■で大きさ変更")

    def set_tool_select(self):
        self.tool = None
        self.palette.selection_clear(0, "end")
        self.palette.selection_set(0)

    def on_press(self, ev):
        self.canvas.focus_set()
        px, py, cx, cy = self.grid.pos(ev)
        p = self.cur_panel()
        if self.tool:
            if 0 <= cx < p["cols"] and 0 <= cy < p["rows"]:
                self.drag = {"mode": "new", "x0": cx, "y0": cy}
                self.update_ghost(cx, cy)
            return
        sw = self.sel_widget()
        if sw and self.grid.on_handle(sw, px, py):
            self.drag = {"mode": "resize", "id": sw["id"]}
            return
        wd = model.hit(p, cx, cy)
        self.sel_id = wd["id"] if wd else None
        if wd:
            self.drag = {"mode": "move", "id": wd["id"], "ox": cx - wd["x"], "oy": cy - wd["y"]}
        self.ghost = None
        self.redraw()
        self.update_props()

    def update_ghost(self, cx, cy):
        self.ghost = model.ghost(self.cur_panel(), self.drag, cx, cy, self.tool)
        self.grid.draw_ghost(self.ghost)

    def on_motion(self, ev):
        if self.drag:
            self.update_ghost(*self.grid.pos(ev)[2:])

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
        if not wd:
            for k in ("id", "text", "x", "y", "w", "h", "icols", "irows"):
                v[k].set("")
            return
        for k in ("id", "text", "x", "y", "w", "h"):
            v[k].set(str(wd[k]))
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

    def warn_problems(self, title):
        problems = core.validate(self.doc)
        if problems:
            self.err(title + "\n" + "\n".join(problems[:8]))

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
        if not self.save():
            return
        self.warn_problems("このレイアウトには問題があります:")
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
