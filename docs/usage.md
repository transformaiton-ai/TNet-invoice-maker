# Use TNet Invoice Maker

This guide is what a month looks like after the skill is [installed](install.md). Claude can run every command. The scripts are also listed here if you want to run them yourself.

## What a session looks like

Ask Claude to log your hours. It should do the following, in order, and tell you before each step.

1. **Add the customer** — name, hourly rate, formats, and an example timesheet/invoice to imitate if you have one.
2. **Log the hours** — in chat, with the check-in buttons, or from a screenshot.
3. **Show the hours table** — so you can check what was logged.
4. **Generate a draft** — timesheets, invoices, or both — and wait while you review it.
5. **Approve, then download** — only after you say yes.

## Log the hours — three ways in

### Tell ALO in chat

```
$PY scripts/log.py --text "I worked 7 hours on 12.12.2026" --customer alex
$PY scripts/log.py --text "I worked 8 hours today on the ClickUp migration" --customer alex
$PY scripts/log.py --text "I worked all month 8 hours a day except holidays" --month 2026-12 --customer alex
$PY scripts/log.py --text "I worked this week 8 hours a day" --customer alex
$PY scripts/log.py --text "I worked Dec 1 to Dec 15, 8 hours a day" --customer alex
```

Dates: Royal writes 12.12.2026 (day.month.year). `2026-12-12`, `12 Dec 2026`, `today`, and `yesterday` work too. The part after "on" in a sentence becomes the note for that day ("on the ClickUp migration").

"All month" fills the weekdays of the month (Monday to Friday), skipping US federal holidays and your days off. Say "every day" if you worked weekends too. One entry per customer per day: logging the same day again updates it, never duplicates it.

### Check in / check out

The studio has two big buttons: **I started working** and **I finished working**. From the terminal:

```
$PY scripts/log.py --check-in --customer alex
$PY scripts/log.py --check-out --customer alex --note "ClickUp tasks and the monthly invoice"
$PY scripts/log.py --timer-status
```

The check-out measures the elapsed time, rounds it to the nearest quarter hour for billing, and logs it for that day with the start and end times. A check-in more than 14 hours old is refused — that is almost certainly a timer you forgot to stop — and nothing is logged.

### A screenshot of your task system

1. Attach a screenshot of ClickUp (or any task system) to Claude.
2. Claude reads the date, the task, and the hours from the image and writes `entries.json`:

```json
{"entries": [
  {"date": "2026-12-07", "customer": "alex", "hours": 8,
   "notes": "ClickUp: onboarding flow, invoice review", "source": "screenshot"},
  {"date": "2026-12-08", "customer": "alex", "hours": 8,
   "notes": "ClickUp: AI training prep", "source": "screenshot"}
]}
```

3. Run it:

```
$PY scripts/log.py --screenshot entries.json
```

The script checks the shape and refuses unknown customers. The script itself cannot read the image — the reading is done by your own Claude or GPT, on your plan. An example of what the file looks like is in [`examples/screenshot-entries.json`](../examples/screenshot-entries.json).

## The hours table

```
$PY scripts/hours.py --list --customer alex --month 2026-12
$PY scripts/hours.py --summary --customer alex --month 2026-12
$PY scripts/hours.py --summary --month 2026-12
$PY scripts/hours.py --edit --id e1a2b3c4 --hours 7.5 --notes "ClickUp migration"
$PY scripts/hours.py --delete --id e1a2b3c4
```

The summary prints the total hours, the billable amount at the customer's rate, the weekdays with no hours logged, and the holidays. That is the answer to "which days did I not work?" — and it is the same table the studio shows. The entry id for `--edit` and `--delete` is the first column of `--list`.

### Days off

```
$PY scripts/hours.py --add-day-off 2026-12-24 --note "Christmas Eve — office closed"
$PY scripts/hours.py --list-days-off
$PY scripts/hours.py --remove-day-off 2026-12-24
```

US federal holidays are built in. "All month except holidays" skips both holidays and days off. If hours were already logged on a day that later becomes a day off, they are left alone — nothing is deleted without you saying so — and the log command tells you, so you can remove them if you did not work.

## Ask ALO

```
$PY scripts/ask_alo.py "how many hours did I work for Alex in December 2026?"
$PY scripts/ask_alo.py "which days did I not work in December 2026?"
$PY scripts/ask_alo.py "when was holiday in December 2026?"
$PY scripts/ask_alo.py "what did I work on 12.12.2026?"
$PY scripts/ask_alo.py "how much do I bill Alex for December 2026?"
$PY scripts/ask_alo.py "am I checked in?"
```

ALO reads only the hours table on this computer. For a question it cannot answer from the table, it says so plainly instead of guessing.

## Generate — review, approve, download

```
# Create a DRAFT (timesheets, invoices, or both — your choice):
$PY scripts/generate.py --customer alex --month 2026-12 --what both

# Review it:
$PY scripts/generate.py --customer alex --month 2026-12 --review

# Try to download before approval — it refuses:
$PY scripts/generate.py --customer alex --month 2026-12 --download

# Approve it — assigns the invoice number, writes the final files:
$PY scripts/generate.py --customer alex --month 2026-12 --approve

# Now download:
$PY scripts/generate.py --customer alex --month 2026-12 --download
$PY scripts/generate.py --list-drafts
```

The draft files live in `drafts/<customer>-<month>/` and carry a DRAFT banner and no invoice number. The final files land in `out/<customer>/<month>/`: `timesheet.html`, `invoice.html`, `timesheet.csv`. Open the HTML in a browser and print to PDF — it is laid out for a clean A4 page.

Generating again after an approval keeps the same invoice number — a month never gets two invoice numbers. If the totals look wrong, fix the hours table first (`hours.py --edit`), then generate again.

## Customers and formats

```
$PY scripts/customers.py --list
$PY scripts/customers.py --show --id alex
$PY scripts/customers.py --add --id alex --name "Alex Consulting Ltd" --rate 85
$PY scripts/customers.py --edit --id alex --rate 90 --invoice-format weekly
$PY scripts/customers.py --set-example-timesheet --id alex --file my-timesheet-example.html
$PY scripts/customers.py --set-example-invoice --id alex --file my-invoice-example.html
$PY scripts/customers.py --remove --id alex
```

| Timesheet format | What it looks like |
|---|---|
| `simple` | Date and hours only |
| `detailed` | Date, start–end time, hours, and what you did |
| `weekly` | Grouped by week, with a subtotal per week |

| Invoice format | What it looks like |
|---|---|
| `single` | One line for the whole month |
| `weekly` | One line per week, with hours and amount |
| `daily` | One line per day |

An uploaded example timesheet or invoice is saved under `~/.tnet-invoice-maker/examples/<customer>/`. When ALO generates for that customer, it reads the example and copies its layout — the same way you taught GPT with your own examples. The built-in template is only the fallback.

## The studio

```
$PY scripts/build_studio.py
```

Builds `studio/studio.html` from the hours table and opens it in a browser. No server is needed. It has:

- **Pick a customer** — everything switches to their formats and rate.
- **Day tracker** — the two big check-in/check-out buttons with a live timer, and the notes box for what you did today. On check-out it downloads the entry as a file; hand it to ALO (or run `log.py --import` on it) and it joins the hours table.
- **The hours table** — click a number or a note to change it, download the changes as a file for ALO to import.
- **Generate** — the command to build the draft, then the draft itself for review, an Approve button, and the download buttons (locked until you approve).
- **Ask ALO** — the same questions as the terminal, answered from the local table.

The studio is a snapshot: after logging new hours or approving a draft, rebuild it.

## The sample month

[`examples/`](../examples/) holds two customers with different formats and a full month of hours for December 2026 — including Christmas Day (a holiday, no work), a custom day off (December 24), a 7-hour day, and a check-in/check-out day (09:12–17:05, 7.75 hours).

[`examples/demo-run/`](../examples/demo-run/) is that month worked end to end:

- Alex Consulting Ltd: 21 days, 166.75 hours at $85/hour — invoice INV-2026-0001, $14,173.75.
- Sunset Yoga Studio: 3 days, 11 hours at $120/hour — invoice SY-2026-0001, $1,320.00.

Reproduce it with:

```bash
$PY scripts/customers.py --add --id alex --name "Alex Consulting Ltd" --rate 85
$PY scripts/customers.py --add --id sunset --name "Sunset Yoga Studio" --rate 120 --invoice-prefix "SY-"
$PY scripts/hours.py --add-day-off 2026-12-24 --note "Christmas Eve — office closed"
$PY scripts/log.py --text "I worked all month 8 hours a day except holidays" --month 2026-12 --customer alex
$PY scripts/log.py --import examples/hours-december-2026.json
$PY scripts/generate.py --customer alex --month 2026-12 --what both
$PY scripts/generate.py --customer alex --month 2026-12 --approve
```

## Run the scripts yourself

From the skill directory. On Windows, use `%USERPROFILE%\.tnet-invoice-maker` and `py` in place of the paths below.

```bash
PY=python3

# The customers
$PY scripts/customers.py --list

# Log a day, a month, or a screenshot
$PY scripts/log.py --text "I worked 7 hours on 12.12.2026" --customer alex
$PY scripts/log.py --text "I worked all month 8 hours a day except holidays" --month 2026-12 --customer alex
$PY scripts/log.py --screenshot entries.json

# The day tracker
$PY scripts/log.py --check-in --customer alex
$PY scripts/log.py --check-out --customer alex

# The hours table
$PY scripts/hours.py --list --customer alex --month 2026-12
$PY scripts/hours.py --summary --customer alex --month 2026-12

# The draft, the review, the approval, the download
$PY scripts/generate.py --customer alex --month 2026-12 --what both
$PY scripts/generate.py --customer alex --month 2026-12 --review
$PY scripts/generate.py --customer alex --month 2026-12 --approve
$PY scripts/generate.py --customer alex --month 2026-12 --download

# Ask ALO, and build the studio
$PY scripts/ask_alo.py "which days did I not work in December 2026?"
$PY scripts/build_studio.py
```

## Privacy, again

- Everything lives on your computer: the customers, the hours, the drafts, the final files, in `~/.tnet-invoice-maker/`.
- Nothing is uploaded. No key is needed.
- The only thing that ever leaves the machine is what you yourself paste into a chat with your own Claude or GPT — a screenshot for it to read, or a question about your own hours.

## Troubleshooting

**"No customers yet."**
Add one first: `customers.py --add --id alex --name "Alex Consulting Ltd" --rate 85`. The log commands need a customer to attach the hours to.

**"Could not work out the day / the hours."**
The sentence was missing one. Try "I worked 7 hours on 12.12.2026" or "I worked 8 hours today".

**"Unknown customer(s) in the file."**
The screenshot entries name a customer that does not exist yet. Add them first, then import again.

**"That check-in started X ago — over 14 hours."**
A forgotten timer. Nothing was logged. Log the day by hand instead.

**"This is still a DRAFT — it is not downloadable yet."**
Approve it first with `--approve`, then `--download`. That is the rule, not a bug.

**A draft total looks wrong.**
The hours table is the truth. Check it with `hours.py --list`, fix the day with `--edit`, generate again.

**The studio shows old hours.**
Rebuild it with `scripts/build_studio.py`. It is a snapshot, not live.

**"I worked all month" filled a day I took off.**
Add the day off (`hours.py --add-day-off`), then run the sentence again — the day is skipped from then on. Hours already logged on it stay until you remove them with `hours.py --delete`.
