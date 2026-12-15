#!/usr/bin/env python3
"""Draw the Cys wallpaper: a neon ring over mountains and a lake.

Usage: wallpaper.py OUTPUT_WITH_LOGO OUTPUT_PLAIN
Needs gcc, rsvg-convert, numpy, opencv and the Inter font.
"""
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
W, H = 2560, 1440
S = W / 1672  # coordinates below are in units of a 1672 x 941 picture
SHORE = 683
RNG = np.random.default_rng(8)


def svg(text):
    """Render SVG text to premultiplied RGBA floats."""
    data = subprocess.run(["rsvg-convert", "-w", str(W), "-h", str(H)], input=text.encode(),
                          capture_output=True, check=True).stdout
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
    image = image[..., [2, 1, 0, 3]]
    image[..., :3] *= image[..., 3:]
    return image


def document(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1672 {H / S}">{body}</svg>'


def over(base, layer):
    return base * (1 - layer[..., 3:]) + layer[..., :3]


def blur(image, sigma):
    small = cv2.resize(image, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(small, (0, 0), sigma * S / 4), (W, H), interpolation=cv2.INTER_CUBIC)


def clouds(seed, scale):
    rng, total = np.random.default_rng(seed), np.zeros((H, W), np.float32)
    for octave in range(6):
        n = int(scale * 2 ** octave)
        total += cv2.resize(rng.random((max(2, n * 9 // 16), n), np.float32), (W, H),
                            interpolation=cv2.INTER_CUBIC) / 2 ** octave
    return total / 1.97


y, x = np.mgrid[0:H, 0:W].astype(np.float32) / S


def sky():
    t = np.clip(y / SHORE, 0, 1)[..., None]
    image = np.float32([.008, .020, .085]) * (1 - t) + np.float32([.050, .065, .300]) * t ** 1.5
    distance = np.hypot(x - 838, y - 430)
    glow = np.exp(-(distance / 330) ** 2)[..., None]
    side = 1 / (1 + np.exp(-(x - 838) / 95))[..., None]
    image += glow * (np.float32([.03, .12, .52]) * (1 - side) + np.float32([.26, .05, .54]) * side) * .78
    haze = np.clip(clouds(5, 5) - .42, 0, 1)[..., None] * np.clip(1.15 - y / 520, 0, 1)[..., None]
    image += haze * (np.float32([.02, .05, .26]) * (1 - side) + np.float32([.20, .05, .36]) * side) * .75
    stars = np.zeros((H, W), np.float32)
    for _ in range(900):
        px, py = RNG.integers(2, W - 2), int(RNG.random() ** 1.4 * 520 * S) + 2
        stars[py, px] = RNG.random() ** 5 * 1.6 + .12
    stars = cv2.GaussianBlur(stars, (0, 0), .75) * 2.6
    return image + stars[..., None] * np.float32([.82, .86, 1])


def ring(width):
    """The ring, brightest along the top and blue to violet from left to right."""
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in
                    [(0, "#1a7bff"), (.22, "#6cc4ff"), (.5, "#d9c8ff"), (.78, "#c27bff"), (1, "#a21cff")])
    return svg(document(
        f'<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="566" x2="1110" y1="0" y2="0">{stops}'
        f'</linearGradient></defs><circle cx="838" cy="472" r="272" fill="none" stroke="url(#g)" '
        f'stroke-width="{width}"/>'))[..., :3]


def mountains():
    with tempfile.TemporaryDirectory() as work:
        program = Path(work) / "mountains"
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fopenmp", "-o", program,
                        HERE / "mountains.c", "-lm"], check=True)
        data = subprocess.run([program, str(W), str(H)], capture_output=True, check=True).stdout
    return np.frombuffer(data, np.float32).reshape(H, W, 4).copy()


def tree(px, base, height, rnd):
    """One conifer as an SVG path: drooping branches that widen toward the ground."""
    levels = max(8, int(height / 4.6))
    left, right = [], []
    for i in range(levels):
        t = (i + 1) / levels
        reach = height * .20 * t ** .85 * rnd.uniform(.72, 1.18)
        top = base - height + height * .95 * t
        for points, sign in ((left, -1), (right, 1)):
            points.append((px + sign * reach * rnd.uniform(.8, 1.1), top + height * .016))
            points.append((px + sign * reach * rnd.uniform(.50, .70), top - height * .004))
    outline = [(px, base - height)] + right + [(px + height * .015, base), (px - height * .015, base)] + left[::-1]
    return "M" + "L".join(f"{a:.2f} {b:.2f}" for a, b in outline) + "Z"


def bank(points, tall, colour, step, seed):
    """A strip of shore with trees along its top edge."""
    rnd = random.Random(seed)
    xs, ys = zip(*points)
    ground = [(px, float(np.interp(px, xs, ys)) + rnd.uniform(-1.2, 1.2)) for px in np.arange(xs[0], xs[-1], 4)]
    shape = f'M{xs[0]} {SHORE + 3}' + "".join(f"L{a:.1f} {b:.1f}" for a, b in ground) + f"L{xs[-1]} {SHORE + 3}Z"
    trees, px = "", xs[0]
    while px < xs[-1]:
        size = float(np.interp(px, *zip(*tall)))
        trees += tree(px, float(np.interp(px, xs, ys)) + 4, size * rnd.uniform(.55, 1.12), rnd)
        px += step * rnd.uniform(.5, 1.5) * max(.35, size / 90)
    return svg(document(f'<path d="{shape}{trees}" fill="{colour}"/>'))


def mist(image, centre, spread, strength):
    side = 1 / (1 + np.exp(-(x - 880) / 160))[..., None]
    amount = np.exp(-((y - centre) / spread) ** 2)[..., None] * strength * (.75 + .5 * clouds(11, 4)[..., None])
    colour = np.float32([.130, .190, .760]) * (1 - side) + np.float32([.300, .160, .800]) * side
    return image * (1 - amount) + colour * amount


def lake(scene):
    """Mirror everything above the shore, then stretch and ripple it."""
    top = int(SHORE * S)
    depth = y[top:] - SHORE
    rows = np.arange(H - top, dtype=np.float32)[:, None]
    ripple = cv2.resize(RNG.random((260, 60), np.float32), (W, H - top), interpolation=cv2.INTER_CUBIC) - .5
    wide = cv2.resize(RNG.random((90, 22), np.float32), (W, H - top), interpolation=cv2.INTER_CUBIC) - .5
    shift = (ripple * .6 + wide * .4) * (3 + depth * .16) * S
    source_x = np.tile(np.arange(W, dtype=np.float32), (H - top, 1)) + shift * .9
    source_y = np.clip(top - 2 - rows * 1.28 + shift * 1.6, 0, top - 2).astype(np.float32)
    water = cv2.remap(scene.astype(np.float32), source_x, source_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    soft = cv2.GaussianBlur(water, (0, 0), sigmaX=7 * S, sigmaY=2.5 * S)
    fade = np.clip(depth / 130, 0, 1)[..., None]
    water = (water * (1 - .75 * fade) + soft * .75 * fade) * (.74 - .34 * fade) + np.float32([.006, .012, .060])
    lines = np.clip(ripple * 2.4 + .35, 0, 1) ** 2
    for centre, width, colour, power in ((705, 46, (.06, .34, 1.0), .62), (1065, 74, (.62, .12, 1.0), .72)):
        streak = np.exp(-((x[top:] - centre) / (width * (.7 + depth / 240))) ** 2) * np.clip(depth / 60, 0, 1)
        water += (streak * lines * power)[..., None] * np.float32(colour)
    shine = np.exp(-(depth / 2.2) ** 2)[..., None] * np.exp(-((x[top:] - 860) / 430) ** 2)[..., None]
    return water + shine * np.float32([.30, .34, .95]) * .8


def picture():
    image = sky()
    image += blur(ring(26), 34) * .85 + blur(ring(11), 9) * .75
    image = 1 - (1 - np.clip(image, 0, 1)) * (1 - np.clip(ring(5.2) * 1.05, 0, 1))
    image = over(image, mountains())
    image += blur(ring(10), 16) * .10
    image = mist(image, 655, 62, .34)
    hills = [(330, 668), (400, 644), (470, 622), (530, 590), (585, 571), (625, 566), (668, 577), (720, 602),
             (775, 617), (830, 645), (880, 664), (930, 682)]
    image = over(image, bank(hills, [(330, 7), (930, 4)], "#0d1450", 4, 3) * .80)
    image = mist(image, 672, 30, .30)
    image = over(image, bank([(0, 560), (130, 590), (300, 640), (460, 668), (640, 681)],
                             [(0, 78), (300, 60), (470, 40), (640, 13)], "#070c34", 15, 12))
    image = over(image, bank([(850, 680), (1000, 664), (1150, 636), (1330, 600), (1672, 560)],
                             [(850, 12), (1000, 46), (1200, 74), (1672, 92)], "#0b0a3a", 15, 21))
    image = over(image, bank([(0, 600), (150, 632), (330, 668), (480, 682)],
                             [(0, 150), (190, 108), (330, 66), (480, 12)], "#03051c", 21, 5))
    image = over(image, bank([(1080, 682), (1230, 664), (1400, 630), (1672, 590)],
                             [(1080, 14), (1230, 92), (1400, 128), (1672, 160)], "#04051f", 21, 9))
    top = int(SHORE * S)
    image[top:] = lake(image)
    edge = np.clip(np.hypot((x - 836) / 1050, (y - 440) / 640) - .62, 0, 1)[..., None]
    image *= 1 - .75 * edge
    return image + (RNG.random((H, W, 1), np.float32) - .5) / 160  # avoids banding


def logo():
    inner = "\n".join((HERE / "wordmark.svg").read_text().splitlines()[1:-1])
    return svg(document(
        f'<svg x="690" y="405" width="297" height="85" viewBox="26 28 740 212">{inner}</svg>'
        '<text x="838" y="527" text-anchor="middle" font-family="Inter" font-size="30" letter-spacing=".6" '
        'fill="#e9e9fb">Linux. Refined.</text>'
        '<rect x="794" y="550" width="90" height="3" rx="1.5" fill="#8a3bff"/>'))


def save(image, path):
    data = (np.clip(image, 0, 1) * 255 + .5).astype(np.uint8)
    cv2.imwrite(str(path), data[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 93])


plain = picture()
mark = logo()
shade = cv2.GaussianBlur(mark[..., 3], (0, 0), 16)[..., None]
save(over(plain * (1 - np.clip(shade * .75, 0, .5)), mark), sys.argv[1])
save(plain, sys.argv[2])
