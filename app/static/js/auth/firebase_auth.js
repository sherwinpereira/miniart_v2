// Firebse Email/Password login
async function loginWithEmail() {
    
    const loginBtn = document.getElementById("loginBtn");
    const defaultText = loginBtn.textContent;

    // Retrieve CSRF token
    const csrfToken = document.querySelector(
        'meta[name="csrf-token"]'
    ).getAttribute("content");

    // Prevent duplicate login requests
    if (loginBtn.disabled) {
        return;
    }

    // Get email and password
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    // Validate required fields
    if (!email || !password) {
        alert("Please enter your email and password.");
        return;
    }

    // Track page navigation
    let isNavigating = false;

    try {
        // Show loading state
        loginBtn.disabled = true; 
        loginBtn.textContent = "Signing in...";

        // Authenticate user with Firebase
        const result = await auth.signInWithEmailAndPassword(
            email,
            password
        );

        // Get Firebase ID token
        const token = await result.user.getIdToken();

        // Send token to Flask backend
        const response = await fetch("/verify-token", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken
            },
            body: JSON.stringify({
                token: token
            })
        });

        // Get server response
        const data = await response.json();

        // Handle successful authentication
        if (response.ok) {
            isNavigating = true;
            window.location.href = data.redirect_url;
            return;
        }

        // Clear Firebase authentication on backend rejection
        await auth.signOut();

        // Handle failed authentication
        isNavigating = true;
        window.location.reload();

    }
    catch (error) {
        console.error("Firebase Email Login Error:", error);

        // Firebase or network errors
        alert("Unable to sign in. Please check your credentials and try again.");
    }
    finally {

        // Restore button state only if staying on the page
        if (!isNavigating) {
            loginBtn.disabled = false;
            loginBtn.textContent = defaultText;
        }
    }
}

// Attach event listener
document.addEventListener("DOMContentLoaded", () => {
    const loginForm = document.getElementById("loginForm");

    if (!loginForm) {
        return;
    }

    loginForm.addEventListener("submit", async (e) => {

        e.preventDefault();

        await loginWithEmail();
    });
});