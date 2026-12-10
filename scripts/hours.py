"""The hours table: everything logged, for every customer.

  python scripts/hours.py --list --customer alex --month 2026-12
  python scripts/hours.py --summary --customer alex --month 2026-12
  python scripts/hours.py --summary --month 2026-12
  python scripts/hours.py --edit --id e1a2b3c4 --hours 7.5 --notes "ClickUp migration"
  python scripts/hours.py --delete --id e1a2b3c4
  python scripts/hours.py --add-day-off 2026-12-24 --note "Christmas Eve — office closed"
  python scripts/hours.py --list-days-off
  python scripts/hours.py --remove-day-off 2026-12-24

The table is the memory of the tool. If you forget what you worked on a
given day, look here first — it is the same table the studio shows.
"""
import argparse
import sys
from datetime import date

from common import (days_not_worked, federal_holidays, fmt_hm, fmt_hours,
                    fmt_money, is_holiday, load_store, month_name,
                    parse_date, parse_month, save_store)
from customers import find_customer


def entries_for(store, customer=None, month=None):
    out = [e for e in store["entries"]
           if (customer is None or e["customer"] == customer)
           and (month is None or e["date"].startswith(f"{month[0]:04d}-{month[1]:02d}"))]
    return sorted(out, key=lambda e: (e["date"], e["customer"]))


def print_table(entries, store):
    if not entries:
        print("Nothing logged yet.")
        return
    print(f"{'ID':<10} {'Date':<11} {'Customer':<14} {'Hours':>6}  {'Time':<12} Notes")
    print("-" * 90)
    for e in entries:
        span = f"{e.get('start', '')}–{e.get('end', '')}" if e.get("start") else ""
        print(f"{e['id']:<10} {e['date']:<11} {e['customer']:<14} {fmt_hours(e['hours']):>6}  {span:<12} {e.get('notes', '')}")
    total = sum(e["hours"] for e in entries)
    print("-" * 90)
    print(f"Total: {fmt_hours(total)} hours ({fmt_hm(total)}) across {len(entries)} day(s).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--customer")
    ap.add_argument("--month", help="YYYY-MM")
    ap.add_argument("--edit")
    ap.add_argument("--delete")
    ap.add_argument("--hours", type=float)
    ap.add_argument("--notes")
    ap.add_argument("--date")
    ap.add_argument("--add-day-off")
    ap.add_argument("--remove-day-off")
    ap.add_argument("--list-days-off", action="store_true")
    ap.add_argument("--note", default="")
    args = ap.parse_args()
    store = load_store()
    month = parse_month(args.month) if args.month else None

    if args.list_days_off:
        print("US federal holidays are built in. Your own days off:")
        if not store["days_off"]:
            print("  (none yet)")
        for off in sorted(store["days_off"], key=lambda o: o["date"]):
            print(f"  {off['date']}  {off.get('note', '')}")
        return

    if args.add_day_off:
        d = parse_date(args.add_day_off)
        if d is None:
            sys.exit(f"Cannot read that date: {args.add_day_off}")
        if any(o["date"] == d.isoformat() for o in store["days_off"]):
            print(f"{d.isoformat()} is already a day off.")
            return
        store["days_off"].append({"date": d.isoformat(), "note": args.note})
        save_store(store)
        print(f"Added a day off: {d.isoformat()} ({args.note or 'no note'}).")
        print("'All month except holidays' will skip it from now on.")
        return

    if args.remove_day_off:
        d = parse_date(args.remove_day_off)
        if d is None:
            sys.exit(f"Cannot read that date: {args.remove_day_off}")
        before = len(store["days_off"])
        store["days_off"] = [o for o in store["days_off"] if o["date"] != d.isoformat()]
        if len(store["days_off"]) == before:
            print(f"{d.isoformat()} was not a day off.")
            return
        save_store(store)
        print(f"Removed the day off: {d.isoformat()}.")
        return

    if args.edit:
        e = next((x for x in store["entries"] if x["id"] == args.edit), None)
        if not e:
            sys.exit(f"No entry '{args.edit}'.")
        if args.hours is not None:
            e["hours"] = args.hours
        if args.notes is not None:
            e["notes"] = args.notes
        if args.date:
            d = parse_date(args.date)
            if d is None:
                sys.exit(f"Cannot read that date: {args.date}")
            e["date"] = d.isoformat()
        save_store(store)
        print(f"Updated entry {e['id']}: {e['date']} {e['customer']} {fmt_hours(e['hours'])} h — {e.get('notes', '')}")
        return

    if args.delete:
        before = len(store["entries"])
        store["entries"] = [x for x in store["entries"] if x["id"] != args.delete]
        if len(store["entries"]) == before:
            sys.exit(f"No entry '{args.delete}'.")
        save_store(store)
        print(f"Deleted entry {args.delete}.")
        return

    if args.summary:
        entries = entries_for(store, args.customer, month)
        if not entries:
            print("Nothing logged for that customer/month.")
            return
        total = sum(e["hours"] for e in entries)
        label = f"{args.customer or 'all customers'} — {month_name(*month) if month else 'all time'}"
        print(f"{label}: {fmt_hours(total)} hours ({fmt_hm(total)}) across {len(entries)} day(s).")
        if args.customer:
            c = find_customer(store, args.customer)
            if c and c.get("hourly_rate"):
                print(f"Billable at {fmt_money(c['hourly_rate'], c.get('currency', 'USD'))}/h: "
                      f"{fmt_money(total * c['hourly_rate'], c.get('currency', 'USD'))}")
        if month:
            missing, off = days_not_worked(month[0], month[1], store, args.customer)
            if missing:
                print(f"Days not worked (not holidays): {', '.join(d.isoformat() for d in missing)}")
            if off:
                print("Holidays / days off: " + ", ".join(f"{d.isoformat()} ({n})" for d, n in off))
        return

    if args.list:
        print_table(entries_for(store, args.customer, month), store)
        return

    ap.print_help()


if __name__ == "__main__":
    main()
