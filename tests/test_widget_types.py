"""部品の種類の登録表（widget_types.py）のテスト"""

import pytest

from hougan import core, widget_types
from hougan.widget_types import EventKind, WidgetType

# 登録表に移す前の core の表（移しても同じになることを確かめる）
OLD_WIDGET_TYPES = {
    "label": ("ラベル", 1, 1, "ラベル"),
    "button": ("ボタン", 2, 1, "ボタン"),
    "entry": ("入力欄", 3, 1, ""),
    "display": ("表示欄", 3, 1, ""),
    "checkbox": ("チェック", 2, 1, "チェック"),
    "combobox": ("選択肢", 3, 1, "A,B,C"),
    "listbox": ("リスト", 3, 3, "A,B,C"),
    "table": ("表", 4, 3, "列1,列2,列3"),
    "tree": ("ツリー", 3, 3, "フォルダ/ファイル"),
    "text": ("複数行入力", 4, 3, ""),
    "progress": ("進捗バー", 3, 1, ""),
    "radio": ("ラジオ", 3, 1, "A,B,C"),
    "spinbox": ("数値入力", 2, 1, "0,100"),
    "scale": ("スライダー", 3, 1, "0,100"),
    "panel": ("パネル", 3, 3, ""),
    "tabs": ("タブ", 4, 4, "タブ1,タブ2"),
    "image": ("画像", 1, 1, ""),
    "canvas": ("キャンバス", 3, 3, ""),
    "custom": ("自由枠", 2, 2, ""),
}
OLD_EVENTS = {
    "button": "押されたとき",
    "entry": "Enter キーが押されたとき",
    "checkbox": "チェックが切り替わったとき",
    "combobox": "項目が選ばれたとき",
    "listbox": "項目が選ばれたとき",
    "table": "行が選ばれたとき",
    "tree": "項目が選ばれたとき",
    "radio": "項目が選ばれたとき",
    "spinbox": "値が変わったとき（矢印・Enter キー）",
    "scale": "動かしたとき（動かしている間ずっと）",
    "image": "クリックされたとき",
    "canvas": "マウスの左ボタンが押されたとき",
}
OLD_EXTRA_EVENTS = {
    "change": (("entry", "text"), "文字が変わるたびに"),
    "double": (
        ("listbox", "table", "tree", "canvas"),
        "ダブルクリックされたとき（リスト・ツリーは項目、表は行）",
    ),
    "drag": (("canvas",), "ボタンを押したままマウスを動かしたとき"),
    "release": (("canvas",), "マウスのボタンを離したとき"),
    "right": (
        ("listbox", "table", "tree", "canvas"),
        "マウスの右ボタンが押されたとき（リスト・表・ツリーは、押した行・項目を選んでから）",
    ),
    "wheel": (("canvas",), "マウスのホイールが回されたとき"),
    "edit": (("table",), "セルが書き換えられたとき（どのセルかは ui.edited で読む）"),
    "open": (("tree",), "項目が開かれたとき（▷・ダブルクリック・→ キー）"),
    "move": (("canvas",), "ボタンを押さずにマウスを動かしたとき"),
}
OLD_GROW_TALL = {"listbox", "table", "tree", "text", "panel", "tabs", "image", "canvas", "custom"}
OLD_ALIGN_TYPES = ("label", "display")


def test_core_tables_are_the_same_as_before():
    assert dict(core.WIDGET_TYPES) == OLD_WIDGET_TYPES
    assert list(core.WIDGET_TYPES) == list(OLD_WIDGET_TYPES)  # 並びも同じ
    assert list(core.ORDER) == list(OLD_WIDGET_TYPES)
    assert dict(core.EVENTS) == OLD_EVENTS and list(core.EVENTS) == list(OLD_EVENTS)
    assert dict(core.EXTRA_EVENTS) == OLD_EXTRA_EVENTS
    assert list(core.EXTRA_EVENTS) == list(OLD_EXTRA_EVENTS)
    assert set(core.GROW_TALL) == OLD_GROW_TALL
    assert tuple(core.ALIGN_TYPES) == OLD_ALIGN_TYPES


def test_every_builtin_type_has_a_known_group():
    assert {t.group for t in widget_types.all_types()} <= set(widget_types.GROUPS)


@pytest.fixture
def extra_type():
    """テストで登録した種類は、終わったら外す"""
    names = []
    yield names
    for name in names:
        widget_types.unregister(name)


def test_registered_type_shows_up_in_core_tables(extra_type):
    widget_types.register_event(EventKind("change", "文字が変わるたびに"))  # 同じものは何もしない
    extra_type.append("demo.player")
    widget_types.register(
        WidgetType("demo.player", "試し", "試しの分類", (4, 3), event="押されたとき",
                   extra_events=("change",), tall=True)
    )  # fmt: skip
    assert core.WIDGET_TYPES["demo.player"] == ("試し", 4, 3, "")
    assert core.ORDER[-1] == "demo.player" and core.min_size("demo.player") == (4, 3)
    assert core.EVENTS["demo.player"] == "押されたとき"
    assert "demo.player" in core.EXTRA_EVENTS["change"][0] and "demo.player" in core.GROW_TALL
    widget_types.unregister("demo.player")
    assert "demo.player" not in core.WIDGET_TYPES


@pytest.mark.parametrize(
    ("wt", "message"),
    [
        (WidgetType("button", "二つ目", "操作", (1, 1)), "もう登録されています"),
        (WidgetType("Video", "動画", "試しの分類", (1, 1)), "名前に使えません"),
        (WidgetType("a.b.c", "動画", "試しの分類", (1, 1)), "名前に使えません"),
        (WidgetType("video", "動画", "試しの分類", (0, 1)), "1 以上の整数"),
        (WidgetType("video", "動画", "試しの分類", (1, 1), extra_events=("ended",)), "ended"),
    ],
)
def test_bad_declarations_are_refused(wt, message):
    with pytest.raises(ValueError, match=message):
        widget_types.register(wt)
    assert core.WIDGET_TYPES["button"][0] == "ボタン"  # 組み込みはそのまま


def test_event_with_other_text_is_refused():
    with pytest.raises(ValueError, match="別の説明"):
        widget_types.register_event(EventKind("change", "別の説明"))
    with pytest.raises(ValueError, match="名前に使えません"):
        widget_types.register_event(EventKind("Ended", "終わったとき"))
