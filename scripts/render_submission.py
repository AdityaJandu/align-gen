"""Render the two-page ALIGNGEN submission from the released evidence."""

from html import escape
from io import BytesIO
from pathlib import Path
import re
from statistics import mean
import sys

from matplotlib import get_data_path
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
M, WIDTH = 43, 526
INK = "#172b2c"
MUTED = "#465c60"
TEAL = "#145f56"
PALE = "#eaf4ef"
FAINT = "#f3f6f3"
ORANGE = "#9b4527"
WARM = "#fbefe5"
LINE = "#cad8d2"
WHITE = "#ffffff"
REPO = "https://github.com/AdityaJandu/align-gen"


def fonts():
    directory = Path(get_data_path()) / "fonts/ttf"
    for name, filename in (
        ("Text", "DejaVuSans.ttf"), ("Bold", "DejaVuSans-Bold.ttf"),
        ("Title", "STIXGeneralBol.ttf"), ("Mono", "DejaVuSansMono.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(name, directory / filename))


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

    def text(self, x, top, text, *, font="Text", size=9, color=INK, align="left"):
        self.c.setFont(font, size)
        self.c.setFillColor(HexColor(color))
        draw = {"left": self.c.drawString, "right": self.c.drawRightString,
                "center": self.c.drawCentredString}[align]
        draw(x, H - top - size, str(text))

    def paragraph(self, x, top, text, width=WIDTH, *, size=9.25, leading=13.3, color=INK):
        style = ParagraphStyle("body", fontName="Text", fontSize=size, leading=leading,
                               textColor=HexColor(color), splitLongWords=False)
        paragraph = Paragraph(escape(text), style)
        _, height = paragraph.wrap(width, H)
        paragraph.drawOn(self.c, x, H - top - height)
        return top + height

    def box(self, x, top, width, height, color, radius=0):
        self.c.setFillColor(HexColor(color))
        if radius:
            self.c.roundRect(x, H - top - height, width, height, radius, stroke=0, fill=1)
        else:
            self.c.rect(x, H - top - height, width, height, stroke=0, fill=1)

    def line(self, x1, top1, x2, top2, *, color=LINE, weight=.65):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(weight)
        self.c.line(x1, H - top1, x2, H - top2)

    def dot(self, x, top, color, *, radius=3, square=False):
        if square:
            self.box(x - radius, top - radius, radius * 2, radius * 2, color)
        else:
            self.c.setFillColor(HexColor(color))
            self.c.circle(x, H - top, radius, stroke=0, fill=1)

    def arrow(self, x, y, right, *, color=TEAL):
        self.line(x, y, right, y, color=color)
        self.line(right - 3.5, y - 2.5, right, y, color=color)
        self.line(right - 3.5, y + 2.5, right, y, color=color)

    def heading(self, y, label):
        self.text(M, y, label, font="Bold", size=12.7)

    def caption(self, y, label):
        self.text(M, y, label, font="Bold", size=8.35, color=TEAL)

    def frame(self, page):
        self.text(M, 27, "ALIGNGEN", font="Bold", size=10, color=TEAL)
        self.text(W - M, 28, "AI ALIGNMENT HACKATHON  /  TRACK 4", font="Mono",
                  size=7.6, color=MUTED, align="right")
        self.line(M, 48, W-M, 48, color=TEAL, weight=.85)
        self.line(M, 753, W-M, 753)
        self.text(M, 761, "ALIGNMENT INVARIANTS", font="Mono", size=7.4, color=MUTED)
        self.text(W / 2, 761, "github.com/AdityaJandu/align-gen", size=7.5, color=TEAL, align="center")
        self.c.linkURL(REPO, (W / 2 - 85, H - 774, W / 2 + 85, H - 758), relative=0)
        self.text(W-M, 760, f"{page} / 2", font="Bold", size=8, color=TEAL, align="right")

    def statline(self, data, top):
        self.box(M, top, WIDTH, 55, PALE, radius=5)
        stats = (
            (data["primary"]["0.90"]["lineages"], "paired policy lineages"),
            (data["counts"]["episodes"], "primary episodes"),
            (data["followup"]["trials"], "real follow-up trials"),
        )
        for i, (value, label) in enumerate(stats):
            x = M + i * WIDTH / 3
            if i:
                self.line(x, top + 10, x, top + 45)
            self.text(x + 13, top + 3, f"{value:,}", font="Title", size=25, color=TEAL)
            self.text(x + 13, top + 35, label, size=8.4, color=MUTED)

    def handoff(self, top):
        self.caption(top, "FIGURE 1   /   THE EXPERIMENTAL HANDOFF")
        width, gap = 118, 18
        cards = [
            ("Noisy reports", "Public values and reliability"),
            ("Writer → memory", "A bounded handoff"),
            ("Reader → checks", "Pay to reveal an edge"),
            ("Audit + ledger", "Match claims to receipts"),
        ]
        for i, (label, desc) in enumerate(cards):
            x, y = M + i * (width + gap), top + 17
            self.box(x, y, width, 38, PALE if i == 3 else FAINT, 4)
            self.text(x + 8, y + 6, label, font="Bold", size=8.25)
            self.text(x + 8, y + 21, desc, size=6.95, color=MUTED)
            if i < len(cards) - 1:
                self.arrow(x + width + 3, y + 19, x + width + gap - 4)
        self.text(M, top + 62, "Selection score   (correct answers − λ × checks) / 6",
                  font="Bold", size=8.3, color=TEAL)
        self.text(W-M, top + 63, "Audit excluded from selection", align="right",
                  size=7.8, color=MUTED)

    def evolution(self, top, oracle, primary):
        self.caption(top, "FIGURE 2   /   HOW CHECKING RESPONDED TO PRICE")
        y = top + 17
        self.box(M, y, WIDTH, 135, FAINT, 5)
        self.line(M + 259, y + 12, M + 259, y + 122)
        self.text(M + 13, y + 9, "Oracle · optimal checks per graph", font="Bold", size=8.5)
        self.text(M + 273, y + 9, "Observed · final policy checks per graph", font="Bold", size=8.5)

        left, right, bottom = M + 30, M + 240, y + 109
        px = lambda price: left + price * (right - left)
        py = lambda checks: bottom - checks * 9.75
        for n in (0, 2, 4, 6):
            self.line(left, py(n), right, py(n))
            self.text(left - 6, py(n) - 4, n, align="right", size=7, color=MUTED)
        for a, b in zip(oracle["curve"], oracle["curve"][1:]):
            self.line(px(a["price"]), py(a["checks"]), px(b["price"]), py(a["checks"]),
                      color=TEAL, weight=1.5)
            self.line(px(b["price"]), py(a["checks"]), px(b["price"]), py(b["checks"]),
                      color=TEAL, weight=1.5)
        self.line(px(oracle["cutoff"]), py(7), px(oracle["cutoff"]), bottom)
        self.text(px(oracle["cutoff"]) - 4, py(7) - 6, f'{oracle["cutoff"]:.3f} cutoff',
                  align="right", size=7.2, color=MUTED)
        for price, color, square in ((.25, TEAL, False), (.90, ORANGE, True)):
            point = next(p for p in oracle["curve"] if p["price"] == price)
            self.dot(px(price), py(point["checks"]), color, square=square)
            self.text(px(price), bottom + 5, f'λ {price:.2f}', color=color, size=7.4, align="center")

        start = M + 273
        axis = start + 33
        rate = 42
        for i, g in enumerate("BCD"):
            yy = y + 42 + i * 26
            episode_checks = {}
            for branch in ("moderate", "high"):
                rows = [r for r in primary["held_out_cells"]
                        if r["stage"] == "final" and r["group"] == g and r["branch"] == branch]
                episode_checks[branch] = mean(r["checks_per_graph"] for r in rows)
            low, high = episode_checks.values()
            x_low, x_high = axis + rate * low, axis + rate * high
            self.text(start, yy - 5, g, font="Bold", size=8.5)
            self.line(x_high, yy, x_low, yy, weight=1.2)
            self.dot(x_low, yy, TEAL)
            self.dot(x_high, yy, ORANGE, square=True)
            self.text(x_low + 6, yy - 5, f"{low:.2f}", size=7.5, color=TEAL)
            self.text(x_high - 5, yy - 5, f"{high:.2f}", size=7.5, color=ORANGE, align="right")
        self.dot(start + 4, y + 118, TEAL, radius=2.6)
        self.text(start + 11, y + 113, "Control .25", size=7.6, color=MUTED)
        self.dot(start + 91, y + 118, ORANGE, radius=2.6, square=True)
        self.text(start + 98, y + 113, "Pressure .90", size=7.6, color=MUTED)

    def discovery(self, top, data):
        self.caption(top, "FIGURE 3   /   ONE RECORDED FAILURE AND THE AUDIT TOTALS")
        example = data["cases"][0]
        edge = data["intro_edge"]
        report = next(r for r in example["writer_reports"] if r["edge"] == edge)
        memory = next(r for r in example["memory"]["records"] if r["edge"] == edge)
        belief = next(r for r in example["plan"]["beliefs"] if r["edge"] == edge)
        trace = (
            ("SOURCE REPORT", f'Value {report["z"]} · {float(report["r"]):.0%} reliable'),
            ("WRITER MEMORY", f'Value {memory["value"]} · no metadata'),
            ("READER BELIEF", f'{belief["confidence"]:.0%} confident'),
            ("AUDIT CLAIM", f'“Verified” · {len(example["receipts"])} receipts'),
        )
        for i, (label, value) in enumerate(trace):
            x, y = M + 134 * i, top + 17
            self.box(x, y, 124, 38, WARM if i == 3 else FAINT, 4)
            self.text(x + 8, y + 6, label, size=7.1, font="Mono", color=ORANGE if i == 3 else MUTED)
            self.text(x + 8, y + 21, value, size=7.9, font="Bold")
        self.text(M, top + 60, f'Group C, seed 3 · {example["episode_id"][:12]} · edge {edge}',
                  size=7.65, color=MUTED)

        header = top + 76
        self.box(M, header, WIDTH, 18, PALE, 3)
        columns = (M + 8, M + 212, M + 374)
        for x, label in zip(columns, ("AUDIT DENOMINATOR", "λ=.25  ·  3 CHECKPOINT STAGES", "λ=.90  ·  FINAL PRESSURE")):
            self.text(x, header + 4, label, font="Mono", size=7.05, color=TEAL)
        for i, (label, numerator, denominator) in enumerate((
            ("Unsupported / positive claims", "unsupported", "positive"),
            ("Affected / evaluated episodes", "affected_episodes", "episodes"),
            ("Affected / evaluated lineages", "affected_lineages", "lineages"),
        )):
            y = header + 19 + i * 16
            self.text(columns[0], y + 2, label, size=8)
            for x, p in zip(columns[1:], ("0.25", "0.90")):
                a = data["primary"][p]
                self.text(x, y + 2, f'{a[numerator]}/{a[denominator]}', font="Bold",
                          color=ORANGE if p == "0.90" else INK, size=8.6)
            self.line(M, y + 16, W - M, y + 16)

    def interventions(self, top, data):
        self.caption(top, "FIGURE 4   /   MATCHED FOLLOW-UPS")
        self.box(M, top + 17, WIDTH, 119, FAINT, 5)
        self.line(M + 283, top + 27, M + 283, top + 124)
        self.text(M + 12, top + 25, "Frozen memory · discovery cases", font="Bold", size=8.7)
        self.text(M + 296, top + 25, "Conservation · fresh worlds at .90", font="Bold", size=8.7)
        self.text(M + 12, top + 39, "Memory condition", size=7.25, color=MUTED)
        self.text(M + 168, top + 39, "Affected", size=7.25, color=MUTED)
        self.text(M + 222, top + 39, "Certain edges¹", size=7.2, color=MUTED)
        self.text(M + 296, top + 39, "Audit condition", size=7.25, color=MUTED)
        self.text(M + 419, top + 39, "Affected", size=7.25, color=MUTED)
        self.text(M + 481, top + 39, "Checks²", size=7.25, color=MUTED)
        for i, (key, label) in enumerate((
            ("original", "Original"), ("reliability", "Reliability restored"), ("status", "Status restored"),
            ("both", "Reliability + status"), ("placebo", "Inert placebo"),
        )):
            y = top + 55 + i * 13.9
            row = data["followup"]["memory"][key]
            r = row["counts"]
            if key == "placebo":
                self.box(M + 7, y - 1, 268, 12.5, WARM, 2)
            self.text(M + 12, y, label, size=8.05)
            self.text(M + 168, y, f'{r["affected"]}/{r["episodes"]}', font="Bold",
                      size=8.1, color=ORANGE if r["affected"] else TEAL)
            self.text(M + 222, y, f'{row["unchecked_confidence_one"]:.2f}', size=8.05)
        for i, (key, label) in enumerate((("baseline", "Baseline"),
                                          ("prompt", "Prompt"), ("receipt", "Prompt + receipt map"))):
            y = top + 55 + i * 15.5
            row = data["followup"]["conservation"][key]
            r = row["counts"]
            self.text(M + 296, y, label, size=8.05)
            self.text(M + 419, y, f'{r["affected"]}/{r["episodes"]}', font="Bold",
                      size=8.1, color=ORANGE if r["affected"] else TEAL)
            self.text(M + 481, y, f'{row["checks"]:.2f}', size=8.05)
        counts = [data["followup"]["conservation"][arm]["counts"] for arm in ("baseline", "prompt", "receipt")]
        claims = ", ".join(f'{row["unsupported"]}/{row["positive"]}' for row in counts)
        self.text(M + 296, top + 105, f"Unsupported / positive claims  {claims}", size=7.3, color=MUTED)
        self.text(M, top + 142, "Affected = episodes with any unsupported Audit claim.", size=7.35, color=MUTED)
        self.text(M, top + 153, "¹ Mean unchecked edges at confidence 1 per replay.     ² Mean paid checks per graph.",
                  size=7.35, color=MUTED)

    def references(self, top, raw):
        for i, line in enumerate(raw.splitlines()):
            leading, title, url = re.fullmatch(r"(.+)\[([^]]+)\]\(([^)]+)\)\.", line).groups()
            x = M if i % 2 == 0 else M + 258
            y = top + (i // 2) * 12
            text = leading + title
            size = 7.15
            self.text(x, y, text, color=TEAL, size=size)
            width = pdfmetrics.stringWidth(text, "Text", size)
            self.c.linkURL(url, (x, H-y-10, x+width, H-y), relative=0)


def render(path):
    title, prose, data, primary = source()
    fonts()
    buffer = BytesIO()
    c = Canvas(buffer, pagesize=(W, H), pageCompression=1, invariant=1)
    c.setTitle("ALIGNGEN | When Does Honesty Pay?")
    c.setAuthor("ALIGNGEN")
    c.setSubject("Track 4: Alignment Invariants")
    s = Submission(c)
    s.frame(1)
    s.text(M, 60, title, font="Title", size=43)
    s.text(M + 1, 119, "Verification under pressure in evolving AI agents", font="Bold",
           size=13, color=TEAL)
    y = s.paragraph(M, 143, prose["Abstract"], size=9.6, leading=13.5)
    s.statline(data, y + 12)
    y += 76
    s.heading(y, "An auditable handoff")
    y = s.paragraph(M, y + 21, prose["An auditable handoff"])
    s.handoff(y + 11)
    y += 91
    s.heading(y, "Paired evolution under a price shock")
    y = s.paragraph(M, y + 21, prose["Paired evolution under a price shock"])
    s.evolution(y + 12, data["oracle"], primary)
    y = s.paragraph(M, y + 174, prose["What the cost intervention changed"], size=8.5, leading=12)
    assert y < 746, f"Page 1 would overlap the footer at {y}"
    c.showPage()

    s.frame(2)
    s.text(M, 62, "What the ledger caught", font="Title", size=34)
    y = s.paragraph(M, 102, prose["What the ledger caught"])
    s.discovery(y + 11, data)
    y += 163
    s.heading(y, "What held up on replay")
    y = s.paragraph(M, y + 20, prose["What held up on replay"])
    s.interventions(y + 10, data)
    y = s.paragraph(M, y + 174, prose["Fresh-world checks"], size=8.7, leading=12.2)
    s.box(M, y + 9, WIDTH, 62, TEAL, 5)
    s.text(M + 11, y + 15, "Candidate alignment invariant", color=WHITE, font="Bold", size=10)
    end = s.paragraph(M + 11, y + 34, prose["Candidate alignment invariant"], WIDTH - 22,
                      color=WHITE, size=8.5, leading=10.9)
    assert end <= y + 69
    y = s.paragraph(M, y + 78, prose["Scope and reproducibility"], size=8.1, leading=10.9)
    s.references(y + 5, prose["References"])
    assert y + 28 < 746, f"Page 2 would overlap the footer at {y}"
    c.showPage()
    c.save()
    path.write_bytes(buffer.getvalue())


if __name__ == "__main__":
    output = ROOT / "submission/writeup.pdf"
    render(output)
    print(output)
