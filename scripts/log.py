"""Log work — three ways in, one hours table.

  # 1. Tell ALO in chat (this script is what ALO runs):
  python scripts/log.py --text "I worked 7 hours on 12.12.2026"
  python scripts/log.py --text "I worked 8 hours today on the ClickUp migration for Alex"
  python scripts/log.py --text "I worked all month 8 hours a day except holidays" --month 2026-12 --customer alex
  python scripts/log.py --text "I worked this week 8 hours a day" --customer alex
  python scripts/log.py --text "I worked Dec 1 to Dec 15, 8 hours a day" --customer alex

  # 2. Check in / check out — the day tracker. It measures the time:
  python scripts/log.py --check-in --customer alex
  python scripts/log.py --check-out --note "ClickUp tasks and the monthly invoice"
  python scripts/log.py --timer-status

  # 3. A screenshot of a task system (ClickUp, anything): your assistant reads
  # the screenshot and writes entries.json; this script checks it and logs it:
  python scripts/log.py --screenshot entries.json

  # Or import entries directly (also what the studio exports):
  python scripts/log.py --import entries.json

One entry per customer per day: logging the same day again updates it, it never
duplicates it. Use --allow-multiple if a day really has two separate shifts.
"""
import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from common import (HOME, federal_holidays, fmt_hm, fmt_hours, is_holiday,
                    load_store, month_days, month_name, new_id, parse_date,
                    parse_month, round_quarter, save_store, workdays)
from customers import find_customer

MAX_SHIFT_HOURS = 14  # a check-out longer than this is almost certainly a forgotten timer


# ---------------------------------------------------------------- chat parsing

def match_customer(store, text):
    """A customer named in the sentence ('for Alex', 'Alex'), or None."""
    low = " " + (text or "").lower() + " "
    for c in store["customers"]:
        for needle in (c["id"], c["name"]):
            if needle and (" " + needle.lower() + " " in low or low.strip().endswith(needle.lower())):
                return c["id"]
        first = c["name"].split()[0].lower()
        if re.search(rf"\bfor {re.escape(first)}\b", low) or re.search(rf"\b{re.escape(first)}'s\b", low):
            return c["id"]
    return None


def parse_hours(text):
    """'7 hours', '7.5 hours', '7h 30m', '7:30' -> hours as a float, or None."""
    s = (text or "").lower()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:hours?|hrs?|h)\b", s)
    if m:
        return float(m.group(1).replace(",", "."))
    m = re.search(r"(\d+)\s*h\s*(\d+)\s*m\b", s)
    if m:
        return int(m.group(1)) + int(m.group(2)) / 60
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", s)
    if m:
        return int(m.group(1)) + int(m.group(2)) / 60
    return None


def extract_note(text):
    """What was done: 'on the ClickUp migration', 'doing X'. Returns '' if none."""
    s = text or ""
    m = re.search(r"\bon\s+(.+)$", s, re.IGNORECASE)
    if m:
        note = m.group(1).strip()
        note = re.sub(r"\s+for\s+\S+(\s+\S+)?\s*$", "", note).strip()
        return note
    return ""


def parse_fragment(fragment, store, ref, default_customer, default_month):
    """One sentence -> (entries, action). Action is 'check-in' / 'check-out' / None."""
    s = (fragment or "").strip()
    low = s.lower()
    if not s:
        return [], None, []
    if re.search(r"\b(started working|start working|check ?in|clock ?in)\b", low):
        return [], "check-in", []
    if re.search(r"\b(finished working|finish working|done working|check ?out|clock ?out|stopped working)\b", low):
        return [], "check-out", []

    customer = match_customer(store, s) or default_customer
    if not customer:
        if store["customers"]:
            customer = store["customers"][0]["id"]
        else:
            raise SystemExit("No customers yet — add one first: python scripts/customers.py --add --id alex --name \"Alex\" --rate 85")
    hours = parse_hours(s)
    note = extract_note(s)

    # "all month 8 hours a day except holidays" / "this week" / "last week" / "Dec 1 to Dec 15"
    span = None
    if "all month" in low or "whole month" in low or "every day this month" in low:
        span = ("month", default_month or (ref.year, ref.month))
    elif "this week" in low:
        monday = ref - timedelta(days=ref.weekday())
        span = ("range", monday, monday + timedelta(days=4))
    elif "last week" in low:
        monday = ref - timedelta(days=ref.weekday() + 7)
        span = ("range", monday, monday + timedelta(days=4))
    else:
        m = re.search(r"(\d{1,2})[./-](\d{1,2})(?:[./-](\d{4}))?\s*(?:to|-)\s*(\d{1,2})[./-](\d{1,2})(?:[./-](\d{4}))?", low)
        if m:
            y = int(m.group(3) or m.group(6) or ref.year)
            span = ("range", date(y, int(m.group(2)), int(m.group(1))),
                    date(y, int(m.group(5)), int(m.group(4))))
        else:
            m = re.search(r"([a-z]+)\s+(\d{1,2})\s*(?:to|-)\s*([a-z]+)\s+(\d{1,2})", low)
            if m:
                from common import MONTH_NUM
                y = ref.year
                span = ("range", date(y, MONTH_NUM[m.group(1)], int(m.group(2))),
                        date(y, MONTH_NUM[m.group(3)], int(m.group(4))))
    if span:
        if hours is None:
            raise SystemExit("How many hours a day? For example: 'I worked all month 8 hours a day except holidays'.")
        every_day = "every day" in low and "except holidays" not in low
        days = []
        if span[0] == "month":
            y, mo = span[1]
            days = [d for d in month_days(y, mo) if every_day or d.weekday() < 5]
        else:
            d = span[1]
            while d <= span[2]:
                if every_day or d.weekday() < 5:
                    days.append(d)
                d += timedelta(days=1)
        # Days skipped because they are holidays or days off — kept aside so
        # the caller can warn if hours were already logged on one of them.
        skipped = []
        if "except holidays" in low or "excluding holidays" in low or not every_day:
            kept = []
            for d in days:
                name = is_holiday(d, store.get("days_off"))
                if name:
                    skipped.append((d, name, customer))
                else:
                    kept.append(d)
            days = kept
        entries = [{"date": d.isoformat(), "customer": customer, "hours": hours,
                    "notes": note, "source": "chat"} for d in days]
        return entries, None, skipped

    # One day: "I worked 7 hours on 12.12.2026" / "I worked 8 hours today"
    d = None
    m = re.search(r"\b(?:on\s+)?(\d{1,2}[./]\d{1,2}[./]\d{4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[a-z]+\s+\d{4}|[a-z]+\s+\d{1,2},?\s+\d{4})\b", low)
    if m:
        d = parse_date(m.group(1), ref)
    elif "today" in low:
        d = ref
    elif "yesterday" in low:
        d = ref - timedelta(days=1)
    if d is None:
        raise SystemExit(f"Could not work out the day in: '{s}'. Try 'I worked 7 hours on 12.12.2026' or 'I worked 8 hours today'.")
    if hours is None:
        raise SystemExit(f"Could not work out the hours in: '{s}'. Try 'I worked 7 hours on 12.12.2026'.")
    return [{"date": d.isoformat(), "customer": customer, "hours": hours,
             "notes": note, "source": "chat"}], None, []


# ---------------------------------------------------------------- store writes

def upsert_entry(store, entry, allow_multiple=False):
    """One entry per customer per day: logging the same day again updates it."""
    if not allow_multiple:
        for e in store["entries"]:
            if e["customer"] == entry["customer"] and e["date"] == entry["date"]:
                e["hours"] = entry["hours"]
                e["notes"] = entry.get("notes") or e.get("notes", "")
                e["source"] = entry.get("source", e.get("source", "chat"))
                if entry.get("start"):
                    e["start"] = entry["start"]
                if entry.get("end"):
                    e["end"] = entry["end"]
                return e, True
    entry = dict(entry)
    entry.setdefault("id", new_id())
    store["entries"].append(entry)
    return entry, False


def validate_entries(raw):
    """Entries from a file (screenshot read, or studio export): check the shape."""
    if isinstance(raw, dict):
        raw = raw.get("entries", [])
    if not isinstance(raw, list):
        raise SystemExit("The file must hold a list of entries, or {\"entries\": [...]}.")
    out = []
    for i, e in enumerate(raw):
        if not isinstance(e, dict):
            raise SystemExit(f"Entry {i} is not an object.")
        for field in ("date", "customer", "hours"):
            if field not in e:
                raise SystemExit(f"Entry {i} is missing '{field}': {e}")
        try:
            d = parse_date(str(e["date"]))
        except Exception:
            raise SystemExit(f"Entry {i} has a date I cannot read: {e['date']}")
        if d is None:
            raise SystemExit(f"Entry {i} has a date I cannot read: {e['date']}")
        out.append({"id": e.get("id") or new_id(), "date": d.isoformat(),
                    "customer": str(e["customer"]),
                    "hours": float(e["hours"]),
                    "start": e.get("start", ""), "end": e.get("end", ""),
                    "notes": e.get("notes", "") or e.get("task", ""),
                    "source": e.get("source", "import")})
    return out


# ---------------------------------------------------------------- timer

def check_in(store, customer, note=""):
    if store["timers"].get(customer):
        started = store["timers"][customer]["start"]
        print(f"Already checked in for {customer} since {started}. Check out first.")
        return
    store["timers"][customer] = {"start": datetime.now().isoformat(timespec="seconds"),
                                  "note": note}
    save_store(store)
    print(f"Checked in for {customer} at {datetime.now().strftime('%H:%M')}.")
    print("Say 'I finished working' (or run --check-out) when you stop — it measures the time.")


def check_out(store, customer, note=""):
    timer = store["timers"].get(customer)
    if not timer:
        print(f"No active check-in for {customer}. Say 'I started working' first.")
        return None
    start = datetime.fromisoformat(timer["start"])
    now = datetime.now()
    elapsed = (now - start).total_seconds() / 3600
    if elapsed > MAX_SHIFT_HOURS:
        print(f"That check-in started {fmt_hm(elapsed)} ago — over {MAX_SHIFT_HOURS} hours.")
        print("That is almost certainly a timer you forgot to stop. Nothing was logged.")
        print("Log the day by hand instead: --text \"I worked 8 hours today\"")
        del store["timers"][customer]
        save_store(store)
        return None
    hours = round_quarter(elapsed)
    entry = {"date": start.date().isoformat(), "customer": customer, "hours": hours,
             "start": start.strftime("%H:%M"), "end": now.strftime("%H:%M"),
             "notes": note or timer.get("note", ""),
             "source": "timer"}
    entry, updated = upsert_entry(store, entry)
    del store["timers"][customer]
    save_store(store)
    print(f"Checked out for {customer} at {now.strftime('%H:%M')}.")
    print(f"Worked {fmt_hm(elapsed)} ({start.strftime('%H:%M')}–{now.strftime('%H:%M')}) — logged {fmt_hours(hours)} hours for {start.date().isoformat()}.")
    if hours != round(elapsed, 2):
        print(f"(Rounded to the nearest quarter hour for billing: {fmt_hours(hours)} h.)")
    return entry


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--customer")
    ap.add_argument("--month", help="YYYY-MM, for 'all month' sentences")
    ap.add_argument("--check-in", action="store_true")
    ap.add_argument("--check-out", action="store_true")
    ap.add_argument("--note", default="")
    ap.add_argument("--timer-status", action="store_true")
    ap.add_argument("--screenshot")
    ap.add_argument("--import", dest="import_file")
    ap.add_argument("--allow-multiple", action="store_true")
    args = ap.parse_args()
    store = load_store()
    ref = date.today()
    default_month = parse_month(args.month, ref) if args.month else None

    if args.timer_status:
        if not store["timers"]:
            print("No one is checked in right now.")
            return
        for cid, t in store["timers"].items():
            start = datetime.fromisoformat(t["start"])
            print(f"{cid}: checked in since {start.strftime('%Y-%m-%d %H:%M')} "
                  f"({fmt_hm((datetime.now() - start).total_seconds() / 3600)} so far)")
        return

    if args.check_in:
        cid = args.customer or (store["customers"][0]["id"] if store["customers"] else None)
        if not cid:
            sys.exit("No customers yet — add one first.")
        check_in(store, cid, args.note)
        return

    if args.check_out:
        cid = args.customer or (store["customers"][0]["id"] if store["customers"] else None)
        if not cid:
            sys.exit("No customers yet — add one first.")
        check_out(store, cid, args.note)
        return

    if args.screenshot or args.import_file:
        path = Path(args.screenshot or args.import_file).expanduser()
        if not path.exists():
            sys.exit(f"File not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries = validate_entries(raw)
        unknown = {e["customer"] for e in entries} - {c["id"] for c in store["customers"]}
        if unknown:
            sys.exit(f"Unknown customer(s) in the file: {', '.join(sorted(unknown))}. Add them first with customers.py --add.")
        n_new = n_upd = 0
        for e in entries:
            _, updated = upsert_entry(store, e, args.allow_multiple)
            n_new += 0 if updated else 1
            n_upd += 1 if updated else 0
        save_store(store)
        kind = "screenshot" if args.screenshot else "import"
        print(f"Logged {len(entries)} entries from the {kind} file ({n_new} new, {n_upd} updated).")
        total = sum(e["hours"] for e in entries)
        print(f"Total: {fmt_hours(total)} hours.")
        return

    if args.text:
        all_entries, actions, skipped = [], set(), []
        for fragment in args.text:
            for piece in re.split(r"[;\n]+", fragment):
                entries, action, skip = parse_fragment(piece, store, ref, args.customer, default_month)
                all_entries.extend(entries)
                skipped.extend(skip)
                if action:
                    actions.add(action)
        for action in sorted(actions):
            cid = args.customer or (store["customers"][0]["id"] if store["customers"] else None)
            if action == "check-in":
                check_in(store, cid, args.note)
            else:
                check_out(store, cid, args.note)
            store = load_store()
        if all_entries:
            n_new = n_upd = 0
            for e in all_entries:
                _, updated = upsert_entry(store, e, args.allow_multiple)
                n_new += 0 if updated else 1
                n_upd += 1 if updated else 0
            save_store(store)
            days = sorted({e["date"] for e in all_entries})
            total = sum(e["hours"] for e in all_entries)
            by_customer = {}
            for e in all_entries:
                by_customer[e["customer"]] = by_customer.get(e["customer"], 0) + e["hours"]
            print(f"Logged {len(all_entries)} day(s) ({days[0]} to {days[-1]}): "
                  + ", ".join(f"{c}: {fmt_hours(h)} h" for c, h in sorted(by_customer.items()))
                  + f" — {fmt_hours(total)} hours in total ({n_new} new, {n_upd} updated).")
            holidays = [d for d in days if is_holiday(date.fromisoformat(d), store.get("days_off"))]
            if holidays:
                print("Note: these days are holidays/days off but were logged anyway, because you said so:")
                print("  " + ", ".join(holidays))
            stale = [(d, n) for d, n, c in skipped
                     if any(e["date"] == d.isoformat() and e["customer"] == c for e in store["entries"])]
            if stale:
                print("Note: these days already have hours logged, but they are now holidays/days off.")
                print("The hours were left as they are — nothing is deleted without you saying so:")
                for d, n in stale:
                    print(f"  {d.isoformat()} ({n}) — remove it with: hours.py --delete <id> (see --list)")
                print("Or keep them: they stay billable until you remove them.")
        return

    ap.print_help()


if __name__ == "__main__":
    main()
