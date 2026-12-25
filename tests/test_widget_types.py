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
OLD_NO_VALUE_TYPES = ("panel", "tabs", "canvas")
OLD_INPUT_TYPES = {
    "entry", "text", "checkbox", "combobox", "listbox", "table", "tree", "radio", "spinbox",
    "scale",
}  # fmt: skip
OLD_SHOW_TEXT = {"label", "button", "checkbox", "image", "panel"}
OLD_COLORS = {
    "label": "#f4f4f4", "button": "#cfe3ff", "entry": "#ffffff", "display": "#fff6c8",
    "checkbox": "#e8f5e1", "combobox": "#e9ddff", "listbox": "#ffe3d1", "table": "#ffd9c2",
    "tree": "#f5dcc0", "text": "#ffffff", "progress": "#cdeeea", "radio": "#e8f5e1",
    "spinbox": "#ffffff", "scale": "#cdeeea", "panel": "#dddddd", "tabs": "#d9d4c7",
    "image": "#e6f0f8", "canvas": "#fdfdf6", "custom": "#e4f2d0",
}  # fmt: skip


def test_core_tables_are_the_same_as_before():
    assert dict(core.WIDGET_TYPES) == OLD_WIDGET_TYPES
    assert list(core.WIDGET_TYPES) == list(OLD_WIDGET_TYPES)  # 並びも同じ
    assert list(core.ORDER) == list(OLD_WIDGET_TYPES)
    assert dict(core.EVENTS) == OLD_EVENTS and list(core.EVENTS) == list(OLD_EVENTS)
    assert dict(core.EXTRA_EVENTS) == OLD_EXTRA_EVENTS
    assert list(core.EXTRA_EVENTS) == list(OLD_EXTRA_EVENTS)
    assert set(core.GROW_TALL) == OLD_GROW_TALL
    assert tuple(core.ALIGN_TYPES) == OLD_ALIGN_TYPES
    from hougan import errors
    from hougan.editor import grid
    from hougan.ui import INPUT_TYPES

    assert tuple(errors.NO_VALUE_TYPES) == OLD_NO_VALUE_TYPES
    assert set(INPUT_TYPES) == OLD_INPUT_TYPES
    assert set(grid.SHOW_TEXT) == OLD_SHOW_TEXT and dict(grid.COLORS) == OLD_COLORS


def test_builtin_functions_can_be_read():
    """組み込みの部品の作る関数・値の読み書きの関数は、どれも読める（値を持たない部品は無い）"""
    for t in core.WIDGET_TYPES:
        assert callable(widget_types.func(t, "build")), t
        for field in ("get", "set"):
            fn = widget_types.func(t, field)
            assert callable(fn) if t not in OLD_NO_VALUE_TYPES + ("custom",) else fn is None, t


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
        (WidgetType("video", "動画", "試しの分類", (1, 1), build="video.make"), "モジュール:関数"),
        (WidgetType("video", "動画", "試しの分類", (1, 1), get="video:"), "モジュール:関数"),
        (WidgetType("video", "動画", "試しの分類", (1, 1), draw="video.draw"), "draw は"),
        (WidgetType("video", "動画", "試しの分類", (1, 1), look_keys=("color",)), "見え方の項目"),
        (WidgetType("video", "動画", "試しの分類", (1, 1), color="red"), "#rrggbb"),
        (WidgetType("video", "動画", "試しの分類", (1, 1), overlap="上"), "overlap は"),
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


def test_app_type_is_built_and_valued(extra_type, make_root, tmp_path, monkeypatch):
    """アプリが宣言した部品の種類も、組み込みと同じに作られ、ui.get / ui.set が効き、
    エディタの方眼の色と、ui.values() に入るかも宣言から決まる"""
    from hougan import embed
    from hougan.editor import grid
    from hougan.ui import INPUT_TYPES

    (tmp_path / "hg_demo_counter.py").write_text(
        "import tkinter as tk\n\n\n"
        "def make(b):\n"
        "    w = tk.Button(b.parent, text=b.text, command=b.fire)\n"
        "    w.count = 0\n"
        "    return w\n\n\n"
        "def get(w, var):\n    return w.count\n\n\n"
        "def set(w, var, value):\n    w.count = int(value)\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    extra_type.append("demo.counter")
    widget_types.register(
        WidgetType("demo.counter", "数える", "試しの分類", (2, 1), "数える", event="押されたとき",
                   build="hg_demo_counter:make", get="hg_demo_counter:get",
                   set="hg_demo_counter:set", input=True, color="#123456")
    )  # fmt: skip
    assert grid.COLORS["demo.counter"] == "#123456" and "demo.counter" in INPUT_TYPES
    doc = core.new_doc(cols=4, rows=2)
    doc["panel"]["widgets"].append(
        {"id": "n", "type": "demo.counter", "text": "数える", "x": 0, "y": 0, "w": 2, "h": 1}
    )
    core.save(tmp_path / "c.json", doc)
    (tmp_path / "c_handlers.py").write_text(
        'def on_n(ui):\n    ui.set("n", ui.get("n") + 1)\n', encoding="utf-8"
    )
    root = make_root()
    root.withdraw()
    ui = embed.frame(root, str(tmp_path / "c.json"))
    try:
        ui.items["n"][1].invoke()
        ui.items["n"][1].invoke()
        assert ui.get("n") == 2 and ui.values()["n"] == 2
        ui.set("n", 10)
        assert ui.get("n") == 10
    finally:
        ui.close()


STAMP_PROPS = (
    widget_types.Prop("font", "choice", "明朝", "書体", choices=("明朝", "ゴシック")),
    widget_types.Prop("size", "int", 10, "文字の大きさ"),
    widget_types.Prop("bold", "bool", False),
    widget_types.Prop("color", "color", "#000000"),
    widget_types.Prop("logo", "file", ""),
    widget_types.Prop("note", "text", ""),
)


@pytest.fixture
def stamp(extra_type):
    extra_type.append("demo.stamp")
    widget_types.register(
        WidgetType("demo.stamp", "はんこ", "試しの分類", (2, 1), props=STAMP_PROPS)
    )
    return {"id": "s", "type": "demo.stamp", "text": "", "x": 0, "y": 0, "w": 2, "h": 1}


def test_props_have_defaults_and_are_checked(stamp):
    assert widget_types.prop_value(stamp, "font") == "明朝"  # 書いていなければ既定の値
    stamp["props"] = {"font": "ゴシック", "size": 12, "color": "#ff0000", "logo": "a.png"}
    assert widget_types.prop_value(stamp, "font") == "ゴシック"
    assert widget_types.prop_value(stamp, "bold") is False
    with pytest.raises(KeyError):
        widget_types.prop_value(stamp, "nothing")
    assert widget_types.props_problems(stamp) == []
    stamp["props"] = {"font": "楷書", "size": "12", "bold": 1, "color": "red", "width": 3}
    assert widget_types.props_problems(stamp) == [
        "'s': font は 明朝・ゴシック のどれかで書いてください: '楷書'",
        "'s': size は整数で書いてください: '12'",
        "'s': bold は true / false で書いてください: 1",
        "'s': color は \"#rrggbb\" の色で書いてください: 'red'",
        "'s': 設定の項目 width はありません（あるのは font・size・bold・color・logo・note）",
    ]
    stamp["props"] = ["font"]
    assert widget_types.props_problems(stamp) == [
        '\'s\': "props" は {"名前": 値} の形で書いてください'
    ]


def test_props_on_a_type_without_props():
    wd = {"id": "b", "type": "button", "props": {"font": "明朝"}}
    assert '設定の項目（"props"）がありません' in widget_types.props_problems(wd)[0]
    assert widget_types.props_problems({"id": "b", "type": "button"}) == []


@pytest.mark.parametrize(
    ("props", "message"),
    [
        ((widget_types.Prop("Font", "text", ""),), "名前に使えません"),
        ((widget_types.Prop("font", "number", 0),), "種類がありません"),
        ((widget_types.Prop("font", "choice", "a"),), "選択肢がありません"),
        ((widget_types.Prop("size", "int", "10"),), "既定の値が使えません"),
        ((widget_types.Prop("a", "text", ""), widget_types.Prop("a", "int", 0)), "2 つあります"),
    ],
)
def test_bad_props_are_refused(props, message):
    with pytest.raises(ValueError, match=message):
        widget_types.register(WidgetType("demo.bad", "だめ", "試しの分類", (1, 1), props=props))
    assert "demo.bad" not in core.WIDGET_TYPES


def test_props_and_app_values_are_kept_and_validated(stamp, tmp_path):
    doc = core.new_doc(cols=4, rows=2)
    stamp["props"] = {"font": "ゴシック"}
    doc["panel"]["widgets"].append(stamp)
    doc["app"] = {"report": {"paper": "A4", "margin": [10, 10]}}
    core.save(tmp_path / "r.json", doc)
    back = core.load(str(tmp_path / "r.json"))  # 保存して読んでも消えない
    assert back["app"] == doc["app"] and back["panel"]["widgets"][0]["props"] == {
        "font": "ゴシック"
    }
    assert core.validate(back) == []
    back["panel"]["widgets"][0]["props"]["size"] = "大"
    back["app"] = {"Report": {}, "ok": [1]}
    assert core.validate(back) == [
        "'s': size は整数で書いてください: '大'",
        "\"app\" のアプリ名に使えません（英小文字・数字・_）: 'Report'",
        '"app" の ok は {...} の形で書いてください',
    ]
    back["app"] = "report"
    assert core.validate(back)[1] == '"app" は {"アプリ名": {...}} の形で書いてください'
