from datetime import date, datetime
from zoneinfo import ZoneInfo

from hlidac.__main__ import zapis_do_historie
from hlidac.email_report import NADPIS, sestav

TED = datetime(2026, 12, 30, 7, 12, tzinfo=ZoneInfo("Europe/Prague"))
BEH = {"cas": "2026-12-30T02:25+01:00", "prosly": 1329, "nove": 111,
       "podle_registru": {"E-ZAK": 556}, "chyby": ["E-ZAK Město X (zakazky.x.cz): SSLError: detail"]}
HISTORIE = [{"datum": "2026-12-23", "nove": 1000, "relevantni": 0},
            {"datum": "2026-12-30", "nove": 111, "relevantni": 0}]
ZAKAZKA = {"nazev": "Studie <A>", "zadavatel": "Město X", "url": "https://x.cz/1", "lhuta": "2027-01-05T09:00",
           "temata": ["Demografie"], "zdroj": "E-ZAK", "proc": "Hodí se."}


def test_bez_zakazek():
    predmet, html = sestav([], BEH, HISTORIE, TED)
    assert predmet == "Hlídač zakázek: nic nového (30. 12. 2026)"
    assert NADPIS in html and "Dobrý den" not in html
    assert "posoudil 111 " in html  # den starý přesně týden už se nepočítá
    assert "nenačetly: Město X." in html


def test_se_zakazkou():
    predmet, html = sestav([ZAKAZKA], BEH, HISTORIE, TED)
    assert predmet == "Hlídač zakázek: 1 nová (30. 12. 2026)"
    assert "Studie &lt;A&gt;" in html and "https://x.cz/1</span>" in html
    assert "5. 1. 2027 v 9:00 (za 6 dní)" in html


def test_kdyz_nebezi():
    predmet, html = sestav([], {**BEH, "cas": "2026-12-27T02:25+01:00"}, HISTORIE, TED)
    assert predmet == "Hlídač zakázek: neběží"
    assert "Žádná nová" not in html


def test_historie_scita_behy_za_den():
    h = zapis_do_historie(HISTORIE, date(2026, 12, 30), 5, 1)
    assert h[-1] == {"datum": "2026-12-30", "nove": 116, "relevantni": 1} and len(h) == 2
