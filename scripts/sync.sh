#!/bin/sh
# 用法: sync.sh <fork> <mode> <branch> [upstream]
# mode: mirror | hardreset | merge | rebase | squash
set -eu
FORK="$1"; MODE="$2"; BRANCH="$3"; UPSTREAM="${4:-}"
ORIG_DIR=$(pwd)

RESULT="失败"
UPDATED="false"
DETECTED="false"
OLD=""
NEW=""
COMMITS=""

write_summary() {
  rc=$?
  cd "$ORIG_DIR" 2>/dev/null || true
  if [ "$rc" -ne 0 ]; then
    RESULT="失败"
  fi

  body="### ${FORK} (${MODE}, ${BRANCH})

- 结果: ${RESULT}"
  if [ -n "$OLD" ] && [ -n "$NEW" ] && [ "$OLD" != "$NEW" ]; then
    body="${body}
- 变更: \`$(printf '%s' "$OLD" | cut -c1-7)\` -> \`$(printf '%s' "$NEW" | cut -c1-7)\`"
  fi
  if [ -n "$COMMITS" ]; then
    body="${body}
- 提交:
${COMMITS}"
  fi

  printf '\n%s\n' "$body"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    printf '%s\n\n' "$body" >> "$GITHUB_STEP_SUMMARY"
  fi
  if [ -n "${SYNC_RESULT_FILE:-}" ]; then
    jq -n \
      --arg fork "$FORK" \
      --arg mode "$MODE" \
      --arg branch "$BRANCH" \
      --argjson updated "$UPDATED" \
      --arg result "$RESULT" \
      --arg body "$body" \
      '{fork: $fork, mode: $mode, branch: $branch, updated: $updated, result: $result, body: $body}' \
      > "$SYNC_RESULT_FILE"
  fi
}
trap write_summary EXIT

list_git_commits() {
  range="$1"
  total=$(git rev-list --count --no-merges "$range")
  out=$(git log --pretty='- `%h` %s' --no-merges "$range" | head -n 20 || true)
  printf '%s\n' "$out"
  if [ "$total" -gt 20 ]; then
    printf -- '- ... 另有 %d 个提交\n' "$((total - 20))"
  fi
  return 0
}

case "$MODE" in
  mirror|hardreset)
    UPSTREAM="${UPSTREAM:-$(gh api "repos/$FORK" --jq '.parent.full_name // empty')}"
    OLD=$(gh api "repos/$FORK/git/ref/heads/$BRANCH" --jq '.object.sha' 2>/dev/null || true)
    if [ -n "$UPSTREAM" ]; then
      UPSTREAM_SHA=$(gh api "repos/$UPSTREAM/git/ref/heads/$BRANCH" --jq '.object.sha' 2>/dev/null || true)
      if [ -n "$UPSTREAM_SHA" ]; then
        DETECTED="true"
        if [ -z "$OLD" ]; then
          UPDATED="true"
        elif [ "$OLD" != "$UPSTREAM_SHA" ]; then
          status=$(gh api "repos/$FORK/compare/${UPSTREAM_SHA}...${OLD}" --jq '.status' 2>/dev/null || echo unknown)
          case "$status" in
            ahead|identical) ;;
            *) UPDATED="true" ;;
          esac
        fi
      fi
    fi
    if [ "$MODE" = "mirror" ]; then
      # 纯镜像 fast-forward, 分叉时报错
      gh repo sync "$FORK" -b "$BRANCH"
    else
      # 强制与上游一致, 丢弃自己的提交
      gh repo sync "$FORK" -b "$BRANCH" --force
    fi
    NEW=$(gh api "repos/$FORK/git/ref/heads/$BRANCH" --jq '.object.sha')
    if [ -n "$OLD" ] && [ "$OLD" = "$NEW" ]; then
      echo "已是最新, 无需同步"
      RESULT="已是最新"
      UPDATED="false"
      exit 0
    fi
    if [ "$DETECTED" = "false" ]; then
      UPDATED="true"
    fi
    if [ -n "$OLD" ]; then
      compare=$(gh api "repos/$FORK/compare/${OLD}...${NEW}")
      total=$(printf '%s' "$compare" | jq '.total_commits')
      if [ "$total" -eq 0 ]; then
        COMMITS="- 无新增提交（分支回退）"
      else
        COMMITS=$(printf '%s' "$compare" | jq -r '.commits[:20][] | "- `\(.sha[0:7])` \(.commit.message | split("\n")[0])"')
        if [ "$total" -gt 20 ]; then
          COMMITS="${COMMITS}
- ... 另有 $((total - 20)) 个提交"
        fi
      fi
    fi
    RESULT="已更新"
    exit 0
    ;;
esac

# merge / rebase / squash: 需要 upstream
git clone --branch "$BRANCH" "https://x-access-token:${GH_TOKEN}@github.com/${FORK}.git" work
cd work
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git remote add upstream "https://github.com/${UPSTREAM}.git"
git fetch upstream "$BRANCH"
OLD=$(git rev-parse HEAD)

if git merge-base --is-ancestor "upstream/${BRANCH}" HEAD; then
  echo "已是最新, 无需同步"
  RESULT="已是最新"
  exit 0
fi

UPDATED="true"
BASE=$(git merge-base HEAD "upstream/${BRANCH}")

case "$MODE" in
  merge)
    git merge "upstream/${BRANCH}" --no-edit
    NEW=$(git rev-parse HEAD)
    git push origin "$BRANCH"
    ;;
  rebase)
    git rebase "upstream/${BRANCH}"
    NEW=$(git rev-parse HEAD)
    git push --force-with-lease origin "$BRANCH"
    ;;
  squash)
    git merge --squash "upstream/${BRANCH}"
    git commit -m "Sync upstream $(git rev-parse --short "upstream/${BRANCH}")"
    NEW=$(git rev-parse HEAD)
    git push origin "$BRANCH"
    ;;
  *)
    echo "未知 mode: $MODE" >&2
    exit 1
    ;;
esac

RESULT="已更新"
COMMITS=$(list_git_commits "$BASE..upstream/$BRANCH")
