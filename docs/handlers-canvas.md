# キャンバスと自由枠

線や図形を描いてマウスで操作する「キャンバス」と、中身を tkinter で自由に作る「自由枠」の説明です。
handlers の基本は [handlers の書き方](handlers.md) を見てください。

## キャンバスに描く

キャンバス（canvas）は、線・四角・丸・文字・画像を描ける部品です。お絵描き・図・簡単なゲームに使えます。
`ui.canvas(id)` で描く窓口を取り出して描きます。

```python
def on_paper(ui):                                 # キャンバス paper で左ボタンを押した
    cv = ui.canvas("paper")
    x, y = cv.mouse                               # 押した位置（px。左上が 0, 0）
    cv.oval(x - 3, y - 3, x + 3, y + 3, fill="black")


def on_paper_drag(ui):                            # 押したまま動かした: 1 つ前の位置から線を引く
    cv = ui.canvas("paper")
    cv.line(*cv.prev_mouse, *cv.mouse, color="red", width=4)
```

| 書き方 | すること |
|---|---|
| `cv.line(x0, y0, x1, y1, color="black", width=2, dash=None)` | 線を引く（点を続けて書くと折れ線） |
| `cv.rect(x0, y0, x1, y1, color="black", fill="", width=1, dash=None)` | 四角を描く（`fill` に色を書くと中を塗る） |
| `cv.oval(x0, y0, x1, y1, color="black", fill="", width=1, dash=None)` | 四角 (x0, y0)〜(x1, y1) に収まる丸を描く |
| `cv.text(x, y, 文字, color="black", size=None, anchor="nw", width=None, family=None, bold=False)` | 文字を書く（`anchor="center"` なら (x, y) が真ん中。`width` に px を書くと、その幅で折り返す。`family` に書体の名前を書くとその書体で、`bold=True` なら太字で書く。拡大・縮小しても保つ） |
| `cv.image(x, y, "picture.png", anchor="nw")` | 画像（PNG・GIF）を置く。ファイル名はレイアウトのファイルからの相対パスでもよい |
| `cv.clear()` | 全部消す |
| `cv.size` | キャンバスの今の大きさ (幅, 高さ)（px。ウィンドウを広げると変わる） |
| `cv.tk` | tkinter の `tk.Canvas` そのもの（ここに無いことをしたいときに直接使う） |

- 位置は px で数える。左上が (0, 0)。1 マスの大きさは画面の DPI で変わるので、大きさに合わせて描くときは `cv.size` を使う
- 色は `"black"` `"red"` や `"#ff8800"` のように書く
- キャンバスの背景の色は、レイアウトの `text`（エディタの「文字」の欄）に色を書いて決める（省略すると白）
- キャンバスは値を持たないので、`ui.get` / `ui.set` は使えない
- 線・四角・丸は、`dash=True` を書くと破線になる（四角・丸は枠が破線）。`dash=(6, 2)` のように、
  線の長さとすき間の長さ（px）を決めることもできる（`(6, 2, 2, 2)` のように続けると一点鎖線）。
  拡大・縮小すると、長さも一緒に変わる。選んでいる範囲の枠や、ドラッグ中の見本などに使う
- Linux では、太さ 2 以上の四角・丸の枠は、破線にならず実線で描かれる（Tk の決まり）。
  太い破線の四角がほしいときは、`cv.line(x0, y0, x1, y0, x1, y1, x0, y1, x0, y0, width=3, dash=True)`
  のように、四隅をつなぐ線で描く

```python
cv.rect(x0, y0, x1, y1, color="blue", dash=True)    # 選んでいる範囲の枠
cv.line(0, 100, 300, 100, color="gray", dash=(2, 4))  # 点線
```

### 描いたものを扱う

描く関数は、描いたものの**番号**を返します。この番号で、あとから動かす・消す・色を変えるなどができます。

描くときに `tag="名札"` を付けておくと、番号の代わりに名札を書いて、その名札のもの全部をまとめて扱えます
（`tag=["box", "red"]` のように、いくつも付けられます）。

```python
def startup(ui):
    cv = ui.canvas("board")
    cv.rect(10, 10, 60, 40, fill="pink", tag="box")
    cv.text(35, 25, "A", anchor="center", tag="box")


def on_move_right(ui):                            # 名札 box の付いたもの（四角と文字）をまとめて動かす
    ui.canvas("board").move("box", 10, 0)
```

| 書き方 | すること |
|---|---|
| `cv.move(番号, dx, dy)` | (dx, dy) だけ動かす |
| `cv.move_to(番号, x, y)` | 囲む四角の左上が (x, y) になるように動かす |
| `cv.delete(番号)` | 消す |
| `cv.coords(番号)` / `cv.coords(番号, x0, y0, x1, y1)` | 位置を読む（四角なら `[x0, y0, x1, y1]`）/ 変える（大きさも変わる） |
| `cv.bbox(番号)` | 囲む四角 (x0, y0, x1, y1)（無ければ `None`） |
| `cv.kind(番号)` | 種類（`"line"` `"rect"` `"oval"` `"text"` `"image"`。無ければ `None`） |
| `cv.change(番号, color=, fill=, width=, text=, size=, dash=)` | 色・塗り・太さ・文字・文字の大きさ・破線を変える（書いたものだけ。`dash=False` で実線に戻す） |
| `cv.style(番号)` | 色などを辞書で読む（四角なら `{"color": "red", "fill": "", "width": 1.0, "dash": False}`。破線なら `dash` は `(4, 3)` のような長さの組。文字なら `color`・`text`・`size`（書いていれば `family`・`bold` も）） |
| `cv.to_front(番号)` / `cv.to_back(番号)` | いちばん手前に出す / いちばん奥にやる |
| `cv.item_at(x, y)` | (x, y) にあるもののうち、いちばん手前のものの番号（無ければ `None`） |
| `cv.items_at(x, y)` | (x, y) にあるものの番号のリスト（手前から） |
| `cv.items_in(x0, y0, x1, y1)` | 四角の中にすっぽり入っているものの番号のリスト（範囲で選ぶのに使う） |
| `cv.items()` / `cv.items("名札")` | 描いたもの全部 / その名札のものの番号のリスト（描いた順） |
| `cv.tags_of(番号)` / `cv.add_tag(番号, "名札")` / `cv.remove_tag(番号, "名札")` | 名札を読む・付ける・外す |

中を塗っていない四角・丸は、`cv.item_at` などでは枠の線の上だけで見つかります。
中でも見つけたいときは、背景と同じ色で塗ってください（`fill="white"`）。

### マウスで操作する

キャンバスをマウスで操作すると、次の関数が呼ばれます（書いたものだけ）。

| 関数 | 呼ばれるとき |
|---|---|
| `on_<id>(ui)` | 左ボタンを押した |
| `on_<id>_drag(ui)` | 左ボタンを押したまま動かした |
| `on_<id>_release(ui)` | 左ボタンを離した |
| `on_<id>_double(ui)` | 左ボタンでダブルクリックした（2 回目に押したとき。`on_<id>` は 1 回目だけ呼ばれる） |
| `on_<id>_right(ui)` | 右ボタンを押した（[右クリックメニュー](handlers-menus.md#右クリックメニュー)を出すのに使う） |
| `on_<id>_wheel(ui)` | ホイールを回した（この関数があると、ホイールで画面もキャンバスもスクロールしない。ふだんどおりスクロールさせたいときは、中で `cv.scroll_wheel()` を呼ぶ） |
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

`ui.disable` で使えなくすると、マウスで操作しても `on_<id>` などは呼ばれません。

### 広い範囲をスクロールする・拡大・縮小する

`cv.set_scroll_area(幅, 高さ)` で描く範囲を決めると、キャンバスより広く描けて、スクロールバーが出ます。
ホイールで上下に、Shift を押しながらだと左右にスクロールします（`on_<id>_wheel` が無いとき）。
`cv.set_zoom(倍率)` で拡大・縮小できます。

拡大・縮小やスクロールをしていても、**座標はいつも描いたときのまま**です。
`cv.mouse` も `cv.coords` も `cv.item_at` も、描いたときの座標で読み書きするので、
スクロールや倍率の分を自分で計算する必要はありません。

| 書き方 | すること |
|---|---|
| `cv.set_scroll_area(幅, 高さ)` | 描く範囲を (0, 0)〜(幅, 高さ) にし、スクロールバーを出す（`None` を書くと元に戻す） |
| `cv.scroll_area` | 描く範囲 (幅, 高さ)（決めていなければ `None`） |
| `cv.scroll_to(x, y)` / `cv.scroll_by(dx, dy)` | 見えている範囲の左上を (x, y) にする / (dx, dy) だけずらす（範囲の端で止まる） |
| `cv.view` | いま見えている範囲 (x0, y0, x1, y1) |
| `cv.set_zoom(倍率, x, y)` | 拡大・縮小する（0.1〜10。`2` なら 2 倍）。線の太さ・文字の大きさも変わる。(x, y) を書くと、そこが画面の同じ場所に残る（書かなければ見えている範囲の真ん中） |
| `cv.zoom` | 今の倍率（等倍なら `1`） |
| `cv.scroll_wheel()` | `on_<id>_wheel` の中で呼ぶと、`on_<id>_wheel` が無いときと同じようにスクロールする（Shift を押していれば横。描く範囲を決めていなければ何もしない） |
| `ui.scale` | 画面の 1 マスにかかった倍率（画面の DPI などで決まる。1 マスがレイアウトで 32px、画面で 48px なら `1.5`）。レイアウトのマスに合わせて描くときは、1 マスを `レイアウトの1マス * ui.scale` px にする |

画像は、位置だけが変わり、大きさは変わりません。

```python
def startup(ui):
    ui.canvas("board").set_scroll_area(2000, 1500)   # キャンバスより広い 2000×1500 に描く


def on_board_wheel(ui):                           # Ctrl+ホイールで、マウスの所を中心に拡大・縮小
    cv = ui.canvas("board")
    if cv.ctrl:
        zoom = cv.zoom * (1.25 if cv.wheel > 0 else 0.8)
        cv.set_zoom(min(4, max(0.25, zoom)), *cv.mouse)
    else:                                         # on_board_wheel があると自動ではスクロールしないので、
        cv.scroll_wheel()                         # ふだんどおりスクロールさせる（Shift なら横）
```

### キーで操作する

マウスのボタンを押すと（左・右・ダブルクリック）、キャンバスにカーソル（キーボードの入力先）が移ります。
そのあとは、Delete や矢印のような修飾キーの無いキーの `on_key_<キー>` も呼ばれます
（[ショートカットキー](handlers-menus.md#メニューに無いショートカットキー)）。

```python
def on_key_delete(ui):                            # キャンバスを押したあと Delete: 選んだ図形を消す
    ui.canvas("board").delete("selected")         # 選んだ図形には、名札 selected を付けておく
```

## 自由枠に好きな部品を置く

自由枠（custom）は、方眼の上では場所だけを決めておき、中身を Python（tkinter）で自由に作る部品です。
動画・グラフ・自作の部品など、hougan に無いものを画面に置くのに使います。

```python
import tkinter as tk


def build_memo(ui, frame):                        # 自由枠 memo の中身を作る
    canvas = tk.Canvas(frame, bg="white")         # frame（tk.Frame）の中に、好きな部品を置く
    canvas.pack(fill="both", expand=True)         # 枠いっぱいに広げる
    return canvas                                 # 返したものは ui.custom("memo") で取り出せる
```

- `build_<id>(ui, frame)` は、画面のほかの部品がすべてできてから、`startup` の前に 1 回呼ばれる（中で `ui.get` などを使ってよい）。
  エディタで自由枠を選んで「動作を書く」（Ctrl+E）と、ひな形ができる
- `ui.custom(id)` で、`build_<id>` が返したものを取り出せる（何も返さなければ、枠の `tk.Frame`）
- 返したものに `get()` / `set(値)` があれば、`ui.get(id)` / `ui.set(id, 値)` がそれを呼ぶ（`ui.values()` にも入る）。
  無いのに `ui.get` / `ui.set` を使うとエラーになる
- 位置・大きさ・伸びる列と行・`ui.hide` / `ui.show` は、ほかの部品と同じように効く
- `ui.disable` は、中に置いた tkinter の部品のうち、使えない状態にできるもの（`state` を持つもの）を変える
- `ui.focus` は、返したものに `focus_set()` があればそこへ、無ければ枠へカーソルを移す
- `build_<id>` が無い自由枠や、自由枠でない部品を指す `build_<id>` は、画面を開くときとエディタで保存するときに警告する

### 中身を作る関数を、レイアウトに書く（use）

同じ中身の自由枠をいくつもの画面で使うとき（自分で作った部品を、別のモジュールやパッケージにまとめたときなど）は、
`build_<id>` を画面ごとに書く代わりに、自由枠に中身を作る関数を書けます。

```json
{"id": "player", "type": "custom", "x": 0, "y": 0, "w": 12, "h": 8,
 "use": "videoplayer.widget:Player", "options": {"controls": true}}
```

```python
# videoplayer/widget.py（use に書いたモジュール）
import tkinter as tk


class Player:
    def __init__(self, ui, frame, options):       # (ui, frame, options) で呼ばれる
        self.ui = ui
        tk.Label(frame, text="ここに動画").pack(fill="both", expand=True)

    def finished(self):                            # 再生し終わったら
        self.ui.notify("player", "ended")          # handlers の on_player_ended(ui) を呼ぶ


Player.events = {"ended": "最後まで再生したとき"}  # 知らせる名前と、そのタイミング
```

- `"use"` は `"モジュール:関数"`。その関数が `(ui, frame, options)` で呼ばれ、返したものは `build_<id>` と同じように
  `ui.custom(id)` で取り出せる（`get()` / `set(値)` も同じ）。`"options"` は、その関数に渡す値（部品ごとに別の写し）
- モジュールは、画面のファイルと同じフォルダに置くか、Python のパッケージとして入れておく。読めないときは、
  画面を開くときと「問題を調べる」で、そのことを知らせる
- 中身から `ui.notify(id, "名前", ...)` を呼ぶと、handlers の `on_<id>_<名前>(ui, ...)` が呼ばれ、その戻り値が返る
  （無ければ何もしない）。別のスレッドから呼んでもよい（画面の側で後から呼ぶ）
- 関数（クラス）に `events = {"名前": "タイミング"}` を付けておくと、「問題を調べる」が `on_<id>_<名前>` の
  打ち間違いを知らせ、エディタの「動作を書く」がそのひな形を書く。
  そのため、モジュールは重いライブラリを import の時点で読まず、作る関数の中で読むようにする
- エディタでは、自由枠を選んで「自由枠の作り方（use）...」で書ける。方眼には、自由枠の中に `use` の名前が出る

## サンプル

| サンプル | 見どころ |
|---|---|
| examples/canvas/paint | マウスで線を引くお絵描き（色・太さ・スタンプ） |
| examples/canvas/shapes | 図形を選ぶ・範囲で選ぶ・ドラッグで動かす・ホイールで大きさを変える・右クリックメニュー・Delete で消す。名札の使い方 |
| examples/apps/layout | キャンバスで作った、小さなレイアウトエディタ。マウスのイベントをひととおり使う。広い方眼のスクロールと拡大・縮小 |
| examples/widgets/custom | 自由枠。tk.Canvas の時計と、`get()` / `set(値)` を持つ星の評価の部品 |
