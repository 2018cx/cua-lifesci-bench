#!/usr/bin/env bash
# Run cua-agent with no practical step cap and a wall-clock limit (default 3 hours).
set -euo pipefail
cd "$(dirname "$0")/.."
TASK="${1:-tasks/paper-bio/vs-fixed-budget-benchmark}"
MODEL="${MODEL:-openai/deepseek-v4-1-flash-1214-261214}"
LIMIT="${CUA_AGENT_TIME_LIMIT_S:-10800}"
MAX_STEPS="${MAX_STEPS:-1000000}"
KEY=$(.venv/bin/python - <<'PY'
import yaml
cfg = yaml.safe_load(open('/Users/max/.minimax/config.yaml'))
def find(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == 'doubao-seed-evolving' and isinstance(v, dict):
                return v
            r = find(v)
            if r:
                return r
    elif isinstance(o, list):
        for x in o:
            r = find(x)
            if r:
                return r
    return None
v = find(cfg) or {}
print((v.get('options') or {}).get('apiKey') or '')
PY
)
if [ -z "$KEY" ]; then echo "missing doubao-seed-evolving apiKey"; exit 1; fi
export OPENAI_API_KEY="$KEY"
export OPENAI_API_BASE="${OPENAI_API_BASE:-https://ark.cn-beijing.volces.com/api/v3}"
export CUA_AGENT_TIME_LIMIT_S="$LIMIT"
echo "[run_cua_agent_time_limited] task=$TASK model=$MODEL time_limit_s=$LIMIT max_steps=$MAX_STEPS"
exec .venv/bin/cb run "$TASK" --agent cua-agent --model "$MODEL" --max-steps "$MAX_STEPS" --runtime runc