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
