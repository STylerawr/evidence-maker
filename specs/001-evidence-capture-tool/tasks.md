---

description: "EvidenceMaker（エビデンス用スクリーンショット撮影・PDF出力ツール）のタスク一覧"
---

# Tasks: EvidenceMaker (evidence screenshot capture and PDF export tool)

**Input**: `/specs/001-evidence-capture-tool/` の設計文書

**Prerequisites**: plan.md、spec.md、research.md、data-model.md、contracts/（すべてあり）、quickstart.md

**Tests**: 憲法の「Development Workflow」と plan.md は、ロジック層（`core/`）の pytest による自動テストを求める。
そのテストを `core/` のモジュールごとに1ファイルずつ含める。OS 依存の挙動（フック、ウィンドウ撮影、権限、トレイ）
は自動テストを持たない。[quickstart.md](quickstart.md) の手動シナリオで確認し、結果を PR に記録する。

**Organization**: タスクはユーザーストーリーごとにまとめる。パスはすべてリポジトリのルートからの相対パスである。
ソースは `src/evidencemaker/`、テストは `tests/unit/` に置く。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 並列に実行できる（ファイルが異なり、未完了のタスクに依存しない）
- **[Story]**: spec.md の US1〜US5
- 要件 ID（FR-xxx）、調査項目（R1〜R18）、契約が設計の参照先である。内容をここへ写さない。
- **Citations**: `data-model.md` の `Entity.field` として挙げたフィールドは、その定義から制約（型、既定値、範囲、規則）を
  受け継ぐ。言い直したり変えたりしない。規則を狭めるタスクは、その旨を明記する。
- **Per-OS dependencies**: 「A（Windows）/ B（Mac）に依存する」は、タスクの各 OS の部分がその OS のタスクだけに依存することを
  表す。1人の開発者が片方の OS でタスクを先に終えられる。

## Story order

US1、US2、US3 はいずれも P1 である。作る順序は **US3 → US1 → US2** とする。US1 には登録済みの撮影キーと
保存先（US3）が要り、US2 には US1 が作る PNG が要るためである（PNG の入ったフォルダーなら何でもよい）。
その後に US4（P2）と US5（P3）を作る。

現在の案件がない間はキャプチャー開始がグレーアウトする（FR-007）。また spec.md の US3 の独立テストは案件の作成で
終わる。そこで、新規作成ダイアログとその処理（US4 のシナリオ 1〜4、9）は US3 で作り、キャプチャー開始の
「案件が見つかりません」の拒否（US4 のシナリオ 8）は US1 で示す。US4 には一覧側の機能を残す。

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: プロジェクトの初期化と基本構造

- [ ] T001 `pyproject.toml` を作る: src レイアウトのパッケージ `evidencemaker`、`requires-python >=3.10`、MIT ライセンス、
  環境マーカー付きの実行時依存（`pywin32; sys_platform == "win32"`。`pyobjc-core`、`pyobjc-framework-Cocoa`、
  `-Quartz`、`-ScreenCaptureKit`、`rumps; sys_platform == "darwin"`。`Pillow`、`ReportLab`）、extra `[dev]` = `pytest`、
  `testpaths = ["tests"]` を指定した `[tool.pytest.ini_options]`（plan.md「Primary Dependencies」、research R18）。
  憲法の禁止リストにあるパッケージは加えない。
  バージョンを固定する前に、各 OS のクリーンな venv に依存を入れ、導入された全ディストリビューションとそのライセンスを
  一覧にする（`importlib.metadata` を使う。追加ツールは入れない）。間接依存に GPL、LGPL、AGPL のものがあれば
  （例: `chardet` を要求する版の ReportLab）、それを避けるバージョン範囲に固定し、理由をコメントに残す。
  同じタスクでリポジトリのルートに `THIRD_PARTY_LICENSES.md` を作る: 先頭に EvidenceMaker 自身の MIT ライセンス、
  続いて実行時依存（直接・間接とも）ごとに `## <name> <version>` の節を置き、著作権者、ライセンス名、全文を書く
  （憲法 I と「Development Workflow」、FR-080〜FR-082、research R14）。
- [X] T002 [P] パッケージの骨格を作る。空の `__init__.py` を `src/evidencemaker/`、`src/evidencemaker/core/`、
  `src/evidencemaker/platform/`、`src/evidencemaker/platform/win/`、`src/evidencemaker/platform/mac/`、
  `src/evidencemaker/ui/`、`tests/unit/` に置く（plan.md「Source Code」）。
- [X] T003 [P] `tests/unit/conftest.py` にフィクスチャを作る: 一時的な `save_dir` ツリーの生成器（案件、開始〜停止フォルダ、
  PNG ファイル）、PNG の生成器（サイズ、pHYs 倍率）、差し替えた設定フォルダ。

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: コアの規則、プラットフォームのプロトコル、プロセスとメッセージの配管、常駐メニュー。どのストーリーにも要る。

**⚠️ CRITICAL**: このフェーズが終わるまで、ユーザーストーリーの作業は始められない。

### Tests for the foundation (write first; they must fail before the implementation)

- [X] T004 [P] `tests/unit/test_i18n.py` を書く: `en` と `ja` の表でキーと `{placeholders}` が一致する
  （FR-091、research R13）。spec.md の用語集にある UI ラベルすべてにキーがある。
- [X] T005 [P] `tests/unit/test_naming.py` を書く: `validate_name` が該当する理由をすべてまとめて返す（空・空白のみ
  〔U+3000 を含む〕、制御文字〔タブを含む〕、禁止文字それぞれ、末尾の空白・ピリオド、予約名〔大文字小文字問わず、
  拡張子の有無を問わず〕）。自分自身を除外した大文字小文字無視の重複検査と、大文字小文字だけの名前変更。既定名
  `YYYY-MM-DD` / `_2` / `_3`、開始〜停止フォルダ名 `HHMMSS` / `_2`。`next_free_name` が 2 から始まる空き番号の
  最小の `_N` を、大文字小文字を無視して比べて返す（拡張子あり・なしの両方）（FR-031、FR-032、FR-032a、FR-033、
  FR-034、FR-048。`data-model.md`「Project」）。
- [X] T006 [P] `tests/unit/test_fsops.py` を書く: 排他作成（`"xb"`）は上書きを拒む、`mkdir` の衝突、
  `FileExistsError` での次の空き名による再試行（名前は `naming.next_free_name` から得る）、既存の宛先で
  `FileExistsError` を投げる偽の `FileOps` を通した上書きしない名前変更と公開、2段目が失敗したときにロールバックする
  大文字小文字だけの2段階名前変更、`rmdir` は再帰しない・フォルダが無ければ何もしない、`folder_created` の
  `st_birthtime` から `st_ctime` への代替（R11、R16、FR-036）。
- [X] T007 [P] `tests/unit/test_errorlog.py` を書く: 項目の形式（`data-model.md` の `ErrorLogEntry.time`、
  `ErrorLogEntry.operation`、`ErrorLogEntry.target`、`ErrorLogEntry.cause`）、サイズ上限を超えると古い項目から消える、
  ハンドラーの失敗は握りつぶす（FR-092、FR-093、R12）。
- [X] T008 [P] `tests/unit/test_imagemeta.py` を書く: `NNNN_HHMMSS.png` の名前解析と範囲の正否（解析できなければ
  時刻は空）、大文字小文字を問わない `.png`、pHYs の書き込みと読み出しの往復（`96 × scale` DPI）、pHYs が無ければ
  倍率 1、pHYs を書いても画素は変わらない（`data-model.md`「CaptureImage」、R6、FR-044）。
- [X] T009 [P] `tests/unit/test_menu_state.py` を書く: `AppState` の全組み合わせについて、`data-model.md`「MenuState」表の
  有効フラグと状態行の文言を表形式で検査する（待機中／撮影中、案件なし、`1 shot`、`(M failed)`、設定／新規作成／
  一覧が開いている、名前変更中、初期設定未完了）（FR-002〜FR-004、FR-007、FR-008）。

### Implementation of the foundation

- [X] T010 [P] `src/evidencemaker/core/i18n.py` を実装する: UI 全体の `en` / `ja` 文字列表（用語集のラベル、メニュー、
  状態行のテンプレート、FR-009、FR-021、FR-022、FR-032、FR-033、FR-038、FR-064、FR-066、FR-068、FR-077、FR-093 で
  使うエラー・拒否メッセージと理由 ID のすべて）と、検索関数 `t(lang, key, **fields)`。PDF の文字列とフォルダ名は
  これを通さない（FR-091）。
- [X] T011 [P] `src/evidencemaker/core/naming.py` を実装する: `validate_name`、`is_duplicate`、`default_project_name`、
  `session_folder_name`、`next_free_name(base, existing_names, ext="")`（純関数。casefold。2 から始まる最小の空き `_N`）。
  規則は `data-model.md`「Project」に従う。番号付与はこのモジュールが受け持つ（plan.md）。
- [X] T012 `src/evidencemaker/core/fsops.py` を research R11 に従って実装する: 排他作成、`mkdir`、`FileExistsError` で
  `naming.next_free_name` を呼ぶ再試行ループ、`FileOps` オブジェクト（[contracts/platform-layer.md](contracts/platform-layer.md)
  `FileOps`）を引数で受け取りその `rename_noreplace` / `publish_noreplace` を呼ぶ `rename_folder` と `publish_pdf`、
  ロールバック付きの大文字小文字だけの2段階名前変更、再帰しない `rmdir`、`folder_created`（`st_birthtime`、無ければ
  `st_ctime`。R16）。OS API、`ctypes`、`sys.platform` の分岐、`platform/` の import は使わない（憲法 II）。
  T011 に依存する。
- [X] T013 [P] `src/evidencemaker/core/errorlog.py` を実装する: `RotatingFileHandler`（1 MB、バックアップ1つ、UTF-8）の
  ラッパー `log_error(operation, target, cause)`。`data-model.md` の `ErrorLogEntry.time`、`ErrorLogEntry.operation`、
  `ErrorLogEntry.target`、`ErrorLogEntry.cause` を書き、例外を投げない
  （`logging.raiseExceptions = False`）。
- [X] T014 [P] `src/evidencemaker/core/imagemeta.py` を実装する: `parse_name`、名前順の PNG 一覧、PNG の pHYs チャンクの
  読み書き（保存時は Pillow の `dpi=`、読み出しは `Image.info["dpi"]`）（R6。`data-model.md`「CaptureImage」）。
  Pillow は pHYs の読み書き関数の中でだけ import する。名前解析と PNG の一覧では import しない（憲法 V）。
- [X] T015 [P] `src/evidencemaker/core/keyspec.py` を作り、`KeyBinding` データクラスとその JSON 変換だけを置く:
  `data-model.md` の `KeyBinding.os`、`KeyBinding.kind`、`KeyBinding.code`、`KeyBinding.label`（label は表示専用で、
  ログに残さない）。等価性は `(os, kind, code)` で判定する。登録の状態機械は T029 で加える。
- [X] T016 [P] `src/evidencemaker/core/menu_state.py` を実装する: `AppState` データクラス（`data-model.md` の
  `AppState.setup_complete`、`AppState.settings`、`AppState.session`、`AppState.open_screen`、`AppState.about_open`、
  `AppState.rename_open`、`AppState.export`、`AppState.permissions` の全フィールド）と、項目の有効フラグと状態行を返す
  純関数 `menu_state(app_state)`（FR-002、FR-003、FR-004、FR-007、FR-008）。
- [X] T017 `src/evidencemaker/platform/base.py` に [contracts/platform-layer.md](contracts/platform-layer.md) の
  プロトコルとデータクラスを定義する: `Platform`、`InputHook`、`WindowCapturer`、`TrayMenu`、`Notifier`、`Permissions`、
  `InstanceLock`、`Paths`、`FileOps`、`Press`、`RawInput`、`CaptureResult`、`MenuItem`。T015 に依存する。
- [ ] T018 [P] `src/evidencemaker/ui/transport.py` を実装する: `InProcessTransport`（Windows。辞書をキューで渡す）と
  `PipeTransport`（Mac。stdin / stdout 上の UTF-8 JSON lines。stderr はクラッシュ用に取っておく）。どちらも `send(msg)`
  と受信コールバックを持つ（[contracts/ui-ipc.md](contracts/ui-ipc.md)、R9）。
- [ ] T019 `src/evidencemaker/app.py` の `AppController` の骨格を実装する: `AppState` を持つ。ホストが処理する
  `queue.Queue`（Windows は `after(20)`、Mac は rumps の `Timer`）。ui-ipc.md の UI → Controller の全メッセージの
  振り分け表と、リクエスト ID 付きの `result {ok, errors[]}` 応答。変更のたびの `state` 配信。FR-007 と FR-008 のための
  `screen_opened` / `screen_closed` / `rename_dialog` / `export_state` の記録。`log_error` の処理。「すでに開いていれば
  前面へ」を含むメニュー選択の処理。コントローラ自身が出すメッセージを UI ホストへ `show_message` で送る
  `show_message(key, **fields)` の補助関数（[contracts/ui-ipc.md](contracts/ui-ipc.md)「コントローラが出す
  メッセージ」）。終了手順（FR-005、FR-051）は仮実装とし、T043 と T054 で完成させる。
  ほかのメッセージの処理は、各ストーリーのタスクが埋めるまで「未実装」として拒否を返す。T016、T017、T018 に依存する。
- [X] T020 [P] `src/evidencemaker/platform/win/instance.py`、`src/evidencemaker/platform/win/paths.py`（`Paths`
  プロトコル: `%APPDATA%\EvidenceMaker`、`<Documents>/EvidenceMaker`、エクスプローラーで開く）、
  `src/evidencemaker/platform/win/fileops.py`（両メソッドとも `os.rename` の `FileOps`）、
  `src/evidencemaker/platform/win/dpi.py`（起動時に Per-Monitor DPI Aware v2）を実装する（R4、R11、R15）。
  あわせて `src/evidencemaker/platform/win/permissions.py` を作る: `status()` は両方 `True` を返し、`open_settings` は
  何もしない（[contracts/platform-layer.md](contracts/platform-layer.md) `Permissions`）。
- [X] T021 [P] `src/evidencemaker/platform/win/tray.py`（`Shell_NotifyIcon` のアイコン、専用スレッドと専用メッセージループ
  上のポップアップメニュー、`update()` はそのスレッドへ受け渡す、グレーアウトした項目は選べない）と
  `src/evidencemaker/platform/win/notify.py`（`NIF_INFO | NIIF_WARNING | NIIF_NOSOUND` のバルーン、エラーは握りつぶす）を
  実装する（FR-001、FR-002、FR-016、R8、R9）。
- [ ] T022 [P] `src/evidencemaker/platform/mac/instance.py`（`instance.lock` への `flock`）、
  `src/evidencemaker/platform/mac/paths.py`（`~/Library/Application Support/EvidenceMaker`、`<Documents>/EvidenceMaker`、
  Finder で開く）、`src/evidencemaker/platform/mac/fileops.py`（`FileOps`: ctypes 経由の `renamex_np(RENAME_EXCL)`、
  それへの代替を持つハードリンクによる公開）を実装する（R11、R15）。
- [ ] T023 [P] `src/evidencemaker/platform/mac/menubar.py`（FR-002 の順の rumps メニュー、状態行、`update()` による
  有効フラグ）と `src/evidencemaker/platform/mac/notify.py`（`Popen` で `osascript display notification`、音なし、
  エラーは握りつぶす）を実装する（FR-001、FR-002、FR-016、R8）。
- [ ] T024 `src/evidencemaker/ui/host.py` を実装する: 非表示の Tk ルート、画面の登録（設定／新規作成／一覧は同時に
  1つまで、About は独立、前面へ出す）、トランスポートからのメッセージ処理、`screen_opened` / `screen_closed` の通知、
  `show_message` のウィンドウ（非モーダル、OK ボタン、前面に出す、画面には数えない。ui-ipc.md）、`quit` の処理
  （FR-008）。ホストは PDF 出力のために `FileOps` を受け取る。`python -m evidencemaker.ui --ipc` 用の
  `src/evidencemaker/ui/__main__.py` を作る（Mac の子プロセスの入口。ホストに渡す `platform.mac.fileops` を作る。
  最後のウィンドウが閉じると終了する）。T018 に依存する。
- [ ] T025 `src/evidencemaker/platform/mac/uichild.py` を実装する: 子が動いていないときの最初の `open_screen` か
  `show_message` で UI 子プロセスを起動し、最初に
  現在の `state` を送り、その PID を `InputHook.set_own_pids` で伝える。子プロセスが落ちたらログに残し、`open_screen` /
  `rename_open` / `export` を none に戻してメニューを有効に戻す。終了時は `quit` を送り、最大5秒待つ
  （[contracts/ui-ipc.md](contracts/ui-ipc.md)「Lifecycle (Mac)」、R9）。T018、T019、T024 に依存する。
- [ ] T026 `src/evidencemaker/__main__.py` を実装する: `InstanceLock` を取得し（2つ目の起動は何もせず終了コード 0 で
  終わる、FR-006）、Windows か Mac の `Platform` 一式（`fileops` を含む）を組み立て、`AppController` とトレイを起動
  する。Windows では同じプロセス内の UI ホスト（T024）へ `Platform.fileops` を渡す。US3 / US1 で本実装に
  置き換わるまでは `src/evidencemaker/platform/stubs.py` を使う: `off` のままの `InputHook` と、
  `error="not_implemented"` を返す `WindowCapturer`。T019、T024、および T020、T021（Windows）/ T022、T023、T025（Mac）
  に依存する。

**Checkpoint**: 基盤の `pytest tests/unit` が通る。現在の OS でアプリが起動し、常駐メニュー（状態行、
`menu_state` に従うグレーアウト）が出る。2つ目の起動は黙って終わる。

---

## Phase 3: User Story 3 - Initial setup and capture key registration (Priority: P1) 🎯 prerequisite of US1

**Goal**: 初回起動時に設定画面が初期設定として開く。撮影キー（と任意の赤丸付き撮影キー）を登録し、保存先、
表示言語、1ページの枚数を選んで保存できる。Mac では権限の状態を表示する。続いて、キャプチャー開始に必要な案件を
新規作成で作れる（FR-007）。

**Independent Test**: 設定ファイルなしで起動する。初期設定が開き、新規作成／キャプチャー開始／一覧を開く… がグレーアウト
している。撮影キーを登録し（Ctrl+F9、左右クリック、Enter、Shift 単独は拒否、Esc は取り消し）、保存すると、
再起動なしで新規作成が有効になる。それで案件を作るとキャプチャー開始が有効になる（US3 のシナリオ 1〜8。
ダイアログは US4 のシナリオ 1〜4、9）。

### Tests for User Story 3

- [X] T027 [P] [US3] `tests/unit/test_keyspec.py` を書く: R3 の登録状態機械を、台本どおりの `RawInput` の列で検査する。
  Esc は取り消して以前のキーを保つ、左右クリックは拒否、Enter 単独は拒否、修飾キーを押したままのキーは `combination`
  で拒否、Ctrl のあと F9 は `modifier_alone` ではなく `combination`、修飾キーだけを押して離すと `modifier_alone` で
  拒否、中ボタン・サイドボタンは受理、もう一方の枠と同じキーは拒否（`same_as_other_key`）、受理／拒否／取り消しの
  結果（FR-020〜FR-024。`data-model.md`「Registration」）。
- [X] T028 [P] [US3] `tests/unit/test_settings.py` を書く: 既定値（`data-model.md` の `Settings.save_dir`、
  `Settings.images_per_page`、`Settings.language`、`Settings.red_circle_key`）、
  [contracts/settings-schema.md](contracts/settings-schema.md) の JSON スキーマによる検証、読めないファイルは
  未設定として扱いログに残す、別 OS の `KeyBinding` は未登録として扱う、保存の4手順を順に行い最初の失敗で止まる、
  ロールバックはその試行で作ったフォルダだけを深い方から消す（設定フォルダは消さない）、手順1の拒否はそれだけを示し
  後続の手順を行わない、新しい `save_dir` の直下でなくなった `Settings.current_project` は解除する
  （FR-070〜FR-075、FR-092）。

### Implementation for User Story 3

- [X] T029 [US3] `src/evidencemaker/core/keyspec.py` に `Registration` を加える: 状態と拒否理由は `data-model.md` の
  `Registration.state` と `Registration.reason` のとおりにする（判定規則は research R3）。T027 と T015 に依存する。
- [X] T030 [P] [US3] `src/evidencemaker/core/settings.py` を実装する: `data-model.md` の `Settings.save_dir`、
  `Settings.capture_key`、`Settings.red_circle_key`、`Settings.images_per_page`、`Settings.language`、
  `Settings.current_project` のフィールドと規則を持つ `Settings`。読み込みと検証は
  [contracts/settings-schema.md](contracts/settings-schema.md) に従う（未知のフィールドは捨てる。`current_project` は
  `save_dir` を基準に解決するフォルダ名）。ロールバック付きの保存手順 1〜4、手順4は一時ファイル + `os.replace`、
  FR-075 の解除（FR-072、FR-073、FR-074、FR-075）。T028、T012、T013 に依存する。
- [X] T031 [P] [US3] `src/evidencemaker/platform/win/keynames.py`（`GetKeyNameTextW` のラベル、マウスボタンのラベル）と、
  `src/evidencemaker/platform/win/hooks.py` の `register` / `off` モードを実装する: 専用メッセージループを持つ
  専用フックスレッド、`WH_KEYBOARD_LL` と `WH_MOUSE_LL`、共有スナップショット `{mode, capture_key, red_key, own_pids}`、
  `register` 中は全キーと左右以外のボタンを `RawInput` で報告、左右ボタンは素通し、「押下を抑止したときだけ解放も
  抑止」の追跡、合成されたキーと左右クリックは無視、コールバックはキューに積むだけ（R1、R3。
  [contracts/platform-layer.md](contracts/platform-layer.md) `InputHook`）。`capture` モードは T038 で加える。
- [ ] T032 [P] [US3] `src/evidencemaker/platform/mac/keynames.py`（CGKeyCode のラベル表、マウスのラベル）、
  `register` / `off` モードの `src/evidencemaker/platform/mac/eventtap.py`（専用 `CFRunLoop` を持つスレッド上の
  変更可能モードの `CGEventTapCreate`、`kCGEventTapDisabledByTimeout` / `ByUserInput` での再有効化、オートリピートの
  フラグ、`NSWorkspaceDidActivateApplicationNotification` で保持する最前面 PID）、
  `src/evidencemaker/platform/mac/permissions.py`（`CGPreflightScreenCaptureAccess`、`AXIsProcessTrusted`、
  `open_settings` の URL。ユーザーに問い合わせない）を実装する（R2、R3、R17、FR-076）。`capture` モードは T039 で加える。
- [ ] T033 [US3] `src/evidencemaker/ui/settings_screen.py` を作る: 設定と初期設定を兼ねる1画面。`Settings.save_dir` の
  参照…、撮影キーと赤丸付き撮影キーの行（登録… / 解除と直近の拒否理由）、1ページの枚数（1、2、3、
  `Settings.images_per_page`）、表示言語（`Settings.language`）、Mac だけの権限の行（「未許可」/「✓ 許可済み」と
  システム設定を開く。Windows では隠す）。保存に失敗したら画面を開いたまま理由をすべて示し、成功したら閉じる。
  キャンセルや閉じる操作は入力を捨てる（FR-009、FR-023、FR-070、FR-076）。見た目は `docs/mockups/html/Settings.html`。
  spec.md と食い違う箇所は spec.md に従う。T018、T024 に依存する。
- [ ] T034 [P] [US3] `src/evidencemaker/ui/new_project.py` を作る: 提案名（`suggest_project_name`）を入れて選択した
  名前欄、入力中に理由をすべて示して OK を無効にする検証、重複時は「同じ名前のフォルダがあります」を示してダイアログを
  開いたままにする、成功したら閉じる（FR-009、FR-031〜FR-033）。見た目は `docs/mockups/html/NewProject.html`。
  キャプチャー開始に現在の案件が要るため US3 で作る（「Story order」）。T024 に依存する。
- [ ] T035 [US3] `src/evidencemaker/app.py` に US3 の処理を実装する: 起動時に設定を読み、`setup_complete` を求める
  （FR-004、FR-073）。完了するまで毎回の起動で初期設定を自動で開く。`start_registration` / `cancel_registration`
  （フックのモード `register` / `off`、フックのイベントを `Registration` へ渡す、`register_event` メッセージ、
  登録待ちはボタンを離した時点から始める）。`save_settings`（`core/settings.py` による FR-072 の手順、FR-075、
  失敗は FR-092 でログに残す、再起動なしでメニューの制限を解く、表示言語をメニューと以後の画面に適用する、FR-091）。
  `get_permissions` / `open_permission_settings`。撮影中は設定を開けない（FR-073）。
  T029、T030、T033、および T031（Windows）/ T032（Mac）に依存する。
- [ ] T036 [US3] `src/evidencemaker/app.py` に案件作成の処理を実装する: `suggest_project_name`（FR-031）。
  `create_project`（`core/naming.py` で検証、`core/fsops.py` で `Settings.save_dir` の下に作る、無くなった `save_dir` は
  作り直す、`Settings.current_project` にして保存する、FR-030、FR-037、FR-039。OS の理由で失敗したら FR-093 の理由を
  `result` で返してダイアログを開いたままにし、`create_folder` としてログに残す、FR-092、FR-093）。`fs_changed` の配信。
  メニューの新規作成… と、メニューのためのダイアログの開閉の記録（FR-007、FR-008）。T035、T034 に依存する。

**Checkpoint**: 現在の OS で US3 の独立テストに合格する（手動シナリオ 1〜3、14）。`pytest
tests/unit/test_keyspec.py tests/unit/test_settings.py` が通る。

---

## Phase 4: User Story 1 - Accumulate screenshots of the active window with one key (Priority: P1) 🎯 MVP

**Goal**: キャプチャー開始から停止までの間、撮影キーを押すとアクティブウィンドウ（影なし、カーソルなし）を
開始〜停止フォルダに `NNNN_HHMMSS.png` として保存する。キー本来の動作は抑止し、変わるのは枚数だけである。

**Independent Test**: 撮影キーを登録し、現在の案件フォルダがある状態で、開始し、キーを数回押し、停止する。
`HHMMSS` フォルダに押した回数分の連番 PNG がある（US1 のシナリオ 1〜9）。

### Tests for User Story 1

- [X] T037 [P] [US1] `tests/unit/test_session.py` を書く: `CaptureSession` の開始時チェックの順序（案件が存在する →
  無ければ「案件が見つかりません」、Mac の権限 → 無ければ FR-077 のメッセージ、`HHMMSS[_N]` フォルダを作る）、
  `data-model.md` の `CaptureSession.next_seq` は 1 から始まりキューの順に割り当て、成功時だけ増やし再利用しない、
  `shots` / `failed` の件数と状態行の数値、0枚で停止するとフォルダを `rmdir` だけで消す、フォルダが消えていれば停止時に
  何も消さない、停止完了の前に Press のキューを処理し切る、自アプリのウィンドウで素通しした押下は失敗に数えない
  （FR-013〜FR-016、FR-034、FR-035、FR-038、FR-077）。

### Implementation for User Story 1

- [X] T038 [US1] `src/evidencemaker/platform/win/hooks.py` に `capture` モードを加える: 最前面の PID が `own_pids` に
  なければ撮影キーの押下と解放を抑止する。物理的な押下1回につき `Press`（`data-model.md` の `Press.kind` = `capture`、
  `Press.hwnd_or_none`、`Press.cursor_xy`、`Press.time`）をちょうど1つキューに積む（リピートは無視）。`set_own_pids`。
  押下と解放の間にモードが変わっても、解放だけが残ることはない（R1。FR-011、FR-012、FR-013、FR-018、FR-019）。
  T031 に依存する。
- [ ] T039 [US1] `src/evidencemaker/platform/mac/eventtap.py` に、同じ3つの規則で `capture` モードを加える
  （`kCGKeyboardEventAutorepeat`、保持した最前面 PID を整数として読む、`own_pids` に UI 子プロセスを含む）
  （R2。FR-011〜FR-013、FR-018、FR-019）。T032 に依存する。
- [X] T040 [P] [US1] `src/evidencemaker/platform/win/capture.py` を実装する: キューの HWND を検証する（`IsWindow`、
  表示中、最小化でない、シェルのクラス `Progman`、`WorkerW`、`Shell_TrayWnd`、`Shell_SecondaryTrayWnd` なら
  `no_active_window`）。ルートのオーナーを使う。`PrintWindow(PW_RENDERFULLCONTENT)` の DIB を
  `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)` で切り抜く。真っ黒な結果は失敗とする。
  `scale = GetDpiForWindow / 96` の `CaptureResult` を1秒以内に返し、UI を一切出さない（R4、R6。FR-010、FR-016）。
- [ ] T041 [P] [US1] `src/evidencemaker/platform/mac/capture.py` を実装する: 保持した PID について
  `CGWindowListCopyWindowInfo` で最前面の通常ウィンドウを求め、対応する `SCWindow` を探す。`showsCursor = False`、
  `ignoreShadowsSingleWindow = True`、サイズ × `pointPixelScale` の `SCContentFilter(desktopIndependentWindow:)` を作り、
  `SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_` を1秒タイムアウトの
  `threading.Event` で待つ。`CGImage` → Pillow 画像、`scale = pointPixelScale`（R5、R6。FR-010、FR-016）。
- [X] T042 [US1] `src/evidencemaker/core/session.py` を実装する: `data-model.md`「CaptureSession」のとおりの
  `CaptureSession`（`CaptureSession.project`、`CaptureSession.folder`、`CaptureSession.next_seq`、`CaptureSession.shots`、
  `CaptureSession.failed`）。`start()` のチェックと、`core/naming.py` と `core/fsops.py` によるフォルダ作成。
  開始時チェックは `start()` だけで行い、FR-038 か FR-077 の拒否理由を返す（Mac の権限の状態は呼び出し側が渡す）。
  `handle_result()` は押した時刻で `NNNN_HHMMSS.png` を書き、`core/imagemeta.py` で pHYs 倍率を書き、
  `open(..., "xb")` を使う。失敗の記録。`stop()`（FR-013〜FR-016、FR-034、FR-035）。
  T037、T011、T012、T014 に依存する。
- [ ] T043 [US1] `src/evidencemaker/app.py` に撮影を組み込む: 1本の FIFO の撮影ワーカースレッド（`Press` を1つずつ処理。
  Pillow はその中で遅延 import）、キャプチャー開始／停止のメニュー処理、フックのモード `capture` / `off` と
  `set_own_pids`（メインプロセス。Mac は UI 子プロセスの PID も）、結果ごとの状態行の更新、失敗時の処理（`Notifier` で
  通知、FR-092 でログ、失敗数）、成功時は音・ポップアップ・通知を出さず枚数だけを変える（FR-015）、フォルダ作成や
  rmdir の失敗時の `show_message` による FR-093 のメッセージとログ、変更のたびの `fs_changed` 配信（FR-068）、
  撮影中の終了は確認なしで停止してから終了（FR-005）。T042、T035、および T038、T040（Windows）/ T039、T041（Mac）に
  依存する。
- [ ] T044 [US1] `src/evidencemaker/app.py` のキャプチャー開始の処理で、`Permissions.status()` を
  `CaptureSession.start()` に渡し、返った拒否を `show_message` で示す: FR-038 は FR-038 の案内（一覧で案件を選ぶか、
  新規作成… で作る）付きの「案件が見つかりません」、FR-077 は欠けている権限を名指しするメッセージ。チェック自体は
  `core/session.py`（T042）に置いたままにする。画面は自動で開かず、ログにも残さない（FR-038、FR-077、
  US3 シナリオ 6、US4 シナリオ 8）。T043 に依存する。

**Checkpoint**: US1 の独立テストに合格する（quickstart.md の手動シナリオ 4〜7、16）。`pytest
tests/unit/test_session.py` が通る。ここまでが MVP（初期設定 + 新規作成 + 撮影）である。

---

## Phase 5: User Story 2 - Export accumulated screenshots to a single PDF (Priority: P1)

**Goal**: 一覧画面から、開始〜停止フォルダ（または案件の全開始〜停止フォルダ）を、1ページ 1・2・3 枚で、
ステップ番号、撮影時刻、ヘッダーの日付、ページ番号付きのしおり付き PDF に出力する。上書きはしない。

**Independent Test**: PNG の入ったフォルダについて、一覧を開き、フォルダを選んで PDF化 を押す。A4 縦・1ページ2枚・
しおり付きの `<フォルダ名>.pdf` ができる。もう一度出力すると `<フォルダ名>_2.pdf` ができる（US2 のシナリオ 1〜8）。

> PDF化 は一覧から始めるため、このフェーズで一覧画面の土台（ツリー、列、更新、フォルダを開く、存在確認、PDF化）も作る。
> US4 では印、「この案件で撮影」、名前変更を加える。

### Tests for User Story 2

- [X] T045 [P] [US2] `tests/unit/test_pdf_layout.py` を書く: `data-model.md` の `Settings.images_per_page` = 1、2、3 の
  枠の寸法を [contracts/file-layout.md](contracts/file-layout.md) の検算値（順に 267 × 150.2 mm、189 × 106.3 mm、
  190 × 106.9 mm）で検査する。統一倍率 `k = W / 1920`、見かけの大きさ = 画素数 ÷ pHYs 倍率、縮小のみ（拡大しない）と
  中央寄せ、最終ページの枠が少ない場合、欠番を詰めるステップ番号、名前が解析できないときの空の時刻
  （FR-041〜FR-044、SC-007）。
- [X] T046 [P] [US2] `tests/unit/test_pdf_export.py` を書く: 一時フォルダ上の `ExportJob` について、ページ数 =
  ceil(n / 1ページの枚数)、ステップごとの最上位しおり `Step N  HH:MM:SS`、ヘッダーの文字列と作成日の出どころ、
  `.~<name>.<rand>.pdf.tmp` に書いてから上書きせずに `<name>.pdf`、`<name>_2.pdf`、… として公開、画像間でのキャンセルは
  一時ファイルを消し完成済みの PDF は残す、1フォルダの失敗でも残りを続ける、`data-model.md` の `ExportJob.skipped` は
  開始時に決まる（`capturing` / `no_images`）、古い `.~*.pdf.tmp` は出力時に消す、一時ファイルは PDF に数えない、
  PNG ファイルは変わらない（FR-045〜FR-051、FR-032a）。
- [X] T047 [P] [US2] `tests/unit/test_tree.py`（土台）を書く: ディスクから作る名前順のツリー、案件の枚数合計、
  大文字小文字を問わない拡張子で数え `.~*.pdf.tmp` を除く `png_count` / `pdf_count`、PDF 列の `✓` / `✓N`、
  `save_dir` が無いときの空のツリーと `missing_save_dir = True`（FR-060〜FR-062、FR-068。`data-model.md`「TreeNode」）。

### Implementation for User Story 2

- [X] T048 [P] [US2] `src/evidencemaker/core/pdf_layout.py` を実装する: [contracts/file-layout.md](contracts/file-layout.md)
  「PDF」に従う純粋な寸法計算（用紙サイズ、10 mm の余白、8 mm のヘッダー／フッター帯、6 mm の見出し、等分した枠、
  倍率の規則）を `Settings.images_per_page` について行う。T045 に依存する。
- [X] T049 [P] [US2] `src/evidencemaker/core/tree.py`（土台）を実装する: `data-model.md` の `TreeNode.kind`、
  `TreeNode.name`、`TreeNode.path`、`TreeNode.created`（`core/fsops.folder_created`）、`TreeNode.shots`、
  `TreeNode.pdf_count` を持つノードを
  ディスクから作る。開始〜停止フォルダの件数は `data-model.md` の `SessionFolder.png_count` と
  `SessionFolder.pdf_count` に従い、ファイル名だけから数える（画像を読まず、Pillow も import しない）。
  `missing_save_dir`。印（`TreeNode.is_current`、`TreeNode.is_capturing`）は T056 で埋める。T047、T014 に依存する。
- [X] T050 [US2] `src/evidencemaker/core/pdf_export.py` を実装する: `data-model.md`「ExportJob」に従う `ExportJob`
  （`ExportJob.targets`、`ExportJob.skipped`、`ExportJob.done`、`ExportJob.failed`、`ExportJob.cancel`）。ReportLab は
  遅延 import。Pillow で品質 90・4:4:4 の JPEG を `BytesIO` に作る。しおりは `bookmarkPage` + `addOutlineEntry` +
  `showOutline`。フォント選択と CID フォントへの代替は research R10。呼び出し側が渡す `FileOps` を使い
  `core/fsops.publish_pdf` で一時ファイル → 公開。ヘッダーの日付は開始〜停止フォルダの作成日
  （`core/fsops.folder_created`）。T046、T048、T012、T014 に依存する。
- [ ] T051 [US2] `src/evidencemaker/ui/list_screen.py`（土台）を作る: 名前 / 日時 / 枚数 / PDF の列を持つツリー、
  ボタンと右クリックメニューの一覧操作（更新、フォルダを開く、PDF化）、「フォルダが見つかりません」の拒否と再読み込み
  （FR-064 の存在確認を最初に行う）、保存先が無いときのメッセージ、`fs_changed` と画面を開いたときの再読み込み
  （FR-060、FR-061、FR-064、FR-068）。見た目は `docs/mockups/html/List.html`。T024、T049 に依存する。
- [ ] T052 [US2] `src/evidencemaker/ui/export_view.py` を作る: 出力は UI プロセスのワーカースレッドで、ホストの
  `FileOps`（T024）を使って行う。キャンセル
  ボタン付きの進捗表示を、終わったらサマリー（出力・スキップ・失敗の件数と、スキップ・失敗したフォルダごとの理由）に
  置き換える。実行中とサマリー表示中は、一覧を閉じる操作とほかの操作を使えなくする。PDF ごとに `export_state` と
  `pdf_written` を送り、失敗したフォルダごとに `log_error` メッセージ（operation `export_pdf`、対象、原因）を送る
  （FR-092）。キャンセルと FR-050 のスキップはログに残さない（FR-049、FR-050、FR-051）。T050、T051 に依存する。
  配置は `docs/mockups/html/List.html` を見る。`docs/mockups/html/PdfPreview.html` は出力される PDF の見本であり、
  この画面の見本ではない。
- [ ] T053 [US2] `src/evidencemaker/app.py` に US2 の処理を実装する: `check_export`（FR-064 の存在確認を最初に行い、
  FR-049 / FR-050 のために撮影中のフォルダを返す）、`open_folder`（FR-064 のあと `Paths.open_in_file_manager`）、
  `pdf_written` → `fs_changed`、一覧を閉じられなくする `export_state` の記録、メニューからの `open_screen list`
  （FR-008）。T035、T051 に依存する。
- [ ] T054 [US2] `src/evidencemaker/app.py` の終了手順を完成させる: 待機中なら出力を取り消し（一時ファイルを消す、
  サマリーは出さない）終了する。撮影中なら先に停止する。Mac では UI 子プロセスに `quit` を送り最大5秒待つ
  （FR-005、FR-051）。T043、T052、T025 に依存する。

**Checkpoint**: US2 の独立テストに合格する（手動シナリオ 8、10〜12、21）。`pytest tests/unit/test_pdf_layout.py
tests/unit/test_pdf_export.py tests/unit/test_tree.py` が通る。US1 と US2 で、撮影から PDF までが一通り使える。

---

## Phase 6: User Story 4 - Create projects and manage them in the list (Priority: P2)

**Goal**: 一覧からの現在の案件の選択、名前変更、現在の案件と撮影中の印。（新規作成ダイアログは US3 で、
「案件が見つかりません」の拒否は US1 で作る。「Story order」を参照。）

**Independent Test**: 新規作成で案件を作る。一覧に現在の案件の印、枚数、PDF 数が正しく出る。名前変更と案件の切り替えが
US4 のシナリオ 5〜8、10 のとおりに動く（1〜4 と 9 は US3 で確かめる）。

### Tests for User Story 4

- [X] T055 [P] [US4] `tests/unit/test_tree.py` に印と操作の可否を加える: `is_current` / `is_capturing` のフラグ。
  `data-model.md`「List action availability」の順序（存在確認が先、次に撮影状態の規則）で、この案件で撮影、PDF化、
  名前変更、フォルダを開く、更新を検査する。`AppState.rename_open` か `AppState.export` ≠ none の間は一覧操作を
  すべて使えない。撮影中フォルダの案件は名前変更できない。名前変更に現在の案件が追従する（FR-063〜FR-068）。

### Implementation for User Story 4

- [X] T056 [US4] `src/evidencemaker/core/tree.py` に、T055 で述べた印と操作の可否の判定を加える
  （FR-063、FR-064、FR-065、FR-066、FR-068）。T055、T049 に依存する。
- [ ] T057 [P] [US4] `src/evidencemaker/ui/rename_dialog.py` を作る: 一覧に対するモーダルなダイアログ、新規作成と同じ
  検証、名前を変えずに OK を押すと閉じる、`rename_dialog {open}` を送る（FR-007、FR-008、FR-009、FR-032a、FR-033）。
  T024 に依存する。
- [ ] T058 [US4] `src/evidencemaker/ui/list_screen.py` を拡張する: 現在の案件の印、撮影中フォルダの印、T056 の判定に
  つないだ「この案件で撮影」と名前変更のボタンと右クリック項目、使えない操作が何もしなかった理由を示すメッセージ
  （PDF化 を除く。その拒否はサマリーで示す）、`rename_dialog` の開閉の管理。名前変更ダイアログを開いたまま一覧を
  閉じると、ダイアログを閉じて名前変更を取り消す（FR-008、FR-063〜FR-066、FR-068）。T056、T057、T051 に依存する。
- [ ] T059 [US4] `src/evidencemaker/app.py` に US4 の処理を実装する: `set_current_project`（FR-064 の確認の
  あと FR-065）。`rename` は FR-064 → 名前が同じなら閉じる → FR-066 → FR-032 / FR-032a / FR-033 →
  `Platform.fileops` を渡した `core/fsops.rename_folder` → FR-067（現在の案件が追従）の順に行う。OS の理由（使用中、アクセス拒否、親フォルダが無い）で名前変更が
  失敗したら、中途半端な状態を残さず（大文字小文字だけの2段階の名前変更はロールバックする）、操作名を示す FR-093 の
  メッセージを出し、`rename_folder` としてログに残す（FR-092、FR-093）。`Settings.current_project` の保存（FR-037）、
  `fs_changed` の配信、メニューのための名前変更ダイアログの開閉の記録（FR-007、FR-008）。T036、T058 に依存する。

**Checkpoint**: US4 の独立テストに合格する（手動シナリオ 13、22〜25）。`tests/unit/test_tree.py` がすべて通る。

---

## Phase 7: User Story 5 - Capture with a red circle at the click position (Priority: P3)

**Goal**: 任意で登録する2つ目のキーで、カーソル位置に赤丸を描いた PNG を保存する。表示倍率によらず、画面上で
同じ大きさに見える。

**Independent Test**: 赤丸付き撮影キーを登録し、撮影中にアクティブウィンドウの中で押す。PNG には、カーソルを中心に
（画面上で）直径約 50 px・太さ約 3 px の赤丸がある。ウィンドウの外なら赤丸は無い（US5 のシナリオ 1〜3）。

### Tests for User Story 5

- [X] T060 [P] [US5] `tests/unit/test_redcircle.py` を書く: `draw_red_circle(image, center, scale)` は倍率 1、1.5、2 で、
  外径 `round(50 × s)`、太さ `max(1, round(3 × s))`、色 `(255, 0, 0)` の円を点を中心に描く。変わるのは円の外接矩形の
  中だけ。中心が画像の外なら何も描かない。4倍スーパーサンプリングで縁が滑らかになる（R7、FR-017、US5 シナリオ 3）。

### Implementation for User Story 5

- [X] T061 [P] [US5] `src/evidencemaker/core/redcircle.py` を実装する（research R7 に従う `draw_red_circle`。Pillow だけを
  使うので OS なしでテストできる。Pillow は関数の中で import する）。T060 に依存する。
- [ ] T062 [US5] `src/evidencemaker/platform/win/hooks.py` と `src/evidencemaker/platform/mac/eventtap.py` の `capture`
  モードを拡張し、`Settings.red_circle_key`（null でないとき）も捕まえて、`data-model.md` の `Press.kind` = `red` と
  `Press.cursor_xy` を持つ `Press` をキューに積む（Windows はフックから得る物理ピクセル、Mac は `CGEventGetLocation`）
  （R1、R2、FR-011、FR-024）。T038（Windows）/ T039（Mac）に依存する。
- [ ] T063 [US5] `src/evidencemaker/platform/win/capture.py` と `src/evidencemaker/platform/mac/capture.py` を拡張し、
  `CaptureResult.cursor_in_image` を埋める（Windows は拡張フレームの原点を引く。Mac はウィンドウ境界の原点を引いてから
  倍率を掛ける。外なら `None`）（R7、FR-017）。T040（Windows）/ T041（Mac）に依存する。
- [ ] T064 [US5] `src/evidencemaker/app.py` と `src/evidencemaker/core/session.py` で、`Press.kind == "red"` かつ
  `cursor_in_image` が null でないとき、保存前に `core/redcircle.py` で円を描く。設定画面の赤丸付き撮影キーの行
  （登録… / 解除、「未登録（オフ）」）が端から端まで動くことを確かめる（FR-017、FR-022、FR-024）。
  T061、T062、T063 に依存する。

**Checkpoint**: US5 の独立テストに合格する（手動シナリオ 9）。

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: About、ライセンスの再確認、README、最終検証。

- [ ] T065 [P] `THIRD_PARTY_LICENSES.md`（T001 で作成）を、`pyproject.toml` で最終的に固定した依存のバージョンと照らし、
  バージョンと本文を更新する。About に出る内容と一致し続けること（FR-082、憲法 I）。
- [X] T066 [P] `tests/unit/test_licenses.py` を書く: `pyproject.toml` の実行時依存すべてに節がある、自身のライセンスが
  最初の節である、About の解析が見出しを一覧に、本文をテキスト欄に分ける（FR-082、R14）。さらに、テスト用 venv の
  `importlib.metadata.distributions()` を走査し、License フィールドか分類子に GPL、LGPL、AGPL を含む
  ディストリビューションがあれば失敗させる（憲法 I「直接・間接を問わず」）。
- [ ] T067 `src/evidencemaker/ui/about.py`（開くときに `THIRD_PARTY_LICENSES.md` を解析する。アプリ名とバージョン、
  一覧、ライセンス本文の欄）と、`src/evidencemaker/app.py` の About の処理（`about_open`、前面へ出す、撮影中も開ける、
  `open_screen` とは独立）を作る（FR-008、FR-080〜FR-082）。T001、T065 に依存する。
- [X] T068 [P] ルートの `README.md` を書く。憲法の「Development Workflow」が求める内容を含める: ビルドと実行の手順
  （quickstart.md「Setup」/「Run」）、Mac の権限とその再付与の方法（R17）、管理者権限のアプリが前面にあるとキーを
  検出できないこと、サイドボタンを割り当て直すマウスソフトへの対処、A3 を縮小印刷したときのこと、依存ライセンスの一覧。
- [ ] T069 テストを再実行し、OS 間の対等性を確認する: `pytest tests/unit` が通る。一方の OS にしかない機能が無い
  （FR-090、憲法 II）。`core/` のどのモジュールも `platform/`、`ctypes`、`win32*`、`objc` / pyobjc のフレームワークを
  import せず、`sys.platform` で分岐しない。`ReportLab` と `Pillow` は
  使う関数の中（撮影ワーカー、PDF 出力、pHYs の読み書き）でだけ import し、`core.tree` や `core.session` の import や
  一覧を開く操作ではそれらを読み込まない（憲法 V）。禁止ライブラリと GPL / LGPL / AGPL のディストリビューションが
  入っていない（T066。憲法 I と「Technical Constraints」）。
- [ ] T070 [quickstart.md](quickstart.md) の手動検証シナリオ 1〜25 とエラー経路の抜き取り確認を Windows と Mac で行い、
  結果を PR に記録する（憲法の「Development Workflow」、SC-001〜SC-010）。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 依存なし。すぐに始められる。
- **Foundational (Phase 2)**: セットアップの後。**すべてのユーザーストーリーを止める**。
- **US3 (Phase 3)**: 基盤の後。
- **US1 (Phase 4)**: 基盤と、US3 のタスク（T030、T031（Windows）/ T032（Mac）、T035、T036）の後。撮影には
  登録済みのキー、保存先、現在の案件が要る。
- **US2 (Phase 5)**: 基盤の後。PDF のコア（T045〜T050）は US1 と US3 から独立している。一覧 UI（T051〜T054）には
  T035 が要り、T054 には T043 も要る。
- **US4 (Phase 6)**: US2 の一覧の土台（T049、T051）と T036 の後。
- **US5 (Phase 7)**: US1（T038〜T043）の後。赤丸付き撮影キーの行は US3 の設定画面を使う。
- **Polish (Phase 8)**: 必要なストーリーがすべて終わった後。

### Within Each Story

- テストのタスクを先に行い、実装前に失敗することを確かめる。
- `core/` のモジュールを、それを呼ぶプラットフォームと UI のコードより先に作る。`app.py` の処理は、その UI と
  プラットフォームの部分の後、最後に作る。
- 同じファイルを編集するタスク（`app.py`、`hooks.py`、`eventtap.py`、`capture.py`、`list_screen.py`、`tree.py`、
  `keyspec.py`）同士には [P] を付けず、タスクの順に行う。

### Parallel Opportunities

- セットアップ: T002 と T003。
- 基盤: テスト T004〜T009 を同時に。次に T010、T011、T013〜T016 を同時に（T012 は T011 の後）。T018、T020、T021、
  T022、T023 を同時に。
- US3: T027 と T028 を同時に。T030、T031、T032 を同時に。T034 は T033 と並行に。
- US1: T040 と T041 を同時に。
- US2: T045、T046、T047 を同時に。T048 と T049 を同時に。
- US4: T055 と T057 を同時に。
- 仕上げ: T065、T066、T068。
- 2人の開発者が OS で分担すれば、Windows だけのタスクと Mac だけのタスクを並行して進められる。

## Parallel Example: Foundation tests and core modules

```text
# 同時に:
Task: "Write tests/unit/test_naming.py"            (T005)
Task: "Write tests/unit/test_fsops.py"             (T006)
Task: "Write tests/unit/test_imagemeta.py"         (T008)

# 次に同時に:
Task: "Implement src/evidencemaker/core/naming.py"     (T011)
Task: "Implement src/evidencemaker/core/imagemeta.py"  (T014)

# T011 の後:
Task: "Implement src/evidencemaker/core/fsops.py"      (T012)
```

## Implementation Strategy

### MVP First (US3 + US1)

1. Phase 1 セットアップ、Phase 2 基盤。
2. Phase 3 US3（初期設定とキー登録）、次に Phase 4 US1（撮影）。
3. **Stop and validate**: 手動シナリオ 1〜7、16。この時点で案件を作り、エビデンスの PNG を集められる。

### Incremental Delivery

1. US2 を加える → 一覧から PDF を出力する（ツールの中核の使い方がそろう）。
2. US4 を加える → 名前変更、一覧からの現在の案件の切り替え、印。
3. US5 を加える → 赤丸付き撮影。
4. 仕上げ: About、ライセンスの再確認、README、両 OS での手動検証一式。

### Parallel Team Strategy

基盤の後、1人は Windows のプラットフォームのコード、1人は Mac のプラットフォームのコード（フック、撮影、権限）、
1人は `core/` と UI を担当する（US2 の PDF のコアはすぐに始められる）。

## Notes

- [P] のタスクは別のファイルを触り、未完了のタスクに依存しない。
- 各ストーリーに独立テストがある。どのチェックポイントでも止めて検証できる。
- タスクごと、または論理的なまとまりごとにコミットする。秘密情報はコミットしない。
- 曖昧なタスク、同じファイルの競合、上に挙げていないストーリー間の依存を避ける。
- このタスク一覧とあわせて plan.md の構成に加えたファイル: `platform/stubs.py`、`platform/win/paths.py`、
  `platform/win/fileops.py`、`platform/win/permissions.py`、`platform/mac/paths.py`、`platform/mac/fileops.py`、
  `platform/mac/uichild.py`、`ui/__main__.py`、
  `core/redcircle.py`、`tests/unit/test_redcircle.py`、`tests/unit/test_licenses.py`。
- 実装中に追加したファイル: `platform/hooklogic.py`（両フックが共有する抑止の規則。テストできるように分けた）、
  `ui/screens.py`、`ui/name_form.py`（新規作成と名前変更で共有する名前入力）、
  `tests/unit/test_hooklogic.py`、`tests/unit/test_transport.py`、`core/licenses.py`（About と `test_licenses.py` が
  共有する `THIRD_PARTY_LICENSES.md` のパーサ）。
- Windows での最初の確認の後に追加したファイル: `tools/win_scenarios.py`（テストモードでの Windows の自動確認）、
  `cowork-checks.md`（デスクトップを操作するエージェント向けの画面確認手順）。
  quickstart.md「Automated checks on Windows (test mode)」を参照。

## Verification status

タスクをチェックするのは、Linux (WSL) 上の pytest か静的な確認で完了できる場合だけである。
コードを書いても未チェックのタスクは、次のいずれかを待っている。Mac 用のコードは一度も実行していない。

- **Windows manual check passed**（2026-12-05 に利用者が報告）: Windows 専用の T020、T021、T031、T038、T040 を完了にした。
  両 OS 共通の画面とコントローラ、両 OS にまたがるタスクは、Mac の確認が残るため未チェックのままとする。
- **Not verified on a real Mac**: Mac のタスクと、両 OS にまたがるタスクの Mac 側。
- T001 と T065 は、各 OS の clean venv でのライセンス一覧の確認も待っている。
- T069（Linux では一部実施済み: テスト成功、`core/` の import と遅延 import を確認）と T070 は両 OS を待っている。
- 手動確認の追加項目: 150 % 表示で DPI 非対応アプリを撮影する（撮影範囲と赤丸の大きさ）。
