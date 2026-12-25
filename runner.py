# runner.py 单账号执行编排：日志、失败通知、GitHub Step Summary
import logging
import os

from log_utils import setup_logging
from push import create_notifier
from reader import AccountError, run_reading
from version import __version__


def _display_name(cfg):
    return "单账号" if cfg.legacy else f"账号 [{cfg.name}]"


def _notify(cfg, content, is_success):
    """发送通知。任何失败只记录日志，不改变阅读任务的成败与退出码。"""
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
        ok = notifier.send(content, is_success=is_success)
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


def execute_account(cfg, push_success=False, write_summary=True):
    """执行一个账号，返回结果字典。

    - 失败时发送带账号代号的失败通知（如果配置了推送）
    - push_success=True 时成功也推送（仅旧版单账号入口使用）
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
            if result["degraded_warning"]:
                _notify(
                    cfg,
                    f"{prefix}⚠️ {result['degraded_warning']}",
                    is_success=False,
                )
            if push_success:
                _notify(cfg, prefix + outcome["message"], is_success=True)

    if not result["ok"]:
        logging.error("账号 [%s] 运行失败：%s", cfg.name, error)
        result["error"] = error
        _notify(cfg, f"{prefix}微信读书自动阅读失败：{error}", is_success=False)

    if write_summary:
        _write_step_summary(cfg, result)

    return result
