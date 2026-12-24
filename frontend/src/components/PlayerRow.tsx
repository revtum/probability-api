"use client";

import { useState } from "react";
import { buildUrl, useApi } from "@/lib/api";
import { day, groupFor, localTime, percent, plural } from "@/lib/format";
import { STATS, statName } from "@/lib/stats";
import type { ConfidenceGroup, Item, StatLine, UpcomingPlayerStat } from "@/lib/types";

const isValidLine = (line: number) => line >= 0.5 && line <= 100 && Number.isInteger(line * 2);

/** One stat for one player in one game, with a box for trying another line. */
export function PlayerRow(props: { item: UpcomingPlayerStat; groups: ConfidenceGroup[] }) {
  const { item } = props;
  const [text, setText] = useState(String(item.line));
  const line = Number(text);
  const isValid = isValidLine(line);
  const isOwnLine = line === item.line;
  const custom = useApi<Item<StatLine>>(
    isValid && !isOwnLine
      ? buildUrl("/v2/predictions/player-stats/line", {
          stat: item.stat,
          matchId: item.match.id,
          playerId: item.player.id,
          line,
        })
      : null,
  );
  // Never show the chances of an older line next to a newer one.
  const checked = custom.body?.data.line === line ? custom.body.data : null;
  const chances = !isValid ? null : isOwnLine ? { ...item, tieProbability: 0 } : checked;
  const confidence = chances ? Math.max(chances.overProbability, chances.underProbability) : null;
  // Past picks all used the player's average as the line, so they say little about others.
  const group = isOwnLine ? groupFor(item.confidence, props.groups) : undefined;

  return (
    <li className="grid gap-x-6 gap-y-3 border-t border-line py-4 sm:grid-cols-[5.5rem_1fr_15rem] sm:items-center">
      <p className="font-display text-5xl leading-none font-semibold tabular-nums">
        {confidence === null ? "–" : percent(confidence)}
      </p>
      <div>
        <p className="text-lg leading-snug">
          <strong className="font-semibold">{item.player.name}</strong>
          {chances && ` ${chances.pick} ${line} ${statName(item.stat)}`}
        </p>
        <p className="mt-0.5 text-sm text-muted">
          {item.team.shortName} {item.isHome ? "vs" : "at"} {item.opponent.shortName} ·{" "}
          {day(item.match.gameDate)}, {localTime(item.match.startsAt)}
        </p>
        <p className="mt-0.5 text-sm">
          Projected {item.projection.toFixed(1)}
          <span className="text-muted">
            , usually {item.likelyRange.low} to {item.likelyRange.high} · Averages{" "}
            {item.seasonAverage.toFixed(1)} in {plural(item.seasonGames, "game")}
          </span>
        </p>
        <p className="mt-0.5 text-sm text-muted">
          Last {item.recentGames.length}, newest first: {item.recentGames.join(", ")}
        </p>
        {group && (
          <p className="mt-0.5 text-sm text-muted">
            Past picks like this were right {percent(group.accuracy)} of the time (
            {plural(group.games, "pick")})
          </p>
        )}
        {item.isQuestionable && (
          <p className="mt-0.5 text-sm">Questionable: may not play. This assumes they do.</p>
        )}
      </div>
      <div>
        <label className="flex items-center justify-between gap-3 text-sm text-muted">
          Line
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
            className="h-[38px] w-24 rounded-md border border-line bg-surface px-3 text-right text-ink tabular-nums"
          />
        </label>
        <div aria-live="polite" className="mt-2 text-sm">
          {!isValid && <p>Use a line from 0.5 to 100, such as 24.5.</p>}
          {isValid && custom.error && <p>{custom.error}</p>}
          {chances && (
            <>
              <p className="flex justify-between tabular-nums">
                <Chance name="Over" value={chances.overProbability} strong={chances.pick === "over"} />
                <Chance
                  name="Under"
                  value={chances.underProbability}
                  strong={chances.pick === "under"}
                />
              </p>
              {chances.tieProbability > 0 && (
                <p className="mt-1 text-muted">
                  Exactly {line}: {percent(chances.tieProbability, 1)}
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </li>
  );
}

function Chance({ name, value, strong }: { name: string; value: number; strong: boolean }) {
  return (
    <span className={strong ? "font-semibold" : "text-muted"}>
      {name} {percent(value, 1)}
    </span>
  );
}
