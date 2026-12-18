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
Windows で uv を使わない場合は、下の [Windows で uv を使わずに入れる](#windows-で-uv-を使わずに入れる) を見てください。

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

入れた hougan には、[サンプル](../examples/README.md) も入っています（uv なら、それぞれ先頭に `uv run` を付けます）。

```bash
hougan examples                     # サンプルの一覧
hougan examples run calc            # サンプルを動かす（一時フォルダにコピーして動かす）
hougan examples copy samples        # samples/ にサンプルを全部コピーする（hougan edit で中を見られる）
hougan new myapp                    # 新しい画面を作る（myapp/myapp.json と myapp/myapp_handlers.py）
hougan new mytodo --from todo       # サンプルを元に作る（ファイル名は mytodo.json などに変わる）
```

Python のプログラムから画面を出す方法は [Python から使う](python.md) を見てください。

## Windows で uv を使わずに入れる

python.org の Python と、Python に付いている pip だけで入れられます。
hougan は tkinter のほかに使うパッケージが無いので、入れるのは hougan だけです。

1. **Python 3.11 以上を入れる**: [python.org](https://www.python.org/downloads/windows/) のインストーラーを使います。
   「Customize installation」の「tcl/tk and IDLE」（tkinter）にはチェックを入れたままにします（既定で入っています）
2. **PowerShell で、作業用のフォルダに仮想環境を作って入れる**:

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install https://github.com/h-mochizuki/hougan/archive/refs/tags/v0.11.0.zip
   ```

3. **使う**:

   ```powershell
   hougan edit                    # エディタ
   hougan run screens\main.json   # 実行
   hougan examples                # サンプルの一覧（hougan examples run calc で動かす）
   ```

- 仮想環境（`.venv`）は無くても動きますが、ほかのパッケージと混ざらないよう作るのがおすすめです。
  次に PowerShell を開いたときは、`.venv\Scripts\Activate.ps1` をしてから `hougan` を使います
- `Activate.ps1` が「このシステムではスクリプトの実行が無効になっている」と止められたら、
  先に `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` を実行します
- `hougan` が見つからないときは、`py -m hougan edit` のようにしても同じです
- 上の zip の形なら Git は要りません。Git が入っていれば `pip install git+https://github.com/h-mochizuki/hougan.git@v0.11.0` でも同じです
- 入れるときはインターネットが要ります。pip が組み立て用のパッケージ（`hatchling`）を
  PyPI から取ってきて使います。組み立てが終われば残りません
- [リリースページ](https://github.com/h-mochizuki/hougan/releases) の Assets にある
  `hougan-<版>-py3-none-any.whl`（組み立て済みのファイル）を落として `pip install hougan-0.2.1-py3-none-any.whl`
  とすれば、組み立てが要らないので、インターネットにつながらない PC にも入れられます
- 最新にする・版を変えるときは、URL の版（`v0.11.0`）を変えて、`pip install --force-reinstall --no-deps` で入れ直します

## 最新にする・版を固定する

- **最新にする**: uv なら `uv lock --upgrade-package hougan && uv sync`。
  pip なら `pip install --force-reinstall --no-deps git+https://github.com/h-mochizuki/hougan.git`
  （版の番号が同じだと、`--force-reinstall` を付けないと入れ直されない）
- **版を固定する**: uv は `uv.lock` に使ったコミットを記録するので、`uv sync` するだけなら同じ版が入る。
  URL の後ろに `@タグ`（例: `git+https://github.com/h-mochizuki/hougan.git@v0.11.0`）や `@コミットID` を付けて固定することもできる。
  版ごとの変更は [変更履歴](../CHANGELOG.md) を見てください
