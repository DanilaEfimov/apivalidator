
const PLAYGROUND_URL = "/api/playground";

const form = document.getElementById("playground-form");
const ruleInput = document.getElementById("rule-source");
const requestInput = document.getElementById("http-request");

const runButton = document.getElementById("run-button");
const requestStatus = document.getElementById("request-status");

const resultPlaceholder = document.getElementById("result-placeholder");
const resultContent = document.getElementById("result-content");
const resultVerdict = document.getElementById("result-verdict");
const resultReasons = document.getElementById("result-reasons");

const csrfToken = document.querySelector(
    "[name=csrfmiddlewaretoken]"
)?.value;


function normalizeMessages(value) {
    if (value === null || value === undefined) {
        return ["No details available."];
    }

    if (Array.isArray(value)) {
        return value.flatMap(normalizeMessages);
    }

    if (typeof value === "object") {
        return Object.entries(value).flatMap(([field, messages]) => {
            return normalizeMessages(messages).map(
                message => `${field}: ${message}`
            );
        });
    }

    return [String(value)];
}


function showResult(verdict, reasons) {
    resultPlaceholder.classList.add("hidden");
    resultContent.classList.remove("hidden");

    resultVerdict.className = "result-verdict";

    if (verdict === true) {
        resultVerdict.classList.add("success");
        resultVerdict.textContent = "PASSED";
    } else if (verdict === false) {
        resultVerdict.classList.add("failure");
        resultVerdict.textContent = "FAILED";
    } else {
        resultVerdict.classList.add("error");
        resultVerdict.textContent = "ERROR";
    }

    resultReasons.replaceChildren();

    const messages = normalizeMessages(reasons);

    for (const message of messages) {
        const item = document.createElement("li");
        item.textContent = message;
        resultReasons.appendChild(item);
    }
}


async function runValidation(event) {
    event.preventDefault();

    const source = ruleInput.value;
    const rawRequest = requestInput.value;

    if (!source.trim()) {
        requestStatus.textContent = "Enter a DSL rule.";
        ruleInput.focus();
        return;
    }

    if (!rawRequest.trim()) {
        requestStatus.textContent = "Enter an HTTP request.";
        requestInput.focus();
        return;
    }

    runButton.disabled = true;
    requestStatus.textContent = "Running validation...";

    resultContent.classList.add("hidden");
    resultPlaceholder.classList.remove("hidden");
    resultPlaceholder.textContent = "Waiting for the result...";

    try {
        const response = await fetch(PLAYGROUND_URL, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify({
                source: source,
                request: rawRequest,
            }),
        });

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error(
                `Server returned an invalid response (${response.status}).`
            );
        }

        if (!response.ok) {
            showResult(null, data);
            requestStatus.textContent = "Validation request failed.";
            return;
        }

        showResult(
            data.verdict,
            data.reason
        );

        requestStatus.textContent = "Validation completed.";

    } catch (error) {
        showResult(null, [error.message]);
        requestStatus.textContent = "Could not execute validation.";

    } finally {
        runButton.disabled = false;
    }
}


form.addEventListener("submit", runValidation);
