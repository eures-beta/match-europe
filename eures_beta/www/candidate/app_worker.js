// No fetch handler and no offline cache: candidate pages stay private.
self.addEventListener('install', (event) => {
  event.waitUntil(self.skipWaiting());
});
self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener('push', (event) => {
  // Neutral lock-screen content. The authenticated app determines what can be read.
  event.waitUntil(self.registration.showNotification('Match Europe'));
});
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(new URL('./open/', self.registration.scope).href));
});
