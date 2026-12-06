/* Shared "who am I" helper used by every page.
 *
 * The marketplace identifies people by student ID (the same value stored as
 * Seller_ID, Author_ID, Buyer_ID and Sender_ID in the database). The ID is kept
 * in localStorage so the user only has to enter it once per browser.
 *
 * Exposes window.ksuSession:
 *   get()        -> current student ID or ""
 *   set(id)      -> save a student ID
 *   clear()      -> forget the student ID
 *   ensure()     -> Promise resolving to the student ID, asking for it if needed (null if cancelled)
 *   api(url, opts) -> fetch wrapper that returns parsed JSON or throws Error(message from server)
 *
 * Any element with id="userBadge" is filled with a sign-in / switch control.
 */
(function () {
    const STORAGE_KEY = "ksuStudentId";
    const MAX_LENGTH = 50;

    function get() {
        try {
            return (localStorage.getItem(STORAGE_KEY) || "").trim();
        } catch {
            return "";
        }
    }

    function set(id) {
        const value = String(id || "").trim().slice(0, MAX_LENGTH);
        if (!value) return clear();
        localStorage.setItem(STORAGE_KEY, value);
        document.dispatchEvent(new CustomEvent("ksu:userchange", { detail: value }));
        renderBadges();
    }

    function clear() {
        localStorage.removeItem(STORAGE_KEY);
        document.dispatchEvent(new CustomEvent("ksu:userchange", { detail: "" }));
        renderBadges();
    }

    let dialog = null;

    function buildDialog() {
        dialog = document.createElement("dialog");
        dialog.className = "ksu-signin";
        dialog.innerHTML = `
            <form method="dialog" class="ksu-signin__form">
                <h2>Sign in</h2>
                <p>Enter your student ID. It's used as your seller ID and to show your messages.</p>
                <label class="ksu-signin__label" for="ksuSigninInput">Student ID</label>
                <input id="ksuSigninInput" name="studentId" type="text" maxlength="${MAX_LENGTH}"
                       autocomplete="username" placeholder="e.g. 001234567" required>
                <p class="ksu-signin__error" role="alert" hidden>Please enter your student ID.</p>
                <div class="ksu-signin__actions">
                    <button type="button" value="cancel" class="ksu-btn ksu-btn--ghost">Cancel</button>
                    <button type="submit" value="ok" class="ksu-btn ksu-btn--primary">Continue</button>
                </div>
            </form>`;
        document.body.append(dialog);
        return dialog;
    }

    function ensure() {
        const current = get();
        if (current) return Promise.resolve(current);
        return promptForId();
    }

    function promptForId() {
        const box = dialog || buildDialog();
        const form = box.querySelector("form");
        const input = box.querySelector("input");
        const error = box.querySelector(".ksu-signin__error");
        const cancel = box.querySelector("button[value=cancel]");
        input.value = get();
        error.hidden = true;

        return new Promise((resolve) => {
            function finish(value) {
                form.removeEventListener("submit", onSubmit);
                cancel.removeEventListener("click", onCancel);
                box.removeEventListener("cancel", onCancel);
                if (box.open) box.close();
                resolve(value);
            }
            function onSubmit(event) {
                event.preventDefault();
                const value = input.value.trim();
                if (!value) {
                    error.hidden = false;
                    input.focus();
                    return;
                }
                set(value);
                finish(value);
            }
            function onCancel(event) {
                event.preventDefault();
                finish(null);
            }
            form.addEventListener("submit", onSubmit);
            cancel.addEventListener("click", onCancel);
            box.addEventListener("cancel", onCancel);
            box.showModal();
            input.focus();
            input.select();
        });
    }

    async function api(url, options = {}) {
        const init = { ...options, headers: { Accept: "application/json", ...(options.headers || {}) } };
        if (options.json !== undefined) {
            init.method = init.method || "POST";
            init.headers["Content-Type"] = "application/json";
            init.body = JSON.stringify(options.json);
            delete init.json;
        }
        const response = await fetch(url, init);
        if (response.status === 204) return null;
        const body = await response.json().catch(() => null);
        if (!response.ok) {
            throw new Error((body && body.error) || `Request failed (${response.status}).`);
        }
        return body;
    }

    function renderBadges() {
        for (const badge of document.querySelectorAll("#userBadge")) {
            badge.replaceChildren();
            badge.classList.add("user-badge");
            const id = get();
            const button = document.createElement("button");
            button.type = "button";
            button.className = "user-badge__button";
            if (id) {
                const label = document.createElement("span");
                label.className = "user-badge__id";
                label.textContent = `👤 ${id}`;
                button.textContent = "Switch";
                button.title = "Use a different student ID";
                badge.append(label, button);
            } else {
                button.textContent = "Sign in";
                badge.append(button);
            }
            button.addEventListener("click", async () => {
                const before = get();
                const after = await promptForId();
                if (after && after !== before) window.location.reload();
            });
        }
    }

    window.ksuSession = { get, set, clear, ensure, api };

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", renderBadges);
    } else {
        renderBadges();
    }
})();
