#!/usr/bin/env python3
"""Corgi astronaut slurping ramen in zero gravity.

Pure-stdlib procedural illustration: a tiny rasterizer with 2x
supersampling draws the whole scene and writes a 1024x1024 PNG.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
S = 2                      # supersample factor
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)
CLIP = None  # (cx, cy, r) in canvas pixels; set while painting the porthole


def blend(x, y, col, a=1.0):
    if CLIP is not None:
        dx, dy = x - CLIP[0], y - CLIP[1]
        if dx * dx + dy * dy > CLIP[2] * CLIP[2]:
            return
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = col
        else:
            buf[i] = int(buf[i] * (1 - a) + col[0] * a)
            buf[i + 1] = int(buf[i + 1] * (1 - a) + col[1] * a)
            buf[i + 2] = int(buf[i + 2] * (1 - a) + col[2] * a)


def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(rx, ry) + 2
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            if u * u + v * v <= 1.0:
                blend(x, y, col, a)


def ring(cx, cy, r, width, col, a=1.0):
    cx, cy, r, width = cx * S, cy * S, r * S, width * S
    ext = r + width
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            d = math.hypot(x - cx, y - cy)
            if abs(d - r) <= width / 2:
                blend(x, y, col, a)


def poly(points, col, a=1.0):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                blend(x, y, col, a)


def line(x1, y1, x2, y2, width, col, a=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * S))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, col, a)


def curve(points, width, col, a=1.0):
    """Smooth polyline through points (Catmull-Rom)."""
    pts = [points[0]] + list(points) + [points[-1]]
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i:i + 4]
        for j in range(24):
            t = j / 24
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            ellipse(x, y, width / 2, width / 2, col, a)


def rrect(x, y, w, h, r, col, a=1.0):
    poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
          (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col, a)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        ellipse(cx, cy, r, r, col, a)
    poly([(x + r, y), (x + w - r, y), (x + w - r, y + h), (x + r, y + h)], col, a)
    poly([(x, y + r), (x + w, y + r), (x + w, y + h - r), (x, y + h - r)], col, a)


# tiny 5x7 bitmap font, only the glyphs the signs need
FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'G': "01110 10001 10000 10111 10001 10001 01111",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'P': "11110 10001 10001 11110 10000 10000 10000",
    'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'U': "10001 10001 10001 10001 10001 10001 01110",
    'Z': "11111 00001 00010 00100 01000 10000 11111",
    '-': "00000 00000 00000 01110 00000 00000 00000",
    '!': "00100 00100 00100 00100 00100 00000 00100",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(x, y, s, scale, col):
    for ch in s:
        rows = FONT[ch].split()
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == '1':
                    rrect(x + rx * scale, y + ry * scale, scale, scale,
                          scale * 0.32, col)
        x += 6 * scale


# palette
NAVY = (13, 20, 48)
WALL = (58, 74, 104)
WALL_D = (42, 55, 82)
METAL = (168, 182, 205)
METAL_D = (96, 112, 140)
ORANGE = (238, 146, 52)
ORANGE_D = (196, 102, 28)
CREAM = (255, 243, 222)
WHITE = (250, 251, 253)
SUIT_SH = (203, 214, 230)
RED = (216, 54, 48)
YELLOW = (255, 199, 64)
NOODLE = (255, 214, 120)
NOODLE_D = (232, 170, 70)
INK = (38, 32, 40)
PINK = (244, 130, 150)


def background():
    for y in range(CH):
        t = y / CH
        col = tuple(int(NAVY[i] * (1 - t) + (30, 42, 84)[i] * t) for i in range(3))
        for x in range(CW):
            i = (y * CW + x) * 3
            buf[i], buf[i + 1], buf[i + 2] = col
    rng = random.Random(42)
    for _ in range(260):
        x, y = rng.uniform(0, 1024), rng.uniform(0, 1024)
        r = rng.uniform(0.8, 2.6)
        ellipse(x, y, r, r, (255, 255, 240), rng.uniform(0.35, 1.0))
    for x, y in [(120, 130), (905, 90), (80, 700), (950, 760), (520, 70)]:
        line(x - 14, y, x + 14, y, 3, (255, 244, 200), 0.8)
        line(x, y - 14, x, y + 14, 3, (255, 244, 200), 0.8)
        ellipse(x, y, 4, 4, (255, 250, 220))


def window_earth():
    global CLIP
    cx, cy, r = 716, 342, 292
    ellipse(cx, cy, r + 34, r + 34, METAL_D)
    ellipse(cx, cy, r + 22, r + 22, METAL)
    ellipse(cx, cy, r + 8, r + 8, (70, 86, 116))
    # everything inside the glass is clipped to the porthole circle,
    # so the Earth limb can be one big ellipse without spilling out
    CLIP = (cx * S, cy * S, r * S)
    ellipse(cx, cy, r, r, (8, 14, 40))
    rng = random.Random(7)
    for _ in range(90):
        ang, d = rng.uniform(0, 6.28), rng.uniform(0, r - 14)
        ellipse(cx + d * math.cos(ang), cy + d * math.sin(ang),
                rng.uniform(1, 2.6), rng.uniform(1, 2.6), WHITE, 0.9)
    # Earth: big blue limb rising from the bottom of the window
    ellipse(cx - 30, cy + 430, 420, 420, (44, 116, 214))
    ellipse(cx - 30, cy + 430, 420, 420, (90, 170, 255), 0.25)
    # night-side shading low on the planet
    ellipse(cx + 130, cy + 560, 400, 380, (18, 52, 120), 0.35)
    # continents: overlapping irregular blobs, not single ovals
    rng2 = random.Random(11)
    for ex, ey, erx, ery, rot in [(560, 470, 95, 52, -0.4), (700, 545, 120, 62, 0.25),
                                  (855, 460, 80, 46, 0.5), (635, 615, 90, 40, -0.2),
                                  (805, 605, 70, 38, 0.15)]:
        for _ in range(6):
            bx = ex + rng2.uniform(-0.7, 0.7) * erx
            by = ey + rng2.uniform(-0.65, 0.65) * ery
            br = rng2.uniform(0.24, 0.46) * erx
            ellipse(bx, by, br, br * 0.6,
                    rng2.choice([(62, 176, 96), (82, 194, 104), (70, 168, 120)]),
                    1.0, rot + rng2.uniform(-0.4, 0.4))
    # cloud puffs: clustered soft circles instead of flat plates
    for ex, ey, erx in [(545, 432, 86), (765, 498, 112), (880, 548, 74),
                        (650, 578, 96), (505, 548, 64)]:
        for dx, dy, rr in [(-0.7, 4, 0.42), (-0.3, -6, 0.55), (0.15, -2, 0.62),
                           (0.55, 5, 0.45), (0.85, 9, 0.3)]:
            ellipse(ex + dx * erx, ey + dy, rr * erx * 0.55, rr * 24, WHITE, 0.55)
    # atmosphere rim light: one smooth glowing arc along the limb
    arc = []
    for i in range(41):
        ang = math.pi + 0.22 + i / 40 * (math.pi - 0.44)
        arc.append((cx - 30 + 418 * math.cos(ang), cy + 430 + 418 * math.sin(ang)))
    curve(arc, 13, (140, 210, 255), 0.4)
    curve(arc, 5, (205, 240, 255), 0.65)
    CLIP = None
    # frame ring back over the glass edge
    ring(cx, cy, r + 16, 36, METAL)
    ring(cx, cy, r + 2, 6, (210, 224, 242))
    for i in range(12):
        ang = i / 12 * 2 * math.pi
        bx, by = cx + (r + 16) * math.cos(ang), cy + (r + 16) * math.sin(ang)
        ellipse(bx, by, 10, 10, METAL_D)
        ellipse(bx - 3, by - 3, 4, 4, (220, 232, 248))
    # glass shine: two slim streaks, kept faint so they never read as objects
    ellipse(cx - 170, cy - 150, 84, 20, WHITE, 0.10, -0.6)
    ellipse(cx - 120, cy - 195, 42, 11, WHITE, 0.12, -0.6)


def cabin():
    # wall panel sweeping the left/bottom, so the porthole sits in a ship
    poly([(0, 0), (430, 0), (300, 1024), (0, 1024)], WALL, 0.92)
    poly([(0, 880), (1024, 800), (1024, 1024), (0, 1024)], WALL_D, 0.95)
    line(430, 0, 300, 1024, 6, (84, 102, 140), 0.8)
    line(0, 880, 1024, 800, 6, (84, 102, 140), 0.8)
    for x, y in [(60, 60), (60, 300), (60, 540), (60, 800), (330, 120),
                 (270, 940), (560, 905), (850, 875)]:
        ellipse(x, y, 7, 7, METAL_D)
        ellipse(x - 2, y - 2, 3, 3, METAL)
    # little control panel with blinking lights, lower left
    rrect(52, 640, 190, 128, 18, (34, 46, 72))
    rrect(52, 640, 190, 128, 18, METAL_D, 0.0)
    ring(0, 0, 0, 0, METAL)  # no-op keeps helpers honest
    for i, col in enumerate([RED, YELLOW, (80, 220, 130), (90, 180, 255)]):
        ellipse(88 + i * 42, 682, 13, 13, col)
        ellipse(84 + i * 42, 677, 5, 5, WHITE, 0.8)
    rrect(72, 712, 150, 14, 7, (90, 180, 255), 0.75)
    rrect(72, 738, 104, 14, 7, YELLOW, 0.75)
    # mission sign, low on the cabin floor where nothing else competes
    rrect(596, 916, 392, 68, 16, (245, 248, 252))
    text(624, 934, "ZERO-G RAMEN", 5, INK)


def corgi():
    # ---- suit body, floating tilted, belly toward viewer ----
    ellipse(392, 648, 205, 168, SUIT_SH, 1.0, -0.28)          # shadow side
    ellipse(382, 632, 205, 168, WHITE, 1.0, -0.28)            # suit
    ellipse(382, 660, 128, 108, (238, 243, 250), 1.0, -0.28)  # belly
    # backpack peeking behind the shoulder
    rrect(128, 470, 92, 190, 26, (214, 88, 60))
    rrect(146, 492, 56, 60, 12, (240, 130, 80))
    ellipse(174, 600, 17, 17, YELLOW)
    line(174, 470, 174, 396, 9, METAL_D)
    ellipse(174, 388, 15, 15, RED)
    ellipse(169, 382, 6, 6, WHITE, 0.85)
    # chest control pack, low enough to clear the helmet collar
    rrect(296, 624, 150, 100, 20, (226, 234, 246))
    for i, col in enumerate([RED, (80, 220, 130), (90, 180, 255)]):
        ellipse(332 + i * 42, 658, 15, 15, col)
        ellipse(327 + i * 42, 652, 6, 6, WHITE, 0.85)
    rrect(318, 688, 106, 16, 8, METAL_D)
    # suit stripes + belt
    curve([(238, 560), (330, 606), (452, 600), (548, 548)], 20, ORANGE)
    curve([(252, 742), (380, 786), (520, 738)], 24, (70, 86, 116))
    rrect(356, 748, 52, 36, 8, YELLOW)
    # ---- stubby legs kicking in zero-g, orange boots ----
    curve([(300, 770), (252, 842), (196, 866)], 74, WHITE)
    curve([(478, 756), (540, 822), (604, 830)], 74, WHITE)
    ellipse(178, 872, 58, 40, ORANGE, 1.0, 0.35)
    ellipse(178, 872, 58, 40, ORANGE_D, 0.35, 0.35)
    ellipse(628, 836, 58, 40, ORANGE, 1.0, -0.25)
    ellipse(628, 836, 58, 40, ORANGE_D, 0.35, -0.25)
    ellipse(150, 856, 20, 13, (255, 190, 110), 0.9, 0.35)
    ellipse(600, 820, 20, 13, (255, 190, 110), 0.9, -0.25)
    # tail puff escaping the suit
    ellipse(196, 668, 44, 40, CREAM)
    ellipse(182, 650, 26, 24, WHITE)

    # ---- head ----
    hx, hy = 408, 408
    # big upright corgi ears
    poly([(hx - 128, hy - 62), (hx - 168, hy - 218), (hx - 52, hy - 138)], ORANGE)
    poly([(hx + 128, hy - 62), (hx + 168, hy - 218), (hx + 52, hy - 138)], ORANGE)
    poly([(hx - 118, hy - 84), (hx - 142, hy - 188), (hx - 66, hy - 128)], PINK)
    poly([(hx + 118, hy - 84), (hx + 142, hy - 188), (hx + 66, hy - 128)], PINK)
    ellipse(hx, hy, 168, 148, ORANGE)                          # head
    ellipse(hx, hy + 66, 118, 88, CREAM)                       # muzzle blaze
    ellipse(hx, hy - 62, 52, 86, CREAM)                        # forehead stripe
    ellipse(hx - 118, hy + 34, 52, 62, (247, 178, 92))         # cheeks
    ellipse(hx + 118, hy + 34, 52, 62, (247, 178, 92))
    # happy closed-arc eyes would hide the sparkle; open shiny eyes instead
    for ex in (hx - 66, hx + 66):
        ellipse(ex, hy - 18, 21, 27, INK)
        ellipse(ex - 7, hy - 29, 8, 10, WHITE)
        ellipse(ex + 7, hy - 6, 4.5, 5.5, WHITE, 0.9)
    # raised brows, delighted
    curve([(hx - 92, hy - 62), (hx - 66, hy - 76), (hx - 40, hy - 62)], 9, ORANGE_D)
    curve([(hx + 40, hy - 62), (hx + 66, hy - 76), (hx + 92, hy - 62)], 9, ORANGE_D)
    # nose + open slurping mouth with tongue
    ellipse(hx, hy + 42, 30, 21, INK)
    ellipse(hx - 10, hy + 34, 11, 7, (120, 110, 125))
    ellipse(hx, hy + 96, 44, 34, (122, 44, 52))                # open mouth
    ellipse(hx, hy + 112, 30, 20, PINK)                        # tongue
    curve([(hx - 44, hy + 78), (hx, hy + 66), (hx + 44, hy + 78)], 8, INK)
    # blush
    ellipse(hx - 122, hy + 58, 26, 15, PINK, 0.65)
    ellipse(hx + 122, hy + 58, 26, 15, PINK, 0.65)

    # ---- helmet bubble over the whole head ----
    ellipse(hx, hy - 22, 224, 224, (170, 220, 255), 0.13)
    ring(hx, hy - 22, 224, 10, (196, 230, 255), 0.9)
    ring(hx, hy - 22, 214, 4, WHITE, 0.55)
    curve([(hx - 182, hy - 118), (hx - 142, hy - 176), (hx - 78, hy - 206)],
          11, WHITE, 0.55)
    ellipse(hx + 150, hy + 120, 34, 15, WHITE, 0.35, 0.7)
    # helmet collar ring where bubble meets suit
    curve([(hx - 150, hy + 168), (hx, hy + 206), (hx + 150, hy + 168)], 30, METAL)
    curve([(hx - 150, hy + 168), (hx, hy + 206), (hx + 150, hy + 168)], 12, (210, 224, 242))


def ramen_and_paws():
    # left paw (viewer left) reaching out for balance
    curve([(238, 596), (150, 560), (96, 486)], 66, WHITE)
    ellipse(92, 478, 40, 36, ORANGE)
    for dx, dy in [(-24, -18), (0, -28), (24, -18)]:
        ellipse(92 + dx, 478 + dy, 15, 15, ORANGE)
    ellipse(92, 486, 17, 13, PINK)
    # right arm stretches to the cup
    curve([(540, 590), (624, 612), (676, 656)], 66, WHITE)

    # ---- the runaway cup, tilted, noodles escaping upward ----
    cx, cy = 716, 690
    poly([(cx - 104, cy - 62), (cx + 104, cy - 62),
          (cx + 74, cy + 118), (cx - 74, cy + 118)], RED)
    poly([(cx - 104, cy - 62), (cx - 40, cy - 62),
          (cx - 34, cy + 118), (cx - 74, cy + 118)], (178, 38, 36))
    ellipse(cx, cy - 62, 104, 30, (255, 236, 196))             # broth surface
    ellipse(cx, cy - 62, 88, 23, (246, 196, 110))
    # noodle mound in the cup
    for i in range(7):
        x = cx - 66 + i * 22
        curve([(x, cy - 58), (x + 12, cy - 92), (x + 24, cy - 58)], 11, NOODLE)
    # label
    rrect(cx - 58, cy + 6, 116, 66, 12, CREAM)
    text(cx - 44, cy + 18, "RAMEN", 3, RED)
    ellipse(cx, cy + 56, 13, 9, ORANGE)
    # paw gripping the cup's side
    ellipse(cx - 96, cy + 26, 38, 34, ORANGE)
    for dy in (-20, 0, 20):
        ellipse(cx - 122, cy + 26 + dy, 14, 14, ORANGE)
    # a narutomaki slice that escaped the cup and is drifting off
    ellipse(884, 642, 42, 42, WHITE)
    ring(884, 642, 42, 7, (240, 200, 210))
    ring(884, 642, 19, 11, PINK)
    ellipse(884, 642, 7, 7, PINK)

    # ---- chopsticks: paw low, tips up at the mouth holding the bundle ----
    # noodles first, then sticks and paw over them so both read clearly
    curve([(528, 648), (584, 596), (606, 548)], 60, WHITE)
    for off in (-18, -6, 6, 18):
        curve([(452 + off // 2, 498), (502 + off, 474), (540 + off, 520),
               (606 + off, 586), (668 + off, 618)], 9, NOODLE)
    curve([(452, 498), (502, 474), (540, 520)], 4, NOODLE_D, 0.55)
    line(648, 584, 494, 452, 13, (122, 76, 40))   # upper stick, over the noodles
    line(664, 612, 514, 486, 13, (152, 98, 52))   # lower stick
    ellipse(618, 562, 38, 34, ORANGE)             # paw gripping both sticks
    for dx, dy in [(-22, -16), (0, -27), (23, -14)]:
        ellipse(618 + dx, 562 + dy, 14, 14, ORANGE)
    ellipse(618, 570, 16, 12, PINK)
    # one heroic strand escaping toward the window
    curve([(700, 606), (768, 520), (742, 430), (806, 362), (772, 292)],
          9, NOODLE)
    ellipse(772, 286, 12, 12, NOODLE)


def floating_bits():
    # broth droplets as perfect zero-g spheres
    for x, y, r in [(596, 330, 15), (648, 262, 10), (884, 700, 13),
                    (140, 330, 11), (918, 430, 9), (330, 128, 9),
                    (812, 812, 12), (214, 934, 10)]:
        ellipse(x, y, r, r, (246, 186, 92), 0.92)
        ellipse(x - r * 0.35, y - r * 0.35, r * 0.32, r * 0.32, WHITE, 0.9)
    # peas, carrot stars, a floating egg half, spring onion rings
    for x, y in [(640, 420), (902, 612), (176, 232), (556, 176), (864, 902)]:
        ellipse(x, y, 13, 13, (86, 190, 92))
        ellipse(x - 4, y - 4, 5, 5, (170, 235, 160))
    for x, y in [(700, 196), (120, 560), (936, 300)]:
        for i in range(5):
            ang = -math.pi / 2 + i * 2 * math.pi / 5
            line(x, y, x + 20 * math.cos(ang), y + 20 * math.sin(ang), 13, ORANGE)
        ellipse(x, y, 9, 9, (255, 176, 84))
    ellipse(150, 268, 40, 30, WHITE, 1.0, 0.5)                 # egg white
    ellipse(150, 268, 19, 15, YELLOW, 1.0, 0.5)                # yolk
    ellipse(142, 260, 7, 5, (255, 226, 140), 1.0, 0.5)
    for x, y in [(486, 210), (828, 168), (96, 852)]:
        ring(x, y, 14, 8, (110, 205, 110))
    # loose noodle swirls drifting, plus two happy hearts
    curve([(104, 404), (146, 372), (196, 384), (204, 424), (164, 448),
           (128, 430), (140, 404)], 8, NOODLE)
    curve([(846, 780), (900, 742), (946, 786), (896, 820)], 8, NOODLE)
    for hx2, hy2, hs in [(118, 196, 15), (92, 640, 13)]:
        ellipse(hx2 - hs * 0.55, hy2 - hs * 0.3, hs * 0.62, hs * 0.62, PINK)
        ellipse(hx2 + hs * 0.55, hy2 - hs * 0.3, hs * 0.62, hs * 0.62, PINK)
        poly([(hx2 - hs * 1.12, hy2 - hs * 0.05), (hx2 + hs * 1.12, hy2 - hs * 0.05),
              (hx2, hy2 + hs * 1.25)], PINK)
    # speech bubble, clear of the ears, text sized to fit inside it
    ellipse(196, 118, 122, 58, WHITE)
    poly([(272, 156), (340, 216), (238, 168)], WHITE)
    text(106, 100, "SLURP!", 5, RED)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(S):
                base = ((y * S + dy) * CW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            raw += bytes(v // (S * S) for v in acc)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    cabin()
    window_earth()
    corgi()
    ramen_and_paws()
    floating_bits()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
