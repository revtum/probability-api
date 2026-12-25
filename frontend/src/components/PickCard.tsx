"use client";

import { type ReactNode, useState } from "react";
import { day, groupFor, localTime, percent, plural } from "@/lib/format";
import { statName } from "@/lib/stats";
import type { ConfidenceGroup, SiteOdds, UpcomingPlayerStat } from "@/lib/types";
import { type LineupChoice, useLines } from "@/lib/useLine";
import { firstRows, OddsCheck } from "./OddsCheck";
import { Reasons } from "./Reasons";
import { RecentGames } from "./RecentGames";
import { TeamBadge } from "./TeamBadge";

/** One player's pick: the chance, why, recent games, and a check of every sportsbook's odds. */
export function PickCard(props: {
  item: UpcomingPlayerStat & { projectionBefore?: number };
  groups: ConfidenceGroup[];
  cushion: number;
  rank?: number;
  showDate?: boolean;
  lineup?: LineupChoice;
  /** Every sportsbook's line and odds, if they were loaded. */
  sites?: SiteOdds[];
  /** Swaps this pick for the next best one. */
  onHide?: () => void;
  /** Marks the player as out, which redoes every pick. */
  onOut?: () => void;
}) {
  const { item } = props;
  const [rows, setRows] = useState(() =>
    firstRows(props.sites, item.line, (site) => [site.overOdds, site.underOdds]),
  );
  const { chancesFor, error } = useLines(
    item,
    rows.map((row) => Number(row.line)),
    props.lineup,
  );
  const group = groupFor(item.confidence, props.groups);
  const before = item.projectionBefore;

  return (
    <li className="flex flex-col rounded-lg border border-line bg-surface px-4 pt-4">
      <div className="flex items-start gap-3">
        <TeamBadge team={item.team.abbreviation} />
        <div className="min-w-0 flex-1">
          <h3 className="leading-tight font-semibold">{item.player.name}</h3>
          <p className="text-sm text-muted">
            {item.isHome ? "vs" : "at"} {item.opponent.shortName},{" "}
            {props.showDate && `${day(item.match.gameDate)}, `}
            {localTime(item.match.startsAt)}
          </p>
        </div>
        {props.rank && (
          <span className="text-sm text-muted tabular-nums">
            <span className="sr-only">Pick </span>#{props.rank}
          </span>
        )}
      </div>

      <div className="mt-4 flex items-end justify-between gap-3">
        <p className="leading-tight">
          <span className="block font-display text-3xl font-semibold">
            {item.pick === "over" ? "Over" : "Under"} {item.line}
          </span>
          <span className="text-muted">{statName(item.stat)}</span>
        </p>
        <p className="font-display text-5xl leading-none font-semibold tabular-nums">
          {percent(item.confidence)}
        </p>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded bg-track" aria-hidden>
        <div className="h-full rounded bg-pick" style={{ width: percent(item.confidence, 1) }} />
      </div>

      <dl className="my-4 grid grid-cols-3 gap-2 text-sm">
        <Fact name="Projected" value={item.projection.toFixed(1)} strong />
        <Fact name="Average" value={item.seasonAverage.toFixed(1)} />
        <Fact name="Usually" value={`${item.likelyRange.low}–${item.likelyRange.high}`} />
      </dl>
      {before !== undefined && before !== item.projection && (
        <p className="-mt-2 mb-4 text-sm">
          <span aria-hidden>{item.projection > before ? "▲" : "▼"} </span>
          Was {before.toFixed(1)} before your changes
        </p>
      )}

      {item.recentGames.length > 0 && (
        <RecentGames games={item.recentGames} line={item.line} pick={item.pick} />
      )}
      <Reasons item={item} />
      {item.isQuestionable && (
        <p className="mt-3 rounded-md bg-raised px-3 py-2 text-sm">
          Questionable: may not play. This assumes they do.
        </p>
      )}
      <p className="mt-3 mb-4 text-sm text-muted">
        {group &&
          `Past picks like this were right ${percent(group.accuracy)} of the time (${plural(group.games, "pick")}).`}
      </p>

      <div className="-mx-4 mt-auto border-t border-line px-4 py-4">
        <h4 className="mb-2 text-sm font-medium">Over or under, and where?</h4>
        <OddsCheck
          label={`${item.player.name} ${statName(item.stat)}`}
          rows={rows}
          onChange={setRows}
          sides={[
            { side: "over", name: "Over" },
            { side: "under", name: "Under" },
          ]}
          chancesFor={(line) => {
            const chances = chancesFor(line);
            return chances && { wins: [chances.over, chances.under], tie: chances.tie };
          }}
          say={(side, line) => `${side === 0 ? "over" : "under"} ${line}`}
          hasLine
          cushion={props.cushion}
          lineup={props.lineup}
          pick={{ matchId: item.match.id, playerId: item.player.id, stat: item.stat }}
        />
        {error && <p className="mt-3 text-sm">{error}</p>}
        {props.onOut && (
          <CardButton onClick={props.onOut}>{item.player.name} is out</CardButton>
        )}
        {props.onHide && (
          <CardButton onClick={props.onHide}>My sportsbook doesn&apos;t have this</CardButton>
        )}
      </div>
    </li>
  );
}

function Fact({ name, value, strong }: { name: string; value: string; strong?: boolean }) {
  return (
    <div className="rounded-md bg-raised px-2.5 py-1.5">
      <dt className="text-xs text-muted">{name}</dt>
      <dd className={`tabular-nums ${strong ? "font-semibold" : ""}`}>{value}</dd>
    </div>
  );
}

export function PickGrid({ children }: { children: React.ReactNode }) {
  return <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{children}</ul>;
}

function CardButton(props: { onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={props.onClick}
      className="mt-2 w-full py-1.5 text-sm text-muted underline hover:text-ink"
    >
      {props.children}
    </button>
  );
}
