#!/usr/bin/env bash
# dispatch.sh - one-line dispatch to an external API model via OpenCode workstation.
# Usage: dispatch.sh <provider/model> <sandbox-dir> <timeout-seconds> <task...>
# Example: dispatch.sh mock/mock-ok sandbox/smoke1 120 "Read input.txt and write result.txt"
# Keys come from environment variables only (see opencode.json {env:...}); never hardcode.
set -u
WS="$(cd "$(dirname "$0")" && pwd)"
OC="${OPENCODE_BIN:-$HOME/workspace/tools/opencode/node_modules/.bin/opencode}"
MODEL="${1:?provider/model}"; SANDBOX="${2:?sandbox dir}"; TIMEOUT="${3:?timeout seconds}"; shift 3
TASK="$*"
mkdir -p "$WS/$SANDBOX" "$WS/logs"
LOG="$WS/logs/$(date +%Y%m%d-%H%M%S)-$(echo "$MODEL" | tr '/' '_').jsonl"
cp "$WS/opencode.json" "$WS/$SANDBOX/opencode.json"
cd "$WS/$SANDBOX" || exit 2
START=$(date +%s)
timeout --signal=TERM --kill-after=10 "$TIMEOUT" "$OC" run --auto --format json \
  -m "$MODEL" --dir "$WS/$SANDBOX" "$TASK" < /dev/null > "$LOG" 2>&1
CODE=$?
END=$(date +%s)
echo "exit=$CODE elapsed=$((END-START))s log=$LOG"
exit $CODE
