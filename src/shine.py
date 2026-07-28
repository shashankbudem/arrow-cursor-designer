"""Solid 'shine' highlight — a rounded capsule clipped inside the silhouette."""
import math
from PIL import Image, ImageDraw, ImageChops
from corners import corner_polygon, arc_fillet
from render_uniform import wing_corners, tip_of
from build_traced import CRIMSON, CRIM_FACET, MAROON, MAR_FACET, checker, REF

SHINE = (247, 150, 143)      # lighter red for the gloss

def capsule(p0, p1, width, steps=18):
    """Rounded-end bar from p0 to p1."""
    dx, dy = p1[0]-p0[0], p1[1]-p0[1]
    L = math.hypot(dx, dy) or 1
    ux, uy = dx/L, dy/L
    nx, ny = -uy, ux
    r = width/2
    an = math.atan2(ny, nx)                       # angle of the normal
    pts = []
    for s in range(steps+1):                      # semicircle round p1
        a = an - math.pi*s/steps
        pts.append((p1[0]+r*math.cos(a), p1[1]+r*math.sin(a)))
    for s in range(steps+1):                      # semicircle round p0
        a = an - math.pi - math.pi*s/steps
        pts.append((p0[0]+r*math.cos(a), p0[1]+r*math.sin(a)))
    return pts

def shine_bar(cp, along=(3, 0), t0=0.22, t1=0.52, inset=26, width=15):
    """Bar parallel to edge cp[along[0]]->cp[along[1]], inset toward the interior."""
    A, B = cp[along[0]], cp[along[1]]
    dx, dy = B[0]-A[0], B[1]-A[1]
    L = math.hypot(dx, dy) or 1
    ux, uy = dx/L, dy/L
    nx, ny = -uy, ux                              # normal
    # ensure the normal points into the shape (toward the polygon centroid)
    cxc = sum(p[0] for p in cp)/len(cp); cyc = sum(p[1] for p in cp)/len(cp)
    mx, my = (A[0]+B[0])/2, (A[1]+B[1])/2
    if (cxc-mx)*nx + (cyc-my)*ny < 0:
        nx, ny = -nx, -ny
    p0 = (A[0]+ux*L*t0 + nx*inset, A[1]+uy*L*t0 + ny*inset)
    p1 = (A[0]+ux*L*t1 + nx*inset, A[1]+uy*L*t1 + ny*inset)
    return capsule(p0, p1, width)

def render_shine(size, R=24, main=CRIMSON, facet=CRIM_FACET, shine=SHINE,
                 bar_kw=None, ss=8, face="right"):
    cp = corner_polygon()
    if face == "left":
        cp = [[REF-p[0], p[1]] for p in cp]
    cv = size*ss; k = cv/REF
    def mask_from(pts):
        m = Image.new("L", (cv, cv), 0)
        ImageDraw.Draw(m).polygon([(x*k, y*k) for x, y in pts], fill=255)
        return m
    M = mask_from(arc_fillet(cp, R))
    img = Image.new("RGBA", (cv, cv), (0, 0, 0, 0))
    img.paste(Image.new("RGBA", (cv, cv), main+(255,)), (0, 0), M)
    if facet:
        F = ImageChops.darker(M, mask_from(arc_fillet(wing_corners(cp), R, radii=[0, R, 0])))
        img.paste(Image.new("RGBA", (cv, cv), facet+(255,)), (0, 0), F)
    if shine:
        S = ImageChops.darker(M, mask_from(shine_bar(cp, **(bar_kw or {}))))
        img.paste(Image.new("RGBA", (cv, cv), shine+(255,)), (0, 0), S)
    return img.resize((size, size), Image.LANCZOS)

# ---------- SVG + .cur for the shine build ----------
def poly_d(pts):
    f = lambda v: f"{v:.2f}"
    return "M" + " L".join(f"{f(p[0])},{f(p[1])}" for p in pts) + " Z"

def build_svg_shine(R=24, main=CRIMSON, facet=CRIM_FACET, shine=SHINE, bar_kw=None):
    from corners import arc_svg_d
    cp = corner_polygon()
    hexc = lambda c: "#%02X%02X%02X" % c
    d = arc_svg_d(cp, R)
    out = [f'  <clipPath id="c"><path d="{d}"/></clipPath>',
           f'  <path d="{d}" fill="{hexc(main)}"/>']
    if facet:
        wd = arc_svg_d(wing_corners(cp), R, radii=[0, R, 0])
        out.append(f'  <path d="{wd}" fill="{hexc(facet)}" clip-path="url(#c)"/>')
    if shine:
        sd = poly_d(shine_bar(cp, **(bar_kw or {})))
        out.append(f'  <path d="{sd}" fill="{hexc(shine)}" clip-path="url(#c)"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" '
            'width="256" height="256" shape-rendering="geometricPrecision">\n'
            '  <title>Arrow cursor with shine</title>\n' + "\n".join(out) + '\n</svg>\n')

def build_cur_shine(path, sizes, R=24, main=CRIMSON, facet=CRIM_FACET,
                    shine=SHINE, bar_kw=None):
    import io, struct
    hs = tip_of(R=R)
    entries = []
    for sz in sizes:
        img = render_shine(sz, R, main, facet, shine, bar_kw)
        buf = io.BytesIO(); img.save(buf, format="PNG")
        entries.append((sz, round(hs[0]*sz/REF), round(hs[1]*sz/REF), buf.getvalue()))
    hdr = struct.pack("<HHH", 0, 2, len(entries))
    off = 6 + 16*len(entries); dirb = b""; datab = b""
    for sz, hx, hy, png in entries:
        bw = 0 if sz >= 256 else sz
        dirb += struct.pack("<BBBBHHII", bw, bw, 0, 0, hx, hy, len(png), off)
        datab += png; off += len(png)
    open(path, "wb").write(hdr + dirb + datab)
