"""Procedurally draw a cute puppy illustration and save to entry.png (1024x1024)."""

import math
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

# Render at 2x for crisp anti-aliased edges, then Lanczos-downsample to 1024x1024.
SCALE = 2
W = 1024 * SCALE
H = 1024 * SCALE
OUT_SIZE = (1024, 1024)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(round(lerp(a, b, t))) for a, b in zip(c1, c2))


def cubic_bezier(p0, p1, p2, p3, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u**3) * p0[0] + 3 * (u**2) * t * p1[0] + 3 * u * (t**2) * p2[0] + (t**3) * p3[0]
        y = (u**3) * p0[1] + 3 * (u**2) * t * p1[1] + 3 * u * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def quad_bezier(p0, p1, p2, steps=32):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u**2) * p0[0] + 2 * u * t * p1[0] + (t**2) * p2[0]
        y = (u**2) * p0[1] + 2 * u * t * p1[1] + (t**2) * p2[1]
        pts.append((x, y))
    return pts


def catmull_rom_closed(points, samples_per_seg=24):
    """Return smooth closed polygon vertices through control points."""
    n = len(points)
    result = []
    for i in range(n):
        p0 = points[(i - 1) % n]
        p1 = points[i]
        p2 = points[(i + 1) % n]
        p3 = points[(i + 2) % n]
        for j in range(samples_per_seg):
            t = j / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                (2 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
            )
            result.append((x, y))
    return result


def composite_masked_color(base, mask, rgb, clip_mask=None):
    """Composite a solid RGB color using an 'L' alpha mask (avoids black-fringe blur)."""
    if clip_mask is not None:
        mask = ImageChops.multiply(mask, clip_mask)
    color_img = Image.new("RGBA", base.size, rgb + (255,))
    color_img.putalpha(mask)
    return Image.alpha_composite(base, color_img)


def draw_soft_blob(base, bbox, rgba, blur_radius, clip_mask=None):
    """Composite a blurred soft ellipse onto base without dark RGBA edge halos."""
    rgb, alpha = rgba[:3], rgba[3]
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).ellipse(bbox, fill=alpha)
    if blur_radius > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(blur_radius))
    return composite_masked_color(base, mask, rgb, clip_mask=clip_mask)


def draw_soft_polygon(base, pts, rgba, blur_radius, clip_mask=None):
    """Composite a blurred polygon onto base without dark RGBA edge halos."""
    rgb, alpha = rgba[:3], rgba[3]
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=alpha)
    if blur_radius > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(blur_radius))
    return composite_masked_color(base, mask, rgb, clip_mask=clip_mask)


def make_radial_gradient_layer(size, center, radius, inner_rgba, outer_rgba):
    """Create an RGBA radial gradient smoothly using concentric ellipses."""
    w, h = size
    layer = Image.new("RGBA", (w, h), outer_rgba)
    draw = ImageDraw.Draw(layer)
    cx, cy = center
    steps = 90
    for i in range(steps, 0, -1):
        t = i / steps
        r = radius * t
        s = t * t * (3 - 2 * t)
        col = lerp_color(inner_rgba, outer_rgba, s)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    return layer


def draw_shaded_shape(base, pts, fill_color, edge_shadow=None, highlight=None,
                      outline_color=None, outline_width=0):
    """Draw a smooth filled shape with optional inner rim shading and highlight."""
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)

    out = composite_masked_color(base, mask, fill_color[:3])

    if edge_shadow is not None:
        shadow_color, offset, blur = edge_shadow
        inv_mask = Image.new("L", base.size, 255)
        shifted_pts = [(x + offset[0], y + offset[1]) for (x, y) in pts]
        ImageDraw.Draw(inv_mask).polygon(shifted_pts, fill=0)
        blurred_inv = inv_mask.filter(ImageFilter.GaussianBlur(blur))
        if shadow_color[3] < 255:
            blurred_inv = blurred_inv.point(lambda p: (p * shadow_color[3]) // 255)
        out = composite_masked_color(out, blurred_inv, shadow_color[:3], clip_mask=mask)

    if highlight is not None:
        hl_bbox, hl_color, hl_blur = highlight
        out = draw_soft_blob(out, hl_bbox, hl_color, hl_blur, clip_mask=mask)

    if outline_color is not None and outline_width > 0:
        od = ImageDraw.Draw(out)
        od.line(pts + [pts[0]], fill=outline_color, width=outline_width, joint="curve")
    return out


def draw_heart(draw, cx, cy, size, fill, angle_deg=0.0):
    """Draw a smooth rotated heart centered around (cx, cy)."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    pts = []
    for i in range(80):
        t = (i / 80.0) * 2 * math.pi
        hx = 16 * (math.sin(t) ** 3)
        hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        px = hx * (size / 18.0)
        py = hy * (size / 18.0)
        pts.append((cx + px * ca - py * sa, cy + px * sa + py * ca))
    draw.polygon(pts, fill=fill)


def draw_sparkle(draw, cx, cy, size, fill):
    """Draw a gentle 4-point pastel sparkle star."""
    pts = []
    for i in range(8):
        ang = i * math.pi / 4.0
        r = size if i % 2 == 0 else size * 0.28
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)


def draw_paw_print(draw, cx, cy, size, fill, angle_deg=0.0):
    """Draw a cute subtle paw print centered around (cx, cy)."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(px, py):
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)

    pad_pts = []
    for i in range(40):
        t = (i / 40.0) * 2 * math.pi
        px = math.cos(t) * size * 0.56
        py = math.sin(t) * size * 0.44 + size * 0.18
        if math.sin(t) < 0:
            py -= (math.cos(t) ** 2) * size * 0.08
        pad_pts.append(rot(px, py))
    draw.polygon(pad_pts, fill=fill)

    toes = [
        (-0.52, -0.22, 0.17, 0.23, -0.35),
        (-0.19, -0.44, 0.17, 0.24, -0.12),
        (0.19, -0.44, 0.17, 0.24, 0.12),
        (0.52, -0.22, 0.17, 0.23, 0.35),
    ]
    for tx, ty, rx_s, ry_s, tilt in toes:
        ct, st = math.cos(tilt), math.sin(tilt)
        tpts = []
        for i in range(24):
            a = (i / 24.0) * 2 * math.pi
            lx = math.cos(a) * size * rx_s
            ly = math.sin(a) * size * ry_s
            px = tx * size + lx * ct - ly * st
            py = ty * size + lx * st + ly * ct
            tpts.append(rot(px, py))
        draw.polygon(tpts, fill=fill)


def draw_background(img):
    """Warm pastel cream background with clean glowing bokeh, hearts, and paw prints."""
    bg = make_radial_gradient_layer(
        (W, H),
        (W * 0.5, H * 0.47),
        W * 0.74,
        (255, 250, 241, 255),
        (248, 222, 198, 255),
    )

    # Pure-mask soft glowing bokeh circles (zero black fringe!)
    bokeh_specs = [
        (270, 300, 145, (255, 253, 248, 125), 42),
        (1750, 310, 175, (255, 248, 232, 120), 48),
        (1810, 1080, 130, (255, 253, 248, 100), 38),
        (220, 1140, 160, (255, 242, 234, 115), 46),
        (360, 1740, 145, (255, 252, 245, 110), 42),
        (1690, 1720, 170, (255, 246, 228, 115), 46),
        (1024, 210, 125, (255, 253, 248, 100), 38),
        (1530, 610, 88, (255, 234, 226, 95), 30),
        (495, 620, 88, (255, 253, 248, 95), 30),
    ]
    for x, y, r, col, blur in bokeh_specs:
        bg = draw_soft_blob(bg, [x - r, y - r, x + r, y + r], col, blur)

    # Subtle pastel decorative paw prints, hearts, and sparkles in clean negative space
    deco_items = [
        ("paw", 250, 560, 56, -18, (222, 166, 132), 62),
        ("paw", 1790, 590, 54, 20, (222, 166, 132), 62),
        ("paw", 235, 1450, 60, 15, (222, 166, 132), 58),
        ("paw", 1810, 1420, 58, -20, (222, 166, 132), 58),
        ("paw", 605, 1850, 44, -12, (222, 166, 132), 50),
        ("paw", 1445, 1850, 44, 14, (222, 166, 132), 50),
        ("heart", 460, 255, 34, -14, (242, 142, 154), 84),
        ("heart", 1590, 265, 36, 15, (242, 142, 154), 84),
        ("heart", 180, 910, 30, -10, (242, 142, 154), 74),
        ("heart", 1865, 890, 32, 12, (242, 142, 154), 74),
        ("heart", 1450, 415, 24, 10, (244, 158, 142), 76),
        ("heart", 595, 410, 24, -10, (244, 158, 142), 76),
        ("sparkle", 720, 250, 22, 0, (255, 255, 255), 140),
        ("sparkle", 1340, 255, 22, 0, (255, 255, 255), 140),
        ("sparkle", 340, 770, 18, 0, (255, 255, 255), 125),
        ("sparkle", 1715, 780, 18, 0, (255, 255, 255), 125),
    ]
    for kind, x, y, sz, ang, rgb, alpha in deco_items:
        mask = Image.new("L", bg.size, 0)
        md = ImageDraw.Draw(mask)
        if kind == "paw":
            draw_paw_print(md, x, y, sz, alpha, ang)
        elif kind == "heart":
            draw_heart(md, x, y, sz, alpha, ang)
        else:
            draw_sparkle(md, x, y, sz, alpha)
        mask = mask.filter(ImageFilter.GaussianBlur(1.4))
        bg = composite_masked_color(bg, mask, rgb)

    return Image.alpha_composite(img, bg)


def draw_tail(canvas):
    """Draw a fluffy curled wagging puppy tail on the right side."""
    tail_ctrl = [
        (1250, 1500),
        (1405, 1465),
        (1550, 1345),
        (1615, 1175),
        (1560, 1085),
        (1465, 1125),
        (1395, 1270),
        (1260, 1385),
    ]
    tail_pts = catmull_rom_closed(tail_ctrl, samples_per_seg=22)
    canvas = draw_shaded_shape(
        canvas,
        tail_pts,
        fill_color=(238, 176, 108, 255),
        edge_shadow=((194, 122, 60, 175), (-14, -12), 26),
        highlight=([1415, 1085, 1620, 1305], (255, 232, 195, 110), 28),
        outline_color=(134, 78, 38, 235),
        outline_width=7,
    )
    tmask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(tmask).polygon(tail_pts, fill=255)
    canvas = draw_soft_blob(
        canvas, [1450, 1080, 1605, 1225], (255, 242, 218, 200), 20, clip_mask=tmask
    )
    d = ImageDraw.Draw(canvas)
    d.line(tail_pts + [tail_pts[0]], fill=(134, 78, 38, 235), width=7, joint="curve")
    return canvas


def draw_body_and_paws(canvas):
    """Draw the plump sitting body, cream belly bib, haunches, and tiny paws."""
    # Ground shadow under paws and body (clean pure-mask blur)
    canvas = draw_soft_blob(canvas, [620, 1625, 1430, 1785], (168, 118, 92, 65), 34)
    canvas = draw_soft_blob(canvas, [735, 1655, 1315, 1755], (142, 96, 74, 65), 18)

    # Back sitting haunches (left and right rounded thighs)
    for sign in (-1, 1):
        cx = 1024 + sign * 224
        haunch_ctrl = [
            (cx - sign * 80, 1365),
            (cx + sign * 78, 1345),
            (cx + sign * 118, 1500),
            (cx + sign * 75, 1640),
            (cx - sign * 65, 1650),
            (cx - sign * 105, 1515),
        ]
        if sign == -1:
            haunch_ctrl = list(reversed(haunch_ctrl))
        hpts = catmull_rom_closed(haunch_ctrl, 18)
        canvas = draw_shaded_shape(
            canvas,
            hpts,
            fill_color=(234, 170, 102, 255),
            edge_shadow=((186, 116, 56, 165), (-sign * 18, -14), 26),
            highlight=([cx - 65, 1365, cx + 65, 1515], (255, 224, 182, 95), 22),
            outline_color=(134, 78, 38, 235),
            outline_width=7,
        )

    # Tiny peeking back paws on outer sides
    for sign in (-1, 1):
        px = 1024 + sign * 260
        py = 1632
        bp_ctrl = [
            (px - 68, py - 24),
            (px, py - 42),
            (px + 68, py - 22),
            (px + 74, py + 24),
            (px, py + 44),
            (px - 74, py + 24),
        ]
        bpts = catmull_rom_closed(bp_ctrl, 16)
        canvas = draw_shaded_shape(
            canvas,
            bpts,
            fill_color=(255, 242, 222, 255),
            edge_shadow=((220, 174, 128, 135), (0, -10), 14),
            outline_color=(134, 78, 38, 235),
            outline_width=7,
        )
        d = ImageDraw.Draw(canvas)
        for dx in (-22, 22):
            d.line(
                [(px + dx, py + 6), (px + dx * 1.15, py + 36)],
                fill=(148, 92, 52, 210),
                width=5,
            )

    # Main plump torso
    torso_ctrl = [
        (835, 1185),
        (1213, 1185),
        (1295, 1370),
        (1272, 1585),
        (1148, 1685),
        (900, 1685),
        (776, 1585),
        (753, 1370),
    ]
    torso_pts = catmull_rom_closed(torso_ctrl, 20)
    canvas = draw_shaded_shape(
        canvas,
        torso_pts,
        fill_color=(246, 190, 122, 255),
        edge_shadow=((196, 126, 64, 155), (0, -24), 34),
        highlight=([850, 1245, 1198, 1545], (255, 238, 208, 100), 34),
        outline_color=(134, 78, 38, 240),
        outline_width=8,
    )

    # Cream chest / belly bib clipped inside torso
    tmask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(tmask).polygon(torso_pts, fill=255)
    bib_ctrl = [
        (892, 1210),
        (1024, 1195),
        (1156, 1210),
        (1190, 1405),
        (1128, 1585),
        (1024, 1645),
        (920, 1585),
        (858, 1405),
    ]
    bib_pts = catmull_rom_closed(bib_ctrl, 18)
    canvas = draw_soft_polygon(canvas, bib_pts, (255, 246, 232, 250), 10, clip_mask=tmask)

    # Front legs emerging naturally from chest shoulders (open upper contour!)
    for sign in (-1, 1):
        lx = 1024 + sign * 116
        # Fill shape for shading & cream paw sock
        leg_ctrl = [
            (lx - sign * 58, 1345),
            (lx + sign * 62, 1320),
            (lx + sign * 74, 1525),
            (lx + sign * 78, 1645),
            (lx + sign * 42, 1696),
            (lx - sign * 42, 1696),
            (lx - sign * 74, 1645),
            (lx - sign * 66, 1525),
        ]
        if sign == -1:
            leg_ctrl = list(reversed(leg_ctrl))
        leg_pts = catmull_rom_closed(leg_ctrl, 16)
        lmask = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(lmask).polygon(leg_pts, fill=255)

        # Paint leg body color seamlessly
        canvas = composite_masked_color(canvas, lmask, (248, 196, 132))
        canvas = draw_soft_blob(
            canvas,
            [lx - 65, 1380, lx + 65, 1560],
            (255, 234, 200, 105),
            20,
            clip_mask=lmask,
        )
        # Cream sock/paw tip at bottom of leg
        canvas = draw_soft_blob(
            canvas,
            [lx - 86, 1585, lx + 86, 1715],
            (255, 245, 228, 255),
            8,
            clip_mask=lmask,
        )

        # Draw open U-shaped leg outline (no horizontal bar cutting across the chest!)
        d = ImageDraw.Draw(canvas)
        if sign == -1:
            outline_pts = catmull_rom_closed(leg_ctrl, 16)
            # Extract from outer shoulder down around paw up to inner elbow
            outer_u = (
                quad_bezier((lx - 64, 1350), (lx - 76, 1520), (lx - 74, 1648), 24)
                + quad_bezier((lx - 74, 1648), (lx - 45, 1702), (lx, 1700), 16)
                + quad_bezier((lx, 1700), (lx + 52, 1702), (lx + 72, 1648), 16)
                + quad_bezier((lx + 72, 1648), (lx + 74, 1535), (lx + 56, 1410), 22)
            )
        else:
            outer_u = (
                quad_bezier((lx + 64, 1350), (lx + 76, 1520), (lx + 74, 1648), 24)
                + quad_bezier((lx + 74, 1648), (lx + 45, 1702), (lx, 1700), 16)
                + quad_bezier((lx, 1700), (lx - 52, 1702), (lx - 72, 1648), 16)
                + quad_bezier((lx - 72, 1648), (lx - 74, 1535), (lx - 56, 1410), 22)
            )
        d.line(outer_u, fill=(134, 78, 38, 235), width=7, joint="curve")
        for dx in (-26, 26):
            d.line(
                [(lx + dx, 1648), (lx + dx * 1.1, 1692)],
                fill=(148, 92, 52, 220),
                width=6,
            )

    return canvas


def draw_collar(canvas):
    """Draw a pastel teal-mint collar with soft stitching and a golden heart tag."""
    canvas = draw_soft_blob(canvas, [815, 1190, 1235, 1315], (148, 86, 48, 75), 14)

    top_curve = quad_bezier((818, 1172), (1024, 1266), (1230, 1172), steps=36)
    bot_curve = list(reversed(quad_bezier((808, 1232), (1024, 1332), (1240, 1232), steps=36)))
    collar_pts = top_curve + bot_curve

    canvas = draw_shaded_shape(
        canvas,
        collar_pts,
        fill_color=(96, 202, 196, 255),
        edge_shadow=((52, 144, 142, 165), (0, -10), 14),
        highlight=([890, 1215, 1158, 1288], (182, 248, 244, 130), 14),
        outline_color=(52, 114, 114, 235),
        outline_width=7,
    )

    d = ImageDraw.Draw(canvas)
    mid_curve = quad_bezier((832, 1202), (1024, 1298), (1216, 1202), steps=36)
    for i in range(0, len(mid_curve) - 1, 3):
        d.line([mid_curve[i], mid_curve[i + 1]], fill=(228, 253, 250, 195), width=4)

    # Gold jump ring
    d.ellipse([1004, 1272, 1044, 1316], outline=(212, 150, 38, 255), width=9)
    d.ellipse([1006, 1274, 1042, 1314], outline=(255, 224, 120, 230), width=3)

    # Soft shadow under golden heart tag (pure mask)
    smask = Image.new("L", canvas.size, 0)
    draw_heart(ImageDraw.Draw(smask), 1024, 1360, 56, 100)
    smask = smask.filter(ImageFilter.GaussianBlur(10))
    canvas = composite_masked_color(canvas, smask, (130, 78, 42))

    tag_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(tag_layer)
    draw_heart(td, 1024, 1350, 56, (186, 128, 32, 255))
    draw_heart(td, 1024, 1350, 50, (252, 208, 86, 255))
    td.ellipse([990, 1318, 1018, 1342], fill=(255, 248, 204, 230))
    td.ellipse([986, 1342, 998, 1354], fill=(255, 248, 204, 185))
    canvas = Image.alpha_composite(canvas, tag_layer)

    return canvas


def draw_ears(canvas):
    """Draw soft, plump, slightly floppy golden-caramel ears on both sides."""
    for sign in (-1, 1):
        ear_ctrl = [
            (1024 + sign * 222, 518),
            (1024 + sign * 405, 510),
            (1024 + sign * 510, 705),
            (1024 + sign * 525, 945),
            (1024 + sign * 450, 1075),
            (1024 + sign * 334, 1042),
            (1024 + sign * 290, 865),
            (1024 + sign * 255, 675),
        ]
        if sign == -1:
            ear_ctrl = list(reversed(ear_ctrl))
        ear_pts = catmull_rom_closed(ear_ctrl, 20)
        canvas = draw_shaded_shape(
            canvas,
            ear_pts,
            fill_color=(216, 146, 78, 255),
            edge_shadow=((164, 96, 42, 180), (-sign * 18, -16), 28),
            highlight=(
                [
                    1024 + sign * 325 - 95,
                    560,
                    1024 + sign * 325 + 95,
                    815,
                ],
                (246, 192, 130, 115),
                24,
            ),
            outline_color=(134, 78, 38, 240),
            outline_width=8,
        )

        emask = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(emask).polygon(ear_pts, fill=255)
        inner_ctrl = [
            (1024 + sign * 314, 670),
            (1024 + sign * 405, 730),
            (1024 + sign * 442, 920),
            (1024 + sign * 388, 995),
            (1024 + sign * 334, 915),
        ]
        if sign == -1:
            inner_ctrl = list(reversed(inner_ctrl))
        inner_pts = catmull_rom_closed(inner_ctrl, 16)
        canvas = draw_soft_polygon(canvas, inner_pts, (244, 184, 152, 155), 10, clip_mask=emask)

    return canvas


def draw_head_and_face(canvas):
    """Draw the big cute head, fur tufts, eyebrows, glossy eyes, blush, nose, and smile."""
    # Soft shadow under head onto chest/collar
    canvas = draw_soft_blob(canvas, [715, 1085, 1333, 1265], (148, 86, 48, 70), 22)

    head_ctrl = [
        (1024, 434),   # crown top
        (1058, 418),   # cute crown tuft peak
        (1098, 444),
        (1256, 480),   # right forehead
        (1358, 610),
        (1386, 755),   # right cheek upper
        (1408, 842),   # fluffy cheek outer
        (1378, 922),
        (1342, 1032),  # right jaw
        (1214, 1150),
        (1024, 1184),  # chin
        (834, 1150),
        (706, 1032),   # left jaw
        (670, 922),
        (640, 842),    # left fluffy cheek outer
        (662, 755),
        (690, 610),
        (792, 480),    # left forehead
        (952, 444),
        (988, 408),    # crown tuft main peak
    ]
    head_pts = catmull_rom_closed(head_ctrl, 16)

    canvas = draw_shaded_shape(
        canvas,
        head_pts,
        fill_color=(248, 198, 132, 255),
        edge_shadow=((204, 138, 72, 145), (0, -24), 38),
        highlight=([820, 470, 1228, 785], (255, 240, 212, 130), 36),
        outline_color=(134, 78, 38, 240),
        outline_width=8,
    )

    # Pure-mask cream muzzle & nose bridge (zero gray halos!)
    hmask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(hmask).polygon(head_pts, fill=255)
    canvas = draw_soft_blob(canvas, [752, 818, 1296, 1185], (255, 245, 226, 245), 24, clip_mask=hmask)
    canvas = draw_soft_blob(canvas, [962, 748, 1086, 955], (255, 245, 226, 200), 22, clip_mask=hmask)

    # Re-stroke head outline cleanly over blurred muzzle edge
    d = ImageDraw.Draw(canvas)
    d.line(head_pts + [head_pts[0]], fill=(134, 78, 38, 240), width=8, joint="curve")

    # Plump bright cream cheek-muzzle puffs
    canvas = draw_soft_blob(canvas, [865, 910, 1025, 1052], (255, 251, 240, 195), 14)
    canvas = draw_soft_blob(canvas, [1023, 910, 1183, 1052], (255, 251, 240, 195), 14)

    # Gentle warm rosy blush cheeks (pure mask -> clean coral-pink glow)
    canvas = draw_soft_blob(canvas, [712, 884, 856, 976], (255, 142, 158, 145), 24)
    canvas = draw_soft_blob(canvas, [1192, 884, 1336, 976], (255, 142, 158, 145), 24)

    # Cute little cream "maro" eyebrow beans (pure mask -> no dark halo!)
    for sign in (-1, 1):
        ex = 1024 + sign * 168
        ey = 674
        pts = []
        tilt = sign * 0.20
        ct, st = math.cos(tilt), math.sin(tilt)
        for i in range(32):
            a = (i / 32.0) * 2 * math.pi
            lx = math.cos(a) * 35
            ly = math.sin(a) * 19
            pts.append((ex + lx * ct - ly * st, ey + lx * st + ly * ct))
        canvas = draw_soft_polygon(canvas, pts, (255, 244, 222, 235), 4)

    # Big round glossy puppy eyes
    for sign in (-1, 1):
        cx = 1024 + sign * 176
        cy = 814
        rx = 88
        ry = 94

        # Subtle warm shadow around eye
        canvas = draw_soft_blob(
            canvas,
            [cx - rx - 10, cy - ry - 8, cx + rx + 10, cy + ry + 12],
            (182, 116, 62, 55),
            12,
        )

        eye_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ed = ImageDraw.Draw(eye_layer)

        # Outer dark rim
        ed.ellipse([cx - rx - 4, cy - ry - 2, cx + rx + 4, cy + ry + 4], fill=(64, 34, 22, 255))
        # Deep espresso-chocolate iris base
        ed.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(42, 22, 16, 255))

        for step in range(20, 0, -1):
            t = step / 20.0
            col = lerp_color((24, 12, 10, 255), (96, 48, 25, 255), t)
            irx = rx * 0.88 * t
            iry = ry * 0.88 * t
            ed.ellipse([cx - irx, cy - iry + 8, cx + irx, cy + iry + 8], fill=col)

        # Warm golden-amber crescent glow in lower iris (pure mask!)
        emask = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(emask).ellipse([cx - rx + 6, cy - ry + 6, cx + rx - 6, cy + ry - 6], fill=255)
        eye_layer = draw_soft_blob(
            eye_layer,
            [cx - 58, cy + 16, cx + 58, cy + 82],
            (196, 116, 56, 165),
            10,
            clip_mask=emask,
        )

        ed = ImageDraw.Draw(eye_layer)
        # Crisp dark pupil center
        ed.ellipse([cx - 48, cy - 48, cx + 48, cy + 46], fill=(22, 12, 11, 255))

        # Glossy white catchlights (upper-left light source)
        ed.ellipse([cx - 46, cy - 56, cx - 2, cy - 12], fill=(255, 255, 255, 252))
        ed.ellipse([cx + 22, cy + 20, cx + 44, cy + 42], fill=(255, 255, 255, 238))
        ed.ellipse([cx - 6, cy - 60, cx + 6, cy - 48], fill=(255, 255, 255, 220))

        # Gentle curved upper lash arc (soft & sweet, no sharp wing)
        lash_pts = quad_bezier(
            (cx - sign * (rx + 8), cy - 6),
            (cx, cy - ry - 20),
            (cx + sign * (rx + 10), cy - 10),
            steps=28,
        )
        ed.line(lash_pts, fill=(58, 28, 18, 240), width=9, joint="curve")

        canvas = Image.alpha_composite(canvas, eye_layer)

    # Small cute rosy-pink rounded nose
    nose_ctrl = [
        (1024, 918),
        (1062, 924),
        (1064, 952),
        (1024, 984),
        (984, 952),
        (986, 924),
    ]
    nose_pts = catmull_rom_closed(nose_ctrl, 16)
    canvas = draw_shaded_shape(
        canvas,
        nose_pts,
        fill_color=(218, 104, 128, 255),
        edge_shadow=((164, 62, 86, 165), (0, -8), 10),
        outline_color=(128, 52, 68, 235),
        outline_width=5,
    )
    d = ImageDraw.Draw(canvas)
    d.ellipse([996, 926, 1034, 944], fill=(255, 214, 224, 230))
    d.ellipse([998, 950, 1011, 961], fill=(134, 48, 66, 215))
    d.ellipse([1037, 950, 1050, 961], fill=(134, 48, 66, 215))

    # Cute little pink tongue peeking out beneath the ":3" smile
    tongue_ctrl = [
        (994, 1020),
        (1054, 1020),
        (1056, 1070),
        (1024, 1088),
        (992, 1070),
    ]
    tongue_pts = catmull_rom_closed(tongue_ctrl, 14)
    canvas = draw_shaded_shape(
        canvas,
        tongue_pts,
        fill_color=(252, 142, 162, 255),
        edge_shadow=((216, 94, 118, 155), (0, -6), 10),
        outline_color=(148, 66, 78, 235),
        outline_width=6,
    )
    d = ImageDraw.Draw(canvas)
    d.line([(1024, 1026), (1024, 1060)], fill=(214, 92, 114, 195), width=4)
    d.ellipse([1006, 1038, 1020, 1050], fill=(255, 206, 218, 180))

    # Adorable ":3" puppy smile lines
    d.line([(1024, 982), (1024, 1006)], fill=(124, 68, 40, 245), width=7)
    left_smile = cubic_bezier((1024, 1006), (1012, 1040), (966, 1044), (942, 1014), steps=28)
    right_smile = cubic_bezier((1024, 1006), (1036, 1040), (1082, 1044), (1106, 1014), steps=28)
    d.line(left_smile, fill=(124, 68, 40, 245), width=7, joint="curve")
    d.line(right_smile, fill=(124, 68, 40, 245), width=7, joint="curve")

    # Delicate whisker dots & soft curved whiskers
    for sign in (-1, 1):
        dots = [
            (1024 + sign * 84, 976),
            (1024 + sign * 106, 994),
            (1024 + sign * 78, 998),
        ]
        for dx, dy in dots:
            d.ellipse([dx - 4, dy - 4, dx + 4, dy + 4], fill=(178, 122, 84, 175))

        w1 = quad_bezier(
            (1024 + sign * 116, 970),
            (1024 + sign * 198, 956),
            (1024 + sign * 268, 968),
            steps=20,
        )
        w2 = quad_bezier(
            (1024 + sign * 114, 996),
            (1024 + sign * 198, 1000),
            (1024 + sign * 262, 1024),
            steps=20,
        )
        d.line(w1, fill=(154, 102, 68, 170), width=4, joint="curve")
        d.line(w2, fill=(154, 102, 68, 170), width=4, joint="curve")

    return canvas


def main():
    img = Image.new("RGBA", (W, H), (255, 248, 238, 255))
    img = draw_background(img)
    img = draw_tail(img)
    img = draw_body_and_paws(img)
    img = draw_ears(img)
    img = draw_collar(img)
    img = draw_head_and_face(img)

    final = img.convert("RGB").resize(OUT_SIZE, Image.Resampling.LANCZOS)
    out_path = Path(__file__).resolve().parent / "entry.png"
    final.save(out_path, format="PNG", optimize=True)
    size_bytes = out_path.stat().st_size
    print(f"Saved {out_path} ({final.size[0]}x{final.size[1]}, {size_bytes} bytes)")


if __name__ == "__main__":
    main()
