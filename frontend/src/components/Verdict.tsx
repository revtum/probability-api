import { money } from "@/lib/bets";
import type { BetVerdict } from "@/lib/types";

const WORDS: Record<BetVerdict, [string, string]> = {
  strong: ["Strongest kind", "text-good"],
  consider: ["Worth considering", "text-good"],
  close: ["Close call", "text-ink"],
  skip: ["Skip it", "text-bad"],
};

export function Verdict({ verdict, value }: { verdict: BetVerdict; value: number }) {
  const [word, style] = WORDS[verdict];
  return (
    <>
      <strong className={`font-semibold ${style}`}>{word}.</strong>{" "}
      <span className="tabular-nums">{money(value)}</span> per $100 bet on average, if the model is
      right.
      {verdict === "strong" && " The other sites' prices also say this one pays too much."}
    </>
  );
}
