"""部品の種類の登録表（tkinter 不要）。

組み込みの部品も、hougan を使うアプリが足す部品も、部品の種類ごとに WidgetType を 1 つ宣言して
register で登録する
（設計は docs/design-extensions.md）。core の WIDGET_TYPES・EVENTS などの表は、
この登録表から作るビューで、後から登録した種類も見える。

on_<id>_<名前> で呼ばれる追加のイベント（change・double など）は、名前ごとに説明の文が
決まっているので、EventKind として別に登録し、部品の種類はその名前を挙げる。
"""

import re
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass

# 組み込みの部品の、部品の一覧のツリーの分類（この順に並べる）。
# アプリが足す部品は、ここに無い分類も作れる（後ろに並ぶ）
GROUPS = ("文字", "操作", "入力", "一覧", "まとめる", "絵", "状態", "その他")

# 部品の種類の名前: 組み込みは英小文字・数字・_、アプリが足す部品は "アプリ名.部品名"
TYPE_NAME = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?")
EVENT_NAME = re.compile(r"[a-z][a-z0-9]*")


@dataclass(frozen=True)
class EventKind:
    """on_<id>_<name>(ui) で呼ばれる追加のイベント"""

    name: str  # 関数名の後ろに付ける名前（change など）
    when: str  # 呼ばれるタイミング（ひな形の説明に書く）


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
for _wt in (
    WidgetType("label", "ラベル", "文字", (1, 1), "ラベル", align=True),
    WidgetType("button", "ボタン", "操作", (2, 1), "ボタン", event="押されたとき"),
    WidgetType(
        "entry", "入力欄", "入力", (3, 1), event="Enter キーが押されたとき",
        extra_events=("change",),
    ),
    WidgetType("display", "表示欄", "文字", (3, 1), align=True),
    WidgetType(
        "checkbox", "チェック", "入力", (2, 1), "チェック", event="チェックが切り替わったとき"
    ),
    WidgetType("combobox", "選択肢", "入力", (3, 1), "A,B,C", event=_PICKED),
    WidgetType(
        "listbox", "リスト", "一覧", (3, 3), "A,B,C", event=_PICKED,
        extra_events=("double", "right"), tall=True,
    ),
    WidgetType(
        "table", "表", "一覧", (4, 3), "列1,列2,列3", event="行が選ばれたとき",
        extra_events=("double", "right", "edit"), tall=True,
    ),
    WidgetType(
        "tree", "ツリー", "一覧", (3, 3), "フォルダ/ファイル", event=_PICKED,
        extra_events=("double", "right", "open"), tall=True,
    ),
    WidgetType("text", "複数行入力", "入力", (4, 3), extra_events=("change",), tall=True),
    WidgetType("progress", "進捗バー", "状態", (3, 1)),
    WidgetType("radio", "ラジオ", "入力", (3, 1), "A,B,C", event=_PICKED),
    WidgetType(
        "spinbox", "数値入力", "入力", (2, 1), "0,100", event="値が変わったとき（矢印・Enter キー）"
    ),
    WidgetType(
        "scale", "スライダー", "入力", (3, 1), "0,100", event="動かしたとき（動かしている間ずっと）"
    ),
    WidgetType("panel", "パネル", "まとめる", (3, 3), tall=True),
    WidgetType("tabs", "タブ", "まとめる", (4, 4), "タブ1,タブ2", tall=True),
    WidgetType("image", "画像", "絵", (1, 1), event="クリックされたとき", tall=True),
    WidgetType(
        "canvas", "キャンバス", "絵", (3, 3), event="マウスの左ボタンが押されたとき",
        extra_events=("double", "drag", "release", "right", "wheel", "move"), tall=True,
    ),
    WidgetType("custom", "自由枠", "その他", (2, 2), tall=True),
):  # fmt: skip
    register(_wt)
