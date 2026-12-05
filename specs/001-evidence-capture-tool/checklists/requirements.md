# Specification Quality Checklist: EvidenceMaker (evidence screenshot capture and PDF export tool)

**Purpose**: 計画に進む前に、仕様の網羅性と品質を確かめる
**Created**: 2026-11-29
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] 実装の詳細（言語、フレームワーク、API）を含まない
- [x] 利用者にとっての価値と業務上の必要に焦点を当てている
- [x] 技術者でない関係者にも読める
- [x] 必須の節をすべて埋めている

## Requirement Completeness

- [x] [NEEDS CLARIFICATION] の印が残っていない
- [x] 要件は検証でき、曖昧さがない
- [x] 成功基準は測定できる
- [x] 成功基準は技術に依存しない（実装の詳細を含まない）
- [x] 受け入れシナリオをすべて定めている
- [x] エッジケースを洗い出している
- [x] 範囲の境界がはっきりしている
- [x] 依存関係と前提を明らかにしている

## Feature Readiness

- [x] すべての機能要件に明確な受け入れ条件がある
- [x] ユーザーシナリオが主な流れを網羅している
- [x] 機能が成功基準の測定可能な成果を満たす
- [x] 仕様に実装の詳細が漏れ込んでいない

## Notes

- 技術構成（言語・ライブラリ・OS API）は constitution の「Technical Constraints」に記載があるため、spec.md からは除いた。
- 撮影失敗時の通知は constitution III の「合図を出さない」と関係するため、constitution III で失敗時のみを例外としている。
- 確認済みの決定：Step 番号は詰めて振る／0枚の開始〜停止フォルダは停止時に削除／撮影失敗は通知を出す。
