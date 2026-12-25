"use client";

import { useState } from "react";
import { PastStats } from "@/components/PastStats";
import { PickCard, PickGrid } from "@/components/PickCard";
import { Choices, Empty, Loading, PageHeading, Pager, Problem, Search, Select } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { easternDate } from "@/lib/format";
import { STATS } from "@/lib/stats";
import type { Item, ItemList, Stat, StatsPerformance, UpcomingPlayerStat } from "@/lib/types";

type View = "upcoming" | "past";
type Sort = "-projection" | "-confidence";
type Range = "0" | "2" | "6";

export default function PlayersPage() {
  const [view, setView] = useState<View>("upcoming");
  const [stat, setStat] = useState<Stat | "">("points");
  const [player, setPlayer] = useState("");
  const performance = useApi<Item<StatsPerformance>>(
    buildUrl("/v2/predictions/player-stats/performance"),
  );

  return (
    <>
      <PageHeading title="Player stats">
        Will a player go over or under? Lines start just above the player&apos;s own season
        average. Open a card to check the line you see at a sportsbook.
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
        <Select label="Stat" value={stat} onChange={(value) => setStat(value as Stat | "")}>
          <option value="">All stats</option>
          {Object.entries(STATS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
        <Search label="Player name" value={player} onChange={setPlayer} />
      </div>
      {/* The key starts a new search on page 1. */}
      {view === "upcoming" ? (
        <Upcoming
          key={`${stat} ${player}`}
          stat={stat}
          player={player}
          performance={performance.body?.data}
        />
      ) : (
        <PastStats
          key={`${stat} ${player}`}
          stat={stat}
          player={player}
          performance={performance}
        />
      )}
    </>
  );
}

function Upcoming(props: { stat: Stat | ""; player: string; performance?: StatsPerformance }) {
  const { stat, player, performance } = props;
  const [sort, setSort] = useState<Sort>("-projection");
  const [range, setRange] = useState<Range>("2");
  const [page, setPage] = useState(1);
  const list = useApi<ItemList<UpcomingPlayerStat>>(
    buildUrl("/v2/predictions/player-stats", {
      stat,
      sort,
      player,
      dateTo: easternDate(Number(range)),
      page,
      pageSize: 21,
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
            { value: "-projection", label: "Highest first" },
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
      {list.loading && !list.body && <Loading cards={6} />}
      {list.body?.data.length === 0 && (
        <Empty>No players found. Try more days or another name. Injured players aren&apos;t listed.</Empty>
      )}
      {list.body && list.body.data.length > 0 && (
        <div className={list.loading ? "opacity-60" : ""}>
          <PickGrid>
            {list.body.data.map((item) => (
              <PickCard
                key={`${item.match.id}-${item.player.id}-${item.stat}`}
                item={item}
                cushion={0.05}
                showDate
                groups={
                  performance?.stats.find((past) => past.stat === item.stat)?.byConfidence ?? []
                }
              />
            ))}
          </PickGrid>
          <Pager meta={list.body.meta} word="prediction" onChange={setPage} />
        </div>
      )}
    </>
  );
}
