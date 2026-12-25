"use client";

import { day, groupFor, localTime, percent, plural } from "@/lib/format";
import { STATS, statName } from "@/lib/stats";
import type { ConfidenceGroup, UpcomingPlayerStat } from "@/lib/types";
import { type LineupChoice, useLine } from "@/lib/useLine";
import { CardDetails, OddsCheck, SMALL_INPUT } from "./OddsCheck";
import { Reasons } from "./Reasons";
import { RecentGames } from "./RecentGames";
import { TeamBadge } from "./TeamBadge";

/** One player's pick: the chance, why, recent games, and a check for a sportsbook's line. */
export function PickCard(props: {
  item: UpcomingPlayerStat & { projectionBefore?: number };
  groups: ConfidenceGroup[];
  cushion: number;
  rank?: number;
  showDate?: boolean;
  lineup?: LineupChoice;
}) {
  const { item } = props;
  const { text, setText, line, isValid, isOwnLine, chances, error } = useLine(item, props.lineup);
  const win = chances && Math.max(chances.overProbability, chances.underProbability);
  // Past picks all used the player's average as the line, so they say little about others.
  const group = isOwnLine ? groupFor(item.confidence, props.groups) : undefined;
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
            {chances ? `${chances.pick === "over" ? "Over" : "Under"} ${line}` : "–"}
          </span>
          <span className="text-muted">{statName(item.stat)}</span>
        </p>
        <p className="font-display text-5xl leading-none font-semibold tabular-nums">
          {win === null ? "–" : percent(win)}
        </p>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded bg-track" aria-hidden>
        <div className="h-full rounded bg-pick" style={{ width: percent(win ?? 0, 1) }} />
      </div>

      <dl className="my-4 grid grid-cols-3 gap-2 text-sm">
        <Number name="Projected" value={item.projection.toFixed(1)} strong />
        <Number name="Average" value={item.seasonAverage.toFixed(1)} />
        <Number name="Usually" value={`${item.likelyRange.low}–${item.likelyRange.high}`} />
      </dl>
      {before !== undefined && before !== item.projection && (
        <p className="-mt-2 mb-4 text-sm">
          <span aria-hidden>{item.projection > before ? "▲" : "▼"} </span>
          Was {before.toFixed(1)} before your changes
        </p>
      )}

      {item.recentGames.length > 0 && chances && (
        <RecentGames games={item.recentGames} line={line} pick={chances.pick} />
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
        {!isOwnLine && "Your line."}
      </p>

      <CardDetails title="Check a line or save">
        <label className="mb-2 flex items-center justify-between gap-3">
          Sportsbook&apos;s line
          <input
            type="number"
            inputMode="decimal"
            min={0.5}
            max={100}
            step={0.5}
            value={text}
            onChange={(event) => setText(event.target.value)}
            aria-label={`${STATS[item.stat]} line for ${item.player.name}`}
            aria-invalid={!isValid}
            className={SMALL_INPUT}
          />
        </label>
        {!isValid && <p>Use a line from 0.5 to 100, such as 24.5.</p>}
        {isValid && error && <p>{error}</p>}
        {chances && win !== null && (
          <>
            <OddsCheck
              label={`Odds for ${item.player.name} ${statName(item.stat)}`}
              win={win}
              tie={chances.tieProbability}
              cushion={props.cushion}
              lineup={props.lineup}
              pick={{
                matchId: item.match.id,
                side: chances.pick,
                playerId: item.player.id,
                stat: item.stat,
                line,
              }}
            />
            <p className="mt-2 tabular-nums">
              Over {percent(chances.overProbability, 1)}, under{" "}
              {percent(chances.underProbability, 1)}
              {chances.tieProbability > 0 && `, exactly ${line} ${percent(chances.tieProbability, 1)}`}
            </p>
          </>
        )}
      </CardDetails>
    </li>
  );
}

function Number({ name, value, strong }: { name: string; value: string; strong?: boolean }) {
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
