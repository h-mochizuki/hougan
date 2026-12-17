# メニューとキー

メニューバー・右クリックメニュー・ショートカットキーに動作をつける方法の説明です。
handlers の基本は [handlers の書き方](handlers.md) を見てください。

## メニューバー

メニューバーは、エディタの「設定 > メニューバー...」で作ります（[エディタの使い方](editor.md#メニューバー)）。
項目を選ぶと `on_<項目id>(ui)` が呼ばれます。項目にキーを付けると、そのキーを押しても選ばれます。

```python
def on_save(ui):            # ファイル > 保存（Ctrl+S でも）
    ...


def on_wrap(ui):            # チェック付きの項目: チェックが切り替わったあとに呼ばれる
    if ui.get("wrap"):      # チェックが付いていれば True
        ...
```

ひな形は、編集メニューの「動作をまとめて書く（全部品）」で、メニューの項目の分も書けます。

メニューの項目には、次のメソッドが使えます。

| メソッド | 説明 |
|---|---|
| `ui.get("id")` | チェック付きの項目は、チェックが付いていれば `True`。ほかの項目は、項目の名前 |
| `ui.set("id", 値)` | チェック付きの項目は、チェックを付ける・外す。ほかの項目は、項目の名前を変える。どちらも `on_<id>` は呼ばれない |
| `ui.disable("id")` / `ui.enable("id")` / `ui.is_enabled("id")` | 使えなくする（灰色になり、キーを押しても選ばれない）・使えるようにする |

`ui.show` / `ui.hide` / `ui.focus` は、メニューの項目には使えません（`TypeError`）。

Linux（WSL を含む）では、メニューを開いてから同じメニューの名前をもう一度クリックして閉じても、
ほかのメニューの名前にマウスを当てるとそのメニューが開きます。メニューの外をクリックするか Esc で終わります。
これは tkinter（Tk）のメニューバーの動きで、エディタのメニューも同じです。

## 右クリックメニュー

右クリックメニューは、エディタの「設定 > 右クリックメニュー...」で作ります（[エディタの使い方](editor.md#右クリックメニュー)）。
`ui.popup("メニューのid")` で、マウスの位置に出します。項目を選ぶと `on_<項目id>(ui)` が呼ばれます。

```python
def on_board_right(ui):         # キャンバス board で右ボタンを押した
    cv = ui.canvas("board")
    if cv.item_at(*cv.mouse) is not None:   # 図形の上なら
        ui.popup("shape_menu")


def on_files_right(ui):         # ツリー files で右ボタンを押した（押した項目が選ばれている）
    if ui.tree("files").selected_value:
        ui.popup("file_menu")


def on_paint(ui):               # 右クリックメニューの「塗る」
    ...
```

- 項目は、メニューバーの項目と同じように扱える。`ui.get` / `ui.set`（チェック付きの項目）、
  `ui.disable` / `ui.enable`（出す前に、今は使えない項目を灰色にする）が使える
- 項目にキーを付けると、メニューバーと同じく、そのキーでも選べる（メニューを出していなくても）
- `hougan.embed.frame` で既存のアプリに埋め込んだ画面でも出せる。ただし項目のキーは効かない（表示もしない）
- レイアウトに無いメニューの id を書くとエラー（`UnknownIdError`）、部品の id を書くと `TypeError`

## メニューに無いショートカットキー

handlers に `on_key_<キー>(ui)` の名前で関数を書くと、そのキーを押したときに呼ばれます。

```python
def on_key_escape(ui):      # Esc: 本文の欄にカーソルを戻す
    ui.focus("body")


def on_key_ctrl_shift_z(ui):  # Ctrl+Shift+Z: やり直す
    ...
```

### キーの書き方

関数名では、キーの名前を小文字にして `_` でつなぎます。メニューの項目に付けるキーは、`Ctrl+S` のように `+` でつなぎます。

| 関数名 | メニューの項目に付けるとき | キー |
|---|---|---|
| `on_key_ctrl_s` | `Ctrl+S` | Ctrl+S |
| `on_key_ctrl_shift_z` | `Ctrl+Shift+Z` | Ctrl+Shift+Z |
| `on_key_alt_enter` | `Alt+Enter` | Alt+Enter |
| `on_key_f5` | `F5` | F5 |
| `on_key_delete` | `Delete` | Delete |
| `on_key_escape` | `Esc` | Esc |

使えるキー:

- 修飾キー: `ctrl`・`shift`・`alt`（macOS では Ctrl は ⌘、Alt は Option になる）
- 英字 `a`〜`z`、数字 `0`〜`9`（Shift と数字の組み合わせは、キーボードで記号になるので使えない）
- `f1`〜`f12`、`escape`（`esc`）、`enter`、`space`、`delete`、`backspace`、`up`・`down`・`left`・`right`、
  `home`、`end`、`pageup`、`pagedown`、`insert`、`plus`、`minus`、`tab`（Ctrl か Alt と一緒のときだけ）

### カーソルのある部品とぶつからないように

キーを押したとき、カーソルのある部品（入力欄など）の操作とぶつからないように、次の決まりがあります。

| キー | 呼ばれるとき |
|---|---|
| F1〜F12・Esc | どこにカーソルがあっても呼ばれる |
| Ctrl・Alt と一緒のキー | どこにカーソルがあっても呼ばれる。ただし入力欄・複数行入力・数値入力・選択肢では、文字の編集に使うキー（Ctrl+A・C・V・X・Z・Y、Ctrl+BackSpace・Delete・←・→・Home・End）は入力欄の操作になり、呼ばれない |
| 修飾キー無し（Shift だけも含む）のキー（Delete・矢印・英字など） | ラベルやキャンバスなど、キーで操作しない部品にカーソルがあるときだけ呼ばれる（入力欄・リスト・ボタンなどでは、その部品の操作になる）。キャンバスは、マウスで押すとカーソルが移る |

- メニューの項目に付けたキーと同じキーの `on_key_<キー>` は呼ばれない（警告が出る）
- 部品の id が `key_` で始まる（`key_a` など）ときは、`on_key_a` はその部品の動作になる
- `hougan.embed.frame` で既存のアプリに埋め込んだ画面には、メニューバーもショートカットキーもない

## 部品ごとのキー

ある部品にカーソルがあるときだけ、キーで関数を呼びたいとき（ツリーで Delete を押すと削除、F2 で名前を変える、など）は、
`startup` で `ui.bind_key(部品の id, キー, 関数)` で登録します。キーは、メニューの項目に付けるときと同じ書き方（`"Delete"`・`"F2"`・`"Ctrl+S"`）です。

```python
def startup(ui):
    ui.bind_key("files", "Delete", delete_selected)
    ui.bind_key("files", "F2", rename_selected)
    ui.bind_key(["memo", "title"], "Ctrl+Enter", save)   # いくつもの部品に、同じ関数を


def delete_selected(ui):        # 呼ばれる関数は、ほかの動作と同じく ui を受ける
    ...


def save(ui):
    if ui.focused() == "memo":   # どの部品で押されたか
        ...
```

| 書き方 | すること |
|---|---|
| `ui.bind_key(id, キー, 関数)` | 部品 `id` にカーソルがあるときに、キーで `関数(ui)` を呼ぶ。`id` は id のリストでもよい。同じ部品・同じキーに登録し直すと、新しい関数に替わる |
| `ui.unbind_key(id, キー)` | 登録を外す（登録していなければ何もしない） |
| `ui.focused()` | カーソルのある部品の id（どこにも無ければ `None`） |

- Delete・F2・矢印など、修飾キー無しのキーも呼ばれます（`on_key_<キー>` と違い、その部品で使うと決めて登録するため）
- 画面全体の `on_key_<キー>`・メニューの項目のキー・部品の元の動きより先に呼び、それらは呼びません
  （入力欄に Enter を登録すると、Enter で呼ぶ `on_<id>` も呼ばない。英字を登録すると、その文字を打てなくなる）
- 使えなくした部品（`ui.disable`）では呼びません
- 登録できるのは、カーソルが入る部品です（入力欄・複数行入力・リスト・表・ツリー・選択肢・数値入力・スライダー・
  ボタン・チェック・ラジオ・キャンバス・自由枠）。キャンバスは、マウスで押すとカーソルが入ります
- 無い部品の id・カーソルが入らない部品・読めないキーは、`ui.bind_key` がエラーで知らせます
  （id のリストの途中に間違いがあれば、どれも登録しない）

## サンプル

| サンプル | 見どころ |
|---|---|
| examples/apps/memo | メニューバー（チェック付きの項目・キー）と、メニューに無いショートカットキー |
| examples/canvas/shapes | 右クリックメニュー、キャンバスを押したあとの Delete |
| examples/apps/files | 部品ごとのキー（ツリーで Delete・F2）。右クリックメニューと同じ関数を使い回す |
| examples/apps/layout | メニューバー・右クリックメニュー・Delete と矢印キー。「編集」メニューの Ctrl+Z / Ctrl+C / Ctrl+V（id・文字の欄にカーソルがあるときは、ふつうの文字の編集になる） |
