#!/usr/bin/env python3
import glob
import html
import json
import os
import re
import smtplib
import ssl
import sys
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from pathlib import Path

TEMPLATE_PATH = Path(__file__).with_name("email-template.html")


def esc(value):
    return html.escape(str(value or ""), quote=True)


def short_sha(sha):
    return (sha or "")[:7]


def render_repo_item(item, run_url):
    fork = item.get("fork", "")
    mode = item.get("mode", "")
    branch = item.get("branch", "")
    upstream = item.get("upstream", "")
    old_sha = item.get("old_sha", "")
    new_sha = item.get("new_sha", "")
    commits = item.get("commits") or []
    extra = int(item.get("extra_commits") or 0)
    failed = item.get("result") == "失败"

    status_color = "#cf222e" if failed else "#1a7f37"
    status_text = "同步失败" if failed else "同步成功"

    upstream_html = ""
    if upstream:
        upstream_html = f'''
                    <div style="margin-top:6px;font-size:12px;line-height:18px;color:#656d76;">
                      上游
                      <a href="https://github.com/{esc(upstream)}" style="color:#0969da;text-decoration:none;">{esc(upstream)}</a>
                      <span style="color:#d0d7de;">/</span>
                      <a href="https://github.com/{esc(upstream)}/tree/{esc(branch)}" style="color:#0969da;text-decoration:none;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">{esc(branch)}</a>
                    </div>'''

    range_html = ""
    if old_sha and new_sha and old_sha != new_sha:
        total_commits = len(commits) + extra
        count_label = f"{total_commits} 个新提交" if total_commits else "无新增提交"
        range_html = f'''
                    <div style="margin-top:10px;font-size:12px;line-height:18px;color:#656d76;">
                      <a href="https://github.com/{esc(fork)}/commit/{esc(old_sha)}" style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#656d76;text-decoration:none;">{esc(short_sha(old_sha))}</a>
                      <span style="margin:0 6px;color:#8c959f;">&rarr;</span>
                      <a href="https://github.com/{esc(fork)}/commit/{esc(new_sha)}" style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#0969da;text-decoration:none;">{esc(short_sha(new_sha))}</a>
                      <span style="margin-left:10px;color:#8c959f;">{esc(count_label)}</span>
                    </div>'''

    failure_html = ""
    if failed:
        failure_html = f'''
                    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:10px;background-color:#ffebe9;border:1px solid #ffcecb;border-radius:6px;">
                      <tr>
                        <td style="padding:10px 12px;font-size:13px;line-height:20px;color:#cf222e;">
                          同步失败，请查看
                          <a href="{esc(run_url)}" style="color:#cf222e;text-decoration:underline;">Actions 运行日志</a>
                          获取详细信息。
                        </td>
                      </tr>
                    </table>'''

    commits_html = ""
    if commits:
        commit_repo = upstream or fork
        rows = []
        for idx, commit in enumerate(commits):
            sha = commit.get("sha", "")
            short = commit.get("short") or short_sha(sha)
            subject = commit.get("subject", "")
            border = "border-bottom:1px solid #eaeef2;" if idx < len(commits) - 1 else ""
            rows.append(f'''
                      <tr>
                        <td width="80" style="padding:4px 0;vertical-align:top;{border}">
                          <a href="https://github.com/{esc(commit_repo)}/commit/{esc(sha)}" style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;line-height:20px;color:#0969da;text-decoration:none;">{esc(short)}</a>
                        </td>
                        <td style="padding:4px 0;vertical-align:top;{border}font-size:13px;line-height:20px;color:#1f2328;">
                          {esc(subject)}
                        </td>
                      </tr>''')
        if extra > 0:
            rows.append(f'''
                      <tr>
                        <td colspan="2" style="padding:4px 0;font-size:12px;line-height:18px;color:#8c959f;">
                          另有 {extra} 个提交未显示
                        </td>
                      </tr>''')
        commits_html = f'''
                    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:8px;">
                      {"".join(rows)}
                    </table>'''

    return f'''
          <!-- BEGIN repo item -->
          <tr>
            <td style="padding:0 24px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-top:1px solid #d0d7de;">
                <tr>
                  <td style="padding:16px 0 20px 0;">
                    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                      <tr>
                        <td style="vertical-align:baseline;">
                          <a href="https://github.com/{esc(fork)}" style="font-size:15px;line-height:22px;font-weight:600;color:#0969da;text-decoration:none;">{esc(fork)}</a>
                          <span style="margin-left:8px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;line-height:18px;color:#656d76;">{esc(mode)} · {esc(branch)}</span>
                        </td>
                        <td align="right" style="vertical-align:baseline;font-size:12px;line-height:18px;color:{status_color};white-space:nowrap;">
                          <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background-color:{status_color};vertical-align:middle;margin-right:6px;"></span>{status_text}
                        </td>
                      </tr>
                    </table>
                    {upstream_html}
                    {range_html}
                    {commits_html}
                    {failure_html}
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <!-- END repo item -->'''


def load_results(patterns):
    paths = []
    for pattern in patterns:
        matches = glob.glob(pattern)
        if matches:
            paths.extend(matches)
        elif Path(pattern).is_file():
            paths.append(pattern)

    def sort_key(path):
        match = re.search(r"sync-result-(\d+)\.json$", Path(path).name)
        return (int(match.group(1)) if match else 10**9, str(path))

    items = []
    for path in sorted(dict.fromkeys(paths), key=sort_key):
        with open(path, encoding="utf-8") as f:
            items.append(json.load(f))
    return items


def main():
    patterns = sys.argv[1:] or ["results/sync-result-*.json"]
    items = load_results(patterns)
    if not items:
        print("无同步结果")
        return 0

    updated = [item for item in items if item.get("updated") is True]
    if not updated:
        print("上游无更新，不发送邮件")
        return 0

    total = len(updated)
    failed = sum(1 for item in updated if item.get("result") == "失败")
    ok = total - failed

    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port_raw = os.environ.get("SMTP_PORT", "").strip()
    smtp_security = os.environ.get("SMTP_SECURITY", "").strip().lower()
    smtp_username = os.environ.get("SMTP_USERNAME", "").strip()
    smtp_password = os.environ.get("SMTP_PASSWORD", "")
    mail_from = os.environ.get("MAIL_FROM", "").strip()
    mail_to = os.environ.get("MAIL_TO", "").strip()

    if not smtp_host or not mail_from or not mail_to:
        print("缺少邮件配置：secrets.SMTP_HOST / secrets.MAIL_FROM / secrets.MAIL_TO", file=sys.stderr)
        return 1
    if not smtp_username and smtp_password:
        print("已设置 SMTP_PASSWORD 但缺少 SMTP_USERNAME", file=sys.stderr)
        return 1

    from_name, from_addr = parseaddr(mail_from)
    if not from_addr or "@" not in from_addr:
        print(f"MAIL_FROM 格式无效: {mail_from}", file=sys.stderr)
        return 1

    recipients = []
    for part in mail_to.split(","):
        name, addr = parseaddr(part.strip())
        if addr and "@" in addr:
            recipients.append((name, addr))
    if not recipients:
        print("MAIL_TO 为空或格式无效", file=sys.stderr)
        return 1

    try:
        if smtp_port_raw:
            smtp_port = int(smtp_port_raw)
        else:
            smtp_port = 465 if smtp_security in ("ssl", "smtps") else 587
    except ValueError:
        print(f"SMTP_PORT 无效: {smtp_port_raw}", file=sys.stderr)
        return 1

    if not smtp_security:
        smtp_security = "ssl" if smtp_port == 465 else "starttls"
    if smtp_security in ("ssl", "smtps"):
        use_ssl = True
        use_starttls = False
    elif smtp_security in ("starttls", "tls"):
        use_ssl = False
        use_starttls = True
    elif smtp_security in ("none", "plain"):
        use_ssl = False
        use_starttls = False
    else:
        print(f"SMTP_SECURITY 无效: {smtp_security}（可选 ssl / starttls / none）", file=sys.stderr)
        return 1

    repo_slug = os.environ.get("GITHUB_REPOSITORY") or "eallion/sync"
    run_url = os.environ.get("RUN_URL") or f"https://github.com/{repo_slug}/actions"
    run_time = os.environ.get("RUN_TIME") or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if failed:
        preheader = f"{total} 个仓库有上游更新：{ok} 个同步成功，{failed} 个同步失败。"
    else:
        preheader = f"{total} 个仓库有上游更新：全部同步成功。"

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    repo_items = "\n".join(render_repo_item(item, run_url) for item in updated)
    values = {
        "PREHEADER": esc(preheader),
        "REPO_SLUG": esc(repo_slug),
        "RUN_TIME": esc(run_time),
        "RUN_URL": esc(run_url),
        "TOTAL": str(total),
        "OK": str(ok),
        "FAILED": str(failed),
        "REPO_ITEMS": repo_items,
    }
    html_body = re.sub(
        r"\{\{([A-Z_]+)\}\}",
        lambda match: values.get(match.group(1), match.group(0)),
        template,
    )

    text_lines = [
        "Fork Sync 上游同步报告",
        f"{run_time} · {repo_slug}",
        preheader,
        "",
    ]
    for item in updated:
        body = (item.get("body") or "").strip()
        if body:
            text_lines.append(body)
            text_lines.append("")
    text_lines.append(f"查看运行: {run_url}")
    text_body = "\n".join(text_lines)

    subject = f"[fork-sync] {ok} 成功 / {failed} 失败"
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((from_name, from_addr)) if from_name else from_addr
    message["To"] = ", ".join(
        formataddr((name, addr)) if name else addr for name, addr in recipients
    )
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    to_addrs = [addr for _, addr in recipients]
    context = ssl.create_default_context()
    try:
        if use_ssl:
            client = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=30, context=context)
        else:
            client = smtplib.SMTP(smtp_host, smtp_port, timeout=30)
        with client:
            client.ehlo()
            if use_starttls:
                client.starttls(context=context)
                client.ehlo()
            if smtp_username:
                client.login(smtp_username, smtp_password)
            client.send_message(message, from_addr=from_addr, to_addrs=to_addrs)
        print(f"邮件已通过 SMTP 发送: {len(to_addrs)} 个收件人 via {smtp_host}:{smtp_port}")
    except Exception as error:
        print(f"发送失败: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
