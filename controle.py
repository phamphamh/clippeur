#!/usr/bin/env python3
"""controle.py — le contrôle d'un clip fini, avant la file. Rien ne part sans être passé ici.

  controle.py <clip.mp4> [--mots "les premiers mots attendus"] [--lang fr] [--muet]

1. Mesures sur le fichier : format vertical, durée, présence et niveau du son, images noires, images figées,
   blanc au début. Avec --mots : le clip est réécouté (transcription) et doit commencer par ces mots.
2. Une planche d'une image par seconde, la seconde écrite dessus → <clip>.planche.jpg, pour le contrôleur
   (.claude/skills/clip-controleur/SKILL.md) qui la regarde avec la liste des pannes déjà vues.

Sortie : un JSON {"ok": bool, "pannes": [...], "mesures": {...}, "planche": "..."} ; code 1 si une panne.
--muet : clip sans voix voulu (jeu + musique) : le blanc au début et la réécoute ne sont pas contrôlés.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DUREE_MIN, DUREE_MAX = 6.0, 180.0
VOLUME_MIN = -38.0         # dB moyens : en dessous, on n'entend rien sur un téléphone
BLANC_DEBUT_MAX = 0.6      # s de silence tolérées avant le premier son
NOIR_MAX, FIGE_MAX = 0.6, 2.5   # s


def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def sonde(f):
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(f)]).stdout
    d = json.loads(out or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    return {"largeur": v and v.get("width"), "hauteur": v and v.get("height"), "son": a is not None,
            "duree": float(d.get("format", {}).get("duration") or 0)}


def analyse(f):
    """Un seul passage ffmpeg : niveau moyen, silences, noirs, images figées."""
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f),
               "-af", "volumedetect,silencedetect=noise=-35dB:d=0.3",
               "-vf", "blackdetect=d=0.3:pix_th=0.10,freezedetect=n=0.003:d=1.5", "-f", "null", "-"]).stderr
    vol = re.search(r"mean_volume:\s*(-?[\d.]+) dB", err)
    silences = [(float(a), float(b)) for a, b in
                re.findall(r"silence_start:\s*(-?[\d.]+)[\s\S]*?silence_end:\s*([\d.]+)", err)]
    noirs = [float(x) for x in re.findall(r"black_duration:\s*([\d.]+)", err)]
    figes = [float(x) for x in re.findall(r"freeze_duration:\s*([\d.]+)", err)]
    return {"volume": float(vol.group(1)) if vol else None,
            "blanc_debut": round(next((b for a, b in silences if a <= 0.05), 0.0), 2),
            "noir_max": max(noirs, default=0.0), "fige_max": max(figes, default=0.0)}


def juger(s, a, muet=False):
    """Les pannes mesurables (liste de phrases). Fonction pure : testée sans vidéo."""
    p = []
    if not s["largeur"] or not s["hauteur"]:
        return ["pas de piste vidéo lisible"]
    if s["hauteur"] <= s["largeur"]:
        p.append(f"pas vertical ({s['largeur']}x{s['hauteur']})")
    if not DUREE_MIN <= s["duree"] <= DUREE_MAX:
        p.append(f"durée anormale ({s['duree']:.1f} s)")
    if not s["son"]:
        p.append("aucune piste son")
    elif a["volume"] is None or a["volume"] < VOLUME_MIN:
        p.append(f"son trop faible ou muet ({a['volume']} dB)")
    if not muet and a["blanc_debut"] > BLANC_DEBUT_MAX:
        p.append(f"{a['blanc_debut']} s de blanc avant le premier son (doit démarrer pile sur la parole)")
    if a["noir_max"] > NOIR_MAX:
        p.append(f"écran noir pendant {a['noir_max']:.1f} s")
    if a["fige_max"] > FIGE_MAX:
        p.append(f"image figée pendant {a['fige_max']:.1f} s")
    return p


def normal(t):
    return re.sub(r"[^a-z0-9àâäçéèêëîïôöùûüÿœ ]", "", t.lower().replace("*", "")).split()


def commence_par(entendu, attendu, n=4):
    """Les n premiers mots attendus se retrouvent-ils, dans l'ordre, dans les 8 premiers mots entendus ?
    (tolère un mot mal transcrit : il en faut n-1 sur n)"""
    a, e = normal(attendu)[:n], normal(entendu)[:8]
    if not a:
        return True
    i, trouves = 0, 0
    for mot in a:
        if mot in e[i:]:
            i = e.index(mot, i) + 1
            trouves += 1
    return trouves >= max(1, len(a) - 1)


def reecouter(f, duree, lang=None):
    """Les premiers mots réellement dits (même transcription que clip.py). None si elle n'est pas possible."""
    try:
        import clip
        mots = clip.transcribe_window(str(f), 0.0, min(12.0, duree), lang)
        return " ".join(w["t"] for w in mots).strip()
    except (Exception, SystemExit) as e:      # outil absent, son vide… : on le dit, on ne bloque pas dessus
        print(f"réécoute impossible : {e}", file=sys.stderr)
        return None


def dessine_planche(video, pas=3.0, de=0.0, a=None):
    """Vignettes d'une vidéo avec l'instant écrit dessus → <video>.planche.jpg (pour choisir les plans)."""
    import tempfile
    from PIL import Image, ImageDraw, ImageFont
    import clip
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
        font = ImageFont.truetype(clip.FONT, 22)
        for k, p in enumerate(imgs):
            im = Image.open(p)
            d = ImageDraw.Draw(im)
            d.text((6, 4), f"{de + k * pas:.0f}", font=font, fill="yellow", stroke_width=3, stroke_fill="black")
            sheet.paste(im, ((k % cols) * tw, (k // cols) * th))
    out = video.with_name(video.stem + ".planche.jpg")
    sheet.save(out, quality=80)
    print(out)
    return out


def planche(f, duree):
    """Une image par seconde (une toutes les 2 s au-delà de 90 s), la seconde écrite dessus. Dessin par PIL : le
    ffmpeg de Homebrew n'a pas toujours le filtre drawtext."""
    import contextlib
    import io
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return str(dessine_planche(f, pas=1.0 if duree <= 90 else 2.0))
    except (Exception, SystemExit) as e:
        print(f"planche impossible : {e}", file=sys.stderr)
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip"); ap.add_argument("--mots"); ap.add_argument("--muet", action="store_true")
    ap.add_argument("--lang", help="langue du clip (en, fr…) pour la réécoute")
    a = ap.parse_args(argv)
    f = Path(a.clip)
    if not f.exists():
        sys.exit(f"introuvable : {f}")
    s, m = sonde(f), analyse(f)
    pannes = juger(s, m, a.muet)
    entendu = None
    if a.mots and not a.muet:
        entendu = reecouter(f, s["duree"], a.lang)
        if entendu is not None and not commence_par(entendu, a.mots):
            pannes.append(f"ne commence pas par « {a.mots} » (entendu : « {entendu[:60]} »)")
    res = {"ok": not pannes, "pannes": pannes, "mesures": {**s, **m, "entendu": entendu},
           "planche": planche(f, s["duree"])}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
