# Does the score predict NFL careers?

Written by `python -m pipeline.run`. Do not edit by hand.

Each model trained on earlier draft classes and was tested on the next one (2020 to 2022). The question was whether a drafted player played at least half of his team's snaps in two of his first four seasons, or made a Pro Bowl or All-Pro team. The number is the chance that the model ranks a random success above a random miss: 0.50 is a coin flip, 1.00 is perfect.

| Position | Players | Successes | Draft slot | Weighted score | Simple model | Tree model | Trust on the board |
|---|---|---|---|---|---|---|---|
| All | 728 | 233 | 0.79 | 0.65 | 0.67 | 0.65 |  |
| QB | 31 | 11 | 0.89 | 0.88 | 0.89 | 0.88 | 1.0 |
| RB | 62 | 11 | 0.84 | 0.81 | 0.77 | 0.77 | 1.0 |
| WR | 94 | 35 | 0.77 | 0.73 | 0.65 | 0.61 | 0.99 |
| TE | 40 | 10 | 0.75 | 0.61 | 0.53 | 0.51 | 0.67 |
| OT | 47 | 19 | 0.83 | 0.69 | 0.72 | 0.68 | 0.84 |
| IOL | 81 | 35 | 0.80 | 0.57 | 0.57 | 0.51 | 0.52 |
| EDGE | 87 | 23 | 0.86 | 0.64 | 0.70 | 0.70 | 0.72 |
| IDL | 63 | 7 | 0.85 | 0.66 | 0.64 | 0.56 | 0.78 |
| LB | 70 | 15 | 0.93 | 0.81 | 0.74 | 0.67 | 1.0 |
| CB | 92 | 41 | 0.74 | 0.54 | 0.63 | 0.59 | 0.42 |
| S | 61 | 26 | 0.75 | 0.48 | 0.52 | 0.51 | 0.32 |

What this means:

- The NFL's own draft slot beats every version of the score overall. Treat the grade as a second opinion.
- The trained models did not beat the weighted score by a clear margin, so the weighted score stays, as the spec's release rule asks.
- Where the score has little record of being right, the board pulls grades toward 50 (the trust column). The grade itself is not changed.
- Samples are small. A position with 31 players can move a lot from one class to the next.
- Percentiles compare players with every class since 2019, later ones included. Outcomes are never shared across years.
- 2003 of 2060 drafted players since 2019 were matched to their college seasons. Most of the rest played below the FBS level.
