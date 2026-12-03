"""Shop Days: calendar days in the shop's timezone (Asia/Bangkok)."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

SHOP_TIMEZONE = ZoneInfo("Asia/Bangkok")


def shop_now() -> datetime:
    """The current time in the shop's timezone, as a naive datetime."""
    return datetime.now(SHOP_TIMEZONE).replace(tzinfo=None)


def shop_today() -> date:
    return shop_now().date()


def last_complete_shop_day() -> date:
    """Yesterday: the newest Shop Day whose Sales are final. Today is still in progress."""
    return shop_today() - timedelta(days=1)


def utc_timestamp_for(shop_day: date) -> str:
    """Midday of a Shop Day as a UTC timestamp string, the format transactions are stored in."""
    midday = datetime.combine(shop_day, time(12), tzinfo=SHOP_TIMEZONE)
    return midday.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
