"""Generate antialiased dial geometry and bitmap type at the native producer size."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def instrument_type(char, height, weight):
    """Monoline instrument lettering on a common 60 by 90 grid."""
    paths = {
        "0": [
            [(11, 0), (49, 0), (60, 11), (60, 79), (49, 90), (11, 90), (0, 79), (0, 11), (11, 0)]
        ],
        "1": [[(11, 18), (31, 0), (31, 90)], [(10, 90), (52, 90)]],
        "2": [[(0, 12), (12, 0), (48, 0), (60, 12), (60, 34), (0, 76), (0, 90), (60, 90)]],
        "3": [
            [
                (0, 0),
                (60, 0),
                (60, 10),
                (28, 42),
                (49, 42),
                (60, 53),
                (60, 79),
                (49, 90),
                (11, 90),
                (0, 79),
            ]
        ],
        "4": [[(45, 90), (45, 0), (38, 0), (0, 53), (0, 61), (60, 61)]],
        "5": [
            [(60, 0), (0, 0), (0, 41), (48, 41), (60, 53), (60, 78), (48, 90), (12, 90), (0, 78)]
        ],
        "6": [
            [
                (57, 0),
                (27, 0),
                (0, 27),
                (0, 79),
                (11, 90),
                (49, 90),
                (60, 79),
                (60, 53),
                (49, 42),
                (0, 42),
            ]
        ],
        "7": [[(0, 16), (0, 0), (60, 0), (60, 12), (20, 76), (20, 90)]],
        "8": [
            [
                (10, 44),
                (0, 34),
                (0, 11),
                (11, 0),
                (49, 0),
                (60, 11),
                (60, 34),
                (50, 44),
                (10, 44),
                (0, 54),
                (0, 79),
                (11, 90),
                (49, 90),
                (60, 79),
                (60, 54),
                (50, 44),
            ]
        ],
        "9": [
            [
                (3, 90),
                (33, 90),
                (60, 63),
                (60, 11),
                (49, 0),
                (11, 0),
                (0, 11),
                (0, 37),
                (11, 48),
                (60, 48),
            ]
        ],
        "N": [[(0, 90), (0, 0), (60, 90), (60, 0)]],
        "R": [
            [(0, 90), (0, 0), (49, 0), (60, 11), (60, 36), (49, 47), (0, 47)],
            [(22, 47), (60, 90)],
        ],
        "P": [[(0, 90), (0, 0), (49, 0), (60, 11), (60, 38), (49, 49), (0, 49)]],
        "-": [[(5, 45), (55, 45)]],
    }
    pad = (weight + 1) // 2 + 2
    w, h = 60 + 2 * pad, 90 + 2 * pad
    mask = Image.new("L", (w * 4, h * 4))
    draw = ImageDraw.Draw(mask)
    for path in paths[char]:
        draw.line(
            [((x + pad) * 4, (y + pad) * 4) for x, y in path],
            fill=255,
            width=4 * weight,
            joint="curve",
        )
    return mask.resize((round(height * w / h), height), Image.Resampling.LANCZOS)


def m_view_type(char, height):
    """Broad, upright digits with flat shoulders, drawn on a 120 x 90 grid."""
    im = Image.new("L", (480, 360))
    draw = ImageDraw.Draw(im)

    def shape(*points, ink=255):
        draw.polygon([(x * 4, y * 4) for x, y in points], fill=ink)

    def box(x, y, w, h, radius=0, ink=255):
        draw.rounded_rectangle(
            (4 * x, 4 * y, 4 * (x + w) - 1, 4 * (y + h) - 1), radius * 4, fill=ink
        )

    if char == "0":
        box(5, 0, 110, 90, 12)
        box(28, 17, 64, 56, 4, 0)
    elif char == "1":
        shape((31, 15), (64, 0), (87, 0), (87, 90), (61, 90), (61, 21), (31, 32))
    elif char == "2":
        box(4, 0, 112, 54, 11)
        box(0, 17, 92, 20, 2, 0)
        box(4, 37, 46, 53, 10)
        box(4, 52, 24, 38)
        box(28, 54, 28, 22, 0, 0)
        box(4, 73, 112, 17)
    elif char == "3":
        box(4, 0, 110, 53, 11)
        box(4, 36, 112, 54, 11)
        for y in (17, 53):
            box(0, y, 91, 20, 2, 0)
        box(0, 0, 24, 17)
        box(0, 36, 25, 17, 0, 0)
        box(0, 73, 24, 17)
    elif char == "4":
        shape(
            (1, 52),
            (66, 0),
            (101, 0),
            (101, 53),
            (119, 53),
            (119, 70),
            (101, 70),
            (101, 90),
            (76, 90),
            (76, 70),
            (1, 70),
        )
        shape((27, 53), (76, 14), (76, 53), ink=0)
    elif char == "5":
        box(5, 0, 110, 17)
        box(5, 0, 24, 52)
        box(5, 35, 111, 55, 11)
        box(5, 73, 21, 17)
        box(0, 52, 92, 21, 2, 0)
    elif char in "689":
        box(4, 0, 112, 90, 12)
        box(28, 16, 64 if char == "8" else 94, 20, 3, 0)
        box(28, 53, 64, 21, 3, 0)
        if char == "9":
            im = im.transpose(Image.Transpose.ROTATE_180)
    elif char == "7":
        shape((3, 0), (117, 0), (117, 18), (53, 90), (22, 90), (89, 17), (3, 17))
    elif char == "N":
        shape(
            (4, 90),
            (4, 0),
            (33, 0),
            (92, 62),
            (92, 0),
            (116, 0),
            (116, 90),
            (86, 90),
            (28, 29),
            (28, 90),
        )
    elif char in "PR":
        box(6, 0, 109, 57, 12)
        box(6, 0, 25, 90)
        box(30, 17, 61, 23, 3, 0)
        if char == "R":
            shape((53, 55), (83, 55), (118, 90), (86, 90))
    elif char == "-":
        box(20, 36, 80, 18)
    else:
        raise ValueError(char)
    return im.resize((round(height * 4 / 3), height), Image.Resampling.LANCZOS)


def m_view_dial():
    """Map the sloped, circular and flat sections to one 500-unit RPM scale."""
    angle, radius = math.radians(40), 84
    sx, sy = math.sin(angle), math.cos(angle)
    cx, cy = 152, 156
    ax, ay = cx - radius * sx, cy - radius * sy
    bend_end = 500 - (496 - cx)
    bend_start = bend_end - radius * angle
    points = []
    for y in range(70, 181):
        for x in range(20, 501):
            if x >= cx:
                along, depth = bend_end + x - cx, y - (cy - radius)
            elif (x - ax) * sy <= (y - ay) * sx:
                along = bend_start + (x - ax) * sy - (y - ay) * sx
                depth = (x - ax) * sx + (y - ay) * sy
            else:
                along = bend_end - radius * math.atan2(cx - x, cy - y)
                depth = radius - math.hypot(cx - x, cy - y)
            coverage = min(1, 0.5 + min(along, 500 - along, depth, 19 - depth))
            if coverage > 0:
                points.append((x, round(along), y, round(depth), round(255 * coverage)))

    # Position the labels along the inward normal, including through the bend.
    labels = []
    for s in range(501):
        a = min(angle, max(0, (bend_end - s) / radius))
        ramp = min(0, s - bend_start)
        x = cx + max(0, s - bend_end) + ramp * sy - (radius - 43) * math.sin(a)
        y = cy - ramp * sx - (radius - 43) * math.cos(a)
        labels.append((round(x), round(y)))
    return points, labels


def flight_track():
    """Antialiased sector for the green dial. Match the half-degree polar scale."""
    sweep = math.radians(46)
    for y in range(25, 145):
        for x in range(20, 502):
            a = math.atan2(x - 260.5, 354 - y)
            r = math.hypot(x - 260.5, 354 - y)
            layer = 1 if r > 323 else 2
            edge = 1.5 - abs(r - 326) if layer == 1 else 6 - abs(r - 314)
            coverage = min(1, 0.5 + min(edge, r * (sweep - abs(a))))
            if coverage > 0:
                yield (x, y, round(255 * (a / sweep + 1) / 2), layer, round(255 * coverage))


def generate(out: Path, font_path: Path):
    out.mkdir(parents=True, exist_ok=True)
    # A circular sector with radial separators. Coverage is supersampled at its
    # final shape, including the clear gap between the lamps and the bright rail.
    track = []
    cx, cy = 260.5, 494
    sweep = math.radians(31.3)
    for y in range(25, 166):
        for x in range(522):
            layers = [0] * 5
            along = min(1, max(0, (math.atan2(x - cx, cy - y) / sweep + 1) / 2))
            cell = min(7, int(along * 8))
            for dx, dy in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
                a = (math.atan2(x + dx - cx, cy - y - dy) / sweep + 1) / 2
                if not 0 <= a < 1:
                    continue
                r = math.hypot(x + dx - cx, cy - y - dy)
                phase = (a * 8) % 1
                if 447 < r < 464 and 0.034 < phase < 0.966:
                    layer = 3 if r < 449.5 or r > 461.5 or phase < 0.075 or phase > 0.925 else 4
                elif 438 < r < 443:
                    layer = 1
                elif 413 < r < 436:
                    tick = abs(a * 8 - round(a * 8)) < 0.027
                    if tick and r >= 419:
                        layer = 1
                    else:
                        layer = 2
                else:
                    continue
                layers[layer] += 1
            k = max(range(1, 5), key=layers.__getitem__)
            if layers[k]:
                # Each outer lamp turns on as a unit. The inner band sweeps continuously.
                pos = (cell + 0.5) / 8 if k >= 3 else along
                track.append((x, y, round(255 * pos), k, min(255, 64 * sum(layers))))
    ink = bytearray()
    font = ImageFont.truetype(str(font_path), 125)

    def glyph(label, stroke=3):
        left, top, right, bottom = font.getbbox(label, anchor="ls", stroke_width=stroke)
        im = Image.new("L", (right - left, bottom - top))
        ImageDraw.Draw(im).text(
            (-left, -top),
            label,
            fill=255,
            font=font,
            anchor="ls",
            stroke_width=stroke,
            stroke_fill=255,
        )
        box = im.getbbox()
        im = im.crop(box)
        im = im.resize((max(1, round(im.width * 0.86)), im.height), Image.Resampling.LANCZOS)
        offset = len(ink)
        ink.extend(im.tobytes())
        return (im.width, im.height, top + box[1], offset)

    gears = [glyph(c) for c in "0123456789NRP-"]
    font = ImageFont.truetype(str(font_path), 68)
    numbers = [glyph(c, 1) for c in "0123456789-"]
    font = ImageFont.truetype(str(font_path), 31)
    alphabet = "0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ%.km"
    small = [glyph(c, 1) for c in alphabet]

    def instrument(im):
        offset = len(ink)
        ink.extend(im.tobytes())
        return (im.width, im.height, -im.height, offset)

    flight_gears = [instrument(instrument_type(c, 103, 12)) for c in "0123456789NRP-"]
    flight_numbers = [instrument(instrument_type(c, 48, 12)) for c in "0123456789-"]
    m_gears = [instrument(m_view_type(c, 65)) for c in "0123456789NRP-"]
    m_numbers = [instrument(m_view_type(c, 23)) for c in "0123456789"]
    m_points, m_labels = m_view_dial()
    # 240 degrees of needle travel in half-degree steps, fixed point.
    polar = [
        (
            round(1024 * math.sin(math.radians(i / 2 - 120))),
            -round(1024 * math.cos(math.radians(i / 2 - 120))),
        )
        for i in range(481)
    ]

    def row(v):
        return "{" + ",".join(map(str, v)) + "}"

    with (out / "art.hpp").open("w") as f:
        f.write(
            "enum { Rail=1, Band, Outline, Lamp };\nstruct TrackPoint { unsigned short x; unsigned char y, along, layer, alpha; };\n"
        )
        f.write("static const TrackPoint track[] = {\n" + ",\n".join(map(row, track)) + "};\n")
        f.write(
            "static const TrackPoint flightTrack[] = {\n"
            + ",\n".join(map(row, flight_track()))
            + "};\n"
        )
        f.write("struct DialPoint { unsigned short x, along; unsigned char y, depth, alpha; };\n")
        f.write("static const DialPoint mDial[] = {\n" + ",\n".join(map(row, m_points)) + "};\n")
        f.write("static const short mLabels[][2] = {" + ",".join(map(row, m_labels)) + "};\n")
        f.write("struct Glyph { int w,h,top,offset; };\n")
        f.write("static const Glyph gears[] = {" + ",".join(map(row, gears)) + "};\n")
        f.write("static const Glyph numbers[] = {" + ",".join(map(row, numbers)) + "};\n")
        f.write('static const char alphabet[] = "' + alphabet + '";\n')
        f.write("static const Glyph small[] = {" + ",".join(map(row, small)) + "};\n")
        f.write("static const Glyph flightGears[] = {" + ",".join(map(row, flight_gears)) + "};\n")
        f.write(
            "static const Glyph flightNumbers[] = {" + ",".join(map(row, flight_numbers)) + "};\n"
        )
        f.write("static const Glyph mGears[] = {" + ",".join(map(row, m_gears)) + "};\n")
        f.write("static const Glyph mNumbers[] = {" + ",".join(map(row, m_numbers)) + "};\n")
        f.write("static const short polar[][2] = {" + ",".join(map(row, polar)) + "};\n")
        f.write("static const unsigned char glyphInk[] = {\n")
        for i in range(0, len(ink), 64):
            f.write(",".join(map(str, ink[i : i + 64])) + ",\n")
        f.write("};\n")
