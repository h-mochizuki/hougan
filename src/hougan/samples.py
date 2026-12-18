"""サンプル（examples）を探す・一覧にする・コピーする、と hougan new のひな形作り。

サンプルは、wheel では hougan/examples/ に入っている（pyproject.toml の [tool.hatch.build]）。
リポジトリから動かしているときは、リポジトリの examples/ を使う。
どちらも <分類>/<名前>/<名前>.json（画面）と <名前>_handlers.py（動作）の組。
"""

import os
import shutil
from pathlib import Path

from hougan import core

# 分類の並びと説明（examples/README.md と同じ）。ここに無い分類は後ろに並べる
CATEGORIES = {
    "tutorial": "チュートリアル（docs/tutorial.md）で作る ToDo 帳の完成形",
    "apps": "小さなアプリ",
    "widgets": "部品の使い方",
    "canvas": "キャンバス",
    "screens": "画面の作り（別の画面・重い処理・広げられる画面・パーツ）",
}

# コピーしないもの（動かしたときにできるファイル）
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "todo_data.json")


class SampleError(Exception):
    """サンプルが見つからない、コピー先がもうある、など。メッセージはそのまま利用者に見せる"""


def examples_dir():
    """サンプルの置き場所（wheel の中の hougan/examples か、リポジトリの examples）"""
    here = Path(__file__).resolve().parent
    for folder in (here / "examples", here.parent.parent / "examples"):
        if folder.is_dir():
            return folder
    raise SampleError("サンプルが見つかりません（hougan を入れ直してみてください）")


def list_examples():
    """サンプルを [(分類, 名前, タイトル), ...] で返す。
    分類は CATEGORIES の順、その中は名前の順"""
    base = examples_dir()
    found = []
    for main in base.glob("*/*/*.json"):
        folder = main.parent
        if main.stem != folder.name:
            continue  # 別の画面（settings.json など）は数えない
        title = core.load(main).get("title", "")
        found.append((folder.parent.name, folder.name, title))
    order = list(CATEGORIES)

    def key(item):
        cat = item[0]
        return (order.index(cat) if cat in order else len(order), cat, item[1])

    return sorted(found, key=key)


def find_example(name):
    """名前（「apps/calc」か「calc」）から、(分類/名前, フォルダ) を返す。
    見つからないか、いくつもあれば SampleError"""
    name = name.strip().strip("/").replace("\\", "/")
    names = [f"{cat}/{n}" for cat, n, _ in list_examples()]
    if name in names:
        hits = [name]
    else:
        hits = [full for full in names if full.split("/")[1] == name]
    if len(hits) != 1:
        message = f"サンプル「{name}」は見つかりません" if not hits else f"「{name}」は複数あります"
        raise SampleError(f"{message}。hougan examples で一覧を出せます")
    return hits[0], examples_dir() / hits[0]


def format_list():
    """hougan examples で出す一覧の文字"""
    lines = [
        "サンプルの一覧（hougan examples run <名前> で動かす。",
        "hougan examples copy <フォルダ> で手元にコピーし、hougan edit で中を見られる）",
    ]
    width = max(len(n) for _, n, _ in list_examples())
    current = None
    for cat, name, title in list_examples():
        if cat != current:
            current = cat
            lines += ["", f"{cat}: {CATEGORIES.get(cat, '')}".rstrip(": ")]
        lines.append(f"  {name.ljust(width)}  {title}")
    return "\n".join(lines)


def copy_examples(dest, names=()):
    """サンプルを dest/<分類>/<名前>/ にコピーし、コピーしたフォルダのリストを返す。
    names が空なら全部（examples/README.md も）。コピー先がもうあれば、何もコピーせず SampleError"""
    dest = Path(dest)
    if names:
        pairs = [find_example(n) for n in names]
    else:
        pairs = [(f"{c}/{n}", examples_dir() / c / n) for c, n, _ in list_examples()]
    pairs = list(dict(pairs).items())  # 同じ名前を 2 回書かれても 1 回だけ
    exists = [str(dest / rel) for rel, _ in pairs if (dest / rel).exists()]
    if exists:
        raise SampleError("コピー先がもうあります（上書きはしません）: " + "、".join(exists))
    copied = []
    for rel, src in pairs:
        shutil.copytree(src, dest / rel, ignore=IGNORE)
        copied.append(dest / rel)
    readme = examples_dir() / "README.md"
    if not names and readme.exists() and not (dest / "README.md").exists():
        shutil.copy(readme, dest / "README.md")
    return copied


def new_project(folder, source=None):
    """folder を作り、<フォルダ名>.json と <フォルダ名>_handlers.py を置いて、画面のパスを返す。
    source（"apps/calc" など）を渡すとそのサンプルを元にし、ファイル名をフォルダ名に変える。
    folder が空でないフォルダかファイルなら、何もせず SampleError"""
    folder = Path(folder)
    stem = folder.resolve().name
    if not stem or stem.startswith("."):
        raise SampleError(f"フォルダの名前が使えません: {folder}")
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise SampleError(
            f"{folder} がもうあります（空のフォルダか、まだ無いフォルダを指定してください）"
        )
    layout = folder / f"{stem}.json"
    handlers = folder / f"{stem}_handlers.py"
    if source is None:
        folder.mkdir(parents=True, exist_ok=True)
        core.save(str(layout), core.new_doc(title=stem))
        handlers.write_text(core.handlers_header(stem), encoding="utf-8")
        return layout
    _, src = find_example(source)
    old = src.name
    shutil.copytree(src, folder, ignore=IGNORE, dirs_exist_ok=True)
    if old != stem:
        os.replace(folder / f"{old}.json", layout)
        old_handlers = folder / f"{old}_handlers.py"
        if old_handlers.exists():
            text = old_handlers.read_text(encoding="utf-8")
            # 先頭の説明「calc.json 用の動作」を新しい名前にする
            text = text.replace(f"{old}.json 用の動作", f"{stem}.json 用の動作", 1)
            handlers.write_text(text, encoding="utf-8")
            old_handlers.unlink()
    return layout
