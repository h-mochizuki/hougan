"""コマンド hougan（edit / run）のテスト。画面は開かず、呼ばれる関数を差し替えて確かめる。"""

import subprocess
import sys

import pytest

from hougan import cli, editor, runner


@pytest.fixture
def called(monkeypatch):
    got = []
    monkeypatch.setattr(editor, "open_editor", lambda path: got.append(("edit", path)))
    monkeypatch.setattr(runner, "run", lambda path, handlers: got.append(("run", path, handlers)))
    return got


def test_edit_with_and_without_layout(called):
    cli.main(["edit", "screen.json"])
    cli.main(["edit"])
    assert called == [("edit", "screen.json"), ("edit", None)]


def test_run_with_handlers(called):
    cli.main(["run", "screen.json"])
    cli.main(["run", "screen.json", "--handlers", "my.py"])
    assert called == [("run", "screen.json", None), ("run", "screen.json", "my.py")]


@pytest.mark.parametrize("argv", [[], ["run"], ["open", "x.json"]])
def test_bad_arguments_exit_with_usage(argv, called, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    assert e.value.code == 2
    assert "usage: hougan" in capsys.readouterr().err
    assert called == []


def test_python_m_hougan_shows_help():
    out = subprocess.run(
        [sys.executable, "-m", "hougan", "--help"], capture_output=True, text=True, check=True
    ).stdout
    assert "edit" in out and "run" in out


def test_run_missing_or_broken_layout_gives_short_message(tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["run", str(tmp_path / "nothing.json")])
    assert e.value.code == f"hougan run: ファイルが見つかりません: {tmp_path / 'nothing.json'}"

    broken = tmp_path / "broken.json"
    broken.write_text('{"title": ', encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        cli.main(["run", str(broken)])
    assert "JSON として読めません（1 行目" in e.value.code
