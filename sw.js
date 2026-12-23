// First Warn Weather — Service Worker
// Caches core assets for offline use and fast loading

const CACHE_NAME = 'firstwarnwx-v9';
const OFFLINE_URL = '/offline.html';

// Files to cache immediately on install
const PRECACHE_ASSETS = [
  '/',
  '/index.html',
  '/forecast.html',
  '/app.html',
  '/dr-nick.jpg',
  '/icons/icon-192.png',
  '/offline.html',
  '/fw-logo.png',
  '/fw-hero-new.png',
  '/manifest.json'
];

// ── INSTALL: pre-cache core assets ──
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => {
      return cache.addAll(PRECACHE_ASSETS.map(url => {
        return new Request(url, { cache: 'reload' });
      })).catch(() => {
        // If some assets fail, continue anyway
        return Promise.resolve();
      });
    }).then(() => self.skipWaiting())
  );
});

// ── ACTIVATE: remove old caches ──
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key))
      )
    ).then(() => self.clients.claim())
  );
});

// ── FETCH: network-first for API calls, cache-first for assets ──
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);

  // Always go to network for API calls (NWS alerts, Tempest, forecast.json)
  const isAPI =
    url.hostname.includes('weather.gov') ||
    url.hostname.includes('weatherflow.com') ||
    url.hostname.includes('windy.com') ||
    url.hostname.includes('googleapis.com') ||
    url.hostname.includes('googletagmanager.com') ||
    url.hostname.includes('formspree.io') ||
    url.pathname.includes('forecast.json') ||
    url.pathname.includes('weather-blog.json');

  if (isAPI) {
    // Network-only for live data — no caching
    event.respondWith(fetch(event.request).catch(() => new Response('', { status: 503 })));
    return;
  }

  // For navigate requests (page loads): network first, fallback to cache, then offline page
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request)
        .then(response => {
          // Cache the fresh response
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
          return response;
        })
        .catch(async () => {
          const cached = await caches.match(event.request);
          return cached || caches.match(OFFLINE_URL);
        })
    );
    return;
  }

  // Videos stream straight from the website; never keep copies of them
  if (url.pathname.startsWith('/videos/') || /\.(mp4|webm)$/i.test(url.pathname)) return;

  // Other websites (radar, models, maps, air quality…): let the browser handle them, never keep old copies
  if (url.origin !== self.location.origin) return;

  // Data and posted graphics change all the time: always try the network first
  if (url.pathname.endsWith('.json') || url.pathname.startsWith('/models-data/') || url.pathname.startsWith('/graphics/') || url.pathname.startsWith('/watchers/')) {
    event.respondWith(
      fetch(event.request).then(response => {
        if (response && response.status === 200) { const clone = response.clone(); caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone)); }
        return response;
      }).catch(async () => (await caches.match(event.request)) || new Response('', { status: 503 }))
    );
    return;
  }

  // Pictures, styles and scripts: show the saved copy right away, then refresh it in the background
  event.respondWith(
    caches.match(event.request).then(cached => {
      const fresh = fetch(event.request).then(response => {
        if (response && response.status === 200) { const clone = response.clone(); caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone)); }
        return response;
      }).catch(() => cached || new Response('', { status: 503 }));
      return cached || fresh;
    })
  );
});

// ── PUSH NOTIFICATIONS (ready for future use) ──
self.addEventListener('push', event => {
  const data = event.data ? event.data.json() : {};
  const title = data.title || '⚡ First Warn Weather Alert';
  const options = {
    body: data.body || 'Tap to check the latest weather update.',
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-96.png',
    tag: 'firstwarnwx-alert',
    renotify: true,
    vibrate: [200, 100, 200],
    data: { url: data.url || '/index.html' }
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

// ── NOTIFICATION CLICK ──
self.addEventListener('notificationclick', event => {
  event.notification.close();
  const url = event.notification.data?.url || '/index.html';
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then(clientList => {
      for (const client of clientList) {
        if (client.url.includes(self.location.origin) && 'focus' in client) {
          client.navigate(url);
          return client.focus();
        }
      }
      return clients.openWindow(url);
    })
  );
});


// ── PUSH: personal alerts from First Warn ──
self.addEventListener('push', event => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) { d = {title: 'First Warn Weather', body: event.data ? event.data.text() : ''}; }
  event.waitUntil(self.registration.showNotification(d.title || 'First Warn Weather', {
    body: d.body || '',
    tag: d.tag || undefined,
    renotify: !!d.tag,
    requireInteraction: !!d.urgent,
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-96.png',
    vibrate: d.urgent ? [300, 120, 300, 120, 300] : [200],
    data: {url: d.url || '/app.html#alerts'}
  }));
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  const url = new URL((event.notification.data && event.notification.data.url) || '/app.html#alerts', self.location.origin).href;
  event.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(list => {
    for (const c of list) { if (c.url.includes('/app.html') && 'focus' in c) { c.navigate(url); return c.focus(); } }
    return clients.openWindow(url);
  }));
});
