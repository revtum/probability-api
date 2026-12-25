import { useState } from "react";
import { percent } from "@/lib/format";
import type { RosterPlayer } from "@/lib/types";
import type { Mark } from "@/lib/useMarks";
import { PlayingChoice } from "./PlayingChoice";
import { TeamBadge } from "./TeamBadge";
import { Search } from "./ui";

// Players who usually play less than this rarely change a game.
const KEY_PLAYER_MINUTES = 15;
const MOST_FOUND = 6;

/** Players in doubt, and a search for anyone else, so late news takes one click. */
export function InjuryNews(props: {
  players: RosterPlayer[];
  marks: Mark[];
  onChoose: (player: RosterPlayer, choice: Mark["choice"]) => void;
}) {
  const [name, setName] = useState("");
  const wanted = name.trim().toLowerCase();
  const markOf = (item: RosterPlayer) =>
    props.marks.find((mark) => mark.playerId === item.player.id && mark.matchId === item.matchId);
  const shown = props.players
    .filter((item) =>
      wanted
        ? item.player.name.toLowerCase().includes(wanted)
        : markOf(item) ||
          (item.status === "questionable" && item.usualMinutes >= KEY_PLAYER_MINUTES),
    )
    .slice(0, wanted ? MOST_FOUND : undefined);

  return (
    <section aria-labelledby="news" className="mb-12">
      <h2 id="news" className="font-display text-3xl font-semibold">
        Injury news
      </h2>
      <p className="mt-1 mb-4 max-w-2xl text-muted">
        The injury report comes out once a day. If you hear something newer, mark the player and
        every pick and win chance updates.
      </p>
      <Search label="Find a player" value={name} onChange={setName} />
      {shown.length === 0 && (
        <p className="mt-4 text-muted">
          {wanted ? "No regular player today has that name." : "No key players are in doubt."}
        </p>
      )}
      <ul className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((item) => {
          const status = markOf(item)?.choice ?? item.status;
          return (
            <li
              key={`${item.matchId}-${item.player.id}`}
              className="flex items-center justify-between gap-3 rounded-lg border border-line bg-surface px-3 py-2"
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <TeamBadge team={item.team.abbreviation} />
                <div className="min-w-0">
                  <span className="block truncate font-medium">{item.player.name}</span>
                  <span className="block text-xs text-muted">
                    {markOf(item)
                      ? "Marked by you"
                      : status === "questionable"
                        ? `In doubt, ${percent(item.missProbability)} chance of missing it`
                        : status === "out"
                          ? "Out on the report"
                          : "Expected to play"}
                  </span>
                </div>
              </div>
              <PlayingChoice
                name={item.player.name}
                status={status}
                onChoose={(choice) => props.onChoose(item, choice)}
              />
            </li>
          );
        })}
      </ul>
    </section>
  );
}
