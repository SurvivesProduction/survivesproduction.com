#!/bin/bash
# One command: serve a checkout on your Wi-Fi for the iPhone Safari check, with byte-range support for the film.
# Usage: tools/phone-preview.sh [PATH] [PORT]   (PATH defaults to the checkout this script sits in; PORT 8765, next free if busy)
# Starts a server when run: do not run it in a shared session. Stop with Ctrl-C. Unrun when written.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="${1:-$(cd "$HERE/.." && pwd)}"
exec python3 "$HERE/range_server.py" "$ROOT" --port "${2:-8765}"
