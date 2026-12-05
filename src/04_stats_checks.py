"""
04_stats_checks.py

Step 4 of the pipeline. Three chi-square tests that check whether the key
differences we report are real or could just be random noise.

What a chi-square test of independence does (in plain words):
  We build a table of counts, e.g. rows = airlines, columns = delayed / on time.
  If delay had NOTHING to do with the airline, every airline would have about
  the same delay rate. The test measures how far the real counts are from
  that "no difference" world. The p-value is the chance of seeing a gap this
  large if there were really no difference. A tiny p-value (< 0.05) means the
  difference is very unlikely to be chance.

A warning we print with every result:
  With 5.7 million flights, even a tiny difference gives a tiny p-value.
  So we also show the actual delay rates (how BIG the gap is) and Cramer's V,
  a 0-to-1 strength score computed from the same chi-square number
  (roughly: below 0.1 = weak, 0.1-0.3 = moderate, above 0.3 = strong).
  "Significant" tells us the gap is real; the rates tell us if it matters.
"""

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from db import TABLES_DIR, get_engine, run_query

# Each test: a name, the question, and a SQL query that returns one row per
# group with two counts: delayed and on_time (completed flights only).
TESTS = [
    {
        "name": "Delay vs airline",
        "question": "Is the delay rate really different across the 14 airlines?",
        "sql": """
            -- Business question: do airlines differ in how often their flights are delayed?
            SELECT airline              AS grp,
                   SUM(is_delayed)      AS delayed,
                   SUM(1 - is_delayed)  AS on_time
            FROM flights_clean
            WHERE is_completed
            GROUP BY airline
            ORDER BY airline
        """,
    },
    {
        "name": "Delay vs time of day",
        "question": "Is the delay rate really different across morning, afternoon, evening and night?",
        "sql": """
            -- Business question: does the time band of departure change the chance of delay?
            SELECT time_band            AS grp,
                   SUM(is_delayed)      AS delayed,
                   SUM(1 - is_delayed)  AS on_time
            FROM flights_clean
            WHERE is_completed
            GROUP BY time_band
            ORDER BY time_band
        """,
    },
    {
        "name": "Delay vs previous flight delayed",
        "question": "Is a flight more likely to be delayed when the same aircraft's previous flight was delayed?",
        "sql": """
            -- Business question: do delays carry over from one flight to the aircraft's next flight?
            WITH legs AS (
                SELECT is_delayed,
                       LAG(is_delayed) OVER (PARTITION BY tail_number, flight_date
                                             ORDER BY scheduled_departure, airline, flight_number) AS previous_leg_delayed
                FROM flights_clean
                WHERE is_completed AND tail_number IS NOT NULL
            )
            SELECT CASE previous_leg_delayed WHEN 1 THEN 'Previous delayed'
                                             ELSE 'Previous on time' END AS grp,
                   SUM(is_delayed)      AS delayed,
                   SUM(1 - is_delayed)  AS on_time
            FROM legs
            WHERE previous_leg_delayed IS NOT NULL
            GROUP BY 1
            ORDER BY 1
        """,
    },
]


def strength_label(v):
    if v < 0.1:
        return "weak"
    if v < 0.3:
        return "moderate"
    return "strong"


def main():
    engine = get_engine()
    results = []

    for test in TESTS:
        df = run_query(engine, test["sql"])
        df["delay_rate_pct"] = 100 * df["delayed"] / (df["delayed"] + df["on_time"])

        # The contingency table: one row per group, columns = [delayed, on_time]
        table = df[["delayed", "on_time"]].to_numpy()
        chi2, p_value, dof, _expected = chi2_contingency(table)

        # Cramer's V = sqrt(chi2 / (n * (smaller table dimension - 1)))
        n = table.sum()
        cramers_v = np.sqrt(chi2 / (n * (min(table.shape) - 1)))

        lowest = df.loc[df["delay_rate_pct"].idxmin()]
        highest = df.loc[df["delay_rate_pct"].idxmax()]
        is_significant = p_value < 0.05

        print(f"\n=== {test['name']} ===")
        print(f"Question: {test['question']}")
        print(df.to_string(index=False, float_format=lambda x: f"{x:.2f}"))
        print(f"chi-square = {chi2:,.0f}, degrees of freedom = {dof}, p-value = {p_value:.3g}, "
              f"Cramer's V = {cramers_v:.3f} ({strength_label(cramers_v)})")
        conclusion = (
            f"{'Yes' if is_significant else 'No'} - the difference is "
            f"{'statistically significant' if is_significant else 'not statistically significant'} "
            f"(p {'< 0.001' if p_value < 0.001 else f'= {p_value:.3f}'}). "
            f"Delay rate ranges from {lowest['delay_rate_pct']:.1f}% ({lowest['grp']}) "
            f"to {highest['delay_rate_pct']:.1f}% ({highest['grp']}); "
            f"strength of the link is {strength_label(cramers_v)} (Cramer's V {cramers_v:.2f})."
        )
        print("Conclusion:", conclusion)

        results.append({
            "test": test["name"],
            "question": test["question"],
            "chi_square": round(chi2, 1),
            "degrees_of_freedom": dof,
            "p_value": p_value,
            "cramers_v": round(cramers_v, 3),
            "strength": strength_label(cramers_v),
            "lowest_group": lowest["grp"],
            "lowest_delay_rate_pct": round(lowest["delay_rate_pct"], 2),
            "highest_group": highest["grp"],
            "highest_delay_rate_pct": round(highest["delay_rate_pct"], 2),
            "conclusion": conclusion,
        })

    out = pd.DataFrame(results)
    out.to_csv(TABLES_DIR / "stats_chi_square.csv", index=False)
    print("\nSaved outputs/tables/stats_chi_square.csv")


if __name__ == "__main__":
    main()
