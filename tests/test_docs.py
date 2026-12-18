"""ドキュメントとサンプルがずれていないかのテスト。

- Markdown のリンク・見出しへのリンク・画像（<img>）の先があるか
- チュートリアルのコードと部品の表が、完成形（examples/tutorial/todo・notes、
  examples/screens/ledger）と同じか
- サンプルの一覧（examples/README.md・README.md）・画面の画像・撮影スクリプトに、
  サンプルの漏れや余りが無いか
"""

import ast
import importlib.util
import re
import unicodedata
from pathlib import Path

import pytest

from hougan import core, samples

ROOT = Path(__file__).resolve().parent.parent
DOCS = sorted([*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), ROOT / "examples" / "README.md"])
# チュートリアルと、その完成形のフォルダと画面の名前（チュートリアルで作る順。表もこの順に並ぶ）
TUTORIALS = [
    (ROOT / "docs" / "tutorial.md", ROOT / "examples" / "tutorial" / "todo", ["todo"]),
    (ROOT / "docs" / "tutorial-notes.md", ROOT / "examples" / "tutorial" / "notes", ["notes"]),
    (
        ROOT / "docs" / "tutorial-parts.md",
        ROOT / "examples" / "screens" / "ledger",
        ["ledger", "tally"],
    ),
]
TUTORIAL_IDS = [folder.name for _, folder, _ in TUTORIALS]


def without_code(text):
    return re.sub(r"```.*?```", "", text, flags=re.S)


# ---------------------------------------------------------------- リンク
def slug(heading):
    """GitHub の見出しのアンカー（小文字にし、空白は -、記号は消す）"""
    out = []
    for ch in heading.strip().lower():
        if ch == " ":
            out.append("-")
        elif ch in "-_" or unicodedata.category(ch)[0] in "LMN":
            out.append(ch)
    return "".join(out)


def anchors(path):
    found, seen = set(), {}
    for line in without_code(path.read_text(encoding="utf-8")).splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            s = slug(m.group(1).replace("`", ""))
            n = seen.get(s, 0)
            seen[s] = n + 1
            found.add(s if n == 0 else f"{s}-{n}")
    return found


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links_and_images_exist(doc):
    text = without_code(doc.read_text(encoding="utf-8"))
    targets = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'<img src="([^"]+)"', text)
    bad = []
    for target in targets:
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        path, _, anchor = target.partition("#")
        full = (doc.parent / path).resolve() if path else doc
        if not full.exists():
            bad.append(f"ファイルが無い: {target}")
        elif anchor and full.suffix == ".md" and anchor not in anchors(full):
            bad.append(f"見出しが無い: {target}")
    assert bad == []


# ---------------------------------------------------------------- チュートリアル
def python_blocks(text):
    return "\n".join(re.findall(r"```python\n(.*?)```", text, re.S))


@pytest.mark.parametrize(("tutorial", "folder", "stems"), TUTORIALS, ids=TUTORIAL_IDS)
def test_tutorial_code_matches_the_finished_example(tutorial, folder, stems):
    """完成形の関数が、どれもチュートリアルのどこかに同じ形で出てくる
    （save() の行だけは、保存の手順で足すので無くてもよい）"""
    blocks = python_blocks(tutorial.read_text(encoding="utf-8"))
    missing = []
    for stem in stems:
        src = (folder / f"{stem}_handlers.py").read_text(encoding="utf-8")
        for node in ast.parse(src).body:
            if isinstance(node, ast.FunctionDef):
                code = ast.get_source_segment(src, node)
                plain = "\n".join(line for line in code.splitlines() if line.strip() != "save()")
                if code not in blocks and plain not in blocks:
                    missing.append(f"{stem}.{node.name}")
    assert missing == []


@pytest.mark.parametrize(("tutorial", "folder", "stems"), TUTORIALS, ids=TUTORIAL_IDS)
def test_tutorial_widget_table_matches_the_finished_layout(tutorial, folder, stems):
    text = tutorial.read_text(encoding="utf-8")
    rows = re.findall(
        r"^\| (.+?) \| `(\w+)` \| (.+?) \| (\d+), (\d+) \| (\d+) × (\d+) \|$", text, re.M
    )
    expected = []
    for stem in stems:
        doc = core.load(folder / f"{stem}.json")
        expected += [
            (core.WIDGET_TYPES[w["type"]][0], w["id"], w.get("text") or "（空）",
             *(str(w[k]) for k in ("x", "y", "w", "h")))
            for w in doc["panel"]["widgets"]
        ]  # fmt: skip
        panel = doc["panel"]
        assert f"「横マス」に `{panel['cols']}`、「縦マス」に `{panel['rows']}`" in text
        assert f"`{doc['title']}`" in text
    assert rows == expected


# ---------------------------------------------------------------- サンプルの一覧と画像
NAMES = {name for _, name, _ in samples.list_examples()}
FOLDERS = {f"{cat}/{name}/" for cat, name, _ in samples.list_examples()}


def test_examples_readme_lists_every_sample_with_its_image():
    text = (ROOT / "examples" / "README.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| \[(\w+)\]\(([\w/]+)\)(.*?) \|", text, re.M)
    assert {link for _, link, _ in rows} == FOLDERS
    for name, link, rest in rows:
        assert link.rstrip("/").endswith("/" + name)
        assert f'src="../docs/images/examples/{name}.png"' in rest, name


def test_every_sample_has_a_screenshot_and_no_extra():
    images = {p.stem for p in (ROOT / "docs" / "images" / "examples").glob("*.png")}
    assert images == NAMES


def test_screenshot_tool_knows_every_sample():
    tree = ast.parse((ROOT / "tools" / "screenshots.py").read_text(encoding="utf-8"))
    [table] = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign) and [t.id for t in node.targets] == ["EXAMPLES"]
    ]
    assert {k.value for k in table.keys} == NAMES


# --- 画面の画像と、今のサンプルのずれ ----------------------------------------------------
def image_sources():
    spec = importlib.util.spec_from_file_location("image_sources", ROOT / "tools/image_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_image_has_a_record():
    src = image_sources()
    images = {
        p.relative_to(ROOT / "docs" / "images").with_suffix("").as_posix()
        for p in (ROOT / "docs" / "images").rglob("*.png")
    }
    assert images == {image for image, _ in src.SHOTS.values()}  # 撮る名前の一覧と、画像がそろう
    assert set(src.load()) == images  # どの画像にも記録がある
    assert set(src.SHOTS) == NAMES | {"editor"}


@pytest.mark.parametrize("name", sorted(NAMES | {"editor"}))
def test_images_are_taken_from_the_current_examples(name):
    """サンプルを変えたのに、画面の画像を撮り直していない（画像が古いかもしれない）"""
    src = image_sources()
    image, example = src.SHOTS[name]
    recorded = src.load().get(image, {})
    assert recorded.get("fingerprint") == src.fingerprint(example), (
        f"docs/images/{image}.png を撮ったあとに、サンプル {example} が変わっています。\n"
        "画面の見た目が変わるなら撮り直してください（docs/development.md の「画面の画像」）:\n"
        f'  xvfb-run -a -s "-screen 0 1600x1200x24 -dpi 96" '
        f"uv run --with pillow python tools/screenshots.py {name}\n"
        "見た目が変わらないなら、記録だけ直してください:\n"
        f"  uv run python tools/image_sources.py {name}"
    )


def test_fingerprint_ignores_comments_and_formatting(tmp_path, monkeypatch):
    src = image_sources()
    folder = tmp_path / "apps" / "demo"
    folder.mkdir(parents=True)
    monkeypatch.setattr(src.samples, "find_example", lambda name: ("apps/demo", folder))
    layout, handlers = folder / "demo.json", folder / "demo_handlers.py"

    layout.write_text('{"title": "a", "cell": 32}', encoding="utf-8")
    handlers.write_text('"""説明"""\n\ndef on_ok(ui):\n    ui.set("x", 1)\n', encoding="utf-8")
    (folder / "todo_data.json").write_text("[]", encoding="utf-8")  # 動かすとできるデータ
    first = src.fingerprint("demo")

    layout.write_text('{\n  "cell": 32,\n  "title": "a"\n}\n', encoding="utf-8")  # 書式と並び
    handlers.write_text(
        '"""別の説明"""\n\n\ndef on_ok(ui):  # コメント\n    """押した"""\n    ui.set( "x", 1 )\n',
        encoding="utf-8",
    )
    (folder / "todo_data.json").write_text('["買い物"]', encoding="utf-8")
    assert src.fingerprint("demo") == first

    handlers.write_text('def on_ok(ui):\n    ui.set("x", 2)\n', encoding="utf-8")  # 処理
    assert src.fingerprint("demo") != first
    handlers.write_text('def on_ok(ui):\n    ui.set("x", 1)\n', encoding="utf-8")
    assert src.fingerprint("demo") == first
    layout.write_text('{"title": "b", "cell": 32}', encoding="utf-8")  # レイアウト
    assert src.fingerprint("demo") != first
    layout.write_text('{"title": "a", "cell": 32}', encoding="utf-8")
    (folder / "images").mkdir()
    (folder / "images" / "a.png").write_bytes(b"png")  # 画像などのファイル
    second = src.fingerprint("demo")
    assert second != first
    (folder / "words.txt").write_bytes(b"a\nb\n")
    third = src.fingerprint("demo")
    (folder / "words.txt").write_bytes(b"a\r\nb\r\n")  # Windows の改行でも同じ
    assert src.fingerprint("demo") == third != second


@pytest.mark.parametrize(
    ("doc", "pattern"),
    [
        ("README.md", r"^\| `examples/(\w+)/` \|"),
        ("examples/README.md", r"^\| \[(\w+)\]\(#"),
    ],
)
def test_category_tables_match_folders(doc, pattern):
    text = (ROOT / doc).read_text(encoding="utf-8")
    folders = {
        p.name for p in (ROOT / "examples").iterdir() if p.is_dir() and p.name != "__pycache__"
    }
    assert re.findall(pattern, text, re.M) == list(samples.CATEGORIES)
    assert folders == set(samples.CATEGORIES)


@pytest.mark.parametrize(
    "handlers",
    sorted((ROOT / "examples").glob("*/*/*_handlers.py")),
    ids=lambda p: p.relative_to(ROOT / "examples").as_posix(),
)
def test_handlers_docstring_names_its_own_layout(handlers):
    """サンプルの handlers の先頭の説明「xxx.json 用の動作」が、自分の画面のファイル名を指している
    （名前を変えたときに、説明だけ古いまま残らないように）"""
    doc = ast.get_docstring(ast.parse(handlers.read_text(encoding="utf-8"))) or ""
    stem = handlers.name.removesuffix("_handlers.py")
    assert doc.startswith(f"{stem}.json 用の動作")
