# waar.naartoe.be

Een eenvoudige site om te zien waar je leuke dingen kan gaan doen: een lijst met filters en een OpenStreetMap-kaart (Leaflet).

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
| `categorie` | bv. `pretpark` of `vakantiepark` (zie `CATEGORIEEN` in `app.js`) |
| `plaats`, `land` | gemeente en land |
| `lat`, `lng` | coördinaten |
| `website` | officiële website |
| `beschrijving` | korte omschrijving |

Een nieuwe categorie (bv. `zoo`, `zwembad`, `museum`) voeg je toe door plekken met die categorie in de JSON te zetten en een label + icoon toe te voegen aan `CATEGORIEEN` in `app.js`.

## Hosten

Het is een volledig statische site (HTML, CSS, JS), dus ze kan zonder build-stap op GitHub Pages, Netlify of Cloudflare Pages.
