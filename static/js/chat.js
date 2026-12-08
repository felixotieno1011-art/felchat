async function fetchRetry(url, opts, tries = 2) {
    for (let i = 0; i < tries; i++) {
        try { return await fetch(url, opts); }
        catch (e) {
            if (i === tries - 1) throw e;
            await new Promise(r => setTimeout(r, 1000));
        }
    }
}

const chatInput = document.getElementById('chat-input');
const btnSend = document.getElementById('btn-send');
const chatMessages = document.getElementById('chat-messages');
const srStatus = document.getElementById('sr-status');

const MAX_MESSAGE_CHARS = 5000;
const HISTORY_ITEM_CHARS = 1500;
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
const TYPING_HTML = '<div class="typing-indicator"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div>';

chatInput.maxLength = MAX_MESSAGE_CHARS;

let conversationHistory = [];
let isGenerating = false;
let pendingDraft = '';

// ---------- Markdown / sanitizing ----------
marked.setOptions({ gfm: true });

DOMPurify.addHook('afterSanitizeAttributes', (node) => {
    if (node.tagName === 'A') {
        node.setAttribute('target', '_blank');
        node.setAttribute('rel', 'noopener noreferrer');
    }
});

const PURIFY_CONFIG = {
    FORBID_TAGS: ['style', 'form', 'input', 'button', 'textarea', 'select', 'iframe', 'object', 'embed'],
    FORBID_ATTR: ['style']
};

function renderMarkdown(text) {
    return DOMPurify.sanitize(marked.parse(text), PURIFY_CONFIG);
}

// ---------- Helpers ----------
function announce(msg) { if (srStatus) srStatus.textContent = msg; }

function isNearBottom() {
    return chatMessages.scrollHeight - chatMessages.scrollTop - chatMessages.clientHeight < 80;
}
function scrollToBottom(force = false) {
    if (force || isNearBottom()) chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addCodeCopyButtons(container) {
    container.querySelectorAll('pre').forEach(pre => {
        if (pre.querySelector('.copy-btn')) return;
        const btn = document.createElement('button');
        btn.className = 'copy-btn';
        btn.type = 'button';
        btn.textContent = 'Copy';
        btn.onclick = (e) => {
            e.stopPropagation();
            const code = pre.querySelector('code');
            const text = code ? code.innerText : pre.innerText;
            const done = (label) => {
                btn.textContent = label;
                setTimeout(() => (btn.textContent = 'Copy'), 2000);
            };
            if (!navigator.clipboard) { done('Unavailable'); return; }
            navigator.clipboard.writeText(text).then(() => done('Copied!'), () => done('Failed'));
        };
        pre.appendChild(btn);
    });
}

function highlightAll(container) {
    container.querySelectorAll('pre code').forEach((block) => hljs.highlightElement(block));
}

function appendMessage(text, role, saveToHistory = true) {
    const row = document.createElement('div');
    row.className = `message-row ${role}`;

    const avatar = document.createElement('div');
    avatar.className = `avatar ${role}`;
    avatar.textContent = role === 'user' ? 'U' : 'F';

    const div = document.createElement('div');
    div.className = `message ${role}`;
    if (role === 'assistant') {
        div.innerHTML = renderMarkdown(text);
        highlightAll(div);
        addCodeCopyButtons(div);
    } else {
        div.textContent = text;
    }

    row.appendChild(avatar);
    row.appendChild(div);
    chatMessages.appendChild(row);
    scrollToBottom(true);

    if (saveToHistory) conversationHistory.push({ role, content: text });
    return div;
}

function removeMessage(div) {
    const row = div && div.parentElement;
    if (row && chatMessages.contains(row)) chatMessages.removeChild(row);
}

async function errorText(res) {
    try {
        const data = await res.json();
        const d = data.detail;
        if (Array.isArray(d)) return d.map(x => String(x.msg || '').replace(/^Value error, /, '')).join('; ');
        if (typeof d === 'string') return d;
    } catch (e) { /* not JSON */ }
    return `Request failed (${res.status})`;
}

function setInput(value) {
    chatInput.value = value;
    chatInput.dispatchEvent(new Event('input'));
}

// ---------- Sending ----------
async function sendMessage(override) {
    const fromInput = typeof override !== 'string';
    const text = (fromInput ? chatInput.value : override).trim();
    if (!text || isGenerating) return;

    isGenerating = true;
    btnSend.disabled = true;

    appendMessage(text, 'user', false);
    if (fromInput) setInput('');

    // The bubble shows typing dots until the first text arrives (no empty bubble).
    const botDiv = appendMessage('', 'assistant', false);
    botDiv.innerHTML = TYPING_HTML;
    announce('');

    const giveBack = () => { if (fromInput && !chatInput.value) setInput(text); };

    try {
        const historyToSend = conversationHistory
            .slice(-9)
            .map(m => ({ role: m.role, content: m.content.slice(0, HISTORY_ITEM_CHARS) }));

        const res = await fetchRetry('/chat/message', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, history: historyToSend, web_search: window.webSearchOn === true })
        });

        if (res.status === 401) {
            removeMessage(botDiv);
            pendingDraft = text; // restored after the user signs in again
            window.handleSessionExpired();
            return;
        }

        if (!res.ok) {
            botDiv.textContent = `Error: ${await errorText(res)}`;
            giveBack();
            return;
        }

        let fullText = '';
        let rafPending = false;

        const paint = () => {
            rafPending = false;
            const stick = isNearBottom();
            botDiv.innerHTML = renderMarkdown(fullText);
            if (stick) scrollToBottom(true);
        };

        const reader = res.body.getReader();
        const decoder = new TextDecoder();

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            fullText += decoder.decode(value, { stream: true });
            if (!rafPending) { rafPending = true; requestAnimationFrame(paint); }
        }
        fullText += decoder.decode();

        if (!fullText.trim()) {
            botDiv.textContent = 'No response received. Please try again.';
            giveBack();
            return;
        }

        const stick = isNearBottom();
        botDiv.innerHTML = renderMarkdown(fullText);
        highlightAll(botDiv);
        addCodeCopyButtons(botDiv);
        if (stick) scrollToBottom(true);
        announce('Reply received');

        const isError = fullText.includes('[Error:') || fullText.startsWith('⚠️ Security Alert');
        if (!isError) {
            conversationHistory.push({ role: 'user', content: text });
            conversationHistory.push({ role: 'assistant', content: fullText });
            saveConversation();
        }
    } catch (err) {
        botDiv.textContent = 'Connection problem. Please check your internet and try again.';
        giveBack();
    } finally {
        isGenerating = false;
        btnSend.disabled = false;
        // Don't pop the on-screen keyboard on touch devices.
        if (window.matchMedia('(pointer: fine)').matches) chatInput.focus();
    }
}

window.sendPrompt = (t) => sendMessage(t);

btnSend.addEventListener('click', () => sendMessage());
chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        sendMessage();
    }
});

// ---------- Log upload ----------
function formatReport(r) {
    if (!r) return '';
    const ips = Array.isArray(r.top_attacking_ips) && r.top_attacking_ips.length
        ? r.top_attacking_ips.map(p => '`' + p[0] + '` (' + p[1] + ')').join(', ')
        : 'none';
    return [
        `- Lines scanned: **${r.total_lines}**`,
        `- Failed logins: **${r.failed_logins}**`,
        `- Path traversal attempts: **${r.path_traversals}**`,
        `- Successful logins after failures: **${r.successful_logins_after_failures}**`,
        `- Top suspicious IPs: ${ips}`
    ].join('\n');
}

const btnUpload = document.getElementById('btn-upload');
if (btnUpload) {
    const fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = '.log,.txt';
    btnUpload.addEventListener('click', () => { if (!isGenerating) fileInput.click(); });

    fileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        fileInput.value = '';
        if (!file || isGenerating) return;

        if (file.size > MAX_UPLOAD_BYTES) {
            appendMessage('Error: File too large. Maximum size is 5MB.', 'assistant', false);
            return;
        }

        isGenerating = true;
        btnSend.disabled = true;

        appendMessage(`Uploading: ${file.name}...`, 'user', false);
        const botDiv = appendMessage('', 'assistant', false);
        botDiv.innerHTML = TYPING_HTML;

        const formData = new FormData();
        formData.append('file', file);

        try {
            const res = await fetch('/logs/analyze', { method: 'POST', credentials: 'include', body: formData });
            if (res.status === 401) {
                removeMessage(botDiv);
                window.handleSessionExpired();
                return;
            }
            if (!res.ok) {
                botDiv.textContent = `Error: ${await errorText(res)}`;
                return;
            }
            const data = await res.json();
            const md = `**Log Analysis**\n\n${formatReport(data.report)}\n\n${data.ai_analysis || ''}`;
            botDiv.innerHTML = renderMarkdown(md);
            highlightAll(botDiv);
            addCodeCopyButtons(botDiv);
            scrollToBottom(true);
            announce('Log analysis complete');
            conversationHistory.push({ role: 'assistant', content: md });
            saveConversation();
        } catch (err) {
            botDiv.textContent = 'Connection problem. Please check your internet and try again.';
        } finally {
            isGenerating = false;
            btnSend.disabled = false;
        }
    });
}

// ---------- Persist the conversation across reloads (this tab only) ----------
const STORE_KEY = 'felchat-convo-v1';

function saveConversation() {
    try { sessionStorage.setItem(STORE_KEY, JSON.stringify(conversationHistory.slice(-40))); } catch (e) {}
}

window.restoreChat = () => {
    if (conversationHistory.length || chatMessages.children.length) return;
    try {
        const saved = JSON.parse(sessionStorage.getItem(STORE_KEY) || '[]');
        if (!Array.isArray(saved)) return;
        saved.forEach(m => {
            if (m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string') {
                appendMessage(m.content, m.role, true);
            }
        });
    } catch (e) {}
};

// ---------- Session hooks (called from auth.js) ----------
window.clearChatState = () => {
    try { sessionStorage.removeItem(STORE_KEY); } catch (e) {}
    conversationHistory = [];
    chatMessages.innerHTML = '';
    chatInput.value = '';
    isGenerating = false;
    btnSend.disabled = false;
    announce('');
};

window.restoreDraft = () => {
    if (pendingDraft) { setInput(pendingDraft); pendingDraft = ''; }
};

window.clearDraft = () => { pendingDraft = ''; };

// ---------- Delete saved history (server side) ----------
const btnClear = document.getElementById('btn-clear');
if (btnClear) {
    btnClear.addEventListener('click', async () => {
        if (isGenerating) { alert('Please wait for the current reply to finish.'); return; }
        if (!confirm('Delete your saved history from the server and clear this chat? This cannot be undone.')) return;
        try {
            const res = await fetch('/account/history', { method: 'DELETE', credentials: 'include' });
            if (res.status === 401) { window.handleSessionExpired(); return; }
            if (!res.ok) throw new Error('failed');
            window.clearChatState();
            alert('Your history was deleted.');
        } catch (e) {
            alert('Could not delete history. Please try again.');
        }
    });
}
