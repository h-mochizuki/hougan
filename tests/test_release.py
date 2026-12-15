"""版番号のテスト: hougan --version と、リリースのときにそろえるファイル
（手順は docs/development.md の「リリース」）"""

import importlib.util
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


# --- リリースページの本文（tools/release_notes.py） --------------------------


@pytest.fixture(scope="module")
def release_notes():
    spec = importlib.util.spec_from_file_location("release_notes", ROOT / "tools/release_notes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_release_notes_for_current_version(release_notes):
    version = project_version()
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    text = release_notes.notes(changelog, version)
    assert f"hougan-{version}-py3-none-any.whl" in text
    assert f"hougan.git@v{version}" in text
    assert "](docs/" not in text and "](../" not in text  # 相対リンクは残さない


CHANGELOG = """# 変更履歴

## 未リリース

## 0.2.1（2026-12-15）

### 修正

- [開発](docs/development.md#リリース) と [外](https://example.com) と [見出し](#追加)

## 0.2.0（2026-12-01）

- 古い版
"""


def test_release_notes_takes_only_that_version(release_notes):
    text = release_notes.notes(CHANGELOG, "0.2.1")
    assert "### 修正" in text and "古い版" not in text and "未リリース" not in text
    url = "https://github.com/h-mochizuki/hougan/blob/v0.2.1/docs/development.md#リリース"
    assert f"[開発]({url})" in text
    assert "[外](https://example.com)" in text and "[見出し](#追加)" in text  # そのまま


@pytest.mark.parametrize("version", ["0.3.0", "0.2", "0.2.1.1"])
def test_release_notes_without_section(release_notes, version):
    with pytest.raises(ValueError, match="節がありません"):
        release_notes.notes(CHANGELOG, version)
