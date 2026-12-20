# 画面とダイアログ

画面を閉じる・閉じるときに確認する・後片付けをする、別の画面を開く、パネルに別の画面を埋め込む、ダイアログを出す、タイトルを変えるなどの説明です。
handlers の基本は [handlers の書き方](handlers.md) を見てください。

## 画面を閉じる

```python
def on_quit(ui):    # 「終了」ボタン（id: quit）
    ui.close()
```

| メソッド | 説明 |
|---|---|
| `ui.close(結果=None, confirm=True)` | 画面を閉じる。閉じたら `True`、閉じなかったら `False` |

閉じるときは、次の順に進みます。

1. 閉じるときの確認（下）を入れていれば、聞く。やめたら閉じない（`confirm=False` なら聞かない）
2. `shutdown(ui)` を呼ぶ。`False` を返したら閉じない
3. 動いているタイマーを止め、画面を閉じる
4. `ui.on_close` で登録した後片付けを呼ぶ（下）

`結果` は、この画面を開いた側に返ります（[別の画面を開く](#別の画面を開く)）。
メイン画面なら、`hougan.runner.run` の戻り値になります（[Python から使う](python.md)）。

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

保存していない変更があるときだけ聞くには、変更したら入れ、保存したら外します。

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

| メソッド | 説明 |
|---|---|
| `ui.on_close(関数)` | 画面を閉じたときに `関数(ui)` を呼ぶよう登録する。登録した関数を返す（`@ui.on_close` とも書ける） |
| `ui.remove_on_close(関数)` | 登録を外す（後片付けを先に済ませたとき など）。外せたら `True` |

- 閉じたときに 1 回だけ呼ぶ（呼んだら登録は消える）。登録と逆の順に呼ぶ（あとから取ったものを先に片付ける）
- `shutdown` のあとに呼ぶ。このときはまだ部品が残っているので、`ui.get` で値を読める
- `ui.run_in_thread` の処理が動いていれば、終わるのを待ってから呼ぶ（[重い処理](handlers-threads.md#重い処理別スレッド)）
- 確認でやめたときや、`shutdown` が `False` を返したときは呼ばない（閉じていないので）
- `shutdown` と違い、`ui.close()` を通さずに画面が消えたとき（埋め込んだ先のアプリが消した など）も呼ぶ
- 1 つでエラーが起きても、ほかの登録した関数は呼ぶ
- プログラムが強制終了したとき（ターミナルで Ctrl+C を押した など）は呼ばれない。
  ロックファイルのように、残ると困るものは Python の `atexit` にも登録しておくと安心

## 別の画面を開く

設定画面や確認画面のように、別のレイアウトの画面を開けます。開いた画面は、その画面のレイアウトと handlers
（`settings.json` なら `settings_handlers.py`）で動きます。

```python
# 開く側（windows_handlers.py）
def on_settings(ui):
    result = ui.open_modal("settings.json", data={"name": ui.get("name")})
    if result is not None:                  # キャンセル・× のときは None
        ui.set("name", result["name"])


def on_help(ui):
    ui.open("about.json", done=help_closed)


def help_closed(ui, result):                # ui は開いた側（元の画面）の ui
    ui.set("result", "ヘルプを閉じました")
```

```python
# 開かれる側（settings_handlers.py）
def startup(ui):
    ui.set("name", ui.data["name"])         # 渡された値は ui.data


def on_ok(ui):
    ui.close({"name": ui.get("name")})      # 結果を返して閉じる


def on_cancel(ui):
    ui.close()                              # 結果なし（None）で閉じる
```

| メソッド | 説明 |
|---|---|
| `ui.open_modal(レイアウト, data=None)` | 画面を開き、**閉じるまで待つ**（その間、元の画面は操作できない）。開いた画面が `ui.close(結果)` で渡した結果を返す（× で閉じたときは `None`） |
| `ui.open(レイアウト, data=None, done=None)` | 画面を開いて**すぐ戻る**（開いたまま、元の画面も操作できる）。閉じたら `done(ui, 結果)` を呼ぶ。開いた画面の `ui` を返す |

- レイアウトのパスは、**開く側のレイアウトがあるフォルダ**からの相対パス（絶対パスも可）
- 開いた画面でも、startup / shutdown・タイマー・別スレッド・書き間違いの警告は、その画面ごとに働く
- handlers は画面を開くたびに読み込み直すので、handlers のグローバル変数は画面ごとに別になる。
  画面どうしで値をやり取りするときは `data` と結果を使う
- 画面を閉じると、その画面から開いた画面も先に閉じる（メイン画面を閉じると全部閉じて終了）。
  そのとき、開いた画面の `shutdown` が `False` を返したら、全体の閉じる処理を取りやめる
- 開いた側の画面が閉じる途中で閉じられた画面については、`done` を呼ばない
- レイアウトが見つからない・読めないときは、`ui.open` / `ui.open_modal` がエラーになる（画面は開かない）

## パネルに別の画面を埋め込む（パーツ）

画面が大きくなったら、一部をパネルごと別のレイアウトのファイルに分けられます。
パネルに `"file"` を書くと、そのファイルのレイアウトが、パネルの中に**小さな画面（パーツ）**として埋め込まれます。

```json
{"id": "left", "type": "panel", "text": "", "x": 0, "y": 0, "w": 6, "h": 3, "file": "parts/counter.json"},
{"id": "right", "type": "panel", "text": "", "x": 6, "y": 0, "w": 6, "h": 3, "file": "parts/counter.json"}
```

パーツは、自分の部品の id・handlers（`counter.json` なら `counter_handlers.py`）・`ui` を持つ画面です
（動くサンプルは [examples/screens/ledger](../examples/screens/ledger/)。それを 1 から作る [チュートリアル 3](tutorial-parts.md) もある）。
id はパーツの中だけで決まるので、同じファイルを 1 つの画面に何回でも埋め込めます（上の例は 2 回）。
画面とパーツは、次の窓口でやり取りします。

```python
# パーツの側（parts/counter_handlers.py）。ui はパーツの ui
count = 0                                   # パーツごとに別（handlers はパーツごとに読み込む）


def on_plus(ui):
    global count
    count += 1
    ui.set("value", str(count))             # パーツの中の部品
    ui.emit("changed", count)               # 埋め込んだ側に知らせる


def reset(ui, to=0):                        # 埋め込んだ側から ui.part(...).call("reset") で呼ぶ
    global count
    count = to
    ui.set("value", str(count))
```

```python
# 埋め込んだ側（main_handlers.py）。ui は画面の ui
def on_left_changed(ui, n):                 # パネル left のパーツが ui.emit("changed", n) したとき
    ui.set("total", f"左が {n} になりました")


def on_reset(ui):
    ui.part("left").call("reset")           # パーツの handlers の関数を呼ぶ
    ui.part("right").set("value", "0")      # パーツの部品を直接読み書きしてもよい
```

| メソッド | 説明 |
|---|---|
| `ui.part(パネルのid)` | パネルに埋め込んだパーツの `ui`。パーツの部品を `ui.part("left").get("value")` のように読み書きできる |
| `ui.parts()` | 埋め込んだパーツの `{パネルのid: ui}` |
| `ui.part(...).call(関数名, ...)` | パーツの handlers の関数 `関数名(ui, ...)` を呼び、戻り値を返す（`ui` はパーツの ui） |
| `ui.emit(名前, ...)` | パーツの handlers から、埋め込んだ側の `on_<パネルのid>_<名前>(ui, ...)` を呼ぶ（`ui` は埋め込んだ側の ui）。無ければ何もしない |

- パネルに `"data": {"title": "売上", "rows": 5}` のように書くと、そのパーツの `ui.data` に渡る（パーツごとに別の写し）。
  同じファイルを、埋め込む所ごとに違う見出しや項目で使い回せる。エディタでは、メニューの「パネル」の
  「パーツに渡す値（data）...」で、JSON で書く

  ```python
  # パーツの側
  def startup(ui):
      ui.set("title", (ui.data or {}).get("title", ""))   # data を書いていないパネルでは None
  ```

- `"file"` は、埋め込む側のレイアウトがあるフォルダからの相対パス。分けたファイルは、ふつうのレイアウトのファイルなので、
  それだけをエディタで開いたり、`hougan run` で動かしたりできる
- `"file"` に `"パッケージ:パス"`（`"mykit:parts/counter.json"`）と書くと、入れてある Python のパッケージのフォルダからの
  相対パスになる（パーツをパッケージにまとめて、いくつものアプリで写さずに使う）。パーツの handlers も、そのパッケージの中の
  ものを使う。パッケージが無いと、問題として知らせる。hougan のエディタのパーツも `"hougan:editor/ui/editor_palette.json"` で
  埋め込める。エディタは、パッケージの中のパーツを「中を編集」では書き換えない
- マスの大きさは、埋め込む側の画面のものを使う（分けたファイルの `cell` は使わない）。パネルより中身が大きければスクロールする
- パネルの中にはみ出さずに入るのは、パネルと同じ `w` x `h` マス（見出しがあれば、縦は `h - 1` マス）。部品の周りの余白を
  枠線に重ねるので、ちょうど入る。分けたファイルの方眼がこれより大きい（スクロールする）、または伸びる列・行が無くて
  2 マス以上小さい（余白が空く）と、エディタで保存するとき・「問題を調べる」で知らせる。
  エディタでは、パネルを選んでメニューの「パネル」の「パネルを中身の大きさに合わせる」で、ちょうど入る大きさにできる
- パーツの `startup` は、埋め込んだ側の画面の `startup` より先に呼ばれる（画面の `startup` で、もう `ui.part(...)` を使える）
- 画面を閉じるとき、パーツも一緒に閉じる。閉じるときの確認はパーツのものから聞き、`shutdown` もパーツのものが先に呼ばれる。
  パーツの handlers で `ui.close()` を呼ぶと、埋め込んだ側の画面ごと閉じる
- パーツの handlers の `on_key_〜` は、カーソルがパーツの中にあるときだけ呼ばれる。そのときは、埋め込む側の画面の
  同じキー（メニューの項目のキー・`on_key_〜`）より先に呼ばれ、埋め込む側のものは呼ばれない。カーソルがパーツの外なら、
  埋め込む側のものが呼ばれる
- パーツのメニューバー（`menu`）は使われない。右クリックメニュー（`popups`）は使える
- パーツの handlers の `ui.emit("名前")` を受ける `on_<パネルのid>_<名前>` が、埋め込む側の handlers に無いと、問題として知らせる
- パーツの中にパーツを埋め込んでもよい。ファイルどうしが読み合っていると、問題として知らせる
- エディタでは、埋め込むパネルの中には入れない。ダブルクリックでそのファイルをエディタの上に
  開いて直せ（閉じると元の画面に戻る）、方眼には中身が灰色で出る。メニューの「パネル」で、パネルの中身を別のファイルに分ける・
  空のパーツを作って埋め込む・ファイルを埋め込む・埋め込みをやめて取り込む、ができる。「ファイル」の「問題を調べる（F7）」は、埋め込んだファイルの中まで調べる

## ダイアログ

メッセージの表示や、確認・入力・ファイル選択のダイアログを出します。どれもその画面の前面に開き、閉じるまで待ちます。

```python
import json


def on_save(ui):
    path = ui.ask_save_file(filetypes=[("JSON", "*.json")], default_ext=".json")
    if path is None:                            # キャンセル
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ui.values(), f, ensure_ascii=False)
    ui.alert("保存しました")
```

| メソッド | 説明 | 戻り値 |
|---|---|---|
| `ui.alert(メッセージ, title="お知らせ")` | メッセージを表示する | なし |
| `ui.confirm(メッセージ, title="確認")` | 「はい／いいえ」で聞く | はいなら `True`、いいえなら `False` |
| `ui.ask_yes_no_cancel(メッセージ, title="確認")` | 「はい／いいえ／キャンセル」で聞く | はいなら `True`、いいえなら `False`、キャンセル（× で閉じた）なら `None` |
| `ui.ask_text(メッセージ, title="入力", initial="")` | 文字を入力してもらう | 入力された文字。キャンセルなら `None` |
| `ui.ask_int(メッセージ, title="入力", initial=None, min=None, max=None)` | 整数を入力してもらう。整数でないときや `min`〜`max` に入らないときは、知らせて聞き直す | 入力された整数。キャンセルなら `None` |
| `ui.ask_open_file(title="開く", filetypes=None)` | 開くファイルを選んでもらう | ファイルのパス。キャンセルなら `None` |
| `ui.ask_save_file(title="保存", filetypes=None, default_ext="")` | 保存先を選んでもらう | ファイルのパス。キャンセルなら `None` |

`filetypes` は `[("JSON", "*.json"), ("テキスト", "*.txt")]` の形で書きます。
`default_ext`（例: `".json"`）は、拡張子を付けずに入力されたときに足されます。

## ウィンドウとそのほか

| メソッド | 説明 |
|---|---|
| `ui.set_title(文字)` | ウィンドウのタイトルを変える（例: 開いているファイルの名前を出す）。`hougan.embed.frame` で埋め込んだ画面では何もしない |
| `ui.open_url(url)` | url のページを既定のブラウザで開く（YouTube の動画のページなども）。開けたら `True`。WSL では Windows 側のブラウザで開く（`wslview` があればそれを、無ければ `explorer.exe` を使う） |
| `ui.copy_text(文字)` | 文字をクリップボードにコピーする（ほかのアプリに貼り付けられる）。数なども文字にしてコピーする。Linux では、アプリを閉じるとコピーした文字が消えることがある |
| `ui.paste_text()` | クリップボードの文字を返す。空のときや、画像のような文字でないもののときは `""` |

| 属性 | 説明 |
|---|---|
| `ui.data` | 画面を開くときに渡された値（[別の画面を開く](#別の画面を開く)）。メイン画面は `hougan.runner.run(..., data=...)` で渡された値（`hougan run` で動かしたときは `None`） |
| `ui.parent` | この画面を開いた側の画面の `ui`（メイン画面は `None`） |
| `ui.root` | その画面の tkinter のウィンドウ。上の機能で足りないときに tkinter を直接使う。メイン画面は `tk.Tk`、`ui.open` などで開いた画面は `tk.Toplevel`、`hougan.embed.frame` で既存のアプリに埋め込んだ画面は `tk.Frame` |

## サンプル

| サンプル | 見どころ |
|---|---|
| examples/screens/windows | 別の画面を開く（`on_sb2` がモーダル、`on_sb3` が非モーダル）。開かれる側は settings.json と about.json |
| examples/screens/ledger | パネルに同じ tally.json をパーツとして 2 つ埋め込む（`data`・`ui.emit`・`ui.part(...).call`・パーツのキー） |
| examples/apps/memo | 保存していない変更があるときだけ閉じるときに確認する、ファイルを開く・保存するダイアログ |
| examples/widgets/image | `ui.open_url` でブラウザを開く |
| examples/apps/calc | Ctrl+C / Ctrl+V で、表示している数をコピー・貼り付けする（`ui.copy_text` / `ui.paste_text`） |
| examples/apps/layout | 試しに開く（`ui.open`）、閉じるときの確認、ファイルのダイアログ、タイトルにファイル名を出す |
