import threading
import time
import uvicorn
import webview

from config import APP_DATA_DIR, WORKSPACE_DIR
from main import app

def main():
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8765, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    for _ in range(100):
        if server.started: break
        if not thread.is_alive(): raise RuntimeError("Huss server failed to start.")
        time.sleep(0.2)
    else: raise RuntimeError("Huss server startup timed out :(")

    webview.create_window("Huss", "http://127.0.0.1:8765", width=1180, height=780, min_size=(760, 560))
    try: webview.start()
    finally:
        server.should_exit = True
        thread.join(timeout=8)

if __name__ == "__main__":
    main()