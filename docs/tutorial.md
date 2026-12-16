# チュートリアル: ToDo 帳を作る

エディタで画面を作り、handlers で動作をつけて、小さな ToDo 帳を 1 から作ります。
やることを書いて追加し、完了にしたり消したりでき、閉じても次に開いたときに残っているところまで作ります。

```text
┌ ToDo 帳 ──────────────────────────────┐
│ やること                               │
│ [牛乳を買う                  ] [ 追加 ] │
│ ┌────────────────────────┐ [完了/戻す] │
│ │☑ 手紙を出す            │ [  消す   ] │
│ │☐ 牛乳を買う            │             │
│ │                        │ [完了を消す] │
│ └────────────────────────┘             │
│ 残り 1 件（全部で 2 件）               │
└────────────────────────────────────────┘
```

完成したものは [examples/tutorial/todo](../examples/tutorial/todo/) にあります（`uv run hougan examples run todo` で動かせます）。
途中でうまく動かないときは、見比べてください。`uv run hougan examples copy samples todo` で手元にコピーもできます。

準備（uv と Python を入れる）は、[README](../README.md#1-準備) のとおりです。

## 1. 画面を作る

まず、ToDo 帳のフォルダを作り、エディタで開きます。

```bash
uv run hougan new todo              # todo/todo.json（空の画面）と todo/todo_handlers.py（動作）ができる
uv run hougan edit todo/todo.json
```

まず、画面の大きさとタイトルを決めます。

- 右の「いま編集中のパネル」の「横マス」に `16`、「縦マス」に `11` を入れて「適用」
- 設定メニューの「画面のタイトル...」で `ToDo 帳`

次に、部品を置きます。左の一覧で部品の種類を選び、方眼の上をドラッグすると、その大きさで置けます。
置いたら、右の「選択中の部品」で id・文字・位置を下の表のとおりに直して、Enter（または「適用」）を押します。

| 部品 | id | 文字 | 位置 x, y | 大きさ w × h |
|---|---|---|---|---|
| ラベル | `title_label` | やること | 0, 0 | 6 × 1 |
| 入力欄 | `task` | （空） | 0, 1 | 12 × 1 |
| ボタン | `add` | 追加 | 12, 1 | 4 × 1 |
| リスト | `tasks` | （空） | 0, 2 | 12 × 8 |
| ボタン | `done` | 完了 / 戻す | 12, 2 | 4 × 1 |
| ボタン | `remove` | 消す | 12, 3 | 4 × 1 |
| ボタン | `clear_done` | 完了を消す | 12, 5 | 4 × 1 |
| 表示欄 | `count` | （空） | 0, 10 | 12 × 1 |

**id** は、あとで動作から部品を呼ぶときの名前です。英字・数字・`_` で付けます。

置けたら、Ctrl+S で保存します。

F5 を押すと、作った画面が開きます。まだ動作を書いていないので、ボタンを押しても何も起きません。

## 2. 「追加」ボタンに動作をつける

エディタで「追加」ボタンを選び、「動作を書く」（Ctrl+E）を押します。
`todo/todo_handlers.py` に、次のひな形が書き足されます。

```python
def on_add(ui):
    # ボタン「追加」: 押されたときに呼ばれる
    pass
```

`on_<id>` という名前の関数が、その部品を操作したときに呼ばれます。`ui` は画面を読み書きする窓口です。
`todo_handlers.py` をお好みのエディタ（VS Code やメモ帳など）で開いて、次のように書き換えます。

```python
def on_add(ui):
    text = ui.get("task")                   # 入力欄 task の文字を読む
    items = ui.items_of("tasks")            # リスト tasks の項目を読む
    items.append(text)                      # 最後に足して
    ui.set_items("tasks", items)            # リストに入れ直す
    ui.set("task", "")                      # 入力欄を空にする
```

保存して、エディタで F5 を押します。入力欄に書いて「追加」を押すと、リストに足されます。

- `ui.get(id)` で部品の値を読み、`ui.set(id, 値)` で書きます
- `ui.items_of(id)` / `ui.set_items(id, [...])` で、リストの項目を読み書きします

## 3. Enter でも追加し、空なら知らせる

入力欄で Enter を押したときにも追加できるようにします。入力欄は、Enter を押したときに `on_<id>` が呼ばれます。
また、何も書かずに「追加」を押したら、知らせるようにします。

```python
def on_add(ui):
    text = ui.get("task").strip()           # 前後の空白は取る
    if not text:
        ui.alert("やることを書いてください")  # ダイアログで知らせる
        ui.focus("task")                    # 入力欄にカーソルを戻す
        return
    items = ui.items_of("tasks")
    items.append(text)
    ui.set_items("tasks", items)
    ui.set("task", "")
    ui.focus("task")


def on_task(ui):  # 入力欄で Enter を押したときも追加する
    on_add(ui)
```

## 4. やることをリストとして持つ

このあと「完了」の印を付けたいので、画面のリストとは別に、やることを Python のリストで持つことにします。
1 つのやることを `{"text": "牛乳を買う", "done": False}` のような辞書にし、画面に出すときに ☐ や ☑ を付けます。

handlers の先頭に `tasks` を作り、画面に出す `show` と、1 行の文字を作る `label` を足します。
`on_add` は `tasks` に足してから `show` を呼ぶように変えます。同じやることを 2 回足せないようにもしておきます
（あとでリストの項目を文字で選び直すので、同じ文字が並ばないようにするためです）。

```python
# やることのリスト。1 つを {"text": "牛乳を買う", "done": False} の形で持つ
tasks = []


def on_add(ui):
    text = ui.get("task").strip()
    if not text:
        ui.alert("やることを書いてください")
        ui.focus("task")
        return
    if any(t["text"] == text for t in tasks):
        ui.alert(f"「{text}」はもうあります")
        ui.focus("task")
        return
    tasks.append({"text": text, "done": False})
    ui.set("task", "")
    ui.focus("task")
    show(ui)


def show(ui):
    """やることをリストに出し、残りの件数を出す"""
    ui.set_items("tasks", [label(t) for t in tasks])
    left = sum(1 for t in tasks if not t["done"])
    ui.set("count", f"残り {left} 件（全部で {len(tasks)} 件）")


def label(task):
    """リストに出す文字（完了なら ☑、まだなら ☐ を前に付ける）"""
    return ("☑ " if task["done"] else "☐ ") + task["text"]
```

`on_` で始まらない関数（`show` や `label`）は、部品の操作では呼ばれません。自分で呼ぶための関数です。

## 5. 完了にする・消す

リストで選んだやることを、「完了 / 戻す」で完了にしたり戻したりし、「消す」で消します。
ダブルクリックでも完了にできるようにします（リストは、ダブルクリックで `on_<id>_double` が呼ばれます）。

```python
def on_done(ui):
    i = ui.selected_index("tasks")  # 選んでいる行の番号（0 から）。選んでいなければ None
    if i is None:
        return
    tasks[i]["done"] = not tasks[i]["done"]
    show(ui, select=i)


def on_tasks_double(ui):  # ダブルクリックでも、完了にする・戻す
    on_done(ui)


def on_remove(ui):
    i = ui.selected_index("tasks")
    if i is None:
        return
    del tasks[i]
    show(ui)


def on_clear_done(ui):
    done = [t for t in tasks if t["done"]]
    if not ui.confirm(f"完了した {len(done)} 件を消しますか？"):  # 「はい」なら True
        return
    tasks[:] = [t for t in tasks if not t["done"]]
    show(ui)
```

`show` は、リストを入れ直すと選んでいた行が外れるので、`select` に番号を渡したら選び直すようにします。
あわせて、ボタンを押せるときだけ押せるようにします（何も選んでいないのに「消す」を押せないように）。

```python
def on_tasks(ui):  # リストで選んだ（選ぶと「完了 / 戻す」「消す」を押せるようになる）
    update_buttons(ui)


def show(ui, select=None):
    """やることをリストに出し、残りの件数とボタンを今の様子に合わせる。
    select に番号を渡すと、その行を選んだ状態にする"""
    ui.set_items("tasks", [label(t) for t in tasks])
    if select is not None:
        ui.set("tasks", label(tasks[select]))  # 同じやることは無いので、1 つだけ選ばれる
    left = sum(1 for t in tasks if not t["done"])
    ui.set("count", f"残り {left} 件（全部で {len(tasks)} 件）")
    update_buttons(ui)


def update_buttons(ui):
    """選んでいるときだけ「完了 / 戻す」「消す」を、
    完了したものがあるときだけ「完了を消す」を押せるようにする"""
    selected = ui.selected_index("tasks") is not None
    ui.enable(["done", "remove"], selected)
    ui.enable("clear_done", any(t["done"] for t in tasks))
```

- `ui.enable(id, 条件)` は、条件が真なら使える、偽なら使えない（灰色）にします。id のリストを渡すと、まとめて変えます
- リストで項目を選ぶと `on_tasks` が呼ばれます。`ui.set` で選んだときは呼ばれません（人が操作したときだけ）

## 6. 保存と読み込み

このままでは、閉じるとやることが消えてしまいます。変えるたびに JSON のファイルに保存し、画面を開いたときに読み込むようにします。

handlers の先頭に、次を足します。

```python
import json
import os

# やることを保存するファイル（このファイルと同じフォルダに作る）
DATA_FILE = os.path.join(os.path.dirname(__file__), "todo_data.json")
```

保存する `save` と、読み込む `load` を足します。

```python
def save():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, ensure_ascii=False, indent=2)


def load():
    if not os.path.exists(DATA_FILE):
        return []  # まだ保存したことが無い
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)
```

画面ができた直後に 1 回呼ばれる `startup` で読み込みます。

```python
def startup(ui):
    tasks.clear()
    tasks.extend(load())
    show(ui)
```

最後に、`tasks` を変える関数（`on_add`・`on_done`・`on_remove`・`on_clear_done`）で、`show` を呼ぶ前に `save()` を呼びます。

```python
    tasks.append({"text": text, "done": False})
    ui.set("task", "")
    ui.focus("task")
    save()                                  # ← 足す
    show(ui)
```

F5 で動かし、やることを足してから閉じて、もう一度開いてみてください。残っていれば完成です。
完成したコードは [examples/tutorial/todo/todo_handlers.py](../examples/tutorial/todo/todo_handlers.py) と同じです。

## 7. 次に

ToDo 帳を広げるなら、こんなことができます。

| やってみること | 使うもの |
|---|---|
| ウィンドウを広げたら、リストも大きくする | エディタで方眼を右クリックして「列 5 を伸ばす」「行 6 を伸ばす」（[画面の大きさ](screen-size.md#ウィンドウを広げられるようにする)。examples/tutorial/todo はそうしてある） |
| ボタンや入力欄にマウスを当てたら、説明を出す | エディタの「説明」の欄（[ツールチップ](handlers-widgets.md#ツールチップ)） |
| 期限や重要度も持たせて、表で出す | 表（table）と `ui.set_items`（[項目のある部品](handlers-widgets.md#項目のある部品選択肢リストラジオ表)） |
| 「ファイル > 開く・保存」を付ける | メニューバー（[メニューとキー](handlers-menus.md)）とファイルのダイアログ（[ダイアログ](handlers-screens.md#ダイアログ)） |
| Ctrl+Enter で追加する | `def on_key_ctrl_enter(ui):`（[ショートカットキー](handlers-menus.md#メニューに無いショートカットキー)） |

ほかのサンプルも、作り方の参考になります（[サンプルの一覧](../examples/README.md)）。

- examples/apps/calc（電卓）: ボタンをたくさん並べて、押した順に計算する
- examples/apps/stopwatch（ストップウォッチ）: タイマーで表示を進め、動いているかどうかでボタンを切り替える

handlers で使える機能は、[handlers の書き方](handlers.md) にまとめてあります。
