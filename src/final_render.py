"""Unified arrow-cursor renderer: border + shadow + gradient + facet + shine(blur).
Supersample -> LANCZOS. One place for every option."""
import io, struct, math
from PIL import Image, ImageDraw, ImageChops, ImageFilter
from corners import corner_polygon, arc_fillet, arc_svg_d
from render_uniform import wing_corners, tip_of
from shine import shine_bar, poly_d
from build_traced import REF, checker, mark_hotspot

BASE   = (193, 1, 1)          # #C10101
WHITE  = (255, 255, 255)
mix    = lambda c, t: tuple(round(v + (255-v)*t) for v in c)
FACET  = mix(BASE, 0.20)
GLOSS  = mix(BASE, 0.42)
BORDER = 8.0
FACE   = "left"
SHADOW = dict(dx=2.0, dy=3.0, blur=4.0, alpha=0.28)
BAR    = dict(along=(3, 0), t0=0.24, t1=0.50, inset=27, width=16)

def _corners(face=FACE):
    cp = corner_polygon()
    return [[REF-p[0], p[1]] for p in cp] if face == "left" else cp

def _poly_mask(poly_pts, cv, k, grow=0.0):
    m = Image.new("L", (cv, cv), 0)
    d = ImageDraw.Draw(m)
    poly = [(x*k, y*k) for x, y in poly_pts]
    d.polygon(poly, fill=255)
    if grow > 0:
        r = grow*k
        for i in range(len(poly)):
            p, q = poly[i], poly[(i+1) % len(poly)]
            d.line([p, q], fill=255, width=int(round(2*r)))
            d.ellipse([p[0]-r, p[1]-r, p[0]+r, p[1]+r], fill=255)
    return m

def linear_gradient(size, c0, c1, angle_deg=55.0):
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    g = Image.new("RGB", (size, size)); px = g.load()
    denom = abs(ux)*size + abs(uy)*size
    ox = 0 if ux >= 0 else size
    oy = 0 if uy >= 0 else size
    for y in range(size):
        for x in range(size):
            t = ((x-ox)*ux + (y-oy)*uy)/denom
            t = 0.0 if t < 0 else (1.0 if t > 1 else t)
            px[x, y] = tuple(round(c0[i]+(c1[i]-c0[i])*t) for i in range(3))
    return g

def render(size, R=24, main=BASE, grad=None, angle=55.0, border=BORDER,
           shadow=SHADOW, facet=None, shine=None, shine_blur=0.0,
           bar_kw=None, face=FACE, ss=6):
    cp = _corners(face)
    cv = size*ss; k = cv/REF
    outline = arc_fillet(cp, R)
    M = _poly_mask(outline, cv, k)
    B = _poly_mask(outline, cv, k, border) if border > 0 else M
    img = Image.new("RGBA", (cv, cv), (0, 0, 0, 0))
    if shadow:
        s = dict(SHADOW, **shadow)
        sh = Image.new("RGBA", (cv, cv), (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", (cv, cv), (0, 0, 0, round(255*s["alpha"]))), (0, 0), B)
        sh = sh.filter(ImageFilter.GaussianBlur(s["blur"]*k))
        img.alpha_composite(sh, (int(round(s["dx"]*k)), int(round(s["dy"]*k))))
    if border > 0:
        img.paste(Image.new("RGBA", (cv, cv), WHITE+(255,)), (0, 0), B)
    if grad:
        fill = linear_gradient(max(64, size), grad[0], grad[1], angle).resize((cv, cv), Image.BILINEAR)
        img.paste(fill.convert("RGBA"), (0, 0), M)
    else:
        img.paste(Image.new("RGBA", (cv, cv), main+(255,)), (0, 0), M)
    if facet:
        F = ImageChops.darker(M, _poly_mask(arc_fillet(wing_corners(cp), R, radii=[0, R, 0]), cv, k))
        img.paste(Image.new("RGBA", (cv, cv), facet+(255,)), (0, 0), F)
    if shine:
        bar = _poly_mask(shine_bar(cp, **(bar_kw or BAR)), cv, k)
        if shine_blur > 0:
            bar = bar.filter(ImageFilter.GaussianBlur(shine_blur*k))
        bar = ImageChops.darker(M, bar)          # never bleed outside the shape
        layer = Image.new("RGBA", (cv, cv), shine+(255,))
        layer.putalpha(bar)
        img.alpha_composite(layer)
    return img.resize((size, size), Image.LANCZOS)

def build_svg(R=24, main=BASE, grad=None, angle=55.0, border=BORDER,
              shadow=SHADOW, facet=None, shine=None, shine_blur=0.0,
              bar_kw=None, face=FACE):
    cp = _corners(face)
    hx = lambda c: "#%02X%02X%02X" % c
    d = arc_svg_d(cp, R)
    defs, body = [], []
    fill = hx(main)
    if grad:
        a = math.radians(angle)
        defs.append(f'    <linearGradient id="g" x1="{0.5-math.cos(a)/2:.3f}" y1="{0.5-math.sin(a)/2:.3f}" '
                    f'x2="{0.5+math.cos(a)/2:.3f}" y2="{0.5+math.sin(a)/2:.3f}">\n'
                    f'      <stop offset="0" stop-color="{hx(grad[0])}"/>\n'
                    f'      <stop offset="1" stop-color="{hx(grad[1])}"/>\n    </linearGradient>')
        fill = "url(#g)"
    if shadow:
        s = dict(SHADOW, **shadow)
        defs.append(f'    <filter id="sh" x="-25%" y="-25%" width="160%" height="160%">\n'
                    f'      <feDropShadow dx="{s["dx"]}" dy="{s["dy"]}" '
                    f'stdDeviation="{s["blur"]:.2f}" flood-opacity="{s["alpha"]}"/>\n    </filter>')
    if shine and shine_blur > 0:
        defs.append(f'    <filter id="gb" x="-50%" y="-50%" width="200%" height="200%">\n'
                    f'      <feGaussianBlur stdDeviation="{shine_blur:.2f}"/>\n    </filter>')
    defs.append(f'    <clipPath id="c"><path d="{d}"/></clipPath>')
    body.append('  <g filter="url(#sh)">' if shadow else "  <g>")
    if border > 0:
        body.append(f'    <path d="{d}" fill="{hx(WHITE)}" stroke="{hx(WHITE)}" '
                    f'stroke-width="{2*border:.2f}" stroke-linejoin="round"/>')
    body.append(f'    <path d="{d}" fill="{fill}"/>')
    body.append("  </g>")
    if facet:
        wd = arc_svg_d(wing_corners(cp), R, radii=[0, R, 0])
        body.append(f'  <path d="{wd}" fill="{hx(facet)}" clip-path="url(#c)"/>')
    if shine:
        sd = poly_d(shine_bar(cp, **(bar_kw or BAR)))
        f_attr = ' filter="url(#gb)"' if shine_blur > 0 else ""
        body.append(f'  <g clip-path="url(#c)"><path d="{sd}" fill="{hx(shine)}"{f_attr}/></g>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" '
            'width="256" height="256" shape-rendering="geometricPrecision">\n'
            '  <title>Arrow cursor</title>\n  <defs>\n' + "\n".join(defs) +
            '\n  </defs>\n' + "\n".join(body) + '\n</svg>\n')

def build_cur(path, sizes, **kw):
    hs = tip_of(face=kw.get("face", FACE), R=kw.get("R", 24))
    entries = []
    for sz in sizes:
        img = render(sz, **kw)
        buf = io.BytesIO(); img.save(buf, format="PNG")
        entries.append((sz, round(hs[0]*sz/REF), round(hs[1]*sz/REF), buf.getvalue()))
    hdr = struct.pack("<HHH", 0, 2, len(entries))
    off = 6 + 16*len(entries); dirb = b""; datab = b""
    for sz, hxx, hyy, png in entries:
        bw = 0 if sz >= 256 else sz
        dirb += struct.pack("<BBBBHHII", bw, bw, 0, 0, hxx, hyy, len(png), off)
        datab += png; off += len(png)
    open(path, "wb").write(hdr + dirb + datab)
    return hs

MIN_BORDER_PX = 1.3
def eff_border(size, base=BORDER):
    """Below ~24px a base border lands under one device pixel and disappears."""
    return max(base, MIN_BORDER_PX*REF/size) if base > 0 else 0.0

def build_cur_multi(path, sizes, **kw):
    """Multi-resolution .cur where each small entry keeps a visible border."""
    hs = tip_of(face=kw.get("face", FACE), R=kw.get("R", 24))
    base = kw.pop("border", BORDER)
    entries = []
    for sz in sizes:
        img = render(sz, border=eff_border(sz, base), **kw)
        buf = io.BytesIO(); img.save(buf, format="PNG")
        entries.append((sz, round(hs[0]*sz/REF), round(hs[1]*sz/REF), buf.getvalue()))
    hdr = struct.pack("<HHH", 0, 2, len(entries))
    off = 6 + 16*len(entries); dirb = b""; datab = b""
    for sz, hxx, hyy, png in entries:
        bw = 0 if sz >= 256 else sz
        dirb += struct.pack("<BBBBHHII", bw, bw, 0, 0, hxx, hyy, len(png), off)
        datab += png; off += len(png)
    open(path, "wb").write(hdr + dirb + datab)
    return hs
