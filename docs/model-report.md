# Does the score predict NFL careers?

Written by `python -m pipeline.run`. Do not edit by hand.

Each model trained on earlier draft classes and was tested on the next one (2020 to 2022). The question was whether a drafted player played at least half of his team's snaps in two of his first four seasons, or made a Pro Bowl or All-Pro team. The number is the chance that the model ranks a random success above a random miss: 0.50 is a coin flip, 1.00 is perfect.

| Position | Players | Successes | Draft slot | Weighted score | Simple model | Tree model | Trust on the board |
|---|---|---|---|---|---|---|---|
| All | 728 | 233 | 0.79 | 0.65 | 0.67 | 0.65 |  |
| QB | 31 | 11 | 0.89 | 0.88 | 0.89 | 0.89 | 1.0 |
| RB | 62 | 11 | 0.84 | 0.81 | 0.77 | 0.77 | 1.0 |
| WR | 94 | 35 | 0.77 | 0.73 | 0.65 | 0.62 | 0.99 |
| TE | 40 | 10 | 0.75 | 0.61 | 0.53 | 0.52 | 0.67 |
| OT | 47 | 19 | 0.83 | 0.69 | 0.72 | 0.68 | 0.84 |
| IOL | 81 | 35 | 0.80 | 0.57 | 0.57 | 0.51 | 0.52 |
| EDGE | 87 | 23 | 0.86 | 0.64 | 0.70 | 0.69 | 0.72 |
| IDL | 63 | 7 | 0.85 | 0.66 | 0.64 | 0.57 | 0.78 |
| LB | 70 | 15 | 0.93 | 0.81 | 0.74 | 0.68 | 1.0 |
| CB | 92 | 41 | 0.74 | 0.54 | 0.63 | 0.59 | 0.42 |
| S | 61 | 26 | 0.75 | 0.48 | 0.52 | 0.50 | 0.32 |

What this means:

- The NFL's own draft slot beats every version of the score overall. Treat the grade as a second opinion.
- The trained models did not beat the weighted score by a clear margin, so the weighted score stays, as the spec's release rule asks.
- Where the score has little record of being right, the board pulls grades toward 50 (the trust column). The grade itself is not changed.
- Samples are small. A position with 31 players can move a lot from one class to the next.
- Percentiles compare players with every class since 2019, later ones included. Outcomes are never shared across years.
- 2034 of 2060 drafted players since 2019 were matched to their college seasons. Most of the rest played below the FBS level.

## Kickers and punters

Few are drafted, so they get a different test: every FBS kicker or punter who could have entered each draft since 2019, including the ones who stayed in school. Each year is predicted from the other years. The percentiles and the choice of weights did use all years, so read these numbers as slightly generous.

| | Kickers | Punters |
|---|---|---|
| Drafted in the last 12 drafts | 22 | 24 |
| Of those, in rounds 1 to 3 | 2 | 0 |
| Median pick | 184 | 191 |
| Current NFL regulars who went undrafted | 17 of 32 | 14 of 32 |
| Players tested | 612 | 579 |
| Drafted: actual, predicted | 13, 13.0 | 14, 14.1 |
| Picks out who is drafted (0.50 is a coin flip) | 0.91 | 0.92 |
| Reached an NFL game: actual, predicted | 38, 38.3 | 32, 32.1 |
| Picks out who reaches the NFL | 0.86 | 0.93 |
| Of those who got in, picks out who lasted 32 games | 0.66 (8 of 22 lasted) | 0.31 (18 of 22 lasted) |

- The grade is good at saying who gets a chance. It has shown nothing reliable about who keeps the job, and that sample is tiny.
- A college kicker's accuracy hardly repeats from one year to the next once distance is accounted for (correlation about 0.1, measured in December 2026 on 2014 to 2026). Touchback rate does (about 0.7), and so does punt distance (about 0.4). Accuracy is therefore steadied hard for small samples.
- How often a punter's kicks are returned said nothing about who reaches the NFL, so it only shapes his archetype.
- Wind, altitude, domes, snaps and holds are not adjusted for.
