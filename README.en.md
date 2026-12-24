# Clippeur

[Français](README.md) · **English**

A Claude that picks moments in long videos, edits the clips, checks them, posts them, reads the views and rewrites its own rules the next day. This is the
shareable version of the system behind [Extraction 101](https://www.youtube.com/@extraction_101), a French account: almost 8 million views in 28 days
on TikTok and YouTube.

## Fastest way in

In your terminal:

```
git clone https://github.com/phamphamh/clippeur && cd clippeur && cp -R skills-en/ .claude/skills/ && claude
```

(The `cp` swaps the French skills for the English ones. Skip it if you want French.)

Then paste this into Claude Code:

> Read README.en.md and the clippeur skill. Install whatever is missing on my Mac, asking me before each install. Then ask me 5 questions, one at a time, to fill
> in `modeles/compte.md` (template: `modeles/en/compte.md`): my topic, my audience, my sources, my accounts, my pace. Set `CLIP_LANG` in `.env` to the language of my videos. Then make a single clip with
> me, from picking the moment to the final check, without posting anything.

## What you need

- A Mac (face detection uses Apple Vision) and the Xcode tools: `xcode-select --install`
- [Claude Code](https://claude.com/claude-code)
- `brew install ffmpeg yt-dlp whisper-cpp node`
- `pip3 install pillow torch torchaudio` (plus `librosa scipy` for `/edit`)
- The whisper model `ggml-large-v3-turbo-q5_0.bin` ([here](https://huggingface.co/ggerganov/whisper.cpp/tree/main)), in `modeles-whisper/`
- `cd montage && npm ci`
- The settings file: `cp .env.example .env`, then set `CLIP_LANG=en`
- A [Post for Me](https://www.postforme.dev) account to publish, with its key in `.env` (copy `.env.example`)

Check: `python3 -m pytest -q tests`

## What's inside

The 9 skills exist in both languages: French in `.claude/skills/`, English in `skills-en/`. The commands are the same.

| | |
|---|---|
| `/clippeur` | the method and the rules of a good clip, read this one first |
| `/clip-gerant` | the "AI CEO": reads the views, writes and judges its hypotheses, orders the clips |
| `/clip-fabrique` | the factory: splits the work between agents |
| `/clip-concepteur` | the designer: finds the moment and writes the clip sheet |
| `/clip-monteur` | the editor: edits the sheet as written |
| `/clip-controleur` | the checker: looks for what's wrong before publishing |
| `/clip-publication` | posts and reads the views |
| `/types-de-clips` | the catalogue of clip formats that work |
| `/edit` | edits cut to music (`beat.py`, `editref.py`) |
| `suivi/hypotheses.md` | the memory ([English](suivi/hypotheses.en.md)), with what my account already learned |
| `modeles/` | templates: account, clip sheet, daily order, edit settings (English in `modeles/en/`) |
| `clip.py`, `premium.py`, `montage/` | transcription and editing (Remotion) |
| `controle.py`, `poste.py`, `vues.py` | the check, the publishing queue, the view counts |
| `auto/` | the scheduled runs on your Mac |

File names, code comments and command output are in French. Claude reads them fine.

## Letting it run on its own

Only once you like a few clips made by hand: `auto/installe.sh`. The Mac has to stay on and plugged in.
Stop everything: `touch auto/STOP`. Remove everything: `auto/installe.sh retire`.

## Know before you start

- Clipping someone else's video means using their content. Ask when you can, credit the source, take a clip down when asked. Two of my Shorts were blocked
  by rights holders.
- Remotion is free for individuals and small teams, paid beyond that: https://remotion.dev/license
- This version was extracted from my own system. Editing, checking and the tests were verified on it; publishing uses the same calls as mine, but try it
  first with `python3 poste.py tour --essai`, which sends nothing.
