// Offline support: app shell + config/evaluation are cached. Searches that need the server show an offline message.
const C = "mm-v5", SHELL = ["/", "style.css", "features.css", "app.js", "pages.js", "config.js", "money.js", "i18n.json", "icon.svg", "manifest.webmanifest"], API_CACHE = ["/api/config", "/api/settings"];
self.addEventListener("install", e => { e.waitUntil(caches.open(C).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== C).map(x => caches.delete(x)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  if (u.pathname.startsWith("/api/") && !API_CACHE.includes(u.pathname)) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const copy = r.clone(); caches.open(C).then(c => c.put(e.request, copy)); } return r; }).catch(() => caches.match(e.request)));
});
