#!/usr/bin/env python3
"""方眼GUI 実行側: レイアウトJSONを読んで、固定サイズのウィンドウを作る

使い方:  uv run gridgui-run examples/sample.json [--handlers my_handlers.py]
ボタンなどの動作は handlers ファイルに  def on_<部品のid>(ui):  と書く。
  ui.get("name")        値を読む
  ui.set("result", "x") 値を書く
画面の始まりと終わりには次の関数が呼ばれる（どちらも省略可）。
  def startup(ui):   画面ができた直後に1回
  def shutdown(ui):  × や ui.close() で閉じるとき。False を返すと閉じない
ui.close() でプログラムから画面を閉じる（shutdown を通る）。
handlers の中でエラーが起きると、ダイアログで知らせる（詳細はターミナルに出る）。
タイマー:  ui.every(ミリ秒, 関数) で繰り返し、ui.after(ミリ秒, 関数) で1回、
  ui.cancel(関数 または 番号) で止める。関数は fn(ui) の形で呼ばれる。
重い処理:  ui.run_in_thread(work, done) で work() を別スレッドで動かし、
  終わったら画面側で done(ui, 結果) を呼ぶ。
  work の中から画面を変えるときは ui.post(fn, ...) を使う。
"""

import argparse
import difflib
import importlib.util
import os
import queue
import sys
import threading
import tkinter as tk
import traceback
from tkinter import messagebox, ttk

from gridgui import core

PAD = 2  # 部品の周りの余白(px)
POLL_MS = 50  # 別スレッドからの依頼（ui.post）を確認する間隔(ms)


class ScrollArea(tk.Frame):
    """中身(inner)が枠より大きいときだけスクロールバーを出す"""

    def __init__(self, parent, inner_w, inner_h):
        super().__init__(parent)
        self.iw, self.ih = inner_w, inner_h
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)
        self.inner = tk.Frame(self.canvas, width=inner_w, height=inner_h)
        self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(scrollregion=(0, 0, inner_w, inner_h))
        self.bind("<Configure>", self._layout)
        self.canvas.bind("<Enter>", self._wheel_on)
        self.canvas.bind("<Leave>", self._wheel_off)

    def _layout(self, e):
        W, H, sb = e.width, e.height, 17
        need_v, need_h = self.ih > H, self.iw > W
        if need_v and not need_h:
            need_h = self.iw > W - sb
        if need_h and not need_v:
            need_v = self.ih > H - sb
        vw = sb if need_v else 0
        hh = sb if need_h else 0
        self.canvas.place(x=0, y=0, width=max(1, W - vw), height=max(1, H - hh))
        if need_v:
            self.vbar.place(x=W - vw, y=0, width=vw, height=max(1, H - hh))
        else:
            self.vbar.place_forget()
        if need_h:
            self.hbar.place(x=0, y=H - hh, width=max(1, W - vw), height=hh)
        else:
            self.hbar.place_forget()
        self._need_v, self._need_h = need_v, need_h

    def _wheel_on(self, _):
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", lambda e: self._scroll(-1))
        self.canvas.bind_all("<Button-5>", lambda e: self._scroll(1))

    def _wheel_off(self, _):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(ev)

    def _wheel(self, e):
        self._scroll(-1 if e.delta > 0 else 1)

    def _scroll(self, d):
        if getattr(self, "_need_v", False):
            self.canvas.yview_scroll(d, "units")


class UI:
    """handlers から画面を読み書きするための窓口"""

    def __init__(self, root):
        self.root = root
        self.items = {}  # id -> (type, tkウィジェット, 変数 or None)
        self.timers = {}  # 番号 -> [関数, tkのafter id]
        self._next_tid = 1
        self.shutdown = None  # handlers の shutdown(ui)。main で設定する
        self._posted = queue.Queue()  # 別スレッドからの依頼: (関数, 引数)
        self._poll()

    def _item(self, wid):
        if wid not in self.items:
            raise UnknownIdError(wid, list(self.items))
        return self.items[wid]

    def _valued_item(self, wid, method):
        """値を持つ部品だけ返す（パネル／タブは値を持たないので、分かりやすいエラーにする）"""
        t, w, var = self._item(wid)
        if t in NO_VALUE_TYPES:
            raise NoValueError(wid, t, method)
        return t, w, var

    def close(self):
        """画面を閉じる。shutdown(ui) が False を返したら閉じずに False を返す"""
        if self.shutdown:
            try:
                if self.shutdown(self) is False:
                    return False
            except Exception as e:
                # shutdown が壊れていても閉じられるよう、知らせたうえで閉じる
                report_error(self.root, "shutdown", e)
        self.cancel_all()
        self.root.destroy()
        return True

    def get(self, wid):
        t, w, var = self._valued_item(wid, "get")
        if t in ("entry", "display", "combobox"):
            return var.get()
        if t == "checkbox":
            return bool(var.get())
        if t == "text":
            return w.get("1.0", "end-1c")
        if t == "listbox":
            lb = w.listbox
            sel = lb.curselection()
            return lb.get(sel[0]) if sel else ""
        if t == "progress":
            return round(float(w["value"]))  # 0〜100 の整数
        return w.cget("text")  # label / button

    def set(self, wid, value):
        t, w, var = self._valued_item(wid, "set")
        if t in ("entry", "display", "combobox"):
            var.set(str(value))
        elif t == "checkbox":
            var.set(bool(value))
        elif t == "text":
            w.delete("1.0", "end")
            w.insert("1.0", str(value))
        elif t == "listbox":
            lb = w.listbox
            lb.selection_clear(0, "end")
            for i in range(lb.size()):
                if lb.get(i) == str(value):
                    lb.selection_set(i)
        elif t == "progress":
            w["value"] = min(100, max(0, round(float(value))))  # 0〜100 に収める
        else:
            w.config(text=str(value))

    def set_items(self, wid, items):
        """combobox / listbox の選択肢を入れ替える"""
        t, w, var = self._item(wid)
        if t == "combobox":
            w["values"] = list(items)
        elif t == "listbox":
            w.listbox.delete(0, "end")
            for s in items:
                w.listbox.insert("end", s)

    def items_of(self, wid):
        t, w, var = self._item(wid)
        if t == "combobox":
            return list(w["values"])
        if t == "listbox":
            return list(w.listbox.get(0, "end"))
        return []

    # --- タイマー ---------------------------------------------------------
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
                report_error(self.root, f"タイマー（{getattr(fn, '__name__', fn)}）", e)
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

        def body():
            try:
                result = work()
            except Exception as e:
                self.post(_report_from_thread, f"スレッド（{_name(work)}）", e)
                return
            if done:
                self.post(done, result)

        threading.Thread(target=body, daemon=True).start()

    def post(self, fn, *args):
        """どのスレッドからでも呼べる。画面側で fn(ui, *args) を呼ぶ（進み具合の表示など）"""
        self._posted.put((fn, args))

    def _poll(self):
        while True:
            try:
                fn, args = self._posted.get_nowait()
            except queue.Empty:
                break
            try:
                fn(self, *args)
            except Exception as e:
                report_error(self.root, _name(fn), e)
        self.root.after(POLL_MS, self._poll)


def build_panel(parent, panel, cell, ui, handlers):
    for wd in panel["widgets"]:
        make_widget(parent, wd, cell, ui, handlers)


def make_widget(parent, wd, cell, ui, handlers):
    t, wid, text = wd["type"], wd["id"], wd.get("text", "")

    def fire(*_):
        fn = getattr(handlers, "on_" + wid, None) if handlers else None
        if fn:
            try:
                fn(ui)
            except Exception as e:
                report_error(ui.root, "on_" + wid, e)

    var = None
    if t == "label":
        w = tk.Label(parent, text=text, anchor="w")
    elif t == "button":
        w = tk.Button(parent, text=text, command=fire)
    elif t == "entry":
        var = tk.StringVar(value=text)
        w = tk.Entry(parent, textvariable=var)
        w.bind("<Return>", fire)
    elif t == "display":
        var = tk.StringVar(value=text)
        w = tk.Label(
            parent, textvariable=var, anchor="w", bg="white", relief="sunken", borderwidth=1
        )
    elif t == "checkbox":
        var = tk.BooleanVar(value=False)
        w = tk.Checkbutton(parent, text=text, variable=var, anchor="w", command=fire)
    elif t == "combobox":
        items = core.split_items(text)
        var = tk.StringVar(value=items[0] if items else "")
        w = ttk.Combobox(parent, textvariable=var, values=items, state="readonly")
        w.bind("<<ComboboxSelected>>", fire)
    elif t == "listbox":
        w = tk.Frame(parent)
        lb = tk.Listbox(w, exportselection=False)
        sb = ttk.Scrollbar(w, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        for s in core.split_items(text):
            lb.insert("end", s)
        lb.bind("<<ListboxSelect>>", fire)
        w.listbox = lb
    elif t == "text":
        w = tk.Frame(parent)
        tx = tk.Text(w, wrap="word", width=1, height=1)
        sb = ttk.Scrollbar(w, orient="vertical", command=tx.yview)
        tx.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tx.pack(side="left", fill="both", expand=True)
        tx.insert("1.0", text)
        ui.items[wid] = (t, tx, None)
        w.place(
            x=wd["x"] * cell + PAD,
            y=wd["y"] * cell + PAD,
            width=wd["w"] * cell - 2 * PAD,
            height=wd["h"] * cell - 2 * PAD,
        )
        return
    elif t == "progress":
        w = ttk.Progressbar(parent, maximum=100)
    elif t == "panel":
        w = tk.Frame(parent, relief="groove", borderwidth=2)
        w.pack_propagate(False)
        sub = wd["panel"]
        sa = ScrollArea(w, sub["cols"] * cell, sub["rows"] * cell)
        sa.pack(fill="both", expand=True)
        build_panel(sa.inner, sub, cell, ui, handlers)
    elif t == "tabs":
        w = ttk.Notebook(parent)
        for tab in wd["tabs"]:
            sub = tab["panel"]
            sa = ScrollArea(w, sub["cols"] * cell, sub["rows"] * cell)
            w.add(sa, text=tab["title"])
            build_panel(sa.inner, sub, cell, ui, handlers)
    else:
        raise ValueError(f"未対応の部品: {t}")

    ui.items[wid] = (t, w, var)
    w.place(
        x=wd["x"] * cell + PAD,
        y=wd["y"] * cell + PAD,
        width=wd["w"] * cell - 2 * PAD,
        height=wd["h"] * cell - 2 * PAD,
    )


class UnknownIdError(KeyError):
    """ui.get / ui.set などで、レイアウトに無い id を指定したとき"""

    def __init__(self, wid, known):
        super().__init__(wid)
        self.message = f"id '{wid}' の部品はレイアウトにありません" + _did_you_mean(wid, known)

    def __str__(self):
        return self.message


# 値を持たない部品（中に部品を並べるだけ）
NO_VALUE_TYPES = ("panel", "tabs")


class NoValueError(TypeError):
    """パネル／タブのように値を持たない部品に ui.get / ui.set を使ったとき"""

    def __init__(self, wid, t, method):
        name = core.WIDGET_TYPES[t][0]
        super().__init__(
            f"'{wid}' は{name}なので値を持ちません（ui.{method} は使えません）。"
            "中の部品の id を指定してください"
        )


def _did_you_mean(name, candidates):
    close = difflib.get_close_matches(name, candidates, n=1)
    return f"（もしかして '{close[0]}'？）" if close else ""


def check_handlers(handlers, doc):
    """handlers の on_<id> のうち、レイアウトに無い id を指しているものを文章のリストで返す"""
    if handlers is None:
        return []
    ids = [wd["id"] for wd in core.all_widgets(doc["panel"])]
    problems = []
    for name in sorted(vars(handlers)):
        fn = getattr(handlers, name)
        if not (name.startswith("on_") and callable(fn)):
            continue
        wid = name[len("on_") :]
        if wid not in ids:
            problems.append(
                f"{name}: id '{wid}' の部品がレイアウトにありません" + _did_you_mean(wid, ids)
            )
    return problems


def _name(fn):
    return getattr(fn, "__name__", repr(fn))


def _report_from_thread(ui, where, exc):
    report_error(ui.root, where, exc)


def report_error(root, where, exc):
    """handlers のエラーをターミナルに出し、ダイアログでも知らせる"""
    traceback.print_exception(exc)
    messagebox.showerror(
        "エラー",
        f"{where} でエラーが発生しました。\n\n{type(exc).__name__}: {exc}\n\n"
        "詳しくはターミナルを見てください。",
        parent=root,
    )


def load_handlers(layout_path, explicit):
    path = explicit or core.handlers_path(layout_path)
    if not os.path.exists(path):
        return None
    spec = importlib.util.spec_from_file_location("handlers", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layout")
    ap.add_argument("--handlers")
    args = ap.parse_args()

    doc = core.load(args.layout)

    root = tk.Tk()
    # 上で拾いきれなかった画面処理のエラーも、ダイアログで知らせる
    root.report_callback_exception = lambda typ, exc, tb: report_error(root, "画面の処理", exc)
    try:
        handlers = load_handlers(args.layout, args.handlers)
    except Exception as e:
        report_error(root, "handlers ファイルの読み込み", e)
        handlers = None  # 動作なしで画面だけ出す

    root.title(doc["title"])
    cell, p = doc["cell"], doc["panel"]
    W, H = p["cols"] * cell, p["rows"] * cell
    root.geometry(f"{W}x{H}")
    root.resizable(False, False)
    ui = UI(root)
    frame = tk.Frame(root, width=W, height=H)
    frame.place(x=0, y=0)
    build_panel(frame, p, cell, ui, handlers)

    # レイアウトの問題と、handlers の書き間違い（on_<id> の id が無い）を知らせる
    problems = core.validate(doc) + check_handlers(handlers, doc)
    for msg in problems:
        print("警告:", msg, file=sys.stderr)
    if problems:
        messagebox.showwarning(
            "警告",
            "次の問題が見つかりました（画面はそのまま動かします）:\n\n" + "\n".join(problems),
            parent=root,
        )

    startup = getattr(handlers, "startup", None) if handlers else None
    ui.shutdown = getattr(handlers, "shutdown", None) if handlers else None

    root.protocol("WM_DELETE_WINDOW", ui.close)
    if startup:
        try:
            startup(ui)
        except Exception as e:
            report_error(root, "startup", e)
    root.mainloop()


if __name__ == "__main__":
    main()
