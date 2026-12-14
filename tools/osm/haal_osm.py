"""Haalt vrijetijdsplekken in België op uit OpenStreetMap.

Draait in GitHub Actions (zie .github/workflows/osm.yml): de workflow downloadt
de Belgische OSM-extract van Geofabrik, filtert ze met osmium naar
tools/osm/filtered.geojsonseq, en dit script deelt de plekken op per categorie
in tools/osm/output/<categorie>.json (naam, coördinaten, adres, website).
"""
import json, os, re

# categorie -> lijst van voorwaarden; elke voorwaarde is {tag: regex}
CATEGORIEEN = {
    "minigolf": [{"leisure": "miniature_golf"}],
    "bowling": [{"leisure": "bowling_alley"}],
    "escaperoom": [{"leisure": "escape_game"}],
    "lasergame": [{"sport": "laser_tag"}, {"leisure": "laser_tag"}],
    "trampolinepark": [{"leisure": "trampoline_park"}, {"sport": "trampoline", "leisure": "sports_centre"}],
    "klimhal": [{"sport": "climbing|bouldering", "leisure": "sports_centre"}],
    "sauna": [{"leisure": "sauna"}, {"amenity": "public_bath"}],
    "ijsbaan": [{"leisure": "ice_rink"}],
    "golf": [{"leisure": "golf_course"}],
    "theater": [{"amenity": "theatre"}],
    "cinema": [{"amenity": "cinema"}],
    "dierentuin": [{"tourism": "zoo"}],
    "zwemparadijs": [{"leisure": "water_park"}],
    "pretpark": [{"tourism": "theme_park"}],
    "museum": [{"tourism": "museum"}],
    "karting": [{"sport": "karting"}],
    "paintball": [{"sport": "paintball"}],
    "speeltuin": [{"leisure": "indoor_play"}, {"leisure": "playground", "indoor": "yes"}],
    "kinderboerderij": [{"zoo": "petting_zoo"}],
    "kasteel": [{"historic": "castle", "tourism": ".+"}],
    "avonturenpark": [{"leisure": "high_ropes_course"}, {"sport": "high_ropes"}],
    "manege": [{"leisure": "horse_riding"}],
}

def past(tags, voorwaarde):
    return all(re.fullmatch(v, tags.get(k, "")) for k, v in voorwaarde.items())

def midden(geom):
    t = geom["type"]
    c = geom["coordinates"]
    if t == "Point":
        return c
    pts = []
    def verzamel(x):
        if isinstance(x[0], (int, float)): pts.append(x)
        else:
            for y in x: verzamel(y)
    verzamel(c)
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]

def adres(t):
    straat = " ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x)
    gemeente = " ".join(x for x in [t.get("addr:postcode"), t.get("addr:city")] if x)
    return ", ".join(x for x in [straat, gemeente] if x)

uit = {c: {} for c in CATEGORIEEN}
with open("tools/osm/filtered.geojsonseq") as f:
    for lijn in f:
        lijn = lijn.strip().lstrip("\x1e")
        if not lijn: continue
        ft = json.loads(lijn)
        t = ft.get("properties", {})
        if not t.get("name") or not ft.get("geometry"): continue
        for cat, vw in CATEGORIEEN.items():
            if any(past(t, v) for v in vw):
                lng, lat = midden(ft["geometry"])
                sleutel = (t["name"], round(lat, 3), round(lng, 3))
                uit[cat][sleutel] = {"naam": t["name"], "lat": round(lat, 5), "lng": round(lng, 5), "adres": adres(t),
                                     "website": t.get("website") or t.get("contact:website") or "",
                                     "wikidata": t.get("wikidata", ""),
                                     **{k: t[k] for k in ("wikimedia_commons", "image") if t.get(k)},
                                     "osm": t.get("@type", "") + "/" + str(t.get("@id", ""))}
os.makedirs("tools/osm/output", exist_ok=True)
for cat, rijen in uit.items():
    json.dump(list(rijen.values()), open(f"tools/osm/output/{cat}.json", "w"), ensure_ascii=False, indent=0)
    print(cat, len(rijen))
