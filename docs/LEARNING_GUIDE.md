# Learning Guide – Flight Delay Root Cause Analysis

This guide is for studying the project file by file, in the order below. For each file you get:
**(a)** what it does and why, in plain words, **(b)** the SQL/Python ideas it uses, **(c)** likely interview questions with short answers.

At the end: a 60-second summary, a 2-minute summary, and 10 tough interview questions.

**Study order**
1. `README.md` and `docs/FINDINGS.md` (the story first)
2. `sql/01_create_tables.sql`
3. `sql/02_clean_views.sql`
4. `src/db.py`
5. `src/01_setup_database.py`
6. `sql/03_overview.sql`
7. `src/02_run_analysis.py`
8. `sql/04_cause_breakdown.sql`
9. `sql/05_airline_analysis.sql`
10. `sql/06_airport_analysis.sql`
11. `sql/07_time_patterns.sql`
12. `sql/08_late_aircraft_chain.sql` (most important)
13. `sql/09_cancellations.sql`
14. `src/03_make_charts.py`
15. `src/04_stats_checks.py`
16. `src/05_export_tableau.py` and `docs/TABLEAU_GUIDE.md`
17. `src/06_build_deck.py`
18. `run_all.py`, `requirements.txt`, `.env.example`, `.gitignore`

Tip: open `outputs/tables/<name>.csv` next to each query while you read it. Seeing the result makes the SQL much easier to understand.

---

## 1. `README.md` and `docs/FINDINGS.md`

**(a) What and why.** The README is the one-page story: the question, the data, the approach, the key numbers, how to run it. FINDINGS lists every number with the exact SQL query and chart it came from. Read these first so that, when you read the code, you know what each query is trying to prove.

**(b) Concepts.**
- *Diagnostic analytics*: explaining why something happened (versus descriptive = what happened, predictive = what will happen, prescriptive = what to do).
- *Root cause analysis*: going past the symptom ("flights are late") to the cause that, if fixed, removes many symptoms ("an early delay spreads to the aircraft's later flights").
- *Pareto principle (80/20)*: a few causes usually explain most of the effect. Here 2 causes explain 72% and 3 explain 95% of delay minutes.

**(c) Interview questions.**
- *What was the business question?* What causes US flight delays, which causes airlines control, and where should an airline act first.
- *What is your headline finding?* 72% of delay minutes are coded as late-aircraft or airline causes. The largest code, late aircraft (40%), is a chain effect: after a delayed flight, 64% of the aircraft's next flights are delayed vs 12% after an on-time one. That strongly suggests delays spread from flight to flight, though it is not proof (see tough question 12).
- *How do you define "delayed"?* Arrived 15+ minutes late, the US Department of Transportation definition.

---

## 2. `sql/01_create_tables.sql`

**(a) What and why.** Creates three empty tables (`airlines`, `airports`, `flights`) whose columns match the CSV files exactly, so PostgreSQL's `COPY` can load them. No cleaning here: raw data stays raw, so you can always go back and check.

**(b) Concepts.**
- `CREATE TABLE` with data types: `INTEGER`, `VARCHAR(n)` (text up to n characters), `TEXT`, `NUMERIC(9,5)` (exact decimals, used for latitude), `CHAR(1)` (exactly one character, used for the cancellation reason).
- `PRIMARY KEY`: a column whose values are unique and not null (airline code, airport code). Lookup tables have one; the flights table does not need one for this analysis.
- `DROP TABLE IF EXISTS ... CASCADE`: makes the script re-runnable; `CASCADE` also drops views that depend on the table.
- *Why times are integers*: `scheduled_departure` is stored as HHMM, e.g. 1430. `1430 / 100 = 14` (integer division) gives the hour.
- *Why `VARCHAR(5)` for airports*: October uses 5-digit numeric codes like `14747`; `VARCHAR(3)` would make the load fail.

**(c) Interview questions.**
- *Why not clean the data while loading?* Keeping the raw table untouched means any cleaning decision can be checked or changed later without reloading. All cleaning lives in one place (`02_clean_views.sql`).
- *Why NULLable delay columns?* The source leaves them empty when there is no delay; empty CSV fields become NULL.
- *Why NUMERIC for latitude, not FLOAT?* NUMERIC stores exact decimals; for 5-decimal coordinates either works, NUMERIC just keeps the values exactly as in the file.

---

## 3. `sql/02_clean_views.sql`

**(a) What and why.** Builds `flights_clean`, the single source of truth for every analysis. It adds the columns we need (delay flag, delay bucket, hour, time band, day name, route, completed/cancelled flags, cause minutes with NULL→0) and a second view `flights_valid_airports` that removes the October rows with numeric airport codes. Every later query uses the same definitions, so numbers are consistent across files.

**(b) Concepts.**
- *View vs materialized view*: a normal view is a saved query that re-runs every time. A **materialized view** saves the result on disk like a table. We use it because 5.8M rows are read by ~25 queries; computing the derived columns once makes every query faster (about 0.2–4 seconds each).
- `CASE WHEN ... THEN ... ELSE ... END`: if/else inside SQL. Used for `is_delayed`, `delay_bucket`, `time_band`, `day_name`.
- `is_delayed` is **1 / 0 / NULL**. So `AVG(is_delayed)` = delay rate directly, and `SUM(is_delayed)` = number of delayed flights. NULL (cancelled/diverted) is ignored by `AVG` and `SUM`, which is exactly the "completed flights only" denominator we want.
- `COALESCE(x, 0)`: returns 0 when x is NULL. Used on the cause columns so `SUM` works.
- `~ '^[A-Z]{3}$'`: PostgreSQL regular expression match: exactly three capital letters. Used to flag valid IATA codes.
- `MAKE_DATE(year, month, day)`: builds a real date; needed to group an aircraft's flights by day.
- `LEFT JOIN airlines`: keeps every flight even if an airline code had no match (all match here).
- Labels like `'1-Mon'`, `'1-Morning (05-11)'`: the number prefix makes text sort in the right order.

**(c) Interview questions.**
- *Why a view instead of updating the table?* The raw data stays unchanged and the cleaning logic is visible in one SQL file, easy to review and change.
- *Why is `is_delayed` NULL for cancelled flights instead of 0?* A cancelled flight was not "on time"; putting 0 would wrongly lower the delay rate. NULL removes it from the average.
- *What is the denominator of your delay rate?* Completed flights (not cancelled, not diverted): 5,714,008.
- *Why exclude October only from airport analysis?* Only the airport codes are broken in October; airline, time and delay data are fine, so dropping the whole month would waste 486,165 good rows.

---

## 4. `src/db.py`

**(a) What and why.** A small helper file every script imports. It reads the database settings from `.env`, creates the connection, runs a query and returns a pandas DataFrame, and splits SQL files into named queries. Putting this in one place avoids repeating connection code six times.

**(b) Concepts.**
- `python-dotenv` / `load_dotenv`: reads `KEY=value` lines from `.env` into environment variables; `os.getenv("DB_USER")` reads them. Credentials never appear in code or in git (`.env` is in `.gitignore`; `.env.example` shows the format).
- *SQLAlchemy engine*: a reusable "connection factory". `URL.create(...)` builds the connection string safely (handles an empty password).
- `engine.raw_connection()` gives the underlying psycopg2 connection. We run SQL through its cursor because our SQL comments contain `:` characters, which SQLAlchemy's `text()` would treat as parameters.
- `Decimal` → `float`: PostgreSQL `NUMERIC` values arrive as Python `Decimal`; we convert them so pandas can do maths and plotting.
- `split_named_queries`: reads the file line by line; every `-- name: xxx` starts a new query. Simple convention, no extra library.
- `pathlib.Path`: builds folder paths that work on any OS (`PROJECT_ROOT / "sql"`).

**(c) Interview questions.**
- *How did you handle credentials?* In a `.env` file read with python-dotenv, excluded from git; a `.env.example` documents the variables.
- *Why SQLAlchemy and psycopg2 both?* psycopg2 is the PostgreSQL driver (it does the talking); SQLAlchemy manages connections on top of it.

---

## 5. `src/01_setup_database.py`

**(a) What and why.** Step 1 of the pipeline: creates the `flight_rca` database if missing, creates the tables, loads the three CSVs with `COPY`, builds the views, and checks that table row counts equal CSV row counts. If counts do not match, it stops: no analysis on a broken load.

**(b) Concepts.**
- `COPY table FROM STDIN WITH (FORMAT csv, HEADER true)` via `cursor.copy_expert(sql, file)`: streams the file into PostgreSQL. 5.8M rows load in about 5 seconds, and Python never holds all rows in memory. (`pandas.read_csv` + `to_sql` would load ~600 MB into RAM and insert row by row: much slower.)
- `CREATE DATABASE` cannot run inside a transaction, so the code turns on `autocommit` for that one connection.
- `SELECT 1 FROM pg_database WHERE datname = %s`: checks whether the database exists. `%s` with a parameter tuple is the safe way to pass values (avoids SQL injection).
- `count_csv_rows`: counts lines one at a time (`sum(1 for _ in f)`), again without loading the file into memory.
- `raise SystemExit(...)`: stops the script with a message and a non-zero exit code, which also stops `run_all.py`.

**(c) Interview questions.**
- *How did you load 5.8M rows efficiently?* PostgreSQL `COPY`, streamed from the file. About 5 seconds.
- *How do you know the load was complete?* The script compares CSV line counts with `COUNT(*)` for every table: 5,819,079 = 5,819,079.
- *Is the script safe to run twice?* Yes: it creates the database only if missing and drops/recreates the tables.

---

## 6. `sql/03_overview.sql`

**(a) What and why.** Part A checks the data quirks before trusting anything: rows loaded, October codes, whether cause columns are filled only for 15+ min delays and add up, missing values for cancelled/diverted flights, same-time legs. Part B gives the headline numbers: delay rate, cancellation rate, average delay, monthly trend, delay length buckets.

**(b) Concepts.**
- `UNION ALL`: stacks results of several `SELECT`s into one table (used for the row-count check).
- `SUM(CASE WHEN condition THEN 1 ELSE 0 END)`: counts rows meeting a condition. A core SQL pattern.
- `GROUP BY` with an expression (`GROUP BY 1` = group by the first selected column).
- `AVG(CASE WHEN is_delayed = 1 THEN arrival_delay END)`: average delay *of delayed flights only*: the CASE returns NULL for other rows, and AVG ignores NULLs.
- Window function `SUM(COUNT(*)) OVER ()`: total across all groups, used to turn counts into % of total in the same query.
- `100.0 * ...`: multiplying by a decimal forces decimal division (in SQL, integer ÷ integer can truncate).
- `ROUND(x, 2)` on NUMERIC values.

**(c) Interview questions.**
- *How did you verify the cause columns?* For completed flights: all 1,063,439 flights arriving 15+ min late have cause data and the five causes sum exactly to the arrival delay; none of the 4,650,569 other flights have cause data.
- *What does `SUM(COUNT(*)) OVER ()` do?* The inner `COUNT(*)` counts each group; the window `SUM ... OVER ()` adds those counts over all groups, giving the grand total for computing percentages.
- *Why check data quality in SQL instead of by eye?* The checks are saved as queries and outputs, so anyone can re-run and see the evidence.

---

## 7. `src/02_run_analysis.py`

**(a) What and why.** Runs every analysis file (03–09). For each `-- name:` query, it runs the SQL, saves the result as `outputs/tables/<name>.csv` and prints a preview. Later steps (charts, deck, docs) read only these CSVs, so every number has a file you can point to.

**(b) Concepts.** Loops over a list of files; `Path.read_text()`; `DataFrame.to_csv(index=False)`; `time.time()` for simple timing; `pd.set_option` to print wider tables.

**(c) Interview questions.**
- *Why save every result to CSV?* Traceability: every number in the deck or README maps to one CSV and one SQL query. It also separates heavy SQL work from charting.
- *Why keep SQL in .sql files instead of Python strings?* SQL files are easier to read, test in any SQL client, and review; Python only orchestrates.

---

## 8. `sql/04_cause_breakdown.sql`

**(a) What and why.** The Pareto: total delay minutes per cause, each cause's share, and the running total. Then the split into airline-side and external cause codes, and how the cause mix changes with delay length. This is where the "72% coded as late-aircraft or airline causes" and "late aircraft is #1" findings come from.

**(b) Concepts.**
- *Unpivot with UNION ALL*: the data has five cause **columns**; to rank causes we need five **rows**. Five small `SELECT`s stacked with `UNION ALL` do this clearly.
- *CTE* (`WITH cause_totals AS (...)`): a named temporary result you can read like a table in the next `SELECT`. Makes long queries readable step by step.
- *Running total window*: `SUM(delay_minutes) OVER (ORDER BY delay_minutes DESC)` adds up minutes from the biggest cause down; dividing by `SUM(delay_minutes) OVER ()` gives the cumulative % (the Pareto line).
- One-row CTE: the `totals` CTE has a single row, so selecting from it three times with `UNION ALL` builds the three-group split.

**(c) Interview questions.**
- *What does the Pareto show?* Late aircraft 39.84%, airline 32.20% (together 72%), air system 22.88% (cumulative 95%), weather 4.95%, security 0.13%.
- *Why measure minutes and not number of delayed flights?* Minutes capture severity: one 3-hour delay hurts more than one 16-minute delay. Also, one flight can have several causes, but minutes split cleanly across causes and add up to the total.
- *Does 72% mean airlines control 72% of delay?* No. It means 72% of delay minutes are *coded* as late-aircraft or airline causes. See tough questions 3 and 11.

---

## 9. `sql/05_airline_analysis.sql`

**(a) What and why.** One row per airline: flights, delay rate, average delay, cause mix, the share and the per-flight minutes coded as airline or late aircraft ("airline-coded"; the SQL columns are named `controllable_pct` and `controllable_min_per_flight`), plus ranks. The per-flight measure is the fair one for ranking because large airlines naturally have more total minutes.

**(b) Concepts.**
- Two CTEs in a row: `per_airline` (aggregate) → `with_shares` (add totals) → final `SELECT` (percentages and ranks). Each step does one thing.
- `RANK() OVER (ORDER BY ... DESC)`: window function giving 1 to the highest value; ties share a rank (Alaska and Hawaiian both rank 13 at 4.25).
- `1.0 * a / b`: forces decimal division.
- *Normalisation*: dividing by completed flights turns totals into a rate that compares big and small airlines fairly.

**(c) Interview questions.**
- *Which airlines have the most airline-coded delay?* Frontier 10.89, Spirit 10.18 and United 9.73 minutes per flight coded as airline or late aircraft, vs 7.90 on average.
- *Why not rank by the airline-coded share?* Share is misleading: Hawaiian has the highest share (94.7%) only because it has almost no air-system delay; its total delay is among the lowest. Minutes per flight measures how much delay the airline actually creates.
- *RANK vs ROW_NUMBER vs DENSE_RANK?* ROW_NUMBER always gives unique numbers (ties broken arbitrarily); RANK gives ties the same number and skips the next (1,1,3); DENSE_RANK does not skip (1,1,2).

---

## 10. `sql/06_airport_analysis.sql`

**(a) What and why.** The 20 busiest departure airports with delay rate, cause mix and a label (weather-heavy / air-system-heavy compared with the national share). Then the 15 worst routes with at least 1,000 completed flights. Uses `flights_valid_airports`, so October is excluded.

**(b) Concepts.**
- `ORDER BY departures DESC LIMIT 20` inside a CTE: "top N".
- `CROSS JOIN national`: the `national` CTE has one row of benchmark shares; a cross join attaches that row to every airport so we can compare.
- `LEFT JOIN airports`: adds airport names.
- `HAVING COUNT(*) >= 1000`: filters **groups** after aggregation (WHERE filters **rows** before). Removes small routes whose rate could be extreme by chance.
- `NULLIF(x, 0)`: returns NULL instead of 0, preventing division-by-zero errors.

**(c) Interview questions.**
- *Which airports are worst?* ORD 24.10% and LGA 23.95%; best of the top 20 is SLC 13.56%.
- *How did you define weather-heavy?* Weather's share of the airport's delay minutes is above the national share (5.0%). ORD 10.1%, ATL 9.8%, DFW 8.8%. Air-system heavy: above 22.8% (BOS 33.2%, CLT 31.4%, MSP 28.7%).
- *Why a 1,000-flight minimum for routes?* A route with 50 flights and a few bad days could show a 50% delay rate by chance. 1,000+ flights makes the rate stable.
- *WHERE vs HAVING?* WHERE filters rows before grouping; HAVING filters groups after aggregation.

---

## 11. `sql/07_time_patterns.sql`

**(a) What and why.** Delay rate by scheduled departure hour, time band, day of week and month (with cause mix by month). Shows delays building up through the day: 7.27% at 05:00 to 26.32% at 20:00.

**(b) Concepts.** Plain `GROUP BY` on derived columns from the clean view (`dep_hour`, `time_band`, `day_name`, `month`). Sorting text labels correctly thanks to the number prefixes.

**(c) Interview questions.**
- *What is the best time to fly?* Early morning: 05:00 departures are delayed 7.3% of the time; the morning band (05–11) 12.8% vs evening (17–21) 25.5%.
- *Why does the rate drop after 20:00?* The data shows the drop but does not test the reason. Possible explanations: fewer flights and less congestion late in the evening, and late-aircraft minutes per flight also fall after 20:00. The hours 00–04 have only 0.4% of flights, so we do not read much into them.
- *Best and worst days?* Saturday 15.99% (fewest flights); Thursday 20.01% and Monday 19.75% worst.

---

## 12. `sql/08_late_aircraft_chain.sql` (the core root cause)

**(a) What and why.** Measures the chain reaction behind "late aircraft". Each physical aircraft has a tail number and flies several flights a day. The file looks at:
1. **By hour**: late-aircraft minutes per flight grow from 0.19 (05:00) to 7.83 (20:00) while the airline's own minutes stay at 2.94–4.25.
2. **By flight of the day**: delay rate 12.98% on an aircraft's 1st flight → 25.26% on its 6th+.
3. **Previous flight**: if the aircraft's previous flight that day was delayed, the next one is delayed 64.09% of the time, vs 11.67% if the previous one was on time.

**(b) Concepts.**
- **Window functions with `PARTITION BY`**: `OVER (PARTITION BY tail_number, flight_date ORDER BY scheduled_departure)` creates a separate ordered list for each aircraft on each day, without collapsing rows like GROUP BY would.
- `ROW_NUMBER()`: numbers each aircraft's flights 1, 2, 3, … within the day.
- `LAG(is_delayed)`: looks back one row in that ordered list: the same aircraft's previous flight. The first flight of the day has no previous flight, so LAG returns NULL and we filter it out.
- **Tie-breakers**: 597 aircraft-days have two flights at the same scheduled minute. Adding `airline, flight_number` to `ORDER BY` makes the order the same every run (found because two runs differed by 9 flights).
- `leg_number::TEXT`: the `::` is PostgreSQL's cast operator (here number → text, so we can label "6+").

**(c) Interview questions.**
- *How did you show delays spread?* Using LAG over each aircraft's day: after a delayed flight, 64% of next flights are delayed vs 12% after an on-time flight (chi-square p < 0.001, Cramér's V 0.48 = strong). This strongly suggests propagation but is not proof, because both flights share the same day's weather and airport congestion (tough question 12).
- *Why only completed flights in the chain?* Cancelled flights never flew, so they cannot pass delay to the next flight.
- *Why partition by day?* To keep the analysis simple and avoid linking a late-night flight to the next morning's first flight after an overnight break. Limitation: flights crossing midnight are split.
- *GROUP BY vs window function?* GROUP BY returns one row per group; a window function keeps every row and adds a value computed over related rows (previous flight, running total, rank).

---

## 13. `sql/09_cancellations.sql`

**(a) What and why.** Cancellations have no delay minutes, only a reason code, so they are analysed separately: by reason, by airline (including the airline-caused rate) and by month.

**(b) Concepts.** Same patterns as before: conditional counts, `% of total` window, `NULLIF` for safe division.

**(c) Interview questions.**
- *Main reason for cancellations?* Weather, 54.35% (airline 28.11%, air system 17.52%, security 22 flights).
- *Why is weather small in delays but big in cancellations?* In severe weather airlines cancel instead of delaying. Also, the weather code covers only extreme weather: ordinary weather is mostly coded as air system (NAS), and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests.
- *Worst month?* February: 4.78% of flights cancelled, 75% for weather.

---

## 14. `src/03_make_charts.py`

**(a) What and why.** Draws 11 PNG charts with matplotlib, one finding each. Titles state the finding, and the numbers in titles are read from the CSVs, so a chart can never disagree with the data.

**(b) Concepts.**
- `matplotlib.use("Agg")`: draw straight to files, no window.
- `fig, ax = plt.subplots()`, `ax.bar`, `ax.barh` (horizontal), `ax.plot`, `ax.text` for direct labels, `ax.set_title/xlabel/ylabel`, `fig.savefig(dpi=150, bbox_inches="tight")`.
- Stacked bars: draw each segment with `left=` (horizontal) set to the running total.
- Design choices: one fixed colour per cause in every chart; gray for "context", blue for "the point"; no second y-axis (the Pareto line shares the same 0–100% axis as the bars); hours 00–04 dropped from hourly charts with a footnote.

**(c) Interview questions.**
- *Why put numbers in titles programmatically?* So that if the data changes, the title changes too. No typed-in numbers that can go stale.
- *Why not a dual-axis Pareto?* Two y-scales can mislead; both series here are percentages, so one 0–100% axis works.

---

## 15. `src/04_stats_checks.py`

**(a) What and why.** Three chi-square tests to show the main differences are not random: delay vs airline, delay vs time of day, delay vs previous flight delayed. Each prints a one-line plain-English conclusion and is saved to `outputs/tables/stats_chi_square.csv`.

**(b) Concepts.**
- **Chi-square test of independence**: compares the observed counts table (groups × delayed/on-time) with the counts you would expect if delay had nothing to do with the group. A big chi-square → small p-value → the difference is very unlikely to be chance.
- **p-value**: probability of seeing a difference this large if there were truly no difference. Below 0.05 → "statistically significant".
- **Large-sample warning**: with 5.7M flights, even tiny differences give p ≈ 0. So we also report the actual rates and **Cramér's V** (0 to 1, computed from the same chi-square: `sqrt(chi2 / (n × (min(rows, cols) − 1)))`) to show how *strong* the link is.
- `scipy.stats.chi2_contingency(table)` returns chi2, p, degrees of freedom, expected counts. Degrees of freedom = (rows − 1) × (columns − 1), e.g. 13 for 14 airlines.

**Results:**
| Test | p-value | Cramér's V | Meaning |
|---|---|---|---|
| Airline | < 0.001 | 0.08 (weak) | Real differences (11.3% to 29.7%), but the airline alone explains little |
| Time band | < 0.001 | 0.13 (moderate) | Morning 12.8% vs evening 25.5% |
| Previous flight delayed | < 0.001 | 0.48 (strong) | 64.1% vs 11.7%: the strongest link we found |

**(c) Interview questions.**
- *Why chi-square and not a t-test?* Delayed / not delayed is a category, not a continuous number; chi-square compares counts across categories.
- *Isn't everything significant with 5.7M rows?* Yes, which is why we also show the rates and Cramér's V. The previous-flight link is strong (0.48); the airline link is weak (0.08) even though it is significant.
- *Assumptions?* Expected count ≥ 5 in each cell (easily met) and independent observations. Flights are not perfectly independent (the chain effect is exactly a dependence), so treat p-values as a sanity check, not proof.

---

## 16. `src/05_export_tableau.py` and `docs/TABLEAU_GUIDE.md`

**(a) What and why.** Exports six small summary CSVs (162 to 12,437 rows) to `data/processed/` for Tableau, aggregated by airline × month (+ hour or airport), so the dashboard's airline and month filters still work. It stores counts and minutes, not percentages, and checks that the exported flights add up to 5,819,079.

**(b) Concepts.**
- *Aggregate before visualising*: Tableau Public is much faster with thousands of rows than millions.
- *Additive measures*: you can add counts across airlines or months, but not percentages. Rates are computed in Tableau as `SUM(delayed) / SUM(completed)`.
- *Long format* (`cause_airline_month_long.csv`: one row per cause) is easiest for Tableau colour and Pareto charts.
- `COALESCE(SUM(is_delayed), 0)`: a group with only cancelled flights has SUM = NULL; COALESCE turns it into 0 so the column stays an integer.

**(c) Interview questions.**
- *Why not export percentages?* Averaging percentages across groups gives wrong answers (a small airline would count as much as a big one). Summing counts then dividing is always right.
- *How does one filter control charts from different CSVs?* All files share the field names `airline_name` and `month`; Tableau links them (data blending) and the filter is applied to "All Using Related Data Sources".

---

## 17. `src/06_build_deck.py`

**(a) What and why.** Builds the 10-slide deck with python-pptx. Slide titles are full sentences stating the takeaway (consulting style). All numbers come from the CSVs, so the deck matches the latest run.

**(b) Concepts.**
- `Presentation()`, set slide size to 16:9 (13.333 × 7.5 in), `slide_layouts[6]` (blank layout), `shapes.add_textbox`, `add_shape` (rectangles), `add_picture`, `add_connector` (lines for the fishbone).
- `Inches()` / `Pt()` units.
- `add_picture_fit`: opens the PNG with Pillow to read its size and scales it into a box without stretching.
- *Pyramid principle / action titles*: the title says the "so what"; the chart and bullets are the evidence.
- *Fishbone (Ishikawa) diagram*: groups causes into categories (People, Process, Schedule, Weather, Air system) pointing to the problem.

**(c) Interview questions.**
- *Walk me through your deck.* Problem (18.6% delayed) → approach → Pareto (72% from two causes) → cause-group split (72% coded as late-aircraft or airline) → chain reaction (0.2 → 7.8 min) → hotspots → fishbone → 3 recommendations → limitations.
- *Why generate the deck with code?* Repeatability: re-running the pipeline updates every number; no copy-paste errors.

---

## 18. `run_all.py`, `requirements.txt`, `.env.example`, `.gitignore`

**(a) What and why.** `run_all.py` runs the six scripts in order with `subprocess` and stops at the first failure (whole pipeline ≈ 1 minute). `requirements.txt` pins exact package versions so anyone gets the same environment. `.env.example` shows which settings are needed. `.gitignore` keeps secrets (`.env`), the virtual environment and large data out of git.

**(b) Concepts.** `subprocess.run([sys.executable, step], cwd=SRC_DIR)` runs each script with the same Python, from inside `src/`; `returncode != 0` means failure. Virtual environment (`.venv`) isolates project packages. Pinned versions (`pandas==2.2.3`) make results reproducible.

**(c) Interview questions.**
- *How would someone reproduce your work?* Download the Kaggle CSVs into `data/raw/`, create a venv, `pip install -r requirements.txt`, copy `.env.example` to `.env`, run `python run_all.py`.
- *Why is the data not in git?* `flights.csv` is ~590 MB, too large for GitHub, and it is publicly downloadable.

---

## 60-second project summary (spoken)

> "I analysed 5.8 million US domestic flights from 2015 to answer a consulting-style question: what really causes flight delays, which causes can airlines control, and where should an airline act first?
> I loaded the data into PostgreSQL, checked the known data problems in SQL, for example October has numeric airport codes so I left October out of the airport analysis only, and then used SQL to break down 62.7 million delay minutes by cause.
> Nearly one in five flights arrived 15 or more minutes late. Two cause codes, late-arriving aircraft and the airline's own operations, account for 72% of delay minutes, although part of that starts with weather or air traffic. Using window functions to follow each aircraft through its day, I found that after a delayed flight, 64% of that aircraft's next flights are also delayed, compared with 12% after an on-time flight, which strongly suggests delays spread from flight to flight, and late-aircraft delay grows from almost zero in the morning to nearly 8 minutes per flight by evening.
> So my top recommendation is to protect the rotation, with more buffer in afternoon and evening turnarounds, followed by fixing ground processes at the worst carriers and hub-specific plans for weather and air-traffic delays. I presented it in a 10-slide deck and a Tableau dashboard."

## 2-minute version

> "The question was: what are the real root causes of US flight delays, which are controllable by airlines, and where should an airline act first? I used the US Department of Transportation's 2015 dataset: 5.8 million flights, with the reported delay minutes split into five causes.
>
> **Data and checks.** I loaded the CSVs into PostgreSQL using COPY and built one clean view with all the derived fields: a delay flag using the standard 15-minute definition, hour of day, route, and so on. Before analysing, I verified three known quirks in SQL. All October flights use numeric airport IDs, so I excluded October from the airport and route analysis only. The cause columns are filled for exactly the flights arriving 15+ minutes late and always sum to the arrival delay. Cancelled and diverted flights have no delay values, so I analysed cancellations separately.
>
> **What I found.** 18.6% of completed flights were delayed, averaging 59 minutes each. A Pareto of 62.7 million delay minutes shows late aircraft at 40% and airline causes at 32%: two causes give 72%. Air traffic and airport congestion add 23%. The weather code is only 5%, but it covers extreme weather only: ordinary weather is mostly coded as air system, so weather's real impact is larger. Weather also causes 54% of cancellations.
>
> The key root cause is a chain reaction. Using LAG and ROW_NUMBER over each aircraft's day, I found that after a delayed flight, 64% of the next flights are delayed versus 12% after an on-time one. The delay rate rises from 13% on an aircraft's first flight of the day to 25% by its sixth. By hour, late-aircraft delay grows from 0.2 to 7.8 minutes per flight while the airline's own delay stays flat at 3 to 4 minutes. A chi-square test confirms the link is strong. It is not proof of propagation, because consecutive flights share the same day's weather and congestion, but together with the airlines' own late-aircraft coding it is strong evidence.
>
> **Where to act.** Frontier, Spirit and United have the most airline-coded delay minutes per flight: about 10 versus an average of 7.9. Chicago O'Hare and LaGuardia have the worst delay rates among big airports, and 5 of the 15 worst routes touch LaGuardia.
>
> **Recommendations.** One: protect the rotation with buffers and spare capacity in afternoon and evening, because that attacks the biggest cause. Two: fix ground processes at the carriers with the most direct airline delay. Three: hub-specific plans, with realistic block times at air-traffic-heavy hubs like Boston and winter plans at weather-heavy hubs like O'Hare.
>
> **Limits.** It is one year of data, causes are self-reported by airlines, and there is no cost data, so I rank actions by minutes, not dollars."

---

## 12 tough interview questions (with answers)

**1. Why didn't you use machine learning?**
The question is diagnostic ("why are flights delayed and what can be controlled?"), not predictive. The dataset already records the cause of every delay minute, so SQL aggregation answers it directly and transparently. A model predicting delays would add complexity without explaining causes better, and would be harder for a client to trust. If the question were "which flights tomorrow will be late?", a model would make sense.

**2. How did you handle the October data issue?**
I checked it in SQL rather than assuming: a regular expression `^[A-Z]{3}$` flagged airport codes by month, and all 486,165 October flights (100%) had 5-digit numeric IDs, with none in other months. Since airline, time and delay fields are fine in October, I excluded it only from airport and route analysis through a separate view (`flights_valid_airports`), and documented it. An alternative would be mapping the numeric IDs to IATA codes with a DOT lookup table, a possible next step.

**3. Is late aircraft really controllable?**
Only partly, which is why I say "coded as late aircraft" rather than "controllable". The first delay in a chain can come from anything, including weather or air traffic. But the airline chooses how tight the schedule is, how much buffer sits between flights, how many legs an aircraft flies, and whether spare aircraft or crew exist. Those choices decide how far one delay spreads. The data supports this: the airline's direct delay is flat through the day (about 3–4 min per flight) while late-aircraft delay grows from 0.2 to 7.8 min, which is a schedule-propagation effect. The airline code on its own is 32% of delay minutes.

**4. Your chi-square tests all give p ≈ 0. Doesn't that make them meaningless?**
With 5.7 million rows, almost any difference is "significant", so the p-value alone says little. That is why I also report the actual rates and Cramér's V, a strength measure from the same chi-square. The airline effect is weak (V 0.08), time of day moderate (0.13), and the previous-flight effect strong (0.48). The strength, not the p-value, is what supports making the chain the core story.

**5. Correlation is not causation. How do you know a delayed flight *causes* the next one to be late?**
Two pieces of evidence point the same way. First, the mechanism is physical: the same aircraft cannot leave before it arrives. Second, the airlines themselves classify those minutes as "late aircraft delay" (40% of all delay minutes). The LAG analysis shows the size of the effect (64% vs 12%). Shared causes could add to it (for example a stormy or congested day affects both flights), so I call it strong evidence of propagation, not proof. See question 12.

**6. Why rank airlines by airline-coded minutes per flight instead of delay rate or total minutes?**
Total minutes favour small airlines (Southwest has the most minutes simply because it flies the most). Delay rate mixes in external causes the airline cannot control. The airline-coded share is misleading for airlines with little external delay (Hawaiian 94.7%). Minutes per completed flight measures how much airline-coded delay the airline has per flight, which is comparable across sizes.

**7. What would you do with more data?**
(a) Cost data (crew overtime, passenger compensation, fuel) to rank actions by dollars, not minutes. (b) Aircraft rotation and turnaround-time data to measure exactly how much buffer prevents a chain. (c) A breakdown of "airline delay" into crew, maintenance and ground handling. (d) Weather data (e.g. NOAA) to separate weather hidden inside "air system". (e) Several years, to check whether 2015 patterns hold. (f) A numeric-ID-to-IATA lookup to bring October back into airport analysis.

**8. What are the weaknesses of your approach?**
Causes are self-reported by airlines (they may prefer "air system" over "airline"). Cause minutes exist only for 15+ minute delays. One year only. Splitting chains by calendar day cuts some overnight links. Airports are measured on departing flights only. No cost data. Cause codes are not controllability, and the weather code understates weather (question 11). The next-flight effect is strong evidence of propagation but not proof (question 12). And it is observational, not experimental.

**9. Why did you use a materialized view, and what is the trade-off?**
All analyses read the same 5.8M rows with the same derived columns. A materialized view computes them once (about 17 seconds) and stores the result, so each query takes 0.2–4 seconds. The trade-off: it does not update automatically when the raw table changes; it must be refreshed (`REFRESH MATERIALIZED VIEW`) or rebuilt, which our setup script does on every run.

**10. If an airline CEO gave you one minute, what would you tell them?**
"72% of your delay minutes are coded as knock-on or airline causes. Not all of that is in your control, but the biggest piece is knock-on delay: once a flight is late, the same aircraft's next flight is late 64% of the time. Your morning flights are mostly fine; the damage builds from midday. Put buffer and spare capacity into afternoon and evening rotations first, then fix your ground turnaround process, then build hub-specific plans for air traffic and winter weather."

**11. You say 72% of delay minutes are late-aircraft or airline causes. Isn't that the same as saying airlines control 72%?**
No, and I word it carefully: 72% of delay minutes are *coded* as late-aircraft or airline causes. The codes describe how the delay was reported, not who could have prevented it. Two reasons they differ. First, late-aircraft delay is a knock-on effect: the first delay in the chain may have been caused by weather or air traffic. Second, the weather code in this dataset covers only extreme weather; ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests. What the airline clearly can influence is how far a delay spreads (schedule buffers, spare aircraft and crew) and its own ground process (the 32% airline code).

**12. Does 64% vs 12% prove that one delayed flight causes the next one to be late?**
It strongly suggests delay propagation, but it is not proof. Consecutive flights of the same aircraft on the same day share the same weather and the same airport congestion, so a bad day can delay both flights without the first causing the second. What makes the propagation story credible is that three things point the same way: the physical mechanism (an aircraft cannot leave before it arrives), the airlines' own coding (40% of delay minutes are coded late aircraft), and the size of the gap (5.5x, Cramér's V 0.48). To separate propagation from a shared bad day, I would compare flights on the same day at the same airport whose previous leg was or was not delayed, or measure how much of the previous flight's delay is absorbed by the scheduled turnaround time. I list this in the limitations.

---

## Quick reference: numbers to remember

| Number | What |
|---|---|
| 5,819,079 | flights in 2015 |
| 18.6% | delayed 15+ min (of completed flights) |
| 58.9 min | average delay of a delayed flight |
| 1.54% | cancelled |
| 39.8% / 32.2% / 22.9% / 5.0% / 0.1% | late aircraft / airline / air system / weather / security share of delay minutes |
| 72% | share of delay minutes coded as late-aircraft or airline causes (not all controllable) |
| 4.95% | weather code (extreme weather only; true weather impact is larger) |
| 64% vs 12% | next-flight delay rate after a delayed vs on-time flight (suggests propagation, not proof) |
| 0.2 → 7.8 min | late-aircraft minutes per flight, 05:00 → 20:00 |
| 7.3% → 26.3% | delay rate, 05:00 → 20:00 |
| 13% → 25% | delay rate, aircraft's 1st → 6th+ flight of the day |
| 10.9 / 10.2 / 9.7 vs 7.9 | airline-coded min per flight: Frontier / Spirit / United vs average |
| 24.1% / 24.0% | delay rate at ORD / LGA |
| 54% | cancellations caused by weather |
| 486,165 | October flights with numeric airport codes |
