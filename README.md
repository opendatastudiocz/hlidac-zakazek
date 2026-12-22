# Hlídač zakázek OpenDataStudio

Každý den ráno projde veřejné registry a vybere jen zakázky, které odpovídají tomu, co dělá [OpenDataStudio s.r.o.](https://www.opendatastudio.cz): demografické prognózy a analýzy, datové portály a ArcGIS Hub, mapové aplikace a vizualizace dat, zpracování statistických dat.

## Aktivní vhodné zakázky

Jen zakázky s otevřenou lhůtou pro nabídky, každá jednou, i když je ve víc registrech. Zakázka bez uvedené lhůty se ukazuje 30 dní. Tabulka se obnovuje sama při každém běhu.

<!-- zakazky -->
Hlídač ještě neproběhl.
<!-- /zakazky -->

## Sledované registry

| Registr | Co se čte |
|---|---|
| [E-ZAK](https://ezak.cz/reference) (hlavní zdroj) | Všechny zakázky ve fázi příjmu nabídek včetně popisu, ve všech instalacích ze seznamu níže. Obsahuje i zakázky malého rozsahu. |
| [NEN](https://nen.nipez.cz/verejne-zakazky) | Neukončené zakázky státu, krajů, měst a institucí uveřejněné za posledních 5 dní, včetně popisu. |
| [Věstník veřejných zakázek](https://vvz.nipez.cz) | Nová oznámení o zahájení řízení ze všech nástrojů v zemi, podle názvu. Zakázky malého rozsahu tu nebývají. |
| [TED](https://ted.europa.eu) | Nadlimitní zakázky českých zadavatelů v Úředním věstníku EU, včetně popisu. |

Zakázky malého rozsahu, které zadavatel uveřejní jen v jiném nástroji (například Tender arena nebo Gemin) nebo jen na svém webu, hlídač nevidí.

### Instalace E-ZAK

<!-- ezak -->
<!-- /ezak -->

Další instalaci přidáte řádkem `adresa | název` v souboru [`ezak_instalace.txt`](ezak_instalace.txt).

## Jak to funguje

- [`hlidac/relevance.py`](hlidac/relevance.py) je filtr. `V_NAZVU` jsou výrazy hledané v názvu, `V_POPISU` přísnější výrazy pro popis a `VYLOUCENO` obory, které se zahodí vždy.
- [`hlidac/zdroje.py`](hlidac/zdroje.py) čte registry. Výpadek jednoho nezastaví ostatní.
- [`.github/workflows/hlidac.yml`](.github/workflows/hlidac.yml) spouští hlídače každý den. Ručně ho spustíte v záložce Actions tlačítkem Run workflow.
- `data/nalezene.json` obsahuje nalezené zakázky s datem nálezu, `data/prectene.json` už posouzené zakázky a `data/posledni_beh.json` souhrn posledního běhu včetně nedostupných zdrojů.

Ranní e-mail chodí přes Gmail a jen tehdy, když přibyla nová vhodná zakázka.

## Spuštění na počítači

```sh
pip install -r requirements.txt pytest
python -m hlidac
python -m pytest
```
