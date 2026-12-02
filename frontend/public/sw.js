/* Offline shell for the synthetic HackFusion demo. NEVER cache private API responses. */
const CACHE = 'nivaran-shell-v2';
const SHELL = ['/', '/citizen', '/track', '/help', '/setu'];
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys
    .filter(key => key.startsWith('nivaran-shell-') && key !== CACHE)
    .map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const request=event.request, url=new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/') || url.pathname.startsWith('/officer')) return;
  if (request.mode === 'navigate' && SHELL.includes(url.pathname) && !url.search) {
    event.respondWith(fetch(request).catch(async error => {
      const cached = await (await caches.open(CACHE)).match(request);
      if (cached) return cached;
      throw error;
    }));
  } else if (url.pathname.startsWith('/_next/static/')) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE);
      const cached = await cache.match(request);
      if (cached) return cached;
      const response = await fetch(request);
      if (response.ok) await cache.put(request, response.clone()).catch(() => {});
      return response;
    })());
  }
});
