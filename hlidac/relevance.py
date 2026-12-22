"""Přísný filtr relevance pro OpenDataStudio s.r.o.

Zakázka projde, jen když název obsahuje jádrové téma firmy (nebo ho popis
jednoznačně jmenuje) a název nepatří do vylučovaných oborů. Texty se porovnávají malými písmeny bez
diakritiky, vzory proto také pište bez diakritiky.
"""
import re
import unicodedata

# Téma -> vzory hledané v názvu zakázky.
V_NAZVU = {
    "Demografie": [
        r"demografick\w* (?:\w+ )?(?:prognoz|studi|analyz|vyvoj|projekc|vyhled|dat|charakteristik)",
        r"\bdemografi[ei]\b",
        r"\b(?:populacni|obyvatelstva|poctu obyvatel) (?:prognoz|projekc|vyhled|studi|analyz)",
        r"\b(?:prognoz|projekc)\w* (?:\w+ ){0,2}(?:obyvatel|populac|zaku|deti)",
        r"\banalyz\w* (?:\w+ ){0,2}(?:stehovani|migrac\w* obyvatel)",
    ],
    "Datové portály a ArcGIS Hub": [
        r"\barcgis (?:hub|online|experience|storymaps?|dashboards?)\b",
        r"\bdatov\w* portal",
        r"\bportal\w* (?:otevrenych )?dat\b",
        r"\botevren\w+ dat(?:a|ech|um)?\b",
        r"\bopen ?data\b",
    ],
    "Vizualizace a mapové aplikace": [
        r"\bvizualizac\w* (?:\w+ ){0,2}(?:dat|statisti|ukazatel)",
        r"\bdatov\w+ vizualizac",
        r"\b(?:mapov\w+ (?:aplikac|portal)|interaktivni map)",
        r"\b(?:interaktivni|datov\w+) dashboard",
        r"\bdashboard\w* (?:\w+ ){0,2}(?:dat|statisti|ukazatel|mest|kraj|obc)",
    ],
    "Statistická data": [
        r"\b(?:zpracovani|analyz\w*|vyhodnoceni) (?:\w+ )?statistick\w+ (?:dat|udaj|ukazatel|setreni)",
        r"\bstatistick\w+ (?:zpracovani|analyz|vyhodnoceni)",
        r"\b(?:prezentac|diseminac)\w* (?:\w+ ){0,2}(?:dat|statisti|scitani)",
        r"\bsocio-?(?:demografick|ekonomick)\w+ (?:analyz|studi|dat)",
    ],
}

# V popisu platí jen jednoznačné výrazy. Dlouhé popisy IT systémů a staveb
# běžně zmiňují dashboardy, otevřená data nebo demografický vývoj jen okrajově.
V_POPISU = {
    "Demografie": [
        r"demografick\w* (?:prognoz|studi|analyz|projekc)",
        r"\bpopulacni (?:prognoz|projekc|studi)",
        r"\bprognoz\w* (?:\w+ ){0,2}(?:obyvatel|populac|zaku)",
    ],
    "Datové portály a ArcGIS Hub": [
        r"\barcgis hub\b",
        r"\bdatov\w* portal",
        r"\bportal\w* otevrenych dat\b",
    ],
}

# Obory, kde jsou podobná slova jen náhodou. Hledá se pouze v názvu.
VYLOUCENO = [
    r"\bstavebni\b", r"\brekonstrukc", r"\b(?:novo|pri|vy)stavb", r"\bprojektov\w+ dokumentac",
    r"\barchitekton", r"\bdatov\w+ (?:center|centr|sit|uloz|rozvad)", r"\bdiskov",
    r"\bserver", r"\bnotebook", r"\btiskar", r"\btisk\b", r"\bklinick", r"\blaborator",
    r"\blicenc", r"\bpredplatn", r"\bmaintenance\b", r"\bkybernetick", r"\berp\b",
]


def normalizuj(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", text).strip()


def posud(nazev, popis=""):
    """Vrátí seznam nalezených témat; prázdný seznam znamená nerelevantní."""
    n = normalizuj(nazev)
    if any(re.search(v, n) for v in VYLOUCENO):
        return []
    p = normalizuj(popis)
    return [t for t in V_NAZVU
            if any(re.search(v, n) for v in V_NAZVU[t])
            or any(re.search(v, p) for v in V_POPISU.get(t, []))]


def tesne_vedle(nazev, popis=""):
    """Zakázka se tématu dotýká, ale filtrem neprošla."""
    if posud(nazev, popis):
        return False
    return bool(re.search(r"demograf|populac|arcgis|otevren\w+ dat|datov\w+ (?:portal|analy)|vizualiz"
                          r"|statisti|mapov|dashboard|prognoz|geoportal|strategick\w+ plan", normalizuj(nazev))
                or re.search(r"demografick|populacn|arcgis|datov\w+ portal|otevren\w+ dat", normalizuj(popis)))
