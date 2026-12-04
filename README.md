# VKH Praha – Central Hub

Lokální webová aplikace pro VKH Praha: **plánovač týdne**, **newsletter**, **ohlášky na mši** a **rozpis úklidu**
(s WhatsApp zprávami a „lístečky“ k jednomu kliknutí).

## Spuštění

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

Otevřete **http://localhost:5001**. (Pro přístup z jiných zařízení v síti: `VKH_HOST=0.0.0.0`; port: `VKH_PORT`.)

Testy: `.venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q`

## Jak se s tím pracuje (týdenní rutina)

1. **Plánovač týdne** – „↻ Načíst z kalendáře“. Pravidelné aktivity se do týdne přidají samy, akce z kalendáře se
   rozpoznají (klíčová slova + den v týdnu). U nerozpoznané akce vyberte aktivitu – název se zapamatuje.
   U každé akce přepínače 📰 newsletter · ⛪ ohlášky · 🧹 úklid. Vše se ukládá samo.
2. **Newsletter** – náhled, „📋 Kopírovat pro e-mail“ (vložit do Gmailu) nebo HTML kód / stažení.
3. **Ohlášky na mši** – doplnit mimořádná oznámení, „📋 Kopírovat ohlášky“.
4. **Úklid** – návrh rozpisu → případně upravit → „✓ Potvrdit rozpis“ → zkopírovat zprávu do skupiny a lístečky.

Každý týden je samostatný soubor (`data/weeks/2026-W49.json`) – přepínání týdnů nic nepřepisuje a starší týdny
slouží jako archiv. Nový týden převezme budoucí akce („Dále“, „Od jinud“) a nastavení mše z předchozího.

## Úklid – algoritmus

Váha aktivity = **prioritní skóre × týdny od posledního úklidu**. Úkol dostane aktivita s nejvyšší váhou, která
používá daný prostor a tento týden se schází; max. 1 úkol na aktivitu. Uvnitř aktivity se střídají organizátoři
(nejdéle neuklízející je na řadě). Tabulka vah je na stránce Úklid → „Jak se vybírá“. Výjimky (prázdniny, pauza
aktivity, aktivita nedělá úkol) se nastavují v Nastavení.

## Nastavení

Vše, co se mění z roku na rok (aktivity, organizátoři, skóre, prostory, úkoly a návody, stálí správci, výjimky,
adresa kalendáře, ignorovaná slova jako „porada“), se upravuje v záložce **Nastavení**. Pro pokročilé je tam i
přímá editace JSON souborů.

> Adresa `…/prazskevkh%40gmail.com/public/basic.ics` v době psaní vracela 404 – kalendář zřejmě není veřejný.
> V Google Kalendáři zkopírujte „Tajnou adresu ve formátu iCal“ do Nastavení, nebo .ics soubor nahrajte ručně.

## Struktura

```
main.py                 spuštění (+ jednorázová migrace starých akce.json/events.json/config.json)
modules/                logika bez UI
  calendar_fetcher.py   iCal (icalendar + recurring-ical-events, cache v data/)
  matcher.py            rozpoznání aktivity z názvu akce
  weeks.py              týdny: vytvoření, přenos akcí, import kalendáře
  cleaning_engine.py    rozpis úklidu + WhatsApp texty
  ohlasky_builder.py    text ohlášek
  newsletter.py         + templates/newsletter.html.j2 (e-mail HTML)
  repo.py, storage.py   JSON soubory (atomický zápis)
ui/                     FastHTML stránky (htmx)
static/                 CSS (světlý/tmavý režim), JS, htmx
data/                   data aplikace
tests/                  pytest (výstup newsletteru se porovnává bajt po bajtu se starou verzí)
```
