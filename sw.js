/*
  GRAM585 PWA service worker — lightweight shell only.
  - HTML, prices, gold rate (금시세), ITEMS data and product photos are NEVER cached:
    every one of them goes straight to the network, so the newest price / photo always shows.
  - Only the tiny app shell (manifest + PWA icons) is cached, for instant start and a branded offline notice.
*/
const VERSION = "gram585-shell-v1";
const SHELL_CACHE = VERSION + "-shell";
const SHELL_ASSETS = [
  "/manifest.json",
  "/assets/icon-192.png",
  "/assets/icon-512.png",
  "/assets/apple-touch-icon.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE)
      .then((cache) => Promise.all(
        SHELL_ASSETS.map((url) =>
          fetch(new Request(url, { cache: "reload" }))
            .then((res) => (res && res.ok ? cache.put(url, res) : null))
            .catch(() => null)
        )
      ))
      .catch(() => null)
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== SHELL_CACHE).map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

/* Branded offline fallback for page navigations (shown only when the network is unreachable). */
const OFFLINE_HTML = '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">' +
  '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">' +
  '<meta name="theme-color" content="#551722"><title>GRAM585 — 오프라인</title>' +
  '<style>' +
  'html,body{margin:0;height:100%;background:#1a1012;color:#F6EBD6;font-family:-apple-system,BlinkMacSystemFont,"Pretendard","Noto Sans KR",sans-serif;}' +
  'main{min-height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:32px 24px;box-sizing:border-box;}' +
  '.mark{width:74px;height:74px;border-radius:18px;border:1px solid rgba(212,180,122,.6);background:linear-gradient(160deg,#5E1B27,#2E0B13);display:flex;align-items:center;justify-content:center;margin-bottom:22px;}' +
  '.mark i{display:block;width:14px;height:14px;transform:rotate(45deg);background:linear-gradient(135deg,#F1DCB0,#C9A467);}' +
  '.k{font-size:11px;letter-spacing:.32em;color:#D4B47A;margin:0 0 10px;}' +
  'h1{font-size:21px;font-weight:600;margin:0 0 10px;letter-spacing:-.01em;}' +
  'p{font-size:13px;line-height:1.7;color:rgba(246,235,214,.78);margin:0 0 24px;max-width:300px;}' +
  'button{height:44px;padding:0 22px;border:1px solid rgba(212,180,122,.7);border-radius:999px;background:linear-gradient(180deg,#EBD2A0,#C9A467);color:#3A0F18;font-size:13px;font-weight:700;cursor:pointer;}' +
  '</style></head><body><main>' +
  '<div class="mark" aria-hidden="true"><i></i></div>' +
  '<p class="k">GRAM585</p>' +
  '<h1>지금은 오프라인이에요</h1>' +
  '<p>인터넷에 연결되면 최신 금시세와 상품 가격이 그대로 다시 열려요. 연결을 확인한 뒤 다시 시도해 주세요.</p>' +
  '<button type="button" onclick="location.reload()">다시 시도</button>' +
  '</main></body></html>';

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  /* 1) Page navigations: network-first, never stored. Offline → branded notice. */
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req, { cache: "no-store" }).catch(() =>
        new Response(OFFLINE_HTML, {
          status: 503,
          statusText: "Offline",
          headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" }
        })
      )
    );
    return;
  }

  /* 2) App shell only (manifest + icons): cache-first with a quiet background refresh. */
  const shellPath = url.pathname;
  if (SHELL_ASSETS.indexOf(shellPath) !== -1) {
    event.respondWith(
      caches.open(SHELL_CACHE).then((cache) =>
        cache.match(shellPath).then((cached) => {
          const refresh = fetch(req)
            .then((res) => {
              if (res && res.ok) cache.put(shellPath, res.clone());
              return res;
            })
            .catch(() => null);
          return cached || refresh.then((res) => res || new Response("", { status: 504 }));
        })
      )
    );
    return;
  }

  /* 3) Everything else (index.html, prices, gold rate, product & hero photos):
        no respondWith → plain network request, always the newest bytes. */
});
