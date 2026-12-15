"use strict";

const SECRET_STORAGE_KEY = "apivalidator.pending_browser_secret";


/**
 * Generate a cryptographically secure browser secret.
 *
 * @returns {string} Hexadecimal representation of 32 random bytes.
 */
function generateBrowserSecret() {
    const bytes = new Uint8Array(32);
    crypto.getRandomValues(bytes);

    return Array.from(bytes)
        .map(byte => byte.toString(16).padStart(2, "0"))
        .join("");
}


/**
 * Initialize the device registration form.
 */
function initializeRegistrationForm() {
    const form = document.querySelector("#registration-form");

    if (!form) {
        return;
    }

    form.addEventListener("submit", () => {
        const secretField = document.querySelector("#id_browser_secret");
        const browserSecret = generateBrowserSecret();

        sessionStorage.setItem(SECRET_STORAGE_KEY, browserSecret);
        secretField.value = browserSecret;
    });
}


/**
 * Initialize the session redemption button.
 */
function initializeSessionRedemption() {
    const button = document.querySelector("#redeem-session");

    if (!button) {
        return;
    }

    const requestId = button.dataset.requestId;
    const redeemUrl = button.dataset.redeemUrl;
    const message = document.querySelector("#redeem-message");

    button.addEventListener("click", async () => {
        const browserSecret = sessionStorage.getItem(SECRET_STORAGE_KEY);

        if (!browserSecret) {
            message.textContent =
                "Browser secret was not found. Please restart registration.";

            return;
        }

        button.disabled = true;
        message.textContent = "Completing registration...";

        try {
            const response = await fetch(redeemUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    request_id: requestId,
                    browser_secret: browserSecret
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.message || JSON.stringify(result)
                );
            }

            sessionStorage.removeItem(SECRET_STORAGE_KEY);

            message.textContent =
                "Registration completed. Your session is now active.";

            button.textContent = "Registration completed";
        } catch (error) {
            message.textContent = error.message;
            button.disabled = false;
        }
    });
}


document.addEventListener("DOMContentLoaded", () => {
    initializeRegistrationForm();
    initializeSessionRedemption();
});
