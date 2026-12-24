---
name: clippeur
description: Choisir un moment dans une vidéo longue, le monter en clip vertical sous-titré, le contrôler, le publier et apprendre des vues. Invoquer sur « fais un clip », « lance la journée », « qu'est-ce qui a marché », ou dans tout passage automatique du dépôt.
---

# Clippeur : des clips choisis, montés, postés et jugés sans moi

Le principe : **un clip qui rate, c'est presque toujours le moment choisi, pas le montage.** Le temps va donc au choix.

## Qui fait quoi

| Rôle | Skill | Quand |
|---|---|---|
| Gérant | `/clip-gerant` | le matin : lit les vues, écrit une hypothèse, commande les clips |
| Concepteur | `/clip-concepteur` | trouve le moment et écrit une fiche complète |
| Monteur | `/clip-monteur` | monte la fiche telle quelle |
| Contrôleur | `/clip-controleur` | un agent neuf, qui cherche ce qui cloche |
| Publication | `/clip-publication` | chaque heure : poste ce qui est dû, relève les vues |

Un agent = un métier. Celui qui monte ne juge jamais son propre clip.

Deux skills en plus : `/types-de-clips` (quelle forme donner à un moment) et `/edit` (les montages calés sur une musique).

## Les commandes

| Commande | Rôle |
|---|---|
| `python3 clip.py fetch <url> [--section 600-700]` | télécharge la source dans `work/<id>/` |
| `python3 clip.py transcribe <id> --lang fr` | transcrit mot par mot, en local |
| `python3 premium.py <id> <premium.json> [--jusqua 8]` | monte le clip dans `out/<id>/premium/` |
| `python3 controle.py <clip.mp4> --lang fr --mots "premiers mots"` | mesure le clip et sort une planche d'images |
| `python3 poste.py ajoute …` puis `python3 poste.py tour` | la file de publication |
| `python3 vues.py` | relève les vues dans `suivi/vues/<jour>.json` |

Tous les réglages de `premium.json` sont en tête de `premium.py`. Un exemple : `modeles/premium.json`.

## Les règles d'un bon clip

1. **Il démarre pile sur le premier mot.** Pas de « alors euh » : l'accroche elle-même est la première phrase.
2. **Une accroche écrite** dit ce qui se passe, 3 à 5 s au début. Jamais collée tout en haut : l'interface de TikTok et de YouTube la cache.
3. **Les blancs sont coupés**, sauf un rire ou le silence juste avant la chute.
4. **On voit toujours celui qui parle.** Échange rapide : écran coupé en deux.
5. **Sous-titres de 1 ou 2 mots**, affichés quand le mot est dit, jamais avant. Jamais sur les yeux ni sur la bouche.
6. **Les gros mots sont étoilés** à l'écran, dans le titre et dans la légende.
7. **Le clip se comprend seul** et finit sur une chute ou une réaction. 20 à 45 s.
8. **Le titre et l'accroche n'affirment rien de plus que ce qui est dit.** Entre guillemets : mot pour mot.
9. Jamais de lien dans la légende. Jamais de « abonne-toi » : essayé trois fois, trois départs trois fois plus lents.

## Les droits

Clipper la vidéo d'un autre reste de l'usage de son contenu. Demander l'accord quand c'est possible, citer la source, ne jamais
effacer un logo, et retirer un clip dès qu'on le demande. Une source qui a déjà bloqué un clip va dans la liste « interdites »
de `modeles/compte.md` et n'en sort plus.
