self.addEventListener('install',e=>{self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(self.clients.claim())});
self.addEventListener('push',e=>{
  let d={title:'🔔 ADVOCACIA PRO',body:'Resumo diário de prazos, audiências e movimentações.',url:'/'};
  try{if(e.data)d={...d,...e.data.json()}}catch(_){try{d.body=e.data.text()}catch(__){}}
  e.waitUntil(self.registration.showNotification(d.title,{
    body:d.body,icon:'/icon.svg',badge:'/icon.svg',vibrate:[200,100,200,100,300],
    tag:'advocacia-pro-diario',renotify:true,data:{url:d.url||'/'}
  }));
});
self.addEventListener('notificationclick',e=>{
  e.notification.close();
  const url=(e.notification.data&&e.notification.data.url)||'/';
  e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{
    for(const c of cs){if('focus' in c){c.navigate(url);return c.focus()}}
    return self.clients.openWindow(url);
  }));
});
