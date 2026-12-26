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

/** One side of a bet at one sportsbook. win and tie are the model's chances. */
export interface Offer {
  odds: number;
  win: number;
  tie: number;
}

export interface BestOffer<T> {
  offer: T;
  /** Average profit per $100 if the model is right. */
  value: number;
  /** The same rules as verdict() in app/calculations/best_bets.py. */
  verdict: "consider" | "close" | "skip";
}

/** The offer that pays best, across every side, line and sportsbook. Null without offers.
 * The cushion is taken off the model's chance, because it's a little too sure of itself. */
export function bestOffer<T extends Offer>(offers: T[], cushion: number): BestOffer<T> | null {
  const [best] = offers
    .map((offer) => ({
      offer,
      value: betValue(offer.win, offer.tie, offer.odds),
      cautious: betValue(Math.max(offer.win - cushion, 0), offer.tie, offer.odds),
    }))
    .sort((a, b) => b.cautious - a.cautious);
  if (!best) return null;
  const { offer, value, cautious } = best;
  return { offer, value, verdict: cautious > 0 ? "consider" : value > 0 ? "close" : "skip" };
}

const implied = (odds: number) => (odds > 0 ? 100 / (odds + 100) : -odds / (100 - odds));

/** Past this, a mistake or missing news is more likely than a great bet. A choice made for
 * safety, not learned from results. */
const SUSPICIOUS_GAP = 0.25;

/** Whether the model is so far above the sportsbooks that the bet shouldn't be trusted.
 * Without both sides' odds, the odds themselves say the most a sportsbook could think. */
export function isSuspicious(offer: Offer, market: number | null): boolean {
  return offer.win / (1 - offer.tie) - (market ?? implied(offer.odds)) > SUSPICIOUS_GAP;
}

/** What sportsbooks think a side's chance is, on average and without their margin. Each pair
 * is one sportsbook's odds for that side and the other one. Null without pairs. */
export function marketChance(pairs: [side: number, other: number][]): number | null {
  if (pairs.length === 0) return null;
  const chances = pairs.map(
    ([side, other]) => implied(side) / (implied(side) + implied(other)),
  );
  return chances.reduce((sum, chance) => sum + chance, 0) / chances.length;
}

/** Such as "+$12.50" or "-$4.00". */
export const money = (amount: number) =>
  `${amount < 0 ? "-" : "+"}$${Math.abs(amount).toFixed(2)}`;
