"use client";

import { useState } from "react";
import { BookBadge } from "@/components/BookBadge";
import { Verdict } from "@/components/Verdict";
import { Choices, Empty, Loading, Problem, Search, Select } from "@/components/ui";
import { buildUrl, useApi } from "@/lib/api";
import { american, percent } from "@/lib/format";
import { STATS, statName } from "@/lib/stats";
import type { ItemList, OddsComparison, SiteOdds, Stat, ValueBet } from "@/lib/types";

/** Every bet with loaded odds: over, under or skip, and what each site offers. */
export function SiteComparison({ date }: { date: string }) {
  const [show, setShow] = useState<"bets" | "all">("bets");
  const [stat, setStat] = useState("");
  const [name, setName] = useState("");
  const list = useApi<ItemList<OddsComparison>>(
    buildUrl("/v2/predictions/best-bets/compare", { date, pageSize: 500 }),
  );
  const all = list.body?.data ?? [];
  const stats = new Set(all.map((item) => item.bet.stat));
  const shown = all.filter(
    ({ bet }) =>
      (show === "all" || bet.verdict !== "skip") &&
      (stat === "" || (bet.stat ?? "winner") === stat) &&
      subject(bet).toLowerCase().includes(name.trim().toLowerCase()),
  );

  return (
    <section aria-labelledby="compare" className="mb-12">
      <h2 id="compare" className="text-lg font-semibold">
        Compare every site
      </h2>
      <p className="mt-1 mb-4 max-w-2xl text-sm text-muted">
        Over, under or skip for each bet with loaded odds, at the site that pays best. Open a bet to
        see every site. Questionable players are left out.
      </p>
      <div className="mb-4 flex flex-wrap items-end gap-x-6 gap-y-3">
        <Choices
          label="Show"
          value={show}
          onChange={setShow}
          options={[
            { value: "bets", label: "Bets only" },
            { value: "all", label: "Skips too" },
          ]}
        />
        <Select label="Bet on" value={stat} onChange={setStat}>
          <option value="">Everything</option>
          <option value="winner">Winners</option>
          {(Object.keys(STATS) as Stat[])
            .filter((item) => stats.has(item))
            .map((item) => (
              <option key={item} value={item}>
                {STATS[item]}
              </option>
            ))}
        </Select>
        <Search label="Player or team" value={name} onChange={setName} />
      </div>
      {list.error && <Problem message={list.error} onRetry={list.retry} />}
      {list.loading && !list.body && <Loading />}
      {list.body && shown.length === 0 && (
        <Empty>No bets match. Choose &quot;Skips too&quot; to see everything.</Empty>
      )}
      <ul>
        {shown.map((item) => (
          <li
            key={`${item.bet.match.id}-${item.bet.player?.id}-${item.bet.stat}`}
            className="border-t border-line"
          >
            <Comparison {...item} />
          </li>
        ))}
      </ul>
    </section>
  );
}

const subject = (bet: ValueBet) =>
  bet.player?.name ?? `${bet.team.name} or ${bet.opponent.name}`;

function Comparison({ bet, sites }: OddsComparison) {
  const isSkip = bet.verdict === "skip";
  const pick = bet.stat ? `${bet.pick} ${bet.line}` : `${bet.team.shortName} to win`;
  return (
    <details>
      <summary className="grid cursor-pointer gap-x-6 py-3 sm:grid-cols-[1fr_auto] sm:items-baseline">
        <span>
          <strong className="font-semibold">{subject(bet)}</strong>
          {bet.stat && <span className="text-muted"> {statName(bet.stat)}</span>}
        </span>
        {isSkip ? (
          <span className="text-muted">Skip</span>
        ) : (
          <span className="flex flex-wrap items-center gap-x-2">
            <strong className="font-semibold uppercase">{pick}</strong> at{" "}
            <BookBadge name={bet.bookmaker} /> {bet.bookmaker}{" "}
            <span className="tabular-nums">{american(bet.americanOdds)}</span>
          </span>
        )}
      </summary>
      <div className="pb-4 text-sm">
        <p>
          {isSkip && `Closest was ${pick} at ${bet.bookmaker} ${american(bet.americanOdds)}. `}
          <Verdict
            verdict={bet.verdict}
            value={bet.valuePer100}
          />{" "}
          <span className="text-muted">
            Model says {percent(bet.chance)}
            {bet.marketChance !== null && `, sportsbooks say ${percent(bet.marketChance)}`}.
          </span>
        </p>
        <SiteTable sites={sites} bet={bet} />
      </div>
    </details>
  );
}

function SiteTable({ sites, bet }: { sites: SiteOdds[]; bet: ValueBet }) {
  const isWinner = bet.stat === null;
  const [home, away] = bet.isHome ? [bet.team, bet.opponent] : [bet.opponent, bet.team];
  const show = (odds: number | null) => (odds === null ? "–" : american(odds));
  const columns = isWinner
    ? ["Site", away.shortName, home.shortName]
    : ["Site", "Line", "Over", "Under"];
  return (
    <div className="mt-3 max-w-xl overflow-x-auto">
      <table className="w-full tabular-nums">
        <thead>
          <tr className="text-muted">
            {columns.map((column, index) => (
              <th key={column} className={`pb-1 font-normal ${index ? "text-right" : "text-left"}`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sites.map((site) => {
            const isBest = site.bookmaker === bet.bookmaker && site.line === bet.line;
            const values = isWinner
              ? [show(site.awayOdds), show(site.homeOdds)]
              : [String(site.line), show(site.overOdds), show(site.underOdds)];
            return (
              <tr key={`${site.bookmaker}-${site.line}`} className="border-t border-line">
                <th className={`py-1.5 text-left ${isBest ? "font-semibold" : "font-normal"}`}>
                  <span className="mr-2 align-middle">
                    <BookBadge name={site.bookmaker} />
                  </span>
                  {site.bookmaker}
                  {isBest && " (best)"}
                </th>
                {values.map((value, index) => (
                  <td key={columns[index + 1]} className="text-right">
                    {value}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
