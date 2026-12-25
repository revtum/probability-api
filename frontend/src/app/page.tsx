"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { GameCard } from "@/components/GameCard";
import { InjuryNews } from "@/components/InjuryNews";
import { PickCard, PickGrid } from "@/components/PickCard";
import { SiteComparison } from "@/components/SiteComparison";
import { Choices, DayTabs, Empty, Loading, Problem } from "@/components/ui";
import { ValueBets } from "@/components/ValueBets";
import { YourChanges } from "@/components/YourChanges";
import { buildUrl, useApi } from "@/lib/api";
import { day, easternDate, percent, plural, timeAgo } from "@/lib/format";
import { useHidden } from "@/lib/useHidden";
import { lineupOf, useMarks } from "@/lib/useMarks";
import { useStored } from "@/lib/useStored";
import type {
  BestBets,
  DayRoster,
  Item,
  ItemList,
  OddsComparison,
  Performance,
  PredictedMatch,
  Stat,
  StatsPerformance,
} from "@/lib/types";

export default function TodayPage() {
  const [date, setDate] = useState("");
  const [kind, setKind] = useStored<"all" | "popular">("bets", "popular");
  const { marks, toggle, clear } = useMarks();
  // Without a chosen date, the API picks the next day with games.
  const [nextDay, setNextDay] = useState("");
  const dayMarks = marks.filter((mark) => mark.gameDate === (date || nextDay));
  const lineup = lineupOf(dayMarks);
  const { hidden, hide, showAgain } = useHidden();
  const dayHidden = hidden.filter((bet) => bet.gameDate === (date || nextDay));
  const lineupFor = (matchId: number) =>
    lineupOf(dayMarks.filter((mark) => mark.matchId === matchId));
  const bets = useApi<Item<BestBets>>(
    buildUrl("/v2/predictions/best-bets", {
      date,
      bets: kind,
      ...lineup,
      hide: dayHidden.map((bet) => `${bet.playerId}:${bet.stat}`).join(","),
    }),
  );
  const body = bets.body?.data;
  const shown = body?.gameDate ?? null;
  useEffect(() => {
    if (!date && shown) setNextDay(shown);
  }, [date, shown]);
  const games = useApi<ItemList<PredictedMatch>>(
    shown &&
      buildUrl("/v2/predictions/upcoming", {
        dateFrom: shown,
        dateTo: shown,
        pageSize: 100,
        ...lineup,
      }),
  );
  const roster = useApi<Item<DayRoster>>(
    shown && buildUrl("/v2/predictions/player-stats/roster", { date: shown }),
  );
  const stats = useApi<Item<StatsPerformance>>(
    buildUrl("/v2/predictions/player-stats/performance"),
  );
  const compared = useApi<ItemList<OddsComparison>>(
    body?.oddsLoadedAt && shown
      ? buildUrl("/v2/predictions/best-bets/compare", { date: shown, pageSize: 500 })
      : null,
  );
  /** Every site's odds for a player's stat, or for who wins if there's no player. */
  const sitesFor = (matchId: number, playerId?: number, stat?: Stat) =>
    compared.body?.data
      .find(
        ({ bet }) =>
          bet.match.id === matchId &&
          bet.player?.id === playerId &&
          (bet.stat ?? undefined) === stat,
      )?.sites;
  const winners = useApi<Item<Performance>>(buildUrl("/v2/predictions/performance"));

  if (bets.error) return <Problem message={bets.error} onRetry={bets.retry} />;
  if (!body) return <Loading cards={6} />;
  if (shown === null) {
    return <Empty>No games are scheduled in the next 7 days.</Empty>;
  }
  const record = body.playerRecord;
  const players = body.players.toSorted((a, b) => b.confidence - a.confidence);

  return (
    <div className={bets.loading ? "opacity-60" : ""}>
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
        <h1 className="font-display text-4xl font-semibold tracking-tight sm:text-5xl">
          {day(shown, "long")}
        </h1>
        <DayTabs days={body.availableDates} value={shown} onChange={setDate} />
      </div>
      <Freshness updated={body.dataUpdatedAt} report={body.injuryReportDate} />
      <YourChanges marks={dayMarks} onClear={() => clear(dayMarks)} />

      <dl className="mt-6 mb-10 grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2">
        <Record
          name="Past best picks right"
          rate={record.accuracy}
          detail={`${record.correct.toLocaleString("en-US")} of ${record.picks.toLocaleString("en-US")}, against each player's average. The model expected ${percent(record.averageConfidence ?? 0)}, so take a little off each chance. Expect less against a sportsbook's lines.`}
        />
        <Record
          name="Past winners right"
          rate={winners.body?.data.accuracy ?? null}
          detail={
            winners.body
              ? `${winners.body.data.correct.toLocaleString("en-US")} of ${winners.body.data.gamesTested.toLocaleString("en-US")} games the model hadn't seen.`
              : ""
          }
        />
      </dl>

      {roster.body && (
        <InjuryNews
          key={`news-${shown}`}
          players={roster.body.data.players}
          marks={dayMarks}
          onChoose={({ player, matchId }, choice) =>
            toggle({ playerId: player.id, name: player.name, matchId, gameDate: shown, choice })
          }
        />
      )}

      {body.oddsLoadedAt && (
        <>
          <ValueBets bets={body.valueBets} loadedAt={body.oddsLoadedAt} />
          <SiteComparison key={shown} date={shown} />
        </>
      )}

      <section aria-labelledby="best" className="mb-14">
        <h2 id="best" className="font-display text-3xl font-semibold">
          Best player picks
        </h2>
        <p className="mt-1 mb-4 max-w-2xl text-muted">
          Up to ten picks a day with at least a 70% chance, most likely first. Lines sit just above
          each player&apos;s average, so unders are more common.
        </p>
        <div className="mb-5">
          <Choices
            label="Bets"
            value={kind}
            onChange={setKind}
            options={[
              { value: "popular", label: "Popular bets" },
              { value: "all", label: "All stats" },
            ]}
          />
          <p className="mt-2 max-w-2xl text-sm text-muted">
            {kind === "popular"
              ? "Points, rebounds, assists, threes and their combinations, which most sportsbooks offer. The record above is for these bets."
              : "Includes steals, blocks, turnovers, shots made and free throws made, which many sportsbooks don't offer."}{" "}
            Can&apos;t find one? Choose &quot;My sportsbook doesn&apos;t have this&quot; on its card
            to swap it for the next best pick.
          </p>
          {dayHidden.length > 0 && (
            <button
              type="button"
              onClick={() => showAgain(shown)}
              className="mt-2 text-sm underline hover:text-muted"
            >
              Bring back {plural(dayHidden.length, "hidden pick")}
            </button>
          )}
        </div>
        {body.players.length === 0 && (
          <Empty>No picks are strong enough this day. Later days fill in as news arrives.</Empty>
        )}
        <PickGrid key={shown}>
          {players.map((item, index) => (
            <PickCard
              // The boxes start again when the odds arrive.
              key={`${item.player.id}-${item.stat}-${compared.body !== null}`}
              item={item}
              onHide={() =>
                hide({ playerId: item.player.id, stat: item.stat, gameDate: item.match.gameDate })
              }
              onOut={() =>
                toggle({
                  playerId: item.player.id,
                  name: item.player.name,
                  matchId: item.match.id,
                  gameDate: item.match.gameDate,
                  choice: "out",
                })
              }
              sites={sitesFor(item.match.id, item.player.id, item.stat)}
              lineup={lineupFor(item.match.id)}
              rank={index + 1}
              cushion={body.cushion}
              groups={
                stats.body?.data.stats.find((past) => past.stat === item.stat)?.byConfidence ?? []
              }
            />
          ))}
        </PickGrid>
      </section>

      <section aria-labelledby="games">
        <h2 id="games" className="font-display text-3xl font-semibold">
          Games
        </h2>
        <p className="mt-1 mb-5 max-w-2xl text-muted">
          Open a game to see its full lineups and every pick.
        </p>
        {games.error && <Problem message={games.error} onRetry={games.retry} />}
        {games.loading && !games.body && <Loading cards={3} />}
        <ul className="grid gap-4 md:grid-cols-2">
          {games.body?.data.map((match) => (
            <GameCard
              key={`${match.id}-${compared.body !== null}`}
              match={match}
              sites={sitesFor(match.id)}
              lineup={lineupFor(match.id)}
              cushion={body.cushion}
              groups={winners.body?.data.byConfidence ?? []}
            />
          ))}
        </ul>
      </section>
      <p className="mt-10 text-sm text-muted">
        A likely pick isn&apos;t always a good bet: the odds have to pay enough for the risk.
        That&apos;s why a card can say 80% and still tell you to skip. <Link href="/results/" className="underline">See past results</Link>.
      </p>
    </div>
  );
}

/** Old injury news is the easiest way to get bad picks, so say how old it is. */
function Freshness({ updated, report }: { updated: string | null; report: string | null }) {
  const isOld = report === null || report < easternDate(0);
  return (
    <p className="mt-3 text-sm text-muted">
      {updated && `Data updated ${timeAgo(updated)}. `}
      {report && `Injury report from ${day(report)}. `}
      {isOld && (
        <strong className="font-semibold text-ink">
          Today&apos;s injury report isn&apos;t loaded, so check who&apos;s out yourself.
        </strong>
      )}
    </p>
  );
}

function Record(props: { name: string; rate: number | null; detail: string }) {
  return (
    <div className="flex items-center gap-4 bg-surface p-4">
      <dd className="font-display text-4xl font-semibold tabular-nums">
        {props.rate === null ? "–" : percent(props.rate, 1)}
      </dd>
      <dt>
        <span className="font-medium">{props.name}</span>
        <span className="block text-sm text-muted">{props.detail}</span>
      </dt>
    </div>
  );
}
