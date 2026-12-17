# DossierFlow

**Donne un sujet et ta voix off. Récupère un documentaire monté, style tableau d'enquête, pour YouTube ou en vertical.**

DossierFlow est un skill gratuit, 100 % en français, pour agents IA. Il enquête, écrit le script, puis monte la vidéo : photos épinglées, cartes animées, fil qui relie les indices, cercles et tampons calés sur tes mots, musique, bruitages et sous-titres.

![Les 6 styles de DossierFlow](references/styles.jpg)

## Comment ça marche

| | Étape | Ce qui se passe |
|:-:|---|---|
| **1** | **Le prompt** | Colle le [master prompt](PROMPT-MAITRE.md). Il te demande le thème, la durée, le format et le style. |
| **2** | **Le sujet** | Il te propose 8 sujets. Tu choisis, ou tu donnes le tien. |
| **3** | **Le script** | Il enquête, écrit le texte à lire et donne la source de chaque fait. |
| **4** | **Ta voix** | Tu enregistres le texte et tu envoies le MP3. |
| **5** | **Le montage** | Il cale chaque image sur ta voix, contrôle le résultat et te livre la vidéo. |

## Les 6 styles

| Style | Décor | Va bien avec |
|---|---|---|
| `nuit` | tableau bleu nuit, fil safran | énigmes, évasions |
| `liege` | liège, polaroids, scotch, fil rouge | enquêtes, portraits |
| `archives` | fiches blanches, photos noir et blanc | politique, justice |
| `journal` | une de presse, rouge et noir | actualité, scandales |
| `neon` | écran noir, cyan et magenta | argent, technologie |
| `bogolan` | terre rouge, motifs africains | histoire d'Afrique |

## Ce que tu reçois

- La vidéo MP4 en 1920x1080 ou 1080x1920
- 3 miniatures
- Les sous-titres `.srt`
- Les crédits des images, à coller dans ta description
- Un contrôle qualité : volume, calage, images manquantes

## Installation

### Claude (application)

1. Télécharge le plugin **[dossierflow.plugin](https://github.com/jcdigital45/DossierFlow/raw/main/telecharger/dossierflow.plugin)** ou le skill **[dossierflow.skill](https://github.com/jcdigital45/DossierFlow/raw/main/telecharger/dossierflow.skill)**. Un seul des deux suffit.
2. Ajoute-le dans Claude.

### Claude Code

```bash
git clone https://github.com/jcdigital45/DossierFlow .claude/skills/dossierflow
```

### Gemini CLI

```bash
gemini skills install https://github.com/jcdigital45/DossierFlow
```

### Google Antigravity

Dans le dossier de ton projet :

```bash
git clone https://github.com/jcdigital45/DossierFlow .agents/skills/dossierflow
```

### Autre agent IA

Donne-lui le lien de cette page et demande-lui de lire `SKILL.md`. Il doit pouvoir exécuter du Python.

## Prérequis

Python 3.9+ et FFmpeg, puis :

```bash
pip install -r requirements.txt
```

Facultatif, pour un calage au mot près : `pip install faster-whisper`.

## Les photos

Elles viennent de Wikimedia Commons et d'Openverse, sous licence libre. Si ton agent dit que le réseau est bloqué, autorise dans ses réglages :

- `commons.wikimedia.org`
- `upload.wikimedia.org`
- `api.openverse.org`

Sinon, dépose tes propres images, ou demande une vidéo sans photo : cartes, dates, documents et citations suffisent.

## Deux conseils pour ta voix

- Lis le texte exactement comme il est écrit.
- Fais une petite pause entre les phrases.

## Licence

MIT : utilise, partage et modifie librement, en gardant la mention de l'auteur. Voir [LICENSE](LICENSE). Les polices incluses et les photos téléchargées gardent leur propre licence.

Créé par Jean-Claude, **JC DIGITAL** : [youtube.com/@JCTECH2](https://youtube.com/@JCTECH2)
