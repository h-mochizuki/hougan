"""サンプルの一覧・コピー（hougan examples）と、新しい画面のひな形（hougan new）のテスト。
画面は開かない（hougan examples run は runner.run を差し替えて確かめる）。"""

import os
from pathlib import Path

import pytest

from hougan import cli, core, runner, samples, screen

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_examples_dir_is_the_repository_examples():
    assert samples.examples_dir() == EXAMPLES


def test_list_examples_has_every_sample_in_category_order():
    found = samples.list_examples()
    assert [f"{c}/{n}" for c, n, _ in found] == sorted(
        (p.parent.relative_to(EXAMPLES).as_posix() for p in EXAMPLES.glob("*/*/*.json")
         if p.stem == p.parent.name),
        key=lambda rel: (list(samples.CATEGORIES).index(rel.split("/")[0]), rel),
    )  # fmt: skip
    assert ("apps", "calc", "電卓") in found
    assert {c for c, _, _ in found} == set(samples.CATEGORIES)  # 説明の無い分類が無い


@pytest.mark.parametrize("name", ["calc", "apps/calc", " apps/calc/ ", "apps\\calc"])
def test_find_example(name):
    assert samples.find_example(name) == ("apps/calc", EXAMPLES / "apps" / "calc")


@pytest.mark.parametrize("name", ["nope", "apps", "apps/todo", ""])
def test_find_example_unknown(name):
    with pytest.raises(samples.SampleError, match="見つかりません"):
        samples.find_example(name)


def test_copy_some_examples(tmp_path):
    (EXAMPLES / "tutorial" / "todo" / "todo_data.json").write_text("[]", encoding="utf-8")
    try:
        copied = samples.copy_examples(tmp_path, ["todo", "image", "widgets/image"])
    finally:
        os.remove(EXAMPLES / "tutorial" / "todo" / "todo_data.json")
    assert copied == [tmp_path / "tutorial" / "todo", tmp_path / "widgets" / "image"]
    # 動かしたときにできるファイル（データ・__pycache__）はコピーしない
    assert sorted(p.name for p in copied[0].iterdir()) == ["todo.json", "todo_handlers.py"]
    assert (copied[1] / "images" / "sun.png").exists()
    assert not (tmp_path / "README.md").exists()  # 全部をコピーするときだけ


def test_copy_all_examples(tmp_path):
    copied = samples.copy_examples(tmp_path / "out")
    assert len(copied) == len(samples.list_examples())
    assert (tmp_path / "out" / "README.md").exists()
    assert (tmp_path / "out" / "screens" / "windows" / "settings.json").exists()


def test_copy_does_not_overwrite(tmp_path):
    (tmp_path / "apps" / "calc").mkdir(parents=True)
    with pytest.raises(samples.SampleError, match="上書きはしません"):
        samples.copy_examples(tmp_path, ["memo", "calc"])
    assert not (tmp_path / "apps" / "memo").exists()  # 1 つでもあれば、何もコピーしない


def check_project(layout):
    doc = core.load(layout)
    assert core.validate(doc) == []
    assert screen.check_handlers(screen.load_handlers(str(layout)), doc) == []
    assert screen.check_handlers_file(core.handlers_path(str(layout)), doc) == []
    return doc


def test_new_blank_project(tmp_path):
    layout = samples.new_project(tmp_path / "my_app")
    assert layout == tmp_path / "my_app" / "my_app.json"
    assert sorted(p.name for p in layout.parent.iterdir()) == ["my_app.json", "my_app_handlers.py"]
    doc = check_project(layout)
    assert doc["title"] == "my_app" and doc["panel"]["widgets"] == []
    src = (tmp_path / "my_app" / "my_app_handlers.py").read_text(encoding="utf-8")
    assert src == core.handlers_header("my_app")
    # エディタの「動作を書く」で、あとからひな形を書き足せる
    core.add_handler_stubs(str(tmp_path / "my_app" / "my_app_handlers.py"),
                           [core.make_widget(doc, "button", 0, 0, 3, 1)])  # fmt: skip
    assert "def on_button" in (tmp_path / "my_app" / "my_app_handlers.py").read_text("utf-8")


def test_new_project_in_empty_folder(tmp_path):
    (tmp_path / "ここ").mkdir()
    assert samples.new_project(tmp_path / "ここ").name == "ここ.json"


@pytest.mark.parametrize("source", ["apps/calc", "todo", "screens/windows"])
def test_new_project_from_example(tmp_path, source):
    layout = samples.new_project(tmp_path / "mine", source)
    assert layout == tmp_path / "mine" / "mine.json"
    old = source.rsplit("/", 1)[-1]
    names = {p.name for p in layout.parent.iterdir()}
    assert {"mine.json", "mine_handlers.py"} <= names
    assert f"{old}.json" not in names and f"{old}_handlers.py" not in names
    src = (tmp_path / "mine" / "mine_handlers.py").read_text(encoding="utf-8")
    assert src.startswith('"""mine.json 用の動作')
    check_project(layout)


def test_new_project_with_same_name_as_example(tmp_path):
    layout = samples.new_project(tmp_path / "calc", "calc")
    assert sorted(p.name for p in layout.parent.iterdir()) == ["calc.json", "calc_handlers.py"]


def test_new_project_refuses_existing(tmp_path):
    (tmp_path / "used").mkdir()
    (tmp_path / "used" / "keep.txt").write_text("x", encoding="utf-8")
    (tmp_path / "file").write_text("x", encoding="utf-8")
    for target in ("used", "file"):
        with pytest.raises(samples.SampleError, match="もうあります"):
            samples.new_project(tmp_path / target)
    assert sorted(p.name for p in (tmp_path / "used").iterdir()) == ["keep.txt"]
    with pytest.raises(samples.SampleError, match="見つかりません"):
        samples.new_project(tmp_path / "x", "nope")
    assert not (tmp_path / "x").exists()


# ---------------------------------------------------------------- コマンド
def test_cli_examples_lists(capsys):
    cli.main(["examples"])
    out = capsys.readouterr().out
    assert "apps: 小さなアプリ" in out and "  calc " in out and "電卓" in out


def test_cli_examples_copy(tmp_path, capsys):
    cli.main(["examples", "copy", str(tmp_path), "calc"])
    assert (tmp_path / "apps" / "calc" / "calc.json").exists()
    assert "コピーしました" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        cli.main(["examples", "copy", str(tmp_path), "calc"])
    assert "hougan examples: コピー先がもうあります" in str(e.value.code)


def test_cli_examples_run_uses_a_temporary_copy(monkeypatch):
    got = []

    def fake_run(path, handlers=None, *, scale=None):
        got.append((Path(path), scale, Path(path).exists()))

    monkeypatch.setattr(runner, "run", fake_run)
    cli.main(["examples", "run", "todo", "--scale", "1.5"])
    [(path, scale, existed)] = got
    assert path.name == "todo.json" and scale == 1.5 and existed
    assert (
        EXAMPLES not in path.parents
    )  # サンプルの置き場所では動かさない（データを書かないように）
    assert not path.exists()  # 閉じたら一時フォルダは消す
    with pytest.raises(SystemExit) as e:
        cli.main(["examples", "run", "nope"])
    assert "見つかりません" in str(e.value.code)


def test_cli_new(tmp_path, capsys):
    cli.main(["new", str(tmp_path / "app")])
    assert (tmp_path / "app" / "app.json").exists()
    assert "hougan edit" in capsys.readouterr().out
    cli.main(["new", str(tmp_path / "app2"), "--from", "calc"])
    assert (tmp_path / "app2" / "app2_handlers.py").exists()
    with pytest.raises(SystemExit) as e:
        cli.main(["new", str(tmp_path / "app")])
    assert "hougan new:" in str(e.value.code)
