import { useEffect, useState } from "react";
import { buildUrl, load } from "./api";
import type { Item, StatLine, UpcomingPlayerStat } from "./types";

export const isValidLine = (line: number) =>
  line >= 0.5 && line <= 100 && Number.isInteger(line * 2);

/** Who the user says is out or playing, as lists of player IDs such as "12,57". */
export interface LineupChoice {
  out: string;
  playing: string;
}

export interface LineChances {
  over: number;
  under: number;
  tie: number;
}

/** The model's chances for any lines, because sportsbooks don't all use the same one. The
 * result gives null for a line that isn't valid or is still loading. */
export function useLines(item: UpcomingPlayerStat, lines: number[], lineup?: LineupChoice) {
  // Kept by address, so an old answer is never shown for a newer question.
  const [known, setKnown] = useState<Record<string, LineChances>>({});
  const [error, setError] = useState<string | null>(null);
  const urlFor = (line: number) =>
    buildUrl("/v2/predictions/player-stats/line", {
      stat: item.stat,
      matchId: item.match.id,
      playerId: item.player.id,
      line,
      ...lineup,
    });
  const wanted = [
    ...new Set(lines.filter((line) => isValidLine(line) && line !== item.line).map(urlFor)),
  ].join("\n");

  useEffect(() => {
    setError(null);
    for (const url of wanted.split("\n").filter((url) => url && !known[url])) {
      load<Item<StatLine>>(url)
        .then(({ data }) =>
          setKnown((old) => ({
            ...old,
            [url]: {
              over: data.overProbability,
              under: data.underProbability,
              tie: data.tieProbability,
            },
          })),
        )
        .catch((problem: Error) => setError(problem.message));
    }
    // Only new addresses need loading, not new answers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wanted]);

  const chancesFor = (line: number): LineChances | null =>
    line === item.line
      ? { over: item.overProbability, under: item.underProbability, tie: 0 }
      : (known[urlFor(line)] ?? null);
  return { chancesFor, error };
}
