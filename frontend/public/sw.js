/* Offline shell for the synthetic HackFusion demo. NEVER cache private API responses. */
const CACHE = 'nivaran-shell-v1';
const SHELL = ['/', '/citizen', '/track', '/help'];
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key !== CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const request=event.request, url=new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/') || url.pathname.startsWith('/officer')) return;
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(() => caches.match(request).then(cached => cached || caches.match('/citizen'))));
  } else if (url.pathname.startsWith('/_next/static/')) {
    event.respondWith(caches.match(request).then(cached => cached || fetch(request).then(response => {
      if(response.ok) {const copy=response.clone();caches.open(CACHE).then(c => c.put(request,copy));} return response;
    })));
  }
});
