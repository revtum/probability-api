"use client";

import { useState } from "react";
import { PastPoints } from "@/components/PastPoints";
import { PlayerRow } from "@/components/PlayerRow";
import { Choices, Empty, Loading, PageHeading, Pager, Problem, Search } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { easternDate } from "@/lib/format";
import type { Item, ItemList, PointsPerformance, UpcomingPlayerPoints } from "@/lib/types";

type View = "upcoming" | "past";
type Sort = "-projectedPoints" | "-confidence";
type Range = "0" | "2" | "6";

export default function PlayersPage() {
  const [view, setView] = useState<View>("upcoming");
  const [player, setPlayer] = useState("");
  const performance = useApi<Item<PointsPerformance>>(
    buildUrl("/v2/predictions/player-points/performance"),
  );

  return (
    <>
      <PageHeading title="Player points">
        Will a player go over or under? Lines start at the player&apos;s own season average, because
        bookmakers&apos; lines aren&apos;t loaded. Type in the line you see to check it.
      </PageHeading>
      <div className="mb-6 flex flex-wrap gap-x-6 gap-y-3">
        <Choices
          label="Show"
          value={view}
          onChange={setView}
          options={[
            { value: "upcoming", label: "Upcoming" },
            { value: "past", label: "Past results" },
          ]}
        />
        <Search label="Player name" value={player} onChange={setPlayer} />
      </div>
      {/* The key starts a new search on page 1. */}
      {view === "upcoming" ? (
        <Upcoming key={player} player={player} performance={performance.body?.data} />
      ) : (
        <PastPoints key={player} player={player} performance={performance} />
      )}
    </>
  );
}

function Upcoming({ player, performance }: { player: string; performance?: PointsPerformance }) {
  const [sort, setSort] = useState<Sort>("-projectedPoints");
  const [range, setRange] = useState<Range>("2");
  const [page, setPage] = useState(1);
  const list = useApi<ItemList<UpcomingPlayerPoints>>(
    buildUrl("/v2/predictions/player-points", {
      sort,
      player,
      dateTo: easternDate(Number(range)),
      page,
    }),
  );

  return (
    <>
      <div className="mb-6 flex flex-wrap gap-x-6 gap-y-3">
        <Choices
          label="Order"
          value={sort}
          onChange={(value) => {
            setSort(value);
            setPage(1);
          }}
          options={[
            { value: "-projectedPoints", label: "Top scorers" },
            { value: "-confidence", label: "Strongest first" },
          ]}
        />
        <Choices
          label="Games"
          value={range}
          onChange={(value) => {
            setRange(value);
            setPage(1);
          }}
          options={[
            { value: "0", label: "Today" },
            { value: "2", label: "Next 3 days" },
            { value: "6", label: "Next 7 days" },
          ]}
        />
      </div>
      {list.error && <Problem message={list.error} onRetry={list.retry} />}
      {list.loading && !list.body && <Loading />}
      {list.body?.data.length === 0 && (
        <Empty>No players found. Try more days or another name. Injured players aren&apos;t listed.</Empty>
      )}
      {list.body && list.body.data.length > 0 && (
        <div className={list.loading ? "opacity-60" : ""}>
          <ul>
            {list.body.data.map((item) => (
              <PlayerRow
                key={`${item.match.id}-${item.player.id}`}
                item={item}
                groups={performance?.byConfidence ?? []}
              />
            ))}
          </ul>
          <Pager meta={list.body.meta} word="player" onChange={setPage} />
        </div>
      )}
    </>
  );
}
