"""项目版本号：唯一来源是仓库根目录的 VERSION 文件。"""
from pathlib import Path

_VERSION_FILE = Path(__file__).resolve().with_name("VERSION")


def _load():
    try:
        return _VERSION_FILE.read_text(encoding="utf-8").strip() or "unknown"
    except OSError:
        return "unknown"


__version__ = _load()
