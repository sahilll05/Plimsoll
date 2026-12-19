const CACHE_NAME = "plimsoll-offline-v2";

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  const isSameOrigin = url.origin === self.location.origin;
  const isPyodideCdn =
    url.origin === "https://cdn.jsdelivr.net" && url.pathname.includes("/pyodide/v0.27.5/");
  if (!isSameOrigin && !isPyodideCdn) return;

  // Always fetch HTML navigations and wheels network-first so new deployments appear immediately
  const isNavigation = req.mode === "navigate" || url.pathname.endsWith(".html") || url.pathname.endsWith("/");
  const isWheel = url.pathname.endsWith(".whl");

  if (isSameOrigin && (isNavigation || isWheel)) {
    event.respondWith(
      fetch(req)
        .then((resp) => {
          if (resp && resp.status === 200) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return resp;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // Immutable hashed assets & pinned Pyodide v0.27.5 runtime: cache-first
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((resp) => {
        if (resp && resp.status === 200) {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
        }
        return resp;
      });
    })
  );
});
