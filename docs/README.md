# EvidenceMaker 設計資料

実装時の基準にする資料一式。  
仕様書は `specs/001-evidence-capture-tool/spec.md` にある。モックアップと食い違った場合は、仕様書を正とする。  
このフォルダはリポジトリのルートの `docs/` に置き、リポジトリに含める。  

## 中身

- `mockups/html/index.html`：UIモックアップの一覧。ブラウザで開くとそのまま見られる  
- `mockups/html/*.html`：画面ごとのモックアップ（単独で開ける）  
- `mockups/source/`：claude.aiのキャンバスで作った元ファイル（`.dc.html`と`canvas.json`）  

リポジトリのルートに置く `LICENSE`（MIT）は、このフォルダの外にある。  

## 使い方

実装時は、Claude Codeに `specs/001-evidence-capture-tool/spec.md` と `mockups/html/` を参照させる。  
モックアップはHTMLで描いたものなので、実際のメニューバー・タスクトレイはネイティブUIになり、見た目は完全には一致しない。  
メニューの項目、順番、グレーアウトの条件を合わせる。  

## 言語

文書は日本語で書く（憲法 V）。`mockups/` も日本語 UI を示す。  
