# チュートリアル 2: 分類付きのノートを作る

分類ごとにメモを書いておくノートを、1 から作ります。
左のツリーに分類とメモを出し、選んだメモの本文を右で書きます。右クリックのメニューと、Delete・F2 キーで、
分類やメモを作る・名前を変える・消すことができ、閉じても次に開いたときに残っているところまで作ります。

![完成したノート](images/examples/notes.png)

このチュートリアルでは、次のものを使います。

- ツリー（階層のある項目を出す部品）
- 右クリックメニュー
- 部品ごとのキー（`ui.bind_key`）

画面の作り方と動作のつけ方の基本は、[チュートリアル 1（ToDo 帳）](tutorial.md) で説明しています。先にそちらを終えておくと、読みやすくなります。

完成したものは [examples/tutorial/notes](../examples/tutorial/notes/) にあります（`uv run hougan examples run notes` で動かせます）。
途中でうまく動かないときは、見比べてください。`uv run hougan examples copy samples notes` で手元にコピーもできます。

## 1. 画面を作る

ノートのフォルダを作り、エディタで開きます。

```bash
uv run hougan new notes
uv run hougan edit notes/notes.json
```

画面の大きさとタイトルを決めます。

- 右の「いま編集中のパネル」の「横マス」に `20`、「縦マス」に `12` を入れて「適用」
- 設定メニューの「画面のタイトル...」で `ノート`

部品を、下の表のとおりに置きます（左の一覧で種類を選び、方眼の上をドラッグして置き、右の「選択中の部品」で直す）。

| 部品 | id | 文字 | 位置 x, y | 大きさ w × h |
|---|---|---|---|---|
| ツリー | `notes` | （空） | 0, 0 | 7 × 11 |
| 複数行入力 | `body` | （空） | 7, 0 | 13 × 11 |
| 表示欄 | `status` | （空） | 0, 11 | 20 × 1 |

ウィンドウを広げたら、ツリーと本文も大きくなるようにします。方眼を右クリックして「列 12 を伸ばす」と「行 5 を伸ばす」を選びます
（[画面の大きさ](screen-size.md#ウィンドウを広げられるようにする)）。

最後に、右クリックで出すメニューを作ります。設定メニューの「右クリックメニュー...」で、次のように書いて OK を押します。

```text
note_menu
  新しいメモ... = new_note
  新しい分類... = new_group
  -
  名前を変える... = rename
  削除 = delete
```

1 行目の `note_menu` がメニューの id、字下げした行が項目（`見せる名前 = 項目の id`）、`-` は区切り線です
（[右クリックメニュー](editor.md#右クリックメニュー)）。

Ctrl+S で保存し、F5 で開いてみます。まだ何も出ません。

## 2. ツリーに分類とメモを出す

ノートの中身は、分類の名前から「メモの名前 → 本文」への辞書で持ちます。
`notes/notes_handlers.py` を開いて、次のように書きます（`startup` は、画面を開いたときに呼ばれます）。

```python
# 分類の名前 → {メモの名前: 本文}。例: {"買い物": {"週末": "牛乳\nパン"}}
notes = {}


def startup(ui):
    notes.clear()
    notes.update(load())
    show(ui)
    ui.tree("notes").open_all()


def show(ui):
    """分類とメモをツリーに出す"""
    ui.set_items("notes", [(group, list(names)) for group, names in notes.items()])


def load():
    return {"買い物": {"週末": "牛乳\nパン\nたまご"}, "仕事": {"会議": "10 時から 会議室 A"}}
```

F5 で開くと、左に「買い物」「仕事」と、その中のメモが出ます。

- ツリーの項目は、`ui.set_items` で入れます。子の無い項目は文字だけ、子のある項目は `(文字, [子の項目, ...])` で書きます。
  ここでは `[("買い物", ["週末"]), ("仕事", ["会議"])]` を入れています
- `ui.tree(id)` で、ツリーを開く・閉じるなどの窓口を取り出します。`open_all()` で、全部の分類を開きます
- `load()` は、今は見本のメモを返すだけです。手順 6 で、ファイルから読むように書き換えます

## 3. 選んだメモの本文を出し、書き換えを覚える

ツリーでメモを選んだら、その本文を右に出します。分類を選んだときは、本文を空にして書けなくします。

```python
def on_notes(ui):  # ツリーで選んだ
    show_body(ui)


def show_body(ui):
    """選んでいるメモの本文を、右の欄に出す。メモを選んでいなければ、空にして書けなくする"""
    path = ui.selected_path("notes")
    if path is not None and len(path) == 2:
        group, name = path
        ui.set("body", notes[group][name])
        ui.enable("body")
        ui.set("status", f"{group} / {name}")
    else:
        ui.set("body", "")
        ui.disable("body")
        ui.set("status", "メモを選ぶと、右に本文が出ます（右クリックで作る・名前を変える・消す）")
```

- `ui.selected_path(id)` は、選んでいる項目を、根元からたどる文字のリスト（パス）で返します。
  分類なら `["買い物"]`、メモなら `["買い物", "週末"]`、何も選んでいなければ `None` です。長さで、分類かメモかが分かります

本文を書き換えたら、ノートの中身も書き換えます。複数行入力は、文字が変わるたびに `on_<id>_change` が呼ばれます。

```python
def on_body_change(ui):  # 本文を書き換えた（1 文字ごとに呼ばれる）
    path = ui.selected_path("notes")
    if path is None or len(path) != 2:
        return
    group, name = path
    notes[group][name] = ui.get("body")
```

ツリーを入れ直したときにも本文を出し直すよう、`show` の最後で `show_body` を呼びます。
`ui.set_items` で入れ直しても、同じパスのメモは選んだまま・開いていた分類は開いたままになります。

```python
def show(ui):
    """分類とメモをツリーに出す（開いている分類・選んでいるメモは、そのまま）"""
    ui.set_items("notes", [(group, list(names)) for group, names in notes.items()])
    show_body(ui)
```

もう 1 つ、プログラムからメモを選ぶ関数を作っておきます（手順 4 で、作ったメモを選ぶのに使います）。

```python
def select(ui, path):
    """ツリーで path（["分類", "メモ"] など）を選び、本文を出す"""
    ui.set("notes", path)  # ui.set で選んだときは on_notes が呼ばれないので、
    show_body(ui)  # 本文は自分で出す
```

F5 で開き、メモを選ぶと本文が出て、書き換えられます。別のメモを選んでから戻ると、書き換えたものが出ます。

## 4. 右クリックメニューで作る・名前を変える・消す

ツリーで右ボタンを押すと、押した項目が選ばれてから `on_<id>_right` が呼ばれます。
そこで `ui.popup` を呼ぶと、手順 1 で作ったメニューが、マウスの位置に出ます。

```python
def on_notes_right(ui):  # 右クリック（押した項目を選んでから呼ばれる）
    ui.popup("note_menu")
```

メニューの項目を選ぶと、`on_<項目の id>` が呼ばれます。まず、名前を聞く関数を作ります。
`ui.ask_text` は、文字を入力してもらうダイアログで、キャンセルなら `None` を返します。

```python
def ask_name(ui, message, taken, initial=""):
    """名前を聞く。やめた・空・変えていない・もうある名前なら None（もうあれば知らせる）"""
    name = ui.ask_text(message, initial=initial)
    if name is None:
        return None
    name = name.strip()
    if not name or name == initial:
        return None
    if name in taken:
        ui.alert(f"「{name}」はもうあります")
        return None
    return name
```

「新しい分類」と「新しいメモ」です。足したら、ツリーを入れ直して、足したものを選びます。

```python
def on_new_group(ui):
    name = ask_name(ui, "新しい分類の名前", notes)
    if name is None:
        return
    notes[name] = {}
    show(ui)
    select(ui, [name])


def on_new_note(ui):
    path = ui.selected_path("notes")
    if path is None:
        ui.alert("メモを作る分類を、右クリックで選んでください")
        return
    group = path[0]  # 分類を選んでいても、メモを選んでいても、その分類に作る
    name = ask_name(ui, f"「{group}」に作るメモの名前", notes[group])
    if name is None:
        return
    notes[group][name] = ""
    show(ui)
    select(ui, [group, name])
    ui.focus("body")  # すぐに本文を書けるように
```

「名前を変える」と「削除」です。分類とメモで、することが少し違います。

```python
def on_rename(ui):
    path = ui.selected_path("notes")
    if path is None:
        return
    if len(path) == 1:  # 分類
        old = path[0]
        name = ask_name(ui, "分類の新しい名前", notes, initial=old)
        if name is None:
            return
        renamed = {name if g == old else g: v for g, v in notes.items()}  # 並びはそのまま
        notes.clear()
        notes.update(renamed)
        new_path = [name]
    else:  # メモ
        group, old = path
        name = ask_name(ui, "メモの新しい名前", notes[group], initial=old)
        if name is None:
            return
        notes[group] = {name if n == old else n: v for n, v in notes[group].items()}
        new_path = [group, name]
    show(ui)
    select(ui, new_path)


def on_delete(ui):
    path = ui.selected_path("notes")
    if path is None:
        return
    if len(path) == 1:  # 分類は、中のメモごと
        group = path[0]
        if not ui.confirm(f"分類「{group}」を、中のメモ {len(notes[group])} 件ごと消しますか？"):
            return
        del notes[group]
    else:
        group, name = path
        if not ui.confirm(f"メモ「{name}」を消しますか？"):
            return
        del notes[group][name]
    show(ui)
```

- 辞書の並びは、足した順です。名前を変えるときは、新しい辞書を同じ順に作り直して、並びを変えないようにしています
- 消したあとの `show(ui)` では、消したメモはもう無いので、選んでいない状態になり、本文は空になります

F5 で開き、メモや分類を右クリックして、作る・名前を変える・消すを試してください。

## 5. キーでも消す・名前を変える

ツリーで項目を選んで、Delete キーで消したり、F2 キーで名前を変えたりできるようにします。
`ui.bind_key(部品の id, キー, 関数)` で、その部品にカーソルがあるときに押したキーで、関数を呼ぶように登録します。
右クリックメニューと同じ関数を、そのまま使い回せます。`startup` で登録します。

```python
def startup(ui):
    notes.clear()
    notes.update(load())
    ui.bind_key("notes", "Delete", on_delete)  # ツリーで Delete キー: 消す
    ui.bind_key("notes", "F2", on_rename)  # F2 キー: 名前を変える
    show(ui)
    ui.tree("notes").open_all()
```

- キーは、メニューのショートカットと同じく `"Delete"`・`"F2"`・`"Ctrl+D"` のように書きます
- ツリーにカーソルがあるときだけ呼ばれます。本文を書いているときの Delete キーは、ふつうに文字を消します
- 画面のどこにいても効くキーには、`on_key_<キー>` を使います（[キーの使い分け](handlers-menus.md#キーの使い分け)）

## 6. 保存と読み込み

閉じても残るように、ノートの中身をファイルに保存します。ファイルの先頭に、保存するファイルの場所を書きます。

```python
import json
import os

# メモを保存するファイル（このファイルと同じフォルダに作る）
DATA_FILE = os.path.join(os.path.dirname(__file__), "notes_data.json")
```

保存する関数を足し、`load` をファイルから読むように書き換えます。まだ保存したことが無いときは、見本のメモを返します。

```python
def save():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)


def load():
    if not os.path.exists(DATA_FILE):  # まだ保存したことが無い: 見本のメモから始める
        return {"買い物": {"週末": "牛乳\nパン\nたまご"}, "仕事": {"会議": "10 時から 会議室 A"}}
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)
```

最後に、ノートの中身を変える関数で、保存します。`on_body_change`・`on_new_group`・`on_new_note`・`on_rename`・`on_delete` の、
`show(ui)` の前（`on_body_change` は最後）に `save()` を足します。例えば `on_body_change` は、こうなります。

```python
def on_body_change(ui):  # 本文を書き換えた（1 文字ごとに呼ばれる）
    path = ui.selected_path("notes")
    if path is None or len(path) != 2:
        return
    group, name = path
    notes[group][name] = ui.get("body")
    save()
```

F5 で開き、メモを書いてから閉じて、もう一度開いてみてください。残っていれば完成です。
完成したコードは [examples/tutorial/notes/notes_handlers.py](../examples/tutorial/notes/notes_handlers.py) と同じです。

## 7. 次に

ノートを広げるなら、こんなことができます。

| やってみること | 使うもの |
|---|---|
| 分類とメモに、アイコンを付ける | 項目を辞書で書いて `"icon"`（[ツリー](handlers-widgets.md#ツリー)） |
| 分類の中に、さらに分類を作る | 子の中に `(文字, [子])` を入れる。パスが長くなる |
| メモを探す | 入力欄と `on_<id>_change` で、文字を含むメモだけをツリーに出す |
| Ctrl+N で新しいメモを作る | `ui.bind_key("notes", "Ctrl+N", on_new_note)`（[部品ごとのキー](handlers-menus.md#部品ごとのキー)） |

ツリーで本物のフォルダの中身を出し、開いたときに中を読むサンプルは examples/apps/files（ファイルの一覧）です
（[サンプルの一覧](../examples/README.md)）。

画面の一部を別のファイルに分けて使い回すなら、[チュートリアル 3（パーツで家計簿を作る）](tutorial-parts.md) に進んでください。
