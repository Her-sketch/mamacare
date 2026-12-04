(() => {
  // Lightweight realtime refresh: poll the notifications API for the current
  // user and reload the page when a new unread notification appears
  // (so appointment dashboards reflect new proposals, accept/reject results,
  // status changes, etc. without a manual refresh).
  let knownUnread = null;
  const isDashboardPage = () => {
    const path = window.location.pathname;
    return path.indexOf("/patient") !== -1 || path.indexOf("/provider") !== -1;
  };
  const poll = async () => {
    try {
      const response = await fetch("/api/notifications?unread_only=true&limit=1", {headers: {"Accept": "application/json"}});
      if (!response.ok) return;
      const data = await response.json();
      if (!data || typeof data.unread_count !== "number") return;
      if (knownUnread !== null && data.unread_count > knownUnread && isDashboardPage()) {
        window.location.reload();
      }
      knownUnread = data.unread_count;
    } catch (error) {
      // ignore polling errors
    }
  };
  setInterval(poll, 5000);
})();
