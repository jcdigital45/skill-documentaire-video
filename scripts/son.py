"""DocumentaireFlow - son : musique originale, bruitages calés sur l'image, mixage à -14 LUFS.

Tout est synthétisé ici : aucun morceau ni bruitage extérieur, donc rien à créditer.
"""
import json, os, re, sys
import numpy as np
from outils import ecrire_wav, lancer, lire_audio

F = 44100
# fondamentale (Hz), accords (demi-tons), tempo, niveaux : nappe, pulsation, kalimba, percussions
AMBIANCES = {
    "sombre":  (55.00, [(0, 7, 12, 15), (-4, 3, 8, 12), (-2, 5, 10, 14), (-5, 2, 7, 11)], 72, 1.0, .75, .22, .0),
    "enquete": (61.74, [(0, 7, 10, 15), (0, 5, 8, 12), (-2, 5, 10, 14), (-4, 3, 8, 12)], 92, .7, .8, .55, .30),
    "epique":  (58.27, [(0, 7, 12, 15), (-4, 3, 8, 15), (3, 10, 15, 19), (-2, 5, 10, 14)], 84, .95, 1.0, .3, .65),
    "calme":   (65.41, [(0, 7, 12, 16), (-3, 4, 9, 12), (5, 9, 12, 17), (-5, 2, 7, 11)], 76, .75, .2, .8, .0),
}


def env(n, a, d):
    t = np.arange(n) / F; return np.minimum(1, t / a) * np.exp(-t / d)


def passe_bas(x, fc):
    """Filtre à un pôle, vectorisé par convolution."""
    n = int(F / fc * 3) + 2; k = np.exp(-2 * np.pi * fc / F * np.arange(n)); return np.convolve(x, k / k.sum())[: len(x)]


def ajouter(piste, t, s, g=1.0, pan=0.0):
    i = int(t * F)
    if i < 0:
        s = s[-i:]; i = 0
    s = s[: max(0, len(piste) - i)]
    piste[i:i + len(s), 0] += s * g * np.sqrt(.5 * (1 - pan)) * 1.414; piste[i:i + len(s), 1] += s * g * np.sqrt(.5 * (1 + pan)) * 1.414


def musique(duree, nom):
    f0, acc, bpm, nappe, pulse, kal, perc = AMBIANCES[nom]; r = np.random.default_rng(4)
    p = np.zeros((int(duree * F) + F, 2), np.float32); b = 60 / bpm; mes = 4 * b; lon = 2 * mes
    n = int((lon + 2.5) * F); t = np.arange(n) / F; e = np.minimum(1, t / 1.8) * np.minimum(1, np.maximum(0, (lon + 2.5 - t) / 2.5))
    nappes = []
    for a in acc:
        s = np.zeros(n)
        for k, d in enumerate(a):
            q = f0 * 2 ** (d / 12) * (1 if k == 0 else 2)
            for h in range(1, 6):
                for det in (-.0025, .0028):
                    s += np.sin(2 * np.pi * q * h * (1 + det) * t + r.uniform(0, 6)) / h ** 1.9 * (.5 if k else .9) * (1 + .25 * np.sin(2 * np.pi * .13 * t + h))
        nappes.append((s * e * .045).astype(np.float32))
    m = int(.5 * F); tt = np.arange(m) / F
    boum = np.sin(2 * np.pi * (46 * tt + 34 * .05 * (1 - np.exp(-tt / .05)))) * env(m, .004, .16)
    pk = int(1.3 * F); tk = np.arange(pk) / F
    def lame(q):                                    # timbre de kalimba
        return (np.sin(2 * np.pi * q * tk) * np.exp(-tk / .42) + .35 * np.sin(2 * np.pi * q * 5.4 * tk) * np.exp(-tk / .05) + .12 * np.sin(2 * np.pi * q * 2 * tk) * np.exp(-tk / .2)) * np.minimum(1, tk / .002)
    coque = passe_bas(r.normal(0, 1, int(.09 * F)), 5200) * env(int(.09 * F), .008, .022)
    motif = [0, 3, 2, 1, 3, 2, 0, 2]; k = 0
    while k * lon < duree + 1:
        a = acc[k % 4]; t0 = k * lon; ajouter(p, t0 - (0 if k == 0 else .6), nappes[k % 4], nappe, 0)
        plein = min(1, .45 + .2 * k)
        for j in range(16):
            u = t0 + j * b / 1
            if j < 8:
                if j % 4 in (0, 3):
                    ajouter(p, u, boum, .34 * pulse * (1 if j % 4 == 0 else .6))
                for c in range(2):
                    x = motif[(j + c * 3 + k) % 8]
                    if r.random() < .78:
                        ajouter(p, u + c * b / 2 + r.uniform(-.008, .008), lame(f0 * 4 * 2 ** (a[x] / 12)), .075 * kal * plein * r.uniform(.6, 1), .5 * (-1) ** (j + c))
                    ajouter(p, u + c * b / 2, coque, .12 * perc * plein * (1 if c else .55), .3)
        k += 1
    for d, g in ((.137, .25), (.271, .16), (.43, .1)):   # écho léger et large
        q = int(d * F); p[q:] += p[:-q, ::-1] * g
    p = p[: int(duree * F)]; n = len(p); f = np.minimum(1, np.arange(n) / F / .5) * np.minimum(1, (n - np.arange(n)) / F / 2.2)
    return p * f[:, None].astype(np.float32)


def bruitages(duree, evts):
    p = np.zeros((int(duree * F) + F, 2), np.float32); r = np.random.default_rng(9)
    bruit = lambda d: r.normal(0, 1, int(d * F))
    for k, (t, ty, d) in enumerate(sorted(evts)):
        pan = .35 * (-1) ** k
        if ty == "passage":
            s = bruit(.85); x = np.linspace(0, 1, len(s)); s = (passe_bas(s, 900) * np.sin(np.pi * x) ** 2 * 1.4 + (s - passe_bas(s, 2500)) * .05 * np.sin(np.pi * x) ** 4); ajouter(p, t, s, .5)
        elif ty == "papier":
            s = bruit(.16); s = (s - passe_bas(s, 1100)) * env(len(s), .003, .028); s[: int(.1 * F)] += np.sin(2 * np.pi * 120 * np.arange(int(.1 * F)) / F) * env(int(.1 * F), .002, .025) * 1.6; ajouter(p, t, s, .16, pan)
        elif ty == "crayon":
            s = bruit(max(.25, d)); x = np.arange(len(s)) / F; s = passe_bas(s - passe_bas(s, 2200), 7500) * (.55 + .45 * np.sin(2 * np.pi * 11 * x)) * np.minimum(1, x / .03) * np.minimum(1, (x[-1] - x) / .05); ajouter(p, t, s, .13, pan)
        elif ty == "tampon":
            n = int(.4 * F); x = np.arange(n) / F; s = np.sin(2 * np.pi * (62 * x + 3 * (1 - np.exp(-x / .03)))) * env(n, .002, .09) + passe_bas(bruit(.4), 1500) * env(n, .001, .03) * 1.5; ajouter(p, t, s, .62)
        elif ty in ("tic", "frappe"):
            c = int(.03 * F); g = np.sin(2 * np.pi * (2100 if ty == "tic" else 1500) * np.arange(c) / F) * env(c, .0008, .005) + bruit(.03)[:c] * env(c, .0005, .004) * .6
            pas = .055 if ty == "tic" else .085; u = 0
            while u < max(.05, d):
                ajouter(p, t + u, g, .085 * r.uniform(.7, 1), pan); u += pas * (1 + 1.2 * u / max(.05, d) if ty == "tic" else r.uniform(.8, 1.3))
    return p[: int(duree * F)]


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def mesurer(chemin):
    r = lancer(["-i", chemin, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"]).stderr.decode("utf8", "replace")
    return json.loads(re.findall(r"\{[^{}]*\}", r)[-1])


def mixer(pr, film):
    amb = pr.d.get("ambiance", "enquete")
    if amb not in AMBIANCES:
        sys.exit(f"Ambiance « {amb} » inconnue. Choix : {', '.join(AMBIANCES)}")
    from moteur import AVANT
    T = lambda n: os.path.join(pr.travail, n)
    lancer(["-i", pr.fichier(pr.d.get("voix", "voix.mp3")), "-vn", "-ac", "1", "-ar", str(F), "-af", "highpass=f=75,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=140:makeup=1.5", T("voix_propre.wav")])
    v = lire_audio(T("voix_propre.wav"), F); n = int(film.duree * F); voix = np.zeros(n, np.float32); i = int(AVANT * F); voix[i:i + len(v)] = v[: n - i]
    e = np.sqrt(passe_bas(voix ** 2, 9) + 1e-12); fort = np.percentile(e, 90); parle = e > fort * .12
    voix *= 10 ** ((-19 - db(voix[parle])) / 20)
    if pr.d.get("musique"):                               # musique fournie par la personne
        m = lire_audio(pr.fichier(pr.d["musique"]), F, 2); m = np.tile(m, (n // len(m) + 1, 1))[:n]
        x = np.arange(n) / F; m = m * (np.minimum(1, x / .5) * np.minimum(1, (x[-1] - x) / 2.2))[:, None].astype(np.float32)
    else:
        m = musique(film.duree, amb)
    m *= 10 ** ((-27 - db(m)) / 20); k = int(.25 * F)
    tenu = np.convolve(parle[::64].astype(np.float32), np.ones(2 * k // 64), "same") > 0
    duck = np.interp(np.arange(n), np.arange(len(tenu)) * 64, np.where(tenu, 10 ** (-7 / 20), 1.0)); duck = passe_bas(np.r_[np.full(F, duck[0]), duck], 1.2)[F:]
    fond = m * duck[:, None].astype(np.float32); fx = bruitages(film.duree, film.sons) * .55
    ecart = db(voix[parle]) - db((fond + fx).mean(axis=1)[parle])
    if ecart < 12:                                        # la voix reste toujours devant
        g = 10 ** ((ecart - 12) / 20); fond *= g; fx *= g; ecart = 12.0
    ecrire_wav(T("mix.wav"), voix[:, None] + fond + fx)
    j = mesurer(T("mix.wav")); final = T("son.wav"); gain = -14 - float(j["input_i"])
    lancer(["-i", T("mix.wav"), "-af", f"volume={gain:.2f}dB,aresample=176400,alimiter=limit=0.82:attack=3:release=60:level=disabled,aresample={F}", "-ar", str(F), final])
    k2 = -14 - float(mesurer(final)["input_i"])           # correction après le limiteur
    if abs(k2) > .2:
        lancer(["-i", T("mix.wav"), "-af", f"volume={gain + k2 * 1.2:.2f}dB,aresample=176400,alimiter=limit=0.82:attack=3:release=60:level=disabled,aresample={F}", "-ar", str(F), final])
    print(f"Son        voix {ecart:.0f} dB au-dessus du fond"); pr.sauver("son.json", {"voix_devant_db": round(float(ecart), 1)}); return final
