"use client";

import { type ReactNode, useState } from "react";
import { betValue, lowestOdds, parseOdds } from "@/lib/bets";
import { american } from "@/lib/format";
import { Verdict } from "./Verdict";

export const SMALL_INPUT =
  "h-[38px] w-24 rounded-md border border-line bg-page px-3 text-right text-ink tabular-nums";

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

/** Type in the odds on offer to see whether they pay enough for the risk. */
export function OddsCheck(props: { label: string; win: number; tie: number; cushion: number }) {
  const [text, setText] = useState("");
  const odds = parseOdds(text);
  const cautiousWin = Math.max(props.win - props.cushion, 0);
  const lowest = lowestOdds(cautiousWin, props.tie);
  const value = odds === null ? 0 : betValue(props.win, props.tie, odds);
  const cautious = odds === null ? 0 : betValue(cautiousWin, props.tie, odds);
  return (
    <>
      <label className="flex items-center justify-between gap-3">
        Sportsbook&apos;s odds
        <input
          type="text"
          placeholder="-110"
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label={props.label}
          aria-invalid={text !== "" && odds === null}
          className={SMALL_INPUT}
        />
      </label>
      <p aria-live="polite" className="mt-2">
        {text === "" && lowest !== null && (
          <>
            Look for <strong className="font-semibold text-ink">{american(lowest)}</strong> or
            better.
          </>
        )}
        {text !== "" && odds === null && "Use American odds, such as -110 or +150."}
        {odds !== null && (
          <span className="text-ink">
            <Verdict
              verdict={cautious > 0 ? "consider" : value > 0 ? "close" : "skip"}
              value={value}
            />
          </span>
        )}
      </p>
    </>
  );
}
