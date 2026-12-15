# 変更履歴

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
