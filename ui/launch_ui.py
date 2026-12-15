"""Launcher for the RV16-Pipe Side-by-Side Visual Studio."""

from __future__ import annotations

import os
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.request import urlopen

import uvicorn

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def main() -> None:
    port = int(os.environ.get("RV16_PORT", "8765"))
    url = f"http://127.0.0.1:{port}"
    if os.environ.get("RV16_NO_BROWSER", "0") != "1":
        try:
            with urlopen(url, timeout=1) as response:
                if b"RV16-Pipe" in response.read(8192):
                    webbrowser.open(url)
                    return
        except OSError:
            pass
    print(f"Starting RV16-Pipe Visual Studio at {url}")
    if os.environ.get("RV16_NO_BROWSER", "0") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run("ui.server:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
