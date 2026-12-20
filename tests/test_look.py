"""見え方（bg・fg・font_size・bold）のテスト: レイアウトの確かめ・付け方と引き継ぎ・ui.set_color"""

import json
import tkinter as tk
import tkinter.font as tkfont

import pytest

from hougan import core, look, screen, widget_types
from hougan.widget_types import WidgetType


def w(wid, type_, x, y, ww=3, h=1, text="", **more):
    return {"id": wid, "type": type_, "text": text, "x": x, "y": y, "w": ww, "h": h, **more}


def doc_with(*widgets, **top):
    doc = core.new_doc()
    doc["panel"]["widgets"] = list(widgets)
    doc.update(top)
    return doc


# ---------------------------------------------------------------- レイアウトの確かめ
def test_validate_accepts_look():
    doc = doc_with(
        w("a", "label", 0, 0, bg="#112233", fg="#FFFFFF", font_size=14, bold=True),
        w("b", "image", 0, 1, bg="#000000"),
        bg="#ffffff",
        fg="#000000",
        font_size=10,
        bold=False,
    )
    assert core.validate(doc) == []


@pytest.mark.parametrize(
    ("more", "problem"),
    [
        ({"bg": "red"}, "'a' の背景色（bg）は \"#rrggbb\" の形で書いてください: 'red'"),
        ({"fg": "#12345"}, "'a' の文字色（fg）は \"#rrggbb\" の形で書いてください: '#12345'"),
        ({"font_size": 5}, "'a' の文字の大きさ（font_size）は 6〜72 の整数で書いてください: 5"),
        (
            {"font_size": True},
            "'a' の文字の大きさ（font_size）は 6〜72 の整数で書いてください: True",
        ),
        ({"bold": 1}, "'a' の太字（bold）は true / false で書いてください: 1"),
    ],
)
def test_validate_rejects_bad_values(more, problem):
    assert core.validate(doc_with(w("a", "label", 0, 0, **more))) == [problem]


def test_validate_rejects_look_on_widgets_that_cannot_have_it():
    errs = core.validate(
        doc_with(w("c", "combobox", 0, 0, bg="#ffffff"), w("i", "image", 0, 1, fg="#000000"))
    )
    assert errs[0].startswith("'c' には背景色（bg）を書けません（書けるのは ラベル・ボタン・")
    assert "画像" in errs[0] and "選択肢" not in errs[0]
    assert errs[1].startswith("'i' には文字色（fg）を書けません")


def test_validate_checks_the_screen_look():
    assert core.validate(doc_with(bg="white", bold="yes")) == [
        "画面の背景色（bg）は \"#rrggbb\" の形で書いてください: 'white'",
        "画面の太字（bold）は true / false で書いてください: 'yes'",
    ]


def test_register_rejects_unknown_look_keys():
    with pytest.raises(ValueError, match="見え方の項目にありません: 'color'"):
        widget_types.register(
            WidgetType("demo.bad", "だめ", "その他", (1, 1), look_keys=("color",))
        )
    assert "demo.bad" not in core.WIDGET_TYPES


def test_inherit_and_pick():
    outer = {"bg": "#000000", "bold": True}
    assert look.inherit(outer, {"bg": "#ffffff", "fg": "#111111", "x": 1}) == {
        "bg": "#ffffff",
        "bold": True,
        "fg": "#111111",
    }
    assert look.inherit(outer, {"fg": "#111111"}, ("bg",)) == outer  # 書けない項目は重ねない
    assert look.pick(outer, ("bg",)) == {"bg": "#000000"}


# ---------------------------------------------------------------- 画面に付ける
@pytest.fixture
def opened(tmp_path, make_root):
    """レイアウトを書いて開く。開いた ui を返す関数"""
    make_root().destroy()
    made = []

    def open_(doc, name="main"):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        ui = screen.open_window(str(path))
        ui.root.withdraw()
        ui.root.update_idletasks()
        made.append(ui)
        return ui

    yield open_
    for ui in made:
        try:
            ui.root.destroy()
        except tk.TclError:
            pass


def opt(ui, wid, name):
    return str(ui.items[wid][1].cget(name))


def font(ui, wid):
    f = tkfont.Font(root=ui.root, font=ui.items[wid][1].cget("font")).actual()
    return f["size"], f["weight"]


def sample_doc():
    box = w("box", "panel", 0, 2, 8, 4, text="枠", bg="#ffeecc", fg="#000000")
    box["panel"] = {
        "cols": 8,
        "rows": 4,
        "widgets": [
            w("inner", "button", 0, 0, text="押す"),
            w("pick", "radio", 0, 1, 4, text="A,B", font_size=9),
        ],
    }
    tabs = w("tabs", "tabs", 8, 2, 8, 4, text="一,二")
    tabs["tabs"] = [
        {
            "title": "一",
            "panel": {"cols": 8, "rows": 3, "widgets": [w("in_tab", "label", 0, 0, text="中")]},
        },
        {"title": "二", "panel": {"cols": 8, "rows": 3, "widgets": []}},
    ]
    return doc_with(
        w("title", "label", 0, 0, text="見出し", fg="#ffcc00", bold=True),
        w("name", "entry", 3, 0),
        w("kind", "combobox", 6, 0, text="A,B"),
        box,
        tabs,
        bg="#203040",
        fg="#ffffff",
        font_size=12,
    )


def test_screen_and_panel_look_become_the_first_look_of_widgets(opened):
    ui = opened(sample_doc())
    assert opt(ui, "title", "background") == "#203040"  # 画面から
    assert opt(ui, "title", "foreground") == "#ffcc00"  # 部品に書いた色が勝つ
    assert font(ui, "title") == (12, "bold")
    assert (opt(ui, "name", "background"), opt(ui, "name", "insertbackground")) == (
        "#203040",
        "#ffffff",
    )
    assert opt(ui, "box", "background") == "#ffeecc"  # パネルの地と見出し
    assert opt(ui, "inner", "background") == "#ffeecc"  # パネルから
    assert opt(ui, "inner", "foreground") == "#000000"
    assert font(ui, "inner") == (12, "normal")  # 文字の大きさは画面から
    for button in ui.items["pick"][1].winfo_children():  # ラジオは中のボタンにも
        assert (str(button.cget("background")), button.cget("font").split()[-2]) == ("#ffeecc", "9")
    assert opt(ui, "in_tab", "background") == "#203040"  # タブの中は、タブの外側から
    page = ui.items["tabs"][1].winfo_children()[0]
    assert str(page.canvas.cget("background")) == "#203040"  # タブの中の地
    assert not hasattr(ui.items["kind"][1], "hougan_orig")  # 選択肢（ttk）には付けない


def test_layout_without_look_keeps_the_usual_look(opened, make_root):
    plain = make_root()
    usual = tk.Label(plain).cget("background")
    plain.destroy()
    ui = opened(doc_with(w("title", "label", 0, 0, text="見出し")))
    assert opt(ui, "title", "background") == usual
    assert not hasattr(ui.items["title"][1], "hougan_orig")  # 見え方を付けていない


def test_embedded_part_inherits_the_panel_look(opened, tmp_path):
    part = doc_with(w("in_part", "label", 0, 0, text="パーツ"), fg="#00ff00")
    (tmp_path / "part.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
    holder = w("holder", "panel", 0, 0, 6, 3, file="part.json", bg="#334455")
    ui = opened(doc_with(holder))
    inside = ui.part("holder")
    assert opt(inside, "in_part", "background") == "#334455"  # 埋め込む側のパネルから
    assert opt(inside, "in_part", "foreground") == "#00ff00"  # パーツの画面に書いた色が勝つ


def test_set_color_changes_and_restores(opened):
    ui = opened(sample_doc())
    ui.set_color("inner", bg="red")
    assert opt(ui, "inner", "background") == "red"
    assert opt(ui, "inner", "foreground") == "#000000"  # 省略した方は変えない
    ui.set_color("inner", bg="")
    assert opt(ui, "inner", "background") == "#ffeecc"  # レイアウトの（引き継いだ）色に戻す
    ui.set_color(["title", "name"], fg="#00ff00")
    assert opt(ui, "title", "foreground") == opt(ui, "name", "foreground") == "#00ff00"
    ui.set_color("box", bg="#000000")
    assert opt(ui, "box", "background") == "#000000"
    assert opt(ui, "inner", "background") == "#ffeecc"  # 中の部品は変わらない


def test_set_color_restores_the_original_color_without_layout_look(opened):
    ui = opened(doc_with(w("title", "label", 0, 0, text="見出し")))
    usual = opt(ui, "title", "background")
    ui.set_color("title", bg="#123456")
    ui.set_color("title", bg="")
    assert opt(ui, "title", "background") == usual


def test_set_color_problems(opened):
    ui = opened(sample_doc())
    with pytest.raises(TypeError, match="'kind' は背景色を変えられない部品です"):
        ui.set_color("kind", bg="red")
    with pytest.raises(ValueError, match="色として読めません: 'あか'"):
        ui.set_color("title", fg="あか")
    with pytest.raises(Exception, match="nothing"):
        ui.set_color("nothing", bg="red")


def test_set_font_changes_and_restores(opened):
    ui = opened(sample_doc())
    assert font(ui, "title") == (12, "bold")
    ui.set_font("title", size=20)
    assert font(ui, "title") == (20, "bold")  # 省略した太字は変えない
    ui.set_font("title", bold=False)
    assert font(ui, "title") == (20, "normal")  # False でも、レイアウトの太字に戻さない
    ui.set_font("title", size="", bold="")
    assert font(ui, "title") == (12, "bold")  # レイアウトの（引き継いだ）見え方に戻す
    ui.set_font(["inner", "name"], bold=True)
    assert font(ui, "inner") == font(ui, "name") == (12, "bold")
    ui.set_font("box", size=16)
    assert font(ui, "box") == (16, "normal")  # パネルの見出し
    assert font(ui, "inner") == (12, "bold")  # 中の部品は変わらない


def test_set_font_restores_the_original_font_without_layout_look(opened):
    ui = opened(doc_with(w("title", "label", 0, 0, text="見出し")))
    usual = ui.items["title"][1].cget("font")
    ui.set_font("title", size=30, bold=True)
    ui.set_font("title", size="", bold="")
    assert ui.items["title"][1].cget("font") == usual


@pytest.mark.parametrize(
    ("kwargs", "error", "message"),
    [
        ({"size": 5}, ValueError, "文字の大きさは 6〜72 の整数で書いてください: 5（ui.set_font）"),
        ({"size": "12"}, ValueError, "文字の大きさは 6〜72 の整数で書いてください: '12'"),
        ({"bold": 1}, ValueError, "太字は True / False で書いてください: 1（ui.set_font）"),
    ],
)
def test_set_font_problems(opened, kwargs, error, message):
    ui = opened(sample_doc())
    with pytest.raises(error, match=message.replace("(", r"\(").replace(")", r"\)")):
        ui.set_font("title", **kwargs)


def test_set_font_cannot_change_widgets_without_text_look(opened):
    ui = opened(
        doc_with(
            w("title", "label", 0, 0, text="見出し"),
            w("img", "image", 0, 1),
            w("kind", "combobox", 0, 2, text="A"),
        )
    )
    for wid, what in (("img", "文字の大きさ"), ("kind", "文字の大きさ")):
        with pytest.raises(
            TypeError, match=f"'{wid}' は{what}を変えられない部品です（ui.set_font）"
        ):
            ui.set_font(wid, size=12)
    with pytest.raises(TypeError, match="'img' は太字を変えられない部品です"):
        ui.set_font(["title", "img"], bold=True)
    assert font(ui, "title")[1] == "normal"  # 1 つでも変えられなければ、どれも変えない
