/** Short names and colors, so each sportsbook is easy to spot. These aren't the real logos. */
const BOOKS: Record<string, [string, string, string]> = {
  FanDuel: ["FD", "#1268d3", "#ffffff"],
  DraftKings: ["DK", "#2f7a1f", "#ffffff"],
  BetMGM: ["MGM", "#b19661", "#111111"],
  Caesars: ["CZR", "#0a3d3a", "#ffffff"],
  Fanatics: ["FAN", "#c8102e", "#ffffff"],
  bet365: ["365", "#02704f", "#ffe418"],
  BetRivers: ["BR", "#11366f", "#ffffff"],
  "theScore Bet": ["TSB", "#1f4fd8", "#ffffff"],
};

/** The sportsbooks you can choose when typing in odds. */
export const BOOK_NAMES = Object.keys(BOOKS);

export function BookBadge({ name }: { name: string }) {
  const [short, background, color] = BOOKS[name] ?? [
    name.slice(0, 3).toUpperCase(),
    "#3b4149",
    "#ffffff",
  ];
  return (
    <span
      aria-hidden
      title={name}
      style={{ background, color }}
      className="inline-flex h-7 w-10 shrink-0 items-center justify-center rounded text-xs font-bold"
    >
      {short}
    </span>
  );
}
