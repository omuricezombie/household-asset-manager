#!/usr/bin/env python3
"""Verify Cloudflare Access blocks unauthenticated GET requests to Wallet 0294c1 fixture R2 Preview URLs.

Does NOT follow redirects and does NOT store any tokens or cookies.
Requires 301/302/303/307/308 with Location pointing to *.cloudflareaccess.com or explicit 401/403.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

HASH_ORIGIN = "https://e6dcdd38.household-asset-manager.pages.dev"
ALIAS_ORIGIN = "https://human-qa-wallet-0294c1-r2.household-asset-manager.pages.dev"

KEY_PATHS = [
    "/",
    "/index.html",
    "/qa-fixture.html",
    "/pet-game.js?v=0293",
    "/transfer-ui.js?v=0294c1",
    "/pet-game.css?v=0293",
    "/pet-illustration.js?v=0293",
    "/db.js?v=0292",
    "/service-worker.js",
    "/manifest.webmanifest",
    "/icon-192.png",
    "/assets/hq-baby/animal-base.webp?v=0280",
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def check_unauth_get(url: str) -> dict:
    req = urllib.request.Request(
        url,
        method="GET",
        headers={"User-Agent": "ham-delivery-access-check/1.0"},
    )
    status = None
    location = ""
    try:
        with OPENER.open(req, timeout=15) as resp:
            status = resp.status
            location = resp.headers.get("Location", "")
    except urllib.error.HTTPError as err:
        status = err.code
        location = err.headers.get("Location", "") if err.headers else ""

    loc_host = urllib.parse.urlparse(location).hostname or ""
    is_access_redirect = (
        status in (301, 302, 303, 307, 308)
        and (loc_host == "cloudflareaccess.com" or loc_host.endswith(".cloudflareaccess.com"))
    )
    is_explicit_deny = status in (401, 403)
    return {
        "url": url,
        "status": status,
        "location_host": loc_host,
        "passed": is_access_redirect or is_explicit_deny,
    }


def main() -> None:
    sw_text = (REPO_ROOT / "service-worker.js").read_text(encoding="utf-8")
    sw_entries = re.findall(r"'([^']+)'", sw_text.split("const FILES=[", 1)[1].split("];", 1)[0])
    norm_files = set()
    for e in sw_entries:
        p = e.split("?", 1)[0].lstrip("./")
        if p == "":
            p = "index.html"
        norm_files.add(p)
    norm_files.add("service-worker.js")
    all_paths = ["/" + p for p in sorted(norm_files)] + ["/qa-fixture.html"]
    assert len(all_paths) == 345, len(all_paths)

    key_results = []
    failures = []
    for origin in (HASH_ORIGIN, ALIAS_ORIGIN):
        for path in KEY_PATHS:
            res = check_unauth_get(origin + path)
            key_results.append(res)
            if not res["passed"]:
                failures.append(res)
            time.sleep(0.02)

    allowlist_status_counts: dict[str, int] = {}
    for origin in (HASH_ORIGIN, ALIAS_ORIGIN):
      for path in all_paths:
        res = check_unauth_get(origin + path)
        key = f"{res['status']}:{res['location_host']}"
        allowlist_status_counts[key] = allowlist_status_counts.get(key, 0) + 1
        if not res["passed"]:
            failures.append(res)
        time.sleep(0.02)

    summary = {
        "hash_origin": HASH_ORIGIN,
        "alias_origin": ALIAS_ORIGIN,
        "key_endpoints_checked": len(key_results),
        "all_packaged_paths_checked": len(all_paths)*2,
        "allowlist_status_counts": allowlist_status_counts,
        "failure_count": len(failures),
        "failures": failures[:10],
        "all_passed": len(failures) == 0,
    }
    out_dir = REPO_ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "cloudflare_wallet_access_verify.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
