# 方眼GUI（hougan）

方眼紙に部品を並べるように GUI の画面を作り、Python で動作をつけて動かすツールです。
名前の hougan は「方眼（ほうがん）」から来ています。

- **エディタ**（`hougan edit`）: マス目の上にボタンや入力欄を置いて、画面のレイアウトを作る
- **実行**（`hougan run`）: 作ったレイアウトを画面として表示し、Python で書いた動作（handlers）を動かす

| エディタで画面を作る | 動かす |
|---|---|
| <img src="docs/images/tutorial/editor.png" alt="エディタで ToDo 帳の画面を開いたところ" width="480"> | <img src="docs/images/examples/todo.png" alt="ToDo 帳を動かしたところ" width="300"> |

Python 3.11 以上の標準ライブラリ（tkinter）だけで動きます。Windows・macOS・Linux（WSL2 を含む）で使えます。

## はじめに

### 1. 準備

[uv](https://docs.astral.sh/uv/) をインストールし、uv で Python を入れます（uv の Python には tkinter が入っています）。

```bash
# Linux / WSL2
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows（PowerShell）
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

uv python install
```

tkinter が見つからないときや WSL2 で使うときは、[インストール](docs/install.md) を見てください。

### 2. サンプルを動かす

このリポジトリのフォルダで実行します（初回は仮想環境 `.venv` が作られます）。

```bash
uv run hougan run examples/tutorial/todo/todo.json     # ToDo 帳を動かす
uv run hougan edit examples/tutorial/todo/todo.json    # エディタで開く（どう作ってあるかを見る）
```

サンプルは、目的ごとのフォルダに分かれています。`examples/<分類>/<名前>/<名前>.json` を開きます
（例: `uv run hougan run examples/apps/calc/calc.json`）。

| フォルダ | 中身 |
|---|---|
| `examples/tutorial/` | [チュートリアル](docs/tutorial.md) で作る ToDo 帳と、[チュートリアル 2](docs/tutorial-notes.md) で作るノートの完成形 |
| `examples/apps/` | 小さなアプリ。電卓・ストップウォッチ・メモ帳・hougan だけで作ったレイアウトエディタ |
| `examples/widgets/` | 部品の使い方。入力する部品（ラジオ・数値・スライダーなど）・画像・自由枠（tkinter で作る部品） |
| `examples/canvas/` | キャンバス。マウスで絵を描く・図形を選んで動かす |
| `examples/screens/` | 画面の作り。別の画面を開く・重い処理・入力内容の保存と、ウィンドウを広げると伸びる画面、パネルに別のファイルを埋め込む（パーツ。[チュートリアル 3](docs/tutorial-parts.md) で作る家計簿） |

サンプルごとの説明と、どの順に見るとよいかは [examples/README.md](examples/README.md) にあります。

### 3. 自分の画面を作る

1. **フォルダを作る**: `uv run hougan new screen` で、`screen/screen.json`（空の画面）と `screen/screen_handlers.py`（動作）ができる。
   サンプルを元にするなら `uv run hougan new screen --from apps/calc`（サンプルの名前は `uv run hougan examples` で出せる）
2. **画面を作る**: `uv run hougan edit screen/screen.json` でエディタを開き、左の一覧から部品を選んで方眼に置く
3. **id を付ける**: 部品を選び、右の欄で `id`（例: `greet`）と文字を入れて「適用」。id は動作から部品を呼ぶ名前になる。Ctrl+S で保存する
4. **動作を書く**: ボタンを選んで「動作を書く」（Ctrl+E）を押すと、`screen_handlers.py` にひな形が書き足されるので、中身を書く

   ```python
   def on_greet(ui):                              # greet ボタンが押されたときに呼ばれる
       name = ui.get("name")                      # id が name の入力欄の値を読む
       ui.set("result", f"こんにちは、{name}さん")   # id が result の表示欄に書く
   ```

5. **動かす**: エディタで F5（または `uv run hougan run screen/screen.json`）

ToDo 帳を作りながら、この流れを順に試せる [チュートリアル](docs/tutorial.md) もあります。

## ドキュメント

| 知りたいこと | ドキュメント |
|---|---|
| 自分のプロジェクトに入れる・更新する・tkinter が無いとき | [インストール](docs/install.md) |
| 画面を作って動作をつけるまでを、ToDo 帳を作りながら順に | [チュートリアル](docs/tutorial.md) |
| ツリー・右クリックメニュー・キーを、分類付きのノートを作りながら順に | [チュートリアル 2](docs/tutorial-notes.md) |
| 画面の一部を別のファイル（パーツ）に分けて使い回すのを、家計簿を作りながら順に | [チュートリアル 3](docs/tutorial-parts.md) |
| エディタの操作（置く・動かす・複製・元に戻す・拡大表示など） | [エディタの使い方](docs/editor.md) |
| 使える部品と、レイアウトファイル（JSON）の中身 | [部品とレイアウト](docs/widgets.md) |
| 動作（handlers）の書き方（値の読み書き・タイマー・別スレッド・別の画面など） | [handlers の書き方](docs/handlers.md) |
| ウィンドウを広げられるようにする・高解像度の画面での大きさ | [画面の大きさ](docs/screen-size.md) |
| 自分の Python プログラムや既存の tkinter アプリから画面を出す | [Python から使う](docs/python.md) |
| WSL2 での日本語表示・日本語入力 | [WSL2 の環境設定](docs/wsl2-setup.md) |
| ファイル構成・テスト・CI | [開発](docs/development.md) |
| hougan を使って動画プレーヤーや帳票のアプリを作るための、拡張ポイントの仕様 | [設計メモ: 拡張ポイント](docs/design-extensions.md) |
| 版ごとの変更 | [変更履歴](CHANGELOG.md) |

## ライセンス

[MIT](LICENSE)
