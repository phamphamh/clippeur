#!/usr/bin/env python3
"""editref.py — décortiquer un edit qui marche : où tombent les coupes, sur quoi dans la musique, à quel rythme.

  editref.py <url TikTok/Instagram/YouTube | video.mp4> [--seuil 0.2]

Sortie (dans work/edits-ref/<id>/) : video.mp4, planche.jpg (4 images/s), et à l'écran :
  - tempo, temps forts (beats) ;
  - chaque coupe : écart au coup de musique le plus proche (onset) et au temps le plus proche ;
  - durée de chaque plan en temps musicaux (1 = un temps, 0,5 = un demi-temps) ;
  - résumé : % de coupes à moins de 100 ms d'un coup, avance moyenne, plans par seconde.
Dépendances : yt-dlp, ffmpeg, librosa.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REFS = ROOT / "work" / "edits-ref"


def fetch(url):
    m = re.search(r"/video/(\d+)|/reel/([\w-]+)|shorts/([\w-]+)|v=([\w-]+)", url)
    vid = next((g for g in (m.groups() if m else []) if g), None) or re.sub(r"\W+", "_", url)[-20:]
    d = REFS / vid
    d.mkdir(parents=True, exist_ok=True)
    if not (d / "video.mp4").exists():
        for extra in ([], ["--impersonate", "chrome"]):
            subprocess.run(["yt-dlp", "-q", *extra, "-o", "video.%(ext)s", "--write-info-json", url], cwd=d)
            if (d / "video.mp4").exists():
                break
    if not (d / "video.mp4").exists():
        sys.exit(f"téléchargement raté : {url}")
    return d / "video.mp4"


def scene_cuts(video, seuil):
    out = subprocess.run(["ffmpeg", "-v", "info", "-i", str(video), "-vf",
                          f"select='gt(scene,{seuil})',showinfo", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", out)]
    # deux détections à moins de 0,1 s = la même coupe (fondu d'une image)
    res = []
    for c in cuts:
        if not res or c - res[-1] > 0.1:
            res.append(c)
    return res


def audio_marks(video):
    import librosa
    import numpy as np
    wav = Path(video).with_name("audio.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "22050", str(wav)],
                   check=True)
    import beat                                     # même détection des coups que le montage
    cache = wav.with_suffix(".wav.beat.json")
    if cache.exists():
        cache.unlink()
    m = beat.analyse_musique(wav)
    return m["tempo"], m["beats"], [o for o, _ in m["onsets"]]


def analyse(cuts, tempo, beats, onsets):
    """Pur calcul (testé) : écarts coupe/onset et coupe/temps, durées en temps musicaux."""
    spb = 60.0 / tempo if tempo else 0.5
    rows = []
    for i, c in enumerate(cuts):
        on = min(onsets, key=lambda o: abs(o - c)) if onsets else c
        bt = min(beats, key=lambda b: abs(b - c)) if beats else c
        nxt = cuts[i + 1] if i + 1 < len(cuts) else None
        rows.append({"cut": c, "onset_ms": round((c - on) * 1000), "beat_ms": round((c - bt) * 1000),
                     "plan_temps": round((nxt - c) / spb, 2) if nxt else None})
    near = [r for r in rows if abs(r["onset_ms"]) <= 100]
    return {
        "tempo": round(tempo, 1),
        "coupes": len(cuts),
        "sur_un_coup_pct": round(100 * len(near) / len(rows)) if rows else 0,
        "avance_moy_ms": round(sum(r["onset_ms"] for r in near) / len(near)) if near else None,
        "rows": rows,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--seuil", type=float, default=0.2)
    a = ap.parse_args()
    video = Path(a.src) if Path(a.src).exists() else fetch(a.src)
    d = video.parent
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", "fps=4,scale=200:-1,tile=10x12",
                    "-frames:v", "1", str(d / "planche.jpg")])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(video)], capture_output=True, text=True).stdout)
    cuts = scene_cuts(video, a.seuil)
    tempo, beats, onsets = audio_marks(video)
    r = analyse(cuts, tempo, beats, onsets)
    info = d / "video.info.json"
    if info.exists():
        j = json.loads(info.read_text())
        print(f"{j.get('description', '')[:80]} | {j.get('view_count')} vues | son : {j.get('track')}")
    print(f"durée {dur:.1f} s | tempo {r['tempo']} | {r['coupes']} coupes ({r['coupes'] / dur:.1f}/s) | "
          f"{r['sur_un_coup_pct']} % sur un coup de musique (±100 ms) | avance moyenne {r['avance_moy_ms']} ms")
    for row in r["rows"]:
        print(f"  {row['cut']:6.2f}  coup {row['onset_ms']:+5d} ms  temps {row['beat_ms']:+5d} ms  "
              f"plan {row['plan_temps'] if row['plan_temps'] is not None else '-'} temps")
    (d / "analyse.json").write_text(json.dumps({"duree": dur, **r, "beats": beats, "onsets": onsets}, indent=1))
    print(f"planche : {d / 'planche.jpg'}")


if __name__ == "__main__":
    main()
