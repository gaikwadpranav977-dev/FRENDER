document.addEventListener('DOMContentLoaded', () => {
    console.log('FRENDER universe initialized.');

    const photoInput = document.getElementById('id_profile_photo');
    const previewImage = document.getElementById('preview-image');
    const previewLabel = document.getElementById('preview-label');

    if (photoInput && previewImage && previewLabel) {
        photoInput.addEventListener('change', () => {
            const file = photoInput.files[0];

            if (!file) {
                return;
            }

            if (!file.type.startsWith('image/')) {
                photoInput.value = '';
                alert('Please choose a valid image file.');
                return;
            }

            const reader = new FileReader();

            reader.onload = (event) => {
                previewImage.src = event.target.result;
                previewImage.hidden = false;
                previewLabel.textContent = 'Selected photo preview';
            };

            reader.readAsDataURL(file);
        });
    }
});


// FRENDER live notification updates
document.addEventListener("DOMContentLoaded", () => {
    const badge = document.getElementById("notification-badge");
    if (!badge || window.FRENDER_NOTIFICATION_SOCKET) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const socketUrl = `${protocol}//${window.location.host}/ws/notifications/`;
    let reconnectDelay = 1500;

    const updateBadge = (count) => {
        const safeCount = Math.max(0, Number(count) || 0);
        badge.textContent = safeCount > 99 ? "99+" : String(safeCount);
        badge.hidden = safeCount === 0;
    };

    const showNotificationToast = (notification) => {
        let toast = document.getElementById("frender-notification-toast");
        if (!toast) {
            toast = document.createElement("div");
            toast.id = "frender-notification-toast";
            toast.className = "frender-notification-toast";
            toast.setAttribute("role", "status");
            document.body.appendChild(toast);
        }

        toast.replaceChildren();

        const title = document.createElement("strong");
        title.textContent = notification.actor_username || "FRENDER";

        const message = document.createElement("span");
        message.textContent = ` ${notification.message || "sent you a notification."}`;

        const link = document.createElement("a");
        link.href = notification.target_url || "/notifications/";
        link.textContent = "View";

        toast.append(title, message, link);
        toast.classList.add("is-visible");

        window.clearTimeout(toast.hideTimer);
        toast.hideTimer = window.setTimeout(() => {
            toast.classList.remove("is-visible");
        }, 6000);
    };

    const appendNotificationToList = (notification) => {
        const list = document.getElementById("notification-list");
        if (!list || !notification.id) return;
        if (list.querySelector(`[data-notification-id="${notification.id}"]`)) return;

        list.querySelector(".notifications-empty")?.remove();

        const item = document.createElement("article");
        item.className = "notification-item is-unread";
        item.dataset.notificationId = notification.id;

        const avatar = document.createElement("div");
        avatar.className = "notification-avatar";
        avatar.textContent = (notification.actor_username || "F").charAt(0).toUpperCase();

        const content = document.createElement("div");
        content.className = "notification-content";

        const text = document.createElement("p");
        const actor = document.createElement("strong");
        actor.textContent = notification.actor_username || "Someone";
        text.append(actor, document.createTextNode(` ${notification.message || "sent you a notification."}`));

        const time = document.createElement("time");
        time.textContent = "Just now";
        content.append(text, time);

        const actions = document.createElement("div");
        actions.className = "notification-actions";

        const open = document.createElement("a");
        open.className = "notification-open-link";
        open.href = notification.target_url || "/notifications/";
        open.textContent = "Open";
        actions.append(open);

        item.append(avatar, content, actions);
        list.prepend(item);
    };

    const connect = () => {
        const socket = new WebSocket(socketUrl);
        window.FRENDER_NOTIFICATION_SOCKET = socket;

        socket.addEventListener("open", () => {
            reconnectDelay = 1500;
        });

        socket.addEventListener("message", (event) => {
            let data;
            try {
                data = JSON.parse(event.data);
            } catch {
                return;
            }

            if (data.type === "unread_count") {
                updateBadge(data.count);
            } else if (data.type === "notification_created") {
                updateBadge(data.unread_count);
                appendNotificationToList(data.notification || {});
                showNotificationToast(data.notification || {});
            }
        });

        socket.addEventListener("close", () => {
            if (window.FRENDER_NOTIFICATION_SOCKET === socket) {
                window.FRENDER_NOTIFICATION_SOCKET = null;
            }
            window.setTimeout(connect, reconnectDelay);
            reconnectDelay = Math.min(reconnectDelay * 2, 15000);
        });

        socket.addEventListener("error", () => socket.close());
    };

    connect();
});
