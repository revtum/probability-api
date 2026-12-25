import type { ConfidenceGroup } from "./types";

export const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`;

/** American odds always show their sign: +150 or -180. */
export const american = (odds: number) => (odds > 0 ? `+${odds}` : `${odds}`);

export const plural = (count: number, word: string) =>
  `${count.toLocaleString("en-US")} ${word}${count === 1 ? "" : "s"}`;

/** Format "2026-12-25". It's read as UTC so the day never shifts with the time zone. */
export function day(date: string, style: "long" | "short" = "short"): string {
  return new Intl.DateTimeFormat("en-US", {
    weekday: style === "long" ? "long" : "short",
    month: style === "long" ? "long" : "short",
    day: "numeric",
    year: style === "long" ? undefined : "numeric",
    timeZone: "UTC",
  }).format(new Date(`${date}T00:00:00Z`));
}

/** ["Fri", "25"] for "2026-12-25". */
export function shortDay(date: string): [string, string] {
  const time = new Date(`${date}T00:00:00Z`);
  const weekday = new Intl.DateTimeFormat("en-US", { weekday: "short", timeZone: "UTC" });
  return [weekday.format(time), String(time.getUTCDate())];
}

/** The start time where the viewer is, such as "7:30 PM". */
export function localTime(startsAt: string | null): string {
  if (startsAt === null) return "Time not set";
  return new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit" }).format(
    new Date(startsAt),
  );
}

/** How long ago something happened, such as "3 hours ago". */
export function timeAgo(time: string, now = new Date()): string {
  const hours = Math.max(0, (now.getTime() - new Date(time).getTime()) / 3_600_000);
  if (hours < 1) return "less than an hour ago";
  return hours < 48
    ? `${plural(Math.floor(hours), "hour")} ago`
    : `${plural(Math.floor(hours / 24), "day")} ago`;
}

/** Today in New York plus some days, as "2026-12-25". NBA dates follow New York. */
export function easternDate(daysAhead: number, now = new Date()): string {
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(now);
  const date = new Date(`${today}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + daysAhead);
  return date.toISOString().slice(0, 10);
}

/** Past picks with about this much confidence. The last group includes 100%. */
export function groupFor(
  confidence: number,
  groups: ConfidenceGroup[],
): ConfidenceGroup | undefined {
  return groups.find(
    (group) =>
      confidence >= group.confidenceFrom &&
      (confidence < group.confidenceTo || group.confidenceTo === 1),
  );
}
