
const devicesList = document.getElementById("devices-list");
const errorElement = document.getElementById("devices-error");

function getCookie(name) {
    const cookies = document.cookie.split(";");

    for (const cookie of cookies) {
        const [key, ...value] = cookie.trim().split("=");

        if (key === name) {
            return decodeURIComponent(value.join("="));
        }
    }

    return null;
}

function formatDate(value) {
    if (!value) {
        return "Unknown";
    }

    return new Date(value).toLocaleString();
}

function createDeviceElement(device) {
    const card = document.createElement("article");
    card.className = "device-card";

    const info = document.createElement("div");
    info.className = "device-info";

    const name = document.createElement("h3");
    name.textContent = device.name;

    const created = document.createElement("p");
    created.textContent = `Added: ${formatDate(device.created_at)}`;

    const lastUsed = document.createElement("p");
    lastUsed.textContent = `Last used: ${formatDate(device.last_used_at)}`;

    info.append(name, created, lastUsed);

    const actions = document.createElement("div");
    actions.className = "device-actions";

    if (device.is_current) {
        const badge = document.createElement("span");
        badge.className = "current-device-badge";
        badge.textContent = "Current device";
        actions.appendChild(badge);
    } else {
        const revokeButton = document.createElement("button");
        revokeButton.className = "revoke-button";
        revokeButton.textContent = "Revoke";

        revokeButton.addEventListener("click", () => {
            revokeDevice(device.device_id, revokeButton);
        });

        actions.appendChild(revokeButton);
    }

    card.append(info, actions);

    return card;
}

async function loadDevices() {
    try {
        const response = await fetch("/api/devices/", {
            credentials: "same-origin"
        });

        if (!response.ok) {
            throw new Error("Could not load devices.");
        }

        const devices = await response.json();

        devicesList.replaceChildren();

        if (devices.length === 0) {
            const message = document.createElement("p");
            message.className = "devices-message";
            message.textContent = "No trusted devices found.";
            devicesList.appendChild(message);
            return;
        }

        devices.forEach(device => {
            devicesList.appendChild(createDeviceElement(device));
        });

    } catch (error) {
        errorElement.textContent = error.message;
    }
}

async function revokeDevice(deviceId, button) {
    if (!confirm("Are you sure you want to revoke this device?")) {
        return;
    }

    button.disabled = true;

    try {
        const response = await fetch(`/api/devices/${deviceId}/`, {
            method: "DELETE",
            credentials: "same-origin",
            headers: {
                "X-CSRFToken": getCookie("csrftoken")
            }
        });

        if (!response.ok) {
            throw new Error("Could not revoke device.");
        }

        await loadDevices();

    } catch (error) {
        errorElement.textContent = error.message;
        button.disabled = false;
    }
}

loadDevices();
