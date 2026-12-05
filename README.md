# EvidenceMaker

キーまたはマウスボタン1つでアクティブウィンドウを撮影し、撮影セッションの画像を PDF に出力する、
Windows と macOS 向けの常駐ツールである。画面の表示は英語が既定で、日本語に切り替えられる。

仕様と設計は [specs/001-evidence-capture-tool/](specs/001-evidence-capture-tool/) にある。
画面のイメージは [UI モックアップ](https://stylerawr.github.io/evidence-maker/mockups/html/index.html) で見られる。
モックアップは日本語表示で描いたもので、実際の画面の見た目とは完全には一致しない。

## 動作要件

- Windows 10（1809 以降）/ 11、または macOS 14 以降。
- tkinter を使える Python 3.10 以降（`python -c "import tkinter"` が成功すること）。
  Mac の python.org 版インストーラには tkinter が含まれる。

## ビルドと実行

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac: source .venv/bin/activate
pip install .                          # 開発用: pip install -e ".[dev]"
python -m evidencemaker                # Windows でコンソールを出さない場合: pythonw -m evidencemaker
```

Windows では、リンク先を `C:\path\to\evidence-maker\.venv\Scripts\pythonw.exe -m evidencemaker` とした
ショートカットを作ると、コンソールウィンドウなしで起動できる。

アプリはタスクトレイ（Windows）またはメニューバー（Mac）に常駐する。
初回起動時は初期設定の画面が開くので、撮影キーを登録して保存する。同時に起動できるのは1つだけである。

ロジック層のテストは `pytest tests/unit` で実行する。
Windows では、管理者として起動したターミナルで実行すること。
シンボリックリンクを作るテストが1つあり、Windows では管理者権限がないと作成できないためである。
OS に依存する挙動は、[quickstart.md](specs/001-evidence-capture-tool/quickstart.md) のシナリオに沿って手動で確認する。

Windows の自動確認には、`tools\win_scenarios.py` と、デスクトップを操作するエージェント向けの確認手順書がある。
[quickstart.md](specs/001-evidence-capture-tool/quickstart.md) の「Automated checks on Windows (test mode)」を参照。

### テストモード

環境変数 `EVIDENCEMAKER_TEST_MODE=1` を設定すると、アプリはソフトウェアが合成したキーとクリックも受け付け（Windows）、
各 PNG の保存時刻を設定フォルダの `timing.log` に記録する。
自動確認のためだけのモードであり、通常の利用では設定しないこと。

## Mac の権限

EvidenceMaker には、「システム設定」→「プライバシーとセキュリティ」で次の2つの権限が必要である。

- **画面収録**：ウィンドウを撮影するために使う。
- **アクセシビリティ**：撮影キーを検知し、そのキーが他のアプリに届かないようにするために使う。

venv から実行する場合、macOS は起動元のアプリ（ターミナルなど）または Python の実行ファイルに権限を与える。
許可した後は、EvidenceMaker を終了して起動し直す。
設定画面には現在の状態が表示され、該当する項目を開くボタンもある。

権限を再取得する場合（macOS や Python の更新後、状態が「未許可」のままになる場合など）は、次の手順で行う。

1. 両方の一覧から、該当の項目を「−」ボタンで削除する。
2. 「+」ボタンで追加し直し、スイッチを入れる。
3. アプリを再起動する。

## 既知の制限

- **Windows の管理者権限アプリ**：管理者として実行中のアプリが前面にある間は、キーの押下を検知できない。
  そのため撮影されず、通知も出ない。これは OS の制限である。
- **マウス専用ソフト**：マウスメーカーのドライバーなどのユーティリティは、サイドボタンを「戻る」やキーの組み合わせに変換してから
  EvidenceMaker に渡すことがある。サイドボタンを登録できない、または撮影できない場合は、ユーティリティ側でそのボタンを
  「既定」や「何もしない」に設定し、サイドボタンのまま届くようにする。
  Windows では、このようなユーティリティが再送したサイドボタンと中ボタンは受け付けるが、ソフトウェアが合成したキーは無視する。
  ボタンに F13 などのキーを割り当てる方法が使えるのは、マウス自体がそのキーを送る場合（本体のオンボードメモリを使う場合など）だけである。
- **A3 の PDF の印刷**（1ページ3枚）：A4 用紙に印刷するには「用紙に合わせる」が必要になり、画像と文字が約71%に縮小される。
  主に A4 で印刷する PDF では、1ページの枚数を2枚にすること。

## ファイル

撮影した画像は、保存先（既定は `Documents/EvidenceMaker`）の下に `<案件>/<HHMMSS>/NNNN_HHMMSS.png` として保存される。
設定とエラーログ（`errors.log`）は、ユーザーごとの設定フォルダに保存される。
詳しくは [settings-schema.md](specs/001-evidence-capture-tool/contracts/settings-schema.md) を参照。

## ライセンス

EvidenceMaker は MIT License（[LICENSE](LICENSE)）で公開する。
下表の依存ライブラリのライセンス全文は [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) にあり、
「バージョン情報」画面にも表示される。

| パッケージ | ライセンス | 使用する OS |
| --- | --- | --- |
| Pillow | MIT-CMU | 両方 |
| ReportLab | BSD | 両方 |
| charset-normalizer | MIT | 両方 |
| pywin32 | PSF / BSD-style | Windows |
| pyobjc-core と pyobjc の各フレームワーク（Cocoa、CoreMedia、Quartz、ScreenCaptureKit） | MIT | Mac |
| rumps | BSD-3-Clause | Mac |

2つの配布物には、別の条件のファイルが含まれる。EvidenceMaker はこれらを import も使用もしない。
pywin32 には `adodbapi`（LGPL 2.1）が、ReportLab には DarkGarden フォント（フォント例外付き GPL v2 以降）が含まれる。
