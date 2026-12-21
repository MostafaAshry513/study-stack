#!/usr/bin/env bash
# OpenMAIC stack self-healer: starts only services whose ports are down,
# verifies HTTP health, and guards against runaway memory use.
set -u
REPO=/root/OpenMAIC-main
SHIMS=/root/shims
LOGS=/root/openmaic-stack/logs
mkdir -p "$LOGS" "$SHIMS/logs"

port_up() { ss -ltn 2>/dev/null | grep -qE "[:.]$1[[:space:]]"; }
http_ok() { curl -sS -m 5 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$1$2" 2>/dev/null | grep -q '^200$'; }
pid_on_port() { ss -ltnp 2>/dev/null | grep -E "[:.]$1[[:space:]]" | grep -oP 'pid=\K[0-9]+' | head -1; }

start_bg() {
  local name="$1"; local dir="$2"; shift 2
  cd "$dir" || return 1
  setsid nohup "$@" > "$LOGS/$name.log" 2>&1 < /dev/null &
  echo $! > "$LOGS/$name.pid"
  cd - >/dev/null
}

# 1. PostgreSQL
if ! port_up 5432; then
  pg_ctlcluster 16 main start >/dev/null 2>&1 || service postgresql start >/dev/null 2>&1
  sleep 2
fi

# 2. Image shim (8790)
port_up 8790 || start_bg image-shim "$SHIMS/image-shim" /opt/node/bin/node server.mjs
# 3. TTS shim (8801)
port_up 8801 || start_bg edge-tts-shim "$SHIMS/edge-tts-shim" /opt/node/bin/node server.mjs
# 4. Whisper ASR shim (8803)
port_up 8803 || start_bg whisper-asr "$SHIMS" prlimit --as=4294967296 -- python3 -m uvicorn server:app --app-dir "$SHIMS/whisper-asr" --host 127.0.0.1 --port 8803
# 4b. Egyptian TTS service (8805)
port_up 8805 || start_bg egyptian-tts /root/shims python3 -m uvicorn server:app --app-dir /root/shims/egyptian-tts --host 127.0.0.1 --port 8805
# 5. VLM OCR parser shim (8886)
port_up 8886 || start_bg vlm-ocr "$SHIMS" prlimit --as=4294967296 -- python3 -m uvicorn server:app --app-dir "$SHIMS/vlm-ocr" --host 127.0.0.1 --port 8886

# 6. OpenMAIC app (3100)
if ! port_up 3100; then
  cd "$REPO" || exit 1
  setsid nohup /opt/node/bin/node node_modules/next/dist/bin/next start -p 3100 > "$LOGS/app.out.log" 2> "$LOGS/app.err.log" < /dev/null &
  echo $! > "$LOGS/app.pid"
  sleep 4
fi

# 7. Health checks: restart a service whose port is open but HTTP health fails
if port_up 8790 && ! http_ok 8790 /health; then
  p=$(pid_on_port 8790); [ -n "$p" ] && kill "$p" 2>/dev/null; sleep 1
  start_bg image-shim "$SHIMS/image-shim" /opt/node/bin/node server.mjs
fi
if port_up 8801 && ! http_ok 8801 /health; then
  p=$(pid_on_port 8801); [ -n "$p" ] && kill "$p" 2>/dev/null; sleep 1
  start_bg edge-tts-shim "$SHIMS/edge-tts-shim" /opt/node/bin/node server.mjs
fi
if port_up 8803 && ! http_ok 8803 /health; then
  p=$(pid_on_port 8803); [ -n "$p" ] && kill "$p" 2>/dev/null; sleep 1
  start_bg whisper-asr "$SHIMS" prlimit --as=4294967296 -- python3 -m uvicorn server:app --app-dir "$SHIMS/whisper-asr" --host 127.0.0.1 --port 8803
fi
if port_up 8805 && ! http_ok 8805 /health; then
  p=$(pid_on_port 8805); [ -n "$p" ] && kill "$p" 2>/dev/null; sleep 1
  start_bg egyptian-tts /root/shims python3 -m uvicorn server:app --app-dir /root/shims/egyptian-tts --host 127.0.0.1 --port 8805
fi
if port_up 8886 && ! http_ok 8886 /health; then
  p=$(pid_on_port 8886); [ -n "$p" ] && kill "$p" 2>/dev/null; sleep 1
  start_bg vlm-ocr "$SHIMS" prlimit --as=4294967296 -- python3 -m uvicorn server:app --app-dir "$SHIMS/vlm-ocr" --host 127.0.0.1 --port 8886
fi
if port_up 3100 && ! http_ok 3100 /api/health; then
  p=$(pid_on_port 3100); [ -n "$p" ] && kill "$p" 2>/dev/null; sleep 1
  cd "$REPO" || exit 1
  setsid nohup /opt/node/bin/node node_modules/next/dist/bin/next start -p 3100 > "$LOGS/app.out.log" 2> "$LOGS/app.err.log" < /dev/null &
  echo $! > "$LOGS/app.pid"
  sleep 4
fi

# 8. Memory guard: restart the heaviest shims if RSS exceeds ~2.5 GB
for pair in "8803:whisper-asr" "8886:vlm-ocr" "8805:egyptian-tts"; do
  port=${pair%%:*}; name=${pair#*:}
  p=$(pid_on_port "$port")
  if [ -n "$p" ]; then
    rss_mb=$(ps -o rss= -p "$p" 2>/dev/null | awk '{print int($1/1024)}')
    if [ "${rss_mb:-0}" -gt 2560 ] && [ "$name" != "egyptian-tts" ]; then
      echo "memory guard: restarting $name (pid $p, ${rss_mb} MB)" >&2
      kill "$p" 2>/dev/null
    fi
  fi
done

# 9. Status table
printf '%-22s %-6s %-6s %s\n' SERVICE PORT STATUS HEALTH
for pair in "postgres:5432" "verboo-bridge:8787" "image-shim:8790" "edge-tts-shim:8801" "whisper-asr:8803" "egyptian-tts:8805" "vlm-ocr:8886" "openmaic:3100"; do
  svc=${pair%%:*}; port=${pair#*:}
  if port_up "$port"; then st=UP; else st=DOWN; fi
  case "$port" in
    8790|8801|8803|8886) h=$(curl -sS -m 5 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/health" 2>/dev/null || echo 000) ;;
    3100) h=$(curl -sS -m 5 -o /dev/null -w '%{http_code}' "http://127.0.0.1:3100/api/health" 2>/dev/null || echo 000) ;;
    *) h=- ;;
  esac
  printf '%-22s %-6s %-6s %s\n' "$svc" "$port" "$st" "$h"
done
