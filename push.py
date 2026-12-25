# push.py 推送（按账号的 PushConfig 创建 notifier，不再依赖全局配置）
import json
import logging
import os
import re
import time

import requests

logger = logging.getLogger(__name__)

# 失败通知需要尽快返回：2 次尝试，间隔 5 秒（原版 5 次 × 180~360 秒会拖垮 job）
PUSH_RETRIES = 2
PUSH_RETRY_DELAY = 5
PUSH_TIMEOUT = 10
TELEGRAM_TIMEOUT = 30


class PushResponseError(RuntimeError):
    """推送服务返回业务错误码"""


def _describe_error(exc):
    """只输出异常类型 / HTTP 状态码，避免 URL 中携带的 token 进入公开日志"""
    if isinstance(exc, requests.exceptions.HTTPError) and exc.response is not None:
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, PushResponseError):
        return str(exc)
    return type(exc).__name__


SC3_TOKEN_RE = re.compile(r"^sctp(\d+)t", re.IGNORECASE)
MAX_TOKEN_RE = re.compile(r"^scx-([1-9]\d{0,19})-")


def build_serverchan_url(token):
    """Server酱 SendKey 自动选择接口：Turbo(SCT) / Server酱³(sctp) / Server酱 Max(scx-<uid>-...)"""
    token = (token or "").strip()
    max_match = MAX_TOKEN_RE.match(token)
    if max_match:
        # Max 使用专属推送域名，Key 区分大小写，不能转小写
        return f"https://{max_match.group(1)}.max.ft07.com/{token}.send"
    match = SC3_TOKEN_RE.match(token)
    if match:
        return f"https://{match.group(1)}.push.ft07.com/send/{token}.send"
    return f"https://sctapi.ftqq.com/{token}.send"


class PushNotification:
    def __init__(self, method, token="", chat_id="", account=""):
        self.method = (method or "").strip().lower()
        self.token = (token or "").strip()
        self.chat_id = str(chat_id or "").strip()
        self.account = (account or "").strip()
        self.title_prefix = f"[{self.account}] " if self.account else ""
        self.pushplus_url = "https://www.pushplus.plus/send"
        self.telegram_url = "https://api.telegram.org/bot{}/sendMessage"
        self.server_chan_url = build_serverchan_url(self.token)
        self.wxpusher_simple_url = "https://wxpusher.zjiecode.com/api/send/message/simple-push"
        self.headers = {"Content-Type": "application/json"}
        proxy = (
            os.getenv("https_proxy")
            or os.getenv("HTTPS_PROXY")
            or os.getenv("http_proxy")
            or os.getenv("HTTP_PROXY")
        )
        self.proxies = {"http": proxy, "https": proxy} if proxy else {}

    def _check_response(self, channel, response):
        response.raise_for_status()
        if channel == "telegram":
            return
        try:
            body = response.json()
        except ValueError:
            return
        if not isinstance(body, dict):
            return
        code = body.get("code")
        if code is None:
            return
        expected = {
            "pushplus": {200, "200"},
            "wxpusher": {1000, "1000"},
            "serverchan": {0, "0"},
        }[channel]
        if code not in expected:
            message = body.get("msg") or body.get("message") or ""
            raise PushResponseError(f"code={code}，{str(message)[:120]}".rstrip("，"))

    def _retry_sleep(self, attempt):
        if attempt < PUSH_RETRIES:
            logger.info("%d 秒后重试...", PUSH_RETRY_DELAY)
            time.sleep(PUSH_RETRY_DELAY)

    LEVEL_LABELS = {"success": "成功", "warning": "提醒", "error": "失败"}

    def _title(self, is_success=True, level=""):
        label = self.LEVEL_LABELS.get(level) or ("成功" if is_success else "失败")
        if self.title_prefix:
            # 多账号：精简标题，避免 App 通知卡片里被截断，如 [a1] 失败
            return f"{self.title_prefix}{label}"
        # 旧版单账号模式（无账号代号）保留原来的品牌前缀
        return f"微信阅读-{label}"

    def push_pushplus(self, content, title):
        body = json.dumps(
            {
                "token": self.token,
                "title": title,
                "content": content,
                "template": "markdown",
            }
        ).encode("utf-8")
        for attempt in range(1, PUSH_RETRIES + 1):
            try:
                response = requests.post(
                    self.pushplus_url, data=body, headers=self.headers, timeout=PUSH_TIMEOUT
                )
                self._check_response("pushplus", response)
                logger.info("PushPlus 推送成功（HTTP %s）", response.status_code)
                return True
            except (requests.exceptions.RequestException, PushResponseError) as exc:
                logger.warning(
                    "PushPlus 推送失败（尝试 %d/%d）：%s",
                    attempt,
                    PUSH_RETRIES,
                    _describe_error(exc),
                )
                self._retry_sleep(attempt)
        return False

    def push_telegram(self, content):
        url = self.telegram_url.format(self.token)
        payload = {"chat_id": self.chat_id, "text": content}
        for attempt in range(1, PUSH_RETRIES + 1):
            try:
                response = requests.post(
                    url, json=payload, proxies=self.proxies or None, timeout=TELEGRAM_TIMEOUT
                )
                self._check_response("telegram", response)
                logger.info("Telegram 推送成功（HTTP %s）", response.status_code)
                return True
            except Exception as exc:  # 代理失败时回退为直连
                logger.warning(
                    "Telegram 代理推送失败（尝试 %d/%d）：%s",
                    attempt,
                    PUSH_RETRIES,
                    _describe_error(exc),
                )
                try:
                    response = requests.post(url, json=payload, timeout=TELEGRAM_TIMEOUT)
                    self._check_response("telegram", response)
                    logger.info("Telegram 直连推送成功（HTTP %s）", response.status_code)
                    return True
                except Exception as inner_exc:
                    logger.warning(
                        "Telegram 推送失败（尝试 %d/%d）：%s",
                        attempt,
                        PUSH_RETRIES,
                        _describe_error(inner_exc),
                    )
            self._retry_sleep(attempt)
        return False

    def push_wxpusher(self, content, title):
        # 极简推送使用 POST JSON：GET 路径方式在正文含斜杠（URL 编码后为 %2F）时会返回 HTTP 400
        payload = {
            "spt": self.token,
            "content": content,
            "contentType": 3,
            "summary": title,
        }
        for attempt in range(1, PUSH_RETRIES + 1):
            try:
                response = requests.post(
                    self.wxpusher_simple_url,
                    json=payload,
                    headers=self.headers,
                    timeout=PUSH_TIMEOUT,
                )
                self._check_response("wxpusher", response)
                logger.info("WxPusher 推送成功（HTTP %s）", response.status_code)
                return True
            except (requests.exceptions.RequestException, PushResponseError) as exc:
                logger.warning(
                    "WxPusher 推送失败（尝试 %d/%d）：%s",
                    attempt,
                    PUSH_RETRIES,
                    _describe_error(exc),
                )
                self._retry_sleep(attempt)
        return False

    def push_serverchan(self, content, title):
        url = self.server_chan_url
        body = json.dumps({"title": title, "desp": content}).encode("utf-8")
        for attempt in range(1, PUSH_RETRIES + 1):
            try:
                response = requests.post(
                    url, data=body, headers=self.headers, timeout=PUSH_TIMEOUT
                )
                self._check_response("serverchan", response)
                logger.info("ServerChan 推送成功（HTTP %s）", response.status_code)
                return True
            except (requests.exceptions.RequestException, PushResponseError) as exc:
                logger.warning(
                    "ServerChan 推送失败（尝试 %d/%d）：%s",
                    attempt,
                    PUSH_RETRIES,
                    _describe_error(exc),
                )
                self._retry_sleep(attempt)
        return False

    def send(self, content, is_success=True, level="", title=""):
        resolved_title = title or self._title(is_success=is_success, level=level)
        if self.method == "pushplus":
            return self.push_pushplus(content, resolved_title)
        if self.method == "telegram":
            return self.push_telegram(content)
        if self.method == "wxpusher":
            return self.push_wxpusher(content, resolved_title)
        if self.method == "serverchan":
            return self.push_serverchan(content, resolved_title)
        logger.info("未配置可用的推送方式，跳过推送。")
        return False


def create_notifier(push_cfg, account=""):
    """根据有效 PushConfig 创建通知器；none / 无效 / 未配置返回 None"""
    if push_cfg is None or not push_cfg.enabled:
        return None
    return PushNotification(
        push_cfg.method, push_cfg.token, push_cfg.chat_id, account=account
    )
