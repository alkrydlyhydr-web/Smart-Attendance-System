self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open('attendance-store').then((cache) => {
      return cache.addAll(['/login']);
    })
  );
});

self.addEventListener('fetch', (e) => {
  e.respondWith(
    caches.match(e.request).then((response) => {
      return response || fetch(e.request);
    })
  );
});
