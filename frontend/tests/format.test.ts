import { describe, expect, it } from "vitest";
import { buildUrl } from "@/lib/api";
import { american, day, easternDate, groupFor, percent, plural } from "@/lib/format";
import type { ConfidenceGroup } from "@/lib/types";

const group = (from: number, to: number): ConfidenceGroup => ({
  confidenceFrom: from,
  confidenceTo: to,
  games: 10,
  correct: 6,
  accuracy: 0.6,
  averageConfidence: 0.6,
});

describe("format", () => {
  it("shows percentages, odds and counts", () => {
    expect(percent(0.6693, 1)).toBe("66.9%");
    expect(american(153)).toBe("+153");
    expect(american(-153)).toBe("-153");
    expect(plural(1, "game")).toBe("1 game");
    expect(plural(1775, "game")).toBe("1,775 games");
  });

  it("keeps the match day the same in every time zone", () => {
    expect(day("2026-12-25")).toBe("Fri, Dec 25, 2026");
  });

  it("uses the New York date, which is a day behind UTC late in the evening", () => {
    const lateEvening = new Date("2026-12-31T03:00:00Z"); // 10 PM on the 30th in New York
    expect(easternDate(0, lateEvening)).toBe("2026-12-30");
    expect(easternDate(2, lateEvening)).toBe("2027-01-01");
  });

  it("finds the past picks with similar confidence", () => {
    const groups = [group(0.5, 0.6), group(0.6, 0.7), group(0.9, 1)];
    expect(groupFor(0.6, groups)).toBe(groups[1]);
    expect(groupFor(1, groups)).toBe(groups[2]);
    expect(groupFor(0.75, groups)).toBeUndefined();
  });

  it("leaves empty parameters out of addresses", () => {
    expect(buildUrl("/x", { season: "", teamId: null, page: 1, neutralVenue: false })).toBe(
      "/x?page=1&neutralVenue=false",
    );
  });
});
