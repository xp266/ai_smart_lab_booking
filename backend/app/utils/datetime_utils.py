from datetime import UTC, datetime, timedelta

LOCAL_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def to_local_str(value: datetime | None) -> str | None:
    """把数据库中的 UTC 时间转成本地时间字符串"""
    if value is None:
        return None
    return value.replace(tzinfo=UTC).astimezone().strftime(LOCAL_TIME_FORMAT)


def local_date_to_utc_naive(date_str: str, *, next_day: bool = False) -> datetime:
    """把本地日期转成 UTC 时间，next_day 为 True 时取次日零点作为开区间上界"""
    day = datetime.strptime(date_str, "%Y-%m-%d")
    if next_day:
        day += timedelta(days=1)
    return day.astimezone(UTC).replace(tzinfo=None)
