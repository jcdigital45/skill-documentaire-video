"""DocumentaireFlow - fabrication des éléments posés sur le tableau (papier, photos, cartes, tampons)."""
import functools, json, os, random
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from outils import RESSOURCES, chercher_suite, mots_de, simplifier

Q = 1.25                                      # finesse des éléments par rapport à l'écran
NUIT, PAPIER, ENCRE = (23, 38, 45), (240, 231, 211), (38, 34, 32)
SAFRAN, VERMILLON, LAGUNE, CRAIE = (236, 170, 38), (222, 62, 40), (28, 98, 104), (250, 247, 240)
SOMBRE = (30, 27, 26)                         # texte sur étiquette claire, dans tous les styles
MER, TERRE, SURLIGNE = (171, 196, 192), (236, 222, 190), (255, 205, 60)
MOTIF, ATTACHE, TEXTURE, PHOTO, SOMBRE_FOND = "tissage", "punaise", "feutre", "ancien", False
BGR = lambda c: (c[2], c[1], c[0])
POLICES = {"titre": "Oswald-Bold", "texte": "Inter-Bold", "machine": "SpecialElite", "main": "CaveatBrush"}


@functools.lru_cache(None)
def police(nom, taille):
    return ImageFont.truetype(os.path.join(RESSOURCES, "polices", POLICES[nom] + ".ttf"), int(round(taille)))


def large(txt, f):
    return f.getlength(txt)


def lignes(txt, f, maxi):
    res = []
    for para in str(txt).split("\n"):
        l = ""
        for m in (mots_de(para) or [""]):
            if l and large(l + " " + m, f) > maxi:
                res.append(l); l = m
            else:
                l = (l + " " + m).strip()
        res.append(l)
    return res


def ajuster(txt, nom, taille, maxi_l, maxi_lignes, mini=24):
    """Réduit la taille jusqu'à ce que le texte tienne."""
    while True:
        f = police(nom, taille); ls = lignes(txt, f, maxi_l)
        if (len(ls) <= maxi_lignes and max(large(l, f) for l in ls) <= maxi_l) or taille <= mini:
            return f, ls, taille
        taille *= 0.93


def sprite(im):
    """PIL RGBA -> BGRA prémultiplié, prêt à être composé."""
    a = np.array(im.convert("RGBA"))
    al = a[..., 3:].astype(np.uint16)
    rgb = ((a[..., :3].astype(np.uint16) * al + 127) // 255).astype(np.uint8)
    return np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], a[..., 3]])


def ombre(sp):
    """Ombre douce au quart de la taille, avec une marge."""
    a = cv2.resize(sp[..., 3], None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    a = cv2.copyMakeBorder(a, 14, 14, 14, 14, cv2.BORDER_CONSTANT, value=0)
    return cv2.GaussianBlur(a, (0, 0), 4.5)


def grain(l, h, graine, force=9, base=None):
    base = base or PAPIER
    r = np.random.default_rng(graine)
    fin = r.normal(0, force * 0.55, (h, l)).astype(np.float32)
    gros = cv2.resize(r.normal(0, force * .5, (h // 110 + 2, l // 110 + 2)).astype(np.float32), (l, h), interpolation=cv2.INTER_CUBIC)
    n = (fin + gros)[..., None]
    return Image.fromarray(np.clip(np.array(base, np.float32) + n, 0, 255).astype(np.uint8))


def feuille(l, h, graine=0, base=None, bord=True):
    """Feuille de papier légèrement irrégulière."""
    im = grain(l, h, graine, base=base).convert("RGBA")
    r = random.Random(graine); m = Image.new("L", (l, h), 0); d = ImageDraw.Draw(m)
    pas = 26; e = 2.6 if bord and not SOMBRE_FOND else 0
    pts = [(x, r.uniform(0, e)) for x in range(0, l, pas)] + [(l - 1 - r.uniform(0, e), y) for y in range(0, h, pas)]
    pts += [(x, h - 1 - r.uniform(0, e)) for x in range(l, 0, -pas)] + [(r.uniform(0, e), y) for y in range(h, 0, -pas)]
    d.polygon(pts, fill=255)
    im.putalpha(m)
    return im


def tissage(d, x, y, l, h, fond=None):
    """Bande décorative, propre à chaque style."""
    if MOTIF == "filets":
        d.rectangle([x, y, x + l, y + h * .22], fill=LAGUNE); d.rectangle([x, y + h * .55, x + l, y + h * .65], fill=LAGUNE); return
    if MOTIF == "manchette":
        d.rectangle([x, y, x + l, y + h * .5], fill=ENCRE if fond is None else CRAIE); d.rectangle([x, y + h * .75, x + l, y + h * .9], fill=VERMILLON); return
    if MOTIF == "points":
        n = max(2, int(l / (h * 1.6))); r = h * .2
        for i in range(n):
            c = x + (i + .5) * l / n; d.ellipse([c - r, y + h / 2 - r, c + r, y + h / 2 + r], fill=(VERMILLON, SAFRAN, LAGUNE)[i % 3])
        return
    if MOTIF == "code":
        g = random.Random(int(l)); p = x
        while p < x + l - 4:
            w = g.choice((2, 3, 5, 9, 22)) * h / 20; d.rectangle([p, y + h * .3, min(p + w, x + l), y + h * .7], fill=g.choice((SAFRAN, SAFRAN, VERMILLON, LAGUNE))); p += w + g.choice((3, 5, 8)) * h / 20
        return
    if MOTIF == "bogolan":
        d.rectangle([x, y, x + l, y + h], fill=(44, 26, 20)); n = max(1, round(l / (h * 2.2))); p = l / n; e = max(2, int(h * .13))
        for i in range(n):
            a = x + i * p
            if i % 2:
                for k in (.3, .5, .7):
                    d.line([(a + p * .15, y + h * k), (a + p * .85, y + h * k)], fill=CRAIE, width=e)
            else:
                d.line([(a + p * .1, y + h * .78), (a + p * .3, y + h * .22), (a + p * .5, y + h * .78), (a + p * .7, y + h * .22), (a + p * .9, y + h * .78)], fill=SAFRAN, width=e)
        return
    d.rectangle([x, y, x + l, y + h], fill=LAGUNE)
    n = max(1, round(l / (h * 1.5))); p = l / n
    for i in range(n):
        a = x + i * p; c = a + p / 2; m = y + h / 2
        d.polygon([(a, m), (c, y + 2), (a + p, m), (c, y + h - 2)], fill=SAFRAN)
        d.polygon([(a + p * .27, m), (c, y + h * .27), (a + p * .73, m), (c, y + h * .73)], fill=VERMILLON)


def epingle():
    if ATTACHE == "scotch":
        l, h = int(128 * Q), int(44 * Q); a = np.zeros((h, l, 4), np.uint8); a[..., :3] = (244, 232, 188); a[..., 3] = 165
        a[:, ::7, 3] = 150; a[:, :5, 3] = a[:, -5:, 3] = 90
        return sprite(Image.fromarray(a).rotate(-24, Image.BICUBIC, expand=True))
    if ATTACHE == "coins":
        s = int(60 * Q); im = Image.new("RGBA", (s, s)); d = ImageDraw.Draw(im); d.ellipse([s * .22, s * .22, s * .78, s * .78], fill=(150, 154, 160)); d.ellipse([s * .28, s * .25, s * .7, s * .67], fill=(214, 217, 222)); d.ellipse([s * .36, s * .31, s * .52, s * .47], fill=(250, 250, 252))
        return sprite(im)
    if ATTACHE == "diode":
        s = int(64 * Q); y, x = np.mgrid[0:s, 0:s] - s / 2; r = np.hypot(x, y) / s; a = np.zeros((s, s, 4), np.uint8); a[..., :3] = SAFRAN; a[r < .09, :3] = (255, 255, 255); a[..., 3] = np.clip(np.exp(-(r / .17) ** 2) * 255, 0, 255); return sprite(Image.fromarray(a))
    if ATTACHE == "aucune":
        return None
    s = int(44 * Q); im = Image.new("RGBA", (s * 2, s * 2)); d = ImageDraw.Draw(im)
    d.ellipse([8, 8, s * 2 - 8, s * 2 - 8], fill=(150, 30, 22)); d.ellipse([16, 12, s * 2 - 18, s * 2 - 22], fill=VERMILLON)
    d.ellipse([s * .62, s * .42, s * 1.0, s * .78], fill=(255, 190, 170))
    return sprite(im.resize((s, s), Image.LANCZOS))


def placeholder(nom, l=1400, h=930):
    im = grain(l, h, 3, base=(120, 122, 120)); d = ImageDraw.Draw(im)
    f, ls, t = ajuster("IMAGE MANQUANTE\n" + str(nom), "titre", 90, l * .85, 4)
    for i, x in enumerate(ls):
        d.text((l / 2, h / 2 + (i - (len(ls) - 1) / 2) * t * 1.35), x, font=f, fill=CRAIE, anchor="mm")
    return im


def ouvrir(chemin, nom):
    try:
        im = ImageOps.exif_transpose(Image.open(chemin)).convert("RGB")
        if max(im.size) > 3200:
            im.thumbnail((3200, 3200), Image.LANCZOS)
        return im
    except (OSError, TypeError):
        return placeholder(nom)


def etalonner(im, mode=None):
    """ancien, nb (noir et blanc), trame (journal), froid (bleuté) ou naturel (image intacte)."""
    mode = mode or PHOTO
    if mode == "naturel":
        return im
    if mode in ("nb", "trame", "froid"):
        g = cv2.createCLAHE(1.6, (4, 4)).apply(np.asarray(im.convert("L")))
        if mode == "nb":
            return Image.fromarray(g).convert("RGB")
        if mode == "froid":
            x = np.arange(256) / 255; t = np.stack([x ** 1.5 * 225 + 8, x ** 1.15 * 225 + 12, x ** .8 * 205 + 42], 1).clip(0, 255).astype(np.uint8)
            c = cv2.addWeighted(t[g], .72, np.asarray(im), .28, 0); c[::4] = (c[::4] * .82).astype(np.uint8); return Image.fromarray(c)
        k = 1500 / max(im.size); g = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); y, x = np.mgrid[0:g.shape[0], 0:g.shape[1]].astype(np.float32); u, v = (x + y) * .7071, (x - y) * .7071; p = 2 * np.pi / 6.5
        s = (np.cos(u * p) + np.cos(v * p)) * 46 + 128; t = np.clip((g.astype(np.float32) - s) * 2.2 + 128, 0, 255)
        t = (t * .5 + g * .5)[..., None] / 255; return Image.fromarray((np.array(ENCRE) * (1 - t) + np.array(PAPIER) * t).astype(np.uint8))
    a = np.asarray(im).astype(np.float32); g = a.mean(axis=2, keepdims=True)
    a = g * 0.72 + a * 0.28
    a = (a - 128) * 1.1 + 126
    a = a * np.array([1.05, 0.985, 0.87], np.float32) + np.array([6, 3, 0], np.float32)
    n = np.random.default_rng(5).normal(0, 4, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8))


def plein(im, taille, ia=False):
    """Image plein écran, recadrée au format exact de la vidéo."""
    L, H = taille; p = ImageOps.fit(im, (int(L * Q), int(H * Q)), Image.LANCZOS, centering=(.5, .42)).convert("RGBA")
    if ia:
        d = ImageDraw.Draw(p); f = police("texte", 15 * Q); t = "ILLUSTRATION IA"; w = large(t, f); x, y = L * Q * .94 - w - 16, H * Q * .06
        d.rectangle([x, y, x + w + 16, y + 28 * Q], fill=NUIT); d.text((x + 8, y + 14 * Q), t, font=f, fill=CRAIE, anchor="lm")
    return p, (0, 0, L, H)


def photo(im, maxi, legende="", ia=False, graine=1):
    """Tirage papier. Renvoie (image, zone de la photo en unités écran)."""
    L, H = maxi; b = 20; bas = 66 if legende else 20
    k = min((L - 2 * b) / im.width, (H - b - bas) / im.height)
    l, h = im.width * k, im.height * k
    W, T = int((l + 2 * b) * Q), int((h + b + bas) * Q)
    p = feuille(W, T, graine)
    p.paste(im.resize((int(l * Q), int(h * Q)), Image.LANCZOS), (int(b * Q), int(b * Q)))
    d = ImageDraw.Draw(p)
    d.rectangle([b * Q, b * Q, (b + l) * Q, (b + h) * Q], outline=(90, 82, 70), width=2)
    if legende:
        f, ls, _ = ajuster(legende, "machine", 31 * Q, l * Q, 1, mini=17 * Q)
        d.text((W / 2, (b + h + bas / 2 + 2) * Q), ls[0], font=f, fill=ENCRE, anchor="mm")
    if ia:
        f = police("texte", 17 * Q); t = "ILLUSTRATION IA"; w = large(t, f)
        x, y = (b + l - 12) * Q - w - 16, (b + 12) * Q
        d.rectangle([x, y, x + w + 16, y + 30 * Q], fill=NUIT); d.text((x + 8, y + 15 * Q), t, font=f, fill=CRAIE, anchor="lm")
    return p, (b, b, l, h)


def document(texte, entete, maxi, graine=2):
    """Page tapée à la machine. Renvoie aussi la position de chaque mot."""
    L, H = maxi; l = min(L, 1000); m = 70
    t = 44
    while True:
        f = police("machine", t * Q); ls = lignes(texte, f, (l - 2 * m) * Q); pas = t * 1.55
        h = m * 1.5 + (110 if entete else 0) + pas * len(ls) + m * .6
        if h <= H or t <= 22:
            break
        t *= 0.94
    h = max(h, min(H, l * .55))
    p = feuille(int(l * Q), int(h * Q), graine); d = ImageDraw.Draw(p); y = m
    if entete:
        fe, le, _ = ajuster(entete, "titre", 44 * Q, (l - 2 * m) * Q, 1, 20)
        d.text((m * Q, y * Q), le[0], font=fe, fill=LAGUNE); y += 78
        tissage(d, m * Q, y * Q, (l - 2 * m) * Q, 12 * Q); y += 42
    mots = []
    for li in ls:
        x = m * Q
        for w in mots_de(li):
            d.text((x, y * Q), w, font=f, fill=ENCRE)
            lw = large(w, f); mots.append((w, (x / Q, y - 4, lw / Q, t * 1.25))); x += lw + large(" ", f)
        y += pas
    return p, (0, 0, l, h), mots


def trouver_extrait(mots, extrait):
    """Rectangles (un par ligne) qui couvrent l'extrait dans un document."""
    r = chercher_suite([m for m, _ in mots], extrait)
    if not r:
        return None
    res = []
    for _, (x, y, l, h) in mots[r[0]:r[0] + r[1]]:
        if res and abs(res[-1][1] - y) < 2:
            res[-1][2] = x + l - res[-1][0]
        else:
            res.append([x, y, l, h])
    return res


def panneau(l, h, graine=4, fond=None):
    p = feuille(int(l * Q), int(h * Q), graine, base=fond); d = ImageDraw.Draw(p)
    for y in (26, h - 26 - 20):
        tissage(d, 34 * Q, y * Q, (l - 68) * Q, 20 * Q, fond)
    return p


def titre(txt, sous, maxi, graine=6):
    L, H = maxi; l = min(L, 1300); h = min(H, 640 if L > H else 760)
    p = panneau(l, h, graine, NUIT); d = ImageDraw.Draw(p)
    f, ls, t = ajuster(txt.upper(), "titre", (170 if L > H else 150) * Q, (l - 130) * Q, 3 if L > H else 4)
    fs, lss, ts = ajuster(sous or " ", "machine", 42 * Q, (l - 150) * Q, 2); bas = len(lss) * ts * 1.4 + 22 * Q if sous else 0
    while len(ls) * t * 1.22 + bas > (h - 130) * Q:
        t *= .95; f = police("titre", t); ls = lignes(txt.upper(), f, (l - 130) * Q)
    tot = len(ls) * t * 1.22 + bas; y = h * Q / 2 - tot / 2
    for x in ls:
        d.text((l * Q / 2, y + t * .61), x, font=f, fill=CRAIE, anchor="mm"); y += t * 1.22
    if sous:
        y += 22 * Q
        for x in lss:
            d.text((l * Q / 2, y + ts * .7), x, font=fs, fill=SAFRAN, anchor="mm"); y += ts * 1.4
    return p


def texte_simple(txt, nom, taille, couleur):
    f = police(nom, taille * Q); x0, y0, x1, y1 = f.getbbox(txt, anchor="lm")
    im = Image.new("RGBA", (int(x1 - x0 + 12), int(taille * Q * 1.6)), couleur + (0,))
    ImageDraw.Draw(im).text((6 - x0, im.height / 2), txt, font=f, fill=couleur, anchor="lm")
    return im


def tampon(txt, graine=8):
    f = police("titre", 84 * Q); w = large(txt.upper(), f); m = 30 * Q
    im = Image.new("RGBA", (int(w + 2 * m), int(150 * Q)), VERMILLON + (0,)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([5, 5, im.width - 6, im.height - 6], 16, fill=CRAIE, outline=VERMILLON, width=int(9 * Q))
    d.text((im.width / 2, im.height / 2 - 3), txt.upper(), font=f, fill=VERMILLON, anchor="mm")
    r = np.random.default_rng(graine)                     # encre irrégulière
    n = cv2.GaussianBlur(r.normal(0, 1, (im.height, im.width)).astype(np.float32), (0, 0), 2.2)
    a = np.array(im); a[..., 3] = (a[..., 3] * np.clip(1.02 - np.clip(n * 6 - 1.1, 0, 1) * .75, 0, .95)).astype(np.uint8)
    return Image.fromarray(a).rotate(7, Image.BICUBIC, expand=True)


def etiquette(nom, role=""):
    """Bandeau nominatif. Renvoie l'image et les abscisses de chaque lettre (effet machine à écrire)."""
    f = police("titre", 50 * Q); g = police("machine", 27 * Q); x0 = 34 * Q
    w = max(large(nom, f), large(role, g)) + x0 + 26 * Q; h = (118 if role else 80) * Q
    im = feuille(int(w), int(h), 9, base=CRAIE); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 14 * Q, h], fill=VERMILLON); d.rectangle([14 * Q, 0, 19 * Q, h], fill=SAFRAN)
    d.text((x0, 40 * Q), nom, font=f, fill=SOMBRE, anchor="lm")
    if role:
        d.text((x0, 92 * Q), role, font=g, fill=LAGUNE, anchor="lm")
    n = max(len(nom), len(role))
    pas = [x0 + max(large(nom[:i], f), large(role[:i], g)) + 4 for i in range(n)] + [w]
    return im, pas


def noeud(nom, role, im, c):
    l = c + 30; h = c + (104 if role else 78)
    p = feuille(int(l * Q), int(h * Q), len(nom)); d = ImageDraw.Draw(p); k = int(c * Q)
    if im is not None:
        p.paste(ImageOps.fit(im, (k, k), Image.LANCZOS, centering=(.5, .3)), (int(15 * Q), int(15 * Q)))
    else:
        d.rectangle([15 * Q, 15 * Q, 15 * Q + k, 15 * Q + k], fill=LAGUNE)
        ini = "".join(x[0] for x in nom.split() if x[0].isalnum())[:2].upper()
        d.text(((15 + c / 2) * Q, (15 + c / 2) * Q), ini, font=police("titre", c * .48 * Q), fill=CRAIE, anchor="mm")
    f, ls, _ = ajuster(nom, "titre", 34 * Q, (l - 20) * Q, 1, 15); d.text((l * Q / 2, (c + 42) * Q), ls[0], font=f, fill=ENCRE, anchor="mm")
    if role:
        f, ls, _ = ajuster(role, "machine", 23 * Q, (l - 20) * Q, 1, 13); d.text((l * Q / 2, (c + 80) * Q), ls[0], font=f, fill=LAGUNE, anchor="mm")
    return p, (l, h)


# ---------------------------------------------------------------- cartes
@functools.lru_cache(1)
def pays():
    with open(os.path.join(RESSOURCES, "cartes", "pays.json"), encoding="utf8") as f:
        return json.load(f)


def trouver_pays(nom):
    s = simplifier(nom)
    for p in pays():
        if nom.upper() == p["iso"] or s in (simplifier(p["nom"]), simplifier(p["en"])):
            return p
    return None


class Carte:
    def __init__(self, maxi, points, cadre=None, surligner=()):
        L, H = maxi; self.l, self.h = min(L, 1300), min(H, 780 if L > H else 1000)
        self.b = 20; zl, zh = self.l - 40, self.h - 40
        hl = [trouver_pays(x) for x in surligner]; self.inconnus = [x for x, y in zip(surligner, hl) if not y]
        hl = [x for x in hl if x]
        if cadre:
            x0, y0, x1, y1 = cadre
        else:
            pts = [(p["lon"], p["lat"]) for p in points]
            if not pts:
                for p in hl:
                    g = max(p["p"], key=len); pts += list(zip(g[::2], g[1::2]))
            if not pts:
                pts = [(-18, -35), (52, 38)]
            xs, ys = zip(*pts); x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            m = max((x1 - x0) * .24, (y1 - y0) * .3, 3.2); x0 -= m; x1 += m; y0 -= m; y1 += m
        c = np.cos(np.radians((y0 + y1) / 2)); self.k = min(zl / ((x1 - x0) * c), zh / (y1 - y0))
        self.c, self.cx, self.cy = c, (x0 + x1) / 2, (y0 + y1) / 2
        W, T = int(self.l * Q), int(self.h * Q)
        a = np.array(grain(W, T, 12, 7, base=MER))
        terre = np.array(grain(W, T, 13, 10, base=TERRE))
        masque = np.zeros((T, W), np.uint8); trait = np.zeros((T, W), np.uint8); sur = np.zeros((T, W), np.uint8); cont = np.zeros((T, W), np.uint8)
        noms = []
        for p in pays():
            for g in p["p"]:
                q = np.array([self.xy(x, y) for x, y in zip(g[::2], g[1::2])]) * Q
                if q[:, 0].max() < 0 or q[:, 0].min() > W or q[:, 1].max() < 0 or q[:, 1].min() > T or np.ptp(q[:, 0]) > 300 * self.k * c * Q:
                    continue
                r = [np.round(q * 8).astype(np.int32)]
                cv2.fillPoly(masque, r, 255, cv2.LINE_AA, 3); cv2.polylines(trait, r, True, 255, 2, cv2.LINE_AA, 3)
                if p in hl:
                    cv2.fillPoly(sur, r, 255, cv2.LINE_AA, 3); cv2.polylines(cont, r, True, 255, 7, cv2.LINE_AA, 3)
                if g is max(p["p"], key=len):
                    m = cv2.moments(q.astype(np.float32).reshape(-1, 1, 2)); aire = abs(m["m00"])
                    if aire > 1:
                        noms.append((aire, m["m10"] / m["m00"], m["m01"] / m["m00"], p["nom"], np.ptp(q[:, 0])))
        rive = cv2.GaussianBlur(masque, (0, 0), 12)[..., None] / 255
        a = a * (1 - .22 * rive)
        k = masque[..., None] / 255; a = a * (1 - k) + terre * k
        k = trait[..., None] / 255 * .55; a = a * (1 - k) + np.array(LAGUNE if SOMBRE_FOND else [120, 100, 72]) * k
        im = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(im)
        for aire, x, y, n, large_px in sorted(noms, reverse=True)[:14]:
            t = min(30, 16 + aire ** .5 / 28) * Q; f = police("machine", t)
            if large(n, f) < large_px * .95 and 60 < x < W - 60 and 50 < y < T - 50:
                d.text((x, y), n, font=f, fill=(120, 146, 190) if SOMBRE_FOND else (140, 122, 92), anchor="mm")
        p = feuille(W, T, 14); e = int(self.b * Q); p.paste(im.crop((e, e, W - e, T - e)), (e, e))
        ImageDraw.Draw(p).rectangle([e, e, W - e, T - e], outline=LAGUNE, width=4)
        self.image = p; self.calque = None
        if hl:
            o = np.zeros((T, W, 4), np.uint8); o[..., :3] = SAFRAN; o[..., 3] = np.maximum((sur * .5).astype(np.uint8), (cont * .95).astype(np.uint8))
            o[cont > 90, :3] = VERMILLON
            o[:e] = o[-e:] = 0; o[:, :e] = o[:, -e:] = 0; self.calque = Image.fromarray(o)

    def xy(self, lon, lat):
        return self.l / 2 + (lon - self.cx) * self.c * self.k, self.h / 2 - (lat - self.cy) * self.k
