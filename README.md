# outbound-reply-triage

Turns Q3 2026 outbound email replies and product usage into a ranked call list, so sales reps know which free workspaces to call first.

**Live dashboard:** https://shafjeal.github.io/outbound-reply-triage/

## What's here

| File | What it does |
| --- | --- |
| `label_replies.py` | Labels all 840 email replies by buying intent through OpenRouter |
| `score_accounts.py` | Scores all 1,200 flagged accounts 0-100 and ranks them into a call list |
| `index.html`, `assets/` | Call list dashboard (built): look up any account and see its rank, score, band and what to say |
| `dashboard/` | Dashboard source: React, Vite, Tailwind CSS and coss ui components |
| `Q3 2026 Reply Intent Labels.csv` | Output of the labelling: one row per reply |
| `Q3 2026 Rep Call List.csv` | Output of the scoring: one row per account, ranked |
| `notion_flagged_accounts_q3_2026.csv` | Input: the 1,200 flagged free workspaces |
| `Q3 2026 Outbound Email Reply Export.csv` | Input: the 840 raw replies |
| `paying-account-lookup.png` | Dashboard screenshot of a paying account (ACC-10801) |
| `PROMPTS.md` | Notes on the main prompts used to build each part |
| `LOOKUPS.md` | Daniel's 10 rep lookups: what each should show, what the dashboard showed, and how to rerun them |

`.env` holds the OpenRouter key and is kept out of the repo by `.gitignore`.

## How scoring works

- Points come from company seats, weekly active users, teamspaces, integrations, pages and pricing visits. Student sign-ups, total members and guests earn nothing.
- Personal email domains are capped at 10 and schools at 20. Both look busy but none of them paid.
- A reply only moves the score when its domain matches the account.
- Bands: Call now (80-100), Call this week (50-79, or a company that asked to buy) and Nurture. `score_accounts.py` writes them and the dashboard reads them as they are.
- Paying, unsubscribed and lost accounts get a status that keeps them out of the call queue whatever their score.

## Run it

```
python3 label_replies.py      # needs OPENROUTER_API_KEY in .env
python3 score_accounts.py
python3 -m http.server        # then open http://localhost:8000
```
