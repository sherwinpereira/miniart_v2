// Firebase email/password authentication; the verified ID token establishes
// the existing Flask-Login session. Never submit raw credentials to Flask.
(() => {
    "use strict";

    document.addEventListener("DOMContentLoaded", () => {
        const form = document.getElementById("loginForm");
        if (!form) return;
        const email = document.getElementById("email");
        const password = document.getElementById("password");
        const toggle = document.getElementById("password-toggle");
        const button = document.getElementById("loginBtn");
        const buttonText = document.getElementById("login-button-text");
        const spinner = button.querySelector(".entry-spinner");
        const message = document.getElementById("login-message");
        const csrf = document.querySelector('meta[name="csrf-token"]')?.content;

        function showError(text) {
            message.textContent = text;
            message.hidden = false;
        }

        function clearError() {
            message.hidden = true;
            message.textContent = "";
        }

        function setBusy(busy) {
            form.setAttribute("aria-busy", String(busy));
            button.disabled = busy;
            toggle.disabled = busy;
            email.readOnly = busy;
            password.readOnly = busy;
            spinner.hidden = !busy;
            buttonText.textContent = busy ? "Signing in…" : "Sign in";
        }

        function firebaseError(error) {
            switch (error?.code) {
                case "auth/invalid-credential":
                case "auth/invalid-login-credentials":
                case "auth/wrong-password":
                case "auth/user-not-found":
                case "auth/invalid-email":
                    return "The email or password is incorrect. Please try again.";
                case "auth/user-disabled":
                    return "This account is unavailable. Please contact your administrator.";
                case "auth/too-many-requests":
                    return "Too many sign-in attempts. Please wait a moment and try again.";
                case "auth/network-request-failed":
                    return "Unable to connect. Check your connection and try again.";
                default:
                    return "Unable to sign in right now. Please try again.";
            }
        }

        async function clearFirebaseSession() {
            // A cleanup failure should not suppress a useful error message.
            try { await auth.signOut(); } catch { /* no credentials logged */ }
        }

        toggle.addEventListener("click", () => {
            const visible = password.type === "password";
            password.type = visible ? "text" : "password";
            toggle.textContent = visible ? "Hide" : "Show";
            toggle.setAttribute("aria-label", visible ? "Hide password" : "Show password");
            toggle.setAttribute("aria-pressed", String(visible));
        });

        document.querySelectorAll("[data-message-dismiss]").forEach(dismiss => {
            dismiss.addEventListener("click", () => dismiss.closest(".entry-message").remove());
        });

        // Always intercept submission, even if Firebase failed to initialize.
        form.addEventListener("submit", async event => {
            event.preventDefault();
            if (button.disabled) return;
            clearError();

            const address = email.value.trim();
            const secret = password.value;
            if (!address || !secret) {
                showError("Please enter your email address and password.");
                return;
            }

            let navigating = false;
            let authenticated = false;
            setBusy(true);

            try {
                const result = await auth.signInWithEmailAndPassword(address, secret);
                authenticated = true;
                const token = await result.user.getIdToken();

                const response = await fetch(form.dataset.verifyUrl, {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrf
                    },
                    body: JSON.stringify({ token })
                });

                let data = null;
                if (response.headers.get("content-type")?.includes("application/json")) {
                    try { data = await response.json(); } catch { /* handle below */ }
                }

                if (response.ok && data?.status === "success" && typeof data.redirect_url === "string") {
                    const destination = new URL(data.redirect_url, window.location.href);
                    if (destination.origin !== window.location.origin) {
                        throw new Error("Unexpected sign-in destination.");
                    }
                    navigating = true;
                    window.location.assign(destination.href);
                    return;
                }

                await clearFirebaseSession();
                authenticated = false;
                if (!response.ok && data?.error) {
                    // The existing Flask token route flashes a safe explanation.
                    // Reload to display it through the new login message panel.
                    navigating = true;
                    window.location.reload();
                    return;
                }

                if (response.status === 400 || response.status === 403) {
                    showError("Your sign-in session may have expired. Refresh this page and try again.");
                } else {
                    showError("Unable to complete sign-in right now. Please try again.");
                }
            } catch (error) {
                if (authenticated) await clearFirebaseSession();
                showError(firebaseError(error));
            } finally {
                if (!navigating) setBusy(false);
            }
        });

        // Start disabled in HTML to prevent fallback POSTs of raw credentials.
        // Enable only after the SDK, CSRF token and submit handler are ready.
        if (typeof auth === "undefined" || !auth || !csrf) {
            showError("The sign-in service is unavailable. Please refresh this page and try again.");
            return;
        }
        button.disabled = false;
    });
})();
