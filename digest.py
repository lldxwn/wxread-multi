# digest.py 汇总通知（notify.mode=digest）：收集各账号事件，过滤后合并为一条推送
import json
import logging
import os
import re
from pathlib import Path

from config import load_document_from_env
from log_utils import setup_logging
from push import create_notifier
from version import __version__

LEVEL_ICON = {"error": "❌", "warning": "⚠️", "success": "✅"}
LEVEL_LABEL = {"error": "失败", "warning": "提醒", "success": "成功"}
LEVEL_ORDER = ("error", "warning", "success")


def _account_sort_key(name):
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def load_events(directory):
    """读取事件目录中的所有账号事件文件。"""
    events = []
    path = Path(directory)
    if not path.is_dir():
        logging.info("通知事件目录不存在：%s", directory)
        return events

    for file in sorted(path.glob("*.json")):
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logging.warning("忽略无法读取的事件文件 %s：%s", file.name, type(exc).__name__)
            continue
        if not isinstance(data, dict):
            logging.warning("忽略格式不正确的事件文件 %s", file.name)
            continue
        account = data.get("account")
        level = data.get("level")
        message = data.get("message")
        if (
            not isinstance(account, str)
            or not account
            or level not in LEVEL_ICON
            or not isinstance(message, str)
        ):
            logging.warning("忽略格式不正确的事件文件 %s", file.name)
            continue
        events.append({"account": account, "level": level, "message": message})
    return events


def filter_events(events, notify):
    selected = [
        event
        for event in events
        if notify.account_selected(event["account"]) and notify.level_selected(event["level"])
    ]
    selected.sort(key=lambda event: _account_sort_key(event["account"]))
    return selected


def expected_accounts():
    """digest Job 中由 workflow 传入本轮应运行的账号（带引号、逗号分隔）；本地运行为空。"""
    raw = (os.getenv("EXPECTED_ACCOUNTS") or "").strip()
    names = [part.strip().strip('"').strip() for part in raw.split(",")]
    return [name for name in names if name]


def add_missing_events(events, expected):
    """为未收到事件文件的账号补入失败事件，返回缺失账号列表。"""
    seen = {event["account"] for event in events}
    missing = [name for name in expected if name not in seen]
    for name in missing:
        events.append(
            {
                "account": name,
                "level": "error",
                "message": (
                    "未收到该账号的运行事件：对应 Job 可能被跳过、提前失败，"
                    "或事件 artifact 上传失败。"
                ),
            }
        )
    return missing


def _message_lines(message):
    lines = [line.strip() for line in str(message).splitlines() if line.strip()]
    return lines or ["（无详情）"]


def _grouped(included):
    return [
        (level, [event for event in included if event["level"] == level])
        for level in LEVEL_ORDER
        if any(event["level"] == level for event in included)
    ]


def _summary_title(counts):
    """通知标题用的紧凑计数：1失败 1提醒 1成功（无空格）"""
    return " ".join(
        f"{counts[level]}{LEVEL_LABEL[level]}"
        for level in LEVEL_ORDER
        if counts[level]
    )


def _summary_badges(counts):
    """正文顶部带图标的计数：❌ 1 失败 · ⚠️ 1 提醒 · ✅ 1 成功"""
    return " · ".join(
        f"{LEVEL_ICON[level]} {counts[level]} {LEVEL_LABEL[level]}"
        for level in LEVEL_ORDER
        if counts[level]
    )


def _markdown_item(event):
    lines = _message_lines(event["message"])
    item_lines = [f"- **`{event['account']}`**　{lines[0]}"]
    item_lines += [f"  {line}" for line in lines[1:]]
    # 行尾两个空格 + 续行缩进：保持列表结构，同时让多行内容各自换行
    return "  \n".join(item_lines)


def _render_markdown(included, counts):
    lines = [f"> **本轮汇总**　{_summary_badges(counts)}"]
    for level, group in _grouped(included):
        lines += [
            "",
            "---",
            "",
            f"### {LEVEL_ICON[level]} {LEVEL_LABEL[level]}（{len(group)}）",
            "",
        ]
        lines += [_markdown_item(event) for event in group]
    return "\n".join(lines)


def _render_plain(included, counts):
    """Telegram 等纯文本渠道：用分隔线与分组，保留换行但不带 Markdown 标记。"""
    lines = [f"本轮汇总  {_summary_badges(counts)}"]
    for level, group in _grouped(included):
        lines += [
            "",
            "────────────",
            f"{LEVEL_ICON[level]} {LEVEL_LABEL[level]}（{len(group)}）",
            "",
        ]
        for event in group:
            msg_lines = _message_lines(event["message"])
            item_lines = [f"• [{event['account']}] {msg_lines[0]}"]
            item_lines += [f"  {line}" for line in msg_lines[1:]]
            lines.append("\n".join(item_lines))
    return "\n".join(lines)


def build_digest(events, notify, style="markdown"):
    """按 notify 过滤并生成 (title, content)；没有符合条件的事件时返回 None。

    style: markdown（Server酱 / PushPlus / WxPusher / Actions Summary）或 plain（Telegram）。
    """
    included = filter_events(events, notify)
    if not included:
        return None

    counts = {level: 0 for level in LEVEL_ORDER}
    for event in included:
        counts[event["level"]] += 1

    title = f"汇总 {_summary_title(counts)}"
    if style == "plain":
        content = _render_plain(included, counts)
    else:
        content = _render_markdown(included, counts)
    return title, content


def send_digest(events, notify):
    """发送汇总推送；返回是否成功。任何异常都不向上抛出。"""
    if build_digest(events, notify) is None:
        logging.info("没有符合 notify 过滤条件的通知事件，跳过汇总推送。")
        return False

    push_cfg = notify.push
    notifier = create_notifier(push_cfg, account="")
    if notifier is None:
        if push_cfg is not None and push_cfg.invalid_reason:
            logging.warning("汇总推送配置无效，跳过推送。")
        elif push_cfg is not None and push_cfg.method == "none":
            logging.info("汇总推送已关闭（push.method=none）。")
        else:
            logging.info("未配置推送渠道，跳过汇总推送。")
        return False

    style = "plain" if push_cfg.method == "telegram" else "markdown"
    title, content = build_digest(events, notify, style=style)

    logging.info("开始汇总推送（%s）...", push_cfg.method)
    try:
        ok = notifier.send(content, is_success=False, title=title)
        if not ok:
            logging.warning("汇总推送未成功（不影响阅读任务结果）。")
        return ok
    except Exception as exc:  # 推送异常绝不向上抛出
        logging.warning("汇总推送异常（不影响阅读任务结果）：%s", type(exc).__name__)
        return False


def _write_summary(events, notify, missing=None):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return

    missing = missing or []
    included = filter_events(events, notify)
    built = build_digest(events, notify)
    if built is None:
        body = "### 汇总通知\n\n本轮没有符合 `notify` 过滤条件的通知事件。"
    else:
        title, content = built
        body = f"## {title}\n\n{content}"

    if missing:
        body += (
            f"\n\n⚠️ 未收到以下账号的事件：{', '.join(missing)}"
            "（对应 Job 可能被跳过、提前失败，或事件 artifact 上传失败；已按失败补入汇总并让工作流失败）。"
        )
    if events:
        if missing:
            body += (
                f"\n\n本轮收到 {len(events) - len(missing)} 条账号事件，另补入 "
                f"{len(missing)} 条缺失事件；过滤后共 {len(included)} 条。"
            )
        else:
            body += f"\n\n本轮共收集 {len(events)} 条账号事件，过滤后 {len(included)} 条。"
    else:
        body += "\n\n没有收到任何账号事件文件。"

    try:
        with open(path, "a", encoding="utf-8") as fp:
            fp.write(body + f"\n\n---\nwxread-multi v{__version__}\n\n")
    except OSError as exc:
        logging.warning("写入 Job Summary 失败：%s", type(exc).__name__)


def main():
    setup_logging()
    try:
        _, notify = load_document_from_env()
    except Exception as exc:
        logging.error("读取配置失败：%s", exc)
        return 1

    for warning in notify.warnings:
        logging.warning("配置提醒：%s", warning)

    if notify.mode != "digest":
        logging.info("当前 notify.mode=%s，不是 digest，跳过汇总推送。", notify.mode)
        return 0

    directory = (os.getenv("NOTIFY_EVENT_DIR") or "notify-events").strip()
    events = load_events(directory)
    logging.info("读取到 %d 条账号事件。", len(events))

    expected = expected_accounts()
    missing = add_missing_events(events, expected)
    if missing:
        detail = (
            "未收到以下账号的运行事件："
            + "、".join(missing)
            + "（对应 Job 可能被跳过、提前失败，或事件 artifact 上传失败）"
        )
        logging.error("%s", detail)
        print(f"::error title=账号事件缺失::{detail}")

    send_digest(events, notify)
    _write_summary(events, notify, missing)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
