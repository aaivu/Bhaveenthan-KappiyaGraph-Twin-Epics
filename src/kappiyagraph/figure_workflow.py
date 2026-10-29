"""Figure 1: how Tamil lines become graph edges, drawn at its printed width (16 cm).

(a) The construction and review pipeline (blue, darker along the pipeline).
(b) One worked record from Cilappatikāram 20 (red, darker along the example): the Tamil
    lines with romanisation and gloss, the record, and the event node with its projection.

Tamil is shaped with Pillow's libraqm layout engine and Noto Serif Tamil, because
matplotlib cannot shape Tamil script.

    PYTHONPATH=src python -m kappiyagraph.figure_workflow
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from .data import lines_by_uid  # noqa: E402
from .paths import ROOT  # noqa: E402
from .plotting import CM, INK, MUTED, VAL_COLOR, save  # noqa: E402

TAMIL_FONT = ROOT / "assets" / "fonts" / "NotoSerifTamil-Regular.ttf"  # SIL Open Font Licence, see OFL.txt


def ramp(c0: str, c1: str, k: int) -> list[str]:
    a = [int(c0[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(c1[i : i + 2], 16) for i in (1, 3, 5)]
    return [
        "#" + "".join(f"{round(x + (y - x) * t / (k - 1)):02x}" for x, y in zip(a, b, strict=True)) for t in range(k)
    ]


BLUE_FILL, BLUE_EDGE = ramp("#eef4fc", "#8fb5e6", 8), ramp("#9cb9de", "#2f5f9e", 8)
RED_FILL, RED_EDGE = ramp("#fdeeec", "#f2a99f", 3), ramp("#e7a79e", "#b8473a", 3)

STEPS = [
    ("Project Madurai e-texts", "releases 0046, 0111, 0141"),
    ("Segmentation", "10,477 lines, stable ids"),
    ("Drafting with an LLM", "1,180 records, canto by canto"),
    ("Automatic checks", "lines, cantos, schema, entities"),
    ("Expert review", "150 records, 22 corrected"),
    ("Event-centric graph", "373 moral records as nodes"),
    ("Projection", "initiator to target\nor beneficiary"),
    ("Analyses", "RQ1 to RQ3"),
]


def tamil_image(lines: list[str], px: int = 54) -> np.ndarray:
    font = ImageFont.truetype(str(TAMIL_FONT), px, layout_engine=ImageFont.Layout.RAQM)
    widths = [font.getbbox(t)[2] for t in lines]
    h = int(px * 1.55)
    img = Image.new("RGBA", (max(widths) + 10, h * len(lines) + 12), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    for i, t in enumerate(lines):
        d.text((4, 4 + i * h), t, font=font, fill=(43, 43, 41, 255))
    return np.asarray(img)


def box(ax, x, y, w, h, fc, ec, title, body):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec, lw=0.8))
    ax.text(x + w / 2, y + h - 0.16, title, ha="center", va="top", fontsize=7.5, weight="bold", color=INK)
    ax.text(x + w / 2, y + h - 0.5, body, ha="center", va="top", fontsize=7, color=INK, linespacing=1.2)


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, lw=0.8, color="#5f5e58"))


def figure():
    W, H = 16.0, 6.75
    fig = plt.figure(figsize=(W * CM, H * CM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")

    # (a) pipeline: left to right, then right to left
    ax.text(0.05, H - 0.1, "(a)", fontsize=8, weight="bold", va="top")
    bw, bh, gap = 3.6, 1.15, 0.38
    xs = [0.4 + i * (bw + gap) for i in range(4)]
    y1, y2 = H - 0.2 - bh, H - 0.2 - 2 * bh - 0.36
    pos = [(xs[i], y1) for i in range(4)] + [(xs[3 - i], y2) for i in range(4)]
    for i, ((title, body), (x, y)) in enumerate(zip(STEPS, pos, strict=True)):
        box(ax, x, y, bw, bh, BLUE_FILL[i], BLUE_EDGE[i], title, body)
    for i in range(3):
        arrow(ax, (xs[i] + bw + 0.03, y1 + bh / 2), (xs[i + 1] - 0.03, y1 + bh / 2))
        arrow(ax, (xs[3 - i] - 0.03, y2 + bh / 2), (xs[2 - i] + bw + 0.03, y2 + bh / 2))
    arrow(ax, (xs[3] + bw / 2, y1 - 0.03), (xs[3] + bw / 2, y2 + bh + 0.03))

    # (b) worked record
    top = y2 - 0.18
    ax.text(0.05, top, "(b)", fontsize=8, weight="bold", va="top")
    by, ph = 0.05, top - 0.3
    lines = lines_by_uid()
    t1 = lines["SIL-20-0082"]["text"]
    t2 = lines["SIL-20-0083"]["text"].split(",")[0]

    tx, tw = 0.4, 5.6
    ax.add_patch(FancyBboxPatch((tx, by), tw, ph, boxstyle="round,pad=0.02,rounding_size=0.12", fc=RED_FILL[0],
                                ec=RED_EDGE[0], lw=0.8))
    ax.text(tx + 0.15, by + ph - 0.15, "Lines 82–83, Cilappatikāram 20", fontsize=7.5, weight="bold", va="top")
    img = tamil_image([t1, t2])
    iw = tw - 0.6
    ih = iw * img.shape[0] / img.shape[1]
    ax.imshow(img, extent=(tx + 0.15, tx + 0.15 + iw, by + ph - 0.5 - ih, by + ph - 0.5), zorder=3)
    ax.text(tx + 0.15, by + ph - 0.6 - ih, "kaṇṇaki aṇimaṇik kāṟcilam puṭaippa\nmaṉṉavaṉ vāymutal teṟittatu maṇiyē",
            fontsize=7, style="italic", va="top", linespacing=1.3)
    ax.text(tx + 0.15, by + 0.15, "‘As Kaṇṇaki broke the jewelled anklet,\na gem sprang out at the king's mouth.’",
            fontsize=7, va="bottom", color=MUTED, linespacing=1.3)

    rx, rw = tx + tw + 0.35, 4.6
    ax.add_patch(FancyBboxPatch((rx, by), rw, ph, boxstyle="round,pad=0.02,rounding_size=0.12", fc=RED_FILL[1],
                                ec=RED_EDGE[1], lw=0.8))
    ax.text(rx + 0.15, by + ph - 0.15, "Record SIL-20-E016", fontsize=7.5, weight="bold", va="top")
    rows = [("action type", "proof / testimony (justice)"), ("initiator", "Kaṇṇaki"), ("target", "Pāṇṭiya king"),
            ("addressee", "Pāṇṭiya king"), ("status", "narrated, so enacted"), ("layer, mode", "main, narration"),
            ("evidence", "SIL-20-0082, 0083")]
    step = (ph - 0.6) / len(rows)
    for i, (k, v) in enumerate(rows):
        yy = by + ph - 0.5 - i * step
        ax.text(rx + 0.15, yy, k, fontsize=7, va="top", color=MUTED)
        ax.text(rx + 1.55, yy, v, fontsize=7, va="top", color=INK)
    arrow(ax, (tx + tw + 0.03, by + ph / 2), (rx - 0.03, by + ph / 2))

    gx = rx + rw + 0.35
    gw = W - 0.3 - gx
    ax.add_patch(FancyBboxPatch((gx, by), gw, ph, boxstyle="round,pad=0.02,rounding_size=0.12", fc=RED_FILL[2],
                                ec=RED_EDGE[2], lw=0.8))
    ax.text(gx + 0.15, by + ph - 0.15, "Event node and projection", fontsize=7.5, weight="bold", va="top")
    arrow(ax, (rx + rw + 0.03, by + ph / 2), (gx - 0.03, by + ph / 2))
    ya = by + ph - 0.95
    ka, ev, pa = (gx + 0.45, ya), (gx + gw / 2, ya), (gx + gw - 0.45, ya)
    for p, lab in ((ka, "Kaṇṇaki"), (pa, "Pāṇṭiya\nking")):
        ax.add_patch(Circle(p, 0.12, fc="#3b3a36", ec="white", lw=0.5, zorder=3))
        ax.text(p[0], p[1] - 0.2, lab, fontsize=7, ha="center", va="top", linespacing=1.1)
    ax.add_patch(FancyBboxPatch((ev[0] - 0.36, ev[1] - 0.16), 0.72, 0.32, boxstyle="round,pad=0.02", fc="white",
                                ec=VAL_COLOR["JUSTICE"], lw=1.0, zorder=3))
    ax.text(ev[0], ev[1], "E016", fontsize=7, ha="center", va="center", weight="bold", zorder=4)
    arrow(ax, (ka[0] + 0.14, ka[1]), (ev[0] - 0.39, ev[1]))
    arrow(ax, (ev[0] + 0.39, ev[1]), (pa[0] - 0.14, pa[1]))
    ax.text((ka[0] + ev[0]) / 2, ya + 0.12, "initiator", fontsize=7, ha="center", va="bottom", color=MUTED)
    ax.text((ev[0] + pa[0]) / 2, ya + 0.12, "target", fontsize=7, ha="center", va="bottom", color=MUTED)
    yb = by + 0.4
    ax.text(gx + 0.15, yb + 0.42, "projected edge", fontsize=7, color=MUTED, va="bottom")
    p1, p2 = (gx + 0.45, yb), (gx + gw - 0.45, yb)
    for p in (p1, p2):
        ax.add_patch(Circle(p, 0.12, fc="#3b3a36", ec="white", lw=0.5, zorder=3))
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=8, lw=1.4, color=VAL_COLOR["JUSTICE"],
                                 shrinkA=6, shrinkB=6))
    ax.text((p1[0] + p2[0]) / 2, yb + 0.1, "justice", fontsize=7, ha="center", va="bottom", color=VAL_COLOR["JUSTICE"])
    save(fig, "pipeline_and_example")


if __name__ == "__main__":
    figure()
