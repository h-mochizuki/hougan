"""handlers を複数のファイルに分ける（同じフォルダの .py を import する）テスト"""

import sys
import textwrap

import pytest

from hougan import errors, screen


@pytest.fixture(autouse=True)
def restore_imports(monkeypatch):
    """テストで足した import の探し先と、読み込んだモジュールを、テストのあとに元に戻す"""
    monkeypatch.setattr(sys, "path", list(sys.path))
    before = set(sys.modules)
    yield
    for name in set(sys.modules) - before:
        del sys.modules[name]


def write(folder, name, src):
    path = folder / name
    path.write_text(textwrap.dedent(src), encoding="utf-8")
    return path


@pytest.fixture
def app(tmp_path):
    """screen.json の handlers が、同じフォルダの store.py を import する"""
    write(
        tmp_path,
        "store.py",
        """\
        ITEMS = []


        def add(text):
            ITEMS.append(text)
            return len(ITEMS)


        def broken():
            return 1 / 0
        """,
    )
    write(
        tmp_path,
        "screen_handlers.py",
        """\
        import store
        from store import add


        def on_add(ui):
            return add("りんご")


        def on_broken(ui):
            store.broken()
        """,
    )
    return tmp_path


def test_handlers_can_import_files_in_the_same_folder(app):
    h = screen.load_handlers(str(app / "screen.json"))
    assert h.on_add(None) == 1
    assert sys.path[0] == str(app)  # python でスクリプトを動かしたときと同じく、先頭に入る


def test_imported_files_are_shared_between_screens(app):
    """handlers は画面ごとに読み直すが、import したファイルは 1 度だけ読まれ、共有される"""
    h1 = screen.load_handlers(str(app / "screen.json"))
    h2 = screen.load_handlers(str(app / "screen.json"))
    assert h1 is not h2 and h1.store is h2.store
    h1.on_add(None)
    assert h2.on_add(None) == 2
    assert sys.path.count(str(app)) == 1  # 何度読んでも、探し先は 1 つだけ


def test_handlers_given_by_path_import_from_their_own_folder(app, tmp_path_factory):
    layout_dir = tmp_path_factory.mktemp("layout")
    h = screen.load_handlers(str(layout_dir / "x.json"), str(app / "screen_handlers.py"))
    assert h.on_add(None) == 1


def test_error_in_imported_file_points_to_that_file(app):
    h = screen.load_handlers(str(app / "screen.json"))
    with pytest.raises(ZeroDivisionError) as info:
        h.on_broken(None)
    message = errors.describe("on_broken", info.value)
    assert "場所: store.py の 10 行目" in message
    assert "return 1 / 0" in message


def test_missing_module_explains_where_to_put_the_file(tmp_path):
    write(tmp_path, "screen_handlers.py", "import no_such_helper_module\n")
    with pytest.raises(ModuleNotFoundError) as info:
        screen.load_handlers(str(tmp_path / "screen.json"))
    message = errors.describe("handlers の読み込み", info.value)
    assert "'no_such_helper_module' が見つかりません" in message
    assert "handlers と同じフォルダに置き" in message
