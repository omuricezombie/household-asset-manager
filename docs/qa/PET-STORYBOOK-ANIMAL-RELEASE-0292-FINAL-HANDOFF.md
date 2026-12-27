# PET-STORYBOOK-ANIMAL-RELEASE-0292-FINAL-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-RELEASE-0292-FINAL`
- `status`: `DONE`
- `updated_at`: `2026-12-27 15:38:00 JST`
- `pr_url`: https://github.com/omuricezombie/household-asset-manager/pull/77 (`MERGED` via `--merge --match-head-commit 45edf9ab3a124a660e43f2c574ca940b06b3eeb5`)
- `main_merge_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3`
- `tag_v0292_peeled_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3`
- `release_url`: https://github.com/omuricezombie/household-asset-manager/releases/tag/v0.2.92
- `new_rollback_v0291`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91` tag/Release 保持)
- `previous_v0290`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`v0.2.90` tag/Release 保持)
- `handoff_branch`: `qa/pet-storybook-animal-release-0292-final`

## 1. Preflight & Merge Verification
- PR #77: `OPEN`, `mergeable: MERGEABLE`, `mergeStateStatus: CLEAN`, `base: main` (`edac0c551c68fc41b38678d7edef2ba375afc753`), `head: release-v0292-pet-storybook-animal-r1` (`45edf9ab3a124a660e43f2c574ca940b06b3eeb5`).
- Tag `v0.2.92`: 作成前不存在を確認後、`ed58c91aa4de3101423d5fb4ef3825284fd612b3` へ固定。

## 2. `main` CI & GitHub Pages (`ed58c91aa4de3101423d5fb4ef3825284fd612b3`)
- **pages-build-deployment**: `52068874930` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52068874930
- **Wallet transfer PWA QA**: `52068875982` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52068875982
- **Pet care r12 QA**: `52068876035` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52068876035
- **Teen integration and existing baby / HQ regression QA**: `52068876070` — **success**
  - URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52068876070

## 3. Production Live HTTP Observer (`qa/release-observer-v0292`)
- Branch: `qa/release-observer-v0292` (HEAD `0e6c613`, `qa/release-observer-r1` は無変更)
- Origin: `https://omuricezombie.github.io/household-asset-manager/`
- Run URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52069854243
- Job URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52069854243/job/161001941309
- Result: **success**（`tests/release_observer_r1.py` により `ed58c91aa4de3101423d5fb4ef3825284fd612b3` 原本と実 HTTP 6ファイルの bytes / SHA-256 完全一致を確認）

| File | Bytes | SHA-256 (`main` `ed58c91a` & Live HTTP Verified) |
| --- | ---: | --- |
| `index.html` | 174499 | `4335e3de5470a8085faca9a9902cc64470482f6ec60b14d6170bf1bf0417d860` |
| `db.js` | 35383 | `5b4e4d9d3bd74bab230a3f53de2aed23b45bcce44a4d7389f50ff2fc63bc27b2` |
| `pet-illustration.js` | 4542 | `2248fb4269be247bd2ab79d141b2459332a2f642dd1a68d37ed1c4d5077aedd3` |
| `pet-game.js` | 110786 | `172af12ef912d046802d9ded0686ee32273e59c1bf1d109d02b160c0eee36f84` |
| `pet-storybook.css` | 6824 | `dcaaa61ab5ca7441c320d66c1a3bc40cfe755f987d5f244998695202b8e51f77` |
| `service-worker.js` | 24002 | `9f6552865b0f7de52056a183cc987205b73759596d9395722869e3a8b67a55a8` |

## 4. Remaining Human QA
- 実機 Android（本番 URL `https://omuricezombie.github.io/household-asset-manager/`）での `v0.2.92` 版表記確認のみ。
