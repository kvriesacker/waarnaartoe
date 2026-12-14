"""Haalt vrijetijdsplekken in België op uit OpenStreetMap via Overpass.

Draait in GitHub Actions (zie .github/workflows/osm.yml) en schrijft
tools/osm/output/<categorie>.json met naam, coördinaten, adres en website.
"""
import json, os, time, urllib.parse, urllib.request

SERVERS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter"]
CATEGORIEEN = {
    "minigolf": ['nwr[leisure=miniature_golf]'],
    "bowling": ['nwr[leisure=bowling_alley]'],
    "escaperoom": ['nwr[leisure=escape_game]'],
    "lasergame": ['nwr[sport=laser_tag]', 'nwr[leisure=laser_tag]'],
    "trampolinepark": ['nwr[leisure=trampoline_park]', 'nwr[sport=trampoline][leisure=sports_centre]'],
    "klimhal": ['nwr[sport~"climbing|bouldering"][leisure=sports_centre]'],
    "sauna": ['nwr[leisure=sauna]', 'nwr[amenity=public_bath]'],
    "ijsbaan": ['nwr[leisure=ice_rink]'],
    "golf": ['nwr[leisure=golf_course]'],
    "theater": ['nwr[amenity=theatre]'],
    "cinema": ['nwr[amenity=cinema]'],
    "dierentuin": ['nwr[tourism=zoo]'],
    "zwemparadijs": ['nwr[leisure=water_park]'],
    "pretpark": ['nwr[tourism=theme_park]'],
    "museum": ['nwr[tourism=museum]'],
    "karting": ['nwr[sport=karting]'],
    "paintball": ['nwr[sport=paintball]'],
    "speeltuin": ['nwr[leisure=indoor_play]', 'nwr[leisure=playground][indoor=yes]'],
    "kinderboerderij": ['nwr[zoo=petting_zoo]'],
    "kasteel": ['nwr[historic=castle][tourism]'],
    "uitkijkpunt": ['nwr[tourism=viewpoint][wikidata]'],
    "avonturenpark": ['nwr[leisure=high_ropes_course]', 'nwr[sport=high_ropes]'],
    "manege": ['nwr[leisure=horse_riding][name]'],
}

def overpass(query):
    data = urllib.parse.urlencode({"data": query}).encode()
    for poging in range(6):
        url = SERVERS[poging % len(SERVERS)]
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "waarnaartoe/1.0 (github.com/kvriesacker/waarnaartoe)"})
            return json.load(urllib.request.urlopen(req, timeout=300))["elements"]
        except Exception as e:
            print("  fout bij", url, e)
            time.sleep(20)
    raise RuntimeError("Overpass niet bereikbaar")

def adres(t):
    straat = " ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x)
    gemeente = " ".join(x for x in [t.get("addr:postcode"), t.get("addr:city")] if x)
    return ", ".join(x for x in [straat, gemeente] if x)

os.makedirs("tools/osm/output", exist_ok=True)
for cat, filters in CATEGORIEEN.items():
    q = '[out:json][timeout:240];area["ISO3166-1"="BE"][admin_level=2]->.be;(' + "".join(f"{f}[name](area.be);" for f in filters) + ");out center tags;"
    print(cat)
    els = overpass(q)
    rijen = []
    for e in els:
        t = e.get("tags", {})
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lng = e.get("lon") or e.get("center", {}).get("lon")
        if lat is None: continue
        rijen.append({"naam": t["name"], "lat": round(lat, 5), "lng": round(lng, 5), "adres": adres(t),
                      "website": t.get("website") or t.get("contact:website") or "", "wikidata": t.get("wikidata", ""),
                      "osm": f"{e['type']}/{e['id']}"})
    json.dump(rijen, open(f"tools/osm/output/{cat}.json", "w"), ensure_ascii=False, indent=0)
    print(" ", len(rijen))
    time.sleep(5)
