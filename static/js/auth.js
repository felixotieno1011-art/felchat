const authContainer = document.getElementById('auth-container');
const chatContainer = document.getElementById('chat-container');
const authError = document.getElementById('auth-error');
const authTitle = document.getElementById('auth-title');
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');

// The auth card starts hidden in the HTML, so there is no login-screen flash
// while we check whether the session cookie is still valid.
async function checkSession() {
    try {
        const res = await fetch('/auth/me', { credentials: 'include' });
        if (res.ok) showChat(); else showAuth();
    } catch (e) {
        showAuth();
    }
}
checkSession();

function showView(view) {
    const isLogin = view === 'login';
    loginForm.classList.toggle('hidden', !isLogin);
    registerForm.classList.toggle('hidden', isLogin);
    authTitle.textContent = isLogin ? 'Sign in' : 'Create your account';
    authError.textContent = '';
}

document.getElementById('show-register').addEventListener('click', (e) => { e.preventDefault(); showView('register'); });
document.getElementById('show-login').addEventListener('click', (e) => { e.preventDefault(); showView('login'); });

async function submitAuth(endpoint, email, password, button) {
    authError.textContent = '';
    button.disabled = true;
    try {
        const res = await fetch(`/auth/${endpoint}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({ email, password })
        });

        const contentType = res.headers.get('content-type') || '';
        if (!contentType.includes('application/json')) {
            throw new Error(`Server error (${res.status})`);
        }
        const data = await res.json();

        if (!res.ok) {
            if (Array.isArray(data.detail)) {
                throw new Error(String(data.detail[0].msg).replace(/^Value error, /, ''));
            }
            throw new Error(data.detail || 'Authentication failed');
        }

        loginForm.reset();
        registerForm.reset();
        showChat();
    } catch (err) {
        authError.textContent = err.message;
    } finally {
        button.disabled = false;
    }
}

loginForm.addEventListener('submit', (e) => {
    e.preventDefault();
    submitAuth('login',
        document.getElementById('login-email').value,
        document.getElementById('login-password').value,
        document.getElementById('btn-login'));
});

registerForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const pw = document.getElementById('reg-password').value;
    const confirm = document.getElementById('reg-confirm').value;
    if (pw !== confirm) {
        authError.textContent = 'Passwords do not match';
        return;
    }
    submitAuth('register',
        document.getElementById('reg-email').value,
        pw,
        document.getElementById('btn-register'));
});

// Logout: only leave the chat once the server confirms the token was revoked.
document.getElementById('btn-logout').addEventListener('click', async () => {
    const btn = document.getElementById('btn-logout');
    btn.disabled = true;
    try {
        const res = await fetch('/auth/logout', { method: 'POST', credentials: 'include' });
        // 401 means the session was already gone, which is fine.
        if (res.ok || res.status === 401) {
            if (window.clearDraft) window.clearDraft();
            showAuth();
        } else {
            alert('Could not log out securely. Please try again.');
        }
    } catch (e) {
        alert('Could not reach the server to log out. Please try again.');
    } finally {
        btn.disabled = false;
    }
});

function showChat() {
    authContainer.classList.add('hidden');
    chatContainer.classList.remove('hidden');
    if (window.restoreChat) window.restoreChat();
    if (window.restoreDraft) window.restoreDraft();
}

function showAuth() {
    if (window.clearChatState) window.clearChatState();
    loginForm.reset();
    registerForm.reset();
    showView('login');
    authContainer.classList.remove('hidden');
    chatContainer.classList.add('hidden');
}

// chat.js calls this on a 401
window.handleSessionExpired = () => { showAuth(); };


// ---------- Keep the session alive while the user is active ----------
let lastActivity = Date.now();
['keydown', 'pointerdown', 'touchstart'].forEach(ev =>
    document.addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true }));

async function refreshSession() {
    if (chatContainer.classList.contains('hidden')) return;
    try {
        const res = await fetch('/auth/refresh', { method: 'POST', credentials: 'include' });
        if (res.status === 401) window.handleSessionExpired();
    } catch (e) { /* offline: try again next tick */ }
}

setInterval(() => {
    if (Date.now() - lastActivity < 10 * 60 * 1000) refreshSession(); // idle users are allowed to expire
}, 5 * 60 * 1000);

document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') refreshSession();
});
