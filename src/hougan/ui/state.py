"""UI の部品を使えなくする・隠す・色や文字を変える・カーソルを移す、画面のタイトル（StateMixin）"""

import tkinter as tk
from tkinter import ttk

from hougan import checks, look
from hougan.ui.common import MENU_TYPES
from hougan.widgets.build import _place as place
from hougan.widgets.paint import paint


def _set_state_deep(widget, on):
    """widget の中の tkinter の部品すべてを、使える／使えない状態にする
    （state を持たない部品は飛ばす）"""
    for child in widget.winfo_children():
        try:
            if isinstance(child, ttk.Widget):
                child.state(["!disabled"] if on else ["disabled"])
            else:
                child.configure(state="normal" if on else "disabled")
        except tk.TclError:
            pass  # Frame など、state を持たない部品
        _set_state_deep(child, on)


class StateMixin:
    """UI の部品を使えなくする・隠す・カーソルを移す、画面のタイトル。UI がこれを受け継ぐ"""

    # --- 使えなくする・隠す・カーソルを移す ---------------------------------
    # wid は id か、id のリスト（まとめて変える）。
    # パネル／タブを指定すると、中の部品すべてが変わる。
    def enable(self, wid, on=True):
        """部品を使える（押せる・入力できる）ようにする。on=False なら ui.disable と同じ"""
        for one in self._ids(wid):
            for each in [one, *self._inside(one)]:
                self._set_enabled(each, bool(on))

    def disable(self, wid):
        """部品を使えなくする（灰色になり、押せない・入力できない）。
        ui.get / ui.set はそのまま使える"""
        self.enable(wid, False)

    def is_enabled(self, wid):
        self._item(wid)
        return wid not in self._disabled

    def show(self, wid, on=True):
        """ui.hide で隠した部品を、元の位置に出す。on=False なら ui.hide と同じ"""
        for one in self._ids(wid):
            self._not_menu(one, "show / hide")
            w = self.outer[one]
            w.hougan_hidden = not on
            if on:
                place(w, w.hougan_rect)
            else:
                w.place_forget()

    def hide(self, wid):
        """部品を隠す（置いてあった場所は空く）。ui.get / ui.set はそのまま使える"""
        self.show(wid, False)

    def set_color(self, wid, bg=None, fg=None):
        """部品 wid（id のリストも可）の背景色 bg・文字色 fg を変える。
        色は "#rrggbb" か色の名前（"red" など）。省略した方は変えない。
        "" にすると、レイアウトに書いた色（引き継いだ色を含む。無ければ元の色）に戻す。
        パネルの色を変えても、中の部品の色は変わらない"""

        def check(key, value):
            try:
                self.root.winfo_rgb(value)
            except tk.TclError:
                raise ValueError(f"色として読めません: {value!r}（ui.set_color）") from None

        self._change_look(wid, {"bg": bg, "fg": fg}, "set_color", check)

    def set_font(self, wid, size=None, bold=None):
        """部品 wid（id のリストも可）の文字の大きさ size（ポイント。6〜72 の整数）・
        太字 bold（True / False）を変える。省略した方は変えない。
        "" にすると、レイアウトに書いた見え方（引き継いだものを含む。無ければ元の文字）に戻す。
        パネルの文字を変えても（見出しが変わる）、中の部品の文字は変わらない"""

        def check(key, value):
            if key == "font_size" and look.value_problem(key, value):
                lo, hi = look.FONT_SIZES
                raise ValueError(
                    f"文字の大きさは {lo}〜{hi} の整数で書いてください: {value!r}（ui.set_font）"
                )
            if key == "bold" and not isinstance(value, bool):
                raise ValueError(f"太字は True / False で書いてください: {value!r}（ui.set_font）")

        self._change_look(wid, {"font_size": size, "bold": bold}, "set_font", check)

    def _change_look(self, wid, changes, method, check):
        """部品 wid（id のリストも可）の見え方を changes（{項目: 値}。None は変えない、
        "" はレイアウトの見え方に戻す）にする。値は check(項目, 値) で確かめる。
        どれか 1 つでも変えられなければ、どの部品も変えずに例外"""
        changes = {k: v for k, v in changes.items() if v is not None}
        ids = self._ids(wid)
        for one in ids:
            t = self._not_menu(one, method)[0]
            for key, value in changes.items():
                if key not in look.allowed(t):
                    raise TypeError(
                        f"'{one}' は{look.NAMES[key]}を変えられない部品です（ui.{method}）"
                    )
                if not (isinstance(value, str) and value == ""):
                    check(key, value)
        for one in ids:
            layout, now = self._looks[one]
            for key, value in changes.items():
                now[key] = layout.get(key) if isinstance(value, str) and value == "" else value
            paint(self.outer[one], now)

    def is_shown(self, wid):
        """隠していなければ True。外側のパネル／タブを隠しているときも False"""
        self._not_menu(wid, "is_shown")
        path = str(self.outer[wid])
        return not any(
            getattr(w, "hougan_hidden", False) and (path == str(w) or path.startswith(f"{w}."))
            for w in self.outer.values()
        )

    def focus(self, wid):
        """部品にカーソル（キーボードの入力先）を移す。タブの中の部品なら、そのタブを開く"""
        t, w, var = self._not_menu(wid, "focus")
        if t == "panel":
            raise TypeError(
                f"'{wid}' はパネルなのでカーソルを移せません。中の部品の id を指定してください"
            )
        self._open_tabs_of(wid)
        target = w
        if t == "custom":  # build_<id> が返したものがカーソルを受けられれば、そこへ
            target = var if callable(getattr(var, "focus_set", None)) else w
        elif t == "listbox":
            target = w.listbox
        elif t in ("table", "tree"):
            target = w.tree
        elif t == "radio":
            buttons = w.winfo_children()
            chosen = [b for b in buttons if str(b.cget("value")) == var.get()]
            target = (chosen or buttons or [w])[0]
        target.focus_set()

    def set_title(self, title):
        """ウィンドウのタイトルを変える（hougan.embed.frame で埋め込んだ画面では何もしない）"""
        if isinstance(self.root, tk.Tk | tk.Toplevel):
            self.root.title(str(title))

    def _not_menu(self, wid, method):
        """メニューの項目でなければ (種類, 部品, 変数) を返す。メニューの項目なら TypeError"""
        item = self._item(wid)
        if item[0] in MENU_TYPES:
            raise TypeError(
                f"ui.{method} はメニューの項目 '{wid}' には使えません"
                "（使えるのは get・set・enable・disable・is_enabled）"
            )
        return item

    def _ids(self, wid):
        return list(wid) if isinstance(wid, list | tuple) else [wid]

    def _inside(self, wid):
        """パネル／タブ wid の中にある部品の id（入れ子の中も）。ほかの部品なら []"""
        t, _, _ = self._item(wid)
        if t not in ("panel", "tabs"):
            return []
        prefix = f"{self.outer[wid]}."
        return [other for other, w in self.outer.items() if str(w).startswith(prefix)]

    def _set_enabled(self, wid, on):
        t, w, var = self.items[wid]
        state = "normal" if on else "disabled"
        if t == "combobox":
            w.configure(state="readonly" if on else "disabled")
        elif t == "listbox":
            w.listbox.configure(state=state)
        elif t in ("table", "tree"):
            w.tree.state(["!disabled"] if on else ["disabled"])
            w.tree.configure(selectmode="browse" if on else "none")  # クリックで選べないように
        elif t == "radio":
            w.disabled = not on
            for b in w.winfo_children():
                b.configure(state=state)
        elif t == "progress":
            w.state(["!disabled"] if on else ["disabled"])
        elif t in MENU_TYPES:
            w.configure(state=state)  # 使えない項目は、キーでも選ばれない
        elif t == "custom":  # 中に置かれた tkinter の部品を、変えられるものだけ変える
            _set_state_deep(w, on)
        elif t not in ("panel", "tabs"):  # パネル／タブ自体は変えるものが無い（中の部品を変える）
            w.configure(state=state)
        if on:
            self._disabled.discard(wid)
        else:
            self._disabled.add(wid)
        if wid in self._checks:
            checks.refresh(self, wid)  # 使えなくした部品は確かめない（赤い枠を外す）

    def _open_tabs_of(self, wid):
        """wid を中に持つタブ部品で、wid のあるタブを選ぶ（外側のタブから順に）"""
        path = str(self.outer[wid])
        for t, w, _ in self.items.values():
            if t != "tabs" or not path.startswith(f"{w}."):
                continue
            for tab in w.tabs():
                if path.startswith(f"{tab}."):
                    w.select(tab)
