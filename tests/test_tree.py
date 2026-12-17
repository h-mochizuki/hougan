"""ツリー（tree）のテスト。画面は withdraw したまま（ウィンドウを出さない）。
マウスの操作は、表示していない画面には届かないので、バインドした処理を直接呼ぶ。"""

import tkinter as tk
import types
from pathlib import Path
from tkinter import ttk

import pytest

from hougan import core, widgets
from hougan.ui import UI

FRUITS = [
    ("果物", ["りんご", "みかん"]),
    ("野菜", [("葉物", ["レタス"]), "にんじん"]),
    "その他",
]


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
ICONS = EXAMPLES / "apps" / "files" / "icons"  # 16×16 のアイコン（テストでは PNG を書き出さない）


def build(root, text="", handlers=None, layout_path=None):
    panel = {
        "cols": 8,
        "rows": 8,
        "widgets": [{"id": "tr", "type": "tree", "text": text, "x": 0, "y": 0, "w": 6, "h": 6}],
    }
    ui = UI(root, layout_path=layout_path)
    widgets.build_panel(root, panel, 32, ui, handlers)
    root.update_idletasks()
    return ui


def calls(names=("on_tr", "on_tr_double", "on_tr_right")):
    """呼ばれた handlers の名前を、呼ばれたときの ui.selected_path と一緒に記録する"""
    got = []
    h = types.SimpleNamespace(
        **{n: (lambda ui, n=n: got.append((n, ui.selected_path("tr")))) for n in names}
    )
    return h, got


def shown_texts(t, parent=""):
    """見えている形: [(文字, [子]), ...]"""
    return [(t.tree.item(i, "text"), shown_texts(t, i)) for i in t.tree.get_children(parent)]


def settle(root):
    root.update()  # 後から届く <<TreeviewSelect>> を受け取る


# --- 項目 ----------------------------------------------------------------------


def test_initial_items_from_layout_text(root):
    ui = build(root, "果物/りんご, 果物/みかん, 野菜, 果物/赤/いちご")
    assert ui.items_of("tr") == [("果物", ["りんご", "みかん", ("赤", ["いちご"])]), "野菜"]
    assert widgets.tree_items_from_text("") == []
    assert widgets.tree_items_from_text("a//b/") == [("a", ["b"])]  # 空の段は無視


def test_set_items_and_items_of(root):
    ui = build(root)
    ui.set_items("tr", FRUITS)
    assert ui.items_of("tr") == FRUITS
    t = ui.tree("tr")
    assert shown_texts(t)[0] == ("果物", [("りんご", []), ("みかん", [])])
    # 値を持たせる辞書の書き方は、辞書のまま返る（子の無い辞書に children は付けない）
    files = [{"text": "docs", "value": "/d", "children": [{"text": "a.txt", "value": "/d/a"}]}]
    ui.set_items("tr", files)
    assert ui.items_of("tr") == files
    ui.set_items("tr", [{"text": "値なし"}])
    assert ui.items_of("tr") == [{"text": "値なし"}]


@pytest.mark.parametrize(
    "bad",
    [
        [1],
        [("果物", "りんご")],
        [("a", ["b"], "c")],
        [{"value": 1}],
        [{"text": "a", "children": 3}],
    ],
)
def test_set_items_rejects_wrong_shapes(root, bad):
    ui = build(root)
    ui.set_items("tr", FRUITS)
    with pytest.raises(ValueError, match="ツリーの項目"):
        ui.set_items("tr", bad)
    assert ui.items_of("tr") == FRUITS  # 書き方が違えば、何も変えない


# --- 選ぶ ----------------------------------------------------------------------


def test_get_set_and_selected_path(root):
    h, got = calls()
    ui = build(root, handlers=h)
    ui.set_items("tr", FRUITS)
    t = ui.tree("tr")
    assert ui.get("tr") == "" and ui.selected_path("tr") is None and t.selected_value is None

    ui.set("tr", ["野菜", "葉物", "レタス"])  # パスで選ぶと、親を開いて見せる
    assert ui.get("tr") == "レタス"
    assert ui.selected_path("tr") == ["野菜", "葉物", "レタス"]
    assert t.is_open(["野菜"]) and t.is_open(["野菜", "葉物"])
    ui.set("tr", "みかん")  # 文字 1 つなら、上から探して最初の項目
    assert ui.selected_path("tr") == ["果物", "みかん"]
    ui.set("tr", ["果物", "ぶどう"])  # 無い項目なら選択なし
    assert ui.selected_path("tr") is None
    settle(root)
    assert got == []  # プログラムから選んだときは on_tr を呼ばない


def test_user_selection_calls_handler(root):
    h, got = calls()
    ui = build(root, handlers=h)
    ui.set_items("tr", FRUITS)
    t = ui.tree("tr")
    t.tree.selection_set(t._find(["果物", "りんご"]))  # 使う人がクリックで選んだのと同じ
    settle(root)
    assert got == [("on_tr", ["果物", "りんご"])]


def test_selected_value(root):
    ui = build(root)
    ui.set_items("tr", [{"text": "a.txt", "value": "/data/a.txt"}, "値なし"])
    t = ui.tree("tr")
    ui.set("tr", "a.txt")
    assert t.selected_value == "/data/a.txt" and t.selected_text == "a.txt"
    ui.set("tr", "値なし")
    assert t.selected_value is None


def test_set_items_keeps_open_and_selection(root):
    """入れ直しても、同じパスの項目は開いたまま・選んだまま（ファイルを消して入れ直すときなど）"""
    h, got = calls()
    ui = build(root, handlers=h)
    ui.set_items("tr", FRUITS)
    ui.set("tr", ["野菜", "葉物", "レタス"])
    ui.tree("tr").close(["野菜", "葉物"])
    items = ui.items_of("tr")
    items[0] = ("果物", ["りんご"])  # みかんを消した形で入れ直す
    ui.set_items("tr", items)
    t = ui.tree("tr")
    assert t.is_open(["野菜"]) and not t.is_open(["野菜", "葉物"]) and not t.is_open(["果物"])
    assert ui.selected_path("tr") == ["野菜", "葉物", "レタス"]
    ui.set_items("tr", ["その他"])  # 選んでいた項目が無くなれば、選択は外れる
    assert ui.selected_path("tr") is None
    settle(root)
    assert got == []


# --- 開く・閉じる・消す ---------------------------------------------------------------


def test_open_close_and_remove(root):
    ui = build(root)
    ui.set_items("tr", FRUITS)
    t = ui.tree("tr")
    t.open(["野菜", "葉物"])  # 親も開く
    assert t.is_open(["野菜"]) and t.is_open(["野菜", "葉物"])
    t.close(["野菜"])
    assert not t.is_open(["野菜"])
    t.open_all()
    assert all(t.is_open(p) for p in (["果物"], ["野菜"], ["野菜", "葉物"]))
    t.close_all()
    assert not t.is_open(["野菜", "葉物"])

    t.remove(["野菜", "葉物"])  # 子も一緒に消える
    assert ui.items_of("tr")[1] == ("野菜", ["にんじん"])
    ui.set("tr", "りんご")
    t.remove()  # 省くと、選んでいる項目
    assert ui.items_of("tr")[0] == ("果物", ["みかん"]) and ui.selected_path("tr") is None
    t.remove()  # 選んでいなければ何もしない
    with pytest.raises(ValueError, match="その項目がありません"):
        t.open(["果物", "ぶどう"])


def test_remove_selected_among_same_texts(root):
    """同じ文字の項目が並んでいても、選んでいるほうを消す（値で区別できる）"""
    ui = build(root)
    ui.set_items("tr", [{"text": "佐藤", "value": "A001"}, {"text": "佐藤", "value": "A002"}])
    t = ui.tree("tr")
    t._select_iid(t.tree.get_children("")[1])
    assert t.selected_value == "A002"
    t.remove()
    assert ui.items_of("tr") == [{"text": "佐藤", "value": "A001"}]


# --- マウス --------------------------------------------------------------------
# Tk のイベントは表示していない画面には届かないので、マウスの処理（on_right・on_double）を
# 直接呼ぶ。
# マウスの位置 y にある項目は、identify_row を置き換えて決める


def at(monkeypatch, t, path):
    """マウスが項目 path の上にあることにして、その y（使わない）を返す"""
    iid = t._find(path) if path else ""
    monkeypatch.setattr(t.tree, "identify_row", lambda y: iid)
    return types.SimpleNamespace(x=10, y=5)


def test_right_click_selects_the_item_first(root, monkeypatch):
    h, got = calls()
    ui = build(root, handlers=h)
    ui.set_items("tr", FRUITS)
    t = ui.tree("tr")
    ui.set("tr", "りんご")
    t.on_right(at(monkeypatch, t, ["野菜"]))
    settle(root)
    assert got == [
        ("on_tr_right", ["野菜"])
    ]  # 右クリックした項目を選んでから呼ぶ（on_tr は呼ばない）
    t.on_right(at(monkeypatch, t, None))  # 項目の無い所: 選択を外して呼ぶ
    settle(root)
    assert got[-1] == ("on_tr_right", None)

    ui.disable("tr")
    t.on_right(at(monkeypatch, t, ["果物"]))
    assert len(got) == 2  # 使えないときは呼ばない
    seq = "<ButtonPress-2>" if t.tk.call("tk", "windowingsystem") == "aqua" else "<ButtonPress-3>"
    assert t.tree.bind(seq)  # 右ボタンに結び付けてある


def test_double_click_calls_handler_on_items_only(root, monkeypatch):
    h, got = calls()
    ui = build(root, handlers=h)
    ui.set_items("tr", FRUITS)
    t = ui.tree("tr")
    t.on_double(at(monkeypatch, t, ["その他"]))
    t.on_double(at(monkeypatch, t, None))  # 項目の無い所
    assert [n for n, _ in got] == ["on_tr_double"]
    assert t.tree.bind("<Double-Button-1>")


# --- 使えなくする・まとめて読み書き -----------------------------------------------------


def test_disable_and_values(root):
    ui = build(root)
    ui.set_items("tr", FRUITS)
    ui.disable("tr")
    assert "disabled" in ui.tree("tr").tree.state()
    ui.set("tr", "にんじん")  # 使えなくても、プログラムからは選べる
    assert ui.get("tr") == "にんじん"
    ui.enable("tr")
    assert ui.values()["tr"] == "にんじん"
    ui.set_values({"tr": "りんご"})
    assert ui.selected_path("tr") == ["果物", "りんご"]


def test_tree_accessor_only_for_trees(root):
    panel = {"cols": 4, "rows": 2, "widgets": [
        {"id": "name", "type": "entry", "text": "", "x": 0, "y": 0, "w": 3, "h": 1},
    ]}  # fmt: skip
    ui = UI(root)
    widgets.build_panel(root, panel, 32, ui, None)
    with pytest.raises(TypeError, match="ui.tree はツリーだけ"):
        ui.tree("name")


def test_core_knows_the_tree():
    assert core.WIDGET_TYPES["tree"][:3] == ("ツリー", 3, 3)
    stub = core.handler_stub({"id": "files", "type": "tree", "text": ""})
    assert 'ui.selected_path("files")' in stub
    assert "on_files_right(ui)" in stub and "on_files_double(ui)" in stub


# --- 開いたときに読む（on_<id>_open） ----------------------------------------------------
def user_opens(t, path):
    """使う人が項目を開いたのと同じ道筋で開く（Tk の ▷・ダブルクリック・→ キーが呼ぶ処理）"""
    t.tree.tk.call("ttk::treeview::OpenItem", t.tree, t._find(path))


def lazy_handlers(got, contents):
    """開かれた項目の子を contents[パスのタプル] で入れる on_tr_open"""

    def on_tr_open(ui):
        t = ui.tree("tr")
        got.append((t.opened_path, t.opened_value))
        t.set_children(t.opened_path, contents[tuple(t.opened_path)])

    return types.SimpleNamespace(on_tr_open=on_tr_open)


def test_lazy_items_are_loaded_when_the_user_opens_them(root):
    got = []
    contents = {("写真",): [("2026", None), "a.png"], ("写真", "2026"): ["旅行.png"]}
    ui = build(root, handlers=lazy_handlers(got, contents))
    ui.set_items("tr", [{"text": "写真", "value": "/p", "children": None}, ("空", [])])
    t = ui.tree("tr")
    assert ui.items_of("tr") == [{"text": "写真", "value": "/p", "children": None}, "空"]
    assert len(t.tree.get_children(t._find(["写真"]))) == 1  # 開ける印（▷）を出す仮の子
    assert not t.is_loaded(["写真"]) and t.opened_path is None

    user_opens(t, ["写真"])
    assert got == [(["写真"], "/p")]
    assert t.is_loaded(["写真"]) and t.is_open(["写真"])
    assert ui.items_of("tr")[0]["children"] == [("2026", None), "a.png"]

    user_opens(t, ["写真", "2026"])  # 読んだ中の「あとで読む」項目も
    assert ui.items_of("tr")[0]["children"][0] == ("2026", ["旅行.png"])

    t.close(["写真"])
    contents[("写真",)] = [("2026", None), "a.png", "b.png"]  # フォルダの中身が変わった
    t.open(["写真", "2026"])
    user_opens(t, ["写真"])  # 開くたびに呼ぶ（読み直せる）
    assert len(got) == 3
    # 「2026」は「あとで読む」で入れ直されたが、もう読んであったので、中身も開き具合も残る
    assert t.is_open(["写真", "2026"]) and t.is_loaded(["写真", "2026"])
    assert [c if isinstance(c, str) else c[0] for c in ui.items_of("tr")[0]["children"]] == [
        "2026", "a.png", "b.png",
    ]  # fmt: skip


def test_set_children_keeps_open_and_selection_below(root):
    got = []
    ui = build(root, handlers=lazy_handlers(got, {}))
    ui.set_items("tr", [("親", [("子", ["孫"]), "子2"])])
    t = ui.tree("tr")
    t.open(["親", "子"])
    ui.set("tr", ["親", "子", "孫"])
    t.set_children(["親"], [("子", ["孫", "孫2"]), "子3"])
    assert t.is_open(["親", "子"]) and ui.selected_path("tr") == ["親", "子", "孫"]
    assert ui.items_of("tr") == [("親", [("子", ["孫", "孫2"]), "子3"])]
    with pytest.raises(ValueError, match="その項目がありません"):
        t.set_children(["無い"], [])
    with pytest.raises(ValueError, match="リストで"):
        t.set_children(["親"], "子")


def test_program_opens_do_not_call_the_handler(root):
    got = []
    ui = build(root, handlers=lazy_handlers(got, {("写真",): ["a.png"]}))
    ui.set_items("tr", [("写真", None), ("果物", ["りんご"])])
    t = ui.tree("tr")
    # プログラムから開いても呼ばない（ui.set で on_<id> を呼ばないのと同じ）ので、
    # まだ読んでいない項目を開こうとすると、先に中身を入れるよう知らせる
    with pytest.raises(ValueError, match="set_children で中身を入れてから"):
        t.open(["写真"])
    t.open_all()  # まだ読んでいない項目は開かない
    assert got == [] and not t.is_loaded(["写真"]) and t.is_open(["果物"])
    t.set_children(["写真"], ["a.png"])
    t.open(["写真"])
    assert t.is_open(["写真"]) and got == []
    t.close_all()
    t.open_all()  # 中身を入れたあとは、ほかの項目と同じく開く
    assert t.is_open(["写真"])
    t.remove(["写真"])
    assert ui.items_of("tr") == [("果物", ["りんご"])]
    ui.set_items("tr", [("写真", None)])
    t.remove(["写真"])  # 読んでいない項目も消せる
    assert ui.items_of("tr") == []


def test_reloading_keeps_what_was_loaded(root):
    """読み直しで「あとで読む」（None）を入れても、もう読んであった中身と開き具合は残る"""
    got = []
    contents = {("写真",): [("2026", None)], ("写真", "2026"): ["旅行.png"]}
    ui = build(root, handlers=lazy_handlers(got, contents))
    ui.set_items("tr", [("写真", None), ("音楽", None)])
    t = ui.tree("tr")
    user_opens(t, ["写真"])
    user_opens(t, ["写真", "2026"])
    ui.set_items("tr", [("写真", None), ("音楽", None), "新しい.txt"])  # 一番上だけ読み直した
    assert t.is_open(["写真"]) and t.is_open(["写真", "2026"])
    assert ui.items_of("tr") == [
        ("写真", [("2026", ["旅行.png"])]), ("音楽", None), "新しい.txt",
    ]  # fmt: skip

    # 値（フォルダのフルパスなど）が変わったら、読んであった中身は残さない（古いものを見せない）
    ui.set_items("tr", [{"text": "写真", "value": "/新しい", "children": None}])
    assert ui.items_of("tr") == [{"text": "写真", "value": "/新しい", "children": None}]
    assert not t.is_open(["写真"])


def test_lazy_items_need_the_open_handler(root):
    ui = build(root)  # on_tr_open が無い
    with pytest.raises(ValueError, match="on_tr_open"):
        ui.set_items("tr", [("写真", None)])
    assert ui.items_of("tr") == []


def test_open_event_is_known():
    stub = core.handler_stub({"id": "files", "type": "tree", "text": ""})
    assert "on_files_open(ui)" in stub


# --- アイコン ---------------------------------------------------------------------------
def test_icons_are_shown_and_read_back(root):
    # アイコンのファイル名は、レイアウトのファイルからの相対パスでもよい
    ui = build(root, layout_path=str(EXAMPLES / "apps" / "files" / "files.json"))
    items = [
        {"text": "メモ", "icon": "icons/folder.png", "children": [
            {"text": "a.txt", "value": 1, "icon": "icons/file.png"},
            {"text": "b.txt", "icon": "icons/file.png"},
        ]},
        "アイコンなし",
    ]  # fmt: skip
    ui.set_items("tr", items)
    assert ui.items_of("tr") == items
    t = ui.tree("tr")
    assert t.tree.item(t._find(["メモ", "a.txt"]), "image")  # 文字の左に出している
    assert not t.tree.item(t._find(["アイコンなし"]), "image")
    assert len(t._icons) == 2  # 同じ画像は 1 度だけ読む
    icon = next(iter(t._icons.values()))
    assert (icon.width(), icon.height()) == (16 + widgets.ICON_GAP, 16)  # 文字との間を空ける
    assert icon.transparency_get(16 + widgets.ICON_GAP - 1, 8)  # 足したすき間は透明
    ui.set_items("tr", items)
    assert len(t._icons) == 2


def test_bad_icons_are_reported_and_nothing_changes(root):
    ui = build(root)
    ui.set_items("tr", ["元の項目"])
    with pytest.raises(ValueError, match="画像のファイルがありません: 無い.png"):
        ui.set_items("tr", [{"text": "a", "icon": "無い.png"}])
    with pytest.raises(ValueError, match="画像として読めません"):
        ui.set_items("tr", [{"text": "a", "icon": str(EXAMPLES / "apps" / "files" / "files.json")}])
    with pytest.raises(ValueError, match='"icon" は、画像のファイル名に'):
        ui.set_items("tr", [{"text": "a", "icon": 3}])
    assert ui.items_of("tr") == ["元の項目"]


def test_tall_icons_make_rows_taller(root):
    ui = build(root)
    t = ui.tree("tr")
    before = ttk.Style(root).lookup("Treeview", "rowheight")
    ui.set_items("tr", [{"text": "小さい", "icon": str(ICONS / "file.png")}])
    # 16×16 で行を高くするかは、OS の見た目しだい（Linux はそのまま、Windows は少し高くする）。
    # 高くするときは、このツリーだけの見た目にして、アイコンが切れないようにする
    style = t.tree.cget("style")
    if style not in ("", "Treeview"):
        assert style.startswith("Hougan")
        assert int(ttk.Style(root).lookup(style, "rowheight")) >= 16
    assert ttk.Style(root).lookup("Treeview", "rowheight") == before  # ほかのツリーは変えない
    sun = EXAMPLES / "widgets" / "image" / "images" / "sun.png"  # 96×96
    ui.set_items("tr", [{"text": "大きい", "icon": str(sun)}])
    style = t.tree.cget("style")
    assert style.startswith("Hougan")  # このツリーだけ、行を高くする
    assert int(ttk.Style(root).lookup(style, "rowheight")) >= 96
    assert ttk.Style(root).lookup("Treeview", "rowheight") == before
