// Service worker van waar.naartoe.be: maakt de site sneller en offline bruikbaar.
// Verhoog VERSIE als je de lijst met vaste bestanden (SCHIL) wijzigt.
const VERSIE = "v3";
const SCHIL_CACHE = `schil-${VERSIE}`;
const TEGEL_CACHE = "kaarttegels";
const API_CACHE = "evenementen";
const FOTO_CACHE = "fotos";
const MAX_FOTOS = 400;
const MAX_TEGELS = 2000;

const SCHIL = [
  "./",
  "index.html",
  "style.css",
  "app.js",
  "evenementen.js",
  "data/plekken.json",
  "data/fotos.json",
  "manifest.webmanifest",
  "icons/icoon.svg",
  "icons/icoon-192.png",
  "icons/icoon-512.png",
  "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
  "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SCHIL_CACHE).then((c) => c.addAll(SCHIL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const naam of await caches.keys()) {
      if (naam.startsWith("schil-") && naam !== SCHIL_CACHE) await caches.delete(naam);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  if (url.origin === location.origin) {
    // Eigen bestanden: meteen uit de cache (snel), op de achtergrond bijwerken voor de volgende keer.
    // De startpagina (ook met ?q=... of ?plek=...) delen één cache-item; detailpagina's hebben elk hun eigen.
    const scope = new URL(self.registration.scope);
    const isStart = req.mode === "navigate" && (url.pathname === scope.pathname || url.pathname === scope.pathname + "index.html");
    const sleutel = isStart ? "./" : req;
    e.respondWith(uitCacheEnBijwerken(SCHIL_CACHE, req, sleutel));
  } else if (url.hostname === "unpkg.com") {
    e.respondWith(cacheEerst(SCHIL_CACHE, req));
  } else if (url.hostname.endsWith("tile.openstreetmap.org")) {
    // Kaarttegels die je al bekeken hebt, blijven offline beschikbaar.
    e.respondWith(cacheEerst(TEGEL_CACHE, req, MAX_TEGELS));
  } else if (url.hostname === "upload.wikimedia.org" || url.hostname === "thumb.wikimedia.org") {
    // Foto's van Wikimedia Commons: bekeken foto's blijven offline beschikbaar.
    e.respondWith(cacheEerst(FOTO_CACHE, req, MAX_FOTOS));
  } else if (url.hostname.endsWith("uitdatabank.be")) {
    // Evenementen: liefst vers, offline de laatst gekende resultaten.
    e.respondWith(netwerkEerst(API_CACHE, req));
  }
});

async function uitCacheEnBijwerken(cacheNaam, req, sleutel) {
  const cache = await caches.open(cacheNaam);
  const bewaard = await cache.match(sleutel, { ignoreSearch: true });
  const vers = fetch(req).then((antw) => {
    if (antw.ok) cache.put(sleutel, antw.clone());
    return antw;
  }).catch(() => null);
  if (bewaard) return bewaard;
  return (await vers) || new Response("Offline", { status: 503 });
}

async function cacheEerst(cacheNaam, req, max) {
  const cache = await caches.open(cacheNaam);
  const bewaard = await cache.match(req);
  if (bewaard) return bewaard;
  try {
    const antw = await fetch(req);
    if (antw.ok) {
      await cache.put(req, antw.clone());
      if (max) snoei(cache, max);
    }
    return antw;
  } catch {
    return new Response("", { status: 504 });
  }
}

async function netwerkEerst(cacheNaam, req) {
  const cache = await caches.open(cacheNaam);
  try {
    const antw = await fetch(req);
    if (antw.ok) cache.put(req, antw.clone());
    return antw;
  } catch {
    return (await cache.match(req)) || new Response(JSON.stringify({ member: [], totalItems: 0 }), {
      status: 200, headers: { "Content-Type": "application/json" },
    });
  }
}

// Oudste tegels weggooien als er te veel bewaard zijn.
async function snoei(cache, max) {
  const sleutels = await cache.keys();
  for (let i = 0; i < sleutels.length - max; i++) await cache.delete(sleutels[i]);
}
