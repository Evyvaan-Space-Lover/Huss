import os
import sys
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
import subprocess

APP_DIR = Path(os.getenv("APPDATA", Path.home())) / "Huss"
ENV_FILE = APP_DIR / ".env"
APP_DIR.mkdir(parents=True, exist_ok=True)

def install():
    key = entry.get().strip()
    if not key:
        messagebox.showerror("Huss Setup", "An API key is required to like actually run the ai and stuff.")
        return

    APP_DIR.joinpath("data").mkdir(exist_ok=True)
    APP_DIR.joinpath("workspace").mkdir(exist_ok=True)
    ENV_FILE.write_text(f'HACKCLUB_API_KEY="{key}"\n'
        f'HUSS_WORKSPACE="{APP_DIR / "workspace"}"\n',
        encoding="utf-8"
)

    app = Path(sys.executable).with_name("Huss.exe") if getattr(sys, "frozen", False) else Path(__file__).with_name("Huss.exe")
    if not app.exists():
        messagebox.showerror("Huss Setup", "Huss.exe wasn't found beside the setup program.")
        return

    messagebox.showinfo("Huss Setup", "Setup complete. Huss will now launch.")
    subprocess.Popen([str(app)], cwd=str(app.parent))
    root.destroy()

root = tk.Tk()
root.title("Huss Setup")
root.geometry("430x230")
root.resizable(False, False)

tk.Label(root, text="Huss", font=("Georgia", 25)).pack(pady=(18, 4))
tk.Label(root, text="your Hack Club AI connection").pack()
tk.Label(root, text="Hack Club AI API key").pack(pady=(16, 4))

entry = tk.Entry(root, show="*", width=48)
entry.pack()
tk.Button(root, text="Configure Huss", command=install).pack(pady=18)

root.mainloop()