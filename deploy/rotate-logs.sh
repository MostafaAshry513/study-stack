#!/usr/bin/env bash
# Rotate shim/stack logs: keep 7 compressed generations.
set -u
for dir in "${OPENMAIC_LOGS:-$HOME/openmaic-stack/logs}" "${OPENMAIC_SHIM_LOGS:-$HOME/study-stack/services/logs}"; do
  [ -d "$dir" ] || continue
  for f in "$dir"/*.log; do
    [ -f "$f" ] || continue
    size=$(stat -c%s "$f" 2>/dev/null || echo 0)
    if [ "$size" -gt 10485760 ]; then
      gz="$f.$(date +%Y%m%d%H%M%S).gz"
      gzip -c "$f" > "$gz" 2>/dev/null || true
      : > "$f"
    fi
  done
  ls -1t "$dir"/*.gz 2>/dev/null | tail -n +8 | xargs -r rm -f
done
