# PET-DANCE-ANIMAL-R1-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-28 13:21:30 JST`
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`main` / `v0.2.92`, rollback `v0.2.91` `edac0c551c68fc41b38678d7edef2ba375afc753`)
- `source_design_sha`: `1fb7692224708f3c3d1cdd5d3038e8ab5f160e9a` (`qa/pet-animal-baby-next-r1` / `docs/qa/PET-ANIMAL-BABY-NEXT-R1-HANDOFF.md`)
- `branch`: `prototype-pet-dance-animal-r1`
- `scope`: `animal:baby` 限定の「ダンス（Lv4 / 450pt / play / gain 3）」独立 HTML 試作。本体コード・採用画像・報酬/解放/成長/保存は一切無変更。既存 `animal-base.webp` / `animal-face.webp` / `animal-motion.webp` / 30日リボン / `caringBaby` 正面転換処理を再利用し、左右ステップ・小ジャンプ・表情切替・軽量視覚音符（音声なし）による 2.6 秒（900+900+800ms）演出を試作・検証する。

## Plan
1. `prototype/pet-dance-animal-r1/index.html` と単体埋め込みビルダー `prototype/pet-dance-animal-r1/build_human_qa_standalone.py` を作成する。
2. `prototype/pet-dance-animal-r1/qa_dance_r1.py` による実 Playwright 自己QA（4方向→正面転換、正常完走/短縮、旧汎用 `play` 比較、連打、途中方向/他操作割込、睡眠・起床、`visibilitychange`、`prefers-reduced-motion`、他種族 `yokai:baby` フォールバック、スマホ幅 390px、30日リボン ON/OFF、保護ファイル13件不変、`file://` 単体起動）を実行し比較 PNG を取得・目視確認する。
3. 大容量単体 HTML と QA 証跡 ZIP を既承認 Drive フォルダ `1FUzNujRDlCKGxImSops0f08ikKs_ol_x` に保存し、本 HANDOFF を `DONE_SELF_QA` へ更新して `prototype-pet-dance-animal-r1` へ push する。
4. 固定 R1 HEAD に対する軽量整合性 CI（`qa/pet-dance-animal-r1`）を実行し、既存 `AI Completion Gate R1/R2` の正規 schema に適合する場合のみ `qa/ai-completion-notify-r1` へ terminal event 1件を push する。
