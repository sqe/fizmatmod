#!/usr/bin/env python3
"""Audit the repository for outbound network references in code files.

Allowed: localhost / 127.0.0.1 URLs (the local API) and documentation-only
references in Markdown files. Anything else in code (.py/.ts/.js/.json) fails
the audit, which is what makes the offline guarantee enforceable rather than
aspirational.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE_SUFFIXES = {".py", ".ts", ".js", ".json", ".toml", ".yaml", ".yml"}
URL_RE = re.compile(r"https?://[^\s\"'<>)]+", re.IGNORECASE)
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}


def host_of(url):
    m = re.match(r"https?://([^/:]+)", url)
    return m.group(1) if m else None


def main():
    failures = []
    checked = 0
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in {"node_modules", ".git", "dist", "__pycache__", ".venv"} for part in rel.parts):
            continue
        if path.suffix not in CODE_SUFFIXES:
            continue
        checked += 1
        text = path.read_text(errors="replace")
        for url in URL_RE.findall(text):
            host = host_of(url)
            if host is None:
                continue
            if host.lower() in ALLOWED_HOSTS:
                continue
            # Allow RFC-2606 reserved example hosts in comments/docs only.
            if host.lower().endswith(".invalid") or host.lower() == "example.com":
                continue
            failures.append(f"{rel}: {url}")
    if failures:
        print(f"FAIL: {len(failures)} outbound reference(s) found in code files:")
        for f in failures:
            print(f"  {f}")
        return 1
    print(f"OK: audited {checked} code files, zero outbound references (localhost/127.0.0.1 only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
