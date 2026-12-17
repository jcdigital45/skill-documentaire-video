"""DocumentaireFlow - les styles visuels. Chacun change le décor, le papier, les polices, les
photos, les attaches, le fil et le parcours de la caméra. Pas seulement les couleurs."""
import hashlib
import dessin as D

STYLES = {
    "nuit": dict(
        resume="tableau bleu nuit, papier crème, fil safran, bande tissée",
        NUIT=(23, 38, 45), PAPIER=(240, 231, 211), ENCRE=(38, 34, 32), SAFRAN=(236, 170, 38), VERMILLON=(222, 62, 40), LAGUNE=(28, 98, 104), CRAIE=(250, 247, 240),
        FOND=(31, 51, 61), FIL=((178, 118, 14), (236, 170, 38)), MER=(171, 196, 192), TERRE=(236, 222, 190), SURLIGNE=(255, 205, 60),
        POLICES=dict(titre="Oswald-Bold", texte="Inter-Bold", machine="SpecialElite", main="CaveatBrush"),
        MOTIF="tissage", ATTACHE="punaise", TEXTURE="feutre", PHOTO="ancien", TRAIT="fil", parcours="zigzag", creux=.2, roulis=0, ombre=.72, teinte=(.93, .98, 1.0), poussiere=1),
    "liege": dict(
        resume="liège clair, polaroids blancs, scotch, feutre bleu et fil rouge",
        NUIT=(58, 36, 24), PAPIER=(252, 249, 241), ENCRE=(40, 34, 30), SAFRAN=(240, 176, 50), VERMILLON=(28, 78, 176), LAGUNE=(150, 52, 34), CRAIE=(253, 250, 243),
        FOND=(183, 137, 92), FIL=((120, 18, 18), (204, 38, 34)), MER=(184, 208, 216), TERRE=(247, 238, 214), SURLIGNE=(255, 226, 90),
        POLICES=dict(titre="Anton", texte="Inter-Bold", machine="SpecialElite", main="CaveatBrush"),
        MOTIF="points", ATTACHE="scotch", TEXTURE="liege", PHOTO="naturel", TRAIT="fil", parcours="escalier", creux=.12, roulis=.02, ombre=.5, teinte=(.93, .98, 1.0), poussiere=0),
    "archives": dict(
        resume="bureau clair, fiches blanches, photos noir et blanc, stylo rouge",
        NUIT=(38, 50, 70), PAPIER=(250, 249, 244), ENCRE=(30, 34, 44), SAFRAN=(214, 160, 64), VERMILLON=(200, 30, 45), LAGUNE=(58, 84, 122), CRAIE=(253, 253, 250),
        FOND=(196, 203, 206), FIL=((24, 30, 42), (62, 74, 96)), MER=(206, 218, 226), TERRE=(246, 244, 236), SURLIGNE=(255, 214, 120),
        POLICES=dict(titre="AbrilFatface", texte="Inter-Bold", machine="CourierPrime-Bold", main="CaveatBrush"),
        MOTIF="filets", ATTACHE="coins", TEXTURE="registre", PHOTO="nb", TRAIT="fil", parcours="descente", creux=.1, roulis=0, ombre=.42, teinte=(1.0, .99, .97), poussiere=0),
    "journal": dict(
        resume="une de journal, encre noire et rouge, photos tramées",
        NUIT=(22, 21, 20), PAPIER=(250, 248, 242), ENCRE=(20, 19, 18), SAFRAN=(226, 40, 44), VERMILLON=(214, 25, 33), LAGUNE=(96, 92, 86), CRAIE=(252, 250, 245),
        FOND=(226, 221, 209), FIL=((110, 8, 14), (214, 25, 33)), MER=(214, 212, 204), TERRE=(250, 248, 241), SURLIGNE=(255, 190, 180),
        POLICES=dict(titre="PlayfairDisplay-Black", texte="Inter-Bold", machine="CourierPrime-Bold", main="CaveatBrush"),
        MOTIF="manchette", ATTACHE="aucune", TEXTURE="colonnes", PHOTO="trame", TRAIT="tirets", parcours="zigzag", creux=.38, roulis=.05, ombre=.38, teinte=(.97, .99, 1.0), poussiere=0),
    "neon": dict(
        resume="salle de contrôle noire, écrans, cyan et magenta",
        NUIT=(14, 15, 34), PAPIER=(24, 28, 52), ENCRE=(228, 240, 255), SAFRAN=(0, 206, 232), VERMILLON=(255, 48, 140), LAGUNE=(0, 158, 188), CRAIE=(240, 246, 255),
        FOND=(10, 11, 26), FIL=((0, 90, 120), (0, 206, 232)), MER=(12, 16, 36), TERRE=(40, 50, 86), SURLIGNE=(120, 20, 80),
        POLICES=dict(titre="ChakraPetch-Bold", texte="Inter-Bold", machine="JetBrainsMono-Bold", main="ChakraPetch-Bold"),
        MOTIF="code", ATTACHE="diode", TEXTURE="circuit", PHOTO="froid", TRAIT="lueur", parcours="descente", creux=.3, roulis=-.04, ombre=.6, teinte=(1.0, .97, .97), poussiere=1),
    "bogolan": dict(
        resume="terre rouge et motifs bogolan, papier sable, indigo et or",
        NUIT=(44, 26, 20), PAPIER=(244, 228, 198), ENCRE=(44, 26, 20), SAFRAN=(238, 172, 52), VERMILLON=(206, 58, 28), LAGUNE=(44, 58, 128), CRAIE=(252, 243, 226),
        FOND=(112, 50, 32), FIL=((24, 32, 84), (84, 104, 190)), MER=(172, 186, 206), TERRE=(242, 220, 178), SURLIGNE=(255, 200, 80),
        POLICES=dict(titre="AlfaSlabOne", texte="Inter-Bold", machine="SpecialElite", main="CaveatBrush"),
        MOTIF="bogolan", ATTACHE="punaise", TEXTURE="bogolan", PHOTO="ancien", TRAIT="fil", parcours="vague", creux=.2, roulis=.03, ombre=.62, teinte=(.92, .96, 1.0), poussiere=1),
}
PARCOURS = ("zigzag", "escalier", "descente", "vague")


def graine(pr):
    """Un nombre stable par projet : deux sujets différents n'ont pas la même mise en place."""
    return int(hashlib.sha1(str(pr.d.get("graine", pr.d.get("titre", ""))).encode()).hexdigest()[:6], 16)


def choisir(pr):
    nom = str(pr.d.get("style", "auto")).lower()
    if nom == "auto":
        nom = list(STYLES)[graine(pr) % len(STYLES)]
    if nom not in STYLES:
        raise SystemExit(f"Style « {nom} » inconnu. Choix : auto, {', '.join(STYLES)}")
    s = STYLES[nom]
    for k, v in s.items():
        if k.isupper():
            setattr(D, k, v)
    D.SOMBRE_FOND = sum(s["PAPIER"]) < 300
    D.police.cache_clear()
    return nom, s


if __name__ == "__main__":
    for n, s in STYLES.items():
        print(f"{n:9} {s['resume']}")
