"""hougan.editor.model のテスト（編集の決まりごと。画面は使わない）"""

import json

import pytest

from hougan import core
from hougan.editor import model


def doc_with(*widgets, cols=10, rows=8):
    doc = core.new_doc()
    doc["panel"].update(cols=cols, rows=rows)
    for type_, x, y, w, h in widgets:
        doc["panel"]["widgets"].append(core.make_widget(doc, type_, x, y, w, h))
    return doc


def test_history_undo_redo_and_new_change_clears_redo():
    h = model.History()
    a, b = {"v": 1}, {"v": 2}
    h.push(a)  # a → b に変える直前
    assert h.undo(b) == a
    assert h.redo(a) == b
    assert h.undo(b) == a
    h.push(a)  # 新しい変更をすると、やり直しの履歴は消える
    assert h.redo(a) is None
    assert model.History().undo(a) is None


def test_history_keeps_last_entries_only():
    h = model.History()
    for i in range(model.UNDO_LIMIT + 5):
        h.push({"v": i})
    assert len(h.undo_stack) == model.UNDO_LIMIT
    assert h.undo({"v": -1}) == {"v": model.UNDO_LIMIT + 4}


def test_resolve_follows_stack_and_drops_missing_levels():
    doc = doc_with(("tabs", 0, 0, 6, 5))
    tabs = doc["panel"]["widgets"][0]
    panel, stack, crumbs = model.resolve(doc, [(tabs["id"], 99), ("gone", 0)])
    assert panel is tabs["tabs"][-1]["panel"]
    assert stack == [(tabs["id"], len(tabs["tabs"]) - 1)]
    assert crumbs == ["画面", f"{tabs['id']}[タブ{len(tabs['tabs'])}]"]
    assert model.resolve(doc, [("gone", 0)])[0] is doc["panel"]


def test_hit_returns_widget_under_cell():
    doc = doc_with(("button", 1, 1, 3, 1))
    p = doc["panel"]
    assert model.hit(p, 2, 1) is p["widgets"][0]
    assert model.hit(p, 0, 0) is None


def test_ghost_for_new_move_and_resize():
    doc = doc_with(("button", 0, 0, 3, 1), ("label", 5, 0, 3, 1))
    p = doc["panel"]
    mw, mh = core.min_size("button")
    assert model.ghost(p, {"mode": "new", "x0": 2, "y0": 3}, 2, 3, "button") == (
        2, 3, mw, mh, True,
    )  # fmt: skip
    move = {"mode": "move", "id": p["widgets"][0]["id"], "ox": 0, "oy": 0}
    assert model.ghost(p, move, 4, 0)[4] is False  # label と重なる
    assert model.ghost(p, move, 99, 99)[:2] == (10 - 3, 8 - 1)  # パネルの中に収める
    resize = {"mode": "resize", "id": p["widgets"][0]["id"]}
    assert model.ghost(p, resize, 3, 2)[:4] == (0, 0, 4, 3)
    assert model.ghost(p, {"mode": "move", "id": "gone", "ox": 0, "oy": 0}, 0, 0) is None


@pytest.mark.parametrize(
    "new_id, x, w, expected",
    [
        ("ok_id", 0, 3, None),
        ("1bad", 0, 3, "英数字"),
        ("label1", 0, 3, "他の部品"),
        ("ok_id", 0, 0, "最小サイズ"),
        ("ok_id", 4, 3, "重なって"),
    ],
)
def test_props_problem(new_id, x, w, expected):
    doc = doc_with(("button", 0, 0, 3, 1), ("label", 5, 0, 3, 1))
    p = doc["panel"]
    problem = model.props_problem(doc, p, p["widgets"][0], new_id, x, 0, w, 1)
    assert problem is None if expected is None else expected in problem


def test_size_and_grow_problems():
    p = doc_with(("button", 4, 3, 3, 1))["panel"]
    assert model.size_problem(p, 7, 4) is None
    assert "最低 7×4" in model.size_problem(p, 6, 4)
    assert "200マス" in model.size_problem(p, 201, 4)
    assert model.grow_problem([0, 9], [7], 10, 8) is None
    assert "0〜9" in model.grow_problem([10], [], 10, 8)


def test_stub_problem():
    assert model.stub_problem({"type": "button"}) is None
    assert "動作がありません" in model.stub_problem({"type": "label"})


@pytest.mark.parametrize("text, expected", [("2", 1), ("0", 0), ("99", 2), ("x", 0)])
def test_tab_index(text, expected):
    assert model.tab_index(text, 3) == expected


def test_next_zoom():
    assert model.next_zoom(1.0, 1) == 1.25
    assert model.next_zoom(1.1, -1) == 1.0  # 段階の間からは、近い段階へ
    assert model.next_zoom(model.ZOOMS[-1], 1) == model.ZOOMS[-1]
    assert model.next_zoom(model.ZOOMS[0], -1) == model.ZOOMS[0]


def test_font_size():
    assert model.font_size(9, 2.0, 1.0) == 18  # ポイント指定
    assert model.font_size(9, 1.5, 1.5) == 9  # 自動の倍率では Tk の拡大のまま
    assert model.font_size(-12, 2.0, 1.0) == -24  # ピクセル指定
    assert model.font_size(9, 0.01, 1.0) == 9  # 0 にはしない


def test_grow_message():
    assert "右へ動きます" in model.grow_message("cols", 3, True)
    assert model.grow_message("rows", 2, False) == "行 2 は伸びない設定に戻しました"


# --- 複数選択・まとめて動かす ------------------------------------------------


def test_in_band_selects_widgets_touching_range():
    p = doc_with(("button", 0, 0, 3, 1), ("label", 5, 2, 3, 1), ("label", 0, 6, 3, 1))["panel"]
    assert model.in_band(p, 2, 0, 5, 2) == ["button1", "label1"]  # 端にかかるだけでもよい
    assert model.in_band(p, 5, 2, 2, 0) == ["button1", "label1"]  # 向きは問わない
    assert model.in_band(p, 3, 4, 9, 5) == []


def test_move_group_keeps_inside_and_checks_others():
    p = doc_with(("button", 0, 0, 3, 1), ("label", 0, 1, 3, 1), ("label", 6, 0, 3, 1))["panel"]
    ids = ["button1", "label1"]
    rects, delta, ok = model.move_group(p, ids, 2, 3)
    assert rects == [(2, 3, 3, 1), (2, 4, 3, 1)] and delta == (2, 3) and ok
    assert model.move_group(p, ids, -5, 99)[1] == (0, 8 - 2)  # パネルからはみ出さない
    assert model.move_group(p, ids, 4, 0)[2] is False  # label2 と重なる
    assert model.move_group(p, ["button1"], 0, 1)[2] is False  # 選んでいない label1 と重なる
    assert model.move_group(p, [], 1, 1) == ([], (0, 0), False)


# --- コピーと貼り付け --------------------------------------------------------


def test_paste_to_same_place_when_free_and_keeps_free_ids():
    doc = doc_with(("button", 2, 3, 3, 1))
    p = doc["panel"]
    clip = model.copy_widgets(p, ["button1"])
    p["widgets"].clear()  # 切り取った
    (new,) = model.paste_widgets(doc, p, clip)
    assert (new["id"], new["x"], new["y"]) == ("button1", 2, 3)  # id も位置もそのまま


def test_paste_copy_finds_room_keeping_layout_and_renames():
    doc = doc_with(("button", 0, 0, 3, 1), ("label", 0, 1, 3, 1))
    p = doc["panel"]
    new = model.paste_widgets(doc, p, model.copy_widgets(p, ["button1", "label1"]))
    assert [(w["id"], w["x"], w["y"]) for w in new] == [("button2", 3, 0), ("label2", 3, 1)]
    assert len(p["widgets"]) == 4


def test_paste_renames_children_of_panel():
    doc = doc_with(("panel", 0, 0, 4, 3))
    p = doc["panel"]
    inner = p["widgets"][0]["panel"]
    inner["widgets"].append(core.make_widget(doc, "button", 0, 0, 3, 1))
    (new,) = model.paste_widgets(doc, p, model.copy_widgets(p, ["panel1"]))
    assert new["id"] == "panel2"
    assert [w["id"] for w in new["panel"]["widgets"]] == ["button2"]
    assert inner["widgets"][0]["id"] == "button1"  # 元はそのまま
    assert core.validate(doc) == []


def test_paste_without_room_changes_nothing():
    doc = doc_with(("button", 0, 0, 3, 1), cols=3, rows=1)
    p = doc["panel"]
    before = json.dumps(doc)
    assert model.paste_widgets(doc, p, model.copy_widgets(p, ["button1"])) is None
    assert json.dumps(doc) == before
