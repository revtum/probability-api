"use client";

import { useState } from "react";
import { ConfidenceChart } from "@/components/ConfidenceChart";
import { HistoryTable } from "@/components/HistoryTable";
import { Choices, Empty, Loading, PageHeading, Problem, Select } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { percent, plural } from "@/lib/format";
import type { CheckedMatch, Item, ItemList, Performance, TeamRef } from "@/lib/types";

type Result = "all" | "correct" | "wrong";

export default function ResultsPage() {
  const [season, setSeason] = useState("");
  const [teamId, setTeamId] = useState("");
  const [result, setResult] = useState<Result>("all");
  const [minConfidence, setMinConfidence] = useState("0.5");
  const [sort, setSort] = useState("-startsAt");
  const [page, setPage] = useState(1);

  // Changing a filter goes back to page 1, because the old page may not exist any more.
  const filter =
    <T,>(change: (value: T) => void) =>
    (value: T) => {
      change(value);
      setPage(1);
    };

  const teams = useApi<ItemList<TeamRef>>(buildUrl("/v2/teams"));
  const performance = useApi<Item<Performance>>(
    buildUrl("/v2/predictions/performance", { season, teamId }),
  );
  const history = useApi<ItemList<CheckedMatch>>(
    buildUrl("/v2/predictions/history", {
      season,
      teamId,
      result: result === "all" ? null : result,
      minConfidence,
      sort,
      page,
    }),
  );
  const summary = performance.body?.data;

  return (
    <>
      <PageHeading title="Results">
        Every prediction was made using only earlier games, then compared with the real result.
        Seasons used to set up the model aren&apos;t counted.
      </PageHeading>

      <div className="mb-8 flex flex-wrap gap-x-6 gap-y-3">
        <Select label="Season" value={season} onChange={filter(setSeason)}>
          <option value="">All tested seasons</option>
          {summary?.availableSeasons.map((item) => (
            <option key={item.year} value={item.year}>
              {item.label}
            </option>
          ))}
        </Select>
        <Select label="Team" value={teamId} onChange={filter(setTeamId)}>
          <option value="">All teams</option>
          {teams.body?.data.map((team) => (
            <option key={team.id} value={team.id}>
              {team.name}
            </option>
          ))}
        </Select>
      </div>

      {performance.error && <Problem message={performance.error} onRetry={performance.retry} />}
      {performance.loading && !summary && <Loading />}
      {summary && summary.accuracy !== null && (
        <section
          aria-label="Summary"
          className={`mb-12 grid gap-8 rounded-lg border border-line bg-surface p-5 sm:p-7 md:grid-cols-[15rem_1fr] ${performance.loading ? "opacity-60" : ""}`}
        >
          <div>
            <p className="font-display text-7xl leading-none font-semibold">
              {percent(summary.accuracy, 1)}
            </p>
            <p className="mt-2">
              of winners picked: {summary.correct.toLocaleString("en-US")} of{" "}
              {plural(summary.gamesTested, "game")}
            </p>
            <p className="mt-4 text-muted">
              Always picking the home team would have scored{" "}
              {percent(summary.homeTeamAccuracy ?? 0, 1)}.
            </p>
            {summary.gamesTested < 100 && (
              <p className="mt-4 text-muted">
                That&apos;s a small sample, so luck plays a big part in this score.
              </p>
            )}
          </div>
          <ConfidenceChart groups={summary.byConfidence} />
        </section>
      )}

      <section aria-labelledby="games">
        <h2 id="games" className="mb-4 text-lg font-semibold">
          Every prediction
        </h2>
        <div className="mb-4 flex flex-wrap items-end gap-x-6 gap-y-3">
          <Choices
            label="Outcome"
            value={result}
            onChange={filter(setResult)}
            options={[
              { value: "all", label: "All" },
              { value: "correct", label: "Right" },
              { value: "wrong", label: "Wrong" },
            ]}
          />
          <Select label="Confidence" value={minConfidence} onChange={filter(setMinConfidence)}>
            <option value="0.5">Any</option>
            <option value="0.6">60% or more</option>
            <option value="0.7">70% or more</option>
            <option value="0.8">80% or more</option>
          </Select>
          <Select label="Order" value={sort} onChange={filter(setSort)}>
            <option value="-startsAt">Newest first</option>
            <option value="startsAt">Oldest first</option>
            <option value="-confidence">Most confident first</option>
            <option value="confidence">Least confident first</option>
          </Select>
        </div>

        {history.error && <Problem message={history.error} onRetry={history.retry} />}
        {history.loading && !history.body && <Loading />}
        {history.body?.data.length === 0 && <Empty>No predictions match these filters.</Empty>}
        {history.body && history.body.data.length > 0 && (
          <div className={history.loading ? "opacity-60" : ""}>
            <HistoryTable matches={history.body.data} />
            <div className="mt-4 flex items-center justify-between gap-4 text-sm">
              <p className="text-muted">
                {plural(history.body.meta.totalItems, "prediction")}, page {history.body.meta.page}{" "}
                of {history.body.meta.totalPages}
              </p>
              <div className="flex gap-2">
                <PageButton disabled={page <= 1} onClick={() => setPage(page - 1)}>
                  Previous
                </PageButton>
                <PageButton
                  disabled={page >= history.body.meta.totalPages}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </PageButton>
              </div>
            </div>
          </div>
        )}
      </section>
    </>
  );
}

function PageButton(props: { disabled: boolean; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      disabled={props.disabled}
      onClick={props.onClick}
      className="rounded-md border border-line bg-surface px-4 py-2 font-medium disabled:opacity-40"
    >
      {props.children}
    </button>
  );
}
