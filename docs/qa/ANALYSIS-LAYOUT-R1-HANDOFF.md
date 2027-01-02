# ANALYSIS-LAYOUT-R1 HANDOFF（v0.2.99-candidate.1）

## 1. 基準・構成情報

- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **基準 stable**: `main v0.2.98` (`83239e9fa0970953bdc3d389e573441c2be3d297`)
- **候補ブランチ**: `candidate-analysis-layout-r1`
- **候補バージョン**: `v0.2.99-candidate.1`
- **保護条件遵守**:
  - 集計式（`analysis.js`）、保存仕様・DB スキーマ（`DB_VERSION=2`, `SCHEMA_VERSION=3`, 11 ストア）、育成ロジック、採用済み素材は未変更。
  - CSS 参照版（`styles.css?v=0299c1`）・JS 参照版（`app.js?v=0299c1`, `db.js?v=0299c1`）・`APP_VERSION`（`0.2.99-candidate.1`）・SW キャッシュ版（`household-asset-manager-v0.2.99-candidate.1`, 351 エントリ）を整合。
  - 実家計データ・本人のスクリーンショットは GitHub に保存せず、匿名 fixture のみ使用。
  - `main` への反映・正式化は未実施。

## 2. 原因と修正内容

### 原因
- `index.html` 上で `#spendingReference` が `#annualExpenseCard` 内に配置されており、[styles.css](../../styles.css) の `#annualExpenseCard th:nth-child(1..3)`（本来は同カード直下の 3 列テーブル `#annualIncomeCategories` / `#annualExpenseCategories` 用: `38% + 41% + 21% = 100%`）が ID 詳細度 `(1,1,1)` で `#spendingReference` 配下の 4 列 `.trend-table` / `.trend-progress` に波及していた。
- その結果、4 列目（`臨時`・`累計差`）の割り当て幅が `0px` となり、1 文字ずつ縦折り返し（`臨/時`、`累/計/差`）が発生していた。

### 修正
- [styles.css](../../styles.css):
  - `#annualExpenseCard` の 3 列幅ルールを `#annualExpenseCard > .table-wrap` 直下に限定し、`#spendingReference` 配下への波及を遮断。
  - `.trend-table` を `min-width: 0; table-layout: auto;` へ変更し、期間列（`th:first-child`）の固定過剰幅（`23%` / `14%`）を解消。数値セルおよびヘッダに `white-space: nowrap; overflow-wrap: normal;` を適用し金額の途中改行を防止。文字サイズの極端な縮小は行わず（`12px` / `.trend-progress` `11px` 維持）、`.trend-table-wrap { overflow-x: auto; max-width: 100%; }` を追加して通常幅では全列表示・狭幅大金額時のみ表内横スクロールを許容。
  - 類似テーブル（`.category-average`、`#annualExpenseCard > .table-wrap`、`#historyBankDeltaCard`、`.asset-trend-table`、`.simple-yoy-table`）を監査し、`.category-average` の固定列幅を `auto` へ合わせて整合。
- [app.js](../../app.js):
  - `renderComparisonDetail`・`bindCategoryTrend`・`renderRegisteredReference` 内の 6 つの `.trend-table` を `<div class="trend-table-wrap">...</div>` でラップ（集計・保存ロジック変更なし）。
- [db.js](../../db.js) / [index.html](../../index.html) / [service-worker.js](../../service-worker.js):
  - `v0.2.99-candidate.1`（`styles.css?v=0299c1`, `app.js?v=0299c1`, `db.js?v=0299c1`）へ版数同期。

## 3. QA 結果（匿名データ・Playwright 実ブラウザ検証）

- `tests/analysis_layout_r1_qa.py`: **PASS**
  - 検証幅: `320x800`・`360x800`・`390x844`・`412x915`・`1280x800`（`pageerror` 0 件）
  - 検証データ: 匿名 2 年分データ（7 桁大金額 `¥1,850,000` / `¥1,234,567` / 累計 `¥25,630,268`、負数 `-¥15,000` / `-¥275,000`、未登録月 `—`、前年比較可能・不可）
  - 確認結果:
    - 修正前（`83239e9fa0970953bdc3d389e573441c2be3d297`）: `臨時`・`累計差` 列が `0px`（`臨/時`・`累/計/差` の 1 文字縦折り返し）を再現。
    - 修正後: 全幅で 4 列目 `w >= 30px`・ヘッダ 1 行（`whiteSpace: nowrap`, `h <= 36px`）・数値セル途中改行なし（`whiteSpace: nowrap`）・コンテナ横はみ出しなし。通常金額では `390px` で全列横スクロールなし表示、極端な大金額×`320px` のみ `.trend-table-wrap` 内横スクロール。
    - 修正前後スクリーンショットはローカル作業領域に保全済み（GitHub 未コミット）。
- `node tests/sw_cache_priority_qa.cjs`: **PASS (14)**
- `node tests/spending_trend_qa.cjs`: **PASS (43)**
- `python3 tests/spending_trend_idb_qa.py`: **PASS (40)**
- `python3 tests/year_comparison_idb_qa.py`: **PASS (29)**
- `python3 tests/asset_trend_idb_qa.py`: **PASS (22)**
