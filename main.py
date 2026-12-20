#!/usr/bin/env python3
"""Deny Everything: a cat on a keyboard, caught mid-crime.

Pure-stdlib rasteriser (2x supersampled) writing one 1024x1024 PNG.
The gag, readable at thumbnail size: huge innocent cat face glancing
sideways, one paw raised in theatrical denial, the other paw still
planted on a glowing ENTER key, gibberish glowing on the monitor
behind it -- and a little SENT pill proving the message already went.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
PW, PH = W * S, H * S
buf = bytearray(PW * PH * 3)

# palette (r, g, b)
WALL   = (24, 38, 64)
WALL2  = (32, 52, 84)
BEZEL  = (16, 20, 30)
SCREEN = (196, 240, 232)
SCREEN2 = (150, 222, 214)
INK    = (18, 42, 52)
ORANGE = (245, 146, 44)
ORANGE_D = (214, 104, 26)
CREAM  = (255, 236, 205)
PINK   = (244, 114, 140)
PINK_D = (214, 74, 104)
WHITE  = (255, 255, 255)
BLACK  = (24, 18, 16)
KEY    = (238, 240, 246)
KEY_D  = (178, 186, 204)
KBODY  = (44, 50, 70)
GREEN  = (46, 204, 113)
YELLOW = (255, 209, 60)
RED    = (232, 62, 62)
TEAL_TXT = (10, 110, 96)


def _set(x, y, c):
    if 0 <= x < PW and 0 <= y < PH:
        i = (y * PW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    row = bytes(c) * max(0, x1 - x0)
    for y in range(max(0, y0), min(PH, y1)):
        i = (y * PW + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry) + 1
    for y in range(max(0, y0), min(PH, y1)):
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        xa, xb = int(cx - dx), int(cx + dx)
        row = bytes(c) * max(0, xb - xa)
        i = (y * PW + max(0, xa)) * 3
        buf[i:i + len(row)] = row


def poly(points, c):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(PH, int(max(ys)) + 1)):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa, xb = int(xs[i]), int(xs[i + 1])
            row = bytes(c) * max(0, xb - xa)
            j = (y * PW + max(0, xa)) * 3
            buf[j:j + len(row)] = row


def line(x1, y1, x2, y2, w, c):
    """Thick round-capped segment."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length * w / 2, dx / length * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], c)
    ellipse(x1, y1, w / 2, w / 2, c)
    ellipse(x2, y2, w / 2, w / 2, c)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, c)


# --- tiny 5x7 bitmap font, only the glyphs the picture needs ---------
FONT = {
    'a': ["     ", "     ", " ####", "    #", " #####", "#   #", " ####"],
    's': ["     ", "     ", " ####", "#    ", " ### ", "    #", "#### "],
    'd': ["    #", "    #", " ####", "#   #", "#   #", "#   #", " ####"],
    'f': ["  ## ", " #   ", "#### ", " #   ", " #   ", " #   ", " #   "],
    'g': ["     ", "     ", " ####", "#   #", "#   #", " ####", "    #"],
    'h': ["#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#   #"],
    'j': ["    #", "     ", "   ##", "    #", "    #", "#   #", " ### "],
    'k': ["#    ", "#    ", "#  # ", "# #  ", "##   ", "# #  ", "#  # "],
    'l': ["##   ", " #   ", " #   ", " #   ", " #   ", " #   ", "###  "],
    ';': ["     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", " #   "],
    'E': ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    'N': ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
    'T': ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    'R': ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
    'S': [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
    ' ': ["     "] * 7,
}


def text(x, y, s, scale, c):
    """Draw s with its top-left at (x, y); scale = pixels per font cell."""
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for gy, row in enumerate(glyph):
            for gx, cell in enumerate(row):
                if cell == '#':
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale, c)
        cx += 6 * scale
    return cx - x


def text_w(s, scale):
    return len(s) * 6 * scale - scale


# --- scene ------------------------------------------------------------
def draw():
    # wall with a soft glow pool behind the monitor
    rect(0, 0, W, H, WALL)
    ellipse(512, 330, 560, 360, WALL2)

    # monitor: dark bezel, glowing screen
    rrect(52, 36, 972, 548, 34, BEZEL)
    rrect(84, 68, 940, 516, 22, SCREEN)
    rect(84, 68, 940, 150, SCREEN2)

    # gibberish the cat just typed, huge across the top of the screen
    text(104, 96, "asdfghjkl;;", 10, INK)
    # second, smaller line peeking out at the sides of the head
    text(104, 216, ";;;;", 9, INK)
    text(724, 216, "asdf", 9, INK)
    text(104, 306, "jkl;", 9, INK)
    text(724, 306, ";;;;", 9, INK)

    # SENT pill stuck over the monitor's top-right corner: the twist.
    # The denial is pointless -- the message already went.
    rrect(726, 18, 986, 104, 43, GREEN)
    rrect(726, 18, 986, 104, 43, GREEN)
    text(762, 40, "SENT", 7, WHITE)
    line(908, 62, 928, 82, 12, WHITE)
    line(928, 82, 956, 40, 12, WHITE)

    # cat body: a loaf sitting squarely on the keyboard
    ellipse(512, 800, 330, 230, ORANGE)
    ellipse(512, 850, 210, 160, CREAM)

    # ears (behind the head disc, tips up into the screen glow)
    poly([(238, 330), (268, 92), (430, 210)], ORANGE)
    poly([(786, 330), (756, 92), (594, 210)], ORANGE)
    poly([(282, 292), (296, 160), (388, 224)], PINK)
    poly([(742, 292), (728, 160), (636, 224)], PINK)

    # huge head
    ellipse(512, 452, 336, 292, ORANGE)
    # forehead stripes
    for sx in (420, 512, 604):
        line(sx, 176, sx, 238, 26, ORANGE_D)
    line(330, 216, 366, 268, 22, ORANGE_D)
    line(694, 216, 658, 268, 22, ORANGE_D)
    # cream muzzle
    ellipse(512, 592, 196, 122, CREAM)

    # raised denial paw, viewer-left, palm out beside the face
    line(300, 760, 168, 560, 96, ORANGE)
    ellipse(150, 508, 86, 100, ORANGE)
    ellipse(150, 536, 46, 52, PINK)                    # main pad
    for tx, ty in ((92, 446), (138, 428), (184, 440), (214, 476)):
        ellipse(tx, ty, 22, 28, PINK)                  # toe beans

    # keyboard in the foreground, cat sitting on it
    poly([(30, 1024), (96, 792), (928, 792), (994, 1024)], KBODY)
    # key rows in perspective
    rows = [(812, 852, 74), (864, 910, 84), (922, 976, 96)]
    for ri, (yt, yb, kw) in enumerate(rows):
        x = 120 - ri * 22
        while x < 880:
            rrect(x, yt, x + kw - 12, yb, 10, KEY)
            rect(x, yb - 8, x + kw - 12, yb, KEY_D)
            x += kw
    # space bar
    rrect(330, 986, 694, 1024, 10, KEY)

    # haunches planted on the keys either side
    ellipse(258, 858, 118, 82, ORANGE)
    ellipse(766, 858, 118, 82, ORANGE)
    for hx in (258, 766):
        for off in (-44, 0, 44):
            line(hx + off, 900, hx + off, 928, 9, ORANGE_D)

    # glowing ENTER key, foreground right, under the guilty paw;
    # label sits left of the paw so it stays readable
    ellipse(756, 946, 204, 96, YELLOW)                 # glow halo
    rrect(574, 876, 928, 1004, 18, GREEN)
    text(590, 918, "ENTER", 5, WHITE)

    # front leg down to ENTER, paw still planted on its right end
    line(664, 740, 798, 900, 92, ORANGE)
    ellipse(816, 922, 94, 66, ORANGE)
    for off in (-52, -18, 18, 52):
        line(816 + off, 952, 816 + off, 982, 10, ORANGE_D)

    # face: wide innocent eyes glancing sideways, away from the paw
    for ex in (384, 640):
        ellipse(ex, 452, 92, 104, WHITE)
        ellipse(ex - 34, 430, 40, 52, BLACK)           # pupils look left
        ellipse(ex - 48, 406, 15, 19, WHITE)           # catchlights
        ellipse(ex - 18, 452, 8, 10, WHITE)
    # raised innocent brows
    line(300, 330, 452, 306, 20, ORANGE_D)
    line(724, 330, 572, 306, 20, ORANGE_D)
    # nose and a tiny flat "who, me?" mouth
    poly([(478, 556), (546, 556), (512, 592)], PINK_D)
    line(512, 592, 512, 616, 10, BLACK)
    line(512, 616, 472, 606, 10, BLACK)
    line(512, 616, 552, 606, 10, BLACK)
    # whiskers
    for wy, tilt in ((560, -26), (596, 0), (632, 26)):
        line(330, wy, 150, wy + tilt, 8, WHITE)
        line(694, wy, 874, wy + tilt, 8, WHITE)
    # guilty sweat drop
    ellipse(830, 300, 26, 38, SCREEN2)
    poly([(806, 292), (854, 292), (830, 238)], SCREEN2)
    # denial wave: motion ticks beside the raised paw, "wasn't me"
    for mx, my, ang in ((52, 392, -0.7), (38, 478, 0.0), (56, 566, 0.7)):
        line(mx, my, mx + 44 * math.cos(ang), my + 44 * math.sin(ang),
             13, YELLOW)


def save_png(path):
    # box-downsample the supersampled buffer
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * PW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = S * S
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    draw()
    save_png("/output/entry.png")
