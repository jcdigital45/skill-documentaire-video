"""DocumentaireFlow - images libres de droits, avec licences et crédits.

  python images.py projet.json                      télécharge ce qui manque et remplit les crédits
  python images.py projet.json --chercher "Cairo 14th century map"     montre les candidats
  python images.py projet.json --prendre 3 --vers images/caire.jpg     télécharge le candidat n° 3

Chaque image du projet peut porter "recherche" : "mots en anglais, précis".
Sources : Wikimedia Commons, puis Openverse. Licences acceptées : domaine public, CC0, CC BY, CC BY-SA.
"""
import argparse, csv, html, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from outils import Projet, barre

AGENT = {"User-Agent": "DocumentaireFlow/1.0 (documentary tool; youtube.com/@JCTECH2)"}
OK = re.compile(r"^(public domain|pd\b|pdm|cc0|cc[ -]by([ -]sa)?([ -]\d|$)|no restrictions)", re.I)


class Reseau(Exception):
    pass


def lire(url, maxi=60_000_000):
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=40) as r:
                return r.read(maxi)
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and essai < 2:
                time.sleep(4 * (essai + 1)); continue
            if e.code == 404:
                raise ValueError("image introuvable")
            raise Reseau(f"{urllib.parse.urlsplit(url).hostname} refuse la connexion ({e.code})")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if essai == 2:
                raise Reseau(f"{urllib.parse.urlsplit(url).hostname} est injoignable ({getattr(e, 'reason', e)})")
            time.sleep(1.5)


def propre(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x or ""))).strip()


def commons(q):
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", format="json", generator="search", gsrsearch=q + " filetype:bitmap", gsrnamespace=6, gsrlimit=20, prop="imageinfo", iiprop="url|size|extmetadata|mime", iiurlwidth=2400))
    res = []
    for p in sorted(json.loads(lire(u)).get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        i = (p.get("imageinfo") or [{}])[0]; m = i.get("extmetadata", {}); g = lambda k: propre(m.get(k, {}).get("value"))
        if OK.match(g("LicenseShortName")) and i.get("width", 0) >= 700 and i.get("mime") in ("image/jpeg", "image/png", "image/tiff"):
            res.append(dict(titre=propre(p["title"][5:]), auteur=g("Artist")[:90] or "Auteur inconnu", date=g("DateTimeOriginal")[:40], licence=g("LicenseShortName"), l=i["width"], h=i["height"], url=i.get("thumburl") or i["url"], page=i["descriptionurl"], source="Wikimedia Commons"))
    return res


def openverse(q):
    u = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(dict(q=q, license="cc0,pdm,by,by-sa", page_size=20))
    res = []
    for p in json.loads(lire(u)).get("results", []):
        if (p.get("width") or 0) >= 700:
            li = {"pdm": "Domaine public", "cc0": "CC0"}.get(p["license"], "CC " + p["license"].upper() + " " + (p.get("license_version") or ""))
            res.append(dict(titre=propre(p.get("title"))[:90] or "Sans titre", auteur=propre(p.get("creator"))[:90] or "Auteur inconnu", date="", licence=li, l=p["width"], h=p["height"], url=p["url"], page=p.get("foreign_landing_url", ""), source=p.get("source", "Openverse")))
    return res


def chercher(q):
    res, pannes = [], []
    for f in (commons, openverse):
        try:
            res += f(q)
        except Reseau as e:
            pannes.append(str(e))
        if len(res) >= 6:
            break
    if not res and pannes:
        raise Reseau(" ; ".join(pannes))
    return res


def prendre(c, dest):
    from PIL import Image
    im = Image.open(io.BytesIO(lire(c["url"]))).convert("RGB")
    if im.width < 600:
        raise ValueError("image trop petite")
    os.makedirs(os.path.dirname(dest), exist_ok=True); im.save(dest, quality=94)


def images_du_projet(pr):
    """Toutes les images demandées : plans, duos, vignettes et portraits du réseau."""
    for i, p in enumerate(pr.plans):
        for o in [p, p.get("gauche"), p.get("droite"), p.get("centre"), *p.get("noeuds", []), *p.get("marques", [])]:
            if isinstance(o, dict) and (o.get("image") or o.get("recherche")):
                yield i + 1, o


def credits(pr, infos):
    lg = ["CRÉDITS DES IMAGES", ""]; vus = set()
    with open(os.path.join(pr.sortie, "credits.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["plan", "fichier", "titre", "auteur", "licence", "source", "page"])
        for n, o in images_du_projet(pr):
            x = o.get("image", "")
            if o.get("source") == "ia":
                c = dict(titre="Illustration", auteur="générée par IA", licence="", source="", page="")
            else:
                c = infos.get(x) or dict(titre=o.get("legende") or x, auteur=o.get("credit", "À COMPLÉTER"), licence=o.get("licence", ""), source="", page="")
            w.writerow([n, x] + [c[k] for k in ("titre", "auteur", "licence", "source", "page")])
            if x not in vus:
                vus.add(x); lg.append("• " + ", ".join(y for y in (c["titre"], c["auteur"], c["licence"], c["source"], c["page"]) if y))
    lg += ["", "Fonds de carte : Natural Earth (domaine public)", "Musique et bruitages : DocumentaireFlow"]
    with open(os.path.join(pr.sortie, "credits.txt"), "w", encoding="utf8") as f:
        f.write("\n".join(lg) + "\n")


def completer(pr):
    infos = pr.charger("images.json") or {}; tous = list(images_du_projet(pr)); reste = []; panne = None; fait = 0
    for n, o in tous:
        x = o.get("image")
        if not x:
            reste.append(f"Plan {n} : donne un nom de fichier dans \"image\""); continue
        if os.path.exists(pr.fichier(x)):
            fait += 1; continue
        if o.get("source") == "ia" or not o.get("recherche") or panne:
            reste.append(f"Plan {n} : {x}" + (f"  → à générer : {o['invite']}" if o.get("invite") else "")); continue
        try:
            for c in chercher(o["recherche"])[:6]:
                try:
                    prendre(c, pr.fichier(x)); infos[x] = c; fait += 1; print(f"  {x} ← {c['titre']} ({c['licence']})"); break
                except (ValueError, OSError, Reseau):
                    continue
            else:
                reste.append(f"Plan {n} : rien trouvé pour « {o['recherche']} »")
        except Reseau as e:
            panne = str(e); reste.append(f"Plan {n} : {x}")
    barre("Photos", fait, len(tous)); pr.sauver("images.json", infos); credits(pr, infos)
    if panne:
        print("RÉSEAU BLOQUÉ :", panne, "\n  Autorise commons.wikimedia.org, upload.wikimedia.org et api.openverse.org, ou dépose les images à la main dans le dossier images.")
    for x in reste:
        print("  Manque", x)
    return not reste


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("projet"); ap.add_argument("--chercher"); ap.add_argument("--prendre", type=int); ap.add_argument("--vers")
    a = ap.parse_args(); pr = Projet(a.projet)
    try:
        if a.chercher:
            c = chercher(a.chercher); pr.sauver("candidats.json", c)
            for k, x in enumerate(c, 1):
                print(f"{k:2}. {x['titre'][:80]} | {x['auteur'][:40]} | {x['date']} | {x['licence']} | {x['l']}x{x['h']} | {x['page']}")
            print("Aucun résultat : essaie d'autres mots, en anglais." if not c else "")
        elif a.prendre:
            c = (pr.charger("candidats.json") or [])
            if not a.vers or not 1 <= a.prendre <= len(c):
                sys.exit("Indique un numéro de la dernière recherche et --vers images/nom.jpg")
            prendre(c[a.prendre - 1], pr.fichier(a.vers)); infos = pr.charger("images.json") or {}; infos[a.vers.replace("\\", "/")] = c[a.prendre - 1]; pr.sauver("images.json", infos); credits(pr, infos); print("Enregistré :", a.vers)
        else:
            sys.exit(0 if completer(pr) else 2)
    except Reseau as e:
        sys.exit(f"RÉSEAU BLOQUÉ : {e}")
    except ValueError as e:
        sys.exit(str(e))
