import re
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import settings

LOCAL_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def business_now() -> datetime:
    """业务日期使用配置时区，保持预约规则与部署主机时区无关。"""
    return datetime.now(ZoneInfo(settings.APP_TIMEZONE))


def normalize_time(value: str | None) -> str | None:
    """校验时间并补齐小时，兼容历史数据中的 9:00。"""
    if value is not None and not isinstance(value, str):
        raise ValueError("时间格式必须为 HH:MM")
    if value is None or not value.strip():
        return None
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,2}:[0-9]{2}", value):
        raise ValueError("时间格式必须为 HH:MM")
    try:
        return datetime.strptime(value, "%H:%M").strftime("%H:%M")
    except ValueError as exc:
        raise ValueError("时间必须在 00:00 到 23:59 之间") from exc


def to_local_str(value: datetime | None) -> str | None:
    """把数据库中的 UTC 时间转成本地时间字符串"""
    if value is None:
        return None
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    return aware.astimezone(ZoneInfo(settings.APP_TIMEZONE)).strftime(LOCAL_TIME_FORMAT)


def local_date_to_utc_naive(date_str: str, *, next_day: bool = False) -> datetime:
    """把本地日期转成 UTC 时间，next_day 为 True 时取次日零点作为开区间上界"""
    day = datetime.strptime(date_str, "%Y-%m-%d")
    if next_day:
        day += timedelta(days=1)
    return (
        day.replace(tzinfo=ZoneInfo(settings.APP_TIMEZONE))
        .astimezone(UTC)
        .replace(tzinfo=None)
    )
