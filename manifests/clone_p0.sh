#!/usr/bin/env bash
# P0 shallow clones for LifeSci-CUA-Bench (plan section 2.2).
# WindowsAgentArena already exists in refs and is skipped.
set -u
REPOS=/Users/max/codebase/rsi/env-synthesis-refs/repos
LOG=/Users/max/codebase/rsi/cua-lifesci-bench/manifests/clone_p0.log
: > "$LOG"
clone_one() {
  local slug="$1"
  local dst="$REPOS/${slug//\//__}"
  if [ -d "$dst/.git" ]; then
    echo "SKIP $slug (exists)" | tee -a "$LOG"
    return 0
  fi
  for attempt in 1 2 3; do
    echo "CLONE $slug attempt $attempt" | tee -a "$LOG"
    GIT_TERMINAL_PROMPT=0 git clone --depth 1 --single-branch \
      "https://github.com/${slug}.git" "$dst" >>"$LOG" 2>&1 && {
      echo "OK $slug $(git -C "$dst" rev-parse HEAD)" | tee -a "$LOG"
      return 0
    }
    rm -rf "$dst"
    sleep 2
  done
  echo "FAIL $slug" | tee -a "$LOG"
  return 1
}
for slug in \
  TheAgentCompany/TheAgentCompany \
  Jia7878/MedCUA-BenchMark \
  likaixin2000/ScreenSpot-Pro-GUI-Grounding \
  MatrAIx-ai/PersonaCUABench \
  Tencent/CUARewardBench ; do
  clone_one "$slug"
done
echo ALL_DONE | tee -a "$LOG"
