# Does the score predict NFL careers?

Written by `python -m pipeline.run`. Do not edit by hand.

## The grade on the board

A drafted player counts as a success if he played at least half of his team's snaps in two of his first four seasons, or made a Pro Bowl or All-Pro team. The number is the chance that the grade ranks a random success above a random miss: 0.50 is a coin flip, 1.00 is perfect. The 2016 to 2022 classes have four full seasons. Where the grade has little record of being right, the board pulls it toward 50 (the trust column). The grade itself is not changed.

| Position | Players, 2016 to 2022 | Successes | Before the combine | After the combine | Draft slot | Trust on the board |
|---|---|---|---|---|---|---|
| QB | 79 | 25 | 0.73 | 0.73 | 0.89 | 0.98 |
| RB | 150 | 31 | 0.72 | 0.73 | 0.86 | 1.0 |
| WR | 212 | 73 | 0.68 | 0.70 | 0.78 | 0.87 |
| TE | 92 | 29 | 0.60 | 0.65 | 0.81 | 0.6 |
| OT | 104 | 41 | 0.79 | 0.84 | 0.84 | 1.0 |
| IOL | 157 | 74 | 0.56 | 0.72 | 0.81 | 0.42 |
| EDGE | 189 | 55 | 0.60 | 0.66 | 0.81 | 0.56 |
| IDL | 153 | 34 | 0.68 | 0.71 | 0.84 | 0.86 |
| LB | 172 | 45 | 0.72 | 0.71 | 0.87 | 1.0 |
| CB | 188 | 77 | 0.58 | 0.59 | 0.79 | 0.48 |
| S | 126 | 64 | 0.58 | 0.57 | 0.79 | 0.51 |

## New grades against the old ones

A new grade replaces the old one only if it wins on the 2016 to 2022 classes and at least ties on 2023 and 2024, both before and after the combine. The two newer classes are an early check: two seasons at half the snaps for 2023 picks, one for 2024 picks. Each cell shows old, then new.

| Position | 2016 to 2022, before | 2016 to 2022, after | 2023 and 2024, before | 2023 and 2024, after | Players | Result |
|---|---|---|---|---|---|---|
| OT | 0.53, 0.79 | 0.64, 0.84 | 0.73, 0.83 | 0.73, 0.83 | 104, 36 | New grade used |
| IOL | 0.48, 0.56 | 0.56, 0.72 | 0.60, 0.78 | 0.61, 0.72 | 157, 52 | New grade used |
| CB | 0.58, 0.68 | 0.59, 0.70 | 0.68, 0.65 | 0.76, 0.69 | 188, 71 | Old grade kept, new one shown as a trial |
| S | 0.58, 0.70 | 0.57, 0.73 | 0.57, 0.56 | 0.51, 0.56 | 126, 34 | Old grade kept, new one shown as a trial |

- The 2016 to 2022 columns flatter the new grades, because their weights were chosen after seeing those classes. The 2023 and 2024 classes are the fairer check, but they are small.
- Past players are tested at their NFL position. Wrong labels on current players make live grades less accurate than this.

## Against trained models and the draft

Each model trained on earlier draft classes and was tested on the next one (2017 to 2022). The question was whether a drafted player played at least half of his team's snaps in two of his first four seasons, or made a Pro Bowl or All-Pro team. The number is the chance that the model ranks a random success above a random miss: 0.50 is a coin flip, 1.00 is perfect.

| Position | Players | Successes | Draft slot | Weighted score | Simple model | Tree model |
|---|---|---|---|---|---|---|
| All | 1407 | 469 | 0.81 | 0.68 | 0.70 | 0.70 |
| QB | 64 | 21 | 0.90 | 0.78 | 0.82 | 0.72 |
| RB | 132 | 27 | 0.86 | 0.71 | 0.70 | 0.68 |
| WR | 183 | 64 | 0.78 | 0.70 | 0.67 | 0.66 |
| TE | 83 | 26 | 0.80 | 0.64 | 0.59 | 0.59 |
| OT | 88 | 35 | 0.83 | 0.86 | 0.79 | 0.82 |
| IOL | 136 | 62 | 0.82 | 0.72 | 0.65 | 0.74 |
| EDGE | 168 | 47 | 0.83 | 0.66 | 0.71 | 0.71 |
| IDL | 133 | 25 | 0.88 | 0.74 | 0.72 | 0.71 |
| LB | 145 | 39 | 0.86 | 0.69 | 0.70 | 0.69 |
| CB | 166 | 68 | 0.78 | 0.59 | 0.62 | 0.62 |
| S | 109 | 55 | 0.78 | 0.56 | 0.61 | 0.57 |

What this means:

- The NFL's own draft slot beats every version of the score overall. Treat the grade as a second opinion.
- The trained models did not beat the weighted score by a clear margin, so the weighted score stays, as the spec's release rule asks.
- Samples are small. A position with 31 players can move a lot from one class to the next.
- Percentiles compare players with every class since 2019, later ones included. The tests start with the 2016 class. Outcomes are never shared across years.
- 2725 of 2822 drafted players since 2016 were matched to their college seasons. Most of the rest played below the FBS level.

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
