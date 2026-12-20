"""画面（ウィンドウ）を1つ開く: レイアウトを読み、handlers をつなぎ、startup を呼ぶ

メイン画面（hougan run）も、ui.open / ui.open_modal で開く画面も、ここの open_window で作る。
"""

import ast
import copy
import importlib.util
import os
import sys
import tkinter as tk
from tkinter import messagebox

from hougan import checks, core, custom_use, errors, look, menu, tips
from hougan.ui import UI
from hougan.widgets import build_panel
from hougan.widgets.paint import inherited, paint


def load_handlers(layout_path, explicit=None):
    """レイアウトに対応する handlers ファイルを読み込む（無ければ None）。
    画面を開くたびに読み込み直すので、handlers のグローバル変数は画面ごとに別になる。
    handlers から同じフォルダのほかの .py を import できるよう、そのフォルダを import の探し先に足す
    （import したファイルは、Python のふつうの import と同じく 1 度だけ読まれ、
    画面どうしで共有される）"""
    path = explicit or core.handlers_path(layout_path)
    if not os.path.exists(path):
        return None
    make_importable(os.path.dirname(os.path.abspath(path)))
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_importable(folder):
    """folder の .py を import できるようにする（sys.path の先頭に足す。足してあれば何もしない）。
    python でスクリプトを動かしたとき、そのスクリプトのフォルダが先頭に入るのと同じ"""
    if folder not in sys.path:
        sys.path.insert(0, folder)


def check_handlers(handlers, doc):
    """handlers の on_<id> のうち、呼ばれないもの（レイアウトに無い id を指している、
    その部品では起きない操作を指している）を文章のリストで返す"""
    names = [
        n
        for n in (vars(handlers) if handlers is not None else ())
        if n.startswith(("on_", "build_")) and callable(getattr(handlers, n))
    ]
    return check_handler_names(names, doc)


def _parse_handlers(path):
    """handlers ファイル path を（実行せずに）読む。(構文木, 問題の文) を返す（どちらかは None）"""
    name = os.path.basename(path)
    try:
        with open(path, encoding="utf-8") as f:
            return ast.parse(f.read(), filename=path), None
    except SyntaxError as e:
        hint = errors.syntax_hint(e)
        return None, (
            f"{name} に文法エラーがあります（{e.lineno} 行目: {e.msg}）"
            + (f"。{hint}" if hint else "")
        )
    except (OSError, UnicodeDecodeError) as e:
        return None, f"{name} を読めません: {e}"


def _handler_names(tree):
    """handlers ファイルの構文木 tree の、on_ / build_ で始まる名前。ファイルに書いた関数と、
    別のファイルから import して並べた名前（from 〜 import on_〜）"""
    names = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            names.append(node.name)
        elif isinstance(node, ast.ImportFrom):
            names += [a.asname or a.name for a in node.names]
    return [n for n in names if n.startswith(("on_", "build_"))]


def check_handlers_file(path, doc):
    """handlers ファイル path を（実行せずに）読み、check_handlers と同じことを調べる。
    エディタで保存するときに使う。文法エラーならそのことを返す"""
    if not os.path.exists(path):
        return check_handler_names([], doc)  # 自由枠があれば、build_<id> が無いことを知らせる
    tree, problem = _parse_handlers(path)
    if problem:
        return [problem]
    return check_handler_names(_handler_names(tree), doc)


def emitted_names(path):
    """handlers ファイル path の中で ui.emit("名前", ...) と書いた名前（読めなければ空）"""
    if not os.path.exists(path):
        return []
    tree, _ = _parse_handlers(path)
    found = []
    for node in ast.walk(tree) if tree else ():
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "emit"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            found.append(node.args[0].value)
    return list(dict.fromkeys(found))


def check_parts(layout_path, doc, deep=True, _opening=()):
    """レイアウト layout_path（中身 doc）のパネルに埋め込むファイルの handlers を、実行せずに調べる:
    パーツの handlers の書き間違い（check_handlers_file と同じ）と、ui.emit("名前") を受ける
    on_<パネルのid>_<名前> が埋め込む側の handlers に無いこと。deep なら、中のパーツの中も調べる
    （deep=False は ui.emit だけを調べる。画面を開くときは、パーツごとに開いて調べるため）"""
    own = core.handlers_path(layout_path)
    tree, _ = _parse_handlers(own) if os.path.exists(own) else (None, None)
    names = set(_handler_names(tree)) if tree else set()
    opening = (*_opening, os.path.normpath(os.path.abspath(layout_path)))
    problems = []
    for wd in core.all_widgets(doc["panel"]):
        if not core.is_part(wd) or wd["type"] != "panel":
            continue
        try:
            target = core.part_path(layout_path, wd)
        except FileNotFoundError:
            continue  # パッケージが無い（core.validate が知らせる）
        if target in opening:
            continue  # 読み合い（core.validate が知らせる）
        try:
            part = core.load(target)
        except Exception:  # noqa: BLE001  読めないことは core.validate が知らせる
            continue
        found = []
        if deep:  # パーツの handlers の書き間違い
            found = check_handlers_file(core.handlers_path(target), part)
        for name in emitted_names(core.handlers_path(target)):
            fn = f"on_{wd['id']}_{name}"
            if fn not in names:
                found.append(
                    f'ui.emit("{name}") で知らせても、{os.path.basename(own)} に {fn} がありません'
                )
        if deep:
            found += check_parts(target, part, True, opening)
        problems += [f"{wd['file']}: {p}" for p in found]
    return problems


READ_FILE = object()  # layout_problems の handlers を省いたとき: ファイルを実行せずに読む


def layout_problems(layout_path, doc=None, handlers=READ_FILE, deep=True):
    """画面 layout_path（中身 doc。省くと読む）の問題を、文章のリストで返す（空なら問題なし）。
    レイアウトの問題（core.validate）・handlers の書き間違い・パーツの ui.emit を受ける関数が
    無いこと。画面を開くとき・エディタの「問題を調べる」・テストは、どれもこれで調べる
    （調べ方をそろえるため）。

    handlers: 読み込んだ handlers のモジュール（画面を開くとき。None は handlers の無い画面）。
      省くと、handlers のファイルを実行せずに読んで調べる
    deep: 埋め込むファイル（パーツ）の中と、その handlers まで調べる。画面を開くときは、
      パーツはパーツを開くときに調べるので False（パーツの ui.emit を受ける関数だけ調べる）"""
    if doc is None:
        doc = core.load(layout_path)
    problems = core.validate(doc, layout_path if deep else None)
    # 自由枠の "use" のモジュールを読めるか（画面と同じフォルダのモジュールも読めるように）
    make_importable(os.path.dirname(os.path.abspath(layout_path)))
    for wid, use in custom_use.uses(core.all_widgets(doc["panel"])).items():
        _, problem = custom_use.resolve(use)
        if problem:
            problems.append(f"自由枠 '{wid}' の \"use\": {problem}")
    if handlers is READ_FILE:
        problems += check_handlers_file(core.handlers_path(layout_path), doc)
    else:
        problems += check_handlers(handlers, doc)
    return problems + check_parts(layout_path, doc, deep=deep)


def check_handler_names(names, doc):
    """on_ / build_ で始まる関数名 names のうち、呼ばれないものと、
    自由枠なのに build_<id> が無いものを文章のリストで返す"""
    types = {wd["id"]: wd["type"] for wd in core.all_widgets(doc["panel"])}
    menu_ids = {e["id"] for e in menu.menu_items(doc) if isinstance(e.get("id"), str)}
    ids = list(types) + sorted(menu_ids - set(types))
    problems = menu.check_key_handlers(names, doc, set(ids))
    part_ids = [wd["id"] for wd in core.all_widgets(doc["panel"]) if core.is_part(wd)]
    used = custom_use.uses(core.all_widgets(doc["panel"]))  # "use" で作る自由枠 id → use
    for name in sorted(set(names)):
        if any(name.startswith(f"on_{pid}_") for pid in part_ids):
            continue  # パーツの ui.emit("名前") で呼ばれる on_<パネルのid>_<名前>
        use_problem = _custom_use_name_problem(name, used, ids)
        if use_problem is not None:
            if use_problem:
                problems.append(use_problem)
            continue
        if name.startswith(menu.HANDLER_PREFIX) and name[len("on_") :] not in ids:
            continue  # on_key_<キー>（check_key_handlers で調べた）
        if name.startswith("build_"):
            wid = name[len("build_") :]
            if wid in menu_ids and wid not in types:
                problems.append(
                    f"{name}: '{wid}' はメニューの項目なので呼ばれません（build_ は自由枠だけ）"
                )
            elif wid not in types:
                problems.append(
                    f"{name}: id '{wid}' の部品がレイアウトにありません"
                    + errors.did_you_mean(wid, ids)
                )
            elif types[wid] != "custom":
                kind = core.WIDGET_TYPES[types[wid]][0]
                problems.append(
                    f"{name}: '{wid}' は{kind}なので呼ばれません（build_ は自由枠だけ）"
                )
            continue
        wid, event = core.split_handler_name(name, ids)
        if wid in menu_ids and wid not in types:
            if event is not None:
                problems.append(
                    f"{name}: '{wid}' はメニューの項目なので呼ばれません（_{event} は無い）"
                )
            continue
        if wid is None:
            wid = name[len("on_") :]
            for ev in core.EXTRA_EVENTS:  # on_nmae_change なら id 'nmae' の打ち間違いとして知らせる
                if wid.endswith("_" + ev) and wid != "_" + ev:
                    wid = wid.removesuffix("_" + ev)
                    break
            problems.append(
                f"{name}: id '{wid}' の部品がレイアウトにありません" + errors.did_you_mean(wid, ids)
            )
        elif event is None and types[wid] not in core.EVENTS:
            kind = core.WIDGET_TYPES[types[wid]][0]
            problems.append(f"{name}: '{wid}' は{kind}なので、操作しても呼ばれません")
        elif event is not None and types[wid] not in core.EXTRA_EVENTS[event][0]:
            usable = "・".join(core.WIDGET_TYPES[t][0] for t in core.EXTRA_EVENTS[event][0])
            problems.append(
                f"{name}: '{wid}' は{core.WIDGET_TYPES[types[wid]][0]}なので呼ばれません"
                f"（_{event} は {usable} だけ）"
            )
    for wid, t in types.items():
        if t == "custom" and wid not in used and f"build_{wid}" not in names:
            problems.append(f"自由枠 '{wid}' の中身を作る build_{wid}(ui, frame) がありません")
    return problems


def _custom_use_name_problem(name, used, ids):
    """関数名 name が、"use" で作る自由枠（used: id → use）の build_<id> か on_<id>_<名前> なら、
    その問題の文（問題が無ければ ""）。そうでなければ None（ほかの決まりで調べる）"""
    if name[len("on_") :] in ids:
        return None  # 部品の id そのもの（on_<id>）
    wid, _ = core.split_handler_name(name, ids)
    if wid is not None and wid not in used:
        return None  # ほかの部品の on_<id>_change など（id 'player_btn' の on_player_btn_change）
    for wid, use in used.items():
        if name == f"build_{wid}":
            return f"{name}: 自由枠 '{wid}' は \"use\" の {use} で作るので、呼ばれません"
        if not name.startswith(f"on_{wid}_"):
            continue
        fn, _ = custom_use.resolve(use)
        if fn is None:
            return ""  # 読めない（そのことは別に知らせる）ので、知らせの名前は調べない
        events = custom_use.events_of(fn)
        ev = name[len(f"on_{wid}_") :]
        if ev in events:
            return ""
        known = "・".join(events) or "無し"
        return f"{name}: 自由枠 '{wid}' の {use} は {ev} を知らせません（知らせるのは {known}）"
    return None


def set_dpi_aware():
    """Windows: 大きさは自分で DPI に合わせるので、OS による引き伸ばし（文字がぼやける）を止める。
    tk.Tk() を作る前に呼ぶ。Windows 以外では何もしない"""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # Windows 8.1 以降
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def cell_size(win, doc, scale=None):
    """この画面で使う 1 マスの大きさ(px)。
    scale（倍率）を決め打ちしなければ、環境変数 HOUGAN_SCALE、それも無ければ画面の DPI から決める。
    DPI から決めたときは、画面からはみ出さないように抑える"""
    if scale is None:
        try:
            scale = core.parse_scale(os.environ.get(core.SCALE_ENV))
        except ValueError:
            print(
                f"警告: {core.SCALE_ENV}={os.environ[core.SCALE_ENV]!r} は倍率として読めないので、"
                "画面の DPI から決めます",
                file=sys.stderr,
            )
    if scale is not None:
        return core.scaled_cell(doc["cell"], scale)
    fit = core.fit_cell(doc["panel"], win.winfo_screenwidth(), win.winfo_screenheight())
    return core.scaled_cell(doc["cell"], core.auto_scale(win.winfo_fpixels("1i")), fit)


def open_parts(ui):
    """組み立てた画面 ui の、埋め込むパネルのパーツを作る（組み立てたあと・startup の前に呼ぶ）"""
    pending, ui._parts_pending = ui._parts_pending, []
    for pid, container, path, data in pending:
        try:
            # パネルに書いた data を、パーツの ui.data に渡す（パーツごとに別の写し）
            data = copy.deepcopy(data) if isinstance(data, dict) else None
            open_window(path, master=container, frame=True, owner=ui, part_id=pid, data=data)
        except Exception as e:
            errors.report_error(ui.root, f"パネル '{pid}' に埋め込むレイアウト", e)


def open_window(
    layout_path,
    *,
    handlers_path=None,
    parent=None,
    data=None,
    master=None,
    frame=False,
    scale=None,
    owner=None,
    part_id=None,
):
    """画面を開いて、その UI を返す。
      parent あり: parent の画面から開く画面（tk.Toplevel）
      master あり: 既存の tkinter アプリの master に、frame=True なら埋め込む（tk.Frame）、
                   frame=False なら別ウィンドウ（tk.Toplevel）で開く
      どちらも無し: メイン画面（tk.Tk）
      owner あり: owner の画面のパネル part_id に埋め込むパーツ（master の中の tk.Frame）
    scale: 1 マスの大きさにかける倍率。None なら自動（cell_size を参照）。
           parent から開く画面・owner に埋め込むパーツは、省略すると同じ指定になる。
    レイアウトが読めなければ例外（画面は作らない）。"""
    doc = core.load(layout_path)
    if scale is None and (parent or owner) is not None:
        scale = (parent or owner)._scale

    if owner is not None:
        win = tk.Frame(master)  # パーツ: パネルの中に埋め込む
        win.place(x=0, y=0, relwidth=1, relheight=1)
        parent = owner
    elif parent is not None:
        win = tk.Toplevel(parent.root)
    elif master is not None:
        # 既存のアプリのエラーの知らせ方（report_callback_exception）には手を付けない
        win = tk.Frame(master) if frame else tk.Toplevel(master)
    else:
        set_dpi_aware()
        win = tk.Tk()
        # 拾いきれなかった画面処理のエラーも、ダイアログで知らせる（すべての画面に効く）
        win.report_callback_exception = lambda typ, exc, tb: errors.report_error(
            win, "画面の処理", exc
        )
    try:
        handlers = load_handlers(layout_path, handlers_path)
    except Exception as e:
        errors.report_error(win, "handlers ファイルの読み込み", e)
        handlers = None  # 動作なしで画面だけ出す

    cell, p = cell_size(win, doc, scale), doc["panel"]
    if owner is not None:
        cell = owner._cell  # パーツは、埋め込む側の画面と同じマスの大きさで並べる
    W, H = p["cols"] * cell, p["rows"] * cell
    if isinstance(win, tk.Frame):
        win.configure(width=W, height=H)  # 置く場所（pack / grid / place）は呼んだ側が決める
    else:
        win.title(doc["title"])
        win.geometry(f"{W}x{H}")
        # 伸びる列・行がある向きだけ広げられる。設計した大きさより小さくはしない
        grow_x, grow_y = core.can_grow(p)
        win.resizable(grow_x, grow_y)
        if grow_x or grow_y:
            win.minsize(W, H)
    ui = UI(win, layout_path=layout_path, data=data, parent=parent)
    ui._handlers = handlers
    if owner is not None:
        ui.part_id = part_id
        owner._parts[part_id] = ui
    ui._scale = scale  # この画面から開く画面にも同じ倍率の指定を引き継ぐ
    ui._cell = cell  # 画面の 1 マスの px（埋め込むパーツも、この大きさで並べる）
    ui.scale = cell / doc["cell"]
    asked = doc.get("confirm_close")  # 閉じるときの確認（true か、確認の文）。startup で変えられる
    if isinstance(asked, str) and asked.strip():
        ui.confirm_close(message=asked)
    elif asked is True:
        ui.confirm_close()
    if parent is not None:
        parent.children.append(ui)
    frame = tk.Frame(win, width=W, height=H)
    frame.place(x=0, y=0, relwidth=1, relheight=1)
    # 画面に書いた見え方を、中の部品に引き継ぐ（パーツは、埋め込む側のパネルの見え方に重ねる）
    frame.hougan_look = look.inherit(inherited(win), doc)
    paint(frame, look.pick(frame.hougan_look, ("bg",)))
    build_panel(frame, p, cell, ui, handlers)
    if not isinstance(win, tk.Frame):  # 埋め込んだ画面には、メニューバーもショートカットキーも無い
        menu.build_menubar(win, doc, ui, handlers)
    else:  # 右クリックメニューは出せる（項目のキーは無い）
        menu.build_popups(win, doc, ui, handlers, keys=False)
    checks.setup(ui, doc)  # 入力チェックの決まりを付ける
    tips.setup(ui, doc)  # ツールチップ（説明と、入力チェックの理由）
    ui._run_builders()  # 自由枠の中身を作る
    open_parts(ui)  # パーツの startup は、この画面の startup より先に呼ばれる
    if owner is not None:  # パーツのキー: カーソルがパーツの中にあるときだけ、先に呼ぶ
        menu.bind_part_keys(win, ui, handlers)
    if not isinstance(win, tk.Frame):  # ショートカットキーを、入力欄のもともとの動きより先に
        menu.guard_inputs(win)

    # レイアウトの問題と、handlers の書き間違い（on_<id> の id が無い）を知らせる
    problems = layout_problems(layout_path, doc, handlers, deep=False)
    for msg in problems:
        print("警告:", msg, file=sys.stderr)
    if problems:
        messagebox.showwarning(
            "警告",
            "次の問題が見つかりました（画面はそのまま動かします）:\n\n" + "\n".join(problems),
            parent=win,
        )

    startup = getattr(handlers, "startup", None) if handlers else None
    ui.shutdown = getattr(handlers, "shutdown", None) if handlers else None
    if not isinstance(win, tk.Frame):
        win.protocol("WM_DELETE_WINDOW", ui.close)
    if startup:
        try:
            startup(ui)
        except Exception as e:
            errors.report_error(win, "startup", e)
    return ui
