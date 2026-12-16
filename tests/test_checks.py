"""入力チェック（hougan.checks と ui.check）のテスト。
ダイアログはすべて差し替える。画面は withdraw したまま（ウィンドウを出さない）。"""

import shutil
import tkinter as tk
from pathlib import Path

import pytest

from hougan import checks, core, screen
from hougan import ui as ui_module
from hougan.editor import app as editor

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def wd(t, wid, x=0, y=0, w=3, h=1, text="", check=None):
    d = {"type": t, "id": wid, "x": x, "y": y, "w": w, "h": h, "text": text}
    if check is not None:
        d["check"] = check
    return d


# ---------------------------------------------------------------- 決まりの書き方
@pytest.mark.parametrize(
    ("widget", "message"),
    [
        (wd("button", "b", check={"required": True}), "付けられません"),
        (wd("entry", "e", check=["required"]), "辞書で"),
        (wd("entry", "e", check={"requird": True}), "'requird' は使えません"),
        (wd("combobox", "c", check={"max_len": 3}), "'max_len' は使えません"),
        (wd("entry", "e", check={"kind": "date"}), "種類 'date'"),
        (wd("entry", "e", check={"min": 1}), "種類が整数か数のときだけ"),
        (wd("entry", "e", check={"kind": "int", "max": "10"}), "最大値が数ではありません"),
        (wd("entry", "e", check={"kind": "int", "min": 5, "max": 1}), "最小値が最大値より大きく"),
        (wd("entry", "e", check={"max_len": -1}), "0 以上の整数"),
        (wd("entry", "e", check={"min_len": 5, "max_len": 1}), "最小の文字数が最大の文字数"),
        (wd("entry", "e", check={"pattern": "("}), "正規表現）が読めません"),
        (wd("entry", "e", check={"name": 1}), "名前は文字で"),
    ],
)
def test_rule_problems(widget, message):
    problems = checks.rule_problems(widget)
    assert any(message in p for p in problems), problems


def test_rule_problems_ok():
    rules = {"required": True, "kind": "number", "min": 0.5, "max": 10, "max_len": 8}
    assert checks.rule_problems(wd("entry", "e", check=rules)) == []
    assert checks.rule_problems(wd("entry", "e")) == []


def test_validate_reports_rule_problems():
    doc = core.new_doc()
    doc["panel"]["widgets"] = [wd("entry", "e", check={"kind": "date"})]
    assert any("種類 'date'" in p for p in core.validate(doc))


# ---------------------------------------------------------------- 値の確かめ
@pytest.mark.parametrize(
    ("value", "rules", "expected"),
    [
        ("", {"required": True}, "年齢を入力してください"),
        ("  ", {"required": True}, "年齢を入力してください"),
        ("", {"kind": "int"}, None),  # 必須でなければ、空はよい
        ("12", {"kind": "int"}, None),
        ("１２", {"kind": "int"}, None),  # 全角の数字もよい
        ("-3", {"kind": "int"}, None),
        ("1.5", {"kind": "int"}, "年齢は整数で入力してください"),
        ("1.5", {"kind": "number"}, None),
        ("abc", {"kind": "number"}, "年齢は数で入力してください"),
        ("inf", {"kind": "number"}, "年齢は数で入力してください"),
        ("200", {"kind": "int", "min": 0, "max": 120}, "年齢は 0〜120 で入力してください"),
        ("-1", {"kind": "int", "min": 0}, "年齢は 0 以上で入力してください"),
        ("200", {"kind": "int", "max": 120}, "年齢は 120 以下で入力してください"),
        ("0.5", {"kind": "number", "min": 1.5}, "年齢は 1.5 以上で入力してください"),
        ("abc1", {"kind": "alnum"}, None),
        ("あ", {"kind": "alnum"}, "年齢は半角の英数字で入力してください"),
        ("a@b.jp", {"kind": "email"}, None),
        ("a@b", {"kind": "email"}, "年齢はメールアドレスの形で入力してください"),
        ("ab", {"min_len": 3}, "年齢は 3 文字以上で入力してください"),
        ("abcd", {"max_len": 3}, "年齢は 3 文字以内で入力してください"),
        ("abcd", {"min_len": 1, "max_len": 3}, "年齢は 1〜3 文字で入力してください"),
        ("123-4567", {"pattern": r"\d{3}-\d{4}"}, None),
        ("1234567", {"pattern": r"\d{3}-\d{4}"}, "年齢の形が正しくありません"),
        ("x", {"kind": "int", "message": "数字だけで書いてね"}, "数字だけで書いてね"),
    ],
)
def test_check_value(value, rules, expected):
    assert checks.check_value(value, rules, "年齢") == expected


def test_check_value_combobox_says_choose():
    assert (
        checks.check_value("", {"required": True}, "サイズ", "combobox") == "サイズを選んでください"
    )


@pytest.mark.parametrize(
    ("widgets", "expected"),
    [
        ([wd("label", "l", 0, 0, 2, 1, "年齢："), wd("entry", "e", 2, 0)], "年齢"),
        (
            [wd("label", "l", 0, 0, 2, 1, "年齢"), wd("entry", "e", 3, 0)],
            "年齢",
        ),  # 1 マス離れていてもよい
        ([wd("label", "l", 0, 0, 2, 1, "年齢"), wd("entry", "e", 4, 0)], None),  # 離れすぎ
        ([wd("label", "l", 2, 0, 3, 1, "メール"), wd("entry", "e", 2, 1)], "メール"),  # すぐ上
        ([wd("label", "l", 0, 1, 2, 1, "下"), wd("entry", "e", 2, 0)], None),
    ],
)
def test_label_for(widgets, expected):
    panel = {"widgets": widgets}
    assert checks.label_for(widgets[-1], panel) == expected


def test_display_name_prefers_name_then_label_then_id():
    label = wd("label", "l", 0, 0, 2, 1, "年齢:")
    entry = wd("entry", "age", 2, 0, check={"required": True})
    assert checks.display_name(entry, {"widgets": [label, entry]}) == "年齢"
    assert checks.display_name(entry, {"widgets": [entry]}) == "「age」"
    entry["check"]["name"] = "あなたの年齢"
    assert checks.display_name(entry, {"widgets": [label, entry]}) == "あなたの年齢"


# ---------------------------------------------------------------- エディタの欄
def test_form_round_trip():
    rules = {"required": True, "kind": "int", "min": 0, "max": 120, "name": "年齢"}
    form = checks.rules_to_form(rules)
    assert form["kind"] == "整数" and form["max"] == "120"
    assert checks.rules_from_form("entry", form) == (rules, None)


@pytest.mark.parametrize(
    ("t", "form", "expected"),
    [
        ("entry", {"required": False}, (None, None)),
        ("entry", {"kind": "数", "min": "０.５"}, ({"kind": "number", "min": 0.5}, None)),
        ("text", {"required": True, "kind": "整数", "min": "1"}, ({"required": True}, None)),
        ("entry", {"kind": "数", "min": "a"}, (None, "最小値は数で書いてください（「a」）")),
        ("entry", {"max_len": "1.5"}, (None, "最大の文字数は整数で書いてください（「1.5」）")),
        ("entry", {"min": "1"}, (None, "最小値は、種類が整数か数のときだけ使えます")),
    ],
)
def test_rules_from_form(t, form, expected):
    assert checks.rules_from_form(t, form) == expected


# ---------------------------------------------------------------- 画面
@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def dialogs(monkeypatch):
    shown = []
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(
            ui_module.messagebox, name, lambda t, m, n=name, **k: shown.append((n, m))
        )
    return shown


@pytest.fixture
def ui(root, tmp_path, dialogs):
    doc = core.new_doc()
    doc["panel"]["widgets"] = [
        wd("label", "lbl", 0, 0, 2, 1, "年齢："),
        wd("entry", "age", 2, 0, check={"required": True, "kind": "int", "min": 0, "max": 120}),
        wd("entry", "mail", 2, 1, check={"kind": "email"}),
        wd("combobox", "size", 2, 2, text="小,大", check={"required": True, "name": "サイズ"}),
        wd("text", "memo", 0, 3, 5, 3, check={"max_len": 5}),
        wd("entry", "free", 6, 0),
    ]
    layout = tmp_path / "c.json"
    core.save(str(layout), doc)
    u = screen.open_window(str(layout), master=root, frame=True)
    assert dialogs == []  # レイアウトに問題は無い
    return u


def red(ui, wid):
    t, w, _ = ui.items[wid]
    if t == "combobox":
        return w.cget("style") == checks.BAD_STYLE
    return (
        str(w.cget("highlightbackground")) == checks.BAD_COLOR
        and int(w.cget("highlightthickness")) == 2
    )


def test_check_errors(ui):
    assert ui.check_errors() == {"age": "年齢を入力してください"}
    ui.set("age", "200")
    ui.set("mail", "a@b")
    ui.set("memo", "123456")
    assert ui.check_errors() == {
        "age": "年齢は 0〜120 で入力してください",
        "mail": "「mail」はメールアドレスの形で入力してください",
        "memo": "「memo」は 5 文字以内で入力してください",
    }
    assert ui.check_errors("mail") == {"mail": "「mail」はメールアドレスの形で入力してください"}
    assert not red(ui, "age")  # check_errors は画面を変えない


def test_check_alerts_marks_and_focuses(ui, dialogs, monkeypatch):
    focused = []
    monkeypatch.setattr(ui, "focus", lambda wid: focused.append(wid))
    ui.set("mail", "a@b")
    assert ui.check() is False
    [(kind, message)] = dialogs
    assert kind == "showinfo"
    assert message == (
        "入力を確かめてください。\n\n・年齢を入力してください\n"
        "・「mail」はメールアドレスの形で入力してください"
    )
    assert focused == ["age"]
    assert red(ui, "age") and red(ui, "mail") and not red(ui, "memo")


def test_check_without_alert(ui, dialogs):
    assert ui.check("mail", alert=False) is True
    assert ui.check(alert=False) is False
    assert dialogs == []


def test_red_frame_goes_away_when_fixed(ui):
    ui.check(alert=False)
    assert red(ui, "age")
    ui.items["age"][2].set("30")  # 人が入力したのと同じ（変数が変わる）
    assert not red(ui, "age")
    ui.items["age"][2].set("abc")
    assert red(ui, "age")  # 一度確かめた欄は、入力するたびに確かめる


def test_untouched_field_is_not_marked_while_typing(ui):
    ui.items["age"][2].set("abc")
    assert not red(ui, "age")  # まだ欄から離れていない・ui.check もしていない


def test_text_updates_after_edit(ui, root):
    ui.check(alert=False)
    tx = ui.items["memo"][1]
    tx.insert("end", "1234567")
    root.update()
    assert red(ui, "memo")
    tx.delete("1.0", "end")
    root.update()
    assert not red(ui, "memo")


def test_combobox_marked(ui):
    ui.set("size", "")
    assert ui.check(alert=False) is False
    assert ui.check_errors()["size"] == "サイズを選んでください"
    assert red(ui, "size")
    ui.set("size", "大")
    assert not red(ui, "size")


def test_disabled_and_hidden_are_skipped(ui):
    ui.set("age", "x")
    ui.check(alert=False)
    assert red(ui, "age")
    ui.disable("age")
    assert "age" not in ui.check_errors()
    assert not red(ui, "age")  # 使えなくしたら、赤い枠も外す
    ui.enable("age")
    ui.hide("age")
    assert "age" not in ui.check_errors()


def test_set_check(ui):
    ui.set_check("free", required=True, max_len=3)
    assert ui.check_errors("free") == {"free": "「free」を入力してください"}
    ui.set("free", "abcd")
    assert ui.check_errors("free") == {"free": "「free」は 3 文字以内で入力してください"}
    ui.set_check("free", {"max_len": 10})
    assert ui.check_errors("free") == {}
    ui.set_check("age")  # 外す
    assert "age" not in ui.check_errors()
    with pytest.raises(ValueError, match="種類 'date'"):
        ui.set_check("free", kind="date")
    with pytest.raises(KeyError):
        ui.check_errors("nothing")


# ---------------------------------------------------------------- エディタ
@pytest.fixture
def ed(tmp_path, monkeypatch, make_root):
    r = make_root()
    r.withdraw()
    warnings = []
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda t, m, **k: warnings.append(m))
    layout = tmp_path / "settings.json"
    shutil.copy(EXAMPLES / "screens" / "windows" / "settings.json", layout)
    e = editor.Editor(r, str(layout))
    e.warnings = warnings
    yield e
    r.destroy()


def test_editor_apply_check(ed):
    ed.sel_id = "name"
    form = checks.rules_to_form(None) | {"required": True, "max_len": "10"}
    assert ed.apply_check(form) is None
    assert ed.sel_widget()["check"] == {"required": True, "max_len": 10}
    assert "最小値" in ed.apply_check(form | {"min": "1"})  # 誤りは知らせて、変えない
    assert ed.sel_widget()["check"] == {"required": True, "max_len": 10}
    assert ed.apply_check(None) is None
    assert "check" not in ed.sel_widget()
    ed.undo()
    assert ed.sel_widget()["check"] == {"required": True, "max_len": 10}


def test_editor_check_only_for_input_widgets(ed):
    ed.sel_id = "ok"
    ed.edit_check()
    assert ed.warnings == [
        "入力チェックを付けられるのは、入力欄・複数行入力・選択肢・数値入力だけです"
    ]


# ------------------------------- サンプル（examples/screens/windows/settings.json）
def test_settings_example_requires_name(root, dialogs):
    path = str(EXAMPLES / "screens" / "windows" / "settings.json")
    ui = screen.open_window(path, master=root, frame=True)
    ui.set("name", "")
    ui.items["ok"][1].invoke()
    assert not ui._closed  # 名前が空なので閉じない
    assert dialogs[-1] == ("showinfo", "入力を確かめてください。\n\n・名前を入力してください")
    ui.set("name", "太郎")
    ui.items["ok"][1].invoke()
    assert ui._closed and ui.result == {"name": "太郎"}


def test_real_focus_out_marks_field(ui, root):
    """欄から離れると確かめて、赤い枠を付ける（カーソルの移動は表示している画面でしか起きないので、
    画面に出す。手元では流さず CI で）"""
    ui.root.pack()  # 埋め込んだ画面は、置くまで画面に出ない
    root.deiconify()
    root.update()
    age, free = ui.items["age"][1], ui.items["free"][1]
    age.focus_force()
    root.update()
    assert root.focus_get() is age
    free.focus_force()  # 年齢の欄から離れる（まだ空）
    root.update()
    assert root.focus_get() is free
    assert red(ui, "age")
    assert not red(ui, "mail")  # まだ触っていない欄は赤くしない
