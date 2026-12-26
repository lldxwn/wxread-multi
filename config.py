# config.py 配置模型与解析
# 支持两种模式：
#   1) 多账号：WXREAD_ACCOUNTS_JSON（GitHub Actions 推荐，单个 Secret 存全部账号）
#   2) 旧版单账号：环境变量 WXREAD_CURL_BASH / READ_NUM / ...（本地、Docker 兼容）
from __future__ import annotations

import json
import os
import re
import shlex
from dataclasses import dataclass, field

# 内置默认值（账号字段与 defaults 都没配置时使用）
BUILTIN_READ_NUM = 40
BUILTIN_DAILY_TARGET = 0
BUILTIN_PIN_BOOK = False

SUPPORTED_PUSH_METHODS = ("pushplus", "wxpusher", "telegram", "serverchan")
SUPPORTED_NOTIFY_MODES = ("per_account", "digest", "off")
SUPPORTED_NOTIFY_LEVELS = ("error", "warning", "success")
DEFAULT_NOTIFY_MODE = "per_account"
DEFAULT_NOTIFY_LEVELS = ("error", "warning")

ACCOUNT_NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,20}$")
ALLOWED_DEFAULT_KEYS = {"read_num", "daily_target", "pin_book", "push"}
ALLOWED_ACCOUNT_KEYS = {"curl", "read_num", "daily_target", "pin_book", "api_key", "push"}
ALLOWED_NOTIFY_KEYS = {"mode", "levels", "accounts", "push"}


class ConfigError(RuntimeError):
    """配置整体不可用（例如 JSON 非法、缺少 accounts）"""


@dataclass
class PushConfig:
    method: str = ""
    token: str = ""
    chat_id: str = ""
    invalid_reason: str = ""

    @property
    def enabled(self) -> bool:
        return self.method in SUPPORTED_PUSH_METHODS and not self.invalid_reason


@dataclass
class NotifyConfig:
    mode: str = DEFAULT_NOTIFY_MODE
    levels: tuple = DEFAULT_NOTIFY_LEVELS
    accounts: tuple = None  # None = 全部账号；空 tuple = 不通知任何账号
    push: PushConfig = field(default_factory=PushConfig)
    warnings: list = field(default_factory=list)

    def account_selected(self, name):
        return self.accounts is None or name in self.accounts

    def level_selected(self, level):
        return level in self.levels


@dataclass
class AccountConfig:
    name: str
    curl: str = ""
    headers: dict = field(default_factory=dict)
    cookies: dict = field(default_factory=dict)
    read_num: int = BUILTIN_READ_NUM
    daily_target: int = BUILTIN_DAILY_TARGET
    api_key: str = ""
    pin_book: bool = BUILTIN_PIN_BOOK
    pin_data: dict = field(default_factory=dict)
    push: PushConfig = field(default_factory=PushConfig)
    warnings: list = field(default_factory=list)
    error: str = ""
    legacy: bool = False


"""
可修改区域
默认使用本地值；旧版单账号模式如果不存在环境变量则使用下面的默认值
"""

# 阅读次数 默认40次/20分钟（旧版环境变量 READ_NUM 缺省值）
READ_NUM = BUILTIN_READ_NUM

# 旧版单账号静态 cookie / header 模板（本地直接改这里时使用）
cookies = {
    'RK': 'oxEY1bTnXf',
    'ptcz': '53e3b35a9486dd63c4d06430b05aa169402117fc407dc5cc9329b41e59f62e2b',
    'pac_uid': '0_e63870bcecc18',
    'iip': '0',
    '_qimei_uuid42': '183070d3135100ee797b08bc922054dc3062834291',
    'wr_avatar': 'https%3A%2F%2Fthirdwx.qlogo.cn%2Fmmopen%2Fvi_32%2FeEOpSbFh2Mb1bUxMW9Y3FRPfXwWvOLaNlsjWIkcKeeNg6vlVS5kOVuhNKGQ1M8zaggLqMPmpE5qIUdqEXlQgYg%2F132',
    'wr_gender': '0',
}

headers = {
    'accept': 'application/json, text/plain, */*',
    'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6,ko;q=0.5',
    'baggage': 'sentry-environment=production,sentry-release=dev-1730698697208,sentry-public_key=ed67ed71f7804a038e898ba54bd66e44,sentry-trace_id=1ff5a0725f8841088b42f97109c45862',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0',
}

# 书籍
book = [
    "36d322f07186022636daa5e","6f932ec05dd9eb6f96f14b9","43f3229071984b9343f04a4","d7732ea0813ab7d58g0184b8",
    "3d03298058a9443d052d409","4fc328a0729350754fc56d4","a743220058a92aa746632c0","140329d0716ce81f140468e",
    "1d9321c0718ff5e11d9afe8","ff132750727dc0f6ff1f7b5","e8532a40719c4eb7e851cbe","9b13257072562b5c9b1c8d6"
]

# 章节
chapter = [
    "ecc32f3013eccbc87e4b62e","a87322c014a87ff679a21ea","e4d32d5015e4da3b7fbb1fa","16732dc0161679091c5aeb1",
    "8f132430178f14e45fce0f7","c9f326d018c9f0f895fb5e4","45c322601945c48cce2e120","d3d322001ad3d9446802347",
    "65132ca01b6512bd43d90e3","c20321001cc20ad4d76f5ae","c51323901dc51ce410c121b","aab325601eaab3238922e53",
    "9bf32f301f9bf31c7ff0a60","c7432af0210c74d97b01b1c","70e32fb021170efdf2eca12","6f4322302126f4922f45dec"
]

"""
建议保留区域|默认读三体，其它书籍自行测试时间是否增加
"""
data = {
    "appId": "wb182564874603h266381671",
    "b": "ce032b305a9bc1ce0b0dd2a",
    "c": "7f632b502707f6ffaa6bf2e",
    "ci": 27,
    "co": 389,
    "sm": "19聚会《三体》网友的聚会地点是一处僻静",
    "pr": 74,
    "rt": 15,
    "ts": 1744264311434,
    "rn": 466,
    "sg": "2b2ec618394b99deea35104168b86381da9f8946d4bc234e062fa320155409fb",
    "ct": 1744264311,
    "ps": "4ee326507a65a465g015fae",
    "pc": "aab32e207a65a466g010615",
    "s": "36cc0815"
}


def convert(curl_command):
    """提取bash接口中的headers与cookies
    支持 -H 'Cookie: xxx' 和 -b 'xxx' 两种方式的cookie提取
    """
    # 提取 headers
    headers_temp = {}
    for match in re.findall(r"-H '([^:]+): ([^']+)'", curl_command):
        headers_temp[match[0]] = match[1]

    # 提取 cookies
    cookies = {}

    # 从 -H 'Cookie: xxx' 提取
    cookie_header = next((v for k, v in headers_temp.items()
                         if k.lower() == 'cookie'), '')

    # 从 -b 'xxx' 提取
    cookie_b = re.search(r"-b '([^']+)'", curl_command)
    cookie_string = cookie_b.group(1) if cookie_b else cookie_header

    # 解析 cookie 字符串
    if cookie_string:
        for cookie in cookie_string.split('; '):
            if '=' in cookie:
                key, value = cookie.split('=', 1)
                cookies[key.strip()] = value.strip()

    # 移除 headers 中的 Cookie/cookie
    headers = {k: v for k, v in headers_temp.items()
               if k.lower() != 'cookie'}

    return headers, cookies


# read 请求 body 中与“哪本书、哪一章、设备标识”相关的字段
CURL_BODY_FIELDS = ('appId', 'b', 'c', 'ci', 'co', 'sm', 'pr', 'ps', 'pc')


def extract_curl_body(curl_command):
    """从 curl 命令中提取 read 接口的 JSON body

    优先按 JSON 解析；解析失败时用正则兜底提取关键字段。
    """
    if not curl_command:
        return {}

    # 优先用 shlex 按 shell 规则拆参数：DevTools 复制出的 bash 单引号字符串里，
    # 若正文含英文单引号会被转义为 '\''，正则会在该处提前截断导致 ps/pc 等字段丢失。
    try:
        tokens = shlex.split(curl_command)
    except ValueError:
        tokens = []
    for index, token in enumerate(tokens):
        if token in ("--data-raw", "--data", "--data-binary", "-d") and index + 1 < len(tokens):
            try:
                body = json.loads(tokens[index + 1])
            except json.JSONDecodeError:
                break
            if isinstance(body, dict):
                return body
            break

    patterns = (
        r"--data-raw\s+\$?'([^']*)'",
        r'--data-raw\s+"([^"]*)"',
        r"--data-binary\s+\$?'([^']*)'",
        r'--data-binary\s+"([^"]*)"',
        r"--data\s+\$?'([^']*)'",
        r'--data\s+"([^"]*)"',
        r"(?:^|\s)-d\s+\$?'([^']*)'",
        r'(?:^|\s)-d\s+"([^"]*)"',
    )
    raw = ""
    for pattern in patterns:
        match = re.search(pattern, curl_command, re.S)
        if match:
            raw = match.group(1)
            break
    if not raw:
        return {}

    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        body = {}
        for key in CURL_BODY_FIELDS:
            match = re.search(rf'"{key}"\s*:\s*"([^"]*)"', raw)
            if match:
                body[key] = match.group(1)
                continue
            match = re.search(rf'"{key}"\s*:\s*(-?\d+)', raw)
            if match:
                body[key] = int(match.group(1))
    return body if isinstance(body, dict) else {}


def _extract_pin_data(body):
    return {
        key: body[key]
        for key in CURL_BODY_FIELDS
        if body.get(key) not in (None, '')
    }


# ────────────────────────── 解析工具 ──────────────────────────

def _is_blank(value):
    return value is None or (isinstance(value, str) and value.strip() == "")


def _parse_int(value, minimum=0):
    if isinstance(value, bool):
        return False, None
    if isinstance(value, int):
        result = value
    elif isinstance(value, float) and value.is_integer():
        result = int(value)
    elif isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        result = int(value.strip())
    else:
        return False, None
    if result < minimum:
        return False, None
    return True, result


def _parse_bool(value):
    if isinstance(value, bool):
        return True, value
    if isinstance(value, (int, float)) and value in (0, 1):
        return True, bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("1", "true", "yes", "on"):
            return True, True
        if text in ("0", "false", "no", "off"):
            return True, False
    return False, None


def parse_push_obj(obj):
    """解析 push 配置。

    返回 (status, PushConfig, reason)：
      status = "missing"  → 未配置，应继承 defaults.push
      status = "valid"    → 有效配置（method 可能为 none，表示显式关闭）
      status = "invalid"  → 配置错误；调用方应记警告并按“不推送”处理
    """
    if obj is None:
        return "missing", None, ""
    if isinstance(obj, str):
        if obj.strip() == "":
            return "missing", None, ""
        return "invalid", None, 'push 必须是对象，例如 {"method": "wxpusher", "token": "..."}'
    if isinstance(obj, dict):
        if not obj:
            return "missing", None, ""
        method_raw = obj.get("method")
        method = method_raw.strip().lower() if isinstance(method_raw, str) else ""
        if method == "":
            if not any(key in obj for key in ("token", "chat_id")):
                return "missing", None, ""
            return "invalid", None, "push 缺少 method"
        if method == "none":
            return "valid", PushConfig(method="none"), ""
        if method not in SUPPORTED_PUSH_METHODS:
            return (
                "invalid",
                None,
                "push.method 不受支持（可用：pushplus、wxpusher、telegram、serverchan、none）",
            )
        token_raw = obj.get("token")
        token = token_raw.strip() if isinstance(token_raw, str) else ""
        if not token:
            return "invalid", None, f"push 方式为 {method} 但缺少 token"
        if method == "serverchan":
            if token.lower().startswith("scx-"):
                if not re.fullmatch(r"scx-[1-9]\d{0,19}-\S+", token):
                    return (
                        "invalid",
                        None,
                        "Server酱 Max SendKey 格式不正确（应为小写 scx-{uid}-{密钥}，区分大小写）",
                    )
            elif token.lower().startswith("sctp"):
                if not re.fullmatch(r"sctp\d+t\S+", token, re.IGNORECASE):
                    return (
                        "invalid",
                        None,
                        "Server酱³ SendKey 格式不正确（应形如 sctp{uid}t...）",
                    )
            elif not re.fullmatch(r"SCT\S+", token, re.IGNORECASE):
                return (
                    "invalid",
                    None,
                    "Server酱 SendKey 格式不正确（应为 SCT 开头 Turbo、scx-{uid}-... 开头 Max，或 sctp{uid}t... 开头 Server酱³）",
                )
        chat_raw = obj.get("chat_id")
        if isinstance(chat_raw, str):
            chat_id = chat_raw.strip()
        elif isinstance(chat_raw, (int, float)) and not isinstance(chat_raw, bool):
            chat_id = str(chat_raw).strip()
        else:
            chat_id = ""
        if method == "telegram" and not chat_id:
            return "invalid", None, "push 方式为 telegram 但缺少 chat_id"
        return "valid", PushConfig(method=method, token=token, chat_id=chat_id), ""
    return "invalid", None, "push 必须是对象"


def _resolve_int(account, defaults, key, default_value, minimum, warnings):
    for source in (account, defaults):
        if not isinstance(source, dict) or key not in source:
            continue
        raw = source[key]
        if _is_blank(raw):
            continue
        ok, value = _parse_int(raw, minimum=minimum)
        if ok:
            return value
        warnings.append(f"{key} 配置无效（需为 >= {minimum} 的整数），已忽略并使用下一级默认值")
    return default_value


def _resolve_bool(account, defaults, key, default_value, warnings):
    for source in (account, defaults):
        if not isinstance(source, dict) or key not in source:
            continue
        raw = source[key]
        if _is_blank(raw):
            continue
        ok, value = _parse_bool(raw)
        if ok:
            return value
        warnings.append(f"{key} 配置无效（需为 true/false），已忽略并使用下一级默认值")
    return default_value


def _parse_account(name, raw_account, defaults, default_push, warnings):
    cfg = AccountConfig(name=name, warnings=warnings)

    if not isinstance(raw_account, dict):
        cfg.error = "账号配置必须是 JSON 对象"
        return cfg

    unknown_keys = sorted(k for k in raw_account if k not in ALLOWED_ACCOUNT_KEYS)
    if unknown_keys:
        warnings.append("存在未知字段：" + "、".join(str(k) for k in unknown_keys) + "（已忽略）")

    # curl（唯一必填项）
    raw_curl = raw_account.get("curl")
    if isinstance(raw_curl, str):
        curl = raw_curl.strip()
    else:
        curl = ""
        if raw_curl is not None:
            cfg.error = "curl 必须是字符串"
    cfg.curl = curl

    if not cfg.error and not curl:
        cfg.error = "缺少必填字段 curl"

    if curl:
        headers_parsed, cookies_parsed = convert(curl)
        body = extract_curl_body(curl)
        cfg.headers = headers_parsed
        cfg.cookies = cookies_parsed
        cfg.pin_data = _extract_pin_data(body)

        if not cfg.error:
            if not cookies_parsed:
                cfg.error = "curl 中未解析到 cookie（如 wr_vid / wr_skey），请重新抓取 read 请求"
            elif "weread.qq.com/web/book/read" not in curl:
                warnings.append("curl 中未找到 weread.qq.com/web/book/read，请确认抓取的是 read 接口")

    cfg.read_num = _resolve_int(
        raw_account, defaults, "read_num", BUILTIN_READ_NUM, 1, warnings
    )
    cfg.daily_target = _resolve_int(
        raw_account, defaults, "daily_target", BUILTIN_DAILY_TARGET, 0, warnings
    )
    cfg.pin_book = _resolve_bool(
        raw_account, defaults, "pin_book", BUILTIN_PIN_BOOK, warnings
    )

    # api_key 仅支持账号级，不走 defaults
    raw_api_key = raw_account.get("api_key")
    if _is_blank(raw_api_key):
        cfg.api_key = ""
    elif isinstance(raw_api_key, str):
        cfg.api_key = raw_api_key.strip()
        if cfg.api_key and not cfg.api_key.startswith("wrk-"):
            warnings.append("api_key 不是以 wrk- 开头，请确认是否为官方 Skill API Key")
    else:
        warnings.append("api_key 配置无效（需为字符串），已忽略")
        cfg.api_key = ""

    # push：账号未配置则继承 defaults；账号配置无效则本账号不推送
    if "push" in raw_account:
        status, push_cfg, reason = parse_push_obj(raw_account.get("push"))
        if status == "missing":
            cfg.push = default_push
        elif status == "valid":
            cfg.push = push_cfg
        else:
            warnings.append(f"push 配置无效：{reason}；该账号将不推送")
            cfg.push = PushConfig(invalid_reason=reason)
    else:
        cfg.push = default_push

    return cfg


def _parse_notify(raw, default_push, valid_names, warnings):
    cfg = NotifyConfig(push=default_push)

    if raw is None:
        return cfg
    if not isinstance(raw, dict):
        warnings.append("notify 必须是对象，已使用默认通知策略（逐条推送 error / warning）")
        return cfg

    unknown = sorted(k for k in raw if k not in ALLOWED_NOTIFY_KEYS)
    if unknown:
        warnings.append("notify 中存在未知字段：" + "、".join(str(k) for k in unknown) + "（已忽略）")

    mode_raw = raw.get("mode")
    if _is_blank(mode_raw):
        cfg.mode = DEFAULT_NOTIFY_MODE
    elif isinstance(mode_raw, str) and mode_raw.strip().lower() in SUPPORTED_NOTIFY_MODES:
        cfg.mode = mode_raw.strip().lower()
    else:
        warnings.append("notify.mode 无效（可用：per_account、digest、off），已按 per_account 处理")

    if "levels" in raw and not _is_blank(raw.get("levels")):
        levels_raw = raw.get("levels")
        parsed_levels = None
        if isinstance(levels_raw, list):
            normalized = []
            for item in levels_raw:
                if isinstance(item, str) and item.strip().lower() in SUPPORTED_NOTIFY_LEVELS:
                    normalized.append(item.strip().lower())
                else:
                    normalized = None
                    break
            if normalized is not None:
                parsed_levels = tuple(level for level in SUPPORTED_NOTIFY_LEVELS if level in normalized)
        if parsed_levels is not None:
            cfg.levels = parsed_levels
        else:
            warnings.append(
                "notify.levels 无效（需为 error / warning / success 组成的数组），已使用默认 error+warning"
            )

    accounts_raw = raw.get("accounts")
    if "accounts" in raw and not _is_blank(accounts_raw):
        if not isinstance(accounts_raw, list):
            warnings.append("notify.accounts 必须是账号代号数组；已忽略账号过滤（按全部账号通知）")
        else:
            chosen = []
            for item in accounts_raw:
                if not isinstance(item, str) or not ACCOUNT_NAME_RE.fullmatch(item.strip()):
                    warnings.append(f"notify.accounts 中的 {item!r} 不是合法账号代号，已忽略")
                    continue
                name = item.strip()
                if name not in valid_names:
                    warnings.append(f"notify.accounts 中的账号 {name} 不存在，已忽略")
                    continue
                if name not in chosen:
                    chosen.append(name)
            cfg.accounts = tuple(chosen)
            if not chosen:
                warnings.append("notify.accounts 没有有效的账号，本轮不会发送任何账号通知")

    if "push" in raw:
        status, push_cfg, reason = parse_push_obj(raw.get("push"))
        if status == "valid":
            cfg.push = push_cfg
        elif status == "invalid":
            warnings.append(f"notify.push 配置无效：{reason}；汇总模式将不推送")
            cfg.push = PushConfig(invalid_reason=reason)

    return cfg


def parse_document(doc):
    """解析整份配置，返回 (accounts, notify)。"""
    if not isinstance(doc, dict):
        raise ConfigError("accounts JSON 顶层必须是对象")

    global_warnings = []

    defaults = doc.get("defaults")
    if defaults is None:
        defaults = {}
    elif not isinstance(defaults, dict):
        global_warnings.append("defaults 必须是对象，已忽略")
        defaults = {}
    else:
        for key in defaults:
            if key == "api_key":
                global_warnings.append("defaults.api_key 会被忽略：api_key 只能按账号配置")
            elif key == "notify":
                global_warnings.append(
                    "defaults.notify 会被忽略：notify 是顶层字段，请与 defaults、accounts 同级配置"
                )
            elif key not in ALLOWED_DEFAULT_KEYS:
                global_warnings.append(f"defaults 中存在未知字段 {key}（已忽略）")

    default_push = PushConfig()
    if "push" in defaults:
        status, push_cfg, reason = parse_push_obj(defaults.get("push"))
        if status == "valid":
            default_push = push_cfg
        elif status == "invalid":
            global_warnings.append(
                f"defaults.push 配置无效：{reason}；未单独配置推送的账号将不推送"
            )
            default_push = PushConfig(invalid_reason=reason)

    raw_accounts = doc.get("accounts")
    if not isinstance(raw_accounts, dict) or not raw_accounts:
        raise ConfigError("配置中缺少非空的 accounts 对象")

    valid_names = []
    for name in raw_accounts.keys():
        if not isinstance(name, str) or not ACCOUNT_NAME_RE.fullmatch(name):
            global_warnings.append(
                f"账号代号 {name!r} 不合法（仅允许 1~20 位字母、数字、下划线），已跳过"
            )
        else:
            valid_names.append(name)

    notify = _parse_notify(doc.get("notify"), default_push, valid_names, global_warnings)
    notify.warnings = list(global_warnings)

    accounts = []
    for name in valid_names:
        warnings = list(global_warnings)
        cfg = _parse_account(name, raw_accounts[name], defaults, default_push, warnings)
        accounts.append(cfg)

    if not accounts:
        raise ConfigError("没有可用的账号配置")
    return accounts, notify


def parse_accounts(doc):
    """兼容旧调用：只返回账号列表。"""
    return parse_document(doc)[0]


def load_document_from_text(text, source="WXREAD_ACCOUNTS_JSON"):
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"{source} 不是合法 JSON：{exc.msg}（第 {exc.lineno} 行第 {exc.colno} 列）"
        ) from exc
    return parse_document(doc)


def load_accounts_from_text(text, source="WXREAD_ACCOUNTS_JSON"):
    return load_document_from_text(text, source=source)[0]


def load_document_from_file(path):
    try:
        with open(path, "r", encoding="utf-8") as fp:
            text = fp.read()
    except OSError as exc:
        raise ConfigError(f"无法读取账号配置文件：{exc}") from exc
    return load_document_from_text(text, source=path)


def load_accounts_from_file(path):
    return load_document_from_file(path)[0]


def load_document_from_env():
    raw = (os.getenv("WXREAD_ACCOUNTS_JSON") or "").strip()
    if not raw:
        raise ConfigError(
            "未配置 WXREAD_ACCOUNTS_JSON。请在 GitHub Secret 或环境变量中提供账号 JSON。"
        )
    return load_document_from_text(raw, source="WXREAD_ACCOUNTS_JSON")


def load_accounts_from_env():
    return load_document_from_env()[0]


# ────────────────────────── 旧版单账号（环境变量） ──────────────────────────

def _env_int(name, default, minimum, warnings, label):
    raw = os.getenv(name)
    if _is_blank(raw):
        return default
    ok, value = _parse_int(raw, minimum=minimum)
    if ok:
        return value
    warnings.append(f"{label}（环境变量 {name}）配置无效，已使用默认值")
    return default


def load_single_account_from_env():
    """旧版单账号入口：继续支持 WXREAD_CURL_BASH 等环境变量。"""
    warnings = []
    curl = (os.getenv('WXREAD_CURL_BASH') or '').strip()

    if curl:
        headers_parsed, cookies_parsed = convert(curl)
        body = extract_curl_body(curl)
        cfg_headers, cfg_cookies = headers_parsed, cookies_parsed
        pin_data = _extract_pin_data(body)
    else:
        cfg_headers, cfg_cookies = dict(headers), dict(cookies)
        pin_data = {}

    cfg = AccountConfig(
        name="default",
        curl=curl,
        headers=cfg_headers,
        cookies=cfg_cookies,
        pin_data=pin_data,
        warnings=warnings,
        legacy=True,
    )

    if curl and not cfg_cookies:
        cfg.error = "WXREAD_CURL_BASH 中未解析到 cookie，请确认复制的是完整的 bash 格式 curl"

    cfg.read_num = _env_int('READ_NUM', BUILTIN_READ_NUM, 1, warnings, "阅读次数")
    cfg.daily_target = _env_int('DAILY_TARGET_MINUTES', BUILTIN_DAILY_TARGET, 0, warnings, "每日目标分钟数")

    raw_pin = os.getenv('PIN_BOOK')
    if _is_blank(raw_pin):
        cfg.pin_book = BUILTIN_PIN_BOOK
    else:
        ok, value = _parse_bool(raw_pin)
        if ok:
            cfg.pin_book = value
        else:
            warnings.append("固定书籍开关（环境变量 PIN_BOOK）配置无效，已按默认 false 处理")
            cfg.pin_book = BUILTIN_PIN_BOOK

    cfg.api_key = (os.getenv('WEREAD_API_KEY') or '').strip()

    method = (os.getenv('PUSH_METHOD') or '').strip().lower()
    if not method:
        cfg.push = PushConfig()
    elif method == "none":
        cfg.push = PushConfig(method="none")
    else:
        token = ""
        chat_id = ""
        if method == "pushplus":
            token = (os.getenv('PUSHPLUS_TOKEN') or '').strip()
        elif method == "wxpusher":
            token = (os.getenv('WXPUSHER_SPT') or '').strip()
        elif method == "telegram":
            token = (os.getenv('TELEGRAM_BOT_TOKEN') or '').strip()
            chat_id = (os.getenv('TELEGRAM_CHAT_ID') or '').strip()
        elif method == "serverchan":
            token = (os.getenv('SERVERCHAN_SPT') or '').strip()
        status, push_cfg, reason = parse_push_obj(
            {"method": method, "token": token, "chat_id": chat_id}
        )
        if status == "valid":
            cfg.push = push_cfg
        else:
            warnings.append(f"推送配置无效：{reason}；将不推送")
            cfg.push = PushConfig(invalid_reason=reason)

    return cfg
