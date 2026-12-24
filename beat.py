#!/usr/bin/env python3
"""beat.py — les edits « musique » : une phrase face caméra, puis boum, plein de plans collés sur la musique.

  beat.py <beat.json> [--only NOM] [--out DOSSIER]
  beat.py musique <son.mp3>            analyse une musique : tempo, coups forts, moment où elle « part »
  beat.py planche <video> [pas] [de] [a]   vignettes toutes les `pas` s (3 par défaut), l'heure écrite dessus

Méthode et règles : .claude/skills/edit/SKILL.md. Un edit :
  "NOM": {
    "intro":   {"src": "...", "de": 25.4, "a": 33.2, "texte": true, "serre": 1.6, "y": 0.4,
                "plans": [{"at": "younger", "src": "...", "de": 60}, …]},
               la phrase (sa voix, son visage), recalée sur ses mots ; 5-8 s pour une vraie montée (
               « une phrase plus longue, des moments plus longs, comme ça il y a un plus gros build-up ») ;
               plans = pendant qu'elle continue de parler, on passe sur des plans lents (at = un mot de la phrase,
               « mot#2 » = 2e fois, ou une seconde ; "suite": true = la même vidéo qui continue, recadrée
               avec "x") ; texte = ses mots un par un en gros
    "musique": {"src": "work/musique/x.mp3", "drop": 31.2, "volume_intro": "auto", "montee": 0.5},
               drop = seconde de la musique où le montage démarre (« auto » : là où l'énergie monte le plus) ;
               la musique joue sous sa phrase, nettement plus bas que sa voix, et le
               montage démarre pile sur le coup du drop (recalé sur le coup le plus fort autour), où elle
               repasse d'un coup plus fort que sa voix (volumes mesurés, voir niveaux())
    "duree": 16,                       durée totale
    "plans": [{"src": "...", "de": 12.4, "x": 0.4, "effet": "flash"}, …]
               mis dans l'ordre, un par coupe (repris depuis le début s'il en manque) ; de = l'instant où le
               geste commence (on coupe sur l'action) ; x = où cadrer (sinon trouvé tout seul) ;
               effet : "flash" (blanc), "lent" (avance doucement), "punch" (zoom sec, par défaut) ;
               "cadre": "carre" = plan en carré sur son image floue (quand le geste sortirait du vertical)
    "coupes":  {"min": 0.42, "max": 1.4},   écart entre deux coupes, en secondes
    "flash_auto": 0.12                 part des coups les plus forts qui reçoivent un flash blanc
    "fin": {"src": "...", "de": 134.0, "min": 1.3, "max": 1.8}
               le dernier plan, imposé (un geste marquant : coucou, bras levés) ; l'edit finit avec lui
  }
Sortie : out/beat/<NOM>.mp4 (1080x1920, 30 i/s).
"""
import argparse
import json
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30
FRAME = 1.0 / FPS
SUJET = ROOT / "tools" / "sujet"
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"


# ---------------------------------------------------------------- musique

def analyse_musique(path):
    """Tempo, temps, coups (instant + force 0-1) et énergie ; mis en cache à côté du fichier."""
    path = Path(path)
    cache = path.with_suffix(path.suffix + ".beat.json")
    if cache.exists():
        res = json.loads(cache.read_text())
        if res.get("version") == 2:
            return res
    import librosa
    import numpy as np
    from scipy.ndimage import maximum_filter1d
    y, sr = librosa.load(str(path), sr=22050, mono=True)
    hop = 512
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    tempo, beats = librosa.beat.beat_track(onset_envelope=env, sr=sr, hop_length=hop, units="time")
    # force d'un coup = par rapport aux 4 s autour : un piano doux a ses coups, comme une batterie
    # (sans ça, sur une ballade, le détecteur n'entend rien pendant 10 s et on coupe au hasard)
    local = env / np.maximum(maximum_filter1d(env, size=int(4 * sr / hop)), 1e-6)
    frames = librosa.onset.onset_detect(onset_envelope=local, sr=sr, hop_length=hop, delta=0.1, wait=4)
    times = librosa.frames_to_time(frames, sr=sr, hop_length=hop)
    onsets = [[round(float(t), 3), round(float(local[f]), 3)] for t, f in zip(times, frames)]
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    rt = librosa.frames_to_time(range(len(rms)), sr=sr, hop_length=hop)
    step = max(1, int(0.25 / (hop / sr)))           # énergie toutes les 0,25 s
    energie = [[round(float(rt[i]), 2), round(float(rms[i:i + step].mean()), 5)] for i in range(0, len(rms), step)]
    res = {"version": 2, "duree": round(len(y) / sr, 2), "tempo": round(float(np.atleast_1d(tempo)[0]), 1),
           "beats": [round(float(b), 3) for b in beats], "onsets": onsets, "energie": energie}
    cache.write_text(json.dumps(res))
    return res


def trouve_drop(energie, a=3.0, b=60.0, fenetre=2.0):
    """Le moment où la musique « part » : la plus forte hausse d'énergie (moyenne des `fenetre` s après
    contre les `fenetre` s avant), entre a et b secondes."""
    best, best_t = None, a
    for t, _ in energie:
        if not (a <= t <= b):
            continue
        avant = [e for x, e in energie if t - fenetre <= x < t]
        apres = [e for x, e in energie if t <= x < t + fenetre]
        if not avant or not apres:
            continue
        gain = sum(apres) / len(apres) - sum(avant) / len(avant)
        if best is None or gain > best:
            best, best_t = gain, t
    return best_t


def volume_intro(energie, drop, L, part=0.35):
    """Volume de la musique sous la phrase : qu'elle sonne à ~35 % du volume du drop, quelle que soit la
    musique (une montée déjà douce reste à fond, une musique déjà forte est baissée). « la
    musique en fond quand elle parle, à volume plus bas ; dès qu'il y a le drop, bam, elle explose »."""
    avant = [e for t, e in energie if drop - L <= t < drop] or [1e-6]
    apres = [e for t, e in energie if drop <= t < drop + 2] or [1e-6]
    a, b = sum(avant) / len(avant), sum(apres) / len(apres)
    return round(min(1.0, max(0.15, part * b / max(a, 1e-6))), 2)


def cale_drop(onsets, t, rayon=0.4):
    """Le drop exact : le coup le plus fort à ±rayon s de t (l'énergie ne donne t qu'au quart de seconde
    près : un montage qui part 0,27 s après le coup, ça s'entend tout de suite)."""
    near = [(s - 0.5 * abs(o - t) / rayon, o) for o, s in onsets if abs(o - t) <= rayon]
    return max(near)[1] if near else t


def plan_coupes(onsets, beats, t0, t1, mini=0.42, maxi=1.4):
    """Les instants de coupe entre t0 et t1, posés sur les coups de la musique.

    À chaque pas, on prend le coup le plus fort entre +mini et +maxi, bonus s'il tombe sur un temps
    (ou un demi-temps) ; s'il n'y en a aucun, le temps suivant, sinon +maxi. t0 est toujours une coupe."""
    grid = list(beats)
    if len(beats) > 1:
        grid += [(x + y) / 2 for x, y in zip(beats, beats[1:])]

    def on_grid(t):
        return any(abs(t - g) <= 0.045 for g in grid)

    cuts, t = [t0], t0
    while True:
        cands = [(s * (1.4 if on_grid(o) else 1.0), o) for o, s in onsets if t + mini <= o <= min(t + maxi, t1)]
        if cands:
            nxt = max(cands)[1]
        else:
            nb = [b for b in beats if t + mini <= b <= t + maxi]
            nxt = nb[0] if nb else t + maxi
        if nxt >= t1 - mini / 2:
            break
        cuts.append(nxt)
        t = nxt
    return cuts


def forts(onsets, cuts, part):
    """Les coupes qui tombent sur les coups les plus forts (la part `part` du haut) → flash."""
    def force(c):
        near = [s for o, s in onsets if abs(o - c) <= 0.05]
        return max(near) if near else 0.0
    k = max(1, round(len(cuts) * part)) if part > 0 else 0
    ranked = sorted(cuts[1:], key=force, reverse=True)       # pas la première : elle a déjà sa transition
    return set(ranked[:k])


def rms(src, de, duree):
    """Volume moyen (RMS) d'un morceau de son, mesuré sur le fichier."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{de:.3f}", "-t", f"{duree:.3f}", "-i", str(src), "-vn",
                          "-ac", "1", "-ar", "22050", "-f", "f32le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.float32)
    return float(np.sqrt(np.mean(a ** 2))) if len(a) else 0.0


def niveaux(voix, avant, apres, fort=1.6, dessous=0.3):
    """(gain de sa voix, gain de la musique sous la phrase, gain de la musique après le drop).
    On ne monte jamais la musique (14/11 : poussée ×2 à ×4, elle saturait, « les sons sont éclatés ») :
    on règle sa voix pour que la musique après le drop sonne `fort` fois plus fort qu'elle (×2,6 le 14/11 :
    « le drop est trop fort », « le son après la transition est trop fort » → ×1,6),
    et la musique sous la phrase à `dessous` fois sa voix (on l'entend, on comprend la phrase)."""
    g_voix = min(3.0, (apres / fort) / max(voix, 1e-6))
    # voix trop basse pour monter assez (×3 au plus, sinon le souffle monte) : c'est la musique qui descend
    g_apres = min(1.0, fort * voix * g_voix / max(apres, 1e-6))
    g_avant = min(g_apres, max(0.02, dessous * voix * g_voix / max(avant, 1e-6)))
    return round(g_voix, 3), round(g_avant, 3), round(g_apres, 3)


# ---------------------------------------------------------------- images

@lru_cache(None)
def taille(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout
    w, h = out.strip().split("\n")[0].split(",")[:2]
    return int(w), int(h)


@lru_cache(None)
def sujet_x(src, t):
    """Où est la personne (fraction de la largeur) à l'instant t : visage s'il est assez grand, sinon corps."""
    if not SUJET.exists():
        subprocess.run(["swiftc", "-O", str(ROOT / "tools" / "sujet.swift"), "-o", str(SUJET)], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        xs = []
        for k, dt in enumerate((0.1, 0.5)):
            img = Path(tmp) / f"{k}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t + dt:.3f}", "-i", str(src), "-frames:v", "1",
                            "-vf", "scale=640:-2", str(img)], check=True)
            r = json.loads(subprocess.run([str(SUJET), str(img)], capture_output=True, text=True).stdout or "{}")
            v = [f for f in r.get("visages", []) if f[2] >= 0.04]
            if v:
                xs.append(v[0][0])
            elif r.get("corps"):
                xs.append(r["corps"][0][0])
        return sum(xs) / len(xs) if xs else 0.5


def crop_916(src, x, serre=1.0, y=0.5):
    """Filtre ffmpeg : recadre la source en 9:16 autour de x (fraction), puis 1080x1920.
    serre > 1 : plus près (serre=1.6 → un cadre 1,6 fois plus petit), centré sur (x, y)."""
    w, h = taille(src)
    if w / h > W / H:
        ch = int(h / serre) // 2 * 2
        cw = int(ch * W / H) // 2 * 2
        left = min(max(0, int(x * w - cw / 2)), w - cw)
        top = min(max(0, int(y * h - ch / 2)), h - ch)
        return f"crop={cw}:{ch}:{left}:{top},scale={W}:{H}"
    ch = int(w * H / W) // 2 * 2
    return f"crop={w}:{ch}:0:{(h - ch) // 2},scale={W}:{H}"


def zoom(expr):
    """Zoom qui varie dans le temps (expr en fonction de t, 1 = rien), recadré au centre."""
    return (f"scale=w='trunc({W}*({expr})/2)*2':h='trunc({H}*({expr})/2)*2':eval=frame,"
            f"crop={W}:{H}:(in_w-{W})/2:(in_h-{H})/2")


def mot_png(path, mot, size=150):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(FONT, size, index=1)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    while d.textlength(mot, font=font) > W - 120 and size > 60:
        size -= 10
        font = ImageFont.truetype(FONT, size, index=1)
    tw = d.textlength(mot, font=font)
    d.text(((W - tw) / 2, H * 0.62), mot, font=font, fill=(255, 255, 255, 255),
           stroke_width=max(4, size // 18), stroke_fill=(0, 0, 0, 255))
    img.save(path)


def etoile(mot):
    bad = {"fucking": "f*cking", "fuck": "f*ck", "shit": "sh*t", "bitch": "b*tch"}
    low = mot.lower().strip(".,!?")
    return bad.get(low, mot)


# ---------------------------------------------------------------- montage

def build(name, e, out_dir):
    tmp = Path(tempfile.mkdtemp(prefix=f"beat-{name}-"))
    intro = e["intro"]
    isrc = ROOT / intro["src"]
    wj = isrc.parent / "words.json"
    iwords = json.loads(wj.read_text()) if wj.exists() else []
    if iwords and not intro.get("brut"):            # la phrase commence et finit pile sur ses mots
                                                    # ("brut": true = bornes vérifiées à l'oreille, gardées)
        inside = [w for w in iwords if w["s"] >= intro["de"] - 0.05 and w["e"] <= intro["a"] + 0.05]
        if inside:
            k = iwords.index(inside[-1])
            nxt = iwords[k + 1]["s"] if k + 1 < len(iwords) else inside[-1]["e"] + 0.2
            intro = {**intro, "de": round(inside[0]["s"] - 0.04, 3), "a": round(min(inside[-1]["e"] + 0.12, nxt), 3)}
    # ses mots, au vrai moment où elle les dit : la phrase retranscrite seule (whisper place mieux les mots
    # sur un passage court), puis chaque mot recalé par alignement forcé sur sa voix (14/11 : « tu dis le mot
    # quand elle le dit, pas avant », même quand elle bégaie)
    import clip
    iwords = clip.fix_words(clip.transcribe_aligne(str(isrc), intro["de"], intro["a"]), intro.get("fix"))
    L = round(intro["a"] - intro["de"], 3)
    D = float(e["duree"])
    mus = e["musique"]
    m = analyse_musique(ROOT / mus["src"])
    if mus.get("drop", "auto") == "auto":
        drop = cale_drop(m["onsets"], trouve_drop(m["energie"], a=max(3.0, L + 1.0)))
    else:
        drop = cale_drop(m["onsets"], float(mus["drop"]), rayon=0.12)   # donné à la main : juste recalé
    off = drop - L                                  # seconde de la musique jouée à t=0 de l'edit

    c = e.get("coupes", {})
    cuts_song = plan_coupes(m["onsets"], m["beats"], drop, drop + D - L, c.get("min", 0.42), c.get("max", 1.4))
    flashes = forts(m["onsets"], cuts_song, e.get("flash_auto", 0.12))
    # temps de l'edit ; chaque coupe une image avant le coup (ça se sent pile dessus)
    cuts = [round(x - off - (FRAME if i else 0), 3) for i, x in enumerate(cuts_song)]
    fin = e.get("fin")
    if fin:                                         # le dernier plan est imposé : un geste marquant (14/11 :
        mn, mx = float(fin.get("min", 1.3)), float(fin.get("max", 1.8))   # « elle fait coucou » plutôt que
        keep = [k for k, c in enumerate(cuts) if D - c >= mn] or [0]       # « elle se touche les cheveux »)
        cuts, cuts_song = cuts[:keep[-1] + 1], cuts_song[:keep[-1] + 1]
        D = round(min(D, cuts[-1] + mx), 3)
    bounds = cuts + [D]
    plans = e["plans"]
    msrc = ROOT / mus["src"]
    g_voix, g_avant, g_apres = niveaux(rms(isrc, intro["de"], L), rms(msrc, max(0.0, drop - L), L),
                                       rms(msrc, drop, 2.0))
    if mus.get("volume_intro", "auto") != "auto":
        g_avant = float(mus["volume_intro"])
    print(f"{name} : phrase {L:.1f} s, drop {drop:.2f} s, voix x{g_voix}, musique x{g_avant} sous la phrase "
          f"puis x{g_apres}, tempo {m['tempo']}, "
          f"{len(cuts)} coupes, {len(plans)} plans" + (" (repris)" if len(cuts) > len(plans) else ""))

    cmd = ["ffmpeg", "-y", "-v", "error"]
    filt = []
    grade = "eq=contrast=1.08:saturation=1.12,unsharp=5:5:0.6"
    # pendant la montée : plus sombre et moins de couleur, pour que tout éclate au drop
    grade_montee = "eq=contrast=1.05:saturation=0.75:brightness=-0.03,unsharp=5:5:0.4"

    # 1. l'intro (la montée) : elle parle, puis des plans lents pendant que la phrase continue ;
    #    zoom qui avance doucement, flou de vitesse sur les 4 dernières images avant le drop
    def at_rel(a):
        if isinstance(a, (int, float)):
            return float(a)
        mot, _, nth = str(a).partition("#")
        hits = [w for w in iwords if intro["de"] <= w["s"] < intro["a"]
                and w["t"].lower().strip(".,!?;:") == mot.lower()]
        if len(hits) < int(nth or 1):
            sys.exit(f"{name} : mot « {a} » introuvable dans la phrase")
        return round(hits[int(nth or 1) - 1]["s"] - intro["de"], 3)

    segs = [(0.0, {"src": intro["src"], "de": intro["de"], "x": intro.get("x"), "gel": intro.get("gel", 0),
                   "serre": intro.get("serre", 1.0), "y": intro.get("y", 0.5)})]
    def sur_la_musique(t, rayon=0.25):
        """Une coupe de la montée tombe sur le mot voulu ET sur une note : la plus forte à ±0,25 s."""
        if t <= 0:
            return t
        near = [(s - abs(o - off - t) / rayon * 0.5, o) for o, s in m["onsets"] if abs(o - off - t) <= rayon]
        return round(max(near)[1] - off - FRAME, 3) if near else t

    for p in intro.get("plans", []):
        if p.get("suite"):                          # la même vidéo continue (autre cadrage) : lèvres synchro,
            t = at_rel(p["at"])                     # donc ni recalée sur la musique ni décalée
            segs.append((t, {**p, "src": intro["src"], "de": round(intro["de"] + t, 3)}))
        else:
            segs.append((sur_la_musique(at_rel(p["at"])), p))
    segs.sort(key=lambda z: z[0])
    ends = [z[0] for z in segs[1:]] + [cuts[0]]
    keep = [(sg, t1) for sg, t1 in zip(segs, ends) if t1 - sg[0] >= FRAME]   # un plan « at »: 0 remplace son visage
    segs, ends = [k[0] for k in keep], [k[1] for k in keep]
    n_in = 0
    intro_labels = []
    for k, ((t0, p), t1) in enumerate(zip(segs, ends)):
        d = round(t1 - t0, 3)
        src = ROOT / p["src"]
        x = p.get("x") or sujet_x(str(src), p["de"])
        gel = float(p.get("gel", 0))                # source qui change de plan juste après « de » : on part
        cmd += ["-ss", f"{p['de'] + gel:.3f}", "-t", f"{d + 0.05:.3f}", "-i", str(src)]   # de l'image d'après,
        z = f"1+0.10*t/{max(d, 0.1):.3f}"           # figée `gel` s (lèvres décalées de rien)
        if k == len(segs) - 1:                      # le dernier : accélère dans le drop
            z += f"+0.25*pow(max(0,t-{d - 0.15:.3f})/0.15,2)"
        tp = f",tpad=start_duration={gel}:start_mode=clone" if gel else ""
        cadre = crop_916(str(src), x, float(p.get("serre", 1.0)), float(p.get("y", 0.5)))
        chain = f"[{n_in}:v]fps={FPS}{tp},{cadre},setsar=1,{zoom(z)},{grade_montee}"
        if k == len(segs) - 1:
            chain += f",boxblur=12:2:enable='gte(t,{d - 4 * FRAME:.3f})'"
        filt.append(chain + f",trim=duration={d:.3f},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[i{k}]")
        intro_labels.append(f"[i{k}]")
        n_in += 1
    filt.append("".join(intro_labels) + f"concat=n={len(intro_labels)}:v=1:a=0[p0]")

    # 2. un plan par coupe
    for i in range(len(cuts)):
        p = fin if (fin and i == len(cuts) - 1) else plans[i % len(plans)]
        d = round(bounds[i + 1] - bounds[i], 3)
        src = ROOT / p["src"]
        x = p.get("x") or sujet_x(str(src), p["de"])
        cmd += ["-ss", f"{p['de']:.3f}", "-t", f"{d + 0.05:.3f}", "-i", str(src)]
        eff = p.get("effet") or ("lent" if d >= 1.15 else "punch")
        z = "1+0.07*t/%.3f" % d if eff == "lent" else "1+0.14*pow(max(0,1-t/0.22),2)"
        if p.get("cadre") == "carre":               # plan trop serré pour le vertical (le geste sortirait du
            sw, sh = taille(str(src))               # cadre) : le plan en carré au milieu, sur son image floue
            side = min(sw, sh) // 2 * 2
            left = min(max(0, int(x * sw - side / 2)), sw - side)
            filt.append(f"[{n_in}:v]fps={FPS},split[fd{i}][av{i}];"
                        f"[fd{i}]{crop_916(str(src), x)},setsar=1,boxblur=24:3,eq=brightness=-0.12[fdb{i}];"
                        f"[av{i}]crop={side}:{side}:{left}:{(sh - side) // 2},scale={W}:{W},setsar=1[avs{i}];"
                        f"[fdb{i}][avs{i}]overlay=0:{(H - W) // 2}[cr{i}]")
            chain = f"[cr{i}]setsar=1,{zoom(z)},{grade}"
        else:
            chain = f"[{n_in}:v]fps={FPS},{crop_916(str(src), x)},setsar=1,{zoom(z)},{grade}"
        if eff == "flash" or (cuts_song[i] in flashes and eff != "lent"):
            chain += ",fade=t=in:st=0:d=0.16:color=white"
        if i == 0:                                  # le drop : flash blanc court
            chain += ",fade=t=in:st=0:d=0.10:color=white"
        filt.append(chain + f",trim=duration={d:.3f},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[p{i + 1}]")
        n_in += 1
    n = len(cuts) + 1
    filt.append("".join(f"[p{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[cat]")

    # 3. ses mots, un par un, en gros, pendant l'intro
    last = "cat"
    if intro.get("texte"):
        words = [w for w in iwords if intro["de"] - 0.05 <= w["s"] < intro["a"]]
        for k, w in enumerate(words):
            s = max(0.0, w["s"] - intro["de"])
            en = (words[k + 1]["s"] - intro["de"]) if k + 1 < len(words) else cuts[0]
            png = tmp / f"m{k}.png"
            mot_png(png, etoile(w["t"].strip()).upper().strip(".,!?;:"))
            cmd += ["-i", str(png)]
            filt.append(f"[{last}][{n_in}:v]overlay=0:0:enable='between(t,{s:.3f},{en:.3f})'[t{k}]")
            last = f"t{k}"
            n_in += 1

    # 4. le son : sa voix, la musique dessous puis à fond d'un coup au drop
    cmd += ["-ss", f"{intro['de']:.3f}", "-t", f"{L:.3f}", "-i", str(isrc)]
    vi = n_in
    n_in += 1
    mstart = max(0.0, off)
    cmd += ["-ss", f"{mstart:.3f}", "-t", f"{D:.3f}", "-i", str(ROOT / mus["src"])]
    mi = n_in
    # la musique monte pendant `montee` s jusqu'au drop (14/11 : « ça doit monter, mais pendant une demi-seconde »)
    montee = float(mus.get("montee", 0.5))
    delay = int(max(0.0, -off) * 1000)
    filt.append(f"[{mi}:a]adelay={delay}|{delay},volume='{g_avant}+({g_apres}-{g_avant})*min(1,max(0,(t-{cuts[0] - montee:.3f})/{montee}))':eval=frame,"
                f"afade=t=out:st={D - 0.6:.3f}:d=0.6[mus]")
    filt.append(f"[{vi}:a]volume={g_voix},apad[voix]")
    filt.append(f"[voix][mus]amix=inputs=2:duration=longest:normalize=0,atrim=0:{D:.3f}[aout]")

    out = out_dir / f"{name}.mp4"
    brut = tmp / "brut.mkv"
    cmd += ["-filter_complex", ";".join(filt), "-map", f"[{last}]", "-map", "[aout]", "-t", f"{D:.3f}",
            "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "pcm_f32le", str(brut)]
    subprocess.run(cmd, check=True)
    # volume d'ensemble : la crête à -1,5 dB, d'un seul réglage (rien n'est écrasé, rien ne sature)
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(brut), "-vn", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    peak = float(np.abs(np.frombuffer(raw, dtype=np.float32)).max()) or 1.0
    gain_db = round(-1.5 - 20 * np.log10(peak), 2)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(brut), "-c:v", "copy", "-af", f"volume={gain_db}dB",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
    (out_dir / f"{name}.coupes.json").write_text(json.dumps({"drop": drop, "offset": off, "coupes": cuts,
                                                             "gain_voix": g_voix, "gain_avant": g_avant,
                                                             "gain_apres": g_apres, "gain_final_db": gain_db,
                                                             "phrase": [intro["de"], intro["a"]]}))
    print(f"  -> {out}")
    return out


def planche(video, pas=3.0, de=0.0, a=None):
    """Vignettes d'une vidéo avec l'instant écrit dessus → <video>.planche.jpg (pour choisir les plans)."""
    from PIL import Image, ImageDraw, ImageFont
    video = Path(video)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(video)], capture_output=True, text=True).stdout)
    a = min(a or dur, dur)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{de}", "-to", f"{a}", "-i", str(video), "-vf",
                        f"fps=1/{pas},scale=240:-2", f"{tmp}/%04d.jpg"], check=True)
        imgs = sorted(Path(tmp).glob("*.jpg"))
        if not imgs:
            sys.exit("aucune image")
        tw, th = Image.open(imgs[0]).size
        cols = 10
        sheet = Image.new("RGB", (cols * tw, -(-len(imgs) // cols) * th), "black")
        font = ImageFont.truetype(FONT, 22, index=1)
        for k, p in enumerate(imgs):
            im = Image.open(p)
            d = ImageDraw.Draw(im)
            d.text((6, 4), f"{de + k * pas:.0f}", font=font, fill="yellow", stroke_width=3, stroke_fill="black")
            sheet.paste(im, ((k % cols) * tw, (k // cols) * th))
    out = video.with_name(video.stem + ".planche.jpg")
    sheet.save(out, quality=80)
    print(out)
    return out


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "musique":
        m = analyse_musique(sys.argv[2])
        drop = cale_drop(m["onsets"], trouve_drop(m["energie"]))
        print(f"durée {m['duree']} s, tempo {m['tempo']}, {len(m['onsets'])} coups, drop proposé {drop:.2f} s")
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "planche":
        planche(sys.argv[2], *[float(x) for x in sys.argv[3:6]])
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--only")
    ap.add_argument("--out", default=str(ROOT / "out" / "beat"))
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text())
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, e in spec.items():
        if a.only and name != a.only:
            continue
        build(name, e, out_dir)


if __name__ == "__main__":
    main()
