#!/usr/bin/env python3
"""リリースページの本文を作る: CHANGELOG.md のその版の節に、インストールの案内を足す。

使い方:  python tools/release_notes.py 0.3.0 > notes.md
        python tools/release_notes.py 0.3.0 --changelog 別の場所/CHANGELOG.md > notes.md
（タグを push したときに .github/workflows/release.yml が使う。手順は docs/development.md）

- 本文の相対リンク（docs/... など）は、リリースページからも開けるよう、
  そのタグの GitHub の URL にする
- その版の節が無ければ、エラーで終わる
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/h-mochizuki/hougan"


def section(changelog, version):
    """CHANGELOG.md の文字列から、「## <version>（日付）」の節の中身を返す（無ければ None）"""
    m = re.search(
        rf"^## {re.escape(version)}(?![0-9.]).*?$\n(.*?)(?=^## |\Z)", changelog, re.M | re.S
    )
    return m.group(1).strip() if m else None


def absolute_links(text, tag):
    """Markdown の相対リンク [文字](docs/x.md) を、タグの GitHub の URL にする"""

    def fix(m):
        target = m.group(2)
        if re.match(r"[a-z]+:|#", target):  # https:// や mailto:、ページの中の #見出し はそのまま
            return m.group(0)
        return f"[{m.group(1)}]({REPO}/blob/{tag}/{target.removeprefix('./')})"

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, text)


def install_guide(version, tag):
    wheel = f"hougan-{version}-py3-none-any.whl"
    return f"""### インストール

```bash
# uv のプロジェクトに追加する
uv add git+{REPO}.git@{tag}

# pip で入れる（下の Assets の {wheel} を落としてから。組み立てが要らないので、
# インターネットにつながらない PC にも入れられる）
pip install {wheel}
```

くわしくは [インストール]({REPO}/blob/{tag}/docs/install.md) を見てください。"""


def notes(changelog, version):
    tag = f"v{version}"
    body = section(changelog, version)
    if body is None:
        raise ValueError(f"CHANGELOG.md に「## {version}」の節がありません")
    return f"{absolute_links(body, tag)}\n\n{install_guide(version, tag)}\n"


def main(argv):
    path = ROOT / "CHANGELOG.md"
    if len(argv) == 3 and argv[1] == "--changelog":
        path = Path(argv[2])  # タグの中身の CHANGELOG.md を使うとき（release.yml）
    elif len(argv) != 1:
        sys.exit("使い方: python tools/release_notes.py <版番号（例: 0.3.0）> [--changelog <パス>]")
    changelog = path.read_text(encoding="utf-8")
    try:
        text = notes(changelog, argv[0].removeprefix("v"))
    except ValueError as e:
        sys.exit(str(e))
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)


if __name__ == "__main__":
    main(sys.argv[1:])
