"""Score all 1,200 flagged accounts, join reply labels, assign call bands and write a reason per account.

Usage (from the project folder):
    python3 score_accounts.py
"""
import os
import sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ws_path = os.path.join(HERE, "notion_flagged_accounts_q3_2026.csv")
labels_path = os.path.join(HERE, "Q3 2026 Reply Intent Labels.csv")
export_path = os.path.join(HERE, "Q3 2026 Outbound Email Reply Export.csv")
out_path = os.path.join(HERE, "Q3 2026 Rep Call List.csv")
w = pd.read_csv(ws_path)
l = pd.read_csv(labels_path)
e = pd.read_csv(export_path)


def band_pts(v, bands):
    for lo, pts in bands:
        if v >= lo:
            return pts
    return 0


SEATS = [(50, 40), (20, 34), (5, 6)]
WAU = [(50, 25), (20, 18), (10, 6), (5, 3)]
TEAMSPACES = [(6, 10), (4, 7), (3, 3)]
INTEGR = [(4, 10), (3, 7), (2, 3)]
PAGES = [(400, 10), (200, 5)]
PRICING = [(8, 5), (4, 3), (1, 1)]

w["behaviour_score"] = (
    w.company_domain_seats.apply(band_pts, bands=SEATS)
    + w.weekly_active_users.apply(band_pts, bands=WAU)
    + w.teamspaces.apply(band_pts, bands=TEAMSPACES)
    + w.integrations_connected.apply(band_pts, bands=INTEGR)
    + w.pages_created_30d.apply(band_pts, bands=PAGES)
    + w.pricing_page_visits_30d.apply(band_pts, bands=PRICING)
)

# Latest reply per account, trusted only when the reply export's domain type matches the workspace file
l = l.merge(e[["reply_id", "domain_type", "reply_received_date"]], on="reply_id")
l = l.merge(w[["account_id", "domain_type"]].rename(columns={"domain_type": "ws_domain_type"}), on="account_id")
l["reply_trusted"] = l.domain_type == l.ws_domain_type
l = l.sort_values(["account_id", "reply_received_date", "reply_id"])
latest = l.groupby("account_id").tail(1).set_index("account_id")
counts = l.groupby("account_id").size()

w = w.join(latest[["intent_label", "reply_received_date", "reply_trusted"]], on="account_id")
w["replies"] = w.account_id.map(counts).fillna(0).astype(int)
w["intent_label"] = w.intent_label.fillna("No reply")
w["reply_trusted"] = w.reply_trusted.fillna(False).astype(bool)

REPLY_PTS = {"Ready to buy": 15, "Evaluating": 10, "Product question": 5, "Referral": 5, "Not interested": -10}
w["reply_points"] = [REPLY_PTS.get(lbl, 0) if t else 0 for lbl, t in zip(w.intent_label, w.reply_trusted)]

s = (w.behaviour_score + w.reply_points).clip(0, 100)
s = s.where(w.domain_type != "personal", s.clip(upper=10))
s = s.where(~w.domain_type.isin(["university", "k12_school"]), s.clip(upper=20))
floor = (w.domain_type == "company") & (w.company_domain_seats >= 5)
s = s.where(~floor, s.clip(lower=30))
w["score"] = s.astype(int)


def band(r):
    if r.converted_to_paid:
        return "Already paid"
    if r.intent_label == "Unsubscribe":
        return "Do not contact" if r.reply_trusted else "Hold: check unsubscribe"
    if r.intent_label == "Lost to competitor" and r.reply_trusted:
        return "Lost"
    if r.score >= 80:
        return "Hot"
    if r.score >= 50:
        return "Warm"
    # A company that asked to buy or is comparing tools gets a rep reply even if the team is small
    if r.reply_trusted and r.domain_type == "company" and r.intent_label in ("Ready to buy", "Evaluating"):
        return "Warm"
    if r.score >= 30:
        return "Nurture"
    return "Low"


w["band"] = w.apply(band, axis=1)
w["churn_risk"] = w.band.isin(["Hot", "Warm"]) & (w.pricing_page_visits_30d >= 8)


def call_by(r):
    if r.band == "Hot":
        fast = r.churn_risk or (r.reply_trusted and r.intent_label in ("Ready to buy", "Evaluating"))
        return "Call within 1 working day" if fast else "Call within 2 working days"
    return {
        "Warm": "Rep email this week",
        "Nurture": "Automated nurture",
        "Low": "Self-serve, no rep time",
        "Already paid": "Hand to account management",
        "Do not contact": "Do not contact",
        "Hold: check unsubscribe": "Check who unsubscribed before any contact",
        "Lost": "Check in after 6-12 months",
    }[r.band]


w["next_step"] = w.apply(call_by, axis=1)



def people(n):
    return f"{n} person" if n == 1 else f"{n} people"


def reason(r):
    seats, wau, dom = r.company_domain_seats, r.weekly_active_users, r.company_domain
    lbl, t = r.intent_label, r.reply_trusted
    if r.band == "Already paid":
        return f"You moved to {r.converted_plan} on {r.conversion_date}, so I'm calling to make sure your team is set up and getting value from it."
    if r.band == "Do not contact":
        return "They asked us to stop emailing them, so we don't contact this account."
    if r.band == "Hold: check unsubscribe":
        return "Someone linked to this account asked us to stop emailing, so confirm who it was before anyone reaches out."
    if r.band == "Lost":
        return "They told us they've moved to another tool, so check back in 6-12 months."
    if r.domain_type == "personal":
        return "This is a personal workspace with no company team behind it, so the free plan or a self-serve upgrade fits best."
    if r.domain_type in ("university", "k12_school"):
        return f"This is a school workspace with {r.student_signups} student sign-ups, so our education offer fits better than a sales call."
    if r.band == "Warm" and r.score < 50:
        ask = "asked how to upgrade" if lbl == "Ready to buy" else "said you're comparing tools"
        return f"You {ask}, so I wanted to get you the right plan for your {people(seats)} at {dom} before you decide."
    if r.band in ("Hot", "Warm"):
        pricing = f", and your team has looked at pricing {r.pricing_page_visits_30d} times this month" if r.churn_risk else ""
        if t and lbl == "Ready to buy":
            return f"You asked about upgrading, and with {seats} people from {dom} already in the workspace I can get you a team quote today."
        if t and lbl == "Evaluating":
            return f"You mentioned you're comparing tools, and {wau} of your team use the workspace every week, so let's make sure a switch doesn't cost you that work."
        if t and lbl == "Product question":
            return f"You had a question that could hold up rollout, so I want to answer it and show how the team plan handles it for your {people(seats)}."
        if t and lbl == "Referral":
            return f"Your colleague pointed us to you, and {people(seats)} from {dom} already use the workspace, so you're the right person to talk plans with."
        return f"{people(seats)} from {dom} are in your workspace and {wau} use it every week{pricing}, so you've outgrown the free plan."
    if r.band == "Nurture":
        return f"You have {people(seats)} from {dom} in the workspace and {wau} using it each week, so we'll keep sharing tips until a team plan makes sense."
    return f"With {people(seats)} from {dom} and {wau} using it each week, the free plan still covers what you need."


w["reason"] = w.apply(reason, axis=1)

ORDER = {"Hot": 0, "Warm": 1, "Nurture": 2, "Low": 3, "Hold: check unsubscribe": 4, "Lost": 5, "Do not contact": 6, "Already paid": 7}
w["_o"] = w.band.map(ORDER)
w["_fast"] = w.next_step.eq("Call within 1 working day")
w = w.sort_values(["_o", "_fast", "score", "weekly_active_users"], ascending=[True, False, False, False])
w["rank"] = range(1, len(w) + 1)
w["reply_trusted"] = w.reply_trusted.map({True: "Yes", False: "No"}).where(w.replies > 0, "")
w["churn_risk"] = w.churn_risk.map({True: "Yes", False: ""})
w["last_reply_date"] = w.reply_received_date.fillna("")
w["last_reply_label"] = w.intent_label.where(w.replies > 0, "")
w["converted_to_paid"] = w.converted_to_paid.map({True: "Yes", False: "No"})

# Output Daniel's call priority bands, and keep paid, unsubscribed and lost accounts in a separate status
# column so the dashboard reads both straight from this file instead of working them out again.
STATUS_TIERS = ["Already paid", "Do not contact", "Hold: check unsubscribe", "Lost"]
TIER_TO_BAND = {"Hot": "Call now", "Warm": "Call this week", "Nurture": "Nurture", "Low": "Nurture"}
w["status"] = w.band.where(w.band.isin(STATUS_TIERS), "")
w["band"] = [
    TIER_TO_BAND[t] if t in TIER_TO_BAND else ("Call now" if s >= 80 else "Call this week" if s >= 50 else "Nurture")
    for t, s in zip(w.band, w.score)
]

cols = ["rank", "account_id", "workspace_name", "company_domain", "domain_type", "rep_owner", "score", "band", "status",
        "next_step", "churn_risk", "reason", "last_reply_label", "last_reply_date", "replies",
        "reply_trusted", "behaviour_score", "reply_points", "company_domain_seats", "weekly_active_users",
        "teamspaces", "integrations_connected", "pages_created_30d", "pricing_page_visits_30d", "industry",
        "country", "converted_to_paid"]
out = w[cols]

# Checks before saving
problems = []
if len(out) != 1200:
    problems.append(f"Expected 1,200 rows, got {len(out)}")
dupes = out.account_id[out.account_id.duplicated()].tolist()
if dupes:
    problems.append(f"Accounts listed more than once: {dupes}")
blank = out.account_id[out.band.isna() | (out.band.astype(str).str.strip() == "")].tolist()
if blank:
    problems.append(f"Accounts with no band: {blank}")
wrong = out[out.domain_type.isin(["personal", "university", "k12_school"]) & out.band.isin(["Call now", "Call this week"]) & (out.status == "")]
for _, r in wrong.iterrows():
    problems.append(f"{r.account_id}: {r.domain_type} account in {r.band}")
jargon = out.account_id[out.reason.str.contains(r"\b(score|band|nurture)\b", case=False)].tolist()
if jargon:
    problems.append(f"Reasons using internal terms: {jargon}")
if problems:
    print("CHECKS FAILED. Nothing saved:")
    for p in problems:
        print(" -", p)
    sys.exit(1)

out.to_csv(out_path, index=False)
print(f"All checks passed. Saved {len(out)} rows to {os.path.basename(out_path)}\n")
print("Call queue (accounts with no status):")
print(out[out.status == ""].band.value_counts().to_string())
print("\nStatus (kept out of every call queue):")
print(out[out.status != ""].status.value_counts().to_string())
print("\nCall now timing:")
print(out[(out.band == "Call now") & (out.status == "")].next_step.value_counts().to_string())
print("\nTop 20:")
pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 110)
print(out.head(20)[["rank", "account_id", "rep_owner", "score", "band", "status", "next_step", "reason"]].to_string(index=False))
