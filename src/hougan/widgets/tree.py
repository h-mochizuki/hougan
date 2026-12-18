"""ツリー（tree）の部品"""

import os
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from hougan import core
from hougan.widgets.common import _auto_bar, _QuietSelect
from hougan.widgets.image import load_photo


def tree_items_from_text(text):
    """ツリーの初めの項目を、レイアウトの文字「親/子,親/子2,別の親」から作る（同じ親はまとめる）"""
    items = []
    for line in core.split_items(text):
        level = items
        for name in [n.strip() for n in line.split("/") if n.strip()]:
            found = next((i for i, it in enumerate(level) if _item_text(it) == name), None)
            if found is None:
                level.append(name)
                found = len(level) - 1
            if not isinstance(level[found], tuple):
                level[found] = (name, [])
            level = level[found][1]
    return [_drop_empty(it) for it in items]


def _item_text(item):
    return item if isinstance(item, str) else item[0]


def _drop_empty(item):
    """子の無い (文字, []) を文字だけにする"""
    if isinstance(item, tuple):
        return (item[0], [_drop_empty(c) for c in item[1]]) if item[1] else item[0]
    return item


ICON_GAP = 4  # ツリーのアイコンと文字の間（px）


class TreeView(_QuietSelect, tk.Frame):
    """ツリー（ttk.Treeview）。ui.tree(id) で取り出し、開く・閉じる・消すなどをする。

    項目の書き方（ui.set_items / ui.items_of）:
    - 子の無い項目は文字だけ: "りんご"
    - 子のある項目は (文字, [子の項目, ...]): ("果物", ["りんご", "みかん"])
    - 値（プログラムで使う、見せる文字とは別のもの）を持たせるときは辞書:
      {"text": "a.txt", "value": "C:/data/a.txt", "children": [...]}（value・children は省略可）
    - 文字の左にアイコン（PNG・GIF。16×16 くらい）を出すときも辞書:
      {"text": ..., "icon": "folder.png"}
      （レイアウトのファイルからの相対パスでもよい。同じ画像は 1 度だけ読む）
    - 子を「あとで読む」ときは、子のリストの代わりに None:
      ("写真", None)・{"text": ..., "children": None}
      開ける印（▷）だけ出し、使う人が開いたときに on_<id>_open(ui) で set_children を呼んで入れる
    項目は、根元からたどる文字のリスト（パス。例: ["果物", "りんご"]）で指す。

    selected_path: 選んでいる項目のパス（選んでいなければ None）
    selected_value: 選んでいる項目の値（値の無い項目や、選んでいなければ None）
    selected_text: 選んでいる項目の文字（選んでいなければ ""）
    opened_path / opened_value: いちばん最近、使う人が開いた項目のパス / 値
    （on_<id>_open の中で読む）"""

    def __init__(self, parent, on_select, on_open=None, open_name="on_<id>_open", base_dir=None):
        super().__init__(parent)
        self.tree = ttk.Treeview(self, show="tree", selectmode="browse")
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=_auto_bar(vsb), xscrollcommand=_auto_bar(hsb))
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        # Treeview の項目 id -> {"text", "value", "dict"（辞書で書いたか）,
        #                        "lazy"（子をまだ読んでいない）}
        self.nodes = {}
        self._placeholders = set()  # 子をまだ読んでいない項目に入れておく、仮の子（▷ を出すため）
        self._on_open, self._open_name = on_open, open_name
        self._opened = None  # いちばん最近、使う人が開いた項目の id
        self._base_dir = base_dir  # アイコンのファイル名を、この場所からの相対パスとして読む
        self._icons = {}  # アイコンのファイルのパス → 読んだ画像（同じ画像は 1 度だけ読む）
        self._watch_select(on_select)
        # 使う人が開いたとき（▷・ダブルクリック・→ キー）。開いた項目に Tk がフォーカスを移す
        self.tree.bind("<<TreeviewOpen>>", self._opening)

    # --- 項目を入れる・読む --------------------------------------------------------

    def set_items(self, items):
        """項目を入れ替える。同じパスの項目は、開き具合と選択を保つ
        （ファイルを消したあとに入れ直しても、開いていたフォルダは開いたまま）"""
        self._fill("", items)

    def set_children(self, path, items):
        """項目 path の子を入れ替える（「あとで読む」項目の中身を入れる、など）。
        孫の開き具合と選択は、set_items と同じく保つ"""
        iid = self._need(path)
        self._fill(iid, items)
        self.nodes[iid]["lazy"] = False

    def _fill(self, parent, items):
        """parent（"" なら一番上）の子を items にする。同じパスの項目の開き具合と選択を保つ。
        「あとで読む」（None）項目は、パスも値も同じ項目をもう読んでいれば、読んであった中身を残す
        （フォルダを読み直しても、開いていた中のフォルダが閉じないように。値が変われば読み直す）"""
        if not isinstance(items, list | tuple):
            raise ValueError(f"ツリーの項目は、リストで渡してください: {items!r}")
        parsed = [self._parse(it) for it in items]
        opened = {self.path_of(i) for i in self._all() if self.tree.item(i, "open")}
        chosen = self.selected_path
        loaded = {  # 読んである項目のパス → (値, その子（書き方をそろえたもの）)
            self.path_of(i): (
                self.nodes[i]["value"],
                [self._parse(self._export(c)) for c in self._kids(i)],
            )
            for i in self._all(parent)
            if not self.nodes[i]["lazy"]
        }

        def change():
            for c in self.tree.get_children(parent):
                self._forget_node(c)
                self.tree.delete(c)
            for it in parsed:
                self._insert(parent, it, loaded)
            for i in self._all(parent):  # まだ読んでいない項目は開かない（仮の子が見えるので）
                if self.path_of(i) in opened and not self.nodes[i]["lazy"]:
                    self.tree.item(i, open=True)
            iid = self._find(chosen) if chosen else None
            if iid:
                self.tree.selection_set(iid)
            elif self.tree.selection():
                self.tree.selection_remove(*self.tree.selection())

        self._quietly(change)

    def _forget_node(self, iid):
        """項目 iid と、その子の記録を消す（Treeview から消す前に）"""
        for c in self.tree.get_children(iid):
            self._forget_node(c)
        self.nodes.pop(iid, None)
        self._placeholders.discard(iid)

    def items(self):
        """項目を、set_items と同じ書き方のリストで返す（まだ読んでいない子は None）"""
        return [self._export(i) for i in self._kids("")]

    def _parse(self, item):
        """書き方を確かめて、(文字, 値, 辞書で書いたか, [子]) にする"""
        if isinstance(item, str):
            return (item, None, False, [], None)
        if isinstance(item, dict):
            if not isinstance(item.get("text"), str):
                raise ValueError(f'ツリーの項目の辞書には、文字 "text" を書いてください: {item!r}')
            children = item.get("children", [])
            if children is not None and not isinstance(children, list | tuple):
                raise ValueError(
                    f'ツリーの項目の "children" は、項目のリストか None にしてください: {item!r}'
                )
            icon = item.get("icon")
            if icon is not None:
                self._icon(icon, item)  # 読めるかを、入れ替える前に確かめる
            children = self._parse_children(children, item)
            return (item["text"], item.get("value"), True, children, icon)
        if (
            isinstance(item, list | tuple)
            and len(item) == 2
            and isinstance(item[0], str)
            and (item[1] is None or isinstance(item[1], list | tuple))
        ):
            return (item[0], None, False, self._parse_children(item[1], item), None)
        raise ValueError(
            'ツリーの項目は、文字（"りんご"）か、(文字, [子の項目]) か、'
            f'辞書（{{"text": ..., "value": ..., "children": [...]}}）で書いてください: {item!r}'
        )

    def _parse_children(self, children, item):
        """子のリスト。None（あとで読む）はそのまま。読む関数（on_<id>_open）が無ければエラー"""
        if children is None:
            if self._on_open is None:
                raise ValueError(
                    f"子を「あとで読む」（None）項目がありますが、開いたときに中身を入れる "
                    f"{self._open_name}(ui) が handlers にありません: {item!r}"
                )
            return None
        return [self._parse(c) for c in children]

    def _insert(self, parent, parsed, loaded=None):
        """項目を入れる。loaded（パス → (値, 子)）は、もう読んであった項目"""
        text, value, as_dict, children, icon = parsed
        if icon is None:
            iid = self.tree.insert(parent, "end", text=text)
        else:
            iid = self.tree.insert(parent, "end", text=text, image=self._icon(icon))
        self.nodes[iid] = {"text": text, "value": value, "dict": as_dict, "lazy": False}
        self.nodes[iid]["icon"] = icon
        if children is None and loaded:
            old_value, old_children = loaded.get(self.path_of(iid), (None, None))
            if old_children is not None and old_value == value:
                children = old_children
        if children is None:  # 仮の子を入れて、開ける印（▷）を出す
            self.nodes[iid]["lazy"] = True
            self._placeholders.add(self.tree.insert(iid, "end", text=""))
            return
        for c in children:
            self._insert(iid, c, loaded)

    def _export(self, iid):
        node = self.nodes[iid]
        if node["lazy"]:
            children = None
        else:
            children = [self._export(c) for c in self._kids(iid)]
        if node["dict"]:
            out = {"text": node["text"]}
            if node["value"] is not None:
                out["value"] = node["value"]
            if node["icon"] is not None:
                out["icon"] = node["icon"]
            if children or children is None:
                out["children"] = children
            return out
        if children is None:
            return (node["text"], None)
        return (node["text"], children) if children else node["text"]

    def _icon(self, path, item=None):
        """アイコンの画像（読んだものは使い回す）。読めなければ ValueError。
        行より背の高い画像なら、行を高くする（画像が切れないように）"""
        if not isinstance(path, str) or not path:
            raise ValueError(f'ツリーの項目の "icon" は、画像のファイル名にしてください: {item!r}')
        full = path
        if self._base_dir and not os.path.isabs(full):
            full = os.path.join(self._base_dir, full)
        if full in self._icons:
            return self._icons[full]
        try:
            img = load_photo(self.tree, full)
        except OSError:
            raise ValueError(f"ツリーのアイコンの画像のファイルがありません: {path}") from None
        except tk.TclError:
            raise ValueError(
                f"ツリーのアイコンを、画像として読めません（PNG・GIF にしてください）: {path}"
            ) from None
        # 右に透明なすき間を足す（ttk のツリーは、アイコンと文字の間を空けないので）
        padded = tk.PhotoImage(master=self.tree, width=img.width() + ICON_GAP, height=img.height())
        padded.tk.call(padded, "copy", img, "-to", 0, 0)
        self._icons[full] = padded
        self._fit_rows(img.height())
        return padded

    def _fit_rows(self, height):
        """行の高さを、高さ height の画像が収まるようにする（今の高さで足りていれば変えない）"""
        style = ttk.Style(self)
        name = self.tree.cget("style") or "Treeview"
        try:
            now = int(style.lookup(name, "rowheight") or 0)
        except ValueError:
            now = 0
        if not now:
            now = tkfont.nametofont("TkDefaultFont").metrics("linespace") + 2
        if height + 2 <= now:
            return
        own = f"Hougan{id(self)}.Treeview"  # このツリーだけの見た目（ほかのツリーは変えない）
        style.configure(own, rowheight=height + 2)
        self.tree.configure(style=own)

    def _kids(self, iid):
        """項目 iid の子（仮の子は除く）"""
        return [c for c in self.tree.get_children(iid) if c not in self._placeholders]

    # --- 開いたとき --------------------------------------------------------------

    def _opening(self, _=None):
        """使う人が項目を開いた: on_<id>_open(ui) を呼ぶ（その中で set_children を呼べば、
        開いた項目の中身が入る）。プログラムから開いたとき（open）は呼ばれない"""
        iid = self.tree.focus()
        if not iid or iid not in self.nodes:
            return
        self._opened = iid
        if self._on_open:
            self._on_open()

    @property
    def opened_path(self):
        iid = self._opened
        return list(self.path_of(iid)) if iid in self.nodes else None

    @property
    def opened_value(self):
        iid = self._opened
        return self.nodes[iid]["value"] if iid in self.nodes else None

    def is_loaded(self, path):
        """項目の子を読んであるか
        （「あとで読む」（None）で入れて、まだ set_children していなければ False）"""
        return not self.nodes[self._need(path)]["lazy"]

    # --- 項目を指す ----------------------------------------------------------------

    def _all(self, parent=""):
        """項目の id（上から順。子も）"""
        for i in self._kids(parent):
            yield i
            yield from self._all(i)

    def path_of(self, iid):
        """項目の id → パス（文字のタプル）"""
        path = []
        while iid:
            path.append(self.nodes[iid]["text"])
            iid = self.tree.parent(iid)
        return tuple(reversed(path))

    def _find(self, path):
        """パス（文字のリスト。文字 1 つなら、上から探して最初にその文字の項目）→ 項目の id"""
        if isinstance(path, str):
            return next((i for i in self._all() if self.nodes[i]["text"] == path), None)
        iid = ""
        for name in path:
            iid = next(
                (c for c in self._kids(iid) if self.nodes[c]["text"] == str(name)),
                None,
            )
            if iid is None:
                return None
        return iid or None

    def _need(self, path):
        iid = self._find(path)
        if iid is None:
            raise ValueError(f"ツリーに、その項目がありません: {path!r}")
        return iid

    # --- 選ぶ ----------------------------------------------------------------------

    def _chosen(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    @property
    def selected_path(self):
        iid = self._chosen()
        return list(self.path_of(iid)) if iid else None

    @property
    def selected_value(self):
        iid = self._chosen()
        return self.nodes[iid]["value"] if iid else None

    @property
    def selected_text(self):
        iid = self._chosen()
        return self.nodes[iid]["text"] if iid else ""

    def select(self, path):
        """項目を選ぶ（親を開いて見えるようにする）。None か、無い項目なら選択を外す。
        path はパス（["果物", "りんご"]）か、文字 1 つ（上から探して最初の項目）"""
        iid = self._find(path) if path is not None else None
        self._select_iid(iid)

    def _select_iid(self, iid):
        def change():
            if iid:
                self._show(iid)
                self.tree.selection_set(iid)
                self.tree.focus(iid)
            elif self.tree.selection():
                self.tree.selection_remove(*self.tree.selection())

        self._quietly(change)

    def _show(self, iid):
        parent = self.tree.parent(iid)
        while parent:
            self.tree.item(parent, open=True)
            parent = self.tree.parent(parent)
        self.tree.see(iid)

    # --- 開く・閉じる・消す ----------------------------------------------------------

    def open(self, path):
        """項目を開く（親も開いて見えるようにする）。on_<id>_open は呼ばないので、
        まだ読んでいない項目は、先に set_children で中身を入れておく"""
        iid = self._need(path)
        if self.nodes[iid]["lazy"]:
            raise ValueError(
                f"ツリーの項目 {list(self.path_of(iid))!r} の中身をまだ読んでいません。"
                "先に set_children で中身を入れてから開いてください"
            )
        self._show(iid)
        self.tree.item(iid, open=True)

    def close(self, path):
        """項目を閉じる"""
        self.tree.item(self._need(path), open=False)

    def is_open(self, path):
        return bool(self.tree.item(self._need(path), "open"))

    def open_all(self):
        """全部開く（子をまだ読んでいない項目は開かない）"""
        for i in self._all():
            if not self.nodes[i]["lazy"]:
                self.tree.item(i, open=True)

    def close_all(self):
        for i in self._all():
            self.tree.item(i, open=False)

    def remove(self, path=None):
        """項目を消す（子も一緒に）。path を省くと、選んでいる項目
        （同じ文字の項目が並んでいても、選んでいるものを消す）"""
        iid = self._chosen() if path is None else self._need(path)
        if iid is None:
            return

        def change():
            self._forget_node(iid)
            self.tree.delete(iid)

        self._quietly(change)

    def _clicked(self, y):
        """マウスの位置 y の項目を、選んだことにする（右クリック用。on_<id> は呼ばない）"""
        self._select_iid(self.tree.identify_row(y) or None)

    def _active(self):
        return "disabled" not in self.tree.state()
