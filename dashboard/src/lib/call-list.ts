// Reads the ranked call list CSV. Every number the dashboard shows comes from here.

export const CSV_FILE = "Q3 2026 Rep Call List.csv";

export type CallBand = "Call now" | "Call this week" | "Nurture";
export type Status = "" | "Already paid" | "Do not contact" | "Hold: check unsubscribe" | "Lost";

export interface Account {
  rank: number;
  account_id: string;
  workspace_name: string;
  company_domain: string;
  domain_type: string;
  rep_owner: string;
  score: number;
  band: string;
  next_step: string;
  churn_risk: string;
  reason: string;
  last_reply_label: string;
  last_reply_date: string;
  replies: number;
  reply_trusted: string;
  company_domain_seats: number;
  weekly_active_users: number;
  teamspaces: number;
  integrations_connected: number;
  pages_created_30d: number;
  pricing_page_visits_30d: number;
  industry: string;
  country: string;
  callBand: CallBand;
  status: Status;
  inQueue: boolean;
}

const STATUS_BANDS: Status[] = ["Already paid", "Do not contact", "Hold: check unsubscribe", "Lost"];
const NUMBER_FIELDS = [
  "rank", "score", "replies", "company_domain_seats", "weekly_active_users", "teamspaces",
  "integrations_connected", "pages_created_30d", "pricing_page_visits_30d",
] as const;

export const STATUS_LABEL: Record<Exclude<Status, "">, string> = {
  "Already paid": "Already a customer",
  "Do not contact": "Do not contact",
  "Hold: check unsubscribe": "Hold: check unsubscribe",
  Lost: "Lost to a competitor",
};

export function callBandFor(score: number): CallBand {
  if (score >= 80) return "Call now";
  if (score >= 50) return "Call this week";
  return "Nurture";
}

function parseCSV(text: string): Record<string, string>[] {
  const out: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); field = "";
      if (row.length > 1 || row[0] !== "") out.push(row);
      row = [];
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); out.push(row); }
  const head = out.shift() ?? [];
  return out.map((r) => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? "").trim()])));
}

export function parseCallList(text: string): Account[] {
  return parseCSV(text)
    .map((raw) => {
      const a = { ...raw } as unknown as Account;
      for (const k of NUMBER_FIELDS) (a as unknown as Record<string, number>)[k] = Number(raw[k]);
      a.callBand = callBandFor(a.score);
      a.status = (STATUS_BANDS as string[]).includes(raw.band) ? (raw.band as Status) : "";
      a.inQueue = !a.status;
      return a;
    })
    .sort((x, y) => x.rank - y.rank);
}

// IDs pasted from emails can carry spaces and odd case, so normalise before matching.
export const normaliseId = (input: string): string => input.trim().toUpperCase();
