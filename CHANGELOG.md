# 変更履歴

変更を入れたら、その都度「未リリース」の節に書き足します（リリースのときに版番号の見出しに変えます）。

## 未リリース

### 追加

- エディタで、いくつかの部品をまとめて扱えるようにした。Shift / Ctrl+クリックで選択に足す・外す、
  部品の無い所からのドラッグで範囲を選ぶ、Ctrl+A ですべて選ぶ。選んだ部品は、まとめて動かす・削除・複製できる
- エディタに、部品のコピー・切り取り・貼り付け（Ctrl+C / Ctrl+X / Ctrl+V）を追加した。
  別のパネルやタブにも貼れる（[エディタの使い方](docs/editor.md#コピーと貼り付け)）
- エディタの右の欄の入力欄で、Enter を押すと「適用」するようにした
- エディタに「整列」メニューを追加した。選んだ部品の端（左・右・上・下・中央）や幅・高さをそろえる、
  横や縦に等間隔に並べる。方眼の右クリックからも使える（[エディタの使い方](docs/editor.md#整列)）
- エディタで保存するときに、id の重複などレイアウトの問題と、handlers ファイルの呼ばれない `on_<id>`
  （レイアウトに無い id・操作しても呼ばれない部品を指すもの）を調べて知らせるようにした。
  handlers ファイルは実行せずに読む（[エディタの使い方](docs/editor.md#動作を書く動かす)）
- 表示欄やラベルなど、操作しても呼ばれない部品の `on_<id>` も、画面を開くときに警告するようにした
- エディタに「Tab の順番」メニューを追加した。部品に Tab キーで移る順番の番号を出し、
  選んだ部品の順番を変える・位置の順に並べ直す（[エディタの使い方](docs/editor.md#tab-キーで移る順番)）
- 「自由枠（custom）」部品を追加した。中身は handlers の `build_<id>(ui, frame)` で、tkinter の部品を自由に置いて作る。
  戻り値は `ui.custom(id)` で取り出せ、`get()` / `set(値)` があれば `ui.get` / `ui.set` で読み書きできる
  （[handlers の書き方](docs/handlers.md#自由枠に好きな部品を置く)、例は examples/custom.json）
- 「キャンバス（canvas）」部品を追加した。`ui.canvas(id)` で線・四角・丸・文字・画像を描き、
  マウスで押す・動かす・離すと `on_<id>` / `on_<id>_drag` / `on_<id>_release` が呼ばれる
  （[handlers の書き方](docs/handlers.md#キャンバスに描く)、例は examples/paint.json）
- エディタで部品の id を変えたとき、handlers の `ui.disable("id")`・`ui.focus("id")`・`ui.selected_index("id")` なども
  書き換えるようにした
- handlers から部品を使えなくする・隠す・カーソルを移す `ui.disable` / `ui.enable` / `ui.hide` / `ui.show` / `ui.focus`
  （と `ui.is_enabled` / `ui.is_shown`）、ウィンドウのタイトルを変える `ui.set_title` を追加した
  （[handlers の書き方](docs/handlers.md#使えなくする隠すカーソルを移す)）。
  サンプルの「重い処理」ボタンは、処理中は押せないようにした

### その他

- リリースページに、組み立て済みのファイル（wheel）と sdist を付けるようにした。
  wheel なら、インターネットにつながらない PC にも `pip install` で入れられる
- Windows で uv を使わずに入れる手順を [インストール](docs/install.md#windows-で-uv-を使わずに入れる) に書いた
- 変更履歴を、変更のたびに「未リリース」の節に書くようにした
- GitHub Actions と開発用のパッケージ（pytest・ruff）の新しい版を、Dependabot が毎週確かめて更新の pull request を出すようにした

## 0.2.1（2026-12-15）

### 追加

- `hougan --version`（`hougan.__version__`）で、入っている版を表示する

### 修正

- 閉じた画面がメモリから解放されなかった。入力欄がある画面を、既存のアプリに出したり（`hougan.embed`）
  `ui.open` で開いたりすると、閉じてもアプリが動いている間はメモリに残っていた
- `ui.open_modal` で開いた画面が、表示を待つ間に（タイマーなどで）閉じられると、エラーになっていた（macOS で起きやすい）
- スクロールできるパネルの上にマウスがあるまま画面を閉じると、マウスホイールの割り当てが残っていた

### その他

- リリースの手順を [開発](docs/development.md#リリース) に書いた
- 「ウインドウ」の表記を「ウィンドウ」にそろえた

## 0.2.0（2026-12-15）

### 追加

- **ウィンドウを広げられる画面**: パネルに「伸びる列」「伸びる行」（`grow_cols` / `grow_rows`）を決めると、
  その向きにウィンドウを広げられ、またぐ部品は伸び、右・下の部品はずれる。
  エディタでは右クリックか「いま編集中のパネル」の欄で決める（[画面の大きさ](docs/screen-size.md)）
- **高解像度の画面への対応**: 1 マスの大きさを画面の DPI に合わせて拡大する。
  `hougan run --scale 1.5` や環境変数 `HOUGAN_SCALE` で決め打ちもできる。Windows では OS による引き伸ばし（ぼやけ）を止める
- **エディタの拡大・縮小**: 方眼の表示を DPI に合わせて拡大し、Ctrl++ / Ctrl+- / Ctrl+マウスホイールで 50〜300% に変えられる
- **表（table）部品**: 列見出しを持つ表。`ui.set_items` で行を入れ、`ui.get` で選ばれた行を読む。
  行を選んだとき `on_<id>`、ダブルクリックで `on_<id>_double` が呼ばれる
- `ui.selected_index(id)`: リスト・表で選ばれている項目（行）の番号を読む
- `runner.run` / `embed.frame` / `embed.window` / `embed.modal` に `scale` 引数
- サンプル `examples/grow.json`（伸びる画面と表の見本）

### 修正

- Windows の Python 3.14 以前で、`hougan --help` などの出力をパイプやファイルに向けると、日本語を書けずに落ちていた

### その他

- CI に Windows と macOS を追加
- README を短くし、詳しい説明を `docs/` に分けた

## 0.1.0

- 最初の版（タグなし。0.2.0 より前のコミットはすべてこの版番号）。エディタ（`hougan edit`）、実行（`hougan run`）、handlers、別の画面を開く、既存の tkinter アプリへの埋め込み（`hougan.embed`）
