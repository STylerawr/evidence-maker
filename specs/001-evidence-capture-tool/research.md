# Research: EvidenceMaker

`/speckit-plan` の Phase 0 成果物である。
各項目に決定、理由、検討した代替案を記す。
2026-12-01 にユーザーが3点を決定した。macOS 14 以上（R5）、Windows は PrintWindow（R4）、venv 配布（R18）である。
NEEDS CLARIFICATION は残っていない。

## R1. Windows input interception

- **Decision**: `WH_KEYBOARD_LL` と `WH_MOUSE_LL` を、専用スレッドに自前のメッセージループを回して設置する。
  コールバックは共有のロックなしスナップショット `{mode, capture_key, red_key, own_pids}` を読み、O(1) で判定する。
  1. モードが `off`、または登録キー／ボタン以外なら `CallNextHookEx` を呼ぶ。
  2. 前面ウィンドウの PID（`GetForegroundWindow` + `GetWindowThreadProcessId`）が `own_pids` に含まれるなら素通しする（FR-019）。
  3. それ以外は抑止する（1 を返す）。押下時だけ、そのキーが押下中でなければ押下中にし、
     `Press(kind, hwnd=GetForegroundWindow(), cursor=pt, t=now)` をキューに積む。離しは押下中を解除し、これも抑止する
     （FR-011, FR-013）。
  離しを抑止するのは、その押下を抑止した場合に限る（キーごとに記録）。押下と離しの間にモードが変わっても、
  離しだけが漏れたりキーが押しっぱなしになったりしない。
  マウスのサイドボタンは `WM_XBUTTONDOWN/UP` で、`HIWORD(mouseData)` が XBUTTON1/2 である。中ボタンは
  `WM_MBUTTONDOWN/UP`。注入されたキー（`LLKHF_INJECTED`）と、注入された左右クリックは無視する。
  注入された中ボタンとサイドボタンは受け付ける。マウスのユーティリティがこれらのボタンを注入入力として送り直すためである。
  テストモード（`EVIDENCEMAKER_TEST_MODE=1`、自動確認専用）では、すべての注入入力を受け付ける。
- **Rationale**: 憲章はフック内での処理を禁じている。Windows は `LowLevelHooksTimeout` を超えた低レベルフックを外すため、
  コールバックは I/O もロックもしない。押下の瞬間の前面 HWND とカーソル位置を積むことで、ワーカーが後で動いても
  FR-010 と FR-017 を満たす。
- **Alternatives**: `RegisterHotKey`（マウスボタン不可、離しを抑止できない。不採用）。Raw Input（抑止できない。不採用）。
  pynput（LGPL。禁止）。

## R2. Mac input interception

- **Decision**: `KeyDown/KeyUp/FlagsChanged/OtherMouseDown/OtherMouseUp` を対象に
  `CGEventTapCreate(kCGSessionEventTap, kCGHeadInsertEventTap, kCGEventTapOptionDefault, mask)` を作り、
  専用スレッドの `CFRunLoop` で回す。コールバックは R1 と同じ3規則を適用し、`None` を返して抑止する。
  キーリピートは押下中の記録に加え `kCGKeyboardEventAutorepeat` でも判定する。
  `kCGEventTapDisabledByTimeout` / `ByUserInput` を受けたらタップを再有効化する。
  前面 PID はメインスレッドで `NSWorkspaceDidActivateApplicationNotification` から更新してキャッシュし、
  コールバックは整数を読むだけにする。`own_pids` には UI 子プロセスを含める。
- **Rationale**: 抑止には変更可能モードが要る（憲章の表）。タップ内で NSWorkspace を読むとタイムアウトの恐れがある。
- **Alternatives**: `NSEvent.addGlobalMonitorForEvents`（抑止できない。不採用）。

## R3. Key registration (FR-020–FR-024)

- **Decision**: 登録も同じフックを `register` モードで使う（設定画面がキー待ちの間だけ設定する。設定画面は撮影中に
  開けないため、撮影モードとは重ならない。FR-073）。フックは生イベントを純粋な状態機械
  `core/keyspec.Registration` に渡し、次のように判定する。
  - Esc の押下 → キャンセルし、以前のキーを保つ（FR-023）。
  - 左右ボタンの押下 → 「左右クリック」で拒否する（ダイアログを操作できるよう、クリック自体は素通しする）。
  - Enter の押下 → 「Enter 単体」で拒否する。
  - 修飾キーを押したまま、修飾キー以外のキーや中／サイドボタンを押す → 「組み合わせ」で拒否する。
  - 修飾キーなしで、修飾キー以外のキーや中／サイドボタンを押す → 押下時に受理する。
  - 修飾キー（Shift、Ctrl、Alt/Option、Windows/Command、Fn。左右とも）を押して、他のキーを挟まずに離す →
    離した時に「修飾キー単体」で拒否する（FR-021。2026-12-01 に明確化）。離すまで判定を待つのは、Ctrl+F9 を
    「修飾キー単体」ではなく「組み合わせ」として報告するためである。
  - もう一方の枠と同じキー → 拒否する（FR-022）。
  受理・拒否したキーは抑止し、ダイアログに作用させない。キー待ちは「登録…」ボタンを離した時点から始めるため、
  そのクリック自体は入力に取られない。
  `KeyBinding` は `{os, kind: key|mouse, code, label}` である。`label` は `GetKeyNameTextW`（Win）または
  キーコード表（Mac）から作り、表示にだけ使う。
- **Rationale**: Mac の Tk はサイドボタンを確実に受け取れず、フォーカスがない間のキーも見えない。フックを使えば経路が
  一本になり、撮影時と同じコードで照合できる。
- **Alternatives**: Tk のキーバインド（サイドボタン欠落、コードが異なる。不採用）。

## R4. Windows window capture (user decision: PrintWindow)

- **Decision**: ワーカーで、積まれた HWND を検証する（`IsWindow`、表示中、最小化でない、シェルウィンドウでない。
  クラス `Progman`、`WorkerW`、`Shell_TrayWnd`、`Shell_SecondaryTrayWnd` は失敗「アクティブウィンドウなし」）。
  ルートオーナー（`GetAncestor(GA_ROOT)`）を使う。影なしの矩形は `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)`、
  全体の矩形は `GetWindowRect` で得る。全体矩形の DIB に `PrintWindow(hwnd, hdc, PW_RENDERFULLCONTENT)` で描画し、
  拡張枠で切り抜く。プロセスは Per-Monitor DPI Aware v2（`SetProcessDpiAwarenessContext`）とし、矩形はすべて物理
  ピクセルで扱う。真っ黒な結果は失敗とみなす。
- **Rationale**: PrintWindow は対象ウィンドウだけを描くため、カーソル、重なったウィンドウ、通知、他ディスプレイは写らない
  （FR-010）。複数ディスプレイにまたがるウィンドウも1枚で取れる。新たな依存は不要である。
- **Alternatives**: Windows.Graphics.Capture（winrt パッケージと憲章改訂が必要。ユーザーが不採用とした）。画面 DC からの
  `BitBlt`（重なったウィンドウやトーストが写る。不採用）。

## R5. Mac window capture (user decision: macOS 14+)

- **Decision**: ワーカーで、キャッシュした前面 PID を取る。その最前面の通常ウィンドウを
  `CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly | ExcludeDesktopElements)`（前から後ろの順、
  `kCGWindowLayer == 0`）で探す。`SCShareableContent`（撮影ごとに取得。SC-001 に十分速い）から `windowID` が一致する
  `SCWindow` を探す。`SCContentFilter(desktopIndependentWindow:)` を作り、`SCStreamConfiguration` に
  `showsCursor = False`、`ignoreShadowsSingleWindow = True`、幅と高さ = フレーム × `filter.pointPixelScale` を設定する。
  `SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_` を呼び、`threading.Event` で
  1 秒を上限に待つ。`CGImage` は `CGImageDestination` で PNG バイト列にし、Pillow に渡す（赤丸か pHYs の書き込みが
  必要な場合だけ。それ以外は ImageIO が DPI 属性付きで直接 PNG を書く）。
- **Rationale**: SCScreenshotManager は macOS 14 からの単発撮影 API である。ウィンドウ単体のフィルタは影、カーソル、
  通知を除外する。
- **Alternatives**: SCStream から1フレーム取得（12.3〜13 向け。コードが増える。不要）。`CGWindowListCreateImage`
  （14 で非推奨、15 で削除。不採用）。

## R6. Display scale and apparent size (FR-043, SC-007)

- **Decision**: 撮影時に倍率 `s`（Win: `GetDpiForWindow(hwnd) / 96`、Mac: `pointPixelScale`）を、PNG の pHYs に両軸
  `96 × s` DPI として記録する。PDF はこれを読み（pHYs がなければ `s = 1`）、見かけのサイズ = 画素数 ÷ s とする。
  Mac のポイントと Windows の 100% 時の論理ピクセルを同じ見かけの単位として扱う。
- **Rationale**: 倍率の唯一の記録をファイル自体の中に置ける（憲章 IV）。移動・コピーにも耐え、他ツールの PNG は `s = 1` で扱える。
- **Alternatives**: サイドカー JSON（インデックスにあたり禁止）。画素数からの推定（不可能）。

## R7. Red circle (FR-017)

- **Decision**: カーソル位置は積まれた押下から取る（Win: フックの物理ピクセル、Mac: `CGEventGetLocation` のグローバル
  ポイント）。画像座標に変換する（Win: 拡張枠の原点を引く。Mac: ウィンドウ境界の原点を引いて × s）。画像外なら
  赤丸なし。それ以外は Pillow の `ImageDraw.ellipse` で描く。色は赤 `(255, 0, 0)`、外径 `round(50 × s)`、太さ
  `max(1, round(3 × s))`、中心はその点とする。4倍で描いて縮小し縁を滑らかにし、赤丸の外接矩形の範囲だけ合成する。
- **Rationale**: s 倍することで、100%、150%、Retina で画面上の大きさがそろう（US5 AS3）。
- **Alternatives**: スーパーサンプリングなしで 1 倍描画（150% でギザギザになる。不採用）。

## R8. Failure notification (FR-016)

- **Decision**: Windows はトレイアイコンに `Shell_NotifyIcon(NIM_MODIFY, NIF_INFO)` を `NIIF_WARNING | NIIF_NOSOUND` で
  出す（Windows 10/11 ではトーストとして表示され、フォーカスを奪わない）。Mac は
  `osascript -e 'display notification … with title …'` を `subprocess.Popen` で非同期に起動する（sound 指定なし）。
  通知自体の失敗は無視する。確実な経路は状態行の失敗数（FR-003）である。
- **Rationale**: どちらもフォーカスを奪わず、撮影対象のウィンドウの外にある。撮影はウィンドウ1枚だけを取るため、
  次の撮影に写らない。`rumps.notification` はバンドル識別子を要し、venv から動く Python にはそれがない。
- **Alternatives**: `UNUserNotificationCenter`（署名付きバンドルが必要。不採用）。Tk のポップアップ（フォーカスを奪う。禁止）。

## R9. Process and thread model

- **Decision**:
  - Windows は1プロセス。メインスレッド = Tk（`ui/host.py`）、スレッド T = トレイウィンドウとメニュー
    （`TrackPopupMenu`）、スレッド H = フック、スレッド W = 撮影ワーカー（1本、先入れ先出し）。`AppController` は
    Tk スレッドに置き、他スレッドは `queue.Queue` 経由でイベントを送る。キューは `after(20)` で取り出す。UI は
    `InProcessTransport` を通じ、ui-ipc のメッセージでコントローラと話す。
  - Mac は2プロセス。メインプロセス = rumps のメインスレッド + イベントタップのスレッド + 撮影ワーカー +
    `AppController`（rumps の `Timer` でキューを処理）。UI 子プロセス（`python -m evidencemaker.ui`）は最初に
    画面が必要になったとき起動し、画面が開いている間は生かしておく。stdin/stdout の JSON lines で通信する
    （contracts/ui-ipc）。バージョン情報も UI 画面である。
  - 設定、エラーログ、セッションフォルダ、PNG、名前変更、新規案件を書くのはメインプロセスだけである。UI プロセスが
    書くのは PDF だけである（出力は専用ワーカースレッドで動かし、一覧の応答性を保つ）。
- **Rationale**: 憲章は Mac で別プロセスを求める。Windows でも同じメッセージ契約を使えば、UI 実装は一つで済む（FR-090）。
  撮影を1本のワーカーで直列化すると押下順が保たれる（FR-014, SC-002）。
- **Alternatives**: Windows も別プロセスにする（必要がなく、可動部が増える）。

## R10. PDF generation (FR-040–FR-051)

- **Decision**: ReportLab の `canvas.Canvas` を遅延 import で使う。寸法は `core/pdf_layout.py`
  （[file-layout.md](contracts/file-layout.md)）が決める。基準倍率は、見かけ 1920 × 1080 の画像がちょうど
  FR-041 の幅（267 / 189 / 190 mm）になる値とする。大きな画像は枠に収まるよう縮小し、小さな画像は拡大せず中央に置く。
  各 PNG は Pillow で RGB の JPEG（`quality=90, subsampling=0`。4:4:4 で色付きの UI 文字が鮮明に残り SC-006 に効く）
  に変換して `BytesIO` に入れる。ReportLab は JPEG のバイト列を再エンコードせず DCTDecode として埋め込む。
  しおりは `bookmarkPage` + `addOutlineEntry("Step N  HH:MM:SS", key, level=0)`、`showOutline()` で作る。
  フォントはシステムの TrueType フォントをサブセット埋め込みする。Windows は `meiryo.ttc` → `YuGothM.ttc` →
  `msgothic.ttc`（`subfontIndex=0`）、Mac は `/System/Library/Fonts/Supplemental/Arial Unicode.ttf` である。
  どれも読めなければ CID フォント `HeiseiKakuGo-W5` に切り替える。
  セッションフォルダ内の `.~<name>.<random>.pdf.tmp` に書き、上書きせずに（R11）`<name>.pdf`、`<name>_2.pdf`… として
  公開する。キャンセル、失敗、終了の場合は一時ファイルを削除する。フォルダ内に残った古い `.~*.pdf.tmp` は、
  そのフォルダを出力するときに削除する（FR-006 で単一インスタンスが保証されるため、クラッシュの残骸でしかない）。
  キャンセルは画像ごとに確認する。
- **Rationale**: ReportLab は BSD でしおりに対応する。サブセット埋め込みにより、日本語の案件名がどのビューアでも表示できる。
  一時ファイル名は `.pdf` で終わらないため、クラッシュの残骸は数えられず、名前も占有しない（FR-051）。
- **Alternatives**: img2pdf / fpdf2 / PyMuPDF（禁止ライセンス）。CID フォントのみ（一部の Windows の Acrobat でフォント
  パックを求められる。予備として残す）。

## R11. Non-destructive file operations (FR-036, FR-093)

- **Decision**（ロジックは `core/fsops.py`。OS 固有の2つの基本操作は
  [contracts/platform-layer.md](contracts/platform-layer.md) の `FileOps` とし、引数で渡す。これで `core/` は OS API を
  呼ばない。憲章 II）:
  - 重複検査: `listdir(parent)` して `casefold()` で比較する（大文字小文字を区別するボリュームでも同じ挙動。FR-032a）。
  - 新規フォルダ: 検査後に `os.mkdir`（既存なら失敗）。`FileExistsError` なら次の番号を試す。
  - PNG: `open(path, "xb")`。衝突したら次の連番を取る（通常は起きない）。
  - PDF の公開: `FileOps.publish_noreplace(tmp, final)`（Windows は `os.rename` で、final が既存なら失敗。Mac は
    `os.link(tmp, final)` してから tmp を削除し、ボリュームがハードリンク非対応なら ctypes 経由の
    `renamex_np(RENAME_EXCL)` に切り替える）。`FileExistsError` なら次の番号を試す。
  - フォルダ名変更: `FileOps.rename_noreplace`（Windows は `os.rename`、Mac は `renamex_np(RENAME_EXCL)`）。大文字小文字
    だけの変更は一意の一時名を経由する2段階で行い、2段目が失敗したら1段目を戻す。この手順は `core/fsops.py` が受け持つ。
  - 停止時の空セッションフォルダ: `os.rmdir` だけを使う（再帰削除はしない）。既に無ければ何もしない。
  - 設定ファイル: `settings.json.tmp` に書いてから `os.replace`（アプリ専有のファイルで、ユーザーデータではない）。
- **Rationale**: 各操作は、完全に起きるか起きないかの OS 呼び出し1回であり、中途半端な状態が残らない。
- **Alternatives**: `shutil.move`（コピーや上書きをしうる。不採用）。

## R12. Error log and unexpected failures (FR-092, FR-093)

- **Decision**: `logging.handlers.RotatingFileHandler(errors.log, maxBytes=1_000_000, backupCount=1, encoding="utf-8")` を
  メインプロセスが持つ。UI 子プロセスは `log_error` メッセージを送る。各エントリはオフセット付き ISO 8601 の
  ローカル時刻、操作、パス、例外クラスとメッセージを持つ。キーコード、キーのラベル、ウィンドウタイトルは記録しない。
  ハンドラ自体の失敗は握りつぶす（`logging.raiseExceptions = False`）。
- **Rationale**: 標準ライブラリで、サイズに上限があり、古いものから消える。
- **Alternatives**: 自前のリングファイル（同じ結果にコードが増える）。

## R13. Display language (FR-091)

- **Decision**: `core/i18n.py` にメッセージ ID をキーとする2つの辞書 `{"en": {...}, "ja": {...}}` を置く。両者のキーと
  `{placeholder}` が一致することをテストする。メニューは開くたびに文字列を読み直し、画面は生成時に読む。
  PDF の文字列とフォルダ名は i18n を通さない。
- **Rationale**: 文字列は数百程度であり、gettext はコンパイル工程を増やす。
- **Alternatives**: gettext の `.po/.mo`（ビルド工程が要る）。

## R14. About and licenses (FR-080–FR-082)

- **Decision**: リポジトリ直下の `THIRD_PARTY_LICENSES.md` に、パッケージごとに `## <name> <version>` の節を置き、著作権者、
  ライセンス名、全文を書く。EvidenceMaker 自身の MIT ライセンスを先頭にする（FR-081）。バージョン情報は開くときにこのファイルを
  解析する（見出し → 一覧、本文 → テキスト欄）。よって画面とファイルが食い違わない。`pyproject.toml` の実行時依存
  すべてに節があることをユニットテストで確認する。
- **Rationale**: ファイルとダイアログの情報源を一つにする（憲章 I）。

## R15. Single instance (FR-006)

- **Decision**: Windows は `CreateMutexW("Local\\EvidenceMaker.<ユーザー SID>")`。`ERROR_ALREADY_EXISTS` なら何も
  表示せず終了コード 0 で終わる。Mac は設定フォルダの `instance.lock` に `fcntl.flock(LOCK_EX | LOCK_NB)` をかけ、
  失敗したら終了コード 0 で終わる。UI 子プロセスはロックを取らない。
- **Rationale**: ユーザー単位であり、クラッシュ時にも自動で解放される。

## R16. Folder creation time (FR-045, FR-061)

- **Decision**: `st_birthtime` があれば使い（Mac、および Python 3.12 以降の Windows）、なければ `st_ctime`
  （Windows では作成日時）を使う。ローカル時刻に変換する。`core/fsops.folder_created` として1か所にだけ実装する。
  `os.stat` を読むだけで OS API も `sys.platform` の分岐も使わないので、プラットフォーム層には置かない。
- **Rationale**: 仕様の定義に一致し、日付を保存する必要がない。

## R17. Mac permissions (FR-076, FR-077)

- **Decision**: 画面収録は `CGPreflightScreenCaptureAccess()`、アクセシビリティは `AXIsProcessTrusted()` で調べる。
  設定画面は開くたびに、タップと撮影を持つメインプロセスに状態を問い合わせる。「システム設定を開く」は
  `x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture` または
  `…?Privacy_Accessibility` を開く。キャプチャー開始は両方を確認し、足りなければ FR-077 のメッセージで拒否する。
  venv から起動した場合、macOS は起動元のターミナルアプリ（または Python 実行ファイル）に権限を与える。
  これを README で説明する。
- **Rationale**: preflight 系の呼び出しはダイアログを出さないため、予期しない表示が起きない。

## R18. Distribution (user decision: venv)

- **Decision**: `pyproject.toml` で環境マーカー（`pywin32; sys_platform == "win32"`、`pyobjc-…; sys_platform == "darwin"`、
  `rumps; sys_platform == "darwin"`）を使う。利用者は `python -m venv .venv`、`pip install .`、
  `python -m evidencemaker` を実行する。Windows ではコンソールを出さないよう `pythonw` も使える。README に
  ショートカットの例を載せる。
- **Rationale**: ビルドツールがないため、例外条項付き GPL のツール（PyInstaller）も署名の問題も生じない。
- **Alternatives**: PyInstaller（例外条項付き GPL。ライセンス上のリスク）。py2app（ユーザーが不採用とした）。
