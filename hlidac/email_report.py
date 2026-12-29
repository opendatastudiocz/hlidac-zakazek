"""Sestaví HTML e-mailu z dat hlídače.

    python -m hlidac.email_report [vyber.json] > email.html

vyber.json je seznam zakázek k odeslání ve tvaru z data/nalezene.json,
každá navíc s polem "proc" (co se poptává a proč se to hodí). Bez něj
vznikne středeční e-mail bez nových zakázek. První řádek výstupu je předmět.
Potřebuje jen standardní knihovnu.
"""
import json
import sys
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parent.parent / "data"
REPO = "https://github.com/OpenDataStudiocz/hlidac-zakazek"
NADPIS = "Report hlídače zakázek OpenDataStudio s.r.o."
DNY = ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"]
REGISTRY = {"E-ZAK": "kraje, města, instituce", "NEN": "stát, kraje, města",
            "Věstník VZ": "oznámení z celé republiky", "TED": "nadlimitní zakázky v Česku",
            "Zakázky GOV": "NEN, Tender arena, Tendermarket", "JOSEPHINE": "nástroj firmy PROEBIZ"}
TEMATA = ["Demografické prognózy a analýzy", "Datové portály a ArcGIS Hub",
          "Mapové aplikace a vizualizace dat", "Zpracování statistických dat"]

SEDA, MODRA, LINKA = "#5f6b7a", "#1f5f8b", "#dde3ea"


def cislo(n):
    return f"{n:,}".replace(",", "\u00a0")


def tvar(n, jedna, dve, pet):
    return jedna if n == 1 else dve if 2 <= n <= 4 else pet


def datum(d):
    return f"{d.day}. {d.month}. {d.year}"


def lhuta(text, dnes):
    if not text:
        return "neuvedena"
    d = date.fromisoformat(text[:10])
    zbyva = (d - dnes).days
    kdy = "dnes" if zbyva == 0 else f"za {zbyva} {tvar(zbyva, 'den', 'dny', 'dní')}"
    cas = f" v {text[11:16].lstrip('0')}" if len(text) > 10 else ""
    return f"{datum(d)}{cas} ({kdy})"


def nadpis2(text):
    return f'<h2 style="font-size:17px;margin:28px 0 8px;color:{MODRA}">{text}</h2>'


def tabulka(radky):
    return ('<table style="border-collapse:collapse;width:100%;font-size:14px">' + "".join(
        f'<tr><td style="padding:7px 8px 7px 0;border-bottom:1px solid {LINKA}">{a}</td>'
        f'<td style="padding:7px 0;border-bottom:1px solid {LINKA};text-align:right"><b>{b}</b></td></tr>'
        for a, b in radky) + "</table>")


def karta(z, dnes):
    url = escape(z["url"], quote=True)
    return (f'<div style="border:1px solid {LINKA};border-left:4px solid {MODRA};padding:14px 16px;margin:12px 0">'
            f'<a href="{url}" style="font-size:16px;font-weight:bold;color:{MODRA}">{escape(z["nazev"])}</a>'
            f'<p style="margin:8px 0">{escape(z.get("proc", ""))}</p>'
            f'<p style="margin:0;font-size:14px"><b>Zadavatel:</b> {escape(z["zadavatel"] or "neuveden")}<br>'
            f'<b>Lhůta pro nabídky:</b> {lhuta(z["lhuta"], dnes)}<br>'
            f'<b>Téma:</b> {escape(", ".join(z["temata"]))}<br><b>Registr:</b> {escape(z["zdroj"])}<br>'
            f'<span style="color:{SEDA}">{url}</span></p></div>')


def nazev_zdroje(chyba):
    """„E-ZAK Město X (host): chyba…“ -> „Město X“"""
    return chyba.split(": ")[0].split(" (")[0].removeprefix("E-ZAK ")


def sestav(vyber, beh, historie, ted):
    """Vrátí (předmět, html)."""
    dnes = ted.date()
    beh_cas = datetime.fromisoformat(beh["cas"])
    tyden = [h for h in historie if h["datum"] > (dnes - timedelta(days=7)).isoformat()]
    nove_tyden = sum(h["nove"] for h in tyden)
    n = len(vyber)

    if ted - beh_cas > timedelta(hours=48):
        predmet = "Hlídač zakázek: neběží"
        uvod = (f"<b>Hlídač neběží.</b> Naposledy zkontroloval registry {datum(beh_cas)}, novější zakázky "
                f'proto v tomto reportu chybí. <a href="{REPO}/actions">Podívat se na běhy</a>')
    elif n:
        predmet = f"Hlídač zakázek: {n} {tvar(n, 'nová', 'nové', 'nových')} ({datum(dnes)})"
        uvod = (f"<b>{n} {tvar(n, 'nová vhodná zakázka', 'nové vhodné zakázky', 'nových vhodných zakázek')}.</b> "
                f"{tvar(n, 'Odpovídá', 'Odpovídají', 'Odpovídá')} tomu, co OpenDataStudio dělá, "
                "a lhůta pro nabídky ještě běží.")
    else:
        predmet = f"Hlídač zakázek: nic nového ({datum(dnes)})"
        uvod = (f"<b>Žádná nová vhodná zakázka.</b> Za posledních 7 dní hlídač posoudil {cislo(nove_tyden)} "
                f"{tvar(nove_tyden, 'nově nalezenou zakázku', 'nově nalezené zakázky', 'nově nalezených zakázek')} "
                "a další vhodnou mezi nimi nenašel.")

    casti = [f'<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#1d2733;max-width:640px">'
             f'<h1 style="font-size:22px;line-height:1.3;margin:0;color:{MODRA}">{NADPIS}</h1>'
             f'<p style="margin:4px 0 0;color:{SEDA}">{DNY[dnes.weekday()]} {datum(dnes)}</p>'
             f'<p style="background:#eef4f9;padding:14px 16px;margin:18px 0">{uvod}</p>']
    casti += [karta(z, dnes) for z in sorted(vyber, key=lambda z: z["lhuta"] or "9")]

    casti.append(nadpis2("Co hlídač zkontroloval"))
    casti.append(tabulka([
        ("Poslední kontrola", f"{datum(beh_cas)} v {beh_cas.hour}:{beh_cas:%M}"),
        ("Zakázek při poslední kontrole", cislo(beh["prosly"])),
        ("Z toho nově nalezených", cislo(beh["nove"])),
        ("Nově posouzených za 7 dní", cislo(nove_tyden)),
        ("Z toho prošlo filtrem", cislo(sum(h["relevantni"] for h in tyden))),
    ]))
    if beh.get("podle_registru"):
        casti.append(nadpis2("Zakázky podle registrů"))
        casti.append(tabulka([(f'{r} <span style="color:{SEDA}">({popis})</span>',
                               cislo(beh["podle_registru"].get(r, 0))) for r, popis in REGISTRY.items()]))
    casti.append(nadpis2("Co hledáme"))
    casti.append('<ul style="margin:0;padding-left:20px">' + "".join(f"<li>{t}</li>" for t in TEMATA) + "</ul>")
    if beh["chyby"]:
        casti.append(nadpis2("Co se nenačetlo"))
        casti.append('<ul style="margin:0;padding-left:20px">'
                     + "".join(f"<li>{escape(nazev_zdroje(ch))}</li>" for ch in beh["chyby"])
                     + '</ul><p style="margin:8px 0 0">Hlídač tyto zdroje příště zkusí znovu.</p>')
    casti.append(f'<p style="margin:28px 0 0;padding-top:12px;border-top:1px solid {LINKA};font-size:13px;color:{SEDA}">'
                 f'<a href="{REPO}#readme">Aktivní zakázky a seznam registrů</a><br>'
                 "Report chodí každou středu a navíc hned ráno, když se objeví nová vhodná zakázka.</p></div>")
    return predmet, "\n".join(casti)


def main():
    def nacti(cesta):
        return json.loads(Path(cesta).read_text(encoding="utf-8"))

    vyber = nacti(sys.argv[1]) if len(sys.argv) > 1 else []
    predmet, html = sestav(vyber, nacti(DATA / "posledni_beh.json"), nacti(DATA / "historie.json"),
                           datetime.now(ZoneInfo("Europe/Prague")))
    print(predmet, html, sep="\n")


if __name__ == "__main__":
    main()
