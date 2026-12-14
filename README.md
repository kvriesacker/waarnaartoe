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

Coördinaten zijn nagekeken met [Nominatim](https://nominatim.openstreetmap.org). Bowlings, sauna's, klimhallen, escape rooms, lasergames, schaatsbanen, minigolf, golf en theaters in België komen uit OpenStreetMap (© OpenStreetMap-bijdragers, ODbL).

## Evenementen (UiTdatabank)

Tijdsgebonden dingen zoals kerstmarkten, festivals en concerten komen live uit de [UiTdatabank Search API](https://docs.publiq.be/docs/uitdatabank/search-api/introduction) van publiq (zie `evenementen.js`). De browser vraagt ze rechtstreeks op met een publieke *client id*; er is geen server of geheime sleutel nodig.

- Vraag een client id aan op [platform.publiq.be](https://platform.publiq.be) (integratie voor de Search API). Je krijgt meteen een id voor de testomgeving; voor echte evenementen moet de integratie op productie geactiveerd worden.
- Zet de id in `UITDATABANK.clientId` in `evenementen.js` (en `server` op `https://search-test.uitdatabank.be` als je met de test-id werkt).
- Zolang `clientId` leeg is, verschijnt de categorie "Evenementen" niet op de site.

Bij evenementen filter je op periode (vandaag, morgen, dit weekend, 7 of 30 dagen, of een gekozen datum), zoek je op tekst (met snelknoppen zoals "Kerstmarkt") en kan je sorteren op "binnenkort" of afstand.
