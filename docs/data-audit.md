# Data audit

Checked on 22 December 2026 against the files themselves.

## Sources

| Source | Used for | Terms |
|---|---|---|
| [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) releases | College plays (field goals, punts and kickoffs included), box scores, rosters, starts, recruiting, team ratings, 2014 to 2026 | CC BY 4.0. Its data starts with ESPN, whose own terms still apply, so check them before any commercial use |
| [nflverse](https://github.com/nflverse/nflverse-data) releases | Combine, draft, snaps, player stats, contracts, schedules, and NFL kicks and punts | CC BY 4.0 |
| `data/mock_picks.csv` | Expected draft position | Ten public mock drafts, entered with links |
| `data/status.csv` | Who declared or is returning | Entered with a link |
| `data/honors.csv` | First-team All-America offensive linemen, 2015 to 2026 | Entered with links, each checked against that season's roster |
| `data/positions.csv` | Positions checked by hand | Entered with links |
| `data/pick_trades.csv` | Traded 2027 picks | Entered with links |

The spec named CollegeFootballData. Its free tier needs a personal key and caps monthly calls, and SportsDataverse covers the
same ground with no key, so the app uses that instead. PFF and Sports Reference are not used.

## Better than the spec expected

- Completion rate over expected exists for every season, not only from 2025.
- Penalties are credited to individual players, so linemen and corners have a direct penalty rate. It has not predicted careers for linemen, so it is shown but not scored.
- Yards after catch and throws behind the line are charted for nearly every catch in 2026.

## Gaps

| Gap | What the app does |
|---|---|
| Blocks, separation, coverage, contested catches, drops, missed tackles | Left missing. Only film can fill them |
| Arm length, hand size and all testing for the 2027 class | Missing until the combine, 1 to 8 March 2027 |
| Birth dates | Years since high school stands in for age |
| Hurries before 2024, and passes defended from 2021 to 2023 | Those seasons are skipped for those metrics |
| Starting lineups before 2025, and for 58% of 2025 and 18% of 2026 team games | Starts are shown with the number of recorded lineups, never scored. A lineman who started under a quarter of them is not graded |
| Exact spot on the line, or corner against safety, on many rosters | Uses hand checks, mock drafts, the current roster, weight and tackles (for players listed only as DB), older rosters, recruiting, then size. The profile says which. Unsure players get both grades and rank on the lower one |
| Which blocker did what | Whole-line results said nothing about NFL careers, so they are background only. Linemen are graded on honors, age, weight and combine testing |
| Traded picks in rounds 5 to 7 | Reports conflict in places. Only trades with a clear chain are listed |
| Kick hang time, holds, snaps, wind and altitude | Left out of kicker and punter grades. Hang time and holding wait for film |
| Compensatory picks | Awarded in March, so later picks will shift by a few places |

`Direct`, `proxy`, `combine` or `film` is marked for every metric in `config/positions.yaml`.
