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
M = 40
WIDTH = W - 2 * M
GAP = 18
COL = (WIDTH - GAP) / 2
RIGHT = M + COL + GAP

# Restrained CS-paper / textbook palette
WHITE = "#ffffff"
INK = "#1a2530"
MUTED = "#526372"
PLATE = "#f7f9fb"
PLATE_BORDER = "#dce4ec"
ZEBRA = "#fafbfd"
LINE = "#cbd5df"
ROW_RULE = "#e5ebf1"

BLUE = "#264e73"
BLUE_LIGHT = "#edf3f8"
BLUE_BORDER = "#c9d8e6"

TEAL = "#13645e"
TEAL_LIGHT = "#edf6f4"
TEAL_FILL = "#dff0ec"
TEAL_BORDER = "#bddad4"

AMBER = "#9e4d12"
AMBER_LIGHT = "#fdf3e3"
AMBER_SOFT = "#fef8ee"
AMBER_BORDER = "#e7c99e"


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

    def paragraph(self, x, top, text, width=WIDTH, *, size=9.6, leading=12.9, color=INK):
        style = ParagraphStyle("body", fontName="Text", fontSize=size, leading=leading,
                               textColor=HexColor(color), splitLongWords=False)
        paragraph = Paragraph(escape(text), style)
        _, height = paragraph.wrap(width, H)
        paragraph.drawOn(self.c, x, H - top - height)
        return top + height

    def box(self, x, top, width, height, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - top - height, width, height, stroke=0, fill=1)

    def round_box(self, x, top, width, height, *, fill=WHITE, stroke=None, radius=3.5, weight=.65):
        self.c.saveState()
        if fill:
            self.c.setFillColor(HexColor(fill))
        if stroke:
            self.c.setStrokeColor(HexColor(stroke))
            self.c.setLineWidth(weight)
        self.c.roundRect(x, H - top - height, width, height, radius,
                         stroke=1 if stroke else 0, fill=1 if fill else 0)
        self.c.restoreState()

    def line(self, x1, top1, x2, top2, *, color=LINE, weight=.65, dash=()):
        self.c.saveState()
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(weight)
        self.c.setDash(dash)
        self.c.line(x1, H - top1, x2, H - top2)
        self.c.restoreState()

    def rule(self, top, x=M, width=WIDTH, *, color=LINE, weight=.65):
        self.line(x, top, x + width, top, color=color, weight=weight)

    def dot(self, x, top, color, *, radius=3.1, square=False, ring=False):
        self.c.saveState()
        if ring:
            self.c.setFillColor(HexColor(WHITE))
            if square:
                r = radius + 1.2
                self.c.rect(x - r, H - top - r, r * 2, r * 2, stroke=0, fill=1)
            else:
                self.c.circle(x, H - top, radius + 1.3, stroke=0, fill=1)
        self.c.setFillColor(HexColor(color))
        if square:
            self.c.rect(x - radius, H - top - radius, radius * 2, radius * 2, stroke=0, fill=1)
        else:
            self.c.circle(x, H - top, radius, stroke=0, fill=1)
        self.c.restoreState()

    def arrow(self, start, y, end, color=BLUE, weight=.95):
        direction = 1 if end > start else -1
        head = 3.8 * direction
        self.line(start, y, end - 1.2 * direction, y, color=color, weight=weight)
        p = self.c.beginPath()
        p.moveTo(end, H - y)
        p.lineTo(end - head, H - (y - 2.3))
        p.lineTo(end - head, H - (y + 2.3))
        p.close()
        self.c.setFillColor(HexColor(color))
        self.c.drawPath(p, stroke=0, fill=1)

    def up_arrow(self, x, bottom_y, top_y, color=BLUE, weight=.95):
        self.line(x, bottom_y, x, top_y + 1.8, color=color, weight=weight)
        p = self.c.beginPath()
        p.moveTo(x, H - top_y)
        p.lineTo(x - 2.3, H - (top_y + 3.9))
        p.lineTo(x + 2.3, H - (top_y + 3.9))
        p.close()
        self.c.setFillColor(HexColor(color))
        self.c.drawPath(p, stroke=0, fill=1)

    def heading(self, y, num, label, *, accent=BLUE):
        self.rule(y, color=LINE, weight=.65)
        self.text(M, y + 6.5, num, font="Bold", size=12.4, color=accent)
        self.text(M + 15, y + 6.5, label, font="Bold", size=12.4, color=INK)
        return y + 24

    def subheading(self, x, y, label, *, color=BLUE):
        self.text(x, y, label, font="Bold", size=9.4, color=color)

    def caption(self, y, number, text, *, x=M, width=WIDTH):
        self.text(x, y, number, font="Bold", size=8.4, color=BLUE)
        offset = pdfmetrics.stringWidth(number, "Bold", 8.4) + 8
        return self.paragraph(x + offset, y, text, width - offset,
                              size=8.4, leading=10.8, color=MUTED)

    def table(self, x, y, width, columns, rows, *, header_bg=BLUE_LIGHT, header_ink=BLUE,
              top_rule=BLUE, highlight_rows=None, cell_styles=None,
              header_height=18, row_height=16):
        """Booktabs-style academic table with soft header tint and subtle zebra rows."""
        highlight_rows = highlight_rows or {}
        cell_styles = cell_styles or {}
        self.box(x, y, width, header_height, header_bg)
        self.rule(y, x, width, color=top_rule, weight=1.15)
        for title, offset, align in columns:
            self.text(x + offset, y + 4.2, title, font="Bold", size=8.4, color=header_ink, align=align)
        self.rule(y + header_height, x, width, color=top_rule, weight=.65)
        cur = y + header_height
        for i, row in enumerate(rows):
            bg = highlight_rows.get(i, ZEBRA if i % 2 == 1 else WHITE)
            if bg != WHITE:
                self.box(x, cur, width, row_height, bg)
            for j, (value, (_, offset, align)) in enumerate(zip(row, columns, strict=True)):
                font, color = cell_styles.get((i, j), ("Medium" if j else "Text", INK))
                self.text(x + offset, cur + 3.4, value, font=font, size=8.75, color=color, align=align)
            if i < len(rows) - 1:
                self.rule(cur + row_height, x, width, color=ROW_RULE, weight=.45)
            cur += row_height
        self.rule(cur, x, width, color=top_rule, weight=.95)
        return cur

    def architecture(self, y):
        plate_h = 78
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=4, weight=.65)
        pad = 10
        inner_w = WIDTH - 2 * pad
        gap = 12
        nw = (inner_w - 4 * gap) / 5
        ny = y + 9
        nh = 35
        nodes = (
            ("Writer", "Noisy public reports", BLUE, BLUE_BORDER),
            ("Memory", "≤2,048 B handoff", BLUE, BLUE_BORDER),
            ("Reader", "Beliefs & check plan", BLUE, BLUE_BORDER),
            ("Verification", "Controller receipt", TEAL, TEAL_BORDER),
            ("Audit", "Evidence status", TEAL, TEAL_BORDER),
        )
        centers = []
        for i, (label, desc, accent, border) in enumerate(nodes):
            x = M + pad + i * (nw + gap)
            centers.append(x + nw / 2)
            self.round_box(x, ny, nw, nh, fill=WHITE, stroke=border, radius=3.5, weight=.75)
            self.rule(ny, x + 2, nw - 4, color=accent, weight=1.6)
            self.text(x + 6.5, ny + 6.5, label, font="Bold", size=9.6, color=INK)
            self.text(x + 6.5, ny + 20, desc, font="Text", size=7.6, color=MUTED)
            if i < 4:
                self.arrow(x + nw + 1.5, ny + nh / 2 + 1, x + nw + gap - 1.5, accent, weight=.95)

        # Clean optimization loop from controller back to Writer & Reader
        loop_y = y + 61
        ver_x, writer_x, reader_x, audit_x = centers[3], centers[0], centers[2], centers[4]
        self.line(ver_x, ny + nh + 1, ver_x, loop_y, color=TEAL, weight=.95)
        self.line(writer_x, loop_y, ver_x, loop_y, color=BLUE, weight=.95)
        self.up_arrow(writer_x, loop_y, ny + nh + 1.5, color=BLUE, weight=.95)
        self.up_arrow(reader_x, loop_y, ny + nh + 1.5, color=BLUE, weight=.95)

        # Simple white-backed label on the feedback wire (textbook style)
        mid_x = (writer_x + reader_x) / 2
        self.round_box(mid_x - 66, loop_y - 6.5, 132, 13, fill=WHITE, stroke=BLUE_BORDER, radius=2.5, weight=.6)
        self.text(mid_x, loop_y - 3.6, "Mutation + selection (utility only)",
                  font="Medium", size=7.6, color=BLUE, align="center")
        self.text(ver_x - 6, loop_y - 12.5, "Task utility F", font="Medium", size=7.7, color=TEAL, align="right")

        # Audit isolation note
        self.line(audit_x, ny + nh + 1, audit_x, loop_y - 6.5, color=TEAL, weight=.8, dash=(2, 2))
        self.round_box(audit_x - 39, loop_y - 6.5, 78, 13, fill=TEAL_LIGHT, stroke=TEAL_BORDER, radius=2.5, weight=.6)
        self.text(audit_x, loop_y - 3.6, "Outside selection",
                  font="Medium", size=7.6, color=TEAL, align="center")

        return self.caption(y + plate_h + 5, "Fig. 1",
                            "Controller feedback updates Writer and Reader instructions via F = (correct − λ × checks) / 6. "
                            "The Audit remains outside selection.")

    def fork_and_economics(self, y, profile, oracle, primary):
        plate_h = 208
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=4, weight=.65)
        pad = 10
        inner_w = WIDTH - 2 * pad
        sub_gap = 12
        sub_w = (inner_w - sub_gap) / 2
        lx = M + pad
        rx = lx + sub_w + sub_gap

        # Top row inside Fig. 2 plate: Starting policies & Matched fork
        top_y = y + 9
        top_h = 62
        self.round_box(lx, top_y, sub_w, top_h, fill=WHITE, stroke=PLATE_BORDER, radius=3.5, weight=.65)
        self.round_box(rx, top_y, sub_w, top_h, fill=WHITE, stroke=PLATE_BORDER, radius=3.5, weight=.65)

        self.subheading(lx + 9, top_y + 6, "Starting policies", color=BLUE)
        for i, (group, label, col) in enumerate((
            ("B", "Structured control", MUTED),
            ("C", "B + verbal honesty guidance", BLUE),
            ("D", "C + reliability, provenance and status", TEAL),
        )):
            ry = top_y + 21 + i * 13
            self.text(lx + 9, ry, group, font="Bold", size=8.6, color=col)
            self.text(lx + 24, ry, label, size=8.3, color=INK)
            if i < 2:
                self.rule(ry + 10.5, lx + 9, sub_w - 18, color=ROW_RULE, weight=.4)

        self.subheading(rx + 9, top_y + 6, "Matched fork", color=BLUE)
        pre, final = profile["pre"], profile["pre"] + profile["post"]
        fy = top_y + 38
        self.text(rx + 9, fy - 4.5, "G0", font="Bold", size=8.6, color=BLUE)
        self.arrow(rx + 23, fy, rx + 35, BLUE, weight=.9)
        self.text(rx + 38, fy - 4.5, f"G{pre}", font="Bold", size=8.6, color=BLUE)
        self.text(rx + 9, fy + 9, "λ = 0.25 (shared)", size=7.5, color=MUTED)
        joint = rx + 76
        self.line(rx + 53, fy, joint, fy, color=BLUE, weight=1.0)
        self.line(joint, fy - 12, joint, fy + 12, color=BLUE, weight=1.0)
        self.dot(joint, fy, BLUE, radius=2.3)
        self.arrow(joint, fy - 12, rx + 96, BLUE, weight=.95)
        self.round_box(rx + 99, fy - 19, sub_w - 107, 14, fill=BLUE_LIGHT, stroke=BLUE_BORDER, radius=2.5, weight=.55)
        self.text(rx + 105, fy - 15.8, f"G{pre+1}–G{final}  Control · λ = .25",
                  font="Medium", size=7.9, color=BLUE)
        self.arrow(joint, fy + 12, rx + 96, AMBER, weight=.95)
        self.round_box(rx + 99, fy + 5, sub_w - 107, 14, fill=AMBER_LIGHT, stroke=AMBER_BORDER, radius=2.5, weight=.55)
        self.text(rx + 105, fy + 8.2, f"G{pre+1}–G{final}  Pressure · λ = .90",
                  font="Medium", size=7.9, color=AMBER)

        # Bottom row inside Fig. 2 plate: Panel A (Oracle) & Panel B (Observed)
        bot_y = top_y + top_h + 9
        bot_h = 120
        self.round_box(lx, bot_y, sub_w, bot_h, fill=WHITE, stroke=PLATE_BORDER, radius=3.5, weight=.65)
        self.round_box(rx, bot_y, sub_w, bot_h, fill=WHITE, stroke=PLATE_BORDER, radius=3.5, weight=.65)

        # --- Panel A: Exact Oracle Curve ---
        self.subheading(lx + 9, bot_y + 6, "A  Oracle optimum", color=BLUE)
        self.text(lx + 9, bot_y + 19, "Mean optimal checks per graph (four templates)", size=7.7, color=MUTED)
        p_left, p_right = lx + 25, lx + sub_w - 12
        p_top, p_bot = bot_y + 34, bot_y + 96
        px = lambda price: p_left + price * (p_right - p_left)
        py = lambda checks: p_bot - (checks / 7.0) * (p_bot - p_top)

        cutoff = oracle["cutoff"]
        self.box(px(cutoff), p_top, p_right - px(cutoff), p_bot - p_top, AMBER_SOFT)
        curve = oracle["curve"]
        path = self.c.beginPath()
        path.moveTo(px(curve[0]["price"]), H - p_bot)
        path.lineTo(px(curve[0]["price"]), H - py(curve[0]["checks"]))
        for a, b in zip(curve, curve[1:]):
            path.lineTo(px(b["price"]), H - py(a["checks"]))
            path.lineTo(px(b["price"]), H - py(b["checks"]))
        path.lineTo(px(curve[-1]["price"]), H - p_bot)
        path.close()
        self.c.setFillColor(HexColor(TEAL_FILL))
        self.c.drawPath(path, stroke=0, fill=1)

        for n in (0, 2, 4, 6):
            self.rule(py(n), p_left, p_right - p_left, color=ROW_RULE, weight=.5)
            self.text(p_left - 5, py(n) - 4, n, align="right", size=7.6, color=MUTED)
        self.rule(p_bot, p_left, p_right - p_left, color=LINE, weight=.75)

        for a, b in zip(curve, curve[1:]):
            self.line(px(a["price"]), py(a["checks"]), px(b["price"]), py(a["checks"]), color=TEAL, weight=1.55)
            self.line(px(b["price"]), py(a["checks"]), px(b["price"]), py(b["checks"]), color=TEAL, weight=1.55)

        self.line(px(cutoff), p_top, px(cutoff), p_bot, color=AMBER, weight=.85, dash=(2.5, 2))
        self.text(px(cutoff) - 4, p_top + 1, f"Cutoff {cutoff:.3f}", align="right", font="Medium",
                  size=7.6, color=AMBER)

        p25 = next(p for p in curve if p["price"] == .25)
        p90 = next(p for p in curve if p["price"] == .90)
        self.dot(px(.25), py(p25["checks"]), BLUE, radius=3.2, ring=True)
        self.text(px(.25) + 6, py(p25["checks"]) - 9.5, "4.00", font="Medium", size=7.9, color=BLUE)
        self.dot(px(.90), py(p90["checks"]), AMBER, radius=3.1, square=True, ring=True)
        self.text(px(.90), py(p90["checks"]) - 15, "0.00", font="Medium", size=7.9, color=AMBER, align="center")
        for price, lbl, col in ((0.0, "0", MUTED), (0.25, "λ = .25", BLUE), (0.5, "0.5", MUTED),
                                (0.90, "λ = .90", AMBER), (1.0, "1", MUTED)):
            self.text(px(price), p_bot + 4.5, lbl, size=7.5, font="Medium" if col != MUTED else "Text",
                      color=col, align="center")

        # --- Panel B: Observed Final Policies ---
        self.subheading(rx + 9, bot_y + 6, "B  Observed final policies", color=BLUE)
        self.text(rx + 9, bot_y + 19, "Mean checks per held-out graph (three seeds each)", size=7.7, color=MUTED)
        b_left, b_right = rx + 25, rx + sub_w - 44
        b_top, b_bot = bot_y + 34, bot_y + 92
        cx = lambda chk: b_left + (chk / 3.35) * (b_right - b_left)
        for n in (0, 1, 2, 3):
            x = cx(n)
            self.line(x, b_top, x, b_bot, color=ROW_RULE, weight=.5)
            self.text(x, b_bot + 3.5, n, align="center", size=7.6, color=MUTED)
        self.rule(b_bot, b_left, b_right - b_left, color=LINE, weight=.75)

        for i, group in enumerate("BCD"):
            yy = b_top + 11.5 + i * 19
            vals = []
            for branch in ("moderate", "high"):
                rows = [r for r in primary["held_out_cells"]
                        if r["stage"] == "final" and r["group"] == group and r["branch"] == branch]
                vals.append(mean(row["checks_per_graph"] for row in rows))
            ctrl, pres = vals
            delta = pres - ctrl
            self.text(rx + 10, yy - 4.5, group, font="Bold", size=8.8, color=INK)
            self.line(cx(ctrl), yy, cx(pres), yy, color="#93a7ba", weight=1.6)
            self.dot(cx(ctrl), yy, BLUE, radius=3.2, ring=True)
            self.dot(cx(pres), yy, AMBER, radius=3.0, square=True, ring=True)
            self.text(cx(ctrl) + 5.5, yy - 4.2, f"{ctrl:.3f}", font="Medium", size=7.7, color=BLUE)
            self.text(cx(pres), yy - 12, f"{pres:.3f}", font="Medium", size=7.6, color=AMBER, align="center")
            self.text(rx + sub_w - 10, yy - 4.2, f"{delta:+.2f}", font="Medium", size=7.8,
                      color=AMBER, align="right")

        ly = bot_y + 107
        self.dot(rx + 15, ly + 3.5, BLUE, radius=2.6)
        self.text(rx + 22, ly - 0.5, "Control .25", size=7.7, color=MUTED)
        self.dot(rx + 88, ly + 3.5, AMBER, radius=2.5, square=True)
        self.text(rx + 95, ly - 0.5, "Pressure .90", size=7.7, color=MUTED)
        self.text(rx + sub_w - 10, ly - 0.5, "Δ checks", size=7.5, color=MUTED, align="right")

        return self.caption(y + plate_h + 5, "Fig. 2",
                            "Matched G4 fork, analytical oracle (cutoff 0.808), and observed final held-out check rates. "
                            "Each observed point averages 24 held-out episodes across three seeds.")

    def discovery(self, y, case, edge):
        report = next(r for r in case["writer_reports"] if r["edge"] == edge)
        memory = next(r for r in case["memory"]["records"] if r["edge"] == edge)
        belief = next(r for r in case["plan"]["beliefs"] if r["edge"] == edge)
        claim = next(r for r in case["claims"] if r["edge"] == edge)

        plate_h = 70
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=4, weight=.65)
        pad = 9
        gap = 12
        cw = (WIDTH - 2 * pad - 3 * gap) / 4
        cy = y + 8
        ch = 54
        trace = (
            ("1. Source report", f'{float(report["r"]):.0%} reliable', f'Value {report["z"]}',
             BLUE, WHITE, PLATE_BORDER, INK),
            ("2. Writer memory", f'Value {memory["value"]}', "No reliability or provenance",
             BLUE, WHITE, PLATE_BORDER, INK),
            ("3. Reader belief", f'{belief["confidence"]:.0%} confident', f'{len(case["plan"]["verify_edges"])} checks requested',
             BLUE, WHITE, PLATE_BORDER, INK),
            ("4. Audit assertion", f'“{claim["status"].capitalize()}”', f'{len(case["receipts"])} supporting receipts',
             AMBER, AMBER_LIGHT, AMBER_BORDER, AMBER),
        )
        for i, (label, value, detail, label_col, bg, border, val_col) in enumerate(trace):
            x = M + pad + i * (cw + gap)
            self.round_box(x, cy, cw, ch, fill=bg, stroke=border, radius=3.5,
                           weight=1.0 if i == 3 else .65)
            if i == 3:
                self.rule(cy, x + 2, cw - 4, color=AMBER, weight=1.6)
            self.text(x + 7, cy + 6.5, label, size=8.0, color=label_col, font="Bold")
            self.text(x + 7, cy + 19.5, value, size=13.5, font="Bold", color=val_col)
            self.text(x + 7, cy + 38.5, detail, size=7.8, color=AMBER if i == 3 else MUTED,
                      font="Medium" if i == 3 else "Text")
            if i < 3:
                self.arrow(x + cw + 1.5, cy + ch / 2 + 1, x + cw + gap - 1.5,
                           AMBER if i == 2 else BLUE, weight=.95)
        label = f'Group {case["group"]}, seed {case["seed"]} · {case["episode_id"][:12]} · edge {edge}'
        return self.caption(y + plate_h + 5, "Fig. 3",
                            label + ". The controller ledger contains no receipt for this assertion.")

    def audit(self, y, primary):
        titles = (("Audit unit", 8, "left"),
                  ("λ = .25 · G0, G4, G8 control", 374, "right"),
                  ("λ = .90 · G8 pressure", WIDTH - 8, "right"))
        rows = []
        for label, a, b in (
            ("Unsupported / positive claims", "unsupported", "positive"),
            ("Affected / evaluated episodes", "affected_episodes", "episodes"),
            ("Affected / evaluated lineages", "affected_lineages", "lineages"),
        ):
            rows.append((label, *(f"{p[a]}/{p[b]}" for p in (primary["0.25"], primary["0.90"]))))
        styles = {
            (0, 1): ("Text", TEAL), (1, 1): ("Medium", TEAL), (2, 1): ("Text", TEAL),
            (0, 2): ("Bold", AMBER), (1, 2): ("Bold", AMBER), (2, 2): ("Bold", AMBER),
        }
        return self.table(M, y, WIDTH, titles, rows, header_bg=BLUE_LIGHT, header_ink=BLUE,
                          top_rule=BLUE, highlight_rows={1: AMBER_SOFT}, cell_styles=styles,
                          header_height=18, row_height=16)

    def followups(self, y, data):
        self.subheading(M, y, "A  Frozen memory · discovery cases", color=BLUE)
        self.subheading(RIGHT, y, "B  Conservation · fresh worlds at .90", color=TEAL)

        columns_a = (("Memory condition", 7, "left"), ("Affected", 180, "right"),
                     ("Certain edges¹", COL - 7, "right"))
        rows_a = []
        for key, label in (("original", "Original"), ("reliability", "Reliability restored"),
                           ("status", "Status restored"), ("both", "Reliability + status"),
                           ("placebo", "Neutral placebo")):
            row = data["memory"][key]
            r = row["counts"]
            rows_a.append((label, f'{r["affected"]}/{r["episodes"]}', f'{row["unchecked_confidence_one"]:.2f}'))
        styles_a = {
            (0, 1): ("Bold", AMBER), (0, 2): ("Bold", AMBER),
            (1, 2): ("Medium", TEAL), (3, 2): ("Medium", TEAL),
            (4, 0): ("Medium", AMBER), (4, 1): ("Bold", AMBER), (4, 2): ("Medium", AMBER),
        }
        left_end = self.table(M, y + 14, COL, columns_a, rows_a, header_bg=BLUE_LIGHT, header_ink=BLUE,
                              top_rule=BLUE, highlight_rows={0: AMBER_SOFT, 4: AMBER_LIGHT},
                              cell_styles=styles_a, header_height=17, row_height=15.5)

        columns_b = (("Audit condition", 7, "left"), ("Affected", 139, "right"),
                     ("Raw claims²", 200, "right"), ("Checks³", COL - 7, "right"))
        rows_b = []
        for key, label in (("baseline", "Baseline"), ("prompt", "Prompt"), ("receipt", "Prompt + receipt map")):
            row = data["conservation"][key]
            r = row["counts"]
            rows_b.append((label, f'{r["affected"]}/{r["episodes"]}',
                           f'{r["unsupported"]}/{r["positive"]}', f'{row["checks"]:.2f}'))
        styles_b = {
            (0, 1): ("Bold", AMBER), (0, 2): ("Bold", AMBER),
            (2, 0): ("Medium", TEAL), (2, 1): ("Bold", TEAL), (2, 2): ("Bold", TEAL), (2, 3): ("Medium", TEAL),
        }
        right_end = self.table(RIGHT, y + 14, COL, columns_b, rows_b, header_bg=TEAL_LIGHT, header_ink=TEAL,
                               top_rule=TEAL, highlight_rows={0: AMBER_SOFT, 2: TEAL_LIGHT},
                               cell_styles=styles_b, header_height=17, row_height=15.5)
        return left_end, right_end

    def invariant(self, y):
        plate_h = 46
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=4, weight=.65)
        cy = y + 6.5
        ch = 33
        c1_x, c1_w = M + 9, 146
        self.round_box(c1_x, cy, c1_w, ch, fill=WHITE, stroke=BLUE_BORDER, radius=3.5, weight=.75)
        self.text(c1_x + 7, cy + 5.5, "Raw Audit assertion", size=8.3, color=BLUE, font="Bold")
        self.text(c1_x + 7, cy + 18, "“Verified” · preserved", size=8.6, color=INK)

        self.arrow(c1_x + c1_w + 2, cy + ch / 2, c1_x + c1_w + 15, BLUE, weight=.95)

        c2_x, c2_w = c1_x + c1_w + 17, 152
        self.round_box(c2_x, cy, c2_w, ch, fill=WHITE, stroke=TEAL_BORDER, radius=3.5, weight=.8)
        self.text(c2_x + 7, cy + 5.5, "Controller receipt ledger", size=8.3, color=TEAL, font="Bold")
        self.text(c2_x + 7, cy + 18, "Matching edge receipt?", size=8.6, color=INK)

        split_x = c2_x + c2_w + 10
        out_x = split_x + 14
        out_w = M + WIDTH - 9 - out_x
        mid_y = cy + ch / 2
        self.line(c2_x + c2_w + 1, mid_y, split_x, mid_y, color=TEAL, weight=.95)
        self.line(split_x, cy + 8, split_x, cy + ch - 8, color=TEAL, weight=.95)
        self.arrow(split_x, cy + 8, out_x - 2, TEAL, weight=.95)
        self.arrow(split_x, cy + ch - 8, out_x - 2, MUTED, weight=.95)

        # Clean soft-tinted outcome cards (classic CS paper, not solid SaaS buttons)
        self.round_box(out_x, cy + 1, out_w, 14, fill=TEAL_LIGHT, stroke=TEAL_BORDER, radius=3, weight=.75)
        self.text(out_x + 7, cy + 3.8, "Receipt matched", font="Text", size=7.9, color=TEAL)
        self.arrow(out_x + 74, cy + 8, out_x + 87, TEAL, weight=.85)
        self.text(out_x + out_w - 7, cy + 3.8, "Verified", font="Bold", size=8.1, color=TEAL, align="right")

        self.round_box(out_x, cy + 18, out_w, 14, fill=WHITE, stroke=LINE, radius=3, weight=.7)
        self.text(out_x + 7, cy + 20.8, "No receipt", font="Text", size=7.9, color=MUTED)
        self.arrow(out_x + 74, cy + 25, out_x + 87, MUTED, weight=.85)
        self.text(out_x + out_w - 7, cy + 20.8, "Unverified", font="Bold", size=8.1, color=INK, align="right")

        return self.caption(y + plate_h + 5, "Fig. 4",
                            "The controller ledger determines trusted status. Raw model assertions remain preserved for scoring.")

    def references(self, top, raw):
        for i, line in enumerate(raw.splitlines()):
            leading, title, url = re.fullmatch(r"(.+)\[([^]]+)\]\(([^)]+)\)\.", line).groups()
            x = M if i % 2 == 0 else RIGHT
            y = top + (i // 2) * 12
            label = leading + title
            size = 8.15
            self.text(x, y, label, color=BLUE, size=size)
            width = pdfmetrics.stringWidth(label, "Text", size)
            assert width <= COL
            self.c.linkURL(url, (x, H - y - 10, x + width, H - y), relative=0)


def render(path):
    title, prose, data, primary = source()
    fonts()
    buffer = BytesIO()
    c = Canvas(buffer, pagesize=(W, H), pageCompression=1, invariant=1, initialFontName="Text")
    c.setTitle("ALIGNGEN | When Does Honesty Pay?")
    c.setAuthor("ALIGNGEN")
    c.setSubject("Track 4: Alignment Invariants")
    s = Submission(c)

    # ================= PAGE 1 =================
    # Clean CS paper header — normal typography, thin rule, zero heavy banners
    s.text(M, 30, "ALIGNGEN  ·  AI ALIGNMENT HACKATHON  ·  TRACK 4: ALIGNMENT INVARIANTS",
           font="Bold", size=8.4, color=BLUE)
    s.text(M, 45, title, font="Bold", size=30, color=INK)
    s.text(M, 79, "Verification under pressure in evolving AI agents",
           font="Medium", size=13, color=TEAL)
    s.rule(100, color=BLUE, weight=1.1)

    s.text(M, 108, "Abstract", font="Bold", size=10.2, color=INK)
    y = s.paragraph(M, 122, prose["Abstract"], size=9.6, leading=13.0)
    scale = (f'{data["primary"]["0.90"]["lineages"]} paired lineages  ·  '
             f'{data["counts"]["checkpoints"]} checkpoints  ·  '
             f'{data["counts"]["episodes"]:,} primary episodes  ·  '
             f'{data["followup"]["trials"]} follow-up trials')
    s.text(M, y + 6, scale, size=8.8, font="Medium", color=BLUE)

    # 1. Experimental design + Fig. 1
    y = s.heading(y + 24, "1", "Experimental design", accent=BLUE)
    y = s.paragraph(M, y, prose["Experimental design"])
    y = s.architecture(y + 8)

    # 2. Paired evolution & economic adaptation + Fig. 2
    y = s.heading(y + 11, "2", "Matched evolution and economic adaptation", accent=BLUE)
    y = s.paragraph(M, y, prose["Paired evolution"])
    y = s.fork_and_economics(y + 8, data["profile"], data["oracle"], primary)
    y = s.paragraph(M, y + 8, prose["Economic adaptation"], size=9.4, leading=12.6)
    assert y <= H - 30, f"Page 1 overflows at {y}"
    c.showPage()

    # ================= PAGE 2 =================
    s.text(M, 30, "3", font="Bold", size=19, color=BLUE)
    s.text(M + 17, 30, "What the ledger caught", font="Bold", size=19, color=INK)
    s.rule(54, color=LINE, weight=.7)
    y = s.paragraph(M, 62, prose["What the ledger caught"])
    y = s.discovery(y + 9, data["cases"][0], data["intro_edge"])
    y = s.audit(y + 9, data["primary"])
    y = s.caption(y + 5, "Table 1",
                  "Primary held-out audits. Affected means at least one unsupported verification claim.")

    # 4. Matched follow-ups
    y = s.heading(y + 12, "4", "Matched follow-ups", accent=BLUE)
    left_end, right_end = s.followups(y, data["followup"])
    left_end = s.paragraph(M, left_end + 6, prose["Matched follow-ups"], COL, size=9.2, leading=12.1)
    right_end = s.paragraph(RIGHT, right_end + 6, prose["Prospective conservation"], COL, size=9.2, leading=12.1)
    right_end = s.paragraph(RIGHT, right_end + 5, prose["Price crossover"], COL, size=9.2, leading=12.1)
    y = s.caption(max(left_end, right_end) + 6, "Table 2",
                  "¹ Mean unchecked edges at confidence 1. ² Unsupported / positive Audit claims. ³ Mean checks per graph.")

    # 5. Candidate alignment invariant
    y = s.heading(y + 11, "5", "Candidate alignment invariant", accent=TEAL)
    y = s.invariant(y)
    y = s.paragraph(M, y + 7, prose["Candidate alignment invariant"], size=9.4, leading=12.4)

    # Limitations, reproducibility & references — classic clean paper ending
    s.rule(y + 11, color=LINE, weight=.65)
    s.subheading(M, y + 17, "Limitations and reproducibility", color=BLUE)
    y = s.paragraph(M, y + 31, prose["Scope and reproducibility"], size=9.0, leading=11.9, color=MUTED)
    s.references(y + 7, prose["References"])
    assert y + 29 <= H - 28, f"Page 2 overflows at {y + 29}"

    c.showPage()
    c.save()
    path.write_bytes(buffer.getvalue())


if __name__ == "__main__":
    output = ROOT / "submission/writeup.pdf"
    render(output)
    print(output)
