
const API_URL = "/api/rules";

// DOM elements
const rulesList = document.getElementById("rules-list");
const rulesError = document.getElementById("rules-error");

const editor = document.getElementById("rule-editor");
const editorTitle = document.getElementById("rule-editor-title");

const createButton = document.getElementById("create-rule-button");
const cancelButton = document.getElementById("cancel-rule-button");

const form = document.getElementById("rule-form");
const saveButton = document.getElementById("save-rule-button");

const ruleIdInput = document.getElementById("rule-id");
const ruleNameInput = document.getElementById("rule-name");
const ruleSourceInput = document.getElementById("rule-source");
const ruleActiveInput = document.getElementById("rule-active");

const formError = document.getElementById("rule-form-error");
const nameError = document.getElementById("rule-name-error");
const sourceError = document.getElementById("rule-source-error");


// CSRF token
const csrfToken = document.querySelector(
    "[name=csrfmiddlewaretoken]"
).value;


// API requests
async function apiRequest(url, options = {}) {
    const headers = {
        "Accept": "application/json",
        ...options.headers,
    };

    if (options.body) {
        headers["Content-Type"] = "application/json";
    }

    if (options.method && options.method !== "GET") {
        headers["X-CSRFToken"] = csrfToken;
    }

    const response = await fetch(url, {
        ...options,
        headers,
        credentials: "same-origin",
    });

    if (response.status === 204) {
        return null;
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
        const error = new Error(
            data?.detail || "Request failed."
        );

        error.status = response.status;
        error.data = data;

        throw error;
    }

    return data;
}


// Error handling
function showError(element, message) {
    element.textContent = message;
    element.hidden = false;
}

function hideError(element) {
    element.textContent = "";
    element.hidden = true;
}

function clearFormErrors() {
    hideError(formError);
    hideError(nameError);
    hideError(sourceError);
}

function displayFormErrors(error) {
    const data = error.data;

    if (!data || typeof data !== "object") {
        showError(formError, error.message);
        return;
    }

    if (data.name) {
        showError(
            nameError,
            Array.isArray(data.name) ? data.name.join(" ") : data.name
        );
    }

    if (data.source) {
        showError(
            sourceError,
            Array.isArray(data.source) ? data.source.join(" ") : data.source
        );
    }

    const knownFields = ["name", "source", "is_active"];

    const otherErrors = Object.entries(data)
        .filter(([key]) => !knownFields.includes(key))
        .map(([, value]) => {
            return Array.isArray(value) ? value.join(" ") : value;
        });

    if (otherErrors.length > 0) {
        showError(formError, otherErrors.join(" "));
    }

    if (
        !data.name &&
        !data.source &&
        otherErrors.length === 0
    ) {
        showError(formError, error.message);
    }
}


// Form handling
function openEditor(rule = null) {
    form.reset();
    clearFormErrors();

    if (rule) {
        editorTitle.textContent = "Edit rule";

        ruleIdInput.value = rule.id;
        ruleNameInput.value = rule.name;
        ruleSourceInput.value = rule.source;
        ruleActiveInput.checked = rule.is_active;
    } else {
        editorTitle.textContent = "Create rule";

        ruleIdInput.value = "";
        ruleActiveInput.checked = true;
    }

    editor.hidden = false;
    editor.scrollIntoView({
        behavior: "smooth",
        block: "start",
    });
}

function closeEditor() {
    editor.hidden = true;
    form.reset();
    clearFormErrors();
}

function getFormData() {
    return {
        name: ruleNameInput.value.trim(),
        source: ruleSourceInput.value,
        is_active: ruleActiveInput.checked,
    };
}


// Rules list
function createRuleElement(rule) {
    const card = document.createElement("article");
    card.className = "rule-card";

    const header = document.createElement("div");
    header.className = "rule-card-header";

    const name = document.createElement("h3");
    name.textContent = rule.name;

    const status = document.createElement("span");
    status.className = rule.is_active
        ? "rule-status active"
        : "rule-status inactive";

    status.textContent = rule.is_active ? "Active" : "Inactive";

    header.append(name, status);

    const source = document.createElement("pre");
    source.className = "rule-source-preview";
    source.textContent = rule.source;

    const footer = document.createElement("div");
    footer.className = "rule-card-footer";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "rule-secondary-button";
    editButton.textContent = "Edit";

    editButton.addEventListener("click", () => {
        openEditor(rule);
    });

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "rule-delete-button";
    deleteButton.textContent = "Delete";

    deleteButton.addEventListener("click", () => {
        deleteRule(rule.id);
    });

    footer.append(editButton, deleteButton);

    card.append(header, source, footer);

    return card;
}

function renderRules(rules) {
    rulesList.replaceChildren();

    if (rules.length === 0) {
        const placeholder = document.createElement("p");
        placeholder.className = "rules-placeholder";
        placeholder.textContent = "You don't have any rules yet.";

        rulesList.append(placeholder);
        return;
    }

    for (const rule of rules) {
        rulesList.append(createRuleElement(rule));
    }
}


// CRUD operations
async function loadRules() {
    hideError(rulesError);

    try {
        const data = await apiRequest(API_URL);

        // Supports both regular DRF lists and paginated responses.
        const rules = Array.isArray(data) ? data : data.results;

        if (!Array.isArray(rules)) {
            throw new Error("Unexpected API response.");
        }

        renderRules(rules);
    } catch (error) {
        showError(rulesError, error.message);
        rulesList.replaceChildren();
    }
}

async function createRule(payload) {
    return apiRequest(API_URL, {
        method: "POST",
        body: JSON.stringify(payload),
    });
}

async function updateRule(id, payload) {
    return apiRequest(`${API_URL}/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
    });
}

async function deleteRule(id) {
    const confirmed = confirm(
        "Are you sure you want to delete this rule?"
    );

    if (!confirmed) {
        return;
    }

    try {
        await apiRequest(`${API_URL}/${id}`, {
            method: "DELETE",
        });

        await loadRules();
    } catch (error) {
        showError(rulesError, error.message);
    }
}


// Event listeners
createButton.addEventListener("click", () => {
    openEditor();
});

cancelButton.addEventListener("click", () => {
    closeEditor();
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    clearFormErrors();

    const id = ruleIdInput.value;
    const payload = getFormData();

    saveButton.disabled = true;

    try {
        if (id) {
            await updateRule(id, payload);
        } else {
            await createRule(payload);
        }

        closeEditor();
        await loadRules();
    } catch (error) {
        displayFormErrors(error);
    } finally {
        saveButton.disabled = false;
    }
});


// Initial load
loadRules();
