/* ==================== Service Worker – SGR Móvil ====================
 * Scope: /movil/
 * Cachea solo el shell (HTML, CSS, JS, iconos).
 * NUNCA cachea respuestas de /api/.
 */

const CACHE_NAME = "sgr-movil-v11";
const SHELL_URLS = [
  "/static/portal/css/sgr.css?v=14",
  "/static/movil/styles.css?v=8",
  "/static/movil/app.js?v=11",
  "/static/portal/img/logo_muni.png",
  "/static/movil/icons/icon-192.png",
  "/static/movil/icons/icon-512.png",
  "/movil/manifest.webmanifest",
];

// Instalar: cachea el shell
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(SHELL_URLS).catch((err) => {
        console.warn("[SW] Fallo al cachear shell:", err);
      });
    }),
  );
  self.skipWaiting();
});

// Activar: limpia caches antiguos
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((k) => k.startsWith("sgr-movil-") && k !== CACHE_NAME).map((k) => caches.delete(k)),
      );
    }),
  );
  self.clients.claim();
});

// Solo recursos estáticos versionados. HTML y API siempre se consultan a la red.
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);

  // Nunca interceptar la API: deja que pase a la red directamente
  if (url.pathname.startsWith("/api/")) {
    return;
  }

  // Solo manejar peticiones del mismo origen
  if (url.origin !== self.location.origin) {
    return;
  }

  const requestKey = url.pathname + url.search;
  if (event.request.method !== "GET" || !SHELL_URLS.includes(requestKey)) {
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) {
        return cached;
      }
      return fetch(event.request).then((response) => {
        // Solo cachear GETs con respuesta válida del shell
        if (
          event.request.method === "GET" &&
          response.status === 200 &&
          response.type === "basic"
        ) {
          const responseClone = response.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseClone);
          });
        }
        return response;
      });
    }),
  );
});
