"""ツールチップ（部品にマウスを当てると出る説明）。

レイアウトの部品に "tip" を書く（エディタでは「選択中の部品」の「説明」の欄）。
入力チェックで赤くなっている欄では、その理由も出す（説明が無い欄でも）。
handlers からは ui.set_tip(id, 文) で変える。
"""

import tkinter as tk

from . import checks

DELAY_MS = 500  # マウスを当ててから出すまでの時間
WRAP_PX = 320  # 長い説明を折り返す幅
NO_TIP_TYPES = ("panel", "tabs")  # 中の部品に付ける
TIP_BG = "#ffffe0"
ERROR_FG = "#b00"


def tip_problem(wd):
    """部品 wd の tip の書き方の問題（無ければ None）"""
    if "tip" not in wd:
        return None
    if not isinstance(wd["tip"], str):
        return f"'{wd['id']}' の tip（説明）は文字で書いてください"
    if wd["type"] in NO_TIP_TYPES:
        return f"'{wd['id']}' はパネル／タブなので説明は出せません（中の部品に付けてください）"
    return None


class Tip:
    """1 つの部品のツールチップ"""

    def __init__(self, ui, wid, text=""):
        self.ui, self.wid, self.text = ui, wid, text
        self.outer = ui.outer[wid]
        self.window = None
        self._after = None
        self.outer.bind("<Enter>", self.enter, add="+")
        self.outer.bind("<Leave>", self.leave, add="+")
        for w in self._widgets():
            w.bind("<ButtonPress>", self.hide, add="+")

    def _widgets(self):
        """クリックを見張る部品（外側と、その中の部品すべて）"""
        out, todo = [], [self.outer]
        while todo:
            w = todo.pop()
            out.append(w)
            todo.extend(w.winfo_children())
        return out

    def message(self):
        """出す文（入力チェックの理由と説明）。出すものが無ければ空"""
        parts = []
        if self.wid in self.ui._check_touched:
            error = checks.error_of(self.ui, self.wid)
            if error:
                parts.append(("error", error))
        if self.text:
            parts.append(("tip", self.text))
        return parts

    def enter(self, _=None):
        self._cancel()
        self._after = self.outer.after(DELAY_MS, self.show)

    def leave(self, _=None):
        if self._pointer_inside():
            return  # 中の部品（スクロールバーなど）に移っただけ
        self.hide()

    def _pointer_inside(self):
        try:
            x, y = self.outer.winfo_pointerxy()
            ox, oy = self.outer.winfo_rootx(), self.outer.winfo_rooty()
            return (
                ox <= x < ox + self.outer.winfo_width() and oy <= y < oy + self.outer.winfo_height()
            )
        except tk.TclError:
            return False

    def show(self):
        self._after = None
        self.hide()
        parts = self.message()
        if not parts:
            return
        try:
            x, y = self.outer.winfo_pointerxy()
            self.window = make_window(self.outer, parts, x + 12, y + 18)
        except tk.TclError:
            self.window = None  # 画面が消えた

    def hide(self, _=None):
        self._cancel()
        if self.window is not None:
            try:
                self.window.destroy()
            except tk.TclError:
                pass
            self.window = None

    def _cancel(self):
        if self._after is not None:
            try:
                self.outer.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None


def make_window(owner, parts, x, y):
    """説明の小さなウィンドウを (x, y)（画面の座標）の近くに出して返す"""
    win = tk.Toplevel(owner)
    win.withdraw()
    win.overrideredirect(True)
    box = tk.Frame(win, bg=TIP_BG, borderwidth=1, relief="solid", padx=6, pady=3)
    box.pack()
    for kind, text in parts:
        tk.Label(
            box,
            text=text,
            bg=TIP_BG,
            fg=ERROR_FG if kind == "error" else "black",
            justify="left",
            wraplength=WRAP_PX,
        ).pack(anchor="w")
    win.update_idletasks()
    # 画面の右端・下端からはみ出さないように
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    x = max(0, min(x, sw - w))
    y = y if y + h <= sh else max(0, y - h - 30)
    win.geometry(f"+{x}+{y}")
    win.deiconify()
    win.lift()
    return win


def ensure(ui, wid):
    """部品 wid のツールチップを用意して返す（メニューの項目・パネル・タブには作らない）"""
    if wid in ui._tips:
        return ui._tips[wid]
    if wid not in ui.outer or ui.items[wid][0] in NO_TIP_TYPES:
        return None
    tip = Tip(ui, wid)
    ui._tips[wid] = tip
    return tip


def setup(ui, doc):
    """レイアウトの tip を画面の部品に付ける（screen.open_window が呼ぶ）。
    入力チェックの決まりがある部品にも用意する（赤くなった理由を出すため）"""
    from . import core

    for wd in core.all_widgets(doc["panel"]):
        if wd["id"] not in ui.items:
            continue
        text = wd.get("tip")
        if (isinstance(text, str) and text.strip()) or wd["id"] in ui._checks:
            tip = ensure(ui, wd["id"])
            if tip is not None and isinstance(text, str):
                tip.text = text.strip()
