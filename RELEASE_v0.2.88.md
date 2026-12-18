# v0.2.88 — 相棒のお世話 r12

- 満腹から8時間で50%、14時間で0%。24時間以上の離席後に眠りから起きて喜び、現在の満腹度に戻ります。
- 幼体5種の専用表情。中間体・成体は既存画像を維持。通常睡眠、育成報酬、成長、愛情度、性格、家計集計は従来どおり。
- 相棒ごとの任意設定で時刻を保持。DB名、DB_VERSION 2、schemaVersion 3、11ストアは変更なし。旧版及び旧JSONと互換性を維持。
- 本人代表Human QA合格: v0.2.88-candidate.1 (9344f7e80416d736fd6ca35833931e5537b9b605)。候補CI: https://github.com/omuricezombie/household-asset-manager/actions/runs/50226193094
- 正式化準備は版識別／資産参照とQA期待値・文書のみ更新。正式版CI、main、Pages、Releaseの完了は別途確認。
- rollback: v0.2.86 (e8549f0854be8bd2cb6324d91f219b06fb0892f9)。未採用の財布履歴表示位置候補v0.2.87-candidate.1は含めない。
