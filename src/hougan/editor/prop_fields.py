"""部品の種類の宣言の設定の項目（widget_types.Prop）から、値を書く欄を並べる。

エディタの「部品の設定」ダイアログ（ui/props_dialog.json）と、部品の設定のパーツ
（ui/editor_widget_props.json）の自由枠の中身。tk の枠 frame の中に、
項目ごとに 1 行（名前・欄）を作る。説明（tip）は、名前の後ろに括弧で付ける
（狭い欄でも、欄が潰れないように）。

  文字・整数  入力欄
  真偽        チェック
  選択肢      選択肢（項目の中からだけ選べる）
  色          入力欄と「選ぶ...」（色を選ぶダイアログ）
  ファイル    入力欄と「参照...」（ファイルを選ぶダイアログ。
              レイアウトのフォルダからの相対パスにする）
"""

import os
import tkinter as tk
from tkinter import colorchooser, filedialog, ttk

from hougan import widget_types


class PropFields:
    """frame の中に、props（Prop のリスト）の欄を並べる。values は今の値（"props" の辞書）。
    on_change を渡すと、値を変えたときに on_change() を呼ぶ（チェック・選択肢・色やファイルを
    選んだときはすぐ、入力欄は Enter を押したときと、ほかへ移ったとき）"""

    def __init__(self, frame, props, values, base_dir="", on_change=None):
        self.props, self.base_dir, self.on_change = list(props), base_dir, on_change
        self.vars, self.widgets = {}, {}
        frame.columnconfigure(1, weight=1)
        for row, pr in enumerate(self.props):
            value = values.get(pr.name, pr.default)
            name = pr.label or pr.name
            text = f"{name}（{pr.tip}）" if pr.tip else name
            ttk.Label(frame, text=text).grid(row=row, column=0, sticky="w", padx=4)
            w = self._field(frame, pr, value)
            w.grid(row=row, column=1, sticky="ew", padx=4, pady=1)
            self._watch(pr, w)
            self.widgets[pr.name] = w
            if pr.kind in ("color", "file"):
                text = "選ぶ..." if pr.kind == "color" else "参照..."
                ttk.Button(frame, text=text, width=6, command=lambda pr=pr: self.pick(pr)).grid(
                    row=row, column=2, padx=2
                )

    def _field(self, frame, pr, value):
        if pr.kind == "bool":
            var = self.vars[pr.name] = tk.BooleanVar(frame, value=bool(value))
            return ttk.Checkbutton(frame, variable=var)
        var = self.vars[pr.name] = tk.StringVar(frame, value=str(value))
        if pr.kind == "choice":
            return ttk.Combobox(
                frame, textvariable=var, values=pr.choices, state="readonly", width=8
            )
        return ttk.Entry(frame, textvariable=var, width=8)  # 幅は、枠に合わせて伸びる

    def _watch(self, pr, w):
        if self.on_change is None:
            return
        if pr.kind == "bool":
            w.configure(command=self.changed)
        elif pr.kind == "choice":
            w.bind("<<ComboboxSelected>>", self.changed)
        else:
            w.bind("<Return>", self.changed)
            w.bind("<FocusOut>", self.changed)

    def changed(self, *_):
        if self.on_change is not None:
            self.on_change()

    def pick(self, pr):
        """色・ファイルを選ぶダイアログで選んで、欄に入れる（やめたら何もしない）"""
        var = self.vars[pr.name]
        if pr.kind == "color":
            _, chosen = colorchooser.askcolor(var.get() or None, title=pr.label or pr.name)
        else:
            chosen = filedialog.askopenfilename(title=pr.label or pr.name, initialdir=self.base_dir)
            if chosen and self.base_dir:
                chosen = os.path.relpath(chosen, self.base_dir).replace(os.sep, "/")
        if chosen:
            var.set(chosen)
            self.changed()

    def set(self, name, value):
        """欄 name に値を入れる（テストと、アプリが欄を書き換えるとき）"""
        self.vars[name].set(value)

    def read(self):
        """欄の値を読む。(既定の値と違う値だけの辞書, 問題の文のリスト)"""
        values, problems = {}, []
        for pr in self.props:
            value = self.vars[pr.name].get()
            if pr.kind == "int":
                try:
                    value = int(str(value).strip())
                except ValueError:
                    problems.append(f"{pr.label or pr.name} は整数で書いてください: {value!r}")
                    continue
            elif pr.kind != "bool":
                value = str(value).strip()
            problem = pr.problem(value)
            if problem:
                problems.append(problem)
            elif value != pr.default:
                values[pr.name] = value
        return values, problems


class PropPanel:
    """選んだ部品が変わるたびに、frame の中の PropFields を作り直す入れ物（部品の設定のパーツ）。
    on_change(部品の id, 値の辞書, 問題の文のリスト) を、欄の値を変えたときに呼ぶ"""

    EMPTY = "部品を 1 つ選ぶと、ここにその部品の設定が出ます"
    NONE = "この部品には、設定の項目がありません"

    def __init__(self, frame, on_change, base_dir=""):
        self.frame, self.on_change, self.base_dir = frame, on_change, base_dir
        self.fields, self.shown = None, None  # 出している PropFields と、その部品の (id, 種類)
        self._message(self.EMPTY)

    def _clear(self):
        for child in self.frame.winfo_children():
            child.destroy()
        self.fields = None

    def _message(self, text):
        self._clear()
        ttk.Label(self.frame, text=text, foreground="#666", wraplength=220).grid(
            row=0, column=0, sticky="w", padx=4, pady=4
        )

    def show(self, wd):
        """部品 wd（無ければ None）の設定を出す。同じ部品なら、欄の値だけを今の値にする"""
        key = (wd["id"], wd["type"]) if wd else None
        values = wd.get("props", {}) if wd else {}
        if key == self.shown and self.fields is not None:
            for pr in self.fields.props:
                self.fields.set(pr.name, values.get(pr.name, pr.default))
            return
        self.shown = key
        props = props_of(wd["type"]) if wd else ()
        if not props:
            self._message(self.NONE if wd else self.EMPTY)
            return
        self._clear()
        wid = wd["id"]  # 決める相手は、欄を出したときの部品（ほかを選んだ瞬間の取り違えを防ぐ）
        self.fields = PropFields(
            self.frame, props, values, self.base_dir, on_change=lambda: self._changed(wid)
        )

    def _changed(self, wid):
        if self.fields is None or self.shown is None or self.shown[0] != wid:
            return
        values, problems = self.fields.read()
        self.on_change(wid, values, problems)


def props_of(type_name):
    """部品の種類の設定の項目（登録していない種類なら空）"""
    try:
        return widget_types.get(type_name).props
    except KeyError:
        return ()
