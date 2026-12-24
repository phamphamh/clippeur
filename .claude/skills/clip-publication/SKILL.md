---
name: clip-publication
description: Poster ce qui est dû dans la file et relever les vues. Invoquer sur « poste », « relève les vues ».
---

# La publication (chaque heure)

1. `python3 poste.py tour` : poste ce qui est dû.
2. Un envoi resté « en cours » plus de 15 min : regarde le profil avant toute chose. S'il est en ligne, note son lien. Ne reposte jamais
   à l'aveugle.
3. `python3 vues.py` une fois sur trois.
4. Deux envois de suite sans résultat sur le même réseau : `python3 poste.py pause <réseau>` et une ligne dans `suivi/pour-moi.md`.
5. Une ligne au journal.
