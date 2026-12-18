#!/bin/bash
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd -P)"
work="$root/.local-test"
userhome="$HOME"
export HOME="$work/agent"
export XDG_DATA_HOME="$HOME/data" XDG_CONFIG_HOME="$HOME/config" XDG_CACHE_HOME="$HOME/cache" XDG_STATE_HOME="$HOME/state" OPENCODE_DISABLE_MODELS_FETCH=true OPENCODE_DISABLE_AUTOUPDATE=true
export TMPDIR="$HOME/tmp/"
mkdir -p "$TMPDIR"
cd "$work/trial"
export OPENCODE_CONFIG_CONTENT="$(cat "$root/benchmarks/sushi/opencode.json")"
exec sandbox-exec -D RUN="$PWD" -D STATE="$HOME" -D USERHOME="$userhome" -f "$root/benchmarks/sushi/agent.sb" opencode "$@"
