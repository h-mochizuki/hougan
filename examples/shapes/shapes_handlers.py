"""shapes.json 用の動作。キャンバスに置いた図形を、マウスで選ぶ・動かす・大きさや色を変える例。

- on_board: 左ボタンを押した（図形を選ぶ。Shift か Ctrl を押していれば、選択に足す・外す。
  何も無い所なら、範囲で選び始める）
- on_board_drag: 押したまま動かした（選んだ図形を動かす。範囲で選んでいるときは、範囲を広げる）
- on_board_release: 離した（範囲で選んでいたら、範囲の中の図形を選ぶ）
- on_board_double: ダブルクリックした（文字を書き換える）
- on_board_right: 右ボタンを押した（図形の右クリックメニュー shape_menu を ui.popup で出す。
  メニューの項目を選ぶと on_menu_paint などが呼ばれる。メニューはレイアウトの popups に書いてある）
- on_board_wheel: ホイールを回した（マウスの下の図形を大きく・小さくする）
- on_board_move: ボタンを押さずに動かした（マウスの下の図形でできることを、下の欄に出す）

図形には名札 "shape" を、選んだ印の四角には名札 "mark" を付けて区別する。
"""

COLORS = {"赤": "#e66", "青": "#69c", "緑": "#6b6", "黄": "#ec4", "白": "white", "黒": "black"}
NAMES = {"rect": "四角", "oval": "丸", "text": "文字"}
HELP = "図形を押して選ぶ（Shift・Ctrl で足す）・何も無い所からドラッグで範囲を選ぶ"

# 選んでいる図形の番号・ドラッグで動かしているか・範囲で選び始めた位置・足した数
state = {"selected": [], "dragging": False, "band": None, "count": 0}


def startup(ui):
    state.update(selected=[], dragging=False, band=None, count=0)
    ui.set("color", "赤")
    for kind in ("rect", "oval", "text"):
        add(ui, kind)
    select(ui, [])


# --- 下ごしらえ ----------------------------------------------------------------


def board(ui):
    return ui.canvas("board")


def shape_at(cv, x, y):
    """(x, y) にある図形のうち、いちばん手前のもの（選んだ印などは飛ばす）。無ければ None"""
    for item in cv.items_at(x, y):
        if "shape" in cv.tags_of(item):
            return item
    return None


def select(ui, items):
    """items を選んで、選んだ印（青い四角）を描き直す"""
    cv = board(ui)
    state["selected"] = list(items)
    cv.delete("mark")
    for item in items:
        x0, y0, x1, y1 = cv.bbox(item)
        cv.rect(x0 - 3, y0 - 3, x1 + 3, y1 + 3, color="#1a5fb4", width=2, tag="mark")
    n = len(items)
    ui.set("info", f"{n} 個を選んでいます" if n else HELP)


def add(ui, kind):
    """図形を、少しずつずらした位置に足して、それを選ぶ"""
    cv = board(ui)
    n = state["count"] % 8
    state["count"] += 1
    x, y = 20 + n * 30, 20 + n * 20
    color = COLORS[ui.get("color")]
    if kind == "rect":
        item = cv.rect(x, y, x + 90, y + 60, fill=color, tag="shape")
    elif kind == "oval":
        item = cv.oval(x, y, x + 80, y + 80, fill=color, tag="shape")
    else:
        item = cv.text(x, y, "ダブルクリックで書き換え", size=14, tag="shape")
    select(ui, [item])


# --- ボタン ----------------------------------------------------------------------


def on_add_rect(ui):
    add(ui, "rect")


def on_add_oval(ui):
    add(ui, "oval")


def on_add_text(ui):
    add(ui, "text")


def on_front(ui):
    cv = board(ui)
    for item in state["selected"]:
        cv.to_front(item)
    select(ui, state["selected"])  # 印も手前に描き直す


def on_back(ui):
    cv = board(ui)
    for item in reversed(state["selected"]):  # 選んだものどうしの重なりの順は変えない
        cv.to_back(item)
    select(ui, state["selected"])


def on_remove(ui):
    cv = board(ui)
    for item in state["selected"]:
        cv.delete(item)
    select(ui, [])


def on_clear(ui):
    if ui.confirm("全部消しますか？"):
        board(ui).clear()
        select(ui, [])


def on_key_ctrl_a(ui):  # Ctrl+A: 全部選ぶ
    select(ui, board(ui).items("shape"))


def on_key_delete(ui):  # Delete: 選んだものを消す（キャンバスを押したあと、カーソルがあるとき）
    on_remove(ui)


# --- マウス ----------------------------------------------------------------------


def on_board(ui):
    cv = board(ui)
    item = shape_at(cv, *cv.mouse)
    adding = cv.shift or cv.ctrl
    selected = list(state["selected"])
    if item is None:  # 何も無い所: 範囲で選び始める
        state["band"] = cv.mouse
        select(ui, selected if adding else [])
        return
    if adding:  # Shift・Ctrl: 選択に足す・外す
        if item in selected:
            selected.remove(item)
        else:
            selected.append(item)
    elif item not in selected:
        selected = [item]
    state["dragging"] = item in selected
    select(ui, selected)


def on_board_drag(ui):
    cv = board(ui)
    if state["band"]:  # 範囲の四角を描き直す
        cv.delete("band")
        cv.rect(*state["band"], *cv.mouse, color="gray", tag="band")
    elif state["dragging"]:  # 選んだ図形と印を、マウスが動いた分だけ動かす
        (px, py), (x, y) = cv.prev_mouse, cv.mouse
        for item in state["selected"]:
            cv.move(item, x - px, y - py)
        cv.move("mark", x - px, y - py)


def on_board_release(ui):
    cv = board(ui)
    if state["band"]:
        cv.delete("band")
        inside = [i for i in cv.items_in(*state["band"], *cv.mouse) if "shape" in cv.tags_of(i)]
        state["band"] = None
        select(ui, state["selected"] + [i for i in inside if i not in state["selected"]])
    state["dragging"] = False


def on_board_double(ui):
    cv = board(ui)
    item = shape_at(cv, *cv.mouse)
    if item is not None and cv.kind(item) == "text":
        text = ui.ask_text("文字を入れてください", initial=cv.style(item)["text"])
        if text:
            cv.change(item, text=text)
            select(ui, state["selected"])  # 文字の幅が変わるので、印を描き直す


def on_board_right(ui):
    cv = board(ui)
    item = shape_at(cv, *cv.mouse)
    if item is None:
        return
    if item not in state["selected"]:  # 選んでいない図形なら、それだけを選ぶ
        select(ui, [item])
    ui.popup("shape_menu")


# --- 右クリックメニュー（選んでいる図形に対してする） ---------------------------------


def on_menu_paint(ui):
    cv = board(ui)
    color = COLORS[ui.get("color")]
    for item in state["selected"]:
        if cv.kind(item) == "text":
            cv.change(item, color=color)
        else:
            cv.change(item, fill=color)


def on_menu_front(ui):
    on_front(ui)


def on_menu_back(ui):
    on_back(ui)


def on_menu_remove(ui):
    on_remove(ui)


def on_board_wheel(ui):
    cv = board(ui)
    item = shape_at(cv, *cv.mouse)
    if item is None:
        return
    if cv.kind(item) == "text":
        size = max(6, cv.style(item)["size"] + 2 * cv.wheel)
        cv.change(item, size=size)
    else:
        x0, y0, x1, y1 = cv.coords(item)
        d = 5 * cv.wheel
        if x1 - x0 + 2 * d >= 10 and y1 - y0 + 2 * d >= 10:  # 小さくなりすぎないように
            cv.coords(item, x0 - d, y0 - d, x1 + d, y1 + d)
    select(ui, state["selected"])


def on_board_move(ui):
    cv = board(ui)
    item = shape_at(cv, *cv.mouse)
    if item is None:
        n = len(state["selected"])
        ui.set("info", f"{n} 個を選んでいます" if n else HELP)
        return
    kind = cv.kind(item)
    more = "・ダブルクリックで書き換える" if kind == "text" else ""
    ui.set(
        "info",
        f"{NAMES[kind]}: ドラッグで動かす・右クリックでメニュー・ホイールで大きさを変える{more}",
    )
