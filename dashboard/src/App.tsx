import {
  AlertTriangleIcon,
  ArrowRightIcon,
  BadgeCheckIcon,
  BanIcon,
  FileSpreadsheetIcon,
  GraduationCapIcon,
  MessageSquareQuoteIcon,
  PhoneCallIcon,
  SearchIcon,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardPanel, CardTitle } from "@/components/ui/card";
import {
  Combobox,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxPopup,
} from "@/components/ui/combobox";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Spinner } from "@/components/ui/spinner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsPanel, TabsTab } from "@/components/ui/tabs";
import {
  type Account,
  type CallBand,
  CSV_FILE,
  normaliseId,
  parseCallList,
  STATUS_LABEL,
} from "@/lib/call-list";

const fmt = (n: number): string => n.toLocaleString("en-GB");
const BAND_VARIANT: Record<CallBand, "error" | "warning" | "info"> = {
  "Call now": "error",
  "Call this week": "warning",
  Nurture: "info",
};

function BandBadge({ band, muted = false }: { band: CallBand; muted?: boolean }) {
  return (
    <Badge size="lg" variant={muted ? "outline" : BAND_VARIANT[band]} className={muted ? "text-muted-foreground" : undefined}>
      {band}
    </Badge>
  );
}

function StatusBadge({ account }: { account: Account }) {
  if (!account.status) return null;
  return (
    <Badge size="lg" variant={account.status === "Already paid" ? "success" : "outline"}>
      {account.status === "Already paid" ? <BadgeCheckIcon /> : <BanIcon />}
      {STATUS_LABEL[account.status]}
    </Badge>
  );
}

const workspaceLabel = (a: Account): string => `${a.workspace_name} · ${a.company_domain} (${a.account_id})`;

export default function App() {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Account | null>(null);
  const [missingId, setMissingId] = useState<string | null>(null);
  const [tab, setTab] = useState<string>("now");
  const resultRef = useRef<HTMLDivElement>(null);

  const load = useCallback((text: string) => setAccounts(parseCallList(text)), []);

  useEffect(() => {
    fetch(encodeURI(CSV_FILE))
      .then((r) => {
        if (!r.ok) throw new Error(String(r.status));
        return r.text();
      })
      .then(load)
      .catch(() => setLoadError(true));
  }, [load]);

  const byId = useMemo(() => new Map((accounts ?? []).map((a) => [a.account_id.toUpperCase(), a])), [accounts]);
  const byWorkspace = useMemo(
    () =>
      [...(accounts ?? [])].sort(
        (a, b) => a.workspace_name.localeCompare(b.workspace_name) || a.company_domain.localeCompare(b.company_domain),
      ),
    [accounts],
  );
  const queue = useCallback((band: CallBand) => (accounts ?? []).filter((a) => a.inQueue && a.callBand === band), [accounts]);
  const callNow = useMemo(() => queue("Call now"), [queue]);
  const callWeek = useMemo(() => queue("Call this week"), [queue]);
  const nurture = useMemo(() => queue("Nurture"), [queue]);
  const outOfQueue = useMemo(() => (accounts ?? []).filter((a) => !a.inQueue), [accounts]);
  const topSchool = useMemo(
    () => (accounts ?? []).find((a) => a.domain_type === "university" || a.domain_type === "k12_school") ?? null,
    [accounts],
  );

  const lookup = useCallback(
    (input: string, scroll = true) => {
      const id = normaliseId(input);
      if (!id) return;
      const hit = byId.get(id);
      setSelected(hit ?? null);
      setMissingId(hit ? null : id);
      if (hit) history.replaceState(null, "", `#${hit.account_id}`);
      if (scroll) requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    },
    [byId],
  );

  useEffect(() => {
    if (!accounts) return;
    const hash = decodeURIComponent(location.hash.slice(1));
    if (hash) {
      setQuery(hash);
      lookup(hash, false);
    }
  }, [accounts, lookup]);

  const pick = (a: Account) => {
    setQuery(a.account_id);
    lookup(a.account_id);
  };

  if (loadError) {
    return (
      <Shell>
        <Card className="mt-8">
          <CardHeader>
            <CardTitle>Couldn't read the call list</CardTitle>
            <CardDescription>
              Open this page from a web server (GitHub Pages, or <code>python3 -m http.server</code> in the project
              folder), or load <code>{CSV_FILE}</code> here.
            </CardDescription>
          </CardHeader>
          <CardPanel>
            <Input
              type="file"
              accept=".csv"
              onChange={(e) => {
                const f = e.currentTarget.files?.[0];
                if (f) f.text().then((t) => { setLoadError(false); load(t); });
              }}
            />
          </CardPanel>
        </Card>
      </Shell>
    );
  }

  if (!accounts) {
    return (
      <Shell>
        <div className="flex items-center gap-2 py-24 text-muted-foreground">
          <Spinner /> Loading the ranked call list...
        </div>
      </Shell>
    );
  }

  const blanks = accounts.filter((a) => a.reason === "" || Number.isNaN(a.score)).length;

  return (
    <Shell count={accounts.length} blanks={blanks}>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Call now" value={callNow.length} hint="Score 80-100, waiting for a call" tone="text-destructive-foreground" icon={<PhoneCallIcon />} />
        <StatCard label="Call this week" value={callWeek.length} hint="Score 50-79, or a team that asked to buy" tone="text-warning-foreground" />
        <StatCard label="Nurture" value={nurture.length} hint="Score 0-49" tone="text-info-foreground" />
        <StatCard
          label="Out of the queue"
          value={outOfQueue.length}
          hint={(["Already paid", "Do not contact", "Hold: check unsubscribe", "Lost"] as const)
            .map((s) => `${outOfQueue.filter((a) => a.status === s).length} ${STATUS_LABEL[s].toLowerCase()}`)
            .join(" · ")}
          tone="text-muted-foreground"
        />
      </div>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Look up an account</CardTitle>
          <CardDescription>Type an account ID, or search by workspace name.</CardDescription>
        </CardHeader>
        <CardPanel className="grid gap-4 md:grid-cols-2">
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              lookup(query);
            }}
          >
            <div className="relative flex-1">
              <SearchIcon className="pointer-events-none absolute start-3 top-1/2 z-10 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                aria-label="Account ID"
                className="*:ps-9"
                id="account-id"
                onChange={(e) => setQuery(e.currentTarget.value)}
                placeholder="e.g. ACC-10809"
                size="lg"
                value={query}
              />
            </div>
            <Button size="lg" type="submit">
              Look up
            </Button>
          </form>
          <Combobox
            items={byWorkspace}
            itemToStringLabel={(a: Account) => workspaceLabel(a)}
            limit={60}
            onValueChange={(a: Account | null) => a && pick(a)}
            value={selected}
          >
            <ComboboxInput aria-label="Pick by workspace name" placeholder="Search workspace names..." size="lg" />
            <ComboboxPopup>
              <ComboboxEmpty>No workspace matches.</ComboboxEmpty>
              <ComboboxList>
                {(a: Account) => (
                  <ComboboxItem key={a.account_id} value={a}>
                    <div className="flex items-center justify-between gap-3">
                      <span className="truncate">
                        <span className="font-medium">{a.workspace_name}</span>{" "}
                        <span className="text-muted-foreground">{a.company_domain}</span>
                      </span>
                      <span className="shrink-0 font-mono text-muted-foreground text-xs">{a.account_id}</span>
                    </div>
                  </ComboboxItem>
                )}
              </ComboboxList>
            </ComboboxPopup>
          </Combobox>
        </CardPanel>
      </Card>

      <div className="scroll-mt-6" ref={resultRef}>
        {missingId && (
          <Alert className="mt-6" data-k="missing" variant="warning">
            <AlertTriangleIcon />
            <AlertTitle>{missingId} isn't in the Q3 call list, so it has no score yet.</AlertTitle>
            <AlertDescription>Check the ID. If it's right, the workspace was flagged after this list was built.</AlertDescription>
          </Alert>
        )}
        {selected && <AccountCard account={selected} total={accounts.length} queue={queue(selected.callBand)} />}
      </div>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Who to call first</CardTitle>
          <CardDescription>Accounts already paying, unsubscribed or lost are kept out of every queue.</CardDescription>
        </CardHeader>
        <CardPanel>
          <Tabs
            onValueChange={(v) => {
              setTab(String(v));
              if (v === "school" && topSchool) pick(topSchool);
            }}
            value={tab}
          >
            <TabsList>
              <TabsTab value="now">Call now · {callNow.length}</TabsTab>
              <TabsTab value="week">Call this week · {callWeek.length}</TabsTab>
              <TabsTab value="school">
                <GraduationCapIcon />
                Top school account
              </TabsTab>
            </TabsList>
            <TabsPanel className="mt-3" value="now">
              <QueueTable rows={callNow} onPick={pick} />
            </TabsPanel>
            <TabsPanel className="mt-3" value="week">
              <QueueTable rows={callWeek} onPick={pick} />
            </TabsPanel>
            <TabsPanel className="mt-3" value="school">
              {topSchool && (
                <>
                  <p className="mb-3 text-muted-foreground text-sm">
                    The highest-ranked school account sits at #{fmt(topSchool.rank)} of {fmt(accounts.length)}, so student
                    sign-ups no longer reach the top of the list.
                  </p>
                  <QueueTable rows={[topSchool]} onPick={pick} />
                </>
              )}
            </TabsPanel>
          </Tabs>
        </CardPanel>
      </Card>
    </Shell>
  );
}

function Shell({ children, count, blanks }: { children: React.ReactNode; count?: number; blanks?: number }) {
  return (
    <div className="min-h-screen bg-[color-mix(in_srgb,var(--background),var(--color-black)_2%)]">
      <header className="border-b bg-background">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-5 lg:px-6">
          <div className="flex items-center gap-3">
            <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <PhoneCallIcon className="size-4.5" />
            </div>
            <div>
              <h1 className="font-semibold text-lg leading-tight">Call list dashboard</h1>
              <p className="text-muted-foreground text-sm">Q3 2026 flagged free workspaces, ranked for reps</p>
            </div>
          </div>
          {count !== undefined && (
            <div className="flex items-center gap-2 text-muted-foreground text-sm" data-k="source">
              <FileSpreadsheetIcon className="size-4" />
              {fmt(count)} accounts read from <span className="font-medium text-foreground">{CSV_FILE}</span>
              {blanks ? <Badge variant="error">{blanks} rows missing a score or reason</Badge> : null}
            </div>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 lg:px-6">{children}</main>
    </div>
  );
}

function StatCard({ label, value, hint, tone, icon }: { label: string; value: number; hint: string; tone: string; icon?: React.ReactNode }) {
  return (
    <Card>
      <CardPanel className="p-5">
        <div className="flex items-center justify-between text-muted-foreground text-sm">
          {label}
          <span className={`[&_svg]:size-4 ${tone}`}>{icon}</span>
        </div>
        <div className={`mt-1 font-semibold text-3xl tabular-nums ${tone}`}>{fmt(value)}</div>
        <div className="mt-1 text-muted-foreground text-xs leading-snug">{hint}</div>
      </CardPanel>
    </Card>
  );
}

function AccountCard({ account: a, total, queue }: { account: Account; total: number; queue: Account[] }) {
  const queuePos = queue.findIndex((x) => x.account_id === a.account_id) + 1;
  return (
    <Card className="mt-6" data-k="account">
      <CardPanel className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-muted-foreground text-sm">
              <span className="font-mono">{a.account_id}</span>
              <span>·</span>
              <span>{a.domain_type} domain</span>
              <span>·</span>
              <span>Rep: {a.rep_owner}</span>
            </div>
            <h2 className="mt-1 font-semibold text-2xl">{a.workspace_name}</h2>
            <p className="text-muted-foreground text-sm">
              {a.company_domain} · {a.industry || "Industry not set"} · {a.country}
            </p>
          </div>
          <div className="text-right">
            <div className="font-bold text-4xl tabular-nums leading-none" data-k="rank">
              #{fmt(a.rank)} <span className="font-medium text-lg text-muted-foreground">of {fmt(total)}</span>
            </div>
            <div className="mt-2 text-muted-foreground text-sm">
              {a.inQueue ? `${a.callBand} queue · #${fmt(queuePos)} of ${fmt(queue.length)}` : "Not in the call queue"}
            </div>
          </div>
        </div>

        {a.status === "Already paid" && (
          <Alert className="mt-5" data-k="customer" variant="success">
            <BadgeCheckIcon />
            <AlertTitle>Already a customer</AlertTitle>
            <AlertDescription>Don't sell to this account. Next step: {a.next_step.toLowerCase()}.</AlertDescription>
          </Alert>
        )}
        {a.status && a.status !== "Already paid" && (
          <Alert className="mt-5" variant="error">
            <BanIcon />
            <AlertTitle>{STATUS_LABEL[a.status]}</AlertTitle>
            <AlertDescription>{a.next_step}.</AlertDescription>
          </Alert>
        )}

        <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Tile label="Score">
            <span data-k="score">{a.score} / 100</span>
          </Tile>
          <Tile label="Call priority band">
            <div className="flex flex-wrap gap-1.5" data-k="band">
              <BandBadge band={a.callBand} muted={!a.inQueue} />
              <StatusBadge account={a} />
            </div>
          </Tile>
          <Tile label="Next step">
            <span className="text-base">{a.next_step}</span>
          </Tile>
          <Tile label="Pricing visits, 30 days">
            {fmt(a.pricing_page_visits_30d)}
            {a.churn_risk === "Yes" && (
              <Badge className="ms-2 align-middle" variant="warning">
                Comparing tools
              </Badge>
            )}
          </Tile>
        </div>

        <div className="mt-5 rounded-xl border bg-muted/60 p-4">
          <div className="mb-1 flex items-center gap-1.5 font-medium text-muted-foreground text-xs uppercase tracking-wide">
            <MessageSquareQuoteIcon className="size-3.5" />
            What to say
          </div>
          <p className="text-base" data-k="reason">
            {a.reason}
          </p>
        </div>

        <Separator className="my-5" />

        <div className="grid grid-cols-3 gap-4 md:grid-cols-6">
          <Signal label="company seats" value={a.company_domain_seats} />
          <Signal label="weekly users" value={a.weekly_active_users} />
          <Signal label="teamspaces" value={a.teamspaces} />
          <Signal label="integrations" value={a.integrations_connected} />
          <Signal label="pages, 30 days" value={a.pages_created_30d} />
          <Signal label="email replies" value={a.replies} />
        </div>
        <p className="mt-4 text-muted-foreground text-sm">
          {a.last_reply_label
            ? `Last reply: ${a.last_reply_label} on ${a.last_reply_date}${a.reply_trusted === "No" ? ". Its domain doesn't match this account, so it didn't change the score." : "."}`
            : "No reply to outbound email."}
        </p>
      </CardPanel>
    </Card>
  );
}

function Tile({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl bg-muted/60 p-3.5">
      <div className="font-medium text-muted-foreground text-xs uppercase tracking-wide">{label}</div>
      <div className="mt-1.5 font-semibold text-xl tabular-nums">{children}</div>
    </div>
  );
}

function Signal({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="font-semibold text-lg tabular-nums">{fmt(value)}</div>
      <div className="text-muted-foreground text-xs">{label}</div>
    </div>
  );
}

function QueueTable({ rows, onPick }: { rows: Account[]; onPick: (a: Account) => void }) {
  if (!rows.length) {
    return <p className="py-6 text-center text-muted-foreground text-sm">No accounts in this band are waiting for a call.</p>;
  }
  return (
    <Table variant="card">
      <TableHeader>
        <TableRow>
          <TableHead className="w-16">Rank</TableHead>
          <TableHead>Account</TableHead>
          <TableHead className="w-16">Score</TableHead>
          <TableHead>Rep</TableHead>
          <TableHead>What to say</TableHead>
          <TableHead className="w-8" />
        </TableRow>
      </TableHeader>
      <TableBody data-k="queue">
        {rows.map((a) => (
          <TableRow className="cursor-pointer" data-id={a.account_id} key={a.account_id} onClick={() => onPick(a)}>
            <TableCell className="font-medium tabular-nums">#{fmt(a.rank)}</TableCell>
            <TableCell>
              <div className="font-medium">{a.workspace_name}</div>
              <div className="mt-1 text-muted-foreground text-xs">
                <span className="font-mono">{a.account_id}</span> · {a.company_domain}
              </div>
            </TableCell>
            <TableCell className="tabular-nums">{a.score}</TableCell>
            <TableCell>{a.rep_owner}</TableCell>
            <TableCell className="max-w-md whitespace-normal leading-snug">{a.reason}</TableCell>
            <TableCell>
              <ArrowRightIcon className="size-4 text-muted-foreground" />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
