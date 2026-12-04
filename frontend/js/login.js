/* =========================
   PASSWORD VISIBILITY TOGGLE
========================= */
function togglePassword(inputId) {
    const input = document.getElementById(inputId);
    const eyeIcon = document.getElementById(inputId + '-eye');
    
    if (input.type === 'password') {
        input.type = 'text';
        eyeIcon.classList.remove('fa-eye');
        eyeIcon.classList.add('fa-eye-slash');
    } else {
        input.type = 'password';
        eyeIcon.classList.remove('fa-eye-slash');
        eyeIcon.classList.add('fa-eye');
    }
}

/* =========================
   CONFIG
========================= */
const API_BASE = window.APP_API_BASE || "http://127.0.0.1:8000";

/* =========================
   AUTH HELPERS
========================= */
function getToken() {
    return localStorage.getItem("access_token");
}

function saveAuth(data) {
    localStorage.setItem("access_token", data.access_token);
    localStorage.setItem("user_id", data.user_id);
    localStorage.setItem("user_email", data.email);
}

async function logout() {
    const token = getToken();
    if (token) {
        try {
            await fetch(`${API_BASE}/auth/logout`, {
                method: "POST",
                headers: { "Authorization": `Bearer ${token}` }
            });
        } catch (err) {
            console.warn("Logout request skipped:", err);
        }
    }
    localStorage.clear();
    window.location.href = "login.html";
}

/* =========================
   NOTIFICATION SYSTEM
========================= */
function showNotification(message, type = "info") {
    // Remove existing notifications
    const existingNotifications = document.querySelectorAll('.notification');
    existingNotifications.forEach(n => n.remove());
    
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <div class="notification-content">
            <i class="fas ${getNotificationIcon(type)}"></i>
            <span>${message}</span>
            <button class="notification-close" onclick="this.parentElement.parentElement.remove()">
                <i class="fas fa-times"></i>
            </button>
        </div>
    `;
    
    // Add to page
    document.body.appendChild(notification);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (notification.parentElement) {
            notification.remove();
        }
    }, 5000);
}

function getNotificationIcon(type) {
    const icons = {
        'success': 'fa-check-circle',
        'error': 'fa-exclamation-circle',
        'warning': 'fa-exclamation-triangle',
        'info': 'fa-info-circle'
    };
    return icons[type] || icons.info;
}

/* =========================
   CHECK AUTH (PROTECT PAGES)
========================= */
function checkAuthOnProtectedPage() {
    const token = getToken();
    if (!token) {
        window.location.href = "login.html";
    }
}

function redirectIfLoggedIn() {
    const token = getToken();
    if (token) {
        window.location.href = "index.html";
    }
}

/* =========================
   LOGIN
========================= */
async function handleLogin(e) {
    e.preventDefault();

    const email = document.getElementById("email")?.value;
    const password = document.getElementById("password")?.value;

    if (!email || !password) {
        showNotification("Please enter both email and password", "error");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });

        const data = await res.json();

        if (!res.ok) {
            showNotification(data.detail || "Login failed", "error");
            return;
        }

        saveAuth(data);
        showNotification("Login successful", "success");

        setTimeout(() => {
            window.location.href = "index.html";
        }, 500);

    } catch (err) {
        console.error(err);
        showNotification("Server error", "error");
    }
}

/* =========================
   PASSWORD VALIDATION
========================= */
function validatePassword(password) {
    const errors = [];
    
    // Check length
    if (password.length < 8) {
        errors.push("Password must be at least 8 characters long");
    }
    
    if (password.length > 20) {
        errors.push("Password must not exceed 20 characters");
    }
    
    // Check for at least one number
    if (!/\d/.test(password)) {
        errors.push("Password must contain at least one number");
    }
    
    // Check for at least one special character
    if (!/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)) {
        errors.push("Password must contain at least one special character (!@#$%^&*()_+-=[]{}etc.)");
    }
    
    // Check for at least one uppercase letter
    if (!/[A-Z]/.test(password)) {
        errors.push("Password must contain at least one uppercase letter");
    }
    
    // Check for at least one lowercase letter
    if (!/[a-z]/.test(password)) {
        errors.push("Password must contain at least one lowercase letter");
    }
    
    return errors;
}

function getPasswordStrength(password) {
    let strength = 0;
    
    if (password.length >= 8) strength++;
    if (password.length >= 12) strength++;
    if (/[a-z]/.test(password)) strength++;
    if (/[A-Z]/.test(password)) strength++;
    if (/\d/.test(password)) strength++;
    if (/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)) strength++;
    
    if (strength <= 2) return { level: 'weak', color: '#f72585', text: 'Weak' };
    if (strength <= 4) return { level: 'medium', color: '#f8961e', text: 'Medium' };
    return { level: 'strong', color: '#10b981', text: 'Strong' };
}

function updatePasswordStrength(inputId, strengthId) {
    const password = document.getElementById(inputId)?.value || '';
    const strengthIndicator = document.getElementById(strengthId);
    
    if (!strengthIndicator) return;
    
    if (password.length === 0) {
        strengthIndicator.style.display = 'none';
        return;
    }
    
    strengthIndicator.style.display = 'block';
    const strength = getPasswordStrength(password);
    const errors = validatePassword(password);
    
    strengthIndicator.innerHTML = `
        <div class="password-strength-bar">
            <div class="password-strength-fill ${strength.level}" style="background-color: ${strength.color}"></div>
        </div>
        <div class="password-strength-text" style="color: ${strength.color}">
            ${strength.text}
        </div>
        ${errors.length > 0 ? `
            <div class="password-requirements">
                <small>Requirements:</small>
                <ul>
                    ${errors.map(err => `<li class="requirement-error">${err}</li>`).join('')}
                </ul>
            </div>
        ` : '<div class="password-requirements"><small style="color: #10b981;">✓ All requirements met</small></div>'}
    `;
}

/* =========================
   SIGNUP
========================= */
async function handleSignup(e) {
    e.preventDefault();

    const fullName = document.getElementById("fullName")?.value;
    const email = document.getElementById("email")?.value;
    const password = document.getElementById("password")?.value;
    const confirm = document.getElementById("confirmPassword")?.value;

    if (!email || !password) {
        showNotification("Email and Password are required", "error");
        return;
    }

    // Validate password strength
    const passwordErrors = validatePassword(password);
    if (passwordErrors.length > 0) {
        showNotification(passwordErrors[0], "error");
        return;
    }

    if (password !== confirm) {
        showNotification("Passwords do not match", "error");
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/auth/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email,
                password,
                full_name: fullName || null
            })
        });

        const data = await res.json();

        if (!res.ok) {
            showNotification(data.detail || "Signup failed", "error");
            return;
        }

        showNotification("Account created successfully! Redirecting to login...", "success");

        setTimeout(() => {
            window.location.href = "login.html";
        }, 1500);

    } catch (err) {
        console.error(err);
        showNotification("Server error", "error");
    }
}

/* =========================
   INIT (AUTO DETECT PAGE)
========================= */
document.addEventListener("DOMContentLoaded", () => {

    // login.html
    if (document.getElementById("loginForm")) {
        redirectIfLoggedIn();
        document.getElementById("loginForm").addEventListener("submit", handleLogin);
    }

    // signup.html
    if (document.getElementById("signupForm")) {
        redirectIfLoggedIn();
        document.getElementById("signupForm").addEventListener("submit", handleSignup);
    }

    // index.html (protected)
    if (window.location.pathname.includes("index.html")) {
        checkAuthOnProtectedPage();
    }
});
