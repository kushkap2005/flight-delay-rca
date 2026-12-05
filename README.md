# Flight Delay Root Cause Analysis (US, 2015)

A diagnostic analytics project on 5.8 million US domestic flights from 2015, built with PostgreSQL, Python and simple statistics. No machine learning: the goal is to explain *why* flights are delayed, not to predict delays.

## The business question

> What are the real root causes of US flight delays in 2015, which of them are controllable by airlines, and where should an airline act first?

## Dataset

[2015 Flight Delays and Cancellations](https://www.kaggle.com/datasets/usdot/flight-delays) (US Department of Transportation, via Kaggle). Three CSV files go in `data/raw/`:

| File | Rows | Content |
|---|---|---|
| `flights.csv` | 5,819,079 | One row per scheduled flight: date, airline, aircraft tail number, airports, scheduled/actual times, delays, cancellation/diversion, delay minutes by cause |
| `airlines.csv` | 14 | Airline code → name |
| `airports.csv` | 322 | Airport code → name, city, state, latitude, longitude |

Definitions: a flight is **delayed** if it arrived **15+ minutes late** (US DOT standard). **Delay rate** = delayed ÷ completed (not cancelled, not diverted) flights.

### Data issues found and how they were handled

| Issue | What the data showed | Decision |
|---|---|---|
| October airport codes | All 486,165 October flights use 5-digit numeric airport IDs | October excluded from **airport and route** analysis only; kept for airline, time, chain and cancellation analysis |
| Delay-cause columns | Filled for every flight arriving 15+ min late, for no other flight, and the five causes always add up to the arrival delay | Cause analysis uses delayed flights; NULL treated as 0 minutes |
| Cancelled / diverted flights | No arrival delay or cause data | Excluded from delay rates; cancellations analysed separately by reason code |
| Same-time legs | 597 aircraft-days with two flights at the same scheduled minute (0.021%) | Tie-breaker (airline, flight number) so results repeat exactly |
| US Airways | Data only for January–June (merger with American) | Kept; noted in results |

## Approach

1. **Load and check**: load the CSVs into PostgreSQL with `COPY`, build one clean view with derived columns, and verify the known data quirks with SQL.
2. **Pareto**: total delay minutes by cause, to find the few causes that explain most of the delay.
3. **Cause groups**: split delay minutes into those coded as airline or late-aircraft causes and those coded as air system, weather or security. These are reporting codes, not a direct measure of what an airline controls (see limitations).
4. **Drill-down**: by airline, airport, route, hour, day of week and month.
5. **Root cause**: follow each aircraft (tail number) through its day with SQL window functions to measure how one delay spreads to later flights.
6. **Check**: three chi-square tests confirm the key differences are not chance.
7. **Communicate**: charts, a 10-slide deck and a guide for two Tableau dashboards.

## Key findings

1. **Nearly 1 in 5 completed flights (18.61%) arrived 15+ minutes late**, with an average delay of 58.9 minutes, adding up to 62.65 million delay minutes. 1.54% of flights were cancelled.
2. **Two causes explain 72% of delay minutes**: late aircraft (39.84%) and airline issues (32.20%). Air system adds 22.88%; the weather code is only 4.95%. The weather code covers only extreme weather: ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests.
3. **72% of delay minutes are coded as late-aircraft or airline causes** (39.84% + 32.20%). This does not mean airlines control all of it: late-aircraft delay can start with weather or air traffic earlier in the day. The airline code on its own is 32.20%.
4. **Delays snowball through the day.** Late-aircraft delay grows from 0.19 minutes per flight at 05:00 to 7.83 at 20:00, while the airline's own delay stays at 2.9–4.3 minutes. The delay rate rises from 7.27% at 05:00 to 26.32% at 20:00, and from 12.98% on an aircraft's first flight of the day to 25.26% on its sixth or later.
5. **After a delayed flight, the same aircraft's next flight is 5.5x more likely to be delayed** (64.09% vs 11.67%; chi-square p < 0.001, Cramér's V 0.48). This strongly suggests delay propagation but is not proof, because consecutive flights of the same aircraft share the same day's weather and airport congestion, which can delay both.
6. **Frontier (10.89), Spirit (10.18) and United (9.73) have the most delay minutes per flight coded as airline or late aircraft**, against an average of 7.90. Spirit has the highest delay rate (29.71%), Hawaiian the lowest (11.33%).
7. **Among the 20 busiest airports, Chicago O'Hare (24.10%) and LaGuardia (23.95%) have the highest delay rates.** BOS, CLT and MSP are air-system heavy; ORD, ATL and DFW are weather heavy. 5 of the 15 worst routes touch LaGuardia.
8. **The weather code is only 5% of delay minutes, but weather causes 54.35% of cancellations**; airlines themselves cause 28.11%. February has the most cancellations (4.78% of flights).

Full details, with the SQL query and chart behind each number: [docs/FINDINGS.md](docs/FINDINGS.md).

## Recommendations

1. **Stop the chain**: add turnaround buffer to afternoon and evening rotations and keep spare aircraft or crew at hubs (late aircraft = 39.8% of delay minutes; 64% vs 12% next-flight delay rate).
2. **Fix the airline's own ground process**, starting with the carriers with the most airline-coded minutes per flight (direct airline delay = 32.2% of minutes, present from the first flight of the day).
3. **Plan hub by hub for external delays**: realistic block times at air-system-heavy hubs (BOS 33% of its delay minutes), winter plans at weather-heavy hubs such as ORD (weather = 54% of cancellations, 75% in February).

## How to run

Requirements: Python 3.9+, PostgreSQL running locally (Postgres.app works), and the three CSVs in `data/raw/`.

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Edit `.env` with your PostgreSQL user (and password, if you have one), then run the whole pipeline (about one minute):

```bash
python run_all.py
```

Each step can also be run on its own from inside `src/`, for example `cd src && python 02_run_analysis.py`.

Outputs:
- `outputs/tables/` – one CSV per SQL query (26 tables)
- `outputs/charts/` – 11 PNG charts, one finding each
- `outputs/deck/Flight_Delay_RCA.pptx` – 10-slide deck
- `data/processed/` – 6 summary CSVs for Tableau (see [docs/TABLEAU_GUIDE.md](docs/TABLEAU_GUIDE.md))

## Folder structure

```
flight-delay-rca/
├── data/
│   ├── raw/                  input CSVs (not in git)
│   └── processed/            summary CSVs for Tableau (not in git)
├── sql/
│   ├── 01_create_tables.sql      raw tables
│   ├── 02_clean_views.sql        clean view + derived columns
│   ├── 03_overview.sql           data checks + headline numbers
│   ├── 04_cause_breakdown.sql    Pareto + cause-group split
│   ├── 05_airline_analysis.sql   airline ranking
│   ├── 06_airport_analysis.sql   airports + routes
│   ├── 07_time_patterns.sql      hour / weekday / month
│   ├── 08_late_aircraft_chain.sql  how delays spread
│   └── 09_cancellations.sql      cancellations by reason
├── src/
│   ├── db.py                 shared helper: .env settings, connection, run a query
│   ├── 01_setup_database.py  create DB, load CSVs with COPY, check row counts
│   ├── 02_run_analysis.py    run sql/03-09, save outputs/tables/*.csv
│   ├── 03_make_charts.py     draw outputs/charts/*.png
│   ├── 04_stats_checks.py    chi-square tests
│   ├── 05_export_tableau.py  export data/processed/*.csv
│   └── 06_build_deck.py      build the PowerPoint deck
├── outputs/  tables/  charts/  deck/
├── docs/
│   ├── FINDINGS.md           every finding with its source
│   ├── TABLEAU_GUIDE.md      step-by-step dashboard guide
│   └── LEARNING_GUIDE.md     file-by-file study guide + interview prep
├── run_all.py                runs src/01-06 in order
├── requirements.txt
└── .env.example              copy to .env (never commit .env)
```

## Limitations

- One year of data (2015). Airline schedules, fleets and the industry have changed since.
- Delay causes are reported by the airlines themselves, and the split between "airline" and "air system" can be inconsistent.
- Cause minutes exist only for flights arriving 15+ minutes late.
- "Airline delay" is one bucket; the data cannot separate crew, maintenance, boarding or baggage.
- Cause codes are not the same as controllability. The 72% coded as late-aircraft or airline causes is not all within airlines' control: late-aircraft delay can start with weather or air traffic. The weather code covers only extreme weather: ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests.
- No cost, revenue or passenger data, so actions are ranked by delay minutes, not money.
- The next-flight finding (64.09% vs 11.67%) strongly suggests delay propagation but is not proof: consecutive flights of the same aircraft share the same day's weather and airport congestion, which can delay both.
- More generally, the analysis shows strong associations, not controlled experiments.
