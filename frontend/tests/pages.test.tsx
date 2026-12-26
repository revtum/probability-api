import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import GamePage from "@/app/game/page";
import MatchupPage from "@/app/matchup/page";
import TodayPage from "@/app/page";
import PicksPage from "@/app/picks/page";
import PlayersPage from "@/app/players/page";
import ResultsPage from "@/app/results/page";
import { BookBadge } from "@/components/BookBadge";
// Real responses saved from the API, so these tests fail if the two sides stop matching.
import examples from "../../app/routes/v2/examples.json";

let requests: URL[];
let failing: boolean;
let sent: { method: string; path: string; body: unknown }[];

const ANSWERS: Record<string, unknown> = {
  "/v2/predictions/upcoming": examples.upcoming,
  "/v2/predictions/performance": examples.performance,
  "/v2/predictions/history": {
    ...examples.history,
    meta: { page: 1, pageSize: 20, totalItems: 45, totalPages: 3 },
  },
  "/v2/predictions/matchup": examples.matchup,
  "/v2/teams": examples.teams,
  "/v2/picks": examples.picks,
  "/v2/picks/summary": examples.pickSummary,
  "/v2/predictions/player-stats": examples.playerStats,
  "/v2/predictions/best-bets": examples.bestBets,
  "/v2/predictions/player-stats/line": examples.statLine,
  "/v2/predictions/player-stats/lineup": examples.lineup,
  "/v2/predictions/player-stats/roster": examples.roster,
  "/v2/predictions/player-stats/history": examples.statsHistory,
  "/v2/predictions/player-stats/performance": examples.statsPerformance,
};

beforeEach(() => {
  requests = [];
  failing = false;
  sent = [];
  window.localStorage.clear();
  vi.stubGlobal("fetch", async (address: string, options?: RequestInit) => {
    const url = new URL(address, "http://test");
    if (options?.method) {
      const body = options.body ? JSON.parse(String(options.body)) : null;
      sent.push({ method: options.method, path: url.pathname, body });
      return options.method === "DELETE"
        ? new Response(null, { status: 204 })
        : Response.json(examples.savedPick, { status: 201 });
    }
    requests.push(url);
    if (failing) throw new TypeError("Failed to fetch");
    return Response.json(ANSWERS[url.pathname]);
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const heading = (pick: string, line: number) =>
  `${pick === "over" ? "Over" : "Under"} ${line}`;
const lastRequest = (path: string) => requests.filter((url) => url.pathname === path).at(-1);

it("shows the day's best picks and its games", async () => {
  render(<TodayPage />);
  const { gameDate, players } = examples.bestBets.data;
  const [match] = examples.upcoming.data;
  const picked = match.prediction.pick === "home" ? match.home : match.away;

  expect(await screen.findByRole("heading", { name: players[0].player.name })).toBeTruthy();
  expect(screen.getByText(`${(players[0].confidence * 100).toFixed(0)}%`)).toBeTruthy();
  expect(await screen.findByRole("button", { name: `Save the ${picked.shortName}`, hidden: true })).toBeTruthy();
  const query = lastRequest("/v2/predictions/upcoming")?.searchParams;
  expect([query?.get("dateFrom"), query?.get("dateTo")]).toEqual([gameDate, gameDate]);
});

it("explains when the API is off, and can try again", async () => {
  failing = true;
  render(<TodayPage />);
  expect(await screen.findByText(/Can't reach the API/)).toBeTruthy();

  failing = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Best player picks")).toBeTruthy();
});

it("shows accuracy and past predictions", async () => {
  render(<ResultsPage />);
  const { accuracy } = examples.performance.data;
  const outcome = examples.history.data[0].prediction.wasCorrect ? "Right" : "Wrong";

  expect(await screen.findByText(`${(accuracy * 100).toFixed(1)}%`)).toBeTruthy();
  expect(await screen.findByRole("cell", { name: outcome })).toBeTruthy();
});

it("goes back to page 1 when a filter changes", async () => {
  render(<ResultsPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Next" }));
  expect(lastRequest("/v2/predictions/history")?.searchParams.get("page")).toBe("2");

  await userEvent.click(screen.getByRole("button", { name: "Wrong" }));
  const query = lastRequest("/v2/predictions/history")?.searchParams;
  expect([query?.get("page"), query?.get("result")]).toEqual(["1", "wrong"]);
});

it("asks for a matchup only after two teams are chosen", async () => {
  render(<MatchupPage />);
  const [first, second] = examples.teams.data;
  await screen.findAllByRole("option", { name: first.name });

  await userEvent.selectOptions(screen.getByLabelText("Away team"), first.name);
  expect(lastRequest("/v2/predictions/matchup")).toBeUndefined();

  await userEvent.selectOptions(screen.getByLabelText("Home team"), second.name);
  expect(await screen.findByText(/chance that/)).toBeTruthy();
  const query = lastRequest("/v2/predictions/matchup")?.searchParams;
  expect(query?.get("awayTeamId")).toBe(String(first.id));
  expect(query?.get("homeTeamId")).toBe(String(second.id));
});

it("names important players who are out or questionable", async () => {
  const [match] = examples.upcoming.data;
  const player = (playerName: string, status: string, usualMinutes: number) => ({
    playerName,
    status,
    usualMinutes,
  });
  const absences = {
    home: [player("Big Star", "out", 35), player("Deep Bench", "out", 6)],
    away: [player("Maybe Playing", "questionable", 28)],
  };
  ANSWERS["/v2/predictions/upcoming"] = { ...examples.upcoming, data: [{ ...match, absences }] };
  render(<TodayPage />);

  expect(await screen.findByText(/Big Star out/)).toBeTruthy();
  expect(screen.getByText(/Maybe Playing questionable/)).toBeTruthy();
  expect(screen.queryByText(/Deep Bench/)).toBeNull();
  ANSWERS["/v2/predictions/upcoming"] = examples.upcoming;
});

it("shows a player's pick, then checks a line typed by the user", async () => {
  render(<PlayersPage />);
  const [item] = examples.playerStats.data;
  const name = `FanDuel line for ${item.player.name} points`;
  const input = await screen.findByLabelText(name);
  const card = input.closest("li")!;
  expect(within(card).getByText(heading(item.pick, item.line))).toBeTruthy();
  expect(lastRequest("/v2/predictions/player-stats/line")).toBeUndefined();
  expect(await within(card).findByText(/Past picks like this/)).toBeTruthy();

  await userEvent.clear(input);
  expect(within(card).getByText(/Use a line from/)).toBeTruthy();

  const { line, pick, overProbability, underProbability } = examples.statLine.data;
  await userEvent.type(input, String(line));
  const chance = Math.max(overProbability, underProbability);
  const leaning = `leans ${pick} ${line} (${(chance * 100).toFixed(0)}%)`;
  await waitFor(() => expect(card.textContent).toContain(leaning));
  const query = lastRequest("/v2/predictions/player-stats/line")?.searchParams;
  expect([query?.get("playerId"), query?.get("line")]).toEqual([
    String(item.player.id),
    String(line),
  ]);
});

it("searches for a player and shows past picks", async () => {
  render(<PlayersPage />);
  await userEvent.type(screen.getByLabelText("Player name"), "luka");
  await userEvent.click(screen.getByRole("button", { name: "Past results" }));

  const [item] = examples.statsHistory.data;
  expect(await screen.findByText(item.player.name)).toBeTruthy();
  expect(lastRequest("/v2/predictions/player-stats/history")?.searchParams.get("player")).toBe(
    "luka",
  );
});

it("changes the stat, and compares every stat", async () => {
  render(<PlayersPage />);
  const asked = () => lastRequest("/v2/predictions/player-stats")?.searchParams.get("stat");
  expect(asked()).toBe("points");
  await userEvent.selectOptions(screen.getByLabelText("Stat"), "Rebounds");
  expect(asked()).toBe("rebounds");

  await userEvent.selectOptions(screen.getByLabelText("Stat"), "All stats");
  expect(asked()).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Past results" }));
  expect(await screen.findByText("How good is each stat?")).toBeTruthy();
});

it("says which side to take and where, or to skip", async () => {
  render(<TodayPage />);
  const [bet] = examples.bestBets.data.players;
  const [favourite, other] = bet.pick === "over" ? ["Over", "Under"] : ["Under", "Over"];
  const box = (book: string, side: string) =>
    screen.findByLabelText(new RegExp(`^${book} ${side} odds for ${bet.player.name}`));
  const card = (await box("FanDuel", "Over")).closest("li")!;
  expect(within(card).getByText(/The model leans/)).toBeTruthy();

  await userEvent.type(await box("FanDuel", favourite), "-110");
  await userEvent.type(await box("FanDuel", other), "-110");
  await userEvent.type(await box("DraftKings", favourite), "+105");
  expect(within(card).getByText(`Take ${bet.pick} ${bet.line}`)).toBeTruthy();
  expect(within(card).getByText("DraftKings +105")).toBeTruthy();
  expect(within(card).getByText(/sportsbooks about 50%/)).toBeTruthy();

  for (const book of ["FanDuel", "DraftKings"]) {
    await userEvent.clear(await box(book, favourite));
    await userEvent.type(await box(book, favourite), "-5000");
  }
  expect(within(card).getByText("Skip this one")).toBeTruthy();
});

it("holds back when a sportsbook sees a bet very differently", async () => {
  const [bet] = examples.bestBets.data.players;
  const sure = { overProbability: 0.1, underProbability: 0.9, confidence: 0.9, pick: "under" };
  ANSWERS["/v2/predictions/best-bets"] = {
    data: { ...examples.bestBets.data, players: [{ ...bet, ...sure }] },
  };
  render(<TodayPage />);
  const box = await screen.findByLabelText(
    new RegExp(`^FanDuel Under odds for ${bet.player.name}`),
  );
  await userEvent.type(box, "-114");
  const card = box.closest("li")!;
  expect(within(card).getByText("Don't bet this yet")).toBeTruthy();
  expect(within(card).queryByText(/^Take/)).toBeNull();
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("adds a sportsbook, and can change which one a row is", async () => {
  render(<TodayPage />);
  const [bet] = examples.bestBets.data.players;
  const find = (label: string) => new RegExp(`^${label} for ${bet.player.name}`);
  const card = (await screen.findByLabelText(find("Sportsbook 1"))).closest("li")!;

  await userEvent.click(within(card).getByRole("button", { name: "Add a sportsbook" }));
  expect(within(card).getByLabelText(find("BetMGM Over odds"))).toBeTruthy();
  await userEvent.selectOptions(within(card).getByLabelText(find("Sportsbook 3")), "Caesars");
  expect(within(card).getByLabelText(find("Caesars Over odds"))).toBeTruthy();
});

it("fills in every site's line and odds when they're loaded", async () => {
  const [bet] = examples.bestBets.data.players;
  const site = (bookmaker: string, overOdds: number, underOdds: number) => ({
    bookmaker,
    line: bet.line,
    overOdds,
    underOdds,
    homeOdds: null,
    awayOdds: null,
  });
  const loaded = {
    ...bet,
    americanOdds: -145,
    bookmaker: "FanDuel",
    chance: 0.7,
    marketChance: null,
    valuePer100: 1,
    cautiousValuePer100: 1,
    verdict: "consider",
  };
  const sites = ["FanDuel", "DraftKings", "BetMGM", "Caesars"].map((name, index) =>
    site(name, 115 + index, -145 - index),
  );
  ANSWERS["/v2/predictions/best-bets/compare"] = { data: [{ bet: loaded, sites }] };
  ANSWERS["/v2/predictions/best-bets"] = {
    data: { ...examples.bestBets.data, oddsLoadedAt: "2026-12-25T15:00:00Z" },
  };
  render(<TodayPage />);

  const box = (label: string) =>
    screen.getByLabelText<HTMLInputElement>(new RegExp(`^${label} odds for ${bet.player.name}`));
  await waitFor(() => expect(box("BetMGM Over").value).toBe("+117"));
  expect(box("FanDuel Under").value).toBe("-145");
  await userEvent.click(screen.getByRole("button", { name: "Show all 4 sportsbook lines" }));
  expect(box("Caesars Under").value).toBe("-148");
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("lists bets at real sportsbook odds, and warns about big disagreements", async () => {
  const [bet] = examples.bestBets.data.players;
  const valueBet = {
    ...bet,
    americanOdds: 120,
    bookmaker: "Test Book",
    chance: 0.7,
    marketChance: 0.45,
    valuePer100: 54,
    cautiousValuePer100: 43,
    verdict: "strong",
  };
  const skipped = { ...valueBet, player: { id: 0, name: "Skip Him" }, verdict: "skip" };
  const site = { bookmaker: "Other Book", line: 9.5, overOdds: 105, underOdds: null, homeOdds: null, awayOdds: null };
  ANSWERS["/v2/predictions/best-bets/compare"] = {
    data: [valueBet, skipped].map((item) => ({ bet: item, sites: [site] })),
  };
  const loaded = { oddsLoadedAt: "2026-12-25T15:00:00Z", valueBets: [valueBet] };
  ANSWERS["/v2/predictions/best-bets"] = { data: { ...examples.bestBets.data, ...loaded } };
  render(<TodayPage />);

  expect((await screen.findAllByText("+120")).length).toBeGreaterThan(0);
  expect(screen.getAllByText(/Test Book/).length).toBeGreaterThan(0);
  expect((await screen.findAllByText("Other Book")).length).toBeGreaterThan(0);
  expect(screen.queryByText("Skip Him")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Skips too" }));
  expect(screen.getByText("Skip Him")).toBeTruthy();
  expect(screen.getByText(/Big disagreement/)).toBeTruthy();
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("redoes a game's picks when a player is marked out", async () => {
  const { match } = examples.lineup.data;
  // Marks are forgotten after the game, so these tests need one that's always ahead.
  ANSWERS["/v2/predictions/player-stats/lineup"] = {
    data: { ...examples.lineup.data, match: { ...match, gameDate: "2099-01-01" } },
  };
  window.history.replaceState(null, "", `/game/?id=${match.id}`);
  render(<GamePage />);
  const [first] = examples.lineup.data.roster;
  const buttons = await screen.findByRole("group", { name: first.player.name });
  const asked = () => lastRequest("/v2/predictions/player-stats/lineup")?.searchParams;
  expect([asked()?.get("matchId"), asked()?.get("out")]).toEqual([String(match.id), null]);

  await userEvent.click(within(buttons).getByRole("button", { name: "Out" }));
  expect(asked()?.get("out")).toBe(String(first.player.id));

  await userEvent.click(await screen.findByRole("button", { name: "Reset to injury report" }));
  expect(asked()?.get("out")).toBeNull();
  ANSWERS["/v2/predictions/player-stats/lineup"] = examples.lineup;
});

it("shows how a projection changed", async () => {
  const [pick] = examples.lineup.data.picks;
  const changed = { ...pick, projection: 21.4, projectionBefore: 18.5, isStrong: true };
  ANSWERS["/v2/predictions/player-stats/lineup"] = {
    data: { ...examples.lineup.data, picks: [changed] },
  };
  window.history.replaceState(null, "", "/game/?id=7");
  render(<GamePage />);

  expect(await screen.findByText(/Was 18.5 before your changes/)).toBeTruthy();
  ANSWERS["/v2/predictions/player-stats/lineup"] = examples.lineup;
});

it("saves a pick with the line and odds that were typed", async () => {
  render(<TodayPage />);
  const [bet] = examples.bestBets.data.players.toSorted((a, b) => b.confidence - a.confidence);
  const side = bet.pick === "over" ? "Over" : "Under";
  const name = new RegExp(`^FanDuel ${side} odds for ${bet.player.name}`);
  await userEvent.type(await screen.findByLabelText(name), "-115");
  const card = screen.getByLabelText(name).closest("li")!;
  await userEvent.click(within(card).getByRole("button", { name: `Save ${bet.pick} ${bet.line}` }));

  expect(await within(card).findByText(/Saved. See it in/)).toBeTruthy();
  expect(sent).toEqual([
    {
      method: "POST",
      path: "/v2/picks",
      body: {
        matchId: bet.match.id,
        side: bet.pick,
        playerId: bet.player.id,
        stat: bet.stat,
        line: bet.line,
        americanOdds: -115,
        out: [],
        playing: [],
      },
    },
  ]);
});

it("shows a small record as too early to tell, and deletes a pick", async () => {
  const [pick] = examples.picks.data;
  const won = { ...pick, result: "won", actual: 40, profitPer100: 90.91 };
  ANSWERS["/v2/picks"] = { ...examples.picks, data: [won] };
  ANSWERS["/v2/picks/summary"] = {
    data: {
      ...examples.pickSummary.data,
      pending: 0,
      correct: 1,
      accuracy: 1,
      accuracyLow: 0.2065,
      accuracyHigh: 1,
      expectedAccuracy: 0.6,
      picksWithOdds: 1,
      breakEvenAccuracy: 0.5238,
      accuracyWithOdds: 1,
      profitPer100: 90.91,
    },
  };
  vi.stubGlobal("confirm", () => true);
  render(<PicksPage />);

  expect(await screen.findByText(/Too early to tell/)).toBeTruthy();
  expect(await screen.findByText("✓ Right")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: /^Delete/ }));
  expect(sent).toEqual([{ method: "DELETE", path: `/v2/picks/${pick.id}`, body: null }]);
  ANSWERS["/v2/picks"] = examples.picks;
  ANSWERS["/v2/picks/summary"] = examples.pickSummary;
});

it("remembers who you marked, and uses it on the front page", async () => {
  const { roster, match } = examples.lineup.data;
  const gameDate = "2099-01-01";
  ANSWERS["/v2/predictions/player-stats/lineup"] = {
    data: { ...examples.lineup.data, match: { ...match, gameDate } },
  };
  ANSWERS["/v2/predictions/best-bets"] = { data: { ...examples.bestBets.data, gameDate } };
  window.history.replaceState(null, "", `/game/?id=${match.id}`);
  render(<GamePage />);
  const player = roster[0].player;
  const buttons = await screen.findByRole("group", { name: player.name });
  await userEvent.click(within(buttons).getByRole("button", { name: "Out" }));
  cleanup();

  render(<TodayPage />);
  expect(await screen.findByText(new RegExp(`Out: ${player.name}`))).toBeTruthy();
  const asked = (path: string) => lastRequest(path)?.searchParams.get("out");
  await waitFor(() => {
    expect(asked("/v2/predictions/best-bets")).toBe(String(player.id));
    expect(asked("/v2/predictions/upcoming")).toBe(String(player.id));
  });

  await userEvent.click(screen.getByRole("button", { name: "Reset to injury report" }));
  expect(asked("/v2/predictions/best-bets")).toBeNull();
  expect(screen.queryByText(/Using your changes/)).toBeNull();
  ANSWERS["/v2/predictions/player-stats/lineup"] = examples.lineup;
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("forgets marks once their game is over", async () => {
  const old = { playerId: 5, name: "Old Mark", matchId: 1, gameDate: "2020-01-01", choice: "out" };
  window.localStorage.setItem("marks", JSON.stringify([old]));
  const gameDate = "2020-01-01";
  ANSWERS["/v2/predictions/best-bets"] = { data: { ...examples.bestBets.data, gameDate } };
  render(<TodayPage />);

  await screen.findByText("Best player picks");
  expect(screen.queryByText(/Old Mark/)).toBeNull();
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("marks injury news on the front page, for anyone playing that day", async () => {
  const gameDate = "2099-01-01";
  const [doubtful, regular] = examples.roster.data.players;
  ANSWERS["/v2/predictions/best-bets"] = { data: { ...examples.bestBets.data, gameDate } };
  ANSWERS["/v2/predictions/player-stats/roster"] = {
    data: {
      gameDate,
      players: [
        { ...doubtful, status: "questionable", missProbability: 0.5, usualMinutes: 30 },
        { ...regular, status: "playing", missProbability: 0 },
      ],
    },
  };
  render(<TodayPage />);
  const asked = () => lastRequest("/v2/predictions/best-bets")?.searchParams;

  const inDoubt = await screen.findByRole("group", { name: doubtful.player.name });
  await userEvent.click(within(inDoubt).getByRole("button", { name: "In" }));
  expect(asked()?.get("playing")).toBe(String(doubtful.player.id));

  // Others only show up in a search.
  expect(screen.queryByRole("group", { name: regular.player.name })).toBeNull();
  await userEvent.type(screen.getByLabelText("Find a player"), regular.player.name.toUpperCase());
  const found = await screen.findByRole("group", { name: regular.player.name });
  await userEvent.click(within(found).getByRole("button", { name: "Out" }));
  expect(asked()?.get("out")).toBe(String(regular.player.id));
  ANSWERS["/v2/predictions/player-stats/roster"] = examples.roster;
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("takes a player out straight from a pick", async () => {
  const gameDate = "2099-01-01";
  const [bet] = examples.bestBets.data.players;
  const players = [{ ...bet, match: { ...bet.match, gameDate } }];
  ANSWERS["/v2/predictions/best-bets"] = {
    data: { ...examples.bestBets.data, gameDate, players },
  };
  render(<TodayPage />);
  await userEvent.click(
    await screen.findByRole("button", { name: `${bet.player.name} is out` }),
  );
  expect(lastRequest("/v2/predictions/best-bets")?.searchParams.get("out")).toBe(
    String(bet.player.id),
  );
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("checks for new data while a page stays open", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    render(<TodayPage />);
    await screen.findByText("Best player picks");
    const count = () =>
      requests.filter((url) => url.pathname === "/v2/predictions/best-bets").length;
    const before = count();
    fireEvent.focus(window);
    expect(count()).toBe(before);

    failing = true;
    await vi.advanceTimersByTimeAsync(5 * 60_000);
    expect(count()).toBe(before + 1);
    // A failed check leaves the picks on the page.
    expect(screen.getByText("Best player picks")).toBeTruthy();

    failing = false;
    await vi.advanceTimersByTimeAsync(2 * 60_000);
    fireEvent.focus(window);
    expect(count()).toBe(before + 2);
  } finally {
    vi.useRealTimers();
  }
});

it("starts with popular bets, and remembers another choice", async () => {
  render(<TodayPage />);
  const asked = () => lastRequest("/v2/predictions/best-bets")?.searchParams.get("bets");
  await screen.findByText("Best player picks");
  expect(asked()).toBe("popular");
  await userEvent.click(screen.getByRole("button", { name: "All stats" }));
  expect(asked()).toBe("all");
  cleanup();

  render(<TodayPage />);
  await screen.findByText("Best player picks");
  expect(asked()).toBe("all");
});

it("swaps a pick the sportsbook doesn't have, and can bring it back", async () => {
  const gameDate = "2099-01-01";
  const [bet] = examples.bestBets.data.players;
  const player = { ...bet, match: { ...bet.match, gameDate } };
  ANSWERS["/v2/predictions/best-bets"] = {
    data: { ...examples.bestBets.data, gameDate, players: [player] },
  };
  render(<TodayPage />);
  const asked = () => lastRequest("/v2/predictions/best-bets")?.searchParams.get("hide");
  await userEvent.click(
    await screen.findByRole("button", { name: "My sportsbook doesn't have this" }),
  );
  expect(asked()).toBe(`${bet.player.id}:${bet.stat}`);

  await userEvent.click(screen.getByRole("button", { name: "Bring back 1 hidden pick" }));
  expect(asked()).toBeNull();
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("explains a projection in plain words", async () => {
  const [bet] = examples.bestBets.data.players;
  const explained = {
    ...bet,
    projection: 15,
    seasonAverage: 20,
    recentMinutes: 25,
    seasonMinutes: 32,
    reasons: [
      { factor: "form", effect: -0.21 },
      { factor: "teammates", effect: 0.05 },
      { factor: "opponent", effect: -0.04 },
      { factor: "rest", effect: -0.02 },
    ],
  };
  ANSWERS["/v2/predictions/best-bets"] = {
    data: { ...examples.bestBets.data, players: [explained] },
  };
  render(<TodayPage />);

  expect(await screen.findByText("Why 15.0 and not 20.0")).toBeTruthy();
  expect(screen.getByText(/Recent form and role \(25 minutes lately, usually 32\)/)).toBeTruthy();
  expect(screen.getByText("−21%")).toBeTruthy();
  expect(screen.getByText("More teammates out than usual")).toBeTruthy();
  expect(screen.queryByText("Rest and schedule")).toBeNull();
  ANSWERS["/v2/predictions/best-bets"] = examples.bestBets;
});

it("shows a sportsbook's logo, or a badge if the logo is missing", () => {
  const { container } = render(<BookBadge name="FanDuel" />);
  const logo = container.querySelector("img")!;
  expect(logo.getAttribute("src")).toBe("/sportsbooks/fanduel.png");

  fireEvent.error(logo);
  expect(container.querySelector("img")).toBeNull();
  expect(screen.getByText("FD")).toBeTruthy();
});
