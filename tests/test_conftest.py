"""テスト用の Tk を作る仕組み（conftest の RetryingTk / new_root / tk_problem）のテスト。
画面は withdraw したまま。画面が無い環境ではスキップする。"""

import tkinter as tk

import pytest

NEED_DISPLAY_ENV = "HOUGAN_TEST_NEED_DISPLAY"
REAL_TK = tk.Tk  # conftest が差し替えた tk.Tk（RetryingTk）。テストの中で差し替えても作れるように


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


def test_problem_when_library_commands_cannot_be_loaded(make_root, check_tk):
    """使うときに読み込む命令（tk_focusNext）の在りかが分からない Tk は、使えない"""
    root = make_root()
    root.withdraw()
    try:
        root.tk.eval("array unset ::auto_index; set ::auto_path {}")
        assert "tk_focusNext を読み込めません" in check_tk(root)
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


def test_problem_when_image_files_cannot_be_read(make_root, check_tk, monkeypatch):
    """データからの PNG は読めても、ファイルからの PNG を読めなければ使えない"""
    root = make_root()
    root.withdraw()
    real_call = root.tk.call

    def call(*args):
        flat = args[0] if len(args) == 1 and isinstance(args[0], tuple) else args
        if flat[:2] == ("image", "create") and "-file" in flat:
            raise tk.TclError("")  # Windows の CI で見た、中身の無いエラー
        return real_call(*args)

    try:
        monkeypatch.setattr(root, "tk", _Wrapped(root.tk, call))
        assert check_tk(root).startswith("PNG 画像のファイルを読めません")
    finally:
        monkeypatch.undo()
        root.destroy()


class _Wrapped:
    """Tcl のインタプリタの call だけを差し替える（ほかはそのまま渡す）"""

    def __init__(self, real, call):
        self._real, self.call = real, call

    def __getattr__(self, name):
        return getattr(self._real, name)


def test_tk_is_replaced_everywhere(make_root):
    """hougan の中で作る Tk（runner.run・open_window・エディタ）も作り直せるよう、
    tk.Tk は差し替えてある"""
    from hougan import screen
    from hougan.editor import app

    root = make_root()
    try:
        assert type(root) is tk.Tk and tk.Tk.__name__ == "RetryingTk"
        assert screen.tk.Tk is tk.Tk and app.tk.Tk is tk.Tk
        assert isinstance(root, tk.Tk.__mro__[1])  # 本物の tkinter.Tk の子クラス
    finally:
        root.destroy()


def test_retries_when_tk_is_not_usable(make_root, monkeypatch):
    make_root().destroy()  # 画面が無ければここでスキップ
    checked = []

    def check_once_broken(root):
        checked.append(root)
        return "tcl_findLibrary がありません" if len(checked) == 1 else None

    monkeypatch.setattr(tk.Tk, "tries", 2)
    monkeypatch.setattr(tk.Tk, "check", staticmethod(check_once_broken))
    with pytest.warns(UserWarning, match="作り直しました: tcl_findLibrary"):
        root = make_root()
    try:
        assert len(checked) == 2
        root.withdraw()
        assert root.winfo_exists() and tk.Label(root, text="ok").cget("text") == "ok"
    finally:
        root.destroy()


def test_retries_when_tk_cannot_be_made(make_root, monkeypatch):
    make_root().destroy()
    real_init = tk.Tk.__mro__[1].__init__
    calls = []

    def init_once_failing(self, *args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise tk.TclError("Can't find a usable init.tcl")
        real_init(self, *args, **kwargs)

    monkeypatch.setattr(tk.Tk, "tries", 2)
    monkeypatch.setattr(tk.Tk.__mro__[1], "__init__", init_once_failing)
    with pytest.warns(UserWarning, match="init.tcl"):
        root = make_root()
    try:
        assert len(calls) == 2 and root.winfo_exists()
    finally:
        root.destroy()


def test_gives_up_on_broken_tk(make_root, monkeypatch):
    make_root().destroy()
    monkeypatch.setattr(tk.Tk, "tries", 2)
    monkeypatch.setattr(tk.Tk, "check", staticmethod(lambda root: "tcl_findLibrary がありません"))
    with pytest.raises(tk.TclError, match="2 回作っても使えません: tcl_findLibrary"):
        tk.Tk()  # hougan の中で作るときは、TclError のまま知らせる
    monkeypatch.delenv(NEED_DISPLAY_ENV, raising=False)
    with pytest.raises(pytest.skip.Exception, match="tcl_findLibrary"):
        make_root()
    monkeypatch.setenv(NEED_DISPLAY_ENV, "1")
    with pytest.raises(pytest.fail.Exception, match="tcl_findLibrary"):
        make_root()
