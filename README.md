# 方眼GUI（hougan）

方眼紙に部品を並べるように GUI の画面を作り、Python で動作をつけて動かすツールです。
名前の hougan は「方眼（ほうがん）」から来ています。

- **エディタ**（`hougan edit`）: マス目の上にボタンや入力欄を置いて、画面のレイアウトを作る
- **実行**（`hougan run`）: 作ったレイアウトを画面として表示し、Python で書いた動作（handlers）を動かす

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
uv run hougan run examples/sample/sample.json     # サンプル画面を動かす
uv run hougan edit examples/sample/sample.json    # サンプルをエディタで開く
```

| サンプル | 試せること |
|---|---|
| `examples/todo/` | ToDo 帳（[チュートリアル](docs/tutorial.md) の完成形）。追加・完了・削除と、ファイルへの保存 |
| `examples/calc/` | 電卓。ボタンをたくさん並べて、押した順に計算する |
| `examples/stopwatch/` | ストップウォッチ。タイマーで表示を進める |
| `examples/sample/` | あいさつ・リストへの追加・タイマー・重い処理・別の画面を開く・入力内容の保存と読み込み |
| `examples/widgets/` | ラジオ・数値入力・スライダーと、入力中・ダブルクリックのイベント |
| `examples/grow/` | ウィンドウを広げると伸びる画面と、表（テーブル） |
| `examples/image/` | 画像の部品（差し替え・クリック）と、ブラウザでページを開く `ui.open_url` |
| `examples/memo/` | メニューバーとショートカットキー、閉じるときの確認（メモ帳。開く・保存・日付の書き足しなど） |
| `examples/paint/` | キャンバスにマウスで絵を描く（色・太さ・スタンプ） |
| `examples/shapes/` | キャンバスの図形をマウスで選ぶ・動かす・大きさを変える。右クリックメニュー |
| `examples/custom/` | 自由枠（中身を tkinter で自由に作る部品）。時計と、星の評価の部品 |
| `examples/layout/` | hougan だけで作った小さなレイアウトエディタ（部品を置いて動かし、レイアウトの JSON に保存する） |

サンプルは 1 つずつフォルダに分かれていて、`examples/<名前>/<名前>.json` を開きます
（例: `uv run hougan run examples/paint/paint.json`）。どの順に見るとよいかは [examples/README.md](examples/README.md) にあります。

### 3. 自分の画面を作る

1. **画面を作る**: `uv run hougan edit` でエディタを開き、左の一覧から部品を選んで方眼に置く
2. **id を付ける**: 部品を選び、右の欄で `id`（例: `greet`）と文字を入れて「適用」。id は動作から部品を呼ぶ名前になる
3. **保存する**: Ctrl+S で `screen.json` のように保存する
4. **動作を書く**: ボタンを選んで「動作を書く」（Ctrl+E）を押すと、同じフォルダの `screen_handlers.py` にひな形ができるので、中身を書く

   ```python
   def on_greet(ui):                              # greet ボタンが押されたときに呼ばれる
       name = ui.get("name")                      # id が name の入力欄の値を読む
       ui.set("result", f"こんにちは、{name}さん")   # id が result の表示欄に書く
   ```

5. **動かす**: エディタで F5（または `uv run hougan run screen.json`）

ToDo 帳を作りながら、この流れを順に試せる [チュートリアル](docs/tutorial.md) もあります。

## ドキュメント

| 知りたいこと | ドキュメント |
|---|---|
| 自分のプロジェクトに入れる・更新する・tkinter が無いとき | [インストール](docs/install.md) |
| 画面を作って動作をつけるまでを、ToDo 帳を作りながら順に | [チュートリアル](docs/tutorial.md) |
| エディタの操作（置く・動かす・複製・元に戻す・拡大表示など） | [エディタの使い方](docs/editor.md) |
| 使える部品と、レイアウトファイル（JSON）の中身 | [部品とレイアウト](docs/widgets.md) |
| 動作（handlers）の書き方（値の読み書き・タイマー・別スレッド・別の画面など） | [handlers の書き方](docs/handlers.md) |
| ウィンドウを広げられるようにする・高解像度の画面での大きさ | [画面の大きさ](docs/screen-size.md) |
| 自分の Python プログラムや既存の tkinter アプリから画面を出す | [Python から使う](docs/python.md) |
| WSL2 での日本語表示・日本語入力 | [WSL2 の環境設定](docs/wsl2-setup.md) |
| ファイル構成・テスト・CI | [開発](docs/development.md) |
| 版ごとの変更 | [変更履歴](CHANGELOG.md) |

## ライセンス

[MIT](LICENSE)
