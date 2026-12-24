import { american, day, groupFor, localTime, percent, plural } from "@/lib/format";
import type { ConfidenceGroup, PlayerAbsence, PredictedMatch } from "@/lib/types";
import { ChanceBar } from "./ChanceBar";

/** One upcoming game, with how often similar picks were right before. */
export function PickRow(props: {
  match: PredictedMatch;
  groups: ConfidenceGroup[];
  showDate: boolean;
}) {
  const { home, away, prediction, gameDate, startsAt } = props.match;
  const isHomePick = prediction.pick === "home";
  const [picked, other] = isHomePick ? [home, away] : [away, home];
  const odds = isHomePick ? prediction.homeFairAmericanOdds : prediction.awayFairAmericanOdds;
  const group = groupFor(prediction.confidence, props.groups);

  return (
    <li className="grid gap-x-6 gap-y-3 border-t border-line py-4 sm:grid-cols-[5.5rem_1fr_15rem] sm:items-center">
      <p className="font-display text-5xl leading-none font-semibold tabular-nums">
        {percent(prediction.confidence)}
      </p>
      <div>
        <p className="text-lg leading-snug">
          <strong className="font-semibold">{picked.name}</strong> to beat {other.name}
        </p>
        <p className="mt-0.5 text-sm text-muted">
          {props.showDate && `${day(gameDate)}, `}
          {localTime(startsAt)} · {isHomePick ? "Home" : "Away"} · Fair odds {american(odds)}
        </p>
        <p className="mt-0.5 text-sm text-muted">
          {group
            ? `Past picks like this were right ${percent(group.accuracy)} of the time (${plural(group.games, "game")})`
            : "No past picks were this confident"}
        </p>
        <Absences team={away.shortName} players={props.match.absences.away} />
        <Absences team={home.shortName} players={props.match.absences.home} />
      </div>
      <ChanceBar
        pick={prediction.pick}
        away={{ name: away.abbreviation, chance: prediction.awayWinProbability }}
        home={{ name: home.abbreviation, chance: prediction.homeWinProbability }}
      />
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
    <p className="mt-0.5 text-sm">
      <span className="text-muted">{team}: </span>
      {out && `${out} out`}
      {out && questionable && "; "}
      {questionable && `${questionable} questionable`}
    </p>
  );
}
