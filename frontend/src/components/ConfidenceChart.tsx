"use client";

import { useState } from "react";
import { percent, plural } from "@/lib/format";
import type { ConfidenceGroup } from "@/lib/types";

const TICKS = [1, 0.75, 0.5, 0.25, 0];
const label = (group: ConfidenceGroup) =>
  `${percent(group.confidenceFrom)}–${percent(group.confidenceTo)}`;

/** Bars show how often picks were right. The dark line is what the model expected. */
export function ConfidenceChart(props: { groups: ConfidenceGroup[]; countName?: "Games" | "Picks" }) {
  const { groups, countName = "Games" } = props;
  const [active, setActive] = useState<number | null>(null);
  return (
    <figure>
      <figcaption>
        <h2 className="text-lg font-semibold">Were confident picks right more often?</h2>
        <p className="mt-1 text-sm text-muted">
          Picks grouped by how confident the model was before the game. If a bar stops below its
          line, the model was too confident.
        </p>
        <ul className="mt-3 flex gap-5 text-sm text-muted">
          <li className="flex items-center gap-2">
            <span className="size-3 rounded-sm bg-pick" aria-hidden /> Actually right
          </li>
          <li className="flex items-center gap-2">
            <span className="h-0.5 w-4 bg-ink" aria-hidden /> Expected
          </li>
        </ul>
      </figcaption>

      <div className="mt-6 flex gap-3" aria-hidden>
        <div className="relative h-52 w-9 text-right text-xs text-muted tabular-nums">
          {TICKS.map((tick) => (
            <span
              key={tick}
              className="absolute right-0 translate-y-1/2"
              style={{ bottom: percent(tick) }}
            >
              {percent(tick)}
            </span>
          ))}
        </div>
        <div className="relative flex-1">
          <div className="absolute inset-x-0 top-0 h-52">
            {TICKS.map((tick) => (
              <div
                key={tick}
                className="absolute inset-x-0 border-t border-line"
                style={{ bottom: percent(tick) }}
              />
            ))}
          </div>
          <div className="relative flex">
            {groups.map((group, index) => (
              <div
                key={group.confidenceFrom}
                className="relative flex-1"
                onMouseEnter={() => setActive(index)}
                onMouseLeave={() => setActive(null)}
              >
                <div className="relative h-52">
                  <div
                    className="absolute bottom-0 left-1/2 w-6 -translate-x-1/2 rounded-t bg-pick"
                    style={{ height: percent(group.accuracy, 1) }}
                  />
                  <div
                    className="absolute left-1/2 h-0.5 w-10 -translate-x-1/2 bg-ink"
                    style={{ bottom: percent(group.averageConfidence, 1) }}
                  />
                </div>
                <p className="mt-2 text-center text-xs text-muted">{label(group)}</p>
                {active === index && (
                  <div className="absolute bottom-full left-1/2 z-10 mb-1 w-44 -translate-x-1/2 rounded-md border border-line bg-surface p-2.5 text-xs shadow-md">
                    <p className="font-semibold">{label(group)} confident</p>
                    <p>Right {percent(group.accuracy, 1)}</p>
                    <p>Expected {percent(group.averageConfidence, 1)}</p>
                    <p className="text-muted">{plural(group.games, countName === "Games" ? "game" : "pick")}</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>

      <table className="mt-6 w-full text-sm tabular-nums">
        <thead>
          <tr className="text-left text-muted">
            {["Confidence", "Right", "Expected", countName].map((name, index) => (
              <th key={name} className={`pb-2 font-normal ${index ? "text-right" : ""}`}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {groups.map((group) => (
            <tr key={group.confidenceFrom} className="border-t border-line">
              <td className="py-1.5">{label(group)}</td>
              <td className="text-right font-semibold">{percent(group.accuracy, 1)}</td>
              <td className="text-right">{percent(group.averageConfidence, 1)}</td>
              <td className="text-right">{group.games.toLocaleString("en-US")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
