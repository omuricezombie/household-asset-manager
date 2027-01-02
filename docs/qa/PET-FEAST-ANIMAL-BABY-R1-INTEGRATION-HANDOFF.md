# PET-FEAST-ANIMAL-BABY-R1 本体統合 HANDOFF（v0.2.98-candidate.2）

## 1. 基準・構成情報

- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **基準 stable**: `v0.2.97` (`e15450e5849c13318c1ce2318c960e779089a9a4`)
- **採用試作ブランチ**: `qa/pet-feast-animal-baby-r1` (`713fd6455f7d92568340ed09315fa11b2e5a6efd`)
  - 単体動作 HTML SHA-256: `1c8c27a4ff08e1411c2807d622f9f8ebcb94d9e023045b1cac5b8e340e6d42e8`
  - 試作 CI Run ID: `53147699321`（合格）
  - Human QA: 料理サイズ・4口摂食・皿位置・満足表情の全4項目合格
- **前候補版**: `v0.2.98-candidate.1`（製品固定SHA: `bf7bec2b21141ef7dc2296e584e62292fa979ac2` / QA HEAD: `f3e406f733fa7a2ec0efd7078fc09a26a8e352a5`）
- **起点（HQ追加QA合格HEAD）**: `df3f7381e22ad6644ef3e1500c9a53f7ab30fe81`
- **新候補ブランチ**: `candidate-pet-feast-r1-c2`
- **新候補バージョン**: `v0.2.98-candidate.2`
- **制約遵守**:
  - `main`・正式 tag/Release・本番配信・既存採用試作を変更していない。
  - `DB_VERSION = 2`・`SCHEMA_VERSION = 3`・11 ストア・SW 資産 351 エントリを維持。
  - 実家計データ不使用・追加課金/新規権限/実AI API送信なし。
  - 正式化・本人限定配信は未実施（ChatGPT側で実施）。

## 2. v0.2.98-candidate.2 での最小修正内容

- [pet-meal.css](../../pet-meal.css)（`@media (prefers-reduced-motion: reduce)` ブロック内）:
  - `.pet-stage .pet-character.pet-mood-food[data-growth="baby"][data-type="animal"][data-action="feast"][data-meal-phase^="bite-"] .pet-unified.pet-art-baby.pet-art-front > .pet-art-image:first-child { animation: none !important; }` を追加。
  - 原因であった `feast` 専用噛みアニメーション（`[data-action="feast"]` 付きルール）の高詳細度による既存省モーション停止ルールの上書きを解消。
  - 通常モーション（`prefers-reduced-motion: no-preference`）・食事時間・4口摂食・皿保持・`1650ms` 満足表情・他種族/他成長段階・報酬・成長延期・保存処理は未変更。
- [index.html](../../index.html) / [db.js](../../db.js) / [service-worker.js](../../service-worker.js):
  - 版表示を `v0.2.98-candidate.2`、`APP_VERSION='0.2.98-candidate.2'`、`CACHE='household-asset-manager-v0.2.98-candidate.2'`、`pet-meal.css?v=0298c2` / `db.js?v=0298c2` へ更新し、SW 351 エントリ整合性を維持。

## 3. 省モーション修正前後の検証・実Lv5確認・通常モーション影響

1. **修正前の省モーション失敗再現**:
   - `tests/pet_feast_animal_integration_qa.py` に `reduced_motion="reduce"` 検証を追加して CSS 修正前に実行し、期待通り失敗することを確認:
   - `AssertionError: reduced-motion bite-1 img animationName should be 'none', got {'imgAnim': 'meal295-chew', 'bgX': '50%'}`
2. **修正後の省モーション合格**:
   - `pet-meal.css` 修正後に `reduced_motion="reduce"` で `bite-1`〜`bite-4` すべての `.pet-art-image:first-child` の computed `animationName` が `'none'`、`happy` が静止状態（`illAnim/imgAnim/emoteAnim === 'none'`, `emoteOpacity === '1'`）、その後 `idle` へ正常復帰することを確認（`PASS`）。
3. **実 Lv5 境界確認**:
   - `points=999` をシードし、`HAM.PetGame._test.level(999) === 5`・画面表示 `Lv. 5`・`[data-pet-action="feast"]` が `disabled` であることを確認（`PASS (points=999, level=5)`）。
4. **通常モーションへの影響なし**:
   - `prefers-reduced-motion: no-preference` 下で 4 口摂食・皿保持・`happy`（実測 `1649ms`）・自然待機復帰・愛情度 +2（`50 -> 52`）すべて正常維持。

## 4. 限定回帰 QA 結果（自己QA と 別環境CI の区別）

### 4-1. 制作担当の自己 QA（ローカル環境）
- `node --check pet-game.js && node --check db.js && node --check service-worker.js`: **PASS**
- `node tests/sw_cache_priority_qa.cjs`: **PASS (14)**
- `python3 tests/pet_feast_animal_integration_qa.py`: **PASS**（全7チェック PASS、0 errors）
  - 出力証跡: スクリーンショット **1枚**（`int-feast-happy.png`）および `feast_integration_report.json`
- `python3 tests/pet_meal_animal_integration_qa.py`: **PASS (T1〜T12)**（`sw_files=351`, `stores=11`, `cached=351`, 0 errors）

### 4-2. 別環境 CI（GitHub Actions）
- ワークフロー: [.github/workflows/feast-r1-integration.yml](../../.github/workflows/feast-r1-integration.yml)
- 対象ブランチ: `candidate-pet-feast-r1-c2`
- 証跡アーティファクト: `feast-r1-integration-evidence`（`int-feast-happy.png` 1枚＋`feast_integration_report.json`）
- 実行結果・Run ID は push 後に確定し最終報告へ記載。

## 5. 未確認事項

1. **無関係領域の再実行省略**: 本修正（`pet-meal.css` の `@media (prefers-reduced-motion: reduce)` 1ルール追加および版数同期）に伴う限定回帰 QA として `pet_feast_animal_integration_qa.py`・`pet_meal_animal_integration_qa.py`・SW キャッシュ検証・構文確認および既存 CI ステップを実施。既存の HQ576 項目・試作 Human QA 4/4 は前提成果として再利用している。
2. **実機モバイル実環境**: Playwright Chromium（`390x844`）での検証までであり、実機 iOS Safari / Android Chrome 上の省モーション設定連携は未検証。
3. **正式化・本人限定配信**: ChatGPT 側で実施予定。
