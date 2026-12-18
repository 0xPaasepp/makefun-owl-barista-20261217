#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Pure-stdlib flat-vector storybook illustration, rendered with a small
scanline rasterizer at 2x supersampling and downscaled to 1024x1024 PNG.
One tiny owl in a cafe apron, one eye half-shut, feathers ruffled,
pouring steamed milk into a big ceramic mug -- and the heart it makes
comes out hilariously crooked. No text, no logos, no known characters.
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS
buf = bytearray(W * H * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def poly(pts, col):
    """Scanline polygon fill; points in 1024-space."""
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = p[i]
            x2, yy2 = p[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, int(xs[i]), int(xs[i + 1]), col)


def ellipse(cx, cy, rx, ry, col):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(max(0, int(cy - ry)), min(H - 1, int(cy + ry)) + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, int(cx - dx), int(cx + dx), col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def ring(cx, cy, rx, ry, w, col):
    """Ellipse outline of width w (1024-space)."""
    steps = max(48, int(rx * 1.2))
    for i in range(steps):
        a = 2 * math.pi * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), w / 2, col)


def capsule(x1, y1, x2, y2, w, col):
    """Thick line segment with round caps."""
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(d / 3))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    steps = max(16, int(abs(a1 - a0) * rx / 3))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], pt[0], pt[1], w, col)
        prev = pt


def bez(p0, p1, p2, p3, steps=36):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def stroke(pts, w, col):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col)


def blob(segments, col):
    """Filled shape from chained cubic beziers; each segment is (p1, p2, p3)
    continuing from the previous end, first segment starts with p0 given."""
    pts = []
    cur = segments[0]
    for seg in segments[1:]:
        pts.extend(bez(cur, seg[0], seg[1], seg[2])[:-1])
        cur = seg[2]
    poly(pts, col)
    return pts


def rrect(x, y, w, h, r, col):
    poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
          (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def vgrad(y0, y1, top, bottom):
    for y in range(int(y0 * SS), int(y1 * SS)):
        t = (y / SS - y0) / max(1.0, y1 - y0)
        span(y, 0, W - 1, mix(top, bottom, min(1.0, max(0.0, t))))


# ---- palette -------------------------------------------------------------
INK = C("#5E3D27")        # warm brown outline
WALL_T, WALL_B = C("#F9E8C9"), C("#F0D2A4")
SKY_T, SKY_B = C("#FFE9BE"), C("#FFC98F")
SUN = C("#FFB84D")
HILL1, HILL2 = C("#E8A87C"), C("#D98E6A")
WOOD_T, WOOD_F, WOOD_L = C("#C08A55"), C("#8A5A36"), C("#74482A")
OWL, OWL_D, OWL_XD = C("#A06B45"), C("#82532F"), C("#6E4426")
CREAM, FACE = C("#F3DFC0"), C("#F8EACD")
CHEEK = C("#F0A58E")
BEAK, BEAK_D = C("#E8933C"), C("#C9732A")
APRON, APRON_D = C("#7FA08A"), C("#5F7F6B")
MUG, MUG_D = C("#C9553E"), C("#A63E2B")
COFFEE, COFFEE_D, FOAM = C("#7A4A28"), C("#5F3719"), C("#F7E5C3")
STEEL, STEEL_D = C("#CBD6DD"), C("#9FB0BA")
MILK = C("#FFFBF0")
TEAL, MUSTARD, BERRY = C("#4E7E7A"), C("#E3A93C"), C("#B84A5E")
LEAF, LEAF_D = C("#6E9E5A"), C("#527A42")
ZZZ = C("#7E93B8")


def background():
    vgrad(0, 1024, WALL_T, WALL_B)
    # soft morning light pool behind the owl
    for r, t in ((430, 0.16), (340, 0.14), (255, 0.12)):
        ellipse(470, 430, r, r * 0.92, mix(WALL_B, C("#FFF3D6"), t + 0.25))

    # arched window, left: dawn sky, sun, hills, two birds
    wx, wy, ww, wh = 64, 84, 300, 452
    rrect(wx - 14, wy - 14, ww + 28, wh + 28, 150, C("#A9744A"))
    # sky clipped by hand: stacked spans inside the arch
    for i in range(wh):
        y = wy + i
        t = i / wh
        half = ww / 2
        if i < ww / 2:
            dy = ww / 2 - i
            half = math.sqrt(max(0.0, (ww / 2) ** 2 - dy * dy))
        span(int(y * SS), int((wx + ww / 2 - half) * SS),
             int((wx + ww / 2 + half) * SS), mix(SKY_T, SKY_B, t))
        span(int(y * SS) + 1, int((wx + ww / 2 - half) * SS),
             int((wx + ww / 2 + half) * SS), mix(SKY_T, SKY_B, t))
    circle(wx + 96, wy + 150, 52, SUN)
    circle(wx + 96, wy + 150, 66, mix(SKY_T, SUN, 0.35))
    circle(wx + 96, wy + 150, 52, SUN)
    blob([(wx, wy + 356), ((wx + 90, wy + 300), (wx + 170, wy + 380),
          (wx + ww, wy + 330)), ((wx + ww, wy + 420), (wx + ww, wy + wh),
          (wx + ww, wy + wh)), ((wx, wy + wh), (wx, wy + 420),
          (wx, wy + 356))], HILL1)
    blob([(wx, wy + 420), ((wx + 110, wy + 372), (wx + 210, wy + 440),
          (wx + ww, wy + 404)), ((wx + ww, wy + 460), (wx + ww, wy + wh),
          (wx + ww, wy + wh)), ((wx, wy + wh), (wx, wy + 460),
          (wx, wy + 420))], HILL2)
    for bx, by, s in ((wx + 196, wy + 116, 15), (wx + 238, wy + 150, 11)):
        arc(bx - s, by, s, s * 0.62, math.pi * 1.08, math.pi * 1.92, 4.5, INK)
        arc(bx + s, by, s, s * 0.62, math.pi * 1.08, math.pi * 1.92, 4.5, INK)
    # window frame cross + sill with a tiny plant
    capsule(wx + ww / 2, wy + 6, wx + ww / 2, wy + wh, 13, C("#A9744A"))
    capsule(wx + 4, wy + 252, wx + ww - 4, wy + 252, 13, C("#A9744A"))
    rrect(wx - 26, wy + wh + 8, ww + 52, 22, 9, C("#8A5A36"))
    poly([(wx + 226, wy + wh - 34), (wx + 276, wy + wh - 34),
          (wx + 268, wy + wh + 10), (wx + 234, wy + wh + 10)], MUG)
    for a, ln in ((-0.9, 44), (-0.45, 56), (0.0, 62), (0.45, 54), (0.9, 42)):
        ex = wx + 251 + ln * math.sin(a)
        ey = wy + wh - 34 - ln * math.cos(a)
        capsule(wx + 251, wy + wh - 30, ex, ey, 7, LEAF_D)
        ellipse(ex, ey, 13, 8, LEAF)

    # shelves, right: jars, stacked cups, a teapot
    for sy in (206, 338):
        rrect(648, sy, 330, 16, 7, C("#A9744A"))
        poly([(676, sy + 16), (696, sy + 16), (676, sy + 44)], WOOD_L)
        poly([(924, sy + 16), (944, sy + 16), (944, sy + 44)], WOOD_L)
    jar_cols = [TEAL, MUSTARD, BERRY]
    for i, jc in enumerate(jar_cols):
        jx = 676 + i * 78
        rrect(jx, 128, 58, 78, 12, jc)
        rrect(jx + 6, 112, 46, 20, 8, WOOD_L)
        ellipse(jx + 29, 168, 17, 21, mix(jc, C("#FFFFFF"), 0.35))
    # teapot on top shelf
    ellipse(936, 172, 42, 34, TEAL)
    blob([(902, 158), ((880, 146), (866, 158), (862, 176)),
          ((874, 180), (892, 178), (904, 180))], TEAL)
    arc(972, 166, 20, 24, -1.2, 1.5, 9, TEAL)
    circle(936, 134, 9, MUSTARD)
    for i in range(3):  # stacked cups, lower shelf
        cx = 700 + i * 92
        poly([(cx - 30, 292), (cx + 30, 292), (cx + 24, 338),
              (cx - 24, 338)], [C("#E8B04B"), C("#D97B6B"), TEAL][i])
        ellipse(cx, 292, 30, 8, mix(CREAM, INK, 0.18))
        arc(cx + 32, 314, 13, 15, -1.3, 1.3, 7,
            [C("#E8B04B"), C("#D97B6B"), TEAL][i])
    # menu board with a chalk heart (no words, just the doodle)
    rrect(806, 386, 168, 128, 12, C("#8A5A36"))
    rrect(818, 398, 144, 104, 8, C("#41544C"))
    heart_pts(890, 438, 30, 0.0, 1.0, 1.0, C("#F3E9D2"))
    for i, ln in enumerate((96, 68)):
        capsule(890 - ln / 2, 476 + i * 16, 890 + ln / 2, 476 + i * 16, 5,
                C("#C9D6CC"))

    # pendant lamps with warm glow
    for lx in (492, 742):
        capsule(lx, 0, lx, 96, 6, INK)
        for r, t in ((72, 0.02), (50, 0.03), (32, 0.05)):
            circle(lx, 150, r, mix(WALL_T, C("#FFD98A"), t + 0.03))
        poly([(lx - 52, 148), (lx + 52, 148), (lx + 22, 92),
              (lx - 22, 92)], MUSTARD)
        ellipse(lx, 148, 52, 11, C("#C78F2A"))
        circle(lx, 156, 15, C("#FFE9A8"))

    # bunting across the top
    cols = [BERRY, MUSTARD, TEAL, C("#E8836B"), APRON]
    pts = bez((-20, 26), (300, 108), (720, 108), (1044, 20), 60)
    stroke(pts, 5, INK)
    for i in range(11):
        t = 0.04 + i * 0.092
        u = 1 - t
        x = u**3 * -20 + 3 * u * u * t * 300 + 3 * u * t * t * 720 + t**3 * 1044
        y = u**3 * 26 + 3 * u * u * t * 108 + 3 * u * t * t * 108 + t**3 * 20
        poly([(x - 27, y), (x + 27, y), (x, y + 52)], cols[i % len(cols)])


def heart_pts(cx, cy, s, rot, sx, sy, col, crook=0.0):
    """Parametric heart. crook>0 fattens the left lobe, starves the right
    and bends the tail sideways -- the whole joke, in one parameter."""
    pts = []
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t) -
             2 * math.cos(3 * t) - math.cos(4 * t))
        if crook:
            if x < 0:
                x *= 1 + 0.42 * crook
                y += 1.3 * crook * (-x / 16)
            else:
                x *= 1 - 0.38 * crook
                y -= 1.9 * crook * (x / 16)
            if y < -4:  # tail curls off to one side
                x += crook * (-y - 4) * 0.5
        x, y = x * sx, -y * sy
        ca, sa = math.cos(rot), math.sin(rot)
        pts.append((cx + (x * ca - y * sa) * s / 16,
                    cy + (x * sa + y * ca) * s / 16))
    poly(pts, col)
    return pts


def counter():
    # back edge + top surface + plank front
    poly([(0, 716), (1024, 716), (1024, 776), (0, 776)], WOOD_T)
    poly([(0, 716), (1024, 716), (1024, 732), (0, 732)],
         mix(WOOD_T, C("#FFFFFF"), 0.22))
    poly([(0, 776), (1024, 776), (1024, 1024), (0, 1024)], WOOD_F)
    for x in range(64, 1024, 128):
        capsule(x, 790, x, 1024, 6, WOOD_L)
    capsule(0, 782, 1024, 782, 7, WOOD_L)
    # wood grain swirls on the top
    for gx, gy in ((120, 748), (330, 758), (560, 744), (930, 756)):
        arc(gx, gy, 34, 7, 0.15, math.pi - 0.15, 4, mix(WOOD_T, WOOD_L, 0.5))


def blob_pts(segments):
    pts, cur = [], segments[0]
    for seg in segments[1:]:
        pts.extend(bez(cur, seg[0], seg[1], seg[2])[:-1])
        cur = seg[2]
    return pts


def scaled(pts, cx, cy, k):
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in pts]


def feather(x, y, s, rot, col):
    """One small stray feather: leaf shape with a centre shaft."""
    pts = []
    for i in range(25):
        t = i / 24
        wdt = math.sin(t * math.pi) * 0.34 * s
        pts.append((-wdt, (t - 0.5) * s))
    for i in range(24, -1, -1):
        t = i / 24
        wdt = math.sin(t * math.pi) * 0.34 * s
        pts.append((wdt, (t - 0.5) * s))
    ca, sa = math.cos(rot), math.sin(rot)
    poly([(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts], col)
    capsule(x + 0.42 * s * sa, y - 0.42 * s * ca,
            x - 0.42 * s * sa, y + 0.42 * s * ca, 3.5, mix(col, INK, 0.45))


def zed(x, y, s, col):
    """A sleepy Z, drawn with three strokes."""
    capsule(x - s / 2, y - s / 2, x + s / 2, y - s / 2, s * 0.20, col)
    capsule(x + s / 2, y - s / 2, x - s / 2, y + s / 2, s * 0.20, col)
    capsule(x - s / 2, y + s / 2, x + s / 2, y + s / 2, s * 0.20, col)


def owl():
    cx = 408
    # tail feathers peeking out bottom-left
    for dx, dy, rot in ((-172, 656, 0.85), (-152, 688, 0.55)):
        feather(cx + dx, dy, 76, rot, OWL_XD)
    # left wing flung out for balance, tip up and clear of the body
    wing_l = blob_pts([(272, 536), ((196, 524), (140, 448), (146, 356)),
                       ((196, 408), (244, 462), (298, 496)),
                       ((306, 548), (290, 556), (272, 536))])
    poly(scaled(wing_l, 224, 456, 1.05), INK)
    poly(wing_l, OWL_D)
    for i in range(3):  # wing feather grooves
        arc(206 - i * 6, 470 - i * 30, 34 - i * 5, 56 - i * 8,
            math.pi * 0.72, math.pi * 1.45, 5, OWL_XD)
    feather(150, 338, 44, -0.9, OWL_D)  # wing-tip feather flicking up
    # body: one round sleepy blob, ink outline via scaled copy
    body = blob_pts([(cx, 218), ((540, 218), (596, 340), (592, 478)),
                     ((588, 612), (520, 706), (cx, 710)),
                     ((296, 706), (228, 612), (224, 478)),
                     ((220, 340), (276, 218), (cx, 218))])
    poly(scaled(body, cx, 470, 1.028), INK)
    poly(body, OWL)
    # side shading + speckled feather flecks
    blob([(560, 330), ((596, 420), (590, 560), (528, 656)),
          ((556, 540), (556, 420), (560, 330))], mix(OWL, OWL_D, 0.55))
    for fx, fy in ((262, 520), (248, 584), (282, 640), (556, 600),
                   (540, 652), (268, 452)):
        arc(fx, fy, 15, 10, 0.15, math.pi - 0.15, 5, OWL_D)
    # ruffled ear tufts: left one up, right one flopped over
    for pts in ([(296, 252), (262, 168), (318, 214), (322, 152),
                 (352, 222), (330, 262)],
                [(492, 228), (540, 158), (552, 228), (606, 196),
                 (566, 262), (516, 262)]):
        poly(scaled(pts, cx, 300, 1.04), INK)
        poly(pts, OWL_D)
    feather(636, 300, 54, 0.7, CREAM)      # one feather escaping
    feather(196, 640, 46, -0.5, CREAM)     # and one already lost

    # face discs
    ellipse(348, 402, 90, 96, FACE)
    ellipse(484, 402, 90, 96, FACE)
    ellipse(cx + 8, 446, 74, 62, FACE)
    # brow feather tufts, one higher than the other (earnest!)
    stroke(bez((288, 330), (322, 306), (362, 304), (394, 326)), 13, OWL_D)
    stroke(bez((446, 318), (482, 292), (526, 292), (556, 316)), 13, OWL_D)

    # LEFT eye: half-shut, heavy lid, only a sleepy crescent showing
    circle(348, 408, 37, INK)
    circle(348, 408, 33, C("#3A2618"))
    circle(336, 430, 8, C("#FFFFFF"))
    blob([(306, 372), ((330, 344), (372, 344), (392, 374)),
          ((386, 408), (366, 424), (348, 424)),
          ((326, 424), (310, 404), (306, 372))], mix(FACE, OWL, 0.42))
    arc(349, 396, 44, 34, math.pi * 0.12, math.pi * 0.88, 8, INK)
    for lx, ly, a in ((312, 412, 2.5), (348, 428, 1.57), (386, 412, 0.65)):
        capsule(lx, ly, lx + 15 * math.cos(a), ly + 15 * math.sin(a), 6, INK)
    arc(348, 462, 34, 14, math.pi * 0.15, math.pi * 0.85, 5,
        mix(FACE, OWL, 0.5))  # under-eye bag

    # RIGHT eye: open, drowsy, pupil locked down on the mug
    circle(484, 404, 39, INK)
    circle(484, 404, 35, C("#FFFFFF"))
    circle(497, 415, 25, C("#6B4226"))
    circle(500, 418, 14, C("#2E1B0E"))
    circle(491, 406, 7, C("#FFFFFF"))
    blob([(440, 366), ((466, 338), (508, 338), (528, 368)),
          ((518, 384), (500, 390), (484, 390)),
          ((462, 390), (446, 382), (440, 366))], mix(FACE, OWL, 0.42))
    arc(484, 364, 46, 30, math.pi * 0.10, math.pi * 0.90, 8, INK)
    arc(484, 458, 34, 14, math.pi * 0.15, math.pi * 0.85, 5,
        mix(FACE, OWL, 0.5))

    # cheeks, beak slightly open, tongue tip out in concentration
    ellipse(282, 468, 32, 19, mix(FACE, CHEEK, 0.75))
    ellipse(550, 468, 32, 19, mix(FACE, CHEEK, 0.75))
    poly([(388, 446), (448, 446), (418, 492)], BEAK_D)
    poly([(390, 444), (446, 444), (418, 482)], BEAK)
    ellipse(450, 474, 17, 10, C("#E87A8A"))
    capsule(440, 467, 460, 481, 5, C("#C9556B"))

    # belly + chest fluff zigzag
    ellipse(cx, 604, 122, 112, CREAM)
    zig = [(cx - 84 + i * 24, 512 + (14 if i % 2 else 0)) for i in range(8)]
    stroke(zig, 9, mix(CREAM, OWL, 0.35))

    # apron: shoulder straps, bib, waist ties, pocket, coffee stain, bow
    capsule(338, 498, 324, 468, 13, APRON_D)
    capsule(478, 498, 492, 468, 13, APRON_D)
    bib = blob_pts([(330, 490), ((322, 580), (306, 656), (300, 706)),
                    ((360, 722), (456, 722), (516, 706)),
                    ((510, 656), (494, 580), (486, 490)),
                    ((436, 500), (380, 500), (330, 490))])
    poly(scaled(bib, cx, 606, 1.03), INK)
    poly(bib, APRON)
    blob([(486, 492), ((494, 580), (510, 656), (516, 706)),
          ((488, 712), (476, 700), (474, 640)),
          ((472, 570), (476, 520), (486, 492))], mix(APRON, APRON_D, 0.6))
    capsule(312, 566, 504, 566, 10, APRON_D)          # waist strap
    rrect(362, 596, 92, 76, 12, mix(APRON, C("#FFFFFF"), 0.22))
    rrect(362, 596, 92, 20, 9, APRON_D)
    heart_pts(408, 642, 21, 0.0, 1.0, 1.0, BERRY)     # stitched heart
    for sx, sy, sr in ((472, 636, 15), (490, 652, 9), (458, 656, 7)):
        circle(sx, sy, sr, mix(COFFEE, APRON, 0.35))  # coffee stain
    for sgn in (-1, 1):                                # bow at the side
        poly([(306, 566), (306 + sgn * 46, 538), (306 + sgn * 50, 594)],
             APRON_D)
    circle(306, 566, 13, APRON_D)
    capsule(300, 578, 282, 632, 11, APRON_D)
    capsule(314, 578, 322, 630, 11, APRON_D)

    # right wing reaching out to the pitcher handle
    wing_r = blob_pts([(548, 520), ((596, 500), (624, 486), (640, 478)),
                       ((640, 512), (612, 540), (574, 562)),
                       ((552, 556), (542, 540), (548, 520))])
    poly(scaled(wing_r, 590, 520, 1.06), INK)
    poly(wing_r, OWL_D)
    for i in range(3):
        arc(584, 512 + i * 16, 34 - i * 6, 12, -0.4, 1.5, 5, OWL_XD)

    # feet on the counter, toes splayed
    for fx in (344, 472):
        capsule(fx, 694, fx, 722, 17, BEAK_D)
        for a in (-0.85, -0.3, 0.3, 0.85):
            capsule(fx, 722, fx + 34 * math.sin(a), 722 + 15 * math.cos(a),
                    13, BEAK)
    # sleepy Zzz drifting up over the window
    zed(246, 272, 30, ZZZ)
    zed(200, 204, 42, ZZZ)
    zed(140, 122, 58, ZZZ)


def mug_and_latte():
    mx, my = 692, 648          # mug centre / latte surface centre
    # saucer + shadow
    ellipse(mx, 906, 248, 36, mix(WOOD_F, INK, 0.35))
    ellipse(mx, 894, 240, 35, CREAM)
    ellipse(mx, 890, 196, 27, mix(CREAM, INK, 0.14))
    # handle (drawn first; body covers its left half, hole shows counter)
    ring(902, 752, 62, 82, 34, INK)
    ring(902, 752, 62, 82, 26, MUG)
    ring(902, 752, 62, 82, 10, mix(MUG, C("#FFFFFF"), 0.25))
    # body
    body = blob_pts([(mx - 196, my), ((mx - 190, 770), (mx - 168, 856),
                     (mx - 118, 884)), ((mx - 40, 902), (mx + 40, 902),
                     (mx + 118, 884)), ((mx + 168, 856), (mx + 190, 770),
                     (mx + 196, my)), ((mx + 110, my + 40), (mx - 110, my + 40),
                     (mx - 196, my))])
    poly(scaled(body, mx, 770, 1.022), INK)
    poly(body, MUG)
    blob([(mx + 120, my + 26), ((mx + 168, 760), (mx + 160, 850),
          (mx + 112, 882)), ((mx + 138, 780), (mx + 134, 690),
          (mx + 120, my + 26))], mix(MUG, MUG_D, 0.65))
    blob([(mx - 176, my + 30), ((mx - 172, 740), (mx - 156, 830),
          (mx - 124, 872)), ((mx - 148, 760), (mx - 152, 680),
          (mx - 176, my + 30))], mix(MUG, C("#FFFFFF"), 0.20))
    heart_pts(mx, 792, 40, 0.0, 1.0, 1.0, CREAM)   # little emblem heart
    # rim + coffee surface
    ellipse(mx, my, 196, 64, INK)
    ellipse(mx, my, 190, 60, CREAM)
    ellipse(mx, my, 176, 53, COFFEE)
    ellipse(mx - 30, my - 8, 120, 34, mix(COFFEE, COFFEE_D, 0.45))
    ring(mx, my, 158, 46, 9, mix(FOAM, COFFEE, 0.45))
    # THE crooked heart, built by hand so the gag reads at a glance:
    # one fat proud lobe, one small lobe slumped lower, and a tail that
    # bends off to the side like it is trying to lie down and sleep too.
    def crooked_heart(grow, col):
        body = blob_pts([(mx - 118 - grow, my - 14),
                         ((mx - 116 - grow, my + 26), (mx - 40, my + 44),
                          (mx + 34, my + 46 + grow)),          # bent tail
                         ((mx + 66, my + 30), (mx + 88 + grow, my + 8),
                          (mx + 86 + grow, my - 8)),
                         ((mx + 40, my + 2), (mx - 6, my - 2),
                          (mx - 34, my - 16 - grow)),          # the notch
                         ((mx - 74, my - 26 - grow), (mx - 110 - grow, my - 24),
                          (mx - 118 - grow, my - 14))])
        poly(body, col)
        ellipse(mx - 66, my - 18, 58 + grow, 33 + grow * 0.7, col)  # fat lobe
        ellipse(mx + 54, my - 4, 36 + grow, 23 + grow * 0.7, col)   # slumped
    crooked_heart(7, COFFEE_D)
    crooked_heart(0, FOAM)
    ellipse(mx - 84, my - 30, 24, 9, mix(FOAM, C("#FFFFFF"), 0.6))
    # stray foam blobs + one drip escaping over the front rim
    for fx, fy, fr in ((mx - 138, my + 16, 13), (mx + 128, my - 20, 10),
                       (mx + 96, my + 28, 8), (mx - 96, my - 26, 9)):
        ellipse(fx, fy, fr, fr * 0.45, FOAM)
    capsule(mx - 128, my + 44, mx - 122, my + 108, 15, FOAM)
    circle(mx - 121, my + 118, 11, FOAM)
    return mx, my


def pitcher_and_stream(mx, my):
    # steel milk pitcher, tipped hard, held by the owl's right wing
    jug = blob_pts([(596, 420), ((650, 398), (700, 420), (716, 462)),
                    ((724, 512), (700, 556), (660, 572)),
                    ((616, 584), (580, 560), (572, 512)),
                    ((566, 466), (576, 434), (596, 420))])
    poly(scaled(jug, 646, 496, 1.045), INK)
    poly(jug, STEEL)
    blob([(680, 424), ((712, 452), (720, 512), (692, 554)),
          ((700, 500), (698, 452), (680, 424))], mix(STEEL, STEEL_D, 0.7))
    blob([(588, 442), ((580, 486), (584, 532), (606, 560)),
          ((592, 512), (590, 472), (588, 442))], mix(STEEL, C("#FFFFFF"), 0.5))
    # open top with milk sloshing to the lip, spout pointing at the mug
    ellipse(648, 428, 62, 24, STEEL_D)
    ellipse(654, 430, 54, 19, MILK)
    poly([(700, 414), (748, 448), (706, 466)], STEEL)
    poly([(700, 414), (748, 448), (706, 466)], STEEL)
    capsule(706, 424, 742, 448, 9, STEEL_D)
    # handle, gripped by the owl's wing-tip feathers
    arc(578, 492, 30, 44, math.pi * 0.55, math.pi * 1.55, 15, INK)
    arc(578, 492, 30, 44, math.pi * 0.55, math.pi * 1.55, 9, STEEL_D)
    for tx, ty, rot in ((560, 468, -0.5), (554, 500, 0.1)):
        feather(tx, ty, 42, rot, OWL_D)
    # the wobbly milk stream: one smooth ribbon, thinning as it falls,
    # landing off-centre on the heart's starved little lobe
    pts = bez((742, 452), (722, 522), (744, 588), (mx + 34, my - 6), 40)
    left, right = [], []
    for i, (px, py) in enumerate(pts):
        qx, qy = pts[min(i + 1, len(pts) - 1)]
        dx, dy = qx - px, qy - py
        ln = math.hypot(dx, dy) or 1.0
        half = (15 - 7 * i / len(pts)) / 2
        left.append((px - dy / ln * half, py + dx / ln * half))
        right.append((px + dy / ln * half, py - dx / ln * half))
    poly(left + right[::-1], MILK)
    stroke(pts[::6], 4, mix(MILK, COFFEE, 0.30))
    # splash crown where it lands
    for a, ln in ((-2.4, 26), (-1.8, 34), (-1.1, 30), (-0.5, 22)):
        ex = mx + 34 + ln * math.cos(a)
        ey = my - 8 + ln * math.sin(a) * 0.7
        capsule(mx + 34, my - 8, ex, ey, 7, MILK)
        circle(ex, ey, 6, MILK)
    ring(mx + 34, my - 2, 34, 11, 6, MILK)
    # two droplets that missed entirely, on the counter top
    ellipse(956, 746, 16, 7, MILK)
    ellipse(992, 762, 10, 5, MILK)


def props():
    # croissant on a plate, front-left
    ellipse(172, 896, 128, 30, mix(WOOD_F, INK, 0.35))
    ellipse(172, 884, 124, 29, CREAM)
    ellipse(172, 880, 92, 21, mix(CREAM, INK, 0.14))
    for dx, dy, rx, ry in ((-72, 856, 34, 24), (-38, 838, 40, 30),
                           (0, 832, 44, 33), (38, 838, 40, 30),
                           (72, 856, 34, 24)):
        ellipse(172 + dx, dy, rx, ry, C("#D99A4E"))
        ellipse(172 + dx, dy - 7, rx * 0.72, ry * 0.62, C("#EDB96E"))
    for dx in (-52, -18, 18, 52):
        arc(172 + dx, 846, 12, 24, -1.2, 1.2, 5, C("#B5794A"))
    # sugar cubes + scattered coffee beans
    for sx, sy in ((430, 896), (472, 906), (452, 868)):
        rrect(sx - 20, sy - 18, 40, 36, 8, mix(CREAM, INK, 0.25))
        rrect(sx - 20, sy - 22, 40, 36, 8, C("#FFFFFF"))
    for bx, by, rot in ((96, 748, 0.6), (150, 764, -0.4), (330, 756, 1.1),
                        (486, 760, 0.3), (452, 764, -0.8), (70, 764, 0.9)):
        ellipse(bx, by, 17, 12, COFFEE_D)
        capsule(bx - 12 * math.cos(rot), by - 12 * math.sin(rot),
                bx + 12 * math.cos(rot), by + 12 * math.sin(rot), 4,
                mix(COFFEE_D, C("#000000"), 0.4))
    # spoon resting right of the saucer
    capsule(946, 862, 986, 946, 13, STEEL_D)
    ellipse(938, 848, 26, 34, STEEL)
    ellipse(938, 848, 17, 25, mix(STEEL, C("#FFFFFF"), 0.45))
    # (steam omitted on purpose: the Zzz already sell the sleepiness)


def draw():
    background()
    counter()
    ellipse(408, 734, 212, 26, mix(WOOD_T, INK, 0.30))   # owl shadow
    owl()
    mx, my = mug_and_latte()
    pitcher_and_stream(mx, my)
    props()


def downscale():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        for x in range(1024):
            i = 2 * x * 3
            o = (y * 1024 + x) * 3
            for ch in range(3):
                out[o + ch] = (buf[r0 + i + ch] + buf[r0 + i + 3 + ch] +
                               buf[r1 + i + ch] + buf[r1 + i + 3 + ch] +
                               2) // 4
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * 3072:(y + 1) * 3072]
                   for y in range(1024))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rgb = downscale()
    path = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png(path, rgb)
    except OSError:
        path = "entry.png"
        size = write_png(path, rgb)
    print(f"wrote {path}: 1024x1024, {size} bytes")


if __name__ == "__main__":
    main()
