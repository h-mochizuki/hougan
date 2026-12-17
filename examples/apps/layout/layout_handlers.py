"""layout.json 用の動作。hougan の部品と API だけで作った、小さなレイアウトエディタ。

方眼（キャンバス board）に、ボタン・ラベル・入力欄・表示欄・チェックを置き、
hougan のレイアウト（JSON）として保存する。
保存したファイルは `uv run hougan run <ファイル>` で動かせ、`hougan edit` でも開ける。

- 置く: 左の「置く部品」で種類を選び、方眼の空いている所をクリック
- 選ぶ・動かす: 部品をクリックして選び、ドラッグで動かす（マス目に吸い付く。重なる所には動かない）
- 大きさ: 部品の上でホイールを回すと幅、Shift を押しながらだと高さが変わる
- 方眼を見る: 部品の無い所でホイールを回すと上下に（Shift で左右に）スクロール。
  Ctrl を押しながらホイールを回すと、マウスの所を中心に拡大・縮小する（メニューの「表示」でも）
- 文字: ダブルクリックか、右クリックメニューの「文字を変える...」。
  左の欄の id・文字を直して「適用」でもよい
- 右クリックメニュー（popups の widget_menu）: 文字を変える・複製・削除
- 元に戻す・やり直す（Ctrl+Z / Ctrl+Y）: 変えるたびに部品のリストを覚えておき、戻す
- コピー・貼り付け（Ctrl+C / Ctrl+V）: 部品を JSON の文字にしてクリップボードに入れる。
  もう 1 つ開いたこのエディタや、テキストエディタにも貼り付けられる。
  id・文字の欄にカーソルがあるときの Ctrl+C / Ctrl+V / Ctrl+Z は、ふつうの文字の編集になる
- キー: 方眼を押したあと（方眼にカーソルがあるとき）、Delete で削除、矢印キーで 1 マス動かす
- メニューバー: 新規・開く・保存・試しに開く（F5。今の画面を ui.open で別の画面として開く）・
  元に戻す・やり直す・コピー・貼り付け・拡大・縮小・等倍
- 左の欄は、見出し付きのパネル（「置く部品」「選択中の部品」）でまとめている

使っている主なもの: キャンバスのマウスのイベント
（on_board / _drag / _release / _double / _right / _wheel / _move）、
cv.items_at・cv.tags_of（クリックした部品を探す）、名札（tag）、
cv.set_scroll_area・cv.scroll_by・cv.set_zoom（広い方眼のスクロールと拡大・縮小）、ui.popup、
ui.copy_text・ui.paste_text（クリップボード）、ui.confirm_close(save=...)、ui.open
"""

import json
import os
import tempfile

COLS, ROWS = 40, 30  # 方眼の大きさ（マス）。キャンバスより大きいので、スクロールして見る
CELL = 26  # 方眼の 1 マス（px）
OX, OY = 12, 12  # 方眼の左上の位置（px）
ZOOMS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]  # 拡大・縮小の段階

# 「置く部品」の名前 → (type, 置くときの幅, 高さ, 文字)
KINDS = {
    "ボタン": ("button", 3, 1, "ボタン"),
    "ラベル": ("label", 3, 1, "ラベル"),
    "入力欄": ("entry", 5, 1, ""),
    "表示欄": ("display", 5, 1, ""),
    "チェック": ("checkbox", 4, 1, "チェック"),
}
TYPE_NAMES = {t: name for name, (t, *_) in KINDS.items()}
MIN_SIZE = {
    "button": (2, 1),
    "label": (1, 1),
    "entry": (3, 1),
    "display": (3, 1),
    "checkbox": (2, 1),
}
FILLS = {
    "button": "#dde6f5",
    "label": "#ffffff",
    "entry": "#fffbe6",
    "display": "#eeeeee",
    "checkbox": "#e6f5e6",
}
FILETYPES = [("hougan のレイアウト", "*.json")]
HELP = "左で部品を選んで、方眼の空いている所をクリックすると置く"
HOVER = (
    "ドラッグか矢印キーで動かす・ホイールで幅（Shift で高さ）・"
    "ダブルクリックで文字・右クリックでメニュー・Delete で削除"
)

# 置いた部品（hougan のレイアウトの widgets と同じ形）・選んでいる部品の id・
# ドラッグの様子・開いているファイル
state = {"widgets": [], "selected": None, "drag": None, "path": None}
# 元に戻す・やり直すための記録。last は最後に覚えた部品のリスト（変える前の形を undo に積む）
history = {"undo": [], "redo": [], "last": []}
MAX_HISTORY = 100  # 戻せる回数
trial = {"folder": None}  # 「試しに開く」で書く一時フォルダ（一度作ったら使い回す）


def startup(ui):
    state.update(widgets=[], selected=None, drag=None, path=None)
    reset_history()
    cv = ui.canvas("board")
    cv.set_scroll_area(OX * 2 + COLS * CELL, OY * 2 + ROWS * CELL)  # 方眼全体をスクロールで見る
    ui.set("tool", "選ぶ")
    select(ui, None)
    ui.set("info", HELP)


# --- 方眼と部品 ------------------------------------------------------------------


def find(wid):
    return next((wd for wd in state["widgets"] if wd["id"] == wid), None)


def to_cell(x, y):
    """キャンバスの位置 (px) → マス (列, 行)"""
    return int((x - OX) // CELL), int((y - OY) // CELL)


def fits(x, y, w, h, ignore=None):
    """(x, y) に幅 w・高さ h の部品を置けるか（方眼からはみ出さず、ほかの部品と重ならない）"""
    if x < 0 or y < 0 or x + w > COLS or y + h > ROWS:
        return False
    for wd in state["widgets"]:
        if wd["id"] == ignore:
            continue
        if x < wd["x"] + wd["w"] and wd["x"] < x + w and y < wd["y"] + wd["h"] and wd["y"] < y + h:
            return False
    return True


def new_id(t):
    """button1・button2 … のうち、まだ使っていない id"""
    n = 1
    while find(f"{t}{n}"):
        n += 1
    return f"{t}{n}"


def widget_at(cv, x, y):
    """(x, y) にある部品の id。描くときに付けた名札 w_<id> から探す。無ければ None"""
    for item in cv.items_at(x, y):
        for tag in cv.tags_of(item):
            if tag.startswith("w_"):
                return tag[2:]
    return None


def redraw(ui):
    """方眼と部品を描き直す"""
    cv = ui.canvas("board")
    cv.clear()
    for c in range(COLS + 1):
        cv.line(OX + c * CELL, OY, OX + c * CELL, OY + ROWS * CELL, color="#dddddd", width=1)
    for r in range(ROWS + 1):
        cv.line(OX, OY + r * CELL, OX + COLS * CELL, OY + r * CELL, color="#dddddd", width=1)
    for wd in state["widgets"]:
        x0, y0 = OX + wd["x"] * CELL, OY + wd["y"] * CELL
        x1, y1 = x0 + wd["w"] * CELL, y0 + wd["h"] * CELL
        tags = ["widget", "w_" + wd["id"]]
        cv.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, color="#888888", fill=FILLS[wd["type"]], tag=tags)
        shown = wd["text"] or f"（{wd['id']}）"
        if wd["type"] == "checkbox":
            shown = "☐ " + shown
        cv.text((x0 + x1) / 2, (y0 + y1) / 2, shown, anchor="center", tag=tags)
        if wd["id"] == state["selected"]:
            cv.rect(x0, y0, x1, y1, color="#1a5fb4", width=2, tag="mark")


def select(ui, wid):
    """部品 wid を選び、左の欄に id と文字を出す（None なら選ばない）"""
    state["selected"] = wid
    wd = find(wid)
    ui.set("wid", wd["id"] if wd else "")
    ui.set("text", wd["text"] if wd else "")
    for name in ("wid", "text", "apply"):
        ui.enable(name, wd is not None)
    redraw(ui)


def changed(ui, message):
    """部品を変えた。元に戻せるように覚え、閉じるときに保存するか聞くようにする"""
    history["undo"].append(history["last"])
    del history["undo"][:-MAX_HISTORY]
    history["redo"].clear()
    history["last"] = snapshot()
    ui.confirm_close(save=save)
    ui.set("info", message)


# --- 元に戻す・やり直す ------------------------------------------------------------


def snapshot():
    """今の部品のリストの写し（あとで部品を変えても、写しは変わらない）"""
    return [dict(wd) for wd in state["widgets"]]


def reset_history():
    """新規・開いたとき: 今の形を出発点にし、それより前には戻れないようにする"""
    history.update(undo=[], redo=[], last=snapshot())


def restore(ui, widgets, message):
    state["widgets"] = [dict(wd) for wd in widgets]
    history["last"] = snapshot()
    select(ui, state["selected"] if find(state["selected"]) else None)
    ui.confirm_close(save=save)
    ui.set("info", message)


def on_undo(ui):
    if not history["undo"]:
        ui.set("info", "これ以上戻せません")
        return
    history["redo"].append(history["last"])
    restore(ui, history["undo"].pop(), "元に戻しました")


def on_redo(ui):
    if not history["redo"]:
        ui.set("info", "やり直すものがありません")
        return
    history["undo"].append(history["last"])
    restore(ui, history["redo"].pop(), "やり直しました")


# --- 方眼のマウス --------------------------------------------------------------


def on_board(ui):
    cv = ui.canvas("board")
    wid = widget_at(cv, *cv.mouse)
    if wid:  # 部品を押した: 選んで、ドラッグの始まりを覚える
        wd = find(wid)
        select(ui, wid)
        state["drag"] = {"mouse": cv.mouse, "x": wd["x"], "y": wd["y"], "moved": False}
        return
    tool = ui.get("tool")
    if tool not in KINDS:  # 「選ぶ」のときは、選ぶのをやめるだけ
        select(ui, None)
        ui.set("info", HELP)
        return
    t, w, h, text = KINDS[tool]
    x, y = to_cell(*cv.mouse)
    if not fits(x, y, w, h):
        ui.set("info", f"ここには{tool}を置けません（方眼からはみ出すか、ほかの部品と重なる）")
        return
    wid = new_id(t)
    state["widgets"].append({"id": wid, "type": t, "text": text, "x": x, "y": y, "w": w, "h": h})
    ui.set("tool", "選ぶ")
    select(ui, wid)
    changed(ui, f"{tool} '{wid}' を置きました")


def on_board_drag(ui):
    drag, wd = state["drag"], find(state["selected"])
    if not drag or not wd:
        return
    cv = ui.canvas("board")
    dx = round((cv.mouse[0] - drag["mouse"][0]) / CELL)
    dy = round((cv.mouse[1] - drag["mouse"][1]) / CELL)
    x, y = drag["x"] + dx, drag["y"] + dy
    if (x, y) != (wd["x"], wd["y"]) and fits(x, y, wd["w"], wd["h"], ignore=wd["id"]):
        wd["x"], wd["y"] = x, y  # 重なる・はみ出す所には動かさない（最後に置けた所に残る）
        drag["moved"] = True
        redraw(ui)


def on_board_release(ui):
    drag, wd = state["drag"], find(state["selected"])
    state["drag"] = None
    if drag and drag["moved"] and wd:
        changed(ui, f"'{wd['id']}' を ({wd['x']}, {wd['y']}) に動かしました")


def on_board_double(ui):
    cv = ui.canvas("board")
    wid = widget_at(cv, *cv.mouse)
    if wid:
        select(ui, wid)
        on_edit_text(ui)


def on_board_right(ui):
    cv = ui.canvas("board")
    wid = widget_at(cv, *cv.mouse)
    if wid:
        select(ui, wid)
        ui.popup("widget_menu")


def on_board_wheel(ui):
    """ホイール: Ctrl を押していれば拡大・縮小。部品の上なら幅（Shift を押していれば高さ）を
    1 マス変える。何も無い所なら方眼をスクロールする（Shift を押していれば左右に）"""
    cv = ui.canvas("board")
    if cv.ctrl:
        zoom_step(ui, cv.wheel, at=cv.mouse)
        return
    wd = find(widget_at(cv, *cv.mouse))
    if wd is None:
        if cv.shift:
            cv.scroll_by(-cv.wheel * CELL, 0)
        else:
            cv.scroll_by(0, -cv.wheel * CELL)
        return
    w, h = wd["w"], wd["h"]
    if cv.shift:
        h += cv.wheel
    else:
        w += cv.wheel
    min_w, min_h = MIN_SIZE[wd["type"]]
    if w < min_w or h < min_h:
        ui.set("info", f"{TYPE_NAMES[wd['type']]}は {min_w}×{min_h} マスより小さくできません")
        return
    if not fits(wd["x"], wd["y"], w, h, ignore=wd["id"]):
        ui.set("info", "これ以上大きくすると、はみ出すか、ほかの部品と重なります")
        return
    wd["w"], wd["h"] = w, h
    select(ui, wd["id"])
    changed(ui, f"'{wd['id']}' の大きさを {w}×{h} マスにしました")


def on_board_move(ui):
    if state["drag"]:
        return
    cv = ui.canvas("board")
    wd = find(widget_at(cv, *cv.mouse))
    if wd:
        name = TYPE_NAMES[wd["type"]]
        ui.set("info", f"{name} '{wd['id']}'（{wd['w']}×{wd['h']} マス）: {HOVER}")
    else:
        x, y = to_cell(*cv.mouse)
        ui.set("info", f"({x}, {y})  {HELP}" if 0 <= x < COLS and 0 <= y < ROWS else HELP)


# --- 拡大・縮小 ----------------------------------------------------------------


def zoom_step(ui, step, at=None):
    """ZOOMS の段階を step だけ進める（1 で拡大、-1 で縮小）。at はそこを中心にする位置"""
    cv = ui.canvas("board")
    now = min(range(len(ZOOMS)), key=lambda i: abs(ZOOMS[i] - cv.zoom))
    i = max(0, min(len(ZOOMS) - 1, now + step))
    cv.set_zoom(ZOOMS[i], *(at or (None, None)))
    ui.set("info", f"表示の倍率: {round(cv.zoom * 100)}%")


def on_zoom_in(ui):
    zoom_step(ui, 1)


def on_zoom_out(ui):
    zoom_step(ui, -1)


def on_zoom_reset(ui):
    ui.canvas("board").set_zoom(1)
    ui.set("info", "表示の倍率: 100%")


# --- 左の欄と右クリックメニュー ------------------------------------------------------


def on_apply(ui):
    wd = find(state["selected"])
    if wd is None:
        return
    new = ui.get("wid").strip()
    if not new.isidentifier():
        ui.alert("id は英字・数字・_ で書いてください（数字で始めない）")
        return
    if new != wd["id"] and find(new):
        ui.alert(f"id '{new}' はもう使っています")
        return
    wd["id"], wd["text"] = new, ui.get("text")
    select(ui, new)
    changed(ui, f"'{new}' を直しました")


def on_wid(ui):  # id の欄で Enter
    on_apply(ui)


def on_text(ui):  # 文字の欄で Enter
    on_apply(ui)


def on_edit_text(ui):
    wd = find(state["selected"])
    if wd is None:
        return
    text = ui.ask_text(f"'{wd['id']}' の文字", initial=wd["text"])
    if text is not None:
        wd["text"] = text
        select(ui, wd["id"])
        changed(ui, f"'{wd['id']}' の文字を変えました")


def put_copy(ui, wd, spots, message):
    """部品 wd の写しを、spots（(x, y) のリスト）のうち最初に置ける所に置く。
    置けなければ、方眼の空いている所。id は、使っていなければそのまま、使っていれば新しくする。
    置いた写しの id を message.format(new=...) で知らせる"""
    spots = list(spots) + [(x, y) for y in range(ROWS) for x in range(COLS)]
    for x, y in spots:
        if fits(x, y, wd["w"], wd["h"]):
            wid = wd["id"] if not find(wd["id"]) else new_id(wd["type"])
            copy = {**wd, "id": wid, "x": x, "y": y}
            state["widgets"].append(copy)
            select(ui, wid)
            changed(ui, message.format(new=wid))
            return
    ui.alert("空いている所がありません")


def on_duplicate(ui):
    """選んでいる部品を複製して、すぐ下（入らなければ空いている所）に置く"""
    wd = find(state["selected"])
    if wd is None:
        return
    below = (wd["x"], wd["y"] + wd["h"])
    put_copy(ui, wd, [below], f"'{wd['id']}' を複製して '{{new}}' を置きました")


def on_copy_widget(ui):
    """選んでいる部品を、JSON の文字にしてクリップボードに入れる"""
    wd = find(state["selected"])
    if wd is None:
        ui.set("info", "コピーする部品を選んでください")
        return
    ui.copy_text(json.dumps(wd, ensure_ascii=False))
    ui.set("info", f"'{wd['id']}' をコピーしました（Ctrl+V で貼り付け）")


def copied_widget(text):
    """クリップボードの文字が、このエディタの部品なら、その辞書。違えば None"""
    try:
        wd = json.loads(text)
    except ValueError:
        return None
    if not isinstance(wd, dict) or wd.get("type") not in MIN_SIZE:
        return None
    if not all(isinstance(wd.get(k), int) for k in "xywh"):
        return None
    min_w, min_h = MIN_SIZE[wd["type"]]
    if wd["w"] < min_w or wd["h"] < min_h or wd["w"] > COLS or wd["h"] > ROWS:
        return None
    wid = wd.get("id")
    return {
        "id": wid if isinstance(wid, str) and wid.isidentifier() else new_id(wd["type"]),
        "type": wd["type"],
        "text": str(wd.get("text", "")),
        **{k: wd[k] for k in "xywh"},
    }


def on_paste_widget(ui):
    """クリップボードの部品を、元の位置（ふさがっていれば、その右・下）に置く"""
    wd = copied_widget(ui.paste_text())
    if wd is None:
        ui.set("info", "貼り付けられる部品がありません（部品を選んで Ctrl+C でコピーします）")
        return
    x, y, w, h = wd["x"], wd["y"], wd["w"], wd["h"]
    put_copy(ui, wd, [(x, y), (x + w, y), (x, y + h)], "'{new}' を貼り付けました")


def on_delete_widget(ui):
    wd = find(state["selected"])
    if wd is None:
        return
    state["widgets"].remove(wd)
    select(ui, None)
    changed(ui, f"'{wd['id']}' を削除しました")


# --- キー（方眼を押すと、方眼にカーソルが移って呼ばれるようになる） ---------------------


def on_key_delete(ui):
    on_delete_widget(ui)


def nudge(ui, dx, dy):
    """選んでいる部品を (dx, dy) マス動かす（重なる・はみ出すなら動かさない）"""
    wd = find(state["selected"])
    if wd and fits(wd["x"] + dx, wd["y"] + dy, wd["w"], wd["h"], ignore=wd["id"]):
        wd["x"] += dx
        wd["y"] += dy
        select(ui, wd["id"])
        changed(ui, f"'{wd['id']}' を ({wd['x']}, {wd['y']}) に動かしました")


def on_key_left(ui):
    nudge(ui, -1, 0)


def on_key_right(ui):
    nudge(ui, 1, 0)


def on_key_up(ui):
    nudge(ui, 0, -1)


def on_key_down(ui):
    nudge(ui, 0, 1)


# --- ファイル --------------------------------------------------------------------


def layout_doc(title):
    """今の部品を、hougan のレイアウト（JSON にする辞書）にする。
    画面の大きさは、方眼全体ではなく、置いた部品が収まる大きさ（右と下に 1 マスの余白）"""
    ws = state["widgets"]
    cols = max([wd["x"] + wd["w"] for wd in ws], default=0) + 1
    rows = max([wd["y"] + wd["h"] for wd in ws], default=0) + 1
    return {
        "title": title,
        "cell": 32,
        "panel": {"cols": cols, "rows": rows, "widgets": [dict(wd) for wd in ws]},
    }


def write(path):
    title = os.path.splitext(os.path.basename(path))[0]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(layout_doc(title), f, ensure_ascii=False, indent=2)


def save(ui, path=None):
    """保存する（path が無く、まだファイルが無ければ保存先を聞く）。やめたら False"""
    path = path or state["path"] or ui.ask_save_file(filetypes=FILETYPES, default_ext=".json")
    if not path:
        return False
    write(path)
    state["path"] = path
    ui.set_title(f"{os.path.basename(path)} - 小さなレイアウトエディタ")
    ui.confirm_close(False)  # 保存したので、閉じるときにもう聞かない
    ui.set("info", f"{os.path.basename(path)} に保存しました（hougan run で動かせます）")
    return True


def ask_to_save(ui):
    """保存していない変更があれば聞く。続けてよければ True"""
    if not ui.is_confirm_close_on():
        return True
    answer = ui.ask_yes_no_cancel("保存していない変更があります。保存しますか？")
    if answer is None:
        return False
    return save(ui) if answer else True


def on_save_file(ui):
    save(ui)


def on_save_as(ui):
    path = ui.ask_save_file(filetypes=FILETYPES, default_ext=".json")
    if path:
        save(ui, path)


def on_new_file(ui):
    if ask_to_save(ui):
        startup(ui)
        ui.confirm_close(False)
        ui.set_title("小さなレイアウトエディタ")


def on_open_file(ui):
    if not ask_to_save(ui):
        return
    path = ui.ask_open_file(filetypes=FILETYPES)
    if not path:
        return
    try:
        with open(path, encoding="utf-8") as f:
            widgets = json.load(f)["panel"]["widgets"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        ui.alert(f"レイアウトとして読めません: {e}")
        return
    startup(ui)
    skipped = 0
    for wd in widgets:  # この小さなエディタで扱える部品で、方眼に収まるものだけ読む
        ok = wd.get("type") in MIN_SIZE and all(isinstance(wd.get(k), int) for k in "xywh")
        if ok and fits(wd["x"], wd["y"], wd["w"], wd["h"]) and not find(wd.get("id")):
            keys = ("id", "type", "text", "x", "y", "w", "h")
            state["widgets"].append({k: wd.get(k, "") for k in keys})
        else:
            skipped += 1
    state["path"] = path
    select(ui, None)
    reset_history()  # 開く前には戻れない
    ui.confirm_close(False)
    ui.set_title(f"{os.path.basename(path)} - 小さなレイアウトエディタ")
    more = (
        f"（扱えない部品・方眼に収まらない部品 {skipped} 個は読みませんでした）" if skipped else ""
    )
    ui.set("info", f"{os.path.basename(path)} を開きました{more}")


def on_try_run(ui):
    """今の画面を一時ファイルに書き、ui.open で別の画面として開く（動作は無い）"""
    if not state["widgets"]:
        ui.alert("部品を置いてから試してください")
        return
    if trial["folder"] is None:  # 空のフォルダに書く（handlers.py などを拾わないように）
        trial["folder"] = tempfile.mkdtemp(prefix="hougan_layout_")
    path = os.path.join(trial["folder"], "trial.json")
    write(path)
    ui.open(path)


def on_quit(ui):
    ui.close()
