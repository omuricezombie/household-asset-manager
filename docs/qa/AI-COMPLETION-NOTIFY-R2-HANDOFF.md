# AI-COMPLETION-NOTIFY-R2-HANDOFF

- `task_id`: `AI-COMPLETION-NOTIFY-R2`
- `status`: `DONE_SELF_QA`
- `updated_at`: `2026-12-27 17:16:30 JST`
- `base_head`: `4b10a5171679a0ad34617cf2d283aef48b63e516` (`qa/ai-completion-notify-r1`)
- `branch`: `qa/ai-completion-notify-r1`
- `workflow_name`: `AI Completion Gate R1` (`.github/workflows/ai-completion-gate-r1.yml` — 名称・ブランチ・Gmail トリガー互換・最小権限 `contents: read` / `actions: read` 維持)
- `scope`: R1 における「全旧 event JSON を現在の main 等へ再照合する」不具合の局所修正。今回は新規 event JSON を push せず（ChatGPT 側の Notion 記録先準備後に新規 event を 1 回追加して実 CI を起動する前提）、不要な CI 発火なし。`main`・tag・Release・Pages・Cloudflare・製品コード・既存 event JSON・他 branch/workflow・Notion・Gmail は無変更。

## 1. R2 修正内容（最小差分）
| File | Bytes | SHA-256 | Role |
| --- | ---: | --- | --- |
| `.github/workflows/ai-completion-gate-r1.yml` | 1167 | `f276745e510469c71bbc4121ea79af2dc11da7a04ddd091192ac4ef4e7f5d353` | `fetch-depth: 0` 追加、`--before "${{ github.event.before }}" --after "${{ github.sha }}"` で差分イベントのみ検証 |
| `scripts/verify_ai_completion_gate.py` | 16133 | `f8b9f1900bb49ec13456dfc6a2530acc2b6ccb64d4393cc76cae9c85f78b4152` | push `before`/`after` 差分判定・旧 event 不変/ID重複限定・`source_head`/HANDOFF 対応実証・`run_attempt` 出力・`is_complete` 区別 |
| `tests/test_ai_completion_gate.py` | 9758 | `68a4b0dcbc0ab8065a892c90bb7a96a05157ae5132eb69ed19b6d15e280844fa` | R2 局所修正向け匿名 fixture 単体テスト（6項目） |
| `docs/qa/AI-COMPLETION-NOTIFY-R2-HANDOFF.md` | - | - | 本 R2 HANDOFF 文書 |

### 主な仕様・制約
1. **Fail-Closed Push 差分検査 (`find_added_events_in_push`)**:
   - `before` / `after` SHA 欠落・全ゼロ (`0000...`)・非 fast-forward / force-push（`git merge-base --is-ancestor` 失敗）は即失敗。
   - `git diff --name-status --no-renames <before> <after> -- docs/qa/completion-events` で旧 event の変更 (`M`)・削除 (`D`)・リネームを拒否し、新規追加 (`A`) が 0 件の場合も失敗。
   - 旧 event JSON（`v0292-final.json`, `webhook-smoke-20261227-r1.json`）は移行不要で、全ファイル間 `event_id` 重複と不変性のみ検査する。
2. **`source_branch` / `source_head` と固定 HANDOFF の対応実証**:
   - 新規 event に限り `source_head` コミットの実在確認に加え、`handoff_ref.path` @ `handoff_ref.sha` の本文が `task_id`・`source_branch`・（`handoff_sha != source_head` の場合は）`source_head`（または短縮7桁）を含むことを照合する。
3. **ゲート PASS と `terminal_result` の厳密区別**:
   - `DONE_SELF_QA` / `QA_READY` / `DONE` → `gate_status: "PASS"`, `is_complete: true`, `completion_status: "COMPLETE"`。
   - `PARTIAL` / `BLOCKED` → `gate_status: "PASS"`, `is_complete: false`, `completion_status: "INCOMPLETE_TERMINAL"`（証跡検証の合格とタスク完成を混同しない）。
4. **通知・再実行・重複の制約**:
   - `CI run_attempt=<n>` を明示出力し、`run_attempt > 1` は二重成功通知防止のため fail する（ただし再実行失敗時の失敗通知メールや Gmail 配送自体の重複までは永続的に排除できない）。権限レビュー待ち/ハングは代理報告せず `stale`/不明扱い。

## 2. 自己QA結果（変更範囲）
- `python3 -m unittest -v tests/test_ai_completion_gate.py`: **6/6 OK**
  - `test_old_event_ignored_when_main_advances`（旧 event 後に `main` が進展しても新規 event のみ検証して PASS）
  - `test_fail_closed_on_modify_delete_rename_or_bad_before`（旧 event 変更/削除/リネーム・不正/ゼロ/非祖先 `before` SHA を fail closed）
  - `test_source_head_and_handoff_correspondence`（`source_head` 欠落・HANDOFF 記述不一致を拒否）
  - `test_terminal_result_distinction`（`PARTIAL`/`BLOCKED` は `is_complete=False`、`DONE*`/`QA_READY` は `True`）
  - `test_non_terminal_rejected`（`STARTED`/`IN_PROGRESS`/`RUNNING`/空文字を拒否）
  - `test_duplicate_event_id_rerun_and_ci_mismatch_rejected`（重複 `event_id`・`run_attempt=2`・CI `failure` を拒否）
- 実履歴 diff モード検証（`python3 scripts/verify_ai_completion_gate.py --before ecf69a11f87af523e736f1cce28a5def49ed932e --after 4b10a5171679a0ad34617cf2d283aef48b63e516 --events-dir docs/qa/completion-events --repo omuricezombie/household-asset-manager`）: **PASS**（`v0292-final.json` を再照合せず `webhook-smoke-20261227-r1.json` のみ `gate_status: PASS`）

## 3. 未検証事項
- GitHub Actions ランナー上での実際の `push` (`github.event.before` → `github.sha`) による `AI Completion Gate R1` 実行および Gmail Webhook 受信（本作業では指示通り新規 event JSON を push していないため未実行）。

## 4. 次回投入可能な新規 event JSON 例（ChatGPT 側 Notion 準備後用）
ファイル名例: `docs/qa/completion-events/ai-completion-notify-r2.json`

```json
{
  "event_id": "ai-completion-notify-r2-20261227",
  "repo": "omuricezombie/household-asset-manager",
  "task_id": "AI-COMPLETION-NOTIFY-R2",
  "terminal_result": "DONE_SELF_QA",
  "source_branch": "qa/ai-completion-notify-r1",
  "source_head": "<本R2コミットの40桁SHA>",
  "handoff_ref": {
    "branch": "qa/ai-completion-notify-r1",
    "sha": "<本R2コミットの40桁SHA>",
    "path": "docs/qa/AI-COMPLETION-NOTIFY-R2-HANDOFF.md"
  },
  "invariants": {
    "branches": {
      "main": "ed58c91aa4de3101423d5fb4ef3825284fd612b3"
    },
    "tags": {
      "v0.2.92": "ed58c91aa4de3101423d5fb4ef3825284fd612b3"
    }
  },
  "expected_runs": [
    {
      "run_id": 52071939752,
      "workflow_name": "AI Completion Gate R1",
      "branch": "qa/ai-completion-notify-r1",
      "head_sha": "ecf69a11f87af523e736f1cce28a5def49ed932e",
      "expected_conclusion": "success"
    }
  ]
}
```
