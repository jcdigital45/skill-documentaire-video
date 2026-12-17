"""DocumentaireFlow - calage : trouve à quel moment chaque phrase et chaque mot est prononcé.

  python calage.py projet.json

Avec faster-whisper installé, les mots sont écoutés un par un. Sinon, le calage
se fait sur les silences de la voix : le texte doit alors être exactement ce qui est lu.
"""
import difflib, re, sys
import numpy as np
from outils import Projet, lire_audio, mots_de, simplifier

F = 16000


def poids(mot):
    """Durée relative d'un mot : surtout ses voyelles, un peu ses consonnes."""
    s = simplifier(mot)
    if s.isdigit():
        return 2.5 * len(s)
    v = len(re.findall(r"[aeiouy]+", s))
    return 0.9 * max(1, v) + 0.22 * len(s)


def phrases_du_plan(texte):
    return [p.strip() for p in re.findall(r".+?(?:[.!?…]+[»”\"]?(?=\s|$)|$)", texte.strip()) if simplifier(p)]


def silences(a):
    n = F // 100
    e = np.sqrt(np.mean(a[: len(a) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-12)
    db = np.convolve(20 * np.log10(e), np.ones(3) / 3, "same")
    bas, haut = np.percentile(db, 5), np.percentile(db, 90)
    seuil = max(bas + 0.3 * (haut - bas), haut - 38)
    muet = db < seuil
    actif = np.flatnonzero(~muet)
    if not len(actif):
        sys.exit("La voix off est vide ou trop faible.")
    deb, fin = actif[0], actif[-1] + 1
    blocs, i = [], deb
    while i < fin:
        if muet[i]:
            j = i
            while j < fin and muet[j]:
                j += 1
            if j - i >= 12:
                blocs.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    return deb / 100, fin / 100, blocs


def caler_silences(a, phrases):
    deb, fin, blocs = silences(a)
    p = np.array([sum(poids(m) for m in mots_de(x)) for x in phrases])
    duree_muette = np.array([0.0] + [b - x for x, b in blocs])
    cum = np.cumsum(duree_muette)
    parle = (fin - deb) - cum[-1]
    attendu = p / p.sum() * parle
    # position "parlée" de chaque silence (temps sans les silences)
    pos = np.array([x - deb - cum[k] for k, (x, _) in enumerate(blocs)])
    N, K = len(phrases), len(blocs)
    bornes = []
    if K >= N - 1 and N > 1:
        bonus = np.minimum(np.array([b - x for x, b in blocs]), 0.9) * 1.6
        INF = 1e18
        cout = np.full((N, K), INF); prec = np.zeros((N, K), int)
        cout[0] = (pos - attendu[0]) ** 2 / (attendu[0] + 0.3) - bonus
        for i in range(1, N - 1):
            for k in range(i, K):
                c = cout[i - 1, :k] + (pos[k] - pos[:k] - attendu[i]) ** 2 / (attendu[i] + 0.3)
                j = int(np.argmin(c)); cout[i, k] = c[j] - bonus[k]; prec[i, k] = j
        dern = cout[N - 2] + (parle - pos - attendu[-1]) ** 2 / (attendu[-1] + 0.3)
        k = int(np.argmin(dern))
        for i in range(N - 2, -1, -1):
            bornes.append(blocs[k]); k = prec[i, k]
        bornes.reverse()
    else:
        c = np.cumsum(attendu)[:-1]
        for x in c:
            k = int(np.searchsorted(pos, x)); t = deb + x + cum[k]
            bornes.append((t, t))
    debs = [deb] + [b for _, b in bornes]; fins = [x for x, _ in bornes] + [fin]
    res = []
    for ph, d, f in zip(phrases, debs, fins):
        mots = mots_de(ph)
        dedans = [(x, b) for x, b in blocs if x >= d - 1e-6 and b <= f + 1e-6]
        res.append([[m, *t] for m, t in zip(mots, repartir(mots, d, f, dedans))])
    return res


def repartir(mots, d, f, pauses):
    """Place les mots entre d et f ; chaque pause interne est accrochée à la virgule la plus proche."""
    w = np.array([poids(m) for m in mots])
    virg = [i + 1 for i, m in enumerate(mots[:-1]) if m[-1] in ",;:…"]
    parle = (f - d) - sum(b - a for a, b in pauses)
    cumul = np.concatenate([[0], np.cumsum(w) / w.sum() * parle])
    ancres = [(0, d, d)]; vu = 0.0; dernier = 0; t0 = d
    for a, b in pauses:
        vu += a - t0; t0 = b
        cand = [i for i in (virg or range(1, len(mots))) if i > dernier and abs(cumul[i] - vu) < 0.8]
        if not cand:
            cand = [i for i in range(dernier + 1, len(mots)) if abs(cumul[i] - vu) < 0.5]
        if cand:
            i = min(cand, key=lambda i: abs(cumul[i] - vu)); ancres.append((i, a, b)); dernier = i
    ancres.append((len(mots), f, f))
    res = []
    for (i, _, b), (j, a, _) in zip(ancres, ancres[1:]):
        s = w[i:j].sum(); t = b
        for k in range(i, j):
            u = t + (a - b) * w[k] / s; res.append((round(t, 3), round(u, 3))); t = u
    return res


def caler_whisper(a, phrases, langue, taille):
    from faster_whisper import WhisperModel
    modele = WhisperModel(taille, device="cpu", compute_type="int8")
    segs, _ = modele.transcribe(a, language=langue, word_timestamps=True)
    ent = [(simplifier(m.word), m.start, m.end) for s in segs for m in (s.words or []) if simplifier(m.word)]
    tous = [(i, m) for i, ph in enumerate(phrases) for m in mots_de(ph)]
    sm = difflib.SequenceMatcher(None, [simplifier(m) for _, m in tous], [e[0] for e in ent], autojunk=False)
    t = [None] * len(tous)
    for x, y, n in sm.get_matching_blocks():
        for k in range(n):
            t[x + k] = ent[y + k][1:]
    trouve = sum(x is not None for x in t) / max(1, len(t))
    if trouve < 0.6:
        raise RuntimeError(f"seulement {trouve:.0%} des mots reconnus : le texte et la voix sont-ils identiques ?")
    i = 0
    fin_audio = len(a) / F
    while i < len(t):                        # mots non reconnus : répartis entre leurs voisins
        if t[i] is None:
            j = i
            while j < len(t) and t[j] is None:
                j += 1
            d = t[i - 1][1] if i else max(0, (t[j][0] if j < len(t) else 0) - 0.3 * (j - i))
            f = t[j][0] if j < len(t) else min(fin_audio, d + 0.35 * (j - i))
            for k, x in enumerate(repartir([m for _, m in tous[i:j]], d, max(f, d + 0.05), [])):
                t[i + k] = x
            i = j
        else:
            i += 1
    res = [[] for _ in phrases]
    for (n, m), (d, f) in zip(tous, t):
        res[n].append([m, round(float(d), 3), round(float(f), 3)])
    return res


def caler(pr):
    voix = pr.fichier(pr.d.get("voix", "voix.mp3"))
    a = lire_audio(voix, F)
    phrases, origine = [], []
    for i, pl in enumerate(pr.plans):
        ph = phrases_du_plan(pl.get("phrase", ""))
        if not ph:
            sys.exit(f"Le plan {i + 1} n'a pas de phrase.")
        phrases += ph; origine += [i] * len(ph)
    methode = "silences"
    try:
        res = caler_whisper(a, phrases, pr.d.get("langue", "fr"), pr.d.get("whisper", "small"))
        methode = "écoute mot à mot"
    except ImportError:
        res = caler_silences(a, phrases)
    except Exception as e:                   # modèle non téléchargeable, voix trop différente...
        print("Écoute mot à mot impossible :", str(e)[:160]); res = caler_silences(a, phrases)
    plans = [[] for _ in pr.plans]
    for mots, i in zip(res, origine):
        plans[i] += mots
    debit = [len(m) / max(0.2, m[-1][2] - m[0][1]) for m in res if len(m) > 3]
    alertes = []
    if debit:
        med = float(np.median(debit))
        alertes = [f"« {' '.join(x[0] for x in m)[:60]} »" for m in res
                   if len(m) > 3 and not 0.5 < len(m) / max(0.2, m[-1][2] - m[0][1]) / med < 2]
    out = {"methode": methode, "duree": round(len(a) / F, 3), "plans": plans, "alertes": alertes}
    pr.sauver("calage.json", out)
    print(f"Calage ({methode}) : {len(phrases)} phrases, {out['duree']:.1f} s de voix")
    for x in alertes:
        print("  À vérifier, débit inhabituel :", x)
    return out


if __name__ == "__main__":
    caler(Projet(sys.argv[1]))
