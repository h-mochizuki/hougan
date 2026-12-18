"""handlers から画面を読み書きするための窓口（UI）"""

import contextlib
import os
import platform
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

from hougan import checks, core, errors, menu, tips
from hougan.widgets.build import _place as place

# WSL で、Windows 側の既定のブラウザでページを開くコマンド（上から順に、あるものを使う）
WSL_OPENERS = ("wslview", "explorer.exe")

POLL_MS = 50  # 別スレッドからの依頼（ui.post）を確認する間隔(ms)
# 閉じるときに、動いている別スレッドの処理（ui.run_in_thread）が終わるのを待つ長さ(秒)。
# 画面ごとに ui.thread_wait で変えられる
THREAD_WAIT_SECONDS = 10
_waiting = set()  # 閉じる途中で、別スレッドの処理が終わるのを待っている画面の UI

# ui.values() でまとめて読む部品（人が入力・選択する部品）
CLOSE_MESSAGE = "閉じてもよろしいですか？"
CLOSE_SAVE_MESSAGE = "保存していない変更があります。保存してから閉じますか？"

MENU_TYPES = ("menuitem", "menucheck")  # メニューの項目（hougan.menu が作る）
# ui.bind_key でキーを登録できる部品（カーソルが入る部品）
KEY_TYPES = (
    "button", "entry", "checkbox", "combobox", "listbox", "table", "tree", "text", "radio",
    "spinbox", "scale", "canvas", "custom",
)  # fmt: skip

INPUT_TYPES = (
    "entry", "text", "checkbox", "combobox", "listbox", "table", "tree", "radio", "spinbox",
    "scale",
)  # fmt: skip


class UI:
    """1つの画面（ウィンドウ）に対応する、handlers 向けの窓口。

    root: その画面のウィンドウ（メイン画面は tk.Tk、ui.open で開いた画面は tk.Toplevel。
          hougan.embed で既存のアプリに出した画面は tk.Frame か tk.Toplevel）
    data: ui.open / ui.open_modal で渡された値（メイン画面は runner.run の data。省略すると None）
    """

    def __init__(self, root, *, layout_path=None, data=None, parent=None):
        self.root = root
        self.layout_path = layout_path
        self.data = data
        self.parent = parent  # 開いた側の画面の UI（メイン画面は None）
        self.children = []  # この画面から開いて、まだ開いている画面の UI
        self.result = None  # ui.close(結果) で渡された結果
        self.items = {}  # id -> (type, tkウィジェット, 変数 or None)
        self.outer = {}  # id -> 部品のいちばん外側の tkウィジェット（画面に置いているもの）
        self._disabled = set()  # ui.disable で使えなくしている部品の id
        self._builders = []  # 自由枠の (id, build_<id>)。画面の部品がそろってから呼ぶ
        self._menubar = None  # メニューバー（tk.Menu。レイアウトに menu が無ければ None）
        self._menu_keys = {}  # メニューの項目に付けたキー: menu.Key -> 項目の id
        self._popups = {}  # 右クリックメニュー: id -> tk.Menu（レイアウトの popups）
        self._key_handlers = {}  # ショートカットキー: menu.Key -> 押したときの処理
        self._widget_keys = {}  # ui.bind_key で登録したキー: (id, menu.Key) -> 押したときの処理
        self.quiet = False  # ui.set で値を入れている間は True（その間は on_<id> を呼ばない）
        self.timers = {}  # 番号 -> [関数, tkのafter id]
        self._next_tid = 1
        self.shutdown = None  # handlers の shutdown(ui)。screen.open_window で設定する
        # 1 マスの倍率の指定（None は自動。実際にかかった倍率ではない）。開く画面に引き継ぐ
        self._scale = None
        # 実際にかかった倍率（画面の 1 マスの px ÷ レイアウトの 1 マスの px）。
        # キャンバスに、レイアウトと同じ大きさで描くとき（cv.set_zoom(ui.scale)）に使う
        self.scale = 1.0
        self._on_close = None  # 閉じたあとに呼ぶ関数（ui.open の done 用）
        # 閉じるときの確認: (文, 保存する関数 or None)。None なら確認しない
        self._close_confirm = None
        self._close_fns = []  # ui.on_close で登録した、閉じたときに呼ぶ関数
        self._checks = {}  # 入力チェック: id -> 決まり（hougan.checks）
        self._check_names = {}  # 入力チェックのエラーの文に使う、部品の名前
        self._check_touched = set()  # 一度確かめた部品（直すとその場で赤い枠を外す）
        self._check_bound = set()  # 入力チェックのためにイベントを結び付けた部品
        self._tips = {}  # ツールチップ: id -> hougan.tips.Tip
        self._threads = set()  # ui.run_in_thread で動かしていて、まだ終わっていないスレッド
        self._stop = threading.Event()  # 閉じる合図（別スレッドから ui.is_closing() で見る）
        self._finish = None  # 別スレッドの終わりを待ったあとにする、閉じる処理の残り
        self.thread_wait = THREAD_WAIT_SECONDS
        self._app = root._root()  # アプリの tk.Tk（この画面が消えたあとも、待つのに使う）
        self._closed = False
        self._closing = False
        self._posted = queue.Queue()  # 別スレッドからの依頼: (関数, 引数)
        self._poll_id = None
        self._poll()
        root.bind("<Destroy>", self._destroyed, add="+")

    # --- 部品 ---------------------------------------------------------------
    def _item(self, wid):
        if wid not in self.items:
            raise errors.UnknownIdError(wid, list(self.items))
        return self.items[wid]

    def _valued_item(self, wid, method):
        """値を持つ部品だけ返す（パネル／タブは値を持たないので、分かりやすいエラーにする）"""
        t, w, var = self._item(wid)
        if t in errors.NO_VALUE_TYPES:
            raise errors.NoValueError(wid, t, method)
        return t, w, var

    def _run_builders(self):
        """自由枠の build_<id>(ui, frame) を、置いた順に呼ぶ
        （画面の部品がそろったあと、startup の前）。
        戻り値は ui.custom(id) で取り出せ、get() / set(値) があれば ui.get / ui.set が使う"""
        builders, self._builders = self._builders, []
        for wid, fn in builders:
            frame = self.items[wid][1]
            try:
                obj = fn(self, frame)
            except Exception as e:
                errors.report_error(self.root, fn.__name__, e)
                continue
            self.items[wid] = ("custom", frame, obj)

    def custom(self, wid):
        """自由枠の build_<id> が返したもの（何も返さなかったときは、枠の tk.Frame）"""
        t, w, obj = self._item(wid)
        if t != "custom":
            raise TypeError(f"ui.custom は自由枠だけで使えます（'{wid}' は {t}）")
        return w if obj is None else obj

    def canvas(self, wid):
        """キャンバスの描画の窓口（hougan.widgets.CanvasArea）。cv.line(...) などで描く"""
        t, w, area = self._item(wid)
        if t != "canvas":
            raise TypeError(f"ui.canvas はキャンバスだけで使えます（'{wid}' は {t}）")
        return area

    def tree(self, wid):
        """ツリーの窓口（hougan.widgets.TreeView）。開く・閉じる・消す、選んだ項目の値を読むなど"""
        t, w, _ = self._item(wid)
        if t != "tree":
            raise TypeError(f"ui.tree はツリーだけで使えます（'{wid}' は {t}）")
        return w

    def sort(self, wid, column, descending=False):
        """表を column 列で並べ替える（見出しを押したのと同じ）。column は列の番号（0 から）か
        見出しの文字。None なら入れた順に戻す。並べ替えは見た目だけで、ui.get・ui.selected_index・
        ui.items_of は入れた順のまま"""
        w = self._table(wid, "sort")
        if column is not None:
            column = self._column(wid, w, column)
        w.sort(column, descending)

    def sorted_by(self, wid):
        """表を並べている (列の番号, 降順か)。並べていなければ None"""
        return self._table(wid, "sorted_by").sorted_by

    def edited(self, wid):
        """表で最後に書き換えられたセルの (行の番号, 列の番号)（on_<id>_edit の中で使う）。
        行の番号は、並べ替えていても入れた順の番号（ui.get・ui.items_of と同じ）。
        まだ書き換えられていなければ None"""
        return self._table(wid, "edited").last_edit

    def set_cell(self, wid, row, column, value):
        """表の row 行（入れた順の番号）column 列（番号か見出しの文字）のセルを value にする。
        on_<id>_edit は呼ばない"""
        w = self._table(wid, "set_cell")
        w.set_cell(row, self._column(wid, w, column), value)

    @staticmethod
    def _column(wid, w, column):
        try:
            return w.column_index(column)
        except ValueError as e:
            raise ValueError(f"表 '{wid}' の{e}") from None

    def _table(self, wid, method):
        t, w, _ = self._item(wid)
        if t != "table":
            raise TypeError(f"ui.{method} は表だけで使えます（'{wid}' は {t}）")
        return w

    def selected_path(self, wid):
        """ツリーで選ばれている項目の、根元からの文字のリスト（["果物", "りんご"]）。
        選ばれていなければ None"""
        return self.tree(wid).selected_path

    def get(self, wid):
        t, w, var = self._valued_item(wid, "get")
        if t == "custom":
            if not callable(getattr(var, "get", None)):
                raise errors.CustomValueError(wid, "get")
            return var.get()
        if t in ("entry", "display", "combobox", "radio"):
            return var.get()
        if t == "spinbox":
            try:
                return int(var.get())
            except ValueError:
                return None  # 空など、数になっていないとき
        if t == "scale":
            return var.get()
        if t == "checkbox":
            return bool(var.get())
        if t == "text":
            return w.get("1.0", "end-1c")
        if t == "listbox":
            lb = w.listbox
            sel = lb.curselection()
            return lb.get(sel[0]) if sel else ""
        if t == "table":
            i = w.selected_index()
            return list(w.data[i]) if i is not None else []
        if t == "tree":
            return w.selected_text
        if t == "progress":
            return round(float(w["value"]))  # 0〜100 の整数
        if t == "image":
            return w.path
        if t == "menucheck":
            return bool(var.get())
        if t == "menuitem":
            return w.cget("label")
        return w.cget("text")  # label / button

    def set(self, wid, value):
        t, w, var = self._valued_item(wid, "set")
        if t == "custom":
            if not callable(getattr(var, "set", None)):
                raise errors.CustomValueError(wid, "set")
            var.set(value)
            return
        self.quiet = True
        try:
            with self._unlocked(t, w):
                self._set(t, w, var, value)
        finally:
            self.quiet = False
        if wid in self._checks:
            checks.refresh(self, wid)

    @contextlib.contextmanager
    def _unlocked(self, t, w):
        """使えなくしてある複数行入力・リストは、プログラムからも中身や選択を
        変えられない（Tk の決まり）。ui.set / ui.set_items の間だけ使える状態に戻す"""
        target = w.listbox if t == "listbox" else w
        locked = t in ("text", "listbox") and str(target.cget("state")) == "disabled"
        if locked:
            target.configure(state="normal")
        try:
            yield
        finally:
            if locked:
                target.configure(state="disabled")

    def _set(self, t, w, var, value):
        if t in ("entry", "display", "combobox", "radio"):
            var.set(str(value))
        elif t in ("spinbox", "scale"):
            lo, hi = w.range
            n = min(hi, max(lo, round(float(value))))  # 範囲に収める
            var.set(n)
            if t == "scale":
                w.last = n
        elif t == "checkbox":
            var.set(bool(value))
        elif t == "text":
            w.delete("1.0", "end")
            w.insert("1.0", str(value))
            w.edit_modified(False)
        elif t == "listbox":
            lb = w.listbox
            lb.selection_clear(0, "end")
            for i in range(lb.size()):
                if lb.get(i) == str(value):
                    lb.selection_set(i)
        elif t == "table":
            # 行番号なら その行、行（値のリスト）なら同じ値の最初の行を選ぶ。無ければ選択なし
            if isinstance(value, int) and not isinstance(value, bool):
                w.select(value)
            else:
                row = [str(v) for v in value] if isinstance(value, list | tuple) else None
                w.select(w.data.index(row) if row in w.data else None)
        elif t == "tree":
            # パス（["果物", "りんご"]）か、文字（上から探して最初の項目）。無ければ選択なし
            w.select(list(value) if isinstance(value, list | tuple) else str(value))
        elif t == "progress":
            w["value"] = min(100, max(0, round(float(value))))  # 0〜100 に収める
        elif t == "image":
            w.load(value, strict=True)
        elif t == "menucheck":
            var.set(bool(value))
        elif t == "menuitem":
            w.configure(label=str(value))
        else:
            w.config(text=str(value))

    LABEL_TYPES = ("menuitem", "menucheck", "button", "label", "checkbox")

    def set_label(self, wid, text):
        """部品の名前（見えている文字）を変える。メニューの項目（チェック付きも）・ボタン・ラベル・
        チェックボックスに使える（チェック付きの項目とチェックボックスは、ui.set ではチェックが
        変わるので、名前はこちらで変える）。on_<id> は呼ばれない"""
        t, w, _ = self._item(wid)
        if t not in self.LABEL_TYPES:
            raise TypeError(
                f"ui.set_label は '{wid}'（{t}）には使えません"
                "（使えるのは、メニューの項目・ボタン・ラベル・チェックボックス）"
            )
        if t in MENU_TYPES:
            w.configure(label=str(text))
        else:
            w.config(text=str(text))

    def set_items(self, wid, items):
        """combobox / listbox / radio の選択肢、table の行、tree の項目を入れ替える"""
        t, w, var = self._item(wid)
        if t == "radio":
            w.rebuild(items)
            self._tag_key_targets(wid)  # 作り直したボタンにも、登録したキーを付ける
        elif t == "combobox":
            w["values"] = list(items)
        elif t == "listbox":
            with self._unlocked(t, w):
                w.listbox.delete(0, "end")
                for s in items:
                    w.listbox.insert("end", s)
        elif t == "table":
            w.set_rows(items)
        elif t == "tree":
            w.set_items(items)

    def items_of(self, wid):
        t, w, var = self._item(wid)
        if t == "combobox":
            return list(w["values"])
        if t == "listbox":
            return list(w.listbox.get(0, "end"))
        if t == "radio":
            return list(w.items)
        if t == "table":
            return [list(row) for row in w.data]
        if t == "tree":
            return w.items()
        return []

    def selected_index(self, wid):
        """リスト・表で選ばれている項目（行）の番号（0 始まり）。選ばれていなければ None"""
        t, w, var = self._item(wid)
        if t == "listbox":
            sel = w.listbox.curselection()
            return sel[0] if sel else None
        if t == "table":
            return w.selected_index()
        raise TypeError(f"selected_index はリストと表だけで使えます（'{wid}' は {t}）")

    def select_index(self, wid, index):
        """リスト・表の index 番（0 始まり）の項目（行）を選ぶ。None なら選択を外す。
        ui.set と同じく、on_<id> は呼ばない"""
        t, w, _ = self._item(wid)
        if t not in ("listbox", "table"):
            raise TypeError(f"select_index はリストと表だけで使えます（'{wid}' は {t}）")
        count = w.listbox.size() if t == "listbox" else len(w.data)
        if index is not None and (
            isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < count
        ):
            raise IndexError(
                f"'{wid}' に {index!r} 番の項目はありません（0〜{count - 1}。項目は {count} 個）"
            )
        if t == "table":
            w.select(index)
            return
        w.listbox.selection_clear(0, "end")
        if index is not None:
            w.listbox.selection_set(index)
            w.listbox.see(index)

    # --- 使えなくする・隠す・カーソルを移す ---------------------------------
    # wid は id か、id のリスト（まとめて変える）。
    # パネル／タブを指定すると、中の部品すべてが変わる。
    def enable(self, wid, on=True):
        """部品を使える（押せる・入力できる）ようにする。on=False なら ui.disable と同じ"""
        for one in self._ids(wid):
            for each in [one, *self._inside(one)]:
                self._set_enabled(each, bool(on))

    def disable(self, wid):
        """部品を使えなくする（灰色になり、押せない・入力できない）。
        ui.get / ui.set はそのまま使える"""
        self.enable(wid, False)

    def is_enabled(self, wid):
        self._item(wid)
        return wid not in self._disabled

    def show(self, wid, on=True):
        """ui.hide で隠した部品を、元の位置に出す。on=False なら ui.hide と同じ"""
        for one in self._ids(wid):
            self._not_menu(one, "show / hide")
            w = self.outer[one]
            w.hougan_hidden = not on
            if on:
                place(w, w.hougan_rect)
            else:
                w.place_forget()

    def hide(self, wid):
        """部品を隠す（置いてあった場所は空く）。ui.get / ui.set はそのまま使える"""
        self.show(wid, False)

    def is_shown(self, wid):
        """隠していなければ True。外側のパネル／タブを隠しているときも False"""
        self._not_menu(wid, "is_shown")
        path = str(self.outer[wid])
        return not any(
            getattr(w, "hougan_hidden", False) and (path == str(w) or path.startswith(f"{w}."))
            for w in self.outer.values()
        )

    def focus(self, wid):
        """部品にカーソル（キーボードの入力先）を移す。タブの中の部品なら、そのタブを開く"""
        t, w, var = self._not_menu(wid, "focus")
        if t == "panel":
            raise TypeError(
                f"'{wid}' はパネルなのでカーソルを移せません。中の部品の id を指定してください"
            )
        self._open_tabs_of(wid)
        target = w
        if t == "custom":  # build_<id> が返したものがカーソルを受けられれば、そこへ
            target = var if callable(getattr(var, "focus_set", None)) else w
        elif t == "listbox":
            target = w.listbox
        elif t in ("table", "tree"):
            target = w.tree
        elif t == "radio":
            buttons = w.winfo_children()
            chosen = [b for b in buttons if str(b.cget("value")) == var.get()]
            target = (chosen or buttons or [w])[0]
        target.focus_set()

    # --- 部品ごとのキー -------------------------------------------------------
    def bind_key(self, wid, key, fn):
        """部品 wid にカーソルがあるときに key を押すと、fn(ui) を呼ぶようにする。
        wid は id のリストでもよい（同じ関数を、いくつもの部品で使う）。
        key は "Delete"・"F2"・"Ctrl+S" のように、メニューのショートカットと同じ書き方。
        画面全体のキー（on_key_...）・メニューのショートカット・部品の元の動き（入力欄の Enter で
        on_<id> を呼ぶ、など）より先に呼び、それらは呼ばない。使えなくした部品では呼ばない。
        同じ部品・同じキーに登録し直すと、新しい関数に替わる"""
        if not callable(fn):
            raise TypeError(
                "ui.bind_key の 3 つ目には、キーを押したときに呼ぶ関数を書いてください"
                f'（例: ui.bind_key("files", "Delete", delete_selected)）: {fn!r}'
            )
        k = self._read_key(key, "bind_key")
        ids = self._ids(wid)
        for one in ids:  # 先に全部確かめる（途中で止まって、半分だけ登録されないように）
            self._key_type(one, "bind_key")
        for one in ids:
            self._unbind_one(one, k)

            def handle(event=None, one=one, fn=fn):
                if one in self._disabled:
                    return None  # 使えなくした部品: 部品の元の動きのまま
                self._call(fn)
                return "break"

            self._widget_keys[(one, k)] = handle
            for seq in k.sequences(self._aqua()):
                self.root.bind_class(self._key_tag(one), seq, handle)
            self._tag_key_targets(one)

    def unbind_key(self, wid, key):
        """ui.bind_key で登録したキーを外す（登録していなければ何もしない）"""
        k = self._read_key(key, "unbind_key")
        for one in self._ids(wid):
            self._key_type(one, "unbind_key")
            self._unbind_one(one, k)

    def focused(self):
        """カーソル（キーボードの入力先）のある部品の id。どの部品にも無ければ None
        （ui.bind_key で、いくつもの部品に同じ関数を登録したときに、どこで押されたかを知る）"""
        try:
            f = self.root.focus_get()
        except (KeyError, tk.TclError):  # 選択肢の一覧など、tkinter が知らない部品
            return None
        if f is None:
            return None
        path, best, best_len = str(f), None, -1
        for wid, outer in self.outer.items():
            if self.items[wid][0] in ("panel", "tabs"):
                continue
            o = str(outer)
            if (path == o or path.startswith(o + ".")) and len(o) > best_len:
                best, best_len = wid, len(o)
        return best

    def _read_key(self, key, method):
        if not isinstance(key, str):
            raise TypeError(
                f'ui.{method} のキーは、"Delete" や "Ctrl+S" のような文字で書いてください'
            )
        try:
            return menu.parse_key(key)
        except ValueError as e:
            raise ValueError(f"ui.{method}: {e}") from None

    def _key_type(self, wid, method):
        """キーを登録できる部品か確かめる（できなければ TypeError）"""
        t, _, _ = self._not_menu(wid, method)
        if t not in KEY_TYPES:
            kind = core.WIDGET_TYPES[t][0]
            raise TypeError(
                f"'{wid}' は{kind}なので、カーソルが入らず、キーを登録できません"
                "（入力欄・リスト・表・ツリー・ボタン・キャンバスなど、カーソルが入る部品に登録します）"
            )

    def _unbind_one(self, wid, k):
        if self._widget_keys.pop((wid, k), None) is not None:
            for seq in k.sequences(self._aqua()):
                self.root.unbind_class(self._key_tag(wid), seq)

    def _key_tag(self, wid):
        """部品 wid に登録したキーを結び付ける名札（bindtags）。部品の元の動きより先に来る"""
        return f"HouganKeys{id(self)}_{wid}"

    def _key_targets(self, wid):
        """部品 wid の中で、カーソルが入る tk の部品"""
        t, w, var = self._item(wid)
        if t == "listbox":
            return [w.listbox]
        if t in ("table", "tree"):
            return [w.tree]
        if t == "radio":
            return list(w.winfo_children()) or [w]
        if t == "custom":
            inner = var if hasattr(var, "bindtags") else w
            return [inner, *_descendants(inner)]
        return [w]

    def _tag_key_targets(self, wid):
        """登録したキーがあれば、部品の中のカーソルが入る所に、名札を先頭に付ける"""
        if not any(one == wid for one, _ in self._widget_keys):
            return
        tag = self._key_tag(wid)
        for target in self._key_targets(wid):
            tags = target.bindtags()
            if tag not in tags:
                target.bindtags((tag, *tags))

    def _aqua(self):
        return self.root.tk.call("tk", "windowingsystem") == "aqua"

    def popup(self, wid):
        """右クリックメニュー wid（レイアウトの popups に書いたもの）を、マウスの位置に出す。
        項目を選ぶと on_<項目の id>(ui) が呼ばれる"""
        if wid not in self._popups:
            if wid in self.items:
                raise TypeError(f"ui.popup は右クリックメニューだけで使えます（'{wid}' は部品）")
            raise errors.UnknownIdError(wid, list(self._popups), what="右クリックメニュー")
        popup = self._popups[wid]
        x, y = self.root.winfo_pointerxy()
        try:
            popup.tk_popup(x, y)
        finally:
            popup.grab_release()

    def set_title(self, title):
        """ウィンドウのタイトルを変える（hougan.embed.frame で埋め込んだ画面では何もしない）"""
        if isinstance(self.root, tk.Tk | tk.Toplevel):
            self.root.title(str(title))

    def _not_menu(self, wid, method):
        """メニューの項目でなければ (種類, 部品, 変数) を返す。メニューの項目なら TypeError"""
        item = self._item(wid)
        if item[0] in MENU_TYPES:
            raise TypeError(
                f"ui.{method} はメニューの項目 '{wid}' には使えません"
                "（使えるのは get・set・enable・disable・is_enabled）"
            )
        return item

    def _ids(self, wid):
        return list(wid) if isinstance(wid, list | tuple) else [wid]

    def _inside(self, wid):
        """パネル／タブ wid の中にある部品の id（入れ子の中も）。ほかの部品なら []"""
        t, _, _ = self._item(wid)
        if t not in ("panel", "tabs"):
            return []
        prefix = f"{self.outer[wid]}."
        return [other for other, w in self.outer.items() if str(w).startswith(prefix)]

    def _set_enabled(self, wid, on):
        t, w, var = self.items[wid]
        state = "normal" if on else "disabled"
        if t == "combobox":
            w.configure(state="readonly" if on else "disabled")
        elif t == "listbox":
            w.listbox.configure(state=state)
        elif t in ("table", "tree"):
            w.tree.state(["!disabled"] if on else ["disabled"])
            w.tree.configure(selectmode="browse" if on else "none")  # クリックで選べないように
        elif t == "radio":
            w.disabled = not on
            for b in w.winfo_children():
                b.configure(state=state)
        elif t == "progress":
            w.state(["!disabled"] if on else ["disabled"])
        elif t in MENU_TYPES:
            w.configure(state=state)  # 使えない項目は、キーでも選ばれない
        elif t == "custom":  # 中に置かれた tkinter の部品を、変えられるものだけ変える
            _set_state_deep(w, on)
        elif t not in ("panel", "tabs"):  # パネル／タブ自体は変えるものが無い（中の部品を変える）
            w.configure(state=state)
        if on:
            self._disabled.discard(wid)
        else:
            self._disabled.add(wid)
        if wid in self._checks:
            checks.refresh(self, wid)  # 使えなくした部品は確かめない（赤い枠を外す）

    def _open_tabs_of(self, wid):
        """wid を中に持つタブ部品で、wid のあるタブを選ぶ（外側のタブから順に）"""
        path = str(self.outer[wid])
        for t, w, _ in self.items.values():
            if t != "tabs" or not path.startswith(f"{w}."):
                continue
            for tab in w.tabs():
                if path.startswith(f"{tab}."):
                    w.select(tab)

    # --- 入力チェック ---------------------------------------------------------
    def check(self, *ids, alert=True):
        """入力チェックの決まり（エディタの「入力チェック...」・ui.set_check）に合うかを確かめる。
        ids を省略すると、決まりのある部品すべて（使えなくした部品・隠した部品は除く）。
        合わない欄は枠を赤くし、alert=True なら理由の一覧を出して、最初の欄にカーソルを移す。
        すべて合えば True"""
        problems = self.check_errors(*ids)
        for wid in ids or self._checks:
            if wid in self._checks:
                self._check_touched.add(wid)
                checks.refresh(self, wid)
        if problems and alert:
            self.alert(
                "入力を確かめてください。\n\n" + "\n".join(f"・{m}" for m in problems.values()),
                "入力チェック",
            )
            first = next(iter(problems))
            try:
                self.focus(first)
            except (TypeError, tk.TclError):
                pass
        return not problems

    def check_errors(self, *ids):
        """入力チェックに合わない部品を {id: 理由の文} で返す（画面は変えない）。
        ids を省略すると、決まりのある部品すべて"""
        for wid in ids:
            self._item(wid)
        out = {}
        for wid in ids or list(self._checks):
            message = checks.error_of(self, wid)
            if message:
                out[wid] = message
        return out

    def set_check(self, wid, rules=None, **more):
        """部品 wid の入力チェックの決まりを変える。rules（辞書）か、required=True のように書く。
        どちらも無ければ（ui.set_check("id")）決まりを外す。
        例: ui.set_check("phone", required=True, pattern=r"[0-9-]+")"""
        t, _, _ = self._item(wid)
        new = {**(rules or {}), **more}
        problems = checks.rule_problems({"id": wid, "type": t, "check": new}) if new else []
        if problems:
            raise ValueError("\n".join(problems))
        checks.attach(self, wid, new or None)
        if new:
            tips.ensure(self, wid)  # 赤くなった理由をツールチップで出す

    def set_tip(self, wid, text=None):
        """部品 wid にマウスを当てたときに出す説明（ツールチップ）を text にする。
        text を省略するか空にすると、説明を外す（入力チェックの理由は、そのまま出す）"""
        t, _, _ = self._item(wid)
        if t in tips.NO_TIP_TYPES or wid not in self.outer:
            kind = "パネル／タブ" if t in tips.NO_TIP_TYPES else "メニューの項目"
            raise TypeError(f"'{wid}' は{kind}なので、説明は出せません（ui.set_tip）")
        tip = tips.ensure(self, wid)
        tip.text = str(text).strip() if text else ""

    # --- フォームの値をまとめて読み書きする ---------------------------------
    def values(self, *ids):
        """部品の値を {id: 値} でまとめて返す。
        id を省略すると、入力する部品（入力欄・複数行入力・チェック・選択肢・リストなど）と、
        build_<id> の戻り値に get() がある自由枠すべて"""
        if not ids:
            ids = [
                wid
                for wid, (t, _, obj) in self.items.items()
                if t in INPUT_TYPES or (t == "custom" and callable(getattr(obj, "get", None)))
            ]
        return {wid: self.get(wid) for wid in ids}

    def set_values(self, values):
        """{id: 値} の値をまとめて部品に入れる（ui.values() の結果をそのまま戻せる）"""
        for wid, value in values.items():
            self.set(wid, value)

    # --- ダイアログ -----------------------------------------------------------
    # どれもこの画面を親にして開き、閉じるまで待つ。
    def alert(self, message, title="お知らせ"):
        """メッセージを表示する"""
        messagebox.showinfo(title, message, parent=self.root)

    def confirm(self, message, title="確認"):
        """「はい／いいえ」で聞く。はいなら True"""
        return bool(messagebox.askyesno(title, message, parent=self.root))

    def ask_yes_no_cancel(self, message, title="確認"):
        """「はい／いいえ／キャンセル」で聞く。
        はいなら True、いいえなら False、キャンセル（× で閉じた）なら None"""
        return messagebox.askyesnocancel(title, message, parent=self.root)

    def ask_text(self, message, title="入力", initial=""):
        """文字を入力してもらう。キャンセルなら None"""
        return simpledialog.askstring(title, message, initialvalue=initial, parent=self.root)

    def ask_int(self, message, title="入力", initial=None, min=None, max=None):  # noqa: A002
        """整数を入力してもらう。整数でないときや、min〜max に入らないときは、知らせて聞き直す。
        キャンセルなら None"""
        text = "" if initial is None else str(initial)
        while True:
            text = self.ask_text(message, title, text)
            if text is None:
                return None
            try:
                n = int(text.strip())
            except ValueError:
                n = None
            if n is not None and (min is None or n >= min) and (max is None or n <= max):
                return n
            if min is not None and max is not None:
                need = f"{min}〜{max} の整数"
            elif min is not None:
                need = f"{min} 以上の整数"
            elif max is not None:
                need = f"{max} 以下の整数"
            else:
                need = "整数"
            self.alert(f"{need}を入力してください", title)

    def ask_open_file(self, title="開く", filetypes=None):
        """開くファイルを選んでもらう。キャンセルなら None。
        filetypes は [("テキスト", "*.txt"), ...] の形"""
        path = filedialog.askopenfilename(
            title=title, filetypes=filetypes or [("すべて", "*")], parent=self.root
        )
        return path or None

    def ask_save_file(self, title="保存", filetypes=None, default_ext=""):
        """保存先を選んでもらう。キャンセルなら None。
        default_ext（例: ".json"）は、拡張子を付けずに入力されたときに足す"""
        path = filedialog.asksaveasfilename(
            title=title,
            filetypes=filetypes or [("すべて", "*")],
            defaultextension=default_ext,
            parent=self.root,
        )
        return path or None

    def open_url(self, url):
        """url のページを、既定のブラウザで開く（開けたら True）。
        WSL では Windows 側のブラウザで開く（Linux 側の仕組みでは開けないことが多いため）"""
        url = str(url)
        if is_wsl():
            for command in WSL_OPENERS:
                path = shutil.which(command)
                if path is None:
                    continue
                try:
                    subprocess.Popen(
                        [path, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                except OSError:
                    continue
                return True
        return webbrowser.open(url)

    # --- クリップボード ----------------------------------------------------------
    def copy_text(self, text):
        """文字 text をクリップボードにコピーする（ほかのアプリに貼り付けられる）。
        Linux では、アプリを閉じるとコピーした文字が消えることがある（クリップボードを
        預かるアプリが無いとき）"""
        self.root.clipboard_clear()
        self.root.clipboard_append(str(text))

    def paste_text(self):
        """クリップボードの文字を返す。空のときや、文字でないもの（画像など）のときは """ ""
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    # --- 画面を開く・閉じる -------------------------------------------------
    def open(self, layout, data=None, done=None):
        """別の画面を開く（非モーダル: 開いたまま、この画面も操作できる）。
        閉じたら done(ui, 結果) を呼ぶ。開いた画面の UI を返す。"""
        child = self._open_child(layout, data)
        if done:
            child._on_close = lambda result: self._call(done, result)
        return child

    def open_modal(self, layout, data=None):
        """別の画面を開き、閉じるまで待つ（モーダル: その間この画面は操作できない）。
        開いた画面が ui.close(結果) で渡した結果を返す（× で閉じたときは None）。"""
        child = self._open_child(layout, data)
        wait_modal(self.root, child)
        return child.result

    def _open_child(self, layout, data):
        from hougan import screen  # screen が UI を使うので、ここで読み込む

        path = layout
        if not os.path.isabs(path) and self.layout_path:
            # 開いた側のレイアウトと同じフォルダを起点にする
            path = os.path.join(os.path.dirname(self.layout_path), path)
        return screen.open_window(path, parent=self, data=data)

    def confirm_close(self, on=True, message=None, save=None):
        """閉じるときに確認する（on=False なら確認しない）。何度でも切り替えられる。
        save（関数 save(ui)）を渡すと「はい（保存して閉じる）／いいえ（保存せずに閉じる）／
        キャンセル」で聞く。save が False を返したら（保存をやめた・失敗した）閉じない。
        message を省略すると、save の有無に合った文にする"""
        if not on:
            self._close_confirm = None
            return
        if save is not None and not callable(save):
            raise TypeError("ui.confirm_close の save には、関数 save(ui) を渡してください")
        if message is None:
            message = CLOSE_SAVE_MESSAGE if save else CLOSE_MESSAGE
        self._close_confirm = (str(message), save)

    def is_confirm_close_on(self):
        """閉じるときに確認するなら True"""
        return self._close_confirm is not None

    def _ask_close(self):
        """閉じるときの確認。閉じてよければ True"""
        if self._close_confirm is None:
            return True
        message, save = self._close_confirm
        if save is None:
            return self.confirm(message, "閉じる")
        answer = self.ask_yes_no_cancel(message, "閉じる")
        if answer is None:
            return False
        if answer:
            try:
                return save(self) is not False
            except Exception as e:
                errors.report_error(self.root, errors.name_of(save), e)
                return False  # 保存できていないので閉じない
        return True

    def close(self, result=None, confirm=True):
        """画面を閉じる。この画面から開いた画面も先に閉じる。
        ui.confirm_close で確認を入れていれば先に聞き（confirm=False なら聞かない）、
        やめたら閉じずに False を返す。shutdown(ui) が False を返したときも
        （開いた画面のものも含む）閉じずに False を返す。
        result は ui.open_modal の戻り値 / ui.open の done に渡る
        （メイン画面なら runner.run の戻り値）。"""
        if self._closed:
            return True
        self._closing = True
        try:
            for child in list(self.children):
                if not child.close(confirm=confirm):
                    return False
            if confirm and not self._ask_close():
                return False
            if self.shutdown:
                try:
                    if self.shutdown(self) is False:
                        return False
                except Exception as e:
                    # shutdown が壊れていても閉じられるよう、知らせたうえで閉じる
                    errors.report_error(self.root, "shutdown", e)
        finally:
            self._closing = False
        self._closed = True
        self.result = result
        # 開いた側の画面が閉じる途中なら、done は呼ばない
        notify = self._on_close is not None and not (self.parent and self.parent._closing)
        self._stop.set()  # 別スレッドの処理に、閉じる合図を出す
        self.cancel_all()
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
        if self.parent and self in self.parent.children:
            self.parent.children.remove(self)

        def finish():
            self._run_close_fns()
            self.root.destroy()
            if notify:
                self._on_close(result)

        self._after_threads(finish)
        return True

    # --- 閉じたときの後片付け ---------------------------------------------------
    def on_close(self, fn):
        """画面を閉じたときに fn(ui) を呼ぶよう登録する（ロックの解除・接続を閉じる など）。
        ui.close でも、ウィンドウを直接消されたときも、閉じたときに 1 回だけ呼ぶ。
        別スレッドの処理（ui.run_in_thread）が動いていれば、終わるのを待ってから呼ぶ。
        登録と逆の順に呼ぶ。fn を返す（@ui.on_close のようにも書ける）"""
        if not callable(fn):
            raise TypeError("ui.on_close には、関数 fn(ui) を渡してください")
        self._close_fns.append(fn)
        return fn

    def remove_on_close(self, fn):
        """ui.on_close の登録を外す（同じ関数を何度も登録していれば、最後の 1 つ）。
        外せたら True、登録が無ければ False"""
        for i in range(len(self._close_fns) - 1, -1, -1):
            if self._close_fns[i] == fn:
                del self._close_fns[i]
                return True
        return False

    def is_closing(self):
        """画面を閉じ始めていれば True。別スレッドの処理（ui.run_in_thread の work）からも呼べる。
        True になったら、区切りのよいところで処理を終える"""
        return self._stop.is_set()

    def _run_close_fns(self):
        fns, self._close_fns = self._close_fns, []
        for fn in reversed(fns):
            try:
                fn(self)
            except Exception as e:  # 1 つが失敗しても、残りの後片付けはする
                errors.report_error(self.root, errors.name_of(fn), e)

    def _busy(self):
        """待つものがあるか: この画面の別スレッドの処理と、
        メイン画面なら、同じアプリで閉じる途中の画面（アプリごと終わる前に待つ）"""
        if any(t.is_alive() for t in self._threads):
            return True
        if self.root is self._app:
            return any(w is not self and w._app is self._app for w in _waiting)
        return False

    def _after_threads(self, finish):
        """別スレッドの処理が終わってから finish() を呼ぶ。待つあいだは画面を隠し、
        アプリの tk.Tk のタイマーで様子を見る（画面は固まらない）。
        thread_wait 秒たっても終わらなければ、知らせてから finish() を呼ぶ"""
        if not self._busy():
            finish()
            return
        self._hide()
        self._finish = finish
        _waiting.add(self)
        deadline = time.monotonic() + self.thread_wait

        def step():
            if self._finish is None:
                return  # メイン画面が先に終わらせた
            if self._busy() and time.monotonic() < deadline:
                self._app.after(POLL_MS, step)
                return
            self._done_waiting()

        step()

    def _done_waiting(self):
        """待つのをやめて、閉じる処理の残りをする"""
        if self._finish is None:
            return
        finish, self._finish = self._finish, None
        _waiting.discard(self)
        if any(t.is_alive() for t in self._threads):
            print(
                f"警告: {self.thread_wait} 秒待っても別スレッドの処理が終わらないので、"
                "終わる前に閉じます",
                file=sys.stderr,
            )
        if self.root is self._app:  # アプリごと終わるので、待っているほかの画面も先に閉じる
            for other in [w for w in _waiting if w._app is self._app]:
                other._done_waiting()
        finish()

    def _hide(self):
        """閉じる途中の画面を見えなくする（別スレッドの処理の終わりを待つあいだ）"""
        try:
            self.root.grab_release()  # ui.open_modal の画面なら、元の画面を使えるように
            if isinstance(self.root, tk.Tk | tk.Toplevel):
                self.root.withdraw()
        except tk.TclError:
            pass

    def _destroyed(self, event):
        """ui.close を通らずにウィンドウが消えたとき（埋め込んだ先のアプリが destroy した など）の
        後片付け。shutdown はもう呼べない（部品が消えている）ので、タイマーと
        別スレッドからの依頼の確認を止めるだけ"""
        if str(event.widget) != str(self.root):
            return  # 中の部品が消えた
        self._release()
        if self._closed:
            return  # ui.close で閉じた（後片付けは済んでいる）
        self._closed = True
        self._stop.set()
        self.cancel_all()
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
        if self.parent and self in self.parent.children:
            self.parent.children.remove(self)
        # 画面はもう無いので、別スレッドの処理の終わりはここで待つ
        # （アプリごと終わる途中かもしれず、タイマーでは待てない）
        for t in list(self._threads):
            t.join(self.thread_wait)
        self._run_close_fns()

    def _release(self):
        """画面が消えたら、変数の監視（on_<id>_change 用）を外し、部品への参照を手放す。
        監視のコールバックは Tcl 側に残って、この UI と画面の部品すべてを参照し続けるので、
        外さないと、既存のアプリに出した画面を閉じてもメモリが解放されない"""
        for _, _, var in self.items.values():
            # 自由枠の build_<id> の戻り値や、キャンバスの窓口は Tk の変数ではない
            if not isinstance(var, tk.Variable):
                continue
            for mode, cbname in var.trace_info():
                try:
                    var.trace_remove(mode, cbname)
                except tk.TclError:
                    pass  # アプリごと終わっている
        self.items.clear()

    def _call(self, fn, *args):
        """画面側で fn(ui, *args) を呼ぶ。エラーはダイアログで知らせる"""
        try:
            fn(self, *args)
        except Exception as e:
            errors.report_error(self.root, errors.name_of(fn), e)

    # --- タイマー -----------------------------------------------------------
    def every(self, ms, fn):
        """ms ミリ秒ごとに fn(ui) を呼ぶ。止めるための番号を返す"""
        return self._start(ms, fn, repeat=True)

    def after(self, ms, fn):
        """ms ミリ秒後に1回だけ fn(ui) を呼ぶ。止めるための番号を返す"""
        return self._start(ms, fn, repeat=False)

    def cancel(self, target):
        """タイマーを止める。every/after が返した番号か、関数を渡す
        （関数を渡すと、その関数のタイマーをすべて止める）"""
        for tid in [k for k, (fn, _) in self.timers.items() if target in (k, fn)]:
            self.root.after_cancel(self.timers.pop(tid)[1])

    def cancel_all(self):
        for tid in list(self.timers):
            self.cancel(tid)

    def _start(self, ms, fn, repeat):
        tid, self._next_tid = self._next_tid, self._next_tid + 1

        def run():
            if not repeat:
                self.timers.pop(tid, None)
            try:
                fn(self)
            except Exception as e:
                # 繰り返しのタイマーは止める（毎回ダイアログが出続けないように）
                self.timers.pop(tid, None)
                errors.report_error(self.root, f"タイマー（{errors.name_of(fn)}）", e)
                return
            if repeat and tid in self.timers:  # fn の中で cancel されたら続けない
                self.timers[tid][1] = self.root.after(ms, run)

        self.timers[tid] = [fn, self.root.after(ms, run)]
        return tid

    # --- 重い処理（別スレッド） ---------------------------------------------
    # Tk の部品は画面側のスレッドからしか触れないので、別スレッドからは
    # キューに依頼を積み、画面側で POLL_MS ごとに取り出して実行する。
    def run_in_thread(self, work, done=None):
        """work() を別スレッドで動かし、終わったら画面側で done(ui, 結果) を呼ぶ。
        work の中では ui.get / ui.set を使わない（必要な値は先に読んで渡す）。"""

        if self._stop.is_set():
            return None  # 閉じる途中には、新しい処理を始めない

        def body():
            try:
                result = work()
            except Exception as e:
                self.post(_report_from_thread, f"スレッド（{errors.name_of(work)}）", e)
                return
            finally:
                self._threads.discard(thread)
            if done:
                self.post(done, result)

        thread = threading.Thread(target=body, daemon=True)
        self._threads.add(thread)
        thread.start()
        return thread

    def post(self, fn, *args):
        """どのスレッドからでも呼べる。画面側で fn(ui, *args) を呼ぶ（進み具合の表示など）"""
        self._posted.put((fn, args))

    def _poll(self):
        while True:
            try:
                fn, args = self._posted.get_nowait()
            except queue.Empty:
                break
            self._call(fn, *args)
        self._poll_id = self.root.after(POLL_MS, self._poll)


def wait_modal(owner, child):
    """child の画面を owner（ウィジェット）のウィンドウの手前に出し、閉じるまで待つ。
    その間、ほかの画面は操作できない。"""
    if child._closed:  # startup の中で閉じられることもある
        return
    child.root.transient(owner.winfo_toplevel())
    try:
        child.root.wait_visibility()
        child.root.grab_set()  # ほかの画面の操作を止める
    except tk.TclError:
        pass
    # 表示を待つ間（macOS は時間がかかる）に、タイマーなどで閉じられていることもある
    if child._closed or not child.root.winfo_exists():
        return
    owner.wait_window(child.root)


def _report_from_thread(ui, where, exc):
    errors.report_error(ui.root, where, exc)


def _descendants(widget):
    """widget の中にある部品すべて（入れ子の中も）"""
    out = []
    for c in widget.winfo_children():
        out += [c, *_descendants(c)]
    return out


def _set_state_deep(widget, on):
    """widget の中の tkinter の部品すべてを、使える／使えない状態にする
    （state を持たない部品は飛ばす）"""
    for child in widget.winfo_children():
        try:
            if isinstance(child, ttk.Widget):
                child.state(["!disabled"] if on else ["disabled"])
            else:
                child.configure(state="normal" if on else "disabled")
        except tk.TclError:
            pass  # Frame など、state を持たない部品
        _set_state_deep(child, on)


def is_wsl():
    """WSL（Windows の上の Linux）で動いているか"""
    return sys.platform.startswith("linux") and (
        "WSL_DISTRO_NAME" in os.environ or "microsoft" in platform.release().lower()
    )
