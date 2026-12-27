"""キャンバス（canvas）のテスト。画面は withdraw したまま（ウィンドウを出さない）。
マウスのイベントは表示していない画面には届かないので、マウスの処理（CanvasArea._on_mouse）を
直接呼ぶ（本物のマウスのイベントを送るテストだけは画面に出す）。画面が無い環境ではスキップする。"""

import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, menu, screen, widgets
from hougan import errors as error_mod
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def panel_of(text="", cols=8, rows=6):
    return {
        "cols": cols,
        "rows": rows,
        "widgets": [{"id": "cv", "type": "canvas", "text": text, "x": 0, "y": 0, "w": 6, "h": 5}],
    }


def build(root, panel, handlers=None, layout_path=None):
    ui = UI(root, layout_path=layout_path)
    widgets.build_panel(root, panel, 32, ui, handlers)
    root.update_idletasks()
    return ui


def kinds(cv):
    return [cv.tk.type(i) for i in cv.tk.find_all()]


# --- 描く -----------------------------------------------------------------


def test_draw_and_clear(root):
    cv = build(root, panel_of()).canvas("cv")
    line = cv.line(0, 0, 10, 10, 20, 0, color="red", width=3)
    cv.rect(1, 1, 5, 5, fill="blue")
    cv.oval(1, 1, 5, 5)
    cv.text(3, 3, 123, size=20, anchor="center")
    assert kinds(cv) == ["line", "rectangle", "oval", "text"]
    assert cv.tk.coords(line) == [0, 0, 10, 10, 20, 0]  # 折れ線
    assert cv.tk.itemcget(line, "fill") == "red"
    cv.move(line, 5, 1)
    assert cv.tk.coords(line)[:2] == [5, 1]
    cv.delete(line)
    assert kinds(cv) == ["rectangle", "oval", "text"]
    cv.clear()
    assert kinds(cv) == []


def test_image_relative_to_layout(root):
    # 画像はサンプルのもの（96×96）を使う。Windows の Tk は、PNG を書き出す（PhotoImage.write）と
    # 落ちたり止まったりすることがあるので、テストで画像を作らない
    ui = build(root, panel_of(), layout_path=str(EXAMPLES / "widgets" / "image" / "image.json"))
    cv = ui.canvas("cv")
    item = cv.image(0, 0, "images/sun.png")
    assert kinds(cv) == ["image"]
    assert cv._images[item].width() == 96  # 画像を持ち続ける（持たないと消える）
    cv.clear()
    assert cv._images == {}


def test_size_and_background(root):
    ui = build(root, panel_of("#ffeecc"))
    cv = ui.canvas("cv")
    assert cv.tk.cget("bg") == "#ffeecc"
    assert cv.size == (6 * 32 - 2 * widgets.PAD, 5 * 32 - 2 * widgets.PAD)


def test_bad_background_falls_back_to_white(root):
    cv = build(root, panel_of("色ではない")).canvas("cv")
    assert cv.tk.cget("bg") == "white"


# --- マウス -----------------------------------------------------------------


def recorder(calls):
    def make(name):
        return lambda ui: calls.append((name, ui.canvas("cv").prev_mouse, ui.canvas("cv").mouse))

    return types.SimpleNamespace(
        on_cv=make("press"), on_cv_drag=make("drag"), on_cv_release=make("release")
    )


def test_mouse_calls_handlers_with_positions(root):
    calls = []
    cv = build(root, panel_of(), recorder(calls)).canvas("cv")
    cv._on_mouse("", 10, 20)
    cv._on_mouse("drag", 15, 25)
    cv._on_mouse("drag", 18, 30)
    cv._on_mouse("release", 18, 30)
    assert calls == [
        ("press", (10, 20), (10, 20)),  # 押したときは、1 つ前の位置も同じ
        ("drag", (10, 20), (15, 25)),
        ("drag", (15, 25), (18, 30)),
        ("release", (18, 30), (18, 30)),
    ]


def test_disabled_canvas_ignores_mouse(root):
    calls = []
    ui = build(root, panel_of(), recorder(calls))
    ui.disable("cv")
    ui.canvas("cv")._on_mouse("", 1, 1)
    assert calls == []
    ui.enable("cv")
    ui.canvas("cv")._on_mouse("", 1, 1)
    assert len(calls) == 1


def test_more_mouse_events(root):
    """ダブルクリック・右ボタン・ボタンを押さずに動かす"""
    calls = []
    rec = lambda name: lambda ui: calls.append((name, ui.canvas("cv").mouse))  # noqa: E731
    handlers = types.SimpleNamespace(
        on_cv_double=rec("double"), on_cv_right=rec("right"), on_cv_move=rec("move")
    )
    cv = build(root, panel_of(), handlers).canvas("cv")
    cv._on_mouse("move", 1, 2)
    cv._on_mouse("move", 3, 4)
    assert cv.prev_mouse == (1, 2)
    cv._on_mouse("double", 5, 6)
    cv._on_mouse("right", 7, 8)
    assert cv.prev_mouse == (7, 8)  # 右ボタンも、押したときは 1 つ前の位置が同じ
    assert calls == [("move", (1, 2)), ("move", (3, 4)), ("double", (5, 6)), ("right", (7, 8))]


def test_modifier_keys(root):
    cv = build(root, panel_of()).canvas("cv")
    cv._on_mouse("", 1, 1, state=0x1)
    assert (cv.shift, cv.ctrl, cv.alt) == (True, False, False)
    ctrl = 0x8 if root.tk.call("tk", "windowingsystem") == "aqua" else 0x4
    cv._on_mouse("", 1, 1, state=ctrl | 0x1)
    assert (cv.shift, cv.ctrl) == (True, True)
    cv._on_mouse("", 1, 1)
    assert (cv.shift, cv.ctrl, cv.alt) == (False, False, False)


def test_wheel_calls_handler_and_stops_scrolling(root):
    calls = []
    handlers = types.SimpleNamespace(on_cv_wheel=lambda ui: calls.append(ui.canvas("cv").wheel))
    cv = build(root, panel_of(), handlers).canvas("cv")
    assert cv._on_wheel(3, 4, 1) == "break"  # 画面のスクロールには渡さない
    assert cv._on_wheel(3, 4, -1, state=0x1) == "break"
    assert calls == [1, -1]
    assert cv.mouse == (3, 4) and cv.shift


def test_wheel_without_handler_scrolls_screen(root):
    cv = build(root, panel_of(), types.SimpleNamespace()).canvas("cv")
    assert cv._on_wheel(3, 4, 1) is None  # on_cv_wheel が無ければ画面のスクロールに任せる
    assert cv.wheel == 0


def test_disabled_canvas_ignores_new_events(root):
    calls = []
    handlers = types.SimpleNamespace(
        on_cv_wheel=lambda ui: calls.append("wheel"), on_cv_move=lambda ui: calls.append("move")
    )
    ui = build(root, panel_of(), handlers)
    ui.disable("cv")
    cv = ui.canvas("cv")
    assert cv._on_wheel(1, 1, 1) is None
    cv._on_mouse("move", 1, 1)
    assert calls == []


def test_pressing_canvas_takes_key_focus(root, monkeypatch):
    """ボタンを押すと、キャンバスにカーソルを移す（Delete などの on_key_<キー> が呼ばれるように）。
    表示していない画面ではカーソルは移らないので、focus_set が呼ばれたことを確かめる"""
    ui = build(root, panel_of())
    cv = ui.canvas("cv")
    focused = []
    monkeypatch.setattr(cv.tk, "focus_set", lambda: focused.append(True))
    for event in ("move", "drag", "release"):  # 押していないとき・押したあとの動きでは移さない
        cv._on_mouse(event, 1, 1)
    assert cv._on_wheel(1, 1, 1) is None
    assert focused == []
    for event in ("", "double", "right"):
        cv._on_mouse(event, 1, 1)
    assert len(focused) == 3
    ui.disable("cv")
    cv._on_mouse("", 1, 1)  # 使えなくしていれば移さない
    assert len(focused) == 3
    # キャンバスにカーソルがあれば、修飾キーの無いキー（Delete など）も呼ばれる
    assert menu.fires_on(menu.parse_key("Delete"), cv.tk.winfo_class())


def test_mouse_events_are_bound(root):
    """新しいマウスのイベントが、キャンバスに結び付いている（本物のイベントは画面に出さないと届かない）"""
    c = build(root, panel_of()).canvas("cv").tk
    right = "<Button-2>" if root.tk.call("tk", "windowingsystem") == "aqua" else "<Button-3>"
    for seq in ("<Double-Button-1>", right, "<Motion>", "<MouseWheel>", "<Button-4>", "<Button-5>"):
        assert c.bind(seq), seq


@pytest.mark.window
def test_real_mouse_events_reach_handlers(root):
    """本物のマウスのイベントでも呼ばれる（表示していないと届かないので、画面に出す）"""
    calls = []
    ui = build(root, panel_of(), recorder(calls))
    root.geometry("300x250")
    root.deiconify()
    root.update()
    c = ui.canvas("cv").tk
    c.event_generate("<ButtonPress-1>", x=5, y=6)
    c.event_generate("<B1-Motion>", x=7, y=8, state=0x100)  # 0x100: 左ボタンを押している
    c.event_generate("<ButtonRelease-1>", x=7, y=8)
    root.update()
    assert [name for name, _, _ in calls] == ["press", "drag", "release"]
    assert calls[1][2] == (7, 8)


# --- 描いたものを扱う ---------------------------------------------------------


def test_coords_bbox_kind_and_move_to(root):
    cv = build(root, panel_of()).canvas("cv")
    r = cv.rect(10, 10, 30, 20, width=0)
    assert cv.coords(r) == [10, 10, 30, 20]
    cv.coords(r, 0, 0, 40, 40)  # 大きさを変える
    assert cv.coords(r) == [0, 0, 40, 40]
    cv.move_to(r, 50, 60)
    assert cv.bbox(r)[:2] == (50, 60)
    others = (cv.line(0, 0, 1, 1), cv.oval(0, 0, 1, 1), cv.text(0, 0, "a"))
    assert [cv.kind(i) for i in (r, *others)] == ["rect", "line", "oval", "text"]
    assert cv.kind(9999) is None and cv.bbox(9999) is None


def test_item_at_and_items_in(root):
    cv = build(root, panel_of()).canvas("cv")
    back = cv.rect(0, 0, 100, 100, fill="white")
    front = cv.rect(20, 20, 40, 40, fill="red")
    frame = cv.rect(60, 60, 80, 80)  # 中を塗らない
    assert cv.item_at(30, 30) == front  # 手前のもの
    assert cv.items_at(30, 30) == [front, back]
    assert cv.item_at(70, 70) == back  # 塗っていない四角の中は、枠の線の上でないので当たらない
    assert cv.item_at(60, 70) == frame
    assert cv.item_at(500, 500) is None
    assert cv.items_in(50, 50, 10, 10) == [front]  # 角の順はどちらでもよい
    cv.to_back(front)
    assert cv.item_at(30, 30) == back
    cv.to_front(front)
    assert cv.item_at(30, 30) == front


def test_change_and_style(root):
    cv = build(root, panel_of()).canvas("cv")
    r = cv.rect(0, 0, 10, 10)
    t = cv.text(0, 0, "あ")
    line = cv.line(0, 0, 5, 5)
    cv.change(r, color="red", fill="blue", width=3)
    cv.change(t, color="green", text="い", size=20)
    cv.change(line, color="red", fill="blue")  # 線に fill は無いので変えない
    assert cv.style(r) == {"color": "red", "fill": "blue", "width": 3.0, "dash": False}
    assert cv.style(t) == {"color": "green", "text": "い", "size": 20}
    assert cv.style(line) == {"color": "red", "width": 2.0, "dash": False}


def test_text_wraps_at_width_and_follows_zoom(root):
    cv = build(root, panel_of()).canvas("cv")
    t = cv.text(0, 0, "あいうえお" * 10, width=60)
    assert float(cv.tk.itemcget(t, "width")) == 60
    cv.set_zoom(2)
    assert float(cv.tk.itemcget(t, "width")) == 120  # 拡大すると、折り返す幅も広がる
    plain = cv.text(0, 0, "a")
    assert float(cv.tk.itemcget(plain, "width")) == 0  # 書かなければ折り返さない


def test_text_family_and_bold_follow_zoom_and_change(root):
    from tkinter import font as tkfont

    cv = build(root, panel_of()).canvas("cv")
    family = tkfont.families(root)[0]  # 入っている書体のどれか
    t = cv.text(0, 0, "あ", size=10, family=family, bold=True)

    def font():
        return tkfont.Font(root=root, font=cv.tk.itemcget(t, "font")).actual()

    assert (font()["family"], font()["size"], font()["weight"]) == (family, 10, "bold")
    cv.set_zoom(2)
    assert (font()["family"], font()["size"], font()["weight"]) == (family, 20, "bold")
    cv.change(t, size=6)  # 大きさを変えても、書体・太字は保つ
    assert (font()["family"], font()["size"], font()["weight"]) == (family, 12, "bold")
    assert cv.style(t) == {
        "color": "black",
        "text": "あ",
        "size": 6,
        "family": family,
        "bold": True,
    }
    plain = cv.text(0, 0, "a", size=5)
    assert cv.style(plain) == {"color": "black", "text": "a", "size": 5}  # 書かなければ今までどおり
    unknown = cv.text(0, 0, "a", family="無い書体 XYZ")  # 無い書体でも書ける（既定の書体で）
    assert cv.tk.itemcget(unknown, "text") == "a"


def test_dash(root):
    cv = build(root, panel_of()).canvas("cv")
    line = cv.line(0, 0, 50, 0, dash=True)
    box = cv.rect(0, 0, 10, 10, dash=(6, 2, 2, 2))
    ring = cv.oval(0, 0, 10, 10)
    assert cv.style(line)["dash"] == (4, 3)  # True は (4, 3)
    assert cv.style(box)["dash"] == (6, 2, 2, 2)
    assert cv.style(ring)["dash"] is False
    assert cv.tk.itemcget(line, "capstyle") == "butt"  # 丸い端だと、すき間が埋まる
    assert str(cv.tk.itemcget(ring, "dash")) == ""
    cv.change(ring, dash=True)
    cv.change(line, dash=False)  # 実線に戻す
    assert cv.style(ring)["dash"] == (4, 3)
    assert cv.style(line)["dash"] is False
    assert cv.tk.itemcget(line, "capstyle") == "round"
    cv.change(box, color="red")  # dash を書かなければ、破線のまま
    assert cv.style(box)["dash"] == (6, 2, 2, 2)


def test_dash_follows_zoom(root):
    cv = build(root, panel_of()).canvas("cv")
    box = cv.rect(0, 0, 10, 10, dash=(4, 3))
    cv.set_zoom(2)
    assert [int(v) for v in cv.tk.itemcget(box, "dash").split()] == [8, 6]
    assert cv.style(box)["dash"] == (4, 3)  # style は等倍の長さ
    cv.set_zoom(0.1)
    assert [int(v) for v in cv.tk.itemcget(box, "dash").split()] == [1, 1]  # 1 より短くしない
    late = cv.line(0, 0, 10, 0, dash=(10, 5))  # 拡大中に描いたものも倍率に合う
    assert [int(v) for v in cv.tk.itemcget(late, "dash").split()] == [1, 1]


@pytest.mark.parametrize(
    ("dash", "error"),
    [
        ("-", TypeError),
        (3, TypeError),
        ((), ValueError),
        ((4,), ValueError),
        ((4, 0), ValueError),
        ((4, 300), ValueError),
        ((True, 2), ValueError),
    ],
)
def test_bad_dash(root, dash, error):
    cv = build(root, panel_of()).canvas("cv")
    with pytest.raises(error, match="dash は"):
        cv.line(0, 0, 10, 0, dash=dash)


def test_tags(root):
    # 画像はサンプルのものを使う（test_image_relative_to_layout と同じ理由）
    ui = build(root, panel_of(), layout_path=str(EXAMPLES / "widgets" / "image" / "image.json"))
    cv = ui.canvas("cv")
    a = cv.rect(0, 0, 10, 10, tag="box")
    b = cv.oval(0, 0, 10, 10, tag=["box", "round"])
    pic = cv.image(0, 0, "images/sun.png", tag="box")
    other = cv.line(0, 0, 5, 5)
    assert cv.items("box") == [a, b, pic]
    assert cv.tags_of(b) == ["box", "round"]
    cv.move("box", 5, 0)  # 名札のもの全部
    assert cv.coords(a)[0] == 5 and cv.coords(other)[0] == 0
    cv.change("box", color="red")
    assert cv.style(a)["color"] == "red" and cv.style(b)["color"] == "red"
    cv.add_tag(other, "sel")
    cv.remove_tag(a, "box")
    assert cv.items("sel") == [other] and cv.items("box") == [b, pic]
    cv.delete("box")
    assert cv.items() == [a, other]
    assert cv._images == {}  # 消した画像は持たない


# --- 値・エラー・そのほか -----------------------------------------------------


def test_canvas_has_no_value(root):
    ui = build(root, panel_of())
    with pytest.raises(error_mod.NoValueError, match=r'ui.canvas\("cv"\) を使ってください'):
        ui.get("cv")
    assert "cv" not in ui.values()


def test_canvas_on_other_widget_is_error(root):
    ui = UI(root)
    widgets.build_panel(
        root,
        {"cols": 4, "rows": 2, "widgets": [
            {"id": "b", "type": "button", "text": "", "x": 0, "y": 0, "w": 2, "h": 1},
        ]},
        32,
        ui,
        None,
    )  # fmt: skip
    with pytest.raises(TypeError, match="キャンバスだけ"):
        ui.canvas("b")


def test_hide_canvas(root):
    ui = build(root, panel_of())
    ui.hide("cv")
    assert ui.outer["cv"].place_info() == {}


def test_handler_stub_and_check():
    wd = {"id": "cv", "type": "canvas", "text": "", "x": 0, "y": 0, "w": 3, "h": 3}
    stub = core.handler_stub(wd)
    assert stub.startswith("def on_cv(ui):")
    assert "on_cv_drag(ui)" in stub and "on_cv_release(ui)" in stub
    compile(stub, "stub", "exec")
    doc = core.new_doc()
    doc["panel"]["widgets"].append(wd)
    names = ["on_cv", "on_cv_drag", "on_cv_release", "on_cv_change"]
    assert screen.check_handler_names(names, doc) == [
        "on_cv_change: 'cv' はキャンバスなので呼ばれません（_change は 入力欄・複数行入力 だけ）"
    ]


# --- サンプル -------------------------------------------------------------


def test_paint_example(root, open_example, monkeypatch):
    ui, handlers = open_example("canvas/paint")
    root.update_idletasks()
    cv = ui.canvas("paper")
    cv._on_mouse("", 10, 10)  # 点
    cv._on_mouse("drag", 20, 10)  # 線
    assert kinds(cv) == ["oval", "line"]
    ui.set("color", "赤")
    ui.set("stamp", True)
    cv._on_mouse("", 50, 50)  # スタンプ
    cv._on_mouse("drag", 60, 60)  # スタンプのときは線を引かない
    assert kinds(cv) == ["oval", "line", "oval"]
    assert cv.tk.itemcget(cv.tk.find_all()[-1], "fill") == "#d22"
    monkeypatch.setattr(UI, "confirm", lambda self, message, title="確認": True)
    handlers.on_clear(ui)
    assert kinds(cv) == []


def test_closing_window_with_canvas_has_no_error(make_root):
    """画面を閉じたときの後片付けで、キャンバスの窓口を Tk の変数と取り違えない"""
    r = make_root()
    r.withdraw()
    errors_seen = []
    r.report_callback_exception = lambda typ, exc, tb: errors_seen.append(exc)
    build(r, panel_of())
    r.destroy()
    assert errors_seen == []


def test_shapes_example(root, open_example, monkeypatch):
    shown = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y, entry="": shown.append(self))
    ui, handlers = open_example("canvas/shapes", popups=True)  # 右クリックメニューも作る
    root.update_idletasks()
    cv = ui.canvas("board")
    rect, oval, text = cv.items("shape")
    assert [cv.kind(i) for i in (rect, oval, text)] == ["rect", "oval", "text"]
    sel = lambda: handlers.state["selected"]  # noqa: E731

    # 四角を押して選び、ドラッグで動かす（印も一緒に動く）
    x0, y0, _, _ = cv.coords(rect)
    cv._on_mouse("", x0 + 5, y0 + 5)
    assert sel() == [rect]
    mark = cv.bbox("mark")
    cv._on_mouse("drag", x0 + 15, y0 + 25)
    cv._on_mouse("release", x0 + 15, y0 + 25)
    assert cv.coords(rect)[:2] == [x0 + 10, y0 + 20]
    assert cv.bbox("mark")[:2] == (mark[0] + 10, mark[1] + 20)

    # Shift で丸を足し、もう一度押して外す
    ox0, oy0, ox1, oy1 = cv.coords(oval)
    center = (ox0 + 12, (oy0 + oy1) / 2)  # 丸の中で、文字に重ならない所
    cv._on_mouse("", *center, state=0x1)
    cv._on_mouse("release", *center, state=0x1)
    assert sel() == [rect, oval]
    cv._on_mouse("", *center, state=0x1)
    cv._on_mouse("release", *center, state=0x1)
    assert sel() == [rect]

    # 何も無い所から範囲で選ぶ
    cv._on_mouse("", 400, 300)
    assert sel() == []
    cv._on_mouse("drag", 0, 0)
    assert cv.items("band")
    cv._on_mouse("release", 0, 0)
    assert cv.items("band") == []
    assert sorted(sel()) == sorted([rect, oval, text])

    # 右クリックでメニューを出し、「今の色で塗る」を選ぶ（選んでいる 3 つとも塗る）
    ui.set("color", "青")
    cv._on_mouse("right", *center)
    assert shown == [ui._popups["shape_menu"]]
    assert sorted(sel()) == sorted([rect, oval, text])  # 選んでいる図形なら、選択はそのまま
    ui.items["menu_paint"][1].invoke()
    assert cv.style(oval)["fill"] == "#69c" and cv.style(text)["color"] == "#69c"
    # 選んでいない図形を右クリックすると、それだけを選ぶ
    handlers.select(ui, [rect])
    cv._on_mouse("right", *center)
    assert sel() == [oval] and len(shown) == 2
    cv._on_mouse("right", 400, 300)  # 何も無い所では出さない
    assert len(shown) == 2

    # ホイールで大きくする
    w = cv.bbox(oval)[2] - cv.bbox(oval)[0]
    cv.mouse = center
    assert cv._on_wheel(*center, 1) == "break"
    assert cv.bbox(oval)[2] - cv.bbox(oval)[0] == w + 10

    # 文字をダブルクリックで書き換える
    monkeypatch.setattr(
        UI, "ask_text", lambda self, message, title="入力", initial="": "こんにちは"
    )
    tx, ty = cv.coords(text)
    cv._on_mouse("double", tx + 3, ty + 3)
    assert cv.style(text)["text"] == "こんにちは"

    # マウスを当てると、できることを出す
    cv._on_mouse("move", *center)
    assert ui.get("info").startswith("丸:")

    # 右クリックメニューの「消す」で、選んでいる丸を消す
    ui.items["menu_remove"][1].invoke()
    assert cv.items("shape") == [rect, text] and sel() == []

    # Delete キーで、選んでいる図形を消す
    handlers.select(ui, [rect])
    handlers.on_key_delete(ui)
    assert cv.items("shape") == [text] and sel() == []
    assert cv.items("mark") == []


# --- スクロールと拡大・縮小 ---------------------------------------------------
def test_scroll_area_shows_scrollbars(root):
    ui = build(root, panel_of())
    cv = ui.canvas("cv")
    assert cv.scroll_area is None and cv.zoom == 1
    vbar, hbar = cv._bars
    assert vbar.winfo_manager() == "" and hbar.winfo_manager() == ""  # 決めるまで出さない
    cv.set_scroll_area(1000, 800)
    assert cv.scroll_area == (1000, 800)
    assert [float(v) for v in str(cv.tk.cget("scrollregion")).split()] == [0, 0, 1000, 800]
    assert vbar.winfo_manager() == "grid" and hbar.winfo_manager() == "grid"
    assert isinstance(ui.outer["cv"], tk.Frame) and cv.tk.master is ui.outer["cv"]  # 枠ごと置く
    cv.set_scroll_area(None)
    assert cv.scroll_area is None and str(cv.tk.cget("scrollregion")) == ""
    assert vbar.winfo_manager() == ""
    with pytest.raises(ValueError, match="0 より大きい"):
        cv.set_scroll_area(100)
    with pytest.raises(ValueError, match="0 より大きい"):
        cv.set_scroll_area(0, 100)


def test_scrolled_mouse_and_view_use_drawing_coordinates(root):
    got = []
    h = types.SimpleNamespace(on_cv=lambda ui: got.append(ui.canvas("cv").mouse))
    cv = build(root, panel_of(), h).canvas("cv")
    cv.set_scroll_area(1000, 800)
    cv.scroll_to(300, 200)
    assert cv.view[:2] == (300, 200)
    cv._on_mouse("", 10, 20)  # 画面の中の (10, 20) は、描いたときの (310, 220)
    assert got == [(310, 220)]
    cv.scroll_by(-100, 50)
    assert cv.view[:2] == (200, 250)
    cv.scroll_to(-50, -50)  # 端で止まる
    assert cv.view[:2] == (0, 0)


def test_zoom_scales_drawing_but_keeps_coordinates(root):
    got = []
    h = types.SimpleNamespace(on_cv=lambda ui: got.append(ui.canvas("cv").mouse))
    cv = build(root, panel_of(), h).canvas("cv")
    box = cv.rect(10, 10, 20, 20, fill="red", width=2)
    label = cv.text(60, 60, "あ", size=10)  # 四角から離して置く
    cv.set_zoom(2)
    assert cv.zoom == 2
    assert cv.tk.coords(box) == [20, 20, 40, 40]  # 画面では 2 倍
    assert cv.coords(box) == [10, 10, 20, 20] and cv.bbox(box)[:2] == (9, 9)  # 描いた座標のまま
    assert float(cv.tk.itemcget(box, "width")) == 4  # 線の太さも 2 倍
    assert tk.font.Font(root=root, font=cv.tk.itemcget(label, "font")).actual("size") == 20
    assert cv.style(box)["width"] == 2 and cv.style(label)["size"] == 10
    cv._on_mouse("", 30, 30)
    assert got == [(15, 15)]
    assert cv.item_at(15, 15) == box and cv.items_in(0, 0, 30, 30) == [box]

    later = cv.oval(30, 30, 40, 40, width=3)  # 拡大中に描いても、描いた座標で
    assert cv.tk.coords(later) == [60, 60, 80, 80] and float(cv.tk.itemcget(later, "width")) == 6
    cv.move(box, 5, 0)
    assert cv.coords(box) == [15, 10, 25, 20]
    cv.move_to(box, 0, 0)
    assert cv.bbox(box)[:2] == (0, 0)
    cv.change(box, width=1)
    assert float(cv.tk.itemcget(box, "width")) == 2 and cv.style(box)["width"] == 1

    cv.set_zoom(1)  # 戻すと元どおり
    assert cv.tk.coords(later) == [30, 30, 40, 40] and float(cv.tk.itemcget(later, "width")) == 3
    with pytest.raises(ValueError, match="倍率は 0.1 から 10"):
        cv.set_zoom(20)


def test_zoom_keeps_the_point_in_place(root):
    cv = build(root, panel_of()).canvas("cv")
    cv.set_scroll_area(1000, 1000)
    cv.scroll_to(100, 100)
    cv.set_zoom(2, 150, 150)  # (150, 150) は、見えている左上から 50px の所
    assert cv.view[:2] == (125, 125)  # 拡大のあとも、左上から 50px（= 描いた座標で 25）
    assert [float(v) for v in str(cv.tk.cget("scrollregion")).split()] == [0, 0, 2000, 2000]


def test_zoom_moves_images_without_resizing(root):
    cv = build(root, panel_of(), layout_path=str(EXAMPLES / "widgets" / "image" / "image.json"))
    cv = cv.canvas("cv")
    pic = cv.image(10, 10, "images/sun.png")
    w = cv.bbox(pic)[2] - cv.bbox(pic)[0]
    cv.set_zoom(2)
    assert cv.tk.coords(pic) == [20, 20]
    assert (
        cv.bbox(pic)[2] - cv.bbox(pic)[0] == w / 2
    )  # 画像の大きさは変わらない（描いた座標では半分）


def test_wheel_scrolls_the_canvas_when_area_is_set(root):
    cv = build(root, panel_of()).canvas("cv")
    assert cv._on_wheel(5, 5, -1) is None  # 範囲を決めていなければ、画面のスクロールに任せる
    cv.set_scroll_area(1000, 1000)
    assert cv._on_wheel(5, 5, -1) == "break"  # 手前に回すと下へ
    assert cv.view[1] > 0 and cv.view[0] == 0
    assert cv._on_wheel(5, 5, -1, state=0x1) == "break"  # Shift で横へ
    assert cv.view[0] > 0


def test_wheel_handler_wins_over_scrolling(root):
    got = []
    h = types.SimpleNamespace(on_cv_wheel=lambda ui: got.append(ui.canvas("cv").wheel))
    cv = build(root, panel_of(), h).canvas("cv")
    cv.set_scroll_area(1000, 1000)
    assert cv._on_wheel(5, 5, -1) == "break"
    assert got == [-1] and cv.view[:2] == (0, 0)  # on_cv_wheel が呼ばれ、スクロールはしない


def test_wheel_handler_can_scroll_as_usual(root):
    """on_cv_wheel の中で cv.scroll_wheel() を呼ぶと、ふだんどおりスクロールする"""

    def on_cv_wheel(ui):
        cv = ui.canvas("cv")
        if cv.ctrl:
            cv.set_zoom(2)
        else:
            cv.scroll_wheel()

    cv = build(root, panel_of(), types.SimpleNamespace(on_cv_wheel=on_cv_wheel)).canvas("cv")
    cv.scroll_wheel()  # まだ回していない: 何もしない
    assert cv.view[:2] == (0, 0)
    cv._on_wheel(5, 5, -1)  # 範囲を決めていない: スクロールしない
    assert cv.view[:2] == (0, 0)
    cv.set_scroll_area(1000, 1000)
    cv._on_wheel(5, 5, -1)
    assert cv.view[1] > 0 and cv.view[0] == 0
    cv._on_wheel(5, 5, -1, state=0x1)  # Shift で横へ
    assert cv.view[0] > 0
    ctrl = 0x8 if root.tk.call("tk", "windowingsystem") == "aqua" else 0x4  # macOS は ⌘
    cv._on_wheel(5, 5, 1, state=ctrl)  # Ctrl: 拡大して、スクロールはしない
    assert cv.zoom == 2


def test_image_errors(root, tmp_path):
    cv = build(root, panel_of(), layout_path=str(tmp_path / "x.json")).canvas("cv")
    with pytest.raises(FileNotFoundError):  # 無いファイル（入門向けのエラーの説明が付く）
        cv.image(0, 0, "nothing.png")
    (tmp_path / "notes.png").write_text("画像ではない", encoding="utf-8")
    with pytest.raises(tk.TclError):  # 画像として読めない
        cv.image(0, 0, "notes.png")
    assert cv.items() == [] and cv._images == {}


def test_load_photo_reads_the_file_in_python(root, monkeypatch):
    """Tk にはファイル名でなく中身を渡す（Windows の Tk がファイルから読めないことがあるため）"""
    made = []
    real = tk.PhotoImage

    def photo(*a, **kw):
        made.append(sorted(kw))
        return real(*a, **kw)

    monkeypatch.setattr(widgets.image.tk, "PhotoImage", photo)
    img = widgets.load_photo(root, EXAMPLES / "widgets" / "image" / "images" / "sun.png")
    assert (img.width(), img.height()) == (96, 96)
    assert made == [["data", "master"]]
