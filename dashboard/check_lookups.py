"""Runs Daniel's 10 rep lookups (plus the ACC-10577 band check) against the dashboard in a real browser
and compares every answer with its row in the ranked call list.

Usage, from the repo root:
    python3 -m http.server 8000 &
    pip install playwright && playwright install chromium
    python3 dashboard/check_lookups.py http://localhost:8000/ "Q3 2026 Rep Call List.csv"
"""
import csv
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
CSV = sys.argv[2]
SHOT = sys.argv[3] if len(sys.argv) > 3 else None
BROWSER = sys.argv[4] if len(sys.argv) > 4 else None
rows = {r["account_id"]: r for r in csv.DictReader(open(CSV, encoding="utf-8"))}
results = []


def card(p):
    if p.locator('[data-k="missing"]').count():
        return {"message": p.locator('[data-k="missing"] [data-slot="alert-title"]').inner_text().strip()}
    if not p.locator('[data-k="account"]').count():
        return {}
    g = lambda k: p.locator(f'[data-k="{k}"]').first.inner_text().strip().replace("\n", " ")
    return {"rank": g("rank"), "score": g("score"), "band": g("band"), "reason": g("reason"),
            "customer": p.locator('[data-k="customer"]').count() > 0}


def matches(acc, got):
    r = rows[acc]
    return (got.get("rank", "").startswith(f"#{int(r['rank']):,}") and got.get("score") == f"{r['score']} / 100"
            and got.get("band", "").startswith(r["band"]) and got.get("reason") == r["reason"])


def record(n, who, entered, should, acc, got, extra_ok=True, shown=None):
    ok = extra_ok and (matches(acc, got) if acc else True)
    shown = shown or f"{got.get('rank')}, score {got.get('score')}, {got.get('band')}"
    results.append((n, who, entered, should, shown, "Pass" if ok else "FAIL"))
    print(n, "PASS" if ok else "FAIL", shown)


with sync_playwright() as pw:
    kw = {"executable_path": BROWSER, "args": ["--no-sandbox"]} if BROWSER else {}
    b = pw.chromium.launch(**kw)
    p = b.new_page(viewport={"width": 1280, "height": 1100})
    p.goto(URL)
    p.wait_for_selector('[data-k="source"]')

    def typed(t):
        p.fill("#account-id", t)
        p.press("#account-id", "Enter")
        p.wait_for_timeout(200)
        return card(p)

    four = "Rank, score, band and reason, matching the call list"
    record(1, "Sofia", "`ACC-10001`", four, "ACC-10001", typed("ACC-10001"))
    record(2, "Ethan", "`ACC-10587`", four, "ACC-10587", typed("ACC-10587"))
    record(3, "Hannah", "`ACC-11200` (last ID)", four + "; proves all 1,200 load", "ACC-11200", typed("ACC-11200"))
    record(4, "Sofia", "` ACC-10342` (leading space)", "Same result as `ACC-10342`", "ACC-10342", typed(" ACC-10342"))
    record(5, "Ethan", "`acc-10918` (lower case)", "Same result as `ACC-10918`", "ACC-10918", typed("acc-10918"))
    got = typed("ACC-11347")
    record(6, "Daniel", "`ACC-11347`", "Plain not-in-list message, no crash", None, got,
           extra_ok="isn't in the Q3 call list" in got.get("message", ""), shown=got.get("message"))
    box = p.get_by_label("Pick by workspace name")
    box.click(); box.fill("fieldnote2809"); p.wait_for_timeout(300)
    p.locator('[data-slot="combobox-item"]').first.click(); p.wait_for_timeout(300)
    record(7, "Sofia", "Picks Design Studio · fieldnote2809.io from the workspace search", "Same four values as typing the ID",
           "ACC-10809", card(p))
    p.get_by_role("tab", name="Top school account").click(); p.wait_for_timeout(300)
    acc = p.locator("#account-id").input_value(); got = card(p)
    record(8, "Ethan", "Top school account tab", "Highest-ranked school, outside the top 100, reason mentions student sign-ups",
           acc, got, extra_ok=int(rows[acc]["rank"]) > 100 and "student sign-ups" in got.get("reason", ""),
           shown=f"{acc}: {got.get('rank')}, score {got.get('score')}, reason mentions student sign-ups")
    p.get_by_role("tab", name="Call now").click(); p.wait_for_timeout(300)
    ids = [t.get_attribute("data-id") for t in p.locator('[data-k="queue"] tr').all()]
    ranks = [int(rows[i]["rank"]) for i in ids]
    bad = [i for i in ids if rows[i]["band"] != "Call now" or rows[i]["status"]]
    results.append((9, "Hannah", "Call now tab", "Only Call now accounts with no status, sorted by rank, each with score and reason",
                    f"{len(ids)} accounts, ranks {ranks[0]}-{ranks[-1]} in order, none paid or blocked",
                    "Pass" if ranks == sorted(ranks) and not bad and ids else "FAIL"))
    print(9, results[-1][-1], results[-1][4])
    got = typed("ACC-10801")
    record(10, "Daniel", "`ACC-10801` (paying)", "Four values plus a clear sign it already pays; no blank scores or reasons",
           "ACC-10801", got, extra_ok=got.get("customer") and "Already a customer" in got.get("band", ""),
           shown=f"{got.get('rank')}, score {got.get('score')}, green 'Already a customer' alert, out of the call queue")
    if SHOT:
        p.evaluate("window.scrollTo(0,0)"); p.wait_for_timeout(300); p.screenshot(path=SHOT)
    got = typed("ACC-10577")
    p.get_by_role("tab", name="Call this week").click(); p.wait_for_timeout(300)
    in_week = "ACC-10577" in [t.get_attribute("data-id") for t in p.locator('[data-k="queue"] tr').all()]
    record("Extra", "Lauren", "`ACC-10577` (asked to buy)", "Call this week, and listed in the Call this week tab",
           "ACC-10577", got, extra_ok=in_week, shown=f"{got.get('rank')}, score {got.get('score')}, {got.get('band')}, in Call this week tab: {in_week}")
    blanks = sum(1 for r in rows.values() if not r["reason"].strip() or not r["score"].strip())
    print("Rows with a blank score or reason:", blanks)
    b.close()

with open("lookup_results.md", "w", encoding="utf-8") as f:
    f.write("| # | Rep | What the rep enters | What it should show | What the dashboard showed | Result |\n|---|---|---|---|---|---|\n")
    for r in results:
        f.write("| " + " | ".join(str(x) for x in r) + " |\n")
