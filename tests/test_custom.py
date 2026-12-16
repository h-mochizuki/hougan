"""自由枠（custom）のテスト。画面は withdraw したまま（ウィンドウを出さない）。
画面が無い環境では、Tk を使うテストはスキップする。"""

import tkinter as tk
import types
from pathlib import Path
from tkinter import ttk

import pytest

from hougan import core, screen, widgets
from hougan import errors as error_mod
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def wd(t, wid, x, y, w, h, text=""):
    return {"type": t, "id": wid, "x": x, "y": y, "w": w, "h": h, "text": text}


def doc_of(*items):
    doc = core.new_doc()
    doc["panel"].update(cols=12, rows=6, widgets=list(items))
    return doc


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def reported(monkeypatch):
    got = []
    monkeypatch.setattr(
        error_mod, "report_error", lambda root, where, exc: got.append((where, exc))
    )
    return got


def build(root, panel, handlers):
    ui = UI(root)
    widgets.build_panel(root, panel, 32, ui, handlers)
    ui._run_builders()
    return ui


class Box:
    """get() / set(値) を持つ、自由枠の戻り値の例"""

    def __init__(self, frame):
        self.entry = tk.Entry(frame)
        self.entry.pack()
        self.combo = ttk.Combobox(frame, values=["a", "b"])
        self.combo.pack()
        self.value = None

    def get(self):
        return self.value

    def set(self, value):
        self.value = value

    def focus_set(self):
        self.entry.focus_set()


PANEL = {
    "cols": 12,
    "rows": 6,
    "widgets": [
        wd("custom", "box", 0, 0, 4, 3),
        wd("custom", "plain", 5, 0, 3, 3),
        wd("entry", "later", 0, 4, 3, 1, "あとから置いた部品"),
    ],
}


def handlers_for(seen):
    def build_box(ui, frame):
        seen.append(ui.get("later"))  # 後ろに置いた部品も、もう読める
        return Box(frame)

    def build_plain(ui, frame):
        tk.Label(frame, text="中身").pack()

    return types.SimpleNamespace(build_box=build_box, build_plain=build_plain)


# --- 組み立てと値 -----------------------------------------------------------


def test_builders_run_after_all_widgets(root):
    seen = []
    build(root, PANEL, handlers_for(seen))
    assert seen == ["あとから置いた部品"]


def test_get_set_and_values_use_returned_object(root):
    ui = build(root, PANEL, handlers_for([]))
    box = ui.custom("box")
    assert isinstance(box, Box)
    ui.set("box", {"a": 1})
    assert box.value == {"a": 1}
    assert ui.get("box") == {"a": 1}
    assert ui.values() == {"box": {"a": 1}, "later": "あとから置いた部品"}  # plain は get が無い


def test_without_return_value_custom_is_frame_and_has_no_value(root):
    ui = build(root, PANEL, handlers_for([]))
    frame = ui.custom("plain")
    assert isinstance(frame, tk.Frame)
    assert [c.cget("text") for c in frame.winfo_children()] == ["中身"]
    with pytest.raises(error_mod.CustomValueError, match="build_plain の戻り値に get"):
        ui.get("plain")
    with pytest.raises(TypeError, match="set"):
        ui.set("plain", 1)


def test_custom_on_other_widget_is_error(root):
    ui = build(root, PANEL, handlers_for([]))
    with pytest.raises(TypeError, match="自由枠だけ"):
        ui.custom("later")


def test_missing_builder_leaves_empty_frame(root):
    ui = build(root, PANEL, None)
    assert ui.custom("box").winfo_children() == []


def test_error_in_builder_is_reported_and_others_still_built(root, reported):
    def build_box(ui, frame):
        raise ValueError("こわれた")

    seen = []
    handlers = handlers_for(seen)
    handlers.build_box = build_box
    ui = build(root, PANEL, handlers)
    assert [(where, str(e)) for where, e in reported] == [("build_box", "こわれた")]
    assert isinstance(ui.custom("box"), tk.Frame)
    assert ui.custom("plain").winfo_children()  # ほかの自由枠は作られる


# --- 使えなくする・隠す・カーソル ---------------------------------------------


def test_disable_changes_inner_widgets(root):
    ui = build(root, PANEL, handlers_for([]))
    box = ui.custom("box")
    ui.disable("box")
    assert str(box.entry.cget("state")) == "disabled"
    assert box.combo.instate(["disabled"])
    assert not ui.is_enabled("box")
    ui.enable("box")
    assert str(box.entry.cget("state")) == "normal"
    assert not box.combo.instate(["disabled"])


def test_hide_and_show(root):
    ui = build(root, PANEL, handlers_for([]))
    ui.hide("box")
    assert ui.outer["box"].place_info() == {}
    ui.show("box")
    assert ui.outer["box"].place_info() != {}


def test_focus_goes_to_returned_object(root, monkeypatch):
    focused = []
    monkeypatch.setattr(tk.Misc, "focus_set", lambda self: focused.append(self))
    ui = build(root, PANEL, handlers_for([]))
    ui.focus("box")
    assert focused == [ui.custom("box").entry]
    focused.clear()
    ui.focus("plain")  # focus_set を持たないものは、枠へ
    assert focused == [ui.outer["plain"]]


# --- サンプル -------------------------------------------------------------


def test_custom_example(root):
    path = str(EXAMPLES / "widgets" / "custom" / "custom.json")
    doc = core.load(path)
    handlers = screen.load_handlers(path)
    ui = build(root, doc["panel"], handlers)
    root.update_idletasks()
    stars = ui.custom("stars")
    assert ui.get("stars") == 0
    stars.buttons[2].invoke()  # 3 つ目の ☆ を押す
    assert ui.get("stars") == 3
    assert [b.cget("text") for b in stars.buttons] == ["★", "★", "★", "☆", "☆"]
    assert ui.get("out") == "3 つ星を付けました"
    handlers.on_reset(ui)
    assert ui.get("stars") == 0
    ui.set("lock", True)
    handlers.on_lock(ui)
    assert str(stars.buttons[0].cget("state")) == "disabled"
    assert isinstance(ui.custom("clock"), tk.Canvas)
    ui.cancel_all()


# --- handlers の検査・ひな形 ------------------------------------------------


def test_check_handler_names_for_custom():
    doc = doc_of(wd("custom", "box", 0, 0, 2, 2), wd("button", "go", 3, 0, 2, 1))
    assert screen.check_handler_names(["build_box"], doc) == []
    assert screen.check_handler_names(["build_bx", "build_go"], doc) == [
        "build_bx: id 'bx' の部品がレイアウトにありません（もしかして 'box'？）",
        "build_go: 'go' はボタンなので呼ばれません（build_ は自由枠だけ）",
        "自由枠 'box' の中身を作る build_box(ui, frame) がありません",
    ]


def test_check_handlers_file_without_file_reports_missing_build(tmp_path):
    doc = doc_of(wd("custom", "box", 0, 0, 2, 2))
    assert screen.check_handlers_file(str(tmp_path / "none.py"), doc) == [
        "自由枠 'box' の中身を作る build_box(ui, frame) がありません"
    ]
    assert screen.check_handlers(None, doc) == [
        "自由枠 'box' の中身を作る build_box(ui, frame) がありません"
    ]


def test_add_handler_stubs_writes_build_for_custom(tmp_path):
    path = tmp_path / "x_handlers.py"
    box = wd("custom", "box", 0, 0, 2, 2)
    label = wd("label", "lbl", 3, 0, 1, 1)
    assert core.add_handler_stubs(str(path), [box, label]) == (["build_box"], [])
    src = path.read_text(encoding="utf-8")
    assert "def build_box(ui, frame):" in src
    compile(src, str(path), "exec")  # そのまま動く（文法エラーが無い）
    assert core.add_handler_stubs(str(path), [box]) == ([], ["build_box"])


def test_rename_id_renames_build_function():
    src = 'def build_box(ui, frame):\n    pass\n\nui.custom("box")\n'
    new, n_func, n_call = core.rename_id_in_source(src, "box", "panel2")
    assert new == 'def build_panel2(ui, frame):\n    pass\n\nui.custom("panel2")\n'
    assert (n_func, n_call) == (1, 1)
    assert core.defines_handler(new, "panel2")


def test_closing_window_with_custom_has_no_error(make_root):
    """画面を閉じたときの後片付けで、build_<id> の戻り値を Tk の変数と取り違えない"""
    r = make_root()
    r.withdraw()
    errors_seen = []
    r.report_callback_exception = lambda typ, exc, tb: errors_seen.append(exc)
    ui = build(r, PANEL, handlers_for([]))
    assert isinstance(ui.custom("box"), Box)
    r.destroy()
    assert errors_seen == []
