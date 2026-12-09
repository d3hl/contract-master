#!/usr/bin/env bash
# orca.yaml scripts.setup: readies a new workspace (local or per-workspace environment).
# contract-master has no third-party Python dependencies, so setup only checks the
# toolchain and byte-compiles the package to catch a broken checkout early.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

command -v git >/dev/null || { echo "setup: git is missing" >&2; exit 1; }
command -v python3 >/dev/null || { echo "setup: python3 is missing" >&2; exit 1; }
python3 - <<'PY'
import sys
if sys.version_info < (3, 9):
    sys.exit(f"setup: python3 >= 3.9 required, found {sys.version.split()[0]}")
print(f"setup: python {sys.version.split()[0]}")
PY
python3 -m compileall -q contract_master tests
echo "setup: ok (run: python3 -m unittest discover -s tests -v)"
