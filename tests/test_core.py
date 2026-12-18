"""hougan.core（レイアウトデータの扱い）のテスト。画面は使わない。"""

import json
import subprocess
from pathlib import Path

import pytest

from hougan import core

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def widget(wid, x, y, w, h, t="button"):
    return {"id": wid, "type": t, "text": "", "x": x, "y": y, "w": w, "h": h}


def doc_with(*widgets, cols=10, rows=10):
    doc = core.new_doc(cols=cols, rows=rows)
    doc["panel"]["widgets"].extend(widgets)
    return doc


# --- 小さな関数 -----------------------------------------------------------


def test_min_size():
    assert core.min_size("button") == (2, 1)
    assert core.min_size("tabs") == (4, 4)


@pytest.mark.parametrize(
    ("text", "items"),
    [
        ("A,B,C", ["A", "B", "C"]),
        (" A , B ,", ["A", "B"]),  # 前後の空白と空の項目は除く
        ("", []),
    ],
)
def test_split_items(text, items):
    assert core.split_items(text) == items


def test_new_doc():
    doc = core.new_doc(title="t", cols=5, rows=4, cell=20)
    assert doc == {"title": "t", "cell": 20, "panel": {"cols": 5, "rows": 4, "widgets": []}}


# --- 部品を作る -----------------------------------------------------------


def test_make_widget_enforces_min_size_and_default_text():
    doc = core.new_doc()
    wd = core.make_widget(doc, "listbox", 1, 2, 1, 1)
    assert (wd["x"], wd["y"], wd["w"], wd["h"]) == (1, 2, 3, 3)
    assert wd["text"] == "A,B,C"


def test_unique_id_counts_nested_widgets():
    inner = widget("button1", 0, 0, 2, 1)
    panel = {**widget("panel1", 0, 0, 5, 5, t="panel"), "panel": core.new_panel(5, 5)}
    panel["panel"]["widgets"].append(inner)
    doc = doc_with(panel)
    assert core.unique_id(doc, "button") == "button2"


def test_make_widget_panel_has_child_panel_of_same_size():
    wd = core.make_widget(core.new_doc(), "panel", 0, 0, 6, 4)
    assert wd["panel"] == {"cols": 6, "rows": 4, "widgets": []}


def test_make_widget_tabs_creates_one_panel_per_title():
    wd = core.make_widget(core.new_doc(), "tabs", 0, 0, 8, 5)
    assert [t["title"] for t in wd["tabs"]] == ["タブ1", "タブ2"]
    assert wd["tabs"][0]["panel"] == {"cols": 8, "rows": 4, "widgets": []}  # 高さはタブ見出し分 -1


def test_fix_children_tabs_keeps_existing_panels_when_titles_change():
    wd = core.make_widget(core.new_doc(), "tabs", 0, 0, 8, 5)
    first = wd["tabs"][0]["panel"]
    first["widgets"].append(widget("b", 0, 0, 2, 1))

    wd["text"] = "一覧,詳細,設定"
    core.fix_children(wd)

    assert [t["title"] for t in wd["tabs"]] == ["一覧", "詳細", "設定"]
    assert wd["tabs"][0]["panel"] is first  # 1枚目の中身はそのまま
    assert wd["tabs"][2]["panel"]["widgets"] == []


def test_fix_children_tabs_fills_text_from_titles_when_empty():
    wd = core.make_widget(core.new_doc(), "tabs", 0, 0, 8, 5)
    wd["text"] = ""
    core.fix_children(wd)
    assert wd["text"] == "タブ1,タブ2"


# --- 配置の判定 -----------------------------------------------------------


@pytest.mark.parametrize(
    ("x", "y", "w", "h", "ok"),
    [
        (0, 0, 10, 10, True),  # ぴったり
        (8, 9, 2, 1, True),  # 右下の角
        (9, 0, 2, 1, False),  # 右にはみ出す
        (0, 10, 1, 1, False),  # 下にはみ出す
        (-1, 0, 1, 1, False),
    ],
)
def test_fits(x, y, w, h, ok):
    assert core.fits(core.new_panel(10, 10), x, y, w, h) is ok


@pytest.mark.parametrize(
    ("x", "y", "w", "h", "hit"),
    [
        (3, 3, 2, 2, True),  # 一部が重なる
        (4, 3, 1, 1, True),  # 内側
        (5, 2, 2, 2, False),  # 右に接するだけ
        (2, 4, 1, 1, False),  # 下に接するだけ
    ],
)
def test_overlaps(x, y, w, h, hit):
    panel = core.new_panel(10, 10)
    panel["widgets"].append(widget("a", 2, 2, 3, 2))
    assert core.overlaps(panel, x, y, w, h) is hit


def test_overlaps_ignores_given_widget():
    a = widget("a", 2, 2, 3, 2)
    panel = core.new_panel(10, 10)
    panel["widgets"].append(a)
    assert not core.overlaps(panel, 2, 2, 3, 2, ignore=a)
    assert core.can_place(panel, 3, 2, 3, 2, ignore=a)  # 自分自身を少し動かすのは OK


# --- validate -------------------------------------------------------------


def test_validate_ok():
    assert core.validate(doc_with(widget("a", 0, 0, 2, 1), widget("b", 2, 0, 2, 1))) == []


@pytest.mark.parametrize(
    ("widgets", "message"),
    [
        ([widget("a", 0, 0, 2, 1), widget("a", 3, 0, 2, 1)], "id 'a' が重複しています"),
        ([widget("a", 0, 0, 1, 1)], "'a' が最小サイズ 2x1 より小さいです"),
        ([widget("a", 9, 0, 2, 1)], "'a' がパネルの外に出ています"),
        ([widget("a", 0, 0, 2, 1), widget("b", 1, 0, 2, 1)], "'a' が他の部品と重なっています"),
    ],
)
def test_validate_reports_problem(widgets, message):
    assert message in core.validate(doc_with(*widgets))


def test_validate_checks_inside_nested_panels():
    panel = {**widget("p", 0, 0, 5, 5, t="panel"), "panel": core.new_panel(3, 3)}
    panel["panel"]["widgets"].append(widget("inner", 2, 0, 2, 1))  # 子パネル(3x3)からはみ出す
    assert core.validate(doc_with(panel)) == ["'inner' がパネルの外に出ています"]


# --- 読み書き -------------------------------------------------------------


def test_load_fills_defaults(tmp_path):
    path = tmp_path / "a.json"
    raw = {"panel": {"cols": 4, "rows": 4, "widgets": [{**widget("b", 0, 0, 2, 1)}]}}
    del raw["panel"]["widgets"][0]["text"]
    path.write_text(json.dumps(raw), encoding="utf-8")

    doc = core.load(path)

    assert doc["title"] == "無題"
    assert doc["cell"] == 32
    assert doc["panel"]["widgets"][0]["text"] == ""


def test_save_then_load_roundtrip_keeps_japanese(tmp_path):
    doc = doc_with(widget("a", 0, 0, 2, 1))
    doc["title"] = "日本語の画面"
    path = tmp_path / "out.json"

    core.save(path, doc)

    assert "日本語の画面" in path.read_text(encoding="utf-8")  # \uXXXX にしない
    assert core.load(path) == doc


def test_save_ends_with_newline(tmp_path):
    path = tmp_path / "out.json"
    core.save(path, doc_with(widget("a", 0, 0, 2, 1)))
    text = path.read_text(encoding="utf-8")
    assert text.endswith("}\n") and not text.endswith("\n\n")


def test_sample_json_is_valid():
    doc = core.load(EXAMPLES / "screens" / "windows" / "windows.json")
    assert core.validate(doc) == []


# --- handlers のひな形 ----------------------------------------------------


def test_handlers_path_prefers_layout_named_file(tmp_path):
    layout = tmp_path / "screen.json"
    assert core.handlers_path(layout) == str(tmp_path / "screen_handlers.py")  # どちらも無い

    (tmp_path / "handlers.py").write_text("", encoding="utf-8")
    assert core.handlers_path(layout) == str(tmp_path / "handlers.py")  # 共通の handlers.py

    (tmp_path / "screen_handlers.py").write_text("", encoding="utf-8")
    assert core.handlers_path(layout) == str(tmp_path / "screen_handlers.py")  # 専用が優先


def test_add_handler_stubs_creates_file_and_skips_non_event_widgets(tmp_path):
    path = tmp_path / "screen_handlers.py"
    widgets = [
        {**widget("ok", 0, 0, 2, 1), "text": "OK"},
        widget("name", 0, 1, 3, 1, t="entry"),
        {**widget("agree", 0, 2, 2, 1, t="checkbox"), "text": "同意する"},
        widget("title", 0, 3, 1, 1, t="label"),  # 操作の無い部品は対象外
    ]

    added, already = core.add_handler_stubs(path, widgets)

    assert (added, already) == (["on_ok", "on_name", "on_agree"], [])
    src = path.read_text(encoding="utf-8")
    assert src.startswith('"""screen.json 用の動作。')
    assert "# ボタン「OK」: 押されたときに呼ばれる" in src
    assert 'value = ui.get("name")' in src
    assert 'checked = ui.get("agree")' in src
    assert "on_title" not in src
    compile(src, str(path), "exec")  # Python として正しい


def test_add_handler_stubs_keeps_existing_code(tmp_path):
    path = tmp_path / "screen_handlers.py"
    path.write_text("def on_ok(ui):\n    ui.set('x', 1)  # 書いた中身\n", encoding="utf-8")

    added, already = core.add_handler_stubs(
        path, [widget("ok", 0, 0, 2, 1), widget("cancel", 2, 0, 2, 1)]
    )

    assert (added, already) == (["on_cancel"], ["on_ok"])
    src = path.read_text(encoding="utf-8")
    assert src.startswith("def on_ok(ui):\n    ui.set('x', 1)  # 書いた中身\n")
    assert src.count("def on_ok(") == 1
    compile(src, str(path), "exec")


def test_add_handler_stubs_does_not_create_file_when_nothing_to_add(tmp_path):
    path = tmp_path / "screen_handlers.py"
    assert core.add_handler_stubs(path, [widget("t", 0, 0, 1, 1, t="label")]) == ([], [])
    assert not path.exists()


# --- 部品の複製 -----------------------------------------------------------


@pytest.mark.parametrize(
    ("used", "wid", "expected"),
    [
        (set(), "greet", "greet2"),
        ({"greet2"}, "greet", "greet3"),
        ({"sb1", "sb2", "sb3"}, "sb1", "sb4"),  # 末尾の数字は付け直す
    ],
)
def test_copy_id(used, wid, expected):
    assert core.copy_id(used, wid) == expected


def test_find_place_prefers_right_then_below_then_first_free():
    panel = core.new_panel(6, 4)
    panel["widgets"].append(widget("a", 0, 0, 2, 1))
    near = (0, 0, 2, 1)
    assert core.find_place(panel, 2, 1, near=near) == (2, 0)  # 右

    panel["widgets"].append(widget("b", 2, 0, 4, 1))
    assert core.find_place(panel, 2, 1, near=near) == (0, 1)  # 右が埋まっていれば下

    panel["widgets"].append(widget("c", 0, 1, 6, 3))
    assert core.find_place(panel, 2, 1, near=near) is None  # 空きが無い


def test_duplicate_widget_places_copy_with_new_id():
    doc = doc_with({**widget("greet", 0, 0, 3, 1), "text": "あいさつ"})
    panel = doc["panel"]

    new = core.duplicate_widget(doc, panel, panel["widgets"][0])

    assert new == {**widget("greet2", 3, 0, 3, 1), "text": "あいさつ"}
    assert panel["widgets"][-1] is new
    assert core.validate(doc) == []


def test_duplicate_widget_renames_nested_widgets():
    doc = core.new_doc(cols=20, rows=10)
    tabs = core.make_widget(doc, "tabs", 0, 0, 6, 5)
    doc["panel"]["widgets"].append(tabs)
    tabs["tabs"][0]["panel"]["widgets"].append(widget("ok", 0, 0, 2, 1))

    new = core.duplicate_widget(doc, doc["panel"], tabs)

    assert new["id"] == "tabs2"
    assert new["tabs"][0]["panel"]["widgets"][0]["id"] == "ok2"
    assert tabs["tabs"][0]["panel"]["widgets"][0]["id"] == "ok"  # 元はそのまま（別のオブジェクト）
    assert core.validate(doc) == []


def test_duplicate_widget_without_space_changes_nothing():
    doc = doc_with(widget("a", 0, 0, 2, 2), cols=2, rows=2)
    before = json.dumps(doc)
    assert core.duplicate_widget(doc, doc["panel"], doc["panel"]["widgets"][0]) is None
    assert json.dumps(doc) == before


# --- id の変更を handlers に反映 ------------------------------------------

RENAME_SRC = """\
def on_greet(ui):
    name = ui.get("name")
    ui.set('result', name)
    data = {"name": 1}
    data.get("name")
    print("name")


def on_name(ui):  # Enter でも同じ
    on_greet(ui)


def on_name_changed(ui):
    ui.values("name", "result")
"""


def test_rename_id_in_source_renames_function_and_calls():
    new, n_func, n_call = core.rename_id_in_source(RENAME_SRC, "greet", "hello")
    assert (n_func, n_call) == (2, 0)
    assert "def on_hello(ui):" in new
    assert "    on_hello(ui)" in new  # 呼び出しも変わる


def test_rename_id_in_source_only_touches_ui_method_ids():
    new, n_func, n_call = core.rename_id_in_source(RENAME_SRC, "name", "user")
    assert (n_func, n_call) == (1, 2)
    assert "def on_user(ui):" in new
    assert 'ui.get("user")' in new
    assert 'ui.values("user", "result")' in new  # 最初の引数
    assert "def on_name_changed(ui):" in new  # 名前の一部が同じだけの関数はそのまま
    assert '{"name": 1}' in new  # 辞書のキー
    assert 'data.get("name")' in new  # ui 以外の get
    assert 'print("name")' in new  # ただの文字列


def test_rename_id_in_source_with_single_quotes():
    new, _, n_call = core.rename_id_in_source(RENAME_SRC, "result", "out")
    assert n_call == 1
    assert "ui.set('out', name)" in new


def test_defines_handler():
    assert core.defines_handler(RENAME_SRC, "greet")
    assert not core.defines_handler(RENAME_SRC, "result")
    assert not core.defines_handler(RENAME_SRC, "name_")


# --- 追加のイベント ---------------------------------------------------------


def test_split_handler_name():
    ids = ["name", "items", "a_change"]
    assert core.split_handler_name("on_name", ids) == ("name", None)
    assert core.split_handler_name("on_name_change", ids) == ("name", "change")
    assert core.split_handler_name("on_items_double", ids) == ("items", "double")
    assert core.split_handler_name("on_a_change", ids) == ("a_change", None)  # id そのものを優先
    assert core.split_handler_name("on_zzz", ids) == (None, None)
    assert core.split_handler_name("startup", ids) == (None, None)


def every_stub_widget():
    """ひな形を書くすべての種類の部品と、メニューの項目（文字の長いものも）"""
    long = "とても長いボタンの文字をここに書いてみる" * 3
    out = [
        {"id": f"w_{t}", "type": t, "text": long}
        for t in core.ORDER
        if t in core.EVENTS or t == "custom"
    ]
    out.append({"id": "a_very_long_identifier_" * 3, "type": "canvas", "text": ""})
    out.append({"type": "menuitem", "id": "show", "text": long, "check": True, "key": "Ctrl+S"})
    return out


def test_comment_lines_fit_and_break_at_phrases():
    text = (
        "（マウスの右ボタンが押されたとき（リスト・表・ツリーは、押した行・項目を選んでから）"
        "呼ぶなら on_name_right(ui) も書ける）"
    )
    lines = core.comment_lines(text).splitlines()
    assert lines == [
        "    # （マウスの右ボタンが押されたとき（リスト・表・ツリーは、",
        "    # 押した行・項目を選んでから）呼ぶなら on_name_right(ui) も書ける）",
    ]
    assert core.comment_lines("短い") == "    # 短い\n"
    long = core.comment_lines("x" * 100).splitlines()  # 切れ目の無い長い文は、文字の間で切る
    assert [len(x) for x in long] == [88, 24]


def test_stubs_fit_88_columns():
    for wd in every_stub_widget():
        stub = core.handler_stub(wd)
        compile(stub, "stub", "exec")
        for line in stub.splitlines()[1:]:  # def の行は id で長さが決まる
            assert core._text_width(line) <= 88, line


def test_stubs_pass_ruff(tmp_path):
    """ひな形が、リント（ruff の既定の決まり・88 桁）に引っかからない"""
    ruff = pytest.importorskip("ruff")
    path = tmp_path / "t_handlers.py"
    added, _ = core.add_handler_stubs(str(path), every_stub_widget())
    assert len(added) == len(every_stub_widget())
    done = subprocess.run(
        [ruff.find_ruff_bin(), "check", "--isolated", "--select", "E,F,W", str(path)],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout


def test_handler_stub_mentions_extra_events():
    stub = core.handler_stub({"id": "name", "type": "entry", "text": ""})
    assert "on_name_change(ui)" in stub
    stub = core.handler_stub({"id": "vol", "type": "scale", "text": "0,10"})
    assert "_change" not in stub and "動かしたとき" in stub


def test_rename_id_in_source_renames_extra_event_handlers():
    src = "def on_name_change(ui):\n    pass\n\n\ndef on_name_changed(ui):\n    pass\n"
    new, n_func, _ = core.rename_id_in_source(src, "name", "user")
    assert n_func == 1
    assert "def on_user_change(ui):" in new and "def on_name_changed(ui):" in new


# --- 伸びる列・行 ---------------------------------------------------------


def test_grow_list_drops_out_of_range_duplicates_and_non_int():
    panel = {**core.new_panel(5, 3), "grow_cols": [4, 1, 1, 9, -1, "2", True]}
    assert core.grow_list(panel, "cols") == [1, 4]
    assert core.grow_list(panel, "rows") == []
    assert core.can_grow(panel) == (True, False)


def test_set_and_toggle_grow_remove_key_when_empty():
    panel = core.new_panel(5, 3)
    assert core.toggle_grow(panel, "rows", 2) is True
    assert panel["grow_rows"] == [2]
    assert core.toggle_grow(panel, "rows", 2) is False
    assert "grow_rows" not in panel  # 空ならキーごと消す（今までどおりの JSON）
    core.set_grow(panel, "cols", [3, 0, 3, 7])
    assert panel["grow_cols"] == [0, 3]


def test_trim_grow_after_shrinking():
    panel = {**core.new_panel(5, 5), "grow_cols": [1, 4], "grow_rows": [4]}
    panel.update(cols=3, rows=3)
    assert core.trim_grow(panel) is True
    assert panel["grow_cols"] == [1] and "grow_rows" not in panel
    assert core.trim_grow(panel) is False


def test_parse_grow():
    assert core.parse_grow(" 3, 10 ,") == [3, 10]
    assert core.parse_grow("") == []
    with pytest.raises(ValueError):
        core.parse_grow("a")


def test_track_edges_without_extra_is_plain_grid():
    assert core.track_edges(3, 10, [1], 0) == [0, 10, 20, 30]
    assert core.track_edges(3, 10, [1], -5) == [0, 10, 20, 30]  # 設計より小さくはしない
    assert core.track_edges(3, 10, [], 50) == [0, 10, 20, 30]  # 伸びる列が無ければ伸びない


def test_track_edges_spreads_extra_and_rest_goes_to_last():
    assert core.track_edges(4, 10, [1, 3], 11) == [0, 10, 25, 35, 51]


def test_widget_rect_stretches_spanning_and_shifts_following():
    xs = core.track_edges(6, 10, [2], 30)  # 列2が 40px になる
    ys = core.track_edges(4, 10, [1], 20)  # 行1が 30px になる
    assert core.widget_rect(widget("left", 0, 0, 2, 1), xs, ys, 10) == (0, 0, 20, 10)
    assert core.widget_rect(widget("over", 1, 0, 3, 1), xs, ys, 10) == (10, 0, 60, 10)
    assert core.widget_rect(widget("right", 4, 3, 2, 1), xs, ys, 10) == (70, 50, 20, 10)
    tall = widget("list", 0, 0, 6, 3, t="listbox")
    assert core.widget_rect(tall, xs, ys, 10) == (0, 0, 90, 50)
    # 縦に伸びない部品は、伸びる行をまたいでも元の高さのまま
    assert core.widget_rect(widget("b", 0, 0, 2, 3), xs, ys, 10) == (0, 0, 20, 30)


@pytest.mark.parametrize(
    ("t", "tall"),
    [
        # 中身を広げられる部品は、縦にも伸びる
        *[
            (t, True)
            for t in ("listbox", "table", "text", "panel", "tabs", "image", "canvas", "custom")
        ],
        # 1 行で使う部品は、伸びる行をまたいでも元の高さのまま
        *[(t, False) for t in ("button", "entry", "label", "display", "combobox", "spinbox")],
    ],
)
def test_which_widgets_grow_tall(t, tall):
    ys = core.track_edges(4, 10, [1], 20)  # 行1が 30px になる
    xs = core.track_edges(6, 10, [], 0)
    height = core.widget_rect(widget("w", 0, 0, 3, 3, t=t), xs, ys, 10)[3]
    assert height == (50 if tall else 30)


def test_validate_reports_bad_grow():
    doc = doc_with(cols=4, rows=4)
    doc["panel"]["grow_cols"] = [1, 4]
    doc["panel"]["grow_rows"] = [2, 2]
    errs = core.validate(doc)
    assert any(e.startswith("grow_cols [1, 4]") and "0〜3" in e for e in errs)
    assert any(e.startswith("grow_rows [2, 2]") for e in errs)
    doc["panel"].update(grow_cols=[1], grow_rows=[2])
    assert core.validate(doc) == []


# --- 画面の倍率（DPI） ----------------------------------------------------


def test_auto_scale_never_shrinks():
    assert core.auto_scale(96) == 1.0
    assert core.auto_scale(144) == 1.5
    assert core.auto_scale(72) == 1.0  # macOS は 72dpi と報告するが縮めない


@pytest.mark.parametrize(
    ("text", "scale"), [("1.5", 1.5), (" 2 ", 2.0), ("auto", None), ("", None), (None, None)]
)
def test_parse_scale(text, scale):
    assert core.parse_scale(text) == scale


@pytest.mark.parametrize("text", ["0", "-1", "11", "x", "nan"])
def test_parse_scale_rejects(text):
    with pytest.raises(ValueError):
        core.parse_scale(text)


def test_scaled_cell_rounds_and_fits_screen():
    assert core.scaled_cell(32, 1.25) == 40
    assert core.scaled_cell(32, 1.5, fit=41.9) == 41  # 画面に収まる大きさまで
    assert core.scaled_cell(32, 1.5, fit=20) == 32  # ただし設計より小さくはしない
    assert core.scaled_cell(32, 0.5) == 16  # 決め打ちなら縮めることもできる


def test_fit_cell_uses_tighter_side():
    panel = core.new_panel(20, 10)
    assert core.fit_cell(panel, 2000, 500) == 500 * core.FIT_RATIO / 10


def test_table_widget_and_handler_stub():
    wd = core.make_widget(core.new_doc(), "table", 0, 0, 1, 1)
    assert (wd["w"], wd["h"], wd["text"]) == (4, 3, "列1,列2,列3")
    stub = core.handler_stub(wd)
    assert "行が選ばれたとき" in stub and "on_table1_double" in stub
    assert 'row = ui.get("table1")' in stub


def test_every_widget_type_can_be_made():
    """エディタで置ける部品の種類は、どれも実行のときに作れる（作る関数の表に漏れが無い）"""
    from hougan import widgets

    assert set(widgets.build._MAKERS) == set(core.WIDGET_TYPES)


def test_validate_align():
    lbl = widget("a", 0, 0, 2, 1)
    lbl["type"] = "label"
    lbl["align"] = "right"
    assert core.validate(doc_with(lbl)) == []
    lbl["align"] = "middle"
    assert "'a' の寄せ方 'middle' は" in core.validate(doc_with(lbl))[0]
    btn = widget("b", 0, 0, 2, 1)
    btn["type"], btn["align"] = "button", "right"
    assert "ラベル・表示欄だけ" in core.validate(doc_with(btn))[0]
