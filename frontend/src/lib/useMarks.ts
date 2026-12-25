import { easternDate } from "./format";
import type { LineupChoice } from "./useLine";
import { useStored } from "./useStored";

/** A player you marked as out or playing, for one game. */
export interface Mark {
  playerId: number;
  name: string;
  matchId: number;
  gameDate: string;
  choice: "out" | "playing";
}

/** The players you marked, remembered until the day after their game. */
export function useMarks() {
  const [stored, save] = useStored<Mark[]>("marks", []);
  const marks = stored.filter((mark) => mark.gameDate >= easternDate(0));
  const isSame = (a: Mark, b: Mark) => a.playerId === b.playerId && a.matchId === b.matchId;

  return {
    marks,
    /** Marking the same thing twice removes it, which goes back to the injury report. */
    toggle(mark: Mark) {
      const others = marks.filter((old) => !isSame(old, mark));
      const old = marks.find((item) => isSame(item, mark));
      save(old?.choice === mark.choice ? others : [...others, mark]);
    },
    clear(unwanted: Mark[]) {
      save(marks.filter((mark) => !unwanted.includes(mark)));
    },
  };
}

/** Marks as the lists of player IDs that the API takes. */
export function lineupOf(marks: Mark[]): LineupChoice {
  const ids = (choice: Mark["choice"]) =>
    marks
      .filter((mark) => mark.choice === choice)
      .map((mark) => mark.playerId)
      .join(",");
  return { out: ids("out"), playing: ids("playing") };
}
