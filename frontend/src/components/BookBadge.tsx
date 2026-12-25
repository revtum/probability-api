"use client";

import { useState } from "react";

/** A badge's text and colors, then the logo's file name. The logos belong to the sportsbooks
 * and aren't in Git, so a fresh copy of the project shows the badges. */
const BOOKS: Record<string, [string, string, string, string]> = {
  FanDuel: ["FD", "#1268d3", "#ffffff", "fanduel"],
  DraftKings: ["DK", "#2f7a1f", "#ffffff", "draftkings"],
  BetMGM: ["MGM", "#b19661", "#111111", "betmgm"],
  Caesars: ["CZR", "#0a3d3a", "#ffffff", "caesars"],
  Fanatics: ["FAN", "#c8102e", "#ffffff", "fanatics"],
  bet365: ["365", "#02704f", "#ffe418", "bet365"],
  BetRivers: ["BR", "#11366f", "#ffffff", "betrivers"],
  "theScore Bet": ["TSB", "#1f4fd8", "#ffffff", "thescore"],
};

/** The sportsbooks you can choose when typing in odds. */
export const BOOK_NAMES = Object.keys(BOOKS);

/** The sportsbook's logo, or its badge if the logo isn't on this computer. */
export function BookBadge({ name }: { name: string }) {
  const [missing, setMissing] = useState<string | null>(null);
  const known = BOOKS[name];
  if (known && missing !== name) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={`/sportsbooks/${known[3]}.png`}
        alt=""
        title={name}
        width={36}
        height={36}
        onError={() => setMissing(name)}
        className="inline-block size-9 shrink-0 rounded-lg"
      />
    );
  }
  const [short, background, color] = known ?? [name.slice(0, 3).toUpperCase(), "#3b4149", "#ffffff"];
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
