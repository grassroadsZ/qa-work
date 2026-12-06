#!/usr/bin/env bash
# 推前评审包生成器：汇总当前分支相对 base 分支的提交、门禁与 Diff，
# 写入 docs/deliveries/，供评审人阅读；生成后请自行 git add/commit 再 push。
#
# 用法（在仓库根目录执行）：
#   bash scripts/review_packet.sh                  # 对比 main..HEAD，输出到 docs/deliveries/review-packet-<分支>.md
#   bash scripts/review_packet.sh --base main --output docs/deliveries/review-packet-phase-2a.md
#   bash scripts/review_packet.sh --help
#
# 约定：
# - 不自动 git add / commit / push：评审包本身要进本次推送，必须由人确认内容后再提交。
# - 第 2 节的 Ruff 与 pytest 失败不会让脚本直接退出，失败输出会原样写入评审包，
#   由评审人判断是否继续推送；第 1/3/4 节的 git 命令失败则脚本退出并报错。
# - 第 4 节排除 uv.lock、tests/fixtures/*、docs/deliveries/evidence/*，以及本次生成的评审包自身。
set -euo pipefail

BASE="main"
OUTPUT=""
BRANCH=""

usage() {
  sed -n '2,12p' "$0"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --base)
      BASE="${2:?--base 需要一个分支名}"; shift 2 ;;
    --output)
      OUTPUT="${2:?--output 需要一个路径}"; shift 2 ;;
    --branch)
      BRANCH="${2:?--branch 需要一个分支名}"; shift 2 ;;
    --help|-h)
      usage; exit 0 ;;
    *)
      echo "未知参数: $1" >&2; usage >&2; exit 2 ;;
  esac
done

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

if ! git rev-parse --verify --quiet "$BASE" >/dev/null; then
  echo "错误: 对比基准分支不存在: $BASE（请先 git fetch，或用 --base 指定已存在的分支）" >&2
  exit 1
fi

CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
BRANCH="${BRANCH:-$CURRENT_BRANCH}"
SAFE_BRANCH="${BRANCH//\//-}"
OUTPUT="${OUTPUT:-docs/deliveries/review-packet-${SAFE_BRANCH}.md}"
HEAD_SHA="$(git rev-parse HEAD)"
GENERATED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

mkdir -p "$(dirname "$OUTPUT")"

# 找到可用的 ruff / pytest：优先用项目 venv，其次用 PATH 上的命令。
RUFF_CMD=""
if [[ -x .venv/bin/ruff ]]; then RUFF_CMD=".venv/bin/ruff check .";
elif command -v ruff >/dev/null 2>&1; then RUFF_CMD="ruff check ."; fi
PYTEST_CMD=""
if [[ -x .venv/bin/pytest ]]; then PYTEST_CMD=".venv/bin/pytest -q";
elif command -v pytest >/dev/null 2>&1; then PYTEST_CMD="pytest -q"; fi

{
  echo "# Review Packet: ${BRANCH}"
  echo ""
  echo "- 对比范围: \`${BASE}..HEAD\`"
  echo "- 分支: \`${BRANCH}\`"
  echo "- HEAD: \`${HEAD_SHA}\`"
  echo "- 生成时间: ${GENERATED_AT}"
  echo ""
  echo "## 1. Git Log"
  echo ""
  echo '```'
  git log "${BASE}..HEAD" --stat --pretty=format:"%h %s (%ad)" --date=short
  echo '```'
  echo ""
  echo "## 2. Ruff & Pytest"
  echo ""
  echo '```'
  if [[ -n "$RUFF_CMD" ]]; then
    echo "\$ $RUFF_CMD"
    # 门禁失败也要把输出写进包里，不在此处退出。
    set +e; $RUFF_CMD 2>&1; echo "ruff 退出码: $?"; set -e
  else
    echo "未找到 ruff（.venv/bin/ruff 与 PATH 均无），请先执行 uv sync --extra dev --extra mcp"
  fi
  if [[ -n "$PYTEST_CMD" ]]; then
    echo "\$ $PYTEST_CMD"
    set +e; $PYTEST_CMD 2>&1; echo "pytest 退出码: $?"; set -e
  else
    echo "未找到 pytest（.venv/bin/pytest 与 PATH 均无），请先执行 uv sync --extra dev --extra mcp"
  fi
  echo '```'
  echo ""
  echo "## 3. Diff Stat"
  echo ""
  echo '```'
  git diff "${BASE}...HEAD" --stat
  echo '```'
  echo ""
  echo "## 4. Core Diff (排除测试夹具与锁文件)"
  echo ""
  echo '```diff'
  git diff "${BASE}...HEAD" -- . \
    ':!uv.lock' ':!tests/fixtures/*' ':!docs/deliveries/evidence/*' \
    ":!${OUTPUT}"
  echo '```'
} > "$OUTPUT"

echo "评审包已生成: $OUTPUT"
echo "请检查内容，确认无误后执行: git add $OUTPUT && git commit -m 'docs(评审): 更新评审包' && git push"
