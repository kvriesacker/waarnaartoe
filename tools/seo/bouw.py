#!/usr/bin/env python3
"""Bouwt de vindbare (statische) pagina's van waar.naartoe.be.

Uit data/plekken.json maakt dit script:
  - plek/<slug>/index.html            een detailpagina per activiteit
  - categorie/<cat>/index.html        een overzicht per categorie
  - categorie/<cat>/<gemeente>/       bv. "Minigolf in Antwerpen" (vanaf 2 plekken)
  - gemeente/<gemeente>/index.html    "Wat te doen in ..." (vanaf 3 plekken)
  - sitemap.xml, robots.txt, llms.txt
  - de vaste links en meta-tags op de startpagina (tussen <!-- seo:... --> markeringen)
Elke plek krijgt ook een vaste `slug` in plekken.json, zodat de webadressen niet veranderen.

Gebruik:  python3 tools/seo/bouw.py
Het hoofdadres van de site staat in tools/seo/site.json.
"""
import datetime
import html
import json
import math
import re
import shutil
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
SITE = json.loads((ROOT / "tools/seo/site.json").read_text())["url"].rstrip("/")
VANDAAG = datetime.date.today().isoformat()
MERK = "waar.naartoe.be"
MIN_GEMEENTE = 3
MIN_CAT_GEMEENTE = 2

# Enkelvoud, lidwoord en schema.org-type per categorie.
SOORT = {
    "pretpark": ("pretpark", "AmusementPark"),
    "vakantiepark": ("vakantiepark", "Resort"),
    "museum": ("museum", "Museum"),
    "dierentuin": ("dierentuin", "Zoo"),
    "zwemparadijs": ("zwemparadijs", "AmusementPark"),
    "indoorski": ("indoor skipiste", "SportsActivityLocation"),
    "karting": ("kartingbaan", "SportsActivityLocation"),
    "cinema": ("bioscoop", "MovieTheater"),
    "indoorfun": ("indoor sport- en funcentrum", "EntertainmentBusiness"),
    "bowling": ("bowling", "BowlingAlley"),
    "lasergame": ("lasergame", "EntertainmentBusiness"),
    "escaperoom": ("escape room", "EntertainmentBusiness"),
    "trampolinepark": ("trampolinepark", "SportsActivityLocation"),
    "klimhal": ("klimhal", "SportsActivityLocation"),
    "minigolf": ("minigolfbaan", "SportsActivityLocation"),
    "golf": ("golfterrein", "GolfCourse"),
    "sauna": ("sauna of wellness", "DaySpa"),
    "ijsbaan": ("schaatsbaan", "IceSkatingRink"),
    "kasteel": ("kasteel", "LandmarksOrHistoricalBuildings"),
    "theater": ("theater", "PerformingArtsTheater"),
    "natuur": ("natuurgebied", "Park"),
    "speeltuin": ("overdekte speeltuin", "EntertainmentBusiness"),
    "kinderboerderij": ("kinderboerderij", "Zoo"),
    "avonturenpark": ("avonturenpark", "AmusementPark"),
    "paintball": ("paintballterrein", "SportsActivityLocation"),
    "zwembad": ("zwembad", "PublicSwimmingPool"),
    "speelbos": ("speelterrein", "Playground"),
    "erfgoed": ("erfgoedsite", "LandmarksOrHistoricalBuildings"),
    "uitstap": ("uitstap", "TouristAttraction"),
    "domein": ("recreatiedomein", "Park"),
}
LAND_ISO = {"België": "BE", "Nederland": "NL", "Frankrijk": "FR", "Duitsland": "DE", "Luxemburg": "LU"}


def lees_categorieen():
    """Labels en iconen komen uit CATEGORIEEN in app.js, zodat er maar één lijst is."""
    tekst = (ROOT / "app.js").read_text()
    blok = tekst[tekst.index("const CATEGORIEEN"):tekst.index("const STANDAARD")]
    cats = {}
    for m in re.finditer(r'^\s+(\w+): \{ label: "([^"]+)", icoon: "([^"]+)"', blok, re.M):
        cats[m.group(1)] = {"label": m.group(2), "icoon": m.group(3)}
    return cats


CATS = lees_categorieen()

# Foto's (zie tools/fotos/haal_fotos.py): eigen foto van de plek, anders sfeerbeeld van de categorie.
_fotopad = ROOT / "data/fotos.json"
FOTOS = json.loads(_fotopad.read_text()) if _fotopad.exists() else {}


def foto(p):
    """(foto, absolute url voor og:image) of (None, None)."""
    f = FOTOS.get("plekken", {}).get(p.get("slug"))
    if f:
        return f, f.get("groot") or f["src"]
    f = FOTOS.get("categorieen", {}).get(p.get("categorie"))
    if f:
        return f, f.get("groot") or (f["src"] if f["src"].startswith("http") else f"{SITE}/{f['src']}")
    return None, None


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "plek"


def e(s):
    return html.escape(str(s or ""), quote=True)


def afstand(a, b):
    r = math.pi / 180
    dlat, dlng = (b["lat"] - a["lat"]) * r, (b["lng"] - a["lng"]) * r
    h = math.sin(dlat / 2) ** 2 + math.cos(a["lat"] * r) * math.cos(b["lat"] * r) * math.sin(dlng / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def gewicht(p):
    return p.get("bezoekers") or p.get("populariteit") or 0


def adres_tekst(p):
    if p.get("adres") and re.search(r"\d", p["adres"]):
        return p["adres"]
    return ", ".join(x for x in (p.get("plaats"), p.get("land")) if x)


def bezoekers_tekst(n):
    if not n:
        return ""
    if n >= 1_000_000:
        return f"± {n / 1e6:.1f} miljoen bezoekers per jaar".replace(".", ",").replace(",0 ", " ")
    return f"± {round(n / 1000)}.000 bezoekers per jaar"


def km(x):
    return f"{x:.1f}".replace(".", ",") + " km"


def opsomming(woorden):
    woorden = list(woorden)
    if len(woorden) <= 1:
        return "".join(woorden)
    return ", ".join(woorden[:-1]) + " en " + woorden[-1]


def label(c):
    return CATS.get(c, {"label": "Andere"})["label"]


def icoon(c):
    return CATS.get(c, {"icoon": "📍"})["icoon"]


def enkelvoud(c):
    return SOORT.get(c, ("plek", "TouristAttraction"))[0]


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


# ---------- Data inlezen en vaste slugs geven ----------

pad_data = ROOT / "data/plekken.json"
plekken = json.loads(pad_data.read_text())
gebruikt = {p["slug"] for p in plekken if p.get("slug")}
for p in plekken:
    if p.get("slug"):
        continue
    naam, plaats = slugify(p["naam"]), slugify(p.get("plaats") or "")
    basis = naam if not plaats or plaats in naam else f"{naam}-{plaats}"
    slug, i = basis, 2
    while slug in gebruikt:
        slug, i = f"{basis}-{i}", i + 1
    p["slug"] = slug
    gebruikt.add(slug)
pad_data.write_text("[\n" + ",\n".join("  " + json.dumps(p, ensure_ascii=False) for p in plekken) + "\n]\n")

met_locatie = [p for p in plekken if isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lng"), (int, float))]
per_cat = defaultdict(list)
per_gemeente = defaultdict(list)
for p in plekken:
    per_cat[p["categorie"]].append(p)
    if p.get("plaats"):
        per_gemeente[p["plaats"]].append(p)
for lijst in list(per_cat.values()) + list(per_gemeente.values()):
    lijst.sort(key=lambda p: (-gewicht(p), p["naam"]))

gemeente_slug = {g: slugify(g) for g in per_gemeente}
gemeenten = sorted((g for g, l in per_gemeente.items() if len(l) >= MIN_GEMEENTE), key=lambda g: (-len(per_gemeente[g]), g))
cat_gemeente = {
    c: sorted({p["plaats"] for p in l if p.get("plaats") and sum(1 for q in l if q.get("plaats") == p["plaats"]) >= MIN_CAT_GEMEENTE})
    for c, l in per_cat.items()
}
cats_volgorde = [c for c in CATS if per_cat.get(c)]


# ---------- Paginasjabloon ----------

def pagina(pad, titel, beschrijving, inhoud, kruimels, schema=(), og_beeld=None):
    """pad: map relatief aan de root, bv. 'plek/walibi-belgium-waver'."""
    diepte = pad.count("/") + 1
    terug = "../" * diepte
    url = f"{SITE}/{pad}/"
    kruimel_html = " › ".join(
        f'<a href="{terug}{k_pad + "/" if k_pad else ""}">{e(k_naam)}</a>' if k_pad is not None and i < len(kruimels) - 1 else f"<span>{e(k_naam)}</span>"
        for i, (k_naam, k_pad) in enumerate(kruimels)
    )
    kruimel_ld = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": k_naam, "item": f"{SITE}/{k_pad + '/' if k_pad else ''}"}
            for i, (k_naam, k_pad) in enumerate(kruimels)
        ],
    }
    doc = f"""<!DOCTYPE html>
<html lang="nl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(titel)}</title>
  <meta name="description" content="{e(beschrijving)}">
  <link rel="canonical" href="{e(url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{MERK}">
  <meta property="og:locale" content="nl_BE">
  <meta property="og:title" content="{e(titel)}">
  <meta property="og:description" content="{e(beschrijving)}">
  <meta property="og:url" content="{e(url)}">
  <meta property="og:image" content="{e(og_beeld or SITE + '/icons/og.png')}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#0b6e6e">
  <link rel="manifest" href="{terug}manifest.webmanifest">
  <link rel="icon" href="{terug}icons/icoon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="{terug}icons/apple-touch-icon.png">
  <link rel="stylesheet" href="{terug}style.css">
  {ld(kruimel_ld)}
  {"".join(ld(s) for s in schema)}
</head>
<body class="pagina">
  <header class="kop">
    <div class="wrap kop-inhoud">
      <a class="logo" href="{terug}"><span class="logo-pin">📍</span>waar<b>.naartoe</b>.be</a>
      <a class="knop knop-licht" href="{terug}">🔎 <span>Zoeken</span></a>
    </div>
  </header>
  <main class="wrap artikel">
    <nav class="kruimels" aria-label="Kruimelpad">{kruimel_html}</nav>
{inhoud}
  </main>
  <footer class="voet">
    <div class="wrap">{MERK} · <a href="{terug}categorie/">Alle categorieën</a> · <a href="{terug}gemeente/">Alle gemeenten</a> · kaartgegevens © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-bijdragers</div>
  </footer>
  <script>if ("serviceWorker" in navigator) navigator.serviceWorker.register("{terug}sw.js").catch(() => {{}});</script>
</body>
</html>
"""
    doel = ROOT / pad / "index.html"
    doel.parent.mkdir(parents=True, exist_ok=True)
    doel.write_text(doc)
    sitemap.append(url)


def lijst_html(lijst, terug, toon_plaats=True, toon_cat=False, max_n=None):
    items = []
    for p in lijst[:max_n] if max_n else lijst:
        extra = []
        if toon_cat:
            extra.append(f"{icoon(p['categorie'])} {e(enkelvoud(p['categorie']))}")
        if toon_plaats:
            extra.append(e(p.get("plaats")))
        items.append(f'<li><a href="{terug}plek/{p["slug"]}/">{e(p["naam"])}</a> <span class="zacht">{" · ".join(extra)}</span></li>')
    return '<ul class="plekkenlijst">' + "".join(items) + "</ul>"


def faq_html(vragen):
    blok = "".join(f"<details open><summary>{e(v)}</summary><p>{a}</p></details>" for v, a in vragen)
    return f'<section class="faq"><h2>Veelgestelde vragen</h2>{blok}</section>'


def faq_ld(vragen):
    return {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": v, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}}
            for v, a in vragen
        ],
    }


# ---------- Opbouwen ----------

for map_naam in ("plek", "categorie", "gemeente"):
    shutil.rmtree(ROOT / map_naam, ignore_errors=True)
sitemap = [f"{SITE}/"]

# Detailpagina per plek
for p in plekken:
    c = p["categorie"]
    terug = "../../"
    soort = enkelvoud(c)
    plaats = p.get("plaats") or ""
    land = p.get("land") or ""
    heeft_loc = p in met_locatie
    buren = sorted((q for q in met_locatie if q is not p), key=lambda q: afstand(p, q))[:8] if heeft_loc else []
    zelfde = sorted((q for q in per_cat[c] if q is not p and q in met_locatie), key=lambda q: afstand(p, q))[:6] if heeft_loc else per_cat[c][:6]
    beschr = (p.get("beschrijving") or "").strip()
    intro = f"{p['naam']} is een {soort} in {plaats}{f' ({land})' if land and land != 'België' else ''}."
    meta = f"{intro} {beschr}".strip()
    if len(meta) > 155:
        meta = meta[:152].rsplit(" ", 1)[0] + "…"
    feiten = [("Soort", f'<a href="{terug}categorie/{c}/">{icoon(c)} {e(label(c))}</a>')]
    feiten.append(("Adres", e(adres_tekst(p))))
    if plaats and plaats in gemeenten:
        feiten.append(("Gemeente", f'<a href="{terug}gemeente/{gemeente_slug[plaats]}/">Wat te doen in {e(plaats)}</a>'))
    if p.get("website"):
        feiten.append(("Website", f'<a href="{e(p["website"])}" rel="noopener" target="_blank">{e(re.sub(r"^https?://(www\\.)?", "", p["website"]).rstrip("/"))} ↗</a>'))
    if p.get("bezoekers"):
        feiten.append(("Bezoekers", e(bezoekers_tekst(p["bezoekers"]))))
    if heeft_loc:
        feiten.append(("Coördinaten", f'{p["lat"]:.5f}, {p["lng"]:.5f}'))
    feiten_html = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in feiten)

    knoppen = []
    if heeft_loc:
        knoppen.append(f'<a class="knop knop-primair" href="{terug}?plek={p["slug"]}">🗺️ Bekijk op de kaart</a>')
        knoppen.append(f'<a class="knop knop-omlijnd" href="https://www.google.com/maps/dir/?api=1&amp;destination={p["lat"]},{p["lng"]}" target="_blank" rel="noopener">🧭 Route plannen</a>')
    if p.get("website"):
        knoppen.append(f'<a class="knop knop-licht" href="{e(p["website"])}" target="_blank" rel="noopener">Website ↗</a>')

    kaartje = ""
    if heeft_loc:
        d = 0.006
        bbox = f'{p["lng"] - d},{p["lat"] - d / 1.6},{p["lng"] + d},{p["lat"] + d / 1.6}'
        kaartje = (f'<iframe class="minikaart" title="Kaart van {e(p["naam"])}" loading="lazy" '
                   f'src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&amp;layer=mapnik&amp;marker={p["lat"]},{p["lng"]}"></iframe>')

    vragen = [(f"Waar ligt {p['naam']}?", f"{e(p['naam'])} ligt in {e(adres_tekst(p))}.")]
    if beschr:
        vragen.append((f"Wat kan je doen bij {p['naam']}?", e(beschr)))
    if buren:
        vragen.append((f"Wat is er nog te doen in de buurt van {p['naam']}?",
                       "In de buurt liggen onder meer " + e(opsomming(f"{q['naam']} ({enkelvoud(q['categorie'])}, {km(afstand(p, q))})" for q in buren[:3])) + "."))

    buren_html = ""
    if buren:
        buren_html = '<section><h2>In de buurt</h2><ul class="plekkenlijst">' + "".join(
            f'<li><a href="{terug}plek/{q["slug"]}/">{e(q["naam"])}</a> <span class="zacht">{icoon(q["categorie"])} {e(enkelvoud(q["categorie"]))} · {e(q.get("plaats"))} · {km(afstand(p, q))}</span></li>'
            for q in buren) + "</ul></section>"
    zelfde_html = ""
    if zelfde:
        zelfde_html = (f'<section><h2>Meer {e(label(c).lower())} in de buurt</h2>' + lijst_html(zelfde, terug)
                       + f'<p><a href="{terug}categorie/{c}/">Alle {e(label(c).lower())} bekijken →</a></p></section>')

    plaats_ld = {
        "@context": "https://schema.org",
        "@type": [SOORT.get(c, ("", "TouristAttraction"))[1], "TouristAttraction"] if SOORT.get(c, ("", "TouristAttraction"))[1] != "TouristAttraction" else "TouristAttraction",
        "@id": f"{SITE}/plek/{p['slug']}/#plek",
        "name": p["naam"],
        "description": beschr or intro,
        "mainEntityOfPage": f"{SITE}/plek/{p['slug']}/",
        "address": {"@type": "PostalAddress", "addressLocality": plaats, "addressCountry": LAND_ISO.get(land, land)},
    }
    m = re.match(r"^(.*?),\s*(\d{4,5})\s+(.+)$", p.get("adres") or "")
    if m:
        plaats_ld["address"].update(streetAddress=m.group(1), postalCode=m.group(2), addressLocality=m.group(3))
    elif p.get("adres"):
        plaats_ld["address"]["streetAddress"] = p["adres"]
    if heeft_loc:
        plaats_ld["geo"] = {"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lng"]}
        plaats_ld["hasMap"] = f"https://www.openstreetmap.org/?mlat={p['lat']}&mlon={p['lng']}#map=17/{p['lat']}/{p['lng']}"
    if p.get("website"):
        plaats_ld["url"] = p["website"]
        plaats_ld["sameAs"] = [p["website"]]
    f, og_beeld = foto(p)
    if p.get("beeld"):
        plaats_ld["image"] = p["beeld"]
    elif f and f is FOTOS.get("plekken", {}).get(p["slug"]):
        plaats_ld["image"] = og_beeld
    foto_html = ""
    if f:
        src = f["src"] if f["src"].startswith("http") else terug + f["src"]
        srcset = f'srcset="{e(src)} 500w, {e(f["groot"])} 1280w" ' if f.get("groot") and f["groot"] != f["src"] else ""
        licentie = e(f["licentie"])
        if f.get("licentieUrl"):
            licentie = f'<a href="{e(f["licentieUrl"])}" target="_blank" rel="noopener license">{licentie}</a>'
        bron = f'<figcaption><a href="{e(f["bron"])}" target="_blank" rel="noopener">📷 {e(f["maker"])}</a> · {licentie} · Wikimedia Commons</figcaption>'
        foto_html = (f'<figure class="detail-foto"><img src="{e(src)}" alt="{e(p["naam"]) if f is FOTOS.get("plekken", {}).get(p["slug"]) else ""}" '
                     f'{srcset}sizes="(max-width: 900px) 100vw, 900px" referrerpolicy="no-referrer">{bron}</figure>')

    inhoud = f"""    <article class="detail">
      <div class="detail-kop">
        <span class="badge">{icoon(c)} {e(label(c))}</span>
        <h1>{e(p['naam'])}</h1>
        <p class="plaats">📍 {e(adres_tekst(p))}</p>
      </div>
      {foto_html}
      <p class="lead">{e(intro)} {e(beschr)}</p>
      <div class="acties">{''.join(knoppen)}</div>
      <div class="detail-raster">
        <dl class="feiten">{feiten_html}</dl>
        {kaartje}
      </div>
      {faq_html(vragen)}
      {buren_html}
      {zelfde_html}
    </article>"""
    kruimels = [("Home", ""), (label(c), f"categorie/{c}")]
    if plaats in cat_gemeente.get(c, []):
        kruimels.append((f"{label(c)} in {plaats}", f"categorie/{c}/{gemeente_slug[plaats]}"))
    kruimels.append((p["naam"], f"plek/{p['slug']}"))
    titel = f"{p['naam']} – {soort} in {plaats} | {MERK}" if plaats else f"{p['naam']} – {soort} | {MERK}"
    pagina(f"plek/{p['slug']}", titel, meta, inhoud, kruimels, [plaats_ld, faq_ld(vragen)], og_beeld)


def itemlist_ld(lijst, naam):
    return {
        "@context": "https://schema.org", "@type": "ItemList", "name": naam, "numberOfItems": len(lijst),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/plek/{p['slug']}/", "name": p["naam"]}
            for i, p in enumerate(lijst[:100])
        ],
    }


# Categoriepagina's
for c in cats_volgorde:
    lijst = per_cat[c]
    terug = "../../"
    n = len(lijst)
    top = [p["naam"] for p in lijst[:3]]
    gem_teller = defaultdict(int)
    for p in lijst:
        gem_teller[p.get("plaats")] += 1
    top_gem = sorted(gem_teller.items(), key=lambda x: -x[1])[:5]
    lab = label(c).lower()
    intro = (f"Op {MERK} vind je {n} {lab} in België en omgeving. "
             f"De populairste zijn {opsomming(top)}. De meeste liggen in {opsomming(g for g, _ in top_gem[:3] if g)}.")
    vragen = [
        (f"Wat is de populairste {enkelvoud(c)}?", f"Volgens bezoekersaantallen en populariteit op het web zijn {e(opsomming(top))} de populairste {e(lab)} op {MERK}."),
        (f"Hoeveel {lab} staan er op {MERK}?", f"Er staan {n} {e(lab)} op {MERK}, verspreid over {len(gem_teller)} gemeenten."),
        (f"Waar vind ik {lab} in mijn buurt?", f'Open de <a href="{terug}?cat={c}">kaart met {e(lab)}</a> en zoom in op je gemeente, of kies hieronder een gemeente.'),
    ]
    per_gem = "".join(
        f'<li><a href="{gemeente_slug[g]}/">{e(label(c))} in {e(g)}</a> <span class="zacht">({gem_teller[g]})</span></li>'
        for g in sorted(cat_gemeente.get(c, []), key=lambda g: (-gem_teller[g], g))
    )
    inhoud = f"""    <article>
      <h1>{icoon(c)} {e(label(c))} in België en omgeving</h1>
      <p class="lead">{e(intro)}</p>
      <div class="acties"><a class="knop knop-primair" href="{terug}?cat={c}">🗺️ Toon alle {e(lab)} op de kaart</a></div>
      {f'<section><h2>{e(label(c))} per gemeente</h2><ul class="kolommen">{per_gem}</ul></section>' if per_gem else ''}
      <section><h2>Alle {e(lab)}, populairste eerst</h2>{lijst_html(lijst, terug)}</section>
      {faq_html(vragen)}
    </article>"""
    pagina(f"categorie/{c}", f"{label(c)} in België – {n} adressen op kaart | {MERK}",
           f"{intro}"[:155], inhoud, [("Home", ""), (label(c), f"categorie/{c}")],
           [itemlist_ld(lijst, f"{label(c)} in België"), faq_ld(vragen)])

    # Categorie in een gemeente, bv. "Minigolf in Antwerpen"
    for g in cat_gemeente.get(c, []):
        sub = [p for p in lijst if p.get("plaats") == g]
        terug2 = "../../../"
        tekst = (f"In {g} vind je {len(sub)} {lab}: {opsomming(p['naam'] for p in sub[:5])}"
                 f"{' en meer' if len(sub) > 5 else ''}.")
        vragen = [(f"Waar kan je in {g} terecht voor {lab}?", e(tekst))]
        if g in gemeenten:
            vragen.append((f"Wat is er nog te doen in {g}?", f'Bekijk <a href="{terug2}gemeente/{gemeente_slug[g]}/">alle {len(per_gemeente[g])} leuke plekken in {e(g)}</a>.'))
        inhoud = f"""    <article>
      <h1>{icoon(c)} {e(label(c))} in {e(g)}</h1>
      <p class="lead">{e(tekst)}</p>
      <section>{lijst_html(sub, terug2, toon_plaats=False)}</section>
      {faq_html(vragen)}
      <p><a href="../">Alle {e(lab)} in België →</a></p>
    </article>"""
        pagina(f"categorie/{c}/{gemeente_slug[g]}", f"{label(c)} in {g} – {len(sub)} adressen | {MERK}", tekst[:155], inhoud,
               [("Home", ""), (label(c), f"categorie/{c}"), (f"{label(c)} in {g}", f"categorie/{c}/{gemeente_slug[g]}")],
               [itemlist_ld(sub, f"{label(c)} in {g}"), faq_ld(vragen)])

# Overzicht categorieën
inhoud = '    <article><h1>Alle categorieën</h1><p class="lead">Kies wat je wil doen. Elke categorie toont alle adressen, de populairste eerst.</p><ul class="kolommen">' + "".join(
    f'<li><a href="{c}/">{icoon(c)} {e(label(c))}</a> <span class="zacht">({len(per_cat[c])})</span></li>' for c in cats_volgorde) + "</ul></article>"
pagina("categorie", f"Alle categorieën – wat te doen in België | {MERK}", "Pretparken, musea, minigolf, escape rooms, zwembaden en nog veel meer: alle categorieën vrije tijd op een rij.",
       inhoud, [("Home", ""), ("Categorieën", "categorie")])

# Gemeentepagina's
for g in gemeenten:
    lijst = per_gemeente[g]
    terug = "../../"
    groepen = defaultdict(list)
    for p in lijst:
        groepen[p["categorie"]].append(p)
    soorten = sorted(groepen, key=lambda c: -len(groepen[c]))
    intro = (f"In {g} zijn er {len(lijst)} leuke plekken om naartoe te gaan, waaronder "
             f"{opsomming(f'{len(groepen[c])} {label(c).lower() if len(groepen[c]) > 1 else enkelvoud(c)}' for c in soorten[:4])}. "
             f"Populair zijn {opsomming(p['naam'] for p in lijst[:3])}.")
    vragen = [
        (f"Wat te doen in {g}?", e(intro)),
        (f"Wat zijn de populairste uitstappen in {g}?", e(opsomming(f"{p['naam']} ({enkelvoud(p['categorie'])})" for p in lijst[:5])) + "."),
    ]
    secties = "".join(
        f'<section><h2>{icoon(c)} {e(label(c))} <span class="zacht">({len(groepen[c])})</span></h2>{lijst_html(groepen[c], terug, toon_plaats=False)}</section>'
        for c in soorten)
    inhoud = f"""    <article>
      <h1>Wat te doen in {e(g)}?</h1>
      <p class="lead">{e(intro)}</p>
      <div class="acties"><a class="knop knop-primair" href="{terug}?q={quote(g)}">🗺️ Bekijk {e(g)} op de kaart</a></div>
      {secties}
      {faq_html(vragen)}
    </article>"""
    pagina(f"gemeente/{gemeente_slug[g]}", f"Wat te doen in {g}? {len(lijst)} leuke plekken | {MERK}", intro[:155], inhoud,
           [("Home", ""), ("Gemeenten", "gemeente"), (g, f"gemeente/{gemeente_slug[g]}")],
           [itemlist_ld(lijst, f"Wat te doen in {g}"), faq_ld(vragen)])

inhoud = '    <article><h1>Wat te doen per gemeente</h1><p class="lead">Alle gemeenten met minstens ' + str(MIN_GEMEENTE) + ' leuke plekken.</p><ul class="kolommen">' + "".join(
    f'<li><a href="{gemeente_slug[g]}/">{e(g)}</a> <span class="zacht">({len(per_gemeente[g])})</span></li>' for g in sorted(gemeenten, key=lambda x: x.lower())) + "</ul></article>"
pagina("gemeente", f"Wat te doen per gemeente | {MERK}", "Zoek leuke uitstappen en activiteiten per gemeente in België.", inhoud,
       [("Home", ""), ("Gemeenten", "gemeente")])


# ---------- Startpagina: vaste links en meta-tags ----------

def vervang(tekst, naam, nieuw):
    patroon = re.compile(rf"(<!-- seo:{naam} -->).*?(<!-- /seo:{naam} -->)", re.S)
    if not patroon.search(tekst):
        raise SystemExit(f"Markering seo:{naam} ontbreekt in index.html")
    return patroon.sub(lambda m: m.group(1) + nieuw + m.group(2), tekst)


omschrijving = (f"Zoek leuke dingen om te doen: {len(plekken)} pretparken, musea, dierentuinen, minigolf, escape rooms, "
                "zwembaden en meer in België en omgeving, op lijst en op kaart.")
kop = f"""
  <meta name="description" content="{e(omschrijving)}">
  <link rel="canonical" href="{SITE}/">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{MERK}">
  <meta property="og:locale" content="nl_BE">
  <meta property="og:title" content="waar.naartoe.be – leuke dingen om te doen">
  <meta property="og:description" content="{e(omschrijving)}">
  <meta property="og:url" content="{SITE}/">
  <meta property="og:image" content="{SITE}/icons/og.png">
  <meta name="twitter:card" content="summary_large_image">
  {ld({"@context": "https://schema.org", "@type": "WebSite", "name": MERK, "url": f"{SITE}/", "inLanguage": "nl-BE",
       "description": omschrijving,
       "potentialAction": {"@type": "SearchAction", "target": {"@type": "EntryPoint", "urlTemplate": f"{SITE}/?q={{zoekterm}}"}, "query-input": "required name=zoekterm"}})}
  """
links = f"""
  <section class="wrap ontdek" aria-labelledby="ontdek-titel">
    <h2 id="ontdek-titel">Ontdek per categorie</h2>
    <ul class="kolommen">{"".join(f'<li><a href="categorie/{c}/">{icoon(c)} {e(label(c))}</a> <span class="zacht">({len(per_cat[c])})</span></li>' for c in cats_volgorde)}</ul>
    <h2>Wat te doen in ...</h2>
    <ul class="kolommen">{"".join(f'<li><a href="gemeente/{gemeente_slug[g]}/">{e(g)}</a></li>' for g in gemeenten[:40])}</ul>
    <p><a href="gemeente/">Alle gemeenten →</a></p>
  </section>
  """
index = (ROOT / "index.html").read_text()
index = vervang(index, "kop", kop)
index = vervang(index, "links", links)
(ROOT / "index.html").write_text(index)


# ---------- sitemap.xml, robots.txt, llms.txt ----------

(ROOT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"  <url><loc>{e(u)}</loc><lastmod>{VANDAAG}</lastmod></url>\n" for u in sitemap)
    + "</urlset>\n"
)
(ROOT / "robots.txt").write_text(
    "# Iedereen welkom, ook AI-zoekmachines (GPTBot, ClaudeBot, PerplexityBot, Google-Extended, ...)\n"
    "User-agent: *\nAllow: /\n\n"
    f"Sitemap: {SITE}/sitemap.xml\n"
)
llms = [
    f"# {MERK}",
    "",
    f"> Gids voor vrije tijd in België en omgeving: {len(plekken)} plekken (pretparken, musea, dierentuinen, minigolf, "
    "escape rooms, zwembaden, speelterreinen en meer), met adres, coördinaten, website en een korte beschrijving. "
    "Evenementen komen live uit de UiTdatabank.",
    "",
    "Elke plek heeft een eigen pagina onder /plek/<naam>/ met adres, coördinaten, website en plekken in de buurt. "
    "Per categorie en per gemeente zijn er overzichtspagina's. De volledige lijst staat als JSON in /data/plekken.json "
    "(velden: naam, categorie, plaats, land, lat, lng, adres, website, beschrijving, bezoekers of populariteit). "
    "Bronnen: OpenStreetMap, websites van gemeenten, open data van de stad Antwerpen en eigen opzoekwerk.",
    "",
    "## Categorieën",
    "",
] + [f"- [{label(c)}]({SITE}/categorie/{c}/): {len(per_cat[c])} adressen" for c in cats_volgorde] + [
    "",
    "## Gemeenten",
    "",
] + [f"- [Wat te doen in {g}]({SITE}/gemeente/{gemeente_slug[g]}/): {len(per_gemeente[g])} plekken" for g in gemeenten[:60]] + [
    "",
    "## Data",
    "",
    f"- [Alle plekken als JSON]({SITE}/data/plekken.json)",
    f"- [Sitemap]({SITE}/sitemap.xml)",
    "",
]
(ROOT / "llms.txt").write_text("\n".join(llms))

print(f"{len(sitemap)} pagina's gemaakt voor {SITE}: {len(plekken)} plekken, {len(cats_volgorde)} categorieën, "
      f"{sum(len(v) for v in cat_gemeente.values())} categorie-gemeente, {len(gemeenten)} gemeenten")
