"""resize.json 用の動作（伸びる列・行と、表の見本）。

この画面は「伸びる列」が 6、「伸びる行」が 4 なので、ウィンドウを広げると
  - 絞り込みの入力欄・表・下の表示欄が伸びる（列 6 / 行 4 をまたいでいる）
  - 右の「クリア」「閉じる」は右へ、下の表示欄と「閉じる」は下へずれる
エディタで開くと、伸びる列は薄い青、伸びる行は薄い緑で塗られている。
表の列は、番号（2 マス・右寄せ）と地方（4 マス・中央寄せ）の幅を決めてあり
（エディタの「表の列」の欄）、幅を決めていない都道府県の列が、表の幅に合わせて伸び縮みする。
列見出しを押すと並べ替わる（番号は数として）。
"""

PREFECTURES = (
    "北海道,青森県,岩手県,宮城県,秋田県,山形県,福島県,茨城県,栃木県,群馬県,埼玉県,千葉県,"
    "東京都,神奈川県,新潟県,富山県,石川県,福井県,山梨県,長野県,岐阜県,静岡県,愛知県,三重県,"
    "滋賀県,京都府,大阪府,兵庫県,奈良県,和歌山県,鳥取県,島根県,岡山県,広島県,山口県,徳島県,"
    "香川県,愛媛県,高知県,福岡県,佐賀県,長崎県,熊本県,大分県,宮崎県,鹿児島県,沖縄県"
).split(",")

# 地方: (名前, その地方の最初の都道府県の番号)。上の並び（北から順）で区切る
REGIONS = [
    ("北海道", 0), ("東北", 1), ("関東", 7), ("中部", 14),
    ("近畿", 23), ("中国", 30), ("四国", 35), ("九州・沖縄", 39),
]  # fmt: skip


def region_of(i):
    return next(name for name, start in reversed(REGIONS) if i >= start)


ROWS = [[str(i + 1), name, region_of(i)] for i, name in enumerate(PREFECTURES)]  # 番号は北から


def matching(word):
    """都道府県か地方に word を含む行（word が空なら全部）"""
    return [row for row in ROWS if any(word in s for s in row[1:])]


def refresh(ui):
    found = matching(ui.get("q").strip())
    ui.set_items("items", found)
    ui.set("status", f"{len(found)} 件（ウィンドウの端をドラッグして広げられます）")


def startup(ui):
    refresh(ui)


def on_q_change(ui):
    refresh(ui)


def on_clear(ui):
    ui.set("q", "")  # ui.set では on_q_change は呼ばれないので、自分で並べ直す
    refresh(ui)


def on_items(ui):
    _, name, region = ui.get("items")  # 選ばれた行（文字のリスト: 番号・都道府県・地方）
    ui.set("status", f"{name}（{region}地方）を選びました")


def on_items_double(ui):
    ui.alert(f"{ui.get('items')[1]} がダブルクリックされました")


def on_close(ui):
    ui.close()
