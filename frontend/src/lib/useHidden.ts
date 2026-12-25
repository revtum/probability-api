import { easternDate } from "./format";
import type { Stat } from "./types";
import { useStored } from "./useStored";

/** A bet your sportsbook doesn't offer. */
export interface HiddenBet {
  playerId: number;
  stat: Stat;
  gameDate: string;
}

/** Bets you hid, remembered until the day after their game. */
export function useHidden() {
  const [stored, save] = useStored<HiddenBet[]>("hidden", []);
  const hidden = stored.filter((bet) => bet.gameDate >= easternDate(0));
  return {
    hidden,
    hide: (bet: HiddenBet) => save([...hidden, bet]),
    showAgain: (gameDate: string) => save(hidden.filter((bet) => bet.gameDate !== gameDate)),
  };
}
