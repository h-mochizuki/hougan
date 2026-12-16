# handlers（動作）の書き方

レイアウト（JSON）で置いた部品に、Python で動作をつけるための説明。
例は [examples/sample/sample_handlers.py](../examples/sample/sample_handlers.py)。

## 早見表

| 機能 | 主な書き方 | 説明 |
|---|---|---|
| 部品の値を読む・書く | `ui.get("id")` / `ui.set("id", 値)` / `ui.set_items("id", [...])` | [3](#3-部品の値を読み書きする) |
| 入力内容をまとめて読む・書く | `ui.values()` → `{"name": "太郎", ...}` / `ui.set_values({...})` | [3](#3-部品の値を読み書きする) |
| 入力チェック | `ui.check()`（合わなければ知らせて `False`）/ `ui.check_errors()` / `ui.set_check("id", required=True)` | [3](#入力チェック) |
| ツールチップ（マウスを当てたときの説明） | `ui.set_tip("id", "説明")` / `ui.set_tip("id")`（外す） | [3](#ツールチップ) |
| 使えなくする・隠す・カーソルを移す | `ui.disable("id")` / `ui.enable("id")` / `ui.hide("id")` / `ui.show("id")` / `ui.focus("id")` | [3](#使えなくする隠すカーソルを移す) |
| 画面の始まり・終わりの処理 | `def startup(ui):` / `def shutdown(ui):`（`False` を返すと閉じない） | [2](#2-呼ばれる関数) |
| 画面を閉じる | `ui.close()` | [4](#4-画面を閉じる) |
| 閉じたときの後片付け | `ui.on_close(関数)` / `ui.remove_on_close(関数)` | [4](#閉じたときの後片付け) |
| 閉じるときに確認する | `ui.confirm_close()` / `ui.confirm_close(False)` / `ui.confirm_close(save=保存する関数)` | [4](#閉じるときの確認) |
| タイマー | `ui.every(ミリ秒, 関数)` / `ui.after(ミリ秒, 関数)` / `ui.cancel(関数)` | [5](#5-タイマー) |
| 時間のかかる処理を別スレッドで | `ui.run_in_thread(処理, done=終わったら呼ぶ関数)` | [6](#6-重い処理別スレッド) |
| 別の画面を開く | `ui.open_modal("settings.json", data=...)`（閉じるまで待つ）/ `ui.open(...)` | [9](#9-別の画面を開く) |
| ダイアログ | `ui.alert(...)` / `ui.confirm(...)` / `ui.ask_yes_no_cancel(...)` / `ui.ask_text(...)` / `ui.ask_open_file()` / `ui.ask_save_file()` | [10](#10-ダイアログ) |
| ブラウザでページを開く | `ui.open_url("https://...")` | [7](#7-その他) |
| メニューバー・ショートカットキー | `def on_<項目id>(ui):` / `def on_key_ctrl_s(ui):` | [11](#11-メニューバーとショートカットキー) |
| 右クリックメニューを出す | `ui.popup("メニューのid")` | [11](#右クリックメニュー) |

handlers の中でエラーが起きたときや、id の書き間違い（`on_gret` など）は、ダイアログで知らせます（[8](#8-エラーと書き間違い)）。

## 1. handlers ファイル

- レイアウトと同じフォルダの `<レイアウト名>_handlers.py` を自動で読み込む
  （例: `screen.json` → `screen_handlers.py`）。無ければ同じフォルダの `handlers.py`
- 別のファイルを使うときは `hougan run screen.json --handlers my_handlers.py`
- ひな形はエディタで作れる（部品を選んで「動作を書く」/ Ctrl+E、編集メニューの「動作をまとめて書く（全部品）」）。
  ファイルが無ければ作り、既にある関数には手を付けない
- エディタで部品の id を変えると、handlers の中の古い id を書き換えるか聞かれる。書き換えるのは次の 2 つだけ
  - 関数名 `on_<id>`（ほかの関数からの呼び出しも含む）
  - `ui.get("id")` / `ui.set("id", ...)` / `ui.set_items` / `ui.items_of` / `ui.values` の最初の引数の id
    （`ui.` で始まる呼び出しだけ。`u.set(...)` のように別の名前で書いた呼び出し、辞書のキー、ほかの文字列は変えない）

  新しい id の `on_<id>` が既にあるときは書き換えない。書き換えたあとは、レイアウトも保存すること
  （元に戻す（Ctrl+Z）で id を戻しても、handlers は戻らない）

## 2. 呼ばれる関数

| 関数 | 呼ばれるとき | 戻り値 |
|---|---|---|
| `on_<部品id>(ui)` | その部品を操作したとき（下の表） | なし |
| `build_<部品id>(ui, frame)` | 自由枠の中身を作るとき（画面の部品がそろったあと、`startup` の前に 1 回） | 任意（下の「自由枠」） |
| `on_<メニューの項目id>(ui)` | メニューの項目を選んだとき（項目に付けたキーを押したときも） | なし |
| `on_key_<キー>(ui)` | ショートカットキーを押したとき（例: `on_key_ctrl_s`。[11](#11-メニューバーとショートカットキー)） | なし |
| `startup(ui)` | 画面ができた直後に 1 回 | なし |
| `shutdown(ui)` | × ボタンや `ui.close()` で閉じるとき | `False` を返すと閉じるのを取りやめる |

どれも省略できる。`ui` は画面を読み書きするための窓口（3 以降）。

`on_<部品id>` が呼ばれる部品とタイミング:

| 部品（type） | 呼ばれるとき |
|---|---|
| ボタン（button） | 押されたとき |
| 入力欄（entry） | Enter キーが押されたとき |
| チェック（checkbox） | チェックが切り替わったとき |
| 選択肢（combobox） | 項目が選ばれたとき |
| リスト（listbox） | 項目が選ばれたとき |
| 表（table） | 行が選ばれたとき |
| ラジオ（radio） | 項目が選ばれたとき |
| 数値入力（spinbox） | 値が変わったとき（▲▼ を押した・Enter キーが押された） |
| スライダー（scale） | 動かしたとき（動かしている間ずっと呼ばれる） |
| 画像（image） | クリックされたとき |
| キャンバス（canvas） | マウスの左ボタンが押されたとき（[キャンバスに描く](#キャンバスに描く)） |

ラベル・表示欄・複数行入力・進捗バー・パネル・タブは、操作しても `on_<部品id>` は呼ばれない（値の読み書きだけ）。
自由枠は `on_<部品id>` の代わりに `build_<部品id>` を書く。

さらに、次の部品では関数名の後ろに `_change` / `_double` などを付けた関数も呼ばれる:

| 関数 | 部品 | 呼ばれるとき |
|---|---|---|
| `on_<部品id>_change(ui)` | 入力欄・複数行入力 | 文字が変わるたびに（Enter を待たない。入力中の絞り込みやチェックに） |
| `on_<部品id>_double(ui)` | リスト・表・キャンバス | ダブルクリックされたとき（リストは項目、表は行。その前に、1 回目のクリックで `on_<部品id>` も呼ばれる） |
| `on_<部品id>_drag(ui)` | キャンバス | マウスの左ボタンを押したまま動かしたとき（動かしている間ずっと） |
| `on_<部品id>_release(ui)` | キャンバス | マウスの左ボタンを離したとき |
| `on_<部品id>_right(ui)` | キャンバス | マウスの右ボタンが押されたとき |
| `on_<部品id>_wheel(ui)` | キャンバス | マウスのホイールが回されたとき |
| `on_<部品id>_move(ui)` | キャンバス | ボタンを押さずにマウスを動かしたとき |

- `ui.set` で値を変えたときは、どの関数も呼ばれない（呼ばれるのは人が操作したときだけ）。
  そのため `on_name_change` の中で `ui.set("name", ...)` としても、繰り返し呼ばれることはない
- 部品の id そのものが `xxx_change` のような名前なら、`on_xxx_change` はその部品の関数として扱う
- `_change` を使えない部品に付けると（`on_greet_change` など）、書き間違いとして警告する

```python
def startup(ui):
    ui.set("result", "準備できました")      # 初期データの読み込みなど


def on_greet(ui):
    name = ui.get("name") or "名無し"
    ui.set("result", f"こんにちは、{name}さん")


def shutdown(ui):
    return True                             # 保存・後片付けなど。False なら閉じない
```

## 3. 部品の値を読み書きする

| メソッド | 説明 |
|---|---|
| `ui.get(id)` | 部品の値を読む |
| `ui.set(id, 値)` | 部品の値を書く |
| `ui.set_items(id, [...])` | 選択肢・リスト・ラジオの項目、表の行を入れ替える |
| `ui.items_of(id)` | 選択肢・リスト・ラジオの項目、表の行を読む（リストで返る） |
| `ui.selected_index(id)` | リスト・表で選ばれている項目（行）の番号（0 始まり）。選ばれていなければ `None`。ほかの部品ではエラー |
| `ui.values()` | 入力する部品（入力欄・複数行入力・チェック・選択肢・リスト・表・ラジオ・数値入力・スライダー）の値を `{id: 値}` でまとめて読む。`ui.values("a", "b")` のように id を指定すると、その部品だけ（表示欄なども可） |
| `ui.set_values({id: 値, ...})` | 値をまとめて書く。`ui.values()` の結果をそのまま戻せる |

部品ごとの値:

| 部品 | `ui.get` で返る値 | `ui.set` でできること |
|---|---|---|
| ラベル / ボタン | 表示している文字 | 表示する文字を変える |
| 入力欄 / 表示欄 | 入っている文字 | 文字を入れる（数値なども文字にして入れる） |
| 複数行入力 | 入っている文字（改行を含む） | 文字を入れる |
| チェック | `True` / `False` | チェックを付ける / 外す |
| 選択肢 | 選ばれている文字 | 表示する文字を変える（選択肢に無い文字も表示される） |
| リスト | 選ばれている項目の文字（選ばれていなければ `""`） | 同じ文字の項目を選ぶ（無ければ選択なし） |
| 表 | 選ばれている行（文字のリスト。選ばれていなければ `[]`） | 行番号（0 始まり）ならその行、行（`["001", "りんご"]` など）なら同じ値の最初の行を選ぶ（無ければ選択なし） |
| ラジオ | 選ばれている項目の文字 | 同じ文字の項目を選ぶ |
| 数値入力 | 整数（空など、数になっていなければ `None`） | 値を変える（小数は四捨五入、範囲外は範囲に収める） |
| スライダー | 整数 | 値を変える（小数は四捨五入、範囲外は範囲に収める） |
| 進捗バー | 0〜100 の整数 | 値を変える（小数は四捨五入、範囲外は 0〜100 に収める） |
| 画像 | 出している画像のファイル名（レイアウトや `ui.set` で指定したまま） | 画像を差し替える（`""` なら何も出さない。読めなければエラー） |
| パネル / タブ | 使えない（値を持たない。エラーになる） | 使えない（エラーになる） |

- 初期値はレイアウトの `text`。チェックは外れた状態、選択肢とラジオは先頭の項目、リストは選択なし、進捗バーは 0、
  数値入力とスライダーは最小値で始まる
- 数値入力・スライダーの `text` は「最小,最大」（例: `1,10`。省略や読めないときは `0,100`）。数値入力には整数しか打てない
- ラジオは、高さ（マス）が項目の数以上あれば縦に、そうでなければ横に並ぶ
- 画像の `text` は画像のファイル名（レイアウトのファイルからの相対パスでもよい）。読めるのは PNG・GIF（JPEG は読めないので、PNG に変換する）。
  枠に収まるように拡大・縮小して真ん中に出す（ウィンドウを広げると大きくなる）。tkinter の画像は滑らかには拡大・縮小できないので、
  拡大すると角ばって見える。大きく出すなら、大きめに作った画像を縮めて出す方がきれい。
  レイアウトの画像が読めないときは、部品に「画像を読めません」と出す。例は examples/image/image_handlers.py（`uv run hougan run examples/image/image.json`）
- スライダーは高さが 2 マス以上あると、つまみの上に値を表示する
- `ui.set_items` / `ui.items_of` は選択肢・リスト・ラジオ・表だけ。ほかの部品では何もしない / `[]` を返す
- 表の `text` は列見出し（例: `コード,名前`）。行は `ui.set_items("tbl", [["001", "りんご"], ["002", "みかん"]])` のように、
  1 行を値のリストにして入れる（値は文字にして入る。1 列だけなら `["りんご", "みかん"]` のように文字だけでもよい）。
  `ui.items_of` は行を文字のリストのリストで返す。列は表の幅に合わせて伸び縮みし、行が多ければスクロールバーが出る
- 選ばれている行を書き換えたり消したりするには、`ui.selected_index("tbl")` で番号を調べて、
  `ui.items_of` で読んだ行を直してから `ui.set_items` で入れ直す
- `ui.set_items` で項目を入れ替えると、リストと表の選択は外れる。選択肢は表示中の文字がそのまま残る。
  ラジオは選ばれていた項目が無くなれば先頭の項目を選ぶ
- 例は examples/widgets/widgets_handlers.py（`uv run hougan run examples/widgets/widgets.json`）。
  表の例は examples/grow/grow_handlers.py（`uv run hougan run examples/grow/grow.json`）
- `ui.values()` の結果は JSON に保存でき、読み込んだものを `ui.set_values` で戻せる（例は examples/sample/sample_handlers.py の `on_sb4` / `on_sb5`）。
  `ui.open_modal` で開いた画面から `ui.close(ui.values())` のように入力内容を返すのにも使える

### 使えなくする・隠す・カーソルを移す

| メソッド | 説明 |
|---|---|
| `ui.disable(id)` | 部品を使えなくする（灰色になり、押せない・入力できない・選べない） |
| `ui.enable(id)` | 使えるように戻す。`ui.enable(id, 条件)` のように書くと、条件が真なら使える・偽なら使えない |
| `ui.is_enabled(id)` | 使えるなら `True` |
| `ui.hide(id)` | 部品を隠す（置いてあった場所は空く。ほかの部品は動かない） |
| `ui.show(id)` | 隠した部品を元の位置に出す。`ui.show(id, 条件)` のように書くと、条件が真なら出す・偽なら隠す |
| `ui.is_shown(id)` | 出ているなら `True`（外側のパネル／タブを隠しているときは `False`） |
| `ui.focus(id)` | 部品にカーソル（キーボードの入力先）を移す。タブの中の部品なら、そのタブを開く。パネルには使えない |

- `id` の代わりに `["run", "clear"]` のように id のリストを渡すと、まとめて変えられる（`ui.focus` 以外）
- パネル／タブを指定すると、中の部品（入れ子の中も）すべてが変わる。
  パネルを `ui.enable` すると、中で個別に `ui.disable` していた部品も使えるようになる
- 使えなくしたり隠したりした部品も、`ui.get` / `ui.set` / `ui.set_items` はそのまま使える
- 表を使えなくすると、クリックで行を選べなくなる（見た目はあまり変わらない）

```python
def on_agree(ui):                                 # チェックを入れたときだけ「送信」を押せる
    ui.enable("send", ui.get("agree"))

def on_detail(ui):                                # チェックを入れたときだけ詳しい欄を出す
    ui.show("detail_panel", ui.get("detail"))

def on_send(ui):
    if not ui.get("name"):
        ui.alert("名前を入れてください")
        ui.focus("name")                          # 名前の欄にカーソルを戻す
        return
    ...
```

時間のかかる処理の間ボタンを押せなくする例は examples/sample/sample_handlers.py の `on_sb1`
（`ui.disable` して、`done` で `ui.enable` する）。`work` でエラーが起きると `done` は呼ばれないので、
そのときも戻したいなら、`work` の中でエラーを受け止めて `done` に知らせる。

### 入力チェック

入力欄などに「必須」「整数だけ」「20 文字まで」といった決まりを付けておき、まとめて確かめられます。
決まりは、エディタで部品を選んで「入力チェック...」から付けます（[エディタの使い方](editor.md#入力チェック)）。

```python
def on_ok(ui):
    if not ui.check():          # 合わない欄があれば、理由の一覧を出して False（欄の枠も赤くなる）
        return
    save(ui.values())
```

| メソッド | 説明 |
|---|---|
| `ui.check(*ids, alert=True)` | 決まりに合うかを確かめ、すべて合えば `True`。合わない欄は枠を赤くし、`alert=True` なら理由の一覧を出して、最初の欄にカーソルを移す。`ids` を省略すると、決まりのある部品すべて |
| `ui.check_errors(*ids)` | 合わない部品を `{id: 理由の文}` で返す（画面は変えない。理由を自分で表示欄に出すときなど） |
| `ui.set_check(id, 決まり)` | 決まりを変える。`ui.set_check("phone", required=True)` や `ui.set_check("phone", {"max_len": 13})` のように書く。`ui.set_check("phone")` で外す |

決まりの種類（`ui.set_check` やレイアウトの `check` での名前）:

| 名前 | 意味 | 使える部品 |
|---|---|---|
| `required` | 必須（空や空白だけにできない） | 入力欄・複数行入力・選択肢・数値入力 |
| `kind` | 種類: `"int"`（整数）・`"number"`（数）・`"alnum"`（半角の英数字）・`"email"`（メールアドレス）。全角の数字も受け付ける | 入力欄 |
| `min` / `max` | 最小値・最大値（`kind` が `int` か `number` のとき） | 入力欄 |
| `min_len` / `max_len` | 最小・最大の文字数 | 入力欄・複数行入力 |
| `pattern` | 形（正規表現。値の全体が合うこと）。例: `r"\d{3}-\d{4}"`（郵便番号） | 入力欄・複数行入力 |
| `name` | エラーの文に使う名前（省略すると、左隣かすぐ上のラベルの文字。無ければ id） | すべて |
| `message` | エラーの文（省略すると「年齢は 0〜120 で入力してください」のように自動で作る） | すべて |

- 空の欄は、`required` でなければ、ほかの決まりを確かめない（空でもよい）
- 画面では、欄から離れたときに確かめ、合わなければ枠を赤くする。一度確かめた欄は、直すとその場で赤い枠が外れる
- 使えなくした部品（`ui.disable`）と隠した部品（`ui.hide`）は確かめない
- 決まりがあっても、`ui.get` / `ui.values` はそのまま値を返す（確かめるのは `ui.check` を呼んだときと、欄から離れたとき）

### ツールチップ

部品にマウスを当てて少し（0.5 秒）待つと、説明が出ます。説明はエディタの「選択中の部品」の「説明」に書きます。
マウスを離すかクリックすると消えます。

入力チェック（上）で枠が赤くなっている欄では、その理由（「年齢は 0〜120 で入力してください」など）を赤い文字で、
説明の上に出します。説明を書いていない欄でも、理由は出ます。

| メソッド | 説明 |
|---|---|
| `ui.set_tip(id, 文)` | 部品 id の説明を変える（例: 状態に合わせて「保存済み」「未保存」） |
| `ui.set_tip(id)` | 説明を外す（入力チェックの理由は、そのまま出る） |

パネル・タブと、メニューの項目には説明を付けられません（`TypeError`）。パネル・タブは、中の部品に付けます。

### キャンバスに描く

キャンバス（canvas）は、線・四角・丸・文字・画像を描ける部品です。お絵描き・図・簡単なゲームに使えます。
`ui.canvas(id)` で描く窓口を取り出して描きます。

```python
def on_paper(ui):                                 # キャンバス paper でマウスのボタンを押した
    cv = ui.canvas("paper")
    x, y = cv.mouse                               # 押した位置（px。左上が 0, 0）
    cv.oval(x - 3, y - 3, x + 3, y + 3, fill="black")


def on_paper_drag(ui):                            # 押したまま動かした: 1 つ前の位置から線を引く
    cv = ui.canvas("paper")
    cv.line(*cv.prev_mouse, *cv.mouse, color="red", width=4)
```

描く関数は、描いたものの番号を返します。この番号で、あとから動かす・消す・色を変えるなどができます。
描くときに `tag="名札"` を付けておくと、番号の代わりに名札を書いて、その名札のもの全部をまとめて扱えます
（`tag=["box", "red"]` のように、いくつも付けられる）。

| 書き方 | すること |
|---|---|
| `cv.line(x0, y0, x1, y1, color="black", width=2)` | 線を引く（点を続けて書くと折れ線） |
| `cv.rect(x0, y0, x1, y1, color="black", fill="", width=1)` | 四角を描く（`fill` に色を書くと中を塗る） |
| `cv.oval(x0, y0, x1, y1, color="black", fill="", width=1)` | 四角 (x0, y0)〜(x1, y1) に収まる丸を描く |
| `cv.text(x, y, 文字, color="black", size=None, anchor="nw")` | 文字を書く（`anchor="center"` なら (x, y) が真ん中） |
| `cv.image(x, y, "picture.png", anchor="nw")` | 画像（PNG・GIF）を置く。ファイル名はレイアウトのファイルからの相対パスでもよい |
| `cv.clear()` | 全部消す |
| `cv.size` | キャンバスの今の大きさ (幅, 高さ)（px。ウィンドウを広げると変わる） |
| `cv.tk` | tkinter の `tk.Canvas` そのもの（ここに無いことをしたいときに直接使う） |

描いたもの（番号か名札）を扱う書き方:

| 書き方 | すること |
|---|---|
| `cv.move(番号, dx, dy)` / `cv.move_to(番号, x, y)` | (dx, dy) だけ動かす / 囲む四角の左上が (x, y) になるように動かす |
| `cv.delete(番号)` | 消す |
| `cv.coords(番号)` / `cv.coords(番号, x0, y0, x1, y1)` | 位置を読む（四角なら `[x0, y0, x1, y1]`）/ 変える（大きさも変わる） |
| `cv.bbox(番号)` | 囲む四角 (x0, y0, x1, y1)（無ければ `None`） |
| `cv.kind(番号)` | 種類（`"line"` `"rect"` `"oval"` `"text"` `"image"`。無ければ `None`） |
| `cv.change(番号, color=, fill=, width=, text=, size=)` | 色・塗り・太さ・文字・文字の大きさを変える（書いたものだけ） |
| `cv.style(番号)` | 色などを辞書で読む（四角なら `{"color": "red", "fill": "", "width": 1.0}`、文字なら `color`・`text`・`size`） |
| `cv.to_front(番号)` / `cv.to_back(番号)` | いちばん手前に出す / いちばん奥にやる |
| `cv.item_at(x, y)` | (x, y) にあるもののうち、いちばん手前のものの番号（無ければ `None`） |
| `cv.items_at(x, y)` | (x, y) にあるものの番号のリスト（手前から） |
| `cv.items_in(x0, y0, x1, y1)` | 四角の中にすっぽり入っているものの番号のリスト（範囲で選ぶのに使う） |
| `cv.items()` / `cv.items("名札")` | 描いたもの全部 / その名札のものの番号のリスト（描いた順） |
| `cv.tags_of(番号)` / `cv.add_tag(番号, "名札")` / `cv.remove_tag(番号, "名札")` | 名札を読む・付ける・外す |

- 中を塗っていない四角・丸は、`cv.item_at` などでは枠の線の上だけで見つかる。中でも見つけたいときは、
  背景と同じ色で塗る（`fill="white"`）
- 色は `"black"` `"red"` や `"#ff8800"` のように書く。レイアウトの `text` に色を書くと、背景の色になる（省略すると白）
- 位置は px で数える。1 マスの大きさは画面の DPI で変わるので、大きさに合わせて描くときは `cv.size` を使う

マウスで操作すると、次の関数が呼ばれます（書いたものだけ）。

| 関数 | 呼ばれるとき |
|---|---|
| `on_<id>(ui)` | 左ボタンを押した |
| `on_<id>_drag(ui)` | 左ボタンを押したまま動かした |
| `on_<id>_release(ui)` | 左ボタンを離した |
| `on_<id>_double(ui)` | 左ボタンでダブルクリックした（2 回目に押したとき。`on_<id>` は 1 回目だけ呼ばれる） |
| `on_<id>_right(ui)` | 右ボタンを押した（右クリックのメニューを出すのに使う） |
| `on_<id>_wheel(ui)` | ホイールを回した（この関数があると、ホイールで画面はスクロールしない） |
| `on_<id>_move(ui)` | ボタンを押さずに動かした（マウスを当てた所を目立たせるのに使う） |

その中では、次のものでマウスの様子を読めます。

| 書き方 | 読めるもの |
|---|---|
| `cv.mouse` / `cv.prev_mouse` | いちばん最近のマウスの位置 (x, y) / その 1 つ前の位置（押したときは同じ） |
| `cv.shift` / `cv.ctrl` / `cv.alt` | そのとき Shift / Ctrl / Alt を押していたか（`True` / `False`。macOS では Ctrl は ⌘、Alt は Option） |
| `cv.wheel` | ホイールの向き（奥へ回すと `1`、手前へ回すと `-1`） |

```python
def on_board(ui):                                 # 押した図形を手前に出す。Shift を押していたら赤くする
    cv = ui.canvas("board")
    item = cv.item_at(*cv.mouse)
    if item is not None:
        cv.to_front(item)
        if cv.shift:
            cv.change(item, color="red")


def on_board_wheel(ui):                           # ホイールで、マウスの下の図形を大きく・小さくする
    cv = ui.canvas("board")
    item = cv.item_at(*cv.mouse)
    if item is not None:
        x0, y0, x1, y1 = cv.coords(item)
        d = 4 * cv.wheel
        cv.coords(item, x0 - d, y0 - d, x1 + d, y1 + d)
```

- `ui.disable` で使えなくすると、マウスで操作しても `on_<id>` などは呼ばれない。`ui.get` / `ui.set` は使えない（値を持たない）
- マウスのボタンを押すと（左・右・ダブルクリック）、キャンバスにカーソルが移る。そのあとは、修飾キーの無いキー
  （Delete・矢印など）の `on_key_<キー>` も呼ばれる。たとえば `def on_key_delete(ui):` で、選んだ図形を消せる
  （[メニューに無いショートカットキー](#メニューに無いショートカットキー)）
- 例は examples/paint/paint_handlers.py（`uv run hougan run examples/paint/paint.json`）。色・太さ・スタンプを選んで描くお絵描き。
  図形をつかんで動かす・選ぶ・大きさを変える例は examples/shapes/shapes_handlers.py
  （`uv run hougan run examples/shapes/shapes.json`）

### 自由枠に好きな部品を置く

自由枠（custom）は、方眼の上では場所だけを決めておき、中身を Python（tkinter）で自由に作る部品です。
動画・グラフ・お絵描き・自作の部品など、hougan に無いものを画面に置くのに使います。

```python
import tkinter as tk


def build_memo(ui, frame):                        # 自由枠 memo の中身を作る
    canvas = tk.Canvas(frame, bg="white")         # frame（tk.Frame）の中に、好きな部品を置く
    canvas.pack(fill="both", expand=True)         # 枠いっぱいに広げる
    return canvas                                 # 返したものは ui.custom("memo") で取り出せる
```

- `build_<id>(ui, frame)` は、画面のほかの部品がすべてできてから呼ばれる（中で `ui.get` などを使ってよい）。
  エディタで自由枠を選んで「動作を書く」（Ctrl+E）と、ひな形ができる
- `ui.custom(id)` で、`build_<id>` が返したものを取り出せる（何も返さなければ、枠の `tk.Frame`）
- 返したものに `get()` / `set(値)` があれば、`ui.get(id)` / `ui.set(id, 値)` がそれを呼ぶ（`ui.values()` にも入る）。
  無いのに `ui.get` / `ui.set` を使うとエラーになる
- 位置・大きさ・伸びる列と行・`ui.hide` / `ui.show` は、ほかの部品と同じように効く。
  `ui.disable` は、中に置いた tkinter の部品のうち、使えない状態にできるもの（`state` を持つもの）を変える。
  `ui.focus` は、返したものに `focus_set()` があればそこへ、無ければ枠へカーソルを移す
- `build_<id>` が無い自由枠や、自由枠でない部品を指す `build_<id>` は、画面を開くときとエディタで保存するときに警告する
- 例は examples/custom/custom_handlers.py（`uv run hougan run examples/custom/custom.json`）。tk.Canvas の時計と、
  `get()` / `set(値)` を持つ星の評価の部品

## 4. 画面を閉じる

| メソッド | 説明 |
|---|---|
| `ui.close(結果=None, confirm=True)` | 画面を閉じる。閉じるときの確認（下）を入れていれば先に聞き、`shutdown` を通り、動いているタイマーも止める。閉じたら `True`、確認でやめたときや `shutdown` が `False` を返したときは閉じずに `False`。`confirm=False` なら確認しない。結果は、この画面を開いた側に返る（9 を参照）。メイン画面なら `hougan.runner.run` の戻り値になる |

```python
def on_quit(ui):    # 「終了」ボタン（id: quit）
    ui.close()
```

### 閉じるときの確認

× ボタンや `ui.close()` で閉じるときに、確認のダイアログを出せます。確認はいつでも入れたり外したりできます。

| メソッド | 説明 |
|---|---|
| `ui.confirm_close(message=None)` | 閉じるときに「はい／いいえ」で聞く。いいえなら閉じない。`message` を省略すると「閉じてもよろしいですか？」 |
| `ui.confirm_close(save=関数)` | 閉じるときに「はい／いいえ／キャンセル」で聞く。はいなら `関数(ui)` で保存してから閉じ（`関数` が `False` を返したら閉じない）、いいえなら保存せずに閉じ、キャンセルなら閉じない。`message` を省略すると「保存していない変更があります。保存してから閉じますか？」 |
| `ui.confirm_close(False)` | 確認を外す |
| `ui.is_confirm_close_on()` | 確認を入れていれば `True` |

いつも確認するなら、エディタの「設定 > 閉じるときの確認...」で確認の文を書いておきます（レイアウトの `confirm_close`）。
`startup` の中で `ui.confirm_close(False)` とすれば外せます。

保存していない変更があるときだけ聞くには、変更したら入れ、保存したら外します（`examples/memo/memo.json`）。

```python
def save(ui):
    ...                                     # 保存する。やめた・失敗したら False を返す
    ui.confirm_close(False)                 # 保存したので、もう聞かない
    return True


def on_body_change(ui):                     # 本文を書き換えたら
    ui.confirm_close(save=save)             # 閉じるときに「保存してから閉じますか？」と聞く
```

- この画面から開いた画面があれば、先にそちらで聞く（どこかでやめたら、どの画面も閉じない）
- 確認でやめたときは、`shutdown` は呼ばれない
- `hougan.embed.frame` で埋め込んだ画面でも、`ui.close()` を呼ぶと聞く

### 閉じたときの後片付け

ロックの解除や、DB の接続を閉じるといった後片付けは、`ui.on_close` に登録しておくと、画面を閉じたときに呼ばれます。

| メソッド | 説明 |
|---|---|
| `ui.on_close(関数)` | 画面を閉じたときに `関数(ui)` を呼ぶよう登録する。登録した関数を返す（`@ui.on_close` とも書ける） |
| `ui.remove_on_close(関数)` | 登録を外す（後片付けを先に済ませたとき など）。外せたら `True` |

```python
def on_lock(ui):
    take_lock()
    ui.on_close(release_lock)               # 閉じるときに外す


def on_unlock(ui):
    release_lock()
    ui.remove_on_close(release_lock)        # もう外したので、登録も外す


def release_lock(ui):
    ...
```

- 閉じたときに 1 回だけ呼ぶ（呼んだら登録は消える）。登録と逆の順に呼ぶ（あとから取ったものを先に片付ける）
- `shutdown` のあとに呼ぶ。このときはまだ部品が残っているので、`ui.get` で値を読める
- `ui.run_in_thread` の処理が動いていれば、終わるのを待ってから呼ぶ（[6](#6-重い処理別スレッド)）
- 確認でやめたときや、`shutdown` が `False` を返したときは呼ばない（閉じていないので）
- `shutdown` と違い、`ui.close()` を通さずに画面が消えたとき（埋め込んだ先のアプリが消した など）も呼ぶ
- 1 つでエラーが起きても、ほかの登録した関数は呼ぶ（エラーは 8 のとおり知らせる）
- プログラムが強制終了したとき（ターミナルで Ctrl+C を押した など）は呼ばれない。
  ロックファイルのように、残ると困るものは Python の `atexit` にも登録しておくと安心

## 5. タイマー

呼ばれる関数は `fn(ui)` の形。時間はミリ秒。

| メソッド | 説明 |
|---|---|
| `ui.every(ms, fn)` | `ms` ごとに `fn(ui)` を繰り返し呼ぶ。止めるための番号を返す |
| `ui.after(ms, fn)` | `ms` 後に 1 回だけ `fn(ui)` を呼ぶ。止めるための番号を返す |
| `ui.cancel(関数 または 番号)` | タイマーを止める。関数を渡すと、その関数のタイマーをすべて止める |

```python
def startup(ui):
    ui.every(100, tick)


def tick(ui):
    ui.set("bar", ui.get("bar") + 5)
    if ui.get("bar") >= 100:
        ui.cancel(tick)                     # 自分の中から止めてもよい
```

- 画面を閉じると、動いているタイマーは自動で止まる
- タイマーの処理は画面と同じスレッドで動く。重い処理を書くとその間は画面が固まるので、6 を使う

## 6. 重い処理（別スレッド）

通信・大きなファイルの処理など時間のかかる処理は、別スレッドで動かすとその間も画面を操作できる。

| メソッド | 説明 |
|---|---|
| `ui.run_in_thread(work, done=None)` | `work()` を別スレッドで動かし、終わったら画面側で `done(ui, 結果)` を呼ぶ |
| `ui.post(fn, 引数...)` | どのスレッドからでも呼べる。画面側で `fn(ui, 引数...)` を呼ぶ（途中経過の表示など） |
| `ui.is_closing()` | 画面を閉じ始めていれば `True`。`work` の中からも呼べる。`True` になったら、区切りのよいところで処理を終える |

```python
import time


def on_load(ui):
    path = ui.get("path")                   # 画面の値はスレッドを始める前に読む
    ui.set("result", "処理中…")

    def work():                             # 別スレッドで動く
        for i in range(1, 11):
            time.sleep(0.3)
            ui.post(lambda u, v: u.set("bar", v * 10), i)   # 途中経過は ui.post で
        return read_big_file(path)

    ui.run_in_thread(work, done=show)


def show(ui, result):                       # 終わったら画面側で呼ばれる
    ui.set("result", result)
```

- **別スレッドで動く関数（`work`）の中では `ui.get` / `ui.set` などを使わない**。
  Tk の部品は画面側のスレッドからしか触れないため。画面の値は先に読んで渡し、画面を変えるときは `ui.post` を使う
- `work` でエラーが起きたら `done` は呼ばれない（エラーは 8 のとおり知らせる）
- 処理の途中で画面を閉じると、`ui.is_closing()` が `True` になり（閉じる合図）、処理が終わるのを待ってから閉じる。
  待つあいだ画面は隠れ（埋め込んだ画面は、そのまま残る）、ほかの画面は使える。メイン画面なら、処理が終わってからプログラムが終わる
- 待つのは最長 10 秒（`ui.thread_wait = 30` のように、画面ごとに秒数を変えられる）。過ぎたら、処理の終わりを待たずに閉じる
  （ターミナルに警告が出る。メイン画面なら、処理は途中で打ち切られる）
- 閉じたあとは `done` も `ui.post` した関数も呼ばれない。閉じる途中に `ui.run_in_thread` を呼んでも、処理は始めない
- 閉じたときにしたい後片付け（接続を閉じる など）は `ui.on_close` に登録する。処理の終わりを待ってから呼ばれるので、
  処理が使っているものを先に閉じてしまうことはない（[閉じたときの後片付け](#閉じたときの後片付け)）

```python
def on_import(ui):
    rows = read_rows(ui.get("path"))

    def work():
        with sqlite3.connect("data.db") as conn:   # スレッドで使うものは、スレッドの中で開いて閉じる
            for row in rows:
                if ui.is_closing():                  # 閉じる合図が出たら、区切りのよいところで止める
                    return
                conn.execute("INSERT INTO items VALUES (?, ?)", row)

    ui.run_in_thread(work)
```

`sqlite3` の接続は、作ったスレッドの外では使えないのが初めの設定です。スレッドで使う DB の接続は、上のようにスレッドの中で開いて閉じます。

## 7. その他

| 属性 | 説明 |
|---|---|
| `ui.root` | その画面の tkinter のウィンドウ（メイン画面は `tk.Tk`、9 で開いた画面は `tk.Toplevel`、`hougan.embed.frame` で既存のアプリに埋め込んだ画面は `tk.Frame`）。上の機能で足りないときに tkinter を直接使う |
| `ui.data` | 9 で画面を開くときに渡された値（メイン画面は `hougan.runner.run(..., data=...)` で渡された値。`hougan run` で動かしたときは `None`） |
| `ui.parent` | この画面を開いた側の画面の `ui`（メイン画面は `None`） |

| メソッド | 説明 |
|---|---|
| `ui.open_url(url)` | url のページを既定のブラウザで開く（YouTube の動画のページなども）。開けたら `True`。WSL では Windows 側のブラウザで開く（`wslview` があればそれを、無ければ `explorer.exe` を使う） |
| `ui.set_title(文字)` | ウィンドウのタイトルを変える（例: 開いているファイルの名前を出す）。`hougan.embed.frame` で埋め込んだ画面では何もしない |

## 8. エラーと書き間違い

handlers の中でエラーが起きると、どの関数で何が起きたかをダイアログで知らせる（詳しいトレースバックはターミナルに出る）。

| 起きた場所 | その後 |
|---|---|
| `on_<id>` / `startup` / `done` / `post` した関数 | 画面は動き続ける |
| 繰り返しのタイマー | そのタイマーは止まる（ダイアログが出続けないように） |
| `run_in_thread` の `work` | `done` は呼ばれない |
| `shutdown` | 閉じられなくならないよう、知らせたうえで閉じる |
| handlers ファイルの読み込み（文法エラーなど） | 動作なしで画面だけ出す |

書き間違いも知らせる。

- 起動時に、レイアウトに無い id を指す `on_<id>` があれば警告する。似た id があれば候補も出す
  （例: 「on_gret: id 'gret' の部品がレイアウトにありません（もしかして 'greet'？）」）。
  レイアウト自体の問題（重なり・はみ出しなど）も同じ警告に出る。警告が出ても画面はそのまま動く
- 表示欄やラベルのように、操作しても `on_<id>` が呼ばれない部品を指す関数も同じように警告する
  （例: 「on_result: 'result' は表示欄なので、操作しても呼ばれません」）
- エディタで保存したときにも、同じことを調べて知らせる（[エディタの使い方](editor.md#動作を書く動かす)）
- メニューの項目（[11](#11-メニューバーとショートカットキー)）を指す `on_<id>_change` や、読めないキーの `on_key_<キー>`
  （例: 「on_key_hyper_x: キー 'hyper+x' の 'hyper' が読めません」）も警告する
- `on_` で始まる関数はすべて部品の動作として扱うので、部品と関係ない補助関数には `on_` で始まる名前を付けない
- `ui.get` / `ui.set` などでレイアウトに無い id を指定すると、
  「id 'reslt' の部品はレイアウトにありません（もしかして 'result'？）」というエラーになる（`KeyError` の一種）
- パネル／タブに `ui.get` / `ui.set` を使うと、
  「'side' はパネルなので値を持ちません（ui.get は使えません）。中の部品の id を指定してください」というエラーになる（`TypeError` の一種）

## 9. 別の画面を開く

設定画面や確認画面のように、別のレイアウトの画面を開ける。開いた画面は、その画面のレイアウトと handlers
（`settings.json` なら `settings_handlers.py`）で動く。

| メソッド | 説明 |
|---|---|
| `ui.open_modal(レイアウト, data=None)` | 画面を開き、**閉じるまで待つ**（その間、元の画面は操作できない）。開いた画面が `ui.close(結果)` で渡した結果を返す（× で閉じたときは `None`） |
| `ui.open(レイアウト, data=None, done=None)` | 画面を開いて**すぐ戻る**（開いたまま、元の画面も操作できる）。閉じたら `done(ui, 結果)` を呼ぶ。開いた画面の `ui` を返す |

```python
# 開く側（sample_handlers.py）
def on_settings(ui):
    result = ui.open_modal("settings.json", data={"name": ui.get("name")})
    if result is not None:                  # キャンセル・× のときは None
        ui.set("name", result["name"])


def on_help(ui):
    ui.open("about.json", done=help_closed)


def help_closed(ui, result):                # ui は開いた側（元の画面）の ui
    ui.set("result", "ヘルプを閉じました")


# 開かれる側（settings_handlers.py）
def startup(ui):
    ui.set("name", ui.data["name"])         # 渡された値は ui.data


def on_ok(ui):
    ui.close({"name": ui.get("name")})      # 結果を返して閉じる


def on_cancel(ui):
    ui.close()                              # 結果なし（None）で閉じる
```

- レイアウトのパスは、**開く側のレイアウトがあるフォルダ**からの相対パス（絶対パスも可）
- 開いた画面でも、startup / shutdown・タイマー・別スレッド・書き間違いの警告は、その画面ごとに働く
- handlers は画面を開くたびに読み込み直すので、handlers のグローバル変数は画面ごとに別になる。
  画面どうしで値をやり取りするときは `data` と結果を使う
- 画面を閉じると、その画面から開いた画面も先に閉じる（メイン画面を閉じると全部閉じて終了）。
  そのとき、開いた画面の `shutdown` が `False` を返したら、全体の閉じる処理を取りやめる
- 開いた側の画面が閉じる途中で閉じられた画面については、`done` を呼ばない
- レイアウトが見つからない・読めないときは、`ui.open` / `ui.open_modal` がエラーになる（画面は開かない）
- 例は examples/sample/sample_handlers.py の `on_sb2`（モーダル）と `on_sb3`（非モーダル）、
  開かれる側は examples/sample/settings_handlers.py と examples/sample/about_handlers.py

## 10. ダイアログ

メッセージの表示や、確認・入力・ファイル選択のダイアログを出す。どれもその画面の前面に開き、閉じるまで待つ。

| メソッド | 説明 | 戻り値 |
|---|---|---|
| `ui.alert(メッセージ, title="お知らせ")` | メッセージを表示する | なし |
| `ui.confirm(メッセージ, title="確認")` | 「はい／いいえ」で聞く | はいなら `True`、いいえなら `False` |
| `ui.ask_yes_no_cancel(メッセージ, title="確認")` | 「はい／いいえ／キャンセル」で聞く | はいなら `True`、いいえなら `False`、キャンセル（× で閉じた）なら `None` |
| `ui.ask_text(メッセージ, title="入力", initial="")` | 文字を入力してもらう | 入力された文字。キャンセルなら `None` |
| `ui.ask_open_file(title="開く", filetypes=None)` | 開くファイルを選んでもらう | ファイルのパス。キャンセルなら `None` |
| `ui.ask_save_file(title="保存", filetypes=None, default_ext="")` | 保存先を選んでもらう | ファイルのパス。キャンセルなら `None` |

`filetypes` は `[("JSON", "*.json"), ("テキスト", "*.txt")]` の形。`default_ext`（例: `".json"`）は、拡張子を付けずに入力されたときに足される。

```python
import json


def shutdown(ui):
    return ui.confirm("閉じてもよいですか？")   # いいえなら閉じない


def on_save(ui):
    path = ui.ask_save_file(filetypes=[("JSON", "*.json")], default_ext=".json")
    if path is None:                            # キャンセル
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ui.values(), f, ensure_ascii=False)
    ui.alert("保存しました")
```

## 11. メニューバーとショートカットキー

メニューバーは、エディタの「設定 > メニューバー...」で作ります（[エディタの使い方](editor.md#メニューバー)）。
項目を選ぶと `on_<項目id>(ui)` が呼ばれます。項目にキーを付けると、そのキーを押しても選ばれます。
ひな形は、編集メニューの「動作をまとめて書く（全部品）」で、メニューの項目の分も書けます。
サンプルは `examples/memo/memo.json`（メモ帳）です。

```python
def on_save(ui):            # ファイル > 保存（Ctrl+S でも）
    ...


def on_wrap(ui):            # チェック付きの項目: チェックが切り替わったあとに呼ばれる
    if ui.get("wrap"):      # チェックが付いていれば True
        ...


def on_key_escape(ui):      # メニューに無いショートカットキー
    ui.focus("body")
```

メニューの項目には、次のメソッドが使えます。

| メソッド | 説明 |
|---|---|
| `ui.get("id")` | チェック付きの項目は、チェックが付いていれば `True`。ほかの項目は、項目の名前 |
| `ui.set("id", 値)` | チェック付きの項目は、チェックを付ける・外す。ほかの項目は、項目の名前を変える。どちらも `on_<id>` は呼ばれない |
| `ui.disable("id")` / `ui.enable("id")` / `ui.is_enabled("id")` | 項目を使えなくする（灰色になり、キーを押しても選ばれない）・使えるようにする |

`ui.show` / `ui.hide` / `ui.focus` は、メニューの項目には使えません（`TypeError`）。

Linux（WSL を含む）では、メニューを開いてから同じメニューの名前をもう一度クリックして閉じても、
ほかのメニューの名前にマウスを当てるとそのメニューが開きます。メニューの外をクリックするか Esc で終わります。
これは tkinter（Tk）のメニューバーの動きで、エディタのメニューも同じです。

### 右クリックメニュー

右クリックメニューは、エディタの「設定 > 右クリックメニュー...」で作ります（[エディタの使い方](editor.md#右クリックメニュー)）。
`ui.popup("メニューのid")` で、マウスの位置に出します。項目を選ぶと `on_<項目id>(ui)` が呼ばれます。

```python
def on_board_right(ui):         # キャンバス board で右ボタンを押した
    cv = ui.canvas("board")
    if cv.item_at(*cv.mouse) is not None:   # 図形の上なら
        ui.popup("shape_menu")


def on_paint(ui):               # 右クリックメニューの「塗る」
    ...
```

- 項目は、メニューバーの項目と同じように扱える。`ui.get` / `ui.set`（チェック付きの項目）、
  `ui.disable` / `ui.enable`（出す前に、今は使えない項目を灰色にする）が使える
- 項目にキーを付けると、メニューバーと同じく、そのキーでも選べる（メニューを出していなくても）
- `hougan.embed.frame` で既存のアプリに埋め込んだ画面でも出せる。ただし項目のキーは効かない（表示もしない）
- レイアウトに無いメニューの id を書くとエラー（`UnknownIdError`）、部品の id を書くと `TypeError`
- 例は examples/shapes/shapes_handlers.py の `on_board_right`（`uv run hougan run examples/shapes/shapes.json`）

### メニューに無いショートカットキー

handlers に `on_key_<キー>(ui)` の名前で関数を書くと、そのキーを押したときに呼ばれます。
キーの名前は小文字で、`_` でつなぎます。

| 関数名 | キー |
|---|---|
| `on_key_ctrl_s` | Ctrl+S |
| `on_key_ctrl_shift_z` | Ctrl+Shift+Z |
| `on_key_alt_enter` | Alt+Enter |
| `on_key_f5` | F5 |
| `on_key_delete` | Delete |
| `on_key_escape` | Esc |

使えるキー:

- 修飾キー: `ctrl`・`shift`・`alt`（macOS では Ctrl は ⌘、Alt は Option になる）
- 英字 `a`〜`z`、数字 `0`〜`9`（Shift と数字の組み合わせは、キーボードで記号になるので使えない）
- `f1`〜`f12`、`escape`（`esc`）、`enter`、`space`、`delete`、`backspace`、`up`・`down`・`left`・`right`、
  `home`、`end`、`pageup`、`pagedown`、`insert`、`plus`、`minus`、`tab`（Ctrl か Alt と一緒のときだけ）

メニューの項目に付けるキーは、`Ctrl+S`・`Ctrl+Shift+Z`・`F5` のように `+` でつないで書きます。

カーソルのある部品の操作とぶつからないように、次の決まりがあります。

- F1〜F12 と Esc は、どこにカーソルがあっても呼ばれる
- Ctrl・Alt と一緒のキーは、どこにカーソルがあっても呼ばれる。ただし入力欄・複数行入力・数値入力・選択肢では、
  文字の編集に使うキー（Ctrl+A・C・V・X・Z・Y、Ctrl+BackSpace・Delete・←・→・Home・End）は入力欄の操作になり、呼ばれない
- 修飾キー無し（Shift だけも含む）のキー（Delete・矢印・英字など）は、ラベルやキャンバスなど、キーで操作しない部品に
  カーソルがあるときだけ呼ばれる（入力欄・リスト・ボタンなどでは、その部品の操作になる）。
  キャンバスは、マウスで押すとカーソルが移るので、押したあとは呼ばれる
- メニューの項目に付けたキーと同じキーの `on_key_<キー>` は呼ばれない（警告が出る）。
  部品の id が `key_` で始まる（`key_a` など）ときは、`on_key_a` はその部品の動作になる
- `hougan.embed.frame` で既存のアプリに埋め込んだ画面には、メニューバーもショートカットキーもない
