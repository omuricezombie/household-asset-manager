#!/usr/bin/env python3
"""Build a self-contained single-file Human QA HTML from R2 with all assets inlined as data URIs."""
import base64
import hashlib
import json
import mimetypes
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTO_HTML = Path(__file__).resolve().parent / "index.html"
DEFAULT_OUT = REPO_ROOT / "artifacts" / "pet-snack-animal-r2-human-qa.html"

MIME_MAP = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def to_data_uri(asset_rel: str) -> str:
    clean = asset_rel.split("?", 1)[0].lstrip("./")
    p = REPO_ROOT / clean
    if not p.is_file():
        raise FileNotFoundError(f"Missing asset: {clean}")
    mime = MIME_MAP.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def inline_css_urls(css_text: str) -> str:
    def repl(m: re.Match) -> str:
        raw = m.group(1).strip().strip("'\"")
        if raw.startswith("data:") or raw.startswith("http"):
            return m.group(0)
        if "assets/" in raw:
            idx = raw.index("assets/")
            return f"url('{to_data_uri(raw[idx:])}')"
        return m.group(0)

    return re.sub(r"url\(([^)]+)\)", repl, css_text)


def main():
    out_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_OUT
    out_path.parent.mkdir(parents=True, exist_ok=True)

    html = PROTO_HTML.read_text(encoding="utf-8")

    # Remove <base href="../../">
    html = re.sub(r'<base\s+href="[^"]*"\s*/?>\s*', "", html)

    # Inline all <link rel="stylesheet" href="...">
    def repl_css(m: re.Match) -> str:
        href = m.group(1).split("?", 1)[0]
        css_path = REPO_ROOT / href
        css_text = inline_css_urls(css_path.read_text(encoding="utf-8"))
        return f"<style data-source=\"{href}\">\n{css_text}\n</style>"

    html = re.sub(r'<link\s+rel="stylesheet"\s+href="([^"]+)"\s*/?>', repl_css, html)

    # Prepare embedded dynamic asset map for pet-illustration.js & BOND30_BABY_SRC
    dynamic_assets = {}
    for sp in ("animal", "yokai"):
        for k in ("base", "face", "motion", "food"):
            rel = f"assets/hq-baby/{sp}-{k}.webp"
            dynamic_assets[rel] = to_data_uri(rel)
        bond_rel = f"assets/bond30/baby-{sp}.svg"
        dynamic_assets[bond_rel] = to_data_uri(bond_rel)

    # Inline <script src="pet-illustration.js?v=0280"></script>
    ill_js = (REPO_ROOT / "pet-illustration.js").read_text(encoding="utf-8")
    # Patch pet-illustration.js dynamic URL builder to resolve via __INLINE_ASSETS__
    ill_js = ill_js.replace(
        "url(assets/hq-baby/'+type+'-'+k+'.webp?v=0280)",
        "url('+(window.__INLINE_ASSETS__['assets/hq-baby/'+type+'-'+k+'.webp']||'')+')",
    )
    # Also neutralize growth URL if ever called so zero external requests occur
    ill_js = ill_js.replace(
        "url(assets/hq-growth/'+type+'-'+stage+'.webp?v=0280)",
        "none",
    )

    assets_json = json.dumps(dynamic_assets, ensure_ascii=True)
    inline_script = (
        f"<script>window.__INLINE_ASSETS__ = {assets_json};</script>\n"
        f"<script data-source=\"pet-illustration.js\">\n{ill_js}\n</script>"
    )
    html = re.sub(r'<script\s+src="pet-illustration\.js[^"]*"></script>', lambda _: inline_script, html)

    # Patch BOND30_BABY_SRC in prototype script to use __INLINE_ASSETS__
    html = html.replace(
        "animal: 'assets/bond30/baby-animal.svg?v=0290',\n    yokai: 'assets/bond30/baby-yokai.svg?v=0290'",
        "animal: window.__INLINE_ASSETS__['assets/bond30/baby-animal.svg'],\n    yokai: window.__INLINE_ASSETS__['assets/bond30/baby-yokai.svg']",
    )

    # Sanity check: ensure no remaining un-inlined assets/ URLs
    leftover = re.findall(r"assets/[a-zA-Z0-9_./-]+", html)
    # Filter out keys inside __INLINE_ASSETS__ / lookup strings
    bad = [x for x in leftover if x != "assets/hq-baby/" and not any(x.startswith(k) for k in dynamic_assets)]
    assert not bad, f"Un-inlined asset references remain: {bad}"

    out_path.write_text(html, encoding="utf-8")
    b = out_path.read_bytes()
    sha = hashlib.sha256(b).hexdigest()
    print(json.dumps({
        "output": str(out_path),
        "bytes": len(b),
        "sha256": sha,
        "embedded_dynamic_assets": len(dynamic_assets),
    }, indent=2))


if __name__ == "__main__":
    main()
