"""Public data-plane checks shared by the verification agent and CodeBuild."""
import argparse
import json
import time
from urllib.parse import quote
import requests

PAGES = ("index.html", "services.html", "approach.html", "team.html", "contact.html")

def verify(domain, sha=None, bucket=None, contains=None):
    base = f"https://{domain}"
    checks, details = {}, {}
    def check(name, operation):
        try: checks[name] = bool(operation())
        except (requests.RequestException, ValueError) as exc:
            checks[name] = False
            details[name] = str(exc)
    # requests validates the TLS certificate chain and hostname.
    for page in PAGES:
        check(f"https_{page}", lambda page=page: requests.get(f"{base}/{page}", timeout=20).status_code == 200)
    check("https_redirect", lambda: (
        (r := requests.get(f"http://{domain}/", timeout=20, allow_redirects=False)).status_code in (301, 302, 307, 308)
        and r.headers.get("Location", "").startswith(base)))
    if sha:
        check("release_id", lambda: requests.get(f"{base}/release.json?expected={quote(sha)}", timeout=20).json().get("commit_sha") == sha)
    if bucket:
        check("s3_direct_denied", lambda: requests.get(f"https://{bucket}.s3.us-east-1.amazonaws.com/index.html", timeout=20).status_code == 403)
    check("custom_404", lambda: (
        (r := requests.get(f"{base}/__missing_project6_page__.html", timeout=20)).status_code == 404 and "404" in r.text))
    if contains:
        # Site files are UTF-8. S3 may send text/html without a charset, which
        # makes requests.text default to Latin-1 and corrupt non-ASCII text.
        check("requested_change", lambda: contains in requests.get(base + "/", timeout=20).content.decode("utf-8"))
    return {"checks": checks, "details": details, "expected_sha": sha}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--domain", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--bucket", required=True)
    p.add_argument("--contains")
    p.add_argument("--attempts", type=int, default=1)
    args = p.parse_args()
    for attempt in range(args.attempts):
        result = verify(args.domain, args.sha, args.bucket, args.contains)
        print(json.dumps(result, indent=2), flush=True)
        if result["checks"] and all(result["checks"].values()): return 0
        if attempt + 1 < args.attempts: time.sleep(10)
    return 1

if __name__ == "__main__": raise SystemExit(main())
