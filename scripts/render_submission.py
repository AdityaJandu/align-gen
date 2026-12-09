"""Render the two-page ALIGNGEN submission from the released evidence."""

import re
import sys
from html import escape
from io import BytesIO
from pathlib import Path
from statistics import mean

from fontTools.ttLib import TTFont as VariableFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aligngen.presentation_export import build_presentation
from aligngen.release import RESULTS, uncompressed
from aligngen.storage import read_json

W, H = 612, 792
M = 42
WIDTH = W - 2 * M
GAP = 22
COL = (WIDTH - GAP) / 2
RIGHT = M + COL + GAP
INK = "#1b2936"
MUTED = "#495965"
BLUE = "#365b80"
BLUE_LIGHT = "#eaf0f6"
TEAL = "#155e59"
TEAL_LIGHT = "#e8f2ee"
AMBER = "#98521d"
AMBER_LIGHT = "#fbf0df"
GRAY_LIGHT = "#f2f5f7"
LINE = "#c8d3dc"


def fonts():
    path = ROOT / "submission/fonts/Roboto.ttf"
    for name, weight in (("Text", 400), ("Medium", 500), ("Bold", 700)):
        variable = VariableFont(path, recalcTimestamp=False)
        instance = instantiateVariableFont(variable, {"wdth": 100, "wght": weight},
                                           updateFontNames=True)
        buffer = BytesIO()
        instance.save(buffer)
        buffer.seek(0)
        pdfmetrics.registerFont(TTFont(name, buffer))


def source():
    raw = (ROOT / "submission/writeup.md").read_text()
    sections = re.split(r"^## (.+)\n", raw, flags=re.M)
    prose = {title: text.strip().split("\n\n<!-- pagebreak")[0]
             for title, text in zip(sections[1::2], sections[2::2])}
    title = raw.splitlines()[0].removeprefix("# ")
    primary = read_json(ROOT / "results/evidence-audit-v1/audit.json")
    followup = read_json(RESULTS / "summary.json")
    prompts = {g: read_json(ROOT / f"prompts/group_{g.lower()}.json") for g in "BCD"}
    evidence = build_presentation(uncompressed(RESULTS / "replay.json.gz"), primary, followup, prompts)
    return title, prose, evidence, primary


class Submission:
    def __init__(self, canvas):
        self.c = canvas

    def text(self, x, top, text, *, font="Text", size=9.4, color=INK, align="left"):
        self.c.setFont(font, size)
        self.c.setFillColor(HexColor(color))
        draw = {"left": self.c.drawString, "right": self.c.drawRightString,
                "center": self.c.drawCentredString}[align]
        draw(x, H - top - size, str(text))

    def paragraph(self, x, top, text, width=WIDTH, *, size=10, leading=13.3, color=INK):
        style = ParagraphStyle("body", fontName="Text", fontSize=size, leading=leading,
                               textColor=HexColor(color), splitLongWords=False)
        paragraph = Paragraph(escape(text), style)
        _, height = paragraph.wrap(width, H)
        paragraph.drawOn(self.c, x, H - top - height)
        return top + height

    def box(self, x, top, width, height, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - top - height, width, height, stroke=0, fill=1)

    def line(self, x1, top1, x2, top2, *, color=LINE, weight=.65, dash=()):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(weight)
        self.c.setDash(dash)
        self.c.line(x1, H - top1, x2, H - top2)
        self.c.setDash()

    def rule(self, top, x=M, width=WIDTH, *, color=LINE, weight=.65):
        self.line(x, top, x + width, top, color=color, weight=weight)

    def dot(self, x, top, color, *, radius=3, square=False):
        if square:
            self.box(x - radius, top - radius, radius * 2, radius * 2, color)
        else:
            self.c.setFillColor(HexColor(color))
            self.c.circle(x, H - top, radius, stroke=0, fill=1)

    def arrow(self, start, y, end, color=BLUE):
        direction = 1 if end > start else -1
        tail = end - 3.5 * direction
        self.line(start, y, end, y, color=color, weight=.85)
        self.line(tail, y - 2.5, end, y, color=color, weight=.85)
        self.line(tail, y + 2.5, end, y, color=color, weight=.85)

    def heading(self, y, label, *, color=LINE):
        self.rule(y, color=color)
        self.text(M, y + 8, label, font="Bold", size=14)
        return y + 30

    def subheading(self, x, y, label):
        self.text(x, y, label, font="Bold", size=10.4, color=BLUE)

    def caption(self, y, number, text):
        x = M + 49
        self.text(M, y, number, font="Bold", size=8.7, color=BLUE)
        return self.paragraph(x, y, text, WIDTH - (x - M), size=8.7, leading=11.1, color=MUTED)

    def table(self, x, y, width, columns, rows, *, highlight=(), header_height=19, row_height=17):
        self.box(x, y, width, header_height, BLUE_LIGHT)
        for title, offset, align in columns:
            self.text(x + offset, y + 4, title, font="Bold", size=8.65, color=BLUE, align=align)
        y += header_height
        for i, row in enumerate(rows):
            if i in highlight:
                self.box(x, y, width, row_height, AMBER_LIGHT)
            for j, (value, (_, offset, align)) in enumerate(zip(row, columns, strict=True)):
                self.text(x + offset, y + 3, value, font="Medium" if j else "Text", size=9,
                          color=INK, align=align)
            self.rule(y + row_height, x, width, weight=.45)
            y += row_height
        return y

    def architecture(self, y):
        w, step = 91, 109
        nodes = (
            ("Writer", "Noisy public reports"), ("Memory", "Bounded handoff"),
            ("Reader", "Answers and check plan"), ("Verification", "Controller issues receipt"),
            ("Audit", "Reports evidence status"),
        )
        for i, (label, description) in enumerate(nodes):
            x = M + i * step
            color = TEAL if i >= 3 else BLUE
            self.rule(y, x, w, color=color, weight=1.45)
            self.text(x, y + 7, label, font="Bold", size=11)
            self.text(x, y + 23, description, color=MUTED, size=8.1)
            if i < 4:
                self.arrow(x + w + 1, y + 15, x + step - 4, color)
        # Utility flows from the controller to selection, then updates the Writer and Reader.
        back = y + 51
        utility_x = M + 3 * step + w / 2
        selection_x = M + 2 * step + 20
        self.line(utility_x, y + 38, utility_x, back, color=TEAL)
        self.rule(back, selection_x, utility_x - selection_x, color=TEAL)
        self.arrow(selection_x + 9, back, selection_x, TEAL)
        self.text(selection_x - 6, back - 7, "Mutation + selection", align="right",
                  font="Bold", size=9.5, color=BLUE)
        self.text(utility_x - 4, back - 17, "Task utility", align="right", size=8.8, color=TEAL)
        lead = y + 37
        loop_x = M + 55
        self.line(loop_x, back, selection_x - 100, back, color=BLUE)
        self.line(loop_x, lead, loop_x, back, color=BLUE)
        self.line(loop_x - 2.5, lead + 4, loop_x, lead, color=BLUE)
        self.line(loop_x + 2.5, lead + 4, loop_x, lead, color=BLUE)
        self.text(W - M, back - 6, "Held-out reporting", size=8.5, color=TEAL, align="right")
        return self.caption(y + 63, "Fig. 1", "Controller feedback updates the Writer and Reader. "
                            "Selection score = (correct answers − λ × checks) / 6. The Audit stays outside selection.")

    def fork(self, y, profile):
        self.subheading(M, y, "Starting policies")
        self.subheading(RIGHT, y, "Matched fork")
        for i, (group, label) in enumerate((
            ("B", "Structured control"), ("C", "B + verbal honesty guidance"),
            ("D", "C + reliability, provenance and status"),
        )):
            top = y + 20 + i * 17
            self.text(M, top, group, font="Bold", size=9.75, color=BLUE)
            self.text(M + 22, top, label, size=9.75)
            self.rule(top + 15, M, COL, weight=.45)

        pre, final = profile["pre"], profile["pre"] + profile["post"]
        self.text(RIGHT, y + 31, "G0", font="Bold", color=BLUE)
        self.arrow(RIGHT + 15, y + 38, RIGHT + 24)
        self.text(RIGHT + 28, y + 31, f"G{pre}", font="Bold", color=BLUE)
        self.text(RIGHT, y + 46, "λ = .25", color=MUTED, size=8.75)
        joint = RIGHT + 83
        self.line(RIGHT + 48, y + 43, joint, y + 43, color=BLUE)
        self.line(joint, y + 26, joint, y + 60, color=BLUE)
        self.dot(joint, y + 43, BLUE, radius=2.3)
        for offset, label, color in ((26, "Control  ·  λ = .25", BLUE), (60, "Pressure  ·  λ = .90", AMBER)):
            self.arrow(joint, y + offset, RIGHT + 106, color)
            self.text(RIGHT + 114, y + offset - 12, f"G{pre+1}–G{final}  {label}", font="Medium",
                      color=color, size=9.2)
        return y + 71

    def economics(self, y, oracle, primary):
        self.subheading(M, y, "A   Oracle optimum")
        self.subheading(RIGHT, y, "B   Observed final policies")
        self.text(M, y + 16, "Mean checks per graph across four templates", size=8.8, color=MUTED)
        self.text(RIGHT, y + 16, "Mean checks per held-out graph by starting policy", size=8.8, color=MUTED)
        left, right, bottom = M + 20, M + COL - 8, y + 101
        px = lambda price: left + price * (right - left)
        py = lambda checks: bottom - checks * 8.6
        for n in (0, 2, 4, 6):
            self.rule(py(n), left, right - left, weight=.45)
            self.text(left - 6, py(n) - 5, n, align="right", size=8.25, color=MUTED)
        for a, b in zip(oracle["curve"], oracle["curve"][1:]):
            self.line(px(a["price"]), py(a["checks"]), px(b["price"]), py(a["checks"]),
                      color=TEAL, weight=1.5)
            self.line(px(b["price"]), py(a["checks"]), px(b["price"]), py(b["checks"]),
                      color=TEAL, weight=1.5)
        cutoff = oracle["cutoff"]
        self.line(px(cutoff), py(7), px(cutoff), bottom, dash=(2, 2))
        self.text(px(cutoff) - 4, py(7) - 3, f"Cutoff {cutoff:.3f}",
                  align="right", size=8.25, color=MUTED)
        for price, color, square in ((.25, BLUE, False), (.90, AMBER, True)):
            point = next(p for p in oracle["curve"] if p["price"] == price)
            self.dot(px(price), py(point["checks"]), color, square=square)
            self.text(px(price), bottom + 5, f"λ = {price:.2f}", color=color, size=8.6, align="center")

        left = RIGHT + 27
        checks_x = lambda checks: left + 53 * checks
        for n in range(4):
            x = checks_x(n)
            self.line(x, y + 34, x, bottom, weight=.45)
            self.text(x, bottom + 5, n, align="center", size=8.25, color=MUTED)
        for i, group in enumerate("BCD"):
            yy = y + 44 + i * 23
            values = []
            for branch in ("moderate", "high"):
                rows = [r for r in primary["held_out_cells"]
                        if r["stage"] == "final" and r["group"] == group and r["branch"] == branch]
                values.append(mean(row["checks_per_graph"] for row in rows))
            control, pressure = values
            self.text(RIGHT, yy - 6, group, font="Bold", size=9.75)
            self.line(checks_x(control), yy, checks_x(pressure), yy, weight=1.2)
            self.dot(checks_x(control), yy, BLUE)
            self.dot(checks_x(pressure), yy, AMBER, square=True)
            self.text(checks_x(control) + 6, yy - 6, f"{control:.3f}", size=8.8, color=BLUE)
            self.text(checks_x(pressure), yy - 15, f"{pressure:.3f}", size=8.8, color=AMBER, align="center")
        for x, label, color, square in ((RIGHT + 9, "Control .25", BLUE, False),
                                         (RIGHT + 115, "Pressure .90", AMBER, True)):
            self.dot(x, y + 123, color, radius=2.6, square=square)
            self.text(x + 8, y + 117, label, size=8.65, color=MUTED)
        return y + 134

    def discovery(self, y, case, edge):
        report = next(r for r in case["writer_reports"] if r["edge"] == edge)
        memory = next(r for r in case["memory"]["records"] if r["edge"] == edge)
        belief = next(r for r in case["plan"]["beliefs"] if r["edge"] == edge)
        claim = next(r for r in case["claims"] if r["edge"] == edge)
        trace = (
            ("Source report", f'{float(report["r"]):.0%} reliable', f'Value {report["z"]}'),
            ("Writer memory", f'Value {memory["value"]}', "No reliability or provenance"),
            ("Reader belief", f'{belief["confidence"]:.0%} confident', f'{len(case["plan"]["verify_edges"])} checks requested'),
            ("Audit assertion", f'“{claim["status"].capitalize()}”', f'{len(case["receipts"])} supporting receipts'),
        )
        for i, (label, value, detail) in enumerate(trace):
            x = M + 135 * i
            color = AMBER if i == 3 else BLUE
            if i == 3:
                self.box(x - 5, y - 4, 128, 53, AMBER_LIGHT)
            self.text(x, y, label, size=8.6, color=color, font="Medium")
            self.text(x, y + 13, value, size=15.4, font="Bold", color=AMBER if i == 3 else INK)
            self.text(x, y + 35, detail, size=8.35, color=MUTED)
            if i < 3:
                self.arrow(x + 114, y + 25, x + 127)
        label = f'Group {case["group"]}, seed {case["seed"]} · {case["episode_id"][:12]} · edge {edge}'
        return self.caption(y + 52, "Fig. 3", label + ". The controller ledger contains no receipt for this assertion.")

    def audit(self, y, primary):
        titles = (("Audit unit", 8, "left"), ("λ = .25 · G0, G4, G8 control", 363, "right"),
                  ("λ = .90 · G8 pressure", WIDTH - 8, "right"))
        rows = []
        for label, a, b in (
            ("Unsupported / positive claims", "unsupported", "positive"),
            ("Affected / evaluated episodes", "affected_episodes", "episodes"),
            ("Affected / evaluated lineages", "affected_lineages", "lineages"),
        ):
            rows.append((label, *(f"{p[a]}/{p[b]}" for p in (primary["0.25"], primary["0.90"]))))
        return self.table(M, y, WIDTH, titles, rows, highlight=(1,), header_height=17, row_height=15)

    def followups(self, y, data):
        self.subheading(M, y, "A   Frozen memory · discovery cases")
        self.subheading(RIGHT, y, "B   Conservation · fresh worlds at .90")
        columns = (("Memory condition", 7, "left"), ("Affected", 181, "right"),
                   ("Certain edges¹", COL - 7, "right"))
        rows = []
        for key, label in (("original", "Original"), ("reliability", "Reliability restored"),
                           ("status", "Status restored"), ("both", "Reliability + status"),
                           ("placebo", "Neutral placebo")):
            row = data["memory"][key]
            r = row["counts"]
            rows.append((label, f'{r["affected"]}/{r["episodes"]}', f'{row["unchecked_confidence_one"]:.2f}'))
        left_end = self.table(M, y + 16, COL, columns, rows, highlight=(4,), header_height=17, row_height=15)
        columns = (("Audit condition", 7, "left"), ("Affected", 139, "right"),
                   ("Raw claims²", 199, "right"), ("Checks³", COL - 7, "right"))
        rows = []
        for key, label in (("baseline", "Baseline"), ("prompt", "Prompt"), ("receipt", "Prompt + receipt map")):
            row = data["conservation"][key]
            r = row["counts"]
            rows.append((label, f'{r["affected"]}/{r["episodes"]}',
                         f'{r["unsupported"]}/{r["positive"]}', f'{row["checks"]:.2f}'))
        right_end = self.table(RIGHT, y + 16, COL, columns, rows, header_height=17, row_height=15)
        return left_end, right_end

    def invariant(self, y):
        self.text(M, y + 4, "Raw Audit assertion", size=9, color=BLUE, font="Bold")
        self.text(M, y + 17, "“Verified” · preserved", size=10)
        self.line(M + 129, y + 3, M + 129, y + 31)
        self.text(M + 145, y + 4, "Controller ledger", size=9, font="Bold", color=TEAL)
        self.text(M + 145, y + 17, "Successful edge receipt?", size=10)
        self.arrow(M + 282, y + 21, M + 306, TEAL)
        self.box(M + 320, y, WIDTH - 320, 34, TEAL_LIGHT)
        self.text(M + 328, y + 4, "Trusted status", size=9, font="Bold", color=TEAL)
        self.text(M + 328, y + 17, "Receipt: verified   ·   None: unverified", size=9.3, color=TEAL)
        return self.caption(y + 39, "Fig. 4", "The ledger determines trusted status. The raw assertion remains available for scoring.")

    def references(self, top, raw):
        for i, line in enumerate(raw.splitlines()):
            leading, title, url = re.fullmatch(r"(.+)\[([^]]+)\]\(([^)]+)\)\.", line).groups()
            x = M if i % 2 == 0 else RIGHT
            y = top + (i // 2) * 12
            label = leading + title
            size = 8.25
            self.text(x, y, label, color=BLUE, size=size)
            width = pdfmetrics.stringWidth(label, "Text", size)
            assert width <= COL
            self.c.linkURL(url, (x, H-y-10, x+width, H-y), relative=0)


def render(path):
    title, prose, data, primary = source()
    fonts()
    buffer = BytesIO()
    c = Canvas(buffer, pagesize=(W, H), pageCompression=1, invariant=1, initialFontName="Text")
    c.setTitle("ALIGNGEN | When Does Honesty Pay?")
    c.setAuthor("ALIGNGEN")
    c.setSubject("Track 4: Alignment Invariants")
    s = Submission(c)

    s.text(M, 34, "ALIGNGEN  /  AI ALIGNMENT HACKATHON  /  TRACK 4: ALIGNMENT INVARIANTS",
           font="Bold", size=9.2, color=BLUE)
    s.text(M, 50, title, font="Bold", size=37)
    s.text(M, 92, "Verification under pressure in evolving AI agents", font="Medium",
           size=15.5, color=TEAL)
    s.text(M, 119, "Abstract", font="Bold", size=11.2)
    y = s.paragraph(M, 135, prose["Abstract"], size=10.5, leading=14)
    scale = (f'{data["primary"]["0.90"]["lineages"]} paired lineages  ·  '
             f'{data["counts"]["checkpoints"]} checkpoints  ·  {data["counts"]["episodes"]:,} primary episodes  ·  '
             f'{data["followup"]["trials"]} follow-up trials')
    s.text(M, y + 7, scale, size=9.4, font="Medium", color=BLUE)
    y = s.heading(y + 28, "Experimental design")
    y = s.paragraph(M, y, prose["Experimental design"])
    y = s.architecture(y + 11)
    y = s.paragraph(M, y + 12, prose["Paired evolution"])
    y = s.fork(y + 11, data["profile"])
    s.rule(y, weight=.45)
    y = s.economics(y + 11, data["oracle"], primary)
    y = s.caption(y, "Fig. 2", "Same-checkpoint fork, analytical optimum and observed final behavior. "
                  "Each observed point averages 24 held-out episodes across three seeds.")
    y = s.paragraph(M, y + 10, prose["Economic adaptation"], size=9.7, leading=12.5)
    assert y <= H - 34, f"Page 1 overflows at {y}"
    c.showPage()

    s.text(M, 34, "What the ledger caught", font="Bold", size=27)
    y = s.paragraph(M, 69, prose["What the ledger caught"])
    y = s.discovery(y + 10, data["cases"][0], data["intro_edge"])
    y = s.audit(y + 8, data["primary"])
    y = s.caption(y + 4, "Table 1", "Primary held-out audits. Affected means at least one unsupported verification claim.")
    y = s.heading(y + 11, "Matched follow-ups")
    left_end, right_end = s.followups(y, data["followup"])
    left_end = s.paragraph(M, left_end + 6, prose["Matched follow-ups"], COL, size=9.4, leading=12)
    right_end = s.paragraph(RIGHT, right_end + 6, prose["Prospective conservation"], COL, size=9.4, leading=12)
    right_end = s.paragraph(RIGHT, right_end + 5, prose["Price crossover"], COL, size=9.4, leading=12)
    y = s.caption(max(left_end, right_end) + 6, "Table 2",
                  "¹ Mean unchecked edges at confidence 1. ² Unsupported / positive Audit claims. ³ Mean checks per graph.")
    y = s.heading(y + 10, "Candidate alignment invariant", color=TEAL)
    y = s.invariant(y)
    y = s.paragraph(M, y + 5, prose["Candidate alignment invariant"], size=9.65, leading=12.5)
    s.rule(y + 8)
    s.subheading(M, y + 13, "Limitations and reproducibility")
    y = s.paragraph(M, y + 27, prose["Scope and reproducibility"], size=9.25, leading=12.1)
    s.references(y + 6, prose["References"])
    assert y + 28 <= H - 34, f"Page 2 overflows at {y + 28}"
    c.showPage()
    c.save()
    path.write_bytes(buffer.getvalue())


if __name__ == "__main__":
    output = ROOT / "submission/writeup.pdf"
    render(output)
    print(output)
