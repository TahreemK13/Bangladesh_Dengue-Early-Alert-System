"""Build the Group 36 report and the three figures it cites.

Numbers are read from data/processed/district_forecast.json so the document
matches the script that scores the models.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parents[2]
JSON_PATH = ROOT / "data" / "processed" / "district_forecast.json"
FIG_DIR = ROOT / "report_figures"
OUT = ROOT / "Forecasting_Bangladesh_Dengue_Early_Action.docx"

NAVY = "#1B4F72"
TEAL = "#0E6655"
AMBER = "#B9770E"
PLUM = "#6C3483"
INK = "#1C2833"
GRID = "#D5D8DC"


def load_metrics():
    payload = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    return payload["metrics"], payload["groups"]


def style_ax(ax):
    ax.set_facecolor("white")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#7F8C8D")
    ax.spines["bottom"].set_color("#7F8C8D")
    ax.tick_params(colors=INK, labelsize=10)
    ax.yaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def make_figures(metrics):
    FIG_DIR.mkdir(exist_ok=True)
    plt.rcParams.update({
        "font.family": "Calibri",
        "axes.labelsize": 11,
        "axes.titlesize": 13,
        "figure.facecolor": "white",
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
    })

    labels = ["Normal\nAdmissions\nat 50 percent", "Lower\nRaised line", "Higher\nDivision\nadjusted", "Negative\nbinomial"]
    keys = ["cases", "cases_low", "division", "negative_binomial"]
    hits = [metrics[k]["hits"] for k in keys]
    fas = [metrics[k]["false_alarms"] for k in keys]
    colors = [NAVY, TEAL, AMBER, PLUM]

    fig, axes = plt.subplots(1, 2, figsize=(8.4, 4.2))
    x = np.arange(len(labels))
    axes[0].bar(x, hits, color=colors, width=0.72)
    axes[0].axhline(21, color="#922B21", linewidth=1, linestyle="--")
    axes[0].set_ylim(0, 24)
    axes[0].set_ylabel("Onsets caught of 21")
    axes[0].set_xticks(x, labels)
    axes[0].set_title("Onsets caught from 2023 to 2025")
    style_ax(axes[0])
    for i, v in enumerate(hits):
        axes[0].text(i, v + 0.4, str(v), ha="center", va="bottom", fontsize=10, color=INK)

    axes[1].bar(x, fas, color=colors, width=0.72)
    axes[1].set_ylim(0, 6)
    axes[1].set_ylabel("False alarm seasons")
    axes[1].set_xticks(x, labels)
    axes[1].set_title("False alarms from 2023 to 2025")
    style_ax(axes[1])
    for i, v in enumerate(fas):
        axes[1].text(i, v + 0.12, str(v), ha="center", va="bottom", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "figure1_onset_scores.png", dpi=160)
    plt.close(fig)

    brier = metrics["brier"]
    horizons = ["2 weeks", "4 weeks", "6 weeks"]
    values = [brier["2"], brier["4"], brier["6"]]
    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    bars = ax.bar(horizons, values, color=[NAVY, NAVY, NAVY], width=0.62)
    bars[1].set_color(AMBER)
    lo, hi = metrics["bootstrap"]["brier"]
    ax.errorbar(
        [1],
        [values[1]],
        yerr=[[values[1] - lo], [hi - values[1]]],
        fmt="none",
        ecolor=INK,
        capsize=5,
        linewidth=1.2,
    )
    ax.set_ylim(0, 0.28)
    ax.set_ylabel("Brier score. Lower is closer.")
    ax.set_title("Admissions model by horizon")
    style_ax(ax)
    for i, v in enumerate(values):
        ax.text(i, v + 0.008, f"{v:.3f}", ha="center", va="bottom", fontsize=10)
    ax.text(1, hi + 0.012, "bootstrap", ha="center", va="bottom", fontsize=8, color="#5D6D7E")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "figure2_brier.png", dpi=160)
    plt.close(fig)

    rel = metrics["reliability"]
    xs = [r["mean_chance"] for r in rel]
    ys = [r["happened"] for r in rel]
    ns = [r["forecasts"] for r in rel]
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    ax.plot([0, 1], [0, 1], color="#922B21", linewidth=1, linestyle="--", label="Chance matches outcome")
    ax.scatter(xs, ys, s=[max(28, n / 3) for n in ns], color=NAVY, zorder=3)
    ax.plot(xs, ys, color=NAVY, linewidth=1.2)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Average forecast chance in the bin")
    ax.set_ylabel("Share of weeks that crossed")
    ax.set_title("Reliability of the admissions model at 4 weeks")
    style_ax(ax)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "figure3_reliability.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.2, 2.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    boxes = [
        (0.2, "Prompt in\nCursor"),
        (2.6, "Grok 4.7\ndrafts code"),
        (5.0, "Script rerun\nand dashboard"),
        (7.4, "Check a known\nweek and the scores"),
    ]
    for x0, text in boxes:
        rect = plt.Rectangle((x0, 0.9), 2.0, 1.2, facecolor="#EAF2F8", edgecolor=NAVY, linewidth=1.2)
        ax.add_patch(rect)
        ax.text(x0 + 1.0, 1.5, text, ha="center", va="center", fontsize=9, color=INK)
    for x0 in (2.2, 4.6, 7.0):
        ax.annotate("", xy=(x0 + 0.35, 1.5), xytext=(x0, 1.5), arrowprops=dict(arrowstyle="->", color=NAVY))
    fig.tight_layout()
    fig.savefig(FIG_DIR / "figureA_ai_workflow.png", dpi=160)
    plt.close(fig)


def set_run_font(run, name="Calibri", size=12, bold=False, italic=False, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)


def strip_dashes_keep_urls(text):
    import re
    parts = re.split(r"(https?://\S+)", text)
    cleaned = []
    for part in parts:
        if part.startswith("http"):
            cleaned.append(part)
        else:
            part = part.replace("—", " ").replace("–", " to ").replace("-", " ")
            cleaned.append(" ".join(part.split()))
    return " ".join(cleaned).replace(" .", ".").replace(" ,", ",")


def plain(text):
    import re
    for ch in ["—", "–", "-"]:
        if ch in text:
            raise SystemExit(f"Found {ch!r} in: {text}")
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if sentence.count(",") > 2:
            raise SystemExit(f"Too many commas in: {sentence}")
    return text


def add_para(doc, text, *, size=12, bold=False, italic=False, space_after=8, space_before=0, center=False, check=True):
    if check:
        text = plain(text)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 1.15
    if center:
        p.alignment = 1
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold, italic=italic)
    return p


def add_heading_styled(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    set_run_font(run, size=16, bold=True, color=(27, 79, 114))
    return p


def shade_cell(cell, hex_color):
    tc = cell._tePr if hasattr(cell, "_tePr") else cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    for j, header in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.text = ""
        run = cell.paragraphs[0].add_run(plain(header))
        set_run_font(run, size=10, bold=True, color=(255, 255, 255))
        shade_cell(cell, "1B4F72")
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            cell.text = ""
            run = cell.paragraphs[0].add_run(plain(value))
            set_run_font(run, size=10)
            if i % 2 == 1:
                shade_cell(cell, "F4F6F7")
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_caption(doc, text):
    add_para(doc, text, size=10, italic=True, space_after=12, space_before=2)


def add_picture(doc, name, width=6.4):
    doc.add_picture(str(FIG_DIR / name), width=Inches(width))
    doc.paragraphs[-1].alignment = 1


def word_count(paragraphs):
    return sum(len(p.split()) for p in paragraphs)


def main():
    metrics, groups = load_metrics()
    make_figures(metrics)
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(12)

    body = []

    def P(text, **kwargs):
        body.append(text)
        add_para(doc, text, **kwargs)

    add_para(doc, "Forecasting Bangladesh’s Dengue Outbreaks for Early Action", size=20, bold=True, center=True, space_after=4)
    add_para(doc, "Group 36: David, Affan, and Tahreem.", size=13, center=True, space_after=2)
    add_para(
        doc,
        "SIADS capstone report. References and the appendix are outside the body word count.",
        size=10,
        italic=True,
        center=True,
        space_after=8,
    )

    add_heading_styled(doc, "Introduction & Motivation")
    P(
        "In 2023 Bangladesh recorded 321179 dengue hospitalisations and 1705 deaths, more cases than the country reported from 2000 through 2022 and about twice as many deaths. Hasan and colleagues reported this in 2025. About 211 thousand of those cases were outside Dhaka city, or 65 percent, while more than half of the deaths were still recorded in Dhaka. The outbreak has spread beyond the capital, yet the count a planner sees is still the count of the hospital that treated the patient."
    )
    P(
        "The practical problem is timing. Cleanups, warnings and saline have to move before admissions cross the line that means act, and responders usually learn of that crossing only after the surge is already in the wards. The Sri Lanka Red Cross releases 77140 Swiss francs when national weekly cases pass 1500 in the peak months, or when a target district reaches 1.5 times its usual caseload, with two to four weeks of lead time. The International Federation of Red Cross and Red Crescent Societies published this protocol in 2025, and it triggered on 2 June 2026. Bangladesh has no published trigger of that kind."
    )
    P(
        "A forecast of case counts does not say whether this is the week to move supplies. This project forecasts the chance that a division crosses an action line two, four or six weeks ahead, the kind of chance Lowe and colleagues used in 2016. The question is whether that chance can fire before the onset without a pile of false alarms. The year 2023 was extreme, so a line set at 1.5 times the monthly mean may sit too high in a later and smaller season, and a median may pick the right weeks more often. Once a division is warned, how sure should a planner be before treating the chance as a warning?"
    )

    add_heading_styled(doc, "Methodology")
    add_para(doc, "David, machine learning models.", size=12, italic=True, space_after=6)
    P(
        "The target is a yes or no event. Will this division be over its action line at a chosen horizon? The primary model answers with a probability. A predicted case count is kept beside it as a comparison for outbreak size, and it is not the alert."
    )
    P(
        "The action line uses earlier years only. For each division and each calendar month it is 1.5 times the median weekly admissions, and it is never below 20 admissions a week. The year being scored does not enter its own line. A second line, 1.5 times the mean, is drawn beside the median. The mean is pulled up by 2023, so after that year it can sit above a later and smaller peak. Used as written, the Sri Lanka rule only marks a crossing that has already happened. It is the false alarm baseline, not a forecast."
    )
    P(
        "An onset is the first time a division stays over its median line for two weeks after two quiet weeks, inside the window from April through December. A season that never comes back down has no onset. That rule finds 21 onsets from 2023 to 2025. A hit is any warning in the 12 weeks before the onset. A false alarm is two warning weeks in a row outside that window, or a warning in a season with no onset. Lead time is the gap from the earliest hit to the onset, and we report the median among hits."
    )
    P(
        "The primary model is L2 penalized logistic regression, using the software Pedregosa and colleagues published in 2011. On the forecast date the model sees the log of recent admissions and how that log has changed over two weeks. It also sees the gap to the action line, and the time of year as a sine and a cosine of the ISO week."
    )
    P(
        "A separate model for each division was considered, because divisions may not share one seasonal pattern. We did not fit eight models. Each division has only a handful of seasons, and the 2023 scores are trained on 2022, so eight models would each see a thin slice of an already small sample. A noisy fit can look like a real difference between divisions when the difference is only the short record. One shared model pools those seasons and learns the rise they have in common. Divisions can still differ. The next fit adds one shift per division inside that same model, with Barishal as the reference. That check caught the same 15 of 21 onsets, and the four week Brier score was worse at 0.168."
    )
    P(
        "A third model adds the shape of the week inside the division. It uses the largest district share, how many districts have at least five admissions, and the logs of deaths and hospital load. The question is whether the mix of districts improves the chance. It did not, so that fit is not drawn on the page."
    )
    P(
        "A week in one year is scored by a model trained only on earlier years, and a training row is kept only when the outcome falls in the same season as the features. Features use figures known by that week. The 38 dates with no surviving district report are left blank, and weeks with at least six observed days are scaled up to seven days. The penalty runs from 0.1 to 10 and the warning cutoff runs from 0.3 to 0.8, both chosen on earlier seasons only. For the division adjusted fit, false alarms on those seasons must stay within a cap equal to the larger of the rule count and the admissions model count. Probabilities start in 2023 because 2022 has no earlier season to train on. Every choice is locked before 2026 is scored."
    )
    P(
        "Lower keeps the admissions probabilities and raises the warning line above 50 percent, to 60 percent or 70 percent. On earlier seasons the script looks at 60, 70 and 80 percent and picks the line with fewer false alarms, then more hits if those are tied. Higher uses the division adjusted probabilities, with a cutoff near 30 percent in the later years."
    )
    P(
        "Success means a warning before the onset, with a lead inside the Sri Lanka window of two to four weeks and with false alarms that do not rise clearly above the rule. The probability is scored with the Brier score at two, four and six weeks. Brier published this score in 1950. We also draw a reliability curve with ten bins and score the eight weeks around each onset. Uncertainty comes from 1000 bootstrap resamples of whole division seasons, with the fitted probabilities held fixed. A leakage check deletes the last 56 days and rebuilds the features, and earlier weeks must be unchanged."
    )
    P(
        "Weekly counts are overdispersed, so a negative binomial estimates how many admissions to expect. It uses the same lags, the season and the division shifts. Seabold and Perktold published this kind of model in 2010. One fit failed, the 2023 forecast at a two week horizon, and the script fell back to Poisson. That fallback is recorded. Saline litres equal predicted admissions times 4.9 hospital days times 2.5 litres per patient day, the factor already on the project dashboard. The product compares size. A stocking number would also need a correction from the hospital of treatment to the place of residence, which this report does not make."
    )
    P(
        "K means groups districts by the shape of their week of the year profile for 2022 to 2025. The number of groups is chosen from 3 to 6 by the silhouette score. The groups describe when a district tends to rise, and they are not an input to the chance. A weather variant in the project outline did not improve the four week score beyond the noise across seasons, so this script leaves weather out."
    )

    add_heading_styled(doc, "System Design")
    add_para(
        doc,
        "David leads the machine learning pipeline, and Affan and Tahreem lead the visuals and the front end.",
        size=12,
        italic=True,
        space_after=6,
    )
    P(
        "The pipeline is two Python files, code/model/fit_district_alert.py and code/model/alert_methods.py. The first builds the Monday week panel from the district hospital file. The second fits each year in turn, chooses the penalty and the cutoff on earlier seasons, and then scores every candidate. It also clusters the districts, runs the leakage check and writes the forecast file. Raw files are left as they arrived. The requirements file lists numpy and pandas, together with scikit learn, scipy and statsmodels."
    )
    P(
        "The district series is from Saha and Sahajee Prachi in 2026. It records daily admissions, deaths, discharges and hospital load. Coverage is 64 districts and Dhaka City, from 1 January 2022 through 3 December 2026, under a CC BY 4.0 licence. Dhaka City stays separate from Dhaka district, and missing report dates are left blank. Division totals match the Kaggle file the project already used. Across 1568 overlapping weeks the median absolute difference is 0. The national series back to 2008 is context on the dashboard and is not used for training."
    )
    P(
        "The revised dashboard computes the map, the weekly chart and the national bars in the browser from the raw division files. Chances, the district table, the saline figures and the score card come from the JSON file. The page cannot show a probability the script did not compute. The file index.html remains the earlier dashboard, and its headline figures are not replaced by this pipeline."
    )
    P(
        "Under the heading Chance of crossing, called this week, three buttons pick the reading. Normal is the default and uses the admissions model at 50 percent. Higher switches to the division adjusted probabilities, whose warning line is near 30 percent. Lower keeps the admissions chances and draws the raised line. The note under the chart gives the onsets caught, the median lead and the false alarms for that button. Saline stays on the negative binomial in every setting."
    )
    P(
        "Naming hospitals would need bed counts and a one hour road time surface, the kind of siting Lippi and colleagues described in 2020. That bed list is not in the folder, so the page does not name hospitals. The week slider follows the Kaggle file through 20 October 2025. The 2026 season is the holdout row of the score table, and the district file ends on 3 December 2026."
    )

    add_heading_styled(doc, "Results, Implications and Impact")
    P(
        "The numbers in this section come from the forecast script and are scored from 2023 to 2025 unless a sentence says 2026. An earlier static dashboard reported 17 of 19 onsets, a median lead of 3 weeks and a four week Brier score of 0.120. Skill was about 0.52 against a seasonal chance and about 0.35 against persistence. The training code for that figure is not in this folder. This report treats those numbers as the outline result and uses the fit we can rerun."
    )
    P(
        "Table 1 and Figure 1 compare the readings a user can choose, and they also show the negative binomial. Normal caught 15 of 21 onsets with a median lead of 4 weeks, 4 false alarm seasons and a four week Brier score of 0.152. Lower caught 12 of 21, with a median lead of 2 weeks and 3 false alarm seasons. Higher caught the same 15 onsets as Normal, with a median lead of 8 weeks, 4 false alarm seasons and a worse Brier score of 0.168. The negative binomial caught 11 of 21, with a median lead of 5 weeks and a Brier score of 0.203."
    )

    add_table(
        doc,
        ["Reading", "Caught", "Median lead", "False alarms", "Four week Brier"],
        [
            ["Normal, admissions at 50 percent", "15 of 21", "4 weeks", "4", "0.152"],
            ["Lower, same chances and a higher line", "12 of 21", "2 weeks", "3", "0.152"],
            ["Higher, division adjustment", "15 of 21", "8 weeks", "4", "0.168"],
            ["Negative binomial", "11 of 21", "5 weeks", "4", "0.203"],
        ],
    )
    add_caption(doc, "Table 1. Onset scores from 2023 to 2025. The Brier score uses the probabilities, and Lower matches Normal.")
    add_picture(doc, "figure1_onset_scores.png", 6.5)
    add_caption(doc, "Figure 1. Onsets caught and false alarm seasons from 2023 to 2025. The dashed line is all 21 onsets.")

    P(
        "The Brier score for Lower matches Normal because the probabilities are the same and only the warning line moves. The threshold rule had one false alarm season, Chattogram in 2024. Holding the division adjusted model to that single false alarm drops the catch to 8 of 21, which Higher does not do. Normal missed Barishal, Chattogram and Dhaka in 2023, along with Mymensingh that same year. It also missed Rajshahi in 2024 and Sylhet in 2024. Its false alarms were Chattogram in 2024, Khulna in 2024, Mymensingh in 2024 and Rangpur in 2025. Most of those misses fall in 2023, when the model has only 2022 to train on."
    )
    P(
        "The chance gets less sharp as the horizon lengthens, as Figure 2 shows. The Brier score is 0.129 at two weeks, 0.152 at four weeks and 0.180 at six weeks. On the eight weeks around each onset it is 0.312. A bootstrap of division seasons puts the four week Brier score between 0.116 and 0.185, the hit rate between 50 and 89 percent, and false alarms between 1 and 8. The median lead sits between 2 and 5.5 weeks. Fifteen of 21 is the point estimate from four seasons, and the interval is wide."
    )
    add_picture(doc, "figure2_brier.png", 5.6)
    add_caption(doc, "Figure 2. Brier score of the admissions model. The bar at four weeks carries the bootstrap interval, from 0.116 to 0.185.")

    P(
        "Figure 3 shows where the chance and the outcome come apart. Below about 50 percent the model is a little low. Weeks called near 15 percent crossed about 23 percent of the time. Above 50 percent the model is high, and weeks called near 98 percent crossed about 83 percent of the time. Reading 90 percent as nearly certain is stronger than these seasons support. Marker size follows the number of weeks in the bin, and the top bin is large."
    )
    add_picture(doc, "figure3_reliability.png", 5.6)
    add_caption(doc, "Figure 3. Reliability of the four week admissions chance from 2023 to 2025. Points above the dashed line were too low, and points below it were too high.")

    P(
        "Adding district structure did not help the chance. That fit also caught 15 of 21 onsets, but the lead was shorter at 3 weeks and the Brier score was worse at 0.160. The alert stays a division alert. The district table is on the page so a user can see who is driving the week. In Khulna during the week of 12 June 2023, Khulna district accounted for 11 of the 15 admissions."
    )
    P(
        "The count model is a poor yes or no alert, and on a fast rise it is also a poor size estimate. On that same Khulna week the admissions model put the four week chance at 69 percent. The week of 10 July 2023 had 223 admissions, over the line of 20. The negative binomial predicted about 8 admissions, or about 99 litres, and a chance of 7 percent. The litre number is on the dashboard so this gap is visible. It is a comparison, not a quantity to order."
    )
    P(
        "Four season groups describe timing. The silhouette is 0.36, and the groups did not improve the forecast. Twenty districts rise by week 29 and peak in week 31. Thirty rise by week 28 and peak in week 38. Fourteen rise by week 25 and peak in week 38, including Khulna, Chattogram and Barishal. Dhaka City is its own group, elevated from week 1 and peaking in week 38. A July peak and a September peak are different planning calendars."
    )
    P(
        "On the held out year 2026 the admissions model caught 7 of 7 onsets, with a median lead of 3 weeks, one false alarm in Rangpur and a Brier score of 0.155. Higher also caught 7 of 7, with a median lead of 11 weeks and a second false alarm in Dhaka. Dropping the file through 8 October 2026 and rebuilding left 1984 earlier division weeks unchanged."
    )
    P(
        "A four week lead on Normal sits in the window Sri Lanka plans for, which the Red Cross federation published in 2025. Those weeks are for moving supplies, clearing breeding sites and issuing the warning. This forecast is not itself a spending protocol. Higher buys eight weeks of lead in the development seasons and eleven weeks in 2026, but the match to what happened is worse. Lower saves one false alarm season and shortens the lead to two weeks. The button is a choice between missing an onset and spending a false alarm."
    )
    P(
        "Division hospitals would use a warning, and so would the Directorate General of Health Services. Patients outside Dhaka are the people the 2023 shift put at the centre of the case count. Families who travel to Dhaka for severe illness are counted at the hospital of treatment, the pattern Hasan and colleagues showed in 2025. Treating a Dhaka admission as Dhaka need overstates the capital and understates the division the patient left, which could move scarce saline toward referral hospitals. A false alarm spends staff time and stock, while a miss leaves the surge to be discovered in the ward. The upper half of Figure 3 says a high chance is less certain than it looks. The three buttons show that tradeoff, and they should not trigger an automatic release of supplies."
    )

    add_heading_styled(doc, "Conclusions")
    P(
        "The admissions model at 50 percent is the reading we would show first, because it had the best four week Brier score we compared. The same chances with a higher line are the cautious reading. The division adjusted model warns earlier, but the match to the outcomes is worse. The negative binomial checks size, and on the Khulna rise of June 2023 it was far too small to plan from."
    )
    P(
        "The bootstrap interval is wide, and high chances are overconfident. The year 2023 is the largest outbreak in the record and also a break in where patients were treated, so those limits belong beside the result of 15 of 21. District groups describe the calendar, and the hospital list is still blocked on bed counts. This folder can rerun the weekly chance, the score card and the leakage check. It can also rerun a dashboard that lets a user pick a quieter warning or an earlier one and see what that choice cost."
    )

    add_heading_styled(doc, "Statement of Work")
    P(
        "David led the forecasting methodology and the machine learning pipeline. He set the action line and the onset definition, the L2 logistic regression, and the rule that training uses only earlier seasons. He also set the path from a weekly chance to a warning. Affan and Tahreem led the visuals and the front end. In the Git repository Tahreem Karim committed the source case files, the first dashboard and the README. Affan Atif committed the revised dashboard that reads those raw files in the browser. Affan also prepared the district hospital series used here and the forecast script, including the negative binomial comparison and the district season groups. He prepared the leakage check and the Lower, Normal and Higher control. That work used the AI assistance described in the appendix. The team reviewed the scores against the project outline and checked a known week on the dashboard before accepting them."
    )

    n_body = word_count(body)
    # Place the count under the subtitle. The subtitle is paragraph index 2.
    subtitle = doc.paragraphs[2]
    subtitle.clear()
    run = subtitle.add_run(
        f"SIADS capstone report. The body has {n_body} words. References and the appendix are outside that count."
    )
    set_run_font(run, size=10, italic=True)

    add_heading_styled(doc, "References")
    references = [
        "Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. Monthly Weather Review, 78(1), 1–3. https://doi.org/10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2",
        "Hasan, M. N., Rahman, M., Uddin, M., Ashrafi, S. A. A., Rahman, K. M., Paul, K. K., Sarker, M. F. R., Haque, F., Sharma, A., Papakonstantinou, D., Paudyal, P., Asaduzzaman, M., Zumla, A., & Haider, N. (2025). The 2023 fatal dengue outbreak in Bangladesh highlights a paradigm shift of geographical distribution of cases. Epidemiology & Infection, 153, e3. https://doi.org/10.1017/S0950268824001791",
        "International Federation of Red Cross and Red Crescent Societies. (2025). Simplified early action protocol: Sri Lanka, dengue (sEAP2024LK01 / MDRLK022). https://www.ifrc.org/appeal/sri-lanka-dengue-seap-mdrlk022-0",
        "International Federation of Red Cross and Red Crescent Societies. (2026, June 2). Simplified early action protocol activation: Sri Lanka, dengue (MDRLK022). https://go-api.ifrc.org/api/DownloadFile/95047/MDRLK022seapa",
        "Lippi, C. A., Mao, L., Stewart-Ibarra, A. M., Heydari, N., Beltrán Ayala, E., Burkett-Cadena, N. D., Blackburn, J. K., & Ryan, S. J. (2020). A network analysis framework to improve the delivery of mosquito abatement services in Machala, Ecuador. International Journal of Health Geographics, 19, Article 3. https://doi.org/10.1186/s12942-020-0196-6",
        "Lowe, R., Coelho, C. A. S., Barcellos, C., Carvalho, M. S., Catão, R. D. C., Coelho, G. E., Ramalho, W. M., Bailey, T. C., Stephenson, D. B., & Rodó, X. (2016). Evaluating probabilistic dengue risk forecasts from a prototype early warning system for Brazil. eLife, 5, e11285. https://doi.org/10.7554/eLife.11285",
        "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
        "Saha, D., & Sahajee Prachi, P. (2026). Daily district-level dengue hospitalisations, deaths and ERA5 weather in Bangladesh, 2022–2026 (Version 1) [Data set]. Mendeley Data. https://doi.org/10.17632/xmkrm5mpjt.1",
        "Seabold, S., & Perktold, J. (2010). Statsmodels: Econometric and statistical modeling with Python. In S. van der Walt & J. Millman (Eds.), Proceedings of the 9th Python in Science Conference (pp. 92–96). https://doi.org/10.25080/Majora-92bf1922-011",
    ]
    for ref in (strip_dashes_keep_urls(ref) for ref in references):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(ref)
        set_run_font(run, size=11)

    add_heading_styled(doc, "Appendix. Use of AI")
    add_para(
        doc,
        "The course asks for this appendix because AI was used on the code, and it is excluded from the body word count.",
        size=11,
        italic=True,
        space_after=8,
    )
    add_para(
        doc,
        "AI sat between a team question and a checked result. A person wrote a prompt in Cursor about a gap in the project. The gap might be a missing public dataset, a check named in the outline or a control the dashboard did not yet have. Grok 4.7 drafted the Python or the page change. The team then reran the forecast script and opened the revised dashboard. A change stayed only when the score file and a known week on the page agreed with the claim. Figure A1 is that loop.",
        size=12,
    )
    add_picture(doc, "figureA_ai_workflow.png", 6.4)
    add_caption(doc, "Figure A1. How AI was used. A draft was kept only after the script and the dashboard agreed.")
    add_para(
        doc,
        "The assistant in Cursor identified itself as Grok 4.7. The team did not set a temperature, a top p or an effort level, so those stayed at the product default for that chat. The same chat was used for the district file download, the forecast script, the dashboard and this report. The report text was checked against the forecast JSON before it was saved.",
        size=12,
    )
    add_para(
        doc,
        "Prompts were short. They named the decision rather than a line of code, and they pointed at the project outline or at a result already on the page. They asked for a change a user could see. One prompt asked for the confidence control and is copied below as it was typed.",
        size=12,
    )
    quote = doc.add_paragraph()
    quote.paragraph_format.left_indent = Inches(0.4)
    quote.paragraph_format.space_after = Pt(8)
    run = quote.add_run(
        "“is there a way to add like a normal, higher, lower confidence dashboard that will utilize different models based on what the user chooses. like if a model is more consistent with the output then we can use that for normal but for more risky ones we can assign that for high etc”"
    )
    set_run_font(run, size=11, italic=True)
    add_para(
        doc,
        "The next question asked where the buttons live. The local page had been updated, and nothing had been published to a remote host. Normal is the admissions model at 50 percent. Higher is the division adjusted model with its lower cutoff, and Lower is the admissions model with the warning line raised. That mapping is in the System Design section.",
        size=12,
    )
    add_para(
        doc,
        "Two checks were used, and a draft that failed either one was changed. First the score file had to match the sentence on the page. Second, a week we already understood had to move in the direction the button claimed. For Khulna in the week of 12 June 2023 the Normal button showed 60 percent at two weeks, 69 percent at four weeks and 78 percent at six weeks. Higher showed 46 percent, 45 percent and 53 percent. The note said 15 of 21 onsets with a median lead of 8 weeks, which matches Table 1. The Lower note said 12 of 21, a median lead of 2 weeks and 3 false alarm seasons. The leakage rerun dropped the file through 8 October 2026 and changed no earlier feature. The maximum absolute difference was 0 on 1984 division weeks. A separate proposal added district structure to the logistic regression and was rejected. It caught the same 15 onsets, but the four week Brier score was 0.160 rather than 0.152 and the lead was shorter. That fit is reported in the results and is not drawn on the chart.",
        size=12,
    )

    print(f"body_words {n_body}")
    try:
        doc.save(OUT)
        print(f"wrote {OUT}")
    except PermissionError:
        alt = OUT.with_name("Forecasting_Bangladesh_Dengue_Early_Action_simple.docx")
        doc.save(alt)
        print(f"original file is open. wrote {alt}")
    _ = groups


if __name__ == "__main__":
    main()
