"""伸びる列・行（grow_cols / grow_rows）のテスト。画面が無い環境ではスキップする。"""

import tkinter as tk

import pytest

from hougan import core, embed, screen

CELL = 20


def w(wid, t, x, y, ww, h, **extra):
    return {"id": wid, "type": t, "text": "", "x": x, "y": y, "w": ww, "h": h, **extra}


def layout(tmp_path, **grow):
    """10x6 マス。q(入力欄) / go(ボタン) / items(リスト) / ok(ボタン)"""
    doc = core.new_doc(title="grow", cols=10, rows=6, cell=CELL)
    doc["panel"].update(grow)
    doc["panel"]["widgets"] += [
        w("q", "entry", 0, 0, 7, 1),
        w("go", "button", 7, 0, 3, 1),
        w("items", "listbox", 0, 1, 10, 4),
        w("ok", "button", 7, 5, 3, 1),
    ]
    path = tmp_path / "grow.json"
    core.save(path, doc)
    return path


@pytest.fixture
def app():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("画面が無いのでスキップ")
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


def rect(ui, wid):
    x = ui.items[wid][1]
    return x.winfo_x(), x.winfo_y(), x.winfo_width(), x.winfo_height()


def test_window_is_resizable_only_where_it_grows(app, tmp_path):
    fixed = screen.open_window(str(layout(tmp_path)), master=app)
    assert fixed.root.resizable() == (False, False)

    ui = screen.open_window(str(layout(tmp_path, grow_cols=[3])), master=app)
    assert ui.root.resizable() == (True, False)
    assert ui.root.minsize() == (10 * CELL, 6 * CELL)


def test_widgets_follow_frame_size(app, tmp_path):
    ui = embed.frame(app, layout(tmp_path, grow_cols=[3], grow_rows=[2]))
    ui.root.place(x=0, y=0, width=10 * CELL + 50, height=6 * CELL + 30)
    app.geometry("400x300")
    app.update()

    pad = 2
    assert rect(ui, "q") == (pad, pad, 7 * CELL + 50 - 2 * pad, CELL - 2 * pad)  # 伸びる
    assert rect(ui, "go")[0] == 7 * CELL + 50 + pad  # 右へずれる
    items = rect(ui, "items")
    assert items[2:] == (10 * CELL + 50 - 2 * pad, 4 * CELL + 30 - 2 * pad)  # 縦横に伸びる
    ok = rect(ui, "ok")
    assert ok[:2] == (7 * CELL + 50 + pad, 5 * CELL + 30 + pad)  # 右下へずれる
    assert ok[3] == CELL - 2 * pad  # ボタンは縦に伸びない


def test_nested_panel_grows_with_its_widget(app, tmp_path):
    inner = {**core.new_panel(4, 2), "grow_cols": [0]}
    inner["widgets"].append(w("name", "entry", 0, 0, 4, 1))
    doc = core.new_doc(cols=6, rows=3, cell=CELL)
    doc["panel"]["grow_cols"] = [1]
    doc["panel"]["widgets"].append(w("box", "panel", 0, 0, 6, 3, panel=inner))
    path = tmp_path / "nested.json"
    core.save(path, doc)

    ui = embed.frame(app, path)
    ui.root.place(x=0, y=0, width=6 * CELL + 40, height=3 * CELL)
    app.geometry("300x200")
    app.update()

    assert rect(ui, "box")[2] == 6 * CELL + 40 - 4
    # 中のパネルも広がり、入力欄が伸びる（スクロールバーは出ない）
    assert rect(ui, "name")[2] > 4 * CELL
