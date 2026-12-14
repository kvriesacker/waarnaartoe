#!/usr/bin/env python3
"""Zoekt vrij gelicentieerde foto's voor de plekken van waar.naartoe.be.

Draait in GitHub Actions (zie .github/workflows/fotos.yml), omdat Wikidata en
Wikimedia Commons daar bereikbaar zijn.

Werkwijze per plek in data/plekken.json:
  1. Wikidata-item zoeken: eerst via de OSM-tag `wikidata` (tools/osm/output),
     anders via de Wikidata-items in de buurt waarvan de naam overeenkomt.
  2. Foto nemen: OSM-tag `wikimedia_commons`/`image` (als het een Commons-bestand is),
     anders de afbeelding (P18) van het Wikidata-item.
  3. Op Commons de licentie en maker opvragen. Enkel CC0, publiek domein, CC BY en
     CC BY-SA worden gebruikt (geen NC/ND).

Daarnaast een sfeerbeeld per categorie: de bestanden in tools/fotos/categorieen.json
worden (verkleind) in img/categorie/<categorie>.jpg gezet, met maker en licentie.

Resultaat: data/fotos.json
  {"plekken":    {slug: foto, ...},
   "categorieen": {categorie: foto, ...}}
  foto = {"src": klein beeld, "groot": groot beeld, "maker", "licentie", "licentieUrl", "bron": Commons-pagina}

Gebruik:
  python3 tools/fotos/haal_fotos.py               # alles (Wikidata-koppelingen uit de cache)
  python3 tools/fotos/haal_fotos.py --vernieuw    # ook de Wikidata-koppelingen opnieuw zoeken
  python3 tools/fotos/haal_fotos.py --kandidaten  # per categorie zoekresultaten van Commons
                                                  # downloaden naar tools/fotos/kandidaten/ om te kiezen
"""
import difflib
import glob
import html
import io
import json
import math
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UA = "WaarNaartoeFotos/1.1 (bouwstap van een statische site; max 1 verzoek per seconde)"
WD_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
KLEIN = 500    # standaard thumbnailbreedtes van Wikimedia
GROOT = 1280
CAT_BREEDTE = 960

# Woorden die alleen niets zeggen: een plek die zo heet, koppelen we niet aan Wikidata.
ALGEMEEN = {"speeltuin", "speelterrein", "speelbos", "speelplein", "park", "museum", "theater", "cinema",
            "zwembad", "sauna", "minigolf", "bowling", "kasteel", "kinderboerderij", "golf", "klimhal",
            "speelzone", "speelplaats", "playground", "speeltuintje", "hondenweide", "skatepark", "sportpark"}


_vorige = [0.0]
PAUZE = 1.0  # seconden tussen verzoeken: Wikimedia beperkt anonieme bots streng


def get(url, params=None, pogingen=6, ruw=False):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(pogingen):
        wacht = _vorige[0] + PAUZE - time.time()
        if wacht > 0:
            time.sleep(wacht)
        _vorige[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not ruw:
                data = json.loads(data)
                if isinstance(data, dict) and data.get("error", {}).get("code") == "maxlag":
                    raise RuntimeError("maxlag")
            return data
        except Exception as fout:  # noqa: BLE001
            if i == pogingen - 1:
                print("  mislukt:", url[:150], fout, file=sys.stderr)
                return None
            na = 5 * (i + 1)
            if getattr(fout, "code", None) == 429:
                try:
                    na = max(na, int(fout.headers.get("Retry-After", 0)))
                except (TypeError, ValueError):
                    pass
                na = min(max(na, 30), 300)
            time.sleep(na)


def api(basis, **params):
    params.update(format="json", formatversion=2, maxlag=5)
    return get(basis, params)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(w for w in s.split() if w not in {"de", "het", "the", "le", "la", "les", "van", "vzw", "bv", "nv"})


def lijkt(a, b, plaats=""):
    """Komen twee namen overeen? Een naam die gewoon de gemeente is, telt niet."""
    a, b = norm(a), norm(b)
    if not a or not b or norm(plaats) in (a, b):
        return False
    if a == b:
        return a not in ALGEMEEN
    if difflib.SequenceMatcher(None, a, b).ratio() >= 0.85:
        return True
    kort, lang = sorted([a.split(), b.split()], key=len)
    betekenis = [w for w in kort if w not in ALGEMEEN and len(w) >= 4]
    return bool(betekenis) and 2 * len(kort) >= len(lang) and all(w in lang for w in kort)


def afstand_m(a, b):
    la1, lo1, la2, lo2 = map(math.radians, [a[0], a[1], b[0], b[1]])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(h))


def commons_bestand(waarde):
    """Haalt 'File:...' uit een OSM-tag of URL, of None."""
    if not waarde:
        return None
    waarde = urllib.parse.unquote(waarde.split(";")[0].strip())
    m = re.search(r"(?:File|Bestand|Image):([^?#]+)", waarde, re.I)
    if m:
        return "File:" + m.group(1).replace("_", " ").strip()
    m = re.search(r"upload\.wikimedia\.org/wikipedia/commons/(?:thumb/)?\w/\w\w/([^/?#]+)", waarde)
    if m:
        return "File:" + m.group(1).replace("_", " ")
    return None


def schoon(htmltekst, max_len=80):
    t = html.unescape(re.sub(r"<[^>]+>", " ", htmltekst or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= max_len else t[:max_len - 1].rstrip() + "…"


VRIJ = re.compile(r"^(cc0|public domain|pd\b|pd-|cc[ -]by(-sa)?[ -]\d|cc[ -]by(-sa)?$|attribution)", re.I)


def foto_info(titels, breedte=KLEIN):
    """Commons-gegevens voor een lijst bestandsnamen -> {titel: foto}."""
    uit = {}
    titels = sorted(set(titels))
    for i in range(0, len(titels), 40):
        r = api(COMMONS_API, action="query", prop="imageinfo", titles="|".join(titels[i:i + 40]),
                iiprop="url|size|mime|extmetadata", iiurlwidth=breedte,
                iiextmetadatafilter="Artist|Credit|LicenseShortName|LicenseUrl|UsageTerms|AttributionRequired")
        if not r:
            continue
        normaal = {n["to"]: n["from"] for n in r.get("query", {}).get("normalized", [])}
        for pagina in r.get("query", {}).get("pages", []):
            info = (pagina.get("imageinfo") or [None])[0]
            if not info or info.get("mime") not in ("image/jpeg", "image/png", "image/webp", "image/tiff"):
                continue
            meta = {k: (v or {}).get("value", "") for k, v in (info.get("extmetadata") or {}).items()}
            licentie = schoon(meta.get("LicenseShortName"), 40)
            if not VRIJ.match(licentie) or re.search(r"\b(nc|nd)\b", licentie, re.I):
                continue
            klein = info.get("thumburl") or info["url"]
            groot = info["url"]
            if info.get("width", 0) > GROOT and f"/{breedte}px-" in klein:
                groot = klein.replace(f"/{breedte}px-", f"/{GROOT}px-")
            if info.get("mime") == "image/tiff":
                if f"/{breedte}px-" not in klein:
                    continue
                groot = klein if info.get("width", 0) <= GROOT else klein.replace(f"/{breedte}px-", f"/{GROOT}px-")
            maker = schoon(meta.get("Artist"), 60) or schoon(meta.get("Credit"), 60) or "onbekend"
            titel = pagina["title"]
            uit[normaal.get(titel, titel)] = uit[titel] = {
                "src": klein, "groot": groot, "breedte": info.get("thumbwidth") or info.get("width"),
                "hoogte": info.get("thumbheight") or info.get("height"),
                "maker": maker, "licentie": licentie, "licentieUrl": meta.get("LicenseUrl", ""),
                "bron": info.get("descriptionurl", ""),
            }
    return uit


def wikidata_entiteiten(qids):
    uit = {}
    qids = sorted(set(qids))
    for i in range(0, len(qids), 50):
        r = api(WD_API, action="wbgetentities", ids="|".join(qids[i:i + 50]), props="labels|aliases|claims", languages="nl|fr|en|de")
        for qid, ent in ((r or {}).get("entities") or {}).items():
            if "missing" in ent:
                continue
            namen = [l["value"] for l in ent.get("labels", {}).values()]
            namen += [a["value"] for lijst in ent.get("aliases", {}).values() for a in lijst]
            beelden = [c["mainsnak"].get("datavalue", {}).get("value") for c in ent.get("claims", {}).get("P18", [])
                       if c.get("rank") != "deprecated"]
            beelden = ["File:" + b for b in beelden if b]
            uit[qid] = {"namen": namen, "beelden": beelden}
    return uit


def osm_index():
    rijen = []
    for f in glob.glob(str(ROOT / "tools/osm/output/*.json")):
        for o in json.load(open(f)):
            if o.get("wikidata") or o.get("wikimedia_commons") or o.get("image"):
                rijen.append(o)
    return rijen


def plekfotos(plekken):
    osm = osm_index()
    print(f"{len(osm)} OSM-objecten met wikidata- of fototag")
    kandidaat = {}  # slug -> {"qid": ..., "bestand": ...}
    for p in plekken:
        if not p.get("lat"):
            continue
        beste = None
        for o in osm:
            d = afstand_m((p["lat"], p["lng"]), (o["lat"], o["lng"]))
            if d < 400 and lijkt(p["naam"], o["naam"], p.get("plaats")) and (beste is None or d < beste[0]):
                beste = (d, o)
        if beste:
            o = beste[1]
            kandidaat[p["slug"]] = {"qid": (o.get("wikidata") or "").split(";")[0].strip() or None,
                                    "bestand": commons_bestand(o.get("wikimedia_commons")) or commons_bestand(o.get("image"))}
    print(f"{len(kandidaat)} plekken gekoppeld via OSM")

    # Plekken zonder Wikidata-item: zoek items in de buurt met dezelfde naam.
    # Het resultaat (ook "niets gevonden") wordt bewaard in tools/fotos/koppelingen.json,
    # zodat volgende runs enkel nieuwe plekken opzoeken. --vernieuw zoekt alles opnieuw.
    koppel_pad = ROOT / "tools/fotos/koppelingen.json"
    koppelingen = {} if "--vernieuw" in sys.argv or not koppel_pad.exists() else json.loads(koppel_pad.read_text())
    zoeken = [p for p in plekken if p.get("lat") and not (kandidaat.get(p["slug"]) or {}).get("qid")
              and not (kandidaat.get(p["slug"]) or {}).get("bestand") and norm(p["naam"]) not in ALGEMEEN]
    nieuw = [p for p in zoeken if p["slug"] not in koppelingen]
    print(f"{len(zoeken)} plekken zonder OSM-koppeling, waarvan {len(nieuw)} nog niet opgezocht")
    # Tijdslimiet per run: wat niet lukt, blijft over voor de volgende run (zie tools/fotos/nog-te-doen.md).
    budget = time.time() + 60 * float(next((a.split("=")[1] for a in sys.argv if a.startswith("--minuten=")), 40))
    buren, mislukt = {}, set()
    for n, p in enumerate(nieuw):
        if time.time() > budget:
            mislukt.update(q["slug"] for q in nieuw[n:])
            print(f"  tijdslimiet: {len(nieuw) - n} plekken voor een volgende run")
            break
        r = api(WD_API, action="query", list="geosearch", gscoord=f"{p['lat']}|{p['lng']}", gsradius=500, gslimit=25)
        if r is None:
            mislukt.add(p["slug"])
        buren[p["slug"]] = [(g["title"], g["dist"]) for g in ((r or {}).get("query") or {}).get("geosearch", [])]
        if n % 100 == 0:
            print(f"  geosearch {n}/{len(nieuw)}", flush=True)
    ents = wikidata_entiteiten({q for lijst in buren.values() for q, _ in lijst})
    for p in nieuw:
        if p["slug"] in mislukt:
            continue
        koppelingen[p["slug"]] = ""
        for qid, dist in sorted(buren.get(p["slug"], []), key=lambda x: x[1]):
            ent = ents.get(qid)
            if ent and ent["beelden"] and any(lijkt(p["naam"], naam, p.get("plaats")) for naam in ent["namen"]):
                koppelingen[p["slug"]] = qid
                break
    koppel_pad.write_text(json.dumps(dict(sorted(koppelingen.items())), indent=0) + "\n")
    open_ = [p for p in zoeken if p["slug"] not in koppelingen]
    (ROOT / "tools/fotos/nog-te-doen.md").write_text(
        "# Foto's: nog op te zoeken\n\nPlekken waarvoor nog niet op Wikidata gezocht is (tijdslimiet of fout). "
        "De workflow `fotos.yml` gaat er bij de volgende run mee verder.\n\n"
        f"Aantal: {len(open_)}\n\n" + "".join(f"- {p['slug']}\n" for p in open_))
    erbij = 0
    for p in zoeken:
        if koppelingen.get(p["slug"]):
            kandidaat[p["slug"]] = {"qid": koppelingen[p["slug"]], "bestand": None}
            erbij += 1
    print(f"{erbij} plekken gekoppeld via Wikidata-geosearch")

    # Afbeelding van het Wikidata-item als OSM er geen gaf.
    nodig = {k["qid"] for k in kandidaat.values() if k["qid"] and not k["bestand"]} - {q for q, e in ents.items() if e["beelden"]}
    ents.update(wikidata_entiteiten(nodig))
    for k in kandidaat.values():
        if not k["bestand"] and k["qid"] and ents.get(k["qid"], {}).get("beelden"):
            k["bestand"] = ents[k["qid"]]["beelden"][0]

    info = foto_info([k["bestand"] for k in kandidaat.values() if k["bestand"]])
    uit = {}
    for slug, k in sorted(kandidaat.items()):
        f = info.get(k["bestand"] or "")
        if f:
            uit[slug] = dict(f, **({"wikidata": k["qid"]} if k["qid"] else {}))
    print(f"{len(uit)} plekken met een vrije foto")
    return uit


def categoriefotos():
    keuze = json.loads((ROOT / "tools/fotos/categorieen.json").read_text())
    keuze = {c: f for c, f in keuze.items() if not c.startswith("_") and f}
    info = foto_info(list(keuze.values()), breedte=CAT_BREEDTE)
    uit = {}
    map_ = ROOT / "img/categorie"
    map_.mkdir(parents=True, exist_ok=True)
    for cat, bestand in sorted(keuze.items()):
        f = info.get(bestand)
        if not f:
            print("  geen vrije foto:", cat, bestand, file=sys.stderr)
            continue
        doel = map_ / f"{cat}.jpg"
        bron_url = f["src"]
        if not doel.exists() or json.loads((map_ / ".bronnen.json").read_text() if (map_ / ".bronnen.json").exists() else "{}").get(cat) != bron_url:
            data = get(bron_url, ruw=True)
            if not data:
                continue
            doel.write_bytes(verklein(data))
        uit[cat] = {"src": f"img/categorie/{cat}.jpg", "maker": f["maker"], "licentie": f["licentie"],
                    "licentieUrl": f["licentieUrl"], "bron": f["bron"], "commons": bron_url}
    (map_ / ".bronnen.json").write_text(json.dumps({c: f["commons"] for c, f in uit.items()}, indent=1))
    for f in uit.values():
        f.pop("commons")
    print(f"{len(uit)} categoriebeelden")
    return uit


def verklein(data):
    """Bijsnijden naar 16:9 (800x450) en als compacte JPEG bewaren."""
    try:
        from PIL import Image
    except ImportError:
        return data
    im = Image.open(io.BytesIO(data)).convert("RGB")
    b, h = im.size
    doel = 16 / 9
    if b / h > doel:
        nb = int(h * doel)
        im = im.crop(((b - nb) // 2, 0, (b - nb) // 2 + nb, h))
    else:
        nh = int(b / doel)
        im = im.crop((0, (h - nh) // 2, b, (h - nh) // 2 + nh))
    im = im.resize((800, 450), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=72, optimize=True, progressive=True)
    return buf.getvalue()


ZOEKTERMEN = {
    "pretpark": "roller coaster amusement park Belgium", "vakantiepark": "holiday park bungalows Netherlands",
    "museum": "museum interior gallery Belgium", "dierentuin": "zoo animals Antwerp", "zwemparadijs": "water park slides indoor",
    "indoorski": "indoor ski slope", "karting": "karting track race", "cinema": "cinema auditorium seats",
    "indoorfun": "indoor trampoline climbing fun", "bowling": "bowling alley lanes", "lasergame": "laser tag arena",
    "escaperoom": "escape room", "trampolinepark": "trampoline park", "klimhal": "climbing gym bouldering",
    "minigolf": "miniature golf course", "golf": "golf course green Belgium", "sauna": "sauna wellness",
    "ijsbaan": "ice skating rink", "kasteel": "castle Belgium", "theater": "theatre auditorium stage",
    "natuur": "nature reserve Kalmthoutse Heide", "speeltuin": "indoor playground children", "kinderboerderij": "petting zoo goats",
    "avonturenpark": "high ropes course adventure park", "paintball": "paintball field", "zwembad": "swimming pool indoor public",
    "speelbos": "playground children Belgium", "erfgoed": "heritage Belgium monument", "uitstap": "cycling path Flanders",
    "domein": "recreation area lake Belgium", "evenement": "festival crowd stage",
}


def kandidaten():
    """Per categorie de eerste zoekresultaten op Commons downloaden, om een sfeerbeeld te kiezen."""
    map_ = ROOT / "tools/fotos/kandidaten"
    map_.mkdir(parents=True, exist_ok=True)
    overzicht = {}
    for cat, term in ZOEKTERMEN.items():
        r = api(COMMONS_API, action="query", list="search", srnamespace=6, srlimit=30,
                srsearch=f"{term} filetype:bitmap")
        titels = [s["title"] for s in ((r or {}).get("query") or {}).get("search", [])]
        info = foto_info(titels, breedte=330)
        goed = [t for t in titels if t in info and (info[t]["breedte"] or 0) > (info[t]["hoogte"] or 1)][:8]
        overzicht[cat] = []
        for i, t in enumerate(goed):
            data = get(info[t]["src"], ruw=True)
            if data:
                (map_ / f"{cat}-{i}.jpg").write_bytes(data)
                overzicht[cat].append({"nr": i, "bestand": t, "licentie": info[t]["licentie"], "maker": info[t]["maker"]})
        print(cat, len(overzicht[cat]))
    (map_ / "overzicht.json").write_text(json.dumps(overzicht, ensure_ascii=False, indent=1))


def main():
    if "--kandidaten" in sys.argv:
        kandidaten()
        return
    plekken = json.loads((ROOT / "data/plekken.json").read_text())
    pad = ROOT / "data/fotos.json"
    oud = json.loads(pad.read_text()) if pad.exists() else {}
    nieuw = {"plekken": plekfotos(plekken), "categorieen": categoriefotos()}
    # Als Wikimedia (tijdelijk) onbereikbaar is, de vorige resultaten niet weggooien.
    if len(nieuw["plekken"]) < 0.5 * len(oud.get("plekken", {})):
        print("Veel minder foto's dan vorige keer; vorige plekfoto's behouden.", file=sys.stderr)
        nieuw["plekken"] = oud["plekken"]
    if not nieuw["categorieen"] and oud.get("categorieen"):
        nieuw["categorieen"] = oud["categorieen"]
    for f in nieuw["plekken"].values():
        f.pop("breedte", None), f.pop("hoogte", None)
    pad.write_text(json.dumps(nieuw, ensure_ascii=False, indent=0, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
