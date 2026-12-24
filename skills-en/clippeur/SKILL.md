---
name: clippeur
description: Pick a moment in a long video, edit it into a subtitled vertical clip, check it, publish it and learn from the views. Use for "make a clip", "run the day", "what worked", or in any scheduled run of this repo.
---

# Clippeur: clips picked, edited, posted and judged without me

The principle: **when a clip fails, it's almost always the moment that was wrong, not the editing.** So the time goes into picking.

## Who does what

| Role | Skill | When |
|---|---|---|
| Manager | `/clip-gerant` | morning: reads the views, writes a hypothesis, orders the clips |
| Designer | `/clip-concepteur` | finds the moment and writes a full clip sheet |
| Editor | `/clip-monteur` | edits the sheet as written |
| Checker | `/clip-controleur` | a fresh agent that looks for what's wrong |
| Publishing | `/clip-publication` | every hour: posts what's due, reads the views |

One agent, one job. Whoever edits a clip never judges it.

Two more skills: `/types-de-clips` (which format fits a moment) and `/edit` (edits cut to music).

## Commands

| Command | Role |
|---|---|
| `python3 clip.py fetch <url> [--section 600-700]` | downloads the source into `work/<id>/` |
| `python3 clip.py transcribe <id> --lang en` | word-by-word transcript, done locally |
| `python3 premium.py <id> <premium.json> [--jusqua 8]` | edits the clip into `out/<id>/premium/` (`--jusqua 8`: first 8 s only) |
| `python3 controle.py <clip.mp4> --lang en --mots "first words"` | measures the clip and makes a contact sheet |
| `python3 poste.py ajoute …` then `python3 poste.py tour` | the publishing queue |
| `python3 vues.py` | saves the views to `suivi/vues/<day>.json` |

Every `premium.json` setting is documented at the top of `premium.py`. Example: `modeles/premium.json`.

## Rules of a good clip

1. **It starts exactly on the first word.** No "so, um": the hook itself is the first sentence.
2. **A written hook** says what's going on, 3 to 5 s at the start. Never right at the top: the TikTok and YouTube interface hides it.
3. **Silences are cut**, except a laugh or the pause right before the punchline.
4. **You always see who is talking.** Fast exchange: split screen.
5. **Subtitles of 1 or 2 words**, shown when the word is said, never before. Never over the eyes or the mouth.
6. **Swear words are starred** on screen, in the title and in the caption.
7. **The clip makes sense on its own** and ends on a punchline or a reaction. 20 to 45 s.
8. **The title and hook claim nothing beyond what is said.** Inside quotes: word for word.
9. Never a link in the caption. Never "subscribe": tried on three clips, all three started three times slower.

## Rights

Clipping someone else's video is still using their content. Ask when possible, credit the source, never erase a logo, and take a clip down as soon as you're
asked. A source that has blocked a clip goes on the "forbidden" list in `modeles/compte.md` and never leaves it.
