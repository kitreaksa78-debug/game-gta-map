#!/usr/bin/env python3
"""Generate all PBR / facade / foliage textures for GTA Map: Kampong Som.

Everything is generated procedurally (numpy + Pillow): no external image files.
Output: assets/textures/*.png
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
TEX = ROOT / "assets/textures"
TEX.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261230)


def save_rgb(name: str, arr: np.ndarray) -> None:
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(TEX / name)


def save_rgba(name: str, arr: np.ndarray) -> None:
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    Image.fromarray(arr, "RGBA").save(TEX / name)


def noise(size: int, beta: float = 1.6, seed: int | None = None) -> np.ndarray:
    """Tileable fractal noise in 0..1 (FFT shaped)."""
    r = np.random.default_rng(seed if seed is not None else RNG.integers(1 << 30))
    white = r.standard_normal((size, size))
    spec = np.fft.rfft2(white)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.rfftfreq(size)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)
    freq[0, 0] = 1.0
    spec *= 1.0 / np.power(freq, beta)
    spec[0, 0] = 0
    img = np.fft.irfft2(spec, s=(size, size))
    img -= img.min()
    if img.max() > 0:
        img /= img.max()
    return img


def noise_aniso(size: int, bx: float, by: float, seed: int | None = None) -> np.ndarray:
    r = np.random.default_rng(seed if seed is not None else RNG.integers(1 << 30))
    white = r.standard_normal((size, size))
    spec = np.fft.rfft2(white)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.rfftfreq(size)[None, :]
    freq = np.sqrt((fx * bx) ** 2 + (fy * by) ** 2)
    freq[0, 0] = 1.0
    spec *= 1.0 / np.power(freq, 1.5)
    spec[0, 0] = 0
    img = np.fft.irfft2(spec, s=(size, size))
    img -= img.min()
    return img / (img.max() + 1e-9)


def normal_map(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(height)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    out = np.stack([nx / ln, ny / ln, nz / ln], axis=-1)
    return (out * 0.5 + 0.5) * 255.0


def lerp_color(a, b, t):
    a = np.array(a, dtype=np.float32)
    b = np.array(b, dtype=np.float32)
    if t.ndim == 2:
        t = t[..., None]
    return a * (1 - t) + b * t


def draw_wrapped_line(draw, pts, fill, width):
    """Draw line with wrap-around copies so the texture stays tileable."""
    size = draw.im.size[0]
    for ox in (-size, 0, size):
        for oy in (-size, 0, size):
            draw.line([(x + ox, y + oy) for x, y in pts], fill=fill, width=width)


# --------------------------------------------------------------------------- ground
def make_asphalt():
    S = 1024
    k = S / 512.0
    fine = noise(S, 0.6, 101)
    coarse = noise(S, 2.2, 102)
    base = 46 + coarse * 14 + fine * 12
    arr = np.stack([base, base * 1.01, base * 1.05], axis=-1)
    # aggregate stones in two sizes: dark tarmac + grey gravel + bright chips
    stones = noise(S, 0.15, 103)
    chips = noise(S, 0.05, 113)
    mask = stones > 0.73
    arr[mask] = np.array([124, 125, 128]) * (0.8 + 0.3 * coarse[mask, None])
    bright = chips > 0.86
    arr[bright] = arr[bright] * 0.55 + np.array([170, 168, 160]) * 0.45
    dark_stones = stones < 0.2
    arr[dark_stones] *= 0.70
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    r = np.random.default_rng(104)
    for _ in range(9):
        x, y = r.uniform(0, S), r.uniform(0, S)
        ang = r.uniform(0, math.tau)
        pts = [(x, y)]
        for _k in range(int(r.integers(6, 14))):
            ang += r.uniform(-0.7, 0.7)
            step = r.uniform(8, 26) * k
            x += math.cos(ang) * step
            y += math.sin(ang) * step
            pts.append((x, y))
        draw_wrapped_line(d, pts, (22, 22, 24), int(2 * k))
    arr = np.asarray(img, dtype=np.float32)
    patch = noise(S, 2.8, 105)
    arr *= (0.86 + 0.24 * patch[..., None])
    save_rgb("asphalt.png", arr)
    h = fine * 0.5 + (stones > 0.73) * 0.45 - (stones < 0.2) * 0.2 + coarse * 0.2
    save_rgb("asphalt_normal.png", normal_map(h, 2.8))

def make_sidewalk():
    S = 1024
    k = S / 512.0
    n = noise(S, 1.7, 111)
    m = noise(S, 0.7, 119)
    base = 148 + n * 22 + m * 8
    arr = np.stack([base, base * 0.99, base * 0.95], axis=-1)
    # 4x4 pavers with joints
    step = S // 4
    yy, xx = np.mgrid[0:S, 0:S]
    jx = (xx % step)
    jy = (yy % step)
    jw = int(5 * k)
    joint = (jx < jw) | (jy < jw)
    # per-paver tint + bevel highlight along the top/left edge
    pid = (yy // step) * 4 + (xx // step)
    r = np.random.default_rng(112)
    tints = r.uniform(0.86, 1.08, 16)
    arr *= tints[pid][..., None]
    edge = ((jx >= jw) & (jx < jw * 3)) | ((jy >= jw) & (jy < jw * 3))
    arr[edge] *= 1.07
    arr[joint] *= 0.46
    moss = noise(S, 1.9, 113)
    joint_band = ((jx < jw * 2) | (jy < jw * 2)) & (moss > 0.52)
    arr[joint_band] = arr[joint_band] * 0.55 + np.array([52, 68, 36]) * 0.45
    save_rgb("sidewalk.png", arr)
    h = (joint.astype(np.float32) * -1.0) + n * 0.08
    save_rgb("sidewalk_normal.png", normal_map(h, 2.2))

def make_sand():
    S = 1024
    k = S / 512.0
    ripple = noise_aniso(S, 0.35, 2.2, 121)
    yy, xx = np.mgrid[0:S, 0:S]
    # soft wind ripples: low contrast so the beach does not show hard stripes at grazing angles
    waves = 0.5 + 0.5 * np.sin((xx * 0.030 * k + ripple * 6.0) + yy * 0.008 * k)
    waves = waves * 0.5 + 0.5 * noise(S, 1.6, 125)
    fine = noise(S, 0.5, 122)
    grains = noise(S, 0.12, 127)
    coarse = noise(S, 2.4, 123)
    base = lerp_color((208, 184, 142), (240, 224, 186), coarse * 0.65 + waves * 0.35)
    base *= (0.92 + 0.17 * fine[..., None]) * (0.97 + 0.07 * grains[..., None])
    # shell specks (two sizes)
    specks = noise(S, 0.1, 124)
    base[specks > 0.78] = [240, 234, 220]
    base[(specks < 0.13)] *= 0.7
    save_rgb("sand.png", base)
    h = waves * 0.55 + fine * 0.18 + coarse * 0.25 + grains * 0.15
    save_rgb("sand_normal.png", normal_map(h, 2.4))

def make_grass():
    S = 1024
    blades = noise_aniso(S, 2.6, 0.22, 131)
    blades2 = noise_aniso(S, 3.4, 0.10, 135)
    clump = noise(S, 2.2, 132)
    fine = noise(S, 0.4, 133)
    t = np.clip(clump * 0.34 + blades * 0.42 + blades2 * 0.24, 0, 1)
    # tropical ground cover: deep shadow green -> mid green -> sunlit yellow-green
    dark = np.array([26, 62, 22], dtype=np.float32)
    mid = np.array([66, 116, 38], dtype=np.float32)
    lite = np.array([128, 164, 64], dtype=np.float32)
    arr = np.where(t[..., None] < 0.5,
                   dark + (mid - dark) * (t[..., None] * 2.0),
                   mid + (lite - mid) * ((t[..., None] - 0.5) * 2.0))
    # dark gaps between tufts + bright blade tips for depth
    gaps = noise(S, 1.2, 137)
    arr *= (0.74 + 0.30 * gaps[..., None] + 0.16 * fine[..., None] - 0.08)
    tips = noise(S, 0.10, 136) > 0.80
    arr[tips] = arr[tips] * 0.55 + np.array([154, 180, 88]) * 0.45
    dry = noise(S, 1.8, 134) > 0.74
    arr[dry] = arr[dry] * 0.74 + np.array([148, 134, 62]) * 0.26
    save_rgb("grass.png", arr)
    h = blades * 0.5 + blades2 * 0.28 + fine * 0.22 + clump * 0.16
    save_rgb("grass_normal.png", normal_map(h, 2.2))

def make_rock():
    S = 1024
    k = S / 512.0
    n1 = noise(S, 1.9, 141)
    n2 = noise(S, 2.7, 142)
    fine = noise(S, 0.5, 143)
    grit = noise(S, 0.14, 147)
    strata = 0.5 + 0.5 * np.sin(np.linspace(0, math.tau * 3, S)[:, None] + n1 * 5.0)
    t = np.clip(n1 * 0.45 + n2 * 0.3 + strata * 0.25, 0, 1)
    arr = lerp_color((62, 56, 48), (172, 160, 138), t) * (0.82 + 0.26 * fine[..., None] + 0.08 * grit[..., None])
    # crevices
    cracks = noise(S, 1.2, 144)
    cm = np.abs(cracks - 0.5) < 0.015
    arr[cm] *= 0.42
    # moss / lichen on the flatter, damper patches (tropical hills stay green-grey)
    moss = noise(S, 2.0, 145) * (0.55 + 0.45 * n2)
    mm = moss > 0.56
    arr[mm] = arr[mm] * 0.72 + np.array([70, 92, 44]) * 0.28
    mm2 = moss > 0.68
    arr[mm2] = arr[mm2] * 0.68 + np.array([104, 124, 58]) * 0.32
    save_rgb("rock.png", arr)
    h = n1 * 0.5 + n2 * 0.3 + strata * 0.25 - cm * 0.6 + fine * 0.15 + grit * 0.1
    save_rgb("rock_normal.png", normal_map(h, 3.2))

def make_forest_floor():
    S = 1024
    a = noise(S, 1.7, 151)
    b = noise(S, 0.8, 152)
    c = noise(S, 2.5, 153)
    arr = lerp_color((30, 44, 22), (88, 86, 46), a * 0.6 + b * 0.4) * (0.72 + 0.52 * c[..., None])
    # leaf litter: scattered brown / yellow leaves
    specks = noise(S, 0.3, 154)
    arr[specks > 0.82] = [132, 110, 62]
    arr[specks < 0.14] = [18, 28, 14]
    litter = noise(S, 0.18, 155) > 0.84
    arr[litter] = arr[litter] * 0.5 + np.array([110, 96, 46]) * 0.5
    save_rgb("forest_floor.png", arr)

def _wall_base(S, seed, col=(232, 226, 212), variation=0.1):
    n = noise(S, 2.0, seed)
    fine = noise(S, 0.5, seed + 1)
    arr = np.ones((S, S, 3), dtype=np.float32) * np.array(col, dtype=np.float32)
    arr *= (1.0 - variation * 0.5 + variation * n[..., None] + 0.05 * (fine[..., None] - 0.5))
    # vertical rain streaks
    streak = noise_aniso(S, 2.6, 0.35, seed + 2)
    arr *= (0.9 + 0.18 * streak[..., None])
    # damp stains near the bottom
    yy = np.linspace(0, 1, S)[:, None]
    arr *= (1.0 - 0.16 * np.clip((yy - 0.8) / 0.2, 0, 1) * (0.4 + 0.6 * noise(S, 2.0, seed + 3)))[..., None]
    return arr


def make_facade_residential():
    S = 512
    arr = _wall_base(S, 201, (236, 230, 215), 0.12)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    h = np.zeros((S, S), dtype=np.float32)
    d = ImageDraw.Draw(img)
    hd = Image.new("L", (S, S), 128)
    dh = ImageDraw.Draw(hd)
    # window frame + glass, one window per 4 m tile
    x0, x1, y0, y1 = 152, 360, 108, 342
    d.rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], fill=(224, 220, 208))
    dh.rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], fill=170)
    # glass gradient
    glass = Image.new("RGB", (x1 - x0, y1 - y0))
    gp = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.float32)
    gy, gx = np.mgrid[0:y1 - y0, 0:x1 - x0]
    tg = gy / (y1 - y0)
    gp[..., 0] = 26 + 28 * tg + 72 * np.exp(-((gx - 60) / 70.0) ** 2) * 0.5
    gp[..., 1] = 48 + 42 * tg + 86 * np.exp(-((gx - 60) / 70.0) ** 2) * 0.5
    gp[..., 2] = 64 + 52 * tg + 96 * np.exp(-((gx - 60) / 70.0) ** 2) * 0.5
    # curtains on the sides
    curt = (gx < 42) | (gx > (x1 - x0) - 42)
    gp[curt] = gp[curt] * 0.45 + np.array([186, 172, 146]) * 0.55
    glass = Image.fromarray(np.clip(gp, 0, 255).astype(np.uint8))
    img.paste(glass, (x0, y0))
    dh.rectangle([x0, y0, x1, y1], fill=80)
    # frame + mullions
    d.rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], outline=(238, 234, 224), width=6)
    d.rectangle([x0, y0, x1, y1], outline=(198, 194, 184), width=4)
    d.line([(x0 + (x1 - x0) // 2, y0), (x0 + (x1 - x0) // 2, y1)], fill=(220, 216, 206), width=5)
    d.rectangle([x0, y0 + 56, x1, y0 + 62], fill=(220, 216, 206))
    dh.rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], outline=215, width=6)
    dh.rectangle([x0, y0 + 56, x1, y0 + 62], fill=200)
    # sill
    d.rectangle([x0 - 22, y1 + 12, x1 + 22, y1 + 28], fill=(212, 206, 192))
    dh.rectangle([x0 - 22, y1 + 12, x1 + 22, y1 + 28], fill=235)
    # AC unit under window on the right
    ax0, ay0, ax1, ay1 = 312, 366, 378, 408
    d.rounded_rectangle([ax0, ay0, ax1, ay1], radius=5, fill=(206, 204, 198), outline=(150, 148, 142), width=2)
    d.ellipse([ax0 + 14, ay0 + 10, ax1 - 16, ay1 - 8], fill=(120, 122, 124))
    for k in range(4):
        d.line([(ax0 + 18, ay0 + 15 + k * 6), (ax1 - 20, ay0 + 15 + k * 6)], fill=(160, 162, 164), width=2)
    dh.rounded_rectangle([ax0, ay0, ax1, ay1], radius=5, fill=200)
    # grime under the sill
    grime = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grime)
    for k in range(16):
        gx0 = x0 + int(RNG.integers(0, x1 - x0))
        gd.line([(gx0, y1 + 28), (gx0 + int(RNG.integers(-6, 6)), y1 + 28 + int(RNG.integers(18, 70)))],
                fill=(70, 64, 52, 36), width=int(RNG.integers(2, 5)))
    grime = grime.filter(ImageFilter.GaussianBlur(2.2))
    img = Image.alpha_composite(img.convert("RGBA"), grime).convert("RGB")
    arr = np.asarray(img, dtype=np.float32)
    save_rgb("facade_residential.png", arr)
    hv = np.asarray(hd.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0
    save_rgb("facade_residential_normal.png", normal_map(hv, 3.0))


def make_facade_shophouse():
    S = 512
    arr = _wall_base(S, 211, (240, 230, 208), 0.1)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    hd = Image.new("L", (S, S), 128)
    dh = ImageDraw.Draw(hd)
    # tropical shutters + balcony
    x0, x1, y0, y1 = 148, 364, 92, 330
    d.rectangle([x0 - 14, y0 - 14, x1 + 14, y1 + 14], fill=(214, 208, 192))
    dh.rectangle([x0 - 14, y0 - 14, x1 + 14, y1 + 14], fill=190)
    d.rectangle([x0, y0, x1, y1], fill=(28, 42, 48))
    dh.rectangle([x0, y0, x1, y1], fill=70)
    # glass panes
    pane_w = (x1 - x0) // 2
    for k in range(2):
        px0 = x0 + k * pane_w + 6
        px1 = x0 + (k + 1) * pane_w - 6
        d.rectangle([px0, y0 + 6, px1, y1 - 6], fill=(42, 66, 78))
        d.rectangle([px0 + 8, y0 + 16, px1 - 8, y1 - 30], fill=(58, 88, 102))
        d.polygon([(px0 + 10, y0 + 20), (px1 - 30, y0 + 20), (px0 + 10, y1 - 120)], fill=(92, 124, 136))
    # wooden shutters (louvered)
    for sx0, sx1 in ((x0 - 42, x0 - 4), (x1 + 4, x1 + 42)):
        d.rectangle([sx0, y0, sx1, y1], fill=(36, 92, 74), outline=(22, 58, 46), width=3)
        for yy in range(y0 + 10, y1 - 6, 12):
            d.line([(sx0 + 4, yy), (sx1 - 4, yy)], fill=(20, 56, 44), width=3)
            d.line([(sx0 + 4, yy + 4), (sx1 - 4, yy + 4)], fill=(58, 122, 98), width=2)
        dh.rectangle([sx0, y0, sx1, y1], fill=185)
    # balcony floor + railing
    by = 322
    d.rectangle([70, by, 442, by + 16], fill=(196, 188, 172))
    dh.rectangle([70, by, 442, by + 16], fill=225)
    rail_y = by - 74
    d.rectangle([70, rail_y, 442, rail_y + 8], fill=(34, 34, 36))
    dh.rectangle([70, rail_y, 442, rail_y + 8], fill=225)
    for x in range(80, 440, 26):
        d.line([(x, rail_y + 6), (x, by)], fill=(38, 38, 40), width=5)
        dh.line([(x, rail_y + 6), (x, by)], fill=215, width=5)
    d.rectangle([70, by - 36, 442, by - 30], fill=(38, 38, 40))
    dh.rectangle([70, by - 36, 442, by - 30], fill=215)
    # hanging laundry (colour accent)
    cols = [(208, 74, 60), (240, 208, 90), (86, 150, 198), (236, 236, 230)]
    for k in range(4):
        lx = 110 + k * 88
        d.rectangle([lx, rail_y + 10, lx + 52, rail_y + 58], fill=cols[k])
        dh.rectangle([lx, rail_y + 10, lx + 52, rail_y + 58], fill=200)
    # small wall lamp
    d.ellipse([88, 118, 116, 146], fill=(250, 228, 160), outline=(90, 84, 64), width=3)
    arr = np.asarray(img, dtype=np.float32)
    save_rgb("facade_shophouse.png", arr)
    hv = np.asarray(hd.filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255.0
    save_rgb("facade_shophouse_normal.png", normal_map(hv, 2.8))


def make_shopfront():
    S = 512
    img = Image.new("RGB", (S, S), (224, 218, 204))
    d = ImageDraw.Draw(img)
    hd = Image.new("L", (S, S), 128)
    dh = ImageDraw.Draw(hd)
    # signboard
    d.rectangle([0, 0, S, 92], fill=(142, 36, 30))
    d.rectangle([0, 84, S, 96], fill=(196, 158, 82))
    dh.rectangle([0, 0, S, 96], fill=185)
    # gold Khmer-style sign strokes
    r = np.random.default_rng(221)
    for row, y in enumerate((26, 58)):
        x = 34
        while x < S - 40:
            w = int(r.integers(16, 34))
            d.arc([x, y - 14, x + w, y + 14], 200, 520, fill=(244, 208, 118), width=5)
            if r.random() < 0.7:
                d.line([(x + w // 2, y - 16), (x + w // 2, y + 14)], fill=(244, 208, 118), width=4)
            if r.random() < 0.4:
                d.ellipse([x + w - 8, y - 16, x + w + 2, y - 6], fill=(244, 208, 118))
            x += w + int(r.integers(12, 22))
    # striped awning
    for k in range(16):
        col = (206, 52, 44) if k % 2 == 0 else (244, 238, 224)
        d.rectangle([k * 32, 96, (k + 1) * 32, 144], fill=col)
    d.rectangle([0, 140, S, 150], fill=(120, 36, 30))
    dh.rectangle([0, 96, S, 150], fill=175)
    # shopfront frame
    d.rectangle([0, 150, S, 512], fill=(58, 58, 60))
    dh.rectangle([0, 150, S, 512], fill=140)
    # glass display windows (left and right) with colorful goods
    for wx0, wx1 in ((18, 236), (274, 494)):
        d.rectangle([wx0, 176, wx1, 438], fill=(34, 46, 52))
        dh.rectangle([wx0, 176, wx1, 438], fill=80)
        # warm interior light + shelves
        d.rectangle([wx0 + 6, 190, wx1 - 6, 330], fill=(92, 78, 56))
        for sy in range(206, 330, 34):
            d.line([(wx0 + 8, sy), (wx1 - 8, sy)], fill=(64, 52, 36), width=5)
            x = wx0 + 14
            while x < wx1 - 18:
                bw = int(r.integers(12, 26))
                bh = int(r.integers(14, 26))
                col = [(220, 80, 60), (240, 200, 60), (80, 160, 190), (120, 190, 90), (240, 240, 230), (200, 120, 60)][int(r.integers(0, 6))]
                d.rectangle([x, sy - bh, x + bw, sy - 2], fill=col)
                x += bw + 5
        # reflection streak
        d.polygon([(wx0 + 10, 180), (wx0 + 70, 180), (wx0 + 8, 360)], fill=(92, 110, 120))
        # door
    d.rectangle([240, 180, 270, 512], fill=(80, 62, 44))
    # rolling shutter half down on the right
    d.rectangle([274, 176, 494, 262], fill=(146, 150, 154))
    for sy in range(184, 262, 12):
        d.line([(276, sy), (492, sy)], fill=(112, 116, 120), width=4)
    dh.rectangle([274, 176, 494, 262], fill=160)
    # plinth / base
    d.rectangle([0, 460, S, 512], fill=(118, 114, 106))
    for k in range(8):
        x = int(r.integers(0, S))
        d.rectangle([x, 460, x + int(r.integers(12, 50)), 512], fill=(104, 100, 94))
    dh.rectangle([0, 450, S, 512], fill=150)
    # weathering overlay
    arr = np.asarray(img, dtype=np.float32)
    n = noise(S, 2.2, 222)
    arr *= (0.86 + 0.22 * n[..., None])
    save_rgb("shopfront.png", arr)
    hv = np.asarray(hd.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
    save_rgb("shopfront_normal.png", normal_map(hv, 2.5))


def make_facade_hotel():
    S = 512
    arr = _wall_base(S, 231, (236, 232, 222), 0.08)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    hd = Image.new("L", (S, S), 128)
    dh = ImageDraw.Draw(hd)
    # vertical panel joints
    for x in (0, 128, 384):
        d.line([(x, 0), (x, S)], fill=(206, 202, 192), width=3)
    # balcony recess
    x0, x1, y0, y1 = 158, 366, 66, 408
    d.rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 10], fill=(208, 204, 196))
    d.rectangle([x0, y0, x1, y1], fill=(26, 40, 50))
    dh.rectangle([x0, y0, x1, y1], fill=70)
    # sliding glass doors with curtains and warm interior
    for k in range(2):
        px0 = x0 + k * (x1 - x0) // 2 + 4
        px1 = x0 + (k + 1) * (x1 - x0) // 2 - 4
        d.rectangle([px0, y0 + 4, px1, y1 - 4], fill=(50, 76, 92))
        d.rectangle([px0 + 8, y0 + 12, px1 - 8, y1 - 60], fill=(66, 100, 116))
        d.polygon([(px0 + 8, y0 + 16), (px0 + 62, y0 + 16), (px0 + 8, y1 - 100)], fill=(120, 150, 162))
        # curtains
        d.rectangle([px0 + 4, y0 + 6, px0 + 34, y1 - 8], fill=(224, 214, 190))
        d.rectangle([px1 - 34, y0 + 6, px1 - 4, y1 - 8], fill=(224, 214, 190))
    # glass balcony balustrade
    by = 300
    d.rectangle([x0 - 16, by, x1 + 16, by + 12], fill=(130, 140, 146))
    d.rectangle([x0 - 16, by + 12, x1 + 16, by + 96], fill=(96, 132, 144))
    d.rectangle([x0 - 16, by + 12, x1 + 16, by + 96], outline=(60, 72, 78), width=5)
    d.line([(x0 + 52, by + 12), (x0 + 52, by + 96)], fill=(60, 72, 78), width=4)
    d.line([(x1 - 52, by + 12), (x1 - 52, by + 96)], fill=(60, 72, 78), width=4)
    dh.rectangle([x0 - 16, by, x1 + 16, by + 96], fill=185)
    # balcony slab
    d.rectangle([x0 - 24, by + 96, x1 + 24, by + 114], fill=(222, 218, 208))
    dh.rectangle([x0 - 24, by + 96, x1 + 24, by + 114], fill=235)
    # wall AC unit
    d.rounded_rectangle([60, 250, 116, 286], radius=4, fill=(204, 202, 196), outline=(148, 146, 140), width=2)
    dh.rounded_rectangle([60, 250, 116, 286], radius=4, fill=200)
    # wall lamp
    d.rectangle([414, 190, 426, 226], fill=(250, 230, 170))
    save_rgb("facade_hotel.png", np.asarray(img, dtype=np.float32))
    hv = np.asarray(hd.filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255.0
    save_rgb("facade_hotel_normal.png", normal_map(hv, 2.6))


def make_glass_tower():
    S = 512
    yy, xx = np.mgrid[0:S, 0:S]
    # 2 x 2 panes, mullions and spandrel bands
    mull_x = (xx % 256) < 12
    mull_y = (yy % 256) < 14
    spandrel = ((yy % 256) >= 256 - 44)
    pane_id = (yy // 256) * 2 + (xx // 256)
    r = np.random.default_rng(241)
    pane_tint = r.uniform(0.82, 1.12, 4)
    base_t = np.clip((yy / S) * 0.75 + (1 - xx / S) * 0.25, 0, 1)
    day = lerp_color((22, 46, 62), (86, 134, 166), base_t)
    day *= pane_tint[pane_id][..., None]
    # diagonal sky reflection streaks
    stripe = np.exp(-(((xx + yy * 0.7) % 380) - 190) ** 2 / 500.0)
    day += stripe[..., None] * np.array([34, 46, 50])
    day[spandrel] = np.array([28, 38, 46])
    day[mull_x | mull_y] = np.array([74, 88, 98])
    save_rgb("glass_tower.png", day)
    # night version: some floor groups lit warm yellow
    night = np.zeros((S, S, 3), dtype=np.float32)
    night[:, :] = (8, 14, 22)
    lit = r.random((2, 2)) < 0.42
    for py in range(2):
        for px in range(2):
            if not lit[py, px]:
                continue
            x0, x1 = px * 256 + 14, (px + 1) * 256
            y0, y1 = py * 256 + 16, py * 256 + 212
            grad = np.linspace(1.0, 0.55, y1 - y0)[:, None]
            col = np.array([255, 196, 104], dtype=np.float32) * grad[..., None]
            if r.random() < 0.4:
                col = np.array([186, 222, 255], dtype=np.float32) * grad[..., None] * 0.8
            night[y0:y1, x0:x1] = col
            # blinds / furniture silhouettes
            for _ in range(3):
                by = int(r.integers(y0 + 20, y1 - 30))
                bh = int(r.integers(10, 28))
                if by + bh < y1:
                    night[by:by + bh, x0:x1] *= 0.45
    night[spandrel] = (5, 8, 12)
    night[mull_x | mull_y] = (4, 6, 9)
    save_rgb("glass_tower_night.png", night)
    h = mull_x.astype(np.float32) * 0.5 + mull_y.astype(np.float32) * 0.3
    save_rgb("glass_tower_normal.png", normal_map(h, 1.6))


def make_facade_industrial():
    S = 512
    yy, xx = np.mgrid[0:S, 0:S]
    rib = 0.5 + 0.5 * np.sin(xx * math.tau / 16.0)
    coarse = noise(S, 2.1, 251)
    fine = noise(S, 0.4, 252)
    base = 138 + rib * 34 + coarse * 18
    arr = np.stack([base * 0.96, base * 0.99, base * 1.02], axis=-1)
    arr *= (0.88 + 0.22 * fine[..., None])
    # rust streaks from seams and bottom
    rust = noise_aniso(S, 2.8, 0.3, 253)
    rm = np.clip((rust - 0.55) * 3.2, 0, 1) * (0.4 + 0.6 * (yy / S))
    arr = arr * (1 - rm[..., None]) + np.array([148, 88, 48]) * rm[..., None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    # louver window row
    for x0 in (52, 296):
        d.rectangle([x0, 180, x0 + 164, 262], fill=(56, 64, 70), outline=(90, 92, 94), width=6)
        for sy in range(188, 260, 10):
            d.line([(x0 + 4, sy), (x0 + 160, sy)], fill=(92, 104, 112), width=4)
    arr = np.asarray(img, dtype=np.float32) * (0.88 + 0.18 * coarse[..., None])
    save_rgb("facade_industrial.png", arr)
    h = rib * 0.8 + coarse * 0.15
    save_rgb("facade_industrial_normal.png", normal_map(h, 2.6))


def make_roofs():
    # --- terracotta tile
    S = 512
    yy, xx = np.mgrid[0:S, 0:S]
    row = yy // 64
    ly = (yy % 64) / 64.0
    off = (row % 2) * 32
    lx = ((xx + off) % 64) / 64.0
    tile_id = row * 8 + ((xx + off) // 64) % 8
    r = np.random.default_rng(261)
    tints = r.uniform(0.82, 1.12, 64)
    base = np.stack([176 * tints[tile_id], 86 * tints[tile_id], 58 * tints[tile_id]], axis=-1)
    # rounded tile shading
    shade = 0.72 + 0.36 * np.sqrt(np.clip(1.0 - ((lx - 0.5) * 2.0) ** 2, 0, 1))
    shade *= 0.86 + 0.24 * np.sin(ly * math.pi)
    base *= shade[..., None]
    gap = (lx < 0.05) | (ly < 0.06)
    base[gap] *= 0.45
    n = noise(S, 1.6, 262)
    moss = np.clip((noise(S, 2.2, 263) - 0.62) * 4, 0, 1)
    base = base * (0.86 + 0.25 * n[..., None]) * (1 - moss[..., None] * 0.55) + np.array([70, 82, 46]) * moss[..., None] * 0.55
    save_rgb("roof_tile.png", base)
    h = shade * 0.8 - gap * 0.5 + n * 0.12
    save_rgb("roof_tile_normal.png", normal_map(h, 2.8))

    # --- corrugated metal roof (neutral so vertex tint works)
    rib = 0.5 + 0.5 * np.sin(xx * math.tau / 24.0)
    coarse = noise(S, 2.0, 271)
    fine = noise(S, 0.4, 272)
    base = 150 + rib * 46 + coarse * 16
    arr = np.stack([base * 0.97, base * 0.99, base * 1.02], axis=-1)
    rust = np.clip((noise_aniso(S, 2.6, 0.35, 273) - 0.58) * 3.0, 0, 1) * (0.35 + 0.65 * (yy / S))
    arr = arr * (1 - rust[..., None] * 0.75) + np.array([128, 82, 48]) * rust[..., None] * 0.75
    arr *= (0.9 + 0.18 * fine[..., None])
    save_rgb("roof_metal.png", arr)
    h = rib * 0.9 + coarse * 0.1
    save_rgb("roof_metal_normal.png", normal_map(h, 2.6))

    # --- concrete roof / walls
    coarse = noise(S, 2.3, 281)
    fine = noise(S, 0.5, 282)
    base = 126 + coarse * 34 + fine * 8
    arr = np.stack([base, base * 0.985, base * 0.95], axis=-1)
    stains = np.clip((noise(S, 2.6, 283) - 0.5) * 2.4, 0, 1)
    arr *= (1 - 0.28 * stains[..., None])
    save_rgb("roof_concrete.png", arr)
    save_rgb("roof_concrete_normal.png", normal_map(coarse * 0.5 + fine * 0.4, 1.4))


def make_concrete_and_stone():
    S = 512
    coarse = noise(S, 2.2, 301)
    fine = noise(S, 0.5, 302)
    yy, xx = np.mgrid[0:S, 0:S]
    formwork = ((xx % 256) < 3) | ((yy % 128) < 3)
    base = 158 + coarse * 26 + fine * 8
    arr = np.stack([base, base * 0.99, base * 0.96], axis=-1)
    streaks = noise_aniso(S, 2.8, 0.35, 303)
    arr *= (0.84 + 0.26 * streaks[..., None])
    arr[formwork] *= 0.7
    save_rgb("concrete.png", arr)
    save_rgb("concrete_normal.png", normal_map(coarse * 0.4 + fine * 0.5 - formwork * 0.3, 1.8))

    # sandstone temple walls with carving bands
    arr = _wall_base(S, 311, (176, 158, 126), 0.16)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    r = np.random.default_rng(312)
    # masonry joints
    for row, y in enumerate(range(0, S, 64)):
        d.line([(0, y), (S, y)], fill=(112, 98, 76), width=3)
        off = 0 if row % 2 == 0 else 64
        for x in range(-off, S, 128):
            d.line([(x, y), (x, y + 64)], fill=(112, 98, 76), width=3)
    # decorative relief band
    for x in range(8, S, 32):
        d.arc([x, 220, x + 26, 258], 180, 360, fill=(214, 196, 158), width=5)
        d.ellipse([x + 8, 246, x + 18, 256], fill=(196, 172, 130))
    n = noise(S, 2.0, 313)
    arr = np.asarray(img, dtype=np.float32) * (0.82 + 0.34 * n[..., None])
    save_rgb("sandstone.png", arr)
    hd = Image.new("L", (S, S), 128)
    dh = ImageDraw.Draw(hd)
    for row, y in enumerate(range(0, S, 64)):
        dh.line([(0, y), (S, y)], fill=70, width=3)
        off = 0 if row % 2 == 0 else 64
        for x in range(-off, S, 128):
            dh.line([(x, y), (x, y + 64)], fill=70, width=3)
    hv = np.asarray(hd.filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255.0
    save_rgb("sandstone_normal.png", normal_map(hv, 2.4))

    # ornate gold/red temple roof
    yy, xx = np.mgrid[0:S, 0:S]
    rows = yy // 42
    ly = (yy % 42) / 42.0
    lx = ((xx + (rows % 2) * 24) % 48) / 48.0
    scale = np.sqrt(np.clip(1.0 - ((lx - 0.5) * 2) ** 2, 0, 1))
    base = np.zeros((S, S, 3), dtype=np.float32)
    base[..., 0] = 128 + 56 * scale
    base[..., 1] = 42 + 34 * scale
    base[..., 2] = 26 + 16 * scale
    edge = (ly < 0.12) | (scale < 0.12)
    base[edge] = [212, 164, 68]
    base *= (0.92 + 0.16 * noise(S, 1.5, 321)[..., None])
    save_rgb("temple_roof.png", base)


def make_bark():
    S = 512
    k = S / 256.0
    ridges = noise_aniso(S, 0.5, 2.6, 401)
    rings = noise_aniso(S, 2.8, 0.8, 402)
    fine = noise(S, 0.4, 403)
    yy, xx = np.mgrid[0:S, 0:S]
    ring = 0.5 + 0.5 * np.sin(yy * math.tau / (32.0 * k) + ridges * 3.0)
    t = np.clip(ridges * 0.5 + rings * 0.25 + ring * 0.2 + fine * 0.05, 0, 1)
    arr = lerp_color((58, 48, 36), (152, 134, 104), t)
    cracks = np.abs(ridges - 0.5) < 0.03
    arr[cracks] *= 0.45
    # pale lichen patches
    lich = noise(S, 1.6, 404) > 0.72
    arr[lich] = arr[lich] * 0.65 + np.array([146, 150, 120]) * 0.35
    save_rgb("bark.png", arr)
    save_rgb("bark_normal.png", normal_map(ridges * 0.8 + ring * 0.3 + fine * 0.1, 2.8))

def _new_rgba(S, W=None):
    W = W or S
    return Image.new("RGBA", (W, S), (0, 0, 0, 0))


def _leaf_shape(d: ImageDraw.ImageDraw, x, y, length, width, angle, col, vein_col=None):
    """Draw a pointed leaf from (x,y) along angle."""
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for t in np.linspace(0, 1, 9):
        w = math.sin(t * math.pi) ** 0.75 * width * 0.5
        px = t * length
        py = w
        pts.append((x + px * ca - py * sa, y + px * sa + py * ca))
    for t in np.linspace(1, 0, 9):
        w = math.sin(t * math.pi) ** 0.75 * width * 0.5
        px = t * length
        py = -w
        pts.append((x + px * ca - py * sa, y + px * sa + py * ca))
    d.polygon(pts, fill=col)
    if vein_col is not None:
        d.line([(x, y), (x + length * ca, y + length * sa)], fill=vein_col, width=2)


def make_palm_frond():
    W, H = 1024, 512
    k = W / 512.0
    img = _new_rgba(H, W)
    d = ImageDraw.Draw(img)
    r = np.random.default_rng(411)
    base_y = H // 2
    # rachis
    d.line([(4 * k, base_y), (W - 8 * k, base_y)], fill=(96, 118, 48, 255), width=int(7 * k))
    d.line([(4 * k, base_y + 2 * k), (W - 8 * k, base_y + 2 * k)], fill=(72, 92, 36, 255), width=int(3 * k))
    n_pairs = 46
    for i in range(n_pairs):
        t = i / (n_pairs - 1)
        x = 18 * k + t * (W - 40 * k)
        env = math.sin(math.pi * min(1.0, t * 1.08 + 0.04)) ** 0.55
        length = (18 + 96 * env) * k * (1.0 - 0.42 * t)
        for side in (-1, 1):
            ang = math.radians(62 - 24 * t) * side
            col_g = int(72 + 52 * r.random())
            col = (int(30 + 24 * r.random()), col_g, int(24 + 18 * r.random()), 255)
            _leaf_shape(d, x, base_y, length, (11 + 3 * r.random()) * k, ang, col,
                        (int(60 + 26 * r.random()), col_g + 24, 42, 255))
    # tip
    _leaf_shape(d, W - 76 * k, base_y, 74 * k, 12 * k, 0, (66, 118, 42, 255), (98, 150, 62, 255))
    img = img.filter(ImageFilter.GaussianBlur(0.4 * k))
    img.save(TEX / "palm_frond.png")

def make_tree_leaf():
    S = 1024
    k = S / 512.0
    img = _new_rgba(S)
    d = ImageDraw.Draw(img)
    r = np.random.default_rng(421)
    # several branch clusters (more leaves at 1024 px so crowns look dense and sharp)
    for cluster in range(13):
        cx = S * 0.5 + r.normal(0, 105 * k)
        cy = S * 0.5 + r.normal(0, 96 * k)
        for tw in range(4):
            ang = r.uniform(0, math.tau)
            steps = int(r.integers(3, 7))
            x, y = cx, cy
            prev = None
            for st in range(steps):
                a2 = ang + r.normal(0, 0.5)
                nx = x + math.cos(a2) * r.uniform(24, 42) * k
                ny = y + math.sin(a2) * r.uniform(24, 42) * k
                if prev is not None:
                    d.line([prev, (nx, ny)], fill=(64, 50, 32, 255), width=int(5 * k))
                prev = (nx, ny)
                # 3-4 leaves on each node, two green tones (sun / shade)
                for _ in range(int(r.integers(3, 5))):
                    la = r.uniform(0, math.tau)
                    ll = r.uniform(30, 58) * k
                    lw = ll * r.uniform(0.42, 0.58)
                    if r.random() < 0.3:
                        g = int(52 + 30 * r.random())
                        col = (int(18 + 16 * r.random()), g, int(16 + 14 * r.random()), 255)
                    else:
                        g = int(86 + 66 * r.random())
                        col = (int(26 + 30 * r.random()), g, int(20 + 22 * r.random()), 255)
                    _leaf_shape(d, nx, ny, ll, lw, la, col, (min(255, col[0] + 22), min(255, g + 34), min(255, col[2] + 16), 255))
                x, y = nx, ny
    img.save(TEX / "tree_leaf.png")

def make_banana_leaf():
    W, H = 1024, 512
    k = W / 512.0
    img = _new_rgba(H, W)
    d = ImageDraw.Draw(img)
    r = np.random.default_rng(431)
    # big paddle leaf from left base to right tip
    for t in range(96):
        u = t / 95.0
        x = 16 * k + u * (W - 40 * k)
        half = math.sin(math.pi * min(1.0, u * 0.96 + 0.03)) ** 0.55 * 96 * k * (1.0 - 0.18 * u)
        # wavy edge
        half += math.sin(u * 40) * 3 * k
        col = (int(52 + 30 * u + 14 * r.random()), int(106 + 44 * u + 16 * r.random()), int(32 + 20 * r.random()), 255)
        d.line([(x, H // 2 - half), (x, H // 2 + half)], fill=col, width=int(12 * k) + 1)
    # split tears (alpha cuts)
    for _ in range(11):
        x = int(r.integers(int(60 * k), W - int(30 * k)))
        side = r.choice([-1, 1])
        y0 = H // 2 + side * int(r.integers(int(20 * k), int(60 * k)))
        y1 = H // 2 + side * int(r.integers(int(70 * k), int(100 * k)))
        d.line([(x, y0), (x + 4 * k, y1)], fill=(0, 0, 0, 0), width=int(r.integers(int(3 * k), int(7 * k))))
    # midrib + veins
    d.line([(10 * k, H // 2), (W - 20 * k, H // 2)], fill=(150, 170, 84, 255), width=int(7 * k))
    d.line([(10 * k, H // 2 + 3 * k), (W - 20 * k, H // 2 + 3 * k)], fill=(96, 122, 54, 255), width=int(2 * k))
    for i in range(40):
        x = 40 * k + i * 22 * k
        d.line([(x, H // 2), (x - 16 * k, H // 2 - 70 * k)], fill=(112, 142, 62, 150), width=int(2 * k))
        d.line([(x, H // 2), (x - 16 * k, H // 2 + 70 * k)], fill=(112, 142, 62, 150), width=int(2 * k))
    img.save(TEX / "banana_leaf.png")

def make_awning_stripes():
    S = 256
    arr = np.zeros((S, S, 3), dtype=np.float32)
    cols = [(206, 52, 44), (244, 238, 224)]
    for k in range(8):
        arr[:, k * 32:(k + 1) * 32] = cols[k % 2]
    n = noise(S, 1.8, 441)
    arr *= (0.86 + 0.24 * n[..., None])
    save_rgb("awning_stripes.png", arr)


def make_flag():
    W, H = 256, 160
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:H // 4] = (30, 60, 150)
    arr[H // 4:H * 3 // 4] = (200, 30, 40)
    arr[H * 3 // 4:] = (30, 60, 150)
    img = Image.fromarray(arr.astype(np.uint8))
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2
    white = (244, 240, 230)
    # Angkor Wat silhouette: three towers + base
    d.rectangle([cx - 46, cy + 6, cx + 46, cy + 20], fill=white)
    for tx, th, tw in ((cx, 34, 16), (cx - 26, 24, 13), (cx + 26, 24, 13), (cx - 42, 16, 9), (cx + 42, 16, 9)):
        d.rectangle([tx - tw // 2, cy + 6 - th, tx + tw // 2, cy + 6], fill=white)
        d.ellipse([tx - tw // 2 - 2, cy - th - 3, tx + tw // 2 + 2, cy - th + 9], fill=white)
    img.save(TEX / "flag_cambodia.png")


def make_water():
    S = 256
    h = noise(S, 1.8, 501) * 0.6 + noise(S, 0.9, 502) * 0.4
    save_rgb("water_normal.png", normal_map(h, 4.0))
    # foam / wave noise (R,G,B channels different frequencies)
    n1 = noise(S, 1.4, 511)
    n2 = noise(S, 0.6, 512)
    n3 = noise(S, 2.4, 513)
    arr = np.stack([n1, n2, n3], axis=-1) * 255.0
    save_rgb("water_noise.png", arr)


def make_contact_sheet():
    files = [
        "asphalt.png", "sidewalk.png", "sand.png", "grass.png", "rock.png",
        "facade_residential.png", "facade_shophouse.png", "shopfront.png", "facade_hotel.png",
        "glass_tower.png", "glass_tower_night.png", "facade_industrial.png",
        "roof_tile.png", "roof_metal.png", "roof_concrete.png", "bark.png",
        "concrete.png", "sandstone.png", "temple_roof.png", "awning_stripes.png",
        "palm_frond.png", "tree_leaf.png", "banana_leaf.png", "flag_cambodia.png",
    ]
    cell = 160
    cols = 6
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * cell), (32, 32, 36))
    for i, fn in enumerate(files):
        im = Image.open(TEX / fn).convert("RGBA")
        bg = Image.new("RGBA", im.size, (58, 70, 82, 255) if "frond" in fn or "leaf" in fn else (28, 28, 32, 255))
        im = Image.alpha_composite(bg, im).convert("RGB")
        im.thumbnail((cell - 6, cell - 6))
        sheet.paste(im, ((i % cols) * cell + 3, (i // cols) * cell + 3))
    sheet.save(ROOT / "tools" / "_texture_sheet.jpg", quality=88)


def main() -> None:
    make_asphalt()
    make_sidewalk()
    make_sand()
    make_grass()
    make_rock()
    make_forest_floor()
    make_facade_residential()
    make_facade_shophouse()
    make_shopfront()
    make_facade_hotel()
    make_glass_tower()
    make_facade_industrial()
    make_roofs()
    make_concrete_and_stone()
    make_bark()
    make_palm_frond()
    make_tree_leaf()
    make_banana_leaf()
    make_awning_stripes()
    make_flag()
    make_water()
    make_contact_sheet()
    print("[textures] generated", len(list(TEX.glob("*.png"))), "png files in", TEX)


if __name__ == "__main__":
    main()
