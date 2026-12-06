const appEl = document.querySelector(".msg-app");
const convoList = document.getElementById("convoList");
const thread = document.getElementById("thread");
const chatTitle = document.getElementById("chatTitle");
const chatListing = document.getElementById("chatListing");
const composer = document.getElementById("composer");
const input = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendBtn");
const showInbox = document.getElementById("showInbox");

let activeId = null;
let conversations = [];
let stream = null;

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function formatTime(value) {
    if (!value) return "";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "" : date.toLocaleString([], {
        month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
    });
}

async function fetchConversations(userId) {
    return window.ksuSession.api(`/conversations?user_id=${encodeURIComponent(userId)}`);
}

async function fetchMessages(conversationId, userId) {
    return window.ksuSession.api(
        `/conversations/${conversationId}/messages?user_id=${encodeURIComponent(userId)}`
    );
}

async function sendMessage(conversationId, userId, text) {
    return window.ksuSession.api(`/conversations/${conversationId}/messages`, {
        json: { user_id: userId, text }
    });
}

function renderInbox() {
    convoList.replaceChildren();
    if (conversations.length === 0) {
        convoList.append(el("li", "empty", "No messages yet. Open a listing and choose Message seller."));
        return;
    }

    for (const conversation of conversations) {
        const li = el("li");
        const button = el("button", `convo${conversation.Conversation_ID === activeId ? " active" : ""}`);
        button.type = "button";
        const top = el("div", "convo-top");
        top.append(
            el("span", "convo-name", conversation.Other_User_ID || "Unknown"),
            el("span", "convo-time", formatTime(conversation.Last_Sent_At))
        );
        button.append(top, el("div", "convo-item", conversation.Item_Name || "Listing"));
        if (conversation.Last_Message) {
            button.append(el("div", "convo-preview", conversation.Last_Message));
        }
        button.addEventListener("click", () => openConversation(conversation.Conversation_ID));
        li.append(button);
        convoList.append(li);
    }
}

function renderThread(messages, userId) {
    thread.replaceChildren();
    if (messages.length === 0) {
        thread.append(el("p", "empty", "No messages yet. Say hello."));
        return;
    }

    for (const message of messages) {
        const mine = String(message.Sender_ID) === String(userId);
        const bubble = el("div", `bubble ${mine ? "mine" : "theirs"}`);
        bubble.append(document.createTextNode(message.Message_Text), el("small", "", formatTime(message.Sent_At)));
        thread.append(bubble);
    }
    thread.scrollTop = thread.scrollHeight;
}

async function openConversation(id) {
    const userId = window.ksuSession.get();
    if (!userId) return;
    activeId = id;
    const conversation = conversations.find((item) => item.Conversation_ID === id);
    chatTitle.textContent = conversation ? conversation.Other_User_ID : "Conversation";
    chatListing.textContent = conversation ? `About: ${conversation.Item_Name || "listing"}` : "";
    input.disabled = false;
    sendBtn.disabled = false;
    appEl.classList.add("in-chat");
    renderInbox();
    try {
        renderThread(await fetchMessages(id, userId), userId);
    } catch (error) {
        thread.textContent = error.message;
    }
    input.focus();
}

composer.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    const userId = window.ksuSession.get();
    if (!text || activeId === null || !userId) return;
    input.value = "";
    sendBtn.disabled = true;
    try {
        await sendMessage(activeId, userId, text);
        renderThread(await fetchMessages(activeId, userId), userId);
        conversations = await fetchConversations(userId);
        renderInbox();
    } catch (error) {
        input.value = text;
        thread.append(el("p", "empty", error.message));
    } finally {
        sendBtn.disabled = false;
    }
});

showInbox.addEventListener("click", () => appEl.classList.remove("in-chat"));

async function init() {
    const userId = await window.ksuSession.ensure();
    if (!userId) {
        convoList.append(el("li", "empty", "Sign in to view your messages."));
        return;
    }
    try {
        conversations = await fetchConversations(userId);
        renderInbox();
        const requestedId = Number(new URLSearchParams(window.location.search).get("conversation"));
        if (requestedId) {
            await openConversation(requestedId);
        }
        stream = new EventSource(`/conversations/stream?user_id=${encodeURIComponent(userId)}`);
        stream.addEventListener("message", async () => {
            conversations = await fetchConversations(userId);
            renderInbox();
            if (activeId !== null) {
                renderThread(await fetchMessages(activeId, userId), userId);
            }
        });
    } catch (error) {
        convoList.append(el("li", "empty", error.message));
    }
}

window.addEventListener("beforeunload", () => stream?.close());
init();
