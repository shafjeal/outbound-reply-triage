# Prompt notes

The main prompts I gave Claude Code to build this project, in order.

## 1. Label all 840 replies (`label_replies.py`)

Label every reply in `Q3 2026 Outbound Email Reply Export.csv` with one of ten fixed labels (Ready to buy, Evaluating, Product question, Referral, Not now, Out of office, Lost to competitor, Not interested, Student / personal, Unsubscribe), each with a one-line meaning written into the prompt. Anything that fits none is "Needs review", never a guess. Call OpenRouter with the key from `.env`, which `.gitignore` keeps out of the repo. Save `Q3 2026 Reply Intent Labels.csv` with reply_id, account_id, label, confidence, priority and next action. Refuse to save unless there are exactly 840 rows, no duplicates, no blanks and only allowed labels.

## 2. Score all 1,200 accounts (`score_accounts.py`)

Score each account 0-100 from the scoring rules: company seats and weekly active users carry most of the points, and student sign-ups, total members and guests earn nothing. Cap personal email domains at 10 and schools at 20. A reply only changes the score when its domain matches the account (497 of 840 didn't). Bands in a fixed order: already paid, do not contact, lost, then Hot / Warm / Nurture / Low by score. Write one sentence per account a rep can say on the call, using its real numbers and no internal terms. Check for 1,200 rows, one band each, and no school or personal account in Hot or Warm.

## 3. Build the call list dashboard (`index.html`)

Build a single page that reads `Q3 2026 Rep Call List.csv` when it loads, so every number comes from the ranked list and nothing is typed in by hand. Look up any account by ID (trimmed and case-insensitive) or pick it by workspace name. Show rank out of 1,200, score, call priority band (Call now 80-100, Call this week 50-79, Nurture 0-49) and the reason. Show paid, do-not-contact, unsubscribe-hold and lost accounts as a separate status that keeps them out of the call queue, with a clear "Already a customer" badge for paying accounts. Say plainly when an ID isn't in the list. Run all 10 of Daniel's rep lookups before finishing.

Restyled with coss ui components (Card, Table, Tabs, Combobox, Badge, Alert) on React, Vite and Tailwind CSS. The built page sits in the repo root and the source is in `dashboard/`.

The script writes the band (Call now, Call this week, Nurture) and a separate status column, and the dashboard reads both as they are, so the two can't disagree. All 10 lookups match the call list, as recorded in `LOOKUPS.md`. `paying-account-lookup.png` shows ACC-10801, a paying account, flagged as already a customer.
