# Huss

Did you ever see Jarvis or Friday and wondered, "*Wowie! I wish I had a companion like thag which could do random stuff but instead of it being like Jarvis or Friday, the companion is actual a goth nerd girl with a cool as hell web interface : /*"
 well... **DON'T I HAVE THE PERFECT THING FOR YOU!!!!!**

Huss is a Python-based AI agent with a local web interface (a true web interface was something I was too tired to figure out), a task execution system, persistent memory, and a collection of tools for working with files and the web. It uses the Hack Club AI API.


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
"[desk_the_top.py](desk_the_top.py)"| Starts the local server and opens the desktop interface.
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

## how to start yapping wth huss (Getting Started)

There are two ways to run Huss: from source or through the Windows desktop build.

### Option 1: Run from source

You'll need:

- Python 3.12 or a compatible supported Python version.
- Git.
- An internet connection.
- Access to the Hack Club AI API.

Clone the repository:

```bash
git clone https://github.com/Evyvaan-Space-Lover/Huss.git
cd Huss
```

Install the dependencies:

```bash
pip install -r requirements.txt`
```

Create a "`.env`" file in the project directory and add your Hack Club AI api key.

```.env
HACKCLUB_BASE_URL=https://ai.hackclub.com/proxy/v1
HACKCLUB_API_KEY=ur key
```

Start the server:

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Then open:

**http://127.0.0.1:8000**

### Option 2: Run the desktop version

The desktop version uses pywebview to display Huss in a desktop window.

Install the desktop dependencies:

```bash
pip install -r requirements-desktop.txt`
```

Then run:

```bash
python desk_the_top.py
```

## Windows executable

Windows builds are made through the GitHub Actions workflow.

---
# <a href="https://github.com/Evyvaan-Space-Lover/Huss/releases/latest">Huss releases </a>




## Design

I **cooked** with the design if I'm being honest.

![Screenshot of the app](doc/Screenshot_20261210-194615.Chrome.png)

---

![Screenshot of the app](doc/Screenshot_20261210-194639.Chrome.png)

---

![Screenshot of the app](doc/Screenshot_20261210-194731.Chrome.png)


## License
js aurafarm gng
