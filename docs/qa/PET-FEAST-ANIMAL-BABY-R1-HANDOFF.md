# PET-FEAST-ANIMAL-BABY-R1 HANDOFF

## 1. 概要・対象範囲

- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **基準 stable**: `v0.2.97` (`e15450e5849c13318c1ce2318c960e779089a9a4`)
- **隔離作業ブランチ**: `qa/pet-feast-animal-baby-r1`
- **対象種族・成長段階**: `animal:baby` 限定（他種族・他成長段階・本番データ・保存処理・成長/報酬仕様は未変更）
- **単体動作試作HTML**: `qa/pet-feast-animal-baby-r1.html`
  - **bytes**: `2772744`
  - **SHA-256**: `1c8c27a4ff08e1411c2807d622f9f8ebcb94d9e023045b1cac5b8e340e6d42e8`

## 2. 再利用した既存成果

- `qa/pet-meal-compare-r2` ブランチの `qa/pet-meal-compare-r2.html`（`2,053,615 bytes` / Git Blob SHA `689d47a4e5d9174046a831701c316809e1939d38`、`human-qa-meal-r2` の `qa-publish/index.html` と同一Blob）から、採用済み `animal:baby` スプライト3種（4方向待機・食事3コマ・表情5コマ）および食事R2比較ロジック（ごはん・おやつ・くだもの・従来風/改善版）を再利用。
- `v0.2.97` の `assets/animal-sleep.webp`（睡眠表示）および `assets/bond30/baby-animal.svg`（30日装飾リボン）をBase64埋め込みし、完全オフライン単体動作を維持。
- `.github/workflows/meal-compare-r2-qa.yml` をベースに `.github/workflows/feast-animal-baby-r1-qa.yml` を新設。

## 3. ごちそう R1 制作仕様

- **ごちそう専用盛り合わせ**: 縁取り付きプレート（`.feast-plate`）上に4品（メイン料理、星型人参＋ブロッコリー、卵焼き、ベリーデザート）を配置。
- **4回摂食・皿保持**: `offer`（700ms）→ `bite-1` → `bite-2` → `bite-3` → `bite-4` の4段階で食べ物（`.feast-food` および `#holes` マスク）を減らし、食事中（`bite-1`〜`bite-4`完了後360msまで）は皿（`.feast-plate`）を消さない。
- **食後の満足表情・自然待機復帰**: `happy` フェーズを `1650ms`（ごはん/くだもの `950ms`、おやつ `1050ms` より長い）に設定し、満面の笑み＋金色 `★`＋軽い揺れ演出ののち自然に `待機` へ復帰。
- **比較・検証用コントロール**: ごはん・おやつ・くだもの・ごちそうの並置、比較方式（改善版/従来風）、速度（通常 `1x` / 短縮 `0.25x`）、4方向、30日装飾、睡眠・起床、中止・待機。
- **仕様不変確認**: `v0.2.97` `pet-game.js` 上で `feast` は `level: 6`, `gain: 2`、成長延期により幼体のままLv6で利用可能であることを確認済み（本試作では実データ保存・報酬付与は行わない）。

## 4. QA 区分と結果

### 4-1. 制作担当の自己QA（ローカル Playwright 実ブラウザ検証）
- **実行コマンド**: `FEAST_QA_EVIDENCE_DIR=... python3 tests/pet_feast_animal_baby_r1_qa.py`
- **検証結果（全項目 PASS）**:
  - `directions_4_and_bond30`: 4方向切替（0〜3）および30日装飾の追従表示
  - `existing_meals_regression_and_legacy`: ごはん（3口・骨残存・`✦`）、おやつ（2口・`✿`・跳ね/ピンク演出）、くだもの（3口・`✦`）、従来風モード回帰
  - `feast_normal_completion`: 通常速度（1x）で4口減少・皿保持・満足表情 `1650ms`・自然待機復帰
  - `feast_shortened_completion`: 短縮速度（0.25x）で全フェーズ完走（`1041ms`）
  - `rapid_click_switch_stop`: 連打・途中切替（ごちそう→おやつ→ごちそう）・中止・待機
  - `sleep_and_wake`: 睡眠中の30日装飾非表示・Zzz表示、起床後の待機復帰・30日装飾再表示
  - `visibility_hide_and_restore`: `visibilitychange`（`document.hidden=true`）による即時リセットと復帰後の再実行
  - `reduced_motion`: `prefers-reduced-motion: reduce` 下でアニメーション停止および完走
  - `page_errors`: 0件
- **スクリーンショット目視確認**: `feast-offer.png`、`feast-bite-4.png`（空皿残存）、`feast-happy.png`（大満足表情）、`sleep-bond30.png`（睡眠時リボン非表示）を目視確認済み。

### 4-2. 独立技術QA（GitHub Actions CI）
- **ワークフロー**: `.github/workflows/feast-animal-baby-r1-qa.yml`（Node.js 22 + Playwright Chromium）
- **検証対象**: `qa/pet-feast-animal-baby-r1.html` に対する自動E2E検証およびエビデンス（`feast-animal-baby-r1-evidence`）保存。
- **注意**: 実行結果（Actions run ID）は push 後に確定し、最終報告へ記載する。

## 5. 未確認事項（本試作スコープ外）

1. **本体統合動作**: `v0.2.97` 本体の `pet-game.js` / `pet-meal.css` への組み込み、IndexedDB への愛情度 +2 保存、Lv6 解放条件および成長延期フローとの結合検証は未実施（仕様上、本体統合は行わない）。
2. **他種族・他成長段階**: `animal:baby` 以外の種族（fantasy, fairy, yokai, dino）および teen / adult での表示・挙動は対象外。
3. **実機モバイル端末での OS バックグラウンド復帰**: Playwright 上では `Object.defineProperty(document, 'hidden', ...)` と `visibilitychange` 発火による擬似検証のみ実施。
4. **最終ビジュアル承認**: 盛り合わせのデザイン・サイズ・満足表情のテンポに対する人間レビューアによる最終採否判断。
