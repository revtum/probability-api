"use client";

import { type ReactNode, useState } from "react";
import { betValue, lowestOdds, money, parseOdds } from "@/lib/bets";
import { american, localTime, percent } from "@/lib/format";
import { STATS, statName } from "@/lib/stats";
import type { BestPlayerBet, PredictedMatch } from "@/lib/types";
import { useLine } from "@/lib/useLine";

const INPUT =
  "h-[38px] w-24 rounded-md border border-line bg-surface px-3 text-right text-ink tabular-nums";

export function WinnerRow({ match, cushion }: { match: PredictedMatch; cushion: number }) {
  const { home, away, prediction } = match;
  const isHome = prediction.pick === "home";
  const [picked, other] = isHome ? [home, away] : [away, home];
  return (
    <Row
      chance={prediction.confidence}
      title={
        <>
          <strong className="font-semibold">{picked.name}</strong> to win
        </>
      }
    >
      <p>
        {isHome ? "Home vs" : "Away at"} {other.shortName}, {localTime(match.startsAt)}
      </p>
      <OddsCheck
        label={`Odds for ${picked.name}`}
        win={prediction.confidence}
        tie={0}
        cushion={cushion}
      />
    </Row>
  );
}

export function PlayerBetRow({ bet, cushion }: { bet: BestPlayerBet; cushion: number }) {
  const { text, setText, line, isValid, isOwnLine, chances, error } = useLine(bet);
  const win = chances && Math.max(chances.overProbability, chances.underProbability);
  return (
    <Row
      chance={win}
      title={
        <>
          <strong className="font-semibold">{bet.player.name}</strong>
          {chances && ` ${chances.pick} ${line} ${statName(bet.stat)}`}
        </>
      }
    >
      <p>
        {bet.team.shortName} {bet.isHome ? "vs" : "at"} {bet.opponent.shortName},{" "}
        {localTime(bet.match.startsAt)}
      </p>
      <p>
        <span className="text-ink">Projected {bet.projection.toFixed(1)}</span>, averages{" "}
        {bet.seasonAverage.toFixed(1)} · Last {bet.recentGames.length}: {bet.recentGames.join(", ")}
      </p>
      {isOwnLine && (
        <p>The season average alone would say {percent(bet.averageAloneProbability)}.</p>
      )}
      <label className="mt-3 flex items-center justify-between gap-3">
        Line
        <input
          type="number"
          inputMode="decimal"
          min={0.5}
          max={100}
          step={0.5}
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label={`${STATS[bet.stat]} line for ${bet.player.name}`}
          aria-invalid={!isValid}
          className={INPUT}
        />
      </label>
      {!isValid && <p>Use a line from 0.5 to 100, such as 24.5.</p>}
      {isValid && error && <p>{error}</p>}
      {chances && win !== null && (
        <OddsCheck
          label={`Odds for ${bet.player.name}`}
          win={win}
          tie={chances.tieProbability}
          cushion={cushion}
        />
      )}
    </Row>
  );
}

function Row(props: { chance: number | null; title: ReactNode; children: ReactNode }) {
  return (
    <li className="grid gap-x-6 gap-y-2 border-t border-line py-4 sm:grid-cols-[5.5rem_1fr]">
      <p className="font-display text-5xl leading-none font-semibold tabular-nums">
        {props.chance === null ? "–" : percent(props.chance)}
      </p>
      <div className="max-w-md text-sm text-muted">
        <p className="mb-0.5 text-lg leading-snug text-ink">{props.title}</p>
        {props.children}
      </div>
    </li>
  );
}

/** Type in the odds on offer to see whether they pay enough for the risk. */
function OddsCheck(props: { label: string; win: number; tie: number; cushion: number }) {
  const [text, setText] = useState("");
  const odds = parseOdds(text);
  const cautiousWin = Math.max(props.win - props.cushion, 0);
  const lowest = lowestOdds(cautiousWin, props.tie);
  return (
    <>
      <label className="mt-2 flex items-center justify-between gap-3">
        <span>Your odds{lowest !== null && ` (look for ${american(lowest)} or better)`}</span>
        <input
          type="text"
          placeholder="-110"
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label={props.label}
          aria-invalid={text !== "" && odds === null}
          className={INPUT}
        />
      </label>
      <p aria-live="polite" className="mt-1 text-ink">
        {text !== "" && odds === null && "Use American odds, such as -110 or +150."}
        {odds !== null && (
          <Verdict
            value={betValue(props.win, props.tie, odds)}
            cautious={betValue(cautiousWin, props.tie, odds)}
          />
        )}
      </p>
    </>
  );
}

export function Verdict({ value, cautious }: { value: number; cautious: number }) {
  const [word, style] =
    cautious > 0
      ? ["Worth considering", "text-good"]
      : value > 0
        ? ["Close call", "text-ink"]
        : ["Skip it", "text-bad"];
  return (
    <>
      <strong className={`font-semibold ${style}`}>{word}.</strong>{" "}
      <span className="tabular-nums">{money(value)}</span> per $100 bet on average, if the model is
      right.
    </>
  );
}
