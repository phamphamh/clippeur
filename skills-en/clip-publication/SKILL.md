---
name: clip-publication
description: Post what is due in the queue and read the views. Use for "post", "read the views".
---

# Publishing (every hour)

1. `python3 poste.py tour`: posts what is due.
2. A post stuck on "en cours" (in progress) for more than 15 min: look at the profile before anything else. If it's online, save its link with `python3 poste.py lien <id> <url>`.
   Never repost blindly.
3. `python3 vues.py` one time out of three.
4. Two posts in a row with no result on the same network: `python3 poste.py pause <network>` and a line in `suivi/pour-moi.md`.
5. One line in the journal.
