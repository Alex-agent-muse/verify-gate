#!/usr/bin/env python3
"""Verification gate: a claim may be reported only if its evidence excerpt
is found verbatim (whitespace-insensitive) in its source file/URL text.

Usage:
  verify_gate.py check claims.json   # exit 0 all pass, 1 any fail
claims.json: [{"claim": "...", "source": "path-or-url", "excerpt": "原文摘录"}]
Source may be .pdf (pdftotext), .txt/.md/.json/.html, or http(s) URL.
"""
import json, re, subprocess, sys, urllib.request

def norm(s): return re.sub(r"\s+", "", s or "")

def load_source(src):
    if src.startswith(("http://", "https://")):
        req = urllib.request.Request(src, headers={"User-Agent": "verify-gate/1.0"})
        data = urllib.request.urlopen(req, timeout=30).read()
        if src.lower().endswith(".pdf") or data[:4] == b"%PDF":
            p = subprocess.run(["pdftotext", "-", "-"], input=data,
                               capture_output=True)
            return p.stdout.decode("utf-8", "ignore")
        return data.decode("utf-8", "ignore")
    if src.lower().endswith(".pdf"):
        p = subprocess.run(["pdftotext", src, "-"], capture_output=True)
        return p.stdout.decode("utf-8", "ignore")
    with open(src, encoding="utf-8", errors="ignore") as f:
        return f.read()

def main():
    if len(sys.argv) != 3 or sys.argv[1] != "check":
        print(__doc__); return 2
    claims = json.load(open(sys.argv[2], encoding="utf-8"))
    cache, failed = {}, 0
    for i, c in enumerate(claims, 1):
        claim, src, exc = c.get("claim", ""), c.get("source", ""), c.get("excerpt", "")
        if not exc.strip():
            print(f"FAIL #{i} 无摘录: {claim}"); failed += 1; continue
        try:
            if src not in cache: cache[src] = norm(load_source(src))
            ok = norm(exc) in cache[src]
        except Exception as e:
            print(f"FAIL #{i} 来源读不了({e}): {claim}"); failed += 1; continue
        print(f"{'PASS' if ok else 'FAIL 未找到摘录'} #{i}: {claim}")
        failed += 0 if ok else 1
    print(f"结果: {len(claims)-failed}/{len(claims)} 通过")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
