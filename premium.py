#!/usr/bin/env python3
"""premium.py — un moment d'épisode → un clip « premium », monté par le gabarit Remotion (montage/).

  premium.py <id> <moments.json> [--only NOM] [--jusqua 12]

Ce que ça fait, pour chaque moment :
  1. début calé pile sur les premiers mots (« from »), comme clip.py ;
  2. coupes serrées : chaque blanc de plus de 0,18 s est retiré (mesuré au volume, pas aux temps whisper) ;
  3. plein écran sur celui qui parle : visages trouvés par Vision d'Apple (tools/faces) ; en écran partagé,
     on garde celui dont la bouche bouge ;
  4. petits zooms alternés à chaque coupe, images d'illustration Pexels (« broll »), sous-titres 1-2 mots
     avec le mot dit en orange, bruitages ; puis rendu 1080x1920 par montage/.

Un moment, en plus des champs de clip.py (name, start, end, from, fix) :
  "hook": "NFL star Jason Kelce vs *SUMO WRESTLERS*"    obligatoire : la phrase qui dit ce qui se passe,
                                                        3 s sous les sous-titres ; *mots* en orange
  "broll": [{"at": "Japan", "pexels": 35291926}]     at = un mot du clip (« mot#2 » : 2e fois) ; l'image arrive
                                                     0,25 s avant le mot et part 0,35 s après (au moins 0,9 s,
                                                     ou "dur") ; pexels = id d'une vidéo, ou "query": "tokyo night"
  "broll": [{"at": "Micah", "until": "budge", "file": "work/refs/x.mp4", "depuis": 335}]
                                                     un vrai extrait (téléchargé), du mot at jusqu'au mot until
  "broll": [{"at": "Look", "until": "lick", "rush": true, "x": 0.22, "zoom": 1.3}]
                                                     ce que l'émission montre à l'écran (photo…), recadré en x
  "broll": [{"at": "So", "file": "work/x/refs/visage.mp4", "sans_flash": true}]   plan de coupe sans flash blanc ni zoom flou (29/11)
  "legende": "Contexte en *une phrase*"                      à la place du hook : courte, 5 s en bas
                                                     ("legende_secondes"), police « légende » 
  "remplace": [{"de": "texte entendu", "par": "texte vraiment dit"}]   sous-titres mal transcrits
  "secousses": false                                 pas de zoom sec aux coupes ni de secousse (podcasts calmes)
  "punch": ["meatheads"]                                             zoom brusque sur ces mots
  "couleurs": {"KELCE": "orange"}                                    mots toujours colorés
  "skip": [{"from": "to see guys", "to": "he's a big strong guy"}]   radotage coupé (de « from » jusqu'à « to »)
  "cases": [{"haut": "bg", "bas": "bd"}, {"at": "mot", "toutes": true}, {"at": "mot", "solo": "bg"},
            {"haut_image": "work/<id>/refs/article.png", "bas": "hg"},
            {"haut_image": "…png", "bas_zone": [0.865, 0.375, 0.25]}]   (vignette sur une diapo)
                                    grille de webcams 2×2 (visio) : les caméras à montrer, choisies à la main
                                    (hg, hd, bg, bd) ; « toutes » = quatre bandes empilées. Sans ça : deviné
                                    à la bouche, peu fiable dans une grille
  "zones": [[0.12, 0.2, 0.36], [0.55, 0.5, 1.0]]     streamer de jeu : deux zones fixes de la source empilées tout le clip
                                    (sa webcam en haut, le jeu en bas) ; une zone = [centre x, centre y, hauteur],
                                    en fractions de la source (la forme des gagnants Foltyn GTA 6, 27/11)
  "sous_titres_y": [{"at": "Take", "y": 0.3}]        hauteur des sous-titres choisie à la main à partir de ce mot
Type C « le long porté par la musique » (skills/clipping/types-de-clips.md), tout optionnel :
  "musique": {"fichier": "work/musiques/x.m4a", "db": -15, "depuis": 0}   musique sous la voix, db = son niveau
                                                     par rapport à la voix (-15 = nettement en dessous, -9 = forte)
  "sous_titres": {"position": 0.62, "police": "Montserrat", "actif": null}   réglages des sous-titres remplacés
  "hook_secondes": 6, "hook_y": 0.3                  durée et hauteur de l'accroche (titre)
  "etalonnage": "chaud"                              couleurs retravaillées : teinte chaude, contraste, vignette
Clé Pexels : PEXELS_API_KEY dans .env (non versionné).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import clip

ROOT = Path(__file__).resolve().parent
MONTAGE = ROOT / "montage"
FACES = ROOT / "tools" / "faces"
BROLL = clip.WORK / "broll"
SRC_W, SRC_H = 1920, 1080
CROP_W = SRC_H * 9 / 16          # largeur gardée en plein écran 9:16
SPLIT_ZOOM = 1.14                # écran partagé : on zoome pour sortir le cadre blanc du champ
LONG_TURN = 2.5                  # en écran partagé, quelqu'un qui parle seul 2,5 s → plein écran sur lui
GRID_MIN_TURN = 1.5              # grille de webcams : on ne change de paire qu'après 1,5 s de parole
SUB_Y = 0.5                      # sous-titres au milieu…
HOOK_Y = 0.66                    # …et l'accroche juste en dessous (dans la zone sûre, qui finit à 0.72)
HOOK_Y_MIN = 0.2                 # jamais d'accroche collée en haut (cachée par l'interface de TikTok
                                 # et de YouTube, « c'est pas possible »). Plutôt sur un visage que tout en haut.
LEGENDE_Y = 0.71                 # bas de la légende de contexte (zone sûre jusqu'à 0.72)
LEGENDE_SECONDS = 5.0            # 5 s suffisent, eux portent le clip tout seuls (pas tout le clip)
HOOK_SECONDS = 3.0               # l'accroche reste 3 s au début de chaque clip
# Voix égalisées puis mises au volume d'un Short (-14 LUFS). Mindful Podcast (11/11) : l'animateur
# était 15 dB sous l'invité, inaudible ; avec ce filtre l'écart tombe à ~1,5 dB.
VOICE_FILTER = "dynaudnorm=f=150:g=7:p=0.9:m=30,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"


# ---------- fonctions pures (testées dans tests/test_premium.py) ----------

silence_threshold = clip.silence_threshold


def keep_segments(levels, start, end, min_gap=0.18, margin=0.06, silence_db=None, words=()):
    """Morceaux [(a, b)] à garder entre start et end : tout sauf les blancs de plus de min_gap.

    On laisse margin de chaque côté d'un blanc pour ne pas manger l'attaque ou la fin d'un mot.
    silence_db : par défaut, réglé sur le volume du clip (silence_threshold).
    words : mots transcrits [{"s", "e"}] ; jamais de coupe pendant un mot, même dit très bas
    (« tucked that under » à -55 dB, Mindful 11/11, avait disparu).
    """
    if silence_db is None:
        silence_db = silence_threshold(levels, start, end)
    spans = sorted((w["s"], w["e"]) for w in words if w.get("e", w["s"]) > w["s"])
    segs, a, run, k = [], start, None, 0
    for t, db in levels:
        if t < start or t >= end:
            continue
        while k < len(spans) and spans[k][1] < t:
            k += 1
        in_word = k < len(spans) and spans[k][0] <= t
        # un vrai blanc (12 dB sous le seuil) se coupe toujours ; un passage juste « bas »
        # se coupe seulement entre deux mots (whisper étire les mots : ils se touchent souvent)
        if db < silence_db - 12 or (db < silence_db and not in_word):
            run = t if run is None else run
            continue
        if run is not None and t - run >= min_gap:
            cut_a, cut_b = run + margin, t - margin
            if cut_a - a > 0.05:
                segs.append((round(a, 3), round(cut_a, 3)))
            a = cut_b
        run = None
    stop = run + margin if run is not None and end - run >= min_gap else end   # blanc final retiré
    if stop - a > 0.05:
        segs.append((round(a, 3), round(stop, 3)))
    return segs


def subtract(segs, holes):
    """Morceaux gardés moins les passages coupés à la main (radotage) : holes = [(a, b)]."""
    out = []
    for a, b in segs:
        pieces = [(a, b)]
        for h0, h1 in holes:
            nxt = []
            for x, y in pieces:
                if h1 <= x or h0 >= y:
                    nxt.append((x, y))
                    continue
                if h0 - x > 0.05:
                    nxt.append((x, round(h0, 3)))
                if y - h1 > 0.05:
                    nxt.append((round(h1, 3), y))
            pieces = nxt
        out += pieces
    return out


def quietest(levels, t, before=0.25, after=0.05):
    """L'instant le plus silencieux autour de t (pour couper entre deux mots collés)."""
    near = [(db, lt) for lt, db in levels if t - before <= lt <= t + after]
    return min(near)[1] if near else t


def skip_ranges(words, skips, levels=()):
    """[{"from": "to see guys", "to": "he's a big strong guy"}] → passages à couper, en temps source.

    On coupe du début de « from » jusqu'au début de « to » (« to » est gardé).
    """
    holes = []
    for sk in skips:
        i = clip.find_phrase(words, sk["from"])
        j = clip.find_phrase(words[i + 1:], sk["to"]) if i is not None else None
        if i is None or j is None:
            sys.exit(f"coupe impossible : « {sk['from']} » → « {sk['to']} » introuvable dans le clip")
        a, b = words[i]["s"] - 0.02, words[i + 1 + j]["s"] - 0.06
        if levels:                                       # couper dans le creux de voix le plus proche
            a, b = quietest(levels, words[i]["s"]), quietest(levels, words[i + 1 + j]["s"])
        holes.append((round(a, 3), round(b, 3)))
    return holes


def check_resume(src, t, phrase, fixes=None, tries=8):
    """Après une coupe : la reprise à t doit commencer pile par phrase. On réécoute 3 s depuis t :
    phrase pas entendue (on a mangé son début) → on recule ; entendue plus loin (il reste un bout
    d'avant) → on avance jusqu'à elle. Renvoie le t vérifié, ou quitte si on n'y arrive pas."""
    for _ in range(tries):
        head = clip.fix_words(clip.transcribe_window(src, t, t + 3), fixes)
        j = clip.find_phrase(head, phrase)
        if j is None:
            t -= 0.2
            continue
        lag = head[j]["s"] - t
        if j == 0 and lag <= 0.3:
            return round(t, 3)
        t += max(lag - 0.05, 0.1)
    sys.exit(f"coupe non vérifiée : « {phrase} » pas entendu proprement autour de {t:.2f}s")


def skipped_keys(words, skips):
    """Les mots retirés par les coupes « skip » (de from jusqu'avant to), en (texte, début)."""
    keys = set()
    for sk in skips:
        i = clip.find_phrase(words, sk["from"])
        j = clip.find_phrase(words[i + 1:], sk["to"]) if i is not None else None
        if i is not None and j is not None:
            keys |= {(w["t"], w["s"]) for w in words[i:i + 1 + j]}
    return keys


def remap(t, segs):
    """Temps de la source → temps du clip serré. Un instant coupé tombe au début du morceau suivant."""
    out = 0.0
    for a, b in segs:
        if t < a:
            return round(out, 3)
        if t <= b:
            return round(out + t - a, 3)
        out += b - a
    return round(out, 3)


def crop_position(cx):
    """Centre de visage (fraction de la largeur 16:9) → objectPosition horizontal du recadrage 9:16."""
    p = (cx * SRC_W - CROP_W / 2) / (SRC_W - CROP_W)
    return round(min(max(p, 0.0), 1.0), 3)


def _speaker_in_split(samples, t, faces, window, dominance=2.5):
    """En écran partagé : x de celui dont la bouche bouge le plus autour de t, ou None si ce n'est
    pas net (l'autre bouge presque autant : il rit, réagit, ou les deux parlent)."""
    near = [f for tt, f in samples if abs(tt - t) <= window and len(f) >= 2]

    def activity(face):
        mouths = []
        for fs in near:
            m = min(fs, key=lambda g: abs(g[0] - face[0]))
            if abs(m[0] - face[0]) < 0.1 and m[4] >= 0:
                mouths.append(m[4])
        if len(mouths) < 2:
            return 0.0
        mean = sum(mouths) / len(mouths)
        return sum((x - mean) ** 2 for x in mouths) / len(mouths)
    ranked = sorted(faces, key=activity, reverse=True)
    top, second = activity(ranked[0]), activity(ranked[1])
    if top <= 0 or top < dominance * second:
        return None
    return ranked[0][0]


def _same(a, b):
    return a is None and b is None or a is not None and b is not None and abs(a - b) < 0.08


def _smooth(values, k=2):
    """Filtre majoritaire (±k échantillons) sur une suite de x de visages (None = pas net)."""
    out = []
    for i in range(len(values)):
        win = values[max(0, i - k):i + k + 1]
        out.append(max(win, key=lambda v: sum(_same(w, v) for w in win)))
    return out


def _case(face):
    """Case de la grille 2×2 d'un visage : (ligne, colonne)."""
    return (int(face[1] >= 0.5), int(face[0] >= 0.5))


def grid_track(inside, s0, s1, window=0.6, min_turn=GRID_MIN_TURN):
    """Grille de webcams 2×2  → [(t0, t1, 0.5, True, (haut, bas, "grille"))].

    Toujours l'écran coupé en deux, chaque moitié = une case entière de la grille : celui qui parle et
    celui qui réagit le plus pendant qu'il parle. Pas de plein écran : un visage n'occupe qu'un quart de
    l'image, agrandi en vertical il serait flou. Les deux cases gardent l'ordre de la grille (celle du haut
    à gauche passe en haut), pour que les visages ne sautent pas de haut en bas à chaque réplique.
    """
    mouths, pos = {}, {}
    for t, faces in inside:
        for f in faces:
            q = _case(f)
            pos.setdefault(q, []).append((f[0], f[1]))
            if f[4] >= 0:
                mouths.setdefault(q, []).append((t, f[4]))

    def activity(q, a, b):
        m = [v for t, v in mouths.get(q, []) if a <= t <= b]
        if len(m) < 2:
            return 0.0
        mean = sum(m) / len(m)
        return sum((x - mean) ** 2 for x in m) / len(m)

    cases = sorted(pos, key=lambda q: -len(pos[q]))
    times = [t for t, f in inside]
    who, prev = [], None
    for t in times:
        best = max(cases, key=lambda q: activity(q, t - window, t + window))
        prev = best if activity(best, t - window, t + window) > 0 else prev
        who.append(prev)
    who = [w if w is not None else cases[0] for w in who]
    k = 2                                                # filtre majoritaire (±2 échantillons)
    who = [max(set(who[max(0, i - k):i + k + 1]), key=who[max(0, i - k):i + k + 1].count) for i in range(len(who))]
    runs = []                                            # [début, fin, case de celui qui parle]
    for t, q in zip(times, who):
        if not runs or runs[-1][2] != q:
            runs.append([t, None, q])
    for i, r in enumerate(runs):
        r[0] = s0 if i == 0 else r[0]
        r[1] = runs[i + 1][0] if i + 1 < len(runs) else s1
    merged = []                                          # une réplique trop courte : on garde le plan d'avant
    for r in runs:
        if merged and (r[1] - r[0] < min_turn or merged[-1][2] == r[2]):
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    if len(merged) > 1 and merged[0][1] - merged[0][0] < min_turn:
        merged[1][0] = merged[0][0]
        merged.pop(0)

    def centre(q):
        xs, ys = sorted(p[0] for p in pos[q]), sorted(p[1] for p in pos[q])
        return (xs[len(xs) // 2], ys[len(ys) // 2])

    out, pair = [], ()
    for i, (t0, t1, q) in enumerate(merged):
        others = [c for c in cases if c != q]
        if not others:                                   # un seul visage trouvé dans la grille
            out.append([t0, t1, centre(q)[0], True, None])
            continue
        if q in pair and out:                            # il répond à celui qui parlait : même paire
            out[-1][1] = t1
            continue
        # son interlocuteur : celui qui parle juste après, sinon celui qui réagit le plus
        nxt = merged[i + 1][2] if i + 1 < len(merged) else None
        listener = nxt if nxt in others else max(others, key=lambda c: (activity(c, t0, t1), len(pos[c])))
        pair = (q, listener)
        top, bottom = sorted([q, listener])
        pile = (centre(top), centre(bottom), "grille")
        if out and out[-1][4] == pile:
            out[-1][1] = t1
        else:
            out.append([t0, t1, 0.5, True, pile])
    return out


CASES = {"hg": (0, 0), "hd": (0, 1), "bg": (1, 0), "bd": (1, 1)}


SUB_HALF = 0.045                 # demi-hauteur d'un sous-titre d'une ligne (fraction de la hauteur)
SUB_CHOICES = (0.5, 0.56, 0.44, 0.62, 0.38, 0.67, 0.32, 0.27)   # du milieu vers les bords de la zone sûre
LEGENDE_H = 0.085                # hauteur du cartouche de légende
LEGENDE_CHOICES = (0.71, 0.76, 0.33, 0.27, 0.82, 0.5, 0.58)


def _overlap(a0, a1, boxes):
    return sum(max(0.0, min(a1, b1) - max(a0, b0)) for b0, b1 in boxes)


def subtitle_y(boxes, choices=SUB_CHOICES, half=SUB_HALF):
    """Hauteur des sous-titres d'un plan : la première place (du milieu vers les bords) qui ne touche
    aucune zone protégée (yeux → menton de chaque visage, légende) ; sinon celle qui en touche le moins.
    « si ça cache la bouche, les yeux, monte ou baisse un peu », pour tous les montages."""
    return min(choices, key=lambda y: (_overlap(y - half, y + half, boxes) > 0, _overlap(y - half, y + half, boxes),
                                       choices.index(y)))


def _faces_near(samples, a, b):
    return [f for t, fs in samples if a <= t <= b for f in fs]


def face_boxes(plan, samples):
    """Zones à protéger (yeux → bas de la bouche) dans l'image finale d'un plan, en fractions de la hauteur.
    Mesuré sur un plein écran : la boîte de Vision est serrée ; les sourcils sont à environ 0,38 h
    au-dessus de son centre, le bas de la bouche à 0,3 h en dessous (h = hauteur de la boîte)."""
    if plan.get("_illustration"):
        return []
    faces = _faces_near(samples, plan["debut"], plan["fin"])
    if not faces:
        return []
    out = []
    if plan.get("pile"):
        n, hf = len(plan["pile"]), plan.get("pileHauteur", 0.62)
        for i, v in enumerate(plan["pile"]):
            if v.get("image"):
                continue
            fy = v["cy"] if v.get("libre") else max(v["cy"] - 0.06, 0.0)   # build_plans descend de 0,06
            near = [f for f in faces if abs(f[0] - v["cx"]) < 0.12 and abs(f[1] - fy) < 0.12]
            if not near:
                continue
            h = sorted(f[3] for f in near)[len(near) // 2]
            fy = sorted(f[1] for f in near)[len(near) // 2]   # où il est pendant ce plan, pas en moyenne
            bh = v.get("hf", hf)
            if plan.get("grille") and not v.get("libre"):
                qy = 0.0 if v["cy"] < 0.5 else 0.5
                y0 = min(max(v["cy"] - bh / 2, qy + 0.005), qy + 0.495 - bh)
            else:
                y0 = min(max(v["cy"] - bh / 2, 0.0), 1 - bh)
            centre, demi = (i + (fy - y0) / bh) / n, h / bh / n
            out.append((centre - 0.38 * demi, centre + 0.32 * demi))
        return out
    big = max(faces, key=lambda f: f[3])                 # plein écran : le plus grand visage
    same = [f for f in faces if abs(f[0] - big[0]) < 0.1]
    fy, h = sorted(f[1] for f in same)[len(same) // 2], sorted(f[3] for f in same)[len(same) // 2]
    e = plan.get("echelle", 1)
    centre, demi = 0.5 + (fy - 0.5) * e, h * e
    return [(centre - 0.38 * demi, centre + 0.32 * demi)]


def place_legende(plans, samples, fin):
    """Hauteur (bas du cartouche) de la légende de contexte : là où elle cache le moins de visages."""
    boxes = [b for p in plans if p["debut"] < fin for b in face_boxes(p, samples)]
    subs = [(p["sousTitres"] - SUB_HALF, p["sousTitres"] + SUB_HALF) for p in plans
            if p["debut"] < fin and p.get("sousTitres") is not None]
    images = [(i / len(p["pile"]), (i + 1) / len(p["pile"])) for p in plans if p["debut"] < fin and p.get("pile")
              for i, v in enumerate(p["pile"]) if v.get("image")]       # ne pas cacher l'article
    return min(LEGENDE_CHOICES, key=lambda y: (_overlap(y - LEGENDE_H, y, subs), _overlap(y - LEGENDE_H, y, boxes + images),
                                               LEGENDE_CHOICES.index(y)))


def band(q):
    """Une case de la pile → une bande du plan : un visage (cx, cy), une image, ou une zone libre de la source."""
    if q[0] == "image":
        return {"cx": 0.5, "cy": 0.5, "image": q[1]}
    if q[0] == "zone":                                   # zone précise (vignette d'une caméra sur une diapo)
        return {"cx": q[1], "cy": q[2], "hf": q[3], "libre": True}
    return {"cx": q[0], "cy": round(min(q[1] + 0.06, 1), 3)}


def replace_phrase(mots, de, par):
    """Sous-titres : remplace une suite de mots entendus (de) par le texte vraiment dit (par), sur la même durée.

    Whisper en français traduit parfois l'anglais (« maybe it's too rough for you » → « peut-être que tu n'as
    jamais été fait pour ça », ) ou invente sur un rire. par = "" retire les mots. « ~ » dans par = une espace gardée dans le même mot (« and~he » = un seul mot, 0,1 s mini)."""
    want = [clip.norm(w) for w in de.split() if clip.norm(w)]
    keys = [clip.norm(w["mot"]) for w in mots]
    for i in range(len(mots) - len(want) + 1):
        if keys[i:i + len(want)] == want:
            break
    else:                                                # transcription changée : on prévient, on continue
        print(f"⚠ remplacement ignoré : « {de} » pas dans les sous-titres", file=sys.stderr)
        return mots
    t0, t1 = mots[i]["debut"], mots[i + len(want) - 1]["fin"]
    new = par.split()
    step = (t1 - t0) / len(new) if new else 0
    repl = [{"mot": clip.censor(w.upper().replace("~", " ")), "debut": round(t0 + k * step, 3), "fin": round(t0 + (k + 1) * step, 3)}
            for k, w in enumerate(new)]
    return mots[:i] + repl + mots[i + len(want):]


VOIX_PY = ROOT / "work" / ".venv-voix" / "bin" / "python"
VOIX_MIN = 0.6                   # en dessous : pas une voix connue (rire, bruit, plusieurs à la fois)


def who_speaks(rush, refs, out_dir, pas=0.5):
    """[(t, nom, score)] toutes les pas secondes, par tools/voix.py (empreintes de voix, environnement à part)."""
    if not VOIX_PY.exists():
        sys.exit("reconnaissance des voix absente : python3 -m venv work/.venv-voix && "
                 "work/.venv-voix/bin/pip install resemblyzer 'setuptools<81'")
    r = subprocess.run([str(VOIX_PY), str(ROOT / "tools" / "voix.py"), str(rush), str(refs), "--pas", str(pas)],
                       capture_output=True, text=True, check=True)
    (out_dir / "qui.json").write_text(r.stdout)
    return [tuple(x) for x in json.loads(r.stdout)]


def voice_turns(qui, run_long=5, run_net=2, net=0.05, rire=3):
    """[(t, nom, score, écart)] → qui parle à chaque échantillon, en ne changeant que sur une preuve solide.

    On passe à quelqu'un d'autre seulement si sa voix est nette (écart moyen avec la 2e voix ≥ net, sur au moins
    run_net échantillons) ou s'il parle longtemps (run_long échantillons de suite). Sinon on garde celui qui parlait.
    Mesuré sur un podcast à quatre : la vraie réplique a un écart de 0,06 ; quand un autre prend une
    voix d'enfant, la machine hésite avec un écart de 0,02. Pas de voix connue (rires) pendant
    rire échantillons → « ? »."""
    labs = [(n if sc >= VOIX_MIN else "?", d) for _, n, sc, d in qui]
    runs = []                                            # [label, [écarts]]
    for lab, d in labs:
        if runs and runs[-1][0] == lab:
            runs[-1][1].append(d)
        else:
            runs.append([lab, [d]])
    out, cur = [], None
    for lab, ds in runs:
        ok = (len(ds) >= rire if lab == "?" else
              len(ds) >= run_long or (len(ds) >= run_net and sum(ds) / len(ds) >= net))
        if cur is None or ok:
            cur = lab
        out += [cur] * len(ds)
    return out


def voice_changes(qui, places, solo_min=2.5, min_plan=1.2):
    """Qui parle → caméras : [(t, cases…)].

    « si c'est quelqu'un qui envoie un monologue, tu envoies le monologue » ; « si c'est en train de
    faire une interaction les deux, tu mets les deux » ; quand ils rient ou parlent à plusieurs, les quatre.
    Un tour de parole de solo_min s ou plus → lui seul ; une réplique plus courte → lui et celui à qui il répond ;
    pas de voix connue (rires) → les quatre. Un plan de moins de min_plan s se fond dans son voisin le plus long.
    """
    if not qui:
        return []
    qui = [tuple(x) + (0.1,) * (4 - len(x)) for x in qui]
    labels = voice_turns(qui)
    step = qui[1][0] - qui[0][0] if len(qui) > 1 else 0.5
    turns = []                                           # [début, fin, qui]
    for x, lab in zip(qui, labels):
        t = x[0]
        if turns and turns[-1][2] == lab:
            turns[-1][1] = t + step / 2
        else:
            turns.append([max(0.0, t - step / 2), t + step / 2, lab])
    turns[0][0] = 0.0
    plans = []                                           # [début, fin, caméras]
    for i, (a, b, lab) in enumerate(turns):
        if lab == "?":
            cams = ("hg", "hd", "bg", "bd")
        elif b - a >= solo_min:
            cams = (places[lab],)
        else:                                            # réplique courte : lui et celui qui parle juste avant ou après
            near = [turns[j][2] for j in (i - 1, i + 1) if 0 <= j < len(turns) and turns[j][2] not in ("?", lab)]
            cams = tuple(sorted({places[lab], places[near[0]]})) if near else (places[lab],)
        if plans and plans[-1][2] == cams:
            plans[-1][1] = b
        else:
            plans.append([a, b, cams])
    while len(plans) > 1:
        i = min(range(len(plans)), key=lambda j: plans[j][1] - plans[j][0])
        if plans[i][1] - plans[i][0] >= min_plan:
            break
        nb = [j for j in (i - 1, i + 1) if 0 <= j < len(plans)]
        j = max(nb, key=lambda x: plans[x][1] - plans[x][0])
        plans[j][0], plans[j][1] = min(plans[j][0], plans[i][0]), max(plans[j][1], plans[i][1])
        plans.pop(i)
        merged = []
        for p in plans:
            if merged and merged[-1][2] == p[2]:
                merged[-1][1] = p[1]
            else:
                merged.append(p)
        plans = merged
    return [(round(a, 2), *cams) for a, _, cams in plans]


def follow_faces(plan, samples):
    """Grille : recale chaque bande sur la position du visage PENDANT ce plan (pas sa moyenne sur le clip).
    Vu une fois : la personne se penchait et sortait du cadre en plein écran (la bande ne fait qu'un tiers de sa case)."""
    if not (plan.get("grille") and plan.get("pile")):
        return
    faces = _faces_near(samples, plan["debut"], plan["fin"])
    for v in plan["pile"]:
        if v.get("image") or v.get("libre"):
            continue
        q = (int(v["cy"] - 0.06 >= 0.5), int(v["cx"] >= 0.5))
        mine = [f for f in faces if _case(f) == q]
        if mine:
            v["cx"] = sorted(f[0] for f in mine)[len(mine) // 2]
            v["cy"] = round(min(sorted(f[1] for f in mine)[len(mine) // 2] + 0.06, 1), 3)


def cases_of(c):
    """Une entrée de "cases" → les cases à empiler, de haut en bas."""
    if c.get("toutes"):
        return ("hg", "hd", "bg", "bd")
    if c.get("solo"):
        return (c["solo"],)
    haut = ("image", str((ROOT / c["haut_image"]).resolve())) if c.get("haut_image") else c["haut"]
    bas = ("zone", *c["bas_zone"]) if c.get("bas_zone") else c["bas"]
    return (haut, bas)


def cell_centres(samples):
    """Centre médian du visage de chaque case de la grille, sur les images où il y a une grille."""
    pos = {}
    for t, faces in samples:
        if len(faces) >= 3:
            for f in faces:
                pos.setdefault(_case(f), []).append((f[0], f[1]))
    out = {}
    for q, ps in pos.items():
        xs, ys = sorted(p[0] for p in ps), sorted(p[1] for p in ps)
        out[q] = (xs[len(xs) // 2], ys[len(ys) // 2])
    return out


def apply_cases(track, changes, centres):
    """Grille de webcams : remplace les deux caméras trouvées toutes seules par celles choisies à la main.

    changes = [(à partir de t, case du haut, case du bas)] avec des cases "hg", "hd", "bg", "bd" ;
    ou les quatre cases (t, "hg", "hd", "bg", "bd") : quatre bandes empilées, pour une discussion à plusieurs ;
    ou une seule (t, "bg") : celui qui fait un monologue, plein écran. Une case peut aussi être une image
    ("image", chemin) : l'article que l'émission affiche, en haut, avec celui qui en parle en bas ; ou une zone
    ("zone", cx, cy, hauteur) : la vignette d'une caméra quand l'émission montre une diapo.
    La détection par la bouche se trompe dans une grille (une personne de profil parlait
    tout le clip, l'outil montrait les deux mauvaises personnes). Les plans hors grille (plein écran de l'émission) ne
    bougent pas.
    """
    changes = sorted(changes, key=lambda c: c[0])
    for _, *cs in changes:
        for c in cs:
            if isinstance(c, str) and CASES.get(c) not in centres:
                sys.exit(f"case « {c} » : pas de visage trouvé là dans la grille")
    bounds = [t for t, *_ in changes[1:]]
    out = []
    for t0, t1, cx, sp, pl in track:
        if not (pl and len(pl) > 2):
            out.append((t0, t1, cx, sp, pl))
            continue
        cuts = [t0] + [x for x in bounds if t0 < x < t1] + [t1]
        for a, b in zip(cuts, cuts[1:]):
            _, *cs = [c for c in changes if c[0] <= a + 1e-6][-1] if changes[0][0] <= a + 1e-6 else changes[0]
            pile = (*(centres[CASES[c]] if isinstance(c, str) else c for c in cs), "grille")
            if out and out[-1][4] == pile and abs(out[-1][1] - a) < 1e-6:
                out[-1] = (out[-1][0], b, *out[-1][2:])
            else:
                out.append((a, b, 0.5, True, pile))
    return out


def speaker_track(samples, scenes=(), window=0.6, long_turn=LONG_TURN, min_block=1.0):
    """Où et comment cadrer : [(t0, t1, cx, partage, pile)].

    samples : [(t, faces)] avec faces = [[cx, cy, w, h, bouche], ...] (sortie de tools/faces).
    scenes : instants des changements de caméra ; le cadrage change pile à ces instants.
    Un seul visage → plein écran sur lui. Écran partagé → on regarde qui parle (la bouche qui bouge) :
    quelqu'un qui parle seul au moins long_turn s → plein écran sur lui ; échange rapide (tours plus
    courts) → écran coupé en deux, pile = ((cx, cy) du haut, (cx, cy) du bas), visage de gauche en haut.
    """
    if not samples:
        return []
    step = samples[1][0] - samples[0][0] if len(samples) > 1 else 0.2
    end = samples[-1][0] + step
    bounds = [0.0] + sorted(x for x in scenes if 0 < x < end) + [end]
    out, last = [], (0.5, False, None)
    for s0, s1 in zip(bounds, bounds[1:]):
        inside = [(t, f) for t, f in samples if s0 <= t < s1]
        counts = [len(f) for t, f in inside if f]
        if not counts:
            out.append([s0, s1, *last])
            continue
        if sorted(counts)[len(counts) // 2] < 2:
            xs = sorted(f[0][0] for t, f in inside if len(f) == 1) or [last[0]]
            last = (xs[len(xs) // 2], False, None)
            out.append([s0, s1, *last])
            continue
        if sorted(counts)[len(counts) // 2] >= 3:        # grille de webcams (visio à 4)
            out += grid_track(inside, s0, s1, window)
            last = (out[-1][2], True, out[-1][4])
            continue
        both = [(t, sorted(f, key=lambda g: g[0])) for t, f in inside if len(f) >= 2]
        mid = len(both) // 2
        left = (sorted(f[0][0] for t, f in both)[mid], sorted(f[0][1] for t, f in both)[mid])
        right = (sorted(f[-1][0] for t, f in both)[mid], sorted(f[-1][1] for t, f in both)[mid])
        pile = (left, right)
        times = [t for t, f in both]
        who = _smooth([_speaker_in_split(inside, t, f, window) for t, f in both])
        runs = []                                        # [début, fin, x de celui qui parle]
        for t, cx in zip(times, who):
            if runs and _same(runs[-1][2], cx):
                continue
            runs.append([t, None, cx])
        for k, r in enumerate(runs):
            r[0] = s0 if k == 0 else r[0]
            r[1] = runs[k + 1][0] if k + 1 < len(runs) else s1
        blocks = []                                      # [début, fin, cx ou None (= écran coupé)]
        for t0, t1, cx in runs:                          # pas net, ou tour court → écran coupé
            kind = cx if cx is not None and t1 - t0 >= long_turn else None
            if blocks and (blocks[-1][2] is None and kind is None
                           or kind is not None and blocks[-1][2] is not None and abs(blocks[-1][2] - kind) < 0.08):
                blocks[-1][1] = t1
            else:
                blocks.append([t0, t1, kind])
        for k, bl in enumerate(blocks):                  # un écran coupé trop bref : on garde le plan d'avant
            if bl[2] is None and bl[1] - bl[0] < min_block and len(blocks) > 1:
                bl[2] = blocks[k - 1][2] if k > 0 else blocks[k + 1][2]
        for t0, t1, kind in blocks:
            if kind is None:
                out.append([t0, t1, 0.5, True, pile])
            else:
                out.append([t0, t1, kind, True, None])
        last = (out[-1][2], True, out[-1][4])
    merged = []
    for t0, t1, cx, sp, pl in out:
        if merged and merged[-1][4] == pl and merged[-1][3] == sp and (pl or abs(merged[-1][2] - cx) < 0.02):
            merged[-1][1] = t1
        else:
            merged.append([t0, t1, cx, sp, pl])
    return [(round(a, 3), round(b, 3), cx, sp, pl) for a, b, cx, sp, pl in merged]


def scene_cuts(video, threshold=0.2):
    """Instants des changements de caméra dans video.

    0,2 et pas 0,3 : Mindful Podcast (fond noir partout, 11/11) ne déclenchait aucun changement à 0,3
    et le cadrage restait sur le mur pendant les plans de l'animateur.
    """
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-an", "-vf",
                        f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [round(float(x), 3) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def broll_window(word, lead=0.25, tail=0.35, min_len=0.9, dur=None):
    """Quand montrer l'image d'un mot : un peu avant qu'il soit dit, jusqu'un peu après."""
    t0 = max(word["debut"] - lead, 0.0)
    t1 = max(word["fin"] + tail, t0 + (dur or min_len))
    return round(t0, 3), round(t1, 3)


def cut_points(segs):
    """Instants (dans le clip serré) où il y a une coupe."""
    pts, t = [], 0.0
    for a, b in segs[:-1]:
        t += b - a
        pts.append(round(t, 3))
    return pts


def build_plans(track, cuts, brolls, duration, rush="rush.mp4", punch_force=12):
    """Plans de la timeline : plein écran sur celui qui parle, coupé à chaque coupe serrée
    (zoom alterné, comme un jump cut), avec les images d'illustration par-dessus.

    brolls : [{"t0", "t1", "fichier", "depuis", "cadrage"}] dans le temps du clip serré ;
    depuis = où commencer dans la vidéo d'illustration.
    """
    bounds = sorted({0.0, duration, *cuts, *(t for t0, t1, *_ in track for t in (t0, t1)),
                     *(t for b in brolls for t in (b["t0"], b["t1"]))})
    bounds = [b for b in bounds if 0 <= b <= duration]
    plans, k = [], 0
    for a, b in zip(bounds, bounds[1:]):
        if b - a < 0.02:                                 # trou minuscule : le plan d'avant le couvre
            if plans:                                    # (sinon une image noire)
                plans[-1]["fin"] = round(b, 3)
            continue
        mid = (a + b) / 2
        br = next((x for x in brolls if x["t0"] <= mid < x["t1"]), None)
        if br:
            if plans and plans[-1].get("_broll") is br and abs(plans[-1]["fin"] - a) < 1e-6:
                plans[-1]["fin"] = round(b, 3)
                continue
            plans.append({"_broll": br, "_illustration": True, "fichier": br["fichier"], "debut": round(a, 3), "fin": round(b, 3),
                          "depuis": round(br.get("depuis", 0) + a - br["t0"], 3), "zoom": 6,
                          "cadrage": br.get("cadrage", "centre"), "echelle": br.get("echelle", 1),
                          "entree": "zoomFlou" if abs(a - br["t0"]) < 1e-6 and not br.get("sans_flash") else "aucune",
                          "flash": {"duree": 0.12, "couleur": "blanc"}           # "sans_flash": true dans le broll
                          if abs(a - br["t0"]) < 1e-6 and not br.get("sans_flash") else False})   # (plan de coupe visage, 29/11)
            continue
        cx, split, pile = next(((c, sp, pl) for t0, t1, c, sp, pl in track if t0 <= mid < t1),
                               tuple(track[-1][2:]) if track else (0.5, False, None))
        if pile:                                         # échange rapide : écran coupé en deux
            prev = plans[-1] if plans else None
            if prev and prev.get("_pile") == pile and abs(prev["fin"] - a) < 1e-6:
                prev["fin"] = round(b, 3)
                continue
            plan = {"_pile": pile, "fichier": rush, "debut": round(a, 3), "fin": round(b, 3), "depuis": round(a, 3),
                    "volume": 0, "flash": False,
                    "pile": [band(q) for q in pile if q != "grille"]}
            if "grille" in pile:                         # grille de webcams : chaque bande reste dans sa case
                plan.update(grille=True, pileHauteur=0.49 if len(plan["pile"]) <= 2 else 0.385)
            plans.append(plan)
            continue
        if a in cuts or not plans or plans[-1].get("_broll") or plans[-1].get("pile"):
            k += 1                                       # nouvelle prise : on alterne le zoom
        prev = plans[-1] if plans else None
        if prev and not prev.get("_broll") and not prev.get("pile") and prev["_k"] == k \
                and prev["cadrage"] == crop_position(cx) \
                and prev["echelle"] == (SPLIT_ZOOM if split else 1):
            prev["fin"] = round(b, 3)
            continue
        plans.append({"_k": k, "fichier": rush, "debut": round(a, 3), "fin": round(b, 3),
                      "depuis": round(a, 3), "cadrage": crop_position(cx), "volume": 0, "flash": False,
                      "echelle": SPLIT_ZOOM if split else 1,
                      "zoom": 3, "punchForce": punch_force if k % 2 == 0 else 0,
                      "punch": [0.0] if k % 2 == 0 and punch_force else []})
    for p in plans:
        p.pop("_k", None)
        p.pop("_broll", None)
        p.pop("_pile", None)
        if not p.get("punch"):
            p.pop("punch", None)
            p.pop("punchForce", None)
        else:
            p["punch"] = [p["debut"]]
    return plans


def hook_y(m):
    """Hauteur de l'accroche (centre, en fraction de l'image). Jamais au-dessus de HOOK_Y_MIN."""
    y = m.get("hook_y", HOOK_Y)
    if y < HOOK_Y_MIN:
        print(f"accroche : hook_y {y} trop haut (cachée par l'interface), descendue à {HOOK_Y_MIN}", file=sys.stderr)
        return HOOK_Y_MIN
    return y


def wrap_hook(text, width=20):
    """Accroche → lignes d'au plus width caractères. Un groupe *orange* n'est jamais coupé
    (sinon ses étoiles s'affichent). Si le texte contient déjà des « \\n », on garde ces coupures."""
    if "\n" in text:
        return text
    tokens = re.findall(r"\*[^*]+\*|\S+", text)
    lines, cur = [], ""
    for w in tokens:
        cand = f"{cur} {w}".strip()
        if cur and len(cand.replace("*", "")) > width:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    return "\n".join(lines + [cur])


def split_dashes(words):
    """« pick--if » (deux mots collés par whisper) → deux mots, le temps partagé au prorata."""
    out = []
    for w in words:
        parts = [x for x in re.split(r"-{2,}|—", w["t"]) if x.strip()]
        if len(parts) < 2:                               # « pick-- » : on enlève juste les tirets
            out.append({**w, "t": re.sub(r"(-+|—)$", "", w["t"]).strip() or w["t"]})
            continue
        total = sum(len(x) for x in parts)
        t = w["s"]
        for x in parts:
            d = (w["e"] - w["s"]) * len(x) / total
            out.append({**w, "t": x, "s": round(t, 3), "e": round(t + d, 3)})
            t += d
    return out


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


# ---------- étapes ----------

# Couleurs retravaillées du type C (exemple gagnant du 14/11 : teinte chaude, contraste, vignette).
ETALONNAGES = {
    "chaud": "eq=contrast=1.08:saturation=1.12:gamma=0.97,colorbalance=rs=0.04:bs=-0.05:rm=0.03:bm=-0.03,vignette=PI/5",
}


def music_filter(dur, db, fade=1.5):
    """Musique coupée à la durée du clip, au niveau voulu sous la voix, fondu à la fin."""
    return (f"atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,loudnorm=I=-14:TP=-1.5,volume={db}dB,"
            f"afade=t=in:d=0.3,afade=t=out:st={max(dur - fade, 0):.3f}:d={fade}")


def add_music(video, music, db, depuis=0.0):
    """Mélange la musique sous le son du clip fini (la voix reste au même niveau)."""
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(video)], capture_output=True, text=True).stdout)
    tmp = video.with_name(video.stem + ".musique.mp4")
    clip.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-ss", f"{depuis:.3f}", "-stream_loop", "-1", "-i", music,
              "-filter_complex", f"[1:a]{music_filter(dur, db)}[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,"
              "alimiter=limit=0.89:level=false[a]",
              "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", tmp])
    tmp.replace(video)


def levels_fine(src, a, b):
    return clip.audio_levels(src, a, b, step=0.02)


def render_rush(src, segs, out, grade=None):
    """Source → les morceaux gardés mis bout à bout (16:9, avec le son, petits fondus anti-clic)."""
    lo = max(min(a for a, b in segs) - 1, 0)          # les passages peuvent être dans le désordre
    hi = max(b for a, b in segs) + 1                     # (ouverture prise plus loin dans l'épisode)
    parts, labels = [], []
    for i, (a, b) in enumerate(segs):
        a, b = round(a - lo, 3), round(b - lo, 3)
        parts.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,"
                     f"afade=t=out:st={max(b - a - 0.012, 0):.3f}:d=0.012[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    fc = (";".join(parts) + ";" + "".join(labels) + f"concat=n={len(segs)}:v=1:a=1[v0][a0];"
          f"[v0]{ETALONNAGES[grade] if grade else 'null'}[v];[a0]{VOICE_FILTER}[a]")
    clip.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{lo:.3f}", "-t", f"{hi - lo:.3f}", "-i", src,
              "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-r", "30",
              "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-b:a", "192k", out])
    clip.run(["ffmpeg", "-y", "-v", "error", "-i", out, "-vn", "-c:a", "copy", out.with_name("voix.m4a")])


def face_samples(video, tmp, fps=5):
    """[(t, visages)] toutes les 1/fps s, visages = sortie de tools/faces."""
    if not FACES.exists():
        clip.run(["swiftc", "-O", ROOT / "tools" / "faces.swift", "-o", FACES])
    d = tmp / "faces"
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.jpg"):
        old.unlink()
    clip.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", f"fps={fps},scale=640:360",
              d / "%05d.jpg"])
    imgs = sorted(d.glob("*.jpg"))
    out = subprocess.run([FACES, *imgs], capture_output=True, text=True, check=True).stdout
    lines = [ln for ln in out.splitlines() if ln.startswith("[")]
    return [(round(i / fps, 3), json.loads(ln)) for i, ln in enumerate(lines)]


def _pexels(url):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        sys.exit("PEXELS_API_KEY manquante (fichier .env)")
    req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "clipping/1.0"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def _best_file(v):
    files = [f for f in v["video_files"] if f.get("height") and f["height"] >= f.get("width", 0)
             and f.get("file_type") == "video/mp4"]
    return min(files, key=lambda f: abs(f["height"] - 1920)) if files else None


def pexels_video(query=None, min_dur=1.5, vid_id=None):
    """Une vidéo verticale gratuite (Pexels), en cache dans work/broll/.

    vid_id : une vidéo précise (choisie à l'œil sur les vignettes) ; sinon la 1re assez longue pour query.
    """
    BROLL.mkdir(parents=True, exist_ok=True)
    path = BROLL / (f"pexels-{vid_id}.mp4" if vid_id else f"{slug(query)}.mp4")
    if path.exists():
        return path
    if vid_id:
        cands = [_pexels(f"https://api.pexels.com/videos/videos/{vid_id}")]
    else:
        cands = _pexels("https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
            {"query": query, "orientation": "portrait", "per_page": 15})).get("videos", [])
    for v in cands:
        best = _best_file(v)
        if not best or (not vid_id and v.get("duration", 0) < min_dur):
            continue
        req = urllib.request.Request(best["link"], headers={"User-Agent": "clipping/1.0"})
        path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        print(f"  image : {v['url']}")
        return path
    sys.exit(f"aucune vidéo Pexels verticale pour « {vid_id or query} »")


def find_word(words, at):
    """« mot » ou « mot#2 » → ce mot dans words (temps du clip serré)."""
    m = re.fullmatch(r"(.+?)(?:#(\d+))?", at)
    want, n = clip.norm(m.group(1)), int(m.group(2) or 1)
    hits = [w for w in words if clip.norm(w["mot"]) == want]
    if len(hits) < n:
        sys.exit(f"« {at} » n'est pas dit dans ce clip")
    return hits[n - 1]


def _cle(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def _lire(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def _ecrire(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False))


def _decouper(d, src, m):
    """Les morceaux de l'épisode à garder (temps source), la durée avant coupes, et la fin de chaque passage
    dans le clip serré. "morceaux" : plusieurs passages mis bout à bout, dans l'ordre de la liste (
    14/11 : « mêler plusieurs moments de l'heure »). Sinon : un seul passage."""
    segs, before, bornes = [], 0.0, []
    for part in m.get("morceaux") or [m]:
        fix = {**(m.get("fix") or {}), **(part.get("fix") or {})} or None
        start, words = clip.align(d, part["start"], part["end"], part.get("from"), fix)
        end = part["end"]
        levels = levels_fine(src, start, end)
        kept = keep_segments(levels, start, end, min_gap=part.get("min_blanc", m.get("min_blanc", 0.18)),
                             words=[] if part.get("sans_mots") else words)   # sans_mots : les mots whisper sont décalés dans les longs silences
        skips = part.get("skip", [])
        holes = skip_ranges(words, skips, levels)       # radotage coupé à la main
        holes = [(h0, check_resume(src, h1, sk["to"], fix))     # reprise vérifiée à l'écoute
                 for (h0, h1), sk in zip(holes, skips)]
        segs += subtract(kept, holes)
        before += end - start
        bornes.append(sum(b - a for a, b in segs))
    return segs, before, bornes


def make_premium(vid, m, jusqua=None):
    d = clip.workdir(vid)
    src = d / "source.mp4"
    name = m["name"]
    out_dir = d / "premium" / name
    out_dir.mkdir(parents=True, exist_ok=True)
    # Mémoire (« pourquoi tu refais le montage de zéro à chaque fois ? ») : découpage, texte,
    # visages et voix ne sont refaits que si ce qui les détermine a changé. Corriger une caméra, une légende ou
    # les sous-titres ne relance que le rendu final.
    memo_path = out_dir / "memoire.json"
    cle_coupe = _cle({k: m.get(k) for k in ("start", "end", "from", "skip", "morceaux", "fix", "etalonnage")})
    memo = _lire(memo_path)
    rush = out_dir / "rush.mp4"
    if memo.get("coupe") == cle_coupe and rush.exists():
        segs, bornes = memo["segs"], memo["bornes"]
        print(f"{name} : découpage, texte, visages et voix repris de la mémoire")
    else:
        segs, before, bornes = _decouper(d, src, m)
        print(f"{name} : coupes serrées {before:.1f}s -> {sum(b - a for a, b in segs):.1f}s ({len(segs)} morceaux)")
        render_rush(src, segs, rush, m.get("etalonnage"))
        memo = {"coupe": cle_coupe, "segs": segs, "bornes": bornes}
        _ecrire(memo_path, memo)
    after = sum(b - a for a, b in segs) + m.get("queue", 0.0)   # "queue" : garder la fin du rush (arrondis d'images, dernier mot entier)

    # Sous-titres : transcrits sur le son final du clip (après coupes). Les temps de l'épisode,
    # recalés, dérivaient jusqu'à 1 s (mesuré sur « shaved », clip jambes, 11/11).
    # Un passage à la fois : sur un montage de plusieurs passages, whisper sautait 25 s d'un coup (« papa », 14/11).
    if "entendu" not in memo:
        heard = []
        for a0, a1 in zip([0.0] + bornes[:-1], bornes):
            heard += clip.transcribe_window(rush, a0, a1 + (0.2 if a1 == bornes[-1] else 0.0))
        memo["entendu"] = heard
        _ecrire(memo_path, memo)
    heard = clip.fix_words(memo["entendu"], m.get("fix"))
    # chaque mot affiché quand il est dit, jamais avant, même bégayé (14/11) : alignement forcé par passage
    fenetres = list(zip([0.0] + bornes[:-1], bornes))
    if m.get("mots_a_la_main"):                          # sous-titres écrits et minutés à la main (source bruyante) : pas d'alignement
        fenetres = []
    heard = heard if not fenetres else [w2 for k, (a0, a1) in enumerate(fenetres)
             for w2 in clip.aligne_mots(rush, a0, a1 + (0.2 if k == len(fenetres) - 1 else 0.0),
                                        [w for w in heard if a0 - 0.05 <= w["s"] < a1
                                         or (k == len(fenetres) - 1 and w["s"] >= a1)])]
    mots = []
    for w in split_dashes(heard):
        t = w["t"]
        mots.append({"mot": clip.censor(t.upper()) if any(c.isalpha() for c in t) else t,
                     "debut": round(w["s"], 3), "fin": round(max(w["e"], w["s"] + 0.05), 3)})
    for r in m.get("remplace", []):                     # phrase mal transcrite → le texte vraiment dit
        mots = replace_phrase(mots, r["de"], r["par"])
    for r in m.get("insere", []):                       # mots oubliés par la transcription : {"mot": "LET'S", "debut": 4.52, "fin": 4.83}
        mots.append({"mot": r["mot"], "debut": r["debut"], "fin": r["fin"]})
    for r in m.get("retime", []):                       # temps forcés à la main : {"mot": "UH-HUH.", "debut": 19.15, "fin": 19.65}
        k = r.get("n", 1)                                # "n" : la n-ième occurrence du mot
        for w in mots:
            if w["mot"] == r["mot"]:
                k -= 1
                if k == 0:
                    w["debut"], w["fin"] = r["debut"], r["fin"]
                    break
    if m.get("mots_manuels"):                           # tableau écrit à la main : [mot, debut, fin] en temps du clip
        mots = [{"mot": x[0], "debut": x[1], "fin": x[2]} for x in m["mots_manuels"]]
    mots.sort(key=lambda w: w["debut"])
    (out_dir / "minutage.json").write_text(json.dumps({"mots": mots}, ensure_ascii=False, indent=1))

    if "visages" not in memo:
        memo["visages"] = face_samples(rush, out_dir)
        memo["changements_camera"] = scene_cuts(rush)
        _ecrire(memo_path, memo)
    samples = [(t, f) for t, f in memo["visages"]]
    track = speaker_track(samples, memo["changements_camera"])
    if m.get("orateur") in ("droite", "gauche"):         # visio à deux : toujours le même côté (la bouche se trompe)
        pairs = [sorted(f, key=lambda g: g[0]) for t, f in samples if len(f) == 2]
        if pairs:
            xr = sorted(p[1 if m["orateur"] == "droite" else 0][0] for p in pairs)[len(pairs) // 2]
            track = [(a, b, xr, True, None) if (pl is not None or abs(cx - xr) > 0.15 and sp) else (a, b, cx, sp, pl)
                     for a, b, cx, sp, pl in track]
    t_of = lambda w: 0.0 if not w else max(0.0, find_word(mots, w)["debut"] - 0.1)
    changes, auto = [], []
    if m.get("voix"):                                    # grille : qui parle, reconnu à la voix
        cle_voix = _cle(json.loads((ROOT / m["voix"]["refs"]).read_text()))
        if memo.get("voix_cle") != cle_voix:
            memo["voix"], memo["voix_cle"] = who_speaks(rush, ROOT / m["voix"]["refs"], out_dir), cle_voix
            _ecrire(memo_path, memo)
        qui = [tuple(x) for x in memo["voix"]]
        changes = voice_changes(qui, m["voix"]["places"])
        print("qui parle : " + " · ".join(f"{t:.1f}s {'+'.join(c)}" for t, *c in changes))
    auto = list(changes)
    for c in m.get("cases", []):                         # choisi à la main : prioritaire sur son passage
        t0 = t_of(c.get("at"))
        if c.get("jusqua"):                              # … jusqu'à ce mot, puis la voix reprend
            t1 = t_of(c["jusqua"])
            after_auto = [x for x in auto if x[0] <= t1]   # la voix reprend, pas le choix précédent
            changes = [x for x in changes if not t0 <= x[0] < t1]
            if after_auto:
                changes.append((t1, *after_auto[-1][1:]))
        else:
            changes = [x for x in changes if x[0] < t0]
        changes.append((t0, *cases_of(c)))
    if changes:
        track = apply_cases(track, sorted(changes, key=lambda x: x[0]), cell_centres(samples))
    for c in m.get("plein", []):                         # plein écran forcé sur quelqu'un (cx), de "at" à "jusqua" (mots)
        t0, t1 = c.get("t0", t_of(c.get("at"))), c.get("t1", t_of(c["jusqua"]) if c.get("jusqua") else after)
        nt = []
        for a, b, cx, sp, pl in track:
            if b <= t0 or a >= t1:
                nt.append((a, b, cx, sp, pl))
                continue
            if a < t0:
                nt.append((a, t0, cx, sp, pl))
            nt.append((max(a, t0), min(b, t1), c["cx"], True, None))
            if b > t1:
                nt.append((t1, b, cx, sp, pl))
        track = nt
    if m.get("zones"):                                   # streamer de jeu (27/11) : sa webcam en haut, le jeu en bas,
        track = [(0.0, after, 0.5, True, tuple(("zone", *z) for z in m["zones"]))]   # tout le clip
    brolls = []
    for br in m.get("broll", []):
        t0, t1 = broll_window(find_word(mots, br["at"]), lead=br.get("avant", 0.25), dur=br.get("dur"))
        if br.get("until"):                              # longue illustration : jusqu'à ce mot
            t1 = max(t1, broll_window(find_word(mots, br["until"]))[1])
        if br.get("rush"):                               # ce que l'émission affiche (photo, vidéo à l'écran)
            brolls.append({"t0": t0, "t1": min(t1, after), "fichier": "rush.mp4", "depuis": t0,
                           "cadrage": crop_position(br.get("x", 0.5)), "echelle": br.get("zoom", 1),
                           "sans_flash": br.get("sans_flash", False)})
            continue
        if br.get("file"):                               # une vraie vidéo (extrait téléchargé)
            f = (ROOT / br["file"]).resolve()
        else:
            f = pexels_video(br.get("query"), t1 - t0 + 0.3, br.get("pexels"))
        brolls.append({"t0": t0, "t1": min(t1, after), "fichier": str(f), "depuis": br.get("depuis", 0),
                       "cadrage": crop_position(br["x"]) if "x" in br else br.get("cadrage", "centre"),
                       "echelle": br.get("zoom", 1), "sans_flash": br.get("sans_flash", False)})
    # motion design plein écran (montage/src/composants/Motion.tsx) : du mot at au mot until ; il remplace
    # les images d'illustration qui tombent dessous.
    motions = []
    for mo in m.get("motion", []):
        t0 = max(0.0, find_word(mots, mo["at"])["debut"] - 0.15)
        t1 = min(after, (find_word(mots, mo["until"])["fin"] if mo.get("until") else t0 + mo.get("dur", 2.5)) + 0.3)
        extra = {k: v for k, v in mo.items() if k not in ("at", "until", "dur")}
        motions.append({"type": "motion", "debut": round(t0, 3), "fin": round(t1, 3), **extra})
    brolls = [b for b in brolls if not any(b["t0"] < x["fin"] and b["t1"] > x["debut"] for x in motions)]
    brolls.sort(key=lambda b: b["t0"])
    for x, y in zip(brolls, brolls[1:]):                 # deux illustrations qui se chevauchent
        if y["t0"] < x["t1"]:
            x["t1"] = y["t0"]
    # "secousses": false (« l'écran qui chicote, pour ce podcast, le fait pas ») :
    # ni zoom sec à chaque coupe, ni secousse ; il reste le zoom lent.
    plans = build_plans(track, cut_points(segs), brolls, after,
                        punch_force=12 if m.get("secousses", True) else 0)
    legende_fin = min(after, m.get("legende_secondes", LEGENDE_SECONDS)) if m.get("legende") else 0.0
    for p in plans:                                      # la caméra suit le visage, plan par plan
        follow_faces(p, samples)
    for p in plans:                                      # sous-titres jamais sur les yeux ni la bouche
        p["sousTitres"] = subtitle_y(face_boxes(p, samples))
    for o in m.get("sous_titres_y", []):                 # hauteur choisie à la main à partir d'un mot (visage en très
        t = t_of(o.get("at"))                            # gros plan qui bouge : la place calculée tombe sur les yeux)
        for p in plans:
            if p["fin"] > t + 0.11:
                p["sousTitres"] = o["y"]
    for o in m.get("echelles", []):                      # dézoom choisi à la main (front coupé en gros plan) :
        t0 = t_of(o.get("at"))                           # {"at": mot, "jusqua": mot, "echelle": 0.9}, plans simples
        t1 = t_of(o["jusqua"]) if o.get("jusqua") else after
        for p in plans:
            if "cadrage" in p and p["fin"] > t0 + 0.05 and p["debut"] < t1 - 0.05:
                p["echelle"] = o["echelle"]
                p.pop("punch", None)
                p.pop("punchForce", None)
    for o in m.get("cadrages", []):                      # recadrage horizontal choisi à la main (archive sans visage détecté) :
        t0 = t_of(o.get("at")) if o.get("at") else 0.0   # {"jusqua": mot, "x": 0.745} (x = centre du visage, fraction de la source)
        t1 = t_of(o["jusqua"]) if o.get("jusqua") else after
        for p in plans:
            if "cadrage" in p and p["fin"] > t0 + 0.05 and p["debut"] < t1 - 0.05:
                p["cadrage"] = crop_position(o["x"])
    # puis la légende, là où elle ne cache ni un visage ni les sous-titres de ses 5 premières secondes
    legende_y = m.get("legende_y") or place_legende(plans, samples, legende_fin)
    for p in plans:
        p.pop("_illustration", None)
    if m.get("ajustement") == "flou":                    # montage sûr : l'image 16:9 entière au milieu, sans zoom ni punch
        for p in plans:
            p["ajustement"] = "flou"
            p["zoom"] = 0
            p["echelle"] = 1.0
            p["punchs"] = []
            p["punchForce"] = 0
            p["secousses"] = []
        for o in m.get("echelles", []):                  # raccord de même plan : échelle à la main, bornes en secondes du clip
            if "debut" in o:
                for p in plans:
                    if p["debut"] >= o["debut"] - 0.05 and p["fin"] <= o.get("fin", after) + 0.05:
                        p["echelle"] = o["echelle"]
    timeline = {
        "nom": name,
        "voix": "voix.m4a",
        "minutage": "minutage.json",
        "duree": round(after, 3),
        "sonsAuto": True,
        # sons tirés dans des familles (souffles, dings, notifs, clics) au lieu d'une rotation fixe de 4
        # transitions : « trop répétitif ». "ambiance": null dans le moment = ancien comportement.
        "ambiance": m.get("ambiance", "sobre"),
        "sonPunch": False,               # pas de son sur les petits zooms automatiques…
        "flashAuto": False,
        "volumeBruitages": 0.35,
        "sousTitres": {"police": "Luckiest Guy", "taille": 135, "position": SUB_Y, "motsMax": 2,
                       "caracteresMax": 12, "actif": "orange", **m.get("sous_titres", {})},
        "couleurs": m.get("couleurs", {}),
        "plans": plans,
        "calques": ([{"type": "accroche", "texte": wrap_hook(m["hook"].upper()), "debut": 0.0,
                      "fin": m.get("hook_secondes", HOOK_SECONDS), "y": hook_y(m), "son": False}]
                    if m.get("hook") and not m.get("legende") else [])
                   + ([{"type": "legende", "texte": m["legende"], "debut": 0.0,
                        "fin": round(min(after, m.get("legende_secondes", LEGENDE_SECONDS)), 3),
                        "y": legende_y, "son": False}] if m.get("legende") else []) + motions,
    }
    for p in timeline["plans"]:
        for w in m.get("punch", []):
            t = find_word(mots, w)["debut"]
            if p["debut"] <= t < p["fin"] and p["fichier"] == "rush.mp4":
                p.setdefault("punch", []).append(t)
                p.setdefault("punchForce", 12)
                p["secousse"] = [t]
    if timeline["ambiance"]:                             # …mais un ding / une clochette sur chaque mot fort choisi
        choc = "cinematic-boom" if timeline["ambiance"] == "studio" else "@ding"   # le « doum » en studio
        timeline["sons"] = [{"t": find_word(mots, w)["debut"], "son": choc} for w in m.get("punch", [])]
    tl = out_dir / "timeline.json"
    tl.write_text(json.dumps(timeline, ensure_ascii=False, indent=1))
    cmd = ["npm", "run", "--silent", "video", "--", str(tl)]
    if jusqua:
        cmd += ["--jusqua", str(jusqua)]
    r = subprocess.run(cmd, cwd=MONTAGE, capture_output=True, text=True)
    sys.stdout.write("\n".join(ln for ln in r.stdout.splitlines() if not ln.startswith("Rendered")) + "\n")
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        sys.exit(f"rendu raté pour {name}")
    final = clip.OUT / vid / "premium" / f"{name}.mp4"
    final.parent.mkdir(parents=True, exist_ok=True)
    (out_dir / "sortie" / f"{name}.mp4").replace(final)
    if m.get("musique"):                                 # type C : la musique porte le clip
        mu = m["musique"]
        add_music(final, (ROOT / mu["fichier"]).resolve(), mu.get("db", -15), mu.get("depuis", 0))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(final), "-vf", "blackdetect=d=0.03:pix_th=0.05",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    blacks = re.findall(r"black_start:([0-9.]+)", r.stderr)
    if blacks:                                           # contrôle : aucune image noire
        print(f"⚠ images noires à {', '.join(blacks)} s")
    print(f"-> {final}")
    return final


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main():
    load_env()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("id")
    p.add_argument("moments")
    p.add_argument("--only")
    p.add_argument("--jusqua", type=float)
    a = p.parse_args()
    for m in json.loads(Path(a.moments).read_text()):
        if a.only and m["name"] != a.only:
            continue
        if not m.get("hook") and not m.get("legende"):
            sys.exit(f"{m['name']} : pas de \"hook\" (la phrase d'accroche est obligatoire)")
        make_premium(a.id, m, a.jusqua)


if __name__ == "__main__":
    main()
