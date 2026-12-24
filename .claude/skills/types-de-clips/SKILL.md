---
name: types-de-clips
description: Catalogue des formes de clips qui marchent (la phrase choc, la réaction en écran coupé, le long porté par la musique, la chute en direct, le duel). Invoquer quand on a trouvé un moment et qu'il faut choisir comme le montrer, ou sur « quel type de clip ».
---

# Les types de clips

Choisir un clip = choisir un moment **et** un type. Un type porte le nom d'une situation, jamais d'une personne. Un nouveau gagnant repéré :
on le range dans un type, ou on en ouvre un.

## A. La phrase choc (le type d'Extraction 101)

- **Quand** : une interview longue où la personne lâche une phrase forte, un aveu, une réplique.
- **Forme** : 7 à 45 s. Accroche écrite au début, sous-titres sous le visage, on finit sur la chute.
- **Ce qui marche** : quelqu'un que tout le monde connaît, un deuxième personnage dans la scène, ses mots crus entre guillemets dans le titre,
  et une chute où c'est lui qui perd. « Xavier Niel a voulu racheter M6 […] "j'ai reperdu" » : 953 000 vues sur TikTok.
- **Ce qui tombe** : le nom connu tout seul, le chiffre tout seul, le bilan sans réplique.
- **Réglages** : `"hook_secondes": 5`, ou 99 pour garder le titre tout le long.
- **Piège** : le plan large montre souvent l'animateur pendant que l'invité parle. Démarrer là où on voit l'invité.

## B. La réaction en écran coupé

- **Quand** : la personne regarde ou vit quelque chose qui se montre, et sa tête vaut le coup.
- **Forme** : la personne en haut, ce qu'elle regarde en bas. 13 à 50 s.
- **Variante jeu vidéo** : la webcam agrandie en haut, le jeu recadré en bas, les sous-titres sur la jointure.
  Réglage : `"zones": [[x, y, hauteur], [x, y, hauteur]]`. Vérifier que la webcam ne bouge pas dans le passage.

## C. Le long porté par la musique

- **Quand** : un sujet intéressant mais dur à écouter tel quel. La musique fait tenir.
- **Forme** : une seule personne, un titre d'environ 6 s, des sous-titres de 1 ou 2 mots tout le long, une musique présente sous la voix, un
  petit zoom sur les mots forts.
- **Réglages** : `musique`, `sous_titres`, `hook_secondes`, `hook_y`, `etalonnage`.
- **Piège** : trop long. Couper le radotage et finir sur la chute.

## D. La chute en direct

- **Quand** : quelqu'un filmé en plan large rate quelque chose devant la caméra. Ça se comprend sans le son.
- **Forme** : la phrase d'avant, la chute, sa tête juste après, la réaction de celui qui filme. 20 à 30 s.
- **Réglages** : les passages sans parole se coupent à la main avec `"morceaux"`.
- **Piège** : la transcription invente des phrases sur les rires. Les retirer avec `"remplace"`.

## E. Le duel

- **Quand** : on veut montrer un contraste qui se lit en une seconde, sans rien écouter.
- **Forme** : deux images l'une sur l'autre, une phrase courte au milieu, une musique. 10 s environ.
- **Règle** : comparer des situations, jamais se moquer d'un petit compte ou d'une personne fragile.

## Trouver le moment sans tout regarder

`yt-dlp -J <url>`, champ `heatmap` : un pic net (1,0 quand le reste est à 0,2) est un bon candidat. Ensuite
`python3 clip.py fetch <url> --section a-b` ne télécharge que ce passage.
