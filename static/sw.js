// Garde la coque de l'application (pages, styles, scripts, polices) pour l'ouvrir sans réseau.
// Le réseau passe toujours en premier : la copie locale ne sert que lorsqu'il manque. Aucune donnée du CRM n'est gardée ici.
const CACHE = 'crm-coque-v3';
const COQUE = ['/', '/app.css', '/fonts/inter-latin-wght-normal.woff2', '/fonts/b612-latin-400-normal.woff2', '/fonts/b612-latin-700-normal.woff2', ...['app', 'noyau', 'relation', 'developpement', 'exploitation', 'analyse', 'plateforme', 'portail', 'pilotage', 'carte', 'qr', 'qrcode', 'v3', 'v3param', 'v3dev', 'v3ops', 'v3mkt', 'v3plat', 'v3fin', 'v3carte', 'horsligne'].map(f => `/js/${f}.js`)];
self.addEventListener('install', ev => { ev.waitUntil(caches.open(CACHE).then(c => c.addAll(COQUE)).then(() => self.skipWaiting())) });
self.addEventListener('activate', ev => { ev.waitUntil(caches.keys().then(l => Promise.all(l.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())) });
self.addEventListener('fetch', ev => {
  const r = ev.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api/') || u.pathname.startsWith('/fichier/')) return;
  ev.respondWith(fetch(r).then(rep => { if (rep.ok) { const copie = rep.clone(); caches.open(CACHE).then(c => c.put(r, copie)) } return rep }).catch(() => caches.match(r).then(m => m || (r.mode === 'navigate' ? caches.match('/') : Response.error()))))
});
