"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChanceBar } from "@/components/ChanceBar";
import { PickCard, PickGrid } from "@/components/PickCard";
import { TeamBadge } from "@/components/TeamBadge";
import { Choices, Empty, Loading, Problem, Search, Select } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { day, localTime, percent } from "@/lib/format";
import { STATS } from "@/lib/stats";
import type { GameLineup, Item, LineupPlayer, StatsPerformance, TeamRef } from "@/lib/types";

type Choice = "out" | "playing";
const CUSHION = 0.05;
const FIRST_SHOWN = 12;

export default function GamePage() {
  // The address is only known in the browser, because pages are built ahead of time.
  const [id, setId] = useState<string | null>(null);
  useEffect(() => setId(new URLSearchParams(window.location.search).get("id") ?? ""), []);
  const [choices, setChoices] = useState<Record<number, Choice>>({});

  const ids = (wanted: Choice) =>
    Object.entries(choices)
      .filter(([, choice]) => choice === wanted)
      .map(([player]) => player)
      .join(",");
  const lineup = { out: ids("out"), playing: ids("playing") };
  const game = useApi<Item<GameLineup>>(
    id ? buildUrl("/v2/predictions/player-stats/lineup", { matchId: id, ...lineup }) : null,
  );
  const stats = useApi<Item<StatsPerformance>>(
    buildUrl("/v2/predictions/player-stats/performance"),
  );

  if (id === "") return <Empty>Choose a game from the front page first.</Empty>;
  if (game.error) return <Problem message={game.error} onRetry={game.retry} />;
  const body = game.body?.data;
  if (!body) return <Loading cards={6} />;
  const { home, away, prediction, gameDate, startsAt } = body.match;
  const winBefore = body.homeWinProbabilityBefore;

  const choose = (player: LineupPlayer, choice: Choice) =>
    setChoices((old) => {
      const { [player.player.id]: previous, ...rest } = old;
      // Pressing the same button again goes back to the injury report.
      return previous === choice ? rest : { ...rest, [player.player.id]: choice };
    });

  return (
    <>
      <Link href="/" className="text-sm text-muted hover:text-ink">
        ← All games
      </Link>
      <h1 className="mt-3 flex flex-wrap items-center gap-x-2.5 gap-y-2 font-display text-3xl sm:gap-x-4 font-semibold sm:text-5xl">
        <TeamBadge team={away.abbreviation} large />
        {away.shortName} <span className="text-muted">at</span>
        <TeamBadge team={home.abbreviation} large />
        {home.shortName}
      </h1>
      <p className="mt-2 mb-6 text-muted">
        {day(gameDate, "long")}, {localTime(startsAt)}
      </p>
      <div className="mb-12 max-w-xl">
        <ChanceBar
          pick={prediction.pick}
          away={{ name: away.shortName, chance: prediction.awayWinProbability }}
          home={{ name: home.shortName, chance: prediction.homeWinProbability }}
        />
        <p className="mt-2 text-sm text-muted">
          {winBefore !== prediction.homeWinProbability
            ? `${home.shortName} had a ${percent(winBefore, 1)} chance before your changes.`
            : "Chance to win, using the injury report. Mark players below to update it."}
        </p>
      </div>

      <section aria-labelledby="lineups" className="mb-12">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 id="lineups" className="font-display text-3xl font-semibold">
            Who&apos;s playing?
          </h2>
          {Object.keys(choices).length > 0 && (
            <button
              type="button"
              onClick={() => setChoices({})}
              className="rounded-md border border-line bg-surface px-3 py-2 text-sm font-medium"
            >
              Reset to injury report
            </button>
          )}
        </div>
        <p className="mt-1 mb-5 max-w-2xl text-muted">
          This is the biggest thing you can do to improve the picks. It updates the win chance and
          every player. Lineups are usually confirmed
          about 30 minutes before a game.
        </p>
        <div className="grid gap-4 md:grid-cols-2">
          {[away, home].map((team) => (
            <Roster
              key={team.id}
              team={team}
              players={body.roster.filter((player) => player.team.id === team.id)}
              onChoose={choose}
            />
          ))}
        </div>
      </section>

      <Picks body={body} lineup={lineup} stats={stats.body?.data} isUpdating={game.loading} />
    </>
  );
}

function Roster(props: {
  team: TeamRef;
  players: LineupPlayer[];
  onChoose: (player: LineupPlayer, choice: Choice) => void;
}) {
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <h3 className="mb-2 flex items-center gap-2 font-semibold">
        <TeamBadge team={props.team.abbreviation} />
        {props.team.shortName}
      </h3>
      {props.players.length === 0 && <p className="text-muted">Not enough games yet.</p>}
      <ul>
        {props.players.map((item) => (
          <li
            key={item.player.id}
            className="flex items-center justify-between gap-3 border-t border-line py-2"
          >
            <div className={item.status === "out" ? "text-muted line-through" : ""}>
              {item.player.name}
              <span className="block text-xs text-muted">
                {Math.round(item.usualMinutes)} minutes a game
                {item.status === "questionable" &&
                  `, ${percent(item.missProbability)} chance of missing it`}
              </span>
            </div>
            <div
              role="group"
              aria-label={item.player.name}
              className="flex shrink-0 rounded-md border border-line p-0.5 text-sm"
            >
              {(["playing", "out"] as const).map((choice) => (
                <button
                  key={choice}
                  type="button"
                  aria-pressed={item.status === choice}
                  onClick={() => props.onChoose(item, choice)}
                  className={`rounded px-2.5 py-1 font-medium text-muted hover:text-ink ${choice === "out" ? "aria-pressed:bg-bad aria-pressed:text-page" : "aria-pressed:bg-raised aria-pressed:text-ink"}`}
                >
                  {choice === "out" ? "Out" : "In"}
                </button>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Picks(props: {
  body: GameLineup;
  lineup: { out: string; playing: string };
  stats?: StatsPerformance;
  isUpdating: boolean;
}) {
  const [show, setShow] = useState<"strong" | "all">("strong");
  const [stat, setStat] = useState("");
  const [name, setName] = useState("");
  const [count, setCount] = useState(FIRST_SHOWN);
  const found = props.body.picks.filter(
    (item) =>
      (show === "all" || item.isStrong) &&
      (stat === "" || item.stat === stat) &&
      item.player.name.toLowerCase().includes(name.trim().toLowerCase()),
  );
  return (
    <section aria-labelledby="picks" className={props.isUpdating ? "opacity-60" : ""}>
      <h2 id="picks" className="font-display text-3xl font-semibold">
        Player picks
      </h2>
      <p className="mt-1 max-w-2xl text-muted">
        Picks that say the most beyond a player&apos;s average come first.
      </p>
      <div className="mt-4 mb-5 flex flex-wrap items-end gap-x-6 gap-y-3">
        <Choices
          label="Show"
          value={show}
          onChange={setShow}
          options={[
            { value: "strong", label: "Strong picks" },
            { value: "all", label: "Everything" },
          ]}
        />
        <Select label="Stat" value={stat} onChange={setStat}>
          <option value="">All stats</option>
          {Object.entries(STATS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
        <Search label="Player name" value={name} onChange={setName} />
      </div>
      {found.length === 0 && (
        <Empty>No picks match. Choose &quot;Everything&quot; to see weaker ones.</Empty>
      )}
      <PickGrid>
        {found.slice(0, count).map((item) => (
          <PickCard
            key={`${item.player.id}-${item.stat}`}
            item={item}
            lineup={props.lineup}
            cushion={CUSHION}
            groups={props.stats?.stats.find((past) => past.stat === item.stat)?.byConfidence ?? []}
          />
        ))}
      </PickGrid>
      {found.length > count && (
        <button
          type="button"
          onClick={() => setCount(count + FIRST_SHOWN)}
          className="mt-5 rounded-md border border-line bg-surface px-4 py-2 font-medium"
        >
          Show more ({found.length - count} left)
        </button>
      )}
    </section>
  );
}
