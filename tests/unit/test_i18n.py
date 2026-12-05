import string

import pytest

from evidencemaker.core import i18n

GLOSSARY = [
    ("New Project…", "新規作成…"), ("Start Capture", "キャプチャー開始"), ("Stop Capture", "キャプチャー停止"),
    ("Open List…", "一覧を開く…"), ("Settings…", "設定…"), ("Initial setup", "初期設定"),
    ("About…", "バージョン情報…"), ("Quit", "終了"), ("Capture into this project", "この案件で撮影"),
    ("Export PDF", "PDF化"), ("Rename", "名前変更"), ("Open Folder", "フォルダを開く"), ("Refresh", "更新"),
    ("Register…", "登録…"), ("Clear", "解除"), ("Open System Settings", "システム設定を開く"),
    ("Display language", "表示言語"), ("Idle", "待機中"), ("No project", "案件なし"), ("Not permitted", "未許可"),
    ("✓ Permitted", "✓ 許可済み"), ("Browse…", "参照…"), ("Images per PDF page", "PDF：1ページの枚数"),
    ("Unregistered (off)", "未登録（オフ）"), ("Name", "名前"), ("Date", "日時"), ("Shots", "枚数"), ("PDF", "PDF"),
    ("A folder with the same name already exists", "同じ名前のフォルダがあります"),
    ("Project not found", "案件が見つかりません"), ("Project", "案件"), ("Session folder", "開始〜停止フォルダ"),
    ("Current project", "現在の案件"), ("Default save location", "デフォルト保存先"), ("Capture key", "撮影キー"),
    ("Red-circle capture key", "赤丸付き撮影キー"), ("Capturing", "撮影中"),
]


def placeholders(text):
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)


def test_tables_have_identical_keys_and_placeholders():
    en, ja = i18n.TABLES["en"], i18n.TABLES["ja"]
    assert set(en) == set(ja)
    for key in en:
        assert placeholders(en[key]) == placeholders(ja[key]), key


@pytest.mark.parametrize("english, japanese", GLOSSARY)
def test_glossary_label_has_a_key(english, japanese):
    en, ja = i18n.TABLES["en"], i18n.TABLES["ja"]
    assert any(en[k] == english and ja[k] == japanese for k in en)


def test_lookup_formats_fields():
    assert i18n.t("en", "status.capturing_many", shots=3) == "Capturing · 3 shots"
    assert i18n.t("ja", "status.capturing_many", shots=3) == "撮影中・3枚"


def test_resolve_translates_nested_operation_and_permissions():
    text = i18n.resolve("ja", {"key": "error.operation_failed",
                               "fields": {"operation": "rename_folder", "reason": "x"}})
    assert "名前変更" in text and "x" in text
    text = i18n.resolve("en", {"key": "error.permission_missing", "fields": {"permissions": ["screen_recording"]}})
    assert "Screen Recording" in text and "Settings…" in text


@pytest.mark.parametrize("key", [
    "reason.empty_or_blank", "reason.control_char", "reason.forbidden_char", "reason.trailing_space_or_period",
    "reason.reserved_name", "reason.duplicate", "reason.combination", "reason.left_right_click",
    "reason.enter_alone", "reason.modifier_alone", "reason.same_as_other_key", "error.no_capture_key",
    "error.cannot_create_save_dir", "error.save_dir_not_writable", "error.cannot_write_settings",
    "error.project_not_found", "error.folder_not_found", "error.permission_missing", "error.operation_failed",
])
def test_message_ids_exist(key):
    assert key in i18n.TABLES["en"]
