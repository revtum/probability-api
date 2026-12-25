// The parts of the API's responses this site uses. Full guide: docs/api-v2.md

export type Side = "home" | "away";

export interface Season {
  year: number;
  label: string;
}

export interface TeamRef {
  id: number;
  name: string;
  shortName: string;
  abbreviation: string;
}

export interface MatchTeam extends TeamRef {
  score: number | null;
}

export interface Match {
  id: number;
  season: Season;
  gameDate: string;
  startsAt: string | null;
  home: MatchTeam;
  away: MatchTeam;
  winner: Side | null;
}

export interface Prediction {
  pick: Side;
  confidence: number;
  homeWinProbability: number;
  awayWinProbability: number;
  homeFairDecimalOdds: number;
  awayFairDecimalOdds: number;
  homeFairAmericanOdds: number;
  awayFairAmericanOdds: number;
  homeRating: number;
  awayRating: number;
  homeGamesUsed: number;
  awayGamesUsed: number;
}

export interface PlayerAbsence {
  playerName: string;
  status: "out" | "questionable";
  usualMinutes: number;
}

export interface PredictedMatch extends Match {
  prediction: Prediction;
  absences: Record<Side, PlayerAbsence[]>;
}

export interface CheckedMatch extends Match {
  prediction: Pick<
    Prediction,
    "pick" | "confidence" | "homeWinProbability" | "awayWinProbability"
  > & { wasCorrect: boolean };
}

export interface ConfidenceGroup {
  confidenceFrom: number;
  confidenceTo: number;
  games: number;
  correct: number;
  accuracy: number;
  averageConfidence: number;
}

export interface Performance {
  availableSeasons: Season[];
  gamesTested: number;
  correct: number;
  accuracy: number | null;
  homeTeamAccuracy: number | null;
  byConfidence: ConfidenceGroup[];
}

export interface Matchup {
  home: TeamRef;
  away: TeamRef;
  isNeutralVenue: boolean;
  prediction: Prediction;
  predictionBasis: { dataThrough: string; gamesUsed: number };
}

export type Stat =
  | "points"
  | "rebounds"
  | "assists"
  | "threes"
  | "steals"
  | "blocks"
  | "turnovers"
  | "fieldGoals"
  | "freeThrows"
  | "pointsReboundsAssists"
  | "pointsRebounds"
  | "pointsAssists"
  | "reboundsAssists"
  | "stealsBlocks";

export interface PlayerStat {
  stat: Stat;
  player: { id: number; name: string };
  match: { id: number; gameDate: string; startsAt: string | null };
  team: TeamRef;
  opponent: TeamRef;
  isHome: boolean;
  projection: number;
  seasonAverage: number;
  seasonGames: number;
  line: number;
  pick: "over" | "under";
  confidence: number;
  overProbability: number;
  underProbability: number;
}

export interface Reason {
  factor: "form" | "teammates" | "opponent" | "home" | "rest";
  /** 0.1 raises the projection by 10%. */
  effect: number;
}

export interface UpcomingPlayerStat extends PlayerStat {
  reasons: Reason[];
  recentMinutes: number | null;
  seasonMinutes: number | null;
  isQuestionable: boolean;
  likelyRange: { low: number; high: number };
  recentGames: number[];
}

export interface CheckedPlayerStat extends PlayerStat {
  actual: number;
  wasCorrect: boolean;
}

export interface StatLine {
  stat: Stat;
  line: number;
  pick: "over" | "under";
  overProbability: number;
  underProbability: number;
  tieProbability: number;
  projection: number;
}

export interface StatPerformance {
  stat: Stat;
  predictionsTested: number;
  correct: number;
  accuracy: number;
  simpleAccuracy: number;
  averageMiss: number;
  seasonAverageMiss: number;
  byConfidence: ConfidenceGroup[];
}

export interface StatsPerformance {
  stats: StatPerformance[];
}

export interface BestPlayerBet extends UpcomingPlayerStat {
  averageAloneProbability: number;
}

export interface LineupPlayer {
  player: { id: number; name: string };
  team: TeamRef;
  usualMinutes: number;
  status: "playing" | "questionable" | "out";
  missProbability: number;
}

export interface RosterPlayer extends LineupPlayer {
  matchId: number;
}

export interface DayRoster {
  gameDate: string;
  players: RosterPlayer[];
}

export interface GameLineup {
  match: PredictedMatch;
  homeWinProbabilityBefore: number;
  roster: LineupPlayer[];
  picks: (BestPlayerBet & { projectionBefore: number; isStrong: boolean })[];
}

export interface ValueBet {
  match: { id: number; gameDate: string; startsAt: string | null };
  player: { id: number; name: string } | null;
  team: TeamRef;
  opponent: TeamRef;
  isHome: boolean;
  stat: Stat | null;
  pick: "win" | "over" | "under";
  line: number | null;
  americanOdds: number;
  bookmaker: string;
  chance: number;
  marketChance: number | null;
  valuePer100: number;
  cautiousValuePer100: number;
  verdict: BetVerdict;
}

export type BetVerdict = "strong" | "consider" | "close" | "skip";

export interface SiteOdds {
  bookmaker: string;
  line: number | null;
  overOdds: number | null;
  underOdds: number | null;
  homeOdds: number | null;
  awayOdds: number | null;
}

export interface OddsComparison {
  bet: ValueBet;
  sites: SiteOdds[];
}

export interface BestBets {
  gameDate: string | null;
  availableDates: string[];
  dataUpdatedAt: string | null;
  injuryReportDate: string | null;
  oddsLoadedAt: string | null;
  cushion: number;
  valueBets: ValueBet[];
  winners: PredictedMatch[];
  players: BestPlayerBet[];
  playerRecord: {
    picks: number;
    correct: number;
    accuracy: number | null;
    averageConfidence: number | null;
  };
}

export interface NewPick {
  matchId: number;
  side: "home" | "away" | "over" | "under";
  playerId?: number;
  stat?: Stat;
  line?: number;
}

export type PickResult = "pending" | "won" | "lost" | "push" | "void";

export interface SavedPick {
  id: number;
  savedAt: string;
  match: { id: number; gameDate: string; startsAt: string | null };
  player: { id: number; name: string } | null;
  team: TeamRef;
  opponent: TeamRef;
  isHome: boolean;
  stat: Stat | null;
  pick: "win" | "over" | "under";
  line: number | null;
  americanOdds: number | null;
  chance: number;
  result: PickResult;
  actual: number | null;
  profitPer100: number | null;
}

export interface PickSummary {
  saved: number;
  pending: number;
  correct: number;
  wrong: number;
  accuracy: number | null;
  accuracyLow: number | null;
  accuracyHigh: number | null;
  expectedAccuracy: number | null;
  picksWithOdds: number;
  breakEvenAccuracy: number | null;
  accuracyWithOdds: number | null;
  profitPer100: number | null;
}

export interface PageMeta {
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export interface Item<T> {
  data: T;
}

export interface ItemList<T> {
  data: T[];
  meta: PageMeta;
}
