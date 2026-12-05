# Contract: Platform Layer

共通コードが OS API に触れる唯一の境界である（憲章 II）。`src/evidencemaker/platform/base.py` に `typing.Protocol`
として定義し、`platform/win/` と `platform/mac/` で実装する。`core/` は `platform/` を import しない。`app.py` は起動時に
`Platform` 一式を受け取る。設計の理由は [research.md](../research.md) にある。

```python
class Platform(Protocol):
    os_name: str                  # "win" | "mac"、KeyBinding.os と同じ値
    input: InputHook
    capturer: WindowCapturer
    tray: TrayMenu
    notifier: Notifier
    permissions: Permissions      # Windows では常に許可済みのスタブ
    instance: InstanceLock
    paths: Paths
    fileops: FileOps
```

## InputHook (FR-011–FR-013, FR-018, FR-019, FR-020–FR-023)

```python
class InputHook(Protocol):
    def start(self, on_press: Callable[[Press], None],
              on_register_event: Callable[[RawInput], None]) -> None: ...
    def set_mode(self, mode: Literal["off", "register", "capture"],
                 capture_key: KeyBinding | None, red_key: KeyBinding | None) -> None: ...
    def set_own_pids(self, pids: frozenset[int]) -> None: ...
    def stop(self) -> None: ...
```

- `on_press` / `on_register_event` はフックのスレッドで呼ばれ、キューに積むことだけをしなければならない。
- `capture` モード: 前面 PID が自プロセスの PID に含まれない限り、2つのキーの押下と離しを抑止する。物理的な押下1回に
  つき `Press` を1つ出す（リピートは出さない）。`off`: すべてのイベントをそのまま通す。
- `register` モード: キーと左右以外のボタンのイベントは `RawInput{kind, code, is_down, modifiers_held, label}` として
  報告し、抑止する。左右ボタンは報告したうえで素通しする。
- 離しを抑止するのは、その押下を抑止した場合に限る。
- `set_mode` は次のイベントから効く。フックのスレッドを止めることはない。

## WindowCapturer (FR-010, FR-016, FR-017)

```python
class WindowCapturer(Protocol):
    def capture(self, press: Press) -> CaptureResult: ...   # ワーカースレッドで呼ぶ

@dataclass
class CaptureResult:
    image: "PIL.Image.Image | None"   # RGB/RGBA、影なしの枠、カーソルなし
    scale: float                      # 表示倍率 s（R6）
    cursor_in_image: tuple[int, int] | None   # 画素座標。画像外なら None
    error: str | None                 # 例: "no_active_window", "capture_failed: <詳細>"
```

- 事前条件: 押下はセッション中のもの。事後条件: `image` と `error` のちょうど一方が設定される。1 秒以内に戻る
  （超過は error）。UI を出さず、フォーカスも奪わない。

## TrayMenu (FR-001–FR-003)

```python
class TrayMenu(Protocol):
    def start(self, on_select: Callable[[MenuItem], None]) -> None: ...
    def update(self, state: MenuState, strings: Mapping[str, str]) -> None: ...
    def stop(self) -> None: ...
```

- 項目は FR-002 の順。`update` はどのスレッドからも呼べ、実装側で自分の UI スレッドへ受け渡す。グレーアウトした
  項目は選べない。

## Notifier (FR-016)

```python
class Notifier(Protocol):
    def notify_failure(self, title: str, message: str) -> None: ...
```

- 非ブロッキング、無音で、フォーカスを奪わない。エラーは握りつぶす。

## Permissions (FR-076, FR-077)

```python
class Permissions(Protocol):
    def status(self) -> dict[Literal["screen_recording", "accessibility"], bool]: ...
    def open_settings(self, which: Literal["screen_recording", "accessibility"]) -> None: ...
```

- ユーザーにダイアログを出さない。Windows は両方 `True` を返し、`open_settings` は何もしない（UI はこの欄を隠す）。

## InstanceLock (FR-006)

```python
class InstanceLock(Protocol):
    def acquire(self) -> bool: ...   # False → 別インスタンスが動作中。呼び出し側は終了コード 0 で終わる
```

## Paths (FR-071, FR-074, FR-092)

```python
class Paths(Protocol):
    def settings_dir(self) -> Path: ...       # ユーザーごと。必要時に作り、消さない
    def default_save_dir(self) -> Path: ...   # <Documents>/EvidenceMaker
    def open_in_file_manager(self, path: Path) -> None: ...   # エクスプローラー / Finder（フォルダを開く）
```

フォルダの作成日時（R16）はここに置かない。`os.stat` だけで求まるので `core/fsops.py` に置く。

## FileOps (FR-036, FR-048, FR-093)

```python
class FileOps(Protocol):
    def rename_noreplace(self, src: Path, dst: Path) -> None: ...   # dst が既存なら FileExistsError
    def publish_noreplace(self, tmp: Path, final: Path) -> None: ... # final が既存なら FileExistsError
```

- research R11 のうち OS 固有の部分である。Windows はどちらも `os.rename`。Mac は `rename_noreplace` に ctypes 経由の
  `renamex_np(RENAME_EXCL)`、`publish_noreplace` に `os.link(tmp, final)` と `tmp` の削除を使い、ボリュームが
  ハードリンク非対応なら `rename_noreplace` に切り替える。
- 各呼び出しは完全に起きるか例外を投げるかのどちらかで、上書きはしない。`publish_noreplace` が成功すると `tmp` は無い。
- `core/fsops.py` はこの2つのメソッドを持つオブジェクトを引数で受け取る（`platform/` は import しない）。UI プロセスは
  入口から受け取る: Windows は `Platform.fileops`、Mac の UI 子プロセスは `ui/__main__.py` が作る `platform.mac.fileops`。
