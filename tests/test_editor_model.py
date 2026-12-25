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


def test_next_zoom():
    assert model.next_zoom(1.0, 1) == 1.25
    assert model.next_zoom(1.1, -1) == 1.0  # 段階の間からは、近い段階へ
    assert model.next_zoom(model.ZOOMS[-1], 1) == model.ZOOMS[-1]
    assert model.next_zoom(model.ZOOMS[0], -1) == model.ZOOMS[0]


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


# --- 整列 ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("how", "button", "label"),
    [
        ("left", (2, 0, 2, 1), (2, 2, 3, 1)),
        ("right", (6, 0, 2, 1), (5, 2, 3, 1)),
        ("hcenter", (4, 0, 2, 1), (3, 2, 3, 1)),  # 全体 2〜8 の中央
        ("top", (2, 0, 2, 1), (5, 0, 3, 1)),
        ("bottom", (2, 2, 2, 1), (5, 2, 3, 1)),
        ("vcenter", (2, 1, 2, 1), (5, 1, 3, 1)),
        ("width", (2, 0, 2, 1), (5, 2, 2, 1)),  # 最初に選んだ button1 の幅
        ("height", (2, 0, 2, 1), (5, 2, 3, 1)),
    ],
)
def test_align(how, button, label):
    p = doc_with(("button", 2, 0, 2, 1), ("label", 5, 2, 3, 1))["panel"]
    rects, problem = model.align(p, ["button1", "label1"], how)
    assert problem is None
    assert rects == {"button1": button, "label1": label}
    assert (p["widgets"][0]["x"], p["widgets"][1]["x"]) == (2, 5)  # 計算だけで、部品は変えない


def test_align_size_follows_first_selected():
    p = doc_with(("button", 2, 0, 2, 1), ("label", 5, 2, 3, 1))["panel"]
    rects, _ = model.align(p, ["label1", "button1"], "width")
    assert rects["button1"] == (2, 0, 3, 1)


@pytest.mark.parametrize(
    ("xs", "expected"),
    [
        ((0, 3, 8), [0, 4, 8]),  # すき間 2 ずつ
        ((0, 1, 7), [0, 4, 7]),  # すき間 3 を 2 と 1 に分ける（前から 1 マス多く）
    ],
)
def test_align_hspace_keeps_both_ends(xs, expected):
    p = doc_with(*[("button", x, y * 2, 2, 1) for y, x in enumerate(xs)])["panel"]
    rects, problem = model.align(p, ["button3", "button1", "button2"], "hspace")
    assert problem is None
    assert [rects[f"button{i}"][0] for i in (1, 2, 3)] == expected


def test_align_vspace():
    p = doc_with(("label", 0, 0, 1, 1), ("label", 2, 1, 1, 1), ("label", 4, 7, 1, 1))["panel"]
    rects, _ = model.align(p, ["label1", "label2", "label3"], "vspace")
    assert [rects[f"label{i}"][1] for i in (1, 2, 3)] == [0, 4, 7]


def test_align_problems():
    p = doc_with(("button", 0, 0, 2, 1), ("label", 5, 3, 1, 1), ("label", 5, 0, 1, 1))["panel"]
    assert "2 個以上" in model.align(p, ["button1"], "left")[1]
    assert "3 個以上" in model.align(p, ["button1", "label1"], "hspace")[1]
    # 選んでいない label2 と重なる
    assert model.align(p, ["button1", "label1"], "top") == (
        {},
        "そろえると、範囲からはみ出すか、ほかの部品と重なります",
    )
    # 選んだ部品どうしが重なる
    p = doc_with(("button", 0, 0, 2, 1), ("button", 1, 2, 2, 1))["panel"]
    assert model.align(p, ["button1", "button2"], "top")[0] == {}
    # 最小サイズより小さくなる
    p = doc_with(("label", 0, 0, 1, 1), ("listbox", 3, 0, 3, 3))["panel"]
    assert "listbox1 は 3×3" in model.align(p, ["label1", "listbox1"], "height")[1]
    # 横に重なり合っていて、等間隔にできない
    p = doc_with(("button", 0, 0, 2, 1), ("button", 1, 2, 2, 1), ("button", 2, 4, 2, 1))["panel"]
    assert "重なり合って" in model.align(p, ["button1", "button2", "button3"], "hspace")[1]


# --- Tab キーで移る順番 ------------------------------------------------------


def tab_doc():
    # 置いた順: button1, label1（Tab で止まらない）, entry1, button2, entry2
    return doc_with(
        ("button", 0, 2, 2, 1),
        ("label", 0, 0, 2, 1),
        ("entry", 3, 0, 3, 1),
        ("button", 7, 0, 2, 1),
        ("entry", 0, 4, 3, 1),
    )["panel"]


def ids_of(widgets):
    return [wd["id"] for wd in widgets]


def test_tab_numbers_skip_widgets_without_focus():
    p = tab_doc()
    assert model.tab_numbers(p) == {"button1": 1, "entry1": 2, "button2": 3, "entry2": 4}


@pytest.mark.parametrize(
    ("ids", "how", "expected"),
    [
        (["entry2"], "first", ["entry2", "label1", "button1", "entry1", "button2"]),
        (["button1"], "last", ["entry1", "label1", "button2", "entry2", "button1"]),
        (["button2"], "prev", ["button1", "label1", "button2", "entry1", "entry2"]),
        (["button1"], "next", ["entry1", "label1", "button1", "button2", "entry2"]),
        # まとめて動かすと、並びを保ったまま動く
        (["entry1", "button2"], "prev", ["entry1", "label1", "button2", "button1", "entry2"]),
        (["button1", "entry1"], "next", ["button2", "label1", "button1", "entry1", "entry2"]),
        # 端ではそれ以上動かない
        (["button1"], "prev", ["button1", "label1", "entry1", "button2", "entry2"]),
        # 位置の順（上の行から、左から右へ）
        ([], "position", ["entry1", "label1", "button2", "button1", "entry2"]),
    ],
)
def test_reorder_tab(ids, how, expected):
    p = tab_doc()
    before = ids_of(p["widgets"])
    result = model.reorder_tab(p, ids, how)
    assert ids_of(result) == expected
    assert result[1]["id"] == "label1"  # Tab で止まらない部品は動かない
    assert ids_of(p["widgets"]) == before  # 元のパネルは変えない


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


# --- クリップボードの文字を部品として読む ----------------------------------------------
BUTTON = {"id": "ok", "type": "button", "text": "OK", "x": 1, "y": 2, "w": 2, "h": 1}


def test_widgets_from_text_reads_copied_widgets():
    doc = core.new_doc(cols=10, rows=6)
    box = core.make_widget(doc, "panel", 0, 0, 4, 3)
    box["panel"]["widgets"].append(dict(BUTTON, id="inner", x=0, y=0))  # 中のパネルの部品も
    right = dict(BUTTON, x=5)
    clip = model.copy_widgets({"widgets": [box, right]}, ["panel1", "ok"])
    assert json.loads(model.widgets_from_text(clip)) == json.loads(clip)  # このエディタのコピー
    # layout のサンプルでコピーした部品 1 つの辞書も読める（text が無ければ足す）
    one = {k: v for k, v in BUTTON.items() if k != "text"}
    assert json.loads(model.widgets_from_text(json.dumps(one))) == [dict(BUTTON, text="")]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "ただの文字",
        "[]",
        "[1, 2]",
        json.dumps(dict(BUTTON, type="rocket")),  # 無い種類
        json.dumps(dict(BUTTON, id="1st")),  # id に使えない
        json.dumps(dict(BUTTON, w="2")),
        json.dumps(dict(BUTTON, x=-1)),
        json.dumps(dict(BUTTON, w=True)),
        json.dumps(dict(BUTTON, w=1)),  # 最小の大きさより小さい
        json.dumps([BUTTON, dict(BUTTON, x=10)]),  # id が重なる
        json.dumps([BUTTON, dict(BUTTON, id="ok2", x=2)]),  # 部品が重なる
        json.dumps(dict(BUTTON, type="panel", panel="中身")),  # 中のパネルが壊れている
    ],
)
def test_widgets_from_text_rejects_what_is_not_a_widget(text):
    assert model.widgets_from_text(text) is None


# ---------------------------------------------------------------- 重なってよい部品
@pytest.fixture
def frame_type():
    """重なってよい部品の種類 demo.frame（帳票の枠のようなもの）"""
    from hougan import widget_types
    from hougan.widget_types import WidgetType

    widget_types.register(WidgetType("demo.frame", "枠", "試しの分類", (2, 2), overlap=True))
    yield
    widget_types.unregister("demo.frame")


def frame_doc():
    """枠（0,0 から 6×4）の中にラベル、外にボタン"""
    return doc_with(("demo.frame", 0, 0, 6, 4), ("label", 1, 1, 3, 1), ("button", 7, 0, 2, 1))


def test_overlap_widgets_may_overlap_others(frame_type):
    doc = frame_doc()
    assert core.validate(doc) == []
    p = doc["panel"]
    assert core.can_place(p, 1, 2, 3, 1, type_="label")  # 枠の中に置ける
    assert core.can_place(p, 6, 0, 2, 2, type_="demo.frame")  # 枠はボタンにも重ねられる
    assert not core.can_place(p, 2, 1, 3, 1, type_="label")  # 枠でない部品どうしは重なれない
    p["widgets"].append(core.make_widget(doc, "label", 2, 1, 3, 1))
    assert core.validate(doc)[-1] == "'label2' が他の部品と重なっています"


def test_hit_prefers_widgets_that_cannot_overlap(frame_type):
    p = frame_doc()["panel"]
    assert model.hit(p, 2, 1)["type"] == "label"  # 枠を後から置いても、中の部品を先に
    assert model.hit(p, 0, 3)["type"] == "demo.frame"  # 中で何も無いマスなら枠
    p["widgets"].reverse()
    assert model.hit(p, 2, 1)["type"] == "label"


def test_widgets_above_are_hit_first(frame_type):
    """overlap="above"（帳票の画像など）は、ほかの部品の上の層: クリックでも先に選ぶ"""
    from hougan import widget_types
    from hougan.widget_types import WidgetType

    widget_types.register(WidgetType("demo.seal", "印", "試しの分類", (1, 1), overlap="above"))
    try:
        p = frame_doc()["panel"]
        p["widgets"].insert(0, core.make_widget({"panel": p}, "demo.seal", 1, 1, 1, 1))
        assert [core.layer(t) for t in ("demo.frame", "label", "demo.seal", "无")] == [0, 1, 2, 1]
        assert core.can_overlap("demo.seal") and core.can_place(p, 1, 1, 1, 1, type_="demo.seal")
        assert model.hit(p, 1, 1)["type"] == "demo.seal"  # 先に置いていても、ラベル・枠より先
        assert model.hit(p, 2, 1)["type"] == "label"
    finally:
        widget_types.unregister("demo.seal")


def test_ghost_move_group_align_and_paste_with_overlap(frame_type):
    doc = frame_doc()
    p = doc["panel"]
    assert model.ghost(p, {"mode": "new", "x0": 1, "y0": 2}, 3, 2, "label")[4]  # 枠の中に新しく
    assert model.ghost(p, {"mode": "move", "id": "frame1", "ox": 0, "oy": 0}, 3, 0)[4]
    assert not model.ghost(p, {"mode": "move", "id": "label1", "ox": 0, "oy": 0}, 7, 0)[4]
    _, _, ok = model.move_group(p, ["label1"], 0, 1)
    assert ok  # 枠の中で動かせる
    _, _, ok = model.move_group(p, ["frame1"], 1, 0)
    assert ok  # 枠は、中の部品をそのままにして動かせる
    rects, problem = model.align(p, ["frame1", "button1"], "top")
    assert problem is None and rects["button1"][1] == 0
    pasted = model.paste_widgets(doc, p, model.copy_widgets(p, ["frame1"]))
    assert (pasted[0]["x"], pasted[0]["y"]) == (0, 0)  # 元の位置に重ねて貼れる
