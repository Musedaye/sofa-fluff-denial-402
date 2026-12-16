import os
import math
import struct
import zlib


W = H = 512
S = 2
OUT_W = OUT_H = W * S

INK = (70, 45, 35, 255)
TEAL = (19, 83, 82, 255)
TEAL_DARK = (13, 61, 62, 255)
TEAL_LIGHT = (42, 111, 105, 255)
CREAM = (250, 235, 197, 255)
CREAM_SHADE = (238, 213, 166, 255)
GOLD = (235, 176, 67, 255)
GOLD_DARK = (196, 126, 42, 255)
WOOD = (203, 135, 64, 255)
WALL = (248, 224, 177, 255)
FLOOR = (232, 192, 126, 255)
WHITE = (255, 249, 224, 255)
BLACK = (25, 24, 22, 255)


class Raster:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.px = bytearray(width * height * 4)

    def clear(self, color):
        row = bytes(color) * self.width
        for y in range(self.height):
            start = y * self.width * 4
            self.px[start:start + self.width * 4] = row

    def put(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 4
            self.px[i:i + 4] = bytes(color)

    def rect(self, box, color, stroke=None, sw=1):
        x0, y0, x1, y1 = box
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], color, stroke, sw)

    def ellipse(self, box, color, stroke=None, sw=1):
        x0, y0, x1, y1 = [int(round(v * S)) for v in box]
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        cx = (x0 + x1) * 0.5
        cy = (y0 + y1) * 0.5
        rx = max(1.0, (x1 - x0) * 0.5)
        ry = max(1.0, (y1 - y0) * 0.5)
        fill = stroke if stroke is not None else color
        for y in range(max(0, y0), min(self.height, y1 + 1)):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * (1.0 - dy * dy) ** 0.5
            left = max(0, int(cx - dx))
            right = min(self.width - 1, int(cx + dx))
            for x in range(left, right + 1):
                self.put(x, y, fill)
        if stroke is not None:
            inset = max(1, int(sw * S))
            ix0, iy0, ix1, iy1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
            if ix1 > ix0 and iy1 > iy0:
                self.ellipse((ix0 / S, iy0 / S, ix1 / S, iy1 / S), color)

    def circle(self, cx, cy, r, color, stroke=None, sw=1):
        self.ellipse((cx - r, cy - r, cx + r, cy + r), color, stroke, sw)

    def poly(self, points, color, stroke=None, sw=1):
        pts = [(int(round(x * S)), int(round(y * S))) for x, y in points]
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y_min = max(0, min(ys))
        y_max = min(self.height - 1, max(ys))
        for y in range(y_min, y_max + 1):
            scan_y = y + 0.5
            xs = []
            for i, (x1, y1) in enumerate(pts):
                x2, y2 = pts[(i + 1) % len(pts)]
                if y1 == y2:
                    continue
                if (y1 <= scan_y < y2) or (y2 <= scan_y < y1):
                    xs.append(x1 + (scan_y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                left = max(0, int(xs[i]))
                right = min(self.width - 1, int(xs[i + 1]))
                for x in range(left, right + 1):
                    self.put(x, y, color)
        if stroke is not None:
            self.line(points + [points[0]], stroke, sw)

    def line(self, points, color, width=1):
        if len(points) < 2:
            return
        radius = max(0.5, width * 0.5)
        for a, b in zip(points, points[1:]):
            x1, y1 = a
            x2, y2 = b
            dx = x2 - x1
            dy = y2 - y1
            length = max(abs(dx), abs(dy), 1.0)
            steps = int(length * 2) + 1
            for k in range(steps + 1):
                t = k / steps
                self.circle(x1 + dx * t, y1 + dy * t, radius, color)


def scn(draw, pts, fill, stroke=INK, sw=3):
    draw.poly(pts, fill, stroke, sw)


def ell(draw, box, fill, stroke=INK, sw=3):
    draw.ellipse(box, fill, stroke, sw)


def blob(draw, cx, cy, rx, ry, color=CREAM, stroke=INK, sw=2):
    ell(draw, (cx - rx, cy - ry, cx + rx, cy + ry), color, stroke, sw)


def paw(draw, x, y, scale=1.0, color=CREAM, stroke=INK):
    blob(draw, x, y + 5 * scale, 10 * scale, 8 * scale, color, stroke, 2)
    blob(draw, x - 8 * scale, y - 4 * scale, 4 * scale, 5 * scale, color, stroke, 2)
    blob(draw, x, y - 7 * scale, 4 * scale, 5 * scale, color, stroke, 2)
    blob(draw, x + 8 * scale, y - 4 * scale, 4 * scale, 5 * scale, color, stroke, 2)


def pawprint(draw, x, y, scale=1.0):
    for dx, dy, r in [(-7, -7, 4), (0, -10, 4), (7, -7, 4)]:
        blob(draw, x + dx * scale, y + dy * scale, r * scale, r * scale, CREAM_SHADE, INK, 1.5)
    blob(draw, x, y + 2 * scale, 9 * scale, 7 * scale, CREAM_SHADE, INK, 1.5)


def fluff_burst(draw, x, y, scale=1.0, flip=1):
    pts = [(x - 18 * scale, y + 4 * scale), (x - 9 * scale, y - 6 * scale),
           (x - 11 * scale, y - 18 * scale), (x - 1 * scale, y - 11 * scale),
           (x + 7 * scale, y - 23 * scale), (x + 10 * scale, y - 8 * scale),
           (x + 21 * scale, y - 12 * scale), (x + 16 * scale, y),
           (x + 24 * scale, y + 9 * scale), (x + 8 * scale, y + 8 * scale),
           (x + 4 * scale, y + 19 * scale), (x - 5 * scale, y + 8 * scale)]
    if flip < 0:
        pts = [(2 * x - px, py) for px, py in pts]
    scn(draw, pts, CREAM, INK, 2)


def cushion_tear(draw, x, y, flip=1):
    # Dark ripped lining, outward-folded teal fabric, and bursting stuffing.
    pts = [(x - 21, y - 18), (x - 7, y - 25), (x + 1, y - 15),
           (x + 12, y - 22), (x + 20, y - 7), (x + 13, y + 2),
           (x + 23, y + 15), (x + 8, y + 25), (x - 2, y + 14),
           (x - 13, y + 23), (x - 24, y + 8), (x - 15, y - 3)]
    flap_a = [(x - 18, y - 8), (x - 38, y - 22), (x - 32, y + 1),
              (x - 22, y + 9)]
    flap_b = [(x + 18, y + 2), (x + 38, y - 9), (x + 31, y + 16),
              (x + 15, y + 12)]
    if flip < 0:
        pts = [(2 * x - px, py) for px, py in pts]
        flap_a = [(2 * x - px, py) for px, py in flap_a]
        flap_b = [(2 * x - px, py) for px, py in flap_b]
    scn(draw, flap_a, TEAL_LIGHT, INK, 3)
    scn(draw, flap_b, TEAL, INK, 3)
    scn(draw, pts, INK, INK, 2)
    for ox, oy, rx, ry in [(-9, -4, 8, 7), (2, -8, 9, 8),
                           (10, 2, 7, 8), (-2, 8, 9, 7), (-12, 6, 6, 7)]:
        if flip < 0:
            ox = -ox
        blob(draw, x + ox, y + oy, rx, ry, CREAM, INK, 1.5)


def cloud_cluster(draw, x, y, scale=1.0, fill=CREAM, outline=True):
    # A soft, connected puff: overlapping circles have no interior outlines.
    circles = [(-19, 5, 15), (-8, -5, 17), (7, -8, 19),
               (22, 0, 15), (12, 10, 17), (-5, 12, 17)]
    for cx, cy, r in circles:
        draw.circle(x + cx * scale, y + cy * scale, r * scale, fill)
    if outline:
        # Trace only exposed circle arcs, so touching lobes form one clean edge.
        for i, (cx, cy, r) in enumerate(circles):
            other = circles[:i] + circles[i + 1:]
            angles = [2 * math.pi * k / 96 for k in range(97)]
            points = [(x + (cx + r * math.cos(a)) * scale,
                       y + (cy + r * math.sin(a)) * scale)
                      for a in angles]
            for k in range(96):
                a = (angles[k] + angles[k + 1]) * 0.5
                mx = cx + r * math.cos(a)
                my = cy + r * math.sin(a)
                if any((mx - ox) ** 2 + (my - oy) ** 2 < rr ** 2
                       for ox, oy, rr in other):
                    continue
                draw.line([points[k], points[k + 1]], INK, max(1.2, 1.8 * scale))


def draw_letter(draw, x, y, ch, unit=2.0, color=INK):
    glyphs = {
        'A': ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
        'E': ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
        'M': ['10001', '11011', '10101', '10101', '10001', '10001', '10001'],
        'N': ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
        'S': ['01111', '10000', '10000', '01110', '00001', '00001', '11110'],
        'T': ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
        'W': ['10001', '10001', '10001', '10101', '10101', '11011', '10001'],
        "'": ['00100', '00100', '00000', '00000', '00000', '00000', '00000'],
    }
    grid = glyphs.get(ch, ['00000'] * 7)
    for row, bits in enumerate(grid):
        for col, bit in enumerate(bits):
            if bit == '1':
                draw.rect((x + col * unit, y + row * unit,
                           x + (col + 1) * unit, y + (row + 1) * unit), color)


def draw_text(draw, x, y, text, unit=2.0, gap=2.0):
    cursor = x
    for ch in text:
        draw_letter(draw, cursor, y, ch, unit)
        cursor += 5 * unit + gap


def make_scene():
    draw = Raster(OUT_W, OUT_H)
    draw.clear(WALL)
    draw.rect((0, 365, 512, 512), FLOOR)
    draw.line([(0, 365), (512, 365)], GOLD_DARK, 3)
    draw.rect((0, 0, 512, 12), CREAM_SHADE)

    # Crooked wall picture, retained as a small warm accent.
    scn(draw, [(28, 35), (118, 25), (132, 90), (40, 103)], GOLD_DARK, INK, 4)
    scn(draw, [(42, 43), (108, 34), (119, 79), (51, 89)], CREAM, INK, 2)
    scn(draw, [(52, 54), (103, 47), (109, 73), (57, 81)], GOLD, None, 0)
    draw.line([(60, 70), (74, 53), (87, 69), (98, 54)], CREAM_SHADE, 3)

    # A complete sofa: back cushions, visible seams, rolled arms, seat and base.
    scn(draw, [(23, 111), (489, 111), (497, 319), (15, 319)], TEAL_DARK, INK, 5)
    ell(draw, (20, 132, 112, 319), TEAL, INK, 5)
    ell(draw, (400, 132, 492, 319), TEAL, INK, 5)
    scn(draw, [(82, 116), (249, 119), (250, 260), (82, 267)], TEAL, INK, 4)
    scn(draw, [(263, 119), (430, 116), (430, 267), (263, 260)], TEAL, INK, 4)
    draw.line([(96, 133), (231, 135), (232, 246)], TEAL_LIGHT, 3)
    draw.line([(416, 133), (281, 135), (280, 246)], TEAL_LIGHT, 3)
    draw.line([(90, 274), (422, 274)], TEAL_DARK, 4)
    scn(draw, [(28, 300), (484, 300), (478, 350), (34, 350)], TEAL, INK, 5)
    draw.line([(42, 338), (470, 338)], TEAL_DARK, 4)

    # Large cushion tears in the exposed wings remain visible around the dog.
    cushion_tear(draw, 126, 190, 1)
    cushion_tear(draw, 386, 190, -1)
    draw.line([(107, 306), (122, 319), (113, 330), (132, 342),
               (124, 351)], INK, 5)
    draw.line([(399, 304), (385, 316), (397, 328), (380, 340),
               (388, 351)], INK, 5)

    # Ragged central upholstery tear with exposed dark lining and seams.
    scn(draw, [(235, 101), (250, 116), (243, 128), (258, 141), (246, 154),
               (264, 169), (251, 183), (270, 199), (253, 221), (239, 204),
               (228, 214), (218, 196), (230, 179), (215, 163), (231, 149),
               (218, 133), (234, 123)], TEAL_DARK, INK, 3)
    for x, y, sc in [(201, 111, .72), (307, 108, .70), (192, 178, .65),
                     (310, 205, .70), (226, 105, .55), (286, 105, .55),
                     (29, 125, .75), (481, 125, .75)]:
        cloud_cluster(draw, x, y, sc)

    # Detached cushion button and a few drifting cloud puffs.
    ell(draw, (164, 273, 183, 292), GOLD, INK, 2)
    draw.line([(169, 278), (178, 287)], GOLD_DARK, 2)
    draw.line([(178, 278), (169, 287)], GOLD_DARK, 2)
    for x, y, sc in [(48, 202, .65), (465, 208, .66), (77, 286, .58),
                     (444, 278, .62), (140, 100, .5), (365, 96, .52)]:
        cloud_cluster(draw, x, y, sc)

    # Soft stuffing hill rises to roughly y=780 in the 1024px image.
    hill = [(0, 395), (22, 391), (43, 397), (65, 388), (87, 395),
            (110, 390), (135, 398), (158, 389), (183, 397), (206, 390),
            (232, 398), (256, 388), (281, 397), (307, 389), (332, 398),
            (357, 388), (382, 397), (407, 389), (433, 397), (457, 390),
            (485, 398), (512, 392), (512, 512), (0, 512)]
    scn(draw, hill, CREAM, INK, 4)
    for x, y, sc in [(31, 397, .58), (91, 400, .61), (151, 397, .60),
                     (211, 400, .62), (273, 397, .62), (337, 400, .62),
                     (400, 397, .62), (468, 400, .62), (35, 449, .85),
                     (111, 462, .92), (198, 449, .88), (285, 464, .96),
                     (374, 448, .91), (466, 462, .90), (72, 477, .72),
                     (174, 477, .75), (282, 476, .78), (389, 477, .75),
                     (489, 477, .68)]:
        cloud_cluster(draw, x, y, sc, outline=(y < 470))

    # Sitting dog in full: curling tail, haunches, chest, straight legs and paws.
    draw.line([(363, 358), (383, 359), (400, 370), (405, 386),
               (395, 399), (377, 401)], GOLD, 19)
    draw.line([(363, 358), (383, 359), (400, 370), (405, 386),
               (395, 399), (377, 401)], INK, 3)
    blob(draw, 378, 401, 10, 8, GOLD, INK, 2)
    ell(draw, (155, 213, 366, 390), GOLD, INK, 5)
    ell(draw, (164, 330, 224, 390), GOLD, INK, 4)
    ell(draw, (297, 330, 359, 390), GOLD, INK, 4)
    ell(draw, (165, 353, 225, 389), CREAM, INK, 3)
    ell(draw, (298, 353, 356, 389), CREAM, INK, 3)
    ell(draw, (210, 224, 312, 384), CREAM, INK, 4)
    ell(draw, (219, 294, 249, 404), GOLD, INK, 4)
    ell(draw, (273, 294, 303, 404), GOLD, INK, 4)
    ell(draw, (211, 387, 258, 413), CREAM, INK, 4)
    ell(draw, (265, 387, 312, 413), CREAM, INK, 4)
    draw.line([(235, 393), (235, 406)], CREAM_SHADE, 2)
    draw.line([(289, 393), (289, 406)], CREAM_SHADE, 2)
    # One paw pins a clearly torn piece of teal upholstery.
    scn(draw, [(205, 390), (222, 380), (240, 387), (238, 397),
               (251, 402), (242, 410), (218, 405)], TEAL, INK, 3)
    draw.line([(210, 393), (224, 389), (231, 396)], TEAL_LIGHT, 2)

    # Stuffing pours over both sides of the hill from the torn seat seam.
    for x, y, scale in [(109, 355, .58), (110, 374, .61), (115, 391, .62),
                        (391, 355, .56), (388, 374, .60), (383, 391, .60)]:
        cloud_cluster(draw, x, y, scale)
    # Keep the curled golden tail visible over the right-side spill.
    draw.line([(363, 358), (383, 359), (400, 370), (405, 386),
               (395, 399), (377, 401)], GOLD, 17)
    draw.line([(363, 358), (383, 359), (400, 370), (405, 386),
               (395, 399), (377, 401)], INK, 2)
    blob(draw, 378, 401, 9, 7, GOLD, INK, 2)
    for x, y, scale in [(91, 159, .36), (159, 144, .34),
                        (352, 151, .34), (421, 167, .36)]:
        cloud_cluster(draw, x, y, scale)
    draw.line([(94, 142), (101, 133), (110, 130)], GOLD_DARK, 2)
    draw.line([(409, 145), (418, 137), (426, 138)], GOLD_DARK, 2)
    cloud_cluster(draw, 339, 399, .48)

    # Smaller, higher golden head; floppy ears frame the face.
    scn(draw, [(194, 133), (173, 124), (157, 141), (155, 186),
               (170, 211), (193, 202), (205, 169)], GOLD_DARK, INK, 4)
    scn(draw, [(316, 133), (337, 124), (353, 141), (355, 186),
               (340, 211), (317, 202), (305, 169)], GOLD_DARK, INK, 4)
    draw.line([(176, 148), (170, 183)], GOLD, 4)
    draw.line([(334, 148), (340, 183)], GOLD, 4)
    ell(draw, (181, 88, 330, 234), GOLD, INK, 5)
    scn(draw, [(237, 95), (243, 78), (253, 94), (266, 77),
               (271, 95), (284, 84), (286, 104)], CREAM, INK, 3)
    # High, worried brows and pupils tucked against the viewer-left edges.
    draw.line([(207, 128), (236, 118)], INK, 6)
    draw.line([(278, 118), (305, 128)], INK, 6)
    ell(draw, (204, 137, 247, 172), WHITE, INK, 3)
    ell(draw, (267, 137, 310, 172), WHITE, INK, 3)
    ell(draw, (206, 143, 224, 164), BLACK, INK, 2)
    ell(draw, (269, 143, 287, 164), BLACK, INK, 2)
    blob(draw, 210, 146, 3, 2, WHITE, None, 0)
    blob(draw, 273, 146, 3, 2, WHITE, None, 0)
    ell(draw, (222, 167, 292, 205), CREAM, INK, 3)
    ell(draw, (239, 167, 278, 188), INK, INK, 2)
    blob(draw, 249, 168, 9, 5, CREAM, INK, 1)
    blob(draw, 245, 173, 5, 3, CREAM_SHADE, INK, 1)
    draw.line([(249, 199), (271, 199)], INK, 3)

    # Larger legible two-line confession sign in the lower-right.
    scn(draw, [(393, 416), (494, 412), (497, 483), (397, 487)], WOOD, INK, 4)
    draw.rect((401, 423, 489, 477), (231, 170, 94, 255))
    draw_text(draw, 404, 431, "WASN'T", 2.25, 0.5)
    draw_text(draw, 436, 453, "ME", 3.2, 1.0)
    draw.line([(414, 486), (414, 501)], INK, 4)
    draw.line([(476, 483), (478, 500)], INK, 4)
    cloud_cluster(draw, 390, 475, .55)
    cloud_cluster(draw, 493, 482, .48)

    # Bold pawprint trail crosses the foreground fluff toward the dog.
    pawprint(draw, 111, 418, 1.35)
    pawprint(draw, 151, 391, 1.22)
    pawprint(draw, 183, 366, 1.12)
    pawprint(draw, 207, 342, 1.0)
    for x, y, sc in [(19, 310, .55), (490, 312, .56),
                     (120, 278, .44), (370, 283, .46)]:
        cloud_cluster(draw, x, y, sc)
    return draw


def png_chunk(kind, data):
    return (struct.pack('>I', len(data)) + kind + data +
            struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff))


def write_png(path, raster):
    raw = bytearray()
    stride = raster.width * 4
    for y in range(raster.height):
        raw.append(0)
        start = y * stride
        raw.extend(raster.px[start:start + stride])
    png = bytearray(b'\x89PNG\r\n\x1a\n')
    png.extend(png_chunk(b'IHDR', struct.pack('>IIBBBBB', raster.width, raster.height, 8, 6, 0, 0, 0)))
    png.extend(png_chunk(b'IDAT', zlib.compress(bytes(raw), 9)))
    png.extend(png_chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)


def main():
    raster = make_scene()
    output_dir = '/output'
    path = os.path.join(output_dir, 'entry.png') if os.path.isdir(output_dir) else 'preview.png'
    write_png(path, raster)
    print(path)
    print('1024x1024', os.path.getsize(path), 'bytes')


if __name__ == '__main__':
    main()
