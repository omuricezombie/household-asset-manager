# PET-MEAL-ANIMAL-INTEGRATION-R2

Status: PREPARED, not delegated or implemented.
Base: a72284ed4f357b1514f773449c99c68805b14a8c (stable v0.2.94). Existing candidate diverged 13 ahead / 59 behind; do not merge it.
Approved standalone: 2a104ac9b679eb5504d94fcbfe830a16df4b4a39, qa/pet-meal-compare-r2.html, SHA256 6763b818a0a892977aa9cadb20bc22e8c6a3d6af03db7deaa5ffae12ef2bdb9b. Independent HANDOFF 53fd69daf60ae802fc2612b89471593500e19648. Human QA accepted 2026-12-30.

Implement only animal:baby presentation: reuse exact R2 SVG and official assets, 700ms preview, meal 3 bites bone retained until cleanup, snack 2 bites and existing flower/hop/face, fruit 3 bites. Other species/stages and feast unchanged. Preserve reward, gain, care persistence, growth, unlock, mealSleepOwner, DB/schema and existing sleep queue semantics. Reuse existing lifecycle and cancel timers/masks on lock, hidden, disable, growth change, data replacement, screen exit. Avoid duplicate drawing. Align version and SW cache only with actual code changes.

QA: real Chromium normal/reduced motion, 3 foods, directions, rapid input, cancellation, sleep/wake, lifecycle cleanup, home/room consistency, non-target fallback, IDB save/reload and unchanged reward counts, SW/offline, existing regression suites. Separate simulated visibility from actual OS. No main/tag/release/production changes. Self QA then independent technical QA then Human QA; no promotion without approval. Record fixed HEAD, CI, HANDOFF and completion event once. No duplicate delegation.
