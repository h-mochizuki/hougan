# タイマーと重い処理

一定の時間ごとに関数を呼ぶ「タイマー」と、時間のかかる処理を別スレッドで動かす方法の説明です。
handlers の基本は [handlers の書き方](handlers.md) を見てください。

## タイマー

```python
def startup(ui):
    ui.every(100, tick)                     # 0.1 秒ごとに tick(ui) を呼ぶ


def tick(ui):
    ui.set("bar", ui.get("bar") + 5)
    if ui.get("bar") >= 100:
        ui.cancel(tick)                     # 自分の中から止めてもよい
```

| メソッド | 説明 |
|---|---|
| `ui.every(ms, fn)` | `ms` ミリ秒ごとに `fn(ui)` を繰り返し呼ぶ。止めるための番号を返す |
| `ui.after(ms, fn)` | `ms` ミリ秒後に 1 回だけ `fn(ui)` を呼ぶ。止めるための番号を返す |
| `ui.cancel(関数 または 番号)` | タイマーを止める。関数を渡すと、その関数のタイマーをすべて止める |

- 画面を閉じると、動いているタイマーは自動で止まる
- 繰り返しのタイマーの関数でエラーが起きると、そのタイマーは止まる（ダイアログが出続けないように）
- タイマーの関数は画面と同じスレッドで動く。重い処理を書くとその間は画面が固まるので、下の「重い処理」を使う

## 重い処理（別スレッド）

通信や大きなファイルの処理など、時間のかかる処理は、別スレッドで動かすとその間も画面を操作できます。

```python
import time


def on_load(ui):
    path = ui.get("path")                   # 画面の値は、スレッドを始める前に読む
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

| メソッド | 説明 |
|---|---|
| `ui.run_in_thread(work, done=None)` | `work()` を別スレッドで動かし、終わったら画面側で `done(ui, 結果)` を呼ぶ |
| `ui.post(fn, 引数...)` | どのスレッドからでも呼べる。画面側で `fn(ui, 引数...)` を呼ぶ（途中経過の表示など） |
| `ui.is_closing()` | 画面を閉じ始めていれば `True`。`work` の中からも呼べる。`True` になったら、区切りのよいところで処理を終える |

**別スレッドで動く関数（`work`）の中では、`ui.get` / `ui.set` などを使わないでください。**
Tk の部品は、画面側のスレッドからしか触れないためです。画面の値は先に読んで渡し、画面を変えるときは `ui.post` を使います。

- `work` でエラーが起きたら、`done` は呼ばれない（エラーはダイアログで知らせる）
- 閉じたあとは、`done` も `ui.post` した関数も呼ばれない。閉じる途中に `ui.run_in_thread` を呼んでも、処理は始めない

### 処理の途中で画面を閉じたとき

処理の途中で画面を閉じると、`ui.is_closing()` が `True` になり（閉じる合図）、処理が終わるのを待ってから閉じます。

- 待つあいだ画面は隠れ（埋め込んだ画面は、そのまま残る）、ほかの画面は使える。メイン画面なら、処理が終わってからプログラムが終わる
- 待つのは最長 10 秒（`ui.thread_wait = 30` のように、画面ごとに秒数を変えられる）。過ぎたら、処理の終わりを待たずに閉じる
  （ターミナルに警告が出る。メイン画面なら、処理は途中で打ち切られる）
- 閉じたときにしたい後片付け（接続を閉じる など）は `ui.on_close` に登録する。処理の終わりを待ってから呼ばれるので、
  処理が使っているものを先に閉じてしまうことはない（[閉じたときの後片付け](handlers-screens.md#閉じたときの後片付け)）

長い処理は、`ui.is_closing()` を見て、区切りのよいところで止めるようにします。

```python
import sqlite3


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

## サンプル

| サンプル | 見どころ |
|---|---|
| examples/screens/windows | タイマーで進捗バーを進める、重い処理を別スレッドで動かし、その間ボタンを使えなくする（`on_sb1`） |
| examples/widgets/custom | タイマーで時計を動かす |
