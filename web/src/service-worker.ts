/// <reference types="@sveltejs/kit" />
/// <reference no-default-lib="true"/>
/// <reference lib="esnext" />
/// <reference lib="webworker" />

import { build, files, version } from '$service-worker';

const sw = self as unknown as ServiceWorkerGlobalScope;

const CACHE_NAME = `tonado-${version}`;

// Assets to pre-cache: built JS/CSS + static files
const PRECACHE = [...build, ...files];

// nginx answers a missing file with the start page (HTTP 200, text/html). Such a
// reply must never be stored for a script, style or image: it would stay in the
// cache and the app would stay blank (seen while a box was updating).
function isAppShellFallback(request: Request, response: Response): boolean {
	return (
		request.mode !== 'navigate' &&
		(response.headers.get('content-type') ?? '').includes('text/html')
	);
}

sw.addEventListener('install', (event) => {
	event.waitUntil(
		caches
			.open(CACHE_NAME)
			.then((cache) =>
				Promise.all(
					PRECACHE.map(async (path) => {
						const request = new Request(path);
						const response = await fetch(request);
						if (!response.ok || isAppShellFallback(request, response)) {
							throw new Error(`Precache failed for ${path}`);
						}
						await cache.put(request, response);
					}),
				),
			)
			.then(() => sw.skipWaiting()),
	);
});

sw.addEventListener('activate', (event) => {
	event.waitUntil(
		caches.keys().then((keys) =>
			Promise.all(
				keys
					.filter((key) => key !== CACHE_NAME)
					.map((key) => caches.delete(key)),
			),
		).then(() => sw.clients.claim()),
	);
});

sw.addEventListener('fetch', (event) => {
	const url = new URL(event.request.url);

	// Skip non-http(s) schemes (chrome-extension, etc.)
	if (url.protocol !== 'http:' && url.protocol !== 'https:') {
		return;
	}

	// Cross-origin requests (the setup wizard probes other hosts for the box)
	// are none of the cache's business.
	if (url.origin !== sw.location.origin) {
		return;
	}

	// Skip API requests and WebSocket — always go to network
	if (url.pathname.startsWith('/api') || url.pathname === '/ws') {
		return;
	}

	// For app shell and assets: cache-first, fallback to network
	if (event.request.method === 'GET') {
		event.respondWith(
			caches.match(event.request).then((cached) => {
				if (cached) return cached;

				return fetch(event.request).then((response) => {
					// Cache successful responses
					if (response.ok && !isAppShellFallback(event.request, response)) {
						const clone = response.clone();
						caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
					}
					return response;
				});
			}).catch(() => {
				// Offline fallback: return the app shell
				if (event.request.mode === 'navigate') {
					return caches.match('/index.html') as Promise<Response>;
				}
				return new Response('Offline', { status: 503 });
			}),
		);
	}
});
