/** Three Q2 panels with shared scales and published quartile bands. */
import * as Plot from "@observablehq/plot";

import { mountChart } from "./mount.ts";
import { type CitedGroup } from "../data/snapshot.ts";
import { COLORS } from "../palette.ts";
import { GROUP_COLORS, GROUP_SYMBOLS } from "../sections/groups.ts";
import { q2AgeDomain, type Q2Point } from "../sections/q2.ts";

function render(points: Q2Point[], group: CitedGroup, width: number, height: number): Element {
  const series = points.filter((p) => p.group === group);
  const firstYear = Math.min(...points.map((p) => p.year));
  const lastYear = Math.max(...points.map((p) => p.year));
  const color = GROUP_COLORS[group];
  return Plot.plot({
    width,
    height,
    marginLeft: 36,
    marginRight: 22,
    marginTop: 28,
    marginBottom: 32,
    style: { fontFamily: "inherit", fontSize: "12px", fontVariantNumeric: "tabular-nums", background: "transparent" },
    x: { label: null, domain: [firstYear, lastYear], tickFormat: "d", ticks: [firstYear, Math.floor((firstYear + lastYear) / 2), lastYear] },
    y: { label: "Age (years)", domain: q2AgeDomain(points), grid: true, ticks: 4 },
    marks: [
      Plot.areaY(series, { x: "year", y1: "p25", y2: "p75", fill: color, fillOpacity: 0.13 }),
      Plot.line(series, { x: "year", y: "p25", stroke: color, strokeOpacity: 0.35, strokeWidth: 1 }),
      Plot.line(series, { x: "year", y: "p75", stroke: color, strokeOpacity: 0.35, strokeWidth: 1 }),
      Plot.ruleY([0], { stroke: "currentColor", strokeOpacity: 0.25 }),
      Plot.line(series, { x: "year", y: "median", stroke: color, strokeWidth: 2.5 }),
      Plot.dot(series, { x: "year", y: "median", stroke: color, fill: COLORS.paper, strokeWidth: 1.75, r: 3, symbol: GROUP_SYMBOLS[group] }),
      ...[firstYear, lastYear].map((year) => Plot.text(series.filter((p) => p.year === year), {
        x: "year", y: "median", text: (p: Q2Point) => `${p.median}`, dy: -13,
        dx: year === firstYear ? 5 : -5, textAnchor: year === firstYear ? "start" : "end",
        fill: color, fontWeight: 700, fontSize: 13, stroke: COLORS.paper, strokeWidth: 3,
      })),
      Plot.tip(series, Plot.pointerX({
        x: "year", y: "median",
        title: (p: Q2Point) => `Citation year ${p.year}\n25th percentile: ${p.p25} years\nMedian: ${p.median} years\n75th percentile: ${p.p75} years`,
      })),
    ],
  });
}

/** Mount one group; the complete view supplies identical domains to all panels. */
export function mountQ2(container: HTMLElement, points: Q2Point[], group: CitedGroup): void {
  mountChart(container, (width, height) => render(points, group, width, height));
}
