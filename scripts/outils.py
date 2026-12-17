"""DocumentaireFlow - fonctions partagées (fichiers, ffmpeg, texte, progression)."""
import json, os, re, shutil, subprocess, sys, unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
RESSOURCES = os.path.join(ICI, "..", "assets")
FORMATS = {"16:9": (1920, 1080), "9:16": (1080, 1920)}


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg est introuvable. Installe-le, ou lance : pip install imageio-ffmpeg")


def lancer(args, **kw):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-y"] + args, capture_output=True, **kw)
    if r.returncode:
        sys.exit("Erreur ffmpeg :\n" + r.stderr.decode("utf8", "replace")[-1500:])
    return r


def lire_audio(chemin, freq=44100, canaux=1):
    import numpy as np
    r = lancer(["-i", chemin, "-vn", "-f", "f32le", "-ac", str(canaux), "-ar", str(freq), "-"])
    a = np.frombuffer(r.stdout, np.float32).copy()
    return a.reshape(-1, canaux) if canaux > 1 else a


def ecrire_wav(chemin, a, freq=44100):
    import numpy as np, wave
    a = np.atleast_2d(a.T).T
    with wave.open(chemin, "wb") as w:
        w.setnchannels(a.shape[1]); w.setsampwidth(2); w.setframerate(freq)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def simplifier(mot):
    """minuscules, sans accents ni ponctuation : sert à retrouver un mot."""
    m = unicodedata.normalize("NFD", mot.lower().replace("œ", "oe").replace("æ", "ae"))
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in m if not unicodedata.combining(c)))


def chercher_suite(phrase, cherche):
    """Position d'une expression dans une liste de mots ; « Afrique » retrouve aussi « l'Afrique »."""
    c = [simplifier(x) for x in mots_de(cherche)]
    f = [{simplifier(m), simplifier(re.split(r"['’]", m, maxsplit=1)[-1])} for m in phrase]
    for k in range(len(f) - len(c) + 1):
        if c and all(x in y for x, y in zip(c, f[k:k + len(c)])):
            return k, len(c)
    return None


def mots_de(texte):
    """Découpe en mots affichables. La ponctuation isolée (« ? ! : ») reste collée au mot voisin."""
    sortie = []
    attente = ""
    for brut in texte.replace("\u00a0", " ").replace("\u202f", " ").split():
        if simplifier(brut):
            sortie.append(attente + brut); attente = ""
        elif brut in ("«", "“", "(", "—", "–", "-"):
            attente = brut + " "
        elif sortie:
            sortie[-1] += " " + brut
    return sortie


class Projet:
    def __init__(self, chemin):
        self.chemin = os.path.abspath(chemin)
        self.dossier = os.path.dirname(self.chemin)
        try:
            with open(chemin, encoding="utf8") as f:
                self.d = json.load(f)
        except FileNotFoundError:
            sys.exit(f"Projet introuvable : {chemin}")
        except json.JSONDecodeError as e:
            sys.exit(f"Le fichier projet contient une erreur à la ligne {e.lineno} : {e.msg}")
        self.plans = self.d.get("plans") or sys.exit("Le projet ne contient aucun plan.")
        self.format = self.d.get("format", "16:9")
        if self.format not in FORMATS:
            sys.exit("Le format doit être 16:9 ou 9:16.")
        self.L, self.H = FORMATS[self.format]
        self.ips = int(self.d.get("ips", 30))
        self.travail = os.path.join(self.dossier, "travail")
        self.sortie = os.path.join(self.dossier, "livraison")
        os.makedirs(self.travail, exist_ok=True)
        os.makedirs(self.sortie, exist_ok=True)

    def fichier(self, nom):
        """Un nom de fichier du projet, toujours à l'intérieur du dossier du projet."""
        p = os.path.realpath(os.path.join(self.dossier, nom))
        if os.path.commonpath([p, os.path.realpath(self.dossier)]) != os.path.realpath(self.dossier):
            sys.exit(f"Le fichier « {nom} » est en dehors du dossier du projet.")
        return p

    def charger(self, nom):
        p = os.path.join(self.travail, nom)
        if not os.path.exists(p):
            return None
        with open(p, encoding="utf8") as f:
            return json.load(f)

    def sauver(self, nom, data):
        with open(os.path.join(self.travail, nom), "w", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)


def barre(titre, fait, total):
    n = int(24 * fait / max(1, total))
    print(f"{titre:<10} [{'█' * n}{'░' * (24 - n)}] {fait}/{total}", flush=True)
