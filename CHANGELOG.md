# 変更履歴

変更を入れたら、その都度「未リリース」の節に書き足します（リリースのときに版番号の見出しに変えます）。

## 未リリース

### 追加

- ツリーで、子を開いたときに読めるようにした。子のリストの代わりに `None` を書くと「あとで読む」項目になり、
  使う人が開いたとき（▷・ダブルクリック・→ キー）に `on_<id>_open(ui)` が呼ばれる。そこで
  `ui.tree(id).set_children(パス, [...])` で中身を入れる。開いた項目は `opened_path`・`opened_value` で読む
  （[開いたときに読む](docs/handlers-widgets.md#開いたときに読む)）

### 変更

- ファイルの一覧のサンプル（examples/apps/files）を、フォルダを開いたときに中身を読む形にした

## 0.7.0（2026-12-17）

### 追加

- ツリー（`tree`）の部品。フォルダの中身のような、階層のある項目を出す。項目は `"りんご"`・
  `("果物", ["りんご"])`・`{"text": ..., "value": ..., "children": [...]}` で書き、根元からの文字のリスト（パス）で指す。
  `ui.selected_path`、`ui.tree(id)` で開く・閉じる・消す・選んだ項目の値を読む。右クリック（`on_<id>_right`）は
  押した項目を選んでから呼ぶ。`ui.set_items` で入れ直しても、開いていた所・選んでいた所はそのまま
  （[部品を読み書きする](docs/handlers-widgets.md#ツリー)）
- ファイルの一覧のサンプル（examples/apps/files）。ツリーにフォルダの中身を出し、右クリックでファイルを作る・
  名前を変える・消す
- パネルの「文字」を見出しにした。文字があると、枠線の左上に見出しの付いた枠（`LabelFrame`）になる。
  文字が無ければ今までどおり（[部品の一覧](docs/widgets.md)）。エディタの方眼にも見出しを出す
- layout のサンプルに、元に戻す・やり直す（Ctrl+Z / Ctrl+Y）と、部品のコピー・貼り付け（Ctrl+C / Ctrl+V。
  クリップボードに JSON の文字で入れる）を付けた。左の欄は、見出し付きのパネル（「置く部品」「選択中の部品」）でまとめた

### 変更

- エディタ（`hougan edit`）のコピー・切り取り・貼り付けで、本物のクリップボードを使うようにした。
  部品は JSON の文字で入るので、別に開いたエディタにも貼れる。layout のサンプルでコピーした部品も貼れる
  （[エディタの使い方](docs/editor.md#コピーと貼り付け)）

### 修正

- パネル・タブに、要らないスクロールバーが出ていた。中に何も置いていなくても、中を部品で埋めても、
  枠線の分（数 px）だけはみ出したことになっていた。スクロールが要るかは、中の部品が届いている所で決め、
  パネル・タブはマス目いっぱいに置いて、中の部品の周りの余白を枠線に重ねるようにした
  （macOS のタブは、見た目のテーマがページの周りに余白を取るので、中を最後の行まで部品で埋めると、
  今もスクロールバーが出る）

### その他

- 画面の画像（docs/images/）を撮ったときのサンプルの中身を記録し、サンプルを変えたのに撮り直していなければ
  テストで知らせるようにした（[開発](docs/development.md#撮り直し忘れを防ぐ)）

## 0.6.0（2026-12-16）

### 追加

- キャンバスのスクロールと拡大・縮小。`cv.set_scroll_area(幅, 高さ)` でキャンバスより広く描けて、スクロールバーが出る。
  `cv.set_zoom(倍率)` で拡大・縮小（線の太さ・文字の大きさも変わる）。`cv.scroll_to` / `cv.scroll_by` / `cv.view` / `cv.zoom`。
  どちらのときも、マウスの位置や描いたものの位置は、描いたときの座標のまま読み書きできる
  （[キャンバス](docs/handlers-canvas.md#広い範囲をスクロールする拡大縮小する)）
- クリップボード。`ui.copy_text(文字)` でコピーし、`ui.paste_text()` で読む（ほかのアプリとの間でも）。
  電卓のサンプルで、Ctrl+C / Ctrl+V で数をコピー・貼り付けできるようにした
  （[画面](docs/handlers-screens.md#ウィンドウとそのほか)）
- layout のサンプルの方眼を 40×30 マスに広げ、スクロールと拡大・縮小（Ctrl+ホイール・「表示」メニュー）を付けた。
  保存する画面の大きさは、置いた部品が収まる大きさにした

### 変更

- handlers のエラーの知らせ方を、初めての人にもわかるようにした。ダイアログに、handlers ファイルの何行目か（その行も）と、
  原因の日本語の説明・直し方の手がかり（打ち間違いには「もしかして」の候補）を出す。英語の元のメッセージも付ける。
  エディタで保存したときの文法エラーの知らせにも、日本語の説明を付けた（[handlers の書き方](docs/handlers.md#エラーと書き間違い)）

### 修正

- Windows で、画像（画像の部品・キャンバスの `cv.image`）のファイルを読めないことがあった
  （中身の無い TclError になる）。ファイルは Python で読み、中身を Tk に渡すようにした

### その他

- サンプル（入力欄・画像・別の画面・メモ帳）が、ボタンを押したときなどに正しく動くかのテストを足した
- テスト用の Tk を作るとき、ファイルから画像を読めるかも確かめるようにした。
  hougan の中で作る Tk（`runner.run`・エディタなど）も、テストの間は使えなければ作り直す

## 0.5.0（2026-12-16）

### 追加

- 入門向けのサンプル examples/tutorial/todo（ToDo 帳）・examples/apps/calc（電卓）・examples/apps/stopwatch（ストップウォッチ）
- [チュートリアル](docs/tutorial.md)。ToDo 帳を、画面を作るところから保存と読み込みまで、順に作る
- `hougan examples`: サンプルの一覧を出す。`hougan examples run <名前>` で動かし、
  `hougan examples copy <フォルダ> [名前 ...]` で手元にコピーする。サンプルを wheel にも入れたので、
  pip で入れた人も使える（[インストール](docs/install.md#自分のプロジェクトに入れる)）
- `hougan new <フォルダ>`: 空の画面と handlers のファイルを作る。`--from <サンプル>` でサンプルを元にもできる
- README・[チュートリアル](docs/tutorial.md)・[サンプルの一覧](examples/README.md) に、画面の画像を載せた

### 変更

- サンプルを、目的ごとのフォルダに分け直した（`examples/<分類>/<名前>/<名前>.json`）。
  分類は tutorial（チュートリアルの完成形）・apps（小さなアプリ）・widgets（部品の使い方）・canvas・screens（画面の作り）。
  名前も中身がわかるものに変えた: `sample` → `screens/windows`、`widgets` → `widgets/inputs`、`grow` → `screens/resize`。
  [examples/README.md](examples/README.md) に「やりたいこと別」の表を足した
- パッケージの組み立てを uv_build から hatchling に変えた（サンプルを wheel に入れるため）。
  GitHub の URL から入れるときに pip が取ってくる組み立て用のパッケージが変わるだけで、使い方は変わらない

## 0.4.0（2026-12-16）

### 追加

- キャンバスで、ダブルクリック（`on_<id>_double`）・右ボタン（`on_<id>_right`）・ホイール（`on_<id>_wheel`）・
  ボタンを押さずに動かした（`on_<id>_move`）ときにも呼ぶようにした。押したときの Shift・Ctrl・Alt は
  `cv.shift` / `cv.ctrl` / `cv.alt`、ホイールの向きは `cv.wheel` で読める。`on_<id>_wheel` があるときは、
  ホイールで画面をスクロールしない
- キャンバスの描いたものを扱う書き方を追加した。位置を読む・変える `cv.coords`、`cv.move_to`、`cv.bbox`、
  種類 `cv.kind`、色や文字を変える `cv.change` と読む `cv.style`、手前・奥 `cv.to_front` / `cv.to_back`、
  その位置にあるもの `cv.item_at` / `cv.items_at`、範囲の中のもの `cv.items_in`、`cv.items`。
  描くときに `tag=` で名札を付けると、番号の代わりに名札でまとめて扱える（`cv.tags_of` / `cv.add_tag` / `cv.remove_tag`）
  （[handlers の書き方](docs/handlers-canvas.md#キャンバスに描く)）
- サンプル examples/shapes（キャンバスの図形をマウスで選ぶ・動かす・塗る・大きさを変える）
- 右クリックメニューを追加した。エディタの「設定 > 右クリックメニュー...」で、メニューバーと同じ書き方で作り
  （レイアウトの `popups`）、handlers で `ui.popup("メニューのid")` と書くとマウスの位置に出る。
  項目を選ぶと `on_<項目id>(ui)` が呼ばれ、`ui.get` / `ui.set` / `ui.disable` などもメニューバーの項目と同じに使える
  （[handlers の書き方](docs/handlers-menus.md#右クリックメニュー)。例は examples/shapes の右クリック）
- サンプル examples/layout（hougan の部品と API だけで作った、小さなレイアウトエディタ。
  方眼にボタン・ラベル・入力欄などを置いて動かし、hougan のレイアウトとして保存する）
- キャンバスをマウスで押すと、キャンバスにカーソルが移るようにした。押したあとは、Delete・矢印など
  修飾キーの無いキーの `on_key_<キー>` も呼ばれる（examples/layout の Delete と矢印キー、examples/shapes の Delete）

### 変更

- サンプルを 1 つずつフォルダに分けた（`examples/<名前>/<名前>.json`）。たとえば `examples/sample.json` は
  `examples/sample/sample.json` になった。一覧と見る順を [examples/README.md](examples/README.md) に書いた

### その他

- 長くなった [handlers の書き方](docs/handlers.md) を、基本（はじめての例・呼ばれる関数・エラーと書き間違い・早見表）と、
  部品・キャンバスと自由枠・画面とダイアログ・メニューとキー・タイマーと重い処理のページに分けて書き直した
- テストが 60 秒を超えたら、各スレッドがどこを実行しているかを出すようにした（pytest の `faulthandler_timeout`）。
  CI でテストが止まったときに、どのテストのどこかが分かる
- CI のジョブに 10 分のタイムアウトを付けた。テストが止まったときに、6 時間待たずに失敗するようにした

## 0.3.0（2026-12-15）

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
  （[handlers の書き方](docs/handlers-canvas.md#自由枠に好きな部品を置く)、例は examples/custom.json）
- 「キャンバス（canvas）」部品を追加した。`ui.canvas(id)` で線・四角・丸・文字・画像を描き、
  マウスで押す・動かす・離すと `on_<id>` / `on_<id>_drag` / `on_<id>_release` が呼ばれる
  （[handlers の書き方](docs/handlers-canvas.md#キャンバスに描く)、例は examples/paint.json）
- 「画像（image）」部品を追加した。「文字」に画像のファイル名（PNG・GIF）を書くと、枠に収まるように拡大・縮小して出す。
  `ui.set` で差し替え、クリックで `on_<id>` が呼ばれる（例は examples/image.json）
- ブラウザでページを開く `ui.open_url(url)` を追加した（WSL では Windows 側のブラウザで開く）
- ラベルと表示欄は、高さを 2 マス以上にすると、長い文字を幅に合わせて折り返すようにした
- メニューバーを追加した。エディタの「設定 > メニューバー...」で作り、項目を選ぶと `on_<項目id>(ui)` が呼ばれる。
  チェック付きの項目・区切り線・サブメニューと、項目のショートカットキー（`Ctrl+S` など）に対応
- 閉じるときの確認を追加した。`ui.confirm_close()` で入れ、`ui.confirm_close(False)` で外す。
  `save=保存する関数` を渡すと「保存してから閉じますか？」と 3 択で聞く。いつも確認するなら、エディタの
  「設定 > 閉じるときの確認...」で決める（[handlers の書き方](docs/handlers-screens.md#閉じるときの確認)）
- 「はい／いいえ／キャンセル」で聞くダイアログ `ui.ask_yes_no_cancel` を追加した
- ツールチップを追加した。エディタの「選択中の部品」の「説明」に書くと、マウスを当てたときに出る。
  入力チェックで赤くなった欄では、その理由も出す。`ui.set_tip(id, 文)` で変えられる（[handlers の書き方](docs/handlers-widgets.md#ツールチップ)）
- 入力チェックを追加した。エディタで部品を選んで「入力チェック...」から、必須・種類（整数・数・英数字・メールアドレス）・
  範囲・文字数・形式（正規表現）の決まりを付け、handlers で `ui.check()` を呼んでまとめて確かめる。合わない欄は枠が赤くなる。
  `ui.check_errors()` / `ui.set_check()` も使える（[handlers の書き方](docs/handlers-widgets.md#入力チェック)）
- 閉じたときの後片付けを登録する `ui.on_close(関数)` / `ui.remove_on_close(関数)` を追加した。
  `ui.close()` を通さずに画面が消えたときも呼ぶ（[handlers の書き方](docs/handlers-screens.md#閉じたときの後片付け)）
- `ui.run_in_thread` の処理が動いているときに画面を閉じると、閉じる合図（`ui.is_closing()`）を出し、
  処理が終わるのを待ってから閉じるようにした（最長 `ui.thread_wait` 秒。初めは 10 秒）
- メニューに無いショートカットキーを、handlers の `on_key_<キー>(ui)`（例: `on_key_ctrl_s`）で受け取れるようにした
  （[handlers の書き方](docs/handlers-menus.md)）
- エディタで部品の id を変えたとき、handlers の `ui.disable("id")`・`ui.focus("id")`・`ui.selected_index("id")` なども
  書き換えるようにした
- handlers から部品を使えなくする・隠す・カーソルを移す `ui.disable` / `ui.enable` / `ui.hide` / `ui.show` / `ui.focus`
  （と `ui.is_enabled` / `ui.is_shown`）、ウィンドウのタイトルを変える `ui.set_title` を追加した
  （[handlers の書き方](docs/handlers-widgets.md#使えなくする隠すカーソルを移す)）。
  サンプルの「重い処理」ボタンは、処理中は押せないようにした

### その他

- リリースページに、組み立て済みのファイル（wheel）と sdist を付けるようにした。
  wheel なら、インターネットにつながらない PC にも `pip install` で入れられる
- Windows で uv を使わずに入れる手順を [インストール](docs/install.md#windows-で-uv-を使わずに入れる) に書いた
- 変更履歴を、変更のたびに「未リリース」の節に書くようにした
- テスト用の Tk を作ったとき、使える状態か（初期化のスクリプトが読めているか、PNG 画像を読めるか）を確かめ、
  使えなければ作り直すようにした（Windows の CI で、たまに壊れた状態の Tk でテストが失敗していたため）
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
