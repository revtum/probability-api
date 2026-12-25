"use client";

import Link from "next/link";
import { type ReactNode, useState } from "react";
import { send } from "@/lib/api";
import { betValue, lowestOdds, parseOdds } from "@/lib/bets";
import { american } from "@/lib/format";
import type { NewPick } from "@/lib/types";
import type { LineupChoice } from "@/lib/useLine";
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

/** Type in the odds on offer to see whether they pay enough for the risk, and save the pick
 * to see later whether it was right. */
export function OddsCheck(props: {
  label: string;
  win: number;
  tie: number;
  cushion: number;
  pick: NewPick;
  lineup?: LineupChoice;
}) {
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
      <SaveButton
        // The key starts again when anything about the pick changes.
        key={JSON.stringify([props.pick, props.lineup, odds])}
        pick={props.pick}
        odds={odds}
        lineup={props.lineup}
        disabled={text !== "" && odds === null}
      />
    </>
  );
}

const readIds = (text = "") => text.split(",").filter(Boolean).map(Number);

function SaveButton(props: {
  pick: NewPick;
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
          className="w-full rounded-md bg-ink px-3 py-2 font-medium text-page disabled:opacity-40"
        >
          Save this pick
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
