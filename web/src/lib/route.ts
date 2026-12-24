"use client";

import { useEffect, useState } from "react";

// Hash names stay plain (letters, digits and hyphens) so links work on every host: #player-5079720, #team-ARI.
export interface Route {
  screen: string;
  args: string[];
}

export function parse(hash: string): Route {
  const [screen, ...args] = hash.replace(/^#/, "").split("-");
  return { screen: screen || "board", args };
}

export const link = (screen: string, ...args: (string | number)[]) => `#${[screen, ...args].join("-")}`;

export function useRoute() {
  const [route, setRoute] = useState<Route>(() => parse(window.location.hash));
  useEffect(() => {
    const go = () => {
      setRoute(parse(window.location.hash));
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);
  return route;
}
