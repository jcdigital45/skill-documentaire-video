"""DocumentaireFlow - tout faire d'un coup.

  python film.py projet.json [--brouillon] [--temps-max 240] [--recaler]

Calage de la voix, images, rendu, son, sous-titres, miniatures, crédits et contrôle.
Si le temps est écoulé, relance la même commande : le travail déjà fait est gardé.
"""
import argparse, os, re, sys
import cv2
import numpy as np
import calage, images, miniatures, moteur, son
from outils import Projet, lancer


def horaire(t):
    ms = int(round(t * 1000)); return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def sous_titres(pr, film):
    b = []
    for ms in film.mots:
        c = []
        for k, m in enumerate(ms):
            c.append(m)
            if k + 1 == len(ms) or m[0][-1] in ".!?…":
                b += film.couper(c, 12, 70); c = []
    with open(os.path.join(pr.sortie, "sous-titres.srt"), "w", encoding="utf8") as f:
        for k, x in enumerate(b):
            fin = min(x[-1][2] + .25, b[k + 1][0][1] if k + 1 < len(b) else 1e9); f.write(f"{k + 1}\n{horaire(x[0][1])} --> {horaire(fin)}\n{' '.join(m[0] for m in x)}\n\n")


def controle(pr, film, video):
    cap = cv2.VideoCapture(video); n, ips = int(cap.get(7)), cap.get(5); l, h = int(cap.get(3)), int(cap.get(4)); cap.release()
    vue = []
    for P in film.plans:
        t = min(P.reperes[-1] + .4, film.plans[P.i + 1].arrive - .25 if P.i + 1 < len(film.plans) else film.duree - 1.5)
        im = cv2.resize(film.rendre(t), (480, 270) if not film.portrait else (270, 480), interpolation=cv2.INTER_AREA); cv2.putText(im, str(P.i + 1), (8, 28), 0, .9, (0, 0, 0), 5); cv2.putText(im, str(P.i + 1), (8, 28), 0, .9, (255, 255, 255), 2); vue.append(im)
    c = 4 if not film.portrait else 6
    while len(vue) % c:
        vue.append(vue[0] * 0)
    pages = [np.vstack([np.hstack(vue[k:k + c]) for k in range(p, min(len(vue), p + c * 5), c)]) for p in range(0, len(vue), c * 5)]
    for k, p in enumerate(pages):
        cv2.imencode(".jpg", p)[1].tofile(os.path.join(pr.travail, f"planche_{k + 1}.jpg"))
    r = lancer(["-i", video, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode("utf8", "replace").split("Summary:")[-1]
    lufs = float(re.search(r"I:\s+(-?[\d.]+) LUFS", r)[1]); pic = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", r)[1])
    moments = sorted({0.0, film.fin_voix} | {x for P in film.plans for x in P.reperes}); trous = [(a, b) for a, b in zip(moments, moments[1:]) if b - a > 7]
    ecart = (pr.charger("son.json") or {}).get("voix_devant_db", 0); cal = pr.charger("calage.json")
    tests = [("Aucune image manquante", not film.manquantes, "; ".join(film.manquantes)),
             ("Chaque marque tombe sur son mot", not film.alertes, "; ".join(film.alertes)),
             (f"Calage de la voix ({cal['methode']})", not cal["alertes"], "débit inhabituel : " + " / ".join(cal["alertes"][:4])),
             ("Il se passe quelque chose au moins toutes les 7 s", not trous, ", ".join(f"rien de neuf entre {a:.0f} et {b:.0f} s" for a, b in trous[:8])),
             (f"Durée {n / ips:.1f} s, {l}x{h}, {ips:.0f} images/s", abs(n / ips - film.duree) < .2 and (l, h) == (film.L, film.H), f"attendu {film.duree:.1f} s"),
             (f"Volume {lufs:.1f} LUFS, crête {pic:.1f} dB", abs(lufs + 14) < 1 and pic < -.8, "cible -14 LUFS, crête sous -1 dB"),
             (f"Voix {ecart:.0f} dB au-dessus du fond", ecart >= 11.5, "fond trop fort")]
    lg = [("✅ " if ok else "⚠️ ") + t + ("" if ok else " → " + d) for t, ok, d in tests]
    if any(P.d.get("source") == "ia" for P in film.plans):
        lg.append("ℹ️ Des illustrations IA sont utilisées : coche « contenu modifié ou synthétique » sur YouTube si elles paraissent réelles.")
    with open(os.path.join(pr.sortie, "controle.txt"), "w", encoding="utf8") as f:
        f.write("\n".join(lg) + "\n")
    print("\n".join(lg)); print("À regarder avant de livrer :", ", ".join(f"travail/planche_{k + 1}.jpg" for k in range(len(pages))))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("projet"); ap.add_argument("--brouillon", action="store_true"); ap.add_argument("--temps-max", type=float, default=0); ap.add_argument("--recaler", action="store_true")
    a = ap.parse_args(); pr = Projet(a.projet); voix = pr.fichier(pr.d.get("voix", "voix.mp3"))
    if not os.path.exists(voix):
        sys.exit(f"Voix off introuvable : {voix}")
    cle = [os.path.getsize(voix), pr.d.get("langue", "fr"), [p.get("phrase") for p in pr.plans]]
    if a.recaler or pr.charger("cle.json") != cle or not pr.charger("calage.json"):
        calage.caler(pr); pr.sauver("cle.json", cle)
    complet = images.completer(pr)
    if not complet and not a.brouillon:
        sys.exit("Rendu final bloqué tant qu'il manque des images (--brouillon pour voir un essai).")
    film = moteur.Film(pr)
    for x in film.alertes:
        print("ATTENTION", x)
    muet = moteur.rendre_film(pr, film, a.temps_max)
    if not muet:
        print("À CONTINUER : relance exactement la même commande."); sys.exit(3)
    piste = son.mixer(pr, film); video = os.path.join(pr.sortie, "video.mp4")
    lancer(["-i", muet, "-i", piste, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", video])
    sous_titres(pr, film); miniatures.miniatures(pr, film); controle(pr, film, video); print("TERMINÉ :", pr.sortie)


if __name__ == "__main__":
    main()
