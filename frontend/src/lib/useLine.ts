import { useState } from "react";
import { buildUrl, useApi } from "./api";
import type { Item, StatLine, UpcomingPlayerStat } from "./types";

const isValidLine = (line: number) => line >= 0.5 && line <= 100 && Number.isInteger(line * 2);

/** Who the user says is out or playing, as lists of player IDs such as "12,57". */
export interface LineupChoice {
  out: string;
  playing: string;
}

/** A player's line that can be typed over, with the chances for whatever it is now. */
export function useLine(item: UpcomingPlayerStat, lineup?: LineupChoice) {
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
          ...lineup,
        })
      : null,
  );
  // Never show the chances of an older line next to a newer one.
  const checked = custom.body?.data.line === line ? custom.body.data : null;
  const chances = !isValid ? null : isOwnLine ? { ...item, tieProbability: 0 } : checked;
  return { text, setText, line, isValid, isOwnLine, chances, error: custom.error };
}
