// waar.naartoe.be – lijst + kaart van leuke plekken.
// Nieuwe plekken of categorieën toevoegen? Pas enkel data/plekken.json aan
// en eventueel CATEGORIEEN hieronder (label + icoon).

const CATEGORIEEN = {
  pretpark: { label: "Pretparken", icoon: "🎢" },
  vakantiepark: { label: "Vakantieparken", icoon: "🏡" },
};

function kaartIcoon(categorie) {
  const icoon = CATEGORIEEN[categorie]?.icoon || "📍";
  return L.divIcon({ className: "pin", html: `<span><i>${icoon}</i></span>`, iconSize: [34, 34], iconAnchor: [17, 34], popupAnchor: [0, -30] });
}

const el = (id) => document.getElementById(id);
const kaart = L.map("kaart").setView([50.8, 4.5], 7);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-bijdragers',
}).addTo(kaart);

let plekken = [];
let mijnPositie = null;
const markers = new Map();

function escape(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function afstandKm(a, b) {
  const r = Math.PI / 180;
  const dLat = (b.lat - a.lat) * r, dLng = (b.lng - a.lng) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLng / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

function vulKeuze(select, alleLabel, waarden, labelVan = (w) => w) {
  select.innerHTML = `<option value="">${alleLabel}</option>` +
    waarden.map((w) => `<option value="${escape(w)}">${escape(labelVan(w))}</option>`).join("");
}

function popupHtml(p) {
  const cat = CATEGORIEEN[p.categorie];
  return `<h3>${cat ? cat.icoon + " " : ""}${escape(p.naam)}</h3>
    <p>${escape(p.plaats)}, ${escape(p.land)}</p>
    <p>${escape(p.beschrijving || "")}</p>
    ${p.website ? `<p><a href="${escape(p.website)}" target="_blank" rel="noopener">Website</a> ·
    <a href="https://www.openstreetmap.org/directions?to=${p.lat}%2C${p.lng}" target="_blank" rel="noopener">Route</a></p>` : ""}`;
}

function gefilterd() {
  const q = el("zoek").value.trim().toLowerCase();
  const cat = el("categorie").value;
  const land = el("land").value;
  let lijst = plekken.filter((p) =>
    (!cat || p.categorie === cat) &&
    (!land || p.land === land) &&
    (!q || `${p.naam} ${p.plaats}`.toLowerCase().includes(q))
  );
  if (mijnPositie) lijst.sort((a, b) => afstandKm(mijnPositie, a) - afstandKm(mijnPositie, b));
  else lijst.sort((a, b) => a.naam.localeCompare(b.naam, "nl"));
  return lijst;
}

function toon() {
  const lijst = gefilterd();
  el("aantal").textContent = `${lijst.length} ${lijst.length === 1 ? "plek" : "plekken"} gevonden`;
  el("lijst").innerHTML = "";
  const zichtbaar = new Set(lijst);

  for (const [p, m] of markers) {
    if (zichtbaar.has(p)) m.addTo(kaart); else m.remove();
  }

  for (const p of lijst) {
    const li = document.createElement("li");
    const afstand = mijnPositie ? `<span class="afstand">${Math.round(afstandKm(mijnPositie, p))} km</span>` : "";
    li.innerHTML = `${afstand}<h2>${escape(p.naam)}</h2>
      <div class="meta">${CATEGORIEEN[p.categorie]?.icoon || ""} ${escape(p.plaats)}, ${escape(p.land)}</div>
      <p>${escape(p.beschrijving || "")}</p>`;
    li.addEventListener("click", () => {
      document.querySelectorAll(".lijst li.actief").forEach((x) => x.classList.remove("actief"));
      li.classList.add("actief");
      kaart.flyTo([p.lat, p.lng], 12);
      markers.get(p).openPopup();
    });
    el("lijst").appendChild(li);
  }

  if (lijst.length) kaart.fitBounds(L.latLngBounds(lijst.map((p) => [p.lat, p.lng])), { padding: [30, 30], maxZoom: 12 });
}

async function start() {
  plekken = await (await fetch("data/plekken.json")).json();
  for (const p of plekken) {
    markers.set(p, L.marker([p.lat, p.lng], { title: p.naam, icon: kaartIcoon(p.categorie) }).bindPopup(popupHtml(p)));
  }
  const cats = [...new Set(plekken.map((p) => p.categorie))];
  vulKeuze(el("categorie"), "Alle categorieën", cats, (c) => CATEGORIEEN[c]?.label || c);
  vulKeuze(el("land"), "Alle landen", [...new Set(plekken.map((p) => p.land))].sort((a, b) => a.localeCompare(b, "nl")));

  ["zoek", "categorie", "land"].forEach((id) => el(id).addEventListener("input", toon));
  el("dichtbij").addEventListener("click", () => {
    if (!navigator.geolocation) return alert("Je browser kan je locatie niet bepalen.");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        mijnPositie = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        L.circleMarker([mijnPositie.lat, mijnPositie.lng], { radius: 8, color: "#1f7aec" }).addTo(kaart).bindPopup("Jij bent hier");
        toon();
      },
      () => alert("Je locatie kon niet bepaald worden.")
    );
  });
  toon();
}

start();
