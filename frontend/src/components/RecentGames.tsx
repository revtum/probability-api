import { plural } from "@/lib/format";

/** A bar for each recent game, oldest first. Blue bars are on the picked side of the line. */
export function RecentGames(props: { games: number[]; line: number; pick: "over" | "under" }) {
  const { line, pick } = props;
  const games = props.games.toReversed();
  const top = Math.max(...games, line) * 1.05;
  const isHit = (value: number) => (pick === "over" ? value > line : value < line);
  const hits = games.filter(isHit).length;
  return (
    <figure>
      <figcaption className="mb-2 flex justify-between text-sm text-muted">
        <span>Last {plural(games.length, "game")}</span>
        <span>
          {pick} {line} in <span className="font-semibold text-ink">{hits}</span>
        </span>
      </figcaption>
      <p className="sr-only">Oldest to newest: {games.join(", ")}</p>
      <div className="relative flex h-16 items-end gap-1" aria-hidden>
        {games.map((value, index) => (
          <div key={index} className="flex h-full flex-1 flex-col justify-end">
            <div
              className={`rounded-t-sm ${isHit(value) ? "bg-pick" : "bg-track"}`}
              style={{ height: `${Math.max((value / top) * 100, 3)}%` }}
            />
          </div>
        ))}
        <div
          className="absolute inset-x-0 border-t border-dashed border-ink"
          style={{ bottom: `${(line / top) * 100}%` }}
        />
      </div>
      <div className="mt-1 flex gap-1 text-xs text-muted tabular-nums" aria-hidden>
        {games.map((value, index) => (
          <span key={index} className="flex-1 text-center">
            {value}
          </span>
        ))}
      </div>
    </figure>
  );
}
