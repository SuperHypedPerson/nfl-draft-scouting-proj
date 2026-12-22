"use client";

import { createContext, useContext, useEffect, useState } from "react";
import type { BoardPlayer, Meta, Team } from "./types";

const base = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const cache = new Map<string, Promise<unknown>>();

// Some hosts limit the number of files. A build with NEXT_PUBLIC_PLAYER_BUNDLE set reads every profile from one file.
const bundled = Boolean(process.env.NEXT_PUBLIC_PLAYER_BUNDLE);

export function load<T>(name: string): Promise<T> {
  const profile = bundled && /^players\/(.+)\.json$/.exec(name);
  if (profile) return load<Record<string, T>>("players.json").then((all) => all[profile[1]]);
  let hit = cache.get(name);
  if (!hit) {
    hit = fetch(`${base}/data/${name}`).then((r) => {
      if (!r.ok) throw new Error(`${name}: ${r.status}`);
      return r.json();
    });
    hit.catch(() => cache.delete(name));
    cache.set(name, hit);
  }
  return hit as Promise<T>;
}

export type Loaded<T> = { state: "loading" } | { state: "error" } | { state: "ready"; data: T };

export function useFile<T>(name: string): Loaded<T> {
  const [got, setGot] = useState<{ name: string; value: Loaded<T> }>({ name, value: { state: "loading" } });
  useEffect(() => {
    let live = true;
    load<T>(name).then(
      (data) => live && setGot({ name, value: { state: "ready", data } }),
      () => live && setGot({ name, value: { state: "error" } }),
    );
    return () => {
      live = false;
    };
  }, [name]);
  return got.name === name ? got.value : { state: "loading" };
}

export interface Store {
  meta: Meta;
  players: BoardPlayer[];
  /** Players in the next draft. */
  current: BoardPlayer[];
  byId: Map<string, BoardPlayer>;
  teams: Team[];
}

export const StoreContext = createContext<Store | null>(null);
export function useStore() {
  const s = useContext(StoreContext);
  if (!s) throw new Error("The app data is not loaded");
  return s;
}

/** State remembered in this browser only. Storage can be blocked, so failures are ignored. */
export function useSaved<T>(key: string, initial: T): [T, (v: T) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(`scout:${key}`);
      return raw ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });
  return [
    value,
    (v) => {
      setValue(v);
      try {
        localStorage.setItem(`scout:${key}`, JSON.stringify(v));
      } catch {}
    },
  ];
}
