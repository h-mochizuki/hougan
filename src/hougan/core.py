"""方眼GUI: レイアウトのデータ構造と共通処理（tkinter 不要）

レイアウト(JSON)の形:
  {"title": "...", "cell": 32,
   "panel": {"cols": 24, "rows": 14, "widgets": [部品, ...]}}
部品:
  {"id": "name", "type": "entry", "text": "", "x": 2, "y": 0, "w": 5, "h": 1}
  type が "panel" の部品は "panel": {...} を持つ（中身は別パネル）
  type が "tabs" の部品は "tabs": [{"title": "...", "panel": {...}}, ...] を持つ
  type が "custom"（自由枠）の部品は、中身を handlers の build_<id>(ui, frame) で作る
x, y, w, h はすべて「マス」単位。
"""

import importlib.util
import json
import os
import re
import unicodedata
from typing import NamedTuple

from . import checks, custom_use, look, menu, tips, widget_types

# 部品の種類の表は、登録表（widget_types.py）から作るビュー。拡張が後から登録した種類も見える
# type: (表示名, 最小の横マス, 最小の縦マス, 初期の文字)
WIDGET_TYPES = widget_types.table_view()
ORDER = widget_types.order_view()


def min_size(t):
    return WIDGET_TYPES[t][1], WIDGET_TYPES[t][2]


def split_items(text):
    return [s.strip() for s in text.split(",") if s.strip()]


def number_range(text, default=(0, 100)):
    """数値入力・スライダーの文字「最小,最大」を (最小, 最大) の整数にする。読めなければ default"""
    try:
        lo, hi = (int(s) for s in split_items(text))
    except ValueError:
        return default
    return (lo, hi) if lo <= hi else (hi, lo)


def new_panel(cols, rows):
    return {"cols": cols, "rows": rows, "widgets": []}


def new_doc(title="新しい画面", cols=24, rows=14, cell=32):
    return {"title": title, "cell": cell, "panel": new_panel(cols, rows)}


# ---------------------------------------------------------------- 画面の倍率（DPI）
# レイアウトの cell は「96dpi の画面での 1 マス(px)」とみなし、
# 実行時に画面の DPI に合わせて拡大する。
# 文字（Tk の既定フォント）も DPI に合わせて大きくなるので、枠と文字の釣り合いが保たれる。
BASE_DPI = 96
SCALE_ENV = "HOUGAN_SCALE"  # 倍率を決め打ちする環境変数（例: 1.5。auto なら自動）
FIT_RATIO = 0.9  # 自動の倍率で拡大するとき、画面のこの割合までに収める


def auto_scale(dpi):
    """DPI からの倍率。96dpi より小さい画面（macOS は 72 と報告する）では縮めない"""
    return max(1.0, dpi / BASE_DPI)


def parse_scale(text):
    """倍率の文字（"1.5" など）を読む。"auto" や空なら None（自動）。
    0 以下・10 より大きい・数でない、なら ValueError"""
    text = (text or "").strip().lower()
    if text in ("", "auto"):
        return None
    scale = float(text)
    if not 0 < scale <= 10:
        raise ValueError(f"倍率は 0 より大きく 10 以下にしてください: {text}")
    return scale


def scaled_cell(cell, scale, fit=None):
    """倍率をかけた 1 マスの大きさ(px、整数)。
    fit（画面に収まる 1 マスの大きさ）があれば、それを超えないように縮める。
    ただし元の cell より小さくはしない（文字は縮まないので、枠だけ縮むと文字がはみ出すため）"""
    size = max(1, round(cell * scale))
    if fit is not None:
        size = max(min(size, int(fit)), cell)
    return size


def fit_cell(panel, screen_w, screen_h):
    """画面の FIT_RATIO に収まる 1 マスの大きさ(px)"""
    return min(screen_w * FIT_RATIO / panel["cols"], screen_h * FIT_RATIO / panel["rows"])


# ---------------------------------------------------------------- 伸びる列・行
# パネルの "grow_cols" / "grow_rows"（0 始まりの番号のリスト）に挙げた列・行が、
# 広げた分の幅・高さを受け持つ。その列・行をまたぐ部品は伸び、右・下の部品はずれる。
GROW_KEYS = {"cols": "grow_cols", "rows": "grow_rows"}

# 縦に伸びる部品（ほかの部品は、伸びる行をまたいでも縦は元の高さのまま上に寄せる）
GROW_TALL = widget_types.tall_view()


def grow_list(panel, axis):
    """パネルの伸びる列（axis="cols"）または行（axis="rows"）の番号。範囲外・重複は除く"""
    n, nums = panel[axis], panel.get(GROW_KEYS[axis], [])
    out = []
    for i in nums if isinstance(nums, list) else []:
        if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < n and i not in out:
            out.append(i)
    return sorted(out)


def can_grow(panel):
    """(横に伸びるか, 縦に伸びるか)"""
    return bool(grow_list(panel, "cols")), bool(grow_list(panel, "rows"))


def set_grow(panel, axis, nums):
    """伸びる列・行を設定する（空ならキーごと消して、今までどおりの JSON にする）"""
    key = GROW_KEYS[axis]
    nums = sorted({i for i in nums if 0 <= i < panel[axis]})
    if nums:
        panel[key] = nums
    else:
        panel.pop(key, None)


def toggle_grow(panel, axis, i):
    """i 番の列・行の「伸びる」を切り替え、切り替えた後に伸びるなら True"""
    nums = grow_list(panel, axis)
    on = i not in nums
    set_grow(panel, axis, [*nums, i] if on else [n for n in nums if n != i])
    return on


def trim_grow(panel):
    """パネルを小さくしたとき、範囲外になった伸びる列・行を取り除く。取り除いたら True"""
    changed = False
    for axis, key in GROW_KEYS.items():
        if key in panel:
            before = panel[key]
            set_grow(panel, axis, grow_list(panel, axis))
            changed |= panel.get(key) != before
    return changed


def parse_grow(text):
    """「3,10」のような文字を番号のリストにする。読めなければ ValueError"""
    return [int(s) for s in split_items(text)]


def track_edges(n, cell, grow, extra):
    """n 本の列（行）の境目の位置(px)を [0, ..., 全体] で返す。
    extra(px) を grow の列に均等に足し、割り切れない分は最後の grow の列に足す"""
    extra = max(0, int(extra))
    add = [0] * n
    if grow and extra:
        each, rest = divmod(extra, len(grow))
        for i in grow:
            add[i] = each
        add[grow[-1]] += rest
    edges = [0]
    for i in range(n):
        edges.append(edges[-1] + cell + add[i])
    return edges


def widget_rect(wd, xs, ys, cell):
    """部品の位置と大きさ (x, y, 幅, 高さ) を px で返す（余白は含まない）。
    xs, ys は track_edges の結果。縦に伸びない部品は元の高さのまま"""
    x, y = xs[wd["x"]], ys[wd["y"]]
    w = xs[wd["x"] + wd["w"]] - x
    if wd["type"] in GROW_TALL:
        h = ys[wd["y"] + wd["h"]] - y
    else:
        h = wd["h"] * cell
    return x, y, w, h


def is_part(wd):
    """別のファイルのレイアウトを埋め込むパネル（"file" を書いたパネル）か。中身はそのファイルの
    小さな画面（自分の id・handlers・ui を持つ）で、この画面の方眼には含めない"""
    return wd["type"] == "panel" and "file" in wd


def has_inner(wd):
    """中に方眼を持つ部品（パネル・タブ）か。埋め込むパネル（中身は別のファイル）は含めない"""
    return wd["type"] in ("panel", "tabs") and not is_part(wd)


# パッケージの中のファイル "パッケージ:パス"（"hougan:editor/ui/editor_palette.json"）。
# パッケージの名前は 2 文字以上（Windows の "C:/..." と区別する）
PACKAGE_FILE = re.compile(r"([A-Za-z_][\w]+(?:\.[A-Za-z_]\w*)*):(?![\\/])(.+)")


def package_file(name):
    """name が "パッケージ:パス" なら (パッケージ, パス)、そうでなければ None"""
    m = PACKAGE_FILE.fullmatch(name) if isinstance(name, str) else None
    return (m.group(1), m.group(2)) if m else None


def part_path(layout_path, wd):
    """埋め込むパネル wd のファイルのパス。ふつうはレイアウト layout_path のフォルダからの相対、
    "パッケージ:パス" なら、入れてあるそのパッケージのフォルダからの相対。
    パッケージが見つからなければ FileNotFoundError（理由の文つき）"""
    found = package_file(wd["file"])
    if found:
        package, rel = found
        try:
            spec = importlib.util.find_spec(package)
        except (ImportError, ValueError):
            spec = None
        folders = spec.submodule_search_locations if spec else None
        if not folders:
            raise FileNotFoundError(f"パッケージ {package} が見つかりません（入れてありますか？）")
        return os.path.normpath(os.path.join(list(folders)[0], rel))
    folder = os.path.dirname(os.path.abspath(layout_path)) if layout_path else os.getcwd()
    return os.path.normpath(os.path.join(folder, wd["file"]))


def child_panels(wd):
    if is_part(wd):
        return []  # 中身は別のファイル（別の画面）
    if wd["type"] == "panel":
        return [wd["panel"]]
    if wd["type"] == "tabs":
        return [t["panel"] for t in wd["tabs"]]
    return []


def iter_panels(panel):
    yield panel
    for wd in panel["widgets"]:
        for sub in child_panels(wd):
            yield from iter_panels(sub)


def all_widgets(panel):
    for p in iter_panels(panel):
        yield from p["widgets"]


def unique_id(doc, t):
    """種類 t の新しい部品の id（button1 など）。アプリが足した種類 "report.text" は、
    . の後ろから作る（text1。id は handlers の関数名 on_<id> にも使うので、. を入れない）"""
    base = t.rsplit(".", 1)[-1]
    used = {w["id"] for w in all_widgets(doc["panel"])}
    n = 1
    while f"{base}{n}" in used:
        n += 1
    return f"{base}{n}"


# 表の列の寄せ方（columns の "align"）。左が既定
ALIGNS = ("left", "center", "right")
ALIGN_TYPES = widget_types.align_view()  # 文字の寄せ方（"align"）を決められる部品


def align_problem(wd):
    """ラベル・表示欄の文字の寄せ方 "align" の問題（無ければ None）"""
    if "align" not in wd:
        return None
    if wd["type"] not in ALIGN_TYPES:
        return f"'{wd['id']}' には寄せ方（align）を付けられません（ラベル・表示欄だけ）"
    if wd["align"] not in ALIGNS:
        return (
            f"'{wd['id']}' の寄せ方 {wd['align']!r} は、"
            + "・".join(f'"{a}"' for a in ALIGNS)
            + " のどれかで書いてください"
        )
    return None


class Column(NamedTuple):
    """表の列。width は幅のマス（None なら残りを分け合う）、align は ALIGNS のどれか、
    edit はセルを編集できるか（False・True（文字を打ち込む）・選択肢のリスト（その中から選ぶ））"""

    title: str
    width: float | None = None
    align: str = "left"
    edit: bool | list = False


def table_columns(wd):
    """表の列の一覧（Column のリスト）。
    columns があればそれを、無ければ文字（「コード,名前」のカンマ区切り）を読む"""
    cols = wd.get("columns")
    if cols is None:
        return [Column(title) for title in split_items(wd.get("text", "")) or ["列1"]]
    out = []
    for c in cols:
        if isinstance(c, str):
            out.append(Column(c))
        else:
            out.append(
                Column(c["title"], c.get("width"), c.get("align", "left"), c.get("edit", False))
            )
    return out or [Column("列1")]


def set_table_columns(wd, columns):
    """表の列を columns（Column か、(見出し, 幅, 寄せ方, 編集) の組のリスト）にする。
    幅・寄せ方・編集をどの列も決めていなければ、columns を書かず、文字（カンマ区切り）だけにする
    （今までのレイアウトと同じ形）"""
    columns = [Column(*c) for c in columns]
    wd["text"] = ",".join(c.title for c in columns)
    if all(c == Column(c.title) for c in columns):
        wd.pop("columns", None)
        return
    out = []
    for c in columns:
        d = {"title": c.title}
        if c.width is not None:
            d["width"] = c.width
        if c.align != "left":
            d["align"] = c.align
        if c.edit:
            d["edit"] = c.edit
        out.append(c.title if len(d) == 1 else d)
    wd["columns"] = out


def columns_problems(wd):
    """columns の書き方の問題（文章のリスト）"""
    if "columns" not in wd:
        return []
    wid, cols = wd["id"], wd["columns"]
    if wd["type"] != "table":
        return [f"'{wid}' の columns は、表にだけ書けます"]
    how = (
        '（列ごとに "見出し" か {"title": "見出し", "width": 幅のマス, "align": "right", '
        '"edit": true}）'
    )
    if not isinstance(cols, list) or not cols:
        return [f"'{wid}' の columns は、列のリストで書いてください" + how]
    errs = []
    for i, c in enumerate(cols):
        if isinstance(c, str):
            continue
        if not isinstance(c, dict) or not isinstance(c.get("title"), str):
            errs.append(f"'{wid}' の columns の {i + 1} 列目の書き方が違います" + how)
            continue
        extra = sorted(set(c) - {"title", "width", "align", "edit"})
        if extra:
            errs.append(
                f"'{wid}' の columns の {i + 1} 列目に、使えない項目があります: {', '.join(extra)}"
            )
        width = c.get("width")
        if width is not None and not (
            isinstance(width, int | float) and not isinstance(width, bool) and width > 0
        ):
            errs.append(
                f"'{wid}' の列「{c['title']}」の幅 {width!r} は、"
                "0 より大きい数（マス）で書いてください"
            )
        if c.get("align", "left") not in ALIGNS:
            errs.append(
                f"'{wid}' の列「{c['title']}」の寄せ方 {c['align']!r} は、"
                + "・".join(f'"{a}"' for a in ALIGNS)
                + " のどれかで書いてください"
            )
        edit = c.get("edit", False)
        if not (
            isinstance(edit, bool)
            or (isinstance(edit, list) and edit and all(isinstance(e, str) for e in edit))
        ):
            errs.append(
                f"'{wid}' の列「{c['title']}」の edit {edit!r} は、true / false か、"
                '選択肢の文字のリスト（["左", "中央", "右"] など）で書いてください'
            )
    return errs


def fix_children(wd):
    """panel / tabs 部品の中身(子パネル)を、文字や大きさに合わせて整える"""
    t = wd["type"]
    if is_part(wd):
        wd.pop("panel", None)  # 中身は別のファイル
    elif t == "panel":
        if "panel" not in wd:
            wd["panel"] = new_panel(wd["w"], wd["h"])
    elif t == "tabs":
        old = wd.get("tabs", [])
        if not wd.get("text", "").strip() and old:
            wd["text"] = ",".join(x["title"] for x in old)
        titles = split_items(wd.get("text", "")) or ["タブ1"]
        tabs = []
        for i, title in enumerate(titles):
            if i < len(old):
                tabs.append({"title": title, "panel": old[i]["panel"]})
            else:
                tabs.append({"title": title, "panel": new_panel(wd["w"], max(1, wd["h"] - 1))})
        wd["tabs"] = tabs


def make_widget(doc, t, x, y, w, h):
    _, mw, mh, default = WIDGET_TYPES[t]
    wd = {
        "id": unique_id(doc, t),
        "type": t,
        "text": default,
        "x": x,
        "y": y,
        "w": max(w, mw),
        "h": max(h, mh),
    }
    fix_children(wd)
    return wd


def fits(panel, x, y, w, h):
    return x >= 0 and y >= 0 and x + w <= panel["cols"] and y + h <= panel["rows"]


def can_overlap(type_name):
    """部品の種類 type_name が、ほかの部品と重なってよいか（宣言の overlap。知らない種類は偽）"""
    return layer(type_name) != 1


def layer(type_name):
    """部品の種類 type_name を、重なったときに描く層: 0 は下（overlap=True）、1 はふつう、
    2 は上（overlap="above"）。エディタの方眼は層の順に描き、クリックでは上の層から選ぶ"""
    try:
        overlap = widget_types.get(type_name).overlap
    except KeyError:
        return 1
    return 2 if overlap == widget_types.ABOVE else 0 if overlap else 1


def overlaps(panel, x, y, w, h, ignore=None, type_=None):
    """(x, y, w, h) に置く部品が、ほかの部品（ignore は除く）と重なるか。
    type_ は置く部品の種類（省略すると ignore の種類）。どちらかが重なってよい部品なら数えない"""
    if type_ is None and isinstance(ignore, dict):
        type_ = ignore.get("type")
    if type_ is not None and can_overlap(type_):
        return False
    for o in panel["widgets"]:
        if o is ignore or can_overlap(o.get("type")):
            continue
        if x < o["x"] + o["w"] and o["x"] < x + w and y < o["y"] + o["h"] and o["y"] < y + h:
            return True
    return False


def can_place(panel, x, y, w, h, ignore=None, type_=None):
    """パネルの中に収まり、ほかの部品と重ならないか（type_ は overlaps と同じ）"""
    return fits(panel, x, y, w, h) and not overlaps(panel, x, y, w, h, ignore, type_)


def validate(doc, path=None, _opening=()):
    """問題点を文章のリストで返す（空なら問題なし）。
    path（このレイアウトのファイル）を渡すと、埋め込むパネルのファイルも読んで調べる"""
    errs, seen = [], set()
    for p in iter_panels(doc["panel"]):
        for axis, key in GROW_KEYS.items():
            nums = p.get(key, [])
            if not isinstance(nums, list) or len(grow_list(p, axis)) != len(nums):
                what = "列" if axis == "cols" else "行"
                errs.append(
                    f"{key} {nums!r} に使えない番号があります"
                    f"（0〜{p[axis] - 1} の{what}番号を重複なしで）"
                )
        for wd in p["widgets"]:
            wid = wd["id"]
            if wid in seen:
                errs.append(f"id '{wid}' が重複しています")
            seen.add(wid)
            mw, mh = min_size(wd["type"])
            if wd["w"] < mw or wd["h"] < mh:
                errs.append(f"'{wid}' が最小サイズ {mw}x{mh} より小さいです")
            errs.extend(checks.rule_problems(wd))
            errs.extend(columns_problems(wd))
            if align_problem(wd):
                errs.append(align_problem(wd))
            if "file" in wd:
                errs.extend(part_problems(wd, path, _opening))
            if "data" in wd:
                errs.extend(part_data_problems(wd))
            if tips.tip_problem(wd):
                errs.append(tips.tip_problem(wd))
            errs.extend(custom_use.layout_problems(wd))  # 自由枠の "use" / "options"
            errs.extend(widget_types.props_problems(wd))  # アプリの部品の設定 "props"
            errs.extend(look.widget_problems(wd))  # 見え方（bg・fg・font_size・bold）
            if not fits(p, wd["x"], wd["y"], wd["w"], wd["h"]):
                errs.append(f"'{wid}' がパネルの外に出ています")
            elif overlaps(p, wd["x"], wd["y"], wd["w"], wd["h"], wd):
                errs.append(f"'{wid}' が他の部品と重なっています")
    asked = doc.get("confirm_close")
    if asked is not None and not isinstance(asked, bool | str):
        errs.append("confirm_close は true / false か、閉じるときに出す確認の文で書いてください")
    errs.extend(look.doc_problems(doc))
    errs.extend(app_problems(doc))
    return errs + menu.validate_menu(doc, seen)


APP_NAME = re.compile(r"[a-z][a-z0-9_]*")


def app_problems(doc):
    """画面全体の、アプリの値 "app": {"アプリ名": {...}} の形の問題
    （中身はアプリが決めるので見ない）"""
    if "app" not in doc:
        return []
    apps = doc["app"]
    if not isinstance(apps, dict):
        return ['"app" は {"アプリ名": {...}} の形で書いてください']
    errs = []
    for name, values in apps.items():
        if not APP_NAME.fullmatch(name):
            errs.append(f'"app" のアプリ名に使えません（英小文字・数字・_）: {name!r}')
        elif not isinstance(values, dict):
            errs.append(f'"app" の {name} は {{...}} の形で書いてください')
    return errs


def part_data_problems(wd):
    """埋め込むパネル wd に書いた、パーツに渡す値 data の問題"""
    if not is_part(wd):
        return [f"'{wd['id']}' の data は、ファイル（file）を埋め込むパネルにだけ書けます"]
    if not isinstance(wd["data"], dict):
        return [f"'{wd['id']}' の data は、{{\"名前\": 値, ...}} の形で書いてください"]
    return []


def part_problems(wd, path, opening=()):
    """埋め込むパネル wd（"file" を書いたパネル）の問題。path（このレイアウトのファイル）が
    あれば、そのファイルを読んで中も調べる。
    opening は読んでいる途中のファイル（読み合いを見つける）"""
    wid, name = wd["id"], wd["file"]
    if wd["type"] != "panel":
        return [f"'{wid}' にはファイル（file）を書けません（パネルだけ）"]
    if not isinstance(name, str) or not name.endswith(".json"):
        return [
            f"'{wid}' のファイル {name!r} は、レイアウトのファイル（.json）の名前で書いてください"
        ]
    if path is None:
        return []
    try:
        target = part_path(path, wd)
    except FileNotFoundError as e:
        return [f"'{wid}' のファイル {name}: {e}"]
    if target in opening or target == os.path.normpath(os.path.abspath(path)):
        return [
            f"'{wid}' のファイル {name} は、読み込んでいる途中のファイルをまた読み込みます"
            "（読み合い）"
        ]
    try:
        part = load(target)
    except FileNotFoundError:
        return [f"'{wid}' のファイル {name} が見つかりません"]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        return [f"'{wid}' のファイル {name} を読めません（{e}）"]
    opening = (*opening, os.path.normpath(os.path.abspath(path)))
    problems = validate(part, target, opening)
    if part.get("menu"):
        problems.append("メニューバー（menu）は、埋め込むと使われません")
    return [f"{name}: {p}" for p in problems] + part_size_problems(wd, part)


def part_room(wd):
    """埋め込むパネル wd の中に、はみ出さずに入る方眼のマス数 (横, 縦)。
    部品の周りの余白を枠線に重ねるので、見出しが無ければパネルと同じ w x h。
    見出しがあれば、縦に 1 マス使う"""
    heading = 1 if wd.get("text", "").strip() else 0
    return wd["w"], max(1, wd["h"] - heading)


PART_SLACK = 1  # 埋め込むファイルの方眼がこれだけ小さくても（余白が空いても）知らせない（マス）


def part_size_problems(wd, part):
    """埋め込むパネル wd の大きさと、埋め込むファイル part の方眼が合っていなければ、その説明"""
    room_cols, room_rows = part_room(wd)
    p = part["panel"]
    cols, rows = p["cols"], p["rows"]
    grow_x, grow_y = can_grow(p)
    where = (
        f"'{wd['id']}' の中に入るのは {room_cols}x{room_rows} マスですが、"
        f"{wd['file']} の方眼は {cols}x{rows} マスです"
    )
    if cols > room_cols or rows > room_rows:
        return [f"{where}（はみ出した分は、スクロールして見ることになります）"]
    if (cols < room_cols - PART_SLACK and not grow_x) or (
        rows < room_rows - PART_SLACK and not grow_y
    ):
        return [f"{where}（伸びる列・行が無いので、余った 2 マス以上が空いたままになります）"]
    return []


def _fix_all(panel):
    for wd in panel["widgets"]:
        wd.setdefault("text", "")
        if wd["type"] == "table" and not columns_problems(wd) and "columns" in wd:
            wd["text"] = ",".join(c.title for c in table_columns(wd))
        fix_children(wd)
        for sub in child_panels(wd):
            _fix_all(sub)


def load(path):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    doc.setdefault("title", "無題")
    doc.setdefault("cell", 32)
    _fix_all(doc["panel"])
    return doc


def save(path, doc):
    """doc を JSON で path に書く。最後に改行を付ける（git などで「末尾に改行が無い」と
    差分が出ないように）"""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")


# ---------------------------------------------------------------- handlers のひな形
# 操作したときに on_<id>(ui) が呼ばれる部品と、呼ばれるタイミング（runner の make_widget と対応）
EVENTS = widget_types.events_view()

# on_<id>_<名前>(ui) で呼ばれる追加のイベント: 名前 → (使える部品, 呼ばれるタイミング)
EXTRA_EVENTS = widget_types.extra_events_view()


def split_handler_name(name, ids):
    """関数名 on_xxx を (部品 id, 追加イベント名または None) に分ける。
    部品の id そのものを優先し（on_a_change は id 'a_change' があればそちら）、
    当てはまらなければ (None, None)"""
    if not name.startswith("on_"):
        return None, None
    rest = name[len("on_") :]
    if rest in ids:
        return rest, None
    for ev in EXTRA_EVENTS:
        base = rest.removesuffix("_" + ev)
        if base != rest and base in ids:
            return base, ev
    return None, None


def handlers_path(layout_path):
    """レイアウト（xxx.json）に対応する handlers ファイルのパス。
    同じフォルダの xxx_handlers.py、無ければ handlers.py。どちらも無ければ xxx_handlers.py。"""
    folder = os.path.dirname(os.path.abspath(layout_path))
    stem = os.path.splitext(os.path.basename(layout_path))[0]
    own = os.path.join(folder, stem + "_handlers.py")
    shared = os.path.join(folder, "handlers.py")
    if not os.path.exists(own) and os.path.exists(shared):
        return shared
    return own


def handler_name(wd):
    """部品 wd のために handlers に書く関数の名前。自由枠は build_<id>（"use" で作る自由枠は
    書かない）、操作で呼ばれる部品は on_<id>。どちらでもない（書く関数が無い）部品は None"""
    if wd["type"] == "custom":
        return None if "use" in wd else "build_" + wd["id"]
    if wd["type"] in EVENTS or wd["type"] == "menuitem":
        return "on_" + wd["id"]
    return None


STUB_WIDTH = 88  # ひな形の 1 行の幅の上限（ruff・black の既定の 88 桁。全角は 2 桁と数える）
_CLOSERS = "、。）」』！？："  # 行の頭に来ないようにする文字


def _text_width(text):
    """文字列の幅（全角は 2 桁）"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _phrases(text):
    """折り返してよい所で text を切ったリスト
    （「、」「）」などの後ろ・空白の後ろ・「（」の前で切る。英数字の続きは、空白まで切らない）"""
    out, cur = [], ""
    for c in text:
        if c == "（" and cur:
            out.append(cur)
            cur = ""
        cur += c
        if c in _CLOSERS or c == " ":
            out.append(cur)
            cur = ""
    return out + [cur] if cur else out


def comment_lines(text, indent="    ", width=STUB_WIDTH):
    """text を、幅 width に収まる「# 」のコメントの行（改行付き）にする。
    なるべく「、」「）」の後ろや空白で折り返す（入りきらない長い文は、文字の間で折り返す）"""
    head = indent + "# "
    room = width - _text_width(head)
    lines, line = [], ""
    for ph in _phrases(text):
        if line and _text_width(line + ph.rstrip()) > room:
            lines.append(line.rstrip())
            line = ""
        line += ph
        while _text_width(line.rstrip()) > room:  # 1 つの句が長すぎる: 文字の間で切る
            cut = 0
            while _text_width(line[: cut + 1]) <= room:
                cut += 1
            lines.append(line[:cut])
            line = line[cut:]
    lines.append(line.rstrip())
    return "".join(f"{head}{ln}\n" for ln in lines if ln)


def custom_stub(wid):
    """自由枠 wid 用の build_<id>(ui, frame) のひな形"""
    return (
        f"def build_{wid}(ui, frame):\n"
        "    # 自由枠: 画面を作るときに 1 回呼ばれる。\n"
        "    # frame（tk.Frame）の中に、tkinter の部品を自由に置く\n"
        "    # 例: ファイルの先頭に import tkinter as tk と書き、\n"
        '    #     tk.Label(frame, text="こんにちは").pack(fill="both", expand=True)\n'
        "    # 戻り値に get() と set(値) があれば、ui.get / ui.set で読み書きできる\n"
        "    pass\n"
    )


def menu_handler_items(doc):
    """メニューの項目を、ひな形を書くための形 {"type": "menuitem", "id", "text", "check"?}
    にしたリスト（add_handler_stubs に部品と一緒に渡せる）"""
    out = []
    for e in menu.menu_items(doc):
        if isinstance(e.get("id"), str) and e["id"].isidentifier():
            item = {"type": "menuitem", "id": e["id"], "text": e.get("label", "")}
            if "check" in e:
                item["check"] = e["check"]
            if e.get("key"):
                item["key"] = e["key"]
            out.append(item)
    return out


def menu_stub(item):
    """メニューの項目用の on_<id>(ui) のひな形"""
    wid = item["id"]
    key = f"（{item['key']} でも）" if item.get("key") else ""
    note = comment_lines(f"メニューの「{item['text']}」: 選ばれたときに呼ばれる{key}")
    if "check" in item:
        note += comment_lines(f'例: checked = ui.get("{wid}")  # チェックが付いていれば True')
    return f"def on_{wid}(ui):\n{note}    pass\n"


def custom_use_stubs(wd):
    """ "use" で作る自由枠 wd の、知らせ（作る関数の events）ごとの on_<id>_<名前>(ui) のひな形。
    [(関数名, ひな形), ...]（関数が読めない・知らせが無ければ空）"""
    fn, _ = (
        custom_use.resolve(wd["use"])
        if custom_use.USE.fullmatch(wd.get("use", ""))
        else (None, None)
    )
    out = []
    for ev, when in custom_use.events_of(fn).items() if fn else ():
        name = f"on_{wd['id']}_{ev}"
        note = comment_lines(f"自由枠（{wd['use']}）: {when}に呼ばれる")
        out.append((name, f"def {name}(ui):\n{note}    pass\n"))
    return out


def handler_stub(wd):
    """部品 wd 用の on_<id>(ui)（自由枠なら build_<id>(ui, frame)）のひな形（関数1つ分の文字列）"""
    wid, t = wd["id"], wd["type"]
    if t == "custom":
        return custom_stub(wid)
    if t == "menuitem":
        return menu_stub(wd)
    name = WIDGET_TYPES[t][0]
    text = wd.get("text", "")
    shown = f"「{text}」" if text and t in ("button", "checkbox") else ""
    # 値を読む例は、使わないまま残すとリント（ruff など）に「使っていない変数」と言われるので、
    # コメントにしておく
    example = {
        "button": "",
        "image": "",
        "checkbox": f'checked = ui.get("{wid}")  # True / False',
        "table": f'row = ui.get("{wid}")  # 選ばれた行（文字のリスト）',
        "tree": f'path = ui.selected_path("{wid}")  # 選ばれた項目の、根元からの文字のリスト',
        "canvas": f'x, y = ui.canvas("{wid}").mouse  # 押した位置（px。左上が 0, 0）',
    }.get(t, f'value = ui.get("{wid}")  # 入力・選択された値')
    lines = comment_lines(f"{name}{shown}: {EVENTS[t]}に呼ばれる") + "".join(
        comment_lines(f"（{when}呼ぶなら on_{wid}_{ev}(ui) も書ける）")
        for ev, (types, when) in EXTRA_EVENTS.items()
        if t in types
    )
    if example:
        lines += comment_lines("例: " + example)
    return f"def on_{wid}(ui):\n{lines}    pass\n"


def handlers_header(stem):
    """新しい handlers ファイル（<stem>_handlers.py）の先頭に書く説明"""
    return (
        f'"""{stem}.json 用の動作。on_<部品id>(ui) が、その部品の操作で呼ばれる。\n'
        "ui.get(id) で値を読み、ui.set(id, 値) で書く。\n"
        '詳しくは docs/handlers.md を参照。"""\n'
    )


def add_handler_stubs(path, widgets):
    """handlers ファイル path に、まだ無い on_<id>(ui)（自由枠は build_<id>(ui, frame)）の
    ひな形を書き足す（無ければ作る）。書く関数が無い部品は対象外。
    (追加した関数名のリスト, 既にあった関数名のリスト) を返す。"""
    exists = os.path.exists(path)
    if exists:
        with open(path, encoding="utf-8") as f:
            src = f.read()
    else:
        src = handlers_header(os.path.basename(path).removesuffix(".py").removesuffix("_handlers"))
    defined = set(re.findall(r"^def ((?:on|build)_\w+)\s*\(", src, re.MULTILINE))
    added, already = [], []
    for wd in widgets:
        if wd["type"] == "custom" and "use" in wd:
            stubs = custom_use_stubs(wd)  # 作る関数が知らせる on_<id>_<名前>
        else:
            fname = handler_name(wd)
            stubs = [(fname, None)] if fname else []
        for fname, stub in stubs:
            if fname in defined:
                already.append(fname)
                continue
            src = src.rstrip("\n") + "\n\n\n" + (stub or handler_stub(wd))
            defined.add(fname)
            added.append(fname)
    if added:
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
    return added, already


# ---------------------------------------------------------------- 部品の複製
def copy_id(used, wid):
    """wid をもとにした、used に無い新しい id（greet → greet2、sb1 → sb2 …）"""
    base = wid.rstrip("0123456789") or wid
    n = 2
    while f"{base}{n}" in used:
        n += 1
    return f"{base}{n}"


# ---------------------------------------------------------------- id の変更を handlers に反映
# 部品の id を書く ui のメソッド（ui.get("id") など）
ID_METHODS = (
    "get", "set", "set_items", "items_of", "selected_index", "values", "enable", "disable",
    "is_enabled", "show", "hide", "is_shown", "focus", "custom", "canvas",
    "sort", "sorted_by", "edited", "set_cell", "select_index",
)  # fmt: skip


def rename_id_in_source(src, old, new):
    """handlers のソース src の中で、部品の id old を new に書き換える。
    書き換えるのは関数名 on_<old> と on_<old>_change など、自由枠の build_<old>
    （呼び出し・参照も含む）と、
    ui.get("old") のような ui のメソッドの最初の引数の id だけ
    （ほかの文字列や辞書のキーには触れない）。
    (新しいソース, 関数名を書き換えた数, ui の呼び出しを書き換えた数) を返す。"""
    extra = "|".join("_" + ev for ev in EXTRA_EVENTS)
    func = re.compile(rf"\b(on|build)_{re.escape(old)}((?:{extra})?)\b")  # on_<id>_change なども
    src, n_func = func.subn(lambda m: f"{m.group(1)}_{new}{m.group(2)}", src)
    call = re.compile(rf"(\bui\.(?:{'|'.join(ID_METHODS)})\(\s*)([\"']){re.escape(old)}\2")
    src, n_call = call.subn(lambda m: f"{m.group(1)}{m.group(2)}{new}{m.group(2)}", src)
    return src, n_func, n_call


def defines_handler(src, wid):
    """src に def on_<wid>( か def build_<wid>( があるか"""
    return re.search(rf"^def (?:on|build)_{re.escape(wid)}\s*\(", src, re.MULTILINE) is not None
