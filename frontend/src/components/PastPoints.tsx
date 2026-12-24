"use client";

import { useState } from "react";
import { ConfidenceChart } from "@/components/ConfidenceChart";
import { Outcome } from "@/components/HistoryTable";
import { Choices, Empty, Loading, Pager, Problem } from "@/components/ui";
import { type ApiState, buildUrl, useApi } from "@/lib/api";
import { day, percent, plural } from "@/lib/format";
import type { CheckedPlayerPoints, Item, ItemList, PointsPerformance } from "@/lib/types";

type Result = "all" | "correct" | "wrong";

/** How past points picks turned out. The summary covers everyone, not just the search. */
export function PastPoints(props: {
  player: string;
  performance: ApiState<Item<PointsPerformance>>;
}) {
  const [result, setResult] = useState<Result>("all");
  const [page, setPage] = useState(1);
  const history = useApi<ItemList<CheckedPlayerPoints>>(
    buildUrl("/v2/predictions/player-points/history", {
      player: props.player,
      result: result === "all" ? null : result,
      page,
    }),
  );
  const { performance } = props;
  const summary = performance.body?.data;

  return (
    <>
      {performance.error && <Problem message={performance.error} onRetry={performance.retry} />}
      {summary && summary.accuracy !== null && (
        <section
          aria-label="Summary for all players"
          className="mb-12 grid gap-8 rounded-lg border border-line bg-surface p-5 sm:p-7 md:grid-cols-[15rem_1fr]"
        >
          <div>
            <p className="font-display text-7xl leading-none font-semibold">
              {percent(summary.accuracy, 1)}
            </p>
            <p className="mt-2">
              of all over/under picks were right: {summary.correct.toLocaleString("en-US")} of{" "}
              {summary.predictionsTested.toLocaleString("en-US")}
            </p>
            <p className="mt-4 text-muted">
              Projections missed by {summary.averageMiss} points on average. Just using the season
              average missed by {summary.seasonAverageMiss}.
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
                  {["Outcome", "Date", "Player", "Model picked", "Projected", "Scored"].map((name) => (
                    <th key={name} className="py-2 pr-4 font-normal">
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {history.body.data.map((item) => (
                  <tr key={`${item.match.id}-${item.player.id}`} className="border-t border-line">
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
                      {item.pick === "over" ? "Over" : "Under"} {item.line}{" "}
                      <span className="text-muted">{percent(item.confidence)}</span>
                    </td>
                    <td className="py-2.5 pr-4">{item.projectedPoints.toFixed(1)}</td>
                    <td className="py-2.5 font-semibold">{item.actualPoints}</td>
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
