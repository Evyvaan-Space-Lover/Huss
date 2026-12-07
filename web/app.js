const form = document.getElementById("chatForm");
const input = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const conversation = document.getElementById("conversation");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");

const history = [];
let eyeAwakened = false;

const microwaveAudio = new Audio("/static/assets/microwave.mp3");
microwaveAudio.loop = true;
microwaveAudio.volume = 0.18;

const tingAudio = new Audio("/static/assets/microwave-ting.mp3");
tingAudio.volume = 0.4;

let activeOperations = 0;
let operationFinished = false;

function beginBusyOperation() {
    activeOperations++;

    if (activeOperations === 1) {
        operationFinished = false;
        microwaveAudio.currentTime = 0;
        microwaveAudio.play().catch(e =>
            console.warn("microwave audio broken:", e)
        );
    }
}

function finishBusyOperation(finished) {
    if (finished) operationFinished = true;

    activeOperations = Math.max(0, activeOperations - 1);

    if (activeOperations === 0) {
        microwaveAudio.pause();
        microwaveAudio.currentTime = 0;

        if (operationFinished) {
            tingAudio.currentTime = 0;
            tingAudio.play().catch(err =>
                console.warn("ting failed:", err)
            );
        }

        operationFinished = false;
    }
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

function awakenHuss() {
    if (eyeAwakened) return;

    eyeAwakened = true;

    const eye = document.getElementById("eyeReveal");
    if (eye) eye.classList.add("awake");

    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;

        const ctx = new AudioContext();
        const osc = ctx.createOscillator();
        const gainNode = ctx.createGain();

        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(95, ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(
            38,
            ctx.currentTime + 0.9
        );

        gainNode.gain.setValueAtTime(0.0001, ctx.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(
            0.12,
            ctx.currentTime + 0.15
        );
        gainNode.gain.exponentialRampToValueAtTime(
            0.0001,
            ctx.currentTime + 1.1
        );

        osc.connect(gainNode);
        gainNode.connect(ctx.destination);

        osc.start();
        osc.stop(ctx.currentTime + 1.1);
        osc.onended = () => ctx.close();

    } catch (err) {
        console.warn("audio context died:", err);
    }
}

function setStatus(online, text) {
    if (statusDot) statusDot.classList.toggle("online", online);
    if (statusText) statusText.textContent = text;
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

async function waitForTaskCompletion(taskId) {
    while (true) {
        const res = await fetch(
            cleanApiPath(`/api/tasks/${taskId}`)
        );

        if (!res.ok) {
            throw new Error(`Could not monitor task #${taskId}.`);
        }

        const taskData = await res.json();
        await loadTaskDetail(taskId);

        const status = String(taskData.status || "").toLowerCase();

        if (
            status === "completed" ||
            status === "failed" ||
            status === "paused"
        ) {
            await loadTaskList();
            return taskData;
        }

        setStatus(false, `TASK #${taskId} ${status.toUpperCase()}`);
        await sleep(2500);
    }
}

function processSseEvents(buffer, onEvent) {
    const normalized = buffer
        .replace(/\r\n/g, "\n")
        .replace(/\r/g, "\n");

    const events = normalized.split("\n\n");
    const remainder = events.pop() || "";

    for (const event of events) {
        const lines = event.split("\n");

        const dataLines = lines
            .filter(line => line.trimStart().startsWith("data:"))
            .map(line => line.replace(/^\s*data:\s?/, ""));

        if (dataLines.length > 0) {
            onEvent(dataLines.join("\n"));
        }
    }

    return remainder;
}

function parseSsePayload(chunkData) {
    const value = chunkData.trim();

    if (!value || value === "[DONE]") {
        return { done: true };
    }

    try {
        const payload = JSON.parse(value);

        if (!payload || typeof payload !== "object") {
            return {
                error: "Huss returned an invalid streaming response."
            };
        }

        return payload;

    } catch (error) {
        console.warn("Ignoring malformed SSE payload:", value, error);
        return { malformed: true };
    }
}

input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 150)}px`;
});

form.addEventListener("submit", async (evt) => {
    evt.preventDefault();

    const content = input.value.trim();
    if (!content || sendButton.disabled) return;

    awakenHuss();
    addMessage("user", content);

    const userMessage = { role: "user", content };
    history.push(userMessage);

    input.value = "";
    input.style.height = "auto";
    sendButton.disabled = true;

    setStatus(false, "enslaving braincells");
    beginBusyOperation();

    const actualReplyEl = addMessage("assistant", "");
    let chatFinished = false;

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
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

        let buf = "";
        let fullReply = "";
        let doneReading = false;

        while (!doneReading) {
            const { value, done } = await reader.read();
            if (done) break;

            buf += decoder.decode(value, { stream: true });

            buf = processSseEvents(buf, chunkData => {
                const payload = parseSsePayload(chunkData);

                if (payload.done) {
                    doneReading = true;
                    return;
                }

                if (payload.error) {
                    throw new Error(payload.error);
                }

                if (payload.malformed) return;

                if (typeof payload.token === "string") {
                    fullReply += payload.token;
                    actualReplyEl.textContent = fullReply;
                    scrollConversation();
                }
            });
        }

        if (!fullReply) {
            throw new Error("Huss returned an empty response.");
        }

        const queuedTaskMatch = fullReply.match(/Task #(\d+)/i);

        if (queuedTaskMatch) {
            const tid = Number(queuedTaskMatch[1]);

            setStatus(false, `TASK #${tid} QUEUED`);

            const completedTask = await waitForTaskCompletion(tid);

            actualReplyEl.textContent =
                `${fullReply}\n\n` +
                `TASK STATUS: ${completedTask.status.toUpperCase()}\n\n` +
                `${completedTask.result || "No task result recorded."}`;
        }

        history.push({
            role: "assistant",
            content: fullReply
        });

        chatFinished = true;
        setStatus(true, "ONLINE");

    } catch (err) {
        actualReplyEl.textContent =
            `Something went wrong: ${err.message}`;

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

async function checkConnection() {
    try {
        const response = await fetch("/api/health");
        if (!response.ok) throw new Error("Offline");
    } catch (error) {
        // The visual status is controlled by chat/task operations.
    }
}

checkConnection();
setInterval(checkConnection, 15000);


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
    title.textContent = `#${task.id} — ${task.title}`;

    const meta = document.createElement("span");
    meta.className = "task-entry-meta";

    const status = document.createElement("span");
    status.className = `task-status ${statusClass(task.status)}`;
    status.textContent = String(task.status || "unknown").toUpperCase();

    const priority = document.createElement("span");
    priority.textContent = `PRIORITY ${task.priority ?? "—"}`;

    meta.append(status, priority);
    button.append(title, meta);

    button.addEventListener("click", () => {
        selectedTaskId = Number(task.id);
        loadTaskDetail(selectedTaskId);
        loadTaskList();
    });

    return button;
}

async function loadTaskList() {
    if (taskRefreshInProgress) return;

    taskRefreshInProgress = true;

    try {
        const response = await fetch(cleanApiPath("/api/tasks"));

        if (!response.ok) {
            throw new Error(
                `Could not retrieve task queue. HTTP ${response.status}`
            );
        }

        const data = await response.json();
        const tasks = Array.isArray(data.tasks) ? data.tasks : [];

        taskList.replaceChildren();

        if (tasks.length === 0) {
            const empty = document.createElement("p");
            empty.className = "task-empty";
            empty.textContent =
                "The queue is empty. Issue a directive above.";

            taskList.appendChild(empty);

        } else {
            tasks.forEach(task => {
                taskList.appendChild(makeTaskEntry(task));
            });
        }

        taskCount.textContent =
            `${tasks.length} RECORD${tasks.length === 1 ? "" : "S"} FOUND`;

        if (
            selectedTaskId !== null &&
            tasks.some(task => Number(task.id) === selectedTaskId)
        ) {
            await loadTaskDetail(selectedTaskId);

        } else if (selectedTaskId === null && tasks.length > 0) {
            selectedTaskId = Number(tasks[0].id);
            await loadTaskDetail(selectedTaskId);

            taskList.replaceChildren(...tasks.map(makeTaskEntry));
        }

    } catch (err) {
        taskCount.textContent = "The Gewritu are lost";
        console.error("Huss task list error:", err);

    } finally {
        taskRefreshInProgress = false;
    }
}

async function loadTaskDetail(taskId) {
    try {
        const response = await fetch(
            cleanApiPath(`/api/tasks/${taskId}`)
        );

        if (!response.ok) {
            throw new Error(
                `Could not retrieve this task. HTTP ${response.status}`
            );
        }

        const task = await response.json();
        taskDetail.replaceChildren();

        taskDetailStatus.className =
            `task-status ${statusClass(task.status)}`;

        taskDetailStatus.textContent =
            String(task.status || "unknown").toUpperCase();

        const title = document.createElement("h4");
        title.className = "task-detail-title";
        title.textContent = `#${task.id} — ${task.title}`;

        const meta = document.createElement("p");
        meta.className = "task-detail-meta";
        meta.textContent =
            `Priority: ${task.priority} · Created: ${task.created_at || "Unknown"}`;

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
                    const res = await fetch(
                        cleanApiPath(`/api/tasks/${task.id}/retry`),
                        { method: "POST" }
                    );

                    const dat = await res.json();

                    if (!res.ok) {
                        throw new Error(dat.detail || "Retry failed.");
                    }

                    selectedTaskId = Number(dat.id);

                    await loadTaskList();
                    await loadTaskDetail(selectedTaskId);

                } catch (retryErr) {
                    retryButton.disabled = false;
                    retryButton.textContent = "RETRY FAILED";
                    console.error("Task retry error:", retryErr);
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
        resultHeading.textContent =
            task.status === "failed" ? "FAILURE REPORT" : "RESULT";

        const result = document.createElement("div");
        result.className = "task-result";

        if (task.status === "failed") {
            result.classList.add("task-error");
        }

        result.textContent = task.result || (
            task.status === "running"
                ? "Huss is working on this bebod..."
                : "No result has been recorded yet."
        );

        resultSection.append(resultHeading, result);
        taskDetail.appendChild(resultSection);

    } catch (err) {
        taskDetailStatus.textContent = "gone";
        taskDetail.textContent = err.message;
        console.error("Huss task detail error:", err);
    }
}

if (taskForm) {
    taskForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        const taskTextVal = taskInput.value.trim();

        if (!taskTextVal || taskSubmit.disabled) return;

        taskSubmit.disabled = true;
        taskSubmit.textContent = "Yeeting the pigeon...";

        beginBusyOperation();

        let taskFinished = false;

        try {
            const response = await fetch(
                cleanApiPath("/api/tasks"),
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        task: taskTextVal,
                        priority: Number(taskPriority.value)
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Huss could not finish this bebod."
                );
            }

            taskInput.value = "";
            selectedTaskId = Number(data.id);

            await loadTaskList();
            await loadTaskDetail(selectedTaskId);

            setStatus(false, `TASK #${selectedTaskId} QUEUED`);

            const completedTask =
                await waitForTaskCompletion(selectedTaskId);

            taskFinished = true;

            setStatus(
                true,
                `TASK #${selectedTaskId} ${completedTask.status.toUpperCase()}`
            );

        } catch (err) {
            setStatus(false, "TASK ERROR");
            taskDetail.textContent = err.message;
            console.error("Huss bebod creation error:", err);

        } finally {
            finishBusyOperation(taskFinished);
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