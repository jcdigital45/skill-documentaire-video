# Le fichier projet.json

```json
{
  "titre": "L'homme qui a fait chuter l'or",
  "format": "16:9",
  "voix": "voix.mp3",
  "style": "liege",
  "ambiance": "enquete",
  "sous_titres": false,
  "miniature": { "image": "images/atlas.jpg", "textes": ["Il a ruiné l'or", "Trop riche ?", "60 000 hommes"], "cercle": [0.4, 0.2, 0.2, 0.3] },
  "plans": []
}
```

- `format` : `16:9` ou `9:16`
- `style` : `nuit`, `liege`, `archives`, `journal`, `neon`, `bogolan`, ou `auto` (choisi d'après le titre)
- `parcours` : facultatif, change le trajet de la caméra : `zigzag`, `escalier`, `descente`, `vague`. En 9:16, la caméra descend toujours.
- `graine` : facultatif, un mot ou un nombre. Change la disposition et les papiers d'arrière-plan sans changer le style.
- `ambiance` (musique seulement) : `enquete`, `sombre`, `epique`, `calme`. Ou `"musique": "fichier.mp3"` pour une musique dont la personne a les droits.
- `traitement` des photos : `ancien` (tons chauds), `nb` (noir et blanc), `trame` (journal), `froid` (bleuté) ou `naturel` (couleurs d'origine). Chaque style a le sien par défaut. Se règle pour tout le film ou plan par plan.
- `langue` : `fr` par défaut, utile seulement avec faster-whisper.
- `miniature.textes` : 2 à 4 mots chacun, différents du titre.

## Les plans

Chaque plan a une `phrase` (le texte lu) et un `type`.

| type | champs |
|---|---|
| `photo` | `image`, `recherche`, `legende`, `plein_ecran` (true : l'image remplit l'écran), `source: "ia"` et `invite` pour une illustration |
| `document` | `image` d'un vrai document, **ou** `texte` et `entete` pour une page tapée |
| `date` | `valeur` (année), `mot`, `legende`. Toute année va ici, pas dans `compteur` |
| `compteur` | `valeur`, `depart`, `avant`, `apres` (unité), `mot`, `legende` |
| `citation` | `texte`, `auteur`. Les mots suivent la voix si le texte est dans la phrase |
| `carte` | `points` [{`nom`, `lon`, `lat`, `mot`, `note`}], `trajet` (true), `pays` (noms français ou codes), `mot_pays`, `cadre` [lon min, lat min, lon max, lat max] |
| `reseau` | `centre` {`nom`, `role`, `image`}, `noeuds` (6 au plus) [{`nom`, `role`, `image`, `mot`}] |
| `duo` | `gauche` et `droite` {`image`, `legende`, `recherche`}, plus `mot` dans `droite` |
| `titre` | `texte`, `sous_titre` : chapitre ou fin |

`mot` : un mot ou une expression de la phrase, écrit pareil. L'élément apparaît à cet instant.
Les frontières des cartes sont celles d'aujourd'hui : pour un ancien empire, place des villes plutôt que de colorier un pays.

Image trouvée à la main : ajoute `credit` et `licence` au plan, ils iront dans les crédits.

## Les marques

À mettre dans `"marques": []` sur les plans photo, document, date, compteur, carte ou titre. Deux par plan suffisent.

| type | effet | champs |
|---|---|---|
| `cercle` | cercle rouge au feutre | `cible` |
| `fleche` | flèche vers la cible | `cible` |
| `souligne` | surligneur jaune | `cible` : zone, ou l'extrait exact d'un document tapé |
| `tampon` | coup de tampon | `texte` (1 à 3 mots) |
| `etiquette` | nom tapé lettre par lettre | `texte`, `note` |
| `vignette` | petite photo ajoutée | `image`, `legende`, `recherche` |
| `zoom` | la caméra se rapproche | `cible`, `zoom` (1.2 à 2) |

`cible` : `[gauche, haut, largeur, hauteur]`, en fraction de l'image entre 0 et 1. Exemple : un visage au centre en haut, `[0.4, 0.1, 0.2, 0.3]`.
Toute marque accepte aussi `mot` et `zoom`.

Un exemple complet, sans aucune photo, se trouve dans `exemple-projet.json`.
