"""画像（image）の部品と、画像の読み込み・拡大縮小"""

import base64
import math
import tkinter as tk

from hougan.widgets.common import resolve_path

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
                img = load_photo(self, resolve_path(self.ui, path))
            except (tk.TclError, OSError) as e:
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


def load_photo(master, path):
    """画像のファイル path（PNG・GIF）を読んで tk.PhotoImage にする。
    ファイルは Python で読み、中身を Tk に渡す（Tk にファイル名を渡して読ませると、
    Windows では中身の無い TclError で読めないことがあったため）。
    ファイルが無い・読めないときは OSError、画像として読めないときは tk.TclError"""
    with open(path, "rb") as f:
        data = f.read()
    return tk.PhotoImage(master=master, data=base64.b64encode(data).decode("ascii"))
