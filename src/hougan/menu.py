"""メニューバーとショートカットキー。

レイアウトの "menu" にメニューを書く（エディタでは「設定 > メニューバー...」）:
    "menu": [
      {"label": "ファイル", "items": [
        {"id": "open", "label": "開く...", "key": "Ctrl+O"},
        "-",                                              ← 区切り線
        {"id": "wrap", "label": "折り返す", "check": true}, ← チェック付き（値は初めの状態）
        {"label": "最近のファイル", "items": [...]}         ← サブメニュー
      ]}
    ]
項目を選ぶと on_<id>(ui) が呼ばれる。key を書くと、そのキーでも選べる。
メニューに無いキーは、handlers に on_key_ctrl_s(ui) のような名前の関数を書けば呼ばれる。

右クリックメニューは "popups" に、メニューの id ごとに項目を書く
（エディタでは「設定 > 右クリックメニュー...」）。項目の書き方はメニューバーと同じ。
handlers で ui.popup("<メニューの id>") と書くと、マウスの位置に出る:
    "popups": {
      "shape_menu": [
        {"id": "paint", "label": "塗る"},
        "-",
        {"id": "remove", "label": "消す", "key": "Delete"}
      ]
    }
"""

import re
import sys
import tkinter as tk

# 名前で書くキー: 小文字の名前 → (Tk のキーの名前, 表示する名前)
NAMED_KEYS = {
    "delete": ("Delete", "Delete"),
    "backspace": ("BackSpace", "BackSpace"),
    "escape": ("Escape", "Esc"),
    "esc": ("Escape", "Esc"),
    "enter": ("Return", "Enter"),
    "return": ("Return", "Enter"),
    "space": ("space", "Space"),
    "tab": ("Tab", "Tab"),
    "up": ("Up", "Up"),
    "down": ("Down", "Down"),
    "left": ("Left", "Left"),
    "right": ("Right", "Right"),
    "home": ("Home", "Home"),
    "end": ("End", "End"),
    "pageup": ("Prior", "PageUp"),
    "pagedown": ("Next", "PageDown"),
    "insert": ("Insert", "Insert"),
    "plus": ("plus", "Plus"),
    "minus": ("minus", "Minus"),
    "equal": ("equal", "="),
    "=": ("equal", "="),
    "numplus": ("KP_Add", "NumPlus"),  # テンキーの +・-
    "numminus": ("KP_Subtract", "NumMinus"),
    **{f"f{n}": (f"F{n}", f"F{n}") for n in range(1, 13)},
}
# 表示の名前が関数名に使えないキーの、関数名での名前（on_key_ctrl_equal など）
HANDLER_WORDS = {"equal": "equal"}
MODIFIERS = {"ctrl": "Ctrl", "control": "Ctrl", "shift": "Shift", "alt": "Alt"}
MOD_ORDER = ("Ctrl", "Alt", "Shift")
TK_MODS = {"Ctrl": "Control", "Alt": "Alt", "Shift": "Shift"}
AQUA_MODS = {"Ctrl": "Command", "Alt": "Option", "Shift": "Shift"}  # macOS では Ctrl → ⌘

# 文字を入力する部品のクラス。ここにカーソルがあるときは、文字の編集に使うキーを部品に任せる
TEXT_INPUT_CLASSES = {"Entry", "Text", "Spinbox", "TEntry", "TCombobox", "TSpinbox"}
# キーで操作しない部品のクラス。修飾キー無しのキー（Delete・矢印など）は、ここにカーソルが
# あるときだけ呼ぶ（入力欄・リスト・ボタンなどでは、その部品の操作を優先する）
PASSIVE_CLASSES = {
    "Tk", "Toplevel", "Frame", "TFrame", "Label", "TLabel", "Canvas", "Labelframe",
    "TLabelframe",
}  # fmt: skip
# 入力欄で Ctrl と一緒に押したときに、入力欄の編集（すべて選択・コピー・元に戻すなど）に使うキー
EDIT_KEYS = {"A", "C", "V", "X", "Z", "Y", "BackSpace", "Delete", "Left", "Right", "Home", "End"}

HANDLER_PREFIX = "on_key_"


class Key:
    """読み取ったキーの指定。mods は ("Ctrl", "Alt", "Shift") の部分（この順）、key は
    英字なら大文字 1 文字、数字なら 1 文字、名前のキーなら Tk の名前（Delete、F5 など）"""

    def __init__(self, mods, key, shown):
        self.mods, self.key, self._shown = tuple(mods), key, shown

    def __eq__(self, other):
        return isinstance(other, Key) and (self.mods, self.key) == (other.mods, other.key)

    def __hash__(self):
        return hash((self.mods, self.key))

    def __repr__(self):
        return f"Key({self.label()!r})"

    def label(self, aqua=False):
        """メニューに出す名前（Ctrl+S など。macOS では Command-S の形で、Tk が記号にする）"""
        if aqua:
            return "-".join([AQUA_MODS[m] for m in self.mods] + [self._shown])
        return "+".join([*self.mods, self._shown])

    def sequences(self, aqua=False):
        """このキーで起きる Tk のイベントの書き方のリスト（Caps Lock 中の分も含める）"""
        mods = [(AQUA_MODS if aqua else TK_MODS)[m] for m in self.mods]
        if len(self.key) == 1 and self.key.isalpha():
            upper, lower = self.key, self.key.lower()
            # Shift を押すと大文字、Caps Lock 中は逆になる
            normal, locked = (upper, lower) if "Shift" in self.mods else (lower, upper)
            return [
                "<" + "-".join([*mods, "Key", normal]) + ">",
                "<" + "-".join([*mods, "Lock", "Key", locked]) + ">",
            ]
        return ["<" + "-".join([*mods, "Key", self.key]) + ">"]

    def plain(self):
        """Ctrl も Alt も使わない（Shift だけ・修飾キー無し）"""
        return not ({"Ctrl", "Alt"} & set(self.mods))

    def always(self):
        """どの部品にカーソルがあっても呼ぶキー（F1〜F12 と Esc）"""
        return self.key == "Escape" or re.fullmatch(r"F\d+", self.key) is not None


def parse_key(text):
    """ "Ctrl+Shift+S" のようなキーの指定を読む。読めなければ ValueError（理由つき）"""
    parts = [p.strip() for p in str(text).split("+")]
    if not parts or any(not p for p in parts):
        raise ValueError(f"キー '{text}' が読めません（例: Ctrl+S、Ctrl+Shift+Z、F5、Delete）")
    *mod_words, name = parts
    mods = set()
    for word in mod_words:
        mod = MODIFIERS.get(word.lower())
        if mod is None:
            raise ValueError(f"キー '{text}' の '{word}' が読めません（Ctrl・Shift・Alt だけ）")
        mods.add(mod)
    low = name.lower()
    if low in NAMED_KEYS:
        key, shown = NAMED_KEYS[low]
    elif len(name) == 1 and name.isascii() and name.isalpha():
        key = shown = name.upper()
    elif len(name) == 1 and name.isdigit() and name.isascii():
        if "Shift" in mods:
            raise ValueError(
                f"キー '{text}' は使えません（Shift と数字は、キーボードで記号になる）"
            )
        key = shown = name
    else:
        raise ValueError(
            f"キー '{text}' の '{name}' が読めません"
            "（英字・数字・F1〜F12・Delete・Esc・Enter・Space・矢印 Up/Down/Left/Right・"
            "Plus・Minus・=・NumPlus・NumMinus など）"
        )
    if key == "Tab" and not ({"Ctrl", "Alt"} & mods):
        raise ValueError(f"キー '{text}' は使えません（Tab はカーソルを移すのに使う）")
    return Key([m for m in MOD_ORDER if m in mods], key, shown)


def key_of_handler(name):
    """関数名 on_key_ctrl_s を Key にする。
    on_key_ で始まらなければ None、読めなければ ValueError"""
    if not name.startswith(HANDLER_PREFIX):
        return None
    words = name[len(HANDLER_PREFIX) :].split("_")
    return parse_key("+".join(words))


def handler_of_key(key):
    """Key を、そのキーで呼ばれる関数名（on_key_ctrl_s など）にする"""
    words = [m.lower() for m in key.mods] + [HANDLER_WORDS.get(key.key, key._shown.lower())]
    return HANDLER_PREFIX + "_".join(words)


def fires_on(key, widget_class):
    """カーソルが widget_class（tk の部品のクラス名。None はどこにも無い）にあるときに、
    ショートカットキー key で動作を呼ぶか"""
    if key.always() or widget_class is None:
        return True
    if key.plain():
        return widget_class in PASSIVE_CLASSES
    if widget_class in TEXT_INPUT_CLASSES and "Alt" not in key.mods and key.key in EDIT_KEYS:
        return False
    return True


# ---------------------------------------------------------------- レイアウトの menu
def popup_menus(doc):
    """レイアウトの popups（{メニューの id: 項目のリスト}）。無いか、書き方が違えば {}"""
    popups = doc.get("popups")
    return popups if isinstance(popups, dict) else {}


def menu_items(doc):
    """レイアウトの menu（メニューバー）と popups（右クリックメニュー）にある項目
    （区切り線とサブメニュー以外）を、上から順に返す"""

    def walk(entries):
        for e in entries if isinstance(entries, list) else ():
            if isinstance(e, dict) and isinstance(e.get("items"), list):
                yield from walk(e["items"])
            elif isinstance(e, dict):
                yield e

    found = list(walk(doc.get("menu") or []))
    for entries in popup_menus(doc).values():
        found.extend(walk(entries))
    return found


def validate_menu(doc, widget_ids):
    """menu と popups の書き方の問題を文章のリストで返す。
    widget_ids は部品の id（重なりを調べる）"""
    menu, popups = doc.get("menu"), doc.get("popups")
    problems, seen_ids, seen_keys = [], set(widget_ids), {}
    if menu is not None and not isinstance(menu, list):
        problems.append("menu はメニューのリストで書いてください")
        menu = None
    if popups is not None and not isinstance(popups, dict):
        problems.append("popups は {メニューの id: 項目のリスト} の形で書いてください")
        popups = None

    def walk(entries, where, top):
        for e in entries:
            if e == "-" and not top:
                continue
            if not isinstance(e, dict) or not str(e.get("label", "")).strip():
                problems.append(f"{where}に、名前（label）の無い項目があります")
                continue
            label = e["label"]
            if "items" in e or top:
                if not isinstance(e.get("items"), list):
                    problems.append(f"メニュー「{label}」の items がリストになっていません")
                    continue
                walk(e["items"], f"メニュー「{label}」", False)
                continue
            wid = e.get("id")
            if not isinstance(wid, str) or not wid.isidentifier():
                problems.append(f"項目「{label}」の id がありません（英字・数字・_ で書く）")
                continue
            if wid in seen_ids:
                problems.append(f"id '{wid}' が重複しています（メニューの項目「{label}」）")
            seen_ids.add(wid)
            if e.get("key"):
                try:
                    key = parse_key(e["key"])
                except ValueError as err:
                    problems.append(f"項目「{label}」: {err}")
                    continue
                if key in seen_keys:
                    problems.append(
                        f"キー {key.label()} が「{seen_keys[key]}」と「{label}」の"
                        "両方に付いています"
                    )
                seen_keys[key] = label

    if menu is not None:
        walk(menu, "メニューバー", True)
    for pid, entries in (popups or {}).items():
        where = f"右クリックメニュー「{pid}」"
        if not pid.isidentifier():
            problems.append(f"右クリックメニューの id '{pid}' が使えません（英字・数字・_ で書く）")
        elif pid in seen_ids:
            problems.append(f"id '{pid}' が重複しています（右クリックメニュー）")
        seen_ids.add(pid)
        if not isinstance(entries, list):
            problems.append(f"{where}の項目がリストになっていません")
        elif not entries:
            problems.append(f"{where}に項目がありません")
        else:
            walk(entries, where, False)
    return problems


def menu_keys(doc):
    """{Key: 項目の名前} （メニューの項目に付いているキー。読めないものは除く）"""
    keys = {}
    for e in menu_items(doc):
        try:
            if e.get("key"):
                keys.setdefault(parse_key(e["key"]), e.get("label", ""))
        except ValueError:
            pass
    return keys


# ---------------------------------------------------------------- エディタで書く形（字下げの文章）
LINE = re.compile(
    r"^(?P<check>\[(?P<on>[ xX])\]\s*)?(?P<label>.+?)\s*=\s*(?P<id>\w+)"
    r"\s*(?:\[(?P<key>[^\]]+)\])?\s*$"
)

TEXT_HELP = """\
1 行に 1 つ書きます。字下げ（スペース）で、どのメニューの中かを表します。
  字下げの無い行 … メニューバーに並ぶメニュー
  名前 = id [キー] … 項目（選ぶと on_<id>(ui) が呼ばれる。[キー] は省略できる）
  [ ] 名前 = id … チェック付きの項目（[x] なら初めからチェックが付く）
  -               … 区切り線
  字下げした中身を持つ名前だけの行 … サブメニュー"""


def menu_to_text(menu):
    """menu（JSON のリスト）をエディタで書く形の文章にする"""
    lines = []

    def walk(entries, depth):
        pad = "  " * depth
        for e in entries:
            if e == "-":
                lines.append(pad + "-")
            elif isinstance(e, dict) and isinstance(e.get("items"), list):
                lines.append(pad + e.get("label", ""))
                walk(e["items"], depth + 1)
            elif isinstance(e, dict):
                check = ""
                if "check" in e:
                    check = "[x] " if e["check"] else "[ ] "
                key = f" [{e['key']}]" if e.get("key") else ""
                lines.append(f"{pad}{check}{e.get('label', '')} = {e.get('id', '')}{key}")

    walk(menu or [], 0)
    return "\n".join(lines)


POPUP_HELP = """\
1 行に 1 つ書きます。字下げ（スペース）で、どのメニューの中かを表します。
  字下げの無い行 … 右クリックメニューの id（handlers で ui.popup("id") と書いて出す）
  名前 = id [キー] … 項目（選ぶと on_<id>(ui) が呼ばれる。[キー] は省略できる）
  [ ] 名前 = id … チェック付きの項目（[x] なら初めからチェックが付く）
  -               … 区切り線
  字下げした中身を持つ名前だけの行 … サブメニュー"""


def popups_to_text(popups):
    """popups（{メニューの id: 項目のリスト}）をエディタで書く形の文章にする"""
    return menu_to_text([{"label": pid, "items": items} for pid, items in (popups or {}).items()])


def text_to_popups(text):
    """エディタで書いた文章を popups（{メニューの id: 項目のリスト}）にする。
    書き方の誤りは ValueError"""
    popups = {}
    for e in text_to_menu(text):
        pid = e["label"]
        if not pid.isidentifier():
            raise ValueError(
                f"「{pid}」は右クリックメニューの id になりません（英字・数字・_ で書く）"
            )
        if pid in popups:
            raise ValueError(f"右クリックメニュー '{pid}' が 2 つあります")
        popups[pid] = e["items"]
    return popups


def text_to_menu(text):
    """エディタで書いた文章を menu（JSON のリスト）にする。
    書き方の誤りは ValueError（行番号つき）"""
    root = {"items": []}
    stack = [(-1, root)]  # (字下げ, その字下げの行が入る先)
    rows = [(n, line) for n, line in enumerate(text.splitlines(), 1) if line.strip()]
    for n, line in rows:
        if "\t" in line[: len(line) - len(line.lstrip())]:
            raise ValueError(f"{n} 行目: 字下げはスペースで書いてください")
    for i, (n, line) in enumerate(rows):
        indent = len(line) - len(line.lstrip(" "))
        body = line.strip()
        while indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        top = parent is root
        next_indent = None
        if i + 1 < len(rows):
            nxt = rows[i + 1][1]
            next_indent = len(nxt) - len(nxt.lstrip(" "))
        has_children = next_indent is not None and next_indent > indent
        if body == "-":
            if top:
                raise ValueError(f"{n} 行目: 区切り線は、メニューの中（字下げした所）に書きます")
            if has_children:
                raise ValueError(f"{n} 行目: 区切り線の下に、字下げした行は書けません")
            parent["items"].append("-")
            continue
        m = LINE.match(body)
        if m and not top:
            if has_children:
                raise ValueError(f"{n} 行目: id のある項目の下に、字下げした行は書けません")
            item = {"id": m["id"], "label": m["label"]}
            if m["key"]:
                key = m["key"].strip()
                try:
                    parse_key(key)
                except ValueError as err:
                    raise ValueError(f"{n} 行目: {err}") from None
                item["key"] = key
            if m["check"]:
                item["check"] = m["on"] in "xX"
            parent["items"].append(item)
            continue
        if m and top:
            raise ValueError(
                f"{n} 行目: 字下げの無い行はメニューの名前です（「= id」は付けません）"
            )
        if not has_children:
            what = "メニュー" if top else "項目"
            raise ValueError(
                f"{n} 行目: 「{body}」の書き方が読めません"
                f"（{what}なら「名前 = id」、サブメニューなら次の行から字下げして中身を書く）"
            )
        sub = {"label": body, "items": []}
        parent["items"].append(sub)
        stack.append((indent, sub))
    return root["items"]


# ---------------------------------------------------------------- 画面に作る
class MenuItem:
    """画面に作ったメニューの項目（ui.items に (種類, MenuItem, 変数) で入れる）"""

    def __init__(self, menu, index):
        self.menu, self.index = menu, index

    def cget(self, option):
        return self.menu.entrycget(self.index, option)

    def configure(self, **kw):
        self.menu.entryconfigure(self.index, **kw)

    def invoke(self):
        self.menu.invoke(self.index)


def is_aqua(win):
    try:
        return win.tk.call("tk", "windowingsystem") == "aqua"
    except tk.TclError:
        return sys.platform == "darwin"


def build_menubar(win, doc, ui, handlers):
    """レイアウトの menu から win（tk.Tk / tk.Toplevel）のメニューバーを作り、項目を ui.items に
    入れる。項目のキーと、handlers の on_key_<キー> を win に結び付ける"""
    aqua = is_aqua(win)
    entries = doc.get("menu") or []
    if entries:
        bar = tk.Menu(win, tearoff=0)
        for top in entries:
            if isinstance(top, dict) and isinstance(top.get("items"), list):
                sub = tk.Menu(bar, tearoff=0)
                bar.add_cascade(label=top.get("label", ""), menu=sub)
                _add_items(sub, top["items"], win, ui, handlers, aqua)
        win.configure(menu=bar)
        ui._menubar = bar
    build_popups(win, doc, ui, handlers)

    if handlers is None:
        return
    taken = set(ui._menu_keys)
    for name in sorted(vars(handlers)):
        fn = getattr(handlers, name)
        if not callable(fn) or name[len("on_") :] in ui.items:
            continue
        try:
            key = key_of_handler(name)
        except ValueError:
            continue  # 読めないキーは、画面を開くときの警告で知らせる
        if key is None or key in taken:
            continue
        _bind_key(win, key, aqua, lambda fn=fn: ui._call(fn), ui)


def bind_part_keys(frame, ui, handlers):
    """パネルに埋め込んだ画面（パーツ。中身は frame）の handlers の on_key_<キー> を、
    カーソルがパーツの中にあるときだけ呼ぶように結び付ける。埋め込む側の画面のキー
    （メニューの項目のキー・on_key_）より先に呼ぶ。部品を作り終えてから呼ぶ"""
    if handlers is None:
        return
    aqua = is_aqua(frame)
    tag = f"hougan_part{frame.winfo_id()}"
    bound = False
    for name in sorted(vars(handlers)):
        fn = getattr(handlers, name)
        if not callable(fn) or name[len("on_") :] in ui.items:
            continue
        try:
            key = key_of_handler(name)
        except ValueError:
            continue  # 読めないキーは、画面を開くときの警告で知らせる
        if key is None:
            continue

        def handle(event, key=key, fn=fn):
            if not fires_on(key, event.widget.winfo_class()):
                return None
            ui._call(fn)
            return "break"  # 埋め込む側の画面のキーは呼ばない

        ui._key_handlers[key] = lambda handle=handle, w=frame: handle(_Pressed(w))
        for seq in key.sequences(aqua):
            frame.bind_class(tag, seq, handle)
        bound = True
    if not bound:
        return
    todo = [frame]
    while todo:
        w = todo.pop()
        todo.extend(w.winfo_children())
        tags = list(w.bindtags())
        if tag not in tags:  # 部品のクラスの名札の直前（ui.bind_key で付けたキーは先のまま）
            cls = w.winfo_class()
            tags.insert(tags.index(cls) if cls in tags else 0, tag)
            w.bindtags(tuple(tags))


class _Pressed:
    """テストや ui._key_handlers から呼ぶときの、キーを押した部品の代わり"""

    def __init__(self, widget):
        self.widget = widget


def build_popups(win, doc, ui, handlers, keys=True):
    """レイアウトの popups から右クリックメニューを作って ui._popups に入れ、
    項目を ui.items に入れる。keys が False なら（既存のアプリに埋め込んだ画面）、
    項目のキーを結び付けず、表示もしない"""
    aqua = is_aqua(win)
    for pid, entries in popup_menus(doc).items():
        if not isinstance(entries, list) or pid in ui.items or pid in ui._popups:
            continue  # 書き方の誤りは、画面を開くときの警告で知らせる
        popup = tk.Menu(win, tearoff=0)
        _add_items(popup, entries, win, ui, handlers, aqua, keys)
        ui._popups[pid] = popup


def _add_items(menu, entries, win, ui, handlers, aqua, keys=True):
    for e in entries:
        if e == "-":
            menu.add_separator()
            continue
        if not isinstance(e, dict):
            continue
        if isinstance(e.get("items"), list):
            sub = tk.Menu(menu, tearoff=0)
            menu.add_cascade(label=e.get("label", ""), menu=sub)
            _add_items(sub, e["items"], win, ui, handlers, aqua, keys)
            continue
        wid = e.get("id")
        if not isinstance(wid, str) or not wid or wid in ui.items:
            continue  # 書き方の誤りは、画面を開くときの警告で知らせる
        fn = getattr(handlers, "on_" + wid, None) if handlers else None

        def fire(fn=fn):
            if callable(fn):
                ui._call(fn)

        opts = {"label": e.get("label", ""), "command": fire}
        key = None
        if e.get("key") and keys:
            try:
                key = parse_key(e["key"])
                opts["accelerator"] = key.label(aqua)
            except ValueError:
                key = None
        var = None
        if "check" in e:
            var = tk.BooleanVar(win, value=bool(e["check"]))
            menu.add_checkbutton(variable=var, **opts)
            kind = "menucheck"
        else:
            menu.add_command(**opts)
            kind = "menuitem"
        item = MenuItem(menu, menu.index("end"))
        ui.items[wid] = (kind, item, var)
        if key is not None:
            ui._menu_keys[key] = wid
            _bind_key(win, key, aqua, item.invoke, ui)  # 使えなくした項目は、キーでも選ばれない


def _bind_key(win, key, aqua, action, ui):
    """key を押すと action() を呼ぶように win に結び付ける。押したときの処理は
    ui._key_handlers[key] にも入れておく（テストや、キーを押したことにして呼ぶため）"""

    def handle(event=None):
        try:
            focus = win.focus_get()
        except (KeyError, tk.TclError):  # 選択肢の一覧など、tkinter が知らない部品
            focus = None
        if not fires_on(key, focus.winfo_class() if focus is not None else None):
            return None
        action()
        return "break"

    ui._key_handlers[key] = handle
    tag = input_key_tag(win)
    for seq in key.sequences(aqua):
        win.bind(seq, handle)
        # 入力欄では、入力欄のもともとの動き（Ctrl+D で 1 文字消すなど）より先に呼ぶ
        # （guard_inputs で、入力欄の名札の前にこの名札を入れる。呼んだら入力欄の動きはしない）
        win.bind_class(tag, seq, handle)


def input_key_tag(win):
    """画面 win のショートカットキーを、入力欄で先に受ける名札（bindtags）の名前"""
    return f"hougan_keys{win.winfo_id()}"


def guard_inputs(win):
    """画面 win の中の入力欄（文字を入力する部品）に、ショートカットキーを先に受ける名札を入れる。
    部品を作り終えてから呼ぶ（埋め込んだパーツの中の入力欄にも入れる）"""
    tag = input_key_tag(win)
    todo = [win]
    while todo:
        w = todo.pop()
        todo.extend(w.winfo_children())
        if w.winfo_class() in TEXT_INPUT_CLASSES:
            tags = list(w.bindtags())
            if tag not in tags:  # 部品のクラスの名札の直前（ui.bind_key で付けたキーは先のまま）
                cls = w.winfo_class()
                tags.insert(tags.index(cls) if cls in tags else 0, tag)
                w.bindtags(tuple(tags))


def check_key_handlers(names, doc, ids):
    """関数名 names のうち on_key_ で始まるもの（部品・メニューの id ids の on_<id> を除く）の
    問題を文章のリストで返す"""
    taken = menu_keys(doc)
    problems = []
    for name in sorted(set(names)):
        if not name.startswith(HANDLER_PREFIX) or name[len("on_") :] in ids:
            continue
        try:
            key = key_of_handler(name)
        except ValueError as err:
            problems.append(f"{name}: {err}")
            continue
        if key in taken:
            problems.append(
                f"{name}: {key.label()} はメニューの「{taken[key]}」に付いているので呼ばれません"
            )
    return problems
