#!/usr/bin/env python3
"""
The Fettle logo: a broom leaning to the left, with a sparkle beside it. One source, three outputs:

  $script:FettleLogoPath in Fettle.ps1   the outline as WPF path markup in a 24 x 24 box
  $script:FettleLogoIco in Fettle.ps1    a Windows icon (.ico, base64) drawn from the same outline
  docs/images/logo.svg                   the outline for the README

The window draws the outline itself (a Path filled with a colour of the theme), so it is sharp at any size and
follows the theme. The window icon is the .ico, as in Palisade (tools/logo_src.py there): WPF turns any other
picture into an icon by drawing it off screen, which can draw nothing in a disconnected Remote Desktop session.

Everything here is float arithmetic rounded to two decimals, plus zlib, so two runs write the same bytes.
ps_static_check.py imports this file and fails when Fettle.ps1 holds a different outline or icon.

    python -I dev/logo.py            # print what Fettle.ps1 should hold
    python -I dev/logo.py --write    # write it into Fettle.ps1 and docs/images/logo.svg
    python -I dev/logo.py --png 96 out.png   # a preview at one size
"""
import base64
import math
import os
import re
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BRAND = (0xE8, 0x70, 0x24)          # Fe.Brand of the Light theme: the colour of the icon and the SVG
ANGLE = 40.0                        # the broom leans this many degrees, its head to the lower left
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 256)


def handle():
    """The stick, with a round top, from its top down into the binding."""
    hw, top = 1.05, -10.6
    pts = [(-hw, 1.6), (-hw, top)]
    for k in range(1, 12):
        a = math.pi - math.pi * k / 12
        pts.append((hw * math.cos(a), top - hw * math.sin(a)))
    pts += [(hw, top), (hw, 1.6)]
    return pts


def binding():
    """The band that holds the bristles."""
    return [(-2.7, 0.8), (2.7, 0.8), (2.9, 2.9), (-2.9, 2.9)]


def head():
    """The bristles: a fan, wider at the bottom, cut by three slits."""
    y0, y1, ycut = 3.5, 11.6, 7.4
    w0, w1 = 3.0, 5.9

    def half(y):
        return w0 + (w1 - w0) * (y - y0) / (y1 - y0)

    pts = [(-w0, y0), (w0, y0), (w1, y1)]
    for xb in (2.95, 0.0, -2.95):
        xa = xb * half(ycut) / w1
        pts += [(xb + 0.45, y1), (xa, ycut), (xb - 0.45, y1)]
    pts.append((-w1, y1))
    return pts


def sparkle(cx, cy, r, k):
    """A four-pointed star: points at distance r, the waist at distance k on the diagonals."""
    pts = []
    for i in range(8):
        a = math.pi / 2 * (i // 2) + (0.0 if i % 2 == 0 else math.pi / 4)
        d = r if i % 2 == 0 else k
        pts.append((cx + d * math.cos(a), cy - d * math.sin(a)))
    return pts


def area(poly):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) / 2


def shapes():
    """Every outline in the 24 x 24 box, all wound the same way (the fill rule is nonzero)."""
    a = math.radians(ANGLE)
    ca, sa = math.cos(a), math.sin(a)
    broom = [[(x * ca - y * sa, x * sa + y * ca) for x, y in p] for p in (handle(), binding(), head())]
    xs = [x for p in broom for x, _ in p]
    ys = [y for p in broom for _, y in p]
    # the broom sits low and to the right; the sparkle takes the upper left corner
    dx, dy = 22.6 - max(xs), 23.0 - max(ys)
    polys = [[(x + dx, y + dy) for x, y in p] for p in broom]
    polys.append(sparkle(5.6, 5.4, 4.6, 1.05))
    polys.append(sparkle(10.4, 2.2, 1.9, 0.45))
    out = []
    for p in polys:
        p = [(round(x, 2), round(y, 2)) for x, y in p]
        if area(p) < 0:
            p.reverse()
        out.append(p)
    return out


def num(v):
    return ('%.2f' % v).rstrip('0').rstrip('.')


def path_markup(polys):
    """WPF path markup; F1 is the nonzero fill rule, so the binding may overlap the stick and the bristles."""
    return 'F1 ' + ' '.join('M' + ' L'.join(num(x) + ',' + num(y) for x, y in p) + ' Z' for p in polys)


def coverage(polys, size, sub=16):
    """How much of each pixel the outlines cover, nonzero rule: exact along a row, `sub` samples down a pixel."""
    s = size / 24.0
    edges = []
    for p in polys:
        for i in range(len(p)):
            (x0, y0), (x1, y1) = p[i], p[(i + 1) % len(p)]
            if y0 != y1:
                edges.append((x0 * s, y0 * s, x1 * s, y1 * s))
    cov = [[0.0] * size for _ in range(size)]
    for py in range(size):
        row = cov[py]
        for k in range(sub):
            y = py + (k + 0.5) / sub
            xs = []
            for x0, y0, x1, y1 in edges:
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append((x0 + (y - y0) * (x1 - x0) / (y1 - y0), 1 if y1 > y0 else -1))
            xs.sort()
            wind, start = 0, 0.0
            for x, d in xs:
                if wind == 0:
                    start = x
                wind += d
                if wind != 0:
                    continue
                a, b = max(start, 0.0), min(x, float(size))
                if b <= a:
                    continue
                ia, ib = int(a), int(b)
                if ia == ib:
                    row[ia] += (b - a) / sub
                    continue
                row[ia] += (ia + 1 - a) / sub
                for j in range(ia + 1, min(ib, size)):
                    row[j] += 1.0 / sub
                if ib < size:
                    row[ib] += (b - ib) / sub
    return cov


def png(size, cov, color=BRAND, back=None):
    """An RGBA PNG of the outlines in one colour, on a transparent background (or on `back`)."""
    raw = bytearray()
    for row in cov:
        raw.append(0)
        for c in row:
            c = max(0.0, min(1.0, c))
            if back is None:
                raw += bytes(color) + bytes((int(round(c * 255)),))
            else:
                raw += bytes(int(round(back[i] + (color[i] - back[i]) * c)) for i in range(3)) + b'\xff'

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))


def ico(polys):
    """A Windows icon with one PNG frame per size (the format Windows has read since Vista)."""
    frames = [png(s, coverage(polys, s)) for s in ICON_SIZES]
    head_ = struct.pack('<HHH', 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = b''
    for s, f in zip(ICON_SIZES, frames):
        entries += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(f), offset)
        offset += len(f)
    return head_ + entries + b''.join(frames)


def svg(polys):
    d = ' '.join('M' + ' L'.join(num(x) + ',' + num(y) for x, y in p) + ' Z' for p in polys)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="96" height="96" role="img" aria-label="Fettle">\n'
            '  <title>Fettle</title>\n'
            '  <path fill="#%02X%02X%02X" fill-rule="nonzero" d="%s"/>\n</svg>\n' % (BRAND + (d,)))


def outputs():
    """What Fettle.ps1 should hold: (path markup, icon as base64)."""
    polys = shapes()
    return path_markup(polys), base64.b64encode(ico(polys)).decode('ascii')


PATH_RE = re.compile(r"^\$script:FettleLogoPath = '([^']*)'", re.M)
ICO_RE = re.compile(r"^\$script:FettleLogoIco = '([^']*)'", re.M)


def read_ps1(path):
    """The outline and icon Fettle.ps1 holds, or (None, None) when the lines are missing."""
    with open(path, encoding='utf-8-sig', newline='') as fh:
        text = fh.read()
    p, i = PATH_RE.search(text), ICO_RE.search(text)
    return (p.group(1) if p else None), (i.group(1) if i else None)


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == '--png':
        size = int(sys.argv[2])
        with open(sys.argv[3], 'wb') as fh:
            fh.write(png(size, coverage(shapes(), size), back=(0x2B, 0x2B, 0x2B) if '--dark' in sys.argv else (0xFF, 0xFF, 0xFF)))
        return 0
    path, icon = outputs()
    if '--write' in sys.argv:
        ps1 = os.path.join(ROOT, 'Fettle.ps1')
        with open(ps1, encoding='utf-8-sig', newline='') as fh:
            text = fh.read()
        if not PATH_RE.search(text) or not ICO_RE.search(text):
            print('Fettle.ps1 has no $script:FettleLogoPath or $script:FettleLogoIco line')
            return 1
        text = PATH_RE.sub(lambda m: "$script:FettleLogoPath = '%s'" % path, text, count=1)
        text = ICO_RE.sub(lambda m: "$script:FettleLogoIco = '%s'" % icon, text, count=1)
        with open(ps1, 'w', encoding='utf-8-sig', newline='') as fh:
            fh.write(text)
        with open(os.path.join(ROOT, 'docs', 'images', 'logo.svg'), 'w', encoding='ascii', newline='\n') as fh:
            fh.write(svg(shapes()))
    print('logo: %d outlines, path %d characters, icon %d bytes in %d sizes'
          % (len(shapes()), len(path), len(base64.b64decode(icon)), len(ICON_SIZES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
