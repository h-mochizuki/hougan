# 方眼GUI（hougan）

方眼紙に部品を並べるように GUI の画面を作り、Python で動作をつけて動かすツールです。
名前の hougan は「方眼（ほうがん）」から来ています。

- **エディタ**（`hougan edit`）: マス目の上にボタンや入力欄を置いて、画面のレイアウトを作る
- **実行側**（`hougan run`）: 作ったレイアウトを画面として表示し、Python で書いた動作（handlers）を動かす

Python の標準ライブラリ（tkinter）だけで動きます。

## はじめに

### 1. 準備

[uv](https://docs.astral.sh/uv/) をインストールし、uv で Python を入れます。uv の Python には tkinter が入っているので、ほかに入れるものはありません。

```bash
# Linux / WSL2（brew を使っているなら brew install uv でもよい）
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows（PowerShell）
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

uv python install
```

Python 3.11 以上で動きます。uv の Python を使えば tkinter の準備はいりません。
システムの Python（Ubuntu の `/usr/bin/python3` など）を使う場合は、tkinter（Ubuntu なら `python3-tk`）も必要です。
`ModuleNotFoundError: No module named 'tkinter'` と出たら、uv の Python を使うよう
`uv run --managed-python hougan run ...` のように実行するか、`.venv` を消してから `uv run` し直してください。

> **WSL2 の場合**: Windows 11（または WSLg 対応の Windows 10）なら、そのままウィンドウが表示されます。
> 日本語が文字化けする・日本語入力ができないときは [docs/wsl2-setup.md](docs/wsl2-setup.md) を見てください。

### 2. サンプルを動かす

このフォルダで次を実行します（初回は仮想環境 `.venv` が作られます）。

```bash
uv run hougan run examples/sample.json     # サンプル画面を動かす
uv run hougan edit examples/sample.json    # サンプルをエディタで開く
```

サンプルでは、あいさつ・リストへの追加・タイマー・時間のかかる処理（右の「重い処理」）・
別の画面を開く（右の「名前の設定」「この画面について」）・入力内容の保存と読み込み（右の「入力を保存」「入力を読込」）を試せます。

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

## 自分のプロジェクトにインストールする

上の「はじめに」は、このリポジトリを clone して動かす手順です。
自分のアプリから使うときは、GitHub の URL を指定してインストールします（PyPI にはまだ登録していません）。
「準備」と同じく、tkinter が入った Python（uv の Python など）が必要です。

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

- **最新にする**: uv なら `uv lock --upgrade-package hougan && uv sync`。
  pip なら `pip install --force-reinstall --no-deps git+https://github.com/h-mochizuki/hougan.git`
  （版の番号が同じだと、`--force-reinstall` を付けないと入れ直されない）
- **版を固定する**: uv は `uv.lock` に使ったコミットを記録するので、`uv sync` するだけなら同じ版が入る。
  URL の後ろに `@コミットID`（例: `git+https://github.com/h-mochizuki/hougan.git@386ec30`）を付けて固定することもできる

Python のプログラムから画面を出す方法は、下の「自分の Python プログラムから画面を出す」
「既存の tkinter アプリに画面を出す」を見てください。

## エディタの操作

| やりたいこと | 操作 |
|---|---|
| 部品を置く | 左の一覧で部品を選び、方眼をクリック（最小サイズ）またはドラッグ（大きさを指定） |
| 動かす・大きさを変える | 左の一覧で「▶ 選択・移動」を選び、部品をドラッグ。右下の赤い■で大きさ変更。矢印キーで 1 マスずつ移動 |
| id・文字・位置を直す | 右の「選択中の部品」で入力して「適用」（重なり・はみ出し・最小サイズ未満は受け付けない）。id を変えると、handlers の `on_<id>` や `ui.get("id")` も書き換えるか聞かれる |
| 複製する | Ctrl+D または「複製」。右か下の空いている場所に置き、id は自動で付け直す（`greet` → `greet2`） |
| 削除する | Delete または「削除」 |
| パネル／タブの中を編集する | ダブルクリックで中に入る。「↑ 上の階層へ」で戻る |
| ウインドウを広げられるようにする | 方眼を右クリックして「列 n を伸ばす」「行 n を伸ばす」。または右の「いま編集中のパネル」の「伸びる列」「伸びる行」に `3,10` のように番号を入れて「適用」（[下の説明](#ウインドウを広げられるようにする)） |
| 元に戻す・やり直す | Ctrl+Z / Ctrl+Y（または Ctrl+Shift+Z） |
| 動作のひな形を作る | 部品を選んで「動作を書く」（Ctrl+E）。全部品の分は編集メニューの「動作をまとめて書く」 |
| 保存・実行 | Ctrl+S / F5 |
| 画面のタイトル・1 マスの大きさ | 設定メニュー |
| 表示を拡大・縮小する | Ctrl++ / Ctrl+-、または Ctrl+マウスホイール（Ctrl+0 で自動に戻す）。表示メニューからも。見え方だけで、レイアウトの `cell` は変わらない |

パネル／タブの中身が枠より大きいと、実行したときにスクロールバーが出ます。

### ウインドウを広げられるようにする

ふつうの画面は大きさが固定です。パネルに「伸びる列」「伸びる行」を決めておくと、
その向きにウインドウを広げられるようになり、広げた分はその列・行が受け持ちます。

- 伸びる列・行を**またぐ**部品は伸びる
- それより**右・下**の部品は、広げた分だけずれる
- それより**左・上**の部品は動かない
- 縦に伸びるのはリスト・表・複数行入力・パネル・タブだけ。ほかの部品は、伸びる行をまたいでも高さはそのまま
- 伸びる列・行が複数あるときは、広げた分を均等に分ける
- 設計した大きさより小さくはできない

たとえば「一覧の右下に OK ボタン」という画面なら、ボタンより左の列と、一覧の途中の行を伸びるようにすると、
一覧が広がり、ボタンは右下に付いていきます。エディタでは伸びる列は薄い青、伸びる行は薄い緑で塗られ、
伸びる部品には ↔（横）↕（縦）⤡（両方）の印が付きます。

`uv run hougan run examples/grow.json` で試せます（都道府県の表を絞り込む画面。伸びる列は 6、伸びる行は 4）。
`uv run hougan edit examples/grow.json` で開くと、どこが伸びる設定かを色で確かめられます。

パネル／タブの中のパネルにも伸びる列・行を決められます。決めておくと、外側の部品が広がったとき中身も広がります
（決めていなければ中身は元の大きさのまま）。`embed.frame` で埋め込んだ画面も、
`ui.root.pack(fill="both", expand=True)` のように置けば、枠の大きさに合わせて並び直します。

### 高解像度の画面での大きさ

実行するとき、1 マスの大きさ（`cell`）は「96dpi の画面での大きさ」とみなされ、画面の DPI に合わせて拡大されます
（例: 144dpi なら 1.5 倍）。文字も DPI に合わせて大きくなるので、枠と文字の釣り合いが保たれます。

- 拡大した結果が画面の 9 割を超えるときは、収まるところまで抑える（ただし設計した大きさより小さくはしない）
- 96dpi より低い画面（macOS は 72dpi と報告する）では拡大も縮小もしない
- Windows では、OS による引き伸ばし（文字がぼやける）を止めて、hougan が自分で大きさを決める
- エディタの方眼も同じように拡大して表示する。Ctrl++ / Ctrl+- で 50〜300% に変えられ、Ctrl+0 で自動に戻る
  （見え方だけで、レイアウトの `cell` は変わらない。`HOUGAN_SCALE` を決めていればその倍率で表示する）

倍率は決め打ちもできます（優先順は 引数 → 環境変数 → 自動）。WSLg のように DPI が正しく報告されない環境で使います。

```bash
uv run hougan run screen.json --scale 1.5     # このときだけ 1.5 倍
HOUGAN_SCALE=1.5 uv run hougan run screen.json   # 環境変数で（auto なら自動）
```

Python から開くときは `runner.run(..., scale=1.5)` や `embed.frame(..., scale=1.5)` のように渡します。
`ui.open` で開く画面は、開いた側の画面と同じ指定を引き継ぎます。

## 部品の種類

| 部品 | type | 最小サイズ（横×縦マス） | `on_<id>` が呼ばれるとき | `ui.get` で読める値 |
|---|---|---|---|---|
| ラベル | label | 1×1 | — | 表示している文字 |
| ボタン | button | 2×1 | 押されたとき | 表示している文字 |
| 入力欄 | entry | 3×1 | Enter キーが押されたとき | 入力された文字 |
| 表示欄 | display | 3×1 | — | 表示している文字 |
| チェック | checkbox | 2×1 | チェックが切り替わったとき | `True` / `False` |
| 選択肢 | combobox | 3×1 | 項目が選ばれたとき | 選ばれている文字 |
| リスト | listbox | 3×3 | 項目が選ばれたとき | 選ばれている項目の文字 |
| 表 | table | 4×3 | 行が選ばれたとき | 選ばれている行（文字のリスト） |
| 複数行入力 | text | 4×3 | — | 入力された文字 |
| 進捗バー | progress | 3×1 | — | 0〜100 の整数 |
| ラジオ | radio | 3×1 | 項目が選ばれたとき | 選ばれている文字 |
| 数値入力 | spinbox | 2×1 | ▲▼ か Enter キーで値が変わったとき | 整数 |
| スライダー | scale | 3×1 | 動かしたとき | 整数 |
| パネル | panel | 3×3 | — | （中に部品を並べる入れ物） |
| タブ | tabs | 4×4 | — | （タブごとに部品を並べる入れ物） |

選択肢・リスト・ラジオ・タブの項目と表の列見出しは、文字の欄に「A,B,C」のようにカンマ区切りで書きます。
表の行は、動作の中で `ui.set_items("tbl", [["001", "りんご"], ["002", "みかん"]])` のように入れます。
数値入力・スライダーの文字の欄には、範囲を「最小,最大」（例: `1,10`）で書きます。

入力欄と複数行入力は `on_<id>_change`（文字が変わるたびに）、リストと表は `on_<id>_double`（ダブルクリック）も使えます。
`uv run hougan run examples/widgets.json` で、これらの部品とイベントを試せます。

## 動作（handlers）で使える機能

| 機能 | 主な書き方 |
|---|---|
| 部品の値を読む・書く | `ui.get("id")` / `ui.set("id", 値)` / `ui.set_items("id", [...])` |
| 入力内容をまとめて読む・書く | `ui.values()` → `{"name": "太郎", ...}` / `ui.set_values({...})` |
| ダイアログ | `ui.alert(...)` / `ui.confirm(...)`（はい・いいえ）/ `ui.ask_text(...)` / `ui.ask_open_file()` / `ui.ask_save_file()` |
| 画面の始まり・終わりの処理 | `def startup(ui):` / `def shutdown(ui):`（`False` を返すと閉じない） |
| 画面を閉じる | `ui.close()` |
| タイマー | `ui.every(ミリ秒, 関数)` / `ui.after(ミリ秒, 関数)` / `ui.cancel(関数)` |
| 時間のかかる処理を別スレッドで | `ui.run_in_thread(処理, done=終わったら呼ぶ関数)` |
| 別の画面を開く | `ui.open_modal("settings.json", data=...)`（閉じるまで待つ）/ `ui.open(...)` |

handlers の中でエラーが起きたときや、id の書き間違い（`on_gret` など）は、ダイアログで知らせます。
詳しい説明と例は **[docs/handlers.md](docs/handlers.md)**、実際のコードは [examples/](examples/) を見てください。

## 自分の Python プログラムから画面を出す

`hougan run` の代わりに `hougan.runner.run` を呼ぶと、値を渡して画面を出し、閉じたときの結果を受け取れます。

```python
from hougan.runner import run

result = run("screens/login.json", data={"user": "taro"})   # 画面を閉じるまで待つ
print(result)                                               # handlers の ui.close(結果) の結果（× で閉じたら None）
```

```python
# screens/login_handlers.py
def startup(ui):
    ui.set("user", ui.data["user"])                         # run の data は ui.data で読める

def on_ok(ui):
    ui.close(ui.values())                                   # これが run の戻り値になる
```

## 既存の tkinter アプリに画面を出す

`hougan.embed` を使うと、すでにある tkinter アプリの中に、方眼GUI で作った画面を出せます。
画面はいつもどおりレイアウトと handlers で動きます。

```python
import tkinter as tk
from hougan import embed

root = tk.Tk()                                              # 既存のアプリ

ui = embed.frame(root, "screens/search.json")               # ウィンドウの中に埋め込む（tk.Frame）
ui.root.pack(side="left")                                   # 置き方はアプリ側で決める

embed.window(root, "screens/log.json", done=print)          # 別ウィンドウで開く。閉じたら done(結果)
result = embed.modal(root, "screens/edit.json", data={"id": 3})   # 閉じるまで待ち、結果を受け取る

root.mainloop()
```

- `data` は handlers の `ui.data` で読め、handlers の `ui.close(結果)` の結果が `done(結果)` / `modal` の戻り値になる
- 埋め込んだ画面を片付けるときは `ui.close()`（`shutdown` を通る）。`master` ごと destroy してもよいが、
  そのときは `shutdown` と `done` は呼ばれない（タイマーは止まる）
- アプリ側のエラーの知らせ方（`report_callback_exception`）は変えない

## レイアウトファイル（JSON）

ふつうはエディタで作るので、直接書く必要はありません。中身は次の形です。

```json
{
  "title": "サンプル画面",
  "cell": 32,
  "panel": {
    "cols": 24, "rows": 14,
    "grow_cols": [10], "grow_rows": [5],
    "widgets": [
      { "id": "greet", "type": "button", "text": "あいさつ", "x": 7, "y": 0, "w": 3, "h": 1 }
    ]
  }
}
```

| 項目 | 意味 |
|---|---|
| `title` | ウィンドウのタイトル |
| `cell` | 1 マスの一辺（px、96dpi の画面での大きさ）。例: 32 なら 24×14 マスの画面は 768×448px。変えると配置はそのままで全体が拡大・縮小する。実行時は画面の DPI に合わせて拡大される（[上の説明](#高解像度の画面での大きさ)） |
| `panel.cols` / `panel.rows` | 画面の大きさ（マス） |
| `panel.grow_cols` / `panel.grow_rows` | 省略可。ウインドウを広げたとき伸びる列・行の番号（0 始まり）。省略すると大きさ固定 |
| `panel.widgets` | 置く部品の一覧 |
| `id` | 部品の名前。動作（`on_<id>`、`ui.get("id")` など）から呼ぶときに使う |
| `type` | 部品の種類（上の表の type） |
| `text` | 表示する文字や初期値 |
| `x` `y` `w` `h` | 左上の位置と大きさ（マス）。左上が (0, 0) |

パネルは中に自分の `panel` を、タブは `tabs: [{"title": ..., "panel": ...}]` を持ち、
中の部品の位置はそのパネルの左上からのマス数で書きます。

## ファイル構成

```
src/hougan/    本体
  cli.py         コマンド hougan（edit / run）の入り口
  core.py        レイアウトデータの扱い（読み書き・検査・ひな形づくり）
  editor.py      エディタ
  runner.py      実行側の入り口（screen / ui / widgets / errors に分かれている。分担は runner.py の冒頭）
  embed.py       既存の tkinter アプリに画面を出す入り口
examples/      サンプル（sample.json とその動作 sample_handlers.py。settings / about はそこから開く画面。
               widgets.json はラジオ・数値入力・スライダーと追加のイベントの見本、
               grow.json はウインドウを広げると伸びる画面と表の見本）
docs/          ドキュメント（handlers.md: 動作の書き方 / wsl2-setup.md: WSL2 の環境設定）
tests/         テスト
tools/         環境設定用の補助スクリプト
```

## 開発

```bash
uv run pytest          # テスト（画面が無い環境では、画面を使うテストはスキップ）
uv run ruff check .    # 静的チェック
uv run ruff format .   # コードの整形（README などの Markdown は対象外）
```

main への push と pull request では、GitHub Actions（`.github/workflows/ci.yml`）で
静的チェック・整形の確認と、Python 3.11〜3.15 それぞれでのテストが自動で実行されます。

手元で別の版のテストをするときは、いつもの `.venv` を変えないよう、別の場所に環境を作ります。

```bash
UV_PROJECT_ENVIRONMENT=/tmp/venv311 uv run --managed-python --python 3.11 pytest
```

## ライセンス

[MIT](LICENSE)
