"""メニューバーとショートカットキー（hougan.menu）のテスト。
画面は withdraw したまま（ウィンドウを出さない）。
画面が無い環境では、画面を使うテストはスキップする。"""

import re
import shutil
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, menu, screen
from hougan.editor import app as editor
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
K = menu.parse_key

MENU = [
    {
        "label": "ファイル",
        "items": [
            {"id": "open", "label": "開く...", "key": "Ctrl+O"},
            "-",
            {"label": "最近のファイル", "items": [{"id": "recent", "label": "a.txt"}]},
        ],
    },
    {"label": "表示", "items": [{"id": "wrap", "label": "折り返す", "check": True, "key": "F2"}]},
]


def doc_with(menu_entries=MENU, widgets=()):
    doc = core.new_doc()
    doc["panel"]["widgets"] = list(widgets)
    doc["menu"] = menu_entries
    return doc


# ---------------------------------------------------------------- キーの指定
@pytest.mark.parametrize(
    ("text", "label", "sequences"),
    [
        ("Ctrl+S", "Ctrl+S", ["<Control-Key-s>", "<Control-Lock-Key-S>"]),
        ("ctrl+shift+z", "Ctrl+Shift+Z", ["<Control-Shift-Key-Z>", "<Control-Shift-Lock-Key-z>"]),
        ("Shift+Ctrl+Z", "Ctrl+Shift+Z", ["<Control-Shift-Key-Z>", "<Control-Shift-Lock-Key-z>"]),
        ("F5", "F5", ["<Key-F5>"]),
        ("Delete", "Delete", ["<Key-Delete>"]),
        ("Esc", "Esc", ["<Key-Escape>"]),
        ("Ctrl+1", "Ctrl+1", ["<Control-Key-1>"]),
        ("Alt+Enter", "Alt+Enter", ["<Alt-Key-Return>"]),
        ("Ctrl+PageDown", "Ctrl+PageDown", ["<Control-Key-Next>"]),
        ("Ctrl+Tab", "Ctrl+Tab", ["<Control-Key-Tab>"]),
        ("Ctrl+=", "Ctrl+=", ["<Control-Key-equal>"]),
        ("Ctrl+NumPlus", "Ctrl+NumPlus", ["<Control-Key-KP_Add>"]),
        ("Ctrl+NumMinus", "Ctrl+NumMinus", ["<Control-Key-KP_Subtract>"]),
    ],
)
def test_parse_key(text, label, sequences):
    key = K(text)
    assert key.label() == label
    assert key.sequences() == sequences
    assert K(label) == key  # 表示した名前を読み直しても同じキー


def test_key_on_macos_uses_command():
    key = K("Ctrl+Shift+S")
    assert key.label(aqua=True) == "Command-Shift-S"
    assert key.sequences(aqua=True)[0] == "<Command-Shift-Key-S>"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", "読めません"),
        ("Ctrl+", "読めません"),
        ("Hyper+S", "Ctrl・Shift・Alt だけ"),
        ("Ctrl+ほ", "読めません"),
        ("Ctrl+F13", "読めません"),
        ("Shift+1", "記号になる"),
        ("Tab", "カーソルを移す"),
        ("Shift+Tab", "カーソルを移す"),
    ],
)
def test_parse_key_rejects(text, reason):
    with pytest.raises(ValueError, match=reason):
        K(text)


@pytest.mark.parametrize(
    ("name", "label"),
    [
        ("on_key_ctrl_s", "Ctrl+S"),
        ("on_key_ctrl_shift_z", "Ctrl+Shift+Z"),
        ("on_key_f1", "F1"),
        ("on_key_escape", "Esc"),
        ("on_key_alt_pagedown", "Alt+PageDown"),
        ("on_key_ctrl_equal", "Ctrl+="),
        ("on_key_ctrl_numplus", "Ctrl+NumPlus"),
        ("on_key_ctrl_numminus", "Ctrl+NumMinus"),
    ],
)
def test_key_of_handler_and_back(name, label):
    key = menu.key_of_handler(name)
    assert key.label() == label
    assert menu.key_of_handler(menu.handler_of_key(key)) == key


def test_key_of_handler_other_names():
    assert menu.key_of_handler("on_save") is None
    with pytest.raises(ValueError):
        menu.key_of_handler("on_key_ctrl")


@pytest.mark.parametrize(
    ("key", "focus", "fires"),
    [
        # Ctrl のキーは、どこにカーソルがあっても呼ぶ
        ("Ctrl+S", None, True),
        ("Ctrl+S", "Entry", True),
        ("Ctrl+S", "Listbox", True),
        # ただし入力欄では、文字の編集（すべて選択・コピー・元に戻すなど）を入力欄に任せる
        ("Ctrl+C", "Entry", False),
        ("Ctrl+Z", "Text", False),
        ("Ctrl+Shift+Z", "Text", False),
        ("Ctrl+Left", "TCombobox", False),
        ("Ctrl+C", "Canvas", True),
        ("Alt+C", "Entry", True),
        # 修飾キー無しのキーは、キーで操作しない部品にカーソルがあるときだけ
        ("Delete", "Canvas", True),
        ("Delete", "Toplevel", True),
        ("Delete", "Entry", False),
        ("Up", "Listbox", False),
        ("Space", "Button", False),
        ("A", "Frame", True),
        ("Shift+A", "Text", False),
        # F キーと Esc は、いつでも
        ("F1", "Entry", True),
        ("Esc", "Treeview", True),
    ],
)
def test_fires_on(key, focus, fires):
    assert menu.fires_on(K(key), focus) is fires


# ---------------------------------------------------------------- レイアウトの menu
def test_menu_items_in_order():
    assert [e["id"] for e in menu.menu_items(doc_with())] == ["open", "recent", "wrap"]
    assert menu.menu_items(core.new_doc()) == []


def test_validate_ok():
    assert core.validate(doc_with()) == []
    assert core.validate(core.new_doc()) == []  # menu が無くてもよい


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ({"label": "x"}, "リストで"),
        ([{"label": "ファイル"}], "items がリスト"),
        ([{"items": []}], "名前（label）の無い"),
        (["-"], "名前（label）の無い"),
        ([{"label": "F", "items": [{"label": "開く"}]}], "「開く」の id がありません"),
        ([{"label": "F", "items": [{"label": "開く", "id": "a b"}]}], "id がありません"),
        (
            [{"label": "F", "items": [{"label": "a", "id": "x"}, {"label": "b", "id": "x"}]}],
            "id 'x' が重複",
        ),
        ([{"label": "F", "items": [{"label": "a", "id": "x", "key": "Hyper+A"}]}], "Hyper"),
        (
            [
                {
                    "label": "F",
                    "items": [
                        {"label": "a", "id": "x", "key": "Ctrl+S"},
                        {"label": "b", "id": "y", "key": "ctrl+s"},
                    ],
                }
            ],
            "Ctrl+S が「a」と「b」の両方",
        ),
    ],
)
def test_validate_problems(entries, message):
    problems = core.validate(doc_with(entries))
    assert any(message in p for p in problems), problems


def test_validate_menu_id_same_as_widget():
    button = {"type": "button", "id": "open", "x": 0, "y": 0, "w": 2, "h": 1, "text": ""}
    problems = core.validate(doc_with(widgets=[button]))
    assert any("id 'open' が重複" in p for p in problems)


def test_check_handler_names_with_menu():
    names = [
        "on_open",
        "on_wrap",
        "on_key_ctrl_l",
        "on_key_f1",
        "on_key_ctrl_o",  # メニューの「開く...」に付いている
        "on_key_hyper_x",
        "on_open_change",
        "build_recent",
        "on_opne",
    ]
    problems = screen.check_handler_names(names, doc_with())
    text = "\n".join(problems)
    assert "on_key_ctrl_o: Ctrl+O はメニューの「開く...」に付いている" in text
    assert "on_key_hyper_x" in text
    assert "on_open_change: 'open' はメニューの項目" in text
    assert "build_recent: 'recent' はメニューの項目" in text
    assert "on_opne: id 'opne' の部品がレイアウトにありません" in text
    assert "もしかして 'open'" in text
    assert len(problems) == 5


def test_widget_id_starting_with_key_wins():
    """部品の id が key_ で始まるときは、on_key_... はその部品の動作"""
    button = {"type": "button", "id": "key_a", "x": 0, "y": 0, "w": 2, "h": 1, "text": ""}
    assert screen.check_handler_names(["on_key_a"], doc_with([], [button])) == []


# ---------------------------------------------------------------- エディタで書く形
TEXT = """\
ファイル
  開く... = open [Ctrl+O]
  -
  最近のファイル
    a.txt = recent
表示
  [x] 折り返す = wrap [F2]"""


def test_text_round_trip():
    assert menu.text_to_menu(TEXT) == MENU
    assert menu.menu_to_text(MENU) == TEXT
    assert menu.text_to_menu("") == []


def test_text_check_off_and_blank_lines():
    entries = menu.text_to_menu("表示\n\n    [ ] 方眼 = grid\n")
    assert entries == [
        {"label": "表示", "items": [{"id": "grid", "label": "方眼", "check": False}]}
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("開く = open", "1 行目: 字下げの無い行はメニューの名前"),
        ("ファイル", "1 行目: 「ファイル」の書き方が読めません"),
        ("ファイル\n  開く", "2 行目: 「開く」の書き方が読めません"),
        ("-\nファイル\n  a = a", "1 行目: 区切り線は、メニューの中"),
        ("ファイル\n  開く = open [Hyper+O]", "2 行目: キー 'Hyper+O'"),
        ("ファイル\n  開く = open\n    a = a", "2 行目: id のある項目の下"),
        ("ファイル\n\t開く = open", "2 行目: 字下げはスペース"),
    ],
)
def test_text_errors(text, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        menu.text_to_menu(text)


# ---------------------------------------------------------------- ひな形
def test_handler_stubs_for_menu(tmp_path):
    path = tmp_path / "app_handlers.py"
    items = core.menu_handler_items(doc_with())
    assert [i["id"] for i in items] == ["open", "recent", "wrap"]
    added, _ = core.add_handler_stubs(str(path), items)
    assert added == ["on_open", "on_recent", "on_wrap"]
    src = path.read_text(encoding="utf-8")
    assert "# メニューの「開く...」: 選ばれたときに呼ばれる（Ctrl+O でも）" in src
    assert 'checked = ui.get("wrap")' in src
    compile(src, str(path), "exec")


# ---------------------------------------------------------------- 画面
@pytest.fixture
def made(root):
    log = []
    handlers = types.SimpleNamespace(
        on_open=lambda ui: log.append("open"),
        on_wrap=lambda ui: log.append(("wrap", ui.get("wrap"))),
        on_key_ctrl_l=lambda ui: log.append("ctrl_l"),
        on_key_ctrl_o=lambda ui: log.append("never"),  # メニューの「開く...」が優先
        on_key_hyper_x=lambda ui: log.append("never"),  # 読めないキーは結び付けない
        on_key_f1=lambda ui: log.append("f1"),
    )
    ui = UI(root)
    menu.build_menubar(root, doc_with(), ui, handlers)
    return ui, log


def press(ui, text):
    return ui._key_handlers[K(text)]()


def test_menubar_items(made, root):
    ui, _ = made
    assert {k: v[0] for k, v in ui.items.items()} == {
        "open": "menuitem",
        "recent": "menuitem",
        "wrap": "menucheck",
    }
    bar = root.nametowidget(root.cget("menu"))
    assert [bar.entrycget(i, "label") for i in range(bar.index("end") + 1)] == ["ファイル", "表示"]
    aqua = menu.is_aqua(root)  # macOS では Ctrl は Command
    assert ui.items["open"][1].cget("accelerator") == ("Command-O" if aqua else "Ctrl+O")
    assert ui.get("wrap") is True  # 初めからチェックが付いている
    assert ui.get("open") == "開く..."


def test_select_menu_items_and_keys(made):
    ui, log = made
    ui.items["open"][1].invoke()
    assert press(ui, "Ctrl+O") == "break"
    press(ui, "F2")  # チェックが外れてから on_wrap が呼ばれる
    press(ui, "Ctrl+L")
    press(ui, "F1")
    ui.items["recent"][1].invoke()  # on_recent が無くても、エラーにならない
    assert log == ["open", "open", ("wrap", False), "ctrl_l", "f1"]
    assert sorted(k.label() for k in ui._key_handlers) == ["Ctrl+L", "Ctrl+O", "F1", "F2"]


def test_key_bound_to_window(made, root):
    ui, _ = made
    for seq in K("Ctrl+O").sequences(menu.is_aqua(root)):  # macOS では Command
        assert root.bind(seq)
    assert root.bind("<Key-F1>")


def test_disabled_item_is_not_selected_by_key(made):
    ui, log = made
    ui.disable("open")
    assert not ui.is_enabled("open")
    assert ui.items["open"][1].cget("state") == "disabled"
    press(ui, "Ctrl+O")
    assert log == []
    ui.enable("open")
    press(ui, "Ctrl+O")
    assert log == ["open"]


def test_set_menu_items(made):
    ui, log = made
    ui.set("wrap", False)
    assert ui.get("wrap") is False
    ui.set("open", "ファイルを開く...")
    assert ui.get("open") == "ファイルを開く..."
    assert log == []  # ui.set では動作を呼ばない


@pytest.mark.parametrize("method", ["show", "hide", "is_shown", "focus"])
def test_methods_not_for_menu_items(made, method):
    ui, _ = made
    with pytest.raises(TypeError, match="メニューの項目 'open' には使えません"):
        getattr(ui, method)("open")


def test_handler_error_is_reported(root, monkeypatch):
    reported = []
    monkeypatch.setattr(
        "hougan.errors.report_error", lambda win, where, e: reported.append((where, str(e)))
    )

    def on_open(ui):
        raise RuntimeError("こわれた")

    ui = UI(root)
    menu.build_menubar(root, doc_with(), ui, types.SimpleNamespace(on_open=on_open))
    press(ui, "Ctrl+O")
    assert reported == [("on_open", "こわれた")]


def test_no_menu_no_menubar(root):
    ui = UI(root)
    menu.build_menubar(root, core.new_doc(), ui, None)
    assert ui._menubar is None and str(root.cget("menu")) == ""


def test_frame_has_no_menubar(root, tmp_path):
    layout = tmp_path / "m.json"
    core.save(str(layout), doc_with())
    ui = screen.open_window(str(layout), master=root, frame=True)
    assert ui._menubar is None and "open" not in ui.items


# ---------------------------------------------------------------- エディタ
@pytest.fixture
def ed(tmp_path, monkeypatch, make_root):
    root = make_root()
    root.withdraw()
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda *a, **k: None)
    layout = tmp_path / "sample.json"
    shutil.copy(EXAMPLES / "screens" / "windows" / "windows.json", layout)
    e = editor.Editor(root, str(layout))
    yield e
    root.destroy()


def test_editor_apply_menu_text(ed):
    assert ed.apply_menu_text(TEXT) is None
    assert ed.doc["menu"] == MENU
    ed.undo()
    assert "menu" not in ed.doc
    ed.redo()
    assert ed.apply_menu_text("") is None  # 空にすると menu ごと消す
    assert "menu" not in ed.doc


def test_editor_apply_menu_text_errors(ed):
    assert "2 行目" in ed.apply_menu_text("ファイル\n  開く")
    some_id = next(core.all_widgets(ed.doc["panel"]))["id"]
    assert "重複" in ed.apply_menu_text(f"ファイル\n  開く = {some_id}")
    assert "menu" not in ed.doc  # 誤りがあれば変えない


def test_editor_write_all_handlers_includes_menu(ed):
    ed.apply_menu_text(TEXT)
    ed.write_handlers(every=True)
    src = Path(core.handlers_path(ed.path)).read_text(encoding="utf-8")
    assert "def on_open(ui):" in src and "def on_wrap(ui):" in src


@pytest.mark.window
def test_real_key_presses_reach_handlers(made, root):
    """本物のキーのイベントで、メニューの項目と on_key_<キー> が呼ばれる
    （キーのイベントは表示している画面にしか届かないので、画面に出す。手元では流さず CI で）"""
    ui, log = made
    entry = tk.Entry(root)
    entry.pack()
    root.deiconify()
    root.update()
    root.focus_force()
    root.update()
    aqua = menu.is_aqua(root)  # macOS では Ctrl は Command
    for seq in [*K("Ctrl+O").sequences(aqua), "<Key-F1>"]:  # Caps Lock 中の Ctrl+O も
        root.event_generate(seq, when="now")
    entry.focus_force()
    root.update()
    entry.event_generate(K("Ctrl+L").sequences(aqua)[0], when="now")  # 入力欄にカーソルがあっても
    entry.event_generate("<Key-F1>", when="now")
    root.update()
    assert log == ["open", "open", "f1", "ctrl_l", "f1"]


def test_menu_keys_come_before_the_input_own_keys(made, root):
    """入力欄では、ショートカットキーを入力欄のもともとの動き（Text の Ctrl+O は改行を入れる、
    Entry の Ctrl+D は 1 文字消す など）より先に受ける。名札は部品のクラスの直前に 1 つだけ入る"""
    text, entry, button = tk.Text(root), tk.Entry(root), tk.Button(root)
    menu.guard_inputs(root)
    menu.guard_inputs(root)  # 2 回呼んでも 1 つだけ
    tag = menu.input_key_tag(root)
    for w in (text, entry):
        tags = w.bindtags()
        assert tags.count(tag) == 1 and tags.index(tag) == tags.index(w.winfo_class()) - 1
    assert tag not in button.bindtags()  # 入力欄だけ
    # macOS では Ctrl でなく ⌘（Tk は <Mod1-Key-o> と書き換えて覚えるので、名前で引いて確かめる）
    for seq in K("Ctrl+O").sequences(menu.is_aqua(root)):
        assert root.bind_class(tag, seq)


@pytest.mark.window
def test_menu_key_in_text_does_not_run_the_text_own_key(made, root):
    ui, log = made
    text = tk.Text(root)
    text.pack()
    menu.guard_inputs(root)
    text.insert("1.0", "abc")
    text.mark_set("insert", "1.1")
    root.deiconify()
    text.focus_force()
    root.update()
    text.event_generate(K("Ctrl+O").sequences(menu.is_aqua(root))[0])  # macOS では ⌘+O
    root.update()
    assert log == ["open"]
    assert text.get("1.0", "end-1c") == "abc"  # Text の Ctrl+O（改行を入れる）は動かない
