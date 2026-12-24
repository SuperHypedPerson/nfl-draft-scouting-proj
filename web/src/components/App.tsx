"use client";

import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { StoreContext, useFile, type Store } from "@/lib/data";
import { day } from "@/lib/format";
import { link, useRoute, type Route } from "@/lib/route";
import type { BoardPlayer, Meta, Pos, Team } from "@/lib/types";
import { PlayerSearch } from "./PlayerTable";
import { Archetypes } from "./screens/Archetypes";
import { Board } from "./screens/Board";
import { Compare } from "./screens/Compare";
import { Future } from "./screens/Future";
import { Lab } from "./screens/Lab";
import { Matrix } from "./screens/Matrix";
import { MockDraft } from "./screens/MockDraft";
import { Model } from "./screens/Model";
import { Player } from "./screens/Player";
import { Position, Positions } from "./screens/Positions";
import { TeamPage, Teams } from "./screens/Teams";
import { Value } from "./screens/Value";
import { Loading, Problem, Tooltip } from "./ui";

const NAV: [group: string, items: [screen: string, label: string][]][] = [
  ["Prospects", [["board", "Big board"], ["positions", "Positions"], ["archetypes", "Archetypes"], ["future", "Future classes"], ["compare", "Compare"]]],
  ["Teams", [["teams", "Team needs"], ["matrix", "Target matrix"], ["mock", "Mock draft"], ["value", "Value finder"]]],
  ["Model", [["lab", "Weight lab"], ["model", "How it works"]]],
];
const PARENT: Record<string, string> = { position: "positions", team: "teams", player: "board" };

function Screen({ route: { screen, args } }: { route: Route }) {
  switch (screen) {
    case "player": return <Player key={args[0]} id={args[0]} />;
    case "positions": return <Positions />;
    case "position": return <Position key={args[0]} pos={args[0] as Pos} />;
    case "archetypes": return <Archetypes pos={(args[0] as Pos) ?? "WR"} />;
    case "teams": return <Teams />;
    case "team": return <TeamPage key={args[0]} abbr={args[0]} />;
    case "matrix": return <Matrix />;
    case "future": return <Future />;
    case "compare": return <Compare ids={args} />;
    case "lab": return <Lab key={args[0]} pos={(args[0] as Pos) ?? "WR"} />;
    case "value": return <Value />;
    case "mock": return <MockDraft />;
    case "model": return <Model />;
    default: return <Board />;
  }
}

const useMounted = () => useSyncExternalStore(() => () => {}, () => true, () => false);

export function App() {
  // The screen comes from the address bar, which only the browser knows.
  return useMounted() ? <Shell /> : null;
}

function Shell() {
  const route = useRoute();
  const [open, setOpen] = useState(false);
  const board = useFile<{ players: BoardPlayer[] }>("board.json");
  const meta = useFile<Meta>("meta.json");
  const teams = useFile<Team[]>("teams.json");

  const store = useMemo<Store | null>(() => {
    if (board.state !== "ready" || meta.state !== "ready" || teams.state !== "ready") return null;
    const players = board.data.players;
    return {
      meta: meta.data,
      teams: teams.data,
      players,
      current: players.filter((p) => p.draft_year === meta.data.draft_year),
      byId: new Map(players.map((p) => [p.id, p])),
    };
  }, [board, meta, teams]);
  useEffect(() => setOpen(false), [route]);

  const failed = [board, meta, teams].some((f) => f.state === "error");
  const here = PARENT[route.screen] ?? route.screen;
  const age = store ? (Date.now() - new Date(`${store.meta.generated}T12:00:00`).getTime()) / 864e5 : 0;

  return (
    <StoreContext value={store}>
      <a href="#main" onClick={(e) => (e.preventDefault(), document.getElementById("main")!.focus())} className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-3">
        Skip to the content
      </a>
      <div className="lg:grid lg:grid-cols-[216px_minmax(0,1fr)]">
        <div className="border-b border-line bg-card lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto lg:border-r lg:border-b-0">
          <div className="flex items-center justify-between px-4 py-3 lg:px-5 lg:pt-6">
            <a href={link("board")} className="text-lg leading-tight font-bold">NFL Draft Scouting</a>
            <button type="button" aria-expanded={open} aria-controls="nav" onClick={() => setOpen(!open)} className="h-11 rounded-lg border border-line px-4 text-sm font-medium lg:hidden">
              {open ? "Close" : "Menu"}
            </button>
          </div>
          <nav id="nav" aria-label="Main" className={`${open ? "block" : "hidden"} px-2 pb-4 lg:block lg:px-3`}>
            {NAV.map(([group, items]) => (
              <div key={group} className="mt-3">
                <p className="px-2 pb-1 text-xs text-muted">{group}</p>
                {items.map(([screen, label]) => (
                  <a key={screen} href={link(screen)} aria-current={here === screen ? "page" : undefined} className="flex min-h-11 items-center rounded-lg px-2 text-[15px] hover:bg-wash aria-[current]:bg-wash aria-[current]:font-semibold lg:min-h-9">
                    {label}
                  </a>
                ))}
              </div>
            ))}
          </nav>
        </div>

        <div className="flex min-h-dvh min-w-0 flex-col">
          <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 pt-4 sm:px-8">
            <div className="w-full sm:w-72">{store && <PlayerSearch onPick={(p) => (window.location.hash = link("player", p.id))} />}</div>
            {store && (
              <p className="pb-2 text-xs text-muted sm:pb-0">
                {store.meta.data_date === store.meta.nfl_through
                  ? `College and NFL games through ${day(store.meta.data_date)}.`
                  : `College games through ${day(store.meta.data_date)}. NFL games through ${day(store.meta.nfl_through)}.`}
              </p>
            )}
          </div>
          {age > 10 && (
            <p role="status" className="mx-4 mt-3 rounded-lg border border-line bg-wash px-4 py-2 text-sm sm:mx-8">
              This data is {Math.floor(age)} days old. Run the data refresh to bring in newer games.
            </p>
          )}
          <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1280px] flex-1 px-4 py-4 outline-none sm:py-6 sm:px-8">
            {failed ? <Problem>The scouting data did not load. Check your connection and try again.</Problem> : store ? <Screen route={route} /> : <Loading what="the board" />}
          </main>
          <footer className="border-t border-line px-4 py-5 text-xs text-muted sm:px-8">
            <p>
              College data: <a className="underline" href="https://sportsdataverse.org">SportsDataverse</a> (CC BY 4.0). NFL data:{" "}
              <a className="underline" href="https://nflverse.nflverse.com">nflverse</a> (CC BY 4.0). Mock drafts: <a className="underline" href={link("model")}>sources</a>.
              Not affiliated with the NFL, the NCAA or any team.
            </p>
          </footer>
        </div>
      </div>
      <Tooltip />
    </StoreContext>
  );
}
