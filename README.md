# outbound-reply-triage

Labels all 840 replies from the Q3 2026 outbound email campaign by buying intent, so reps know who to call first.

## Files

- `Q3 2026 Outbound Email Reply Export.csv` - the 840 raw replies (input)
- `label_replies.py` - sends replies to OpenRouter in batches of 20 and labels each one
- `Q3 2026 Reply Intent Labels.csv` - the output, one row per reply
- `.env` - holds `OPENROUTER_API_KEY`. Not in the repo (blocked by `.gitignore`)

## Labels

| Label | Meaning | Priority |
| --- | --- | --- |
| Ready to buy | Asks for an order form, contract, quote, seat pricing, or how to upgrade the whole team | P1 |
| Evaluating | Comparing us with a rival, trialling tools, or asking for a discount against a competitor's quote | P1 |
| Product question | A question that could block the deal: SSO, permissions, integrations, data residency, migration | P2 |
| Referral | Points to someone else: IT lead, procurement, head of engineering, ops manager | P2 |
| Not now | Interested later: next quarter, after a reorg or planning cycle, happy on free for now | P3 |
| Out of office | An auto-reply | P3 |
| Lost to competitor | Has signed with or is moving to another tool | P4 |
| Not interested | A plain no | P4 |
| Student / personal | A student, school or personal-use account | P4 |
| Unsubscribe | Asks to be removed or to stop emailing | Suppress |
| Needs review | Fits none of the above. The model does not guess | Review |

## Output columns

`reply_id, account_id, reply_body, intent_label, confidence, priority, next_action`

`account_id` joins each label to the scored accounts.

## Checks before saving

The script refuses to save unless the file has exactly 840 rows, no duplicate `reply_id`s, no blank labels or account IDs, and only labels from the list. It then prints the count per label, 20 random rows and every reply with confidence below 0.7 for a manual review.

## Run it

```
cd ~/Documents/outbound-reply-triage
python3 label_replies.py
```
