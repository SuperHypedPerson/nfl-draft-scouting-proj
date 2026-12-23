# Data audit

Checked on 22 December 2026 against the files themselves.

## Sources

| Source | Used for | Terms |
|---|---|---|
| [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) releases | College plays (field goals, punts and kickoffs included), box scores, rosters, starts, recruiting, team ratings, 2014 to 2026 | CC BY 4.0. Its data starts with ESPN, whose own terms still apply, so check them before any commercial use |
| [nflverse](https://github.com/nflverse/nflverse-data) releases | Combine, draft, snaps, player stats, contracts, schedules, and NFL kicks and punts | CC BY 4.0 |
| `data/mock_picks.csv` | Expected draft position | Ten public mock drafts, entered with links |
| `data/status.csv` | Who declared or is returning | Entered with a link |
| `data/pick_trades.csv` | Traded 2027 picks | Entered with links |

The spec named CollegeFootballData. Its free tier needs a personal key and caps monthly calls, and SportsDataverse covers the
same ground with no key, so the app uses that instead. PFF and Sports Reference are not used.

## Better than the spec expected

- Completion rate over expected exists for every season, not only from 2025.
- Penalties are credited to individual players, so linemen and corners get a direct penalty rate.
- Yards after catch and throws behind the line are charted for nearly every catch in 2026.

## Gaps

| Gap | What the app does |
|---|---|
| Blocks, separation, coverage, contested catches, drops, missed tackles | Left missing. Only film can fill them |
| Arm length, hand size and all testing for the 2027 class | Missing until the combine, 1 to 8 March 2027 |
| Birth dates | Years since high school stands in for age |
| Hurries before 2024, and passes defended from 2021 to 2023 | Those seasons are skipped for those metrics |
| Starting lineups before 2025 | Only the last two seasons of starts are counted |
| Exact spot on the line, or corner against safety, on many rosters | Uses mock drafts, older rosters, recruiting, then size. The profile says which |
| Which blocker did what | Linemen get whole-line results at half credit. These are the weakest grades in the app |
| Traded picks in rounds 5 to 7 | Reports conflict in places. Only trades with a clear chain are listed |
| Kick hang time, holds, snaps, wind and altitude | Left out of kicker and punter grades. Hang time and holding wait for film |
| Compensatory picks | Awarded in March, so later picks will shift by a few places |

`Direct`, `proxy`, `combine` or `film` is marked for every metric in `config/positions.yaml`.
