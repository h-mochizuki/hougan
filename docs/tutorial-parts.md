# チュートリアル 3: パーツで家計簿を作る

収入と支出を書き込んで、合計と残りを出す家計簿を、1 から作ります。
左右の「収入」「支出」は、同じ画面のファイル（`tally.json`）を 2 回埋め込んだものです。
このように、画面の一部を別のファイルに分けて埋め込んだものを **パーツ** と呼びます。

![完成した家計簿](images/examples/ledger.png)

このチュートリアルでは、次のものを使います。

- パネルに別のファイルを埋め込む（エディタのメニューの「パネル」）
- パーツに値を渡す（パネルの `data` と、パーツの `ui.data`）
- パーツから知らせる（`ui.emit`）・パーツの関数を呼ぶ（`ui.part(...).call`）
- パーツの中だけで効くキー

画面の作り方と動作のつけ方の基本は、[チュートリアル 1（ToDo 帳）](tutorial.md) で説明しています。先にそちらを終えておくと、読みやすくなります。

完成したものは [examples/screens/ledger](../examples/screens/ledger/) にあります（`uv run hougan examples run ledger` で動かせます）。
途中でうまく動かないときは、見比べてください。`uv run hougan examples copy samples ledger` で手元にコピーもできます。

## 1. 画面を作る

家計簿のフォルダを作り、エディタで開きます。

```bash
uv run hougan new ledger
uv run hougan edit ledger/ledger.json
```

画面の大きさとタイトルを決めます。

- 右の「いま編集中のパネル」の「横マス」に `20`、「縦マス」に `9` を入れて「適用」
- 設定メニューの「画面のタイトル...」で `家計簿（パーツ）`

部品を、下の表のとおりに置きます（左の一覧で種類を選び、方眼の上をドラッグして置き、右の「選択中の部品」で直す）。
2 つのパネルは、ここではまだ空です。中身は次の手順で、別のファイルに作ります。

| 部品 | id | 文字 | 位置 x, y | 大きさ w × h |
|---|---|---|---|---|
| パネル | `income` | （空） | 0, 0 | 10 × 7 |
| パネル | `spending` | （空） | 10, 0 | 10 × 7 |
| ラベル | `lbl_balance` | 残り | 0, 7 | 3 × 1 |
| 表示欄 | `balance` | （空） | 3, 7 | 7 × 1 |
| ボタン | `reset` | 全部消す | 14, 7 | 6 × 1 |
| ラベル | `note` | 左右は同じ tally.json を、見出しだけ変えて（data）埋め込んだもの | 0, 8 | 20 × 1 |

パネルの文字は空にしておきます（文字があると、パネルの上に見出しとして 1 マス使います）。
「残り」と `balance` は、「寄せ方」を「右」にすると、数が読みやすくなります。

Ctrl+S で保存します。

## 2. パーツを作る

左のパネル `income` を選び、メニューの「パネル」→「新しいパーツを作って埋め込む...」を選んで、
`ledger` フォルダに `tally.json` という名前で作ります。

パネルにちょうど入る大きさの空の画面 `tally.json` と、その動作のファイル `tally_handlers.py` ができて、パネルに埋め込まれます。
方眼のパネルには「→ tally.json」と出ます。

パネルをダブルクリックすると、`tally.json` がエディタの上に開きます（閉じると、元の画面に戻ります）。
右の「いま編集中のパネル」を見ると、「横マス」に `10`、「縦マス」に `7` が入っています。

設定メニューの「画面のタイトル...」で `収支の一覧（パーツ）` にして、部品を下の表のとおりに置きます。

| 部品 | id | 文字 | 位置 x, y | 大きさ w × h |
|---|---|---|---|---|
| ラベル | `title` | 見出し | 0, 0 | 10 × 1 |
| 入力欄 | `amount` | （空） | 0, 1 | 6 × 1 |
| ボタン | `add` | 足す | 6, 1 | 4 × 1 |
| リスト | `items` | （空） | 0, 2 | 10 × 4 |
| 表示欄 | `sum` | （空） | 0, 6 | 10 × 1 |

`sum` の「寄せ方」は「右」にします。`title` の文字「見出し」は仮のもので、動かすと「収入」「支出」に変わります（4 で渡します）。

パーツの id は、パーツの中で決まります。左右に同じ `tally.json` を埋め込んでも、`amount` や `sum` がぶつかることはありません。

Ctrl+S で保存して閉じると、元の画面のパネルに、`tally.json` の部品が灰色で出ます（見るだけで、ここでは選べません）。

## 3. 同じファイルを、もう 1 つのパネルに埋め込む

右のパネル `spending` を選び、メニューの「パネル」→「ファイルを埋め込む...」で、さっきの `tally.json` を選びます。
左右のパネルに、同じ部品が灰色で出ます。

Ctrl+S で保存し、F5 で開いてみます。左右に同じ入力欄・ボタン・リストが並びます。まだ動作はありません。

## 4. パーツに見出しを渡す

左右が同じでは、どちらが収入か分かりません。埋め込むパネルごとに、パーツへ値を渡します。

左のパネル `income` を選び、メニューの「パネル」→「パーツに渡す値（data）...」で、次のように書いて OK を押します。

```text
{"title": "収入"}
```

右のパネル `spending` にも、同じように `{"title": "支出"}` を書きます。

渡した値は、パーツの handlers で `ui.data` として読めます。`tally_handlers.py` をお好みのエディタで開いて、次のように書きます。

```python
amounts = []  # 足した金額（パーツごとに別）


def startup(ui):
    ui.set("title", (ui.data or {}).get("title", ""))
    show(ui)


def show(ui):
    ui.set_items("items", [f"{a:,} 円" for a in amounts])
    ui.set("sum", f"合計 {sum(amounts):,} 円")
```

`startup` は、パーツが開いたときに呼ばれます。`ui.data` は渡した値（渡していなければ `None`）です。

F5 で開くと、左に「収入」、右に「支出」と出ます。

## 5. パーツの動作を書く

金額を足す動作を書きます。`tally_handlers.py` に、次の関数を足します。

```python
def on_add(ui):
    text = ui.get("amount").strip().replace(",", "")
    if not text.isdigit():
        ui.alert("金額は 0 以上の整数（円）で入れてください")
        return
    amounts.append(int(text))
    ui.set("amount", "")
    changed(ui)


def on_amount(ui):  # 入力欄で Enter を押したときも、足す
    on_add(ui)


def changed(ui):
    show(ui)
```

`changed` は、金額が変わったときに呼ぶ関数です。今は出し直すだけで、6 で書き足します。

F5 で開いて、左右に金額を足してみてください。左に足した金額は、右には出ません。

同じ `tally_handlers.py` でも、パーツごとに別々に読み込むので、`amounts` はパーツごとに別になります。
同じパーツを何回埋め込んでも、それぞれが自分の値を持ちます。

## 6. 合計を画面に知らせる

下の「残り」は、収入の合計から支出の合計を引いたものです。
パーツの合計が変わったら、パーツから画面に知らせます。`tally_handlers.py` の `changed` を、次のようにします。

```python
def changed(ui):
    show(ui)
    ui.emit("changed", sum(amounts))
```

`ui.emit("changed", 合計)` は、埋め込んだ側の画面の `on_<パネルのid>_changed(ui, 合計)` を呼びます。
左のパネル（`income`）からは `on_income_changed`、右（`spending`）からは `on_spending_changed` です。

ここで、エディタのメニューの「ファイル」→「問題を調べる」（F7）を押してみてください。
`ui.emit("changed") で知らせても、ledger_handlers.py に on_income_changed がありません` のように、まだ受け取る関数が無いことを知らせます。

`ledger_handlers.py` に、受け取る関数を書きます。

```python
totals = {"income": 0, "spending": 0}


def startup(ui):
    show(ui)


def on_income_changed(ui, total):
    totals["income"] = total
    show(ui)


def on_spending_changed(ui, total):
    totals["spending"] = total
    show(ui)


def show(ui):
    ui.set("balance", f"{totals['income'] - totals['spending']:,} 円")
```

F5 で開いて、収入と支出を足すと、「残り」が変わります。もう一度 F7 を押すと、問題は無くなっています。

## 7. 「全部消す」でパーツの関数を呼ぶ

「全部消す」は、左右のパーツの金額を消します。パーツの中の値は、パーツの handlers に消してもらいます。

`tally_handlers.py` に、消す関数を足します。

```python
def reset(ui):
    """全部消す（埋め込んだ側から ui.part(...).call("reset") で呼ぶ）"""
    amounts.clear()
    changed(ui)
```

`ledger_handlers.py` に、ボタンの動作を書きます（エディタで「全部消す」を選んで Ctrl+E を押すと、ひな形が書き足されます）。

```python
def on_reset(ui):
    if ui.confirm("収入も支出も、全部消しますか？"):
        for pid in ("income", "spending"):
            ui.part(pid).call("reset")  # パーツが changed を知らせるので、残りも 0 に戻る
```

`ui.part("income")` は、パネル `income` に埋め込んだパーツの `ui` です。`.call("reset")` で、そのパーツの handlers の `reset(ui)` を呼びます。
`reset` は `changed` を呼ぶので、合計も知らされ、「残り」も 0 円に戻ります。

## 8. パーツの中だけで効くキー

最後に、間違えて足した金額を Ctrl+D で消せるようにします。`tally_handlers.py` に足します。

```python
def on_key_ctrl_d(ui):  # 最後に足した金額を消す
    if amounts:
        amounts.pop()
        changed(ui)
```

パーツの `on_key_〜` は、カーソルがそのパーツの中にあるときだけ呼ばれます。
左の入力欄で Ctrl+D を押すと収入の、右の入力欄で押すと支出の、最後の金額が消えます。

マウスを当てたときの説明（ツールチップ）を、エディタの「説明」の欄で付けておくと、キーがあることに気付いてもらえます
（完成形では、`amount` と `items` に付けてあります）。

F5 で開き、足す・Ctrl+D で消す・全部消す、を試してみてください。
完成したコードは [examples/screens/ledger](../examples/screens/ledger/) の `ledger_handlers.py`・`tally_handlers.py` と同じです。

## 9. 次に

家計簿を広げるなら、こんなことができます。

| やってみること | 使うもの |
|---|---|
| 金額と一緒に、何に使ったかも書く | パーツに入力欄を足し、リストを表（table）にする（[項目のある部品](handlers-widgets.md#項目のある部品選択肢リストラジオ表)） |
| 「貯金」のパネルを足す | パネルをもう 1 つ置いて `tally.json` を埋め込み、`data` で見出しを変える。`on_<パネルのid>_changed` を書く |
| 閉じても残す | 画面の側で、`ui.part(...).call` でパーツの値を読み書きする（保存の例は [チュートリアル 1](tutorial.md#6-保存と読み込み)） |
| パーツの大きさを変える | パーツのファイルの方眼を変えたら、元の画面でパネルを選んで「パネル」→「パネルを中身の大きさに合わせる」 |

パーツの決まりの詳しいことは [パネルに別の画面を埋め込む（パーツ）](handlers-screens.md#パネルに別の画面を埋め込むパーツ) にあります。
