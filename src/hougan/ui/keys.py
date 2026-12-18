"""UI の部品ごとのキー（ui.bind_key）と、右クリックメニュー（ui.popup）（KeysMixin）"""

import tkinter as tk

from hougan import core, errors, menu
from hougan.ui.common import KEY_TYPES, _descendants


class KeysMixin:
    """UI の部品ごとのキー（ui.bind_key）と、右クリックメニュー（ui.popup）。UI がこれを受け継ぐ"""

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
