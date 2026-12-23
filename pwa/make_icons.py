# Fabrique les icônes de l'appli (un vélo sous le soleil). À relancer seulement pour changer le dessin.
import sys
from PIL import Image, ImageDraw
out = sys.argv[1] if len(sys.argv) > 1 else "."
BG, SUN, LINE = (23, 33, 30), (226, 166, 64), (228, 236, 232)

def icon(size, maskable):
    S = size * 4
    im = Image.new("RGB", (S, S), BG)
    d = ImageDraw.Draw(im)
    k = 0.74 if maskable else 0.94           # le dessin reste dans la zone sûre des icônes adaptatives
    P = lambda x, y: (S / 2 + x * S * k, S / 2 + y * S * k)
    w = int(S * 0.04 * k)

    def rond(x, y, r, **kw):
        (a, b), (c, e) = P(x - r, y - r), P(x + r, y + r)
        d.ellipse([a, b, c, e], **kw)

    def trait(*pts):
        q = [P(*p) for p in pts]
        d.line(q, fill=LINE, width=w)
        for x, y in q:
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=LINE)

    rond(0.25, -0.29, 0.10, fill=SUN)
    ar, av, ped, selle, dir_ = (-0.23, 0.16), (0.23, 0.16), (-0.03, 0.16), (-0.10, -0.06), (0.13, -0.06)
    for x, y in (ar, av):
        rond(x, y, 0.155, outline=LINE, width=w)
    trait(ar, ped, dir_, selle, ar)
    trait(ped, selle, (-0.115, -0.115))
    trait((-0.17, -0.115), (-0.06, -0.115))
    trait(av, dir_, (0.115, -0.115), (0.19, -0.115))
    return im.resize((size, size), Image.LANCZOS)

for n in (192, 512):
    icon(n, False).save(f"{out}/icon-{n}.png")
    icon(n, True).save(f"{out}/icon-maskable-{n}.png")
icon(180, False).save(f"{out}/apple-touch-icon.png")
print("Icônes OK")
