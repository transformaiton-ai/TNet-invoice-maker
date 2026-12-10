"""Build the studio: a static HTML app from the hours table.

  python scripts/build_studio.py
  python scripts/build_studio.py --no-open

Writes studio/data.js (window.INVOICE_DATA): the customers, the hours table,
the days off, the holidays, and the current drafts — including the rendered
draft HTML, so the studio can show a draft for review and, after approval,
offer it for download. Then opens studio/studio.html in the browser.
No server is needed.
"""
import argparse
import json
import webbrowser
from datetime import date
from pathlib import Path

from common import HOME, federal_holidays, load_store
from generate import (build_invoice_html, build_timesheet_csv,
                      build_timesheet_html)

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / "studio"


def build_data(store):
    drafts = []
    for d in store.get("drafts", []):
        year, mo = d["year"], d["month"]
        entries = sorted([e for e in store["entries"]
                          if e["customer"] == d["customer"]
                          and e["date"].startswith(f"{year:04d}-{mo:02d}")],
                         key=lambda e: e["date"])
        customer = next((c for c in store["customers"] if c["id"] == d["customer"]), None)
        if not customer:
            continue
        drafts.append({
            "customer": d["customer"], "year": year, "month": mo,
            "what": d["what"], "status": d["status"],
            "hours": d["hours"], "amount": d["amount"],
            "currency": d["currency"], "invoice_no": d.get("invoice_no"),
            "timesheet_html": build_timesheet_html(customer, year, mo, entries,
                                                   draft=d["status"] != "approved"),
            "timesheet_csv": build_timesheet_csv(entries),
            "invoice_html": (build_invoice_html(customer, year, mo, entries,
                                                draft=d["status"] != "approved",
                                                invoice_no=d.get("invoice_no"))
                             if d["what"] in ("invoices", "both") else None),
        })
    hols = {}
    for y in (date.today().year - 1, date.today().year, date.today().year + 1):
        for d, n in federal_holidays(y).items():
            hols[d.isoformat()] = n
    return {
        "customers": store["customers"],
        "entries": sorted(store["entries"], key=lambda e: (e["date"], e["customer"])),
        "days_off": store.get("days_off", []),
        "timers": store.get("timers", {}),
        "drafts": drafts,
        "holidays": hols,
        "generated_at": date.today().isoformat(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()
    store = load_store()
    data = build_data(store)
    (STUDIO / "data.js").write_text(
        "window.INVOICE_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8")
    print(f"Studio built: {STUDIO / 'studio.html'}")
    print(f"  {len(data['customers'])} customers, {len(data['entries'])} logged days, "
          f"{len(data['drafts'])} draft(s).")
    if not args.no_open:
        webbrowser.open((STUDIO / "studio.html").as_uri())


if __name__ == "__main__":
    main()
