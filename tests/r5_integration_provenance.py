"""Verify the exact approved r5 runtime delta from the stable baseline."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / 'tests/r5_integration_provenance.json').read_text())
runtime_sha256 = manifest['runtime_sha256']
changed = subprocess.check_output(
    ['git', 'diff', '--name-only', '-z', manifest['base_commit'], 'HEAD'],
    cwd=root,
).decode().split('\0')
# The separately verified PWA generator lives outside the stable runtime.
runtime_paths = {
    path for path in changed if path and not path.startswith(('tests/', '.github/', 'pwa/'))
}
assert runtime_paths == runtime_sha256.keys(), sorted(runtime_paths ^ runtime_sha256.keys())
for path, digest in runtime_sha256.items():
    raw = (root / path).read_bytes()
    if path in manifest['release_sha256']:
        assert hashlib.sha256(raw).hexdigest() == manifest['release_sha256'][path], path
        raw = raw.replace(b'0.2.82', b'0.2.82-candidate.1').replace(b'0282', b'0282c1')
    assert hashlib.sha256(raw).hexdigest() == digest, path
print(f'R5 integration runtime files verified: {len(runtime_paths)}')
