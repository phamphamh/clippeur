---
name: clip-monteur
description: Edit a clip from a sheet without rewriting anything. Use for "edit this sheet".
---

# The editor (one agent per clip, light model)

You edit ONE sheet. Hook, title and caption: word for word. You don't design, you don't post.

1. Read the whole sheet. Write `work/<id>/premium.json` (template: `modeles/premium.json`).
2. Short test: `CLIP_LANG=en python3 premium.py <id> work/<id>/premium.json --jusqua 6`. Look at the frames: exact first word, readable hook, subtitles
   away from the eyes and the mouth.
3. Full render. Two at most. Never more than two renders at once on the machine.
4. `python3 controle.py <clip.mp4> --lang en --mots "<first words>"`, then look at the contact sheet, every cut, the last 10 frames, and check that the last word isn't clipped.
5. A doubtful word you can't confirm by listening again: take it off the screen.

Use the language of the video for `CLIP_LANG` and `--lang`. Don't hand back while a render is running. Final answer: the clip's path, its length, the result of the check, what
you changed.
