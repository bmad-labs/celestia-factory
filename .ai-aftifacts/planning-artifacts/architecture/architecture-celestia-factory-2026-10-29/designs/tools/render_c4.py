"""Render 00-c4/context.svg and 00-c4/container.svg.

Every coordinate is computed here. Change this script, never the SVG, then run:
    python3 tools/render_c4.py
"""
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "00-c4"
C = dict(accent="#1565C0", accent_soft="#E3F2FD", muted="#F2F4F7", ink="#37474F",
         border="#B0BEC5", subtle="#D8DDE5", text="#1F2933", text_muted="#5F6B7A", card="#FFFFFF")
FONT = "'Noto Sans', Arial, Helvetica, sans-serif"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace("·", "&#183;").replace("—", "&#8212;").replace("→", "&#8594;"))


def width(s, size, bold=False):
    return len(s) * size * (0.58 if bold else 0.55)


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.out, self.problems = w, h, [], []

    def text(self, x, y, s, size, bold=False, color=None, anchor="middle", limit=None):
        if limit is not None and width(s, size, bold) > limit - 8:
            self.problems.append(f"text too wide: {s!r} ({width(s, size, bold):.0f} > {limit - 8})")
        weight = ' font-weight="700"' if bold else ""
        self.out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}"{weight} fill="{color or C["text"]}" '
                        f'text-anchor="{anchor}">{esc(s)}</text>')

    def box(self, b, kind, title, tech, lines):
        x, y, w, h = b["x"], b["y"], b["w"], b["h"]
        fill, stroke, sw, dash = {
            "ours": (C["accent_soft"], C["accent"], 2, ""),
            "ext": (C["muted"], C["ink"], 1.6, ""),
            "person": (C["muted"], C["ink"], 1.6, ""),
        }[kind]
        rx = h / 2 if kind == "person" else 10
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx:.0f}" fill="{fill}" '
                        f'stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        cx = x + w / 2
        ty = y + 26
        self.text(cx, ty, title, 15, bold=True, limit=w)
        if tech:
            self.text(cx, ty + 18, tech, 12, color=C["text_muted"], limit=w)
        for i, line in enumerate(lines):
            self.text(cx, ty + (38 if tech else 20) + 17 * i, line, 12.5, limit=w)
        need = (38 if tech else 20) + 17 * (len(lines) - 1) + 26 + 12
        if need > h:
            self.problems.append(f"box {title!r} too short: needs {need}, has {h}")

    def boundary(self, x, y, w, h, label):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="none" '
                        f'stroke="{C["accent"]}" stroke-width="1.4" stroke-dasharray="8 5"/>')
        self.text(x + 16, y + 24, label, 14, bold=True, color=C["accent"], anchor="start")

    def path(self, pts, color=None):
        color = color or C["ink"]
        (x1, y1), (tx, ty) = pts[-2], pts[-1]
        L = math.hypot(tx - x1, ty - y1)
        ux, uy = (tx - x1) / L, (ty - y1) / L
        bx, by = tx - ux * 12, ty - uy * 12
        px, py = -uy, ux
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts[:-1] + [(bx, by)])
        self.out.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="1.6"/>')
        self.out.append(f'<polygon points="{tx:.1f},{ty:.1f} {bx + px * 5:.1f},{by + py * 5:.1f} '
                        f'{bx - px * 5:.1f},{by - py * 5:.1f}" fill="{color}"/>')

    def label(self, x, y, n, intent, proto, anchor="middle", limit=None):
        """Bold numbered intent on the first line, [protocol] on the second."""
        self.text(x, y, f"{n}  {intent}", 12.5, bold=True, anchor=anchor, limit=limit)
        if proto:
            self.text(x, y + 15, f"[{proto}]", 11.5, color=C["text_muted"], anchor=anchor, limit=limit)

    def write(self, name):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" preserveAspectRatio="xMidYMid meet" font-family="{FONT}">\n'
                f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="{C["card"]}"/>\n')
        (OUT / name).write_text(head + "\n".join(self.out) + "\n</svg>\n")
        for p in self.problems:
            print(f"{name}: {p}")
        print(f"wrote {name} ({len(self.problems)} problems)")


def B(x, y, w, h):
    return dict(x=x, y=y, w=w, h=h)


def top(b, f=0.5):
    return (b["x"] + b["w"] * f, b["y"])


def bottom(b, f=0.5):
    return (b["x"] + b["w"] * f, b["y"] + b["h"])


def left(b, f=0.5):
    return (b["x"], b["y"] + b["h"] * f)


def right(b, f=0.5):
    return (b["x"] + b["w"], b["y"] + b["h"] * f)


def context():
    s = Svg(1240, 700)
    user = B(540, 50, 200, 80)
    fac = B(480, 290, 320, 130)
    mac = B(170, 580, 220, 90)
    app = B(530, 580, 220, 90)
    ant = B(890, 580, 220, 90)
    gh = B(1000, 310, 220, 90)

    s.box(user, "person", "User (Phanes)", "[Person]", ["owns the Blueprint"])
    s.box(fac, "ours", "Celestia Factory", "[Software system]",
          ["turns a Blueprint into merged,", "reviewed code on staging;", "asks the User only when stuck"])
    s.box(gh, "ext", "GitHub", "[External system]", ["issues · PRs · CI · board"])
    s.box(mac, "ext", "macOS host", "[External system]", ["launchd · keychain · tmux"])
    s.box(app, "ext", "Product app", "[External system]", ["the app under test, local"])
    s.box(ant, "ext", "Anthropic API", "[External system]", ["Claude models · web search"])

    # 1 User -> Factory (straight down)
    a, b = bottom(user), top(fac)
    s.path([a, b])
    s.label(a[0] + 10, 190, "1", "starts, pauses, watches", "factory skill · tmux -CC", anchor="start", limit=330)
    # 2 User -> GitHub (right, then down)
    a, t = right(user), top(gh)
    s.path([a, (t[0], a[1]), t])
    s.label((a[0] + t[0]) / 2, a[1] - 8, "2", "answers, reviews, merges main", None, limit=t[0] - a[0])
    s.text((a[0] + t[0]) / 2, a[1] + 18, "[HTTPS · web]", 11.5, color=C["text_muted"])
    # 3 Factory -> GitHub (straight right)
    a, t = right(fac), left(gh)
    s.path([a, t])
    s.text((a[0] + t[0]) / 2, a[1] - 8, "3  delivers work", 12.5, bold=True, limit=t[0] - a[0])
    s.text((a[0] + t[0]) / 2, a[1] + 18, "[gh CLI · git]", 11.5, color=C["text_muted"], limit=t[0] - a[0])
    # 4, 5, 6 Factory bottom -> three externals
    turn = 500
    a = bottom(fac, 0.25); t = top(mac)
    s.path([a, (a[0], turn), (t[0], turn), t])
    s.label((a[0] + t[0]) / 2, turn - 22, "4", "runs under, reads secrets", "launchd · keychain · tmux",
            limit=a[0] - t[0])
    a = bottom(fac); t = top(app)
    s.path([a, t])
    s.label(a[0] + 10, 540, "5", "uses the app like a user", "localhost", anchor="start", limit=300)
    a = bottom(fac, 0.75); t = top(ant)
    s.path([a, (a[0], turn), (t[0], turn), t])
    s.label((a[0] + t[0]) / 2, turn - 22, "6", "model turns, web search", "HTTPS", limit=t[0] - a[0])
    s.write("context.svg")


def container():
    DX = 80
    s = Svg(1700 + DX, 960)
    s.boundary(230 + DX, 150, 980, 790, "Celestia Factory — on the User's Mac")
    # inside
    work = B(280 + DX, 220, 220, 140)
    ses = B(680 + DX, 220, 220, 140)
    run = B(280 + DX, 470, 220, 180)
    gate = B(680 + DX, 740, 220, 140)
    # outside
    user = B(280 + DX, 40, 220, 80)
    app = B(1400 + DX, 80, 220, 80)
    ant = B(1400 + DX, ses["y"] + ses["h"] / 2 - 45, 220, 90)
    gh = B(1400 + DX, 520, 220, 150)
    mac = B(20, 760, 200, 110)

    s.box(work, "ours", "Work clone", "[Data store: git worktrees]",
          ["staging · Story · Role", "worktrees; Agents edit", "and commit here"])
    s.box(ses, "ours", "Agent sessions", "[Claude Code 2.1.308, tmux]",
          ["one per Agent; Dev per Story", "run the celestia CLI in Bash", "+ hooks, status line"])
    s.box(run, "ours", "Runner", "[Python 3.14 · uv · launchd]",
          ["serves every celestia call", "clocks · meter · budget", "grades · merges · commits", "only writer of .factory/",
           "never runs product code"])
    s.box(gate, "ours", "Gate clone", "[Data store: git · JSONL]",
          [".factory/ on factory/state", "merge workspace", "runner only"])
    s.box(user, "person", "User (Phanes)", "[Person]", ["owns the Blueprint"])
    s.box(app, "ext", "Product app", "[External system]", ["runs from a Lab worktree"])
    s.box(ant, "ext", "Anthropic API", "[External system]", ["Claude models · web search"])
    s.box(gh, "ext", "GitHub", "[External system]", ["repo · issues · PRs", "CI · Project board", "Factory App identity"])
    s.box(mac, "ext", "macOS host", "[External system]", ["launchd · keychain", "tmux server · caffeinate"])

    # 1 User -> Runner: left, down outside the boundary, right into Runner left 1/3
    a = left(user); t = left(run, 1 / 3); xl = 200 + DX
    s.path([a, (xl, a[1]), (xl, t[1]), t])
    s.label(xl - 8, 300, "1", "controls", "factory skill", anchor="end", limit=180)
    s.text(xl - 8, 330, "[celestia CLI]", 11.5, color=C["text_muted"], anchor="end")
    # 2 User -> sessions: right, down into sessions top 1/3
    a = right(user); t = top(ses, 1 / 3)
    s.path([a, (t[0], a[1]), t])
    s.label((a[0] + t[0]) / 2, a[1] - 8, "2", "watches, answers", None, limit=t[0] - a[0])
    s.text((a[0] + t[0]) / 2, a[1] + 18, "[tmux -CC in iTerm2]", 11.5, color=C["text_muted"])
    # 3 User -> GitHub: up, right along the top, down, left into GitHub right
    a = top(user); t = right(gh); xr = 1665 + DX
    s.path([a, (a[0], 18), (xr, 18), (xr, t[1]), t])
    s.text(1050 + DX, 36, "3  answers, reviews, merges main  [HTTPS · web]", 12.5, bold=True)
    # 4 Runner -> sessions and 5 sessions -> Runner: nested elbows
    a = right(run, 0.25); t = bottom(ses, 1 / 3)
    s.path([a, (t[0], a[1]), t])
    s.label(a[0] + 10, a[1] - 24, "4", "starts, wakes, stops", "tmux · inbox socket · doorbell", anchor="start",
            limit=t[0] - a[0])
    a = bottom(ses, 2 / 3); t = right(run, 0.5)
    s.path([a, (a[0], t[1]), t])
    s.label(t[0] + 10, t[1] + 16, "5", "celestia commands, hook reports", "runner socket · meter files", anchor="start",
            limit=a[0] - t[0])
    # 6 Runner -> Gate: down, right into Gate left
    a = bottom(run, 2 / 3); t = left(gate)
    s.path([a, (a[0], t[1]), t])
    s.label((a[0] + t[0]) / 2, t[1] - 22, "6", "writes records, commits", "files + flock · git", limit=t[0] - a[0])
    # 7 Runner -> Work clone: straight up
    a = top(run); t = bottom(work)
    s.path([a, t])
    s.label(a[0] + 10, 405, "7", "creates worktrees", "git worktree", anchor="start", limit=170)
    # 8 sessions -> Work clone: straight left
    a = left(ses); t = right(work)
    s.path([a, t])
    s.label((a[0] + t[0]) / 2, a[1] - 22, "8", "edits code, commits", "files · git", limit=a[0] - t[0])
    # 9 sessions -> Anthropic: straight right
    a = right(ses); t = left(ant)
    s.path([a, t])
    s.label(1060 + DX, a[1] - 22, "9", "model turns, web search", "HTTPS", limit=2 * (1210 - 1060))
    # 10 sessions -> Product app: up from top 2/3, right into app left
    a = top(ses, 2 / 3); t = left(app)
    s.path([a, (a[0], t[1]), t])
    s.label(1080 + DX, t[1] - 22, "10", "uses the app like a user", "Playwright CLI · pexpect · curl", limit=540)
    # 11 Runner -> GitHub: down from bottom 1/3, along the bottom, up into GitHub bottom
    a = bottom(run, 1 / 3); t = bottom(gh); yb = 915
    s.path([a, (a[0], yb), (t[0], yb), t])
    s.label(1030 + DX, yb - 22, "11", "PRs, comments, merges, checks, board", "gh CLI · git · bot + gate identity", limit=360)
    # 12 Runner -> macOS host: left from left 2/3, down into mac top
    a = left(run, 2 / 3); t = top(mac)
    s.path([a, (t[0], a[1]), t])
    s.label(t[0] + 10, 680, "12", "KeepAlive, secrets", "launchd · security", anchor="start", limit=230 + DX - t[0] - 10)
    s.write("container.svg")


if __name__ == "__main__":
    context()
    container()
