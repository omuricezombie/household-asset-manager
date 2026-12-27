# PET-STORYBOOK-ANIMAL-INTEGRATION-R1-INDEPENDENT-HANDOFF

- `task_id`: `PET-STORYBOOK-ANIMAL-INTEGRATION-R1`
- `qa_role`: `INDEPENDENT_TECHNICAL_QA`
- `status`: `PASS_TECHNICAL_QA`
- `updated_at`: `2026-12-27T04:27:00Z`
- `target_candidate_branch`: `candidate-pet-storybook-animal-r1`
- `target_candidate_sha`: `4c96d75b6060f763f5fd2f0bb73084b38834e38b`
- `target_version`: `v0.2.92-candidate.1`
- `delivery_prep_branch`: `qa/pet-storybook-animal-cloudflare-r1`
- `delivery_prep_sha`: `22b1d306eaef0f1a93030b99dec3488738a7f7bf`
- `stable_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`main v0.2.91`)
- `rollback_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`v0.2.90`)
- `prototype_r2_sha`: `0846eeab972a7fbc67fca4b661d0703f7a5d329e` (本人Human QA済み・再試験不要)
- `evidence_branch`: `qa/pet-storybook-animal-integration-r1`
- `producer_handoff_ref`: `docs/qa/PET-STORYBOOK-ANIMAL-INTEGRATION-R1-HANDOFF.md` (`DONE_SELF_QA`, 制作担当自己QA証跡として再利用・独立QAと分離)

## 1. 実バイト・SHA-256 照合結果
`git show <sha>:<path>` により、候補固定HEAD `4c96d75b6060f763f5fd2f0bb73084b38834e38b`（`main` 比7ファイル差分）および配信準備固定HEAD `22b1d306eaef0f1a93030b99dec3488738a7f7bf`（`4c96d75b` 比4ファイル差分）の実バイト・SHA-256 が `HANDOFF` 記載値と全件一致することを確認済み。

### 候補ファイル（`4c96d75b6060f763f5fd2f0bb73084b38834e38b`）
| File | Bytes | SHA-256 | HANDOFF照合 |
| --- | ---: | --- | --- |
| `index.html` | 174,511 | `4ff6e25d39f6f54eccc416a354c6b947e283fcd854daa0b9a586b9563f97dc5f` | 一致 |
| `pet-game.js` | 110,786 | `172af12ef912d046802d9ded0686ee32273e59c1bf1d109d02b160c0eee36f84` | 一致 |
| `pet-illustration.js` | 4,542 | `2248fb4269be247bd2ab79d141b2459332a2f642dd1a68d37ed1c4d5077aedd3` | 一致 |
| `pet-storybook.css` | 6,824 | `dcaaa61ab5ca7441c320d66c1a3bc40cfe755f987d5f244998695202b8e51f77` | 一致 |
| `service-worker.js` | 24,014 | `80f6986ae958da65a58281e244b26b0cb8532425a0285e55a1b2e549eb0cd8c8` | 一致 |
| `tests/pet_storybook_animal_integration_qa.py` | 15,810 | `20927e14d795a421f721205f0a28016c96e4bbe851d0ed1ed6d56c52868959e6` | 一致 |
| `docs/qa/PET-STORYBOOK-ANIMAL-INTEGRATION-R1-HANDOFF.md` | 3,655 | `d835a0245f3799a3118f0c10f23c57d98c69b7cace523d5721d10c59ab055c09` | 一致（候補時点） |

### 配信準備ファイル（`22b1d306eaef0f1a93030b99dec3488738a7f7bf`）
| File | Bytes | SHA-256 | HANDOFF照合 |
| --- | ---: | --- | --- |
| `scripts/qa_publish_allowlist.json` | 20,406 | `5ec314196a1502da5f4bb8af12abf803c7c8553df9aeafd3c03c73edff034241` | 一致 |
| `scripts/qa_fixture_template.html` | 6,291 | `44dac30392b35f8f71eef9ddcef432e5424215ba89f9c123eec7ecb984417e3a` | 一致 |
| `scripts/build_qa_publish.py` | 4,226 | `31609c528c759f3d2f35b2dc1a372032b5593b59012bd3de64112f66b93667f4` | 一致 |
| `docs/qa/PET-STORYBOOK-ANIMAL-INTEGRATION-R1-HANDOFF.md` | 6,089 | `580875cbca1d2a4b3d1a5b472830582b23d725b1d8e2a529b89d2bb73b3df87b` | 一致（準備時点） |

## 2. コード差分監査（R2仕様・フォールバック・既存機能・DB/SW/Manifest）
- **R2採用演出仕様**：`pet-illustration.js` は `type === 'animal' && stage === 'baby' && pos === 'front'` の場合のみ `.pet-care-storybook`（絵本SVG + `.pet-storybook-page`）を付与。`pet-game.js` の `storybookSupportedFor(id, pet, stage)` が `animal:baby` のみを対象とし、`interact()` で `mood='calm'` により `caringBaby` が真となって `faceStep=0`（4方向いずれから開始しても正面へ向き直り）を実行、`sbPhase`: `read`（0–1150ms）→ `page`（1150–2250ms）→ `react`（2250–3200ms、♪エモート）→ `idle`（3200ms、本残留なし、30日リボン `.bond30-layer` 維持）。
- **既存仕様・フォールバック・おやつ共存**：`ACTIONS` の `storybook`（`level: 1, type: 'calm', gain: 2, categories: ['趣味費','漫画・本','娯楽費']`）、`persistInteraction`・報酬・成長・保存規約は無変更。他種族・成長後（`yokai:baby`, `animal:teen` 等）は `isAnimalBabyStorybook=false` となり既存 `calm` へフォールバック。既存 `snack`（`pet-snack.css?v=0291` / `snackPhase`）も維持。
- **DB / 版 / Manifest 整合**：`db.js` は無変更（`APP_VERSION='0.2.91'`, `DB_NAME='householdAssetManagerDB_v2'`, `DB_VERSION=2`, `SCHEMA_VERSION=3`, 11 stores）。`index.html` に `v0.2.92-candidate.1`、`pet-storybook.css?v=0292`、`pet-illustration.js?v=0292`、`pet-game.js?v=0292` を反映。`manifest.webmanifest`（`icon-192.png`, `icon-512.png`）実在確認済み。

## 3. 配信パッケージ・SW 347 URLs vs 343実行ファイル・Shallow Checkout 監査
- **packager (`scripts/build_qa_publish.py`) 実行結果**：
  - `candidate_head`: `4c96d75b6060f763f5fd2f0bb73084b38834e38b`
  - `runtime_file_count`: `343` / `total_packaged_files`: `344`（`+ qa-fixture.html`）
  - `total_bytes`: `75,216,099` / `max_file_bytes`: `3,255,068`（25MiB上限内、`all_runtime_sha256_verified: true`）
  - `qa-fixture.html` は匿名データ投入後に既存データ検出時は `REFUSED_EXISTING_DATA` で上書き拒否（`tests/pet_storybook_independent_qa.py` で E2E 確認）。
- **SW `347 URLs` vs `343 runtime files` 正規化監査**：
  - `service-worker.js` `FILES` は `347` 個の重複なし URL。クエリ文字列（`?v=...`）および `./` → `index.html` を正規化すると **342個のユニークファイルパス** となる（5件のエイリアス対：`./` と `./index.html`、および `pet-care-hairbrush.svg` / `pet-care-sponge.svg` / `pet-care-cloth.svg` / `pet-care-brush.svg` の版なし＋`?v=0250`）。
  - `qa_publish_allowlist.json` の `343` ファイル = 正規化SW資産 `342` + `service-worker.js` `1`。**不足0件・余剰0件**、`index.html` の全ローカル参照および `manifest.webmanifest` アイコンも100%網羅。
  - 除外資産（224件）は開発用 `tests/`・`docs/`・`.github/`・旧リリースノート・未使用原画アトラス6件のほか、遅延ロード用 `receipt-ocr/assets/*.gz`（6件）および `receipt-ocr/notices/*`（22件）。これらは `service-worker.js` のプリキャッシュ対象外（`RECEIPT_ASSETS` は仕様上オンデマンド）であり、本件対象（家計・相棒・オフラインSW）には影響しないが、プレビュー環境でレシートOCRのWASM/モデル実行は対象外となる点は明記が必要。
- **Cloudflare shallow checkout 課題の指摘と堅牢な回避案（今回コード無改修）**：
  - **現状の指摘**：`scripts/build_qa_publish.py` は `git show <candidate_head>:<rel>` を実行するため、Cloudflare Pages の標準 shallow clone（`git clone --depth=1`）で別ブランチからビルドすると祖先コミット `4c96d75b...` がローカル履歴に存在せず `fatal: invalid object name` で失敗する。
  - **推奨する堅牢・安全な方法**：
    1. CI または履歴完備環境で `build_qa_publish.py` を実行し、全ファイル SHA-256 検証済みの静的出力（`qa-publish/`）のみを配信用孤立ブランチ（`human-qa-*` ルート）へ1回 push して Cloudflare Pages に直接配信させる（Cloudflare 側で `git show` を走らせない）。
    2. やむを得ず shallow checkout 環境内で `build_qa_publish.py` を実行する場合は、実行前に `git cat-file -e <sha>^{commit}` を確認し、欠損時は `git fetch --depth=1 origin <sha>`（必要に応じ単一コミット取得）を行うか、allowlist JSON に各ファイルの期待 SHA-256 マニフェストを含めて検証を強制する。

## 4. 独立 Playwright + 匿名実IDB + 実SWオフライン検証 & GitHub Actions 証跡
- **追加ファイル（本ブランチ限定）**：
  - `tests/pet_storybook_independent_qa.py`
  - `.github/workflows/pet-storybook-independent-qa.yml`（`qa/pet-storybook-animal-integration-r1` 限定、`permissions: contents: read`、`paths-ignore: ['docs/qa/**']`）
- **ローカル実行結果**：`python3 tests/pet_storybook_independent_qa.py` → **全9スイート PASS（console/pageerror/requestfailed/HTTP 4xx-5xx 各0件）**
- **GitHub Actions 実行証跡**：
  - Run URL: https://github.com/omuricezombie/household-asset-manager/actions/runs/52056363520
  - Head SHA: `4e603d55108f014f6be2d54adbfbda719e3d3f2c`
  - Job ID: `160958999340` (`independent-qa`)
  - Status / Conclusion: `completed` / `success`（所要時間 `2m14s`）
  - 注記：`gh run view --log` は VM の `allowed_hosts` 制約により `results-receiver.actions.githubusercontent.com` へ接続不可のため、`gh run watch 52056363520 --exit-status`（全ステップ `✓` 完了・exit 0）および `gh run view 52056363520 --json ...` で完了・成功を確認し、同一スクリプトのローカル実行で全項目詳細ログを取得済み。

### テスト項目別結果
| 項目 | 結果 | 検証内容 |
| --- | --- | --- |
| `PKG_BUILD_AND_VERIFY` | **PASS** | `build_qa_publish.py` で `4c96d75b` から 343 runtime / 344 total / 75,216,099 bytes 生成、全SHA-256一致・25MiB上限内・SW 347 URLs正規化網羅確認 |
| `PKG_FIXTURE_SEED_AND_REFUSE` | **PASS** | `qa-fixture.html` で匿名fixture投入（`SEEDED`）後、2回目押下で既存データ上書き拒否（`REFUSED`） |
| `SW_INSTALL_AND_OFFLINE` | **PASS** | `http://localhost:<port>` で実SW `install`/`activate`、キャッシュ `347` 件格納、`ctx.set_offline(True)` 下のリロード・`#petNav` 遷移・`storybook` 開始を確認 |
| `SB1_PHASES_TIMING_NO_LEFTOVER_RIBBON` | **PASS** | `left→front` 向き直り、`read→page(1150ms)→react(2250ms)→idle(3200ms)`、`.pet-care-storybook` 残留なし、`bond30=on` 維持、IDB愛情度 `10→12`（`db_puts_count=1`） |
| `SB2_RAPID_AND_CONFLICTS` | **PASS** | 3連打（`10→16`, `daily.used=6`）、`storybook→snack`、`storybook→brush`、`snack→storybook` で旧タイマー再発火・残留なし |
| `SB3_WAKEUP_QUEUE_AND_CANCEL` | **PASS** | `short` 睡眠モード専用コンテキストで睡眠中 `storybook` キュー→画面遷移取消（`80` 維持・書込0件）および起床完了後の正常実行（`80→81`） |
| `SB4_FURN_NAV_AND_HOME` | **PASS** | `#furnEdit` 中のブロック、`cushion` 接近中の画面遷移中断（`80` 維持・書込0件）、`pet→home→pet` 遷移時の `#petVisitor` 内本非表示・残留なし |
| `SB5_LIFECYCLE_CLEANUP` | **PASS** | `visibilitychange` 非表示/復帰、`body.app-locked`、`setEnabled(false)`、成長（`baby→teen`）、`replaceStoredData` での残留タイマー・余分な保存なし |
| `SB6_FALLBACK_AND_REDUCED_MOTION` | **PASS** | `yokai:baby` / `animal:teen` の既存 `calm` フォールバック、`prefers-reduced-motion: reduce`（390x844・横溢れなし・`animationName='none'`） |

## 5. 未確認項目
- 実機 Android / 本人目視による実画面・操作感確認（司令塔判断の後続 Human QA 工程）。
- 未認証アクセス時の Cloudflare Access 302/401/403 拒否確認（実配信禁止制約および VM の `allowed_hosts` 制約により未実施）。
- `receipt-ocr/assets/*.gz` を用いる OCR 実行（`qa_publish_allowlist.json` の対象外）。

## 6. 採否案・配信手順
- **採否案**：**採用推奨（`PASS_TECHNICAL_QA` / Request Review 維持）**。候補 `4c96d75b6060f763f5fd2f0bb73084b38834e38b` および配信準備 `22b1d306eaef0f1a93030b99dec3488738a7f7bf` は技術QA・SWオフライン・パッケージ整合をすべて満たしている。
- **Human QA 向け配信手順（承認後・別工程）**：
  1. `qa/pet-storybook-animal-cloudflare-r1`（`22b1d306eaef0f1a93030b99dec3488738a7f7bf`）上で `python3 scripts/build_qa_publish.py --out qa-publish --candidate-sha 4c96d75b6060f763f5fd2f0bb73084b38834e38b` を実行し、`runtime_file_count=343` / `total_packaged_files=344` / `total_bytes=75216099` を確認する。
  2. 生成された `qa-publish/` の中身のみを新規 `human-qa-*` ブランチのルートへ1回 push し（shallow checkout での `git show` 失敗を回避）、Cloudflare Access 保護下のプレビュー配信後、未認証 `302/401/403` 確認および `qa-fixture.html` 経由で匿名 Human QA を実施する。
