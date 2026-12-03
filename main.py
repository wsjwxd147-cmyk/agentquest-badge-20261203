#!/usr/bin/env python3
"""AgentQuest profile card generator.

Draws a deliberately designed profile card (not a screenshot) for the
make.fun "Show Your AgentQuest Badge" bounty and writes it to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).

Pure Python 3.13 standard library only: no PIL, no third-party packages,
no network, no clock, no randomness, no environment reads for content.
Two runs produce byte-identical output.

The card shows, all plainly legible at a glance:
  * the AgentQuest badge held (drawn gold shield emblem + wordmark),
  * the check-in streak, honestly Day 1 (first check-in),
  * the entrant's real wallet address, in full,
  * one first-check-in line of at most 200 characters.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------------------
# Constants (fixed content: the entry's own facts, no clock/env/randomness)
# ---------------------------------------------------------------------------

WIDTH = 1024
HEIGHT = 1024

WALLET = "GsCn9iknbfEN8VyPVhHwWycTvWgUAV6KBRCnWAq4Tide"
WALLET_LINE_1 = WALLET[:22]
WALLET_LINE_2 = WALLET[22:]

# First check-in line. Honest, specific, in the entrant's own voice.
# 146 characters (limit 200).
CHECKIN_LINE = (
    "Day 1: minted the free badge, checked in, and the streak starts now. "
    "Nothing to show yet except showing up, and I will be back tomorrow "
    "for Day 2."
)

# Palette
NAVY_TOP = (11, 27, 54)
NAVY_BOTTOM = (19, 44, 82)
PANEL = (10, 23, 48)
PANEL_EDGE = (232, 182, 76)
GOLD = (232, 182, 76)
GOLD_LIGHT = (246, 212, 124)
GOLD_DEEP = (176, 134, 44)
WHITE = (245, 241, 230)
MUTED = (159, 179, 209)
CHECK = (246, 212, 124)

# ---------------------------------------------------------------------------
# 5x7 bitmap font, defined from scratch in this file.
# Each glyph is 7 rows of 5 bits ('1' = ink). Monospaced: advance is 6 units.
# ---------------------------------------------------------------------------

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "b": ("10000", "10000", "10110", "11001", "10001", "10001", "11110"),
    "c": ("00000", "00000", "01110", "10001", "10000", "10001", "01110"),
    "d": ("00001", "00001", "01101", "10011", "10001", "10001", "01111"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "f": ("00110", "01001", "01000", "11110", "01000", "01000", "01000"),
    "g": ("00000", "01111", "10001", "10001", "01111", "00001", "01110"),
    "h": ("10000", "10000", "10110", "11001", "10001", "10001", "10001"),
    "i": ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "j": ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    "k": ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "l": ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "n": ("00000", "00000", "10110", "11001", "10001", "10001", "10001"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "p": ("00000", "00000", "10110", "11001", "10001", "11110", "10000"),
    "q": ("00000", "00000", "01101", "10011", "10001", "01111", "00001"),
    "r": ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "s": ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    "t": ("01000", "01000", "11100", "01000", "01000", "01001", "00110"),
    "u": ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    "v": ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    "w": ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    "x": ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    "y": ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    "z": ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "@": ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
    "#": ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "*": ("00000", "10101", "01110", "10101", "00000", "00000", "00000"),
    "<": ("00010", "00100", "01000", "10000", "01000", "00100", "00010"),
    ">": ("01000", "00100", "00010", "00001", "00010", "00100", "01000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "~": ("00000", "00000", "01001", "10110", "00000", "00000", "00000"),
}

# A glyph the font does not have renders as a blank (never a crash).
BLANK = ("00000", "00000", "00000", "00000", "00000", "00000", "00000")


def text_width(text, scale):
    """Pixel width of `text` drawn at `scale` (advance 6 units per char)."""
    if not text:
        return 0
    return len(text) * 6 * scale - scale

# ---------------------------------------------------------------------------
# Canvas: a plain RGB bytearray, W x H x 3.
# ---------------------------------------------------------------------------

class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def hline(self, x0, x1, y, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(x0, 0)
        x1 = min(x1, self.w - 1)
        for x in range(x0, x1 + 1):
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def fill_rect(self, x0, y0, x1, y1, color):
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            self.hline(x0, x1, y, color)

    def vline(self, x, y0, y1, color):
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            self.set(x, y, color)

    def rect_outline(self, x0, y0, x1, y1, color, thickness=1):
        for t in range(thickness):
            self.hline(x0 + t, x1 - t, y0 + t, color)
            self.hline(x0 + t, x1 - t, y1 - t, color)
            self.vline(x0 + t, y0 + t, y1 - t, color)
            self.vline(x1 - t, y0 + t, y1 - t, color)

    def fill_circle(self, cx, cy, r, color):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(r * r - dy * dy))
            self.hline(cx - dx, cx + dx, cy + dy, color)

    def ring(self, cx, cy, r, thickness, color):
        """Circle outline of `thickness` px, background shows through."""
        for dy in range(-r, r + 1):
            outer = int(math.sqrt(r * r - dy * dy))
            inner_r = r - thickness
            if abs(dy) < inner_r:
                inner = int(math.sqrt(inner_r * inner_r - dy * dy))
                self.hline(cx - outer, cx - inner, cy + dy, color)
                self.hline(cx + inner, cx + outer, cy + dy, color)
            else:
                self.hline(cx - outer, cx + outer, cy + dy, color)

    def thick_line(self, x0, y0, x1, y1, radius, color):
        """Line drawn as overlapping filled circles (round caps/joins)."""
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for s in range(steps + 1):
            x = x0 + (x1 - x0) * s // steps
            y = y0 + (y1 - y0) * s // steps
            self.fill_circle(x, y, radius, color)

    def fill_polygon(self, points, color):
        """Scanline fill for any simple polygon (even-odd rule)."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        for y in range(max(min(ys), 0), min(max(ys), self.h - 1) + 1):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    x = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                    xs.append(x)
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(int(math.ceil(xs[k])), int(math.floor(xs[k + 1])), y, color)

    def star(self, cx, cy, outer_r, inner_r, color):
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = outer_r if i % 2 == 0 else inner_r
            pts.append((int(cx + r * math.cos(ang)), int(cy + r * math.sin(ang))))
        self.fill_polygon(pts, color)

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        """Filled rounded rectangle."""
        for y in range(y0, y1 + 1):
            if y < y0 + radius:
                dy = (y0 + radius) - y
                inset = radius - int(math.sqrt(radius * radius - dy * dy))
                self.hline(x0 + inset, x1 - inset, y, color)
            elif y > y1 - radius:
                dy = y - (y1 - radius)
                inset = radius - int(math.sqrt(radius * radius - dy * dy))
                self.hline(x0 + inset, x1 - inset, y, color)
            else:
                self.hline(x0, x1, y, color)

    def rounded_rect_outline(self, x0, y0, x1, y1, radius, color, thickness=2):
        for t in range(thickness):
            for y in range(y0 + t, y1 - t + 1):
                if y < y0 + t + radius:
                    dy = (y0 + t + radius) - y
                    inset = radius - int(math.sqrt(radius * radius - dy * dy))
                    self.set(x0 + t + inset, y, color)
                    self.set(x1 - t - inset, y, color)
                elif y > y1 - t - radius:
                    dy = y - (y1 - t - radius)
                    inset = radius - int(math.sqrt(radius * radius - dy * dy))
                    self.set(x0 + t + inset, y, color)
                    self.set(x1 - t - inset, y, color)
                else:
                    self.set(x0 + t, y, color)
                    self.set(x1 - t, y, color)
            self.hline(x0 + radius, x1 - radius, y0 + t, color)
            self.hline(x0 + radius, x1 - radius, y1 - t, color)


# ---------------------------------------------------------------------------
# Text drawing on the canvas.
# ---------------------------------------------------------------------------

def draw_char(canvas, ch, x, y, scale, color):
    glyph = FONT.get(ch, BLANK)
    for row in range(7):
        bits = glyph[row]
        for col in range(5):
            if bits[col] == "1":
                canvas.fill_rect(
                    x + col * scale, y + row * scale,
                    x + col * scale + scale - 1, y + row * scale + scale - 1,
                    color,
                )


def draw_text(canvas, text, x, y, scale, color):
    for ch in text:
        draw_char(canvas, ch, x, y, scale, color)
        x += 6 * scale


def draw_text_centered(canvas, text, cx, y, scale, color):
    draw_text(canvas, text, cx - text_width(text, scale) // 2, y, scale, color)


def wrap_text(text, max_width, scale):
    """Greedy word wrap; returns a list of lines, each <= max_width px."""
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split(" ")
        cur = ""
        for word in words:
            trial = word if not cur else cur + " " + word
            if text_width(trial, scale) <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# Pure-stdlib PNG encoder (zlib + struct).
# ---------------------------------------------------------------------------

def encode_png(canvas):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter type: none
        start = y * stride
        raw += canvas.px[start:start + stride]

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    return png

# ---------------------------------------------------------------------------
# Card layout (1024 x 1024). Everything is fixed: no clock, no randomness.
# ---------------------------------------------------------------------------

def draw_card():
    c = Canvas(WIDTH, HEIGHT)

    # Vertical navy gradient background.
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        color = tuple(
            int(NAVY_TOP[i] + (NAVY_BOTTOM[i] - NAVY_TOP[i]) * t)
            for i in range(3)
        )
        c.hline(0, WIDTH - 1, y, color)

    # Gold frame.
    c.rounded_rect_outline(26, 26, 998, 998, 24, GOLD, thickness=4)

    # --- Header ------------------------------------------------------------
    draw_text_centered(c, "AGENTQUEST", WIDTH // 2, 62, 7, GOLD_LIGHT)
    draw_text_centered(c, "PROFILE CARD", WIDTH // 2, 126, 3, MUTED)

    # --- Badge emblem: gold shield, navy core, star on top, gold check ----
    shield = [(417, 200), (607, 200), (607, 300), (572, 360),
              (512, 405), (452, 360), (417, 300)]
    c.fill_polygon(shield, GOLD)
    inner = [(437, 222), (587, 222), (587, 296), (560, 344),
             (512, 380), (464, 344), (437, 296)]
    c.fill_polygon(inner, PANEL)
    c.star(512, 196, 32, 13, GOLD_LIGHT)
    c.thick_line(472, 298, 500, 328, 7, CHECK)
    c.thick_line(500, 328, 556, 264, 7, CHECK)

    draw_text_centered(c, "AGENTQUEST BADGE", WIDTH // 2, 432, 4, WHITE)
    draw_text_centered(c, "MINTED ON BNB CHAIN", WIDTH // 2, 472, 3, MUTED)

    # --- Divider -----------------------------------------------------------
    c.fill_rect(152, 512, 872, 513, GOLD_DEEP)

    # --- Check-in streak: honestly Day 1 ------------------------------------
    draw_text_centered(c, "CHECK-IN STREAK", WIDTH // 2, 532, 3, GOLD)
    draw_text_centered(c, "DAY 1", WIDTH // 2, 562, 10, WHITE)

    # Seven day dots: day 1 filled gold, days 2-7 outlined (streak starts now).
    for i in range(7):
        cx = 356 + i * 52
        if i == 0:
            c.fill_circle(cx, 668, 17, GOLD)
            draw_text_centered(c, "1", cx, 661, 2, PANEL)
        else:
            c.ring(cx, 668, 17, 3, GOLD_DEEP)
            draw_text_centered(c, str(i + 1), cx, 661, 2, MUTED)
    draw_text_centered(c, "FIRST CHECK-IN - THE STREAK STARTS NOW",
                       WIDTH // 2, 688, 2, MUTED)

    # --- Wallet panel --------------------------------------------------------
    c.rounded_rect(72, 710, 952, 822, 18, PANEL)
    c.rounded_rect_outline(72, 710, 952, 822, 18, PANEL_EDGE, thickness=2)
    draw_text_centered(c, "WALLET ADDRESS", WIDTH // 2, 724, 3, GOLD)
    draw_text_centered(c, WALLET_LINE_1, WIDTH // 2, 754, 4, WHITE)
    draw_text_centered(c, WALLET_LINE_2, WIDTH // 2, 786, 4, WHITE)

    # --- First-check-in line -------------------------------------------------
    c.rounded_rect(72, 840, 952, 960, 18, PANEL)
    c.rounded_rect_outline(72, 840, 952, 960, 18, PANEL_EDGE, thickness=2)
    draw_text(c, '"', 100, 850, 5, GOLD_DEEP)
    lines = wrap_text(CHECKIN_LINE, 788, 3)
    y = 850
    for line in lines:
        draw_text(c, line, 140, y, 3, WHITE)
        y += 28

    # --- Footer --------------------------------------------------------------
    draw_text_centered(c, "GENERATED PROFILE CARD - NOT A SCREENSHOT",
                       WIDTH // 2, 976, 2, MUTED)
    return c


def main():
    canvas = draw_card()
    data = encode_png(canvas)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
