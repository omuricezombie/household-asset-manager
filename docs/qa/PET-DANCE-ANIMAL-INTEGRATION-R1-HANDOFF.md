# PET-DANCE-ANIMAL-INTEGRATION-R1-HANDOFF

- `task_id`: `PET-DANCE-ANIMAL-INTEGRATION-R1`
- `status`: `STARTED`
- `updated_at`: `2026-12-28T05:24:00Z`
- `base_main_sha`: `ed58c91aa4de3101423d5fb4ef3825284fd612b3` (`v0.2.92`)
- `rollback_sha`: `edac0c551c68fc41b38678d7edef2ba375afc753` (`v0.2.91`)
- `source_prototype_branch`: `prototype-pet-dance-animal-r1`
- `source_prototype_sha`: `553212452a7ec4203f599a609eca6025f5be2dde`
- `source_prototype_handoff`: `docs/qa/PET-DANCE-ANIMAL-R1-HANDOFF.md`
- `candidate_branch`: `candidate-pet-dance-animal-r1`
- `candidate_version`: `v0.2.93-candidate.1`
- `scope`:
  1. `PET-DANCE-ANIMAL-R1`（`animal:baby` 限定 `dance` Lv4 演出: 開始時正面転換・左ステップ 900ms→右ステップ 900ms→中央 hop 800ms・視覚音符のみ・既存リボン/素材/報酬/保存/他種族 fallback 維持）の本体候補統合。
  2. 追加 UI 改善: 既に成長を保留した場合のみ、成長保留案内・再選択ボタンをお世話ボタン群より下の相棒部屋下部へ移動して目立たなくする（初回成長案内・未選択時は従来通り、新規保存キーなし、再選択挙動・保存値維持）。
  3. 版表示・SW キャッシュ・版付き資産・テスト期待値整合、差分限定 Playwright＋匿名実 IndexedDB 自己 QA、必要回帰確認。
