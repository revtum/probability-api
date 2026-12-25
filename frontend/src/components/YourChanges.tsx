import type { Mark } from "@/lib/useMarks";

/** Says which players you marked, so changed picks are never a surprise. */
export function YourChanges({ marks, onClear }: { marks: Mark[]; onClear: () => void }) {
  if (marks.length === 0) return null;
  const names = (choice: Mark["choice"]) =>
    marks
      .filter((mark) => mark.choice === choice)
      .map((mark) => mark.name)
      .join(", ");
  const out = names("out");
  const playing = names("playing");
  return (
    <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-4 py-3">
      <p>
        <strong className="font-semibold">Using your changes.</strong>
        {out && ` Out: ${out}.`}
        {playing && ` Playing: ${playing}.`}
      </p>
      <button
        type="button"
        onClick={onClear}
        className="rounded-md bg-raised px-3 py-2 text-sm font-medium hover:bg-track"
      >
        Reset to injury report
      </button>
    </div>
  );
}
