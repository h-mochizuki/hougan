"""自由枠の "use"（中身を作る関数を、レイアウトに書く）。tkinter 不要。

自由枠に "use": "モジュール:関数" と書くと、handlers に build_<id> を書かなくても、その関数
(ui, frame, options) で中身を作る。"options": {...} は、その関数に渡す値。
関数に events = {"名前": "知らせるタイミング"} を付けておくと、作ったものが
ui.notify(id, "名前", ...) で知らせる on_<id>_<名前> を、「問題を調べる」とひな形が知る。

hougan を使うアプリ（動画プレーヤーなど）が、自分の部品をこれで出す（docs/design-extensions.md）。
モジュールは、重いライブラリを import の時点で読まない（作る関数の中で読む）決まりにする
（エディタや「問題を調べる」が、events を読むために import するため）。
"""

import importlib
import re

USE = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*:[A-Za-z_]\w*")
EVENT_NAME = re.compile(r"[a-z][a-z0-9]*")


def layout_problems(wd):
    """部品 wd の "use" / "options" の書き方の問題（import はしない。core.validate が使う）"""
    wid = wd.get("id", "?")
    if "use" not in wd and "options" not in wd:
        return []
    if wd.get("type") != "custom":
        return [f'\'{wid}\': "use" と "options" は、自由枠だけに書けます']
    use = wd.get("use")
    if use is None:
        return [f'\'{wid}\': "options" は "use" の関数に渡す値です（"use" がありません）']
    if not isinstance(use, str) or not USE.fullmatch(use):
        return [
            f'\'{wid}\': "use" は "モジュール:関数" の形で書きます（例: "mylib.widgets:Player"）'
        ]
    if "options" in wd and not isinstance(wd["options"], dict):
        return [f'\'{wid}\': "options" は {{"名前": 値, ...}} の形で書きます']
    return []


def resolve(use):
    """ "モジュール:関数" の関数を読む。(関数, None) か (None, 問題の文) を返す"""
    module_name, _, attr = use.partition(":")
    try:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError:
            # フォルダの中のファイルの一覧は覚えてあるので、後から置いたモジュールは見つからない。
            # 覚えを捨てて、1 回だけ読み直す（エディタを開いたまま、モジュールを書いたときなど）
            importlib.invalidate_caches()
            module = importlib.import_module(module_name)
    except ModuleNotFoundError as e:
        if e.name and module_name.startswith(e.name):
            return None, f"モジュール {module_name} が見つかりません（入れてありますか？）"
        return None, f"モジュール {module_name} を読めません: {e}"
    except Exception as e:  # noqa: BLE001  モジュールの中のエラー
        return None, f"モジュール {module_name} を読めません: {type(e).__name__}: {e}"
    fn = getattr(module, attr, None)
    if not callable(fn):
        return None, f"モジュール {module_name} に {attr} がありません"
    return fn, None


def events_of(fn):
    """作る関数 fn が知らせる名前 → タイミング（fn.events。無ければ空）"""
    events = getattr(fn, "events", None) or {}
    if not isinstance(events, dict):
        return {}
    return {k: v for k, v in events.items() if isinstance(k, str) and EVENT_NAME.fullmatch(k)}


def uses(doc_widgets):
    """部品のリストのうち、"use" を書いた自由枠の id → use"""
    return {
        wd["id"]: wd["use"]
        for wd in doc_widgets
        if wd.get("type") == "custom"
        and isinstance(wd.get("use"), str)
        and USE.fullmatch(wd["use"])
    }
