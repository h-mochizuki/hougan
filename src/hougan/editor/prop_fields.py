"""部品の種類の宣言の設定の項目（widget_types.Prop）から、値を書く欄を並べる。

エディタの「部品の設定」ダイアログ（ui/props_dialog.json）の自由枠の中身。tk の枠 frame の中に、
項目ごとに 1 行（名前・欄・説明）を作る。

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
    """frame の中に、props（Prop のリスト）の欄を並べる。values は今の値（"props" の辞書）"""

    def __init__(self, frame, props, values, base_dir=""):
        self.props, self.base_dir = list(props), base_dir
        self.vars, self.widgets = {}, {}
        frame.columnconfigure(1, weight=1)
        for row, pr in enumerate(self.props):
            value = values.get(pr.name, pr.default)
            ttk.Label(frame, text=pr.label or pr.name).grid(row=row, column=0, sticky="w", padx=4)
            w = self._field(frame, pr, value)
            w.grid(row=row, column=1, sticky="ew", padx=4, pady=1)
            self.widgets[pr.name] = w
            if pr.kind in ("color", "file"):
                text = "選ぶ..." if pr.kind == "color" else "参照..."
                ttk.Button(frame, text=text, command=lambda pr=pr: self.pick(pr)).grid(
                    row=row, column=2, padx=2
                )
            if pr.tip:
                ttk.Label(frame, text=pr.tip, foreground="#666").grid(
                    row=row, column=3, sticky="w", padx=4
                )

    def _field(self, frame, pr, value):
        if pr.kind == "bool":
            var = self.vars[pr.name] = tk.BooleanVar(frame, value=bool(value))
            return ttk.Checkbutton(frame, variable=var)
        var = self.vars[pr.name] = tk.StringVar(frame, value=str(value))
        if pr.kind == "choice":
            return ttk.Combobox(frame, textvariable=var, values=pr.choices, state="readonly")
        return ttk.Entry(frame, textvariable=var)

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


def props_of(type_name):
    """部品の種類の設定の項目（登録していない種類なら空）"""
    try:
        return widget_types.get(type_name).props
    except KeyError:
        return ()
