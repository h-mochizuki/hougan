# Python から使う

`hougan run` の代わりに、自分の Python プログラムから画面を出せます。
インストールのしかたは [インストール](install.md#自分のプロジェクトに入れる) を見てください。

## 画面を出して結果を受け取る

`hougan.runner.run` を呼ぶと、値を渡して画面を出し、閉じたときの結果を受け取れます。

```python
from hougan.runner import run

result = run("screens/login.json", data={"user": "taro"})   # 画面を閉じるまで待つ
print(result)                                               # handlers の ui.close(結果) の結果（× で閉じたら None）
```

```python
# screens/login_handlers.py
def startup(ui):
    ui.set("user", ui.data["user"])                         # run の data は ui.data で読める

def on_ok(ui):
    ui.close(ui.values())                                   # これが run の戻り値になる
```

## 既存の tkinter アプリに画面を出す

`hougan.embed` を使うと、すでにある tkinter アプリの中に、方眼GUI で作った画面を出せます。
画面はいつもどおりレイアウトと handlers で動きます。

```python
import tkinter as tk
from hougan import embed

root = tk.Tk()                                              # 既存のアプリ

ui = embed.frame(root, "screens/search.json")               # ウィンドウの中に埋め込む（tk.Frame）
ui.root.pack(side="left")                                   # 置き方はアプリ側で決める

embed.window(root, "screens/log.json", done=print)          # 別ウィンドウで開く。閉じたら done(結果)
result = embed.modal(root, "screens/edit.json", data={"id": 3})   # 閉じるまで待ち、結果を受け取る

root.mainloop()
```

- `data` は handlers の `ui.data` で読め、handlers の `ui.close(結果)` の結果が `done(結果)` / `modal` の戻り値になる
- 埋め込んだ画面を片付けるときは `ui.close()`（`shutdown` を通る）。`master` ごと destroy してもよいが、
  そのときは `shutdown` と `done` は呼ばれない（タイマーは止まる）
- アプリ側のエラーの知らせ方（`report_callback_exception`）は変えない
- 伸びる列・行のある画面を埋め込むなら、`ui.root.pack(fill="both", expand=True)` のように置くと枠に合わせて並び直す

## 1 マスの倍率

`run` / `embed.frame` / `embed.window` / `embed.modal` は `scale=1.5` のように 1 マスの倍率を受け取れます。
省略すると、環境変数 `HOUGAN_SCALE` か画面の DPI から自動で決めます（[画面の大きさ](screen-size.md#高解像度の画面での大きさ)）。
