from datetime import date

from hlidac.__main__ import obnov_readme, tabulka_zakazek, vyber
from hlidac import zdroje
from hlidac.zdroje import (Zakazka, parsuj_ezak_popis, parsuj_ezak_seznam, parsuj_gov,
                           parsuj_josephine_popis, parsuj_josephine_seznam)

DNES = date(2026, 12, 22)

EZAK = """<table><tbody class="o"><tr><td colspan="4"><a href="contract_display_12.html">
 Demografická studie   města </a></td></tr>
 <tr><td colspan="4"><i><a href="profile_display_3.html">Město X</a></i></td></tr>
 <tr><td>VZ malého rozsahu</td><td>Příjem nabídek</td><td>22.12.2026</td><td>5.01.2027 9:00</td></tr>
</tbody></table>"""


def z(id, nazev="Demografická studie města", lhuta="2027-01-05T09:00"):
    return Zakazka(id, "NEN", nazev, "Město X", "https://example.cz/" + id, lhuta)


def test_ezak_seznam():
    [nalez] = parsuj_ezak_seznam(EZAK, "ezak.example.cz", "Instalace")
    assert nalez.id == "ezak:ezak.example.cz:12"
    assert nalez.nazev == "Demografická studie města"
    assert nalez.zadavatel == "Město X"
    assert nalez.lhuta == "2027-01-05T09:00"


def test_ezak_popis_obou_typu_rizeni():
    for konec in ("Postup zadání, předpokládaná hodnota", "Druh zadávacího řízení, předpokládaná hodnota"):
        assert parsuj_ezak_popis(f"<b>Stručný popis předmětu:</b><p>Text.</p><h2>{konec}</h2>") == "Text."


def test_kazda_zakazka_jen_jednou():
    prvni = vyber([z("a"), z("b", "DEMOGRAFICKÁ STUDIE – města")], [], DNES)
    assert [p["id"] for p in prvni] == ["a"]
    assert vyber([z("c")], prvni, DNES) == []


def test_prosla_lhuta_neprojde():
    assert vyber([z("a", lhuta="2026-12-21T10:00")], [], DNES) == []


def test_readme_ukazuje_jen_aktivni():
    nalezene = vyber([z("a"), z("b", "Populační prognóza kraje", "")], [], DNES)
    assert "Populační prognóza" in tabulka_zakazek(nalezene, DNES)
    pozdeji = tabulka_zakazek(nalezene, date(2027, 2, 10))
    assert "není otevřená" in pozdeji


def test_obnov_readme():
    text = "a\n<!-- zakazky -->\nstaré\n<!-- /zakazky -->\nb"
    assert obnov_readme(text, {"zakazky": "nové"}) == "a\n<!-- zakazky -->\nnové\n<!-- /zakazky -->\nb"


def gov_polozka(cislo, lhuta="2027-02-01T09:00:00Z"):
    return {"identifikator_NIPEZ": cislo, "nazev_verejne_zakazky": "Demografická studie ", "popis_predmetu": "Popis\n studie",
            "nazev_zadavatele": "Město X", "lhuta_pro_podani": lhuta, "strankovaci_token": "t" + cislo}


def test_gov_prevede_lhutu_na_prazsky_cas():
    zima, leto, bez = parsuj_gov([gov_polozka("RVZ1"), gov_polozka("RVZ2", "2027-07-01T09:00:00Z"),
                                  gov_polozka("RVZ3", None)])
    assert (zima.nazev, zima.popis, zima.lhuta) == ("Demografická studie", "Popis studie", "2027-02-01T10:00")
    assert zima.url == "https://zakazky.gov.cz/verejne-zakazky/detail-zakazky/RVZ1"
    assert leto.lhuta == "2027-07-01T11:00"
    assert bez.lhuta == ""


def test_gov_strankuje_podle_tokenu(monkeypatch):
    tokeny = []

    class Odpoved:
        def __init__(self, data):
            self.json = lambda: data

    def get(url, metoda, json):
        tokeny.append(json["strankovani"]["strankovaci_token_zaznamu"])
        return Odpoved({"polozky": [gov_polozka(f"RVZ{len(tokeny)}")], "posledni_stranka": len(tokeny) == 2})

    monkeypatch.setattr(zdroje, "_get", get)
    assert [z.id for z in zdroje.gov()] == ["gov:RVZ1", "gov:RVZ2"]
    assert tokeny == ["", "tRVZ1"]


JOSEPHINE = """<table><tbody><tr><td>85425</td><td><strong>214/26</strong><br></td>
 <td><strong> Populační  prognóza </strong><br>-</td><td></td><td><strong>Město Y</strong><br>CZ064</td>
 <td><br>VZMR</td><td><strong><span title="za 17 dní">15.01.2027 10:00:00</span></strong><br>Probíhající</td>
 <td><a href="/cs/tender/85425/summary"></a></td></tr></tbody></table>"""


def test_josephine_seznam():
    [nalez] = parsuj_josephine_seznam(JOSEPHINE)
    assert (nalez.id, nalez.nazev, nalez.zadavatel) == ("josephine:85425", "Populační prognóza", "Město Y")
    assert nalez.lhuta == "2027-01-15T10:00"
    assert nalez.url == "https://josephine.proebiz.com/cs/tender/85425/summary"


def test_josephine_popis():
    assert parsuj_josephine_popis('<dl><dt title="Popis předmětu VZ">P</dt><dd><p>Text  popisu</p></dd></dl>') == "Text popisu"
    assert parsuj_josephine_popis("<dl></dl>") == ""


def test_josephine_konci_po_trech_strankach_bez_otevrenych(monkeypatch):
    strany = []

    class Odpoved:
        text = JOSEPHINE

    def get(url, params):
        strany.append(url)
        return Odpoved()

    monkeypatch.setattr(zdroje, "_get", get)
    assert zdroje.josephine(date(2027, 2, 1)) == []
    assert len(strany) == 3
