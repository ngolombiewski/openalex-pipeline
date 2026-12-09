/**
 * Q2 — the age of work receiving citation attention.
 *
 * The chart and the detail table both read `selectQ2`'s view. `q2Facts`
 * supplies every number the Q2 prose states and asserts the claims that prose
 * makes, throwing `SnapshotDataError` when the snapshot no longer supports them.
 */
import { CITED_GROUPS, SnapshotDataError, selectQ2, type CitationAgeRow, type CitedGroup, type Snapshot } from "../data/snapshot.ts";

const FILE = "gold_citation_age_by_year.json";

export interface Q2Point {
  year: number;
  group: CitedGroup;
  p25: number;
  median: number;
  p75: number;
}

/**
 * The Q2 view as chart points, preserving each published p25, median and p75
 * in the view's order (year, then group). No quantiles are recomputed.
 * All panels use q2AgeDomain over the complete view, including when stacked.
 */
export function q2Points(view: CitationAgeRow[]): Q2Point[] {
  return view.map((r) => ({ year: r.citation_year, group: r.cited_group, p25: r.p25_citation_age, median: r.median_citation_age, p75: r.p75_citation_age }));
}

/**
 * Shared age domain for the nonempty validated Q2 view: zero through the next
 * even integer strictly above its largest p75. Includes headroom for labels.
 */
export function q2AgeDomain(points: Q2Point[]): [number, number] {
  return [0, (Math.floor(Math.max(...points.map((p) => p.p75)) / 2) + 1) * 2];
}

export interface Q2Facts {
  firstYear: number;
  lastYear: number;
  firstMedian: Record<CitedGroup, number>;
  lastMedian: Record<CitedGroup, number>;
  /** `share_age_lte_5` in `lastYear`. */
  lastShareLte5: Record<CitedGroup, number>;
}

/**
 * Numbers and checked claims for the Q2 prose:
 *
 * - every group's median citation age is lower in the last year than the first;
 * - in the first year AI's median is above both other groups';
 * - in the last year all three medians are equal.
 */
export function q2Facts(snapshot: Snapshot): Q2Facts {
  const view = selectQ2(snapshot);
  const { citation_age_year_min: firstYear, citation_age_year_max: lastYear } = snapshot.meta.bounds;
  const fail = (claim: string): never => {
    throw new SnapshotDataError(FILE, `Q2 headline no longer holds: ${claim}`);
  };
  const row = (year: number, group: CitedGroup) => view.find((r) => r.citation_year === year && r.cited_group === group)!;
  const byGroup = <T>(pick: (group: CitedGroup) => T) =>
    Object.fromEntries(CITED_GROUPS.map((g) => [g, pick(g)])) as Record<CitedGroup, T>;

  const firstMedian = byGroup((g) => row(firstYear, g).median_citation_age);
  const lastMedian = byGroup((g) => row(lastYear, g).median_citation_age);
  for (const group of CITED_GROUPS) {
    if (lastMedian[group] >= firstMedian[group]) fail(`${group} median did not fall from ${firstYear} to ${lastYear}`);
  }
  if (firstMedian.ai <= Math.max(firstMedian.cv_pr, firstMedian.rest_cs)) fail(`AI's ${firstYear} median is not the oldest`);
  if (new Set(Object.values(lastMedian)).size !== 1) fail(`${lastYear} medians differ`);

  return { firstYear, lastYear, firstMedian, lastMedian, lastShareLte5: byGroup((g) => row(lastYear, g).share_age_lte_5) };
}
