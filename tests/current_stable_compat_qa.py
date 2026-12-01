"""Repeat the existing real-browser suites against the actual rollback stable, using synthetic data only."""
from pathlib import Path
import json
STABLE = "b5203d8cfcd0804dbab106fc031d890a66f8302e"
# Preserve the historical .58/.59 runs; these additional runs prove .63 directly.
cases = [
    ("tests/qa_advance_idb.py", {
        "bf0ee14b621bed5732aedfac215816585d5d7f84": STABLE,
        "0.2.58": "0.2.63",
        "qa_advance_idb.json": "qa_advance_idb_stable0263.json",
        "qa_advance_csv_evidence.json": "qa_advance_csv_evidence_stable0263.json",
    }),
    ("tests/hq_browser_qa.py", {
        "81a6dab04429c880d74a373d96833627ac4d1234": STABLE,
        "0.2.59": "0.2.63", "v=0259": "v=0263",
        "AI_QA_0264.json": "AI_QA_0264_stable0263.json",
        "cache-diagnostics.json": "cache-diagnostics-stable0263.json",
    }),
]
for name, replacements in cases:
    source = Path(name).read_text()
    for old, new in replacements.items():
        assert old in source, (name, old)
        source = source.replace(old, new)
    print("CURRENT_STABLE_0263", name, STABLE, flush=True)
    exec(compile(source, name, "exec"), {"__name__": "__main__", "__file__": str(Path(name).resolve())})
print("CURRENT_STABLE_0263_ALL_PASS", flush=True)
