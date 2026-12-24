# Clippeur

**Français** · [English](README.en.md)

Un Claude qui choisit des moments dans des vidéos longues, monte les clips, les contrôle, les poste, lit les vues et réécrit ses règles
le lendemain. C'est la version partageable du système derrière [Extraction 101](https://www.youtube.com/@extraction_101) :
presque 8 millions de vues en 28 jours sur TikTok et YouTube.

## Le plus rapide

Ouvre Claude Code dans ce dossier et colle :

> Lis le README et le skill clippeur. Installe ce qui manque sur mon Mac en me demandant avant chaque installation. Pose-moi 5 questions, une par
> une, pour remplir `modeles/compte.md` : mon sujet, mon public, mes sources, mes comptes, mon rythme. Puis fais un seul clip avec moi,
> du choix du moment au contrôle, sans rien poster.

## Ce qu'il faut

- Un Mac (le repérage des visages utilise Vision d'Apple) et les outils Xcode : `xcode-select --install`
- [Claude Code](https://claude.com/claude-code)
- `brew install ffmpeg yt-dlp whisper-cpp node`
- `pip3 install pillow torch torchaudio` (et `librosa scipy` pour `/edit`)
- Le modèle whisper `ggml-large-v3-turbo-q5_0.bin` ([ici](https://huggingface.co/ggerganov/whisper.cpp/tree/main)), dans `modeles-whisper/`
- `cd montage && npm ci`
- Le fichier de réglages : `cp .env.example .env` (la langue de tes vidéos y est déjà sur `fr`)
- Un compte [Post for Me](https://www.postforme.dev) pour publier, et sa clé dans `.env` (copie `.env.example`)

Vérifier : `python3 -m pytest -q tests`

## Ce qu'il y a dedans

Les 9 skills sont dans `.claude/skills/` en français, et dans `skills-en/` en anglais. Claude Code les voit tout seul quand tu l'ouvres dans ce dossier.

| | |
|---|---|
| `/clippeur` | la méthode et les règles d'un bon clip, le skill à lire en premier |
| `/clip-gerant` | le « CEO IA » : lit les vues, écrit et juge ses hypothèses, commande les clips |
| `/clip-fabrique` | répartit le travail entre les agents |
| `/clip-concepteur` | trouve le moment et écrit la fiche |
| `/clip-monteur` | monte la fiche |
| `/clip-controleur` | cherche ce qui cloche avant publication |
| `/clip-publication` | poste et relève les vues |
| `/types-de-clips` | le catalogue des formes qui marchent |
| `/edit` | les montages calés sur une musique (`beat.py`, `editref.py`) |
| `suivi/hypotheses.md` | la mémoire, avec ce que mon compte a déjà appris |
| `modeles/` | une fiche de compte, une fiche de clip, un ordre du jour, un réglage de montage |
| `clip.py`, `premium.py`, `montage/` | la transcription et le montage (Remotion) |
| `controle.py`, `poste.py`, `vues.py` | le contrôle, la file de publication, le relevé des vues |
| `auto/` | les rendez-vous automatiques du Mac |

## Le laisser tourner seul

Seulement quand quelques clips faits à la main te plaisent : `auto/installe.sh`. Le Mac doit rester allumé et branché.
Tout arrêter : `touch auto/STOP`. Tout enlever : `auto/installe.sh retire`.

## À savoir avant

- Clipper la vidéo d'un autre, c'est utiliser son contenu. Demande l'accord quand tu peux, cite la source, retire un clip si on te le demande.
  Deux de mes Shorts ont été bloqués par les ayants droit.
- Remotion est gratuit pour une personne ou une petite équipe, payant au-delà : https://remotion.dev/license
- Cette version partageable a été extraite de mon système. Le montage, le contrôle et les tests ont été vérifiés dessus ; la publication
  utilise les mêmes appels que la mienne, mais essaie-la d'abord avec `python3 poste.py tour --essai`.
