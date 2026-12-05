# Tableau Public (Mac) – Step-by-Step Dashboard Guide

This guide builds two dashboards from the CSVs that `src/05_export_tableau.py` writes to `data/processed/`:

- **Dashboard 1 – "Where delays come from"**: KPI tiles, cause Pareto, cause-group split, monthly trend.
- **Dashboard 2 – "Where to act"**: airline ranking, airport hotspots, hour-of-day build-up, with **Airline** and **Month** filters.

Run `python run_all.py` first so the CSVs exist. Tableau Public is free: download it from the Tableau Public website and sign in with a free account (you need the account to save, because Tableau Public saves workbooks to your online profile).

> **Key idea:** the CSVs contain **counts and minutes**, never percentages. You create rates inside Tableau as `SUM(...) / SUM(...)`. That way, rates stay correct when you filter to one airline or one month. Never average a percentage column.

---

## Part 1 – The data files

| File | Rows | One row = | Used for |
|---|---|---|---|
| `kpi_airline_month.csv` | 162 | one airline in one month | KPI tiles, monthly trend, airline ranking |
| `cause_airline_month_long.csv` | 810 | one cause for one airline in one month | Pareto, cause-group split |
| `hourly_airline_month.csv` | 3,341 | one airline, month and departure hour | Hour-of-day charts |
| `airport_airline_month.csv` | 12,437 | one departure airport, airline and month (**no October**) | Airport map and cause mix |
| `routes.csv` | 1,663 | one route with 1,000+ completed flights (**no October**) | Optional route chart |
| `cancellations_airline_month.csv` | 440 | one cancellation reason for one airline in one month | Optional cancellation chart |

Why 162 and not 168 (14 airlines × 12 months)? US Airways only has data for January–June 2015.

---

## Part 2 – Connect the CSVs

Do this once for **each** file you need (start with the first four):

1. Open Tableau Public. On the start page, under **Connect → To a File**, click **Text file**.
2. Select `data/processed/kpi_airline_month.csv` → **Open**. Tableau shows the Data Source page with a preview.
3. Check the data types (the small icon above each column in the preview; click it to change):

   | Column | Set type to |
   |---|---|
   | `airline`, `airline_name`, `cause`, `cause_group`, `time_band`, `reason`, `airport_code`, `airport_name`, `city`, `route`, `origin_airport`, `destination_airport` | String (Abc) |
   | `state` | String; then Geographic Role → State/Province |
   | `latitude` | Number (decimal); Geographic Role → Latitude |
   | `longitude` | Number (decimal); Geographic Role → Longitude |
   | `month`, `dep_hour` | Number (whole) – converted to Dimension in step 5 |
   | all `*_flights` and `*_min` / `delay_minutes` columns | Number (whole) |

4. To add the next file: **Data → New Data Source → Text file**, then repeat step 3. Keep each CSV as its **own data source** (simplest; no joins needed).
5. Open a sheet (bottom-left **Sheet 1**). In the Data pane, find `month` under Measures (or below the line). Right-click → **Convert to Dimension**, then right-click → **Convert to Discrete**. Do the same for `dep_hour`. Do this in each data source that has these fields.
6. Optional but nicer: create a month name in each data source that has `month`. Right-click in the Data pane → **Create Calculated Field**, name it `Month Name`:
   ```
   DATENAME('month', MAKEDATE(2015, [month], 1))
   ```
   When you put it on a shelf, sort it by `month` (right-click the pill → Sort → Field → month, Minimum).

### Making the filters work across data sources

The **Airline** and **Month** filters must change charts from different CSVs. This works because every file uses the same field names `airline_name` and `month`:

1. Check **Data → Edit Blend Relationships…**: `airline_name` and `month` should be listed as automatic links between data sources. If not, choose **Custom** and add them.
2. When you add a filter (later), right-click it → **Apply to Worksheets → All Using Related Data Sources**.

---

## Part 3 – Calculated fields

Create these with **Analysis → Create Calculated Field** in the data source shown. Set the number format afterwards (right-click field → Default Properties → Number Format).

**In `kpi_airline_month`:**

| Name | Formula | Format |
|---|---|---|
| `Delay Rate` | `SUM([delayed_flights]) / SUM([completed_flights])` | Percentage, 1 decimal |
| `Cancel Rate` | `SUM([cancelled_flights]) / SUM([total_flights])` | Percentage, 2 decimals |
| `Avg Delay of Delayed (min)` | `SUM([delay_minutes_of_delayed]) / SUM([delayed_flights])` | Number, 1 decimal |
| `Airline-Coded Min per Flight` | `(SUM([airline_min]) + SUM([late_aircraft_min])) / SUM([completed_flights])` | Number, 2 decimals |
| `Airline Min per Flight` | `SUM([airline_min]) / SUM([completed_flights])` | Number, 2 decimals |
| `Late Aircraft Min per Flight` | `SUM([late_aircraft_min]) / SUM([completed_flights])` | Number, 2 decimals |

**In `cause_airline_month_long`:**

| Name | Formula |
|---|---|
| `Cause Group (3)` | `IF [cause] = "Airline" THEN "Coded as airline (direct)" ELSEIF [cause] = "Late aircraft" THEN "Coded as late aircraft (knock-on)" ELSE "Coded as air system, weather or security" END` |

**In `hourly_airline_month`:**

| Name | Formula |
|---|---|
| `Delay Rate` | `SUM([delayed_flights]) / SUM([completed_flights])` |
| `Late Aircraft Min per Flight` | `SUM([late_aircraft_min]) / SUM([completed_flights])` |
| `Airline Min per Flight` | `SUM([airline_min]) / SUM([completed_flights])` |
| `External Min per Flight` | `SUM([external_min]) / SUM([completed_flights])` |

**In `airport_airline_month`:**

| Name | Formula |
|---|---|
| `Delay Rate` | `SUM([delayed_flights]) / SUM([completed_flights])` |
| `Total Cause Min` | `SUM([late_aircraft_min]) + SUM([airline_min]) + SUM([air_system_min]) + SUM([weather_min]) + SUM([security_min])` |
| `Weather Share` | `SUM([weather_min]) / [Total Cause Min]` |
| `Air System Share` | `SUM([air_system_min]) / [Total Cause Min]` |

**Check your numbers:** with no filters, `Delay Rate` in `kpi_airline_month` should show **18.6%**, `Cancel Rate` **1.54%**, `Avg Delay of Delayed` **58.9**. If you see different values, a field is being averaged instead of summed.

**Use one colour per cause everywhere** (click the Color legend → Edit Colors): Late aircraft = blue, Airline = orange, Air system = teal, Weather = yellow, Security = pink, External = gray. Same colours as the PNG charts and the deck.

---

## Part 4 – Dashboard 1: "Where delays come from"

### Sheet "KPI Tiles" (data: `kpi_airline_month`)
- **Chart type:** Text table (big numbers).
- Drag `Measure Names` to **Columns**, `Measure Values` to **Text** (on the Marks card).
- On the Measure Values card, keep only: `SUM(total_flights)`, `Delay Rate`, `Cancel Rate`, `Avg Delay of Delayed (min)`.
- Format: Format → Font → size 20, bold.
- **Finding:** 5.82M flights, 18.6% delayed, 1.54% cancelled, 58.9 min average delay of a delayed flight.

### Sheet "Cause Pareto" (data: `cause_airline_month_long`)
- **Chart type:** Bars with a line (Pareto).
- **Columns:** `cause`. Sort descending by `SUM(delay_minutes)` (click the sort icon on the axis).
- **Rows:** `SUM(delay_minutes)`. Right-click the pill → **Quick Table Calculation → Percent of Total**.
- Drag `SUM(delay_minutes)` to Rows a **second** time. Right-click → **Edit Table Calculation**: Primary = **Running Total**, tick **Add secondary calculation**, Secondary = **Percent of Total**.
- On the second Rows pill: right-click → **Dual Axis**, then right-click the right axis → **Synchronize Axis** (both axes are 0–100%, so it is really one scale). On the Marks card for the second measure choose **Line**; for the first choose **Bar**.
- **Color:** `cause` on the bar marks.
- Add a reference line at 80%: Analytics pane → Constant Line → drop on the line axis → value 0.8.
- **Title:** "Late aircraft causes the largest share of delay minutes; two causes explain 72%".
- **Finding:** Late aircraft 39.8%, Airline 32.2% (running total 72%), Air system 22.9% (95%), Weather 5.0%, Security 0.1%.

### Sheet "Cause Group Split" (data: `cause_airline_month_long`)
- **Chart type:** Horizontal bar.
- **Rows:** `Cause Group (3)`. **Columns:** `SUM(delay_minutes)` → Quick Table Calculation → **Percent of Total**.
- **Color:** `Cause Group (3)` (orange, blue, gray). **Label:** the same percent field (drag it onto Label).
- **Title:** "72% of delay minutes are coded as late-aircraft or airline causes".
- **Finding:** airline 32.2% + late aircraft 39.8% = 72.0% coded as airline-side causes; air system, weather and security 28.0%. Codes are not the same as control: some late-aircraft delay starts with weather or air traffic, and ordinary weather is mostly coded as air system.

### Sheet "Monthly Trend" (data: `kpi_airline_month`)
- **Chart type:** Line.
- **Columns:** `month` (discrete) or `Month Name`. **Rows:** `Delay Rate`, then drag `Cancel Rate` onto the **same axis** (drop it on the y-axis when you see the double-ruler icon) so both use one % axis.
- **Color:** `Measure Names`.
- **Finding:** delays peak in June (23.5%) and February (23.4%) and are lowest in October (12.4%); cancellations peak in February (4.8%).

### Build Dashboard 1
1. Click the **New Dashboard** icon (bottom bar). Size (left pane): **Fixed size, 1200 × 800**.
2. Drag a **Text** object to the top: "Where US flight delays come from (2015)".
3. Drag "KPI Tiles" across the top, "Cause Pareto" to the middle-left, "Cause Group Split" to the middle-right, "Monthly Trend" along the bottom.
4. Optional: add the Airline and Month filters (see Dashboard 2, step 3) so the cause mix can be viewed for one airline.

---

## Part 5 – Dashboard 2: "Where to act"

### Sheet "Airline Ranking" (data: `kpi_airline_month`)
- **Chart type:** Stacked horizontal bar.
- **Rows:** `airline_name`. **Columns:** `Airline Min per Flight`, then drag `Late Aircraft Min per Flight` onto the same axis (this creates `Measure Values`).
- **Color:** `Measure Names` (orange = airline, blue = late aircraft). **Marks:** Bar, stacked (Analysis → Stack Marks → On).
- Sort `airline_name` by `Airline-Coded Min per Flight`, descending.
- **Tooltip:** add `Delay Rate` and `SUM(completed_flights)`.
- **Finding:** Frontier 10.9, Spirit 10.2, United 9.7 airline-coded (airline + late aircraft) minutes per flight vs 7.9 on average; Alaska and Hawaiian are lowest (4.25).

### Sheet "Airport Map" (data: `airport_airline_month`)
- **Chart type:** Symbol map.
- Double-click `longitude` then `latitude` (Tableau puts them on Columns/Rows).
- **Detail:** `airport_code`. **Size:** `SUM(completed_flights)`. **Color:** `Delay Rate` (sequential orange, Edit Colors → Orange). **Tooltip:** `airport_name`, `Delay Rate`, `Weather Share`, `Air System Share`.
- **Filter:** drag `completed_flights` to Filters → Sum → at least 20,000 (keeps the large airports readable).
- **Finding:** ORD (24.1%) and LGA (24.0%) are the worst large airports; SLC (13.6%) the best.

### Sheet "Airport Cause Mix" (data: `airport_airline_month`)
- **Chart type:** 100% stacked horizontal bar.
- **Rows:** `airport_code`. **Filter:** `airport_code` → **Top** tab → By field → Top **20** by `SUM(completed_flights)`.
- **Columns:** `Measure Values`; keep only `SUM(late_aircraft_min)`, `SUM(airline_min)`, `SUM(air_system_min)`, `SUM(weather_min)`, `SUM(security_min)`. Right-click → Quick Table Calculation → **Percent of Total**, then Edit Table Calculation → Compute Using → **Table (across)**.
- **Color:** `Measure Names` (the 5 cause colours). Sort `airport_code` by `Delay Rate` descending.
- **Finding:** BOS (33%), CLT (31%) and MSP (29%) are air-system heavy; ORD (10%), ATL (10%) and DFW (9%) are weather heavy.

### Sheet "Hour of Day" (data: `hourly_airline_month`)
- **Chart type:** Line.
- **Columns:** `dep_hour` (discrete). **Filter:** `dep_hour` → keep 5 to 23 (hours 0–4 have only 0.4% of flights).
- **Rows:** `Late Aircraft Min per Flight`; drag `Airline Min per Flight` and `External Min per Flight` onto the same axis.
- **Color:** `Measure Names` (blue, orange, gray).
- A second, simpler version: Rows = `Delay Rate` only, Marks = Bar.
- **Title:** "Late-aircraft delay grows from 0.2 to 7.8 min per flight by evening".
- **Finding:** late-aircraft minutes per flight rise from 0.19 (05:00) to 7.83 (20:00) while airline minutes stay at 2.9–4.3; delay rate rises from 7.3% to 26.3%.

### Build Dashboard 2
1. New Dashboard, fixed size 1200 × 800. Title text: "Where an airline should act first".
2. Layout: "Airline Ranking" left, "Hour of Day" top-right, "Airport Map" and "Airport Cause Mix" bottom-right.
3. **Filters:** click the "Airline Ranking" sheet on the dashboard → its drop-down arrow → **Filters** → `airline_name`. Do the same for `month`. On each filter card: drop-down → **Apply to Worksheets → All Using Related Data Sources**, and change the display to **Multiple Values (dropdown)**.
4. Optional: make the airline chart act as a filter. Dashboard → Actions → Add Action → Filter → Source: Airline Ranking, Run on: Select, Target: all other sheets. Clicking an airline then filters the hour and airport charts.
5. Note on the dashboard (Text object): "Airport charts exclude October 2015 (numeric airport codes in the source data)." If a user picks only October in the Month filter, the airport charts will be empty; that is expected.

---

## Part 6 – Publish

1. **File → Save to Tableau Public As…**, sign in, give the workbook a name such as "US Flight Delay Root Causes 2015".
2. The workbook opens in your browser on your Tableau Public profile. Copy the link for your CV / LinkedIn / GitHub README.
3. Everything on Tableau Public is public, which is fine here: the data is public US government data.

## Troubleshooting

| Problem | Fix |
|---|---|
| Delay rate shows something like 1,400% or 0.19 | Format the field as Percentage, and check the formula uses `SUM()/SUM()` |
| Month shows as one big number | `month` is still a measure: Convert to Dimension + Discrete |
| A filter changes only one chart | Filter card → Apply to Worksheets → All Using Related Data Sources; check Data → Edit Blend Relationships |
| Pareto line is on a different scale | Right-click the right axis → Synchronize Axis |
| Map shows no points | `latitude`/`longitude` need Geographic Roles; 3 airports (ECP, PBG, UST) have no coordinates in the source data and will not appear |
