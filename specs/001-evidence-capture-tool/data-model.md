# Data Model: EvidenceMaker

`/speckit-plan` の Phase 1 成果物である。
永続データは、ユーザーのフォルダとファイル、`settings.json`、エラーログだけである（憲章 IV）。
以下のそれ以外はすべて、メインプロセスの `AppController` が持つ実行時の状態である。
ファイル名と PDF レイアウトは [contracts/file-layout.md](contracts/file-layout.md) で、設定ファイルの形式は
[contracts/settings-schema.md](contracts/settings-schema.md) で定める。

## Persistent entities

### Settings (`core/settings.py`; FR-070–FR-075, FR-091)

| フィールド | 型 | 既定値 | 規則 |
| --- | --- | --- | --- |
| `save_dir` | 絶対パス | `<Documents>/EvidenceMaker`（FR-071） | 無ければ保存時に作る。書き込み可能であること（FR-072） |
| `capture_key` | KeyBinding | なし | 保存に必須（FR-072 手順1） |
| `red_circle_key` | KeyBinding または null | null（オフ）（FR-024） | `capture_key` と異なること（FR-022） |
| `images_per_page` | 1、2、3 | 2（FR-041） | |
| `language` | `"en"` または `"ja"` | `"en"`（FR-091） | OS の言語に依らない |
| `current_project` | フォルダ名または null | null | `save_dir` 直下の名前（FR-037, FR-075） |

- 初期設定の完了 ⇔ `settings.json` が存在し読み込める（FR-004, FR-073）。読めないファイルは「未設定」とみなし、
  エラーログに記録する。ファイルは、次に保存が成功して置き換わるまでそのまま残す。
- `os` が実行中の OS と異なる KeyBinding は未登録とみなす。
- 保存手順（FR-072）。順に実行し、最初の失敗で止める。
  1. `capture_key` が設定済みか。未設定なら拒否する（入力エラーであり記録しない）。
  2. `save_dir` と欠けている親を作る（`os.mkdir` で1階層ずつ作り、作った階層を覚えておく）。
  3. 書き込み可否の確認: `.~evidencemaker-write-test` を `"xb"` で作って消す。
  4. `settings.json` を書く（一時ファイル + replace）。
  2〜4 の失敗時は、覚えた階層だけを深い順に `rmdir` で消し、その手順の理由を表示して記録する（FR-092）。
  成功時は、`current_project` が新しい `save_dir` 直下のフォルダでなければ解除する（FR-075）。その後、メニューと
  以後の画面は新しい言語を使う。

### KeyBinding (`core/keyspec.py`; FR-020–FR-024)

| フィールド | 型 | 備考 |
| --- | --- | --- |
| `os` | `"win"` / `"mac"` | |
| `kind` | `"key"` / `"mouse"` | |
| `code` | int | Win: 仮想キーコード、またはマウス 3 = 中、4 = X1、5 = X2。Mac: CGKeyCode、またはマウスボタン番号 2 以上 |
| `label` | 文字列 | 表示専用（例: `F8`、`Mouse side button 1`）。記録しない |

同一性は `(os, kind, code)` で判定する。

### Project (folder; FR-030–FR-033, FR-039, FR-060)

- `save_dir` 直下の任意のディレクトリ。ディスクから読む属性は `name`、`created`（R16）、セッションフォルダである。
- 名前の規則（`core/naming.validate_name`）。該当する理由をすべてまとめて返す（FR-032, FR-009）。
  `empty_or_blank`（U+3000 を含む空白のみ）、`control_char`（U+0000〜U+001F、U+007F）、`forbidden_char`
  （`\ / : * ? " < > |`）、`trailing_space_or_period`、`reserved_name`（`CON PRN AUX NUL COM1〜9 LPT1〜9`。大文字小文字
  を問わず、拡張子の有無も問わない。つまり最初の `.` より前の部分を空白除去して予約名と比べる）。
- 重複検査: 兄弟フォルダと `casefold` で比べる。名前変更では自分自身を除く（FR-032a, FR-033）。
- 新規作成の既定名: 今日の `YYYY-MM-DD`、続いて `_2`、`_3`…（FR-031）。

### SessionFolder (folder; FR-034, FR-035, FR-061–FR-063)

- 案件直下の任意のディレクトリ。属性は `name`、`created`、`png_count`、`pdf_count`、`is_capturing`。
- 開始時にローカルの開始時刻 `HHMMSS` で作り、既存なら `_2`… を付ける（FR-034）。
- `png_count`: 名前が大文字小文字を問わず `.png` で終わるファイル数（FR-032a）。`pdf_count`: 同様に `.pdf` で終わる
  ファイル数。`.~*.pdf.tmp` は決して該当しない（FR-051）。一覧には1なら `✓`、2以上なら `✓N` と表示する（FR-062）。

### CaptureImage (file; FR-014, FR-017, FR-044, FR-047)

- アプリが書く名前は `NNNN_HHMMSS.png`。PDF 用の解析: すべての `*.png`（大文字小文字を問わない）を名前順
  （前提どおり単純な文字列順）に並べる。語幹が `^\d{4}_(\d{2})(\d{2})(\d{2})$` に一致し範囲が妥当なら時刻を
  `HH:MM:SS` とし、そうでなければ空にする。
- pHYs の DPI = `96 × 倍率`（research R6）。保存後に画素を変えることはない。

### ExportedPdf (file; FR-045–FR-048)

- `<セッションフォルダ名>.pdf`、続いて `_2`、`_3`…。衝突判定は大文字小文字を区別しない。上書きはしない。

### ErrorLogEntry (file `errors.log`; FR-092, FR-093)

| フィールド | 内容 |
| --- | --- |
| time | オフセット付き ISO 8601 のローカル時刻 |
| operation | 例: `capture`、`export_pdf`、`save_settings`、`create_folder`、`rename_folder`、`delete_folder`、`write_file`、`load_settings` |
| target | 関係するパス |
| cause | 例外クラスとメッセージ |

記録しないもの: 成功、キーコードとラベル、ウィンドウタイトル、入力の拒否と固有のメッセージを持つ拒否
（FR-021, FR-022, FR-032, FR-033, FR-038, FR-064, FR-068, FR-077、撮影キー未登録）。

## Runtime entities

### AppState (`app.py`)

| フィールド | 型 | 備考 |
| --- | --- | --- |
| `setup_complete` | bool | FR-004 |
| `settings` | Settings | |
| `session` | CaptureSession または null | 永続化しない（FR-037） |
| `open_screen` | `none` / `settings` / `new_project` / `list` | 最大1つ（FR-008） |
| `about_open` | bool | `open_screen` とは独立 |
| `rename_open` | bool | `open_screen == list` の間だけ（FR-008） |
| `export` | `none` / `running` / `summary` | `open_screen == list` の間だけ（FR-051） |
| `permissions` | `{screen_recording, accessibility}` | Mac のみ（FR-076） |

### MenuState (`core/menu_state.py`; FR-002–FR-004, FR-007, FR-008)

AppState から状態行と各項目の有効フラグを返す純関数である。

| 項目 | 有効になる条件 |
| --- | --- |
| 新規作成… | 待機中 ∧ setup_complete ∧ open_screen ∈ {none, new_project} |
| キャプチャー開始 | 待機中 ∧ setup_complete ∧ current_project ≠ null ∧ open_screen ∉ {settings, new_project} ∧ ¬rename_open |
| キャプチャー停止 | 撮影中 |
| 一覧を開く… | setup_complete ∧ open_screen ∈ {none, list} |
| 設定… | 待機中 ∧ open_screen ∈ {none, settings} |
| バージョン情報…、終了 | 常に |

既に開いている画面の項目を選ぶと、その画面を前面に出す。状態行: 待機中 → `Idle · <案件>` または
`Idle · No project`。撮影中 → `Capturing · N shots`（1枚なら `1 shot`）、M > 0 なら ` (M failed)` を付け、2行目に
`<案件> / <セッション>` を出す（日本語表示時は spec の用語表のラベル）。

### CaptureSession (`core/session.py`; FR-013–FR-016, FR-034, FR-035)

| フィールド | 備考 |
| --- | --- |
| `project`, `folder` | 開始時に確定するパス |
| `next_seq` | 1 から。キューの順に割り当て、再利用せず、成功時だけ増やす |
| `shots` | 保存に成功した枚数 |
| `failed` | 失敗した撮影数。停止まで表示する |

開始時の確認順: 案件が存在する（なければ FR-038「案件が見つかりません」）、Mac の権限（なければ FR-077）、
フォルダ作成。キューの各 `Press`: 撮影し、成功なら押下時刻で `next_seq` の PNG を書いて `shots += 1`。失敗なら
`failed += 1`、通知、記録。停止: `shots == 0` かつフォルダが存在すれば `rmdir`（失敗したら FR-093 のメッセージと記録）。
停止を選んだ時点でキューに残っている撮影は先に済ませる（セッション中に押されたものだから）。

### Press (queue item)

`{kind: capture|red, hwnd_or_none, cursor_xy, time}`。フックが作り、ワーカーが消費する。

### Registration (`core/keyspec.py`; FR-021–FR-023)

- `state`（状態）: `waiting(slot, previous)` → `accepted(binding)` | `rejected(reason)`（待機を続ける）| `canceled`（以前を保持）。
- `reason`（理由）: `combination`、`left_right_click`、`enter_alone`、`modifier_alone`、`same_as_other_key`。

### TreeNode (`core/tree.py`; FR-060–FR-063, FR-068)

`{kind: project|session, name, path, created, shots, pdf_count（セッションのみ）, is_current, is_capturing}`。
開いたとき、更新、アプリによる変更のたびにディスクから作り直す。`save_dir` が無ければ空のツリーと
`missing_save_dir = True`。並びは名前の昇順。

### List action availability (FR-064–FR-066, FR-068)

実行時に次の順で判定する。(1) 選択したフォルダが存在する（なければ FR-064 で拒否し、名前変更ダイアログを閉じ、
読み直す）。(2) その瞬間の撮影状態で操作ごとの規則を適用する。

| 操作 | 使えない条件 |
| --- | --- |
| この案件で撮影 | 撮影中 |
| PDF化 | 対象が撮影中のフォルダ（サマリで報告。FR-050） |
| 名前変更 | 対象が撮影中のフォルダまたはその案件 |
| フォルダを開く、更新 | なし |

`rename_open` の間、または `export ≠ none` の間は、一覧の操作はすべて使えない。

### ExportJob (`core/pdf_export.py`; FR-049–FR-051)

| フィールド | 備考 |
| --- | --- |
| `targets` | 開始時に確定するセッションフォルダ（1つ、または案件の全セッションフォルダ） |
| `skipped` | `[(folder, "capturing" | "no_images")]`。開始時に確定 |
| `done`, `failed` | `[(folder, pdf_name)]`、`[(folder, reason)]` |
| `cancel` | 画像ごとに確認するフラグ |

## State transitions

### Application

```text
            初回保存成功
[NotSetUp] ─────────────► [Idle] ──開始（確認OK）──► [Capturing]
    │ （メニュー制限、        ▲                            │
    │   FR-004）              └────────停止───────────────┘
    └─終了─► exit            待機中の終了: PDF 出力をキャンセル → exit
                             撮影中の終了: 停止 → PDF 出力をキャンセル → exit（確認なし、FR-005）
```

### Export

```text
[None] ─PDF化─► [Running] ─完了/キャンセル─► [Summary] ─閉じる─► [None]
                    │
                    └─終了─► 一時ファイル削除、サマリなし、アプリ終了（FR-051）
```
