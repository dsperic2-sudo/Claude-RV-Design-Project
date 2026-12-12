"""
Shared layout engine for FIG. 1 (signal processing block diagram), used by both
make_fig1_rev8_fixed.py and make_fig1_rev9.py.

Why this exists: the original make_fig1_rev8.py (from Rev8Render.zip) hand-picked
a fixed height `h` for every box independently of its text content. At this
figure's actual geometry (figsize vs. xlim/ylim -> ~36 points per data-unit),
every box's title+body text needed 60-200% more vertical room than the height
it was given, so title and body text rendered overlapping in every box -- this
is reproducible from the unmodified original script and is not an environment
artifact (verified by re-rendering the original script unchanged, and by
inspecting the pre-baked PNGs already delivered in Rev8Render.zip and the
project root's signal_processing_flow_rev8_2.png -- both have the same defect).

Fix: box height is now *computed* from the actual number of title/body lines
and font sizes (calc_h), not guessed. Column position is a running stack
(stack_column) rather than hand-picked absolute y values, so nothing has to be
re-tuned by hand when text changes. PPDU (points-per-data-unit) is fixed by
construction: we lay out all content in data units assuming PPDU_TARGET, then
choose the final figsize so the rendered PPDU actually equals that target.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.lines import Line2D

# Matplotlib default subplot fractions (figure.subplot.{left,right,top,bottom}),
# used to convert a desired points-per-data-unit into a figsize.
SUBPLOT_W_FRAC = 0.775
SUBPLOT_H_FRAC = 0.77
PPDU_TARGET = 36.05  # points per y data-unit; chosen to match box-height formula below

TITLE_LINESPACING = 1.2   # matplotlib default
BODY_LINESPACING = 1.45   # matches original script's body linespacing
PAD_TOP = 0.30
PAD_BOTTOM = 0.28
SAFETY_MARGIN = 0.12


def calc_h(title, body, title_fontsize, fontsize):
    n_title = title.count("\n") + 1 if title else 0
    n_body = body.count("\n") + 1 if body else 0
    title_block = n_title * (title_fontsize * TITLE_LINESPACING / PPDU_TARGET)
    body_block = n_body * (fontsize * BODY_LINESPACING / PPDU_TARGET)
    return PAD_TOP + PAD_BOTTOM + SAFETY_MARGIN + title_block + body_block


def calc_text_h(text, fontsize, linespacing=TITLE_LINESPACING):
    n = text.count("\n") + 1 if text else 0
    return n * (fontsize * linespacing / PPDU_TARGET)


class Diagram:
    def __init__(self, xlim, width_in=11.0):
        self.xlim = xlim
        self.width_in = width_in
        self.boxes = {}
        self.ops = []  # deferred drawing operations, replayed once ylim is known

    def box(self, name, x, y, w, title, body, style="solid", fc="white", ec="black",
            fontsize=9.6, title_fontsize=10.6, rev8=False, rev9=False, h=None):
        if h is None:
            h = calc_h(title, body, title_fontsize, fontsize)
        b = (x, y, w, h)
        self.boxes[name] = b

        def draw(ax, b=b, title=title, body=body, style=style, fc=fc, ec=ec,
                  fontsize=fontsize, title_fontsize=title_fontsize, rev8=rev8, rev9=rev9):
            x, y, w, h = b
            linestyle = {"solid": "-", "dashed": (0, (6, 3)), "dotted": (0, (1, 2.2))}[style]
            lw = 2.0 if (rev8 or rev9) else 1.4
            edge = "#1a5276" if rev9 else ("#b5390a" if rev8 else ec)
            patch = FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0.09,rounding_size=0.09",
                                    linewidth=lw, edgecolor=edge, facecolor=fc,
                                    linestyle=linestyle, zorder=3)
            ax.add_patch(patch)
            ax.text(x, y + h / 2 - PAD_TOP, title, ha="center", va="top",
                     fontsize=title_fontsize, fontweight="bold", zorder=4,
                     color=("#1a5276" if rev9 else ("#b5390a" if rev8 else "black")))
            ax.text(x, y - h / 2 + PAD_BOTTOM, body, ha="center", va="bottom",
                     fontsize=fontsize, zorder=4, linespacing=BODY_LINESPACING, color="#222222")
        self.ops.append(draw)
        return b

    def stack_column(self, names_specs, x, y_top, w, gap):
        """names_specs: list of (name, kwargs-dict for box() minus x/y/w). Stacks
        top-down starting at y_top, each box's own computed height, `gap` between
        box edges. Returns the y value just below the last box (for chaining)."""
        y_cursor = y_top
        for name, kwargs in names_specs:
            title = kwargs.get("title", "")
            body = kwargs.get("body", "")
            title_fontsize = kwargs.get("title_fontsize", 10.6)
            fontsize = kwargs.get("fontsize", 9.6)
            h = kwargs.get("h") or calc_h(title, body, title_fontsize, fontsize)
            y_center = y_cursor - h / 2
            self.box(name, x, y_center, w, **kwargs)
            y_cursor = y_center - h / 2 - gap
        return y_cursor

    def arrow(self, b1, b2, style="solid", color="black", lw=1.5, connectionstyle="arc3,rad=0.0"):
        x1, y1, w1, h1 = b1
        x2, y2, w2, h2 = b2
        ls = {"solid": "-", "dashed": (0, (6, 3)), "dotted": (0, (1, 2.2))}[style]
        if abs(x1 - x2) < 0.01:
            p1 = (x1, y1 - h1 / 2) if y1 > y2 else (x1, y1 + h1 / 2)
            p2 = (x2, y2 + h2 / 2) if y1 > y2 else (x2, y2 - h2 / 2)
        elif abs(y1 - y2) < 0.01:
            p1 = (x1 - w1 / 2, y1) if x2 < x1 else (x1 + w1 / 2, y1)
            p2 = (x2 + w2 / 2, y2) if x2 < x1 else (x2 - w2 / 2, y2)
        else:
            p1 = (x1, y1 - h1 / 2) if y1 > y2 else (x1, y1 + h1 / 2)
            p2 = (x2, y2 + h2 / 2) if y1 > y2 else (x2, y2 - h2 / 2)

        def draw(ax, p1=p1, p2=p2, ls=ls, color=color, lw=lw, connectionstyle=connectionstyle):
            a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=15, linewidth=lw,
                                 linestyle=ls, color=color, connectionstyle=connectionstyle, zorder=2)
            ax.add_patch(a)
        self.ops.append(draw)

    def plot_line(self, xs, ys, **kw):
        def draw(ax, xs=xs, ys=ys, kw=kw):
            ax.plot(xs, ys, **kw)
        self.ops.append(draw)

    def label(self, x, y, text, fontsize=8.2, color="#333333", ha="center", va="center", box_edge=None):
        def draw(ax, x=x, y=y, text=text, fontsize=fontsize, color=color, ha=ha, va=va, box_edge=box_edge):
            kw = dict(ha=ha, va=va, fontsize=fontsize, color=color, zorder=5, linespacing=1.3)
            if box_edge:
                kw["bbox"] = dict(boxstyle="round,pad=0.2", fc="white", ec=box_edge, linewidth=0.7, alpha=0.97)
            ax.text(x, y, text, **kw)
        self.ops.append(draw)

    def raw_text(self, x, y, text, **kw):
        def draw(ax, x=x, y=y, text=text, kw=kw):
            ax.text(x, y, text, **kw)
        self.ops.append(draw)

    def text_block(self, x, y_top, text, fontsize, color="black", va="top", ha="left",
                    linespacing=TITLE_LINESPACING, gap_before=0.0):
        """Places a (possibly multi-line) text block with its top at y_top - gap_before.
        Returns the y just below the block, for chaining subsequent blocks."""
        y_start = y_top - gap_before
        self.raw_text(x, y_start, text, fontsize=fontsize, color=color, va=va, ha=ha,
                       linespacing=linespacing)
        h = calc_text_h(text, fontsize, linespacing)
        return y_start - h

    def render(self, y_top, y_bottom, out_paths, dpi=210):
        data_height = y_top - y_bottom
        figsize_height = data_height * PPDU_TARGET / (72 * SUBPLOT_H_FRAC)
        fig, ax = plt.subplots(figsize=(self.width_in, figsize_height))
        ax.set_xlim(*self.xlim)
        ax.set_ylim(y_bottom, y_top)
        ax.axis("off")
        plt.rcParams["font.family"] = "DejaVu Sans"
        plt.rcParams["svg.fonttype"] = "none"
        for op in self.ops:
            op(ax)
        for path in out_paths:
            fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
        plt.close(fig)
