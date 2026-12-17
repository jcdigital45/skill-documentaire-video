# DocumentaireFlow : skill gratuit pour créer des vidéos documentaires avec l'IA

**Donne un sujet et ta voix off. Récupère une vidéo documentaire montée, style tableau d'enquête, pour YouTube, TikTok ou Reels.**

DocumentaireFlow est un **skill documentaire** gratuit, 100 % en français, pour Claude, Gemini, Antigravity et les autres agents IA. Il enquête, écrit le script, puis fait le montage : photos épinglées, cartes animées, fil qui relie les indices, cercles et tampons calés sur tes mots, musique, bruitages et sous-titres.

![Skill documentaire DocumentaireFlow : les 6 styles de vidéo documentaire](references/styles.jpg)

**Aller vite :** [Télécharger](#installer-le-skill-documentaire) · [Master prompt](PROMPT-MAITRE.md) · [Les 6 styles](#les-6-styles-de-vidéo-documentaire) · [Questions fréquentes](#questions-fréquentes) · [English](#in-english)

## Comment créer une vidéo documentaire avec l'IA

| | Étape | Ce qui se passe |
|:-:|---|---|
| **1** | **Le prompt** | Colle le [master prompt](PROMPT-MAITRE.md). Il te demande le thème, la durée, le format et le style. |
| **2** | **Le sujet** | Il te propose 8 sujets. Tu choisis, ou tu donnes le tien. |
| **3** | **Le script** | Il enquête, écrit le texte à lire et donne la source de chaque fait. |
| **4** | **Ta voix** | Tu enregistres le texte et tu envoies le MP3. |
| **5** | **Le montage** | Il cale chaque image sur ta voix, contrôle le résultat et te livre la vidéo. |

## Les 6 styles de vidéo documentaire

| Style | Décor | Va bien avec |
|---|---|---|
| `nuit` | tableau bleu nuit, fil safran | énigmes, évasions |
| `liege` | liège, polaroids, scotch, fil rouge | enquêtes, portraits |
| `archives` | fiches blanches, photos noir et blanc | politique, justice |
| `journal` | une de presse, rouge et noir | actualité, scandales |
| `neon` | écran noir, cyan et magenta | argent, technologie |
| `bogolan` | terre rouge, motifs africains | histoire d'Afrique |

## Ce que tu reçois

- La vidéo MP4 en 1920x1080 (YouTube) ou 1080x1920 (Shorts, TikTok, Reels)
- 3 miniatures
- Les sous-titres `.srt`
- Les crédits des images, à coller dans ta description
- Un contrôle qualité : volume, calage, images manquantes

## Installer le skill documentaire

### Claude (application)

1. Télécharge le plugin **[documentaireflow.plugin](https://github.com/jcdigital45/skill-documentaire-video/raw/main/telecharger/documentaireflow.plugin)** ou le skill **[documentaireflow.skill](https://github.com/jcdigital45/skill-documentaire-video/raw/main/telecharger/documentaireflow.skill)**. Un seul des deux suffit.
2. Ajoute-le dans Claude.

### Claude Code

```bash
git clone https://github.com/jcdigital45/skill-documentaire-video .claude/skills/documentaireflow
```

### Gemini CLI

```bash
gemini skills install https://github.com/jcdigital45/skill-documentaire-video
```

### Google Antigravity

Dans le dossier de ton projet :

```bash
git clone https://github.com/jcdigital45/skill-documentaire-video .agents/skills/documentaireflow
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

## Questions fréquentes

### Comment faire un documentaire avec l'IA gratuitement ?

Le skill est gratuit. Il te faut un agent IA capable d'exécuter du Python, par exemple Claude ou Gemini CLI, avec les limites de ton propre compte. Colle le master prompt, choisis un sujet, enregistre ta voix : le montage se fait tout seul.

### Faut-il savoir monter une vidéo ou coder ?

Non. Tu réponds à quelques questions et tu enregistres ta voix.

### Puis-je faire des documentaires pour YouTube, TikTok et Reels ?

Oui. Choisis le format horizontal 16:9 ou vertical 9:16 au début.

### Sur quels sujets ?

Histoire, énigmes, royaumes d'Afrique, argent, batailles, inventions, actualité expliquée. Tu peux aussi donner ton propre sujet.

### Dois-je utiliser ma propre voix ?

C'est le mieux, mais une voix IA marche aussi. Lis le texte exactement comme il est écrit et fais une petite pause entre les phrases.

### Puis-je utiliser mes vidéos sur une chaîne monétisée ?

Tes vidéos t'appartiennent. La musique et les bruitages sont fabriqués par le skill. Pour les photos, recopie les crédits dans ta description. YouTube applique ensuite ses propres règles de monétisation.

## In English

**DocumentaireFlow is a free documentary video skill for AI agents** (Claude, Claude Code, Gemini CLI, Antigravity). Give it a topic and a voiceover: it researches, writes the script and edits an evidence-board style documentary with maps, photos, captions, music and sound effects. 6 visual styles, 16:9 or 9:16. The instructions are in French.

## Licence

Gratuit : utilise et partage librement, en gardant la mention de l'auteur. La modification et la revente ne sont pas autorisées sans accord. Voir [LICENSE](LICENSE). Les polices incluses et les photos téléchargées gardent leur propre licence.

Créé par Jean-Claude, **JC DIGITAL** : [youtube.com/@JCTECH2](https://youtube.com/@JCTECH2) · [jcdigitalpro.com](https://jcdigitalpro.com)
