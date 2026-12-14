#!/usr/bin/env python3
"""Run before `git commit`:  python check_secrets.py   (exit code 1 = a secret-looking value was found)."""
import os
import re
import sys

PATTERNS = {
    "Google/Firebase API key": r"AIza[0-9A-Za-z_\-]{30,}",
    "Telegram bot token": r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b",
    "Private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "DB URL with password": r"postgres(?:ql)?://[^:\s/]+:[^@\s]{3,}@(?!HOST|host|localhost)",
    "32-hex secret": r"(?i)(?:key|secret|token|password)\w*\s*[=:]\s*['\"][0-9a-f]{32,}['\"]",
    "Assigned secret": r"(?i)(?:password|secret|token|api_?key)\s*=\s*['\"][^'\"\s]{12,}['\"]",
}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".vercel"}
SKIP_FILES = {".env.example", "check_secrets.py"}
bad = 0
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in files:
        if f in SKIP_FILES or f.endswith((".png", ".jpg", ".zip", ".pyc", ".db")):
            continue
        path = os.path.join(root, f)
        try:
            text = open(path, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for name, rx in PATTERNS.items():
            for m in re.finditer(rx, text):
                bad += 1
                print("%s:%d  %s  %s..." % (path, text.count("\n", 0, m.start()) + 1, name, m.group(0)[:18]))
if bad:
    print("\n%d possible secret(s). Move them to environment variables." % bad)
    sys.exit(1)
print("OK: no secrets found")
