"""custom.json 用の動作。自由枠（custom）の中身を、tkinter で自由に作る例。

- clock: tk.Canvas にアナログ時計を描き、ui.every で 1 秒ごとに描き直す
- stars: ☆ を 5 つ並べた評価の部品。get() / set(値) を持つものを返すので、
  ui.get("stars") / ui.set("stars", 3) で読み書きでき、ui.disable("stars") で押せなくなる
"""

import math
import time
import tkinter as tk


def build_clock(ui, frame):
    canvas = tk.Canvas(frame, bg="white", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    def draw(_=None):
        canvas.delete("all")
        w, h = canvas.winfo_width(), canvas.winfo_height()
        r = min(w, h) / 2 - 6
        if r <= 0:
            return  # まだ大きさが決まっていない
        cx, cy = w / 2, h / 2
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, width=2)
        for i in range(12):  # 目盛り
            a = math.radians(i * 30)
            x0, y0 = cx + 0.85 * r * math.sin(a), cy - 0.85 * r * math.cos(a)
            x1, y1 = cx + r * math.sin(a), cy - r * math.cos(a)
            canvas.create_line(x0, y0, x1, y1, width=2)
        now = time.localtime()
        hands = (  # (角度, 長さ, 太さ, 色)
            ((now.tm_hour % 12 + now.tm_min / 60) * 30, 0.5, 4, "#333"),
            ((now.tm_min + now.tm_sec / 60) * 6, 0.75, 3, "#333"),
            (now.tm_sec * 6, 0.85, 1, "#d22"),
        )
        for deg, length, width, color in hands:
            a = math.radians(deg)
            x, y = cx + length * r * math.sin(a), cy - length * r * math.cos(a)
            canvas.create_line(cx, cy, x, y, width=width, fill=color, capstyle="round")

    canvas.bind("<Configure>", draw)  # 大きさが変わったら描き直す
    ui.every(1000, lambda u: draw())
    return canvas


class Stars:
    """☆ を 5 つ並べた評価の部品。押した数だけ ★ になる"""

    def __init__(self, frame, on_change):
        self.value = 0
        self.on_change = on_change
        self.buttons = []
        for n in range(1, 6):
            b = tk.Button(
                frame, text="☆", relief="flat", font=("", 18), command=lambda n=n: self.press(n)
            )
            b.pack(side="left", expand=True, fill="both")
            self.buttons.append(b)

    def press(self, n):
        self.set(n)
        self.on_change(n)

    def get(self):  # ui.get("stars") で呼ばれる
        return self.value

    def set(self, value):  # ui.set("stars", 値) で呼ばれる
        self.value = max(0, min(5, int(value)))
        for i, b in enumerate(self.buttons, 1):
            b.configure(text="★" if i <= self.value else "☆", fg="#e0a000")


def build_stars(ui, frame):
    return Stars(frame, on_change=lambda n: ui.set("out", f"{n} つ星を付けました"))


def on_show(ui):
    ui.set("out", f"今の評価: {ui.get('stars')}")


def on_reset(ui):
    ui.set("stars", 0)
    ui.set("out", "評価を 0 に戻しました")


def on_lock(ui):
    ui.enable(["stars", "reset"], not ui.get("lock"))  # 固定している間は押せない
