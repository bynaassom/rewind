#!/usr/bin/env bash
set -euo pipefail
dev=0e20fb7991fd7c962e111b9af7e07a9934b4bb89
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R engine qa85 "$tmp/"
git archive "$dev" qa84/sync.py qa84/edges.py qa83/test_partial.py test_reconnect.py test_quick_marks.py engine/test_health_sync.py engine/test_health_reconnect.py | tar -x -C "$tmp"
cd "$tmp"
sed '/^with TemporaryDirectory() as tmp:/,$d' qa84/sync.py > qa85/signals.py
grep -q '^def measure(' qa85/signals.py
if [[ "$1" == errors ]]; then
    python3 -B qa85/errors.py
elif [[ "$1" == regressions ]]; then
    python3 -B qa84/edges.py
    python3 -B qa84/sync.py
    python3 -B qa83/test_partial.py .
    python3 -B test_reconnect.py
    python3 -B test_quick_marks.py
    python3 -B -m unittest discover -v -s engine -p 'test_health*.py'
else
    exit 2
fi
