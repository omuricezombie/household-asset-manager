"""Read-only release gate for public GitHub Pages: fixed commit, tag, release and bytes."""
import argparse
import hashlib
import json
import re
import sys
import subprocess
from pathlib import Path
import time
import urllib.parse
import urllib.request

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "release-observer-r1", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}: {url}")
            return resp.read()
    except Exception as e:
        raise RuntimeError(f"{url}: {e}") from e

def api(repo, path):
    return json.loads(get(f"https://api.github.com/repos/{repo}/{path}"))

def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)

def compare_bytes(path, expected, actual):
    require(expected == actual, f"byte mismatch: {path}; expected={hashlib.sha256(expected).hexdigest()} actual={hashlib.sha256(actual).hexdigest()}")
    return {"path": path, "bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()}

def observe(repo, sha, tag, origin, files, source=None):
    require(re.fullmatch(r"[0-9a-f]{40}", sha), "expected full commit SHA")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo), "invalid repo")
    require(origin.startswith("https://") and origin.endswith("/"), "expected HTTPS base URL ending /")
    if source:
        actual_sha = subprocess.check_output(['git','-C',source,'rev-parse','HEAD'],text=True).strip()
        require(actual_sha == sha, 'source checkout SHA mismatch')
    main = api(repo, "git/ref/heads/main")["object"]
    require(main["type"]=="commit" and main["sha"]==sha, "main mismatch")
    ref = api(repo, "git/ref/tags/" + urllib.parse.quote(tag, safe=""))["object"]
    for _ in range(5):
        if ref["type"] != "tag":
            break
        ref = api(repo, "git/tags/" + ref["sha"])["object"]
    require(ref["type"]=="commit" and ref["sha"]==sha, "tag target mismatch")
    release = api(repo, "releases/tags/" + urllib.parse.quote(tag, safe=""))
    require(release["tag_name"]==tag and release["draft"] is False and release["prerelease"] is False, "release not final")
    results=[]
    for path in files:
        require(not path.startswith("/") and ".." not in path.split("/") and "?" not in path and "#" not in path, "unsafe file path")
        quoted = urllib.parse.quote(path, safe="/")
        expected = (Path(source) / path).read_bytes() if source else get(f"https://raw.githubusercontent.com/{repo}/{sha}/{quoted}")
        actual = get(origin + quoted + "?release_qa=" + sha[:12])
        results.append(compare_bytes(path, expected, actual))
    return {"status":"PASS","repo":repo,"commit":sha,"tag":tag,"release":release["html_url"],"files":results}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--origin", required=True)
    parser.add_argument('--source', help='local Git checkout at expected SHA (reduces HTTP requests)')
    parser.add_argument("files", nargs="+")
    args=parser.parse_args()
    for attempt in range(1,2):
        try:
            print(json.dumps(observe(args.repo,args.sha,args.tag,args.origin,args.files,args.source),ensure_ascii=False,indent=2))
            return 0
        except Exception as e:
            print(f"attempt {attempt}: {type(e).__name__}: {e}",file=sys.stderr)
    return 1

if __name__=="__main__":
    sys.exit(main())
