# TNet Invoice Maker

**Your timesheets and invoices, the way you already work.**

You do the work, you tell ALO — in chat, with two buttons, or with a screenshot of your task system — and at the end of the month ALO builds the timesheet and the invoice. You review the draft first. Only after you approve it can you download it.

- **It copies your style.** Upload one example timesheet and one example invoice and ALO imitates them. No examples? Pick from the built-in templates.
- **Three ways in.** Tell ALO in chat — *"I worked 7 hours on 12.12.2026"* — or check in and check out with two buttons and it measures the time, or attach a screenshot of ClickUp (or any task system) and ALO reads the tasks and hours.
- **It remembers everything, for every customer.** All hours, days, tasks, notes, and formats live in one table on your computer — not in a chat you have to scroll back through. Ask ALO any time: *"which days did I not work in December?"* or *"when was holiday?"*
- **Holidays are days off.** US federal holidays are built in, and you can add your own days off. *"I worked all month 8 hours a day except holidays"* fills the month correctly.
- **Multiple customers.** Each customer has their own timesheet format, invoice format, rate, and client info. Pick the customer and the formats switch to theirs.
- **Review → approve → download.** What ALO builds is a DRAFT first. You check it, approve it, and only then can you download it — an HTML file that prints cleanly to PDF, plus a CSV for the timesheet.

No API key, no signup, no monthly fee. It runs on your own Claude or GPT plan, with your own tokens. ALO is the chat agent inside it.

## See it in action

![TNet Invoice Maker in action](assets/demo.gif)

### Feature clips

| Tell ALO your hours | Check in, check out | Ask ALO |
|:---:|:---:|:---:|
| ![Tell ALO your hours](assets/gifs/01-tell-alo.gif) | ![Check in, check out](assets/gifs/02-check-in-check-out.gif) | ![Ask ALO](assets/gifs/03-ask-alo.gif) |
| **Holidays built in** | **Every client, own rules** | **Review, approve, download** |
| ![Holidays built in](assets/gifs/04-holidays.gif) | ![Every client, own rules](assets/gifs/05-every-client.gif) | ![Review, approve, download](assets/gifs/06-review-approve.gif) |

*Clips from the TNet Invoice Maker demo video. The clients, hours and amounts in them are the example data that ships with the tool.*

### Every feature

![Pick a customer](assets/01-customers.png)

![Day tracker — check in, check out](assets/02-day-tracker.png)

![The hours table](assets/03-hours-table.png)

![Review the draft first](assets/04-draft-review.png)

![Approve — then download](assets/05-approved-download.png)

![Ask ALO anything](assets/06-ask-alo.png)

## 1. Log the work — three ways in

**Tell ALO in chat.** The simplest way, any day:

> I worked 7 hours on 12.12.2026
> I worked 8 hours today on the ClickUp migration
> I worked all month 8 hours a day except holidays

One entry per customer per day: logging the same day again updates it, it never duplicates it.

**Check in / check out.** The studio has two big buttons. Press **I started working** when you start, **I finished working** when you stop — it measures the time (rounded to the nearest quarter hour for billing) and logs the hours for that day. Write what you did in the notes box and it goes on the timesheet.

**Screenshot your task system.** Attach a screenshot of ClickUp or whatever you log tasks in. Your assistant reads the tasks and hours from the image and writes them into the hours table. The script itself never sees the image — the reading is done by your own Claude or GPT, on your plan.

## 2. The hours table — the memory of the tool

Every logged hour lives in one table, per customer, on your computer (`~/.tnet-invoice-maker/store.json`). The studio shows it: date, customer, hours, start and end time, what you did, and where it came from. Click a number or a note to change it. If you forget what you worked on a given day, look here first.

Ask ALO from the terminal, too:

```
python scripts/ask_alo.py "which days did I not work in December 2026?"
python scripts/ask_alo.py "how much do I bill Alex for December 2026?"
```

## 3. Generate — review, approve, download

At the end of the month, for one customer:

```
python scripts/generate.py --customer alex --month 2026-12 --what both
```

`--what` is your choice: `timesheets` only, `invoices` only, or `both`. That creates a **DRAFT** — the preview files carry a DRAFT banner and no invoice number.

```
python scripts/generate.py --customer alex --month 2026-12 --review     # check it
python scripts/generate.py --customer alex --month 2026-12 --download   # refuses: still a draft
python scripts/generate.py --customer alex --month 2026-12 --approve    # assigns the invoice number
python scripts/generate.py --customer alex --month 2026-12 --download   # the final files
```

The final files land in `out/<customer>/<month>/`: `timesheet.html`, `invoice.html`, `timesheet.csv`. Open the HTML in a browser and print to PDF — it is laid out for a clean A4 page. Approving a month a second time reuses the same invoice number; a month never gets two invoice numbers.

## 4. Customers and formats

```
python scripts/customers.py --add --id alex --name "Alex Consulting Ltd" --rate 85
python scripts/customers.py --set-example-timesheet --id alex --file my-timesheet-example.html
python scripts/customers.py --set-example-invoice --id alex --file my-invoice-example.html
```

Built-in formats, per customer:

| Timesheet | What it looks like |
|---|---|
| `simple` | Date and hours only |
| `detailed` | Date, start–end time, hours, and what you did |
| `weekly` | Grouped by week, with a subtotal per week |

| Invoice | What it looks like |
|---|---|
| `single` | One line for the whole month |
| `weekly` | One line per week, with hours and amount |
| `daily` | One line per day |

If a customer has example files, ALO reads them and copies their layout — the same way you taught GPT with your own examples. The built-in template is only the fallback.

## 5. Holidays and days off

US federal holidays are built in (2026 and every year after, with observed days). Your own days off are added with:

```
python scripts/hours.py --add-day-off 2026-12-24 --note "Christmas Eve — office closed"
```

"All month except holidays" skips both. If hours were already logged on a day that later becomes a day off, they are left alone — nothing is deleted without you saying so — and the tool tells you, so you can remove them if you did not work.

## Install — baby steps

The short version, if Claude Code is already installed:

1. Open Claude Code.
2. Paste this and send it:

> Install the "TNet Invoice Maker" skill from https://github.com/transformaiton-ai/tnet-invoice-maker : clone the repo into my skills folder, ~/.claude/skills/tnet-invoice-maker (if git is not available, download the zip of the repo and extract it there). Then start the skill, tell me what you are doing, and walk me through logging my hours one step at a time. Talk to me in English.

3. Claude takes it from there. It adds your customers, logs your hours, and builds your first timesheet and invoice.

The full version, including a manual install without pasting that prompt, is in the [install guide](docs/install.md).

## Use it

A worked example — two customers, a full month of hours including a holiday and a check-in/check-out day — is in [`examples/`](examples/). The demo run, with the draft and the approved final files, is in [`examples/demo-run/`](examples/demo-run/).

In the demo month (December 2026), Alex Consulting Ltd logged 166.75 hours at $85/hour — invoice INV-2026-0001 for $14,173.75 — and Sunset Yoga Studio logged 11 hours at $120/hour — invoice SY-2026-0001 for $1,320.00. December 25 was Christmas Day (a holiday, no work) and December 24 was a day off.

The [usage guide](docs/usage.md) covers the chat sentences ALO understands, the check-in timer, screenshots, the review flow, and troubleshooting.

## Privacy

Everything lives on your computer: the customers, the hours, the drafts, the final files. Nothing is uploaded, and no key is needed — the only thing that ever leaves the machine is what you yourself paste into a chat with your own Claude or GPT (a screenshot for it to read, or a question about your own hours).

## FAQ

**Do I need an API key?**
No. The whole tool runs on your own Claude or GPT plan, your tokens. There is no API signup anywhere.

**What if I log the same day twice?**
It updates the day, it never duplicates it. One entry per customer per day.

**What if I forget to check out?**
A check-out more than 14 hours after check-in is refused — that is almost certainly a timer you forgot to stop. Nothing is logged; log the day by hand instead.

**Can I change a draft after approving it?**
Yes. Generate it again and approve again — the same invoice number is reused, so the month never gets two invoice numbers.

**I worked on a Saturday. Does "all month" include it?**
No — "all month" fills weekdays (Monday to Friday) except holidays. Say "every day" if you worked weekends too, or log the Saturday by itself.

**What does the studio do?**
`python scripts/build_studio.py` builds a static page from your hours table: the customer picker, the check-in/check-out buttons with a live timer, the hours table, the generate/review/approve/download panel, and Ask ALO. Open `studio/studio.html` in a browser — no server needed.

## What is in this repo

```
SKILL.md                 Instructions Claude follows
assets/                  Screenshots of every feature + demo.gif (the tool in action)
docs/install.md          Install, step by step
docs/usage.md            Logging hours, the timer, screenshots, the review flow, troubleshooting
examples/customers.json  Two sample customers with different formats
examples/hours-december-2026.json   A month of logged hours (holiday + timer day included)
examples/screenshot-entries.json    What the assistant writes after reading a ClickUp screenshot
examples/example-timesheet-alex.html  An example timesheet to imitate
examples/example-invoice-alex.html    An example invoice to imitate
examples/demo-run/       The demo month, worked end to end (draft + approved finals)
scripts/common.py        The store, dates, money, US federal holidays
scripts/customers.py     Customer profiles, formats, example files
scripts/log.py           Log work: chat sentences, check-in/check-out timer, screenshot import
scripts/hours.py         The hours table: list, summary, edit, delete, days off
scripts/generate.py      Timesheets + invoices: draft → review → approve → download
scripts/ask_alo.py       Ask ALO from the terminal
scripts/build_studio.py  Builds the studio from the hours table
studio/studio.html       The studio (customer picker, day tracker, hours table, generate panel, Ask ALO)
studio/data.js           The studio's data, built from the hours table
```

## Built by Transformaiton.com

[Transformaiton.com](https://transformaiton.com/) is an AI consultancy for small businesses. TNet Invoice Maker is one of the practical tools we share with customers: the hours you already work, turned into the timesheets and invoices you already send — without a subscription, and without handing your data to another service.

- Website: [https://transformaiton.com/](https://transformaiton.com/)
- Tool page: [https://www.transformaiton.net/tools/tnet-invoice-maker](https://www.transformaiton.net/tools/tnet-invoice-maker)
- Email: [info@transformaiton.com](mailto:info@transformaiton.com)
- GitHub: [https://github.com/transformaiton-ai](https://github.com/transformaiton-ai)

## License

[MIT](LICENSE). Copyright (c) 2026 Transformaiton.com.
