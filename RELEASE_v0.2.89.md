# v0.2.89 — 取引修正（臨時支出・全額／一部立替表示）

- 取引修正画面で臨時支出の操作経路を統一し、全額立替・一部立替の表示と編集挙動を修正。
- 変更対象runtime資産（`db.js`, `app.js`）のみ `?v=0289` へ更新。既存の他資産参照・素材・`transfer-ui.js` は変更なし。
- DB名、DB_VERSION 2、schemaVersion 3、11ストアは変更なし。旧版及び旧JSONと互換性を維持。
- 本人Android Human QA 3/3合格・既存独立QA合格: v0.2.89-candidate.1 (`e2a540d49e7259f5c7f93466c5f327af755742f7`)。候補CI: https://github.com/omuricezombie/household-asset-manager/actions/runs/51587822002
- 正式化準備は版識別／変更済み資産参照とQA期待値・文書のみ更新。mainマージ、tag/Release、Pages反映は別途確認。
- rollback: v0.2.88 (`6c07f37b66839bb578d3cd87b407aded6dda1f26`)。未採用の財布履歴表示位置候補v0.2.87-candidate.1は含めない。
