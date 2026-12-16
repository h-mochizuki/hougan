"""閉じるときの確認（ui.confirm_close）のテスト。
ダイアログは差し替えて答えを決める。画面は withdraw したまま（ウィンドウを出さない）。"""

import shutil
import tkinter as tk
from pathlib import Path

import pytest

from hougan import core, menu, screen, widgets
from hougan import ui as ui_module
from hougan.editor import app as editor
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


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
def asked(monkeypatch):
    """ダイアログの差し替え。answers に答えを入れておき、聞かれた文を asked.log に残す"""
    state = type("Asked", (), {})()
    state.log, state.yes_no, state.yes_no_cancel = [], True, True

    def yes_no(title, message, **k):
        state.log.append(("yes_no", message))
        return state.yes_no

    def yes_no_cancel(title, message, **k):
        state.log.append(("yes_no_cancel", message))
        return state.yes_no_cancel

    monkeypatch.setattr(ui_module.messagebox, "askyesno", yes_no)
    monkeypatch.setattr(ui_module.messagebox, "askyesnocancel", yes_no_cancel)
    return state


def closed(ui):
    return ui._closed


def test_no_confirm_by_default(root, asked):
    ui = UI(root)
    assert not ui.is_confirm_close_on()
    assert ui.close() is True and closed(ui)
    assert asked.log == []


@pytest.mark.parametrize(("answer", "is_closed"), [(True, True), (False, False)])
def test_confirm_yes_no(root, asked, answer, is_closed):
    ui = UI(root)
    ui.confirm_close()
    assert ui.is_confirm_close_on()
    asked.yes_no = answer
    assert ui.close() is is_closed
    assert closed(ui) is is_closed
    assert asked.log == [("yes_no", ui_module.CLOSE_MESSAGE)]


def test_confirm_can_be_turned_off_and_on(root, asked):
    ui = UI(root)
    ui.confirm_close(message="本当に閉じますか？")
    ui.confirm_close(False)
    assert not ui.is_confirm_close_on()
    ui.confirm_close(True, message="本当に閉じますか？")
    asked.yes_no = False
    assert ui.close() is False
    assert asked.log == [("yes_no", "本当に閉じますか？")]


def test_close_without_confirm(root, asked):
    ui = UI(root)
    ui.confirm_close()
    assert ui.close(confirm=False) is True
    assert asked.log == []


@pytest.mark.parametrize(
    ("answer", "save_returns", "is_closed", "saved"),
    [
        (None, True, False, False),  # キャンセル: 閉じない
        (False, True, True, False),  # いいえ: 保存せずに閉じる
        (True, True, True, True),  # はい: 保存して閉じる
        (True, None, True, True),  # 何も返さなくても、保存できたものとする
        (True, False, False, True),  # 保存をやめた・失敗した: 閉じない
    ],
)
def test_confirm_with_save(root, asked, answer, save_returns, is_closed, saved):
    ui = UI(root)
    calls = []

    def save(u):
        calls.append(u)
        return save_returns

    ui.confirm_close(save=save)
    asked.yes_no_cancel = answer
    assert ui.close() is is_closed
    assert calls == ([ui] if saved else [])
    assert asked.log == [("yes_no_cancel", ui_module.CLOSE_SAVE_MESSAGE)]


def test_save_error_keeps_window(root, asked, monkeypatch):
    reported = []
    monkeypatch.setattr(
        ui_module.errors, "report_error", lambda win, where, e: reported.append((where, str(e)))
    )

    def save_memo(u):
        raise OSError("書けません")

    ui = UI(root)
    ui.confirm_close(save=save_memo)
    assert ui.close() is False
    assert reported == [("save_memo", "書けません")]


def test_save_must_be_a_function(root):
    with pytest.raises(TypeError, match="関数 save"):
        UI(root).confirm_close(save="save_memo")


def test_shutdown_runs_after_confirm(root, asked):
    ui = UI(root)
    order = []
    ui.shutdown = lambda u: order.append("shutdown")
    ui.confirm_close()
    asked.yes_no = False
    ui.close()
    assert order == []  # やめたら shutdown は呼ばない
    asked.yes_no = True
    ui.close()
    assert order == ["shutdown"]


def test_child_asks_first(root, asked):
    parent = UI(root)
    win = tk.Toplevel(root)
    win.withdraw()  # 画面に出さない
    child = UI(win, parent=parent)
    parent.children.append(child)
    child.confirm_close(message="子を閉じますか？")
    parent.confirm_close(message="親を閉じますか？")
    asked.yes_no = False
    assert parent.close() is False  # 子でやめたので、親には聞かない
    assert asked.log == [("yes_no", "子を閉じますか？")]
    asked.yes_no = True
    assert parent.close() is True
    assert [m for _, m in asked.log[1:]] == ["子を閉じますか？", "親を閉じますか？"]


def test_child_skips_with_confirm_false(root, asked):
    parent = UI(root)
    win = tk.Toplevel(root)
    win.withdraw()
    child = UI(win, parent=parent)
    parent.children.append(child)
    child.confirm_close()
    assert parent.close(confirm=False) is True
    assert asked.log == []


def test_ask_yes_no_cancel(root, asked):
    ui = UI(root)
    for answer in (True, False, None):
        asked.yes_no_cancel = answer
        assert ui.ask_yes_no_cancel("保存しますか？") is answer


# ---------------------------------------------------------------- レイアウトの confirm_close
@pytest.mark.parametrize(
    ("value", "message"),
    [
        (True, ui_module.CLOSE_MESSAGE),
        ("終了しますか？", "終了しますか？"),
        (False, None),
        ("", None),
    ],
)
def test_layout_confirm_close(root, tmp_path, value, message):
    doc = core.new_doc()
    doc["confirm_close"] = value
    layout = tmp_path / "c.json"
    core.save(str(layout), doc)
    ui = screen.open_window(str(layout), master=root, frame=True)
    assert ui.is_confirm_close_on() is (message is not None)
    if message:
        assert ui._close_confirm == (message, None)


def test_validate_confirm_close():
    doc = core.new_doc()
    doc["confirm_close"] = 3
    assert any("confirm_close" in p for p in core.validate(doc))
    doc["confirm_close"] = "閉じますか？"
    assert core.validate(doc) == []


# ---------------------------------------------------------------- エディタ
@pytest.fixture
def ed(tmp_path, monkeypatch, make_root):
    r = make_root()
    r.withdraw()
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda *a, **k: None)
    layout = tmp_path / "sample.json"
    shutil.copy(EXAMPLES / "screens" / "windows" / "windows.json", layout)
    e = editor.Editor(r, str(layout))
    yield e
    r.destroy()


def test_editor_sets_confirm_close(ed):
    ed.apply_confirm_close(" 終了しますか？ ")
    assert ed.doc["confirm_close"] == "終了しますか？"
    ed.apply_confirm_close("")
    assert "confirm_close" not in ed.doc
    ed.undo()
    assert ed.doc["confirm_close"] == "終了しますか？"


# ------------------------------------- サンプル（examples/apps/memo/memo.json）
def test_memo_asks_only_when_changed(root, asked, tmp_path, monkeypatch):
    path = str(EXAMPLES / "apps" / "memo" / "memo.json")
    doc, handlers = core.load(path), screen.load_handlers(path)
    ui = UI(root, layout_path=path)
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, handlers)
    menu.build_menubar(root, doc, ui, handlers)
    handlers.startup(ui)
    assert not ui.is_confirm_close_on()  # まだ何も書いていない

    ui._key_handlers[menu.parse_key("F5")]()  # 日付を書き足す
    assert ui.is_confirm_close_on()

    saved = tmp_path / "memo.txt"
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(saved))
    asked.yes_no_cancel = None  # キャンセル
    assert ui.close() is False
    asked.yes_no_cancel = True  # 保存して閉じる
    assert ui.close() is True
    assert saved.read_text(encoding="utf-8").strip() != ""
