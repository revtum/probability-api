"use client";

import { useState } from "react";
import { PlayerBetRow, WinnerRow } from "@/components/BetRow";
import { SiteComparison } from "@/components/SiteComparison";
import { Empty, Loading, PageHeading, Problem, Select } from "@/components/ui";
import { ValueBets } from "@/components/ValueBets";
import { buildUrl, useApi } from "@/lib/api";
import { day, percent } from "@/lib/format";
import type { BestBets, Item } from "@/lib/types";

export default function BestBetsPage() {
  const [date, setDate] = useState("");
  const bets = useApi<Item<BestBets>>(buildUrl("/v2/predictions/best-bets", { date }));
  const body = bets.body?.data;
  const record = body?.playerRecord;

  return (
    <>
      <PageHeading title="Best bets">
        A bet is only good if the odds pay enough for the risk. Even a likely winner can be a bad
        bet at a bad price.
      </PageHeading>
      {bets.error && <Problem message={bets.error} onRetry={bets.retry} />}
      {bets.loading && !body && <Loading />}
      {body && (
        <div className={bets.loading ? "opacity-60" : ""}>
          {body.gameDate && (
            <div className="mb-8 w-56">
              <Select label="Day" value={body.gameDate} onChange={setDate}>
                {body.availableDates.map((item) => (
                  <option key={item} value={item}>
                    {day(item)}
                  </option>
                ))}
              </Select>
            </div>
          )}
          {body.oddsLoadedAt ? (
            <>
              <ValueBets bets={body.valueBets} loadedAt={body.oddsLoadedAt} />
              {body.gameDate && <SiteComparison key={body.gameDate} date={body.gameDate} />}
            </>
          ) : (
            <p className="mb-10 max-w-2xl rounded-md border border-line bg-surface p-4">
              No sportsbook odds are loaded for this day. Type in the odds you see to check a pick.
            </p>
          )}

          <div key={body.gameDate} className="grid gap-x-10 gap-y-10 md:grid-cols-2">
            <section aria-labelledby="players">
              <h2 id="players" className="text-lg font-semibold">
                Strongest player picks
              </h2>
              <p className="mt-1 mb-4 text-sm text-muted">
                Where the model sees the most beyond a player&apos;s average.
                {record && record.accuracy !== null && record.averageConfidence !== null && (
                  <>
                    {" "}
                    Past lists were right {percent(record.accuracy, 1)} of the time (
                    {record.correct.toLocaleString("en-US")} of{" "}
                    {record.picks.toLocaleString("en-US")}), and the model expected{" "}
                    {percent(record.averageConfidence, 1)}. Those lines were season averages, so
                    expect less at a sportsbook.
                  </>
                )}
              </p>
              {body.players.length === 0 && <Empty>No player picks stand out.</Empty>}
              <ul>
                {body.players.map((bet) => (
                  <PlayerBetRow key={bet.player.id} bet={bet} cushion={body.cushion} />
                ))}
              </ul>
            </section>
            <section aria-labelledby="winners">
              <h2 id="winners" className="text-lg font-semibold">
                Most likely winners
              </h2>
              <p className="mt-1 mb-4 text-sm text-muted">
                Teams with at least a 60% chance. Favorites often pay too little to be worth it.
              </p>
              {body.winners.length === 0 && <Empty>No team has a 60% chance.</Empty>}
              <ul>
                {body.winners.map((match) => (
                  <WinnerRow key={match.id} match={match} cushion={body.cushion} />
                ))}
              </ul>
            </section>
          </div>
          <p className="mt-10 max-w-2xl text-sm text-muted">
            &quot;Worth considering&quot; means the bet still pays after taking{" "}
            {percent(body.cushion)} off the model&apos;s chance. &quot;Strongest kind&quot; means the other sites&apos; prices agree too.
            These are estimates, and any bet can
            lose. Only bet what you can afford to lose. If it stops being fun, call 1-800-GAMBLER in
            the US.
          </p>
        </div>
      )}
    </>
  );
}
