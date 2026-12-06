"""Generate the technical report from the frozen extract."""
import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from analysis import summarize

ROOT = Path(__file__).resolve().parent
TITLE = ("Cross-Jurisdictional Applicability of Integrated Geospatial Early-Warning "
         "Methodologies for Environmental Health and Public Health Preparedness")
INK = colors.HexColor("#14283b")
TEAL = colors.HexColor("#007d76")
MUTED = colors.HexColor("#516576")
PALE = colors.HexColor("#eaf3f4")
NOAA = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/"
SVI = "https://www.atsdr.cdc.gov/place-health/php/svi/svi-data-documentation-download.html"

styles = getSampleStyleSheet()
styles.add(ParagraphStyle("Hero", fontName="Helvetica-Bold", fontSize=25, leading=29,
                          textColor=INK, spaceAfter=12))
styles.add(ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=16, leading=19,
                          textColor=INK, spaceBefore=13, spaceAfter=7))
styles.add(ParagraphStyle("Copy", fontSize=10.5, leading=15, textColor=INK, spaceAfter=8))
styles.add(ParagraphStyle("Note", fontSize=9, leading=12, textColor=MUTED, spaceAfter=8))
styles.add(ParagraphStyle("Eyebrow", fontName="Helvetica-Bold", fontSize=9, leading=13,
                          textColor=TEAL, spaceAfter=12))


def p(value, style="Copy"):
    return Paragraph(value, styles[style])


def table(rows, widths):
    result = Table(rows, colWidths=widths)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return result


def decode_arcs():
    topo = json.loads((ROOT / "data" / "usa_110m.json").read_text())
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    decoded = []
    for arc in topo["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x += dx
            y += dy
            points.append((x * sx + tx, y * sy + ty))
        decoded.append(points)
    return decoded


class StationMap(Flowable):
    def __init__(self, summary, field, color):
        super().__init__()
        self.width, self.height = 504, 128
        self.summary = summary
        self.field = field
        self.color = color

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(colors.HexColor("#f4f8fa"))
        canvas.roundRect(0, 0, self.width, self.height, 8, fill=1, stroke=0)

        def project(lon, lat):
            return (lon + 126) * 8.05 + 14, (lat - 23) * 4.25 + 8

        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(0, 0, self.width, self.height)
        canvas.clipPath(clip, stroke=0)
        canvas.setStrokeColor(colors.HexColor("#c9d8e0"))
        canvas.setLineWidth(0.45)
        for points in decode_arcs():
            path = canvas.beginPath()
            path.moveTo(*project(*points[0]))
            for point in points[1:]:
                path.lineTo(*project(*point))
            canvas.drawPath(path)
        canvas.restoreState()
        canvas.setFont("Helvetica-Bold", 8)
        for row in self.summary.itertuples():
            x, y = project(row.lon, row.lat)
            value = getattr(row, self.field)
            rank = value / 100 if self.field == "hot_pct" else value
            canvas.setFillColor(colors.linearlyInterpolatedColor(colors.white, self.color, 0, 1,
                                                                .26 + .74 * rank))
            canvas.setStrokeColor(self.color)
            canvas.circle(x, y, 6, fill=1, stroke=1)
            label = f"{value:.1f}%" if self.field == "hot_pct" else f"{100 * value:.1f}"
            canvas.setFillColor(INK)
            canvas.drawString(x + 9, y + 4, f"{row.city}  {label}")


def frame(canvas, doc):
    canvas.setStrokeColor(TEAL)
    canvas.setLineWidth(1.5)
    canvas.line(54, 794, 558, 794)
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(MUTED)
    canvas.drawString(54, 33, "FOUR-CITY HEAT INTEGRATION STUDY")
    canvas.drawRightString(558, 33, f"{doc.page}")


data = pd.read_csv(ROOT / "data" / "heat.csv", dtype={"fips": str})
base = summarize(data, 35)
sensitivity = {cut: summarize(data, cut).set_index("city") for cut in (32, 38, 40)}
crosswalk = data.drop_duplicates("city")
baseline_rows = [["Study area", "County", "FIPS", "NOAA station", "Context"]]
contexts = ["Heat / flooding / industry", "Arid urban heat", "Heat / coastal flooding", "Heat / wildfire smoke"]
for entry, context in zip(crosswalk.itertuples(), contexts):
    baseline_rows.append([entry.city, entry.county, entry.fips, entry.station, context])

result_rows = [["Study area", "Valid/days", ">=32 C", ">=35 C (%)", ">=38 C", ">=40 C", "Peak C", "SVI"]]
for row in base.itertuples():
    result_rows.append([row.city, f"{row.observed_days}/{row.calendar_days}",
                        str(sensitivity[32].loc[row.city, "hot_days"]),
                        f"{row.hot_days} ({row.hot_pct:.1f}%)",
                        str(sensitivity[38].loc[row.city, "hot_days"]),
                        str(sensitivity[40].loc[row.city, "hot_days"]),
                        f"{row.max_c:.1f}", f"{row.svi_2022:.4f}"])

story = [
    p("TECHNICAL REPORT  /  RETROSPECTIVE FEASIBILITY STUDY", "Eyebrow"),
    p(TITLE, "Hero"),
    p("Houston, Phoenix, Miami and Sacramento  |  May 1 - September 30, 2023", "Note"),
    p("One configuration-driven workflow processed 612 valid daily temperature observations and linked "
      "all observations to county social vulnerability records across the four proposed study areas. "
      "The result demonstrates data and software portability for a common heat screen. Predictive "
      "performance and warning lead time remain untested."),
    p("Study design", "Section"),
    p("This retrospective demonstration uses one warm season and one airport station per site. "
      "The 35 C daily maximum threshold is a fixed analytical cutoff for comparison. "
      "The sites are proposed research locations and imply no research partnerships."),
    table(baseline_rows, [77, 105, 44, 95, 183]),
    p("System architecture", "Section"),
    p("<b>Agency files feed standardized records, a county join, and shared metrics for maps and exports.</b> "
      "A shared Python pipeline ingests NOAA GHCN-Daily station files and the national "
      "2022 CDC/ATSDR SVI county table. A four-site configuration defines station IDs, coordinates, "
      "and county FIPS keys. The frozen CSV drives both the Streamlit dashboard and report."),
    p("Data harmonization", "Section"),
    p("Parse daily TMAX as integer tenths of a degree Celsius. Exclude the -9999 sentinel and "
      "any record with a populated NOAA quality flag. Align on the NOAA observation date "
      "to a complete 153-day calendar, retaining blanks for unavailable readings. Divide by 10 "
      "for display and calculate threshold frequency over valid observations."),
    p("Preserve five-character county FIPS keys and join the selected host county to the national "
      "overall SVI rank (RPL_THEMES). The county value is static across all dates. The map uses "
      "station coordinates, while the vulnerability value represents the county."),
    PageBreak(),
    p("RESULTS  /  STATION-COUNTY COMPARISON", "Eyebrow"),
    p("Geographic differences", "Hero"),
    p("Observed days reaching each daily maximum temperature cutoff", "Section"),
    table(result_rows, [84, 60, 55, 82, 55, 55, 55, 58]),
    Spacer(1, 8),
    p("The primary cutoff is 35 C. SVI is a national percentile rank on a 0–1 scale.", "Note"),
    p("Phoenix led at every cutoff shown. Houston recorded the second-highest count at 35 C. "
      "Miami and Sacramento switch order between 32 and 35 C, showing sensitivity to the cutoff. "
      "Harris and Miami-Dade had the two highest SVI ranks among the selected counties."),
    p("Share of valid days reaching 35 C", "Section"),
    StationMap(base, "hot_pct", colors.HexColor("#bd4a21")),
    p("National county SVI percentile (0–100)", "Section"),
    StationMap(base, "svi_2022", TEAL),
    p("Both maps locate the observation stations. Values in the lower map apply to host counties.", "Note"),
    PageBreak(),
    p("INTERPRETATION  /  REPRODUCIBILITY", "Eyebrow"),
    p("From integration to validation", "Hero"),
    p("Verification results", "Section"),
    p("The extract contains one unique record per station and date, 153 valid observations at "
      "each station, and four matched county FIPS keys. Each site executes the same quality filtering, "
      "join, threshold calculation, and plotting logic. Sensitivity counts at 32, 35, 38 and 40 C "
      "can be reproduced from the released extract."),
    p("Limits of the evidence", "Section"),
    p("Station temperatures capture local weather at airports. Full metro boundaries, urban "
      "heat islands, humidity, nighttime heat, and individual exposures are outside the measurement "
      "design. The SVI summarizes county conditions and cannot resolve neighborhood gradients. "
      "The single season cannot establish climatological rankings or transportability over time. "
      "Flooding, smoke, industrial exposures and mobility were outside the initial heat analysis."),
    p("Operational extension and outcome validation", "Section"),
    p("Add archived forecast issue times and NWS warning histories to assess forecast lead time "
      "and alert workload. Incorporate overnight temperatures, humidity, multiple stations or "
      "gridded exposure, and finer vulnerability layers using consistent boundaries. Consider CDC "
      "PLACES for baseline health context and AirNow for smoke analyses. Use mobility data only "
      "where authorized. Obtain aggregate daily heat-related emergency visits or hospitalizations "
      "under the applicable data agreements and align definitions, lag windows and reporting "
      "geographies across sites."),
    p("Predefine outcomes and alert windows. Use temporal holdouts and leave-one-jurisdiction-out "
      "evaluation. Compare with locally calibrated and simple seasonal baselines. Report sensitivity, "
      "precision, calibration, false alerts, lead time and uncertainty by jurisdiction. The current "
      "study includes no forecast-outcome pairs and reports no predictive validation."),
    p("Reproducible materials", "Section"),
    p("Run <b>python build_data.py --raw raw --fetch</b> to reconstruct the extract, "
      "<b>python verify.py</b> to verify results, and <b>python -m streamlit run app.py</b> "
      "to launch the dashboard. Use the bundled extract for the exact report inputs."),
    p(f'<link href="{NOAA}" color="#007d76">NOAA GHCN-Daily files and documentation</link><br/>'
      f'<link href="{SVI}" color="#007d76">CDC/ATSDR Social Vulnerability Index 2022</link><br/>'
      '<link href="https://cdn.plot.ly/usa_110m.json" color="#007d76">Plotly USA 110m basemap</link>', "Note"),
]

SimpleDocTemplate(str(ROOT / "technical-report.pdf"), title=TITLE,
                  leftMargin=48, rightMargin=48, topMargin=59, bottomMargin=49).build(
    story, onFirstPage=frame, onLaterPages=frame
)


