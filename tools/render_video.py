#!/usr/bin/env python
"""Render the overhead hand-cam video.

The reference gameplay frame (4:3, complete and uncropped) is displayed on a
procedural tablet lying on a dark desk.  Two procedurally drawn hands perform
the chart using the choreography stored in analysis/hand_animation.npz.

Output: 2560x1440, 30 fps, 5250 frames, original source audio.
"""
from __future__ import annotations
import argparse, json, math, os, subprocess, sys, time
from pathlib import Path
from typing import Optional

import numpy as np
import cv2
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from hand_model import (  # noqa: E402
    CANVAS_W, CANVAS_H, FINGER_SPECS, HOME_C, REST_ANGLE, REST_EXT,
    game_to_final, SCREEN_X0, SCREEN_Y0, SCREEN_W, SCREEN_H, GAME_W, GAME_H,
    SCALE, WRIST_OFFSET_Y, PALM_HALF_W, PALM_HALF_H,
)

FPS = 30
NFR = 5250
W, H = CANVAS_W, CANVAS_H
SX0, SY0 = int(round(SCREEN_X0)), int(round(SCREEN_Y0))
SW, SH = int(round(SCREEN_W)), int(round(SCREEN_H))
SRC = next((ROOT / "source").glob("*.mp4"))
AUDIO = ROOT / "analysis/source_audio.wav"
FFMPEG = ROOT / "tools/ffmpeg.exe"
ANIM_PATH = ROOT / "analysis/hand_animation.npz"
TARGETS_PATH = ROOT / "analysis/note_targets.json"

# RGB helpers -----------------------------------------------------------------
def bgr(rgb):
    return tuple(int(x) for x in rgb[::-1])

SKIN_RGB = np.array([214.0, 160.0, 122.0], np.float32)
SKIN_BGR = SKIN_RGB[::-1]
NAIL_RGB = np.array([238.0, 201.0, 184.0], np.float32)
NAIL_BGR = NAIL_RGB[::-1]

# ---------------------------------------------------------------------------
# small compositing helpers
# ---------------------------------------------------------------------------
def blend_rgba(dst, patch, x, y, opacity=1.0):
    """Alpha-composite BGRA uint8 patch onto uint8 BGR dst at integer x,y."""
    h, w = patch.shape[:2]
    x0, y0 = int(x), int(y)
    sx0 = max(0, -x0); sy0 = max(0, -y0)
    sx1 = min(w, dst.shape[1] - x0); sy1 = min(h, dst.shape[0] - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    dx0, dy0 = x0 + sx0, y0 + sy0
    sub = patch[sy0:sy1, sx0:sx1]
    a = sub[..., 3:4].astype(np.float32) * (opacity / 255.0)
    roi = dst[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)]
    out = roi.astype(np.float32) * (1.0 - a) + sub[..., :3].astype(np.float32) * a
    dst[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = np.clip(out, 0, 255).astype(np.uint8)


def warp_patch(dst, sprite, M, offset=(0.0, 0.0), opacity=1.0):
    """Warp BGRA sprite by 2x3 affine M, then composite; offset is output shift."""
    h, w = sprite.shape[:2]
    M = np.asarray(M, np.float32).copy()
    M[0, 2] += offset[0]; M[1, 2] += offset[1]
    corners = np.array([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]], np.float32)
    tc = corners @ M.T
    x0 = max(0, int(math.floor(float(tc[:, 0].min()))) - 1)
    y0 = max(0, int(math.floor(float(tc[:, 1].min()))) - 1)
    x1 = min(dst.shape[1], int(math.ceil(float(tc[:, 0].max()))) + 1)
    y1 = min(dst.shape[0], int(math.ceil(float(tc[:, 1].max()))) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    M2 = M.copy()
    M2[0, 2] -= x0; M2[1, 2] -= y0
    warped = cv2.warpAffine(sprite, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    blend_rgba(dst, warped, x0, y0, opacity)


def sprite_shadow(sprite, sigma, strength):
    a = sprite[..., 3].astype(np.float32) / 255.0
    a = cv2.GaussianBlur(a, (0, 0), sigmaX=sigma, sigmaY=sigma)
    sh = np.zeros_like(sprite)
    sh[..., 3] = np.clip(a * strength * 255.0, 0, 255).astype(np.uint8)
    return sh


def downsample(rgb, alpha, w, h):
    """rgb float32 HxWx3 (BGR), alpha float32 HxW; both at supersampled size."""
    rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8),
                      np.clip(alpha * 255.0, 0, 255).astype(np.uint8)])
    return cv2.resize(rgba, (w, h), interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------------------
# procedural finger / palm / forearm sprites
# ---------------------------------------------------------------------------
SS = 3


def build_finger_sprite(L, r, ss=SS):
    margin = int(math.ceil(r * 1.10)) + 26
    w = int(round(L + 2 * margin)); h = int(round(2 * r * 1.08 + 2 * margin))
    yc = h / 2.0; xb = margin
    ys, xs = np.mgrid[0:h * ss, 0:w * ss].astype(np.float32)
    xs = (xs + 0.5) / ss; ys = (ys + 0.5) / ss
    x = xs - xb; y = ys - yc
    u = np.clip(x / L, 0.0, 1.0)
    rho = np.sqrt((x - u * L) ** 2 + y ** 2)
    rad = r * (1.045 - 0.16 * u)
    aa = np.clip((rad + 0.65 - rho) * ss / 1.4, 0.0, 1.0)
    v = np.clip(y / np.maximum(rad, 1e-6), -1.15, 1.15)
    curl = np.sqrt(np.clip(1.0 - v * v, 0.0, 1.0))

    body = 0.57 + 0.31 * curl + 0.13 * (-v) + 0.045 * (1.0 - u)
    col = SKIN_BGR[None, None, :] * body[..., None]
    # specular strip on the upper side
    spec = np.exp(-((v + 0.34) / 0.19) ** 2) * (0.16 + 0.36 * np.sin(np.pi * u)) * curl
    col += spec[..., None] * np.array([92.0, 75.0, 62.0], np.float32)
    # subtle longitudinal tendon line
    tendon = np.exp(-((v + 0.08) / 0.10) ** 2) * np.clip(np.sin(np.pi * u), 0.0, 1.0) ** 0.8
    col *= (1.0 - 0.035 * tendon[..., None])
    # knuckle creases
    for u0 in (0.36, 0.67):
        cr = np.exp(-((u - u0) / 0.015) ** 2) * (0.45 + 0.45 * curl)
        col *= (1.0 - 0.12 * cr[..., None])
    # root shading where the finger emerges from the palm
    root = np.exp(-(u / 0.075) ** 2)
    col *= (1.0 - 0.18 * root[..., None])
    # tip pad slightly warmer
    tipw = np.clip((u - 0.84) / 0.16, 0.0, 1.0) ** 1.5
    col += tipw[..., None] * np.array([3.0, 7.0, 9.0], np.float32)
    # nail
    gn = 1.0 - np.abs((u - 0.80) / 0.145) ** 3.0 - np.abs(v / 0.56) ** 3.0
    nail = np.clip(gn / 0.10, 0.0, 1.0)
    if nail.max() > 0:
        nail_shade = 0.80 + 0.20 * np.sqrt(np.clip(1.0 - (v / 0.56) ** 2, 0.0, 1.0)) + 0.06 * (-v)
        nail_col = NAIL_BGR[None, None, :] * nail_shade[..., None]
        col = col * (1.0 - 0.88 * nail[..., None]) + nail_col * (0.88 * nail[..., None])
        border = np.exp(-((gn - 0.08) / 0.045) ** 2) * (gn > -0.02)
        col *= (1.0 - 0.22 * border[..., None])
    # outline and rim
    edge = np.clip(1.0 - (rad - rho) / 2.6, 0.0, 1.0)
    col *= (1.0 - 0.36 * edge[..., None])
    rim = np.exp(-((rad - rho - 3.2) / 1.2) ** 2) * (0.4 + 0.6 * curl)
    col += rim[..., None] * np.array([18.0, 14.0, 11.0], np.float32)
    alpha = aa
    return downsample(col, alpha, w, h), (xb, yc)


def build_palm_sprite(side, ss=SS):
    margin = 76
    w = int(round(2 * (PALM_HALF_W + margin))); h = int(round(2 * (PALM_HALF_H + margin)))
    xc = w / 2.0; yc = h / 2.0
    hw, hh = PALM_HALF_W, PALM_HALF_H
    ys, xs = np.mgrid[0:h * ss, 0:w * ss].astype(np.float32)
    xs = (xs + 0.5) / ss - xc; ys = (ys + 0.5) / ss - yc
    # palm superellipse plus heel / wrist mass
    f1 = np.abs(xs / hw) ** 2.65 + np.abs(ys / hh) ** 2.65
    m1 = f1 <= 1.0
    m2 = (xs / (hw * 0.64)) ** 2 + ((ys - hh * 0.58) / (hh * 0.67)) ** 2 <= 1.0
    mask = (m1 | m2).astype(np.uint8)
    alpha_ss = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.65 * ss / 2.0)
    alpha = np.clip(alpha_ss, 0.0, 1.0)
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5) / ss
    edge = np.clip(1.0 - dist / 2.8, 0.0, 1.0) * mask

    nx = xs / hw; ny = ys / hh
    body = 0.66 + 0.10 * (-nx) + 0.10 * (-ny) + 0.10 * np.exp(-(((nx + 0.30) / 0.65) ** 2 + ((ny + 0.25) / 0.60) ** 2))
    col = SKIN_BGR[None, None, :] * body[..., None]
    # broad soft highlight
    hl = np.exp(-(((nx + 0.25) / 0.60) ** 2 + ((ny + 0.25) / 0.55) ** 2))
    col += hl[..., None] * np.array([38.0, 31.0, 25.0], np.float32)
    # finger-root knuckles (soft bumps near the top of the palm)
    fids = [0, 1, 2, 3, 4] if side == "L" else [5, 6, 7, 8, 9]
    for fid in fids:
        _, _, off, L, r = FINGER_SPECS[fid]
        if fid in (4, 5):
            kx = np.sign(off[0]) * hw * 0.60; ky = hh * 0.03
            sx, sy = hw * 0.33, hh * 0.38
        else:
            kx = off[0] * 0.74; ky = -hh * 0.80
            sx, sy = r * 1.85, hh * 0.18
        d2 = ((xs - kx) / sx) ** 2 + ((ys - ky) / sy) ** 2
        bump = np.exp(-d2)
        col += bump[..., None] * np.array([26.0, 21.0, 17.0], np.float32)
        # shadow groove just below the knuckle
        d3 = ((xs - kx) / (sx * 1.15)) ** 2 + ((ys - ky - sy * 1.25) / (sy * 0.42)) ** 2
        col *= (1.0 - 0.075 * np.exp(-d3)[..., None])
    # thenar pad highlight
    tx = np.sign(1.0 if side == "L" else -1.0) * hw * 0.60
    th = np.exp(-(((xs - tx) / (hw * 0.36)) ** 2 + ((ys - hh * 0.15) / (hh * 0.42)) ** 2))
    col += th[..., None] * np.array([17.0, 14.0, 11.0], np.float32)
    # wrist creases
    for offy, strength in ((0.86, 0.14), (1.03, 0.09)):
        wave = 5.0 * np.sin(xs / 38.0 + offy * 4.0)
        band = np.exp(-((ys - (hh * offy + wave)) / 4.5) ** 2) * np.clip(1.0 - np.abs(xs) / (hw * 1.15), 0.0, 1.0)
        col *= (1.0 - strength * band[..., None])
    # outline, subtle inner rim
    col *= (1.0 - 0.34 * edge[..., None])
    rim = np.exp(-((dist - 3.6) / 1.4) ** 2) * mask
    col += rim[..., None] * np.array([17.0, 13.0, 10.0], np.float32)
    spr = downsample(col, alpha, w, h)
    return spr, (xc, yc)


def build_forearm_sprite(side, ss=2):
    margin = 58
    w = int(round(2 * (196 + margin))); h = 1150
    xc = w / 2.0
    ys, xs = np.mgrid[0:h * ss, 0:w * ss].astype(np.float32)
    xs = (xs + 0.5) / ss - xc; ys = (ys + 0.5) / ss
    t = np.clip(ys / h, 0.0, 1.0)
    half = 118.0 + 88.0 * t ** 0.72
    mask = (np.abs(xs) <= half).astype(np.uint8)
    alpha_ss = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.55 * ss)
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5) / ss
    edge = np.clip(1.0 - dist / 3.0, 0.0, 1.0) * mask
    u = np.clip(xs / np.maximum(half, 1.0), -1.0, 1.0)
    curl = np.sqrt(np.clip(1.0 - u * u, 0.0, 1.0))
    body = 0.62 + 0.23 * curl + 0.07 * (-u) + 0.035 * (1.0 - t)
    col = SKIN_BGR[None, None, :] * body[..., None]
    # longitudinal soft light
    hl = np.exp(-((u + 0.30) / 0.36) ** 2) * (0.35 + 0.35 * (1.0 - t))
    col += hl[..., None] * np.array([30.0, 25.0, 20.0], np.float32)
    # very subtle tendon shadows
    for i, off in enumerate((-0.35, 0.0, 0.34)):
        curve = off + 0.07 * np.sin(ys / 210.0 + i * 1.7) * (0.30 + 0.70 * t)
        band = np.exp(-((u - curve) / 0.085) ** 2) * (0.22 + 0.30 * t)
        col *= (1.0 - 0.075 * band[..., None])
    # wrist end area is covered by the palm; bottom gently darkens toward frame edge
    col *= (1.0 - 0.12 * np.clip((ys - 600.0) / 700.0, 0.0, 1.0)[..., None])
    col *= (1.0 - 0.32 * edge[..., None])
    rim = np.exp(-((dist - 3.8) / 1.3) ** 2) * mask
    col += rim[..., None] * np.array([15.0, 12.0, 9.0], np.float32)
    return downsample(col, alpha_ss, w, h)


# ---------------------------------------------------------------------------
# static desk + tablet
# ---------------------------------------------------------------------------
def rounded_mask(w, h, bbox, radius, ss=2):
    im = Image.new("L", (int(w * ss), int(h * ss)), 0)
    dr = ImageDraw.Draw(im)
    x0, y0, x1, y1 = bbox
    dr.rounded_rectangle([int(round(x0 * ss)), int(round(y0 * ss)),
                          int(round(x1 * ss)), int(round(y1 * ss))],
                         radius=int(round(radius * ss)), fill=255)
    return np.asarray(im.resize((w, h), Image.Resampling.LANCZOS), np.float32) / 255.0


def build_background():
    rng = np.random.default_rng(20261214)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # dark desk, cool top / slightly warmer bottom
    top = np.array([21.0, 23.0, 31.0], np.float32)
    bot = np.array([29.0, 31.0, 39.0], np.float32)
    t = yy / H
    rgb = top[None, None, :] * (1.0 - t[..., None]) + bot[None, None, :] * t[..., None]
    glow = np.exp(-(((xx - 1280.0) / 1180.0) ** 2 + ((yy - 650.0) / 780.0) ** 2) * 1.35)
    rgb += glow[..., None] * np.array([26.0, 27.0, 38.0], np.float32)
    # low-frequency soft texture (subtle desk grain)
    ln = rng.normal(0.0, 1.0, (26, 44)).astype(np.float32)
    ln = cv2.resize(ln, (W, H), interpolation=cv2.INTER_CUBIC)
    ln = (ln - ln.mean()) / (ln.std() + 1e-6)
    waves = 0.5 + 0.5 * np.sin(yy * 0.023 + ln * 2.0 + 0.6 * np.sin(xx / 760.0))
    rgb *= (1.0 + 0.035 * waves[..., None] + 0.012 * ln[..., None])
    # vignette
    vig = 1.0 - 0.38 * np.clip(((xx - W / 2) / (W * 0.70)) ** 2 + ((yy - H / 2) / (H * 0.72)) ** 2, 0.0, 1.0) ** 1.5
    rgb *= vig[..., None]
    rgb += rng.normal(0.0, 1.15, (H, W, 1)).astype(np.float32)
    base_rgb = np.clip(rgb, 0, 255).astype(np.float32)

    # ----- tablet device -----
    cx0, cy0, cw, ch = 588, 0, 1384, 1050
    ox, oy = SX0 - 21 - cx0, SY0 - 21 - cy0
    outer = (ox, oy, ox + SW + 42, oy + SH + 42)
    inner = (ox + 12, oy + 12, ox + SW + 30, oy + SH + 30)
    shell_mask = rounded_mask(cw, ch, outer, 35)
    bezel_mask = rounded_mask(cw, ch, inner, 25)
    # shell gradient
    yy2, xx2 = np.mgrid[0:ch, 0:cw].astype(np.float32)
    tt = np.clip((yy2 - oy) / (SH + 42), 0.0, 1.0)
    shell = np.zeros((ch, cw, 3), np.float32)
    shell[:] = np.array([78.0, 82.0, 96.0])[None, None, :] * (1 - tt[..., None]) + \
               np.array([19.0, 21.0, 27.0])[None, None, :] * tt[..., None]
    # left-to-right metallic sheen
    sheen = np.exp(-(((xx2 - (ox + SW * 0.33)) / (SW * 0.22)) ** 2)) * (0.5 + 0.5 * (1 - tt))
    shell += sheen[..., None] * np.array([17.0, 18.0, 21.0], np.float32)
    # edge highlight
    m8 = (shell_mask > 0.5).astype(np.uint8)
    dist_o = cv2.distanceTransform(m8, cv2.DIST_L2, 5)
    rim_o = np.exp(-((dist_o - 2.2) / 1.1) ** 2) * m8
    shell += rim_o[..., None] * np.array([24.0, 25.0, 30.0], np.float32)
    shell *= (1.0 - 0.30 * np.clip(1.0 - dist_o / 3.0, 0, 1)[..., None])

    # desk shadow under the tablet (use alpha mask before compositing)
    shadow = np.zeros((ch, cw), np.float32)
    shadow[24:24 + ch - 50, 20:20 + cw - 40] = shell_mask[:ch - 50, :cw - 40]
    shadow = cv2.GaussianBlur(shadow, (0, 0), 24.0)
    base_crop = base_rgb[cy0:cy0 + ch, cx0:cx0 + cw]
    base_crop *= (1.0 - 0.68 * shadow[..., None])

    # compose shell
    a = shell_mask[..., None]
    base_crop[:] = base_crop * (1.0 - a) + shell * a
    # black glass bezel
    base_crop[:] = base_crop * (1.0 - bezel_mask[..., None]) + np.array([5.0, 6.0, 9.0], np.float32) * bezel_mask[..., None]
    # a thin inner lip around the display hole
    lip = np.zeros((ch, cw), np.float32)
    x0l = int(round(SX0 - cx0)); y0l = int(round(SY0 - cy0))
    cv2.rectangle(lip, (x0l - 2, y0l - 2), (x0l + SW + 1, y0l + SH + 1), 1.0, 2)
    lip = cv2.GaussianBlur(lip, (0, 0), 0.8)
    base_crop *= (1.0 - 0.08 * lip[..., None])
    # camera lens on the upper bezel
    cam_c = (int(round(SX0 - cx0 + SW / 2)), int(round(SY0 - 9)))
    cv2.circle(base_crop, cam_c, 6, (30, 32, 40), -1, cv2.LINE_AA)
    cv2.circle(base_crop, cam_c, 6, (112, 116, 130), 1, cv2.LINE_AA)
    cv2.circle(base_crop, cam_c, 3, (8, 9, 12), -1, cv2.LINE_AA)
    cv2.circle(base_crop, (cam_c[0] - 2, cam_c[1] - 1), 1, (84, 100, 122), -1, cv2.LINE_AA)

    # convert RGB to BGR for the working canvas
    base_bgr = np.clip(base_rgb, 0, 255).astype(np.uint8)[..., ::-1].copy()
    return base_bgr


# ---------------------------------------------------------------------------
# game screen / effects / hand sprites
# ---------------------------------------------------------------------------
def build_sprites():
    finger_spr = {}
    finger_meta = {}
    for fid, (side, name, off, L, r) in FINGER_SPECS.items():
        spr, pivot = build_finger_sprite(L, r)
        finger_spr[fid] = dict(spr=spr, shadow=sprite_shadow(spr, 4.2, 0.36),
                               pivot=pivot, L=L, r=r, side=side)
    palm_spr = {}
    for side in ("L", "R"):
        spr, pivot = build_palm_sprite(side)
        palm_spr[side] = dict(spr=spr, shadow=sprite_shadow(spr, 13.0, 0.42), pivot=pivot)
    arm_spr = {}
    for side in ("L", "R"):
        spr = build_forearm_sprite(side)
        arm_spr[side] = dict(spr=spr, shadow=sprite_shadow(spr, 17.0, 0.40))
    return finger_spr, palm_spr, arm_spr


def round_rect_png(path, w, h):
    # not used; kept for quick debug
    cv2.imwrite(str(path), np.full((h, w, 3), 20, np.uint8))


def load_effects():
    targets = json.load(open(TARGETS_PATH, encoding="utf-8"))
    effects = [[] for _ in range(NFR)]
    note_types = {}
    note_hit = {}
    for nt in targets:
        nt_id = int(nt["id"])
        typ = int(nt["type"])
        note_types[nt_id] = typ
        cs = int(nt["contactStart"]); ce = int(nt["contactEnd"])
        pts = {int(row[0]): (float(row[1]), float(row[2])) for row in nt["path"]}
        if cs in pts:
            pos = game_to_final(pts[cs])
            note_hit[nt_id] = pos
            for age in range(0, 7):
                if cs + age < NFR:
                    effects[cs + age].append((float(pos[0]), float(pos[1]), typ, age))
            # holds get a smaller finishing pulse
            if typ == 3 and ce in pts:
                pos2 = game_to_final(pts[ce])
                for age in range(0, 5):
                    if ce + age < NFR:
                        effects[ce + age].append((float(pos2[0]), float(pos2[1]), -3, age))
    return effects, note_types, note_hit


def draw_ring(frame, x, y, radius, thickness, color, alpha):
    if radius <= 0 or alpha <= 0:
        return
    pad = int(radius + thickness + 4)
    x0 = max(0, int(x) - pad); y0 = max(0, int(y) - pad)
    x1 = min(W, int(x) + pad + 1); y1 = min(H, int(y) + pad + 1)
    if x1 <= x0 or y1 <= y0:
        return
    roi = frame[y0:y1, x0:x1]
    ov = roi.copy()
    cv2.ellipse(ov, (int(round(x - x0)), int(round(y - y0))), (int(radius), int(radius)),
                0, 0, 360, color, max(1, int(thickness)), cv2.LINE_AA)
    cv2.addWeighted(ov, float(alpha), roi, 1.0 - float(alpha), 0, roi)


TYPE_COLORS = {
    1: (255, 205, 120),   # tap  (BGR, light blue)
    2: (90, 225, 255),    # drag (gold)
    3: (255, 185, 105),   # hold (blue)
    4: (120, 135, 255),   # flick (red / pink)
    -3: (255, 205, 120),
}


def draw_effects(frame, effects_at, fid_contacts=None, note_types=None):
    for x, y, typ, age in effects_at:
        col = TYPE_COLORS.get(typ, (230, 230, 230))
        radius = 20.0 + age * 9.5
        thick = max(1.0, 4.2 - age * 0.55)
        alpha = 0.70 * (1.0 - age / 7.2)
        draw_ring(frame, x, y, radius, thick, col, alpha)
        if age == 0:
            draw_ring(frame, x, y, radius * 0.60, thickness=2, color=col, alpha=0.55)
    if fid_contacts is not None:
        for fid, (x, y, typ, height) in fid_contacts:
            if height < 0.16:
                col = TYPE_COLORS.get(typ, (230, 230, 230))
                draw_ring(frame, x, y, 26.0, 2.0, col, 0.20)
                draw_ring(frame, x, y, 15.0, 1.4, (245, 245, 245), 0.12)


def paste_screen(base, src_bgr):
    scr = cv2.resize(src_bgr, (SW, SH), interpolation=cv2.INTER_AREA)
    base[SY0:SY0 + SH, SX0:SX0 + SW] = scr


def place_hand(frame, C, tips, heights, sprites, shadows=True):
    finger_spr, palm_spr, arm_spr = sprites
    # order for fingers: above fingers later; heights <0.2 are near the screen
    # ---- shadows ----
    if shadows:
        for side in ("L", "R"):
            cx, cy = float(C[0 if side == "L" else 1][0]), float(C[0 if side == "L" else 1][1])
            arm = arm_spr[side]
            aw = arm["spr"].shape[1]
            M = np.array([[1, 0, cx - aw / 2.0], [0, 1, cy + WRIST_OFFSET_Y - 28.0]], np.float32)
            warp_patch(frame, arm["shadow"], M, offset=(15.0, 13.0), opacity=0.95)
            palm = palm_spr[side]
            pw, ph = palm["spr"].shape[1], palm["spr"].shape[0]
            M = np.array([[1, 0, cx - pw / 2.0], [0, 1, cy - ph / 2.0]], np.float32)
            warp_patch(frame, palm["shadow"], M, offset=(13.0, 17.0), opacity=0.95)
        for fid in range(10):
            side = "R" if fid >= 5 else "L"; si = 1 if fid >= 5 else 0
            cx, cy = float(C[si][0]), float(C[si][1])
            off = np.asarray(FINGER_SPECS[fid][2], float)
            B = np.array([cx + off[0], cy + off[1]])
            T = np.asarray(tips[fid], float)
            d = float(np.linalg.norm(T - B))
            sp = finger_spr[fid]
            ang = math.atan2(T[1] - B[1], T[0] - B[0])
            sx = d / sp["L"]
            c, s = math.cos(ang), math.sin(ang)
            bx, by = sp["pivot"]
            M = np.array([[c * sx, -s, B[0] - c * sx * bx + s * by],
                          [s * sx, c, B[1] - s * sx * bx - c * by]], np.float32)
            h = float(heights[fid])
            warp_patch(frame, sp["shadow"], M, offset=(4.0 + 9.0 * h, 6.0 + 13.0 * h), opacity=0.95)
    # ---- arms ----
    for side in ("L", "R"):
        si = 0 if side == "L" else 1
        cx, cy = float(C[si][0]), float(C[si][1])
        arm = arm_spr[side]
        aw = arm["spr"].shape[1]
        M = np.array([[1, 0, cx - aw / 2.0], [0, 1, cy + WRIST_OFFSET_Y - 28.0]], np.float32)
        warp_patch(frame, arm["spr"], M)
    # ---- palms ----
    for side in ("L", "R"):
        si = 0 if side == "L" else 1
        cx, cy = float(C[si][0]), float(C[si][1])
        palm = palm_spr[side]
        pw, ph = palm["spr"].shape[1], palm["spr"].shape[0]
        M = np.array([[1, 0, cx - pw / 2.0], [0, 1, cy - ph / 2.0]], np.float32)
        warp_patch(frame, palm["spr"], M)
    # ---- fingers, low fingers first ----
    order = sorted(range(10), key=lambda f: float(heights[f]))
    for fid in order:
        si = 1 if fid >= 5 else 0
        cx, cy = float(C[si][0]), float(C[si][1])
        off = np.asarray(FINGER_SPECS[fid][2], float)
        B = np.array([cx + off[0], cy + off[1]])
        T = np.asarray(tips[fid], float)
        d = float(np.linalg.norm(T - B))
        sp = finger_spr[fid]
        ang = math.atan2(T[1] - B[1], T[0] - B[0])
        sx = d / sp["L"]
        c, s = math.cos(ang), math.sin(ang)
        bx, by = sp["pivot"]
        M = np.array([[c * sx, -s, B[0] - c * sx * bx + s * by],
                      [s * sx, c, B[1] - s * sx * bx - c * by]], np.float32)
        warp_patch(frame, sp["spr"], M)


def render_frame(src_bgr, f, base_bg, sprites, anim, effects, note_types, fid_contacts):
    frame = base_bg.copy()
    paste_screen(frame, src_bgr)
    draw_effects(frame, effects[f], fid_contacts[f] if fid_contacts is not None else None, note_types)
    place_hand(frame, anim["palm"][f], anim["tips"][f], anim["heights"][f], sprites, shadows=True)
    return frame


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview-dir", default=None, help="render still previews into this directory")
    ap.add_argument("--frames", default="", help="comma-separated frame numbers for previews")
    ap.add_argument("--out", default=str(ROOT / "output/hate_AT_handcam.mp4"))
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--preset", default="fast")
    ap.add_argument("--no-video", action="store_true", help="only build base/sprites and previews")
    ap.add_argument("--poster", default=None, help="also write this rendered frame as a full-size PNG")
    ap.add_argument("--start", type=int, default=0, help="first frame (for chunked renders)")
    ap.add_argument("--end", type=int, default=NFR, help="one past the last frame (for chunked renders)")
    ap.add_argument("--no-audio", action="store_true", help="encode video only (used for chunked renders)")
    args = ap.parse_args()

    t0 = time.time()
    print("building static background ...", flush=True)
    base_bg = build_background()
    print("  done in %.1fs" % (time.time() - t0), flush=True)
    print("building hand sprites ...", flush=True)
    sprites = build_sprites()
    print("  done in %.1fs" % (time.time() - t0), flush=True)
    anim_npz = np.load(ANIM_PATH)
    anim = {k: anim_npz[k] for k in ("palm", "tips", "heights", "contact", "contact_note", "active_mask")}
    effects, note_types, note_hit = load_effects()

    # per-frame contact rings (drawn before hands)
    contact_lists = [[] for _ in range(NFR)]
    for f in range(NFR):
        row = []
        for fid in range(10):
            nid = int(anim["contact_note"][f, fid])
            if nid >= 0:
                T = anim["tips"][f, fid]
                row.append((fid, (float(T[0]), float(T[1]), note_types.get(nid, 1), float(anim["heights"][f, fid]))))
        contact_lists[f] = row

    cap = cv2.VideoCapture(str(SRC))
    if not cap.isOpened():
        raise RuntimeError("failed to open " + str(SRC))
    nframes = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print("source frames", nframes, "fps", cap.get(cv2.CAP_PROP_FPS), flush=True)

    if args.preview_dir:
        outdir = Path(args.preview_dir); outdir.mkdir(parents=True, exist_ok=True)
        frames = sorted(set(int(x) for x in args.frames.split(",") if x.strip() != "")) or [0]
        if args.poster:
            frames = sorted(set(frames + [int(args.poster)])) if str(args.poster).isdigit() else frames
        maxf = max(frames)
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        for f in range(maxf + 1):
            ok, src = cap.read()
            if not ok:
                print("preview: source ended at", f); break
            if f in frames:
                t1 = time.time()
                fr = render_frame(src, f, base_bg, sprites, anim, effects, note_types, contact_lists)
                p = outdir / ("frame_%04d.png" % f)
                cv2.imwrite(str(p), fr)
                print("preview", p, "%.2fs" % (time.time() - t1), flush=True)
        cap.release()
        print("previews done total %.1fs" % (time.time() - t0), flush=True)
        return

    # ---------------- full encode ----------------
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    audio = AUDIO if AUDIO.exists() else next((ROOT / "analysis").glob("source_audio.*"))
    cmd = [str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-"]
    if not args.no_audio:
        cmd += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0"]
    else:
        cmd += ["-map", "0:v:0"]
    cmd += ["-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
            "-pix_fmt", "yuv420p"]
    if not args.no_audio:
        cmd += ["-c:a", "aac", "-b:a", "320k"]
    cmd += ["-movflags", "+faststart", str(out)]
    print("ffmpeg:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = min(args.end, nframes) if nframes > 0 else args.end
    if args.start > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, args.start)
    n = max(0, last - args.start)
    tlast = time.time()
    for idx, f in enumerate(range(args.start, last)):
        ok, src = cap.read()
        if not ok:
            print("source ended early at", f); n = f; break
        fr = render_frame(src, f, base_bg, sprites, anim, effects, note_types, contact_lists)
        proc.stdin.write(fr.tobytes())
        if idx % 150 == 0:
            dt = time.time() - tlast
            print("frame %d/%d  (%dx%d)  %.1f fps" % (f, last, W, H, 150.0 / max(dt, 1e-6) if idx else 0.0), flush=True)
            tlast = time.time()
    cap.release()
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError("ffmpeg failed with exit code %d" % rc)
    print("wrote", out, "frames", n, "total %.1fs" % (time.time() - t0), flush=True)
    meta = dict(width=W, height=H, fps=FPS, frames=n, start=args.start, end=last, source=str(SRC),
                screen=[SX0, SY0, SW, SH], crf=args.crf, preset=args.preset,
                output=str(out), audio=(None if args.no_audio else str(audio)),
                generated=time.strftime("%Y-%m-%d %H:%M:%S"))
    (ROOT / "analysis/render_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
