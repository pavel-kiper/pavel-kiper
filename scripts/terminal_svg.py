#!/usr/bin/env python3
"""Generate an animated "terminal typing" SVG. Edit LINES and re-run.

Each line is revealed one character at a time (SMIL discrete steps on a clip rect).
Fallback: if SMIL never runs, the clip rects keep their full width, so all text shows.
Usage: scripts/terminal_svg.py [outdir]   (default: assets)
Writes terminal.svg (800 px wide) and terminal-narrow.svg (width fits the longest line).
"""
import sys
from html import escape
from pathlib import Path

LINES = [  # (kind, text): "cmd" lines are typed, "out" lines appear at once
    ("cmd", "whoami"),
    ("out", "Pavel Kiper: engineer, leader, father."),
    ("cmd", "cat mission.txt"),
    ("out", "help people make better products with data"),
]
CHAR_W = 9.03          # px per char at 15px Menlo / SF Mono
TYPE_S = 0.06          # seconds per typed char
PAUSE_S = 0.5          # pause after each line
WIDE_W, PAD, LINE_H, TOP = 800, 20, 26, 52

def build(W):
    H = TOP + LINE_H * len(LINES) + 16  # cursor baseline + small bottom margin
    t = 0.6
    body = []
    for i, (kind, text) in enumerate(LINES):
        y = TOP + i * LINE_H
        prompt = "$ " if kind == "cmd" else ""
        full = prompt + text
        width = W - 2 * PAD
        if kind == "cmd":
            n = len(full)
            values = ";".join(f"{min(k * CHAR_W, width):.1f}" for k in range(len(prompt), n + 1)) + f";{width}"
            dur = TYPE_S * (n - len(prompt) + 1)
            anim = (f'<set attributeName="width" to="0" begin="0s" fill="freeze"/>'
                    f'<animate attributeName="width" values="{values}" calcMode="discrete" begin="{t:.2f}s" '
                    f'dur="{dur:.2f}s" fill="freeze"/>')
            t += dur + PAUSE_S
        else:
            anim = (f'<set attributeName="width" to="0" begin="0s" fill="freeze"/>'
                    f'<set attributeName="width" to="{width}" begin="{t:.2f}s" fill="freeze"/>')
            t += PAUSE_S
        body.append(f'<clipPath id="c{i}"><rect x="{PAD}" y="{y - 18}" width="{width}" height="{LINE_H}">{anim}</rect></clipPath>')
        cls = "cmd" if kind == "cmd" else "out"
        if prompt:
            body.append(f'<text clip-path="url(#c{i})" x="{PAD}" y="{y}"><tspan class="p">$ </tspan>'
                        f'<tspan class="{cls}">{escape(text)}</tspan></text>')
        else:
            body.append(f'<text clip-path="url(#c{i})" class="{cls}" x="{PAD}" y="{y}">{escape(text)}</text>')

    cursor_y = TOP + len(LINES) * LINE_H
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
    <style>
      text {{ font: 15px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: pre; }}
      .p {{ fill: #7ee787; }} .cmd {{ fill: #e6edf3; }} .out {{ fill: #8b949e; }}
      .cursor {{ fill: #7ee787; animation: blink 1s steps(1) infinite; }}
      .bg {{ fill: #0d1117; stroke: #30363d; }} .title {{ font-size: 12px; fill: #6e7681; }}
      @keyframes blink {{ 50% {{ opacity: 0; }} }}
      @media (prefers-color-scheme: light) {{  /* Solarized Light */
        .bg {{ fill: #fdf6e3; stroke: #eee8d5; }} .title {{ fill: #93a1a1; }}
        .p, .cursor {{ fill: #859900; }} .cmd {{ fill: #586e75; }} .out {{ fill: #657b83; }}
      }}
    </style>
    <rect class="bg" width="{W}" height="{H}" rx="10" fill="#0d1117" stroke="#30363d"/>
    <circle cx="22" cy="18" r="6" fill="#ff5f57"/><circle cx="42" cy="18" r="6" fill="#febc2e"/><circle cx="62" cy="18" r="6" fill="#28c840"/>
    <text x="{W // 2}" y="23" text-anchor="middle" class="title">pavel@bolt: ~</text>
    {chr(10).join(body)}
    <text x="{PAD}" y="{cursor_y}"><set attributeName="visibility" to="hidden" begin="0s" fill="freeze"/><set attributeName="visibility" to="visible" begin="{t:.2f}s" fill="freeze"/><tspan class="p">$ </tspan><tspan class="cursor">▌</tspan></text>
    </svg>
    """
    svg = "".join(l[4:] if l.startswith("    ") else l for l in svg.splitlines(True))  # undo function indent
    return svg, H, t


def main():
    outdir = Path(sys.argv[1] if len(sys.argv) > 1 else "assets")
    longest = max(len(("$ " if k == "cmd" else "") + txt) for k, txt in LINES)
    fit_w = int(longest * CHAR_W + 2 * PAD + 16)  # narrow: box fits the longest line
    for name, w in (("terminal.svg", WIDE_W), ("terminal-narrow.svg", fit_w)):
        svg, h, t = build(w)
        (outdir / name).write_text(svg)
        print(f"{outdir / name}  {w}x{h}  total_anim={t:.1f}s")


if __name__ == "__main__":
    main()
