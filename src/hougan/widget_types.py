"""部品の種類の登録表（tkinter 不要）。

組み込みの部品も、hougan を使うアプリが足す部品も、部品の種類ごとに WidgetType を 1 つ宣言して
register で登録する
（設計は docs/design-extensions.md）。core の WIDGET_TYPES・EVENTS などの表は、
この登録表から作るビューで、後から登録した種類も見える。

作り方（build）と値の読み書き（get / set）は、"モジュール:関数" の文字で書き、使うときに読む
（この登録表は tkinter を読まない）。

on_<id>_<名前> で呼ばれる追加のイベント（change・double など）は、名前ごとに説明の文が
決まっているので、EventKind として別に登録し、部品の種類はその名前を挙げる。
"""

import importlib
import re
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass

# 組み込みの部品の、部品の一覧のツリーの分類（この順に並べる）。
# アプリが足す部品は、ここに無い分類も作れる（後ろに並ぶ）
GROUPS = ("文字", "操作", "入力", "一覧", "まとめる", "絵", "状態", "その他")

# 部品の種類の名前: 組み込みは英小文字・数字・_、アプリが足す部品は "アプリ名.部品名"
TYPE_NAME = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?")
EVENT_NAME = re.compile(r"[a-z][a-z0-9]*")
FUNC_REF = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*:[A-Za-z_]\w*")
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
# 見え方の項目（背景色・文字色・文字の大きさ・太字）。値の確かめは hougan.look
LOOK_KEYS = ("bg", "fg", "font_size", "bold")


@dataclass(frozen=True)
class EventKind:
    """on_<id>_<name>(ui) で呼ばれる追加のイベント"""

    name: str  # 関数名の後ろに付ける名前（change など）
    when: str  # 呼ばれるタイミング（ひな形の説明に書く）


# 設定の項目の種類 → (説明, 値がその種類か)
PROP_KINDS = {
    "text": ("文字", lambda v: isinstance(v, str)),
    "int": ("整数", lambda v: isinstance(v, int) and not isinstance(v, bool)),
    "bool": (" true / false ", lambda v: isinstance(v, bool)),
    "choice": ("選択肢のどれか", lambda v: isinstance(v, str)),
    "file": ("ファイルのパス（文字）", lambda v: isinstance(v, str)),
    "color": (' "#rrggbb" の色', lambda v: isinstance(v, str) and COLOR.fullmatch(v) is not None),
}
PROP_NAME = re.compile(r"[a-z][a-z0-9_]*")


@dataclass(frozen=True)
class Prop:
    """部品の種類の、設定の項目の宣言（値は部品の "props" に入る）"""

    name: str  # "props" の中の名前（"font"）
    kind: str  # PROP_KINDS のどれか（"text"・"int"・"bool"・"choice"・"file"・"color"）
    default: object  # 書いていないときの値
    label: str = ""  # 設定の欄に出す名前（無ければ name）
    tip: str = ""  # 説明
    choices: tuple = ()  # kind が "choice" のときの項目

    def problem(self, value):
        """value がこの項目の値として使えなければ、その理由の文（使えれば None）"""
        what, ok = PROP_KINDS[self.kind]
        if not ok(value):
            return f"{self.name} は{what}で書いてください: {value!r}"
        if self.kind == "choice" and value not in self.choices:
            return f"{self.name} は {'・'.join(self.choices)} のどれかで書いてください: {value!r}"
        return None


@dataclass(frozen=True)
class WidgetType:
    """部品の種類の宣言"""

    type: str  # レイアウトに書く名前（"button"）
    label: str  # 表示名（ボタン）
    group: str  # 部品の一覧のツリーでの分類（GROUPS のどれか、または新しい分類）
    min_size: tuple  # 最小の大きさ (横マス, 縦マス)
    text: str = ""  # 置いたときの最初の文字
    event: str | None = None  # on_<id>(ui) が呼ばれるタイミング。None なら呼ばれない
    extra_events: tuple = ()  # 呼ばれる追加のイベントの名前（EventKind の name）
    tall: bool = False  # 伸びる行をまたぐと、縦にも伸びる
    align: bool = False  # 文字の寄せ方（"align"）を決められる
    build: str | None = (
        None  # 作る関数 "モジュール:関数"。(作るときの情報) で呼ぶ。None なら画面に出さない
    )
    get: str | None = (
        None  # ui.get の関数 "モジュール:関数"。(部品, 変数) で呼ぶ。None なら値を持たない
    )
    set: str | None = None  # ui.set の関数 "モジュール:関数"。(部品, 変数, 値) で呼ぶ
    # エディタの方眼に部品を描く関数 "モジュール:関数"。(描くときの情報 DrawInfo) で呼ぶ。
    # 書くと、地の塗りと種類の名前の代わりに、この関数が描く（hougan は薄い枠と選択だけを描く）。
    # None なら、色の付いた箱と種類の名前
    draw: str | None = None
    input: bool = False  # 人が値を入れる部品（ui.values() に入る）
    color: str = "#ffffff"  # エディタの方眼での地の色 "#rrggbb"
    show_text: bool = False  # エディタの方眼に、種類の名前でなく文字を出す
    props: tuple = ()  # 設定の項目（Prop）。値は部品の "props" に入る
    # 書ける見え方の項目（LOOK_KEYS のどれか）。作る関数は、見え方を付けなくてよい
    # （作ったあとで、部品の中の tk のウィジェットに付ける。ttk のウィジェットには付けない）
    look_keys: tuple = ()
    # ほかの部品と重なってよい（帳票の枠・罫線など）。どちらかが重なってよい部品なら、重なりを
    # 問題にしない。True ならエディタの方眼では下に描き、クリックではほかの部品を先に選ぶ。
    # "above" なら上に描き、クリックでもこの部品を先に選ぶ（帳票の画像など）
    overlap: bool | str = False


ABOVE = "above"  # overlap に書くと、重なってよい部品を上に描く
OVERLAPS = (False, True, ABOVE)

_types = {}  # type → WidgetType（登録した順）
_events = {}  # name → EventKind（登録した順）
_version = 0  # 登録が変わるたびに増やす（ビューは、変わったときだけ表を作り直す）


def _changed():
    global _version
    _version += 1


def register_event(kind):
    """追加のイベントを登録する。同じ名前で説明が違えば ValueError（同じなら何もしない）"""
    if not EVENT_NAME.fullmatch(kind.name):
        raise ValueError(f"イベントの名前に使えません: {kind.name!r}")
    old = _events.get(kind.name)
    if old is not None and old != kind:
        raise ValueError(f"イベント {kind.name!r} は、別の説明で登録されています")
    _events[kind.name] = kind
    _changed()


def register(wt):
    """部品の種類を登録する。名前がぶつかる・宣言がおかしいときは ValueError"""
    if not TYPE_NAME.fullmatch(wt.type):
        raise ValueError(f"部品の種類の名前に使えません: {wt.type!r}")
    if wt.type in _types:
        raise ValueError(f"部品の種類 {wt.type!r} は、もう登録されています")
    w, h = wt.min_size
    if not (isinstance(w, int) and isinstance(h, int) and w >= 1 and h >= 1):
        raise ValueError(f"{wt.type}: 最小の大きさは 1 以上の整数で: {wt.min_size!r}")
    for field in ("build", "get", "set", "draw"):
        ref = getattr(wt, field)
        if ref is not None and not FUNC_REF.fullmatch(ref):
            raise ValueError(f'{wt.type}: {field} は "モジュール:関数" の形で: {ref!r}')
    if not COLOR.fullmatch(wt.color):
        raise ValueError(f'{wt.type}: 色は "#rrggbb" の形で: {wt.color!r}')
    names = [pr.name for pr in wt.props]
    for pr in wt.props:
        if not isinstance(pr, Prop) or not PROP_NAME.fullmatch(pr.name):
            raise ValueError(f"{wt.type}: 設定の項目の名前に使えません: {pr!r}")
        if pr.kind not in PROP_KINDS:
            raise ValueError(f"{wt.type}: 設定の項目 {pr.name} の種類がありません: {pr.kind!r}")
        if pr.kind == "choice" and not pr.choices:
            raise ValueError(f"{wt.type}: 設定の項目 {pr.name} に選択肢がありません")
        if pr.problem(pr.default):
            raise ValueError(f"{wt.type}: 既定の値が使えません（{pr.problem(pr.default)}）")
        if names.count(pr.name) > 1:
            raise ValueError(f"{wt.type}: 設定の項目 {pr.name} が 2 つあります")
    if wt.overlap not in OVERLAPS:
        raise ValueError(f'{wt.type}: overlap は True・False・"above" のどれかで: {wt.overlap!r}')
    bad = [k for k in wt.look_keys if k not in LOOK_KEYS]
    if bad:
        raise ValueError(f"{wt.type}: 見え方の項目にありません: {', '.join(map(repr, bad))}")
    unknown = [e for e in wt.extra_events if e not in _events]
    if unknown:
        raise ValueError(f"{wt.type}: 登録していないイベントです: {', '.join(unknown)}")
    _types[wt.type] = wt
    _changed()


def unregister(type_name):
    """登録を外す（テスト用。無ければ何もしない）"""
    if _types.pop(type_name, None) is not None:
        _changed()


def get(type_name):
    """部品の種類の宣言。無ければ KeyError"""
    return _types[type_name]


def prop_value(wd, name):
    """部品 wd の設定の項目 name の値（"props" に無ければ宣言の既定の値）。
    宣言に無ければ KeyError"""
    for pr in _types[wd["type"]].props:
        if pr.name == name:
            return wd.get("props", {}).get(name, pr.default)
    raise KeyError(f"{wd['type']} に設定の項目 {name} はありません")


def props_problems(wd):
    """部品 wd の "props" の問題（文のリスト）。種類が登録されていなければ調べない"""
    if "props" not in wd or wd.get("type") not in _types:
        return []
    wid, values = wd.get("id"), wd["props"]
    declared = {pr.name: pr for pr in _types[wd["type"]].props}
    if not declared:
        return [f"'{wid}': この種類の部品には、設定の項目（\"props\"）がありません"]
    if not isinstance(values, dict):
        return [f'\'{wid}\': "props" は {{"名前": 値}} の形で書いてください']
    errs = []
    for name, value in values.items():
        pr = declared.get(name)
        if pr is None:
            errs.append(
                f"'{wid}': 設定の項目 {name} はありません（あるのは {'・'.join(declared)}）"
            )
        elif pr.problem(value):
            errs.append(f"'{wid}': {pr.problem(value)}")
    return errs


_funcs = {}  # "モジュール:関数" → 読んだ関数


def func(type_name, field):
    """部品の種類の build・get・set・draw の関数（読んで覚えておく）。書いていなければ None"""
    ref = getattr(_types[type_name], field)
    if ref is None:
        return None
    fn = _funcs.get(ref)
    if fn is None:
        module, name = ref.split(":")
        fn = _funcs[ref] = getattr(importlib.import_module(module), name)
    return fn


def all_types():
    """登録した部品の種類の宣言（登録した順）"""
    return list(_types.values())


def event_kinds():
    """登録した追加のイベント（登録した順）"""
    return list(_events.values())


# ---------------------------------------------------------------- core の表のビュー
class _View:
    """make() で作る表を見せる。登録表が変わったときだけ作り直す（いつも今の中身）"""

    def __init__(self, make):
        self._make_new = make
        self._made = (-1, None)

    def _make(self):
        version, value = self._made
        if version != _version:
            value = self._make_new()
            self._made = (_version, value)
        return value


class _MapView(_View, Mapping):
    def __getitem__(self, key):
        return self._make()[key]

    def __iter__(self):
        return iter(self._make())

    def __len__(self):
        return len(self._make())

    def __repr__(self):
        return repr(self._make())


class _SetView(_View, Set):
    def __contains__(self, item):
        return item in self._make()

    def __iter__(self):
        return iter(self._make())

    def __len__(self):
        return len(self._make())


class _SeqView(_View, Sequence):
    def __getitem__(self, i):
        return self._make()[i]

    def __len__(self):
        return len(self._make())


def table_view():
    """type → (表示名, 最小の横マス, 最小の縦マス, 最初の文字)（core.WIDGET_TYPES）"""
    return _MapView(lambda: {t.type: (t.label, *t.min_size, t.text) for t in _types.values()})


def order_view():
    """部品の種類の名前の並び（core.ORDER）"""
    return _SeqView(lambda: list(_types))


def events_view():
    """type → on_<id> が呼ばれるタイミング（core.EVENTS。呼ばれない種類は入らない）"""
    return _MapView(lambda: {t.type: t.event for t in _types.values() if t.event})


def extra_events_view():
    """追加のイベントの名前 → (使える種類, タイミング)（core.EXTRA_EVENTS）"""

    def make():
        return {
            k.name: (tuple(t.type for t in _types.values() if k.name in t.extra_events), k.when)
            for k in _events.values()
        }

    return _MapView(make)


def input_view():
    """人が値を入れる種類（ui.INPUT_TYPES）"""
    return _SeqView(lambda: tuple(t.type for t in _types.values() if t.input))


def no_value_view():
    """値を持たない種類（ui.get / ui.set がエラーにする。errors.NO_VALUE_TYPES）"""
    return _SeqView(
        lambda: tuple(t.type for t in _types.values() if t.get is None and t.type != "custom")
    )


def color_view():
    """type → エディタの方眼での地の色（editor.grid.COLORS）"""
    return _MapView(lambda: {t.type: t.color for t in _types.values()})


def show_text_view():
    """エディタの方眼に、種類の名前でなく文字を出す種類（editor.grid.SHOW_TEXT）"""
    return _SetView(lambda: {t.type for t in _types.values() if t.show_text})


def tall_view():
    """縦にも伸びる種類（core.GROW_TALL）"""
    return _SetView(lambda: {t.type for t in _types.values() if t.tall})


def align_view():
    """文字の寄せ方を決められる種類（core.ALIGN_TYPES）"""
    return _SeqView(lambda: tuple(t.type for t in _types.values() if t.align))


# ---------------------------------------------------------------- 組み込み
for _kind in (
    EventKind("change", "文字が変わるたびに"),
    EventKind("double", "ダブルクリックされたとき（リスト・ツリーは項目、表は行）"),
    EventKind("drag", "ボタンを押したままマウスを動かしたとき"),
    EventKind("release", "マウスのボタンを離したとき"),
    EventKind(
        "right",
        "マウスの右ボタンが押されたとき（リスト・表・ツリーは、押した行・項目を選んでから）",
    ),
    EventKind("wheel", "マウスのホイールが回されたとき"),
    EventKind("edit", "セルが書き換えられたとき（どのセルかは ui.edited で読む）"),
    EventKind("open", "項目が開かれたとき（▷・ダブルクリック・→ キー）"),
    EventKind("move", "ボタンを押さずにマウスを動かしたとき"),
):
    register_event(_kind)

_PICKED = "項目が選ばれたとき"
_ALL = LOOK_KEYS  # 見え方を全部書ける（tk で作る部品）
_B = "hougan.widgets.build:make_"  # 組み込みの作る関数
_V = "hougan.widgets.value:"  # 組み込みの値の読み書き


def _builtin(type_, label, group, min_size, text="", value=None, **kw):
    """組み込みの部品の宣言（作る関数は make_<種類>、値は value の get_<value> / set_<value>）"""
    if value:
        kw.update(get=f"{_V}get_{value}", set=f"{_V}set_{value}")
    return WidgetType(type_, label, group, min_size, text, build=_B + type_, **kw)


for _wt in (
    _builtin(
        "label",
        "ラベル",
        "文字",
        (1, 1),
        "ラベル",
        "label",
        align=True,
        color="#f4f4f4",
        show_text=True,
        look_keys=_ALL,
    ),
    _builtin(
        "button",
        "ボタン",
        "操作",
        (2, 1),
        "ボタン",
        "label",
        event="押されたとき",
        color="#cfe3ff",
        show_text=True,
        look_keys=_ALL,
    ),
    _builtin(
        "entry",
        "入力欄",
        "入力",
        (3, 1),
        value="var",
        event="Enter キーが押されたとき",
        extra_events=("change",),
        input=True,
        look_keys=_ALL,
    ),
    _builtin(
        "display",
        "表示欄",
        "文字",
        (3, 1),
        value="var",
        align=True,
        color="#fff6c8",
        look_keys=_ALL,
    ),
    _builtin(
        "checkbox",
        "チェック",
        "入力",
        (2, 1),
        "チェック",
        "check",
        event="チェックが切り替わったとき",
        input=True,
        color="#e8f5e1",
        show_text=True,
        look_keys=_ALL,
    ),
    _builtin(
        "combobox",
        "選択肢",
        "入力",
        (3, 1),
        "A,B,C",
        "var",
        event=_PICKED,
        input=True,
        color="#e9ddff",
    ),
    _builtin(
        "listbox",
        "リスト",
        "一覧",
        (3, 3),
        "A,B,C",
        "listbox",
        event=_PICKED,
        extra_events=("double", "right"),
        tall=True,
        input=True,
        color="#ffe3d1",
        look_keys=_ALL,
    ),
    _builtin(
        "table",
        "表",
        "一覧",
        (4, 3),
        "列1,列2,列3",
        "table",
        event="行が選ばれたとき",
        extra_events=("double", "right", "edit"),
        tall=True,
        input=True,
        color="#ffd9c2",
    ),
    _builtin(
        "tree",
        "ツリー",
        "一覧",
        (3, 3),
        "フォルダ/ファイル",
        "tree",
        event=_PICKED,
        extra_events=("double", "right", "open"),
        tall=True,
        input=True,
        color="#f5dcc0",
    ),
    _builtin(
        "text",
        "複数行入力",
        "入力",
        (4, 3),
        value="text",
        extra_events=("change",),
        tall=True,
        input=True,
        look_keys=_ALL,
    ),
    _builtin("progress", "進捗バー", "状態", (3, 1), value="progress", color="#cdeeea"),
    _builtin(
        "radio",
        "ラジオ",
        "入力",
        (3, 1),
        "A,B,C",
        "var",
        event=_PICKED,
        input=True,
        color="#e8f5e1",
        look_keys=_ALL,
    ),
    _builtin(
        "spinbox",
        "数値入力",
        "入力",
        (2, 1),
        "0,100",
        "spinbox",
        event="値が変わったとき（矢印・Enter キー）",
        input=True,
        look_keys=_ALL,
    ),
    _builtin(
        "scale",
        "スライダー",
        "入力",
        (3, 1),
        "0,100",
        "scale",
        event="動かしたとき（動かしている間ずっと）",
        input=True,
        color="#cdeeea",
        look_keys=_ALL,
    ),
    _builtin(
        "panel",
        "パネル",
        "まとめる",
        (3, 3),
        tall=True,
        color="#dddddd",
        show_text=True,
        look_keys=_ALL,
    ),
    _builtin("tabs", "タブ", "まとめる", (4, 4), "タブ1,タブ2", tall=True, color="#d9d4c7"),
    _builtin(
        "image",
        "画像",
        "絵",
        (1, 1),
        value="image",
        event="クリックされたとき",
        tall=True,
        color="#e6f0f8",
        show_text=True,
        look_keys=("bg",),
    ),
    _builtin(
        "canvas",
        "キャンバス",
        "絵",
        (3, 3),
        event="マウスの左ボタンが押されたとき",
        extra_events=("double", "drag", "release", "right", "wheel", "move"),
        tall=True,
        color="#fdfdf6",
    ),
    _builtin("custom", "自由枠", "その他", (2, 2), tall=True, color="#e4f2d0", look_keys=("bg",)),
):
    register(_wt)
