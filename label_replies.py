"""Label every reply in the Q3 2026 outbound email export by buying intent.

Usage (from the project folder):
    python3 label_replies.py

Reads OPENROUTER_API_KEY from .env in this folder. The key is never printed or written anywhere else.
Optional: set MODEL in .env (default: openai/gpt-4o-mini).
"""
import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
INPUT = os.path.join(HERE, "Q3 2026 Outbound Email Reply Export.csv")
OUTPUT = os.path.join(HERE, "Q3 2026 Reply Intent Labels.csv")
EXPECTED_ROWS = 840
BATCH_SIZE = 20
MAX_RETRIES = 4

LABELS = {
    "Ready to buy": "asks for an order form, contract, quote, seat pricing, or how to upgrade the whole team",
    "Evaluating": "comparing us with a rival, trialling tools, or asking for a discount against a competitor's quote",
    "Product question": "a question that could block the deal, such as SSO, permissions, integrations, data residency or migration",
    "Referral": "points to someone else, such as an IT lead, procurement, a head of engineering or an ops manager",
    "Not now": "interested later, for example next quarter, after a reorg or planning cycle, or happy on free for now",
    "Out of office": "an auto-reply",
    "Lost to competitor": "has signed with or is moving to another tool",
    "Not interested": "a plain no",
    "Student / personal": "a student, school or personal-use account",
    "Unsubscribe": "asks to be removed or to stop emailing",
}
FALLBACK = "Needs review"
ALLOWED = set(LABELS) | {FALLBACK}

PRIORITY = {
    "Ready to buy": "P1", "Evaluating": "P1",
    "Product question": "P2", "Referral": "P2",
    "Not now": "P3", "Out of office": "P3",
    "Lost to competitor": "P4", "Not interested": "P4", "Student / personal": "P4",
    "Unsubscribe": "Suppress",
    FALLBACK: "Review",
}
NEXT_ACTION = {
    "Ready to buy": "Rep calls within 1 working day and sends order form or quote",
    "Evaluating": "Rep books a comparison call and sends competitor battlecard",
    "Product question": "Answer the blocking question, loop in solutions engineer if needed",
    "Referral": "Contact the named person, referencing the original reply",
    "Not now": "Set a follow-up task for the stated time",
    "Out of office": "Resend after they return",
    "Lost to competitor": "Close as lost, check in after 6-12 months",
    "Not interested": "Close, no follow-up this quarter",
    "Student / personal": "Send to education or self-serve, no rep time",
    "Unsubscribe": "Add to do-not-contact list now",
    FALLBACK: "Manager reads the reply and assigns a label by hand",
}


def load_env():
    path = os.path.join(HERE, ".env")
    if not os.path.exists(path):
        sys.exit("Missing .env in the project folder.")
    env = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    key = env.get("OPENROUTER_API_KEY", "")
    if not key or key == "paste-your-key-here":
        sys.exit("OPENROUTER_API_KEY is not set in .env.")
    return key, env.get("MODEL", "openai/gpt-4o-mini")


SYSTEM_PROMPT = (
    "You label B2B sales email replies by buying intent. Give each reply exactly one label from this list:\n"
    + "\n".join(f"- {k}: {v}" for k, v in LABELS.items())
    + f"\nIf a reply fits none of these, use \"{FALLBACK}\". Do not guess.\n"
    "Return JSON only, in this shape: "
    '{"labels": [{"reply_id": "...", "label": "...", "confidence": 0.0}]}. '
    "Confidence is a number from 0 to 1. Return one entry for every reply_id you are given, and no others."
)


def call_openrouter(key, model, batch):
    replies = [{"reply_id": r["reply_id"], "subject": r.get("reply_subject", ""), "body": r["reply_body"]} for r in batch]
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"replies": replies})},
        ],
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "outbound-reply-triage"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read())
    text = data["choices"][0]["message"]["content"].strip()
    if text.startswith("```"):
        text = text.strip("`").split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)["labels"]


def label_batch(key, model, batch):
    wanted = {r["reply_id"] for r in batch}
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            out = call_openrouter(key, model, batch)
            got = {}
            for item in out:
                rid = str(item.get("reply_id", "")).strip()
                label = str(item.get("label", "")).strip()
                if rid in wanted and label in ALLOWED:
                    conf = float(item.get("confidence", 0))
                    got[rid] = (label, max(0.0, min(1.0, conf)))
            missing = wanted - set(got)
            if not missing:
                return got
            print(f"  batch missing {len(missing)} valid labels, retry {attempt}/{MAX_RETRIES}")
        except urllib.error.HTTPError as e:
            # Print status and message only. Headers are never printed.
            print(f"  OpenRouter HTTP {e.code}, retry {attempt}/{MAX_RETRIES}")
            if e.code in (401, 402, 403):
                sys.exit("OpenRouter rejected the request (check the key or account credits).")
        except Exception as e:  # network, JSON parse
            print(f"  {type(e).__name__}, retry {attempt}/{MAX_RETRIES}")
        time.sleep(2 * attempt)
    # Last resort: label any reply still missing one at a time
    for r in batch:
        if r["reply_id"] not in got:
            try:
                single = call_openrouter(key, model, [r])
                item = single[0]
                if str(item.get("label")) in ALLOWED:
                    got[r["reply_id"]] = (item["label"], float(item.get("confidence", 0)))
            except Exception:
                pass
    return got


def main():
    key, model = load_env()
    with open(INPUT, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"Loaded {len(rows)} replies from {os.path.basename(INPUT)}. Model: {model}")

    results = {}
    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i:i + BATCH_SIZE]
        results.update(label_batch(key, model, batch))
        print(f"Labelled {min(i + BATCH_SIZE, len(rows))}/{len(rows)}")

    out_rows = []
    for r in rows:
        label, conf = results.get(r["reply_id"], ("", 0.0))
        out_rows.append({
            "reply_id": r["reply_id"],
            "account_id": r["account_id"],
            "reply_body": r["reply_body"],
            "intent_label": label,
            "confidence": round(conf, 2),
            "priority": PRIORITY.get(label, ""),
            "next_action": NEXT_ACTION.get(label, ""),
        })

    # Checks before saving
    problems = []
    if len(out_rows) != EXPECTED_ROWS:
        problems.append(f"Expected {EXPECTED_ROWS} rows, got {len(out_rows)}")
    dupes = [k for k, n in Counter(r["reply_id"] for r in out_rows).items() if n > 1]
    if dupes:
        problems.append(f"Duplicate reply_ids: {dupes}")
    for r in out_rows:
        if not r["intent_label"]:
            problems.append(f"{r['reply_id']}: blank label")
        elif r["intent_label"] not in ALLOWED:
            problems.append(f"{r['reply_id']}: label not in list ({r['intent_label']})")
        if not r["account_id"].strip():
            problems.append(f"{r['reply_id']}: blank account_id")
    if problems:
        print("\nCHECKS FAILED. Nothing saved. Rows that broke a rule:")
        for p in problems:
            print(" -", p)
        sys.exit(1)

    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"\nAll checks passed. Saved {len(out_rows)} rows to {os.path.basename(OUTPUT)}\n")

    print("Count per label:")
    for label, n in Counter(r["intent_label"] for r in out_rows).most_common():
        print(f"  {label:<20} {n:>4}  ({PRIORITY[label]})")

    print("\n20 random rows:")
    for r in random.Random(42).sample(out_rows, 20):
        print(f"  {r['reply_id']} | {r['intent_label']} | {r['confidence']} | {r['reply_body'][:90]}")

    low = [r for r in out_rows if r["confidence"] < 0.7]
    print(f"\nReplies with confidence below 0.7: {len(low)}")
    for r in low:
        print(f"  {r['reply_id']} | {r['intent_label']} | {r['confidence']} | {r['reply_body'][:90]}")


if __name__ == "__main__":
    main()
