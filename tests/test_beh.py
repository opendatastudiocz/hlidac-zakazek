from datetime import date

from hlidac.__main__ import obnov_readme, tabulka_zakazek, vyber
from hlidac.zdroje import Zakazka, parsuj_ezak_popis, parsuj_ezak_seznam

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
