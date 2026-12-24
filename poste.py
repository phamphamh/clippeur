#!/usr/bin/env python3
"""poste.py : la file de publication, par Post for Me (https://www.postforme.dev).

  poste.py ajoute --reseau tiktok|youtube|instagram --compte spc_… --fichier F --titre T --legende L [--a 2026-12-26T11:00:00+01:00]
  poste.py etat                 ce qui attend, ce qui est en ligne
  poste.py tour [--essai]       poste ce qui est dû (--essai : montre sans envoyer)
  poste.py pause|reprend RESEAU
  poste.py lien ID URL          note à la main le lien d'un clip en ligne

La file est dans suivi/file.json. Un clip passe « en cours » AVANT l'envoi : une coupure ne le fait jamais partir deux fois.
"""
import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent
FILE = RACINE / "suivi" / "file.json"
API = "https://api.postforme.dev/v1"
ECART_MIN = timedelta(minutes=60)          # entre deux posts sur un même compte


def charge():
    return json.loads(FILE.read_text()) if FILE.exists() else {"pause": [], "clips": []}


def sauve(etat):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(etat, ensure_ascii=False, indent=1))
    tmp.replace(FILE)


def cle():
    env = RACINE / ".env"
    for ligne in env.read_text().splitlines() if env.exists() else []:
        if ligne.startswith("POSTFORME_API_KEY="):
            os.environ.setdefault("POSTFORME_API_KEY", ligne.split("=", 1)[1].split("#")[0].strip())
    return os.environ.get("POSTFORME_API_KEY") or sys.exit("POSTFORME_API_KEY manquante (fichier .env)")


def api(methode, chemin, corps=None):
    req = urllib.request.Request(API + chemin, method=methode, data=None if corps is None else json.dumps(corps).encode(),
                                 headers={"Authorization": f"Bearer {cle()}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def demande(clip, media_url):
    reglages = {
        "youtube": {"title": clip["titre"], "description": clip["legende"], "privacy_status": "public", "made_for_kids": False},
        "tiktok": {"privacy_status": "public", "allow_comment": True, "allow_duet": True, "allow_stitch": True},
        "instagram": {"placement": "reels", "share_to_feed": True},
    }[clip["reseau"]]
    return {"caption": clip["legende"], "social_accounts": [clip["compte"]], "media": [{"url": media_url}],
            "external_id": clip["id"], "platform_configurations": {clip["reseau"]: reglages}}


def dus(etat, maintenant):
    """Les clips à envoyer maintenant : l'heure est passée, le réseau n'est pas en pause, un seul par compte et par heure."""
    dernier = {}
    for c in etat["clips"]:
        if c.get("envoye_a"):
            t = datetime.fromisoformat(c["envoye_a"])
            dernier[c["compte"]] = max(t, dernier.get(c["compte"], t))
    choisis = []
    for c in sorted((c for c in etat["clips"] if c["statut"] == "attente"), key=lambda c: c["pas_avant"]):
        if c["reseau"] in etat["pause"] or datetime.fromisoformat(c["pas_avant"]) > maintenant:
            continue
        if c["compte"] in dernier and maintenant - dernier[c["compte"]] < ECART_MIN:
            continue
        dernier[c["compte"]] = maintenant
        choisis.append(c)
    return choisis


def envoie(clip):
    up = api("POST", "/media/create-upload-url", {})
    put = urllib.request.Request(up["upload_url"], data=Path(clip["fichier"]).read_bytes(), method="PUT",
                                 headers={"Content-Type": "video/mp4"})
    urllib.request.urlopen(put, timeout=600).read()
    post = api("POST", "/social-posts", demande(clip, up["media_url"]))
    clip["post"] = post["id"]
    for _ in range(60):                    # 10 minutes au plus
        time.sleep(10)
        res = api("GET", f"/social-post-results?post_id={post['id']}").get("data", [])
        if res and not res[0].get("success"):
            return "refusé", json.dumps(res[0].get("error"), ensure_ascii=False)[:300]
        if res:
            return "en ligne", (res[0].get("platform_data") or {}).get("url")
    return "en cours", "pas de réponse en 10 min : regarder le profil avant de reposter"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("ajoute")
    a.add_argument("--reseau", choices=["tiktok", "youtube", "instagram"], required=True)
    for champ in ("compte", "fichier", "titre", "legende"):
        a.add_argument("--" + champ, required=True)
    a.add_argument("--a", dest="pas_avant")
    s.add_parser("etat")
    s.add_parser("tour").add_argument("--essai", action="store_true")
    for nom in ("pause", "reprend"):
        s.add_parser(nom).add_argument("reseau")
    lien = s.add_parser("lien")
    lien.add_argument("id")
    lien.add_argument("url")
    o = p.parse_args()
    etat, maintenant = charge(), datetime.now(timezone.utc)

    if o.cmd == "ajoute":
        f = Path(o.fichier).resolve()
        if not f.exists():
            sys.exit(f"introuvable : {f}")
        if len(o.titre) > 100:
            sys.exit("titre de plus de 100 caractères")
        if "http" in o.legende or "www." in o.legende:
            sys.exit("pas de lien dans la légende")
        if any(c["fichier"] == str(f) and c["compte"] == o.compte for c in etat["clips"]):
            sys.exit("ce clip est déjà dans la file pour ce compte")
        quand = datetime.fromisoformat(o.pas_avant) if o.pas_avant else maintenant
        quand = quand if quand.tzinfo else quand.astimezone()
        c = {"id": f"{o.reseau}-{len(etat['clips']) + 1:03d}", "reseau": o.reseau, "compte": o.compte, "fichier": str(f), "titre": o.titre,
             "legende": o.legende, "pas_avant": quand.astimezone(timezone.utc).isoformat(), "statut": "attente"}
        etat["clips"].append(c)
        sauve(etat)
        print("dans la file :", c["id"])
    elif o.cmd == "etat":
        for c in etat["clips"]:
            print(c["id"], c["statut"], c["pas_avant"][:16], c["titre"], c.get("lien") or "")
        print("en pause :", ", ".join(etat["pause"]) or "rien")
    elif o.cmd == "tour":
        for c in dus(etat, maintenant):
            if o.essai:
                print("partirait :", c["id"], c["titre"])
                continue
            c.update(statut="en cours", envoye_a=maintenant.isoformat())
            sauve(etat)
            try:
                c["statut"], info = envoie(c)
            except Exception as e:                       # l'envoi a pu passer : on ne repart jamais à l'aveugle
                info = f"coupure pendant l'envoi ({e}) : regarder le profil"
            c["lien" if c["statut"] == "en ligne" else "info"] = info
            sauve(etat)
            print(c["id"], c["statut"], info or "")
    elif o.cmd in ("pause", "reprend"):
        etat["pause"] = sorted(set(etat["pause"]) - {o.reseau} | ({o.reseau} if o.cmd == "pause" else set()))
        sauve(etat)
    elif o.cmd == "lien":
        c = next((c for c in etat["clips"] if c["id"] == o.id), None) or sys.exit("clip inconnu")
        c.update(statut="en ligne", lien=o.url)
        sauve(etat)


if __name__ == "__main__":
    main()
