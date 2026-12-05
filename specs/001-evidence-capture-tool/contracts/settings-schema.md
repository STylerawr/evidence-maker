# Contract: settings.json

ユーザーごとの設定フォルダ（FR-074）に `settings.json` として保存する。Windows は `%APPDATA%\EvidenceMaker\`、
Mac は `~/Library/Application Support/EvidenceMaker/` である。同じフォルダに `errors.log`（FR-092）と、
Mac では `instance.lock` を置く。UTF-8 で、原子的に書く（一時ファイル + replace）。
フィールドの規則は [data-model.md](../data-model.md) にある。

```json
{
  "schema_version": 1,
  "save_dir": "C:\\Users\\me\\Documents\\EvidenceMaker",
  "capture_key": {"os": "win", "kind": "mouse", "code": 4, "label": "Mouse side button 1"},
  "red_circle_key": null,
  "images_per_page": 2,
  "language": "en",
  "current_project": "2026-11-29_ProjectX"
}
```

JSON Schema（draft 2020-12）:

```json
{
  "type": "object",
  "required": ["schema_version", "save_dir", "capture_key", "red_circle_key", "images_per_page", "language",
               "current_project"],
  "properties": {
    "schema_version": {"const": 1},
    "save_dir": {"type": "string", "minLength": 1},
    "capture_key": {"$ref": "#/$defs/key"},
    "red_circle_key": {"oneOf": [{"type": "null"}, {"$ref": "#/$defs/key"}]},
    "images_per_page": {"enum": [1, 2, 3]},
    "language": {"enum": ["en", "ja"]},
    "current_project": {"type": ["string", "null"]}
  },
  "$defs": {
    "key": {
      "type": "object",
      "required": ["os", "kind", "code", "label"],
      "properties": {
        "os": {"enum": ["win", "mac"]},
        "kind": {"enum": ["key", "mouse"]},
        "code": {"type": "integer", "minimum": 0},
        "label": {"type": "string"}
      }
    }
  }
}
```

読み込みの規則:

- ファイルが無い → 初期設定は未完了（FR-004, FR-073）。
- 解析できない、またはスキーマに合わない → 無いものとして扱い、原因を記録する（FR-092）。ファイルは次に保存が
  成功したとき置き換わる。
- 未知の追加フィールドは無視し、次の保存で落とす。
- `current_project` はパスではなくフォルダ名である。使う時点で `save_dir` を基準に解決する（FR-038, FR-075）。
- 撮影中の状態は保存しない（FR-037）。
