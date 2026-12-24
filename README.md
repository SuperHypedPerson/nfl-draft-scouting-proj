# NFL Draft Scouting

Ranks college prospects with a model built for each position, names the kind of player each one is, and matches them to
NFL teams by need, archetype and the 2027 picks each team owns. Everything runs on free data and needs no API key.

## Run it

The finished data is in the repository, so the app works right after you clone it (Node 22 or newer):

```sh
cd web
npm install
npm run dev        # http://localhost:3000
```

To rebuild the data (Python 3.12 or newer, about 1 GB of downloads the first time, then under a minute):

```sh
pip install -r requirements.txt
python -m pipeline.run
python -m pytest tests
```

## What is where

| Folder | What it holds |
|---|---|
| `config/` | Every weight, archetype and team setting. Change a number here, not in code. `compare.yaml` holds trial and retired grades |
| `data/` | Hand-entered facts with sources: mock drafts, draft declarations, traded and compensatory picks, All-America linemen, checked positions |
| `pipeline/` | Downloads, scores and writes the files the app reads |
| `web/` | The app (Next.js, TypeScript, Tailwind) |
| `docs/` | [Data audit](docs/data-audit.md), [data model](docs/data-model.md), [model report](docs/model-report.md) |

## Keep it current

- **College and NFL data** refresh when the pipeline runs. A GitHub Action does that every Tuesday.
- **Mock drafts:** add rows to `data/mock_picks.csv`. Ten or more mocks narrow the availability estimates.
- **Declarations:** add rows to `data/status.csv`.
- **Positions:** add a row with a link to `data/positions.csv` when a player's position is wrong or unclear. It overrides every
  other source. `also` names a second position, if he plays both.
- **All-America teams:** add each December's first-team offensive linemen to `data/honors.csv`. The pipeline names any row it
  cannot match.
- **Trades:** add rows to `data/pick_trades.csv`, one per pick, naming the team that holds it now. Where a trade gives a team
  the better or worse of two picks, use `data/pick_swaps.csv`, so the owner follows the standings.
- **Compensatory picks:** `data/comp_picks.csv` holds projections. When the NFL announces the real ones in March, replace the
  `projected` rows with them and set `kind` to `awarded`.

## Credits

College data: [SportsDataverse](https://sportsdataverse.org), CC BY 4.0. NFL data: [nflverse](https://nflverse.nflverse.com),
CC BY 4.0. Contracts through nflverse from OverTheCap. Not affiliated with the NFL, the NCAA or any team.
