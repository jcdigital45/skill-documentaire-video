"""DocumentaireFlow - trois miniatures YouTube (1280x720, ou 1080x1920 pour un Short)."""
import os
import cv2
import numpy as np
import dessin as D
from dessin import Q
from moteur import aff, incline, ligne, poser, projeter


def lettres(txt, taille, couleur, maxi_l, maxi_n, maxi_h):
    while True:
        f, ls, t = D.ajuster(txt.upper(), "titre", taille, maxi_l, maxi_n); pas = t * 1.16
        if pas * len(ls) <= maxi_h or taille < 40:
            break
        taille *= .93
    im = D.Image.new("RGBA", (int(max(D.large(x, f) for x in ls)) + 60, int(pas * len(ls)) + 50)); d = D.ImageDraw.Draw(im)
    for k, x in enumerate(ls):
        c = couleur if isinstance(couleur, tuple) else couleur[k % len(couleur)]
        d.text((30, 25 + pas * (k + .5)), x, font=f, fill=c, anchor="lm", stroke_width=int(t * .07), stroke_fill=(10, 14, 16))
    return D.sprite(im)


def miniatures(pr, film):
    v = film.portrait; L, H = (1080, 1920) if v else (1280, 720); m = pr.d.get("miniature", {})
    textes = m.get("textes") or [pr.d.get("titre", "")]; textes = [textes[k % len(textes)] for k in range(3)]
    ims = [p.d["image"] for p in film.plans if p.ty == "photo" and p.d.get("image") and os.path.exists(pr.fichier(p.d["image"]))]
    vedette = m.get("image"); ims = ([vedette] if vedette and os.path.exists(pr.fichier(vedette)) else []) + [x for x in ims if x != vedette]
    trouve = lambda k: D.ouvrir(pr.fichier(ims[k % len(ims)]), "") if ims else None
    ias = {p.d.get("image") for p in film.plans if p.d.get("source") == "ia"}; carte = next((p for p in film.plans if p.ty == "carte"), None); sorties = []
    for k in range(3):
        fond = np.tile(film.fond, (2, 1, 1))[:H, :L].copy(); img = cv2.convertScaleAbs(fond, alpha=1.15); im = trouve(k); src = ims[k % len(ims)] if ims else None
        def carton(p, x, y, r, e):
            s = D.sprite(p); M = aff(e, e, x, y, r) @ incline(-.12 if k != 1 else .12, .03)
            poser(img, D.ombre(s), M @ aff(4 / Q, 4 / Q, -s.shape[1] / Q / 2 - 34, -s.shape[0] / Q / 2 - 22), .7, True); M = M @ aff(1 / Q, 1 / Q, -s.shape[1] / Q / 2, -s.shape[0] / Q / 2); poser(img, s, M); return M, s.shape
        if k == 2 and im is not None:                                        # plein cadre sombre
            a = np.array(D.ImageOps.fit(D.etalonner(im), (L, H), D.Image.LANCZOS, centering=(.5, .35)))[..., ::-1].astype(np.float32)
            g = np.linspace(.12, 1.0, L) if not v else np.linspace(1.0, .12, H); a *= g[None, :, None] if not v else g[:, None, None]; img = a.astype(np.uint8)
            img[: 16] = D.BGR(D.SAFRAN); img[-16:] = D.BGR(D.VERMILLON)
        else:
            if im is not None:
                p, _ = D.photo(D.etalonner(im), (900, 1000) if v else (640, 620), "", src in ias, k + 1)
            elif carte:
                p = film.plans[carte.i]; p = D.Carte(film.maxi, carte.d.get("points", []), carte.d.get("cadre"), carte.d.get("pays", [])).image
            else:
                p = D.panneau(600, 420)
            x, y = (L / 2, H * .34) if v else ((L * .74, H * .5) if k == 0 else (L * .27, H * .5)); e = min(1.0, (L * .9 if v else L * .52) / (p.width / Q)); M, (ph, pl, _) = carton(p, x, y, .05 if k == 0 else -.05, e)
            c = m.get("cercle") if k == 0 else None
            if c:
                a = np.linspace(-2.3, 4.7, 90); b = 20 * Q; q = projeter(M, np.c_[b + (pl - 2 * b) * (c[0] + c[2] / 2 + c[2] * .62 * np.cos(a)), b + (ph - 2 * b) * (c[1] + c[3] / 2 + c[3] * .62 * np.sin(a))])
                ligne(img, q, (60, 110, 255), 30, .3); ligne(img, q, D.BGR(D.VERMILLON), 13)
        img = cv2.multiply(img, cv2.resize(film.vignette, (L, H)), scale=1 / 255) if k != 2 else img
        s = lettres(textes[k], 210 if v else 165, [D.CRAIE, D.SAFRAN] if k != 1 else [D.SAFRAN, D.CRAIE], L * .88 if v else L * .5, 4, H * .36 if v else H * .8)
        x = (L - s.shape[1]) / 2 if v else (L * .035 if k != 1 else L * .965 - s.shape[1]); y = H * .78 - s.shape[0] / 2 if v else (H - s.shape[0]) / 2
        poser(img, s, aff(1, 1, x, y, -.018)); o = os.path.join(pr.sortie, f"miniature_{k + 1}.jpg"); cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tofile(o); sorties.append(o)
    return sorties
