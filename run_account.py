#!/usr/bin/env python3
"""多账号运行入口

GitHub Actions 中由矩阵按账号调用：
    python run_account.py --account a1

本地调试：
    python run_account.py --accounts-file accounts.json --list
    python run_account.py --accounts-file accounts.json --account a1
    python run_account.py --accounts-file accounts.json --all
"""
import argparse
import os
import random
import sys
import time

from config import (
    ConfigError,
    load_document_from_env,
    load_document_from_file,
)
from runner import execute_account
from version import __version__


def build_parser():
    parser = argparse.ArgumentParser(description="wxread 多账号运行入口")
    parser.add_argument(
        "--version",
        action="version",
        version=f"wxread-multi {__version__}",
    )
    parser.add_argument(
        "--accounts-file",
        help="accounts.json 路径（不传则读取环境变量 WXREAD_ACCOUNTS_JSON）",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--account", help="只运行指定账号代号，例如 a1")
    group.add_argument("--all", action="store_true", help="依次运行全部账号（不会因单个失败中断）")
    parser.add_argument("--list", action="store_true", help="只列出账号代号，不执行")
    parser.add_argument(
        "--jitter",
        type=int,
        default=None,
        help="启动前随机等待 0~N 秒（默认取环境变量 START_JITTER_SECONDS，否则 0）",
    )
    return parser


def _resolve_jitter(raw_arg):
    if raw_arg is not None:
        return max(0, raw_arg)
    raw = (os.getenv("START_JITTER_SECONDS") or "").strip()
    if not raw:
        return 0
    try:
        return max(0, int(raw))
    except ValueError:
        return 0


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        if args.accounts_file:
            accounts, notify = load_document_from_file(args.accounts_file)
        else:
            accounts, notify = load_document_from_env()
    except ConfigError as exc:
        print(f"配置错误：{exc}", file=sys.stderr)
        return 2

    if args.list:
        for cfg in accounts:
            print(cfg.name)
        return 0

    by_name = {cfg.name: cfg for cfg in accounts}
    requested = (args.account or "").strip()
    env_name = (os.getenv("WXREAD_ACCOUNT_NAME") or "").strip()
    if not requested and not args.all and env_name:
        requested = env_name

    if requested:
        if requested not in by_name:
            print(f"配置错误：找不到账号 {requested}", file=sys.stderr)
            return 2
        selected = [by_name[requested]]
    elif args.all:
        selected = accounts
    else:
        print(
            "请指定 --account <代号> 或 --all；可先用 --list 查看所有账号代号。",
            file=sys.stderr,
        )
        return 2

    print(f"wxread-multi v{__version__}", flush=True)

    jitter = _resolve_jitter(args.jitter)
    if jitter > 0:
        delay = random.randint(0, jitter)
        print(f"随机延迟 {delay} 秒后开始（jitter=0~{jitter}）。", flush=True)
        time.sleep(delay)

    results = []
    for cfg in selected:
        results.append(
            execute_account(
                cfg,
                push_success=False,
                write_summary=True,
                notify=notify,
            )
        )

    # 本地直接运行（不经 Actions 事件文件）时，digest 模式由本进程直接汇总发送
    if notify.mode == "digest" and not (os.getenv("WXREAD_NOTIFY_EVENT_FILE") or "").strip():
        from digest import send_digest

        events = [
            {
                "account": item["account"],
                "level": item["level"],
                "message": item["notify_text"],
            }
            for item in results
        ]
        send_digest(events, notify)

    if args.all:
        ok_count = sum(1 for item in results if item["ok"])
        fail_names = [item["account"] for item in results if not item["ok"]]
        print(
            f"全部账号执行完成：成功 {ok_count} 个，失败 {len(fail_names)} 个。",
            flush=True,
        )
        if fail_names:
            print("失败账号：" + ", ".join(fail_names), file=sys.stderr)

    return 0 if all(item["ok"] for item in results) else 1


if __name__ == "__main__":
    sys.exit(main())
