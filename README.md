# Huss

Did you ever see Jarvis or Friday and wondered, "*Wowie! I wish I had a companion like thag which could do random stuff but instead of it being like Jarvis or Friday, the companion is actual a goth nerd girl with a cool as hell web interface : /*"
 well... **DON'T I HAVE THE PERFECT THING FOR YOU!!!!!**

Huss is a Python-based AI agent with a local web interface (a true web interface was something I was too tired to figure out), a task execution system, persistent memory, and a collection of tools for working with files and the web. It uses the Hack Club AI API.

---

---

## What can Huss do?

you can interact with huss in two ways, Chat and Task Execution

Chat is for well chatting. Tasks are for work that needs multiple steps. Instead of treating every request as a single response, Huss can plan a task, execute its steps using available tools, and maintain checkpoints as it goes.

Task execution

The task system is one of the central parts of Huss.

- Breaks larger requests into smaller steps.
- Executes steps using the tools available to the agent.
- Tracks task progress and execution state.
- Saves checkpoints so interrupted work can be recovered.
- Applies execution limits to prevent tasks from running indefinitely.
- Keeps task history separate from ordinary chat.


## Working with files

Huss has tools for working with files inside its configured workspace.

It can perform supported file operations, create and manage files, and use its workspace when completing tasks.

## Web research

Huss includes tools for web searching and opening pages. This allows it to gather information while working through a task instead of relying entirely on what the model already knows.

## Images

The agent has image-search and image-download tools. These can be used as part of a task when visual stuff is relevant.

## memory

Huss has a local memory system backed by SQLite (SQL my beloved).

It can retain useful information.

Huss' Memory is separated from the task queue and is stored locally.

## Model routing

The AI layer is separated from the rest of the application. This makes it possible to route different parts of the agent's work through configured models without having to rebuild the entire application around one model.

The current setup uses the Hack Club AI OpenAI-compatible endpoint.

---

## structure and architucture 

Huss is written mostly in Python. FastAPI handles the local backend, while the frontend provides the interface becuase a Web UI was the easiest for me to implement. The desktop launcher starts the local server and opens the interface in a desktop window using pywebview.

The architecture is split into smaller modules so that the task system, AI provider, memory, and tools do not all live in one giant file though I will say i kinda regret this because there are so many files and this duck forgets stuff.

## Project structure (yay mermaid)

```mermaid
flowchart TD
    subgraph UI ["Frontend & Entry"]
        Web["web/ (HTML, JS, CSS)"]
        Desktop["desk_the_top.py"]
        Main["main.py"]
        Setup["ducky_needs_to_setup_uwu.py"]
        Config["config.py"]
    end

    subgraph Core ["Agent Core (core/)"]
        Router["router.py"]
        Agent["agent.py"]
        Planner["planner.py"]
        Tasks["tasks.py"]
        Worker["worker.py"]
        AI["ai.py"]
        Tools["tools.py"]
        MemMgr["memory_manager.py"]
        Mem["memory.py"]
        Quota{"quota.py"}
    end

    subgraph Build ["Build & CI"]
        Reqs["requirements*.txt"]
        Spec["huss.spec"]
        GHA["build-windows.yml"]
    end

    Desktop --> Web
    Web <--> Main
    Setup --> Config --> Main

    Main --> Router --> Agent
    Agent <--> Planner
    Agent --> Tasks --> Worker
    Worker <--> AI
    Worker <--> Tools
    Agent <--> MemMgr <--> Mem
    AI --> Quota
    Quota -- "Yes" --> Worker
    Quota -- "No" --> Agent

    Reqs --> Spec
    GHA --> Spec
```



### files and file stuff:

File / folder| stuff
--- | ---
"[main.py](main.py)"| Creates the FastAPI application and connects the backend components.
"[config.py](config.py)"| Handles application configuration and data locations.
"[desk_the_top.py](desk_the_top.py)"| Desktop entry point. Starts the local server and opens the desktop interface.
"[ducky_needs_to_setup_uwu.py](ducky_needs_to_setup_uwu.py)"| Setup helper for the Windows build.
"[core/ai.py](core/ai.py)"| Handles communication with the configured AI provider.
"[core/agent.py](core/agent.py)"| Connects the agent's reasoning and tool-use flow.
"[core/planner.py](core/agent.py)"| Handles task planning.
"[core/worker.py](core/worker.py)"| Runs task execution.
"[core/tasks.py](core/tasks.py)"| Manages task state, progress, and checkpoints.
"[core/tools.py](core/tools.py)"| Contains the tools available to Huss.
"[core/memory.py](core/tools.py)"| Handles persistent memory storage.
"[core/memory_manager.py](core/memory_manager.py)"| Manages memory-related operations.
"[core/router.py](core/router.py)"| Handles model routing.
"[core/quota.py](core/quota.py)"| Handles usage limits.
"[web/](web/)"| Contains the frontend.
"[huss.spec](huss.spec)"| PyInstaller build configuration.

The application uses SQLite for local data storage. Its database and other application data are kept in the configured data directory.

---

## how to start yappingg wth huss (Getting Started)

There are two ways to run Huss: from source or through the Windows desktop build.

Option 1: Run from source

You'll need:

- Python 3.12 or a compatible supported Python version.
- Git.
- An internet connection.
- Access to the Hack Club AI API.

Clone the repository:

git clone https://github.com/Evyvaan-Space-Lover/Huss.git
cd Huss

Install the dependencies:

`pip install -r requirements.txt`

Create a ".env" file in the project directory and add your Hack Club AI configuration.

HACKCLUB_BASE_URL=https://ai.hackclub.com/proxy/v1

Add the API key variable expected by the current configuration, and keep the key private. Never commit your ".env" file.

Start the server:

`python -m uvicorn main:app --host 127.0.0.1 --port 8000`

Then open:

**http://127.0.0.1:8000**

Option 2: Run the desktop version

The desktop version uses pywebview to display Huss in a native desktop window.

Install the desktop dependencies:

`pip install -r requirements-desktop.txt`

Then run:

`python desk_the_top.py`

The launcher starts the local backend and opens the interface.

## Windows executable

Windows builds are produced through the GitHub Actions workflow.

The workflow packages the application into:

- "Huss.exe" — the desktop application.
- "Huss-Setup.exe" — the setup helper.

The generated build artifact is named "Huss-Windows".

You can find the latest available release here:

"Huss releases" (https://github.com/Evyvaan-Space-Lover/Huss/releases/latest)

The setup helper configures the application and launches the main executable. It is not currently a full Windows installer: it does not install Huss into Program Files or create a desktop shortcut.

The Windows executable has been packaged through CI, but it still needs testing on a real Windows machine. A successful build does not automatically mean every feature works correctly at runtime.

---

## Configuration and data

Huss keeps its application data locally.

On Windows, the application data directory is:

```%APPDATA%\Huss```

The SQLite database is stored there, along with other application data. The default workspace is also located under the Huss application data directory.

## Workspace

The workspace can be changed using the "HUSS_WORKSPACE" environment variable.

For example:

```HUSS_WORKSPACE=/path/to/your/workspace```

Huss validates workspace paths before performing supported file operations.

---

## Design

I **cooked** with the design if I'm being honest.

![Screenshot of the app](doc/Screenshot_20261210-194615.Chrome.png)
![Screenshot of the app](doc/Screenshot_20261210-194639.Chrome.png)
![Screenshot of the app](doc/Screenshot_20261210-194731.Chrome.png)

---

## Building the Windows executable

The repository includes a GitHub Actions workflow:

.github/workflows/build-windows.yml

It installs the desktop dependencies, runs PyInstaller, builds the main executable and setup helper, and packages the results as a downloadable artifact.

The build configuration is maintained in:

`huss.spec`

To build locally on a compatible Windows environment, install the desktop requirements and use the project's PyInstaller configuration.


---

## License
js aurafarm gng
