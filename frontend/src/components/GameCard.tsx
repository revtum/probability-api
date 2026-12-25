import Link from "next/link";
import { useState } from "react";
import { groupFor, localTime, percent, plural } from "@/lib/format";
import type { ConfidenceGroup, PlayerAbsence, PredictedMatch, SiteOdds } from "@/lib/types";
import type { LineupChoice } from "@/lib/useLine";
import { ChanceBar } from "./ChanceBar";
import { CardDetails, firstRows, OddsCheck } from "./OddsCheck";
import { TeamBadge } from "./TeamBadge";

/** One game: who is likely to win, who is missing, and a link to its player picks. */
export function GameCard(props: {
  match: PredictedMatch;
  groups: ConfidenceGroup[];
  cushion: number;
  lineup?: LineupChoice;
  /** Every sportsbook's odds, if they were loaded. */
  sites?: SiteOdds[];
}) {
  const { home, away, prediction, startsAt, id, absences } = props.match;
  const [rows, setRows] = useState(() =>
    firstRows(props.sites, null, (site) => [site.awayOdds, site.homeOdds]),
  );
  const isHomePick = prediction.pick === "home";
  const picked = isHomePick ? home : away;
  const group = groupFor(prediction.confidence, props.groups);

  return (
    <li className="flex flex-col rounded-lg border border-line bg-surface px-4 pt-4">
      <div className="flex items-center justify-between gap-3">
        <h3 className="flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold">
          <TeamBadge team={away.abbreviation} />
          {away.shortName}
          <span className="font-normal text-muted">at</span>
          <TeamBadge team={home.abbreviation} />
          {home.shortName}
        </h3>
        <span className="shrink-0 text-sm text-muted">{localTime(startsAt)}</span>
      </div>
      <p className="mt-4 mb-2">
        <span className="font-display text-3xl font-semibold">{picked.shortName}</span>{" "}
        <span className="text-muted">to win</span>
      </p>
      <ChanceBar
        pick={prediction.pick}
        away={{ name: away.abbreviation, chance: prediction.awayWinProbability }}
        home={{ name: home.abbreviation, chance: prediction.homeWinProbability }}
      />
      <div className="mt-3 mb-4 text-sm">
        <Absences team={away.shortName} players={absences.away} />
        <Absences team={home.shortName} players={absences.home} />
        <p className="text-muted">
          {group
            ? `Past picks like this were right ${percent(group.accuracy)} of the time (${plural(group.games, "game")}).`
            : "No past picks were this confident."}
        </p>
        <Link
          href={`/game/?id=${id}`}
          className="mt-3 inline-block rounded-md bg-raised px-3 py-2 font-medium hover:bg-track"
        >
          Player picks and who&apos;s out
        </Link>
      </div>
      <CardDetails title="Who to take, and where">
        <OddsCheck
          label={`${away.shortName} at ${home.shortName}`}
          rows={rows}
          onChange={setRows}
          sides={[
            { side: "away", name: away.shortName },
            { side: "home", name: home.shortName },
          ]}
          chancesFor={() => ({
            wins: [prediction.awayWinProbability, prediction.homeWinProbability],
            tie: 0,
          })}
          say={(side) => `the ${(side === 0 ? away : home).shortName}`}
          hasLine={false}
          cushion={props.cushion}
          pick={{ matchId: id }}
          lineup={props.lineup}
        />
      </CardDetails>
    </li>
  );
}

// Players who usually play less than this rarely change a game.
const KEY_PLAYER_MINUTES = 15;

function Absences({ team, players }: { team: string; players: PlayerAbsence[] }) {
  const names = (status: PlayerAbsence["status"]) =>
    players
      .filter((player) => player.status === status && player.usualMinutes >= KEY_PLAYER_MINUTES)
      .map((player) => player.playerName)
      .join(", ");
  const out = names("out");
  const questionable = names("questionable");
  if (!out && !questionable) return null;
  return (
    <p className="mb-1">
      <span className="text-muted">{team}: </span>
      {out && `${out} out`}
      {out && questionable && "; "}
      {questionable && `${questionable} questionable`}
    </p>
  );
}
