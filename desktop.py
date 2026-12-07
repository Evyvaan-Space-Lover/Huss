import os
import sys
import time
import socket
import threading
import urllib.request
from pathlib import Path

import uvicorn
import webview
from dotenv import load_dotenv, set_key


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
            os.getenv(
                "XDG_DATA_HOME",
                Path.home() / ".local" / "share"
            )
        )

    return base / "Huss"


DATA_DIR = get_user_data_dir()
DATA_DIR.mkdir(parents=True, exist_ok=True)

os.environ["HUSS_DATA_DIR"] = str(DATA_DIR)
ENV_FILE = DATA_DIR / ".env"


def show_setup():
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title("Huss setup")
    root.geometry("520x290")
    root.resizable(False, False)
    root.configure(bg="#100d12")

    result = {"success": False}

    title = tk.Label(
        root,
        text="Welkom",
        font=("Georgia", 20, "bold"),
        fg="#e8d9ed",
        bg="#100d12"
    )
    title.pack(pady=(25, 8))

    subtitle = tk.Label(
        root,
        text="Enter your Hack Club AI API key",
        font=("Georgia", 11),
        fg="#b9aaba",
        bg="#100d12"
    )
    subtitle.pack(pady=(0, 18))

    label = tk.Label(
        root,
        text="HACK CLUB AI API KEY",
        font=("Arial", 9, "bold"),
        fg="#d6c5dc",
        bg="#100d12"
    )
    label.pack()

    key_var = tk.StringVar()

    key_entry = tk.Entry(
        root,
        textvariable=key_var,
        show="•",
        width=48,
        font=("Arial", 11),
        bg="#211a25",
        fg="#ffffff",
        insertbackground="#ffffff",
        relief="flat"
    )
    key_entry.pack(ipady=9, pady=10)

    show_var = tk.BooleanVar(value=False)

    def toggle_key():
        key_entry.configure(
            show="" if show_var.get() else "•"
        )

    show_check = tk.Checkbutton(
        root,
        text="Show API key",
        variable=show_var,
        command=toggle_key,
        fg="#b9aaba",
        bg="#100d12",
        activebackground="#100d12",
        activeforeground="#ffffff",
        selectcolor="#211a25"
    )
    show_check.pack()

    def save_and_continue():
        key = key_var.get().strip()

        if not key:
            messagebox.showerror(
                "Missing API key",
                "Please enter your Hack Club AI API key.",
                parent=root
            )
            return

        try:
            ENV_FILE.touch(exist_ok=True)

            set_key(
                str(ENV_FILE),
                "HACKCLUB_API_KEY",
                key,
                quote_mode="always"
            )

            if not os.getenv("HACKCLUB_BASE_URL"):
                set_key(
                    str(ENV_FILE),
                    "HACKCLUB_BASE_URL",
                    "https://ai.hackclub.com/proxy/v1"
                )

            if os.name != "nt":
                os.chmod(ENV_FILE, 0o600)

            os.environ["HACKCLUB_API_KEY"] = key
            os.environ.setdefault(
                "HACKCLUB_BASE_URL",
                "https://ai.hackclub.com/proxy/v1"
            )

            result["success"] = True
            root.destroy()

        except Exception as error:
            messagebox.showerror(
                "Setup failed",
                f"Could not save configuration:\n{error}",
                parent=root
            )

    def cancel():
        root.destroy()

    button = tk.Button(
        root,
        text="Continue",
        command=save_and_continue,
        font=("Arial", 10, "bold"),
        bg="#604568",
        fg="white",
        activebackground="#795781",
        activeforeground="white",
        relief="flat"
    )
    button.pack(pady=15)

    root.protocol("WM_DELETE_WINDOW", cancel)
    key_entry.focus_set()
    root.mainloop()

    return result["success"]


load_dotenv(ENV_FILE)
load_dotenv(APP_ROOT / ".env")

if not os.getenv("HACKCLUB_API_KEY"):
    if not show_setup():
        raise SystemExit("Huss setup was cancelled.")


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
        access_log=False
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
                    timeout=1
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
        name="HussServer"
    )
    server_thread.start()

    try:
        if not wait_for_server():
            raise RuntimeError(
                "Huss server failed to start. Check your configuration."
            )

        webview.create_window(
            title="Huss",
            url=URL,
            width=1250,
            height=850,
            min_size=(800, 600),
            background_color="#100d12"
        )

        webview.start(debug=False)

    finally:
        server.should_exit = True
        server_thread.join(timeout=10)


if __name__ == "__main__":
    main()