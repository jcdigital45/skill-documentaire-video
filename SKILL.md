---
name: documentaireflow
description: Crée une vidéo documentaire en français avec l'IA, style tableau d'enquête (photos épinglées, cartes, fil, marques calées sur les mots), à partir d'un sujet, d'un script ou d'une voix off. À utiliser pour toute demande de documentaire ou de mini-documentaire YouTube. MP4 fini en 16:9 ou 9:16, 6 styles.
---

# DocumentaireFlow

Tu produis un documentaire complet : sujet, script vérifié, puis vidéo montée sur la voix off de la personne. À l'écran, un grand tableau d'enquête, dans l'un des 6 styles. Une caméra voyage d'un document à l'autre sans jamais couper, un fil relie les indices, et chaque marque apparaît sur le mot qui la concerne.

Parle français, simplement. La personne n'a rien à coder, à renommer ni à chercher.

## Où commencer

| La personne arrive avec | Commence à |
|---|---|
| rien, ou juste un thème | Étape 1 |
| un sujet précis | Étape 2 |
| un script fini | Étape 3, sans changer son texte |
| une voix off et son texte | Étape 3, puis 4 |
| une voix off sans texte | transcris-la si tu le peux, sinon demande le texte |

Si le master prompt DocumentaireFlow est dans la conversation, suis ses étapes et ses pauses. Ce fichier donne la partie technique.

## Étape 1 : trouver le sujet

Demande en un seul message ce qui manque : thème, durée, format, style visuel, ton, sous-titres. Valeurs par défaut : 1 minute, 16:9, ton enquête, voix enregistrée par la personne, sous-titres oui en 9:16 et non en 16:9.

Cherche sur le web, puis propose 8 sujets. Un bon sujet a une question que l'on veut résoudre, une surprise réelle et des images ou des lieux à montrer. Attends son choix.

## Étape 2 : enquêter et écrire

Lis `references/ecriture.md`. Trois sources sérieuses au minimum. Un fait douteux est écrit comme tel (« selon les récits ») ou supprimé. Livre le script seul, prêt à lire, puis la liste des faits avec leurs sources. Demande la voix off et attends.

## Étape 3 : préparer le projet

1. Crée un dossier de projet avec un sous-dossier `images`. Copie la voix dedans.
2. Lis `references/projet.md`, puis écris `projet.json` : un plan par phrase, avec le texte **exactement** comme il est lu. Si la voix s'écarte du script, corrige le texte.
3. **Choisis le style.** Demande lequel a servi à la dernière vidéo et prends-en un autre, sauf si la personne veut garder le sien. Présente-les avec `references/styles.jpg` si tu peux montrer une image.

| `style` | Décor | Va bien avec |
|---|---|---|
| `nuit` | tableau bleu nuit, papier crème, fil safran | énigmes, évasions |
| `liege` | liège clair, polaroids, scotch, fil rouge | enquêtes, faits divers, portraits |
| `archives` | bureau clair, fiches blanches, photos noir et blanc | politique, justice, histoire |
| `journal` | une de journal, photos tramées, rouge et noir | actualité, scandales |
| `neon` | écran noir, cyan et magenta | argent, technologie, arnaques en ligne |
| `bogolan` | terre rouge, motifs bogolan, indigo et or | histoire et royaumes d'Afrique |

4. Varie les plans. Jamais trois photos de suite. Le premier plan porte l'image ou le chiffre le plus fort. Mets `plein_ecran` sur une photo forte toutes les 15 à 20 secondes. Vise de vraies images sur au moins la moitié des plans, et pas plus d'un `document` tapé sur cinq : trop de texte fatigue. Dans un `reseau`, donne une `image` à chaque personne dès qu'elle existe.
5. Images : donne à chaque photo un champ `recherche` en anglais, avec un nom, un lieu et une date. Regarde les candidats avant de choisir :

```
python scripts/images.py projet.json --chercher "Cairo citadel 19th century photograph"
python scripts/images.py projet.json --prendre 2 --vers images/caire.jpg
```

6. **Ouvre chaque image.** Vérifie que c'est bien la bonne personne, le bon lieu, la bonne époque, et qu'il n'y a aucun filigrane. Place ensuite les `cible` à partir de ce que tu vois. Ne devine jamais une position.
7. Aucune image libre ? Utilise une carte, un document, une date, une citation ou un réseau : ces plans n'ont besoin d'aucune photo. Sinon, génère une illustration si tu as un outil pour ça, et mets `"source": "ia"`. Jamais de fausse photo d'une personne réelle.

Si le script annonce `RÉSEAU BLOQUÉ`, ne cherche pas à contourner. Dis à la personne d'autoriser les trois adresses affichées ou de déposer les images, et propose de remplacer ces plans par des plans sans photo.

## Étape 4 : monter

Besoins : Python 3.9+, ffmpeg. `pip install numpy opencv-python-headless pillow imageio-ffmpeg`. Facultatif, pour un calage au mot près : `pip install faster-whisper`.

```
python scripts/film.py projet.json --temps-max 240
```

- « À CONTINUER » : relance la même commande jusqu'à « TERMINÉ ». Le travail fait est gardé.
- Compte environ 4 minutes de calcul par minute de vidéo sur une petite machine. Montre la barre de progression à la personne.
- Pour voir un instant précis avant le rendu : `python scripts/moteur.py projet.json --image 12.5`
- Sans faster-whisper, le calage suit les silences : la voix doit marquer une courte pause entre les phrases.

## Étape 5 : contrôler avant de livrer

Lis `livraison/controle.txt` et **regarde** chaque `travail/planche_*.jpg`. Cherche : un visage ou un texte caché par un tampon ou une étiquette (donne-lui alors une `cible` sur une zone vide), un cercle à côté de sa cible, une image hors sujet, un texte trop petit, une faute. Corrige `projet.json`, relance. Aucune ligne ⚠️ ne doit rester sans explication.

Livre ensuite : `video.mp4`, les trois miniatures, `sous-titres.srt` et le texte de `credits.txt` à coller dans la description. Ajoute un titre YouTube et une description courte. Dis en clair ce qui reste incertain, comme un crédit marqué « À COMPLÉTER ».

## Règles

- Aucune accusation non prouvée contre une personne, aucune théorie présentée comme un fait, aucune violence montrée.
- Une citation entre guillemets est une vraie citation. Un document tapé (`type: document` avec `texte`) est un résumé : l'en-tête doit le dire, par exemple « Ce que dit la chronique ».
- Musique, bruitages et cartes sont fabriqués par le moteur : rien à créditer d'autre que les photos.
