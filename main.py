# main.py 旧版单账号入口（本地 / Docker / 修改 config.py 或环境变量的用法）
# 多账号请使用 run_account.py 或 GitHub Actions workflow。
import sys

from config import ConfigError, load_single_account_from_env
from runner import execute_account


def main():
    try:
        cfg = load_single_account_from_env()
    except ConfigError as exc:
        print(f"配置错误：{exc}", file=sys.stderr)
        return 2

    result = execute_account(cfg, push_success=True, write_summary=False)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
