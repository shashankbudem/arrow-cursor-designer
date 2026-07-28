#!/usr/bin/env python3
"""Rebuild the traced outline as true corners + constant-radius arc fillets,
so every corner gets an identical curve regardless of how it was clicked."""
import math
from build_traced import PTS, simplify

def _inter(p1, p2, p3, p4):
    """Intersection of line (p1,p2) with line (p3,p4)."""
    x1,y1 = p1; x2,y2 = p2; x3,y3 = p3; x4,y4 = p4
    d = (x1-x2)*(y3-y4) - (y1-y2)*(x3-x4)
    if abs(d) < 1e-9:
        return None
    px = ((x1*y2-y1*x2)*(x3-x4) - (x1-x2)*(x3*y4-y3*x4)) / d
    py = ((x1*y2-y1*x2)*(y3-y4) - (y1-y2)*(x3*y4-y3*x4)) / d
    return [px, py]

def corner_polygon(pts=None, min_edge=40.0):
    """Collapse each cluster of clicked points into one true corner:
    keep only the long edges (the real sides), corner = their intersection."""
    pts = pts or simplify(PTS)
    n = len(pts)
    longs = []
    for i in range(n):
        p1, p2 = pts[i], pts[(i+1) % n]
        if math.hypot(p2[0]-p1[0], p2[1]-p1[1]) >= min_edge:
            longs.append((p1, p2))
    m = len(longs)
    corners = []
    for i in range(m):
        a, b = longs[i], longs[(i+1) % m]
        c = _inter(a[0], a[1], b[0], b[1])
        if c is not None:
            corners.append(c)
    return corners

def interior_angle(p0, p1, p2):
    v1 = (p0[0]-p1[0], p0[1]-p1[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
    l1 = math.hypot(*v1) or 1; l2 = math.hypot(*v2) or 1
    cosang = max(-1.0, min(1.0, (v1[0]*v2[0]+v1[1]*v2[1])/(l1*l2)))
    return math.degrees(math.acos(cosang))

def arc_fillet(pts, R, steps=26, radii=None):
    """True constant-radius circular fillets: every corner gets radius R
    (offset distance is derived per-corner from its angle).
    `radii` optionally overrides R per-vertex (use 0 to keep a corner sharp)."""
    n = len(pts); out = []
    for i in range(n):
        Ri = radii[i] if radii is not None else R
        if Ri <= 0:
            out.append(tuple(pts[i])); continue
        p0, p1, p2 = pts[(i-1) % n], pts[i], pts[(i+1) % n]
        v1 = (p0[0]-p1[0], p0[1]-p1[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
        l1 = math.hypot(*v1) or 1; l2 = math.hypot(*v2) or 1
        u1 = (v1[0]/l1, v1[1]/l1); u2 = (v2[0]/l2, v2[1]/l2)
        theta = math.radians(interior_angle(p0, p1, p2))
        if theta < 1e-6 or abs(math.pi - theta) < 1e-6:
            out.append(tuple(p1)); continue
        d = Ri / math.tan(theta/2)                # distance along each edge
        d = min(d, l1*0.5, l2*0.5)                # never overrun an edge
        r_eff = d * math.tan(theta/2)             # radius actually achievable
        pin  = (p1[0]+u1[0]*d, p1[1]+u1[1]*d)
        pout = (p1[0]+u2[0]*d, p1[1]+u2[1]*d)
        # circle centre: along the interior bisector
        bx, by = u1[0]+u2[0], u1[1]+u2[1]
        bl = math.hypot(bx, by)
        if bl < 1e-9:
            out.append(tuple(p1)); continue
        bx, by = bx/bl, by/bl
        cdist = r_eff / math.sin(theta/2)
        cx, cy = p1[0]+bx*cdist, p1[1]+by*cdist
        a0 = math.atan2(pin[1]-cy, pin[0]-cx)
        a1 = math.atan2(pout[1]-cy, pout[0]-cx)
        da = a1 - a0
        while da >  math.pi: da -= 2*math.pi
        while da < -math.pi: da += 2*math.pi
        for s in range(steps+1):
            a = a0 + da*s/steps
            out.append((cx + r_eff*math.cos(a), cy + r_eff*math.sin(a)))
    return out

def arc_svg_d(pts, R, radii=None):
    """SVG path using real arc (A) commands — matches arc_fillet exactly.
    `radii` optionally overrides R per-vertex (0 keeps that corner sharp)."""
    n = len(pts); f = lambda v: f"{v:.2f}"
    segs = []
    for i in range(n):
        Ri = radii[i] if radii is not None else R
        p0, p1, p2 = pts[(i-1) % n], pts[i], pts[(i+1) % n]
        if Ri <= 0:
            segs.append((tuple(p1), tuple(p1), 0, 0))     # sharp vertex
            continue
        v1 = (p0[0]-p1[0], p0[1]-p1[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
        l1 = math.hypot(*v1) or 1; l2 = math.hypot(*v2) or 1
        u1 = (v1[0]/l1, v1[1]/l1); u2 = (v2[0]/l2, v2[1]/l2)
        theta = math.radians(interior_angle(p0, p1, p2))
        d = min(Ri/math.tan(theta/2), l1*0.5, l2*0.5)
        r_eff = d*math.tan(theta/2)
        pin  = (p1[0]+u1[0]*d, p1[1]+u1[1]*d)
        pout = (p1[0]+u2[0]*d, p1[1]+u2[1]*d)
        sweep = 1 if (v1[0]*v2[1] - v1[1]*v2[0]) < 0 else 0
        segs.append((pin, pout, r_eff, sweep))
    d_str = f"M{f(segs[0][0][0])},{f(segs[0][0][1])} "
    for i, (pin, pout, r_eff, sweep) in enumerate(segs):
        if i > 0:
            d_str += f"L{f(pin[0])},{f(pin[1])} "
        if r_eff > 0:
            d_str += f"A{f(r_eff)},{f(r_eff)} 0 0 {sweep} {f(pout[0])},{f(pout[1])} "
    return d_str + "Z"

if __name__ == "__main__":
    cp = corner_polygon()
    print(f"corners: {len(cp)}")
    for i, c in enumerate(cp):
        p0, p2 = cp[(i-1) % len(cp)], cp[(i+1) % len(cp)]
        print(f"  {i}: [{c[0]:7.2f},{c[1]:7.2f}]  interior {interior_angle(p0,c,p2):6.1f}deg")
