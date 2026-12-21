#!/usr/bin/env python3
"""Whackz skin generator: draws the 3D arcade cabinet UI, 4x4 3D mole hole filmstrip,
glowing red 7-segment LED digits, Main Menu starburst banner, High Scores, Options,
and Game Over screens into skins/TUI.json + Q-Links.json + PNGs.

Usage:
    python tools/make_skin.py build/params.json skins --preview docs/skin-preview
"""
import argparse
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
FONTS_DIR = os.path.join(HERE, "fonts")

sys.path.insert(0, HERE)
import gc_mark

W, H = 1280, 628

# Arcade palette inspired by classic upright mole-whacking cabinets
C_CAB_RED     = (215, 38, 18)
C_CAB_ORANGE  = (244, 108, 22)
C_CAB_YELLOW  = (255, 226, 48)
C_STAR_GOLD   = (255, 240, 120)
C_DECK_GREEN  = (112, 198, 36)
C_DECK_LIME   = (176, 232, 46)
C_DECK_YELLOW = (248, 232, 56)
C_BEZEL_DARK  = (24, 12, 10)
C_BEZEL_RIM   = (86, 46, 28)
C_WOOD_DARK   = (106, 44, 12)
C_WOOD_MID    = (174, 82, 24)
C_WOOD_LIGHT  = (232, 140, 56)
C_LED_ON      = (255, 34, 24)
C_LED_GLOW    = (255, 70, 30)
C_LED_OFF     = (56, 12, 10)
C_CREAM       = (255, 248, 232)
C_NAVY        = (22, 26, 62)


def load_font(filename, size):
    path = os.path.join(FONTS_DIR, filename)
    if os.path.isfile(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def alpha_paste(dst, src, xy=(0, 0)):
    """Safe alpha composite that handles negative or in-bounds offsets."""
    x, y = int(xy[0]), int(xy[1])
    if x >= dst.width or y >= dst.height or x + src.width <= 0 or y + src.height <= 0:
        return
    sx0 = max(0, -x)
    sy0 = max(0, -y)
    dx0 = max(0, x)
    dy0 = max(0, y)
    cw = min(src.width - sx0, dst.width - dx0)
    ch = min(src.height - sy0, dst.height - dy0)
    if cw <= 0 or ch <= 0:
        return
    crop = src.crop((sx0, sy0, sx0 + cw, sy0 + ch))
    dst.alpha_composite(crop, (dx0, dy0))


def draw_star(draw, cx, cy, r_outer, r_inner, fill, outline=None, width=2):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=fill, outline=outline)
    if outline and width > 1:
        draw.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def draw_sunburst(im, cx, cy, c1, c2, rays=24, radius=900):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle([0, 0, im.width, im.height], fill=c1 + (255,))
    step = 2 * math.pi / rays
    for i in range(0, rays, 2):
        a0 = i * step
        a1 = (i + 1) * step
        pts = [
            (cx, cy),
            (cx + radius * math.cos(a0), cy + radius * math.sin(a0)),
            (cx + radius * math.cos(a1), cy + radius * math.sin(a1)),
        ]
        d.polygon(pts, fill=c2 + (255,))
    im.alpha_composite(layer)


def draw_arcade_frame(im, top_h=0):
    """Draw fiery red-orange arcade cabinet side rails with glowing stars."""
    d = ImageDraw.Draw(im)
    # Left and right cabinet rails
    rail_w = 48
    for side in (0, 1):
        x0 = 0 if side == 0 else W - rail_w
        x1 = rail_w if side == 0 else W
        for x in range(x0, x1):
            t = (x - x0) / float(rail_w)
            if side == 1:
                t = 1.0 - t
            r = int(175 + 75 * (1.0 - t))
            g = int(34 + 86 * (1.0 - t))
            b = int(12 + 16 * (1.0 - t))
            d.line([(x, 0), (x, H)], fill=(r, g, b, 255))
        # Inner bright trim
        tx = x1 - 4 if side == 0 else x0
        d.rectangle([tx, 0, tx + 4, H], fill=(255, 210, 64, 255))
        # Stars along the rail
        for sy in range(44, H - 20, 78):
            scx = x0 + rail_w // 2
            draw_star(d, scx, sy, 15, 7, C_STAR_GOLD + (255,), outline=(160, 44, 10, 255), width=2)

    # Bottom lip
    d.rectangle([0, H - 10, W, H], fill=(120, 24, 10, 255))
    d.rectangle([rail_w, H - 12, W - rail_w, H - 9], fill=(255, 200, 60, 255))
    if top_h > 0:
        d.rectangle([rail_w, top_h - 4, W - rail_w, top_h], fill=(255, 210, 64, 255))


def draw_comic_text(im, text, cx, cy, font, fill_top, fill_bot=None, outline=(22, 26, 62), stroke=6, shadow=(10, 8)):
    """Bold arcade comic lettering with thick outline & drop shadow."""
    tmp = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    bbox = d.textbbox((0, 0), text, font=font, stroke_width=stroke)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = int(cx - tw / 2 - bbox[0])
    y = int(cy - th / 2 - bbox[1])
    if shadow:
        d.text((x + shadow[0], y + shadow[1]), text, font=font, fill=(0, 0, 0, 150),
               stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
    d.text((x, y), text, font=font, fill=fill_top + (255,),
           stroke_width=stroke, stroke_fill=outline + (255,))
    im.alpha_composite(tmp)


def draw_cartoon_mole(canvas, cx, cy, scale=1.0, golden=False, whacked=False, dizzy=False, peek=0.0):
    """Draw a cute, chunky 3D-shaded arcade mole with hard-hat, goggles & buck teeth."""
    s = scale
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    fur_main = (232, 178, 38) if golden else (164, 100, 48)
    fur_hi   = (255, 232, 118) if golden else (206, 138, 76)
    fur_dark = (146, 98, 12) if golden else (98, 54, 22)
    hat_main = (255, 214, 32) if golden else (228, 34, 26)
    hat_hi   = (255, 250, 170) if golden else (255, 116, 86)
    hat_dark = (176, 120, 8) if golden else (142, 14, 12)
    outline  = (34, 18, 10, 255)

    squish_y = 0.72 if whacked else (0.86 if dizzy else 1.0)
    squish_x = 1.15 if whacked else 1.0

    # Body dome
    bw = int(42 * s * squish_x)
    bh = int(52 * s * squish_y)
    by = cy + int(10 * s)
    d.rounded_rectangle([cx - bw, by - bh, cx + bw, by + int(22 * s)],
                        radius=int(34 * s), fill=fur_main + (255,), outline=outline, width=max(2, int(3 * s)))
    # Belly / muzzle highlight
    mw = int(28 * s * squish_x)
    mh = int(22 * s * squish_y)
    d.ellipse([cx - mw, by - int(16 * s * squish_y), cx + mw, by + mh],
              fill=fur_hi + (255,))
    # Shading crescent on right side
    d.arc([cx - bw + 3, by - bh + 3, cx + bw - 3, by + int(18 * s)],
          start=-30, end=80, fill=fur_dark + (180,), width=max(2, int(6 * s)))

    # Hard hat!
    hw = int(40 * s * squish_x)
    hh = int(24 * s * squish_y)
    hy = by - bh + int(6 * s)
    d.pieslice([cx - hw, hy - hh, cx + hw, hy + hh], start=180, end=360,
               fill=hat_main + (255,), outline=outline, width=max(2, int(3 * s)))
    # Hat rim
    d.rounded_rectangle([cx - int(46 * s * squish_x), hy - int(4 * s),
                         cx + int(46 * s * squish_x), hy + int(6 * s)],
                        radius=int(4 * s), fill=hat_dark + (255,), outline=outline, width=max(2, int(2 * s)))
    # Hat specular shine
    d.ellipse([cx - int(22 * s), hy - int(18 * s * squish_y),
               cx - int(4 * s), hy - int(6 * s * squish_y)], fill=hat_hi + (220,))

    # Eyes / Goggles
    ey = by - int(24 * s * squish_y)
    er = int(11 * s)
    if whacked or dizzy:
        # X eyes or spiral dizzy eyes!
        for ex in (cx - int(15 * s), cx + int(15 * s)):
            d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 255, 255, 255), outline=outline, width=2)
            r2 = int(6 * s)
            d.line([(ex - r2, ey - r2), (ex + r2, ey + r2)], fill=(30, 16, 10, 255), width=max(2, int(3 * s)))
            d.line([(ex + r2, ey - r2), (ex - r2, ey + r2)], fill=(30, 16, 10, 255), width=max(2, int(3 * s)))
    else:
        for ex in (cx - int(15 * s), cx + int(15 * s)):
            d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 255, 255, 255), outline=outline, width=2)
            pr = int(5 * s)
            d.ellipse([ex - pr, ey - pr, ex + pr, ey + pr], fill=(24, 18, 16, 255))
            d.ellipse([ex - int(2 * s), ey - int(4 * s), ex + int(1 * s), ey - int(1 * s)], fill=(255, 255, 255, 255))

    # Pink nose
    nw, nh = int(10 * s), int(7 * s)
    ny = by - int(10 * s * squish_y)
    d.ellipse([cx - nw, ny - nh, cx + nw, ny + nh], fill=(242, 92, 114, 255), outline=outline, width=2)

    # Buck teeth grin!
    ty = ny + int(7 * s)
    tw = int(11 * s)
    th = int(10 * s * squish_y)
    d.rectangle([cx - tw, ty, cx, ty + th], fill=(255, 255, 255, 255), outline=outline, width=2)
    d.rectangle([cx, ty, cx + tw, ty + th], fill=(255, 255, 255, 255), outline=outline, width=2)

    # Golden sparkles
    if golden and not whacked:
        draw_star(d, cx - int(44 * s), by - int(36 * s), int(10 * s), int(4 * s), (255, 255, 180, 255))
        draw_star(d, cx + int(44 * s), by - int(28 * s), int(8 * s), int(3 * s), (255, 240, 120, 255))

    canvas.alpha_composite(layer)


def make_mole_hole_filmstrip(fw=244, fh=118):
    """8-frame 3D mole hole vertical filmstrip:
        0: Empty 3D hole
        1: Peeking (hard-hat tip)
        2: Half-up (eyes peeking)
        3: Full-up (normal mole, +1)
        4: Full-up (golden bonus mole, +3)
        5: WHACKED! (cartoon mallet + POW starburst!)
        6: Dizzy retreat (stars orbiting)
        7: Empty-hole MISS puff
    """
    nframes = 8
    strip = Image.new("RGBA", (fw, fh * nframes), (0, 0, 0, 0))
    f_pow = load_font("Bangers-Regular.ttf", 34)

    cx = fw // 2
    rim_y = int(fh * 0.68)
    rx = int(fw * 0.36)
    ry = int(fh * 0.23)

    for idx in range(nframes):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # 1. Soft cast shadow on the arcade turf
        sh = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.ellipse([cx - rx - 14, rim_y - ry + 6, cx + rx + 18, rim_y + ry + 18], fill=(16, 48, 8, 125))
        sh = sh.filter(ImageFilter.GaussianBlur(5))
        fr.alpha_composite(sh)

        # 2. 3D raised cylindrical wood/amber collar (outer body)
        collar_h = 16
        d.ellipse([cx - rx - 10, rim_y - ry + collar_h - 8, cx + rx + 10, rim_y + ry + collar_h],
                  fill=C_WOOD_DARK + (255,), outline=(44, 18, 6, 255), width=3)
        # Side wall gradient fill
        d.rectangle([cx - rx - 10, rim_y - 2, cx + rx + 10, rim_y + collar_h - 4], fill=C_WOOD_DARK + (255,))
        # Top bevelled wooden rim
        d.ellipse([cx - rx - 10, rim_y - ry - 4, cx + rx + 10, rim_y + ry + 6],
                  fill=C_WOOD_MID + (255,), outline=(54, 22, 8, 255), width=3)
        # Rim top highlight arc
        d.arc([cx - rx - 6, rim_y - ry, cx + rx + 6, rim_y + ry + 2],
              start=195, end=345, fill=C_WOOD_LIGHT + (220,), width=5)

        # 3. Deep dark recessed hole opening
        irx = rx - 10
        iry = ry - 6
        d.ellipse([cx - irx, rim_y - iry, cx + irx, rim_y + iry],
                  fill=(14, 10, 8, 255), outline=(62, 26, 10, 255), width=3)
        # Inner tunnel rim depth shadow
        d.arc([cx - irx + 2, rim_y - iry + 2, cx + irx - 2, rim_y + iry - 2],
              start=180, end=360, fill=(38, 20, 10, 200), width=4)

        # 4. Mole clipped cleanly inside the hole opening!
        if idx in (1, 2, 3, 4, 5, 6):
            mole_layer = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            if idx == 1:      # Peeking
                draw_cartoon_mole(mole_layer, cx, rim_y + 38, scale=0.86)
            elif idx == 2:    # Half-up
                draw_cartoon_mole(mole_layer, cx, rim_y + 18, scale=0.88)
            elif idx == 3:    # Full-up normal
                draw_cartoon_mole(mole_layer, cx, rim_y - 4, scale=0.92)
            elif idx == 4:    # Full-up GOLDEN!
                draw_cartoon_mole(mole_layer, cx, rim_y - 6, scale=0.95, golden=True)
            elif idx == 5:    # WHACKED!
                draw_cartoon_mole(mole_layer, cx, rim_y + 6, scale=0.92, whacked=True)
            elif idx == 6:    # Dizzy retreat
                draw_cartoon_mole(mole_layer, cx, rim_y + 20, scale=0.88, dizzy=True)

            # Mask out anything below the front lip of the hole so the mole truly emerges FROM INSIDE the 3D hole!
            mask = Image.new("L", (fw, fh), 0)
            md = ImageDraw.Draw(mask)
            # Above hole center: full visibility
            md.rectangle([0, 0, fw, rim_y], fill=255)
            # Lower half of hole opening ellipse: visible inside the lip
            md.ellipse([cx - irx + 1, rim_y - iry, cx + irx - 1, rim_y + iry - 1], fill=255)
            clipped = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            clipped.paste(mole_layer, (0, 0), mask)
            fr.alpha_composite(clipped)

            # Front wooden lip rim highlight over the mole's lower edge
            d.arc([cx - rx - 7, rim_y - ry - 2, cx + rx + 7, rim_y + ry + 5],
                  start=10, end=170, fill=C_WOOD_LIGHT + (200,), width=4)

        # 5. Frame-specific FX overlays (WHACKED mallet + POW!, Dizzy stars, Miss puff)
        if idx == 5:
            # Comic POW starburst + rubber mallet bonking!
            burst = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            bd = ImageDraw.Draw(burst)
            draw_star(bd, cx, rim_y - 34, 54, 28, (255, 232, 42, 245), outline=(224, 34, 18, 255), width=4)
            # Mallet head angled on the right
            bd.rounded_rectangle([cx + 16, rim_y - 66, cx + 68, rim_y - 26],
                                 radius=12, fill=(32, 32, 36, 255), outline=(12, 12, 14, 255), width=3)
            bd.ellipse([cx + 22, rim_y - 60, cx + 44, rim_y - 46], fill=(82, 82, 92, 190))
            # Mallet handle
            bd.line([(cx + 64, rim_y - 36), (cx + 104, rim_y - 12)], fill=(26, 98, 214, 255), width=11)
            bd.line([(cx + 64, rim_y - 36), (cx + 104, rim_y - 12)], fill=(86, 168, 255, 255), width=4)
            fr.alpha_composite(burst)
            draw_comic_text(fr, "POW!", cx - 8, rim_y - 34, f_pow, (255, 255, 255),
                            outline=(210, 24, 16), stroke=4, shadow=(3, 3))
        elif idx == 6:
            # Orbiting golden stars
            for sx, sy, sr in ((cx - 38, rim_y - 36, 11), (cx + 36, rim_y - 42, 9), (cx, rim_y - 52, 8)):
                draw_star(d, sx, sy, sr, sr * 0.45, (255, 234, 68, 255), outline=(140, 60, 10, 255), width=2)
        elif idx == 7:
            # Empty-hole MISS puff + red X
            puff = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            pd = ImageDraw.Draw(puff)
            for px, py, pr in ((cx - 26, rim_y - 8, 16), (cx + 24, rim_y - 10, 14), (cx, rim_y - 18, 18)):
                pd.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(235, 235, 225, 165))
            puff = puff.filter(ImageFilter.GaussianBlur(2))
            fr.alpha_composite(puff)
            d.line([(cx - 18, rim_y - 26), (cx + 18, rim_y + 2)], fill=(236, 40, 34, 240), width=6)
            d.line([(cx + 18, rim_y - 26), (cx - 18, rim_y + 2)], fill=(236, 40, 34, 240), width=6)

        strip.paste(fr, (0, idx * fh))

    return strip


def make_led_digit_filmstrip(fw=34, fh=54):
    """11-frame glowing red 7-segment arcade LED digit strip: 0..9 + 10 (blank)."""
    # Segment map: A(top), B(tr), C(br), D(bot), E(bl), F(tl), G(mid)
    SEGS = {
        0: (1, 1, 1, 1, 1, 1, 0),
        1: (0, 1, 1, 0, 0, 0, 0),
        2: (1, 1, 0, 1, 1, 0, 1),
        3: (1, 1, 1, 1, 0, 0, 1),
        4: (0, 1, 1, 0, 0, 1, 1),
        5: (1, 0, 1, 1, 0, 1, 1),
        6: (1, 0, 1, 1, 1, 1, 1),
        7: (1, 1, 1, 0, 0, 0, 0),
        8: (1, 1, 1, 1, 1, 1, 1),
        9: (1, 1, 1, 1, 0, 1, 1),
        10: (0, 0, 0, 0, 0, 0, 0),
    }
    strip = Image.new("RGBA", (fw, fh * 11), (0, 0, 0, 0))
    m = 5
    t = 5
    mid_y = fh // 2

    def seg_poly(idx):
        if idx == 0:   # A top
            return [(m + 3, m), (fw - m - 3, m), (fw - m - 6, m + t), (m + 6, m + t)]
        elif idx == 1: # B top-right
            return [(fw - m, m + 3), (fw - m, mid_y - 2), (fw - m - t, mid_y - 4), (fw - m - t, m + 6)]
        elif idx == 2: # C bot-right
            return [(fw - m, mid_y + 2), (fw - m, fh - m - 3), (fw - m - t, fh - m - 6), (fw - m - t, mid_y + 4)]
        elif idx == 3: # D bottom
            return [(m + 6, fh - m - t), (fw - m - 6, fh - m - t), (fw - m - 3, fh - m), (m + 3, fh - m)]
        elif idx == 4: # E bot-left
            return [(m, mid_y + 2), (m + t, mid_y + 4), (m + t, fh - m - 6), (m, fh - m - 3)]
        elif idx == 5: # F top-left
            return [(m, m + 3), (m + t, m + 6), (m + t, mid_y - 4), (m, mid_y - 2)]
        else:          # G middle
            return [(m + 4, mid_y - t // 2), (fw - m - 4, mid_y - t // 2),
                    (fw - m - 2, mid_y), (fw - m - 4, mid_y + t // 2),
                    (m + 4, mid_y + t // 2), (m + 2, mid_y)]

    for digit in range(11):
        fr = Image.new("RGBA", (fw, fh), (18, 6, 6, 255))
        glow = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)
        gd = ImageDraw.Draw(glow)
        bits = SEGS[digit]
        for s_i in range(7):
            poly = seg_poly(s_i)
            if bits[s_i]:
                gd.polygon(poly, fill=C_LED_GLOW + (200,))
            else:
                d.polygon(poly, fill=C_LED_OFF + (255,))
        glow = glow.filter(ImageFilter.GaussianBlur(2.5))
        fr.alpha_composite(glow)
        d2 = ImageDraw.Draw(fr)
        for s_i in range(7):
            if bits[s_i]:
                d2.polygon(seg_poly(s_i), fill=C_LED_ON + (255,))
        strip.paste(fr, (0, digit * fh))
    return strip


def make_level_filmstrip(fw=64, fh=54):
    """9-frame glowing amber LED level readout: L1..L9."""
    strip = Image.new("RGBA", (fw, fh * 9), (0, 0, 0, 0))
    font = load_font("Silkscreen-Bold.ttf", 28)
    for lvl in range(1, 10):
        fr = Image.new("RGBA", (fw, fh), (18, 10, 6, 255))
        d = ImageDraw.Draw(fr)
        d.rectangle([1, 1, fw - 2, fh - 2], outline=(90, 48, 24, 255), width=2)
        col = (255, 210, 48) if lvl < 7 else (255, 72, 36)
        txt = f"L{lvl}"
        bb = d.textbbox((0, 0), txt, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.text(((fw - tw) // 2 - bb[0], (fh - th) // 2 - bb[1]), txt, font=font, fill=col + (255,))
        strip.paste(fr, (0, (lvl - 1) * fh))
    return strip


def make_pad_test_filmstrip(fw=380, fh=76):
    """17-frame LED readout for Options live Pad Tester: 0=TAP PAD 1..16, 1..16=PAD N HIT!"""
    strip = Image.new("RGBA", (fw, fh * 17), (0, 0, 0, 0))
    font = load_font("Silkscreen-Bold.ttf", 26)
    font_sm = load_font("BarlowSemiCondensed-SemiBold.ttf", 24)
    for i in range(17):
        fr = Image.new("RGBA", (fw, fh), (18, 12, 14, 255))
        d = ImageDraw.Draw(fr)
        border = (90, 50, 36) if i == 0 else (76, 236, 94)
        d.rounded_rectangle([2, 2, fw - 3, fh - 3], radius=10, outline=border + (255,), width=3)
        if i == 0:
            txt = "TAP ANY MPC PAD TO TEST"
            bb = d.textbbox((0, 0), txt, font=font_sm)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            d.text(((fw - tw) // 2 - bb[0], (fh - th) // 2 - bb[1]), txt, font=font_sm, fill=(210, 175, 140, 255))
        else:
            row = (i - 1) // 4 + 1
            col = (i - 1) % 4 + 1
            txt = f"PAD {i}  (R{row} C{col})"
            bb = d.textbbox((0, 0), txt, font=font)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            d.text(((fw - tw) // 2 - bb[0], (fh - th) // 2 - bb[1]), txt, font=font, fill=(104, 255, 118, 255))
        strip.paste(fr, (0, i * fh))
    return strip


def make_new_best_filmstrip(fw=520, fh=66):
    """2-frame badge for Game Over screen: 0=NICE WHACKING!, 1=NEW HIGH SCORE!"""
    strip = Image.new("RGBA", (fw, fh * 2), (0, 0, 0, 0))
    font = load_font("Bangers-Regular.ttf", 40)
    # Frame 0
    f0 = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    draw_comic_text(f0, "GOOD GAME! HIT PLAY AGAIN!", fw // 2, fh // 2, font,
                    (255, 242, 180), outline=C_NAVY, stroke=4, shadow=(3, 3))
    strip.paste(f0, (0, 0))
    # Frame 1
    f1 = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    d1 = ImageDraw.Draw(f1)
    d1.rounded_rectangle([6, 4, fw - 7, fh - 5], radius=16,
                         fill=(255, 206, 24, 255), outline=(200, 32, 16, 255), width=4)
    draw_star(d1, 42, fh // 2, 18, 8, (255, 255, 220, 255), outline=(180, 36, 12, 255), width=2)
    draw_star(d1, fw - 42, fh // 2, 18, 8, (255, 255, 220, 255), outline=(180, 36, 12, 255), width=2)
    draw_comic_text(f1, "NEW HIGH SCORE!", fw // 2, fh // 2, font,
                    (255, 255, 255), outline=(190, 22, 14), stroke=5, shadow=(3, 3))
    strip.paste(f1, (0, fh))
    return strip


def make_arcade_button(w, h, label, bg_top, bg_bot, text_col=(255, 255, 255), lit=False, font_size=36):
    """Chunky 3D glossy arcade cabinet push-button."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Drop shadow
    d.rounded_rectangle([4, 6, w - 2, h - 1], radius=18, fill=(0, 0, 0, 120))
    # Outer bezel
    rim = (255, 246, 160) if lit else (36, 20, 16)
    d.rounded_rectangle([0, 0, w - 5, h - 6], radius=18, fill=bg_bot + (255,), outline=rim + (255,), width=4 if lit else 3)
    # Inner bright face
    d.rounded_rectangle([5, 4, w - 10, h - 14], radius=14, fill=bg_top + (255,))
    # Glossy top highlight (alpha-composited properly, never replacing RGBA alpha!)
    gloss = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).rounded_rectangle([12, 8, w - 17, h // 2 - 4], radius=10, fill=(255, 255, 255, 72))
    im.alpha_composite(gloss)
    d = ImageDraw.Draw(im)

    font = load_font("ArchivoBlack-Regular.ttf", font_size)
    bb = d.textbbox((0, 0), label, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (w - 5 - tw) // 2 - bb[0]
    ty = (h - 10 - th) // 2 - bb[1]
    d.text((tx + 2, ty + 2), label, font=font, fill=(0, 0, 0, 145))
    d.text((tx, ty), label, font=font, fill=text_col + (255,))
    return im


def make_vol_knob_strip(size=84, nframes=65):
    """Compact arcade volume dial filmstrip for Options screen."""
    strip = Image.new("RGBA", (size, size * nframes), (0, 0, 0, 0))
    cx = cy = size // 2
    r = size // 2 - 6
    for i in range(nframes):
        fr = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)
        frac = i / float(nframes - 1)
        # Track arc
        d.arc([4, 4, size - 4, size - 4], start=135, end=405, fill=(60, 42, 34, 255), width=6)
        if frac > 0.01:
            d.arc([4, 4, size - 4, size - 4], start=135, end=135 + 270 * frac, fill=(255, 210, 48, 255), width=6)
        # Knob body
        d.ellipse([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6],
                  fill=(44, 34, 32, 255), outline=(220, 160, 80, 255), width=3)
        # Pointer (4+ px wide per house rule)
        ang = math.radians(135 + 270 * frac)
        x0 = cx + (r - 22) * math.cos(ang)
        y0 = cy + (r - 22) * math.sin(ang)
        x1 = cx + (r - 9) * math.cos(ang)
        y1 = cy + (r - 9) * math.sin(ang)
        d.line([(x0, y0), (x1, y1)], fill=(255, 240, 120, 255), width=5)
        strip.paste(fr, (0, i * size))
    return strip


def draw_menu_bg():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    # Top arcade marquee sunburst
    top_h = 286
    draw_sunburst(im, W // 2, 146, C_CAB_ORANGE, C_CAB_YELLOW, rays=28, radius=900)
    # Bottom green arcade cabinet deck
    deck = Image.new("RGBA", (W, H - top_h), (0, 0, 0, 0))
    draw_sunburst(deck, W // 2, 220, C_DECK_GREEN, C_DECK_LIME, rays=22, radius=900)
    im.alpha_composite(deck, (0, top_h))

    draw_arcade_frame(im, top_h=top_h)

    # Marquee inner rounded panel
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([76, 16, W - 76, top_h - 16], radius=26,
                        fill=(246, 98, 18, 255), outline=(146, 232, 52, 255), width=8)
    # Inner starburst clipped to marquee
    mb = Image.new("RGBA", (W - 168, top_h - 48), (0, 0, 0, 0))
    draw_sunburst(mb, mb.width // 2, mb.height // 2, (248, 114, 18), (255, 230, 52), rays=24, radius=700)
    mask = Image.new("L", mb.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, mb.width - 1, mb.height - 1], radius=20, fill=255)
    im.paste(mb, (84, 24), mask)

    # Cheeky mole mascots flanking the title!
    draw_cartoon_mole(im, 215, 178, scale=1.22, golden=False)
    draw_cartoon_mole(im, W - 215, 178, scale=1.22, golden=True)

    # Big iconic title
    f_title = load_font("Bangers-Regular.ttf", 122)
    draw_comic_text(im, "WHACKZ GAME!", W // 2, 128, f_title, (255, 248, 180),
                    outline=C_NAVY, stroke=9, shadow=(8, 8))
    f_sub = load_font("ArchivoBlack-Regular.ttf", 26)
    draw_comic_text(im, "4x4 MPC PAD ARCADE", W // 2, 224, f_sub, (255, 255, 255),
                    outline=(180, 28, 14), stroke=4, shadow=(3, 3))

    # Official Greasy.wtf logo mark on the marquee (per house rule)
    gc_mark.stamp(im, W - 235, 36, 130, (255, 248, 232, 245))

    # Bottom footer hint
    f_hint = load_font("BarlowSemiCondensed-SemiBold.ttf", 24)
    draw_comic_text(im, "SMASH MOLES WITH YOUR 16 MPC PADS  •  SPEED RISES AS TIME COUNTS DOWN!",
                    W // 2, 588, f_hint, (255, 252, 220), outline=(28, 62, 12), stroke=3, shadow=(2, 2))
    return im


def draw_play_bg(hole_positions, hole_w, hole_h):
    """Playfield background: NO top banner! Just compact OG LED score bezel + 4x4 deck."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    draw_sunburst(im, W // 2, 360, C_DECK_GREEN, C_DECK_LIME, rays=26, radius=920)
    draw_arcade_frame(im, top_h=0)

    d = ImageDraw.Draw(im)
    # Compact OG rectangular LED score bezel just above the 4x4 holes
    bx0, by0, bx1, by1 = 68, 8, 1148, 102
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=14,
                        fill=C_CAB_RED + (255,), outline=(255, 214, 54, 255), width=4)
    d.rounded_rectangle([bx0 + 6, by0 + 6, bx1 - 6, by1 - 6], radius=10,
                        fill=(146, 26, 12, 255))

    # Three dark recessed LED windows: SCORE, TIME (+ LVL), HI-SCORE
    f_lbl = load_font("ArchivoBlack-Regular.ttf", 19)
    windows = [
        (106,  14, 240, 82, "SCORE"),
        (466,  14, 304, 82, "TIME   •   LVL"),
        (866,  14, 240, 82, "HI-SCORE"),
    ]
    for wx, wy, ww, wh, title in windows:
        d.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=10,
                            fill=C_BEZEL_DARK + (255,), outline=C_BEZEL_RIM + (255,), width=3)
        bb = d.textbbox((0, 0), title, font=f_lbl)
        tw = bb[2] - bb[0]
        d.text((wx + (ww - tw) // 2 - bb[0], wy + 3), title, font=f_lbl, fill=(255, 224, 108, 255))

    # Subtle pad numbers (1..16) painted neatly beneath each hole collar on the turf
    f_pad = load_font("BarlowSemiCondensed-SemiBold.ttf", 17)
    pill_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill_layer)
    for pad_idx, (hx, hy) in enumerate(hole_positions):
        txt = f"PAD {pad_idx + 1}"
        bb = pd.textbbox((0, 0), txt, font=f_pad)
        tw = bb[2] - bb[0]
        tx = hx + (hole_w - tw) // 2 - bb[0]
        ty = hy + hole_h - 3
        pd.rounded_rectangle([tx - 9, ty - 1, tx + tw + 9, ty + 19], radius=6, fill=(20, 56, 10, 195))
        pd.text((tx, ty - 2), txt, font=f_pad, fill=(248, 255, 200, 245))
    im.alpha_composite(pill_layer)

    return im


def draw_subscreen_bg(title_text):
    """Shared arcade cabinet header + dark scoreboard panel for High Scores & Options."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    hdr_h = 118
    draw_sunburst(im, W // 2, 60, C_CAB_ORANGE, C_CAB_YELLOW, rays=24, radius=800)
    lower = Image.new("RGBA", (W, H - hdr_h), (0, 0, 0, 0))
    draw_sunburst(lower, W // 2, 260, C_DECK_GREEN, C_DECK_LIME, rays=22, radius=900)
    im.alpha_composite(lower, (0, hdr_h))
    draw_arcade_frame(im, top_h=hdr_h)

    f_hdr = load_font("Bangers-Regular.ttf", 76)
    draw_comic_text(im, title_text, W // 2, 58, f_hdr, (255, 248, 180),
                    outline=C_NAVY, stroke=6, shadow=(4, 4))
    gc_mark.stamp(im, W - 210, 28, 124, (255, 248, 232, 245))

    # Central dark cabinet panel
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([92, 134, W - 92, 514], radius=20,
                        fill=(26, 18, 22, 238), outline=(255, 210, 54, 255), width=4)
    return im


def draw_scores_bg():
    im = draw_subscreen_bg("HIGH SCORES")
    d = ImageDraw.Draw(im)
    f_rank = load_font("ArchivoBlack-Regular.ttf", 34)
    f_pts  = load_font("BarlowSemiCondensed-SemiBold.ttf", 24)
    rank_cols = [
        (255, 218, 52),   # #1 Gold
        (220, 228, 238),  # #2 Silver
        (232, 144, 68),   # #3 Bronze
        (240, 198, 120),  # #4
        (220, 178, 110),  # #5
    ]
    labels = ["1ST PLACE", "2ND PLACE", "3RD PLACE", "4TH PLACE", "5TH PLACE"]
    for r in range(5):
        ry = 152 + r * 68
        d.rounded_rectangle([140, ry, W - 140, ry + 58], radius=12,
                            fill=(42, 24, 24, 255), outline=(92, 50, 34, 255), width=2)
        d.text((178, ry + 10), f"#{r + 1}   {labels[r]}", font=f_rank, fill=rank_cols[r] + (255,))
        d.text((W - 270, ry + 16), "PTS", font=f_pts, fill=(210, 170, 130, 255))
    return im


def draw_options_bg():
    im = draw_subscreen_bg("OPTIONS")
    d = ImageDraw.Draw(im)
    f_sec = load_font("ArchivoBlack-Regular.ttf", 24)
    # Left column headers
    d.text((130, 152), "DIFFICULTY", font=f_sec, fill=(255, 224, 90, 255))
    d.text((130, 272), "ROUND TIME", font=f_sec, fill=(255, 224, 90, 255))
    d.text((130, 392), "AUDIO MODE", font=f_sec, fill=(255, 224, 90, 255))
    # Right column headers
    d.text((680, 152), "MPC PAD MAP", font=f_sec, fill=(255, 224, 90, 255))
    d.text((680, 272), "LIVE PAD TESTER", font=f_sec, fill=(255, 224, 90, 255))
    d.text((680, 392), "SFX VOLUME", font=f_sec, fill=(255, 224, 90, 255))
    # Divider
    d.line([(640, 156), (640, 496)], fill=(110, 68, 42, 200), width=3)
    return im


def draw_gameover_bg():
    im = draw_subscreen_bg("TIME'S UP!")
    d = ImageDraw.Draw(im)
    f_lbl = load_font("ArchivoBlack-Regular.ttf", 28)
    # Two big score boxes inside the dark panel
    d.rounded_rectangle([180, 162, 600, 344], radius=16,
                        fill=(18, 8, 8, 255), outline=(255, 190, 48, 255), width=3)
    d.rounded_rectangle([680, 162, 1100, 344], radius=16,
                        fill=(18, 8, 8, 255), outline=(255, 190, 48, 255), width=3)
    for cx, txt in ((390, "FINAL SCORE"), (890, "HIGH SCORE")):
        bb = d.textbbox((0, 0), txt, font=f_lbl)
        tw = bb[2] - bb[0]
        d.text((cx - tw // 2 - bb[0], 178), txt, font=f_lbl, fill=(255, 228, 108, 255))
    return im


# ---------------------------------------------------------------------------
# TUI.json & Q-Links.json helpers
# ---------------------------------------------------------------------------

def entry_image_regular(name, img, x, y, w, h, cond=None):
    b = {
        "version": 2 if cond else 1,
        "acceptsHWFocus": "No",
        "showWhenDataModelInvalid": "Show",
        "whenVisible": "Always",
        "boundsType": "Absolute",
        "bounds": f"{x} {y} {w} {h}",
    }
    if cond:
        b["additionalInvalidatingHandles"] = [cond]
    return {
        "version": 2,
        "componentData": {
            "version": 1,
            "name": name,
            "type": "Image",
            "data": {"version": 2, "imageType": "Regular", "colour": "0", "image": img},
        },
        "handle remapping": {"version": 1, "map": []},
        "bounds": b,
    }


def entry_image_filmstrip(name, img, nframes, param_idx, x, y, w, h, cond=None):
    b = {
        "version": 2 if cond else 1,
        "acceptsHWFocus": "No",
        "showWhenDataModelInvalid": "Hide",
        "whenVisible": "Always",
        "boundsType": "Absolute",
        "bounds": f"{x} {y} {w} {h}",
    }
    if cond:
        b["additionalInvalidatingHandles"] = [cond]
    return {
        "version": 2,
        "componentData": {
            "version": 1,
            "name": name,
            "type": "Image",
            "data": {
                "version": 2,
                "imageType": "FilmStrip",
                "colour": "0",
                "image": img,
                "numFrames": nframes,
                "handleName": f"Parameter {param_idx}",
            },
        },
        "handle remapping": {"version": 1, "map": []},
        "bounds": b,
    }


def entry_button(name, on_img, off_img, button_id, group_n, param_idx, x, y, w, h, cond=None):
    b = {
        "version": 2 if cond else 1,
        "acceptsHWFocus": "Yes",
        "showWhenDataModelInvalid": "Hide",
        "whenVisible": "Always",
        "boundsType": "Absolute",
        "bounds": f"{x} {y} {w} {h}",
    }
    if cond:
        b["additionalInvalidatingHandles"] = [cond]
    return {
        "version": 2,
        "componentData": {
            "version": 1,
            "name": name,
            "type": "Button",
            "data": {
                "version": 2,
                "onImage": on_img,
                "offImage": off_img,
                "buttonId": button_id,
                "numButtonsInGroup": group_n,
                "handleName": f"Parameter {param_idx}",
                "gestureBehaviour": "Instant",
            },
        },
        "handle remapping": {"version": 1, "map": []},
        "bounds": b,
    }


def entry_knob(name, img, nframes, param_idx, x, y, w, h, cond=None):
    b = {
        "version": 2 if cond else 1,
        "acceptsHWFocus": "Yes",
        "showWhenDataModelInvalid": "Hide",
        "whenVisible": "Always",
        "boundsType": "Absolute",
        "bounds": f"{x} {y} {w} {h}",
    }
    if cond:
        b["additionalInvalidatingHandles"] = [cond]
    return {
        "version": 2,
        "componentData": {
            "version": 1,
            "name": name,
            "type": "Knob",
            "data": {
                "version": 3,
                "knobType": "FilmStrip",
                "filmStrip": img,
                "numFrames": nframes,
                "invert": False,
                "dragOrientation": "Vertical",
                "handleName": f"Parameter {param_idx}",
            },
        },
        "handle remapping": {"version": 1, "map": []},
        "bounds": b,
    }


def check_touch_overlaps(entries):
    """Fail build if two interactive controls on the same screen overlap."""
    by_cond = {}
    for e in entries:
        t = e["componentData"]["type"]
        if t not in ("Button", "Knob", "Slider"):
            continue
        b = e["bounds"]
        cond = tuple(b.get("additionalInvalidatingHandles", []))
        x, y, w, h = [int(float(v)) for v in b["bounds"].split()]
        by_cond.setdefault(cond, []).append((e["componentData"]["name"], x, y, x + w, y + h))
    for cond, rects in by_cond.items():
        for i in range(len(rects)):
            n1, x1, y1, r1, b1 = rects[i]
            for j in range(i + 1, len(rects)):
                n2, x2, y2, r2, b2 = rects[j]
                if x1 < r2 and x2 < r1 and y1 < b2 and y2 < b1:
                    raise RuntimeError(f"Touch overlap on {cond}: {n1} and {n2}")


def render_preview_screen(skins_dir, entries, param_vals, screen_idx):
    """Offline compositor to verify every screen visually."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    cond_want = f"IndexedEnabling/{screen_idx}/5/Parameter 1"
    for e in entries:
        conds = e["bounds"].get("additionalInvalidatingHandles", [])
        if conds and cond_want not in conds:
            continue
        x, y, w, h = [int(float(v)) for v in e["bounds"]["bounds"].split()]
        cd = e["componentData"]
        t = cd["type"]
        data = cd["data"]
        if t == "Image":
            img = Image.open(os.path.join(skins_dir, data["image"])).convert("RGBA")
            if data["imageType"] == "Regular":
                canvas.alpha_composite(img, (x, y))
            else:
                nf = data["numFrames"]
                pidx = int(data["handleName"].split()[-1])
                fidx = max(0, min(nf - 1, int(param_vals.get(pidx, 0))))
                fh = img.height // nf
                fr = img.crop((0, fidx * fh, img.width, (fidx + 1) * fh))
                if fr.size != (w, h):
                    fr = fr.resize((w, h), Image.Resampling.LANCZOS)
                canvas.alpha_composite(fr, (x, y))
        elif t == "Button":
            pidx = int(data["handleName"].split()[-1])
            val = int(param_vals.get(pidx, 0))
            lit = (val == data["buttonId"])
            img = Image.open(os.path.join(skins_dir, data["onImage"] if lit else data["offImage"])).convert("RGBA")
            canvas.alpha_composite(img, (x, y))
        elif t == "Knob":
            img = Image.open(os.path.join(skins_dir, data["filmStrip"])).convert("RGBA")
            nf = data["numFrames"]
            pidx = int(data["handleName"].split()[-1])
            frac = float(param_vals.get(pidx, 0.8))
            fidx = max(0, min(nf - 1, int(round(frac * (nf - 1)))))
            fh = img.height // nf
            fr = img.crop((0, fidx * fh, img.width, (fidx + 1) * fh))
            canvas.alpha_composite(fr, (x, y))
    return canvas


def draw_tile(path):
    """Sounds mode tile (270x110), drawn at 4x: sunburst, green frame, two moles and the name on two lines."""
    s = 4
    w, h = 270 * s, 110 * s
    im = Image.new("RGBA", (w, h), (246, 98, 18, 255))
    draw_sunburst(im, w // 2, h // 2, (248, 114, 18), (255, 230, 52), rays=24, radius=w)
    draw_cartoon_mole(im, 36 * s, 74 * s, scale=2.2, golden=False)
    draw_cartoon_mole(im, w - 36 * s, 74 * s, scale=2.2, golden=True)
    for text, y, size in (("WHACKZ", 36, 50), ("GAME", 77, 50)):
        draw_comic_text(im, text, w // 2, y * s, load_font("Bangers-Regular.ttf", size * s), (255, 248, 180),
                        outline=C_NAVY, stroke=3 * s, shadow=(2 * s, 2 * s))
    ImageDraw.Draw(im).rounded_rectangle([2 * s, 2 * s, w - 2 * s, h - 2 * s], radius=6 * s,
                                         outline=(146, 232, 52, 255), width=4 * s)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=8 * s, fill=255)
    im.putalpha(mask)
    im.resize((270, 110), Image.LANCZOS).save(path, optimize=True)


def main():
    draw_tile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "browser_images", "soundsmode.png"))

    ap = argparse.ArgumentParser()
    ap.add_argument("params_json")
    ap.add_argument("out_dir")
    ap.add_argument("--preview", default="")
    args = ap.parse_args()

    with open(args.params_json, "r", encoding="utf-8") as f:
        pdata = json.load(f)
    params = {p["name"]: p["index"] for p in pdata["params"]}

    P_VOL    = params["Volume"]
    P_SCREEN = params["Screen"]
    P_DIFF   = params["Difficulty"]
    P_RTIME  = params["Round Time"]
    P_PADMAP = params["Pad Map"]
    P_AUDIO  = params["Audio Mode"]
    P_RESET  = params["Reset Scores"]
    P_HOLE0  = params["Hole 1"]
    P_SC2    = params["Score 100s"]
    P_SC1    = params["Score 10s"]
    P_SC0    = params["Score 1s"]
    P_TM1    = params["Time 10s"]
    P_TM0    = params["Time 1s"]
    P_BS2    = params["Best 100s"]
    P_BS1    = params["Best 10s"]
    P_BS0    = params["Best 1s"]
    P_LVL    = params["Level"]
    P_NEWB   = params["New Best"]
    P_LPAD   = params["Last Pad"]
    P_HI1D2  = params["R1 100s"]

    os.makedirs(args.out_dir, exist_ok=True)

    # 4x4 hole layout (bottom-left = Pad 1 / hole_0 .. top-right = Pad 16 / hole_15)
    hole_w, hole_h = 244, 106
    col_xs = [92, 376, 660, 944]
    row_ys = [110, 234, 358, 482]  # row 0 = top (Pads 13..16), row 3 = bottom (Pads 1..4)
    hole_positions = []
    for pad in range(16):
        c = pad % 4
        r = 3 - (pad // 4)
        hole_positions.append((col_xs[c], row_ys[r]))

    # 1. Generate shared artwork & filmstrips
    make_mole_hole_filmstrip(hole_w, hole_h).save(os.path.join(args.out_dir, "mole_hole.png"))
    make_led_digit_filmstrip(34, 54).save(os.path.join(args.out_dir, "led_digit.png"))
    make_led_digit_filmstrip(52, 82).save(os.path.join(args.out_dir, "led_digit_lg.png"))
    make_level_filmstrip(64, 54).save(os.path.join(args.out_dir, "level_led.png"))
    make_pad_test_filmstrip(420, 72).save(os.path.join(args.out_dir, "pad_test.png"))
    make_new_best_filmstrip(520, 66).save(os.path.join(args.out_dir, "new_best.png"))
    make_vol_knob_strip(84, 65).save(os.path.join(args.out_dir, "vol_knob.png"))

    # Backgrounds for the 5 screens
    draw_menu_bg().save(os.path.join(args.out_dir, "bg_menu.png"))
    draw_play_bg(hole_positions, hole_w, hole_h).save(os.path.join(args.out_dir, "bg_play.png"))
    draw_scores_bg().save(os.path.join(args.out_dir, "bg_scores.png"))
    draw_options_bg().save(os.path.join(args.out_dir, "bg_options.png"))
    draw_gameover_bg().save(os.path.join(args.out_dir, "bg_gameover.png"))

    # Buttons helper
    def save_btn(stem, w, h, label, c_top, c_bot, font_size=34):
        make_arcade_button(w, h, label, c_top, c_bot, lit=False, font_size=font_size).save(
            os.path.join(args.out_dir, f"{stem}_off.png"))
        make_arcade_button(w, h, label, (min(255, c_top[0] + 35), min(255, c_top[1] + 35), min(255, c_top[2] + 35)),
                           c_top, lit=True, font_size=font_size).save(
            os.path.join(args.out_dir, f"{stem}_on.png"))
        return f"{stem}_on.png", f"{stem}_off.png"

    b_play   = save_btn("btn_play",    460, 108, "PLAY GAME",   (44, 198, 52),  (24, 128, 30), 46)
    b_scores = save_btn("btn_scores",  360,  88, "HIGH SCORES", (242, 134, 22), (176, 78, 12), 34)
    b_opts   = save_btn("btn_options", 360,  88, "OPTIONS",     (38, 142, 228), (22, 86, 164), 34)
    b_menu_s = save_btn("btn_menu_sm",  84,  68, "MENU",        (216, 44, 34),  (138, 22, 18), 18)
    b_back   = save_btn("btn_back",    300,  76, "MAIN MENU",   (220, 62, 34),  (148, 32, 18), 30)
    b_play2  = save_btn("btn_play2",   300,  76, "PLAY AGAIN",  (44, 198, 52),  (24, 128, 30), 30)
    b_playnw = save_btn("btn_playnow", 300,  76, "PLAY NOW",    (44, 198, 52),  (24, 128, 30), 30)
    b_reset  = save_btn("btn_reset",   220,  76, "RESET",       (120, 52, 46),  (74, 28, 24),  28)

    # Option choice buttons
    def save_opt_btn(stem, w, h, label):
        make_arcade_button(w, h, label, (76, 62, 64), (44, 34, 38),
                           text_col=(210, 200, 195), lit=False, font_size=22).save(
            os.path.join(args.out_dir, f"{stem}_off.png"))
        make_arcade_button(w, h, label, (244, 148, 26), (186, 86, 12),
                           text_col=(255, 255, 255), lit=True, font_size=22).save(
            os.path.join(args.out_dir, f"{stem}_on.png"))
        return f"{stem}_on.png", f"{stem}_off.png"

    opt_diff  = [save_opt_btn(f"opt_diff_{i}",  150, 64, lbl) for i, lbl in enumerate(("EASY", "NORMAL", "TURBO"))]
    opt_time  = [save_opt_btn(f"opt_time_{i}",  150, 64, lbl) for i, lbl in enumerate(("30s", "45s", "60s"))]
    opt_audio = [save_opt_btn(f"opt_audio_{i}", 150, 64, lbl) for i, lbl in enumerate(("FULL", "SFX", "MUTE"))]
    opt_pad   = [save_opt_btn(f"opt_pad_{i}",   110, 64, lbl) for i, lbl in enumerate(("SCALE", "CHROM", "C1", "C2"))]

    # 2. Assemble TUI.json components across all 5 screens
    entries = []
    c_menu = f"IndexedEnabling/0/5/Parameter {P_SCREEN}"
    c_play = f"IndexedEnabling/1/5/Parameter {P_SCREEN}"
    c_scor = f"IndexedEnabling/2/5/Parameter {P_SCREEN}"
    c_opts = f"IndexedEnabling/3/5/Parameter {P_SCREEN}"
    c_over = f"IndexedEnabling/4/5/Parameter {P_SCREEN}"

    # --- SCREEN 0: MAIN MENU ---
    entries.append(entry_image_regular("bg_menu", "bg_menu.png", 0, 0, W, H, c_menu))
    entries.append(entry_button("menu_play",   b_play[0],   b_play[1],   1, 5, P_SCREEN, 410, 314, 460, 108, c_menu))
    entries.append(entry_button("menu_scores", b_scores[0], b_scores[1], 2, 5, P_SCREEN, 244, 456, 360,  88, c_menu))
    entries.append(entry_button("menu_opts",   b_opts[0],   b_opts[1],   3, 5, P_SCREEN, 676, 456, 360,  88, c_menu))

    # --- SCREEN 1: PLAYFIELD (NO TOP BANNER!) ---
    entries.append(entry_image_regular("bg_play", "bg_play.png", 0, 0, W, H, c_play))
    # Score LEDs (3 digits)
    for i, pidx in enumerate((P_SC2, P_SC1, P_SC0)):
        entries.append(entry_image_filmstrip(f"play_sc_{i}", "led_digit.png", 11, pidx, 166 + i * 40, 38, 34, 54, c_play))
    # Time LEDs (2 digits) + Level badge
    entries.append(entry_image_filmstrip("play_tm_1", "led_digit.png", 11, P_TM1, 514, 38, 34, 54, c_play))
    entries.append(entry_image_filmstrip("play_tm_0", "led_digit.png", 11, P_TM0, 554, 38, 34, 54, c_play))
    entries.append(entry_image_filmstrip("play_lvl",  "level_led.png",  9, P_LVL, 646, 38, 64, 54, c_play))
    # Hi-Score LEDs (3 digits)
    for i, pidx in enumerate((P_BS2, P_BS1, P_BS0)):
        entries.append(entry_image_filmstrip(f"play_bs_{i}", "led_digit.png", 11, pidx, 926 + i * 40, 38, 34, 54, c_play))
    # Small Menu exit button
    entries.append(entry_button("play_menu", b_menu_s[0], b_menu_s[1], 0, 5, P_SCREEN, 1164, 20, 84, 68, c_play))
    # 4x4 Mole Holes (16 FilmStrip Images)
    for pad in range(16):
        hx, hy = hole_positions[pad]
        entries.append(entry_image_filmstrip(f"hole_{pad}", "mole_hole.png", 8, P_HOLE0 + pad, hx, hy, hole_w, hole_h, c_play))

    # --- SCREEN 2: HIGH SCORES ---
    entries.append(entry_image_regular("bg_scores", "bg_scores.png", 0, 0, W, H, c_scor))
    for r in range(5):
        ry = 154 + r * 68
        base = P_HI1D2 + r * 3
        for d_i in range(3):
            entries.append(entry_image_filmstrip(f"hi_{r}_{d_i}", "led_digit.png", 11, base + d_i,
                                                 868 + d_i * 40, ry, 34, 54, c_scor))
    entries.append(entry_button("scores_back",  b_back[0],   b_back[1],   0, 5, P_SCREEN, 190, 534, 300, 76, c_scor))
    entries.append(entry_button("scores_play",  b_playnw[0], b_playnw[1], 1, 5, P_SCREEN, 530, 534, 300, 76, c_scor))
    entries.append(entry_button("scores_reset", b_reset[0],  b_reset[1],  1, 1, P_RESET,  870, 534, 220, 76, c_scor))

    # --- SCREEN 3: OPTIONS ---
    entries.append(entry_image_regular("bg_options", "bg_options.png", 0, 0, W, H, c_opts))
    for i, (on_i, off_i) in enumerate(opt_diff):
        entries.append(entry_button(f"opt_diff_{i}", on_i, off_i, i, 3, P_DIFF, 130 + i * 162, 188, 150, 64, c_opts))
    for i, (on_i, off_i) in enumerate(opt_time):
        entries.append(entry_button(f"opt_time_{i}", on_i, off_i, i, 3, P_RTIME, 130 + i * 162, 308, 150, 64, c_opts))
    for i, (on_i, off_i) in enumerate(opt_audio):
        entries.append(entry_button(f"opt_audio_{i}", on_i, off_i, i, 3, P_AUDIO, 130 + i * 162, 428, 150, 64, c_opts))
    for i, (on_i, off_i) in enumerate(opt_pad):
        entries.append(entry_button(f"opt_pad_{i}", on_i, off_i, i, 4, P_PADMAP, 680 + i * 120, 188, 110, 64, c_opts))
    # Live Pad Tester LED readout
    entries.append(entry_image_filmstrip("opt_pad_test", "pad_test.png", 17, P_LPAD, 680, 304, 420, 72, c_opts))
    # SFX Volume dial
    entries.append(entry_knob("opt_vol", "vol_knob.png", 65, P_VOL, 680, 422, 84, 84, c_opts))
    entries.append(entry_button("opts_back", b_back[0],   b_back[1],   0, 5, P_SCREEN, 310, 534, 300, 76, c_opts))
    entries.append(entry_button("opts_play", b_playnw[0], b_playnw[1], 1, 5, P_SCREEN, 670, 534, 300, 76, c_opts))

    # --- SCREEN 4: GAME OVER ---
    entries.append(entry_image_regular("bg_gameover", "bg_gameover.png", 0, 0, W, H, c_over))
    for i, pidx in enumerate((P_SC2, P_SC1, P_SC0)):
        entries.append(entry_image_filmstrip(f"over_sc_{i}", "led_digit_lg.png", 11, pidx, 302 + i * 60, 232, 52, 82, c_over))
    for i, pidx in enumerate((P_BS2, P_BS1, P_BS0)):
        entries.append(entry_image_filmstrip(f"over_bs_{i}", "led_digit_lg.png", 11, pidx, 802 + i * 60, 232, 52, 82, c_over))
    entries.append(entry_image_filmstrip("over_newbest", "new_best.png", 2, P_NEWB, 380, 392, 520, 66, c_over))
    entries.append(entry_button("over_play", b_play2[0], b_play2[1], 1, 5, P_SCREEN, 310, 534, 300, 76, c_over))
    entries.append(entry_button("over_back", b_back[0],  b_back[1],  0, 5, P_SCREEN, 670, 534, 300, 76, c_over))

    # Verify zero overlapping touch targets per screen
    check_touch_overlaps(entries)

    # Replacement strings for discrete choice/bool controls
    replacements = [
        {"key": f"Parameter {P_SCREEN}", "value": ["Menu", "Play", "Scores", "Options", "GameOver"]},
        {"key": f"Parameter {P_DIFF}",   "value": ["Easy", "Normal", "Turbo"]},
        {"key": f"Parameter {P_RTIME}",  "value": ["30s", "45s", "60s"]},
        {"key": f"Parameter {P_PADMAP}", "value": ["Scale", "Chrom", "C1 (36)", "C2 (48)"]},
        {"key": f"Parameter {P_AUDIO}",  "value": ["Full", "SFX Only", "Mute"]},
        {"key": f"Parameter {P_RESET}",  "value": ["Off", "On"]},
        {"key": f"Parameter {P_NEWB}",   "value": ["Off", "On"]},
    ]

    tui = {
        "pageData": {
            "version": 1,
            "componentDefinitions": {
                "version": 2,
                "importFiles": [],
                "localComponentDefinitions": [],
            },
            "replacementStrings": replacements,
            "info": {"version": 1, "type": "CompleteDescription"},
            "tabs": [
                {
                    "version": 1,
                    "tabName": "WHACKZ GAME",
                    "fnKeyIndex": 0,
                    "fnKeySubIndex": 0,
                    "componentDefinition": {
                        "version": 2,
                        "actions": [],
                        "backgroundData": {
                            "version": 1,
                            "focussed":   {"version": 1, "colour": "ff181010", "image": ""},
                            "unfocussed": {"version": 1, "colour": "ff181010", "image": ""},
                        },
                        "ignoreMousePresses": False,
                        "disableCoarseDataWheel": False,
                        "componentsData": entries,
                    },
                    "qlinkBoundsData": [],
                }
            ],
        }
    }

    with open(os.path.join(args.out_dir, "TUI.json"), "w", encoding="utf-8") as f:
        json.dump(tui, f, indent=2)

    # Q-Links.json: all 16 Program Mode keys required by MPC firmware!
    qlinks = {
        "version": 4,
        "info": {"version": 1, "type": "CompleteDescription"},
        "Screen Mode Q-Links": {
            "version": 4,
            "map": [
                {
                    "Tab": 1,
                    "SubTab": 1,
                    "Bank Direction": "Column",
                    "Q-Links": {f"Q-Link {i}": (P_VOL if i == 13 else -1) for i in range(1, 17)},
                }
            ],
        },
        "Program Mode Q-Links": {
            f"Q-Link {i}": (P_VOL if i == 1 else (P_DIFF if i == 2 else (P_RTIME if i == 3 else (P_PADMAP if i == 4 else -1))))
            for i in range(1, 17)
        },
    }
    with open(os.path.join(args.out_dir, "Q-Links.json"), "w", encoding="utf-8") as f:
        json.dump(qlinks, f, indent=2)

    # 3. Render offline previews of all 5 screens
    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        # Menu preview
        render_preview_screen(args.out_dir, entries, {P_SCREEN: 0}, 0).save(
            os.path.join(args.preview, "01_menu.png"))
        # Playfield preview (active action: moles popping, golden mole, one WHACKED POW!, LEDs lit!)
        play_vals = {
            P_SCREEN: 1,
            P_SC2: 10, P_SC1: 2, P_SC0: 5,
            P_TM1: 3, P_TM0: 2,
            P_BS2: 10, P_BS1: 8, P_BS0: 4,
            P_LVL: 4,
            P_HOLE0 + 1:  3,  # Pad 2: full mole up!
            P_HOLE0 + 5:  5,  # Pad 6: WHACKED POW!
            P_HOLE0 + 9:  4,  # Pad 10: GOLDEN MOLE!
            P_HOLE0 + 12: 2,  # Pad 13: half-up peeking!
            P_HOLE0 + 14: 1,  # Pad 15: peeking!
            P_HOLE0 + 7:  7,  # Pad 8: empty miss puff
        }
        render_preview_screen(args.out_dir, entries, play_vals, 1).save(
            os.path.join(args.preview, "02_play.png"))
        # High scores preview
        sc_vals = {
            P_SCREEN: 2,
            P_HI1D2 + 0: 10, P_HI1D2 + 1: 8, P_HI1D2 + 2: 4,
            P_HI1D2 + 3: 10, P_HI1D2 + 4: 6, P_HI1D2 + 5: 2,
            P_HI1D2 + 6: 10, P_HI1D2 + 7: 4, P_HI1D2 + 8: 9,
            P_HI1D2 + 9: 10, P_HI1D2 + 10: 3, P_HI1D2 + 11: 1,
            P_HI1D2 + 12: 10, P_HI1D2 + 13: 1, P_HI1D2 + 14: 8,
        }
        render_preview_screen(args.out_dir, entries, sc_vals, 2).save(
            os.path.join(args.preview, "03_scores.png"))
        # Options preview
        opt_vals = {P_SCREEN: 3, P_DIFF: 1, P_RTIME: 1, P_PADMAP: 0, P_AUDIO: 0, P_LPAD: 6, P_VOL: 0.8}
        render_preview_screen(args.out_dir, entries, opt_vals, 3).save(
            os.path.join(args.preview, "04_options.png"))
        # Game Over preview (New High Score!)
        over_vals = {
            P_SCREEN: 4, P_NEWB: 1,
            P_SC2: 10, P_SC1: 9, P_SC0: 1,
            P_BS2: 10, P_BS1: 9, P_BS0: 1,
        }
        render_preview_screen(args.out_dir, entries, over_vals, 4).save(
            os.path.join(args.preview, "05_gameover.png"))

    print(f"Whackz skin written to {args.out_dir} ({len(entries)} components across 5 screens).")


if __name__ == "__main__":
    main()
