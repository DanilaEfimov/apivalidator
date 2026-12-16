
const form = document.getElementById("check-form");
const targetInput = document.getElementById("target");
const requestInput = document.getElementById("request");

const runButton = document.getElementById("run-check");
const resultStatus = document.getElementById("result-status");
const resultJson = document.getElementById("result-json");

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

function showError(data) {
    resultStatus.textContent = "REQUEST ERROR";
    resultStatus.className = "result-status failed";

    resultJson.innerHTML = "";

    for (const [field, messages] of Object.entries(data)) {
        const group = document.createElement("div");
        group.className = "result-error";

        const title = document.createElement("strong");
        title.textContent = field;

        const message = document.createElement("span");
        message.textContent = Array.isArray(messages)
            ? messages.join(", ")
            : String(messages);

        group.append(title, message);
        resultJson.appendChild(group);
    }
}

function showVerdict(data) {
    resultJson.innerHTML = "";

    if (data.verdict === true) {
        resultStatus.textContent = "PASSED";
        resultStatus.className = "result-status passed";
    } else {
        resultStatus.textContent = "FAILED";
        resultStatus.className = "result-status failed";
    }

    if (data.reason) {
        const reason = document.createElement("p");
        reason.className = "result-reason";
        reason.textContent = Array.isArray(data.reason)
            ? data.reason.join("\n")
            : String(data.reason);

        resultJson.appendChild(reason);
    }
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    runButton.disabled = true;
    runButton.textContent = "Running...";

    resultStatus.textContent = "Processing...";
    resultStatus.className = "result-status";
    resultJson.innerHTML = "";

    const payload = {
        target: targetInput.value.trim(),
        request: requestInput.value
    };

    try {
        const response = await fetch("/api/checks", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCookie("csrftoken")
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        console.log("CHECK RESPONSE:", data);

        if (!response.ok) {
            showError(data);
        } else {
            showVerdict(data);
        }

    } catch (error) {
        resultStatus.textContent = "NETWORK ERROR";
        resultStatus.className = "result-status failed";
        resultJson.textContent = error.message;

    } finally {
        runButton.disabled = false;
        runButton.textContent = "Run check";
    }
});
