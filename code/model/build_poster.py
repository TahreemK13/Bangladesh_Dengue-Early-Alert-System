"""Landscape capstone poster. Same page size as the Team 13 sample.

Colors are cream, teal, and rust. Charts are drawn from the scored results.
Content stops when the content stops.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import qrcode
from PIL import Image
from reportlab.lib.colors import Color, white, black
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Forecasting_Bangladesh_Dengue_Early_Action_Poster_figures.pdf"
QR_PATH = ROOT / "report_figures" / "poster_qr.png"
JSON_PATH = ROOT / "data" / "processed" / "district_forecast.json"
PAGE = "https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/"

W, H = 48 * 72, 36 * 72

CREAM = Color(0.965, 0.945, 0.910)
INK = Color(0.12, 0.16, 0.15)
TEAL = Color(0.12, 0.42, 0.46)
RUST = Color(0.77, 0.36, 0.15)
PINE = Color(0.18, 0.42, 0.32)
SAND = Color(0.90, 0.86, 0.78)
MUTED = Color(0.33, 0.36, 0.34)
WHITE = white


def style(size, color, leading=None, bold=False):
    return ParagraphStyle(
        f"p{size}{int(bold)}{id(color)}",
        fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size,
        leading=leading or size + 6,
        textColor=color,
        alignment=TA_LEFT,
    )


def draw_p(c, text, st, x, y_top, width):
    para = Paragraph(text, st)
    _, h = para.wrap(width, 2000)
    para.drawOn(c, x, y_top - h)
    return h


def make_qr():
    QR_PATH.parent.mkdir(exist_ok=True)
    qrcode.make(PAGE).save(QR_PATH)


def header(c):
    c.setFillColor(TEAL)
    c.rect(0, H - 230, W, 230, fill=1, stroke=0)
    c.setFillColor(RUST)
    c.rect(0, H - 242, W, 12, fill=1, stroke=0)

    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(70, H - 78, "BEFORE THE PEAK")
    c.setFont("Helvetica-Bold", 52)
    c.drawString(70, H - 150, "Forecasting Dengue for Early Action")
    c.setFont("Helvetica", 18)
    c.drawString(70, H - 190, "Bangladesh divisions, two to six weeks ahead")

    c.setFillColor(WHITE)
    c.setFont("Helvetica", 15)
    c.drawRightString(W - 280, H - 78, "Group 36")
    c.setFont("Helvetica-Bold", 16)
    c.drawRightString(W - 280, H - 102, "David, Affan, and Tahreem")
    c.setFont("Helvetica", 14)
    c.drawRightString(W - 280, H - 126, "MADS Capstone 2026")
    c.drawRightString(W - 280, H - 148, "University of Michigan")

    c.setFillColor(RUST)
    c.roundRect(W - 250, H - 175, 70, 70, 8, fill=1, stroke=0)
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 46)
    c.drawCentredString(W - 215, H - 155, "M")
    c.drawImage(str(QR_PATH), W - 160, H - 185, width=88, height=88, mask="auto")


def footer(c):
    c.setFillColor(TEAL)
    c.rect(0, 0, W, 118, fill=1, stroke=0)
    c.setFillColor(WHITE)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(70, 92, "References")
    st = style(10, Color(0.90, 0.93, 0.92), 13)
    refs = [
        "1. Hasan et al. (2025). The 2023 fatal dengue outbreak in Bangladesh. Epidemiology and Infection.",
        "2. IFRC (2025). Simplified early action protocol. Sri Lanka, dengue.",
        "3. Lowe et al. (2016). Evaluating probabilistic dengue risk forecasts for Brazil. eLife.",
        "4. Saha and Sahajee Prachi (2026). Daily district level dengue hospitalisations, Bangladesh, 2022 to 2026. Mendeley Data.",
    ]
    y = 74
    for ref in refs:
        h = draw_p(c, ref, st, 70, y, W - 140)
        y -= h + 2


def section(c, text, x, y):
    c.setFillColor(TEAL)
    c.setFont("Helvetica-Bold", 28)
    c.drawString(x, y - 30, text)
    c.setStrokeColor(RUST)
    c.setLineWidth(3)
    c.line(x, y - 40, x + 120, y - 40)
    return 58


def save_figures():
    FIG = ROOT / "report_figures"
    FIG.mkdir(exist_ok=True)
    payload = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    rel = payload["metrics"]["reliability"]
    plt.rcParams.update({
        "font.size": 16,
        "axes.titlesize": 20,
        "axes.titleweight": "bold",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#1E2A28",
        "text.color": "#1E2A28",
        "axes.labelcolor": "#1E2A28",
        "xtick.color": "#1E2A28",
        "ytick.color": "#1E2A28",
    })

    fig, ax = plt.subplots(figsize=(10.2, 6.4))
    xs = [r["mean_chance"] for r in rel]
    ys = [r["happened"] for r in rel]
    sizes = [40 + r["forecasts"] / 4 for r in rel]
    ax.plot([0, 1], [0, 1], color="#C45C26", linestyle="--", linewidth=2, label="Chance matches outcome")
    ax.plot(xs, ys, color="#1F6B75", linewidth=3)
    ax.scatter(xs, ys, s=sizes, color="#1F6B75", zorder=3)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Forecast chance")
    ax.set_ylabel("Share of weeks that crossed")
    ax.set_title("Figure 1. Does the chance match what happened?")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "poster_fig1.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10.2, 5.6))
    names = ["Normal", "Lower", "Higher", "Count model"]
    vals = [15, 12, 15, 11]
    colors = ["#1F6B75", "#C45C26", "#2E6B4F", "#726888"]
    bars = ax.barh(names[::-1], vals[::-1], color=colors[::-1], height=0.62)
    ax.set_xlim(0, 24)
    ax.axvline(21, color="#C45C26", linestyle="--", linewidth=1.5)
    ax.set_xlabel("Onsets caught, of 21")
    ax.set_title("Figure 2. Onsets caught, 2023 to 2025")
    for bar, val in zip(bars, vals[::-1]):
        ax.text(val + 0.3, bar.get_y() + bar.get_height() / 2, str(val), va="center", fontsize=16, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "poster_fig2.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10.2, 5.8))
    labels = ["2 weeks", "4 weeks", "6 weeks"]
    scores = [0.129, 0.152, 0.180]
    bars = ax.bar(labels, scores, color=["#1F6B75", "#C45C26", "#2E6B4F"], width=0.62)
    ax.set_ylim(0, 0.28)
    ax.set_ylabel("Brier score")
    ax.set_title("Figure 3. Brier score by horizon")
    for bar, val in zip(bars, scores):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.008, f"{val:.3f}", ha="center", fontsize=16, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "poster_fig3.png", dpi=140)
    plt.close(fig)


def place_figure(c, name, x, y_top, width):
    path = ROOT / "report_figures" / name
    im = Image.open(path)
    height = width * im.height / im.width
    c.setFillColor(WHITE)
    c.setStrokeColor(TEAL)
    c.setLineWidth(3)
    c.roundRect(x - 6, y_top - height - 6, width + 12, height + 12, 8, fill=1, stroke=1)
    c.drawImage(str(path), x, y_top - height, width=width, height=height, preserveAspectRatio=True, anchor="sw")
    return height + 12


def onset_chart(c, x, y_top, width, height):
    """Horizontal bars. Returns the height used."""
    c.setFillColor(WHITE)
    c.setStrokeColor(SAND)
    c.setLineWidth(1)
    c.roundRect(x, y_top - height, width, height, 10, fill=1, stroke=1)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(x + 18, y_top - 28, "Onsets caught, of 21")
    c.setFont("Helvetica", 12)
    c.setFillColor(MUTED)
    c.drawString(x + 18, y_top - 46, "2023 to 2025")

    rows = [
        ("Normal", 15, TEAL),
        ("Lower", 12, RUST),
        ("Higher", 15, PINE),
        ("Count model", 11, Color(0.45, 0.40, 0.55)),
    ]
    label_w = 130
    left = x + 18 + label_w
    bar_w = width - label_w - 70
    top = y_top - 78
    for name, value, color in rows:
        c.setFillColor(INK)
        c.setFont("Helvetica", 14)
        c.drawString(x + 18, top - 12, name)
        c.setFillColor(SAND)
        c.roundRect(left, top - 16, bar_w, 18, 4, fill=1, stroke=0)
        c.setFillColor(color)
        c.roundRect(left, top - 16, bar_w * value / 21, 18, 4, fill=1, stroke=0)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(left + bar_w * value / 21 + 8, top - 12, str(value))
        top -= 36
    c.setStrokeColor(RUST)
    c.setDash(3, 3)
    c.setLineWidth(1)
    mark = left + bar_w
    c.line(mark, y_top - 64, mark, top + 16)
    c.setDash()
    return height


def brier_chart(c, x, y_top, width, height):
    c.setFillColor(WHITE)
    c.setStrokeColor(SAND)
    c.setLineWidth(1)
    c.roundRect(x, y_top - height, width, height, 10, fill=1, stroke=1)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(x + 18, y_top - 28, "Brier score by horizon")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 12)
    c.drawString(x + 18, y_top - 46, "Admissions model. A smaller score is closer.")

    values = [("2 weeks", 0.129, TEAL), ("4 weeks", 0.152, RUST), ("6 weeks", 0.180, PINE)]
    base = y_top - height + 48
    chart_h = height - 130
    max_v = 0.25
    gap = 28
    bar_w = (width - 80 - gap * 2) / 3
    for i, (label, value, color) in enumerate(values):
        bx = x + 40 + i * (bar_w + gap)
        bh = chart_h * (value / max_v)
        c.setFillColor(color)
        c.roundRect(bx, base, bar_w, bh, 4, fill=1, stroke=0)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 14)
        c.drawCentredString(bx + bar_w / 2, base + bh + 8, f"{value:.3f}")
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 13)
        c.drawCentredString(bx + bar_w / 2, base - 20, label)
    return height


def reliability_chart(c, x, y_top, width, height):
    payload = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    rel = payload["metrics"]["reliability"]
    c.setFillColor(WHITE)
    c.setStrokeColor(SAND)
    c.setLineWidth(1)
    c.roundRect(x, y_top - height, width, height, 10, fill=1, stroke=1)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(x + 18, y_top - 28, "Does the chance match what happened?")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 12)
    c.drawString(x + 18, y_top - 46, "Four week admissions model, 2023 to 2025")

    left = x + 58
    bottom = y_top - height + 48
    plot_w = width - 90
    plot_h = height - 110
    c.setStrokeColor(SAND)
    c.setLineWidth(1)
    c.line(left, bottom, left, bottom + plot_h)
    c.line(left, bottom, left + plot_w, bottom)
    c.setStrokeColor(RUST)
    c.setDash(4, 3)
    c.line(left, bottom, left + plot_w, bottom + plot_h)
    c.setDash()

    pts = []
    for row in rel:
        px = left + row["mean_chance"] * plot_w
        py = bottom + row["happened"] * plot_h
        pts.append((px, py, row["forecasts"]))
    if len(pts) > 1:
        c.setStrokeColor(TEAL)
        c.setLineWidth(2)
        path = c.beginPath()
        path.moveTo(pts[0][0], pts[0][1])
        for px, py, _ in pts[1:]:
            path.lineTo(px, py)
        c.drawPath(path, stroke=1, fill=0)
    for px, py, n in pts:
        radius = 4 + min(n, 400) / 80
        c.setFillColor(TEAL)
        c.circle(px, py, radius, fill=1, stroke=0)

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 11)
    c.drawString(left, bottom - 18, "Forecast chance")
    c.saveState()
    c.translate(x + 16, bottom + plot_h / 2)
    c.rotate(90)
    c.drawCentredString(0, 0, "Share that crossed")
    c.restoreState()
    c.setFillColor(RUST)
    c.setFont("Helvetica", 11)
    c.drawRightString(x + width - 16, y_top - height + 16, "Dashed line: chance matches outcome")
    return height


def main():
    make_qr()
    save_figures()
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setFillColor(CREAM)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    header(c)
    footer(c)

    top = H - 280
    gap = 46
    col_w = (W - 140 - 2 * gap) / 3
    xs = [70, 70 + col_w + gap, 70 + 2 * (col_w + gap)]
    body = style(18, INK, 25)
    small = style(16, INK, 22)

    # Column 1
    x, y = xs[0], top
    y -= section(c, "Introduction", x, y)
    c.setFillColor(RUST)
    c.setFont("Helvetica-Bold", 64)
    c.drawString(x, y - 64, "321,179")
    y -= 76
    h = draw_p(
        c,
        "dengue hospitalisations in Bangladesh in 2023. More cases than 2000 through 2022 combined, and about twice as many deaths.<super>1</super>",
        body, x, y, col_w,
    )
    y -= h + 22
    h = draw_p(
        c,
        "<b>Motivation.</b> Responders usually learn that a division has crossed the line after the surge is already in the wards. Sri Lanka releases a package agreed in advance when cases reach 1.5 times the usual level, with two to four weeks to act.<super>2</super> Bangladesh has no published trigger of that kind.",
        small, x, y, col_w,
    )
    y -= h + 16
    h = draw_p(
        c,
        "<b>Goal.</b> Forecast the chance a division crosses its own action line two, four, and six weeks ahead. A future case count does not say whether this is the week to move supplies.<super>3</super>",
        small, x, y, col_w,
    )
    y -= h + 16
    h = draw_p(
        c,
        "<b>Data.</b> Daily admissions for 64 districts and Dhaka City, January 2022 through 3 December 2026.<super>4</super> In 2023, 65 percent of cases were outside Dhaka city, while most deaths were recorded in Dhaka. The count is the hospital of treatment.",
        small, x, y, col_w,
    )
    y -= h + 22
    used = place_figure(c, "poster_fig1.png", x, y, col_w)
    print("col1", y - used)

    # Column 2
    x, y = xs[1], top
    y -= section(c, "How a warning is made", x, y)
    steps = [
        ("Weekly admissions", "Eight divisions. Each point is a Monday week. Missing report dates stay blank."),
        ("Action line", "1.5 times the median of that month in earlier years. Never below 20 admissions a week."),
        ("What the model can see", "Recent admissions, growth over two weeks, the gap to the line, and the time of year."),
        ("One shared model", "L2 logistic regression, trained only on earlier seasons."),
        ("The chance", "Will admissions be over the line in two weeks, in four weeks, and in six weeks?"),
        ("Three readings", "Lower raises the warning line. Normal stays at 50 percent. Higher warns earlier."),
    ]
    for i, (title, text) in enumerate(steps):
        block = f"<font color='#1F6B75'><b>{title}.</b></font> {text}"
        para = Paragraph(block, small)
        _, h = para.wrap(col_w - 36, 800)
        box_h = h + 22
        c.setFillColor(WHITE)
        c.setStrokeColor(SAND)
        c.setLineWidth(1)
        c.roundRect(x, y - box_h, col_w, box_h, 8, fill=1, stroke=1)
        c.setFillColor(RUST)
        c.rect(x, y - box_h, 6, box_h, fill=1, stroke=0)
        para.drawOn(c, x + 18, y - 11 - h)
        y -= box_h + 12
        if i < len(steps) - 1:
            c.setFillColor(RUST)
            path = c.beginPath()
            mid = x + col_w / 2
            path.moveTo(mid - 8, y + 4)
            path.lineTo(mid + 8, y + 4)
            path.lineTo(mid, y - 8)
            path.close()
            c.drawPath(path, fill=1, stroke=0)
            y -= 16
    y -= 18
    used = place_figure(c, "poster_fig3.png", x, y, col_w)
    print("col2", y - used)

    # Column 3
    x, y = xs[2], top
    y -= section(c, "Results", x, y)
    c.setFillColor(RUST)
    c.setFont("Helvetica-Bold", 52)
    c.drawString(x, y - 52, "15 of 21")
    y -= 62
    h = draw_p(
        c,
        "onsets caught before they started. Median lead <b>4 weeks</b>. Four false alarm seasons. This is Normal, the admissions model at 50 percent.",
        small, x, y, col_w,
    )
    y -= h + 16
    y -= place_figure(c, "poster_fig2.png", x, y, col_w) + 16
    h = draw_p(
        c,
        "Lower uses the same chances and a higher warning line, so the lead falls to 2 weeks. Higher catches the same 15 onsets with a lead of 8 weeks, and matches the outcome less closely. Held out 2026: Normal caught 7 of 7, with a lead of 3 weeks and one false alarm.",
        small, x, y, col_w,
    )
    y -= h + 16
    h = draw_p(
        c,
        "Four weeks of lead sits in the window Sri Lanka plans for. The forecast is a warning. It is not a rule that spends money. Do not treat a Dhaka admission as Dhaka's own need.",
        small, x, y, col_w,
    )
    print("col3", y - h)

    c.save()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
