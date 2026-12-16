"""ツールチップ（hougan.tips と ui.set_tip）のテスト。
ツールチップのウィンドウを作る所は差し替える（画面に出さない）。最後のテストだけ、本物のウィンドウを出す。"""

import shutil
import tkinter as tk
from pathlib import Path

import pytest

from hougan import core, screen, tips
from hougan import ui as ui_module
from hougan.editor import app as editor

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def wd(t, wid, x=0, y=0, w=3, h=1, text="", **extra):
    return {"type": t, "id": wid, "x": x, "y": y, "w": w, "h": h, "text": text, **extra}


def test_tip_problem():
    assert tips.tip_problem(wd("button", "b", tip="押すと保存")) is None
    assert tips.tip_problem(wd("button", "b")) is None
    assert "文字で" in tips.tip_problem(wd("button", "b", tip=3))
    assert "パネル／タブ" in tips.tip_problem(wd("tabs", "t", 0, 0, 4, 3, "A", tip="x"))
    doc = core.new_doc()
    doc["panel"]["widgets"] = [wd("button", "b", tip=3)]
    assert any("tip（説明）" in p for p in core.validate(doc))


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
def shown(monkeypatch):
    """ツールチップのウィンドウを作る代わりに、出す中身と位置を記録する"""
    log = []

    class FakeWindow:
        def __init__(self, parts, x, y):
            self.parts, self.x, self.y, self.destroyed = parts, x, y, False

        def destroy(self):
            self.destroyed = True

    def make_window(owner, parts, x, y):
        w = FakeWindow(parts, x, y)
        log.append(w)
        return w

    monkeypatch.setattr(tips, "make_window", make_window)
    return log


@pytest.fixture
def ui(root, tmp_path, monkeypatch):
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(ui_module.messagebox, name, lambda *a, **k: None)
    doc = core.new_doc()
    doc["panel"]["widgets"] = [
        wd("button", "save", 0, 0, tip="  入力した内容を保存します  "),
        wd("entry", "age", 0, 1, check={"kind": "int"}),
        wd("entry", "mail", 0, 2, tip="会社のアドレス", check={"required": True, "name": "メール"}),
        wd("label", "plain", 0, 3),
        wd("entry", "free", 0, 4),
        wd("text", "memo", 4, 0, 4, 3, tip="自由に書けます"),
        {**wd("panel", "side", 8, 0, 4, 4), "panel": core.new_panel(4, 4)},
    ]
    layout = tmp_path / "t.json"
    core.save(str(layout), doc)
    return screen.open_window(str(layout), master=root, frame=True)


def test_tips_only_where_needed(ui):
    assert sorted(ui._tips) == ["age", "mail", "memo", "save"]  # 説明か入力チェックのある部品
    assert ui._tips["save"].text == "入力した内容を保存します"
    assert ui._tips["age"].text == ""


def test_message_with_check_error(ui):
    mail = ui._tips["mail"]
    assert mail.message() == [("tip", "会社のアドレス")]  # まだ確かめていない
    ui.check(alert=False)
    assert mail.message() == [("error", "メールを入力してください"), ("tip", "会社のアドレス")]
    ui.set("mail", "a@b.jp")
    assert mail.message() == [("tip", "会社のアドレス")]
    age = ui._tips["age"]
    ui.set("age", "x")
    assert age.message() == [
        ("error", "「age」は整数で入力してください")
    ]  # 説明が無くても理由は出す


def test_show_and_hide(ui, shown, monkeypatch):
    tip = ui._tips["save"]
    monkeypatch.setattr(tip.outer, "winfo_pointerxy", lambda: (100, 200))
    tip.show()
    [win] = shown
    assert win.parts == [("tip", "入力した内容を保存します")]
    assert (win.x, win.y) == (112, 218)  # マウスの少し右下
    tip.hide()
    assert win.destroyed and tip.window is None


def test_nothing_to_show(ui, shown):
    ui._tips["age"].show()  # 説明も、入力チェックの理由も無い
    assert shown == []


def test_enter_waits_then_leave_cancels(ui, shown, monkeypatch, root):
    tip = ui._tips["save"]
    monkeypatch.setattr(tips, "DELAY_MS", 10)
    tip.enter()
    assert shown == []  # すぐには出さない
    root.after(80, lambda: None)
    end_wait(root, 0.1)
    assert len(shown) == 1
    monkeypatch.setattr(tip, "_pointer_inside", lambda: True)
    tip.leave()  # 中の部品に移っただけなら消さない
    assert not shown[0].destroyed
    monkeypatch.setattr(tip, "_pointer_inside", lambda: False)
    tip.leave()
    assert shown[0].destroyed
    tip.enter()
    tip.leave()  # 出る前に離れたら、出さない
    end_wait(root, 0.1)
    assert len(shown) == 1


def end_wait(root, seconds):
    import time

    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.01)


def test_click_hides(ui):
    memo = ui._tips["memo"]
    assert memo.outer.bind("<ButtonPress>")
    assert ui.items["memo"][1].bind("<ButtonPress>")  # 中の部品のクリックでも消す


def test_set_tip(ui):
    ui.set_tip("plain", "ただのラベル")
    assert ui._tips["plain"].text == "ただのラベル"
    ui.set_tip("save")  # 外す
    assert ui._tips["save"].message() == []
    with pytest.raises(TypeError, match="パネル／タブ"):
        ui.set_tip("side", "x")
    with pytest.raises(KeyError):
        ui.set_tip("nothing", "x")


def test_set_check_prepares_tip(ui):
    assert "free" not in ui._tips
    ui.set_check("free", required=True)  # 入力チェックを付けたら、理由を出せるように用意する
    ui.check(alert=False)
    assert ui._tips["free"].message() == [("error", "「free」を入力してください")]


# ---------------------------------------------------------------- エディタ
@pytest.fixture
def ed(tmp_path, monkeypatch, make_root):
    r = make_root()
    r.withdraw()
    warnings = []
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda t, m, **k: warnings.append(m))
    layout = tmp_path / "sample.json"
    shutil.copy(EXAMPLES / "screens" / "windows" / "windows.json", layout)
    e = editor.Editor(r, str(layout))
    e.warnings = warnings
    yield e
    r.destroy()


def test_editor_tip_field(ed):
    ed.sel_id = "greet"
    ed.update_props()
    assert ed.vars["tip"].get().startswith("左の名前であいさつします")  # サンプルの説明
    ed.vars["tip"].set(" 名前を入れてから押します ")
    ed.apply_props()
    assert ed.sel_widget()["tip"] == "名前を入れてから押します"
    ed.update_props()
    assert ed.vars["tip"].get() == "名前を入れてから押します"
    ed.vars["tip"].set("")
    ed.apply_props()
    assert "tip" not in ed.sel_widget()
    ed.undo()
    assert ed.sel_widget()["tip"] == "名前を入れてから押します"


def test_editor_no_tip_on_panel(ed):
    panel = next(w for w in core.all_widgets(ed.doc["panel"]) if w["type"] in ("panel", "tabs"))
    ed.sel_id = panel["id"]
    ed.update_props()
    ed.vars["tip"].set("説明")
    ed.apply_props()
    assert ed.warnings == ["パネル・タブには説明を付けられません（中の部品に付けてください）"]
    assert "tip" not in panel


# ---------------------------------------------------------------- 本物のウィンドウ（CI で）
def test_real_tip_window(root):
    """本物のツールチップのウィンドウを出して、中身と、枠の無いウィンドウであることを確かめる
    （画面に出すので、手元では流さず CI で）"""
    win = tips.make_window(root, [("error", "年齢を入力してください"), ("tip", "数字で")], 10, 10)
    try:
        root.update()
        assert win.winfo_ismapped()
        assert bool(win.overrideredirect())
        labels = [w for w in win.winfo_children()[0].winfo_children()]
        assert [lb.cget("text") for lb in labels] == ["年齢を入力してください", "数字で"]
        assert str(labels[0].cget("fg")) == tips.ERROR_FG
    finally:
        win.destroy()
