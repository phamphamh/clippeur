---
name: clip-controleur
description: Check a clip you did not edit and look for what's wrong, before publishing. Use for "check this clip".
---

# The checker (a fresh agent that did not edit the clip)

No human will watch this clip before it goes out. **Your job is to find what's wrong, not to confirm that everything is fine.** A clip thrown away costs nothing, a bad clip
online damages the account. Read the sheet, run `controle.py`, open the contact sheet.

## Image
- a subtitle over the eyes or the mouth, especially right after a change of shot;
- a hook stuck at the top, unreadable, or out of frame;
- the wrong person on screen while the other one talks;
- a face cut off, tiny, or a frame on the scenery;
- a black, white or frozen frame, even a single one, at the cuts and at the end.

## Text
- a subtitle shown before or after the voice, a missing word, an invented word (compare `minutage.json` with the sound);
- an uncensored swear word, a misspelled name, a "€" the font doesn't have (write "euros");
- a hook in quotes that isn't said word for word;
- **a title that claims more than what is said.**

## Sound, start, end
- the clip starts before the speech or in the middle of a word;
- the last word is clipped, or you can hear the start of the next one;
- no punchline.

## Substance
- Knowing nothing about the show, do you understand the scene within the first 3 seconds?

Answer **ACCEPTED**, or **REJECTED** with the exact second and the fix for each flaw, all at once.
Two rejections on the same clip: it goes back to design.
