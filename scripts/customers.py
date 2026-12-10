"""Customers: one profile per customer, each with its own formats.

  python scripts/customers.py --list
  python scripts/customers.py --add --id alex --name "Alex Consulting Ltd" --rate 85
  python scripts/customers.py --show --id alex
  python scripts/customers.py --edit --id alex --rate 90 --invoice-format weekly
  python scripts/customers.py --set-example-timesheet --id alex --file examples/example-timesheet-alex.html
  python scripts/customers.py --set-example-invoice --id alex --file examples/example-invoice-alex.html
  python scripts/customers.py --remove --id alex

A customer carries: name and contact info (what goes on the invoice), the
hourly rate and currency, which timesheet format and which invoice format to
use, and optionally an uploaded example timesheet and invoice to imitate.
When you pick a customer, the formats switch to theirs automatically.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

from common import HOME, load_store, save_store

TIMESHEET_FORMATS = ("simple", "detailed", "weekly")
INVOICE_FORMATS = ("single", "weekly", "daily")


def find_customer(store, cid):
    for c in store["customers"]:
        if c["id"] == cid:
            return c
    return None


def print_customer(c):
    print(f"{c['id']}: {c['name']}")
    for k in ("contact", "address", "email"):
        if c.get(k):
            print(f"  {k}: {c[k]}")
    print(f"  rate: {c.get('currency', 'USD')} {c.get('hourly_rate', 0)}/hour")
    print(f"  timesheet format: {c.get('timesheet_format', 'detailed')}  "
          f"invoice format: {c.get('invoice_format', 'weekly')}")
    print(f"  invoice prefix: {c.get('invoice_prefix', 'INV-')}  "
          f"next invoice no: {c.get('next_invoice_no', 1)}")
    if c.get("timesheet_example"):
        print(f"  example timesheet: {c['timesheet_example']}")
    if c.get("invoice_example"):
        print(f"  example invoice: {c['invoice_example']}")
    if c.get("notes"):
        print(f"  notes: {c['notes']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--show")
    ap.add_argument("--add", action="store_true")
    ap.add_argument("--edit")
    ap.add_argument("--remove")
    ap.add_argument("--id")
    ap.add_argument("--name")
    ap.add_argument("--contact")
    ap.add_argument("--address")
    ap.add_argument("--email")
    ap.add_argument("--rate", type=float)
    ap.add_argument("--currency")
    ap.add_argument("--timesheet-format", choices=TIMESHEET_FORMATS)
    ap.add_argument("--invoice-format", choices=INVOICE_FORMATS)
    ap.add_argument("--invoice-prefix")
    ap.add_argument("--consultant")
    ap.add_argument("--notes")
    ap.add_argument("--set-example-timesheet", action="store_true")
    ap.add_argument("--set-example-invoice", action="store_true")
    ap.add_argument("--file")
    args = ap.parse_args()
    store = load_store()

    if args.list:
        if not store["customers"]:
            print("No customers yet. Add one with --add --id <id> --name \"<name>\" --rate <hourly rate>.")
            return
        for c in store["customers"]:
            print_customer(c)
        return

    if args.show:
        c = find_customer(store, args.show)
        if not c:
            print(f"No customer '{args.show}'. See --list.")
            return
        print_customer(c)
        return

    if args.add:
        if not args.id or not args.name:
            sys.exit("--add needs --id and --name.")
        if find_customer(store, args.id):
            sys.exit(f"Customer '{args.id}' already exists. Use --edit.")
        store["customers"].append({
            "id": args.id, "name": args.name,
            "contact": args.contact or "", "address": args.address or "",
            "email": args.email or "",
            "hourly_rate": args.rate if args.rate is not None else 0,
            "currency": args.currency or "USD",
            "timesheet_format": args.timesheet_format or "detailed",
            "invoice_format": args.invoice_format or "weekly",
            "invoice_prefix": args.invoice_prefix or "INV-",
            "next_invoice_no": 1,
            "consultant": args.consultant or "Royal Dean",
            "timesheet_example": None, "invoice_example": None,
            "notes": args.notes or "",
        })
        save_store(store)
        print(f"Added customer '{args.id}' ({args.name}).")
        print("Upload an example timesheet/invoice to imitate with --set-example-timesheet / --set-example-invoice,")
        print("or leave it — the built-in templates are used instead.")
        return

    if args.edit:
        c = find_customer(store, args.edit)
        if not c:
            sys.exit(f"No customer '{args.edit}'.")
        for field, val in (("name", args.name), ("contact", args.contact),
                           ("address", args.address), ("email", args.email),
                           ("currency", args.currency),
                           ("timesheet_format", args.timesheet_format),
                           ("invoice_format", args.invoice_format),
                           ("invoice_prefix", args.invoice_prefix),
                           ("consultant", args.consultant), ("notes", args.notes)):
            if val is not None:
                c[field] = val
        if args.rate is not None:
            c["hourly_rate"] = args.rate
        save_store(store)
        print(f"Updated customer '{args.edit}'.")
        return

    if args.remove:
        c = find_customer(store, args.remove)
        if not c:
            sys.exit(f"No customer '{args.remove}'.")
        store["customers"] = [x for x in store["customers"] if x["id"] != args.remove]
        save_store(store)
        print(f"Removed customer '{args.remove}'. Their logged hours stay in the hours table.")
        return

    if args.set_example_timesheet or args.set_example_invoice:
        # --id names the customer; the file comes from --file
        if not args.id or not args.file:
            sys.exit("Use --id <customer> --file <example file>.")
        c = find_customer(store, args.id)
        if not c:
            sys.exit(f"No customer '{args.id}'.")
        src = Path(args.file).expanduser()
        if not src.exists():
            sys.exit(f"File not found: {src}")
        dest_dir = HOME / "examples" / c["id"]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        shutil.copy2(src, dest)
        key = "timesheet_example" if args.set_example_timesheet else "invoice_example"
        c[key] = str(dest)
        save_store(store)
        print(f"Saved the example {key.replace('_', ' ')} for {c['name']}: {dest}")
        print("When ALO generates a timesheet or invoice for this customer, it reads")
        print("this example and copies its layout — the same way you taught GPT with")
        print("your own examples. The built-in template is used only as a fallback.")
        return

    ap.print_help()


if __name__ == "__main__":
    main()
