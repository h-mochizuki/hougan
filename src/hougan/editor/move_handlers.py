"""パネルの中身を別のファイル（パーツ）に分けるとき、中の部品の動作（on_<id>・build_<id>）を
handlers ファイルから、パーツの handlers ファイルへ移す（tkinter 不要）。

ソースは文字のまま切り貼りする（関数の前のコメントも一緒に移す）。移した関数が使う import は
写し、元のファイルにしか無い関数・変数を使っていれば、そのことを知らせる（移さない）。
"""

import ast
import builtins
import re

from hougan import core


def plan(src, ids, all_ids):
    """handlers のソース src から、部品 ids（パーツへ移る部品）の関数を移す計画。
    all_ids は、移す前のこの画面のすべての id（on_a_change を id で見分けるため）。
    移すものが無ければ None。あれば次の辞書:
      funcs: 移す関数名、kept: 移したあとの元のソース、moved: 移す関数のソース（つなげたもの）、
      imports: 移す関数が使う import の文（ソースのまま）、
      missing: 移す関数が使う、元のファイルにしか無い名前（関数・変数）、
      left: 元のファイルに残る所から、まだ呼んでいる移す関数の名前
    文法エラーなら SyntaxError のまま"""
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    ids = set(ids)
    moving = [node for node in tree.body if _is_handler_of(node, ids, set(all_ids) | ids)]
    if not moving:
        return None
    names = {node.name for node in moving}
    spans = [_span(node, lines) for node in moving]
    moved = "\n\n".join("".join(lines[a:b]).rstrip("\n") + "\n" for a, b in spans)
    removed = set()
    for a, b in spans:
        removed.update(range(a, b))
    kept = _tidy("".join(line for i, line in enumerate(lines) if i not in removed))

    used = set()
    for node in moving:
        used |= _used_names(node)
    imports, defined = [], set()
    for node in tree.body:
        if isinstance(node, ast.Import | ast.ImportFrom):
            bound = {(a.asname or a.name).split(".")[0] for a in node.names}
            if bound & used:
                imports.append(ast.get_source_segment(src, node))
        elif node not in moving:
            defined |= _defined_names(node)
    missing = sorted((used & defined) - names - set(dir(builtins)))

    left = set()
    for node in tree.body:
        if node not in moving:
            left |= _used_names(node) & names
    return {
        "funcs": [node.name for node in moving],
        "kept": kept,
        "moved": moved,
        "imports": imports,
        "missing": missing,
        "left": sorted(left),
    }


def part_source(old, plan_, part_name, from_name):
    """パーツの handlers ファイルの、移したあとのソース。old は今のソース（無ければ None）"""
    if old is None or not old.strip():
        head = f'"""{part_name} の動作（{from_name} から移した）"""\n\n'
        if plan_["imports"]:
            head += "\n".join(plan_["imports"]) + "\n\n"
        return head + "\n" + plan_["moved"]
    body = old.rstrip("\n") + "\n"
    new_imports = [i for i in plan_["imports"] if i not in old]
    if new_imports:  # 足りない import は、先頭の説明の後ろではなく、末尾の前にまとめて足す
        body += "\n" + "\n".join(new_imports) + "\n"
    return body + "\n\n" + plan_["moved"]


def _is_handler_of(node, ids, all_ids):
    if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return False
    if node.name.startswith("build_"):
        return node.name[len("build_") :] in ids
    wid, _ = core.split_handler_name(node.name, all_ids)
    return wid in ids


def _span(node, lines):
    """関数 node が書いてある行の範囲 [始め, 終わり)（飾り・すぐ前のコメントの行も含む）"""
    start = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 1
    while start > 0 and lines[start - 1].lstrip().startswith("#"):
        start -= 1
    return start, node.end_lineno


def _tidy(src):
    """関数を抜いたあとの、3 行以上続く空行を 2 行にする"""
    return re.sub(r"\n{4,}", "\n\n\n", src).rstrip("\n") + "\n"


def _used_names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _defined_names(node):
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return {node.name}
    targets = []
    if isinstance(node, ast.Assign):
        targets = node.targets
    elif isinstance(node, ast.AnnAssign | ast.AugAssign):
        targets = [node.target]
    return {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)}
