# Smart Infra – Wegdekwijzer

Interactieve kaart van de rijkswegen (A-wegen en aansluitende N-wegen) met per hectovak (100 m) een prognose van de resterende levensduur van de deklaag. Gemaakt voor de TU/e Innovation Challenge.

## Functies
- Kaart met kleur per hectovak: meer dan 3 jaar, 1–3 jaar, minder dan 1 jaar, in onderhoud
- Tijdslider en datumvelden om vooruit te kijken
- Zoeken op weg met filter op rijrichting, district en kilometers
- Routewijzer: onderhoud op je dagelijkse route
- Instellingen (tandwiel): donker, licht of zoals het apparaat

## Bestanden
- `index.html` – de website (alles in één bestand)
- `hectovakken.json` – hectovakken met deklaag, aanlegjaar, verkeer en onderhoudsgegevens
- `nl.json` – provinciegrenzen (CBS/PDOK 2025, landgebied) en Marker Wadden (BRT TOP10NL)
- `plaatsen.json` – woonplaatsen met coördinaten (PDOK Locatieserver)
- `scripts/` – scripts om de data opnieuw op te bouwen uit de ruwe RWS-bestanden

## Lokaal bekijken
Open de map in een terminal en start `python3 -m http.server 8000`, ga dan naar http://localhost:8000.

## Bronnen
Rijkswaterstaat open data (CC0): NWB hectovakken, WEGGEG verhardingen 2004–2026, INWEVA 2025, Staat van de Infrastructuur 2026. De prognose is indicatief en geen planning van Rijkswaterstaat.
