/** Display formatting shared by prose, charts, and tables, and the serialization of embedded chart data. */

/**
 * `value` as JSON safe to embed in a `<script type="application/json">`
 * element: every `<` is written as the JSON escape `\u003c`, so no string can
 * close the element or open markup. Nothing else changes; `JSON.parse` of the
 * result equals `JSON.parse(JSON.stringify(value))`.
 */
export function scriptJson(value: unknown): string {
  return JSON.stringify(value).replaceAll("<", "\\u003c");
}

/** A ratio as a percentage with one decimal place: 0.3504 → "35.0%". */
export function percent(ratio: number): string {
  return `${(ratio * 100).toFixed(1)}%`;
}

/** An integer count with thousands separators: 817426 → "817,426". */
export function count(value: number): string {
  return value.toLocaleString("en-US");
}

/** A Gini coefficient with three decimals. */
export function gini(value: number): string {
  return value.toFixed(3);
}

/** A ratio for detail tables: at most three decimals, trailing zeros trimmed: 0.3504 → "0.35". */
export function tableRatio(value: number): string {
  return String(Number(value.toFixed(3)));
}
