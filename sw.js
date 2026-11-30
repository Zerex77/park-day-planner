/* Park Day Planner offline cache: the app shell loads from cache when there's no signal; data refreshes whenever online. */
const V="pdp-v27",SHELL=["./","index.html","concierge/","manifest.json","icon-180.png","icon-512.png"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).catch(()=>{}));self.skipWaiting()});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{const r=e.request;if(r.method!=="GET")return;const u=new URL(r.url);
 if(u.origin!==location.origin){return}
 /* network first, cache as fallback: always fresh when online, still opens offline */
 e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(V).then(c=>c.put(r,cp))}return res}).catch(()=>caches.match(r,{ignoreSearch:u.pathname.endsWith("/")||u.pathname.endsWith(".html")}).then(m=>m||caches.match(u.pathname.includes("/concierge/")?"concierge/":"index.html"))))});
