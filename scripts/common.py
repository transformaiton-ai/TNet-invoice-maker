"""Shared helpers: the tool's home directory, the JSON store, dates, money, and holidays.

The store is one file, ``~/.tnet-invoice-maker/store.json`` (or
``$TNET_INVOICE_MAKER_HOME/store.json``), and it is the whole memory of the
tool: every customer, every logged hour, every day off, every draft. The
studio reads a snapshot of it; the scripts are the source of truth.
"""
import json
import os
import re
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

# Windows: piped output (as in Claude Code) uses the locale code page rather than UTF-8.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HOME = Path(os.environ.get("TNET_INVOICE_MAKER_HOME", Path.home() / ".tnet-invoice-maker"))
STORE_FILE = HOME / "store.json"

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]
MONTH_NUM = {name.lower(): i + 1 for i, name in enumerate(MONTHS)}
MONTH_NUM.update({"jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
                  "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12})
CURRENCY_SYMBOLS = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3", "ILS": "\u20aa"}


def empty_store():
    return {"customers": [], "entries": [], "days_off": [], "timers": {}, "drafts": []}


def load_store():
    if not STORE_FILE.exists():
        return empty_store()
    store = json.loads(STORE_FILE.read_text(encoding="utf-8"))
    for key in ("customers", "entries", "days_off", "timers", "drafts"):
        store.setdefault(key, [] if key not in ("timers",) else {})
    return store


def save_store(store):
    HOME.mkdir(parents=True, exist_ok=True)
    STORE_FILE.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")


def new_id():
    return "e" + uuid.uuid4().hex[:8]


def fmt_money(amount, currency="USD"):
    sym = CURRENCY_SYMBOLS.get(currency, currency + " ")
    return f"{sym}{amount:,.2f}"


def fmt_hours(hours):
    """8 -> '8', 7.88 -> '7.88'."""
    return ("%g" % hours)


def fmt_hm(hours):
    """7.88 -> '7h 53m'."""
    total = int(round(hours * 60))
    return f"{total // 60}h {total % 60:02d}m"


def round_quarter(hours):
    """Round to the nearest quarter hour — the way billable time is written."""
    return round(hours * 4) / 4


# ---------------------------------------------------------------- dates

def parse_date(text, ref=None):
    """One date from plain words. Royal writes 12.12.2026 (day.month.year).

    Accepts: 12.12.2026, 12/12/2026, 2026-12-12, 12 Dec 2026, Dec 12,
    today, yesterday, tomorrow. Returns a date, or None.
    """
    ref = ref or date.today()
    s = (text or "").strip().lower()
    if s in ("today",):
        return ref
    if s == "yesterday":
        return ref - timedelta(days=1)
    if s == "tomorrow":
        return ref + timedelta(days=1)
    m = re.match(r"^(\d{1,2})[./](\d{1,2})[./](\d{4})$", s)
    if m:
        d, mo, y = (int(x) for x in m.groups())
        return date(y, mo, d)
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        return date(y, mo, d)
    m = re.match(r"^(\d{1,2})[./](\d{1,2})$", s)
    if m:
        d, mo = (int(x) for x in m.groups())
        return date(ref.year, mo, d)
    m = re.match(r"^(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?$", s)
    if m and m.group(2) in MONTH_NUM:
        return date(int(m.group(3) or ref.year), MONTH_NUM[m.group(2)], int(m.group(1)))
    m = re.match(r"^([a-z]+)\s+(\d{1,2})(?:,?\s+(\d{4}))?$", s)
    if m and m.group(1) in MONTH_NUM:
        return date(int(m.group(3) or ref.year), MONTH_NUM[m.group(1)], int(m.group(2)))
    return None


def parse_month(text, ref=None):
    """A month from plain words: 2026-12, December 2026, Dec 2026, this month,
    last month, next month. Returns (year, month), or None."""
    ref = ref or date.today()
    s = (text or "").strip().lower()
    if s in ("this month", "current month"):
        return (ref.year, ref.month)
    if s == "last month":
        y, mo = (ref.year, ref.month - 1) if ref.month > 1 else (ref.year - 1, 12)
        return (y, mo)
    if s == "next month":
        y, mo = (ref.year, ref.month + 1) if ref.month < 12 else (ref.year + 1, 1)
        return (y, mo)
    m = re.match(r"^(\d{4})-(\d{1,2})$", s)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    m = re.match(r"^([a-z]+)\s+(\d{4})$", s)
    if m and m.group(1) in MONTH_NUM:
        return (int(m.group(2)), MONTH_NUM[m.group(1)])
    return None


def month_name(year, month):
    return f"{MONTHS[month - 1]} {year}"


def month_days(year, month):
    """Every date in the month."""
    first = date(year, month, 1)
    if month == 12:
        nxt = date(year + 1, 1, 1)
    else:
        nxt = date(year, month + 1, 1)
    out, d = [], first
    while d < nxt:
        out.append(d)
        d += timedelta(days=1)
    return out


# ---------------------------------------------------------------- holidays

def _nth_weekday(year, month, weekday, n):
    """The nth weekday (Monday=0) of a month."""
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7 + (n - 1) * 7)
    return d


def _last_weekday(year, month, weekday):
    d = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    d -= timedelta(days=(d.weekday() - weekday) % 7)
    return d


def _observed(d):
    """A fixed-date holiday that falls on Saturday is observed the Friday
    before; on Sunday, the Monday after. Returns (actual, observed)."""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def federal_holidays(year):
    """US federal holidays for a year: {date: name}. Observed days are
    included under their observed date, marked '(observed)'."""
    fixed = [
        (date(year, 1, 1), "New Year's Day"),
        (date(year, 6, 19), "Juneteenth"),
        (date(year, 7, 4), "Independence Day"),
        (date(year, 11, 11), "Veterans Day"),
        (date(year, 12, 25), "Christmas Day"),
    ]
    out = {}
    for d, name in fixed:
        obs = _observed(d)
        out[obs] = name + (" (observed)" if obs != d else "")
    out[_nth_weekday(year, 1, 0, 3)] = "Martin Luther King Jr. Day"
    out[_nth_weekday(year, 2, 0, 3)] = "Presidents' Day"
    out[_last_weekday(year, 5, 0)] = "Memorial Day"
    out[_nth_weekday(year, 9, 0, 1)] = "Labor Day"
    out[_nth_weekday(year, 10, 0, 2)] = "Columbus Day"
    th = _nth_weekday(year, 11, 3, 4)
    out[th] = "Thanksgiving Day"
    return dict(sorted(out.items()))


def is_holiday(d, days_off=None):
    """A holiday, or a personal day off the user added."""
    if d in federal_holidays(d.year):
        return federal_holidays(d.year)[d]
    for off in (days_off or []):
        if off.get("date") == d.isoformat():
            return off.get("note") or "Day off"
    return None


def workdays(year, month, days_off=None):
    """Weekdays (Mon-Fri) in the month that are not a holiday and not a day
    off. This is what 'all month, 8 hours a day except holidays' means."""
    out = []
    for d in month_days(year, month):
        if d.weekday() >= 5:
            continue
        if is_holiday(d, days_off):
            continue
        out.append(d)
    return out


def days_not_worked(year, month, store, customer_id=None):
    """Weekdays in the month with no logged entry for the customer (or any
    customer), split into holidays/days off and plain missing days."""
    worked = {e["date"] for e in store["entries"]
              if e["date"].startswith(f"{year:04d}-{month:02d}")
              and (customer_id is None or e["customer"] == customer_id)}
    missing, off = [], []
    for d in month_days(year, month):
        if d.weekday() >= 5:
            continue
        if d.isoformat() in worked:
            continue
        name = is_holiday(d, store.get("days_off"))
        if name:
            off.append((d, name))
        else:
            missing.append(d)
    return missing, off
