
# SYSTEM & PROJECT SPECIFICATION: VKH Praha Central Management, Newsletter & Cleaning Hub

Jsi seniorní Python vývojář a softwarový architekt. Tvým úkolem je rozšířit a refaktorovat stávající FastHTML aplikaci **VKH Praha Newsletter Builder** (soubory `main.py`, `config.json`, `akce_defaults.json`, `events.json`) na komplexní **VKH Central Hub**.

Bude potřeba podívat se detailně na VKH Newsletter Builder a přepsat ho. Jsou tam různé chyby, kvůli kterým nefunguje úplně optimálně. Toto bude potřeba udělat na začátek. 

Celý projekt je česky. UI by mělo mít i dark mode. 

---
## 💡 1. VIZE PROJEKTU A UŽIVATELSKÁ FILOZOFIE

### A) Hlavní problém a požadavek na systém
- **Uživatelská realita:** Úklid společných prostor probíhá v rámci studentské komunity (VKH Praha). Lidé nechtějí uklízet. Statické tabulky (Google Sheets se 3 záložkami) po dvou týdnech nikdo nečte a nikdo v nich neodškrtává povinnosti.
- **Požadavek na automatizaci (Zero-effort Pipeline):** Správce prostor nechce obíhat lidi osobně, odmítá je ručně prosit na WhatsAppu a nechce nad rozdělováním úkolů každý týden přemýšlet. Systém musí fungovat automaticky: stáhnout data z kalendáře, vypočítat spravedlivý rozpis úklidu, připravit ohlášky na mši a vygenerovat hotové WhatsApp zprávy s přesnými návody („lístečky“), které stačí 1 kliknutím zkopírovat a poslat. Do budoucna možná i přidat chat bot, který bude zprávy sám rozesílat, ale to až se systém osvědčí. 

### B) Architektura úklidu: Dvě úrovně odpovědnosti
1. **Dlouhodobí "Strážci detailů" (Celoroční stálé dvojice):**
   - Rychlé drobné úkoly, které nevyžadují těžkou práci a nevadí je dělat dlouhodobě.
   - Přiřazují se napevno dvojicím lidí na celý akademický rok.
   - **Příklady úkolů:** Zalévání kytek + skládání dek; Doplňování toaletního papíru + pytle do košů; Kontrola zásob a nákup saponátů, hadrů atp.
   - **Finanční workflow:** Člověk odpovědný za nákup saponátů/pytlů nakoupí věci z vlastních peněz, předá/pošle účtenku odpovědnému finančníkovi komunity (lze nechat účtenku v krabičce s nápisem účtenky v šuplíku "kancelář" v podkroví) a ten mu nákup obratem proplatí. 
1. **Těžké rotující úkoly (Těžká dřina v rotaci):**
   - Úkoly, které nikdo nechce dělat pravidelně (vytírání schodů a chodby, mytí záchodů a umyvadel, velký úklid Družinského sálu, vynášení hlavních odpadků).
   - Tyto úkoly se rotují mezi hlavními organizátory jednotlivých aktivit na základě **Prioritního skóre zátěže** a **Příslušnosti k prostorům**.

---
## 📜 2. REÁLNÁ VSTUPNÍ DATA A SMLUVNÍ PODMÍNKY

Je nutné, aby bylo možné tyto podmínky upravovat - mohou se z roku na rok měnit. Je třeba vymyslet způsob jak tato nastavení moct konfigurovat přehledně. 

### A) Podmínky úklidu ze smlouvy o užívání prostor
- **Chodba od podkroví až ke knihovně v přízemí:**
  - Zamést dle potřeby (min. 1× měsíčně).
  - Vytřít dle potřeby (min. 1× měsíčně).
  - Prach utřít dle potřeby (min. 1× měsíčně).
- **Družinský sál:**
  - Zamést 1× týdně, vytřít min. 2× měsíčně.
  - Úklid Družinského sálu musí být proveden po každém programu dle Manuálu úklidu u myčky.
- **Podkroví VKH, sklad VKH, kancelář VKH a Pokojíček:**
  - Úklid dle pokynů předsedy, místopředsedy či zástupce pro prostory.

### B) Databáze návodů a pomůcek 
Nástroj musí do generovaných zpráv pro WhatsApp přímo vkládat přesné pokyny podle úkolu. Každý pokyn obsahuje informaci o tom co, s čím, kde pomůcku vzít, kam ji vrátit (například vzít hard z krabice na čisté hadry a vrátit do krabice na špinavé hadry), a nakonec nějaké template poděkování se smajlíkem. Časem třeba přidáme vtipy o uklízení. 

* **🧹 Vytření chodby a schodů:**
  - *Pomůcky:* Koště, smetáček, lopatka, mop a úklidové prostředky (u záchodu pod podkrovím).
  - *Postup:* Zamést a vytřít od podkroví až dolů ke knihovně.
  - *Závěr:* Vše vrátit na místo, lísteček vyhodit!
* **🚽 Mytí záchodů a umyvadel:**
  - *Pomůcky:* Mycí prostředky a gumové rukavice (u záchodu).
  - *Postup:* Umýt umyvadla a záchody (vč. záchodu u Družinského sálu).
  - *Závěr:* Umyvatelné pomůcky opláchnout a vrátit na místo.
* **🗑️ Vynášení odpadků:**
  - *Pomůcky:* Nové pytle ve skříňce nalevo od dřezu.
  - *Postup:* Vynést odpad z podkroví a ze záchodů u Družinského sálu a pod podkrovím do popelnic na dvoře.
  - *Doplnění:* Doplnit pytle odpovídající velikosti (na záchodě u Družinského sálu je velký pytel!).
* **🧽 Utírání povrchů:**
  - *Pomůcky:* Hadr.
  - *Postup:* Utřít linku, poličku a všechny stoly. Hadr vyprat a vrátit.
* **🏢 Úklid Družinského sálu:**
  - *Postup:* Dle manuálu u myčky (zamést, vytřít, srovnat židle, vyhodit odpadky).

---
## 📊 3. PROSTORY, AKTIVITY A PRIORITNÍ SKÓRE
Ne každá aktivita využívá všechny prostory a ne každá generuje stejný nepořádek.
### A) Definice aktivit a mapování prostor (`aktivita_prostory`)
Pokud aktivita daný prostor nevyužívá, **nesmí** dostat úklid daného prostoru!
- **Bar:** Prostory: `druzinsky_sal`, `sal_vkh`, `chodba`, `bar`. *(Družinský sál zametá týdně, má vysokou zátěž, protože tam chodí hodně lidí).*
- **Povyk (Pondělní vysokoškolský klub):** Prostory: `druzinsky_sal`, `sal_vkh`, `chodba`. *(Děje se cca 1× měsíčně v Družínském sálu).*
- **Útes:** Prostory: `podkrovi`, `chodba`.
- **Tančírna:** Prostory: `druzinsky_sal`, `chodba`.
- **Deskovky:** Prostory: `podkrovi`, `chodba`.
- **Magisy:** Prostory: `podkrovi`, `chodba`.
- **Postřeh:** Prostory: `chodba`, `podkrovi`.
- **Rytmig:** Prostory: `chodba`.
- **Služba chudým** Prostory: `podkrovi`, `kancelar`, `chodba`.
- **Ranní modlitba:** Prostory: `podkrovi`.

### B) Prioritní skóre zátěže (Priority Score)
Určuje, jak často by aktivita měla být vylosována na těžké úklidy (vyšší skóre = větší návštěvnost/produkce nepořádku):
- `Bar`: **100**
- `Útes`: **50**
- `Tančírna`: **60**
- `Deskovky`: **40**
- `Povyk`: **30** (nižší účast, nepravidelný)
- `Magisy`: **30**
- `Postřeh`: **60**
- `Rytmig`: **20**
- `Služba chudým`: **60**
- `Ranní modlitba`: **20**

### C) Logické výjimky v algoritmu výběru
1. Prostor pro definici výjimek v algoritmu
2. **Weighted Score Algoritmus:**
   $$\text{Váha výběru aktivity pro úkol} = \text{Priority Score} \times \text{Počet týdnů od posledního úklidu dané aktivity}$$

---
## 🌐 4. CENTRÁLNÍ INFORMČNÍ TOKY (SINGLE SOURCE OF TRUTH)

```
                   ┌──────────────────────────────────────────┐
                   │ Public Google Calendar (.ics)            │
                   │ prazskevkh@gmail.com                     │
                   └────────────────────┬─────────────────────┘
                                        │ (iCal Fetcher)
                                        ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐ │ FastHTML VISUAL WEEK EDITOR (main.py) │ │ │ │ • Načte události z kalendáře na N týdnů dopředu (Lookahead). │ │ • Umožní ručně přidat ad-hoc události / ohlášky z WhatsAppu. │ │ • U každé akce umožňuje přepínat příznaky: │ │ [x] Do Newsletteru [x] Do Ohlášek na mši [x] Vyžaduje úklid (Místnost/Skóre) │ └──────────────┬───────────────────────────┬───────────────────────────┬─────────────────┘ │ │ │ ▼ ▼ ▼ ┌────────────────────┐ ┌───────────────────┐ ┌────────────────────┐ │ NEWSLETTER BUILDER │ │ ÚKLID ENGINE │ │ OHLÁŠKY NA MŠI │ │ Export HTML mailu │ │ WhatsApp zpráva │ │ Čistý text do │ │ z template.html │ │ s lístečky a jmény│ │ schránky (1-click) │ └────────────────────┘ └───────────────────┘ └────────────────────┘
```

- **Zdroj kalendáře:** `https://calendar.google.com/calendar/ical/prazskevkh%40gmail.com/public/basic.ics` (veřejný iCal, nevyžaduje OAuth API klíče).
- Bude potřeba vyřešit, aby software uměl rozpoznat aktivitu, i když její název nebude zcela přesně. Toho by bylo možné docílit jednak tím, že většina (ale ne všechny) aktivity bývají v jediný den v týdnu, a jednak pomocí slov v názvu. Například pokud v názvu akce v kalendáři je slovo "porada", potom se asi jedná o akci, která se nikdy nezobrazí v newsletteru ani ohláškách, a zároveň neuklízí. 

---
## 💾 5. SCHÉMA DATOVÝCH MODELŮ (JSON SCHÉMATA)

### `data/activities_db.json`
```json
{
  "aktivity": [
    {
      "id": "bar",
      "nazev": "Bar",
      "org": "Verča",
      "priority_score": 100,
      "prostory": ["druzinsky_sal", "sal_vkh", "chodba", "bar"]
    },
    {
      "id": "povyk",
      "nazev": "Pondělní vysokoškolský klub",
      "org": "Jan",
      "priority_score": 30,
      "prostory": ["druzinsky_sal", "sal_vkh", "chodba"]
    }
  ],
  "drobne_ukoly_stalci": [
    {
      "ukol": "Zalévání kytek + skládání deka",
      "lidi": "Eliška & Filip",
      "frekvence": "1x týdně"
    },
    {
      "ukol": "Doplňování toaletního papíru + pytlů do košů",
      "lidi": "Klára & Tomáš",
      "frekvence": "Průběžně"
    },
    {
      "ukol": "Kontrola saponátů, hadrů a nákup pomůcek",
      "lidi": "Ondra & Marie",
      "frekvence": "1x za 14 dní"
    }
  ]
}
````

### `data/cleaning_history.json`

``` json
{
  "posledni_uklid": {
    "bar": "2026-10-12",
    "povyk": "2026-09-14",
    "utes": "2026-10-19"
  }
}
```

## 🐍 6. KÓDOVÉ MODULY K IMPLEMENTACI

### A) `modules/calendar_fetcher.py`

``` python
import urllib.request
import re
from datetime import datetime, timedelta

ICS_URL = "[https://calendar.google.com/calendar/ical/prazskevkh%40gmail.com/public/basic.ics](https://calendar.google.com/calendar/ical/prazskevkh%40gmail.com/public/basic.ics)"

def nacist_udalosti_z_ical(start_date, pocet_dni=14):
    """
    Stáhne veřejný .ics kalendář VKH Praha a vyfiltruje události pro zadané období.
    """
    try:
        req = urllib.request.Request(ICS_URL, headers={'User-Agent': 'VKH-Hub-Bot/1.0'})
        with urllib.request.urlopen(req) as response:
            content = response.read().decode('utf-8')
            
        vevents = content.split("BEGIN:VEVENT")
        udalosti = []
        
        for block in vevents[1:]:
            summary = re.search(r"SUMMARY:(.*)", block)
            location = re.search(r"LOCATION:(.*)", block)
            dtstart = re.search(r"DTSTART(?:;.*)?:(\d{8}T?\d{0,6}Z?)", block)
            
            if summary:
                title = summary.group(1).strip()
                place = location.group(1).strip() if location else "VKH"
                udalosti.append({
                    "title": title,
                    "place": place,
                    "raw_dtstart": dtstart.group(1) if dtstart else None
                })
        return udalosti
    except Exception as e:
        print(f"Chyba při stahování kalendáře: {e}")
        return []
```

### B) `modules/cleaning_engine.py`

``` python
import json
import random
from datetime import datetime

POKYNY_DB = {
    "chodba": (
        "🧹 **Chodba a schody:** Zamést a vytřít chodbu od podkroví až ke knihovně.\n"
        "• *Pomůcky:* Koště, smetáček, lopatka, mop u záchodu pod podkrovím.\n"
        "• *Závěr:* Vše vrátit na místo, lísteček vyhodit!"
    ),
    "zachy": (
        "🚽 **Záchody a umyvadla:** Umýt umyvadla a záchody (vč. záchodu u Družinského sálu).\n"
        "• *Pomůcky:* Mycí prostředky a gumové rukavice u záchodu.\n"
        "• *Závěr:* Opláchnout pomůcky a vrátit."
    ),
    "druzinsky_sal": (
        "🏢 **Družinský sál:** Zamést/vytřít sál po programu dle manuálu u myčky.\n"
        "• *Odpadky:* Vynést do popelnic na dvoře, doplnit velký pytel."
    )
}

def vygeneruj_whatsapp_uklid_text(tyden_str, sluzba_chodba, sluzba_zachy, sluzba_druzak, drobne_ukoly):
    msg = f"📢 **ÚKLIDOVÁ SLUŽBA PRO TÝDEN: {tyden_str}**\n"
    msg += "Ahoj všichni! 👋 Tady je týdenní rozpis úklidu. Prosbou prosíme o dodržení instrukcí:\n\n"
    
    msg += f"🔹 **Vytření chodby a schodů** ➔ *{sluzba_chodba['nazev']}* (Odpovídá: **{sluzba_chodba['org']}**)\n"
    msg += f"   {POKYNY_DB['chodba']}\n\n"
    
    msg += f"🔹 **Mytí záchodů a umyvadel** ➔ *{sluzba_zachy['nazev']}* (Odpovídá: **{sluzba_zachy['org']}**)\n"
    msg += f"   {POKYNY_DB['zachy']}\n\n"
    
    if sluzba_druzak:
        msg += f"🔹 **Úklid Družinského sálu** ➔ *{sluzba_druzak['nazev']}* (Odpovídá: **{sluzba_druzak['org']}**)\n"
        msg += f"   {POKYNY_DB['druzinsky_sal']}\n\n"
        
    msg += "🛠️ **Celoroční stálí správci (Drobné úkoly):**\n"
    for d in drobne_ukoly:
        msg += f"   • {d['ukol']} ➔ {d['lidi']} ({d['frekvence']})\n"
        
    msg += "\n*Nákupy pomůcek proplácí finance oproti účtence! Díky všem za pomoc! ✨*"
    return msg
```

### C) `modules/ohlasky_builder.py`
``` python
def vygeneruj_ohlasky_text(datum_str, akce_tydne, adhoc_ohlasky):
    text = f"📋 **OHLÁŠKY VKH PRAHA – {datum_str}**\n"
    text += "="*40 + "\n\n"
    
    text += "⛪ **Pravidelné bohoslužby a duchovní program:**\n"
    text += "• Středa 19:00 – Studentská mše sv. v kostele sv. Ignáce\n"
    text += "• Zpověď / duchovní rozhovor: 17:30–18:45 (místnost 71 / vrátnice)\n"
    text += "• Růženec: 18:15 (průjezd Ječná 2)\n\n"
    
    text += "📅 **Program na nadcházející týden:**\n"
    for a in akce_tydne:
        text += f"• **{a['title']}**: {a.get('time', '')} ({a.get('place', '')})\n"
        if a.get('note'):
            text += f"  └ {a['note']}\n"
            
    if adhoc_ohlasky:
        text += "\n📢 **Mimořádné oznamy a výzvy:**\n"
        for o in adhoc_ohlasky:
            text += f"• {o}\n"
            
    return text
```


## 📦 7. DOPORUČENÉ OPEN-SOURCE KNIHOVNY A INSPIRACE

Pro usnadnění vývoje a ušetření práce s psaním všeho od nuly lze použít následující projekty a knihovny:

### 1. Správa úklidu a komunity (Household & Chore Management)
- **[Grocy](https://github.com/grocy/grocy):** Open-source self-hosted systém pro správu domácnosti. Obsahuje moduly pro rotaci úkolů (chores), sledování zásob a nákupní seznamy. Nabízí REST API a iCal exporty.
- **[Chore-Bot / Flatmate Bots](https://github.com/search?q=flatmate+chore+bot):** Komunitní boty na GitHubu řešící rotaci úkolů na kolejích a v příměstských bytech.

### 2. Zpracování iCal a automatizace v Pythonu
- **[`ics.py`](https://github.com/ics-py/ics-py)** / **[`icalendar`](https://github.com/collective/icalendar):** Čisté Python knihovny pro parsování a filtrování událostí z veřejných `.ics` iCal odkazů z Google Kalendáře.
- **[`APScheduler`](https://github.com/agronholm/apscheduler):** Plánovač úloh (cron) v Pythonu pro automatický fetch kalendáře a přepočet úklidů v pozadí FastHTML serveru.

### 3. Tvorba responzivních HTML newsletterů
- **[MJML](https://github.com/mjmlio/mjml)** / **[`mjml-python`](https://github.com/al-c/mjml-python):** Framework pro tvorbu responzivních e-mailových šablon, které se zobrazují správně ve všech klientech bez ručního ladění starých CSS tabulek.
- **[Jinja2](https://github.com/pallets/jinja):** Šablonovací engine pro propojení dat z kalendáře s HTML e-mailovými šablonami.

### 4. Automatizace a integrace WhatsAppu
- **[`pywhatkit`](https://github.com/Ankitpy/pywhatkit):** Python balíček pro lokální automatizované odesílání WhatsApp zpráv přes rozhraní WhatsApp Web.
- **[Baileys](https://github.com/WhiskeySockets/Baileys)** / **[WPPConnect](https://github.com/wppconnect-team/wppconnect):** Open-source rozhraní pro WhatsApp Web API v případě přechodu od ručního 1-click kopírování k plné bot automatizaci.

---

💡 **POZNÁMKA PRO AI AGENTA:** 
Vyber a použij pouze ty knihovny a přístupy z výše uvedeného seznamu, které nejlépe zapadají do navržené architektury a ušetří psaní zbytečného boilerplate kódu. Není nutné použít všechny – primárním cílem je udržitelný, čistý a funkční kód, který se snadno spravuje, a který bude dlouhodobě fungovat nezávisle na vývoji kteréhokoli z těchto projektů.

## 🚀 8. EXECUTION ROADMAP PRO LLM / IDE AGENTA

1. **Strukturovaný refactoring:** Vytvoř složku `modules/` a vytvoř v ní moduly `calendar_fetcher.py`, `cleaning_engine.py` a `ohlasky_builder.py`.
2. **Připojení JSON databází:** Vytvoř složku `data/` se soubory `activities_db.json` a `cleaning_history.json`.
3. **Rozšíření FastHTML UI (`main.py`):**
    - Přidej do horní navigace taby: `[Plánovač Týdne]`, `[Ohlášky na mši]`, `[Úklidový Dashboard]`, `[Newsletter]`.
    - Vytvoř UI formulář s checklisty pro akce stažené z Google Kalendáře.
    - Přidej tlačítka s JavaScriptovým clipboard kopií (`navigator.clipboard.writeText`) pro 1-click kopírování textu úklidu a ohlášek.
4. **Verifikace:** Ověř, že spuštění `python main.py` na portu 5001 zachovává původní generování HTML newsletterů, ale přidává kompletní správy ohlášek a automatizovaného úklidu.