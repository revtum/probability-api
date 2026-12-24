import type { Stat } from "./types";

export const STATS: Record<Stat, string> = {
  points: "Points",
  rebounds: "Rebounds",
  assists: "Assists",
  threes: "Threes made",
  steals: "Steals",
  blocks: "Blocks",
  turnovers: "Turnovers",
  fieldGoals: "Shots made",
  freeThrows: "Free throws made",
  pointsReboundsAssists: "Points + rebounds + assists",
  pointsRebounds: "Points + rebounds",
  pointsAssists: "Points + assists",
  reboundsAssists: "Rebounds + assists",
  stealsBlocks: "Steals + blocks",
};

/** The stat inside a sentence, such as "over 7.5 rebounds". */
export const statName = (stat: Stat) => STATS[stat].toLowerCase();
