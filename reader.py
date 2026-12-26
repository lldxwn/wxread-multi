# reader.py 阅读核心逻辑（与账号无关，按传入的 AccountConfig 执行）
import hashlib
import json
import logging
import random
import time
import urllib.parse

import requests

from config import AccountConfig, book, chapter, data
from readdata import (
    ReadDataError,
    format_duration,
    get_today_read_seconds,
    plan_read_rounds,
)

# 加密盐及其它默认值
KEY = "3c5c8717f3daf09iop3423zafeqoi"
READ_URL = "https://weread.qq.com/web/book/read"
RENEW_URL = "https://weread.qq.com/web/login/renewal"
FIX_SYNCKEY_URL = "https://weread.qq.com/web/book/chapterInfos"
COOKIE_DATA_VARIANTS = [
    {"rq": "%2Fweb%2Fbook%2Fread", "ql": False},
    {"rq": "%2Fweb%2Fbook%2Fread", "ql": True},
    {"rq": "%2Fweb%2Fbook%2Fread"},
]
REQUEST_TIMEOUT = (10, 30)
SYNCKEY_REPAIR_LIMIT = 3
SYNCKEY_REPAIR_DELAY = 5
AUTH_ERROR_CODES = {-2012, -2013}
# 每轮阅读预计计入 30 秒；每 5 轮校准一次。
# 不设置单次轮次上限，运行时长受 GitHub Actions 单 Job 时长上限约束。
SECONDS_PER_ROUND = 30
CHECK_EVERY = 5
# 固定书籍章节连续失败达到该次数后，降级为“固定书籍 + 随机章节”
PIN_FALLBACK_AFTER_FAILS = 2
READ_FAIL_LIMIT = 3

# 从账号 curl body 中沿用设备相关字段，避免所有账号公用同一份模板标识
IDENTITY_FIELDS = ("appId", "ps", "pc")


class AccountError(RuntimeError):
    """单个账号运行失败（由 runner 统一记录日志并发送失败通知）"""


# 与浏览器 encodeURIComponent 保持一致的保留字符：
# JavaScript 不编码 A-Z a-z 0-9 - _ . ! ~ * ' ( )，Python quote 默认只保留 - _ . ~，
# 若直接使用 safe=''，sm 等字段里的 ( ) ' ! * 会被多编码，导致签名 s 与前端不一致。
JS_UNRESERVED_EXTRA = "-_.!~*'()"


def encode_data(data):
    """数据编码（对齐前端 encodeURIComponent 的行为）"""
    return '&'.join(
        f"{k}={urllib.parse.quote(str(data[k]), safe=JS_UNRESERVED_EXTRA)}"
        for k in sorted(data.keys())
    )


def cal_hash(input_string):
    """计算哈希值"""
    _7032f5 = 0x15051505
    _cc1055 = _7032f5
    length = len(input_string)
    _19094e = length - 1

    while _19094e > 0:
        _7032f5 = 0x7fffffff & (_7032f5 ^ ord(input_string[_19094e]) << (length - _19094e) % 30)
        _cc1055 = 0x7fffffff & (_cc1055 ^ ord(input_string[_19094e - 1]) << _19094e % 30)
        _19094e -= 2

    return hex(_7032f5 + _cc1055)[2:].lower()


def get_wr_skey(cfg):
    """刷新 cookie 密钥"""
    for cookie_data in COOKIE_DATA_VARIANTS:
        try:
            response = requests.post(
                RENEW_URL,
                headers=cfg.headers,
                cookies=cfg.cookies,
                data=json.dumps(cookie_data, separators=(',', ':')),
                timeout=REQUEST_TIMEOUT,
            )

            if 'wr_skey' in response.cookies:
                return response.cookies['wr_skey'][:8]
            else:
                continue
        except requests.RequestException as exc:
            logging.warning("refresh_cookie 请求失败，payload=%s，原因：%s", cookie_data, exc)
            continue

    return None


def fix_no_synckey(cfg):
    response = requests.post(
        FIX_SYNCKEY_URL,
        headers=cfg.headers,
        cookies=cfg.cookies,
        data=json.dumps({"bookIds": ["3300060341"]}, separators=(',', ':')),
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()


def refresh_cookie(cfg, strict=True):
    logging.info("刷新 cookie")
    new_skey = get_wr_skey(cfg)
    if new_skey:
        cfg.cookies['wr_skey'] = new_skey
        logging.info("密钥刷新成功。")
        logging.info("重新本次阅读。")
        return True

    if strict:
        raise AccountError("无法获取新密钥，当前登录状态可能已失效，终止运行。")

    logging.warning("启动时未获取到新密钥，保留现有 cookie 继续尝试阅读。")
    return False


def acquire_today_seconds(cfg):
    """查询今日阅读时长，失败时抛出 AccountError（由 run_reading 决定是否降级）"""
    try:
        seconds = get_today_read_seconds(cfg.api_key)
    except ReadDataError as exc:
        raise AccountError(f"查询今日阅读时长失败：{exc}") from exc
    logging.info("今日已阅读 %s（%d 秒）。", format_duration(seconds), seconds)
    return seconds


def build_initial_payload(cfg):
    """构造初始请求 payload，每个账号使用自己 curl 里的设备标识字段"""
    payload = dict(data)
    for key in IDENTITY_FIELDS:
        value = cfg.pin_data.get(key)
        if value not in (None, ''):
            payload[key] = value

    if cfg.pin_book:
        if not cfg.pin_data.get('b') or not cfg.pin_data.get('c'):
            raise AccountError(
                "已启用 pin_book，但未能从 curl 解析到书籍 b/c，"
                "无法只读指定书籍，终止运行。请重新在目标书籍页面抓包。"
            )
        payload.update(cfg.pin_data)
        logging.info("已固定书籍：b=%s***，本次不会切换书籍。", str(cfg.pin_data['b'])[:6])
    else:
        logging.info("未启用 pin_book，沿用随机书籍/章节。")

    return payload


def run_reading(cfg, refresh_print=None):
    """执行单个账号的阅读任务。

    成功返回结果字典；任何失败都抛出 AccountError，
    由 runner 决定如何记录日志、发送通知和设置退出码。
    """
    if cfg.error:
        raise AccountError(cfg.error)

    if refresh_print is None:
        def refresh_print(message):
            return None

    # renewal 失败不等于当前阅读会话已失效；启动时刷新失败也继续尝试阅读。
    refresh_cookie(cfg, strict=False)

    target_seconds = cfg.daily_target * 60
    today_seconds = None
    planned_rounds = cfg.read_num
    degraded_warning = ""

    if target_seconds > 0:
        if not cfg.api_key:
            logging.warning(
                "已配置 daily_target 但未配置 api_key，"
                "无法查询今日阅读时长，回退为 read_num 固定次数。"
            )
        else:
            logging.info("查询今日阅读时长（目标 %s）...", format_duration(target_seconds))
            try:
                today_seconds = acquire_today_seconds(cfg)
            except AccountError as exc:
                # 方案 1：查询失败（含 api_key 失效）时降级为按 read_num 执行
                degraded_warning = (
                    f"API Key 查询今日阅读时长失败，已降级为按 read_num={cfg.read_num} 次执行"
                    f"（{exc}）。请检查 API Key 是否失效。"
                )
                logging.warning(degraded_warning)
                today_seconds = None
            else:
                planned_rounds, remaining = plan_read_rounds(
                    today_seconds, target_seconds, SECONDS_PER_ROUND
                )
            if today_seconds is not None and planned_rounds == 0:
                message = (
                    f"今日阅读时长 {format_duration(today_seconds)} 已达到目标 "
                    f"{format_duration(target_seconds)}，跳过本次自动阅读。"
                )
                logging.info(message)
                return {
                    "status": "skipped",
                    "rounds": 0,
                    "planned_rounds": 0,
                    "target_seconds": target_seconds,
                    "today_before": today_seconds,
                    "today_after": today_seconds,
                    "message": message,
                }
            if today_seconds is not None:
                logging.info(
                    "距目标还差 %s，本次计划阅读 %d 次（每次约 %d 秒）。",
                    format_duration(remaining),
                    planned_rounds,
                    SECONDS_PER_ROUND,
                )

    payload = build_initial_payload(cfg)
    pinned_book_id = payload.get('b', '') if cfg.pin_book else ''

    index = 1
    last_time = int(time.time()) - 30
    synckey_repair_attempts = 0
    read_fail_attempts = 0
    chapter_fail_attempts = 0
    fallback_random_chapter = False
    fallback_warning = ""
    logging.info("一共需要阅读 %d 次。", planned_rounds)

    while index <= planned_rounds:
        payload.pop('s', None)
        if fallback_random_chapter:
            # 降级模式：书籍仍固定为 curl 里的 b，章节随机
            payload['b'] = pinned_book_id
            payload['c'] = random.choice(chapter)
        elif not cfg.pin_book:
            payload['b'] = random.choice(book)
            payload['c'] = random.choice(chapter)
        this_time = int(time.time())
        payload['ct'] = this_time
        payload['rt'] = this_time - last_time
        payload['ts'] = int(this_time * 1000) + random.randint(0, 1000)
        payload['rn'] = random.randint(0, 1000)
        payload['sg'] = hashlib.sha256(
            f"{payload['ts']}{payload['rn']}{KEY}".encode()
        ).hexdigest()
        payload['s'] = cal_hash(encode_data(payload))

        refresh_print(
            f"阅读进度: 第 {index}/{planned_rounds} 次，已完成 {(index - 1) * 0.5:.1f} 分钟"
        )
        try:
            response = requests.post(
                READ_URL,
                headers=cfg.headers,
                cookies=cfg.cookies,
                data=json.dumps(payload, separators=(',', ':')),
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            raise AccountError(f"阅读请求失败：{exc}") from exc

        try:
            res_data = response.json()
        except ValueError as exc:
            raise AccountError(
                f"read 接口返回非 JSON 响应，HTTP {response.status_code}。"
            ) from exc

        if 'succ' in res_data:
            if 'synckey' in res_data:
                synckey_repair_attempts = 0
                read_fail_attempts = 0
                chapter_fail_attempts = 0
                last_time = this_time
                index += 1
                time.sleep(30)
                refresh_print(
                    f"阅读进度: 第 {min(index, planned_rounds + 1) - 1}/{planned_rounds} 次，"
                    f"已完成 {(index - 1) * 0.5:.1f} 分钟"
                )

                # 每阅读 CHECK_EVERY 次校准一次真实时长，达标则提前结束
                if (
                    target_seconds > 0
                    and cfg.api_key
                    and today_seconds is not None
                    and (index - 1) % CHECK_EVERY == 0
                    and index <= planned_rounds
                ):
                    try:
                        checked_seconds = get_today_read_seconds(cfg.api_key)
                    except ReadDataError as exc:
                        logging.warning("中途查询今日阅读时长失败：%s", exc)
                    else:
                        logging.info(
                            "中途校准：今日已读 %s。", format_duration(checked_seconds)
                        )
                        if checked_seconds >= target_seconds:
                            logging.info("今日阅读时长已达标，提前结束阅读。")
                            break
            else:
                synckey_repair_attempts += 1
                if synckey_repair_attempts > SYNCKEY_REPAIR_LIMIT:
                    raise AccountError(
                        f"连续 {SYNCKEY_REPAIR_LIMIT} 次未恢复 synckey，终止运行。"
                    )

                logging.warning(
                    "无 synckey，尝试修复（%d/%d）...",
                    synckey_repair_attempts,
                    SYNCKEY_REPAIR_LIMIT,
                )
                try:
                    fix_no_synckey(cfg)
                except requests.RequestException as exc:
                    raise AccountError(f"synckey 修复请求失败：{exc}") from exc
                time.sleep(SYNCKEY_REPAIR_DELAY)
        else:
            err_code = res_data.get('errCode') or res_data.get('errcode')
            err_msg = res_data.get('errMsg')
            logging.warning(
                "read 接口返回异常：HTTP %s，errCode=%s，errMsg=%s",
                response.status_code,
                err_code,
                err_msg,
            )
            if not res_data:
                logging.warning(
                    "read 接口返回空对象（没有 succ/errCode 字段），通常是请求字段与签名不一致；"
                    "若启用了固定书籍，请检查 curl 的 sm 等字段是否含半角括号、单引号等特殊字符。"
                )

            if err_code in AUTH_ERROR_CODES:
                logging.warning("检测到登录/鉴权异常，尝试刷新 cookie...")
            else:
                logging.warning("未识别为已知鉴权错误，保留现有刷新流程尝试恢复...")

            # 固定书籍：非鉴权失败连续达到阈值后，降级为“固定书籍 + 随机章节”；
            # 降级后或鉴权失败仍连续达到上限则报错退出。
            if cfg.pin_book:
                read_fail_attempts += 1
                if err_code not in AUTH_ERROR_CODES:
                    chapter_fail_attempts += 1
                detail = (
                    "接口返回空响应（无 succ/errCode）"
                    if not err_code and not err_msg
                    else f"errCode={err_code}，errMsg={err_msg}"
                )
                if (
                    not fallback_random_chapter
                    and chapter_fail_attempts >= PIN_FALLBACK_AFTER_FAILS
                ):
                    fallback_random_chapter = True
                    read_fail_attempts = 0
                    chapter_fail_attempts = 0
                    fallback_warning = (
                        f"固定书籍章节连续 {PIN_FALLBACK_AFTER_FAILS} 次读取失败"
                        f"（{detail}），"
                        f"已降级为仅固定书籍（b={str(pinned_book_id)[:6]}***）+ 随机章节继续阅读。"
                    )
                    logging.warning(fallback_warning)
                    # 章节相关字段切回通用模板；appId/ps/pc 仍使用账号自己的
                    for key in ("ci", "co", "sm", "pr"):
                        payload[key] = data.get(key)
                    payload['b'] = pinned_book_id
                    payload['c'] = random.choice(chapter)
                elif read_fail_attempts >= READ_FAIL_LIMIT:
                    state = "（已降级为随机章节）" if fallback_random_chapter else ""
                    raise AccountError(
                        f"已固定书籍{state}，但连续 {READ_FAIL_LIMIT} 次阅读失败"
                        f"（{detail}），终止运行。"
                    )

            refresh_cookie(cfg)

    done_rounds = index - 1
    final_today = None
    if target_seconds > 0 and cfg.api_key and today_seconds is not None:
        try:
            final_today = get_today_read_seconds(cfg.api_key)
        except ReadDataError as exc:
            logging.warning("查询最终今日阅读时长失败：%s", exc)

    logging.info("阅读脚本已完成。")

    if target_seconds > 0 and cfg.api_key and final_today is not None:
        added_seconds = max(0, final_today - (today_seconds or 0))
        message = (
            f"微信读书自动阅读完成。\n"
            f"本次阅读 {done_rounds} 次，补充约 {format_duration(added_seconds)}。\n"
            f"今日累计 {format_duration(final_today)} / 目标 {format_duration(target_seconds)}。"
        )
        if final_today < target_seconds:
            message += "\n今日仍未达标，可再次运行继续补足。"
    else:
        message = f"微信读书自动阅读完成。\n阅读时长：{done_rounds * 0.5:.1f} 分钟。"

    warning_parts = [w for w in (degraded_warning, fallback_warning) if w]
    for warning in warning_parts:
        message += f"\n⚠️ {warning}"

    return {
        "status": "success",
        "rounds": done_rounds,
        "planned_rounds": planned_rounds,
        "target_seconds": target_seconds,
        "today_before": today_seconds,
        "today_after": final_today,
        "message": message,
        "degraded_warning": "\n".join(warning_parts),
    }
