"""Render the corner-rebuilt outline with constant-radius arcs."""
from PIL import Image, ImageDraw, ImageChops
from corners import corner_polygon, arc_fillet
from build_traced import CRIMSON, CRIM_FACET, MAROON, MAR_FACET, checker, REF, mark_hotspot

def wing_corners(cp):
    """nose -> bottom -> notch (facet side); cp order = [nose,bottom,notch,left]."""
    return [cp[0], cp[1], cp[2]]

def render_u(size, R, main=CRIMSON, facet=CRIM_FACET, cp=None, ss=8, face="right"):
    cp = cp or corner_polygon()
    if face == "left":
        cp = [[REF-p[0], p[1]] for p in cp]
    cv = size*ss; k = cv/REF
    def mask(poly, radii=None):
        m = Image.new("L", (cv, cv), 0)
        pts = arc_fillet(poly, R, radii=radii)
        ImageDraw.Draw(m).polygon([(x*k, y*k) for x, y in pts], fill=255)
        return m
    M = mask(cp)
    img = Image.new("RGBA", (cv, cv), (0, 0, 0, 0))
    img.paste(Image.new("RGBA", (cv, cv), main+(255,)), (0, 0), M)
    if facet:
        # round only the wing's outer corner; fold ends stay sharp so the
        # facet reaches fully into the tip and the notch (clip trims the rest)
        F = ImageChops.darker(M, mask(wing_corners(cp), radii=[0, R, 0]))
        img.paste(Image.new("RGBA", (cv, cv), facet+(255,)), (0, 0), F)
    return img.resize((size, size), Image.LANCZOS)

def tip_of(cp=None, face="right", R=24):
    """Hotspot = apex of the rounded nose (on the arc), not the virtual corner."""
    import math
    from corners import interior_angle
    cp = cp or corner_polygon()
    if face == "left":
        cp = [[REF-p[0], p[1]] for p in cp]
    n = len(cp)
    p0, p1, p2 = cp[-1], cp[0], cp[1]
    v1 = (p0[0]-p1[0], p0[1]-p1[1]); v2 = (p2[0]-p1[0], p2[1]-p1[1])
    l1 = math.hypot(*v1) or 1; l2 = math.hypot(*v2) or 1
    u1 = (v1[0]/l1, v1[1]/l1); u2 = (v2[0]/l2, v2[1]/l2)
    theta = math.radians(interior_angle(p0, p1, p2))
    d = min(R/math.tan(theta/2), l1*0.5, l2*0.5)
    r_eff = d*math.tan(theta/2)
    bx, by = u1[0]+u2[0], u1[1]+u2[1]
    bl = math.hypot(bx, by) or 1
    bx, by = bx/bl, by/bl
    offset = r_eff/math.sin(theta/2) - r_eff        # corner -> arc apex
    offset += 3.0                                   # nudge just inside the edge
    return [p1[0]+bx*offset, p1[1]+by*offset]

def build_svg_u(R, main=CRIMSON, facet=CRIM_FACET, cp=None):
    from corners import arc_svg_d
    cp = cp or corner_polygon()
    hexc = lambda c: "#%02X%02X%02X" % c
    d = arc_svg_d(cp, R)
    body = f'  <path d="{d}" fill="{hexc(main)}"/>\n'
    if facet:
        wd = arc_svg_d(wing_corners(cp), R, radii=[0, R, 0])
        body = (f'  <clipPath id="c"><path d="{d}"/></clipPath>\n' + body +
                f'  <path d="{wd}" fill="{hexc(facet)}" clip-path="url(#c)"/>\n')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" '
            'width="256" height="256" shape-rendering="geometricPrecision">\n'
            '  <title>Arrow cursor - uniform corners</title>\n' + body + '</svg>\n')

def build_cur_u(path, sizes, R, main=CRIMSON, facet=CRIM_FACET):
    import io, struct
    hs = tip_of(R=R)
    entries = []
    for sz in sizes:
        img = render_u(sz, R, main, facet)
        buf = io.BytesIO(); img.save(buf, format="PNG")
        entries.append((sz, round(hs[0]*sz/REF), round(hs[1]*sz/REF), buf.getvalue()))
    hdr = struct.pack("<HHH", 0, 2, len(entries))
    off = 6 + 16*len(entries); dirb = b""; datab = b""
    for sz, hx, hy, png in entries:
        bw = 0 if sz >= 256 else sz
        dirb += struct.pack("<BBBBHHII", bw, bw, 0, 0, hx, hy, len(png), off)
        datab += png; off += len(png)
    open(path, "wb").write(hdr + dirb + datab)
