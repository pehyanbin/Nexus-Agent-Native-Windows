import os, sys, threading, webbrowser, socket
import uvicorn
from backend.api import app, TOKEN


def main():
    dev = "--dev" in sys.argv
    desktop = "--desktop" in sys.argv
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0 if desktop else int(os.getenv("NEXUS_PORT", "8765"))))
    sock.listen(128)
    port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{5173 if dev else port}/#{TOKEN}"
    if desktop:
        print(url, flush=True)

        def monitor():
            sys.stdin.buffer.read()
            os._exit(0)

        threading.Thread(target=monitor, daemon=True).start()
    else:
        print("Private session URL (keep private):", url, flush=True)
        if os.getenv("NEXUS_OPEN_BROWSER", "1") == "1":
            threading.Timer(1, webbrowser.open, args=[url]).start()
    uvicorn.Server(
        uvicorn.Config(
            app, log_level="warning", access_log=False, timeout_graceful_shutdown=3
        )
    ).run(sockets=[sock])


if __name__ == "__main__":
    main()
