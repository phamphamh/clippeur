#!/usr/bin/env python3
"""vues.py [--tiktok nom_du_compte] : relève les vues du jour dans suivi/vues/<jour>.json.

TikTok : la page publique du compte, lue par yt-dlp. YouTube : l'API officielle (YOUTUBE_API_KEY dans .env), pour les clips
de la file qui ont un lien. Rien n'est deviné : ce qui ne se lit pas est noté null.
"""
import argparse
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent


def tiktok(compte):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-J", "--playlist-end", "60", f"https://www.tiktok.com/@{compte}"],
                       capture_output=True, text=True, timeout=120)
    entrees = json.loads(r.stdout or "{}").get("entries") or []
    return {f"https://www.tiktok.com/@{compte}/video/{e['id']}": e.get("view_count") for e in entrees}


def youtube(liens, cle):
    ids = {m.group(1): lien for lien in liens if (m := re.search(r"(?:shorts/|v=)([\w-]{11})", lien))}
    vues, liste = {}, list(ids)
    for i in range(0, len(liste), 50):
        url = ("https://www.googleapis.com/youtube/v3/videos?part=statistics&id=" + ",".join(liste[i:i + 50]) + "&key=" + cle)
        with urllib.request.urlopen(url, timeout=30) as r:
            lus = {v["id"]: int(v["statistics"].get("viewCount", 0)) for v in json.load(r).get("items", [])}
        vues.update({ids[k]: lus.get(k) for k in liste[i:i + 50]})
    return vues


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tiktok")
    o = p.parse_args()
    env = RACINE / ".env"
    for ligne in env.read_text().splitlines() if env.exists() else []:
        if "=" in ligne and not ligne.startswith("#"):
            k, v = ligne.split("=", 1)
            os.environ.setdefault(k.strip(), v.split("#")[0].strip())
    f = RACINE / "suivi" / "file.json"
    liens = [c["lien"] for c in (json.loads(f.read_text())["clips"] if f.exists() else []) if c.get("lien")]
    compte = o.tiktok or next((m.group(1) for li in liens if (m := re.search(r"tiktok\.com/@([\w.]+)", li))), None)
    vues = tiktok(compte) if compte else {}
    if os.environ.get("YOUTUBE_API_KEY"):
        vues.update(youtube(liens, os.environ["YOUTUBE_API_KEY"]))
    sortie = RACINE / "suivi" / "vues" / f"{datetime.now():%Y-%m-%d}.json"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps({"heure": f"{datetime.now():%H:%M}", "vues": vues}, ensure_ascii=False, indent=1))
    for lien, n in sorted(vues.items(), key=lambda x: -(x[1] or 0))[:10]:
        print(n, lien)
    print(f"{len(vues)} vidéos -> {sortie}")


if __name__ == "__main__":
    main()
