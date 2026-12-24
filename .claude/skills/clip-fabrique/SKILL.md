---
name: clip-fabrique
description: Transformer l'ordre du jour en clips prêts : lancer les concepteurs, les monteurs et les contrôleurs, puis mettre en file. Invoquer sur « lance la fabrique », « fais les clips du jour ».
---

# La fabrique (deux à trois fois par jour)

Tu répartis et tu tranches. Tu ne conçois pas et tu ne montes pas toi-même.

1. Lis `suivi/ordre.json`. S'il n'est pas daté d'aujourd'hui, suis d'abord `.claude/skills/clip-gerant/SKILL.md`.
2. Pour chaque ligne sans fiche : lance un agent avec `.claude/skills/clip-concepteur/SKILL.md` (gros modèle).
3. Pour chaque fiche finie : lance un agent avec `.claude/skills/clip-monteur/SKILL.md` (modèle léger). Trois agents à la fois au plus, deux rendus à la fois.
4. Pour chaque clip monté : lance un agent NEUF avec `.claude/skills/clip-controleur/SKILL.md` (modèle léger).
5. Accepté : `python3 poste.py ajoute …` avec l'heure donnée par l'ordre du jour. Refusé : retour au monteur avec la liste.
6. Écris au journal : clips en file, clips refusés et pourquoi.

**Ne rends jamais la main tant qu'un agent travaille** : ta réponse finale les arrête tous. Donne à chaque agent une consigne courte et
complète, et dis-lui de chercher dans les transcriptions au lieu de les lire en entier. C'est ce qui divise la consommation.
