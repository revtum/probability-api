"use client";

import { useState } from "react";
import { ChanceBar } from "@/components/ChanceBar";
import { Empty, Loading, PageHeading, Problem, Select } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { american, day, percent } from "@/lib/format";
import type { Item, ItemList, Matchup, TeamRef } from "@/lib/types";

export default function MatchupPage() {
  const [homeTeamId, setHome] = useState("");
  const [awayTeamId, setAway] = useState("");
  const [neutralVenue, setNeutral] = useState(false);

  const teams = useApi<ItemList<TeamRef>>(buildUrl("/v2/teams"));
  const isReady = homeTeamId !== "" && awayTeamId !== "" && homeTeamId !== awayTeamId;
  const matchup = useApi<Item<Matchup>>(
    isReady
      ? buildUrl("/v2/predictions/matchup", { homeTeamId, awayTeamId, neutralVenue })
      : null,
  );
  const result = matchup.body?.data;

  // The team chosen on the other side can't be chosen again.
  const options = (other: string) => (
    <>
      <option value="">Choose a team</option>
      {teams.body?.data.map((team) => (
        <option key={team.id} value={team.id} disabled={String(team.id) === other}>
          {team.name}
        </option>
      ))}
    </>
  );

  return (
    <>
      <PageHeading title="Matchup">
        Choose any two teams to see who the model thinks would win if they played now.
      </PageHeading>

      {teams.error && <Problem message={teams.error} onRetry={teams.retry} />}
      <div className="mb-8 flex flex-wrap items-end gap-x-6 gap-y-3">
        <Select label={neutralVenue ? "Team 1" : "Away team"} value={awayTeamId} onChange={setAway}>
          {options(homeTeamId)}
        </Select>
        <Select label={neutralVenue ? "Team 2" : "Home team"} value={homeTeamId} onChange={setHome}>
          {options(awayTeamId)}
        </Select>
        <label className="flex h-[38px] items-center gap-2">
          <input
            type="checkbox"
            checked={neutralVenue}
            onChange={(event) => setNeutral(event.target.checked)}
            className="size-4 accent-pick"
          />
          Neutral court
        </label>
      </div>

      {!isReady && !teams.error && <Empty>Choose two teams to see the prediction.</Empty>}
      {matchup.error && <Problem message={matchup.error} onRetry={matchup.retry} />}
      {matchup.loading && !result && <Loading />}
      {result && <Result matchup={result} />}
    </>
  );
}

function Result({ matchup }: { matchup: Matchup }) {
  const { home, away, prediction, predictionBasis } = matchup;
  const picked = prediction.pick === "home" ? home : away;
  const rows = [
    ["Chance of winning", prediction.awayWinProbability, prediction.homeWinProbability, percent1],
    ["Fair odds", prediction.awayFairAmericanOdds, prediction.homeFairAmericanOdds, american],
    ["Rating (average is 1500)", prediction.awayRating, prediction.homeRating, Math.round],
    ["Past games used", prediction.awayGamesUsed, prediction.homeGamesUsed, String],
  ] as const;

  return (
    <section
      aria-live="polite"
      className="max-w-2xl rounded-lg border border-line bg-surface p-5 sm:p-7"
    >
      <p className="font-display text-7xl leading-none font-semibold">
        {percent(prediction.confidence)}
      </p>
      <p className="mt-2 mb-6 text-lg">
        chance that <strong className="font-semibold">{picked.name}</strong> would win
      </p>
      <ChanceBar
        pick={prediction.pick}
        away={{ name: away.abbreviation, chance: prediction.awayWinProbability }}
        home={{ name: home.abbreviation, chance: prediction.homeWinProbability }}
      />
      <table className="mt-6 w-full tabular-nums">
        <thead>
          <tr className="text-right text-sm">
            <td />
            <th className="pb-2 font-semibold">{away.shortName}</th>
            <th className="pb-2 font-semibold">{home.shortName}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, awayValue, homeValue, format]) => (
            <tr key={name} className="border-t border-line text-right">
              <th className="py-2 text-left font-normal text-muted">{name}</th>
              <td>{format(awayValue)}</td>
              <td>{format(homeValue)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-5 text-sm text-muted">Uses results through {day(predictionBasis.dataThrough)}.</p>
    </section>
  );
}

const percent1 = (value: number) => percent(value, 1);
