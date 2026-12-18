"""画面の画像（docs/images/）を、どのサンプルの、どの中身から撮ったかを記録する。

tools/screenshots.py が撮るたびに、そのサンプルの指紋を docs/images/sources.json に書く。
tests/test_docs.py が今のサンプルの指紋と比べ、サンプルを変えたのに撮り直していなければ知らせる。

指紋は、サンプルのフォルダの中身から作る。見た目に関係しない変更では変わらないように、
- レイアウトなどの JSON は、読み込んでから並びと書式をそろえる
- handlers（.py）は、コメント・docstring・書式を除いた構文（ast）にする
- 画像などのそのほかのファイルは、中身そのまま
（handlers の処理を変えると、見た目が変わらなくても指紋は変わる）

画面の見た目が変わらない変更のときは、撮り直さずに記録だけ直せる（Xvfb も Pillow も要らない）:

    uv run python tools/image_sources.py [名前 ...]

名前（todo・calc・editor など。tools/screenshots.py と同じ）を並べると、それだけ。省くと全部。
"""

import ast
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from hougan import samples  # noqa: E402

RECORD = ROOT / "docs" / "images" / "sources.json"
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {"todo_data.json", "notes_data.json"}  # 動かすとできるデータ（サンプルの一部ではない）

# 撮る名前 → (画像のパス（docs/images/ から。.png を除く）, 撮るサンプル)
SHOTS = {
    "todo": ("examples/todo", "todo"),
    "notes": ("examples/notes", "notes"),
    "calc": ("examples/calc", "calc"),
    "stopwatch": ("examples/stopwatch", "stopwatch"),
    "memo": ("examples/memo", "memo"),
    "layout": ("examples/layout", "layout"),
    "files": ("examples/files", "files"),
    "inputs": ("examples/inputs", "inputs"),
    "image": ("examples/image", "image"),
    "custom": ("examples/custom", "custom"),
    "paint": ("examples/paint", "paint"),
    "shapes": ("examples/shapes", "shapes"),
    "windows": ("examples/windows", "windows"),
    "resize": ("examples/resize", "resize"),
    "ledger": ("examples/ledger", "ledger"),
    "editor": ("tutorial/editor", "todo"),  # チュートリアル: エディタで ToDo 帳を開いたところ
}


def _code(text):
    """handlers のソースから、コメント・docstring・書式を除いた構文"""
    tree = ast.parse(text)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr):
            value = body[0].value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return ast.unparse(tree)  # ast.dump は Python の版で形が変わるので、ソースの形に戻す


def _content(path):
    if path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")
    if path.suffix == ".py":
        return _code(path.read_text(encoding="utf-8")).encode("utf-8")
    data = path.read_bytes()
    if b"\0" not in data:  # 文字のファイル: 改行をそろえる（Windows では CRLF のことがある）
        data = data.replace(b"\r\n", b"\n")
    return data


def fingerprint(example):
    """サンプル example（"todo" や "apps/calc"）の中身の指紋"""
    _, folder = samples.find_example(example)
    h = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder)
        if not path.is_file() or SKIP_DIRS & set(rel.parts) or path.name in SKIP_FILES:
            continue
        if path.suffix == ".pyc":
            continue
        h.update(rel.as_posix().encode("utf-8") + b"\0")
        h.update(hashlib.sha256(_content(path)).digest())
    return h.hexdigest()[:16]


def load():
    """記録 {画像のパス: {"example": サンプル, "fingerprint": 指紋}}。無ければ {}"""
    if not RECORD.exists():
        return {}
    return json.loads(RECORD.read_text(encoding="utf-8"))


def record(name):
    """撮る名前 name の画像を、今のサンプルから撮ったと記録する"""
    image, example = SHOTS[name]
    data = load()
    data[image] = {"example": example, "fingerprint": fingerprint(example)}
    text = json.dumps(dict(sorted(data.items())), ensure_ascii=False, indent=2) + "\n"
    RECORD.write_text(text, encoding="utf-8")
    return image


def main(names):
    for name in names or SHOTS:
        if name not in SHOTS:
            sys.exit(f"知らない名前です: {name}（{'・'.join(SHOTS)}）")
        print(f"docs/images/{record(name)}.png の記録を直しました")


if __name__ == "__main__":
    main(sys.argv[1:])
