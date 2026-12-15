"""方眼GUI（hougan）: 方眼紙に部品を置いて GUI を作るエディタと実行側。
コマンドは hougan edit（hougan.editor）/ hougan run（hougan.runner）。入り口は hougan.cli"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("hougan")  # pyproject.toml の version（インストールされた版）
except PackageNotFoundError:  # インストールせずにソースから使っているとき
    __version__ = "不明"
