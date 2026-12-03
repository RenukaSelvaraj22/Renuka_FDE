import calendar
from datetime import date


def add_months(d: date, months: int) -> date:
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def renewal_bucket(days_left: int | None) -> int | None:
    """Map days-to-expiry onto the 30/60/90 alert buckets."""
    if days_left is None or days_left < 0 or days_left > 90:
        return None
    if days_left <= 30:
        return 30
    if days_left <= 60:
        return 60
    return 90
