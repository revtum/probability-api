import { percent } from "@/lib/format";
import type { Side } from "@/lib/types";

/** Both teams' chances as one split bar. The pick is blue, the other team gray. */
export function ChanceBar(props: {
  pick: Side;
  away: { name: string; chance: number };
  home: { name: string; chance: number };
}) {
  const color = (side: Side) => (props.pick === side ? "bg-pick" : "bg-track");
  return (
    <div>
      <div className="flex justify-between gap-4 text-sm">
        {(["away", "home"] as const).map((side) => (
          <span key={side} className={props.pick === side ? "font-semibold" : "text-muted"}>
            {props[side].name} {percent(props[side].chance, 1)}
          </span>
        ))}
      </div>
      <div className="mt-1.5 flex h-2 gap-0.5" aria-hidden>
        <div
          className={`rounded-l ${color("away")}`}
          style={{ width: percent(props.away.chance, 1) }}
        />
        <div className={`flex-1 rounded-r ${color("home")}`} />
      </div>
    </div>
  );
}
