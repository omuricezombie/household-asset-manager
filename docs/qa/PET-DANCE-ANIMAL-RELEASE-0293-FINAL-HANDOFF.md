# PET-DANCE-ANIMAL-RELEASE-0293-FINAL-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-RELEASE-0293-FINAL`
- `status`: `DONE`
- `updated_at`: `2026-12-29 00:57:00 JST`
- `pr_url`: https://github.com/omuricezombie/household-asset-manager/pull/78 (`MERGED` at `2026-12-28T12:44:05Z`, `headRefOid`: `cdff94631b75111a33d33d7c5f4434632bfed25f`)
- `main_merge_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a`
- `tag_v0293_sha`: `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` (lightweight tag `refs/tags/v0.2.93`)
- `release_url`: https://github.com/omuricezombie/household-asset-manager/releases/tag/v0.2.93 (`Latest`)
- `rollback_v0292`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92` tag/Release 保持)
- `handoff_branch`: `qa/pet-dance-animal-release-0293-final`

## 1. `main` CI & GitHub Pages (`b8bedbdccebd61bdb5ebede3a9b76be6d378755a`)
- **pages-build-deployment**: `52297566417` — **success**（Pages API: `status: built`, `commit: b8bedbdccebd61bdb5ebede3a9b76be6d378755a`, `updated_at: 2026-12-28T12:44:56Z`）
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52297566417
- **Wallet transfer PWA QA**: `52297569401` / job `161736098459` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52297569401
- **Pet care r12 QA**: `52297569500` / job `161736098111` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52297569500
- **Teen integration and existing baby / HQ regression QA**: `52297569319` / job `161736098010` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52297569319

## 2. Production Live HTTP Observer (`qa/release-observer-v0293`)
- Branch: `qa/release-observer-v0293` (HEAD `97ff19b00f0931865008dc8170c7cddd225ce4c6`, 既存 `qa/release-observer-r1` / `qa/release-observer-v0292` は無変更)
- Origin: `https://omuricezombie.github.io/household-asset-manager/`
- Run URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52331042418
- Job URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52331042418/job/161849906177
- Result: **success**（`tests/release_observer_r1.py` により `b8bedbdccebd61bdb5ebede3a9b76be6d378755a` 原本と本番実 HTTP 8ファイルの bytes / SHA-256 完全一致を確認、27s）

| File | Bytes | SHA-256 (`main` `b8bedbd` & Live HTTP Verified) |
| --- | ---: | --- |
| `index.html` | 174551 | `01eda4ccb6596ba314d454246ba34379b442e8587d3b93d5460647fbfa8c4fb9` |
| `db.js` | 35383 | `b081536c309cfcb403adf2fad2c208327dd1808d5a2a4edd321a74aafaf0fe3f` |
| `service-worker.js` | 24030 | `0d54db79ef0cf0f658f17023cfa41478f6823b1be9470e85eb00291b7a82c2e9` |
| `manifest.webmanifest` | 477 | `d60a3cb78fedb8c41fc12c4994e5c97d75d3aaa2fe8647e568922eddf366ea47` |
| `pet-game.js` | 112790 | `9f282453ee9262a5dd33d380ec25abac2248bd663b9985d9889dc67a1356fed` |
| `pet-game.css` | 84854 | `405fd3e56449b02055dc7f6753dee065749e30167b446d009dbfb77bb5778cfc` |
| `pet-illustration.js` | 5324 | `2ff2bb02c7521e8e5d3de4929f327c0f933e07a108432e706bd4dbc265b8dbc8` |
| `pet-dance.css` | 7701 | `9e6bcb7197496ce6c7b95cf2d94748259acbebe51b539f2ffa9d13a18a5f8b43` |

## 3. 未確認・保護対象
- **未確認**: 認証後 Cloudflare プレビュー実配信 body SHA-256 照合（候補段階）。
- **保護対象（不変）**: `main` (`b8bedbdccebd61bdb5ebede3a9b76be6d378755a`)、`v0.2.92` (`ed58c91aa4de3101423d5fb4ef3825284fd612b3`)、既存枝（`qa/release-observer-r1`, `qa/release-observer-v0292`, `qa/pet-storybook-animal-release-0292-final` 等）、DB構造・報酬・成長・OCR・実データ・Notion。
- **残作業**: 実機 Android（本番 URL `https://omuricezombie.github.io/household-asset-manager/`）での `v0.2.93` 版表記確認のみ（任意・本人再QA必須なし）。
