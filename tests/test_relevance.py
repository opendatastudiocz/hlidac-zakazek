import pytest
from hlidac.relevance import posud, tesne_vedle


@pytest.mark.parametrize("nazev", [
    "Demografická prognóza města Kopřivnice",
    "Zpracování demografické studie ORP Semily do roku 2040",
    "Prognóza vývoje počtu obyvatel a žáků základních škol",
    "Populační prognóza kraje",
    "Analýza stěhování obyvatel",
    "Rozvoj datového portálu kraje",
    "Úprava webu v prostředí ArcGIS Hub",
    "Mapová aplikace pro sociální služby",
    "Tvorba vizualizací statistických dat",
    "Zpracování statistických dat o cestovním ruchu",
    "Socioekonomicko-demografická charakteristika krajů ČR",
    "Datový portál Moravskoslezského kraje",
])
def test_projde(nazev):
    assert posud(nazev)


@pytest.mark.parametrize("nazev", [
    "Rekonstrukce ZŠ Husova",
    "Dodávka serverů a datového úložiště",
    "Architektonická vizualizace náměstí",
    "Nákup licencí ArcGIS Online",
    "Tvorba webových stránek obce",
    "Vybudování datového centra",
    "Zajištění úklidových služeb",
    "Marketingová analýza značky",
    "Marketingový průzkum trhu_SW produkty ArcGIS online - roční předplatné",
    "NÁSTROJE BI/ VIZUALIZACE DAT/ PROPOJENÍ CAD-CAM S ERP HELIOS",
    "Nákup diskového pole pro ukládání aplikačních dat Geoportál",
    "Tisk statistických přehledů 2018",
])
def test_neprojde(nazev):
    assert not posud(nazev)


def test_tema_v_popisu():
    assert posud("Podkladová studie pro strategický plán", "Součástí je demografická prognóza.") == ["Demografie"]


def test_okrajova_zminka_v_popisu_nestaci():
    assert not posud("Podpora ekonomického systému", "Nástroj pro vizualizaci dat a dashboardy, export otevřených dat.")
    assert not posud("Nový pavilon MŠ", "Kapacita reaguje na demografický vývoj ve městě.")


def test_tesne_vedle():
    assert tesne_vedle("Statistický program")
    assert not tesne_vedle("Úklidové služby")
    assert not tesne_vedle("Demografická studie")
