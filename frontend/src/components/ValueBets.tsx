import { BookBadge } from "@/components/BookBadge";
import { Verdict } from "@/components/Verdict";
import { Empty } from "@/components/ui";
import { american, day, localTime, percent } from "@/lib/format";
import { statName } from "@/lib/stats";
import type { ValueBet } from "@/lib/types";

// A model that disagrees this much with sportsbooks is more often wrong than clever.
const BIG_GAP = 0.12;

/** Bets where a real sportsbook price looks better than the model's chance. */
export function ValueBets({ bets, loadedAt }: { bets: ValueBet[]; loadedAt: string }) {
  const date = new Date(loadedAt);
  return (
    <section aria-labelledby="value" className="mb-12">
      <h2 id="value" className="text-lg font-semibold">
        Best value at real sportsbook odds
      </h2>
      <p className="mt-1 mb-4 max-w-2xl text-sm text-muted">
        The best price found for each bet. Odds were loaded{" "}
        {day(date.toLocaleDateString("en-CA"))} at {localTime(loadedAt)} and change often, so check
        them before betting.
      </p>
      {bets.length === 0 && (
        <Empty>Nothing looks worth betting at these odds. Skipping a day is a fine choice.</Empty>
      )}
      <ul>
        {bets.map((bet) => (
          <li
            key={`${bet.match.id}-${bet.player?.id ?? "winner"}`}
            className="grid gap-x-6 gap-y-2 border-t border-line py-4 sm:grid-cols-[5.5rem_1fr]"
          >
            <p className="font-display text-4xl leading-none font-semibold tabular-nums">
              {american(bet.americanOdds)}
            </p>
            <div className="text-sm text-muted">
              <p className="mb-0.5 text-lg leading-snug text-ink">
                <strong className="font-semibold">{bet.player?.name ?? bet.team.name}</strong>
                {bet.stat ? ` ${bet.pick} ${bet.line} ${statName(bet.stat)}` : " to win"}
              </p>
              <p className="my-1 flex items-center gap-2">
                <BookBadge name={bet.bookmaker} />
                {bet.bookmaker} · {bet.team.shortName} {bet.isHome ? "vs" : "at"}{" "}
                {bet.opponent.shortName}, {localTime(bet.match.startsAt)}
              </p>
              <p>
                Model says {percent(bet.chance)}
                {bet.marketChance !== null && `, sportsbooks say ${percent(bet.marketChance)}`}
              </p>
              <p className="text-ink">
                <Verdict verdict={bet.verdict} value={bet.valuePer100} />
              </p>
              {bet.marketChance !== null && bet.chance - bet.marketChance > BIG_GAP && (
                <p className="text-ink">
                  Big disagreement: check the latest news. Sportsbooks may know something the model
                  doesn&apos;t.
                </p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
