const CACHE_PREFIX = 'poleznye-ssylki-';
const CACHE_NAME = CACHE_PREFIX + 'v33';
const APP_SHELL = [
    './',
    './index.html',
    './manifest.webmanifest',
    './icon-192.png',
    './icon-512.png',
    './apple-touch-icon.png',
    './admin.html',
    './admin.webmanifest',
    './admin-icon-192.png',
    './admin-icon-512.png',
    './medalgoritmy.html',
    './test-trainer.html',
    './tests/index.json',
    './otvety-indigo-lechebniki.html',
    './otvety-akred-lechebniki.html',
    './otvety-zadachi-akred-lechebniki.html',
    './situatsionnye-zadachi.html',
    './situatsionnye-zadachi-lechebnoe-delo.html',
    './tasks/index.json'
];

self.addEventListener('install', event => {
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then(cache => Promise.allSettled(
                APP_SHELL.map(item => cache.add(new Request(item, { cache: 'reload' })))
            ))
            .then(() => self.skipWaiting())
    );
});

self.addEventListener('activate', event => {
    event.waitUntil((async () => {
        const keys = await caches.keys();
        const upgraded = keys.some(key => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME);
        await Promise.all(
            keys
                .filter(key => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
                .map(key => caches.delete(key))
        );
        await self.clients.claim();
        if (!upgraded) return;
        // An installed iOS PWA can keep its old document while the new worker
        // activates. Reload those windows once so they get the fresh page.
        const pages = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
        await Promise.all(pages.map(client => {
            if (typeof client.navigate !== 'function') return;
            return client.navigate(client.url).catch(() => {});
        }));
    })());
});

self.addEventListener('fetch', event => {
    const request = event.request;
    if (request.method !== 'GET') return;

    const url = new URL(request.url);
    if (url.origin !== self.location.origin) return;

    if (request.mode === 'navigate') {
        event.respondWith(
            // GitHub Pages sends max-age=600. Bypass the browser HTTP cache:
            // otherwise a resumed iOS PWA may keep an old page for a long time.
            fetch(request, { cache: 'no-store' })
                .then(response => {
                    if (response && response.ok) {
                        const copy = response.clone();
                        caches.open(CACHE_NAME).then(cache => cache.put(request, copy));
                    }
                    return response;
                })
                .catch(() =>
                    caches.match(request, { ignoreSearch: true })
                        .then(cached => cached || caches.match('./index.html'))
                )
        );
        return;
    }

    event.respondWith(
        caches.match(request, { ignoreSearch: true }).then(cached => {
            if (cached) return cached;
            return fetch(request).then(response => {
                if (response && response.ok) {
                    const copy = response.clone();
                    caches.open(CACHE_NAME).then(cache => cache.put(request, copy));
                }
                return response;
            });
        })
    );
});
