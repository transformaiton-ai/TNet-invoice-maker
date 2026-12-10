"""Generate timesheets and invoices — review first, approve, then download.

  # Create a DRAFT (nothing here is final yet):
  python scripts/generate.py --customer alex --month 2026-12 --what both
  python scripts/generate.py --customer alex --month 2026-12 --what timesheets
  python scripts/generate.py --customer alex --month 2026-12 --what invoices

  # Review it (prints the totals and where the draft lives):
  python scripts/generate.py --review --customer alex --month 2026-12

  # Approve it — only now is it downloadable:
  python scripts/generate.py --approve --customer alex --month 2026-12

  # Download (prints the final file paths; refuses while it is still a draft):
  python scripts/generate.py --download --customer alex --month 2026-12
  python scripts/generate.py --list-drafts

A draft is never presented as final: the preview files carry a DRAFT banner
and no invoice number. Approval assigns the invoice number and writes the
final files to out/<customer>/<month>/ — an HTML file that prints cleanly to
PDF, and a CSV for the timesheet.
"""
import argparse
import csv
import io
import sys
from datetime import date, timedelta
from pathlib import Path

from common import (HOME, fmt_hm, fmt_hours, fmt_money, load_store,
                    month_days, month_name, parse_month, save_store)
from customers import find_customer

PRINT_CSS = """
<style>
@page { size: A4; margin: 18mm 16mm; }
* { box-sizing: border-box; }
body { font-family: Arial, Helvetica, sans-serif; color: #111; margin: 0; font-size: 13px; line-height: 1.45; }
h1 { font-size: 22px; margin: 0 0 2px; }
h2 { font-size: 15px; margin: 22px 0 6px; }
.muted { color: #555; }
.head { display: flex; justify-content: space-between; border-bottom: 2px solid #111; padding-bottom: 10px; margin-bottom: 14px; }
.head .right { text-align: right; }
table { width: 100%; border-collapse: collapse; margin-top: 6px; }
th, td { border: 1px solid #999; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #eee; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
tr.subtotal td { background: #f4f4f4; font-weight: bold; }
tr.total td { background: #e8e8e8; font-weight: bold; }
.draft-banner { background: #fff3cd; border: 2px solid #d9a400; color: #7a5b00; padding: 10px 14px; font-weight: bold; margin-bottom: 16px; }
.draft-watermark { position: fixed; top: 45%; left: 50%; transform: translate(-50%, -50%) rotate(-24deg); font-size: 90px; font-weight: bold; color: rgba(217, 164, 0, 0.13); pointer-events: none; white-space: nowrap; }
.foot { margin-top: 22px; color: #555; font-size: 12px; }
@media print { .draft-banner { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
</style>
"""


def draft_head(title):
    return ('<div class="draft-banner">DRAFT — NOT APPROVED. Review this carefully. '
            'It becomes downloadable only after you approve it.</div>'
            '<div class="draft-watermark">DRAFT</div>')


def week_key(d):
    """ISO week (Monday start) as a label: 'Dec 1 – Dec 7, 2026'."""
    monday = d - timedelta(days=d.weekday())
    sunday = monday + timedelta(days=6)
    if monday.month == sunday.month:
        return f"{monday.strftime('%b')} {monday.day} – {sunday.day}, {monday.year}"
    return (f"{monday.strftime('%b')} {monday.day} – "
            f"{sunday.strftime('%b')} {sunday.day}, {sunday.year}")


def group_weeks(entries):
    weeks = {}
    for e in entries:
        d = date.fromisoformat(e["date"])
        monday = d - timedelta(days=d.weekday())
        weeks.setdefault(monday, []).append(e)
    return [(monday, sorted(v, key=lambda x: x["date"]))
            for monday, v in sorted(weeks.items())]


def timesheet_rows(entries, fmt):
    """Rows for the timesheet table, in the customer's format."""
    if fmt == "simple":
        return [("Date", "Hours"), ("num", "num")], [
            (e["date"], fmt_hours(e["hours"])) for e in entries]
    if fmt == "weekly":
        return [("Date", "Hours", "What I did"), ("", "num", "")], None  # grouped below
    return [("Date", "Time", "Hours", "What I did"), ("", "", "num", "")], [
        (e["date"], f"{e.get('start', '')}–{e.get('end', '')}" if e.get("start") else "—",
         fmt_hours(e["hours"]), e.get("notes", "")) for e in entries]


def build_timesheet_html(customer, year, month, entries, draft=True):
    fmt = customer.get("timesheet_format", "detailed")
    total = sum(e["hours"] for e in entries)
    parts = ["<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>Timesheet — {customer['name']} — {month_name(year, month)}</title>",
             PRINT_CSS, "</head><body>"]
    if draft:
        parts.append(draft_head("Timesheet"))
    parts.append(f"""<div class="head"><div><h1>Timesheet</h1>
<div class="muted">{month_name(year, month)}</div></div>
<div class="right"><b>{customer['name']}</b><br><span class="muted">Consultant: {customer.get('consultant', 'Royal Dean')}</span></div></div>""")
    if not entries:
        parts.append("<p>No hours logged for this month yet.</p>")
    elif fmt == "weekly":
        parts.append("<table><tr><th>Date</th><th class='num'>Hours</th><th>What I did</th></tr>")
        for monday, week in group_weeks(entries):
            parts.append(f"<tr><td colspan='3'><b>Week of {week_key(monday)}</b></td></tr>")
            for e in week:
                parts.append(f"<tr><td>{e['date']}</td><td class='num'>{fmt_hours(e['hours'])}</td><td>{e.get('notes', '')}</td></tr>")
            sub = sum(x["hours"] for x in week)
            parts.append(f"<tr class='subtotal'><td>Week subtotal</td><td class='num'>{fmt_hours(sub)}</td><td></td></tr>")
        parts.append("</table>")
    else:
        headers, rows = timesheet_rows(entries, fmt)
        parts.append("<table><tr>" + "".join(
            f"<th class='{c}'>{h}</th>" for h, c in zip(headers[0], headers[1])) + "</tr>")
        for row in rows:
            parts.append("<tr>" + "".join(
                f"<td class='{c}'>{v}</td>" for v, c in zip(row, headers[1])) + "</tr>")
        parts.append("</table>")
    parts.append(f"""<table><tr class="total"><td>Total hours</td>
<td class="num">{fmt_hours(total)} hours ({fmt_hm(total)})</td></tr></table>
<p class="foot">Prepared by {customer.get('consultant', 'Royal Dean')} · {customer['name']} · {month_name(year, month)}</p>
</body></html>""")
    return "".join(parts)


def build_timesheet_csv(entries):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "start", "end", "hours", "notes"])
    for e in entries:
        w.writerow([e["date"], e.get("start", ""), e.get("end", ""),
                    fmt_hours(e["hours"]), e.get("notes", "")])
    return buf.getvalue()


def invoice_lines(customer, year, month, entries):
    """Line items for the invoice, in the customer's format."""
    fmt = customer.get("invoice_format", "weekly")
    total = sum(e["hours"] for e in entries)
    rate = customer.get("hourly_rate", 0)
    if fmt == "single":
        return [(f"Consulting services — {month_name(year, month)} ({fmt_hours(total)} hours)",
                 total, rate, total * rate)]
    if fmt == "daily":
        return [(f"{e['date']} — {e.get('notes', '') or 'Consulting'}",
                 e["hours"], rate, e["hours"] * rate) for e in entries]
    lines = []
    for monday, week in group_weeks(entries):
        h = sum(x["hours"] for x in week)
        lines.append((f"Consulting services — week of {week_key(monday)}", h, rate, h * rate))
    return lines


def build_invoice_html(customer, year, month, entries, draft=True, invoice_no=None,
                       issue=None):
    total = sum(e["hours"] for e in entries)
    rate = customer.get("hourly_rate", 0)
    amount = total * rate
    cur = customer.get("currency", "USD")
    issue = issue or date.today()
    due = issue + timedelta(days=30)
    lines = invoice_lines(customer, year, month, entries)
    parts = ["<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>Invoice — {customer['name']} — {month_name(year, month)}</title>",
             PRINT_CSS, "</head><body>"]
    if draft:
        parts.append(draft_head("Invoice"))
    parts.append(f"""<div class="head"><div><h1>Invoice{' ' + invoice_no if invoice_no else ''}</h1>
<div class="muted">{month_name(year, month)}</div></div>
<div class="right"><b>{customer.get('consultant', 'Royal Dean')}</b><br>
<span class="muted">Issue date: {issue.isoformat()}<br>Due date: {due.isoformat()}</span></div></div>
<p><b>Bill to:</b><br>{customer['name']}<br>{customer.get('contact', '')}<br>
{customer.get('address', '')}<br>{customer.get('email', '')}</p>""")
    if not entries:
        parts.append("<p>No hours logged for this month yet — nothing to bill.</p>")
    else:
        parts.append("<table><tr><th>Description</th><th class='num'>Hours</th>"
                     "<th class='num'>Rate</th><th class='num'>Amount</th></tr>")
        for desc, h, r, a in lines:
            parts.append(f"<tr><td>{desc}</td><td class='num'>{fmt_hours(h)}</td>"
                         f"<td class='num'>{fmt_money(r, cur)}</td><td class='num'>{fmt_money(a, cur)}</td></tr>")
        parts.append(f"<tr class='total'><td>Total</td><td class='num'>{fmt_hours(total)}</td>"
                     f"<td></td><td class='num'>{fmt_money(amount, cur)}</td></tr></table>")
    parts.append(f"""<p class="foot">Thank you for your business.<br>
Prepared by {customer.get('consultant', 'Royal Dean')} · {customer['name']} · {month_name(year, month)}</p>
</body></html>""")
    return "".join(parts)


# ---------------------------------------------------------------- flow

def draft_dir(customer_id, year, month):
    return HOME / "drafts" / f"{customer_id}-{year:04d}-{month:02d}"


def out_dir(customer_id, year, month):
    return HOME / "out" / customer_id / f"{year:04d}-{month:02d}"


def find_draft(store, customer_id, year, month):
    for d in store["drafts"]:
        if d["customer"] == customer_id and d["year"] == year and d["month"] == month:
            return d
    return None


def make_draft(store, customer, year, month, what):
    entries = sorted([e for e in store["entries"]
                      if e["customer"] == customer["id"]
                      and e["date"].startswith(f"{year:04d}-{month:02d}")],
                     key=lambda e: e["date"])
    total = sum(e["hours"] for e in entries)
    amount = total * customer.get("hourly_rate", 0)
    ddir = draft_dir(customer["id"], year, month)
    ddir.mkdir(parents=True, exist_ok=True)
    for old in ddir.iterdir():  # a new draft replaces the old files, never mixes with them
        old.unlink()
    files = {}
    if what in ("timesheets", "both"):
        (ddir / "timesheet-draft.html").write_text(
            build_timesheet_html(customer, year, month, entries, draft=True), encoding="utf-8")
        (ddir / "timesheet-draft.csv").write_text(
            build_timesheet_csv(entries), encoding="utf-8")
        files["timesheet_html"] = str(ddir / "timesheet-draft.html")
        files["timesheet_csv"] = str(ddir / "timesheet-draft.csv")
    if what in ("invoices", "both"):
        (ddir / "invoice-draft.html").write_text(
            build_invoice_html(customer, year, month, entries, draft=True), encoding="utf-8")
        files["invoice_html"] = str(ddir / "invoice-draft.html")
    draft = find_draft(store, customer["id"], year, month)
    previous_no = draft.get("invoice_no") if draft else None
    record = {"customer": customer["id"], "year": year, "month": month, "what": what,
              "status": "draft", "hours": total,
              "amount": amount, "currency": customer.get("currency", "USD"),
              "invoice_no": previous_no, "files": files, "days": len(entries)}
    if draft:
        draft.update(record)
    else:
        store["drafts"].append(record)
    save_store(store)
    if previous_no:
        print(f"Note: this month was already approved as {previous_no}. This new draft")
        print("replaces it; approving again reuses the same invoice number — no second")
        print("invoice is created for the same month.")
    return record, entries


def approve_draft(store, customer, year, month):
    draft = find_draft(store, customer["id"], year, month)
    if not draft:
        sys.exit("No draft for that customer and month. Run --what first to create one.")
    if draft["status"] == "approved":
        print("This draft is already approved. Final files are in:")
        print(f"  {out_dir(customer['id'], year, month)}")
        return draft
    entries = sorted([e for e in store["entries"]
                      if e["customer"] == customer["id"]
                      and e["date"].startswith(f"{year:04d}-{month:02d}")],
                     key=lambda e: e["date"])
    total = sum(e["hours"] for e in entries)
    invoice_no = draft.get("invoice_no")
    if draft["what"] in ("invoices", "both") and not invoice_no:
        # A fresh approval gets the next number; a re-approval reuses the old one.
        invoice_no = f"{customer.get('invoice_prefix', 'INV-')}{year}-{customer.get('next_invoice_no', 1):04d}"
        customer["next_invoice_no"] = customer.get("next_invoice_no", 1) + 1
    odir = out_dir(customer["id"], year, month)
    odir.mkdir(parents=True, exist_ok=True)
    files = {}
    if draft["what"] in ("timesheets", "both"):
        (odir / "timesheet.html").write_text(
            build_timesheet_html(customer, year, month, entries, draft=False), encoding="utf-8")
        (odir / "timesheet.csv").write_text(build_timesheet_csv(entries), encoding="utf-8")
        files["timesheet_html"] = str(odir / "timesheet.html")
        files["timesheet_csv"] = str(odir / "timesheet.csv")
    if draft["what"] in ("invoices", "both"):
        (odir / "invoice.html").write_text(
            build_invoice_html(customer, year, month, entries, draft=False,
                               invoice_no=invoice_no), encoding="utf-8")
        files["invoice_html"] = str(odir / "invoice.html")
    draft["status"] = "approved"
    draft["invoice_no"] = invoice_no
    draft["hours"] = total
    draft["amount"] = total * customer.get("hourly_rate", 0)
    draft["final_files"] = files
    save_store(store)
    print(f"Approved. {invoice_no + ' · ' if invoice_no else ''}{fmt_hours(total)} hours, "
          f"{fmt_money(draft['amount'], draft['currency'])}.")
    print("Final files (download these):")
    for k, v in files.items():
        print(f"  {k}: {v}")
    print("Open the HTML in a browser and print to PDF — it is laid out for a clean A4 page.")
    return draft


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--customer")
    ap.add_argument("--month", help="YYYY-MM")
    ap.add_argument("--what", choices=("timesheets", "invoices", "both"), default="both",
                    help="What to generate: timesheets only, invoices only, or both")
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--approve", action="store_true")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--list-drafts", action="store_true")
    args = ap.parse_args()
    store = load_store()

    if args.list_drafts:
        if not store["drafts"]:
            print("No drafts yet.")
            return
        for d in store["drafts"]:
            print(f"{d['customer']} {d['year']}-{d['month']:02d} · {d['what']} · {d['status']} · "
                  f"{fmt_hours(d['hours'])} h · {fmt_money(d['amount'], d['currency'])}"
                  + (f" · {d['invoice_no']}" if d.get("invoice_no") else ""))
        return

    if not args.month:
        sys.exit("--month is required (YYYY-MM, e.g. 2026-12).")
    month = parse_month(args.month)
    if month is None:
        sys.exit(f"Cannot read that month: {args.month}. Use YYYY-MM, e.g. 2026-12.")
    year, mo = month

    if not args.customer:
        sys.exit("--customer is required (pick the customer first — the formats switch to theirs).")
    customer = find_customer(store, args.customer)
    if not customer:
        sys.exit(f"No customer '{args.customer}'. See customers.py --list.")

    if args.review:
        draft = find_draft(store, customer["id"], year, mo)
        if not draft:
            print("No draft yet. Create one with --what timesheets|invoices|both.")
            return
        print(f"{customer['name']} — {month_name(year, mo)} — {draft['what']} — status: {draft['status'].upper()}")
        print(f"Days logged: {draft['days']} · Hours: {fmt_hours(draft['hours'])} ({fmt_hm(draft['hours'])}) · "
              f"Amount: {fmt_money(draft['amount'], draft['currency'])}")
        if draft.get("invoice_no"):
            print(f"Invoice no: {draft['invoice_no']}")
        print("Draft files (for review — not final):")
        for k, v in draft.get("files", {}).items():
            print(f"  {k}: {v}")
        if draft["status"] == "draft":
            print("This is a DRAFT. Check it, then run --approve to make it downloadable.")
        else:
            print("Approved. Final files:")
            for k, v in draft.get("final_files", {}).items():
                print(f"  {k}: {v}")
        return

    if args.approve:
        approve_draft(store, customer, year, mo)
        return

    if args.download:
        draft = find_draft(store, customer["id"], year, mo)
        if not draft:
            print("No draft yet. Create one with --what first.")
            return
        if draft["status"] != "approved":
            print("This is still a DRAFT — it is not downloadable yet.")
            print("Review it with --review, then run --approve.")
            return
        print("Download these files:")
        for k, v in draft.get("final_files", {}).items():
            print(f"  {k}: {v}")
        return

    record, entries = make_draft(store, customer, year, mo, args.what)
    print(f"DRAFT created for {customer['name']} — {month_name(year, mo)} ({args.what}).")
    print(f"Days logged: {len(entries)} · Hours: {fmt_hours(record['hours'])} "
          f"({fmt_hm(record['hours'])}) · Amount: {fmt_money(record['amount'], record['currency'])}")
    if customer.get("timesheet_example") or customer.get("invoice_example"):
        print("This customer has example files to imitate — ask your assistant to match their layout:")
        if customer.get("timesheet_example"):
            print(f"  example timesheet: {customer['timesheet_example']}")
        if customer.get("invoice_example"):
            print(f"  example invoice: {customer['invoice_example']}")
    print("Draft files (for review — not final):")
    for k, v in record["files"].items():
        print(f"  {k}: {v}")
    print("Review it with --review. When it looks right, run --approve — only then can it be downloaded.")


if __name__ == "__main__":
    main()
