#!/bin/sh
# 用法: sync.sh <fork> <mode> <branch> [upstream]
# mode: mirror | hardreset | merge | rebase | squash
set -eu
FORK="$1"; MODE="$2"; BRANCH="$3"; UPSTREAM="${4:-}"

case "$MODE" in
  mirror)
    # 纯镜像 fast-forward, 分叉时报错
    gh repo sync "$FORK" -b "$BRANCH"
    exit 0
    ;;
  hardreset)
    # 强制与上游一致, 丢弃自己的提交
    gh repo sync "$FORK" -b "$BRANCH" --force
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

if git merge-base --is-ancestor "upstream/${BRANCH}" HEAD; then
  echo "已是最新, 无需同步"
  exit 0
fi

case "$MODE" in
  merge)
    git merge "upstream/${BRANCH}" --no-edit
    git push origin "$BRANCH"
    ;;
  rebase)
    git rebase "upstream/${BRANCH}"
    git push --force-with-lease origin "$BRANCH"
    ;;
  squash)
    git merge --squash "upstream/${BRANCH}"
    git commit -m "Sync upstream $(git rev-parse --short "upstream/${BRANCH}")"
    git push origin "$BRANCH"
    ;;
  *)
    echo "未知 mode: $MODE" >&2
    exit 1
    ;;
esac
