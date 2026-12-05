"""en / ja UI strings. Folder names and PDF text never go through this module (FR-091)."""

_PAIRS = {
    # glossary
    "app.name": ("EvidenceMaker", "EvidenceMaker"),
    "label.project": ("Project", "案件"),
    "label.session_folder": ("Session folder", "開始〜停止フォルダ"),
    "label.current_project": ("Current project", "現在の案件"),
    "label.save_dir": ("Default save location", "デフォルト保存先"),
    "label.capture_key": ("Capture key", "撮影キー"),
    "label.red_key": ("Red-circle capture key", "赤丸付き撮影キー"),
    "label.images_per_page": ("Images per PDF page", "PDF：1ページの枚数"),
    "label.language": ("Display language", "表示言語"),
    "label.unregistered": ("Unregistered (off)", "未登録（オフ）"),
    "label.not_registered": ("Not registered", "未登録"),
    # menu
    "menu.new_project": ("New Project…", "新規作成…"),
    "menu.start_capture": ("Start Capture", "キャプチャー開始"),
    "menu.stop_capture": ("Stop Capture", "キャプチャー停止"),
    "menu.open_list": ("Open List…", "一覧を開く…"),
    "menu.settings": ("Settings…", "設定…"),
    "menu.about": ("About…", "バージョン情報…"),
    "menu.quit": ("Quit", "終了"),
    # status line
    "status.idle": ("Idle", "待機中"),
    "status.capturing": ("Capturing", "撮影中"),
    "status.no_project": ("No project", "案件なし"),
    "status.idle_line": ("Idle · {project}", "待機中 · {project}"),
    "status.capturing_one": ("Capturing · 1 shot", "撮影中・1枚"),
    "status.capturing_many": ("Capturing · {shots} shots", "撮影中・{shots}枚"),
    "status.failed_suffix": (" ({failed} failed)", "（失敗{failed}）"),
    "status.session_line": ("{project} / {session}", "{project} / {session}"),
    # screens and buttons
    "screen.settings": ("Settings", "設定"),
    "screen.initial_setup": ("Initial setup", "初期設定"),
    "screen.new_project": ("New Project", "新規作成"),
    "screen.list": ("List", "一覧"),
    "screen.about": ("About", "バージョン情報"),
    "screen.rename": ("Rename", "名前変更"),
    "button.ok": ("OK", "OK"),
    "button.cancel": ("Cancel", "キャンセル"),
    "button.save": ("Save", "保存"),
    "button.close": ("Close", "閉じる"),
    "button.browse": ("Browse…", "参照…"),
    "button.register": ("Register…", "登録…"),
    "button.clear": ("Clear", "解除"),
    "button.open_system_settings": ("Open System Settings", "システム設定を開く"),
    "field.folder_name": ("Folder name", "フォルダ名"),
    "settings.waiting_key": ("Press a key or mouse button (Esc cancels)", "キーかボタンを押す（Escで中止）"),
    "settings.permissions": ("Permissions", "権限"),
    "settings.initial_note": (
        "This screen opens at every launch until the settings are saved. Until then, New Project…, Start Capture "
        "and Open List… are unavailable.",
        "設定を保存するまで、起動のたびにこの画面が開く。それまで新規作成、キャプチャー開始、一覧は使えない。"),
    "settings.key_note": (
        "Press Register…, then the key or mouse button. The red-circle key draws a circle at the cursor. "
        "Combinations, left and right click, Enter alone and modifier keys alone cannot be registered; "
        "Esc cancels.",
        "「登録…」を押してから、キーかボタンを押す。赤丸付きはカーソル位置に赤丸を描く。"
        "組み合わせ、左右クリック、単体のEnterと修飾キーは登録できない。Escで中止する。"),
    "settings.images_1": ("1 (A4 landscape)", "1枚（A4横）"),
    "settings.images_2": ("2 (A4 portrait)", "2枚（A4縦）"),
    "settings.images_3": ("3 (A3 portrait)", "3枚（A3縦）"),
    "permission.screen_recording": ("Screen Recording", "画面収録"),
    "permission.accessibility": ("Accessibility", "アクセシビリティ"),
    "permission.not_permitted": ("Not permitted", "未許可"),
    "permission.permitted": ("✓ Permitted", "✓ 許可済み"),
    # list screen
    "list.capture_into": ("Capture into this project", "この案件で撮影"),
    "list.export_pdf": ("Export PDF", "PDF化"),
    "list.rename": ("Rename", "名前変更"),
    "list.open_folder": ("Open Folder", "フォルダを開く"),
    "list.refresh": ("Refresh", "更新"),
    "list.column_name": ("Name", "名前"),
    "list.column_date": ("Date", "日時"),
    "list.column_shots": ("Shots", "枚数"),
    "list.column_pdf": ("PDF", "PDF"),
    "list.mark_current": ("Current project", "現在の案件"),
    "list.mark_capturing": ("Capturing", "撮影中"),
    "list.missing_save_dir": ("The save location folder is missing: {path}", "保存先フォルダがありません: {path}"),
    # export
    "export.progress": ("Exporting {done} / {total}: {folder}", "PDF化中 {done} / {total}: {folder}"),
    "export.summary": ("Exported: {exported}   Skipped: {skipped}   Failed: {failed}",
                       "出力: {exported}   スキップ: {skipped}   失敗: {failed}"),
    "export.canceled": ("Canceled", "中止した"),
    "export.exported_line": ("{folder}: {pdf}", "{folder}: {pdf}"),
    "export.skipped_line": ("{folder}: skipped ({reason})", "{folder}: スキップ（{reason}）"),
    "export.failed_line": ("{folder}: failed ({reason})", "{folder}: 失敗（{reason}）"),
    "export.skip_capturing": ("being captured", "撮影中"),
    "export.skip_no_images": ("no images", "画像がない"),
    # about
    "about.version": ("Version {version}", "バージョン {version}"),
    "about.licenses": ("Open source licenses", "OSSライセンス"),
    "about.column_version": ("Version", "バージョン"),
    "about.column_license": ("License", "ライセンス"),
    "about.column_copyright": ("Copyright", "著作権者"),
    "about.missing": ("THIRD_PARTY_LICENSES.md was not found", "THIRD_PARTY_LICENSES.md が見つからない"),
    # reasons (input rejections)
    "reason.empty_or_blank": ("The name is empty or blank", "名前が空か、空白だけである"),
    "reason.control_char": ("The name contains a control character", "名前に制御文字が含まれる"),
    "reason.forbidden_char": ('The name contains one of \\ / : * ? " < > |',
                              '名前に \\ / : * ? " < > | のいずれかが含まれる'),
    "reason.trailing_space_or_period": ("The name ends with a space or a period", "名前の末尾が空白かピリオドである"),
    "reason.reserved_name": ("The name is reserved by Windows", "Windowsの予約名である"),
    "reason.duplicate": ("A folder with the same name already exists", "同じ名前のフォルダがあります"),
    "reason.combination": ("Key combinations cannot be registered", "キーの組み合わせは登録できない"),
    "reason.left_right_click": ("Left and right click cannot be registered", "左クリックと右クリックは登録できない"),
    "reason.enter_alone": ("Enter alone cannot be registered", "Enter単体は登録できない"),
    "reason.modifier_alone": ("A modifier key alone cannot be registered", "修飾キー単体は登録できない"),
    "reason.same_as_other_key": ("This is already registered as the other key", "もう一方のキーと同じである"),
    # errors and refusals
    "error.no_capture_key": ("Register a capture key", "撮影キーを登録すること"),
    "error.cannot_create_save_dir": ("The save location cannot be created: {reason}", "保存先を作成できない: {reason}"),
    "error.save_dir_not_writable": ("The save location is not writable: {reason}", "保存先に書き込めない: {reason}"),
    "error.cannot_write_settings": ("The settings cannot be written: {reason}", "設定を書き込めない: {reason}"),
    "error.project_not_found": (
        "Project not found\nChoose a project in the list, or create one with New Project….",
        "案件が見つかりません\n一覧で案件を選ぶか、「新規作成…」で作成すること。"),
    "error.project_not_found_title": ("Project not found", "案件が見つかりません"),
    "error.permission_missing": (
        "Missing permission: {permissions}\nOpen Settings… to grant it (close the list first if it is open).",
        "権限がない: {permissions}\n「設定…」を開いて許可すること（一覧を開いている場合は先に閉じる）。"),
    "error.folder_not_found": ("The folder was not found", "フォルダが見つからない"),
    "error.operation_failed": ("{operation} failed: {reason}", "{operation}に失敗した: {reason}"),
    "error.not_implemented": ("Not available", "利用できない"),
    "error.unavailable_capturing": ("Unavailable while capturing", "撮影中は実行できない"),
    "error.unavailable_capturing_folder": ("Unavailable for the folder being captured", "撮影中のフォルダには実行できない"),
    "error.unavailable_capturing_project": ("Unavailable for the project being captured", "撮影中の案件には実行できない"),
    "error.unavailable_busy": ("Unavailable until the current operation is closed", "実行中の操作を閉じるまで実行できない"),
    "op.create_folder": ("Creating the folder", "フォルダの作成"),
    "op.rename_folder": ("Renaming the folder", "フォルダの名前変更"),
    "op.delete_folder": ("Deleting the folder", "フォルダの削除"),
    "op.write_file": ("Writing the file", "ファイルの書き込み"),
    "op.open_folder": ("Opening the folder", "フォルダを開く操作"),
    "notify.capture_failed_title": ("EvidenceMaker: capture failed", "EvidenceMaker: 撮影に失敗した"),
    "notify.no_active_window": ("There is no window to capture", "撮影できるウィンドウがない"),
    "notify.capture_failed": ("The screenshot was not saved", "画像は保存されていない"),
}

TABLES = {
    "en": {key: pair[0] for key, pair in _PAIRS.items()},
    "ja": {key: pair[1] for key, pair in _PAIRS.items()},
}


def t(lang: str, key: str, **fields) -> str:
    table = TABLES.get(lang, TABLES["en"])
    text = table.get(key, key)
    return text.format(**fields) if fields else text


def resolve(lang: str, message) -> str:
    """Resolve a message id, or ``{"key": ..., "fields": {...}}``, from a ui-ipc message."""
    if isinstance(message, str):
        return t(lang, message)
    fields = dict(message.get("fields") or {})
    if "operation" in fields:
        fields["operation"] = t(lang, f"op.{fields['operation']}")
    if "permissions" in fields:
        fields["permissions"] = ", ".join(t(lang, f"permission.{name}") for name in fields["permissions"])
    return t(lang, message["key"], **fields)
