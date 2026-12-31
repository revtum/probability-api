# Probability API

A Python API that calculates betting odds and probabilities. It does not place
bets or handle money.

It has three parts: odds math, NBA teams and results, and NBA win predictions.

## Set up

You need Python 3.15. In PowerShell, from this folder:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

`requirements.txt` lists what the API needs to run. `requirements-dev.txt` adds
the test tools.

### NBA data

The odds endpoints work without this part. The NBA endpoints need a database.

1. Install WSL (`wsl --install` in PowerShell as administrator, then restart) and
   open Docker Desktop.
2. If there is no `.env` file, copy `.env.example` to `.env` and choose a
   database password.
3. Get a free key from https://app.balldontlie.io and put it in `.env` after
   `BALLDONTLIE_API_KEY=`. Git ignores `.env`, so the key stays on your computer.
4. Start the database:

   ```powershell
   docker compose up -d --wait
   ```

5. Create the tables:

   ```powershell
   .venv\Scripts\python -m alembic upgrade head
   ```

6. Load the last five finished seasons. The free plan allows 5 requests a minute,
   so this takes about 15 to 20 minutes:

   ```powershell
   .venv\Scripts\python -m app.sync.nba
   ```

7. Load player stats and injury reports for the same seasons. This takes about a minute
   and needs no key:

   ```powershell
   .venv\Scripts\python -m app.sync.players
   ```

To load particular seasons, add the years they started, such as `2024` for
2024-25. Loading a season again updates it without creating duplicates.
`docker compose stop` stops the database and keeps its data.

To bring everything up to date (scores, player stats, injuries, sportsbook odds and predictions), run this.
It takes about 4 minutes. The injury report changes every morning, so run it on game day:

```powershell
.venv\Scripts\python -m app.sync.update
```

To have Windows do this every day at 10:00 and 17:00, run this once. It starts Docker if
needed, and catches up later if the computer was off. The output is in `logs/update.log`.

```powershell
.venv\Scripts\python -m scripts.auto_update --schedule
```

To stop the daily updates:

```powershell
.venv\Scripts\python -m scripts.auto_update --unschedule
```

## Run

The easy way is to double-click `start.cmd`. It opens Docker if needed, starts the
database and the site, and opens the page. Or start the API yourself:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try every endpoint in the browser. Press
Ctrl+C in the terminal to stop the server.

## Website

The website in `frontend` shows each day's best picks and games, redoes a game's picks when
you say who is out, checks past predictions against real results, and predicts any matchup. It needs Node.js. Build it once, and again after
changing it:

```powershell
npm --prefix frontend install
```

```powershell
npm --prefix frontend run build
```

Then restart the API and open http://127.0.0.1:8000. The API serves the website, so there
is only one program to run.

To change the website and see edits straight away, keep the API running, start this in a
second terminal and open http://localhost:3000:

```powershell
npm --prefix frontend run dev
```

Run its tests with:

```powershell
npm --prefix frontend test
```

## Test

```powershell
.venv\Scripts\python -m pytest
```

The tests don't need Docker, the internet or an API key. Database tests use a
temporary SQLite database. To run them on PostgreSQL, which the real API uses:

```powershell
docker compose exec database createdb -U probability probability_test
$env:TEST_DATABASE_URL = "postgresql+psycopg://probability:YOUR_PASSWORD@127.0.0.1:5432/probability_test"
.venv\Scripts\python -m pytest
```

GitHub also runs every test after each upload: the API on both SQLite and PostgreSQL, and the
website with its type check and build. The results are on the project's Actions tab, and the
steps are in `.github/workflows/tests.yml`.

## Endpoints

There are two versions:

- **v2** is made for frontends such as React and Next.js: consistent shapes, camelCase
  names, and whole pages in one request. **[Read the v2 guide](docs/api-v2.md).**
- **v1**, below, is the original. It still works the same way. The odds calculators are
  only in v1. Its errors now also include the v2 `error` object.

### v1

Odds are always sent as a format and a value. The value is a number for
`decimal` and `american`, and text such as `"5/2"` for `fractional`.

| Endpoint | Request body | Response |
|---|---|---|
| `POST /v1/odds/convert` | `{"odds": {"format": "american", "value": -110}}` | `{"decimal": 1.909091, "american": -110.0, "fractional": "10/11"}` |
| `POST /v1/odds/implied-probability` | `{"odds": {"format": "decimal", "value": 2.5}}` | `{"implied_probability": 0.4}` |
| `POST /v1/odds/remove-margin` | `{"odds": [{"format": "american", "value": -110}, {"format": "american", "value": -110}]}` | The margin, plus the fair probability and fair odds of each outcome |
| `POST /v1/odds/expected-value` | `{"odds": {"format": "decimal", "value": 2.1}, "probability": 0.5, "stake": 10}` | `{"expected_value": 0.5}` |
| `GET /v1/nba/teams` | None | Every team in the loaded games |
| `GET /v1/nba/games` | None. Optional filters: `season`, `season_type`, `date`, `team_id`, `limit`, `offset` | The total and one page of games |
| `GET /v1/nba/teams/{team_id}/record?season=2024` | None | Wins, losses, games played and win percentage |
| `GET /v1/nba/predictions?home_team_id=12&away_team_id=20` | None. Optional: `neutral=true` for a neutral court | Win chances, fair odds and ratings for any two teams |
| `GET /v1/nba/predictions/upcoming` | None. Optional: `start_date`, `limit` | The same for scheduled games |
| `GET /v1/nba/predictions/model` | None | The model's settings and test results |

Impossible input, such as decimal odds of 1, returns a 422 error saying why.

A season is named by the year it started: 2024 means 2024-25. Season types are
`regular`, `cup`, `playin` and `playoffs`. `cup` holds NBA Cup games that don't
count toward the regular season, such as the final. Preseason is not loaded.

## How predictions work

The model is Elo. Every team has a rating, and the average is 1500. The gap
between two ratings, plus a bonus for the home team, gives the chance of winning.
After each game the winner takes points from the loser, and takes more for a big
win or an upset. Between seasons, ratings move part of the way back to average.

Players matter too. Every player gets a rating from their stats per minute. Before a game,
the players expected to be available are compared with the team's usual lineup, and the
chance moves up or down. Players listed as out are left out, and questionable players are
expected to play. Without an injury report, the players from the team's last game are used.

The 2021-22 season builds the first ratings. The next three choose the settings.
Later seasons are only for testing, and every game is predicted before the model
learns its result.

The API replays every game once, then remembers the ratings until new data is loaded.

| Unseen season | Games | Winners picked | Always picking the home team | Log loss | Log loss without players |
|---|---|---|---|---|---|
| 2025-26 | 1,322 | 66.8% | 55.5% | 0.602 | 0.603 |
| 2026-27, to 23 December 2026 | 453 | 63.1% | 50.3% | 0.632 | 0.641 |

Log loss measures the probabilities themselves, and lower is better. To repeat
the test with newer games, run:

```powershell
.venv\Scripts\python -m app.predictions.train
```

Limits:

- Predictions are estimates, not guarantees.
- Adding players made the percentages closer to what happened, but it did not pick more
  winners (68.2% without players in 2025-26, and the same 63.1% in 2026-27). The
  improvement is small enough that luck could explain it.
- Injury reports only exist from 2026-27, so 2025-26 was tested without them. If the model
  had known exactly who would play, log loss would have been 0.591 and 0.623. So fresh
  injury news matters.
- It ignores rest, and lineup changes after the last update.
- It has not been compared with bookmakers' odds, so there is no evidence that it
  could beat them.

Tried and left out:

- **Rest days and back-to-back games.** They helped on the tuning seasons (log loss 0.6244
  to 0.6209) but not on the 1,775 later games (0.6130 to 0.6135, and 1,179 winners picked
  instead of 1,188). The code is on the `experiment/rest-days` branch.
- **Travel, altitude, time zones and recent form.** These made little or no difference
  within the tuning seasons, so they were not tried on later games.

## How player stats work

The site and `/v2/predictions/player-stats` estimate 14 stats for each player, and the
chance of going over or under a line. For each stat, a Poisson regression learned how much
each of these facts matters: the player's season and recent averages, minutes, shots, the
opponent, home court, rest, and how much the missing teammates usually do. Questionable
players count as half missing.

The weights were learned on 2021-22 to 2024-25. This is how they did on 29,118
later player games, up to 23 December 2026. "Same side" means always choosing over or
always choosing under, whichever was right more often:

| Stat | Right | Same side | Average miss | Miss using the season average |
|---|---|---|---|---|
| Points | 58.6% | 53.1% | 4.73 | 4.90 |
| Rebounds | 59.1% | 53.8% | 1.92 | 1.97 |
| Assists | 60.1% | 54.8% | 1.39 | 1.43 |
| Threes made | 65.2% | 61.7% | 0.94 | 0.95 |
| Steals | 62.5% | 58.6% | 0.75 | 0.77 |
| Blocks | 71.5% | 70.2% | 0.54 | 0.54 |
| Turnovers | 61.4% | 56.7% | 0.93 | 0.95 |
| Shots made | 59.2% | 53.3% | 1.81 | 1.87 |
| Free throws made | 63.3% | 62.2% | 1.42 | 1.45 |
| Points + rebounds + assists | 58.7% | 51.8% | 6.11 | 6.39 |
| Points + rebounds | 58.9% | 52.3% | 5.63 | 5.86 |
| Points + assists | 59.0% | 52.3% | 5.18 | 5.40 |
| Rebounds + assists | 59.5% | 52.7% | 2.63 | 2.73 |
| Steals + blocks | 61.4% | 56.9% | 0.96 | 0.99 |

To learn the weights again, for example after changing the facts, run this (about a minute),
then `app.sync.players` to redo the projections:

```powershell
.venv\Scripts\python -m app.predictions.train_players
```

### Marking players out

Missing teammates turned out to matter far more than anything else that was tried. Open a
game on the site and mark who is in or out, and the win chance and every projection update. When the
win model knew exactly who would play, it picked about 66.6% of later winners instead of
65.7%, so the gain for winners is small. Programs can use
`/v2/predictions/player-stats/lineup`.

Tried and left out, because they didn't help: learning from guessed instead of known
absences, the opponent's missing players, game pace,
starting or coming off the bench, and a separate spread for each player.

Limits:

- The lines are each player's season average, because no bookmakers' lines are loaded.
  Bookmakers' lines already use recent form and injuries, so expect fewer right picks
  against them. There is no evidence that these picks could beat them.
- Compare "Right" with "Same side". Blocks, threes and free throws look accurate mostly
  because most players stay under.
- Projections beat the season average by only a little. Most of a player's night is luck.
- Chances assume the player plays. Players need 10 past games, including 5 this season,
  and about 12 minutes a game.
- Projections change only when you update the data.

## Track your picks

Open any card, type in the line and odds you see at a sportsbook, and choose "Save this
pick". The My picks page scores it after the game, once the data updates. It compares your
accuracy with what the model expected and with what your odds need to break even.

- This is the only test against real sportsbook lines, so wait for about 200 finished picks.
  Until then the record is mostly luck, and the page shows how wide the range is.
- Picks can only be saved before a game starts, with the model's chance at that moment.
- Nothing here places a bet.
- Saved picks can't be loaded again from anywhere. The daily update copies them to the
  `backups` folder, one file a day. Picks saved since the last update are only in the Docker
  database.
- Back up now: `.venv\Scripts\python -m scripts.backup_picks`
- Bring back missing picks from the newest file: add `--restore`. Picks that are still there
  aren't changed.

## How best bets work

The front page and `/v2/predictions/best-bets` show, for one day:

- **Best value at real odds**, if sportsbook odds are loaded. Each bet uses the best price
  found, next to the model's chance and the sportsbooks' own chance. "Worth considering"
  means it still pays after taking 5 points off the model's chance. "Strongest kind" means
  the average chance from at least 3 sportsbooks says it pays too.
- **Compare every site**: over, under or skip for every bet with loaded odds, and what each
  sportsbook offers.
- **Over or under, and where?** on each card: type in each site's line and odds, and it says
  which side to take, which sportsbook is best for it, or to skip. If odds are loaded, the
  boxes fill themselves in.
- **Don't bet this yet**: shown instead of "Take" when the model's chance is more than 25
  points above the sportsbook's. That usually means a typing mistake or news the model
  doesn't have. The 25 was chosen for safety, not learned from results.
- **Best player picks**: up to 10, one per player, with at least a 70% chance. They are
  chosen by how much more likely they are than the season average alone suggests. These
  rules were chosen on 2023-24 and 2024-25. On later days, 1,669 of 2,263 picks were right
  (73.8%), and the model expected 75.3%. The older model, with a 60% minimum, got 69.7%.
  Part of the rise is the stricter minimum. The lines were season averages.
- **Popular bets** (shown first): the same rules for just points, rebounds, assists, threes and their
  combinations, which most sportsbooks offer. On the same days, 1,313 of 1,798 were right
  (73.0%), and the model expected 74.1%.
- **Left out**: any stat a player averages less than 0.5 of, such as a center's threes,
  because sportsbooks rarely offer those. This was added later, so the numbers above were
  worked out again. It removed easy picks, so the popular record went down from 71.3% to 70.5%.
- **More honest chances**: chances are pulled toward 50% by an amount learned from regular
  scorers in 2023-24 and 2024-25, instead of from everyone. That moved the popular record
  from 70.5% (74.7% expected) to 73.0% (74.1% expected), with fewer picks. The later days
  had been looked at before, so they are no longer a completely fresh test.
- **My sportsbook doesn't have this**: hides that bet until the day after the game, and the
  next best pick takes its place. The site can't know what a sportsbook offers without odds.
- **Injury news**: the free injury report comes out once a day, at about 1 a.m. Eastern. Players
  in doubt have In and Out buttons on the front page, and you can search for anyone else.
- **Open pages check for new data** every 5 minutes, and when you come back to them.
- **Your changes**: players you mark on a game's page change these lists too. Your browser
  remembers them until the day after the game.
- **Why**: each card lists what moves the projection away from the player's average. These
  are the model's own weights, not proof of what causes what.
- **Most likely winners**: teams with at least a 60% chance.

Nothing here has been tested against real sportsbook odds, so there is no evidence that it
makes money. When the model and the sportsbooks disagree a lot, the model is often the one
that's wrong.

### Load sportsbook odds

Odds come from [The Odds API](https://the-odds-api.com). Its free plan has 500 credits a
month. Get a free key, then run this and paste it. It saves the key in `.env` and loads the
odds:

```powershell
.venv\Scripts\python -m scripts.odds_key
```

After that, load newer odds with:

```powershell
.venv\Scripts\python -m app.sync.odds
```

A run never uses more than an even share of the credits left for the month, and
`app.sync.update` includes it. It loads the next day with games: winners and the strongest
player picks first, then points, rebounds, assists, points + rebounds + assists and threes
for every game while the day's share lasts. The free plan leaves out some sportsbooks,
such as Caesars and Fanatics.
Its terms allow showing the odds, but not passing them on through a public API.

## Good to know

- Player stats and injury reports come from
  [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) (CC BY 4.0),
  which collects them from ESPN. Keep the credit, and check ESPN's terms before making
  this public.
- Probabilities run from 0 to 1, so 0.4 means 40%.
- Odds must be between 1.0001 and 1,000,000 when written as decimal odds.
- Fractional results are the closest fraction with a denominator up to 100, so
  some are approximate. Profits below 1/100 are returned as `1/n`.
- Margin removal is proportional: each implied probability is divided by their
  total. It is simple, but tends to overrate longshots.
- `remove-margin` needs every outcome in the market. If one is missing, the
  results are wrong. A negative margin can be a sign of this.
- Expected value is only as good as the probability you supply.
- NBA data comes from BALLDONTLIE, which doesn't guarantee its accuracy. Scores
  appear only once a game is final. Finished games with impossible scores are
  skipped, and the load command lists them.
- NBA data is only as recent as your last load.

## Layout

- `app/calculations`: the math, with no web code
- `app/predictions`: chooses, tests and runs the prediction models
- `app/providers`: gets data from BALLDONTLIE
- `app/database`: tables, connection and queries
- `app/sync`: the command that loads seasons
- `app/config.py`: reads settings from `.env`
- `migrations`: creates and changes database tables
- `app/schemas`: the shape and rules of the JSON. `v2` has the frontend shapes
- `app/presentation`: turns stored data into the v2 shapes
- `scripts/auto_update.py`: updates in the background, and sets up the daily schedule
- `app/routes`: the endpoints. `v2` has the frontend endpoints
- `app/errors.py`: gives every error the same shape
- `app/website.py`: serves the built website
- `frontend`: the website, made with Next.js. `src/app` has the pages, `src/components`
  their parts, and `src/lib` the code that calls the API
- `scripts/api_docs.py`: writes the v2 guide from the code
- `app/main.py`: starts the app
- `start.cmd`: starts everything with a double-click
- `tests`: known inputs with hand-checked answers
