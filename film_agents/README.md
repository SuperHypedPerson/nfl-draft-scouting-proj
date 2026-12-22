# Film agents

Four agents that find free film of a prospect and note what box scores miss.

| Agent | Job | Default model |
|---|---|---|
| Finder | Searches YouTube for every-play reels, games and highlights of the player, or his team's games when nothing better exists | none, plain rules |
| Spotter | Logs the plays where his jersey number can be read | `gemini-3.5-flash-lite` |
| Position analyst | Studies those plays against his position's own traits (`traits.py`, 11 positions) | `gemini-3.8-flash` |
| Checker | Re-watches each play and tries to reject the note | `gemini-3.6-flash` |

Only notes that pass the checker are saved, to `web/public/data/film/<player id>.json`. They are
never used in a grade.

## Setup

Both keys are free. Add them as repository secrets for the daily run, or as environment variables
to run locally.

- `GEMINI_API_KEY` from https://aistudio.google.com/apikey, with billing off
- `YOUTUBE_API_KEY` from https://console.cloud.google.com/apis/credentials, after enabling the
  YouTube Data API v3

```
python -m film_agents check                        # test the keys and models
python -m film_agents find --player 123            # list film without analysing it
python -m film_agents run --player 123             # find film and study it
python -m film_agents run --player 123 --video https://youtu.be/... --season 2026
python -m film_agents run --top 5                  # the next five players in line
python -m film_agents decoy --video https://youtu.be/... --school Texas --pos WR --number 98
```

Python 3.12, no other packages. Tests: `python -m pytest film_agents`.

## How mistakes are caught

- **Wrong player.** The spotter must read the number off the jersey, for the season the video shows.
  The checker is not told the number and has to read the same one again.
- **Invented notes.** The checker is a different model. Every batch also contains a claim that cannot
  be true, such as a tackle catching a deep pass. If the checker accepts it, the whole batch is thrown out.
- **Reputation.** The agents never receive the player's name, and the sound is switched off.
- **Highlight bias.** Highlight reels can only earn "Flashes", never "Strength" or "Weakness".
- **Small samples.** A trait needs three confirmed plays before it gets a reading.

`decoy` measures invention directly: it looks for a number that is not in the video, so any note it
returns is made up. Two models can still share a mistake, so every note links to its play.

## Cornerback or safety

For every defensive back, the spotter and the analyst each record where he lined up on each play
(outside corner, slot, deep safety, box safety) and who was across from him. Neither is told his
listed position, and a play counts only when both agree.

- He is judged by his job on that play: press technique as a corner, range as a deep safety.
- After eight useful plays, `position_check` in the film file says whether he plays like a `CB`, `S`,
  `SLOT` or `HYBRID`. A clear mismatch is flagged for a person. It never changes his position.

The rules are in `secondary.py`. Applied to the measured player positions from the one full game the NFL
publishes (Chiefs at Patriots, 2017), they matched the listed position on 89% of the snaps they could
call, against 62% for depth alone. Of 14 players with enough snaps, 11 came out right, 3 as hybrids and none as
the wrong position. The rules were written with that game in view, it is an NFL game, and it had exact
positions instead of video, so expect less from AI watching college broadcasts. Broadcast angles also
hide deep safeties, which makes a safety look more like a corner than he is.

## Limits

- Free allowances: 100 YouTube searches a day and 8 hours of YouTube video a day in Gemini. Google does
  not publish the free number of Gemini requests; check yours in AI Studio. When it runs out, the run
  stops and keeps what it finished.
- A video takes about 3 to 5 Gemini requests. Only its first 12 minutes are watched unless `--start` is given.
- Broadcast angles often hide receivers, corners and safeties downfield.

## Rules this follows

- Videos are never downloaded. Gemini receives the public YouTube link, a feature Google documents.
- YouTube search results are cached for at most 30 days, and titles are never written to the repository.
- Google may use what is sent on its free tier, so no names or private information are sent.
- Google requires its paid tier for apps offered to people in the EEA, Switzerland or the UK.
