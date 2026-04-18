const API_BASE = window.location.origin;

let isLoading = false;
let currentChatId = null;
let currentUserEmail = null;
let conversations = {};
let pendingAttachment = null;
let selectedMode = "learn";

const chatMain = document.getElementById("chatMain");
const messagesWrap = document.getElementById("messagesWrap");
const messagesEl = document.getElementById("messages");
const welcomeScreen = document.getElementById("welcomeScreen");
const userInput = document.getElementById("userInput");
const sendBtn = document.getElementById("sendBtn");
const typingEl = document.getElementById("typingIndicator");
const historyList = document.getElementById("historyList");
const historyEmpty = document.getElementById("historyEmpty");
const searchInput = document.getElementById("searchHistory");
const newChatBtn = document.getElementById("newChatBtn");
const topNewChat = document.getElementById("topNewChat");
const clearAllBtn = document.getElementById("clearAllBtn");
const sidebar = document.getElementById("sidebar");
const sidebarOverlay = document.getElementById("sidebarOverlay");
const sidebarToggle = document.getElementById("sidebarToggle");
const topbarTitle = document.getElementById("topbarTitle");
const statusDot = document.getElementById("statusDot");
const statusLabel = document.getElementById("statusLabel");
const attachBtn = document.getElementById("attachBtn");
const fileInput = document.getElementById("fileInput");
const attachmentPreview = document.getElementById("attachmentPreview");
const modeButtons = document.querySelectorAll(".mode-btn");
const userEmailInput = document.getElementById("userEmailInput");
const loginBtn = document.getElementById("loginBtn");
const googleLoginBtn = document.getElementById("googleLoginBtn");
const logoutBtn = document.getElementById("logoutBtn");
const loginStatus = document.getElementById("loginStatus");
const userEmailLabel = document.getElementById("userEmailLabel");

function getStorageKey() {
  return currentUserEmail ? `skyify_convos_${currentUserEmail}` : "skyify_convos";
}

function saveConversations() {
  try {
    localStorage.setItem(getStorageKey(), JSON.stringify(conversations));
  } catch {}
}

function loadConversations() {
  try {
    const raw = localStorage.getItem(getStorageKey());
    conversations = raw ? JSON.parse(raw) : {};
  } catch {
    conversations = {};
  }
}

function setLoginState(email) {
  currentUserEmail = email;
  if (email) {
    userEmailLabel.textContent = email;
    loginStatus.style.display = "flex";
    userEmailInput.style.display = "none";
    loginBtn.style.display = "none";
  } else {
    loginStatus.style.display = "none";
    userEmailInput.style.display = "block";
    loginBtn.style.display = "inline-flex";
    userEmailInput.value = "";
  }
}

function loadUserEmail() {
  const stored = localStorage.getItem("skyify_user_email");
  setLoginState(stored || null);
}

function saveUserEmail(email) {
  if (!email) return;
  localStorage.setItem("skyify_user_email", email);
  setLoginState(email);
}

function clearUserEmail() {
  localStorage.removeItem("skyify_user_email");
  setLoginState(null);
}

async function loadUserHistory() {
  if (!currentUserEmail) return;

  try {
    const response = await fetch(`${API_BASE}/history/${encodeURIComponent(currentUserEmail)}`);
    if (!response.ok) return;

    const data = await response.json();
    conversations = {};

    data.conversations.forEach(convo => {
      conversations[convo.chat_id] = {
        id: convo.chat_id,
        title: convo.title || "New conversation",
        messages: convo.messages.map(message => ({
          role: message.role === "assistant" ? "bot" : message.role,
          text: message.content,
          time: message.created_at || "",
          attachmentName: ""
        })),
        createdAt: convo.updated_at ? new Date(convo.updated_at).getTime() : Date.now(),
      };
    });

    saveConversations();
    renderHistory();
    if (Object.keys(conversations).length) {
      const latest = Object.values(conversations).sort((a, b) => b.createdAt - a.createdAt)[0];
      switchToChat(latest.id);
    } else {
      createNewChat();
    }
  } catch {
    // ignore fetch errors and keep existing state
  }
}

function createNewChat() {
  const id = "chat_" + Date.now();
  conversations[id] = {
    id,
    title: "New conversation",
    messages: [],
    createdAt: Date.now()
  };
  saveConversations();
  switchToChat(id);
  clearPendingAttachment();
  closeSidebar();
}

function switchToChat(id) {
  currentChatId = id;
  const convo = conversations[id];
  if (!convo) return;

  document.querySelectorAll(".history-item").forEach(el => {
    el.classList.toggle("active", el.dataset.id === id);
  });

  topbarTitle.textContent = convo.title === "New conversation"
    ? "Aerospace Assistant"
    : convo.title;

  messagesEl.innerHTML = "";

  if (!convo.messages.length) {
    showWelcome();
  } else {
    hideWelcome();
    convo.messages.forEach(message => addMessage(message, false));
    scrollToBottom();
  }

  clearPendingAttachment();
}

async function deleteChat(id) {
  delete conversations[id];
  saveConversations();

  try {
    const query = currentUserEmail ? `?user_id=${encodeURIComponent(currentUserEmail)}` : "";
    await fetch(`${API_BASE}/memory/${id}${query}`, { method: "DELETE" });
  } catch {}

  if (currentChatId === id) {
    currentChatId = null;
    messagesEl.innerHTML = "";
    showWelcome();
    topbarTitle.textContent = "Aerospace Assistant";
  }

  renderHistory(searchInput.value);
}

function handleLogin() {
  const email = userEmailInput.value.trim().toLowerCase();
  if (!email || !email.includes("@")) {
    alert("Please enter a valid email address.");
    return;
  }

  saveUserEmail(email);
  loadUserHistory();
}

function handleGoogleLogin() {
  const email = prompt("Enter your Google email to sign in:", "")?.trim().toLowerCase();
  if (!email || !email.includes("@")) {
    alert("Please enter a valid email address.");
    return;
  }

  saveUserEmail(email);
  loadUserHistory();
}

function handleLogout() {
  if (!confirm("Logout and clear the active user session?")) return;
  clearUserEmail();
  conversations = {};
  currentChatId = null;
  loadConversations();
  renderHistory();
  showWelcome();
  topbarTitle.textContent = "Aerospace Assistant";
}

async function clearAllChats() {
  if (!Object.keys(conversations).length) return;
  if (!confirm("Clear all conversation history?")) return;

  conversations = {};
  saveConversations();
  currentChatId = null;
  messagesEl.innerHTML = "";
  showWelcome();
  topbarTitle.textContent = "Aerospace Assistant";
  clearPendingAttachment();
  renderHistory();

  try {
    const query = currentUserEmail ? `?user_id=${encodeURIComponent(currentUserEmail)}` : "";
    await fetch(`${API_BASE}/memory${query}`, { method: "DELETE" });
  } catch {}
}

function renderHistory(filter = "") {
  const items = Object.values(conversations).sort((a, b) => b.createdAt - a.createdAt);
  const filtered = filter
    ? items.filter(c => c.title.toLowerCase().includes(filter.toLowerCase()))
    : items;

  historyList.innerHTML = "";
  historyEmpty.style.display = filtered.length ? "none" : "flex";

  filtered.forEach(convo => {
    const el = document.createElement("div");
    el.className = "history-item" + (convo.id === currentChatId ? " active" : "");
    el.dataset.id = convo.id;
    el.innerHTML = `
      <svg class="history-item-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>
      </svg>
      <span class="history-item-text">${escapeHtml(convo.title)}</span>
      <button class="history-item-del" data-del="${convo.id}" title="Delete">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
          <line x1="18" y1="6" x2="6" y2="18"/>
          <line x1="6" y1="6" x2="18" y2="18"/>
        </svg>
      </button>
    `;

    el.addEventListener("click", (e) => {
      if (e.target.closest("[data-del]")) {
        e.stopPropagation();
        deleteChat(convo.id);
      } else {
        switchToChat(convo.id);
        closeSidebar();
      }
    });

    historyList.appendChild(el);
  });
}

function handleSelectedFile(file) {
  if (!file) return;

  const supported = ["txt", "md", "csv", "json", "pdf", "docx"];
  const ext = (file.name.split(".").pop() || "").toLowerCase();

  if (!supported.includes(ext)) {
    alert(`Unsupported file type. Use: ${supported.join(", ")}`);
    fileInput.value = "";
    return;
  }

  if (file.size > 2 * 1024 * 1024) {
    alert("Please attach a file smaller than 2 MB.");
    fileInput.value = "";
    return;
  }

  pendingAttachment = file;
  renderAttachmentPreview();
  toggleSendButton();
}

function renderAttachmentPreview() {
  if (!pendingAttachment) {
    attachmentPreview.innerHTML = "";
    attachmentPreview.style.display = "none";
    return;
  }

  attachmentPreview.style.display = "flex";
  attachmentPreview.innerHTML = `
    <div class="attachment-pill">
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M21.44 11.05 12.25 20.24a6 6 0 1 1-8.49-8.49l9.2-9.19a4 4 0 0 1 5.65 5.66l-9.2 9.19a2 2 0 1 1-2.83-2.83l8.49-8.48"/>
      </svg>
      <span>${escapeHtml(pendingAttachment.name)}</span>
      <button type="button" class="attachment-remove" id="removeAttachmentBtn" title="Remove file">×</button>
    </div>
  `;

  document.getElementById("removeAttachmentBtn").addEventListener("click", clearPendingAttachment);
}

function clearPendingAttachment() {
  pendingAttachment = null;
  fileInput.value = "";
  renderAttachmentPreview();
  toggleSendButton();
}

async function sendMessage() {
  const text = userInput.value.trim();
  if ((!text && !pendingAttachment) || isLoading) return;

  if (!currentChatId) {
    createNewChat();
  }

  hideWelcome();

  const convo = conversations[currentChatId];
  const time = getCurrentTime();
  const attachmentName = pendingAttachment ? pendingAttachment.name : "";
  const outgoingText = text || `Please analyze the attached file: ${attachmentName}`;

  const userMessage = {
    role: "user",
    text: outgoingText,
    time,
    attachmentName
  };

  convo.messages.push(userMessage);

  if (convo.title === "New conversation") {
    convo.title = truncate(outgoingText, 38);
    topbarTitle.textContent = convo.title;
  }

  saveConversations();
  renderHistory(searchInput.value);
  addMessage(userMessage);

  const fileToSend = pendingAttachment;

  userInput.value = "";
  autoResizeTextarea();
  clearPendingAttachment();
  showTyping();

  try {
    const formData = new FormData();
    formData.append("message", outgoingText);
    formData.append("chat_id", currentChatId);
    formData.append("mode", selectedMode);
    formData.append("user_id", currentUserEmail || "");
    formData.append("title", convo.title || "New conversation");

    if (fileToSend) {
      formData.append("file", fileToSend);
    }

    const response = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      body: formData
    });

    const data = await response.json();
    hideTyping();

    if (!response.ok) {
      const assistantMessage = {
        role: "bot",
        text: data.detail || "Something went wrong.",
        sources: [],
        time: getCurrentTime(),
        attachmentName: ""
      };

      convo.messages.push(assistantMessage);
      saveConversations();
      addMessage(assistantMessage);
      return;
    }

    const assistantMessage = {
      role: "bot",
      text: data.answer,
      sources: data.sources || [],
      time: getCurrentTime(),
      attachmentName: data.attachment_name || ""
    };

    convo.messages.push(assistantMessage);
    saveConversations();
    addMessage(assistantMessage);

  } catch (error) {
    hideTyping();

    const assistantMessage = {
      role: "bot",
      text: "Network error. Please try again.",
      sources: [],
      time: getCurrentTime(),
      attachmentName: ""
    };

    convo.messages.push(assistantMessage);
    saveConversations();
    addMessage(assistantMessage);
  } finally {
    hideTyping();
    scrollToBottom();
  }
}

function addMessage(message, shouldScroll = true) {
  if (message.role === "user") {
    const attachHtml = message.attachmentName
      ? `<div class="inline-attachment">📎 ${escapeHtml(message.attachmentName)}</div>`
      : "";

    const el = document.createElement("div");
    el.className = "msg-user";
    el.innerHTML = `
      <div class="user-bubble">
        ${attachHtml}
        ${escapeHtml(message.text)}
        <div class="msg-time">${message.time || ""}</div>
      </div>
    `;
    messagesEl.appendChild(el);
  } else {
    const validSources = (message.sources || []).filter(s => s.url && s.url !== "nan");
    const attachHtml = message.attachmentName
      ? `<div class="bot-attachment-note">Used attached file: <strong>${escapeHtml(message.attachmentName)}</strong></div>`
      : "";

    let sourcesHtml = "";
    if (validSources.length) {
      const chips = validSources.map(src => `
        <a class="source-chip" href="${escapeHtml(src.url)}" target="_blank" rel="noopener noreferrer">
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/>
            <polyline points="15 3 21 3 21 9"/>
            <line x1="10" y1="14" x2="21" y2="3"/>
          </svg>
          ${escapeHtml(src.domain)} · ${escapeHtml(truncate(src.topic, 30))}
        </a>
      `).join("");

      sourcesHtml = `
        <div class="sources-block">
          <div class="sources-title">
            <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
              <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
            </svg>
            Sources
          </div>
          <div class="source-chips">${chips}</div>
        </div>
      `;
    }

    const el = document.createElement("div");
    el.className = "msg-bot";
    el.innerHTML = `
      <div class="bot-header">
        <div class="ai-avatar">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
            <path d="M12 2L3 9v13h18V9L12 2z" stroke="white" stroke-width="2.2"/>
            <circle cx="12" cy="13" r="2" fill="white"/>
          </svg>
        </div>
        <span class="ai-name">Skyify</span>
      </div>
      ${attachHtml}
      <div class="bot-content">${formatText(message.text)}</div>
      ${sourcesHtml}
      <div class="msg-time">${message.time || ""}</div>
    `;
    messagesEl.appendChild(el);
  }

  if (shouldScroll) {
    scrollToBottom();
  }
}

function showWelcome() {
  welcomeScreen.style.display = "";
  messagesWrap.style.display = "none";
}

function hideWelcome() {
  welcomeScreen.style.display = "none";
  messagesWrap.style.display = "block";
}

function showTyping() {
  isLoading = true;
  typingEl.style.display = "flex";
  toggleSendButton();
  scrollToBottom();
}

function hideTyping() {
  isLoading = false;
  typingEl.style.display = "none";
  toggleSendButton();
}

function getCurrentTime() {
  return new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit"
  });
}

function scrollToBottom() {
  requestAnimationFrame(() => {
    chatMain.scrollTop = chatMain.scrollHeight;
    messagesWrap.scrollTop = messagesWrap.scrollHeight;
  });
}

function autoResizeTextarea() {
  userInput.style.height = "auto";
  userInput.style.height = Math.min(userInput.scrollHeight, 160) + "px";
}

function toggleSendButton() {
  sendBtn.disabled = (userInput.value.trim() === "" && !pendingAttachment) || isLoading;
}

function truncate(str, n) {
  return str.length > n ? str.slice(0, n) + "…" : str;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function formatText(text) {
  let h = escapeHtml(text);

  h = h.replace(/\\boxed\{([^}]+)\}/g, '<strong>$1</strong>');
  h = h.replace(/\\times/g, '×');
  h = h.replace(/\\cdot/g, '·');
  h = h.replace(/\\rho/g, 'rho');
  h = h.replace(/\\alpha/g, 'alpha');
  h = h.replace(/\\beta/g, 'beta');
  h = h.replace(/\\gamma/g, 'gamma');
  h = h.replace(/\\Delta/g, 'Delta');
  h = h.replace(/\\theta/g, 'theta');
  h = h.replace(/\\mu/g, 'mu');

  h = h.replace(/\\\[(.*?)\\\]/gs, '$1');
  h = h.replace(/\\\((.*?)\\\)/gs, '$1');
  h = h.replace(/\$\$(.*?)\$\$/gs, '$1');
  h = h.replace(/\$(.*?)\$/gs, '$1');

  h = h.replace(/\^(\d+)/g, '<sup>$1</sup>');
  h = h.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  h = h.replace(/^### (.+)$/gm, "<h3>$1</h3>");
  h = h.replace(/^## (.+)$/gm, "<h3>$1</h3>");
  h = h.replace(/^# (.+)$/gm, "<h2>$1</h2>");

  h = h.replace(
    /(^|\n)([A-Za-z][A-Za-z0-9 _()./+%-]*\s*=\s*[^<\n]+)/g,
    '$1<div class="formula-box">$2</div>'
  );

  h = h.replace(/^[•\-*] (.+)$/gm, "<li>$1</li>");
  h = h.replace(/^\d+\. (.+)$/gm, "<li>$1</li>");

  const hasListItems = /<li>/.test(h);
  if (hasListItems) {
    h = h.replace(/(<li>[\s\S]*?<\/li>\n?)+/g, (m) => `<ul>${m}</ul>`);
  }

  h = h.split(/\n\n+/).map(p => {
    if (
      p.includes("<ul>") ||
      p.includes("<ol>") ||
      p.includes("<h2>") ||
      p.includes("<h3>") ||
      p.includes("formula-box")
    ) {
      return p;
    }
    return `<p>${p.replace(/\n/g, "<br>")}</p>`;
  }).join("");

  return h;
}

function openSidebar() {
  sidebar.classList.add("open");
  sidebarOverlay.classList.add("active");
}

function closeSidebar() {
  sidebar.classList.remove("open");
  sidebarOverlay.classList.remove("active");
}

function setMode(mode) {
  selectedMode = mode;
  modeButtons.forEach(btn => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });

  const placeholders = {
    learn: "Ask to learn an aerospace concept...",
    solve: "Enter a numerical or technical problem...",
    exam: "Ask for an exam-style answer...",
    cfd: "Ask a CFD concept, method, or flow question...",
    units: "Enter a conversion like 250 m/s to km/h..."
  };

  userInput.placeholder = placeholders[mode] || "Message Skyify...";
}

sidebarToggle.addEventListener("click", () => {
  sidebar.classList.contains("open") ? closeSidebar() : openSidebar();
});

sidebarOverlay.addEventListener("click", closeSidebar);
newChatBtn.addEventListener("click", createNewChat);
topNewChat.addEventListener("click", createNewChat);
clearAllBtn.addEventListener("click", clearAllChats);
attachBtn.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (e) => handleSelectedFile(e.target.files[0]));
loginBtn.addEventListener("click", handleLogin);
googleLoginBtn.addEventListener("click", handleGoogleLogin);
logoutBtn.addEventListener("click", handleLogout);

modeButtons.forEach(btn => {
  btn.addEventListener("click", () => setMode(btn.dataset.mode));
});

userInput.addEventListener("input", () => {
  autoResizeTextarea();
  toggleSendButton();
});

userInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!sendBtn.disabled) sendMessage();
  }
});

sendBtn.addEventListener("click", sendMessage);
searchInput.addEventListener("input", () => renderHistory(searchInput.value));

document.querySelectorAll(".sug-card").forEach(btn => {
  btn.addEventListener("click", () => {
    if (!currentChatId) createNewChat();
    userInput.value = btn.dataset.q;
    userInput.dispatchEvent(new Event("input"));
    sendMessage();
  });
});

async function checkHealth() {
  try {
    const r = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(5000) });
    statusDot.className = "dot " + (r.ok ? "online" : "offline");
    statusLabel.textContent = r.ok ? "Online" : "Offline";
  } catch {
    statusDot.className = "dot offline";
    statusLabel.textContent = "Offline";
  }
}

(async function() {
  loadUserEmail();
  if (currentUserEmail) {
    await loadUserHistory();
  } else {
    loadConversations();
    if (!Object.keys(conversations).length) createNewChat();
  }
  renderHistory();
  const activeConversation = currentChatId ? conversations[currentChatId] : null;
  if (activeConversation && activeConversation.messages.length) {
    hideWelcome();
  } else {
    showWelcome();
  }
  renderAttachmentPreview();
  checkHealth();
  setInterval(checkHealth, 30000);
  setMode("learn");
  toggleSendButton();
  userInput.focus();
})();