"use client";

import Link from "next/link";
import { Fragment, type ReactNode, useState } from "react";
import { send } from "@/lib/api";
import {
  type BestOffer,
  bestOffer,
  isSuspicious,
  lowestOdds,
  marketChance,
  money,
  parseOdds,
} from "@/lib/bets";
import { american, percent } from "@/lib/format";
import type { NewPick, SiteOdds } from "@/lib/types";
import { isValidLine, type LineupChoice } from "@/lib/useLine";
import { BOOK_NAMES, BookBadge } from "./BookBadge";

const INPUT =
  "h-[38px] w-full min-w-0 rounded-md border border-line bg-page px-1 text-center text-ink tabular-nums";

// A model that disagrees this much with a sportsbook is more often wrong than clever.
const BIG_GAP = 0.12;

/** A section that opens at the bottom of a card. */
export function CardDetails({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="-mx-4 mt-auto border-t border-line px-4 text-sm text-muted">
      <summary className="flex items-center justify-between py-3 font-medium hover:text-ink">
        {title}
        <svg viewBox="0 0 16 16" className="arrow size-4" aria-hidden>
          <path d="M3 6l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="2" />
        </svg>
      </summary>
      <div className="pb-4">{children}</div>
    </details>
  );
}

interface Side {
  side: NewPick["side"];
  /** At the top of its column, such as "Over". */
  name: string;
}

export interface Row {
  book: string;
  line: string;
  odds: [string, string];
}

/** Rows to type odds into, or the loaded odds if there are any. */
export function firstRows(
  sites: SiteOdds[] | undefined,
  line: number | null,
  read: (site: SiteOdds) => [number | null, number | null],
): Row[] {
  const show = (odds: number | null) => (odds === null ? "" : american(odds));
  if (sites?.length) {
    return sites.map((site) => {
      const [first, second] = read(site);
      return {
        book: site.bookmaker,
        line: String(site.line ?? ""),
        odds: [show(first), show(second)],
      };
    });
  }
  return BOOK_NAMES.slice(0, 2).map((book) => ({
    book,
    line: String(line ?? ""),
    odds: ["", ""],
  }));
}

const FIRST_SHOWN = 3;

/** Compares odds from several sportsbooks, and says which side to take and where. */
export function OddsCheck(props: {
  /** Who the bet is on, for screen readers. */
  label: string;
  rows: Row[];
  onChange: (rows: Row[]) => void;
  sides: [Side, Side];
  /** The model's chances for each side at a line, and of a tie. Null while loading. */
  chancesFor: (line: number) => { wins: [number, number]; tie: number } | null;
  /** How to say a bet, such as "under 6.5" or "the Knicks". */
  say: (side: 0 | 1, line: number) => string;
  hasLine: boolean;
  cushion: number;
  pick: Pick<NewPick, "matchId" | "playerId" | "stat">;
  lineup?: LineupChoice;
}) {
  const { rows, sides, hasLine, cushion } = props;
  const [showAll, setShowAll] = useState(false);
  const change = (index: number, changes: Partial<Row>) =>
    props.onChange(rows.map((row, item) => (item === index ? { ...row, ...changes } : row)));

  const badOdds = (text: string) => text !== "" && parseOdds(text) === null;
  const badLine = (row: Row) => hasLine && !isValidLine(Number(row.line));
  const offers = rows.flatMap((row, index) => {
    const chances = badLine(row) ? null : props.chancesFor(Number(row.line));
    return ([0, 1] as const).flatMap((side) => {
      const odds = parseOdds(row.odds[side]);
      if (!chances || odds === null) return [];
      const { wins, tie } = chances;
      return [{ index, side, odds, win: wins[side], tie, book: row.book, line: Number(row.line) }];
    });
  });
  const best = bestOffer(offers, cushion);
  const market =
    best &&
    marketChance(
      rows.flatMap((row): [number, number][] => {
        if (hasLine && Number(row.line) !== best.offer.line) return [];
        const { side } = best.offer;
        const pair = [parseOdds(row.odds[side]), parseOdds(row.odds[side ? 0 : 1])];
        return pair[0] === null || pair[1] === null ? [] : [[pair[0], pair[1]]];
      }),
    );
  const isBest = (index: number, side: number) =>
    best?.verdict === "consider" &&
    !isSuspicious(best.offer, market) &&
    best.offer.index === index &&
    best.offer.side === side;
  const isWrong = rows.some((row) => row.odds.some(badOdds));
  const shown = rows
    .map((row, index) => ({ row, index }))
    .filter(({ index }) => showAll || index < FIRST_SHOWN || index === best?.offer.index);
  const unused = BOOK_NAMES.find((name) => !rows.some((row) => row.book === name));
  const columns = hasLine ? "grid-cols-[2.5rem_1fr_1fr_1fr]" : "grid-cols-[2.5rem_1fr_1fr]";

  // Without odds yet, save and describe the likelier side at the first line.
  const start = badLine(rows[0]) ? null : props.chancesFor(Number(rows[0].line));
  const likelier = start && start.wins[1] > start.wins[0] ? 1 : 0;
  const saved = best
    ? { side: best.offer.side, line: best.offer.line, odds: best.offer.odds }
    : start && { side: likelier as 0 | 1, line: Number(rows[0].line), odds: null };

  return (
    <div className="text-sm text-muted">
      <div className={`grid items-center gap-x-1.5 gap-y-2 ${columns}`}>
        <span />
        {hasLine && <span className="text-center text-xs">Line</span>}
        {sides.map(({ side, name }) => (
          <span key={side} className="truncate text-center text-xs">
            {name}
          </span>
        ))}
        {shown.map(({ row, index }) => (
          <Fragment key={index}>
            <span className="relative inline-flex">
              <BookBadge name={row.book} />
              {/* An invisible list over the badge, so choosing it changes the sportsbook. */}
              <select
                value={row.book}
                onChange={(event) => change(index, { book: event.target.value })}
                aria-label={`Sportsbook ${index + 1} for ${props.label}`}
                className="absolute inset-0 cursor-pointer opacity-0"
              >
                {[...new Set([row.book, ...BOOK_NAMES])].map((name) => (
                  <option key={name}>{name}</option>
                ))}
              </select>
            </span>
            {hasLine && (
              <input
                type="number"
                inputMode="decimal"
                min={0.5}
                max={100}
                step={0.5}
                value={row.line}
                onChange={(event) => change(index, { line: event.target.value })}
                aria-label={`${row.book} line for ${props.label}`}
                aria-invalid={badLine(row)}
                className={INPUT}
              />
            )}
            {([0, 1] as const).map((side) => (
              <input
                key={side}
                type="text"
                placeholder="-110"
                value={row.odds[side]}
                onChange={(event) => {
                  const odds: Row["odds"] = [...row.odds];
                  odds[side] = event.target.value;
                  change(index, { odds });
                }}
                aria-label={`${row.book} ${sides[side].name} odds for ${props.label}`}
                aria-invalid={badOdds(row.odds[side])}
                className={`${INPUT} ${isBest(index, side) ? "border-good! font-semibold" : ""}`}
              />
            ))}
          </Fragment>
        ))}
      </div>
      {!showAll && shown.length < rows.length ? (
        <TextButton onClick={() => setShowAll(true)}>
          Show all {rows.length} sportsbook lines
        </TextButton>
      ) : (
        unused && (
          <TextButton
            onClick={() => {
              props.onChange([
                ...rows,
                { book: unused, line: rows.at(-1)?.line ?? "", odds: ["", ""] },
              ]);
              setShowAll(true);
            }}
          >
            Add a sportsbook
          </TextButton>
        )
      )}

      <div aria-live="polite" className="mt-3">
        {rows.some(badLine) && <p>Use a line from 0.5 to 100, such as 24.5.</p>}
        {isWrong && <p>Use American odds, such as -110 or +150.</p>}
        {!best && start && (
          <Waiting
            bet={props.say(likelier, Number(rows[0].line))}
            win={start.wins[likelier]}
            tie={start.tie}
            cushion={cushion}
          />
        )}
        {best && (
          <Answer
            best={best}
            bet={props.say(best.offer.side, best.offer.line)}
            isAlone={new Set(offers.map((offer) => offer.book)).size === 1}
            market={market}
          />
        )}
      </div>
      {saved && (
        <SaveButton
          // The key starts again when anything about the pick changes.
          key={JSON.stringify([props.pick, saved, props.lineup])}
          pick={{
            ...props.pick,
            side: sides[saved.side].side,
            ...(hasLine && { line: saved.line }),
          }}
          bet={props.say(saved.side, saved.line)}
          odds={saved.odds}
          lineup={props.lineup}
          disabled={isWrong}
        />
      )}
    </div>
  );
}

function TextButton(props: { onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={props.onClick} className="mt-2 py-1 underline hover:text-ink">
      {props.children}
    </button>
  );
}

function Waiting(props: { bet: string; win: number; tie: number; cushion: number }) {
  const lowest = lowestOdds(Math.max(props.win - props.cushion, 0), props.tie);
  return (
    <p>
      Type in each site&apos;s odds to see what to take and where. The model leans {props.bet} (
      {percent(props.win)})
      {lowest !== null && (
        <>
          , but only at <strong className="font-semibold text-ink">{american(lowest)}</strong> or
          better
        </>
      )}
      .
    </p>
  );
}

function Answer(props: {
  best: BestOffer<{ book: string; odds: number; win: number; tie: number }>;
  bet: string;
  market: number | null;
  /** Only one sportsbook has odds, so there's nothing to compare it with. */
  isAlone: boolean;
}) {
  const { bet, market } = props;
  const { offer, value, verdict } = props.best;
  const isOff = verdict === "consider" && isSuspicious(offer, market);
  const isBet = verdict === "consider" && !isOff;
  const place = `${offer.book} ${american(offer.odds)}`;
  // The sportsbooks' chance ignores ties, so compare it with the same thing.
  const gap = market === null ? 0 : offer.win / (1 - offer.tie) - market;
  return (
    <>
      <p
        className={`font-display text-2xl leading-tight font-semibold ${isBet ? "text-good" : "text-ink"}`}
      >
        {isBet ? `Take ${bet}` : isOff ? "Don't bet this yet" : "Skip this one"}
      </p>
      {isBet && (
        <p className="mt-1.5 flex items-center gap-2 text-ink">
          <BookBadge name={offer.book} />
          <span>
            {props.isAlone ? "At" : "Best at"} <strong className="font-semibold">{place}</strong>
          </span>
        </p>
      )}
      <p className="mt-1.5">
        {isBet
          ? `${money(value)} per $100 bet on average, if the model is right.`
          : isOff
            ? `The model likes ${bet} at ${place} far more than the sportsbook does, and that's usually a bad sign. Check that you typed the right stat, line and odds, then look for news that the player is hurt, back from injury or playing fewer minutes.`
            : verdict === "close"
            ? `The closest is ${bet} at ${place}, but it's too close to trust.`
            : `Nothing here pays enough. The least bad is ${bet} at ${place}.`}
      </p>
      <p className="mt-1">
        Model {percent(offer.win)}
        {market !== null && `, sportsbooks about ${percent(market)}`}.
      </p>
      {isBet && gap > BIG_GAP && (
        <p className="mt-1 text-ink">
          Big disagreement: check the latest news first. Sportsbooks may know something the model
          doesn&apos;t.
        </p>
      )}
    </>
  );
}

const readIds = (text = "") => text.split(",").filter(Boolean).map(Number);

function SaveButton(props: {
  pick: NewPick;
  bet: string;
  odds: number | null;
  lineup?: LineupChoice;
  disabled: boolean;
}) {
  const [state, setState] = useState<"ready" | "saving" | "saved">("ready");
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setState("saving");
    setError(null);
    try {
      await send("POST", "/v2/picks", {
        ...props.pick,
        americanOdds: props.odds,
        out: readIds(props.lineup?.out),
        playing: readIds(props.lineup?.playing),
      });
      setState("saved");
    } catch (problem) {
      setError((problem as Error).message);
      setState("ready");
    }
  }

  return (
    <div className="mt-3" aria-live="polite">
      {state === "saved" ? (
        <p className="py-2 text-ink">
          Saved. See it in{" "}
          <Link href="/picks/" className="underline">
            My picks
          </Link>
          .
        </p>
      ) : (
        <button
          type="button"
          onClick={save}
          disabled={props.disabled || state === "saving"}
          className="w-full rounded-md bg-raised px-3 py-2 font-medium text-ink hover:bg-track disabled:opacity-40"
        >
          Save {props.bet}
        </button>
      )}
      {error && (
        <p role="alert" className="mt-2 text-bad">
          {error}
        </p>
      )}
    </div>
  );
}
