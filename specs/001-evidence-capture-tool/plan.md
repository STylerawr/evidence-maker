# Implementation Plan: EvidenceMaker (evidence screenshot capture and PDF export tool)

**Branch**: `main`（feature ディレクトリは `001-evidence-capture-tool`。ブランチ作成フックなし） | **Date**: 2026-12-01 |
**Spec**: [spec.md](spec.md)

**Input**: `specs/001-evidence-capture-tool/spec.md` の機能仕様

## Summary

EvidenceMaker は Windows と Mac で動く、トレイ／メニューバー常駐アプリである。
キャプチャー開始から停止までの間、登録した1〜2個のキーまたはマウスボタンを横取りする。
押下ごとにアクティブウィンドウ（影なし・カーソルなし）を、セッション単位のフォルダへ連番 PNG で保存する。
保存したフォルダは、1ページ 1／2／3 枚のしおり付き PDF に書き出せる。

技術方針:

- Python 3.10 以上。venv から `python -m evidencemaker` で起動する。パッケージングツールは使わない。
- 純 Python の **core** 層（命名、キー検証、状態機械、メニュー状態、ツリー、PDF レイアウト／出力、設定、エラーログ、
  ファイル操作、i18n）を自動テストする。OS ごとの **platform** 層は共通のプロトコルの裏に置く
  （[contracts/platform-layer.md](contracts/platform-layer.md)）。
- Windows: 低レベルフック（WH_KEYBOARD_LL / WH_MOUSE_LL）、DWM 拡張枠で切り抜く PrintWindow(PW_RENDERFULLCONTENT)、
  Shell_NotifyIcon のトレイアイコン。すべて pywin32/ctypes で実装し、tkinter UI は同一プロセスで動かす。
- Mac（14 以上）: CGEventTap、ScreenCaptureKit（SCScreenshotManager）、rumps のメニューバー。tkinter UI は子プロセスで
  動き、JSON lines でメインプロセスと通信する（[contracts/ui-ipc.md](contracts/ui-ipc.md)）。Windows も同じ
  メッセージをプロセス内トランスポートで使うため、UI コードは両 OS で同一になる。
- 状態と書き込みはすべてメインプロセスが持つ。例外は PDF ファイルだけである。撮影時の表示倍率は PNG の pHYs
  チャンクに記録する。これにより、インデックスファイルなしで PDF を見かけの画面サイズ基準で配置できる。

詳細と代替案は [research.md](research.md) にある。

## Technical Context

**Language/Version**: Python 3.10 以上（python.org または OS のパッケージマネージャの CPython。tkinter 必須）

**Primary Dependencies**:

| パッケージ | 用途 | ライセンス | OS |
| --- | --- | --- | --- |
| pywin32 | フック、トレイ、ウィンドウ／DWM API、ミューテックス | PSF | Windows |
| pyobjc-core, pyobjc-framework-Cocoa, -Quartz, -ScreenCaptureKit | イベントタップ、撮影、権限 | MIT | Mac |
| rumps | メニューバー | BSD-3-Clause | Mac |
| Pillow | PNG 書き込み、赤丸、JPEG 変換 | MIT-CMU (HPND) | 両方 |
| ReportLab | PDF 出力 | BSD | 両方 |
| tkinter | 設定、一覧、ダイアログ | PSF（標準ライブラリ） | 両方 |
| pytest（開発時のみ） | ロジック層テスト | MIT | 両方 |

**Storage**: ファイルシステムのみ。設定はユーザーごとの設定フォルダに JSON で置く
（Windows は `%APPDATA%\EvidenceMaker`、Mac は `~/Library/Application Support/EvidenceMaker`）。
同じフォルダにエラーログと、Mac では多重起動防止のロックを置く。撮影画像と PDF はユーザーのフォルダにだけ置く
（[contracts/file-layout.md](contracts/file-layout.md)、[contracts/settings-schema.md](contracts/settings-schema.md)）。

**Testing**: `core/` を pytest で検証する（命名、キー検証、状態機械、メニュー状態、ツリー、PDF レイアウトと出力、
設定保存手順、エラーログ）。OS 依存の挙動は [quickstart.md](quickstart.md) のチェックリストで両 OS を手動検証し、
結果を PR に記録する。

**Target Platform**: Windows 10（1809 以降）と 11 の x64、macOS 14 Sonoma 以降（Apple silicon と Intel）

**Project Type**: tkinter の画面を持つ、デスクトップ常駐アプリ（トレイ／メニューバー）

**Performance Goals**: 押下→PNG 保存と枚数更新まで 1 秒以内（SC-001）。毎秒3回で100回中取りこぼし0（SC-002）。
他アプリの入力遅延なし（SC-003）。100枚→50ページの PDF を1分以内（SC-005）

**Constraints**: 入力フック内で撮影しない（フックは即座に戻る）。成功時は無通知。GPL / LGPL / AGPL を直接・間接とも
使わない。PDF・画像ライブラリは遅延 import。ユーザーのファイルを上書きしない

**Scale/Scope**: 1セッション約100枚（上限ではない）。画面は7つ（設定、新規作成、一覧、名前変更、バージョン情報、
PDF 進捗／サマリ、メニュー）。これとは別に、コントローラが出すメッセージ用のウィンドウがある（ui-ipc `show_message`）

## Constitution Check

*GATE: Phase 0 調査の前に通過必須。Phase 1 設計後に再確認する。*

| # | 原則／制約 | 計画 | 判定 |
| --- | --- | --- | --- |
| I | 寛容なライセンスのみ。GPL/AGPL/LGPL 禁止 | 上表の依存はすべて PSF、MIT、BSD、HPND である。PyInstaller（例外条項付き GPL）は使わず、venv とソースで配布する。`THIRD_PARTY_LICENSES.md` はこの表から作り、バージョン情報に表示する（FR-080〜082）。同梱されるが import も使用もしないファイル（pywin32 の `adodbapi`、ReportLab の DarkGarden）は、憲法 I の例外にあたる。 | PASS |
| II | 両 OS の同等性。OS コードの分離。Mac 権限の可視化 | 機能はすべて `core/` と `ui/` にある。OS コードは `platform/win` と `platform/mac` に限り、contracts/platform-layer のプロトコルの裏に置く。設定画面に Mac の権限を表示する（FR-076）。 | PASS |
| III | 撮影中のみ横取り。押下と離しの両方。自アプリ前面は素通し。フック内で撮影しない。登録規則。成功時無通知。失敗通知はフォーカスを奪わない | フックのモードは `off / register / capture`。フックはキューに積んで戻るだけで、撮影はワーカースレッドが行う。自ウィンドウ判定は前面 PID（メインと UI 子プロセス）で行う。検証は `core/keyspec.py`。通知はトレイのバルーン（Win）と `osascript display notification`（Mac）。どちらもフォーカスを奪わず、単一ウィンドウ撮影に写らない。 | PASS |
| IV | フォルダが唯一の情報源。上書きしない。撮影中フォルダはロック。PNG を変えない | インデックスファイルは持たず、ツリーはディスクから読み直す。排他作成（`"xb"`、`mkdir`）、上書きしない名前変更と PDF の公開はプラットフォームの `FileOps` を通す（Win は `os.rename`、Mac は `renamex_np(RENAME_EXCL)` とハードリンク）。よって `core/` は OS API を呼ばない（II）。表示倍率は各 PNG 内（pHYs）に保持する。 | PASS |
| V | 仕様優先。文書は日本語で書く。注記は外部ビューア。PDF/画像ライブラリの遅延読み込み | spec.md を超える機能はない。計画成果物はすべて日本語で書く。Pillow と ReportLab は撮影ワーカーと出力関数の中でのみ import する。 | PASS |
| TC | Python 3.10+、指定ライブラリ、JSON 設定、Mac の UI は別プロセス、ソース配布、PNG + JPEG q≈90、OS API 表 | 上記のとおり。Mac のウィンドウの前後順は、最前面の SCWindow を選ぶために `CGWindowListCopyWindowInfo`（Quartz、pyobjc 経由）で求める。撮影自体は表のとおり ScreenCaptureKit で行う。 | PASS |

違反はない。Complexity Tracking は空である。

### Re-check after Phase 1 design

data-model.md と contracts/ に照らして再評価した。全行とも PASS のままである。

- UI 子プロセス（Mac）は、設定、エラーログ、PDF 以外のフォルダやファイルを書かない。それらの書き込みはすべて
  メインプロセスを経由する（contracts/ui-ipc）。よって状態の単一書き手が保たれ、FR-092 のログも一か所に集まる。
- pHYs の倍率記録は PNG 自体の一部であり、画素は変えない。よって原則 IV（「フォルダが唯一の情報源」「PNG は原本」）を守る。
- OS 固有のファイル操作（上書きしない名前変更、PDF の公開）はプラットフォームの `FileOps` プロトコルとし、
  `core/fsops.py` へ引数で渡す。よって `core/` は OS API の呼び出しも `sys.platform` の分岐も持たない（II）。
- コントローラ自身が出すメッセージ（FR-038、FR-077、開始・停止時の FR-093）は、UI ホストが `show_message`
  （contracts/ui-ipc）で表示する。メインプロセスは自分でウィンドウを開かない。
- Phase 1 で新たな依存は増えていない。

## Project Structure

### Documentation (this feature)

```text
specs/001-evidence-capture-tool/
├── spec.md
├── plan.md              # 本書
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/           # Phase 1
│   ├── platform-layer.md
│   ├── ui-ipc.md
│   ├── settings-schema.md
│   └── file-layout.md
├── checklists/
└── tasks.md             # Phase 2（/speckit-tasks）
```

### Source Code (repository root)

```text
pyproject.toml              # 環境マーカーで OS 別依存。extras [dev] = pytest
README.md                   # 憲章が求めるプロジェクト README（ビルド、権限、制限事項）
THIRD_PARTY_LICENSES.md
src/evidencemaker/
├── __main__.py             # 多重起動チェック、OS 振り分け、起動
├── app.py                  # AppController: Settings、CaptureSession、画面登録を持ち、UI メッセージを処理
├── core/                   # OS 非依存。OS API を呼ばない（自動テスト対象）
│   ├── naming.py           # 名前検証、大文字小文字を無視した重複検査、番号付与
│   ├── keyspec.py          # KeyBinding、登録の状態機械と検証
│   ├── session.py          # CaptureSession: 連番、枚数、失敗数、開始／停止の規則
│   ├── menu_state.py       # 純関数: アプリ状態 → 有効な項目と状態行
│   ├── tree.py             # ディスクから作る一覧ツリー、マーク、件数
│   ├── imagemeta.py        # ファイル名解析、PNG pHYs 倍率の読み書き
│   ├── pdf_layout.py       # ページ／枠の寸法、統一倍率、ステップ番号
│   ├── pdf_export.py       # ExportJob: ReportLab 出力、キャンセル、一時ファイル→公開
│   ├── settings.py         # 読み込み／検証／ロールバック付き保存手順、FR-075
│   ├── errorlog.py         # ローテーションするエラーログ
│   ├── redcircle.py        # 赤丸の描画（Pillow、4倍スーパーサンプリング）
│   ├── fsops.py            # 排他作成、番号付きの再試行、大文字小文字だけの名前変更、作成日時、rmdir（OS の基本操作は注入）
│   └── i18n.py             # 英語／日本語の文字列表
├── platform/
│   ├── base.py             # プロトコル（contracts/platform-layer）
│   ├── stubs.py            # 本実装ができるまでの InputHook / WindowCapturer スタブ
│   ├── win/                # hooks.py, capture.py, tray.py, notify.py, instance.py, dpi.py, keynames.py,
│   │                       # paths.py, fileops.py, permissions.py (常に許可のスタブ)
│   └── mac/                # eventtap.py, capture.py, menubar.py, notify.py, permissions.py, instance.py, keynames.py,
│                           # paths.py, fileops.py, uichild.py (UI 子プロセスの管理)
└── ui/                     # tkinter 画面。AppController とは ui-ipc メッセージでのみ話す
    ├── __main__.py         # `python -m evidencemaker.ui --ipc`（Mac の子プロセスの入口）
    ├── host.py             # Tk ルート、画面登録、メッセージ処理、show_message のウィンドウ（Win はプロセス内、Mac は子プロセス）
    ├── transport.py        # InProcessTransport（Win）/ PipeTransport（Mac、stdin/stdout の JSON lines）
    ├── settings_screen.py, new_project.py, list_screen.py, rename_dialog.py, about.py, export_view.py
tests/
└── unit/                   # test_naming.py, test_keyspec.py, test_session.py, test_menu_state.py,
                            # test_tree.py, test_imagemeta.py, test_pdf_layout.py, test_pdf_export.py,
                            # test_settings.py, test_errorlog.py, test_fsops.py, test_i18n.py,
                            # test_redcircle.py, test_licenses.py
```

**Structure Decision**: `src/` レイアウトの単一 Python パッケージとする。`core/` は OS なしでテストできる規則を
すべて持つ。`platform/` は OS API を呼ぶ唯一のコードである（憲章 II）。`ui/` は両 OS で共有し、メッセージ契約にのみ
依存する。これにより、Mac の UI を子プロセスへ移しても二つ目の実装が要らない。唯一の例外は PDF の公開に使う
`FileOps` で、UI は入口から受け取る（Windows は `Platform.fileops`、Mac の子プロセスでは `ui/__main__.py` が
`platform.mac.fileops` を作る）。

## Requirement Traceability

| 要件 | 実装箇所 | 設計の参照先 |
| --- | --- | --- |
| FR-001 | `platform/win/tray.py`, `platform/mac/menubar.py` | platform-layer `TrayMenu` |
| FR-002, FR-003, FR-004, FR-007, FR-008 | `core/menu_state.py`, `app.py` | data-model「AppState」「MenuState」 |
| FR-005 | `app.py` の終了手順 | data-model の状態遷移 |
| FR-006 | `platform/*/instance.py`, `__main__.py` | platform-layer `InstanceLock` |
| FR-009 | `ui/*` と `app.py` の応答 | ui-ipc の要求／応答 |
| FR-010, FR-017 | `platform/*/capture.py`, `core/imagemeta.py` | research R4〜R7 |
| FR-011, FR-012, FR-013, FR-018, FR-019 | `platform/*/hooks.py` / `eventtap.py`, `core/session.py` | research R1〜R3 |
| FR-014, FR-015, FR-016 | `core/session.py`, `platform/*/notify.py` | file-layout、research R8 |
| FR-020 〜 FR-024 | `core/keyspec.py`、フックの `register` モード | data-model「KeyBinding」「Registration」 |
| FR-030 〜 FR-039, FR-032a | `core/naming.py`, `core/fsops.py`, `platform/*/fileops.py`, `app.py` | data-model「Project」「SessionFolder」 |
| FR-040 〜 FR-051 | `core/pdf_layout.py`, `core/pdf_export.py`, `ui/export_view.py` | file-layout「PDF」、data-model「ExportJob」 |
| FR-060 〜 FR-068 | `core/tree.py`, `ui/list_screen.py`, `app.py` | data-model「TreeNode」、ui-ipc |
| FR-070 〜 FR-077 | `core/settings.py`, `ui/settings_screen.py`, `platform/mac/permissions.py` | settings-schema |
| FR-080 〜 FR-082 | `ui/about.py`, `THIRD_PARTY_LICENSES.md` | research R14 |
| FR-090 | 設計全体（`core/` と `ui/` の共有） | Constitution Check II |
| FR-091 | `core/i18n.py` | research R13 |
| FR-092, FR-093 | `core/errorlog.py`, `core/fsops.py`, `app.py`, `ui/host.py`（`show_message`） | research R12、ui-ipc |

## Complexity Tracking

憲章違反はなく、正当化すべきものはない。
