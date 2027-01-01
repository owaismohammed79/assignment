# PBL Program Intelligence & Grant Reporting Assistant

Local app for the Mantra4Change pre-interview assignment. It turns the July–September 2025 synthetic PBL CSVs into a program review dashboard, deterministic risk labels, a monthly review summary, and a grant reporting section.

The app runs fully with no `GROQ_API_KEY`. Missing key means AI is off and narratives use the neutral template.

## Setup

Python 3.11+ and Node.js 20+ are required.

```bash
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
cd frontend && npm install && cd ..
.venv/bin/python scripts/import_data.py
```

Then, in two terminals:

```bash
.venv/bin/uvicorn backend.api.app:app --reload --host 127.0.0.1 --port 8000
cd frontend && npm run dev
```

Open http://127.0.0.1:5173. The Vite dev server proxies `/api` to the backend.

Equivalent Make targets: `make install`, `make import`, `make backend`, `make frontend`, `make test`.

Environment variables:

- `GROQ_API_KEY` — optional. Copy `.env.example` to `.env` if you want the monthly summary to try Groq.
- `AI_ENABLED=false` — optional override.
- `PACKAGE_ROOT` / `DB_PATH` — optional path overrides. Defaults live in `config/app.yaml`.

No secrets are stored in the repo.

## Architecture overview

```
CSV package
   │
   ▼
scripts/import_data.py  →  validate schema  →  SQLite (data/app.db)
   │                                           school_response (source of truth)
   │                                           grant_* tables
   │                                           geo_rollup (raw sums/counts)
   ▼
FastAPI  →  metrics / risk / grants / narrative
   │
   ▼
React + TypeScript (Vite)
```

Backend layout: `backend/ingest`, `metrics`, `risk`, `grants`, `narrative`, `api`. Route handlers stay thin; formulas live in plain functions.

The frontend is React + TypeScript with Vite. Next.js is not used.

## Data model

- `school_response`: the three monthly school CSVs concatenated, with a `month` column (`2025-07`, `2025-08`, `2025-09`). Long survey headers are renamed to snake_case in `backend/ingest/columns.py`.
- `grant_finance`, `grant_performance`, `evidence_media`: grant CSVs kept as separate tables.
- `grant_district`: `covered_districts` split on import.
- `geo_rollup`: keyed by `month`, `district`, `block`, `grade`, `subject`, with explicit `All` for district, block, grade, and subject. District rows use `block = All`. The unfiltered program row uses `district = All` and `block = All`. The table stores raw sums and counts only. Rates, scores, and labels are computed when reading. `All` rows are computed directly from `school_response`, never by summing grade rows, because a school that declared Classes 6 and 7 appears under both grades.

The file's `Derived:` columns are imported only for validation checks. They are never shown as application output.

## Assumptions

- About 2,560 of 6,900 rows record attendance for classes or subjects the school did not declare. Unfiltered totals use every recorded enrollment and attendance column, which matches the file's derived totals and the grant performance file. Grade and subject filters trust the declared `classes` and `subjects` and count attendance only for what was declared. Combined values (`Classes 6 and 8`, `Math and Science`) count under each grade and subject.
- 1,195 rows are "PBL not conducted" (all-zero attendance, enrollment still filled).
- Enrollment is 402,142 in every month.
- `finance_note` is "Within plan" on every row, so it is ignored.
- Grade/subject school counts: a school counts if it declared that grade or subject. Not-conducted schools (`Not conducted` / `Not applicable`) stay in the totals under every grade and subject filter.
- Grade/subject filters recompute district rankings, block rankings, and the follow-up list.
- Evidence index: the CSV has 9 rows (6 `image`, 3 `news_clipping`). Architecture notes that mentioned 7 images are not used.
- Grant period is 2025-07-01 to 2025-09-30 (92 days). Time elapsed is 31/92 in July, 62/92 in August, and 100% in September.

## Why Python, FastAPI, and pandas

The brief prefers TypeScript. The frontend is TypeScript. The backend is Python because the work is tabular aggregation over CSVs. pandas keeps the metric code short, testable, and easy to explain in the live review. FastAPI serves the computed JSON.

## Metric formulas

- Total schools: count of schools in the current filter.
- Participating schools: `pbl_conducted = Yes`.
- Participation %: participating schools ÷ total schools.
- Evidence-submission %: schools with `evidence_submitted = Yes` ÷ **total schools**, the same denominator as participation %. This matches the grant performance file (AA July 341 ÷ 661 = 51.59%).
- Total enrollment: sum of enrollment for the classes in the filter.
- Attendance: sum of attendance for the classes and subjects in the filter.
- Attendance %: attendance ÷ (enrollment × number of subjects in the filter). Sum first, then divide. If the subject filter is All, the multiplier is 2. If the subject filter is Math or Science, the multiplier is 1.
- **Attendance denominator rule:** schools that did not run PBL stay in the denominator. Attendance % measures reach across enrolled students, not only participating schools. This matches the file's derived rate and the grant performance file (all enrollment × 2). The attendance card tooltip states the same rule.
- Month-over-month: current rate minus previous rate, in percentage points. July is `n/a`. Enrollment has no month-over-month change because it does not change.
- District ranking, block ranking, and the follow-up list show 10 rows per page, with Previous / Next and a page count. Changing a filter returns each table to page 1.

## Risk logic and thresholds

Thresholds live in `config/app.yaml` with version `v1`:

- On Track ≥ 75%
- Behind 60% to < 75%
- At Risk 35% to < 60%
- Critical < 35%

Each indicator gets its own label and a reason built from the config values, for example `At Risk: attendance 52.6% is below 60% (thresholds v1)`.

Geography and filter overall score:

`score = 0.20 × participation % + 0.35 × attendance % + 0.45 × evidence %`

Weights live in config next to the thresholds. The score uses the same cutoffs. Each indicator's own label is shown next to the overall label. If any indicator is Critical, the overall label cannot be better than At Risk. Reason text shows the score and names the weakest indicator, for example `Behind (score 68.2%): evidence 41.0% is At Risk.`

This overall label differs on purpose from the data's attendance-only `Derived: Risk status`.

Follow-up lists Critical and At Risk geographies first, then sorts by how far the score sits below the On Track cutoff.

## AI workflow

Tier 2 option 1 is the monthly review summary. Flow: deterministic calculations → structured insights → generated narrative.

- Code computes every number, month-over-month direction, and a tone label for participation %, evidence %, and attendance %.
- The model receives tone labels and placeholder names such as `{attendance_delta}`, `{month}`, and `{priority_blocks}`. It does not receive raw numbers.
- If the model writes any digit of its own, invents a placeholder, or drops a required section, the output is rejected. Known geography names and month labels are stripped before the digit check, because block names such as `District T - Block 001` contain digits that are not invented metrics. Unicode hyphens in headings such as Month‑over‑month are treated as the required section name.
- Groq calls set `max_completion_tokens` and a low `reasoning_effort` so gpt-oss can finish the summary instead of returning empty content.
- A rejected draft records `fallback_reason` in the API payload and logs, then the next Groq model is tried. The template is used only after both models fail.
- Provider and ordered models are in config: `openai/gpt-oss-120b`, then `openai/gpt-oss-20b`. On 429, timeout, or unavailable, the next model is tried once.
- Final fallback is a neutral template with no tone or sentiment words. The same template is used when AI is off or `GROQ_API_KEY` is missing.
- Each response carries `source: "ai:<model>"` or `"template"`. The UI shows the source.
- The AI toggle in the header lets a review show that deterministic views still work with AI disabled.

The grant report section is a deterministic fact summary. It does not call a model.

## Grant reporting approach

- Utilization is computed from units: cumulative utilized ÷ approved, per line and in total. The file's rates are off by up to 1.1 points and are not used as the displayed figures.
- Pace gap = utilization % − time elapsed %. Band is ±10 percentage points in config. Overspent if gap > +10, Underspent if gap < −10, otherwise On pace. Reason text shows both numbers and the gap, for example `Underspent: 80.2% spent vs 100% of period elapsed (-19.8 pts).`
- Outcomes (completion, evidence, attendance) are computed from `school_response` filtered to the grant's four districts. The computed number is the main figure, with a match/mismatch badge against the performance file. A mismatch is flagged in the report text.
- Money status and program-results risk stay separate.
- `image` records are evidence assets. `news_clipping` records are synthetic media records. Each card shows a thumbnail, title, caption, usage note, and a "Synthetic, not a real record" tag. Evidence cards sit in a two-column grid, and a thumbnail click opens a larger view. July has none of these records, and the UI says so.
- The report ends with a Sources / traceability list. A copy button copies the fact summary and sources.

## Limitations

- SQLite and a local Vite server are enough for this package, not for multi-user production.
- Narrative caching is in-process memory only.
- Grade/subject filtered attendance uses declared classes and subjects, so those rates are not expected to match the unfiltered derived attendance rate.
- The grant draft text in the performance file is not reused, because some September drafts say indicators are on track while labeling the grant Behind.

## Production-readiness notes

- Move SQLite to PostgreSQL. Keep the raw school table as the source of truth and rebuild rollups after import.
- Add authentication and role checks before exposing grant finance.
- Cache rollup reads and monthly narratives.
- Add Groq rate limits, request logging, and secret storage outside the repo.
- Keep thresholds in versioned config so a live review can change a cutoff and show labels update.

## Future improvements

- Threshold version history.
- Percentile-based bands if the distributions shift.
- Tier 3 recommended actions with owner, priority, due date, status, and linked metric.
- Export to PDF.
