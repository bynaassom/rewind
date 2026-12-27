#!/usr/bin/env bash
set -euo pipefail
dev=596e445f85573599189dc0a1e71f40a03e3bda2e
base=fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive "$dev" test_profiles.py test_capture_threads.py test_capture_freeze.py test_reconnect.py test_quick_marks.py qa83/test_partial.py engine/test_health_sync.py engine/test_health_reconnect.py | tar -x -C "$tmp"
git archive "$base" engine | tar -x -C "$tmp"
cp -R qa86 "$tmp/"
cd "$tmp"
case "$1" in
  candidate) git apply qa86/candidate.patch; python3 -B qa86/scope.py ;;
  baseline) ;;
  *) exit 2 ;;
esac
if [[ "${2:-}" == bench ]]; then
  python3 -B qa86/bench.py 2
  exit
fi
python3 -B test_capture_threads.py
# The experimental economy profile is invalid on Linux and absent from main.
sed -i "s/'balanced','intra','economy'/'balanced','intra'/;s/5 rejection checks/4 rejection checks/" test_profiles.py
python3 -B test_profiles.py auto
python3 -B test_capture_freeze.py
python3 -B test_reconnect.py
python3 -B test_quick_marks.py
python3 -B qa83/test_partial.py .
python3 -B -m unittest discover -v -s engine -p 'test_health*.py'
