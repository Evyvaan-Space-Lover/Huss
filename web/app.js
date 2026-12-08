const form = document.getElementById("chatForm");
const input = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const conversation = document.getElementById("conversation");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");

const history = [];
let eyeAwakened = false;
let activeOperations = 0;
let operationFinished = false;

const microwaveAudio = new Audio("/static/assets/microwave.mp3");
microwaveAudio.loop = true;
microwaveAudio.volume = 0.18;

const tingAudio = new Audio("/static/assets/microwave-ting.mp3");
tingAudio.volume = 0.4;


function beginBusyOperation() {
    activeOperations += 1;

    if (activeOperations === 1) {
        operationFinished = false;
        microwaveAudio.currentTime = 0;
        microwaveAudio.play().catch(err => {
            console.warn("could not play microwave sound", err);
        });
    }
}

function finishBusyOperation(finished) {
    if (finished) {
        operationFinished = true;
    }

    activeOperations = Math.max(0, activeOperations - 1);
    if (activeOperations > 0) return;

    microwaveAudio.pause();
    microwaveAudio.currentTime = 0;

    if (operationFinished) {
        tingAudio.currentTime = 0;
        tingAudio.play().catch(err => {
            console.warn("could not play completion sound", err);
        });
    }

    operationFinished = false;
}

function cleanApiPath(path) {
    return path.replace(/[\u200B-\u200D\u2060\uFEFF]/g, "");
}

function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

function statusClass(status) {
    return String(status || "unknown")
        .toLowerCase()
        .replace(/[^a-z-]/g, "");
}

function setStatus(online, text) {
    if (statusDot) statusDot.classList.toggle("online", online);
    if (statusText) statusText.textContent = text;
}

function awakenHuss() {
    if (eyeAwakened) return;
    eyeAwakened = true;

    const eye = document.getElementById("eyeReveal");
    if (eye) eye.classList.add("awake");

    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;

        const ctx = new AudioContext();
        const oscillator = ctx.createOscillator();
        const gain = ctx.createGain();

        oscillator.type = "sawtooth";
        oscillator.frequency.setValueAtTime(95, ctx.currentTime);
        oscillator.frequency.exponentialRampToValueAtTime(38, ctx.currentTime + 0.9);

        gain.gain.setValueAtTime(0.0001, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.12, ctx.currentTime + 0.15);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 1.1);

        oscillator.connect(gain);
        gain.connect(ctx.destination);

        oscillator.start();
        oscillator.stop(ctx.currentTime + 1.1);
        oscillator.onended = () => ctx.close();
    } catch (err) {
        console.warn("audio context failed", err);
    }
}

function scrollConversation() {
    if (conversation) {
        conversation.scrollTop = conversation.scrollHeight;
    }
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

async function waitForTaskCompletion(taskId) {
    while (true) {
        const res = await fetch(cleanApiPath(`/api/tasks/${taskId}`));
        if (!res.ok) {
            throw await apiError(res, `Could not monitor task #${taskId}`);
        }

        const task = await res.json();
        await loadTaskDetail(taskId);

        const status = String(task.status || "").toLowerCase();
        if (status === "completed" || status === "failed" || status === "paused") {
            await loadTaskList();
            return task;
        }

        setStatus(false, `TASK #${taskId} ${status.toUpperCase()}`);
        await sleep(2500);
    }
}

function getSseData(event) {
    return event
        .split("\n")
        .filter(line => line.trimStart().startsWith("data:"))
        .map(line => line.replace(/^\s*data:\s?/, ""))
        .join("\n");
}

async function readChatStream(response, onToken) {
    if (!response.body) {
        throw new Error("Streaming is unavailable in this browser.");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let fullReply = "";
    let finished = false;

    function handleEvent(event) {
        const raw = getSseData(event).trim();
        if (!raw) return;

        if (raw === "[DONE]") {
            finished = true;
            return;
        }

        try {
            const payload = JSON.parse(raw);

            if (payload.error) {
                throw new Error(payload.error);
            }

            if (typeof payload.token === "string") {
                fullReply += payload.token;
                onToken(fullReply);
            }
        } catch (err) {
            if (err.message !== "Unexpected end of JSON input") {
                throw err;
            }
        }
    }

    while (!finished) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true })
            .replace(/\r\n/g, "\n")
            .replace(/\r/g, "\n");

        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const part of parts) {
            handleEvent(part);
            if (finished) break;
        }
    }

    buffer += decoder.decode();
    if (buffer.trim()) {
        handleEvent(buffer);
    }

    return fullReply;
}

async function apiError(response, fallback) {
    try {
        const data = await response.json();
        if (data.detail) return new Error(data.detail);
        if (data.error) return new Error(data.error);
    } catch (_) {
        // keep the fallback below
    }

    return new Error(`${fallback} (HTTP ${response.status})`);
}


if (input) {
    input.addEventListener("input", () => {
        input.style.height = "auto";
        input.style.height = `${Math.min(input.scrollHeight, 150)}px`;
    });
}

if (form) {
    form.addEventListener("submit", async event => {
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

        setStatus(false, "CONTACTING HUSS AI");
        beginBusyOperation();

        const replyElement = addMessage("assistant", "");
        let chatFinished = false;

        try {
            const response = await fetch(cleanApiPath("/api/chat"), {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ messages: history.slice(-10) })
            });

            if (!response.ok) {
                throw await apiError(response, "Chat request failed");
            }

            const reply = await readChatStream(response, text => {
                replyElement.textContent = text;
                scrollConversation();
            });

            if (!reply.trim()) {
                throw new Error("Huss returned an empty response.");
            }

            let displayReply = reply;
            const taskMatch = reply.match(/Task #(\d+)/i);

            if (taskMatch) {
                const taskId = Number(taskMatch[1]);
                setStatus(false, `TASK #${taskId} QUEUED`);

                const task = await waitForTaskCompletion(taskId);
                displayReply += `\n\nTASK STATUS: ${String(task.status).toUpperCase()}\n\n${task.result || "No task result recorded."}`;
                replyElement.textContent = displayReply;
            }

            history.push({ role: "assistant", content: displayReply });
            chatFinished = true;
            setStatus(true, "ONLINE");

        } catch (err) {
            replyElement.textContent = `Something went wrong: ${err.message}`;

            const failedIndex = history.indexOf(userMessage);
            if (failedIndex !== -1) {
                history.splice(failedIndex, 1);
            }

            setStatus(false, "CONNECTION ERROR");
            console.error("Huss chat error:", err);

        } finally {
            finishBusyOperation(chatFinished);
            sendButton.disabled = false;
            input.focus();
            scrollConversation();
        }
    });
}

const taskForm = document.getElementById("taskForm");
const taskInput = document.getElementById("taskInput");
const taskPriority = document.getElementById("taskPriority");
const taskSubmit = document.getElementById("taskSubmit");
const taskList = document.getElementById("taskList");
const taskCount = document.getElementById("taskCount");
const taskDetail = document.getElementById("taskDetail");
const taskDetailStatus = document.getElementById("taskDetailStatus");
const refreshTasksButton = document.getElementById("refreshTasks");

let selectedTaskId = null;
let taskRefreshInProgress = false;


function makeTaskEntry(task) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "task-entry";

    if (Number(task.id) === Number(selectedTaskId)) {
        button.classList.add("selected");
    }

    const title = document.createElement("span");
    title.className = "task-entry-title";
    title.textContent = `#${task.id} — ${task.title || "Untitled task"}`;

    const meta = document.createElement("span");
    meta.className = "task-entry-meta";

    const status = document.createElement("span");
    status.className = `task-status ${statusClass(task.status)}`;
    status.textContent = String(task.status || "unknown").toUpperCase();

    const priority = document.createElement("span");
    priority.textContent = `PRIORITY ${task.priority ?? "—"}`;

    meta.append(status, priority);
    button.append(title, meta);

    button.addEventListener("click", async () => {
        selectedTaskId = Number(task.id);
        await loadTaskDetail(selectedTaskId);
        await loadTaskList();
    });

    return button;
}

async function loadTaskList() {
    if (!taskList || taskRefreshInProgress) return;
    taskRefreshInProgress = true;

    try {
        const response = await fetch(cleanApiPath("/api/tasks"));
        if (!response.ok) {
            throw await apiError(response, "Could not retrieve task queue");
        }

        const data = await response.json();
        const tasks = Array.isArray(data.tasks) ? data.tasks : [];

        taskList.replaceChildren();

        if (tasks.length === 0) {
            const empty = document.createElement("p");
            empty.className = "task-empty";
            empty.textContent = "The queue is empty. Issue a directive above.";
            taskList.appendChild(empty);
        } else {
            tasks.forEach(task => {
                taskList.appendChild(makeTaskEntry(task));
            });
        }

        if (taskCount) {
            taskCount.textContent = `${tasks.length} RECORD${tasks.length === 1 ? "" : "S"} FOUND`;
        }

        if (selectedTaskId !== null && tasks.some(task => Number(task.id) === selectedTaskId)) {
            await loadTaskDetail(selectedTaskId);
        } else if (selectedTaskId === null && tasks.length > 0) {
            selectedTaskId = Number(tasks[0].id);
            await loadTaskDetail(selectedTaskId);
            taskList.replaceChildren(...tasks.map(makeTaskEntry));
        }

    } catch (err) {
        if (taskCount) taskCount.textContent = "Could not load the task queue";
        console.error("Huss task list error:", err);

    } finally {
        taskRefreshInProgress = false;
    }
}

async function loadTaskDetail(taskId) {
    if (!taskDetail) return;

    try {
        const response = await fetch(cleanApiPath(`/api/tasks/${taskId}`));
        if (!response.ok) {
            throw await apiError(response, "Could not retrieve this task");
        }

        const task = await response.json();
        taskDetail.replaceChildren();

        if (taskDetailStatus) {
            taskDetailStatus.className = `task-status ${statusClass(task.status)}`;
            taskDetailStatus.textContent = String(task.status || "unknown").toUpperCase();
        }

        const title = document.createElement("h4");
        title.className = "task-detail-title";
        title.textContent = `#${task.id} — ${task.title || "Untitled task"}`;

        const meta = document.createElement("p");
        meta.className = "task-detail-meta";
        meta.textContent = `Priority: ${task.priority ?? "—"} · Created: ${task.created_at || "Unknown"}`;

        taskDetail.append(title, meta);

        if (task.status === "failed" || task.status === "paused") {
            const retryButton = document.createElement("button");
            retryButton.type = "button";
            retryButton.className = "task-retry-button";
            retryButton.textContent = "RETRY TASK";

            retryButton.addEventListener("click", async () => {
                retryButton.disabled = true;
                retryButton.textContent = "QUEUING...";

                try {
                    const res = await fetch(cleanApiPath(`/api/tasks/${task.id}/retry`), {
                        method: "POST"
                    });

                    const data = await res.json();
                    if (!res.ok) throw new Error(data.detail || "Retry failed.");

                    selectedTaskId = Number(data.id);
                    await loadTaskList();
                    await loadTaskDetail(selectedTaskId);

                } catch (err) {
                    retryButton.disabled = false;
                    retryButton.textContent = "RETRY FAILED";
                    console.error("Task retry error:", err);
                }
            });

            taskDetail.appendChild(retryButton);
        }

        const logsSection = document.createElement("section");
        logsSection.className = "task-detail-section";

        const logsHeading = document.createElement("h4");
        logsHeading.textContent = "EXECUTION LOG";

        const logs = document.createElement("ol");
        logs.className = "task-log-list";

        const entries = Array.isArray(task.logs) ? task.logs : [];
        if (entries.length === 0) {
            const item = document.createElement("li");
            item.textContent = "No execution entries yet.";
            logs.appendChild(item);
        } else {
            entries.forEach(entry => {
                const item = document.createElement("li");
                item.textContent = String(entry);
                logs.appendChild(item);
            });
        }

        logsSection.append(logsHeading, logs);
        taskDetail.appendChild(logsSection);

        const resultSection = document.createElement("section");
        resultSection.className = "task-detail-section";

        const resultHeading = document.createElement("h4");
        resultHeading.textContent = task.status === "failed" ? "FAILURE REPORT" : "RESULT";

        const result = document.createElement("div");
        result.className = "task-result";
        if (task.status === "failed") result.classList.add("task-error");

        result.textContent = task.result || (
            task.status === "running"
                ? "Huss is working on this bebod..."
                : "No result has been recorded yet."
        );

        resultSection.append(resultHeading, result);
        taskDetail.appendChild(resultSection);

    } catch (err) {
        if (taskDetailStatus) taskDetailStatus.textContent = "ERROR";
        taskDetail.textContent = err.message;
        console.error("Huss task detail error:", err);
    }
}

if (taskForm) {
    taskForm.addEventListener("submit", async event => {
        event.preventDefault();

        const taskText = taskInput.value.trim();
        if (!taskText || taskSubmit.disabled) return;

        taskSubmit.disabled = true;
        taskSubmit.textContent = "Yeeting the pigeon...";

        beginBusyOperation();
        let finished = false;

        try {
            const response = await fetch(cleanApiPath("/api/tasks"), {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    task: taskText,
                    priority: Number(taskPriority.value)
                })
            });

            if (!response.ok) {
                throw await apiError(response, "Could not create task");
            }

            const task = await response.json();
            taskInput.value = "";
            selectedTaskId = Number(task.id);

            await loadTaskList();
            await loadTaskDetail(selectedTaskId);

            setStatus(false, `TASK #${selectedTaskId} QUEUED`);

            const completed = await waitForTaskCompletion(selectedTaskId);
            finished = true;

            setStatus(
                completed.status === "completed",
                `TASK #${selectedTaskId} ${String(completed.status).toUpperCase()}`
            );

        } catch (err) {
            setStatus(false, "TASK ERROR");
            if (taskDetail) taskDetail.textContent = err.message;
            console.error("Huss task creation error:", err);

        } finally {
            finishBusyOperation(finished);
            taskSubmit.disabled = false;
            taskSubmit.textContent = "Queue Decrees";
        }
    });
}

if (refreshTasksButton) {
    refreshTasksButton.addEventListener("click", loadTaskList);
}

if (taskList) {
    loadTaskList();
    setInterval(loadTaskList, 4000);
}

async function checkConnection() {
    try {
        const response = await fetch(cleanApiPath("/api/health"));
        if (!response.ok) throw new Error("API unavailable");
    } catch (err) {
        console.warn("Huss health check failed:", err);
    }
}

checkConnection();
setInterval(checkConnection, 15000);
