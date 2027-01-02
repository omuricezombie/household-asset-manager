# PET-FEAST-ANIMAL-BABY-R1 正式リリース HANDOFF（v0.2.98）

## 1. 確定 SHA・PR・Tag・Release

- **対象リポジトリ**: `omuricezombie/household-asset-manager`
- **正式リリース**: `v0.2.98`
  - **Tag / Release**: `v0.2.98` (`https://github.com/omuricezombie/household-asset-manager/releases/tag/v0.2.98`)
  - **Release Target (`main` HEAD)**: `83239e9fa0970953bdc3d389e573441c2be3d297`
- **ロールバック基準**: `v0.2.97` (`e15450e5849c13318c1ce2318c960e779089a9a4`, `https://github.com/omuricezombie/household-asset-manager/releases/tag/v0.2.97`) — 未変更・維持
- **正式化枝**: `release/v0.2.98`
  - **開始時最新HEAD**: `19e1145c2ed6e30431fe4feca66df7c2d1a06f5f`
  - **製品固定SHA**: `33274d40f2ce40df1ddd2f151caeb2ec644617a1`（未変更、`pet-game.js?v=0298c1` 維持）
  - **CI合格HEAD（PRマージ元）**: `02e31cc06d19406de847c97db8cccf1d202ab09b`
- **Pull Request**: `#85` (`https://github.com/omuricezombie/household-asset-manager/pull/85`) — `release/v0.2.98` → `main`（merge commit: `83239e9fa0970953bdc3d389e573441c2be3d297`）

## 2. CI 実行結果

### 2-1. `release/v0.2.98` (`02e31cc06d19406de847c97db8cccf1d202ab09b`)
- `Feast R1 integration and regression QA` (`53230405123`): **success**
- `Feast HQ gap regression` (`53230405081`): **success**
- `Blanket R3 blanket-r3-hq-regression` (`53230405058`): **success**
- `Blanket R3 blanket-r3-care-regression` (`53230405095`): **success**
- `Blanket R3 blanket-r3-wallet-regression` (`53230405074`): **success**

### 2-2. `main` (`83239e9fa0970953bdc3d389e573441c2be3d297`)
- `pages build and deployment` (`53231389699`): **success**
- `Feast R1 integration and regression QA` (`53231391792`): **success**
- `Feast HQ gap regression` (`53231391831`): **success**
- `Blanket R3 blanket-r3-hq-regression` (`53231391857`): **success**
- `Blanket R3 blanket-r3-care-regression` (`53231391914`): **success**
- `Blanket R3 blanket-r3-wallet-regression` (`53231391846`): **success**
- `Wallet transfer PWA QA` (`53231391820`): **success**
- `Pet care r12 QA` (`53231391912`): **success**
- `Teen integration and existing baby / HQ regression QA` (`53231391812`): **success**

## 3. Pages 配信・本番 HTTP 検証結果

- **Pages URL**: `https://omuricezombie.github.io/household-asset-manager/`
- **GitHub Pages API 確認**:
  - `pages` status: `built` (`source.branch: main`, `source.path: /`)
  - `pages/builds/latest`: `status: built`, `commit: 83239e9fa0970953bdc3d389e573441c2be3d297`, `updated_at: 2027-01-02T01:46:12Z`
  - `deployments` (`github-pages`): `id: 9015881485`, `sha: 83239e9fa0970953bdc3d389e573441c2be3d297`
- **主要資産 SHA-256（`83239e9fa0970953bdc3d389e573441c2be3d297`）**:
  - `index.html`: `61800087879e5e749d1bc29f06bc754834eca8153c560112a2cf548d851ff76c`
  - `db.js`: `62efc39ffa26716ae019229780e2774a0ce6c0a913b4a80445ac6a69bba640ea`
  - `service-worker.js`: `819dd3af5afcc194f3add9b96964702a0736ec2cc1f19905433a069340eb5257`
  - `pet-game.js`: `eef3f987e22093cbf8ce5bcbe35c0da7727f2b4815147de3851f0af8985ef111`
  - `pet-meal.css`: `41ca74ecfaeccbbf0058a8cab2f51062196d21db7ba6607dba7e6a3101317b90`
- **未確認事項（環境制約）**:
  - 実行 VM 内のネットワーク制限により `omuricezombie.github.io` への直接 HTTP 取得（`curl`）は名前解決不可（`Could not resolve host: omuricezombie.github.io`）のため、本番 HTTP レスポンスと上記 SHA-256 の直接照合は外部環境または実ブラウザでの確認を推奨。GitHub Pages API 上では `83239e9fa0970953bdc3d389e573441c2be3d297` のビルド・デプロイ完了を確認済み。
