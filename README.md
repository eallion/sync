# fork-sync

统一同步所有 fork 与上游更新的控制仓库。每天 UTC 3 点自动跑，也可在 Actions 页手动触发。

## 配置

编辑 `forks.json`，每条一个 fork。`branch` 是要同步的分支，`upstream` 是上游 owner/repo（mirror、hardreset 不需要）。

### mirror — 纯镜像

fast-forward 同步，历史与上游一致；分叉时报错提醒。适合只部署不改代码的 fork。

<details>
<summary>示例</summary>

```json
{ "repo": "eallion/phanpy", "mode": "mirror", "branch": "main" }
```

</details>

### hardreset — 强制覆盖

强制与上游一致，丢弃自己的提交。适合确定不要本地修改、只想和上游一模一样的 fork。

<details>
<summary>示例</summary>

```json
{ "repo": "eallion/phanpy", "mode": "hardreset", "branch": "main" }
```

</details>

### merge — 合并

合并上游更新，保留自己的修改，产生 merge commit。适合长期维护的改版 fork。

<details>
<summary>示例</summary>

```json
{ "repo": "eallion/Sink", "mode": "merge", "branch": "master", "upstream": "miantiao-me/Sink" }
```

</details>

### rebase — 变基

自己的提交重放到上游最新之后，历史成一条直线，强推。适合修改很少、要给上游提 PR 的 fork。

<details>
<summary>示例</summary>

```json
{ "repo": "eallion/Sink", "mode": "rebase", "branch": "master", "upstream": "miantiao-me/Sink" }
```

</details>

### squash — 压缩合并

上游更新压成一个提交合入。持续同步容易重复冲突，不推荐。

<details>
<summary>示例</summary>

```json
{ "repo": "eallion/Sink", "mode": "squash", "branch": "master", "upstream": "miantiao-me/Sink" }
```

</details>

<details>
<summary>完整 forks.json 示例</summary>

```json
[
  { "repo": "eallion/phanpy", "mode": "mirror", "branch": "main" },
  { "repo": "eallion/Sink", "mode": "merge", "branch": "master", "upstream": "miantiao-me/Sink" }
]
```

</details>

## 准备

1. 建 fine-grained PAT，权限选所有目标 fork 的 Contents: Read and write 和 Workflows: Read and write（只给 Contents 不够，同步涉及 `.github/workflows` 的改动会失败）
2. 存到本仓库 Settings > Secrets > Actions，名字 `SYNC_PAT`

冲突或分叉时对应 job 失败，GitHub 发邮件通知，手动解决。
