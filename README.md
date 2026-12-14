# waar.naartoe.be

Een eenvoudige site om te zien waar je leuke dingen kan gaan doen: zoeken en filteren op categorie en land, resultaten als kaartjes, en een OpenStreetMap-kaart (Leaflet) als pop-up.

## Lokaal bekijken

Omdat de data met `fetch` geladen wordt, heb je een kleine webserver nodig:

```sh
python3 -m http.server 8000
```

Open daarna http://localhost:8000.

## Plekken toevoegen

Alle plekken staan in [`data/plekken.json`](data/plekken.json). Elke plek heeft:

| veld | betekenis |
|---|---|
| `naam` | naam van de plek |
| `categorie` | bv. `pretpark`, `museum`, `cinema`, `indoorfun` … (zie `CATEGORIEEN` in `app.js`) |
| `plaats`, `land` | gemeente en land |
| `lat`, `lng` | coördinaten |
| `website` | officiële website |
| `beschrijving` | korte omschrijving |
| `bezoekers` | geschat aantal bezoekers per jaar; populairdere plekken krijgen voorrang op de kaart |
| `populariteit` | score voor plekken zonder bezoekersaantal (bv. uit OpenStreetMap), gebruikt voor de volgorde |

Een nieuwe categorie (bv. `zoo`, `zwembad`, `museum`) voeg je toe door plekken met die categorie in de JSON te zetten en een label + icoon toe te voegen aan `CATEGORIEEN` in `app.js`.

## Hosten

Het is een volledig statische site (HTML, CSS, JS), dus ze kan zonder build-stap op GitHub Pages, Netlify of Cloudflare Pages.

## Drukte op de kaart

De kaart toont alleen plekken in het zichtbare gebied, de populairste eerst (veld `bezoekers`). Het maximum hangt af van de kaartgrootte (ongeveer één punt per 120×120 pixels, tussen 8 en 60), en punten die over een populairder punt zouden vallen worden verborgen. Inzoomen toont meer plekken. Je kan dit afstellen met de constanten bovenaan `app.js`.

## Bronnen

Pretparken, vakantieparken, musea, dierentuinen, kastelen en natuur zijn met de hand gekozen, met een geschat bezoekersaantal. Coördinaten zijn nagekeken met [Nominatim](https://nominatim.openstreetmap.org).

De overige plekken in België (minigolf, bowling, sauna's, escape rooms, klimhallen, theaters, …) komen uit OpenStreetMap (© OpenStreetMap-bijdragers, ODbL). De workflow `.github/workflows/osm.yml` downloadt de Belgische extract van Geofabrik, filtert die met osmium en schrijft per categorie een bestand in `tools/osm/output/`. Start hem opnieuw (Actions › OSM-gegevens ophalen › Run workflow) om de lijsten bij te werken.

Ontbreekt er een plek? Voeg ze toe op [openstreetmap.org](https://www.openstreetmap.org), dan komt ze bij de volgende run mee.

## Evenementen (UiTdatabank)

Tijdsgebonden dingen zoals kerstmarkten, festivals en concerten komen live uit de [UiTdatabank Search API](https://docs.publiq.be/docs/uitdatabank/search-api/introduction) van publiq (zie `evenementen.js`). De browser vraagt ze rechtstreeks op met een publieke *client id*; er is geen server of geheime sleutel nodig.

- Vraag een client id aan op [platform.publiq.be](https://platform.publiq.be) (integratie voor de Search API). Je krijgt meteen een id voor de testomgeving; voor echte evenementen moet de integratie op productie geactiveerd worden.
- Zet de id in `UITDATABANK.clientId` in `evenementen.js` (en `server` op `https://search-test.uitdatabank.be` als je met de test-id werkt).
- Zolang `clientId` leeg is, verschijnt de categorie "Evenementen" niet op de site.

Bij evenementen filter je op periode (vandaag, morgen, dit weekend, 7 of 30 dagen, of een gekozen datum), zoek je op tekst (met snelknoppen zoals "Kerstmarkt") en kan je sorteren op "binnenkort" of afstand.

## App (PWA) en offline gebruik

De site is een progressive web app: je kan ze op gsm of computer installeren ("Zet op beginscherm" / installeer-icoon in de adresbalk).

- `manifest.webmanifest` en `icons/` bevatten naam, kleuren en app-iconen.
- `sw.js` (service worker) bewaart de site, de lijst met plekken en Leaflet. Volgende bezoeken laden meteen uit die cache; nieuwe versies worden op de achtergrond opgehaald en zijn er bij het bezoek daarna.
- Kaarttegels die je al bekeken hebt (max. 2000) blijven offline beschikbaar. Evenementen komen live van UiTdatabank; offline zie je de laatst opgehaalde resultaten.
- Voeg je een nieuw vast bestand toe (bv. een extra script), zet het dan in de lijst `SCHIL` in `sw.js` en verhoog `VERSIE`.
