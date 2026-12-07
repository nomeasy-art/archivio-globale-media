#!/usr/bin/env python3
"""Pubblica su Instagram (@archivio.globale) il prossimo carosello della coda. Gira su GitHub Actions.

- slide e didascalie: <cartella>/slide-*.png e <cartella>/didascalia.txt in questo repository
- pubblicazione/coda.txt: ordine dei caroselli; pubblicazione/pubblicati.txt: già usciti (data, id post)
- token: secret IG_TOKEN del repository
Massimo un carosello al giorno (ora italiana): le esecuzioni di riserva saltano se oggi è già uscito.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CODA = ROOT / "pubblicazione" / "coda.txt"
FATTI = ROOT / "pubblicazione" / "pubblicati.txt"
API = "https://graph.facebook.com/v23.0"
IG_ID = "17841443037517623"  # @archivio.globale
RAW = "https://raw.githubusercontent.com/nomeasy-art/archivio-globale-media/main"
ROMA = ZoneInfo("Europe/Rome")


def ora():
    return datetime.now(ROMA)


def call(method, path, **params):
    url = f"{API}/{path}"
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url + "?" + data.decode()) if method == "GET" else urllib.request.Request(url, data=data, method="POST")
    for tentativo in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path} -> {e.code}: {e.read().decode()[:500]}")
        except OSError:
            if tentativo == 4:
                raise
            time.sleep(15)


def aspetta(cid, tok):
    for _ in range(60):
        s = call("GET", cid, fields="status_code", access_token=tok).get("status_code")
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram ha rifiutato il contenuto {cid}: {s}")
        time.sleep(5)
    raise RuntimeError(f"il contenuto {cid} non è pronto dopo 5 minuti")


def main(prova=False):
    righe = [l for l in FATTI.read_text().splitlines() if l.strip()] if FATTI.exists() else []
    fatti = {l.split()[0] for l in righe}
    d = next((x for x in CODA.read_text().split() if x not in fatti), None)
    if not d:
        print("coda finita: nessun carosello da pubblicare")
        return
    cartella = ROOT / d
    pngs = sorted(cartella.glob("slide-*.png"))[:10]
    didascalia = (cartella / "didascalia.txt").read_text().strip()[:2200]
    if len(pngs) < 2:
        raise RuntimeError(f"{d}: servono almeno 2 slide")
    if prova:
        print(f"Prossimo: {d} ({len(pngs)} slide)\n\n{didascalia}")
        return
    oggi = f"{ora():%Y-%m-%d}"
    if any(l.split()[1:2] == [oggi] for l in righe):
        print("oggi è già uscito un carosello: niente da fare")
        return
    tok = os.environ.get("IG_TOKEN", "").strip()
    if not tok:
        raise RuntimeError("manca il secret IG_TOKEN")
    print(f"pubblico {d} ({len(pngs)} slide)")
    figli = [call("POST", f"{IG_ID}/media", image_url=f"{RAW}/{d}/{p.name}", is_carousel_item="true",
                  access_token=tok)["id"] for p in pngs]
    for c in figli:
        aspetta(c, tok)
    car = call("POST", f"{IG_ID}/media", media_type="CAROUSEL", children=",".join(figli),
               caption=didascalia, access_token=tok)
    aspetta(car["id"], tok)
    post = call("POST", f"{IG_ID}/media_publish", creation_id=car["id"], access_token=tok)
    with FATTI.open("a") as f:
        f.write(f"{d} {ora():%Y-%m-%d %H:%M} {post.get('id')}\n")
    print(f"pubblicato {d}: post {post.get('id')}")


if __name__ == "__main__":
    main(prova="--prova" in sys.argv)
