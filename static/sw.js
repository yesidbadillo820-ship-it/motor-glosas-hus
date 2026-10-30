// Service Worker para Motor Glosas HUS - cache shell + estrategia red-primero para datos.
// ⚠ IMPORTANTE: subir la versión del cache cada vez que cambie el HTML/CSS/JS
//   estático para que los clientes existentes reciban la nueva versión.
//   (Desde la v14 el CSS y el JS de /static/ van red-primero y llegan solos;
//   las imágenes y las letras siguen saliendo del caché y sí lo necesitan.)
// v9 (07-10-2026): el cambio de nombre borra, en cada navegador, las
// respuestas de la API que la v8 guardó por error (ver abajo).
// v10 (27-10-2026): llega static/tema-halloween.css (el disfraz de Halloween)
// y cambia el JavaScript del tema festivo en index.html.
// v11 (27-10-2026): llega static/tema-navidad.css (el disfraz de Navidad, del
// 1 de noviembre al 25 de diciembre) y cambia otra vez el tema festivo.
// v12 (28-10-2026): llega static/tema-disfraz-comun.css (lo común a todo
// disfraz) y cambian las dos hojas de disfraz y el tema festivo.
// v13 (28-10-2026): llega static/temas-festivos.js (qué tema va, el mismo
// para el motor y la Pre-auditoría), la Navidad va hasta el 31 de diciembre
// y las tres hojas de disfraz traen lo de la Pre-auditoría.
// v14 (28-10-2026, MP-14): las hojas de estilo y el JavaScript de /static/ pasan
// a RED-primero (ver abajo, «la cabecera azul»), y llega static/version-nueva.js
// (la página se recarga sola al llegar una versión nueva). El nombre nuevo
// borra, en cada navegador, las copias viejas que el v13 seguía sirviendo.
// v15 (30-10-2026): las páginas piden cada .css y .js con su huella
// (/static/v2/v2-base.js?v=3f9a01c2d4, app/core/estaticos.py). Al guardar una
// huella nueva se borran las de antes del mismo archivo, y el nombre nuevo
// borra lo que guardó la v14: la página se quedaba en «Cargando…» hasta F5.
const CACHE = 'hus-glosas-v15';
const RUNTIME_CACHE = 'hus-runtime-v1';
const SHELL = [
  '/',
  '/manifest.webmanifest',
];

// Whitelist de endpoints API que se pueden cachear (read-only, datos
// poco volatiles). Cuando estamos offline servimos lo cacheado.
const CACHEABLE_API_PATTERNS = [
  /^\/usuarios\/yo$/,
  /^\/usuarios\/yo\/heatmap/,
  /^\/contratos\/?$/,
  /^\/cups\/buscar/,
  /^\/snippets$/,
  /^\/presets-filtros$/,
  /^\/notificaciones\/badge$/,
  /^\/version$/,
  /^\/health$/,
];

// Lo único que puede salir del caché sin preguntarle al servidor.
const ESTATICO = /\.(?:css|js|mjs|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|otf|webmanifest|map)$/i;
// Las hojas de estilo y el JavaScript: esos van RED-primero (28-10-2026).
const CODIGO = /\.(?:css|js|mjs)$/i;

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => k !== CACHE && k !== RUNTIME_CACHE).map((k) => caches.delete(k))
    ))
  );
  self.clients.claim();
});

// ─── PUSH NOTIFICATIONS (Tier 4 #15) ──────────────────────────────
self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (_) {
    data = { title: 'Motor Glosas HUS', body: event.data ? event.data.text() : '' };
  }
  const title = data.title || 'Motor Glosas HUS';
  const opts = {
    body: data.body || '',
    icon: data.icon || '/static/icon-192.png',
    badge: data.badge || '/static/icon-192.png',
    tag: data.tag || 'motor-glosas',
    data: { url: data.url || '/' },
    requireInteraction: data.requireInteraction || false,
  };
  event.waitUntil(self.registration.showNotification(title, opts));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil(
    self.clients.matchAll({ type: 'window' }).then((wins) => {
      for (const w of wins) {
        if (w.url.includes(url) && 'focus' in w) return w.focus();
      }
      if (self.clients.openWindow) return self.clients.openWindow(url);
    })
  );
});

// ─── SYNC OFFLINE (Tier 4 #18 stub) ────────────────────────────────
self.addEventListener('sync', (event) => {
  if (event.tag === 'flush-drafts') {
    // Hook futuro: empujar drafts pendientes guardados en IndexedDB
  }
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // API endpoints CACHEABLES (read-only, datos relativamente estables):
  // estrategia stale-while-revalidate. Sirve lo cacheado al instante,
  // refresca en background. Si esta offline, cacheado salva el dia.
  if (CACHEABLE_API_PATTERNS.some((p) => p.test(url.pathname))) {
    e.respondWith(
      caches.open(RUNTIME_CACHE).then(async (cache) => {
        const cached = await cache.match(req);
        const fetchPromise = fetch(req).then((networkResp) => {
          if (networkResp && networkResp.ok) {
            cache.put(req, networkResp.clone()).catch(() => {});
          }
          return networkResp;
        }).catch(() => cached);
        return cached || fetchPromise;
      })
    );
    return;
  }

  // La API va SIEMPRE a la red. 07-10-2026: aquí había una lista de rutas
  // «red-primero» (/glosas, /analizar…), y todo lo que no estuviera en ella
  // caía abajo, en la regla de las imágenes: «del caché primero». Así /bots,
  // /radicacion, /lotes, /alertas/vencimientos o /autopilot mostraban la
  // respuesta ANTERIOR —a veces la de la visita del día antes— y se ponían
  // al día por detrás: cada refresco iba un paso atrás. Ahora solo se cachea
  // lo que de verdad es estático.
  const esEstatico = url.pathname.startsWith('/static/') || ESTATICO.test(url.pathname);

  // Documentos HTML (páginas): RED-primero, con fallback al cache si no hay
  // red. Esto garantiza que cambios recién desplegados se reflejen al instante
  // sin obligar al usuario a limpiar caché.
  const acceptsHTML = (req.headers.get('accept') || '').includes('text/html');
  const esPagina = req.mode === 'navigate' || acceptsHTML;
  if (esPagina) {
    e.respondWith(
      fetch(req).then((networkResp) => {
        if (networkResp && networkResp.ok) {
          const clone = networkResp.clone();
          caches.open(CACHE).then((c) => c.put(req, clone)).catch(() => {});
        }
        return networkResp;
      }).catch(() => caches.match(req).then((cached) => {
        if (cached) return cached;
        // Offline fallback: pagina inline que avisa
        return new Response(
          '<!doctype html><html><head><meta charset="utf-8"><title>Sin conexion</title>'+
          '<style>body{font-family:system-ui,sans-serif;background:#0b1220;color:#f1f5f9;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:1rem;text-align:center}'+
          '.box{max-width:400px}h1{font-size:1.5rem;margin:0 0 .5rem}p{color:#94a3b8;line-height:1.5}'+
          'button{margin-top:1rem;background:#0ea5e9;color:#fff;border:0;padding:.65rem 1.2rem;border-radius:8px;cursor:pointer;font-size:.85rem}</style>'+
          '</head><body><div class="box"><h1>Sin conexion</h1>'+
          '<p>Estas offline. El motor necesita internet para responder glosas, pero los datos cacheados siguen disponibles.</p>'+
          '<button onclick="location.reload()">Reintentar</button></div></body></html>',
          { headers: { 'Content-Type': 'text/html; charset=utf-8' } }
        );
      }))
    );
    return;
  }

  if (!esEstatico) return; // la API: que la maneje el navegador, sin caché

  // LA CABECERA AZUL (28-10-2026, MP-14). Las hojas de estilo y el JavaScript
  // de /static/ salían «del caché primero» y se ponían al día por detrás, como
  // las imágenes. Así la PRIMERA recarga después de una versión nueva traía la
  // página nueva con los estilos viejos: ese día, después de fusionar el tema
  // de Halloween, la Pre-auditoría le salió a Yesid con la cabecera azul de
  // siempre, y solo una segunda recarga la disfrazaba.
  //
  // Ahora van RED-primero, como las páginas, y con 'no-cache': el navegador le
  // pregunta al motor aunque tenga su copia (si no cambió, el motor contesta
  // «304, sigue igual» y no se baja de nuevo). El caché queda solo para cuando
  // no hay red. Las imágenes y las letras siguen como estaban: cambian poco y
  // pesan más.
  //
  // Ojo: por el túnel, Cloudflare guarda su propia copia y no hace caso del
  // 'no-cache' que pide el navegador. Lo que sí respeta es lo que dice el
  // motor: por eso el motor sirve el CSS y el JS con «Cache-Control:
  // no-cache» (app/core/estaticos.py, revisión del 28-10).
  if (url.pathname.startsWith('/static/') && CODIGO.test(url.pathname)) {
    e.respondWith(
      fetch(req, { cache: 'no-cache' })
        .catch(() => fetch(req))
        .then((networkResp) => {
          if (networkResp && networkResp.ok) {
            const clone = networkResp.clone();
            caches.open(CACHE).then((c) => {
              c.put(req, clone);
              // Con huella, la copia de antes del mismo archivo ya no sirve.
              if (url.search) {
                c.keys().then((llaves) => llaves.forEach((k) => {
                  const u = new URL(k.url);
                  if (u.pathname === url.pathname && u.search !== url.search) c.delete(k);
                }));
              }
            }).catch(() => {});
            return networkResp;
          }
          // El motor contestó con error (por ejemplo, reiniciándose): mejor la
          // copia que había que una página sin estilos.
          return caches.match(req).then((cached) => cached || networkResp);
        })
        .catch(() => caches.match(req).then((cached) => cached || Response.error()))
    );
    return;
  }

  // Estáticos (imágenes, fuentes, íconos): cache-first con actualización
  // en segundo plano.
  e.respondWith(
    caches.match(req).then((cached) => {
      const fetchPromise = fetch(req).then((networkResp) => {
        if (networkResp && networkResp.ok) {
          const clone = networkResp.clone();
          caches.open(CACHE).then((c) => c.put(req, clone)).catch(() => {});
        }
        return networkResp;
      }).catch(() => cached);
      return cached || fetchPromise;
    })
  );
});
