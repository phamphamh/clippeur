#!/usr/bin/env python3
"""clip.py — d'une vidéo longue à des clips verticaux sous-titrés, tout en local.

  clip.py fetch <url> [--section 600-1200]     télécharge dans work/<id>/
  clip.py transcribe <id> [--lang en]          transcrit mot par mot (whisper local)
  clip.py cut <id> <debut> <fin> [options]     sort un clip 1080x1920 dans out/<id>/
  clip.py cut-all <id> <moments.json>          sort tous les clips d'une liste

Les temps s'écrivent en secondes (754.2) ou en mm:ss (12:34.2).
Dépendances : yt-dlp, ffmpeg, whisper-cli, Pillow.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
OUT = ROOT / "out"
# Les réglages du fichier .env (CLIP_LANG, clés) ; une variable déjà posée dans le terminal passe devant.
_ENV = Path(__file__).resolve().parent / ".env"
for _l in _ENV.read_text().splitlines() if _ENV.exists() else []:
    if "=" in _l and not _l.lstrip().startswith("#"):
        _k, _v = _l.split("=", 1)
        if _v.split("#")[0].strip():
            os.environ.setdefault(_k.strip(), _v.split("#")[0].strip())
MODEL = Path(os.environ.get(
    "WHISPER_MODEL", ROOT / "modeles-whisper/ggml-large-v3-turbo-q5_0.bin"))
FONT = os.environ.get("CLIP_FONT", "/System/Library/Fonts/Supplemental/Arial Black.ttf")

PROMPTS = {
    "en": "Okay. So, here's the thing: you said that, right? Yes, I did.",
    "fr": "D'accord. Alors, voilà le truc : tu as dit ça, non ? Oui, c'est vrai.",
}

# Langue des réécoutes (début calé, sous-titres du clip final) : CLIP_LANG=fr pour une vidéo en français.
LANG = os.environ.get("CLIP_LANG", "en")

W, H, FPS = 1080, 1920, 30
STRIP_H = 260            # hauteur de la bande de sous-titres
YELLOW = (255, 225, 0, 255)
WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)

# Par mise en page : où se pose la vidéo, le titre et les sous-titres (en pixels).
LAYOUTS = {
    "blur":   {"cap_y": 1330, "title_y": 380},   # vidéo 16:9 entière sur fond flou
    "square": {"cap_y": 1250, "title_y": 230},   # carré central sur fond flou
    "crop":   {"cap_y": 1220, "title_y": 230},   # plein écran, recadré en 9:16
}


# ---------- fonctions pures (testées dans tests/) ----------

def parse_t(s):
    """'754.2' ou '12:34.2' ou '1:02:03' -> secondes."""
    parts = str(s).strip().split(":")
    if not 1 <= len(parts) <= 3:
        raise ValueError(f"temps invalide : {s}")
    t = 0.0
    for p in parts:
        t = t * 60 + float(p)
    if t < 0:
        raise ValueError(f"temps négatif : {s}")
    return t


def fmt_t(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"


_NOISE = re.compile(r"^[\[\(\*♪].*[\]\)\*♪]$")
_PUNCT_ONLY = re.compile(r"^[^\w]+$")


def merge_words(segments):
    """Segments whisper.cpp (-sow -ml 1) -> [{t, s, e}] en secondes.

    Recolle la ponctuation isolée et les suites de mot ("'s", "n't") au mot
    précédent, jette les bruits du type [MUSIC] et les segments vides.
    """
    words = []
    for seg in segments:
        raw = seg.get("text", "")
        txt = raw.strip()
        if not txt or _NOISE.match(txt):
            continue
        off = seg.get("offsets", {})
        s, e = off.get("from", 0) / 1000.0, off.get("to", 0) / 1000.0
        glue = _PUNCT_ONLY.match(txt) or not raw.startswith(" ")
        if words and glue:
            words[-1]["t"] += txt
            words[-1]["e"] = max(words[-1]["e"], e)
            continue
        if _PUNCT_ONLY.match(txt):
            continue
        words.append({"t": txt, "s": s, "e": max(e, s)})
    return words


def sentences(words, max_len=14.0):
    """Regroupe en phrases horodatées, pour lire la transcription et choisir les moments."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        if w["t"][-1] in ".?!" or w["e"] - cur[0]["s"] > max_len:
            out.append((cur[0]["s"], cur[-1]["e"], " ".join(x["t"] for x in cur)))
            cur = []
    if cur:
        out.append((cur[0]["s"], cur[-1]["e"], " ".join(x["t"] for x in cur)))
    return out


def window(words, start, end):
    """Mots du clip [start, end], avec des temps relatifs au début du clip."""
    dur = end - start
    out = []
    for w in words:
        mid = (w["s"] + w["e"]) / 2
        if start <= mid < end:
            out.append({"t": w["t"],
                        "s": min(max(w["s"] - start, 0.0), dur),
                        "e": min(max(w["e"] - start, 0.0), dur)})
    return out


def group_words(words, max_words=3, max_chars=16, gap=0.6):
    """Découpe en petits groupes affichés ensemble (2-3 mots, coupe aux pauses et fins de phrase)."""
    groups, cur = [], []
    for w in words:
        if cur:
            text = " ".join(x["t"] for x in cur + [w])
            if (len(cur) >= max_words or len(text) > max_chars
                    or w["s"] - cur[-1]["e"] > gap or cur[-1]["t"][-1] in ".?!"):
                groups.append(cur)
                cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def timeline(groups, dur, hold=0.3):
    """-> [(t_debut, index_groupe ou None, index_mot_actif)] trié, commence à 0.

    None = rien à l'écran. Un groupe reste affiché `hold` secondes après son
    dernier mot, sauf si le groupe suivant arrive avant.
    """
    ev = [(0.0, None, 0)]
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else dur
        for wi, w in enumerate(g):
            ev.append((w["s"], gi, wi))
        off = min(g[-1]["e"] + hold, nxt)
        if off < nxt - 0.05:
            ev.append((off, None, 0))
    # temps strictement croissants, bornés à la durée du clip
    out = []
    for t, gi, wi in ev:
        t = min(max(t, 0.0), dur)
        if out and t <= out[-1][0]:
            if out[-1][1] is None or t == 0.0:
                out[-1] = (out[-1][0], gi, wi)   # un vide de durée nulle est écrasé
                continue
            t = out[-1][0] + 0.01
            if t >= dur:
                continue
        out.append((t, gi, wi))
    return out


# Gros mots : une étoile à la place de la voyelle (F*CK, SH*T). Le son n'est pas touché.
SWEARS = [
    (re.compile(r"F[U]CK"), "F*CK"),
    (re.compile(r"SH[I]T"), "SH*T"),
    (re.compile(r"B[I]TCH"), "B*TCH"),
    (re.compile(r"^C[U]NT(?=S?(?![A-Z]))"), "C*NT"),
    (re.compile(r"^P[U]SSY(?![A-Z])"), "P*SSY"),
    (re.compile(r"^C[O]CK(S|SUCKER)?(?![A-Z])"), r"C*CK\1"),
    (re.compile(r"^D[I]CK(S|HEAD)?\b"), r"D*CK\1"),
    # « JACKASS » n'est pas étoilé : c'est d'abord le nom de l'émission (clips Bam Margera, 28/11 : « JACKA*S » a
    # coûté des refus au contrôle et a été contourné à la main).
    (re.compile(r"^(DUMB|BAD|SMART|KICK)?A[S]S(HOLES?|ES)?(?=[^A-Z]|$)"), r"\1A*S\2"),
    # français
    (re.compile(r"^M[E]RDE"), "M*RDE"),
    (re.compile(r"^P[U]TAIN"), "P*TAIN"),
    (re.compile(r"^C[O]NNARD"), "C*NNARD"),
    (re.compile(r"^ENC[U]L"), "ENC*L"),
    (re.compile(r"^NIQU"), "N*QU"),
]


def censor(text):
    """F*CK, SH*T… sur un mot déjà en majuscules ; les autres mots ne bougent pas."""
    for pat, rep in SWEARS:
        text = pat.sub(rep, text)
    return text


def clean(word):
    """Texte affiché : majuscules, sans virgule ni point au bord du mot, gros mots étoilés.

    On garde ? ! ' - $ % et la ponctuation à l'intérieur des nombres ($16,705.83).
    """
    return censor(word.strip(",.;:\"“”").upper())


def norm(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


def find_phrase(words, phrase):
    """Index du premier mot de la première occurrence de phrase dans words, ou None.

    Sert à démarrer un clip pile sur le premier mot voulu (« Did you see »). Insensible aux mots
    collés ou séparés par whisper (« bootcamp » / « boot camp »).
    """
    want = "".join(norm(x) for x in phrase.split())
    have = [norm(w["t"]) for w in words]
    if not want:
        return None
    for i in range(len(have)):
        if not have[i] or not want.startswith(have[i]):
            continue
        acc = ""
        for k in range(i, len(have)):
            acc += have[k]
            if acc == want:
                return i
            if not want.startswith(acc):
                break
    return None


def silence_threshold(levels, start, end, floor=-35.0, below_voice=20.0):
    """Seuil du blanc pour ce clip : -35 dB, ou plus bas si l'épisode est enregistré faible.

    La voix = 90e centile des niveaux du clip ; est blanc ce qui est 20 dB sous la voix (2B1C : ~-37 dB, quasi inchangé).
    Un épisode à -33 dB de moyenne (Mindful Podcast, 11/11) perdait des mots entiers à -35 dB fixe.
    """
    vals = sorted(db for t, db in levels if start <= t < end)
    if not vals:
        return floor
    voice = vals[min(len(vals) - 1, int(len(vals) * 0.9))]
    return min(floor, voice - below_voice)


def first_speech(levels, silence_db=-35.0):
    """Premier instant parlé dans levels [(temps, dB)], ou None si tout est silencieux.

    Whisper colle le début d'un mot qui suit un silence à la fin de ce qui précède :
    le clip démarrerait sur du silence. On avance donc jusqu'à la vraie reprise.
    """
    for t, db in levels:
        if db >= silence_db:
            return t
    return None


def dead_air_end(levels, min_gap=0.3, silence_db=-35.0):
    """Si levels contient un blanc d'au moins min_gap, l'instant où la parole reprend après."""
    run_start = None
    for t, db in levels:
        if db < silence_db:
            run_start = t if run_start is None else run_start
            continue
        if run_start is not None and t - run_start >= min_gap - 1e-9:
            return t
        run_start = None
    return None


def debuts_syllabes(src, a, b):
    """[(instant, force 0-1)] où une syllabe démarre dans le son de src entre a et b (temps absolus) :
    montées d'énergie de la voix, mesurées sur le son. Force = la montée qui suit, rapportée à la plus forte
    du passage (un mot qui sort d'un silence a une force proche de 1)."""
    import numpy as np
    import librosa
    a = max(0.0, a)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}",
                          "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype=np.float32)
    if len(y) < 1600:
        return []
    env = librosa.onset.onset_strength(y=y, sr=16000, hop_length=160)
    fr = librosa.onset.onset_detect(onset_envelope=env, sr=16000, hop_length=160, backtrack=True)
    top = float(env.max()) or 1.0
    return [(round(float(f) / 100 + a, 3), round(float(env[f:f + 9].max()) / top, 3)) for f in fr]


_ALIGNEUR = {}


def aligne_mots(src, a, b, words):
    """Les mots de whisper (texte gardé), recalés par alignement forcé (modèle MMS de Meta, torchaudio) :
    chaque mot au centième près sur la voix de src entre a et b (temps absolus).

    Whisper place les mots à ±0,4 s, et encore plus mal quand la personne bégaie (« any, any road » : « road »
    0,5 s trop tôt). L'alignement forcé connaît le son de chaque lettre et cale le texte sur la voix.
    Règle du bégaiement (« tu dis le mot quand elle le dit, pas avant ») : un mot qu'elle
    s'y reprend à dire s'affiche dès son premier essai, le mot suivant quand elle le dit vraiment."""
    import numpy as np
    import torch
    import torchaudio
    if not words:
        return words
    if not _ALIGNEUR:
        b_ = torchaudio.pipelines.MMS_FA
        _ALIGNEUR.update(model=b_.get_model(with_star=False).eval(), tok=b_.get_tokenizer(),
                         al=b_.get_aligner())
    a = max(0.0, a)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(src),
                          "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype=np.float32).copy()
    if len(y) < 1600:
        return words
    import unicodedata                              # « été » → « ete » (le modèle ne connaît que a-z)
    norm = [re.sub(r"[^a-z']", "", unicodedata.normalize("NFKD", w["t"].lower())
                   .encode("ascii", "ignore").decode()).strip("'") for w in words]
    idx = [k for k, n in enumerate(norm) if n]
    if not idx:
        return words
    with torch.inference_mode():
        em, _ = _ALIGNEUR["model"](torch.from_numpy(y).unsqueeze(0))
    try:
        spans = _ALIGNEUR["al"](em[0], _ALIGNEUR["tok"]([norm[k] for k in idx]))
    except Exception:                               # texte qui ne colle pas au son : on garde whisper
        return words
    ratio = len(y) / em.size(1) / 16000
    out = [dict(w) for w in words]
    for k, sp in zip(idx, spans):
        out[k]["s"] = round(a + sp[0].start * ratio, 3)
        out[k]["e"] = round(a + sp[-1].end * ratio, 3)
    return regle_begaiement(out, debuts_syllabes(src, a, b))


def regle_begaiement(words, debuts):
    """Un long blanc avant un mot, rempli de voix (une syllabe franche, force ≥ 0,5) : elle s'y reprend à
    plusieurs fois → le mot démarre à son premier essai. Puis tout dans l'ordre."""
    out = [dict(w) for w in words]
    francs = [o for o, f in debuts if f >= 0.5]
    for k in range(1, len(out)):
        gap0, gap1 = out[k - 1]["e"] + 0.05, out[k]["s"] - 0.15
        if gap1 - gap0 > 0.2:
            essais = [o for o in francs if gap0 <= o <= gap1]
            if essais:
                out[k]["s"] = essais[0]
    for k in range(1, len(out)):
        out[k]["s"] = max(out[k]["s"], out[k - 1]["s"] + 0.04)
    return out


def transcribe_aligne(src, a, b, lang=None):
    """transcribe_window, puis chaque mot recalé par alignement forcé (aligne_mots)."""
    return aligne_mots(src, a, b, transcribe_window(src, a, b, lang))


def fix_words(words, fixes):
    """Corrige les noms mal entendus ({"Kelsey": "Kelce"}), ponctuation conservée."""
    if not fixes:
        return words
    out = []
    for w in words:
        t = w["t"]
        for bad, good in fixes.items():
            t = re.sub(rf"(?i)\b{re.escape(bad)}\b", good, t)
        out.append({**w, "t": t})
    return out


# ---------- rendu ----------

def _font(size):
    from PIL import ImageFont
    return ImageFont.truetype(FONT, size)


def render_caption(group, active, path, size=92):
    """Bande transparente avec le groupe de mots, le mot actif en jaune."""
    from PIL import Image, ImageDraw
    texts = [clean(w["t"]) for w in group]
    img = Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    while True:
        f = _font(size)
        space = d.textlength(" ", font=f)
        widths = [d.textlength(t, font=f) for t in texts]
        total = sum(widths) + space * (len(texts) - 1)
        if total <= W - 120 or size <= 40:
            break
        size -= 6
    stroke = max(4, size // 9)
    xs, x = [], (W - total) / 2
    for wd in widths:
        xs.append(x)
        x += wd + space
    y = STRIP_H / 2
    for t, x in zip(texts, xs):                      # contours d'abord…
        d.text((x, y), t, font=f, fill=BLACK, anchor="lm", stroke_width=stroke, stroke_fill=BLACK)
    for i, (t, x) in enumerate(zip(texts, xs)):      # …puis les lettres par-dessus
        d.text((x, y), t, font=f, fill=YELLOW if i == active else WHITE, anchor="lm")
    img.save(path)


def render_title(title, y, path, size=58):
    """Image plein cadre transparente avec le titre dans un cartouche blanc."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if title:
        d = ImageDraw.Draw(img)
        f = _font(size)
        lines, cur = [], ""
        for word in title.split():
            trial = (cur + " " + word).strip()
            if cur and d.textlength(trial, font=f) > W - 200:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        lines.append(cur)
        lh = int(size * 1.25)
        bw = max(d.textlength(l, font=f) for l in lines) + 70
        bh = lh * len(lines) + 44
        x0 = (W - bw) / 2
        d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=26, fill=WHITE)
        for i, l in enumerate(lines):
            d.text((W / 2, y + 22 + lh * i + lh / 2), l, font=f, fill=BLACK, anchor="mm")
    img.save(path)


def video_filter(layout, x):
    """Chaîne ffmpeg qui fabrique le cadre vertical [v0] à partir de la source."""
    bg = ("scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
          "boxblur=6:2,scale=1080:1920,eq=brightness=-0.12")
    if layout == "crop":
        return f"[0:v]fps={FPS},crop=ih*9/16:ih:(iw-ih*9/16)*{x}:0,scale={W}:{H}[v0]"
    if layout == "square":
        return (f"[0:v]fps={FPS},split=2[a][b];[a]{bg}[bg];"
                f"[b]crop=ih:ih:(iw-ih)*{x}:0,scale=1080:1080[fg];[bg][fg]overlay=0:420[v0]")
    return (f"[0:v]fps={FPS},split=2[a][b];[a]{bg}[bg];"
            f"[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2[v0]")


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], **kw)
    if r.returncode != 0:
        sys.exit(f"échec : {' '.join(str(c) for c in cmd[:3])} … (code {r.returncode})")
    return r


def workdir(vid):
    d = WORK / vid
    if not (d / "source.mp4").exists():
        sys.exit(f"pas de vidéo pour '{vid}' — lance d'abord : clip.py fetch <url>")
    return d


def audio_levels(src, a, b, step=0.05):
    """Volume (dB RMS) de src entre a et b, par tranches de step secondes."""
    n = int(48000 * step)
    r = run(["ffmpeg", "-hide_banner", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", src,
             "-vn", "-af", f"aresample=48000,asetnsamples={n},astats=metadata=1:reset=1,"
             "ametadata=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"],
            capture_output=True, text=True)
    times = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    dbs = [-120.0 if "inf" in x else float(x)
           for x in re.findall(r"RMS_level=(-?inf|-?[0-9.]+)", r.stderr)]
    return [(round(a + t, 3), d) for t, d in zip(times, dbs)]


def transcribe_window(src, a, b, lang=None):
    """Transcrit src entre a et b, mot par mot, en temps absolus.

    Sur une fenêtre courte, whisper place les débuts de phrase bien plus juste que sur
    l'épisode entier (mesuré : « Did » à 78.0 s sur l'épisode, 79.5 s sur la fenêtre).
    """
    tmp = Path(src).parent / "tmp"
    tmp.mkdir(exist_ok=True)
    wav, js = tmp / "window.wav", tmp / "window"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", src,
         "-vn", "-ac", "1", "-ar", "16000", wav])
    lang = lang or LANG
    run(["whisper-cli", "-m", MODEL, "-f", wav, "-l", lang, "-sow", "-ml", "1", "-oj",
         "-of", js, "-np", "--prompt", PROMPTS.get(lang, PROMPTS["en"])],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    words = merge_words(json.loads(js.with_suffix(".json").read_text())["transcription"])
    return [{**w, "s": round(w["s"] + a, 3), "e": round(w["e"] + a, 3)} for w in words]


def align(d, start, end, first=None, fixes=None):
    """Début vérifié et mots (temps absolus) d'un moment.

    Avec first (les premiers mots voulus) : le début est calé pile sur ces mots, vérifié à
    l'écoute, et les mots sont retranscrits depuis ce début. Sans : la transcription de l'épisode.
    """
    words = json.loads((d / "words.json").read_text())
    if first:                                            # démarrer pile sur le premier mot
        src = d / "source.mp4"
        words = fix_words(transcribe_window(src, max(start - 1, 0), end + 1), fixes)
        i = find_phrase(words, first)
        if i is None:
            heard = " ".join(w["t"] for w in words[:25])
            sys.exit(f"« {first} » introuvable autour de {start:.1f}s. Entendu : {heard}")
        t = words[i]["s"]
        sil = silence_threshold(audio_levels(src, start, end), start, end)   # épisode enregistré bas
        t = first_speech(audio_levels(src, t, t + 1.5), sil) or t
        # Contrôle : on réécoute les 4 premières secondes à partir de t ; tant que la phrase
        # n'arrive pas dans le premier quart de seconde, on avance jusqu'à elle.
        backed = False
        for _ in range(4):
            head = fix_words(transcribe_window(src, t, t + 4), fixes)
            j = find_phrase(head, first)
            if j is None and not backed:
                # Whisper place parfois le 1er mot trop tard (« Zuck » 0,3 s après le vrai son,
                # Mindful 11/11) : le début tombe dedans et le mot disparaît. On recule une fois.
                backed = True
                t = first_speech(audio_levels(src, t - 0.4, t + 1.5), sil) or t - 0.4
                continue
            if j is None:
                sys.exit(f"début non vérifié : « {first} » pas entendu à {t:.2f}s "
                         f"(entendu : {' '.join(w['t'] for w in head[:10])})")
            lag = head[j]["s"] - t
            if lag <= 0.25:
                break
            t = first_speech(audio_levels(src, t + lag - 0.1, t + lag + 1.5), sil) or t + lag
        else:
            sys.exit(f"début non vérifié : « {first} » arrive encore {lag:.2f}s après {t:.2f}s")
        # Un blanc dans la première seconde (« I get, … I get white coat ») : on le saute
        # si la phrase est encore entendue juste après.
        after = dead_air_end(audio_levels(src, t, t + 1.2), silence_db=sil)
        if after is not None:
            head = fix_words(transcribe_window(src, after, after + 4), fixes)
            j = find_phrase(head, first)
            if j is not None and head[j]["s"] - after <= 0.25:
                t = after
        print(f"début calé sur « {first} » : {start:.2f} -> {t:.2f} (vérifié)")
        start = t
        # Sous-titres : on retranscrit à partir du vrai début, sinon les premiers mots
        # (que whisper avait placés trop tôt) tombent avant le clip et disparaissent.
        words = fix_words(transcribe_window(src, start, end + 0.5), fixes)
    return start, fix_words(words, fixes)


def make_clip(vid, start, end, name=None, title="", layout="blur", x=0.5,
              first=None, fixes=None):
    d = workdir(vid)
    if end <= start:
        sys.exit(f"fin ({end}) avant début ({start})")
    if not (d / "words.json").exists():
        sys.exit(f"pas de transcription — lance d'abord : clip.py transcribe {vid}")
    if layout not in LAYOUTS:
        sys.exit(f"mise en page inconnue : {layout} (choix : {', '.join(LAYOUTS)})")
    total = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                       "-of", "csv=p=0", d / "source.mp4"], capture_output=True, text=True).stdout)
    if start >= total:
        sys.exit(f"début ({start}) après la fin de la vidéo ({total:.1f}s)")
    end = min(end, total)                                # un clip ne dépasse pas la source
    start, words = align(d, start, end, first, fixes)
    dur = end - start
    name = name or f"clip_{int(start):05d}_{int(end):05d}"
    tmp = d / "tmp" / name
    tmp.mkdir(parents=True, exist_ok=True)
    for old in tmp.glob("*"):
        old.unlink()

    from PIL import Image
    blank = tmp / "blank.png"
    Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0)).save(blank)
    groups = group_words(window(words, start, end))
    ev = timeline(groups, dur)
    lines = ["ffconcat version 1.0"]
    for i, (t, gi, wi) in enumerate(ev):
        if gi is None:
            png = blank
        else:
            png = tmp / f"c{i:04d}.png"
            render_caption(groups[gi], wi, png)
        nxt = ev[i + 1][0] if i + 1 < len(ev) else dur
        lines += [f"file '{png.name}'", f"duration {max(nxt - t, 0.01):.3f}"]
    lines.append("file 'blank.png'")
    (tmp / "caps.ffconcat").write_text("\n".join(lines) + "\n")
    lay = LAYOUTS[layout]
    render_title(title, lay["title_y"], tmp / "title.png")

    out = OUT / vid / f"{name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    fc = (video_filter(layout, x)
          + f";[v0][1:v]overlay=0:{lay['cap_y']}[v1];[v1][2:v]overlay=0:0[v]")
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
         "-i", d / "source.mp4", "-f", "concat", "-safe", "0", "-i", tmp / "caps.ffconcat",
         "-i", tmp / "title.png", "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
         "-t", f"{dur:.3f}", "-c:v", "h264_videotoolbox", "-b:v", "8M", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])
    print(f"{out}  ({dur:.1f}s, {len(groups)} sous-titres)")
    return out


# ---------- commandes ----------

def cmd_fetch(a):
    meta = json.loads(run(["yt-dlp", "-J", "--no-playlist", a.url],
                          capture_output=True, text=True).stdout)
    vid = meta["id"]
    d = WORK / vid
    d.mkdir(parents=True, exist_ok=True)
    cmd = ["yt-dlp", "--no-playlist", "-S", "vcodec:h264,res:1080,acodec:m4a",
           "--merge-output-format", "mp4", "--force-overwrites", "-o", d / "source.%(ext)s"]
    if a.section:
        s, e = (parse_t(p) for p in a.section.split("-"))
        cmd += ["--download-sections", f"*{s}-{e}"]
    run(cmd + [a.url])
    for stale in ("words.json", "transcript.txt"):       # nouvelle source = ancienne transcription fausse
        (d / stale).unlink(missing_ok=True)
    (d / "meta.json").write_text(json.dumps({
        "id": vid, "url": a.url, "title": meta.get("title"), "channel": meta.get("channel"),
        "duration": meta.get("duration"), "section": a.section}, ensure_ascii=False, indent=2))
    print(f"id: {vid}\n{d / 'source.mp4'}")


def cmd_transcribe(a):
    d = workdir(a.id)
    if not MODEL.exists():
        sys.exit(f"modèle whisper introuvable : {MODEL} (variable WHISPER_MODEL)")
    run(["ffmpeg", "-y", "-v", "error", "-i", d / "source.mp4", "-vn", "-ac", "1",
         "-ar", "16000", d / "audio.wav"])
    # Sans cette amorce ponctuée, whisper rend parfois tout en minuscules sans ponctuation
    # (vu sur un extrait qui démarre en pleine phrase) : plus de phrases, plus de coupes propres.
    run(["whisper-cli", "-m", MODEL, "-f", d / "audio.wav", "-l", a.lang, "-sow", "-ml", "1",
         "-oj", "-of", d / "whisper", "-np", "--prompt", PROMPTS.get(a.lang, PROMPTS["en"])],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    words = merge_words(json.loads((d / "whisper.json").read_text())["transcription"])
    if not words:
        sys.exit("aucune parole détectée dans cette vidéo")
    (d / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    (d / "transcript.txt").write_text(
        "\n".join(f"[{fmt_t(s)} | {s:7.1f}-{e:7.1f}] {t}" for s, e, t in sentences(words)) + "\n")
    (d / "audio.wav").unlink()
    print(f"{len(words)} mots -> {d / 'transcript.txt'}")


def cmd_cut(a):
    make_clip(a.id, parse_t(a.start), parse_t(a.end), a.name, a.title, a.layout, a.x)


def cmd_cut_all(a):
    moments = json.loads(Path(a.moments).read_text())
    for i, m in enumerate(moments, 1):
        make_clip(a.id, parse_t(m["start"]), parse_t(m["end"]), m.get("name") or f"{i:02d}",
                  m.get("title", ""), m.get("layout", a.layout), m.get("x", 0.5),
                  m.get("from"), m.get("fix"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch"); p.add_argument("url"); p.add_argument("--section")
    p.set_defaults(fn=cmd_fetch)
    p = sub.add_parser("transcribe"); p.add_argument("id"); p.add_argument("--lang", default="en")
    p.set_defaults(fn=cmd_transcribe)
    p = sub.add_parser("cut"); p.add_argument("id"); p.add_argument("start"); p.add_argument("end")
    p.add_argument("--name"); p.add_argument("--title", default="")
    p.add_argument("--layout", choices=list(LAYOUTS), default="blur")
    p.add_argument("--x", type=float, default=0.5, help="cadrage horizontal, 0 = gauche, 1 = droite")
    p.set_defaults(fn=cmd_cut)
    p = sub.add_parser("cut-all"); p.add_argument("id"); p.add_argument("moments")
    p.add_argument("--layout", choices=list(LAYOUTS), default="blur")
    p.set_defaults(fn=cmd_cut_all)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
