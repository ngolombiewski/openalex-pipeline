# Code and test review

**Status: closed 2026-12-09.** R01–R03, R05, R08 and R09 were fixed; all other
findings were accepted at project close. Dispositions and reasons are in
`DECISIONS.md` §13. The text below is the review as written, kept for
archaeology; its resume instructions no longer apply.

## Objective and working agreement

Review all project-owned executable code, tests, and execution configuration for
correctness, efficiency, architectural soundness, and test quality. Prefer a
small set of high-impact improvements over a redesign, but record lower-priority
problems and alternatives too. This is the review stage; implementation and the
post mortem require subsequent discussion. No implementation changes are
authorized by this review request.

Started 2026-10-03 at commit `8587ac78638bebdef3248df24cd61b81c2337943`.
Working tree was clean. Context-document review is excluded. Required
`AGENTS.md` and `OVERVIEW.md` were read for orientation; findings must be grounded
in code and tests. No live production operations are part of this review.

## Coverage ledger

The first whole-repository source-and-test sweep is complete. All 136 tracked
project-owned `.py`, `.ts`, `.astro`, `.css`, `.sql`, `.tf`, and `.mjs` files were
covered, alongside the YAML/configuration below. This includes test bodies,
fixtures, helpers, CLIs, and exploratory scripts, not just public functions or
test names. No implementation changes have been made.

- `src/openalex_pipeline/extraction/` and `tests/extraction/`: complete.
- `src/openalex_pipeline/bronze/` and `tests/bronze/`: complete.
- `src/openalex_pipeline/upload/` and `tests/upload/`: complete.
- `src/openalex_pipeline/orchestration/` and `tests/orchestration/`: complete.
- `dbt/models/`: all six SQL models and four schema/source YAML files; all three
  gold fixture unit tests in `_gold.yml`; complete.
- `dbt/macros/` and all 25 singular SQL tests in `dbt/tests/`: complete.
- `dashboard/src/` and `dashboard/test/`: complete, including chart rendering,
  Astro markup, CSS, provenance, claim checks, and snapshot boundary.
- `tools/` and `tests/tools/`: exporter, both SVG renderers, context-size tool;
  complete. There is no Q1 SVG renderer test file.
- All four `scripts/*.py`: complete; these are exploratory/legacy code and
  were assessed separately from shipped pipeline code.
- All seven `terraform/*.tf`, its provider lock, all three CI/release workflows,
  `dagster.yaml`, `.envrc`, `.env.example`, Python/frontend/dbt configuration,
  and ignore files: complete.
- Package initializers: covered. Dependency manifests and lock structure were
  checked; third-party implementation and vulnerability auditing are outside
  this sweep. No dependency changes or installations were made.
- Generated assets: all four committed SVGs parse as XML; generators were
  reviewed. CSVs and committed dashboard JSON served as test fixtures, not as
  a new analytical reconciliation. Font binaries and licence text are assets,
  not executable source requiring line-by-line review.

Required `docs/dashboard-spec.md` was read before dashboard/exporter review.
Other context documents, archives, and OpenAlex documentation were not reviewed.
No assessment of current gold results or regression against historical results
was performed. No web research, live cloud calls, warehouse execution, deployment,
or browser acceptance sweep was performed.

## Overall assessment and suggested selection

The architecture is appropriately specific: filesystem completion signals,
separate extraction/bronze/upload responsibilities, injected cloud boundaries,
typed analytical outputs, and a static dashboard built from reviewed data. Keep
these. Invalidation's durable marker protocol, real-filesystem bronze tests,
cross-schema checks, Q2/Q3 fixture values, and the dashboard's editorial release
guards are strengths.

The main weaknesses are at boundaries that claim more than they actually
validate, and tests that establish call ordering without exercising interruption
and recovery across real layers. A passing suite does not establish those
properties. No evidence justifies replacing the architecture.

Suggested small fix set for discussion:

1. R01: keep credentials out of connector errors and enabled logs.
2. R02/R03: validate the empty-shard path and persisted resume pointer before
   publishing a completion artifact.
3. R05: reconcile upload-manifest timestamps with the live objects before
   deciding warehouse freshness.
4. R08/R09: validate the history actually used by the record claim and escape
   data embedded in HTML script elements.

R04 needs an explicit durability decision. R06/R07 deserve a focused staging
contract discussion before another extraction/warehouse refresh. P01 is the
most promising small efficiency experiment if ingestion will continue. The
remaining items are recorded for completeness, not a proposed overhaul.

Priority below reflects consequence and repair value, not evidence that the
condition occurred in production. **High** merits resolution or explicit
acceptance; **medium** is a meaningful bounded improvement; **low** is conditional
or small. Reproductions used synthetic data and temporary directories only.

## Findings

### R01 — Credential-bearing network errors are logged and re-raised

**High; reproduced with a synthetic credential.**

**Implemented 2026-10-03.** Connector diagnostics now retain network exception
categories, HTTP statuses and retry counts without raw exception messages,
response bodies or cursors. Malformed-response errors suppress the original
exception in displayed tracebacks. Unexpected failures still propagate unchanged.
Regression tests cover ConnectionError/Timeout exhaustion and recovery, raw and
URL-encoded synthetic credentials, echoed error bodies, and displayed exception
chains. All 80 extraction tests pass; targeted Ruff and Pyright checks pass.
This fixes the production connector; the exploratory downloader observation
below remains separate.

`src/openalex_pipeline/extraction/connector.py:80` places `repr(exc)` into
`last_failure`, then uses it in retry warnings and `RetryExhausted`. A Requests
connection failure can include the request URL; this URL contains `api_key`.
The CLI enables extraction logging and prints the final exception. This breaks
the explicit never-log-the-key contract. It does not require debug logging.

A mocked `ConnectionError('failed URL /works?api_key=SYNTHETIC_KEY')` put the
synthetic secret in both enabled retry logs and the final exception. No real
credential was inspected or used. Tests cover status retries but no network
exception/redaction path.

**Recommendation:** preserve error category and safe diagnostics without raw
URL-bearing exception text, or centrally redact credentials from any retained
text. Include response-body diagnostics in the policy because an error service
may echo request information. Add tests for ConnectionError and Timeout with a
synthetic key and encoded-key variants. Do not merely suppress all diagnostics.

### R02 — A truncated single-page extraction is committed as empty bronze

**High; reproduced.**

**Implemented 2026-10-03.** A zero-byte page must be the sole page and named
`page-0001.jsonl`. Empty frames now pass through the same pre-write integrity
checks and result construction as nonempty frames, rejecting report-count
divergence before any Parquet write and forwarding `count_mismatch`. Regression
tests reproduce a truncated seven-record page, reject invalid empty-page names,
and preserve valid empty shards with either mismatch flag. All 102 bronze/upload
tests pass; targeted Ruff and Pyright checks pass.

`src/openalex_pipeline/bronze/core.py:166–178` treats any single zero-byte page
as a zero-result year, writes the Parquet, and returns before reading the report
or checking `records_fetched`. It also does not require `page-0001.jsonl` and
drops the report's `count_mismatch` diagnostic on this branch.

With an empty `page-0001.jsonl` and a report claiming seven fetched records,
`ingest_year` returned zero rows and left a valid empty Parquet. The subsequent
manifest rebuild raised `IntegrityError`, but the completion file already
existed. Future ingestion skips it; a separately run upload discovers it. The
runner's later check limits propagation in the normal sweep but does not undo
the invalid completion signal.

`test_core.py` tests genuinely empty shards and mismatched nonempty shards,
but not a truncated formerly nonempty singleton.

**Recommendation:** validate the empty-page layout and report count before
writing, and forward the same diagnostics as the normal branch. Regression
criterion: a count mismatch raises and leaves no final Parquet. Keep valid
zero-result years supported.

### R03 — Missing/invalid resume fields can silently finalize or overwrite data

**High; missing-cursor case reproduced.**

**Implemented 2026-10-03.** Resume classification requires an explicit cursor
and a positive integer page number excluding booleans. Storage JSON reads reject
non-object or malformed content as `CorruptedState`; filesystem I/O errors
propagate unchanged. Real-worker/storage tests assert invalid pointers leave
files unchanged, explicit null still finalizes, and interrupted cursor writes
allow first-page and later-page replay with replacement records. No additional
page/pointer consistency rule or durability change was introduced. All 112
extraction tests pass; targeted Ruff and Pyright checks pass.

`src/openalex_pipeline/extraction/storage.py:177–192` reads `cursor` with `.get`.
A missing key is interpreted as explicit JSON null, the finalize-pending signal.
Replacing an in-progress cursor document with `{"next_page": 2}` caused
`worker.process_year` to complete without fetching and write `_YEAR_REPORT.json`.
The count mismatch is deliberately non-blocking, so it cannot protect this path.

The `next_page` check also accepts booleans, zero, and negative integers. These
are not valid 1-based page numbers and can cause overwriting/replaying the wrong
file. `_read_json` promises a dictionary but accepts lists/scalars; such shapes
can instead leak `AttributeError`/`TypeError`. These are diagnosed storage
corruption cases, not unknown implementation failures.

**Recommendation:** require the cursor key, distinguish explicit null from
absence, require a positive integer excluding bool, and validate JSON object
shape at the storage boundary. Also narrow `_read_json`'s blanket OSError
relabeling: a permission or device failure does not establish corrupt content.
Consider a cheap page/pointer consistency check
only if its recovery contract is specified, including a page written before a
crash that prevented cursor advancement. Do not invalidate that valid replay
state. Existing tests cover a numeric cursor but omit these cases.

### R04 — Atomic replacement is not the promised host-crash durability

**High if host/power-loss recovery is required; source-based, not power-fault tested.**

`src/openalex_pipeline/extraction/storage.py:70–82` fsyncs file bytes before
renaming but never fsyncs the parent directory. Its comment assumes that losing
the page rename also loses the later cursor rename. These are separate directory
updates; the code establishes no durable ordering between them. The completion
report has the same issue. Bronze's Parquet writer (`core.py:252`) does not fsync
the temporary file or directory at all.

Process interruption with the host still running is a narrower guarantee than
power-loss durability. The current tests exercise resulting file states, not
durability ordering. In contrast, invalidation explicitly syncs directories
before removing its durable marker.

**Alternatives:** explicitly restrict the guarantee to process interruption, or
make page publication durable before publishing its cursor, and make final
Parquet/report publication durable before treating presence as completion.
Specify directory-creation durability too. Add failure-injection/order tests;
ordinary pytest on a temporary directory cannot prove power-loss recovery.
This is a small protocol correction, not a reason to add a state database.

### R05 — A stale upload manifest can make an outdated warehouse appear fresh

**High; dataflow confirmed and timestamp predicate reproduced.**

**Implemented 2026-10-03.** Manifest validation now requires each configured
year's timestamp to equal its live GCS timestamp. The sensor holds its shared
local-data lock through both convergence and manifest reconciliation. Mismatches
raise `UploadManifestInvalid` with a diagnostic directing a successful upload
sweep to rebuild the derived manifest. A composition test runs real extraction
storage, local Parquets, the upload runner, convergence and sensor predicates
against an in-memory bucket: failed manifest publication is rejected, a later
sweep repairs it without reuploading, and warehouse staleness uses the refreshed
timestamps. Tests also cover per-year matching, reversed row order, older/newer
disagreement, missing live timestamps and lock scope. All 90 orchestration/upload
tests pass. Final verification across the R01/R02/R03/R05 fixes: all 328 Python
tests pass, and full Ruff lint/format and Pyright checks pass. The shared lock
still covers only cooperating local writers.

`src/openalex_pipeline/orchestration/definitions.py:240–260` fetches live object
timestamps for convergence, then discards their values for warehouse freshness
and reads timestamps from the upload manifest instead. `cloud.py:41–88` checks
schema, year coverage, and non-null timestamps, but not agreement with live GCS.

Trigger: upload refreshed Parquets successfully, then fail before replacing the
manifest. All files/objects can be converged while the old, structurally valid
manifest remains. If warehouse tables were built after the old uploads but
before the new uploads, the sensor says "warehouse is fresh". A successful later
sweep repairs the manifest; the condition is not necessarily permanent, but
sensor convergence alone does not recover it. The sensor also releases its
shared lock before reading the manifest, allowing cooperating writers to change
the state between these observations.

Local predicate example: upload time Oct 1 and table time Oct 2 says fresh;
live object time Oct 3 with that same table says stale. No cloud run was made.
Sensor tests stub both predicates independently, so they cannot catch this
disagreement. Upload tests do not simulate a manifest-write failure.

**Recommendation:** compare manifest timestamps per year with the already
fetched live metadata under one shared-lock observation, or use validated live
timestamps for freshness while explicitly handling an incomplete manifest.
Retain the manifest as a derived projection. This does not require atomic
multi-year cloud snapshots. Add a failed-manifest-publication integration test.

### R06 — Wrong nested JSON shapes can become missing analytical data

**Medium; bronze acceptance reproduced, downstream consequence established by
SQL inspection rather than a BigQuery run.**

Bronze intentionally lands nested fields as strings. A valid outer record with
`counts_by_year: {}` and `primary_topic: []` was ingested as `'{}'` and `'[]'`.
That is acceptable only if the parsing layer diagnoses the wrong shapes.
`dbt/models/staging/stg_works.sql:64–123` uses JSON path/array extraction without
checking top-level nested shape. A non-array `counts_by_year` produces no array
entries; downstream `assert_citation_age_source_valid.sql` unnests the already
parsed array and therefore has nothing to reject. Wrong topic shapes similarly
become missing classification. Several other SAFE scalar casts have no matching
parse-failure assertion; dates are the notable exception.

**Recommendation:** add source-boundary checks for the nested shapes and critical
casts actually used by analytics, especially `counts_by_year`. State which
missing/null forms are legitimate and which are corruption. Use staging fixture
tests with wrong shapes as well as valid empty arrays. Do not duplicate all
validation in bronze or reject legitimately sparse source fields indiscriminately.

### R07 — Filtering before deduplication can resurrect an older eligible version

**Medium; source-based semantic decision.**

`dbt/models/staging/stg_works.sql:36–38,138–141` removes retracted/paratext/null
status records before ranking duplicates by `updated_date`. If a cursor replay
contains an older eligible version and a newer retracted version of the same
ID, the newer row is removed and the old row survives. Thus "keep the freshest
work and exclude retracted works" and "keep the freshest eligible version" are
different contracts. The code explicitly implements the latter. No fixture
test pins this choice.

**Recommendation:** discuss whether eligibility should follow the newest
observed version. If so, apply the publication partition bound early, deduplicate,
then apply status filters. If the current interpretation is intended, keep it
and explicitly test it. Also avoid assuming equal timestamps guarantee identical
payloads: `row_number` has no deterministic tie-breaker when conflicting versions
share a timestamp. A conflict check or stable secondary key is an alternative;
no evidence of such conflicts in current data was gathered.

### R08 — Full-history Q1 record claims accept holes before 1980

**Medium; reproduced.**

`dashboard/src/data/snapshot.ts:389–408` requires both variants only from 1980.
Bounds checks establish min/max, not complete historical coverage.
`dashboard/src/sections/q1.ts:101–112` makes a record claim using every supplied
historical row, without asserting the history is complete. The exporter's
`check_bounds` also only checks endpoints, and the dbt Q1 tests do not establish
an independent complete source-to-output grid.

Probe: set a synthetic 1955 broad share to 0.99; the record guard correctly
rejects it. Remove that row and update the recorded row count; both
`parseSnapshot` and `q1Facts` accept the incomplete history. This is an unchecked
input to an authored claim, even though the plotted range remains complete.

**Recommendation:** validate both variants over the full history used by the
claim, with an explicit policy for publication years with no source works.
Alternatively narrow the claim to verified coverage. Add a missing pre-1980
variant test, not another copy of the plotted-view test.

### R09 — Q3's embedded JSON is not safe HTML serialization

**Medium; unsafe serialization reproduced, no browser exploit attempted.**

`dashboard/src/components/Q3.astro:78` uses
`set:html={JSON.stringify(points)}` inside a script element. The points include
upstream `subfield_display_name`. JSON stringification does not escape `<`:
a name containing `</script>` closes the HTML element even with
`type="application/json"`, corrupting the page and potentially injecting markup.
Astro's normal escaped table rendering does not protect this raw insertion.
The same embedding pattern exists in Q1/Q2, although their current point fields
are numbers, booleans, and validated enums.

This is a frozen, manually reviewed snapshot, not a live anonymous input path,
which substantially limits exposure. Still, the fix is cheap and avoids relying
on review to detect unsafe string content.

**Recommendation:** escape `<` as `\u003c` in the serialized JSON before embedding
it, or use a serialization mechanism with an explicit HTML-safe contract. Add a
synthetic closing-script label test and verify it remains data. Do not sanitize
away legitimate display-name characters.

### R10 — API envelope validation is incomplete

**Medium; wrong `results` shape reproduced.**

`src/openalex_pipeline/extraction/connector.py:83–95` checks the envelope and
`meta` are dictionaries, but accepts non-list `results`, non-string live cursors,
and non-integer counts. A mocked successful response with `results: {}` returned
a dictionary through the declared `list[dict]` contract. An empty dictionary can
flow through the worker as an empty page; other malformed shapes fail later,
potentially after initialization, with unrelated errors.

**Recommendation:** validate the small pagination envelope at the connector
boundary before filesystem mutation. Keep detailed work-field/schema checks in
their existing layers. The tests deliberately normalize a missing API
`next_cursor` to null; changing that established policy needs a separate decision
and is not necessary to fix malformed result types.

Also, Requests follows redirects by default, while the contract promises a
non-retryable 301. The test supplies 301 without a Location header, so it does
not exercise an actual redirect. Either explicitly disallow redirects or
document/test the intended redirect policy. This is a contract mismatch, not
evidence of a currently failing OpenAlex endpoint.

### R11 — Scoped ingestion does not enforce one corpus across the landing zone

**Medium; reproduced with disjoint single-year runs.**

`bronze/core.py:assert_query_homogeneity` checks only the years passed to the
runner. Ingesting 2001 with field filter 17 and then 2002 with field filter 18,
each through a separate `bronze.runner.run(..., [year])`, succeeded and left both
Parquets in one bronze directory. `upload.core.discover_years` then returned both
years. Checking the union of years correctly raised `IntegrityError`, but neither
single-year invocation performs that check.

Normal orchestration over a fixed full year range catches this; the gap is the
supported scoped CLI path. It weakens the stated landing-zone-wide corpus
isolation property. Existing tests only mix queries inside one requested range.

**Alternatives:** make dedicated roots per corpus an explicit caller precondition
and accept this limit, or check all completed shards in the landing root before
publishing any scoped output. Do not change the desired scope of ingestion or
the derived manifest merely to widen the corpus-identity check. Add a two-run
test if enforcing the global invariant is selected.

## Other correctness and operational observations

- **O01 — Initialization is not resumable at every interruption point (medium,
  accepted limitation in current tests).** `initialize_year` publishes metadata
  and cursor before the first page. Interruption there leaves a layout the
  classifier rejects. The invalidation requester also calls that classifier,
  so it cannot repair this state through the normal refresh request. An explicit
  recovery procedure is sufficient for a concluded project; if continued operation
  warrants it, support only a precisely defined zero-page initial checkpoint or
  stage the initial directory before publication. Do not silently classify
  arbitrary partial metadata as fresh.
- **O02 — Freshness is time-based, not content-based (medium, design tradeoff).**
  `upload/core.py:should_skip` can skip changed files restored with an old mtime
  and can repeatedly upload when the local clock is ahead of the server.
  Same-row-count stale bronze also passes its manifest count check. Preserve the
  simple protocol if controlled local writes are the actual operating model;
  explicit invalidation or stored content fingerprints are alternatives if
  backups/manual replacements become supported workflows. Size checks alone
  cannot establish equality.
- **O03 — Warehouse readiness is not a successful-build certificate (medium,
  design tradeoff).** Table modification times do not prove tests passed, model
  code is current, or all tables belong to one successful build. The upload-time
  run key will not schedule an independent retry after its retry budget is
  exhausted without a new upload. Single-step rebuilds can also leave newer
  upstream tables than downstream ones while all exceed the upload time.
  Retain manual reviewed release/build policy, or introduce a narrowly defined
  on-disk successful-build record if automatic readiness must mean more. Do not
  infer success from timestamps. No general warehouse versioning system is
  recommended for this project.
- **O04 — Locks only protect cooperating local computes (medium, design
  tradeoff).** Standalone runners/CLIs do not acquire the orchestration lock;
  fixed `.tmp` names then make concurrent writes unsafe. A warehouse build does
  not hold a lock against upload, and sensor preflight cannot reserve future
  state. Operationally forbid concurrent CLI writers/build-refresh overlap, or
  extend locking to the entry points that users actually invoke. A distributed
  lock is unnecessary for the current single-host arrangement.
- **O05 — Year scope differs between bronze and upload (low/conditional).** Bronze
  scopes its manifest to configured years, upload discovers every numeric
  Parquet, and the sensor requires exactly the configured set. Narrowing config
  while older Parquets remain creates a manifest the sensor rejects. Discovery
  also normalizes noncanonical numeric filenames (`02026.parquet` becomes
  `2026.parquet`) without retaining the actual path and does not require a
  regular file. State that bounds/names are immutable for an instance, or reject
  unexpected names/scope before upload. Do not silently delete out-of-scope data.
- **O06 — Null manifest years leak an unrelated exception (low; reproduced).**
  `orchestration/cloud.py:82` sorts an actual year set containing `None` and an
  integer to format its error; Python raises `TypeError` instead of
  `UploadManifestInvalid`. Check null keys before set comparison or use safe
  formatting. Current tests cover null timestamps, not null year keys.
- **O07 — dbt import preparation depends on mutable checkout state (low).**
  `dbt_prep.py:43` treats existence of `dbt_packages/` as sufficient; a partial
  install or changed package lock causes a parse failure rather than preparing
  current dependencies. Parsing at definitions import also makes test collection
  and read-only graph inspection perform disk I/O, and relies on dbt living
  beside the source checkout. Explicit preparation with a lockfile check is an
  alternative if this becomes painful; a service/container abstraction is not
  warranted. The clean-checkout test copies any existing `dbt_packages`, so it
  does not independently exercise a genuinely absent dependency installation.
- **O08 — Production automation remains armed by default (operational decision).**
  All three automations default to RUNNING and the dbt resource targets prod.
  That is deliberate and tested. For a concluded project, explicitly decide
  whether it should remain an operating service or become a reproducible frozen
  demonstration. Monthly refresh only touches the configured final year and
  does not advance historical citation snapshots or calendar bounds. Nothing
  was started, stopped, or reconfigured in this review.
- **O09 — Export replacement has a recovery gap (low; documented tradeoff).**
  `tools/export_dashboard_snapshot.py:346–348` moves the old directory aside,
  then installs the new one. An ordinary second-rename failure, as well as a
  process crash, leaves `data/` absent; old data survives in `.data-old-*`.
  Cleanup failure can report failure after a new snapshot was installed. Add
  restore-on-caught-rename-failure and precise recovery diagnostics if exports
  will continue. Do not describe it as an all-or-nothing transaction. Existing
  tests cover successful replacement and pre-write validation, not filesystem
  failures. Concurrent exports are also outside the current manual contract.
- **O10 — Provenance validation has small semantic gaps (low).** Snapshot metadata
  only type-checks `source_modified_at`; it does not validate those timestamps.
  `Date.parse` can normalize some impossible calendar dates, and whitespace-only
  revisions pass the nonempty-string checks. The exporter also assumes non-null
  table modification timestamps. Add narrow checks if provenance will be an
  automated trust boundary; no need for a generic metadata framework. The
  exporter's modification-time bracketing cannot certify one coherent successful
  warehouse build, so its manual no-build-overlap precondition remains necessary.
- **O11 — Decimal threshold boundary tests select a favourable binary value
  (low; reproduced).** `q3Facts` rejects synthetic uncited shares 0.2 and 0.3
  because their JS difference is `0.09999999999999998`. The existing inclusive
  threshold test explicitly chooses 0.304 minus 0.204 because that subtraction
  equals 0.1 in floating point. If the editorial contract means decimal 10
  percentage points, specify a small comparison tolerance and test both sides.
  Otherwise document binary-number comparison. Do not round source measures
  before checking claims.
- **O12 — Fixed chart geometry needs release-time review (low).** Q2's y-domain
  is fixed at 0–10 (`q2-chart.ts:90`) but claim checks allow intermediate medians
  outside it. Q3 label coordinates are hand-placed for this snapshot, not
  recomputed when data changes. These are reasonable for a frozen release, but
  numerical claim checks alone do not certify a new chart layout. Add a domain
  guard or derive Q2's upper bound; retain manual Q3 layout review. `mount.ts`
  only redraws on width changes, so height-only changes are ignored; observer
  disposal matters only if the site later gains page navigation/unmounting.
- **O13 — dbt's storage grant includes Terraform state (medium, limited scope).**
  `terraform/iam.tf` grants the dbt identity objectViewer on the entire bronze
  bucket; `versions.tf` stores state in that same bucket. The query identity can
  therefore read state objects, not just bronze data. No state or secrets were
  inspected. Consider a narrower object-read condition or a separate state
  bucket if identities are shared more widely; account for required listing
  permissions before changing IAM. This is a least-privilege improvement, not
  evidence of public exposure.
- **O14 — Frozen-result retention is outside infrastructure guards (medium,
  explicit tradeoff).** Prod analytics uses `delete_contents_on_destroy=true`
  without a dataset `prevent_destroy`; the bucket guard only covers bucket
  destruction. Raw objects are overwritten on refresh and no object-versioning
  policy is declared here. Rolling source histories mean old analytical states
  cannot always be regenerated later. Keep committed aggregates for publication;
  preserve a source snapshot separately if exact future reproduction is a goal.
  Do not enable broad retention/versioning without discussing storage impact.

## Efficiency and architectural alternatives

- **P01 — Reuse HTTP connections (promising, unbenchmarked).** Each production
  `connector.fetch_page` attempt calls top-level `requests.get`, which does not
  preserve a session between pages. Thousands of sequential pages pay avoidable
  connection setup. A run-scoped `requests.Session`, closed on exit and injected
  through the existing connector seam, is a contained alternative. Benchmark
  request latency and rate-limit behaviour first; no parallel extractor is
  justified. The legacy downloader already uses a Session, but its other retry
  and checkpoint semantics should not be transplanted.
- **P02 — Bronze holds a full year in memory and rereads all IDs every sweep
  (unbenchmarked).** `core.py:184–188` collects all 21 columns before writing;
  `manifest.py:134` loads every ingested year's ID column and recomputes distinct
  counts even on a no-op daily sweep. This makes peak memory proportional to the
  largest year and steady-state work proportional to the whole corpus. Measure
  RSS and manifest runtime first. If material, stream into a temporary Parquet,
  validate before rename, and/or carry immutable diagnostics in that file's
  metadata while continuing to derive the manifest from disk. Do not replace
  meaningful count checks with an authoritative manifest cache.
- **P03 — Avoid duplicate GCS metadata calls (small).** `upload_year` uses
  `exists()` and then `reload()` for every existing object. A single metadata
  lookup with a specifically handled NotFound can serve both purposes. A full
  listing is another option only if measurements justify the added interface.
  Current fake-bucket tests do not assert call counts or failure behaviour.
- **P04 — Q3 repeatedly expands the same annual citation arrays (measure first).**
  `q3_paper_windows` expands each work across all ages then joins all eligible
  annual entries for each cumulative window. Both gold models run it, and both
  independent reconciliation tests intentionally repeat similar work. A dense
  annual per-paper grid with a cumulative window sum, or one persisted
  intermediate reused by the two models, could reduce repeated work. It also
  adds complexity/storage and must retain zero-citation papers and independent
  test oracles. No BigQuery bytes/slot-time measurement was made, so this is not
  an established bottleneck. Keep the current exact frequency-based Gini/top-k
  calculation; it avoids ranking all tied papers and has meaningful fixtures.
- **P05 — Duplicate Q3 metric SQL is tolerable but load-bearing.** The group and
  subfield models duplicate most concentration arithmetic. A narrowly scoped
  metric macro could reduce drift, but would make the SQL harder to inspect and
  increase shared-failure risk. Existing cross-grain/additive tests plus separate
  expected fixtures are a reasonable alternative. Do not extract a generic
  analytical framework just to reduce line count.
- **P06 — Dashboard data-selection complexity is harmless at this scale.**
  Repeated `find`/`filter` calls in selectors and claim helpers are quadratic in
  small displayed grids, not in the raw research corpus. Keep the straightforward
  code. The built shared JS chunk is 257,246 bytes (85,206 gzip), largely chart
  code; HTML is 54,742 bytes (12,693 gzip), and the font is 48,256 bytes. These are
  local byte measurements, not live transfer or first-load timings. A static SVG
  chart approach could reduce JS but sacrifices the present inspection behaviour
  and is not justified by these numbers alone. No framework rewrite recommended.
- **P07 — Configuration is intentionally deployment-specific.** Hard-coded
  service-account identities, partition ranges, dataset names, and site origin
  coexist with a configurable GCP project. That does not make this a portable
  deployment template. Keep the specificity unless a second deployment is
  actually needed; then consolidate only the values that must vary together.
  In particular, advancing years also requires revisiting staging's hard-coded
  publication-year test and partition range, not only changing an env var.

## Test-suite assessment

The suite provides useful behavioural protection, especially bronze's real
Polars/filesystem integration, two-process lock tests, invalidation layouts,
schema mirrors, Q2 weighted quantiles, Q3 zero/tie/boundary cases, and dashboard
claim failures. Retain those. Improvements should target missing failure modes,
not inflate test counts.

- **T01 — Exercise extraction across real storage boundaries.** All worker tests
  replace storage with `FakeStorage`; storage tests independently construct
  states. Add a small integration matrix that interrupts first-page creation,
  page replacement, cursor advancement, and final report publication, then runs
  the real worker again. Include changed replay pages and ensure no duplication,
  omission, or false completion. Test R02/R03 at their actual filesystem seams.
  Call-order assertions alone do not establish recoverability.
- **T02 — Test upload and sensor composition under failure.** Add manifest-write
  failure after successful object uploads, an old-but-well-typed manifest,
  client errors, null metadata keys, and lock-scope observations. Current upload
  tests say the manifest is written last but only inspect its eventual presence;
  they do not actually record ordering. Sensor helpers stub convergence and
  staleness booleans independently and miss R05.
- **T03 — Strengthen staging/silver/Q1 fixtures before more gold invariants.**
  There are three dbt fixture tests, all for Q2/Q3. There are no equivalent
  fixtures for staging's status/dedup/JSON behaviour, silver null-subfield
  classification, or Q1 numerators/denominators. Q1's strict-versus-broad test
  uses an inner join, so missing counterparts pass; shares are range-tested but
  not independently reconciled with counts/source. Silver's classification
  expressions compare against nullable subfield expressions, so SQL UNKNOWN
  does not reject a wrongly true flag on a null subfield. Add explicit expected
  null classification and a compact Q1 source oracle. These are more valuable
  than further tests of dataclass field storage.
- **T04 — CI parses dbt but does not execute its analytical tests.** The Python
  suite and `dbt parse` cannot establish BigQuery SQL behaviour. This is an
  intentional credential-free CI boundary, not proof the SQL fixtures ran.
  Retain a controlled dev-build validation step for SQL changes, with known
  publication bounds; do not automatically grant PRs prod access. The current
  review did not run a cloud build.
- **T05 — Some tests over-pin implementation or under-test their description.**
  `test_fetch_page_contract_signature` asserts literal string annotations,
  constraining harmless type/import refactors. `test_models.py` mostly checks
  dataclass assignment. `test_write_manifest_roundtrips_and_overwrites` builds
  its supposedly "narrower" second manifest with the same single year, so it
  does not test removing rows. Retain useful API contracts but prefer observable
  behaviour and genuinely different replacement inputs. No mass test rewrite.
- **T06 — Exporter tests need failure preservation and billing configuration.**
  Validation failures are generally tested with no existing snapshot; add one
  existing snapshot and assert it remains byte-for-byte unchanged. Inject rename
  failure for O09. FakeClient accepts but ignores `job_config`, so the billed-byte
  guard could disappear without a test failing. Assert the pinned limit; no real
  billed query is needed. Date/null timestamp cases are also missing.
- **T07 — Dashboard helper tests are not rendered-component tests.** "Chart/table
  agreement" checks point mappings, not the Astro markup or actual SVG. That is
  consistent with the chosen small suite, but safe JSON embedding and fixed
  domain/geometry need a rendering check or explicit manual acceptance. R08 and
  O11 show important gaps in otherwise strong claim tests. Add those focused
  cases before considering a browser test framework.
- **T08 — Small test hygiene issues (low).** Multiprocess lock tests have short
  wall-clock thresholds and lack `finally` cleanup if an assertion fails;
  synchronize process readiness and always join/terminate test children. Some
  settings tests instantiate with kwargs while still loading repository `.env`;
  explicitly disable dotenv loading for unit construction tests to reduce
  environment dependence. No flakiness was observed in this run.

## Exploratory scripts and utility observations

These are lower priority than production findings; preserve them as experiments
or remove/archive them deliberately rather than refactoring them into another
pipeline.

- `scripts/openalex_downloader.py`: superseded 20-column selection lacks
  `updated_date`; checkpoints identify the filter but not selection/page
  contract. It silently skips missing IDs, can retry 429 indefinitely, and its
  signal flag is not checked inside that retry loop. Network errors may expose
  the API key as in R01. A failed checkpoint advance followed by an empty replay
  can leave an old batch file, while in-memory counts follow the empty replay.
  Atomic renames here are not fsynced. These behaviours should not be considered
  a supported alternative ingestion path.
- `scripts/build_topics_tree.py`: requests have no timeout, pagination trusts
  the reported total even if pages become empty, and failed exact field-name
  matching silently chooses the first search hit. Add timeout/empty-page failure
  and explicit selection if reused. Its usage text names a different script.
- `scripts/diagnose_downloads.py`: the module describes itself as pure although
  functions perform filesystem and network I/O. The default API key is captured
  at import time; an unexpected empty results page terminates collection and
  leaves only a count discrepancy as evidence. It retains all IDs and repeatedly
  creates sets for pairwise comparisons. Acceptable for bounded diagnostics,
  unsuitable as an integrity oracle without checking completeness.
- `scripts/bronze_ingest_spike.py`: broad catches are appropriate for its stated
  purpose of observing parser behaviour, but it retains complete frames for
  multiple years and concatenates them; large samples can exhaust memory.
  First-page schema checks are not proof of full-shard schema consistency. Keep
  the distinction between experiment and production validation.
- `tools/context_size.py`: `--cpt` accepts zero, negative, NaN, and infinity;
  zero/NaN can crash, negatives yield meaningless token counts. Validate a
  finite positive value in CLI parsing. It reads whole text files into memory,
  which is fine for the default tracked-source scope but can be costly with
  `--no-git`. Existing tests cover ordinary custom ratios, not invalid ones.
- `tools/render_q1_chart.py`: any unknown variant is treated as broad, partial
  flags are not checked for consistency, and fixed axes assume this committed
  data. No tests cover it. `render_q3_chart.py` checks its fixed cell and IDs but
  accepts nonfinite/out-of-range numeric ratios and makes authored claims
  without the dashboard's guards. The two CSV-based SVG pipelines are separate
  publication inputs from dashboard JSON; there is no automated equivalence
  check. If these charts will be regenerated, add small loader/claim tests or
  derive both from the same reviewed snapshot. No need to retrofit a plotting
  framework for frozen illustrations.

## Verification

- Python: **277 passed**, 28.18 seconds, using the installed environment and
  `uv run --no-sync pytest -q` with a placeholder GCP project, `DBT_PROFILES_DIR=dbt`,
  and logs directed to `/tmp/openalex-review-dbt-logs`. The first sandbox attempt
  hit uv's read-only cache; the retry received approval. Definitions import
  performed its normal dbt parse; no dbt build or automation service was started.
- Ruff lint and format: passed; 70 Python files already formatted.
- Pyright: zero errors/warnings. Its update-available notice was informational;
  dependencies were not changed.
- Terraform: `terraform fmt -check -recursive terraform` passed. No init, plan,
  apply, or provider-backed validation was performed.
- Dashboard on Node **24.21.0**: `npm test`, `npm run check`, and `npm run build`
  passed. Astro checked 26 files with zero diagnostics. The default Node test
  invocation reported six file-level successes; explicitly importing the six
  test modules in one process additionally reported **71 individual tests and
  16 suites passed**.
- Synthetic local probes confirmed R01, R02, R03, R08, R10, R11, O06, and O11; R05's
  two timestamp predicates and R09's unsafe string serialization were exercised.
  R06's acceptance of wrong nested shapes into bronze was exercised. Probes
  were inline/temporary, not committed test changes.
- Negative hypothesis checked: Polars rejected fractional, boolean, and numeric
  string values in the integer citation column; no scalar-coercion defect was
  found for those cases.
- All four generated SVGs parsed successfully. Build artifact byte sizes are
  recorded under P06; no network-performance claim is inferred from them.
- SQL models/tests were read but not executed in BigQuery. No live API behaviour,
  cloud IAM, actual production artifacts, power-loss recovery, dependency
  vulnerabilities, or browser accessibility/layout was certified.
- Only `REVIEW.md` was added to the repository. Tests/builds generated normal
  ignored local artifacts. No commit was created.

## Resume instructions

The source sweep is complete; the next step is the owner's review of priorities,
then design/specification of the selected fixes. Preserve finding identifiers.
Before resuming, compare the current tree with the reviewed commit; changed
files need a delta review. Findings are proposals, not authorization to implement.

For a deeper follow-up, the highest-value evidence would be real-storage
interruption probes (R03/R04/T01), upload/sensor composition under a failed
manifest publication (R05/T02), and a controlled dev-only SQL fixture build
after deciding R06/R07. Full-corpus performance benchmarks and browser acceptance
are optional follow-ups, not unrecorded work claimed by this sweep.

Keep probes local and temporary. Do not start Dagster automation, build prod,
export snapshots, deploy infrastructure, or implement fixes under this review
authorization. The post mortem has not started; it should follow discussion of
the review, including which limitations are consciously accepted at project close.
