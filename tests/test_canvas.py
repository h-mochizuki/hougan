"""キャンバス（canvas）のテスト。画面は withdraw したまま（ウィンドウを出さない）。
マウスのイベントは表示していない画面には届かないので、マウスの処理（CanvasArea._on_mouse）を
直接呼ぶ（本物のマウスのイベントを送るテストだけは画面に出す）。画面が無い環境ではスキップする。"""

import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, screen, widgets
from hougan import errors as error_mod
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def panel_of(text="", cols=8, rows=6):
    return {
        "cols": cols,
        "rows": rows,
        "widgets": [{"id": "cv", "type": "canvas", "text": text, "x": 0, "y": 0, "w": 6, "h": 5}],
    }


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


def build(root, panel, handlers=None, layout_path=None):
    ui = UI(root, layout_path=layout_path)
    widgets.build_panel(root, panel, 32, ui, handlers)
    root.update_idletasks()
    return ui


def kinds(cv):
    return [cv.tk.type(i) for i in cv.tk.find_all()]


# --- 描く -----------------------------------------------------------------


def test_draw_and_clear(root):
    cv = build(root, panel_of()).canvas("cv")
    line = cv.line(0, 0, 10, 10, 20, 0, color="red", width=3)
    cv.rect(1, 1, 5, 5, fill="blue")
    cv.oval(1, 1, 5, 5)
    cv.text(3, 3, 123, size=20, anchor="center")
    assert kinds(cv) == ["line", "rectangle", "oval", "text"]
    assert cv.tk.coords(line) == [0, 0, 10, 10, 20, 0]  # 折れ線
    assert cv.tk.itemcget(line, "fill") == "red"
    cv.move(line, 5, 1)
    assert cv.tk.coords(line)[:2] == [5, 1]
    cv.delete(line)
    assert kinds(cv) == ["rectangle", "oval", "text"]
    cv.clear()
    assert kinds(cv) == []


def test_image_relative_to_layout(root, tmp_path):
    img = tk.PhotoImage(master=root, width=4, height=3)
    img.write(str(tmp_path / "dot.png"), format="png")
    ui = build(root, panel_of(), layout_path=str(tmp_path / "screen.json"))
    cv = ui.canvas("cv")
    item = cv.image(0, 0, "dot.png")
    assert kinds(cv) == ["image"]
    assert cv._images[item].width() == 4  # 画像を持ち続ける（持たないと消える）
    cv.clear()
    assert cv._images == {}


def test_size_and_background(root):
    ui = build(root, panel_of("#ffeecc"))
    cv = ui.canvas("cv")
    assert cv.tk.cget("bg") == "#ffeecc"
    assert cv.size == (6 * 32 - 2 * widgets.PAD, 5 * 32 - 2 * widgets.PAD)


def test_bad_background_falls_back_to_white(root):
    cv = build(root, panel_of("色ではない")).canvas("cv")
    assert cv.tk.cget("bg") == "white"


# --- マウス -----------------------------------------------------------------


def recorder(calls):
    def make(name):
        return lambda ui: calls.append((name, ui.canvas("cv").prev_mouse, ui.canvas("cv").mouse))

    return types.SimpleNamespace(
        on_cv=make("press"), on_cv_drag=make("drag"), on_cv_release=make("release")
    )


def test_mouse_calls_handlers_with_positions(root):
    calls = []
    cv = build(root, panel_of(), recorder(calls)).canvas("cv")
    cv._on_mouse("", 10, 20)
    cv._on_mouse("drag", 15, 25)
    cv._on_mouse("drag", 18, 30)
    cv._on_mouse("release", 18, 30)
    assert calls == [
        ("press", (10, 20), (10, 20)),  # 押したときは、1 つ前の位置も同じ
        ("drag", (10, 20), (15, 25)),
        ("drag", (15, 25), (18, 30)),
        ("release", (18, 30), (18, 30)),
    ]


def test_disabled_canvas_ignores_mouse(root):
    calls = []
    ui = build(root, panel_of(), recorder(calls))
    ui.disable("cv")
    ui.canvas("cv")._on_mouse("", 1, 1)
    assert calls == []
    ui.enable("cv")
    ui.canvas("cv")._on_mouse("", 1, 1)
    assert len(calls) == 1


def test_real_mouse_events_reach_handlers(root):
    """本物のマウスのイベントでも呼ばれる（表示していないと届かないので、画面に出す）"""
    calls = []
    ui = build(root, panel_of(), recorder(calls))
    root.geometry("300x250")
    root.deiconify()
    root.update()
    c = ui.canvas("cv").tk
    c.event_generate("<ButtonPress-1>", x=5, y=6)
    c.event_generate("<B1-Motion>", x=7, y=8, state=0x100)  # 0x100: 左ボタンを押している
    c.event_generate("<ButtonRelease-1>", x=7, y=8)
    root.update()
    assert [name for name, _, _ in calls] == ["press", "drag", "release"]
    assert calls[1][2] == (7, 8)


# --- 値・エラー・そのほか -----------------------------------------------------


def test_canvas_has_no_value(root):
    ui = build(root, panel_of())
    with pytest.raises(error_mod.NoValueError, match=r'ui.canvas\("cv"\) を使ってください'):
        ui.get("cv")
    assert "cv" not in ui.values()


def test_canvas_on_other_widget_is_error(root):
    ui = UI(root)
    widgets.build_panel(
        root,
        {"cols": 4, "rows": 2, "widgets": [
            {"id": "b", "type": "button", "text": "", "x": 0, "y": 0, "w": 2, "h": 1},
        ]},
        32,
        ui,
        None,
    )  # fmt: skip
    with pytest.raises(TypeError, match="キャンバスだけ"):
        ui.canvas("b")


def test_hide_canvas(root):
    ui = build(root, panel_of())
    ui.hide("cv")
    assert ui.outer["cv"].place_info() == {}


def test_handler_stub_and_check():
    wd = {"id": "cv", "type": "canvas", "text": "", "x": 0, "y": 0, "w": 3, "h": 3}
    stub = core.handler_stub(wd)
    assert stub.startswith("def on_cv(ui):")
    assert "on_cv_drag(ui)" in stub and "on_cv_release(ui)" in stub
    compile(stub, "stub", "exec")
    doc = core.new_doc()
    doc["panel"]["widgets"].append(wd)
    names = ["on_cv", "on_cv_drag", "on_cv_release", "on_cv_change"]
    assert screen.check_handler_names(names, doc) == [
        "on_cv_change: 'cv' はキャンバスなので呼ばれません（_change は 入力欄・複数行入力 だけ）"
    ]


# --- サンプル -------------------------------------------------------------


def test_paint_example(root, monkeypatch):
    path = str(EXAMPLES / "paint.json")
    doc = core.load(path)
    handlers = screen.load_handlers(path)
    ui = build(root, doc["panel"], handlers, layout_path=path)
    handlers.startup(ui)
    cv = ui.canvas("paper")
    cv._on_mouse("", 10, 10)  # 点
    cv._on_mouse("drag", 20, 10)  # 線
    assert kinds(cv) == ["oval", "line"]
    ui.set("color", "赤")
    ui.set("stamp", True)
    cv._on_mouse("", 50, 50)  # スタンプ
    cv._on_mouse("drag", 60, 60)  # スタンプのときは線を引かない
    assert kinds(cv) == ["oval", "line", "oval"]
    assert cv.tk.itemcget(cv.tk.find_all()[-1], "fill") == "#d22"
    monkeypatch.setattr(UI, "confirm", lambda self, message, title="確認": True)
    handlers.on_clear(ui)
    assert kinds(cv) == []


def test_closing_window_with_canvas_has_no_error(make_root):
    """画面を閉じたときの後片付けで、キャンバスの窓口を Tk の変数と取り違えない"""
    r = make_root()
    r.withdraw()
    errors_seen = []
    r.report_callback_exception = lambda typ, exc, tb: errors_seen.append(exc)
    build(r, panel_of())
    r.destroy()
    assert errors_seen == []
