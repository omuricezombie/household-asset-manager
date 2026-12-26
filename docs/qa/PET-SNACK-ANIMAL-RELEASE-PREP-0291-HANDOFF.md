# PET-SNACK-ANIMAL-RELEASE-PREP-0291-HANDOFF

- `task_id`: `PET-SNACK-ANIMAL-RELEASE-PREP-0291`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 07:40:43 JST`
- `base_main_sha`: `ec1bfe960b758fc8a1af8d320fd980b3fca8bf95` (`stable v0.2.90`, rollback `v0.2.89` `d4458d6117a1357585d0f3d33e00f6007721164f` 保持)
- `candidate_sha`: `ec14321f85e54a9f0fb1ad51f7a8f035d53eea80` (`candidate-pet-snack-animal-r1`)
- `release_branch`: `release-v0291-pet-snack-animal-r1`
- `verified_release_code_sha`: `18c66b4e7d117af6939e028d27495df1432b201c`
- `pr_url`: `https://github.com/omuricezombie/household-asset-manager/pull/76` (`main` ← `release-v0291-pet-snack-animal-r1`, **未マージ / merge厳禁**)

> [!NOTE]
> **CI HEAD ずれ注記**: 上記の `verified_release_code_sha`（`18c66b4e7d117af6939e028d27495df1432b201c`）に対して下記3本の GitHub Actions CI が起動済みです。本ハンドオフ文書のみの追加コミットによりブランチ先端 HEAD は1コミット先へ進みます（`docs/qa/` のみの差分でアプリ・テスト・ワークフローへの変更はありません）。

## 1. 変更差分（`ec14321` → `18c66b4`、機能差ゼロ）
- **アプリ版表記・クエリ・SW キャッシュのみ更新**（`pet-game.js` / `pet-illustration.js` / `pet-snack.css` / 全画像・SVG・育成報酬・`DB_NAME='householdAssetManagerDB_v2'`・`DB_VERSION=2`・`SCHEMA_VERSION=3`・11 stores・`backupFormatVersion=1` は無変更）:
  - `db.js`: `APP_VERSION='0.2.91'`
  - `index.html`: `<p class="sub">v0.2.91</p>`、`pet-snack.css?v=0291`、`db.js?v=0291`、`pet-illustration.js?v=0291`、`pet-game.js?v=0291`
  - `service-worker.js`: `CACHE='household-asset-manager-v0.2.91'`、`FILES`（346件重複なし）内の `./pet-snack.css?v=0291`, `./db.js?v=0291`, `./pet-illustration.js?v=0291`, `./pet-game.js?v=0291`
- **固定版期待値のみ整合**（テスト弱体化なし、27ファイル）:
  - `tests/ocr_release_qa.py`: `NEW='0.2.91'`, `CACHE_EXPECT[NEW]={'app':'0289','db':'0291','styles':'0288','count':346}`
  - `tests/card_other_expense_release_qa.py`: `db.js` `?v=0291`
  - `tests/wallet_transfer_browser_qa.py`, `tests/pet_bond30_idb_qa.py`, `tests/pet_bond30_independent_qa.py`, `tests/pet_snack_animal_integration_qa.py`, 他21件のバージョン固定アサーションを `0.2.91` へ更新（`bond30` の `?v=0290` 資産キーは維持）
- **CI ワークフロー発火設定**（3ファイル）:
  - `.github/workflows/{pet-care-r12-qa,wallet-transfer-qa,hq-integration-qa}.yml` の `push.branches` に `release-v0291-pet-snack-animal-r1` を追加、`pet-care-r12-qa.yml` に `python tests/pet_snack_animal_integration_qa.py` を追加

## 2. ローカル事前ゲート & GitHub Actions CI
- **ローカル事前ゲート（`18c66b4`）**:
  - `python3 tests/pet_snack_animal_integration_qa.py` → **ALL 8 PASS**（`T1..T7` + `zero_runtime_errors`）
  - `node tests/pet_care_model_qa.cjs` → **PASS 22**
  - `node tests/sleep_controller_qa.cjs` → **PASS 30**
  - `node tests/sleep_integration_qa.cjs` → **PASS 149**
  - `node tests/sw_cache_priority_qa.cjs` → **PASS 14**
- **GitHub Actions CI（`headSha: 18c66b4e7d117af6939e028d27495df1432b201c`, `status: in_progress`）**:
  - `Wallet transfer PWA QA`: https://github.com/omuricezombie/household-asset-manager/actions/runs/52019510979
  - `Pet care r12 QA`: https://github.com/omuricezombie/household-asset-manager/actions/runs/52019511010
  - `Teen integration and existing baby / HQ regression QA`: https://github.com/omuricezombie/household-asset-manager/actions/runs/52019510914

## 3. 配信照合準備（`qa/release-observer-r1` 再利用）
- 既存 `qa/release-observer-r1`（`9c89a559e3221943e8bf2fe9052f2e9f7e62acaa` / CI `51937009918` 合格）の `tests/release_observer_r1.py` は `--sha` / `--tag` / `files...` がすでに完全引数化されているため、**今回はブランチ変更不要**。
- `main` マージ・`v0.2.91` タグ/Release 作成・GitHub Pages 反映後に、`qa/release-observer-r1` 上で以下条件で照合可能（今回は未実施）：
  ```bash
  python tests/release_observer_r1.py \
    --repo omuricezombie/household-asset-manager \
    --sha <MAIN_MERGE_SHA> \
    --tag v0.2.91 \
    --source release-source \
    --origin https://omuricezombie.github.io/household-asset-manager/ \
    index.html db.js pet-illustration.js pet-game.js pet-snack.css service-worker.js
  ```

## 4. 保護確認・残ゲート
- **保護対象無変更**: `main`（`ec1bfe96`）、`v0.2.90`/`v0.2.89` tag/Release、Pages 本番、`candidate-pet-snack-animal-r1`、`prototype-pet-snack-animal-r1`/`r2`、`qa/release-observer-r1`、実データ、Notion、絵本（未着手）。
- **残ゲート**:
  1. 上記3本の GitHub Actions CI（`18c66b4`）の緑確認。
  2. 承認後の PR #76 マージ・`v0.2.91` tag/Release 作成・Pages 配信。
  3. 配信後の `qa/release-observer-r1` 実照合。

---

## 5. CI修正工程 (`PET-SNACK-ANIMAL-RELEASE-PREP-0291-CI-FIX`)
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 08:03:09 JST`
- `fixed_code_head_sha`: `110a00c59d616ee2f9636776815cbe6d2ecbac22` (PR #76 `release-v0291-pet-snack-animal-r1`)
- `note_head_shift`: 本セクション追記コミットによりブランチ先端 HEAD は `110a00c` より1コミット先へ進みます（`docs/qa/` のみの差分でアプリ・テスト・ワークフローへの変更はありません）。

### 原因と最小差分
1. `tests/pet_bond30_independent_qa.py`（L234, L235, L258, L286, L300, L301）: `service-worker.js` の `FILES` 件数が `pet-snack.css?v=0291` 追加により `345 → 346` へ増えたにもかかわらず旧件数 `345` が残っていたため `346` へ更新（他テストに `345` 残存なし、`v0.2.89` `316` 件期待値は維持）。
2. `tests/hq_browser_qa.py`（L58）: `current page CSS/JS versions` 検証で `db.js` / `pet-game.js` / `pet-illustration.js` / `pet-snack.css` が `0291`、`pet-teen.js` / `pet-bond30.css` が `0290` となるよう期待マップを更新（ローカル実行 `BROWSER PASS 576`）。
3. 本体コード（`db.js` / `index.html` / `pet-game.js` / `pet-illustration.js` / `pet-snack.css` / `service-worker.js`）・画像・DB/報酬・既存候補は無変更。

### 修正後 GitHub Actions CI 結果（3本すべて緑）
- `Wallet transfer PWA QA`（`headSha: 18c66b4e7d117af6939e028d27495df1432b201c`, `paths` 対象無変更のため既存成功を維持）: **success** — https://github.com/omuricezombie/household-asset-manager/actions/runs/52019510979
- `Pet care r12 QA`（`headSha: 110a00c59d616ee2f9636776815cbe6d2ecbac22`, `pet_bond30_idb_qa.py` / `pet_bond30_independent_qa.py` / `pet_snack_animal_integration_qa.py` 含む）: **success** — https://github.com/omuricezombie/household-asset-manager/actions/runs/52021206930
- `Teen integration and existing baby / HQ regression QA`（`headSha: 110a00c59d616ee2f9636776815cbe6d2ecbac22`, `hq_browser_qa.py` / `ocr_release_qa.py` / `card_other_expense_release_qa.py` 含む）: **success** — https://github.com/omuricezombie/household-asset-manager/actions/runs/52021206886

### 残件
1. 本人確認・承認後の PR #76 マージ、`v0.2.91` tag/Release 作成、GitHub Pages 反映。
2. 反映後の `qa/release-observer-r1` による実配信照合（今回は未実施）。

---

## 6. 調査メモ：ChatGPT 即時モードと Antigravity 実行環境の差・本人中継なし追加委託経路
- **原因の本質（推論能力 vs 実行環境）**:
  - 推論能力の差ではなく**実行環境（ツール接続・コンテナ有無）の差**。ChatGPT 即時モードは外部コネクター（GitHub/Notion/Drive/Gmail）は利用できるがローカル/VM シェルや Playwright 実ブラウザを持たない。一方、Antigravity セッションへ戻すと専用 Linux VM（`git`/`gh`/Playwright/Node/Python）と同一会話コンテキストが再開するため、直接指示と実ブラウザ検証が可能になる。
- **本人中継なし追加委託の既存対応経路（実証済み / 未検証 / 不可）**:
  - **不可**: ChatGPT 即時から Antigravity の既存会話セッションへ本人中継なしで直接メッセージ注入・UI操作する公式公開 API/コネクターは未提供（非公開 API やブラウザ制御迂回は不可）。
  - **実証済み（単体要素）**: ChatGPT 即時の GitHub コネクターによるリポジトリ/PR/Issue への書込、および GitHub Actions による自動テスト・`gh` 照会（本工程 `52021206930` / `52021206886` で実証済み）。
  - **未検証（候補・制約・最小実証案）**:
    - **候補**: GitHub を非同期仲介層とし、ChatGPT 即時（GitHub コネクター）が承認済みブランチ/Issue に仕様ファイルを書き込む → GitHub Actions（`push` / `workflow_dispatch` / `issue_comment`）が公式 CLI/API（既存検証ワークフロー、または別途承認済み API キー下の Gemini API 等）を実行し、結果を HANDOFF/PR へ返す構成。
    - **制約**: (1) 既存 Antigravity セッションのメモリや VM 状態は引き継がれず毎回クリーン環境（HANDOFF 明文化が必須）、(2) 外部 LLM API を Actions から呼ぶ場合は課金・Secrets 権限管理・意図しない自動実行を防ぐ承認ゲートが必須（今回は追加課金・新権限禁止のため対象外）。
    - **最小実証案（追加課金・新権限なし）**: ChatGPT 即時が QA 専用ブランチ（例: `qa/release-observer-r1` 相当）に既存ワークフロー対象の更新をコミットし、GitHub Actions が自動で `release_observer_r1.py` 等を実行して結果を返す往復を 1 回検証する。
