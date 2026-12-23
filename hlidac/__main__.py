"""Denní běh: python -m hlidac [--dni N] [--znovu]

Projde registry, nové relevantní zakázky zapíše do data/nalezene.json
a obnoví seznamy v README.md.
"""
import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import zdroje
from .relevance import normalizuj, posud, tesne_vedle

KOREN = Path(__file__).resolve().parent.parent
PRECTENE = KOREN / "data" / "prectene.json"
NALEZENE = KOREN / "data" / "nalezene.json"
HISTORIE = KOREN / "data" / "historie.json"
BEH = KOREN / "data" / "posledni_beh.json"
README = KOREN / "README.md"
BEZ_LHUTY_DNI = 30  # jak dlouho ukazovat zakázku, která lhůtu neuvádí
PAMET_DNI = 400  # jak dlouho si pamatovat už přečtené zakázky


def _nacti(cesta, vychozi):
    return json.loads(cesta.read_text(encoding="utf-8")) if cesta.exists() else vychozi


def _uloz(cesta, data):
    cesta.parent.mkdir(exist_ok=True)
    cesta.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _klic(nazev):
    return re.sub(r"\W+", " ", normalizuj(nazev)).strip()


def vyber(zakazky, drive_nalezene, dnes):
    """Relevantní zakázky s otevřenou lhůtou, každá jen jednou napříč registry."""
    znama = {_klic(z["nazev"]) for z in drive_nalezene}
    vysledek = []
    for z in zakazky:
        temata = posud(z.nazev, z.popis)
        if not temata or (z.lhuta and z.lhuta[:10] < dnes.isoformat()) or _klic(z.nazev) in znama:
            continue
        znama.add(_klic(z.nazev))
        vysledek.append({**asdict(z), "popis": z.popis[:1500], "temata": temata,
                         "nalezeno": dnes.isoformat()})
    return vysledek


def _bunka(text):
    return text.replace("|", "\\|").replace("[", "\\[").replace("]", "\\]")


def je_aktivni(z, dnes):
    if z["lhuta"]:
        return z["lhuta"][:10] >= dnes.isoformat()
    return z["nalezeno"] >= (dnes - timedelta(days=BEZ_LHUTY_DNI)).isoformat()


def tabulka_zakazek(nalezene, dnes):
    otevrene = [z for z in nalezene if je_aktivni(z, dnes)]
    if not otevrene:
        return "Teď není otevřená žádná vhodná zakázka."
    radky = ["| Zakázka | Zadavatel | Lhůta | Téma | Zdroj |", "|---|---|---|---|---|"]
    for z in sorted(otevrene, key=lambda z: z["lhuta"] or "9"):
        lhuta = z["lhuta"].replace("T", " ") or "neuvedena"
        radky.append(f"| [{_bunka(z['nazev'])}]({z['url']}) | {_bunka(z['zadavatel'])} | {lhuta} "
                     f"| {', '.join(z['temata'])} | {z['zdroj']} |")
    return "\n".join(radky)


def tabulka_ezak():
    radky = ["| Zadavatel | E-ZAK |", "|---|---|"]
    radky += [f"| {_bunka(n)} | [{h}](https://{h}/) |" for h, n in zdroje.instalace_ezak()]
    return "\n".join(radky)


def obnov_readme(text, useky):
    for jmeno, obsah in useky.items():
        text = re.sub(rf"(<!-- {jmeno} -->\n).*?(<!-- /{jmeno} -->)",
                      lambda m: m[1] + obsah + "\n" + m[2], text, flags=re.S)
    return text


def zapis_do_historie(historie, dnes, nove, relevantni):
    """Jeden řádek na den, víc běhů za den se sčítá. Drží posledních 60 dní."""
    po_dnech = {h["datum"]: dict(h) for h in historie}
    den = po_dnech.setdefault(dnes.isoformat(), {"datum": dnes.isoformat(), "nove": 0, "relevantni": 0})
    den["nove"] += nove
    den["relevantni"] += relevantni
    return [po_dnech[d] for d in sorted(po_dnech)][-60:]


def main():
    ap = argparse.ArgumentParser(prog="hlidac")
    ap.add_argument("--dni", type=int, default=5, help="kolik dní zpět číst NEN, Věstník a TED")
    ap.add_argument("--znovu", action="store_true",
                    help="posoudit i už přečtené zakázky, hodí se po změně filtru")
    volby = ap.parse_args()
    dni = volby.dni
    ted = datetime.now(ZoneInfo("Europe/Prague"))
    dnes: date = ted.date()

    prectene, nalezene = _nacti(PRECTENE, {}), _nacti(NALEZENE, [])
    vsechny, chyby = zdroje.nacti_vse(dnes - timedelta(days=dni))
    nove = [z for z in vsechny if volby.znovu or z.id not in prectene]
    poprve = sum(z.id not in prectene for z in nove)  # s --znovu jsou v nove i dříve přečtené
    nedoctene = {z.id for z in zdroje.dopln_popisy(nove)}
    pridane = vyber(nove, nalezene, dnes)
    nalezene += pridane

    # Zakázky bez načteného detailu se zítra zkusí znovu.
    prectene.update({z.id: dnes.isoformat() for z in nove if z.id not in nedoctene})
    for z in vsechny:
        if z.id in prectene:
            prectene[z.id] = dnes.isoformat()
    hranice = (dnes - timedelta(days=PAMET_DNI)).isoformat()
    _uloz(PRECTENE, {k: v for k, v in sorted(prectene.items()) if v >= hranice})
    _uloz(NALEZENE, nalezene)
    _uloz(BEH, {"cas": ted.isoformat(timespec="minutes"), "prosly": len(vsechny), "nove": poprve,
                "podle_registru": Counter(z.zdroj for z in vsechny),
                "relevantni_nove": len(pridane), "nedoctene_detaily": len(nedoctene), "chyby": chyby})
    _uloz(HISTORIE, zapis_do_historie(_nacti(HISTORIE, []), dnes, poprve, len(pridane)))
    README.write_text(obnov_readme(README.read_text(encoding="utf-8"), {
        "zakazky": tabulka_zakazek(nalezene, dnes), "ezak": tabulka_ezak()}), encoding="utf-8")

    print(f"Prošlo {len(vsechny)} zakázek, nových {poprve}, relevantních {len(pridane)}.")
    for z in pridane:
        print(f"  + [{z['zdroj']}] {z['nazev']} | {z['zadavatel']} | {', '.join(z['temata'])}")
    # Pro kontrolu přísnosti filtru: co se tématu jen dotklo a neprošlo.
    print("Těsně vedle:")
    for z in nove:
        if tesne_vedle(z.nazev, z.popis):
            print(f"  - [{z.zdroj}] {z.nazev} | {z.zadavatel} | {z.url}")
    for ch in chyby:
        print("  ! " + ch, file=sys.stderr)
    # Když selže víc než třetina zdrojů, běh má skončit chybou, ne tichem.
    return 1 if len(chyby) > (len(zdroje.instalace_ezak()) + 3) / 3 else 0


if __name__ == "__main__":
    sys.exit(main())
