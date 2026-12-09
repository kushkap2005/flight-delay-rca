<p align="center">
  <img src="flight_delay_banner.png" alt="Flight Delay Root Cause Analysis: why 1 in 5 US flights ran late in 2015" width="100%">
</p>

<p align="center">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-5.8M%20rows-4169E1?logo=postgresql&logoColor=white">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white">
  <img alt="Pandas" src="https://img.shields.io/badge/Pandas-analysis-150458?logo=pandas&logoColor=white">
  <img alt="Tableau" src="https://img.shields.io/badge/Tableau-dashboard-E97627?logo=tableau&logoColor=white">
  <img alt="SQL" src="https://img.shields.io/badge/SQL-window%20functions%20%C2%B7%20CTEs-2F6FED">
  <img alt="No ML" src="https://img.shields.io/badge/Approach-diagnostic%2C%20no%20ML-lightgrey">
</p>

<p align="center">
  <a href="#the-answer-in-brief">Answer</a> ·
  <a href="#key-findings">Findings</a> ·
  <a href="#recommendations">Recommendations</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#analysis-decisions">Decisions</a> ·
  <a href="#data-quality-checks">Data checks</a> ·
  <a href="#run-it">Run it</a> ·
  <a href="#limitations">Limitations</a>
</p>

> [!NOTE]
> Public data: the US Department of Transportation's on-time records for all 5,819,079 domestic flights in 2015 ([Kaggle](https://www.kaggle.com/datasets/usdot/flight-delays)). The goal is to explain *why* flights were delayed, not to predict delays, so the project uses SQL and simple statistics rather than machine learning.

## The business question

> What are the real root causes of US flight delays in 2015, which of them can airlines act on, and where should an airline act first?

## The answer in brief

- **Most delay comes from two cause codes.** Late-arriving aircraft (39.8%) and airline causes (32.2%) account for **72% of all delay minutes**.
- **Delays snowball through the day.** After a delayed flight, the same aircraft's next flight was delayed **64% of the time, against 12%** after an on-time flight. Late-aircraft delay grows from **0.2 to 7.8 minutes per flight** between 05:00 and 20:00.
- **So the first place to act is turnarounds,** especially in the afternoon and evening, before a single early delay spreads to the rest of an aircraft's day.

| 5.8M flights | 18.6% arrived 15+ min late | 62.7M delay minutes | 58.9 min average delay | 1.54% cancelled |
|:---:|:---:|:---:|:---:|:---:|

**Interactive dashboard:** [View on Tableau Public](https://public.tableau.com/app/profile/kushagra.kapoor1436/viz/USFlightDelayRootCauses2015/Dashboard1)

## Key findings

### 1. Two cause codes account for 72% of delay minutes

<p align="center"><img src="outputs/charts/01_cause_pareto.png" alt="Pareto chart of delay minutes by cause: late aircraft 39.8%, airline 32.2%, air system 22.9%, weather 5.0%, security 0.1%" width="820"></p>

Late aircraft (39.84%) and airline causes (32.20%) make up 72% of the 62.65M delay minutes. Air system adds 22.88%, and the weather code only 4.95%.

**Read with care:** these are reporting codes, not a measure of what airlines control. The weather code covers only *extreme* weather. Ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So weather's true impact is larger than its 5% bar.

### 2. Delays snowball through each aircraft's day

<p align="center"><img src="outputs/charts/06_late_aircraft_buildup.png" alt="Late-aircraft delay per flight rises from 0.2 minutes at 05:00 to 7.8 at 20:00, while airline delay stays roughly flat" width="820"></p>

Late-aircraft delay grows from **0.19 minutes per flight at 05:00 to 7.83 at 20:00**, while the airline's own delay stays between 2.9 and 4.3 minutes all day. The delay rate climbs from 7.27% at 05:00 to 26.32% at 20:00, and from 12.98% on an aircraft's first flight of the day to 25.26% on its sixth or later.

### 3. One delay makes the next flight 5.5x more likely to be late

<p align="center"><img src="outputs/charts/08_previous_leg_effect.png" alt="Next-flight delay rate: 64.1% after a delayed flight, 11.7% after an on-time flight" width="760"></p>

Following each aircraft (tail number) through its day with SQL window functions: after a delayed flight, **64.09%** of the same aircraft's next flights were also delayed, against **11.67%** after an on-time flight. A chi-square test confirms the difference (p < 0.001), and the link is strong (Cramér's V 0.48).

This strongly suggests delay propagation, but it is not proof: consecutive flights of one aircraft share the same day's weather and airport congestion.

### 4. Frontier, Spirit and United lead on airline-coded delay

<p align="center"><img src="outputs/charts/03_airline_ranking.png" alt="Airline-coded delay minutes per flight by airline, Frontier highest at 10.9 and Alaska and Hawaiian lowest at 4.2" width="820"></p>

Measured as airline-coded minutes (airline + late aircraft) **per completed flight**, so large and small airlines compare fairly: Frontier (10.89), Spirit (10.18) and United (9.73) lead, against an average of 7.90. Spirit has the highest delay rate (29.71%), Hawaiian the lowest (11.33%).

### 5. Airports, routes and cancellations

- **Airports:** among the 20 busiest, Chicago O'Hare (24.10%) and LaGuardia (23.95%) have the highest delay rates. BOS, CLT and MSP are air-system heavy; ORD, ATL and DFW are weather heavy.
- **Routes:** 5 of the 15 worst routes touch LaGuardia.
- **Cancellations:** weather is only 5% of delay minutes but causes **54.35% of cancellations**; airlines cause 28.11%. February has the most cancellations (4.78% of flights).

Every number, with the SQL query and chart behind it: [docs/FINDINGS.md](docs/FINDINGS.md).

## Recommendations

| # | Action | Evidence |
|---|---|---|
| 1 | **Stop the chain:** add turnaround buffer to afternoon and evening rotations, and keep spare aircraft or crew at hubs | Late aircraft = 39.8% of delay minutes; next-flight delay 64% vs 12% |
| 2 | **Fix the airline's own ground process,** starting with the carriers with the most airline-coded minutes per flight | Direct airline delay = 32.2% of minutes, present from the first flight of the day |
| 3 | **Plan hub by hub for external delays:** realistic block times at air-system-heavy hubs, winter plans at weather-heavy hubs | Air system = 33% of BOS delay minutes; weather = 54% of cancellations (75% in February) |

## How it works

```mermaid
flowchart LR
    R[(3 raw CSVs<br/>5.8M flights)] --> L[COPY into<br/>PostgreSQL]
    L --> V[Clean view<br/>+ data checks]
    V --> Q[7 SQL analyses<br/>Pareto, drill-downs,<br/>aircraft chains]
    Q --> T[(26 result tables)]
    T --> S[Chi-square<br/>checks]
    T --> C[11 charts]
    T --> P[Tableau exports]
    C --> D([10-slide deck])

    classDef io fill:#1f6feb,stroke:#1f6feb,color:#ffffff
    classDef step fill:#30363d,stroke:#8b949e,color:#ffffff
    classDef store fill:#8957e5,stroke:#8957e5,color:#ffffff
    class R,T store
    class L,V,Q,S,C,P step
    class D io
```

1. **Load and check:** load the CSVs into PostgreSQL with `COPY`, build one clean view with derived columns, and verify the known data quirks in SQL.
2. **Pareto:** total delay minutes by cause, to find the few causes behind most of the delay.
3. **Drill down:** by airline, airport, route, hour, weekday and month.
4. **Root cause:** follow each aircraft through its day with window functions (`LAG` over tail number and departure time) to measure how one delay spreads.
5. **Check:** three chi-square tests, each with Cramér's V for strength.
6. **Communicate:** charts, a deck and an interactive Tableau Public dashboard.

## Analysis decisions

| Decision | Instead of | Why |
|---|---|---|
| **"Delayed" = arrived 15+ minutes late** | Any late arrival | The US DOT standard, and the only flights for which the data records delay causes. |
| **Pareto on delay minutes** | Counting delayed flights | One 3-hour delay matters more than three 10-minute ones. Minutes reflect the real impact. |
| **Airline ranking per completed flight** | Total minutes per airline | Totals just rank airlines by size. Per-flight rates compare large and small carriers fairly. |
| **Say "coded as", not "controllable"** | Calling 72% of delay airline-controllable | The codes are airline-reported, the weather code covers only extreme weather, and late-aircraft delay can start with weather or air traffic. |
| **Exclude October from airport and route analysis only** | Dropping October entirely | October uses numeric airport IDs, which break airport joins, but its airline, time and cancellation data are fine. |
| **Track aircraft by tail number with `LAG()`** | Comparing average delays by hour | Following the same aircraft shows how one delay passes to its next flight, which hourly averages cannot. |
| **Chi-square + Cramér's V** | Chi-square p-values alone | With 5.7M rows, almost any difference is "significant". Cramér's V shows which links are actually strong. |
| **No machine learning** | A delay-prediction model | The question is *why* delays happen. Transparent SQL answers that more clearly than a predictive model. |

## Data quality checks

| Issue | What the data showed | Decision |
|---|---|---|
| October airport codes | All 486,165 October flights use 5-digit numeric airport IDs | Excluded from airport and route analysis only |
| Delay-cause columns | Filled for every flight arriving 15+ min late and no other; the five causes always add up to the arrival delay | Cause analysis uses delayed flights; NULL = 0 minutes |
| Cancelled / diverted flights | No arrival delay or cause data | Excluded from delay rates; cancellations analysed separately by reason |
| Same-time legs | 597 aircraft-days with two flights at the same scheduled minute (0.021%) | Tie-breaker (airline, flight number) so results repeat exactly |
| US Airways | Data only for January–June (merger with American) | Kept; noted in results |

## Run it

Requirements: Python 3.9+, PostgreSQL running locally (Postgres.app works), and the three Kaggle CSVs in `data/raw/`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then add your PostgreSQL user (and password, if any)
python run_all.py         # whole pipeline, about one minute
```

Outputs: 26 result tables in `outputs/tables/`, 11 charts in `outputs/charts/`, the deck at `outputs/deck/Flight_Delay_RCA.pptx`, and Tableau summary files in `data/processed/`.

<details>
<summary><b>Project layout</b></summary>

```
flight-delay-rca/
├── sql/
│   ├── 01_create_tables.sql        raw tables
│   ├── 02_clean_views.sql          clean view + derived columns
│   ├── 03_overview.sql             data checks + headline numbers
│   ├── 04_cause_breakdown.sql      Pareto + cause groups
│   ├── 05_airline_analysis.sql     airline ranking
│   ├── 06_airport_analysis.sql     airports + routes
│   ├── 07_time_patterns.sql        hour / weekday / month
│   ├── 08_late_aircraft_chain.sql  how delays spread
│   └── 09_cancellations.sql        cancellations by reason
├── src/
│   ├── db.py                       .env settings, connection, run a query
│   ├── 01_setup_database.py        create DB, COPY the CSVs, check row counts
│   ├── 02_run_analysis.py          run sql/03-09, save outputs/tables/*.csv
│   ├── 03_make_charts.py           draw outputs/charts/*.png
│   ├── 04_stats_checks.py          chi-square tests + Cramér's V
│   ├── 05_export_tableau.py        export data/processed/*.csv
│   └── 06_build_deck.py            build the PowerPoint deck
├── outputs/  tables/  charts/  deck/
├── docs/     FINDINGS.md, README images
├── data/     raw/ and processed/ (not in git)
├── run_all.py                      runs src/01-06 in order
└── requirements.txt, .env.example
```

</details>

## Limitations

| Limitation | Why it matters |
|---|---|
| **One year of data (2015)** | Schedules, fleets and the industry have changed since. |
| **Cause codes are self-reported** | The split between "airline" and "air system" can be inconsistent across airlines. |
| **Codes are not controllability** | The 72% coded as late-aircraft or airline is not all within airlines' control, and weather's real share is larger than its 5% code. |
| **"Airline delay" is one bucket** | The data cannot separate crew, maintenance, boarding or baggage. |
| **Associations, not experiments** | The next-flight finding strongly suggests propagation but shares weather and congestion with the earlier flight. |
| **No cost or passenger data** | Actions are ranked by delay minutes, not money. |

## Tech stack

<p align="center">
  <img src="https://skillicons.dev/icons?i=postgres,python&theme=dark" alt="PostgreSQL, Python">
</p>

PostgreSQL · SQL (CTEs, window functions) · Python · Pandas · SciPy · Matplotlib · python-pptx · Tableau
