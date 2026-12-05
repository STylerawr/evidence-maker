# Contract: UI ⇄ AppController Messages

tkinter の画面はすべて、これらのメッセージだけで `AppController` と話す。Mac では UTF-8 の JSON lines として、
UI 子プロセスの stdin（コントローラ → UI）と stdout（UI → コントローラ）を流れる。stderr はクラッシュ用に空けておく。
Windows では同じ辞書を、直列化せずに `InProcessTransport` で渡す。理由は research R9 にある。

メッセージはすべて `"type"` を持つオブジェクトである。UI からの要求は `"id"`（整数）を持ち、コントローラは
`{"type": "result", "id": …, "ok": bool, "errors": [reason, …], …}` で答える。`errors` には該当する理由をすべて入れる
（FR-009）。理由は `core/i18n.py` で解決するメッセージ ID である。

## Controller → UI

| type | フィールド | 意味 |
| --- | --- | --- |
| `open_screen` | `screen`: `settings` / `initial_setup` / `new_project` / `list` / `about` | 開くか前面に出す（FR-008） |
| `close_screen` | `screen` | 閉じる（例: 終了時） |
| `state` | `capturing: {project, folder} \| null`, `current_project`, `setup_complete`, `language`, `images_per_page`, `save_dir`, `capture_key`, `red_circle_key` | 変化のたびに配信。一覧はマークを評価し直す |
| `fs_changed` | `paths: [str]` | `save_dir` 配下でのアプリによる変更。一覧は読み直す（FR-068） |
| `register_event` | `slot`, `outcome`: `accepted` / `rejected` / `canceled`, `binding?`, `reason?` | キー登録の結果 |
| `permissions` | `screen_recording`, `accessibility` | `get_permissions` への応答（Mac） |
| `show_message` | `key`, `fields` | UI の要求への応答ではなく、コントローラ自身が出すメッセージを表示する（下記） |
| `quit` | — | PDF 出力をキャンセル（一時ファイル削除、サマリなし）し、すべて閉じて終了 |
| `result` | 上記参照 | 要求への応答 |

## UI → Controller

| type | フィールド | コントローラの処理 |
| --- | --- | --- |
| `screen_opened` / `screen_closed` | `screen` | メニュー状態のため AppState を更新（FR-007, FR-008） |
| `rename_dialog` | `open: bool` | FR-007, FR-008 |
| `export_state` | `state`: `running` / `summary` / `none` | FR-051（その間は一覧を閉じられない） |
| `start_registration` / `cancel_registration` | `slot`: `capture` / `red`。start は `previous`, `other` も送る（ダイアログの未保存の割り当てか null、FR-022） | フックを `register` モード / `off` に戻す |
| `get_permissions`, `open_permission_settings` | `which?` | FR-076 |
| `save_settings` | `settings`（settings-schema のフィールド） | FR-072 の手順。`ok` なら画面を閉じる（FR-009） |
| `create_project` | `name` | 検証（FR-032, FR-033）、作成（FR-030）、現在の案件に設定（FR-039） |
| `suggest_project_name` | — | 結果の `name`（FR-031） |
| `set_current_project` | `path` | FR-064 の存在確認、FR-065 |
| `rename` | `path`, `new_name` | FR-064 → 名前が同じなら閉じる（FR-009）→ FR-066 → FR-032/032a/033 → 名前変更 → FR-067 |
| `check_export` | `path` | PDF 出力開始前の FR-064 の存在確認。FR-049/050 のため撮影中フォルダも返す |
| `open_folder` | `path` | FR-064 の確認後、エクスプローラー／Finder で開く |
| `pdf_written` | `path` | `fs_changed` を配信（FR-068） |
| `log_error` | `operation`, `target`, `cause` | エラーログに追記（FR-092） |

UI 子プロセスは、設定、ログ、フォルダ、PNG を書かない。書くのは PDF ファイルだけである（R9）。固有のメッセージを持つ
拒否（FR-038, FR-064, FR-068, FR-077）は `ok: false` の `result` であり、記録しない。

## Messages raised by the controller (`show_message`)

トレイやメニューバーで選んだ操作から出るメッセージには、`result` を待つ UI の要求がない。対象は次のとおりである:
キャプチャー開始の FR-038 と FR-077 の拒否、コントローラ自身のフォルダ操作（開始時の開始〜停止フォルダの作成、停止時の
削除）の FR-093 の失敗。コントローラは `show_message {key, fields}` を送る。`key` と `fields` は、その時点の表示言語で
`core/i18n.py` が解決する。

- UI ホストは、OK ボタンを持つ小さな非モーダルのメッセージウィンドウに表示し、前面に出す。
- これは画面ではない。FR-008 の数に入らず、`open_screen` もメニューの状態も変えない。FR-038 と FR-077 の
  「画面を自動で開く」にも当たらない。
- これは自アプリのウィンドウである。前面にある間、撮影キーは素通しする（FR-019）。
- 同時に複数開いてよい。それぞれ単独で閉じる。
- メインプロセスは自分でウィンドウを開かない（Mac では tkinter を使えない）。メッセージはすべて UI ホストを通す。

## Lifecycle (Mac)

- メインプロセスは、子が動いていないときの最初の `open_screen` か `show_message` で
  `python -m evidencemaker.ui --ipc` を起動し、まず現在の `state` を送る。子の PID は `InputHook.set_own_pids` に渡す
  （FR-019）。
- 子は最後のウィンドウ（画面、About、メッセージウィンドウ）が閉じたら終了し、メインプロセスはその PID を外す。子が想定外に終了した場合、メインプロセスは
  それを記録し、`open_screen` / `rename_open` / `export` を none に戻してメニューを有効に戻す。
- 終了時、メインプロセスは `quit` を送り、子の終了を最大 5 秒待ってから終了する。
