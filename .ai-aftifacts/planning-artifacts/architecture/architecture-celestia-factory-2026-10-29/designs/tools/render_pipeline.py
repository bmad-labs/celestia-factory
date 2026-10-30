"""Generate 09-story-pipeline/pipeline.svg: the life of one Story, from claim to merge, with every exit.

Usage: python3 tools/render_pipeline.py 09-story-pipeline/pipeline.svg

Edit LANES, never the SVG. Layout: two lanes. Lane 1 runs left to right, lane 2 right to left (serpentine), so the
hand-off from the last step of lane 1 drops straight into the first step of lane 2 through the right gutter. One dashed
exit box under each step that has an exit, with a drop line. Gaps are computed from the width.
Literal hex colours: a standalone SVG cannot resolve deck tokens.
"""
import sys

OUT = sys.argv[1]
W = 1400
MARGIN = 40
GUTTER = 70                       # right gutter that carries the lane hand-off
BOX_W, BOX_H = 196, 84
EXIT_W, EXIT_H = 196, 62
LANE_GAP = 300
SPINE_1 = 130
EXIT_DY = 128
H = SPINE_1 + LANE_GAP + EXIT_DY + EXIT_H + 40
FONT = "'Noto Sans', Arial, Helvetica, sans-serif"
C = dict(accent="#1565C0", accent_soft="#E3F2FD", agent="#3949AB", agent_soft="#E8EAF6", muted="#F2F4F7",
         ink="#37474F", border="#B0BEC5", subtle="#D8DDE5", text="#1F2933", text_muted="#5F6B7A", card="#FFFFFF",
         amber="#B45309", amber_soft="#FEF3C7")

# kind: agent (an Agent session does it) | runner (the runner does it) | user (waits for the User)
LANES = [
    ("Lane 1 · Build — Delivery Manager, Lab (Dev Agent, App Validator), runner", [
        ("agent", "DM", "Claim", ["run set claimed", "can_claim"], ["budget, plan limit, paused,", "deps open → stays ready"]),
        ("runner", "RUNNER", "Dispatch", ["worktree + new", "Dev Agent session"], ["session lost →", "ReconcileRuns re-dispatches"]),
        ("agent", "DEV AGENT", "Build", ["bmad-build-auto", "push, Story PR"], ["blocked → DM replans", "(Lab loop) or parks"]),
        ("runner", "RUNNER", "Build result", ["spec status, git,", "HEAD (never model text)"], ["no flip to in-review", "→ treated as blocked"]),
        ("agent", "APP VALIDATOR", "Validate", ["criteria + holdouts", "on the SHA"], ["a check fails → Claim", "(Lab loop; 3 → rescue)"]),
    ]),
    ("Lane 2 · Review and merge — Review Lead, runner, User (read right to left)", [
        ("agent", "REVIEW LEAD", "Review", ["CI + validation", "passed; one review"], ["send-back → Claim", "(Review Cycle; 5 → rescue)"]),
        ("runner", "RUNNER", "Grade", ["pr_grade at", "the SHA"], ["Bronze → Claim", "(Review Cycle)"]),
        ("user", "USER (Silver only)", "User review", ["Escalation; GitHub", "watch brings the yes"], ["no answer by deadline", "→ Story waits, parked"]),
        ("runner", "RUNNER", "Merge", ["done commit, check,", "squash to staging"], ["stale-base → Claim", "(rebase, no cycle)"]),
        ("runner", "RUNNER", "Merged", ["cost summary,", "readiness, board"], ["readiness drops →", "fix Story first"]),
    ]),
]

out = []


def esc(value):
    return (value.replace("&", "&#38;").replace("<", "&#60;").replace(">", "&#62;")
                 .replace("→", "&#8594;").replace("—", "&#8212;").replace("·", "&#183;"))


def text(x, y, value, size=12, weight="normal", fill=None, anchor="middle"):
    out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
               f'fill="{fill or C["text"]}" text-anchor="{anchor}">{esc(value)}</text>')


def arrow(points, color, dash=""):
    """Polyline connector; the stroke ends at the head's base, the head is a computed polygon."""
    (x1, y1), (tx, ty) = points[-2], points[-1]
    length = ((tx - x1) ** 2 + (ty - y1) ** 2) ** 0.5
    ux, uy = (tx - x1) / length, (ty - y1) / length
    bx, by = tx - ux * 10, ty - uy * 10
    px, py = -uy, ux
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points[:-1] + [(bx, by)])
    out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.6"{dash}/>')
    out.append(f'<polygon points="{tx:.1f},{ty:.1f} {bx + px * 5:.1f},{by + py * 5:.1f} '
               f'{bx - px * 5:.1f},{by - py * 5:.1f}" fill="{color}"/>')


STYLE = {
    "agent": (C["agent_soft"], C["agent"], 2, "", C["agent"]),
    "runner": (C["accent_soft"], C["accent"], 2, "", C["accent"]),
    "user": (C["amber_soft"], C["amber"], 1.8, ' stroke-dasharray="5 4"', C["amber"]),
}
problems = []
count = len(LANES[0][1])
span = W - MARGIN - GUTTER
gap = (span - MARGIN - count * BOX_W) / (count - 1)
slots = [MARGIN + i * (BOX_W + gap) for i in range(count)]
centres = {}

for lane_no, (caption, steps) in enumerate(LANES):
    spine = SPINE_1 + lane_no * LANE_GAP
    text(MARGIN, spine - BOX_H / 2 - 22, caption, 13.5, "bold", C["ink"], anchor="start")
    order = slots if lane_no == 0 else list(reversed(slots))
    for i, (kind, tag, title, lines, exit_lines) in enumerate(steps):
        fill, stroke, width, dash, tag_colour = STYLE[kind]
        x = order[i]
        cx, top = x + BOX_W / 2, spine - BOX_H / 2
        centres[(lane_no, i)] = (x, cx, top)
        out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{BOX_W}" height="{BOX_H}" rx="8" fill="{fill}" '
                   f'stroke="{stroke}" stroke-width="{width}"{dash}/>')
        text(cx, top + 18, tag, 10.5, "bold", tag_colour)
        text(cx, top + 38, title, 14, "bold")
        for n, line in enumerate(lines):
            text(cx, top + 56 + 14 * n, line, 11.5, fill=C["text_muted"])
        for line in [title] + lines:
            if len(line) * 11.5 * 0.55 > BOX_W - 12:
                problems.append(f"box text too wide: {line}")
        if exit_lines:
            ey = spine + EXIT_DY - EXIT_H / 2
            arrow([(cx, top + BOX_H + 2), (cx, ey - 2)], C["border"], ' stroke-dasharray="4 3"')
            out.append(f'<rect x="{x:.1f}" y="{ey:.1f}" width="{EXIT_W}" height="{EXIT_H}" rx="8" fill="{C["muted"]}" '
                       f'stroke="{C["subtle"]}" stroke-width="1.4" stroke-dasharray="5 4"/>')
            for n, line in enumerate(exit_lines):
                text(cx, ey + 24 + 16 * n, line, 11.5, fill=C["ink"])
                if len(line) * 11.5 * 0.55 > EXIT_W - 12:
                    problems.append(f"exit text too wide: {line}")
        if i > 0:
            px, _, _ = centres[(lane_no, i - 1)]
            if lane_no == 0:
                arrow([(px + BOX_W + 2, spine), (x - 2, spine)], C["text_muted"])
            else:
                arrow([(px - 2, spine), (x + BOX_W + 2, spine)], C["text_muted"])

# hand-off: lane 1 last step (right edge) -> right gutter -> down -> lane 2 first step (right edge)
x1, _, top1 = centres[(0, count - 1)]
x2, _, top2 = centres[(1, 0)]
gx = W - GUTTER / 2
arrow([(x1 + BOX_W + 2, SPINE_1), (gx, SPINE_1), (gx, SPINE_1 + LANE_GAP), (x2 + BOX_W + 2, SPINE_1 + LANE_GAP)],
      C["accent"])
label_y = SPINE_1 + EXIT_DY + EXIT_H / 2 + 26          # below lane 1 exits, above the lane 2 caption
text(gx - 8, label_y, "validated", 11.5, "bold", C["accent"], anchor="end")
text(gx - 8, label_y + 16, "[channel post → DM]", 11, fill=C["text_muted"], anchor="end")

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
       f'preserveAspectRatio="xMidYMid meet" font-family="{FONT}">\n'
       f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C["card"]}"/>\n' + "\n".join(out) + "\n</svg>\n")
open(OUT, "w").write(svg)
for p in problems:
    print(p)
print(f"wrote {OUT} ({len(problems)} problems)")
