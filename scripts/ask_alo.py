"""Ask ALO from the terminal — the same questions you ask in the studio.

  python scripts/ask_alo.py "how many hours did I work for Alex in December 2026?"
  python scripts/ask_alo.py "which days did I not work in December 2026?"
  python scripts/ask_alo.py "when was holiday in December 2026?"
  python scripts/ask_alo.py "what did I work on 12.12.2026?"
  python scripts/ask_alo.py "how much do I bill Alex for December 2026?"
  python scripts/ask_alo.py "am I checked in?"

ALO reads only the local hours table — the store on this computer. No key,
no upload. For a question it cannot answer from the table, it says so plainly
instead of guessing.
"""
import argparse
import re
import sys
from datetime import date, datetime, timedelta

from common import (days_not_worked, federal_holidays, fmt_hm, fmt_hours,
                    fmt_money, is_holiday, load_store, month_name,
                    parse_date, parse_month)
from customers import find_customer


def month_in(text, ref):
    """A month named in the question, defaulting to this month."""
    low = (text or "").lower()
    m = re.search(r"(20\d\d)-(\d{1,2})", low)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"((?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\s+20\d\d)", low)
    if m:
        return parse_month(m.group(1), ref)
    if "last month" in low:
        return parse_month("last month", ref)
    if "this month" in low or "in december" in low:
        return parse_month("this month", ref)
    return parse_month("this month", ref)


def entries_for(store, customer_id, year, month):
    return sorted([e for e in store["entries"]
                   if e["customer"] == customer_id
                   and e["date"].startswith(f"{year:04d}-{month:02d}")],
                  key=lambda e: e["date"])


def answer(store, question):
    q = (question or "").strip()
    low = q.lower()
    ref = date.today()

    if re.search(r"check ?in|checked in|am i working|working now", low):
        if not store["timers"]:
            return "No — nobody is checked in right now."
        lines = []
        for cid, t in store["timers"].items():
            start = datetime.fromisoformat(t["start"])
            el = (datetime.now() - start).total_seconds() / 3600
            lines.append(f"Yes — {cid}, checked in since {start.strftime('%H:%M')} ({fmt_hm(el)} so far).")
        return "\n".join(lines)

    # "what did I work on 12.12.2026?" / "what did I do on Dec 12?"
    m = re.search(r"(\d{1,2}[./]\d{1,2}[./]\d{4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\s+[a-z]+\s+\d{4}|[a-z]+\s+\d{1,2},?\s+\d{4})", low)
    if m and re.search(r"what did i (work|do)|what was i doing|what did i work on", low):
        d = parse_date(m.group(1), ref)
        if d:
            hits = [e for e in store["entries"] if e["date"] == d.isoformat()]
            if not hits:
                name = is_holiday(d, store.get("days_off"))
                if name:
                    return f"{d.isoformat()} was {name} — no work logged."
                if d.weekday() >= 5:
                    return f"{d.isoformat()} was a {'Saturday' if d.weekday() == 5 else 'Sunday'} — no work logged."
                return f"Nothing logged for {d.isoformat()}."
            return "\n".join(f"{e['customer']}: {fmt_hours(e['hours'])} hours"
                              + (f" ({e.get('start', '')}–{e.get('end', '')})" if e.get("start") else "")
                              + (f" — {e['notes']}" if e.get("notes") else "")
                              for e in hits)

    # "when was holiday" / "which days were holidays"
    if "holiday" in low:
        year, mo = month_in(q, ref)
        hols = {d: n for d, n in federal_holidays(year).items() if d.month == mo}
        offs = [o for o in store.get("days_off", [])
                if o["date"].startswith(f"{year:04d}-{mo:02d}")]
        lines = [f"Holidays in {month_name(year, mo)}:"]
        if not hols and not offs:
            lines.append("  None.")
        for d, n in sorted(hols.items()):
            lines.append(f"  {d.isoformat()} ({d.strftime('%A')}) — {n}")
        for o in sorted(offs, key=lambda x: x["date"]):
            lines.append(f"  {o['date']} — day off: {o.get('note', '')}")
        return "\n".join(lines)

    # "which days did I not work in December 2026?"
    if re.search(r"did (i|we) not work|days (i|we) (didn't|did not|missed)|not worked|days off", low):
        year, mo = month_in(q, ref)
        cid = None
        for c in store["customers"]:
            if c["id"].lower() in low or c["name"].lower() in low:
                cid = c["id"]
        missing, off = days_not_worked(year, mo, store, cid)
        label = f"in {month_name(year, mo)}" + (f" for {cid}" if cid else "")
        lines = [f"Days you did not work {label} (weekdays only):"]
        if missing:
            lines.append("  Not logged: " + ", ".join(d.isoformat() for d in missing))
        if off:
            lines.append("  Holidays / days off: " + ", ".join(f"{d.isoformat()} ({n})" for d, n in off))
        if not missing and not off:
            lines.append("  None — every weekday has hours logged.")
        return "\n".join(lines)

    # "how many hours did I work for Alex in December 2026?"
    if re.search(r"how many hours", low):
        year, mo = month_in(q, ref)
        cids = [c["id"] for c in store["customers"]
                if c["id"].lower() in low or c["name"].lower().split()[0] in low]
        if not cids:
            cids = [c["id"] for c in store["customers"]]
        lines = []
        grand = 0
        for cid in cids:
            entries = entries_for(store, cid, year, mo)
            h = sum(e["hours"] for e in entries)
            grand += h
            lines.append(f"{cid}: {fmt_hours(h)} hours ({fmt_hm(h)}) across {len(entries)} day(s) in {month_name(year, mo)}.")
        if len(cids) > 1:
            lines.append(f"Total: {fmt_hours(grand)} hours.")
        return "\n".join(lines) if lines else "No customers yet."

    # "how much do I bill Alex for December 2026?"
    if re.search(r"how much.*bill|what.*(invoice|charge)|how much.*(owe|owed)", low):
        year, mo = month_in(q, ref)
        cids = [c["id"] for c in store["customers"]
                if c["id"].lower() in low or c["name"].lower().split()[0] in low]
        if not cids:
            return "Which customer? For example: 'how much do I bill Alex for December 2026?'"
        lines = []
        for cid in cids:
            c = find_customer(store, cid)
            entries = entries_for(store, cid, year, mo)
            h = sum(e["hours"] for e in entries)
            lines.append(f"{c['name']}, {month_name(year, mo)}: {fmt_hours(h)} hours × "
                         f"{fmt_money(c.get('hourly_rate', 0), c.get('currency', 'USD'))} = "
                         f"{fmt_money(h * c.get('hourly_rate', 0), c.get('currency', 'USD'))}.")
        return "\n".join(lines)

    return ("I can answer from your hours table — try one of these:\n"
            "  'how many hours did I work for Alex in December 2026?'\n"
            "  'which days did I not work in December 2026?'\n"
            "  'when was holiday in December 2026?'\n"
            "  'what did I work on 12.12.2026?'\n"
            "  'how much do I bill Alex for December 2026?'\n"
            "  'am I checked in?'")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="?", default="")
    ap.add_argument("--question", dest="q2", default="")
    args = ap.parse_args()
    question = args.question or args.q2
    if not question:
        sys.exit("Ask me something about your hours. For example:\n"
                 "  python scripts/ask_alo.py \"which days did I not work in December 2026?\"")
    print(answer(load_store(), question))


if __name__ == "__main__":
    main()
