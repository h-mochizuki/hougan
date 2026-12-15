# インストール

## tkinter の入った Python を用意する

hougan は Python 3.11 以上と、標準ライブラリの tkinter で動きます。
[uv](https://docs.astral.sh/uv/) の Python には tkinter が入っているので、ほかに入れるものはありません。

```bash
# Linux / WSL2（brew を使っているなら brew install uv でもよい）
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows（PowerShell）
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

uv python install
```

システムの Python（Ubuntu の `/usr/bin/python3` など）を使う場合は、tkinter（Ubuntu なら `python3-tk`）も必要です。

`ModuleNotFoundError: No module named 'tkinter'` と出たら、uv の Python を使うよう
`uv run --managed-python hougan run ...` のように実行するか、`.venv` を消してから `uv run` し直してください。

> **WSL2 の場合**: Windows 11（または WSLg 対応の Windows 10）なら、そのままウィンドウが表示されます。
> 日本語が文字化けする・日本語入力ができないときは [WSL2 の環境設定](wsl2-setup.md) を見てください。

## 自分のプロジェクトに入れる

README の「はじめに」は、このリポジトリを clone して動かす手順です。
自分のアプリから使うときは、GitHub の URL を指定してインストールします（PyPI にはまだ登録していません）。

```bash
# uv のプロジェクトに追加する
uv add git+https://github.com/h-mochizuki/hougan.git
uv run hougan edit                                  # エディタ
uv run hougan run screens/main.json                 # 実行

# pip で入れる
pip install git+https://github.com/h-mochizuki/hougan.git

# インストールせずに試す
uvx --from git+https://github.com/h-mochizuki/hougan.git hougan edit
```

入っている版は `hougan --version`（uv なら `uv run hougan --version`）で確かめられます。
Python のプログラムから画面を出す方法は [Python から使う](python.md) を見てください。

## 最新にする・版を固定する

- **最新にする**: uv なら `uv lock --upgrade-package hougan && uv sync`。
  pip なら `pip install --force-reinstall --no-deps git+https://github.com/h-mochizuki/hougan.git`
  （版の番号が同じだと、`--force-reinstall` を付けないと入れ直されない）
- **版を固定する**: uv は `uv.lock` に使ったコミットを記録するので、`uv sync` するだけなら同じ版が入る。
  URL の後ろに `@タグ`（例: `git+https://github.com/h-mochizuki/hougan.git@v0.2.0`）や `@コミットID` を付けて固定することもできる。
  版ごとの変更は [変更履歴](../CHANGELOG.md) を見てください
