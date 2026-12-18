"""エディタの左右の欄: 左の部品の一覧と、右の「選択中の部品」「中身」「いま編集中のパネル」"""

import tkinter as tk
from tkinter import ttk

from hougan import core

SELECT_TOOL = "▶ 選択・移動"  # 部品の一覧の先頭（置く部品ではなく、選択・移動に戻す）
HINT = "#555"  # 説明の文字の色
ALIGN_LABELS = {"left": "左", "center": "中央", "right": "右"}  # 寄せ方の、欄に出す名前
PROP_FIELDS = (
    ("id", "id"),
    ("文字", "text"),
    ("説明", "tip"),
    ("x (左)", "x"),
    ("y (上)", "y"),
    ("横マス", "w"),
    ("縦マス", "h"),
)
VAR_NAMES = (
    "id", "text", "tip", "align", "x", "y", "w", "h",  # 選択中の部品
    "icols", "irows", "itab",  # 中身（パネル／タブ）
    "pcols", "prows", "pgcols", "pgrows",  # いま編集中のパネル
)  # fmt: skip


def build_palette(parent, on_select):
    """左の部品の一覧。選ぶと on_select(type) を呼ぶ（選択・移動なら None）"""
    frame = tk.Frame(parent, padx=4)
    tk.Label(frame, text="部品").pack()
    lb = tk.Listbox(frame, exportselection=False, width=14, height=len(core.ORDER) + 1)
    lb.insert("end", SELECT_TOOL)
    for t in core.ORDER:
        lb.insert("end", core.WIDGET_TYPES[t][0])
    lb.selection_set(0)

    def selected(_):
        sel = lb.curselection()
        if sel:
            on_select(None if sel[0] == 0 else core.ORDER[sel[0] - 1])

    lb.bind("<<ListboxSelect>>", selected)
    lb.pack(fill="y")
    return frame, lb


def build_props(parent, ed):
    """右の欄。入力欄は ed.vars に結び付け、ボタンは ed のメソッドを呼ぶ"""
    v = ed.vars
    frame = tk.Frame(parent, padx=6)

    box = tk.LabelFrame(frame, text="選択中の部品")
    box.pack(fill="x", pady=2)
    # 文字・説明の下に、ラベル・表示欄の文字の寄せ方（ほかの部品では使えない）
    _fields(box, v, PROP_FIELDS[:3], ed.apply_props, width=16)
    tk.Label(box, text="寄せ方").grid(row=3, column=0, sticky="e")
    ed.align_box = ttk.Combobox(
        box, textvariable=v["align"], values=list(ALIGN_LABELS.values()), state="disabled", width=6
    )
    ed.align_box.grid(row=3, column=1, sticky="w")
    _fields(box, v, PROP_FIELDS[3:], ed.apply_props, start=4, width=16)
    end = len(PROP_FIELDS) + 1  # 欄の行の次
    btns = tk.Frame(box)
    btns.grid(row=end, column=0, columnspan=2, pady=2)
    for text, command in (
        ("適用 (Enter)", ed.apply_props),
        ("削除", ed.delete_selected),
        ("複製", ed.duplicate_selected),
    ):
        tk.Button(btns, text=text, command=command).pack(side="left", padx=2)
    _hint(
        box,
        "選択肢・リスト・ラジオ・タブの文字、\n表の列見出しは「A,B,C」のように\nカンマ区切り。\n"
        "数値入力・スライダーは「最小,最大」。\n"
        "パネルの文字は見出し（空なら見出し無し）。\n"
        "ツリーは「親/子,親/子2」",
        end + 1,
    )
    tk.Button(box, text="動作を書く (Ctrl+E)", command=ed.write_handlers).grid(
        row=end + 2, column=0, columnspan=2, pady=2
    )
    tk.Button(box, text="入力チェック...", command=ed.edit_check).grid(
        row=end + 3, column=0, columnspan=2, pady=2
    )

    ed.colbox = tk.LabelFrame(frame, text="表の列（幅はマス）")
    ed.colbox.pack(fill="x", pady=2)
    ed.col_vars = []
    show_columns(ed, None)

    ibox = tk.LabelFrame(frame, text="中身（パネル／タブ）")
    ibox.pack(fill="x", pady=2)
    tk.Label(ibox, text="タブ番号").grid(row=0, column=0, sticky="e")
    tab = tk.Spinbox(ibox, from_=1, to=99, width=5, textvariable=v["itab"], command=ed.update_props)
    tab.grid(row=0, column=1, sticky="w")
    _on_enter(tab, ed.update_props)  # 打ち込んだタブ番号の中身の大きさを出す
    _fields(ibox, v, (("中の横マス", "icols"), ("中の縦マス", "irows")), ed.apply_inner, start=1)
    tk.Button(ibox, text="中身のサイズ適用 (Enter)", command=ed.apply_inner).grid(
        row=3, column=0, columnspan=2
    )
    tk.Button(ibox, text="中を編集 (ダブルクリック)", command=ed.enter_selected).grid(
        row=4, column=0, columnspan=2, pady=2
    )

    pbox = tk.LabelFrame(frame, text="いま編集中のパネル")
    pbox.pack(fill="x", pady=2)
    _fields(
        pbox,
        v,
        (("横マス", "pcols"), ("縦マス", "prows"), ("伸びる列", "pgcols"), ("伸びる行", "pgrows")),
        ed.apply_panel_size,
    )
    tk.Button(pbox, text="適用 (Enter)", command=ed.apply_panel_size).grid(
        row=4, column=0, columnspan=2
    )
    _hint(
        pbox,
        "伸びる列・行は「3,10」のように\n0 始まりの番号をカンマ区切り。\n"
        "方眼の右クリックでも切り替え",
        5,
    )
    return frame


def show_columns(ed, wd):
    """「表の列」の枠に、表 wd の列ごとの幅と寄せ方の欄を並べる（表でなければ説明だけ）。
    欄は ed.col_vars に [(見出し, 幅の StringVar, 寄せ方の StringVar), ...] で入れる
    （寄せ方の欄には「左」「中央」「右」が入る。align_of で "left" などにする）"""
    for child in ed.colbox.winfo_children():
        child.destroy()
    ed.col_vars = []
    if not wd or wd["type"] != "table":
        _hint(ed.colbox, "表を選ぶと、列ごとの幅と寄せ方を\n入れられます", 0)
        return
    for r, (title, width, align, _) in enumerate(core.table_columns(wd)):
        var = tk.StringVar(value="" if width is None else f"{width:g}")
        align_var = tk.StringVar(value=ALIGN_LABELS.get(align, "左"))
        tk.Label(ed.colbox, text=title).grid(row=r, column=0, sticky="e")
        entry = tk.Entry(ed.colbox, textvariable=var, width=5)
        entry.grid(row=r, column=1, sticky="w")
        _on_enter(entry, ed.apply_props)
        box = ttk.Combobox(
            ed.colbox, textvariable=align_var, values=list(ALIGN_LABELS.values()),
            state="readonly", width=4,
        )  # fmt: skip
        box.grid(row=r, column=2, sticky="w")
        box.bind("<<ComboboxSelected>>", lambda e: ed.apply_props())  # 選んだらすぐ決める
        ed.col_vars.append((title, var, align_var))
    _hint(
        ed.colbox,
        "幅が空の列は、残りの幅を分け合う。\n幅は「選択中の部品」の適用で決まる",
        r + 1,
    )


def align_of(label):
    """寄せ方の欄の文字（「左」「中央」「右」）を "left"・"center"・"right" にする"""
    return next((a for a, name in ALIGN_LABELS.items() if name == label), "left")


def _fields(box, v, fields, apply, start=0, width=8):
    """ラベルと入力欄を並べる。入力欄で Enter を押すと apply を呼ぶ（その欄の「適用」と同じ）"""
    for r, (label, key) in enumerate(fields, start):
        tk.Label(box, text=label).grid(row=r, column=0, sticky="e")
        entry = tk.Entry(box, textvariable=v[key], width=width)
        entry.grid(row=r, column=1)
        _on_enter(entry, apply)


def _on_enter(widget, func):
    for key in ("<Return>", "<KP_Enter>"):  # KP_Enter: テンキーの Enter
        widget.bind(key, lambda e: func())


def _hint(box, text, row):
    tk.Label(box, text=text, justify="left", fg=HINT).grid(row=row, column=0, columnspan=2)
