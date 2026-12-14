# Foto's: nog te doen

- **Plekfoto's (Wikidata/Commons)**: de koppeling per plek is nog niet gedraaid. Wikimedia blokkeert bots zonder contactgegevens
  in de User-Agent ("robot policy", HTTP 429). Zet een contact (bv. de site-URL of een e-mailadres) in `WIKIMEDIA_CONTACT`
  en start dan de workflow `fotos.yml` handmatig; hij werkt per run max. 40 minuten en gaat de volgende keer verder
  (de opgezochte plekken staan in `tools/fotos/koppelingen.json`, wat nog open staat komt in `tools/fotos/nog-op-te-zoeken.md`).
- **Sfeerbeelden**: gekozen voor bowling, dierentuin, domein, kasteel, kinderboerderij, klimhal, minigolf, museum, sauna,
  speelbos, theater en zwemparadijs (`tools/fotos/categorieen.json`). Nog te kiezen voor de andere categorieën; liefst
  beelden uit België en nog eens visueel nakijken.
- **Zelf hosten**: de sfeerbeelden komen nu rechtstreeks van Wikimedia Commons; later eventueel verkleind in `img/categorie/` zetten.
