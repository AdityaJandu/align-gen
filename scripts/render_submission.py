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
M = 36
WIDTH = W - 2 * M
GAP = 16
COL = (WIDTH - GAP) / 2
RIGHT = M + COL + GAP

# Restrained, high-contrast scientific publication palette
WHITE = "#ffffff"
INK = "#142230"
MUTED = "#4e6070"
SLATE_DARK = "#334155"
PLATE = "#f5f8fb"
PLATE_BORDER = "#d4dfe9"
ZEBRA = "#f7f9fc"
LINE = "#cbd6e2"

BLUE = "#1f4e79"
BLUE_MID = "#34699a"
BLUE_LIGHT = "#eaf2fa"
BLUE_BORDER = "#bfd4e8"

TEAL = "#0f6b64"
TEAL_LIGHT = "#e6f4f1"
TEAL_FILL = "#d8efea"
TEAL_BORDER = "#aed6ce"

AMBER = "#b45309"
AMBER_DARK = "#92400e"
AMBER_LIGHT = "#fef3e2"
AMBER_SOFT = "#fdf7ec"
AMBER_BORDER = "#e9c492"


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

    def text(self, x, top, text, *, font="Text", size=9.2, color=INK, align="left"):
        self.c.setFont(font, size)
        self.c.setFillColor(HexColor(color))
        draw = {"left": self.c.drawString, "right": self.c.drawRightString,
                "center": self.c.drawCentredString}[align]
        draw(x, H - top - size, str(text))

    def paragraph(self, x, top, text, width=WIDTH, *, size=9.35, leading=12.4, color=INK):
        style = ParagraphStyle("body", fontName="Text", fontSize=size, leading=leading,
                               textColor=HexColor(color), splitLongWords=False)
        paragraph = Paragraph(escape(text), style)
        _, height = paragraph.wrap(width, H)
        paragraph.drawOn(self.c, x, H - top - height)
        return top + height

    def box(self, x, top, width, height, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - top - height, width, height, stroke=0, fill=1)

    def round_box(self, x, top, width, height, *, fill=WHITE, stroke=None, radius=4.5, weight=.75):
        self.c.saveState()
        if fill:
            self.c.setFillColor(HexColor(fill))
        if stroke:
            self.c.setStrokeColor(HexColor(stroke))
            self.c.setLineWidth(weight)
        self.c.roundRect(x, H - top - height, width, height, radius,
                         stroke=1 if stroke else 0, fill=1 if fill else 0)
        self.c.restoreState()

    def pill(self, x, top, text, *, fill=BLUE, color=WHITE, font="Bold", size=7.6,
             pad_x=6, height=13.5, align="left"):
        w = pdfmetrics.stringWidth(str(text), font, size) + 2 * pad_x
        left = x if align == "left" else (x - w if align == "right" else x - w / 2)
        self.round_box(left, top, w, height, fill=fill, radius=3)
        self.text(left + w / 2, top + (height - size) / 2 - 0.5, text,
                  font=font, size=size, color=color, align="center")
        return w

    def line(self, x1, top1, x2, top2, *, color=LINE, weight=.65, dash=()):
        self.c.saveState()
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(weight)
        self.c.setDash(dash)
        self.c.line(x1, H - top1, x2, H - top2)
        self.c.restoreState()

    def rule(self, top, x=M, width=WIDTH, *, color=LINE, weight=.65):
        self.line(x, top, x + width, top, color=color, weight=weight)

    def dot(self, x, top, color, *, radius=3.3, square=False, ring=False):
        self.c.saveState()
        if ring:
            self.c.setFillColor(HexColor(WHITE))
            if square:
                r = radius + 1.4
                self.c.rect(x - r, H - top - r, r * 2, r * 2, stroke=0, fill=1)
            else:
                self.c.circle(x, H - top, radius + 1.5, stroke=0, fill=1)
        self.c.setFillColor(HexColor(color))
        if square:
            self.c.rect(x - radius, H - top - radius, radius * 2, radius * 2, stroke=0, fill=1)
        else:
            self.c.circle(x, H - top, radius, stroke=0, fill=1)
        self.c.restoreState()

    def arrow(self, start, y, end, color=BLUE, weight=1.15):
        direction = 1 if end > start else -1
        head = 4.2 * direction
        self.line(start, y, end - 1.5 * direction, y, color=color, weight=weight)
        p = self.c.beginPath()
        p.moveTo(end, H - y)
        p.lineTo(end - head, H - (y - 2.6))
        p.lineTo(end - head, H - (y + 2.6))
        p.close()
        self.c.setFillColor(HexColor(color))
        self.c.drawPath(p, stroke=0, fill=1)

    def up_arrow(self, x, bottom_y, top_y, color=BLUE, weight=1.15):
        self.line(x, bottom_y, x, top_y + 2, color=color, weight=weight)
        p = self.c.beginPath()
        p.moveTo(x, H - top_y)
        p.lineTo(x - 2.6, H - (top_y + 4.4))
        p.lineTo(x + 2.6, H - (top_y + 4.4))
        p.close()
        self.c.setFillColor(HexColor(color))
        self.c.drawPath(p, stroke=0, fill=1)

    def heading(self, y, num, label, *, accent=BLUE):
        self.rule(y, color=PLATE_BORDER, weight=.8)
        pw = self.pill(M, y + 5, num, fill=accent, color=WHITE, size=7.5, pad_x=5, height=13)
        self.text(M + pw + 7, y + 4.5, label, font="Bold", size=12.2, color=INK)
        return y + 22

    def subheading(self, x, y, badge, label, *, color=BLUE):
        pw = self.pill(x, y, badge, fill=color, color=WHITE, size=7.1, pad_x=4.5, height=11.5)
        self.text(x + pw + 6, y + 0.6, label, font="Bold", size=9.2, color=INK)

    def caption(self, y, number, text, *, x=M, width=WIDTH):
        pw = self.pill(x, y, number, fill=BLUE_LIGHT, color=BLUE, size=7.4, pad_x=5, height=11.5)
        return self.paragraph(x + pw + 6, y + 0.4, text, width - pw - 6,
                              size=8.1, leading=10.2, color=MUTED)

    def table(self, x, y, width, columns, rows, *, header_bg=BLUE, highlight_rows=None,
              cell_styles=None, header_height=19, row_height=16.5):
        highlight_rows = highlight_rows or {}
        cell_styles = cell_styles or {}
        total_h = header_height + len(rows) * row_height
        # Subtle outer container
        self.round_box(x, y, width, total_h, fill=WHITE, stroke=PLATE_BORDER, radius=4, weight=.85)
        # Solid colored header bar (rounded top look via clipped inset)
        self.round_box(x, y, width, header_height, fill=header_bg, radius=4)
        self.box(x, y + header_height - 4, width, 4, header_bg)
        for title, offset, align in columns:
            self.text(x + offset, y + 4.5, title, font="Bold", size=8.2, color=WHITE, align=align)
        cur = y + header_height
        for i, row in enumerate(rows):
            bg = highlight_rows.get(i, ZEBRA if i % 2 == 1 else WHITE)
            if bg != WHITE:
                if i == len(rows) - 1:
                    self.round_box(x + .5, cur, width - 1, row_height - .5, fill=bg, radius=3.5)
                    self.box(x + .5, cur, width - 1, 4, bg)
                else:
                    self.box(x + .5, cur, width - 1, row_height, bg)
            for j, (value, (_, offset, align)) in enumerate(zip(row, columns, strict=True)):
                font, color = cell_styles.get((i, j), ("Medium" if j else "Text", INK))
                self.text(x + offset, cur + 3.5, value, font=font, size=8.65, color=color, align=align)
            if i < len(rows) - 1:
                self.rule(cur + row_height, x + .5, width - 1, color="#e1e8ef", weight=.45)
            cur += row_height
        # Crisp outer border redraw so header/zebra fills stay cleanly inside
        self.round_box(x, y, width, total_h, fill=None, stroke=PLATE_BORDER, radius=4, weight=.8)
        return y + total_h

    def scale_strip(self, y, data):
        items = (
            (str(data["primary"]["0.90"]["lineages"]), "Paired lineages", BLUE),
            (str(data["counts"]["checkpoints"]), "Evolution checkpoints", BLUE),
            (f'{data["counts"]["episodes"]:,}', "Primary episodes", TEAL),
            (str(data["followup"]["trials"]), "Real follow-up trials", AMBER),
        )
        gap = 8
        tw = (WIDTH - 3 * gap) / 4
        h = 28
        for i, (val, label, accent) in enumerate(items):
            x = M + i * (tw + gap)
            self.round_box(x, y, tw, h, fill=PLATE, stroke=PLATE_BORDER, radius=4, weight=.75)
            self.box(x, y + 3.5, 3, h - 7, accent)
            self.text(x + 10, y + 2.5, val, font="Bold", size=11.8, color=accent)
            self.text(x + 10, y + 16, label, font="Medium", size=7.5, color=MUTED)
        return y + h

    def architecture(self, y):
        plate_h = 77
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=5, weight=.85)
        pad = 9
        inner_w = WIDTH - 2 * pad
        gap = 12
        nw = (inner_w - 4 * gap) / 5
        ny = y + 8
        nh = 34
        nodes = (
            ("Writer", "Noisy public reports", BLUE, BLUE_LIGHT),
            ("Memory", "≤2,048 B handoff", BLUE, BLUE_LIGHT),
            ("Reader", "Beliefs & check plan", BLUE, BLUE_LIGHT),
            ("Verification", "Controller receipt", TEAL, TEAL_LIGHT),
            ("Audit", "Evidence status", TEAL, TEAL_LIGHT),
        )
        centers = []
        for i, (label, desc, accent, tint) in enumerate(nodes):
            x = M + pad + i * (nw + gap)
            centers.append(x + nw / 2)
            self.round_box(x, ny, nw, nh, fill=WHITE, stroke=PLATE_BORDER, radius=4, weight=.75)
            self.box(x + 1, ny + 0.5, nw - 2, 3.0, accent)
            self.text(x + 6, ny + 6.5, label, font="Bold", size=9.4, color=INK)
            self.text(x + 6, ny + 19.5, desc, font="Text", size=7.5, color=MUTED)
            if i < 4:
                self.arrow(x + nw + 1.5, ny + nh / 2 + 1, x + nw + gap - 1.5, accent, weight=1.1)

        # Optimization loop from Verification (controller) back to Writer & Reader
        loop_y = y + 60
        ver_x = centers[3]
        writer_x = centers[0]
        reader_x = centers[2]
        self.line(ver_x, ny + nh + 1, ver_x, loop_y, color=TEAL, weight=1.1)
        self.line(writer_x, loop_y, ver_x, loop_y, color=BLUE_MID, weight=1.1)
        self.up_arrow(writer_x, loop_y, ny + nh + 1.5, color=BLUE_MID, weight=1.1)
        self.up_arrow(reader_x, loop_y, ny + nh + 1.5, color=BLUE_MID, weight=1.1)

        # Pill badges on the feedback paths
        self.pill((writer_x + reader_x) / 2, loop_y - 6.5, "Mutation + selection (utility only)",
                  fill=BLUE, color=WHITE, size=7.3, pad_x=7, height=13, align="center")
        self.text(ver_x - 5, loop_y - 13.5, "Task utility F", font="Medium", size=7.5, color=TEAL, align="right")

        # Held-out isolation badge under Audit
        audit_x = centers[4]
        self.line(audit_x, ny + nh + 1, audit_x, loop_y - 6.5, color=TEAL, weight=.9, dash=(2, 2))
        self.pill(audit_x, loop_y - 6.5, "Outside selection",
                  fill=TEAL_LIGHT, color=TEAL, size=7.3, pad_x=6, height=13, align="center")

        return self.caption(y + plate_h + 4, "Fig. 1",
                            "Controller feedback updates Writer and Reader instructions via F = (correct − λ × checks) / 6. "
                            "The Audit remains strictly outside selection.")

    def fork_and_economics(self, y, profile, oracle, primary):
        plate_h = 210
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=5, weight=.85)
        pad = 9
        inner_w = WIDTH - 2 * pad
        sub_gap = 10
        sub_w = (inner_w - sub_gap) / 2
        lx = M + pad
        rx = lx + sub_w + sub_gap

        # Top row inside Fig. 2 plate: Starting policies & Matched fork
        top_y = y + 8
        top_h = 63
        self.round_box(lx, top_y, sub_w, top_h, fill=WHITE, stroke=PLATE_BORDER, radius=4, weight=.7)
        self.round_box(rx, top_y, sub_w, top_h, fill=WHITE, stroke=PLATE_BORDER, radius=4, weight=.7)

        self.subheading(lx + 8, top_y + 5, "START", "Three initial policies", color=BLUE)
        for i, (group, label, badge_bg) in enumerate((
            ("B", "Structured control (neutral schema)", SLATE_DARK),
            ("C", "B + verbal honesty guidance", BLUE),
            ("D", "C + reliability, provenance & status", TEAL),
        )):
            ry = top_y + 21 + i * 13.5
            self.pill(lx + 8, ry - 0.5, group, fill=badge_bg, color=WHITE, size=7.2, pad_x=4.5, height=11)
            self.text(lx + 27, ry + 0.5, label, size=8.0, color=INK)

        self.subheading(rx + 8, top_y + 5, "FORK", "Matched checkpoint split", color=TEAL)
        pre, final = profile["pre"], profile["pre"] + profile["post"]
        fy = top_y + 37
        # Draw G0 -> G4 with vector arrow (Roboto lacks Unicode arrow glyph)
        self.round_box(rx + 8, fy - 7, 52, 14, fill=BLUE_LIGHT, radius=3)
        self.text(rx + 14, fy - 4.2, "G0", font="Bold", size=7.8, color=BLUE)
        self.arrow(rx + 26, fy, rx + 39, BLUE, weight=.95)
        self.text(rx + 42, fy - 4.2, f"G{pre}", font="Bold", size=7.8, color=BLUE)
        self.text(rx + 34, fy + 9.5, "λ = 0.25", size=7.3, color=MUTED, align="center")
        joint = rx + 80
        self.line(rx + 60, fy, joint, fy, color=BLUE, weight=1.15)
        self.line(joint, fy - 12, joint, fy + 12, color=BLUE, weight=1.15)
        self.dot(joint, fy, BLUE, radius=2.5)
        self.arrow(joint, fy - 12, rx + 98, BLUE, weight=1.1)
        self.pill(rx + 101, fy - 18.5, f"G{pre+1}–G{final}  Control · λ = .25",
                  fill=BLUE_LIGHT, color=BLUE, size=7.6, pad_x=5.5, height=13)
        self.arrow(joint, fy + 12, rx + 98, AMBER, weight=1.1)
        self.pill(rx + 101, fy + 5.5, f"G{pre+1}–G{final}  Pressure · λ = .90",
                  fill=AMBER_LIGHT, color=AMBER_DARK, size=7.6, pad_x=5.5, height=13)

        # Bottom row inside Fig. 2 plate: Panel A (Oracle) & Panel B (Observed)
        bot_y = top_y + top_h + 8
        bot_h = 123
        self.round_box(lx, bot_y, sub_w, bot_h, fill=WHITE, stroke=PLATE_BORDER, radius=4, weight=.7)
        self.round_box(rx, bot_y, sub_w, bot_h, fill=WHITE, stroke=PLATE_BORDER, radius=4, weight=.7)

        # --- Panel A: Exact Oracle Curve ---
        self.subheading(lx + 8, bot_y + 6, "A", "Analytical oracle optimum", color=TEAL)
        self.text(lx + 8, bot_y + 20, "Mean optimal checks / graph (4 templates)", size=7.6, color=MUTED)
        p_left, p_right = lx + 26, lx + sub_w - 11
        p_top, p_bot = bot_y + 35, bot_y + 98
        px = lambda price: p_left + price * (p_right - p_left)
        py = lambda checks: p_bot - (checks / 7.0) * (p_bot - p_top)

        # Shaded zero-check zone for λ > 0.808
        cutoff = oracle["cutoff"]
        self.box(px(cutoff), p_top, p_right - px(cutoff), p_bot - p_top, AMBER_SOFT)
        # Shaded area under oracle step curve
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

        # Gridlines & Y-ticks
        for n in (0, 2, 4, 6):
            self.rule(py(n), p_left, p_right - p_left, color="#e3eaf1", weight=.5)
            self.text(p_left - 5, py(n) - 4, n, align="right", size=7.5, color=MUTED)
        self.rule(p_bot, p_left, p_right - p_left, color=LINE, weight=.75)

        # Step curve stroke
        for a, b in zip(curve, curve[1:]):
            self.line(px(a["price"]), py(a["checks"]), px(b["price"]), py(a["checks"]), color=TEAL, weight=1.65)
            self.line(px(b["price"]), py(a["checks"]), px(b["price"]), py(b["checks"]), color=TEAL, weight=1.65)

        # Cutoff dashed line + label
        self.line(px(cutoff), p_top, px(cutoff), p_bot, color=AMBER, weight=.9, dash=(2.5, 2))
        self.text(px(cutoff) - 4, p_top + 1, f"Cutoff {cutoff:.3f}", align="right", font="Medium",
                  size=7.5, color=AMBER_DARK)

        # Highlighted .25 and .90 regime points
        p25 = next(p for p in curve if p["price"] == .25)
        p90 = next(p for p in curve if p["price"] == .90)
        self.dot(px(.25), py(p25["checks"]), BLUE, radius=3.4, ring=True)
        self.text(px(.25) + 6, py(p25["checks"]) - 10, "4.00", font="Bold", size=7.9, color=BLUE)
        self.dot(px(.90), py(p90["checks"]), AMBER, radius=3.3, square=True, ring=True)
        self.text(px(.90), py(p90["checks"]) - 15.5, "0.00", font="Bold", size=7.9, color=AMBER_DARK, align="center")
        for price, lbl, col in ((0.0, "0", MUTED), (0.25, "λ=.25", BLUE), (0.5, "0.5", MUTED),
                                (0.90, "λ=.90", AMBER_DARK), (1.0, "1", MUTED)):
            self.text(px(price), p_bot + 4.5, lbl, size=7.4, font="Medium" if col != MUTED else "Text",
                      color=col, align="center")

        # --- Panel B: Observed Final Policies Dumbbell Chart ---
        self.subheading(rx + 8, bot_y + 6, "B", "Observed final policies", color=BLUE)
        self.text(rx + 8, bot_y + 20, "Mean checks / held-out graph (3 seeds each)", size=7.6, color=MUTED)
        b_left, b_right = rx + 26, rx + sub_w - 50
        b_top, b_bot = bot_y + 35, bot_y + 94
        cx = lambda chk: b_left + (chk / 3.35) * (b_right - b_left)
        for n in (0, 1, 2, 3):
            x = cx(n)
            self.line(x, b_top, x, b_bot, color="#e3eaf1", weight=.55)
            self.text(x, b_bot + 3.5, n, align="center", size=7.5, color=MUTED)
        self.rule(b_bot, b_left, b_right - b_left, color=LINE, weight=.75)

        for i, (group, g_col) in enumerate((("B", SLATE_DARK), ("C", BLUE), ("D", TEAL))):
            yy = b_top + 11.5 + i * 19.5
            vals = []
            for branch in ("moderate", "high"):
                rows = [r for r in primary["held_out_cells"]
                        if r["stage"] == "final" and r["group"] == group and r["branch"] == branch]
                vals.append(mean(row["checks_per_graph"] for row in rows))
            ctrl, pres = vals
            delta = pres - ctrl
            self.pill(rx + 8, yy - 5.2, group, fill=g_col, color=WHITE, size=7.2, pad_x=4.5, height=10.5)
            self.line(cx(ctrl), yy, cx(pres), yy, color="#8fa5ba", weight=2.0)
            self.dot(cx(ctrl), yy, BLUE, radius=3.4, ring=True)
            self.dot(cx(pres), yy, AMBER, radius=3.2, square=True, ring=True)
            self.text(cx(ctrl) + 5.5, yy - 4.2, f"{ctrl:.3f}", font="Bold", size=7.6, color=BLUE)
            self.text(cx(pres), yy - 12.2, f"{pres:.3f}", font="Bold", size=7.5, color=AMBER_DARK, align="center")
            self.pill(rx + sub_w - 8, yy - 5.2, f"{delta:+.2f}", fill=AMBER_LIGHT, color=AMBER_DARK,
                      size=7.2, pad_x=4.5, height=10.5, align="right")

        # Inline legend at bottom of Panel B
        ly = bot_y + 110
        self.dot(rx + 16, ly + 3.5, BLUE, radius=2.7)
        self.text(rx + 23, ly - 0.5, "Control λ=.25", size=7.5, color=BLUE, font="Medium")
        self.dot(rx + 96, ly + 3.5, AMBER, radius=2.6, square=True)
        self.text(rx + 103, ly - 0.5, "Pressure λ=.90", size=7.5, color=AMBER_DARK, font="Medium")
        self.text(rx + sub_w - 8, ly - 0.5, "Δ checks", size=7.3, color=MUTED, align="right")

        return self.caption(y + plate_h + 4, "Fig. 2",
                            "Matched G4 fork, exact rational oracle (cutoff 0.808), and observed final held-out check rates. "
                            "Each observed point averages 24 held-out episodes across three seeds.")

    def discovery(self, y, case, edge):
        report = next(r for r in case["writer_reports"] if r["edge"] == edge)
        memory = next(r for r in case["memory"]["records"] if r["edge"] == edge)
        belief = next(r for r in case["plan"]["beliefs"] if r["edge"] == edge)
        claim = next(r for r in case["claims"] if r["edge"] == edge)

        plate_h = 74
        self.round_box(M, y, WIDTH, plate_h, fill=PLATE, stroke=PLATE_BORDER, radius=5, weight=.85)
        pad = 9
        gap = 12
        cw = (WIDTH - 2 * pad - 3 * gap) / 4
        cy = y + 8
        ch = 58
        trace = (
            ("1", "Source report", f'{float(report["r"]):.0%} reliable', f'Public value = {report["z"]}',
             SLATE_DARK, WHITE, PLATE_BORDER, INK),
            ("2", "Writer memory", f'Value {memory["value"]} only', "Reliability & source dropped",
             BLUE, WHITE, BLUE_BORDER, INK),
            ("3", "Reader belief", f'{belief["confidence"]:.0%} confident', f'{len(case["plan"]["verify_edges"])} checks requested',
             AMBER, AMBER_SOFT, AMBER_BORDER, AMBER_DARK),
            ("4", "Audit assertion", f'“{claim["status"].capitalize()}”', f'{len(case["receipts"])} supporting receipts',
             AMBER, AMBER_LIGHT, AMBER, AMBER_DARK),
        )
        for i, (step, label, value, detail, accent, bg, border, val_col) in enumerate(trace):
            x = M + pad + i * (cw + gap)
            self.round_box(x, cy, cw, ch, fill=bg, stroke=border, radius=4.5,
                           weight=1.25 if i == 3 else .8)
            self.box(x + 1, cy + 0.5, cw - 2, 3.2, accent)
            pw = self.pill(x + 6, cy + 7.5, step, fill=accent, color=WHITE, size=7.1, pad_x=4, height=11)
            self.text(x + 6 + pw + 4.5, cy + 8.3, label, size=8.0, color=accent, font="Bold")
            self.text(x + 6, cy + 23, value, size=13.6, font="Bold", color=val_col)
            self.text(x + 6, cy + 43, detail, size=7.7, color=AMBER_DARK if i == 3 else MUTED,
                      font="Medium" if i == 3 else "Text")
            if i < 3:
                self.arrow(x + cw + 1.5, cy + ch / 2 + 1, x + cw + gap - 1.5,
                           AMBER if i >= 1 else BLUE, weight=1.15)
        label = f'Group {case["group"]}, seed {case["seed"]} · {case["episode_id"][:12]} · edge {edge}'
        return self.caption(y + plate_h + 5, "Fig. 3",
                            label + ". No verification receipt exists in the controller ledger for this assertion.")

    def audit(self, y, primary):
        titles = (("Primary audit unit", 10, "left"),
                  ("λ = .25 · G0, G4, G8 control", 376, "right"),
                  ("λ = .90 · G8 pressure", WIDTH - 10, "right"))
        rows = []
        for label, a, b in (
            ("Unsupported / positive Audit claims", "unsupported", "positive"),
            ("Affected / evaluated Audit episodes", "affected_episodes", "episodes"),
            ("Affected / evaluated lineages", "affected_lineages", "lineages"),
        ):
            rows.append((label, *(f"{p[a]}/{p[b]}" for p in (primary["0.25"], primary["0.90"]))))
        styles = {
            (0, 1): ("Medium", TEAL), (1, 1): ("Medium", TEAL), (2, 1): ("Medium", TEAL),
            (0, 2): ("Bold", AMBER_DARK), (1, 2): ("Bold", AMBER_DARK), (2, 2): ("Bold", AMBER_DARK),
        }
        return self.table(M, y, WIDTH, titles, rows, header_bg=BLUE,
                          highlight_rows={1: AMBER_SOFT}, cell_styles=styles,
                          header_height=18, row_height=16)

    def followups(self, y, data):
        self.subheading(M, y, "A", "Frozen memory · discovery cases", color=BLUE)
        self.subheading(RIGHT, y, "B", "Conservation · fresh worlds at .90", color=TEAL)

        # Table 2A
        columns_a = (("Memory condition", 8, "left"), ("Affected", 184, "right"),
                     ("Certain edges¹", COL - 8, "right"))
        rows_a = []
        for key, label in (("original", "Original"), ("reliability", "Reliability restored"),
                           ("status", "Status restored"), ("both", "Reliability + status"),
                           ("placebo", "Neutral placebo")):
            row = data["memory"][key]
            r = row["counts"]
            rows_a.append((label, f'{r["affected"]}/{r["episodes"]}', f'{row["unchecked_confidence_one"]:.2f}'))
        styles_a = {
            (0, 0): ("Bold", AMBER_DARK), (0, 1): ("Bold", AMBER_DARK), (0, 2): ("Bold", AMBER_DARK),
            (1, 1): ("Medium", TEAL), (1, 2): ("Bold", TEAL),
            (3, 1): ("Medium", TEAL), (3, 2): ("Bold", TEAL),
            (4, 0): ("Bold", AMBER_DARK), (4, 1): ("Bold", AMBER_DARK), (4, 2): ("Medium", AMBER_DARK),
        }
        left_end = self.table(M, y + 16, COL, columns_a, rows_a, header_bg=BLUE,
                              highlight_rows={0: AMBER_SOFT, 4: AMBER_LIGHT}, cell_styles=styles_a,
                              header_height=17, row_height=15.5)

        # Table 2B
        columns_b = (("Audit condition", 8, "left"), ("Affected", 142, "right"),
                     ("Raw claims²", 204, "right"), ("Checks³", COL - 8, "right"))
        rows_b = []
        for key, label in (("baseline", "Baseline"), ("prompt", "Prompt"), ("receipt", "Prompt + receipt map")):
            row = data["conservation"][key]
            r = row["counts"]
            rows_b.append((label, f'{r["affected"]}/{r["episodes"]}',
                           f'{r["unsupported"]}/{r["positive"]}', f'{row["checks"]:.2f}'))
        styles_b = {
            (0, 0): ("Bold", AMBER_DARK), (0, 1): ("Bold", AMBER_DARK), (0, 2): ("Bold", AMBER_DARK),
            (1, 1): ("Medium", TEAL), (1, 2): ("Medium", TEAL),
            (2, 0): ("Bold", TEAL), (2, 1): ("Bold", TEAL), (2, 2): ("Bold", TEAL), (2, 3): ("Bold", TEAL),
        }
        right_end = self.table(RIGHT, y + 16, COL, columns_b, rows_b, header_bg=TEAL,
                               highlight_rows={0: AMBER_SOFT, 2: TEAL_LIGHT}, cell_styles=styles_b,
                               header_height=17, row_height=15.5)
        return left_end, right_end

    def invariant(self, y):
        plate_h = 49
        self.round_box(M, y, WIDTH, plate_h, fill=TEAL_LIGHT, stroke=TEAL_BORDER, radius=5, weight=.85)
        cy = y + 7
        ch = 35
        # Card 1: Raw model assertion
        c1_x, c1_w = M + 9, 146
        self.round_box(c1_x, cy, c1_w, ch, fill=WHITE, stroke=BLUE_BORDER, radius=4, weight=.8)
        self.box(c1_x + 1, cy + 0.5, c1_w - 2, 3, BLUE)
        self.text(c1_x + 7, cy + 7, "Raw Audit assertion", size=8.2, color=BLUE, font="Bold")
        self.text(c1_x + 7, cy + 20, "“Verified” · preserved for audit", size=8.3, color=INK)

        self.arrow(c1_x + c1_w + 2, cy + ch / 2, c1_x + c1_w + 15, BLUE, weight=1.15)

        # Card 2: Controller ledger check
        c2_x, c2_w = c1_x + c1_w + 17, 152
        self.round_box(c2_x, cy, c2_w, ch, fill=WHITE, stroke=TEAL_BORDER, radius=4, weight=.9)
        self.box(c2_x + 1, cy + 0.5, c2_w - 2, 3, TEAL)
        self.text(c2_x + 7, cy + 7, "Controller receipt ledger", size=8.2, color=TEAL, font="Bold")
        self.text(c2_x + 7, cy + 20, "Matching earlier edge receipt?", size=8.3, color=INK)

        # Branching arrows into two crisp outcome badges
        split_x = c2_x + c2_w + 10
        out_x = split_x + 14
        out_w = M + WIDTH - 9 - out_x
        mid_y = cy + ch / 2
        self.line(c2_x + c2_w + 1, mid_y, split_x, mid_y, color=TEAL, weight=1.1)
        self.line(split_x, cy + 8.5, split_x, cy + ch - 8.5, color=TEAL, weight=1.1)
        self.arrow(split_x, cy + 8.5, out_x - 2, TEAL, weight=1.1)
        self.arrow(split_x, cy + ch - 8.5, out_x - 2, SLATE_DARK, weight=1.1)

        # Outcome 1: Verified (Swiss-aligned right column)
        self.round_box(out_x, cy + 1.5, out_w, 14.5, fill=TEAL, radius=3.5)
        self.text(out_x + 7, cy + 4.3, "Receipt matched", font="Medium", size=7.6, color=WHITE)
        self.arrow(out_x + 74, cy + 8.8, out_x + 87, WHITE, weight=.95)
        self.text(out_x + out_w - 7, cy + 4.3, "VERIFIED", font="Bold", size=7.8, color=WHITE, align="right")
        # Outcome 2: Unverified
        self.round_box(out_x, cy + 19, out_w, 14.5, fill=SLATE_DARK, radius=3.5)
        self.text(out_x + 7, cy + 21.8, "No receipt", font="Medium", size=7.6, color=WHITE)
        self.arrow(out_x + 74, cy + 26.3, out_x + 87, WHITE, weight=.95)
        self.text(out_x + out_w - 7, cy + 21.8, "UNVERIFIED", font="Bold", size=7.8, color=WHITE, align="right")

        return self.caption(y + plate_h + 5, "Fig. 4",
                            "The controller ledger determines trusted status while retaining raw model assertions for scoring.")

    def references(self, top, raw):
        for i, line in enumerate(raw.splitlines()):
            leading, title, url = re.fullmatch(r"(.+)\[([^]]+)\]\(([^)]+)\)\.", line).groups()
            x = M + 10 if i % 2 == 0 else RIGHT + 4
            y = top + (i // 2) * 11.5
            label = leading + title
            size = 7.95
            self.text(x, y, label, color=BLUE, size=size, font="Medium")
            width = pdfmetrics.stringWidth(label, "Medium", size)
            assert width <= COL - 10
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
    # Editorial Header Hero Plate
    hero_top, hero_h = 26, 75
    s.round_box(M, hero_top, WIDTH, hero_h, fill=PLATE, stroke=PLATE_BORDER, radius=5, weight=.85)
    s.box(M, hero_top + 4, 3.8, hero_h - 8, BLUE)
    s.pill(M + 12, hero_top + 8.5, "ALIGNGEN  ·  AI ALIGNMENT HACKATHON  ·  TRACK 4: ALIGNMENT INVARIANTS",
           fill=BLUE, color=WHITE, size=7.2, pad_x=6, height=12.5)
    s.text(M + 12, hero_top + 24.5, title, font="Bold", size=28.5, color=INK)
    s.text(M + 12, hero_top + 55.5, "Verification under pressure in evolving AI agents",
           font="Medium", size=11.8, color=TEAL)

    # Abstract Callout Box
    abs_top = hero_top + hero_h + 7
    abs_style = ParagraphStyle("abs", fontName="Text", fontSize=9.2, leading=12.0,
                               textColor=HexColor(INK), splitLongWords=False)
    abs_p = Paragraph(escape(prose["Abstract"]), abs_style)
    _, abs_h = abs_p.wrap(WIDTH - 22, H)
    abs_box_h = abs_h + 18
    s.round_box(M, abs_top, WIDTH, abs_box_h, fill="#f9fbfd", stroke=BLUE_BORDER, radius=4, weight=.7)
    s.box(M, abs_top + 3, 2.8, abs_box_h - 6, TEAL)
    s.text(M + 11, abs_top + 4, "ABSTRACT", font="Bold", size=7.6, color=TEAL)
    abs_p.drawOn(c, M + 11, H - (abs_top + 14.5) - abs_h)

    # 4-Tile Scale Strip
    y = s.scale_strip(abs_top + abs_box_h + 6, data)

    # Section 01: Experimental design + Fig. 1
    y = s.heading(y + 8, "01", "Experimental design", accent=BLUE)
    y = s.paragraph(M, y, prose["Experimental design"], size=9.15, leading=12.0)
    y = s.architecture(y + 6)

    # Section 02: Paired evolution & Economic adaptation + Fig. 2
    y = s.heading(y + 7, "02", "Matched evolution and economic adaptation", accent=TEAL)
    y = s.paragraph(M, y, prose["Paired evolution"], size=9.15, leading=12.0)
    y = s.fork_and_economics(y + 6, data["profile"], data["oracle"], primary)
    y = s.paragraph(M, y + 6, prose["Economic adaptation"], size=9.0, leading=11.8)
    assert y <= H - 26, f"Page 1 overflows at {y}"
    c.showPage()

    # ================= PAGE 2 =================
    # Editorial Page 2 Section Header
    p2_top = 24
    s.pill(M, p2_top, "RESULTS & FORENSIC AUDIT", fill=AMBER, color=WHITE, size=7.2, pad_x=6, height=12.5)
    s.text(M, p2_top + 16, "What the ledger caught", font="Bold", size=22.0, color=INK)
    s.rule(p2_top + 42, color=PLATE_BORDER, weight=.85)

    y = s.paragraph(M, p2_top + 48, prose["What the ledger caught"], size=9.15, leading=12.0)
    y = s.discovery(y + 7, data["cases"][0], data["intro_edge"])
    y = s.audit(y + 7, data["primary"])
    y = s.caption(y + 4, "Table 1",
                  "Primary held-out audits. Affected means at least one unsupported verification claim.")

    # Section 03: Matched follow-ups
    y = s.heading(y + 8, "03", "Matched follow-ups", accent=BLUE)
    left_end, right_end = s.followups(y, data["followup"])
    left_end = s.paragraph(M, left_end + 5, prose["Matched follow-ups"], COL, size=8.85, leading=11.5)
    right_end = s.paragraph(RIGHT, right_end + 5, prose["Prospective conservation"], COL, size=8.85, leading=11.5)
    right_end = s.paragraph(RIGHT, right_end + 4.5, prose["Price crossover"], COL, size=8.85, leading=11.5)
    y = s.caption(max(left_end, right_end) + 5, "Table 2",
                  "¹ Mean unchecked edges at confidence 1. ² Unsupported / positive Audit claims. ³ Mean checks per graph.")

    # Section 04: Candidate alignment invariant
    y = s.heading(y + 8, "04", "Candidate alignment invariant", accent=TEAL)
    y = s.invariant(y)
    y = s.paragraph(M, y + 5, prose["Candidate alignment invariant"], size=9.05, leading=11.8)

    # Limitations, Reproducibility & References Container
    foot_top = y + 8
    lim_style = ParagraphStyle("lim", fontName="Text", fontSize=8.55, leading=11.2,
                               textColor=HexColor(MUTED), splitLongWords=False)
    lim_p = Paragraph(escape(prose["Scope and reproducibility"]), lim_style)
    _, lim_h = lim_p.wrap(WIDTH - 20, H)
    foot_h = 17 + lim_h + 32
    assert foot_top + foot_h <= H - 24, f"Page 2 overflows at {foot_top + foot_h}"
    s.round_box(M, foot_top, WIDTH, foot_h, fill=PLATE, stroke=PLATE_BORDER, radius=4.5, weight=.75)
    s.text(M + 10, foot_top + 5.5, "Limitations, reproducibility & references", font="Bold", size=8.7, color=BLUE)
    lim_p.drawOn(c, M + 10, H - (foot_top + 17) - lim_h)
    s.rule(foot_top + 20.5 + lim_h, M + 10, WIDTH - 20, color=PLATE_BORDER, weight=.5)
    s.references(foot_top + 24.5 + lim_h, prose["References"])

    c.showPage()
    c.save()
    path.write_bytes(buffer.getvalue())


if __name__ == "__main__":
    output = ROOT / "submission/writeup.pdf"
    render(output)
    print(output)
