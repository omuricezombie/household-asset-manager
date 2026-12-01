"""Repeat the existing real-browser suites against the actual rollback stable, using synthetic data only."""
from pathlib import Path
import json
STABLE = "532282a7973c95576459f622eda06d556e58a2e2"
# Preserve the historical .58/.59 runs; these additional runs prove .64 directly.
cases = [
    ("tests/qa_advance_idb.py", {
        "bf0ee14b621bed5732aedfac215816585d5d7f84": STABLE,
        "0.2.58": "0.2.64",
        "qa_advance_idb.json": "qa_advance_idb_stable0264.json",
        "qa_advance_csv_evidence.json": "qa_advance_csv_evidence_stable0264.json",
    }),
    ("tests/hq_browser_qa.py", {
        "81a6dab04429c880d74a373d96833627ac4d1234": STABLE,
        "0.2.59": "0.2.64", "v=0259": "v=0264",
        "AI_QA_0265.json": "AI_QA_0265_stable0264.json",
        "cache-diagnostics.json": "cache-diagnostics-stable0264.json",
    }),
]
for name, replacements in cases:
    source = Path(name).read_text()
    for old, new in replacements.items():
        assert old in source, (name, old)
        source = source.replace(old, new)
    print("CURRENT_STABLE_0264", name, STABLE, flush=True)
    exec(compile(source, name, "exec"), {"__name__": "__main__", "__file__": str(Path(name).resolve())})
print("CURRENT_STABLE_0264_ALL_PASS", flush=True)
