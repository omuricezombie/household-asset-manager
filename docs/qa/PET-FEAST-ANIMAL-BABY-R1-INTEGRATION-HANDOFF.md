# PET-FEAST-ANIMAL-BABY-R1 本体統合 HANDOFF

## 1. 基準・構成情報

- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **基準 stable**: `v0.2.97` (`e15450e5849c13318c1ce2318c960e779089a9a4`)
- **採用試作ブランチ**: `qa/pet-feast-animal-baby-r1` (`713fd6455f7d92568340ed09315fa11b2e5a6efd`)
  - 単体動作 HTML SHA-256: `1c8c27a4ff08e1411c2807d622f9f8ebcb94d9e023045b1cac5b8e340e6d42e8`
  - 試作 CI Run ID: `53147699321`（合格）
  - Human QA: 料理サイズ・4口摂食・皿位置・満足表情の全4項目合格
- **統合候補ブランチ**: `candidate-pet-feast-r1`
- **候補バージョン**: `v0.2.98-candidate.1`
- **制約遵守**:
  - `main`・正式 tag/Release・本番配信・既存採用試作を変更していない。
  - `DB_VERSION = 2`・`SCHEMA_VERSION = 3` を変更していない。
  - 実家計データ不使用・追加課金/新規権限/実AI API送信なし。
  - 正式化・本人限定配信は未実施（ChatGPT側で実施）。

## 2. 本体統合の実装内容

- [pet-game.js](../../pet-game.js):
  - `MEAL_R2_PROPS.feast` を追加（盛り合わせ SVG、`view: '0 0 32 32'`、`bites: 4`、`happyMs: 1650`）。`animal:baby` 限定で `mealSupportedFor('feast')` が有効。
  - `renderMealProp` / `applyMealBite` で `feast` 専用の4口マスク＋各食材パート（`data-feast-part="1..4"`）の段階的減少を実装し、皿（`.feast-plate`）は `offer`〜`bite-4`（`happy` 遷移直前の 360ms まで）消さずに保持。
  - `onScreen` / `visibilitychange` / `app-locked` の `MutationObserver` に `visualAction === 'feast'` のクリーンアップを追加。
  - 試作の検証用ボタンや短縮タイマーは一切持ち込んでいない。
  - Lv6 解放・愛情度 +2・成長延期・保存形式・既存報酬処理・他種族・他成長段階の仕様は未変更。
- [pet-meal.css](../../pet-meal.css):
  - `animal:baby` の `data-action="feast"` 向けに `.pet-care-meal` の皿サイズ・位置（`36x36px`, `calc(var(--food-x, 69px) - 7px)`, `calc(var(--food-y, 88px) - 7px)`）、4口摂食中の噛みアニメーション（`meal295-chew 0.78s steps(1, end) 2`）、食後 `1650ms` の満足表情＋金色 `★`（`meal295-feast-happy-pet` / `meal295-feast-happy-emote`）、および `prefers-reduced-motion: reduce` 対応を追加。
- [index.html](../../index.html) / [db.js](../../db.js) / [service-worker.js](../../service-worker.js):
  - バージョン表示を `v0.2.98-candidate.1`、`CACHE` 名を `household-asset-manager-v0.2.98-candidate.1`、`pet-meal.css?v=0298c1` / `pet-game.js?v=0298c1` / `db.js?v=0298c1` へ更新し、351 エントリのキャッシュ整合性を維持。

## 3. QA 結果（自己QA と 別環境CI の区別）

### 3-1. 制作担当の自己 QA（ローカル環境 Playwright 実ブラウザ・Node モデル QA）
- `node tests/sw_cache_priority_qa.cjs`: **PASS (14)**
- `node tests/pet_care_model_qa.cjs`: **PASS (22)**
- `node tests/sleep_controller_qa.cjs`: **PASS (30)**
- `node tests/sleep_integration_qa.cjs`: **PASS (149)**
- `python3 tests/pet_feast_animal_integration_qa.py`: **PASS**
  - Lv5 未解放（disabled）、Lv6 成長延期時 `animal:baby` 解放＋30日装飾 ON
  - ごちそう 4口摂食・皿保持・1650ms 満足表情（`★`）・自然待機復帰
  - 愛情度 +2 保存（`50 -> 52`）およびページ再読込後の永続化確認
  - 途中切替（`feast -> snack`）
  - 他種族（`yokai:baby`, `fantasy:baby`）・他成長段階（`animal:teen`）への非影響
  - スクリーンショット（`int-feast-offer.png`, `int-feast-bite4-plate.png`, `int-feast-happy.png`）目視確認済み
- `python3 tests/pet_meal_animal_integration_qa.py`: **PASS (T1〜T12)**
  - 版表示/DB（`DB_VERSION=2`, `SCHEMA_VERSION=3`, 11 stores）・SW 351 エントリ・オフライン起動・ごはん/おやつ/くだもの/ごちそう回帰・4方向・連打/画面遷移/`visibilitychange`/`app-locked`・睡眠/起床キュー・省モーション
- `python3 tests/pet_hide_animal_integration_qa.py`: **PASS (390 no-preference, 360 reduce)**
- `python3 tests/pet_blanket_r3_browser_qa.py`: **PASS (static + 390 no-preference, 360 reduce)**

### 3-2. 別環境 CI（GitHub Actions）
- ワークフロー: [.github/workflows/feast-r1-integration.yml](../../.github/workflows/feast-r1-integration.yml)
- 実行内容: Node 構文/モデル/SW QA + `pet_feast_animal_integration_qa.py` + `pet_meal_animal_integration_qa.py` + `pet_hide_animal_integration_qa.py` + `pet_blanket_r3_browser_qa.py` + `pet_snack_animal_integration_qa.py` + `wallet_transfer_browser_qa.py`（対 `v0.2.97`）
- 証跡アーティファクト: `feast-r1-integration-evidence`
- 実行結果・Run ID は push 後に確定し最終報告へ記載。

## 4. 未確認事項

1. **全量リグレッションの網羅外領域**: `hq_browser_qa.py` や OCR 等の非ペット系全テストは今回ローカルでは個別実行していない（ペット・SW・wallet回帰に絞って検証）。
2. **実機モバイルブラウザ（iOS Safari / Android Chrome）での実画面・実バックグラウンド遷移**: Playwright Chromium（390x844）および擬似 `visibilitychange` での検証まで。
3. **正式化・本人限定配信**: 本候補ブランチに対する人間レビューおよび正式リリース判定は ChatGPT 側で実施予定。
