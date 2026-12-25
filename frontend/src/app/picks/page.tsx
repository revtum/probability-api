"use client";

import Link from "next/link";
import { useState } from "react";
import { TeamBadge } from "@/components/TeamBadge";
import { Choices, Empty, Loading, PageHeading, Pager, Problem } from "@/components/ui";
import { buildUrl, send, useApi } from "@/lib/api";
import { money } from "@/lib/bets";
import { american, day, percent, plural } from "@/lib/format";
import { statName } from "@/lib/stats";
import type { Item, ItemList, PickResult, PickSummary, SavedPick } from "@/lib/types";

// With fewer picks than this, the record is mostly luck.
const ENOUGH_PICKS = 200;

export default function PicksPage() {
  const [status, setStatus] = useState<"all" | "pending" | "finished">("all");
  const [page, setPage] = useState(1);
  const summary = useApi<Item<PickSummary>>(buildUrl("/v2/picks/summary"));
  const list = useApi<ItemList<SavedPick>>(
    buildUrl("/v2/picks", { status: status === "all" ? null : status, page }),
  );
  const [error, setError] = useState<string | null>(null);

  async function remove(pick: SavedPick) {
    if (!window.confirm(`Delete this pick? ${describe(pick)}`)) return;
    setError(null);
    try {
      await send("DELETE", `/v2/picks/${pick.id}`);
      // The last pick on a page leaves that page empty.
      if (list.body?.data.length === 1 && page > 1) setPage(page - 1);
      list.retry();
      summary.retry();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <>
      <PageHeading title="My picks">
        Save picks with the real line and odds you see, and they&apos;re scored after the game. This
        is how you find out whether the picks hold up against a sportsbook.
      </PageHeading>
      {summary.error && <Problem message={summary.error} onRetry={summary.retry} />}
      {summary.body && summary.body.data.saved > 0 && <Summary data={summary.body.data} />}

      <div className="mb-5">
        <Choices
          label="Show"
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All" },
            { value: "pending", label: "Waiting" },
            { value: "finished", label: "Finished" },
          ]}
        />
      </div>
      {error && (
        <p role="alert" className="mb-4 text-bad">
          {error}
        </p>
      )}
      {list.error && !summary.error && <Problem message={list.error} onRetry={list.retry} />}
      {list.loading && !list.body && <Loading />}
      {list.body?.data.length === 0 && (
        <Empty>
          {status === "all" ? (
            <>
              No picks yet. Open a card on the{" "}
              <Link href="/" className="underline">
                front page
              </Link>
              , type in the line and odds you see, then choose Save this pick.
            </>
          ) : (
            "No picks here."
          )}
        </Empty>
      )}
      {list.body && list.body.data.length > 0 && (
        <div className={list.loading ? "opacity-60" : ""}>
          <ul className="rounded-lg border border-line bg-surface">
            {list.body.data.map((pick) => (
              <Row key={pick.id} pick={pick} onDelete={() => remove(pick)} />
            ))}
          </ul>
          <Pager meta={list.body.meta} word="pick" onChange={setPage} />
        </div>
      )}
    </>
  );
}

function describe(pick: SavedPick): string {
  if (pick.player === null || pick.stat === null) return `${pick.team.shortName} to win`;
  const side = pick.pick === "over" ? "over" : "under";
  return `${pick.player.name} ${side} ${pick.line} ${statName(pick.stat)}`;
}

function Summary({ data }: { data: PickSummary }) {
  const finished = data.correct + data.wrong;
  if (data.accuracy === null) {
    return (
      <p className="mb-8 rounded-lg border border-line bg-surface p-5">
        {plural(data.saved, "pick")} saved. Your record shows up after the first game finishes and
        the data updates.
      </p>
    );
  }
  return (
    <section aria-label="Your record" className="mb-10">
      <dl className="grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-3">
        <Figure
          name="Right"
          value={percent(data.accuracy, 1)}
          detail={`${data.correct} of ${plural(finished, "finished pick")}. The model expected ${percent(data.expectedAccuracy ?? 0, 1)}.`}
        />
        <Figure
          name="Needed to break even"
          value={data.breakEvenAccuracy === null ? "–" : percent(data.breakEvenAccuracy, 1)}
          detail={
            data.accuracyWithOdds === null
              ? "Save picks with their odds to see this."
              : `At your odds. Those ${plural(data.picksWithOdds, "pick")} were right ${percent(data.accuracyWithOdds, 1)} of the time.`
          }
        />
        <Figure
          name="Average result"
          value={data.profitPer100 === null ? "–" : money(data.profitPer100)}
          detail="For each $100 bet, if you had bet the same on every pick with odds."
        />
      </dl>
      <p className="mt-3 max-w-2xl text-sm text-muted">
        {finished < ENOUGH_PICKS && (
          <strong className="font-semibold text-ink">Too early to tell. </strong>
        )}
        With {plural(finished, "pick")}, your true rate is probably between{" "}
        {percent(data.accuracyLow ?? 0)} and {percent(data.accuracyHigh ?? 1)}.
        {finished < ENOUGH_PICKS && ` Wait for about ${ENOUGH_PICKS} before trusting it.`}
      </p>
    </section>
  );
}

function Figure(props: { name: string; value: string; detail: string }) {
  return (
    <div className="flex flex-col bg-surface p-5">
      <dt className="text-sm text-muted">{props.name}</dt>
      <dd>
        <span className="font-display text-5xl leading-tight font-semibold tabular-nums">
          {props.value}
        </span>
        <span className="block text-sm text-muted">{props.detail}</span>
      </dd>
    </div>
  );
}

const RESULTS: Record<PickResult, [string, string]> = {
  pending: ["Waiting", "text-muted"],
  won: ["✓ Right", "text-good"],
  lost: ["✕ Wrong", "text-bad"],
  push: ["Tie", "text-muted"],
  void: ["Didn't play", "text-muted"],
};

function Row({ pick, onDelete }: { pick: SavedPick; onDelete: () => void }) {
  const [word, style] = RESULTS[pick.result];
  return (
    <li className="flex items-center gap-3 border-t border-line p-4 first:border-t-0">
      <TeamBadge team={pick.team.abbreviation} />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{describe(pick)}</p>
        <p className="text-sm text-muted">
          {pick.isHome ? "vs" : "at"} {pick.opponent.shortName}, {day(pick.match.gameDate)}.{" "}
          {percent(pick.chance)} chance
          {pick.americanOdds !== null && ` at ${american(pick.americanOdds)}`}
        </p>
      </div>
      <div className="text-right">
        <p className={`font-medium whitespace-nowrap ${style}`}>{word}</p>
        <p className="text-sm text-muted tabular-nums">
          {pick.actual !== null && `Got ${pick.actual}`}
          {pick.actual !== null && pick.profitPer100 !== null && ", "}
          {pick.profitPer100 !== null && money(pick.profitPer100)}
        </p>
      </div>
      <button
        type="button"
        onClick={onDelete}
        aria-label={`Delete ${describe(pick)}`}
        className="rounded-md p-2 text-muted hover:text-ink"
      >
        <svg viewBox="0 0 16 16" className="size-4" aria-hidden>
          <path
            d="M2.5 4h11M6.5 4V2.5h3V4M4 4l.7 9.5h6.6L12 4"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
          />
        </svg>
      </button>
    </li>
  );
}
