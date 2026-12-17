"""印 window の付け忘れ・付けすぎを見つける。

ウィンドウを画面に出す・フォーカスを取る・本物のクリップボードに書くテストは、
並べて流すとほかのテストと取り合うので、印 window を付けて 1 つずつ流す（docs/development.md）。
付け忘れると、手元で流したときに画面にウィンドウが出て、CI ではときどき失敗するようになる。
ここでは、テストのソースを読んで、そういう処理を呼んでいるテストに印があるかを確かめる。
"""

import ast
from pathlib import Path

TESTS = Path(__file__).resolve().parent

# 呼ぶと、ウィンドウを出す・フォーカスを取る・本物のクリップボードに書くメソッド・関数
WINDOW_CALLS = {
    "deiconify",  # 隠した画面を出す
    "focus_force",  # フォーカスを取る
    "make_window",  # tips.make_window: ツールチップのウィンドウを出す
    "copy_text",  # ui.copy_text: 本物のクリップボードに書く
    "clipboard_append",
    "clipboard_clear",
}
# 使うと、本物のクリップボードに書く名前（エディタのコピー。ふだんは conftest が差し替えている）
WINDOW_NAMES = {"REAL_CLIPBOARD"}


def uses_window(node, helpers):
    """関数 node が、ウィンドウを出すなどの処理（または、それをする補助の関数・準備）を使うか"""
    args = {a.arg for a in node.args.args}
    if args & helpers:  # そういう準備（fixture）を引数で受け取る
        return True
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if name in WINDOW_CALLS or name in helpers:
                return True
        elif isinstance(n, ast.Name) and n.id in WINDOW_NAMES:
            return True
    return False


def has_window_mark(node):
    return any(ast.unparse(d) == "pytest.mark.window" for d in node.decorator_list)


def check(src):
    """(印が無いのにウィンドウを使うテスト, 印があるのに使わないテスト) の名前の一覧"""
    funcs = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)]
    # ウィンドウを使う補助の関数・準備（それを使う関数も、またそうなる）
    helpers = set()
    while True:
        more = {
            n.name
            for n in funcs
            if not n.name.startswith("test_") and n.name not in helpers and uses_window(n, helpers)
        }
        if not more:
            break
        helpers |= more
    missing, extra = [], []
    for n in funcs:
        if not n.name.startswith("test_"):
            continue
        used, marked = uses_window(n, helpers), has_window_mark(n)
        if used and not marked:
            missing.append(n.name)
        elif marked and not used:
            extra.append(n.name)
    return missing, extra


def test_window_tests_are_marked():
    problems = []
    for path in sorted(TESTS.glob("test_*.py")):
        missing, extra = check(path.read_text(encoding="utf-8"))
        problems += [f"{path.name}::{name}: @pytest.mark.window を付ける" for name in missing]
        problems += [f"{path.name}::{name}: @pytest.mark.window は要らない" for name in extra]
    assert problems == []


def test_check_finds_missing_and_extra_marks():
    src = """
import pytest

def show(root):
    root.deiconify()

@pytest.fixture
def shown(root):
    show(root)
    return root

def test_direct(root):
    root.focus_force()

def test_by_helper(root):
    show(root)

def test_by_fixture(shown):
    pass

def test_clipboard(ui):
    ui.copy_text("x")

def test_patched_only(ui, monkeypatch):
    monkeypatch.setattr(ui, "copy_text", print)  # 名前が文字で出るだけ

@pytest.mark.window
def test_marked(root):
    root.deiconify()

@pytest.mark.window
def test_marked_without_window(root):
    pass
"""
    missing, extra = check(src)
    assert missing == ["test_direct", "test_by_helper", "test_by_fixture", "test_clipboard"]
    assert extra == ["test_marked_without_window"]
