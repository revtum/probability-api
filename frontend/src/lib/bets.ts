/** Read American odds such as "-110", "+150" or "150". Null if they aren't possible. */
export function parseOdds(text: string): number | null {
  const clean = text.trim().replace("−", "-");
  if (!/^[+-]?\d{3,5}$/.test(clean)) return null;
  const odds = Number(clean);
  return Math.abs(odds) >= 100 ? odds : null;
}

/** Average profit from betting $100. A tie returns the stake. */
export function betValue(win: number, tie: number, odds: number): number {
  const profit = odds > 0 ? odds / 100 : 100 / -odds;
  return 100 * (win * profit - (1 - win - tie));
}

/** The lowest American odds that don't lose money on average. Null if none do. */
export function lowestOdds(win: number, tie: number): number | null {
  const lose = 1 - win - tie;
  if (win <= 0) return null;
  if (lose <= 0) return -10000;
  return win > lose ? -Math.floor((100 * win) / lose + 1e-9) : Math.ceil((100 * lose) / win - 1e-9);
}

/** Such as "+$12.50" or "-$4.00". */
export const money = (amount: number) =>
  `${amount < 0 ? "-" : "+"}$${Math.abs(amount).toFixed(2)}`;
