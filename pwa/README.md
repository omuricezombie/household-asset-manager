# PWA lightweight candidate v0.2.83-candidate.1

This candidate generates a standalone site using the v0.2.82 runtime and the
reviewed shared-image Service Worker. The repository root is the v0.2.82 source
input. The generated directory is the candidate site.

Run from the repository root with Python and Playwright Chromium installed.

```sh
bash pwa/prepare_qa.sh /absolute/path/to/new/ham-preview
python pwa/audit.py /absolute/path/to/new/ham-preview/v0.2.83-candidate.1
python pwa/native_qa.py
python pwa/reentry_qa.py
python pwa/qa.py /absolute/path/to/new/ham-preview
```

The browser tests use loopback origins and synthetic data. The stable snapshots
and the prior candidate inputs are pinned to Git commits. The future generation
is a QA fixture. The image measurements sum cached response bodies and exclude
browser-managed storage overhead. Update timing is specific to the test host.
The CI workflow uploads the generated candidate and QA logs as artifacts.
