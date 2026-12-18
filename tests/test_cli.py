"""コマンド hougan（edit / run）のテスト。画面は開かず、呼ばれる関数を差し替えて確かめる。"""

import subprocess
import sys
from pathlib import Path

import pytest

from hougan import cli, editor, runner


@pytest.fixture
def called(monkeypatch):
    got = []
    monkeypatch.setattr(editor, "open_new_editor", lambda path: got.append(("edit", path)))
    monkeypatch.setattr(
        runner,
        "run",
        lambda path, handlers, scale=None: got.append(("run", path, handlers, scale)),
    )
    return got


def test_edit_with_and_without_layout(called):
    cli.main(["edit", "screen.json"])
    cli.main(["edit"])
    assert called == [("edit", "screen.json"), ("edit", None)]


def test_edit_old_and_new_are_still_accepted(called, capsys):
    """前の版の --old・--new でもエラーにしない。--old は、前のエディタが無くなったことを知らせる"""
    cli.main(["edit", "screen.json", "--old"])
    assert cli.OLD_EDITOR_GONE in capsys.readouterr().err
    cli.main(["edit", "screen.json", "--new"])
    assert capsys.readouterr().err == ""
    assert called == [("edit", "screen.json"), ("edit", "screen.json")]


def test_edit_opens_the_editor_made_with_hougan(monkeypatch, tmp_path):
    got = []
    monkeypatch.setattr(runner, "run", lambda path, data=None: got.append((path, data)))
    cli.main(["edit"])
    cli.main(["edit", "screen.json"])
    assert [path for path, _ in got] == [editor.NEW_EDITOR] * 2
    assert got[0][1] == {"path": None}
    assert got[1][1]["path"] == str(Path("screen.json").resolve())  # 開くレイアウト


def test_run_with_handlers(called):
    cli.main(["run", "screen.json"])
    cli.main(["run", "screen.json", "--handlers", "my.py"])
    assert called == [("run", "screen.json", None, None), ("run", "screen.json", "my.py", None)]


def test_run_with_scale(called):
    cli.main(["run", "screen.json", "--scale", "1.5"])
    cli.main(["run", "screen.json", "--scale", "auto"])
    assert called == [("run", "screen.json", None, 1.5), ("run", "screen.json", None, None)]


@pytest.mark.parametrize("bad", ["0", "-1", "x", "11"])
def test_run_rejects_bad_scale(called, capsys, bad):
    with pytest.raises(SystemExit) as e:
        cli.main(["run", "screen.json", "--scale", bad])
    assert e.value.code == 2
    assert "倍率は" in capsys.readouterr().err
    assert called == []


@pytest.mark.parametrize("argv", [[], ["run"], ["open", "x.json"]])
def test_bad_arguments_exit_with_usage(argv, called, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    assert e.value.code == 2
    assert "usage: hougan" in capsys.readouterr().err
    assert called == []


@pytest.mark.parametrize("encoding", [None, "cp1252"])
def test_python_m_hougan_shows_help(encoding, monkeypatch):
    # cp1252: Windows の Python 3.14 以前で、出力をパイプに向けたときの文字コード
    if encoding:
        monkeypatch.setenv("PYTHONIOENCODING", encoding)
    else:
        monkeypatch.delenv("PYTHONIOENCODING", raising=False)
    done = subprocess.run([sys.executable, "-m", "hougan", "--help"], capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    out = done.stdout.decode("utf-8")
    assert "edit" in out and "run" in out and "方眼GUI" in out


def test_run_missing_or_broken_layout_gives_short_message(tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["run", str(tmp_path / "nothing.json")])
    assert e.value.code == f"hougan run: ファイルが見つかりません: {tmp_path / 'nothing.json'}"

    broken = tmp_path / "broken.json"
    broken.write_text('{"title": ', encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        cli.main(["run", str(broken)])
    assert "JSON として読めません（1 行目" in e.value.code
