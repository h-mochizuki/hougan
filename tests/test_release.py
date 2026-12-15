"""版番号のテスト: hougan --version と、リリースのときにそろえるファイル
（手順は docs/development.md の「リリース」）"""

import re
import tomllib
from pathlib import Path

import pytest

from hougan import __version__, cli

ROOT = Path(__file__).resolve().parent.parent


def project_version():
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


def test_version_option_shows_installed_version(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == f"hougan {__version__}"
    assert __version__ == project_version()  # 入っている版が pyproject.toml と同じ


def test_lock_file_has_same_version():
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    m = re.search(r'\[\[package\]\]\nname = "hougan"\nversion = "([^"]+)"', lock)
    assert m and m.group(1) == project_version(), "uv lock を実行して uv.lock をそろえる"


def test_changelog_has_current_version():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## {re.escape(project_version())}\b", changelog, re.M), (
        "CHANGELOG.md に今の版の節を書く"
    )


def test_changelog_starts_with_unreleased():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    first = re.search(r"^## (.+)$", changelog, re.M)
    assert first and first.group(1) == "未リリース", (
        "CHANGELOG.md の先頭に「## 未リリース」の節を置く（リリースのときも足し直す）"
    )
