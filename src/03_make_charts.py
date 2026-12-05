"""
03_make_charts.py

Step 3 of the pipeline. Reads the CSV results from outputs/tables/ and draws
one PNG chart per finding into outputs/charts/.

Rules followed for every chart:
  * One finding per chart, and the title STATES the finding.
  * Numbers in titles are read from the result tables, never typed by hand.
  * Every cause always has the same colour, so charts are easy to compare.
  * One y-axis only, labelled axes, no 3D, no clutter.
"""

import matplotlib

matplotlib.use("Agg")  # draw to files only; no window needed
import matplotlib.pyplot as plt
import pandas as pd

from db import CHARTS_DIR, TABLES_DIR

# ---- Consistent colours for the five causes (used in every chart) ----
CAUSE_COLORS = {
    "Late aircraft": "#257de0",  # blue
    "Airline": "#f47230",        # orange
    "Air system": "#00b894",     # aqua
    "Weather": "#f2a600",        # yellow
    "Security": "#ee7fac",       # pink
}
EXTERNAL_GRAY = "#9c9c9c"
HIGHLIGHT = "#257de0"
MUTED = "#c8c8c8"
TEXT = "#191919"
TEXT_LIGHT = "#666666"
SOURCE_NOTE = "Source: US DOT on-time performance data, 2015 domestic flights (Kaggle)."

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.edgecolor": "#bbbbbb",
    "axes.labelcolor": TEXT,
    "xtick.color": TEXT_LIGHT,
    "ytick.color": TEXT_LIGHT,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 100,
})


def load(name):
    """Read one result table from outputs/tables/."""
    return pd.read_csv(TABLES_DIR / f"{name}.csv")


def finish(fig, ax, file_name, subtitle=None, note=None):
    """Add subtitle + source note, then save the chart as PNG."""
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=10.5,
                color=TEXT_LIGHT, va="bottom")
    footer = SOURCE_NOTE if note is None else f"{note}\n{SOURCE_NOTE}"
    # y slightly below 0 puts the footer under the x-axis label; bbox_inches="tight" keeps it in the PNG
    fig.text(0.01, -0.01, footer, fontsize=8.5, color=TEXT_LIGHT, va="top")
    fig.savefig(CHARTS_DIR / file_name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved outputs/charts/{file_name}")


def chart_cause_pareto():
    df = load("cause_pareto")  # already sorted, biggest cause first
    top2 = df["cumulative_pct"].iloc[1]
    fig, ax = plt.subplots(figsize=(10, 5.8))
    colors = [CAUSE_COLORS[c] for c in df["cause"]]
    bars = ax.bar(df["cause"], df["pct_of_delay_minutes"], color=colors, width=0.6)
    # Cumulative line on the SAME % axis (0-100), so no second y-axis is needed
    ax.plot(df["cause"], df["cumulative_pct"], color=TEXT, marker="o", linewidth=2)
    for bar, pct in zip(bars, df["pct_of_delay_minutes"]):
        ax.text(bar.get_x() + bar.get_width() / 2, pct + 1.5, f"{pct:.1f}%",
                ha="center", fontsize=10, color=TEXT)
    # Label the running total from the 2nd cause on (the 1st equals its bar label)
    for x, cum in enumerate(df["cumulative_pct"]):
        if x > 0:
            ax.text(x + 0.08, cum + 2.5, f"cum. {cum:.1f}%", fontsize=9.5, color=TEXT_LIGHT)
    ax.axhline(80, color=TEXT_LIGHT, linestyle="--", linewidth=1)
    ax.text(4.35, 81, "80%", fontsize=9, color=TEXT_LIGHT, ha="right")
    ax.set_ylim(0, 110)
    ax.set_ylabel("Share of total delay minutes (%)")
    ax.set_xlabel("Reported delay cause")
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.set_title(f"Late aircraft is the largest delay cause code; "
                 f"two codes account for {top2:.0f}% of delay minutes", pad=28)
    finish(fig, ax, "01_cause_pareto.png",
           subtitle="Bars = share of delay minutes by cause. Line = running total (Pareto).",
           note="Delay minutes are reported only for flights arriving 15+ minutes late. The weather code covers extreme "
                "weather only;\nordinary weather is mostly coded as air system, so weather's true impact is larger "
                "than its bar.")


def chart_controllable_split():
    df = load("cause_controllable_split")
    controllable = df.loc[df["cause_group"].str.startswith("Controllable"), "pct_of_delay_minutes"].sum()
    labels = ["Airline (direct)\ncrew, maintenance, ground ops",
              "Late aircraft (knock-on)\nplane arrived late from previous flight",
              "External\nair system, weather, security"]
    colors = [CAUSE_COLORS["Airline"], CAUSE_COLORS["Late aircraft"], EXTERNAL_GRAY]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    bars = ax.barh(labels[::-1], df["pct_of_delay_minutes"][::-1], color=colors[::-1], height=0.55)
    for bar, pct, minutes in zip(bars, df["pct_of_delay_minutes"][::-1], df["delay_minutes"][::-1]):
        ax.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2,
                f"{pct:.1f}%  ({minutes / 1e6:.1f}M min)", va="center", fontsize=10.5, color=TEXT)
    ax.set_xlim(0, 55)
    ax.set_xlabel("Share of total delay minutes (%)")
    ax.xaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.set_title(f"{controllable:.0f}% of delay minutes are coded as late-aircraft or airline causes", pad=28)
    finish(fig, ax, "02_controllable_split.png",
           subtitle="Orange + blue = airline-side cause codes. Gray = air system, weather and security codes.",
           note="Codes are not the same as control: late-aircraft delay can start with weather or air traffic, and "
                "ordinary weather is\nmostly coded as air system, so weather's true impact is larger than its code shows.")


def chart_airline_ranking():
    df = load("airline_summary").copy()
    # The two parts of airline-coded minutes per flight (both computed in SQL)
    df["airline_part"] = df["airline_min_per_flight"]
    df["late_part"] = df["late_aircraft_min_per_flight"]
    df = df.sort_values("controllable_min_per_flight")  # smallest at bottom of a barh
    top3 = df.sort_values("controllable_min_per_flight", ascending=False)["airline_name"].head(3)
    short = {n: n.replace(" Inc.", "").replace(" Co.", "").replace(" Airlines", "").replace(" Air Lines", "")
                 .replace(" Airways", "") for n in df["airline_name"]}
    names = [short[n] for n in df["airline_name"]]

    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.barh(names, df["airline_part"], color=CAUSE_COLORS["Airline"], height=0.65, label="Airline (direct)")
    ax.barh(names, df["late_part"], left=df["airline_part"], color=CAUSE_COLORS["Late aircraft"],
            height=0.65, label="Late aircraft (knock-on)")
    for y, (v, rate) in enumerate(zip(df["controllable_min_per_flight"], df["delay_rate_pct"])):
        ax.text(v + 0.15, y, f"{v:.1f} min   (delay rate {rate:.0f}%)", va="center", fontsize=9.5, color=TEXT)
    ax.set_xlim(0, df["controllable_min_per_flight"].max() * 1.45)
    ax.set_xlabel("Airline-coded delay minutes per completed flight (airline + late aircraft)")
    ax.xaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", frameon=False)
    t = [short[n] for n in top3]
    ax.set_title(f"{t[0]}, {t[1]} and {t[2]} have the most airline-coded delay minutes per flight", pad=28)
    finish(fig, ax, "03_airline_ranking.png",
           subtitle="Minutes coded as airline or late aircraft, divided by completed flights (fair across sizes).")


def chart_airport_cause_mix():
    df = load("airport_top20").sort_values("delay_rate_pct")  # worst at top of a barh
    causes = [("Late aircraft", "late_aircraft_pct"), ("Airline", "airline_pct"),
              ("Air system", "air_system_pct"), ("Weather", "weather_pct"), ("Security", "security_pct")]
    labels = [f"{code}  ({rate:.0f}%)" for code, rate in zip(df["airport_code"], df["delay_rate_pct"])]
    fig, ax = plt.subplots(figsize=(10.5, 7.5))
    left = pd.Series(0.0, index=df.index)
    for cause, col in causes:
        ax.barh(labels, df[col], left=left, color=CAUSE_COLORS[cause], height=0.7, label=cause,
                edgecolor="white", linewidth=1)
        left = left + df[col]
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of the airport's delay minutes (%)")
    ax.set_ylabel("Airport  (delay rate of departing flights)")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, title="Cause")
    worst = df.sort_values("delay_rate_pct", ascending=False).iloc[0]
    wx = df.sort_values("weather_pct", ascending=False).iloc[0]
    nas = df.sort_values("air_system_pct", ascending=False).iloc[0]
    if worst["airport_code"] == wx["airport_code"]:
        title = (f"{worst['airport_code']} has the highest delay rate of the 20 busiest airports and the "
                 f"largest weather share; {nas['airport_code']} is the most air-system-heavy")
    else:
        title = (f"{worst['airport_code']} has the highest delay rate of the 20 busiest airports; "
                 f"{wx['airport_code']} is the most weather-heavy")
    ax.set_title(title, pad=28)
    finish(fig, ax, "04_airport_cause_mix.png",
           subtitle="20 busiest airports by departures, sorted by delay rate. Bars show the cause mix.",
           note="October 2015 excluded (airport codes are numeric that month).")


def chart_delay_by_hour():
    df = load("time_by_hour")
    early = df[df["dep_hour"] < 5]
    main = df[df["dep_hour"] >= 5]
    early_share = 100 * early["total_flights"].sum() / df["total_flights"].sum()
    low = main.loc[main["delay_rate_pct"].idxmin()]
    high = main.loc[main["delay_rate_pct"].idxmax()]
    colors = [HIGHLIGHT if h in (low["dep_hour"], high["dep_hour"]) else MUTED for h in main["dep_hour"]]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(main["dep_hour"], main["delay_rate_pct"], color=colors, width=0.75)
    for row in (low, high):
        ax.text(row["dep_hour"], row["delay_rate_pct"] + 0.6, f"{row['delay_rate_pct']:.1f}%",
                ha="center", fontsize=10, color=TEXT)
    ax.set_xticks(main["dep_hour"])
    ax.set_xticklabels([f"{h:02d}" for h in main["dep_hour"]])
    ax.set_xlabel("Scheduled departure hour")
    ax.set_ylabel("Delay rate (% of completed flights 15+ min late)")
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.set_title(f"Delay rate climbs from {low['delay_rate_pct']:.0f}% at {int(low['dep_hour']):02d}:00 "
                 f"to {high['delay_rate_pct']:.0f}% at {int(high['dep_hour']):02d}:00", pad=28)
    finish(fig, ax, "05_delay_rate_by_hour.png",
           subtitle="Delays build up through the day.",
           note=f"Hours 00-04 not shown: only {early_share:.1f}% of flights.")


def chart_late_aircraft_buildup():
    df = load("chain_by_hour")
    df = df[df["dep_hour"] >= 5]
    first, peak = df.iloc[0], df.loc[df["late_aircraft_min_per_flight"].idxmax()]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    series = [("late_aircraft_min_per_flight", "Late aircraft (knock-on)", CAUSE_COLORS["Late aircraft"]),
              ("airline_min_per_flight", "Airline (direct)", CAUSE_COLORS["Airline"]),
              ("external_min_per_flight", "External (air system, weather, security)", EXTERNAL_GRAY)]
    for col, label, color in series:
        ax.plot(df["dep_hour"], df[col], color=color, linewidth=2.2, marker="o", markersize=4, label=label)
        ax.text(df["dep_hour"].iloc[-1] + 0.3, df[col].iloc[-1], label.split(" (")[0],
                color=TEXT, fontsize=9.5, va="center")
    ax.set_xticks(df["dep_hour"])
    ax.set_xticklabels([f"{h:02d}" for h in df["dep_hour"]])
    ax.set_xlim(4.5, 25.5)
    ax.set_xlabel("Scheduled departure hour")
    ax.set_ylabel("Average delay minutes per completed flight")
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False)
    ax.set_title(f"Late-aircraft delay grows from {first['late_aircraft_min_per_flight']:.1f} to "
                 f"{peak['late_aircraft_min_per_flight']:.1f} min per flight by evening; the airline's own\n"
                 f"delay stays between {df['airline_min_per_flight'].min():.1f} and "
                 f"{df['airline_min_per_flight'].max():.1f} min all day", pad=28)
    finish(fig, ax, "06_late_aircraft_buildup.png",
           subtitle="One early delay spreads to the same aircraft's later flights.")


def chart_chain_by_leg():
    df = load("chain_by_leg")
    prev = load("chain_previous_leg").set_index("previous_leg_status")["delay_rate_pct"]
    fig, ax = plt.subplots(figsize=(10, 5.3))
    colors = [MUTED] * (len(df) - 1) + [HIGHLIGHT]
    colors[0] = HIGHLIGHT
    bars = ax.bar(df["leg_of_day"].astype(str), df["delay_rate_pct"], color=colors, width=0.6)
    for bar, v in zip(bars, df["delay_rate_pct"]):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.5, f"{v:.1f}%", ha="center", fontsize=10, color=TEXT)
    ax.set_xlabel("Aircraft's flight of the day (1 = first flight)")
    ax.set_ylabel("Delay rate (%)")
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ax.set_title(f"The delay rate rises with each flight an aircraft has flown that day: "
                 f"{df['delay_rate_pct'].iloc[0]:.0f}% on the 1st, {df['delay_rate_pct'].iloc[-1]:.0f}% on the 6th+",
                 pad=28)
    finish(fig, ax, "07_delay_by_leg_of_day.png",
           subtitle=f"When the previous flight of the same aircraft was delayed, {prev['Previous flight delayed']:.0f}% "
                    f"of next flights were delayed (vs {prev['Previous flight on time']:.0f}% after an on-time flight).",
           note="Flights ordered by scheduled departure per aircraft (tail number) per calendar day.")


def chart_previous_leg():
    df = load("chain_previous_leg").sort_values("delay_rate_pct")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.barh(df["previous_leg_status"], df["delay_rate_pct"], color=[MUTED, HIGHLIGHT], height=0.55)
    for bar, v, n in zip(bars, df["delay_rate_pct"], df["flights"]):
        ax.text(v + 1, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%  of {n / 1e6:.2f}M flights",
                va="center", fontsize=10.5, color=TEXT)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Delay rate of the NEXT flight by the same aircraft (%)")
    ratio = df["delay_rate_pct"].max() / df["delay_rate_pct"].min()
    ax.set_title(f"After a delayed flight, the aircraft's next flight is {ratio:.1f}x more likely to be delayed",
                 pad=28)
    finish(fig, ax, "08_previous_leg_effect.png",
           subtitle="Same aircraft, same day, consecutive flights.",
           note="Strong sign of delay propagation, not proof: both flights share the same day's weather and "
                "airport congestion.")


def chart_cancellation_reasons():
    df = load("cancel_by_reason").sort_values("cancelled_flights")
    colors = {"Weather": CAUSE_COLORS["Weather"], "Airline": CAUSE_COLORS["Airline"],
              "Air system": CAUSE_COLORS["Air system"], "Security": CAUSE_COLORS["Security"]}
    fig, ax = plt.subplots(figsize=(9.5, 4.5))
    bars = ax.barh(df["cancellation_reason_name"], df["pct_of_cancellations"],
                   color=[colors[r] for r in df["cancellation_reason_name"]], height=0.55)
    for bar, pct, n in zip(bars, df["pct_of_cancellations"], df["cancelled_flights"]):
        ax.text(pct + 0.8, bar.get_y() + bar.get_height() / 2, f"{pct:.1f}%  ({n:,} flights)",
                va="center", fontsize=10.5, color=TEXT)
    ax.set_xlim(0, 75)
    ax.set_xlabel("Share of cancelled flights (%)")
    top = df.iloc[-1]
    second = df.iloc[-2]
    ax.set_title(f"{top['cancellation_reason_name']} causes {top['pct_of_cancellations']:.0f}% of cancellations; "
                 f"airlines themselves cause {second['pct_of_cancellations']:.0f}%", pad=28)
    total = df["cancelled_flights"].sum()
    finish(fig, ax, "09_cancellation_reasons.png",
           subtitle=f"{total:,} cancelled flights in 2015, by reported reason.")


def chart_monthly_trend():
    df = load("overview_monthly")
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    fig, ax = plt.subplots(figsize=(10, 5.3))
    ax.plot(month_names, df["delay_rate_pct"], color=HIGHLIGHT, linewidth=2.2, marker="o", label="Delay rate")
    ax.plot(month_names, df["cancel_rate_pct"], color=CAUSE_COLORS["Weather"], linewidth=2.2, marker="o",
            label="Cancellation rate")
    ax.text(11.25, df["delay_rate_pct"].iloc[-1], "Delay rate", va="center", fontsize=9.5, color=TEXT)
    ax.text(11.25, df["cancel_rate_pct"].iloc[-1], "Cancellation rate", va="center", fontsize=9.5, color=TEXT)
    ax.set_xlim(-0.3, 13.2)
    ax.set_ylim(0, df["delay_rate_pct"].max() * 1.2)
    ax.set_ylabel("% of flights")
    ax.set_xlabel("Month (2015)")
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    ranked = df.sort_values("delay_rate_pct", ascending=False)
    worst, second = ranked.iloc[0], ranked.iloc[1]
    best = ranked.iloc[-1]
    peak_text = f"{month_names[int(worst['month']) - 1]}"
    # If the top two months are almost tied (< 0.5 points apart), name both
    if worst["delay_rate_pct"] - second["delay_rate_pct"] < 0.5:
        peak_text += f" and {month_names[int(second['month']) - 1]}"
    ax.set_title(f"Delays peak in {peak_text} ({worst['delay_rate_pct']:.0f}%), summer and winter, "
                 f"and are lowest in {month_names[int(best['month']) - 1]} ({best['delay_rate_pct']:.0f}%)", pad=28)
    finish(fig, ax, "10_monthly_trend.png",
           subtitle="Delay rate = completed flights 15+ min late. Cancellation rate = cancelled / all flights.")


def chart_worst_routes():
    df = load("route_worst15").sort_values("delay_rate_pct")
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bars = ax.barh(df["route"], df["delay_rate_pct"], color=MUTED, height=0.65)
    for bar, v, n in zip(bars, df["delay_rate_pct"], df["completed_flights"]):
        ax.text(v + 0.3, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%  ({n:,} flights)",
                va="center", fontsize=9.5, color=TEXT)
    ax.set_xlim(0, df["delay_rate_pct"].max() * 1.35)
    ax.set_xlabel("Delay rate (%)")
    lga = df["route"].str.contains("LGA").sum()
    ax.set_title(f"{lga} of the 15 most-delayed routes touch New York LaGuardia (LGA)", pad=28)
    finish(fig, ax, "11_worst_routes.png",
           subtitle="Routes with at least 1,000 completed flights, ranked by delay rate.",
           note="October 2015 excluded (airport codes are numeric that month).")


def main():
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    chart_cause_pareto()
    chart_controllable_split()
    chart_airline_ranking()
    chart_airport_cause_mix()
    chart_delay_by_hour()
    chart_late_aircraft_buildup()
    chart_chain_by_leg()
    chart_previous_leg()
    chart_cancellation_reasons()
    chart_monthly_trend()
    chart_worst_routes()
    print("All charts saved to outputs/charts/")


if __name__ == "__main__":
    main()
