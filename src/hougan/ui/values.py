"""UI の部品の値の読み書き・入力チェック・まとめて読み書き（ValuesMixin）"""

import contextlib
import threading
import tkinter as tk

from hougan import checks, errors, tips
from hougan.ui.common import INPUT_TYPES, MENU_TYPES


class ValuesMixin:
    """UI の部品の値の読み書き・入力チェック・まとめて読み書き。UI がこれを受け継ぐ"""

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

    def notify(self, wid, name, *args):
        """自由枠 wid の中身から、handlers に知らせる。on_<wid>_<name>(ui, *args) を呼び、
        その戻り値を返す（無ければ何もしない。エラーはダイアログで知らせ、None を返す）。
        どのスレッドからでも呼べる（画面を作ったスレッドでなければ、画面の側で後から呼び、
        None を返す）"""
        t, _, _ = self._item(wid)
        if t != "custom":
            raise TypeError(f"ui.notify は自由枠だけで使えます（'{wid}' は {t}）")
        if threading.current_thread() is not self._thread:
            self.post(lambda ui, *a: ui.notify(wid, name, *a), *args)
            return None
        fn = getattr(self._handlers, f"on_{wid}_{name}", None)
        if not callable(fn):
            return None
        try:
            return fn(self, *args)
        except Exception as e:
            errors.report_error(self.root, f"on_{wid}_{name}", e)
            return None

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
