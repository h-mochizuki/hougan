"""エラーの知らせ方（errors.describe / report_error）のテスト。
よくある間違いを含む handlers ファイルを一時フォルダに作り、読み込んで呼んで、
知らせる文を確かめる。"""

import textwrap
import tkinter as tk

import pytest

from hougan import core, errors, screen
from hougan.errors import UnknownIdError


class FakeUI:
    """ui.get は、知らない id なら UnknownIdError、ほかは None を返す"""

    def get(self, wid):
        if wid not in ("name", "task"):
            raise UnknownIdError(wid, ["name", "task", "tasks"])
        return None

    def set(self, wid, value):
        pass


def handlers(tmp_path, source, name="demo"):
    path = tmp_path / f"{name}.json"
    core.save(str(path), core.new_doc())
    (tmp_path / f"{name}_handlers.py").write_text(textwrap.dedent(source), encoding="utf-8")
    return screen.load_handlers(str(path))


def message_of(fn, *args):
    """fn を呼んで起きたエラーの、知らせる文"""
    try:
        fn(*args)
    except Exception as e:
        return errors.describe(fn.__name__, e)
    raise AssertionError("エラーになりませんでした")


SOURCE = """\
tasks = []


def on_name(ui):
    tasks.append(taks)


def on_attr(ui):
    tasks.apend("x")


def on_none(ui):
    value = ui.get("name")
    value.strip()


def on_concat(ui):
    count = 3
    ui.set("name", "残り " + count + " 件")


def on_index(ui):
    return tasks[0]


def on_zero(ui):
    return 1 / 0


def on_int(ui):
    return int("3 個")


def on_unknown_id(ui):
    ui.get("taks")


def on_key(ui):
    return {"a": 1}["b"]


def on_file(ui):
    open("どこにも無い.txt", encoding="utf-8")


def on_no_ui():
    pass
"""


@pytest.mark.parametrize(
    ("fn", "line", "code", "cause"),
    [
        (
            "on_name",
            5,
            "tasks.append(taks)",
            "'taks' という名前がありません（もしかして 'tasks'？）",
        ),
        (
            "on_attr",
            9,
            'tasks.apend("x")',
            "list には .apend がありません（もしかして 'append'？）",
        ),
        ("on_none", 14, "value.strip()", "None（値が無いこと）に .strip を使っています"),
        ("on_concat", 19, 'ui.set("name", "残り " + count + " 件")', "str(数)"),
        ("on_index", 23, "return tasks[0]", "範囲の外の番号"),
        ("on_zero", 27, "return 1 / 0", "0 で割ろうとしています"),
        ("on_int", 31, 'return int("3 個")', "数にできない文字"),
        ("on_key", 39, 'return {"a": 1}["b"]', "辞書にキー 'b' がありません"),
        ("on_file", 43, 'open("どこにも無い.txt", encoding="utf-8")', "ファイルが見つかりません"),
    ],
)
def test_describe_points_to_the_line_and_explains(tmp_path, fn, line, code, cause):
    h = handlers(tmp_path, SOURCE)
    text = message_of(getattr(h, fn), FakeUI())
    lines = text.splitlines()
    assert lines[0] == f"{fn} でエラーが起きました。"
    assert f"場所: demo_handlers.py の {line} 行目" in lines
    assert f"    {code}" in lines  # その行も出す
    [reason] = [x for x in lines if x.startswith("原因: ")]
    assert cause in reason
    assert any(x.startswith("（Python のメッセージ: ") for x in lines)  # 検索できるよう、元の文も
    assert lines[-1] == "詳しくはターミナルを見てください。"


def test_hougan_errors_point_to_the_callers_line(tmp_path, make_root):
    """ui.get に無い id を渡したとき（エラーは hougan の ui.py の中で起きる）も、呼んだ行を指す。
    hougan のエラーはもともと日本語なので、Python のメッセージは付けない"""
    from hougan import widgets
    from hougan.ui import UI

    h = handlers(tmp_path, SOURCE)
    root = make_root()
    root.withdraw()
    try:
        doc = core.new_doc()
        doc["panel"]["widgets"] = [core.make_widget(doc, "entry", 0, 0, 4, 1)]
        doc["panel"]["widgets"][0]["id"] = "tasks"
        ui = UI(root)
        widgets.build_panel(root, doc["panel"], doc["cell"], ui, h)
        text = message_of(h.on_unknown_id, ui)
    finally:
        root.destroy()
    assert "場所: demo_handlers.py の 35 行目" in text and '    ui.get("taks")' in text
    assert "原因: id 'taks' の部品はレイアウトにありません（もしかして 'tasks'？）" in text
    assert "Python のメッセージ" not in text


def test_handler_without_ui(tmp_path):
    h = handlers(tmp_path, SOURCE)
    text = message_of(h.on_no_ui, FakeUI())
    assert "関数が ui を受け取っていません" in text and "def on_xxx(ui):" in text


@pytest.mark.parametrize(
    ("source", "line", "hint"),
    [
        ("def on_add(ui)\n    pass\n", 1, "行の終わりに : がありません"),
        (
            "def on_add(ui):\n  x = 1\n    y = 2\n",
            3,
            "字下げ（行の先頭の空白）が、前の行より多すぎます",
        ),
        ("def on_add(ui):\npass\n", 2, "次の行は、字下げしてください"),
        ('def on_add(ui):\n    ui.set("a", "b"\n', 2, "( や [ や { が閉じていません"),
        ('def on_add(ui):\n    ui.set("a)\n', 2, "文字の \" や ' が閉じていません"),
        ("def on_add(ui):\n　   pass\n", 2, "全角の空白"),
        ("def on_add(ui):\n    if x = 1:\n        pass\n", 2, "=="),
    ],
)
def test_syntax_errors_in_handlers(tmp_path, source, line, hint):
    with pytest.raises(SyntaxError) as e:
        handlers(tmp_path, source)
    text = errors.describe("handlers ファイルの読み込み", e.value)
    assert text.startswith(
        "handlers ファイルの読み込みでエラーが起きました。"
    )  # 日本語のあとは空けない
    assert f"場所: demo_handlers.py の {line} 行目" in text
    assert "原因: handlers ファイルの書き方（文法）に誤りがあります。" in text and hint in text
    # エディタで保存したときの知らせにも、同じ説明が付く
    [problem] = screen.check_handlers_file(str(tmp_path / "demo_handlers.py"), core.new_doc())
    assert (
        problem.startswith(f"demo_handlers.py に文法エラーがあります（{line} 行目")
        and hint in problem
    )


def test_unknown_errors_still_have_the_original_message():
    try:
        raise RuntimeError("何か")
    except RuntimeError as e:
        text = errors.describe("on_x", e)
    assert "原因: Python のエラーです" in text
    assert "（Python のメッセージ: RuntimeError: 何か）" in text
    assert "場所:" in text  # このテストのファイルも、利用者が書いたファイルとして扱う


def test_report_error_shows_dialog_and_prints(make_root, monkeypatch, capsys):
    root = make_root()
    root.withdraw()
    shown = []
    monkeypatch.setattr(
        errors.messagebox, "showerror", lambda title, message, **k: shown.append((title, message))
    )
    try:
        try:
            [][0]
        except IndexError as e:
            error = e
        errors.report_error(root, "on_add", error)
        assert shown == [("エラー", errors.describe("on_add", error))]
        err = capsys.readouterr().err
        assert "Traceback" in err and "on_add でエラーが起きました。" in err  # ターミナルにも
        root.destroy()
        errors.report_error(root, "on_add", error)  # 画面が閉じたあとは、ターミナルだけ
        assert len(shown) == 1
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass
