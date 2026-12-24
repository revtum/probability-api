"use client";

import { useState } from "react";
import { PickRow } from "@/components/PickRow";
import { Choices, Empty, Loading, PageHeading, Problem } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { day, easternDate } from "@/lib/format";
import type { Item, ItemList, Performance, PredictedMatch } from "@/lib/types";

type Sort = "-confidence" | "startsAt";
type Range = "0" | "2" | "6";

export default function PicksPage() {
  const [sort, setSort] = useState<Sort>("-confidence");
  const [range, setRange] = useState<Range>("2");

  const picks = useApi<ItemList<PredictedMatch>>(
    buildUrl("/v2/predictions/upcoming", {
      sort,
      dateTo: easternDate(Number(range)),
      pageSize: 100,
    }),
  );
  const performance = useApi<Item<Performance>>(buildUrl("/v2/predictions/performance"));
  const groups = performance.body?.data.byConfidence ?? [];
  const matches = picks.body?.data ?? [];
  const byDate = Object.entries(Object.groupBy(matches, (match) => match.gameDate));

  return (
    <>
      <PageHeading title="Upcoming picks">
        The big number is the model&apos;s chance that its pick wins. A strong pick is a likely
        winner, which isn&apos;t the same as a good bet.
      </PageHeading>

      <div className="mb-6 flex flex-wrap gap-x-6 gap-y-3">
        <Choices
          label="Order"
          value={sort}
          onChange={setSort}
          options={[
            { value: "-confidence", label: "Strongest first" },
            { value: "startsAt", label: "By date" },
          ]}
        />
        <Choices
          label="Games"
          value={range}
          onChange={setRange}
          options={[
            { value: "0", label: "Today" },
            { value: "2", label: "Next 3 days" },
            { value: "6", label: "Next 7 days" },
          ]}
        />
      </div>

      {picks.error && <Problem message={picks.error} onRetry={picks.retry} />}
      {picks.loading && !picks.body && <Loading />}
      {picks.body && (
        <div className={picks.loading ? "opacity-60" : ""}>
          {matches.length === 0 && (
            <Empty>No games are scheduled for these days. Try a longer range.</Empty>
          )}
          {sort === "startsAt" ? (
            byDate.map(([date, games]) => (
              <section key={date} className="mb-8">
                <h2 className="mb-3 text-lg font-semibold">{day(date, "long")}</h2>
                <ul>
                  {games?.map((match) => (
                    <PickRow key={match.id} match={match} groups={groups} showDate={false} />
                  ))}
                </ul>
              </section>
            ))
          ) : (
            <ul>
              {matches.map((match) => (
                <PickRow key={match.id} match={match} groups={groups} showDate />
              ))}
            </ul>
          )}
        </div>
      )}
    </>
  );
}
