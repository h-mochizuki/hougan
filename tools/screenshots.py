"""サンプルとチュートリアルに載せる画面の画像（docs/images/）を撮り直す。

画面を出すので、仮想の画面（Xvfb）の中で動かす。
画像を保存するのに Pillow を使う（開発の依存には入れていない）。

    xvfb-run -a -s "-screen 0 1600x1200x24 -dpi 96" \\
        uv run --with pillow python tools/screenshots.py [名前 ...]

名前（todo・calc・editor など）を並べると、それだけを撮る。省くと全部。
サンプルは一時フォルダにコピーして開く（ToDo 帳がデータを保存するため）。
画面を直したら撮り直して、画像も一緒にコミットする。
撮るたびに、どのサンプルの中身から撮ったかを docs/images/sources.json に書く
（tools/image_sources.py。撮り直し忘れは tests/test_docs.py が知らせる）。
"""

import os
import sys
import tempfile
import time
from pathlib import Path

import image_sources  # このスクリプトと同じフォルダ
from PIL import Image, ImageDraw, ImageFont, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from hougan import editor, samples, screen  # noqa: E402

OUT = ROOT / "docs" / "images"
SCALE = 1.0  # 1 マスの倍率。DPI によらず同じ大きさで撮る
# 画像の上に描くタイトルバーの高さ（Xvfb にはウィンドウマネージャが無いので、自分で描く）
TITLE_H = 28
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


# ---------------------------------------------------------------- 撮る
def settle(root, seconds=0.3):
    """描き終わるまで、少し待ちながらイベントを回す"""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.02)


def grab(win, title):
    """ウィンドウ（メニューバーを含む）を撮り、タイトルバーと枠を付けた画像を返す"""
    win.update_idletasks()
    settle(win)
    # ウィンドウマネージャが無いので、ウィンドウ（メニューバーの枠を含む）は左上 (0, 0) にある
    right = win.winfo_rootx() + win.winfo_width()
    bottom = win.winfo_rooty() + win.winfo_height()
    shot = ImageGrab.grab(bbox=(0, 0, right, bottom), xdisplay=os.environ["DISPLAY"])
    return decorate(shot, title)


def decorate(shot, title):
    """上にタイトルバー、まわりに 1px の枠を付ける"""
    w, h = shot.size
    img = Image.new("RGB", (w + 2, h + TITLE_H + 1), "#9a9a9a")
    bar = ImageDraw.Draw(img)
    bar.rectangle([1, 1, w, TITLE_H - 1], fill="#e8e8e8")
    font = ImageFont.truetype(FONT, 14)
    bar.text((12, TITLE_H // 2), title, fill="#222", font=font, anchor="lm")
    bar.text((w - 14, TITLE_H // 2), "×", fill="#555", font=font, anchor="rm")  # 閉じるボタンの印
    img.paste(shot, (1, TITLE_H))
    return img


def save(img, name):
    path = OUT / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)
    print(f"{path.relative_to(ROOT)}  {img.size[0]}x{img.size[1]}")


def open_example(name, tmp):
    """サンプルを一時フォルダにコピーして開き、(UI, handlers) を返す"""
    [folder] = samples.copy_examples(tmp, [name])
    loaded = []
    original = screen.load_handlers

    def keep(*args, **kw):  # 画面が読み込んだ handlers を覚えておく
        loaded.append(original(*args, **kw))
        return loaded[-1]

    screen.load_handlers = keep
    try:
        ui = screen.open_window(str(folder / f"{folder.name}.json"), scale=SCALE)
    finally:
        screen.load_handlers = original
    ui.root.geometry("+0+0")
    settle(ui.root)
    return ui, loaded[0]


def press(ui, *ids):
    for wid in ids:
        ui.items[wid][1].invoke()
        ui.root.update()


def click(ui, cid, x, y, button=1, release=True):
    """キャンバス cid の (x, y) をクリックする（handlers の on_<id> なども呼ばれる）"""
    cv = ui.canvas(cid).tk
    cv.event_generate(f"<ButtonPress-{button}>", x=x, y=y)
    if release:
        cv.event_generate(f"<ButtonRelease-{button}>", x=x, y=y)
    ui.root.update()


def drag(ui, cid, points):
    cv = ui.canvas(cid).tk
    (x0, y0), rest = points[0], points[1:]
    cv.event_generate("<ButtonPress-1>", x=x0, y=y0)
    for x, y in rest:
        cv.event_generate("<B1-Motion>", x=x, y=y, state=0x100)
        ui.root.update()
    cv.event_generate("<ButtonRelease-1>", x=rest[-1][0], y=rest[-1][1])
    ui.root.update()


# ---------------------------------------------------------------- サンプルごとの様子
# どれも (ui, h) を受け取る。h はその画面の handlers（ui.set では handlers が呼ばれないので、
# 画面の様子をそろえるために handlers の関数を直接呼ぶ）
def notes(ui, h):
    ui.set("notes", ["買い物", "週末"])
    h.on_notes(ui)


def todo(ui, h):
    for text in ("牛乳を買う", "手紙を出す", "部屋を片付ける", "本を返す"):
        ui.set("task", text)
        h.on_add(ui)
    for text in ("手紙を出す", "本を返す"):
        ui.set("tasks", "☐ " + text)
        h.on_done(ui)
    ui.set("tasks", "☐ 牛乳を買う")
    h.on_tasks(ui)
    ui.set("task", "傘を持っていく")


def calc(ui, h):
    press(ui, "n1", "n2", "dot", "n5", "mul", "n4", "equals")


def stopwatch(ui, h):
    press(ui, "start")
    for _ in range(3):
        settle(ui.root, 0.9)
        press(ui, "lap")
    settle(ui.root, 0.5)
    press(ui, "stop")


def memo(ui, h):
    ui.set("body", "買い物\n・牛乳\n・パン\n・たまご\n\n週末にすること\n・部屋の掃除\n・本を返す\n")
    h.on_body_change(ui)


def layout(ui, h):
    c = 12 + 26 // 2  # 方眼の左上のマスの中心
    places = [("ラベル", 1, 1), ("入力欄", 6, 1), ("ボタン", 1, 3),
              ("ボタン", 6, 3), ("表示欄", 1, 5), ("チェック", 1, 8)]  # fmt: skip
    for tool, col, row in places:
        ui.set("tool", tool)
        click(ui, "board", c + col * 26, c + row * 26)
    ui.set("tool", "選ぶ")
    click(ui, "board", c + 6 * 26, c + 3 * 26)


def files(ui, h):
    t = ui.tree("files")
    for path in (["写真"], ["写真", "2026"]):  # 使う人が開いたのと同じ道筋（中身を読んでから開く）
        t.tree.tk.call("ttk::treeview::OpenItem", t.tree, t._find(path))
    ui.set("files", ["メモ", "買い物.txt"])
    h.on_files(ui)


def inputs(ui, h):
    ui.set("size", "中")
    ui.set("count", 3)
    ui.set("vol", 60)
    h.show_order(ui)
    ui.items["query"][1].insert("end", "ん")  # 打ち込んだことにして、絞り込む（on_query_change）
    ui.set("memo", "りんご\nみかん\n")


def paint(ui, h):
    import math

    ui.set("width", 6)
    for color, (cx, cy, r) in (("赤", (120, 140, 70)), ("青", (320, 140, 60))):
        ui.set("color", color)
        pts = [(cx + r * math.cos(t / 24 * math.tau), cy + r * math.sin(t / 24 * math.tau))
               for t in range(25)]  # fmt: skip
        drag(ui, "paper", [(round(x), round(y)) for x, y in pts])
    ui.set("color", "緑")
    drag(ui, "paper", [(30 + i * 11, 290 + round(25 * math.sin(i / 3))) for i in range(38)])
    ui.set("stamp", True)
    ui.set("color", "黒")
    ui.set("width", 3)
    for x in (400, 430, 460):
        click(ui, "paper", x, 60)


def shapes(ui, h):
    cv = ui.canvas("board")
    targets = [(300, 290), (150, 200), (110, 80)]  # 上にあるもの（後から置いたもの）から動かす
    for item, (tx, ty) in zip(reversed(cv.items("shape")), targets, strict=False):
        x1, y1, x2, y2 = cv.bbox(item)
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        drag(ui, "board", [(cx, cy), ((cx + tx) // 2, (cy + ty) // 2), (tx, ty)])
    click(ui, "board", 150, 200)  # 丸を選ぶ


def windows(ui, h):
    settle(ui.root, 2.5)  # 起動時の進捗バーが進み終わるまで待つ
    ui.set("name", "花子")
    press(ui, "sb1")  # 重い処理を始めて、途中で撮る
    settle(ui.root, 1.3)


def windows_after(ui, h):
    settle(ui.root, 3.0)  # 重い処理が終わってから閉じる


def ledger(ui, h):
    for pid, amounts in [("income", ["250000", "12000"]), ("spending", ["80000", "45000", "6800"])]:
        part = ui.part(pid)
        for a in amounts:
            part.set("amount", a)
            part.call("on_add")
    ui.root.update()


def resize(ui, h):
    ui.items["q"][1].insert("end", "山")  # 打ち込んだことにして、絞り込む（on_q_change）
    ui.root.update()


def nothing(ui, h):
    pass


EXAMPLES = {
    "todo": todo,
    "notes": notes,
    "calc": calc,
    "stopwatch": stopwatch,
    "memo": memo,
    "layout": layout,
    "files": files,
    "inputs": inputs,
    "image": nothing,
    "custom": nothing,
    "paint": paint,
    "shapes": shapes,
    "windows": windows,
    "resize": resize,
    "ledger": ledger,
}
AFTER = {"windows": windows_after}  # 撮ったあと、閉じる前にすること


def shoot_example(name, tmp):
    ui, h = open_example(name, tmp)
    try:
        EXAMPLES[name](ui, h)
        save(grab(ui.root, ui.root.title()), f"examples/{name}")
        image_sources.record(name)
        AFTER.get(name, nothing)(ui, h)
    finally:
        ui.root.destroy()


def shoot_editor(tmp):
    """チュートリアルの手順 1: エディタ（hougan edit）で ToDo 帳の画面を開いたところ"""
    [folder] = samples.copy_examples(tmp, ["todo"])
    ui = screen.open_window(editor.NEW_EDITOR, data={"path": str(folder / "todo.json")})
    root = ui.root
    root.geometry("+0+0")
    try:
        h = ui._handlers
        settle(root, 0.5)
        h.state.selection = ["add"]  # 「追加」ボタンを選んだところ
        h.refresh(ui)
        save(grab(root, root.title()), "tutorial/editor")
        image_sources.record("editor")
    finally:
        root.destroy()


def main(names):
    names = names or [*EXAMPLES, "editor"]
    with tempfile.TemporaryDirectory() as tmp:
        for i, name in enumerate(names):
            if name == "editor":
                shoot_editor(Path(tmp) / str(i))
            else:
                shoot_example(name, Path(tmp) / str(i))


if __name__ == "__main__":
    main(sys.argv[1:])
