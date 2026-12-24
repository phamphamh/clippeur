---
name: types-de-clips
description: Catalogue of clip formats that work (the shock line, the split-screen reaction, the long one carried by music, the live fail, the duel). Use when a moment has been found and you need to choose how to show it, or for "what type of clip".
---

# Types of clips

Choosing a clip = choosing a moment **and** a type. A type is named after a situation, never after a person. When you spot a new winner, file it under a type or
open a new one.

## A. The shock line (Extraction 101's type)

- **When**: a long interview where the person drops a strong line, a confession, a comeback.
- **Form**: 7 to 45 s. Written hook at the start, subtitles under the face, end on the punchline.
- **What works**: someone everybody knows, a second character in the scene, their raw words quoted in the title, and a punchline where they are the one who loses. The
  French billionaire Xavier Niel telling how he failed to buy the TV channel M6: 953,000 views on TikTok.
- **What fails**: the famous name alone, the number alone, the summary with no comeback line.
- **Settings**: `"hook_secondes": 5`, or 99 to keep the title on screen throughout.
- **Trap**: the wide shot often shows the host while the guest talks. Start where you can see the guest.

## B. The split-screen reaction

- **When**: the person watches or lives something you can show, and their face is worth it.
- **Form**: the person on top, what they're watching below. 13 to 50 s.
- **Gaming variant**: webcam enlarged on top, game cropped below, subtitles on the seam. Setting: `"zones": [[x, y, height], [x, y, height]]`. Check that the
  webcam doesn't move during the passage.

## C. The long one carried by music

- **When**: an interesting topic that's hard to listen to as is. The music keeps people in.
- **Form**: one person, a title for about 6 s, 1 or 2 word subtitles throughout, music clearly present under the voice, a small zoom on the strong words.
- **Settings**: `musique`, `sous_titres`, `hook_secondes`, `hook_y`, `etalonnage`.
- **Trap**: too long. Cut the rambling and end on the punchline.

## D. The live fail

- **When**: someone filmed in a wide shot messes something up on camera. It makes sense without sound.
- **Form**: the line before, the fail, their face right after, the reaction of whoever is filming. 20 to 30 s.
- **Settings**: passages without speech are cut by hand with `"morceaux"`.
- **Trap**: the transcript invents sentences over laughter. Remove them with `"remplace"`.

## E. The duel

- **When**: you want a contrast that reads in one second, without listening to anything.
- **Form**: two images one above the other, a short line in the middle, music. About 10 s.
- **Rule**: compare situations, never mock a small account or a vulnerable person.

## Finding the moment without watching everything

`yt-dlp -J <url>`, field `heatmap`: a sharp peak (1.0 when the rest sits at 0.2) is a good candidate. Then `python3 clip.py fetch <url> --section a-b` downloads only
that passage.
