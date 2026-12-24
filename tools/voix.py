#!/usr/bin/env python3
"""voix.py — qui parle, seconde par seconde, en reconnaissant les voix (pas les bouches).

  work/.venv-voix/bin/python tools/voix.py <audio ou vidéo> <refs.json> [--pas 0.25] > qui.json

refs.json : {"nom": [[source, début, fin], ...], ...} : des passages où l'on est SÛR de qui parle
(vérifié à l'image : l'émission le met en plein écran). Sortie : [[t, nom, score, écart avec le 2e], ...].
Pourquoi : dans une grille de webcams, deviner à la bouche se trompe (deux personnes inversées).
Tourne dans son environnement à part (work/.venv-voix : resemblyzer + torch), appelé par premium.py.
"""
import argparse
import json
import subprocess
import sys

import numpy as np
from resemblyzer import VoiceEncoder

SR = 16000


def load(path, a=None, b=None):
    cmd = ["ffmpeg", "-v", "error"]
    if a is not None:
        cmd += ["-ss", str(a), "-t", str(b - a)]
    cmd += ["-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype=np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("media")
    ap.add_argument("refs")
    ap.add_argument("--pas", type=float, default=0.25)
    a = ap.parse_args()
    enc = VoiceEncoder(verbose=False)
    refs = json.load(open(a.refs))
    voix = {}
    for nom, parts in refs.items():
        wav = np.concatenate([load(src, s, e) for src, s, e in parts])
        voix[nom] = enc.embed_utterance(wav)
    noms = list(voix)
    M = np.stack([voix[n] for n in noms])
    wav = load(a.media)
    rate = 1 / a.pas                                     # une empreinte par pas (fenêtres de 1,6 s)
    _, partials, slices = enc.embed_utterance(wav, return_partials=True, rate=rate, min_coverage=0.5)
    out = []
    for emb, sl in zip(partials, slices):
        t = (sl.start + sl.stop) / 2 / SR                # centre de la fenêtre
        sims = M @ emb
        order = np.argsort(-sims)
        out.append([round(t, 2), noms[order[0]], round(float(sims[order[0]]), 3),
                    round(float(sims[order[0]] - sims[order[1]]), 3)])
    json.dump(out, sys.stdout)


if __name__ == "__main__":
    main()
