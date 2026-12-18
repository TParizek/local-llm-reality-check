#!/bin/bash
# Run from a fresh trial directory, with the verified Sushi release under .local-test/bin.
set -euo pipefail
cd "$(dirname "$0")/../.."
work="$PWD/.local-test"
repo=beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw
model="$work/home/.sushi/models/$repo"
if [[ ! -d "$model" || -f "$model/.pull-incomplete" ]]; then
    HOME="$work/home" "$work/bin/sushi" pull "$repo" >"$work/pull.log" 2>&1
fi
mkdir -p "$work/trial"
if [[ -n "$(ls -A "$work/trial" | grep -v '^Dataset$' || true)" ]]; then
    echo "Existing trial detected. Preserve it before a new run." >&2
    exit 1
fi
cp -R Dataset "$work/trial/"
python3 benchmarks/sushi/reference.py >"$work/reference.json"
url=http://127.0.0.1:19417/v1
if curl -s -o /dev/null "$url/models"; then
    echo "Port 19417 already occupied." >&2
    exit 1
fi
HOME="$work/home" "$work/bin/sushi" serve --model "$model" --host 127.0.0.1 --port 19417 \
    --ctx-size 65536 --no-vision --max-concurrent 1 --mtp >"$work/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..300}; do
    kill -0 "$server" || { tail "$work/server.log"; exit 1; }
    if curl -fs --max-time 5 "$url/models" >"$work/models.json"; then break; fi
    sleep 2
done
cat "$work/models.json"
grep -qi deepseek "$work/models.json"
curl -fsS --max-time 900 "$url/chat/completions" -H 'Content-Type: application/json' \
    -d '{"model":"beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw","messages":[{"role":"user","content":"Reply with OK."}],"max_tokens":64}' >"$work/smoke.json"
date +%s >"$work/start"
env -i HOME="$HOME" USER="$USER" PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin" LANG=en_US.UTF-8 bash benchmarks/sushi/agent.sh run --standalone --auto --format json "$(cat prompt.md)" >"$work/events.jsonl" 2>"$work/agent.stderr"
date +%s >"$work/end"
diff -r Dataset "$work/trial/Dataset"
test -s "$work/trial/report.html"
