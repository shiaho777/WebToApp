const runtime = new URL(self.registration.scope).pathname;
const cacheName = "wta-runtime-1-" + runtime;
self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(cacheName);
      const page = await fetch(runtime);
      if (!page.ok) throw new Error("Runtime unavailable");
      const html = await page.clone().text();
      await cache.addAll(
        Array.from(
          html.matchAll(/(?:href|src)="(\/(?:js|css)\/[^"]+)"/g),
          (m) => m[1],
        ),
      );
      await cache.put(runtime, page);
      await self.skipWaiting();
    })(),
  );
});
self.addEventListener("activate", (event) =>
  event.waitUntil(self.clients.claim()),
);
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || event.request.method !== "GET")
    return;
  if (url.pathname !== runtime && !/^\/(css|js)\//.test(url.pathname)) return;
  event.respondWith(
    (async () => {
      const cache = await caches.open(cacheName);
      const key = url.pathname === runtime ? runtime : url.href;
      try {
        const result = await fetch(event.request);
        if (result.ok) await cache.put(key, result.clone());
        if (result.status < 500) return result;
      } catch {}
      return (await cache.match(key)) || Response.error();
    })(),
  );
});
