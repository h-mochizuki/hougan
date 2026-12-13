# 方眼GUI（gridgui）

方眼紙に部品を置いてGUIを作るエディタと、作ったGUIを動かす実行側です。Python標準ライブラリ(tkinter)だけで動きます。

## 準備
[uv](https://docs.astral.sh/uv/) で Python を入れて動かします（uv の Python には tkinter が同梱されているので、別途インストールは不要）。
- Linux / WSL2: `curl -LsSf https://astral.sh/uv/install.sh | sh`（brew なら `brew install uv`）
- Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- その後 `uv python install` で Python を入れる

WSL2 は Windows 11（または WSLg 対応の Windows 10）なら、そのままウィンドウが出ます。
日本語が文字化けする・日本語入力ができない場合は [docs/wsl2-setup.md](docs/wsl2-setup.md) を参照。

## 使い方
```
uv run gridgui-editor examples/sample.json     # エディタ（ファイル名は省略可）
uv run gridgui-run examples/sample.json        # 実行だけする（エディタの F5 でも同じ）
```
初回の `uv run` で仮想環境（.venv）が作られ、gridgui がそこにインストールされます。

### ファイル構成
```
src/gridgui/   本体（core: レイアウトデータ / editor: エディタ / runner: 実行側）
examples/      サンプル（sample.json と、その動作 sample_handlers.py）
tests/         テスト
tools/         環境設定用の補助スクリプト（docs/wsl2-setup.md 参照）
docs/          ドキュメント
```

### エディタの操作
1. 左の一覧から部品を選び、方眼をクリック（最小サイズで配置）かドラッグ（大きさ指定）
2. 「▶ 選択・移動」で、部品をドラッグ移動／右下の赤い■で大きさ変更／矢印キーで1マス移動
3. 右の欄で id・文字・位置・大きさを数字で直せる（最小サイズ未満・重なり・範囲外は拒否）
4. パネル／タブはダブルクリックで中身を編集（「↑ 上の階層へ」で戻る）。中身の大きさが枠より大きいと、実行時にスクロールバーが出る
5. Ctrl+Z 元に戻す / Ctrl+Y（または Ctrl+Shift+Z）やり直す / Delete 削除 / Ctrl+S 保存 / F5 実行
6. Ctrl+D（または「複製」ボタン）で選択中の部品を複製。右か下の空いている場所に置き、id は自動で付け直す（greet → greet2）。パネル／タブは中の部品ごと複製
7. 部品を選んで「動作を書く」（Ctrl+E）で、handlers ファイルに `on_<id>(ui)` のひな形を追加（下の「動作をつける」）

### 動作をつける
`<レイアウト名>_handlers.py`（または handlers.py）に `def on_<部品id>(ui):` を書くと、ボタン等の操作で呼ばれます。
`ui.get("id")` / `ui.set("id", 値)` / `ui.set_items("id", [...])`。例は examples/sample_handlers.py。

ひな形はエディタで作れます。
- 部品を選んで「動作を書く」ボタン（または Ctrl+E、編集メニュー）で、その部品の `on_<id>(ui)` を追加する
- 編集メニューの「動作をまとめて書く（全部品）」で、パネルやタブの中も含めて、まだ無い分をまとめて追加する
- ファイルが無ければ作り、既にある関数には手を付けない。対象は操作で呼ばれる部品（ボタン・入力欄・チェック・選択肢・リスト）だけ
- レイアウトを一度も保存していなければ、先に保存先を聞く（ファイル名がレイアウトの保存先で決まるため）

画面の始まりと終わりの処理も書けます（どちらも省略可）。
```python
def startup(ui):    # 画面ができた直後に1回。初期データの読み込みなど
    ui.set("result", "準備できました")

def shutdown(ui):   # × や ui.close() で閉じるとき。保存・後片付けなど
    return True     # False を返すと閉じるのを取りやめる

def on_quit(ui):    # 例: 「終了」ボタン（id: quit）で閉じる
    ui.close()      # shutdown を通って閉じる。取りやめられたら False が返る
```

タイマーで定期的に処理を動かせます。呼ばれる関数は `fn(ui)` の形です。
```python
ui.every(1000, tick)   # 1000ミリ秒ごとに tick(ui) を呼ぶ（止めるための番号が返る）
ui.after(3000, hello)  # 3秒後に1回だけ hello(ui) を呼ぶ
ui.cancel(tick)        # 止める（関数か、返された番号を渡す）
```
- 画面を閉じると、動いているタイマーは自動で止まる
- タイマーの処理は画面と同じスレッドで動くので、重い処理を書くとその間は画面が固まる（次の「重い処理」を使う）

重い処理（通信・大きなファイルの処理など）は別スレッドで動かすと、その間も画面を操作できます。
```python
def on_load(ui):
    path = ui.get("path")                     # 画面の値はスレッドを始める前に読む
    ui.run_in_thread(lambda: read_big_file(path), done=show)

def show(ui, result):                         # 終わったら画面側で呼ばれる
    ui.set("result", result)
```
- 別スレッドで動く関数の中では `ui.get` / `ui.set` を使わない（Tk の部品は画面側のスレッドからしか触れない）
- 途中経過を画面に出すときは `ui.post(fn, 引数...)` を使う。画面側で `fn(ui, 引数...)` が呼ばれる
- 例は examples/sample_handlers.py の `on_sb1`（右側の「重い処理」ボタン）

handlers の中でエラーが起きると、どの関数で何が起きたかをダイアログで知らせます（詳細なトレースバックはターミナルに出ます）。
- エラーが起きても画面は動き続ける。繰り返しのタイマーはそこで止まる
- shutdown でエラーが起きた場合は、閉じられなくならないよう、知らせたうえで閉じる
- handlers ファイル自体が読み込めない（文法エラーなど）場合は、知らせたうえで動作なしの画面を出す

書き間違いも知らせます。
- 起動時に、レイアウトに無い id を指す `on_<id>`（例: `on_gret`）があれば警告する（「もしかして 'greet'？」と候補も出す）。レイアウト自体の問題（重なり・はみ出しなど）も同じ警告に出る
- `ui.get` / `ui.set` などでレイアウトに無い id を指定すると、「id 'xxx' の部品はレイアウトにありません」とエラーで知らせる

### レイアウトファイル（JSON）
```json
{
  "title": "サンプル画面",
  "cell": 32,
  "panel": {
    "cols": 24, "rows": 14,
    "widgets": [
      { "id": "greet", "type": "button", "text": "あいさつ", "x": 7, "y": 0, "w": 3, "h": 1 }
    ]
  }
}
```

| 項目 | 意味 |
|---|---|
| `title` | ウィンドウのタイトル |
| `cell` | 1マスの一辺（px） |
| `panel.cols` / `panel.rows` | 画面の大きさ（マス） |
| `panel.widgets` | 置く部品の一覧。各部品は `id`（handlers から呼ぶ名前）・`type`（部品の種類）・`text`・`x` `y` `w` `h` を持つ |

- 位置・大きさ（`x` `y` `w` `h` `cols` `rows`）はすべてマス単位。左上が (0, 0)
- `cell` はマスをピクセルに直す倍率。実際の位置は `x × cell`、大きさは `w × cell`（部品の周りに 2px の余白あり）。
  例: cell=32 なら 24×14 マスの画面は 768×448px。値を変えると配置はそのままで全体が拡大・縮小する（エディタの「1マスの大きさ(px)...」で 16〜96 に変更可）
- `text` は表示文字や初期値。listbox / combobox / tabs はカンマ区切りで項目を並べる
- panel / tabs は中に自分の `panel`（tabs は `tabs: [{"title", "panel"}]`）を持ち、中の部品の位置はその左上からのマス数

## 部品と最小サイズ（横×縦マス）
ラベル1×1 / ボタン2×1 / 入力欄3×1 / 表示欄3×1 / チェック2×1 / 選択肢3×1 / リスト3×3 / 複数行入力4×3 / 進捗バー3×1 / パネル3×3 / タブ4×4

## 開発
```
uv run pytest          # テスト（画面が無い環境では runner のテストはスキップ）
uv run ruff check .    # 静的チェック
uv run ruff format .   # コードの整形（README などの Markdown は対象外）
```
main への push と pull request では、GitHub Actions（`.github/workflows/ci.yml`）で上の 3 つ（整形は確認のみ）が自動で実行されます。
