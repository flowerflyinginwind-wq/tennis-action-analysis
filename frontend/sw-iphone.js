const CACHE = "tennis-iphone-v1";
const MP = "0.10.14";

const PRECACHE = [
  "/iphone",
  "/static/styles.css",
  "/static/iphone.css",
  "/static/icon.svg",
  "/manifest-iphone.json",
  "/static/js/iphone/app.js",
  "/static/js/iphone/pipeline.js",
  "/static/js/iphone/pose-engine.js",
  "/static/js/iphone/motion.js",
  "/static/js/iphone/analysis.js",
  "/static/js/iphone/coach.js",
  "/static/js/iphone/storage.js",
  "/static/js/iphone/constants.js",
  `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP}`,
  `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP}/wasm/vision_wasm_internal.js`,
  `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP}/wasm/vision_wasm_internal.wasm`,
  `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP}/wasm/vision_wasm_nosimd_internal.wasm`,
  "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE).catch(() => {})).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() =>
      self.clients.claim()
    )
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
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
