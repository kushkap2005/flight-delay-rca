# Findings

Every number below comes from the pipeline output in `outputs/tables/` (produced by `python run_all.py`).
The **Source** line for each finding names the SQL query (file + `-- name:`) and the chart it comes from.

Definitions used throughout:
- **Completed flight**: not cancelled and not diverted (5,714,008 flights).
- **Delayed flight**: completed flight that arrived **15 or more minutes late** (US DOT standard).
- **Delay rate**: delayed flights ÷ completed flights.
- **Delay minutes**: minutes reported in the five cause columns. They exist only for delayed flights and always add up to the arrival delay (verified).
- **Cause groups**: minutes *coded* as airline (direct) or late aircraft (knock-on), vs minutes coded as air system, weather or security. These are reporting codes, not a measure of what an airline controls. The weather code covers only extreme weather: ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests.

---

## 0. Data checks (done before any analysis)

| Check | Result | Source |
|---|---|---|
| Rows loaded | flights 5,819,079 (= CSV rows), airlines 14, airports 322 | `src/01_setup_database.py`, `dq_row_counts` |
| Quirk 1: numeric airport codes | **All 486,165 October flights** use 5-digit numeric airport IDs. No other month has any. | `03_overview.sql` → `dq_airport_codes_by_month` |
| Quirk 2: cause columns | Filled for all 1,063,439 flights arriving 15+ min late, for **none** of the 4,650,569 other completed flights, and the five causes **add up exactly** to the arrival delay for every delayed flight. | `dq_cause_columns` |
| Quirk 3: cancelled / diverted | All 89,884 cancelled and 15,187 diverted flights have no arrival delay and no cause data. Every cancelled flight has a reason code. | `dq_missing_arrival_delay` |
| Totals add up | completed + cancelled + diverted = 5,819,079; sum of cause minutes = 62,651,867 = total arrival delay of delayed flights | `overview_kpis`, `cause_pareto` |
| Same-time legs | 597 aircraft-days have two completed flights at the same scheduled time (1,194 flights, 0.021%). Ties broken by airline + flight number so results repeat exactly. | `dq_same_time_aircraft_ties` |

**Decisions taken**
- October is **excluded from airport and route analysis only** (`flights_valid_airports` view, 5,332,914 flights). It stays in airline, time, chain and cancellation analysis because airline codes and times are fine that month.
- Cancelled and diverted flights are excluded from delay rates and analysed separately as cancellations.
- US Airways (US) only reports January to June 2015 (it merged into American Airlines). Its figures cover those six months.

---

## 1. Overview: how big is the problem?

| Metric | Value |
|---|---|
| Scheduled flights | 5,819,079 |
| Delayed (15+ min) | 1,063,439 = **18.61%** of completed flights |
| Cancelled | 89,884 = **1.54%** of all flights |
| Diverted | 15,187 = 0.26% |
| Average delay of a delayed flight | **58.9 minutes** |
| Total delay minutes (delayed flights) | **62.65 million** |
| Delay length | 12.91% of completed flights 15–59 min late, 4.86% 1–3 hours, 0.84% 3+ hours |
| Worst months | June 23.48% and February 23.35% (almost tied) |
| Best month | October 12.44% (September 13.00%) |

**Source:** `03_overview.sql` → `overview_kpis`, `overview_monthly`, `overview_delay_buckets`. Chart: `10_monthly_trend.png`.

**What it means for an airline:** nearly 1 in 5 flights is late, so even small improvements touch a lot of flights. Delays peak in summer and winter, and the quiet autumn months are the natural time to test schedule changes.

---

## 2. Where delay minutes come from (Pareto)

| Cause | Delay minutes | Share | Cumulative |
|---|---|---|---|
| Late aircraft | 24,961,931 | **39.84%** | 39.84% |
| Airline | 20,172,956 | **32.20%** | 72.04% |
| Air system | 14,335,762 | 22.88% | 94.92% |
| Weather | 3,100,233 | 4.95% | 99.87% |
| Security | 80,985 | 0.13% | 100% |

- **Two causes explain 72%** of delay minutes; three causes reach 95% (so the 80% line is crossed at the third cause).
- Long delays (1–3 hours) are the most late-aircraft-heavy (45.1% of their minutes). Very long delays (3+ hours) are the most airline-heavy (40.4%).

**Source:** `04_cause_breakdown.sql` → `cause_pareto`, `cause_by_delay_bucket`. Chart: `01_cause_pareto.png`.

**What it means:** most delay minutes are coded as knock-on delay or the airline's own operation. The weather code looks small because it covers only extreme weather: ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests.

---

## 3. Airline-side vs external cause codes

| Group | Share of delay minutes |
|---|---|
| Coded as airline (direct) | **32.20%** |
| Coded as late aircraft (knock-on) | **39.84%** |
| Coded as air system, weather or security | **27.96%** |

- **72% of delay minutes are coded as late-aircraft or airline causes.**
- This is not the same as 72% being controllable by airlines. The airline code alone is 32.2%. Late-aircraft delay is a knock-on effect whose first delay can come from weather, air traffic or the airline.
- What the airline can still influence: even when the first delay is external, the airline sets how tight the schedule is, how much buffer sits between flights, and whether spare aircraft or crew exist. Those choices affect how far one delay spreads.
- The true weather impact is larger than the 4.95% weather code suggests (see Definitions).

**Source:** `04_cause_breakdown.sql` → `cause_controllable_split`. Chart: `02_controllable_split.png`.

---

## 4. The late-aircraft chain (core root cause)

**By hour of scheduled departure** (05:00–23:00):
- Late-aircraft delay grows from **0.19 min per flight at 05:00 to 7.83 min at 20:00** (its share of the hour's delay minutes goes from 3.7% to 50.7%).
- The airline's own delay stays between **2.94 and 4.25 min per flight** all day.
- Delay rate climbs from **7.27% at 05:00 to 26.32% at 20:00**.

**By the aircraft's flight of the day** (same tail number, same day):

| Flight of the day | Delay rate | Late-aircraft min per flight |
|---|---|---|
| 1st | 12.98% | 0.89 |
| 2nd | 16.62% | 3.65 |
| 3rd | 18.97% | 4.97 |
| 4th | 21.74% | 5.62 |
| 5th | 23.99% | 7.30 |
| 6th+ | 25.26% | 8.09 |

**Previous flight effect:** when the same aircraft's previous flight that day was delayed, **64.09%** of next flights were delayed, vs **11.67%** after an on-time flight (**5.5 times** more likely). Chi-square p < 0.001, Cramér's V 0.48 (strong). This strongly suggests delay propagation but is not proof, because consecutive flights of the same aircraft share the same day's weather and airport congestion, which can delay both.

**Source:** `08_late_aircraft_chain.sql` → `chain_by_hour`, `chain_by_leg`, `chain_previous_leg`; `04_stats_checks.py`. Charts: `06_late_aircraft_buildup.png`, `07_delay_by_leg_of_day.png`, `08_previous_leg_effect.png`.

**What it means:** delays are not spread evenly. They start small in the morning and pile up through each aircraft's day. Protecting the rotation (buffers, spare aircraft) targets the largest cause code.

---

## 5. Time patterns

| Time band | Delay rate |
|---|---|
| Morning (05–11) | **12.80%** |
| Afternoon (12–16) | 20.37% |
| Evening (17–21) | **25.48%** |
| Night (22–04) | 21.26% |

- Day of week: Saturday is best (15.99%); Thursday (20.01%) and Monday (19.75%) are worst.
- The cause mix is stable across months (late aircraft 36–44%, airline 30–36%); weather's share peaks in February (7.3%).
- Hours 00–04 have only 22,546 flights (0.4%), so they are left out of the hourly charts.
- Chi-square: time band vs delay p < 0.001, Cramér's V 0.13 (moderate).

**Source:** `07_time_patterns.sql` → `time_by_hour`, `time_by_band`, `time_by_weekday`, `time_by_month`. Chart: `05_delay_rate_by_hour.png`.

---

## 6. Airlines

Ranked by **delay minutes coded as airline or late aircraft per completed flight** (fair across airline sizes). Below this is called "airline-coded minutes"; the SQL column is `controllable_min_per_flight`.

| Rank | Airline | Delay rate | Airline-coded min / flight | of which airline (direct) | of which late aircraft |
|---|---|---|---|---|---|
| 1 | Frontier (F9) | 26.16% | **10.89** | 3.85 | 7.04 |
| 2 | Spirit (NK) | 29.71% | **10.18** | 4.09 | 6.09 |
| 3 | United (UA) | 20.62% | **9.73** | 4.36 | 5.37 |
| 4 | JetBlue (B6) | 22.58% | 9.51 | 4.10 | 5.41 |
| 5 | Atlantic Southeast (EV) | 19.68% | 9.00 | 4.26 | 4.74 |
| … | | | | | |
| 13 | Alaska (AS) | 13.04% | 4.25 | 2.03 | 2.22 |
| 13 | Hawaiian (HA) | 11.33% | 4.25 | 2.58 | 1.67 |

- Industry average: **7.90** airline-coded minutes per completed flight.
- Highest delay rate: Spirit 29.71%. Lowest: Hawaiian 11.33%. Delta 13.56%.
- Highest *share* of airline-coded delay: Hawaiian 94.7%, Southwest 82.0%, SkyWest 75.5%. Share alone is misleading (Hawaiian has almost no air-system delay, so nearly all of its small delay is airline-coded), which is why the ranking uses minutes per flight.
- Chi-square: airline vs delay p < 0.001, but Cramér's V 0.08 (weak). Airlines differ in a real way, but the airline alone explains less than time of day or the previous-flight effect.

**Source:** `05_airline_analysis.sql` → `airline_summary`; `04_stats_checks.py`. Chart: `03_airline_ranking.png`.

**What it means:** most of Frontier's and Spirit's airline-coded minutes are late aircraft (tight low-cost rotations), so buffers matter most there. United, Atlantic Southeast and JetBlue have the highest direct airline delay per flight (4.1–4.4 min), which points at ground process.

---

## 7. Airports and routes (October excluded)

Top 20 busiest airports by departures, ranked by delay rate:
- Worst: **ORD 24.10%**, **LGA 23.95%**, BWI 22.59%, DEN 22.40%, JFK 22.10%. Best: SLC 13.56%, MSP 16.36%, ATL 16.44%.
- **Air-system heavy** (share of the airport's delay minutes vs 22.8% nationally): BOS 33.2%, CLT 31.4%, MSP 28.7%.
- **Weather heavy** (vs 5.0% nationally): ORD 10.1%, ATL 9.8%, DFW 8.8%.
- **Late-aircraft heavy**: SFO 49.6%, LGA 47.5%, LAX 45.9%, LAS 45.3%.

Worst routes (at least 1,000 completed flights): LGA–CMH 33.59%, RDU–LGA 33.39%, RIC–LGA 33.05%, PHL–SJU 32.81%, IAH–LAX 32.54%. **5 of the 15 worst routes touch LaGuardia.**

**Source:** `06_airport_analysis.sql` → `airport_top20`, `airport_national_benchmark`, `route_worst15`. Charts: `04_airport_cause_mix.png`, `11_worst_routes.png`.

**What it means:** hubs need different fixes. Air-system-heavy hubs (BOS, CLT, MSP) call for realistic block times and work with air traffic control; weather-heavy hubs (ORD, ATL, DFW) call for winter readiness; late-aircraft-heavy airports (SFO, LGA, LAX, LAS) call for rotation buffers.

---

## 8. Cancellations

| Reason | Cancelled flights | Share |
|---|---|---|
| Weather (B) | 48,851 | **54.35%** |
| Airline (A) | 25,262 | **28.11%** |
| Air system (C) | 15,749 | 17.52% |
| Security (D) | 22 | 0.02% |

- February is the worst month: **4.78%** of flights cancelled, 75% of them for weather.
- Highest cancellation rate: American Eagle (MQ) 5.10%, Atlantic Southeast (EV) 2.66%. Lowest: Hawaiian 0.22%, Alaska 0.39%, Delta 0.44%.
- The weather code is only 5% of delay minutes but weather is 54% of cancellations: in severe weather, airlines cancel rather than delay. Ordinary weather delays are mostly coded as air system, so the weather code understates weather's impact on delays.

**Source:** `09_cancellations.sql` → `cancel_by_reason`, `cancel_by_airline`, `cancel_by_month`. Chart: `09_cancellation_reasons.png`.

---

## 9. Recommendations (each with its supporting number)

1. **Stop the chain: add turnaround buffer to afternoon and evening rotations.** Late aircraft is 39.8% of delay minutes. After a delayed flight, 64% of next flights are delayed (vs 12%), a strong sign of propagation, though shared weather and congestion also play a part. Late-aircraft delay grows from 0.2 to 7.8 min per flight by 20:00. Focus first on aircraft flying 6+ legs a day (25.3% delayed) and on low-cost carriers where late aircraft is 6–7 min per flight (Frontier, Spirit).
2. **Fix the airline's own ground process, starting with the worst carriers.** Direct airline delay is 32.2% of delay minutes and is there from the first flight of the day (between 2.94 and 4.25 min per flight in every hour from 05:00 to 23:00). Frontier (10.9), Spirit (10.2) and United (9.7) have the most airline-coded minutes per flight vs 7.9 on average.
3. **Plan hub by hub for external delays.** Air system is 22.9% of delay minutes and 33% at BOS. 5 of the 15 worst routes touch LGA. Weather causes 54% of cancellations (75% in February), so winter plans matter most at weather-heavy hubs such as ORD.

## 10. Things that looked strange (reported, not hidden)

- October 2015 airport codes are numeric for every flight (486,165). Handled by excluding October from airport/route work only.
- 597 aircraft-days have two flights scheduled at the same minute on the same tail number. Very small (0.021%), handled with a tie-breaker.
- Very early hours (02:00–04:00) show a very high late-aircraft share (60–79%), but on fewer than 3,000 flights in total. A likely explanation is overnight flights waiting for an aircraft delayed the evening before, but the sample is too small to draw conclusions.
- Weather looks small in delay minutes (4.95%) but is the main reason for cancellations (54%). The weather code covers only extreme weather: ordinary weather is mostly coded as air system (NAS) delay, and some late-aircraft delay started with weather earlier in the day. So the true weather impact is larger than the 4.95% weather code suggests.

## 11. Limitations

- One year of data (2015); causes are self-reported by airlines; cause minutes exist only for 15+ minute delays.
- Cause codes are not controllability. The 72% coded as late-aircraft or airline causes includes knock-on delay that may have started with weather or air traffic, and the true weather impact is larger than the 4.95% weather code.
- The next-flight finding (64.09% vs 11.67%) strongly suggests delay propagation but is not proof: consecutive flights of the same aircraft share the same day's weather and airport congestion.
- No cost data, so actions are ranked by delay minutes, not money.
- US Airways data stops after June 2015 (merger with American).
