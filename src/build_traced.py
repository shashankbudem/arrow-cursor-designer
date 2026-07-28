#!/usr/bin/env python3
"""Production build from the user's traced 30-point outline.
Supersample + LANCZOS rasters, facet via mask-clip, multi-res .cur packing."""
import math, io, struct
from PIL import Image, ImageDraw, ImageChops

REF = 256.0

PTS = [[26.8,82.8],[62.6,68.4],[94.6,57.2],[123.3,48],[153.8,38],[184.6,29.2],
       [209.4,21.6],[222,23.2],[230.8,32.2],[237.6,41.9],[232.2,57.8],[227.7,75],
       [220.2,95.8],[210.9,124],[202.2,150.5],[191,180.3],[183.2,207],[176.8,225.2],
       [163.5,236.1],[144.6,234.5],[130.3,209.8],[120.8,178.1],[113.8,157],
       [111.2,147.6],[95.8,142.1],[72,135.5],[53.3,129.7],[33.9,121.6],
       [20,108.1],[20.5,93.6]]

CRIMSON = (221, 57, 49)
CRIM_FACET = (240, 104, 96)
MAROON = (128, 0, 0)
MAR_FACET = (170, 55, 50)

# ---------- topology ----------
def cross(o, a, b):
    return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])

def find_notch(pts):
    """The tail notch: the *strongest* reflex vertex.
    Picking the max (not the first) ignores the tiny false reflexes that
    hand-clicked points along a straight edge inevitably produce."""
    n = len(pts)
    area = sum(pts[i][0]*pts[(i+1) % n][1] - pts[(i+1) % n][0]*pts[i][1] for i in range(n))
    ccw = area > 0
    best, best_turn = None, 0.0
    for i in range(n):
        p0, p1, p2 = pts[(i-1) % n], pts[i], pts[(i+1) % n]
        c = cross(p0, p1, p2)
        if (c > 0) == ccw:
            continue                      # convex vertex
        v1 = (p1[0]-p0[0], p1[1]-p0[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
        l1 = math.hypot(*v1); l2 = math.hypot(*v2)
        if l1 < 1e-9 or l2 < 1e-9:
            continue
        cosang = max(-1.0, min(1.0, (v1[0]*v2[0]+v1[1]*v2[1])/(l1*l2)))
        turn = math.degrees(math.acos(cosang))   # deviation from straight
        if turn > best_turn:
            best, best_turn = i, turn
    return best

def find_nose(pts):
    """Apex of the arrow: extreme point along the up-right axis."""
    return max(range(len(pts)), key=lambda i: pts[i][0] - pts[i][1])

# ---------- simplification ----------
def simplify(pts, angle_deg=9.0):
    """Drop vertices that barely deviate from a straight line (cleans hand-click wobble)."""
    pts = [tuple(p) for p in pts]
    changed = True
    while changed and len(pts) > 4:
        changed = False
        n = len(pts)
        for i in range(n):
            p0, p1, p2 = pts[(i-1) % n], pts[i], pts[(i+1) % n]
            v1 = (p1[0]-p0[0], p1[1]-p0[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
            l1 = math.hypot(*v1); l2 = math.hypot(*v2)
            if l1 < 1e-9 or l2 < 1e-9:
                continue
            cosang = max(-1.0, min(1.0, (v1[0]*v2[0]+v1[1]*v2[1])/(l1*l2)))
            if math.degrees(math.acos(cosang)) < angle_deg:
                pts = pts[:i] + pts[i+1:]
                changed = True
                break
    return [list(p) for p in pts]

# ---------- geometry helpers ----------
def fillet_points(pts, r, steps=12):
    """Flattened outline with quadratic-bezier rounded corners."""
    if r <= 0:
        return [tuple(p) for p in pts]
    n = len(pts); out = []
    for i in range(n):
        p0, p1, p2 = pts[(i-1) % n], pts[i], pts[(i+1) % n]
        v1 = (p0[0]-p1[0], p0[1]-p1[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
        l1 = math.hypot(*v1) or 1; l2 = math.hypot(*v2) or 1
        rr = min(r, l1/2, l2/2)
        pin  = (p1[0]+v1[0]/l1*rr, p1[1]+v1[1]/l1*rr)
        pout = (p1[0]+v2[0]/l2*rr, p1[1]+v2[1]/l2*rr)
        for s in range(steps+1):
            t = s/steps; mt = 1-t
            out.append((mt*mt*pin[0] + 2*mt*t*p1[0] + t*t*pout[0],
                        mt*mt*pin[1] + 2*mt*t*p1[1] + t*t*pout[1]))
    return out

def wing_polygon(pts):
    """Lower/right wing: nose -> ... -> notch, closed by the fold line."""
    nose = find_nose(pts); notch = find_notch(pts)
    n = len(pts); out = []; i = nose
    while True:
        out.append(pts[i])
        if i == notch:
            break
        i = (i+1) % n
    return out

# ---------- rendering ----------
def render(size, pts=None, main=CRIMSON, facet=None, smooth=0.0, ss=8):
    pts = pts or PTS
    cv = size*ss; k = cv/REF
    def mask_of(poly):
        m = Image.new("L", (cv, cv), 0)
        ImageDraw.Draw(m).polygon([(x*k, y*k) for x, y in fillet_points(poly, smooth)], fill=255)
        return m
    M = mask_of(pts)
    img = Image.new("RGBA", (cv, cv), (0, 0, 0, 0))
    img.paste(Image.new("RGBA", (cv, cv), main+(255,)), (0, 0), M)
    if facet:
        F = ImageChops.darker(M, mask_of(wing_polygon(pts)))   # clip wing to silhouette
        img.paste(Image.new("RGBA", (cv, cv), facet+(255,)), (0, 0), F)
    return img.resize((size, size), Image.LANCZOS)

# ---------- svg ----------
def svg_d(pts, r):
    f = lambda v: f"{v:.2f}"
    n = len(pts)
    if r <= 0:
        return "M" + " L".join(f"{f(p[0])},{f(p[1])}" for p in pts) + " Z"
    s = ""
    for i in range(n):
        p0, p1, p2 = pts[(i-1) % n], pts[i], pts[(i+1) % n]
        v1 = (p0[0]-p1[0], p0[1]-p1[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
        l1 = math.hypot(*v1) or 1; l2 = math.hypot(*v2) or 1
        rr = min(r, l1/2, l2/2)
        pin  = (p1[0]+v1[0]/l1*rr, p1[1]+v1[1]/l1*rr)
        pout = (p1[0]+v2[0]/l2*rr, p1[1]+v2[1]/l2*rr)
        s += (f"M{f(pin[0])},{f(pin[1])} " if i == 0 else f"L{f(pin[0])},{f(pin[1])} ")
        s += f"Q{f(p1[0])},{f(p1[1])} {f(pout[0])},{f(pout[1])} "
    return s + "Z"

def build_svg(pts=None, main=CRIMSON, facet=None, smooth=0.0):
    pts = pts or PTS
    hexc = lambda c: "#%02X%02X%02X" % c
    d = svg_d(pts, smooth)
    body = f'  <path d="{d}" fill="{hexc(main)}"/>\n'
    if facet:
        wd = svg_d(wing_polygon(pts), smooth)
        body = (f'  <clipPath id="c"><path d="{d}"/></clipPath>\n' + body +
                f'  <path d="{wd}" fill="{hexc(facet)}" clip-path="url(#c)"/>\n')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" '
            'width="256" height="256" shape-rendering="geometricPrecision">\n'
            '  <title>Traced arrow cursor</title>\n' + body + '</svg>\n')

# ---------- .cur ----------
def build_cur(path, sizes, hotspot, pts=None, main=CRIMSON, facet=None, smooth=0.0):
    entries = []
    for sz in sizes:
        img = render(sz, pts, main, facet, smooth)
        buf = io.BytesIO(); img.save(buf, format="PNG")
        entries.append((sz, round(hotspot[0]*sz/REF), round(hotspot[1]*sz/REF), buf.getvalue()))
    hdr = struct.pack("<HHH", 0, 2, len(entries))
    off = 6 + 16*len(entries); dirb = b""; datab = b""
    for sz, hx, hy, png in entries:
        bw = 0 if sz >= 256 else sz
        dirb += struct.pack("<BBBBHHII", bw, bw, 0, 0, hx, hy, len(png), off)
        datab += png; off += len(png)
    open(path, "wb").write(hdr + dirb + datab)

def verify(path):
    data = open(path, "rb").read()
    res, t, n = struct.unpack("<HHH", data[0:6]); assert res == 0 and t == 2, "not a cursor"
    rows = []; off = 6
    for _ in range(n):
        w, h, _a, _b, hx, hy, size, offset = struct.unpack("<BBBBHHII", data[off:off+16])
        png = data[offset:offset+size]
        Image.open(io.BytesIO(png)).load()
        ok = png[:8].hex() == "89504e470d0a1a0a"
        rows.append(f"{w or 256}x{h or 256} hs=({hx},{hy}) png={ok}")
        off += 16
    return rows

def checker(img, light=(237,231,229), dark=(220,211,208)):
    W, H = img.size; c = max(8, W//22)
    bg = Image.new("RGBA", (W, H)); p = bg.load()
    for y in range(H):
        for x in range(W):
            p[x, y] = (light if ((x//c + y//c) % 2 == 0) else dark) + (255,)
    bg.alpha_composite(img.convert("RGBA"))
    return bg.convert("RGB")

def mark_hotspot(img, hs):
    """Draw a hotspot crosshair onto a preview image."""
    im = img.convert("RGB").copy(); d = ImageDraw.Draw(im)
    k = im.size[0]/REF; x, y = hs[0]*k, hs[1]*k; r = max(6, im.size[0]//34)
    for col, w in (((255,255,255), 4), ((20,20,20), 2)):
        d.ellipse([x-r, y-r, x+r, y+r], outline=col, width=w)
        d.line([x-r*1.7, y, x+r*1.7, y], fill=col, width=w-1 or 1)
        d.line([x, y-r*1.7, x, y+r*1.7], fill=col, width=w-1 or 1)
    return im

if __name__ == "__main__":
    print("notch idx:", find_notch(PTS), PTS[find_notch(PTS)])
    print("nose  idx:", find_nose(PTS), PTS[find_nose(PTS)])
    print("simplified:", len(PTS), "->", len(simplify(PTS)), "points")
