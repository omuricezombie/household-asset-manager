#!/usr/bin/env python3
"""Verify Cloudflare Access blocks unauthenticated GET requests to Preview URLs.

Does NOT follow redirects and does NOT store any tokens or cookies.
Requires either:
- 301/302/303/307/308 with Location pointing to *.cloudflareaccess.com
- explicit 401/403
Generic 404, 200, timeouts, or non-Access errors are treated as FAIL.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

HASH_ORIGIN = "https://3c7e30f0.household-asset-manager.pages.dev"
ALIAS_ORIGIN = "https://human-qa-pet-dance-animal-r1.household-asset-manager.pages.dev"

KEY_PATHS = [
    "/",
    "/index.html",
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
    passed = is_access_redirect or is_explicit_deny
    return {
        "url": url,
        "status": status,
        "location_host": loc_host,
        "passed": passed,
    }


def main() -> None:
    results = []
    failures = []

    for origin in (HASH_ORIGIN, ALIAS_ORIGIN):
        for path in KEY_PATHS:
            res = check_unauth_get(origin + path)
            results.append(res)
            if not res["passed"]:
                failures.append(res)
            time.sleep(0.05)

    summary = {
        "hash_origin": HASH_ORIGIN,
        "alias_origin": ALIAS_ORIGIN,
        "endpoints_checked": len(results),
        "results": results,
        "failure_count": len(failures),
        "failures": failures,
        "all_passed": len(failures) == 0,
    }
    out_dir = REPO_ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "cloudflare_access_verify.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
