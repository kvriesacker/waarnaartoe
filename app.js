// waar.naartoe.be – zoek leuke plekken, met de kaart als pop-up.
// Nieuwe plekken of categorieën toevoegen? Pas data/plekken.json aan
// en voeg de categorie (label, icoon, kleur) toe aan CATEGORIEEN.

const CATEGORIEEN = {
  pretpark: { label: "Pretparken", icoon: "🎢", kleur: ["#ffb347", "#ff6b4a"] },
  vakantiepark: { label: "Vakantieparken", icoon: "🏡", kleur: ["#a8e063", "#56ab2f"] },
  museum: { label: "Musea", icoon: "🏛️", kleur: ["#c3b1e1", "#7f6bb3"] },
  dierentuin: { label: "Dierentuinen", icoon: "🦁", kleur: ["#f9d976", "#e8a33d"] },
  zwemparadijs: { label: "Zwemparadijzen", icoon: "🏊", kleur: ["#89f7fe", "#3a9bdc"] },
  indoorski: { label: "Indoor skiën", icoon: "⛷️", kleur: ["#e0f2fe", "#93c5fd"] },
  karting: { label: "Karting", icoon: "🏎️", kleur: ["#fca5a5", "#dc2626"] },
  cinema: { label: "Cinema's", icoon: "🎬", kleur: ["#94a3b8", "#334155"] },
  indoorfun: { label: "Sparkx & indoor fun", icoon: "🎯", kleur: ["#f0abfc", "#c026d3"] },
  bowling: { label: "Bowling", icoon: "🎳", kleur: ["#fbcfe8", "#db2777"] },
  lasergame: { label: "Lasergame", icoon: "🔫", kleur: ["#a5b4fc", "#4338ca"] },
  escaperoom: { label: "Escape rooms", icoon: "🔐", kleur: ["#fde68a", "#b45309"] },
  trampolinepark: { label: "Trampolineparken", icoon: "🤸", kleur: ["#bbf7d0", "#16a34a"] },
  klimhal: { label: "Klimhallen", icoon: "🧗", kleur: ["#fed7aa", "#c2410c"] },
  minigolf: { label: "Minigolf", icoon: "⛳", kleur: ["#d9f99d", "#65a30d"] },
  golf: { label: "Golf", icoon: "🏌️", kleur: ["#bbf7d0", "#15803d"] },
  sauna: { label: "Sauna & wellness", icoon: "🧖", kleur: ["#fecdd3", "#be123c"] },
  ijsbaan: { label: "Schaatsbanen", icoon: "⛸️", kleur: ["#e0f2fe", "#0284c7"] },
  kasteel: { label: "Kastelen", icoon: "🏰", kleur: ["#e7e5e4", "#78716c"] },
  theater: { label: "Theaters", icoon: "🎭", kleur: ["#fecaca", "#991b1b"] },
  natuur: { label: "Natuur", icoon: "🌳", kleur: ["#bbf7d0", "#166534"] },
  speeltuin: { label: "Overdekte speeltuinen", icoon: "🧸", kleur: ["#fde68a", "#f59e0b"] },
  kinderboerderij: { label: "Kinderboerderijen", icoon: "🐐", kleur: ["#fef3c7", "#a16207"] },
  avonturenpark: { label: "Avonturenparken", icoon: "🌲", kleur: ["#d9f99d", "#4d7c0f"] },
  paintball: { label: "Paintball", icoon: "🎨", kleur: ["#c7d2fe", "#7c3aed"] },
  zwembad: { label: "Zwembaden", icoon: "🏊‍♀️", kleur: ["#bae6fd", "#0369a1"] },
  speelbos: { label: "Speeltuinen & speelbossen", icoon: "🛝", kleur: ["#fef08a", "#ca8a04"] },
  erfgoed: { label: "Erfgoed", icoon: "🗿", kleur: ["#e7e5e4", "#57534e"] },
  uitstap: { label: "Uitstappen & routes", icoon: "🚲", kleur: ["#bfdbfe", "#1d4ed8"] },
  domein: { label: "Recreatiedomeinen", icoon: "🏞️", kleur: ["#a7f3d0", "#0f766e"] },
  // Evenementen komen niet uit plekken.json maar live uit de UiTdatabank (zie evenementen.js).
  evenement: { label: "Evenementen", icoon: "📅", kleur: ["#fde047", "#f97316"] },
};
const STANDAARD = { label: "Andere", icoon: "📍", kleur: ["#cbd5e1", "#64748b"] };
const cat = (c) => CATEGORIEEN[c] || STANDAARD;
// Populariteit: geschat aantal bezoekers, of anders een score uit OpenStreetMap/Wikipedia.
const gewicht = (p) => p.bezoekers || p.populariteit || 0;
const heeftLocatie = (p) => Number.isFinite(p.lat) && Number.isFinite(p.lng);
// Gekozen categorieën (meerdere tegelijk mogelijk). Leeg = alles.
// "evenement" is een aparte modus (live uit de UiTdatabank) en sluit de andere uit.
const gekozenCats = new Set();
const evenementModus = () => gekozenCats.has("evenement");

// Kaart: maximaal aantal punten hangt af van de kaartgrootte (± één punt per 120x120 px),
// populairste plekken in het zichtbare gebied eerst, zonder overlappende punten.
const PIXELS_PER_PUNT = 120 * 120;
const MIN_PUNTEN = 8;
const MAX_PUNTEN = 60;
const MIN_AFSTAND_PX = 36;
const PER_PAGINA = 24;

const el = (id) => document.getElementById(id);
let plekken = [];
let huidigeLijst = [];
let aantalGetoond = PER_PAGINA;
let mijnPositie = null;
let gekozen = null;
let kaart = null;
const markers = new Map();
let evenementTotaal = 0;
let evenementVraag = 0;
let zoekTimer = null;

function escape(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function afstandKm(a, b) {
  const r = Math.PI / 180;
  const dLat = (b.lat - a.lat) * r, dLng = (b.lng - a.lng) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLng / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

function bezoekersTekst(n) {
  if (!n) return "";
  if (n >= 1e6) return `± ${(n / 1e6).toLocaleString("nl-BE", { maximumFractionDigits: 1 })} mln bezoekers per jaar`;
  return `± ${Math.round(n / 1000).toLocaleString("nl-BE")}.000 bezoekers per jaar`;
}

// ---------- Filters en lijst ----------

function gefilterd() {
  const q = el("zoek").value.trim().toLowerCase();
  const land = el("land").value;
  const lijst = plekken.filter((p) =>
    (!gekozenCats.size || gekozenCats.has(p.categorie)) &&
    (!land || p.land === land) &&
    (!q || `${p.naam} ${p.plaats} ${p.adres || ""}`.toLowerCase().includes(q))
  );
  const sorteer = el("sorteer").value;
  if (sorteer === "afstand" && mijnPositie) lijst.sort((a, b) => afstandKm(mijnPositie, a) - afstandKm(mijnPositie, b));
  else if (sorteer === "naam") lijst.sort((a, b) => a.naam.localeCompare(b.naam, "nl"));
  else lijst.sort((a, b) => gewicht(b) - gewicht(a));
  return lijst;
}

// Foto in de hoofding: eigen foto van de plek (Wikimedia Commons), anders een sfeerbeeld
// van de categorie, anders de kleurverloop met icoon. Vrije foto's tonen altijd maker en licentie.
let fotos = { plekken: {}, categorieen: {} };
const fotoVan = (p) => (p.slug && fotos.plekken[p.slug]) || (p.beeld ? { src: p.beeld } : fotos.categorieen[p.categorie]) || null;

function fotobronHtml(f) {
  if (!f || !f.licentie) return "";
  const tekst = `📷 ${f.maker} · ${f.licentie}`;
  return `<a class="fotobron" href="${escape(f.bron)}" target="_blank" rel="noopener" title="${escape(tekst)}">${escape(tekst)}</a>`;
}

function kaartjeHtml(p, i) {
  const k = cat(p.categorie);
  const afstand = mijnPositie && heeftLocatie(p) ? `<span class="afstand">${Math.round(afstandKm(mijnPositie, p))} km</span>` : "";
  const achtergrond = `linear-gradient(135deg,${k.kleur[0]},${k.kleur[1]})`;
  const f = fotoVan(p);
  return `<article class="kaartje">
    <div class="beeld" style="background:${achtergrond}">
      <span class="beeld-icoon" aria-hidden="true">${k.icoon}</span>
      ${f ? `<img src="${escape(f.src)}" alt="" loading="lazy" decoding="async" crossorigin="anonymous" referrerpolicy="no-referrer" onerror="this.parentNode.querySelector('.fotobron')?.remove();this.remove()">` : ""}
      <span class="badge">${k.icoon} ${escape(k.label)}</span>${afstand}
      ${fotobronHtml(f)}
    </div>
    <div class="inhoud">
      <h2>${p.slug ? `<a href="plek/${escape(p.slug)}/">${escape(p.naam)}</a>` : escape(p.naam)}</h2>
      ${p.wanneer ? `<div class="wanneer">🗓️ ${escape(p.wanneer)}${p.geannuleerd ? " · <b>geannuleerd</b>" : ""}</div>` : ""}
      <div class="plaats">📍 ${escape(adresTekst(p))}</div>
      <p>${escape(p.beschrijving || "")}</p>
      <div class="populair">${bezoekersTekst(p.bezoekers)}</div>
      <div class="acties">
        ${heeftLocatie(p) ? `<button class="knop knop-licht knop-klein" data-kaart="${i}" type="button">🗺️ Op kaart</button>` : ""}
        ${p.website ? `<a class="knop knop-omlijnd knop-klein" href="${escape(p.website)}" target="_blank" rel="noopener">${p.categorie === "evenement" ? "Meer info" : "Website"} ↗</a>` : ""}
      </div>
    </div>
  </article>`;
}

function toon(reset = true) {
  zetModus();
  if (evenementModus()) return toonEvenementen(reset);
  if (reset) { huidigeLijst = gefilterd(); aantalGetoond = PER_PAGINA; }
  const n = huidigeLijst.length;
  el("aantal").textContent = `${n} ${n === 1 ? "plek" : "plekken"} gevonden`;
  el("raster").innerHTML = n
    ? huidigeLijst.slice(0, aantalGetoond).map(kaartjeHtml).join("")
    : `<div class="leeg">Niets gevonden. Probeer een andere zoekterm of categorie.</div>`;
  el("meer").hidden = aantalGetoond >= n;
  if (kaart && !el("kaartvenster").hidden) { gekozen = null; zetKaartTitel(); pasKaartAan(); toonPunten(); }
}

// Toont of verbergt de velden die enkel bij plekken of enkel bij evenementen horen.
function zetModus() {
  const ev = evenementModus();
  el("veld-land").hidden = ev;
  el("veld-wanneer").hidden = !ev;
  el("datum").hidden = !ev || el("wanneer").value !== "datum";
  el("suggesties").hidden = !ev;
  el("sorteer").options[0].textContent = ev ? "Binnenkort" : "Populairst";
  el("sorteer").querySelector('[value="naam"]').hidden = ev;
  if (ev && el("sorteer").value === "naam") el("sorteer").value = "populair";
  document.querySelectorAll(".chip").forEach((ch) => {
    const aan = ch.dataset.cat ? gekozenCats.has(ch.dataset.cat) : !gekozenCats.size;
    ch.classList.toggle("actief", aan);
    ch.setAttribute("aria-pressed", aan);
  });
  if (el("kaartzoek").value !== el("zoek").value) el("kaartzoek").value = el("zoek").value;
  document.querySelectorAll(".suggestie").forEach((s) => s.classList.toggle("actief", s.dataset.tekst.toLowerCase() === el("zoek").value.trim().toLowerCase()));
}

// Een evenement-suggestie (bv. "Kerstmarkt") als zoekterm hoort niet bij de plekken.
function wisSuggestie() {
  if (!evenementModus() && EVENEMENT_SUGGESTIES.some(([, t]) => t.toLowerCase() === el("zoek").value.trim().toLowerCase())) el("zoek").value = "";
}

// Evenementen worden per pagina opgehaald bij de UiTdatabank; "Toon meer" haalt de volgende pagina.
async function toonEvenementen(reset) {
  const vraag = ++evenementVraag;
  if (reset) { huidigeLijst = []; evenementTotaal = 0; el("raster").innerHTML = `<div class="leeg">Evenementen laden…</div>`; el("aantal").textContent = ""; }
  el("meer").hidden = true;
  try {
    const { totaal, items } = await zoekEvenementen({
      tekst: el("zoek").value.trim(),
      wanneer: el("wanneer").value,
      datum: el("datum").value,
      start: huidigeLijst.length,
      limit: PER_PAGINA,
      positie: el("sorteer").value === "afstand" ? mijnPositie : null,
    });
    if (vraag !== evenementVraag) return;
    huidigeLijst = huidigeLijst.concat(items);
    evenementTotaal = totaal;
  } catch (fout) {
    if (vraag !== evenementVraag) return;
    console.error(fout);
    el("aantal").textContent = "";
    el("raster").innerHTML = `<div class="leeg">De evenementen konden niet geladen worden. Probeer het later opnieuw.</div>`;
    return;
  }
  const n = evenementTotaal;
  el("aantal").textContent = `${n.toLocaleString("nl-BE")} ${n === 1 ? "evenement" : "evenementen"} gevonden`;
  el("raster").innerHTML = huidigeLijst.length
    ? huidigeLijst.map(kaartjeHtml).join("")
    : `<div class="leeg">Geen evenementen gevonden. Probeer een andere zoekterm of periode.</div>`;
  el("meer").hidden = huidigeLijst.length >= n;
  if (kaart && !el("kaartvenster").hidden) { pasKaartAan(); toonPunten(); }
}

// ---------- Kaart (pop-up) ----------

function kaartIcoon(c) {
  return L.divIcon({ className: "pin", html: `<span><i>${cat(c).icoon}</i></span>`, iconSize: [34, 34], iconAnchor: [17, 34], popupAnchor: [0, -30] });
}

function adresTekst(p) {
  if (p.adres && /\d/.test(p.adres)) return p.adres;
  return p.categorie === "evenement" ? p.plaats : [p.plaats, p.land].filter(Boolean).join(", ");
}

function popupHtml(p) {
  return `<h3>${cat(p.categorie).icoon} ${escape(p.naam)}</h3>
    ${p.wanneer ? `<p>🗓️ ${escape(p.wanneer)}</p>` : ""}
    <p>${escape(adresTekst(p))}</p>
    <p>${escape(p.beschrijving || "")}</p>
    <p>${p.website ? `<a href="${escape(p.website)}" target="_blank" rel="noopener">${p.categorie === "evenement" ? "Meer info" : "Website"}</a> · ` : ""}<a href="https://www.openstreetmap.org/directions?to=${p.lat}%2C${p.lng}" target="_blank" rel="noopener">Route</a></p>`;
}

function maakKaart() {
  kaart = L.map("kaart", { zoomSnap: 0.5 }).setView([50.8, 4.5], 7);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    crossOrigin: true, // zodat de service worker kaarttegels netjes kan bewaren voor offline gebruik
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-bijdragers',
  }).addTo(kaart);
  if (mijnPositie) toonMijnPositie();
  kaart.on("moveend zoomend resize", toonPunten);
}

function markerVan(p) {
  if (!markers.has(p)) markers.set(p, L.marker([p.lat, p.lng], { title: p.naam, icon: kaartIcoon(p.categorie) }).bindPopup(popupHtml(p)));
  return markers.get(p);
}

function pasKaartAan() {
  const metLocatie = huidigeLijst.filter(heeftLocatie);
  if (metLocatie.length) kaart.fitBounds(L.latLngBounds(metLocatie.map((p) => [p.lat, p.lng])), { padding: [30, 30], maxZoom: 12 });
}

function toonPunten() {
  const grootte = kaart.getSize();
  const max = Math.max(MIN_PUNTEN, Math.min(MAX_PUNTEN, Math.round((grootte.x * grootte.y) / PIXELS_PER_PUNT)));
  const gebied = kaart.getBounds();
  const kandidaten = huidigeLijst
    .filter((p) => heeftLocatie(p) && gebied.contains([p.lat, p.lng]))
    .sort((a, b) => gewicht(b) - gewicht(a));
  if (gekozen && kandidaten.includes(gekozen)) kandidaten.unshift(kandidaten.splice(kandidaten.indexOf(gekozen), 1)[0]);

  const getoond = [], posities = [];
  for (const p of kandidaten) {
    if (getoond.length >= max) break;
    const pt = kaart.latLngToContainerPoint([p.lat, p.lng]);
    if (posities.some((q) => q.distanceTo(pt) < MIN_AFSTAND_PX)) continue;
    getoond.push(p); posities.push(pt);
  }
  const zichtbaar = new Set(getoond);
  for (const p of getoond) markerVan(p);
  for (const [p, m] of markers) {
    if (zichtbaar.has(p)) { if (!kaart.hasLayer(m)) m.addTo(kaart); }
    else if (kaart.hasLayer(m)) m.remove();
  }
  const verborgen = kandidaten.length - getoond.length;
  const wat = evenementModus() ? "evenementen" : "populairste plekken";
  const niets = !huidigeLijst.some(heeftLocatie);
  el("kaartinfo").textContent = niets ? "Geen plekken voor deze filters" : verborgen > 0 ? `${getoond.length} ${wat} getoond, zoom in voor ${verborgen} meer` : "";
  el("kaartinfo").hidden = !niets && verborgen <= 0;
}

function openKaart(plek = null) {
  el("kaartvenster").hidden = false;
  document.body.style.overflow = "hidden";
  zetKaartTitel(plek);
  const actieveChip = el("kaartchips").querySelector(".chip.actief");
  if (actieveChip) el("kaartchips").scrollLeft = actieveChip.offsetLeft - 16;
  if (!kaart) maakKaart();
  kaart.invalidateSize();
  gekozen = plek;
  if (plek) {
    kaart.setView([plek.lat, plek.lng], 13);
    toonPunten();
    markerVan(plek).openPopup();
  } else {
    kaart.closePopup();
    pasKaartAan();
    toonPunten();
  }
}

function zetKaartTitel(plek = null) {
  const aantal = huidigeLijst.filter(heeftLocatie).length;
  el("kaarttitel").textContent = plek ? plek.naam : `${aantal.toLocaleString("nl-BE")} ${evenementModus() ? "evenementen" : "plekken"}`;
}

function sluitKaart() {
  el("kaartvenster").hidden = true;
  document.body.style.overflow = "";
}

function toonMijnPositie() {
  L.circleMarker([mijnPositie.lat, mijnPositie.lng], { radius: 8, color: "#1f7aec" }).addTo(kaart).bindPopup("Jij bent hier");
}

// ---------- Start ----------

function vulKeuze(select, alleLabel, waarden, labelVan = (w) => w) {
  select.innerHTML = `<option value="">${alleLabel}</option>` +
    waarden.map((w) => `<option value="${escape(w)}">${escape(labelVan(w))}</option>`).join("");
}

async function start() {
  const fotoVraag = fetch("data/fotos.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
  plekken = await (await fetch("data/plekken.json")).json();
  fotos = Object.assign(fotos, await fotoVraag);
  const cats = Object.keys(CATEGORIEEN).filter((c) => plekken.some((p) => p.categorie === c));
  if (evenementenActief()) cats.unshift("evenement");
  vulKeuze(el("wanneer"), WANNEER[""], Object.keys(WANNEER).filter(Boolean), (w) => WANNEER[w]);
  el("datum").value = isoLokaal(new Date()).slice(0, 10);
  el("suggesties").innerHTML = EVENEMENT_SUGGESTIES
    .map(([icoon, tekst]) => `<button class="suggestie" data-tekst="${escape(tekst)}" type="button">${icoon} ${escape(tekst)}</button>`)
    .join("");
  el("suggesties").addEventListener("click", (e) => {
    const s = e.target.closest(".suggestie");
    if (!s) return;
    el("zoek").value = s.classList.contains("actief") ? "" : s.dataset.tekst;
    toon();
  });
  vulKeuze(el("land"), "Alle landen", [...new Set(plekken.map((p) => p.land))].sort((a, b) => a.localeCompare(b, "nl")));
  const chipsHtml = [`<button class="chip" data-cat="" type="button">✨ Alles</button>`]
    .concat(cats.map((c) => `<button class="chip" data-cat="${c}" type="button">${cat(c).icoon} ${escape(cat(c).label)}</button>`))
    .join("");
  for (const balk of [el("chips"), el("kaartchips")]) {
    balk.innerHTML = chipsHtml;
    maakSleepbaar(balk);
    balk.addEventListener("click", (e) => {
      const chip = e.target.closest(".chip");
      if (!chip || balk.dataset.gesleept) return;
      kiesCategorie(chip.dataset.cat);
    });
  }
  ["land", "wanneer", "datum"].forEach((id) => el(id).addEventListener("input", () => toon()));
  // Bij evenementen even wachten met zoeken tot er niet meer getypt wordt.
  el("kaartzoek").addEventListener("input", () => {
    el("zoek").value = el("kaartzoek").value;
    el("zoek").dispatchEvent(new Event("input"));
  });
  el("zoek").addEventListener("input", () => {
    clearTimeout(zoekTimer);
    if (evenementModus()) zoekTimer = setTimeout(() => toon(), 350);
    else toon();
  });
  el("sorteer").addEventListener("change", () => {
    if (el("sorteer").value === "afstand" && !mijnPositie) return vraagPositie();
    toon();
  });
  el("meer").addEventListener("click", () => { aantalGetoond += PER_PAGINA; toon(false); });
  el("raster").addEventListener("click", (e) => {
    const knop = e.target.closest("[data-kaart]");
    if (knop) openKaart(huidigeLijst[+knop.dataset.kaart]);
  });
  el("kaartknop").addEventListener("click", () => openKaart());
  el("kaartknop-kop").addEventListener("click", () => openKaart());
  el("sluit").addEventListener("click", sluitKaart);
  el("kaartvenster").addEventListener("click", (e) => { if (e.target === el("kaartvenster")) sluitKaart(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") sluitKaart(); });
  // Links van de detail- en overzichtspagina's: ?q=gemeente, ?cat=minigolf,bowling, ?plek=slug
  const param = new URLSearchParams(location.search);
  if (param.get("q")) el("zoek").value = param.get("q");
  (param.get("cat") || "").split(",").filter((c) => CATEGORIEEN[c]).forEach((c) => gekozenCats.add(c));
  toon();
  const plek = param.get("plek") && plekken.find((p) => p.slug === param.get("plek"));
  if (plek) openKaart(plek);
  else if (param.get("cat") || param.get("q")) openKaart();
}

// Klik op een categorie: aan/uit zetten. "Alles" wist de keuze; evenementen staan altijd alleen.
function kiesCategorie(c) {
  if (!c) gekozenCats.clear();
  else if (gekozenCats.has(c)) gekozenCats.delete(c);
  else {
    if (c === "evenement" || evenementModus()) gekozenCats.clear();
    gekozenCats.add(c);
  }
  wisSuggestie();
  toon();
}

// Filterbalk met de muis slepen (en scrollen met het muiswiel) op desktop.
function maakSleepbaar(balk) {
  let startX = 0, startScroll = 0, bezig = false;
  balk.addEventListener("pointerdown", (e) => {
    if (e.pointerType !== "mouse" || e.button !== 0) return;
    bezig = true; startX = e.clientX; startScroll = balk.scrollLeft;
    delete balk.dataset.gesleept;
  });
  window.addEventListener("pointermove", (e) => {
    if (!bezig) return;
    const dx = e.clientX - startX;
    if (Math.abs(dx) > 5) { balk.dataset.gesleept = "1"; balk.classList.add("sleept"); }
    if (balk.dataset.gesleept) balk.scrollLeft = startScroll - dx;
  });
  window.addEventListener("pointerup", () => {
    if (!bezig) return;
    bezig = false; balk.classList.remove("sleept");
    setTimeout(() => delete balk.dataset.gesleept, 0);
  });
  balk.addEventListener("wheel", (e) => {
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX) && balk.scrollWidth > balk.clientWidth) {
      balk.scrollLeft += e.deltaY; e.preventDefault();
    }
  }, { passive: false });
  const pijlen = () => {
    balk.classList.toggle("meer-links", balk.scrollLeft > 4);
    balk.classList.toggle("meer-rechts", balk.scrollLeft + balk.clientWidth < balk.scrollWidth - 4);
  };
  balk.addEventListener("scroll", pijlen);
  window.addEventListener("resize", pijlen);
  setTimeout(pijlen, 0);
}

function vraagPositie() {
  const terug = () => { el("sorteer").value = "populair"; toon(); };
  if (!navigator.geolocation) { alert("Je browser kan je locatie niet bepalen."); return terug(); }
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      mijnPositie = { lat: pos.coords.latitude, lng: pos.coords.longitude };
      if (kaart) toonMijnPositie();
      toon();
    },
    () => { alert("Je locatie kon niet bepaald worden."); terug(); }
  );
}

start();
