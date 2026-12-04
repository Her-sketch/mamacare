(() => {
  const root = document.querySelector("[data-notifications-root]");
  if (!root) return;

  const trigger = root.querySelector(".notification-trigger");
  const panel = root.querySelector("[data-notification-panel]");
  const count = root.querySelector("[data-notification-count]");
  const list = root.querySelector("[data-notification-list]");
  const feedback = root.querySelector("[data-notification-feedback]");
  const readAll = root.querySelector("[data-notification-read-all]");
  const heading = root.querySelector(".notification-panel-heading");
  let loading = false;
  let hasLoadedOnce = false;
  let knownIds = new Set();
  let soundEnabled = false;
  let audioContext = null;

  const setFeedback = (message) => { feedback.textContent = message || ""; };
  const formatDate = (value) => {
    if (!value) return "";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString([], {dateStyle:"medium", timeStyle:"short"});
  };
  const updateCount = (value) => {
    const total = Math.max(0, Number(value) || 0);
    count.textContent = total > 99 ? "99+" : String(total);
    count.hidden = total === 0;
    readAll.disabled = total === 0;
  };

  // Browsers require a user gesture before audio can play. The control below
  // creates/resumes the AudioContext from that gesture.
  const soundButton = document.createElement("button");
  soundButton.type = "button";
  soundButton.className = "notification-sound-toggle";
  soundButton.textContent = "Enable sound";
  soundButton.setAttribute("aria-pressed", "false");
  heading.append(soundButton);

  const enableAudio = async () => {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) {
      setFeedback("This browser does not support notification sounds.");
      return false;
    }
    if (!audioContext) audioContext = new AudioContextClass();
    if (audioContext.state === "suspended") await audioContext.resume();
    soundEnabled = true;
    soundButton.textContent = "Sound on";
    soundButton.setAttribute("aria-pressed", "true");
    return true;
  };

  const playWaterDrop = () => {
    if (!soundEnabled || !audioContext || audioContext.state !== "running") return;
    const now = audioContext.currentTime;
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = "sine";
    oscillator.frequency.setValueAtTime(1150, now);
    oscillator.frequency.exponentialRampToValueAtTime(520, now + 0.19);
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(0.18, now + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.24);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.start(now);
    oscillator.stop(now + 0.25);
  };

  soundButton.addEventListener("click", async () => {
    if (soundEnabled) {
      soundEnabled = false;
      soundButton.textContent = "Enable sound";
      soundButton.setAttribute("aria-pressed", "false");
      return;
    }
    await enableAudio();
    if (soundEnabled) playWaterDrop();
  });

  const showToast = (item) => {
    let toast = document.querySelector(".notification-toast");
    if (!toast) {
      toast = document.createElement("aside");
      toast.className = "notification-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      document.body.append(toast);
    }
    const title = document.createElement("strong");
    title.textContent = item.title || "New MamaCare notification";
    const message = document.createElement("span");
    message.textContent = item.message || "You have a new appointment update.";
    const open = document.createElement("button");
    open.type = "button";
    open.textContent = "View";
    open.addEventListener("click", () => {
      panel.hidden = false;
      trigger.setAttribute("aria-expanded", "true");
      loadNotifications();
      toast.remove();
    });
    toast.replaceChildren(title, message, open);
    toast.classList.add("is-visible");
    playWaterDrop();
    window.clearTimeout(toast.dismissTimer);
    toast.dismissTimer = window.setTimeout(() => {
      toast.classList.remove("is-visible");
    }, 7000);
  };

  const render = (items) => {
    list.replaceChildren();
    if (!items.length) {
      setFeedback("You're all caught up. New appointment updates will appear here.");
      return;
    }
    setFeedback("");
    items.forEach((item) => {
      const article = document.createElement("article");
      article.className = "notification-item" + (item.is_read ? "" : " is-unread");
      const heading = document.createElement("h3");
      heading.textContent = item.title || "MamaCare update";
      const message = document.createElement("p");
      message.textContent = item.message || "";
      const time = document.createElement("time");
      time.textContent = formatDate(item.created_at);
      const mark = document.createElement("button");
      mark.type = "button";
      mark.textContent = item.is_read ? "" : "Mark read";
      mark.disabled = Boolean(item.is_read);
      mark.setAttribute("aria-label", "Mark notification as read");
      mark.addEventListener("click", async () => {
        mark.disabled = true;
        try {
          const response = await fetch("/api/notifications/" + encodeURIComponent(item.id) + "/read", {
            method:"POST", headers:{"Accept":"application/json"}
          });
          if (!response.ok) throw new Error("Could not update this notification.");
          await loadNotifications();
        } catch (error) {
          mark.disabled = false;
          setFeedback(error.message);
        }
      });
      article.append(heading, message, time, mark);
      list.append(article);
    });
  };

  const loadNotifications = async ({silent = false} = {}) => {
    if (loading) return;
    loading = true;
    if (!silent) setFeedback("Loading your updates…");
    try {
      const response = await fetch("/api/notifications", {
        headers:{"Accept":"application/json"},
        cache:"no-store"
      });
      const data = await response.json().catch(() => ({}));
      if (response.status === 401) {
        updateCount(0);
        list.replaceChildren();
        setFeedback("Sign in to view notifications. Your appointment updates are saved to your account.");
        readAll.disabled = true;
        return;
      }
      if (!response.ok) throw new Error(data.error || "Notifications are temporarily unavailable.");
      const items = Array.isArray(data.notifications) ? data.notifications : [];
      updateCount(data.unread_count);

      if (hasLoadedOnce) {
        const freshItems = items.filter((item) => !knownIds.has(String(item.id)));
        freshItems.reverse().forEach((item) => showToast(item));
      } else {
        // On a fresh dashboard load, surface a just-created booking notification
        // (the booking form redirects back to this page).
        const cutoff = Date.now() - 90000;
        const recentUnread = items.filter((item) =>
          !item.is_read && new Date(item.created_at).getTime() >= cutoff
        );
        if (recentUnread.length) showToast(recentUnread[0]);
        hasLoadedOnce = true;
      }
      items.forEach((item) => knownIds.add(String(item.id)));
      render(items);
    } catch (error) {
      if (!silent) setFeedback(error.message || "Notifications are temporarily unavailable.");
    } finally {
      loading = false;
    }
  };

  trigger.addEventListener("click", async () => {
    const isOpen = !panel.hidden;
    panel.hidden = isOpen;
    trigger.setAttribute("aria-expanded", String(!isOpen));
    if (!isOpen) await loadNotifications();
  });
  readAll.addEventListener("click", async () => {
    readAll.disabled = true;
    try {
      const response = await fetch("/api/notifications/read-all", {
        method:"POST", headers:{"Accept":"application/json"}
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || "Could not mark notifications as read.");
      await loadNotifications();
    } catch (error) {
      setFeedback(error.message);
      readAll.disabled = false;
    }
  });
  document.addEventListener("click", (event) => {
    if (!root.contains(event.target) && !panel.hidden && !panel.contains(event.target)) {
      panel.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
    }
  });

  loadNotifications();
  window.setInterval(() => loadNotifications({silent:true}), 12000);
})();