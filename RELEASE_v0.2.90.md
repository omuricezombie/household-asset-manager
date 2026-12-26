# v0.2.90 — 相棒30日交流ごほうび（第1段階：幼体・中間体アクセサリ）

- 累計交流30日以上で幼体・中間体向けの30日交流記念アクセサリを解放し、装着ON/OFFを保存・ホーム/相棒部屋で同期表示（成体向け表示は準備中・未採用、既存成体表示と7日ボール色特典を維持）。
- 変更対象runtime資産（`db.js`, `pet-game.js`, `pet-teen.js`, `pet-bond30.css`, `assets/bond30/*` 28資産）のみ `?v=0290` へ更新。`app.js` (`0289`)・`styles.css` (`0288`)・他資産参照・`transfer-ui.js`・既存画像は変更なし。
- DB名（`householdAssetManagerDB_v2`）、DB_VERSION 2、schemaVersion 3、11ストア、backupFormatVersion 1 は変更なし。`petBond30V1:<petId>` のみ追加し、旧版及び旧JSONと互換性を維持。
- 候補 `v0.2.90-candidate.1` (`06158c874c9520738cae53d96dfacedaca966d31`, アプリ実装 `f1a8d5ecf19b91913c6a131e589dbe9ba2754bb6`) で独立技術QA（73/73・164/164）、全3CI（Pet `51924791852` / HQ `51924791889` / 財布 `51923760211`）、本人Android代表Human QA合格済み。
- 正式化準備は版数 `0.2.90`／`0290`・CIトリガー・QA期待値・文書のみ更新。`main` マージ、tag/Release、Pages反映は別途確認。
- rollback: v0.2.89 (`d4458d6117a1357585d0f3d33e00f6007721164f`) / v0.2.88 (`6c07f37b66839bb578d3cd87b407aded6dda1f26`)。未採用の財布履歴表示位置候補やAndroid検証専用HTMLは含めない。
