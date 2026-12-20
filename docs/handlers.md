# handlers（動作）の書き方

エディタで置いた部品に、Python で動作をつけます。動作を書いたファイルを **handlers** と呼びます。

このページでは、基本（ファイルの置き場所・呼ばれる関数・エラーの知らせ方）を説明します。
機能ごとのくわしい説明は、次のページに分けてあります。

| ページ | 書いてあること |
|---|---|
| [部品を読み書きする](handlers-widgets.md) | 値の読み書き、使えなくする・隠す・カーソルを移す、入力チェック、ツールチップ |
| [キャンバスと自由枠](handlers-canvas.md) | キャンバスに描く・マウスで操作する、自由枠に tkinter の部品を置く |
| [画面とダイアログ](handlers-screens.md) | 画面を閉じる・閉じるときの確認・後片付け、別の画面を開く、ダイアログ、タイトルなど |
| [メニューとキー](handlers-menus.md) | メニューバー、右クリックメニュー、ショートカットキー |
| [タイマーと重い処理](handlers-threads.md) | 一定の時間ごとに呼ぶ、時間のかかる処理を別スレッドで動かす |

## はじめての handlers

名前を入れる入力欄（id: `name`）、ボタン（id: `greet`）、結果を出す表示欄（id: `result`）を置いた画面
`screen.json` に、動作をつけてみます。同じフォルダに `screen_handlers.py` を作り、次のように書きます。

```python
def startup(ui):                            # 画面ができた直後に 1 回呼ばれる
    ui.set("result", "名前を入れてください")


def on_greet(ui):                           # greet ボタンが押されたときに呼ばれる
    name = ui.get("name") or "名無し"        # id が name の入力欄の値を読む
    ui.set("result", f"こんにちは、{name}さん")  # id が result の表示欄に書く
```

- `on_<部品の id>` という名前の関数が、その部品を操作したときに呼ばれます
- `ui` は画面を読み書きする窓口です。`ui.get(id)` で値を読み、`ui.set(id, 値)` で書きます
- `uv run hougan run screen.json`（またはエディタで F5）で動かします

ひな形はエディタで作れます。部品を選んで「動作を書く」（Ctrl+E）を押すと、その部品の `on_<id>` が handlers に書き足されます。
例は [examples/screens/windows/windows_handlers.py](../examples/screens/windows/windows_handlers.py) です。

## handlers ファイル

- レイアウトと同じフォルダの `<レイアウト名>_handlers.py` を、自動で読み込む（例: `screen.json` → `screen_handlers.py`）。
  無ければ、同じフォルダの `handlers.py` を読む
- 別のファイルを使うときは `hougan run screen.json --handlers my_handlers.py` と書く
- エディタの「動作を書く」（Ctrl+E）と、編集メニューの「動作をまとめて書く（全部品）」は、ファイルが無ければ作り、
  既にある関数には手を付けない

エディタで部品の id を変えると、handlers の中の古い id を書き換えるか聞かれます。書き換えるのは次の 2 つだけです。

- 関数名 `on_<id>`（ほかの関数からの呼び出しも含む）
- `ui.get("id")` / `ui.set("id", ...)` / `ui.set_items` / `ui.items_of` / `ui.values` などの最初の引数の id。
  `ui.` で始まる呼び出しだけで、`u.set(...)` のように別の名前で書いた呼び出し、辞書のキー、ほかの文字列は変えない

新しい id の `on_<id>` が既にあるときは書き換えません。書き換えたあとは、レイアウトも保存してください
（元に戻す（Ctrl+Z）で id を戻しても、handlers は戻りません）。

### ファイルを分ける

handlers が長くなったら、画面に関係の無い処理（計算、ファイルの読み書きなど）を別のファイルに分けられます。
handlers と同じフォルダに .py を置き、`.py` を除いた名前で import します。

```python
# store.py（handlers と同じフォルダ）
ITEMS = []

def add(text):
    ITEMS.append(text)
    return len(ITEMS)
```

```python
# screen_handlers.py
import store

def on_add(ui):
    n = store.add(ui.get("name"))
    ui.set("count", f"{n} 件")
```

- handlers のフォルダは、Python でスクリプトを動かしたときと同じく、import の探し先の先頭に入る
- handlers は画面を開くたびに読み直す（グローバル変数は画面ごとに別）が、import したファイルは
  1 度だけ読まれ、どの画面からも同じものが使われる。画面の間で共有したいデータは、こちらに置ける
- 分けたファイルでエラーが起きたときも、そのファイルの何行目かを知らせる
- 別のフォルダの画面で、同じ名前のファイル（たとえばどちらも `store.py`）を使うと、先に読んだ方が使われる。
  名前を変えて避ける

## 呼ばれる関数

| 関数 | 呼ばれるとき | 戻り値 |
|---|---|---|
| `startup(ui)` | 画面ができた直後に 1 回 | なし |
| `on_<部品id>(ui)` | その部品を操作したとき（下の表） | なし |
| `shutdown(ui)` | × ボタンや `ui.close()` で閉じるとき | `False` を返すと閉じるのを取りやめる |
| `build_<部品id>(ui, frame)` | 自由枠の中身を作るとき（[自由枠](handlers-canvas.md#自由枠に好きな部品を置く)） | 中身の部品 |
| `on_<メニューの項目id>(ui)` | メニューの項目を選んだとき（[メニューとキー](handlers-menus.md)） | なし |
| `on_key_<キー>(ui)` | ショートカットキーを押したとき（例: `on_key_ctrl_s`。[メニューとキー](handlers-menus.md#メニューに無いショートカットキー)） | なし |

どれも省略できます。

### 部品ごとの on_<部品id>

| 部品（type） | `on_<部品id>` が呼ばれるとき |
|---|---|
| ボタン（button） | 押されたとき |
| 入力欄（entry） | Enter キーが押されたとき |
| チェック（checkbox） | チェックが切り替わったとき |
| 選択肢（combobox） | 項目が選ばれたとき |
| リスト（listbox） | 項目が選ばれたとき |
| 表（table） | 行が選ばれたとき |
| ツリー（tree） | 項目が選ばれたとき |
| ラジオ（radio） | 項目が選ばれたとき |
| 数値入力（spinbox） | 値が変わったとき（▲▼ を押した・Enter キーが押された） |
| スライダー（scale） | 動かしたとき（動かしている間ずっと呼ばれる） |
| 画像（image） | クリックされたとき |
| キャンバス（canvas） | マウスの左ボタンが押されたとき（[キャンバス](handlers-canvas.md)） |

ラベル・表示欄・複数行入力・進捗バー・パネル・タブは、操作しても `on_<部品id>` は呼ばれません（値の読み書きだけ）。
自由枠は `on_<部品id>` の代わりに `build_<部品id>` を書きます。

### 後ろに _change などを付ける関数

次の部品では、関数名の後ろに `_change` などを付けた関数も呼ばれます。

| 関数 | 部品 | 呼ばれるとき |
|---|---|---|
| `on_<部品id>_change(ui)` | 入力欄・複数行入力 | 文字が変わるたびに（Enter を待たない。入力中の絞り込みやチェックに） |
| `on_<部品id>_double(ui)` | リスト・表・ツリー・キャンバス | ダブルクリックされたとき（リスト・ツリーは項目、表は行。その前に、1 回目のクリックで `on_<部品id>` も呼ばれる。表の編集できるセルでは、呼ばれずに編集が始まる） |
| `on_<部品id>_drag(ui)` | キャンバス | 左ボタンを押したまま動かしたとき（動かしている間ずっと） |
| `on_<部品id>_release(ui)` | キャンバス | 左ボタンを離したとき |
| `on_<部品id>_right(ui)` | リスト・表・ツリー・キャンバス | 右ボタンが押されたとき（リスト・表・ツリーは、押した行・項目を選んでから呼ばれる） |
| `on_<部品id>_open(ui)` | ツリー | 使う人が項目を開いたとき（[開いたときに読む](handlers-widgets.md#開いたときに読む)） |
| `on_<部品id>_wheel(ui)` | キャンバス | ホイールが回されたとき |
| `on_<部品id>_move(ui)` | キャンバス | ボタンを押さずにマウスを動かしたとき |
| `on_<部品id>_edit(ui)` | 表 | 使う人がセルを書き換えたとき（[表のセルの編集](handlers-widgets.md#表のセルの編集)） |

- 関数が呼ばれるのは、人が操作したときだけ。`ui.set` で値を変えたときは、どの関数も呼ばれない。
  そのため `on_name_change` の中で `ui.set("name", ...)` としても、繰り返し呼ばれることはない
- 部品の id そのものが `xxx_change` のような名前なら、`on_xxx_change` はその部品の関数として扱う
- 使えない部品に付けると（`on_greet_change` など）、書き間違いとして警告する

## 早見表

`ui` でできることの一覧です。くわしくはリンク先を見てください。

| したいこと | 書き方 | ページ |
|---|---|---|
| 部品の値を読む・書く | `ui.get("id")` / `ui.set("id", 値)` | [部品](handlers-widgets.md#値を読み書きする) |
| 項目・表の行を入れ替える・番号で選ぶ | `ui.set_items("id", [...])` / `ui.items_of("id")` / `ui.select_index("id", 0)` | [部品](handlers-widgets.md#項目のある部品選択肢リストラジオ表) |
| 表を並べ替える（見出しを押したのと同じ） | `ui.sort("id", "値段")` / `ui.sort("id", None)` / `ui.sorted_by("id")` | [部品](handlers-widgets.md#表の並べ替え) |
| 表のセルの編集を読む・セルを書き換える | `ui.edited("id")` → `(行, 列)` / `ui.set_cell("id", 行, 列, 値)` | [部品](handlers-widgets.md#表のセルの編集) |
| ツリーの項目を入れる・開く・消す | `ui.set_items("id", [("親", ["子"])])` / `ui.tree("id").open([...])` / `.remove()` | [部品](handlers-widgets.md#ツリー) |
| 入力内容をまとめて読む・書く | `ui.values()` → `{"name": "太郎", ...}` / `ui.set_values({...})` | [部品](handlers-widgets.md#まとめて読み書きする) |
| 使えなくする・隠す・カーソルを移す | `ui.disable("id")` / `ui.enable("id")` / `ui.hide("id")` / `ui.show("id")` / `ui.focus("id")` | [部品](handlers-widgets.md#使えなくする隠すカーソルを移す) |
| 入力チェック | `ui.check()` / `ui.check_errors()` / `ui.set_check("id", required=True)` | [部品](handlers-widgets.md#入力チェック) |
| 色を変える | `ui.set_color("id", bg="#ffeecc", fg="red")` / `ui.set_color("id", fg="")`（レイアウトの色に戻す） | [部品](handlers-widgets.md#色を変える) |
| 文字の大きさ・太字を変える | `ui.set_font("id", size=14, bold=True)` / `ui.set_font("id", size="", bold="")`（レイアウトの見え方に戻す） | [部品](handlers-widgets.md#文字の大きさ太字を変える) |
| ツールチップ（マウスを当てたときの説明） | `ui.set_tip("id", "説明")` / `ui.set_tip("id")`（外す） | [部品](handlers-widgets.md#ツールチップ) |
| キャンバスに描く | `cv = ui.canvas("id")` → `cv.line(...)` / `cv.rect(...)` など | [キャンバス](handlers-canvas.md#キャンバスに描く) |
| 自由枠の中身を取り出す | `ui.custom("id")` | [キャンバス](handlers-canvas.md#自由枠に好きな部品を置く) |
| 画面を閉じる | `ui.close()` / `ui.close(結果)` | [画面](handlers-screens.md#画面を閉じる) |
| 閉じるときに確認する | `ui.confirm_close()` / `ui.confirm_close(save=保存する関数)` / `ui.confirm_close(False)` | [画面](handlers-screens.md#閉じるときの確認) |
| 閉じたときの後片付け | `ui.on_close(関数)` / `ui.remove_on_close(関数)` | [画面](handlers-screens.md#閉じたときの後片付け) |
| 別の画面を開く | `ui.open_modal("settings.json", data=...)`（閉じるまで待つ）/ `ui.open(...)` | [画面](handlers-screens.md#別の画面を開く) |
| パネルに別の画面を埋め込む（パーツ） | `ui.part("id")` / `ui.part("id").call("関数名")` / パーツから `ui.emit("名前")` | [画面](handlers-screens.md#パネルに別の画面を埋め込むパーツ) |
| ダイアログ | `ui.alert(...)` / `ui.confirm(...)` / `ui.ask_text(...)` / `ui.ask_int(...)` / `ui.ask_open_file()` など | [画面](handlers-screens.md#ダイアログ) |
| タイトルを変える・ブラウザで開く | `ui.set_title("...")` / `ui.open_url("https://...")` | [画面](handlers-screens.md#ウィンドウとそのほか) |
| クリップボードにコピー・貼り付け | `ui.copy_text("...")` / `ui.paste_text()` | [画面](handlers-screens.md#ウィンドウとそのほか) |
| メニューの項目・ショートカットキー | `def on_<項目id>(ui):` / `def on_key_ctrl_s(ui):` | [メニュー](handlers-menus.md) |
| ある部品にカーソルがあるときのキー | `ui.bind_key("id", "Delete", 関数)` / `ui.unbind_key(...)` / `ui.focused()` | [メニュー](handlers-menus.md#部品ごとのキー) |
| 右クリックメニューを出す | `ui.popup("メニューのid")` | [メニュー](handlers-menus.md#右クリックメニュー) |
| 一定の時間ごとに呼ぶ | `ui.every(ミリ秒, 関数)` / `ui.after(ミリ秒, 関数)` / `ui.cancel(関数)` | [タイマー](handlers-threads.md#タイマー) |
| 時間のかかる処理を別スレッドで | `ui.run_in_thread(処理, done=終わったら呼ぶ関数)` / `ui.post(...)` | [タイマー](handlers-threads.md#重い処理別スレッド) |

## エラーと書き間違い

handlers の中でエラーが起きると、ダイアログで知らせます（同じ文と、詳しいトレースバックがターミナルにも出ます）。
どの関数で、handlers ファイルの何行目で、なぜ起きたかを書きます。

```text
on_add でエラーが起きました。

場所: todo_handlers.py の 25 行目
    tasks.append(taks)

原因: 'taks' という名前がありません（もしかして 'tasks'？）。打ち間違い、定義する前に使った、import を忘れた、などが考えられます
（Python のメッセージ: NameError: name 'taks' is not defined）

詳しくはターミナルを見てください。
```

- **場所**: エラーが hougan や Python の中で起きたときも（`ui.get` に無い id を渡した、など）、それを呼んだあなたの行を指します
- **原因**: よくあるエラー（名前や属性の打ち間違い、`None` に `.` を使った、文字と数を `+` でつないだ、範囲の外の番号、
  0 で割った、数にできない文字を `int()` に渡した、`def on_xxx(ui):` の `ui` を書き忘れた、文法の誤り など）は、
  日本語で説明し、直し方の手がかりを付けます。打ち間違いには「もしかして」の候補を出します
- **Python のメッセージ**: 英語の元のメッセージです。説明でわからないときは、これで検索してください

| エラーが起きた場所 | その後 |
|---|---|
| `on_<id>` / `startup` / `done` / `ui.post` した関数 | 画面は動き続ける |
| 繰り返しのタイマー | そのタイマーは止まる（ダイアログが出続けないように） |
| `ui.run_in_thread` の処理 | `done` は呼ばれない |
| `shutdown` | 閉じられなくならないよう、知らせたうえで閉じる |
| handlers ファイルの読み込み（文法エラーなど） | 動作なしで画面だけ出す |

書き間違いも、画面を開くときに警告で知らせます。警告が出ても、画面はそのまま動きます。
エディタで保存したときにも、同じことを調べて知らせます（[エディタの使い方](editor.md#動作を書く動かす)）。

- レイアウトに無い id を指す `on_<id>`。似た id があれば候補も出す
  （例: 「on_gret: id 'gret' の部品がレイアウトにありません（もしかして 'greet'？）」）
- 表示欄やラベルのように、操作しても呼ばれない部品を指す `on_<id>`
  （例: 「on_result: 'result' は表示欄なので、操作しても呼ばれません」）
- メニューの項目を指す `on_<id>_change` や、読めないキーの `on_key_<キー>`
  （例: 「on_key_hyper_x: キー 'hyper+x' の 'hyper' が読めません」）
- レイアウトそのものの問題（部品の重なり・はみ出しなど）

`on_` で始まる関数は、すべて部品の動作として扱います。部品と関係ない補助関数には、`on_` で始まる名前を付けないでください。

`ui` のメソッドの使い方を間違えたときは、エラーになります。

- レイアウトに無い id を指定した: 「id 'reslt' の部品はレイアウトにありません（もしかして 'result'？）」（`KeyError` の一種）
- パネル・タブのように値を持たない部品に `ui.get` / `ui.set` を使った:
  「'side' はパネルなので値を持ちません（ui.get は使えません）。中の部品の id を指定してください」（`TypeError` の一種）
