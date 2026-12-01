"""Rasterize a PDF/SVG page (optionally a clip in mm) to PNG.  usage: raster.py in out dpi [x y w h]"""
import sys, pymupdf
src, out, dpi = sys.argv[1], sys.argv[2], int(sys.argv[3])
doc = pymupdf.open(src); page = doc[0]
clip = None
if len(sys.argv) > 4:
    x, y, w, h = (float(v) * 72 / 25.4 for v in sys.argv[4:8])
    clip = pymupdf.Rect(x, y, x + w, y + h)
page.get_pixmap(dpi=dpi, clip=clip).save(out)
