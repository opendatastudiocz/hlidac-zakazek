"""Čtení otevřených zakázek z E-ZAK, NEN, Věstníku, TED, Zakázek GOV a JOSEPHINE."""
import html
import json
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Semaphore
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

HLAVICKY = {"User-Agent": "Mozilla/5.0 (compatible; hlidac-zakazek/1.0)"}
SEZNAM_EZAK = Path(__file__).resolve().parent.parent / "ezak_instalace.txt"
SOUBEZNE = 12  # různých webů najednou
SOUBEZNE_NA_WEB = 3  # dotazů najednou na jeden web, ať ho nepřetížíme


@dataclass
class Zakazka:
    id: str
    zdroj: str
    nazev: str
    zadavatel: str
    url: str
    lhuta: str = ""  # ISO datum, případně s časem
    popis: str = ""


_zamky = defaultdict(lambda: Semaphore(SOUBEZNE_NA_WEB))


def _get(url, metoda="GET", **kw):
    for pokus in range(1, 4):
        try:
            with _zamky[urlsplit(url).netloc]:
                r = requests.request(metoda, url, headers=HLAVICKY, timeout=30, **kw)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if pokus == 3:
                raise
            time.sleep(3 * pokus)


def _cz_datum(text):
    m = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})(?:\s+(\d{1,2}:\d{2}))?", text or "")
    if not m:
        return ""
    d, mes, r, cas = m.groups()
    return f"{r}-{int(mes):02}-{int(d):02}" + (f"T{cas.zfill(5)}" if cas else "")


# --- E-ZAK -----------------------------------------------------------------

def instalace_ezak():
    vysledek = []
    for radek in SEZNAM_EZAK.read_text(encoding="utf-8").splitlines():
        if radek.strip() and not radek.startswith("#"):
            host, _, nazev = radek.partition("|")
            vysledek.append((host.strip(), nazev.strip()))
    return vysledek


def parsuj_ezak_seznam(text, host, nazev_instalace):
    zakazky = []
    for tbody in BeautifulSoup(text, "html.parser").find_all("tbody"):
        odkaz = tbody.find("a", href=re.compile(r"contract_display_\d+"))
        if not odkaz:
            continue
        cislo = re.search(r"contract_display_(\d+)", odkaz["href"])[1]
        profil = tbody.find("a", href=re.compile(r"profile_display_\d+"))
        zakazky.append(Zakazka(
            id=f"ezak:{host}:{cislo}",
            zdroj="E-ZAK",
            nazev=" ".join(odkaz.get_text().split()),
            zadavatel=" ".join(profil.get_text().split()) if profil else nazev_instalace,
            url=f"https://{host}/contract_display_{cislo}.html",
            lhuta=_cz_datum(tbody.find_all("td")[-1].get_text()),
        ))
    return zakazky


def ezak_instalace_zakazky(host, nazev):
    zakazky = {}
    for strana in range(1, 21):
        text = _get(f"https://{host}/contract_index.html",
                    params={"type": "all", "state": "OFFERS", "page": strana}).text
        if strana == 1 and "contract_index" not in text:
            raise ValueError("stránka nevypadá jako E-ZAK")
        nove = [z for z in parsuj_ezak_seznam(text, host, nazev) if z.id not in zakazky]
        zakazky.update((z.id, z) for z in nove)
        if not nove or f"page={strana + 1}" not in text:
            break
    return list(zakazky.values())


def parsuj_ezak_popis(text):
    text = BeautifulSoup(text, "html.parser").get_text(" ")
    m = re.search(r"Stručný popis předmětu:\s*(.*?)\s*(?:Postup zadání|Druh zadávacího řízení),", text, re.S)
    return " ".join(m[1].split()) if m else ""


# --- NEN -------------------------------------------------------------------

NEN = "https://nen.nipez.cz/verejne-zakazky"


def _nen_stav(text):
    m = re.search(r'name="initialReduxState" content="([^"]+)"', text)
    if not m:
        raise ValueError("NEN změnil podobu stránky")
    return json.loads(unquote(html.unescape(m[1])))


def nen(od):
    zakazky = {}
    for strana in range(1, 41):
        text = _get(f"{NEN}/p:vz:stavZP=neukoncena&datumPrvniUver={od},&page={strana}").text
        seznam = _nen_stav(text)["collectionStore"]["collections"]["verejne-zakazky-seznam"]
        for p in seznam["collection"]:
            z = Zakazka(f"nen:{p['kod']}", "NEN", p["nazev"].strip(), p["zadavatelNazev"],
                        f"{NEN}/detail-zakazky/{p['kod'].replace('/', '-')}", (p["podaniLhuta"] or "")[:16])
            zakazky[z.id] = z
        if strana * seznam["onPage"] >= seznam["count"]:
            break
    return list(zakazky.values())


def parsuj_nen_popis(text):
    text = BeautifulSoup(text, "html.parser").get_text("\n")
    m = re.search(r"\nPopis předmětu\s*\n(.*?)\n\s*(?:Kód|Název) z číselníku", text, re.S)
    return " ".join(m[1].split()) if m else ""


# --- Věstník veřejných zakázek ----------------------------------------------

VVZ_API = "https://api.vvz.nipez.cz/api/submissions/search"
# Formuláře vyhlašující řízení; ostatní jsou výsledky a změny smluv.
VVZ_VYHLASENI = {"16", "17", "18", "19", "20", "21", "22", "23", "24"}


def vvz(od):
    zakazky = {}
    for strana in range(1, 51):
        data = _get(VVZ_API, params={
            "page": strana, "limit": 200, "formGroup": "vz", "form": "vz",
            "workflowPlace": "UVEREJNENO_VVZ",
            "data.datumUverejneniVvz[gte]": str(od),
            "order[data.datumUverejneniVvz]": "DESC",
        }).json()
        for polozka in data:
            d = polozka["data"]
            cislo = d.get("evCisloZakazkyVvz")
            if d.get("druhFormulare") not in VVZ_VYHLASENI or not cislo or d.get("zakazkaZrusena"):
                continue
            zadavatele = ", ".join(z.get("nazev", "") for z in d.get("zadavatele", []))
            zakazky.setdefault(cislo, Zakazka(
                f"vvz:{cislo}", "Věstník VZ", d.get("nazevZakazky", ""), zadavatele,
                f"https://vvz.nipez.cz/formulare-zakazky/{cislo}",
                (d.get("lhutaNabidkyZadosti") or "")[:16]))
        if len(data) < 200:
            break
    return list(zakazky.values())


# --- TED -------------------------------------------------------------------

def _cesky(hodnota):
    if isinstance(hodnota, dict):
        hodnota = hodnota.get("ces") or next(iter(hodnota.values()), "")
    return " ".join(hodnota) if isinstance(hodnota, list) else hodnota or ""


def ted(od):
    zakazky, strana = [], 1
    while True:
        r = requests.post("https://api.ted.europa.eu/v3/notices/search", timeout=60, json={
            "query": f"buyer-country=CZE AND publication-date>={od:%Y%m%d} "
                     "AND notice-type IN (cn-standard cn-social cn-desg)",
            "fields": ["publication-number", "notice-title", "description-lot", "buyer-name",
                       "deadline-receipt-tender-date-lot"],
            "limit": 250, "page": strana,
        })
        r.raise_for_status()
        data = r.json()
        for n in data["notices"]:
            cislo = n["publication-number"]
            # Název v TED má tvar „Česko – druh – název“.
            nazev = re.split(r" [–-] ", _cesky(n.get("notice-title")), maxsplit=2)[-1]
            lhuty = n.get("deadline-receipt-tender-date-lot") or [""]
            zakazky.append(Zakazka(f"ted:{cislo}", "TED", nazev, _cesky(n.get("buyer-name")),
                                   f"https://ted.europa.eu/cs/notice/-/detail/{cislo}",
                                   lhuty[0][:10], _cesky(n.get("description-lot"))))
        if strana * 250 >= data["totalNoticeCount"]:
            return zakazky
        strana += 1


# --- Zakázky GOV -------------------------------------------------------------

GOV_API = "https://api.isd.nipez.cz/isd/seznam/zakazek/hlavni-seznam"
GOV_DETAIL = "https://zakazky.gov.cz/verejne-zakazky/detail-zakazky"
GOV_NA_STRANU = 50  # víc rozhraní nedovolí
GOV_MAX_STRAN = 200


def parsuj_gov(polozky):
    zakazky = []
    for p in polozky:
        lhuta = p.get("lhuta_pro_podani") or ""
        if lhuta:  # portál uvádí čas v UTC
            lhuta = (datetime.fromisoformat(lhuta).astimezone(ZoneInfo("Europe/Prague"))
                     .strftime("%Y-%m-%dT%H:%M"))
        cislo = p["identifikator_NIPEZ"]
        zakazky.append(Zakazka(f"gov:{cislo}", "Zakázky GOV", p["nazev_verejne_zakazky"].strip(),
                               p.get("nazev_zadavatele") or "", f"{GOV_DETAIL}/{cislo}", lhuta,
                               " ".join((p.get("popis_predmetu") or "").split())))
    return zakazky


def gov():
    """Všechny aktivní zakázky z NEN, Tender areny, Tendermarketu a Věstníku."""
    aktualne = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    zakazky, token = {}, ""
    for _ in range(GOV_MAX_STRAN):
        data = _get(GOV_API, "POST", json={
            "filtr": {"skupinaZakazek": "AKTIVNI", "aktualni_datum": aktualne},
            "strankovani": {"strankovaci_token_zaznamu": token, "pocet_zaznamu": GOV_NA_STRANU},
            "razeni": {"atribut": "DATUM_UVEREJNENI_NA_ZAKAZKY_GOV", "typ_razeni": "SESTUPNE"},
        }).json()
        zakazky.update((z.id, z) for z in parsuj_gov(data["polozky"]))
        if data["posledni_stranka"]:
            if not zakazky:
                raise ValueError("Zakázky GOV nevrátily žádnou zakázku")
            return list(zakazky.values())
        token = data["polozky"][-1]["strankovaci_token"]
    # Neznámý filtr portál tiše ignoruje a vrací celý archiv.
    raise ValueError("Zakázky GOV vrací příliš mnoho zakázek, filtr aktivních asi přestal platit")


# --- JOSEPHINE ---------------------------------------------------------------

JOSEPHINE = "https://josephine.proebiz.com/cs"
JOSEPHINE_CR = 94  # číslo České republiky ve filtru podle místa


def parsuj_josephine_seznam(text):
    zakazky = []
    for radek in BeautifulSoup(text, "html.parser").select("table tbody tr"):
        bunky = radek.find_all("td")
        odkaz = radek.find("a", href=re.compile(r"/tender/\d+/summary"))
        if len(bunky) < 7 or not odkaz:
            continue
        cislo = re.search(r"/tender/(\d+)/", odkaz["href"])[1]
        nazev, zadavatel = (" ".join(bunky[i].find("strong").get_text().split()) for i in (2, 4))
        zakazky.append(Zakazka(f"josephine:{cislo}", "JOSEPHINE", nazev, zadavatel,
                               f"{JOSEPHINE}/tender/{cislo}/summary", _cz_datum(bunky[6].get_text())))
    return zakazky


def josephine(dnes):
    """České zakázky s otevřenou lhůtou. Řadí se od nejnovějších a ve stavu „probíhající“
    zůstávají i dávno po lhůtě, proto čtení končí po třech stránkách bez otevřené zakázky."""
    zakazky, prazdnych = {}, 0
    for strana in range(1, 61):
        nalez = parsuj_josephine_seznam(_get(
            f"{JOSEPHINE}/public-tenders/all/{strana}",
            params={"filter[nuts]": JOSEPHINE_CR, "filter[state]": "executed"}).text)
        if strana == 1 and not nalez:
            raise ValueError("JOSEPHINE změnila podobu stránky")
        otevrene = [z for z in nalez if not z.lhuta or z.lhuta[:10] >= dnes.isoformat()]
        zakazky.update((z.id, z) for z in otevrene)
        prazdnych = 0 if otevrene else prazdnych + 1
        if not nalez or prazdnych == 3:
            break
    return list(zakazky.values())


def parsuj_josephine_popis(text):
    nadpis = BeautifulSoup(text, "html.parser").find("dt", title="Popis předmětu VZ")
    return " ".join(nadpis.find_next_sibling("dd").get_text(" ").split()) if nadpis else ""


# --- Společné ----------------------------------------------------------------

def nacti_vse(od):
    """Vrátí (zakázky, chyby). Výpadek jednoho zdroje nezastaví ostatní."""
    ukoly = [(f"E-ZAK {n} ({h})", lambda h=h, n=n: ezak_instalace_zakazky(h, n))
             for h, n in instalace_ezak()]
    ukoly += [("NEN", lambda: nen(od)), ("Věstník VZ", lambda: vvz(od)), ("TED", lambda: ted(od)),
              ("Zakázky GOV", gov), ("JOSEPHINE", lambda: josephine(date.today()))]
    zakazky, chyby = [], []

    def spust(ukol):
        try:
            return ukol[0], ukol[1](), None
        except Exception as e:  # jeden rozbitý web nesmí shodit celý běh
            return ukol[0], [], f"{type(e).__name__}: {str(e)[:150]}"

    with ThreadPoolExecutor(SOUBEZNE) as ex:
        for nazev, nalez, chyba in ex.map(spust, ukoly):
            zakazky += nalez
            if chyba:
                chyby.append(f"{nazev}: {chyba}")
    return zakazky, chyby


def dopln_popisy(zakazky):
    """Dočte popis předmětu z detailu; vrátí zakázky, u kterých se to nepovedlo."""
    parsery = {"E-ZAK": parsuj_ezak_popis, "NEN": parsuj_nen_popis, "JOSEPHINE": parsuj_josephine_popis}
    cile = [z for z in zakazky if z.zdroj in parsery and not z.popis]

    def dopln(z):
        try:
            z.popis = parsery[z.zdroj](_get(z.url).text)
        except requests.RequestException:
            return z

    with ThreadPoolExecutor(SOUBEZNE) as ex:
        return [z for z in ex.map(dopln, cile) if z]
