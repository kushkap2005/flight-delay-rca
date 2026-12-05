"""
06_build_deck.py

Step 6 of the pipeline. Builds a 10-slide consulting-style PowerPoint deck
(outputs/deck/Flight_Delay_RCA.pptx) with python-pptx.

Every number on the slides is read from the CSV results in outputs/tables/,
so the deck always matches the latest run of the analysis. Nothing is typed in
by hand.
"""

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from db import CHARTS_DIR, DECK_DIR, TABLES_DIR

# ---- Look and feel ----
DARK = RGBColor(0x19, 0x19, 0x19)
GRAY = RGBColor(0x66, 0x66, 0x66)
LIGHT_GRAY = RGBColor(0xF2, 0xF2, 0xF2)
BLUE = RGBColor(0x25, 0x7D, 0xE0)
ORANGE = RGBColor(0xF4, 0x72, 0x30)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SLIDE_W, SLIDE_H = Inches(13.333), Inches(7.5)
SOURCE = "Source: US DOT on-time performance data, 2015 US domestic flights (Kaggle). Analysis: SQL + Python."


def load(name):
    return pd.read_csv(TABLES_DIR / f"{name}.csv")


# =====================================================================
# Read every number used in the deck from the result tables
# =====================================================================
kpi = load("overview_kpis").iloc[0]
pareto = load("cause_pareto").set_index("cause")
split = load("cause_controllable_split")
airlines = load("airline_summary")
airports = load("airport_top20")
chain_hour = load("chain_by_hour")
chain_leg = load("chain_by_leg")
prev_leg = load("chain_previous_leg").set_index("previous_leg_status")
cancel_reason = load("cancel_by_reason").set_index("cancellation_reason_name")
cancel_month = load("cancel_by_month")
time_band = load("time_by_band").set_index("time_band")
routes = load("route_worst15")
dq_months = load("dq_airport_codes_by_month")

controllable_pct = split.loc[split["cause_group"].str.startswith("Controllable"), "pct_of_delay_minutes"].sum()
external_pct = split.loc[split["cause_group"].str.startswith("External"), "pct_of_delay_minutes"].sum()
top2_cum = pareto["cumulative_pct"].iloc[1]
top3_cum = pareto["cumulative_pct"].iloc[2]
late_pct = pareto.loc["Late aircraft", "pct_of_delay_minutes"]
airline_pct = pareto.loc["Airline", "pct_of_delay_minutes"]
nas_pct = pareto.loc["Air system", "pct_of_delay_minutes"]
weather_pct = pareto.loc["Weather", "pct_of_delay_minutes"]
security_pct = pareto.loc["Security", "pct_of_delay_minutes"]

hours = chain_hour[chain_hour["dep_hour"] >= 5]
late_first = hours.iloc[0]
late_peak = hours.loc[hours["late_aircraft_min_per_flight"].idxmax()]
airline_min_lo = hours["airline_min_per_flight"].min()
airline_min_hi = hours["airline_min_per_flight"].max()
prev_delayed = prev_leg.loc["Previous flight delayed", "delay_rate_pct"]
prev_ontime = prev_leg.loc["Previous flight on time", "delay_rate_pct"]
leg1 = chain_leg["delay_rate_pct"].iloc[0]
leg6 = chain_leg["delay_rate_pct"].iloc[-1]
morning = time_band.loc["1-Morning (05-11)", "delay_rate_pct"]
evening = time_band.loc["3-Evening (17-21)", "delay_rate_pct"]

airlines_ranked = airlines.sort_values("controllable_min_per_flight", ascending=False)
a1, a2, a3 = airlines_ranked.iloc[0], airlines_ranked.iloc[1], airlines_ranked.iloc[2]
a_best = airlines_ranked.iloc[-1]
fleet_avg_ctrl = (airlines["controllable_min_per_flight"] * airlines["completed_flights"]).sum() / airlines["completed_flights"].sum()
# Airlines with the most DIRECT airline delay minutes per completed flight
direct_top = airlines.sort_values("airline_min_per_flight", ascending=False).head(2)
worst_rate = airlines.sort_values("delay_rate_pct", ascending=False).iloc[0]
best_rate = airlines.sort_values("delay_rate_pct").iloc[0]

ap_worst = airports.sort_values("delay_rate_pct", ascending=False)
ap1, ap2 = ap_worst.iloc[0], ap_worst.iloc[1]
ap_best = ap_worst.iloc[-1]
ap_nas = airports.sort_values("air_system_pct", ascending=False).head(3)
ap_wx = airports.sort_values("weather_pct", ascending=False).head(3)
lga_routes = routes["route"].str.contains("LGA").sum()

weather_cancel = cancel_reason.loc["Weather", "pct_of_cancellations"]
airline_cancel = cancel_reason.loc["Airline", "pct_of_cancellations"]
feb = cancel_month.loc[cancel_month["month"] == 2].iloc[0]
feb_weather_share = 100 * feb["weather_cancellations"] / feb["cancelled_flights"]
october_numeric = int(dq_months.loc[dq_months["month"] == 10, "flights_with_numeric_codes"].iloc[0])


def short_name(name):
    """'Frontier Airlines Inc.' -> 'Frontier' (for compact slide text)."""
    for word in [" Airlines", " Air Lines", " Airways", " Inc.", " Co.", " Air"]:
        name = name.replace(word, "")
    return name.strip()


def fmt_m(n):
    """5819079 -> '5.82M'"""
    return f"{n / 1e6:.2f}M"


# =====================================================================
# Small drawing helpers
# =====================================================================
def add_text(slide, left, top, width, height, text, size=14, bold=False, color=DARK,
             align=PP_ALIGN.LEFT):
    """Add a text box. `text` can be a string or a list of lines (one paragraph each)."""
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_after = Pt(6)
        for run in p.runs:
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
    return box


def add_bullets(slide, left, top, width, height, bullets, size=14):
    """Bulleted list using a simple '•' character, so it looks the same everywhere."""
    return add_text(slide, left, top, width, height, [f"•  {b}" for b in bullets], size=size)


def add_box(slide, left, top, width, height, fill=LIGHT_GRAY, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    shape.shadow.inherit = False
    return shape


def add_picture_fit(slide, path, left, top, max_w, max_h):
    """Insert an image as large as possible inside a box, keeping its proportions."""
    with Image.open(path) as img:
        w, h = img.size
    scale = min(max_w / w, max_h / h)
    pic_w, pic_h = int(w * scale), int(h * scale)
    return slide.shapes.add_picture(str(path), left + (max_w - pic_w) // 2, top, pic_w, pic_h)


def new_slide(prs, title, number):
    """Blank slide with a full-sentence title, a blue accent bar, source line and page number."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # layout 6 = blank
    add_box(slide, Inches(0.5), Inches(0.35), Inches(0.12), Inches(0.9), fill=BLUE)
    add_text(slide, Inches(0.75), Inches(0.3), Inches(12), Inches(1.0), title, size=24, bold=True)
    add_text(slide, Inches(0.5), Inches(7.0), Inches(11), Inches(0.35), SOURCE, size=9, color=GRAY)
    add_text(slide, Inches(12.3), Inches(7.0), Inches(0.6), Inches(0.35), str(number), size=9,
             color=GRAY, align=PP_ALIGN.RIGHT)
    return slide


def add_kpi_tile(slide, left, top, value, label, accent=BLUE):
    add_box(slide, left, top, Inches(2.3), Inches(1.25))
    add_box(slide, left, top, Inches(0.08), Inches(1.25), fill=accent)
    add_text(slide, left + Inches(0.2), top + Inches(0.12), Inches(2.0), Inches(0.7), value, size=28, bold=True)
    add_text(slide, left + Inches(0.2), top + Inches(0.8), Inches(2.0), Inches(0.6), label, size=11, color=GRAY)


# =====================================================================
# Slides
# =====================================================================
def slide_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_box(slide, 0, 0, SLIDE_W, SLIDE_H, fill=WHITE)
    add_box(slide, Inches(0.8), Inches(2.3), Inches(0.15), Inches(2.2), fill=BLUE)
    add_text(slide, Inches(1.2), Inches(2.2), Inches(11), Inches(1.4),
             "What really delays US flights, and where should an airline act first?", size=36, bold=True)
    add_text(slide, Inches(1.2), Inches(3.6), Inches(11), Inches(0.8),
             f"Root cause analysis of {fmt_m(kpi['total_flights'])} US domestic flights in 2015", size=20, color=GRAY)
    add_text(slide, Inches(1.2), Inches(4.3), Inches(11), Inches(0.6),
             "Diagnostic analytics with PostgreSQL, Python and simple statistics  |  Prepared by KK", size=14, color=GRAY)
    add_text(slide, Inches(1.2), Inches(6.8), Inches(11), Inches(0.4), SOURCE, size=9, color=GRAY)


def slide_problem(prs):
    slide = new_slide(prs, f"Nearly 1 in 5 completed flights arrived 15+ minutes late in 2015, "
                           f"adding up to {kpi['total_delay_minutes_of_delayed'] / 1e6:.1f} million delay minutes", 2)
    tiles = [
        (fmt_m(kpi["total_flights"]), "scheduled flights in 2015"),
        (f"{kpi['delay_rate_pct']:.1f}%", "of completed flights delayed 15+ min"),
        (f"{kpi['avg_delay_of_delayed_min']:.0f} min", "average delay of a delayed flight"),
        (f"{kpi['cancel_rate_pct']:.2f}%", f"cancelled ({int(kpi['cancelled_flights']):,} flights)"),
    ]
    for i, (value, label) in enumerate(tiles):
        add_kpi_tile(slide, Inches(0.6), Inches(1.55) + i * Inches(1.35), value, label,
                     accent=ORANGE if i == 3 else BLUE)
    add_picture_fit(slide, CHARTS_DIR / "10_monthly_trend.png", Inches(3.3), Inches(1.5), Inches(9.5), Inches(5.3))


def slide_approach(prs):
    slide = new_slide(prs, "We followed a simple diagnostic path: size the problem, find the vital few causes, "
                           "drill down, then recommend", 3)
    steps = [
        ("1. Pareto", "Which causes explain most delay minutes?"),
        ("2. Drill-down", "By airline, airport, route, hour, day and month"),
        ("3. Root causes", "Follow each aircraft through its day to see how delays spread"),
        ("4. Recommendations", "Three actions, each backed by a number"),
    ]
    box_w, gap, top = Inches(2.85), Inches(0.25), Inches(1.7)
    for i, (head, body) in enumerate(steps):
        left = Inches(0.6) + i * (box_w + gap)
        add_box(slide, left, top, box_w, Inches(1.9), fill=BLUE if i == 0 else LIGHT_GRAY)
        color = WHITE if i == 0 else DARK
        add_text(slide, left + Inches(0.2), top + Inches(0.2), box_w - Inches(0.4), Inches(0.5), head,
                 size=16, bold=True, color=color)
        add_text(slide, left + Inches(0.2), top + Inches(0.8), box_w - Inches(0.4), Inches(1.0), body,
                 size=13, color=color)
    add_text(slide, Inches(0.6), Inches(3.95), Inches(12), Inches(0.5), "Definitions and data checks",
             size=16, bold=True)
    add_bullets(slide, Inches(0.6), Inches(4.45), Inches(12.2), Inches(2.5), [
        "Delayed = arrived 15+ minutes late (US DOT standard). Delay rate = delayed / completed flights.",
        "Verified: cause minutes are reported for every 15+ min late flight, for no other flight, and always add up "
        "to the arrival delay.",
        f"October 2015 uses numeric airport IDs ({october_numeric:,} flights), so October is left out of airport "
        "and route analysis only.",
        "Cancellations analysed separately by reason. Three chi-square tests confirm the key differences are not "
        "chance. No machine learning: the question is 'why', not 'predict'.",
    ], size=13)


def slide_pareto(prs):
    slide = new_slide(prs, f"Two cause codes, late aircraft and airline, account for "
                           f"{top2_cum:.0f}% of all delay minutes", 4)
    add_picture_fit(slide, CHARTS_DIR / "01_cause_pareto.png", Inches(0.4), Inches(1.45), Inches(8.3), Inches(5.4))
    add_bullets(slide, Inches(8.9), Inches(1.7), Inches(4.1), Inches(5), [
        f"Late aircraft: {late_pct:.1f}% of delay minutes, the single largest cause.",
        f"Airline (crew, maintenance, ground handling): {airline_pct:.1f}%.",
        f"Air system (air traffic control, airport congestion): {nas_pct:.1f}%. The top three reach "
        f"{top3_cum:.0f}%.",
        f"The weather code is only {weather_pct:.1f}%, but it covers extreme weather only. Ordinary weather is "
        "mostly coded as air system, so weather's true impact is larger.",
        "So the 'vital few' are mostly coded as knock-on or airline causes.",
    ])


def slide_controllable(prs):
    slide = new_slide(prs, f"{controllable_pct:.0f}% of delay minutes are coded as late-aircraft or airline causes, "
                           "but not all of that is within airlines' control", 5)
    add_picture_fit(slide, CHARTS_DIR / "02_controllable_split.png", Inches(0.4), Inches(1.5), Inches(8.3), Inches(5.0))
    add_bullets(slide, Inches(8.9), Inches(1.7), Inches(4.1), Inches(5), [
        f"Coded as airline (crew, maintenance, ground handling): {airline_pct:.1f}%.",
        f"Coded as late aircraft (knock-on): {late_pct:.1f}%. The first delay in the chain can be weather, air "
        "traffic or the airline; the airline's schedule buffers decide how far it spreads.",
        f"Coded as air system, weather or security: {external_pct:.1f}%.",
        f"The weather code ({weather_pct:.1f}%) covers extreme weather only. Ordinary weather is mostly coded as air "
        "system, and some late-aircraft delay began with earlier weather, so weather's true impact is larger.",
    ])


def slide_chain(prs):
    slide = new_slide(prs, f"Delays snowball through the day: late-aircraft delay rises from "
                           f"{late_first['late_aircraft_min_per_flight']:.1f} to "
                           f"{late_peak['late_aircraft_min_per_flight']:.1f} minutes per flight by evening", 6)
    add_picture_fit(slide, CHARTS_DIR / "06_late_aircraft_buildup.png", Inches(0.4), Inches(1.5), Inches(8.3), Inches(5.0))
    add_bullets(slide, Inches(8.9), Inches(1.6), Inches(4.1), Inches(5.3), [
        f"The airline's own delay stays between {airline_min_lo:.1f} and {airline_min_hi:.1f} min per flight all "
        "day; the growth comes from late aircraft.",
        f"After a delayed flight, {prev_delayed:.0f}% of the same aircraft's next flights are delayed, vs "
        f"{prev_ontime:.0f}% after an on-time flight (chi-square p < 0.001, strong link). This strongly suggests "
        "propagation but is not proof: both flights share the same day's weather and congestion.",
        f"Delay rate rises from {leg1:.0f}% on an aircraft's 1st flight of the day to {leg6:.0f}% on its 6th+.",
        f"Morning departures: {morning:.0f}% delayed. Evening departures: {evening:.0f}%.",
    ], size=13)


def slide_hotspots(prs):
    slide = new_slide(prs, f"{short_name(a1['airline_name'])}, {short_name(a2['airline_name'])} and "
                           f"{short_name(a3['airline_name'])} have the most airline-coded delay minutes per flight; "
                           f"{ap1['airport_code']} and {ap2['airport_code']} are the worst large airports", 7)
    add_picture_fit(slide, CHARTS_DIR / "03_airline_ranking.png", Inches(0.3), Inches(1.45), Inches(6.4), Inches(4.0))
    add_picture_fit(slide, CHARTS_DIR / "04_airport_cause_mix.png", Inches(6.75), Inches(1.45), Inches(6.3), Inches(4.0))
    add_bullets(slide, Inches(0.5), Inches(5.55), Inches(6.2), Inches(1.4), [
        f"{short_name(a1['airline_name'])}: {a1['controllable_min_per_flight']:.1f} airline-coded min per flight vs "
        f"{fleet_avg_ctrl:.1f} industry average and {a_best['controllable_min_per_flight']:.1f} at the best airline.",
        f"Delay rate ranges from {best_rate['delay_rate_pct']:.0f}% ({short_name(best_rate['airline_name'])}) to "
        f"{worst_rate['delay_rate_pct']:.0f}% ({short_name(worst_rate['airline_name'])}).",
    ], size=12)
    add_bullets(slide, Inches(6.9), Inches(5.55), Inches(6.2), Inches(1.4), [
        f"{ap1['airport_code']} {ap1['delay_rate_pct']:.0f}% and {ap2['airport_code']} {ap2['delay_rate_pct']:.0f}% "
        f"delay rate vs {ap_best['airport_code']} {ap_best['delay_rate_pct']:.0f}%. "
        f"{lga_routes} of the 15 worst routes touch LGA.",
        f"Air-system heavy: {', '.join(f'{r.airport_code} {r.air_system_pct:.0f}%' for r in ap_nas.itertuples())}. "
        f"Weather heavy: {', '.join(f'{r.airport_code} {r.weather_pct:.0f}%' for r in ap_wx.itertuples())}.",
    ], size=11)


def slide_fishbone(prs):
    slide = new_slide(prs, "Root cause summary: most delay minutes are coded to the airline's schedule and ground "
                           "process, and they build up through the day", 8)
    spine_y = Inches(4.15)
    spine = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.7), spine_y, Inches(10.0), spine_y)
    spine.line.color.rgb = DARK
    spine.line.width = Pt(3)
    # The "head" of the fish: the problem
    add_box(slide, Inches(10.05), Inches(3.45), Inches(2.85), Inches(1.4), fill=BLUE)
    add_text(slide, Inches(10.15), Inches(3.55), Inches(2.65), Inches(1.2),
             [f"{kpi['delay_rate_pct']:.1f}% of flights", "arrive 15+ min late"], size=16, bold=True, color=WHITE)

    bones = [
        # (title, lines, top row?)
        ("Schedule", [f"Late aircraft = {late_pct:.0f}% of delay minutes",
                      f"Next flight delayed {prev_delayed:.0f}% of the time after a delay",
                      "Tight turnarounds, no recovery buffer"], True),
        ("People", [f"Part of airline delay ({airline_pct:.0f}% in total)",
                    "Crew availability, ground staff",
                    "(data does not split airline delay further)"], True),
        ("Process", [f"Airline delay steady at {airline_min_lo:.1f}-{airline_min_hi:.1f} min per flight",
                     "Boarding, fuelling, baggage, maintenance",
                     f"Highest per flight: {short_name(direct_top.iloc[0]['airline_name'])}, "
                     f"{short_name(direct_top.iloc[1]['airline_name'])}"], True),
        ("Air system", [f"{nas_pct:.0f}% of delay minutes",
                        "Air-traffic and airport congestion",
                        f"{ap_nas.iloc[0]['airport_code']}, {ap_nas.iloc[1]['airport_code']}, "
                        f"{ap_nas.iloc[2]['airport_code']}; New York routes"], False),
        ("Weather", [f"Weather code: {weather_pct:.0f}% (extreme only)",
                     "Ordinary weather mostly coded as air system",
                     f"{weather_cancel:.0f}% of cancellations",
                     f"Peaks in winter (February) and at {ap_wx.iloc[0]['airport_code']}"], False),
    ]
    top_slots = [Inches(0.8), Inches(3.9), Inches(7.0)]
    bottom_slots = [Inches(2.3), Inches(5.6)]
    t_i = b_i = 0
    for title, lines, is_top in bones:
        if is_top:
            left, box_top = top_slots[t_i], Inches(1.45)
            t_i += 1
            line_from, line_to = (left + Inches(1.4), box_top + Inches(2.0)), (left + Inches(2.1), spine_y)
        else:
            left, box_top = bottom_slots[b_i], Inches(4.75)
            b_i += 1
            line_from, line_to = (left + Inches(1.4), box_top), (left + Inches(2.1), spine_y)
        controllable = title in ("Schedule", "People", "Process")
        add_box(slide, left, box_top, Inches(2.9), Inches(2.0),
                fill=LIGHT_GRAY, line=ORANGE if controllable else RGBColor(0x9C, 0x9C, 0x9C))
        add_text(slide, left + Inches(0.12), box_top + Inches(0.08), Inches(2.7), Inches(0.4), title,
                 size=15, bold=True, color=ORANGE if controllable else GRAY)
        add_text(slide, left + Inches(0.12), box_top + Inches(0.5), Inches(2.7), Inches(1.5), lines, size=11)
        bone = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, line_from[0], line_from[1], line_to[0], line_to[1])
        bone.line.color.rgb = GRAY
        bone.line.width = Pt(1.5)
    add_text(slide, Inches(9.0), Inches(5.3), Inches(4.0), Inches(1.4),
             ["Orange border = airline-side cause codes", "Gray border = external cause codes",
              "Codes are not the same as control: some airline-side", "delay starts with weather or air traffic"],
             size=11, color=GRAY)


def slide_recommendations(prs):
    slide = new_slide(prs, f"Three actions, in priority order, target the {controllable_pct:.0f}% of delay minutes "
                           "coded as late-aircraft or airline causes", 9)
    recs = [
        ("1. Stop the chain: add turnaround buffer to afternoon and evening rotations",
         f"Late aircraft is the #1 cause ({late_pct:.0f}% of delay minutes). After a delayed flight, "
         f"{prev_delayed:.0f}% of the next flights are delayed vs {prev_ontime:.0f}% (strong evidence of propagation, "
         "though shared weather and congestion also play a part). Late-aircraft delay grows "
         f"from {late_first['late_aircraft_min_per_flight']:.1f} to {late_peak['late_aircraft_min_per_flight']:.1f} "
         "min per flight by evening. Add slack to the legs after midday, keep spare aircraft/crew at hubs, and "
         f"review aircraft flying 6+ legs a day ({leg6:.0f}% delayed)."),
        ("2. Fix the airline's own ground process, starting with the worst carriers",
         f"Direct airline delay is {airline_pct:.0f}% of delay minutes and is present from the first flight "
         f"({airline_min_lo:.1f}-{airline_min_hi:.1f} min per flight all day). {short_name(a1['airline_name'])} "
         f"({a1['controllable_min_per_flight']:.1f} min), {short_name(a2['airline_name'])} "
         f"({a2['controllable_min_per_flight']:.1f}) and {short_name(a3['airline_name'])} "
         f"({a3['controllable_min_per_flight']:.1f}) have the most airline-coded minutes per flight vs "
         f"{fleet_avg_ctrl:.1f} on average. Benchmark turnaround steps against the best performers."),
        ("3. Plan hub by hub for external delays instead of accepting them",
         f"Air system is {nas_pct:.0f}% of delay minutes; at {ap_nas.iloc[0]['airport_code']} it is "
         f"{ap_nas.iloc[0]['air_system_pct']:.0f}% of the airport's delay. {lga_routes} of the 15 worst routes "
         f"touch LGA. Weather causes {weather_cancel:.0f}% of cancellations ({feb_weather_share:.0f}% in February). "
         "Use realistic block times at congested hubs and prepare winter plans (de-icing, early "
         f"rebooking) at {ap_wx.iloc[0]['airport_code']} and other weather-heavy airports."),
    ]
    top = Inches(1.55)
    for i, (head, body) in enumerate(recs):
        y = top + i * Inches(1.78)
        add_box(slide, Inches(0.6), y, Inches(12.1), Inches(1.6))
        add_box(slide, Inches(0.6), y, Inches(0.1), Inches(1.6), fill=BLUE if i < 2 else GRAY)
        add_text(slide, Inches(0.9), y + Inches(0.08), Inches(11.7), Inches(0.5), head, size=16, bold=True)
        add_text(slide, Inches(0.9), y + Inches(0.55), Inches(11.7), Inches(1.05), body, size=12)


def slide_limitations(prs):
    slide = new_slide(prs, "These findings describe 2015 only and rely on causes as reported by airlines", 10)
    add_bullets(slide, Inches(0.6), Inches(1.6), Inches(12), Inches(5.2), [
        "One year of data (2015). Patterns may have changed since then (fleet, schedules, mergers such as "
        "US Airways into American).",
        "Delay causes are self-reported by airlines to the US DOT. Classification between 'airline' and "
        "'air system' can be inconsistent.",
        "Cause minutes exist only for flights arriving 15+ minutes late, so smaller delays are not split by cause.",
        "'Airline delay' is one bucket: the data cannot separate crew, maintenance, boarding or baggage problems.",
        f"Cause codes are not controllability: the {controllable_pct:.0f}% coded as late-aircraft or airline causes "
        "includes knock-on delay that may have started with weather or air traffic.",
        f"The weather code covers extreme weather only; ordinary weather is mostly coded as air system, so weather's "
        f"true impact is larger than {weather_pct:.1f}%.",
        f"October 2015 airport codes are numeric ({october_numeric:,} flights); October is excluded from airport "
        "and route analysis only.",
        "No cost, passenger or revenue data, so actions are ranked by delay minutes, not by money saved.",
        f"The next-flight effect ({prev_delayed:.0f}% vs {prev_ontime:.0f}%) strongly suggests delay propagation but "
        "is not proof: consecutive flights share the same day's weather and airport congestion.",
    ], size=13)


def main():
    DECK_DIR.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width, prs.slide_height = SLIDE_W, SLIDE_H

    slide_title(prs)
    slide_problem(prs)
    slide_approach(prs)
    slide_pareto(prs)
    slide_controllable(prs)
    slide_chain(prs)
    slide_hotspots(prs)
    slide_fishbone(prs)
    slide_recommendations(prs)
    slide_limitations(prs)

    out = DECK_DIR / "Flight_Delay_RCA.pptx"
    prs.save(out)
    print(f"  saved {out.relative_to(DECK_DIR.parent.parent)} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
