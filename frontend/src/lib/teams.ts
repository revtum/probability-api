/** Each team's main color, dark enough for white text. */
const COLORS: Record<string, string> = {
  ATL: "#c8102e", BOS: "#007a33", BKN: "#2b2b2b", CHA: "#1d1160", CHI: "#ba0c2f", CLE: "#6f263d",
  DAL: "#00538c", DEN: "#0e2240", DET: "#1d42ba", GSW: "#1d428a", HOU: "#ba0c2f", IND: "#002d62",
  LAC: "#0c2340", LAL: "#552583", MEM: "#3d5a80", MIA: "#98002e", MIL: "#00471b", MIN: "#0c2340",
  NOP: "#0c2340", NYK: "#1d5fae", OKC: "#0072b5", ORL: "#0068a8", PHI: "#1552a8", PHX: "#1d1160",
  POR: "#c8102e", SAC: "#5a2d81", SAS: "#3a4045", TOR: "#ba0c2f", UTA: "#3e2680", WAS: "#002b5c",
};

export const teamColor = (abbreviation: string) => COLORS[abbreviation] ?? "#4a4a4a";
