/* Park Day Planner offline cache: the app shell loads from cache when there's no signal; data refreshes whenever online. */
const V="pdp-v28",SHELL=["./","index.html","concierge/","manifest.json","icon-180.png","icon-512.png","data/menus.json","data/locations.json","data/history.json","data/vq.json","data/vq_live.json"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(V).then(c=>Promise.all(SHELL.map(u=>c.add(u).catch(()=>{})))));self.skipWaiting()});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{const r=e.request;if(r.method!=="GET")return;const u=new URL(r.url);
 if(u.origin!==location.origin){return}
 /* network first, cache as fallback: always fresh when online, still opens offline */
 e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(V).then(c=>c.put(r,cp))}return res}).catch(()=>caches.match(r,{ignoreSearch:u.pathname.endsWith("/")||u.pathname.endsWith(".html")}).then(m=>m||caches.match(u.pathname.includes("/concierge/")?"concierge/":"index.html"))))});
/* phone alerts (Web Push) */
self.addEventListener("push",e=>{let d={};try{d=e.data.json()}catch(x){d={title:"Park Day",body:e.data&&e.data.text()}}
 e.waitUntil(self.registration.showNotification(d.title||"Park Day",{body:d.body||"",icon:"icon-180.png",badge:"icon-180.png",data:{url:d.url||"./"},tag:d.title,renotify:true}))});
self.addEventListener("notificationclick",e=>{e.notification.close();const u=new URL(e.notification.data?.url||"./",self.registration.scope).href;
 e.waitUntil(clients.matchAll({type:"window",includeUncontrolled:true}).then(L=>{const c=L.find(c=>c.url.startsWith(self.registration.scope));if(c){c.navigate(u).catch(()=>{});return c.focus()}return clients.openWindow(u)}))});
