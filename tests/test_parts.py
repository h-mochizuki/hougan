"""別のファイルのレイアウトをパネルに埋め込む（パーツ）のテスト。
画面は withdraw したまま（ウィンドウを出さない）。画面が無い環境ではスキップする。"""

import textwrap
import tkinter as tk
from pathlib import Path

import pytest

from hougan import core, embed, errors, menu, screen
from hougan import ui as ui_module

COUNTER = """
    count = 0


    def startup(ui):
        ui.set("value", "0")


    def on_plus(ui):
        global count
        count += 1
        ui.set("value", str(count))
        ui.emit("changed", count)


    def reset(ui, to=0):
        global count
        count = to
        ui.set("value", str(count))
        return count


    def shutdown(ui):
        ui.parent.data.append(("shutdown", ui.part_id))
"""
MAIN = """
    def startup(ui):
        ui.data.append(("startup", sorted(ui.parts())))


    def on_left_changed(ui, n):
        ui.set("total", f"left {n}")


    def on_right_changed(ui, n):
        ui.set("total", f"right {n}")
"""


def write(folder, name, widgets, handlers=None, cols=10, rows=4):
    doc = core.new_doc(title=name, cols=cols, rows=rows, cell=10)
    doc["panel"]["widgets"] += widgets
    core.save(folder / f"{name}.json", doc)
    if handlers is not None:
        (folder / f"{name}_handlers.py").write_text(textwrap.dedent(handlers), encoding="utf-8")
    return str(folder / f"{name}.json")


def w(wid, t, x, y, ww, h, **more):
    return {"id": wid, "type": t, "text": "", "x": x, "y": y, "w": ww, "h": h, **more}


class NoDialogs:
    """本物のメッセージボックスの代わり。使われたら、画面に出さずに記録する"""

    def __init__(self, shown):
        self.shown = shown

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.shown.append((name, args))


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    """警告・エラーのダイアログを画面に出さず、記録する（終わりに、出ていないことを確かめる）"""
    shown = []
    monkeypatch.setattr(screen, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(ui_module, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(errors, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(errors, "report_error", lambda win, where, e: shown.append((where, e)))
    yield shown
    assert shown == [], f"ダイアログが出ました: {shown}"


@pytest.fixture
def app(make_root):
    root = make_root()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def made(app, tmp_path):
    """カウンタ（parts/counter.json）を 2 つ埋め込んだ画面"""
    (tmp_path / "parts").mkdir()
    counter = [w("value", "display", 0, 0, 3, 1), w("plus", "button", 3, 0, 2, 1)]
    write(tmp_path / "parts", "counter", counter, COUNTER, cols=5, rows=1)
    path = write(tmp_path, "main", [
        w("left", "panel", 0, 0, 6, 3, file="parts/counter.json"),
        w("right", "panel", 6, 0, 6, 3, file="parts/counter.json"),
        w("total", "display", 0, 3, 5, 1),
    ], MAIN, cols=12)  # fmt: skip
    log = []
    ui = embed.frame(app, path, data=log)
    return ui, log


def test_parts_have_own_ids_and_handlers(made):
    ui, log = made
    left, right = ui.part("left"), ui.part("right")
    assert log == [("startup", ["left", "right"])]  # パーツの startup のあとに、画面の startup
    assert "value" not in ui.items and left.get("value") == "0"
    left.items["plus"][1].invoke()
    left.items["plus"][1].invoke()
    right.items["plus"][1].invoke()
    # 同じファイルでも、handlers のグローバル変数はパーツごとに別
    assert (left.get("value"), right.get("value")) == ("2", "1")
    assert ui.get("total") == "right 1"  # ui.emit("changed", 1) → on_right_changed(ui, 1)
    assert right.call("reset", 5) == 5 and right.get("value") == "5"


def test_closing_screen_closes_parts_first(made):
    ui, log = made
    ui.close()
    assert log[1:] == [("shutdown", "left"), ("shutdown", "right")]
    assert ui.part("left")._closed


def test_part_close_closes_whole_screen(made):
    ui, _ = made
    ui.part("left").close()
    assert ui._closed


def test_part_errors(made):
    ui, _ = made
    with pytest.raises(KeyError, match="'nope'"):
        ui.part("nope")
    with pytest.raises(AttributeError, match="関数 nope"):
        ui.part("left").call("nope")
    with pytest.raises(RuntimeError, match="パーツ"):
        ui.emit("x")


def test_part_cell_follows_screen(app, tmp_path):
    """パーツのマスの大きさは、埋め込む側の画面と同じ（パーツのファイルの cell は使わない）"""
    part = core.new_doc(cols=4, rows=1, cell=50)
    part["panel"]["widgets"].append(w("b", "button", 0, 0, 2, 1))
    core.save(tmp_path / "p.json", part)
    path = write(tmp_path, "main", [w("box", "panel", 0, 0, 5, 3, file="p.json")])
    ui = embed.frame(app, path, scale=1)
    assert ui.part("box")._cell == ui._cell == 10


def test_validate_reads_part_files(tmp_path):
    write(tmp_path, "inner", [w("a", "button", 0, 0, 1, 1)])  # 最小 2×1 より小さい
    doc = core.new_doc(cols=10, rows=4)
    doc["panel"]["widgets"] += [
        w("ok", "panel", 0, 0, 3, 3, file="inner.json"),
        w("lost", "panel", 3, 0, 3, 3, file="none.json"),
        w("bad", "panel", 6, 0, 3, 3, file="inner.txt"),
        w("btn", "button", 0, 3, 2, 1, file="inner.json"),
    ]
    path = tmp_path / "main.json"
    core.save(path, doc)
    problems = core.validate(core.load(path), str(path))
    assert "inner.json: 'a' が最小サイズ 2x1 より小さいです" in problems
    assert "'lost' のファイル none.json が見つかりません" in problems
    assert any(p.startswith("'bad' のファイル 'inner.txt' は") for p in problems)
    assert "'btn' にはファイル（file）を書けません（パネルだけ）" in problems
    assert core.validate(core.load(path)) == [p for p in problems if "'bad'" in p or "'btn'" in p]


def test_validate_finds_files_reading_each_other(tmp_path):
    write(tmp_path, "a", [w("to_b", "panel", 0, 0, 3, 3, file="b.json")])
    write(tmp_path, "b", [w("to_a", "panel", 0, 0, 3, 3, file="a.json")])
    problems = core.validate(core.load(tmp_path / "a.json"), str(tmp_path / "a.json"))
    assert (
        "b.json: 'to_a' のファイル a.json は、読み込んでいる途中のファイルをまた読み込みます"
        "（読み合い）"
    ) in problems


def test_part_panel_keeps_file_and_has_no_inner_panel(tmp_path):
    path = write(tmp_path, "main", [w("box", "panel", 0, 0, 3, 3, file="p.json")])
    doc = core.load(path)
    box = doc["panel"]["widgets"][0]
    core.fix_children(box)
    assert "panel" not in box and core.child_panels(box) == []
    assert core.is_part(box) and core.part_path(path, box) == str(tmp_path / "p.json")


def test_check_handlers_accepts_emitted_names(tmp_path):
    doc = core.new_doc(cols=10, rows=4)
    doc["panel"]["widgets"].append(w("box", "panel", 0, 0, 3, 3, file="p.json"))
    assert screen.check_handler_names(["on_box_changed", "on_box_anything"], doc) == []


@pytest.mark.parametrize(
    ("panel", "part", "grow", "expected"),
    [
        ((23, 13, ""), (23, 13), {}, None),  # 見出しが無ければ、パネルと同じ大きさがちょうど入る
        ((5, 4, "見出し"), (5, 3), {}, None),  # 見出しがあれば、縦に 1 マス使う
        ((5, 3, ""), (4, 2), {}, None),  # 1 マスまでなら、余っても知らせない
        ((5, 3, ""), (6, 3), {}, "はみ出した分は、スクロール"),
        ((5, 4, "見出し"), (5, 4), {}, "はみ出した分は、スクロール"),
        ((5, 3, ""), (5, 1), {}, "余った 2 マス以上が空いたまま"),
        ((5, 3, ""), (3, 1), {"grow_cols": [0], "grow_rows": [0]}, None),  # 伸びれば埋まる
    ],
)
def test_panel_size_and_part_grid(tmp_path, panel, part, grow, expected):
    """埋め込むパネルの大きさと、埋め込むファイルの方眼が合っていなければ知らせる"""
    pw, ph, text = panel
    path = write(tmp_path, "p", [], cols=part[0], rows=part[1])
    doc = core.load(path)
    doc["panel"].update(grow)
    core.save(path, doc)
    box = {**w("box", "panel", 0, 0, pw, ph, file="p.json"), "text": text}
    main = write(tmp_path, "main", [box], cols=max(10, pw), rows=max(4, ph))
    problems = core.validate(core.load(main), main)
    if expected is None:
        assert problems == []
    else:
        [problem] = problems
        assert problem.startswith("'box' の中に入るのは ") and expected in problem

    """パーツの handlers の on_key_（呼ばれない）と、受ける関数の無い ui.emit を、
    中の中まで調べる"""


def test_check_parts_finds_handler_mistakes_and_unreceived_emits(tmp_path):
    """パーツの handlers の書き間違いと、受ける関数の無い ui.emit を、中の中まで調べる"""
    (tmp_path / "parts").mkdir()
    write(tmp_path / "parts", "inner", [w("x", "button", 0, 0, 3, 1)], """
        def on_key_f5(ui):  # パーツのキーは使える（知らせない）
            pass

        def on_nope(ui):
            pass

        def on_x(ui):
            ui.emit("pressed")
    """, cols=4, rows=2)  # fmt: skip
    write(tmp_path / "parts", "outer", [w("deep", "panel", 0, 0, 5, 3, file="inner.json")], """
        def on_deep_pressed(ui):
            ui.emit("changed", 1)
            ui.emit("closed")
    """, cols=5, rows=3)  # fmt: skip
    main = write(tmp_path, "main", [w("box", "panel", 0, 0, 6, 4, file="parts/outer.json")], """
        def on_box_changed(ui, n):
            pass
    """)  # fmt: skip
    assert screen.check_parts(main, core.load(main)) == [
        'parts/outer.json: ui.emit("closed") で知らせても、main_handlers.py に'
        " on_box_closed がありません",
        "parts/outer.json: inner.json: on_nope: id 'nope' の部品がレイアウトにありません",
    ]
    assert core.validate(core.load(main), main) == []  # 大きさは合っている


def test_opening_warns_unreceived_emits(app, tmp_path, dialogs):
    """画面を開くときも、受ける関数の無い ui.emit を知らせる"""
    write(tmp_path, "p", [w("x", "button", 0, 0, 3, 1)], """
        def on_x(ui):
            ui.emit("pressed")
    """, cols=4, rows=1)  # fmt: skip
    main = write(tmp_path, "main", [w("box", "panel", 0, 0, 5, 2, file="p.json")], "")
    ui = embed.frame(app, main)
    try:
        shown = "\n".join(args[1] for name, args in dialogs if name == "showwarning")
        assert (
            'ui.emit("pressed") で知らせても、main_handlers.py に on_box_pressed がありません'
            in shown
        )
    finally:
        ui.close()
        dialogs.clear()  # 知らせたことを確かめたので、終わりの確かめでは数えない


def test_emit_received_by_an_imported_function(app, tmp_path, dialogs):
    """受ける関数を別のファイルに書き、handlers で import して並べてもよい（知らせない）"""
    write(tmp_path, "p", [w("x", "button", 0, 0, 3, 1)], """
        def on_x(ui):
            ui.emit("pressed")
    """, cols=5, rows=3)  # fmt: skip
    (tmp_path / "main_box.py").write_text(
        "def on_box_pressed(ui):\n    ui.set_title('押した')\n", encoding="utf-8"
    )
    main = write(tmp_path, "main", [w("box", "panel", 0, 0, 5, 3, file="p.json")], """
        from main_box import on_box_pressed  # noqa: F401
    """)  # fmt: skip
    doc = core.load(main)
    assert screen.layout_problems(main, doc) == []
    ui = embed.frame(app, main)  # 開いても、警告は出ない（dialogs が確かめる）
    try:
        ui.part("box").call("on_x")
    finally:
        ui.close()


def test_panel_data_is_given_to_the_part(app, tmp_path):
    """埋め込むパネルの data は、そのパーツの ui.data に渡る（パーツごとに別の写し）"""
    write(tmp_path, "p", [w("title", "display", 0, 0, 4, 1)], """
        def startup(ui):
            ui.set("title", (ui.data or {}).get("title", "（なし）"))
            if ui.data:
                ui.data["seen"] = True  # 書き換えても、レイアウトや別のパーツには響かない
    """, cols=5, rows=2)  # fmt: skip
    path = write(tmp_path, "main", [
        w("a", "panel", 0, 0, 5, 3, file="p.json", data={"title": "売上"}),
        w("b", "panel", 5, 0, 5, 3, file="p.json"),
    ])  # fmt: skip
    ui = embed.frame(app, path)
    try:
        assert ui.part("a").get("title") == "売上" and ui.part("a").data["seen"] is True
        assert ui.part("b").get("title") == "（なし）" and ui.part("b").data is None
        assert core.load(path)["panel"]["widgets"][0]["data"] == {"title": "売上"}
    finally:
        ui.close()


@pytest.mark.parametrize(
    ("wd", "problem"),
    [
        (
            w("box", "panel", 0, 0, 5, 3, data={"a": 1}, panel=core.new_panel(5, 3)),
            "ファイル（file）を埋め込むパネルにだけ",
        ),
        (w("box", "panel", 0, 0, 5, 3, file="p.json", data=[1]), '{"名前": 値, ...} の形'),
    ],
)
def test_panel_data_problems(wd, problem):
    [found] = core.validate(
        {"title": "", "cell": 10, "panel": core.new_panel(10, 4) | {"widgets": [wd]}}
    )
    assert problem in found


PART_KEYS = """
    def on_key_ctrl_s(ui):
        ui.data.append("part ctrl_s")

    def on_key_f5(ui):
        ui.data.append("part f5")
"""


class HiddenToplevel(tk.Toplevel):  # 別の画面のウィンドウは、作ったらすぐ隠す
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()


@pytest.fixture
def keyed(make_root, tmp_path, monkeypatch):
    """メニューの Ctrl+S と、on_key_f5 を持つ画面に、同じキーを持つパーツを埋め込む"""
    monkeypatch.setattr(screen.tk, "Toplevel", HiddenToplevel)
    root = make_root()
    root.withdraw()
    write(tmp_path, "p", [w("name", "entry", 0, 0, 4, 1)], PART_KEYS, cols=4, rows=2)
    main = core.new_doc(cols=10, rows=4, cell=10)
    main["panel"]["widgets"] += [
        w("box", "panel", 0, 0, 5, 3, file="p.json"),
        w("other", "entry", 5, 0, 4, 1),
    ]
    main["menu"] = [
        {"label": "ファイル", "items": [{"id": "save", "label": "保存", "key": "Ctrl+S"}]}
    ]
    core.save(tmp_path / "main.json", main)
    (tmp_path / "main_handlers.py").write_text(textwrap.dedent("""
        def on_save(ui):
            ui.data.append("menu save")

        def on_key_f5(ui):
            ui.data.append("main f5")
    """), encoding="utf-8")  # fmt: skip
    log = []
    ui = screen.open_window(str(tmp_path / "main.json"), master=root, data=log)
    assert ui.root.state() == "withdrawn"  # 画面に出していない
    ui.part("box").data = log  # パーツの handlers も同じ記録に書く
    yield ui, log, root
    ui.close()
    root.destroy()


def test_part_keys_are_bound_before_the_class_of_its_widgets(keyed):
    """パーツの on_key_ は、パーツの中の部品だけに、部品のクラスの名札の前で結び付く"""
    ui, log, root = keyed
    entry = ui.part("box").items["name"][1]
    tags = list(entry.bindtags())
    part_tag = next(t for t in tags if t.startswith("hougan_part"))
    assert tags.index(part_tag) < tags.index("Entry")
    assert part_tag not in ui.items["other"][1].bindtags()  # パーツの外の部品には無い


@pytest.mark.window
def test_part_keys_win_inside_the_part(keyed):
    """カーソルがパーツの中なら、パーツのキー。外なら、画面のキー（メニューの項目のキーも）"""
    ui, log, root = keyed
    ui.root.deiconify()
    seq = menu.parse_key("Ctrl+S").sequences(menu.is_aqua(root))[0]
    inside, outside = ui.part("box").items["name"][1], ui.items["other"][1]
    for w_, expect in [(inside, ["part ctrl_s"]), (outside, ["menu save"])]:
        log.clear()
        w_.focus_force()
        ui.root.update()
        w_.event_generate(seq)
        ui.root.update()
        assert log == expect


LEDGER = str(
    Path(__file__).resolve().parent.parent / "examples" / "screens" / "ledger" / "ledger.json"
)


def test_ledger_example(app, monkeypatch):
    """サンプル examples/screens/ledger: 同じ tally.json を、見出し（data）を変えて 2 つ埋め込む"""
    ui = embed.frame(app, LEDGER)
    try:
        income, spending = ui.part("income"), ui.part("spending")
        assert (income.get("title"), spending.get("title")) == ("収入", "支出")
        for part, amount in [(income, "250,000"), (income, "12000"), (spending, "80000")]:
            part.set("amount", amount)
            part.call("on_amount")  # 入力欄で Enter
        assert income.get("sum") == "合計 262,000 円" and spending.get("sum") == "合計 80,000 円"
        assert ui.get("balance") == "182,000 円"  # パーツの ui.emit("changed", 合計) で
        income._key_handlers[menu.parse_key("Ctrl+D")]()  # パーツのキー: 最後の 12,000 円を消す
        assert income.items_of("items") == ["250,000 円"] and ui.get("balance") == "170,000 円"
        monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
        ui._handlers.on_reset(ui)  # ui.part(...).call("reset")
        assert income.items_of("items") == [] and ui.get("balance") == "0 円"
    finally:
        ui.close()


def test_part_from_a_package(app, tmp_path, monkeypatch):
    """ "パッケージ:パス" のパーツは、入れてあるパッケージの中のファイルを埋め込む
    （そのパーツの handlers も、パッケージの中のものを使う）"""
    pkg = tmp_path / "lib" / "hg_kit_demo"
    (pkg / "parts").mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    counter = [w("value", "display", 0, 0, 3, 1), w("plus", "button", 3, 0, 2, 1)]
    write(pkg / "parts", "counter", counter, COUNTER, cols=5, rows=1)
    monkeypatch.syspath_prepend(str(tmp_path / "lib"))
    (tmp_path / "app").mkdir()
    path = write(tmp_path / "app", "main", [
        w("left", "panel", 0, 0, 6, 3, file="hg_kit_demo:parts/counter.json"),
        w("right", "panel", 6, 0, 6, 3, file="hg_kit_demo:parts/counter.json"),
        w("total", "display", 0, 3, 5, 1),
    ], MAIN, cols=12)  # fmt: skip
    problems = screen.layout_problems(path)
    assert not [p for p in problems if "見つかりません" in p or "読めません" in p], problems
    assert core.part_path(path, {"file": "hg_kit_demo:parts/counter.json"}) == str(
        pkg / "parts" / "counter.json"
    )
    ui = embed.frame(app, path, data=[])
    try:
        ui.part("left").call("on_plus")
        assert ui.part("left").get("value") == "1" and ui.get("total") == "left 1"
    finally:
        ui.close()


def test_part_from_a_missing_package(app, tmp_path):
    path = write(tmp_path, "main", [w("box", "panel", 0, 0, 6, 3, file="hg_no_such_pkg:a.json")])
    assert core.validate(core.load(path), path) == [
        "'box' のファイル hg_no_such_pkg:a.json: パッケージ hg_no_such_pkg が見つかりません"
        "（入れてありますか？）"
    ]
    ui = embed.frame(app, path)  # 枠の中にそう書く（画面は動く）
    try:
        texts = [c.cget("text") for c in ui.outer["box"].winfo_children()]
        assert any("hg_no_such_pkg が見つかりません" in t for t in texts), texts
    finally:
        ui.close()


@pytest.mark.parametrize(
    ("name", "found"),
    [
        ("hougan:editor/ui/editor_palette.json", ("hougan", "editor/ui/editor_palette.json")),
        ("my.app:parts/a.json", ("my.app", "parts/a.json")),
        ("parts/a.json", None),
        ("C:/parts/a.json", None),  # Windows のドライブ
        ("C:\\parts\\a.json", None),
        ("ab:/x.json", None),  # パッケージの中のパスは / で始めない
    ],
)
def test_package_file(name, found):
    assert core.package_file(name) == found


def test_hougan_editor_parts_can_be_embedded(tmp_path):
    """hougan の標準のパーツも、"hougan:..." で埋め込める（帳票アプリなどが写さずに使う）"""
    path = write(tmp_path, "main", [
        w("palette_box", "panel", 0, 0, 4, 20, file="hougan:editor/ui/editor_palette.json"),
    ], cols=6, rows=21)  # fmt: skip
    assert core.validate(core.load(path), path) == []
