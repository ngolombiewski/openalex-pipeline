# Dashboard visual refresh proposal

**Status: first pass implemented** (Q2 quartile panels, Q3 top-share bars, Q3
observation timeline), folded into `docs/dashboard-spec.md`. Optional extensions
A–C were not selected. Written 2026-10-03 against commit `e1494f9`.

## Purpose

Make the existing visual essay more expressive and easier to understand while
preserving its short reading path and static architecture. Recover selected
visual ideas from the earlier dashboard drafts without restoring their live
warehouse queries, multi-page application, or extensive controls.

The reader should still understand the three main findings without interacting.
Additional visual detail should explain a finding or a definition, rather than
simply increase the number of charts.

## Historical basis and current presentation

Commit `ef306b9` replaced the unimplemented Streamlit proposal with the static
Astro presentation. Its predecessors, from `d41ce4a` through `f92ddbd`, proposed
Q2 quartile bands and recent-work shares, and Q3 cohort trends, pooled
comparisons, lifecycle heatmaps, and age-zero diagnostics.

The current page uses two line charts and one scatter plot, with similar
section layouts. Prose is limited to 40rem and charts to 42rem. Q2's coincident
median lines need nested symbols and line patterns to remain identifiable.
Quartiles and top-citation shares are already available in the committed
snapshot and detail tables, but do not contribute much to the visual story.

The recommendation is to bring some of that existing information into view,
and give the charts more room and a more varied composition.

## Recommended first pass

<!-- prettier-ignore -->
| Change | Presentation | Purpose |
|---|---|---|
| Q2 quartile panels | Replace the shared median chart with three aligned small charts | Show the age distribution as well as its median; avoid coincident series |
| Q3 top-share bars | Add a compact supporting graphic below the scatter | Make concentration understandable without knowing Gini |
| Q3 observation timeline | Add a small calendar diagram before the scatter | Explain the cohort and five-year citation window |
| Layout polish | Wider figures, clearer annotation hierarchy, selective side notes | Give the page more visual variety without lengthening its argument |

Q1 retains its current analytical view. Cohort trends and heatmaps are optional
extensions, not part of this first pass.

## Q2: median lines with quartile bands

Replace the single three-series chart with one panel each for AI, CV/PR, and
rest of CS. Each panel contains the annual median line and a lightly shaded
band between the published 25th and 75th percentile ages.

- Keep every annual observation from 2012 through 2025, without smoothing.
- Use identical x- and y-domains across the three panels. The age domain starts
  at zero and includes the largest displayed 75th percentile, with headroom.
  Do not retain the current median chart's fixed 0–10 domain.
- Label each panel directly. Retain the established group colours and median
  marker shapes, so colour is not the only identifier.
- Mark the first and last median values where labels fit. Annual hover details
  may expose all three quantiles; essential values remain available in text
  and the existing table.
- Use three columns only where labels and annual observations remain legible;
  stack the panels on narrow screens. Keep shared scales when stacked.
- Describe the shading as the “25th–75th percentile range of citation-weighted
  ages.” It is not a confidence interval or uncertainty estimate. Discrete
  ages can put more than half the citation weight at or within the endpoints.

This retains the current finding while giving it context. In the committed
2025 rows all three medians are five years, but CV/PR's 75th percentile is eight
years, against ten for AI and rest of CS. The median convergence does not mean
the age distributions are identical.

Keep the compact latest-year shares of citations to work aged at most five
years. Avoid adding a second time-series chart for those shares in this pass.
The citation-event weighting, cited-side classification, calendar-age
definition, and snapshot bound remain visible beside the section.

## Q3: top-citation-share bars

Keep the current subfield scatter as the primary comparison. Add a compact
supporting figure titled along the lines of “How much do the most-cited papers
receive?” for AI and CV/PR in the same 2020 cohort and 2021–2025 window.

Use two directly labelled panels, each with three horizontal bars:

- top 1% of papers;
- top 5% of papers; and
- top 10% of papers.

All bars start at zero on a shared 0–100% citation-share scale and carry their
percentage labels. These are nested populations: bars must not be stacked or
presented as disjoint shares. Group colour identifies the subfield; the bar
labels identify the cutoff. Stack panels on mobile.

Use the published `top1_share`, `top5_share`, and `top10_share` values directly.
For orientation, the committed snapshot contains:

<!-- prettier-ignore -->
| Subfield | Top 1% | Top 5% | Top 10% |
|---|---:|---:|---:|
| AI | 38.4% | 64.7% | 78.2% |
| CV/PR | 33.9% | 59.7% | 73.3% |

These rounded values are design examples, not new hard-coded inputs. Rendered
values come from the snapshot. The figure explains that the cutoff counts all
cohort papers, including uncited papers; gold selects `ceil(k × n_papers)`
papers for fraction `k`. The denominator is all citations received by that
subfield in the stated window. These shares use a different population
definition from the scatter's cited-only Gini.

Retain undefined ratios as “Undefined — no citations,” with no numeric bar.
The existing Q3 table already contains every required value. Do not infer a
full Lorenz curve or a paper-level distribution from these three aggregates.

## Q3: observation-window timeline

Place a small static diagram near the opening explanation, before the scatter:

```text
Publication cohort             Citation observation window
       2020               2021   2022   2023   2024   2025
    excluded              └──── five complete calendar years ────┘
```

Render this as ordinary HTML/CSS or a small inline SVG. Distinguish the
publication year with an outline or hatch and an explicit “excluded” label.
Label the remaining cells “years 1–5.” Derive calendar labels from the selected
cohort and window constants. On narrow screens, use a layout that preserves the
labels without horizontal scrolling or reducing text to an unreadable size.

The accompanying sentence states that these are five equal calendar years
after publication, not each paper's first five years of life. Keep the existing
qualification that the terminal citation year may still be settling.

The diagram explains the current population; it introduces no new measure or
control. Its meaning must remain available as text without JavaScript.

## Page composition and styling

Keep the existing light theme, self-hosted Inter typeface, and semantic group
colours. Improve hierarchy through spacing, scale, and alignment.

- Retain the approximately 40rem prose measure, but allow multi-panel figures
  a desktop width of approximately 64rem. Final dimensions follow browser
  review rather than forcing all charts into one fixed size.
- Use separate height rules for Q2 panels, the Q3 scatter, and compact bars.
  The current shared chart height is not suitable for every visual.
- Give section numbers and short chart titles a consistent visual hierarchy.
- Put a short explanatory note beside a figure only where desktop space
  permits it. On mobile, put it in reading order adjacent to that figure.
- Use subtle panel backgrounds or rules where they clarify grouping. Avoid
  enclosing every paragraph and chart in an identical card.
- Retain qualifications next to the relevant result, without moving them into
  hover content or collapsed Methods.

The introduction stays concise. No additional overview containing miniature
copies of all the charts is proposed. Decorative animation is unnecessary;
any interaction must respect reduced-motion preferences.

## Optional extensions

These are alternatives for a later pass. Each needs selection and a more
specific contract before implementation.

### A. Paired Q3 cohort trends — strongest additional analytical story

Show uncited share and cited-only Gini in two aligned panels across publication
cohorts 2012–2020, always using the same five-year window. Show AI and CV/PR
with fixed identities and every published cohort point. Use separate labelled
scales for the two metrics, not a dual-axis overlay.

The AI endpoints illustrate why this is useful: uncited share falls from
57.6% to 46.4%, while cited-only Gini rises from 0.684 to 0.760. Intermediate
points must remain visible: neither trajectory is strictly monotonic.

Each cohort has a different observation-end year, equal to cohort plus five.
Captions and inspection details must make that clear. These are comparisons
between publication cohorts, not a longitudinal trajectory of the same papers.
Any new comparative headline needs a focused check against the snapshot.

### B. Q3 lifecycle heatmaps — strongest visual departure

Show AI and CV/PR side by side, with publication cohort on rows, cumulative
post-publication years on columns, and uncited share as colour. Use a shared
0–100% colour domain. A fixed metric and two fixed subfields remove the need
for the old draft's metric and subfield selectors.

The complete observation triangle is already present in the snapshot. Cells
beyond the observation boundary are unavailable, not zero; any undefined
observable value needs a separate treatment. Each cell's observation-end year
is cohort plus window. Windows are cumulative ages 1 through N, excluding
publication-year citations.

This adds the most explanation and mobile layout work. It should be included
only if the visual earns that space during design review. A suitable numerical
table and keyboard/touch access to cell values would be part of its contract.

### C. Q1 annotations and definition diagram — smallest additional polish

Label the reviewed troughs and latest complete-year shares on the existing
chart, retaining the dashed partial-year segment. Add a small nested diagram
showing strict AI within broad AI, with CV/PR as the additional component.

Do not stack strict and broad shares: broad already includes strict. Keep the
retroactive-taxonomy qualification. Avoid speculative historical event labels
that could imply a causal explanation for the curve.

## Data and implementation boundaries

All proposed visuals use the existing committed snapshot. No new extraction,
warehouse model, export, API, dependency, or hosting service is required.
Astro, Observable Plot, ordinary CSS, and small inline SVGs are sufficient.

Select and format published measures; do not recalculate quantiles, Ginis,
top-k shares, or pooled statistics. Only ship the selected rows and fields
needed by the rendered page. Existing prose and tables remain available
without JavaScript.

Extend the view-specific contracts only where the new presentation requires
it. Preserve existing snapshot validation, null semantics, partial-year
treatment, and authored-claim guards. New historical comparisons need their
own clearly scoped guards, not a generic chart or narrative framework.

## Verification and acceptance

After approval, write the relevant function contracts, then focused tests, then
implementation. Reuse existing helpers and tables where their contracts fit.

Focused checks should establish that:

- Q2 panels use the selected rows' published quantiles and share axis domains
  covering every displayed band;
- Q3 bars use the correct subfields, cohort, window, cutoffs, and null handling;
- timeline years follow the cohort/window and exclude age zero; and
- any newly authored numerical claims use unrounded snapshot values.

Run frontend type checks, tests, and the static build. Browser review should
cover 1280, 768, 390, and 320px widths, including resize transitions, label and
band visibility, adequate contrast, keyboard access, and JavaScript-disabled
content. Review actual chart geometry as well as page overflow. On mobile,
verify that the added panels do not make the story unduly repetitive or long.

Success means the Q2 distribution and Q3 concentration are easier to read at
a glance, the window definition needs less prose to explain, and the three
main findings remain the obvious reading path.

## Proposed delivery and review

1. Agree on the recommended first-pass scope and whether to select an optional
   extension. The recommendation is to defer extensions initially.
2. Incorporate the approved choices into the dashboard's implementation
   specification. The proposal alone does not supersede the existing contract.
3. Implement Q2 and its layout changes; review the rendered desktop and mobile
   result before applying the remaining composition changes.
4. Implement the Q3 supporting bars, timeline, and remaining layout polish;
   run checks and review the complete page.
5. Publish only after the completed presentation has been reviewed and
   publication is authorized.

No implementation is included in this proposal.
