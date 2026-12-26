import { expect, it } from "vitest";
import { bestOffer, betValue, isSuspicious, lowestOdds, marketChance, money, parseOdds } from "@/lib/bets";

it("reads American odds, and refuses impossible ones", () => {
  expect(["-110", "+150", "150", " −120 "].map(parseOdds)).toEqual([-110, 150, 150, -120]);
  expect(["", "50", "-99", "1.9", "abc"].map(parseOdds)).toEqual([null, null, null, null, null]);
});

it("works out the average profit from a $100 bet", () => {
  // Winning 60% at +100 makes 60 and loses 40.
  expect(betValue(0.6, 0, 100)).toBeCloseTo(20);
  expect(betValue(0.6, 0, -150)).toBeCloseTo(0);
  // A tie returns the money: win 50% at +100, lose 40%.
  expect(betValue(0.5, 0.1, 100)).toBeCloseTo(10);
});

it("finds the lowest odds that don't lose money", () => {
  expect(lowestOdds(0.6, 0)).toBe(-150);
  expect(lowestOdds(0.4, 0)).toBe(150);
  for (const win of [0.35, 0.5, 0.65, 0.8]) {
    expect(betValue(win, 0, lowestOdds(win, 0) as number)).toBeGreaterThan(-1e-6);
  }
  expect(money(-4)).toBe("-$4.00");
});

it("finds the best side and sportsbook, or says to skip", () => {
  const offer = (name: string, win: number, odds: number) => ({ name, win, tie: 0, odds });
  const best = (...offers: ReturnType<typeof offer>[]) => {
    const found = bestOffer(offers, 0.05);
    return found && [found.offer.name, found.verdict];
  };

  expect(best(offer("over", 0.3, -110), offer("under", 0.7, -110))).toEqual(["under", "consider"]);
  // The same bet pays more at the second site.
  expect(best(offer("A", 0.7, -120), offer("B", 0.7, 105))).toEqual(["B", "consider"]);
  // A better line can beat better odds.
  expect(best(offer("6.5", 0.6, 100), offer("7.5", 0.75, -115))).toEqual(["7.5", "consider"]);
  // 55% beats the 52.4% that -110 needs, but not with 5 points taken off.
  expect(best(offer("over", 0.55, -110))).toEqual(["over", "close"]);
  expect(best(offer("over", 0.5, -110), offer("under", 0.5, -110))?.[1]).toBe("skip");
  // The likelier side can still be the wrong one to take.
  expect(best(offer("over", 0.6, -400), offer("under", 0.4, 300))).toEqual(["under", "consider"]);
  expect(best()).toBeNull();
});

it("averages the sportsbooks' own chances without their margin", () => {
  expect(marketChance([[-110, -110]])).toBeCloseTo(0.5);
  // +130 and -160 are 43.5% and 61.5%, so 41.4% without the margin.
  expect(marketChance([[-110, -110], [130, -160]])).toBeCloseTo(0.457, 3);
  expect(marketChance([])).toBeNull();
});

it("doesn't trust a bet that sportsbooks see very differently", () => {
  // Over 22.5 for a player who averages 30, at -114. That's 53.3% to the sportsbook.
  expect(isSuspicious({ win: 0.9, tie: 0, odds: -114 }, null)).toBe(true);
  expect(isSuspicious({ win: 0.9, tie: 0, odds: -114 }, 0.5)).toBe(true);
  // -138 is 58%.
  expect(isSuspicious({ win: 0.66, tie: 0, odds: -138 }, null)).toBe(false);
  expect(isSuspicious({ win: 0.7, tie: 0, odds: 100 }, 0.48)).toBe(false);
});
