---
name: edit
description: Make an "edit", a TikTok-style montage cut to music. A line to camera while the music builds, then lots of shots landing on the beats. Use for "make an edit", "cut this to the music".
---

# Music edits

This is not Extraction 101's format: it's another tool from the same workshop.

## The recipe

1. **Music you are allowed to use.** `python3 beat.py musique <sound.mp3>` gives the tempo, the hits and the moment it takes off.
2. **A line of 4 to 5 s** during the build-up. Too short and you don't feel the build. You see the person say it from start to finish.
3. **Words appear when they are said**, never before, even if the person stutters.
4. **The transition**: the music sits well under the voice, rises over half a second, then the montage starts right on the hit.
5. **18 to 25 shots.** `python3 beat.py planche <video>` makes thumbnails with the time on them. Note the instant the gesture STARTS. Soft music: a cut every 0.7 to 2 s. Fast
   music: 0.3 to 0.9 s.
6. **A strong ending**: a gesture towards the camera.
7. **Check**: `python3 editref.py <video>`. At least 85% of the cuts on a hit.

## Learning from an edit that works

`python3 editref.py <link>` measures where its cuts land and makes a contact sheet. On five edits between 0.6 and 28 million views: about one cut per second, 89 to 100% of the
cuts on a hit, and almost no text besides the opening line.

## Settings

Example: `modeles/beat.json`. Every setting is documented at the top of `beat.py`. Run: `python3 beat.py <beat.json>`, output in `out/beat/`.
