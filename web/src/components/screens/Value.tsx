"use client";

import { useState } from "react";
import { useStore } from "@/lib/data";
import { gapText, rankText } from "@/lib/format";
import type { BoardPlayer, Pos } from "@/lib/types";
import { Scatter } from "../Charts";
import { Card, Page, PlayerLink, PosBadge, PosPicker } from "../ui";

function List({ rows }: { rows: BoardPlayer[] }) {
  if (!rows.length) return <p className="text-muted">Nobody at this position.</p>;
  return (
    <ul className="text-sm">
      {rows.map((p) => (
        <li key={p.id} className="flex min-h-11 items-center gap-3 border-t border-line first:border-0">
          <PosBadge pos={p.pos} />
          <span className="min-w-0 flex-1 leading-tight"><PlayerLink p={p} /><span className="block text-xs text-muted">Board {rankText(p.rank)}, mocks {Math.round(p.edp!)}</span></span>
          <b className="font-semibold">{gapText(p)}</b>
        </li>
      ))}
    </ul>
  );
}

export function Value() {
  const { current } = useStore();
  const [pos, setPos] = useState<Pos | null>(null);
  const max = 120;
  const rows = current.filter((p) => p.edp && p.rank && p.mocks >= 2 && (!pos || p.pos === pos));
  const dots = rows.filter((p) => p.edp! <= max && p.rank! <= max).map((p) => ({ id: p.id, name: p.name, pos: p.pos, x: p.edp!, y: p.rank! }));
  dots.sort((a, b) => Math.abs(b.x - b.y) / (b.x + b.y) - Math.abs(a.x - a.y) / (a.x + a.y));
  const by = [...rows].sort((a, b) => b.gap! - a.gap!);
  return (
    <Page title="Value finder" intro="Where this board and the public mock drafts disagree. The mocks have been the better guide in past drafts, so read a big gap as a reason to look closer.">
      <PosPicker all value={pos} onChange={setPos} />
      <Card className="mt-4" title="Board rank against mock pick" note={`Players named in at least two mocks and inside the top ${max} on both.`}>
        <div className="h-4" />
        <Scatter dots={dots} xLabel="Mock pick" yLabel="Board rank" x={[1, max]} y={[1, max]} flipY showPos named={8} diagonal="On the dashed line both agree. Above it the board is higher on the player, below it the mocks are." />
      </Card>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Card title="The board likes them more"><List rows={by.filter((p) => p.gap! > 0).slice(0, 10)} /></Card>
        <Card title="The mocks like them more"><List rows={by.filter((p) => p.gap! < 0).reverse().slice(0, 10)} /></Card>
      </div>
    </Page>
  );
}
