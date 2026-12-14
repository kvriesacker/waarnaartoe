// Evenementen (kerstmarkten, festivals, concerten…) live uit de UiTdatabank Search API van publiq.
// Docs: https://docs.publiq.be/docs/uitdatabank/search-api/introduction
//
// De client id is bedoeld om publiek in de browser te staan ("client identification"),
// dus hij mag gewoon hier in de code. Aanvragen via https://platform.publiq.be.
// Testomgeving: https://search-test.uitdatabank.be (testdata, geen echte evenementen)
// Productie:    https://search.uitdatabank.be
const UITDATABANK = {
  clientId: "",
  server: "https://search.uitdatabank.be",
};

const EVENEMENT_SUGGESTIES = [
  ["🎄", "Kerstmarkt"],
  ["🎆", "Festival"],
  ["🎵", "Concert"],
  ["🛍️", "Rommelmarkt"],
  ["⛸️", "Schaatsen"],
  ["🚶", "Wandeling"],
];

const WANNEER = {
  "": "Alle datums",
  vandaag: "Vandaag",
  morgen: "Morgen",
  weekend: "Dit weekend",
  week: "Komende 7 dagen",
  maand: "Komende 30 dagen",
  datum: "Kies een datum…",
};

const evenementenActief = () => Boolean(UITDATABANK.clientId);

// ISO-8601 met de lokale tijdzone, bv. 2026-12-14T00:00:00+01:00
function isoLokaal(d) {
  const p = (n) => String(Math.abs(n)).padStart(2, "0");
  const off = -d.getTimezoneOffset();
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}` +
    `${off >= 0 ? "+" : "-"}${p(Math.trunc(off / 60))}:${p(off % 60)}`;
}

function dag(d, plus = 0) {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate() + plus);
  return x;
}
const eindeVan = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), 23, 59, 59);

// Geeft [van, tot] terug voor de gekozen periode, of null voor "alle datums".
function periode(keuze, gekozenDatum, nu = new Date()) {
  const vandaag = dag(nu);
  switch (keuze) {
    case "vandaag": return [nu, eindeVan(vandaag)];
    case "morgen": return [dag(nu, 1), eindeVan(dag(nu, 1))];
    case "weekend": {
      const wd = nu.getDay(); // 0 = zondag, 6 = zaterdag
      if (wd === 0) return [nu, eindeVan(vandaag)];
      const za = dag(nu, 6 - wd);
      return [wd === 6 ? nu : za, eindeVan(dag(za, 1))];
    }
    case "week": return [nu, eindeVan(dag(nu, 6))];
    case "maand": return [nu, eindeVan(dag(nu, 29))];
    case "datum": {
      if (!gekozenDatum) return null;
      const [j, m, d] = gekozenDatum.split("-").map(Number);
      const start = new Date(j, m - 1, d);
      return [start < nu && eindeVan(start) > nu ? nu : start, eindeVan(start)];
    }
    default: return null;
  }
}

function zoekUrl({ tekst, wanneer, datum, start = 0, limit = 24, positie = null }) {
  const q = new URLSearchParams({ embed: "true", start: String(start), limit: String(limit) });
  q.append("embedCalendarSummaries[]", "md-text");
  if (tekst) q.set("text", tekst);
  const p = periode(wanneer, datum);
  if (p) {
    q.set("dateFrom", isoLokaal(p[0]));
    q.set("dateTo", isoLokaal(p[1]));
  }
  if (positie) {
    q.set("coordinates", `${positie.lat},${positie.lng}`);
    q.set("distance", "50km");
    q.set("sort[distance]", "asc");
  } else {
    if (tekst) q.set("sort[score]", "desc");
    q.set("sort[availableTo]", "asc");
  }
  return `${UITDATABANK.server}/events/?${q}`;
}

const nl = (v) => (v && typeof v === "object" ? v.nl || v[Object.keys(v)[0]] || "" : v || "");

function zonderHtml(s) {
  const div = document.createElement("div");
  div.innerHTML = s || "";
  return (div.textContent || "").replace(/\s+/g, " ").trim();
}

function kort(s, n = 160) {
  return s.length > n ? s.slice(0, n).replace(/\s+\S*$/, "") + "…" : s;
}

// Zet een UiTdatabank-event om naar hetzelfde formaat als een plek uit plekken.json.
function naarPlek(e) {
  const loc = e.location || {};
  const adres = nl(loc.address) || {};
  const geo = loc.geo || {};
  const uit = (e.sameAs || []).find((u) => u.includes("uitinvlaanderen.be"));
  const id = (e["@id"] || "").split("/").pop();
  return {
    naam: nl(e.name),
    categorie: "evenement",
    plaats: [nl(loc.name), adres.addressLocality].filter(Boolean).join(", ") || "België",
    land: "België",
    lat: geo.latitude,
    lng: geo.longitude,
    website: uit || (id ? `https://www.uitinvlaanderen.be/agenda/e/evenement/${id}` : (e.bookingInfo && e.bookingInfo.url) || ""),
    beschrijving: kort(zonderHtml(nl(e.description))),
    wanneer: (e.calendarSummary && e.calendarSummary.nl && e.calendarSummary.nl.text && e.calendarSummary.nl.text.md) || "",
    beeld: e.image || "",
    geannuleerd: e.status && e.status.type === "Unavailable",
  };
}

async function zoekEvenementen(opties) {
  const antwoord = await fetch(zoekUrl(opties), { headers: { "x-client-id": UITDATABANK.clientId } });
  if (!antwoord.ok) throw new Error(`UiTdatabank antwoordde met ${antwoord.status}`);
  const data = await antwoord.json();
  return { totaal: data.totalItems || 0, items: (data.member || []).map(naarPlek) };
}
