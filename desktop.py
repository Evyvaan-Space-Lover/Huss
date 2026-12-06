import os
import sys
import time
import socket
import shutil
import threading
import urllib.request
from pathlib import Path

import webview
import uvicorn
from dotenv import load_dotenv




if getattr(sys, "frozen", False):
    APP_ROOT = Path(sys.executable).resolve().parent
else:
    APP_ROOT = Path(__file__).resolve().parent


def get_user_data_dir():
    if sys.platform == "win32":
        base = Path(os.getenv("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(
            os.getenv("XDG_DATA_HOME", Path.home() / ".local" / "share")
        )

    return base / "Huss"


DATA_DIR = get_user_data_dir()
DATA_DIR.mkdir(parents=True, exist_ok=True)

os.environ["HUSS_DATA_DIR"] = str(DATA_DIR)



old_database = APP_ROOT / "data" / "huss.db"
new_database = DATA_DIR / "huss.db"

if old_database.exists() and not new_database.exists():
    shutil.copy2(old_database, new_database)



env_file = APP_ROOT / ".env"

if env_file.exists():
    load_dotenv(env_file)
else:
    load_dotenv()

if not os.getenv("HACKCLUB_API_KEY"):
    raise SystemExit(
        "Huss API configuration is missing.\n"
        "Create a .env file beside Huss.exe "
        "and configure HACKCLUB_API_KEY."
    )


# Import only after configuration is loaded.
from main import app



def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


PORT = find_free_port()
URL = f"http://127.0.0.1:{PORT}"

server = uvicorn.Server(
    uvicorn.Config(
        app,
        host="127.0.0.1",
        port=PORT,
        log_level="warning",
        access_log=False,
    )
)


def run_server():
    server.run()


def wait_for_server(timeout=30):
    start = time.time()

    while time.time() - start < timeout:
        if server.should_exit:
            return False

        if server.started:
            try:
                with urllib.request.urlopen(
                    f"{URL}/api/health",
                    timeout=1,
                ) as response:
                    return response.status == 200
            except Exception:
                pass

        time.sleep(0.2)

    return False




def main():
    server_thread = threading.Thread(
        target=run_server,
        daemon=True,
        name="HussServer",
    )

    server_thread.start()

    try:
        if not wait_for_server():
            raise RuntimeError(
                "Huss server failed to start. "
                "Check your configuration."
            )

        window = webview.create_window(
            title="Huss",
            url=URL,
            width=1250,
            height=850,
            min_size=(800, 600),
            background_color="#100d12",
        )

        webview.start(debug=False)

    finally:
        server.should_exit = True
        server_thread.join(timeout=10)


if __name__ == "__main__":
    main()
