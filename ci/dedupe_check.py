#!/usr/bin/env python3
"""Dedupe guard for auto-improve: exit 1 (do NOT open a new issue) when an
open 'Autotune ready to bundle' issue already proposes the EXACT same
constants. Reads the report from stdin. Exit 0 = new proposal, open it."""
import json
import re
import subprocess
import sys

REPO = sys.argv[1]
SIG_ROW = re.compile(r"\*\*`[a-z0-9_]+\.py:[A-Za-z_]+`\*\* \| [0-9.]+ \u2192 \*\*[0-9.]+\*\*")

def rows(text):
    return sorted(set(SIG_ROW.findall(text or "")))

mine = rows(sys.stdin.read())
if not mine:
    print("no applied-constants signature found -> open the issue")
    sys.exit(0)

data = json.loads(subprocess.run(
    ["gh", "issue", "list", "--repo", REPO, "--state", "open",
     "--search", "Autotune ready to bundle in:title", "--limit", "50",
     "--json", "number,body"], capture_output=True, text=True).stdout or "[]")

for it in data:
    if rows(it.get("body")) == mine:
        print("DUPLICATE:%d" % it["number"])
        sys.exit(1)

print("NEW PROPOSAL -> open the issue")
sys.exit(0)
