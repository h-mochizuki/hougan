"""部品どうしで使う、小さな決まりと関数"""

import os

PAD = 2  # 部品の周りの余白(px)


class _QuietSelect:
    """ttk.Treeview の選択が変わったときに on_select を呼ぶ（表・ツリー用）。
    <<TreeviewSelect>> は、プログラムから選択を変えたときにも後から届く。
    その分は on_<id> を呼ばないよう、届くはずの数を数えておく
    （届いた分だけ減らし、アイドルになったら 0 に戻す）"""

    def _watch_select(self, on_select):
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


_ANCHORS = {"left": "w", "center": "center", "right": "e"}  # 列の寄せ方 → Treeview の anchor


def _right_button(widget):
    """右ボタンを押したイベントの書き方（macOS は 2 番、ほかは 3 番のボタン）"""
    aqua = widget.tk.call("tk", "windowingsystem") == "aqua"
    return "<ButtonPress-2>" if aqua else "<ButtonPress-3>"


def resolve_path(ui, path):
    """path がレイアウトのファイルからの相対パスなら、レイアウトのフォルダからのパスにする"""
    if ui.layout_path and path and not os.path.isabs(path):
        return os.path.join(os.path.dirname(os.path.abspath(ui.layout_path)), path)
    return path


def _modifiers(widget, state):
    """イベントの state から (shift, ctrl, alt) を読む。macOS では ctrl は ⌘、alt は Option"""
    system = widget.tk.call("tk", "windowingsystem")
    if system == "aqua":
        ctrl, alt = state & 0x8, state & 0x10
    elif system == "win32":
        ctrl, alt = state & 0x4, state & 0x20000
    else:
        ctrl, alt = state & 0x4, state & 0x8
    return bool(state & 0x1), bool(ctrl), bool(alt)


def _auto_bar(bar):
    """スクロールバー bar を、中身が入りきらないときだけ出す（grid で置いたもの）。
    部品の yscrollcommand / xscrollcommand に渡す関数を返す"""

    def set_(first, last):
        bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            bar.grid_remove()  # 全部見えている。grid() で、同じ場所にまた出せる
        else:
            bar.grid()

    return set_
