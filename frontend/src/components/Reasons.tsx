import { percent } from "@/lib/format";
import type { Reason, UpcomingPlayerStat } from "@/lib/types";

const MOST_SHOWN = 3;

/** Why the projection isn't just the player's average, biggest reason first. */
export function Reasons({ item }: { item: UpcomingPlayerStat }) {
  if (item.reasons.length === 0) return null;
  return (
    <div className="mt-4 text-sm">
      <h4 className="mb-1 text-muted">
        Why {item.projection.toFixed(1)} and not {item.seasonAverage.toFixed(1)}
      </h4>
      <ul>
        {item.reasons.slice(0, MOST_SHOWN).map((reason) => (
          <li key={reason.factor} className="flex justify-between gap-3">
            <span>{describe(reason, item)}</span>
            <span className="shrink-0 tabular-nums">
              {reason.effect > 0 ? "+" : "−"}
              {percent(Math.abs(reason.effect))}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function describe({ factor, effect }: Reason, item: UpcomingPlayerStat): string {
  switch (factor) {
    case "form":
      return `Recent form and role${minutes(item)}`;
    case "teammates":
      return effect > 0 ? "More teammates out than usual" : "More teammates back than usual";
    case "opponent":
      return `Playing the ${item.opponent.shortName}`;
    case "home":
      return item.isHome ? "At home" : "Away from home";
    case "rest":
      return "Rest and schedule";
  }
}

/** Playing time matters most, so mention it when it has changed. */
function minutes({ recentMinutes, seasonMinutes }: UpcomingPlayerStat): string {
  if (recentMinutes === null || seasonMinutes === null) return "";
  if (Math.abs(recentMinutes - seasonMinutes) < 2) return "";
  return ` (${Math.round(recentMinutes)} minutes lately, usually ${Math.round(seasonMinutes)})`;
}
