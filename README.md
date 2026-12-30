# fork-sync

自动将 fork 与上游仓库同步。每天 UTC 3 点运行，也可在 Actions 页面手动触发。

## 配置

编辑 `forks.json`，每个元素对应一个 fork：

| 字段 | 说明 |
| --- | --- |
| `repo` | 要同步的 fork，`owner/repo` |
| `mode` | 同步方式，见下表 |
| `branch` | 要同步的分支 |
| `upstream` | 上游仓库 `owner/repo`，`merge`、`rebase`、`squash` 必填 |

### 同步方式

| mode | 行为 | 适用场景 |
| --- | --- | --- |
| `mirror` | fast-forward 同步，与上游历史一致，分叉时报错 | 只部署、不改代码 |
| `hardreset` | 强制与上游一致，丢弃本地提交 | 不需要任何本地修改 |
| `merge` | 合并上游，保留本地修改，产生 merge commit | 长期维护的改版 fork |
| `rebase` | 将本地提交变基到上游最新之后，强推 | 修改很少、准备向上游提 PR |
| `squash` | 将上游更新压缩为一个提交合入 | 不推荐，持续同步易重复冲突 |

<details>
<summary>配置示例</summary>

```json
[
  { "repo": "eallion/phanpy", "mode": "mirror", "branch": "main" },
  { "repo": "eallion/cover-paint", "mode": "merge", "branch": "main", "upstream": "youngle316/cover-paint" },
  { "repo": "eallion/Sink", "mode": "rebase", "branch": "master", "upstream": "miantiao-me/Sink" }
]
```

</details>

## 准备

1. 创建 fine-grained PAT，需授予所有目标 fork 以下权限：
   - Contents: Read and write
   - Workflows: Read and write（仅给 Contents 不够，同步包含 `.github/workflows` 的改动会失败）
2. 在仓库 Settings > Secrets > Actions 中添加 secret：`SYNC_PAT`。
3. 发送邮件使用标准 SMTP，可接入任意支持 SMTP 的服务商。以下配置全部在仓库 Settings > Secrets > Actions 中添加 secret：
   - `SMTP_HOST`：SMTP 服务器，如 `smtp.example.com`
   - `SMTP_PORT`（可选）：默认 `587`
   - `SMTP_SECURITY`（可选）：`ssl` / `starttls` / `none`；留空或不创建时自动判断：`SMTP_PORT=465` 使用 SSL，其余情况使用 `starttls`
   - `SMTP_USERNAME`：SMTP 登录用户名，不需要认证时留空或不创建
   - `SMTP_PASSWORD`：SMTP 登录密码或授权码，不需要认证时留空或不创建
   - `MAIL_FROM`：发件地址，如 `fork-sync <sync@example.com>`
   - `MAIL_TO`：收件地址，多个用逗号分隔

   如果 SMTP 服务器不支持 TLS（例如 25 端口的本地中继），必须显式设置 `SMTP_SECURITY=none`；留空会按自动规则使用 `starttls`，不会关闭加密。

## 运行结果

每次运行后，Actions 运行摘要页会列出各 fork 的同步结果、commit 范围及新增提交列表。

有上游更新时，无论同步成功还是失败，都会发送一封 HTML 汇总邮件，模板见 `scripts/email-template.html`；上游无更新时不发送邮件。

同步完成但发生冲突或分叉时，对应 job 会失败并触发 GitHub 邮件通知，需手动解决。
