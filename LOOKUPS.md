# Rep lookup checks

Daniel's 10 lookups for the 15 December demo, plus a check that teams who asked to buy reach Call this week. Each answer is compared with that account's row in `Q3 2026 Rep Call List.csv`.

Bands come straight from `score_accounts.py`, so the dashboard and the call list always agree:

- **Call now:** score 80-100
- **Call this week:** score 50-79, or a company team that replied "Ready to buy" or "Evaluating"
- **Nurture:** everything else
- **Status:** already paid, do not contact, unsubscribe hold and lost accounts keep their band but stay out of every call queue

## Results (run 4 December 2026)

| # | Rep | What the rep enters | What it should show | What the dashboard showed | Result |
|---|---|---|---|---|---|
| 1 | Sofia | `ACC-10001` | Rank, score, band and reason, matching the call list | #979 of 1,200, score 0 / 100, Nurture | Pass |
| 2 | Ethan | `ACC-10587` | Rank, score, band and reason, matching the call list | #571 of 1,200, score 8 / 100, Nurture | Pass |
| 3 | Hannah | `ACC-11200` (last ID) | Rank, score, band and reason, matching the call list; proves all 1,200 load | #1,087 of 1,200, score 0 / 100, Nurture | Pass |
| 4 | Sofia | ` ACC-10342` (leading space) | Same result as `ACC-10342` | #836 of 1,200, score 1 / 100, Nurture | Pass |
| 5 | Ethan | `acc-10918` (lower case) | Same result as `ACC-10918` | #333 of 1,200, score 20 / 100, Nurture | Pass |
| 6 | Daniel | `ACC-11347` | Plain not-in-list message, no crash | ACC-11347 isn't in the Q3 call list, so it has no score yet. | Pass |
| 7 | Sofia | Picks Design Studio · fieldnote2809.io from the workspace search | Same four values as typing the ID | #1 of 1,200, score 100 / 100, Call now | Pass |
| 8 | Ethan | Top school account tab | Highest-ranked school, outside the top 100, reason mentions student sign-ups | ACC-10239: #315 of 1,200, score 20 / 100, reason mentions student sign-ups | Pass |
| 9 | Hannah | Call now tab | Only Call now accounts with no status, sorted by rank, each with score and reason | 17 accounts, ranks 1-17 in order, none paid or blocked | Pass |
| 10 | Daniel | `ACC-10801` (paying) | Four values plus a clear sign it already pays; no blank scores or reasons | #1,141 of 1,200, score 100 / 100, green 'Already a customer' alert, out of the call queue | Pass |
| Extra | Lauren | `ACC-10577` (asked to buy) | Call this week, and listed in the Call this week tab | #18 of 1,200, score 31 / 100, Call this week, in Call this week tab: True | Pass |

No account in the list has a blank score or reason.

## How to rerun them

**By hand:** open https://shafjeal.github.io/outbound-reply-triage/, type each entry from the table into the Account ID box (or use the workspace search and tabs for 7 to 9), and check the result against the "What it should show" column.

**Automatically:** from the repo folder, run:

```
python3 -m http.server 8000 &
pip install playwright && playwright install chromium
python3 dashboard/check_lookups.py http://localhost:8000/ "Q3 2026 Rep Call List.csv"
```

It prints a pass or fail for each lookup and writes the table above to `lookup_results.md`.
