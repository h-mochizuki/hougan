"""テスト用の Tk を作る仕組み（conftest の new_root / tk_problem）のテスト。
画面は withdraw したまま。画面が無い環境ではスキップする。"""

import tkinter as tk

import pytest

NEED_DISPLAY_ENV = "HOUGAN_TEST_NEED_DISPLAY"
REAL_TK = tk.Tk  # テストの中で tk.Tk を差し替えても、本物を作れるように


def broken_tk():
    """初期化のスクリプトが読めていないときのように、tcl_findLibrary が無い Tk"""
    root = REAL_TK()
    root.withdraw()
    root.tk.call("rename", "tcl_findLibrary", "")
    return root


def test_healthy_root_has_no_problem(make_root, check_tk):
    root = make_root()
    root.withdraw()
    try:
        assert check_tk(root) is None
    finally:
        root.destroy()


def test_problem_without_init_script(make_root, check_tk):
    make_root().destroy()  # 画面が無ければここでスキップ
    root = broken_tk()
    try:
        assert "tcl_findLibrary がありません" in check_tk(root)
    finally:
        root.destroy()


def test_problem_when_images_cannot_be_made(make_root, check_tk):
    root = make_root()
    root.withdraw()
    try:
        root.tk.call("rename", "image", "")  # 画像を作れない
        assert check_tk(root).startswith("PNG 画像を読めません")
    finally:
        root.destroy()


def test_new_root_retries_broken_tk(make_root, monkeypatch):
    make_root().destroy()
    made = []

    def fake_tk():
        root = broken_tk() if not made else REAL_TK()
        root.withdraw()
        made.append(root)
        return root

    monkeypatch.setattr(tk, "Tk", fake_tk)
    with pytest.warns(UserWarning, match="tcl_findLibrary"):
        root = make_root(tries=2)
    try:
        assert root is made[1]
        assert not made[0].children and _destroyed(made[0])  # 壊れた方は片付ける
    finally:
        root.destroy()


def test_new_root_gives_up_on_broken_tk(make_root, monkeypatch):
    make_root().destroy()
    monkeypatch.setattr(tk, "Tk", broken_tk)
    monkeypatch.delenv(NEED_DISPLAY_ENV, raising=False)
    with pytest.raises(pytest.skip.Exception, match="tcl_findLibrary"):
        make_root(tries=1)
    monkeypatch.setenv(NEED_DISPLAY_ENV, "1")
    with pytest.raises(pytest.fail.Exception, match="tcl_findLibrary"):
        make_root(tries=1)


def _destroyed(root):
    try:
        root.winfo_exists()
    except tk.TclError:
        return True
    return False
