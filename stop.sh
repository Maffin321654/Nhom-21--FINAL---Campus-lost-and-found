#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -d run ]; then
  exit 0
fi
for pidfile in run/*.pid; do
  [ -f "$pidfile" ] || continue
  pid="$(cat "$pidfile")"
  kill "$pid" 2>/dev/null || true
  rm -f "$pidfile"
done
echo "Stopped services listed in run/."
