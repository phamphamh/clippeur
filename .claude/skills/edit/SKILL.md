---
name: edit
description: Faire un « edit », un montage calé sur une musique façon TikTok. Une phrase face caméra pendant que la musique monte, puis plein de plans collés sur les coups. Invoquer sur « fais un edit », « monte ça sur la musique ».
---

# Les edits musique

Ce n'est pas le format d'Extraction 101 : c'est un autre outil du même atelier.

## La recette

1. **Une musique que tu as le droit d'utiliser.** `python3 beat.py musique <son.mp3>` donne le tempo, les coups et le moment où elle part.
2. **Une phrase de 4 à 5 s** pendant la montée. Trop courte, la montée ne se sent pas. On voit la personne la dire du début à la fin.
3. **Les mots s'affichent au moment où ils sont dits**, jamais avant, même si la personne bégaie.
4. **La transition** : la musique tourne nettement sous la voix, monte sur une demi-seconde, puis le montage démarre pile sur le coup.
5. **18 à 25 plans.** `python3 beat.py planche <video>` sort des vignettes avec l'heure dessus. On note l'instant où le geste COMMENCE.
   Musique douce : une coupe toutes les 0,7 à 2 s. Musique rapide : 0,3 à 0,9 s.
6. **Une fin marquante** : un geste vers la caméra.
7. **Vérifier** : `python3 editref.py <video>`. Au moins 85 % des coupes sur un coup de musique.

## Apprendre d'un edit qui marche

`python3 editref.py <lien>` mesure où tombent ses coupes et sort une planche. Sur cinq edits entre 0,6 et 28 millions de vues : environ une coupe par
seconde, 89 à 100 % des coupes sur un coup, et presque aucun texte à part la phrase du début.

## Le réglage

Un exemple : `modeles/beat.json`. Tous les réglages sont en tête de `beat.py`. Lancer : `python3 beat.py <beat.json>`, sortie dans `out/beat/`.
