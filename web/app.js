const form = document.getElementById("chatForm");
const input = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const conversation = document.getElementById("conversation");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");

const history = [];
let eyeAwakened = false;

const microwaveAudio = new Audio(
    "/static/assets/microwave.mp3"
);
microwaveAudio.loop = true;
microwaveAudio.volume = 0.18;

const tingAudio = new Audio(
    "/static/assets/microwave-ting.mp3"
);
tingAudio.volume = 0.4;

let activeOperations = 0;
let operationFinished = false;

function beginBusyOperation() {
    activeOperations++;

    if (activeOperations === 1) {
        operationFinished = false;
        microwaveAudio.currentTime = 0;

        microwaveAudio.play().catch(error => {
            console.warn("Microwave audio unavailable:", error);
        });
    }
}

function finishBusyOperation(finished) {
    if (finished) {
        operationFinished = true;
    }

    activeOperations = Math.max(0, activeOperations - 1);

    if (activeOperations === 0) {
        microwaveAudio.pause();
        microwaveAudio.currentTime = 0;

        if (operationFinished) {
            tingAudio.currentTime = 0;

            tingAudio.play().catch(error => {
                console.warn("Ting audio unavailable:", error);
            });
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

        oscillator.frequency.setValueAtTime(
            95,
            ctx.currentTime
        );

        oscillator.frequency.exponentialRampToValueAtTime(
            38,
            ctx.currentTime + 0.9
        );

        gain.gain.setValueAtTime(
            0.0001,
            ctx.currentTime
        );

        gain.gain.exponentialRampToValueAtTime(
            0.12,
            ctx.currentTime + 0.15
        );

        gain.gain.exponentialRampToValueAtTime(
            0.0001,
            ctx.currentTime + 1.1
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

    label.textContent =
        role === "user" ? "YOU" : "HUSS";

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

        if (!response.ok) {
            throw new Error("Offline");
        }

        setStatus(true, "ONLINE");

    } catch {
        setStatus(false, "OFFLINE");
    }
}


async function waitForTaskCompletion(taskId) {
    while (true) {
        const response = await fetch(
            cleanApiPath(`/api/tasks/${taskId}`)
        );

        if (!response.ok) {
            throw new Error(
                `Could not monitor task #${taskId}.`
            );
        }

        const task = await response.json();

        await loadTaskDetail(taskId);

        const status = String(task.status || "").toLowerCase();

        if (
            status === "completed" ||
            status === "failed" ||
            status === "paused"
        ) {
            await loadTaskList();
            return task;
        }

        setStatus(
            false,
            `TASK #${taskId} ${status.toUpperCase()}`
        );

        await sleep(2500);
    }
}


input.addEventListener("input", () => {
    input.style.height = "auto";

    input.style.height =
        `${Math.min(input.scrollHeight, 150)}px`;
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const content = input.value.trim();

    if (!content || sendButton.disabled) return;

    awakenHuss();

    addMessage("user", content);

    const userMessage = {
        role: "user",
        content
    };

    history.push(userMessage);

    input.value = "";
    input.style.height = "auto";
    sendButton.disabled = true;

    setStatus(false, "THINKING");

    beginBusyOperation();

    const replyElement = addMessage("assistant", "");

    let chatFinished = false;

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

            throw new Error(
                data.detail || "Server error"
            );
        }

        if (!response.body) {
            throw new Error(
                "Streaming is unavailable."
            );
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        let buffer = "";
        let fullReply = "";
        let finished = false;

        while (!finished) {
            const { value, done } = await reader.read();

            if (done) break;

            buffer += decoder.decode(
                value,
                { stream: true }
            );

            const events = buffer.split("\n\n");
            buffer = events.pop();

            for (const event of events) {
                const line = event
                    .split(/\r?\n/)
                    .find(line =>
                        line.trimStart().startsWith("data:")
                    );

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
            throw new Error(
                "Huss returned an empty response."
            );
        }

        // Detect automatically queued tasks.
        const queuedTaskMatch = fullReply.match(
            /Task #(\d+)/i
        );

        if (queuedTaskMatch) {
            const taskId = Number(queuedTaskMatch[1]);

            setStatus(
                false,
                `TASK #${taskId} QUEUED`
            );

            const completedTask =
                await waitForTaskCompletion(taskId);

            replyElement.textContent =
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
        finishBusyOperation(chatFinished);

        sendButton.disabled = false;
        input.focus();

        scrollConversation();
    }
});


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









function statusClass(status) {
    return String(status || "unknown")
        .toLowerCase()
        .replace(/[^a-z-]/g, "");
}

function makeTaskEntry(task) {
    const button = document.createElement("button");

    button.type = "button";
    button.className = "task-entry";

    if (Number(task.id) === Number(selectedTaskId)) {
        button.classList.add("selected");
    }

    const title = document.createElement("span");

    title.className = "task-entry-title";

    title.textContent =
        `#${task.id} — ${task.title}`;

    const meta = document.createElement("span");

    meta.className = "task-entry-meta";

    const status = document.createElement("span");

    status.className =
        `task-status ${statusClass(task.status)}`;

    status.textContent =
        String(task.status || "unknown").toUpperCase();

    const priority = document.createElement("span");

    priority.textContent =
        `PRIORITY ${task.priority ?? "—"}`;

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
        const response = await fetch(
            cleanApiPath("/api/tasks")
        );

        if (!response.ok) {
            throw new Error(
                `Could not retrieve task queue. HTTP ${response.status}`
            );
        }

        const data = await response.json();

        const tasks = Array.isArray(data.tasks)
            ? data.tasks
            : [];

        taskList.replaceChildren();

        if (tasks.length === 0) {
            const empty = document.createElement("p");

            empty.className = "task-empty";

            empty.textContent =
                "The queue is empty. Issue a directive above.";

            taskList.appendChild(empty);

        } else {
            tasks.forEach(task => {
                taskList.appendChild(
                    makeTaskEntry(task)
                );
            });
        }

        taskCount.textContent =
            `${tasks.length} RECORD${tasks.length === 1 ? "" : "S"} FOUND`;

        if (
            selectedTaskId !== null &&
            tasks.some(task =>
                Number(task.id) === selectedTaskId
            )
        ) {
            await loadTaskDetail(selectedTaskId);

        } else if (
            selectedTaskId === null &&
            tasks.length > 0
        ) {
            selectedTaskId = Number(tasks[0].id);

            await loadTaskDetail(selectedTaskId);

            taskList.replaceChildren(
                ...tasks.map(makeTaskEntry)
            );
        }

    } catch (error) {
        taskCount.textContent = "The Gewritu are lost";

        console.error(
            "Huss task list error:",
            error
        );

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

        title.textContent =
            `#${task.id} — ${task.title}`;

        const meta = document.createElement("p");

        meta.className = "task-detail-meta";

        meta.textContent =
            `Priority: ${task.priority} · Created: ${task.created_at || "Unknown"}`;

        taskDetail.append(title, meta);

        // Retry button
        if (
            task.status === "failed" ||
            task.status === "paused"
        ) {
            const retryButton =
                document.createElement("button");

            retryButton.type = "button";

            retryButton.className =
                "task-retry-button";

            retryButton.textContent = "RETRY TASK";

            retryButton.addEventListener(
                "click",
                async () => {
                    retryButton.disabled = true;

                    retryButton.textContent = "QUEUING...";

                    try {
                        const response = await fetch(
                            cleanApiPath(
                                `/api/tasks/${task.id}/retry`
                            ),
                            { method: "POST" }
                        );

                        const data = await response.json();

                        if (!response.ok) {
                            throw new Error(
                                data.detail || "Retry failed."
                            );
                        }

                        selectedTaskId = Number(data.id);

                        await loadTaskList();

                        await loadTaskDetail(
                            selectedTaskId
                        );

                    } catch (error) {
                        retryButton.disabled = false;

                        retryButton.textContent =
                            "RETRY FAILED";

                        console.error(
                            "Task retry error:",
                            error
                        );
                    }
                }
            );

            taskDetail.appendChild(retryButton);
        }

        // Execution logs
        const logsSection =
            document.createElement("section");

        logsSection.className =
            "task-detail-section";

        const logsHeading =
            document.createElement("h4");

        logsHeading.textContent = "EXECUTION LOG";

        const logs = document.createElement("ol");

        logs.className = "task-log-list";

        const entries = Array.isArray(task.logs)
            ? task.logs
            : [];

        if (entries.length === 0) {
            const item = document.createElement("li");

            item.textContent =
                "No execution entries yet.";

            logs.appendChild(item);

        } else {
            entries.forEach(entry => {
                const item =
                    document.createElement("li");

                item.textContent = String(entry);

                logs.appendChild(item);
            });
        }

        logsSection.append(logsHeading, logs);

        taskDetail.appendChild(logsSection);

        // Task result
        const resultSection =
            document.createElement("section");

        resultSection.className =
            "task-detail-section";

        const resultHeading =
            document.createElement("h4");

        resultHeading.textContent =
            task.status === "failed"
                ? "FAILURE REPORT"
                : "RESULT";

        const result =
            document.createElement("div");

        result.className = "task-result";

        if (task.status === "failed") {
            result.classList.add("task-error");
        }

        result.textContent =
            task.result || (
                task.status === "running"
                    ? "Huss is working on this bebod..."
                    : "No result has been recorded yet."
            );

        resultSection.append(
            resultHeading,
            result
        );

        taskDetail.appendChild(resultSection);

    } catch (error) {
        taskDetailStatus.textContent = "gone";

        taskDetail.textContent = error.message;

        console.error(
            "Huss task detail error:",
            error
        );
    }
}


if (taskForm) {
    taskForm.addEventListener(
        "submit",
        async (event) => {
            event.preventDefault();

            const task = taskInput.value.trim();

            if (!task || taskSubmit.disabled) return;

            taskSubmit.disabled = true;

            taskSubmit.textContent =
                "Yeeting the pigeon...";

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
                            task,
                            priority: Number(
                                taskPriority.value
                            )
                        })
                    }
                );

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        data.detail ||
                        "Huss could not finish this bebod."
                    );
                }

                taskInput.value = "";

                selectedTaskId = Number(data.id);

                await loadTaskList();

                await loadTaskDetail(selectedTaskId);

                setStatus(
                    false,
                    `TASK #${selectedTaskId} QUEUED`
                );

                // Wait for actual execution completion.
                const completedTask =
                    await waitForTaskCompletion(
                        selectedTaskId
                    );

                taskFinished = true;

                setStatus(
                    true,
                    `TASK #${selectedTaskId} ${completedTask.status.toUpperCase()}`
                );

            } catch (error) {
                setStatus(false, "TASK ERROR");

                taskDetail.textContent = error.message;

                console.error(
                    "Huss bebod creation error:",
                    error
                );

            } finally {
                finishBusyOperation(taskFinished);

                taskSubmit.disabled = false;

                taskSubmit.textContent = "Queue Bebod";
            }
        }
    );
}


if (refreshTasksButton) {
    refreshTasksButton.addEventListener(
        "click",
        loadTaskList
    );
}

if (taskList) {
    loadTaskList();

    setInterval(loadTaskList, 4000);
}
