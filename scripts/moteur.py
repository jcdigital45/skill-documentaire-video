"""DocumentaireFlow - moteur : un grand tableau d'enquête, une caméra qui ne coupe jamais.

  python moteur.py projet.json                rendu complet (reprend où il s'était arrêté)
  python moteur.py projet.json --image 12.5   une seule image, à 12,5 s
  --brouillon : accepte les images manquantes     --temps-max 240 : s'arrête proprement après 240 s
"""
import argparse, functools, hashlib, json, math, os, random, re, subprocess, sys, time
from multiprocessing import get_context
import cv2
import numpy as np
import dessin as D
import styles
from dessin import BGR, Q
from outils import Projet, barre, chercher_suite, ffmpeg, lancer, mots_de, simplifier

cv2.setNumThreads(1)                         # indispensable : sinon les processus de rendu se bloquent
AVANT, APRES = 0.2, 2.6                       # silence avant la voix, sortie après la voix
VOL = 0.95                                    # durée d'un déplacement de caméra
TYPES = ("photo", "document", "date", "compteur", "citation", "carte", "reseau", "duo", "titre")
MARQUES = ("cercle", "souligne", "fleche", "tampon", "etiquette", "vignette", "zoom")


def doux(x):
    x = min(1.0, max(0.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


def rebond(x):
    x = min(1.0, max(0.0, x)); return 1 + 2.1 * (x - 1) ** 3 + 1.1 * (x - 1) ** 2


def aff(sx, sy, tx, ty, r=0.0):
    c, s = math.cos(r), math.sin(r)
    return np.array([[sx * c, -sy * s, tx], [sx * s, sy * c, ty], [0, 0, 1.0]])


def incline(lacet, tangage, f=2300.0):
    a, b = lacet, tangage
    R = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]) @ \
        np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    return np.array([[R[0, 0], R[0, 1], 0], [R[1, 0], R[1, 1], 0], [R[2, 0] / f, R[2, 1] / f, 1]])


def projeter(H, pts):
    p = np.asarray(pts, float); q = np.c_[p, np.ones(len(p))] @ H.T
    return q[:, :2] / q[:, 2:]


def poser(img, sp, H, op=1.0, ombre=False):
    """Compose un élément (BGRA prémultiplié, ou masque d'ombre) avec une perspective."""
    h, l = sp.shape[:2]; c = projeter(H, [(0, 0), (l, 0), (l, h), (0, h)])
    x0, y0 = np.floor(c.min(0)).astype(int) - 1; x1, y1 = np.ceil(c.max(0)).astype(int) + 2
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, img.shape[1]), min(y1, img.shape[0])
    if x1 - x0 < 2 or y1 - y0 < 2 or op < .01:
        return
    G = aff(1, 1, -x0, -y0) @ H
    w = cv2.warpPerspective(sp, G, (int(x1 - x0), int(y1 - y0)), flags=cv2.INTER_LINEAR)
    if op < .995:
        w = cv2.convertScaleAbs(w, alpha=op)
    zone = img[y0:y1, x0:x1]
    inv = cv2.cvtColor(cv2.bitwise_not(w if ombre else cv2.extractChannel(w, 3)), cv2.COLOR_GRAY2BGR)
    r = cv2.multiply(zone, inv, scale=1 / 255)
    zone[:] = r if ombre else cv2.add(r, cv2.cvtColor(w, cv2.COLOR_BGRA2BGR))


class Element:
    """Un objet posé sur un plan : centre (x, y) en unités écran, instant d'arrivée, animation."""
    def __init__(self, im, x, y, t, anim="pose", rot=0.0, ombre=True, pas=None, pointe=False):
        self.sp = D.sprite(im) if not isinstance(im, np.ndarray) else im
        self.x, self.y, self.t, self.anim, self.rot, self.pas, self.pointe = x, y, t, anim, rot, pas, pointe
        self.om = D.ombre(self.sp) if ombre else None
        self.l, self.h = self.sp.shape[1] / Q, self.sp.shape[0] / Q

    def rendre(self, img, H, t):
        dt = t - self.t
        if dt < 0:
            return
        k, op, dy, rot, sp = 1.0, 1.0, 0.0, self.rot, self.sp
        if self.anim == "tampon":
            x = min(1, dt / .16); k = 1 + 1.1 * (1 - x) ** 2; op = min(1, dt / .1)
            if .16 < dt < .4:
                rot += .02 * math.sin(dt * 70) * (1 - (dt - .16) / .24)
        elif self.anim == "pose":
            k = .6 + .4 * rebond(dt / .38); op = min(1, dt / .14)
        elif self.anim == "fondu":
            op = doux(dt / .5)
        elif self.anim == "mot":
            op = doux(dt / .22); dy = 14 * (1 - doux(dt / .3))
        elif self.anim == "frappe":
            op = min(1, dt / .1); n = int(dt * 34)
            if n < len(self.pas):
                sp = sp[:, :max(8, int(self.pas[n]))]
        M = H @ aff(k, k, self.x, self.y + dy, rot) @ aff(1 / Q, 1 / Q, -self.l / 2, -self.h / 2)
        if self.om is not None and self.anim != "frappe":
            poser(img, self.om, H @ aff(k, k, self.x + 5, self.y + dy + 9, rot) @ aff(4 / Q, 4 / Q, -self.l / 2 - 56 / Q, -self.h / 2 - 56 / Q), .5 * op, True)
        poser(img, sp, M, op)


def ligne(img, pts, couleur, ep, alpha=1.0):
    p = np.round(np.asarray(pts) * 8).astype(np.int32)
    if alpha >= .99:
        cv2.polylines(img, [p], False, couleur, max(1, int(round(ep))), cv2.LINE_AA, 3); return
    x0, y0 = np.maximum((p.min(0) / 8 - ep - 2).astype(int), 0); x1 = min(img.shape[1], int(p[:, 0].max() / 8 + ep + 3)); y1 = min(img.shape[0], int(p[:, 1].max() / 8 + ep + 3))
    if x1 <= x0 or y1 <= y0:
        return
    z = img[y0:y1, x0:x1]; c = z.copy()
    cv2.polylines(c, [p - np.array([x0, y0], np.int32) * 8], False, couleur, max(1, int(round(ep))), cv2.LINE_AA, 3)
    z[:] = cv2.addWeighted(c, alpha, z, 1 - alpha, 0)


def fil(a, b, mou=.1, n=40):
    a, b = np.array(a, float), np.array(b, float); m = (a + b) / 2 + np.array([0, np.linalg.norm(b - a) * mou])
    u = np.linspace(0, 1, n)[:, None]
    return (1 - u) ** 2 * a + 2 * u * (1 - u) * m + u * u * b


def tracer_fil(img, H, pts, frac, ep, z):
    n = max(2, int(math.ceil(len(pts) * frac)))
    if frac <= 0:
        return
    p = projeter(H, pts[:n]); e = max(1.5, ep * z)
    if p[:, 0].max() < 0 or p[:, 1].max() < 0 or p[:, 0].min() > img.shape[1] or p[:, 1].min() > img.shape[0]:
        return
    ligne(img, p + [3 * z, 9 * z], (8, 12, 14), e * 1.2, .45); bas, haut = D.FIL
    if D.TRAIT == "lueur":
        ligne(img, p, BGR(haut), e * 4, .16); ligne(img, p, BGR(haut), e * 2, .3); ligne(img, p, BGR((225, 250, 255)), e * .5)
    elif D.TRAIT == "tirets":
        for k in range(0, len(p) - 2, 4):
            ligne(img, p[k:k + 3], BGR(haut), e * .95)
    else:
        ligne(img, p, BGR(bas), e * 1.25); ligne(img, p - [0, e * .18], BGR(haut), e * .6)


class Plan:
    pass


class Film:
    def __init__(self, pr):
        self.pr = pr; self.L, self.H, self.ips = pr.L, pr.H, pr.ips
        cal = pr.charger("calage.json") or sys.exit("Lance d'abord calage.py.")
        if len(cal["plans"]) != len(pr.plans):
            sys.exit("Le projet a changé depuis le calage : relance calage.py.")
        self.mots = [[(m, a + AVANT, b + AVANT) for m, a, b in p] for p in cal["plans"]]
        self.duree = cal["duree"] + AVANT + APRES; self.fin_voix = cal["duree"] + AVANT
        self.style, self.S = styles.choisir(pr); self.graine = styles.graine(pr)
        self.alertes, self.manquantes, self.sons, self.plans = [], [], [], []
        self.portrait = self.H > self.L
        self.maxi = (940, 1120) if self.portrait else (1420, 790)
        self.epingle = D.epingle()
        for i, d in enumerate(pr.plans):
            self.plans.append(self.plan(i, d))
        self.placer(); self.decor(); self.legendes()
        self.vignette = self.lumiere()

    # ------------------------------------------------------------ temps
    def instant(self, i, mot, defaut=.5):
        """Début du mot (ou de l'expression) dans la phrase du plan."""
        ms = self.mots[i]
        if mot:
            r = chercher_suite([m[0] for m in ms], str(mot))
            if r:
                return ms[r[0]][1]
            self.alertes.append(f"Plan {i + 1} : le mot « {mot} » n'est pas dans la phrase.")
        return ms[0][1] + (ms[-1][2] - ms[0][1]) * defaut

    def image(self, nom, i):
        ch = self.pr.fichier(nom) if nom else None
        if not ch or not os.path.exists(ch):
            self.manquantes.append(f"Plan {i + 1} : {nom or 'aucun fichier indiqué'}")
        return D.ouvrir(ch, nom or "aucun fichier indiqué")

    def depart(self, i):
        """La caméra quitte un plan quand sa phrase et sa dernière marque sont finies."""
        A = self.plans[i - 1]; t0 = self.mots[i][0][1]
        return min(t0 + .2, max(t0 - .75, A.t1 + .05, A.reperes[-1] + .45))

    # ------------------------------------------------------------ construction d'un plan
    def plan(self, i, d):
        ty = d.get("type", "photo")
        if ty not in TYPES:
            sys.exit(f"Plan {i + 1} : type « {ty} » inconnu. Choix : {', '.join(TYPES)}")
        P = Plan(); P.i, P.d, P.ty = i, d, ty; P.elements, P.traits, P.fils = [], [], []
        P.plein = False; P.nombre = None; P.trajet = None; P.doc = None; P.base = None; P.calque = None
        ms = self.mots[i]; P.t0, P.t1 = ms[0][1], ms[-1][2]
        P.arrive = self.depart(i) + .25 if i else -9.0
        L, H = self.maxi; tr = d.get("traitement", self.pr.d.get("traitement")); g = i * 7 + 1 + self.graine % 997
        if ty == "photo" or (ty == "document" and d.get("image")):
            im = D.etalonner(self.image(d.get("image"), i), tr if ty == "photo" else "naturel")
            if d.get("plein_ecran"):
                P.plein = True; k = 1400 / max(self.L, self.H)
                P.base, P.zone = D.plein(im, (self.L * k, self.H * k), d.get("source") == "ia")
                if d.get("legende"):
                    e, pas = D.etiquette(d["legende"]); P.elements.append(Element(e, self.L * k * .07 + e.width / Q / 2, self.H * k * .14, self.mots[i][0][1] + .3, "frappe", pas=pas))
            else:
                P.base, P.zone = D.photo(im, (L, H), d.get("legende", ""), d.get("source") == "ia", g)
        elif ty == "document":
            P.base, P.zone, P.doc = D.document(d.get("texte", ""), d.get("entete", ""), (L, H), g)
        elif ty in ("date", "compteur"):
            l, h = (min(L, 1120), 600); P.base = D.panneau(l, h, g); P.zone = (0, 0, l, h)
            val = float(str(d.get("valeur", 0)).replace(" ", "").replace(",", "."))
            fin = max(self.instant(i, d.get("mot"), .2) + .1, P.arrive + 1.0); t = max(P.arrive + .3, fin - 1.5)
            ph = d.get("phrase", ""); annee = str(int(val))
            if ty == "compteur" and val == int(val) and 1000 <= val < 2100 and re.search(r"(?i)\b(en|année|depuis|avant|après|dès|janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+" + annee + r"\b", ph):
                ty = P.ty = "date"                     # une année ne prend pas d'espace
            P.nombre = dict(v=val, t=t, dep=d.get("depart", val - 40 if ty == "date" else 0), date=ty == "date", dec=0 if val == int(val) else 1,
                            av=d.get("avant", ""), ap=d.get("apres", ""), l=l, h=h, y=h * (.45 if d.get("legende") else .5), dur=fin - t)
            if d.get("legende"):
                f, ls, ta = D.ajuster(d["legende"], "machine", 46 * Q, (l - 130) * Q, 2)
                for k, x in enumerate(ls):
                    P.elements.append(Element(D.texte_simple(x, "machine", ta / Q, D.LAGUNE), l / 2, h * .76 + k * ta / Q * 1.2, fin - .1 + k * .12, "mot", ombre=False))
            self.sons += [(t, "tic", P.nombre["dur"]), (fin - .05, "papier", 0)]
        elif ty == "citation":
            self.citation(P, d, L, H, g)
        elif ty == "carte":
            self.carte(P, d, L, H, i)
        elif ty == "titre":
            P.base = D.titre(d.get("texte", self.pr.d.get("titre", "")), d.get("sous_titre", ""), (L, H), g)
            P.zone = (0, 0, P.base.width / Q, P.base.height / Q)
        elif ty == "reseau":
            self.reseau(P, d, L, H, i)
        elif ty == "duo":
            self.duo(P, d, L, H, i, tr)
        P.l, P.h = (P.base.width / Q, P.base.height / Q) if P.base is not None else P.dim
        if P.base is not None:
            P.sp = D.sprite(P.base); P.om = D.ombre(P.sp); P.base = True
        n = len(d.get("marques", []))
        for k, m in enumerate(d.get("marques", [])):
            self.marque(P, m, (k + 1) / (n + 1))
        if i:
            self.sons.append((P.arrive - .1, "passage", 0)); self.sons.append((P.arrive + .42, "papier", 0))
        P.reperes = sorted([P.t0] + [e.t + (len(e.pas) / 34 - .3 if e.pas else 0) for e in P.elements] + [x["t"] for x in P.traits] + [x[1] for x in P.fils] + ([P.nombre["t"] + P.nombre["dur"] - .1] if P.nombre else []))
        return P

    def citation(self, P, d, L, H, g):
        l = min(L, 1240); ta = 76
        while True:
            f = D.police("titre", ta * Q); ls = D.lignes(d.get("texte", ""), f, (l - 190) * Q)
            h = 190 + len(ls) * ta * 1.42 + (90 if d.get("auteur") else 0)
            if h <= H or ta < 30:
                break
            ta *= .93
        h = max(h, 420); P.base = D.feuille(int(l * Q), int(h * Q), g); dr = D.ImageDraw.Draw(P.base); P.zone = (0, 0, l, h)
        D.tissage(dr, 0, 0, l * Q, 24 * Q)
        dr.text((64 * Q, 30 * Q), "“", font=D.police("titre", 190 * Q), fill=D.SAFRAN)
        ms = self.mots[P.i]; n = [simplifier(m[0]) for m in ms]; c = [simplifier(x) for x in mots_de(d.get("texte", ""))]
        dep = next((k for k in range(len(n) - len(c) + 1) if n[k:k + len(c)] == c), None); P.cite = [simplifier(x) for x in n] == c
        y = 150 + ta * .7; q = 0
        for x in ls:
            px = 110
            for w in mots_de(x):
                t = ms[dep + q][1] if dep is not None else P.t0 + (P.t1 - P.t0) * .8 * q / max(1, len(c))
                lw = D.large(w, f) / Q
                P.elements.append(Element(D.texte_simple(w, "titre", ta, D.ENCRE), px + lw / 2, y, t, "mot", ombre=False))
                px += lw + D.large(" ", f) / Q; q += 1
            y += ta * 1.42
        if d.get("auteur"):
            e = D.texte_simple("— " + d["auteur"], "main", 50, D.VERMILLON)
            P.elements.append(Element(e, l - 80 - e.width / Q / 2, h - 66, min(P.t1 - .2, P.elements[-1].t + .35), "mot", ombre=False))

    def carte(self, P, d, L, H, i):
        pts = d.get("points", []); sur = d.get("pays", []); C = D.Carte((L, H), pts, d.get("cadre"), sur)
        for x in C.inconnus:
            self.alertes.append(f"Plan {i + 1} : pays « {x} » introuvable sur la carte.")
        P.base, P.zone = C.image, (0, 0, C.l, C.h)
        if C.calque is not None:
            P.elements.append(Element(C.calque, C.l / 2, C.h / 2, self.instant(i, d.get("mot_pays"), .12), "fondu", ombre=False))
        pos = [C.xy(p["lon"], p["lat"]) for p in pts]; pris = [(x - 24, y - 24, x + 24, y + 24) for x, y in pos]
        ts = [self.instant(i, p.get("mot"), (k + .4) / (len(pts) + .5)) for k, p in enumerate(pts)]
        route = np.array([])
        if d.get("trajet") and len(pts) > 1:
            segs = [fil(a, b, -.13, 46) for a, b in zip(pos, pos[1:])]; route = np.vstack(segs)
            P.trajet = dict(segs=segs, t=[(max(ts[k], ts[k + 1] - 1.0), max(ts[k] + .4, ts[k + 1])) for k in range(len(pos) - 1)])
            self.sons += [(a, "crayon", b - a) for a, b in P.trajet["t"]]
        for p, (x, y), t in zip(pts, pos, ts):
            rond = D.Image.new("RGBA", (int(34 * Q), int(34 * Q))); k = rond.width
            D.ImageDraw.Draw(rond).ellipse([2, 2, k - 3, k - 3], fill=D.VERMILLON, outline=D.CRAIE, width=int(5 * Q))
            P.elements.append(Element(rond, x, y, t, "pose")); self.sons.append((t, "tic", .05))
            if not p.get("nom"):
                continue
            e, pas = D.etiquette(p["nom"], p.get("note", "")); l, h = e.width / Q, e.height / Q; best = None
            for dx, dy in ((l / 2 + 30, 0), (-l / 2 - 30, 0), (0, -h / 2 - 32), (0, h / 2 + 32), (l / 2 + 20, -h / 2 - 22), (-l / 2 - 20, -h / 2 - 22), (l / 2 + 20, h / 2 + 22), (-l / 2 - 20, h / 2 + 22)):
                r = (x + dx - l / 2, y + dy - h / 2, x + dx + l / 2, y + dy + h / 2)
                c = sum(max(0, min(r[2], b[2]) - max(r[0], b[0])) * max(0, min(r[3], b[3]) - max(r[1], b[1])) for b in pris)
                c += 4000 * (max(0, 26 - r[0]) + max(0, 26 - r[1]) + max(0, r[2] - C.l + 26) + max(0, r[3] - C.h + 26))
                if len(route):
                    c += 60 * np.sum((route[:, 0] > r[0]) & (route[:, 0] < r[2]) & (route[:, 1] > r[1]) & (route[:, 1] < r[3]))
                if best is None or c < best[0] - 1:
                    best = (c, r)
            r = best[1]; pris.append(r); P.elements.append(Element(e, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, t + .12, "frappe", pas=pas))

    def reseau(self, P, d, L, H, i):
        P.dim = (L, H); P.zone = (0, 0, L, H); ns = d.get("noeuds", []); c = d.get("centre", {})
        fich = lambda n: D.etalonner(self.image(n["image"], i), self.pr.d.get("traitement")) if n.get("image") else None
        im, (l0, h0) = D.noeud(c.get("nom", "?"), c.get("role", ""), fich(c), 300); n = len(ns)
        if n > 6:
            self.alertes.append(f"Plan {i + 1} : trop de personnes dans le réseau, elles vont se chevaucher.")
        fils = []
        for k, x in enumerate(ns):
            cote, rang = k % 2, k // 2; rangs = (n + 1 - cote) // 2; u = (rang + .5) / rangs; s = 1 if cote else -1
            px, py = (L * u, H / 2 + s * (H / 2 - 160)) if self.portrait else (L / 2 + s * (L / 2 - 160), H * u)
            t = self.instant(i, x.get("mot"), (k + .6) / (n + .6)); e, _ = D.noeud(x.get("nom", "?"), x.get("role", ""), fich(x), 230 if n < 5 else 150 if not self.portrait else 200)
            fils.append((Element(e, px, py, t, "pose", rot=.035 * (-1) ** k, pointe=True), t)); self.sons += [(t, "papier", 0)]
        P.elements = [e for e, _ in fils] + [Element(im, L / 2, H / 2, P.arrive + .35, "pose", pointe=True)]
        P.fils = [(fil((L / 2, H / 2 - h0 / 2 + 12), (e.x, e.y - e.h / 2 + 10), .06), t, .4) for e, t in fils]

    def duo(self, P, d, L, H, i, tr):
        P.dim = (L, H); P.zone = (0, 0, L, H); els = []
        for k, x in enumerate((d.get("gauche", {}), d.get("droite", {}))):
            m = (L * .86, H * .47) if self.portrait else (L * .475, H * .86)
            im, _ = D.photo(D.etalonner(self.image(x.get("image"), i), tr), m, x.get("legende", ""), x.get("source") == "ia", i + k)
            t = P.arrive + .35 if k == 0 else self.instant(i, x.get("mot"), .45); s = -1 if k == 0 else 1
            px, py = (L / 2 + s * 30, H / 2 + s * H * .255) if self.portrait else (L / 2 + s * L * .255, H / 2 + s * 14)
            els.append(Element(im, px, py, t, "pose", rot=.03 * s, pointe=True)); self.sons.append((t, "papier", 0))
        P.elements = els; a, b = els
        P.fils = [(fil((a.x, a.y - a.h / 2 + 14), (b.x, b.y - b.h / 2 + 14), .07), b.t + .15, .6)]

    def marque(self, P, m, defaut):
        ty = m.get("type")
        if ty not in MARQUES:
            sys.exit(f"Plan {P.i + 1} : marque « {ty} » inconnue. Choix : {', '.join(MARQUES)}")
        t = self.instant(P.i, m.get("mot"), defaut); zx, zy, zl, zh = P.zone; c = m.get("cible"); rects = None
        if isinstance(c, str):
            rects = D.trouver_extrait(P.doc or [], c)
            if not rects:
                self.alertes.append(f"Plan {P.i + 1} : l'extrait « {c} » n'est pas dans le document."); c = None
        elif c:
            c = list(c) + [0, 0]; rects = [[zx + c[0] * zl, zy + c[1] * zh, c[2] * zl, c[3] * zh]]
        r = rects or [[zx + zl * .3, zy + zh * .3, zl * .4, zh * .4]]
        x0, y0 = min(a[0] for a in r), min(a[1] for a in r); x1, y1 = max(a[0] + a[2] for a in r), max(a[1] + a[3] for a in r)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; g = random.Random(P.i * 31 + int(t * 100))
        if ty == "cercle":
            a0 = g.uniform(-2.6, -2.1); u = np.linspace(0, 1, 90); a = a0 + u * 2 * math.pi * 1.1
            rx, ry = max(34, (x1 - x0) / 2 * 1.18 + 14), max(34, (y1 - y0) / 2 * 1.2 + 14); w = 1 + .045 * np.sin(a * 2 + 1) + .05 * (u - .5)
            P.traits.append(dict(t=t, dur=.5, pts=np.c_[cx + rx * w * np.cos(a), cy + ry * w * np.sin(a)], lueur=True)); self.sons.append((t, "crayon", .5))
        elif ty == "fleche":
            s = 1 if cx < zx + zl / 2 else -1; dep = (cx + s * zl * .3, cy + (-1 if cy > zy + zh / 2 else 1) * zh * .28); arr = (x1 + 14 if s > 0 else x0 - 14, cy)
            p = fil(dep, arr, .16, 50); v = p[-1] - p[-6]; an = math.atan2(v[1], v[0])
            P.traits.append(dict(t=t, dur=.4, pts=p, lueur=False))
            for q in (2.55, -2.55):
                P.traits.append(dict(t=t + .4, dur=.1, pts=np.linspace(p[-1], p[-1] + 40 * np.array([math.cos(an + q), math.sin(an + q)]), 6), lueur=False))
            self.sons.append((t, "crayon", .4))
        elif ty == "souligne":
            P.traits.append(dict(t=t, dur=.28 * len(r) + .2, rects=r, lueur=False)); self.sons.append((t, "crayon", .4))
        elif ty == "tampon":
            e = D.tampon(m.get("texte", "CLASSÉ")); l = min(1.0, zl * .62 / (e.width / Q))
            if l < 1:
                e = e.resize((int(e.width * l), int(e.height * l)), D.Image.LANCZOS)
            px, py = (cx, cy) if c else (zx + zl * .7, zy + zh * .76)
            P.elements.append(Element(e, px, py, t, "tampon", ombre=False)); self.sons.append((t + .12, "tampon", 0))
        elif ty == "etiquette":
            e, pas = D.etiquette(m.get("texte", ""), m.get("note", "")); l = e.width / Q
            px, py = (cx, cy) if c else (zx + min(zl * .06, 60) + l / 2 - 40, zy + zh - 70)
            P.elements.append(Element(e, px, py, t, "frappe", pas=pas)); self.sons.append((t, "frappe", min(1.2, len(pas) / 34)))
        elif ty == "vignette":
            im, _ = D.photo(D.etalonner(self.image(m.get("image"), P.i), m.get("traitement", self.pr.d.get("traitement"))), (zl * .4, zh * .46), m.get("legende", ""), m.get("source") == "ia", P.i + 50)
            px, py = (cx, cy) if c else (zx + zl * .83, zy + zh * .24)
            P.elements.append(Element(im, px, py, t, "pose", rot=g.uniform(.03, .07), pointe=True)); self.sons.append((t, "papier", 0))
        if ty in ("tampon", "etiquette", "vignette"):     # jamais coupé par le bord de l'écran
            e = P.elements[-1]; dx, dy = min(e.l / 2, zl / 2) - 12, min(e.h / 2, zh / 2) - 12
            e.x = min(max(e.x, zx + dx), zx + zl - dx); e.y = min(max(e.y, zy + dy), zy + zh - dy)
        if ty == "zoom" or m.get("zoom"):
            P.zooms = getattr(P, "zooms", []) + [(t - .1, cx, cy, min(2.2, float(m.get("zoom", 1.5))))]
            if ty == "zoom":
                P.traits.append(dict(t=t, dur=0, pts=None)); self.sons.append((t - .1, "passage", 0))

    # ------------------------------------------------------------ disposition sur le tableau
    def placer(self):
        voie = self.pr.d.get("parcours", self.S["parcours"])
        if voie not in styles.PARCOURS:
            sys.exit(f"Parcours « {voie} » inconnu. Choix : {', '.join(styles.PARCOURS)}")
        vertical = self.vertical = self.portrait or voie == "descente"
        for P in self.plans:
            g = random.Random(P.i + 11 + self.graine); i = P.i; A = self.plans[i - 1] if i else None
            if not i:
                P.x = P.y = 0.0
            elif vertical:
                cote = {"zigzag": 1 if i % 2 else -1, "descente": math.sin(i * 1.9)}.get(voie, math.sin(i * .9))
                P.x, P.y = cote * (150 if self.portrait else 420) + g.uniform(-40, 40), A.y + (A.h + P.h) / 2 + (430 if self.portrait else 260)
            else:
                vise = {"zigzag": [0, 330, -120, 260, -300][(i + self.graine) % 5], "escalier": i * 430.0, "vague": 420 * math.sin(i * .95)}.get(voie, 0) + g.uniform(-40, 40)
                P.x, P.y = A.x + (A.l + P.l) / 2 + 300, vise
            P.rot = 0.0 if P.ty in ("reseau", "duo") else g.choice((-1, 1)) * g.uniform(.012, .034)
            if P.plein:
                P.rot = 0.0
            k = 1.04 * self.L / P.l if P.plein else min((.9 if self.portrait else .78) * self.L / P.l, (.62 if self.portrait else .74) * self.H / P.h, 1.12)
            P.z = k; P.zooms = sorted(getattr(P, "zooms", []))
            if P.ty == "document":                    # un texte zoomé reste entier en largeur
                P.zooms = [(t, x, y, max(1.0, min(q, .97 * self.L / (P.l * k)))) for t, x, y, q in P.zooms]
                P.zooms = [(t, P.l / 2, y, q) for t, x, y, q in P.zooms]
            a, b = math.cos(P.rot), math.sin(P.rot); pos = lambda u, v: (P.x + a * u - b * v, P.y + b * u + a * v)
            if P.ty in ("reseau", "duo"):             # le fil rejoint les épingles déjà posées
                e, s = (P.elements[-1],) * 2 if P.ty == "reseau" else P.elements[:2]
                P.entree, P.sortie = (pos(q.x - P.l / 2, q.y - q.h / 2 + 13 - P.h / 2) for q in (e, s))
            elif vertical:
                P.entree, P.sortie = pos(0, -P.h / 2 + 14), pos(P.l / 2 - 20, P.h / 2 - 16)
            else:
                P.entree, P.sortie = pos(-P.l / 2 + 18, -P.h / 2 + 16), pos(P.l / 2 - 18, -P.h / 2 + 16)
        self.liens = [fil(a.sortie, b.entree, .07, 60) for a, b in zip(self.plans, self.plans[1:])]

    def decor(self):
        """Texture du tableau (répétable) et papiers oubliés autour des cartes."""
        n = 1536; r = np.random.default_rng(21 + self.graine); T = D.TEXTURE
        flou = lambda s: cv2.GaussianBlur(np.tile(r.normal(0, 1, (n, n)).astype(np.float32), (3, 3))[n - 256:2 * n + 256, n - 256:2 * n + 256], (0, 0), s)[256:-256, 256:-256]
        base = np.array(BGR(self.S["FOND"]), np.float32)
        if T == "liege":
            b = r.normal(0, 1, (n, n)) * 5 + flou(1.6) * 62 + flou(5) * 95 + flou(70) * 200; t = base + b[..., None] * np.array([.8, .95, 1])
            t[flou(2.6) * 9.2 > 1.9] *= .62; t[flou(2.2) * 7.8 > 2.0] *= 1.16
        elif T in ("registre", "colonnes", "circuit"):
            t = base + (r.normal(0, 1, (n, n)) * 2.2 + flou(70) * (120 if T != "circuit" else 60))[..., None]
        else:
            t = base + (r.normal(0, 1, (n, n)).astype(np.float32) * 2.6 + flou(1.5) * 14 + flou(60) * 260)[..., None] * np.array([1, 1, .9])
        t = np.clip(t, 0, 255).astype(np.uint8); g = random.Random(7)
        if T == "feutre":
            for k in range(0, n, 192):
                t[k:k + 2] = cv2.add(t[k:k + 2], np.full_like(t[k:k + 2], 11)); t[:, k:k + 2] = cv2.add(t[:, k:k + 2], np.full_like(t[:, k:k + 2], 11))
        elif T == "registre":
            for k in range(0, n, 48):
                t[k:k + 2] = (t[k:k + 2] * np.array([.97, .93, .9])).astype(np.uint8)
            for k in (0, 768):
                t[:, k + 100:k + 103] = (t[:, k + 100:k + 103] * np.array([.82, .78, .95])).astype(np.uint8); t[:, k + 110:k + 112] = (t[:, k + 110:k + 112] * np.array([.82, .78, .95])).astype(np.uint8)
        elif T == "colonnes":                              # faux texte imprimé, volontairement illisible
            c = t.copy()
            for x in range(0, n, 384):
                cv2.line(c, (x, 0), (x, n), (150, 156, 160), 2); y = 24
                while y < n - 20:
                    if g.random() < .07 and y < n - 120:
                        for q in range(2):
                            cv2.rectangle(c, (x + 26, y + q * 34), (x + 26 + g.randint(180, 330), y + q * 34 + 20), (92, 96, 100), -1)
                        y += 92; continue
                    p = x + 26; fin = x + (358 if g.random() < .85 else g.randint(120, 300))
                    while p < fin:
                        w = min(g.randint(12, 58), fin - p); cv2.rectangle(c, (p, y), (p + w, y + 6), (140, 146, 150), -1); p += w + 8
                    y += 17
            t = cv2.addWeighted(c, .42, t, .58, 0)
        elif T == "circuit":
            for k in range(0, n, 64):
                v = 26 if k % 256 == 0 else 9; e = np.array([v, v * .75, v * .25], np.uint8); t[k:k + 1] = cv2.add(t[k:k + 1], np.broadcast_to(e, t[k:k + 1].shape).copy()); t[:, k:k + 1] = cv2.add(t[:, k:k + 1], np.broadcast_to(e, t[:, k:k + 1].shape).copy())
            for _ in range(34):
                x, y = g.randrange(1, 23) * 64, g.randrange(1, 23) * 64; l = g.choice((64, 128, 192)); c = BGR(g.choice((D.LAGUNE, D.LAGUNE, (130, 26, 84)))); cv2.line(t, (x, y), (min(n - 1, x + l), y), c, 2, cv2.LINE_AA); cv2.circle(t, (x, y), 5, c, -1, cv2.LINE_AA)
        elif T == "bogolan":
            c = t.copy(); p = n // 6; w = (150, 190, 214)
            for a in range(6):
                for b in range(6):
                    x, y = a * p, b * p; m = (a * 2 + b * 3) % 5; h = p // 2
                    if m == 0:
                        for q in (32, 62, 92):
                            cv2.polylines(c, [np.array([(x + h, y + h - q), (x + h + q, y + h), (x + h, y + h + q), (x + h - q, y + h)])], True, w, 7, cv2.LINE_AA)
                    elif m == 1:
                        for q in range(5):
                            cv2.polylines(c, [np.array([(x + 24 + k * 34, y + 40 + q * 40 + (22 if k % 2 else 0)) for k in range(7)])], False, w, 7, cv2.LINE_AA)
                    elif m == 2:
                        for k in range(5):
                            for q in range(5):
                                cv2.circle(c, (x + 44 + k * 42, y + 44 + q * 42), 8, w, -1, cv2.LINE_AA)
                    elif m == 3:
                        cv2.line(c, (x + 40, y + 40), (x + p - 40, y + p - 40), w, 9, cv2.LINE_AA); cv2.line(c, (x + p - 40, y + 40), (x + 40, y + p - 40), w, 9, cv2.LINE_AA); cv2.circle(c, (x + h, y + h), 26, w, 7, cv2.LINE_AA)
                    else:
                        for q in range(6):
                            cv2.line(c, (x + 30, y + 34 + q * 37), (x + p - 30, y + 34 + q * 37), w, 7, cv2.LINE_AA)
            t = cv2.addWeighted(c, .2, t, .8, 0)
        self.fond = t; self.papiers = []; modeles = []; clair = sum(self.S["FOND"]) > 380; force = .9 if clair else .62
        def ranger(p, f):
            s = D.sprite(p); s[..., :3] = (s[..., :3] * f).astype(np.uint8); modeles.append((s, D.ombre(s)))
        for k in range(4):
            l, h = [(360, 240), (280, 360), (420, 300), (300, 300)][k]; p = D.feuille(int(l * Q), int(h * Q), 70 + k, base=tuple(int(v * (.8, .74, .86, .78)[k]) for v in D.PAPIER)); d = D.ImageDraw.Draw(p); u = random.Random(k)
            if k % 2:
                D.tissage(d, 24 * Q, 22 * Q, (l - 48) * Q, 14 * Q)
            for y in range(58, h - 24, 30):
                d.line([(26 * Q, y * Q), ((l * u.uniform(.5, .92)) * Q, y * Q)], fill=D.LAGUNE if D.SOMBRE_FOND else (120, 112, 96), width=int(5 * Q))
            ranger(p, force)
        simples = list(modeles); modeles = []; noms = []      # les photos du dossier reviennent en arrière-plan
        for P in self.plans:
            for o in (P.d, P.d.get("gauche"), P.d.get("droite")):
                x = o.get("image") if isinstance(o, dict) else None
                if x and (x, P.i) not in noms and os.path.exists(self.pr.fichier(x)):
                    noms.append((x, P.i))
        noms = noms[:10]; tirages = []
        for x, i in noms:
            ranger(D.photo(D.etalonner(D.ouvrir(self.pr.fichier(x), x), self.pr.d.get("traitement")), (430, 360), "", False, i + 90)[0], force * .95); tirages.append((modeles[-1], i))
        for P in self.plans:
            g = random.Random(P.i + 5 + self.graine); dx, dy = P.l / 2 + 130, P.h / 2 + 110
            if self.portrait:
                places = [(-330, dy + 150), (340, dy + 210), (380, -dy - 60)]
            else:
                places = [(-dx * .62, dy), (dx + 90, dy * .55), (dx * .5, -dy - 20), (-dx - 80, -dy * .5), (dx + 60, -dy * .75)]
            autres = [m for m, i in tirages if i != P.i]; g.shuffle(autres)
            for k, (a, b) in enumerate(places):
                m = autres.pop() if autres and k % 2 == (0 if self.portrait else 1) else simples[g.randrange(4)]
                self.papiers.append((*m, P.x + a + g.uniform(-60, 60), P.y + b + g.uniform(-40, 40), g.uniform(-.2, .2)))
        r = random.Random(3); self.poussieres = [(r.random(), r.random(), r.uniform(5, 17), r.uniform(.12, .3), r.uniform(.6, 1.5)) for _ in range(16 * self.S["poussiere"])]

    def lumiere(self):
        y, x = np.mgrid[0:self.H, 0:self.L].astype(np.float32)
        d = np.sqrt(((x / self.L - .5) / .72) ** 2 + ((y / self.H - .45) / .74) ** 2); v = np.clip(1.06 - d ** 2.2 * self.S["ombre"], .2, 1)
        return np.clip(v[..., None] * np.array(self.S["teinte"]) * 255, 0, 255).astype(np.uint8)

    # ------------------------------------------------------------ sous-titres
    def legendes(self):
        self.blocs = []
        if not self.pr.d.get("sous_titres", self.portrait):
            return
        nmax, cmax = (4, 22) if self.portrait else (8, 44)
        for P, ms in zip(self.plans, self.mots):
            if P.ty == "citation" and P.cite:         # le texte est déjà affiché en grand
                continue
            b = []
            for k, m in enumerate(ms):
                b.append(m)
                if k + 1 == len(ms) or m[0][-1] in ".!?…":
                    self.blocs += self.couper(b, nmax, cmax); b = []

    @staticmethod
    def couper(b, nmax, cmax):
        """Coupe une phrase en blocs équilibrés, de préférence après une virgule."""
        lg = np.cumsum([len(m[0]) + 1 for m in b]); n = max(math.ceil(len(b) / nmax), math.ceil(lg[-1] / cmax)); res = []; a = 0
        for k in range(1, n):
            vise = lg[-1] * k / n
            c = [j for j in range(a + 1, len(b) - (n - k) + 1)]
            j = min(c, key=lambda j: abs(lg[j - 1] - vise) - (6 if b[j - 1][0][-1] in ",;:" else 0) + (4 if len(simplifier(b[j - 1][0])) < 4 else 0)); res.append(b[a:j]); a = j
        return res + [b[a:]]

    @functools.lru_cache(64)
    def bloc(self, k, actif):
        ms = [m[0] for m in self.blocs[k]]; t = 74 if self.portrait else 54
        f, ls, t = D.ajuster(" ".join(ms), "texte", t, self.L * .86, 2); f = D.police("texte", t); pas = t * 1.3
        im = D.Image.new("RGBA", (self.L, int(pas * len(ls) + 40))); d = D.ImageDraw.Draw(im); q = 0; e = D.large(" ", f)
        for n, l in enumerate(ls):
            x = (self.L - D.large(l, f)) / 2; y = 20 + pas * (n + .5)
            for m in mots_de(l):
                d.text((x, y), m, font=f, fill=(255, 196, 40) if q == actif and sum(D.SAFRAN) < 340 else D.SAFRAN if q == actif else D.CRAIE, anchor="lm", stroke_width=int(t * .13), stroke_fill=(12, 16, 18)); x += D.large(m, f) + e; q += 1
        return D.sprite(im)

    # ------------------------------------------------------------ caméra
    def pose(self, P, t):
        dt = max(-2, t - P.t0); x, y = P.x, P.y; z = P.z
        z *= 1 + (.045 if P.plein else .07) * (1 - math.exp(-max(0, dt + 1) / 7)); x += 12 * math.sin(t * .31 + P.i); y += 8 * math.sin(t * .23 + P.i)
        for tz, cx, cy, k in P.zooms:
            e = doux((t - tz) / .9)
            if e > 0:
                c, s = math.cos(P.rot), math.sin(P.rot); u, v = cx - P.l / 2, cy - P.h / 2
                x += (P.x + c * u - s * v - x) * e; y += (P.y + s * u + c * v - y) * e; z += (P.z * k - z) * e
        return x, y, z, -P.rot * .55

    def part_plein(self, t, i):
        """0 : carte légèrement remontée pour les sous-titres. 1 : image plein écran bien centrée."""
        e = doux((t - self.plans[i].arrive + .25) / VOL) if i else 1
        return self.plans[i].plein * e + (self.plans[i - 1].plein * (1 - e) if i else 0)

    def camera(self, t):
        i = 0
        while i + 1 < len(self.plans) and t >= self.plans[i + 1].arrive - .25:
            i += 1
        c = np.array(self.pose(self.plans[i], t))
        if i:
            e = doux((t - self.plans[i].arrive + .25) / VOL)
            if e < 1:
                a = np.array(self.pose(self.plans[i - 1], t)); c = a + (c - a) * e; c[2] *= 1 - self.S["creux"] * math.sin(math.pi * e); c[3] += self.S["roulis"] * math.sin(math.pi * e) * (-1) ** i
        if t < 1.2:
            c[2] *= 1 + .16 * (1 - doux(t / 1.2))
        s = doux((t - self.fin_voix - .25) / 2.1)
        if s > 0:
            c[2] *= 1 - .5 * s
        return c, i

    # ------------------------------------------------------------ une image
    def rendre(self, t):
        (cx, cy, z, r), i = self.camera(t); L, H = self.L, self.H; yc = .5 if not self.blocs else .455 + .045 * self.part_plein(t, i)
        C = aff(z, z, L / 2, H * yc, r) @ aff(1, 1, -cx, -cy)
        n = self.fond.shape[0]; zf = .72 + .28 * z
        F = aff(zf, zf, L / 2, H / 2, r) @ aff(1, 1, -((cx * .82) % n) - n, -((cy * .82) % n) - n)
        img = cv2.warpAffine(self.fond, F[:2], (L, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        R = max(L, H) / z * .75 + 900
        for s, o, x, y, a in self.papiers:
            if abs(x - cx) < R and abs(y - cy) < R:
                l, h = s.shape[1] / Q, s.shape[0] / Q; M = C @ aff(1, 1, x, y, a)
                poser(img, o, M @ aff(4 / Q, 4 / Q, -l / 2 - 40, -h / 2 - 36), .4, True); poser(img, s, M @ aff(1 / Q, 1 / Q, -l / 2, -h / 2))
        vus = [P for P in self.plans if t >= P.arrive + .1 and abs(P.x - cx) < R + P.l / 2 and abs(P.y - cy) < R + P.h / 2]
        for k, f in enumerate(self.liens):
            b = self.plans[k + 1]
            if t > b.arrive - .3 and abs((b.x + self.plans[k].x) / 2 - cx) < R + 1000 and abs((b.y + self.plans[k].y) / 2 - cy) < R + 1000:
                tracer_fil(img, C, f, doux((t - b.arrive + .3) / .95), 6, z)
        for P in vus:
            self.rendre_plan(img, C, P, t, cx, cy, z)
        for P in vus:
            if P.base and not P.plein and t > P.arrive + .45:
                self.punaise(img, C @ aff(1, 1, *P.entree)); self.punaise(img, C @ aff(1, 1, *P.sortie))
        for x, y, ta, op, v in self.poussieres:
            px = (x * L - cx * .35 * v * z + 9 * math.sin(t * v + x * 9)) % (L + 60) - 30; py = (y * H - cy * .35 * v * z - t * 9 * v) % (H + 60) - 30; q = int(ta * 3)
            a, b, c, d = max(0, int(px) - q), max(0, int(py) - q), min(L, int(px) + q), min(H, int(py) + q)
            if c - a > 4 and d - b > 4:
                g = np.exp(-(((np.arange(a, c) - px) / ta) ** 2)); h = np.exp(-(((np.arange(b, d) - py) / ta) ** 2))
                zc = img[b:d, a:c]; zc[:] = cv2.add(zc, cv2.merge([(np.outer(h, g) * 255 * op * k).astype(np.uint8) for k in (.5, .75, .9)]))
        img = cv2.multiply(img, self.vignette, scale=1 / 255)
        self.sous_titre(img, t)
        f = doux((t - self.duree + .75) / .7)
        return cv2.convertScaleAbs(img, alpha=1 - f) if f > 0 else img

    def punaise(self, img, M):
        s = self.epingle
        if s is not None:
            poser(img, s, M @ aff(1 / Q, 1 / Q, -s.shape[1] / 2 / Q, -s.shape[0] / 2 / Q))

    def rendre_plan(self, img, C, P, t, cx, cy, z):
        e = (t - P.arrive - .1) / .42; pose = 1 + .28 * (1 - doux(e)); op = min(1, max(0, e * 3))
        g = lambda v: max(-1, min(1, v))
        calme = .12 if P.plein else 1.0
        lac = -.085 * calme * g((cx - P.x) / 1500) + .022 * calme * math.sin(t * .55 + P.i); tan = .07 * calme * g((cy - P.y) / 1300) + .016 * calme * math.sin(t * .43 + P.i * 2) + .4 * (1 - doux(e))
        W = C @ aff(pose, pose, P.x, P.y, P.rot) @ incline(lac, tan); M = W @ aff(1, 1, -P.l / 2, -P.h / 2)
        if P.base:
            k = 1 + 2.5 * (1 - doux(e))
            poser(img, P.om, W @ aff(4 / Q, 4 / Q, -P.l / 2 - 56 / Q + 8 * k, -P.h / 2 - 56 / Q + 16 * k), .62 * op, True); poser(img, P.sp, M @ aff(1 / Q, 1 / Q, 0, 0), op)
        if P.nombre:
            self.nombre(img, M, P.nombre, t, op)
        for x in P.traits:
            if x.get("rects") and t > x["t"]:
                self.surligner(img, M, x, t)
        for p, td, dur in P.fils:
            tracer_fil(img, M, p, doux((t - td) / dur), 5, z)
        fonds = [x for x in P.elements if x.anim == "fondu"]
        for x in fonds:
            x.rendre(img, M, t)
        if P.ty == "citation":                        # les mots à venir se devinent déjà
            for x in P.elements:
                if t < x.t:
                    poser(img, x.sp, M @ aff(1 / Q, 1 / Q, x.x - x.l / 2, x.y - x.h / 2), .13 * op)
        if P.trajet:
            for s, (a, b) in zip(P.trajet["segs"], P.trajet["t"]):
                f = doux((t - a) / (b - a))
                if f > 0:
                    p = projeter(M, s[:max(2, int(len(s) * f))]); ligne(img, p, BGR(D.CRAIE), 13 * z, .8); ligne(img, p, BGR(D.VERMILLON), 7 * z)
        for x in P.elements:
            if x.anim != "fondu":
                x.rendre(img, M, t)
        for x in P.traits:
            if x.get("pts") is not None and t > x["t"]:
                n = max(2, int(len(x["pts"]) * doux((t - x["t"]) / x["dur"]))); p = projeter(M, x["pts"][:n])
                if x["lueur"]:
                    ligne(img, p, BGR(D.VERMILLON), 30 * z, .16); ligne(img, p, BGR(D.VERMILLON), 18 * z, .28)
                ligne(img, p, BGR(D.VERMILLON), 9 * z)
        for x in P.elements:
            if x.pointe and t > x.t + .15:
                self.punaise(img, M @ aff(1, 1, x.x, x.y - x.h / 2 + 13))

    def surligner(self, img, M, x, t):
        av = (t - x["t"]) / x["dur"] * len(x["rects"])
        for k, (a, b, l, h) in enumerate(x["rects"]):
            f = doux(av - k)
            if f <= 0:
                continue
            p = projeter(M, [(a - 8, b + 3), (a - 8 + (l + 16) * f, b), (a - 8 + (l + 16) * f, b + h), (a - 8, b + h + 2)])
            x0, y0 = np.maximum(p.min(0).astype(int), 0); x1, y1 = np.minimum(p.max(0).astype(int) + 2, (self.L, self.H))
            if x1 > x0 and y1 > y0:
                m = np.full((y1 - y0, x1 - x0, 3), 0 if D.SOMBRE_FOND else 255, np.uint8); cv2.fillPoly(m, [np.round((p - (x0, y0)) * 8).astype(np.int32)], BGR(D.SURLIGNE), cv2.LINE_AA, 3)
                z = img[y0:y1, x0:x1]; z[:] = cv2.add(z, m) if D.SOMBRE_FOND else cv2.multiply(z, m, scale=1 / 255)

    @functools.lru_cache(80)
    def chiffre(self, txt, l):
        f, _, t = D.ajuster(txt, "titre", 300 * Q, l * Q, 1); return D.sprite(D.texte_simple(txt, "titre", t / Q, D.ENCRE))

    def nombre(self, img, M, n, t, op=1.0):
        e = 1 - (1 - min(1, max(0, (t - n["t"]) / n["dur"]))) ** 3; v = n["dep"] + (n["v"] - n["dep"]) * e
        if n["date"]:
            s = str(int(round(v)))
        else:
            s = f"{v:,.{n['dec']}f}".replace(",", "\u00a0").replace(".", ",")
        fin = str(int(n["v"])) if n["date"] else f"{n['v']:,.{n['dec']}f}".replace(",", "\u00a0").replace(".", ",")
        ent = self.chiffre(f"{n['av']}{fin}{n['ap']}", n["l"] - 130); ech = ent.shape[0]
        sp = self.chiffre(f"{n['av']}{s}{n['ap']}", n["l"] - 130); k = min(1, ech / sp.shape[0]) * (1 + .06 * max(0, 1 - abs(t - n["t"] - n["dur"]) / .15))
        poser(img, sp, M @ aff(k / Q, k / Q, n["l"] / 2, n["y"]) @ aff(1, 1, -sp.shape[1] / 2, -sp.shape[0] / 2), op * (.35 if t < n["t"] else 1))

    def sous_titre(self, img, t):
        for k, b in enumerate(self.blocs):
            fin = b[-1][2] + .25
            if k + 1 < len(self.blocs):
                fin = min(fin, self.blocs[k + 1][0][1])
            if b[0][1] <= t < fin:
                s = self.bloc(k, max(j for j, m in enumerate(b) if m[1] <= t)); p = 1 + .06 * (1 - doux((t - b[0][1]) / .12))
                y = self.H * (.79 if self.portrait else .925)
                poser(img, s, aff(p, p, self.L / 2, y) @ aff(1, 1, -s.shape[1] / 2, -s.shape[0] / 2)); return

    def reperes(self):
        return [dict(plan=P.i + 1, type=P.ty, debut=round(P.t0, 2), fin=round(P.t1, 2), moments=[round(x, 2) for x in P.reperes]) for P in self.plans]


# ---------------------------------------------------------------- rendu par morceaux
FILM = None


def morceau(a):
    k, d, f, dest = a; F = FILM; tmp = dest + ".tmp.mp4"
    p = subprocess.Popen([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{F.L}x{F.H}", "-r", str(F.ips), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-g", str(F.ips * 2), "-threads", "2", tmp], stdin=subprocess.PIPE)
    for n in range(d, f):
        p.stdin.write(F.rendre(n / F.ips).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg a échoué pendant le rendu")
    os.replace(tmp, dest); return f - d


def empreinte(pr):
    h = hashlib.sha1()
    for p in [pr.chemin, os.path.join(pr.travail, "calage.json"), __file__, D.__file__, styles.__file__]:
        h.update(open(p, "rb").read())
    for r, ds, fs in os.walk(os.path.join(pr.dossier, "images")):
        for f in sorted(fs):
            s = os.stat(os.path.join(r, f)); h.update(f"{f}{s.st_size}{int(s.st_mtime)}".encode())
    return h.hexdigest()[:10]


def rendre_film(pr, film, temps_max=0):
    """Renvoie le chemin de la vidéo muette, ou None si le temps imparti est écoulé."""
    global FILM
    FILM = film; deb = time.time(); total = int(round(film.duree * film.ips)); pas = film.ips * 8; e = empreinte(pr)
    for f in os.listdir(pr.travail):
        if f.startswith("m_") and not f.startswith(f"m_{e}_"):
            os.remove(os.path.join(pr.travail, f))
    ts = [(k, a, min(total, a + pas), os.path.join(pr.travail, f"m_{e}_{k:04d}.mp4")) for k, a in enumerate(range(0, total, pas))]
    reste = [x for x in ts if not os.path.exists(x[3])]; fait = sum(x[2] - x[1] for x in ts if x not in reste); barre("Images", fait, total)
    n = max(1, min(8, os.cpu_count() or 1))
    if reste and "fork" in __import__("multiprocessing").get_all_start_methods() and n > 1:
        with get_context("fork").Pool(n) as pool:
            while reste:
                if temps_max and time.time() - deb > temps_max:
                    return None
                lot, reste = reste[:n], reste[n:]
                for r in pool.imap_unordered(morceau, lot):
                    fait += r; barre("Images", fait, total)
    else:
        for x in reste:
            if temps_max and time.time() - deb > temps_max:
                return None
            fait += morceau(x); barre("Images", fait, total)
    liste = os.path.join(pr.travail, "liste.txt")
    with open(liste, "w", encoding="utf8") as f:
        f.writelines(f"file '{os.path.basename(x[3])}'\n" for x in ts)
    muet = os.path.join(pr.travail, "muet.mp4"); lancer(["-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", muet]); return muet


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("projet"); ap.add_argument("--image", type=float); ap.add_argument("--brouillon", action="store_true"); ap.add_argument("--temps-max", type=float, default=0)
    a = ap.parse_args(); pr = Projet(a.projet); film = Film(pr)
    for x in film.alertes + film.manquantes:
        print("ATTENTION", x)
    if a.image is not None:
        s = os.path.join(pr.travail, f"image_{a.image:07.2f}.jpg"); cv2.imwrite(s, film.rendre(a.image)); print(s)
    elif film.manquantes and not a.brouillon:
        sys.exit("Images manquantes : le rendu final est bloqué (--brouillon pour passer outre).")
    else:
        print(rendre_film(pr, film, a.temps_max) or "Temps écoulé : relance la même commande pour continuer.")
