import { teamColor } from "@/lib/teams";

/** The team's short name on its color. Decorative, because the full name is always nearby. */
export function TeamBadge({ team, large }: { team: string; large?: boolean }) {
  return (
    <span
      aria-hidden
      style={{ background: teamColor(team) }}
      className={`inline-flex shrink-0 items-center justify-center rounded-md font-display font-semibold text-white ring-1 ring-white/15 ${large ? "h-9 w-12 text-xl sm:h-12 sm:w-16 sm:text-2xl" : "h-7 w-10 text-base"}`}
    >
      {team}
    </span>
  );
}
