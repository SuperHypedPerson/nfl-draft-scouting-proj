"use client";

import { useEffect, useState } from "react";

type Reading = "strength" | "weakness" | "mixed" | "flashes" | "too_little_film";

interface Trait {
  id: string;
  label: string;
  reading: Reading;
  evidence: "none" | "limited" | "moderate" | "highlights";
  strengths: number;
  weaknesses: number;
  plays: number;
}

interface Note {
  video: string;
  start: number;
  end: number;
  trait: string;
  rating: "strength" | "weakness" | "neutral";
  text: string;
}

interface FilmVideo {
  id: string;
  kind: "every_snap" | "game" | "highlights";
  season: number | null;
  plays: number;
  proposed: number;
  confirmed: number;
}

type Role = "outside_corner" | "slot" | "deep_safety" | "box_safety";

interface PositionCheck {
  listed: "CB" | "S";
  seen: "CB" | "S" | "SLOT" | "HYBRID" | null;
  agrees: boolean | null;
  plays: number;
  roles: Record<Role, number>;
}

export interface FilmReport {
  status: "ok" | "nothing_confirmed" | "no_film";
  updated: string;
  traits: Trait[];
  notes: Note[];
  videos: FilmVideo[];
  position_check?: PositionCheck;
}

type Load = { state: "loading" | "missing" | "error" } | { state: "ready"; report: FilmReport };

const READING: Record<Reading, { label: string; help: string }> = {
  strength: { label: "Strength", help: "At least 70% of the plays that showed this went his way." },
  weakness: { label: "Weakness", help: "At most 30% of the plays that showed this went his way." },
  mixed: { label: "Mixed", help: "Good and bad plays both showed up often." },
  flashes: {
    label: "Flashes",
    help: "He has done this well, but only highlight reels were found, and those leave out bad plays.",
  },
  too_little_film: { label: "Too little film", help: "Fewer than three plays showed this." },
};

const ROLE: Record<Role, string> = {
  outside_corner: "outside corner",
  slot: "slot",
  deep_safety: "deep safety",
  box_safety: "box safety",
};
const LISTED = { CB: "cornerback", S: "safety" } as const;
const SEEN = {
  CB: "an outside cornerback",
  S: "a safety",
  SLOT: "a slot cornerback",
  HYBRID: "both a cornerback and a safety",
} as const;

const RATING = { strength: "Good", weakness: "Poor", neutral: "Neutral" } as const;
const KIND = { every_snap: "every-play reel", game: "game", highlights: "highlight reel" } as const;

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export function FilmRoom({ player }: { player: { id: string } }) {
  return <Panel key={player.id} id={player.id} />;
}

function Panel({ id }: { id: string }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });

  useEffect(() => {
    let live = true;
    fetch(`${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/film/${encodeURIComponent(id)}.json`)
      .then(async (res): Promise<Load> => {
        if (res.status === 404) return { state: "missing" };
        if (!res.ok) return { state: "error" };
        return { state: "ready", report: await res.json() };
      })
      .catch((): Load => ({ state: "error" }))
      .then((next) => live && setLoad(next));
    return () => {
      live = false;
    };
  }, [id]);

  return (
    <section aria-labelledby="film-room" className="text-slate-900 dark:text-slate-100">
      <h2 id="film-room" className="text-lg font-semibold">
        Film room
      </h2>
      <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
        Notes from AI agents that watched free video. They never change the grade.
      </p>
      <div className="mt-4">
        {load.state === "ready" ? (
          <Report report={load.report} />
        ) : (
          <p role="status" className="text-sm">
            {load.state === "loading" && "Loading film notes…"}
            {load.state === "missing" && "The film agents have not studied this player yet."}
            {load.state === "error" && "Film notes could not be loaded. Reload the page to try again."}
          </p>
        )}
      </div>
    </section>
  );
}

function Lineup({ check }: { check: PositionCheck }) {
  if (check.plays === 0) return null;
  const roles = (Object.keys(ROLE) as Role[]).filter((r) => check.roles[r] > 0);
  return (
    <div className="text-sm">
      <h3 className="font-semibold">Where he lined up</h3>
      <p className="tabular-nums">
        {roles.map((r) => `${ROLE[r]} ${check.roles[r]}`).join(", ")} (of {count(check.plays, "play")})
      </p>
      {check.agrees === false && check.seen ? (
        <p className="mt-2 border-l-4 border-amber-600 pl-3">
          Listed as a {LISTED[check.listed]}, but on film he plays like {SEEN[check.seen]}. His position may need a check.
        </p>
      ) : (
        <p className="text-slate-600 dark:text-slate-400">
          {check.seen ? `He plays like ${SEEN[check.seen]} on film.` : "Too few plays to say which position he plays."}
        </p>
      )}
    </div>
  );
}

function Report({ report }: { report: FilmReport }) {
  const [trait, setTrait] = useState<string | null>(null);
  const [playing, setPlaying] = useState<Note | null>(null);

  const lineup = report.position_check && <Lineup check={report.position_check} />;

  if (report.status !== "ok") {
    return (
      <div className="space-y-6">
        <p className="text-sm">
          {report.status === "nothing_confirmed"
            ? `The agents watched ${count(report.videos.length, "video")} but no note passed the second check.`
            : "No usable free film was found for this player."}
        </p>
        {lineup}
      </div>
    );
  }

  const notes = report.notes.filter((n) => !trait || n.trait === trait);
  const label = (id: string) => report.traits.find((t) => t.id === id)?.label ?? id;
  const proposed = report.videos.reduce((sum, v) => sum + v.proposed, 0);
  const onlyHighlights = report.videos.every((v) => v.kind === "highlights");

  return (
    <div className="space-y-6">
      {onlyHighlights && (
        <p className="border-l-4 border-slate-400 pl-3 text-sm">
          Only highlight reels were found. They show what he can do, not how often, and leave out bad plays.
        </p>
      )}

      {lineup}

      <ul className="divide-y divide-slate-200 dark:divide-slate-700">
        {report.traits.map((t) => (
          <li key={t.id}>
            <button
              type="button"
              disabled={t.plays === 0}
              aria-pressed={trait === t.id}
              onClick={() => setTrait(trait === t.id ? null : t.id)}
              className="grid min-h-11 w-full grid-cols-[1fr_auto] items-center gap-x-4 px-2 py-2 text-left text-sm enabled:hover:bg-slate-100 aria-pressed:bg-slate-200 dark:enabled:hover:bg-slate-800 dark:aria-pressed:bg-slate-700"
            >
              <span className="font-medium">{t.label}</span>
              <span title={READING[t.reading].help} className={t.plays ? "font-semibold" : "text-slate-600 dark:text-slate-400"}>
                {t.plays ? READING[t.reading].label : "Not seen"}
              </span>
              {t.plays > 0 && (
                <span className="col-span-2 tabular-nums text-slate-600 dark:text-slate-400">
                  {t.strengths} good, {t.weaknesses} poor, on {count(t.plays, "play")}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>

      <div>
        <h3 className="text-sm font-semibold">
          {trait ? label(trait) : "All notes"} ({notes.length})
        </h3>
        <ul className="mt-2 space-y-3">
          {notes.map((n, i) => (
            <li key={`${n.video}-${n.start}-${n.trait}-${i}`} className="text-sm">
              <p>
                <span className="font-semibold">{RATING[n.rating]}</span>
                {!trait && <span className="text-slate-600 dark:text-slate-400"> · {label(n.trait)}</span>}
              </p>
              <p>{n.text}</p>
              {playing === n ? (
                <iframe
                  className="mt-2 aspect-video w-full"
                  src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(n.video)}?start=${n.start}&end=${n.end}&autoplay=1`}
                  title={`Play at ${clock(n.start)}`}
                  allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                  referrerPolicy="strict-origin-when-cross-origin"
                />
              ) : (
                <button type="button" onClick={() => setPlaying(n)} className="min-h-8 underline underline-offset-2">
                  Watch the play at {clock(n.start)}
                </button>
              )}
            </li>
          ))}
        </ul>
      </div>

      <footer className="space-y-1 text-xs text-slate-600 dark:text-slate-400">
        <p>
          Watched{" "}
          {report.videos.map((v, i) => (
            <span key={v.id}>
              {i > 0 && ", "}
              <a className="underline" href={`https://www.youtube.com/watch?v=${encodeURIComponent(v.id)}`} rel="noreferrer">
                {v.season ?? "career"} {KIND[v.kind]}
              </a>
            </span>
          ))}
          . Updated {report.updated.slice(0, 10)}.
        </p>
        <p>
          A second AI model checked {count(proposed, "note")} and kept {report.notes.length}. It can still be wrong, so watch the
          play before relying on a note.
        </p>
        <p>
          Video from YouTube, under the{" "}
          <a className="underline" href="https://www.youtube.com/t/terms" rel="noreferrer">
            YouTube Terms of Service
          </a>
          .
        </p>
      </footer>
    </div>
  );
}
