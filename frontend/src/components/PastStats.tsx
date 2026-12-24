"use client";

import { useState } from "react";
import { ConfidenceChart } from "@/components/ConfidenceChart";
import { Outcome } from "@/components/HistoryTable";
import { Choices, Empty, Loading, Pager, Problem } from "@/components/ui";
import { type ApiState, buildUrl, useApi } from "@/lib/api";
import { day, percent, plural } from "@/lib/format";
import { STATS, statName } from "@/lib/stats";
import type { CheckedPlayerStat, Item, ItemList, Stat, StatPerformance, StatsPerformance } from "@/lib/types";

type Result = "all" | "correct" | "wrong";

/** How past picks turned out. The summary covers everyone, not just the search. */
export function PastStats(props: {
  stat: Stat | "";
  player: string;
  performance: ApiState<Item<StatsPerformance>>;
}) {
  const [result, setResult] = useState<Result>("all");
  const [page, setPage] = useState(1);
  const history = useApi<ItemList<CheckedPlayerStat>>(
    buildUrl("/v2/predictions/player-stats/history", {
      stat: props.stat,
      player: props.player,
      result: result === "all" ? null : result,
      page,
    }),
  );
  const { performance } = props;
  const stats = performance.body?.data.stats ?? [];
  const summary = stats.find((item) => item.stat === props.stat);

  return (
    <>
      {performance.error && <Problem message={performance.error} onRetry={performance.retry} />}
      {props.stat === "" && stats.length > 0 && <Comparison stats={stats} />}
      {summary && (
        <section
          aria-label="Summary for all players"
          className="mb-12 grid gap-8 rounded-lg border border-line bg-surface p-5 sm:p-7 md:grid-cols-[15rem_1fr]"
        >
          <div>
            <p className="font-display text-7xl leading-none font-semibold">
              {percent(summary.accuracy, 1)}
            </p>
            <p className="mt-2">
              of {statName(summary.stat)} picks were right: {summary.correct.toLocaleString("en-US")} of{" "}
              {summary.predictionsTested.toLocaleString("en-US")}
            </p>
            <p className="mt-4 text-muted">
              Always choosing the same side would have been right{" "}
              {percent(summary.simpleAccuracy, 1)} of the time.
            </p>
            <p className="mt-4 text-muted">
              Projections missed by {summary.averageMiss} on average. Just using the season average
              missed by {summary.seasonAverageMiss}.
            </p>
            <p className="mt-4 text-muted">
              Each line was the player&apos;s own average. Bookmakers&apos; lines are harder to beat,
              so expect fewer right picks against them.
            </p>
          </div>
          <ConfidenceChart groups={summary.byConfidence} countName="Picks" />
        </section>
      )}

      <div className="mb-4">
        <Choices
          label="Outcome"
          value={result}
          onChange={(value) => {
            setResult(value);
            setPage(1);
          }}
          options={[
            { value: "all", label: "All" },
            { value: "correct", label: "Right" },
            { value: "wrong", label: "Wrong" },
          ]}
        />
      </div>
      {history.error && <Problem message={history.error} onRetry={history.retry} />}
      {history.loading && !history.body && <Loading />}
      {history.body?.data.length === 0 && <Empty>No past picks match.</Empty>}
      {history.body && history.body.data.length > 0 && (
        <div className={history.loading ? "opacity-60" : ""}>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left tabular-nums">
              <thead>
                <tr className="text-sm text-muted">
                  {["Outcome", "Date", "Player", "Model picked", "Projected", "Actual"].map((name) => (
                    <th key={name} className="py-2 pr-4 font-normal">
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {history.body.data.map((item) => (
                  <tr key={`${item.match.id}-${item.player.id}-${item.stat}`} className="border-t border-line">
                    <td className="py-2.5 pr-4">
                      <Outcome correct={item.wasCorrect} />
                    </td>
                    <td className="py-2.5 pr-4 whitespace-nowrap text-muted">
                      {day(item.match.gameDate)}
                    </td>
                    <td className="py-2.5 pr-4">
                      {item.player.name}{" "}
                      <span className="text-muted">
                        {item.isHome ? "vs" : "at"} {item.opponent.abbreviation}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 whitespace-nowrap">
                      {item.pick === "over" ? "Over" : "Under"} {item.line} {statName(item.stat)}{" "}
                      <span className="text-muted">{percent(item.confidence)}</span>
                    </td>
                    <td className="py-2.5 pr-4">{item.projection.toFixed(1)}</td>
                    <td className="py-2.5 font-semibold">{item.actual}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager meta={history.body.meta} word="pick" onChange={setPage} />
        </div>
      )}
    </>
  );
}

function Comparison({ stats }: { stats: StatPerformance[] }) {
  return (
    <section aria-labelledby="comparison" className="mb-12">
      <h2 id="comparison" className="text-lg font-semibold">
        How good is each stat?
      </h2>
      <p className="mt-1 mb-4 max-w-2xl text-sm text-muted">
        Compare the first two columns. Blocks picks are often right mostly because nearly everyone
        stays under. Lines were each player&apos;s own average, and bookmakers&apos; lines are harder
        to beat.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[34rem] tabular-nums">
          <thead>
            <tr className="text-right text-sm text-muted">
              {["Stat", "Right", "Always the same side", "Average miss", "Picks"].map((name, index) => (
                <th key={name} className={`pb-2 font-normal ${index ? "" : "text-left"}`}>
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {stats.map((item) => (
              <tr key={item.stat} className="border-t border-line text-right">
                <th className="py-2 text-left font-normal">{STATS[item.stat]}</th>
                <td className="font-semibold">{percent(item.accuracy, 1)}</td>
                <td>{percent(item.simpleAccuracy, 1)}</td>
                <td>{item.averageMiss.toFixed(2)}</td>
                <td>{item.predictionsTested.toLocaleString("en-US")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
