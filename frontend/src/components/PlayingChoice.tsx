import type { Mark } from "@/lib/useMarks";
import type { LineupPlayer } from "@/lib/types";

/** In and Out buttons for one player. */
export function PlayingChoice(props: {
  name: string;
  status: LineupPlayer["status"];
  onChoose: (choice: Mark["choice"]) => void;
}) {
  return (
    <div
      role="group"
      aria-label={props.name}
      className="flex shrink-0 rounded-md border border-line p-0.5 text-sm"
    >
      {(["playing", "out"] as const).map((choice) => (
        <button
          key={choice}
          type="button"
          aria-pressed={props.status === choice}
          onClick={() => props.onChoose(choice)}
          className={`rounded px-2.5 py-1 font-medium text-muted hover:text-ink ${choice === "out" ? "aria-pressed:bg-bad aria-pressed:text-page" : "aria-pressed:bg-raised aria-pressed:text-ink"}`}
        >
          {choice === "out" ? "Out" : "In"}
        </button>
      ))}
    </div>
  );
}
