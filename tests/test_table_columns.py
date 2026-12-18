"""表の列の幅と寄せ方（レイアウトの columns）のテスト"""

import pytest

from hougan import core, widgets
from hougan.core import Column as C
from hougan.editor import app as editor
from hougan.ui import UI

CODE_NAME_PRICE = [
    {"title": "コード", "width": 2},
    "名前",
    {"title": "値段", "width": 2.5, "align": "right"},
]


def table(columns=None, text="コード,名前,値段", w=10):
    wd = {"id": "tbl", "type": "table", "text": text, "x": 0, "y": 0, "w": w, "h": 4}
    if columns is not None:
        wd["columns"] = columns
    return wd


# --- レイアウトの読み書き -------------------------------------------------------
def test_columns_from_text_or_list():
    assert core.table_columns(table()) == [
        C("コード", None, "left"),
        C("名前", None, "left"),
        C("値段", None, "left"),
    ]
    assert core.table_columns(table(text="")) == [C("列1", None, "left")]
    assert core.table_columns(table(CODE_NAME_PRICE, text="")) == [
        C("コード", 2, "left"),
        C("名前", None, "left"),
        C("値段", 2.5, "right"),
    ]
    # 見出しには「,」も「:」も書ける
    assert core.table_columns(table(["a,b", {"title": "比率:1", "align": "center"}])) == [
        C("a,b", None, "left"),
        C("比率:1", None, "center"),
    ]


def test_set_columns_writes_columns_only_when_a_width_or_align_is_given():
    wd = table()
    core.set_table_columns(wd, [("コード", 2, "left"), ("名前", None, "left")])
    assert wd["columns"] == [{"title": "コード", "width": 2}, "名前"]
    assert wd["text"] == "コード,名前"
    core.set_table_columns(wd, [("コード", None, "left"), ("値段", None, "right")])
    assert wd["columns"] == ["コード", {"title": "値段", "align": "right"}]  # 左は書かない
    core.set_table_columns(wd, [("コード", None, "left", ["a", "b"]), ("名前", None, "left", True)])
    assert wd["columns"] == [
        {"title": "コード", "edit": ["a", "b"]},
        {"title": "名前", "edit": True},
    ]
    core.set_table_columns(wd, [("コード", None, "left"), ("名前", None, "left")])
    assert "columns" not in wd  # 幅も寄せ方も無ければ、今までと同じ文字だけの形
    assert wd["text"] == "コード,名前"


@pytest.mark.parametrize(
    ("wd", "problem"),
    [
        (table(CODE_NAME_PRICE), None),
        (table("コード"), "列のリストで書いてください"),
        (table([]), "列のリストで書いてください"),
        (table([3]), "1 列目の書き方が違います"),
        (table([{"width": 2}]), "1 列目の書き方が違います"),
        (table(["a", {"title": "b", "color": "red"}]), "2 列目に、使えない項目があります: color"),
        (table([{"title": "b", "align": "end"}]), "列「b」の寄せ方 'end' は"),
        (table([{"title": "b", "width": 0}]), "列「b」の幅 0 は"),
        (table([{"title": "b", "width": True}]), "列「b」の幅 True は"),
        (table([{"title": "b", "width": "2"}]), "列「b」の幅 '2' は"),
        (table([{"title": "b", "edit": True}, {"title": "c", "edit": ["左", "右"]}]), None),
        (table([{"title": "b", "edit": "yes"}]), "列「b」の edit 'yes' は"),
        (table([{"title": "b", "edit": []}]), "列「b」の edit [] は"),
        (table([{"title": "b", "edit": [1, 2]}]), "列「b」の edit [1, 2] は"),
        ({**table(), "type": "listbox", "columns": ["a"]}, "表にだけ書けます"),
    ],
)
def test_columns_problems(wd, problem):
    problems = core.columns_problems(wd)
    if problem is None:
        assert problems == []
    else:
        assert len(problems) == 1 and problem in problems[0], problems


def test_validate_and_load(tmp_path):
    doc = core.new_doc()
    doc["panel"]["widgets"].append(table(CODE_NAME_PRICE, text="古い見出し"))
    path = tmp_path / "t.json"
    core.save(str(path), doc)
    loaded = core.load(str(path))
    assert core.validate(loaded) == []
    assert loaded["panel"]["widgets"][0]["text"] == "コード,名前,値段"  # 文字は列の見出しにそろえる
    loaded["panel"]["widgets"][0]["columns"] = [{"title": "a", "width": -1}]
    assert any("列「a」の幅 -1" in p for p in core.validate(loaded))


# --- 実行のとき ---------------------------------------------------------------
def build(root, wd):
    ui = UI(root)
    panel = {"cols": 12, "rows": 6, "widgets": [wd]}
    widgets.build_panel(root, panel, 32, ui, None)
    return ui.items["tbl"][1].tree


def column(tree, i):
    c = tree.column(str(i))
    return int(c["width"]), int(c["minwidth"]), bool(int(c["stretch"]))


def anchors(tree, n=3):
    return [str(tree.column(str(i), "anchor")) for i in range(n)]


def test_given_widths_are_fixed_and_the_others_share_the_rest(root):
    tree = build(root, table(CODE_NAME_PRICE))
    assert [tree.heading(str(i), "text") for i in range(3)] == ["コード", "名前", "値段"]
    assert column(tree, 0) == (64, 20, False)  # 2 マス（1 マス 32px）。ドラッグで細くもできる
    assert column(tree, 1)[2] is True  # 幅の無い列が伸び縮みする
    assert column(tree, 2) == (80, 20, False)  # 2.5 マス


def test_align(root):
    columns = ["a", {"title": "b", "align": "center"}, {"title": "c", "align": "right"}]
    tree = build(root, table(columns))
    assert anchors(tree) == ["w", "center", "e"]
    assert [str(tree.heading(str(i), "anchor")) for i in range(3)] == ["center"] * 3  # 見出しは中央


def test_without_widths_every_column_shares(root):
    tree = build(root, table())
    assert all(column(tree, i)[2] for i in range(3))


def test_when_every_width_is_given_the_last_column_takes_the_rest(root):
    tree = build(root, table([{"title": "a", "width": 2}, {"title": "b", "width": 3}]))
    assert column(tree, 0) == (64, 20, False)
    assert column(tree, 1) == (96, 96, True)  # 残りを使うが、決めた幅より縮めない


def test_sorting_keeps_column_titles(root):
    ui = UI(root)
    widgets.build_panel(
        root, {"cols": 12, "rows": 6, "widgets": [table(CODE_NAME_PRICE)]}, 32, ui, None
    )
    ui.set_items("tbl", [["2", "b", "10"], ["1", "a", "20"]])
    ui.sort("tbl", "値段", descending=True)
    assert ui.sorted_by("tbl") == (2, True)  # 見出しの文字で指定した列


@pytest.mark.window
def test_real_widths_on_screen(root):
    """画面に出して、決めた幅の列はその幅のまま、ほかの列が残りを使うことを確かめる"""
    tree = build(root, table(CODE_NAME_PRICE))
    root.geometry("384x192")
    root.deiconify()
    root.update()
    widths = [int(tree.column(str(i), "width")) for i in range(3)]
    assert widths[0] == 64 and widths[2] == 80
    assert widths[1] > 64  # 表の幅（10 マス）から、決めた 2 列の分を引いた残り


# --- エディタ -----------------------------------------------------------------
@pytest.fixture
def ed(tmp_path, monkeypatch, root):
    warnings = []
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda t, msg, **k: warnings.append(msg))
    doc = core.new_doc()
    doc["panel"]["widgets"] += [
        table(),
        {**table(), "id": "lst", "type": "listbox", "y": 4, "h": 3},
    ]
    path = tmp_path / "t.json"
    core.save(str(path), doc)
    e = editor.Editor(root, str(path))
    e.warnings = warnings
    e.sel_id = "tbl"
    e.update_props()
    return e


def widths(ed):
    return [(title, var.get()) for title, var, _ in ed.col_vars]


def aligns(ed):
    return [align.get() for _, _, align in ed.col_vars]


def test_editor_shows_a_width_field_per_column(ed):
    assert widths(ed) == [("コード", ""), ("名前", ""), ("値段", "")]
    assert aligns(ed) == ["左", "左", "左"]
    ed.sel_id = "lst"
    ed.update_props()
    assert ed.col_vars == []  # 表でなければ、欄は出ない


def test_editor_sets_widths_and_keeps_them_when_columns_change(ed):
    ed.col_vars[0][1].set("2")
    ed.col_vars[2][1].set(" 1.5 ")
    ed.apply_props()
    wd = ed.sel_widget()
    assert wd["columns"] == [
        {"title": "コード", "width": 2},
        "名前",
        {"title": "値段", "width": 1.5},
    ]
    assert widths(ed) == [("コード", "2"), ("名前", ""), ("値段", "1.5")]

    ed.vars["text"].set("値段,コード,備考")  # 並べ替えて、足して、消す
    ed.apply_props()
    assert wd["columns"] == [
        {"title": "値段", "width": 1.5},
        {"title": "コード", "width": 2},
        "備考",
    ]
    assert wd["text"] == "値段,コード,備考"

    for _, var, _ in ed.col_vars:
        var.set("")
    ed.apply_props()
    assert "columns" not in wd and wd["text"] == "値段,コード,備考"
    ed.undo()
    assert "columns" in ed.sel_widget()


@pytest.mark.parametrize("bad", ["abc", "0", "-1", "inf"])
def test_editor_rejects_bad_width(ed, bad):
    ed.col_vars[1][1].set(bad)
    ed.apply_props()
    assert ed.warnings == [
        "列「名前」の幅は、0 より大きい数（マス）で入力してください（空なら自動）"
    ]
    assert "columns" not in ed.sel_widget()


def test_editor_keeps_cell_edit_settings(ed):
    """エディタの欄に無いセルの編集（edit）も、幅や寄せ方を変えたとき・列を並べ替えたとき残る"""
    wd = ed.sel_widget()
    wd["columns"] = ["コード", {"title": "名前", "edit": True}, {"title": "値段", "edit": ["a"]}]
    ed.update_props()
    ed.col_vars[0][1].set("2")
    ed.apply_props()
    assert [c.edit for c in core.table_columns(wd)] == [False, True, ["a"]]
    ed.vars["text"].set("値段,名前")
    ed.apply_props()
    assert [c.edit for c in core.table_columns(wd)] == [["a"], True]


def test_editor_keeps_titles_with_commas(ed):
    """JSON に書いた「a,b」のような見出しは、文字を変えなければそのまま（幅だけ変えられる）"""
    wd = ed.sel_widget()
    core.set_table_columns(wd, [("a,b", None, "left"), ("c", 2, "right")])
    ed.update_props()
    assert ed.vars["text"].get() == "a,b,c"
    ed.col_vars[0][1].set("3")
    ed.apply_props()
    assert core.table_columns(wd) == [C("a,b", 3, "left"), C("c", 2, "right")]


def test_editor_sets_align_and_keeps_it_when_columns_change(ed):
    ed.col_vars[2][2].set("右")
    ed.col_vars[1][2].set("中央")
    ed.apply_props()
    wd = ed.sel_widget()
    assert wd["columns"] == [
        "コード",
        {"title": "名前", "align": "center"},
        {"title": "値段", "align": "right"},
    ]
    assert aligns(ed) == ["左", "中央", "右"]
    ed.vars["text"].set("値段,備考")
    ed.apply_props()
    assert core.table_columns(wd) == [C("値段", None, "right"), C("備考", None, "left")]
    ed.col_vars[0][2].set("左")
    ed.apply_props()
    assert "columns" not in wd  # 幅も寄せ方も決めていなければ、文字だけの形に戻る
