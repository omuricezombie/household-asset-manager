# BOND30-PHASE1-HANDOFF

- `task_id`: `BOND30-PHASE1-IMPL-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-26 16:46:03 JST`
- `base_sha`: `d4458d6117a1357585d0f3d33e00f6007721164f` (`v0.2.89`)
- `branch`: `candidate-bond30-phase1-r1`
- `target_version`: `v0.2.90-candidate.1` (asset query key `0290c1`)

## Scope & Protected Targets
- Scope: 幼体・中間体全5種の採用済み30日記念アクセサリー先行実装（R2素材再利用）、`petBond30V1:<petId>` 保存/UI/描画統合、実IndexedDB自己QA（`v0.2.88`・`v0.2.89` 実往復含む）、SW登録、限定CI追加。
- Protected: `main`, tags, Release, Pages, `v0.2.88` rollback (`6c07f37b66839bb578d3cd87b407aded6dda1f26`), wallet candidate (`c6919ef45586155b35d3ec9c3202629b523c76d7`), existing adult assets, `transfer-ui.js`, existing images, real user data.
- Restrictions: No PR/merge/tag, no Notion access, no new permissions or billing, synthetic data only.

## Next
1. Extract R2 bond30 assets (baby dino R3 WebP strip, 4 baby SVGs, teen 22 RGBA PNG overlays).
2. Implement `petBond30V1:<petId>` logic, UI, baby/teen rendering, SW registration, and limited CI trigger.
3. Run Playwright + real IndexedDB QA (including `v0.2.88`/`v0.2.89` round-trip and animal baby sleep fixed-frame `diff_px == 0`).
4. Commit, push, and update this handoff to `DONE_SELF_QA` / `PARTIAL` / `BLOCKED`.
