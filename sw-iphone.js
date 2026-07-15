const CACHE = "tennis-iphone-v3";
const MP = "0.10.14";

// 仅缓存本站静态资源；不要缓存 CDN 上的 ES module / WASM（iOS 上会损坏）
const PRECACHE = [
  "./index.html",
  "./static/styles.css",
  "./static/iphone.css",
  "./static/icon.svg",
  "./manifest-iphone.json",
  "./static/js/iphone/app.js",
  "./static/js/iphone/pipeline.js",
  "./static/js/iphone/pose-engine.js",
  "./static/js/iphone/motion.js",
  "./static/js/iphone/analysis.js",
  "./static/js/iphone/coach.js",
  "./static/js/iphone/storage.js",
  "./static/js/iphone/constants.js",
  "./sw-iphone.js",
];

function isSameOrigin(url) {
  return url.origin === self.location.origin;
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(PRECACHE).catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (!isSameOrigin(url)) return;

  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).then((response) => {
        if (!response || response.status !== 200) return response;
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      });
    })
  );
});
