# サンプル

サンプルは、目的ごとのフォルダ（分類）に分かれています。

| 分類 | 中身 |
|---|---|
| [tutorial](#tutorial-チュートリアル) | [チュートリアル](../docs/tutorial.md) で作る ToDo 帳と、[チュートリアル 2](../docs/tutorial-notes.md) で作るノートの完成形 |
| [apps](#apps-小さなアプリ) | 小さなアプリ。1 本のアプリが、どう組み立ててあるかをまるごと読める |
| [widgets](#widgets-部品の使い方) | 部品の使い方 |
| [canvas](#canvas-キャンバス) | キャンバスに描く・マウスで図形を扱う |
| [screens](#screens-画面の作り) | 別の画面を開く・重い処理・広げられる画面・パネルに別のファイルを埋め込む（パーツ）など、画面全体の作り |

どれも `<分類>/<名前>/<名前>.json`（画面）と `<名前>_handlers.py`（動作）の組です。
リポジトリのフォルダで、次のように動かします。

```bash
uv run hougan run examples/tutorial/todo/todo.json     # 動かす
uv run hougan edit examples/tutorial/todo/todo.json    # エディタで開く（どう作ってあるかを見る）
```

初めての人は、[チュートリアル](../docs/tutorial.md) で ToDo 帳を 1 から作り、次に apps の電卓・ストップウォッチを読むのがおすすめです。
ツリー・右クリックメニュー・キーを使うなら、[チュートリアル 2](../docs/tutorial-notes.md) でノートを作ります。

## tutorial: チュートリアル

| サンプル | 試せること |
|---|---|
| [todo](tutorial/todo/)<br><img src="../docs/images/examples/todo.png" alt="todo の画面" width="240"> | ToDo 帳。やることを追加し、完了にする・消す。リストの読み書き、ボタンを使える・使えないにする、JSON のファイルに保存して次に開いたときに読み込む。[チュートリアル](../docs/tutorial.md) の完成形 |
| [notes](tutorial/notes/)<br><img src="../docs/images/examples/notes.png" alt="notes の画面" width="240"> | 分類付きのノート。ツリーに分類とメモを出し、選んだメモの本文を書く。右クリックメニューや Delete・F2 キーで、作る・名前を変える・消す。[チュートリアル 2](../docs/tutorial-notes.md) の完成形 |

## apps: 小さなアプリ

上ほどやさしく、下ほど多くの機能を使います。

| サンプル | 試せること |
|---|---|
| [calc](apps/calc/)<br><img src="../docs/images/examples/calc.png" alt="calc の画面" width="240"> | 電卓。ボタンをたくさん並べて、押した順に計算する（小数は Decimal で計算する）。Ctrl+C / Ctrl+V で数をコピー・貼り付け |
| [stopwatch](apps/stopwatch/)<br><img src="../docs/images/examples/stopwatch.png" alt="stopwatch の画面" width="240"> | ストップウォッチ。タイマー（`ui.every`）で表示を進め、動いているかどうかでボタンを切り替える。ラップ |
| [memo](apps/memo/)<br><img src="../docs/images/examples/memo.png" alt="memo の画面" width="240"> | メモ帳。メニューバーとショートカットキー、ファイルを開く・保存するダイアログ、閉じるときの確認（保存していなければ聞く） |
| [layout](apps/layout/)<br><img src="../docs/images/examples/layout.png" alt="layout の画面" width="240"> | hougan の部品と API だけで作った、小さなレイアウトエディタ。方眼にボタン・ラベル・入力欄などを置いて動かし、hougan のレイアウト（JSON）として保存する。保存したファイルは `hougan run` で動かせる。キャンバスのマウス操作・右クリックメニュー・メニューバー・閉じるときの確認・別の画面を開く、をまとめて使う。元に戻す・やり直す、部品のコピー・貼り付け（クリップボード）、見出し付きのパネルもある |
| [files](apps/files/)<br><img src="../docs/images/examples/files.png" alt="files の画面" width="240"> | ファイルの一覧。フォルダの中身をツリーで出し（開いたときに読む・アイコン付き）、右クリックや Delete・F2 キーで、ファイルを作る・名前を変える・消す。項目に値（フルパス）を持たせる。練習用のファイルを一時フォルダに作って、それだけを扱う |

## widgets: 部品の使い方

| サンプル | 試せること |
|---|---|
| [inputs](widgets/inputs/)<br><img src="../docs/images/examples/inputs.png" alt="inputs の画面" width="240"> | 入力する部品。ラジオ・数値入力・スライダー・複数行の文字と、入力中（`_change`）・ダブルクリック（`_double`）のイベント |
| [image](widgets/image/)<br><img src="../docs/images/examples/image.png" alt="image の画面" width="240"> | 画像の部品（差し替え・クリック）と、ブラウザでページを開く `ui.open_url`。画像は `images/` に置いてある |
| [custom](widgets/custom/)<br><img src="../docs/images/examples/custom.png" alt="custom の画面" width="240"> | 自由枠（中身を tkinter で自由に作る部品）。時計と、星の評価の部品 |

表（テーブル）は [screens/resize](screens/resize/)、タブとパネルは [screens/windows](screens/windows/) にあります。

## canvas: キャンバス

| サンプル | 試せること |
|---|---|
| [paint](canvas/paint/)<br><img src="../docs/images/examples/paint.png" alt="paint の画面" width="240"> | キャンバスにマウスで絵を描く（色・太さ・スタンプ） |
| [shapes](canvas/shapes/)<br><img src="../docs/images/examples/shapes.png" alt="shapes の画面" width="240"> | キャンバスの図形をマウスで扱う。押して選ぶ（Shift・Ctrl で足す）・範囲で選ぶ・ドラッグで動かす・右クリックメニュー（塗る・手前へ・消すなど）・ホイールで大きさを変える・ダブルクリックで文字を書き換える・Delete キーで消す |

## screens: 画面の作り

| サンプル | 試せること |
|---|---|
| [windows](screens/windows/)<br><img src="../docs/images/examples/windows.png" alt="windows の画面" width="240"> | 別の画面を開く（`settings.json` はモーダル、`about.json` は非モーダルで開かれる側。`settings.json` は入力チェックの例でもある）。重い処理を別スレッドで動かす・進捗バー・入力内容をまとめて保存して読み込む・閉じるときに確かめる（`shutdown`）。タブとパネルもある |
| [resize](screens/resize/)<br><img src="../docs/images/examples/resize.png" alt="resize の画面" width="240"> | ウィンドウを広げると伸びる画面と、表（テーブル）の絞り込み・列の幅と寄せ方 |
| [ledger](screens/ledger/)<br><img src="../docs/images/examples/ledger.png" alt="ledger の画面" width="240"> | 家計簿。収入と支出のパネルに、同じ `tally.json` をパーツとして埋め込む（見出しはパネルの `data` で変える）。パーツの合計が変わったら `ui.emit` で知らせ、「全部消す」は `ui.part(...).call` でパーツの関数を呼ぶ。パーツの中だけで効くキー（Ctrl+D で最後の金額を消す） |

## やりたいこと別

| やりたいこと | サンプル |
|---|---|
| ボタンを押したら、入力欄の値を読んで表示する | [tutorial/todo](tutorial/todo/)・[apps/calc](apps/calc/) |
| リストに足す・消す・選んだ項目を読む | [tutorial/todo](tutorial/todo/) |
| ボタンを使える・使えないにする | [tutorial/todo](tutorial/todo/)・[apps/stopwatch](apps/stopwatch/) |
| データをファイルに保存して、次に開いたときに読み込む | [tutorial/todo](tutorial/todo/)・[screens/windows](screens/windows/)（`ui.values` / `ui.set_values`） |
| 一定の間隔で何かする（タイマー） | [apps/stopwatch](apps/stopwatch/)・[screens/windows](screens/windows/)（起動時の進捗バー） |
| 時間のかかる処理の間も、画面を固まらせない | [screens/windows](screens/windows/)（`ui.run_in_thread`） |
| 別の画面を開いて、結果を受け取る | [screens/windows](screens/windows/)（`ui.open_modal`・`ui.open`） |
| メニューバー・ショートカットキーを付ける | [apps/memo](apps/memo/)・[apps/layout](apps/layout/) |
| 右クリックメニューを出す | [tutorial/notes](tutorial/notes/)・[canvas/shapes](canvas/shapes/)・[apps/layout](apps/layout/)・[apps/files](apps/files/) |
| 閉じるときに「保存しますか？」と聞く | [apps/memo](apps/memo/)・[apps/layout](apps/layout/) |
| 入力が正しいか確かめる（必須・文字数） | [screens/windows](screens/windows/) の `settings.json` |
| ウィンドウを広げたら、部品も大きくする | [screens/resize](screens/resize/)・[tutorial/todo](tutorial/todo/) |
| 表に出して絞り込む・列見出しを押して並べ替える | [screens/resize](screens/resize/) |
| フォルダのような、階層のある項目を出す（ツリー） | [tutorial/notes](tutorial/notes/)・[apps/files](apps/files/) |
| ある部品にカーソルがあるときのキー（Delete で消す、など） | [tutorial/notes](tutorial/notes/)・[apps/files](apps/files/) |
| ほかのアプリとの間で、文字をコピー・貼り付けする | [apps/calc](apps/calc/)・[apps/layout](apps/layout/)（`ui.copy_text`・`ui.paste_text`） |
| 元に戻す（Ctrl+Z）・やり直す（Ctrl+Y） | [apps/layout](apps/layout/) |
| 部品を見出し付きの枠でまとめる | [apps/layout](apps/layout/)（パネルの文字が見出しになる） |
| 画像を出す・差し替える | [widgets/image](widgets/image/) |
| マウスで描く・図形を動かす | [canvas/paint](canvas/paint/)・[canvas/shapes](canvas/shapes/)・[apps/layout](apps/layout/) |
| hougan に無い部品を tkinter で作る | [widgets/custom](widgets/custom/) |
| 画面の一部を別のファイルに分けて、使い回す（パーツ） | [screens/ledger](screens/ledger/)（`ui.part`・`ui.emit`・パネルの `data`。作り方は [チュートリアル 3](../docs/tutorial-parts.md)） |

## サンプルを足すときは

- 目的に合う分類の下に `<名前>/` を作り、`<名前>.json` と `<名前>_handlers.py` を置く。画像などもそのフォルダに置く。
  どの分類にも合わないときは、分類を足す（この README と、リポジトリの README.md の表にも足す）
- この README の表（「やりたいこと別」も）と、リポジトリの README.md の表に足す
- `tests/test_ui.py` の `test_examples_have_no_problem` が、`examples/*/*/*.json` のどれもレイアウトの問題も
  handlers の書き間違いも無いことを確かめる。動きのテストは、使っている機能のテストのファイル（`tests/test_canvas.py` など）に足す
