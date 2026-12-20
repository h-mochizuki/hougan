"""部品・パネル・画面の見え方（背景色・文字色・文字の大きさ・太字）。tkinter 不要。

レイアウトの部品と、画面全体（レイアウトのいちばん上）に書く:

  "bg": "#rrggbb"   背景色
  "fg": "#rrggbb"   文字色
  "font_size": 12   文字の大きさ（ポイント。FONT_SIZES の範囲の整数）
  "bold": true      太字

画面・パネル（とタブの中）に書いた見え方は、中の部品の最初の見え方になる（部品に書けば、そちらが
勝つ）。書ける項目は、部品の種類の宣言（WidgetType.look）が決める。tk で作る部品は全部、
画像・自由枠は背景色だけ。ttk で作る部品（選択肢・表・ツリー・タブ・進捗バー）と、
キャンバス（地の色は文字に書く）には書けず、パネルや画面の見え方も引き継がない。
"""

from hougan import widget_types
from hougan.widget_types import COLOR, LOOK_KEYS

KEYS = LOOK_KEYS
NAMES = {"bg": "背景色", "fg": "文字色", "font_size": "文字の大きさ", "bold": "太字"}
FONT_SIZES = (6, 72)  # 文字の大きさ（ポイント）の範囲


def value_problem(key, value):
    """見え方の項目 key の値 value の問題（無ければ None）"""
    if key in ("bg", "fg"):
        if isinstance(value, str) and COLOR.fullmatch(value):
            return None
        return f'{NAMES[key]}（{key}）は "#rrggbb" の形で書いてください: {value!r}'
    if key == "font_size":
        lo, hi = FONT_SIZES
        if isinstance(value, int) and not isinstance(value, bool) and lo <= value <= hi:
            return None
        return f"{NAMES[key]}（{key}）は {lo}〜{hi} の整数で書いてください: {value!r}"
    if isinstance(value, bool):
        return None
    return f"{NAMES[key]}（{key}）は true / false で書いてください: {value!r}"


def own(d):
    """部品・画面 d に書いてある見え方（{項目: 値}）"""
    return {k: d[k] for k in KEYS if k in d}


def allowed(type_name):
    """部品の種類 type_name に書ける見え方の項目（登録していない種類なら空）"""
    try:
        return widget_types.get(type_name).look_keys
    except KeyError:
        return ()


def pick(look, keys):
    """見え方 look のうち、項目 keys の分だけ"""
    return {k: v for k, v in look.items() if k in keys}


def inherit(outer, d, keys=KEYS):
    """外側（画面・パネル）の見え方 outer に、d に書いた見え方（keys の分だけ）を重ねたもの"""
    return {**outer, **pick(own(d), keys)}


def _who_can(key):
    names = [t.label for t in widget_types.all_types() if key in t.look_keys]
    return "・".join(names)


def widget_problems(wd):
    """部品 wd に書いた見え方の問題（文のリスト）。種類が登録されていなければ調べない"""
    try:
        keys = widget_types.get(wd.get("type")).look_keys
    except KeyError:
        return []
    errs = []
    for key, value in own(wd).items():
        if key not in keys:
            errs.append(
                f"'{wd['id']}' には{NAMES[key]}（{key}）を書けません（書けるのは {_who_can(key)}）"
            )
        elif value_problem(key, value):
            errs.append(f"'{wd['id']}' の{value_problem(key, value)}")
    return errs


def doc_problems(doc):
    """画面全体（レイアウトのいちばん上）に書いた見え方の問題（文のリスト）"""
    return [f"画面の{value_problem(k, v)}" for k, v in own(doc).items() if value_problem(k, v)]


class LookProp(widget_types.Prop):
    """エディタの見え方の欄（PropFields）に渡す項目。既定の値（書かない）も使える"""

    def problem(self, value):
        if value == self.default:
            return None
        return value_problem(self.name, value)


def props(keys=KEYS):
    """見え方の項目 keys の、エディタの欄の宣言（既定の値は「書かない」: 空・0・false）"""
    tips = {
        "bg": "空なら外側と同じ",
        "fg": "空なら外側と同じ",
        "font_size": f"{FONT_SIZES[0]}〜{FONT_SIZES[1]}。0 なら外側と同じ",
        "bold": "",
    }
    kinds = {
        "bg": ("color", ""),
        "fg": ("color", ""),
        "font_size": ("int", 0),
        "bold": ("bool", False),
    }
    return tuple(LookProp(k, kinds[k][0], kinds[k][1], label=NAMES[k], tip=tips[k]) for k in keys)
