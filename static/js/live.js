(function () {
  if (!document.querySelector('[data-notifications-root]')) return;
  var lastCount = -1;
  function load() {
    fetch('/api/notifications', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data) return;
        if (data.unread_count !== lastCount) {
          lastCount = data.unread_count;
          location.reload();
        }
      })
      .catch(function () {});
  }
  setInterval(load, 5000);
})();