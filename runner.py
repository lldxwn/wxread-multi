# runner.py 单账号执行编排：日志、推送策略、GitHub Step Summary
import json
import logging
import os

from config import NotifyConfig
from log_utils import setup_logging
from push import create_notifier
from reader import AccountError, run_reading
from version import __version__

WARNING_ICON = "⚠️"


def _separate_paragraphs(text):
    """把多行消息整理成段落：去掉空行、行间补空行，避免 Markdown 渠道把换行折叠成一行。"""
    lines = [line.strip() for line in str(text).splitlines() if line.strip()]
    return "\n\n".join(lines)


def _display_name(cfg):
    return "单账号" if cfg.legacy else f"账号 [{cfg.name}]"


def _notify(cfg, content, is_success=True, level=""):
    """发送单条通知。任何失败只记录日志，不改变阅读任务的成败与退出码。"""
    notifier = create_notifier(cfg.push, account="" if cfg.legacy else cfg.name)
    if notifier is None:
        if cfg.push.method == "none":
            logging.info("该账号已选择不推送。")
        elif cfg.push.invalid_reason:
            logging.warning("推送配置无效，跳过推送。")
        else:
            logging.info("未配置推送渠道，跳过推送。")
        return False

    logging.info("开始推送（%s）...", cfg.push.method)
    try:
        ok = notifier.send(
            _separate_paragraphs(content), is_success=is_success, level=level
        )
        if not ok:
            logging.warning("推送未成功（不影响阅读任务结果）。")
        return ok
    except Exception as exc:  # 推送异常绝不向上抛出
        logging.warning("推送过程异常（不影响阅读任务结果）：%s", type(exc).__name__)
        return False


def _write_step_summary(cfg, result):
    """写入 GitHub Actions Job Summary（本地运行时无 GITHUB_STEP_SUMMARY，直接跳过）"""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return

    if result["ok"]:
        lines = [f"### ✅ {_display_name(cfg)} 运行成功", "", result["message"]]
        if result.get("rounds"):
            lines += ["", f"本次阅读：{result['rounds']} 次"]
    else:
        lines = [f"### ❌ {_display_name(cfg)} 运行失败", "", result["error"]]

    if cfg.warnings:
        lines += ["", "配置提醒："] + [f"- {w}" for w in cfg.warnings]

    lines += ["", "---", f"wxread-multi v{__version__}"]

    try:
        with open(path, "a", encoding="utf-8") as fp:
            fp.write("\n".join(lines) + "\n\n")
    except OSError as exc:
        logging.warning("写入 Job Summary 失败：%s", type(exc).__name__)


def _write_notify_event(cfg, level, message):
    """digest 模式：把本账号的事件写入文件，供汇总 Job 收集后统一推送。"""
    path = (os.environ.get("WXREAD_NOTIFY_EVENT_FILE") or "").strip()
    if not path:
        if os.getenv("GITHUB_ACTIONS"):
            logging.warning(
                "notify.mode=digest，但未设置 WXREAD_NOTIFY_EVENT_FILE，事件无法传给汇总任务。"
            )
        else:
            logging.info("本地运行 digest 模式：事件由当前进程收集，结束后统一汇总发送。")
        return False

    event = {
        "account": cfg.name,
        "level": level,
        "message": message,
    }
    try:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(event, fp, ensure_ascii=False, indent=2)
        return True
    except OSError as exc:
        logging.warning("写入通知事件文件失败：%s", type(exc).__name__)
        return False


def _dispatch_multi_notify(cfg, notify, level, event_text, prefix):
    """按 notify 策略处理一个账号的结果事件。"""
    if notify is None:
        notify = NotifyConfig()

    if notify.mode == "off":
        logging.info("notify.mode=off，跳过推送。")
        return

    if notify.mode == "digest":
        if _write_notify_event(cfg, level, event_text):
            logging.info(
                "notify.mode=digest，已记录事件（%s），等待全部账号结束后汇总推送。", level
            )
        return

    if not notify.account_selected(cfg.name):
        logging.info("账号 [%s] 不在 notify.accounts 名单内，跳过推送。", cfg.name)
        return
    if not notify.level_selected(level):
        logging.info("事件级别 %s 不在 notify.levels 内，跳过推送。", level)
        return

    icon = f"{WARNING_ICON} " if level == "warning" else ""
    _notify(
        cfg,
        prefix + icon + event_text,
        is_success=(level == "success"),
        level=level,
    )


def execute_account(cfg, push_success=False, write_summary=True, notify=None):
    """执行一个账号，返回结果字典。

    - 多账号模式按 notify 策略推送；未传 notify 时等同默认（逐条推送 error / warning）
    - 旧版单账号模式（cfg.legacy）保持原行为：失败推送，push_success=True 时成功也推送
    - 无论推送是否成功，都不影响 result["ok"] 与退出码
    """
    refresh_print = setup_logging()

    logging.info("========== %s 开始运行 ==========", _display_name(cfg))
    for warning in cfg.warnings:
        logging.warning("配置提醒：%s", warning)

    result = {
        "account": cfg.name,
        "ok": False,
        "status": "failed",
        "rounds": 0,
        "planned_rounds": 0,
        "message": "",
        "error": "",
        "degraded_warning": "",
        "level": "",
        "notify_text": "",
    }
    prefix = "" if cfg.legacy else f"[{cfg.name}] "
    error = ""

    if cfg.error:
        error = cfg.error
    else:
        try:
            outcome = run_reading(cfg, refresh_print)
        except AccountError as exc:
            error = str(exc)
        except Exception as exc:
            logging.exception("账号 [%s] 发生未预期异常", cfg.name)
            error = f"未预期异常：{type(exc).__name__}: {exc}"
        else:
            result.update(
                ok=True,
                status=outcome["status"],
                rounds=outcome["rounds"],
                planned_rounds=outcome["planned_rounds"],
                message=outcome["message"],
                degraded_warning=outcome.get("degraded_warning", ""),
            )
            for line in outcome["message"].splitlines():
                logging.info("账号 [%s] %s", cfg.name, line)

    if not result["ok"]:
        logging.error("账号 [%s] 运行失败：%s", cfg.name, error)
        result["error"] = error

    # 归类为本轮该账号唯一的结果事件：失败 > 降级提醒 > 成功
    if result["ok"]:
        if result["degraded_warning"]:
            level = "warning"
            event_text = result["degraded_warning"]
        else:
            level = "success"
            event_text = result["message"]
    else:
        level = "error"
        event_text = f"微信读书自动阅读失败：{result['error']}"
    result["level"] = level
    result["notify_text"] = event_text

    if cfg.legacy:
        if result["ok"]:
            if result["degraded_warning"]:
                _notify(
                    cfg,
                    f"{prefix}{WARNING_ICON} {result['degraded_warning']}",
                    is_success=False,
                    level="warning",
                )
            if push_success:
                _notify(cfg, prefix + result["message"], is_success=True, level="success")
        else:
            _notify(cfg, prefix + event_text, is_success=False, level="error")
    else:
        _dispatch_multi_notify(cfg, notify, level, event_text, prefix)

    if write_summary:
        _write_step_summary(cfg, result)

    return result
