# Data model

There is no database. The pipeline writes JSON to `web/public/data`, and the browser reads it. That keeps the app free to
host as plain files. If several people ever need to save grades in one place, that is the point to add a database.

**Player id:** the ESPN college athlete id, as a string. It survives transfers, and ESPN keeps it in the NFL.

**Positions:** `QB RB WR TE OT IOL EDGE IDL LB CB S K P`

| File | Contents |
|---|---|
| `meta.json` | Dates, config versions, position weights, archetypes, model report, mock draft sources |
| `board.json` | `{players: [...]}`, one short row per prospect, sorted by draft year and then rank |
| `players/<id>.json` | Everything on the profile page |
| `teams.json` | Record, needs with their inputs, archetype demand, picks owned (`comp` marks compensatory ones), targets for each pick, and `future` for the next two drafts |
| `matrix.json` | Target Score for all 32 teams against the top 50 |
| `reference.json` | Percentiles of drafted players since 2019, the bar the weight lab grades against |
| `film/<id>.json` | Notes from the film agents. The pipeline never writes or deletes these |

## Fields worth explaining

| Field | Meaning |
|---|---|
| `grade` | 0 to 100. 80 means better than 80% of players drafted at that position. For later classes it is a projection |
| `lo`, `hi` | The range around the grade. It widens with missing data and years left in college |
| `coverage` | Share of the position's weight that data filled. A free substitute counts half |
| `alt` | Second position, with its grade, for a lineman or defensive back whose position is unclear. `board` is then the lower of the two |
| `pos_listed`, `pos_alt` | What the school lists, and the second position when unsure or when he plays both |
| `pos_confidence` | `low` means both grades are shown |
| `pos_source` | What decided `pos`: `nfl`, `hand` (`data/positions.csv`), `mock drafts`, `roster`, `play` (weight and tackles), `recruiting` or `size estimate` |
| `trial` | A cornerback or safety grade under test. It never affects `board` |
| `starts` | Linemen only: starts, and the games that had a recorded lineup. Shown, not scored |
| `benched` | A lineman who started under a quarter of recorded lineups, so he has no grade of his own |
| `board` | Board Value, which sets `rank`: grade pulled toward 50 by trust, plus positional value |
| `pcts` | Percentile for each metric, already flipped so that higher is always better. A missing metric is absent, never zero. It also holds background numbers that are not in the grade |
| `edp`, `mocks` | Expected pick and how many mock drafts name him. Never used in `grade` |
| `gap` | Expected pick minus board rank. Positive means the board likes him more than the mocks do |
| `seasons` | School and jersey number for each year |
| `draft_chance`, `nfl_chance` | Kickers and punters only: chance of being drafted, and of playing in an NFL game at all |
| `slot` | Kickers and punters only: the pick that matches his draft chance, which sets `rank`. Past 257 means probably undrafted |

For kickers and punters the bar behind `grade` and `pcts` is every college specialist who reached the NFL since 2019, drafted or
not, because fewer than two of each are drafted in a normal year.
