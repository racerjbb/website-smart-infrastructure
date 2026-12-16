# Smart Infra – Wegdekwijzer

Interactieve kaart van de rijkswegen (A-wegen en aansluitende N-wegen) met per hectovak (100 m) een prognose van de resterende levensduur van de deklaag. Gemaakt voor de TU/e Innovation Challenge.

## Functies
- Kaart met kleur per hectovak: meer dan 3 jaar, 1–3 jaar, minder dan 1 jaar, in onderhoud, grijs = geen informatie
- Menuknoppen in de oranje banner: **Mode** ((snel)wegen of bruggen en viaducten), **Bronnen & Rekenmodel** (formules met uitleg per variabele, bronnen en beperkingen) en **Parameters** (schuiven met uitleg)
- Kaartweergave (instellingen): eigen wegenkaart (ingezoomd met straten en huizen, BRT-Achtergrondkaart) of satelliet (PDOK Luchtfoto)
- Meren, rivieren en kanalen (TOP250NL)
- Klik op een weg: de info verschijnt in een pop-up op de kaart, met bovenaan een schakelaar tussen de linker- (Li) en rechterrijbaan (Re)
- Inklapbare tijdbalk
- Tijdslider en datumvelden om tot 25 jaar vooruit te kijken
- Zoeken op weg met filter op rijrichting, district en kilometers
- Routewijzer: onderhoud op je dagelijkse route, van en naar plaatsen, straten en adressen (PDOK Locatieserver); de route loopt over rijkswegen, N-wegen en de stukken N-weg door dorpen en steden
- Instellingen (tandwiel): Kaartweergave en Weergave (donker, licht of zoals het apparaat)

## Bestanden
- `index.html` – de website (alles in één bestand)
- `hectovakken.json` – hectovakken met deklaag, aanlegjaar, verkeer en onderhoudsgegevens
  - plus de provinciale N501 (Texel, NWB in vakken van 100 m geknipt, nog zonder deklaag en verkeer en dus grijs; `scripts/add_provinciale_weg.py N501`)
- `nl.json` – provinciegrenzen (CBS/PDOK 2025, landgebied) en Marker Wadden (BRT TOP10NL)
- `plaatsen.json` – woonplaatsen met coördinaten (PDOK Locatieserver)
- `bruggen.json` – bruggen en viaducten van Rijkswaterstaat met bouwjaar, type en verkeer (`scripts/build_bruggen.py`), plus ongeveer 1.800 bruggen en viaducten van de provincies op N-wegen uit de BGT (`scripts/build_bruggen_provincies.py`, daarna te draaien); alleen Zuid-Holland levert een bouwjaar, de rest is grijs
- `water.json` – meren, rivieren en kanalen uit TOP250NL (`scripts/build_water.py`)
- `grens.json` – landsgrens incl. binnen- en kustwater, voor het afknippen van de luchtfoto (`scripts/build_grens.py`)
- `wegen_extra.json` – overige rijks- en provinciale wegen uit het NWB, grijs getekend want zonder gegevens (`scripts/build_wegen_extra.py`, daarna `scripts/vul_gaten.py` om N-wegen door dorpen en steden door te laten lopen)
- `scripts/` – scripts om de data opnieuw op te bouwen uit de ruwe RWS-bestanden

## Lokaal bekijken
Open de map in een terminal en start `python3 -m http.server 8000`, ga dan naar http://localhost:8000.

## Bronnen
Rijkswaterstaat open data (CC0): NWB hectovakken, WEGGEG verhardingen 2004–2026, INWEVA 2025, Staat van de Infrastructuur 2026, Kerngis droog kunstwerken. Kadaster/PDOK (CC BY 4.0): BGT overbruggingsdeel (provinciale bruggen), TOP250NL, BRT-Achtergrondkaart; Beeldmateriaal Nederland: Luchtfoto. De prognose is indicatief en geen planning van Rijkswaterstaat.
