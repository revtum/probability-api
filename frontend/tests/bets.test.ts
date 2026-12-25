import { expect, it } from "vitest";
import { betValue, lowestOdds, money, parseOdds } from "@/lib/bets";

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
