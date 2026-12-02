const form = document.getElementById("chatForm");
const input = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const conversation = document.getElementById("conversation");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");

const history = [];
let eyeAwakened = false;

function awakenHuss() {
    if (eyeAwakened) return;
    eyeAwakened = true;

    const eye = document.getElementById("eyeReveal");
    if (eye) eye.classList.add("awake");

    try {
        const AudioContext =
            window.AudioContext || window.webkitAudioContext;

        if (!AudioContext) return;

        const ctx = new AudioContext();
        const oscillator = ctx.createOscillator();
        const gain = ctx.createGain();

        oscillator.type = "sawtooth";
        oscillator.frequency.setValueAtTime(95, ctx.currentTime);
        oscillator.frequency.exponentialRampToValueAtTime(
            38, ctx.currentTime + 0.9
        );

        gain.gain.setValueAtTime(0.0001, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(
            0.12, ctx.currentTime + 0.15
        );
        gain.gain.exponentialRampToValueAtTime(
            0.0001, ctx.currentTime + 1.1
        );

        oscillator.connect(gain);
        gain.connect(ctx.destination);

        oscillator.start();
        oscillator.stop(ctx.currentTime + 1.1);

        oscillator.onended = () => ctx.close();
    } catch (error) {
        console.warn("Audio unavailable:", error);
    }
}

function setStatus(online, text) {
    if (statusDot) {
        statusDot.classList.toggle("online", online);
    }

    if (statusText) {
        statusText.textContent = text;
    }
}

function scrollConversation() {
    conversation.scrollTop = conversation.scrollHeight;
}

function addMessage(role, content) {
    const opening = document.getElementById("opening");
    if (opening) opening.remove();

    const message = document.createElement("article");
    message.className = `message ${role}`;

    const label = document.createElement("div");
    label.className = "message-label";
    label.textContent = role === "user" ? "YOU" : "HUSS";

    const body = document.createElement("div");
    body.className = "message-content";
    body.textContent = content;

    message.append(label, body);
    conversation.appendChild(message);

    scrollConversation();
    return body;
}

async function checkConnection() {
    try {
        const response = await fetch("/api/health");
        if (!response.ok) throw new Error("Offline");

        setStatus(true, "ONLINE");
    } catch {
        setStatus(false, "OFFLINE");
    }
}

input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 150)}px`;
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const content = input.value.trim();
    if (!content || sendButton.disabled) return;

    awakenHuss();

    addMessage("user", content);

    const userMessage = { role: "user", content };
    history.push(userMessage);

    input.value = "";
    input.style.height = "auto";
    sendButton.disabled = true;

    setStatus(false, "THINKING");

    const replyElement = addMessage("assistant", "");

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                messages: history.slice(-10)
            })
        });

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || "Server error");
        }

        if (!response.body) {
            throw new Error("Streaming is unavailable.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        let buffer = "";
        let fullReply = "";
        let finished = false;

        while (!finished) {
            const { value, done } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });

            const events = buffer.split("\n\n");
            buffer = events.pop();

            for (const event of events) {
                const line = event
                    .split(/\r?\n/)
                    .find(line => line.trimStart().startsWith("data:"));

                if (!line) continue;

                const data = line.slice(5).trim();

                if (data === "[DONE]") {
                    finished = true;
                    break;
                }

                const payload = JSON.parse(data);

                if (payload.error) {
                    throw new Error(payload.error);
                }

                if (typeof payload.token === "string") {
                    fullReply += payload.token;
                    replyElement.textContent = fullReply;
                    scrollConversation();
                }
            }
        }

        if (!fullReply) {
            throw new Error("Huss returned an empty response.");
        }

        history.push({
            role: "assistant",
            content: fullReply
        });

        setStatus(true, "ONLINE");

    } catch (error) {
        replyElement.textContent =
            `Something went wrong: ${error.message}`;

        const failedIndex = history.indexOf(userMessage);

        if (failedIndex !== -1) {
            history.splice(failedIndex, 1);
        }

        setStatus(false, "CONNECTION ERROR");
        console.error("Huss chat error:", error);

    } finally {
        sendButton.disabled = false;
        input.focus();
        scrollConversation();
    }
});

checkConnection();
setInterval(checkConnection, 15000);
