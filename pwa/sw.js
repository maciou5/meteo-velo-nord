// Service worker : la page la plus récente si le réseau répond en 4 s ; sinon la dernière version vue.
const CACHE = "meteo-velo-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  const page = req.mode === "navigate";
  const cle = page ? new URL("./", self.registration.scope).href : req;
  // « no-cache » : ne pas resservir la copie que Chrome garde 10 minutes
  const reseau = fetch(page ? req.url : req, { cache: "no-cache" }).then(async r => {
    if (r.ok) { const copie = r.clone(); await (await caches.open(CACHE)).put(cle, copie); }
    return r;
  });
  e.waitUntil(reseau.catch(() => {}));
  const garde = () => caches.open(CACHE).then(c => c.match(cle));
  const tard = new Promise(ok => setTimeout(ok, 4000)).then(garde);
  e.respondWith(Promise.race([reseau, tard.then(r => r || reseau)])
    .catch(() => garde().then(r => r || Response.error())));
});
