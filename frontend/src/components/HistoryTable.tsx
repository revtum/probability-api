import { day, percent } from "@/lib/format";
import type { CheckedMatch } from "@/lib/types";

/** Past predictions next to the real results. */
export function HistoryTable({ matches }: { matches: CheckedMatch[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[34rem] text-left tabular-nums">
        <thead>
          <tr className="text-sm text-muted">
            <th className="py-2 pr-4 font-normal">Outcome</th>
            <th className="py-2 pr-4 font-normal">Date</th>
            <th className="py-2 pr-4 font-normal">Model picked</th>
            <th className="py-2 font-normal">Final score</th>
          </tr>
        </thead>
        <tbody>
          {matches.map((match) => {
            const { home, away, prediction, winner } = match;
            const picked = prediction.pick === "home" ? home : away;
            return (
              <tr key={match.id} className="border-t border-line">
                <td className="py-2.5 pr-4">
                  <Outcome correct={prediction.wasCorrect} />
                </td>
                <td className="py-2.5 pr-4 whitespace-nowrap text-muted">{day(match.gameDate)}</td>
                <td className="py-2.5 pr-4">
                  {picked.shortName}{" "}
                  <span className="text-muted">{percent(prediction.confidence)}</span>
                </td>
                <td className="py-2.5">
                  <span className={winner === "away" ? "font-semibold" : ""}>
                    {away.shortName} {away.score}
                  </span>
                  <span className="text-muted"> at </span>
                  <span className={winner === "home" ? "font-semibold" : ""}>
                    {home.shortName} {home.score}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function Outcome({ correct }: { correct: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 font-medium">
      <svg viewBox="0 0 16 16" className={`size-4 ${correct ? "text-good" : "text-bad"}`} aria-hidden>
        <path
          d={correct ? "M3 8.5 6.5 12 13 4.5" : "M4 4l8 8M12 4l-8 8"}
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {correct ? "Right" : "Wrong"}
    </span>
  );
}
